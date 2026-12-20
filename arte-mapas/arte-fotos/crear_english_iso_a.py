# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Edición en inglés «Living Archive · Galápagos» (ISO A nativo: 4961 × 7016 px, 300 DPI).

Cinco pósters de galería diseñados para impresión en formatos grandes (A3, A2, A1, A0),
combinando fotografías/láminas históricas REALES en dominio público con elementos
modernos (colorización, paisajes contemporáneos, relieve 3D real y serigrafía Pop Art),
cada uno con una **historia curatorial concisa en inglés** en la parte inferior.

Uso:
  geodatos/.venv/bin/python -I arte-fotos/crear_english_iso_a.py
"""
import gc
from pathlib import Path
import shutil
import sys
import textwrap

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import binary_closing, binary_fill_holes, gaussian_filter

Image.MAX_IMAGE_PIXELS = None

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

from componer_helpers import (  # noqa: E402
    DESCARGAS,
    SALIDAS,
    TRABAJO,
    ajustar_cover,
    cargar_fuente,
    dibujar_marcas_registro,
    dibujar_rosa_nautica,
    duotono,
    grano_papel,
    limpiar_polvo_placa,
    normalizar_contraste,
    texto_espaciado,
    tritono,
)

# Importar helpers de serigrafía Pop Art desde crear_warhol (sin ejecutar main)
import crear_warhol as cw  # noqa: E402

W, H = 4961, 7016  # ISO A exacto (1:sqrt(2)): A3=424 DPI, A2=300 DPI, A1=212 DPI, A0=150 DPI
NB = TRABAJO / "nb"
FULL = DESCARGAS / "full"
OUT_DIR = SALIDAS / "english_iso_a"
PDF_A2 = OUT_DIR / "pdf_a2"
PDF_A0 = OUT_DIR / "pdf_a0"
VISTA_SOL_NPY = AQUI.parent / "arte-mapas" / "volcanes-del-oeste" / "trabajo" / "renders" / "vista_sol.npy"


def _ruta(nombre: str) -> Path:
    fp = FULL / nombre
    return fp if fp.exists() else DESCARGAS / nombre


def _aplicar_grano_hd(rgb_f: np.ndarray, fuerza: float = 0.015, semilla: int = 42, sigma: float = 1.25) -> np.ndarray:
    h, w, _ = rgb_f.shape
    g = grano_papel(h, w, fuerza=fuerza, semilla=semilla, sigma=sigma)
    rgb_f += g[:, :, None]
    np.clip(rgb_f, 0.0, 1.0, out=rgb_f)
    return rgb_f


def _cover_nb(img: Image.Image, tw: int, th: int, ax: float = 0.5, ay: float = 0.5) -> Image.Image:
    im = ajustar_cover(img, tw, th, ax=ax, ay=ay)
    return im.filter(ImageFilter.UnsharpMask(radius=1.2, percent=52, threshold=2))


def _dibujar_parrafo(
    draw: ImageDraw.ImageDraw,
    texto: str,
    x: int,
    y: int,
    max_w: int,
    fuente,
    fill,
    interlineado: int = 74,
    alinear: str = "center",
) -> int:
    """Ajusta y dibuja un párrafo editorial legible en inglés y devuelve la coordenada y final."""
    palabras = texto.split()
    lineas = []
    actual = ""
    for p in palabras:
        prueba = f"{actual} {p}".strip()
        if draw.textlength(prueba, font=fuente) <= max_w or not actual:
            actual = prueba
        else:
            lineas.append(actual)
            actual = p
    if actual:
        lineas.append(actual)

    cy = y
    for ln in lineas:
        if alinear == "center":
            lw = draw.textlength(ln, font=fuente)
            draw.text((x - lw / 2.0, cy), ln, font=fuente, fill=fill)
        elif alinear == "right":
            lw = draw.textlength(ln, font=fuente)
            draw.text((x - lw, cy), ln, font=fuente, fill=fill)
        else:
            draw.text((x, cy), ln, font=fuente, fill=fill)
        cy += interlineado
    return cy


def _dibujar_pie_historia(
    draw: ImageDraw.ImageDraw,
    y_regla: int,
    titulo_historia: str,
    historia: str,
    col_izq_lbl: str,
    col_izq_1: str,
    col_izq_2: str,
    col_der_lbl: str,
    col_der_1: str,
    col_der_2: str,
    color_tit,
    color_txt,
    color_sub,
    color_acento,
    color_regla,
    serie_tag: str,
):
    """Bloque curatorial unificado en inglés: regla, título, historia legible, créditos y pie."""
    mx = 320
    draw.line((mx, y_regla, W - mx, y_regla), fill=color_regla, width=4)
    draw.rectangle((W // 2 - 96, y_regla - 7, W // 2 + 96, y_regla + 7), fill=color_acento)

    # Título de la historia
    texto_espaciado(
        draw,
        (W // 2, y_regla + 72),
        titulo_historia,
        cargar_fuente("OldStandard-Italic.ttf", 104),
        color_tit,
        espacio=2.5,
        alinear="center",
    )

    # Párrafo curatorial en inglés (tipografía generosa, cómoda en A3, A2, A1 y A0)
    f_story = cargar_fuente("OldStandard-Regular.ttf", 68)
    y_end = _dibujar_parrafo(
        draw,
        historia,
        W // 2,
        y_regla + 235,
        max_w=W - mx * 2 - 120,
        fuente=f_story,
        fill=color_txt,
        interlineado=98,
        alinear="center",
    )

    # Pequeño ornamento geométrico centrado bajo la historia para equilibrar el tercio inferior
    y_orn = y_end + 110
    draw.line((W // 2 - 210, y_orn, W // 2 - 34, y_orn), fill=color_regla, width=2)
    draw.line((W // 2 + 34, y_orn, W // 2 + 210, y_orn), fill=color_regla, width=2)
    draw.polygon([(W // 2, y_orn - 14), (W // 2 + 14, y_orn), (W // 2, y_orn + 14), (W // 2 - 14, y_orn)], fill=color_acento)

    # Dos columnas de metadatos / licencias
    yc = max(y_orn + 130, H - 640)
    f_lbl = cargar_fuente("Jost-500-Medium.ttf", 40)
    f_txt = cargar_fuente("OldStandard-Regular.ttf", 47)

    texto_espaciado(draw, (mx, yc), col_izq_lbl, f_lbl, color_acento, espacio=7)
    draw.text((mx, yc + 64), col_izq_1, font=f_txt, fill=color_tit)
    draw.text((mx, yc + 128), col_izq_2, font=f_txt, fill=color_sub)

    texto_espaciado(draw, (W - mx, yc), col_der_lbl, f_lbl, color_acento, espacio=7, alinear="right")
    draw.text((W - mx - draw.textlength(col_der_1, font=f_txt), yc + 64), col_der_1, font=f_txt, fill=color_tit)
    draw.text((W - mx - draw.textlength(col_der_2, font=f_txt), yc + 128), col_der_2, font=f_txt, fill=color_sub)

    # Pie institucional
    yf = H - 255
    draw.line((mx, yf - 48, W - mx, yf - 48), fill=color_regla, width=2)
    f_foot = cargar_fuente("Jost-400-Book.ttf", 36)
    texto_espaciado(draw, (mx, yf), "SOS GALAPAGOS · USFQ · CC BY 4.0 (INTERVENTION)", f_foot, color_sub, espacio=7)
    texto_espaciado(draw, (W - mx, yf), serie_tag, f_foot, color_sub, espacio=7, alinear="right")


# ---------------------------------------------------------------------------
# EN 01 · EL PROGRESO · 1888 -> TODAY (Diagonal Rephotography Blend)
# ---------------------------------------------------------------------------
def en_01_el_progreso():
    print("→ [EN 01/05] El Progreso (1888 → Today)...")
    bg_rgb = (239, 232, 219)
    papel = np.full((H, W, 3), np.array(bg_rgb, np.float32) / 255.0, dtype=np.float32)

    ep_full = Image.open(_ruta("el_progreso_1888.jpg")).convert("RGB")
    sw, sh = ep_full.size
    sx, sy = sw / 3840.0, sh / 3235.0
    ep_inner = ep_full.crop((int(258 * sx), int(200 * sy), int(3458 * sx), int(2768 * sy)))
    nota_pencil = ep_full.crop((int(1410 * sx), int(2810 * sy), int(3790 * sx), int(3190 * sy)))

    modern = Image.open(NB / "el_progreso_modern.jpg").convert("RGB")

    marco_w, marco_h = 4320, 3440
    x0, y0 = (W - marco_w) // 2, 920

    ep_fit = ajustar_cover(ep_inner, marco_w, marco_h, ax=0.5, ay=0.5)
    mod_fit = _cover_nb(modern, marco_w, marco_h, ax=0.5, ay=0.45)

    ep_l = normalizar_contraste(np.asarray(ep_fit.convert("L"), dtype=np.float32) / 255.0, 1.5, 98.8)
    sepia = tritono(ep_l, (0.18, 0.14, 0.11), (0.56, 0.47, 0.37), (0.95, 0.90, 0.81), 0.52)
    mod_arr = np.clip((np.asarray(mod_fit, dtype=np.float32) / 255.0) * np.array([1.02, 1.00, 0.95], np.float32), 0.0, 1.0)

    yy, xx = np.mgrid[0:marco_h, 0:marco_w].astype(np.float32)
    d = (xx / marco_w - 0.50) * 1.15 - (yy / marco_h - 0.46) * 0.92
    mask_mod = np.clip((d + 0.004) / 0.008, 0.0, 1.0)[:, :, None]
    comp = sepia * (1.0 - mask_mod) + mod_arr * mask_mod
    costura = np.exp(-((d) / 0.0022) ** 2)[:, :, None]
    comp = comp * (1.0 - costura * 0.92) + np.array([0.96, 0.93, 0.86], np.float32)[None, None, :] * (costura * 0.92)

    papel[y0 : y0 + marco_h, x0 : x0 + marco_w] = comp

    # Caligrafía original a lápiz de 1888 integrada limpiamente bajo la foto
    nota_w = 2120
    nota_h = int(round(nota_pencil.height * nota_w / nota_pencil.width))
    nota_rs = nota_pencil.resize((nota_w, nota_h), Image.Resampling.LANCZOS).convert("L")
    nota_arr = normalizar_contraste(np.asarray(nota_rs, dtype=np.float32) / 255.0, 2.0, 72.0)
    nota_arr = np.clip((nota_arr - 0.10) / 0.85, 0.0, 1.0)
    ny_g, nx_g = np.mgrid[0:nota_h, 0:nota_w].astype(np.float32)
    fade = (
        np.clip(nx_g / 140.0, 0, 1) * np.clip((nota_w - 1 - nx_g) / 140.0, 0, 1)
        * np.clip(ny_g / 55.0, 0, 1) * np.clip((nota_h - 1 - ny_g) / 55.0, 0, 1)
    )
    nota_arr = 1.0 - (1.0 - nota_arr) * fade
    nota_rgb = duotono(nota_arr, (0.24, 0.19, 0.15), (1.0, 1.0, 1.0), gamma=0.90)
    nx0, ny0 = (W - nota_w) // 2, y0 + marco_h + 70
    papel[ny0 : ny0 + nota_h, nx0 : nx0 + nota_w] *= np.clip(nota_rgb, 0.0, 1.0)

    _aplicar_grano_hd(papel, fuerza=0.016, semilla=23)
    img = Image.fromarray((papel * 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(img)

    ink, ink2, olive, rule = (43, 36, 30), (104, 91, 76), (62, 96, 62), (168, 154, 134)

    draw.line((320, 270, W - 320, 270), fill=rule, width=4)
    texto_espaciado(draw, (320, 318), "LIVING ARCHIVE · GALAPAGOS", cargar_fuente("Jost-500-Medium.ttf", 52), ink2, espacio=12)
    texto_espaciado(draw, (W - 320, 318), "PLATE I / V", cargar_fuente("Jost-400-Book.ttf", 48), olive, espacio=10, alinear="right")

    texto_espaciado(draw, (W // 2, 465), "EL PROGRESO", cargar_fuente("CormorantGaramond-SemiBold.ttf", 274), ink, espacio=24, alinear="center")
    texto_espaciado(draw, (W // 2, 765), "SAN CRISTOBAL (CHATHAM ISLAND)  ·  1888  —  TODAY", cargar_fuente("Jost-400-Book.ttf", 48), olive, espacio=13, alinear="center")

    draw.rectangle((x0 - 4, y0 - 4, x0 + marco_w + 4, y0 + marco_h + 4), outline=ink2, width=4)
    dibujar_marcas_registro(draw, (x0, y0, x0 + marco_w, y0 + marco_h), rule, largo=54, sep=34, ancho=4)

    # Etiquetas de época sobre el corte
    draw.rectangle((x0 + 68, y0 + marco_h - 172, x0 + 620, y0 + marco_h - 66), fill=(36, 30, 25))
    texto_espaciado(draw, (x0 + 344, y0 + marco_h - 144), "1888 · ARCHIVE", cargar_fuente("Jost-500-Medium.ttf", 42), (242, 234, 220), espacio=7, alinear="center")
    draw.rectangle((x0 + marco_w - 660, y0 + 66, x0 + marco_w - 68, y0 + 172), fill=(32, 58, 42))
    texto_espaciado(draw, (x0 + marco_w - 364, y0 + 94), "MODERN COLOR VISION", cargar_fuente("Jost-500-Medium.ttf", 40), (242, 238, 228), espacio=6, alinear="center")

    story = (
        "Taken in April 1888 during the voyage of the U.S. Fish Commission steamer Albatross, "
        "this is among the earliest surviving photographs of human settlement in Galapagos. "
        "It records Hacienda El Progreso, Manuel J. Cobos’s sugar plantation in the highlands of "
        "San Cristobal. Today the thatched huts are gone, yet the same volcanic ridge still rises "
        "beneath lush modern emerald pastures."
    )
    _dibujar_pie_historia(
        draw,
        y_regla=ny0 + nota_h + 62,
        titulo_historia="A window onto the earliest settlement",
        historia=story,
        col_izq_lbl="ARCHIVAL SOURCE",
        col_izq_1="U.S. Fish Commission · USS Albatross (1888)",
        col_izq_2="NARA / DPLA · Public Domain · 00° 54' S, 89° 33' W",
        col_der_lbl="MODERN INTERVENTION",
        col_der_1="Diagonal rephotography blend (Nano Banana)",
        col_der_2="Original 1888 pencil mount inscription preserved",
        color_tit=ink,
        color_txt=(52, 44, 36),
        color_sub=ink2,
        color_acento=olive,
        color_regla=rule,
        serie_tag="ENGLISH EDITION · ISO A MASTER",
    )

    out = OUT_DIR / "EN_01_el_progreso_1888.png"
    img.save(out, dpi=(300, 300), compress_level=3)
    del papel, img, comp, ep_full
    gc.collect()
    return out


# ---------------------------------------------------------------------------
# EN 02 · AMBLYRHYNCHUS · 1933 (Selective Biological Colorization)
# ---------------------------------------------------------------------------
def en_02_iguana():
    print("→ [EN 02/05] Amblyrhynchus (1933 Glass Plate × Color)...")
    bg_rgb = (18, 23, 27)
    papel = np.full((H, W, 3), np.array(bg_rgb, np.float32) / 255.0, dtype=np.float32)

    orig_full = Image.open(_ruta("iguana_1933.jpg")).convert("L")
    sw, sh = orig_full.size
    sx, sy = sw / 3840.0, sh / 2823.0
    orig_crop = orig_full.crop((int(105 * sx), int(95 * sy), int(3680 * sx), int(2690 * sy)))

    marco_w, marco_h = 4320, 3440
    x0, y0 = (W - marco_w) // 2, 860

    ig_bn_rs = ajustar_cover(orig_crop, marco_w, marco_h, ax=0.48, ay=0.48)
    orig_u8 = limpiar_polvo_placa(np.asarray(ig_bn_rs), umbral=44.0, radio=5)
    orig_luma = normalizar_contraste(orig_u8.astype(np.float32) / 255.0, 1.2, 99.2)
    bn_y = orig_luma * 255.0

    ig_col_img = _cover_nb(Image.open(NB / "iguana_color.jpg").convert("RGB"), marco_w, marco_h, ax=0.48, ay=0.48)
    col_ycbcr = np.asarray(ig_col_img.convert("YCbCr"), dtype=np.float32)
    y_hib = np.clip(0.70 * bn_y + 0.30 * col_ycbcr[:, :, 0], 0, 255)
    cb = np.clip(128.0 + (col_ycbcr[:, :, 1] - 128.0) * 1.20, 0, 255)
    cr = np.clip(128.0 + (col_ycbcr[:, :, 2] - 128.0) * 1.20, 0, 255)
    col_sharp = np.asarray(Image.fromarray(np.stack([y_hib, cb, cr], -1).astype(np.uint8), mode="YCbCr").convert("RGB"), dtype=np.float32) / 255.0

    arch_silver = duotono(orig_luma, (0.09, 0.095, 0.105), (0.91, 0.88, 0.82), gamma=0.98)

    corte_x = int(marco_w * 0.375)
    xs = np.arange(marco_w, dtype=np.float32)[None, :]
    blend = np.clip((xs - (corte_x - 3.0)) / 6.0, 0.0, 1.0)[:, :, None]
    comp = arch_silver * (1.0 - blend) + col_sharp * blend

    yy, xx = np.mgrid[0:marco_h, 0:marco_w].astype(np.float32)
    r2 = ((xx - marco_w * 0.5) / (marco_w * 0.65)) ** 2 + ((yy - marco_h * 0.5) / (marco_h * 0.65)) ** 2
    comp *= np.clip(1.0 - 0.18 * r2, 0.72, 1.0)[:, :, None]

    papel[y0 : y0 + marco_h, x0 : x0 + marco_w] = comp
    _aplicar_grano_hd(papel, fuerza=0.014, semilla=11)

    img = Image.fromarray((papel * 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(img)

    cream, slate, terra, rule = (237, 230, 218), (168, 174, 176), (206, 114, 86), (92, 102, 106)

    draw.line((320, 270, W - 320, 270), fill=rule, width=4)
    texto_espaciado(draw, (320, 318), "LIVING ARCHIVE · GALAPAGOS", cargar_fuente("Jost-500-Medium.ttf", 52), slate, espacio=12)
    texto_espaciado(draw, (W - 320, 318), "PLATE II / V", cargar_fuente("Jost-400-Book.ttf", 48), terra, espacio=10, alinear="right")
    texto_espaciado(draw, (W // 2, 480), "AMBLYRHYNCHUS", cargar_fuente("CormorantGaramond-SemiBold.ttf", 256), cream, espacio=22, alinear="center")

    draw.rectangle((x0 - 4, y0 - 4, x0 + marco_w + 4, y0 + marco_h + 4), outline=rule, width=4)
    dibujar_marcas_registro(draw, (x0, y0, x0 + marco_w, y0 + marco_h), (120, 130, 134), largo=54, sep=34, ancho=4)

    cx_abs = x0 + corte_x
    draw.line((cx_abs, y0 - 40, cx_abs, y0 + marco_h + 40), fill=cream, width=4)
    draw.ellipse((cx_abs - 10, y0 - 50, cx_abs + 10, y0 - 30), fill=terra)
    texto_espaciado(draw, (cx_abs - 42, y0 + marco_h + 62), "1933 GLASS PLATE NEGATIVE", cargar_fuente("Jost-400-Book.ttf", 40), slate, espacio=6, alinear="right")
    texto_espaciado(draw, (cx_abs + 42, y0 + marco_h + 62), "BIOLOGICAL COLORIZATION · 2026", cargar_fuente("Jost-400-Book.ttf", 40), terra, espacio=6, alinear="left")

    story = (
        "Exposed on a glass-plate negative in 1933 by the Parisian press agency Agence Rol, "
        "this stark close-up recorded a Galapagos marine iguana (Amblyrhynchus cristatus) "
        "brought to the London Zoo—a rare encounter with Darwin’s 'imps of darkness' for "
        "interwar Europe. Here, its original optical grain meets biologically guided color: "
        "volcanic obsidian, salt-crusted spines, and warm terracotta undertones."
    )
    _dibujar_pie_historia(
        draw,
        y_regla=y0 + marco_h + 235,
        titulo_historia="Silver gelatin meets living color",
        historia=story,
        col_izq_lbl="ARCHIVAL SOURCE",
        col_izq_1="Agence Rol, neg. 176863 (1933) · BnF / Gallica",
        col_izq_2="Public Domain · Original 8940 × 6573 px glass plate",
        col_der_lbl="MODERN INTERVENTION",
        col_der_1="Chroma transfer (Nano Banana) over 1933 luminance",
        col_der_2="Handwritten negative mark 176863 preserved",
        color_tit=cream,
        color_txt=(218, 212, 202),
        color_sub=slate,
        color_acento=terra,
        color_regla=rule,
        serie_tag="ENGLISH EDITION · ISO A MASTER",
    )

    out = OUT_DIR / "EN_02_amblyrhynchus_1933.png"
    img.save(out, dpi=(300, 300), compress_level=3)
    del papel, img, comp, orig_full
    gc.collect()
    return out


# ---------------------------------------------------------------------------
# EN 03 · SEYMOUR BAY · 1942 (Maritime Time-Blend + Nautical Grid)
# ---------------------------------------------------------------------------
def en_03_seymour():
    print("→ [EN 03/05] Seymour Bay (1942 Navy Archive × Modern Pacific)...")
    bg_rgb = (13, 32, 46)
    papel = np.full((H, W, 3), np.array(bg_rgb, np.float32) / 255.0, dtype=np.float32)

    pby_raw = Image.open(_ruta("pby5_1942.jpg")).convert("L")
    oc_raw = Image.open(NB / "ocean_modern.jpg").convert("RGB")

    marco_w, marco_h = 4320, 3440
    x0, y0 = (W - marco_w) // 2, 860

    pby_fit = ajustar_cover(pby_raw, marco_w, marco_h, ax=0.50, ay=0.55)
    oc_fit = _cover_nb(oc_raw, marco_w, marco_h, ax=0.50, ay=0.50)

    pby_l = normalizar_contraste(np.asarray(pby_fit, dtype=np.float32) / 255.0, 1.5, 99.0)
    oc_arr = np.asarray(oc_fit, dtype=np.float32) / 255.0

    yy, xx = np.mgrid[0:marco_h, 0:marco_w].astype(np.float32)
    xn, yn = xx / marco_w, yy / marco_h
    m_plane = np.exp(-1.55 * (((xn - 0.56) / 0.34) ** 2 + ((yn - 0.52) / 0.24) ** 2) ** 1.35)
    m_boat = np.exp(-1.60 * (((xn - 0.20) / 0.22) ** 2 + ((yn - 0.69) / 0.14) ** 2) ** 1.45)
    m_subject = np.clip(np.maximum(m_plane, m_boat) * 1.18, 0.0, 1.0)

    ocean_blend = np.clip(oc_arr * (0.76 + 0.38 * (pby_l[:, :, None] - 0.35)), 0.0, 1.0)
    pby_plate = duotono(pby_l, (0.04, 0.11, 0.17), (0.97, 0.96, 0.92), gamma=0.92)
    comp = ocean_blend * (1.0 - m_subject[:, :, None] * 0.92) + pby_plate * (m_subject[:, :, None] * 0.92)
    espuma = np.clip((pby_l - 0.72) / 0.28, 0.0, 1.0) * m_subject
    comp = np.clip(comp + espuma[:, :, None] * np.array([0.16, 0.18, 0.17], np.float32), 0.0, 1.0)

    papel[y0 : y0 + marco_h, x0 : x0 + marco_w] = comp
    _aplicar_grano_hd(papel, fuerza=0.015, semilla=37)

    img = Image.fromarray((papel * 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(img, "RGBA")

    ivory, turq, slate = (240, 236, 224), (98, 198, 206), (148, 178, 192)
    line_a = ivory + (96,)
    turq_a = turq + (135,)

    draw.line((320, 270, W - 320, 270), fill=turq_a, width=4)
    texto_espaciado(draw, (320, 318), "LIVING ARCHIVE · GALAPAGOS", cargar_fuente("Jost-500-Medium.ttf", 52), slate, espacio=12)
    texto_espaciado(draw, (W - 320, 318), "PLATE III / V", cargar_fuente("Jost-400-Book.ttf", 48), turq, espacio=10, alinear="right")
    texto_espaciado(draw, (W // 2, 480), "SEYMOUR BAY · 1942", cargar_fuente("OldStandard-Bold.ttf", 228), ivory, espacio=16, alinear="center")

    # Retícula náutica y rosa de los vientos
    cx_p, cy_p = x0 + int(marco_w * 0.56), y0 + int(marco_h * 0.51)
    for rad, col, wl in [(815, line_a, 4), (908, (98, 198, 206, 115), 2)]:
        draw.ellipse((cx_p - rad, cy_p - rad, cx_p + rad, cy_p + rad), outline=col, width=wl)
    for deg in range(0, 360, 15):
        ang = np.deg2rad(deg)
        r_in, r_out = 815, (864 if deg % 45 == 0 else 840)
        draw.line((cx_p + r_in * np.cos(ang), cy_p + r_in * np.sin(ang), cx_p + r_out * np.cos(ang), cy_p + r_out * np.sin(ang)), fill=ivory + (170,), width=4 if deg % 45 == 0 else 2)
    draw.line((x0, cy_p, cx_p - 928, cy_p), fill=line_a, width=2)
    draw.line((cx_p + 928, cy_p, x0 + marco_w, cy_p), fill=line_a, width=2)
    draw.line((cx_p, y0, cx_p, cy_p - 928), fill=line_a, width=2)
    draw.line((cx_p, cy_p + 928, cx_p, y0 + marco_h), fill=line_a, width=2)

    dibujar_rosa_nautica(draw, x0 + 300, y0 + 300, 156, ivory + (225,), ancho=6)
    draw.rounded_rectangle((x0 + 132, y0 + 474, x0 + 468, y0 + 618), radius=12, fill=(13, 32, 46, 175))
    texto_espaciado(draw, (x0 + 300, y0 + 492), "00° 26' S", cargar_fuente("Jost-400-Book.ttf", 40), ivory + (235,), espacio=6, alinear="center")
    texto_espaciado(draw, (x0 + 300, y0 + 550), "90° 17' W", cargar_fuente("Jost-400-Book.ttf", 40), turq + (240,), espacio=6, alinear="center")

    draw.rounded_rectangle((cx_p - 540, cy_p - 1018, cx_p + 540, cy_p - 938), radius=8, fill=(13, 32, 46, 175))
    texto_espaciado(draw, (cx_p, cy_p - 1002), "PBY-5 CATALINA · VP-52 · 17 JAN 1942", cargar_fuente("Jost-500-Medium.ttf", 40), ivory + (240,), espacio=7, alinear="center")

    draw.rectangle((x0 - 4, y0 - 4, x0 + marco_w + 4, y0 + marco_h + 4), outline=slate + (140,), width=4)
    dibujar_marcas_registro(draw, (x0, y0, x0 + marco_w, y0 + marco_h), turq + (165,), largo=54, sep=34, ancho=4)

    story = (
        "On January 17, 1942—just weeks after Pearl Harbor—a U.S. Navy Consolidated PBY-5 "
        "Catalina flying boat from Patrol Squadron 52 went down off Seymour Bay near Baltra "
        "Island, where wartime crews operated the strategic airbase guarding the Panama Canal. "
        "Emerging here inside vivid modern Pacific swells, the small rescue boat and sinking "
        "wing preserve a fleeting WWII moment beneath timeless equatorial light."
    )
    _dibujar_pie_historia(
        draw,
        y_regla=y0 + marco_h + 235,
        titulo_historia="Echoes of 1942 in the living Pacific",
        historia=story,
        col_izq_lbl="ARCHIVAL SOURCE",
        col_izq_1="U.S. Navy · Patrol Squadron 52 (17 Jan 1942)",
        col_izq_2="Public Domain · Original 5792 × 4357 px print",
        col_der_lbl="MODERN INTERVENTION",
        col_der_1="Time-blend into modern ocean swell (Nano Banana)",
        col_der_2="Contemporary bearing reticle & compass rose",
        color_tit=ivory,
        color_txt=(222, 226, 226),
        color_sub=slate,
        color_acento=turq,
        color_regla=(98, 198, 206, 130),
        serie_tag="ENGLISH EDITION · ISO A MASTER",
    )

    out = OUT_DIR / "EN_03_seymour_1942.png"
    img.convert("RGB").save(out, dpi=(300, 300), compress_level=3)
    del papel, img, comp, pby_raw
    gc.collect()
    return out


# ---------------------------------------------------------------------------
# EN 04 · CHELONOIDIS · 1917 (Antique Plate × Real 3D Volcanoes × Flora)
# ---------------------------------------------------------------------------
def _aislar_caparazon(crop_rgb: np.ndarray, umbral: float = 215.0) -> np.ndarray:
    raw = crop_rgb.mean(axis=2) < umbral
    filled = binary_fill_holes(binary_closing(raw, iterations=9))
    return np.clip(gaussian_filter(filled.astype(np.float32), sigma=1.6), 0.0, 1.0)


def en_04_chelonoidis():
    print("→ [EN 04/05] Chelonoidis (1917 Plate × Real 3D Calderas)...")
    bg_rgb = (242, 235, 222)
    papel = np.full((H, W, 3), np.array(bg_rgb, np.float32) / 255.0, dtype=np.float32)

    p_arr = np.asarray(Image.open(DESCARGAS / "tortuga_1917.jpg").convert("RGB"), dtype=np.float32)
    b1 = p_arr[200:1205, 495:1810]
    b2 = p_arr[1220:1880, 445:1835]  # sin el "2" impreso
    b3 = p_arr[1875:2945, 485:1840]

    m1, m2, m3 = _aislar_caparazon(b1, 215.0), _aislar_caparazon(b2, 214.0), _aislar_caparazon(b3, 214.0)

    # Dorsal: textura moderna lava/flora/poza turquesa (Nano Banana)
    inlay_nb = Image.open(NB / "tortoise_inlay.jpg").convert("RGB")
    inlay1 = np.asarray(_cover_nb(inlay_nb, b1.shape[1], b1.shape[0]), dtype=np.float32) / 255.0
    b1_l = normalizar_contraste(b1.mean(axis=2) / 255.0, 2.0, 96.0)
    s1 = np.clip(inlay1 * (0.62 + 0.72 * b1_l[:, :, None]) + 0.08 * b1_l[:, :, None], 0.0, 1.0)
    s1 = np.clip(s1 + (np.clip((b1_l - 0.68) / 0.30, 0.0, 1.0) * m1)[:, :, None] * np.array([0.22, 0.20, 0.16], np.float32), 0.0, 1.0)

    # Perfil: render 3D REAL de las calderas volcánicas de Isabela y Fernandina
    vs = np.rot90(np.load(VISTA_SOL_NPY).astype(np.float32))
    vs_n = normalizar_contraste(vs, 2.0, 99.0)
    vs_fit = np.asarray(ajustar_cover(Image.fromarray((vs_n * 255).astype(np.uint8)), b2.shape[1], b2.shape[0], ax=0.5, ay=0.45), dtype=np.float32) / 255.0
    rel_rgb = tritono(vs_fit, (0.17, 0.14, 0.18), (0.64, 0.45, 0.37), (0.97, 0.90, 0.78), 0.48)
    b2_l = normalizar_contraste(b2.mean(axis=2) / 255.0, 2.0, 96.0)
    s2 = np.clip(rel_rgb * (0.64 + 0.62 * b2_l[:, :, None]), 0.0, 1.0)
    s2 = np.clip(s2 + (np.clip((b2_l - 0.74) / 0.25, 0.0, 1.0) * m2)[:, :, None] * np.array([0.28, 0.24, 0.19], np.float32), 0.0, 1.0)

    # Plastrón "4476": pura tinta sepia-grafito de 1917
    b3_l = normalizar_contraste(b3.mean(axis=2) / 255.0, 2.0, 96.0)
    s3 = duotono(b3_l, (0.14, 0.12, 0.10), (0.94, 0.90, 0.83), gamma=0.95)

    def pegar(rgb_patch, mask_patch, cy, target_w):
        ph, pw = rgb_patch.shape[:2]
        th = int(round(ph * target_w / pw))
        rgb_rs = np.asarray(Image.fromarray((np.clip(rgb_patch, 0, 1) * 255).astype(np.uint8)).resize((target_w, th), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
        m_rs = np.asarray(Image.fromarray((np.clip(mask_patch, 0, 1) * 255).astype(np.uint8)).resize((target_w, th), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
        px, py = (W - target_w) // 2, cy - th // 2
        sub = papel[py : py + th, px : px + target_w]
        papel[py : py + th, px : px + target_w] = sub * (1.0 - m_rs[:, :, None]) + rgb_rs * m_rs[:, :, None]

    pegar(s1, m1, cy=1690, target_w=1900)
    pegar(s2, m2, cy=2970, target_w=2040)
    pegar(s3, m3, cy=4260, target_w=1850)

    _aplicar_grano_hd(papel, fuerza=0.016, semilla=53)
    img = Image.fromarray((papel * 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(img)

    ink, ink2, terra, rule = (38, 32, 27), (108, 94, 80), (182, 84, 56), (168, 152, 132)
    draw.rectangle((180, 180, W - 180, H - 180), outline=rule, width=4)
    draw.line((320, 290, W - 320, 290), fill=rule, width=4)
    texto_espaciado(draw, (320, 336), "LIVING ARCHIVE · GALAPAGOS", cargar_fuente("Jost-500-Medium.ttf", 50), ink2, espacio=12)
    texto_espaciado(draw, (W - 320, 336), "PLATE IV / V", cargar_fuente("Jost-400-Book.ttf", 46), terra, espacio=10, alinear="right")

    texto_espaciado(draw, (W // 2, 495), "CHELONOIDIS", cargar_fuente("CormorantGaramond-SemiBold.ttf", 256), ink, espacio=24, alinear="center")
    texto_espaciado(draw, (W // 2, 775), "ANATOMY OF TIME  ·  SPECIMEN 4476  ·  1917", cargar_fuente("Jost-400-Book.ttf", 46), terra, espacio=12, alinear="center")

    f_num = cargar_fuente("OldStandard-Italic.ttf", 88)
    f_cap = cargar_fuente("Jost-400-Book.ttf", 38)
    for y_lbl, num, a, b, right_lbl in [
        (1640, "I", "DORSAL SHELL", "LAVA & FLORA", "SCUTE · BASALT"),
        (2920, "II", "PROFILE DOME", "3D CALDERAS", "ISABELA / FERNANDINA"),
        (4210, "III", "PLASTRON", "1917 INK", "MCZ · PLATE 19"),
    ]:
        draw.text((430, y_lbl), num, font=f_num, fill=terra)
        texto_espaciado(draw, (430, y_lbl + 112), a, f_cap, ink2, espacio=6)
        texto_espaciado(draw, (430, y_lbl + 162), b, f_cap, ink2, espacio=6)
        draw.line((W - 1020, y_lbl + 50, W - 880, y_lbl + 50), fill=rule, width=2)
        texto_espaciado(draw, (W - 845, y_lbl + 28), right_lbl, f_cap, ink2, espacio=6)

    story = (
        "Published in 1917 by herpetologist Samuel Garman at Harvard’s Museum of Comparative "
        "Zoology, Plate 19 cataloged three orthogonal views of giant tortoise specimen #4476 "
        "to compare shell architecture across isolated islands. Here, century-old scientific "
        "lithography merges with real 3D volcanic topography from Isabela and Fernandina and "
        "modern highland textures—species literally shaped by the ground they walk upon."
    )
    _dibujar_pie_historia(
        draw,
        y_regla=5195,
        titulo_historia="Shells carved by volcanic geography",
        historia=story,
        col_izq_lbl="ARCHIVAL SOURCE",
        col_izq_1="Samuel Garman · Plate 19 (1917)",
        col_izq_2="Harvard MCZ / Biodiversity Heritage Library · Public Domain",
        col_der_lbl="MODERN INTERVENTION",
        col_der_1="Real 3D Blender caldera relief (Isabela/Fernandina)",
        col_der_2="Basalt & highland flora inlay (Nano Banana)",
        color_tit=ink,
        color_txt=(50, 42, 35),
        color_sub=ink2,
        color_acento=terra,
        color_regla=rule,
        serie_tag="ENGLISH EDITION · ISO A MASTER",
    )

    out = OUT_DIR / "EN_04_chelonoidis_1917.png"
    img.save(out, dpi=(300, 300), compress_level=3)
    del papel, img, p_arr
    gc.collect()
    return out


# ---------------------------------------------------------------------------
# EN 05 · WARHOL × GALAPAGOS · 1933 (Pop Art Silkscreen + English Story)
# ---------------------------------------------------------------------------
def en_05_warhol_iguana():
    print("→ [EN 05/05] Warhol × Galapagos (1933 Pop Silkscreen)...")
    bg_rgb = (14, 14, 17)
    papel = np.full((H, W, 3), np.array(bg_rgb, np.float32) / 255.0, dtype=np.float32)

    # Preparar iguana maestra completa (8940 × 6573) para los 4 paneles serigráficos
    panel_w, panel_h = 2040, 1760
    gap_x, gap_y = 140, 130
    grid_w = panel_w * 2 + gap_x
    gx0 = (W - grid_w) // 2
    gy0 = 960

    ig_full = Image.open(_ruta("iguana_1933.jpg")).convert("L")
    sw, sh = ig_full.size
    sx, sy = sw / 3840.0, sh / 2823.0
    crop = ig_full.crop((int(140 * sx), int(165 * sy), int(3555 * sx), int(2505 * sy)))
    crop_fit = ajustar_cover(crop, panel_w, panel_h, ax=0.45, ay=0.46)
    luma_u8 = limpiar_polvo_placa(np.asarray(crop_fit), umbral=42.0, radio=5)
    luma = normalizar_contraste(luma_u8.astype(np.float32) / 255.0, 1.5, 99.0)

    # Máscara suave de silueta (usamos el helper real de crear_warhol con fallback limpio)
    try:
        luma_real, mask_ig = cw._preparar_iguana(panel_w, panel_h)
        luma = luma_real
    except Exception:
        mask_ig = np.clip((0.72 - luma) / 0.32, 0.0, 1.0)

    s_w = cw.S
    paletas = [
        ("01 · ACID / MAGENTA", dict(
            bg_rgb=(255, 0, 132), mid_rgb=(224, 214, 18), hi_rgb=(252, 248, 92),
            ink_rgb=(14, 14, 18), accent_rgb=(255, 224, 0),
            off_accent=(-12.0 * s_w, 8.0 * s_w), off_mid=(6.0 * s_w, -6.0 * s_w),
            off_hi=(-4.0 * s_w, 5.0 * s_w), paso_trama=7.2 * s_w, angulo_trama=22.0,
            umbral_hi=0.73, semitono_fondo=0.10, semilla=101,
        )),
        ("02 · CYAN / VERMILION", dict(
            bg_rgb=(0, 206, 226), mid_rgb=(214, 58, 42), hi_rgb=(248, 246, 240),
            ink_rgb=(12, 26, 56), accent_rgb=(255, 208, 0),
            off_accent=(12.0 * s_w, 7.0 * s_w), off_mid=(-6.0 * s_w, 5.0 * s_w),
            off_hi=(5.0 * s_w, -5.0 * s_w), paso_trama=7.4 * s_w, angulo_trama=38.0,
            umbral_hi=0.74, semitono_fondo=0.10, semilla=202,
        )),
        ("03 · FUCHSIA / LIME", dict(
            bg_rgb=(148, 238, 24), mid_rgb=(255, 58, 162), hi_rgb=(248, 255, 214),
            ink_rgb=(14, 12, 18), accent_rgb=(0, 194, 214),
            off_accent=(10.0 * s_w, -8.0 * s_w), off_mid=(-5.0 * s_w, -5.0 * s_w),
            off_hi=(8.0 * s_w, 5.0 * s_w), paso_trama=7.0 * s_w, angulo_trama=18.0,
            umbral_hi=0.75, semitono_fondo=0.11, semilla=303,
        )),
        ("04 · TANGERINE / PLUM", dict(
            bg_rgb=(94, 26, 126), mid_rgb=(255, 162, 18), hi_rgb=(252, 244, 218),
            ink_rgb=(26, 8, 36), accent_rgb=(255, 54, 132),
            off_accent=(-11.0 * s_w, -7.0 * s_w), off_mid=(6.0 * s_w, 5.0 * s_w),
            off_hi=(-4.0 * s_w, 5.0 * s_w), paso_trama=7.2 * s_w, angulo_trama=45.0,
            umbral_hi=0.74, semitono_fondo=0.10, semilla=404,
        )),
    ]

    posiciones = [(0, 0), (0, 1), (1, 0), (1, 1)]
    for (label_p, cfg), (r, c) in zip(paletas, posiciones):
        tile = cw._serigrafia_panel(luma, mask_ig, **cfg)
        px = gx0 + c * (panel_w + gap_x)
        py = gy0 + r * (panel_h + gap_y)
        papel[py : py + panel_h, px : px + panel_w] = tile

    _aplicar_grano_hd(papel, fuerza=0.014, semilla=61)
    img = Image.fromarray((papel * 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(img)

    cream, slate, cyan, magenta = (244, 240, 232), (170, 174, 178), (0, 218, 235), (255, 0, 132)
    yellow = (252, 236, 40)

    draw.line((320, 270, W - 320, 270), fill=(72, 76, 82), width=3)
    texto_espaciado(draw, (320, 316), "THE FACTORY · LIVING ARCHIVE · GALAPAGOS", cargar_fuente("Jost-500-Medium.ttf", 48), slate, espacio=11)
    texto_espaciado(draw, (W - 320, 316), "PLATE V / V · 1933", cargar_fuente("Jost-500-Medium.ttf", 48), yellow, espacio=10, alinear="right")

    # Título Pop Art con desregistro real cian / magenta / marfil
    f_pop = cargar_fuente("Jost-500-Medium.ttf", 272)
    texto_espaciado(draw, (W // 2 - 14, 488), "AMBLYRHYNCHUS", f_pop, cyan, espacio=22, alinear="center")
    texto_espaciado(draw, (W // 2 + 14, 502), "AMBLYRHYNCHUS", f_pop, magenta, espacio=22, alinear="center")
    texto_espaciado(draw, (W // 2, 494), "AMBLYRHYNCHUS", f_pop, cream, espacio=22, alinear="center")

    # Pastillas de tinta en el borde
    sw_cols = [magenta, yellow, cyan, (154, 232, 0), (252, 134, 20), (92, 22, 128)]
    sx_p = gx0
    for sc in sw_cols:
        draw.rectangle((sx_p, 835, sx_p + 104, 875), fill=sc)
        sx_p += 128
    texto_espaciado(draw, (gx0 + grid_w, 835), "WARHOL SILKSCREEN · NEG. 176863", cargar_fuente("Jost-400-Book.ttf", 38), slate, espacio=8, alinear="right")

    # Marcos y etiquetas de los 4 paneles
    for (label_p, _), (r, c) in zip(paletas, posiciones):
        px = gx0 + c * (panel_w + gap_x)
        py = gy0 + r * (panel_h + gap_y)
        draw.rectangle((px, py, px + panel_w, py + panel_h), outline=cream, width=4)
        draw.rectangle((px + 34, py + panel_h - 108, px + 670, py + panel_h - 34), fill=(12, 12, 15))
        texto_espaciado(draw, (px + 60, py + panel_h - 90), label_p, cargar_fuente("Jost-500-Medium.ttf", 34), cream, espacio=5)

    # Cruceta de registro central
    rcx, rcy = W // 2, gy0 + panel_h + gap_y // 2
    draw.ellipse((rcx - 28, rcy - 28, rcx + 28, rcy + 28), outline=yellow, width=3)
    draw.line((rcx - 46, rcy, rcx + 46, rcy), fill=yellow, width=3)
    draw.line((rcx, rcy - 46, rcx, rcy + 46), fill=yellow, width=3)

    story = (
        "In 1983, Andy Warhol’s 'Endangered Species' silkscreens turned threatened wildlife "
        "into bold pop icons of urgency and preservation. Here, that unmistakable Factory grammar—"
        "Ben-Day halftones, electric inks, and deliberate misregistration—reimagines a genuine "
        "1933 Agence Rol glass-plate portrait of a Galapagos marine iguana, bridging ninety years "
        "of natural-history photography and contemporary visual culture."
    )
    _dibujar_pie_historia(
        draw,
        y_regla=gy0 + panel_h * 2 + gap_y + 150,
        titulo_historia="Pop Art meets the 1933 glass plate",
        historia=story,
        col_izq_lbl="ARCHIVAL SOURCE",
        col_izq_1="Agence Rol, neg. 176863 (1933) · BnF / Gallica",
        col_izq_2="Public Domain · Original 8940 × 6573 px glass plate",
        col_der_lbl="MODERN INTERVENTION",
        col_der_1="4-plate Ben-Day silkscreen quadriptych (300 DPI)",
        col_der_2="Tribute to Warhol’s Endangered Species (1983)",
        color_tit=cream,
        color_txt=(222, 218, 212),
        color_sub=slate,
        color_acento=cyan,
        color_regla=(78, 82, 88),
        serie_tag="ENGLISH EDITION · ISO A MASTER",
    )

    out = OUT_DIR / "EN_05_warhol_iguana_1933.png"
    img.save(out, dpi=(300, 300), compress_level=3)
    del papel, img, ig_full, luma, mask_ig
    gc.collect()
    return out


def exportar_pdfs_y_galeria(rutas: list[Path]):
    PDF_A2.mkdir(parents=True, exist_ok=True)
    PDF_A0.mkdir(parents=True, exist_ok=True)

    print("\n=== GENERANDO PDF A2 / A0 Y GALERÍA EN INGLÉS ===")
    for p in rutas:
        im = Image.open(p).convert("RGB")
        im.save(PDF_A2 / f"{p.stem}_A2.pdf", "PDF", resolution=300.0, quality=94)
        im.save(PDF_A0 / f"{p.stem}_A0.pdf", "PDF", resolution=150.0, quality=92)
        im.close()
        gc.collect()
        print(f"  ✓ {p.name} ({p.stat().st_size/(1024*1024):.1f} MB) + PDF A2/A0")

    # Catálogo multipágina A2
    cat = OUT_DIR / "galapagos_english_edition_A2_catalog.pdf"
    p0 = Image.open(rutas[0]).convert("RGB")
    rest = [Image.open(p).convert("RGB") for p in rutas[1:]]
    p0.save(cat, "PDF", save_all=True, append_images=rest, resolution=300.0, quality=90)
    for r in rest:
        r.close()
    p0.close()
    print(f"  ✓ Catalog PDF: {cat} ({cat.stat().st_size/(1024*1024):.1f} MB)")

    # Muro de galería 5 pósters lado a lado
    pw, ph, gap, pad = 480, 678, 42, 64
    wall = Image.new("RGB", (pad * 2 + pw * 5 + gap * 4, pad * 2 + ph), (22, 24, 27))
    dw = ImageDraw.Draw(wall)
    for i, p in enumerate(rutas):
        x, y = pad + i * (pw + gap), pad
        dw.rectangle((x + 6, y + 8, x + pw + 6, y + ph + 8), fill=(10, 11, 13))
        wall.paste(Image.open(p).resize((pw, ph), Image.Resampling.LANCZOS), (x, y))
    wall_p = OUT_DIR / "gallery_english_edition.jpg"
    wall.save(wall_p, quality=93)
    print(f"  ✓ Gallery wall: {wall_p} {wall.size}")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rutas = [
        en_01_el_progreso(),
        en_02_iguana(),
        en_03_seymour(),
        en_04_chelonoidis(),
        en_05_warhol_iguana(),
    ]
    exportar_pdfs_y_galeria(rutas)


if __name__ == "__main__":
    main()
