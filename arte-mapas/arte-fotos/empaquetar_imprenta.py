# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Verifica los 10 maestros ISO A de imprenta (4961 × 7016 px, 300 DPI) y genera:

1. PDFs listos para imprenta en proporción ISO exacta:
   - pdf_a2/  (420 × 594 mm @ 300 DPI nativos)
   - pdf_a0/  (841 × 1189 mm @ 150 DPI nativos — estándar de exhibición para A0)
   - catalogo_10_posters_A2.pdf (todas las láminas en un solo PDF A2 multipágina)
2. Lámina de control de nitidez al 100 % nativo (`verificacion_nitidez_100pct.jpg`)
   comparando recortes reales de tipografía, escamas de 1933, trama Ben-Day Warhol
   y arquitectura de 1888 sobre los archivos maestros de 4961 × 7016 px.

Uso:
  geodatos/.venv/bin/python -I arte-fotos/empaquetar_imprenta.py
"""
import gc
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

Image.MAX_IMAGE_PIXELS = None

AQUI = Path(__file__).resolve().parent
MAESTROS = AQUI / "salidas" / "imprenta"
PDF_A2 = MAESTROS / "pdf_a2"
PDF_A0 = MAESTROS / "pdf_a0"
FUENTES = AQUI / "fuentes"

POSTERS = [
    "01_amblyrhynchus_1933.png",
    "02_el_progreso_1888.png",
    "03_seymour_1942.png",
    "04_chelonoidis_1917.png",
    "05_arcturus_1925.png",
    "06_warhol_iguana_1933.png",
    "07_warhol_tortuga_1917.png",
    "08_genovesa_constructivista_1923.png",
    "09_humboldt_ukiyoe_1926.png",
    "10_narborough_sismo_1905.png",
]

A2_W, A2_H = 4961, 7016


def verificar_y_pdf():
    PDF_A2.mkdir(parents=True, exist_ok=True)
    PDF_A0.mkdir(parents=True, exist_ok=True)

    print("=== AUDITORÍA DE MAESTROS ISO A (4961 × 7016 px) ===")
    ok_paths = []
    for name in POSTERS:
        p = MAESTROS / name
        if not p.exists():
            print(f"  [FALTA] {name}")
            continue
        im = Image.open(p)
        w, h = im.size
        dpi = im.info.get("dpi", (0, 0))
        mb = p.stat().st_size / (1024 * 1024)
        estado = "OK" if (w, h) == (A2_W, A2_H) else f"SIZE! {w}x{h}"
        print(f"  [{estado}] {name:38s} {w}x{h}  dpi={tuple(round(x, 1) for x in dpi)}  {mb:5.1f} MB")

        rgb = im.convert("RGB")
        stem = p.stem
        # PDF exacto ISO A2 (420 × 594 mm @ 300 DPI)
        a2_path = PDF_A2 / f"{stem}_A2.pdf"
        rgb.save(a2_path, "PDF", resolution=300.0, quality=94)
        # PDF exacto ISO A0 (841 × 1189 mm @ 150 DPI sobre el mismo píxel maestro 4961×7016)
        a0_path = PDF_A0 / f"{stem}_A0.pdf"
        rgb.save(a0_path, "PDF", resolution=150.0, quality=92)
        ok_paths.append(p)
        rgb.close()
        im.close()
        gc.collect()

    # Catálogo multipágina A2 (JPEG 92 embebido en PDF para tamaño razonable y ágil)
    if ok_paths:
        cat_path = MAESTROS / "catalogo_10_posters_A2.pdf"
        paginas = []
        primera = Image.open(ok_paths[0]).convert("RGB")
        for p in ok_paths[1:]:
            paginas.append(Image.open(p).convert("RGB"))
        primera.save(cat_path, "PDF", save_all=True, append_images=paginas, resolution=300.0, quality=90)
        for pg in paginas:
            pg.close()
        primera.close()
        gc.collect()
        print(f"\n✓ Catálogo multipágina: {cat_path} ({cat_path.stat().st_size/(1024*1024):.1f} MB)")


def generar_recortes_100pct():
    """Genera una lámina 2×2 de recortes nativos 1:1 (1000 × 700 px) de los maestros 4961×7016."""
    recortes = [
        ("01_amblyrhynchus_1933.png", (1180, 1780, 2180, 2480), "Lámina I · Escamas 1933 + corte color (100% nativo A2)"),
        ("06_warhol_iguana_1933.png", (520, 1450, 1520, 2150), "Lámina VI · Trama Ben-Day Warhol + registro (100% nativo A2)"),
        ("02_el_progreso_1888.png", (1120, 2820, 2120, 3520), "Lámina II · Techos 1888 + corte diagonal (100% nativo A2)"),
        ("10_narborough_sismo_1905.png", (520, 4420, 1520, 5120), "Lámina X · Iguana cobre 1924 sobre ondas (100% nativo A2)"),
    ]
    cw, ch = 1000, 700
    pad, gap, lbl_h = 56, 40, 48
    sheet_w = pad * 2 + cw * 2 + gap
    sheet_h = pad * 2 + (ch + lbl_h) * 2 + gap + 64
    sheet = Image.new("RGB", (sheet_w, sheet_h), (24, 26, 29))
    draw = ImageDraw.Draw(sheet)

    f_hdr = ImageFont.truetype(str(FUENTES / "Jost-500-Medium.ttf"), 28) if (FUENTES / "Jost-500-Medium.ttf").exists() else ImageFont.load_default()
    f_lbl = ImageFont.truetype(str(FUENTES / "Jost-400-Book.ttf"), 21) if (FUENTES / "Jost-400-Book.ttf").exists() else ImageFont.load_default()
    draw.text((pad, 26), "CONTROL DE NITIDEZ 100 % NATIVO  ·  MAESTROS 4961 × 7016 PX (A2 300 DPI / A0 150 DPI)", font=f_hdr, fill=(236, 230, 220))

    for idx, (fname, box, titulo) in enumerate(recortes):
        p = MAESTROS / fname
        if not p.exists():
            continue
        im = Image.open(p).convert("RGB")
        crop = im.crop(box)
        im.close()
        r, c = divmod(idx, 2)
        x = pad + c * (cw + gap)
        y = pad + 56 + r * (ch + lbl_h + gap)
        sheet.paste(crop, (x, y))
        draw.rectangle((x, y, x + cw, y + ch), outline=(110, 114, 118), width=2)
        draw.text((x, y + ch + 10), titulo, font=f_lbl, fill=(195, 198, 200))

    out = MAESTROS / "verificacion_nitidez_100pct.jpg"
    sheet.save(out, quality=94)
    print(f"✓ Recortes 100 %: {out} ({sheet.size[0]}×{sheet.size[1]}, {out.stat().st_size//1024} KB)")


def main():
    verificar_y_pdf()
    generar_recortes_100pct()


if __name__ == "__main__":
    main()
