# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Compone las láminas «Calderas de Galápagos».

  python componer.py v1 840 [--ppp 300]     hueso y sepia: sombreado + curvas
  python componer.py v2 840                 solo curvas, grabado de líneas (vectorial)
  python componer.py v3 700                 dieciséis volcanes, rejilla de 4 × 4

Escribe en <salida>/master el TIFF (16 bits en v1 y v3), el JPEG 95 4:4:4 y el PDF.
Todo lo que es línea o letra se dibuja primero en un PDF vectorial con la página en
milímetros; el sombreado se calcula a la resolución final, sin ampliar ninguna imagen.
"""
import os
import argparse
import hashlib
import math
import re
import xml.etree.ElementTree as ET
from functools import lru_cache
from pathlib import Path

import contourpy
import numpy as np
import pypdfium2 as pdfium
import tifffile
import uharfbuzz as hb
from PIL import Image
from reportlab.pdfgen import canvas
from scipy.ndimage import gaussian_filter, map_coordinates

import relieve
from medir import AQUI
from relieve import LADO, medidas

Image.MAX_IMAGE_PIXELS = None
ICC = Path("/System/Library/ColorSync/Profiles/sRGB Profile.icc").read_bytes()
EMBLEMA = Path(os.environ.get("ENTREGAS", "entregas") + "/carta-galapagos/emblema-art-galapagos.svg")
MM = 72 / 25.4

PAPEL = (0xF2, 0xED, 0xE3)
CREMA = (0xF4, 0xEC, 0xDA)
TINTA = (0x3B, 0x34, 0x2C)
NEGRO = (0x1C, 0x19, 0x16)
OCRE = (0xB9, 0x8A, 0x4E)
LAGO = (0x8C, 0x98, 0x8B)

DOCE = ["Sierra Negra", "Alcedo", "Marchena", "Fernandina", "Wolf", "Darwin",
        "Ecuador", "Cerro Azul", "Santiago", "Genovesa", "Pinta", "San Cristóbal"]
DIECISEIS = ["Sierra Negra", "Alcedo", "Marchena", "Fernandina", "Wolf", "Darwin", "Ecuador", "Cerro Azul",
             "Pinzón", "Santiago", "Genovesa", "Pinta", "Floreana", "San Cristóbal", "Rábida", "Cerro Crocker"]

# Medidas en milímetros. La rejilla de 3 × 4 deja, a propósito, aire ancho a los lados.
HOJAS = {
    ("v1", 840): dict(col=3, cuadro=142, calle=25, arriba=93, titulo=68, tam=27, nombre=12.5, cifra=7.0, pie=6.5, escala=759),
    ("v1", 594): dict(col=3, cuadro=99, calle=19, arriba=70, titulo=51, tam=20, nombre=10, cifra=6.0, pie=5.6, escala=541),
    ("v3", 700): dict(col=4, cuadro=118, calle=22, arriba=80, titulo=59, tam=23, nombre=11, cifra=6.2, pie=6.0, escala=637),
}
HOJAS["v2", 840] = HOJAS["v1", 840]
HOJAS["v2", 594] = HOJAS["v1", 594]


# ---------------------------------------------------------------- letra como trazado
class Letra:
    def __init__(self, archivo):
        self.cara = hb.Face(hb.Blob.from_file_path(str(AQUI / "datos/fuentes" / archivo)))
        self.f = hb.Font(self.cara)
        self.upm = self.cara.upem

    def forma(self, txt, tam, esp=0.0, rasgos=None):
        b = hb.Buffer(); b.add_str(txt); b.guess_segment_properties()
        hb.shape(self.f, b, {"kern": True, "liga": esp == 0, **(rasgos or {})})
        e = tam / self.upm; x = 0; g = []
        for i, p in zip(b.glyph_infos, b.glyph_positions):
            g.append((i.codepoint, x + p.x_offset * e)); x += p.x_advance * e + esp * tam
        return g, x - esp * tam, e

    def dibuja(self, c, x, y, txt, tam, esp=0.0, ancla="c", rasgos=None):
        """x, y en puntos (origen abajo). Devuelve el ancho."""
        g, w, e = self.forma(txt, tam, esp, rasgos)
        x0 = x - {"c": w / 2, "i": 0, "d": w}[ancla]
        p = c.beginPath()
        for gid, gx in g:
            pl = []
            fs = hb.DrawFuncs()
            fs.set_move_to_func(lambda a, b, d: pl.append(("M", a, b)))
            fs.set_line_to_func(lambda a, b, d: pl.append(("L", a, b)))
            fs.set_cubic_to_func(lambda a, b, cc, dd, ee, ff, d: pl.append(("C", a, b, cc, dd, ee, ff)))
            fs.set_quadratic_to_func(lambda a, b, cc, dd, d: pl.append(("Q", a, b, cc, dd)))
            fs.set_close_path_func(lambda d: pl.append(("Z",)))
            self.f.draw_glyph(gid, fs, None)
            X = lambda v: x0 + gx + v * e
            Y = lambda v: y + v * e
            cur = (0, 0)
            for o in pl:
                if o[0] == "M":
                    p.moveTo(X(o[1]), Y(o[2])); cur = o[1:]
                elif o[0] == "L":
                    p.lineTo(X(o[1]), Y(o[2])); cur = o[1:]
                elif o[0] == "Q":
                    a, b = cur; q1, q2, d1, d2 = o[1:]
                    p.curveTo(X(a + 2 / 3 * (q1 - a)), Y(b + 2 / 3 * (q2 - b)),
                              X(d1 + 2 / 3 * (q1 - d1)), Y(d2 + 2 / 3 * (q2 - d2)), X(d1), Y(d2)); cur = (d1, d2)
                elif o[0] == "C":
                    p.curveTo(*[f(v) for f, v in zip((X, Y) * 3, o[1:])]); cur = o[5:]
                else:
                    p.close()
        c.drawPath(p, stroke=0, fill=1, fillMode=1)
        return w


def emblema(c, cx, cy, lado):
    """Emblema de Art Galápagos: trazados M, L, C y Z del SVG, en la tinta de la lámina."""
    r = ET.parse(EMBLEMA).getroot()
    e = lado / 400
    for t in r.iter("{http://www.w3.org/2000/svg}path"):
        p = c.beginPath()
        for o, v in re.findall(r"([MLCZ])([^MLCZ]*)", t.get("d")):
            n = [float(k) for k in re.findall(r"-?[\d.]+", v)]
            q = [(cx + (a - 200) * e) if i % 2 == 0 else (cy - (a - 200) * e) for i, a in enumerate(n)]
            if o == "M":
                p.moveTo(*q[:2]); q = q[2:]; o = "L"
            if o == "L":
                for i in range(0, len(q), 2): p.lineTo(q[i], q[i + 1])
            elif o == "C":
                for i in range(0, len(q), 6): p.curveTo(*q[i:i + 6])
            elif o == "Z":
                p.close()
        c.drawPath(p, stroke=0, fill=1, fillMode=0)


# ---------------------------------------------------------------- datos de cada cuadro
@lru_cache(2)
def calculo(nom, n):
    """Altura, luz, cielo, mar, fondo y agua de un cuadro; se guarda en caché."""
    q = medidas()[nom]
    fuente = Path(relieve.__file__).read_text().split("def mar(")[0]        # solo lo que cambia la luz
    h = hashlib.md5((fuente + f"{q['lat']}{q['lon']}").encode()).hexdigest()[:8]
    f = AQUI / "datos/cache" / f"{nom}-{n}-{h}.npz"
    if f.exists():
        with np.load(f) as d:
            z, s, c = d["z"], d["s"], d["c"]
    else:
        z, s, c = relieve.cuadro(q["lat"], q["lon"], n)
        f.parent.mkdir(exist_ok=True, parents=True)
        for v in f.parent.glob(f"{nom}-{n}-*.npz"):
            v.unlink()
        np.savez(f, z=z, s=s, c=c)
    m = relieve.mar(z, LADO / n)
    fo, ag = relieve.zonas(z, q, n, nom)
    return [z, s, c, m, fo, ag]


def curvas(z, m, px, paso, suave):
    """Curvas de nivel (listas de puntos x, y en px) sobre el relieve alisado, sin el mar."""
    zs = gaussian_filter(z, suave / px)
    gy, gx = np.gradient(zs, px)
    zz = np.where(m > .5, np.nan, zs)
    g = contourpy.contour_generator(z=np.ma.masked_invalid(zz), name="serial")
    niveles = np.arange(paso, np.nanmax(zz), paso)
    return [(v, g.lines(v)) for v in niveles], gx, gy


def largo(p):
    return np.hypot(*np.diff(p, axis=0).T).sum()


def orilla(m):
    if m.max() < .5:
        return []
    return [p for p in contourpy.contour_generator(z=m).lines(.5) if len(p) > 12]


def es(v, d=0):
    return f"{v:.{d}f}".replace(".", ",")


TITULOS = {"San Cristóbal": "San Cristóbal · El Junco", "Floreana": "Floreana · Cerro Pajas",
           "Genovesa": "Genovesa · Lago Arcturus", "Cerro Crocker": "Santa Cruz · Cerro Crocker"}


def cifras(q):
    h = f"{es(q['cumbre'])} m"
    if q["tipo"] == "cumbre":
        return h + " · cumbre sin cráter"
    d = 1 if q["mayor"] > 1500 else 2
    a, b = es(q["mayor"] / 1000, d), es(q["menor"] / 1000, d)
    t = "caldera abierta" if q.get("abierto") else q["tipo"]
    return f"{h} · {t} {a} × {b} km · {es(q['profundidad'])} m"


# ---------------------------------------------------------------- capas de línea (PDF)
def traza(c, p, ox, oy, e):
    t = c.beginPath(); t.moveTo(ox + p[0, 0] * e, oy - p[0, 1] * e)
    for x, y in p[1:]:
        t.lineTo(ox + x * e, oy - y * e)
    c.drawPath(t, stroke=1, fill=0)


def posiciones(v, lado, H, noms):
    col, w, g = H["col"], H["cuadro"], H["calle"]
    x0 = (lado - col * w - (col - 1) * g) / 2
    for i, nom in enumerate(noms):
        yield nom, x0 + i % col * (w + g), H["arriba"] + i // col * (w + g)


def curvas_finas(c, v, lado, H, noms, n):
    """v1 y v3: curva cada 20 m a 0,1 mm (algo menos en las hojas chicas); cada 100 m un poco más firme."""
    w = H["cuadro"]; px = LADO / n; e = w * MM / n
    c.setLineJoin(1); c.setLineCap(1)
    for nom, x, y in posiciones(v, lado, H, noms):
        z, _, _, m, _, _ = calculo(nom, n)
        cs, _, _ = curvas(z, m, px, 20, 38)
        c.saveState(); r = c.beginPath(); r.rect(x * MM, (lado - y - w) * MM, w * MM, w * MM); c.clipPath(r, stroke=0)
        for niv, ls in cs:
            maestra = niv % 100 == 0
            c.setLineWidth((.16 if maestra else .10) * (w / 142) ** .5 * MM)
            for p in ls:
                if largo(p) * w / n < 3.2:            # garabatos de menos de 3 mm: ruido del modelo
                    continue
                traza(c, p + .5, x * MM, (lado - y) * MM, e)
        c.restoreState()


def curvas_grabado(c, v, lado, H, noms, n, paso=20):
    """v2: cada curva se engruesa en sombra y adelgaza a la luz (curvas iluminadas de Tanaka)."""
    w = H["cuadro"]; px = LADO / n; mmpx = w / n; e = mmpx * MM
    az = math.radians(relieve.AZ); f = w / 142
    for nom, x, y in posiciones(v, lado, H, noms):
        z, _, _, m, _, ag = calculo(nom, n)
        cs, gx, gy = curvas(z, m, px, paso, 34)
        c.saveState(); r = c.beginPath(); r.rect(x * MM, (lado - y - w) * MM, w * MM, w * MM); c.clipPath(r, stroke=0)
        ox, oy = x * MM, (lado - y) * MM
        for niv, ls in cs:
            for p in ls:
                L = largo(p) * mmpx
                if L < 2.2 or len(p) < 6:
                    continue
                cerrada = np.allclose(p[0], p[-1])
                d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
                k = max(8, int(d[-1] * mmpx / .18))       # un vértice cada 0,18 mm
                t = np.linspace(0, d[-1], k)
                q = np.c_[np.interp(t, d, p[:, 0]), np.interp(t, d, p[:, 1])]
                a = map_coordinates(gx, [q[:, 1], q[:, 0]], order=1, mode="nearest")
                b = map_coordinates(gy, [q[:, 1], q[:, 0]], order=1, mode="nearest")
                s = np.hypot(a, b) + 1e-6
                luz = (-a * math.sin(az) + b * math.cos(az)) / s          # 1 mira al sol, −1 le da la espalda
                sep = paso / s / px * mmpx                                # separación entre curvas, mm
                fuerza = np.clip(s / .10, 0, 1)                           # en el llano, línea pareja
                g = .085 + (.36 * ((1 - luz) / 2) ** 2.0 + .015) * fuerza
                g = np.minimum(g * f ** .5, np.maximum(.56 * sep, .05))
                modo = "wrap" if cerrada else "nearest"
                g = gaussian_filter(g, 2.0, mode=modo) / mmpx / 2          # semiancho en px
                tx, ty = np.gradient(q[:, 0]), np.gradient(q[:, 1])
                if cerrada:
                    tx[0] = tx[-1] = q[1, 0] - q[-2, 0]; ty[0] = ty[-1] = q[1, 1] - q[-2, 1]
                    g[0] = g[-1] = (g[0] + g[-1]) / 2
                h = np.hypot(tx, ty) + 1e-9
                nx, ny = -ty / h, tx / h
                A = np.c_[q[:, 0] + nx * g, q[:, 1] + ny * g] + .5
                B = np.c_[q[:, 0] - nx * g, q[:, 1] - ny * g] + .5
                t = c.beginPath()
                pol = [A, B[::-1]] if cerrada else [np.r_[A, B[::-1]]]
                for P in pol:
                    t.moveTo(ox + P[0, 0] * e, oy - P[0, 1] * e)
                    for u, vv in P[1:]:
                        t.lineTo(ox + u * e, oy - vv * e)
                    t.close()
                c.drawPath(t, stroke=0, fill=1, fillMode=1 if not cerrada else 0)
        # el agua de los lagos, a la manera del grabado: rayado horizontal fino
        if ag.max() > .5:
            g = .07 * MM; agua = c.beginPath()      # un solo trazado relleno: los visores engordan las líneas sueltas
            for yy in np.arange(.3, w, .42 * f):
                fila = ag[min(int(yy / mmpx), n - 1)] > .5
                cor = np.flatnonzero(np.diff(np.r_[0, fila.astype(int), 0]))
                for a, b in zip(cor[::2], cor[1::2]):
                    agua.rect(ox + a * e, oy - yy * MM - g / 2, (b - a) * e, g)
            c.drawPath(agua, stroke=0, fill=1)
        c.restoreState()


def orillas(c, v, lado, H, noms, n, grueso):
    w = H["cuadro"]; e = w * MM / n
    c.setLineWidth(grueso * MM); c.setLineJoin(1)
    for nom, x, y in posiciones(v, lado, H, noms):
        m = calculo(nom, n)[3]
        c.saveState(); r = c.beginPath(); r.rect(x * MM, (lado - y - w) * MM, w * MM, w * MM); c.clipPath(r, stroke=0)
        for p in orilla(m):
            traza(c, p + .5, x * MM, (lado - y) * MM, e)
        c.restoreState()


def letras(c, v, lado, H, noms):
    Q = medidas()
    cor, med = Letra("CormorantGaramond-Medium.ttf"), Letra("CormorantGaramond-SemiBold.ttf")
    mono = Letra("IBMPlexMono-Regular.ttf")
    w = H["cuadro"]; cx = lado / 2 * MM; Y = lambda y: (lado - y) * MM
    cor.dibuja(c, cx, Y(H["titulo"]), "CALDERAS DE GALÁPAGOS", H["tam"], .30)
    c.setLineWidth(.12 * MM)
    for nom, x, y in posiciones(v, lado, H, noms):
        c.rect(x * MM, Y(y + w), w * MM, w * MM, stroke=1, fill=0)
        a = (y + w) + H["nombre"] * .3528 * 1.02
        med.dibuja(c, (x + w / 2) * MM, Y(a), TITULOS.get(nom, nom).lower(), H["nombre"], .11, rasgos={"smcp": True})
        mono.dibuja(c, (x + w / 2) * MM, Y(a + H["cifra"] * .3528 * 1.55), cifras(Q[nom]), H["cifra"], -.01)
    # escala única
    ye = H["escala"]; km5 = 5000 / LADO * w; x0 = lado / 2 - km5 / 2
    c.setLineWidth(.18 * MM)
    c.line(x0 * MM, Y(ye), (x0 + km5) * MM, Y(ye))
    for i in range(6):
        h = 1.7 if i in (0, 5) else 1.0
        c.line((x0 + i * km5 / 5) * MM, Y(ye), (x0 + i * km5 / 5) * MM, Y(ye - h))
    mono.dibuja(c, (x0 - 2) * MM, Y(ye), "0", H["pie"], ancla="d")
    mono.dibuja(c, (x0 + km5 + 2) * MM, Y(ye), "5 km", H["pie"], ancla="i")
    # pie: fuentes a los lados de la escala, en dos bloques pequeños, y emblema en el eje
    xi = next(posiciones(v, lado, H, noms))[1]; xd = lado - xi
    t = H["pie"]; dy = t * .3528 * 1.42
    izq = ["Todos los cuadros: 12 × 12 km, norte arriba, la misma escala y la misma luz.",
           "Al pie: cumbre · diámetros mayor y menor · profundidad, del borde",
           "al fondo o a la superficie del lago. Medido sobre el modelo de 30 m."]
    der = ["Producido con Copernicus WorldDEM-30 © DLR e.V. 2010–2014 y © Airbus",
           "Defence and Space GmbH 2014–2018, provisto bajo COPERNICUS por la Unión",
           "Europea y la ESA; todos los derechos reservados."]
    for i, s in enumerate(izq):
        cor.dibuja(c, xi * MM, Y(ye - dy * .55 + i * dy), s, t + .8, ancla="i")
    for i, s in enumerate(der):
        cor.dibuja(c, xd * MM, Y(ye - dy * .55 + i * dy), s, t + .8, ancla="d")
    le = 15 * lado / 840 + 1.5
    emblema(c, cx, Y(ye + 5 + le / 2), le * MM)


def pdf_capa(ruta, lado, f, color=(0, 0, 0), fondo=None):
    c = canvas.Canvas(str(ruta), pagesize=(lado * MM, lado * MM), pageCompression=1)
    c.setTitle("Calderas de Galápagos"); c.setAuthor("Art Galápagos · Julián Maya")
    if fondo:
        c.setFillColorRGB(*[k / 255 for k in fondo]); c.rect(0, 0, lado * MM, lado * MM, stroke=0, fill=1)
    c.setFillColorRGB(*[k / 255 for k in color]); c.setStrokeColorRGB(*[k / 255 for k in color])
    f(c); c.showPage(); c.save()


def cobertura(pdf, N):
    """Tinta 0-255 de un PDF de una sola capa negra, dibujada al doble y reducida por promedio."""
    d = pdfium.PdfDocument(str(pdf)); p = d[0]
    sal = np.zeros((N, N), "u1"); B = 2 * N; alto = 1000
    esc = B / p.get_width()
    for a in range(0, N, alto):
        b = min(N, a + alto)
        # franja: se recorta arriba y abajo en puntos
        im = p.render(scale=esc, crop=(0, (B - 2 * b) / esc, 0, 2 * a / esc), grayscale=True).to_numpy()
        im = im.reshape(im.shape[0], im.shape[1])[:2 * (b - a), :B]
        im = np.pad(im, ((0, 2 * (b - a) - im.shape[0]), (0, B - im.shape[1])), constant_values=255)
        sal[a:b] = 255 - im.reshape(b - a, 2, N, 2).mean((1, 3)).round().astype("u1")
    return sal


# ---------------------------------------------------------------- color del relieve
TONO = np.array([.05, .30, .62, .97, 1.30, 1.75])
COL = np.array([[0x3B, 0x34, 0x2C], [0x5A, 0x50, 0x45], [0x96, 0x8A, 0x7A], [0xC9, 0xBE, 0xAD], [0xDF, 0xD6, 0xC7], [0xEE, 0xE7, 0xDB]], float)
LUMA = COL @ [.299, .587, .114]


def color_relieve(s, c, m, f, a, semilla):
    """Tabla de tono única para toda la lámina. El ocre y el verde del lago cambian el tinte, no la luz."""
    L = .62 * s + .38 * c
    r = np.random.default_rng(semilla)
    # grano de aguatinta: la tinta no cae pareja, y se nota más en los medios tonos
    g = gaussian_filter(r.standard_normal(L.shape, "f4"), .9)
    g = g / g.std()
    L = L + g * .030 * np.clip(L, .25, 1.1)
    out = np.stack([np.interp(L, TONO, COL[:, k]) for k in range(3)], -1)
    lum = out @ [.299, .587, .114]
    for mas, col in ((f * .86, OCRE), (a, LAGO)):
        col = np.array(col, float)
        k = lum / LUMA[3]                                # 1 = llano a pleno sol
        t = np.where(k[..., None] <= 1, TINTA + (col - TINTA) * ((k[..., None] - .25) / .75).clip(.30, 1),
                     col + (255 - col) * (k[..., None] - 1) * .9)
        out = out * (1 - mas[..., None]) + t * mas[..., None]
    return out * (1 - m[..., None]) + np.array(PAPEL, float) * m[..., None]


def guarda(img16, base, ppp, lado, pdf=True, bits=16):
    res = (ppp / 25.4, ppp / 25.4)
    tif = base.with_name(base.name + f"_{ppp}ppp.tif")
    a = img16 if bits == 16 else (img16 / 257).round().astype("u1")
    tifffile.imwrite(tif, a, photometric="rgb", compression="deflate", predictor=True, rowsperstrip=64,
                     resolution=(ppp, ppp), resolutionunit="INCH", iccprofile=ICC, metadata=None,
                     software="Art Galapagos")
    im = Image.fromarray((img16 / 257).round().astype("u1"))
    im.save(base.with_name(base.name + f"_{ppp}ppp.jpg"), quality=96, subsampling=0, icc_profile=ICC, dpi=(ppp, ppp))
    if pdf:
        import img2pdf
        t8 = AQUI / "datos" / (base.name + "-8.png")
        im.save(t8, icc_profile=ICC, dpi=(ppp, ppp), compress_level=6)
        pt = img2pdf.mm_to_pt(lado)
        with open(base.with_name(base.name + ".pdf"), "wb") as f:
            f.write(img2pdf.convert(str(t8), layout_fun=img2pdf.get_layout_fun((pt, pt))))
        t8.unlink()
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("version", choices=["v1", "v2", "v3"]); ap.add_argument("lado", type=int)
    ap.add_argument("--ppp", type=int, default=300); ap.add_argument("--salida", default=str(AQUI / "salida"))
    ap.add_argument("--paso", type=int, default=20)
    a = ap.parse_args()
    v, lado, ppp = a.version, a.lado, a.ppp
    H = HOJAS[v, lado]; noms = DIECISEIS if v == "v3" else DOCE
    N = round(lado / 25.4 * ppp)
    n = round(H["cuadro"] / 25.4 * ppp); nc = round(H["cuadro"] / 25.4 * 300)     # las curvas, siempre a 300
    tmp = AQUI / "datos/capas"; tmp.mkdir(exist_ok=True, parents=True)
    nombre = {"v1": "v1-hueso-y-sepia", "v2": "v2-grabado-de-curvas", "v3": "v3-dieciseis-volcanes"}[v]
    sal = Path(a.salida); (sal / "master").mkdir(exist_ok=True, parents=True)
    base = sal / "master" / f"{nombre}_{lado}mm"
    if v == "v2":
        def todo(c):
            curvas_grabado(c, v, lado, H, noms, nc, a.paso); orillas(c, v, lado, H, noms, nc, .2); letras(c, v, lado, H, noms)
        pdf_capa(base.with_suffix(".pdf"), lado, todo, NEGRO, CREMA)
        pdf_capa(tmp / "v2.pdf", lado, todo)
        k = cobertura(tmp / "v2.pdf", N)
        img = np.empty((N, N, 3), "u2")
        for i in range(3):
            img[..., i] = (CREMA[i] * 257 + (NEGRO[i] - CREMA[i]) * 257 * (k / np.float32(255))).round()
        im = guarda(img, base, ppp, lado, pdf=False, bits=8)
    else:
        pdf_capa(tmp / f"{v}-c.pdf", lado, lambda c: curvas_finas(c, v, lado, H, noms, nc))
        pdf_capa(tmp / f"{v}-t.pdf", lado, lambda c: (orillas(c, v, lado, H, noms, nc, .14), letras(c, v, lado, H, noms)))
        img = np.empty((N, N, 3), "u2"); img[:] = np.array(PAPEL) * 257
        for i, (nom, x, y) in enumerate(posiciones(v, lado, H, noms)):
            z, s, c, m, f, ag = calculo(nom, n)
            px, py = round(x / 25.4 * ppp), round(y / 25.4 * ppp)
            img[py:py + n, px:px + n] = (color_relieve(s, c, m, f, ag, i) * 257).round().clip(0, 65535)
        for capa, al in (("c", .42), ("t", 1.0)):
            k = cobertura(tmp / f"{v}-{capa}.pdf", N)
            for j in range(0, N, 1000):
                t = (k[j:j + 1000].astype("f4") / 255 * al)[..., None]
                b = img[j:j + 1000].astype("f4")
                img[j:j + 1000] = (b + (np.array(TINTA, "f4") * 257 - b) * t).round()
        im = guarda(img, base, ppp, lado)
    if lado != 594:
        im.resize((2000, 2000), Image.LANCZOS).save(sal / f"{nombre}.png", icc_profile=ICC)


if __name__ == "__main__":
    main()
