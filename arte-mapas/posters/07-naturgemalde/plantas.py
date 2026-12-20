# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Vegetación dibujada a pluma y aguada, planta por planta, con trazos generados por código.

Cada función dibuja una planta con la base en (x, y) y altura h, en milímetros. El tamaño del
ganchito de pluma no crece con la planta: una planta más grande lleva más trazos, no trazos más gordos.
"""
import math

import numpy as np
import skia

from base import PAPEL, TINTA, mezcla, sk

PLUMA = .13          # grosor base del trazo, mm


class Pluma:
    """Acumula trazos en un solo camino por planta: el PDF pesa menos y la tinta no se superpone."""

    def __init__(self, c, r, g=PLUMA, tinta=TINTA, alfa=235):
        self.c, self.r, self.g, self.tinta, self.alfa = c, r, g, tinta, alfa
        self.p = skia.Path()

    def linea(self, *pts):
        self.p.moveTo(*map(float, pts[0]))
        for q in pts[1:]:
            self.p.lineTo(*map(float, q))

    def curva(self, a, m, b):
        self.p.moveTo(float(a[0]), float(a[1]))
        self.p.quadTo(float(m[0]), float(m[1]), float(b[0]), float(b[1]))

    def gancho(self, x, y, t, a):
        """El garabato de hoja del grabado: un arco corto y cerrado."""
        r = self.r
        ca, sa = math.cos(a), math.sin(a)
        k = t * r.uniform(.75, 1.25)
        f = lambda u, v: (x + (u * ca - v * sa) * k, y + (u * sa + v * ca) * k)
        self.p.moveTo(*f(-.5, .25))
        self.p.cubicTo(*f(-.45, -.55), *f(.45, -.6), *f(.5, .2))
        if r.random() < .45:
            self.p.quadTo(*f(.3, .5), *f(.1, .15))

    def fin(self, g=None):
        self.c.drawPath(self.p, skia.Paint(Color=sk(self.tinta, self.alfa), AntiAlias=True, Style=skia.Paint.kStroke_Style,
                                           StrokeWidth=g or self.g, StrokeCap=skia.Paint.kRound_Cap,
                                           StrokeJoin=skia.Paint.kRound_Join))
        self.p = skia.Path()


SOLO_TINTA = False   # versión 2: las aguadas se vuelven papel y solo queda la pluma


def aguada(c, pts, color, alfa=255):
    if SOLO_TINTA:
        if alfa < 200:
            return
        color, alfa = PAPEL, 255
    p = skia.Path()
    n = len(pts)
    m = [((pts[i][0] + pts[(i + 1) % n][0]) / 2, (pts[i][1] + pts[(i + 1) % n][1]) / 2) for i in range(n)]
    p.moveTo(*map(float, m[-1]))
    for i in range(n):
        p.quadTo(float(pts[i][0]), float(pts[i][1]), float(m[i][0]), float(m[i][1]))
    c.drawPath(p, skia.Paint(Color=sk(color, alfa), AntiAlias=True))


def mancha(c, r, x, y, rx, ry, color, alfa=255, n=11, irr=.16):
    f = r.uniform(0, 6.28)
    aguada(c, [(x + rx * math.cos(f + i * 6.2832 / n) * r.uniform(1 - irr, 1 + irr),
                y + ry * math.sin(f + i * 6.2832 / n) * r.uniform(1 - irr, 1 + irr)) for i in range(n)], color, alfa)


def tono(r, c, v=9):
    if SOLO_TINTA:
        return PAPEL
    d = r.normal(0, v)
    return tuple(max(0, min(255, q + d + r.normal(0, v * .35))) for q in c)


def copa(c, pl, r, x, y, rx, ry, color, hoja=.55, dens=1., claro=.28, oscuro=.38, opaca=True):
    """Copa de árbol: aguada en tres tonos y ganchitos de pluma, más densos abajo a la derecha (sombra)."""
    if opaca:
        mancha(c, r, x, y, rx, ry, color)
        mancha(c, r, x + rx * .16, y + ry * .34, rx * .78, ry * .58, mezcla(color, (52, 58, 40), oscuro), 150)
        mancha(c, r, x - rx * .26, y - ry * .34, rx * .52, ry * .42, mezcla(color, (250, 244, 214), claro), 190)
    n = max(5, int(dens * 1.5 * rx * ry / (hoja * hoja * .42)))
    for _ in range(n):
        a = r.uniform(0, 6.2832)
        q = math.sqrt(r.uniform(0, 1))
        u, v = q * math.cos(a), q * math.sin(a)
        luz = .5 - .42 * u - .5 * v           # 1 arriba a la izquierda
        if r.random() < .16 + .8 * max(0., luz - .45) * 1.1:
            if q < .86:
                continue
        pl.gancho(x + u * rx * .97, y + v * ry * .97, hoja, math.atan2(v, u) + 1.57 + r.normal(0, .45) if q > .7 else r.normal(0, .6))


def tronco(c, pl, r, x, y, h, g, color=(176, 160, 132), inc=0.):
    x1 = x + inc * h
    p = [(x - g * .62, y), (x - g * .4 + inc * h * .5, y - h * .5), (x1 - g * .3, y - h), (x1 + g * .3, y - h),
         (x + g * .45 + inc * h * .5, y - h * .5), (x + g * .68, y)]
    aguada(c, p, color)
    pl.linea((x - g * .55, y), (x - g * .38 + inc * h * .5, y - h * .5), (x1 - g * .3, y - h))
    pl.linea((x + g * .6, y), (x + g * .42 + inc * h * .5, y - h * .5), (x1 + g * .3, y - h))
    if g > .5:
        for _ in range(int(h * 1.6)):
            t = r.uniform(.05, .95)
            xx = x + inc * h * t + r.uniform(0, g * .4)
            pl.linea((xx, y - h * t), (xx + r.normal(0, .06), y - h * t - r.uniform(.3, .9)))
    return x1, y - h


def ramas(pl, r, x, y, l, a, nivel, g0, puntas, segs):
    x1, y1 = x + l * math.cos(a), y + l * math.sin(a)
    m = ((x + x1) / 2 + r.normal(0, l * .07), (y + y1) / 2 + r.normal(0, l * .07))
    segs.append(((x, y), m, (x1, y1), g0))
    if nivel == 0:
        puntas.append((x1, y1))
        return
    for d in ([-.5, .42] if r.random() < .6 else [-.62, -.05, .55]):
        ramas(pl, r, x1, y1, l * r.uniform(.58, .8), a + d + r.normal(0, .12), nivel - 1, g0 * .62, puntas, segs)


# ───────────────────────── especies ─────────────────────────
def mangle(c, r, x, y, h, color=(112, 130, 92), tinta=TINTA, tam=1.):
    pl = Pluma(c, r, tinta=tinta)
    w = h * r.uniform(.62, .85)
    for i in range(int(5 + h * .5)):
        dx = r.uniform(-.9, .9) * w * .62
        pl.curva((x + dx * .25, y - h * .42), (x + dx * .85, y - h * .34), (x + dx, y + r.uniform(0, h * .03)))
    pl.linea((x, y - h * .5), (x, y - h * .3))
    pl.fin()
    for dx, dy, s in ((-.3, .52, .55), (.34, .55, .5), (0., .72, .6)):
        copa(c, pl, r, x + dx * w, y - h * dy, w * s, h * .25, tono(r, color), .5 * tam, .9)
    pl.fin()


def opuntia(c, r, x, y, h, color=(137, 148, 104), tinta=TINTA, tam=1.):
    pl = Pluma(c, r, tinta=tinta)
    g = h * .095
    tx, ty = tronco(c, pl, r, x, y, h * .5, g, (178, 132, 92), r.normal(0, .04))
    pl.fin()
    rr = h * .085
    cola = [(tx, ty, -1.57 + d, 0) for d in (-.75, 0., .7)]
    hechas = []
    while cola:
        px, py, a, n = cola.pop(0)
        cx, cy = px + rr * 1.05 * math.cos(a), py + rr * 1.05 * math.sin(a)
        hechas.append((cx, cy, a))
        if n < 2:
            for d in ((-.65, .6) if r.random() < .72 else (r.normal(0, .5),)):
                cola.append((cx + rr * .95 * math.cos(a), cy + rr * .95 * math.sin(a), a + d + r.normal(0, .18), n + 1))
    for cx, cy, a in hechas:
        ca, sa = math.cos(a), math.sin(a)
        e = [(cx + rr * 1.05 * math.cos(t) * ca - rr * .74 * math.sin(t) * sa,
              cy + rr * 1.05 * math.cos(t) * sa + rr * .74 * math.sin(t) * ca) for t in np.linspace(0, 6.2832, 13)]
        col = tono(r, color, 8)
        aguada(c, e[:-1], col)
        mancha(c, r, cx + rr * .2, cy + rr * .22, rr * .55, rr * .5, mezcla(col, (60, 66, 44), .35), 130)
        pl.linea(*[(p[0] * .97 + cx * .03, p[1] * .97 + cy * .03) for p in e])
        for _ in range(int(3 + rr * rr * 5)):
            t, q = r.uniform(0, 6.28), math.sqrt(r.random()) * .72
            ux, uy = cx + rr * q * math.cos(t), cy + rr * q * math.sin(t)
            pl.linea((ux, uy), (ux + .09, uy - .16))
        pl.fin(pl.g * .9)


def candelabro(c, r, x, y, h, color=(132, 142, 104), tinta=TINTA, tam=1.):
    pl = Pluma(c, r, tinta=tinta)
    g = h * .075
    tronco(c, pl, r, x, y, h * .3, g * 1.1, (168, 146, 112))
    pl.fin()
    n = 5 if h > 3 else 3
    for i in r.permutation(n):
        u = (i - (n - 1) / 2) / max(1, (n - 1) / 2)
        bx = x + u * h * .23
        yb = y - h * (.3 + .05 * abs(u))
        yt = y - h * r.uniform(.78, 1.)
        col = tono(r, color, 7)
        p = skia.Path()
        p.moveTo(float(x), float(yb + g * .7)); p.lineTo(float(bx), float(yb - g * .1)); p.lineTo(float(bx), float(yt + g * .4))
        c.drawPath(p, skia.Paint(Color=sk(col), AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=float(g),
                                 StrokeCap=skia.Paint.kRound_Cap, StrokeJoin=skia.Paint.kRound_Join))
        pl.linea((x + u * g * .4, yb + g * .9), (bx - g * .46, yb), (bx - g * .46, yt + g * .25), (bx, yt - g * .05),
                 (bx + g * .46, yt + g * .25), (bx + g * .46, yb + g * .2))
        pl.linea((bx + g * .12, yb), (bx + g * .12, yt + g * .2))
        k = yb
        while k > yt + g * .4:
            pl.linea((bx + g * .1, k), (bx + g * .44, k - g * .14))
            k -= .42
        pl.fin()


def palo_santo(c, r, x, y, h, color=(186, 176, 152), tinta=TINTA, tam=1.):
    """Bursera en la estación seca: corteza clara y ramas sin hojas."""
    pl = Pluma(c, r, tinta=tinta)
    segs, puntas = [], []
    niv = 3 if h < 6 else (4 if h < 25 else 5)
    ramas(pl, r, x, y, h * .34, -1.57 + r.normal(0, .08), niv, h * .07, puntas, segs)
    for col, ex in ((tinta, pl.g * 1.5), (PAPEL if SOLO_TINTA else (226, 216, 192), 0.)):
        for a, m, b, g in segs:
            p = skia.Path()
            p.moveTo(*map(float, a)); p.quadTo(*map(float, m), *map(float, b))
            c.drawPath(p, skia.Paint(Color=sk(col), AntiAlias=True, Style=skia.Paint.kStroke_Style,
                                     StrokeWidth=float(max(g, .07) + ex), StrokeCap=skia.Paint.kRound_Cap))
    for a, m, b, g in segs[:7]:
        if g > .3:
            for t in np.linspace(.1, .9, int(3 + h * .25)):
                qx, qy = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
                pl.linea((qx + g * .08, qy), (qx + g * .42, qy + .05))
    for px, py in puntas:
        if r.random() < .5:
            pl.gancho(px, py, .4 * tam, r.uniform(0, 6))
    pl.fin()


def matorral(c, r, x, y, h, color=(178, 164, 116), tinta=TINTA, tam=1.):
    pl = Pluma(c, r, tinta=tinta)
    mancha(c, r, x, y - h * .45, h * .5, h * .4, tono(r, color), 215, 13, .3)
    for _ in range(int(5 + h * 2.2)):
        a = r.uniform(-2.7, -.45)
        l = h * r.uniform(.55, 1.)
        xx, yy = x + l * .72 * math.cos(a), y + l * math.sin(a)
        pl.curva((x + r.normal(0, h * .06), y), (x + l * .25 * math.cos(a), y - l * .5), (xx, yy))
        if r.random() < .6:
            pl.gancho(xx, yy, .4 * tam, r.uniform(0, 6))
    pl.fin()


def arbol(c, r, x, y, h, color, tinta=TINTA, tam=1., alto=.45, ancho=.42, lobulos=3, musgo=False, tr=(170, 156, 130)):
    pl = Pluma(c, r, tinta=tinta)
    inc = r.normal(0, .05)
    tx, ty = tronco(c, pl, r, x, y, h * (alto + .12), max(.16, h * .05), tr, inc)
    for s in (-1, 1):
        pl.curva((x + inc * h * .35, y - h * alto * .7), (tx + s * h * .1, ty - h * .02), (tx + s * h * ancho * .55, ty - h * .14))
    pl.fin()
    L = [(r.uniform(-1, 1) * ancho * .55, alto + .12 + r.uniform(.02, .2), r.uniform(.5, .66)) for _ in range(lobulos)]
    L.append((r.normal(0, .05), alto + .36, .62))
    L.sort(key=lambda q: q[1], reverse=True)
    for dx, dy, s in L:
        copa(c, pl, r, tx + dx * h, y - h * dy, h * ancho * s, h * ancho * s * .6, tono(r, color), .52 * tam)
        if musgo:
            for _ in range(int(3 + h * .7)):
                xx = tx + dx * h + r.uniform(-.85, .85) * h * ancho * s
                yy = y - h * dy + h * ancho * s * .38
                pl.curva((xx, yy), (xx + .12, yy + h * .05), (xx + r.normal(0, .1), yy + h * r.uniform(.06, .15)))
        pl.fin()


def lechoso(c, r, x, y, h, color=(118, 136, 88), tinta=TINTA, tam=1.):
    """Scalesia pedunculata: tronco delgado y copa en parasol, lobulada."""
    pl = Pluma(c, r, tinta=tinta)
    inc = r.normal(0, .06)
    tx, ty = tronco(c, pl, r, x, y, h * .52, max(.14, h * .036), (188, 176, 150), inc)
    n = 4 if h < 5 else 6
    L = []
    for i in range(n):
        u = (i - (n - 1) / 2) / ((n - 1) / 2)
        ax, ay = tx + u * h * .31, y - h * (.83 - .13 * u * u) + r.normal(0, h * .012)
        pl.curva((tx, ty + h * .05), (tx + u * h * .08, ty - h * .12), (ax, ay + h * .04))
        L.append((ax, ay, abs(u)))
    pl.fin(pl.g * 1.25)
    for ax, ay, u in sorted(L, key=lambda q: -q[2]):
        copa(c, pl, r, ax, ay, h * .165, h * .105, tono(r, color), .5 * tam, 1.05)
        pl.fin()


def miconia(c, r, x, y, h, color=(138, 132, 84), tinta=TINTA, tam=1.):
    """Mata densa de hojas lanceoladas."""
    pl = Pluma(c, r, tinta=tinta)
    w = h * .62
    mancha(c, r, x, y - h * .46, w, h * .5, tono(r, color))
    mancha(c, r, x + w * .2, y - h * .25, w * .7, h * .27, mezcla(color, (70, 48, 34), .4), 150)
    hoja = min(h * .34, .85 * tam)
    n = int(7 + 2.3 * w * h / (hoja * hoja))
    for _ in range(min(n, 420)):
        a = r.uniform(math.pi, 2 * math.pi)
        q = math.sqrt(r.random())
        px, py = x + q * w * math.cos(a), y - h * .08 + q * h * .88 * math.sin(a)
        if r.random() < .35 * (q * (-math.cos(a - .8))) + .12:
            continue
        b = -1.57 + (px - x) / w * 1.1 + r.normal(0, .35)
        ex, ey = px + hoja * math.cos(b), py + hoja * math.sin(b)
        nx, ny = -math.sin(b) * hoja * .17, math.cos(b) * hoja * .17
        pl.p.moveTo(float(px), float(py))
        pl.p.quadTo(float((px + ex) / 2 + nx), float((py + ey) / 2 + ny), float(ex), float(ey))
        if r.random() < .6:
            pl.p.quadTo(float((px + ex) / 2 - nx), float((py + ey) / 2 - ny), float(px), float(py))
    pl.fin()


def miconia_grande(c, r, x, y, h, color=(140, 138, 88), tinta=TINTA, tam=1.):
    """Mata de Miconia vista de cerca (friso de la versión 3): varios tallos desde el suelo y copas sueltas."""
    n = int(r.integers(4, 7))
    for i in r.permutation(n):
        u = (i + .5) / n * 2 - 1 + r.normal(0, .08)
        pl = Pluma(c, r, tinta=tinta)
        tx, ty = x + u * h * .42, y - h * r.uniform(.52, .72) * (1 - .22 * u * u)
        for s in (-.09, .09):
            pl.curva((x + u * h * .12 + s, y), (x + u * h * .2 + s, y - h * .3), (tx + s, ty))
        for t in np.arange(.12, .8, .1):       # musgo en los tallos
            a, b = x + u * h * (.12 + .25 * t * t), y - h * .58 * t
            pl.linea((a, b), (a + r.choice((-1, 1)) * r.uniform(.25, .6), b + r.uniform(.1, .5)))
        pl.fin()
        copa(c, pl, r, tx, ty - h * .06, h * r.uniform(.20, .27), h * r.uniform(.13, .18), tono(r, color, 12), hoja=.62)
        pl.fin()


def fronda(pl, r, x, y, l, a, caida, paso=.42):
    n = max(5, int(l / paso))
    pts = []
    px, py = x, y
    for i in range(n + 1):
        pts.append((px, py))
        a2 = a + caida * (i / n) ** 1.3
        px += l / n * math.cos(a2)
        py += l / n * math.sin(a2)
    pl.linea(*pts)
    for i in range(1, n + 1):
        t = i / n
        m = l * .2 * math.sin(math.pi * min(1, t * .86 + .14)) + .05
        dx, dy = pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1]
        d = math.hypot(dx, dy) or 1
        ux, uy = dx / d, dy / d
        for s in (-1, 1):
            pl.linea(pts[i], (pts[i][0] + (ux * .45 - s * uy * .9) * m, pts[i][1] + (uy * .45 + s * ux * .9) * m))


def helecho_arboreo(c, r, x, y, h, color=(124, 142, 92), tinta=TINTA, tam=1.):
    pl = Pluma(c, r, tinta=tinta)
    tx, ty = tronco(c, pl, r, x, y, h * .55, max(.2, h * .07), (138, 112, 84), r.normal(0, .06))
    pl.fin()
    mancha(c, r, tx, ty - h * .12, h * .38, h * .2, tono(r, color), 170, 13, .25)
    n = 9 if h > 6 else 7
    for i in range(n):
        u = (i + .5) / n * 2 - 1
        fronda(pl, r, tx, ty, h * r.uniform(.42, .52), -1.57 + u * 1.15, u * 1.15, max(.4, h * .03))
    pl.fin()


def helecho(c, r, x, y, h, color=(150, 158, 104), tinta=TINTA, tam=1.):
    pl = Pluma(c, r, tinta=tinta)
    grande = h > 7.5
    mancha(c, r, x, y - h * .3, h * .55, h * .3, tono(r, color), 120 if grande else 205, 13, .25)
    n = 9 if grande else 5
    for i in range(n):
        u = (i + .5) / n * 2 - 1
        fronda(pl, r, x + u * h * .05, y, h * r.uniform(.8, 1.1), -1.57 + u * (1.0 if grande else .75), u * (1.1 if grande else .8), max(.4, h * .075))
    pl.fin()


def juncia(c, r, x, y, h, color=(166, 168, 112), tinta=TINTA, tam=1.):
    pl = Pluma(c, r, tinta=tinta)
    mancha(c, r, x, y - h * .22, h * .34, h * .22, tono(r, color), 190, 13, .3)
    for i in range(int(6 + h * 1.4)):
        u = r.uniform(-1, 1)
        l = h * r.uniform(.6, 1.)
        pl.curva((x + u * h * .16, y), (x + u * h * .26, y - l * .65), (x + u * h * .62, y - l))
    pl.fin()


def musgo(c, r, x, y, h, color=(184, 176, 112), tinta=TINTA, tam=1.):
    pl = Pluma(c, r, tinta=tinta)
    mancha(c, r, x, y - h * .16, h * .9, h * .2, tono(r, color), 210, 13, .3)
    for _ in range(int(6 + h * 5)):
        u = r.uniform(-.8, .8)
        yy = y - h * .4 * (1 - u * u) * r.uniform(.2, 1)
        pl.linea((x + u * h, yy), (x + u * h + r.normal(0, .05), yy - .3))
    pl.fin()


V = {  # zona → (función, peso, altura relativa, color)
    "litoral": [(mangle, 1., 1.), (matorral, .35, .45)],
    "arida": [(palo_santo, 1., 1.), (opuntia, .5, 1.05), (candelabro, .12, 1.1), (matorral, 1.7, .5)],
    "transicion": [(palo_santo, .45, 1.15), (matorral, .7, .5),
                   (lambda *a, **k: arbol(*a, color=(140, 146, 100), **k), 1.3, 1.1), (opuntia, .05, 1.)],
    "scalesia": [(lechoso, 2.2, 1.25), (lambda *a, **k: arbol(*a, color=(116, 132, 88), **k), .35, 1.05), (helecho, .5, .4)],
    "parda": [(lambda *a, **k: arbol(*a, color=(146, 130, 88), musgo=True, **k), 1.6, 1.02), (matorral, .5, .5), (helecho, .5, .42)],
    "miconia": [(miconia, 2.6, .62), (helecho, .35, .45)],
    "pampa": [(helecho, 1.4, .46), (juncia, 1.4, .42), (musgo, .35, .4), (helecho_arboreo, .1, .95), (miconia, .05, .5)],
}


def elige(r, zona):
    L = V[zona]
    p = np.array([q[1] for q in L])
    f, _, rel = L[r.choice(len(L), p=p / p.sum())]
    return f, rel
