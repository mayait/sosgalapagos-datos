# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: ver LICENSE y NOTICE en la raíz del repositorio.
"""Compone las tres láminas de «Alturas comparadas» en PDF: la tinta en vector y el lavado como imagen debajo.

Uso: python lamina.py [v1 v2 v3] [--borrador]
"""
import math
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont as FT
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image, ImageCms
from pypdf import PdfWriter, apply_configuration, get_configuration
from pypdf.generic import ArrayObject, DictionaryObject, NameObject, NumberObject, StreamObject
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from scipy import ndimage as ndi

import relieve
from adornos import ave, barco, cielo, nube, olas, rasgo, velas
from grabado import PX, campo_tono, cinta, crestas, ruido1, sombreado
from lavado import pintar

AQUI = Path(__file__).parent
CACHE = relieve.CACHE
ENTREGA = Path(os.environ.get('ENTREGA_06', Path(os.environ.get('ENTREGAS', 'entregas')) / 'posters/06-alturas-comparadas'))
EMBLEMA = Path(os.environ.get('ENTREGAS', 'entregas')) / 'carta-galapagos/emblema-art-galapagos.svg'
MM = 72 / 25.4
SANGRE = 5  # mm de papel fuera del corte, a tamaño base
PAPEL = (0xF0, 0xE7, 0xD3)
TINTA = (0x33 / 255, 0x29 / 255, 0x1F / 255)
OLIVA, OCRE, ROSA, AZUL = (0x8C, 0x94, 0x70), (0xC9, 0xA3, 0x68), (0xC0, 0x8B, 0x76), (0x9D, 0xB0, 0xB5)

from versiones import VERSIONES  # noqa: E402


def fuentes():
    CACHE.mkdir(parents=True, exist_ok=True)
    for nombre, peso in (('Bodoni', 400), ('BodoniN', 600)):
        f = CACHE / f'{nombre}.ttf'
        if not f.exists():
            instantiateVariableFont(FT(AQUI / 'fuentes/BodoniModa.ttf'), {'opsz': 30, 'wght': peso}).save(f)
        pdfmetrics.registerFont(TTFont(nombre, str(f)))
    for n, f in (('OS', 'Regular'), ('OSI', 'Italic'), ('OSB', 'Bold')):
        pdfmetrics.registerFont(TTFont(n, str(AQUI / f'fuentes/OldStandardTT-{f}.ttf')))
    pdfmetrics.registerFont(TTFont('Pinyon', str(AQUI / 'fuentes/PinyonScript-Regular.ttf')))


# pares que la fuente deja abiertos en mayúsculas espaciadas (en emes)
KERN = {'PA': -.095, 'AT': -.075, 'LT': -.07, 'UA': -.03, 'LÁ': -.02, 'RA': -.015, 'IV': -.01}


