# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Carta de 1953 en tinta de época · paso 2: de sombreado a tinta sobre papel.

El relieve se dibuja con achurado, como en la carta de FitzRoy: líneas continuas que bajan por la
máxima pendiente, en hileras y a distancia pareja; cuanto más fuerte la ladera, más gruesa la línea.
Las líneas se trazan una a una al tamaño de impresión (300 ppp); nada se amplía. Debajo va una
aguada litográfica suave con el grano de la piedra.

Las tintas se multiplican sobre el escaneo: la línea negra de 1953 queda encima, entera. Alrededor
de rótulos y cotas el trazo se adelgaza, como hacía el dibujante para no comerse la letra.

Con `levantado=True` la hoja se alumbra además como papel gofrado (la luz del paso 1).

Como módulo: `estampa(x0, y0, ancho, alto, escala, levantado)`. Suelto, para ver un recorte:
  python -I 02_tinta.py x0 y0 ancho alto escala 0|1 salida.png
"""
import os
import sys

import numpy as np
from numba import njit
from PIL import Image
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
RAIZ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 3))
W = os.path.join(RAIZ, "geodatos", "descargas", "hoja-antigua")
G = ndi.gaussian_filter

# Transmitancia de cada tinta (sRGB, 1 = no tiñe).
SOMBRA = np.array([0.375, 0.315, 0.275], np.float32)      # gris cálido, casi sepia
VERDE = np.array([0.81, 0.815, 0.66], np.float32)        # oliva apagado
PAPEL = np.array([0.965, 0.945, 0.925], np.float32)      # el escaneo está sobreexpuesto: se le devuelve el tono de papel
GRANO = ((1.0, 1.0), (2.1, -0.75))                        # ídem a doble resolución: diente de la piedra, ~0,25 mm
AGUADA, AGUADA_LEVANTADA, FUERZA_VERDE = 0.36, 0.20, 0.36
SOMBRA_PAPEL = 0.42                                       # lo más que oscurece la luz
N1, N2 = 1531, 1277                                      # dos losetas de grano de periodo distinto: no se repiten a la vista
_losetas, _cache, _achurado = {}, {}, {}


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


@njit(fastmath=True, cache=False)
def achura(dx, dy, cov, tierra, esc, sep, largo, semilla):
    """Traza el achurado de toda la zona. Devuelve la cobertura de tinta (0–255) en px de salida.

    Cada línea nace junto a la cabeza de su vecina, a `sep` px, y baja hasta `largo` px: así salen las
    hileras. Donde las laderas convergen, una línea se corta antes de pisar a otra; donde se abren,
    nacen líneas nuevas en el hueco."""
    np.random.seed(semilla)
    h, w = dx.shape
    H, A = int(h * esc), int(w * esc)
    dueno = np.zeros((H, A), np.int32)
    tinta = np.zeros((H, A), np.uint8)
    cola = np.empty((6_000_000, 2), np.float32)
    P = np.empty((400, 2), np.float32)
    nl = 0
    paso = 1.0
    rd = sep * 0.70
    R = int(rd) + 1
    malla = int(sep * 2.5)
    for sy in range(malla, H - malla, malla):
        for sx in range(malla, A - malla, malla):
            cola[0, 0], cola[0, 1] = sy, sx
            ini, fin = 0, 1
            while ini < fin:
                y, x = cola[ini]
                ini += 1
                lim = largo * (0.40 + 1.2 * np.random.random() ** 1.3)
                n = 0
                nl += 1
                while n < lim and n < 400:
                    iy, ix = int(y), int(x)
                    if iy < 4 or ix < 4 or iy >= H - 4 or ix >= A - 4 or dueno[iy, ix] != 0:
                        break
                    fy, fx = y / esc - 0.5, x / esc - 0.5
                    j, i = int(fy), int(fx)
                    if j < 0 or i < 0 or j >= h - 1 or i >= w - 1 or not tierra[j, i]:
                        break
                    v, u = fy - j, fx - i
                    gx = (dx[j, i] * (1 - u) + dx[j, i + 1] * u) * (1 - v) + (dx[j + 1, i] * (1 - u) + dx[j + 1, i + 1] * u) * v
                    gy = (dy[j, i] * (1 - u) + dy[j, i + 1] * u) * (1 - v) + (dy[j + 1, i] * (1 - u) + dy[j + 1, i + 1] * u) * v
                    m = np.sqrt(gx * gx + gy * gy)
                    if m < 0.0015:                          # llano: el papel se queda en blanco
                        break
                    P[n, 0], P[n, 1] = y, x
                    n += 1
                    y += paso * gy / m
                    x += paso * gx / m
                if n < 9:
                    continue
                # Pulso de la mano: la línea ondea una fracción de píxel y engorda o afina un poco.
                f1, f2 = np.random.random() * 6.28, np.random.random() * 6.28
                peso = 0.90 + 0.20 * np.random.random()
                for k in range(n):
                    y, x = P[k]
                    a, b = P[max(k - 2, 0)], P[min(k + 2, n - 1)]
                    ty, tx = b[0] - a[0], b[1] - a[1]
                    m = np.sqrt(tx * tx + ty * ty) + 1e-6
                    ny, nx = tx / m, -ty / m
                    for jj in range(int(y) - R, int(y) + R + 1):        # guarda la distancia con las demás
                        for ii in range(int(x) - R, int(x) + R + 1):
                            if 0 <= jj < H and 0 <= ii < A and (jj + 0.5 - y) ** 2 + (ii + 0.5 - x) ** 2 < rd * rd:
                                if dueno[jj, ii] == 0:
                                    dueno[jj, ii] = nl
                    j, i = int(y / esc), int(x / esc)
                    c = cov[j, i] / 255.0
                    if c > 0.03:
                        punta = min(1.0, (k + 1) / 5.0, (n - k) / 11.0)
                        r = 0.5 * sep * c * peso * punta * (1 + 0.14 * np.sin(k * 0.21 + f1)) + 0.10
                        o = 0.35 * np.sin(k * 0.13 + f2)
                        yy, xx = y + o * ny, x + o * nx
                        q = int(r) + 2
                        for jj in range(int(yy) - q, int(yy) + q + 1):
                            for ii in range(int(xx) - q, int(xx) + q + 1):
                                if 0 <= jj < H and 0 <= ii < A:
                                    t = r + 0.5 - np.sqrt((jj + 0.5 - yy) ** 2 + (ii + 0.5 - xx) ** 2)
                                    if t > 0:
                                        t = min(t, 1.0, 2 * r) * 255
                                        if t > tinta[jj, ii]:
                                            tinta[jj, ii] = int(t)
                    if fin < 5_999_990 and (k == 0 or k % 9 == 0):      # vecinas: primero, cabeza con cabeza
                        for lado in (-1.0, 1.0):
                            cola[fin, 0], cola[fin, 1] = y + lado * sep * ny, x + lado * sep * nx
                            fin += 1
                if fin < 5_999_990:                          # la hilera siguiente, con un respiro
                    cola[fin, 0], cola[fin, 1] = y + 2.5 * ty / m, x + 2.5 * tx / m
                    fin += 1
                if ini > 3_000_000:                          # recicla la cola
                    cola[:fin - ini] = cola[ini:fin].copy()
                    fin -= ini
                    ini = 0
    return tinta


def trama(esc):
    """Separación y largo del achurado, en px de salida: 0,47 mm y hasta 8 mm en un A0; en las islas
    más pequeñas se cierra hasta 0,36 mm, que es lo que una imprenta todavía separa bien."""
    return float(np.interp(esc, (0.37, 1.0), (4.2, 5.6))), float(np.interp(esc, (0.37, 1.0), (34, 62)))


def afila(carta, esc):
    """Al ampliar el escaneo el borde de la tinta se ablanda. Se empina sin salirse de los tonos que ya hay
    alrededor, así que no salen halos ni escalones; el papel, lejos de la tinta, no se toca."""
    fuerza = float(np.clip((esc - 1.08) * 4.5, 0, 2.2))
    if fuerza == 0:
        return carta
    n = 2 * int(round(1.1 * esc)) + 1
    cerca = suave(0.02, 0.15, G(np.clip((0.80 - carta.min(2)) / 0.45, 0, 1), 1.2 * esc))[..., None]
    nitida = np.empty_like(carta)
    for k in range(3):
        c = carta[..., k]
        nitida[..., k] = np.clip(c + fuerza * (c - G(c, 0.95 * esc)), ndi.minimum_filter(c, n), ndi.maximum_filter(c, n))
    return carta + cerca * (nitida - carta)


def achurado(esc):
    """Plancha de achurado de toda la zona, a la escala pedida (se guarda: solo depende del paso 1)."""
    if esc not in _achurado:
        ruta = os.path.join(W, "tinta", f"achurado_{esc}.npy")
        base = os.path.join(W, "tinta", "planchas.npz")
        if not os.path.exists(ruta) or os.path.getmtime(ruta) < max(os.path.getmtime(base), os.path.getmtime(__file__)):
            D = datos()
            np.save(ruta, achura(D["dx"], D["dy"], D["trazo"], D["tierra"], esc, *trama(esc), 1953))
        _achurado[esc] = np.load(ruta, mmap_mode="r")
    return _achurado[esc]


def datos():
    if not _cache:
        p = np.load(os.path.join(W, "tinta", "planchas.npz"))
        _cache.update({k: p[k] for k in p.files})
        _cache["img"] = Image.open(os.path.join(W, "escaneo", "carta1375_1953.jpg")).convert("RGB")
    return _cache


def campo(a, zona, X, Y, orden=1):
    """Muestrea una plancha (píxeles del escaneo) en las coordenadas de salida."""
    ox, oy = zona[0], zona[1]
    paso = X[1] - X[0]
    b = 4 + int(3 * paso)
    x0, x1 = max(int(X[0]) - ox - b, 0), min(int(X[-1]) - ox + b + 1, a.shape[1])
    y0, y1 = max(int(Y[0]) - oy - b, 0), min(int(Y[-1]) - oy + b + 1, a.shape[0])
    if x1 <= x0 or y1 <= y0:
        return np.zeros((len(Y), len(X)), np.float32)
    s = a[y0:y1, x0:x1].astype(np.float32)
    if paso > 1.1:                                           # al reducir, primero se promedia
        s = G(s, 0.42 * paso, mode="nearest")
    yy, xx = np.meshgrid(Y - oy - y0, X - ox - x0, indexing="ij")
    return ndi.map_coordinates(s, [yy, xx], order=orden, mode="constant", cval=0, prefilter=orden > 1)


def estampa(x0, y0, w, h, escala, levantado=True, margen=64, bits=8):
    """Trozo de lámina de w × h px que empieza en el punto (x0, y0) del escaneo, a `escala` px por px."""
    D = datos()
    # Rejilla absoluta en píxeles de salida, para que el grano case entre teselas.
    X0, Y0 = int(round(x0 * escala)) - margen, int(round(y0 * escala)) - margen
    Wm, Hm = w + 2 * margen, h + 2 * margen
    caja = (X0 / escala, Y0 / escala, (X0 + Wm) / escala, (Y0 + Hm) / escala)
    carta = np.asarray(D["img"].resize((Wm, Hm), Image.BICUBIC, box=caja), np.float32) / 255
    carta = np.clip(afila(carta, escala), 0, 1)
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
        # Reserva alrededor de la letra: densidad de tinta negra en el entorno (las curvas finas no cuentan).
        dens = G(negro, 9.0 * escala)
        letra = suave(0.08, 0.26, dens)
        reserva = 1 - 0.65 * letra

        mancha = ruido(Y0, X0, Hm, Wm, 51, ((5.0, 0.6), (19.0, 1.0)))
        a2 = lambda a, o=1: ndi.zoom(a, 2, order=o, grid_mode=True, mode="nearest")
        baja = lambda a: a.reshape(Hm, 2, Wm, 2).mean((1, 3))
        grano = baja(ruido(2 * Y0, 2 * X0, 2 * Hm, 2 * Wm, 71, GRANO))
        m1 = np.clip((ndi.shift(tierra, (0.5, 0.4), order=1) - 0.35) / 0.4, 0, 1)

        # El tinte ocre no es un relleno: más lavado en alto y al sol, más cargado abajo, y con grano.
        lavado = 0.30 * suave(0.0, 0.45, campo(D["verde"], zona, X, Y) / 255) + 0.25 * (1 - suave(0.0, 0.25, tono))
        tinte = np.clip(1 - lavado + 0.07 * mancha + 0.10 * grano, 0.3, 1.3)[..., None]
        claro = np.clip(carta.max(2), 0.75, 1)[..., None]
        sube = (1 - negro * gris)[..., None] * m1[..., None] * (claro - carta) * PAPEL
        rgb += sube * np.clip(1 - tinte, -0.3, 0.7)

        # Plancha de achurado.
        Z = achurado(escala)
        oy, ox = Y0 - int(round(zona[1] * escala)), X0 - int(round(zona[0] * escala))
        lin = np.zeros((Hm, Wm), np.float32)
        ya, yb, xa, xb = max(oy, 0), min(oy + Hm, Z.shape[0]), max(ox, 0), min(ox + Wm, Z.shape[1])
        if yb > ya and xb > xa:
            lin[ya - oy:yb - oy, xa - ox:xb - ox] = Z[ya:yb, xa:xb] / 255.0
        # Cerca de la letra la línea adelgaza; el diente del papel le come un poco el borde.
        lin = np.clip(lin * (1 + 0.16 * grano) - 0.50 * letra, 0, 1) * (1 - 0.40 * letra)
        # La línea se detiene a un par de píxeles de cada letra; en curvas y costa, apenas.
        lin *= 1 - suave(0.04, 0.30, G(negro, 1.5 * escala)) * (0.25 + 0.75 * suave(0.05, 0.15, dens))
        lin = G(lin, 0.35) * np.clip(0.88 + 0.05 * mancha, 0.6, 1) * m1
        # Aguada litográfica debajo: lleva el detalle fino del terreno, con el diente de la piedra.
        diente = 1 + 0.20 * grano + 0.05 * mancha
        aguada = np.clip(tono * reserva * (AGUADA_LEVANTADA if levantado else AGUADA) * diente, 0, 1) * m1

        tv = np.clip(verde * (1 + 0.22 * grano), 0, 1) * m1
        rgb *= 1 - (FUERZA_VERDE * tv)[..., None] * (1 - VERDE)
        rgb *= 1 - aguada[..., None] * (1 - SOMBRA)
        rgb *= 1 - lin[..., None] * (1 - SOMBRA)
    if levantado:
        luz = np.ones((Hm, Wm), np.float32)
        v = campo(D["luz"], zona, X, Y, 1)
        luz = np.where(v > 0, v / 128, luz)
        if tierra.max() > 0.01:
            luz = np.where(luz < 1, 1 - (1 - luz) * (1 - 0.60 * letra), luz)
        # Luz a ojo: se comprime por los dos lados, y la sombra vira a cálida, no a negro.
        luz = np.where(luz < 1, 1 - SOMBRA_PAPEL * np.tanh((1 - luz) / SOMBRA_PAPEL), 1 + 0.16 * np.tanh((luz - 1) / 0.16))
        # La misma luz rasante despierta la fibra.
        fib = ruido(Y0, X0, Hm, Wm, 13, ((1.1, 1.0), (3.0, 0.5)))
        luz = luz + 0.011 * (fib - ndi.shift(fib, (1.2, 1.2), order=1, mode="nearest"))
        rgb *= luz[..., None] ** np.array([0.88, 1.0, 1.10], np.float32)
    m = margen
    tope = 2 ** bits - 1
    return np.clip(rgb[m:-m, m:-m] * tope + 0.5, 0, tope).astype(np.uint8 if bits == 8 else np.uint16)


if __name__ == "__main__":
    x0, y0, w, h = map(int, sys.argv[1:5])
    Image.fromarray(estampa(x0, y0, w, h, float(sys.argv[5]), sys.argv[6] == "1")).save(sys.argv[7])
