# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: ver LICENSE y NOTICE en la raíz del repositorio.
"""Vistas de costa de las islas Galápagos: compone las láminas y escribe los PDF vectoriales.

    geodatos/.venv/bin/python arte-mapas/posters/02-perfiles-de-costa/lamina.py [v1 v2 v3]

Cada tamaño se graba de nuevo (no se reduce el grande): el hueco entre líneas y el grosor mínimo
son de imprenta, en milímetros reales. Después, `master.py` saca TIFF, JPEG, vistas y recortes.
"""
import math
import re
import sys
from pathlib import Path

import numpy as np
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

import grabado as B
import vistas as V

AQUI = Path(__file__).resolve().parent
ENTREGAS = Path('/Users/julian/.orca/bots/sosgalapagos/entregas')
SALIDA = ENTREGAS / 'posters/02-perfiles-de-costa'
EMBLEMA = ENTREGAS / 'carta-galapagos/emblema-art-galapagos.svg'
MM = 72 / 25.4
TINTA, PAPEL = '#2A241E', '#EFE6D2'
LAVADO = {'ocre': '#B5793A', 'verde': '#66806A'}
EXAG = 2.0
PT_MIN = 6.0

for n, f in (('Fell', 'IMFeENrm28P'), ('FellI', 'IMFeENit28P'), ('FellSC', 'IMFeENsc28P')):
    pdfmetrics.registerFont(TTFont(n, str(AQUI / f'fuentes/{f}.ttf')))

# Cumbres: posición aproximada; la exacta y la altura salen del DEM.
CUMBRES = {
    'La Cumbre': (-.37, -91.55), 'Volcán Wolf': (.02, -91.35), 'Volcán Ecuador': (-.01, -91.55),
    'Volcán Darwin': (-.18, -91.28), 'Volcán Alcedo': (-.43, -91.12), 'Cerro Azul': (-.92, -91.41),
    'Sierra Negra': (-.83, -91.15), 'Cumbre de Santiago': (-.22, -90.78), 'Cerro Crocker': (-.643, -90.327),
    'Cerro San Joaquín': (-.895, -89.50), 'Cerro Pajas': (-1.298, -90.455), 'punto más alto': (-1.38, -89.67),
    'Rábida': (-.415, -90.705), 'Pan de Azúcar': (-.255, -90.850), 'cumbre': (-.61, -90.665),
}
# clave: isla, desde dónde, observador (lat, lon), cumbre del rótulo, encuadre en grados respecto a ella,
#        otras cumbres que se rotulan, altura (m) desde la que el lavado es verde
VISTAS = {
    'fernandina': ('Fernandina', 'desde el oeste', -.346, -91.730, 'La Cumbre', -32, 35, ['Volcán Darwin'], 0),
    'isabela-o': ('Isabela', 'desde el oeste', .020, -91.660, 'Volcán Wolf', -18, 43, ['Volcán Ecuador'], 0),
    'isabela-so': ('Isabela', 'desde el suroeste', -1.049, -91.494, 'Cerro Azul', -33, 35, [], 0),
    'isabela-e': ('Isabela', 'desde el este', -.146, -91.117, 'Volcán Darwin', -38, 57, ['Volcán Wolf'], 0),
    'santiago': ('Santiago', 'desde el oeste', -.212, -90.932, 'Cumbre de Santiago', -27, 47, ['Pan de Azúcar', 'Rábida'], 480),
    'pinzon': ('Pinzón', 'desde el sur', -.703, -90.682, 'cumbre', -14, 16, [], 0),
    'floreana': ('Floreana', 'desde el norte', -1.155, -90.458, 'Cerro Pajas', -42, 17, [], 260),
    'santa-cruz': ('Santa Cruz', 'desde el sur', -.829, -90.276, 'Cerro Crocker', -36, 33, [], 220),
    'espanola': ('Española', 'desde el sur', -1.476, -89.687, 'punto más alto', -22, 38, [], 0),
    'san-cristobal': ('San Cristóbal', 'desde el sur', -1.027, -89.515, 'Cerro San Joaquín', -37, 38, [], 230),
}