class Hoja:
    """Lienzo en milímetros con el origen abajo a la izquierda."""

    def __init__(self, ruta, W, H, titulo, pagina=None, sangre=0):
        pw, ph = pagina or (W, H)
        b = sangre * pw / W * MM
        tam = (pw * MM + 2 * b, ph * MM + 2 * b)
        self.c = canvas.Canvas(str(ruta), pagesize=tam, pageCompression=1, bleedBox=(0, 0, *tam),
                               trimBox=(b, b, tam[0] - b, tam[1] - b),
                               initialFontName='OS')  # sin la Helvetica que reportlab declara por defecto
        self.c.translate(b, b)
        self.c.scale(pw / W, ph / H)  # las series A se redondean al milímetro: difiere un 0,1 %
        self.c.setTitle(titulo)
        self.c.setAuthor('Art Galápagos')
        self.c.setFillColorRGB(*TINTA)
        self.c.setStrokeColorRGB(*TINTA)
        self.W, self.H = W, H

    def fondo(self, jpg):
        s = SANGRE * MM
        self.c.drawImage(str(jpg), -s, -s, self.W * MM + 2 * s, self.H * MM + 2 * s)

    def poligonos(self, ps):
        """Trazos rellenos. Uno por objeto: si se unieran, los cruces quedarían en blanco."""
        for p in ps:
            q = np.round(np.asarray(p) * MM, 2)
            self.c._code.append(f'{q[0, 0]:g} {q[0, 1]:g} m ' + ' '.join(f'{x:g} {y:g} l' for x, y in q[1:]) + ' f')

    def linea(self, x0, y0, x1, y1, w):
        self.c.setLineWidth(w * MM)
        self.c.line(x0 * MM, y0 * MM, x1 * MM, y1 * MM)

    def caja(self, x0, y0, x1, y1, w):
        self.c.setLineWidth(w * MM)
        self.c.rect(x0 * MM, y0 * MM, (x1 - x0) * MM, (y1 - y0) * MM)

    def ancho(self, s, f, pt, esp=0):
        return (pdfmetrics.stringWidth(s, f, pt) + esp * pt * (len(s) - 1)) / MM

    def texto(self, x, y, s, f, pt, al='i', esp=0):
        """esp: espacio entre letras en emes."""
        ks = [KERN.get(s[i:i + 2], 0) if f.startswith('Bodoni') else 0 for i in range(len(s))]
        a = self.ancho(s, f, pt, esp) + sum(ks) * pt / MM
        x -= {'i': 0, 'c': a / 2, 'd': a}[al]
        t = self.c.beginText(x * MM, y * MM)
        t.setFont(f, pt)
        if any(ks):
            for ch, q in zip(s, ks):
                t.setCharSpace((esp + q) * pt)
                t.textOut(ch)
        else:
            t.setCharSpace(esp * pt)
            t.textOut(s)
        self.c.drawText(t)
        return a

    def titulo_grabado(self, x, y, s, f, pt, esp, paso=.42, raya=.2):
        """Letra abierta: contorno fino, cuerpo rayado en horizontal y canto derecho grueso."""
        fuente = FT(CACHE / f'{f}.ttf')
        gs, cm, hm = fuente.getGlyphSet(), fuente.getBestCmap(), fuente['hmtx']
        k = pt / fuente['head'].unitsPerEm
        ks = [KERN.get(s[i:i + 2], 0) * pt for i in range(len(s))]
        an = sum(hm[cm[ord(ch)]][0] for ch in s) * k + esp * pt * (len(s) - 1) + sum(ks)
        x0 = x * MM - an / 2

        def trazo(dx, dy):
            p = self.c.beginPath()
            px = x0 + dx
            for ch, q0 in zip(s, ks):
                pen = DecomposingRecordingPen(gs)
                gs[cm[ord(ch)]].draw(pen)
                P = lambda q: (px + q[0] * k, y * MM + dy + q[1] * k)  # noqa: E731
                act = None
                for op, a in pen.value:
                    if op == 'moveTo':
                        act = a[0]
                        p.moveTo(*P(act))
                    elif op == 'lineTo':
                        act = a[0]
                        p.lineTo(*P(act))
                    elif op == 'curveTo':
                        p.curveTo(*P(a[0]), *P(a[1]), *P(a[2]))
                        act = a[2]
                    elif op == 'qCurveTo':
                        pts = list(a)
                        for i, q in enumerate(pts[:-1]):
                            fin = pts[i + 1] if i == len(pts) - 2 else ((q[0] + pts[i + 1][0]) / 2, (q[1] + pts[i + 1][1]) / 2)
                            c1 = (act[0] + 2 / 3 * (q[0] - act[0]), act[1] + 2 / 3 * (q[1] - act[1]))
                            c2 = (fin[0] + 2 / 3 * (q[0] - fin[0]), fin[1] + 2 / 3 * (q[1] - fin[1]))
                            p.curveTo(*P(c1), *P(c2), *P(fin))
                            act = fin
                    elif op in ('closePath', 'endPath'):
                        p.close()
                px += hm[cm[ord(ch)]][0] * k + esp * pt + q0
            return p
        alto = pt * .74
        d = pt * .022
        self.c.drawPath(trazo(d, -d), stroke=0, fill=1)  # canto
        self.c.saveState()
        self.c.setFillColorRGB(*(v / 255 for v in PAPEL))
        self.c.drawPath(trazo(0, 0), stroke=0, fill=1)
        self.c.restoreState()
        self.c.saveState()
        self.c.clipPath(trazo(0, 0), stroke=0, fill=0)
        n = int(alto / (paso * MM)) + 2
        for i in range(n):  # rayado que se cierra hacia abajo
            yy = y * MM - pt * .02 + i * paso * MM
            w = raya * (1.35 - .8 * i / n)
            # polígono apenas ondulado: una recta exacta se ajusta al píxel al pasarla a imagen y deja bandas
            xs = np.linspace(x0 - 5, x0 + an + 5, 200) / MM
            self.poligonos([cinta(xs, yy / MM + .012 * np.sin(xs * .9 + i * 2.1), np.full(200, w))])
        self.c.restoreState()
        self.c.setLineWidth(max(.12, pt * .0022) * MM)
        self.c.drawPath(trazo(0, 0), stroke=1, fill=0)
        return an / MM

    def emblema(self, x, y, lado):
        """Emblema de Art Galápagos (trazados M/L/Q/C/Z rellenos, un solo color)."""
        r = ET.parse(EMBLEMA).getroot()
        k = lado * MM / 400
        self.c.saveState()
        self.c.translate(x * MM, (y + lado) * MM)
        self.c.scale(k, -k)
        for e in r.iter('{http://www.w3.org/2000/svg}path'):
            p = self.c.beginPath()
            act = (0, 0)
            for op, arg in re.findall(r'([MLQCHVZ])([^MLQCHVZ]*)', e.get('d')):
                v = [float(t) for t in re.findall(r'-?\d*\.?\d+(?:e-?\d+)?', arg)]
                pts = list(zip(v[::2], v[1::2]))
                if op == 'M':
                    p.moveTo(*pts[0])
                    for q in pts[1:]:
                        p.lineTo(*q)
                    act = pts[-1]
                elif op == 'L':
                    for q in pts:
                        p.lineTo(*q)
                    act = pts[-1]
                elif op == 'Q':
                    for q, fin in zip(pts[::2], pts[1::2]):
                        p.curveTo(*(act[i] + 2 / 3 * (q[i] - act[i]) for i in (0, 1)),
                                  *(fin[i] + 2 / 3 * (q[i] - fin[i]) for i in (0, 1)), *fin)
                        act = fin
                elif op == 'C':
                    for a, b, fin in zip(pts[::3], pts[1::3], pts[2::3]):
                        p.curveTo(*a, *b, *fin)
                        act = fin
                elif op == 'Z':
                    p.close()
                else:
                    raise ValueError(op)
            self.c.drawPath(p, stroke=0, fill=1, fillMode=0 if e.get('fill-rule') == 'evenodd' else 1)
        self.c.restoreState()


