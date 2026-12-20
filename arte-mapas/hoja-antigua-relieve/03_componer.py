# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Hoja antigua con relieve · paso 3: la luz por la carta, el fondo y el pie.

Mezcla los dos pases de Blender (paso 2), les da la curva de tono de la receta del banco
de relieve y los multiplica por el escaneo de la carta. Monta la hoja sobre un fondo claro
con su sombra y un pie editorial de Art Galápagos. Saca el PNG (todo ráster) y el PDF
(imagen + textos vectoriales con las fuentes incrustadas).

Uso:
  geodatos/.venv/bin/python -I arte-mapas/hoja-antigua-relieve/03_componer.py --pieza 1953 \
      [--ppp 400] [--tinta 0.6] [--exag 6] [--salida DIR] [--nombre hoja] [--solo-png]
"""
import argparse
import json
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(AQUI))
W = os.path.join(RAIZ, "geodatos", "descargas", "hoja-antigua")
FUENTES = os.environ.get("FUENTES_DIR", os.path.join(W, "fuentes"))

FONDO = (234, 230, 221)                # fondo: papel gris cálido, más frío y apagado que la carta
TINTA = (52, 44, 38)
TINTA2 = (112, 101, 90)
SELLO = "ART GALÁPAGOS"

PIEZAS = {
    "1953": {
        "escaneo": "carta1375_1953.jpg",
        "recorte": (354, 378, 9176, 10813),      # la carta general, por fuera de su marco grueso
        "lamina_mm": (600.0, 800.0), "carta_mm": 560.0, "arriba_mm": 22.0,
        "titulo": "ARCHIPIÉLAGO DE COLÓN",
        "subtitulo": "La carta de 1953, con las islas levantadas del papel",
        "creditos": [
            "Carta n.º 1375 del Almirantazgo británico, «Archipiélago de Colón (Galapagos Islands)», Londres, 1953:",
            "la carta general, sin los planos de bahías. Escaneo de Wikimedia Commons, dominio público.",
            "Relieve: Copernicus DEM GLO-30 (ESA), exagerado {exag} veces y alumbrado desde el noroeste.",
            "Carta histórica: no sirve para navegar.",
        ],
    },
    "1841": {
        "escaneo": "carta1375_1841.jpg",
        "recorte": (0, 0, 5793, 7828),
        "lamina_mm": (600.0, 800.0), "carta_mm": 520.0, "arriba_mm": 22.0,
        "tono": (0.26, 0.86, 1.04),              # el achurado ya oscurece la tierra: curva más suave
        "titulo": "GALAPAGOS ISLANDS · 1836",
        "subtitulo": "La carta de FitzRoy y el Beagle, con las islas levantadas del papel",
        "creditos": [
            "Carta n.º 1375 del Almirantazgo británico, levantada por el capitán Robert FitzRoy y los oficiales",
            "del H.M.S. Beagle en 1836; edición de 1841. Escaneo de Royal Museums Greenwich en Wikimedia Commons, dominio público.",
            "Relieve: Copernicus DEM GLO-30 (ESA), exagerado {exag} veces y encajado isla por isla en el dibujo de 1836.",
            "Carta histórica: no sirve para navegar.",
        ],
    },
}

# Tinta de color por altura (m → multiplicador RGB): costa árida, franja húmeda verde, cumbres de lava y pampa.
TINTAS = [(0, (0.96, 0.90, 0.72)), (120, (0.86, 0.87, 0.62)), (350, (0.66, 0.79, 0.52)), (700, (0.62, 0.74, 0.50)),
          (1000, (0.84, 0.78, 0.56)), (1400, (0.86, 0.70, 0.55)), (1800, (0.80, 0.64, 0.54))]
SOMBRA = np.array([0.32, 0.19, 0.11], np.float32)          # la sombra no va a negro: va a un sepia rojizo
TONO = (0.16, 0.70, 1.05)                                    # percentiles 5, 50 y 95 de la luz en tierra


def a_lineal(v):
    v = v / 255.0
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def a_srgb(v):
    v = np.clip(v, 0, 1)
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - 0.055) * 255.0


def carta_con_relieve(pz, cfg, tinta, peso_cielo):
    d = os.path.join(W, pz)
    aj = json.load(open(os.path.join(d, "ajuste.json")))
    x0, y0, x1, y1 = aj["panel"]
    rgb = np.asarray(Image.open(os.path.join(W, "escaneo", cfg["escaneo"])).convert("RGB")).copy()
    sol = np.load(os.path.join(d, "luz_sol.npy")).astype(np.float32)
    cielo = np.load(os.path.join(d, "luz_cielo.npy")).astype(np.float32)
    h, w = sol.shape
    # Luz mezclada; el papel plano al sol vale 1.
    luz = (1 - peso_cielo) * sol / np.median(sol) + peso_cielo * cielo / np.median(cielo)

    # Alturas a la resolución de la luz (para saber dónde hay tierra y para la tinta de color).
    alt = np.load(os.path.join(d, "alturas.npz"))
    z = np.zeros((h, w), np.float32)
    ex, ey = w / (x1 - x0), h / (y1 - y0)
    for k, (xa, ya, xb, yb) in enumerate(aj["parches"], start=1):
        zk = alt[f"z{k}"]
        ja, jb = int((ya - y0) * ey), min(h, int(np.ceil((yb - y0) * ey)))
        ia, ib = int((xa - x0) * ex), min(w, int(np.ceil((xb - x0) * ex)))
        if jb <= ja or ib <= ia:
            continue
        yy, xx = np.mgrid[ja:jb, ia:ib].astype(np.float32)
        v = ndi.map_coordinates(zk, [(yy + 0.5) / ey + y0 - ya, (xx + 0.5) / ex + x0 - xa], order=1, cval=0)
        z[ja:jb, ia:ib] = np.maximum(z[ja:jb, ia:ib], v)
    tierra = z > 0.5
    # Curva de tono: en tierra, por percentiles (el dramatismo sale de aquí, no de exagerar más);
    # en el mar el papel al sol se queda como está y la sombra arrojada baja con una gamma.
    tn = cfg.get("tono", TONO)
    p5, p50, p95 = np.percentile(luz[tierra], [5, 50, 95])
    t_tierra = np.interp(luz, [0, p5, p50, p95, p95 + 2 * (p95 - p50)], [0.05, tn[0], tn[1], tn[2], tn[2] + 0.15])
    t_mar = np.minimum(luz, 1.0) ** 2.3
    peso = ndi.gaussian_filter(tierra.astype(np.float32), 0.7)
    tono = peso * t_tierra + (1 - peso) * t_mar
    mult = SOMBRA[None, None, :] + (1 - SOMBRA[None, None, :]) * tono[..., None]
    if tinta > 0:
        cotas = [c for c, _ in TINTAS]
        for c in range(3):
            col = np.interp(z, cotas, [v[c] for _, v in TINTAS])
            mult[..., c] *= 1 + tinta * peso * (col - 1)

    fy, fx = (y1 - y0) / h, (x1 - x0) / w
    for i in range(0, y1 - y0, 1024):  # por franjas: ampliar al tamaño del escaneo y multiplicar en luz lineal
        n = min(1024, y1 - y0 - i)
        yy, xx = np.mgrid[i:i + n, 0:x1 - x0].astype(np.float32)
        yy = (yy + 0.5) / fy - 0.5
        xx = (xx + 0.5) / fx - 0.5
        sub = rgb[y0 + i:y0 + i + n, x0:x1].astype(np.float32)
        for c in range(3):
            r = ndi.map_coordinates(mult[..., c], [yy, xx], order=1, mode="nearest")
            sub[..., c] = a_srgb(a_lineal(sub[..., c]) * r)
        rgb[y0 + i:y0 + i + n, x0:x1] = np.clip(sub + 0.5, 0, 255).astype(np.uint8)
    return Image.fromarray(rgb).crop(cfg["recorte"])


def fuente(nombre, px):
    return ImageFont.truetype(os.path.join(FUENTES, nombre), max(1, round(px)))


def texto_png(d, xy, s, f, color, interletra=0.0, ancla="l"):
    """Texto con interletraje (en px)."""
    anchos = [d.textlength(ch, font=f) for ch in s]
    total = sum(anchos) + interletra * (len(s) - 1)
    x, y = xy
    if ancla == "r":
        x -= total
    elif ancla == "m":
        x -= total / 2
    for ch, w in zip(s, anchos):
        d.text((x, y), ch, font=f, fill=color, anchor="ls")
        x += w + interletra


def pie(cfg, base, exag):
    """Textos del pie: (x_mm, y_mm de la línea base, texto, fuente, cuerpo_mm, color, interletra_mm, ancla)."""
    izq = (cfg["lamina_mm"][0] - cfg["carta_mm"]) / 2
    der = cfg["lamina_mm"][0] - izq
    t = [
        (izq, base + 24.0, cfg["titulo"], "CormorantGaramond-SemiBold.ttf", 10.5, TINTA, 2.2, "l"),
        (izq, base + 34.5, cfg["subtitulo"], "CormorantGaramond-Italic.ttf", 5.6, TINTA2, 0.1, "l"),
        (der, base + 24.0, SELLO, "CormorantGaramond-SemiBold.ttf", 4.2, TINTA, 1.6, "r"),
    ]
    for i, linea in enumerate(cfg["creditos"]):
        t.append((izq, base + 50.0 + i * 4.6, linea.format(exag=exag), "CormorantGaramond-Regular.ttf", 3.0,
                  TINTA2, 0.05, "l"))
    return t


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pieza", default="1953", choices=sorted(PIEZAS))
    ap.add_argument("--ppp", type=float, default=400)
    ap.add_argument("--tinta", type=float, default=0.0, help="0 = sin tinta de color; 1 = tinta entera")
    ap.add_argument("--cielo", type=float, default=0.45, help="peso del pase de cielo en la mezcla")
    ap.add_argument("--exag", default="6")
    ap.add_argument("--salida", default=os.path.join(W, "salida"))
    ap.add_argument("--nombre", default=None)
    ap.add_argument("--solo-png", action="store_true")
    a = ap.parse_args()
    cfg = PIEZAS[a.pieza]
    nombre = a.nombre or f"hoja-antigua-{a.pieza}"
    os.makedirs(a.salida, exist_ok=True)
    LW, LH = cfg["lamina_mm"]

    k = a.ppp / 25.4                                         # px por mm
    carta = carta_con_relieve(a.pieza, cfg, a.tinta, a.cielo)
    cw = round(cfg["carta_mm"] * k)
    ch = round(cw * carta.height / carta.width)
    carta = carta.resize((cw, ch), Image.LANCZOS)
    Wp, Hp = round(LW * k), round(LH * k)
    cx, cy = (Wp - cw) // 2, round(cfg["arriba_mm"] * k)

    # Fondo con la sombra de la hoja: cae al sureste, como la de las islas.
    sombra = Image.new("L", (Wp, Hp), 0)
    d = round(1.8 * k)
    ImageDraw.Draw(sombra).rectangle([cx + d, cy + d, cx + cw + d, cy + ch + d], fill=255)
    sombra = sombra.filter(ImageFilter.GaussianBlur(2.0 * k))
    s = np.asarray(sombra, np.float32)[..., None] / 255.0
    oscuro = np.array(FONDO, np.float32) * (SOMBRA + (1 - SOMBRA) * 0.55)
    fondo = np.array(FONDO, np.float32)[None, None, :] * (1 - s) + oscuro[None, None, :] * s
    lam = Image.fromarray(np.clip(fondo + 0.5, 0, 255).astype(np.uint8))
    lam.paste(carta, (cx, cy))
    textos = pie(cfg, (cy + ch) / k, a.exag)

    # PDF: la imagen sin textos (JPEG de alta calidad) y los textos encima, vectoriales.
    if not a.solo_png:
        from reportlab.lib.units import mm as MM
        from reportlab.pdfbase import pdfmetrics
        from reportlab.pdfbase.ttfonts import TTFont
        from reportlab.pdfgen import canvas

        jpg = os.path.join(a.salida, nombre + "_imagen.jpg")
        lam.save(jpg, quality=95, subsampling=0, dpi=(a.ppp, a.ppp))
        c = canvas.Canvas(os.path.join(a.salida, nombre + ".pdf"), pagesize=(LW * MM, LH * MM))
        c.setTitle(cfg["titulo"].title() + " · carta histórica con relieve")
        c.setAuthor("Art Galápagos")
        c.drawImage(jpg, 0, 0, LW * MM, LH * MM)
        for x, y, s_, fu, cuerpo, color, inter, ancla in textos:
            if fu not in pdfmetrics.getRegisteredFontNames():
                pdfmetrics.registerFont(TTFont(fu, os.path.join(FUENTES, fu)))
            pt = cuerpo * MM
            ancho = pdfmetrics.stringWidth(s_, fu, pt) + inter * MM * (len(s_) - 1)
            xo = x * MM - (ancho if ancla == "r" else ancho / 2 if ancla == "m" else 0)
            to = c.beginText(xo, (LH - y) * MM)
            to.setFont(fu, pt)
            to.setCharSpace(inter * MM)
            to.setFillColorRGB(*(v / 255 for v in color))
            to.textOut(s_)
            c.drawText(to)
        c.showPage()
        c.save()
        os.remove(jpg)

    dib = ImageDraw.Draw(lam)
    for x, y, s_, fu, cuerpo, color, inter, ancla in textos:
        texto_png(dib, (x * k, y * k), s_, fuente(fu, cuerpo * k), color, inter * k, ancla)
    lam.save(os.path.join(a.salida, nombre + ".png"), dpi=(a.ppp, a.ppp), compress_level=6)
    print("listo:", os.path.join(a.salida, nombre + ".png"), lam.size)


if __name__ == "__main__":
    main()
