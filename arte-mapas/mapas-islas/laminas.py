# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Láminas artísticas de las islas Galápagos, para imprimir y colgar (600 × 800 mm).

Mar en bandas por profundidad con veriles de tinta, tierra con relieve 3D (Blender)
y tintas hipsométricas, costa nítida y un título sobrio. Son piezas decorativas:
no sirven para navegar ni son datos oficiales.

Uso (desde la raíz del repositorio):
    geodatos/.venv/bin/python -I arte-mapas/mapas-islas/laminas.py santa-cruz clasica
    geodatos/.venv/bin/python -I arte-mapas/mapas-islas/laminas.py santa-cruz todas      # una isla en todas las paletas
    geodatos/.venv/bin/python -I arte-mapas/mapas-islas/laminas.py serie                 # cada isla en su paleta
    geodatos/.venv/bin/python -I arte-mapas/mapas-islas/laminas.py contactos             # hojas de contacto
    geodatos/.venv/bin/python -I arte-mapas/mapas-islas/laminas.py santa-cruz clasica --ppp 100   # borrador rápido

Datos (se bajan solos a geodatos/descargas/laminas/, que no va a git):
  · Relieve: Copernicus GLO-30 (DEM de 30 m).
  · Batimetría: GMRT Synthesis (multihaz + GEBCO de fondo), CC BY 4.0.
  · Costa: OpenStreetMap (natural=coastline), ODbL.
