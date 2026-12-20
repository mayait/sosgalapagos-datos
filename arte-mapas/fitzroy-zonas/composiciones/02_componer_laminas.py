# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Composiciones de FitzRoy (1841) · paso 2: construcción de láminas, másteres y recortes al 100 %.

Genera siete láminas artísticas en formato A2 (300 ppp) con composiciones claramente distintas,
reutilizando la carta de FitzRoy de 1841 (dominio público), la reconstrucción de tinta (spline y
trazado vectorial con potrace para ampliaciones fuertes) y el relieve físico renderizado en Blender
sobre Copernicus DEM GLO-30:

  v1-catalejo-islas-centrales       · Ocular circular (catalejo) con aguada azul pizarra (A2 vertical)
  v2-columna-volcanes-isabela       · Tira vertical estrecha con los 6 volcanes de Isabela (A2 vertical)
  v3-gabinete-oriente-y-sur         · Lámina de gabinete con 3 recuadros grabados originales (A2 horizontal)
  v4-cumbre-fernandina-grabado      · Detalle cercano de Fernandina, tinta vectorial índigo (A2 vertical)
  v5-serie-1-isabela-fernandina     · Serie hermanada I/III · aguada siena volcánica (A2 vertical)
  v6-serie-2-santa-cruz-santiago    · Serie hermanada II/III · aguada verde salvia (A2 vertical)
  v7-serie-3-san-cristobal-espanola · Serie hermanada III/III · aguada azul pizarra (A2 vertical)

Cada lámina guarda:
  - vista de 2000 px en la carpeta de entrega (`<id>.png`)
  - máster en `master/`: TIFF sin pérdida (8 bits Deflate + 16 bits por canal), JPEG calidad 97 (4:4:4,
    línea base) y PDF de página exacta envolviendo el JPEG sin recomprimir, todos con sRGB y 300 ppp.
  - tres recortes al 100 % de 1500 × 1000 px en `recortes/`.

Uso:
  geodatos/.venv/bin/python -I arte-mapas/fitzroy-zonas/composiciones/02_componer_laminas.py --solo v1
  geodatos/.venv/bin/python -I arte-mapas/fitzroy-zonas/composiciones/02_componer_laminas.py --todas
