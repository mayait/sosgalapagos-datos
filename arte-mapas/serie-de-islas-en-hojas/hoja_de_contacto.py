# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Genera la hoja de contacto general (avances/hoja-de-contacto.png) con todas las láminas
entregadas de la colección serie-de-islas-en-hojas (Serie A en A3 + Serie C 5 hojas en las
3 paletas litográficas + alternativa de trazo limpio).

Uso:
  ENTREGAS=... nice -n 10 python -I hoja_de_contacto.py
"""
import argparse
import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

Image.MAX_IMAGE_PIXELS = None

BASE = Path(__file__).resolve().parent
FONT_DIR = BASE / "datos" / "fuentes"
ENTREGAS_DIR = Path(os.environ.get("ENTREGAS", "entregas"))


def cargar_fuente(nombre, tam):
    p = FONT_DIR / nombre
    if p.exists():
        return ImageFont.truetype(str(p), max(8, int(round(tam))))
    return ImageFont.load_default(size=max(8, int(round(tam))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--entrega", default=str(ENTREGAS_DIR / "relieve-sobre-carta" / "serie-de-islas-en-hojas"))
    args = ap.parse_args()
    ent = Path(args.entrega)

    filas = [
        (
            "SERIES A · 1953 HYDROGRAPHIC PLANS (ORIGINAL 1:36,000 SCAN · A3 300 DPI)",
            [
                ("A1 · Academy Bay (A3)", ent / "serie-A-planos-1953/avances/A01-bahia_academy-1953.png"),
                ("A2 · Stephens Bay (A3)", ent / "serie-A-planos-1953/avances/A02-bahia_stephens-1953.png"),
                ("A3 · Villamil (A3)", ent / "serie-A-planos-1953/avances/A03-villamil-1953.png"),
                ("A4 · Elizabeth Bay (A3)", ent / "serie-A-planos-1953/avances/A04-bahia_elizabeth-1953.png"),
            ],
        ),
        (
            "SERIES C · BOTANICAL SAGE & SEA-GLASS (5-POSTER SUITE · A0 200 DPI + A2 300 DPI)",
            [
                ("Santa Cruz (A0/A2)", ent / "serie-C-suite-5-hojas/avances/C-botanical-01-santa-cruz.png"),
                ("San Cristobal (A0/A2)", ent / "serie-C-suite-5-hojas/avances/C-botanical-02-san-cristobal.png"),
                ("Floreana (A0/A2)", ent / "serie-C-suite-5-hojas/avances/C-botanical-03-floreana.png"),
                ("Santiago (A0/A2)", ent / "serie-C-suite-5-hojas/avances/C-botanical-04-santiago.png"),
                ("Archipelago (A0)", ent / "serie-C-suite-5-hojas/avances/C-botanical-05-archipelago.png"),
            ],
        ),
        (
            "SERIES C · VOLCANIC TERRACOTTA & SLATE BLUE (5-POSTER SUITE · A0 200 DPI)",
            [
                ("Santa Cruz (A0)", ent / "serie-C-suite-5-hojas/avances/C-terracotta-01-santa-cruz.png"),
                ("San Cristobal (A0)", ent / "serie-C-suite-5-hojas/avances/C-terracotta-02-san-cristobal.png"),
                ("Floreana (A0)", ent / "serie-C-suite-5-hojas/avances/C-terracotta-03-floreana.png"),
                ("Santiago (A0)", ent / "serie-C-suite-5-hojas/avances/C-terracotta-04-santiago.png"),
                ("Archipelago (A0)", ent / "serie-C-suite-5-hojas/avances/C-terracotta-05-archipelago.png"),
            ],
        ),
        (
            "SERIES C · ARCHIVAL SEPIA & IVORY LITHOGRAPH (5-POSTER SUITE · A0 200 DPI)",
            [
                ("Santa Cruz (A0)", ent / "serie-C-suite-5-hojas/avances/C-sepia-01-santa-cruz.png"),
                ("San Cristobal (A0)", ent / "serie-C-suite-5-hojas/avances/C-sepia-02-san-cristobal.png"),
                ("Floreana (A0)", ent / "serie-C-suite-5-hojas/avances/C-sepia-03-floreana.png"),
                ("Santiago (A0)", ent / "serie-C-suite-5-hojas/avances/C-sepia-04-santiago.png"),
                ("Archipelago (A0)", ent / "serie-C-suite-5-hojas/avances/C-sepia-05-archipelago.png"),
            ],
        ),
    ]

    W = 2400
    mx, gap = 64, 28
    tw = (W - 2 * mx - 4 * gap) // 5
    th = int(round(tw / 0.70710678))
    row_hdr = 46
    cap_h = 34
    row_gap = 36
    top_h = 110
    bot_h = 56
    H = top_h + len(filas) * (row_hdr + th + cap_h + row_gap) + bot_h

    im = Image.new("RGB", (W, H), (234, 230, 222))
    d = ImageDraw.Draw(im)
    f_tit = cargar_fuente("OldStandard-Bold.ttf", 36)
    f_sub = cargar_fuente("CormorantGaramond-Medium.ttf", 22)
    f_sec = cargar_fuente("Jost-500-Medium.ttf", 19)
    f_cap = cargar_fuente("Jost-400-Book.ttf", 16)

    d.text((W / 2.0, 42), "ART GALAPAGOS  ·  ISLAND QUADRANGLE COLLECTION  ·  CONTACT SHEET", font=f_tit, fill=(44, 38, 32), anchor="mm")
    d.text((W / 2.0, 78), "All sheets delivered in lossless 8-bit TIFF, 16-bit TIFF, JPEG q=96 (4:4:4) & press-ready PDF (sRGB ICC)", font=f_sub, fill=(92, 84, 74), anchor="mm")

    y = top_h
    for sec_tit, items in filas:
        d.text((mx, y + 18), sec_tit, font=f_sec, fill=(66, 58, 50), anchor="lm")
        d.line([(mx, y + 36), (W - mx, y + 36)], fill=(192, 186, 174), width=2)
        y_img = y + row_hdr
        n = len(items)
        tot_w = n * tw + (n - 1) * gap
        ox = (W - tot_w) // 2 if n < 5 else mx
        for idx, (lbl, path) in enumerate(items):
            x = ox + idx * (tw + gap)
            d.rectangle([x + 5, y_img + 5, x + tw + 5, y_img + th + 5], fill=(196, 190, 180))
            if path.exists():
                thumb = Image.open(path).convert("RGB").resize((tw, th), Image.LANCZOS)
                im.paste(thumb, (x, y_img))
            else:
                d.rectangle([x, y_img, x + tw, y_img + th], fill=(220, 214, 204))
            d.rectangle([x, y_img, x + tw - 1, y_img + th - 1], outline=(110, 102, 92), width=1)
            d.text((x + tw / 2.0, y_img + th + 16), lbl, font=f_cap, fill=(64, 56, 48), anchor="mm")
        y = y_img + th + cap_h + row_gap

    out = ent / "avances" / "hoja-de-contacto.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out)
    print("Hoja de contacto guardada:", out)


if __name__ == "__main__":
    main()
