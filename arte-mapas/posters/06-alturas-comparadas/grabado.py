# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: ver LICENSE y NOTICE en la raíz del repositorio.
"""De la vista en alzado al dibujo a pluma: contorno, crestas interiores y trazos que bajan por la ladera en sombra.

Todo sale como polígonos rellenos (cada trazo engorda y adelgaza), en milímetros de la lámina.
"""
import math

import numpy as np
from numba import njit
from scipy import ndimage as ndi

PX = .15  # mm por píxel de los campos de cálculo
LUZ = np.array([-.78, -.38, .50])
LUZ = LUZ / np.linalg.norm(LUZ)


def tono(gu, gv, realce=5.0):
    """Oscuridad de 0 (a plena luz) a 1, con la luz arriba a la izquierda."""
    a, b = gu * realce, gv * realce
    s = (-a * LUZ[0] - b * LUZ[1] + LUZ[2]) / np.sqrt(1 + a * a + b * b)
    llano = np.clip(np.hypot(a, b) / .22, .3, 1)  # lo casi llano se deja respirar
    return np.clip((.74 - s) / .95, 0, 1) * llano


@njit(cache=True)
def _b(A, y, x):
    i, j = int(y), int(x)
    fy, fx = y - i, x - j
    return ((A[i, j] * (1 - fx) + A[i, j + 1] * fx) * (1 - fy) + (A[i + 1, j] * (1 - fx) + A[i + 1, j + 1] * fx) * fy)


@njit(cache=True)
def _sella(oc, y, x, r):
    i0, i1 = max(0, int(y - r)), min(oc.shape[0] - 1, int(y + r) + 1)
    j0, j1 = max(0, int(x - r)), min(oc.shape[1] - 1, int(x + r) + 1)
    for i in range(i0, i1 + 1):
        for j in range(j0, j1 + 1):
            if (i - y) ** 2 + (j - x) ** 2 <= r * r:
                oc[i, j] = 1


@njit(cache=True)
def _lineas(T, DX, DY, D, ok, salto, corte, sep0, sep1, semillas, paso, maxlargo, minlargo, lim):
    """Líneas de máxima pendiente con separación según el tono (Jobard y Lefer, simplificado)."""
    ny, nx = T.shape
    oc = np.zeros((2 * ny, 2 * nx), np.uint8)
    sal = np.empty((lim, 3), np.float32)
    ini = [0]
    n = 0
    bu = np.empty((2 * maxlargo + 2, 3), np.float32)
    for s in range(semillas.shape[0]):
        y0, x0 = semillas[s, 0], semillas[s, 1]
        if not ok[int(y0), int(x0)] or T[int(y0), int(x0)] < corte or oc[int(2 * y0), int(2 * x0)]:
            continue
        lados = np.zeros(2, np.int64)
        for sent in (0, 1):
            y, x = y0, x0
            sg = 1.0 if sent == 0 else -1.0
            d0 = D[int(y), int(x)]
            k = 0
            while k < maxlargo:
                dx, dy = _b(DX, y, x) * sg, _b(DY, y, x) * sg
                m = math.sqrt(dx * dx + dy * dy)
                if m < 1e-9 or m != m:
                    break
                xn, yn = x + dx / m * paso, y + dy / m * paso
                if not (1 <= xn < nx - 2 and 1 <= yn < ny - 2):
                    break
                i, j = int(yn), int(xn)
                if not ok[i, j] or not ok[i + 1, j] or not ok[i, j + 1]:
                    break
                d1 = D[i, j]
                if abs(d1 - d0) > salto:
                    break
                t = _b(T, yn, xn)
                if not t >= corte * .8 or oc[int(2 * yn), int(2 * xn)]:
                    break
                d0 = d1
                y, x = yn, xn
                if sent == 0:
                    bu[maxlargo + 1 + k, 0], bu[maxlargo + 1 + k, 1], bu[maxlargo + 1 + k, 2] = x, y, t
                else:
                    bu[maxlargo - 1 - k, 0], bu[maxlargo - 1 - k, 1], bu[maxlargo - 1 - k, 2] = x, y, t
                k += 1
            lados[sent] = k
        tot = lados[0] + lados[1] + 1
        if tot < minlargo:
            continue
        bu[maxlargo, 0], bu[maxlargo, 1], bu[maxlargo, 2] = x0, y0, T[int(y0), int(x0)]
        a = maxlargo - lados[1]
        if n + tot > lim:
            break
        for q in range(tot):
            X, Y, t = bu[a + q]
            sal[n, 0], sal[n, 1], sal[n, 2] = X, Y, t
            n += 1
            f = min(1.0, max(0.0, (t - corte) / (1 - corte)))
            _sella(oc, 2 * Y, 2 * X, 2 * (sep0 + (sep1 - sep0) * f ** .7))
        ini.append(n)
    return sal[:n], np.array(ini)


def ruido1(n, escala, rng):
    """Ruido suave de media 0 y desviación 1, con longitud de onda en puntos."""
    k = max(4, int(n / escala) + 4)
    p = rng.normal(size=k)
    return np.interp(np.linspace(0, k - 1.001, n), np.arange(k), ndi.gaussian_filter1d(p, .6))