def millas(m):
    n = round(m / V.MILLA * 2) / 2
    return f'{int(n)}' + ('½' if n % 1 else '')


class Lamina:
    def __init__(self, ruta, ancho, alto, s):
        self.W, self.H, self.s = ancho, alto, s
        self.c = canvas.Canvas(str(ruta), pagesize=(ancho * MM, alto * MM), pageCompression=1,
                               initialFontName='Fell')
        self.c.setTitle('Vistas de costa de las islas Galápagos')
        self.c.setAuthor('Art Galápagos')
        self.c.setFillColor(PAPEL)
        self.c.rect(0, 0, ancho * MM, alto * MM, stroke=0, fill=1)
        self.c.setFillColor(TINTA)
        self.c.setStrokeColor(TINTA)
        self.pt_min = 99.
        # hueco cerca, hueco lejos, grosor máximo (mm): más abierto en la lámina grande
        self.buril = (.40, .56, .33) if ancho > 1100 else (.34, .46, .25)

    def poligonos(self, ps, x0, y0, regla=1):
        """Cada polígono con 4 decimales de punto; en bloques para que ningún lector se atragante."""
        for k in range(0, len(ps), 400):
            p = self.c.beginPath()
            for x, y in ps[k:k + 400]:
                X, Y = (x + x0) * MM, (y + y0) * MM
                p.moveTo(X[0], Y[0])
                for a, b in zip(X[1:], Y[1:]):
                    p.lineTo(a, b)
                p.close()
            self.c.drawPath(p, stroke=0, fill=1, fillMode=regla)

    def linea(self, x0, y0, x1, y1, w):
        self.c.setLineWidth(w * MM)
        self.c.line(x0 * MM, y0 * MM, x1 * MM, y1 * MM)

    def texto(self, t, x, y, pt, fuente='FellI', esp=0., al='c'):
        """Texto en mm; esp = espaciado en puntos. al: i, c, d."""
        self.pt_min = min(self.pt_min, pt)
        assert pt >= PT_MIN, (t, pt)
        an = pdfmetrics.stringWidth(t, fuente, pt) + esp * (len(t) - 1)
        x = x * MM - {'i': 0, 'c': an / 2, 'd': an}[al]
        o = self.c.beginText(x, y * MM)
        o.setFont(fuente, pt)
        o.setCharSpace(esp)
        o.textOut(t)
        self.c.drawText(o)
        return an / MM

    def emblema(self, x, y, lado):
        for d in re.findall(r'<path[^>]* d="([^"]+)"', EMBLEMA.read_text()):
            p = self.c.beginPath()
            for op, a in re.findall(r'([MLCQZz])([^MLCQZz]*)', d):
                v = [float(q) for q in re.findall(r'-?[\d.]+', a)]
                q = [((x + v[i] / 400 * lado) * MM, (y + (1 - v[i + 1] / 400) * lado) * MM) for i in range(0, len(v) - 1, 2)]
                if op == 'M':
                    p.moveTo(*q[0])
                    for r in q[1:]:
                        p.lineTo(*r)
                elif op == 'L':
                    for r in q:
                        p.lineTo(*r)
                elif op == 'C':
                    for i in range(0, len(q), 3):
                        p.curveTo(*q[i], *q[i + 1], *q[i + 2])
                else:
                    p.close()
            self.c.drawPath(p, stroke=0, fill=1, fillMode=0)

    def rosa(self, x, y, r):
        """Rosa de rumbos de dieciséis puntas, mitad en tinta y mitad en papel."""
        c = self.c
        for rr, w in ((r * .60, .13), (r * .56, .08)):
            c.setLineWidth(w * MM)
            c.circle(x * MM, y * MM, rr * MM, stroke=1, fill=0)
        for k in range(32):
            a = k * math.pi / 16
            self.linea(x + r * .56 * math.sin(a), y + r * .56 * math.cos(a), x + r * .60 * math.sin(a), y + r * .60 * math.cos(a), .08)
        for paso, largo, base in ((22.5, .52, .10), (45, .72, .15), (90, 1., .17)):
            for k in range(int(360 / paso)):
                if paso < 90 and (k * paso) % (2 * paso) == 0:
                    continue
                a = math.radians(k * paso)
                da = math.pi / (4 if paso >= 45 else 8)
                punta = (x + r * largo * math.sin(a), y + r * largo * math.cos(a))
                for sg in (-1, 1):
                    b = (x + r * base * math.sin(a + sg * da), y + r * base * math.cos(a + sg * da))
                    p = c.beginPath()
                    p.moveTo(x * MM, y * MM)
                    p.lineTo(punta[0] * MM, punta[1] * MM)
                    p.lineTo(b[0] * MM, b[1] * MM)
                    p.close()
                    c.setFillColor(TINTA if sg > 0 else PAPEL)
                    c.setLineWidth(.09 * MM)
                    c.drawPath(p, stroke=1, fill=1)
        c.setFillColor(TINTA)

    def recuadro(self, m):
        for d, w in ((0, .55), (1.5, .14)):
            self.c.setLineWidth(w * MM)
            self.c.rect((m + d) * MM, (m + d) * MM, (self.W - 2 * m - 2 * d) * MM, (self.H - 2 * m - 2 * d) * MM, stroke=1, fill=0)


