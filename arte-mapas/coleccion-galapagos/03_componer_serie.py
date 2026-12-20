# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Colección Art Galápagos · paso 3: componer todos los spots en combinaciones casi monocromas y hoja de colección.

Produce láminas verticales u horizontales (proporción exacta 1:√2, máx. 2000 px en esta fase)
con la misma identidad gráfica de «Volcanes del oeste» (marco fino doble, coordenadas reales
de la retícula, emblema Art Galápagos y atribución legal), más una hoja de contacto de galería
con toda la colección.

Uso:
  nice -n 10 geodatos/.venv/bin/python -I \
    arte-mapas/coleccion-galapagos/03_componer_serie.py
"""
import json
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

Image.MAX_IMAGE_PIXELS = None

AQUI = Path(__file__).resolve().parent
TRABAJO = AQUI / "trabajo"
RENDERS = TRABAJO / "renders"
FUENTES = AQUI.parent / "volcanes-del-oeste" / "descargas" / "fuentes"
EMBLEMA_SVG = Path(os.environ.get(
    "EMBLEMA_SVG",
    os.environ.get("ENTREGAS", "entregas") + "/carta-galapagos/emblema-art-galapagos.svg",
))
SALIDA = Path(os.environ.get("ENTREGAS", "entregas") + "/relieve-sobre-carta/coleccion-galapagos")
OESTE_DIR = Path(os.environ.get("ENTREGAS", "entregas") + "/relieve-sobre-carta/volcanes-del-oeste/avances")

PALETAS = {
    "salvia": {
        "nombre": "Salvia y liquen",
        "papel": np.array([0.77, 0.81, 0.77], np.float32),
        "luz_alta": np.array([0.97, 0.95, 0.88], np.float32),
        "sombra": np.array([0.26, 0.32, 0.28], np.float32),
        "tinta_tinte": np.array([0.16, 0.20, 0.17], np.float32),
        "margen_rgb": (191, 201, 191),
        "marco_rgb": (58, 72, 62),
        "texto_rgb": (46, 58, 50),
        "texto2_rgb": (82, 96, 86),
        "peso_cielo": 0.37,
        "fuerza_sombra": 1.00,
        "fuerza_luz": 0.74,
        "saturacion_orig": 0.14,
    },
    "verde_mar": {
        "nombre": "Verdigrís y arena",
        "papel": np.array([0.74, 0.81, 0.80], np.float32),
        "luz_alta": np.array([0.97, 0.95, 0.89], np.float32),
        "sombra": np.array([0.23, 0.31, 0.32], np.float32),
        "tinta_tinte": np.array([0.14, 0.19, 0.21], np.float32),
        "margen_rgb": (184, 201, 199),
        "marco_rgb": (52, 70, 72),
        "texto_rgb": (42, 58, 60),
        "texto2_rgb": (76, 94, 96),
        "peso_cielo": 0.37,
        "fuerza_sombra": 1.00,
        "fuerza_luz": 0.74,
        "saturacion_orig": 0.14,
    },
    "terracota": {
        "nombre": "Terracota y tierra roja",
        "papel": np.array([0.85, 0.77, 0.72], np.float32),
        "luz_alta": np.array([0.98, 0.94, 0.87], np.float32),
        "sombra": np.array([0.36, 0.24, 0.21], np.float32),
        "tinta_tinte": np.array([0.22, 0.15, 0.14], np.float32),
        "margen_rgb": (212, 192, 180),
        "marco_rgb": (84, 58, 50),
        "texto_rgb": (68, 46, 40),
        "texto2_rgb": (108, 82, 74),
        "peso_cielo": 0.38,
        "fuerza_sombra": 1.00,
        "fuerza_luz": 0.72,
        "saturacion_orig": 0.15,
    },
    "ocre_oro": {
        "nombre": "Ocre solar y carbón",
        "papel": np.array([0.88, 0.83, 0.71], np.float32),
        "luz_alta": np.array([0.99, 0.97, 0.90], np.float32),
        "sombra": np.array([0.34, 0.27, 0.19], np.float32),
        "tinta_tinte": np.array([0.20, 0.17, 0.13], np.float32),
        "margen_rgb": (220, 207, 178),
        "marco_rgb": (78, 64, 46),
        "texto_rgb": (62, 50, 36),
        "texto2_rgb": (102, 88, 68),
        "peso_cielo": 0.38,
        "fuerza_sombra": 1.00,
        "fuerza_luz": 0.70,
        "saturacion_orig": 0.16,
    },
    "azul_pizarra": {
        "nombre": "Azul pizarra oceánico",
        "papel": np.array([0.75, 0.80, 0.85], np.float32),
        "luz_alta": np.array([0.96, 0.96, 0.92], np.float32),
        "sombra": np.array([0.23, 0.29, 0.38], np.float32),
        "tinta_tinte": np.array([0.14, 0.17, 0.23], np.float32),
        "margen_rgb": (187, 200, 212),
        "marco_rgb": (50, 62, 78),
        "texto_rgb": (38, 50, 66),
        "texto2_rgb": (74, 88, 104),
        "peso_cielo": 0.36,
        "fuerza_sombra": 1.00,
        "fuerza_luz": 0.76,
        "saturacion_orig": 0.12,
    },
    "indigo_noche": {
        "nombre": "Índigo y bruma",
        "papel": np.array([0.73, 0.74, 0.82], np.float32),
        "luz_alta": np.array([0.96, 0.94, 0.89], np.float32),
        "sombra": np.array([0.22, 0.23, 0.33], np.float32),
        "tinta_tinte": np.array([0.15, 0.15, 0.22], np.float32),
        "margen_rgb": (182, 185, 205),
        "marco_rgb": (52, 54, 74),
        "texto_rgb": (42, 44, 62),
        "texto2_rgb": (78, 80, 98),
        "peso_cielo": 0.36,
        "fuerza_sombra": 1.00,
        "fuerza_luz": 0.76,
        "saturacion_orig": 0.12,
    },
    "borgona": {
        "nombre": "Borgoña y basalto",
        "papel": np.array([0.83, 0.75, 0.75], np.float32),
        "luz_alta": np.array([0.98, 0.94, 0.88], np.float32),
        "sombra": np.array([0.33, 0.22, 0.23], np.float32),
        "tinta_tinte": np.array([0.21, 0.15, 0.16], np.float32),
        "margen_rgb": (207, 187, 187),
        "marco_rgb": (78, 54, 56),
        "texto_rgb": (64, 44, 46),
        "texto2_rgb": (102, 78, 80),
        "peso_cielo": 0.38,
        "fuerza_sombra": 1.00,
        "fuerza_luz": 0.72,
        "saturacion_orig": 0.14,
    },
    "carbon_marfil": {
        "nombre": "Ceniza volcánica y marfil",
        "papel": np.array([0.82, 0.81, 0.79], np.float32),
        "luz_alta": np.array([0.98, 0.96, 0.91], np.float32),
        "sombra": np.array([0.28, 0.27, 0.26], np.float32),
        "tinta_tinte": np.array([0.16, 0.16, 0.15], np.float32),
        "margen_rgb": (205, 202, 197),
        "marco_rgb": (62, 60, 58),
        "texto_rgb": (48, 46, 44),
        "texto2_rgb": (88, 86, 82),
        "peso_cielo": 0.38,
        "fuerza_sombra": 1.00,
        "fuerza_luz": 0.72,
        "saturacion_orig": 0.10,
    },
}


def cargar_fuente(nombre, tam):
    p = FUENTES / nombre
    if p.exists():
        return ImageFont.truetype(str(p), tam)
    return ImageFont.load_default(size=tam)


def rasterizar_emblema(tam_px, color_rgb):
    if not EMBLEMA_SVG.exists():
        return None
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
        tmp = tf.name
    try:
        subprocess.run(
            ["rsvg-convert", "-w", str(tam_px), "-h", str(tam_px), str(EMBLEMA_SVG), "-o", tmp],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        em = Image.open(tmp).convert("RGBA")
        arr = np.asarray(em, dtype=np.uint8).copy()
        arr[..., 0] = color_rgb[0]
        arr[..., 1] = color_rgb[1]
        arr[..., 2] = color_rgb[2]
        return Image.fromarray(arr, "RGBA")
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def aplicar_relieve_y_tono(carta_rgb_u8, sol, cielo, pal, sol_ref, cielo_ref):
    rgb = carta_rgb_u8.astype(np.float32) / 255.0
    lum = 0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]
    # Neutraliza manchas cromáticas fuertes (boyas magenta/verdes de la carta) conservando bordes
    chroma = rgb.max(axis=2) - rgb.min(axis=2)
    sat_w = pal["saturacion_orig"] * np.clip(1.0 - (chroma - 0.18) * 3.0, 0.0, 1.0)
    base_desat = lum[..., None] * (1.0 - sat_w[..., None]) + rgb * sat_w[..., None]

    t = np.clip(base_desat / 0.965, 0.0, 1.0)
    piel = pal["tinta_tinte"] + (pal["papel"] - pal["tinta_tinte"]) * t

    ls = sol / max(sol_ref, 1e-5)
    lc = cielo / max(cielo_ref, 1e-5)
    ps = pal["peso_cielo"]
    L = (1.0 - ps) * ls + ps * lc

    sombra_f = np.clip(L, 0.0, 1.0) ** 0.92
    f_sh = (1.0 - (1.0 - sombra_f) * pal["fuerza_sombra"])[..., None]
    mult_sombra = pal["sombra"] + (1.0 - pal["sombra"]) * f_sh
    res = piel * mult_sombra

    exceso = np.clip((L - 1.0) / 0.85, 0.0, 1.0)
    exceso = (1.0 - np.exp(-2.2 * exceso)) / (1.0 - np.exp(-2.2))
    peso_papel = np.clip((lum - 0.35) / 0.45, 0.0, 1.0)
    k_luz = (exceso * pal["fuerza_luz"] * peso_papel)[..., None]
    res = res + (pal["luz_alta"] - res) * k_luz

    return Image.fromarray(np.clip(res * 255.0 + 0.5, 0, 255).astype(np.uint8), "RGB")


def montar_lamina(mapa_img, pal_k, titulo, subtitulo, recorte):
    pal = PALETAS[pal_k]
    mw, mh = mapa_img.size
    horizontal = mw > mh
    lado_ref = min(mw, mh)

    margen_lat = int(round(lado_ref * 0.052))
    margen_sup = int(round(lado_ref * 0.056))
    margen_inf_min = int(round(lado_ref * 0.125))

    if not horizontal:
        lw = mw + 2 * margen_lat
        lh = int(round(lw * (2.0 ** 0.5)))
        if lh - margen_sup - mh < margen_inf_min:
            lh = margen_sup + mh + margen_inf_min
            lw = int(round(lh / (2.0 ** 0.5)))
            margen_lat = (lw - mw) // 2
    else:
        lh = margen_sup + mh + margen_inf_min
        lw = int(round(lh * (2.0 ** 0.5)))
        if lw < mw + 2 * margen_lat:
            lw = mw + 2 * margen_lat
            lh = int(round(lw / (2.0 ** 0.5)))
        margen_lat = (lw - mw) // 2

    margen_inf = lh - margen_sup - mh
    hoja = Image.new("RGB", (lw, lh), pal["margen_rgb"])
    hoja.paste(mapa_img, (margen_lat, margen_sup))
    d = ImageDraw.Draw(hoja)

    x0, y0 = margen_lat, margen_sup
    x1, y1 = margen_lat + mw - 1, margen_sup + mh - 1
    sep = max(3, int(round(lado_ref * 0.004)))
    d.rectangle([x0, y0, x1, y1], outline=pal["marco_rgb"], width=max(1, lado_ref // 900))
    d.rectangle([x0 - sep, y0 - sep, x1 + sep, y1 + sep], outline=pal["marco_rgb"], width=max(1, lado_ref // 1400))

    # Etiquetas de retícula exactas donde los meridianos y paralelos originales tocan el marco
    rx0, ry0, rx1, ry1 = recorte
    sx = mw / float(rx1 - rx0)
    sy = mh / float(ry1 - ry0)
    f_coord = cargar_fuente("Jost-400-Book.ttf", max(11, int(round(lado_ref * 0.0115))))
    for label, y_orig in [("1° N", 2630), ("0°", 4960), ("1° S", 7310)]:
        if ry0 + 60 < y_orig < ry1 - 60:
            yp = y0 + int(round((y_orig - ry0) * sy))
            tw = d.textlength(label, font=f_coord)
            d.text((x0 - sep - tw - 6, yp - f_coord.size * 0.6), label, font=f_coord, fill=pal["texto2_rgb"])
            d.text((x1 + sep + 6, yp - f_coord.size * 0.6), label, font=f_coord, fill=pal["texto2_rgb"])
    for label, x_orig in [("92° O", 1198), ("91° O", 3530), ("90° O", 5860), ("89° O", 8190)]:
        if rx0 + 40 < x_orig < rx1 - 60:
            xp = x0 + int(round((x_orig - rx0) * sx))
            tw = d.textlength(label, font=f_coord)
            d.text((xp - tw / 2, y0 - sep - f_coord.size - 6), label, font=f_coord, fill=pal["texto2_rgb"])

    # Pie editorial uniforme Art Galápagos
    pie_centro_y = y1 + sep + int(round((lh - (y1 + sep)) * 0.48))
    em_tam = int(round(margen_inf * 0.54))
    emblema = rasterizar_emblema(em_tam, pal["texto_rgb"])
    tx_izq = x0
    if emblema is not None:
        hoja.paste(emblema, (x0, pie_centro_y - em_tam // 2), emblema)
        tx_izq = x0 + em_tam + int(round(lado_ref * 0.018))

    f_tit = cargar_fuente("Jost-500-Medium.ttf", max(15, int(round(lado_ref * 0.0195))))
    f_sub = cargar_fuente("CormorantGaramond-Regular.ttf", max(14, int(round(lado_ref * 0.0175))))
    f_cre = cargar_fuente("CormorantGaramond-Regular.ttf", max(11, int(round(lado_ref * 0.0122))))

    cred1 = "Carta n.º 1375 del Almirantazgo británico (1953, de cartas EE. UU. 1942–1948), dominio público (Wikimedia Commons)."
    cred2 = "Relieve: Copernicus DEM GLO-30 © DLR / Airbus (UE / ESA) · Carta histórica con relieve moderno: no sirve para navegar."

    top_txt = pie_centro_y - em_tam // 2
    d.text((tx_izq, top_txt), titulo, font=f_tit, fill=pal["texto_rgb"])
    d.text((tx_izq, top_txt + int(f_tit.size * 1.25)), subtitulo, font=f_sub, fill=pal["texto2_rgb"])
    y_cred = top_txt + int(f_tit.size * 1.25) + int(f_sub.size * 1.32)
    d.text((tx_izq, y_cred), cred1, font=f_cre, fill=pal["texto2_rgb"])
    d.text((tx_izq, y_cred + int(f_cre.size * 1.24)), cred2, font=f_cre, fill=pal["texto2_rgb"])
    return hoja


def hoja_coleccion(rutas_y_etiquetas, out_path):
    """Monta un tablero de galería limpio (2 filas × 5 tarjetas) para comparar toda la serie."""
    cols = 5
    rows = (len(rutas_y_etiquetas) + cols - 1) // cols
    card_w, card_h = 340, 480
    gap_x, gap_y = 32, 62
    pad_x, pad_top, pad_bot = 52, 118, 52
    W = pad_x * 2 + cols * card_w + (cols - 1) * gap_x
    H = pad_top + rows * card_h + (rows - 1) * gap_y + pad_bot

    lienzo = Image.new("RGB", (W, H), (242, 239, 234))
    d = ImageDraw.Draw(lienzo)
    f_h1 = cargar_fuente("Jost-500-Medium.ttf", 34)
    f_h2 = cargar_fuente("CormorantGaramond-Regular.ttf", 22)
    f_cap = cargar_fuente("Jost-400-Book.ttf", 14)

    d.text((pad_x, 30), "A R T   G A L Á P A G O S  ·  S E R I E   R E L I E V E   1 9 5 3", font=f_h1, fill=(44, 38, 36))
    d.text((pad_x, 74), "Cinco lugares del archipiélago en combinaciones casi monocromas · Carta n.º 1375 (1953) + Copernicus GLO-30",
           font=f_h2, fill=(96, 88, 82))

    for i, (ruta, etiqueta) in enumerate(rutas_y_etiquetas):
        if not Path(ruta).exists():
            continue
        r, c = divmod(i, cols)
        cx = pad_x + c * (card_w + gap_x)
        cy = pad_top + r * (card_h + gap_y)
        im = Image.open(ruta).convert("RGB")
        im.thumbnail((card_w, card_h), Image.LANCZOS)
        ox = cx + (card_w - im.width) // 2
        oy = cy + (card_h - im.height) // 2
        # Sombra suave
        sh = Image.new("L", (im.width + 20, im.height + 20), 0)
        ImageDraw.Draw(sh).rectangle([10, 12, 10 + im.width, 10 + im.height], fill=90)
        sh = sh.filter(ImageFilter.GaussianBlur(6))
        lienzo.paste(Image.new("RGB", sh.size, (150, 142, 134)), (ox - 10, oy - 8), sh)
        lienzo.paste(im, (ox, oy))
        d.text((cx, cy + card_h + 10), etiqueta, font=f_cap, fill=(62, 56, 52))

    lienzo.thumbnail((2000, 2000), Image.LANCZOS)
    lienzo.save(out_path, optimize=True)
    print(f"Hoja de colección guardada: {out_path} ({lienzo.size})", flush=True)


def main():
    SALIDA.mkdir(parents=True, exist_ok=True)
    cfg_all = json.loads((AQUI / "spots.json").read_text())["spots"]

    generados = {}
    for nombre, sp in cfg_all.items():
        sol_p = RENDERS / f"{nombre}_sol.npy"
        cie_p = RENDERS / f"{nombre}_cielo.npy"
        if not sol_p.exists():
            print(f"Saltando {nombre}: falta {sol_p}")
            continue
        sol = np.load(sol_p).astype(np.float32)
        cielo = np.load(cie_p).astype(np.float32)
        h, w = sol.shape
        carta = Image.open(TRABAJO / f"{nombre}_carta.png").convert("RGB").resize((w, h), Image.LANCZOS)
        carta_arr = np.asarray(carta)

        # Mar libre: percentil estable del propio mar sin sombra
        mx0, my0, mx1, my1 = sp["mar_libre_box"]
        rx0, ry0, rx1, ry1 = sp["recorte"]
        sx, sy = w / float(rx1 - rx0), h / float(ry1 - ry0)
        bx0, by0, bx1, by1 = int(mx0 * sx), int(my0 * sy), int(mx1 * sx), int(my1 * sy)
        sol_ref = float(np.median(sol[by0:by1, bx0:bx1]))
        cielo_ref = float(np.median(cielo[by0:by1, bx0:bx1]))
        print(f"[{nombre}] mar libre: sol={sol_ref:.4f}, cielo={cielo_ref:.4f}", flush=True)

        for pal_k, fname in sp["paletas"]:
            mapa = aplicar_relieve_y_tono(carta_arr, sol, cielo, PALETAS[pal_k], sol_ref, cielo_ref)
            lam = montar_lamina(mapa, pal_k, sp["titulo"], sp["subtitulo"], sp["recorte"])
            lam.thumbnail((2000, 2000), Image.LANCZOS)
            out = SALIDA / fname
            lam.save(out, optimize=True)
            generados[fname] = out
            print(f"  OK {out.name} ({lam.size})", flush=True)

    # Hoja de colección (fila 1: 5 spots en su paleta principal; fila 2: 5 combinaciones alternativas)
    tablero = [
        (OESTE_DIR / "01-volcanes-violaceo.png",          "Volcanes del oeste · Violáceo"),
        (SALIDA / "01-islas-centrales-salvia.png",        "Islas centrales · Salvia"),
        (SALIDA / "03-san-cristobal-espanola-terracota.png", "San Cristóbal y Española · Terracota"),
        (SALIDA / "05-islas-del-norte-azul-pizarra.png",  "Islas del norte · Azul pizarra"),
        (SALIDA / "07-sur-volcanico-borgona.png",         "Sur volcánico · Borgoña"),
        (OESTE_DIR / "02-volcanes-sepia-calido.png",      "Volcanes del oeste · Basalto cálido"),
        (SALIDA / "02-islas-centrales-verde-mar.png",     "Islas centrales · Verdigrís"),
        (SALIDA / "04-san-cristobal-espanola-ocre.png",   "San Cristóbal y Española · Ocre solar"),
        (SALIDA / "06-islas-del-norte-indigo.png",        "Islas del norte · Índigo bruma"),
        (SALIDA / "08-sur-volcanico-carbon.png",          "Sur volcánico · Ceniza y marfil"),
    ]
    hoja_coleccion(tablero, SALIDA / "00-hoja-coleccion.png")


if __name__ == "__main__":
    main()
