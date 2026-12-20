# Art Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Terreno del cartel: marco geográfico, costa, máscaras y rejilla de alturas.

Datos (no van a git; se leen de donde ya están bajados, ver LEEME.md):
  · Relieve: Copernicus GLO-30 (DEM_DIR, teselas Copernicus_DSM_COG_10_*_DEM.tif).
  · Costa: OpenStreetMap natural=coastline (COSTA_OSM, respuesta JSON de Overpass).

Proyección: equirectangular con la escala de longitud corregida por cos(latitud
central). En el ecuador es casi conforme y basta para un cartel.
"""
import glob
import json
import math
import os
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi

AQUI = Path(__file__).resolve().parent
DEM_DIR = Path(os.environ.get("DEM_DIR", Path(os.environ.get("GEODATOS_DESCARGAS", "geodatos/descargas")) / "dem"))
COSTA_OSM = Path(os.environ.get(
    "COSTA_OSM", Path(os.environ.get("GEODATOS_DESCARGAS", "geodatos/descargas")) / "arte/osm/costa.json"))
KM_GRADO = 111.32


class Marco:
    """Recuadro del mapa: lon0–lon1 de ancho, borde norte lat1, W × H píxeles."""

    def __init__(self, lon0, lon1, lat1, W, H):
        self.lon0, self.lon1, self.lat1, self.W, self.H = lon0, lon1, lat1, W, H
        self.k = math.cos(math.radians(lat1 - (lon1 - lon0) * H / W / 2))
        self.dlon = (lon1 - lon0) / W                  # grados por píxel
        self.dlat = self.dlon * self.k
        self.lat0 = lat1 - H * self.dlat
        self.ancho_km = (lon1 - lon0) * KM_GRADO * self.k
        self.km_px = self.ancho_km / W

    def px(self, lon, lat):
        """lon/lat → (x, y) en píxeles del recuadro (y hacia abajo)."""
        return (np.asarray(lon) - self.lon0) / self.dlon, (self.lat1 - np.asarray(lat)) / self.dlat


# ───────────────────────── costa ─────────────────────────
_POLS = None


def poligonos():
    """Costa de OSM unida en polígonos (shapely, lon/lat)."""
    global _POLS
    if _POLS is None:
        from shapely.geometry import LineString
        from shapely.ops import polygonize, unary_union
        d = json.loads(COSTA_OSM.read_text())
        lineas = [LineString([(q["lon"], q["lat"]) for q in e["geometry"]])
                  for e in d["elements"] if len(e.get("geometry", [])) >= 2]
        _POLS = list(polygonize(unary_union(lineas)))
    return _POLS


def elegir(semillas):
    """Polígonos de la costa que contienen alguno de los puntos (lon, lat) dados."""
    from shapely.geometry import Point
    pts = [Point(*s) for s in semillas]
    return [p for p in poligonos() if any(p.contains(q) for q in pts)]


def mascara(pols, marco, W=None, H=None, k=3):
    """Máscara 0–1 con borde suave (rasteriza a k× y promedia). W, H: tamaño de salida."""
    from rasterio import features
    from rasterio.transform import from_origin
    W = W or marco.W
    H = H or marco.H
    sx, sy = W / marco.W, H / marco.H
    geos = []
    for p in pols:
        anillos = [p.exterior] + list(p.interiors)
        cc = []
        for a in anillos:
            x, y = marco.px(*np.array(a.coords).T)
            cc.append(list(zip(x * sx, -y * sy)))
        geos.append({"type": "Polygon", "coordinates": cc})
    if not geos:
        return np.zeros((H, W), np.float32)
    tr = from_origin(0, 0, 1.0 / k, 1.0 / k)
    fina = features.rasterize(geos, out_shape=(H * k, W * k), transform=tr, fill=0,
                              default_value=1, dtype="uint8")
    return fina.reshape(H, k, W, k).mean(axis=(1, 3)).astype(np.float32)


# ───────────────────────── relieve ─────────────────────────
def dem(marco, W, H):
    """Copernicus GLO-30 (m) muestreado en los vértices de una rejilla W × H que cubre el recuadro."""
    import rasterio
    from rasterio.merge import merge
    rutas = sorted(glob.glob(str(DEM_DIR / "Copernicus_DSM_COG_10_*_DEM.tif")))
    if not rutas:
        raise SystemExit(f"Faltan las teselas Copernicus en {DEM_DIR}. Ver LEEME.md.")
    m = 0.02
    caja = (marco.lon0 - m, marco.lat0 - m, marco.lon1 + m, marco.lat1 + m)
    fuentes = [rasterio.open(r) for r in rutas]
    mos, tr = merge(fuentes, bounds=caja, nodata=-9999)
    for f in fuentes:
        f.close()
    a = mos[0].astype(np.float32)
    a[(a < -100) | ~np.isfinite(a)] = 0
    a = np.maximum(a, 0)
    paso_m = marco.ancho_km * 1000 / (W - 1)
    a = ndi.gaussian_filter(a, max(0.5, 0.33 * paso_m / 30.0))   # antialias + ruido de vegetación
    lon = marco.lon0 + np.arange(W) * (marco.lon1 - marco.lon0) / (W - 1)
    lat = marco.lat1 - np.arange(H) * (marco.lat1 - marco.lat0) / (H - 1)
    col = (lon - tr.c) / tr.a - 0.5
    fil = (lat - tr.f) / tr.e - 0.5
    ff, cc = np.meshgrid(fil, col, indexing="ij")
    return ndi.map_coordinates(a, [ff, cc], order=1, mode="nearest").astype(np.float32)
