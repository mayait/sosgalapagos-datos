# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Carta de 1953 en tinta de época · paso 3: másteres A0, vistas, recortes y comparaciones.

Cada lámina se estampa por teselas a su tamaño real (A0 a 300 ppp) y se guarda en TIFF sin pérdida y
JPEG de calidad 95; la vista de 2000 px es ese mismo máster reducido 1:7.

  entera   A0 vertical: la carta general completa, con su marco.
  cercana  A0 horizontal: las islas y la rosa de los vientos a 1,56 veces el tamaño de la entera; el título
           impreso (escudo, rótulo y advertencias) pasa a la columna de la derecha, sin tocar el mapa.

Cada una sale con el papel levantado; con `--plana`, solo la tinta.

Uso: python -I 03_laminas.py --salida DIR [--plana] [entera] [cercana] [recortes] [comparaciones]
"""
import argparse
import importlib.util
import io
import os
import subprocess
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image, ImageCms, ImageDraw, ImageFont
from scipy import ndimage as ndi

AQUI = os.path.dirname(os.path.abspath(__file__))


def modulo(ruta):
    e = importlib.util.spec_from_file_location("m_" + os.path.basename(ruta)[:2], ruta)
    m = importlib.util.module_from_spec(e)
    e.loader.exec_module(m)
    return m


T = modulo(os.path.join(AQUI, "02_tinta.py"))
W = T.W
R = 7                                                     # reducción de la vista
A0 = (9933, 14043)
MM = 300 / 25.4
TINTA, TINTA2 = (50, 44, 39), (104, 95, 84)
CARTA = (354, 378, 9176, 10813)                           # la carta general, por fuera de su marco grueso
ESC_ENTERA = 1.051                                        # px de A0 por px de escaneo (carta de 785 mm)
CERCA = (1720, 3240, 8060, 8740)
ESC_CERCA = 1.64
TITULO = (6330, 530, 8800, 2610)                          # escudo, título y notas en el escaneo
RECORTES = {                                              # esquina en el escaneo; 1500 × 1000 px al 100 % del A0
    "isabela-fernandina": (2000, 5400), "santa-cruz": (4400, 5900), "san-cristobal": (6500, 6350)}
PIE = ["Carta n.º 1375 del Almirantazgo británico, «Archipiélago de Colón (Galapagos Islands)»,",
       "Londres, 1953, con correcciones hasta 1979. Escaneo: Wikimedia Commons, dominio público.",
       "Relieve dibujado por Art Galápagos. Produced using Copernicus WorldDEM-30 © DLR e.V. 2010–2014",
       "and © Airbus Defence and Space GmbH 2014–2018 provided under COPERNICUS by the European Union",
       "and ESA; all rights reserved. Carta histórica: no sirve para navegar."]


def zona(lam, xy, caja, esc, levantado):
    """Estampa una zona de la carta sobre la lámina, por teselas, a tamaño real. Devuelve su tamaño."""
    x0, y0, x1, y1 = caja
    w, h = int((x1 - x0) * esc), int((y1 - y0) * esc)
    p = 1400
    T.estampa(x0, y0, 64, 64, esc, levantado)              # deja cargados el escaneo, el grano y el achurado

    def tesela(ij):
        i, j = ij
        return ij, Image.fromarray(T.estampa(x0 + i / esc, y0 + j / esc, min(p, w - i), min(p, h - j), esc, levantado))

    with ThreadPoolExecutor(4) as ex:
        for (i, j), t in ex.map(tesela, [(i, j) for j in range(0, h, p) for i in range(0, w, p)]):
            lam.paste(t, (xy[0] + i, xy[1] + j))
    return w, h


def papel_franjas(w, h, semilla=5):
    """Papel del margen, por franjas (0–255 en coma flotante): el color del papel de la carta, con nubes
    y fibra como las suyas."""
    img = T.datos()["img"]
    base = np.median(np.asarray(img.crop((1300, 700, 8700, 10300)).reduce(16), np.float32), (0, 1)) * T.PAPEL
    rng = np.random.default_rng(semilla)
    a, b = w // 35, h // 35
    n = lambda s: (lambda v: v / v.std())(ndi.gaussian_filter(rng.standard_normal((b, a)), s))
    nube, amarillo = 0.006 * n(a / 12) + 0.004 * n(a / 50), 0.010 * n(a / 9)
    f = np.stack([1 + nube, 1 + nube - 0.3 * amarillo, 1 + nube - amarillo], -1) * base
    capas = [Image.fromarray(f[..., k].astype(np.float32)).resize((w, h), Image.BICUBIC) for k in range(3)]
    for j in range(0, h, 1000):
        m = min(1000, h - j)
        t = np.stack([np.asarray(c.crop((0, j, w, j + m))) for c in capas], -1)
        t *= 1 + 0.010 * T.ruido(j, 0, m, w, 11, ((0.7, 1.0), (2.2, 0.8), (7.0, 0.6)))[..., None]
        yield j, t


def papel(w, h, semilla=5):
    lam = Image.new("RGB", (w, h))
    for j, t in papel_franjas(w, h, semilla):
        lam.paste(Image.fromarray(np.clip(t + 0.5, 0, 255).astype(np.uint8)), (0, j))
    return lam


def multiplica(lam, capa, xy):
    """Imprime `capa` (RGB, blanco = nada) sobre la lámina."""
    x, y = xy
    caja = (x, y, x + capa.width, y + capa.height)
    a = np.asarray(lam.crop(caja), np.float32) * np.asarray(capa, np.float32) / 255
    lam.paste(Image.fromarray(a.astype(np.uint8)), (x, y))


def emblema(alto):
    png = subprocess.run(["rsvg-convert", "-h", str(alto), os.path.join(W, "emblema-art-galapagos.svg")],
                         capture_output=True, check=True).stdout
    e = Image.open(io.BytesIO(png)).convert("RGBA")
    b = Image.new("RGBA", e.size, "white")
    return Image.alpha_composite(b, e).convert("RGB")


def titulo_impreso(esc):
    """El título de 1953, tal cual: solo la tinta, dividida entre el papel que tiene debajo."""
    c = T.datos()["img"].crop(TITULO)
    a = np.asarray(c, np.float32)
    fondo = np.stack([ndi.gaussian_filter(ndi.grey_closing(a[..., k], size=(41, 41)), 12) for k in range(3)], -1)
    t = np.clip(a / fondo, 0, 1)
    n = np.clip((0.80 - t.min(2)) / 0.45, 0, 1)
    t = np.clip((t - 0.02) / 0.94, 0, 1) * (1 - 0.34 * n)[..., None]
    # Solo pasa la tinta negra: ni el sello rojo ni las manchas. Fuera, las sondas vecinas.
    g = t.min(2, keepdims=True)
    color = np.clip((t.max(2) - t.min(2) - 0.10) / 0.12, 0, 1)
    t = 1 - (1 - g) * (np.clip((0.90 - g) / 0.12, 0, 1) * (1 - color[..., None]))
    t = np.repeat(t, 3, 2)
    t[1850:, :770] = 1
    t[1960:, :795] = 1
    t[1215:, 1720:] = 1
    t[:480, :1000] = t[:480, 1480:] = 1                     # junto al escudo no hay más que motas
    im = Image.fromarray((t * 255).astype(np.uint8))
    return im.resize((round(im.width * esc), round(im.height * esc)), Image.LANCZOS)


def letra(nombre, mm):
    return ImageFont.truetype(os.path.join(W, "fuentes", f"CormorantGaramond-{nombre}.ttf"), mm * MM)


def pie(lam, x, y, ancla="la", lineas=PIE, cuerpo=3.2):
    d = ImageDraw.Draw(lam)
    for i, s in enumerate(lineas):
        d.text((x, y + i * cuerpo * 1.45 * MM), s, font=letra("Medium", cuerpo), fill=TINTA2, anchor=ancla, features=["lnum"])


def guarda(lam, dir_, nombre):
    """Máster (TIFF sin pérdida y JPEG de calidad 95, sRGB, 300 ppp) y vista de 2000 px."""
    icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    m = os.path.join(dir_, "masteres")
    os.makedirs(m, exist_ok=True)
    lam.save(os.path.join(m, nombre + "_A0_300ppp.tif"), compression="tiff_lzw", dpi=(300, 300), icc_profile=icc)
    lam.save(os.path.join(m, nombre + "_A0_300ppp.jpg"), quality=95, subsampling=0, dpi=(300, 300), icc_profile=icc)
    lam.reduce(R).save(os.path.join(dir_, nombre + "_vista-2000px.png"))
    print(nombre, lam.size, flush=True)


def entera(dir_, lev):
    w, h = A0
    lam = papel(w, h)
    cw = int((CARTA[2] - CARTA[0]) * ESC_ENTERA)
    x, y = (w - cw) // 2, 92 * R
    cw, ch = zona(lam, (x, y), CARTA, ESC_ENTERA, lev)
    yb = y + ch
    e = emblema(190 * R)
    ye = yb + (h - yb - e.height) // 2 - 8 * R
    multiplica(lam, e, (x + cw - e.width, ye))
    ImageDraw.Draw(lam).text(
        (x, ye + 40 * R), "La carta de 1953, con las islas " + ("levantadas del papel" if lev else "achuradas"),
        font=letra("Italic", 9), fill=TINTA, anchor="ls", features=["lnum"])
    pie(lam, x, ye + 78 * R, cuerpo=3.8)
    guarda(lam, dir_, f"{'10' if lev else '12'}-lamina-entera-{'levantada' if lev else 'plana'}")


def cercana(dir_, lev):
    w, h = A0[1], A0[0]
    lam = papel(w, h, 6)
    ch = int((CERCA[3] - CERCA[1]) * ESC_CERCA)
    x = y = (h - ch) // 2
    cw, ch = zona(lam, (x, y), CERCA, ESC_CERCA, lev)
    d = ImageDraw.Draw(lam)
    d.rectangle([x - 4, y - 4, x + cw + 3, y + ch + 3], outline=TINTA, width=5)
    d.rectangle([x - 60, y - 60, x + cw + 59, y + ch + 59], outline=TINTA, width=20)
    xc = (x + cw + 60 + w) // 2
    t = titulo_impreso(1.05)
    multiplica(lam, t, (xc - t.width // 2, y + 10 * R))
    e = emblema(150 * R)
    lineas = ["Carta n.º 1375 del Almirantazgo británico, Londres, 1953:",
              "detalle. El título se ha llevado al margen.",
              "Escaneo: Wikimedia Commons, dominio público.",
              "Relieve dibujado por Art Galápagos. Produced using Copernicus",
              "WorldDEM-30 © DLR e.V. 2010–2014 and © Airbus Defence and Space",
              "GmbH 2014–2018 provided under COPERNICUS by the European",
              "Union and ESA; all rights reserved.",
              "Carta histórica: no sirve para navegar."]
    yp = y + ch - round(len(lineas) * 3.1 * 1.45 * MM)
    multiplica(lam, e, (xc - e.width // 2, yp - e.height - 30 * R))
    pie(lam, xc, yp, "ma", lineas, 3.1)
    guarda(lam, dir_, f"{'11' if lev else '13'}-encuadre-cercano-{'levantado' if lev else 'plano'}")


def recortes(dir_, lev):
    v = "levantado" if lev else "plano"
    for k, (n, (x, y)) in enumerate(RECORTES.items(), start=20 if lev else 30):
        Image.fromarray(T.estampa(x, y, 1500, 1000, ESC_ENTERA, lev)).save(
            os.path.join(dir_, f"{k}-recorte-100-{n}-{v}.png"))
    Image.fromarray(T.estampa(2120, 4900, 1500, 1000, ESC_CERCA, lev)).save(
        os.path.join(dir_, f"{23 if lev else 33}-recorte-100-encuadre-cercano-{v}.png"))
    print("recortes", v, flush=True)


def comparaciones(dir_, lev, fitz=None):
    """A la misma escala: vista previa anterior (recalculada) | esta versión | FitzRoy. Y plana | levantada."""
    C = modulo(os.path.join(T.RAIZ, "laminas", "hoja-antigua-relieve", "03_componer.py"))
    previa = C.carta_con_relieve("1953", C.PIEZAS["1953"], 0.7, 0.45)
    f = ImageFont.truetype(os.path.join(W, "fuentes", "CormorantGaramond-SemiBold.ttf"), 40)

    def hoja(nombre, columnas):
        h = Image.new("RGB", (1530 * len(columnas) - 30, 1070), (243, 241, 236))
        d = ImageDraw.Draw(h)
        for i, (im, s) in enumerate(columnas):
            h.paste(im, (i * 1530, 70))
            d.text((i * 1530 + 10, 50), s + " · 100 % del A0", font=f, fill=TINTA, anchor="ls", features=["lnum"])
        h.save(os.path.join(dir_, nombre))

    for k, (n, (x, y)) in enumerate(RECORTES.items()):
        caja = (x - CARTA[0], y - CARTA[1], x - CARTA[0] + 1500 / ESC_ENTERA, y - CARTA[1] + 1000 / ESC_ENTERA)
        a = previa.resize((1500, 1000), Image.BICUBIC, box=caja)
        lv = Image.open(os.path.join(dir_, f"{20 + k}-recorte-100-{n}-levantado.png"))
        pl = Image.open(os.path.join(dir_, f"{30 + k}-recorte-100-{n}-plano.png"))
        q, isla = {"isabela-fernandina": ("cumbre-santa-cruz", "cumbre de Santa Cruz"),
                   "santa-cruz": ("ladera-santa-cruz", "ladera de Santa Cruz"),
                   "san-cristobal": ("chatham", "San Cristóbal")}[n]
        c = Image.open(os.path.join(fitz, f"08-comparacion-{q}-100.png")).convert("RGB")
        c = c.crop((c.width - 1800, c.height - 1200, c.width, c.height)).crop((150, 100, 1650, 1100))
        hoja(f"{40 + k}-comparacion-{n}.png",
             [(a, "Vista previa anterior"), (lv, "Tinta de época, papel levantado"), (c, f"FitzRoy 1841, {isla}")])
        hoja(f"{50 + k}-plano-y-levantado-{n}.png", [(pl, "Solo tinta"), (lv, "Papel levantado")])
    print("comparaciones", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("que", nargs="*", default=["recortes", "entera", "cercana"])
    ap.add_argument("--salida", required=True)
    ap.add_argument("--plana", action="store_true", help="sin la luz del papel gofrado")
    ap.add_argument("--fitzroy", default=os.path.expanduser(
        "~/.orca/bots/sosgalapagos/entregas/hoja-antigua-relieve/avances"))
    a = ap.parse_args()
    os.makedirs(a.salida, exist_ok=True)
    for q in a.que:
        if q == "comparaciones":
            comparaciones(a.salida, True, a.fitzroy)
        else:
            {"entera": entera, "cercana": cercana, "recortes": recortes}[q](a.salida, not a.plana)
