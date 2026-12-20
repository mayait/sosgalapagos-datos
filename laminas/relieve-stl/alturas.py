# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Relieve en STL · alturas de cada pieza, en milímetros y listas para yeso.

Copernicus GLO-30 → alturas exageradas → detalle mínimo de 0,8 mm → escalón de costa → pendiente máxima.
"""
import glob
import json
import os
from functools import lru_cache

import numpy as np
import rasterio
from numba import njit
from rasterio.merge import merge
from scipy import ndimage as ndi

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(AQUI))
PIEZAS = json.load(open(os.path.join(AQUI, "piezas.json"), encoding="utf-8"))
DEM = os.environ.get("DEM_DIR", os.path.join(RAIZ, "geodatos", "descargas", "dem"))
MY, MX = 110574.0, 111320.0             # metros por grado cerca del ecuador
DETALLE = 0.8                           # mm: lo más fino que sale bien de un molde (ancho a media altura)
COSTA = 0.5                             # mm: escalón de la orilla; sin él las llanuras bajas se confunden con el mar
PENDIENTE = 78.0                        # grados; medida en la malla queda en 80° o menos
SIGMA_GEN = 1200.0


@lru_cache(1)
def mosaico():
    m, t = merge([rasterio.open(p) for p in sorted(glob.glob(os.path.join(DEM, "Copernicus_DSM_COG_10_*_DEM.tif")))], nodata=0)
    return np.clip(np.nan_to_num(m[0]), 0, None).astype(np.float32), t


def muestrea(lon, lat, orden=3):
    """Cota en la rejilla lon (columnas) × lat (filas)."""
    m, t = mosaico()
    r, c = (lat - t.f) / t.e - .5, (lon - t.c) / t.a - .5
    a, b = max(int(r[0]) - 8, 0), max(int(c[0]) - 8, 0)
    z = m[a:int(r[-1]) + 9, b:int(c[-1]) + 9]
    R, C = np.meshgrid((r - a).astype(np.float32), (c - b).astype(np.float32), indexing="ij")
    return np.clip(ndi.map_coordinates(z, [R, C], order=orden, mode="nearest"), 0, None).astype(np.float32)


@njit(cache=True)
def limita(z, L, dx, dy):
    """La mayor superficie que no pasa de `z` ni sube más de L (mm por mm) entre celdas vecinas."""
    H, W = z.shape
    a, b, d = np.float32(L * dx), np.float32(L * dy), np.float32(L * np.hypot(dx, dy))
    for _ in range(3):
        for i in range(H):
            for j in range(W):
                v = z[i, j]
                if j > 0: v = min(v, z[i, j - 1] + a)
                if i > 0:
                    v = min(v, z[i - 1, j] + b)
                    if j > 0: v = min(v, z[i - 1, j - 1] + d)
                    if j < W - 1: v = min(v, z[i - 1, j + 1] + d)
                z[i, j] = v
        for i in range(H - 1, -1, -1):
            for j in range(W - 1, -1, -1):
                v = z[i, j]
                if j < W - 1: v = min(v, z[i, j + 1] + a)
                if i < H - 1:
                    v = min(v, z[i + 1, j] + b)
                    if j > 0: v = min(v, z[i + 1, j - 1] + d)
                    if j < W - 1: v = min(v, z[i + 1, j + 1] + d)
                z[i, j] = v
    return z


def para_yeso(z_mm, tierra, dx, dy, informe):
    """Detalle mínimo, escalón de costa y pendiente máxima. z_mm: alturas ya exageradas y a escala."""
    s = (DETALLE / 2.355 / dy, DETALLE / 2.355 / dx)
    t = tierra.astype(np.float32)
    g = ndi.gaussian_filter(t, s)
    b = ndi.gaussian_filter(z_mm * t, s) / np.maximum(g, 1e-3)       # la altura no se diluye con el mar
    q = np.clip((g - .35) / .30, 0, 1)
    q = q * q * (3 - 2 * q)
    h = (q * (b + COSTA)).astype(np.float32)
    antes = h.copy()
    limita(h, np.tan(np.radians(PENDIENTE)), dx, dy)
    c = antes - h
    informe["recorte_pendiente_area_pct"] = round(float((c > .02).mean() * 100), 2)
    informe["recorte_pendiente_max_mm"] = round(float(c.max()), 2)
    informe["cumbre_antes_de_suavizar_mm"] = round(float((z_mm * t).max()), 2)
    return h


def componentes(m, vale):
    """Solo los grupos de celdas cuyo número de celdas cumple `vale`."""
    e, n = ndi.label(m)
    a = np.bincount(e.ravel(), minlength=n + 1)
    ok = vale(a)
    ok[0] = False
    return ok[e]


def caldera(clave, lado):
    """Cuadro del póster 01: misma caja de 12 km, misma exageración (3,2 la forma y 2,1 el detalle)."""
    P = PIEZAS["calderas"]
    nombre, lat, lon = P["sitios"][clave]
    n, k = 1024, 160                                                # celdas del cuadro y margen para los suavizados
    px = P["lado_m"] / n
    d = (np.arange(-k, n + k + 1) - n / 2) * px
    z = muestrea(lon + d / MX, lat - d / MY)
    mar = componentes(z < .6, lambda a: a * px * px > 3e5)
    mm = lado * 1000.0 / P["lado_m"] / 1000.0                       # mm de pieza por metro real
    c = lado / n
    # Una esquina de mar de menos de 3 mm de ancho (en la placa de 100) sería una púa en el molde: se rellena con el relieve vecino.
    ancho = ndi.distance_transform_edt(np.pad(mar, 1, mode="edge"))[1:-1, 1:-1] * c
    dentro = np.zeros_like(mar)
    dentro[k:-k, k:-k] = True
    e, _ = ndi.label(mar & dentro)
    m = ndi.maximum(ancho, e, np.arange(e.max() + 1)) if e.max() else np.zeros(1)
    area = np.bincount(e.ravel()) * c * c
    u = lado / 100                                                  # el mismo criterio en los dos tamaños
    pua = ((np.asarray(m) < 1.5 * u) | (area < 15 * u * u))[e] & (e > 0)
    if pua.any():
        v = ~ndi.binary_dilation(mar, iterations=int(.8 * u / c))
        z = np.where(ndi.binary_dilation(pua, iterations=int(1.2 * u / c)), z[tuple(ndi.distance_transform_edt(~v, return_distances=False, return_indices=True))], z)
        mar = mar & ~ndi.binary_dilation(pua, iterations=int(3 * u / c))
    # Mar que solo está fuera del cuadro: el canto sigue la tierra de la orilla del cuadro, sin mellas.
    q = np.clip(np.arange(len(z)), k, n + k)
    solo_fuera = mar & ~mar[np.ix_(q, q)]
    z = np.where(solo_fuera, z[np.ix_(q, q)], z)
    mar &= ~solo_fuera
    tierra = componentes(~mar, lambda a: a * c * c > .5)
    fina = ndi.gaussian_filter(z, 20 / px)
    gen = ndi.gaussian_filter(z, SIGMA_GEN / px, truncate=3, mode="nearest")
    r = (gen + P["detalle"] * (fina - gen)) * P["exag"]
    inf = {"nombre": nombre, "exageracion": P["exag"], "escala": round(1000 / mm), "tierra_min_m": None}
    g = para_yeso(r * mm, tierra, c, c, inf)
    h = g[k:-k, k:-k]
    inf["cota_de_la_base_mm"] = round(float(h.min()), 2)            # se apoya en su punto más bajo
    inf.pop("tierra_min_m")
    inf["mar_rellenado_mm2"] = round(float(area[np.unique(e[pua])].sum()) if pua.any() else 0.0, 1)
    b = h.min()
    return (h - b).astype(np.float32), (lado, lado), np.maximum(g - b, 0).astype(np.float32), inf


def isla(clave, lado, exag=None):
    P = PIEZAS["islas"]
    p = P["sitios"][clave]
    exag = exag or P["exag"]
    C, R = p["n"]
    n = 512
    wm, hm = C * p["loseta"] * MX, R * p["loseta"] * MY
    mm = lado / max(wm, hm)
    W, H = wm * mm, hm * mm
    lon = p["no"][0] + np.arange(C * n + 1) * p["loseta"] / n
    lat = p["no"][1] - np.arange(R * n + 1) * p["loseta"] / n
    z = muestrea(lon, lat, 1)
    dx, dy = W / (C * n), H / (R * n)
    mar = componentes(z < .6, lambda a: a * dx * dy / mm / mm > 3e5)
    tierra = componentes(~mar, lambda a: a * dx * dy > .5)
    e, _ = ndi.label(tierra)                                        # islas vecinas cortadas por el marco: fuera
    toca = np.unique(np.r_[e[0], e[-1], e[:, 0], e[:, -1]])
    tierra &= ~np.isin(e, toca[toca > 0])
    inf = {"nombre": p["nombre"], "exageracion": exag, "escala": round(1000 / mm),
           "marco": [round(float(v), 3) for v in (lon[0], lat[-1], lon[-1], lat[0])]}
    h = para_yeso(z * exag * mm, tierra, dx, dy, inf)
    i, j = np.unravel_index(h.argmax(), h.shape)
    inf["cumbre_lon_lat"] = [round(float(lon[j]), 3), round(float(lat[i]), 3)]
    return h, (W, H), (C, R), inf
