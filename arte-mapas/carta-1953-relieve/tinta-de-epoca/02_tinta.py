# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Carta de 1953 en tinta de época · paso 2: de sombreado a tinta sobre papel.

Estampa las planchas del paso 1 como una litografía a lápiz graso: la piedra graneada solo
toma tinta donde el lápiz la toca. No hay degradados: cada punto es tinta o papel, y el tono
sale de cuántos puntos hay. El grano se genera al tamaño de impresión (300 ppp), nunca se amplía.

Las tintas se multiplican sobre el escaneo, así que la línea negra de 1953 queda encima, entera.
Alrededor de rótulos y cotas el lápiz se aligera, como hacía el dibujante para no comerse la letra.

Se usa como módulo (`estampa(caja, escala)`) desde 03_laminas.py, o suelto para ver un recorte:
  python -I 02_tinta.py x0 y0 ancho alto escala salida.png
"""
import os
import sys

import numpy as np
from numba import njit, prange
from PIL import Image
from scipy import ndimage as ndi
from scipy.special import ndtr

Image.MAX_IMAGE_PIXELS = None
RAIZ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 3))
W = os.path.join(RAIZ, "geodatos", "descargas", "hoja-antigua")
G = ndi.gaussian_filter

# Transmitancia de cada tinta (sRGB, 1 = no tiñe).
SOMBRA = np.array([0.375, 0.315, 0.275], np.float32)      # gris cálido, casi sepia
VERDE = np.array([0.81, 0.815, 0.66], np.float32)        # oliva apagado
PAPEL = np.array([0.965, 0.945, 0.925], np.float32)      # el escaneo está sobreexpuesto: se le devuelve el tono de papel
TRAZO = ((1.15, 1.0), (2.3, -0.85))                       # (σ en px de salida, peso): banda de los trazos, ~0,5 mm
GRANO = ((1.0, 1.0), (2.1, -0.75))                        # ídem a doble resolución: diente de la piedra, ~0,25 mm
LAPIZ, AGUADA, FUERZA_VERDE = 0.86, 0.40, 0.36
N1, N2 = 1531, 1277                                      # dos losetas de grano de periodo distinto: no se repiten a la vista
_losetas, _cache = {}, {}


def suave(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def loseta(n, semilla, bandas):
    """Ruido periódico de varias octavas, con media 0 y desviación 1."""
    k = (n, semilla, bandas)
    if k not in _losetas:
        rng = np.random.default_rng(semilla)
        base = rng.standard_normal((n, n)).astype(np.float32)
        a = np.zeros((n, n), np.float32)
        for s, p in bandas:
            b = G(base, s, mode="wrap")                     # la misma base: la resta de dos σ da una banda
            a += p * b * s
        _losetas[k] = (a - a.mean()) / a.std()
    return _losetas[k]


def ruido(yy0, xx0, h, w, semilla, bandas):
    """Campo de ruido anclado a la lámina: dos teselas vecinas casan sin costura."""
    r = np.zeros((h, w), np.float32)
    for n, s in ((N1, semilla), (N2, semilla + 1)):
        t = loseta(n, s, bandas)
        r += t[np.ix_((np.arange(h) + yy0) % n, (np.arange(w) + xx0) % n)]
    return r / np.sqrt(2)


@njit(parallel=True, fastmath=True, cache=False)
def trazos(r, dx, dy, largo):
    """Arrastra el ruido a lo largo del trazo del lápiz (integral de línea)."""
    h, w = r.shape
    o = np.empty_like(r)
    for i in prange(h):
        for j in range(w):
            s, p = r[i, j], 1.0
            for signo in (-1.0, 1.0):
                y, x = float(i), float(j)
                for k in range(1, largo + 1):
                    a, b = int(y + 0.5), int(x + 0.5)
                    if a < 0 or b < 0 or a >= h or b >= w:
                        break
                    y += signo * dy[a, b]
                    x += signo * dx[a, b]
                    a, b = int(y + 0.5), int(x + 0.5)
                    if a < 0 or b < 0 or a >= h or b >= w:
                        break
                    q = 1.0 - k / (largo + 1.0)
                    s += q * r[a, b]
                    p += q
            o[i, j] = s / p
    return o


def datos():
    if not _cache:
        p = np.load(os.path.join(W, "tinta", "planchas.npz"))
        _cache.update({k: p[k] for k in p.files})
        _cache["img"] = Image.open(os.path.join(W, "escaneo", "carta1375_1953.jpg")).convert("RGB")
    return _cache


def campo(a, zona, X, Y, orden=1):
    """Muestrea una plancha (píxeles del escaneo) en las coordenadas de salida."""
    ox, oy = zona[0], zona[1]
    x0, x1 = max(int(X[0]) - ox - 4, 0), min(int(X[-1]) - ox + 5, a.shape[1])
    y0, y1 = max(int(Y[0]) - oy - 4, 0), min(int(Y[-1]) - oy + 5, a.shape[0])
    if x1 <= x0 or y1 <= y0:
        return np.zeros((len(Y), len(X)), np.float32)
    s = a[y0:y1, x0:x1].astype(np.float32)
    yy, xx = np.meshgrid(Y - oy - y0, X - ox - x0, indexing="ij")
    return ndi.map_coordinates(s, [yy, xx], order=orden, mode="constant", cval=0, prefilter=orden > 1)


def estampa(x0, y0, w, h, escala, margen=64):
    """Trozo de lámina de w × h px que empieza en el punto (x0, y0) del escaneo, a `escala` px por px."""
    D = datos()
    # Rejilla absoluta en píxeles de salida, para que el grano case entre teselas.
    X0, Y0 = int(round(x0 * escala)) - margen, int(round(y0 * escala)) - margen
    Wm, Hm = w + 2 * margen, h + 2 * margen
    caja = (X0 / escala, Y0 / escala, (X0 + Wm) / escala, (Y0 + Hm) / escala)
    carta = np.asarray(D["img"].resize((Wm, Hm), Image.BICUBIC, box=caja), np.float32) / 255
    # El escaneo sobreexpuesto dejó el negro en gris: se entinta de nuevo, en proporción a la tinta que ya hay.
    negro = np.clip((0.80 - carta.min(2)) / 0.45, 0, 1)
    gris = 1 - suave(0.10, 0.28, carta.max(2) - carta.min(2))   # el morado de los faros se queda como está
    rgb = carta * PAPEL * (1 - 0.34 * negro * gris)[..., None]

    X = (np.arange(Wm) + X0 + 0.5) / escala - 0.5
    Y = (np.arange(Hm) + Y0 + 0.5) / escala - 0.5
    zona = D["zona"]
    tierra = campo(D["tierra"], zona, X, Y)
    # Fibra del papel: muy leve, en toda la hoja.
    fibra = 0.010 * ruido(Y0, X0, Hm, Wm, 11, ((0.7, 1.0), (2.2, 0.8), (7.0, 0.6)))
    rgb *= (1 + fibra)[..., None]
    if tierra.max() > 0.01:
        tono = campo(D["tono"], zona, X, Y, 3) / 255
        verde = campo(D["verde"], zona, X, Y) / 255
        dx, dy = campo(D["dx"], zona, X, Y), campo(D["dy"], zona, X, Y)
        n = np.hypot(dx, dy) + 1e-6
        dx, dy = dx / n, dy / n

        # Reserva alrededor de la letra: densidad de tinta negra en el entorno (las curvas finas no cuentan).
        dens = G(negro, 9.0 * escala)
        letra = suave(0.08, 0.26, dens)
        tono = tono * (1 - 0.60 * letra)

        # El trazo del lápiz sigue la ladera. El ruido de partida es de banda estrecha, así que los
        # trazos salen repartidos de forma pareja, como en un achurado, y no en manchones.
        tr = trazos(ruido(Y0, X0, Hm, Wm, 31, TRAZO), dx.astype(np.float32), dy.astype(np.float32), 13)
        tr /= tr.std()
        mancha = ruido(Y0, X0, Hm, Wm, 51, ((5.0, 0.6), (19.0, 1.0)))
        a2 = lambda a, o=1: ndi.zoom(a, 2, order=o, grid_mode=True, mode="nearest")
        baja = lambda a: a.reshape(Hm, 2, Wm, 2).mean((1, 3))
        grano = ruido(2 * Y0, 2 * X0, 2 * Hm, 2 * Wm, 71, GRANO)
        umbral = ndtr((0.80 * grano + 0.60 * a2(tr)))      # campo gaussiano → rango 0–1
        t2 = a2(tono)
        m2 = np.clip((a2(ndi.shift(tierra, (0.5, 0.4), order=1)) - 0.35) / 0.4, 0, 1)
        # Plancha de lápiz: punto o papel, con el borde que deja la presión de la mano.
        lapiz = np.clip((LAPIZ * t2 - umbral) / 0.34 + 0.5, 0, 1) * suave(0.0, 0.10, t2)
        lapiz *= np.clip(0.88 + 0.05 * a2(mancha), 0.6, 1.0)
        lapiz = G(baja(lapiz * m2), 0.40)
        # Aguada litográfica debajo: lleva el detalle fino del terreno, con el diente de la piedra.
        diente = 1 + 0.16 * baja(grano) + 0.05 * mancha
        aguada = np.clip(tono * AGUADA * diente, 0, 1) * baja(m2)

        g3 = ruido(2 * Y0, 2 * X0, 2 * Hm, 2 * Wm, 91, GRANO)
        tv = np.clip((a2(verde) - ndtr(g3)) / 0.8 + 0.5, 0, 1) * suave(0.0, 0.25, a2(verde)) * m2
        rgb *= 1 - (FUERZA_VERDE * baja(tv))[..., None] * (1 - VERDE)
        rgb *= 1 - aguada[..., None] * (1 - SOMBRA)
        rgb *= 1 - lapiz[..., None] * (1 - SOMBRA)
    m = margen
    return np.clip(rgb[m:-m, m:-m] * 255 + 0.5, 0, 255).astype(np.uint8)


if __name__ == "__main__":
    x0, y0, w, h = map(int, sys.argv[1:5])
    Image.fromarray(estampa(x0, y0, w, h, float(sys.argv[5]))).save(sys.argv[6])
