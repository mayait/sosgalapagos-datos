# SOS Galápagos · Universidad San Francisco de Quito (USFQ) · Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 — Colección Art Galápagos: serie de 5 pósters editoriales modernos (100 % inglés en láminas).
"""
Genera los 5 pósters modernos de la serie «Art Galápagos» (proporción serie A, 1:√2,
lado largo = 2000 px), la hoja de contacto (2000 px ancho) y 3 recortes de auditoría
al 100 % (1500 × 1000 px) usando mapas históricos restaurados locales.

Todo texto visible en los pósters, emblemas y pies de página está en inglés.
No aplica umbral duro sobre la tinta ni altera las licencias de terceros.
"""

from __future__ import annotations
import os

import json
import math
from pathlib import Path
from typing import Iterable, Tuple

import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

Image.MAX_IMAGE_PIXELS = 250_000_000

# ── Rutas ────────────────────────────────────────────────────────────────────
BASE = Path(os.environ.get("ENTREGAS", "entregas") + "/posters-modernos-galapagos")
TRAB = BASE / "trabajo"
AVANCES = BASE / "avances"
FUENTES = Path(os.environ.get("GEODATOS_DESCARGAS", "geodatos/descargas") + "/arte/fuentes")

MAPA_1948_CLEAN = TRAB / "ags1948_clean_native.png"
MAPA_1927_UNCOL = Path(
    os.environ.get("REPO", ".") + "/"
    "arte-mapas/archipielago-con-fondo-marino/datos/ags1927_na17_uncolored_full.png"
)
MAPA_1927_COLOR = Path(
    os.environ.get("REPO", ".") + "/"
    "arte-mapas/archipielago-con-fondo-marino/datos/ags1927_na17_color.jpg"
)
EMBLEM_DARK = TRAB / "emblema_en_dark.png"
EMBLEM_LIGHT = TRAB / "emblema_en_light.png"

# Dimensiones exactas A-series (1:√2, lado largo = 2000 px)
V_W, V_H = 1414, 2000
H_W, H_H = 2000, 1414

# ── Fuentes SIL OFL + auditoría de glifos ───────────────────────────────────
FONT_PATHS = {
    "jost_light": FUENTES / "Jost-300-Light.ttf",
    "jost_book": FUENTES / "Jost-400-Book.ttf",
    "jost_med": FUENTES / "Jost-500-Medium.ttf",
    "corm_reg": FUENTES / "CormorantGaramond-Regular.ttf",
    "corm_med": FUENTES / "CormorantGaramond-Medium.ttf",
    "corm_semi": FUENTES / "CormorantGaramond-SemiBold.ttf",
    "old_reg": FUENTES / "OldStandard-Regular.ttf",
    "old_ital": FUENTES / "OldStandard-Italic.ttf",
    "old_bold": FUENTES / "OldStandard-Bold.ttf",
}

CMAPS = {k: set(TTFont(p).getBestCmap().keys()) for k, p in FONT_PATHS.items()}
_FONT_CACHE: dict[Tuple[str, int], ImageFont.FreeTypeFont] = {}


def get_font(key: str, size: int) -> ImageFont.FreeTypeFont:
    ck = (key, size)
    if ck not in _FONT_CACHE:
        _FONT_CACHE[ck] = ImageFont.truetype(str(FONT_PATHS[key]), size)
    return _FONT_CACHE[ck]


def _pick_glyph_font(ch: str, key: str, size: int) -> Tuple[ImageFont.FreeTypeFont, str]:
    cp = ord(ch)
    if cp in CMAPS[key]:
        return get_font(key, size), key
    # Fallback limpio para símbolos tipográficos como ′ y ″ ausentes en Jost
    for fb in ("corm_med", "old_reg"):
        if cp in CMAPS[fb]:
            return get_font(fb, size), fb
    raise ValueError(f"Missing glyph U+{cp:04X} ({ch!r}) across all fonts!")


def measure_tracked(text: str, key: str, size: int, tracking: float = 0.0) -> float:
    total = 0.0
    for i, ch in enumerate(text):
        fnt, _ = _pick_glyph_font(ch, key, size)
        total += fnt.getlength(ch)
        if i < len(text) - 1:
            total += tracking
    return total


def draw_text(
    draw: ImageDraw.ImageDraw,
    xy: Tuple[float, float],
    text: str,
    key: str,
    size: int,
    fill: Tuple[int, int, int] | Tuple[int, int, int, int],
    tracking: float = 0.0,
    anchor: str = "la",
) -> float:
    """Dibuja texto verificando glifos y con tracking opcional ('la', 'ma', 'ra', 'mm')."""
    if tracking == 0.0 and all(ord(c) in CMAPS[key] for c in text):
        fnt = get_font(key, size)
        draw.text(xy, text, font=fnt, fill=fill, anchor=anchor)
        return fnt.getlength(text)

    total_w = measure_tracked(text, key, size, tracking)
    x, y = xy
    if anchor[0] == "m":
        cx = x - total_w / 2.0
    elif anchor[0] == "r":
        cx = x - total_w
    else:
        cx = x

    base_fnt = get_font(key, size)
    ascent, descent = base_fnt.getmetrics()
    if anchor[1] == "m":
        ty = y - (ascent - descent) / 2.0
        sub_anchor = "ls"
    elif anchor[1] == "s":
        ty = y
        sub_anchor = "ls"
    else:
        ty = y + ascent
        sub_anchor = "ls"

    for i, ch in enumerate(text):
        fnt, fk = _pick_glyph_font(ch, key, size)
        # Ajuste vertical discreto si es prima de Cormorant junto a Jost
        dy = -size * 0.06 if (fk != key and ch in "′″") else 0.0
        draw.text((cx, ty + dy), ch, font=fnt, fill=fill, anchor=sub_anchor)
        cx += fnt.getlength(ch) + (tracking if i < len(text) - 1 else 0.0)
    return total_w


def draw_wrapped(
    draw: ImageDraw.ImageDraw,
    x: float,
    y: float,
    lines: Iterable[str],
    key: str,
    size: int,
    fill: Tuple[int, int, int],
    leading: float,
    tracking: float = 0.0,
    anchor: str = "la",
) -> float:
    cy = y
    for ln in lines:
        draw_text(draw, (x, cy), ln, key, size, fill, tracking=tracking, anchor=anchor)
        cy += leading
    return cy


def paste_emblem(canvas: Image.Image, center_xy: Tuple[int, int], size_px: int, dark: bool = True, opacity: float = 0.88) -> None:
    emb = Image.open(EMBLEM_DARK if dark else EMBLEM_LIGHT).convert("RGBA")
    emb = emb.resize((size_px, size_px), Image.Resampling.LANCZOS)
    if opacity < 1.0:
        r, g, b, a = emb.split()
        a = a.point(lambda v: int(round(v * opacity)))
        emb = Image.merge("RGBA", (r, g, b, a))
    px = int(round(center_xy[0] - size_px / 2))
    py = int(round(center_xy[1] - size_px / 2))
    canvas.paste(emb, (px, py), emb)


def fit_cover(im: Image.Image, target_w: int, target_h: int, focus: Tuple[float, float] = (0.5, 0.5)) -> Tuple[Image.Image, Tuple[int, int, int, int]]:
    """Recorta conservando aspecto exacto (sin deformar) y escala con Lanczos."""
    sw, sh = im.size
    tr = target_w / target_h
    sr = sw / sh
    if sr > tr:
        nw = int(round(sh * tr))
        nh = sh
        ox = int(round((sw - nw) * focus[0]))
        oy = 0
    else:
        nw = sw
        nh = int(round(sw / tr))
        ox = 0
        oy = int(round((sh - nh) * focus[1]))
    ox = max(0, min(sw - nw, ox))
    oy = max(0, min(sh - nh, oy))
    sub = im.crop((ox, oy, ox + nw, oy + nh))
    # Leve micro-enfoque solo cuando reducimos bastante o ajustamos bordes
    out = sub.resize((target_w, target_h), Image.Resampling.LANCZOS)
    return out, (ox, oy, ox + nw, oy + nh)


def subtle_sharpen(im: Image.Image, radius: float = 0.7, percent: int = 38, threshold: int = 3) -> Image.Image:
    return im.filter(ImageFilter.UnsharpMask(radius=radius, percent=percent, threshold=threshold))


