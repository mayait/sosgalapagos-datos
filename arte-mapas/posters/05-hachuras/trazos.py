# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""El grabador: hachuras que bajan por la pendiente, trazo a trazo.

1. Curvas de nivel auxiliares. La equidistancia no es fija: se duplica donde la ladera es más
   empinada, para que cada hilera de trazos mida de 1 a 3 mm de papel. No se imprimen.
2. Desde cada curva nacen trazos a distancias casi iguales, que siguen la máxima pendiente hasta la
   curva siguiente. Si dos se acercan demasiado, uno se corta; donde queda un hueco, nace otro.
3. El grosor sale de la pendiente (Lehmann) y de la luz del noroeste (Dufour).
"""
import contourpy
import numpy as np
from numba import njit
from scipy.ndimage import gaussian_filter, label, maximum

W_MIN, W_MAX = 0.06, 0.45  # mm
BASE = 10.0  # m, la equidistancia más fina


def campos(z, zancho, celda, mm, p):
    """Gradiente (m por mm), pendiente en grados y tono 0–1."""
    # en las faldas suaves manda la forma grande del volcán; en lo empinado, el detalle
    gy, gx = np.gradient(z, celda)
    k = np.clip((np.degrees(np.arctan(np.hypot(gx, gy) / mm)) - 4) / 9, 0, 1)
    k = gaussian_filter(k, 0.5 / celda)
    z = (k * z + (1 - k) * zancho).astype(np.float32)
    gy, gx = np.gradient(z, celda)
    g = np.hypot(gx, gy)
    pend = np.degrees(np.arctan(g / mm)).astype(np.float32)
    # en los llanos solo se graba lo que es ladera de verdad: se borran las manchas sueltas que
    # rozan el corte sin llegar a ninguna cuesta
    eti, n = label(pend > p["corte"])
    tope = maximum(pend, eti, np.arange(n + 1))
    area = np.bincount(eti.ravel()) * celda * celda
    pend = np.where(((tope > p["corte"] * 1.9) & (area > 2.0))[eti], pend, 0).astype(np.float32)
    by, bx = np.gradient(zancho, celda)
    # luz oblicua del noroeste (y va hacia abajo): +1 = ladera que mira al sureste, en sombra
    def sombra(ax, ay):
        n = np.hypot(ax, ay) + 1e-6
        return (-(ax + ay) / np.sqrt(2) / n)
    s = 0.6 * sombra(gx, gy) + 0.4 * sombra(bx, by)
    s = np.clip(s, -1, 1)
    leh = np.clip((pend - p["corte"]) / (p["llena"] - p["corte"]), 0, 1) ** p["gamma"]
    u = 0.5 + 0.5 * s
    luz = p["claro"] + (p["oscuro"] - p["claro"]) * u ** p["curva_luz"]
    tono = np.clip(leh * luz + 0.02, 0, 1)
    tono = gaussian_filter(tono, 0.25 / celda)
    # equidistancia local: potencia de dos
    ga = gaussian_filter(g, 0.8 / celda)
    nivel = np.clip(np.round(np.log2(np.maximum(ga * p["largo"], BASE) / BASE)), 0, 6).astype(np.int8)
    # las hileras ondulan: la curva auxiliar sigue una cota con ruido suave, no la exacta, y así las
    # hachuras no dibujan terrazas
    r = gaussian_filter(np.random.default_rng(7).standard_normal(z.shape).astype(np.float32), 1.5 / celda)
    zh = (z + r / r.std() * 0.30 * np.maximum(ga * p["largo"], BASE)).astype(np.float32)
    return z, zh, gx.astype(np.float32), gy.astype(np.float32), pend, tono.astype(np.float32), nivel


@njit(cache=True, fastmath=True, nogil=True)
def _bil(a, i, j):
    i0 = int(i); j0 = int(j)
    fi = i - i0; fj = j - j0
    return ((a[i0, j0] * (1 - fj) + a[i0, j0 + 1] * fj) * (1 - fi)
            + (a[i0 + 1, j0] * (1 - fj) + a[i0 + 1, j0 + 1] * fj) * fi)


@njit(cache=True, fastmath=True, nogil=True)
def _sep(t, sep):
    """Abiertos a la luz, apretados a media sombra; en lo oscuro se abren para que quepa la tinta."""
    return sep * (1.45 - 0.55 * min(1.0, t * 3.0)) if t < 0.45 else sep * (0.90 + 0.80 * (t - 0.45))


@njit(cache=True, fastmath=True, nogil=True)
def _ancho_sep(t, wmax, sep):
    """Del tono (tinta que cubre el papel) al grosor y la separación entre ejes."""
    d = _sep(t, sep)
    w = t * d
    if w < W_MIN:
        w = W_MIN
    if w > 0.74 * d:
        w = 0.74 * d
    if w > wmax:
        w = wmax
    return w, d


@njit(cache=True, fastmath=True, nogil=True)
def _cerca(x, y, r, yo, cab, sig, px, py, pid, cb, ncx, ncy):
    ci = int(y / cb); cj = int(x / cb); k = int(r / cb) + 1
    r2 = r * r
    for a in range(max(0, ci - k), min(ncy, ci + k + 1)):
        for b in range(max(0, cj - k), min(ncx, cj + k + 1)):
            q = cab[a, b]
            while q >= 0:
                if pid[q] != yo:
                    dx = px[q] - x; dy = py[q] - y
                    if dx * dx + dy * dy < r2:
                        return True
                q = sig[q]
    return False


@njit(cache=True, nogil=True)
def grabar(semx, semy, semz, modo, z, gx, gy, pend, tono, nivel, dist, libre, celda,
           corte, sep, wmax, largo, semilla, maxpts):
    """Lanza las semillas en orden. Devuelve puntos (x, y, ancho) y el arranque de cada trazo."""
    np.random.seed(semilla)
    ny, nx = z.shape
    cb = 0.25
    ncy = int(ny * celda / cb) + 2; ncx = int(nx * celda / cb) + 2
    cab = np.full((ncy, ncx), -1, np.int32)
    sig = np.empty(maxpts, np.int32); px = np.empty(maxpts, np.float32); py = np.empty(maxpts, np.float32)
    pw = np.empty(maxpts, np.float32); pid = np.empty(maxpts, np.int32)
    ini = [0]
    n = 0; h = 0.07
    tx = np.empty(400, np.float32); ty = np.empty(400, np.float32)
    ux = np.empty(400, np.float32); uy = np.empty(400, np.float32)
    nt = 0
    for s in range(len(semx)):
        x0 = semx[s]; y0 = semy[s]
        i = y0 / celda; j = x0 / celda
        if i < 1 or j < 1 or i > ny - 3 or j > nx - 3:
            continue
        if not libre[int(i + .5), int(j + .5)] or dist[int(i + .5), int(j + .5)] < 0.22:
            continue
        p0 = _bil(pend, i, j)
        if p0 < corte:
            continue
        # cerca del corte los trazos ralean en vez de acabarse en una línea
        if p0 < corte * 1.6 and np.random.random() > 0.12 + 1.5 * (p0 - corte) / corte:
            continue
        w0, d0 = _ancho_sep(_bil(tono, i, j), wmax, sep)
        # hacia el llano las hachuras se van abriendo hasta desaparecer
        d0 *= 1.0 + 1.1 * max(0.0, 1.0 - (p0 - corte) / 1.6)
        if _cerca(x0, y0, max(w0 + 0.07, d0 * (0.62 if modo[s] == 0 else 0.80)), -1, cab, sig, px, py, pid, cb, ncx, ncy):
            continue
        eq = BASE * 2.0 ** nivel[int(i + .5), int(j + .5)]
        z0 = semz[s] if modo[s] == 0 else _bil(z, i, j)
        suelo = (np.floor(z0 / eq - 0.02)) * eq
        techo = suelo + eq
        # las hileras no acaban a ras: unos trazos se quedan cortos y otros pasan la curva
        suelo -= eq * (0.30 * np.random.random() - 0.12); techo += eq * (0.2 * np.random.random() - 0.1)
        Lmax = largo * 2.4 * (0.85 + 0.3 * np.random.random())
        # hacia abajo, y en los trazos de relleno también hacia arriba
        nu = 0; nd = 0
        for sentido in (0, 1):
            if sentido == 1 and modo[s] == 0:
                break
            x = x0; y = y0; L = 0.0; vx0 = 0.0; vy0 = 0.0
            sg = -1.0 if sentido == 0 else 1.0
            while L < Lmax and (nd if sentido == 0 else nu) < 399:
                i = y / celda; j = x / celda
                if i < 1 or j < 1 or i > ny - 3 or j > nx - 3:
                    break
                a = _bil(gx, i, j); b = _bil(gy, i, j); m = np.hypot(a, b) + 1e-9
                a = sg * a / m; b = sg * b / m
                i2 = (y + .5 * h * b) / celda; j2 = (x + .5 * h * a) / celda
                a2 = _bil(gx, i2, j2); b2 = _bil(gy, i2, j2); m = np.hypot(a2, b2) + 1e-9
                a = sg * a2 / m; b = sg * b2 / m
                if L > 0 and a * vx0 + b * vy0 < 0.80:
                    break
                x += h * a; y += h * b
                i = y / celda; j = x / celda
                if i < 1 or j < 1 or i > ny - 3 or j > nx - 3:
                    break
                ii = int(i + .5); jj = int(j + .5)
                if not libre[ii, jj] or dist[ii, jj] < 0.2 or _bil(pend, i, j) < corte * 0.85:
                    break
                zz = _bil(z, i, j)
                if L > max(0.6, 3.6 * w0) and ((sentido == 0 and zz < suelo) or (sentido == 1 and zz > techo)):
                    break
                w, d = _ancho_sep(_bil(tono, i, j), wmax, sep)
                if _cerca(x, y, max(d * 0.50, w * 0.8 + 0.06), -1, cab, sig, px, py, pid, cb, ncx, ncy):
                    break
                vx0 = a; vy0 = b; L += h
                if sentido == 0:
                    tx[nd] = x; ty[nd] = y; nd += 1
                else:
                    ux[nu] = x; uy[nu] = y; nu += 1
        tot = nu + nd + 1
        if tot < max(6, 3.0 * w0 / h):
            continue
        # el temblor: cada trazo arranca y acaba un poco antes o después, y aprieta distinto
        q0 = 0; q1 = tot - 1 - int(np.random.random() * min(3, tot * 0.12))
        mano = 1.0 + 0.10 * (np.random.random() * 2 - 1)
        if q1 - q0 < 4 or n + tot >= maxpts:
            continue
        cau = 0.60 + 0.12 * np.random.random()
        for q in range(q0, q1 + 1):
            if q < nu:
                x = ux[nu - 1 - q]; y = uy[nu - 1 - q]
            elif q == nu:
                x = x0; y = y0
            else:
                x = tx[q - nu - 1]; y = ty[q - nu - 1]
            t = (q - q0) / (q1 - q0)
            w, d = _ancho_sep(_bil(tono, y / celda, x / celda), wmax, sep)
            w = w * mano * (1.10 - cau * t ** 2) * min(1.0, 0.55 + 5.0 * t)
            px[n] = x; py[n] = y; pw[n] = min(wmax, max(W_MIN, w)); pid[n] = nt
            ci = int(y / cb); cj = int(x / cb)
            sig[n] = cab[ci, cj]; cab[ci, cj] = n
            n += 1
        ini.append(n); nt += 1
    return px[:n].copy(), py[:n].copy(), pw[:n].copy(), np.array(ini)


def semillas(z, gx, gy, pend, tono, nivel, celda, p, rng):
    """Puntos equiespaciados sobre cada curva auxiliar, de la cumbre al mar."""
    gen = contourpy.contour_generator(z=z, name="serial")
    X, Y, Z = [], [], []
    ny, nx = z.shape
    for c in np.arange(np.floor(z.max() / BASE) * BASE, 0, -BASE):
        k = 0
        while k < 6 and (c / BASE) % 2 ** (k + 1) == 0:
            k += 1
        for li in gen.lines(c):
            if len(li) < 4:
                continue
            seg = np.hypot(*np.diff(li, axis=0).T) * celda
            s = np.concatenate([[0], np.cumsum(seg)])
            if s[-1] < 0.8:
                continue
            fino = np.arange(0, s[-1], 0.05)
            x = np.interp(fino, s, li[:, 0]); y = np.interp(fino, s, li[:, 1])
            ii = np.minimum((y + .5).astype(int), ny - 1); jj = np.minimum((x + .5).astype(int), nx - 1)
            ok = (nivel[ii, jj] <= k) & (pend[ii, jj] > p["corte"])
            if not ok.any():
                continue
            t = tono[ii, jj]
            d = p["sep"] * np.where(t < .45, 1.45 - .55 * np.minimum(1, t * 3.0), .9 + .8 * (t - .45))
            f = np.cumsum(0.05 / d) + rng.random()
            cambio = np.flatnonzero(np.diff(np.floor(f)) > 0)
            cambio = cambio[ok[cambio]]
            X.append(x[cambio]); Y.append(y[cambio]); Z.append(np.full(len(cambio), c))
    if not X:
        return np.empty(0), np.empty(0), np.empty(0)
    X, Y, Z = map(np.concatenate, (X, Y, Z))
    # el arranque tiembla a lo largo de la pendiente: rompe el anillo blanco entre hileras
    ii, jj = Y.astype(int), X.astype(int)
    a, b = gx[ii, jj], gy[ii, jj]
    m = np.hypot(a, b) + 1e-6
    e = rng.uniform(-0.5, 0.5, len(X)) * p["largo"] * 0.22
    X = X * celda + a / m * e + rng.normal(0, 0.025, len(X))
    Y = Y * celda + b / m * e + rng.normal(0, 0.025, len(Y))
    return X, Y, Z


def hachuras(z, zancho, dist, libre, celda, mm, p, semilla=1835):
    """Todos los trazos de una isla, en mm relativos a la esquina de su rejilla."""
    rng = np.random.default_rng(semilla)
    z, zh, gx, gy, pend, tono, nivel = campos(z, zancho, celda, mm, p)
    x, y, zz = semillas(zh, gx, gy, pend, tono, nivel, celda, p, rng)
    # segunda pasada: rejilla temblada y desordenada que solo prende donde quedó un hueco
    ny, nx = z.shape
    paso = p["sep"] * 0.45
    a, b = np.meshgrid(np.arange(1, nx * celda - 1, paso), np.arange(1, ny * celda - 1, paso))
    a = (a + rng.uniform(-.5, .5, a.shape) * paso).ravel(); b = (b + rng.uniform(-.5, .5, b.shape) * paso).ravel()
    v = pend[(b / celda).astype(int), (a / celda).astype(int)] > p["corte"]
    v &= dist[(b / celda).astype(int), (a / celda).astype(int)] > 0.2
    a, b = a[v], b[v]
    o = rng.permutation(len(a)); a, b = a[o], b[o]
    sx = np.concatenate([x, a]).astype(np.float64); sy = np.concatenate([y, b]).astype(np.float64)
    sz = np.concatenate([zz, np.zeros(len(a))]).astype(np.float64)
    modo = np.concatenate([np.zeros(len(x), np.int8), np.ones(len(a), np.int8)])
    maxpts = int(nx * ny * celda * celda / (p["sep"] * 0.6) / 0.07 * 0.9) + 20000
    return grabar(sx, sy, sz, modo, zh, gx, gy, pend, tono, nivel, dist, libre, celda,
                  p["corte"], p["sep"], p["wmax"], p["largo"], semilla, maxpts)


def contornos(px, py, pw, ini):
    """De eje y grosor a polígono cerrado: una lista de arreglos (n, 2), uno por trazo."""
    sal = []
    for a, b in zip(ini[:-1], ini[1:]):
        # un punto de cada dos basta: la pluma no cambia de rumbo en 0,14 mm
        idx = np.unique(np.r_[np.arange(a, b, 3), b - 1])
        x, y, w = px[idx].astype(float), py[idx].astype(float), pw[idx] / 2
        tx, ty = np.gradient(x), np.gradient(y)
        m = np.hypot(tx, ty) + 1e-9
        nx, ny = -ty / m, tx / m
        izq = np.column_stack([x + nx * w, y + ny * w]); der = np.column_stack([x - nx * w, y - ny * w])
        sal.append(np.vstack([izq, der[::-1]]))
    return sal
