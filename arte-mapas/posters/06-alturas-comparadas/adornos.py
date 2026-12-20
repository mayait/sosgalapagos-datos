# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: ver LICENSE y NOTICE en la raíz del repositorio.
"""Dibujos menores a pluma: mar, bergantín, fragatas, nubes de garúa y rasgos caligráficos. Todo en milímetros."""
import numpy as np
from scipy import ndimage as ndi

from grabado import cinta, ruido1


def _bez(pts, n=24):
    """Curva suave (Catmull-Rom) que pasa por los puntos."""
    p = np.array(pts, 'f8')
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    t = np.linspace(0, 1, n)[:, None]
    s = [.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3)
         for a, b, c, d in zip(q, q[1:], q[2:], q[3:])]
    return np.concatenate([s[0]] + [x[1:] for x in s[1:]])


def pluma(pts, w0, w1=None, punta=.2, n=24):
    """Trazo que pasa por los puntos; adelgaza en los extremos."""
    c = _bez(pts, n) if len(pts) > 2 else np.linspace(pts[0], pts[1], 12)
    t = np.linspace(0, 1, len(c))
    w = w0 + ((w1 if w1 is not None else w0) - w0) * t
    return cinta(c[:, 0], c[:, 1], w * np.clip(np.minimum(t, 1 - t) / .25, punta, 1))


def olas(cfg, env, rng):
    """Agua rayada: trazos horizontales más juntos en la orilla, con claros."""
    x0, x1, y0, mar = cfg['x0'], cfg['x1'], cfg['y0'], cfg['mar']
    sal = [cinta(np.linspace(x0, x1, 400), np.full(400, y0 * 1.0), np.full(400, .22))]
    y, k = y0 - .55, 0
    while y > y0 - mar + .7:
        f = (y0 - y) / mar
        x = x0 + rng.uniform(0, 6)
        while x < x1 - 1:
            L = rng.uniform(5, 24) * (1.15 - .5 * f)
            b = min(x1 - .4, x + L)
            if b - x > 1.5:
                m = max(8, int((b - x) / .5))
                xs = np.linspace(x, b, m)
                t = np.linspace(0, 1, m)
                ond = (.05 + .16 * f) * np.sin(xs * (1.5 - .7 * f) + k * 1.9 + .8 * ruido1(m, 12, rng))
                w = (.23 - .08 * f) * np.clip(np.minimum(t, 1 - t) * 5, .12, 1) * (1 + .15 * ruido1(m, 9, rng))
                sal.append(cinta(xs, y + ond, np.maximum(w, .03)))
            x = b + rng.uniform(.6, 2.2 + 9 * f)
        y -= .58 + .62 * f
        k += 1
    return sal


def cielo(cfg, env, rng):
    """Cielo de plancha: rayas finas que se abren en claros y se pierden hacia el horizonte."""
    x0, x1, y0 = cfg['x0'], cfg['x1'], cfg['y0']
    yt = y0 + cfg['techo'] * cfg['escala']
    nx = len(env)
    xs = np.linspace(x0, x1, nx)
    y, sal = yt - .8, []
    a = ndi.gaussian_filter(rng.normal(size=(400, nx)), (9, 110))
    a /= a.std()
    i = 0
    while y > y0 + cfg['cielo_hasta'] * cfg['escala']:
        f = (yt - y) / (yt - y0 - cfg['cielo_hasta'] * cfg['escala'])
        g = np.clip(.75 - 1.05 * f + .55 * a[min(i, 399)], 0, 1) * (y > env + y0 + 1.2)
        for cx, cy, ra, rb in cfg.get('claros', ()):
            g *= ((xs - cx) / ra) ** 2 + ((y - cy) / rb) ** 2 > 1
        lab, _ = ndi.label(g > .04)
        for s, in ndi.find_objects(lab):
            m = s.stop - s.start
            if m < 30:
                continue
            r = np.arange(0, m, 3)
            x, w = xs[s][r], g[s][r]
            w = (.05 + .11 * w) * np.clip(np.minimum(r + 1, m - r) / 60, .3, 1)
            sal.append(cinta(x, y + .05 * ruido1(len(r), 40, rng), w))
        y -= cfg['cielo_sep']
        i += 1
    return sal


PALOS = ((-4.6, 30), (6.0, 28))
GAVIAS = ((5.0, 12.6, 6.6, 6.0), (13.2, 19.4, 5.8, 4.9), (19.9, 24.6, 4.6, 3.7))


