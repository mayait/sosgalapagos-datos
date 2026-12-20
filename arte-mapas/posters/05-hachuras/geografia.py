# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Costas (OpenStreetMap) y relieve (Copernicus GLO-30) llevados a milímetros de papel."""
import glob
import json
import os

import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.features import rasterize
from rasterio.merge import merge
from rasterio.transform import Affine
from rasterio.warp import Resampling, reproject
from scipy.ndimage import distance_transform_edt, gaussian_filter
from shapely.geometry import LineString, box
from shapely.ops import polygonize, unary_union

CRS = "+proj=merc +lon_0=-90.5 +datum=WGS84 +units=m"  # en el ecuador, Mercator casi no deforma
A_M = Transformer.from_crs("EPSG:4326", CRS, always_xy=True)
DATOS = os.environ.get("HACHURAS_DATOS", "/tmp/hach/datos")
DEM = os.environ.get("HACHURAS_DEM", os.environ.get("GEODATOS_DESCARGAS", "geodatos/descargas") + "/dem")


class Hoja:
    """Paso de longitud y latitud a milímetros de página (y hacia abajo)."""

    def __init__(self, escala, lon, lat, x_mm, y_mm):
        self.mm = escala / 1000.0  # metros de terreno por milímetro de papel
        cx, cy = A_M.transform(lon, lat)
        self.ox, self.oy = cx - x_mm * self.mm, cy + y_mm * self.mm

    def xy(self, lon, lat):
        x, y = A_M.transform(lon, lat)
        return (np.asarray(x) - self.ox) / self.mm, (self.oy - np.asarray(y)) / self.mm


def costas(hoja, area_min=0.02):
    """Polígonos de las islas en milímetros, de mayor a menor."""
    with open(os.path.join(DATOS, "osm_costa.json")) as f:
        vias = json.load(f)["elements"]
    lineas = [LineString([(p["lon"], p["lat"]) for p in v["geometry"]])
              for v in vias if len(v.get("geometry", [])) > 1]
    salida = []
    for p in polygonize(lineas):
        x, y = hoja.xy(*np.array(p.exterior.coords).T)
        q = type(p)(np.column_stack([x, y])).buffer(0)
        if q.area >= area_min:
            salida.append(q)
    return sorted(salida, key=lambda q: -q.area)


def relieve(hoja, isla, celda, sigma_m, recorte=None):
    """Cota suavizada (m) en una rejilla de `celda` mm que cubre la isla.

    El suavizado se normaliza con la máscara de tierra: así el mar (0 m) no inventa
    una pendiente alrededor de la costa.
    """
    x0, y0, x1, y1 = isla.bounds
    if recorte:
        x0, y0, x1, y1 = max(x0, recorte[0]), max(y0, recorte[1]), min(x1, recorte[2]), min(y1, recorte[3])
    m = 2.0
    x0, y0, x1, y1 = x0 - m, y0 - m, x1 + m, y1 + m
    nx, ny = int((x1 - x0) / celda) + 1, int((y1 - y0) / celda) + 1
    k = hoja.mm
    tr = Affine(celda * k, 0, hoja.ox + x0 * k, 0, -celda * k, hoja.oy - y0 * k)
    z = np.zeros((ny, nx), np.float32)
    inv = Transformer.from_crs(CRS, "EPSG:4326", always_xy=True)
    w, n = inv.transform(hoja.ox + x0 * k, hoja.oy - y0 * k)
    e, s = inv.transform(hoja.ox + x1 * k, hoja.oy - y1 * k)
    g = 0.01
    rutas = []
    for ruta in sorted(glob.glob(DEM + "/*_DEM.tif") + glob.glob(DATOS + "/N01*.tif")):
        with rasterio.open(ruta) as d:
            b = d.bounds
        if b.left < e and b.right > w and b.bottom < n and b.top > s:
            rutas.append(ruta)
    # primero se unen las teselas y luego se proyecta: si no, queda una costura en el ecuador
    a, ta = merge(rutas, bounds=(w - g, s - g, e + g, n + g), nodata=0)
    reproject(a[0], z, src_transform=ta, src_crs="EPSG:4326", dst_transform=tr, dst_crs=CRS,
              resampling=Resampling.bilinear)
    papel = Affine(celda, 0, x0, 0, celda, y0)
    tierra = rasterize([isla], (ny, nx), transform=papel, dtype=np.uint8).astype(np.float32)
    s = sigma_m / k / celda
    peso = gaussian_filter(tierra, s)

    def suave(sig):
        p = gaussian_filter(tierra, sig) if sig != s else peso
        return np.where(p > 1e-3, gaussian_filter(z * tierra, sig) / np.maximum(p, 1e-3), 0).astype(np.float32)

    dist = distance_transform_edt(tierra > 0).astype(np.float32) * celda
    return suave(s), suave(4.0 * s), dist, (x0, y0)


def lineas_de_agua(islas, pasos, marco, estorbos):
    """Líneas paralelas a la costa, cada vez más separadas. `pasos` en mm."""
    union = unary_union([i.buffer(0) for i in islas])
    caja = box(*marco)
    salida = []
    for d in pasos:
        # abrir y cerrar redondea las puntas como lo haría la mano del grabador
        p = union.buffer(1.9 * d, quad_segs=16).buffer(-1.5 * d, quad_segs=16).buffer(0.6 * d, quad_segs=16)
        partes = getattr(p, "geoms", [p])
        anillos = []
        for q in partes:
            anillos.append(q.exterior)
            anillos += [h for h in q.interiors if h.length > 60]
        lin = unary_union([LineString(r.coords) for r in anillos]).intersection(caja)
        if estorbos is not None:
            lin = lin.difference(estorbos)
        salida.append(lin)
    return salida
