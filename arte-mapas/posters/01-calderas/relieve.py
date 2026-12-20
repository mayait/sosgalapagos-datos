# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Sombreado de un cuadro, con la misma luz y la misma escala de tono para todos.

Sol del noroeste (315°) a 28° con disco de 3°, sombras arrojadas reales y cielo difuso
(porción de cielo visible). No se normaliza cuadro por cuadro: Genovesa, de 76 m, queda
tan suave como es frente a Wolf. Usa el «resolution bumping» de la receta de la casa:
la forma grande del volcán va a 3,2× y el detalle (caldera, lavas) a 2,1×.
"""
import json
import math
from pathlib import Path

import numpy as np
from numba import njit, prange
from scipy.ndimage import gaussian_filter, label, zoom
from skimage.draw import polygon as relleno

from medir import AQUI, mosaico, recorte

LADO = 12000.0          # metros reales de cada cuadro, idéntico en todos
MARGEN = .22            # terreno calculado fuera del cuadro para que entren las sombras
AZ, EL, DISCO = 315., 28., 3.
EXAG, FINO, SIGMA_GEN = 3.2, .66, 1200.


@njit(parallel=True, fastmath=True)
def horizonte(z, px, az, alcance):
    """Tangente del ángulo del horizonte hacia el azimut az, en cada píxel."""
    ny, nx = z.shape
    out = np.zeros((ny, nx), np.float32)
    dx, dy = math.sin(az), -math.cos(az)
    zmax = z.max()
    for i in prange(ny):
        for j in range(nx):
            z0 = z[i, j]; t = 0.; d = 1.
            while d * px < alcance:
                y = i + dy * d; x = j + dx * d
                if y < 0 or x < 0 or y >= ny - 1 or x >= nx - 1:
                    break
                if (zmax - z0) / (d * px) < t:
                    break
                a = int(y); b = int(x); fy = y - a; fx = x - b
                h = (z[a, b] * (1 - fx) + z[a, b + 1] * fx) * (1 - fy) + (z[a + 1, b] * (1 - fx) + z[a + 1, b + 1] * fx) * fy
                v = (h - z0) / (d * px)
                if v > t:
                    t = v
                d += 1. if d < 24 else d / 24
            out[i, j] = t
    return out


def cuadro(lat, lon, n, exag=EXAG):
    """Devuelve (altura en m, luz de sol 0-1, cielo 0-1) de n × n px."""
    m = mosaico()
    nt = int(round(n * (1 + 2 * MARGEN)))
    nt += (nt - n) % 2
    k = (nt - n) // 2
    px = LADO / n
    z = recorte(m, lat, lon, LADO, nt, margen=(nt / n - 1) / 2)
    z = np.maximum(z, 0)
    fina = gaussian_filter(z, 20 / px)
    gen = gaussian_filter(z, SIGMA_GEN / px, truncate=3)
    r = (gen + FINO * (fina - gen)) * exag
    gy, gx = np.gradient(r, px)
    q = np.sqrt(1 + gx**2 + gy**2)
    az, el = math.radians(AZ), math.radians(EL)
    lam = np.clip((-gx * math.sin(az) * math.cos(el) + gy * math.cos(az) * math.cos(el) + math.sin(el)) / q, 0, None)
    vis = np.zeros_like(r); soles = (-1.2, -.6, 0, .6, 1.2)
    for s in soles:
        h = np.degrees(np.arctan(horizonte(r, px, math.radians(AZ + s), 12000.)))
        vis += np.clip((EL - h) / DISCO + .5, 0, 1) / len(soles)
    chico = zoom(r, .5, order=1); cielo = np.zeros_like(chico); na = 24
    for a in range(na):
        h = np.arctan(horizonte(chico, px * r.shape[0] / chico.shape[0], math.radians(a * 360 / na), 6000.))
        cielo += np.cos(h) ** 2 / na
    cielo = zoom(cielo, (r.shape[0] / chico.shape[0],) * 2, order=1)[:nt, :nt]
    c = slice(k, k + n)
    return z[c, c], (lam * vis / math.sin(el))[c, c].astype("f4"), cielo[c, c].astype("f4")


def mar(z, px):
    """Mar: zona a nivel cero que toca el borde del cuadro. Devuelve 0-1 con la orilla suavizada."""
    bajo = z < .6
    l, k = label(bajo)
    if not k:
        return np.zeros(z.shape, 'f4')
    ar = np.bincount(l.ravel()) * px * px
    toca = set(np.r_[l[0], l[-1], l[:, 0], l[:, -1]].tolist()) - {0}
    si = np.zeros(k + 1, bool)
    for i in toca:
        si[i] = ar[i] > 3e4
    agua = si[l]
    t, kt = label(~agua)                   # motas de tierra de una o dos celdas: ruido del modelo
    chicas = np.bincount(t.ravel()) * px * px < 9e3
    agua = agua | chicas[t]
    f = gaussian_filter(agua.astype('f4'), 26 / px)
    return np.clip((f - .5) * 24 / px + .5, 0, 1)


def zonas(z, q, n, nombre=''):
    """Fondo de la caldera (ocre) y lago (verde gris) dentro del borde medido."""
    px = LADO / n
    fondo = np.zeros((n, n), "f4"); agua = fondo.copy()
    if "poligono" not in q:
        return fondo, agua
    p = np.array(q["poligono"])
    rr, cc = relleno(n / 2 - p[:, 1] / px, n / 2 + p[:, 0] / px, (n, n))
    dentro = np.zeros((n, n), bool); dentro[rr, cc] = True
    if nombre == "Marchena":               # borde enterrado por la lava: el piso llega hasta el quiebre de pendiente
        dentro = gaussian_filter(dentro.astype("f4"), 250 / px) > .02
    zs = gaussian_filter(z, 45 / px)
    gy, gx = np.gradient(zs, px)
    pend = np.hypot(gx, gy)
    grande = q["mayor"] > 1500
    if grande:
        f = dentro & (pend < (.075 if nombre == "Marchena" else .13)) & (zs < q["fondo"] + (2.2 if nombre == "Marchena" else .95 if nombre == "Sierra Negra" else .62) * max(q["profundidad"], 60)) & (z > .6)
    else:
        f = dentro & (zs < q["fondo"] + .35 * q["profundidad"])
    l, k = label(f)
    if k:
        ar = np.bincount(l.ravel()); ar[0] = 0
        f = l == ar.argmax()               # solo el piso principal, no las terrazas
    f = gaussian_filter(f.astype("f4"), 40 / px if grande else 12 / px)
    fondo = np.clip((f - .5) * 40 / px / 1.2 + .5, 0, 1).astype("f4")
    if nombre in ("San Cristóbal", "Genovesa"):      # El Junco y Arcturus: el fondo es la laguna
        a = dentro & (zs < q["fondo"] + max(3.5, .10 * q["profundidad"]))
        a = gaussian_filter(a.astype("f4"), 14 / px)
        return np.zeros_like(fondo), np.clip((a - .5) * 34 / px + .5, 0, 1).astype("f4")
    # el Copernicus aplana los lagos: pendiente nula en el dato sin suavizar
    gy, gx = np.gradient(z, px)
    plano = gaussian_filter((np.hypot(gx, gy) < .0015).astype("f4"), 25 / px) > .6
    l, k = label(plano & dentro & (z > .6))
    if k:
        ar = np.bincount(l.ravel()) * px * px; ar[0] = 0
        a = np.isin(l, np.flatnonzero(ar > 1.2e4))
        a = gaussian_filter(a.astype("f4"), 18 / px)
        agua = np.clip((a - .4) * 12 + .5, 0, 1).astype("f4")
    return fondo, agua


def medidas():
    return json.loads((AQUI / "medidas.json").read_text())
