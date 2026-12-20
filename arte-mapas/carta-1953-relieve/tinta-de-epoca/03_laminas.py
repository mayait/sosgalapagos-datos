# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Carta de 1953 en tinta de época · paso 3: vistas de las láminas, recortes y comparaciones.

Todo se estampa a la escala real de un A0 a 300 ppp, por teselas, y las vistas se reducen después
1:7: así la vista enseña el grano que de verdad llevará la lámina, sin guardar nada a tamaño completo.

  entera   A0 vertical: la carta general completa, con su marco.
  cercana  A0 horizontal: las islas y la rosa de los vientos a 1,56 veces el tamaño de la entera; el título
           impreso (escudo, rótulo y advertencias) pasa a la columna de la derecha, sin tocar el mapa.

Uso: python -I 03_laminas.py --salida DIR [entera] [cercana] [recortes] [comparaciones]
"""
import argparse
import importlib.util
import os
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFont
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
       "Londres, 1953. Escaneo: Wikimedia Commons, dominio público.",
       "Relieve dibujado por Art Galápagos. Produced using Copernicus WorldDEM-30 © DLR e.V. 2010–2014",
       "and © Airbus Defence and Space GmbH 2014–2018 provided under COPERNICUS by the European Union",
       "and ESA; all rights reserved. Carta histórica: no sirve para navegar."]


def zona(caja, esc):
    """Vista reducida 1:R de una zona de la carta, estampada a escala real por teselas."""
    x0, y0, x1, y1 = caja
    w, h = int((x1 - x0) * esc) // R, int((y1 - y0) * esc) // R
    out = np.empty((h, w, 3), np.uint8)
    p = 200                                               # px de vista por tesela
    for j in range(0, h, p):
        for i in range(0, w, p):
            a, b = min(p, w - i), min(p, h - j)
            t = T.estampa(x0 + i * R / esc, y0 + j * R / esc, a * R, b * R, esc).astype(np.float32)
            out[j:j + b, i:i + a] = t.reshape(b, R, a, R, 3).mean((1, 3)) + 0.5
    return Image.fromarray(out)


def papel(w, h, semilla=5):
    """Papel del margen: el color del papel de la carta, con nubes y fibra como las suyas."""
    img = T.datos()["img"]
    base = np.median(np.asarray(img.crop((1300, 700, 8700, 10300)).reduce(16), np.float32), (0, 1)) * T.PAPEL
    rng = np.random.default_rng(semilla)
    n = lambda s: (lambda a: a / a.std())(ndi.gaussian_filter(rng.standard_normal((h, w)), s))
    nube = 0.006 * n(w / 12) + 0.004 * n(w / 50) + 0.003 * n(0.7)
    amarillo = 0.010 * n(w / 9)
    f = np.stack([1 + nube, 1 + nube - 0.3 * amarillo, 1 + nube - amarillo], -1)
    return Image.fromarray(np.clip(base * f, 0, 255).astype(np.uint8))


def multiplica(lam, capa, xy):
    """Imprime `capa` (RGB, blanco = nada) sobre la lámina."""
    x, y = xy
    caja = (x, y, x + capa.width, y + capa.height)
    a = np.asarray(lam.crop(caja), np.float32) * np.asarray(capa, np.float32) / 255
    lam.paste(Image.fromarray(a.astype(np.uint8)), (x, y))


def emblema(alto):
    png = subprocess.run(["rsvg-convert", "-h", str(alto), os.path.join(W, "emblema-art-galapagos.svg")],
                         capture_output=True, check=True).stdout
    import io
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
    t[1180:, 1720:] = 1
    t[:480, :1000] = t[:480, 1480:] = 1                     # junto al escudo no hay más que motas
    im = Image.fromarray((t * 255).astype(np.uint8))
    return im.resize((round(im.width * esc / R), round(im.height * esc / R)), Image.LANCZOS)


def letra(nombre, mm):
    return ImageFont.truetype(os.path.join(W, "fuentes", f"CormorantGaramond-{nombre}.ttf"), mm * MM / R)


def pie(lam, x, y, ancla="la", lineas=PIE, cuerpo=3.2):
    d = ImageDraw.Draw(lam)
    for i, s in enumerate(lineas):
        d.text((x, y + i * cuerpo * 1.45 * MM / R), s, font=letra("Medium", cuerpo), fill=TINTA2, anchor=ancla, features=["lnum"])


def entera(dir_):
    w, h = A0[0] // R, A0[1] // R
    lam = papel(w, h)
    c = zona(CARTA, ESC_ENTERA)
    x, y = (w - c.width) // 2, 92
    lam.paste(c, (x, y))
    yb = y + c.height
    e = emblema(190)
    ye = yb + (h - yb - e.height) // 2 - 8
    multiplica(lam, e, (x + c.width - e.width, ye))
    d = ImageDraw.Draw(lam)
    d.text((x, ye + 40), "La carta de 1953, con el relieve dibujado a lápiz litográfico", font=letra("Italic", 9),
           fill=TINTA, anchor="ls", features=["lnum"])
    pie(lam, x, ye + 78, cuerpo=3.8)
    lam.save(os.path.join(dir_, "01-lamina-entera.png"))
    print("entera", lam.size)


def cercana(dir_):
    w, h = A0[1] // R, A0[0] // R
    lam = papel(w, h, 6)
    c = zona(CERCA, ESC_CERCA)
    x = y = (h - c.height) // 2
    lam.paste(c, (x, y))
    d = ImageDraw.Draw(lam)
    d.rectangle([x - 1, y - 1, x + c.width, y + c.height], outline=TINTA, width=1)
    d.rectangle([x - 8, y - 8, x + c.width + 7, y + c.height + 7], outline=TINTA, width=3)
    xa = x + c.width + 8
    t = titulo_impreso(1.05)
    xc = (xa + w) // 2
    multiplica(lam, t, (xc - t.width // 2, y + 10))
    e = emblema(150)
    n = 8
    yp = y + c.height - round(n * 3.1 * 1.45 * MM / R)
    multiplica(lam, e, (xc - e.width // 2, yp - e.height - 30))
    lineas = ["Carta n.º 1375 del Almirantazgo británico, Londres, 1953:",
              "detalle. El título se ha llevado al margen.",
              "Escaneo: Wikimedia Commons, dominio público.",
              "Relieve dibujado por Art Galápagos. Produced using Copernicus",
              "WorldDEM-30 © DLR e.V. 2010–2014 and © Airbus Defence and Space",
              "GmbH 2014–2018 provided under COPERNICUS by the European",
              "Union and ESA; all rights reserved.",
              "Carta histórica: no sirve para navegar."]
    pie(lam, xc, yp, "ma", lineas, 3.1)
    lam.save(os.path.join(dir_, "02-encuadre-cercano.png"))
    print("cercana", lam.size)


def recortes(dir_):
    for k, (n, (x, y)) in enumerate(RECORTES.items(), start=3):
        Image.fromarray(T.estampa(x, y, 1500, 1000, ESC_ENTERA)).save(os.path.join(dir_, f"{k:02d}-recorte-100-{n}.png"))
    Image.fromarray(T.estampa(2120, 4900, 1500, 1000, ESC_CERCA)).save(
        os.path.join(dir_, "06-recorte-100-encuadre-cercano.png"))
    print("recortes")


def comparaciones(dir_, fitz):
    """Vista previa anterior (recalculada a la misma escala) | esta versión | FitzRoy."""
    C = modulo(os.path.join(T.RAIZ, "laminas", "hoja-antigua-relieve", "03_componer.py"))
    previa = C.carta_con_relieve("1953", C.PIEZAS["1953"], 0.7, 0.45)
    f = ImageFont.truetype(os.path.join(W, "fuentes", "CormorantGaramond-SemiBold.ttf"), 40)
    for k, (n, (x, y)) in enumerate(RECORTES.items(), start=3):
        caja = (x - CARTA[0], y - CARTA[1], x - CARTA[0] + 1500 / ESC_ENTERA, y - CARTA[1] + 1000 / ESC_ENTERA)
        a = previa.resize((1500, 1000), Image.BICUBIC, box=caja)
        b = Image.open(os.path.join(dir_, f"{k:02d}-recorte-100-{n}.png"))
        q = {"isabela-fernandina": "cumbre-santa-cruz", "santa-cruz": "ladera-santa-cruz", "san-cristobal": "chatham"}[n]
        c = Image.open(os.path.join(fitz, f"08-comparacion-{q}-100.png")).convert("RGB")
        c = c.crop((c.width - 1800, c.height - 1200, c.width, c.height)).crop((150, 100, 1650, 1100))
        hoja = Image.new("RGB", (4560, 1070), (243, 241, 236))
        d = ImageDraw.Draw(hoja)
        for i, (im, s) in enumerate([(a, "Vista previa anterior · 100 % del A0"), (b, "Tinta de época · 100 % del A0"),
                                     (c, "FitzRoy 1841, la que le gusta a Julián · 100 % del A0")]):
            hoja.paste(im, (i * 1530, 70))
            d.text((i * 1530 + 10, 50), s, font=f, fill=TINTA, anchor="ls", features=["lnum"])
        hoja.save(os.path.join(dir_, f"{k + 4:02d}-comparacion-{n}.png"))
    print("comparaciones")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("que", nargs="*", default=["recortes", "comparaciones", "entera", "cercana"])
    ap.add_argument("--salida", required=True)
    ap.add_argument("--fitzroy", default=os.path.expanduser(
        "~/.orca/bots/sosgalapagos/entregas/hoja-antigua-relieve/avances"))
    a = ap.parse_args()
    os.makedirs(a.salida, exist_ok=True)
    for q in a.que:
        {"entera": entera, "cercana": cercana, "recortes": recortes}.get(q, lambda d: comparaciones(d, a.fitzroy))(a.salida)