def orden():
    """Cumbres de mayor a menor por la altura que se rotula."""
    ks = sorted(relieve.ALTURAS, key=lambda k: -relieve.ALTURAS[k][0])
    return [(i + 1, k, relieve.ALTURAS[k][0]) for i, k in enumerate(ks)]


def montes(cfg, rng):
    """Dibuja cada cumbre. Devuelve trazos (mm), regiones de lavado y la posición de los números."""
    x0, x1, y0 = cfg['x0'], cfg['x1'], cfg['y0']
    sc, n = cfg['escala'], cfg['n']
    nx = int((x1 - x0) / PX) + 1
    ny = int(cfg['techo'] * sc / PX) + 2
    ks = [k for _, k, _ in orden() if k in cfg['sitio']]
    num = {k: i for i, k, _ in orden()}
    if cfg.get('orden'):  # quién va delante, si no es por altura
        ks = sorted(ks, key=cfg['orden'])
    V = {}
    for k in ks:
        X, az = cfg['sitio'][k][:2]
        an = max(relieve.recorte(k)[0].shape) * 30
        s, sl = (45, 110) if an > 8000 else (22, 45) if an > 3000 else (8, 14)
        f = CACHE / f"v-{k}-{relieve.ALTURAS[k][0]}-{az}-{n}-{sc}-{X}-{x0}-{x1}.npz"
        if f.exists():
            z = np.load(f)
            v = {q: z[q] for q in ('D', 'gu', 'gv', 'sil')}
            v.update({q: float(z[q]) for q in ('pu', 'alto')})
        else:
            v = relieve.vista(k, az, PX * n / sc, PX / sc, s, ((x0 - X) * n / sc, (x1 - X) * n / sc), sl)
            np.savez(f, **v)
        v.update(X=X, an=an, n=n, j0=int(round((X - x0) / PX - v['pu'] / (PX * n / sc))))
        V[k] = v
    # perfil de cada cumbre en la malla común, en mm sobre el mar
    S = {}
    for k in ks:
        v = V[k]
        s = np.zeros(nx)
        a, b = max(0, v['j0']), min(nx, v['j0'] + len(v['sil']))
        s[a:b] = v['sil'][a - v['j0']:b - v['j0']] * sc
        S[k] = s
    # números: justo encima de la cumbre, o donde diga la composición
    pt = cfg['pt_num']
    sitio_num, huecos = {}, []
    for k in ks:
        dx, dy = (cfg.get('num', {}).get(k) or (0, 0))
        jx = int((V[k]['X'] - x0) / PX)
        w = 3 + .20 * pt * len(str(num[k]))
        top = S[k][max(0, jx - int(1.6 / PX)):jx + int(1.6 / PX) + 1].max()
        cx, cy = V[k]['X'] + dx, y0 + top + 1.5 + dy
        sitio_num[k] = (cx, cy)
        huecos.append((cx, cy + pt * .115, w / 2 + .2, pt * .115 + 1.0))
    trazos, lav = [], []
    yy = np.arange(ny)[:, None] * PX
    xx = np.arange(nx)[None, :] * PX + x0
    libre = np.ones((ny, nx), bool)
    huecos += cfg.get('claros', [])
    for cx, cy, a, b in huecos:
        i0, i1 = int((cy - b - y0) / PX), int((cy + b - y0) / PX) + 2
        j0, j1 = int((cx - a - x0) / PX), int((cx + a - x0) / PX) + 2
        i0, j0 = max(0, i0), max(0, j0)
        q = ((xx[:, j0:j1] - cx) / a) ** 2 + ((yy[i0:i1] + y0 - cy) / b) ** 2 > 1
        libre[i0:i1, j0:j1] &= q
    for o, k in enumerate(ks):
        v, s = V[k], S[k]
        fr = np.zeros(nx)
        for d in ks[o + 1:]:
            fr = np.maximum(fr, S[d])
        # el blanco entre un monte y el de delante
        frg = np.where(fr > .3, ndi.maximum_filter1d(fr, 5) + .45, 0)
        h, w = v['D'].shape
        ja, jb = max(0, v['j0']), min(nx, v['j0'] + w)
        la, lb = ja - v['j0'], jb - v['j0']
        h = min(h, ny)
        W = {q: v[q][:h, la:lb] for q in ('D', 'gu', 'gv')}
        W['n'] = n
        z = yy[:h]
        vis = ~np.isnan(W['D']) & (z > frg[None, ja:jb]) & (z < s[None, ja:jb])
        ok = vis & libre[:h, ja:jb] & (z > .4)
        lej = 1 - o / max(1, len(ks) - 1)  # 1 al fondo, 0 delante
        gr = cfg['grosor']
        fz = cfg['fuerza'] * (1.0 - .22 * lej)
        chico = v['an'] < 3000
        ps = sombreado(W, ok, rng, fz, sep=cfg['sep_chico'] if chico else cfg['sep'],
                       ancho=(.07 * gr, (.36 - .10 * lej) * gr), corte=cfg['corte'],
                       salto=np.inf if chico else 400.0)
        if cfg.get('cruz'):
            ps += sombreado(W, ok, rng, fz, sep=(.8, .42), ancho=(.05 * gr, .15 * gr), corte=cfg['cruz'],
                            salto=np.inf if chico else 400.0, giro=-52)
        P = [np.c_[p[:, 0] * PX + x0 + ja * PX, p[:, 1] * PX + y0] for p in ps]
        # crestas interiores
        um, ml = (420., 24) if v['an'] > 8000 else (130., 14) if v['an'] > 3000 else (45., 10)
        for x, y, sa in crestas(W['D'], ok, um, ml):
            m = len(x)
            y = ndi.gaussian_filter1d(y, 1.3, mode='nearest')
            r = np.arange(m)
            g = (.10 + .13 * np.clip(np.log2(ndi.gaussian_filter1d(sa, 3) / um) / 3, 0, 1)) * gr * (1 - .3 * lej)
            g = g * np.clip(np.minimum(r + .5, m - r - .5) / 8, .15, 1)
            P.append(np.c_[cinta(x * PX, y * PX, g)] + [x0 + ja * PX, y0])
        # contorno: más grueso en la ladera de la sombra
        ve = (s > .35) & (s > np.where(fr > .3, fr + .22, 0))
        jj = np.arange(nx)
        ve &= libre[np.clip((s / PX).astype(int), 0, ny - 1), jj]
        pend = np.gradient(ndi.gaussian_filter1d(s, 4), PX)
        lab, q = ndi.label(ve)
        for sl, in ndi.find_objects(lab):
            if sl.stop - sl.start < 6:
                continue
            x = jj[sl] * PX + x0
            y = s[sl] + y0
            g = (.24 + .17 * np.clip(-pend[sl] / 2, -.4, 1)) * gr * (1 - .25 * lej)
            m = len(x)
            # reparte por longitud de arco: en las paredes el perfil sube mucho en un solo píxel
            L = np.r_[0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))]
            t = np.linspace(0, L[-1], max(4, int(L[-1] / .22)))
            x, y, g = np.interp(t, L, x), np.interp(t, L, y), np.interp(t, L, g)
            x, y = ndi.gaussian_filter1d(x, 1.1, mode='nearest'), ndi.gaussian_filter1d(y, 1.1, mode='nearest')
            m = len(x)
            g = g * (1 + .13 * ruido1(m, 25, rng))
            P.append(cinta(x, y, np.maximum(g, .06)))
        trazos.append((k, P))
        R = np.zeros((ny, nx), bool)
        R[:, :] = (yy > fr[None, :]) & (yy < s[None, :])
        T = None
        if cfg['color']:
            T = np.zeros((ny, nx), 'f4')
            T[:h, ja:jb] = ndi.gaussian_filter(campo_tono(W, vis), 5)
        lav.append((R, cfg['sitio'][k][2], lej, T))
        print(f'  {num[k]:2d} {k:11s} trazos {len(P)}', flush=True)
    return trazos, lav, sitio_num, S


