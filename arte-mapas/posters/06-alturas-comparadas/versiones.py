# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: ver LICENSE y NOTICE en la raíz del repositorio.
"""Las tres composiciones. Milímetros desde la esquina inferior izquierda."""
from relieve import ALTURAS

OLIVA, OCRE, ROSA, AZUL = (0x8C, 0x94, 0x70), (0xC9, 0xA3, 0x68), (0xC0, 0x8B, 0x76), (0x9D, 0xB0, 0xB5)

CREDITO = ('Relieve: Copernicus DEM GLO-30. Produced using Copernicus WorldDEM-30 © DLR e.V. 2010–2014 and © Airbus Defence and '
           'Space GmbH 2014–2018 provided under COPERNICUS by the European Union and ESA; all rights reserved.')


def nota(n):
    return ('Alturas: Smithsonian Institution, Global Volcanism Program; Fundación Charles Darwin, 1994; Johnson y Raven, 1973. '
            'Con ≈, medidas en el relieve.',
            f'Perfiles del relieve Copernicus, ajustados en vertical a esas alturas. Misma escala para todos; anchura reducida a 1/{n}. '
            'El barco mide 30 m de arboladura; las aves van fuera de escala.')


def _pie(W, n, y, dy, pt):
    return [(W / 2, y - i * dy, t, 'OSI', pt, 'c') for i, t in enumerate(nota(n))]


def titulo(k=1.0):
    return dict(ct=k, titulo=[('Bodoni', 'CUADRO COMPARATIVO', 28 * k, 58 * k, .06), ('Bodoni', 'DE LAS ALTURAS DE LAS', 14.5 * k, 21 * k, .16),
                              ('g', 'ISLAS GALÁPAGOS', -20 * k, 90 * k, .03),
                              ('Pinyon', 'desde el volcán Wolf hasta el último islote', -39.5 * k, 33 * k, 0)],
                rasgos=[(74 * k, 14 * k, 92 * k, 6.5 * k, .5 * k), (92 * k, -40.5 * k, 92 * k, 7.5 * k, .5 * k)])


def v1():
    """Macizo vertical coloreado a mano, A1."""
    W, H = 594, 841
    x0, x1, y0, sc, n = 54, 540, 172, .278, 14
    techo, mar, tira = 1800, 15, 17
    yt = y0 + techo * sc
    sitio = {  # x de la cumbre, rumbo de la mirada, color
        'wolf': (300, 180, AZUL), 'azul': (128, 60, ROSA), 'fernandina': (437, 60, OLIVA),
        'darwin': (214, 30, OCRE), 'alcedo': (352, 0, ROSA), 'negra': (92, 240, OLIVA),
        'santiago': (466, 150, OCRE), 'ecuador': (262, 90, OLIVA), 'crocker': (170, 0, AZUL),
        'joaquin': (386, 120, AZUL), 'pinta': (510, 60, ROSA), 'pajas': (92, 150, OCRE),
        'pinzon': (226, 90, ROSA), 'rabida': (322, 30, OCRE), 'marchena': (438, 30, OLIVA),
        'santafe': (150, 60, OLIVA), 'espanola': (268, 0, OCRE), 'hermanosur': (385, 0, ROSA),
        'hermanomed': (70, 330, ROSA), 'daphne': (197, 240, ROSA), 'bartolome': (506, 0, OCRE),
        'eden': (352, 330, OLIVA), 'cowley': (293, 300, ROSA), 'genovesa': (438, 330, ROSA),
        'baltra': (166, 60, AZUL), 'gardner': (322, 330, AZUL), 'chino': (411, 30, OCRE),
        'seymour': (228, 270, OLIVA), 'plaza': (474, 330, AZUL)}
    return dict(
        W=W, H=H, archivo='v1-macizo-vertical', tamanos=(('A1', (594, 841)), ('A0', (841, 1189))),
        color=True, ppp_lavado=425, x0=x0, x1=x1, y0=y0, escala=sc, n=n, techo=techo,
        mar=mar, tira=tira, cab=9, sitio=sitio, pt_num=10, pt_esc=8.5, grosor=1.0, fuerza=1.06, sep=(.95, .33),
        sep_chico=(.7, .32), corte=.17, cruz=.72, carga=.80,
        orden=None, claros=[(251, y0 + .5, 8.5, 7.5)],
        marco=(30, 38, 564, 811), marcos=((0, .9), (1.9, .18), (3.2, .18)),
        bandas=[((x0 - tira, y0 - mar, x0, yt), OCRE, .42), ((x1, y0 - mar, x1 + tira, yt), ROSA, .36),
                ((x0, y0 - mar, x1, y0), AZUL, .8)],
        reglas=[(x0 - tira, y0 - mar, x1 + tira, y0 - mar, .2), (x0 - tira, yt, x1 + tira, yt, .2),
                (x0 - tira, yt + 9, x1 + tira, yt + 9, .2)],
        cartela=(W / 2, 749.5, 222, 51), **titulo(),
        lista=dict(x0=50, x1=544, y=141.5, dy=9.7, col=3, pt=14.5, sep=13),
        detalles=[('barco', 251, y0 - 4.2, 30 * sc), ('ave', 480, 640, 20, -8), ('ave', 505, 626, 12, 6), ('ave', 72, 655, 11, 8),
                  ('nube', x0 - tira / 2, y0 + 400 * sc + 5, 11, 3)],
        textos=[*_pie(W, n, 33, 4.1, 9.2), (W / 2, 25.3, CREDITO, 'OS', 6.6, 'c')],
        emblema=(W / 2 - 6, 11, 12))


