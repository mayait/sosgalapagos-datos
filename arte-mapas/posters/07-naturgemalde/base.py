# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Piezas comunes del póster 07: relieve, perfil, tramas de aguatinta, letra y salida.

Todo se dibuja en milímetros. El mismo código pinta el PDF (vectorial) y el TIFF (a 300 ppp).
"""
import math
import os
from pathlib import Path

import numpy as np
import rasterio
import skia
import uharfbuzz as hb
from scipy import ndimage as nd

AQUI = Path(__file__).resolve().parent
TRABAJO = Path(os.environ.get("NG07_TRABAJO", "/private/tmp/ng07"))
DEM = Path(os.environ.get("NG07_DEM", "/Users/julian/dev/sosgalapagos-datos/geodatos/descargas/dem"))
SALIDA = Path(os.environ.get("NG07_SALIDA", "/Users/julian/.orca/bots/sosgalapagos/entregas/posters/07-naturgemalde"))
EMBLEMA = Path("/Users/julian/.orca/bots/sosgalapagos/entregas/carta-galapagos/emblema-art-galapagos.svg")

PAPEL = (0xF4, 0xED, 0xDC)
VERDE = (0x7E, 0x8F, 0x62)
VERDE_CLARO = (0xA9, 0xB1, 0x83)
OCRE = (0xCD, 0xAE, 0x78)
CIELO = (0xBF, 0xD0, 0xD2)
MAR = (0x8F, 0xAE, 0xB0)
TINTA = (0x3A, 0x2E, 0x22)

KM_GRADO = 110.574
LAT_CUMBRE, LON_CUMBRE = -0.6425, -90.3258
# el corte: costa norte – Cerro Crocker sobre el meridiano de la cumbre; de allí, recto a Puerto Ayora
LAT_PA, LON_PA = -0.7475, -90.3120

# límites de las zonas, Itow (1971, 1992, tabla 1)
ZONAS_SUR = [("arida", 0, 40), ("transicion", 40, 180), ("scalesia", 180, 280), ("parda", 280, 420),
             ("miconia", 420, 580), ("pampa", 580, 900)]
ZONAS_NORTE = [("arida", 0, 430), ("transicion", 430, 560), ("scalesia", 560, 670), ("pampa", 670, 900)]


def mezcla(a, b, t):
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def sk(c, a=255):
    return skia.Color(int(c[0]), int(c[1]), int(c[2]), int(a))


# ───────────────────────── relieve ─────────────────────────
def dem():
    with rasterio.open(DEM / "Copernicus_DSM_COG_10_S01_00_W091_00_DEM.tif") as s:
        return s.read(1).astype(np.float32)


def muestra(a, lat, lon, orden=1):
    return nd.map_coordinates(a, [-np.asarray(lat) * 3600, (np.asarray(lon) + 91) * 3600], order=orden, mode="nearest")


def perfil(a, sigma=1.6, n=4000):
    """Alturas a lo largo del corte. Devuelve (km desde la cumbre, + al sur; altura en m)."""
    s = nd.gaussian_filter(a, sigma)
    kn = np.linspace(-17.5, 0, n)
    en = muestra(s, LAT_CUMBRE - kn / KM_GRADO, np.full(n, LON_CUMBRE))
    dla, dlo = LAT_PA - LAT_CUMBRE, LON_PA - LON_CUMBRE
    largo = math.hypot(dla, dlo) * KM_GRADO
    ks = np.linspace(0, 14.5, n)
    es = muestra(s, LAT_CUMBRE + dla * ks / largo, LON_CUMBRE + dlo * ks / largo)
    k = np.concatenate([kn, ks[1:]])
    e = np.concatenate([en, es[1:]])
    # el suavizado baja la cumbre unos metros: se devuelve a su cota real en un entorno corto
    pico = float(a[2300:2326, 2410:2440].max())
    i = len(kn) - 1
    e = e + (pico - e[i]) * np.exp(-(k / .35) ** 2)
    e[e < 0.6] = 0
    # fuera de la primera y última tierra firme, mar
    tierra = np.where(e > 0)[0]
    e[:tierra[0]] = 0
    e[tierra[-1] + 1:] = 0
    return k, e, pico


# ───────────────────────── ruido y aguatinta ─────────────────────────
def ruido(h, w, escala, semilla=0, octavas=3):
    r = np.random.default_rng(semilla)
    out = np.zeros((h, w), np.float32)
    amp = 1.0
    for o in range(octavas):
        e = max(escala / 2 ** o, 2)
        g = r.standard_normal((int(h / e) + 4, int(w / e) + 4)).astype(np.float32)
        y = np.linspace(1, g.shape[0] - 3, h, dtype=np.float32)
        x = np.linspace(1, g.shape[1] - 3, w, dtype=np.float32)
        fila = nd.map_coordinates(g, np.meshgrid(y, np.arange(g.shape[1]), indexing="ij"), order=3).astype(np.float32)
        out += amp * _interp_x(fila, x)
        amp *= .5
    return out / out.std()


def _interp_x(f, x):
    i = np.floor(x).astype(int)
    t = (x - i).astype(np.float32)
    t = t * t * (3 - 2 * t)
    return f[:, i] * (1 - t) + f[:, i + 1] * t


_TRAMA = {}


def trama(paso_px, ancho=.35, semilla=5, n=4096):
    """Umbral 0–1 cuyo corte da el grano vermiculado del aguatinta de 1807 (ruido de banda estrecha)."""
    cl = (round(paso_px, 2), ancho, semilla)
    if cl not in _TRAMA:
        r = np.random.default_rng(semilla)
        f = np.fft.rfft2(r.standard_normal((n, n)).astype(np.float32))
        k = np.hypot(np.fft.fftfreq(n)[:, None], np.fft.rfftfreq(n)[None])
        f *= np.exp(-((k * paso_px - 1) / ancho) ** 2)
        g = np.fft.irfft2(f, (n, n)).astype(np.float32)
        g /= g.std()
        from scipy.special import ndtr
        _TRAMA[cl] = ndtr(g).astype(np.float32)
    return _TRAMA[cl]


def tinta_punteada(tono, paso_px, y0=0, x0=0, ancho=.35, semilla=5, dureza=7.):
    """tono 0–1 → cobertura de tinta 0–1 con borde suavizado."""
    t = trama(paso_px, ancho, semilla)
    n = t.shape[0]
    h, w = tono.shape
    iy = (np.arange(h) + y0) % n
    ix = (np.arange(w) + x0) % n
    u = t[iy][:, ix]
    return np.clip((tono - u) * dureza + .5, 0, 1) * (tono > .004)


# ───────────────────────── letra ─────────────────────────
FUENTES = {}


def _estatica(origen, peso, destino):
    if not destino.exists():
        from fontTools.ttLib import TTFont
        from fontTools.varLib.instancer import instantiateVariableFont
        f = instantiateVariableFont(TTFont(origen), {"wght": peso})
        f.save(destino)
    return destino


def carga_fuentes():
    d = TRABAJO / "fonts"
    rut = {
        "r": _estatica(d / "ebgaramond_EBGaramond_wght.ttf", 400, d / "ebg-r.ttf"),
        "m": _estatica(d / "ebgaramond_EBGaramond_wght.ttf", 560, d / "ebg-m.ttf"),
        "i": _estatica(d / "ebgaramond_EBGaramond-Italic_wght.ttf", 430, d / "ebg-i.ttf"),
        "im": _estatica(d / "ebgaramond_EBGaramond-Italic_wght.ttf", 560, d / "ebg-im.ttf"),
        "t": d / "librecaslondisplay_LibreCaslonDisplay-Regular.ttf",
    }
    for k, p in rut.items():
        blob = hb.Blob.from_file_path(str(p))
        face = hb.Face(blob)
        FUENTES[k] = (skia.Typeface.MakeFromFile(str(p)), hb.Font(face), face.upem)


PT = 25.4 / 72


def forma(txt, f, pt, esp=0., rasgos=None):
    """Compone una línea con kerning. Devuelve (glifos, posiciones x en mm, ancho en mm)."""
    _, hf, upem = FUENTES[f]
    b = hb.Buffer()
    b.add_str(txt)
    b.guess_segment_properties()
    r = {"kern": True, "liga": esp == 0}
    r.update(rasgos or {})
    hb.shape(hf, b, r)
    k = pt * PT / upem
    x, gs, xs = 0., [], []
    for inf, pos in zip(b.glyph_infos, b.glyph_positions):
        gs.append(inf.codepoint)
        xs.append((x + pos.x_offset * k, -pos.y_offset * k))
        x += pos.x_advance * k + esp
    return gs, xs, x - esp


def ancho(txt, f, pt, esp=0., rasgos=None):
    return forma(txt, f, pt, esp, rasgos)[2]


def texto(c, txt, x, y, f="r", pt=8, ancla="i", color=TINTA, alfa=255, ang=0., esp=0., rasgos=None):
    gs, xs, w = forma(txt, f, pt, esp, rasgos)
    dx = {"i": 0, "c": -w / 2, "d": -w}[ancla]
    font = skia.Font(FUENTES[f][0], pt * PT)
    font.setSubpixel(True)
    font.setHinting(skia.FontHinting.kNone)
    font.setLinearMetrics(True)
    b = skia.TextBlobBuilder()
    b.allocRunPos(font, gs, [skia.Point(p[0], p[1]) for p in xs])
    p = skia.Paint(Color=sk(color, alfa), AntiAlias=True)
    c.save()
    c.translate(x, y)
    if ang:
        c.rotate(ang)
    c.drawTextBlob(b.make(), dx, 0, p)
    c.restore()
    return w


def texto_curvo(c, txt, pts, f, pt, color=TINTA, alfa=255, esp=0., ancla="c", rasgos=None):
    """Letra a letra sobre una polilínea (mm)."""
    gs, xs, w = forma(txt, f, pt, esp, rasgos)
    pts = np.asarray(pts, float)
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(pts, axis=0).T))])
    s0 = {"c": (s[-1] - w) / 2, "i": 0, "d": s[-1] - w}[ancla]
    font = skia.Font(FUENTES[f][0], pt * PT)
    font.setSubpixel(True)
    font.setHinting(skia.FontHinting.kNone)
    p = skia.Paint(Color=sk(color, alfa), AntiAlias=True)
    b = skia.TextBlobBuilder()
    xf = []
    for k, (g, q) in enumerate(zip(gs, xs)):
        av = (xs[k + 1][0] if k + 1 < len(xs) else w) - q[0]
        m = s0 + q[0] + av / 2
        x = np.interp(m, s, pts[:, 0]); y = np.interp(m, s, pts[:, 1])
        x1 = np.interp(m + .8, s, pts[:, 0]) - np.interp(m - .8, s, pts[:, 0])
        y1 = np.interp(m + .8, s, pts[:, 1]) - np.interp(m - .8, s, pts[:, 1])
        a = math.atan2(y1, x1)
        ca, sa = math.cos(a), math.sin(a)
        xf.append(skia.RSXform(ca, sa, x - ca * av / 2, y - sa * av / 2))
    b.allocRunRSXform(font, gs, xf)
    c.drawTextBlob(b.make(), 0, 0, p)
    return w


def parrafo(c, txt, x, y, w, f="r", pt=7, inter=1.18, color=TINTA, ancla="i", dibuja=True, sangria=0.):
    """Texto en caja con saltos de línea; «|» fuerza salto. Devuelve la y final."""
    for trozo in txt.split("|"):
        linea, primera = "", True
        for pal in trozo.split(" "):
            t = (linea + " " + pal).strip()
            if ancho(t, f, pt) > w - (0 if primera else sangria) and linea:
                if dibuja:
                    _pl(c, linea, x + (0 if primera else sangria), y, w, f, pt, color, ancla)
                y += pt * PT * inter
                linea, primera = pal, False
            else:
                linea = t
        if linea:
            if dibuja:
                _pl(c, linea, x + (0 if primera else sangria), y, w, f, pt, color, ancla)
            y += pt * PT * inter
    return y


def _pl(c, t, x, y, w, f, pt, color, ancla):
    texto(c, t, x + {"i": 0, "c": w / 2, "d": w}[ancla], y, f, pt, ancla, color)


# ───────────────────────── trazo de pluma ─────────────────────────
def linea(c, pts, g=.2, color=TINTA, alfa=255, cerrada=False):
    p = skia.Path()
    p.moveTo(float(pts[0][0]), float(pts[0][1]))
    for q in pts[1:]:
        p.lineTo(float(q[0]), float(q[1]))
    if cerrada:
        p.close()
    c.drawPath(p, skia.Paint(Color=sk(color, alfa), AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=g,
                             StrokeCap=skia.Paint.kRound_Cap, StrokeJoin=skia.Paint.kRound_Join))


def relleno(c, pts, color, alfa=255):
    p = skia.Path()
    p.moveTo(float(pts[0][0]), float(pts[0][1]))
    for q in pts[1:]:
        p.lineTo(float(q[0]), float(q[1]))
    p.close()
    c.drawPath(p, skia.Paint(Color=sk(color, alfa), AntiAlias=True))


def emblema(c, x, y, lado, color=TINTA):
    import re
    s = EMBLEMA.read_text()
    vb = [float(v) for v in re.search(r'viewBox="([^"]+)"', s).group(1).split()]
    c.save()
    c.translate(x, y)
    c.scale(lado / vb[2], lado / vb[3])
    for m in re.finditer(r"<path([^>]*)/?>", s):
        d = re.search(r'\bd="([^"]+)"', m.group(1))
        if not d or 'fill="none"' in m.group(1):
            continue
        p = skia.Path()
        for op, num in re.findall(r"([MLZ])([^MLZ]*)", d.group(1)):
            q = [float(v) for v in re.findall(r"-?[\d.]+", num)]
            if op == "Z":
                p.close()
            for i in range(0, len(q) - 1, 2):
                (p.moveTo if op == "M" and i == 0 else p.lineTo)(q[i], q[i + 1])
        if "evenodd" in m.group(1):
            p.setFillType(skia.PathFillType.kEvenOdd)
        c.drawPath(p, skia.Paint(Color=sk(color), AntiAlias=True))
    c.restore()