def escalas(H, cfg):
    """Metros a la izquierda y pies a la derecha, en tiras como las de Finley."""
    x0, x1, y0, sc, a = cfg['x0'], cfg['x1'], cfg['y0'], cfg['escala'], cfg['tira']
    yt = y0 + cfg['techo'] * sc
    pt = cfg['pt_esc']
    for lado, (xa, sg, uni, paso, men, cada, nombre) in enumerate((
            (x0, -1, 1.0, 100, 20, 500, 'metros'), (x1, 1, .3048, 500, 100, 1000, 'pies'))):
        xb = xa + sg * a
        for x, w in ((xa, .2), (xa + sg * .9, .1), (xb, .2)):
            H.linea(x, y0 - cfg['mar'], x, yt, w)
        v = 0
        while v * uni <= cfg['techo']:
            y = y0 + v * uni * sc
            may = v % cada == 0
            med = v % paso == 0
            H.linea(xa + sg * .9, y, xa + sg * (3.6 if may else 2.6 if med else 1.7), y, .22 if may else .12)
            if med and v and v * uni < cfg['techo'] - 12:
                s = f'{v:,}'.replace(',', '\u2009') if v >= 10000 else str(v)
                H.texto(xa + sg * 4.6, y - pt * .115, s, 'OSB' if may else 'OS', pt if may else pt * .9,
                        'd' if sg < 0 else 'i')
            v += men
        H.texto((xa + xb) / 2, yt + cfg['cab'] * .35, nombre, 'OSI', pt * 1.1, 'c')
    return yt


