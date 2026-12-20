# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: ver LICENSE y NOTICE en la raíz del repositorio.
"""Del terreno visto a la línea de buril. Todo en milímetros de papel, y hacia arriba.

La dirección de cada trazo es la del propio terreno: la proyección de la línea horizontal a igual
distancia del observador (pendiente en pantalla = dh/dt × exageración). Por eso las líneas
se curvan con el lomo de los volcanes, como en las vistas de Vidal (Azores, 1849).
El grosor sigue la sombra (luz desde la izquierda) y se aclara con la distancia.
"""
import math

import numpy as np
from numba import njit
from scipy.ndimage import gaussian_filter, gaussian_filter1d

import vistas as V

G = 0.06  # mm por píxel de la malla de trabajo


@njit
def _libre(x, y, sep, head, nxt, px, py, cs, gw, gh):
    ci, cj = int(x / cs), int(y / cs)
    s2 = sep * sep
    for a in range(max(0, ci - 1), min(gw, ci + 2)):
        for b in range(max(0, cj - 1), min(gh, cj + 2)):
            k = head[b, a]
            while k >= 0:
                if (px[k] - x) ** 2 + (py[k] - y) ** 2 < s2:
                    return False
                k = nxt[k]
    return True


@njit
def lineas(ang, osc, D, sep, umbral, g, paso, lmin, semilla, salto):
    """Líneas de flujo a distancia pareja. ang: dirección; osc: oscuridad 0-1; sep: separación (mm)."""
    np.random.seed(semilla)
    ny, nx = ang.shape
    cs = float(sep.max()) + 1e-6
    gw, gh = int(nx * g / cs) + 2, int(ny * g / cs) + 2
    head = np.full((gh, gw), -1, np.int64)
    cap = 3000000
    px = np.empty(cap, np.float32)
    py = np.empty(cap, np.float32)
    nxt = np.empty(cap, np.int64)
    ini = [0]
    n = 0
    bx = np.empty((2, 8000))
    by = np.empty((2, 8000))
    for j in range(1, ny - 1, 2):
        of = np.random.randint(0, 9)
        for i0 in range(0, nx, 9):
            i = (i0 + of + j * 37) % nx
            if osc[j, i] < umbral or not np.isfinite(D[j, i]):
                continue
            x0, y0 = (i + .5) * g, (j + .5) * g
            if not _libre(x0, y0, sep[j, i], head, nxt, px, py, cs, gw, gh):
                continue
            m = [0, 0]
            lim = 8 + np.random.random() * 45  # longitud máxima por lado, mm
            for lado in range(2):
                s = 1.0 if lado == 0 else -1.0
                x, y = x0, y0
                d0 = D[j, i]
                k = 0
                while k < 7999 and k * paso < lim:
                    a, b = int(x / g), int(y / g)
                    th = ang[b, a]
                    x2 = x + s * math.cos(th) * paso
                    y2 = y + s * math.sin(th) * paso
                    a, b = int(x2 / g), int(y2 / g)
                    if x2 < 0 or y2 < 0 or a >= nx or b >= ny:
                        break
                    d = D[b, a]
                    if not np.isfinite(d) or osc[b, a] < umbral * .9 or abs(math.log(d / d0)) > salto:
                        break
                    d0 = d
                    if not _libre(x2, y2, sep[b, a] * .62, head, nxt, px, py, cs, gw, gh):
                        break
                    x, y = x2, y2
                    bx[lado, k], by[lado, k] = x, y
                    k += 1
                m[lado] = k
            tot = m[0] + m[1] + 1
            if tot * paso < lmin or n + tot >= cap:
                continue
            n0 = n
            for k in range(m[1] - 1, -1, -1):
                px[n], py[n] = bx[1, k], by[1, k]
                n += 1
            px[n], py[n] = x0, y0
            n += 1
            for k in range(m[0]):
                px[n], py[n] = bx[0, k], by[0, k]
                n += 1
            for k in range(n0, n):
                a, b = int(px[k] / cs), int(py[k] / cs)
                nxt[k] = head[b, a]
                head[b, a] = k
            ini.append(n)
    return px[:n].copy(), py[:n].copy(), np.array(ini)


