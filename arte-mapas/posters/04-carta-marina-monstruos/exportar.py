# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia: Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).

"""Exportación de másters de imprenta (TIFF, JPEG 96 4:4:4, PDF en mm), vistas, recortes y hoja de contacto.

Cumple las especificaciones de FORMATOS.md:
- TIFF sin pérdida (RGB 8 bits, compresión LZW, perfil sRGB incrustado, 300 ppp escritos).
- JPEG calidad 96, sin submuestreo de color (4:4:4, subsampling=0), línea base (progressive=False),
  perfil sRGB incrustado, 300 ppp escritos, generado directamente desde el máster en memoria/TIFF.
- PDF de imprenta con el tamaño exacto de página en milímetros (ReportLab envolviendo la imagen).
- Tres recortes al 100 % del máster (1500 x 1000 px) por versión en recortes/.
- Vistas de pantalla a 2000 px y hoja de contacto de 2000 px de ancho.
"""

from __future__ import annotations

import argparse
import gc
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from PIL import Image, ImageCms, ImageDraw, ImageFont
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as pdf_canvas

from componer import componer_abismo_vertical, componer_carta_horizontal


def _perfil_srgb() -> bytes:
    """Devuelve bytes de un perfil ICC sRGB estándar."""
    for ruta in [
        Path("/System/Library/ColorSync/Profiles/sRGB Profile.icc"),
        Path("/Library/ColorSync/Profiles/sRGB Profile.icc"),
    ]:
        if ruta.exists():
            return ruta.read_bytes()
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def guardar_masters(
    img: Image.Image,
    master_dir: Path,
    prefijo: str,
    ancho_mm: float,
    alto_mm: float,
    dpi: int = 300,
) -> dict[str, Path]:
    """Guarda TIFF LZW sRGB 300 ppp, JPEG q=96 4:4:4 sRGB 300 ppp y PDF en mm exactos."""
    master_dir.mkdir(parents=True, exist_ok=True)
    icc = _perfil_srgb()

    tif_path = master_dir / f"{prefijo}_{dpi}ppp.tif"
    jpg_path = master_dir / f"{prefijo}_{dpi}ppp.jpg"
    pdf_path = master_dir / f"{prefijo}.pdf"

    print(f"  Guardando TIFF sin pérdida: {tif_path.name} ({img.width}x{img.height})...")
    img.save(
        tif_path,
        format="TIFF",
        compression="tiff_lzw",
        dpi=(dpi, dpi),
        icc_profile=icc,
    )

    print(f"  Guardando JPEG calidad 96 (4:4:4, baseline): {jpg_path.name}...")
    img.save(
        jpg_path,
        format="JPEG",
        quality=96,
        subsampling=0,
        progressive=False,
        optimize=False,
        dpi=(dpi, dpi),
        icc_profile=icc,
    )

    print(f"  Envolviendo PDF exacto ({ancho_mm:.0f} x {alto_mm:.0f} mm): {pdf_path.name}...")
    c = pdf_canvas.Canvas(str(pdf_path), pagesize=(ancho_mm * mm, alto_mm * mm))
    c.setTitle(prefijo)
    c.setAuthor("Art Galápagos · SOS Galápagos · USFQ · Julián Maya")
    c.drawImage(str(jpg_path), 0, 0, width=ancho_mm * mm, height=alto_mm * mm)
    c.showPage()
    c.save()

    return {"tif": tif_path, "jpg": jpg_path, "pdf": pdf_path}


def guardar_vista(img: Image.Image, out_png: Path, ancho: int = 2000) -> None:
    """Guarda la vista de pantalla (2000 px de ancho)."""
    alto = int(round(img.height * (ancho / float(img.width))))
    vista = img.resize((ancho, alto), Image.Resampling.LANCZOS)
    vista.save(out_png, optimize=True)


