# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Terreno único (tierra + fondo marino) del archipiélago de Galápagos para las piezas de arte.

Baja los datos abiertos que falten a geodatos/descargas/arte/ (no va a git) y arma una
rejilla de alturas en proyección de Mercator:
  · Tierra: Copernicus GLO-30 (30 m).
  · Fondo marino: GMRT Synthesis (multihaz donde lo hay, GEBCO de fondo), teselas de 1°
    a ≈ 61 m, con su máscara de multihaz («topo-mask»).
  · Costa: OpenStreetMap (natural=coastline).

El fondo se suaviza con criterio: poco donde hay multihaz y más donde solo hay la rejilla
gruesa de fondo (≈ 450 m), para que no se vean píxeles ni terrazas. No se inventa detalle.

Uso:
    .venv/bin/python -I terreno.py descargar
    (las piezas llaman a `rejilla()` y `costa()`)
"""
import json
import math
import pathlib
import sys
import time
import os
import urllib.error
import urllib.request

import numpy as np
from scipy import ndimage as ndi

AQUI = pathlib.Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
DESC = RAIZ / "geodatos" / "descargas" / "arte"
AGENTE = "arte-galapagos/1.0"
R_TIERRA = 6378137.0

# Teselas de 1° que cubren las dos piezas
LONS = range(-93, -88)
LATS = range(-3, 3)
# Teselas de Copernicus con tierra
COP = [(la, lo) for la in (-2, -1, 0, 1) for lo in (-93, -92, -91, -90)]


def blender(guion, parametros):
    """Corre Blender sin ventana, de uno en uno y con todos los hilos: hace cola en un candado común a todos los mapas
    de arte para no saturar la máquina. Con ARTE_CANDADO=1 se asume que quien llama ya lo tiene."""
    import json
    import shutil
    import subprocess
    exe = "/Applications/Blender.app/Contents/MacOS/Blender"
    if not pathlib.Path(exe).exists():
        exe = shutil.which("blender") or "blender"
    orden = [exe, "-b", "--factory-startup", "-t", "0", "-P", str(guion), "--", json.dumps(parametros)]
    if not os.environ.get("ARTE_CANDADO") and pathlib.Path("/usr/bin/lockf").exists():
        orden = ["/usr/bin/lockf", "-k", "/tmp/art-galapagos-blender.lock"] + orden
    subprocess.run(orden, check=True, stdout=subprocess.DEVNULL)


def guardar_master(im, base, ppp):
    """Máster de imprenta junto al PNG: TIFF sin pérdida (LZW) y JPEG de calidad 97 sin submuestreo,
    los dos con el perfil sRGB incrustado y la resolución escrita. El JPEG va sobre blanco si hay alfa."""
    from PIL import Image, ImageCms
    icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    im.save(f"{base}.tif", compression="tiff_lzw", dpi=(ppp, ppp), icc_profile=icc)
    if im.mode == "RGBA":
        blanco = Image.new("RGB", im.size, (255, 255, 255))
        blanco.paste(im, mask=im.getchannel("A"))
        im = blanco
    im.convert("RGB").save(f"{base}.jpg", quality=97, subsampling=0, progressive=False, dpi=(ppp, ppp),
                           icc_profile=icc)


# ───────────────────────── descargas ─────────────────────────
def _bajar(url, destino, minimo=1000, intentos=8):
    if destino.exists() and destino.stat().st_size >= minimo:
        return True
    destino.parent.mkdir(parents=True, exist_ok=True)
    for i in range(intentos):
        try:
            pet = urllib.request.Request(url, headers={"User-Agent": AGENTE})
            with urllib.request.urlopen(pet, timeout=400) as r:
                datos = r.read()
            if len(datos) >= minimo:
                destino.write_bytes(datos)
                return True
        except urllib.error.HTTPError as e:
            if e.code in (403, 404):      # tesela de Copernicus sin tierra: no existe
                return False
            print("   reintento", destino.name, e.code)
        except Exception as e:  # el servidor de GMRT a veces responde vacío o corta
            print("   reintento", destino.name, type(e).__name__)
        time.sleep(4 + 3 * i)
    return False


def descargar():
    """GMRT (relieve y máscara de multihaz), Copernicus y costa OSM."""
    from concurrent.futures import ThreadPoolExecutor
    tareas = []
    for lo in LONS:
        for la in LATS:
            for capa, pref, minimo in (("topo", "gmrt", 100_000), ("topo-mask", "mask", 20_000)):
                url = ("https://www.gmrt.org/services/GridServer?"
                       f"minlongitude={lo}&maxlongitude={lo + 1}&minlatitude={la}&maxlatitude={la + 1}"
                       f"&format=geotiff&resolution=high&layer={capa}")
                tareas.append((url, DESC / "gmrt" / f"{pref}_{lo}_{la}.tif", minimo))
    for la, lo in COP:
        ns = "N" if la >= 0 else "S"
        nom = f"Copernicus_DSM_COG_10_{ns}{abs(la):02d}_00_W{abs(lo):03d}_00_DEM"
        tareas.append((f"https://copernicus-dem-30m.s3.amazonaws.com/{nom}/{nom}.tif",
                       DESC / "dem" / f"{nom}.tif", 1000))
    # primero el relieve (del centro hacia fuera) y Copernicus; al final, las máscaras
    tareas.sort(key=lambda t: (t[1].name.startswith("mask"), t[1].name.startswith("gmrt")))
    with ThreadPoolExecutor(6) as ex:
        res = list(ex.map(lambda t: (t[1].name, _bajar(*t)), tareas))
    for nom, ok in res:
        if not ok and not nom.startswith("Copernicus"):   # una tesela de Copernicus sin tierra no existe
            print("FALTA", nom)
    costa_json = DESC / "osm" / "costa.json"
    if not costa_json.exists():
        consulta = '[out:json][timeout:180];way["natural"="coastline"](-1.7,-92.3,1.9,-89.0);out geom;'
        _bajar("https://overpass-api.de/api/interpreter?data=" + urllib.request.quote(consulta), costa_json)


# ───────────────────────── proyección ─────────────────────────
def merc_y(lat):
    return np.log(np.tan(np.pi / 4 + np.radians(lat) / 2))


def merc_lat(y):
    return np.degrees(2 * np.arctan(np.exp(y)) - np.pi / 2)


class Marco:
    """Ventana en Mercator: centro, ancho en grados de longitud y proporción alto/ancho."""

    def __init__(self, lon_c, lat_c, ancho_grados, alto_sobre_ancho, nx):
        self.lon0 = lon_c - ancho_grados / 2
        self.lon1 = lon_c + ancho_grados / 2
        medio = math.radians(ancho_grados) * alto_sobre_ancho / 2
        yc = float(merc_y(lat_c))
        self.y0, self.y1 = yc - medio, yc + medio          # y1 = norte
        self.lat0, self.lat1 = float(merc_lat(self.y0)), float(merc_lat(self.y1))
        self.nx = int(nx)
        self.ny = int(round(nx * alto_sobre_ancho))
        self.ancho_km = math.radians(ancho_grados) * R_TIERRA / 1000.0   # en el ecuador

    def xy(self, lon, lat):
        """lon, lat → fracción (0–1) desde la esquina superior izquierda."""
        u = (np.asarray(lon, float) - self.lon0) / (self.lon1 - self.lon0)
        v = (self.y1 - merc_y(np.asarray(lat, float))) / (self.y1 - self.y0)
        return u, v

    def lonlat_px(self):
        lon = self.lon0 + (np.arange(self.nx) + 0.5) / self.nx * (self.lon1 - self.lon0)
        lat = merc_lat(self.y1 - (np.arange(self.ny) + 0.5) / self.ny * (self.y1 - self.y0))
        return lon, lat


# ───────────────────────── mosaicos ─────────────────────────
def _mosaico(patron_nombres, nodata_a_nan=True):
    import rasterio
    from rasterio.merge import merge
    fuentes = [rasterio.open(p) for p in patron_nombres if p.exists() and p.stat().st_size > 1000]
    datos, transf = merge(fuentes, nodata=np.nan, dtype="float32")
    for f in fuentes:
        f.close()
    return datos[0], transf


def _muestrear(datos, transf, lon, lat, orden=1):
    """Lee `datos` (lon/lat regular) en la rejilla destino, por bloques para no gastar memoria."""
    col = (lon - transf.c) / transf.a - 0.5
    fil = (lat - transf.f) / transf.e - 0.5
    sal = np.empty((lat.size, lon.size), np.float32)
    paso = 512
    for i in range(0, lat.size, paso):
        ff, cc = np.meshgrid(fil[i:i + paso], col, indexing="ij")
        sal[i:i + paso] = ndi.map_coordinates(datos, [ff, cc], order=orden, mode="nearest")
    return sal


def anillos_costa():
    """Costa de OSM unida en polígonos (shapely, lon/lat)."""
    from shapely.geometry import LineString
    from shapely.ops import polygonize, unary_union
    d = json.loads((DESC / "osm" / "costa.json").read_text())
    lineas = [LineString([(p["lon"], p["lat"]) for p in e["geometry"]])
              for e in d["elements"] if len(e.get("geometry", [])) >= 2]
    return list(polygonize(unary_union(lineas)))


def rejilla(marco, cache=None, suave_fondo_m=450.0, suave_multihaz_m=220.0):
    """Alturas (m, float32, fila 0 al norte) y máscara de tierra (0–1) del marco."""
    if cache and pathlib.Path(cache).exists():
        z = np.load(cache)
        return z["z"], z["tierra"]
    from rasterio import features
    from rasterio.transform import from_origin
    lon, lat = marco.lonlat_px()
    px_m = marco.ancho_km * 1000 / marco.nx
    quiere = lambda lo, la: (lo + 1 > marco.lon0 - 0.05 and lo < marco.lon1 + 0.05
                             and la + 1 > marco.lat0 - 0.05 and la < marco.lat1 + 0.05)
    pares = [(lo, la) for lo in LONS for la in LATS if quiere(lo, la)]

    # 1. Fondo marino (GMRT) y dónde hay multihaz
    g, tg = _mosaico([DESC / "gmrt" / f"gmrt_{lo}_{la}.tif" for lo, la in pares])
    hueco = ~np.isfinite(g)
    if hueco.any():   # huecos pequeños: el vecino más cercano
        idx = ndi.distance_transform_edt(hueco, return_distances=False, return_indices=True)
        g = g[tuple(idx)]
    fondo = _muestrear(g, tg, lon, lat, orden=1)
    del g
    m, tm = _mosaico([DESC / "gmrt" / f"mask_{lo}_{la}.tif" for lo, la in pares])
    multi = _muestrear(np.isfinite(m).astype(np.float32), tm, lon, lat, orden=1)
    del m
    # El borde de cada franja de multihaz es ruidoso: se encoge y se difumina la máscara
    s_px = suave_fondo_m / px_m
    multi = ndi.gaussian_filter((ndi.gaussian_filter(multi, s_px) > 0.75).astype(np.float32), 1.5 * s_px)
    fino = ndi.gaussian_filter(fondo, suave_multihaz_m / px_m)
    grueso = ndi.gaussian_filter(fondo, s_px)
    fondo = multi * fino + (1 - multi) * grueso
    del fino, grueso

    # 2. Tierra (Copernicus GLO-30) dentro de la costa de OSM
    nombres = []
    for la, lo in COP:
        ns = "N" if la >= 0 else "S"
        nombres.append(DESC / "dem" / f"Copernicus_DSM_COG_10_{ns}{abs(la):02d}_00_W{abs(lo):03d}_00_DEM.tif")
    c, tc = _mosaico(nombres)
    c = np.nan_to_num(c, nan=0.0)
    if px_m > 45:   # antes de remuestrear a menos detalle, se promedia para no hacer aliasing
        c = ndi.gaussian_filter(c, 0.5 * px_m / 30.0 * 0.6)
    cop = _muestrear(c, tc, lon, lat, orden=1)
    del c

    # Máscara de tierra con borde suave (se rasteriza al triple y se promedia)
    k = 3
    tr = from_origin(0, 0, 1.0 / k, 1.0 / k)
    pols = []
    for p in anillos_costa():
        u, v = marco.xy(*np.array(p.exterior.coords).T)
        pols.append({"type": "Polygon", "coordinates": [list(zip(u * marco.nx, -v * marco.ny))]})
    fina = features.rasterize(pols, out_shape=(marco.ny * k, marco.nx * k), transform=tr, fill=0,
                              default_value=1, dtype="uint8")
    tierra = fina.reshape(marco.ny, k, marco.nx, k).mean(axis=(1, 3)).astype(np.float32)
    del fina

    # 3. Unión: la costa es el cero. En tierra manda Copernicus (≥ 1 m); en el mar, GMRT (≤ −2 m),
    #    con la orilla llevada a poca agua para que no quede un escalón donde GMRT no tiene dato fino.
    dist = ndi.distance_transform_edt(tierra < 0.5) * px_m           # m hasta la costa
    mar = np.minimum(fondo, -2.0)
    orilla = np.clip(dist / 600.0, 0, 1)
    mar = np.minimum(mar, -2.0) * orilla + np.maximum(mar, -2.0 - dist * 0.05) * (1 - orilla)
    z = np.where(tierra >= 0.5, np.maximum(cop, 1.0), mar).astype(np.float32)
    if cache:
        pathlib.Path(cache).parent.mkdir(parents=True, exist_ok=True)
        np.savez(cache, z=z, tierra=tierra)
    return z, tierra


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "descargar":
        descargar()
    else:
        print(__doc__)
