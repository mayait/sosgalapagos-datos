# Art Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Imprenta: tintas planas, rotulación, rutas y envejecido del papel.

Todo se pinta en un lienzo float (H × W × 3, 0–1). Cada tinta es una máscara 0–1
que se aplica encima, como una plancha de litografía.
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi

FUENTES = Path(__file__).resolve().parent / "trabajo" / "fuentes"


def hexa(c):
    c = c.lstrip("#")
    return np.array([int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)


def fuente(nombre, tam, peso=None):
    f = ImageFont.truetype(str(FUENTES / nombre), int(round(tam)))
    if peso is not None:
        try:
            f.set_variation_by_axes([peso])
        except Exception:
            pass
    return f


class Lienzo:
    def __init__(self, W, H, papel, semilla=7):
        self.W, self.H = W, H
        self.rng = np.random.default_rng(semilla)
        self.a = np.ones((H, W, 3), np.float32) * hexa(papel)

    # ---------- tintas ----------
    def pintar(self, masc, color, op=1.0, x0=0, y0=0):
        """Aplica una tinta. masc 0–1 (puede ser un recorte que empieza en x0, y0)."""
        h, w = masc.shape
        sub = self.a[y0:y0 + h, x0:x0 + w]
        m = (masc[..., None] * op).astype(np.float32)
        sub[:] = sub * (1 - m) + hexa(color) * m if isinstance(color, str) else sub * (1 - m) + color * m

    def capa(self):
        return Image.new("L", (self.W, self.H), 0)

    @staticmethod
    def m(img):
        return np.asarray(img, np.float32) / 255

    # ---------- envejecido ----------
    def envejecer(self, fuerza=1.0):
        H, W = self.H, self.W
        r = self.rng
        bajo = ndi.gaussian_filter(r.standard_normal((H // 8, W // 8)).astype(np.float32), 9)
        bajo = np.asarray(Image.fromarray(bajo / (np.abs(bajo).max() + 1e-6)).resize((W, H), Image.BICUBIC))
        medio = ndi.gaussian_filter(r.standard_normal((H // 2, W // 2)).astype(np.float32), 2.5)
        medio = np.asarray(Image.fromarray(medio / (np.abs(medio).max() + 1e-6)).resize((W, H), Image.BICUBIC))
        grano = ndi.gaussian_filter(r.standard_normal((H, W)).astype(np.float32), 0.7)
        grano /= grano.std() + 1e-6
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        borde = np.minimum.reduce([xx, yy, W - 1 - xx, H - 1 - yy]) / (0.06 * W)
        borde = np.clip(borde, 0, 1) ** 0.6
        oscuro = 1 - fuerza * (0.035 * bajo + 0.015 * medio + 0.012 * grano + 0.05 * (1 - borde))
        # amarilleo: el papel y las tintas claras tiran a ocre donde el moteado es más oscuro
        ocre = np.array([1.0, 0.985, 0.94], np.float32)
        amar = np.clip(0.5 + 0.5 * bajo, 0, 1)[..., None] * fuerza * 0.6
        self.a = self.a * oscuro[..., None] * (1 - amar * (1 - ocre))
        # manchitas de humedad muy leves
        for _ in range(int(14 * fuerza)):
            cx, cy = r.uniform(0, W), r.uniform(0, H)
            rad = r.uniform(4, 22)
            d = np.hypot(xx[::4, ::4] - cx, yy[::4, ::4] - cy) / rad
            mm = np.clip(1 - d, 0, 1) ** 2 * r.uniform(0.02, 0.05)
            mm = np.asarray(Image.fromarray(mm.astype(np.float32)).resize((W, H), Image.BILINEAR))
            self.a *= (1 - mm[..., None] * np.array([0.3, 0.6, 1.0], np.float32))
        self.a = np.clip(self.a, 0, 1)

    def guardar(self, ruta, ancho=None):
        im = Image.fromarray((np.clip(self.a, 0, 1) * 255 + 0.5).astype(np.uint8))
        if ancho:
            im = im.resize((ancho, round(self.H * ancho / self.W)), Image.LANCZOS)
        Path(ruta).parent.mkdir(parents=True, exist_ok=True)
        im.save(ruta, optimize=True)
        return im


# ───────────────────────── rotulación ─────────────────────────
def linea(texto, f, interletra=0.0, escala_x=1.0):
    """Renderiza una línea de texto con interletrado (en em) y estiramiento horizontal. Devuelve L."""
    tam = f.size
    asc, desc = f.getmetrics()
    x = 0.0
    pos = []
    for i, ch in enumerate(texto):
        pos.append(x)
        x += f.getlength(ch)
        if i < len(texto) - 1:
            x += interletra * tam
            # kerning del par (lo que la fuente añade o quita)
            x += f.getlength(texto[i:i + 2]) - f.getlength(texto[i]) - f.getlength(texto[i + 1])
    ancho = int(np.ceil(x)) + tam
    im = Image.new("L", (ancho, asc + desc + tam // 2), 0)
    d = ImageDraw.Draw(im)
    for ch, px in zip(texto, pos):
        d.text((px + tam // 2, tam // 4), ch, font=f, fill=255)
    caja = im.getbbox()
    if caja is None:
        return im, 0, asc
    # recorte horizontal a la tinta; vertical fijo para que la línea de base sea estable
    im = im.crop((caja[0], 0, caja[2], im.height))
    if escala_x != 1.0:
        im = im.resize((max(1, round(im.width * escala_x)), im.height), Image.LANCZOS)
    return im, im.width, asc + tam // 4      # imagen, ancho, y de la línea de base


def rotulo(capa, texto, f, x, base, alinear="i", interletra=0.0, escala_x=1.0, ancho=None):
    """Pone una línea en la capa (Image L). x según alinear: i (izquierda), c (centro), d (derecha).
    base: y de la línea de base. Si se da ancho, estira o encoge en x hasta llenarlo."""
    im, w, yb = linea(texto, f, interletra, escala_x)
    if ancho:
        im = im.resize((max(1, round(ancho)), im.height), Image.LANCZOS)
        w = im.width
    x0 = x if alinear == "i" else (x - w / 2 if alinear == "c" else x - w)
    capa.paste(255, (round(x0), round(base - yb)), im)
    return round(x0), round(x0 + w)


def ajustar(texto, nombre, ancho, interletra=0.0, peso=None, tam0=200):
    """Tamaño de fuente para que la línea mida `ancho` px."""
    f = fuente(nombre, tam0, peso)
    _, w, _ = linea(texto, f, interletra)
    return tam0 * ancho / max(w, 1)


# ───────────────────────── trazos ─────────────────────────
def spline(puntos, n=40):
    """Catmull-Rom por los puntos (x, y)."""
    p = np.asarray(puntos, np.float64)
    if len(p) < 3:
        t = np.linspace(0, 1, n)[:, None]
        return p[0] * (1 - t) + p[-1] * t
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    sal = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        t = np.linspace(0, 1, n, endpoint=False)[:, None]
        sal.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t ** 2
                          + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    sal.append(p[-2][None])
    return np.vstack(sal)


def trazo(W, H, puntos, grosor, trazos=None, ss=3, curva=True):
    """Máscara (H × W) de una línea suave por los puntos. trazos=(largo, hueco) en px → discontinua."""
    q = spline(puntos) if curva else np.asarray(puntos, np.float64)
    im = Image.new("L", (W * ss, H * ss), 0)
    d = ImageDraw.Draw(im)
    q = q * ss
    if trazos is None:
        segs = [q]
    else:
        L, G = trazos[0] * ss, trazos[1] * ss
        dl = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
        tot = dl[-1]
        segs = []
        s = 0.0
        while s < tot:
            e = min(s + L, tot)
            ts = np.linspace(s, e, max(2, int((e - s) / 2)))
            segs.append(np.c_[np.interp(ts, dl, q[:, 0]), np.interp(ts, dl, q[:, 1])])
            s = e + G
    g = max(1, round(grosor * ss))
    for sg in segs:
        d.line([tuple(v) for v in sg], fill=255, width=g, joint="curve")
        for v in (sg[0], sg[-1]):
            d.ellipse([v[0] - g / 2, v[1] - g / 2, v[0] + g / 2, v[1] + g / 2], fill=255)
    return np.asarray(im.resize((W, H), Image.LANCZOS), np.float32) / 255


def punto(capa, x, y, r, relleno=True, grosor=2):
    d = ImageDraw.Draw(capa)
    if relleno:
        d.ellipse([x - r, y - r, x + r, y + r], fill=255)
    else:
        d.ellipse([x - r, y - r, x + r, y + r], outline=255, width=grosor)


def contorno(masc, grosor=1.2):
    """Línea de costa a partir de una máscara 0–1 (borde con antialias)."""
    m = masc
    dentro = ndi.distance_transform_edt(m > 0.5)
    fuera = ndi.distance_transform_edt(m <= 0.5)
    d = np.where(m > 0.5, dentro - 0.5, -(fuera - 0.5))
    return np.clip(1 - np.abs(d) / grosor, 0, 1).astype(np.float32)
