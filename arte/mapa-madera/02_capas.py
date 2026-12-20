# Autoría: Universidad San Francisco de Quito (USFQ) · SOS Galápagos · Julián Maya <jamaya@usfq.edu.ec>
# Licencia: Apache-2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Calcula la geometría de las capas del mapa de madera: qué se corta en cada tablero.

De la batimetría (GMRT sobre GEBCO) salen 8 niveles de mar; de la costa de OpenStreetMap, las islas;
del Copernicus GLO-30, las curvas de nivel y las cotas. Todo se limpia para que un láser lo corte:
nada más fino que ANCHO_MIN, escalones mínimos entre capas, sin motas ni huecos diminutos.

Uso: .venv/bin/python -I 02_capas.py [--factor 0.5]
     --factor 0.5 calcula la versión reducida (400 × 300 mm): las tolerancias se aplican en milímetros
     reales de esa pieza, así que la geometría se simplifica más.
Deja salida/geom[-reducida]/capas.pkl (geometrías shapely en mm de la pieza grande).
"""
import argparse
import json
import pickle
import time

import numpy as np
import rasterio
import rasterio.features
import shapely
from affine import Affine
from contourpy import FillType, LineType, contour_generator
from scipy import ndimage as ndi
from shapely import affinity
from shapely.geometry import LineString, MultiLineString, MultiPolygon, Point, Polygon, box
from shapely.ops import linemerge, polygonize, unary_union

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))   # con «python -I» la carpeta del guion no entra sola
import comun as C  # noqa: E402

t0 = time.time()


def log(*a):
    print(f"[{time.time() - t0:6.1f}s]", *a, flush=True)


# ── Datos ───────────────────────────────────────────────────────────────────
def leer_batimetria():
    """Elevación (m, negativa bajo el mar) en la rejilla de GMRT; GEBCO rellena huecos y valores absurdos."""
    import netCDF4
    with rasterio.open(C.DESCARGAS / "bati" / "gmrt_high.tif") as r:
        g = r.read(1).astype("float32")
        tr = r.transform
    nc = netCDF4.Dataset(C.DESCARGAS / "bati" / "gebco2021.nc")
    ge = np.asarray(nc["elevation"][:], dtype="float32")
    la = np.asarray(nc["latitude"][:])
    lo = np.asarray(nc["longitude"][:])
    filas, cols = np.mgrid[0:g.shape[0], 0:g.shape[1]]
    lon = tr.c + (cols + 0.5) * tr.a
    lat = tr.f + (filas + 0.5) * tr.e
    fi = (lat - la[0]) / (la[1] - la[0])
    ci = (lon - lo[0]) / (lo[1] - lo[0])
    ge_en_g = ndi.map_coordinates(ge, [fi, ci], order=1, mode="nearest")
    malo = ~np.isfinite(g) | (g > 1800) | (g < -4600) | (np.abs(g - ge_en_g) > 1500)
    log(f"batimetría GMRT {g.shape}, rellenado con GEBCO: {malo.mean() * 100:.2f} %")
    g[malo] = ge_en_g[malo]
    return g, tr


def leer_costa():
    """Polígonos de tierra (lon, lat) a partir de las vías natural=coastline de OSM."""
    d = json.loads((C.DESCARGAS / "osm" / "costa_overpass.json").read_text())
    lineas = [LineString([(p["lon"], p["lat"]) for p in e["geometry"]]) for e in d["elements"] if len(e.get("geometry", [])) > 1]
    pols = list(polygonize(unary_union(linemerge(lineas))))
    log(f"costa OSM: {len(lineas)} vías → {len(pols)} islas e islotes")
    return pols


class Relieve:
    """Mosaico perezoso de las teselas Copernicus GLO-30."""

    def __init__(self):
        self.teselas = {}
        for f in sorted((C.DESCARGAS / "dem").glob("Copernicus_DSM_COG_10_*_DEM.tif")):
            with rasterio.open(f) as r:
                self.teselas[f.name] = (r.bounds, r.read(1).astype("float32"), r.transform)

    def muestrear(self, lon, lat):
        z = np.zeros(lon.shape, "float32")
        for b, a, tr in self.teselas.values():
            m = (lon >= b.left) & (lon < b.right) & (lat > b.bottom) & (lat <= b.top)
            if not m.any():
                continue
            ci = (lon[m] - tr.c) / tr.a - 0.5
            fi = (lat[m] - tr.f) / tr.e - 0.5
            z[m] = ndi.map_coordinates(a, [fi, ci], order=1, mode="nearest")
        return z

    def cumbre(self, lon, lat, radio_km):
        r = radio_km / 111.32
        mejor = (-1, lon, lat)
        for b, a, tr in self.teselas.values():
            if not (b.left - r <= lon <= b.right + r and b.bottom - r <= lat <= b.top + r):
                continue
            c0, c1 = sorted([int((lon - r - tr.c) / tr.a), int((lon + r - tr.c) / tr.a)])
            f0, f1 = sorted([int((lat + r - tr.f) / tr.e), int((lat - r - tr.f) / tr.e)])
            c0, f0 = max(c0, 0), max(f0, 0)
            sub = a[f0:f1, c0:c1]
            if sub.size == 0:
                continue
            i = np.unravel_index(np.argmax(sub), sub.shape)
            if sub[i] > mejor[0]:
                mejor = (float(sub[i]), tr.c + (c0 + i[1] + 0.5) * tr.a, tr.f + (f0 + i[0] + 0.5) * tr.e)
        return mejor


# ── Morfología por transformada de distancia (radios en píxeles) ────────────
def dilatar(m, r):
    return m if r <= 0 else ndi.distance_transform_edt(~m) <= r


def erosionar(m, r):
    return m if r <= 0 else ndi.distance_transform_edt(m) > r


def quitar_motas(m, area_px, conservar=None):
    et, n = ndi.label(m)
    if n == 0:
        return m
    areas = np.bincount(et.ravel())
    quita = areas < area_px
    quita[0] = False
    if conservar is not None:
        quita[np.unique(et[conservar])] = False
    return m & ~quita[et]


def vectorizar(m, x0, y0, px, suavizado=1.5, tolerancia=0.015):
    """Máscara → polígonos suaves (mm). El contorno pasa por el 50 % de la máscara desenfocada."""
    z = ndi.gaussian_filter(np.pad(m, 4).astype("float32"), suavizado)
    cg = contour_generator(z=z, fill_type=FillType.OuterOffset)
    puntos, saltos = cg.filled(0.5, 9.0)
    pols = []
    for pts, off in zip(puntos, saltos):
        pts = pts * px + (x0 + (0.5 - 4) * px, y0 + (0.5 - 4) * px)
        anillos = [pts[off[i]:off[i + 1]] for i in range(len(off) - 1)]
        if len(anillos[0]) < 4:
            continue
        p = Polygon(anillos[0], [a for a in anillos[1:] if len(a) >= 4])
        pols.append(p)
    g = unary_union([p if p.is_valid else p.buffer(0) for p in pols])
    return g.simplify(tolerancia, preserve_topology=True)


def limpiar_tierra(g, ancho_min):
    """Separa la tierra que se puede cortar (≥ ancho_min) de los islotes que pasan a grabado."""
    r = ancho_min / 2
    g = g.simplify(0.015).buffer(0.25, quad_segs=6).buffer(-0.25, quad_segs=6)       # cierra entrantes < 0,5 mm
    abierta = g.buffer(-r, quad_segs=6).buffer(r, quad_segs=6)
    cortable = g.intersection(abierta.buffer(0.3, quad_segs=6))                # deja el detalle fino de la costa
    cortable = unary_union([p for p in partes(cortable) if p.area >= ancho_min ** 2])
    resto = g.difference(cortable.buffer(0.08))
    islotes = [p for p in partes(resto) if p.area > 0.02 and (cortable.is_empty or p.distance(cortable) > 0.25)]
    return cortable, islotes


def partes(g):
    if g.is_empty:
        return []
    if isinstance(g, Polygon):
        return [g]
    return [p for p in getattr(g, "geoms", []) if isinstance(p, Polygon) and not p.is_empty]


# ── Un bloque de mar (ventana principal o recuadro) ─────────────────────────
def bloque(nombre, ventana, centro, bati, tr_bati, costa, dem, tol):
    px = C.PX
    pad = 4.0
    x0, y0 = ventana[0] - pad, ventana[1] - pad
    nx = int(round((ventana[2] - ventana[0] + 2 * pad) / px))
    ny = int(round((ventana[3] - ventana[1] + 2 * pad) / px))
    xs = x0 + (np.arange(nx, dtype="float32") + 0.5) * px
    ys = y0 + (np.arange(ny, dtype="float32") + 0.5) * px
    lon1, _ = C.mm_a_geo(xs, 0, ventana, centro)
    _, lat1 = C.mm_a_geo(0, ys, ventana, centro)
    lon, lat = np.meshgrid(lon1.astype("float64"), lat1.astype("float64"))

    # tierra
    caja_geo = box(lon1[0], lat1[0], lon1[-1], lat1[-1])
    cx, cy = (ventana[0] + ventana[2]) / 2, (ventana[1] + ventana[3]) / 2
    tierra = []
    for p in costa:
        if p.intersects(caja_geo):
            q = affinity.translate(affinity.scale(p, C.MM_GRADO, C.MM_GRADO, origin=(centro[0], centro[1])),
                                   cx - centro[0], cy - centro[1])
            tierra.append(q)
    tierra = unary_union(tierra)
    cortable, islotes = limpiar_tierra(tierra, tol["ancho"])
    log(f"{nombre}: tierra {len(partes(cortable))} piezas cortables, {len(islotes)} islotes a grabado")
    af = Affine(px, 0, x0, 0, px, y0)
    m_tierra = rasterio.features.rasterize([(cortable, 1)], out_shape=(ny, nx), transform=af, dtype="uint8").astype(bool)
    m_tierra_real = rasterio.features.rasterize([(tierra, 1)], out_shape=(ny, nx), transform=af, dtype="uint8", all_touched=True).astype(bool)

    # profundidad suavizada
    ci = (lon - tr_bati.c) / tr_bati.a - 0.5
    fi = (lat - tr_bati.f) / tr_bati.e - 0.5
    z = ndi.map_coordinates(np.minimum(bati, 0), [fi, ci], order=1, mode="nearest").astype("float32")
    del ci, fi
    z[m_tierra_real] = 0
    prof_fina = -ndi.gaussian_filter(z, tol["suave_fino"] / px)
    prof_gruesa = -ndi.gaussian_filter(z, tol["suave_grueso"] / px)
    del z

    # capas de mar, de la más somera (índice 7) a la más honda (índice 1)
    mascaras = {}
    previa = m_tierra
    for k in range(len(C.CORTES), 0, -1):
        corte = C.CORTES[len(C.CORTES) - k]
        prof = prof_fina if corte <= 500 else prof_gruesa
        escalon = (tol["anillo"] if k == len(C.CORTES) else tol["escalon"]) / px
        apoyo = dilatar(previa, escalon)
        m = (prof < corte) | apoyo
        r = tol["ancho"] / 2 / px
        m = erosionar(dilatar(m, r * 0.8), r * 0.8)            # cierre: sella ranuras estrechas
        m = dilatar(erosionar(m, r), r) | apoyo                # apertura: quita istmos < ancho mínimo
        m = quitar_motas(m, tol["pieza"] / px ** 2, conservar=previa)
        m = ~quitar_motas(~m, tol["hueco"] / px ** 2)
        mascaras[k] = m
        previa = m
        log(f"{nombre}: capa {k + 1} (< {corte} m) cubre {m.mean() * 100:.1f} %")

    geoms = {k: vectorizar(m, x0, y0, px) for k, m in mascaras.items()}

    # relieve: curvas de nivel y sombreado
    elev = dem.muestrear(lon, lat)
    elev = ndi.gaussian_filter(elev, 0.3 / px)
    curvas = {}
    interior = cortable.buffer(-0.45)
    cg = contour_generator(z=elev, line_type=LineType.Separate)
    for cota in range(tol["equidistancia"], 1800, tol["equidistancia"]):
        lineas = [LineString(l * px + (x0 + 0.5 * px, y0 + 0.5 * px)) for l in cg.lines(cota) if len(l) > 3]
        lineas = [l.simplify(0.03).intersection(interior) for l in lineas]
        trozos = []
        for l in lineas:
            for t in getattr(l, "geoms", [l]):
                if isinstance(t, LineString) and t.length > tol["curva_min"]:
                    trozos.append(t)
        if trozos:
            curvas[cota] = MultiLineString(trozos)
    log(f"{nombre}: {sum(len(c.geoms) for c in curvas.values())} curvas de nivel")
    return dict(ventana=ventana, centro=centro, tierra=cortable, islotes=islotes, mar=geoms, curvas=curvas)


CUMBRES = [  # nombre, lon, lat aproximadas, radio de búsqueda (km)
    ("Volcán Wolf", -91.35, 0.02, 8), ("Volcán Darwin", -91.28, -0.18, 8), ("Volcán Alcedo", -91.12, -0.43, 8),
    ("Sierra Negra", -91.17, -0.83, 10), ("Cerro Azul", -91.41, -0.92, 8), ("Volcán Ecuador", -91.55, -0.02, 5),
    ("La Cumbre", -91.55, -0.37, 9), ("Santiago", -90.77, -0.22, 9), ("Cerro Crocker", -90.33, -0.64, 8),
    ("San Joaquín", -89.50, -0.89, 8), ("Cerro Pajas", -90.46, -1.30, 6), ("Pinta", -90.76, 0.58, 5),
    ("Marchena", -90.47, 0.33, 6), ("Pinzón", -90.67, -0.61, 4), ("Española", -89.68, -1.37, 5),
    ("Santa Fe", -90.06, -0.82, 4), ("Genovesa", -89.96, 0.32, 3), ("Rábida", -90.71, -0.41, 3),
    ("Baltra", -90.27, -0.45, 4), ("Wolf", -91.815, 1.382, 3), ("Darwin", -92.003, 1.678, 3),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--factor", type=float, default=1.0)
    a = ap.parse_args()
    f = a.factor
    tol = dict(ancho=C.ANCHO_MIN / f, anillo=(C.ANILLO_COSTA if f == 1 else 0.9) / f, escalon=(C.ESCALON_MIN if f == 1 else 0.45) / f,
               pieza=C.PIEZA_MIN / f ** 2, hueco=C.HUECO_MIN / f ** 2,
               suave_fino=0.45 / f ** 0.5, suave_grueso=0.9 / f ** 0.5,
               equidistancia=200 if f == 1 else 400, curva_min=6.0 / f)
    destino = C.SALIDA / ("geom" if f == 1 else "geom-reducida")
    destino.mkdir(parents=True, exist_ok=True)

    bati, tr = leer_batimetria()
    costa = leer_costa()
    dem = Relieve()
    principal = bloque("principal", C.VENTANA, C.CENTRO, bati, tr, costa, dem, tol)
    recuadro = bloque("recuadro", C.REC_VENTANA, C.REC_CENTRO, bati, tr, costa, dem, tol)

    # ── huecos del paspartú ────────────────────────────────────────────────
    V = C.VENTANA
    tablero = box(0, 0, *C.TABLERO)
    muesca = box(V[0] - 1, C.REC_VENTANA[1] - C.REC_LISTON[1], C.REC_VENTANA[2] + C.REC_LISTON[0], V[3] + 1)
    lobulo = Point(C.ROSA_C).buffer(C.ROSA_R, quad_segs=64)
    lobulo = lobulo.union(box(V[0] - 1, V[1] - 1, C.ROSA_C[0], C.ROSA_C[1]))      # sin astilla en la esquina
    w_principal = box(*V).difference(muesca).difference(lobulo)
    w_principal = w_principal.buffer(4, quad_segs=24).buffer(-8, quad_segs=24).buffer(4, quad_segs=24)
    w_recuadro = box(*C.REC_VENTANA).buffer(-3, quad_segs=24).buffer(3, quad_segs=24)
    paspartu = tablero.difference(w_principal).difference(w_recuadro)

    # leyenda de profundidades: 8 ventanitas, cada una baja hasta su capa
    ley_w, ley_h, ley_sep = 14.0, 8.0, 4.5
    ley_x0 = V[2] - (8 * ley_w + 7 * ley_sep) - 1.0
    ley_y0 = C.P + 40.0
    leyenda = []
    for i in range(8):                                   # i = 0 la más somera (capa índice 7)
        x = ley_x0 + i * (ley_w + ley_sep)
        leyenda.append((7 - i, box(x, ley_y0, x + ley_w, ley_y0 + ley_h).buffer(-1.2).buffer(1.2, quad_segs=12)))

    # pasadores de registro: bajo la pestaña del marco; el quinto evita montar una capa volteada
    # En la reducida el pasador es de Ø 2 mm y va a 2,6 mm reales del borde: el galce del marco debe pisar 4 mm.
    d = 3.2 if f == 1 else 5.2
    diam = C.PASADOR if f == 1 else 2.0
    centros = [(d, d), (C.TABLERO[0] - d, d), (d, C.TABLERO[1] - d), (C.TABLERO[0] - d, C.TABLERO[1] - d), (C.TABLERO[0] * 0.36, d)]
    pasadores = [Point(c).buffer(diam / f / 2, quad_segs=16) for c in centros]

    capas = []
    for k in range(C.N_CAPAS):
        if k == 0:
            g = tablero
        elif k == C.N_CAPAS - 1:
            g = unary_union([paspartu, principal["tierra"].intersection(w_principal), recuadro["tierra"].intersection(w_recuadro)])
        else:
            g = unary_union([paspartu, principal["mar"][k].intersection(w_principal), recuadro["mar"][k].intersection(w_recuadro)])
        for capa_vista, rect in leyenda:
            if k > capa_vista:
                g = g.difference(rect)
        g = g.difference(unary_union(pasadores))
        g = g.buffer(0)
        capas.append(g)
        sueltas = [p for p in partes(g) if not p.intersects(paspartu.buffer(-1))]
        log(f"capa {k + 1}: {len(partes(g))} piezas ({len(sueltas)} sueltas), {sum(len(p.interiors) for p in partes(g))} huecos, "
            f"{sum(len(p.exterior.coords) + sum(len(i.coords) for i in p.interiors) for p in partes(g))} vértices")

    cumbres = {}
    for nombre, lon, lat, radio in CUMBRES:
        z, lo, la = dem.cumbre(lon, lat, radio)
        cumbres[nombre] = (lo, la, z)
        log(f"cumbre {nombre}: {z:.0f} m en {lo:.4f}, {la:.4f}")

    datos = dict(factor=f, tol=tol, capas=capas, paspartu=paspartu, w_principal=w_principal, w_recuadro=w_recuadro,
                 leyenda=leyenda, leyenda_caja=(ley_x0, ley_y0, ley_w, ley_h, ley_sep), pasadores=centros,
                 principal=principal, recuadro=recuadro, cumbres=cumbres)
    with open(destino / "capas.pkl", "wb") as fh:
        pickle.dump(datos, fh)
    log("listo:", destino / "capas.pkl")


if __name__ == "__main__":
    main()