def cartela(H, cfg, rng):
    """Título en una plancha de esquinas rebajadas, con rasgos de pluma."""
    cx, cy, a, b = cfg['cartela']  # centro y semiejes
    k = cfg['ct']
    r = 5.5 * k
    for d, w in ((0, .45), (1.3 * k, .13)):
        pts = []
        for sx, sy, t0 in ((1, 1, 180), (-1, 1, 270), (-1, -1, 0), (1, -1, 90)):
            # esquina cóncava recorrida en sentido contrario a las agujas
            ox, oy = cx + sx * a, cy + sy * b
            t = np.radians({(1, 1): np.linspace(270, 180, 24), (-1, 1): np.linspace(0, -90, 24),
                            (-1, -1): np.linspace(90, 0, 24), (1, -1): np.linspace(180, 90, 24)}[(sx, sy)])
            pts.append(np.c_[ox + (r + d) * np.cos(t), oy + (r + d) * np.sin(t)]
                       + [-sx * d * 0, 0])
        p = np.concatenate(pts)
        if d:
            p = np.c_[cx + np.clip(p[:, 0] - cx, -(a - d), a - d), cy + np.clip(p[:, 1] - cy, -(b - d), b - d)]
        q = H.c.beginPath()
        q.moveTo(*(p[0] * MM))
        for z in p[1:]:
            q.lineTo(*(z * MM))
        q.close()
        H.c.setLineWidth(w * MM * max(1, k * .9))
        H.c.drawPath(q)
    L = cfg['titulo']
    for tipo, s, dy, pt, esp in L:
        if tipo == 'g':
            H.titulo_grabado(cx, cy + dy, s, 'BodoniN', pt, esp)
        else:
            H.texto(cx, cy + dy, s, tipo, pt, 'c', esp)
    for dx, dy, an, al, esp in cfg['rasgos']:
        for sg in (1, -1):
            H.poligonos(rasgo(cx + sg * dx, cy + dy, sg * an, al, esp))


