# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Relieve en STL · de la rejilla de alturas a un sólido cerrado.

  · relieve: triángulos rectángulos que se parten solo donde hace falta (jerarquía de Lindstrom, la de RTIN).
    Dos vecinos siempre parten la arista común, así que no quedan rendijas. El mar plano gasta casi nada;
  · canto: anillos alrededor del relieve: franja, arista redondeada y pared con desmoldeo hasta el dorso;
  · molde: la misma superficie girada media vuelta, dentro de una caja abierta por arriba.
"""
import numpy as np
from numba import njit
from scipy import ndimage as ndi


def errores(z):
    """Error de cada vértice si no se parte ahí; un padre nunca vale menos que sus hijos."""
    H, W = z.shape
    e = np.zeros((H, W), np.float32)
    N = int(np.gcd(H - 1, W - 1))
    N = N & -N                                                      # loseta: la mayor potencia de dos común
    _errores(z, e, N)
    return e, N


@njit(cache=True)
def _errores(z, e, N):
    H, W = z.shape
    s = 2
    while s <= N:
        h, q = s // 2, s // 4
        for i in range(0, H, h):                                    # puntos medios de los lados
            for j in range(h if (i // h) % 2 == 0 else 0, W, s):
                if (i // h) % 2 == 0:
                    v = abs(z[i, j] - .5 * (z[i, j - h] + z[i, j + h]))
                else:
                    v = abs(z[i, j] - .5 * (z[i - h, j] + z[i + h, j]))
                if q:
                    for a in (-q, q):
                        for b in (-q, q):
                            if 0 <= i + a < H and 0 <= j + b < W:
                                v = max(v, e[i + a, j + b])
                e[i, j] = v
        for i in range(h, H, s):                                    # centros de los cuadrados
            for j in range(h, W, s):
                if ((i // s) + (j // s)) % 2 == 0:
                    v = abs(z[i, j] - .5 * (z[i - h, j - h] + z[i + h, j + h]))
                else:
                    v = abs(z[i, j] - .5 * (z[i + h, j - h] + z[i - h, j + h]))
                e[i, j] = max(v, e[i - h, j], e[i + h, j], e[i, j - h], e[i, j + h])
        s *= 2


@njit(cache=True)
def _teselar(e, N, tol, F):
    """Triángulos (a, b, c) con la hipotenusa a–c, en sentido antihorario visto desde arriba (fila 0 = norte)."""
    H, W = e.shape
    pila = np.empty((200, 6), np.int64)
    n = 0
    for i in range(0, H - 1, N):
        for j in range(0, W - 1, N):
            for mitad in range(2):
                if ((i // N) + (j // N)) % 2 == 0:
                    t = (i, j, i + N, j, i + N, j + N) if mitad == 0 else (i + N, j + N, i, j + N, i, j)
                else:
                    t = (i, j + N, i, j, i + N, j) if mitad == 0 else (i + N, j, i + N, j + N, i, j + N)
                for k in range(6): pila[0, k] = t[k]
                p = 1
                while p:
                    p -= 1
                    ai, aj, bi, bj, ci, cj = pila[p]
                    mi, mj = (ai + ci) // 2, (aj + cj) // 2
                    if max(abs(ai - ci), abs(aj - cj)) > 1 and e[mi, mj] > tol:
                        pila[p] = np.array([bi, bj, mi, mj, ai, aj])
                        pila[p + 1] = np.array([ci, cj, mi, mj, bi, bj])
                        p += 2
                    else:
                        F[n, 0], F[n, 1], F[n, 2] = ai * W + aj, bi * W + bj, ci * W + cj
                        n += 1
    return n


def relieve(z, tol, tope):
    """Vértices usados (i, j) y caras. Si con `tol` pasa de `tope` triángulos, sube la tolerancia."""
    e, N = errores(z)
    H, W = z.shape
    raices = 2 * ((H - 1) // N) * ((W - 1) // N)
    v = np.sort(e[e > tol])
    if raices + 2 * len(v) > tope:
        tol = float(v[-(tope - raices) // 2])
    cuantos = raices + 2 * int((e > tol).sum())
    F = np.empty((cuantos, 3), np.int32)
    F = F[:_teselar(e, N, tol, F)]
    usado = np.zeros(H * W, bool)
    usado[F.ravel()] = True
    ids = np.flatnonzero(usado)
    nuevo = np.full(H * W, -1, np.int32)
    nuevo[ids] = np.arange(len(ids), dtype=np.int32)
    return ids // W, ids % W, nuevo[F], tol


RADIO, DESMOLDEO, PARED, FONDO, PLACA = 1.5, 2.0, 4.0, 3.0, 4.0


def solido(z, tam, tol=.01, tope=3_000_000, borde_max=None, fuera=None):
    """Pieza cerrada: dorso en z = 0, mar en z = PLACA. `borde_max`: altura de borde común a una serie.

    `fuera`: las mismas alturas con margen alrededor; con ellas el relieve sigue hasta la arista.
    """
    H, W = z.shape
    i, j, F, tol = relieve(z, tol, tope)
    V = np.column_stack([j * (tam[0] / (W - 1)), tam[1] - i * (tam[1] / (H - 1)), z[i, j] + PLACA]).astype(np.float64)
    nv, r = len(V), np.arange(len(V))
    # Contorno antihorario visto desde arriba: sur, este, norte y oeste; cada esquina se abre en abanico.
    sur, este, nor, oes = (r[m] for m in (i == H - 1, j == W - 1, i == 0, j == 0))
    lados = [(sur[np.argsort(j[sur])], -90), (este[np.argsort(-i[este])], 0),
             (nor[np.argsort(-j[nor])], 90), (oes[np.argsort(i[oes])], 180)]
    idx, ang = [], []
    M = 8
    for l, a in lados:
        idx += [np.full(M, l[0]), l[1:-1]]
        ang += [np.linspace(a - 90, a, M), np.full(len(l) - 2, float(a))]
    idx, ang = np.concatenate(idx), np.radians(np.concatenate(ang))
    nor_ = np.column_stack([np.cos(ang), np.sin(ang)])
    n = len(idx)
    base, hb = V[idx, :2], V[idx, 2]
    tope_b = hb.max() if borde_max is None else PLACA + borde_max
    td = np.tan(np.radians(DESMOLDEO))
    e0 = .2 + (tope_b - hb) * td                                    # así la pared es un plano y el dorso, un rectángulo
    if fuera is not None:
        k, celda = (fuera.shape[0] - H) // 2, tam[0] / (W - 1)
        for _ in range(4):
            q = base + nor_ * e0[:, None]
            hb = PLACA + ndi.map_coordinates(fuera, [(tam[1] - q[:, 1]) / celda + k, q[:, 0] / celda + k], order=1, mode="nearest")
            hb = np.minimum(hb, tope_b)
            e0 = .2 + (tope_b - hb) * td
    anillos = [(e0, hb)]
    fin = np.radians(90 - DESMOLDEO)
    for a in np.linspace(0, fin, 9)[1:]:
        anillos.append((e0 + RADIO * np.sin(a), hb - RADIO * (1 - np.cos(a))))
    eu, zu = anillos[-1]
    anillos.append((eu + zu * td, np.zeros(n)))
    Vs, Fs, previo = [V], [F], idx
    sig = np.roll(np.arange(n), -1)
    for e, zz in anillos:
        act = nv + np.arange(n)
        nv += n
        Vs.append(np.column_stack([base + nor_ * np.asarray(e)[:, None], zz]))
        # previo (dentro, arriba) → act (fuera, abajo)
        A = np.column_stack([previo, act, act[sig]])
        B = np.column_stack([previo, act[sig], previo[sig]])
        Fs += [A, B[previo != previo[sig]]]
        previo = act
    superficie = (np.vstack(Vs), np.vstack(Fs).astype(np.int64), previo)
    return superficie, tol


def positivo(sup):
    V, F, loop = sup
    c = len(V)
    V = np.vstack([V, [(V[:, 0].min() + V[:, 0].max()) / 2, (V[:, 1].min() + V[:, 1].max()) / 2, 0]])
    F = np.vstack([F, np.column_stack([np.full(len(loop), c), np.roll(loop, -1), loop])])
    return V - [V[:, 0].min(), V[:, 1].min(), 0], F


def molde(sup):
    """Caja con la pieza hundida boca abajo. La pieza se gira (no se refleja): el yeso sale del derecho."""
    V, F, loop = sup
    T = FONDO + V[:, 2].max()
    V = np.column_stack([-V[:, 0], V[:, 1], T - V[:, 2]])
    F = F[:, ::-1]
    n, nv = len(loop), len(V)
    L = V[loop]
    # el contorno queda horario al girarlo; dirección hacia fuera de cada punto
    lo, hi = L[:, :2].min(0), L[:, :2].max(0)
    M = np.roll(L[:, :2], 1, 0) - np.roll(L[:, :2], -1, 0)          # tangente antihoraria
    N = np.column_stack([M[:, 1], -M[:, 0]])
    N /= np.linalg.norm(N, axis=1)[:, None]
    fuera = np.clip(L[:, :2] + N * PARED, lo - PARED, hi + PARED)
    r1 = np.column_stack([fuera, np.full(n, T)])
    r0 = np.column_stack([fuera, np.zeros(n)])
    c = [[(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, 0]]
    V = np.vstack([V, r1, r0, c])
    a, b, d = loop, nv + np.arange(n), nv + n + np.arange(n)
    s = np.roll(np.arange(n), -1)
    caras = [F]
    for p, q in ((a, b), (b, d)):                                   # borde superior y pared de fuera (contorno horario)
        caras += [np.column_stack([p, q[s], q]), np.column_stack([p, p[s], q[s]])]
    caras.append(np.column_stack([np.full(n, nv + 2 * n), d, d[s]]))
    F = np.vstack(caras)
    return V - [V[:, 0].min(), V[:, 1].min(), 0], F


TIPO = np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")])


def escribe_stl(ruta, V, F, titulo):
    V = V.astype(np.float32)
    with open(ruta, "wb") as f:
        f.write(titulo.encode("ascii", "replace")[:80].ljust(80, b" "))
        f.write(np.uint32(len(F)).tobytes())
        for k in range(0, len(F), 500_000):
            t = V[F[k:k + 500_000]]
            r = np.zeros(len(t), TIPO)
            m = np.cross((t[:, 1] - t[:, 0]).astype(np.float64), t[:, 2] - t[:, 0])
            r["n"] = m / np.maximum(np.linalg.norm(m, axis=1), 1e-30)[:, None]
            r["v"] = t
            f.write(r.tobytes())
