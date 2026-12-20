# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Escena común: aguada y aguatinta del cielo, el mar, la roca y el corte; nombres inclinados; plantas del perfil."""
import csv
import math

import numpy as np
import skia
from numba import njit, prange
from scipy import ndimage as nd
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
from shapely.strtree import STRtree

import plantas as P
from base import *

TINTA_MAR = (58, 84, 92)


class Hoja:
    """Página en milímetros con una capa de color (float 0–1, ppp) debajo de todo lo vectorial."""

    def __init__(self, w, h, ppp, semilla=11):
        self.w, self.h, self.ppp, self.k = w, h, ppp, ppp / 25.4
        self.W, self.H = round(w * self.k), round(h * self.k)
        self.img = np.empty((self.H, self.W, 3), np.float32)
        fibra = ruido(self.H, self.W, .9 * self.k, semilla, 2) * .0045 + ruido(self.H, self.W, 60 * self.k, semilla + 1, 3) * .006
        for i in range(3):
            self.img[..., i] = PAPEL[i] / 255 + fibra * (1 + .5 * i)
        del fibra
        self.sem = semilla

    def ventana(self, x0, y0, x1, y1):
        a, b, c, d = (round(v * self.k) for v in (y0, y1, x0, x1))
        return slice(max(a, 0), min(b, self.H)), slice(max(c, 0), min(d, self.W))

    def ejes(self, v):
        return ((np.arange(v[0].start, v[0].stop) + .5) / self.k).astype(np.float32), ((np.arange(v[1].start, v[1].stop) + .5) / self.k).astype(np.float32)

    def aguada(self, v, color, fuerza):
        """Veladura: color 0–255 (tupla o matriz), fuerza 0–1 (matriz)."""
        z = self.img[v]
        c = np.asarray(color, np.float32) / 255
        z += (c - z) * fuerza[..., None]

    def tinta(self, v, tono, color=TINTA, paso=.36, ancho=.35, alfa=1., semilla=5):
        m = tinta_punteada(tono, paso * self.k, v[0].start, v[1].start, ancho, semilla) * alfa
        z = self.img[v]
        z += (np.asarray(color, np.float32) / 255 - z) * m[..., None]

    def ocho_bits(self):
        out = np.empty((self.H, self.W, 3), np.uint8)
        r = np.random.default_rng(1)
        for i in range(0, self.H, 512):
            b = self.img[i:i + 512]
            out[i:i + 512] = np.clip(b * 255 + r.random(b.shape, np.float32), 0, 255)
        return out