def max_a_size_info(crop_w: int, crop_h: int, slot_frac_w: float, slot_frac_h: float, orient: str) -> dict:
    """
    Estima el tamaño serie A máximo sostenible a ≥ 250 ppp reales en función del
    recorte nativo principal y la fracción de página que ocupa dentro del póster.
    """
    # (nombre, ancho_mm, alto_mm)
    if orient == "V":
        sizes = [("A0", 841, 1189), ("A1", 594, 841), ("A2", 420, 594), ("A3", 297, 420), ("A4", 210, 297)]
    else:
        sizes = [("A0", 1189, 841), ("A1", 841, 594), ("A2", 594, 420), ("A3", 420, 297), ("A4", 297, 210)]

    table = {}
    best_250 = "A4"
    found = False
    for name, w_mm, h_mm in sizes:
        slot_w_in = (w_mm * slot_frac_w) / 25.4
        slot_h_in = (h_mm * slot_frac_h) / 25.4
        ppi = min(crop_w / slot_w_in, crop_h / slot_h_in)
        table[name] = round(ppi, 1)
        if not found and ppi >= 250.0:
            best_250 = name
            found = True
    return {"max_a_250ppi": best_250, "ppi_por_formato": table}


# ── PÓSTER 01: SWISS TYPOGRAPHIC / INTERNATIONAL STYLE ──────────────────────
def build_poster_01(im48: Image.Image, im27u: Image.Image) -> dict:
    BG = (243, 239, 231)       # hueso cálido editorial
    INK = (26, 25, 23)         # grafito profundo
    MUTED = (102, 97, 89)
    RULE = (58, 55, 50)
    ACCENT = (198, 66, 43)     # bermellón volcánico sobrio

    canvas = Image.new("RGB", (V_W, V_H), BG)
    d = ImageDraw.Draw(canvas)

    M = 64  # margen exterior modular
    RIGHT = V_W - M
    COL_SPLIT = 886  # columna principal izq (822 px) | columna modular der (464 px)
    GAP = 28

    # Líneas estructurales maestras (1 px nítidas)
    d.line([(M, 58), (RIGHT, 58)], fill=RULE, width=2)
    d.text((M, 34), "", font=get_font("jost_med", 16), fill=INK)
    draw_text(d, (M, 30), "ART GALÁPAGOS  ·  SERIES I  ·  PLATE 01", "jost_med", 15, INK, tracking=2.6)
    draw_text(d, (RIGHT, 30), "SHEET N.A-17  ·  00°00′N  91°20′W", "jost_book", 15, MUTED, tracking=1.8, anchor="ra")

    # Banda superior tipográfica (y = 76..454)
    # Gran numeral suizo "00°" a la izquierda
    draw_text(d, (M - 10, 68), "00°", "jost_light", 288, INK, tracking=-6.0)
    # Línea roja ecuatorial cruzando sutilmente a la altura media del 00°
    d.line([(M, 412), (RIGHT, 412)], fill=RULE, width=1)
    d.line([(M, 412), (492, 412)], fill=ACCENT, width=3)
    draw_text(d, (M, 378), "EQUATOR LINE  ·  INTERSECTS WOLF VOLCANO AT 00°00′N", "jost_med", 13, ACCENT, tracking=2.1)

    # Columna derecha superior: título editorial suizo
    rx = COL_SPLIT + GAP
    d.line([(COL_SPLIT + GAP // 2, 58), (COL_SPLIT + GAP // 2, 1876)], fill=RULE, width=1)
    draw_text(d, (rx, 92), "BOLÍVAR CHANNEL", "jost_med", 16, ACCENT, tracking=2.8)
    draw_text(d, (rx, 130), "THE EQUATOR", "jost_med", 54, INK, tracking=-0.5)
    draw_text(d, (rx, 192), "& THE YOUNGEST", "jost_med", 54, INK, tracking=-0.5)
    draw_text(d, (rx, 254), "FIRE", "jost_med", 54, INK, tracking=-0.5)
    d.line([(rx, 336), (RIGHT, 336)], fill=ACCENT, width=2)
    draw_text(d, (rx, 355), "ISABELA & FERNANDINA  ·  WESTERN SHIELD", "jost_book", 14, MUTED, tracking=1.6)

    # ── Recorte principal: AGS 1948/©1949 restaurado (y = 438..1612) ──
    hero_box = (985, 3095, 2110, 4445)  # 1125 x 1350 px
    hero_w = COL_SPLIT - M
    hero_h = 1174
    hero_raw = im48.crop(hero_box)
    hero_img, hero_sub = fit_cover(hero_raw, hero_w, hero_h, focus=(0.50, 0.44))
    hero_img = subtle_sharpen(hero_img, radius=0.65, percent=34, threshold=3)
    # Leve ajuste de contraste cálido muy sutil sin alterar paleta original
    hero_img = ImageEnhance.Contrast(hero_img).enhance(1.03)
    canvas.paste(hero_img, (M, 438))
    d.rectangle([(M, 438), (M + hero_w, 438 + hero_h)], outline=RULE, width=1)

    # Indicador geométrico rojo sobre el borde izquierdo/derecho alineado al paralelo ecuatorial real (fila exacta y=3287)
    eq_frac = (3287.5 - (hero_box[1] + hero_sub[1])) / (hero_sub[3] - hero_sub[1])
    eq_y = int(round(438 + eq_frac * hero_h))
    d.line([(M - 22, eq_y), (M + 18, eq_y)], fill=ACCENT, width=3)
    d.line([(M + hero_w - 18, eq_y), (M + hero_w + 18, eq_y)], fill=ACCENT, width=3)
    draw_text(d, (M - 26, eq_y), "0°", "jost_med", 16, ACCENT, anchor="rm")

    # ── Columna derecha media: micro-recorte 1927 sin color (tinta pura) ──
    sec_w = RIGHT - rx
    sec_h = 376
    sec_box = (1760, 4050, 2630, 4760)  # Roca Redonda, C. Berkeley, Wolf Volcano & Equator line
    sec_raw = im27u.crop(sec_box)
    sec_img, _ = fit_cover(sec_raw, sec_w, sec_h, focus=(0.48, 0.50))
    sec_img = subtle_sharpen(sec_img, radius=0.6, percent=42, threshold=2)
    canvas.paste(sec_img, (rx, 438))
    d.rectangle([(rx, 438), (RIGHT, 438 + sec_h)], outline=RULE, width=1)
    draw_text(d, (rx, 826), "DETAIL B  ·  1927 UNCOLORED EDITION", "jost_med", 13, INK, tracking=1.6)
    draw_text(d, (rx, 848), "Original copperplate line work across Wolf Volcano.", "jost_light", 15, MUTED)

    d.line([(rx, 892), (RIGHT, 892)], fill=RULE, width=1)

    # Micro-historia en inglés (columna derecha)
    draw_text(d, (rx, 916), "GEOGRAPHIC NOTE", "jost_med", 14, ACCENT, tracking=2.2)
    story = [
        "Here the equator slices straight",
        "across Wolf Volcano, the highest",
        "summit in the archipelago.",
        "",
        "Between Isabela and Fernandina",
        "runs the narrow Bolívar Channel,",
        "swept by cold, nutrient-rich water",
        "upwelling from the eastward",
        "Cromwell Current.",
        "",
        "Both young shield volcanoes sit",
        "directly above the mantle plume,",
        "still raising fresh basaltic lava",
        "from the Pacific floor.",
    ]
    draw_wrapped(d, rx, 954, story, "jost_book", 21, INK, leading=28)

    # Datos técnicos modulares en la columna derecha (y = 1412..1612)
    d.line([(rx, 1390), (RIGHT, 1390)], fill=RULE, width=1)
    metrics = [
        ("HIGHEST SUMMIT", "1,707 m  ·  Wolf Volcano"),
        ("CHANNEL DEPTH", "~100 – 250 m (sill)"),
        ("UPWELLING SYSTEM", "Cromwell Undercurrent"),
        ("ERUPTIVE AGE", "~0.06 – 0.70 Ma"),
    ]
    my = 1408
    for lbl, val in metrics:
        draw_text(d, (rx, my), lbl, "jost_med", 12, MUTED, tracking=1.8)
        draw_text(d, (rx, my + 18), val, "jost_book", 19, INK)
        my += 52

    # Banda de leyenda / datos inferior bajo el mapa (y = 1644..1860)
    d.line([(M, 1638), (RIGHT, 1638)], fill=RULE, width=1)
    draw_text(d, (M, 1656), "PLATE A  ·  1948 / ©1949 LITHOGRAPHIC EDITION (RESTORED)", "jost_med", 14, INK, tracking=1.8)
    draw_text(d, (M, 1682), "Color hypsometry & diagonal ocean screen preserved from original sheet.", "jost_light", 16, MUTED)

    # Fila de 3 celdas KPI geométricas bajo la leyenda izquierda
    d.line([(M, 1732), (COL_SPLIT, 1732)], fill=RULE, width=1)
    kpis = [
        ("00°00′N", "EQUATORIAL CROSSING"),
        ("1.7 km", "WOLF SUMMIT ELEVATION"),
        ("2.2 °C+", "UPWELLING DROP"),
    ]
    cw = (COL_SPLIT - M) // 3
    for idx, (big, cap) in enumerate(kpis):
        kx = M + idx * cw
        if idx > 0:
            d.line([(kx - 12, 1744), (kx - 12, 1852)], fill=RULE, width=1)
        draw_text(d, (kx, 1748), big, "jost_light", 46, ACCENT if idx == 0 else INK)
        draw_text(d, (kx, 1814), cap, "jost_med", 12, MUTED, tracking=1.6)

    # Diagrama minimalista de perfil transversal (Fernandina - Canal Bolívar - Isabela) en col der
    d.line([(rx, 1638), (RIGHT, 1638)], fill=RULE, width=1)
    draw_text(d, (rx, 1656), "SCHEMATIC CROSS-SECTION  ·  W → E", "jost_med", 13, INK, tracking=1.6)
    base_sea = 1796
    d.line([(rx, base_sea), (RIGHT, base_sea)], fill=(120, 145, 160), width=1)
    # Fernandina shield, Bolívar trough, Wolf/Darwin shield
    prof = [
        (rx + 6, base_sea + 32),
        (rx + 40, base_sea - 4),
        (rx + 90, base_sea - 56),
        (rx + 126, base_sea - 62),
        (rx + 144, base_sea - 50),
        (rx + 178, base_sea - 2),
        (rx + 210, base_sea + 22),
        (rx + 242, base_sea - 2),
        (rx + 296, base_sea - 78),
        (rx + 326, base_sea - 86),
        (rx + 356, base_sea - 76),
        (rx + 406, base_sea - 8),
        (RIGHT - 6, base_sea + 34),
    ]
    d.polygon(prof + [(RIGHT - 6, base_sea + 40), (rx + 6, base_sea + 40)], fill=(224, 217, 204))
    d.line(prof, fill=INK, width=2)
    draw_text(d, (rx + 114, base_sea - 84), "FERNANDINA", "jost_med", 11, MUTED, tracking=1.2, anchor="ma")
    draw_text(d, (rx + 326, base_sea - 108), "WOLF", "jost_med", 11, ACCENT, tracking=1.2, anchor="ma")
    draw_text(d, (rx + 210, base_sea + 36), "BOLÍVAR CH.", "jost_med", 10, MUTED, tracking=1.0, anchor="ma")
    draw_text(d, (rx + 6, base_sea - 18), "0 m", "jost_light", 11, MUTED)

    # Pie institucional 100 % inglés
    d.line([(M, 1876), (RIGHT, 1876)], fill=RULE, width=2)
    draw_text(
        d,
        (M, 1898),
        "SOURCE: AMERICAN GEOGRAPHICAL SOCIETY, SHEET N.A-17 (1948 / ©1949 & 1927 ED.)  ·  AGSL/UWM LIBRARIES",
        "jost_med",
        13,
        INK,
        tracking=1.1,
    )
    draw_text(
        d,
        (M, 1924),
        "1927 EDITION: PUBLIC DOMAIN (US)  ·  1948 / ©1949: UNRENEWED REGISTRATION PENDING OFFICIAL CONFIRMATION  ·  ART GALÁPAGOS",
        "jost_light",
        12,
        MUTED,
        tracking=0.9,
    )
    paste_emblem(canvas, (RIGHT - 34, 1922), 68, dark=True, opacity=0.9)

    out_path = AVANCES / "01-bolivar-channel-swiss.png"
    canvas.save(out_path, optimize=True)
    return {
        "file": out_path.name,
        "size_px": (V_W, V_H),
        "orient": "V",
        "primary_source": "AGS 1948/©1949 N.A-17 (restored)",
        "primary_crop_px": (hero_sub[2] - hero_sub[0], hero_sub[3] - hero_sub[1]),
        "slot_frac": (hero_w / V_W, hero_h / V_H),
        "secondary_source": "AGS 1927 N.A-17 uncolored (33889)",
        "secondary_crop_px": (sec_box[2] - sec_box[0], sec_box[3] - sec_box[1]),
        **max_a_size_info(hero_sub[2] - hero_sub[0], hero_sub[3] - hero_sub[1], hero_w / V_W, hero_h / V_H, "V"),
        "audit_zones": {
            "hero_100": (hero_w, hero_h),
        },
    }


# ── PÓSTER 02: CONTEMPORARY GALLERY / MINIMALIST ABYSSAL ────────────────────
def build_poster_02(im48: Image.Image) -> dict:
    # Fondo azul abisal sobrio con sutil gradiente batimétrico vertical
    top_rgb = np.array([17, 36, 51], dtype=np.float32)    # #112433
    bot_rgb = np.array([8, 19, 29], dtype=np.float32)     # #08131D
    yy = np.linspace(0.0, 1.0, V_H, dtype=np.float32)[:, None, None]
    bg_arr = (top_rgb * (1.0 - yy) + bot_rgb * yy).astype(np.uint8)
    bg_arr = np.broadcast_to(bg_arr, (V_H, V_W, 3)).copy()
    canvas = Image.fromarray(bg_arr, mode="RGB")
    d = ImageDraw.Draw(canvas)

    IVORY = (240, 234, 222)
    SILVER = (176, 189, 196)
    MUTED = (126, 144, 155)
    SAND = (206, 179, 134)
    LINE = (72, 95, 110)

    # Enorme espacio negativo oceánico: ventana flotante centrada
    win_w, win_h = 742, 872
    wx = (V_W - win_w) // 2 - 22  # desplazamiento sutil para escala vertical derecha
    wy = 516

    # Encabezado etéreo de galería
    draw_text(d, (V_W / 2, 168), "PLATE II   ·   NORTHERN OUTLIERS", "jost_light", 16, SILVER, tracking=4.5, anchor="ma")
    d.line([(V_W / 2 - 42, 208), (V_W / 2 + 42, 208)], fill=SAND, width=1)
    draw_text(d, (V_W / 2, 250), "North of the Platform", "corm_reg", 86, IVORY, tracking=1.0, anchor="ma")
    draw_text(d, (V_W / 2, 358), "DARWIN  &  WOLF   ·   01°23′N – 01°41′N   ·   91°49′W – 92°00′W", "jost_light", 15, SILVER, tracking=2.6, anchor="ma")

    # Recorte limpio de AGS 1948/©1949 (Darwin/Culpepper y Wolf/Wenman + fosa 3000 m)
    # Excluye el marco vertical izquierdo (x=680) dejando solo océano puro
    box_48 = (712, 1005, 1492, 1920)  # 780 x 915 px
    raw_c = im48.crop(box_48)
    win_im, win_sub = fit_cover(raw_c, win_w, win_h, focus=(0.50, 0.50))
    # Gradación muy contenida de galería: baja un poco el brillo del agua celeste para
    # armonizar con el fondo abisal, preservando íntegramente sondas, tramas e islas
    arr_w = np.asarray(win_im, dtype=np.float32) / 255.0
    # Tono ligeramente más fresco/sereno sin perder la lectura de las tintas
    arr_w = np.clip(arr_w ** 1.07, 0.0, 1.0)
    win_im = subtle_sharpen(Image.fromarray((arr_w * 255).astype(np.uint8)), radius=0.65, percent=36, threshold=3)

    # Doble paspartú de galería muy fino flotando sobre el azul abisal
    d.rectangle([(wx - 18, wy - 18), (wx + win_w + 18, wy + win_h + 18)], outline=LINE, width=1)
    canvas.paste(win_im, (wx, wy))
    d.rectangle([(wx, wy), (wx + win_w, wy + win_h)], outline=(218, 212, 200), width=1)

    # Pequeñas miras de esquina en la ventana
    for cx, cy, dx, dy in [
        (wx - 28, wy - 28, 12, 12),
        (wx + win_w + 28, wy - 28, -12, 12),
        (wx - 28, wy + win_h + 28, 12, -12),
        (wx + win_w + 28, wy + win_h + 28, -12, -12),
    ]:
        d.line([(cx, cy), (cx + dx, cy)], fill=SAND, width=1)
        d.line([(cx, cy), (cx, cy + dy)], fill=SAND, width=1)

    # ── Escala vertical sutil de profundidad (0 m -> -3,000 m) a la derecha ──
    sx = wx + win_w + 76
    y_top, y_bot = wy + 18, wy + win_h - 18
    d.line([(sx, y_top), (sx, y_bot)], fill=LINE, width=1)
    # Relleno sutil de barra de columna de agua
    for i in range(60):
        t0 = i / 60.0
        t1 = (i + 1) / 60.0
        c = tuple(int(round(v0 * (1 - t0) + v1 * t0)) for v0, v1 in zip((122, 166, 182), (16, 40, 58)))
        d.rectangle([(sx - 4, int(y_top + t0 * (y_bot - y_top))), (sx - 1, int(y_top + t1 * (y_bot - y_top)))], fill=c)

    depth_ticks = [
        (0, "0 m", "Sea surface", SAND),
        (500, "−500 m", "", SILVER),
        (1000, "−1,000 m", "", SILVER),
        (2000, "−2,000 m", "", SILVER),
        (2500, "−2,500 m", "Abyssal floor", SAND),
        (3000, "−3,000 m", "Wolf trough", SILVER),
    ]
    for dm, lbl, note, col in depth_ticks:
        ty = y_top + (dm / 3000.0) * (y_bot - y_top)
        is_hi = col == SAND
        d.line([(sx - 10 if is_hi else sx - 5, ty), (sx + (16 if is_hi else 9), ty)], fill=col, width=2 if is_hi else 1)
        draw_text(d, (sx + 24, ty), lbl, "jost_med" if is_hi else "jost_light", 13, col, tracking=1.0, anchor="lm")
        if note:
            draw_text(d, (sx + 24, ty + 18), note, "corm_reg", 15, MUTED, anchor="lm")

    # Etiqueta discreta bajo ventana
    draw_text(d, (wx, wy + win_h + 30), "DARWIN & WOLF ISLANDS  ·  DEPTHS IN METERS (1948 / ©1949)", "jost_light", 12, MUTED, tracking=1.6)
    draw_text(d, (wx + win_w, wy + win_h + 30), "SOUNDINGS: 3,384 m SE OF WOLF", "jost_light", 12, MUTED, tracking=1.4, anchor="ra")

    # Micro-relato poético-científico centrado con mucho aire
    story_lines = [
        "Separated by 160 kilometers of open Pacific from the main Galápagos shelf,",
        "Culpepper and Wenman are the eroded crowns of ancient volcanic shields—",
        "two solitary pinnacles rising abruptly from depths exceeding 2,500 meters.",
    ]
    draw_wrapped(d, V_W / 2, 1524, story_lines, "corm_reg", 27, IVORY, leading=40, anchor="ma")

    # Fila minimalista de tres datos separados por finos puntos
    d.line([(V_W / 2 - 210, 1682), (V_W / 2 + 210, 1682)], fill=LINE, width=1)
    draw_text(
        d,
        (V_W / 2, 1712),
        "~160 km FROM SHELF     ·     > 2,500 m BASE DEPTH     ·     168 m / 253 m SUMMITS",
        "jost_light",
        14,
        SILVER,
        tracking=2.0,
        anchor="ma",
    )

    # Pie discreto de galería 100 % inglés
    d.line([(96, 1876), (V_W - 96, 1876)], fill=LINE, width=1)
    draw_text(
        d,
        (96, 1898),
        "SOURCE: AMERICAN GEOGRAPHICAL SOCIETY, SHEET N.A-17 (1948 / ©1949)  ·  AGSL/UWM LIBRARIES",
        "jost_book",
        13,
        SILVER,
        tracking=1.1,
    )
    draw_text(
        d,
        (96, 1924),
        "REGISTRATION UNRENEWED IN 1975–78 CCE INDICES; PENDING OFFICIAL CONFIRMATION  ·  ART GALÁPAGOS",
        "jost_light",
        12,
        MUTED,
        tracking=0.9,
    )
    paste_emblem(canvas, (V_W - 130, 1922), 68, dark=False, opacity=0.88)

    out_path = AVANCES / "02-northern-outliers-minimal.png"
    canvas.save(out_path, optimize=True)
    return {
        "file": out_path.name,
        "size_px": (V_W, V_H),
        "orient": "V",
        "primary_source": "AGS 1948/©1949 N.A-17 (restored)",
        "primary_crop_px": (win_sub[2] - win_sub[0], win_sub[3] - win_sub[1]),
        "slot_frac": (win_w / V_W, win_h / V_H),
        **max_a_size_info(win_sub[2] - win_sub[0], win_sub[3] - win_sub[1], win_w / V_W, win_h / V_H, "V"),
    }


# ── PÓSTER 03: MID-CENTURY MODERN / NATIONAL PARK EDITORIAL (HORIZONTAL) ────
def build_poster_03(im27c: Image.Image) -> dict:
    # Recorte panorámico de AGS 1927 color (Santa Cruz, Santiago, Baltra, Rábida, Daphne, Pinzón)
    # Limita x1=3455 para evitar cortar Isla Santa Fé en el borde derecho
    pano_box = (1975, 3260, 3455, 4445)  # 1480 x 1185 px
    pano_raw = im27c.crop(pano_box)

    # Extraer paleta real directamente de la propia litografía de 1927
    arr = np.asarray(pano_raw, dtype=np.float32)
    r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]

    def sample_hex(mask, fallback):
        pts = arr[mask]
        if len(pts) < 50:
            return fallback
        m = np.median(pts, axis=0).astype(int)
        return tuple(int(v) for v in m)

    sw_ocean = sample_hex((g > r + 4) & (b > 110) & (r < 142), (120, 138, 120))
    sw_shelf = sample_hex((r > 180) & (g > 180) & (b > 140) & (r - b < 50), (195, 188, 152))
    sw_olive = sample_hex((r > 112) & (r < 162) & (g > r + 5) & (b < 108), (126, 140, 96))
    sw_ochre = sample_hex((r > 195) & (g > 148) & (g < 192) & (b < 118), (220, 166, 98))
    sw_sienna = sample_hex((r > 158) & (r < 208) & (g > 90) & (g < 138) & (b < 82), (186, 114, 62))

    # Colores editoriales mid-century armonizados con la litografía
    CREAM = (244, 238, 224)
    RUST = (171, 86, 48)      # bloque plano cálido retro armonizado con sienna de la carta
    INK = (35, 32, 27)
    DARK_SAGE = (62, 74, 59)

    canvas = Image.new("RGB", (H_W, H_H), CREAM)
    d = ImageDraw.Draw(canvas)

    PAD = 54
    PANEL_W = 594
    PANEL_X1 = PAD + PANEL_W

    # Bloque de color plano izquierdo (estilo cartel de Parque Nacional mid-century)
    d.rectangle([(PAD, PAD), (PANEL_X1, H_H - PAD - 78)], fill=RUST)
    # Acento geométrico superior en oliva/salvia de la propia carta (evoca la plataforma marina)
    d.rectangle([(PAD, PAD), (PANEL_X1, PAD + 74)], fill=DARK_SAGE)
    draw_text(d, (PAD + 34, PAD + 29), "PLATE 03   ·   CENTRAL PLATFORM", "jost_med", 15, CREAM, tracking=2.8)

    # Símbolo geométrico solar/plataforma mid-century (tres arcos concéntricos de curvas de nivel)
    gx, gy = PAD + PANEL_W - 110, PAD + 240
    for rad, col in [(64, (192, 108, 66)), (44, sw_ochre), (24, CREAM)]:
        d.ellipse([(gx - rad, gy - rad), (gx + rad, gy + rad)], fill=col)

    # Gran titular display apilado en mayúsculas limpias
    tx = PAD + 34
    draw_text(d, (tx, 344), "THE", "jost_med", 94, CREAM, tracking=1.0)
    draw_text(d, (tx, 434), "SHALLOW", "jost_med", 94, CREAM, tracking=-1.0)
    draw_text(d, (tx, 524), "HEART", "jost_med", 94, CREAM, tracking=1.0)

    d.line([(tx, 650), (PANEL_X1 - 34, 650)], fill=CREAM, width=3)
    draw_text(d, (tx, 676), "SANTA CRUZ · SANTIAGO · BALTRA", "jost_med", 17, CREAM, tracking=2.2)

    # Historia breve en inglés dentro del bloque cálido
    story = [
        "Beneath these central islands lies a",
        "broad submarine shelf shallower than",
        "200 meters—binding Sullivan Bay,",
        "Rábida, Daphne, and Itabaca Channel",
        "into one quiet, sunlit platform above",
        "the deeper Pacific basin.",
    ]
    draw_wrapped(d, tx, 742, story, "jost_book", 22, (249, 243, 232), leading=32)

    # Datos rápidos en estilo ficha de parque
    d.line([(tx, 976), (PANEL_X1 - 34, 976)], fill=(214, 152, 120), width=1)
    draw_text(d, (tx, 1002), "SHELF DEPTH", "jost_med", 12, (245, 224, 206), tracking=2.0)
    draw_text(d, (tx, 1024), "< 200 m", "jost_med", 38, CREAM)
    draw_text(d, (tx + 228, 1002), "COORDINATES", "jost_med", 12, (245, 224, 206), tracking=2.0)
    draw_text(d, (tx + 228, 1030), "00°15′S – 00°45′S", "jost_book", 22, CREAM)
    draw_text(d, (tx, 1094), "LANDMARKS", "jost_med", 12, (245, 224, 206), tracking=2.0)
    draw_text(d, (tx, 1118), "Itabaca Channel · Sullivan Bay · Rábida · Daphne · Pinzón", "jost_book", 17, (249, 243, 232))

    # Franja inferior izquierda oscura con edición
    d.rectangle([(PAD, 1196), (PANEL_X1, H_H - PAD - 78)], fill=INK)
    draw_text(d, (tx, 1226), "LITHOGRAPHIC EDITION  ·  1927 COLOR PRINT (N.A-17)", "jost_med", 14, sw_ochre, tracking=1.6)
    draw_text(d, (tx, 1250), "First Provisional Edition · Public Domain (United States)", "jost_light", 13, (205, 198, 184), tracking=0.8)

    # ── Ventana panorámica derecha: AGS 1927 color (4991) ──
    map_x = PANEL_X1 + 28
    map_y = PAD
    map_w = H_W - PAD - map_x
    map_h = 1044
    pano_img, pano_sub = fit_cover(pano_raw, map_w, map_h, focus=(0.50, 0.50))
    pano_img = subtle_sharpen(pano_img, radius=0.65, percent=36, threshold=3)
    canvas.paste(pano_img, (map_x, map_y))
    d.rectangle([(map_x, map_y), (map_x + map_w, map_y + map_h)], outline=INK, width=2)

    # ── Barra de 5 muestras de color reales extraídas de la litografía ──
    sy = map_y + map_h + 24
    sh_bar = H_H - PAD - 78 - sy  # ~160 px
    draw_text(d, (map_x, sy), "LITHOGRAPHIC PALETTE  ·  SAMPLED FROM 1927 MAP", "jost_med", 13, INK, tracking=2.0)

    swatches = [
        ("OCEAN SAGE", sw_ocean),
        ("SHALLOW SHELF", sw_shelf),
        ("COASTAL OLIVE", sw_olive),
        ("HIGHLAND OCHRE", sw_ochre),
        ("CALDERA SIENNA", sw_sienna),
    ]
    sgap = 14
    sw_w = (map_w - sgap * (len(swatches) - 1)) // len(swatches)
    for i, (name, col) in enumerate(swatches):
        bx = map_x + i * (sw_w + sgap)
        by = sy + 28
        bh = sh_bar - 68
        d.rectangle([(bx, by), (bx + sw_w, by + bh)], fill=col, outline=INK, width=1)
        hex_c = "#{:02X}{:02X}{:02X}".format(*col)
        draw_text(d, (bx, by + bh + 9), name, "jost_med", 12, INK, tracking=1.3)
        draw_text(d, (bx, by + bh + 26), hex_c, "jost_light", 12, (98, 92, 82), tracking=1.0)

    # Pie institucional limpio 100 % inglés
    fy = H_H - PAD - 56
    d.line([(PAD, fy), (H_W - PAD, fy)], fill=INK, width=2)
    draw_text(
        d,
        (PAD, fy + 16),
        "SOURCE: AMERICAN GEOGRAPHICAL SOCIETY, SHEET N.A-17 (1927 COLOR EDITION)  ·  PUBLIC DOMAIN (US)  ·  AGSL/UWM LIBRARIES",
        "jost_med",
        13,
        INK,
        tracking=1.1,
    )
    draw_text(
        d,
        (PAD, fy + 40),
        "ART GALÁPAGOS  ·  HISTORICAL LITHOGRAPH SERIES  ·  NO HARD THRESHOLD APPLIED",
        "jost_light",
        12,
        (100, 94, 83),
        tracking=1.2,
    )
    paste_emblem(canvas, (H_W - PAD - 32, fy + 33), 64, dark=True, opacity=0.92)

    out_path = AVANCES / "03-platform-heart-midcentury.png"
    canvas.save(out_path, optimize=True)
    return {
        "file": out_path.name,
        "size_px": (H_W, H_H),
        "orient": "H",
        "primary_source": "AGS 1927 N.A-17 color (4991)",
        "primary_crop_px": (pano_sub[2] - pano_sub[0], pano_sub[3] - pano_sub[1]),
        "slot_frac": (map_w / H_W, map_h / H_H),
        "swatches": {n: "#{:02X}{:02X}{:02X}".format(*c) for n, c in swatches},
        **max_a_size_info(pano_sub[2] - pano_sub[0], pano_sub[3] - pano_sub[1], map_w / H_W, map_h / H_H, "H"),
    }


# ── PÓSTER 04: SCIENTIFIC MONOGRAPH / ARCHIVAL BROADSHEET ───────────────────
def build_poster_04(im27u: Image.Image, im48: Image.Image) -> dict:
    PAPER = (245, 241, 232)    # #F5F1E8 papel algodón crema
    INK = (30, 28, 25)
    MUTED = (98, 92, 82)
    ACCENT = (128, 66, 44)     # sepia/óxido muy discreto

    canvas = Image.new("RGB", (V_W, V_H), PAPER)
    d = ImageDraw.Draw(canvas)

    # Doble filete exterior de catálogo científico de museo
    d.rectangle([(36, 36), (V_W - 36, V_H - 36)], outline=INK, width=2)
    d.rectangle([(48, 48), (V_W - 48, V_H - 48)], outline=INK, width=1)

    M = 92
    R = V_W - M

    # Cabecera clásica centrada
    draw_text(
        d,
        (V_W / 2, 74),
        "MONOGRAPH OF THE GALÁPAGOS ARCHIPELAGO   ·   NATURAL HISTORY FOLIO",
        "old_reg",
        15,
        MUTED,
        tracking=2.0,
        anchor="ma",
    )
    d.line([(M, 108), (R, 108)], fill=INK, width=1)
    draw_text(d, (M, 120), "PLATE IV", "old_ital", 19, ACCENT)
    draw_text(d, (R, 120), "EASTERN ARCHIPELAGO", "old_reg", 16, MUTED, tracking=1.6, anchor="ra")

    draw_text(d, (V_W / 2, 152), "The Oldest Shores", "old_reg", 78, INK, tracking=0.5, anchor="ma")
    draw_text(
        d,
        (V_W / 2, 244),
        "SAN CRISTÓBAL (CHATHAM)   &   ESPAÑOLA (HOOD)",
        "old_reg",
        19,
        MUTED,
        tracking=2.6,
        anchor="ma",
    )
    d.line([(M, 286), (R, 286)], fill=INK, width=1)
    d.line([(M, 292), (R, 292)], fill=INK, width=1)

    # ── Lámina principal con margen graduado de latitud/longitud ──
    # Encuadre exacto para incluir San Cristóbal, Santa Fé, Macgowen y 100 % de Española sin cortar
    main_box = (4565, 5545, 6055, 7255)  # 1490 x 1710 px
    gw = 898
    gh = 1030
    gx0 = (V_W - gw) // 2
    gy0 = 332
    gx1, gy1 = gx0 + gw, gy0 + gh

    main_raw = im27u.crop(main_box)
    main_im, main_sub = fit_cover(main_raw, gw, gh, focus=(0.50, 0.50))
    main_im = subtle_sharpen(main_im, radius=0.6, percent=40, threshold=2)
    canvas.paste(main_im, (gx0, gy0))

    # Marco graduado (alternancia blanco/negro estilo lámina IMW / cartográfica clásica)
    d.rectangle([(gx0 - 12, gy0 - 12), (gx1 + 12, gy1 + 12)], outline=INK, width=2)
    d.rectangle([(gx0, gy0), (gx1, gy1)], outline=INK, width=1)
    # Segmentos alternados de graduación
    n_x = 12
    for i in range(n_x):
        if i % 2 == 0:
            x0 = gx0 + i * gw / n_x
            x1 = gx0 + (i + 1) * gw / n_x
            d.rectangle([(x0, gy0 - 10), (x1, gy0 - 2)], fill=INK)
            d.rectangle([(x0, gy1 + 2), (x1, gy1 + 10)], fill=INK)
    n_y = 10
    for i in range(n_y):
        if i % 2 == 0:
            y0 = gy0 + i * gh / n_y
            y1 = gy0 + (i + 1) * gh / n_y
            d.rectangle([(gx0 - 10, y0), (gx0 - 2, y1)], fill=INK)
            d.rectangle([(gx1 + 2, y0), (gx1 + 10, y1)], fill=INK)

    # Etiquetas de coordenadas en los bordes del marco graduado
    draw_text(d, (gx0, gy0 - 30), "89°55′W", "old_reg", 13, MUTED)
    draw_text(d, (gx0 + gw * 0.5, gy0 - 30), "89°35′W", "old_reg", 13, MUTED, anchor="ma")
    draw_text(d, (gx1, gy0 - 30), "89°15′W", "old_reg", 13, MUTED, anchor="ra")
    draw_text(d, (gx0, gy1 + 18), "01°30′S  ·  1:1,000,000 SCALE", "old_ital", 14, MUTED)
    draw_text(d, (gx1, gy1 + 18), "AGS 1927 UNCOLORED EDITION (33889)", "old_reg", 12, MUTED, tracking=1.0, anchor="ra")

    # ── Banda inferior de monografía (dos columnas con filete divisor) ──
    d.line([(M, 1412), (R, 1412)], fill=INK, width=1)
    d.line([(M, 1418), (R, 1418)], fill=INK, width=1)

    split_x = 640
    # Izquierda: detalle color AGS 1948/©1949 de Roca Dalrymple / Kicker Rock / Bahía de Stephens
    inset_w = split_x - M - 24
    inset_h = 314
    ix, iy = M, 1446
    dal_box = (3695, 4120, 4195, 4545)  # 500 x 425 px
    dal_raw = im48.crop(dal_box)
    dal_im, _ = fit_cover(dal_raw, inset_w, inset_h, focus=(0.50, 0.50))
    dal_im = subtle_sharpen(dal_im, radius=0.65, percent=34, threshold=3)
    canvas.paste(dal_im, (ix, iy))
    d.rectangle([(ix, iy), (ix + inset_w, iy + inset_h)], outline=INK, width=1)
    draw_text(d, (ix, iy + inset_h + 14), "FIG. 4a — DALRYMPLE & KICKER ROCK (1948 / ©1949)", "old_bold", 12, INK, tracking=0.8)
    draw_text(d, (ix, iy + inset_h + 36), "Stephens Bay & Wreck Bay, western San Cristóbal.", "old_ital", 15, MUTED)

    # Divisor vertical
    d.line([(split_x, 1436), (split_x, 1842)], fill=INK, width=1)

    # Derecha: historia breve + ficha técnica de catálogo
    fx = split_x + 32
    fw = R - fx
    story = [
        "Carried eastward for millions of years away from the",
        "Galápagos hotspot by the Nazca Plate, San Cristóbal",
        "and Española preserve the archipelago’s oldest exposed",
        "lava. Wind and surf have carved their shield flanks into",
        "terraced cliffs, wide bays, and vertical tuff spires",
        "such as Dalrymple Rock and Kicker Rock.",
    ]
    draw_wrapped(d, fx, 1446, story, "old_reg", 20, INK, leading=28)

    d.line([(fx, 1632), (R, 1632)], fill=INK, width=1)
    rows = [
        ("PLATE", "IV  ·  Eastern Archipelago"),
        ("COORDINATES", "00°40′S – 01°28′S  ·  89°15′W – 89°55′W"),
        ("GEOLOGIC AGE", "2.4 – 4.0 Ma  (Nazca Plate drift)"),
        ("KEY LANDMARK", "Dalrymple Rock / Kicker Rock"),
        ("EDITION", "1927 (PD, US)  ·  Inset 1948 / ©1949"),
    ]
    ry = 1648
    for lbl, val in rows:
        draw_text(d, (fx, ry), lbl, "old_bold", 13, ACCENT, tracking=1.4)
        draw_text(d, (fx + 168, ry), val, "old_reg", 15, INK)
        ry += 34
        d.line([(fx, ry - 6), (R, ry - 6)], fill=(214, 206, 192), width=1)

    # Pie institucional archivístico 100 % inglés
    d.line([(M, 1858), (R, 1858)], fill=INK, width=1)
    draw_text(
        d,
        (M, 1876),
        "SOURCE: AMERICAN GEOGRAPHICAL SOCIETY, SHEET N.A-17 (1927 & 1948 / ©1949)  ·  AGSL/UWM LIBRARIES",
        "old_reg",
        13,
        INK,
        tracking=0.6,
    )
    draw_text(
        d,
        (M, 1900),
        "1927 EDITION: PUBLIC DOMAIN (US)  ·  1948 INSET: PENDING RENEWAL CONFIRMATION  ·  ART GALÁPAGOS",
        "old_ital",
        13,
        MUTED,
    )
    paste_emblem(canvas, (R - 30, 1898), 64, dark=True, opacity=0.88)

    out_path = AVANCES / "04-eastern-shores-archival.png"
    canvas.save(out_path, optimize=True)
    return {
        "file": out_path.name,
        "size_px": (V_W, V_H),
        "orient": "V",
        "primary_source": "AGS 1927 N.A-17 uncolored (33889)",
        "primary_crop_px": (main_sub[2] - main_sub[0], main_sub[3] - main_sub[1]),
        "slot_frac": (gw / V_W, gh / V_H),
        "inset_source": "AGS 1948/©1949 N.A-17 (restored)",
        "inset_crop_px": (dal_box[2] - dal_box[0], dal_box[3] - dal_box[1]),
        **max_a_size_info(main_sub[2] - main_sub[0], main_sub[3] - main_sub[1], gw / V_W, gh / V_H, "V"),
    }


# ── PÓSTER 05: CONTEMPORARY CONTRAST TRIPTYCH (HORIZONTAL) ──────────────────
def build_poster_05(im27u: Image.Image, im48: Image.Image) -> dict:
    BG = (20, 22, 25)         # carbón arquitectónico
    CREAM = (242, 236, 224)
    SILVER = (176, 179, 182)
    MUTED = (128, 132, 136)
    AMBER = (218, 128, 66)    # acento de la rampa andina / volcánica
    TEAL = (114, 171, 182)    # acento batimétrico de la fosa
    GUTTER = 22
    PAD = 48

    canvas = Image.new("RGB", (H_W, H_H), BG)
    d = ImageDraw.Draw(canvas)

    # Titular contemporáneo de alto impacto (y = 40..192)
    draw_text(d, (PAD, 40), "SERIES I  ·  PLATE 05  ·  SHEET N.A-17  (1:1,000,000)", "jost_med", 14, AMBER, tracking=2.8)
    draw_text(d, (H_W - PAD, 40), "92°W   ←   1,500 km   →   78°W", "jost_light", 14, SILVER, tracking=2.2, anchor="ra")
    draw_text(d, (PAD, 66), "TWO WORLDS ON ONE SHEET", "jost_med", 74, CREAM, tracking=0.8)
    draw_text(
        d,
        (PAD, 158),
        "A single historical lithograph spans an entire tectonic conveyor belt—from young Pacific hotspot shields to the subduction trench below the Andes.",
        "jost_light",
        20,
        SILVER,
    )
    d.line([(PAD, 200), (H_W - PAD, 200)], fill=(64, 68, 72), width=1)

    # Geometría del tríptico arquitectónico (y = 222..1262 -> alto 1040 px)
    PY = 222
    PH = 1038
    AW = 516   # Panel A: Fernandina & Wolf (1927 uncolored)
    BW = 918   # Panel B: Fosa Ecuador-Colombia + Malpelo inset (1948/©1949)
    CW = H_W - 2 * PAD - AW - BW - 2 * GUTTER  # Panel C: 426 px (SYNOPTICAL INDEX + rampa)

    AX = PAD
    BX = AX + AW + GUTTER
    CX = BX + BW + GUTTER

    # ── PANEL A: Oceanic Hotspot (AGS 1927 uncolored 33889) ──
    box_a = (1580, 4120, 2680, 5620)  # 1100 x 1500 px (Fernandina, Wolf, Bolívar Ch.)
    raw_a = im27u.crop(box_a)
    img_a, sub_a = fit_cover(raw_a, AW, PH - 68, focus=(0.48, 0.45))
    img_a = subtle_sharpen(img_a, radius=0.6, percent=42, threshold=2)
    canvas.paste(img_a, (AX, PY))
    d.rectangle([(AX, PY), (AX + AW, PY + PH - 68)], outline=CREAM, width=1)
    d.rectangle([(AX, PY + PH - 68), (AX + AW, PY + PH)], fill=(30, 33, 37))
    draw_text(d, (AX + 16, PY + PH - 56), "A  ·  OCEANIC FIRE  ·  1927 ED.", "jost_med", 13, AMBER, tracking=2.0)
    draw_text(d, (AX + 16, PY + PH - 34), "Fernandina & Wolf Volcano · hotspot birthplace", "jost_light", 15, CREAM)

    # ── PANEL B: Ecuador–Colombia Trench & Andes + Malpelo inset (AGS 1948/©1949) ──
    box_b = (5080, 1450, 7450, 4680)  # 2370 x 3230 px -> fosa >4000m + cables + costa Esmeraldas/Tumaco
    raw_b = im48.crop(box_b)
    img_b, sub_b = fit_cover(raw_b, BW, PH - 68, focus=(0.45, 0.46))
    img_b = subtle_sharpen(img_b, radius=0.65, percent=36, threshold=3)
    canvas.paste(img_b, (BX, PY))
    d.rectangle([(BX, PY), (BX + BW, PY + PH - 68)], outline=CREAM, width=1)
    d.rectangle([(BX, PY + PH - 68), (BX + BW, PY + PH)], fill=(30, 33, 37))
    draw_text(d, (BX + 16, PY + PH - 56), "B  ·  CONTINENTAL COLLISION  ·  1948 / ©1949 RESTORED", "jost_med", 13, TEAL, tracking=2.0)
    draw_text(d, (BX + 16, PY + PH - 34), "Ecuador–Colombia Trench (> 4,000 m), submarine cables & coastal Andes", "jost_light", 15, CREAM)

    # Recuadro flotante dentro de Panel B (esquina sup-izq): Isla Malpelo (1948/©1949)
    mw, mh = 286, 200
    mx, my = BX + 18, PY + 18
    mal_box = (3462, 442, 3892, 742)
    mal_im, _ = fit_cover(im48.crop(mal_box), mw, mh, focus=(0.45, 0.48))
    mal_im = subtle_sharpen(mal_im, radius=0.6, percent=34, threshold=3)
    d.rectangle([(mx - 6, my - 6), (mx + mw + 6, my + mh + 32)], fill=(20, 22, 25), outline=CREAM, width=1)
    canvas.paste(mal_im, (mx, my))
    draw_text(d, (mx + 2, my + mh + 8), "INSET · MALPELO ISLAND (3°59′N, 81°36′W)", "jost_med", 11, TEAL, tracking=1.1)

    # ── PANEL C: Columna arquitectónica dividida (SYNOPTICAL INDEX + rampa original) ──
    top_ch = 356
    bot_ch = PH - top_ch - GUTTER

    # C1: Synoptical Index original (AGS 1948/©1949)
    syn_box = (2995, 6545, 3830, 7175)
    syn_raw = im48.crop(syn_box)
    # Encajar completo sin recortar el marco negro del índice
    syn_pad = Image.new("RGB", (CW, top_ch - 56), (249, 241, 222))
    sc_s = min((CW - 24) / syn_raw.width, (top_ch - 80) / syn_raw.height)
    syn_rs = syn_raw.resize((int(round(syn_raw.width * sc_s)), int(round(syn_raw.height * sc_s))), Image.Resampling.LANCZOS)
    syn_pad.paste(syn_rs, ((CW - syn_rs.width) // 2, (top_ch - 56 - syn_rs.height) // 2))
    canvas.paste(syn_pad, (CX, PY))
    d.rectangle([(CX, PY), (CX + CW, PY + top_ch - 56)], outline=CREAM, width=1)
    d.rectangle([(CX, PY + top_ch - 56), (CX + CW, PY + top_ch)], fill=(30, 33, 37))
    draw_text(d, (CX + 14, PY + top_ch - 44), "C1  ·  ORIGINAL SYNOPTICAL INDEX", "jost_med", 12, CREAM, tracking=1.6)
    draw_text(d, (CX + 14, PY + top_ch - 23), "One sheet joins ocean & continent", "jost_light", 13, SILVER)

    # C2: Escala hipsométrica y batimétrica original (AGS 1948/©1949)
    cy2 = PY + top_ch + GUTTER
    ramp_box = (7765, 5935, 8305, 7120)
    ramp_raw = im48.crop(ramp_box)
    ramp_pad = Image.new("RGB", (CW, bot_ch - 68), (250, 242, 223))
    sc_r = min((CW - 126) / ramp_raw.width, (bot_ch - 86) / ramp_raw.height)
    rr_im = ramp_raw.resize((int(round(ramp_raw.width * sc_r)), int(round(ramp_raw.height * sc_r))), Image.Resampling.LANCZOS)
    rx_pos = 18
    ry_pos = (bot_ch - 68 - rr_im.height) // 2
    ramp_pad.paste(rr_im, (rx_pos, ry_pos))
    drp = ImageDraw.Draw(ramp_pad)
    # Anotaciones en inglés limpias al lado de la escala
    ann_x = rx_pos + rr_im.width + 12
    draw_text(drp, (ann_x, ry_pos + 18), "+4,500 m", "jost_med", 13, (170, 74, 34))
    draw_text(drp, (ann_x, ry_pos + 36), "HIGH ANDES", "jost_light", 11, (70, 65, 58))
    mid_y = ry_pos + int(rr_im.height * 0.542)
    draw_text(drp, (ann_x, mid_y - 6), "0 m", "jost_med", 13, (28, 28, 26))
    draw_text(drp, (ann_x, mid_y + 12), "SEA LEVEL", "jost_light", 11, (70, 65, 58))
    draw_text(drp, (ann_x, ry_pos + rr_im.height - 34), "−5,000 m", "jost_med", 13, (46, 102, 128))
    draw_text(drp, (ann_x, ry_pos + rr_im.height - 16), "TRENCH", "jost_light", 11, (70, 65, 58))

    canvas.paste(ramp_pad, (CX, cy2))
    d.rectangle([(CX, cy2), (CX + CW, cy2 + bot_ch - 68)], outline=CREAM, width=1)
    d.rectangle([(CX, cy2 + bot_ch - 68), (CX + CW, cy2 + bot_ch)], fill=(30, 33, 37))
    draw_text(d, (CX + 14, cy2 + bot_ch - 56), "C2  ·  ELEVATION & DEPTH SCALE", "jost_med", 12, CREAM, tracking=1.6)
    draw_text(d, (CX + 14, cy2 + bot_ch - 34), "Original 1948 hypsometric tints", "jost_light", 13, SILVER)

    # Pie institucional 100 % inglés
    fy = 1296
    d.line([(PAD, fy), (H_W - PAD, fy)], fill=(70, 74, 78), width=1)
    draw_text(
        d,
        (PAD, fy + 18),
        "SOURCE: AMERICAN GEOGRAPHICAL SOCIETY, SHEET N.A-17 (1927 & 1948 / ©1949)  ·  AGSL/UWM LIBRARIES",
        "jost_med",
        13,
        CREAM,
        tracking=1.1,
    )
    draw_text(
        d,
        (PAD, fy + 44),
        "1927 EDITION: PUBLIC DOMAIN (US)  ·  1948 / ©1949: UNRENEWED REGISTRATION PENDING OFFICIAL CONFIRMATION  ·  ART GALÁPAGOS",
        "jost_light",
        12,
        MUTED,
        tracking=0.9,
    )
    paste_emblem(canvas, (H_W - PAD - 34, fy + 38), 68, dark=False, opacity=0.90)

    out_path = AVANCES / "05-abyss-to-summit-collage.png"
    canvas.save(out_path, optimize=True)
    return {
        "file": out_path.name,
        "size_px": (H_W, H_H),
        "orient": "H",
        "primary_source": "AGS 1948/©1949 N.A-17 (trench) + AGS 1927 N.A-17 uncolored (Fernandina)",
        "primary_crop_px": (sub_b[2] - sub_b[0], sub_b[3] - sub_b[1]),
        "panel_a_crop_px": (sub_a[2] - sub_a[0], sub_a[3] - sub_a[1]),
        "slot_frac": (BW / H_W, (PH - 68) / H_H),
        **max_a_size_info(sub_b[2] - sub_b[0], sub_b[3] - sub_b[1], BW / H_W, (PH - 68) / H_H, "H"),
    }


# ── HOJA DE CONTACTO (2000 px ancho) ─────────────────────────────────────────
def build_contact_sheet() -> Path:
    W = 2000
    BG = (228, 224, 216)
    INK = (28, 27, 25)
    MUTED = (95, 90, 82)

    p1 = Image.open(AVANCES / "01-bolivar-channel-swiss.png")
    p2 = Image.open(AVANCES / "02-northern-outliers-minimal.png")
    p3 = Image.open(AVANCES / "03-platform-heart-midcentury.png")
    p4 = Image.open(AVANCES / "04-eastern-shores-archival.png")
    p5 = Image.open(AVANCES / "05-abyss-to-summit-collage.png")

    PAD = 44
    GAP = 28

    # Fila 1: 3 pósters verticales (01, 02, 04)
    vw = (W - 2 * PAD - 2 * GAP) // 3
    vh = int(round(vw * V_H / V_W))
    # Fila 2: 2 pósters horizontales (03, 05)
    hw = (W - 2 * PAD - GAP) // 2
    hh = int(round(hw * H_H / H_W))

    H = 112 + vh + 64 + hh + 90
    canvas = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(canvas)

    draw_text(d, (PAD, 30), "ART GALÁPAGOS  ·  MODERN EDITORIAL POSTER SERIES  (5 DISTINCT STYLES)", "jost_med", 22, INK, tracking=2.2)
    draw_text(d, (W - PAD, 34), "A-SERIES 1:√2  ·  100% ENGLISH ARTWORK", "jost_light", 15, MUTED, tracking=1.6, anchor="ra")
    d.line([(PAD, 74), (W - PAD, 74)], fill=INK, width=2)

    def place(im, x, y, tw, th, label):
        r = im.resize((tw, th), Image.Resampling.LANCZOS)
        # Sombra sutil de galería
        d.rectangle([(x + 5, y + 6), (x + tw + 5, y + th + 6)], fill=(198, 193, 184))
        canvas.paste(r, (x, y))
        d.rectangle([(x, y), (x + tw, y + th)], outline=(120, 115, 108), width=1)
        draw_text(d, (x, y + th + 10), label, "jost_med", 13, INK, tracking=1.2)

    y1 = 98
    place(p1, PAD, y1, vw, vh, "01  ·  BOLÍVAR CHANNEL  —  SWISS TYPOGRAPHIC (V)")
    place(p2, PAD + vw + GAP, y1, vw, vh, "02  ·  DARWIN & WOLF  —  MINIMALIST GALLERY (V)")
    place(p4, PAD + 2 * (vw + GAP), y1, vw, vh, "04  ·  SAN CRISTÓBAL & ESPAÑOLA  —  ARCHIVAL PLATE (V)")

    y2 = y1 + vh + 60
    place(p3, PAD, y2, hw, hh, "03  ·  THE SHALLOW HEART  —  MID-CENTURY MODERN (H)")
    place(p5, PAD + hw + GAP, y2, hw, hh, "05  ·  TWO WORLDS ON ONE SHEET  —  CONTRAST TRIPTYCH (H)")

    out = AVANCES / "00-hoja-contacto-serie.png"
    canvas.save(out, optimize=True)
    return out


# ── 3 RECORTES NATIVOS 100 % (1500 × 1000 px) PARA AUDITORÍA ─────────────────
def build_audit_crops() -> list[Path]:
    outs = []

    def make_split_audit(out_name, left_im, left_box, left_lbl, right_im, right_box, right_lbl, title):
        CW, CH = 1500, 1000
        sheet = Image.new("RGB", (CW, CH), (238, 234, 226))
        d = ImageDraw.Draw(sheet)
        draw_text(d, (24, 16), title, "jost_med", 18, (28, 26, 24), tracking=1.6)
        d.line([(24, 48), (CW - 24, 48)], fill=(60, 56, 52), width=1)
        # Dos paneles 1:1 de 714 x 900 px exactos (cero reescalado!)
        c1 = left_im.crop(left_box)
        c2 = right_im.crop(right_box)
        assert c1.size == (714, 900), c1.size
        assert c2.size == (714, 900), c2.size
        sheet.paste(c1, (24, 78))
        sheet.paste(c2, (762, 78))
        d.rectangle([(24, 78), (738, 978)], outline=(60, 56, 52), width=1)
        d.rectangle([(762, 78), (1476, 978)], outline=(60, 56, 52), width=1)
        draw_text(d, (24, 54), left_lbl, "jost_book", 14, (75, 70, 62), tracking=0.8)
        draw_text(d, (762, 54), right_lbl, "jost_book", 14, (75, 70, 62), tracking=0.8)
        p = AVANCES / out_name
        sheet.save(p, optimize=True)
        outs.append(p)

    p1 = Image.open(AVANCES / "01-bolivar-channel-swiss.png")
    p2 = Image.open(AVANCES / "02-northern-outliers-minimal.png")
    p3 = Image.open(AVANCES / "03-platform-heart-midcentury.png")
    p4 = Image.open(AVANCES / "04-eastern-shores-archival.png")
    p5 = Image.open(AVANCES / "05-abyss-to-summit-collage.png")

    make_split_audit(
        "recorte-100-01-bolivar-y-darwin.png",
        p1, (100, 440, 814, 1340), "POSTER 01 (100%): WOLF VOLCANO / BOLÍVAR CHANNEL / EQUATOR",
        p2, (360, 520, 1074, 1420), "POSTER 02 (100%): DARWIN & WOLF + VERTICAL DEPTH SCALE",
        "100% NATIVE PIXEL AUDIT 1/3  —  SWISS EDITION & MINIMALIST GALLERY",
    )
    make_split_audit(
        "recorte-100-02-plataforma-y-pie.png",
        p3, (680, 180, 1394, 1080), "POSTER 03 (100%): SANTIAGO, RÁBIDA, DAPHNE & SANTA CRUZ",
        p3, (1240, 514, 1954, 1414), "POSTER 03 (100%): SWATCHES, ENGLISH FOOTER & EMBLEM",
        "100% NATIVE PIXEL AUDIT 2/3  —  MID-CENTURY LITHOGRAPH & FOOTER",
    )
    make_split_audit(
        "recorte-100-03-archival-y-triptico.png",
        p4, (580, 1080, 1294, 1980), "POSTER 04 (100%): ESPAÑOLA, MONOGRAPH TABLE & ENGLISH FOOTER",
        p5, (1180, 220, 1894, 1120), "POSTER 05 (100%): TRENCH, SYNOPTICAL INDEX & ELEVATION SCALE",
        "100% NATIVE PIXEL AUDIT 3/3  —  ARCHIVAL PLATE & CONTRAST TRIPTYCH",
    )
    return outs


def main() -> None:
    AVANCES.mkdir(parents=True, exist_ok=True)
    TRAB.mkdir(parents=True, exist_ok=True)

    print("Loading restored AGS 1948/©1949 native sheet...")
    im48 = Image.open(MAPA_1948_CLEAN).convert("RGB")
    print("Loading AGS 1927 uncolored (33889)...")
    im27u = Image.open(MAPA_1927_UNCOL).convert("RGB")
    print("Loading AGS 1927 color (4991)...")
    im27c = Image.open(MAPA_1927_COLOR).convert("RGB")

    metrics = {}
    print("Rendering 01-bolivar-channel-swiss.png...")
    metrics["01"] = build_poster_01(im48, im27u)
    print("Rendering 02-northern-outliers-minimal.png...")
    metrics["02"] = build_poster_02(im48)
    print("Rendering 03-platform-heart-midcentury.png...")
    metrics["03"] = build_poster_03(im27c)
    print("Rendering 04-eastern-shores-archival.png...")
    metrics["04"] = build_poster_04(im27u, im48)
    print("Rendering 05-abyss-to-summit-collage.png...")
    metrics["05"] = build_poster_05(im27u, im48)

    # Liberar mapas maestros antes de armar hoja de contacto y auditorías
    del im48, im27u, im27c

    print("Rendering 00-hoja-contacto-serie.png...")
    cs = build_contact_sheet()
    print("Rendering 3 native 100% audit crops (1500x1000 px)...")
    audits = build_audit_crops()

    (TRAB / "metricas_posters.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False))
    print("\n=== DONE ===")
    print("Contact sheet:", cs.name)
    print("Audits:", [a.name for a in audits])
    print(json.dumps(metrics, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