def lista(H, cfg):
    it = [(i, *relieve.CUMBRES[k][:2], m if relieve.ALTURAS[k][1] else f'≈\u2009{m}') for i, k, m in orden() if k in cfg['sitio']]
    it.append((None, 'Donde empieza la garúa', 'barlovento de Santa Cruz', 400))
    L = cfg['lista']
    nc, pt, dy = L['col'], L['pt'], L['dy']
    por = math.ceil(len(it) / nc)
    g = L['sep']
    an = (L['x1'] - L['x0'] - g * (nc - 1)) / nc
    for j, (i, nom, isla, m) in enumerate(it):
        c, f = divmod(j, por)
        x, y = L['x0'] + c * (an + g), L['y'] - f * dy
        if i:
            H.texto(x + pt * .48, y, f'{i}.', 'OS', pt, 'd')
        else:
            H.poligonos(nube(x + pt * .27, y + pt * .06, pt * .42, pt * .12))
        xx = x + pt * .62
        xx += H.texto(xx, y, nom + (',' if isla else ''), 'OS', pt)
        if isla:
            xx += pt * .09 + H.texto(xx + pt * .09, y, isla, 'OSI', pt)
        s = f'{m}\u2009m'
        a = H.ancho(s, 'OS', pt)
        H.texto(x + an, y, s, 'OS', pt, 'd')
        xp = x + an - a - 1.2
        paso = pt * .115
        q = math.ceil((xx + 1.2) / paso) * paso
        while q < xp:
            H.c.circle(q * MM, (y + .12) * MM, .11 * MM, stroke=0, fill=1)
            q += paso
        if f == 0 and c:
            H.linea(x - g / 2, y + dy * .75, x - g / 2, y - (por - 1) * dy - dy * .3, .12)


def con_sangre(im, ppp):
    """El papel sigue 5 mm más allá del corte (reflejado, para que no haya junta)."""
    m = round(SANGRE / 25.4 * ppp)
    w, h = im.size
    g = Image.new('RGB', (w + 2 * m, h + 2 * m))
    g.paste(im, (m, m))
    volt = Image.Transpose
    for a, x in (((m, m, 2 * m, m + h), 0), ((w, m, w + m, m + h), w + m)):
        g.paste(g.crop(a).transpose(volt.FLIP_LEFT_RIGHT), (x, m))
    for a, y in (((0, m, w + 2 * m, 2 * m), 0), ((0, h, w + 2 * m, h + m), h + m)):
        g.paste(g.crop(a).transpose(volt.FLIP_TOP_BOTTOM), (0, y))
    return g