def _en_fila(xa, xb, alturas, minimo):
    """Distancias entre cumbres: más sitio para las altas, nunca menos del mínimo."""
    w = [.5 * (a ** .6 + b ** .6) for a, b in zip(alturas, alturas[1:])]
    lo, hi = 0, 5
    for _ in range(50):
        c = (lo + hi) / 2
        if sum(max(minimo, c * q) for q in w) > xb - xa:
            hi = c
        else:
            lo = c
    xs = [xa]
    for q in w:
        xs.append(xs[-1] + max(minimo, lo * q))
    return xs


def v2():
    """Cordillera en fila, de mayor a menor, A1 horizontal."""
    W, H = 841, 594
    x0, x1, y0, sc, n = 54, 787, 62, .2715, 18
    techo, mar, tira = 1790, 13, 17
    yt = y0 + techo * sc
    fila = [('wolf', 180, AZUL), ('azul', 60, ROSA), ('fernandina', 60, OLIVA), ('darwin', 30, OCRE), ('alcedo', 0, AZUL),
            ('negra', 240, ROSA), ('santiago', 240, OLIVA), ('crocker', 0, AZUL), ('ecuador', 90, OCRE), ('joaquin', 150, OLIVA),
            ('pajas', 0, ROSA), ('pinta', 60, OCRE), ('pinzon', 210, AZUL), ('marchena', 180, OLIVA), ('rabida', 30, ROSA),
            ('santafe', 0, OCRE), ('espanola', 0, ROSA), ('hermanosur', 120, OLIVA), ('hermanomed', 330, OCRE),
            ('daphne', 240, OLIVA), ('bartolome', 0, OCRE), ('baltra', 60, AZUL), ('cowley', 300, OCRE), ('genovesa', 330, OLIVA),
            ('eden', 330, OCRE), ('gardner', 330, ROSA), ('chino', 30, OLIVA), ('seymour', 270, AZUL), ('plaza', 330, OCRE)]
    alt = [ALTURAS[f[0]][0] for f in fila]
    assert alt == sorted(ALTURAS[k][0] for k in ALTURAS)[::-1], 'la fila no va de mayor a menor'
    xs = _en_fila(x0 + 62, x1 - 46, alt, 12)
    sitio = {f[0]: (round(x, 1), f[1], f[2]) for f, x in zip(fila, xs)}
    cx = 568
    return dict(
        W=W, H=H, archivo='v2-cordillera-horizontal', tamanos=(('A1', (841, 594)), ('A0', (1189, 841))),
        num={'negra': (6, 0)}, color=True, ppp_lavado=425, x0=x0, x1=x1, y0=y0, escala=sc, n=n, techo=techo,
        mar=mar, tira=tira, cab=8, sitio=sitio, pt_num=10, pt_esc=8.5, grosor=1.0, fuerza=1.06, sep=(.95, .33),
        sep_chico=(.7, .32), corte=.17, cruz=.72, carga=.80, orden=None,
        marco=(30, 40, 811, 554 + 4), marcos=((0, .9), (1.9, .18), (3.2, .18)),
        bandas=[((x0 - tira, y0 - mar, x0, yt), OCRE, .42), ((x1, y0 - mar, x1 + tira, yt), ROSA, .36),
                ((x0, y0 - mar, x1, y0), AZUL, .8)],
        reglas=[(x0 - tira, y0 - mar, x1 + tira, y0 - mar, .2), (x0 - tira, yt, x1 + tira, yt, .2)],
        cartela=(cx, 486, 196, 45), **titulo(.88),
        lista=dict(x0=374, x1=762, y=425, dy=8.3, col=3, pt=12, sep=10),
        detalles=[('barco', x1 - 19, y0 - 3, 30 * sc), ('ave', 305, 515, 18, -8), ('ave', 328, 502, 11, 6),
                  ('nube', x0 - tira / 2, y0 + 400 * sc + 5, 11, 3)],
        textos=[*_pie(W, n, 35.2, 4.1, 9.2), (W / 2, 27.4, CREDITO, 'OS', 6.6, 'c')],
        emblema=(W / 2 - 6, 13, 12))


