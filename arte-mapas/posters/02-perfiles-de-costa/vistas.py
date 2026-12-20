# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: ver LICENSE y NOTICE en la raíz del repositorio.
"""Vistas de costa: trazado de rayos sobre el Copernicus GLO-30.

Para cada columna de la vista se marcha desde el mar hacia tierra y se guarda, por cada píxel
de la imagen, el primer punto de terreno que se ve (distancia, altura, pendientes). Con eso
`grabado.py` traza siluetas, crestas y líneas de buril. Nada se suaviza en la silueta.
"""
import os
import glob
import math
from pathlib import Path

import numpy as np
import rasterio
from numba import njit, prange
from rasterio.merge import merge
from scipy.ndimage import gaussian_filter, label

DEM = Path(os.environ.get("GEODATOS_DESCARGAS", "geodatos/descargas") + '/dem')
R = 6371000.0
MLAT = 110574.0   # m por grado de latitud en el ecuador
MLON = 111320.0   # m por grado de longitud (por cos lat)
OJO = 5.0         # m sobre el mar
MILLA = 1852.0


def cargar():
    """Mosaico completo, en metros; mar = 0. Devuelve z, z suavizado, lon0, lat0, paso."""
    fs = [rasterio.open(f) for f in sorted(glob.glob(str(DEM / '*_DEM.tif')))]
    z, t = merge(fs)
    z = np.nan_to_num(z[0].astype(np.float32))
    z[z < 0.5] = 0
    # fuera manchas sueltas del radar en el mar: menos de 12 píxeles
    lab, n = label(z > 0)
    tam = np.bincount(lab.ravel())
    z[(tam < 12)[lab]] = 0
    return z, gaussian_filter(z, 2.2), t.c + t.a / 2, t.f + t.e / 2, t.a


@njit(inline='always')
def bil(z, r, c):
    i = int(r)
    j = int(c)
    if i < 0 or j < 0 or i >= z.shape[0] - 1 or j >= z.shape[1] - 1:
        return 0.0
    u = r - i
    v = c - j
    return (z[i, j] * (1 - u) + z[i + 1, j] * u) * (1 - v) + (z[i, j + 1] * (1 - u) + z[i + 1, j + 1] * u) * v


@njit(parallel=True)
def trazar(z, zs, lon0, lat0, paso, olat, olon, az0, daz, nx, dalt, ny, dmax, ds):
    """Columna x → azimut az0 + x·daz. Fila y → ángulo de elevación y·dalt (0 = horizontal).

    D: distancia del terreno visto (m); H: altura; T: pendiente a lo ancho (dh/dt, zs);
    F: pendiente hacia el fondo (dh/dd, zs). S: ángulo máximo por columna (silueta exacta).
    """
    D = np.full((ny, nx), np.inf, np.float32)
    H = np.zeros((ny, nx), np.float32)
    T = np.zeros((ny, nx), np.float32)
    F = np.zeros((ny, nx), np.float32)
    S = np.zeros(nx, np.float64)
    clat = math.cos(math.radians(olat))
    for x in prange(nx):
        a = az0 + x * daz
        sa, ca = math.sin(a), math.cos(a)
        top = 0.0
        yn = 0
        d = 300.0
        while d < dmax:
            e = d * sa
            n = d * ca
            r = (olat + n / MLAT - lat0) / -paso
            c = (olon + e / (MLON * clat) - lon0) / paso
            h = bil(z, r, c)
            if h > 0.5:
                ang = math.atan2(h - d * d / (2 * R) - OJO, d)
                if ang > top:
                    top = ang
                    ye = int(ang / dalt)
                    if ye >= ny:
                        ye = ny - 1
                    if ye >= yn:
                        g = 45.0
                        kr = 1 / (MLAT * paso)
                        kc = 1 / (MLON * clat * paso)
                        hr = bil(zs, r + sa * g * kr, c + ca * g * kc)
                        hl = bil(zs, r - sa * g * kr, c - ca * g * kc)
                        hf = bil(zs, r - ca * g * kr, c + sa * g * kc)
                        hn = bil(zs, r + ca * g * kr, c - sa * g * kc)
                        for y in range(yn, ye + 1):
                            D[y, x] = d
                            H[y, x] = h
                            T[y, x] = (hr - hl) / (2 * g)
                            F[y, x] = (hf - hn) / (2 * g)
                        yn = ye + 1
            d += ds
        S[x] = top
    return D, H, T, F, S


def rumbo(olat, olon, lat, lon):
    """(azimut en grados, distancia en metros) del observador al punto."""
    e = (lon - olon) * MLON * math.cos(math.radians(olat))
    n = (lat - olat) * MLAT
    return math.degrees(math.atan2(e, n)) % 360, math.hypot(e, n)


def cuadrante(az):
    """Rumbo por cuadrantes, como en las cartas: N 60° E."""
    az = round(az) % 360
    if az in (0, 90, 180, 270):
        return {0: 'N', 90: 'E', 180: 'S', 270: 'O'}[az]
    ns = 'N' if az < 90 or az > 270 else 'S'
    eo = 'E' if az < 180 else 'O'
    g = {0: az, 1: 180 - az, 2: az - 180, 3: 360 - az}[az // 90]
    return f'{ns} {g}° {eo}'


def cumbre(dem, lat, lon, radio=4000):
    """Máximo del DEM a menos de `radio` metros del punto aproximado."""
    z, _, lon0, lat0, p = dem
    r, c = int((lat0 - lat) / p), int((lon - lon0) / p)
    k = int(radio / (p * MLAT))
    w = z[r - k:r + k + 1, c - k:c + k + 1]
    i, j = np.unravel_index(w.argmax(), w.shape)
    return lat0 - (r - k + i) * p, lon0 + (c - k + j) * p, float(w[i, j])