def suave(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ───────────────────────── nubes ─────────────────────────
def nube(H, v, borlas, r, color_luz=(250, 240, 220), color_sombra=(168, 178, 172), fuerza=.95, tinta=.34, trama_color=(92, 104, 102), paso=.36, dens=1.):
    """Cúmulos de aguatinta: cada borla es un bulto con luz arriba a la izquierda. borlas: (x, y, radio)."""
    ys, xs = H.ejes(v)
    h, w = len(ys), len(xs)
    dx = ruido(h, w, 5 * H.k, 71, 3) * .55
    dy = ruido(h, w, 5 * H.k, 72, 3) * .55
    luz = np.zeros((h, w), np.float32)
    cub = np.zeros((h, w), np.float32)
    for x, y, R in borlas:
        a = max(0, np.searchsorted(ys, y - R * 1.35)); b = np.searchsorted(ys, y + R * 1.7)
        c = max(0, np.searchsorted(xs, x - R * 1.35)); d = np.searchsorted(xs, x + R * 1.35)
        if b - a < 3 or d - c < 3:
            continue
        s = (slice(a, b), slice(c, d))
        Y, X = np.meshgrid(ys[a:b], xs[c:d], indexing="ij")
        u = (X + dx[s] * R * .16 - x) / R
        t = (Y + dy[s] * R * .16 - y) / R
        q = np.sqrt(u * u + np.where(t > 0, t * .72, t) ** 2)
        m = 1 - suave(.93, 1.0, q)
        m *= 1 - suave(.35, 1.45, t)
        l = np.clip(.62 - .34 * u - .62 * t - .22 * q ** 4, 0, 1)
        luz[s] = luz[s] * (1 - m) + l * m
        cub[s] = 1 - (1 - cub[s]) * (1 - m)
    L = luz[..., None]
    col = np.asarray(color_sombra, np.float32) * (1 - L) + np.asarray(color_luz, np.float32) * L
    H.aguada(v, col, cub * fuerza)
    H.tinta(v, cub * tinta * (1.05 - luz) ** 1.15 * dens, trama_color, paso=paso, alfa=.8)
    return cub


# ───────────────────────── relieve pintado ─────────────────────────
@njit(parallel=True, cache=True)
def _visible(elev, kprof, kalt, dpaso, y0, nfil, ppx):
    """elev[columna, prof]: cerca = prof grande. Devuelve índice de profundidad visible por píxel (o −1)."""
    nc, nd_ = elev.shape
    out = np.full((nfil, nc), -1., np.float32)
    for c in prange(nc):
        techo = min(nfil, int(np.ceil((y0 + kprof * (nd_ - 1) * dpaso - kalt * elev[c, nd_ - 1]) * ppx)))
        for d in range(nd_ - 1, 0, -1):
            ya = (y0 + kprof * d * dpaso - kalt * elev[c, d]) * ppx
            yb = (y0 + kprof * (d - 1) * dpaso - kalt * elev[c, d - 1]) * ppx
            ia = int(np.ceil(yb))
            if ia < techo:
                for i in range(max(ia, 0), min(techo, nfil)):
                    t = (ya - i) / (ya - yb) if ya != yb else 0.
                    t = min(max(t, 0.), 1.)
                    out[i, c] = d - t
                techo = max(ia, 0)
    return out


def zona_de(e, zonas):
    for n, a, b in zonas:
        if a <= e < b:
            return n
    return zonas[-1][0]


COLOR_ZONA = {"litoral": (150, 160, 126), "arida": (214, 190, 146), "transicion": (190, 182, 130), "scalesia": (140, 154, 108),
              "parda": (172, 154, 112), "miconia": (164, 150, 106), "pampa": (180, 184, 134)}


def color_por_altura(e, zonas, difuso=22.):
    """Color por zona con límites difusos (e: matriz de alturas ya con ruido)."""
    out = np.zeros(e.shape + (3,), np.float32)
    peso = np.zeros(e.shape, np.float32)
    for n, a, b in zonas:
        lo = 1. if a == 0 else suave(a - difuso, a + difuso, e)
        hi = 1. if b >= 890 else 1 - suave(b - difuso, b + difuso, e)
        m = lo * hi
        out += m[..., None] * np.asarray(COLOR_ZONA[n], np.float32)
        peso += m
    return out / np.maximum(peso, 1e-3)[..., None]


# ───────────────────────── nombres ─────────────────────────
def especies():
    with open(AQUI / "especies.tsv", encoding="utf8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def caja(x, y, w, alto, ang, margen=0.):
    """Rectángulo girado de un texto centrado en (x, y); y es el centro vertical."""
    a = math.radians(ang)
    ca, sa = math.cos(a), math.sin(a)
    u, v = w / 2 + margen, alto / 2 + margen * .55
    return Polygon([(x + p * ca - q * sa, y + p * sa + q * ca) for p, q in ((-u, -v), (u, -v), (u, v), (-u, v))])


class Rotulos:
    """Coloca nombres sin que se toquen, cada uno dentro de la banda de altura de su zona."""

    def __init__(self, semilla):
        self.r = np.random.default_rng(semilla)
        self.puestos, self.cajas = [], []

    def estorba(self, g):
        self.cajas.append(g)

    def coloca(self, n, region, angulo, f, pt, aire=1.1, intentos=2600, probar=10, dispersos=True):
        """angulo: función (x, y, r) → grados. region: polígono donde debe caber el nombre."""
        r = self.r
        w = ancho(n, f, pt)
        alto = pt * PT * .92
        x0, y0, x1, y1 = region.bounds
        arb = STRtree(self.cajas) if self.cajas else None
        buenos = []
        for _ in range(intentos):
            x, y = r.uniform(x0, x1), r.uniform(y0, y1)
            if not region.contains(Point(x, y)):
                continue
            a = angulo(x, y, r)
            g = caja(x, y, w, alto, a)
            if not region.contains(g):
                continue
            gm = caja(x, y, w, alto, a, aire)
            if arb is not None and any(self.cajas[i].intersects(gm) for i in arb.query(gm)):
                continue
            d = min((self.cajas[i].distance(g) for i in arb.query_nearest(g)), default=50) if arb is not None else 50
            buenos.append((d if dispersos else r.random(), x, y, a, g))
            if len(buenos) >= probar:
                break
        if not buenos:
            return False
        # el más holgado llena huecos; un poco de azar evita la rejilla
        buenos.sort(key=lambda q: -q[0] * r.uniform(.6, 1))
        _, x, y, a, g = buenos[0]
        self.cajas.append(g)
        self.puestos.append((n, x, y, a, f, pt, w))
        return True

    def dibuja(self, c, color=TINTA):
        for n, x, y, a, f, pt, w in self.puestos:
            ra = math.radians(a)
            d = pt * PT * .27
            texto(c, n, x - math.sin(ra) * d, y + math.cos(ra) * d, f, pt, "c", color, ang=a)


def trazo_vivo(pts, r, amp=.07, paso=.5):
    """Línea de pluma: remuestrea y la hace temblar un poco."""
    pts = np.asarray(pts, float)
    s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(pts, axis=0).T))])
    n = max(3, int(s[-1] / paso))
    q = np.linspace(0, s[-1], n)
    j = nd.gaussian_filter1d(r.standard_normal((n, 2)), 2.2, axis=0) * amp * 2
    return np.c_[np.interp(q, s, pts[:, 0]), np.interp(q, s, pts[:, 1])] + j