def v3():
    """Solo tinta, A2 vertical: la plancha antes de colorear."""
    W, H = 420, 594
    q = .7071
    x0, x1, y0, sc, n = 39, 381, 126, .193, 14
    techo, mar, tira = 1800, 10.5, 13
    yt = y0 + techo * sc
    X = lambda x: round(x0 + (x - 54) / 486 * (x1 - x0), 1)  # noqa: E731
    sitio = {
        'wolf': (X(246), 150, AZUL), 'azul': (X(462), 80, ROSA), 'fernandina': (X(112), 60, OLIVA),
        'darwin': (X(370), 30, OCRE), 'alcedo': (X(196), 330, ROSA), 'negra': (X(500), 210, OLIVA),
        'santiago': (X(98), 30, OCRE), 'ecuador': (X(300), 90, OLIVA), 'crocker': (X(414), 180, AZUL),
        'joaquin': (X(186), 330, AZUL), 'pinta': (X(76), 60, ROSA), 'pajas': (X(492), 0, OCRE),
        'pinzon': (X(340), 210, ROSA), 'rabida': (X(262), 120, OCRE), 'marchena': (X(150), 180, OLIVA),
        'santafe': (X(438), 0, OLIVA), 'espanola': (X(318), 330, OCRE), 'hermanosur': (X(202), 330, ROSA),
        'hermanomed': (X(518), 330, ROSA), 'daphne': (X(390), 270, ROSA), 'bartolome': (X(84), 0, OCRE),
        'eden': (X(236), 0, OLIVA), 'cowley': (X(470), 330, OCRE), 'genovesa': (X(152), 150, ROSA),
        'baltra': (X(428), 270, AZUL), 'gardner': (X(266), 180, AZUL), 'chino': (X(182), 330, OCRE),
        'seymour': (X(360), 300, OLIVA), 'plaza': (X(118), 330, AZUL)}
    return dict(
        W=W, H=H, archivo='v3-solo-tinta', tamanos=(('A2', (420, 594)), ('A1', (594, 841))),
        color=False, ppp_lavado=425, x0=x0, x1=x1, y0=y0, escala=sc, n=n, techo=techo,
        mar=mar, tira=tira, cab=7, sitio=sitio, pt_num=8.5, pt_esc=7, grosor=.88, fuerza=1.18, sep=(.72, .25),
        sep_chico=(.55, .25), corte=.10, cruz=.52, orden=None, claros=[(X(314), y0 + .5, 6.5, 5.8)],
        cielo_hasta=1150, cielo_sep=.8, plancha=(13.5, 13.5, W - 13.5, H - 13.5),
        marco=(22, 34, 398, 573), marcos=((0, .75), (1.5, .15), (2.5, .15)), bandas=[],
        reglas=[(x0 - tira, y0 - mar, x1 + tira, y0 - mar, .16), (x0 - tira, yt, x1 + tira, yt, .16),
                (x0 - tira, yt + 7, x1 + tira, yt + 7, .16)],
        cartela=(W / 2, 525.5, 157, 36.5), **titulo(q),
        lista=dict(x0=35, x1=385, y=104, dy=6.75, col=3, pt=10.2, sep=9),
        detalles=[('barco', X(314), y0 - 3.4, 30 * sc), ('ave', 266, 462, 13, -8), ('ave', 282, 453, 8, 6),
                  ('nube', x0 - tira / 2, y0 + 400 * sc + 4, 8.5, 2.3)],
        textos=[*_pie(W, n, 30.2, 3.1, 7), (W / 2, 24.5, CREDITO, 'OS', 6, 'c')],
        emblema=(W / 2 - 4, 14.9, 8))


VERSIONES = {'v1': v1, 'v2': v2, 'v3': v3}