def mar(x0, x1, perfil, hondo, semilla):
    """Agua rayada: línea de horizonte y trazos que se separan, adelgazan y se rompen hacia abajo.

    Bajo cada isla el rayado se aprieta siguiendo su propia silueta invertida: el reflejo.
    """
    rng = np.random.default_rng(semilla)
    P = .25
    xs = np.arange(x0, x1, P)
    refl = B.gaussian_filter1d(perfil(xs), 6)
    out = [B.cinta(xs[::8], np.zeros(len(xs[::8])), np.full(len(xs[::8]), .20))]
    t, paso = .55, .50
    while t < hondo:
        cae = 1 - t / hondo
        den = np.clip((refl * 1.15 - t) / (refl * .5 + 1.2), 0, 1)   # 1 dentro del reflejo
        cerca = np.exp(-t / 5.)
        i = -int(rng.integers(0, 60))
        while i < len(xs):
            k = min(max(i, 0), len(xs) - 1)
            f = den[k] * .8 + cerca * .35 + (refl[k] > .4) * .10
            largo = rng.gamma(2.2, 1) * (3 + 13 * f + 5 * cae)
            hueco = rng.gamma(1.5, 1) * (1.0 + 26 * (1 - cae) ** 1.2 + 11 * (1 - min(f * 1.5, 1)))
            j = i + int(largo / P)
            a, b = max(i, 0), min(j, len(xs))
            if b - a > 8:
                x = xs[a:b:3]
                u = np.linspace(0, 1, len(x))
                w = (.08 + .20 * den[a:b:3] * cae + .05 * cerca) * np.clip(np.sin(u * math.pi) * 2.2, .25, 1)
                onda = .05 * np.sin(x / rng.uniform(1.6, 3.2) + rng.uniform(0, 6)) * min(1, t / 8)
                out.append(B.cinta(x, -t + onda, np.maximum(w, .08)))
            i = j + int(hueco / P) + 1
        t += paso
        paso *= 1.028
    return out


