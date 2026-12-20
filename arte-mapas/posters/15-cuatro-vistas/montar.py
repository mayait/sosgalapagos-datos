# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Montaje de las cuatro láminas colgadas juntas, vistas de 2000 px, hoja de contacto y recortes al 100 %."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from imprimir import FUENTE_DEFAULT, cargar_srgb_icc

Image.MAX_IMAGE_PIXELS = None


def montar_cuatro_juntas(
    rutas_tif: list[Path],
    ancho_total: int = 2000,
    fondo_hex: str = "#EAE6DC",
    marco_madera: bool = False,
) -> Image.Image:
    """Compone las cuatro láminas verticales colgadas juntas a la misma altura de horizonte."""
    assert len(rutas_tif) == 4
    n = 4
    margen_x = max(24, int(round(ancho_total * 0.036)))
    sep = max(14, int(round(ancho_total * 0.018)))
    w_lam = (ancho_total - 2 * margen_x - (n - 1) * sep) // n
    # Proporción A2/A3 exacta 1 : sqrt(2)
    h_lam = int(round(w_lam * (594.0 / 420.0)))
    margen_y = max(32, int(round(ancho_total * 0.048)))
    alto_total = h_lam + 2 * margen_y

    fondo = tuple(int(fondo_hex.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4))
    lienzo = Image.new("RGB", (ancho_total, alto_total), fondo)

    # Sombra suave de pared tras cada lámina (o marco fino de roble claro si se pide)
    radio_sombra = max(4, int(round(ancho_total * 0.005)))
    desp_y = max(2, int(round(ancho_total * 0.003)))
    desp_x = max(1, int(round(ancho_total * 0.0015)))

    for i, ruta in enumerate(rutas_tif):
        x0 = margen_x + i * (w_lam + sep)
        y0 = margen_y

        # Sombra proyectada discreta sobre la pared
        capa_sombra = Image.new("RGBA", (ancho_total, alto_total), (0, 0, 0, 0))
        d_s = ImageDraw.Draw(capa_sombra)
        d_s.rectangle(
            [x0 + desp_x, y0 + desp_y, x0 + w_lam + desp_x, y0 + h_lam + desp_y],
            fill=(42, 39, 34, 42),
        )
        capa_sombra = capa_sombra.filter(ImageFilter.GaussianBlur(radius=radio_sombra))
        lienzo = Image.alpha_composite(lienzo.convert("RGBA"), capa_sombra).convert("RGB")

        im = Image.open(ruta).convert("RGB")
        im_r = im.resize((w_lam, h_lam), Image.LANCZOS)
        lienzo.paste(im_r, (x0, y0))

        # Filete finísimo de borde de hoja de papel
        d = ImageDraw.Draw(lienzo)
        d.rectangle([x0, y0, x0 + w_lam - 1, y0 + h_lam - 1], outline=(208, 202, 190), width=1)

    return lienzo


def guardar_cuatro_juntas(
    rutas_tif_a2: list[Path],
    ruta_vista_2000: Path,
    base_master: Path | None = None,
) -> None:
    """Guarda la vista de 2000 px de las cuatro láminas colgadas juntas y opcionalmente su máster de alta calidad."""
    srgb = cargar_srgb_icc()
    vista = montar_cuatro_juntas(rutas_tif_a2, ancho_total=2000)
    vista.save(ruta_vista_2000, icc_profile=srgb)

    if base_master is not None:
        grande = montar_cuatro_juntas(rutas_tif_a2, ancho_total=6400)
        tif = base_master.parent / f"{base_master.name}_6400px_300ppp.tif"
        jpg = base_master.parent / f"{base_master.name}_6400px_300ppp.jpg"
        grande.save(tif, compression="tiff_adobe_deflate", dpi=(300, 300), icc_profile=srgb)
        im_t = Image.open(tif)
        im_t.load()
        im_t.save(jpg, quality=96, subsampling=0, progressive=False, dpi=(300, 300), icc_profile=srgb)


def guardar_hoja_de_contacto(
    filas: list[tuple[str, str, Path]],
    ruta_salida: Path,
    ruta_fuente: Path = FUENTE_DEFAULT,
) -> None:
    """Crea hoja-de-contacto.png (2000 px de ancho) con las tres versiones apiladas y rotuladas."""
    ancho = 2000
    margen = 48
    ancho_img = ancho - 2 * margen
    f_tit = ImageFont.truetype(str(ruta_fuente), 26)
    f_sub = ImageFont.truetype(str(ruta_fuente), 17)
    f_cab = ImageFont.truetype(str(ruta_fuente), 34)
    f_cab_sub = ImageFont.truetype(str(ruta_fuente), 18)

    bloques = []
    for titulo, sub, ruta in filas:
        im = Image.open(ruta).convert("RGB")
        h_n = int(round(im.height * (ancho_img / im.width)))
        bloques.append((titulo, sub, im.resize((ancho_img, h_n), Image.LANCZOS)))

    alto_cab = 112
    alto_etq = 58
    sep_bloques = 34
    alto_total = alto_cab + sum(b[2].height + alto_etq + sep_bloques for b in bloques) + 28

    hoja = Image.new("RGB", (ancho, alto_total), (246, 243, 236))
    draw = ImageDraw.Draw(hoja)
    draw.text((margen, 30), "15 · Cuatro vistas — Galápagos en cuatro luces", fill=(47, 74, 99), font=f_cab)
    draw.text(
        (margen, 76),
        "Art Galápagos · Serie de cuatro estampas verticales (A2 y A3 a 300 ppp) con horizonte compartido a un tercio de altura",
        fill=(95, 92, 86),
        font=f_cab_sub,
    )
    draw.line([(margen, 106), (ancho - margen, 106)], fill=(208, 202, 190), width=1)

    y = alto_cab + 18
    for titulo, sub, im in bloques:
        hoja.paste(im, (margen, y))
        draw.rectangle([margen, y, margen + im.width - 1, y + im.height - 1], outline=(206, 200, 188), width=1)
        y += im.height + 12
        draw.text((margen, y), titulo, fill=(45, 58, 72), font=f_tit)
        draw.text((margen, y + 32), sub, fill=(105, 101, 95), font=f_sub)
        y += alto_etq + sep_bloques

    hoja.save(ruta_salida, icc_profile=cargar_srgb_icc())


def extraer_recorte_100(ruta_tif: Path, cx: int, cy: int, ruta_salida: Path, w: int = 1500, h: int = 1000) -> None:
    """Extrae un recorte exacto de 1500 x 1000 px al 100 % del máster A2 sin reescalar."""
    im = Image.open(ruta_tif)
    x0 = max(0, min(im.width - w, cx - w // 2))
    y0 = max(0, min(im.height - h, cy - h // 2))
    rec = im.crop((x0, y0, x0 + w, y0 + h))
    ruta_salida.parent.mkdir(parents=True, exist_ok=True)
    rec.save(ruta_salida, icc_profile=cargar_srgb_icc())