def crestas(D, g, tau=.07, lmin=1.2):
    """Saltos de profundidad (una loma delante de otra) enlazados columna a columna."""
    ny, nx = D.shape
    L = np.log(np.where(np.isfinite(D), D, np.nan))
    sal = np.diff(L, axis=0) > tau  # entre y e y+1
    vivas, hechas = [], []
    for x in range(nx):
        ys = np.nonzero(sal[:, x])[0]
        usados = set()
        sig = []
        for t in vivas:
            y0, l0 = t[-1][1], t[-1][2]
            mejor = None
            for y in ys:
                if y in usados:
                    continue
                dy = abs(y - y0)
                if dy <= 5 and abs(L[y, x] - l0) < .10 and (mejor is None or dy < abs(mejor - y0)):
                    mejor = y
            if mejor is None:
                hechas.append(t)
            else:
                usados.add(mejor)
                t.append((x, mejor, L[mejor, x], L[mejor + 1, x] - L[mejor, x]))
                sig.append(t)
        for y in ys:
            if y not in usados:
                sig.append([(x, y, L[y, x], L[y + 1, x] - L[y, x])])
        vivas = sig
    hechas += vivas
    out = []
    for t in hechas:
        if len(t) * g < lmin:
            continue
        a = np.array(t, float)
        y = gaussian_filter1d(a[:, 1] + 1, 1.6) * g
        out.append((a[:, 0] * g + g / 2, y, np.exp(gaussian_filter1d(a[:, 2], 4)), gaussian_filter1d(a[:, 3], 4)))
    return out


def cinta(x, y, w):
    """Trazo de grosor variable → polígono cerrado (el surco del buril)."""
    dx, dy = np.gradient(x), np.gradient(y)
    n = np.hypot(dx, dy) + 1e-9
    ox, oy = -dy / n * w / 2, dx / n * w / 2
    return np.concatenate([x + ox, (x - ox)[::-1]]), np.concatenate([y + oy, (y - oy)[::-1]])