def perfilar(pdf):
    """Declara sRGB como el RGB del documento, para que la imprenta no tenga que adivinarlo."""
    holgura = get_configuration().with_overwrites(maximum_declared_stream_length=2 ** 30)  # el lavado pasa de 75 MB
    with apply_configuration(holgura):
        w = PdfWriter(clone_from=str(pdf))
    icc = StreamObject()
    icc.set_data(ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes())
    icc[NameObject('/N')] = NumberObject(3)
    ref = w._add_object(icc.flate_encode())
    for p in w.pages:
        r = p['/Resources'].get_object()
        r[NameObject('/ColorSpace')] = DictionaryObject(
            {NameObject('/DefaultRGB'): ArrayObject([NameObject('/ICCBased'), ref])})
    w.write(str(pdf))


def componer(v, borrador=False):
    cfg = VERSIONES[v]()
    rng = np.random.default_rng(1707)
    fuentes()
    trazos, lav, nums, S = montes(cfg, rng)
    fondo = CACHE / f'fondo-{v}{"-b" if borrador else ""}.jpg'
    ppp = 120 if borrador else cfg['ppp_lavado']
    con_sangre(pintar(cfg, lav, rng, ppp, PAPEL), ppp).save(fondo, quality=97, subsampling=0)
    del lav
    env = np.max(np.array(list(S.values())), 0)
    if cfg.get('cielo_hasta'):
        cfg['claros'] = cfg.get('claros', []) + [(a, b + cfg['pt_num'] * .115, 3.6, 2.6) for a, b in nums.values()]
    agua = olas(cfg, env, rng) + (cielo(cfg, env, rng) if cfg.get('cielo_hasta') else [])
    carpeta = CACHE / 'borrador' if borrador else ENTREGA / 'master'
    carpeta.mkdir(parents=True, exist_ok=True)
    # el mismo dibujo a cada tamaño: la tinta es vector y el lavado da 424 ppp en el mayor
    estado = rng.bit_generator.state
    for t, pag in cfg['tamanos'][:1 if borrador else None]:
        for sangre, cola in ((0, ''), (SANGRE, '_con-sangre')):
            rng.bit_generator.state = estado  # el barco y las aves, idénticos en todos los archivos
            _hoja(cfg, carpeta / f"{cfg['archivo']}_{t}{cola}.pdf", pag, trazos, nums, agua, fondo, rng, sangre)


def _hoja(cfg, destino, pagina, trazos, nums, agua, fondo, rng, sangre):
    W, Hh = cfg['W'], cfg['H']
    H = Hoja(destino, W, Hh, 'Cuadro comparativo de las alturas de las islas Galápagos', pagina, sangre)
    H.fondo(fondo)
    x0, x1, y0 = cfg['x0'], cfg['x1'], cfg['y0']
    yt = y0 + cfg['techo'] * cfg['escala']
    for _, ps in trazos:
        H.poligonos(ps)
    H.poligonos(agua)
    for tipo, *a in cfg['detalles']:
        if tipo == 'barco':  # el paño se deja del color del papel
            H.c.setFillColorRGB(*(v / 255 for v in PAPEL))
            H.poligonos(velas(*a))
            H.c.setFillColorRGB(*TINTA)
        H.poligonos({'barco': barco, 'ave': ave, 'nube': nube}[tipo](*a, rng=rng))
    num = {k: i for i, k, _ in orden()}
    for k, (cx, cy) in nums.items():
        H.texto(cx, cy, str(num[k]), 'OS', cfg['pt_num'], 'c')
    # marcos
    H.linea(x0, y0 - cfg['mar'], x1, y0 - cfg['mar'], .2)
    escalas(H, cfg)
    for m, w in cfg['marcos']:
        a, b, c, d = cfg['marco']
        H.caja(a + m, b + m, c - m, d - m, w)
    for q in cfg['reglas']:
        H.linea(*q)
    cartela(H, cfg, rng)
    lista(H, cfg)
    for x, y, s, f, pt, al in cfg['textos']:
        H.texto(x, y, s, f, pt, al)
    H.emblema(*cfg['emblema'])
    H.c.showPage()
    H.c.save()
    perfilar(destino)
    print(destino, f'{destino.stat().st_size / 1e6:.1f} MB')
    return destino


if __name__ == '__main__':
    q = [a for a in sys.argv[1:] if not a.startswith('-')] or list(VERSIONES)
    for v in q:
        componer(v, '--borrador' in sys.argv)