def velas(x, y, alto):
    """Siluetas del velamen, para taparlas con el color del papel antes de la tinta."""
    k = alto / 30.0
    P = []
    for px, _ in PALOS:
        for b, t, an, al in GAVIAS:
            c = px + .3
            P.append(np.concatenate([_bez([(c - an, b), (c - al * 1.12, (b + t) / 2), (c - al, t)]),
                                     _bez([(c + al, t + .3), (c + al * 1.35, (b + t) / 2), (c + an * 1.05, b + .4)])]))
    P.append(np.concatenate([_bez([(21, 7.4), (15, 12), (7.4, 20.5)]), _bez([(7.4, 20.5), (9.2, 13), (9, 7)])]))
    P.append(np.array([(-5, 6.2), (-15.5, 7.4), (-14.2, 14), (-12, 20.5), (-5, 16.6)], 'f8'))
    return [p * k + [x, y] for p in P]


def barco(x, y, alto, rng=None):
    """Bergantín visto de costado; alto = de la línea de agua al tope del palo mayor."""
    k = alto / 30.0  # dibujado en metros: 30 m de arboladura
    P = []
    a = lambda *q: [(x + u * k, y + v * k) for u, v in q]  # noqa: E731
    casco = np.concatenate([_bez(a((-13.5, 3.4), (-12.6, .9), (-10.5, -.3))), _bez(a((-10.5, -.3), (0, -.6), (10.5, -.3))),
                            _bez(a((10.5, -.3), (12.8, 1.6), (14.6, 4.0))), _bez(a((14.6, 4.0), (4, 2.7), (-13.5, 3.4)))])
    P.append(casco)
    P.append(pluma(a((14, 3.8), (22, 7.2)), .34 * k ** .5))
    for px, h in PALOS:
        P.append(pluma(a((px, 3), (px - .5, h)), .55 * k, .2 * k, .6))
        for b, t, an, al in GAVIAS:
            c = px + .3
            borde = [(c - an, b), (c - an * .2, b + 1.0), (c + an * 1.05, b + .4)]
            izq = [(c - an, b), (c - al * 1.12, (b + t) / 2), (c - al, t)]
            der = [(c + an * 1.05, b + .4), (c + al * 1.35, (b + t) / 2), (c + al, t + .3)]
            for q, w in ((borde, .15), (izq, .13), (der, .22)):
                P.append(pluma(a(*q), w * max(k, .25) ** .5 * .75, punta=.5))
            P.append(pluma(a((c - al - .8, t), (c + al + .8, t + .35)), .24 * max(k, .25) ** .5 * .8, punta=.6))
            for j in range(3):  # sombra del paño
                u = .66 + .11 * j
                xt, xb = c - al + 2 * al * u, c - an + 2.05 * an * u
                P.append(pluma(a((xb, b + .9), (xb * .5 + xt * .5 + .35, (b + t) / 2), (xt, t)), .055 + .015 * j, punta=.1))
    for q in (((14.5, 4.2), (6, 27)), ((21.5, 7), (5.7, 24)), ((-4.8, 29), (6, 4)), ((-12.8, 4), (-4.9, 26)), ((-11, 4), (-4.8, 20))):
        P.append(pluma(a(*q), .075))
    foque = a((21, 7.4), (15, 12), (7.4, 20.5))
    P += [pluma(foque, .13), pluma(a((21, 7.4), (14, 8.2), (9.0, 7.0)), .15), pluma(a((9.0, 7.0), (9.2, 13), (7.4, 20.5)), .12)]
    botav = a((-4.8, 6.2), (-15.5, 7.4))
    P += [pluma(botav, .18), pluma(a((-5, 16.6), (-12, 20.5)), .16), pluma(a((-15.5, 7.4), (-14.2, 14), (-12, 20.5)), .15)]
    for j in range(2):
        P.append(pluma(a((-6.5 - 1.6 * j, 6.9), (-6.6 - 1.5 * j, 12), (-6 - 1.2 * j, 16.5)), .07))
    P.append(pluma(a((-5.1, 30), (-8, 30.6), (-10.5, 29.7)), .3 * k ** .5))
    for j in range(5):  # reflejo
        P.append(pluma(a((-13 + j, -1.4 - 1.5 * j), (0, -1.6 - 1.5 * j), (13 - 1.6 * j, -1.4 - 1.5 * j)), .17))
    return P