def fila(L, dem, claves, xa, xb, yh, semilla, color, hondo):
    """Una cinta de vistas sobre un horizonte común. Escala angular igual para todas."""
    s = L.s
    grados = sum(VISTAS[k][6] - VISTAS[k][5] for k in claves)
    hueco = 5 * s
    mmg = min(fila.mmg or 9, (xb - xa - hueco * (len(claves) - 1) - 2 * s) / grados)
    hueco = (xb - xa - 2 * s - mmg * grados) / (len(claves) - 1)
    x = xa + 1 * s
    sils = []
    tinta = []
    for n, k in enumerate(claves):
        isla, desde, la, lo, cum, g0, g1, otras, verde = VISTAS[k]
        plat, plon, palt = V.cumbre(dem, *CUMBRES[cum])
        az, dist = V.rumbo(la, lo, plat, plon)
        v = B.Vista(dem, la, lo, az + g0, az + g1, mmg, EXAG, semilla=11 * n + semilla)
        assert v.dmin > 7800, (k, v.dmin)
        pol, lin = v.trazos(*L.buril)
        if color:
            for tin, anillos in v.lavados(verde):
                L.c.setFillColor(LAVADO[tin])
                L.c.setFillAlpha(.085 if tin == 'ocre' else .13)
                L.poligonos(anillos, x, yh, regla=0)
            L.c.setFillAlpha(1)
            L.c.setFillColor(TINTA)
        tinta.append((pol + lin, x))
        sils.append((x, v))
        # rótulos de cumbres
        for c in [cum] + otras:
            a, b, h = V.cumbre(dem, *CUMBRES[c], radio=2000 if c in ('Rábida', 'Pan de Azúcar') else 4000)
            z, d = V.rumbo(la, lo, a, b)
            xc = ((z - v.az0 + 180) % 360 - 180) * mmg
            assert 0 < xc < v.ancho, (k, c)
            ang = math.degrees(math.atan2(h - d * d / 2 / V.R - V.OJO, d)) * mmg * EXAG
            i = int(xc / B.G)
            q = int(2.5 * mmg / B.G)
            techo = v.sil[max(0, i - q):i + q].max()
            print(f'   {k}: {c} {h:.0f} m, {V.cuadrante(z)}, {d / V.MILLA:.1f} mi, visible {ang / v.sil[i]:.2f}')
            if c not in ('cumbre', 'punto más alto', 'Cumbre de Santiago'):
                L.texto(c, x + xc, yh + techo + 2.6 * s + .6, max(PT_MIN + .3, 14.5 * s))
        # pie de la vista
        cx = x + v.ancho / 2
        yb = yh - hondo - 10 * s
        L.texto(isla.upper(), cx, yb, 19 * s, 'Fell', esp=4.4 * s)
        nombre = {'punto más alto': 'el punto más alto', 'cumbre': 'la cumbre', 'Cumbre de Santiago': 'la cumbre',
                  'La Cumbre': 'el volcán La Cumbre', 'Volcán Wolf': 'el volcán Wolf', 'Volcán Darwin': 'el volcán Darwin'}.get(cum, 'el ' + cum)
        L.texto(f'{desde}; {nombre} al {V.cuadrante(az)}, a {millas(dist)} millas', cx, yb - 8 * s, 16 * s)
        x += v.ancho + hueco

    def perfil(xs):
        r = np.zeros(len(xs))
        for x0, v in sils:
            i = ((xs - x0) / B.G).astype(int)
            ok = (i >= 0) & (i < len(v.sil))
            r[ok] = (v.sil * v.rampa)[i[ok]]
        return r
    L.poligonos(mar(xa, xb, perfil, hondo, semilla), 0, yh)
    for p, x0 in tinta:
        L.poligonos(p, x0, yh)
    print(f'   escala {mmg:.2f} mm/grado, {sum(len(p) for p, _ in tinta)} trazos')
    return mmg


fila.mmg = None


def escala(L, x, y, mmg, al='d'):
    """Cinco millas vistas de frente a diez millas: en una vista en perspectiva no hay otra escala honrada."""
    s = L.s
    k = [2 * math.degrees(math.atan(m / 2 / 10)) * mmg for m in range(6)]
    x0 = x - k[-1]
    h = 1.3 * s
    L.c.setLineWidth(.12 * MM)
    for i in range(5):
        L.c.rect((x0 + k[i]) * MM, y * MM, (k[i + 1] - k[i]) * MM, h * MM, stroke=1, fill=i % 2 == 0)
    for i in (0, 1, 2, 3, 4, 5):
        L.texto(str(i), x0 + k[i], y + h + 1.5 * s, max(PT_MIN + .2, 10.5 * s), 'Fell')
    L.texto('Millas náuticas, vistas a diez millas de distancia', x, y - 5.6 * s, max(PT_MIN + .2, 12.5 * s), al='d')
    return x0