def salida(H, dibuja, nombre, ppp=None, titulo=""):
    """Guarda PDF (letra y línea vectoriales sobre la aguada), TIFF sin pérdida y JPEG 4:4:4."""
    import io
    import tifffile
    from PIL import Image, ImageCms
    Image.MAX_IMAGE_PIXELS = None
    icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    m = SALIDA / "master"
    m.mkdir(parents=True, exist_ok=True)
    fondo = H.ocho_bits()
    H.img = None
    ppp = H.ppp
    # PDF
    b = io.BytesIO()
    Image.fromarray(fondo).save(b, "JPEG", quality=97, subsampling=0, icc_profile=icc)
    im = skia.Image.MakeFromEncoded(skia.Data.MakeWithCopy(b.getvalue()))
    k = 72 / 25.4
    st = skia.FILEWStream(str(m / f"{nombre}.pdf"))
    meta = skia.PDF.Metadata()
    meta.fTitle, meta.fAuthor, meta.fRasterDPI = titulo, "Art Galápagos · Julián Maya", ppp
    with skia.PDF.MakeDocument(st, meta) as doc:
        with doc.page(H.w * k, H.h * k) as c:
            c.scale(k, k)
            c.drawImageRect(im, skia.Rect.MakeWH(H.w, H.h), skia.SamplingOptions(skia.CubicResampler.Mitchell()))
            dibuja(c)
    st.flush()
    del im, b
    # imagen, con el mismo dibujo
    rgba = np.dstack([fondo, np.full(fondo.shape[:2], 255, np.uint8)])
    del fondo
    s = skia.Surface.MakeRasterDirect(skia.ImageInfo.Make(H.W, H.H, skia.kRGBA_8888_ColorType, skia.kOpaque_AlphaType), rgba)
    c = s.getCanvas()
    c.scale(H.W / H.w, H.H / H.h)
    dibuja(c)
    s.flushAndSubmit()
    rgb = np.ascontiguousarray(rgba[..., :3])
    del rgba, s
    tifffile.imwrite(m / f"{nombre}_{ppp}ppp.tif", rgb, photometric="rgb", compression="zlib", predictor=True,
                     resolution=(ppp, ppp), resolutionunit="INCH", iccprofile=icc, rowsperstrip=128, metadata=None)
    Image.fromarray(rgb).save(m / f"{nombre}_{ppp}ppp.jpg", quality=96, subsampling=0, icc_profile=icc, dpi=(ppp, ppp))
    return rgb


def entrega(H, dibuja, nombre, titulo, final, corto, recortes):
    """Máster completo (--final) o vista de trabajo; en los dos casos, vista de 2000 px y recortes al 100 %."""
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
    if final:
        a = salida(H, dibuja, nombre, titulo=titulo)
        vista, rec = SALIDA / f"{nombre.split('_')[0]}.png", SALIDA / "recortes"
        rec.mkdir(exist_ok=True)
        rutas = [rec / f"{corto}-{t}.png" for t in ("1-letra-pequena", "2-color-y-textura", "3-linea-fina")]
    else:
        f = H.ocho_bits()
        a = np.dstack([f, np.full(f.shape[:2], 255, np.uint8)])
        s = skia.Surface.MakeRasterDirect(skia.ImageInfo.Make(H.W, H.H, skia.kRGBA_8888_ColorType, skia.kOpaque_AlphaType), a)
        c = s.getCanvas()
        c.scale(H.k, H.k)
        dibuja(c)
        s.flushAndSubmit()
        a = a[..., :3]
        vista, rutas = TRABAJO / f"{corto}.png", [TRABAJO / f"{corto}-c{i}.png" for i in range(3)]
    g = Image.fromarray(a)
    for (x, y), q in zip(recortes, rutas):
        x, y = min(int(x * H.k), H.W - 1500), min(int(y * H.k), H.H - 1000)
        g.crop((x, y, x + 1500, y + 1000)).save(q)
    lado = 2000 / max(H.W, H.H) if final else 2400 / max(H.W, H.H)
    g.resize((round(H.W * lado), round(H.H * lado)), Image.LANCZOS).save(vista)