def ave(x, y, env, giro=0.0, rng=None):
    """Fragata planeando: alas en ángulo, cola ahorquillada. env = envergadura en mm (fuera de escala)."""
    k = env / 100
    c, s = np.cos(np.radians(giro)), np.sin(np.radians(giro))

    def a(pts):
        p = np.array(pts, 'f8') * k
        return np.c_[x + p[:, 0] * c - p[:, 1] * s, y + p[:, 0] * s + p[:, 1] * c]
    izq = np.vstack([_bez([(-3, 3), (-14, 13), (-24, 15)]), _bez([(-24, 15), (-37, 9), (-50, -4)]),
                     _bez([(-50, -4), (-36, 5), (-25, 8)]), _bez([(-25, 8), (-15, 4), (-4, -4)])])
    der = np.vstack([_bez([(0, 3), (12, 15), (22, 19)]), _bez([(22, 19), (36, 15), (50, 5)]),
                     _bez([(50, 5), (36, 10), (24, 12)]), _bez([(24, 12), (14, 5), (4, -4)])])
    cu = np.vstack([_bez([(-3.4, 4), (-1.5, 9), (2, 12)]), _bez([(2, 12), (6, 13), (10.5, 9.6)]),
                    _bez([(10.5, 9.6), (6, 10), (4, 7)]), _bez([(4, 7), (4, 0), (0, -9)]),
                    _bez([(0, -9), (1, -17), (4, -26)]), _bez([(4, -26), (-.5, -20), (-2.2, -14)]),
                    _bez([(-2.2, -14), (-5, -20), (-9.5, -24.5)]), _bez([(-9.5, -24.5), (-5.5, -12), (-3.4, 4)])])
    return [a(izq), a(der), a(cu)]


def nube(x, y, an, al, rng=None):
    """Banco de garúa: contorno de copos hecho de una sola línea, sombra rayada y base que se deshace."""
    k = an / 10
    copos = ((-3.4, .15, 1.15), (-1.75, .75, 1.45), (.35, 1.15, 1.75), (2.35, .55, 1.35), (3.75, .05, .95))
    t = np.linspace(-5.2, 5.2, 260)
    alto = np.full(t.shape, -.45)
    for cx, cy, r in copos:
        d = r * r - (t - cx) ** 2
        alto = np.where(d > 0, np.maximum(alto, cy + np.sqrt(np.maximum(d, 0)) * .95), alto)
    v = al / an * 10 / 2.9
    w = (.085 + .10 * np.clip(np.gradient(-alto, t), 0, 1)) * max(.7, k ** .5)
    w = ndi.gaussian_filter1d(w, 2) * np.clip((5.2 - np.abs(t)) / .6, .15, 1)
    P = [cinta(x + t * k, y + alto * v * k, w)]
    for cx, cy, r in copos[1:4]:  # vuelta interior de cada copo
        a = np.radians(np.linspace(-8, -62, 16))
        P.append(cinta(x + (cx + r * .78 * np.cos(a)) * k, y + (cy + r * .72 * np.sin(a) + .1) * v * k,
                       .10 * max(.7, k ** .5) * np.sin(np.linspace(.15, np.pi - .1, 16))))
    for j, (a, b) in enumerate(((-4.9, 4.6), (-3.9, 5.3), (-5.4, 2.2), (-1.4, 4.2))):
        P.append(pluma([((a * k + x), y - (.55 + .42 * j) * v * k), (x + b * k, y - (.55 + .42 * j) * v * k)],
                       (.13 - .015 * j) * max(.7, k ** .5), punta=.1))
    return P


def rasgo(x, y, an, al, w):
    """Rasgo de calígrafo: lazos que se abren y mueren en punta; el grueso sigue la dirección de la pluma."""
    t = np.linspace(0, 1, 900)
    n = 7
    fase = 2 * np.pi * n * t
    R = al / 2 * np.sin(np.pi * t ** .62) ** 1.1
    px = np.sign(an) * (abs(an) * t + R * 1.9 * np.sin(fase))
    py = -R * np.cos(fase) + R
    dx, dy = np.gradient(px) * np.sign(an), np.gradient(py)
    ang = np.arctan2(dy, dx)
    g = w * (.16 + .84 * np.clip(np.sin(-(ang) + .25), 0, 1) ** 1.5)
    g = ndi.gaussian_filter1d(g, 6) * np.clip(np.minimum(t, 1 - t) / .06, .12, 1)
    return [cinta(x + px, y + py, np.maximum(g, .07))]
