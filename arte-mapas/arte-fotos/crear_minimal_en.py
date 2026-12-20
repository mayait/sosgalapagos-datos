# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Colección minimalista de arte en inglés «GALÁPAGOS» (ISO A nativo: 4961 × 7016 px, 300 DPI).

Filosofía editorial:
  - 85–92 % obra visual pura, cero párrafos, cero cajas, cero etiquetas redundantes.
  - Solo 3 micro-elementos en inglés: título icónico, lugar/año y un susurro de crédito legal al pie.
  - 100 % alta calidad ISO 1:sqrt(2) lista para A3 (424 DPI), A2 (300 DPI), A1 (212 DPI) y A0 (150 DPI).

Uso:
  IMPRENTA_ISO_A=1 geodatos/.venv/bin/python -I arte-fotos/crear_minimal_en.py
"""
import gc
from pathlib import Path
import sys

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
    duotono,
    grano_papel,
    limpiar_polvo_placa,
    normalizar_contraste,
    texto_espaciado,
    tritono,
)
import crear_warhol as cw  # noqa: E402

W, H = 4961, 7016
NB = TRABAJO / "nb"
FULL = DESCARGAS / "full"
OUT_DIR = SALIDAS / "gallery_minimal_en"
PDF_A2 = OUT_DIR / "pdf_a2"
PDF_A0 = OUT_DIR / "pdf_a0"
VISTA_SOL_NPY = AQUI.parent / "arte-mapas" / "volcanes-del-oeste" / "trabajo" / "renders" / "vista_sol.npy"


def _ruta(nombre: str) -> Path:
    fp = FULL / nombre
    return fp if fp.exists() else DESCARGAS / nombre


def _grano(rgb_f: np.ndarray, fuerza: float = 0.015, semilla: int = 42, sigma: float = 1.25) -> np.ndarray:
    g = grano_papel(rgb_f.shape[0], rgb_f.shape[1], fuerza=fuerza, semilla=semilla, sigma=sigma)
    rgb_f += g[:, :, None]
    np.clip(rgb_f, 0.0, 1.0, out=rgb_f)
    return rgb_f


def _cover_nb(img: Image.Image, tw: int, th: int, ax: float = 0.5, ay: float = 0.5) -> Image.Image:
    return ajustar_cover(img, tw, th, ax=ax, ay=ay).filter(
        ImageFilter.UnsharpMask(radius=1.2, percent=52, threshold=2)
    )


def _firma_minimal(
    draw: ImageDraw.ImageDraw,
    titulo: str,
    subtitulo: str,
    credito: str,
    color_tit,
    color_sub,
    color_cred,
    fuente_tit: str = "CormorantGaramond-SemiBold.ttf",
    tam_tit: int = 196,
    espacio_tit: float = 24.0,
    y_tit: int = 6260,
):
    """Pie mínimo de galería: título + lugar/año + micro-crédito de archivo."""
    texto_espaciado(
        draw, (W // 2, y_tit), titulo,
        cargar_fuente(fuente_tit, tam_tit), color_tit, espacio=espacio_tit, alinear="center"
    )
    texto_espaciado(
        draw, (W // 2, y_tit + tam_tit + 36), subtitulo,
        cargar_fuente("Jost-400-Book.ttf", 44), color_sub, espacio=14, alinear="center"
    )
    texto_espaciado(
        draw, (W // 2, H - 155), credito,
        cargar_fuente("Jost-400-Book.ttf", 28), color_cred, espacio=5, alinear="center"
    )


# ---------------------------------------------------------------------------
# M01 · EL PROGRESO (1888 -> TODAY) — Minimal Fine-Art Rephotography
# ---------------------------------------------------------------------------
def m01_el_progreso():
    print("→ [M01/08] El Progreso (Minimal Art)...")
    bg = (242, 237, 227)
    papel = np.full((H, W, 3), np.array(bg, np.float32) / 255.0, dtype=np.float32)

    ep_full = Image.open(_ruta("el_progreso_1888.jpg")).convert("RGB")
    sw, sh = ep_full.size
    sx, sy = sw / 3840.0, sh / 3235.0
    ep_inner = ep_full.crop((int(258 * sx), int(200 * sy), int(3458 * sx), int(2768 * sy)))
    modern = Image.open(NB / "el_progreso_modern.jpg").convert("RGB")

    # Gran obra protagonista: ocupa casi todo el alto superior/medio sin cajas ni etiquetas
    mw, mh = 4360, 5600
    x0, y0 = (W - mw) // 2, 280

    # Composición vertical limpia: parte inferior izquierda 1888 sepia ↔ superior derecha 2026 esmeralda
    ep_fit = ajustar_cover(ep_inner, mw, mh, ax=0.50, ay=0.50)
    mod_fit = _cover_nb(modern, mw, mh, ax=0.50, ay=0.47)

    ep_l = normalizar_contraste(np.asarray(ep_fit.convert("L"), dtype=np.float32) / 255.0, 1.5, 98.8)
    sepia = tritono(ep_l, (0.17, 0.13, 0.10), (0.56, 0.47, 0.37), (0.96, 0.91, 0.82), 0.52)
    mod_arr = np.clip((np.asarray(mod_fit, dtype=np.float32) / 255.0) * np.array([1.02, 1.00, 0.95], np.float32), 0.0, 1.0)

    # Corte diagonal limpio y elegante — sin textos encima de la foto
    yy, xx = np.mgrid[0:mh, 0:mw].astype(np.float32)
    d = (xx / mw - 0.50) * 1.12 - (yy / mh - 0.48) * 0.78
    m_mod = np.clip((d + 0.002) / 0.004, 0.0, 1.0)[:, :, None]
    comp = sepia * (1.0 - m_mod) + mod_arr * m_mod
    hairline = np.exp(-(d / 0.0014) ** 2)[:, :, None]
    comp = comp * (1.0 - hairline * 0.95) + np.array([0.97, 0.95, 0.90], np.float32)[None, None, :] * (hairline * 0.95)

    papel[y0 : y0 + mh, x0 : x0 + mw] = comp
    _grano(papel, fuerza=0.015, semilla=23)

    img = Image.fromarray((papel * 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(img)
    _firma_minimal(
        draw,
        titulo="EL PROGRESO",
        subtitulo="SAN CRISTOBAL  ·  1888",
        credito="USS ALBATROSS, 1888 (NARA / DPLA, PUBLIC DOMAIN)  ·  MODERN COLOR BLEND",
        color_tit=(36, 30, 25),
        color_sub=(82, 98, 72),
        color_cred=(132, 122, 110),
        tam_tit=220,
        espacio_tit=26,
        y_tit=6140,
    )
    out = OUT_DIR / "M01_el_progreso_1888.png"
    img.save(out, dpi=(300, 300), compress_level=3)
    del papel, img, ep_full
    gc.collect()
    return out


# ---------------------------------------------------------------------------
# M02 · AMBLYRHYNCHUS (1933) — Full-Scale Silver Plate × Living Color
# ---------------------------------------------------------------------------
def m02_iguana():
    print("→ [M02/08] Amblyrhynchus (Minimal Art)...")
    bg = (16, 20, 24)
    papel = np.full((H, W, 3), np.array(bg, np.float32) / 255.0, dtype=np.float32)

    orig_full = Image.open(_ruta("iguana_1933.jpg")).convert("L")
    sw, sh = orig_full.size
    sx, sy = sw / 3840.0, sh / 2823.0
    orig_crop = orig_full.crop((int(105 * sx), int(95 * sy), int(3680 * sx), int(2690 * sy)))

    # Retrato monumental ocupando casi todo el alto
    mw, mh = 4360, 5600
    x0, y0 = (W - mw) // 2, 280

    ig_bn = ajustar_cover(orig_crop, mw, mh, ax=0.45, ay=0.48)
    orig_u8 = limpiar_polvo_placa(np.asarray(ig_bn), umbral=44.0, radio=5)
    orig_l = normalizar_contraste(orig_u8.astype(np.float32) / 255.0, 1.2, 99.2)

    ig_col = _cover_nb(Image.open(NB / "iguana_color.jpg").convert("RGB"), mw, mh, ax=0.45, ay=0.48)
    cycbcr = np.asarray(ig_col.convert("YCbCr"), dtype=np.float32)
    y_h = np.clip(0.72 * orig_l * 255.0 + 0.28 * cycbcr[:, :, 0], 0, 255)
    cb = np.clip(128.0 + (cycbcr[:, :, 1] - 128.0) * 1.22, 0, 255)
    cr = np.clip(128.0 + (cycbcr[:, :, 2] - 128.0) * 1.22, 0, 255)
    col_s = np.asarray(Image.fromarray(np.stack([y_h, cb, cr], -1).astype(np.uint8), mode="YCbCr").convert("RGB"), dtype=np.float32) / 255.0
    silver = duotono(orig_l, (0.08, 0.085, 0.095), (0.92, 0.89, 0.83), gamma=0.98)

    corte = int(mw * 0.42)
    xs = np.arange(mw, dtype=np.float32)[None, :]
    b = np.clip((xs - (corte - 2.0)) / 4.0, 0.0, 1.0)[:, :, None]
    comp = silver * (1.0 - b) + col_s * b

    papel[y0 : y0 + mh, x0 : x0 + mw] = comp
    _grano(papel, fuerza=0.014, semilla=11)

    img = Image.fromarray((papel * 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(img)
    # Solo un finísimo hilo vertical marfil (cero etiquetas)
    draw.line((x0 + corte, y0, x0 + corte, y0 + mh), fill=(240, 234, 222), width=3)

    _firma_minimal(
        draw,
        titulo="AMBLYRHYNCHUS",
        subtitulo="GALAPAGOS  ·  1933",
        credito="AGENCE ROL, NEG. 176863 (BNF / GALLICA, PUBLIC DOMAIN)  ·  SELECTIVE COLORIZATION",
        color_tit=(238, 232, 222),
        color_sub=(188, 118, 92),
        color_cred=(128, 134, 138),
        tam_tit=208,
        espacio_tit=24,
        y_tit=6140,
    )
    out = OUT_DIR / "M02_amblyrhynchus_1933.png"
    img.save(out, dpi=(300, 300), compress_level=3)
    del papel, img, orig_full
    gc.collect()
    return out


# ---------------------------------------------------------------------------
# M03 · SEYMOUR BAY (1942) — Pure Atmospheric Time-Blend
# ---------------------------------------------------------------------------
def m03_seymour():
    print("→ [M03/08] Seymour Bay (Minimal Art)...")
    bg = (11, 28, 40)
    papel = np.full((H, W, 3), np.array(bg, np.float32) / 255.0, dtype=np.float32)

    pby_raw = Image.open(_ruta("pby5_1942.jpg")).convert("L")
    oc_raw = Image.open(NB / "ocean_modern.jpg").convert("RGB")

    mw, mh = 4360, 5600
    x0, y0 = (W - mw) // 2, 280

    pby_fit = ajustar_cover(pby_raw, mw, mh, ax=0.50, ay=0.55)
    oc_fit = _cover_nb(oc_raw, mw, mh, ax=0.50, ay=0.50)

    pby_l = normalizar_contraste(np.asarray(pby_fit, dtype=np.float32) / 255.0, 1.5, 99.0)
    oc_arr = np.asarray(oc_fit, dtype=np.float32) / 255.0

    yy, xx = np.mgrid[0:mh, 0:mw].astype(np.float32)
    xn, yn = xx / mw, yy / mh
    m_plane = np.exp(-1.55 * (((xn - 0.56) / 0.34) ** 2 + ((yn - 0.52) / 0.24) ** 2) ** 1.35)
    m_boat = np.exp(-1.60 * (((xn - 0.20) / 0.22) ** 2 + ((yn - 0.69) / 0.14) ** 2) ** 1.45)
    m_s = np.clip(np.maximum(m_plane, m_boat) * 1.18, 0.0, 1.0)

    oc_b = np.clip(oc_arr * (0.76 + 0.38 * (pby_l[:, :, None] - 0.35)), 0.0, 1.0)
    plate = duotono(pby_l, (0.04, 0.11, 0.17), (0.97, 0.96, 0.92), gamma=0.92)
    comp = oc_b * (1.0 - m_s[:, :, None] * 0.92) + plate * (m_s[:, :, None] * 0.92)
    foam = np.clip((pby_l - 0.72) / 0.28, 0.0, 1.0) * m_s
    comp = np.clip(comp + foam[:, :, None] * np.array([0.16, 0.18, 0.17], np.float32), 0.0, 1.0)

    papel[y0 : y0 + mh, x0 : x0 + mw] = comp
    _grano(papel, fuerza=0.015, semilla=37)

    img = Image.fromarray((papel * 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(img, "RGBA")
    # Un solo arco geométrico minimalista alrededor del avión (cero cajas de texto)
    cx_p, cy_p = x0 + int(mw * 0.55), y0 + int(mh * 0.52)
    draw.ellipse((cx_p - 980, cy_p - 980, cx_p + 980, cy_p + 980), outline=(240, 236, 224, 110), width=3)

    _firma_minimal(
        draw,
        titulo="SEYMOUR BAY",
        subtitulo="BALTRA  ·  1942",
        credito="U.S. NAVY VP-52, 1942 (PUBLIC DOMAIN)  ·  MODERN PACIFIC TIME-BLEND",
        color_tit=(240, 236, 224),
        color_sub=(98, 198, 206),
        color_cred=(130, 156, 170),
        fuente_tit="OldStandard-Bold.ttf",
        tam_tit=212,
        espacio_tit=20,
        y_tit=6140,
    )
    out = OUT_DIR / "M03_seymour_bay_1942.png"
    img.convert("RGB").save(out, dpi=(300, 300), compress_level=3)
    del papel, img, pby_raw
    gc.collect()
    return out


# ---------------------------------------------------------------------------
# M04 · CHELONOIDIS (1917) — Pure Sculptural Collage (Zero Margin Noise)
# ---------------------------------------------------------------------------
def _aislar_cap(crop_rgb: np.ndarray, umbral: float = 215.0) -> np.ndarray:
    filled = binary_fill_holes(binary_closing(crop_rgb.mean(axis=2) < umbral, iterations=9))
    return np.clip(gaussian_filter(filled.astype(np.float32), sigma=1.6), 0.0, 1.0)


def m04_chelonoidis():
    print("→ [M04/08] Chelonoidis (Minimal Art)...")
    bg = (244, 238, 227)
    papel = np.full((H, W, 3), np.array(bg, np.float32) / 255.0, dtype=np.float32)

    p_arr = np.asarray(Image.open(DESCARGAS / "tortuga_1917.jpg").convert("RGB"), dtype=np.float32)
    b1, b2, b3 = p_arr[200:1205, 495:1810], p_arr[1220:1880, 445:1835], p_arr[1875:2945, 485:1840]
    m1, m2, m3 = _aislar_cap(b1), _aislar_cap(b2, 214.0), _aislar_cap(b3, 214.0)

    inlay_nb = Image.open(NB / "tortoise_inlay.jpg").convert("RGB")
    inlay1 = np.asarray(_cover_nb(inlay_nb, b1.shape[1], b1.shape[0]), dtype=np.float32) / 255.0
    b1_l = normalizar_contraste(b1.mean(axis=2) / 255.0, 2.0, 96.0)
    s1 = np.clip(inlay1 * (0.62 + 0.72 * b1_l[:, :, None]) + 0.08 * b1_l[:, :, None], 0.0, 1.0)
    s1 = np.clip(s1 + (np.clip((b1_l - 0.68) / 0.30, 0.0, 1.0) * m1)[:, :, None] * np.array([0.22, 0.20, 0.16], np.float32), 0.0, 1.0)

    vs = np.rot90(np.load(VISTA_SOL_NPY).astype(np.float32))
    vs_n = normalizar_contraste(vs, 2.0, 99.0)
    vs_fit = np.asarray(ajustar_cover(Image.fromarray((vs_n * 255).astype(np.uint8)), b2.shape[1], b2.shape[0], ax=0.5, ay=0.45), dtype=np.float32) / 255.0
    rel = tritono(vs_fit, (0.17, 0.14, 0.18), (0.64, 0.45, 0.37), (0.97, 0.90, 0.78), 0.48)
    b2_l = normalizar_contraste(b2.mean(axis=2) / 255.0, 2.0, 96.0)
    s2 = np.clip(rel * (0.64 + 0.62 * b2_l[:, :, None]), 0.0, 1.0)
    s2 = np.clip(s2 + (np.clip((b2_l - 0.74) / 0.25, 0.0, 1.0) * m2)[:, :, None] * np.array([0.28, 0.24, 0.19], np.float32), 0.0, 1.0)

    b3_l = normalizar_contraste(b3.mean(axis=2) / 255.0, 2.0, 96.0)
    s3 = duotono(b3_l, (0.14, 0.12, 0.10), (0.94, 0.90, 0.83), gamma=0.95)

    def pegar(rgb_p, m_p, cy, tw):
        ph, pw = rgb_p.shape[:2]
        th = int(round(ph * tw / pw))
        rr = np.asarray(Image.fromarray((np.clip(rgb_p, 0, 1) * 255).astype(np.uint8)).resize((tw, th), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
        mm = np.asarray(Image.fromarray((np.clip(m_p, 0, 1) * 255).astype(np.uint8)).resize((tw, th), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
        px, py = (W - tw) // 2, cy - th // 2
        papel[py : py + th, px : px + tw] = papel[py : py + th, px : px + tw] * (1.0 - mm[:, :, None]) + rr * mm[:, :, None]

    pegar(s1, m1, cy=1350, tw=2480)
    pegar(s2, m2, cy=3090, tw=2680)
    pegar(s3, m3, cy=4760, tw=2360)

    _grano(papel, fuerza=0.015, semilla=53)
    img = Image.fromarray((papel * 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(img)
    _firma_minimal(
        draw,
        titulo="CHELONOIDIS",
        subtitulo="SPECIMEN 4476  ·  1917",
        credito="SAMUEL GARMAN, PLATE 19 (HARVARD MCZ / BHL, PUBLIC DOMAIN)  ·  3D VOLCANIC RELIEF",
        color_tit=(36, 30, 26),
        color_sub=(182, 84, 56),
        color_cred=(132, 120, 108),
        tam_tit=220,
        espacio_tit=26,
        y_tit=6140,
    )
    out = OUT_DIR / "M04_chelonoidis_1917.png"
    img.save(out, dpi=(300, 300), compress_level=3)
    del papel, img, p_arr
    gc.collect()
    return out


# ---------------------------------------------------------------------------
# M05 · HUMBOLDT (1926) — Monumental Ukiyo-e × Engraving (Zero Clutter)
# ---------------------------------------------------------------------------
def m05_humboldt():
    print("→ [M05/08] Humboldt (Minimal Art)...")
    bg_cream = (244, 239, 229)
    papel = np.full((H, W, 3), np.array(bg_cream, np.float32) / 255.0, dtype=np.float32)

    bg_raw = Image.open(NB / "current_rip_bg.jpg").convert("RGB")
    mw, mh = 4360, 5600
    x0, y0 = (W - mw) // 2, 280
    bg_arr = np.asarray(_cover_nb(bg_raw, mw, mh), dtype=np.float32) / 255.0

    # Grabado real 1926: siluetas limpias de fragatas y delfines sobre el remolino cálido/índigo
    eng_raw = Image.open(DESCARGAS / "arcturus_fig12.jpg").convert("L")
    eng_crop = eng_raw.crop((365, 25, 3300, 1915))
    eng_fit = ajustar_cover(eng_crop, mw, 2600, ax=0.45, ay=0.45)
    eng_l = normalizar_contraste(np.asarray(eng_fit, dtype=np.float32) / 255.0, 2.0, 74.0)
    tinta_m = np.clip((0.58 - eng_l) / 0.42, 0.0, 1.0) ** 1.25
    yy_e = np.linspace(0, 1, 2600, dtype=np.float32)[:, None]
    tinta_m *= np.clip((1.0 - yy_e) / 0.36, 0.0, 1.0) * np.clip(yy_e / 0.14, 0.0, 1.0)
    ink_col = np.array([0.05, 0.13, 0.23], np.float32)[None, None, :]
    bg_arr[380 : 380 + 2600, :] = bg_arr[380 : 380 + 2600, :] * (1.0 - tinta_m[:, :, None] * 0.90) + ink_col * (tinta_m[:, :, None] * 0.90)

    papel[y0 : y0 + mh, x0 : x0 + mw] = bg_arr
    _grano(papel, fuerza=0.016, semilla=91)

    img = Image.fromarray((papel * 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(img)

    # Pequeño sello bermellón estilo hanko (único acento gráfico)
    sx0, sy0, sw, sh = x0 + mw - 270, y0 + 130, 160, 320
    draw.rounded_rectangle((sx0, sy0, sx0 + sw, sy0 + sh), radius=14, fill=(196, 62, 46))
    draw.rounded_rectangle((sx0 + 12, sy0 + 12, sx0 + sw - 12, sy0 + sh - 12), radius=8, outline=bg_cream, width=3)
    texto_espaciado(draw, (sx0 + sw // 2, sy0 + 54), "GAL", cargar_fuente("Jost-500-Medium.ttf", 38), bg_cream, espacio=4, alinear="center")
    draw.line((sx0 + 30, sy0 + 120, sx0 + sw - 30, sy0 + 120), fill=bg_cream, width=3)
    texto_espaciado(draw, (sx0 + sw // 2, sy0 + 150), "19", cargar_fuente("OldStandard-Bold.ttf", 62), bg_cream, espacio=0, alinear="center")
    texto_espaciado(draw, (sx0 + sw // 2, sy0 + 220), "26", cargar_fuente("OldStandard-Bold.ttf", 62), bg_cream, espacio=0, alinear="center")

    _firma_minimal(
        draw,
        titulo="HUMBOLDT",
        subtitulo="PACIFIC CURRENT  ·  1926",
        credito="THE ARCTURUS ADVENTURE, FIG. 12 (BHL, NO RESTRICTIONS)  ·  UKIYO-E EDITION",
        color_tit=(18, 42, 68),
        color_sub=(196, 62, 46),
        color_cred=(122, 128, 132),
        tam_tit=228,
        espacio_tit=28,
        y_tit=6140,
    )
    out = OUT_DIR / "M05_humboldt_1926.png"
    img.save(out, dpi=(300, 300), compress_level=3)
    del papel, img, bg_raw
    gc.collect()
    return out


# ---------------------------------------------------------------------------
# M06 · WARHOL IGUANA (1933) — Pure Factory Quadriptych (Zero Panel Boxes)
# ---------------------------------------------------------------------------
def m06_warhol_iguana():
    print("→ [M06/08] Warhol Iguana (Minimal Pop Art)...")
    bg = (12, 12, 15)
    papel = np.full((H, W, 3), np.array(bg, np.float32) / 255.0, dtype=np.float32)

    pw, ph = 2120, 2680
    gx, gy = 120, 120
    gx0 = (W - (pw * 2 + gx)) // 2
    gy0 = 320

    luma, mask_ig = cw._preparar_iguana(pw, ph)
    sw = cw.S
    paletas = [
        dict(bg_rgb=(255, 0, 132), mid_rgb=(224, 214, 18), hi_rgb=(252, 248, 92), ink_rgb=(14, 14, 18), accent_rgb=(255, 224, 0),
             off_accent=(-13 * sw, 8 * sw), off_mid=(6 * sw, -6 * sw), off_hi=(-4 * sw, 5 * sw), paso_trama=7.2 * sw, angulo_trama=22.0, umbral_hi=0.73, semitono_fondo=0.10, semilla=101),
        dict(bg_rgb=(0, 206, 226), mid_rgb=(214, 58, 42), hi_rgb=(248, 246, 240), ink_rgb=(12, 26, 56), accent_rgb=(255, 208, 0),
             off_accent=(13 * sw, 7 * sw), off_mid=(-6 * sw, 5 * sw), off_hi=(5 * sw, -5 * sw), paso_trama=7.4 * sw, angulo_trama=38.0, umbral_hi=0.74, semitono_fondo=0.10, semilla=202),
        dict(bg_rgb=(148, 238, 24), mid_rgb=(255, 58, 162), hi_rgb=(248, 255, 214), ink_rgb=(14, 12, 18), accent_rgb=(0, 194, 214),
             off_accent=(10 * sw, -8 * sw), off_mid=(-5 * sw, -5 * sw), off_hi=(8 * sw, 5 * sw), paso_trama=7.0 * sw, angulo_trama=18.0, umbral_hi=0.75, semitono_fondo=0.11, semilla=303),
        dict(bg_rgb=(94, 26, 126), mid_rgb=(255, 162, 18), hi_rgb=(252, 244, 218), ink_rgb=(26, 8, 36), accent_rgb=(255, 54, 132),
             off_accent=(-11 * sw, -7 * sw), off_mid=(6 * sw, 5 * sw), off_hi=(-4 * sw, 5 * sw), paso_trama=7.2 * sw, angulo_trama=45.0, umbral_hi=0.74, semitono_fondo=0.10, semilla=404),
    ]
    for cfg, (r, c) in zip(paletas, [(0, 0), (0, 1), (1, 0), (1, 1)]):
        tile = cw._serigrafia_panel(luma, mask_ig, **cfg)
        px, py = gx0 + c * (pw + gx), gy0 + r * (ph + gy)
        papel[py : py + ph, px : px + pw] = tile

    _grano(papel, fuerza=0.014, semilla=61)
    img = Image.fromarray((papel * 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(img)

    # Título Pop minimalista abajo (sin cajas en los paneles)
    f_pop = cargar_fuente("Jost-500-Medium.ttf", 218)
    texto_espaciado(draw, (W // 2 - 12, 6138), "AMBLYRHYNCHUS", f_pop, (0, 218, 235), espacio=22, alinear="center")
    texto_espaciado(draw, (W // 2 + 12, 6150), "AMBLYRHYNCHUS", f_pop, (255, 0, 132), espacio=22, alinear="center")
    texto_espaciado(draw, (W // 2, 6144), "AMBLYRHYNCHUS", f_pop, (244, 240, 232), espacio=22, alinear="center")
    texto_espaciado(draw, (W // 2, 6410), "POP EDITION  ·  1933", cargar_fuente("Jost-400-Book.ttf", 44), (252, 236, 40), espacio=14, alinear="center")
    texto_espaciado(draw, (W // 2, H - 155), "AGENCE ROL, 1933 (BNF / GALLICA, PUBLIC DOMAIN)  ·  WARHOL TRIBUTE", cargar_fuente("Jost-400-Book.ttf", 28), (138, 140, 146), espacio=5, alinear="center")

    out = OUT_DIR / "M06_warhol_iguana_1933.png"
    img.save(out, dpi=(300, 300), compress_level=3)
    del papel, img, luma, mask_ig
    gc.collect()
    return out


# ---------------------------------------------------------------------------
# M07 · WARHOL 4476 (1917) — Pure 3×3 Silkscreen Matrix (Zero Labels)
# ---------------------------------------------------------------------------
def m07_warhol_4476():
    print("→ [M07/08] 4476 Tortoise Pop Matrix (Minimal Art)...")
    bg = (248, 242, 229)
    papel = np.full((H, W, 3), np.array(bg, np.float32) / 255.0, dtype=np.float32)

    plate = Image.open(DESCARGAS / "tortuga_1917.jpg").convert("RGB")
    p_arr = np.asarray(plate, dtype=np.float32)
    crops = [p_arr[200:1205, 495:1810], p_arr[1220:1880, 445:1835], p_arr[1875:2945, 485:1840]]

    tw, th = 1380, 1740
    gx, gy = 110, 110
    gx0 = (W - (tw * 3 + gx * 2)) // 2
    gy0 = 320
    sw = cw.S

    # Paleta Pop equilibrada 3×3
    matriz = [
        # Row 0 (Dorsal)
        ((0, 194, 214), (242, 228, 32), (255, 250, 200), (14, 16, 22), (255, 0, 132)),
        ((255, 58, 162), (0, 206, 226), (242, 252, 255), (14, 18, 28), (252, 236, 40)),
        ((252, 236, 40), (222, 62, 42), (255, 240, 212), (20, 14, 14), (0, 194, 214)),
        # Row 1 (Profile)
        ((244, 72, 42), (0, 212, 226), (245, 255, 255), (12, 16, 22), (252, 236, 40)),
        ((18, 18, 22), (255, 58, 162), (255, 232, 86), (12, 12, 16), (0, 212, 226)),
        ((0, 206, 216), (236, 36, 128), (255, 244, 248), (18, 12, 20), (252, 236, 40)),
        # Row 2 (Plastron 4476)
        ((252, 236, 40), (228, 52, 138), (255, 246, 252), (18, 12, 22), (0, 206, 226)),
        ((0, 194, 214), (248, 144, 24), (255, 244, 210), (24, 12, 14), (255, 0, 132)),
        ((255, 42, 148), (236, 228, 36), (255, 252, 212), (14, 14, 18), (0, 206, 226)),
    ]

    for r in range(3):
        luma_t, fg_t = cw._aislar_tortuga(crops[r])
        tile_luma, tile_fg = cw._encajar_en_tile(luma_t, fg_t, tw, th, pad_x=int(88 * cw.S / 2.0), pad_y=int(82 * cw.S / 2.0))
        for c in range(3):
            bg_c, mid_c, hi_c, ink_c, acc_c = matriz[r * 3 + c]
            tile = cw._serigrafia_panel(
                tile_luma, tile_fg,
                bg_rgb=bg_c, mid_rgb=mid_c, hi_rgb=hi_c, ink_rgb=ink_c, accent_rgb=acc_c,
                off_accent=((-10 if c % 2 == 0 else 10) * sw, (7 if r % 2 == 0 else -7) * sw),
                off_mid=((5 if r % 2 == 0 else -5) * sw, (-4 if c % 2 == 0 else 4) * sw),
                off_hi=(-3 * sw, 4 * sw),
                paso_trama=7.6 * sw,
                angulo_trama=20.0 + 11.0 * c,
                umbral_hi=0.72,
                semitono_fondo=0.08,
                semilla=700 + r * 10 + c,
            )
            px, py = gx0 + c * (tw + gx), gy0 + r * (th + gy)
            papel[py : py + th, px : px + tw] = tile

    _grano(papel, fuerza=0.015, semilla=77)
    img = Image.fromarray((papel * 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(img)
    for r in range(3):
        for c in range(3):
            px, py = gx0 + c * (tw + gx), gy0 + r * (th + gy)
            draw.rectangle((px, py, px + tw, py + th), outline=(22, 20, 20), width=5)

    _firma_minimal(
        draw,
        titulo="POP 4476",
        subtitulo="CHELONOIDIS  ·  1917",
        credito="SAMUEL GARMAN, PLATE 19 (HARVARD MCZ / BHL, PUBLIC DOMAIN)  ·  WARHOL TRIBUTE",
        color_tit=(18, 18, 22),
        color_sub=(228, 44, 128),
        color_cred=(128, 120, 110),
        fuente_tit="Jost-500-Medium.ttf",
        tam_tit=228,
        espacio_tit=24,
        y_tit=6125,
    )
    out = OUT_DIR / "M07_warhol_4476_1917.png"
    img.save(out, dpi=(300, 300), compress_level=3)
    del papel, img, p_arr
    gc.collect()
    return out


# ---------------------------------------------------------------------------
# M08 · NARBOROUGH (1814 / 1905) — Full-Bleed Dark Seismic Poetry
# ---------------------------------------------------------------------------
def m08_narborough():
    print("→ [M08/08] Narborough (Minimal Art)...")
    papel = np.asarray(_cover_nb(Image.open(NB / "seismic_bg.jpg").convert("RGB"), W, H), dtype=np.float32) / 255.0

    # Caligrafía real 1905 ("1814 · 4 August · Insel Narborough · Galapagos") flotando en oro-marfil
    s3 = Image.open(_ruta("seismes_1905_p3.jpg")).convert("L")
    sw_s, sh_s = s3.size
    ms_crop = s3.crop((int(780 * sw_s / 3820), int(325 * sh_s / 4423), int(3050 * sw_s / 3820), int(1560 * sh_s / 4423)))
    mw = 3900
    mh = int(round(ms_crop.height * mw / ms_crop.width))
    ms_rs = np.asarray(ms_crop.resize((mw, mh), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    ms_n = normalizar_contraste(ms_rs, 2.0, 82.0)
    ink_a = np.clip((0.72 - ms_n) / 0.55, 0.0, 1.0)
    ink_a[: int(mh * 0.056), int(mw * 0.56) : int(mw * 0.66)] = 0.0
    yy_m, xx_m = np.mgrid[0:mh, 0:mw].astype(np.float32)
    ink_a *= (
        np.clip(xx_m / 180.0, 0, 1) * np.clip((mw - 1 - xx_m) / 180.0, 0, 1)
        * np.clip(yy_m / 90.0, 0, 1) * np.clip((mh - 1 - yy_m) / 130.0, 0, 1)
    )
    gold = np.array([0.96, 0.89, 0.74], np.float32)[None, None, :]
    mx0, my0 = (W - mw) // 2, 740
    papel[my0 : my0 + mh, mx0 : mx0 + mw] = papel[my0 : my0 + mh, mx0 : mx0 + mw] * (1.0 - ink_a[:, :, None] * 0.90) + gold * (ink_a[:, :, None] * 0.90)

    # Cabeza de iguana marina 1924 (Isabel Cooper) en aguafuerte cobre-obsidiana
    ig_ink = Image.open(DESCARGAS / "cooper_iguana_head_1924.jpg").convert("L")
    iw = 1950
    ih = int(round(ig_ink.height * iw / ig_ink.width))
    ig_rs = np.asarray(ig_ink.resize((iw, ih), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
    ig_m = np.clip((0.93 - ig_rs) / 0.16, 0.0, 1.0)
    ig_c = tritono(normalizar_contraste(ig_rs, 4.0, 92.0), (0.06, 0.06, 0.07), (0.58, 0.34, 0.24), (0.95, 0.78, 0.62), 0.45)
    ix0, iy0 = 360, 4120
    sub_i = papel[iy0 : iy0 + ih, ix0 : ix0 + iw]
    papel[iy0 : iy0 + ih, ix0 : ix0 + iw] = sub_i * (1.0 - ig_m[:, :, None] * 0.92) + ig_c * (ig_m[:, :, None] * 0.92)

    _grano(papel, fuerza=0.015, semilla=105)
    img = Image.fromarray((papel * 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(img)
    _firma_minimal(
        draw,
        titulo="NARBOROUGH",
        subtitulo="FERNANDINA  ·  1814",
        credito="BNF / GALLICA (1905, PUBLIC DOMAIN)  ·  ISABEL COOPER (1924, PUBLIC DOMAIN)",
        color_tit=(242, 232, 214),
        color_sub=(232, 108, 62),
        color_cred=(146, 140, 134),
        fuente_tit="Jost-500-Medium.ttf",
        tam_tit=220,
        espacio_tit=26,
        y_tit=6140,
    )
    out = OUT_DIR / "M08_narborough_1814.png"
    img.save(out, dpi=(300, 300), compress_level=3)
    del papel, img, s3
    gc.collect()
    return out


def exportar_todo(rutas: list[Path]):
    PDF_A2.mkdir(parents=True, exist_ok=True)
    PDF_A0.mkdir(parents=True, exist_ok=True)
    for p in rutas:
        im = Image.open(p).convert("RGB")
        im.save(PDF_A2 / f"{p.stem}_A2.pdf", "PDF", resolution=300.0, quality=94)
        im.save(PDF_A0 / f"{p.stem}_A0.pdf", "PDF", resolution=150.0, quality=92)
        im.close()
        gc.collect()
        print(f"  ✓ {p.name} ({p.stat().st_size/(1024*1024):.1f} MB)")

    cat = OUT_DIR / "galapagos_minimal_art_A2_catalog.pdf"
    p0 = Image.open(rutas[0]).convert("RGB")
    rest = [Image.open(p).convert("RGB") for p in rutas[1:]]
    p0.save(cat, "PDF", save_all=True, append_images=rest, resolution=300.0, quality=90)
    for r in rest:
        r.close()
    p0.close()

    # Muro de galería 2×4 (los 8 pósters minimalistas juntos)
    pw, ph, gap, pad, rgap = 440, 622, 38, 60, 48
    wall = Image.new("RGB", (pad * 2 + pw * 4 + gap * 3, pad * 2 + ph * 2 + rgap), (22, 24, 27))
    dw = ImageDraw.Draw(wall)
    for i, p in enumerate(rutas):
        r, c = divmod(i, 4)
        x, y = pad + c * (pw + gap), pad + r * (ph + rgap)
        dw.rectangle((x + 6, y + 8, x + pw + 6, y + ph + 8), fill=(9, 10, 12))
        wall.paste(Image.open(p).resize((pw, ph), Image.Resampling.LANCZOS), (x, y))
    wall_p = OUT_DIR / "gallery_minimal_art_8_posters.jpg"
    wall.save(wall_p, quality=93)
    print(f"  ✓ Gallery: {wall_p} {wall.size} | Catalog: {cat.stat().st_size/(1024*1024):.1f} MB")


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rutas = [
        m01_el_progreso(),
        m02_iguana(),
        m03_seymour(),
        m04_chelonoidis(),
        m05_humboldt(),
        m06_warhol_iguana(),
        m07_warhol_4476(),
        m08_narborough(),
    ]
    exportar_todo(rutas)


if __name__ == "__main__":
    main()