def cinta(x, y, w):
    """Polilínea con ancho por punto → polígono cerrado."""
    dx, dy = np.gradient(x), np.gradient(y)
    m = np.hypot(dx, dy) + 1e-9
    nx, ny = -dy / m * w / 2, dx / m * w / 2
    return np.concatenate([np.c_[x + nx, y + ny], np.c_[x - nx, y - ny][::-1]])


def sombreado(V, ok, rng, fuerza=1.0, sep=(1.05, .36), ancho=(.07, .34), corte=.16, salto=250.0, giro=0.0):
    """Trazos de ladera. V es la vista; ok, dónde se puede dibujar (mismos píxeles). Devuelve polígonos en píxeles."""
    gu, gv = V['gu'], V['gv']
    T = campo_tono(V, ok) * fuerza
    r = ndi.zoom(rng.normal(size=(T.shape[0] // 34 + 4, T.shape[1] // 12 + 4)), (34, 12), order=3)[:T.shape[0], :T.shape[1]]
    T = np.where(T > .02, T + .055 * r, T)  # la mano no empieza a rayar siempre en la misma raya
    g2 = gu * gu + gv * gv
    DX, DY = -gu / V['n'], -g2
    m = np.sqrt(DX * DX + DY * DY) + 1e-9
    peso = ndi.gaussian_filter(ok.astype('f4'), 3) + 1e-4
    DX = ndi.gaussian_filter(np.nan_to_num(DX / m) * ok, 3) / peso
    DY = ndi.gaussian_filter(np.nan_to_num(DY / m) * ok, 3) / peso
    if giro:  # segunda pasada, cruzada
        c, s = math.cos(math.radians(giro)), math.sin(math.radians(giro))
        DX, DY = DX * c - DY * s, DX * s + DY * c
    ny, nx = T.shape
    cand = np.argwhere(ok[2:-3, 2:-3] & (T[2:-3, 2:-3] > corte)) + 2
    if len(cand) == 0:
        return []
    cand = cand[rng.permutation(len(cand))[:400000]].astype('f8') + rng.random((min(len(cand), 400000), 2)) * .9
    P, ini = _lineas(T.astype('f4'), DX.astype('f4'), DY.astype('f4'), np.nan_to_num(V['D'], nan=-1e6).astype('f4'), ok,
                     salto, corte, sep[0] / PX, sep[1] / PX, cand, 2.0, 220, 7, 6_000_000)
    sal = []
    for a, b in zip(ini[:-1], ini[1:]):
        x, y, t = P[a:b].T.astype('f8')
        n = len(x)
        if n > 5:
            x, y = ndi.gaussian_filter1d(x, 1.2, mode='nearest'), ndi.gaussian_filter1d(y, 1.2, mode='nearest')
        x = x + ruido1(n, 14, rng) * .22
        f = np.clip((t - corte) / (1 - corte), 0, 1)
        w = (ancho[0] + (ancho[1] - ancho[0]) * f ** 1.15) * (1 + .10 * ruido1(n, 8, rng))
        r = np.arange(n)
        punta = np.clip(np.minimum(r + .3, n - 1 - r + .3) / min(8, n / 2), 0, 1) ** .7
        sal.append(cinta(x, y, np.maximum(w * punta, .03) / PX))
    return sal


def campo_tono(V, ok):
    """Tono para rayar: la forma grande manda y el detalle matiza, sin manchas sueltas."""
    t = np.nan_to_num(tono(V['gu'], V['gv']))
    p = ok.astype('f4')
    g = ndi.gaussian_filter(t * p, 14) / (ndi.gaussian_filter(p, 14) + 1e-3)
    return (.5 * ndi.gaussian_filter(t, 1.2) + .5 * g).astype('f4')


def crestas(D, ok, umbral, minlargo):
    """Crestas interiores: donde la profundidad salta entre un píxel y el de encima. Lista de (x, y, salto)."""
    E = np.nan_to_num(D, nan=-1e9)
    J = np.zeros(D.shape, 'f4')
    J[:-1] = E[1:] - E[:-1]
    J[(J < umbral) | (J > 1e8) | ~ok] = 0
    abiertas, fin = [], []
    for j in range(J.shape[1]):
        zs = np.flatnonzero(J[:, j])
        usados = set()
        sigue = []
        for c in abiertas:
            y = c[-1][1]
            if len(c) > 3:
                y = y + np.clip((c[-1][1] - c[-4][1]) / 3, -4, 4)
            q = None
            if len(zs):
                k = np.abs(zs - y).argmin()
                if abs(zs[k] - y) <= 7 and zs[k] not in usados:
                    q = zs[k]
            if q is None:
                if j - c[-1][0] < 4:
                    sigue.append(c)
                else:
                    fin.append(c)
            else:
                usados.add(q)
                c.append((j, q, J[q, j]))
                sigue.append(c)
        sigue += [[(j, z, J[z, j])] for z in zs if z not in usados]
        abiertas = sigue
    fin += abiertas
    return [np.array(c, 'f8').T for c in fin if len(c) >= minlargo]