def guardar_recortes(
    img: Image.Image,
    recortes_dir: Path,
    especificaciones: list[tuple[str, float, float]],
    w_crop: int = 1500,
    h_crop: int = 1000,
) -> list[Path]:
    """Extrae recortes de 1500 x 1000 px al 100 % del máster centrados en (fx, fy)."""
    recortes_dir.mkdir(parents=True, exist_ok=True)
    salidas = []
    for nombre, fx, fy in especificaciones:
        cx = int(round(fx * img.width))
        cy = int(round(fy * img.height))
        x0 = max(0, min(img.width - w_crop, cx - w_crop // 2))
        y0 = max(0, min(img.height - h_crop, cy - h_crop // 2))
        crop = img.crop((x0, y0, x0 + w_crop, y0 + h_crop))
        p = recortes_dir / nombre
        crop.save(p, optimize=True)
        salidas.append(p)
        print(f"  Recorte 100 %: {nombre} ({x0},{y0}) -> {crop.size}")
    return salidas


def montar_hoja_contacto(
    out_dir: Path,
    fuentes_dir: Path,
    items: list[tuple[str, str]],
) -> Path:
    """Crea hoja-de-contacto.png de 2000 px de ancho reuniendo las tres versiones."""
    W = 2000
    pad = 44
    gap = 34
    top_h = 110
    bot_h = 74
    bg = (242, 236, 224)
    tinta = (46, 33, 23)
    acento = (155, 61, 43)

    # Fila superior: v1 y v2 (horizontales) lado a lado; fila inferior o columna derecha: v3 (vertical)
    # Mejor composición equilibrada en 2000 px: las 3 en una sola fila con la misma altura visual!
    # v1 (1.414) + v2 (1.414) + v3 (0.707) => suma de aspectos = 3.535
    # Ancho útil = 2000 - 2*pad - 2*gap = 1844 => altura común = 1844 / 3.535 = 521 px!
    # O dos filas (v1 + v2 grandes arriba ~910 px cada una, v3 centrada abajo con ficha técnica)
    # Probemos fila única con altura generosa? No, en 2000 px de ancho, si v1 y v2 van arriba (940x665 cada una)
    # y v3 va abajo junto a un detalle ampliado, se ven ENORMES y clarísimas!
    # Siguiendo el estilo limpio de versiones-opus (una sola fila con etiquetas debajo, sin cajas extras):
    ims = [(lbl, Image.open(out_dir / fn).convert("RGB")) for fn, lbl in items]
    sum_ar = sum(im.width / float(im.height) for _, im in ims)
    usable_w = W - 2 * pad - gap * (len(ims) - 1)
    row_h = int(round(usable_w / sum_ar))
    H = top_h + row_h + bot_h + pad

    hoja = Image.new("RGB", (W, H), bg)
    draw = ImageDraw.Draw(hoja)
    f_tit = ImageFont.truetype(str(fuentes_dir / "IMFellDWPicaSC-Regular.ttf"), 34)
    f_sub = ImageFont.truetype(str(fuentes_dir / "IMFellDWPica-Italic.ttf"), 20)
    f_lbl = ImageFont.truetype(str(fuentes_dir / "IMFellDWPica-Regular.ttf"), 22)

    draw.text((pad, 30), "ART GALÁPAGOS · 04 · CARTA MARINA CON MONSTRUOS", font=f_tit, fill=tinta)
    draw.text((pad, 70), "Litografías abisales de Samuel Garman (Albatross, 1891 / 1899) · Tres versiones a 300 ppp", font=f_sub, fill=acento)

    cur_x = pad
    for lbl, im in ims:
        tw = int(round(row_h * (im.width / float(im.height))))
        th = row_h
        thumb = im.resize((tw, th), Image.Resampling.LANCZOS)
        # Sombra ligerísima de hoja sobre fondo neutro
        draw.rectangle([cur_x + 4, top_h + 5, cur_x + tw + 4, top_h + th + 5], fill=(210, 202, 188))
        hoja.paste(thumb, (cur_x, top_h))
        draw.rectangle([cur_x, top_h, cur_x + tw, top_h + th], outline=(165, 152, 134), width=1)
        draw.text((cur_x, top_h + th + 18), lbl, font=f_lbl, fill=tinta)
        cur_x += tw + gap

    out_path = out_dir / "hoja-de-contacto.png"
    hoja.save(out_path, optimize=True)
    return out_path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--version", choices=["v1", "v2", "v3", "todas"], default="todas")
    parser.add_argument("--escala", type=float, default=1.0, help="0.25 para prueba rápida, 1.0 para máster 300 ppp")
    parser.add_argument("--solo-vista", action="store_true", help="No guarda TIFF/PDF/recortes (solo prueba)")
    args = parser.parse_args()

    script_dir = Path(__file__).parent
    work_dir = Path(os.environ.get(
        "CARTA_WORK",
        os.environ.get("ARTE_TRABAJO", "trabajo") + "/04-carta-marina",
    ))
    dem_dir = Path(os.environ.get("GEODATOS_DESCARGAS", "geodatos/descargas") + "/dem")
    out_dir = Path(os.environ.get("ENTREGAS", "entregas") + "/posters/04-carta-marina-monstruos")
    out_dir.mkdir(parents=True, exist_ok=True)
    fuentes_dir = script_dir / "fuentes"
    especies_json = script_dir / "especies.json"

    stats_tot: dict[str, object] = {}

    if args.version in ("v1", "todas"):
        img, st = componer_carta_horizontal(work_dir, dem_dir, especies_json, fuentes_dir, modo="color", escala_salida=args.escala)
        stats_tot["v1"] = st
        if args.solo_vista:
            img.save(work_dir / "borrador_v1.png")
        else:
            guardar_vista(img, out_dir / "v1-carta-color.png", ancho=2000)
            guardar_masters(img, out_dir / "master", "carta-marina-color_A0", 1189.0, 841.0, dpi=300)
            guardar_recortes(img, out_dir / "recortes", [
                ("v1-linea-archipielago.png", 0.49, 0.52),
                ("v1-color-monstruo-mar.png", 0.17, 0.51),
                ("v1-texto-cartela-filacteria.png", 0.18, 0.17),
            ])
        del img
        gc.collect()

    if args.version in ("v2", "todas"):
        img, st = componer_carta_horizontal(work_dir, dem_dir, especies_json, fuentes_dir, modo="sepia", escala_salida=args.escala)
        stats_tot["v2"] = st
        if args.solo_vista:
            img.save(work_dir / "borrador_v2.png")
        else:
            guardar_vista(img, out_dir / "v2-monocroma-sepia.png", ancho=2000)
            guardar_masters(img, out_dir / "master", "carta-marina-sepia_A0", 1189.0, 841.0, dpi=300)
            guardar_recortes(img, out_dir / "recortes", [
                ("v2-linea-rosa-rumbos.png", 0.87, 0.80),
                ("v2-textura-serpiente-mar.png", 0.83, 0.21),
                ("v2-texto-escala-pie.png", 0.16, 0.90),
            ])
        del img
        gc.collect()

    if args.version in ("v3", "todas"):
        img, st = componer_abismo_vertical(work_dir, dem_dir, especies_json, fuentes_dir, escala_salida=args.escala)
        stats_tot["v3"] = st
        if args.solo_vista:
            img.save(work_dir / "borrador_v3.png")
        else:
            guardar_vista(img, out_dir / "v3-abismo-vertical.png", ancho=2000)
            guardar_masters(img, out_dir / "master", "carta-marina-abismo_A1", 594.0, 841.0, dpi=300)
            guardar_recortes(img, out_dir / "recortes", [
                ("v3-linea-archipielago-superficie.png", 0.50, 0.22),
                ("v3-color-peces-profundidad.png", 0.58, 0.62),
                ("v3-texto-cartela-brazas.png", 0.48, 0.10),
            ])
        del img
        gc.collect()

    if not args.solo_vista and args.version == "todas":
        montar_hoja_contacto(out_dir, fuentes_dir, [
            ("v1-carta-color.png", "v1 · Carta completa a color (A0)"),
            ("v2-monocroma-sepia.png", "v2 · Monocroma sepia (A0)"),
            ("v3-abismo-vertical.png", "v3 · Corte del abismo (A1)"),
        ])
        (work_dir / "stats_export.json").write_text(json.dumps(stats_tot, indent=2, ensure_ascii=False))
        print("¡Exportación completa finalizada!")


if __name__ == "__main__":
    main()