Ver laminas/LEEME.md.
"""
import argparse
import json
import math
import pathlib
import shutil
import subprocess
import sys
import time

import numpy as np
import requests
from scipy import ndimage as ndi

RAIZ = pathlib.Path(__file__).resolve().parents[2]
AQUI = pathlib.Path(__file__).resolve().parent
DESC = RAIZ / "geodatos" / "descargas" / "laminas"
SALIDA = AQUI / "salida"
AGENTE = "laminas-galapagos/1.0"

# ───────────────────────── página (mm) ─────────────────────────
PAG_W, PAG_H = 600.0, 800.0
MARGEN = 22.0
VX0, VY0 = MARGEN, MARGEN                     # ventana del mapa
VW, VH = PAG_W - 2 * MARGEN, PAG_H - 2 * MARGEN
PT = 25.4 / 72.0                              # 1 punto en mm

KM_LAT = 110.574
KM_LON = 111.320                              # en el ecuador; se corrige con cos(lat0)

# ───────────────────────── islas ─────────────────────────
# centro (lon, lat) del marco, ancho del marco en km; el alto sale de la proporción de la ventana.
# titulo: (x, y) del bloque en fracción de la ventana (0,0 = abajo-izquierda) y alineación.
# niveles: profundidades de los veriles (m, positivas). orla: (mm, m) → cerca de la costa el fondo
#   baja al menos hasta «m» en «mm» de papel (veriles que acompañan la costa; ver LEEME).
ISLAS = {
    "isabela": dict(
        titulo=["ISLA", "ISABELA"], sub2="Y FERNANDINA", centro=(-91.16, -0.52), ancho_km=162,
        pos=(0.80, 0.905), alinea="centro", coord="0,52° S · 91,16° O", exag=3.6,
        niveles=[10, 25, 50, 100, 200, 350, 500, 750, 1000, 1500, 2000, 2500, 3000, 3400], orla=(4.5, 60),
        paleta="lava"),
    "santa-cruz": dict(
        titulo=["SANTA CRUZ"], centro=(-90.365, -0.632), ancho_km=60,
        pos=(0.27, 0.105), alinea="centro", coord="0,64° S · 90,35° O", exag=4.5,
        niveles=[5, 10, 20, 35, 50, 75, 100, 150, 200, 250, 300, 350, 400, 500, 600, 700, 800, 900, 1000, 1100, 1200, 1300, 1400, 1500],
        orla=(5.5, 24),
        paleta="clasica"),
    "san-cristobal": dict(
        titulo=["SAN CRISTÓBAL"], centro=(-89.435, -0.79), ancho_km=56,
        pos=(0.70, 0.13), alinea="centro", coord="0,82° S · 89,43° O", exag=4.5,
        niveles=[5, 10, 20, 35, 50, 75, 100, 150, 200, 300, 400, 550, 700, 900, 1200, 1600, 2000, 2500], orla=(5.5, 24),
        paleta="arena"),
    "floreana": dict(
        titulo=["FLOREANA"], centro=(-90.435, -1.325), ancho_km=34,
        pos=(0.5, 0.12), alinea="centro", coord="1,29° S · 90,44° O", exag=5.0,
        niveles=[5, 10, 20, 30, 50, 75, 100, 150, 200, 300, 400, 550, 700, 900, 1200, 1600], orla=(6, 24),
        paleta="atardecer"),
    "santiago": dict(
        titulo=["SANTIAGO"], centro=(-90.72, -0.32), ancho_km=58,
        pos=(0.28, 0.12), alinea="centro", coord="0,25° S · 90,72° O", exag=4.5,
        niveles=[5, 10, 20, 35, 50, 75, 100, 150, 200, 300, 400, 550, 700, 900, 1200, 1600, 2000], orla=(5.5, 24),
        paleta="grabado"),
    "espanola": dict(
        titulo=["ESPAÑOLA"], centro=(-89.675, -1.380), ancho_km=23,
        pos=(0.5, 0.14), alinea="centro", coord="1,38° S · 89,68° O", exag=7.0,
        niveles=[5, 10, 15, 20, 30, 40, 50, 75, 100, 150, 200, 300, 450, 600, 900, 1200, 1600], orla=(6, 22),
        paleta="cianotipo"),
    "archipielago": dict(
        titulo=["ISLAS", "GALÁPAGOS"], sub="ARCHIPIÉLAGO DE COLÓN · ECUADOR", centro=(-90.55, 0.02), ancho_km=372,
        pos=(0.70, 0.60), alinea="centro", coord="0,67° S · 90,55° O", exag=5.0,
        niveles=[50, 100, 200, 350, 500, 750, 1000, 1250, 1500, 1750, 2000, 2250, 2500, 2750, 3000, 3250, 3500],
        orla=(2.5, 120), suave_mm=1.0, paleta="nocturna"),
}
SERIE = ["isabela", "santa-cruz", "san-cristobal", "floreana", "santiago", "espanola", "archipielago"]

# ───────────────────────── paletas ─────────────────────────
# mar: del bajo al fondo. tierra: de la costa a la cumbre. sombra/luz: hacia dónde tiñe el relieve.
PALETAS = {
    "clasica": dict(
        nombre="Carta clásica", papel="#f5f0e3", tinta="#1b2b40", texto="#1b2b40",
        mar=["#e3f0f1", "#cfe5ec", "#b7d6e6", "#9cc5dd", "#82b3d2", "#6aa0c5", "#548db6", "#427aa5", "#346892", "#29577e"],
        tierra=["#eef0c4", "#d9e19d", "#bccb74", "#9db158", "#879c4a", "#7d9146", "#869650"],
        sombra="#27331f", luz="#fffbe2", fuerza=0.78, brillo=0.60, costa="#12233a"),
    "lava": dict(
        nombre="Lava y turquesa", papel="#f3f0e9", tinta="#0e1b1e", texto="#0e1b1e",
        mar=["#d5f0e8", "#b4e4dc", "#90d4cf", "#6dc1c1", "#4fabb1", "#38949f", "#297c8b", "#1e6576", "#175062", "#123e4f"],
        tierra=["#6a6561", "#5c5753", "#524c48", "#554b43", "#665646", "#7a654e"],
        sombra="#0b0b0c", luz="#efe3cf", fuerza=0.85, brillo=0.9, tono=(0.26, 0.80, 1.16), texto_claro="#eef4ef"),
    "atardecer": dict(
        nombre="Atardecer", papel="#f7ecdc", tinta="#2b1b35", texto="#2b1b35",
        mar=["#fdebd0", "#fbd9b5", "#f6c09f", "#eca391", "#d9868a", "#b96d86", "#93597f", "#6c4875", "#4b3a68", "#332f57", "#252847"],
        tierra=["#d08a62", "#c17350", "#ae5f44", "#964e3b", "#7c4034", "#67362f"],
        sombra="#3a1c26", luz="#ffe9c6", fuerza=0.80, brillo=0.70, tono=(0.34, 0.86, 1.14), texto_claro="#fbe9d2"),
    "nocturna": dict(
        nombre="Nocturna", papel="#0d1524", tinta="#c9a55c", texto="#dcbb74",
        mar=["#2d4d69", "#264360", "#203a56", "#1b324c", "#172b43", "#13253a", "#102032", "#0e1b2b", "#0c1725", "#0a1320"],
        tierra=["#59595a", "#66635f", "#757067", "#877f6f", "#9a8f76", "#ad9f7e"],
        sombra="#070a10", luz="#f6e3b4", fuerza=0.85, brillo=0.85, linea_alfa=0.7, tono=(0.22, 0.80, 1.15)),
    "arena": dict(
        nombre="Arena y menta", papel="#f6f2e7", tinta="#2c4a44", texto="#2c4a44",
        mar=["#e8f4e8", "#d5ebdd", "#c0e0d0", "#a9d2c2", "#91c2b3", "#7db3a6", "#6ca499", "#5e958c", "#528680", "#487974"],
        tierra=["#f3e7ca", "#e9d6ae", "#dcc292", "#cdab79", "#ba9364", "#a67e54"],
        sombra="#4f3c2a", luz="#fffaea", fuerza=0.80, brillo=0.50, gamma_mar=1.7),
    "grabado": dict(
        nombre="Grabado", papel="#f4eddd", tinta="#3a2a21", texto="#3a2a21",
        mar=["#f2ead9", "#ede4d1", "#e8dec9", "#e3d8c2", "#ded2ba", "#d9ccb3", "#d4c6ac", "#cfc0a5", "#cabb9e"],
        tierra=["#f1e8d5", "#e8dcc5", "#dccdb1", "#d0bf9f"],
        sombra="#34241b", luz="#fffaf0", fuerza=0.92, brillo=0.45),
    "cianotipo": dict(
        nombre="Cianotipo", papel="#f1f3f2", tinta="#102c4b", texto="#102c4b",
        mar=["#d6e4ec", "#bdd2e0", "#a3bfd3", "#89abc6", "#7097b8", "#5a83a9", "#466f99", "#355c87", "#274a74", "#1c3b62"],
        tierra=["#f6f7f4", "#eef1ef", "#e4eaea", "#d9e2e5"],
        sombra="#17365a", luz="#ffffff", fuerza=0.85, brillo=0.40),
}

BATI = {"gmrt": "GMRT Synthesis (Ryan et al., 2009), CC BY 4.0, con GEBCO de fondo",
        "gebco": "GEBCO Compilation Group (2026), GEBCO 2026 Grid"}
CREDITOS = ("Relieve: Copernicus WorldDEM-30 © DLR e.V. 2010–2014 y © Airbus Defence and Space GmbH 2014–2018, "
            "facilitado bajo COPERNICUS por la Unión Europea y la ESA; todos los derechos reservados  ·  "
            "Batimetría: {bati}  ·  "
            "Costa: © colaboradores de OpenStreetMap, ODbL  ·  Pieza decorativa: no usar para navegar")
VISTA_PX = 1500     # ancho de la vista previa PNG (1500 × 2000)
MARCA = "ART GALÁPAGOS"
EMBLEMA = None        # ruta a un SVG del emblema (--emblema); se dibuja pequeño junto a la marca

FUENTES = {
    "titulo": ("CormorantGaramond-SemiBold.ttf", "https://github.com/CatharsisFonts/Cormorant/raw/master/fonts/ttf/CormorantGaramond-SemiBold.ttf"),
    "texto": ("Jost-400-Book.ttf", "https://github.com/indestructible-type/Jost/raw/master/fonts/ttf/Jost-400-Book.ttf"),
    "medio": ("Jost-500-Medium.ttf", "https://github.com/indestructible-type/Jost/raw/master/fonts/ttf/Jost-500-Medium.ttf"),
}


# ───────────────────────── descargas ─────────────────────────
def bajar(url, destino, intentos=4, **kw):
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists() and destino.stat().st_size > 1000:
        return destino
    print("  bajando", destino.name)
    for intento in range(intentos):
        r = requests.get(url, timeout=600, headers={"User-Agent": AGENTE}, **kw)
        if r.status_code == 404:
            r.raise_for_status()
        if r.ok and len(r.content) > 1000:
            destino.write_bytes(r.content)
            return destino
        if intento < intentos - 1:
            time.sleep(15 * (intento + 1))      # GMRT a veces responde vacío: se reintenta
    raise RuntimeError(f"No se pudo bajar {url}")


def fuente(clave):
    nombre, url = FUENTES[clave]
    return bajar(url, DESC / "fuentes" / nombre)


def costa():
    """Polígonos de tierra de todo el archipiélago (OSM natural=coastline), en lon/lat."""
    import shapely
    from shapely.geometry import LineString
    from shapely.ops import linemerge, polygonize
    f = DESC / "osm" / "costa.json"
    if not f.exists():
        f.parent.mkdir(parents=True, exist_ok=True)
        q = '[out:json][timeout:240];way["natural"="coastline"](-1.7,-92.3,1.9,-89.0);out geom;'
        for url in ("https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter",
                    "https://overpass.kumi.systems/api/interpreter"):
            try:
                r = requests.post(url, data={"data": q}, timeout=300, headers={"User-Agent": AGENTE})
                if r.status_code == 200 and r.text.lstrip().startswith("{"):
                    f.write_text(r.text)
                    break
            except requests.RequestException:
                pass
        else:
            raise RuntimeError("Overpass no respondió; reintenta más tarde")
    vias = [LineString([(p["lon"], p["lat"]) for p in e["geometry"]])
            for e in json.loads(f.read_text())["elements"] if e.get("geometry") and len(e["geometry"]) > 1]
    pols = list(polygonize(linemerge(vias)))
    return [shapely.make_valid(p) for p in pols if p.area > 0]


def dem_mosaico(lon0, lon1, lat0, lat1):
    """Copernicus GLO-30 del rectángulo: (matriz, transformada afín)."""
    import rasterio
    from rasterio.merge import merge
    fuentes = []
    for la in range(math.floor(lat0), math.floor(lat1) + 1):
        for lo in range(math.floor(lon0), math.floor(lon1) + 1):
            ns, ew = ("N" if la >= 0 else "S"), ("E" if lo >= 0 else "W")
            n = f"Copernicus_DSM_COG_10_{ns}{abs(la):02d}_00_{ew}{abs(lo):03d}_00_DEM"
            f = DESC / "dem" / f"{n}.tif"
            if not f.exists():
                try:
                    bajar(f"https://copernicus-dem-30m.s3.amazonaws.com/{n}/{n}.tif", f)
                except requests.HTTPError:
                    continue                    # tesela de puro mar: no existe
            fuentes.append(rasterio.open(f))
    m, t = merge(fuentes, bounds=(lon0, lat0, lon1, lat1), nodata=0)
    for s in fuentes:
        s.close()
    return m[0].astype(np.float32), t


def gmrt(isla, lon0, lon1, lat0, lat1, res_m, intentos=1):
    """Batimetría GMRT del rectángulo: (matriz, transformada afín), o None si el servicio no responde."""
    import rasterio
    f = DESC / "gmrt" / f"{isla}.tif"
    url = ("https://www.gmrt.org/services/GridServer?"
           f"minlongitude={lon0:.4f}&maxlongitude={lon1:.4f}&minlatitude={lat0:.4f}&maxlatitude={lat1:.4f}"
           f"&format=geotiff&layer=topo&" + ("resolution=max" if res_m <= 65 else f"mresolution={res_m:.0f}"))
    try:
        bajar(url, f, intentos=intentos)
    except (RuntimeError, requests.RequestException):
        f = DESC / "gmrt" / "archipielago.tif"      # respaldo: la rejilla de todo el archipiélago (≈ 120 m)
        if isla == "archipielago" or not f.exists():
            print("  GMRT no respondió: se usa solo GEBCO (repite con --rehacer-datos cuando vuelva)")
            return None
        print("  GMRT no respondió para esta isla: se usa la rejilla GMRT del archipiélago")
    with rasterio.open(f) as r:
        return r.read(1).astype(np.float32), r.transform


def gebco(lon0, lon1, lat0, lat1):
    """GEBCO 2026 (15") del rectángulo: (matriz con fila 0 al norte, transformada afín)."""
    import xarray as xr
    from affine import Affine
    f = DESC / "gebco" / "gebco_2026_galapagos.nc"
    bajar("https://dap.ceda.ac.uk/thredds/ncss/grid/bodc/gebco/global/gebco_2026/ice_surface_elevation/netcdf/GEBCO_2026.nc",
          f, params=dict(var="elevation", north=2.9, south=-2.6, west=-93.3, east=-88.2, accept="netcdf"))
    with xr.open_dataset(f) as ds:
        e = ds["elevation"].sel(lon=slice(lon0, lon1), lat=slice(lat0, lat1))
        z = e.values[::-1].astype(np.float32)
        lon, lat = e["lon"].values, e["lat"].values
    dx, dy = float(lon[1] - lon[0]), float(lat[1] - lat[0])
    return z, Affine(dx, 0, lon[0] - dx / 2, 0, -dy, lat[-1] + dy / 2)


# ───────────────────────── geometría del marco ─────────────────────────
class Marco:
    """Proyección local plana (km) centrada en la lámina y su paso a milímetros de página."""

    def __init__(self, isla):
        c = ISLAS[isla]
        self.isla = isla
        self.lon0, self.lat0 = c["centro"]
        self.kx = KM_LON * math.cos(math.radians(self.lat0))
        self.ancho = c["ancho_km"]
        self.alto = self.ancho * VH / VW
        self.mm_km = VW / self.ancho

    def a_km(self, lon, lat):
        return (np.asarray(lon) - self.lon0) * self.kx, (np.asarray(lat) - self.lat0) * KM_LAT

    def a_lonlat(self, x, y):
        return np.asarray(x) / self.kx + self.lon0, np.asarray(y) / KM_LAT + self.lat0

    def a_mm(self, x, y):
        return VX0 + (np.asarray(x) + self.ancho / 2) * self.mm_km, VY0 + (np.asarray(y) + self.alto / 2) * self.mm_km

    def rejilla(self, nx, holgura=0.0):
        """Rejilla regular en km (fila 0 al norte) que cubre la ventana más una holgura."""
        w, h = self.ancho * (1 + 2 * holgura), self.alto * (1 + 2 * holgura)
        ny = int(round(nx * h / w))
        xs = np.linspace(-w / 2, w / 2, nx)
        ys = np.linspace(h / 2, -h / 2, ny)
        return xs, ys

    def limites(self, holgura=0.08):
        lo0, la0 = self.a_lonlat(-self.ancho / 2 * (1 + holgura), -self.alto / 2 * (1 + holgura))
        lo1, la1 = self.a_lonlat(self.ancho / 2 * (1 + holgura), self.alto / 2 * (1 + holgura))
        return float(lo0), float(lo1), float(la0), float(la1)


def muestrear(matriz, t, lon, lat, orden=1):
    """Lee una matriz georreferenciada (afín t) en una malla lon/lat."""
    col = (lon - t.c) / t.a - 0.5
    fil = (lat - t.f) / t.e - 0.5
    return ndi.map_coordinates(matriz, [fil, col], order=orden, mode="nearest").astype(np.float32)


def tierra_en_marco(m, pols):
    """Polígonos de tierra recortados al marco, en km."""
    import shapely
    from shapely.geometry import box
    lo0, lo1, la0, la1 = m.limites(0.15)
    caja = box(lo0, la0, lo1, la1)
    fuera = []
    for p in pols:
        if p.intersects(caja):
            q = shapely.transform(p.intersection(caja), lambda a: np.column_stack(m.a_km(a[:, 0], a[:, 1])))
            fuera += [g for g in getattr(q, "geoms", [q]) if g.geom_type == "Polygon" and g.area > 0]
    return fuera


def mascara(pols_km, xs, ys):
    from affine import Affine
    from rasterio.features import rasterize
    dx, dy = xs[1] - xs[0], ys[0] - ys[1]
    t = Affine(dx, 0, xs[0] - dx / 2, 0, -dy, ys[0] + dy / 2)
    return rasterize([(p, 1) for p in pols_km], out_shape=(len(ys), len(xs)), transform=t, fill=0, dtype="uint8")


# ───────────────────────── superficies ─────────────────────────
def superficies(isla, nx_mar=2200, rehacer=False):
    """Fondo marino suavizado (para los veriles) y relieve de la tierra (para Blender). Se guardan en caché."""
    cache = DESC / "superficies" / f"{isla}.npz"
    m = Marco(isla)
    if cache.exists() and not rehacer:
        d = np.load(cache)
        return m, {k: d[k] for k in d.files}
    cache.parent.mkdir(parents=True, exist_ok=True)
    c = ISLAS[isla]
    pols = tierra_en_marco(m, costa())
    lo0, lo1, la0, la1 = m.limites(0.10)

    # --- mar ---
    xs, ys = m.rejilla(nx_mar, holgura=0.03)
    X, Y = np.meshgrid(xs, ys)
    LON, LAT = m.a_lonlat(X, Y)
    celda = xs[1] - xs[0]                                    # km
    g = gmrt(isla, lo0, lo1, la0, la1, res_m=max(60, m.ancho * 1000 / 2600))
    if g is not None:
        b, tb = g
        fuente_bati = "gmrt"
        celda_bati = abs(tb.a) * m.kx                        # km
        zb = muestrear(np.nan_to_num(b, nan=0.0), tb, LON, LAT)
        valido = muestrear(np.isfinite(b).astype(np.float32), tb, LON, LAT) > 0.5
    else:
        b, tb = gebco(lo0 - 0.05, lo1 + 0.05, la0 - 0.05, la1 + 0.05)
        fuente_bati = "gebco"
        celda_bati = abs(tb.a) * m.kx
        zb = muestrear(b, tb, LON, LAT, orden=3)
        valido = np.ones(zb.shape, bool)
    es_tierra = mascara(pols, xs, ys).astype(bool)
    # suavizado solo con celdas de mar válidas (convolución normalizada): la tierra no contamina la orilla
    w = (~es_tierra & valido & (zb < 0)).astype(np.float32)
    # sigma en celdas: ≈ 0,55 mm de papel y nunca menos de 0,7 celdas de la batimetría (sin escalones de píxel)
    sig = max(c.get("suave_mm", 0.55) / m.mm_km, 0.7 * celda_bati) / celda
    num = ndi.gaussian_filter(np.where(w > 0, zb, 0) * w, sig)
    den = ndi.gaussian_filter(w, sig)
    lejos = ndi.gaussian_filter(np.where(w > 0, zb, 0) * w, sig * 6) / np.maximum(ndi.gaussian_filter(w, sig * 6), 1e-6)
    zs = np.where(den > 0.05, num / np.maximum(den, 1e-6), lejos)
    # orla: junto a la costa el fondo baja de forma regular (veriles que acompañan la orilla)
    d_mm = ndi.distance_transform_edt(~es_tierra) * celda * m.mm_km
    orla_mm, orla_m = c["orla"]
    zs = np.minimum(zs, -orla_m * np.clip(d_mm / orla_mm, 0, 1) ** 1.15 - 0.5)
    zs = ndi.gaussian_filter(zs, 1.2)
    zs[es_tierra] = 30.0
    zs = ndi.gaussian_filter(zs, 0.6)

    # --- tierra (para Blender): 30 m remuestreado con spline cúbico, nunca más fino de ~12 m ---
    nx_t = int(np.clip(m.ancho * 1000 / 12, 2400, 3300))
    xt, yt = m.rejilla(nx_t)
    Xt, Yt = np.meshgrid(xt, yt)
    LONt, LATt = m.a_lonlat(Xt, Yt)
    dem, td = dem_mosaico(lo0, lo1, la0, la1)
    celda_dem = abs(td.a) * m.kx * 1000                       # m
    dem = ndi.gaussian_filter(dem, c.get("suave_dem", 1.25))   # quita el grano del DSM sin borrar formas
    zt = muestrear(dem, td, LONt, LATt, orden=3)
    mt = ndi.gaussian_filter(mascara(pols, xt, yt).astype(np.float32), 1.0)
    zt = np.maximum(zt, 0) * mt
    print(f"  {isla}: mar {zs.shape}, tierra {zt.shape}, DEM {celda_dem:.0f} m, cumbre {zt.max():.0f} m, fondo {zs.min():.0f} m")
    d = dict(xs=xs.astype(np.float32), ys=ys.astype(np.float32), mar=zs.astype(np.float32),
             xt=xt.astype(np.float32), yt=yt.astype(np.float32), tierra=zt.astype(np.float32),
             fuente_bati=np.array(fuente_bati))
    np.savez_compressed(cache, **d)
    return m, d


# ───────────────────────── relieve (Blender) ─────────────────────────
def relieve(isla, d, ppp, rehacer=False):
    """Pases «sol» y «cielo» del relieve, normalizados a 1 en terreno llano. Devuelve (sol, cielo) float32."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    c = ISLAS[isla]
    px_x, px_y = int(round(VW / 25.4 * ppp)), int(round(VH / 25.4 * ppp))
    base = DESC / "relieve" / f"{isla}_{ppp}_{{pase}}.png"
    if rehacer or not all(pathlib.Path(str(base).replace("{pase}", s)).exists() for s in ("sol", "cielo")):
        blender = shutil.which("blender") or "/Applications/Blender.app/Contents/MacOS/Blender"
        base.parent.mkdir(parents=True, exist_ok=True)
        znpy = DESC / "relieve" / f"{isla}_z.npy"
        # «resolution bumping» (Patterson): el detalle (rugosidad de lava y bosque del DSM) pesa la mitad que la
        # forma grande del volcán, y todo se exagera en vertical. Receta del banco de relieve de Art Galápagos.
        z = d["tierra"]
        celda_km = float(d["xt"][1] - d["xt"][0])
        forma = ndi.gaussian_filter(z, c.get("forma_km", 1.2) / celda_km)
        zb = (c["exag"] * (forma + c.get("detalle", 0.5) * (z - forma))).astype(np.float32)
        np.save(znpy, zb if ppp >= 200 else zb[::2, ::2])     # borrador: malla a la mitad (menos memoria)
        par = dict(z=str(znpy), ancho_km=ISLAS[isla]["ancho_km"], exageracion=1.0, px_x=px_x, px_y=px_y,
                   salida=str(base), azimut=c.get("azimut", 315), elevacion=c.get("elevacion", 25), disco=c.get("disco", 3),
                   muestras_sol=48 if ppp < 200 else 96, muestras_cielo=96 if ppp < 200 else 160)
        # un solo Blender a la vez en la máquina (candado común) y con 4 hilos
        subprocess.run(["/usr/bin/lockf", "-k", "/tmp/art-galapagos-blender.lock", blender, "-b", "-t", "4", "--factory-startup", "-P", str(AQUI / "relieve_blender.py"), "--", json.dumps(par)],
                       check=True, stdout=open(DESC / "relieve" / f"{isla}_{ppp}.log", "w"))
        znpy.unlink()
    return [np.asarray(Image.open(str(base).replace("{pase}", n))).astype(np.float32) / 65535.0 for n in ("sol", "cielo")]


def luz_relieve(d, sol, cielo, c, pal):
    """Mezcla sol + cielo y curva de tono por percentiles de la tierra → luz (≈ 0,15 sombra · 1 llano al sol · > 1 brillo)."""
    ny, nx = sol.shape
    z = d["tierra"]
    fi = np.round(np.linspace(0, z.shape[0] - 1, ny)).astype(int)
    co = np.round(np.linspace(0, z.shape[1] - 1, nx)).astype(int)
    paso = max(1, nx // 800)
    en_tierra = z[fi[::paso]][:, co[::paso]] > 2.0
    ms, mc = np.median(sol[::paso, ::paso][en_tierra]), np.median(cielo[::paso, ::paso][en_tierra])
    w = c.get("peso_cielo", 0.35)
    luz = sol * ((1 - w) / ms)
    luz += cielo * (w / mc)
    p5, p50, p95 = np.percentile(luz[::paso, ::paso][en_tierra], [5, 50, 95])
    t5, t50, t95 = pal.get("tono", (0.30, 0.82, 1.10))
    pend = (t95 - t50) / (p95 - p50)
    xs = [p5 - (t5 - 0.06) * (p50 - p5) / (t50 - t5), p5, p50, p95, p95 + 0.35 / pend]
    return np.interp(luz, xs, [0.06, t5, t50, t95, t95 + 0.35]).astype(np.float32)


# ───────────────────────── color ─────────────────────────
def rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], dtype=np.float32) / 255.0


def rampa(colores, t):
    """Interpola una lista de colores en t ∈ [0, 1] (t puede ser una matriz)."""
    cs = np.stack([rgb(c) for c in colores])
    pos = np.linspace(0, 1, len(cs))
    t = np.clip(t, 0, 1)
    return np.stack([np.interp(t, pos, cs[:, k]) for k in range(3)], axis=-1).astype(np.float32)


def tierra_rgb(isla, d, luz, pal):
    """Tintas hipsométricas × relieve de Blender → imagen RGB uint8 (fila 0 al norte)."""
    ny, nx = luz.shape
    z = d["tierra"]
    zmax = float(z.max())
    fuera = np.empty((ny, nx, 3), dtype=np.uint8)
    som, lz = rgb(pal["sombra"]), rgb(pal["luz"])
    fz_y, fz_x = (z.shape[0] - 1) / (ny - 1), (z.shape[1] - 1) / (nx - 1)
    cols = np.arange(nx) * fz_x
    paso = 512
    for i in range(0, ny, paso):
        j = min(ny, i + paso)
        F, C = np.meshgrid(np.arange(i, j) * fz_y, cols, indexing="ij")
        zz = ndi.map_coordinates(z, [F, C], order=1)
        tinta = rampa(pal["tierra"], (np.maximum(zz, 0) / zmax) ** 0.62)
        L = luz[i:j]
        col = som + (tinta - som) * np.clip(L, 0, 1)[..., None] ** pal.get("gamma_sombra", 1.0)
        cla = np.clip((L - 1) * 2.2 * pal["brillo"], 0, 0.7)     # laderas que miran al sol
        col = col + (lz - col) * cla[..., None]
        fuera[i:j] = np.clip(col * 255 + 0.5, 0, 255).astype(np.uint8)
    return fuera


# ───────────────────────── veriles ─────────────────────────
def bandas(m, d, niveles, area_min_mm2=2.2):
    """Para cada nivel, la región «más hondo que el nivel» como trazado vectorial en mm de página."""
    import contourpy
    from matplotlib.path import Path
    X, Y = np.meshgrid(d["xs"], d["ys"])
    XM, YM = m.a_mm(X, Y)
    cg = contourpy.contour_generator(XM, YM, d["mar"], fill_type=contourpy.FillType.OuterOffset)
    fuera = []
    for n in niveles:
        pts, offs = cg.filled(-1e9, -float(n))
        vs, cs = [], []
        for p, o in zip(pts, offs):
            for a, b in zip(o[:-1], o[1:]):
                anillo = p[a:b]
                x, y = anillo[:, 0], anillo[:, 1]
                area = 0.5 * abs(np.dot(x[:-1], y[1:]) - np.dot(x[1:], y[:-1]))
                if area < area_min_mm2:
                    if a == 0:
                        break                    # polígono diminuto: se descarta con sus huecos
                    continue                     # hueco diminuto: se rellena
                vs.append(anillo)
                cs.append(np.r_[Path.MOVETO, np.full(len(anillo) - 2, Path.LINETO), Path.CLOSEPOLY].astype(np.uint8))
        fuera.append(Path(np.concatenate(vs), np.concatenate(cs)) if vs else None)
    return fuera


def trazado_tierra(m, pols_km):
    from matplotlib.path import Path
    vs, cs = [], []
    for p in pols_km:
        for anillo in [p.exterior, *p.interiors]:
            a = np.column_stack(m.a_mm(*np.asarray(anillo.coords).T))
            vs.append(a)
            cs.append(np.r_[Path.MOVETO, np.full(len(a) - 2, Path.LINETO), Path.CLOSEPOLY].astype(np.uint8))
    return Path(np.concatenate(vs), np.concatenate(cs))


# ───────────────────────── texto ─────────────────────────
def texto(ax, x, y, s, archivo, pt, color, tracking=0.0, alinea="centro", alfa=1.0, z=50):
    """Texto con interletrado (tracking en em), letra por letra para que quede vectorial e incrustado. Devuelve el ancho en mm."""
    from matplotlib.font_manager import FontProperties, get_font
    from matplotlib.ft2font import LoadFlags
    f = get_font(str(archivo))
    f.set_size(pt, 72)
    avances = []
    for ch in s:
        g = f.load_char(ord(ch), flags=LoadFlags.NO_HINTING)
        avances.append(g.linearHoriAdvance / 65536.0 * PT + tracking * pt * PT)
    ancho = sum(avances) - tracking * pt * PT
    x0 = x - ancho / 2 if alinea == "centro" else (x - ancho if alinea == "derecha" else x)
    fp = FontProperties(fname=str(archivo), size=pt)
    for ch, av in zip(s, avances):
        if ch != " ":
            ax.text(x0, y, ch, fontproperties=fp, color=color, ha="left", va="baseline", alpha=alfa, zorder=z)
        x0 += av
    return ancho


def bloque_titulo(ax, isla, pal, col, escala=1.0):
    c = ISLAS[isla]
    fx, fy = c["pos"]
    x, y = VX0 + fx * VW, VY0 + fy * VH
    ft, fs, fm = fuente("titulo"), fuente("texto"), fuente("medio")
    pt = c.get("pt", 56) * escala
    lineas = c["titulo"]
    anchos = []
    for i, ln in enumerate(lineas):
        yy = y + (len(lineas) - 1 - i) * pt * PT * 1.18
        anchos.append(texto(ax, x, yy, ln, ft, pt, col, tracking=0.20, alinea=c["alinea"]))
    w = max(anchos)
    yl = y - pt * PT * 0.52
    ax.plot([x - w * 0.5, x + w * 0.5], [yl, yl], color=col, lw=0.6, solid_capstyle="butt", zorder=50)
    ys = yl - 13.5 * escala * PT * 1.55
    texto(ax, x, ys, c.get("sub", "GALÁPAGOS · ECUADOR"), fm, 13.5 * escala, col, tracking=0.34, alinea=c["alinea"])
    yc = ys
    if c.get("sub2"):
        yc = ys - 10 * escala * PT * 1.9
        texto(ax, x, yc, c["sub2"], fs, 10 * escala, col, tracking=0.34, alinea=c["alinea"], alfa=0.85)
    if c.get("coord"):
        texto(ax, x, yc - 9 * escala * PT * 2.1, c["coord"], fs, 10 * escala, col, tracking=0.22, alinea=c["alinea"], alfa=0.9)


def pie(ax, pal, bati):
    col = pal["texto"]
    w = texto(ax, PAG_W / 2, 11.2, MARCA, fuente("medio"), 8.5, col, tracking=0.42)
    if EMBLEMA:
        dibujar_svg(ax, EMBLEMA, PAG_W / 2 - w / 2 - 9.0, 9.0, 6.5, col)
    texto(ax, PAG_W / 2, 5.0, CREDITOS.format(bati=BATI[bati]), fuente("texto"), 6.4, col, tracking=0.03, alfa=0.82)


def dibujar_svg(ax, ruta, x, y, alto_mm, color):
    """Punto de enchufe del emblema: dibuja los <path> de un SVG sencillo, de un solo color, con alto dado (mm)."""
    raise NotImplementedError("Aún no hay emblema: pásalo con --emblema cuando exista (ver LEEME)")


# ───────────────────────── lámina ─────────────────────────
def lamina(isla, paleta, ppp=75, rehacer_relieve=False, destino=None, rehacer_datos=False):
    import matplotlib
    matplotlib.use("Agg")
    matplotlib.rcParams.update({"pdf.fonttype": 42, "pdf.compression": 9, "path.simplify": False})
    from matplotlib import pyplot as plt
    from matplotlib.patches import PathPatch, Rectangle

    c, pal = ISLAS[isla], PALETAS[paleta]
    print(f"[{isla} · {paleta} · {ppp} ppp]")
    m, d = superficies(isla, rehacer=rehacer_datos)
    sol, cielo = relieve(isla, d, ppp, rehacer=rehacer_relieve)
    pols = tierra_en_marco(m, costa())

    fig = plt.figure(figsize=(PAG_W / 25.4, PAG_H / 25.4), facecolor=pal["papel"])
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, PAG_W)
    ax.set_ylim(0, PAG_H)
    ax.axis("off")
    ventana = Rectangle((VX0, VY0), VW, VH, transform=ax.transData)

    # mar: del bajo al fondo, cada nivel pinta encima «lo más hondo» (así no quedan rendijas entre bandas)
    niveles = [n for n in c["niveles"] if -n > float(d["mar"].min()) + 1]
    col_mar = rampa(pal["mar"], np.linspace(0, 1, len(niveles) + 1) ** pal.get("gamma_mar", 0.9))
    ax.add_patch(Rectangle((VX0, VY0), VW, VH, fc=col_mar[0], ec="none", zorder=1))
    grosor = pal.get("linea", 0.6)
    for i, tr in enumerate(bandas(m, d, niveles)):
        if tr is None:
            continue
        pp = PathPatch(tr, fc=col_mar[i + 1], ec="none", zorder=2 + i * 0.01)
        ax.add_patch(pp)
        pp.set_clip_path(ventana)
        ln = PathPatch(tr, fc="none", ec=pal["tinta"], lw=grosor, alpha=pal.get("linea_alfa", 0.9),
                       joinstyle="round", zorder=4)
        ax.add_patch(ln)
        ln.set_clip_path(ventana)

    # tierra: imagen (tintas × relieve) recortada por la costa vectorial
    img = tierra_rgb(isla, d, luz_relieve(d, sol, cielo, c, pal), pal)
    del sol, cielo
    costa_tr = trazado_tierra(m, pols)
    im = ax.imshow(img, extent=(VX0, VX0 + VW, VY0, VY0 + VH), interpolation="lanczos" if ppp < 200 else "none",
                   zorder=6, aspect="auto")
    recorte = PathPatch(costa_tr, transform=ax.transData)
    im.set_clip_path(recorte)
    orilla = PathPatch(costa_tr, fc="none", ec=pal.get("costa", pal["tinta"]), lw=pal.get("costa_lw", 1.35),
                       joinstyle="round", zorder=7)
    ax.add_patch(orilla)
    orilla.set_clip_path(ventana)

    # marco de papel, filete, título y pie
    for (x, y, w, h) in ((0, 0, PAG_W, VY0), (0, VY0 + VH, PAG_W, MARGEN), (0, 0, VX0, PAG_H), (VX0 + VW, 0, MARGEN, PAG_H)):
        ax.add_patch(Rectangle((x, y), w, h, fc=pal["papel"], ec="none", zorder=20))
    ax.add_patch(Rectangle((VX0, VY0), VW, VH, fc="none", ec=pal["tinta"], lw=0.7, zorder=21))
    # el título va en la tinta de la paleta o, si cae sobre mar oscuro, en claro
    fx, fy = c["pos"]
    jx = int(np.argmin(np.abs(d["xs"] - (fx - 0.5) * m.ancho)))
    jy = int(np.argmin(np.abs(d["ys"] - (fy - 0.5) * m.alto)))
    banda = int(np.sum(-np.asarray(niveles) > float(np.median(d["mar"][max(jy - 60, 0):jy + 60, max(jx - 200, 0):jx + 200]))))
    lum = lambda k: float(np.dot(k, [0.299, 0.587, 0.114]))
    opciones = [pal["texto"], pal.get("texto_claro", pal["papel"])]
    col_t = max(opciones, key=lambda h: abs(lum(rgb(h)) - lum(col_mar[banda])))
    bloque_titulo(ax, isla, pal, col_t)
    pie(ax, pal, str(d["fuente_bati"]))

    dest = pathlib.Path(destino) if destino else SALIDA
    dest.mkdir(parents=True, exist_ok=True)
    base = dest / f"{isla}-{paleta}"
    if ppp >= 200:
        fig.savefig(f"{base}.pdf", dpi=ppp, facecolor=pal["papel"])
    fig.savefig(f"{base}.png", dpi=VISTA_PX / (PAG_W / 25.4), facecolor=pal["papel"])
    plt.close(fig)
    print("  →", base)
    return base


def main():
    global EMBLEMA
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("isla", help="|".join(ISLAS) + "|serie|contactos")
    ap.add_argument("paleta", nargs="?", default=None, help="|".join(PALETAS) + "|todas (por defecto, la de la isla)")
    ap.add_argument("--ppp", type=int, default=75, help="resolución del relieve: 75 = borrador (solo vista PNG); 300 = impresión (PDF y vista)")
    ap.add_argument("--rehacer-relieve", action="store_true", help="vuelve a renderizar en Blender")
    ap.add_argument("--rehacer-datos", action="store_true", help="recalcula las superficies (p. ej. si GMRT ya responde)")
    ap.add_argument("--emblema", help="SVG del emblema de la marca")
    ap.add_argument("--destino", help="carpeta de salida (por defecto arte-mapas/mapas-islas/salida/)")
    a = ap.parse_args()
    EMBLEMA = a.emblema
    if a.isla == "serie":
        for i in SERIE:
            lamina(i, ISLAS[i]["paleta"], a.ppp, a.rehacer_relieve, a.destino, a.rehacer_datos)
    elif a.isla == "gmrt":                      # solo intenta bajar la batimetría fina de todas las islas
        for i in ISLAS:
            m = Marco(i)
            print(i, "ok" if gmrt(i, *m.limites(0.10), res_m=max(60, m.ancho * 1000 / 2600)) else "sin respuesta")
    elif a.isla == "contactos":
        contactos(a.destino)
    else:
        pals = list(PALETAS) if a.paleta == "todas" else [a.paleta or ISLAS[a.isla]["paleta"]]
        for i, p in enumerate(pals):
            lamina(a.isla, p, a.ppp, a.rehacer_relieve and i == 0, a.destino, a.rehacer_datos and i == 0)


def contactos(destino=None):
    raise NotImplementedError


if __name__ == "__main__":
    sys.exit(main())