"""
import argparse
import importlib.util
import json
import math
import os
import re
import subprocess
import tempfile

import numpy as np
import tifffile
from PIL import Image, ImageChops, ImageCms, ImageDraw, ImageFont
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(AQUI)))
HOJA_RELIEVE = os.path.join(RAIZ, "arte-mapas", "hoja-antigua-relieve")

FUENTE_DIR = os.environ.get(
    "HOJA_ANTIGUA_DIR",
    os.environ.get("GEODATOS_DESCARGAS", "geodatos/descargas") + "/hoja-antigua",
)
WORK_DIR = os.environ.get(
    "COMPOSICIONES_WORK",
    os.path.join(RAIZ, "geodatos", "descargas", "hoja-antigua", "composiciones"),
)
ENTREGA_DIR = os.environ.get(
    "COMPOSICIONES_SALIDA",
    os.environ.get("ENTREGAS", "entregas") + "/fitzroy-zonas/composiciones",
)
EMBLEMA_SVG = os.environ.get(
    "EMBLEMA_SVG",
    os.environ.get("ENTREGAS", "entregas") + "/carta-galapagos/emblema-art-galapagos.svg",
)
FUENTES_DIR = os.path.join(FUENTE_DIR, "fuentes")
D1841 = os.path.join(FUENTE_DIR, "1841")
ESCANEO_PATH = os.path.join(FUENTE_DIR, "escaneo", "carta1375_1841_rmg.tiff")

# Importar funciones de reconstrucción de tinta del paso 0 original
_spec = importlib.util.spec_from_file_location("rec_tinta", os.path.join(HOJA_RELIEVE, "00_reconstruir_tinta.py"))
rec = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rec)

CAJAS = json.load(open(os.path.join(HOJA_RELIEVE, "fitzroy_1841.json"), encoding="utf-8"))

PPP = 300.0
MM_A_PX = PPP / 25.4
PT_MM = 25.4 / 72.0
JPEG_CALIDAD = 97

# Paleta de papel y tintas de la colección
PAPEL_LAMINA = (238, 234, 224)          # papel algodón cálido de galería
PAPEL_SERIE = (240, 236, 227)           # ligeramente más luminoso para el tríptico
TINTA_TEXTO = (46, 39, 34)              # sepia carbón
TINTA_SEC = (108, 97, 86)               # sepia medio para subtítulos y pies
FILETE_COLOR = (92, 81, 70)             # filete grabado clásico

TINTA_SEPIA = np.array([41, 32, 24], np.float32)
TINTA_INDIGO = np.array([32, 41, 54], np.float32)

SOMBRA_SEPIA = np.array([0.32, 0.19, 0.11], np.float32)
SOMBRA_INDIGO = np.array([0.21, 0.24, 0.30], np.float32)
TONO = (0.26, 0.86, 1.04)
CIELO = 0.45
SOMBRA_MAR = 0.60
FONDO_MIN = 0.40
CIERRE_DEF = 8

CREDITO_BASE = (
    "Carta n.º 1375 del Almirantazgo británico, levantada por el capitán Robert FitzRoy y los oficiales del "
    "H.M.S. Beagle en 1836, edición de 1841 · Escaneo: Royal Museums Greenwich en Wikimedia Commons, dominio "
    "público · Relieve: Copernicus DEM GLO-30 (ESA) · Carta histórica: no sirve para navegar"
)

F_REG = "CormorantGaramond-Regular.ttf"
F_MED = "CormorantGaramond-Medium.ttf"
F_SB = "CormorantGaramond-SemiBold.ttf"
F_ITA = "CormorantGaramond-Italic.ttf"

LUT = np.arange(256) / 255.0
LUT = np.where(LUT <= 0.04045, LUT / 12.92, ((LUT + 0.055) / 1.055) ** 2.4).astype(np.float32)


def a_srgb_float(v):
    v = np.clip(v, 0.0, 1.0)
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * np.power(v, 1.0 / 2.4) - 0.055)


def a_lin_float(v):
    v = np.clip(v, 0.0, 1.0)
    return np.where(v <= 0.04045, v / 12.92, np.power((v + 0.055) / 1.055, 2.4))


def fuente(nombre, px):
    return ImageFont.truetype(os.path.join(FUENTES_DIR, nombre), max(1, round(px)))


def texto_espaciado(draw, xy, s, f, color, tracking=0.0, ancla="l"):
    """Dibuja texto con interletrado opcional; ancla: 'l', 'c' o 'r' en línea base."""
    if not s:
        return
    anchos = [draw.textlength(ch, font=f) for ch in s]
    total = sum(anchos) + tracking * max(0, len(s) - 1)
    x, y = xy
    if ancla == "c":
        x -= total / 2.0
    elif ancla == "r":
        x -= total
    for ch, w in zip(s, anchos):
        draw.text((x, y), ch, font=f, fill=color, anchor="ls")
        x += w + tracking


def partir_texto(texto, ancho_mm, cuerpo_mm, nombre_fuente=F_REG):
    f = fuente(nombre_fuente, cuerpo_mm * 100)
    lineas, act = [], ""
    for pal in texto.split(" "):
        cand = (act + " " + pal).strip()
        if act and f.getlength(cand) / 100 > ancho_mm:
            lineas.append(act)
            act = pal
        else:
            act = cand
    return lineas + [act]


def emblema_poligonos():
    svg = open(EMBLEMA_SVG, encoding="utf-8").read()
    vb = [float(v) for v in re.search(r'viewBox="([^"]+)"', svg).group(1).split()]
    d = re.search(r'<path[^>]*\sd="([^"]+)"', svg).group(1)
    pols, act = [], []
    fichas = re.findall(r"[MLZz]|-?\d*\.?\d+(?:e-?\d+)?", d)
    i = 0
    while i < len(fichas):
        f = fichas[i]
        if f in "MLZz":
            if f in "MZz" and len(act) > 2:
                pols.append(act)
            if f in "MZz":
                act = []
            i += 1
            continue
        act.append(((float(f) - vb[0]) / vb[2], (float(fichas[i + 1]) - vb[1]) / vb[3]))
        i += 2
    if len(act) > 2:
        pols.append(act)
    return pols


def emblema_mascara(px):
    s = 4
    m = Image.new("1", (px * s, px * s), 0)
    for pol in emblema_poligonos():
        capa = Image.new("1", m.size, 0)
        ImageDraw.Draw(capa).polygon([(x * px * s, y * px * s) for x, y in pol], fill=1)
        m = ImageChops.logical_xor(m, capa)
    return m.convert("L").resize((px, px), Image.LANCZOS)


def pdf_de_jpeg(jpg, pdf, ancho_mm, alto_mm, px, icc):
    datos = open(jpg, "rb").read()
    wpt, hpt = ancho_mm * 72 / 25.4, alto_mm * 72 / 25.4
    dibujo = f"q {wpt:.4f} 0 0 {hpt:.4f} 0 0 cm /Im0 Do Q".encode()
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {wpt:.4f} {hpt:.4f}] /Resources << /XObject << /Im0 4 0 R >> >> "
        f"/Contents 5 0 R >>".encode(),
        f"<< /Type /XObject /Subtype /Image /Width {px[0]} /Height {px[1]} /ColorSpace [/ICCBased 6 0 R] "
        f"/BitsPerComponent 8 /Filter /DCTDecode /Length {len(datos)} >>\nstream\n".encode() + datos + b"\nendstream",
        f"<< /Length {len(dibujo)} >>\nstream\n".encode() + dibujo + b"\nendstream",
        f"<< /N 3 /Alternate /DeviceRGB /Length {len(icc)} >>\nstream\n".encode() + icc + b"\nendstream",
    ]
    with open(pdf, "wb") as o:
        o.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
        pos = []
        for n, ob in enumerate(objetos, start=1):
            pos.append(o.tell())
            o.write(f"{n} 0 obj\n".encode() + ob + b"\nendobj\n")
        x = o.tell()
        o.write(f"xref\n0 {len(objetos) + 1}\n0000000000 65535 f \n".encode())
        for p_ in pos:
            o.write(f"{p_:010d} 00000 n \n".encode())
        o.write(f"trailer\n<< /Size {len(objetos) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n".encode())


def papel_algodon(h, w, base_rgb, semilla=1841):
    """Papel de algodón cálido con grano fino orgánico en float32 [0, 255]."""
    rng = np.random.default_rng(semilla)
    n1 = ndi.gaussian_filter(rng.standard_normal((h, w)).astype(np.float32), 0.9) * 0.012
    # Ruido suave a baja resolución para variación sutil de fibra
    h4, w4 = max(4, h // 4), max(4, w // 4)
    n2 = ndi.gaussian_filter(rng.standard_normal((h4, w4)).astype(np.float32), 2.5) * 0.011
    n2 = np.asarray(Image.fromarray(n2).resize((w, h), Image.BILINEAR), dtype=np.float32)
    f = (1.0 + n1 + n2)[..., None]
    base = np.array(base_rgb, np.float32)[None, None, :]
    return np.clip(base * f, 0.0, 255.0)


class MotorFitzRoy:
    """Carga el escaneo y los datos de relieve una vez y renderiza cualquier zona al tamaño pedido."""

    def __init__(self):
        print("Cargando escaneo y datos base de FitzRoy 1841...", flush=True)
        self.img = Image.open(ESCANEO_PATH).convert("RGB")
        self.Ws, self.Hs = self.img.size
        self.aj = json.load(open(os.path.join(D1841, "ajuste.json"), encoding="utf-8"))
        self.alt2 = np.load(os.path.join(D1841, "alturas2.npz"))
        self.dens = np.load(os.path.join(D1841, "densidad.npy"), mmap_mode="r")
        self.dt = os.path.join(D1841, "teselas_c")
        self.tes = json.load(open(os.path.join(self.dt, "teselas.json"), encoding="utf-8"))
        self.cache = {}

        # Percentiles y plano base (del render de baja resolución de la hoja entera)
        sol = np.load(os.path.join(D1841, "luz_sol.npy")).astype(np.float32)
        cielo = np.load(os.path.join(D1841, "luz_cielo.npy")).astype(np.float32)
        self.plano = (float(np.median(sol)), float(np.median(cielo)))
        luz = (1 - CIELO) * sol / self.plano[0] + CIELO * cielo / self.plano[1]
        z = np.zeros((self.Hs, self.Ws), np.float32)
        gruesa = np.load(os.path.join(D1841, "alturas.npz"))
        for k, (xa, ya, xb, yb) in enumerate(self.aj["parches"], start=1):
            z[ya:yb, xa:xb] = np.maximum(z[ya:yb, xa:xb], gruesa[f"z{k}"])
        jj = np.minimum(((np.arange(luz.shape[0]) + 0.5) * self.Hs / luz.shape[0]).astype(int), self.Hs - 1)
        ii = np.minimum(((np.arange(luz.shape[1]) + 0.5) * self.Ws / luz.shape[1]).astype(int), self.Ws - 1)
        self.perc = np.percentile(luz[z[jj][:, ii] > 0.5], [5, 50, 95])
        del z, gruesa, sol, cielo, luz

        # Máscara de rótulos sobre tierra
        rot = np.zeros((self.Hs, self.Ws), np.float32)
        for xa, ya, xb, yb in CAJAS["rotulos_tierra"]:
            rot[int(ya) - 8:int(yb) + 8, int(xa) - 8:int(xb) + 8] = 1.0
        self.rotulos = ndi.gaussian_filter(rot, 6.0)

        yy, xx = np.ogrid[-CIERRE_DEF:CIERRE_DEF + 1, -CIERRE_DEF:CIERRE_DEF + 1]
        self.disco = xx * xx + yy * yy <= CIERRE_DEF * CIERRE_DEF

    def _luz_teselas(self, ys, xs):
        T, e = self.tes["tesela"], self.tes["escala"]
        py, px = (ys + 0.5) * e - 0.5, (xs + 0.5) * e - 0.5
        m = 3 * CIERRE_DEF + 6
        j0, j1, i0, i1 = int(py.min()) - m, int(py.max()) + m, int(px.min()) - m, int(px.max()) + m
        sol = np.full((j1 - j0, i1 - i0), self.plano[0], np.float32)
        cielo = np.full((j1 - j0, i1 - i0), self.plano[1], np.float32)
        for tj in range(max(j0, 0) // T, (j1 - 1) // T + 1):
            for ti in range(max(i0, 0) // T, (i1 - 1) // T + 1):
                if (tj, ti) not in self.cache:
                    f = os.path.join(self.dt, f"t_{tj:02d}_{ti:02d}.npz")
                    if len(self.cache) > 24:
                        self.cache.clear()
                    self.cache[tj, ti] = dict(np.load(f)) if os.path.exists(f) else None
                t = self.cache[tj, ti]
                if t is None:
                    continue
                a, b = max(j0, tj * T), min(j1, tj * T + t["sol"].shape[0])
                c, d = max(i0, ti * T), min(i1, ti * T + t["sol"].shape[1])
                if b <= a or d <= c:
                    continue
                sol[a - j0:b - j0, c - i0:d - i0] = t["sol"][a - tj * T:b - tj * T, c - ti * T:d - ti * T]
                cielo[a - j0:b - j0, c - i0:d - i0] = t["cielo"][a - tj * T:b - tj * T, c - ti * T:d - ti * T]
        luz = (1 - CIELO) * sol / self.plano[0] + CIELO * cielo / self.plano[1]
        cer = ndi.grey_erosion(ndi.grey_dilation(luz, footprint=self.disco), footprint=self.disco)
        luz += ndi.gaussian_filter(cer - luz, CIERRE_DEF * 0.35)
        return np.maximum(ndi.map_coordinates(luz, [py - j0, px - i0], order=3, mode="nearest"), 0.0)

    def _luz_propia(self, ys, xs, nombre_luz):
        ldir = os.path.join(WORK_DIR, "luz", nombre_luz)
        meta = json.load(open(os.path.join(ldir, "meta.json"), encoding="utf-8"))
        sol = np.load(os.path.join(ldir, "luz_sol.npy")).astype(np.float32)
        cielo = np.load(os.path.join(ldir, "luz_cielo.npy")).astype(np.float32)
        # Usar mediana del plano en los bordes de mar (o el plano global si casi todo es tierra)
        p_sol = max(float(np.percentile(sol, 85)), self.plano[0] * 0.95)
        p_cielo = max(float(np.percentile(cielo, 85)), self.plano[1] * 0.95)
        luz = (1 - CIELO) * sol / p_sol + CIELO * cielo / p_cielo
        # Cierre muy leve para limpiar micro-motas sin borrar la caldera
        r = 3
        yy, xx = np.ogrid[-r:r + 1, -r:r + 1]
        disco = xx * xx + yy * yy <= r * r
        cer = ndi.grey_erosion(ndi.grey_dilation(luz, footprint=disco), footprint=disco)
        luz += ndi.gaussian_filter(cer - luz, r * 0.35)
        x0, y0, x1, y1 = meta["caja"]
        e = meta["escala"]
        py = (ys - y0 + 0.5) * e - 0.5
        px = (xs - x0 + 0.5) * e - 0.5
        return np.maximum(ndi.map_coordinates(luz, [py, px], order=3, mode="nearest"), 0.0)

    def alturas_en(self, ys, xs):
        z = np.zeros(ys.shape, np.float32)
        y_min, y_max = float(ys.min()), float(ys.max())
        x_min, x_max = float(xs.min()), float(xs.max())
        for k, (xa, ya, xb, yb) in enumerate(self.aj["parches"], start=1):
            if xb < x_min - 2 or xa > x_max + 2 or yb < y_min - 2 or ya > y_max + 2:
                continue
            v = ndi.map_coordinates(
                self.alt2[f"z{k}"],
                [(ys - ya) * 2.0 - 0.5, (xs - xa) * 2.0 - 0.5],
                order=1,
                cval=0.0,
            )
            z = np.maximum(z, v)
        return z

    def _cajas_locales(self, bx0, by0, bx1, by1):
        """Translada cajas de limpieza de fitzroy_1841.json a coordenadas del recorte [bx0:bx1, by0:by1]."""
        def clip_box(b):
            x0, y0, x1, y1 = b
            x0, x1 = max(x0, bx0) - bx0, min(x1, bx1) - bx0
            y0, y1 = max(y0, by0) - by0, min(y1, by1) - by0
            if x1 > x0 and y1 > y0:
                return [int(x0), int(y0), int(x1), int(y1)]
            return [0, 0, 0, 0]

        limp = [clip_box(c) for c in CAJAS["limpiar"]]
        limp = [c for c in limp if c[2] > c[0] and c[3] > c[1]]
        return {
            "sello": clip_box(CAJAS["sello"]),
            "signatura": clip_box(CAJAS["signatura"]),
            "limpiar": limp,
        }

    def render_zona(
        self,
        caja_scan,
        W_out,
        H_out,
        *,
        con_relieve=True,
        modo_tinta="spline",
        tinta_rgb=TINTA_SEPIA,
        sombra_rgb=SOMBRA_SEPIA,
        aguada_mar=None,
        aguada_costa=None,
        aguada_tierra=None,
        tono_curva=TONO,
        luz_propia=None,
        semilla=101,
    ):
        """Renderiza una zona del escaneo `caja_scan=(x0, y0, x1, y1)` a `W_out × H_out` en float32 [0, 1] (sRGB).

        Separar papel, aplicar aguadas sutiles sobre el papel antes de la tinta, reconstruir la tinta
        (spline o vectorial potrace) y multiplicar la luz del relieve de Blender en luz lineal.
        """
        x0, y0, x1, y1 = [float(v) for v in caja_scan]
        esc_x = W_out / (x1 - x0)
        esc_y = H_out / (y1 - y0)
        esc = 0.5 * (esc_x + esc_y)

        # Recorte del escaneo con margen para filtros locales
        pad = 96
        bx0 = max(0, int(math.floor(x0)) - pad)
        by0 = max(0, int(math.floor(y0)) - pad)
        bx1 = min(self.Ws, int(math.ceil(x1)) + pad)
        by1 = min(self.Hs, int(math.ceil(y1)) + pad)
        sub = np.asarray(self.img.crop((bx0, by0, bx1, by1))).astype(np.float32)
        cajas_loc = self._cajas_locales(bx0, by0, bx1, by1)
        papel, tinta, hi, lo = rec.separar(sub, cajas_loc)
        del sub
        a_s = ndi.spline_filter(tinta, order=3, output=np.float32)
        del tinta

        # Coordenadas de salida en espacio del escaneo y en espacio del recorte local
        yy_out = np.arange(H_out, dtype=np.float32)
        xx_out = np.arange(W_out, dtype=np.float32)
        ys_1d = y0 + (yy_out + 0.5) / esc_y
        xs_1d = x0 + (xx_out + 0.5) / esc_x
        ys, xs = np.meshgrid(ys_1d, xs_1d, indexing="ij")
        yl, xl = ys - by0, xs - bx0

        # 1. Reconstrucción de la máscara de tinta [0, 1]
        if modo_tinta == "vector":
            # Muestreo a 2× para trazar con potrace
            ys2 = np.meshgrid(
                y0 + (np.arange(2 * H_out, dtype=np.float32) + 0.5) / (2 * esc_y) - by0,
                x0 + (np.arange(2 * W_out, dtype=np.float32) + 0.5) / (2 * esc_x) - bx0,
                indexing="ij",
            )
            A = ndi.map_coordinates(a_s, ys2, order=3, prefilter=False, mode="nearest")
            HI2 = ndi.map_coordinates(hi, ys2, order=1, mode="nearest")
            LO2 = ndi.map_coordinates(lo, ys2, order=1, mode="nearest")
            del ys2
            c2 = np.maximum(HI2 - LO2, 1e-3)
            thr = LO2 + 0.49 * c2
            wc2 = rec.suave(c2, 0.06, 0.22) * rec.suave(HI2, 0.16, 0.38)
            mask_bin = (A > thr) & (wc2 > 0.20)

            with tempfile.TemporaryDirectory() as td:
                pbm = os.path.join(td, "ink.pbm")
                svg = os.path.join(td, "ink.svg")
                png = os.path.join(td, "ink.png")
                Image.fromarray(np.where(mask_bin, 0, 255).astype(np.uint8), mode="L").convert("1").save(pbm)
                subprocess.run(["potrace", pbm, "-s", "-t", "2", "-a", "1.0", "-O", "0.15", "-o", svg], check=True)
                subprocess.run(["rsvg-convert", "-w", str(W_out), "-h", str(H_out), svg, "-o", png], check=True)
                vec_ink = np.asarray(Image.open(png).convert("RGBA"))[..., 3].astype(np.float32) / 255.0

            s_sig = 1.0 / (1.0 + np.exp(np.clip(-(A - (LO2 + 0.48 * c2)) / (0.14 * c2), -40, 40)))
            hi2_s = np.minimum(1.0, HI2 * 1.10) ** 0.88
            lo2_s = LO2 * (1.0 - 0.85 * wc2)
            spline_soft = (1.0 - wc2) * A + wc2 * (lo2_s + (hi2_s - lo2_s) * s_sig)
            spline_soft = np.clip((spline_soft - 0.05) / 0.95, 0, 1).reshape(H_out, 2, W_out, 2).mean((1, 3))
            del A, HI2, LO2, c2, wc2, mask_bin, s_sig

            HI1 = ndi.map_coordinates(hi, [yl, xl], order=1, mode="nearest")
            LO1 = ndi.map_coordinates(lo, [yl, xl], order=1, mode="nearest")
            wc1 = rec.suave(np.maximum(HI1 - LO1, 1e-3), 0.06, 0.22) * rec.suave(HI1, 0.16, 0.38)
            ink_a = np.clip(wc1 * (vec_ink * np.clip(HI1 * 1.12, 0.38, 0.96)) + (1.0 - wc1) * spline_soft * 0.85, 0.0, 0.96)
            del HI1, LO1, wc1, vec_ink, spline_soft
        else:
            # Spline cúbico + sigmoide suave por franjas para mantener la memoria baja
            ink_a = np.empty((H_out, W_out), np.float32)
            franja = 512
            xx2_1d = x0 + (np.arange(2 * W_out, dtype=np.float32) + 0.5) / (2 * esc_x) - bx0
            for j0 in range(0, H_out, franja):
                j1 = min(H_out, j0 + franja)
                yy2_1d = y0 + (np.arange(2 * j0, 2 * j1, dtype=np.float32) + 0.5) / (2 * esc_y) - by0
                co2 = np.meshgrid(yy2_1d, xx2_1d, indexing="ij")
                A = ndi.map_coordinates(a_s, co2, order=3, prefilter=False, mode="nearest")
                HI = ndi.map_coordinates(hi, co2, order=1, mode="nearest")
                LO = ndi.map_coordinates(lo, co2, order=1, mode="nearest")
                c = np.maximum(HI - LO, 1e-3)
                s = 1.0 / (1.0 + np.exp(np.clip(-(A - (LO + rec.CORTE * c)) / (rec.PENDIENTE * c), -40, 40)))
                wc = rec.suave(c, 0.10, 0.32) * rec.suave(HI, 0.30, 0.55)
                hi2 = np.minimum(1.0, HI * 1.12) ** 0.85
                lo2 = LO * (1.0 - 0.85 * wc) * np.clip(LO / 0.6, 0, 1) ** 0.5
                out = (1.0 - wc) * A + wc * (lo2 + (hi2 - lo2) * s)
                ink_a[j0:j1] = (np.clip((out - 0.05) / 0.95, 0, 1) * rec.OPACIDAD).reshape(j1 - j0, 2, W_out, 2).mean((1, 3))
        del a_s, hi, lo

        # 2. Papel reconstruido con grano orgánico
        grano = rec.grano_fino((H_out, W_out), semilla)
        papel_out = np.empty((H_out, W_out, 3), np.float32)
        for ch in range(3):
            papel_out[..., ch] = ndi.map_coordinates(papel[..., ch], [yl, xl], order=1, mode="nearest") * grano
        del papel, yl, xl

        # 3. Alturas y aguadas de época sobre el papel (ANTES de pintar la tinta para nunca taparla)
        if con_relieve or aguada_mar is not None or aguada_costa is not None or aguada_tierra is not None:
            z = self.alturas_en(ys, xs)
            tierra = z > 0.5
            peso_tierra = ndi.gaussian_filter(tierra.astype(np.float32), max(1.3, 1.0 * esc))
            mar = 1.0 - peso_tierra
        else:
            z = None
            tierra = None
            peso_tierra = None
            mar = None

        # Variación orgánica tipo aguada de acuarela (suave, sin bandas)
        if aguada_mar is not None or aguada_costa is not None or aguada_tierra is not None:
            rng_w = np.random.default_rng(semilla + 33)
            hw, ww = max(8, H_out // 8), max(8, W_out // 8)
            var_w = ndi.gaussian_filter(rng_w.standard_normal((hw, ww)).astype(np.float32), 6.0)
            var_w = np.asarray(Image.fromarray(var_w).resize((W_out, H_out), Image.BILINEAR), np.float32)
            var_w = np.clip(1.0 + 0.14 * var_w, 0.80, 1.20)

        if aguada_mar is not None:
            # aguada_mar = (rgb_objetivo_255, intensidad_0_1)
            col_m, fuerza_m = np.array(aguada_mar[0], np.float32), float(aguada_mar[1])
            # Multiplicación suave en el mar, ligeramente más clara cerca de la costa (efecto carta iluminada)
            dist_costa = ndi.distance_transform_edt(~tierra) / max(1.0, 28.0 * esc)
            factor_costa = 0.72 + 0.28 * np.clip(dist_costa, 0.0, 1.0)
            w_m = (mar * fuerza_m * factor_costa * var_w)[..., None]
            # Mezcla multiplicativa tibia que respeta el tono del papel antiguo
            tinte = papel_out * (col_m[None, None, :] / 236.0)
            papel_out = papel_out * (1.0 - w_m) + tinte * w_m

        if aguada_costa is not None:
            # Halo de acuarela clásica de costa (solo banda de ~35 px mar adentro desde la línea de costa)
            col_c, fuerza_c, ancho_px = np.array(aguada_costa[0], np.float32), float(aguada_costa[1]), float(aguada_costa[2])
            dist = ndi.distance_transform_edt(~tierra)
            banda = np.exp(-dist / (ancho_px * esc)) * mar
            w_c = (banda * fuerza_c * var_w)[..., None]
            tinte = papel_out * (col_c[None, None, :] / 236.0)
            papel_out = papel_out * (1.0 - w_c) + tinte * w_c

        if aguada_tierra is not None:
            col_t, fuerza_t = np.array(aguada_tierra[0], np.float32), float(aguada_tierra[1])
            alt_n = np.clip(z / 1200.0, 0.0, 1.0) ** 0.7
            w_t = (peso_tierra * fuerza_t * (0.45 + 0.55 * alt_n) * var_w)[..., None]
            tinte = papel_out * (col_t[None, None, :] / 236.0)
            papel_out = papel_out * (1.0 - w_t) + tinte * w_t

        # 4. Componer la tinta nítida encima del papel iluminado
        piel_srgb = np.empty((H_out, W_out, 3), np.float32)
        for ch in range(3):
            piel_srgb[..., ch] = papel_out[..., ch] * (1.0 - ink_a) + tinta_rgb[ch] * ink_a
        piel_srgb = np.clip(piel_srgb / 255.0, 0.0, 1.0)
        del papel_out, ink_a

        if not con_relieve:
            del ys, xs
            return piel_srgb

        # 5. Luz física de Blender en luz lineal (protegiendo achurado denso y rótulos)
        if luz_propia:
            luz = self._luz_propia(ys, xs, luz_propia)
        else:
            luz = self._luz_teselas(ys, xs)

        p5, p50, p95 = self.perc
        t_tierra = np.interp(
            luz,
            [0.0, p5, p50, p95, p95 + 2.0 * (p95 - p50)],
            [0.05, tono_curva[0], tono_curva[1], tono_curva[2], tono_curva[2] + 0.14],
        )

        y0s = max(0, int(ys.min()) - 2)
        x0s = max(0, int(xs.min()) - 2)
        y1s = min(self.Hs, int(ys.max()) + 3)
        x1s = min(self.Ws, int(xs.max()) + 3)
        co_s = [ys - y0s, xs - x0s]
        w_rot = ndi.map_coordinates(self.rotulos[y0s:y1s, x0s:x1s], co_s, order=1, mode="nearest")
        dens = ndi.map_coordinates(np.asarray(self.dens[y0s:y1s, x0s:x1s], np.float32), co_s, order=1, mode="nearest")
        del ys, xs, co_s

        t_tierra = np.maximum(t_tierra, np.minimum(FONDO_MIN / np.maximum(1.0 - dens, 0.05), tono_curva[1]))
        t_tierra += 0.9 * w_rot * (np.maximum(t_tierra, 1.0) - t_tierra)
        t_mar = 1.0 - SOMBRA_MAR * (1.0 - np.minimum(luz / 0.99, 1.0) ** 2.3)
        tono = peso_tierra * t_tierra + (1.0 - peso_tierra) * t_mar
        del luz, t_tierra, t_mar, peso_tierra, w_rot, dens

        piel_lin = a_lin_float(piel_srgb)
        del piel_srgb
        out_srgb = np.empty_like(piel_lin)
        for ch in range(3):
            out_srgb[..., ch] = a_srgb_float(piel_lin[..., ch] * (sombra_rgb[ch] + (1.0 - sombra_rgb[ch]) * tono))
        return np.clip(out_srgb, 0.0, 1.0)


def aplicar_sombra_rect(canvas_f, x0, y0, x1, y1, offset_mm=2.2, blur_mm=2.8, fuerza=0.22, sombra_rgb=SOMBRA_SEPIA):
    """Dibuja una sombra suave hacia el sureste debajo de una ventana rectangular en canvas_f [0, 255]."""
    H, W = canvas_f.shape[:2]
    r = 4
    s = np.zeros((H // r + 1, W // r + 1), np.float32)
    off = offset_mm * MM_A_PX / r
    ja, jb = max(0, round(y0 / r + off)), min(s.shape[0], round(y1 / r + off))
    ia, ib = max(0, round(x0 / r + off)), min(s.shape[1], round(x1 / r + off))
    s[ja:jb, ia:ib] = 1.0
    s = ndi.gaussian_filter(s, blur_mm * MM_A_PX / r)
    s_full = np.asarray(Image.fromarray(s).resize((W, H), Image.BILINEAR), np.float32)[..., None] * fuerza
    osc = canvas_f * (sombra_rgb[None, None, :] + (1.0 - sombra_rgb[None, None, :]) * 0.45)
    canvas_f[:] = canvas_f * (1.0 - s_full) + osc * s_full


def aplicar_sombra_circulo(canvas_f, cx, cy, radio, offset_mm=2.5, blur_mm=3.2, fuerza=0.24, sombra_rgb=SOMBRA_SEPIA):
    """Dibuja una sombra suave hacia el sureste debajo de un medallón circular."""
    H, W = canvas_f.shape[:2]
    r = 4
    sh, sw = H // r + 1, W // r + 1
    yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
    off = offset_mm * MM_A_PX / r
    d2 = (xx - (cx / r + off)) ** 2 + (yy - (cy / r + off)) ** 2
    s = (d2 <= (radio / r) ** 2).astype(np.float32)
    s = ndi.gaussian_filter(s, blur_mm * MM_A_PX / r)
    s_full = np.asarray(Image.fromarray(s).resize((W, H), Image.BILINEAR), np.float32)[..., None] * fuerza
    osc = canvas_f * (sombra_rgb[None, None, :] + (1.0 - sombra_rgb[None, None, :]) * 0.45)
    canvas_f[:] = canvas_f * (1.0 - s_full) + osc * s_full


def dibujar_pie_estandar(lam_img, LW_mm, LH_mm, margen_lat_mm, y_centro_mm, credito=CREDITO_BASE):
    """Dibuja el crédito a la izquierda (≥ 5 pt) y el emblema de Art Galápagos a la derecha."""
    dib = ImageDraw.Draw(lam_img)
    izq = margen_lat_mm
    der = LW_mm - margen_lat_mm
    emb_mm = 11.8
    cuerpo = max(2.26, 6.4 * PT_MM)       # ~6.4 pt en A2: sobrio y nítido en impresión
    ancho_txt = der - izq - emb_mm - 8.0
    lineas = partir_texto(credito, ancho_txt, cuerpo, F_REG)
    y0 = y_centro_mm - (len(lineas) - 1) * cuerpo * 1.32 / 2.0 + cuerpo * 0.32
    f_cr = fuente(F_REG, cuerpo * MM_A_PX)
    for i, li in enumerate(lineas):
        texto_espaciado(dib, (izq * MM_A_PX, (y0 + i * cuerpo * 1.32) * MM_A_PX), li, f_cr, TINTA_SEC, 0.015 * cuerpo * MM_A_PX, "l")
    if os.path.exists(EMBLEMA_SVG):
        px = round(emb_mm * MM_A_PX)
        emb_x = round((der - emb_mm) * MM_A_PX)
        emb_y = round((y_centro_mm - emb_mm / 2.0) * MM_A_PX)
        lam_img.paste(Image.new("RGB", (px, px), TINTA_TEXTO), (emb_x, emb_y), emblema_mascara(px))


def dibujar_filete_doble(draw, x0, y0, x1, y1, color=FILETE_COLOR, g_int=2, g_ext=4, sep=14):
    """Doble filete calcográfico (fino interior, marco exterior elegante)."""
    draw.rectangle([x0, y0, x1, y1], outline=color, width=g_int)
    draw.rectangle([x0 - sep, y0 - sep, x1 + sep, y1 + sep], outline=color, width=g_ext)


def guardar_pieza(nombre_id, canvas_f16, lam_8bit, LW_mm, LH_mm, recortes_spec, tamano_etiq="A2"):
    """Guarda vista 2000px, másteres (TIFF 8b, TIFF 16b, JPEG 97 4:4:4, PDF) y 3 recortes al 100 %."""
    os.makedirs(ENTREGA_DIR, exist_ok=True)
    master_dir = os.path.join(ENTREGA_DIR, "master")
    rec_dir = os.path.join(ENTREGA_DIR, "recortes")
    os.makedirs(master_dir, exist_ok=True)
    os.makedirs(rec_dir, exist_ok=True)

    Wp, Hp = lam_8bit.size
    icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()

    # 1. Máster TIFF 8 bits sin pérdida (Deflate)
    base_m = os.path.join(master_dir, f"{nombre_id}_{tamano_etiq}")
    tif8 = f"{base_m}_300ppp.tif"
    lam_8bit.save(tif8, compression="tiff_adobe_deflate", dpi=(PPP, PPP), icc_profile=icc)

    # 2. Máster TIFF 16 bits por canal (para degradados suaves y luz de Blender sin bandas)
    # Incorporamos texto y filetes de lam_8bit donde difieren del fondo 16b
    tif16 = f"{base_m}_300ppp_16bits.tif"
    arr8 = np.asarray(lam_8bit, np.uint16) * 257
    arr16 = np.clip(canvas_f16 * 65535.0 + 0.5, 0, 65535).astype(np.uint16)
    # Donde se dibujó tipografía/filetes/emblema encima de canvas_f16, usamos los píxeles de lam_8bit
    dif = np.abs(arr8.astype(np.int32) - arr16.astype(np.int32)).max(axis=-1) > 400
    arr16[dif] = arr8[dif]
    tifffile.imwrite(
        tif16,
        arr16,
        photometric="rgb",
        compression="zlib",
        predictor=True,
        rowsperstrip=64,
        resolution=(PPP, PPP),
        resolutionunit="INCH",
        iccprofile=icc,
    )
    del arr8, arr16, dif

    # 3. JPEG de muy alta calidad (97, 4:4:4, línea base, sRGB, 300 ppp)
    jpg = f"{base_m}_300ppp.jpg"
    lam_8bit.save(
        jpg,
        quality=JPEG_CALIDAD,
        subsampling=0,
        progressive=False,
        optimize=True,
        dpi=(round(PPP), round(PPP)),
        icc_profile=icc,
    )

    # 4. PDF envolviendo el JPEG al tamaño exacto en mm (sin recomprimir)
    pdf = f"{base_m}.pdf"
    pdf_de_jpeg(jpg, pdf, LW_mm, LH_mm, (Wp, Hp), icc)

    # 5. Vista de pantalla a 2000 px en el lado mayor (o ancho 2000 px según orientación)
    if Wp >= Hp:
        vw, vh = 2000, round(2000 * Hp / Wp)
    else:
        vh, vw = 2000, round(2000 * Wp / Hp)
    vista_path = os.path.join(ENTREGA_DIR, f"{nombre_id}.png")
    lam_8bit.resize((vw, vh), Image.LANCZOS).save(vista_path, optimize=True)

    # 6. Tres recortes al 100 % de 1500 × 1000 px (tomados directamente del máster TIFF)
    for sufijo, (cx_frac, cy_frac) in recortes_spec:
        cw, ch = 1500, 1000
        x0 = max(0, min(Wp - cw, round(cx_frac * Wp - cw / 2)))
        y0 = max(0, min(Hp - ch, round(cy_frac * Hp - ch / 2)))
        rec_img = lam_8bit.crop((x0, y0, x0 + cw, y0 + ch))
        rec_path = os.path.join(rec_dir, f"{nombre_id}_{sufijo}.png")
        rec_img.save(rec_path, dpi=(PPP, PPP))

    print(f"OK {nombre_id}: {Wp}x{Hp} px ({LW_mm:.0f}x{LH_mm:.0f} mm) -> {vista_path} + master + 3 recortes", flush=True)


# ==============================================================================
# COMPOSICIONES INDIVIDUALES
# ==============================================================================

def construir_v1_catalejo(motor):
    """v1: Ocular circular (catalejo náutico) de las Islas Centrales (A2 vertical)."""
    LW, LH = 420.0, 594.0
    Wp, Hp = round(LW * MM_A_PX), round(LH * MM_A_PX)
    canvas = papel_algodon(Hp, Wp, PAPEL_LAMINA, semilla=101)

    diam_mm = 332.0
    rad_px = round((diam_mm / 2.0) * MM_A_PX)
    cx_px = Wp // 2
    cy_px = round(232.0 * MM_A_PX)

    # Sombra circular suave del medallón
    aplicar_sombra_circulo(canvas, cx_px, cy_px, rad_px, offset_mm=2.6, blur_mm=3.4, fuerza=0.22)

    # Zona circular: centro (2770, 4675), diámetro 2320 px -> 177.5 ppp reales en 332 mm
    # Encuadra íntegramente JAMES ID, INDEFATIGABLE ID, Duncan I, Jervis I, Daphne I, Seymour I y Gordon Rocks
    # sin tocar el recuadro de Freshwater Bay ni cortar Barrington I.
    cx_s, cy_s, diam_s = 2770.0, 4675.0, 2320.0
    r_s = diam_s / 2.0
    d_px = 2 * rad_px
    zona = motor.render_zona(
        (cx_s - r_s, cy_s - r_s, cx_s + r_s, cy_s + r_s),
        d_px,
        d_px,
        con_relieve=True,
        modo_tinta="spline",
        aguada_mar=((198, 214, 219), 0.52),
        aguada_costa=((166, 191, 198), 0.35, 34.0),
        semilla=111,
    )

    # Máscara circular suave anti-aliased
    yy, xx = np.mgrid[0:d_px, 0:d_px].astype(np.float32)
    dist = np.hypot(xx - rad_px + 0.5, yy - rad_px + 0.5)
    mask = np.clip(rad_px - dist + 0.5, 0.0, 1.0)[..., None]

    # Sutil viñeta de borde ocular (muy discreta, 4 % en el borde del anillo, tipo lente antiguo)
    vin = 1.0 - 0.045 * np.clip((dist / rad_px - 0.86) / 0.14, 0.0, 1.0) ** 2
    zona_255 = zona * 255.0 * vin[..., None]

    x0, y0 = cx_px - rad_px, cy_px - rad_px
    canvas[y0:y0 + d_px, x0:x0 + d_px] = (
        canvas[y0:y0 + d_px, x0:x0 + d_px] * (1.0 - mask) + zona_255 * mask
    )

    # Anillos de catalejo con antialiasing analítico (suaves incluso al 300 %)
    aro_col = np.array([84, 73, 62], np.float32)
    aro_suave = np.array([132, 120, 108], np.float32)
    rmax = rad_px + 70
    ry0, ry1 = max(0, cy_px - rmax), min(Hp, cy_px + rmax)
    rx0, rx1 = max(0, cx_px - rmax), min(Wp, cx_px + rmax)
    ryy, rxx = np.mgrid[ry0:ry1, rx0:rx1].astype(np.float32)
    rd = np.hypot(rxx - cx_px + 0.5, ryy - cy_px + 0.5)
    for dr, ancho_l, col in [(0.0, 3.6, aro_col), (16.0, 1.8, aro_suave), (44.0, 2.8, aro_col)]:
        alpha = np.clip(ancho_l * 0.5 + 0.6 - np.abs(rd - (rad_px + dr)), 0.0, 1.0)[..., None]
        canvas[ry0:ry1, rx0:rx1] = canvas[ry0:ry1, rx0:rx1] * (1.0 - alpha) + col[None, None, :] * alpha

    # Marcas de grados cada 5° con antialiasing analítico
    ang_grid = (np.degrees(np.arctan2(ryy - cy_px + 0.5, rxx - cx_px + 0.5)) + 90.0) % 360.0
    r_in = rad_px + 16.0
    r_out = rad_px + 44.0
    for step, r_a, r_b, half_w_px, col in [
        (5.0, r_in + 10.0, r_out, 0.7, aro_suave),
        (15.0, r_in, r_out, 1.15, aro_col),
        (90.0, r_in, r_out + 12.0, 2.0, aro_col),
    ]:
        da = np.abs(((ang_grid + step * 0.5) % step) - step * 0.5)
        dist_arc = np.radians(da) * rd
        in_rad = np.clip(rd - r_a + 0.5, 0.0, 1.0) * np.clip(r_b - rd + 0.5, 0.0, 1.0)
        alpha = np.clip(half_w_px + 0.5 - dist_arc, 0.0, 1.0) * in_rad
        alpha = alpha[..., None]
        canvas[ry0:ry1, rx0:rx1] = canvas[ry0:ry1, rx0:rx1] * (1.0 - alpha) + col[None, None, :] * alpha
    del ryy, rxx, rd, ang_grid

    canvas_f16 = canvas / 255.0
    lam = Image.fromarray(np.clip(canvas + 0.5, 0, 255).astype(np.uint8))
    dib = ImageDraw.Draw(lam)

    aro_col_t = (84, 73, 62)
    aro_suave_t = (132, 120, 108)
    f_card = fuente(F_MED, 4.4 * MM_A_PX)
    r_card = rad_px + 96
    for lbl, deg in [("N", 0), ("E", 90), ("S", 180), ("O", 270)]:
        ang = math.radians(deg - 90)
        tx = cx_px + r_card * math.cos(ang)
        ty = cy_px + r_card * math.sin(ang) + 1.5 * MM_A_PX
        texto_espaciado(dib, (tx, ty), lbl, f_card, aro_col_t, 0.0, "c")

    # Bloque tipográfico clásico debajo del catalejo
    y_tit = 456.0 * MM_A_PX
    # Ornamento fino horizontal (filete con pequeño rombo central)
    oy = 434.0 * MM_A_PX
    dib.line([(cx_px - 34 * MM_A_PX, oy), (cx_px - 4 * MM_A_PX, oy)], fill=aro_suave_t, width=2)
    dib.line([(cx_px + 4 * MM_A_PX, oy), (cx_px + 34 * MM_A_PX, oy)], fill=aro_suave_t, width=2)
    dib.polygon([(cx_px, oy - 7), (cx_px + 9, oy), (cx_px, oy + 7), (cx_px - 9, oy)], fill=aro_col_t)

    texto_espaciado(dib, (cx_px, y_tit), "ISLAS CENTRALES", fuente(F_SB, 11.2 * MM_A_PX), TINTA_TEXTO, 3.2 * MM_A_PX, "c")
    texto_espaciado(
        dib,
        (cx_px, 471.0 * MM_A_PX),
        "Indefatigable  ·  James  ·  Duncan  ·  Jervis  ·  Seymour",
        fuente(F_ITA, 5.2 * MM_A_PX),
        TINTA_SEC,
        0.3 * MM_A_PX,
        "c",
    )
    texto_espaciado(
        dib,
        (cx_px, 484.0 * MM_A_PX),
        "GALÁPAGOS  ·  0° 38' S, 90° 22' O  ·  CARTA DE FITZROY, 1841",
        fuente(F_REG, 3.2 * MM_A_PX),
        TINTA_SEC,
        0.95 * MM_A_PX,
        "c",
    )

    dibujar_pie_estandar(lam, LW, LH, 36.0, 560.0)

    recortes = [
        ("01-tinta-relieve-santa-cruz", (0.58, 0.44)),
        ("02-aguada-aro-catalejo", (0.28, 0.24)),
        ("03-rotulo-santiago-sondas", (0.37, 0.29)),
    ]
    guardar_pieza("v1-catalejo-islas-centrales", canvas_f16, lam, LW, LH, recortes, "A2")


def construir_v2_columna_isabela(motor):
    """v2: Tira vertical estrecha con la cadena de 6 volcanes de Isabela (A2 vertical)."""
    LW, LH = 420.0, 594.0
    Wp, Hp = round(LW * MM_A_PX), round(LH * MM_A_PX)
    canvas = papel_algodon(Hp, Wp, PAPEL_LAMINA, semilla=202)

    # Tira vertical a la izquierda: 236 × 440 mm -> 173.3 ppp reales para 1610 × 3000 px del escaneo
    x0_mm, y0_mm = 32.0, 46.0
    w_mm, h_mm = 236.0, 440.0
    x0, y0 = round(x0_mm * MM_A_PX), round(y0_mm * MM_A_PX)
    w_px, h_px = round(w_mm * MM_A_PX), round(h_mm * MM_A_PX)

    aplicar_sombra_rect(canvas, x0, y0, x0 + w_px, y0 + h_px, offset_mm=2.4, blur_mm=3.0, fuerza=0.22)

    caja = (210.0, 3130.0, 1820.0, 6130.0)
    zona = motor.render_zona(
        caja,
        w_px,
        h_px,
        con_relieve=True,
        modo_tinta="spline",
        aguada_tierra=((226, 198, 166), 0.36),
        aguada_costa=((194, 206, 206), 0.28, 28.0),
        semilla=212,
    )
    canvas[y0:y0 + h_px, x0:x0 + w_px] = zona * 255.0

    canvas_f16 = canvas / 255.0
    lam = Image.fromarray(np.clip(canvas + 0.5, 0, 255).astype(np.uint8))
    dib = ImageDraw.Draw(lam)
    dibujar_filete_doble(dib, x0, y0, x0 + w_px, y0 + h_px, color=FILETE_COLOR, g_int=2, g_ext=3, sep=12)

    # Columna editorial limpia a la derecha (x = 286 mm .. 388 mm)
    col_x = 286.0 * MM_A_PX
    texto_espaciado(dib, (col_x, 54.0 * MM_A_PX), "GALÁPAGOS", fuente(F_REG, 3.0 * MM_A_PX), TINTA_SEC, 1.25 * MM_A_PX, "l")
    texto_espaciado(dib, (col_x, 69.0 * MM_A_PX), "ISABELA", fuente(F_SB, 11.4 * MM_A_PX), TINTA_TEXTO, 2.0 * MM_A_PX, "l")
    texto_espaciado(dib, (col_x, 79.5 * MM_A_PX), "Albemarle Island", fuente(F_ITA, 5.4 * MM_A_PX), TINTA_SEC, 0.2 * MM_A_PX, "l")

    # Filete divisor corto
    dib.line([(col_x, 86.5 * MM_A_PX), (348.0 * MM_A_PX, 86.5 * MM_A_PX)], fill=(138, 126, 114), width=2)

    nota = ("Seis volcanes de escudo en 130 km de norte a sur sobre el grabado del H.M.S. Beagle (1836).")
    f_nota = fuente(F_REG, 3.3 * MM_A_PX)
    lineas_n = partir_texto(nota, 100.0, 3.3, F_REG)
    for i, li in enumerate(lineas_n):
        texto_espaciado(dib, (col_x, (95.0 + i * 4.7) * MM_A_PX), li, f_nota, TINTA_SEC, 0.04 * MM_A_PX, "l")

    # Índice silencioso de las seis cumbres alineado casi horizontalmente con su latitud en la tira
    volcanes = [
        ("Volcán Ecuador", "790 m", 3470),
        ("Volcán Wolf", "1 707 m", 3690),
        ("Volcán Darwin", "1 326 m", 4090),
        ("Volcán Alcedo", "1 128 m", 4580),
        ("Sierra Negra", "1 124 m", 5340),
        ("Cerro Azul", "1 689 m", 5660),
    ]
    f_vnom = fuente(F_MED, 4.2 * MM_A_PX)
    f_valt = fuente(F_ITA, 3.4 * MM_A_PX)
    y_min_mm = 114.0
    for nom, alt_txt, y_scan in volcanes:
        y_frac = (y_scan - caja[1]) / (caja[3] - caja[1])
        y_mark_mm = y0_mm + y_frac * h_mm
        y_lbl_mm = max(y_min_mm, y_mark_mm)
        y_min_mm = y_lbl_mm + 20.0
        y_mark_px = y_mark_mm * MM_A_PX
        y_lbl_px = y_lbl_mm * MM_A_PX
        dib.line(
            [(x0 + w_px + 18, y_mark_px), (x0 + w_px + 42, y_mark_px), (col_x - 16, y_lbl_px - 3)],
            fill=(164, 152, 138),
            width=1,
        )
        dib.ellipse([x0 + w_px + 14, y_mark_px - 3, x0 + w_px + 20, y_mark_px + 3], fill=(138, 124, 110))
        texto_espaciado(dib, (col_x, y_lbl_px), nom, f_vnom, TINTA_TEXTO, 0.25 * MM_A_PX, "l")
        texto_espaciado(dib, (col_x, y_lbl_px + 4.7 * MM_A_PX), alt_txt, f_valt, TINTA_SEC, 0.1 * MM_A_PX, "l")

    # Referencia geográfica sobria al final de la columna derecha
    dib.line([(col_x, 464.0 * MM_A_PX), (348.0 * MM_A_PX, 464.0 * MM_A_PX)], fill=(138, 126, 114), width=2)
    texto_espaciado(dib, (col_x, 474.0 * MM_A_PX), "0° 09' N  a  1° 02' S", fuente(F_REG, 3.3 * MM_A_PX), TINTA_SEC, 0.4 * MM_A_PX, "l")
    texto_espaciado(dib, (col_x, 480.5 * MM_A_PX), "91° 25' O  ·  Escala 1:420 000 aprox.", fuente(F_ITA, 3.3 * MM_A_PX), TINTA_SEC, 0.1 * MM_A_PX, "l")

    dibujar_pie_estandar(lam, LW, LH, 32.0, 558.0)

    recortes = [
        ("01-tinta-relieve-wolf-darwin", (0.33, 0.28)),
        ("02-aguada-sierra-negra", (0.37, 0.72)),
        ("03-rotulo-albemarle-borde", (0.55, 0.62)),
    ]
    guardar_pieza("v2-columna-volcanes-isabela", canvas_f16, lam, LW, LH, recortes, "A2")


def construir_v3_gabinete_oriente(motor):
    """v3: Lámina de gabinete / atlas de colección en A2 horizontal con 3 recuadros grabados originales."""
    LW, LH = 594.0, 420.0
    Wp, Hp = round(LW * MM_A_PX), round(LH * MM_A_PX)
    canvas = papel_algodon(Hp, Wp, PAPEL_LAMINA, semilla=303)

    # Retícula asimétrica de gabinete:
    # Panel principal izquierdo: x=34..382 mm (348 mm), y=30..346 mm (316 mm)
    # Columna derecha de 3 recuadros: x=396..560 mm (164 mm), misma altura total 316 mm
    mx, my = 34.0, 30.0
    mw, mh = 348.0, 316.0
    x0, y0 = round(mx * MM_A_PX), round(my * MM_A_PX)
    w_px, h_px = round(mw * MM_A_PX), round(mh * MM_A_PX)

    aplicar_sombra_rect(canvas, x0, y0, x0 + w_px, y0 + h_px, offset_mm=2.2, blur_mm=2.8, fuerza=0.20)

    # Panel principal: Archipiélago Occidental y Central + Marchena + Rosa de los Vientos del Noroeste
    # 4035 × 3664 px -> 294.5 ppp reales en 348 × 316 mm! Cero intrusión de recuadros ajenos.
    caja_main = (150.0, 2542.0, 4185.0, 6206.0)
    zona_main = motor.render_zona(
        caja_main,
        w_px,
        h_px,
        con_relieve=True,
        modo_tinta="spline",
        aguada_costa=((166, 188, 174), 0.44, 34.0),
        semilla=311,
    )
    canvas[y0:y0 + h_px, x0:x0 + w_px] = zona_main * 255.0

    # Tres recuadros auténticos de la misma carta de FitzRoy (planos y cartela sin relieve, con su tinta reconstruida)
    rx_mm = 396.0
    rw_mm = 164.0
    # Alturas exactas que suman 316 mm: 112 + 9 + 96 + 9 + 90 = 316 mm
    recuadros = [
        # (y_mm, h_mm, caja_scan, caption)
        (my, 112.0, (1705.0, 555.0, 2655.0, 1345.0), "Cartela original · 1836"),
        (my + 121.0, 96.0, (4232.0, 3898.0, 5535.0, 4721.0), "Freshwater Bay · Chatham I."),
        (my + 226.0, 90.0, (3475.0, 6758.0, 4282.0, 7236.0), "Gardner Bay · Hood I."),
    ]
    rec_coords_px = []
    for idx, (ry_mm, rh_mm, c_scan, cap) in enumerate(recuadros):
        cx0, cy0, cx1, cy1 = c_scan
        target_ar = rw_mm / rh_mm
        cur_w, cur_h = cx1 - cx0, cy1 - cy0
        if cur_w / cur_h > target_ar:
            new_h = cur_w / target_ar
            cy_mid = 0.5 * (cy0 + cy1)
            c_scan = (cx0, cy_mid - new_h / 2, cx1, cy_mid + new_h / 2)
        else:
            new_w = cur_h * target_ar
            cx_mid = 0.5 * (cx0 + cx1)
            c_scan = (cx_mid - new_w / 2, cy0, cx_mid + new_w / 2, cy1)

        rx = round(rx_mm * MM_A_PX)
        ry = round(ry_mm * MM_A_PX)
        rw = round(rw_mm * MM_A_PX)
        rh = round(rh_mm * MM_A_PX)
        aplicar_sombra_rect(canvas, rx, ry, rx + rw, ry + rh, offset_mm=1.6, blur_mm=2.2, fuerza=0.18)
        z_in = motor.render_zona(
            c_scan,
            rw,
            rh,
            con_relieve=False,
            modo_tinta="spline",
            semilla=320 + idx,
        )
        canvas[ry:ry + rh, rx:rx + rw] = z_in * 255.0
        rec_coords_px.append((rx, ry, rw, rh, cap))

    canvas_f16 = canvas / 255.0
    lam = Image.fromarray(np.clip(canvas + 0.5, 0, 255).astype(np.uint8))
    dib = ImageDraw.Draw(lam)

    # Filetes de atlas clásico
    dibujar_filete_doble(dib, x0, y0, x0 + w_px, y0 + h_px, color=FILETE_COLOR, g_int=2, g_ext=3, sep=10)
    f_cap = fuente(F_ITA, 2.7 * MM_A_PX)
    for rx, ry, rw, rh, cap in rec_coords_px:
        dibujar_filete_doble(dib, rx, ry, rx + rw, ry + rh, color=FILETE_COLOR, g_int=2, g_ext=2, sep=8)
        texto_espaciado(dib, (rx + rw, ry + rh + 4.8 * MM_A_PX), cap, f_cap, TINTA_SEC, 0.08 * MM_A_PX, "r")

    # Título editorial de lámina de gabinete bajo el panel principal
    texto_espaciado(
        dib,
        (mx * MM_A_PX, 366.5 * MM_A_PX),
        "LÁMINA DE GABINETE  ·  GALÁPAGOS 1836",
        fuente(F_SB, 7.4 * MM_A_PX),
        TINTA_TEXTO,
        1.8 * MM_A_PX,
        "l",
    )
    texto_espaciado(
        dib,
        (mx * MM_A_PX, 376.0 * MM_A_PX),
        "Archipiélago occidental y central, rosa de los vientos y planos de bahías del H.M.S. Beagle",
        fuente(F_ITA, 4.2 * MM_A_PX),
        TINTA_SEC,
        0.15 * MM_A_PX,
        "l",
    )

    dibujar_pie_estandar(lam, LW, LH, 34.0, 396.5)

    recortes = [
        ("01-tinta-relieve-isabela-fernandina", (0.20, 0.52)),
        ("02-recuadro-freshwater-bay", (0.81, 0.48)),
        ("03-rosa-vientos-santiago", (0.35, 0.31)),
    ]
    guardar_pieza("v3-gabinete-beagle-1836", canvas_f16, lam, LW, LH, recortes, "A2")


def construir_v4_cumbre_fernandina(motor):
    """v4: Detalle muy cercano casi abstracto de Fernandina (tinta vectorial potrace + relieve 25m Blender)."""
    LW, LH = 420.0, 594.0
    Wp, Hp = round(LW * MM_A_PX), round(LH * MM_A_PX)
    # Papel marfil más limpio y frío-cálido equilibrado para dialogar con la tinta índigo-grafito
    papel_v4 = (240, 237, 230)
    canvas = papel_algodon(Hp, Wp, papel_v4, semilla=404)

    # Ventana cuadrada monumental: 344 × 344 mm centrada en la parte superior
    lado_mm = 344.0
    x0_mm = (LW - lado_mm) / 2.0
    y0_mm = 42.0
    x0, y0 = round(x0_mm * MM_A_PX), round(y0_mm * MM_A_PX)
    lado_px = round(lado_mm * MM_A_PX)

    aplicar_sombra_rect(canvas, x0, y0, x0 + lado_px, y0 + lado_px, offset_mm=2.6, blur_mm=3.4, fuerza=0.22, sombra_rgb=SOMBRA_INDIGO)

    # Fernandina entera + su rótulo NARBOROUGH I. + Canal Bolívar + borde de Volcán Darwin (1200 × 1200 px)
    # 1200 px en 344 mm -> 88.6 ppp reales, trazado vectorial potrace + relieve Blender a 2.0 px/px!
    caja = (170.0, 3980.0, 1370.0, 5180.0)
    luz_propia = "fernandina_closeup" if os.path.exists(os.path.join(WORK_DIR, "luz", "fernandina_closeup", "meta.json")) else None
    zona = motor.render_zona(
        caja,
        lado_px,
        lado_px,
        con_relieve=True,
        modo_tinta="vector",
        tinta_rgb=TINTA_INDIGO,
        sombra_rgb=SOMBRA_INDIGO,
        aguada_mar=((210, 217, 224), 0.34),
        tono_curva=(0.24, 0.87, 1.05),
        luz_propia=luz_propia,
        semilla=414,
    )
    canvas[y0:y0 + lado_px, x0:x0 + lado_px] = zona * 255.0

    canvas_f16 = canvas / 255.0
    lam = Image.fromarray(np.clip(canvas + 0.5, 0, 255).astype(np.uint8))
    dib = ImageDraw.Draw(lam)

    # Filete sobrio y fino (contemporáneo, minimalista, un solo trazo nítido)
    col_ind = (44, 53, 66)
    col_ind_s = (104, 112, 122)
    dib.rectangle([x0, y0, x0 + lado_px, y0 + lado_px], outline=col_ind, width=3)

    # Tipografía minimalista de galería debajo del cuadrado
    cx_px = Wp // 2
    texto_espaciado(dib, (cx_px, 434.0 * MM_A_PX), "FERNANDINA", fuente(F_SB, 12.0 * MM_A_PX), col_ind, 4.2 * MM_A_PX, "c")
    texto_espaciado(
        dib,
        (cx_px, 449.5 * MM_A_PX),
        "Narborough Island  ·  Volcán La Cumbre (1 476 m) y Canal Bolívar",
        fuente(F_ITA, 5.1 * MM_A_PX),
        col_ind_s,
        0.2 * MM_A_PX,
        "c",
    )
    dib.line([(cx_px - 22 * MM_A_PX, 461.0 * MM_A_PX), (cx_px + 22 * MM_A_PX, 461.0 * MM_A_PX)], fill=col_ind_s, width=2)
    texto_espaciado(
        dib,
        (cx_px, 474.0 * MM_A_PX),
        "0° 22' S, 91° 33' O  ·  ESTUDIO DE CALDERA EN GRABADO AMPLIADO",
        fuente(F_REG, 3.1 * MM_A_PX),
        col_ind_s,
        0.95 * MM_A_PX,
        "c",
    )

    dibujar_pie_estandar(lam, LW, LH, x0_mm, 558.0)

    recortes = [
        ("01-caldera-vector-relieve", (0.39, 0.34)),
        ("02-canal-bolivar-sombra", (0.64, 0.31)),
        ("03-rotulo-narborough-sondas", (0.36, 0.56)),
    ]
    guardar_pieza("v4-cumbre-fernandina-grabado", canvas_f16, lam, LW, LH, recortes, "A2")


def construir_lamina_serie(motor, spec):
    """Construye una de las 3 láminas hermanas (v5, v6, v7) con arquitectura 5:7 idéntica para colgar juntas."""
    LW, LH = 420.0, 594.0
    Wp, Hp = round(LW * MM_A_PX), round(LH * MM_A_PX)
    canvas = papel_algodon(Hp, Wp, PAPEL_SERIE, semilla=spec["semilla"])

    # Ventana vertical 5:7 clásica de exlibris/galería (250 × 350 mm), márgenes laterales generosos de 85 mm
    w_mm, h_mm = 250.0, 350.0
    x0_mm = (LW - w_mm) / 2.0
    y0_mm = 48.0
    x0, y0 = round(x0_mm * MM_A_PX), round(y0_mm * MM_A_PX)
    w_px, h_px = round(w_mm * MM_A_PX), round(h_mm * MM_A_PX)

    aplicar_sombra_rect(canvas, x0, y0, x0 + w_px, y0 + h_px, offset_mm=2.3, blur_mm=3.0, fuerza=0.20)

    zona = motor.render_zona(
        spec["caja"],
        w_px,
        h_px,
        con_relieve=True,
        modo_tinta=spec.get("modo_tinta", "spline"),
        aguada_mar=spec["aguada_mar"],
        aguada_costa=spec.get("aguada_costa"),
        aguada_tierra=spec.get("aguada_tierra"),
        semilla=spec["semilla"] + 10,
    )
    canvas[y0:y0 + h_px, x0:x0 + w_px] = zona * 255.0

    canvas_f16 = canvas / 255.0
    lam = Image.fromarray(np.clip(canvas + 0.5, 0, 255).astype(np.uint8))
    dib = ImageDraw.Draw(lam)

    # Doble filete con el acento mineral de cada lámina hermana en el filete interior
    acento = spec["acento_rgb"]
    dib.rectangle([x0, y0, x0 + w_px, y0 + h_px], outline=acento, width=4)
    dib.rectangle([x0 - 15, y0 - 15, x0 + w_px + 15, y0 + h_px + 15], outline=FILETE_COLOR, width=2)

    cx_px = Wp // 2
    # Encabezado discreto de serie sobre el cuadro
    texto_espaciado(
        dib,
        (cx_px, 35.0 * MM_A_PX),
        f"ARCHIPIÉLAGO DE GALÁPAGOS  ·  {spec['num_serie']}",
        fuente(F_REG, 3.0 * MM_A_PX),
        TINTA_SEC,
        1.15 * MM_A_PX,
        "c",
    )

    # Pequeña barra de color mineral (marca de serie discreta, 18 × 1,3 mm)
    bar_w = round(18.0 * MM_A_PX)
    bar_h = round(1.3 * MM_A_PX)
    bar_y = round(430.0 * MM_A_PX)
    dib.rectangle([cx_px - bar_w // 2, bar_y, cx_px + bar_w // 2, bar_y + bar_h], fill=acento)

    texto_espaciado(dib, (cx_px, 454.0 * MM_A_PX), spec["titulo"], fuente(F_SB, 10.6 * MM_A_PX), TINTA_TEXTO, 2.8 * MM_A_PX, "c")
    texto_espaciado(dib, (cx_px, 469.0 * MM_A_PX), spec["subtitulo"], fuente(F_ITA, 5.0 * MM_A_PX), TINTA_SEC, 0.25 * MM_A_PX, "c")
    texto_espaciado(dib, (cx_px, 483.0 * MM_A_PX), spec["coords"], fuente(F_REG, 3.2 * MM_A_PX), TINTA_SEC, 0.9 * MM_A_PX, "c")

    dibujar_pie_estandar(lam, LW, LH, 42.0, 558.0)
    guardar_pieza(spec["id"], canvas_f16, lam, LW, LH, spec["recortes"], "A2")


SERIE_SPECS = [
    {
        "id": "v5-serie-1-isabela-fernandina",
        "num_serie": "LÁMINA I DE III",
        "titulo": "PONIENTE",
        "subtitulo": "Isabela (Albemarle I.)  ·  Fernandina (Narborough I.)",
        "coords": "0° 30' S, 91° 10' O  ·  AGUADA SIENA VOLCÁNICA",
        "caja": (120.0, 3130.0, 2260.0, 6126.0),      # 2140 × 2996 px (exacto 5:7) -> 217.4 ppp reales
        "aguada_mar": ((228, 210, 186), 0.44),
        "aguada_costa": ((208, 174, 140), 0.32, 32.0),
        "acento_rgb": (152, 98, 66),
        "semilla": 501,
        "recortes": [
            ("01-tinta-relieve-alcedo", (0.53, 0.36)),
            ("02-aguada-canal-bolivar", (0.37, 0.35)),
            ("03-rotulo-albemarle", (0.50, 0.51)),
        ],
    },
    {
        "id": "v6-serie-2-santa-cruz-santiago",
        "num_serie": "LÁMINA II DE III",
        "titulo": "CENTRO",
        "subtitulo": "Santa Cruz (Indefatigable I.)  ·  Santiago (James I.)",
        "coords": "0° 32' S, 90° 25' O  ·  AGUADA VERDE SALVIA",
        "caja": (1940.0, 3320.0, 4040.0, 6260.0),     # 2100 × 2940 px (exacto 5:7) -> 213.4 ppp reales
        "aguada_mar": ((205, 219, 206), 0.46),
        "aguada_costa": ((156, 184, 162), 0.34, 32.0),
        "acento_rgb": (86, 118, 94),
        "semilla": 601,
        "recortes": [
            ("01-tinta-relieve-santa-cruz", (0.55, 0.41)),
            ("02-aguada-santiago", (0.35, 0.27)),
            ("03-rotulo-indefatigable-barrington", (0.62, 0.55)),
        ],
    },
    {
        "id": "v7-serie-3-san-cristobal-espanola",
        "num_serie": "LÁMINA III DE III",
        "titulo": "ORIENTE",
        "subtitulo": "San Cristóbal (Chatham I.)  ·  Española (Hood I.)",
        "coords": "1° 02' S, 89° 35' O  ·  AGUADA AZUL PIZARRA",
        "caja": (4355.0, 5130.0, 5655.0, 6950.0),     # 1300 × 1820 px (exacto 5:7) -> 132.1 ppp reales
        "modo_tinta": "vector",
        "aguada_mar": ((196, 212, 222), 0.48),
        "aguada_costa": ((142, 169, 188), 0.34, 32.0),
        "acento_rgb": (64, 96, 120),
        "semilla": 701,
        "recortes": [
            ("01-tinta-relieve-chatham", (0.62, 0.24)),
            ("02-aguada-mar-oriente", (0.42, 0.36)),
            ("03-rotulo-hood-espanola", (0.43, 0.58)),
        ],
    },
]


def montar_hoja_de_contacto(nombres):
    """Monta hoja-de-contacto.png (2000 px de ancho) con todas las láminas y el tríptico alineado."""
    W = 2000
    pad = 48
    fondo = (244, 241, 235)
    f_tit = fuente(F_SB, 46)
    f_sub = fuente(F_ITA, 24)
    f_cap = fuente(F_MED, 21)
    f_det = fuente(F_REG, 17)

    # Cargar miniaturas disponibles
    items = []
    etiquetas = {
        "v1-catalejo-islas-centrales": ("v1 · Catalejo — Islas Centrales", "A2 vertical · 178 ppp reales · ocular circular + aguada pizarra"),
        "v2-columna-volcanes-isabela": ("v2 · Columna — Volcanes de Isabela", "A2 vertical · 173 ppp reales · tira vertical + índice de cumbres"),
        "v3-gabinete-beagle-1836": ("v3 · Gabinete — Archipiélago y Bahías", "A2 horizontal · 295 ppp reales · 3 recuadros grabados de 1841"),
        "v4-cumbre-fernandina-grabado": ("v4 · Detalle — Caldera de Fernandina", "A2 vertical · tinta vectorial potrace + relieve 25 m índigo"),
        "v5-serie-1-isabela-fernandina": ("v5 · Serie I/III — Poniente", "A2 vertical · 217 ppp reales · aguada siena volcánica"),
        "v6-serie-2-santa-cruz-santiago": ("v6 · Serie II/III — Centro", "A2 vertical · 213 ppp reales · aguada verde salvia"),
        "v7-serie-3-san-cristobal-espanola": ("v7 · Serie III/III — Oriente", "A2 vertical · 132 ppp reales (vector) · aguada azul pizarra"),
    }
    for n in nombres:
        p = os.path.join(ENTREGA_DIR, f"{n}.png")
        if os.path.exists(p):
            items.append((n, Image.open(p).convert("RGB"), *etiquetas[n]))

    # Fila 1: v1, v2, v4 (tres verticales independientes)
    # Fila 2: v3 (horizontal ancha, destacada)
    # Fila 3: v5, v6, v7 (la serie hermana de 3 colgada junta!)
    by_id = {x[0]: x for x in items}
    filas = [
        [by_id[k] for k in ("v1-catalejo-islas-centrales", "v2-columna-volcanes-isabela", "v4-cumbre-fernandina-grabado") if k in by_id],
        [by_id[k] for k in ("v3-gabinete-beagle-1836",) if k in by_id],
        [by_id[k] for k in ("v5-serie-1-isabela-fernandina", "v6-serie-2-santa-cruz-santiago", "v7-serie-3-san-cristobal-espanola") if k in by_id],
    ]
    filas = [fl for fl in filas if fl]

    y_cur = 155
    gap = 36
    row_blocks = []
    for r_idx, fl in enumerate(filas):
        n_col = len(fl)
        if n_col == 1:
            cell_w = 1280
            x_start = (W - cell_w) // 2
        else:
            cell_w = (W - 2 * pad - (n_col - 1) * gap) // n_col
            x_start = pad
        max_h = 0
        resized = []
        for idx, (nid, im, tit, det) in enumerate(fl):
            th = round(cell_w * im.height / im.width)
            if th > 860:
                th = 860
                tw = round(th * im.width / im.height)
            else:
                tw = cell_w
            resized.append((x_start + idx * (cell_w + gap) + (cell_w - tw) // 2, im.resize((tw, th), Image.LANCZOS), tit, det))
            max_h = max(max_h, th)
        header_extra = 48 if r_idx == 2 else 0
        row_blocks.append((y_cur + header_extra, max_h, resized, r_idx == 2))
        y_cur += header_extra + max_h + 92

    H = y_cur + 36
    hoja = Image.new("RGB", (W, H), fondo)
    dib = ImageDraw.Draw(hoja)

    texto_espaciado(dib, (W // 2, 74), "ART GALÁPAGOS  ·  COMPOSICIONES SOBRE FITZROY (1841)", f_tit, TINTA_TEXTO, 2.2, "c")
    texto_espaciado(
        dib,
        (W // 2, 110),
        "Siete láminas A2 (300 ppp) con encuadres, formatos y arquitecturas de lámina distintas · relieve físico sobre carta histórica",
        f_sub,
        TINTA_SEC,
        0.4,
        "c",
    )
    dib.line([(pad, 130), (W - pad, 130)], fill=(180, 172, 160), width=1)

    for y_row, max_h, resized, es_serie in row_blocks:
        if es_serie:
            dib.line([(pad, y_row - 36), (W - pad, y_row - 36)], fill=(195, 187, 176), width=1)
            texto_espaciado(
                dib,
                (W // 2, y_row - 12),
                "SERIE HERMANADA PARA COLGAR EN TRÍPTICO  ·  MISMO MARGEN, MISMO PIE, TRES AGUADAS MINERALES",
                fuente(F_MED, 19),
                TINTA_SEC,
                1.6,
                "c",
            )
        for x, im, tit, det in resized:
            # Sombra ligera de ficha
            dib.rectangle([x + 5, y_row + 5, x + im.width + 5, y_row + im.height + 5], fill=(214, 209, 200))
            hoja.paste(im, (x, y_row))
            dib.rectangle([x, y_row, x + im.width, y_row + im.height], outline=(170, 162, 150), width=1)
            cx = x + im.width // 2
            texto_espaciado(dib, (cx, y_row + im.height + 28), tit, f_cap, TINTA_TEXTO, 0.3, "c")
            texto_espaciado(dib, (cx, y_row + im.height + 51), det, f_det, TINTA_SEC, 0.1, "c")

    out = os.path.join(ENTREGA_DIR, "hoja-de-contacto.png")
    hoja.save(out, optimize=True)
    print("OK hoja de contacto:", out, hoja.size, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--solo", default=None, help="v1,v2,v3,v4,v5,v6,v7 o contacto")
    ap.add_argument("--todas", action="store_true")
    a = ap.parse_args()

    claves = ["v1", "v2", "v3", "v4", "v5", "v6", "v7", "contacto"] if a.todas else (a.solo.split(",") if a.solo else ["v1"])
    todos_nombres = [
        "v1-catalejo-islas-centrales",
        "v2-columna-volcanes-isabela",
        "v3-gabinete-beagle-1836",
        "v4-cumbre-fernandina-grabado",
        "v5-serie-1-isabela-fernandina",
        "v6-serie-2-santa-cruz-santiago",
        "v7-serie-3-san-cristobal-espanola",
    ]

    necesita_motor = any(k != "contacto" for k in claves)
    motor = MotorFitzRoy() if necesita_motor else None

    if "v1" in claves:
        construir_v1_catalejo(motor)
    if "v2" in claves:
        construir_v2_columna_isabela(motor)
    if "v3" in claves:
        construir_v3_gabinete_oriente(motor)
    if "v4" in claves:
        construir_v4_cumbre_fernandina(motor)
    for key, spec in zip(("v5", "v6", "v7"), SERIE_SPECS):
        if key in claves:
            construir_lamina_serie(motor, spec)
    if "contacto" in claves:
        montar_hoja_de_contacto(todos_nombres)


if __name__ == "__main__":
    main()