# ───────────────────────── corte, común a las versiones 2 y 3 ─────────────────────────
NOMBRE_ZONA = {"arida": "Región seca", "transicion": "Región de transición", "scalesia": "Región de la Scalesia",
               "parda": "Región parda, de las hepáticas", "miconia": "Región de la Miconia", "pampa": "Pampa de helechos y ciperáceas"}
CLAVE = {"Scalesia pedunculata", "Miconia robinsoniana", "Opuntia echios", "Cyathea weatherbyana", "Pernettya howellii", "Zanthoxylum fagara",
         "Bursera graveolens", "Chelonoidis porteri", "Psidium galapageium", "Jasminocereus thouarsii", "Scalesia crockeri", "Conolophus subcristatus",
         "Pterodroma phaeopygia", "Pisonia floribunda"}
ALTO_PLANTA = {"litoral": 6.2, "arida": 7., "transicion": 7.8, "scalesia": 9.6, "parda": 8.6, "miconia": 8.0, "pampa": 7.}
PASO_PLANTA = {"litoral": 4.6, "arida": 6., "transicion": 4.6, "scalesia": 4.1, "parda": 4.4, "miconia": 3.8, "pampa": 3.3}


def plantas_perfil(c, r, xa, xb, altura, ypx, zonas, esc=1., orilla_i=None, orilla_d=None):
    for dy, f in ((.0, .95), (.55, 1.12)):
        x = xa
        while x < xb:
            e = altura(x)
            z = zona_de(max(1, e + r.normal(0, 14) * min(1, e / 60)), zonas)
            if ((orilla_i and x < orilla_i) or (orilla_d and x > orilla_d)) and r.random() < .8:
                z = "litoral"
            g, rel = P.elige(r, z)
            if e > .4:
                g(c, r, x, float(ypx(x)) + dy, ALTO_PLANTA[z] * esc * rel * f * r.uniform(.8, 1.15))
            x += r.uniform(.5, 1.) * PASO_PLANTA[z] * esc


def hiladas(T, L, filas, tam, semilla=12, aire=2.5):
    """Reparte nombres en renglones [(y, xa, xb)…], con el mismo hueco y un leve temblor."""
    r = np.random.default_rng(semilla)
    fu = lambda q: "r" if q["clase"] == "a" else "i"
    grupos, largo = [[] for _ in filas], [0.] * len(filas)
    for q in sorted(L, key=lambda q: -len(q["nombre"])):
        i = int(np.argmin([largo[j] / (f[2] - f[1]) for j, f in enumerate(filas)]))
        grupos[i].append(q)
        largo[i] += ancho(q["nombre"], fu(q), tam(q)) + aire
    for (y, xa, xb), g in zip(filas, grupos):
        g = [g[j] for j in r.permutation(len(g))]
        w = [ancho(q["nombre"], fu(q), tam(q)) for q in g]
        hueco = (xb - xa - sum(w)) / max(1, len(g) - .4)
        print("  hilada: hueco", round(hueco, 1))
        x = xa + hueco * .3
        for q, a in zip(g, w):
            T.puestos.append((q["nombre"], x + a / 2, y + r.normal(0, .22), r.normal(0, .8), fu(q), tam(q), a))
            x += a + hueco


def puntos_limite(c, r, y, xa, xb, dentro, color=TINTA):
    p = skia.Paint(Color=sk(color, 130), AntiAlias=True)
    n = int(abs(xb - xa) * 2.6)
    for a, b in zip(r.uniform(xa, xb, n), y + r.normal(0, .55, n)):
        if dentro(a, b):
            c.drawCircle(float(a), float(b), float(r.uniform(.06, .12)), p)