class Vista:
    """Una vista: calcula el terreno visto y guarda sus trazos."""

    def __init__(self, dem, olat, olon, az0, az1, mmgrado, exag, semilla=1, wmin=.09):
        z, zs, lon0, lat0, p = dem
        self.mmgrado, self.exag = mmgrado, exag
        self.az0, self.az1 = az0, az1
        self.ancho = (az1 - az0) * mmgrado
        nx = int(self.ancho / G)
        ny = int(7.5 * mmgrado * exag / G)
        daz = math.radians(G / mmgrado)
        D, H, T, F, S = V.trazar(z, zs, lon0, lat0, p, olat, olon, math.radians(az0), daz,
                                 nx, daz / exag, ny, 95000., 12.)
        alto = int(np.isfinite(D).any(1).nonzero()[0].max()) + 3
        self.D, self.H = D[:alto], H[:alto]
        T, F = T[:alto], F[:alto]
        self.sil = np.degrees(S) * mmgrado * exag
        self.alto = self.sil.max()
        self.semilla, self.wmin = semilla, wmin
        self._tono(T, F)
        # viñeta: donde el encuadre corta la tierra, la tinta se apaga en vez de acabar en un tajo
        xx = np.arange(nx) * G
        largo = 2.4 * mmgrado
        r = np.ones(nx)
        for borde, lado in ((xx, self.sil[:8].max()), (self.ancho - xx, self.sil[-8:].max())):
            if lado > .15:
                r = np.minimum(r, np.clip(borde / largo, 0, 1))
        self.rampa = r
        ruido = gaussian_filter(np.random.default_rng(semilla).standard_normal(self.osc.shape), (2, 9)) * 12
        self.osc = self.osc * np.clip(r + (r < 1) * ruido * .25, 0, 1)

    def _tono(self, T, F):
        fin = np.isfinite(self.D)
        D = np.where(fin, self.D, 1e5)
        self.dmin = float(np.percentile(D[fin], 1))
        k = 2.6
        n = np.sqrt((k * T) ** 2 + (k * F) ** 2 + 1)
        lx, ly, lz = -.74, -.30, .60
        luz = (-k * T * lx - k * F * ly + lz) / n
        # plano = 0.60; a la luz ~0.95; en sombra <0.4
        som = np.clip((.93 - luz) / .85, 0, 1)
        # media suave por capas para que el tono no sea ruido de píxel
        w = gaussian_filter(fin.astype(np.float32), 2.5) + 1e-6
        som = gaussian_filter(np.where(fin, som, 0), 2.5) / w
        self.aire = np.exp(-np.clip(D - self.dmin, 0, None) / 30000.)
        self.osc = np.where(fin, np.clip(som * (.35 + .75 * self.aire), 0, 1), 0)
        self.ang = np.arctan(np.clip(T * self.exag, -1.6, 1.6))

    def trazos(self, sep0=.36, sepf=.50, wmax=.27):
        """Devuelve (polígonos de buril, siluetas) en mm locales."""
        pol = []
        a = self.aire.astype(np.float32)
        sep = ((sepf + (sep0 - sepf) * a) * (1 + .55 * np.clip(1 - self.osc / .3, 0, 1))).astype(np.float32)
        osc = self.osc.astype(np.float32)
        ang = self.ang.astype(np.float32)
        rng = np.random.default_rng(self.semilla)

        def juego(ang, umbral, sep, esc, lmin, sem):
            px, py, ini = lineas(ang, osc, self.D, sep, umbral, G, .12, lmin, sem, .20)
            for i in range(len(ini) - 1):
                x, y = px[ini[i]:ini[i + 1]].astype(float), py[ini[i]:ini[i + 1]].astype(float)
                if len(x) < 5:
                    continue
                o = osc[np.clip((y / G).astype(int), 0, osc.shape[0] - 1), np.clip((x / G).astype(int), 0, osc.shape[1] - 1)]
                o = gaussian_filter1d(o, 3)
                w = self.wmin + (wmax - self.wmin) * np.clip((o - .18) / .62, 0, 1) ** 1.25
                w *= esc * (1 + .05 * rng.standard_normal())
                t = np.minimum(np.arange(len(x)), np.arange(len(x))[::-1]) / 5  # punta afilada
                w = np.maximum(w * np.clip(.45 + t, 0, 1), .08)
                x, y = gaussian_filter1d(x, 1.5, mode='nearest'), gaussian_filter1d(y, 1.5, mode='nearest')
                s = slice(None, None, 2) if len(x) > 9 else slice(None)
                pol.append(cinta(x[s], y[s], w[s]))
        juego(ang, .045, sep, 1., 1.1, self.semilla)
        # segunda talla, cruzada, solo en lo más oscuro
        juego(np.where(ang > 0, ang - .95, ang + .95).astype(np.float32), .56, sep * 1.05, .62, .7, self.semilla + 7)

        lin = []
        x = np.arange(len(self.sil)) * G + G / 2
        s = self.sil
        ok = s > .10
        d = np.diff(np.concatenate([[0], ok.astype(int), [0]]))
        for i, j in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]):
            if (j - i) * G < .5:
                continue
            top = np.clip((s[i:j] / G).astype(int) - 2, 0, self.D.shape[0] - 1)
            ai = gaussian_filter1d(self.aire[top, np.arange(i, j)], 8)
            lin.append(cinta(x[i:j:2], gaussian_filter1d(s[i:j], .8)[::2], ((self.wmin + .05 + .20 * ai)  * np.clip(self.rampa[i:j], .30, 1))[::2]))
        for cx, cy, dd, jump in crestas(self.D, G):
            ai = np.exp(-np.clip(dd - self.dmin, 0, None) / 30000.)
            w = self.wmin + .13 * ai * np.clip(jump / .35, .15, 1)
            t = np.minimum(np.arange(len(cx)), np.arange(len(cx))[::-1]) / 12
            w = np.maximum(w * np.clip(.4 + t, 0, 1), .08)
            w = w * np.clip(self.rampa[(cx / G).astype(int)], .45, 1)
            lin.append(cinta(cx[::2], cy[::2], w[::2]))
        return pol, lin

    def lavados(self, verde_desde, semilla=3):
        """Manchas de acuarela: polígonos anidados y temblorosos. Devuelve [(tinta, [(x, y)…])]."""
        from skimage.measure import find_contours
        q = 5
        D, H = self.D[::q, ::q], self.H[::q, ::q]
        tierra = np.isfinite(D) & (D < self.dmin + 32000)
        rng = np.random.default_rng(semilla)
        pad = 12
        salidas = []
        ramp = self.rampa[::q][None, :]
        alto = np.clip((H - verde_desde) / 130 + .5, 0, 1) if verde_desde else np.zeros_like(H)
        for tinta, m in (('ocre', tierra * (1 - alto)), ('verde', tierra * alto)):
            m = np.pad(m * ramp, pad)
            for capa in range(4):
                n1 = gaussian_filter(rng.standard_normal(m.shape), (3, 9))
                n2 = gaussian_filter(rng.standard_normal(m.shape), (1.2, 2.5))
                n = .16 * n1 / n1.std() * (1 + .5 * capa) + .05 * n2 / n2.std()
                f = gaussian_filter(m.astype(float), 1.1 + .6 * capa) + n * np.clip(gaussian_filter(m.astype(float), 2.5) * 4, 0, 1)
                anillos = [c for c in find_contours(f, .50 + .06 * capa) if len(c) > 24]
                salidas.append((tinta, [((c[:, 1] - pad) * q * G + .25, np.maximum((c[:, 0] - pad) * q * G - .15, -.2)) for c in anillos]))
        return salidas