PIE = ['Dibujadas del relieve real, a cinco metros sobre el mar y con la curvatura de la Tierra. Exageración vertical ×2. '
       'Rumbos verdaderos. Lámina para mirar, no para navegar.',
       'Relieve: Copernicus DEM GLO-30. Produced using Copernicus WorldDEM-30 © DLR e.V. 2010–2014 and © Airbus Defence and Space GmbH 2014–2018 provided under COPERNICUS '
       'by the European Union and ESA; all rights reserved.']


def componer(dem, ruta, W, H, filas, color, s):
    L = Lamina(ruta, W, H, s)
    m = 22 * s
    L.recuadro(m)
    xa, xb = m + 14 * s, W - m - 14 * s
    ytit = H - m - 25 * s
    L.texto('VISTAS DE COSTA', xa, ytit, 42 * s, 'Fell', esp=8 * s, al='i')
    L.texto('DE LAS ISLAS GALÁPAGOS', xa, ytit - 13 * s, 21 * s, 'Fell', esp=5.2 * s, al='i')
    L.texto('como las vería un barco al acercarse, de oeste a este', xa, ytit - 23.5 * s, 18 * s, al='i')
    n = len(filas)
    hondo = (54 if n == 1 else 29) * s
    ys = [178 * s] if n == 1 else [250, 112]
    fila.mmg = None
    for i, (claves, yh) in enumerate(zip(filas, ys)):
        mmg = fila(L, dem, claves, xa, xb, yh, 5 + 100 * i, color, hondo)
        fila.mmg = mmg
    r = 20 * s
    L.rosa(xb - r, H - m - 12 * s - r, r)
    escala(L, xb - 2 * r - 14 * s, H - m - 12 * s - r - .5 * s, mmg)
    yp = m + 14 * s
    e = 20 * s
    L.emblema(xb - e, m + 7.5 * s, e)
    L.texto('ART GALÁPAGOS', xb - e - 4 * s, yp + .5 * s, max(7, 12 * s), 'Fell', esp=2.2 * s, al='d')
    for i, t in enumerate(PIE):
        L.texto(t, xa, yp + (2.4 - 5 * i) * s, max(PT_MIN + .1, 9.4 * s), 'FellI' if i == 0 else 'Fell', al='i')
    L.c.save()
    print(f'{ruta.name}: {W}×{H} mm, texto mínimo {L.pt_min:.1f} pt, {ruta.stat().st_size / 1e6:.1f} MB')


UNA = [['fernandina', 'isabela-o', 'isabela-so', 'santiago', 'floreana', 'santa-cruz', 'espanola', 'san-cristobal']]
DOS = [['fernandina', 'isabela-o', 'isabela-so', 'isabela-e', 'santiago'],
       ['pinzon', 'floreana', 'santa-cruz', 'espanola', 'san-cristobal']]
PIEZAS = {
    'v1': [('v1-grabado-linea-negra_1500x375mm', 1500, 375, UNA, False, 1.), ('v1-grabado-linea-negra_1000x250mm', 1000, 250, UNA, False, 2 / 3)],
    'v2': [('v2-coloreada-a-mano_1500x375mm', 1500, 375, UNA, True, 1.), ('v2-coloreada-a-mano_1000x250mm', 1000, 250, UNA, True, 2 / 3)],
    'v3': [('v3-dos-filas_1189x396mm', 1189, 396, DOS, False, 1.)],
}

if __name__ == '__main__':
    (SALIDA / 'master').mkdir(parents=True, exist_ok=True)
    dem = V.cargar()
    for v in sys.argv[1:] or PIEZAS:
        for nombre, W, H, filas, color, s in PIEZAS[v]:
            componer(dem, SALIDA / f'master/{nombre}.pdf', W, H, filas, color, s)
