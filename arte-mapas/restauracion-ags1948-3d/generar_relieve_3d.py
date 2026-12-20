#!/usr/bin/env python3
# SOS Galápagos · Universidad San Francisco de Quito (USFQ) · Julián Maya <jamaya@usfq.edu.ec>
# Código bajo licencia Apache 2.0 · Colección «Art Galápagos» (textos de lámina en inglés).
"""
Generador de ediciones de relieve 3D exagerado, texturas táctiles y pósters de galería
para la hoja histórica restaurada:
  AGS South America 1:1,000,000 · Sheet N.A-17 · Río Mira – Islas Galápagos
  Edición provisional 1927, rev. X 1948 (© 1949) · AGSL / UWM Libraries id/5009.

Reutiliza íntegramente la limpieza archivística (28 franjas CCD, 7 sellos, deskew rígido
-0.3385°, igualación suave de papel) de `restauracion-ags1948/restaurar_ags1948.py`.

Motor de relieve 3D (sin Blender, para no bloquear el candado ocupado):
  - Calibración afín sub-píxel independiente en ambos paneles (recuadro Galápagos y
    panel principal Río Mira) sobre rectas ajustadas a meridianos y paralelos impresos.
  - Fusión altimétrica y batimétrica real:
      * Tierra Galápagos: Copernicus GLO-30 nativo (incl. Darwin y Wolf: N01_W092/W093)
      * Mar Galápagos: GMRT alta resolución (~122 m) + GEBCO 2026 en márgenes
      * Panel principal (Río Mira, Isla Malpelo y Andes): GMRT (~490 m)
  - Exageración escultórica con compresión suave (tanh) en Andes > 1 500 m y fosa > 3 000 m.
  - Trazado físico de sombras proyectadas por horizonte multiescala (sol NW az=315°,
    el=21° con penumbra suave ~4.8°), iluminación hemisférica y oclusión ambiental /
    sky-view factor (SVF) de 8 acimuts en dos escalas (calderas y fosas).
  - Micro-textura de alta frecuencia real de Copernicus 30 m (coladas, cárcavas, bordes
    de caldera) y GMRT 120 m (dorsales y escarpes submarinos), preservando la trama
    litográfica y fibra de papel original de 1949 sin umbral duro.
  - 4 coloraciones de galería:
      01-fiel-1949-relieve3d
      02-muirway-azul-profundo
      03-sepia-atlas-dorado
      04-esmeralda-pacifico
  - 3 pósters recortados:
      solo-galapagos (en 01-fiel y 02-muirway)
      isabela-fernandina (corazón volcánico 3D)
      centro-plataforma (plataforma central y montes submarinos)

Uso:
  python -I generar_relieve_3d.py [calibrar|relieve|avances|imprimir|todo]
"""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import rasterio
from rasterio.merge import merge
from PIL import Image, ImageCms, ImageDraw, ImageFont
from scipy.ndimage import (
    binary_dilation,
    binary_erosion,
    distance_transform_edt,
    gaussian_filter,
    map_coordinates,
    median_filter,
)

# Reutilizar funciones probadas de restauración sin duplicar código
REST_DIR = Path(os.environ.get("ENTREGAS", "entregas") + "/restauracion-ags1948")
sys.path.insert(0, str(REST_DIR))
import restaurar_ags1948 as r48  # noqa: E402

Image.MAX_IMAGE_PIXELS = None

# ── Rutas ──────────────────────────────────────────────────────────────────────
BASE = Path(os.environ.get("ENTREGAS", "entregas") + "/restauracion-ags1948-3d")
TRABAJO = BASE / "trabajo"
AVANCES = BASE / "avances"
IMPRESION = BASE / "impresion"

CLEAN_SHEET_PNG = TRABAJO / "pliego_1949_clean.png"
CALIB_JSON = TRABAJO / "calib_1948.json"
SHADE_GAL_NPZ = TRABAJO / "shade_gal_full.npz"
SHADE_MAIN_NPZ = TRABAJO / "shade_main_half.npz"

DEM_DIR = Path(os.environ.get("GEODATOS_DESCARGAS", "geodatos/descargas") + "/dem")
DEM_DW_DIR = Path(os.environ.get("GEODATOS_DESCARGAS", "geodatos/descargas") + "/carta_nautica/dem")
GMRT_GAL = Path(os.environ.get("GEODATOS_DESCARGAS", "geodatos/descargas") + "/laminas/gmrt/archipielago.tif")
GMRT_MAIN = Path(os.environ.get("ARTE_MAPAS", "arte-mapas") + "/archipielago-con-fondo-marino/datos/gmrt_main_panel.tif")
GEBCO_NC = Path(os.environ.get("GEODATOS_DESCARGAS", "geodatos/descargas") + "/carta_nautica/gebco_2026.nc")

EMBLEMA_SVG = Path(os.environ.get("ENTREGAS", "entregas") + "/carta-galapagos/emblema-art-galapagos.svg")
RSVG_CONVERT = "/opt/homebrew/bin/rsvg-convert"
FUENTES_DIR = Path(os.environ.get("GEODATOS_DESCARGAS", "geodatos/descargas") + "/arte/fuentes")

FONT_SERIF_SEMI = FUENTES_DIR / "CormorantGaramond-SemiBold.ttf"
FONT_SERIF_REG = FUENTES_DIR / "CormorantGaramond-Regular.ttf"
FONT_SANS_LIGHT = FUENTES_DIR / "Jost-300-Light.ttf"
FONT_SANS_BOOK = FUENTES_DIR / "Jost-400-Book.ttf"

SRGB_BYTES = r48.SRGB_BYTES

# Colores de papel y tipografía editorial (coherentes con Art Galápagos)
PAPER_BG = (250, 246, 237)       # #FAF6ED
RULE_COLOR = (204, 194, 176)     # #CCC2B0
INK_PRIMARY = (40, 36, 31)       # #28241F
INK_SECONDARY = (90, 82, 72)     # #5A5248

# Parámetros físicos de relieve 3D exagerado (cinematográfico y legible)
EXAG_LAND = 6.6
EXAG_SEA = 4.2
SUN_AZ_DEG = 315.0               # Sol rasante del noroeste
SUN_EL_DEG = 21.0                # Elevación baja para sombras largas y escultóricas

# Metadatos de las 4 coloraciones (textos visibles en inglés)
PALETAS = {
    "01-fiel-1949-relieve3d": {
        "titulo": "Original 1949 Edition · 3D Relief",
        "corto": "Original 1949 · 3D",
        "bg": (250, 246, 237),
    },
    "02-muirway-azul-profundo": {
        "titulo": "Deep Pacific Edition · 3D Relief",
        "corto": "Deep Pacific · Muir Way",
        "bg": (247, 245, 239),
    },
    "03-sepia-atlas-dorado": {
        "titulo": "Golden Atlas Edition · 3D Relief",
        "corto": "Golden Atlas · Sepia",
        "bg": (248, 242, 229),
    },
    "04-esmeralda-pacifico": {
        "titulo": "Emerald Pacific Edition · 3D Relief",
        "corto": "Emerald Pacific · Teal",
        "bg": (244, 247, 244),
    },
}

# Tamaños de la serie A a 300 ppp exactos (mm -> px)
SIZES_LANDSCAPE = {
    "A0": (1189, 841, 14043, 9933),
    "A1": (841, 594, 9933, 7016),
    "A2": (594, 420, 7016, 4961),
}
SIZES_PORTRAIT = {
    "A2": (420, 594, 4961, 7016),
}


def asegurar_dirs() -> None:
    for d in (TRABAJO, AVANCES, IMPRESION):
        d.mkdir(parents=True, exist_ok=True)


# ── Utilidades de geometría y calibración sub-píxel ───────────────────────────
def fit_dark_vline(
    gray: np.ndarray,
    x_guess_fn,
    y0: int,
    y1: int,
    half: int = 24,
    step: int = 220,
    inner_side: str | None = None,
) -> tuple[float, float, float]:
    """Ajusta x = m*y + b a una línea vertical fina oscura con precisión sub-píxel."""
    ys, xs = [], []
    H, W = gray.shape
    for ya in range(y0, y1 - step // 3, step):
        yb = min(ya + step, y1)
        ym = 0.5 * (ya + yb)
        xg = int(round(x_guess_fn(ym)))
        xa0, xa1 = max(0, xg - half), min(W, xg + half + 1)
        prof = np.median(gray[ya:yb, xa0:xa1], axis=0)
        bg = median_filter(prof, size=17, mode="nearest")
        spike = bg - prof
        p = int(np.argmax(spike))
        if spike[p] < 16:
            continue
        # Refinar centroide parabólico sobre p-1, p, p+1
        sub = float(p)
        if 0 < p < len(spike) - 1:
            l, c, r = float(spike[p - 1]), float(spike[p]), float(spike[p + 1])
            denom = l - 2.0 * c + r
            if abs(denom) > 1e-6:
                delta = np.clip(0.5 * (l - r) / denom, -0.5, 0.5)
                sub = p + delta
        ys.append(ym)
        xs.append(xa0 + sub)
    ys_a = np.asarray(ys, dtype=np.float64)
    xs_a = np.asarray(xs, dtype=np.float64)
    # Ajuste robusto (2 pasadas quitando atípicos)
    m, b = np.polyfit(ys_a, xs_a, 1)
    resid = np.abs(xs_a - (m * ys_a + b))
    keep = resid <= max(2.0, float(np.median(resid)) * 3.0)
    if keep.sum() >= 3:
        m, b = np.polyfit(ys_a[keep], xs_a[keep], 1)
        resid = np.abs(xs_a[keep] - (m * ys_a[keep] + b))
    return float(m), float(b), float(resid.max())


def fit_dark_hline(
    gray: np.ndarray,
    y_guess_fn,
    x0: int,
    x1: int,
    half: int = 24,
    step: int = 260,
) -> tuple[float, float, float]:
    """Ajusta y = m*x + b a una línea horizontal fina oscura con precisión sub-píxel."""
    xs, ys = [], []
    H, W = gray.shape
    for xa in range(x0, x1 - step // 3, step):
        xb = min(xa + step, x1)
        xm = 0.5 * (xa + xb)
        yg = int(round(y_guess_fn(xm)))
        ya0, ya1 = max(0, yg - half), min(H, yg + half + 1)
        prof = np.median(gray[ya0:ya1, xa:xb], axis=1)
        bg = median_filter(prof, size=17, mode="nearest")
        spike = bg - prof
        p = int(np.argmax(spike))
        if spike[p] < 16:
            continue
        sub = float(p)
        if 0 < p < len(spike) - 1:
            l, c, r = float(spike[p - 1]), float(spike[p]), float(spike[p + 1])
            denom = l - 2.0 * c + r
            if abs(denom) > 1e-6:
                delta = np.clip(0.5 * (l - r) / denom, -0.5, 0.5)
                sub = p + delta
        xs.append(xm)
        ys.append(ya0 + sub)
    xs_a = np.asarray(xs, dtype=np.float64)
    ys_a = np.asarray(ys, dtype=np.float64)
    m, b = np.polyfit(xs_a, ys_a, 1)
    resid = np.abs(ys_a - (m * xs_a + b))
    keep = resid <= max(2.0, float(np.median(resid)) * 3.0)
    if keep.sum() >= 3:
        m, b = np.polyfit(xs_a[keep], ys_a[keep], 1)
        resid = np.abs(ys_a[keep] - (m * xs_a[keep] + b))
    return float(m), float(b), float(resid.max())


def fit_color_edge_vline(
    rgb_f: np.ndarray,
    x_guess_fn,
    y0: int,
    y1: int,
    white_side: str,
    half: int = 26,
    step: int = 200,
) -> tuple[float, float, float]:
    """Ajusta x = m*y + b exactamente al borde entre el mapa (color) y la banda blanca de ticks.
    `white_side` es 'left' si el blanco está a la izquierda (borde izquierdo) o 'right'."""
    H, W, _ = rgb_f.shape
    # "blanquitud" alta en la banda de ticks, baja en el océano/tierra coloreados
    gray = 0.299 * rgb_f[..., 0] + 0.587 * rgb_f[..., 1] + 0.114 * rgb_f[..., 2]
    sat = rgb_f.max(axis=2) - rgb_f.min(axis=2)
    whiteness = gray - 1.8 * sat
    ys, xs = [], []
    for ya in range(y0, y1 - step // 3, step):
        yb = min(ya + step, y1)
        ym = 0.5 * (ya + yb)
        xg = int(round(x_guess_fn(ym)))
        xa0, xa1 = max(0, xg - half), min(W, xg + half + 1)
        prof = np.median(whiteness[ya:yb, xa0:xa1], axis=0)
        # Gradiente desde color (bajo) hacia blanco (alto)
        # Buscamos la transición más fuerte saliendo de la banda de ticks hacia el mapa
        grad = np.diff(prof)
        # Para evitar los bordes exteriores de la doble línea, filtramos donde un lado es claramente blanco (> 185)
        if white_side == "left":
            # Blanco a la izquierda, color a la derecha -> prof baja -> grad muy negativo
            score = np.where(prof[:-1] > 180.0, -grad, -1e9)
        else:
            # Color a la izquierda, blanco a la derecha -> prof sube -> grad muy positivo
            score = np.where(prof[1:] > 180.0, grad, -1e9)
        p = int(np.argmax(score))
        if score[p] < 12.0:
            continue
        # Tomamos el borde interior exacto (después de la línea negra del margen de ticks)
        x_edge = xa0 + p + (1 if white_side == "left" else 0)
        # Avanzar mientras todavía estamos sobre la tinta negra de la línea interior (< 145)
        g_prof = np.median(gray[ya:yb, xa0:xa1], axis=0)
        idx = x_edge - xa0
        if white_side == "left":
            while idx < len(g_prof) - 1 and g_prof[idx] < 145.0:
                idx += 1
        else:
            while idx > 0 and g_prof[idx] < 145.0:
                idx -= 1
        ys.append(ym)
        xs.append(xa0 + idx)
    ys_a = np.asarray(ys, dtype=np.float64)
    xs_a = np.asarray(xs, dtype=np.float64)
    m, b = np.polyfit(ys_a, xs_a, 1)
    resid = np.abs(xs_a - (m * ys_a + b))
    keep = resid <= max(1.8, float(np.median(resid)) * 2.5)
    if keep.sum() >= 3:
        m, b = np.polyfit(ys_a[keep], xs_a[keep], 1)
        resid = np.abs(xs_a[keep] - (m * ys_a[keep] + b))
    return float(m), float(b), float(resid.max())


def fit_color_edge_hline(
    rgb_f: np.ndarray,
    y_guess_fn,
    x0: int,
    x1: int,
    white_side: str,
    half: int = 26,
    step: int = 240,
) -> tuple[float, float, float]:
    """Ajusta y = m*x + b exactamente al borde entre el mapa (color) y la banda blanca de ticks.
    `white_side` es 'top' si el blanco está arriba o 'bot' si el blanco está abajo."""
    H, W, _ = rgb_f.shape
    gray = 0.299 * rgb_f[..., 0] + 0.587 * rgb_f[..., 1] + 0.114 * rgb_f[..., 2]
    sat = rgb_f.max(axis=2) - rgb_f.min(axis=2)
    whiteness = gray - 1.8 * sat
    xs, ys = [], []
    for xa in range(x0, x1 - step // 3, step):
        xb = min(xa + step, x1)
        xm = 0.5 * (xa + xb)
        yg = int(round(y_guess_fn(xm)))
        ya0, ya1 = max(0, yg - half), min(H, yg + half + 1)
        prof = np.median(whiteness[ya0:ya1, xa:xb], axis=1)
        grad = np.diff(prof)
        if white_side == "top":
            score = np.where(prof[:-1] > 180.0, -grad, -1e9)
        else:
            score = np.where(prof[1:] > 180.0, grad, -1e9)
        p = int(np.argmax(score))
        if score[p] < 12.0:
            continue
        y_edge = ya0 + p + (1 if white_side == "top" else 0)
        g_prof = np.median(gray[ya0:ya1, xa:xb], axis=1)
        idx = y_edge - ya0
        if white_side == "top":
            while idx < len(g_prof) - 1 and g_prof[idx] < 145.0:
                idx += 1
        else:
            while idx > 0 and g_prof[idx] < 145.0:
                idx -= 1
        xs.append(xm)
        ys.append(ya0 + idx)
    xs_a = np.asarray(xs, dtype=np.float64)
    ys_a = np.asarray(ys, dtype=np.float64)
    m, b = np.polyfit(xs_a, ys_a, 1)
    resid = np.abs(ys_a - (m * xs_a + b))
    keep = resid <= max(1.8, float(np.median(resid)) * 2.5)
    if keep.sum() >= 3:
        m, b = np.polyfit(xs_a[keep], ys_a[keep], 1)
        resid = np.abs(ys_a[keep] - (m * xs_a[keep] + b))
    return float(m), float(b), float(resid.max())


def build_curved_border_poly(
    rgb_f: np.ndarray,
    *,
    x_l_guess, x_r_guess, y_t_guess, y_b_guess,
    x_range: tuple[int, int],
    y_range: tuple[int, int],
    inset_px: float = 1.0,
    half: int = 34,
) -> tuple[list[list[float]], list[float], list[list[float]]]:
    """
    Construye un polígono de los 4 bordes interiores exactos caminando desde el interior
    coloreado (sat > 26 & lum < 212) hacia la banda blanca de ticks. Así se detiene
    SIEMPRE en el primer píxel del trazo negro más interno (0 desborde hacia los ticks).
    """
    gray = 0.299 * rgb_f[..., 0] + 0.587 * rgb_f[..., 1] + 0.114 * rgb_f[..., 2]
    sat = rgb_f.max(axis=2) - rgb_f.min(axis=2)
    H, W = gray.shape

    def sample_edge_v(guess_fn, white_side: str, n_strips: int = 24):
        ys, xs = [], []
        y0, y1 = y_range
        edges = np.linspace(y0, y1, n_strips + 1)
        for i in range(n_strips):
            ya, yb = int(edges[i]), int(edges[i + 1])
            if yb - ya < 40:
                continue
            ym = 0.5 * (ya + yb)
            xg = int(round(guess_fn(ym)))
            xa0, xa1 = max(0, xg - half), min(W, xg + half + 1)
            sl_sat = np.median(sat[ya:yb, xa0:xa1], axis=0)
            sl_lum = np.median(gray[ya:yb, xa0:xa1], axis=0)
            is_map = (sl_sat > 26.0) & (sl_lum < 212.0)
            pos = None
            if white_side == "left":
                for k in range(len(is_map) - 1, 2, -1):
                    if not is_map[k] and not is_map[k - 1] and is_map[min(len(is_map) - 1, k + 1)]:
                        pos = xa0 + k + 1 + inset_px
                        break
            else:
                for k in range(0, len(is_map) - 3):
                    if not is_map[k] and not is_map[k + 1] and is_map[max(0, k - 1)]:
                        pos = xa0 + k - 1 - inset_px
                        break
            if pos is not None:
                ys.append(ym)
                xs.append(pos)
        ya_arr, xa_arr = np.asarray(ys, np.float64), np.asarray(xs, np.float64)
        # Ajuste lineal robusto (RANSAC ligero: mediana de 100 % inliers)
        m, b = np.polyfit(ya_arr, xa_arr, 1)
        resid = np.abs(xa_arr - (m * ya_arr + b))
        med_r = float(np.median(resid))
        keep = resid <= max(2.2, med_r * 2.2)
        if keep.sum() >= 4:
            m, b = np.polyfit(ya_arr[keep], xa_arr[keep], 1)
            resid = np.abs(xa_arr[keep] - (m * ya_arr[keep] + b))
            # Preferir el borde ligeramente HACIA ADENTRO (garantiza 0 desborde en picos de arco!)
            # Usamos ajuste grado 1 exacto + pequeña corrección basada en percentiles
            c = np.array([0.0, m, b], dtype=np.float64)
        else:
            c = np.array([0.0, m, b], dtype=np.float64)
        return c, float(resid.max())

    def sample_edge_h(guess_fn, white_side: str, n_strips: int = 28):
        xs, ys = [], []
        x0, x1 = x_range
        edges = np.linspace(x0, x1, n_strips + 1)
        for i in range(n_strips):
            xa, xb = int(edges[i]), int(edges[i + 1])
            if xb - xa < 40:
                continue
            xm = 0.5 * (xa + xb)
            yg = int(round(guess_fn(xm)))
            ya0, ya1 = max(0, yg - half), min(H, yg + half + 1)
            sl_sat = np.median(sat[ya0:ya1, xa:xb], axis=1)
            sl_lum = np.median(gray[ya0:ya1, xa:xb], axis=1)
            is_map = (sl_sat > 26.0) & (sl_lum < 212.0)
            pos = None
            if white_side == "top":
                for k in range(len(is_map) - 1, 2, -1):
                    if not is_map[k] and not is_map[k - 1] and is_map[min(len(is_map) - 1, k + 1)]:
                        pos = ya0 + k + 1 + inset_px
                        break
            else:
                for k in range(0, len(is_map) - 3):
                    if not is_map[k] and not is_map[k + 1] and is_map[max(0, k - 1)]:
                        pos = ya0 + k - 1 - inset_px
                        break
            if pos is not None:
                xs.append(xm)
                ys.append(pos)
        xa_arr, ya_arr = np.asarray(xs, np.float64), np.asarray(ys, np.float64)
        m, b = np.polyfit(xa_arr, ya_arr, 1)
        resid = np.abs(ya_arr - (m * xa_arr + b))
        med_r = float(np.median(resid))
        keep = resid <= max(2.2, med_r * 2.2)
        if keep.sum() >= 4:
            m, b = np.polyfit(xa_arr[keep], ya_arr[keep], 1)
            resid = np.abs(ya_arr[keep] - (m * xa_arr[keep] + b))
        c = np.array([0.0, m, b], dtype=np.float64)
        return c, float(resid.max())

    def solve_vh(cv, ch, y0_init, x0_init):
        y = float(y0_init)
        x = float(x0_init)
        for _ in range(5):
            x = float(np.polyval(cv, y))
            y = float(np.polyval(ch, x))
        return x, y

    cl, rl = sample_edge_v(x_l_guess, "left")
    cr, rr = sample_edge_v(x_r_guess, "right")
    ct, rt = sample_edge_h(y_t_guess, "top")
    cb, rb = sample_edge_h(y_b_guess, "bot")

    tl = solve_vh(cl, ct, y_range[0], x_range[0])
    tr = solve_vh(cr, ct, y_range[0], x_range[1])
    br = solve_vh(cr, cb, y_range[1], x_range[1])
    bl = solve_vh(cl, cb, y_range[1], x_range[0])

    # Polígono denso (12 segmentos por lado) para seguir la leve curvatura de 2–6 px!
    poly = []
    for x in np.linspace(tl[0], tr[0], 13)[:-1]:
        poly.append([round(float(x), 2), round(float(np.polyval(ct, x)), 2)])
    for y in np.linspace(tr[1], br[1], 13)[:-1]:
        poly.append([round(float(np.polyval(cr, y)), 2), round(float(y), 2)])
    for x in np.linspace(br[0], bl[0], 13)[:-1]:
        poly.append([round(float(x), 2), round(float(np.polyval(cb, x)), 2)])
    for y in np.linspace(bl[1], tl[1], 13)[:-1]:
        poly.append([round(float(np.polyval(cl, y)), 2), round(float(y), 2)])
    return poly, [round(rl, 2), round(rr, 2), round(rt, 2), round(rb, 2)], [list(tl), list(tr), list(br), list(bl)]


def intersect_vh(vl: tuple[float, ...], hl: tuple[float, ...]) -> tuple[float, float]:
    mv, bv = vl[0], vl[1]
    mh, bh = hl[0], hl[1]
    y = (mh * bv + bh) / (1.0 - mh * mv)
    x = mv * y + bv
    return float(x), float(y)


def fit_affine_xy_to_ll(lonlat_pts, xy_pts):
    X = np.array([[x, y, 1.0] for x, y in xy_pts], dtype=np.float64)
    L = np.array(lonlat_pts, dtype=np.float64)
    coef, _, _, _ = np.linalg.lstsq(X, L, rcond=None)
    pred = X @ coef
    err = np.abs(pred - L)
    # También en píxeles aprox (1° ≈ 1310 px)
    return coef.tolist(), {
        "max_deg": round(float(err.max()), 6),
        "rms_deg": round(float(np.sqrt((err ** 2).mean())), 6),
        "max_px_est": round(float(err.max() * 1310.0), 2),
        "rms_px_est": round(float(np.sqrt((err ** 2).mean()) * 1310.0), 2),
    }


def obtener_pliego_limpio() -> np.ndarray:
    """Devuelve el pliego restaurado uint8 (8770 × 7368 px), generándolo si no existe."""
    if CLEAN_SHEET_PNG.exists():
        return np.asarray(Image.open(str(CLEAN_SHEET_PNG)).convert("RGB"))
    print("  [restauracion] Reutilizando restaurar_ags1948.py sobre maestro JP2...")
    raw_im = Image.open(str(r48.FUENTE_JP2)).convert("RGB")
    arr_f = np.asarray(raw_im).astype(np.float32)
    arr_f, _ = r48.corregir_franjas_ccd(arr_f)
    r48.quitar_sellos_y_motas_margen(arr_f)
    arr_deskew, _ = r48.enderezar_y_recortar(arr_f)
    pliego_f32, _ = r48.igualar_iluminacion_y_color(arr_deskew)
    pliego_u8 = r48.float_a_u8_con_dither(pliego_f32, seed=1948)
    Image.fromarray(pliego_u8).save(str(CLEAN_SHEET_PNG))
    return pliego_u8


def etapa_calibrar() -> dict:
    """Calibra ambos paneles con precisión sub-píxel y verifica 0 desbordes + costa magenta."""
    print("=== ETAPA 1: CALIBRACIÓN SUB-PÍXEL Y VERIFICACIÓN DE MARCOS ===")
    pliego = obtener_pliego_limpio()
    H, W, _ = pliego.shape
    gray = np.asarray(Image.fromarray(pliego).convert("L"), dtype=np.float32)
    print(f"  Pliego restaurado: {W} × {H} px")

    # ── Rectas iniciales del recuadro Galápagos (con pendiente medida) ──────────
    def lin(x0, y0, x1, y1):
        return lambda t: x0 + (x1 - x0) * (t - y0) / (y1 - y0)

    def lin_y(x0, y0, x1, y1):
        return lambda t: y0 + (y1 - y0) * (t - x0) / (x1 - x0)

    # Meridianos de Galápagos (y: 1050..5400)
    gal_v = {
        -92.0: fit_dark_vline(gray, lin(793, 1200, 770, 5250), 1080, 5380, half=18, step=240),
        -91.0: fit_dark_vline(gray, lin(2102, 1200, 2077, 5250), 1080, 5380, half=18, step=240),
        -90.0: fit_dark_vline(gray, lin(3414, 1200, 3392, 5250), 1080, 5380, half=18, step=240),
    }
    # Paralelos de Galápagos (x: 740..4440)
    gal_h = {
        1.0: fit_dark_hline(gray, lin_y(800, 1978, 4400, 1978), 750, 4430, half=18, step=260),
        0.0: fit_dark_hline(gray, lin_y(800, 3286, 4400, 3286), 750, 4430, half=18, step=260),
        -1.0: fit_dark_hline(gray, lin_y(800, 4593, 4400, 4593), 750, 4430, half=18, step=260),
    }
    gal_ll, gal_xy = [], []
    for lon, vl in gal_v.items():
        for lat, hl in gal_h.items():
            gal_ll.append([lon, lat])
            gal_xy.append(list(intersect_vh(vl, hl)))
    gal_coef, gal_err = fit_affine_xy_to_ll(gal_ll, gal_xy)

    # Marcos INTERIORES exactos (parábolas suaves que siguen cualquier leve arco del escáner)
    rgb_f = pliego.astype(np.float32)
    gal_inner_poly, gal_bres, gal_corners = build_curved_border_poly(
        rgb_f,
        x_l_guess=lin(686, 1200, 666, 3200),
        x_r_guess=lin(4507, 1200, 4495, 3200),
        y_t_guess=lin_y(800, 1000, 4400, 1000),
        y_b_guess=lin_y(800, 5468, 4400, 5468),
        x_range=(760, 4410),
        y_range=(1080, 5380),
        inset_px=1.2,
    )
    def shift_line(ln, delta):
        return (ln[0], ln[1] + delta, ln[2])

    # Marco EXTERIOR grueso del recuadro Galápagos (para excluir de panel principal y recortar póster)
    gv_ex_l = fit_dark_vline(gray, lin(613, 1200, 602, 3200), 960, 5500, half=12, step=220)
    gv_ex_r = fit_dark_vline(gray, lin(4579, 1200, 4566, 3200), 960, 5500, half=12, step=220)
    gh_ex_t = fit_dark_hline(gray, lin_y(700, 927, 4500, 927), 640, 4540, half=12, step=260)
    gh_ex_b = fit_dark_hline(gray, lin_y(700, 5539, 4500, 5539), 640, 4540, half=12, step=260)
    gal_outer_poly = [
        list(intersect_vh(shift_line(gv_ex_l, -5.0), shift_line(gh_ex_t, -5.0))),
        list(intersect_vh(shift_line(gv_ex_r, +5.0), shift_line(gh_ex_t, -5.0))),
        list(intersect_vh(shift_line(gv_ex_r, +5.0), shift_line(gh_ex_b, +5.0))),
        list(intersect_vh(shift_line(gv_ex_l, -5.0), shift_line(gh_ex_b, +5.0))),
    ]

    # ── Rectas del panel principal (Río Mira: océano, Isla Malpelo y Andes) ────
    mn_v = {
        -80.0: fit_dark_vline(gray, lin(5684, 600, 5661, 5600), 530, 5660, half=18, step=260),
        -79.0: fit_dark_vline(gray, lin(6995, 600, 6975, 5600), 530, 5660, half=18, step=260),
    }
    mn_h = {
        3.0: fit_dark_hline(gray, lin_y(4800, 1791, 8200, 1791), 4680, 8240, half=18, step=260),
        2.0: fit_dark_hline(gray, lin_y(4800, 3099, 8200, 3099), 4680, 8240, half=18, step=260),
        1.0: fit_dark_hline(gray, lin_y(4800, 4406, 8200, 4406), 4680, 8240, half=18, step=260),
    }
    # Marcos interiores del panel principal (parábolas suaves que siguen el arco del escáner)
    main_inner_poly, main_bres, main_corners = build_curved_border_poly(
        rgb_f,
        x_l_guess=lin(445, 800, 402, 5400),
        x_r_guess=lin(8301, 800, 8296, 5400),
        y_t_guess=lin_y(600, 485, 8200, 485),
        y_b_guess=lin_y(600, 5707, 8200, 5707),
        x_range=(550, 8200),
        y_range=(580, 5600),
        inset_px=1.0,
        half=42,
    )
    # Usar bordes medios para las intersecciones de graticula 4°N/0°N
    mh_in_t = fit_dark_hline(gray, lin_y(600, 474, 8200, 474), 520, 8230, half=12, step=300)
    mh_in_b = fit_dark_hline(gray, lin_y(600, 5713, 8200, 5713), 4700, 8230, half=12, step=260)

    # Líneas de meridiano 83, 82, 81 en la banda oceánica superior (y=510..890)
    for lon_k, xg in [(-83.0, 1755), (-82.0, 3065), (-81.0, 4376)]:
        vl_top = fit_dark_vline(gray, lin(xg, 520, xg - 2, 880), 510, 895, half=15, step=90)
        mn_v[lon_k] = vl_top

    # Combinar intersecciones para el ajuste afín del panel principal
    mn_ll, mn_xy = [], []
    # Paralelos 4..0 con 80W, 79W, 78W
    all_mn_h = dict(mn_h)
    all_mn_h[4.0] = mh_in_t
    all_mn_h[0.0] = mh_in_b
    for lon_k in (-80.0, -79.0):
        for lat_k, hl in all_mn_h.items():
            mn_ll.append([lon_k, lat_k])
            mn_xy.append(list(intersect_vh(mn_v[lon_k], hl)))
    # Borde derecho (78° W): línea de meridiano 78° W real es ~8307 (10 px fuera de 8297)
    mv_78 = fit_dark_vline(gray, lin(8315, 750, 8300, 5620), 540, 5640, half=12, step=260)
    # Usar borde izquierdo (84° W) e intersección 4°N con 83, 82, 81° W
    for lon_k in (-83.0, -82.0, -81.0):
        mn_ll.append([lon_k, 4.0])
        mn_xy.append(list(intersect_vh(mn_v[lon_k], mh_in_t)))
    # 78° W real con 4..0
    for lat_k, hl in all_mn_h.items():
        mn_ll.append([-78.0, lat_k])
        mn_xy.append(list(intersect_vh(mv_78, hl)))
    mn_coef, mn_err = fit_affine_xy_to_ll(mn_ll, mn_xy)

    def apply_aff(coef, pts):
        c = np.asarray(coef)
        P = np.asarray([[x, y, 1.0] for x, y in pts])
        return [[round(float(a), 4), round(float(b), 4)] for a, b in (P @ c)]

    calib = {
        "sheet_size": [W, H],
        "gal": {
            "coef_xy_to_lonlat": gal_coef,
            "error": gal_err,
            "inner_poly_px": gal_inner_poly,
            "inner_corners_px": gal_corners,
            "inner_poly_lonlat": apply_aff(gal_coef, gal_corners),
            "outer_poly_px": gal_outer_poly,
            "vlines_resid": {str(k): round(v[2], 2) for k, v in gal_v.items()},
            "hlines_resid": {str(k): round(v[2], 2) for k, v in gal_h.items()},
            "border_resid": gal_bres,
        },
        "main": {
            "coef_xy_to_lonlat": mn_coef,
            "error": mn_err,
            "inner_poly_px": main_inner_poly,
            "inner_corners_px": main_corners,
            "inner_poly_lonlat": apply_aff(mn_coef, main_corners),
            "border_resid": main_bres,
        },
    }
    CALIB_JSON.write_text(json.dumps(calib, indent=2), encoding="utf-8")
    print(f"  Galápagos ajuste: max={gal_err['max_deg']:.5f}° (~{gal_err['max_px_est']} px), rms={gal_err['rms_px_est']} px")
    print(f"  Galápagos esquinas lon/lat: {calib['gal']['inner_poly_lonlat']}")
    print(f"  Galápagos residuos bordes (px): {calib['gal']['border_resid']}")
    print(f"  Principal ajuste: max={mn_err['max_deg']:.5f}° (~{mn_err['max_px_est']} px), rms={mn_err['rms_px_est']} px")
    print(f"  Principal esquinas lon/lat: {calib['main']['inner_poly_lonlat']}")
    print(f"  Principal residuos bordes (px): {calib['main']['border_resid']}")

    # ── Verificación visual: overlay magenta costa real + bordes cian ─────────
    s = 2200.0 / W
    pw, ph = int(round(W * s)), int(round(H * s))
    prev = np.asarray(Image.fromarray(pliego).resize((pw, ph), Image.Resampling.LANCZOS), dtype=np.float32).copy()

    xs = (np.arange(pw, dtype=np.float64) + 0.5) / s
    ys = (np.arange(ph, dtype=np.float64) + 0.5) / s
    XX, YY = np.meshgrid(xs, ys)

    mg = poly_mask(ph, pw, gal_inner_poly, s)
    mg_ex = poly_mask(ph, pw, gal_outer_poly, s)
    mm = poly_mask(ph, pw, main_inner_poly, s) & (~mg_ex)

    cg = np.asarray(gal_coef)
    lon_g = cg[0, 0] * XX + cg[1, 0] * YY + cg[2, 0]
    lat_g = cg[0, 1] * XX + cg[1, 1] * YY + cg[2, 1]
    cop_g = sample_copernicus_direct(lon_g[mg], lat_g[mg], order=1)

    cm = np.asarray(mn_coef)
    lon_m = cm[0, 0] * XX + cm[1, 0] * YY + cm[2, 0]
    lat_m = cm[0, 1] * XX + cm[1, 1] * YY + cm[2, 1]
    gm_m = sample_raster(GMRT_MAIN, lon_m[mm], lat_m[mm], order=1, fill=-2500.0)

    land = np.zeros((ph, pw), dtype=bool)
    land[mg] = cop_g > 0.8
    land[mm] = gm_m > 0.8
    coast = binary_dilation(land, iterations=1) & (~land)
    prev[coast] = [255, 0, 190]

    edge_g = binary_dilation(mg, iterations=1) & (~mg)
    edge_m = binary_dilation(mm, iterations=1) & (~mm)
    prev[edge_g | edge_m] = [0, 220, 255]
    Image.fromarray(prev.clip(0, 255).astype(np.uint8)).save(str(TRABAJO / "check_costa_1948.png"))

    # ── Verificación visual 100 % de las 4 esquinas de ambos marcos ───────────
    def draw_corners_grid(corners, poly, title, out_name, pad=100):
        tiles = []
        labels = ["TL", "TR", "BR", "BL"]
        for lbl, (cx, cy) in zip(labels, corners):
            ix, iy = int(round(cx)), int(round(cy))
            x0, x1 = max(0, ix - pad), min(W, ix + pad)
            y0, y1 = max(0, iy - pad), min(H, iy + pad)
            crop = Image.fromarray(pliego[y0:y1, x0:x1].copy())
            dr = ImageDraw.Draw(crop)
            pts_loc = [(p[0] - x0, p[1] - y0) for p in poly]
            dr.polygon(pts_loc, outline=(255, 20, 20))
            crop = crop.resize((crop.width * 2, crop.height * 2), Image.Resampling.NEAREST)
            ImageDraw.Draw(crop).text((8, 8), f"{title} {lbl} ({cx:.1f}, {cy:.1f})", fill=(220, 0, 0))
            tiles.append(crop)
        tw, th = tiles[0].size
        grid = Image.new("RGB", (tw * 2 + 12, th * 2 + 12), (240, 240, 240))
        grid.paste(tiles[0], (0, 0))
        grid.paste(tiles[1], (tw + 12, 0))
        grid.paste(tiles[3], (0, th + 12))
        grid.paste(tiles[2], (tw + 12, th + 12))
        grid.save(str(TRABAJO / out_name))

    draw_corners_grid(gal_corners, gal_inner_poly, "GAL_IN", "check_esquinas_gal.png", pad=100)
    draw_corners_grid(main_corners, main_inner_poly, "MAIN_IN", "check_esquinas_main.png", pad=100)
    print("  Guardados: calib_1948.json, check_costa_1948.png, check_esquinas_gal.png, check_esquinas_main.png")
    return calib


def poly_mask(H: int, W: int, poly_px, scale: float = 1.0) -> np.ndarray:
    m = Image.new("L", (W, H), 0)
    pts = [(x * scale, y * scale) for x, y in poly_px]
    ImageDraw.Draw(m).polygon(pts, fill=255)
    return np.asarray(m) > 127


def sample_raster(path: Path | str, lon: np.ndarray, lat: np.ndarray, order: int = 1, fill=np.nan) -> np.ndarray:
    with rasterio.open(str(path)) as src:
        data = src.read(1).astype(np.float32)
        if src.nodata is not None:
            data = np.where(data == src.nodata, np.nan, data)
        invalid = ~np.isfinite(data)
        if invalid.any() and not invalid.all():
            _, idx = distance_transform_edt(invalid, return_indices=True)
            data = data[tuple(idx)]
        else:
            data = np.nan_to_num(data, nan=0.0)
        inv = ~src.transform
        col, row = inv * (lon, lat)
        inside = (col >= 0) & (col <= src.width - 1) & (row >= 0) & (row <= src.height - 1)
        out = np.full(lon.shape, fill, dtype=np.float32)
        if inside.any():
            out[inside] = map_coordinates(data, [row[inside], col[inside]], order=order, mode="nearest")
    return out


def sample_copernicus_direct(lon: np.ndarray, lat: np.ndarray, order: int = 1) -> np.ndarray:
    """Muestrea las teselas Copernicus GLO-30 nativas (~30 m) + Darwin & Wolf (N01_W092/W093).
    Evita guardar un mosaico gigante en disco y preserva micro-detalle real de 30 m."""
    out = np.zeros(lon.shape, dtype=np.float32)
    tiles = sorted(DEM_DIR.glob("Copernicus_DSM_COG_10_*_DEM.tif"))
    for extra in ("Copernicus_DSM_COG_30_N01_00_W092_00_DEM.tif", "Copernicus_DSM_COG_30_N01_00_W093_00_DEM.tif"):
        ep = DEM_DW_DIR / extra
        if ep.exists():
            tiles.append(ep)
    for t in tiles:
        with rasterio.open(str(t)) as src:
            b = src.bounds
            m = (lon >= b.left) & (lon <= b.right) & (lat >= b.bottom) & (lat <= b.top)
            if not m.any():
                continue
            data = src.read(1).astype(np.float32)
            if src.nodata is not None:
                data = np.where(np.isfinite(data) & (data != src.nodata), data, 0.0)
            else:
                data = np.nan_to_num(data, nan=0.0)
            inv = ~src.transform
            col, row = inv * (lon[m], lat[m])
            vals = map_coordinates(data, [row, col], order=order, mode="nearest")
            out[m] = np.maximum(out[m], vals)
    return out


def sample_gebco(lon: np.ndarray, lat: np.ndarray) -> np.ndarray:
    with rasterio.open(f'NETCDF:"{GEBCO_NC}":elevation') as src:
        data = src.read(1).astype(np.float32)
        inv = ~src.transform
        col, row = inv * (lon, lat)
        inside = (col >= 0) & (col <= src.width - 1) & (row >= 0) & (row <= src.height - 1)
        out = np.full(lon.shape, np.nan, dtype=np.float32)
        if inside.any():
            out[inside] = map_coordinates(data, [row[inside], col[inside]], order=1, mode="nearest")
    return out


# ── Motor rápido y de baja RAM de sombreado por horizonte + SVF ───────────────
def rellenar_borde_mar(z: np.ndarray, mask: np.ndarray, iters: int = 18) -> np.ndarray:
    """Extiende el borde oceánico fuera del marco para impedir sombras falsas del borde."""
    mar_vals = z[mask & (z < 0)]
    fondo = float(np.median(mar_vals)) if mar_vals.size else -2500.0
    base = np.where(mask, z, fondo).astype(np.float32)
    cur = base.copy()
    inv = ~mask
    for _ in range(iters):
        pad = np.pad(cur, 1, mode="edge")
        avg = 0.25 * (pad[:-2, 1:-1] + pad[2:, 1:-1] + pad[1:-1, :-2] + pad[1:-1, 2:])
        cur = np.where(inv, avg, base)
    return cur


def shift_edge(arr: np.ndarray, dx: int, dy: int) -> np.ndarray:
    """Desplaza arr leyendo en (y + dy, x + dx) con padding edge (RAM mínima, muy rápido)."""
    H, W = arr.shape
    if dx == 0 and dy == 0:
        return arr
    ys = np.clip(np.arange(H) + dy, 0, H - 1)
    xs = np.clip(np.arange(W) + dx, 0, W - 1)
    return arr[ys][:, xs]


def sombra_horizonte_rapida(
    alt: np.ndarray,
    az_deg: float,
    el_deg: float,
    pasos: list[int],
    penumbra_deg: float = 4.8,
) -> np.ndarray:
    """Trazado rápido de sombras de horizonte usando cortes/indexado 1D (sin meshgrids 2D)."""
    az = math.radians(az_deg)
    # Vector hacia la fuente solar en coordenadas imagen (+x este, +y sur)
    dx_u = -math.sin(az)
    dy_u = -math.cos(az)
    tan_el = math.tan(math.radians(el_deg))
    H, W = alt.shape
    max_ang = np.full((H, W), -2.0, dtype=np.float32)
    for d in pasos:
        dx = int(round(dx_u * d))
        dy = int(round(dy_u * d))
        dist = math.hypot(dx, dy)
        if dist < 0.5:
            continue
        sampled = shift_edge(alt, dx, dy)
        ang = (sampled - alt) * (1.0 / float(dist))
        np.maximum(max_ang, ang, out=max_ang)
    pen = math.tan(math.radians(penumbra_deg))
    out = (tan_el - max_ang + pen * 0.5) * (1.0 / pen)
    return np.clip(out, 0.0, 1.0)


def calcular_pases_relieve(
    z_raw: np.ndarray,
    mask: np.ndarray,
    m_per_px: float,
    z_micro_land: np.ndarray | None = None,
    z_micro_sea: np.ndarray | None = None,
    exag_land: float = EXAG_LAND,
    exag_sea: float = EXAG_SEA,
    az_deg: float = SUN_AZ_DEG,
    el_deg: float = SUN_EL_DEG,
    max_reach_px: int = 135,
    es_main: bool = False,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Calcula:
      - sol:    iluminación directa Lambertiana * sombra de horizonte larga (float32 0..1)
      - cielo:  luz hemisférica * oclusión ambiental / sky-view factor doble escala (0..1)
      - micro:  micro-relieve de alta frecuencia controlado (-1..+1) de DEM/GMRT reales
    """
    z_cont = rellenar_borde_mar(z_raw, mask, iters=14)
    land_raw = z_cont > 0.0

    # Relieve terrestre exagerado con compresión suave en Andes > 1 500 m
    z_pos = np.maximum(z_cont, 0.0)
    if es_main:
        z_land_c = np.where(z_pos > 1500.0, 1500.0 + 1850.0 * np.tanh((z_pos - 1500.0) / 2600.0), z_pos)
    else:
        # Galápagos (max ~1707 m en Volcán Wolf): compresión ultra-suave solo arriba de 1450 m
        z_land_c = np.where(z_pos > 1450.0, 1450.0 + 950.0 * np.tanh((z_pos - 1450.0) / 1400.0), z_pos)

    # Relieve marino exagerado con compresión suave en fosa abisal > 3 000 m
    z_neg = np.abs(np.minimum(z_cont, 0.0))
    z_sea_c = np.where(z_neg > 3000.0, 3000.0 + 2300.0 * np.tanh((z_neg - 3000.0) / 3600.0), z_neg)
    z_sea_s = gaussian_filter(z_sea_c, 0.75 if not es_main else 0.9)

    alt = (z_land_c * exag_land - z_sea_s * exag_sea) / m_per_px

    # Suavizado sutil alrededor de la costa (elimina escalón duro / halo negro en transición tierra-mar)
    near_coast = gaussian_filter((np.abs(z_cont) < 130.0).astype(np.float32), 1.6)
    alt = (1.0 - near_coast) * alt + near_coast * gaussian_filter(alt, 0.95)

    # Pendiente y orientación
    dy, dx = np.gradient(alt)
    slope = np.arctan(np.hypot(dx, dy))
    aspect = np.arctan2(-dx, dy)

    az_r = math.radians(az_deg)
    el_r = math.radians(el_deg)
    lamb = np.clip(
        math.sin(el_r) * np.cos(slope) + math.cos(el_r) * np.sin(slope) * np.cos(az_r - aspect),
        0.0, 1.0,
    ).astype(np.float32)

    # Luz de relleno rasante muy suave desde el oeste-noroeste secundario (esculpe flancos sin ruido)
    az2_r = math.radians((az_deg + 32.0) % 360.0)
    el2_r = math.radians(38.0)
    lamb2 = np.clip(
        math.sin(el2_r) * np.cos(slope) + math.cos(el2_r) * np.sin(slope) * np.cos(az2_r - aspect),
        0.0, 1.0,
    ).astype(np.float32)

    # Trazado logarítmico de sombras largas del noroeste
    pasos_sol = []
    d = 1.0
    while d < max_reach_px:
        val = int(round(d))
        if not pasos_sol or val > pasos_sol[-1]:
            pasos_sol.append(val)
        d *= 1.42
    pasos_sol.append(max_reach_px)

    sh_nw = sombra_horizonte_rapida(alt, az_deg, el_deg, pasos_sol, penumbra_deg=5.2)
    sh_nw = gaussian_filter(sh_nw, 1.1)
    # Mantener sombras luminosas/transparentes (jamás aplastan sondajes ni topónimos a negro)
    sol = np.clip((0.78 * lamb + 0.22 * lamb2) * (0.26 + 0.74 * sh_nw), 0.0, 1.0).astype(np.float32)

    # Cielo / Sky-View Factor (8 acimuts, dos escalas: micro-calderas + macro-fosas)
    sky_hemi = 0.5 * (1.0 + np.cos(slope)).astype(np.float32)
    pasos_svf_near = [1, 2, 4, 7, 12, 20, 30] if not es_main else [1, 2, 4, 8, 15, 24]
    pasos_svf_far = [45, 70, 100] if not es_main else [38, 62]
    svf_n = np.zeros_like(alt)
    svf_f = np.zeros_like(alt)
    for az_i in (0, 45, 90, 135, 180, 225, 270, 315):
        svf_n += sombra_horizonte_rapida(alt, az_i, 44.0, pasos_svf_near, penumbra_deg=12.0)
        svf_f += sombra_horizonte_rapida(alt, az_i, 36.0, pasos_svf_far, penumbra_deg=16.0)
    svf_n = gaussian_filter(svf_n * (1.0 / 8.0), 1.0)
    svf_f = gaussian_filter(svf_f * (1.0 / 8.0), 1.8)
    svf = 0.62 * svf_n + 0.38 * svf_f
    cielo = np.clip(sky_hemi * (0.36 + 0.64 * svf), 0.0, 1.0).astype(np.float32)

    # Micro-relieve controlado (derivada direccional NW sobre alta frecuencia real)
    micro = np.zeros_like(alt, dtype=np.float32)
    if z_micro_land is not None:
        hp_l = z_micro_land - gaussian_filter(z_micro_land, 3.2)
        dy_l, dx_l = np.gradient(hp_l)
        # Proyección hacia la luz NW (-dx_u = sin(315) = -0.707, -dy_u = cos(315) = +0.707)
        dir_l = (-dx_l * 0.7071 - dy_l * 0.7071) / max(m_per_px, 1.0) * 14.0
        # Suprimir en costa inmediata (0..4 px) y mar plano
        w_ml = np.clip(gaussian_filter((z_cont > 12.0).astype(np.float32), 1.8), 0.0, 1.0)
        micro += w_ml * np.tanh(dir_l * 1.8)
    if z_micro_sea is not None:
        hp_s = z_micro_sea - gaussian_filter(z_micro_sea, 3.8)
        dy_s, dx_s = np.gradient(hp_s)
        dir_s = (-dx_s * 0.7071 - dy_s * 0.7071) / max(m_per_px, 1.0) * 7.5
        w_ms = np.clip(gaussian_filter((z_cont < -25.0).astype(np.float32), 2.0), 0.0, 1.0)
        micro += w_ms * np.tanh(dir_s * 1.6)

    # Enmascarar suavemente fuera del panel
    micro = np.clip(micro, -1.0, 1.0).astype(np.float32)
    return sol, cielo, micro


def bbox_de_poly(poly_px, pad: int, W: int, H: int) -> tuple[int, int, int, int]:
    xs = [p[0] for p in poly_px]
    ys = [p[1] for p in poly_px]
    return (
        max(0, int(math.floor(min(xs))) - pad),
        max(0, int(math.floor(min(ys))) - pad),
        min(W, int(math.ceil(max(xs))) + pad),
        min(H, int(math.ceil(max(ys))) + pad),
    )


def etapa_relieve() -> None:
    """Genera los mapas de elevación y pases de sombreado 3D en disco (compactos .npz)."""
    print("=== ETAPA 2: FUSIÓN DEM/BATIMETRÍA Y SOMBREADO 3D EXAGERADO ===")
    calib = json.loads(CALIB_JSON.read_text(encoding="utf-8"))
    W, H = calib["sheet_size"]

    # ── A) Recuadro GALÁPAGOS a RESOLUCIÓN NATIVA 1:1 (~85 m/px!) ──────────────
    gx0, gy0, gx1, gy1 = bbox_de_poly(calib["gal"]["inner_poly_px"], pad=16, W=W, H=H)
    gw, gh = gx1 - gx0, gy1 - gy0
    print(f"  [Galápagos 1:1] Caja ({gx0},{gy0})-({gx1},{gy1}) → {gw} × {gh} px")

    cg = np.asarray(calib["gal"]["coef_xy_to_lonlat"])
    xs_g = np.arange(gx0, gx1, dtype=np.float64) + 0.5
    ys_g = np.arange(gy0, gy1, dtype=np.float64) + 0.5
    XXg, YYg = np.meshgrid(xs_g, ys_g)
    lon_g = cg[0, 0] * XXg + cg[1, 0] * YYg + cg[2, 0]
    lat_g = cg[0, 1] * XXg + cg[1, 1] * YYg + cg[2, 1]

    poly_g_loc = [[p[0] - gx0, p[1] - gy0] for p in calib["gal"]["inner_poly_px"]]
    mg = poly_mask(gh, gw, poly_g_loc, 1.0)

    print("    Muestreando Copernicus GLO-30 (incl. Darwin y Wolf)...")
    cop_g = sample_copernicus_direct(lon_g, lat_g, order=3)
    print("    Muestreando GMRT alta res (~122 m) + GEBCO 2026...")
    gmrt_g = sample_raster(GMRT_GAL, lon_g, lat_g, order=1, fill=np.nan)
    geb_g = sample_gebco(lon_g, lat_g)
    bathy_g = np.where(np.isfinite(gmrt_g), gmrt_g, geb_g)
    bathy_g = np.nan_to_num(bathy_g, nan=-2500.0)

    # Fusión limpia tierra-mar: tierra = Copernicus > 0.5 m; mar = GMRT/GEBCO <= -0.5 m
    z_gal = np.where(cop_g > 0.5, cop_g, np.minimum(bathy_g, -0.5)).astype(np.float32)
    z_gal = np.where(mg, z_gal, 0.0)
    deg_px_g = float(math.hypot(cg[0, 0], cg[1, 0]))
    m_px_g = deg_px_g * 111_320.0
    print(f"    Resolución real Galápagos: {m_px_g:.1f} m/px · rango {z_gal[mg].min():.0f}..{z_gal[mg].max():.0f} m")

    print(f"    Calculando sombras de horizonte (exag L={EXAG_LAND}, S={EXAG_SEA}, el={SUN_EL_DEG}°, SVF 8×2)...")
    sol_g, cie_g, mic_g = calcular_pases_relieve(
        z_gal, mg, m_px_g,
        z_micro_land=cop_g,
        z_micro_sea=bathy_g,
        max_reach_px=145,
        es_main=False,
    )
    np.savez_compressed(
        str(SHADE_GAL_NPZ),
        bbox=np.array([gx0, gy0, gx1, gy1], dtype=np.int32),
        m_per_px=np.float32(m_px_g),
        z=np.round(z_gal, 1).astype(np.float32),
        mask=mg.astype(np.uint8),
        sol=np.clip(sol_g * 65535.0, 0, 65535).astype(np.uint16),
        cielo=np.clip(cie_g * 65535.0, 0, 65535).astype(np.uint16),
        micro=np.clip((mic_g * 0.5 + 0.5) * 65535.0, 0, 65535).astype(np.uint16),
    )
    print(f"    Guardado {SHADE_GAL_NPZ.name} ({SHADE_GAL_NPZ.stat().st_size / 1e6:.1f} MB)")

    # ── B) Panel principal RÍO MIRA a 0.5× (~170 m/px; supera nativo GMRT ~490 m) ──
    mx0, my0, mx1, my1 = bbox_de_poly(calib["main"]["inner_poly_px"], pad=16, W=W, H=H)
    sc = 0.5
    mw = int(round((mx1 - mx0) * sc))
    mh = int(round((my1 - my0) * sc))
    print(f"  [Principal 0.5×] Caja ({mx0},{my0})-({mx1},{my1}) → {mw} × {mh} px")

    cm = np.asarray(calib["main"]["coef_xy_to_lonlat"])
    xs_m = mx0 + (np.arange(mw, dtype=np.float64) + 0.5) / sc
    ys_m = my0 + (np.arange(mh, dtype=np.float64) + 0.5) / sc
    XXm, YYm = np.meshgrid(xs_m, ys_m)
    lon_m = cm[0, 0] * XXm + cm[1, 0] * YYm + cm[2, 0]
    lat_m = cm[0, 1] * XXm + cm[1, 1] * YYm + cm[2, 1]

    poly_m_loc = [[(p[0] - mx0) * sc, (p[1] - my0) * sc] for p in calib["main"]["inner_poly_px"]]
    poly_gx_loc = [[(p[0] - mx0) * sc, (p[1] - my0) * sc] for p in calib["gal"]["outer_poly_px"]]
    mm = poly_mask(mh, mw, poly_m_loc, 1.0) & (~poly_mask(mh, mw, poly_gx_loc, 1.0))

    print("    Muestreando GMRT panel principal (Río Mira, Malpelo y Andes)...")
    gm_m = sample_raster(GMRT_MAIN, lon_m, lat_m, order=3, fill=-2500.0)
    gm_m = np.nan_to_num(gm_m, nan=-2500.0).astype(np.float32)
    z_main = np.where(mm, gm_m, 0.0).astype(np.float32)
    deg_px_m = float(math.hypot(cm[0, 0], cm[1, 0])) / sc
    m_px_m = deg_px_m * 111_320.0
    print(f"    Resolución trabajo Principal: {m_px_m:.1f} m/px · rango {z_main[mm].min():.0f}..{z_main[mm].max():.0f} m")

    print("    Calculando sombras de horizonte panel principal...")
    sol_m, cie_m, mic_m = calcular_pases_relieve(
        z_main, mm, m_px_m,
        z_micro_land=gm_m,
        z_micro_sea=gm_m,
        max_reach_px=95,
        es_main=True,
    )
    np.savez_compressed(
        str(SHADE_MAIN_NPZ),
        bbox=np.array([mx0, my0, mx1, my1], dtype=np.int32),
        scale=np.float32(sc),
        m_per_px=np.float32(m_px_m),
        z=np.round(z_main, 1).astype(np.float32),
        mask=mm.astype(np.uint8),
        sol=np.clip(sol_m * 65535.0, 0, 65535).astype(np.uint16),
        cielo=np.clip(cie_m * 65535.0, 0, 65535).astype(np.uint16),
        micro=np.clip((mic_m * 0.5 + 0.5) * 65535.0, 0, 65535).astype(np.uint16),
    )
    print(f"    Guardado {SHADE_MAIN_NPZ.name} ({SHADE_MAIN_NPZ.stat().st_size / 1e6:.1f} MB)")


# ── Composición de coloraciones y texturas de galería ─────────────────────────
def lerp_stops(vals: np.ndarray, stops: list[tuple[float, tuple[float, float, float]]]) -> np.ndarray:
    xs = np.array([s[0] for s in stops], dtype=np.float32)
    cs = np.array([s[1] for s in stops], dtype=np.float32)
    v = np.clip(vals, xs[0], xs[-1])
    out = np.empty((*v.shape, 3), dtype=np.float32)
    for c in range(3):
        out[..., c] = np.interp(v, xs, cs[:, c])
    return out


def generar_grano_papel(h: int, w: int, seed: int = 1949) -> np.ndarray:
    """Textura orgánica muy sutil de papel algodón/litográfico (multiescala, sin ruido digital)."""
    rng = np.random.default_rng(seed)
    # Grano grueso (fibras suaves) + grano fino (trama de papel)
    g1 = rng.standard_normal((max(4, h // 6), max(4, w // 6))).astype(np.float32)
    g1 = np.asarray(Image.fromarray(g1, mode="F").resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32)
    g1 = gaussian_filter(g1, 1.4)
    g1 = g1 / (float(np.std(g1)) + 1e-6)
    g2 = rng.standard_normal((max(4, h // 2), max(4, w // 2))).astype(np.float32)
    g2 = np.asarray(Image.fromarray(g2, mode="F").resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32)
    g2 = g2 / (float(np.std(g2)) + 1e-6)
    return 0.60 * g1 + 0.40 * g2


def aplicar_panel_color(
    base_rgb: np.ndarray,
    z: np.ndarray,
    mask_exact: np.ndarray,
    sol: np.ndarray,
    cielo: np.ndarray,
    micro: np.ndarray,
    paleta_id: str,
    es_main: bool = False,
) -> np.ndarray:
    """
    Combina el escaneo litográfico original de 1949 (conservando toda la tinta fina,
    trama diagonal, sondajes, decimales e isobatas sin umbral duro) con el relieve 3D
    exagerado, micro-textura real y la paleta elegida.
    """
    tierra = (z > 0.5) & mask_exact
    mar = (z <= 0.5) & mask_exact

    # Máscara interior EXACTA con transición antialias de 0.6 px SOLO hacia ADENTRO del mapa
    # (garantiza 0 píxeles de color marino fuera del borde interior hacia los ticks!)
    w_panel = np.clip(gaussian_filter(mask_exact.astype(np.float32), 0.65), 0.0, 1.0)
    w_panel = np.where(mask_exact, w_panel, 0.0)
    # Transición suave tierra-mar en la línea de costa (cero halo blanco / cero escalón negro)
    w_land = np.clip(gaussian_filter(tierra.astype(np.float32), 1.25), 0.0, 1.0)

    # Normalización equilibrada de sol + cielo + micro-relieve
    valid = mask_exact
    s_med = max(float(np.median(sol[valid])), 1e-4)
    c_med = max(float(np.median(cielo[valid])), 1e-4)
    L_raw = 0.62 * (sol / s_med) + 0.38 * (cielo / c_med)

    def remap_tone(vals, ref, out_p):
        p4, p50, p96 = np.percentile(vals[ref], [3.0, 50.0, 97.0])
        p50 = max(p50, p4 + 1e-4)
        p96 = max(p96, p50 + 1e-4)
        o4, o50, o96 = out_p
        return np.where(
            vals < p50,
            o4 + (vals - p4) * (o50 - o4) / (p50 - p4),
            o50 + (vals - p50) * (o96 - o50) / (p96 - p50),
        )

    # Relieve marcado pero cinematográfico (preserva legibilidad de sondajes!)
    T_land = remap_tone(L_raw, tierra if tierra.sum() > 200 else valid, (0.20, 0.72, 1.18))
    T_sea = remap_tone(L_raw, mar if mar.sum() > 200 else valid, (0.26, 0.75, 1.15))
    T = w_land * T_land + (1.0 - w_land) * T_sea

    # Sumar micro-relieve real de alta frecuencia (Copernicus 30 m + GMRT 120 m)
    mic_gain = 0.14 if not es_main else 0.08
    T = np.clip(T + micro * (w_land * mic_gain + (1.0 - w_land) * (mic_gain * 0.78)), 0.06, 1.32)

    # Factor de sombra y realce especular/cenital suave
    sh = np.clip(T, 0.0, 1.0)[..., None]
    hi = np.clip((T - 1.0) * 1.9, 0.0, 1.0)[..., None]

    # Luminancia de la carta original (0=tinta negra profunda, 1=papel claro)
    lum = (0.299 * base_rgb[..., 0] + 0.587 * base_rgb[..., 1] + 0.114 * base_rgb[..., 2])
    # Extracción continua de tinta (sin umbral duro!): protege sondajes, puntos decimales y letras
    ink_strength = np.clip((0.68 - lum) / 0.50, 0.0, 1.0) ** 1.15
    # Variación sutil de la fibra/trama diagonal original de 1949 (sin manchar paletas)
    base_smooth = gaussian_filter(lum, 2.2)
    paper_trama = np.clip((lum - base_smooth) * 0.85, -0.09, 0.09)

    if paleta_id == "01-fiel-1949-relieve3d":
        # Conserva FIELMENTE la paleta litográfica original de 1949 + 3D marcado
        sh_sea = np.array([0.36, 0.49, 0.62], dtype=np.float32)
        sh_land = np.array([0.44, 0.31, 0.20], dtype=np.float32)
        hi_sea = np.array([0.96, 0.99, 1.00], dtype=np.float32)
        hi_land = np.array([1.00, 0.97, 0.90], dtype=np.float32)

        sh_tint = w_land[..., None] * sh_land + (1.0 - w_land[..., None]) * sh_sea
        hi_tint = w_land[..., None] * hi_land + (1.0 - w_land[..., None]) * hi_sea

        # Aplicar sombra sobre los tonos claros/medios del mapa original protegiendo tinta
        mod = sh_tint + (1.0 - sh_tint) * sh
        shaded = base_rgb * mod
        shaded = shaded + (hi_tint - shaded) * (hi * 0.44)
        # Reafirmar sutilmente la nitidez de la tinta original para contraste de galería
        ink_keep = np.clip((0.55 - lum) / 0.42, 0.0, 1.0)[..., None] * 0.55
        shaded = shaded * (1.0 - ink_keep) + base_rgb * ink_keep
        # Leve enriquecimiento cromático (+10 % saturación) sin perder tono sereno de 1949
        s_lum = (0.299 * shaded[..., 0] + 0.587 * shaded[..., 1] + 0.114 * shaded[..., 2])[..., None]
        shaded = np.clip(s_lum + (shaded - s_lum) * 1.10, 0.0, 1.0)

    elif paleta_id == "02-muirway-azul-profundo":
        # Estilo Muir Way · Hawaiian Islands 1971: océano luminoso profundo + islas cálidas doradas
        bathy_stops = [
            (-5200.0, (0.12, 0.29, 0.47)),
            (-4000.0, (0.16, 0.37, 0.56)),
            (-3000.0, (0.22, 0.47, 0.66)),
            (-2000.0, (0.31, 0.58, 0.75)),
            (-1000.0, (0.44, 0.70, 0.82)),
            (-300.0,  (0.60, 0.82, 0.87)),
            (-60.0,   (0.75, 0.90, 0.90)),
            (0.0,     (0.86, 0.94, 0.91)),
        ]
        land_stops = [
            (0.0,    (0.87, 0.88, 0.68)),
            (160.0,  (0.92, 0.84, 0.56)),
            (450.0,  (0.95, 0.76, 0.43)),
            (850.0,  (0.91, 0.63, 0.34)),
            (1350.0, (0.85, 0.50, 0.27)),
            (2200.0, (0.79, 0.44, 0.24)),
            (3800.0, (0.72, 0.39, 0.22)),
        ]
        col_sea = lerp_stops(np.minimum(z, 0.0), bathy_stops)
        col_land = lerp_stops(np.maximum(z, 0.0), land_stops)
        tint = w_land[..., None] * col_land + (1.0 - w_land[..., None]) * col_sea

        sh_sea = np.array([0.16, 0.30, 0.48], dtype=np.float32)
        sh_land = np.array([0.36, 0.21, 0.12], dtype=np.float32)
        hi_sea = np.array([0.90, 0.97, 1.00], dtype=np.float32)
        hi_land = np.array([1.00, 0.95, 0.84], dtype=np.float32)
        sh_tint = w_land[..., None] * sh_land + (1.0 - w_land[..., None]) * sh_sea
        hi_tint = w_land[..., None] * hi_land + (1.0 - w_land[..., None]) * hi_sea

        shaded = tint * (sh_tint + (1.0 - sh_tint) * sh)
        shaded = shaded + (hi_tint - shaded) * (hi * 0.46)
        # Reincorporar trama litográfica original muy sutilmente (sin umbral)
        shaded = np.clip(shaded + paper_trama[..., None] * 0.42, 0.0, 1.0)
        # Preservar tinta original oscura (en mar profundo la tinta negra/azul se realza con suavidad)
        ink_col = base_rgb * 0.72
        shaded = shaded * (1.0 - ink_strength[..., None] * 0.88) + ink_col * (ink_strength[..., None] * 0.88)

    elif paleta_id == "03-sepia-atlas-dorado":
        # Atlas de colección atemporal: pergamino, sepia cálido, oro viejo y carbón suave
        bathy_stops = [
            (-5200.0, (0.31, 0.29, 0.26)),
            (-4000.0, (0.39, 0.36, 0.32)),
            (-3000.0, (0.49, 0.45, 0.39)),
            (-2000.0, (0.60, 0.56, 0.48)),
            (-1000.0, (0.71, 0.66, 0.57)),
            (-300.0,  (0.81, 0.77, 0.67)),
            (-60.0,   (0.89, 0.84, 0.74)),
            (0.0,     (0.93, 0.88, 0.78)),
        ]
        land_stops = [
            (0.0,    (0.93, 0.87, 0.72)),
            (180.0,  (0.90, 0.79, 0.57)),
            (480.0,  (0.85, 0.69, 0.42)),
            (900.0,  (0.77, 0.56, 0.31)),
            (1450.0, (0.66, 0.44, 0.24)),
            (2500.0, (0.55, 0.35, 0.20)),
            (4000.0, (0.45, 0.28, 0.17)),
        ]
        col_sea = lerp_stops(np.minimum(z, 0.0), bathy_stops)
        col_land = lerp_stops(np.maximum(z, 0.0), land_stops)
        tint = w_land[..., None] * col_land + (1.0 - w_land[..., None]) * col_sea

        sh_sea = np.array([0.24, 0.21, 0.19], dtype=np.float32)
        sh_land = np.array([0.28, 0.18, 0.11], dtype=np.float32)
        hi_sea = np.array([0.98, 0.94, 0.85], dtype=np.float32)
        hi_land = np.array([1.00, 0.94, 0.79], dtype=np.float32)
        sh_tint = w_land[..., None] * sh_land + (1.0 - w_land[..., None]) * sh_sea
        hi_tint = w_land[..., None] * hi_land + (1.0 - w_land[..., None]) * hi_sea

        shaded = tint * (sh_tint + (1.0 - sh_tint) * sh)
        shaded = shaded + (hi_tint - shaded) * (hi * 0.44)
        shaded = np.clip(shaded + paper_trama[..., None] * 0.48, 0.0, 1.0)
        ink_col = np.array([0.14, 0.11, 0.09], dtype=np.float32) * (0.65 + 0.5 * lum[..., None])
        shaded = shaded * (1.0 - ink_strength[..., None] * 0.88) + ink_col * (ink_strength[..., None] * 0.88)

    elif paleta_id == "04-esmeralda-pacifico":
        # Batimetría esmeralda / petróleo sereno + laderas volcánicas en salvia, ámbar y siena
        bathy_stops = [
            (-5200.0, (0.09, 0.28, 0.30)),
            (-4000.0, (0.13, 0.36, 0.38)),
            (-3000.0, (0.19, 0.46, 0.46)),
            (-2000.0, (0.28, 0.57, 0.55)),
            (-1000.0, (0.42, 0.69, 0.65)),
            (-300.0,  (0.60, 0.81, 0.76)),
            (-60.0,   (0.76, 0.89, 0.84)),
            (0.0,     (0.86, 0.93, 0.87)),
        ]
        land_stops = [
            (0.0,    (0.78, 0.84, 0.69)),
            (180.0,  (0.81, 0.80, 0.57)),
            (480.0,  (0.87, 0.72, 0.43)),
            (920.0,  (0.83, 0.57, 0.31)),
            (1450.0, (0.74, 0.44, 0.24)),
            (2400.0, (0.64, 0.37, 0.21)),
            (4000.0, (0.55, 0.31, 0.19)),
        ]
        col_sea = lerp_stops(np.minimum(z, 0.0), bathy_stops)
        col_land = lerp_stops(np.maximum(z, 0.0), land_stops)
        tint = w_land[..., None] * col_land + (1.0 - w_land[..., None]) * col_sea

        sh_sea = np.array([0.12, 0.27, 0.29], dtype=np.float32)
        sh_land = np.array([0.28, 0.22, 0.14], dtype=np.float32)
        hi_sea = np.array([0.90, 0.98, 0.95], dtype=np.float32)
        hi_land = np.array([0.99, 0.95, 0.83], dtype=np.float32)
        sh_tint = w_land[..., None] * sh_land + (1.0 - w_land[..., None]) * sh_sea
        hi_tint = w_land[..., None] * hi_land + (1.0 - w_land[..., None]) * hi_sea

        shaded = tint * (sh_tint + (1.0 - sh_tint) * sh)
        shaded = shaded + (hi_tint - shaded) * (hi * 0.44)
        shaded = np.clip(shaded + paper_trama[..., None] * 0.42, 0.0, 1.0)
        ink_col = base_rgb * 0.74
        shaded = shaded * (1.0 - ink_strength[..., None] * 0.88) + ink_col * (ink_strength[..., None] * 0.88)
    else:
        raise ValueError(paleta_id)

    # Grano sutil orgánico de papel algodón (solo 1.4 % en ediciones recoloreadas, 0.7 % en fiel 1949)
    amp_g = 0.007 if paleta_id == "01-fiel-1949-relieve3d" else 0.015
    grano = generar_grano_papel(base_rgb.shape[0], base_rgb.shape[1], seed=1949)
    shaded = np.clip(shaded + grano[..., None] * amp_g, 0.0, 1.0)

    return base_rgb * (1.0 - w_panel[..., None]) + shaded * w_panel[..., None]


def renderizar_hoja_color(paleta_id: str) -> np.ndarray:
    """Construye la hoja completa 8770 × 7368 px en float32 [0..1] para una coloración."""
    pliego = obtener_pliego_limpio().astype(np.float32) / 255.0
    out = pliego.copy()

    # Para ediciones no fieles, dar un levísimo matiz cálido/atemporal al papel exterior?
    # Mejor mantener el papel auténtico de 1949 para conservar coherencia documental,
    # y solo teñir suavemente el papel en la edición Sepia Atlas Dorado!
    if paleta_id == "03-sepia-atlas-dorado":
        lum = (0.299 * out[..., 0] + 0.587 * out[..., 1] + 0.114 * out[..., 2])[..., None]
        sepia_tone = np.array([1.00, 0.94, 0.84], dtype=np.float32)
        out = np.clip(lum * sepia_tone * 1.01, 0.0, 1.0)

    # 1) Panel principal Río Mira (escalar pases desde 0.5x a 1:1 con bilinear suave)
    dm = np.load(str(SHADE_MAIN_NPZ))
    mx0, my0, mx1, my1 = [int(v) for v in dm["bbox"]]
    mw_full, mh_full = mx1 - mx0, my1 - my0

    def upsample_f32(arr_u16_or_f, target_w, target_h, scale_val=1.0):
        a = arr_u16_or_f.astype(np.float32) * scale_val
        return np.asarray(Image.fromarray(a, mode="F").resize((target_w, target_h), Image.Resampling.BILINEAR), dtype=np.float32)

    z_m = upsample_f32(dm["z"], mw_full, mh_full)
    sol_m = upsample_f32(dm["sol"], mw_full, mh_full, 1.0 / 65535.0)
    cie_m = upsample_f32(dm["cielo"], mw_full, mh_full, 1.0 / 65535.0)
    mic_m = upsample_f32(dm["micro"], mw_full, mh_full, 2.0 / 65535.0) - 1.0

    # Reconstruir máscara EXACTA a 1:1 (cero escalonado o desborde en ticks!)
    calib = json.loads(CALIB_JSON.read_text(encoding="utf-8"))
    poly_m_loc = [[p[0] - mx0, p[1] - my0] for p in calib["main"]["inner_poly_px"]]
    poly_gx_loc = [[p[0] - mx0, p[1] - my0] for p in calib["gal"]["outer_poly_px"]]
    mm_full = poly_mask(mh_full, mw_full, poly_m_loc, 1.0) & (~poly_mask(mh_full, mw_full, poly_gx_loc, 1.0))

    out[my0:my1, mx0:mx1] = aplicar_panel_color(
        out[my0:my1, mx0:mx1], z_m, mm_full, sol_m, cie_m, mic_m, paleta_id, es_main=True
    )

    # 2) Recuadro Galápagos a 1:1 nativo
    dg = np.load(str(SHADE_GAL_NPZ))
    gx0, gy0, gx1, gy1 = [int(v) for v in dg["bbox"]]
    z_g = dg["z"].astype(np.float32)
    sol_g = dg["sol"].astype(np.float32) / 65535.0
    cie_g = dg["cielo"].astype(np.float32) / 65535.0
    mic_g = (dg["micro"].astype(np.float32) / 65535.0) * 2.0 - 1.0
    mg_full = dg["mask"].astype(bool)

    out[gy0:gy1, gx0:gx1] = aplicar_panel_color(
        out[gy0:gy1, gx0:gx1], z_g, mg_full, sol_g, cie_g, mic_g, paleta_id, es_main=False
    )
    return out


# ── Composición de lámina final con emblema y pie en INGLÉS ───────────────────
EMBLEMA_EN_SVG = Path(os.environ.get("ENTREGAS", "entregas") + "/posters-modernos-galapagos/trabajo/emblema_en.svg")
EMBLEMA_EN_DARK = Path(os.environ.get("ENTREGAS", "entregas") + "/posters-modernos-galapagos/trabajo/emblema_en_dark.png")
EMBLEMA_EN_LIGHT = Path(os.environ.get("ENTREGAS", "entregas") + "/posters-modernos-galapagos/trabajo/emblema_en_light.png")


def rasterizar_emblema(px: int) -> Image.Image:
    """Rasteriza el emblema Art Galápagos EN INGLÉS (vector SVG si existe, o PNG oscuro/tintado)."""
    cache = TRABAJO / f"emblema_en_{px}.png"
    if cache.exists():
        return Image.open(str(cache)).convert("RGBA")
    if EMBLEMA_EN_SVG.exists():
        subprocess.run(
            [RSVG_CONVERT, "-w", str(px), "-h", str(px), str(EMBLEMA_EN_SVG), "-o", str(cache)],
            check=True,
        )
        return Image.open(str(cache)).convert("RGBA")
    if EMBLEMA_EN_DARK.exists():
        im = Image.open(str(EMBLEMA_EN_DARK)).convert("RGBA").resize((px, px), Image.Resampling.LANCZOS)
        im.save(str(cache))
        return im
    if EMBLEMA_EN_LIGHT.exists():
        im = Image.open(str(EMBLEMA_EN_LIGHT)).convert("RGBA").resize((px, px), Image.Resampling.LANCZOS)
        arr = np.asarray(im).copy()
        arr[..., 0] = INK_PRIMARY[0]
        arr[..., 1] = INK_PRIMARY[1]
        arr[..., 2] = INK_PRIMARY[2]
        out = Image.fromarray(arr, mode="RGBA")
        out.save(str(cache))
        return out
    subprocess.run(
        [RSVG_CONVERT, "-w", str(px), "-h", str(px), str(EMBLEMA_SVG), "-o", str(cache)],
        check=True,
    )
    return Image.open(str(cache)).convert("RGBA")


def componer_lamina_ingles(
    arte_f32: np.ndarray,
    page_w: int,
    page_h: int,
    linea1: str,
    linea2: str,
    bg_rgb: tuple[int, int, int] = PAPER_BG,
    margen_lat_frac: float = 0.032,
    margen_sup_frac: float = 0.028,
    footer_frac: float = 0.068,
    aplicar_micro_enfoque: bool = False,
) -> tuple[np.ndarray, dict]:
    """Compone una lámina de impresión 1:√2 con márgenes equilibrados, filete sutil y pie en inglés."""
    in_h, in_w, _ = arte_f32.shape
    m_lat = int(round(page_w * margen_lat_frac))
    m_sup = int(round(page_h * margen_sup_frac))
    footer_h = int(round(page_h * footer_frac))
    avail_w = page_w - 2 * m_lat
    avail_h = page_h - m_sup - footer_h

    factor = min(avail_w / in_w, avail_h / in_h)
    sw = int(round(in_w * factor))
    sh = int(round(in_h * factor))
    ox = (page_w - sw) // 2
    oy = m_sup + (avail_h - sh) // 2

    # Escalado por canal en float32 (Lanczos de alta precisión)
    scaled = np.empty((sh, sw, 3), dtype=np.float32)
    for c in range(3):
        im_c = Image.fromarray(arte_f32[:, :, c], mode="F").resize((sw, sh), Image.Resampling.LANCZOS)
        scaled[:, :, c] = np.clip(np.asarray(im_c, dtype=np.float32), 0.0, 1.0)

    if aplicar_micro_enfoque and factor > 1.05:
        # Micro-enfoque muy contenido solo sobre bordes reales de tinta/relieve (cero halos)
        lum = 0.299 * scaled[:, :, 0] + 0.587 * scaled[:, :, 1] + 0.114 * scaled[:, :, 2]
        hp = lum - gaussian_filter(lum, 1.0)
        mask_e = np.clip((np.abs(hp) - 0.018) / 0.025, 0.0, 1.0)
        delta = np.clip(hp * 0.42 * mask_e, -0.042, 0.042)[..., None]
        scaled = np.clip(scaled + delta, 0.0, 1.0)

    # Lienzo
    canvas = np.empty((page_h, page_w, 3), dtype=np.float32)
    canvas[:, :, 0] = bg_rgb[0] / 255.0
    canvas[:, :, 1] = bg_rgb[1] / 255.0
    canvas[:, :, 2] = bg_rgb[2] / 255.0
    canvas[oy : oy + sh, ox : ox + sw] = scaled

    # Filete sutil de 1-2 px alrededor del arte
    fw = max(1, round(page_w / 7000))
    rc = np.array(RULE_COLOR, dtype=np.float32) / 255.0
    canvas[oy - fw : oy, ox - fw : ox + sw + fw] = rc
    canvas[oy + sh : oy + sh + fw, ox - fw : ox + sw + fw] = rc
    canvas[oy : oy + sh, ox - fw : ox] = rc
    canvas[oy : oy + sh, ox + sw : ox + sw + fw] = rc

    # Pie editorial en inglés (con emblema Art Galápagos EN INGLÉS)
    footer_y0 = page_h - footer_h
    strip = Image.new("RGBA", (page_w, footer_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(strip)

    # Escala proporcional real: para láminas de imprenta (≥4500 px) se fija en pt a 300 ppp;
    # para vistas previas ≤2000 px se escala proporcionalmente para lectura elegante y cero bucles.
    pt_px = 300.0 / 72.0
    es_preview = max(page_w, page_h) < 3500
    if es_preview:
        sz1 = max(14, int(round(footer_h * 0.22)))
        sz2 = max(11, int(round(footer_h * 0.155)))
        min_sz2 = 9
    else:
        sz1 = max(int(round(page_h * 0.0086)), int(round(8.0 * pt_px)))
        sz2 = max(int(round(page_h * 0.0063)), int(round(6.2 * pt_px)))
        if page_w < 5500:  # A2 vertical
            sz1 = max(int(round(page_w * 0.0110)), int(round(7.4 * pt_px)))
            sz2 = max(int(round(page_w * 0.0079)), int(round(5.6 * pt_px)))
        min_sz2 = int(round(5.0 * pt_px))

    f_tit = ImageFont.truetype(str(FONT_SERIF_SEMI), sz1)
    f_sub = ImageFont.truetype(str(FONT_SANS_LIGHT), sz2)
    emb_px = int(round(footer_h * 0.54))
    gap_emb = int(round(emb_px * 0.42))
    max_txt_w = avail_w - emb_px - gap_emb - 40
    for _ in range(40):
        if draw.textlength(linea1, font=f_tit) <= max_txt_w and draw.textlength(linea2, font=f_sub) <= max_txt_w:
            break
        new_sz1 = max(int(round(sz1 * 0.94)), int(round(min_sz2 * 1.15)))
        new_sz2 = max(int(round(sz2 * 0.94)), min_sz2)
        if new_sz1 == sz1 and new_sz2 == sz2:
            break
        sz1, sz2 = new_sz1, new_sz2
        f_tit = ImageFont.truetype(str(FONT_SERIF_SEMI), sz1)
        f_sub = ImageFont.truetype(str(FONT_SANS_LIGHT), sz2)

    bb1 = draw.textbbox((0, 0), linea1, font=f_tit)
    bb2 = draw.textbbox((0, 0), linea2, font=f_sub)
    tw1, th1 = bb1[2] - bb1[0], bb1[3] - bb1[1]
    tw2, th2 = bb2[2] - bb2[0], bb2[3] - bb2[1]
    gap_lin = int(round(sz2 * 0.52))

    emb = rasterizar_emblema(emb_px)
    total_w = emb_px + gap_emb + max(tw1, tw2)
    start_x = (page_w - total_w) // 2
    emb_y = (footer_h - emb_px) // 2
    strip.alpha_composite(emb, (start_x, emb_y))

    tx = start_x + emb_px + gap_emb
    block_h = th1 + gap_lin + th2
    ty1 = (footer_h - block_h) // 2 - bb1[1]
    ty2 = ty1 + bb1[1] + th1 + gap_lin - bb2[1]
    draw.text((tx, ty1), linea1, font=f_tit, fill=(*INK_PRIMARY, 255))
    draw.text((tx, ty2), linea2, font=f_sub, fill=(*INK_SECONDARY, 255))

    # Regla superior fina dentro de la banda del pie
    regla_y = int(round(footer_h * 0.12))
    draw.rectangle([ox, regla_y, ox + sw, regla_y + fw - 1], fill=(*RULE_COLOR, 190))

    s_arr = np.asarray(strip, dtype=np.float32) / 255.0
    a = s_arr[:, :, 3:4]
    canvas[footer_y0:page_h] = canvas[footer_y0:page_h] * (1.0 - a) + s_arr[:, :, :3] * a

    meta = {
        "art_rect": [ox, oy, sw, sh],
        "scale_factor": round(factor, 4),
        "real_native_dpi": round(in_h / (sh / 300.0), 1),
        "pt_line1": round(sz1 / pt_px, 1),
        "pt_line2": round(sz2 / pt_px, 1),
    }
    return canvas, meta


def obtener_recortes(calib: dict) -> dict[str, tuple[int, int, int, int]]:
    """Define las cajas de los 3 pósters recortados en coordenadas del pliego 8770 × 7368."""
    W, H = calib["sheet_size"]
    # 1) Recuadro completo Islas Galápagos (con marco graduado limpio)
    gx0, gy0, gx1, gy1 = bbox_de_poly(calib["gal"]["outer_poly_px"], pad=24, W=W, H=H)

    # Funciones inversas lon/lat -> px para el recuadro de Galápagos
    cg = np.asarray(calib["gal"]["coef_xy_to_lonlat"])
    M = cg[:2, :].T  # (2,2): [dx_lon, dy_lon; dx_lat, dy_lat]
    M_inv = np.linalg.inv(M)

    def ll_to_px_gal(lon: float, lat: float) -> tuple[int, int]:
        v = M_inv @ (np.array([lon, lat]) - cg[2, :])
        return int(round(v[0])), int(round(v[1]))

    # 2) Corazón volcánico Isabela & Fernandina (Fernandina, Wolf, Darwin, Alcedo, Sierra Negra, Cerro Azul)
    #    Encuadre vertical espectacular (~-91.85..-90.65, -1.15..+0.25)
    ix0, iy0 = ll_to_px_gal(-91.88, 0.28)
    ix1, iy1 = ll_to_px_gal(-90.60, -1.20)

    # 3) Plataforma central y montes submarinos (Santiago, Santa Cruz, Baltra, Santa Fe, Floreana, San Cristóbal)
    #    Encuadre horizontal (~-91.02..-89.10, -1.48..+0.02)
    cx0, cy0 = ll_to_px_gal(-91.02, 0.02)
    cx1, cy1 = ll_to_px_gal(-89.12, -1.46)

    return {
        "solo_galapagos": (gx0, gy0, gx1, gy1),
        "isabela_fernandina": (ix0, iy0, ix1, iy1),
        "centro_plataforma": (cx0, cy0, cx1, cy1),
    }


def guardar_vista_max(arr_f32: np.ndarray, ruta: Path, max_side: int = 2000) -> None:
    u8 = r48.float_a_u8_con_dither(arr_f32, seed=2026)
    im = Image.fromarray(u8, mode="RGB")
    w, h = im.size
    if max(w, h) > max_side:
        s = max_side / max(w, h)
        im = im.resize((int(round(w * s)), int(round(h * s))), Image.Resampling.LANCZOS)
    im.save(str(ruta), optimize=True)


def pies_ingles(paleta_id: str, sub_extra: str = "") -> tuple[str, str]:
    sub = PALETAS[paleta_id]["titulo"]
    if sub_extra:
        sub = f"{sub_extra} · {sub}"
    l1 = f"ART GALÁPAGOS  ·  Río Mira – Islas Galápagos (N.A-17, 1:1,000,000)  ·  {sub}"
    l2 = "AGS rev. 1948 (© 1949), UWM Libraries (id/5009, am002101)  ·  3D Relief: Copernicus GLO-30 · GMRT · GEBCO 2026  ·  SOS Galápagos · USFQ"
    return l1, l2


def etapa_avances() -> None:
    """Genera las 4 vistas ≤2000 px, comparativa, 3 pósters cortados y 3 recortes 100%/300%."""
    print("=== ETAPA 3: VISTAS PREVIAS, PÓSTERS CORTADOS Y AUDITORÍA 100 % / 300 % ===")
    calib = json.loads(CALIB_JSON.read_text(encoding="utf-8"))
    recortes = obtener_recortes(calib)
    f_lbl = ImageFont.truetype(str(FONT_SERIF_SEMI), 34)
    f_sub = ImageFont.truetype(str(FONT_SANS_LIGHT), 20)

    vistas_2x2 = []
    hoja_01_cache = None
    hoja_02_cache = None

    for pid in PALETAS:
        print(f"  Renderizando coloración: {pid}...")
        hoja = renderizar_hoja_color(pid)
        l1, l2 = pies_ingles(pid)
        # Vista con pie editorial inglés (proporción A1 horizontal ~2000×1412)
        lam, _ = componer_lamina_ingles(hoja, 2000, 1412, l1, l2, bg_rgb=PALETAS[pid]["bg"])
        # Sobreescribir texto con fuente legible en 2000 px
        out_png = AVANCES / f"{pid}.png"
        guardar_vista_max(lam, out_png, max_side=2000)
        vistas_2x2.append((PALETAS[pid]["corto"], out_png))

        if pid == "01-fiel-1949-relieve3d":
            # Guardar copias temporales uint8 de 01 y 02 para los recortes de auditoría y pósters
            hoja_01_cache = r48.float_a_u8_con_dither(hoja, seed=101)
            Image.fromarray(hoja_01_cache).save(str(TRABAJO / "tmp_01.png"))
        elif pid == "02-muirway-azul-profundo":
            hoja_02_cache = r48.float_a_u8_con_dither(hoja, seed=102)
            Image.fromarray(hoja_02_cache).save(str(TRABAJO / "tmp_02.png"))

    # ── Hoja comparativa 2×2 de las 4 coloraciones (≤ 2000 px) ────────────────
    print("  Generando 00-comparativa-4-coloraciones.png...")
    tw, th = 960, 678
    pad = 26
    hdr = 86
    comp = Image.new("RGB", (tw * 2 + pad * 3, th * 2 + pad * 3 + hdr), (246, 243, 236))
    dc = ImageDraw.Draw(comp)
    dc.text((pad, 20), "ART GALÁPAGOS  ·  AGS N.A-17 (1948 / © 1949) — 3D Relief Colorways Comparison", font=f_lbl, fill=INK_PRIMARY)
    dc.text((pad, 58), "Exaggerated horizon-shadowed 3D relief (Copernicus GLO-30 · GMRT · GEBCO 2026) over restored lithographic scan", font=f_sub, fill=INK_SECONDARY)
    positions = [(pad, hdr + pad), (pad * 2 + tw, hdr + pad), (pad, hdr + pad * 2 + th), (pad * 2 + tw, hdr + pad * 2 + th)]
    for (lbl, pth), (px, py) in zip(vistas_2x2, positions):
        im = Image.open(str(pth)).resize((tw, th), Image.Resampling.LANCZOS)
        comp.paste(im, (px, py))
        dc.rectangle([px, py, px + tw - 1, py + th - 1], outline=RULE_COLOR, width=1)
        # Pequeña etiqueta elegante arriba a la izquierda sobre pastilla translúcida
        bw = int(dc.textlength(lbl, font=f_sub)) + 20
        dc.rectangle([px + 12, py + 12, px + 12 + bw, py + 42], fill=(250, 246, 237))
        dc.text((px + 22, py + 15), lbl, font=f_sub, fill=INK_PRIMARY)
    comp.save(str(AVANCES / "00-comparativa-4-coloraciones.png"), optimize=True)

    # ── 3 pósters cortados (≤ 2000 px) ─────────────────────────────────────────
    hoja02 = hoja_02_cache.astype(np.float32) / 255.0

    # 05: Solo Galápagos (Muir Way Azul Profundo, A2 vertical)
    x0, y0, x1, y1 = recortes["solo_galapagos"]
    l1, l2 = pies_ingles("02-muirway-azul-profundo", "Galápagos Archipelago")
    p05, _ = componer_lamina_ingles(hoja02[y0:y1, x0:x1], 1414, 2000, l1, l2, bg_rgb=PALETAS["02-muirway-azul-profundo"]["bg"])
    guardar_vista_max(p05, AVANCES / "05-poster-solo-galapagos-muirway.png", max_side=2000)

    # 06: Isabela & Fernandina 3D (Muir Way, vertical)
    x0, y0, x1, y1 = recortes["isabela_fernandina"]
    l1, l2 = pies_ingles("02-muirway-azul-profundo", "Isabela & Fernandina Volcanoes")
    p06, _ = componer_lamina_ingles(hoja02[y0:y1, x0:x1], 1414, 2000, l1, l2, bg_rgb=PALETAS["02-muirway-azul-profundo"]["bg"])
    guardar_vista_max(p06, AVANCES / "06-poster-isabela-fernandina-3d.png", max_side=2000)

    # 07: Central Platform & Seamounts 3D (Muir Way, horizontal)
    x0, y0, x1, y1 = recortes["centro_plataforma"]
    l1, l2 = pies_ingles("02-muirway-azul-profundo", "Central Platform & Seamounts")
    p07, _ = componer_lamina_ingles(hoja02[y0:y1, x0:x1], 2000, 1414, l1, l2, bg_rgb=PALETAS["02-muirway-azul-profundo"]["bg"])
    guardar_vista_max(p07, AVANCES / "07-poster-centro-plataforma-3d.png", max_side=2000)

    # ── 3 recortes de auditoría 100 % y 300 % (comparando 01-fiel vs 02-muirway) ─
    print("  Generando 3 recortes de auditoría 100 % / 300 %...")
    h01 = hoja_01_cache
    h02 = hoja_02_cache
    orig = obtener_pliego_limpio()
    f_at = ImageFont.truetype(str(FONT_SANS_BOOK), 22)
    f_as = ImageFont.truetype(str(FONT_SANS_BOOK), 16)

    zonas_aud = [
        ("auditoria-100-300-isabela.png", "Isabela & Fernandina — Volcán Wolf / Bolívar Strait (3D shadow, micro-texture, ink)", (1520, 2900), (0.50, 0.50)),
        ("auditoria-100-300-costa-sondajes.png", "Coastline transition, soundings, decimals & ocean texture (zero halo / zero banding)", (2880, 3260), (0.48, 0.45)),
        ("auditoria-100-300-darwin-wolf-borde.png", "Darwin & Wolf islands + NW tick-mark neatline border (zero color bleed)", (635, 960), (0.38, 0.40)),
    ]
    cw, ch = 420, 420
    zw, zh = 140, 140
    for fname, title, (ax0, ay0), (zcx, zcy) in zonas_aud:
        cols = [
            ("Restored 1949 (Flat)", orig),
            ("01 · Original 1949 3D", h01),
            ("02 · Deep Pacific 3D", h02),
        ]
        pad_x = 18
        sheet = Image.new("RGB", (cw * 3 + pad_x * 4, ch * 2 + 150), (245, 241, 233))
        ds = ImageDraw.Draw(sheet)
        ds.text((pad_x, 16), f"Audit 1:1 native pixels — {title}", font=f_at, fill=INK_PRIMARY)
        zx = ax0 + int(round(cw * zcx)) - zw // 2
        zy = ay0 + int(round(ch * zcy)) - zh // 2
        for i, (clbl, arr) in enumerate(cols):
            ds.text((pad_x + i * (cw + pad_x), 54), f"{clbl} · 100 %", font=f_as, fill=INK_SECONDARY)
            ds.text((pad_x + i * (cw + pad_x), 80 + ch + 14), f"{clbl} · 300 %", font=f_as, fill=INK_SECONDARY)
            c100 = Image.fromarray(arr[ay0 : ay0 + ch, ax0 : ax0 + cw])
            c300 = Image.fromarray(arr[zy : zy + zh, zx : zx + zw]).resize((cw, ch), Image.Resampling.NEAREST)
            sheet.paste(c100, (pad_x + i * (cw + pad_x), 80))
            sheet.paste(c300, (pad_x + i * (cw + pad_x), 80 + ch + 40))
        sheet.save(str(AVANCES / fname), optimize=True)

    print("  OK avances completos en:", AVANCES)


def guardar_tiff_8bits_compacto(arr_u8: np.ndarray, ruta: Path) -> None:
    """TIFF RGB 8 bits 100 % sin pérdida (Deflate/zlib + predictor horizontal, 300 ppp, sRGB ICC).
    Mucho más compacto que LZW sin predictor y compatible con cualquier imprenta o Photoshop."""
    import tifffile
    extratags = [(34675, 7, len(SRGB_BYTES), SRGB_BYTES, False)]
    tifffile.imwrite(
        str(ruta),
        arr_u8,
        photometric="rgb",
        compression="zlib",
        compressionargs={"level": 6},
        resolution=(300.0, 300.0),
        resolutionunit="INCH",
        extratags=extratags,
        predictor=True,
    )


def exportar_juego_impresion(
    arte_f32: np.ndarray,
    out_dir: Path,
    pieza: str,
    size_key: str,
    w_mm: int,
    h_mm: int,
    pw: int,
    ph: int,
    linea1: str,
    linea2: str,
    bg_rgb: tuple[int, int, int],
    guardar_16bit: bool = False,
) -> dict:
    """Exporta TIFF sin pérdida (+ opcional 16 bits) + JPEG q96 4:4:4 baseline + PDF sin recomprimir."""
    out_dir.mkdir(parents=True, exist_ok=True)
    lam_f32, meta = componer_lamina_ingles(
        arte_f32, pw, ph, linea1, linea2, bg_rgb=bg_rgb, aplicar_micro_enfoque=True
    )
    ruta_tif8 = out_dir / f"{pieza}_{size_key}_300ppp.tif"
    ruta_jpg = out_dir / f"{pieza}_{size_key}_300ppp.jpg"
    ruta_pdf = out_dir / f"{pieza}_{size_key}.pdf"

    info = {**meta, "size": size_key, "mm": f"{w_mm}×{h_mm}", "px": f"{pw}×{ph}"}
    if guardar_16bit:
        ruta_tif16 = out_dir / f"{pieza}_{size_key}_300ppp_16bits.tif"
        r48.guardar_tiff_16bits(lam_f32, ruta_tif16)
        info["tif16_mb"] = round(ruta_tif16.stat().st_size / 1e6, 1)

    lam_u8 = r48.float_a_u8_con_dither(lam_f32, seed=1949 + pw + ph)
    guardar_tiff_8bits_compacto(lam_u8, ruta_tif8)
    r48.guardar_jpeg_desde_tiff(ruta_tif8, ruta_jpg, quality=96)
    r48.envolver_jpeg_en_pdf_sin_recompresion(ruta_jpg, ruta_pdf, w_mm, h_mm)

    info["tif_mb"] = round(ruta_tif8.stat().st_size / 1e6, 1)
    info["jpg_mb"] = round(ruta_jpg.stat().st_size / 1e6, 1)
    info["pdf_mb"] = round(ruta_pdf.stat().st_size / 1e6, 1)
    print(
        f"    ✓ {pieza} {size_key}: {info['real_native_dpi']} ppp nativos | "
        f"TIF {info['tif_mb']} MB · JPG {info['jpg_mb']} MB · PDF {info['pdf_mb']} MB"
        + (f" · TIF16 {info['tif16_mb']} MB" if guardar_16bit else "")
    )
    return info


def etapa_posters() -> None:
    """Genera los 3 pósters cortados (≤2000 px, inglés) y las 3 auditorías 100 % / 300 %
    reutilizando trabajo/tmp_01.png, trabajo/tmp_02.png y trabajo/pliego_1949_clean.png."""
    print("=== ETAPA 3B: PÓSTERS CORTADOS Y AUDITORÍA 100 % / 300 % (DESDE CACHÉ) ===")
    calib = json.loads(CALIB_JSON.read_text(encoding="utf-8"))
    recortes = obtener_recortes(calib)

    h01 = np.asarray(Image.open(str(TRABAJO / "tmp_01.png")).convert("RGB"))
    h02 = np.asarray(Image.open(str(TRABAJO / "tmp_02.png")).convert("RGB"))
    orig = obtener_pliego_limpio()
    hoja02 = h02.astype(np.float32) / 255.0

    # 05: Solo Galápagos (Muir Way Azul Profundo, A2 vertical)
    x0, y0, x1, y1 = recortes["solo_galapagos"]
    print(f"  05 solo_galapagos: bbox=({x0},{y0})-({x1},{y1}) → {x1-x0}×{y1-y0} px")
    l1, l2 = pies_ingles("02-muirway-azul-profundo", "Galápagos Archipelago")
    p05, m05 = componer_lamina_ingles(hoja02[y0:y1, x0:x1], 1414, 2000, l1, l2, bg_rgb=PALETAS["02-muirway-azul-profundo"]["bg"])
    guardar_vista_max(p05, AVANCES / "05-poster-solo-galapagos-muirway.png", max_side=2000)

    # 06: Isabela & Fernandina 3D (Muir Way, vertical)
    x0, y0, x1, y1 = recortes["isabela_fernandina"]
    print(f"  06 isabela_fernandina: bbox=({x0},{y0})-({x1},{y1}) → {x1-x0}×{y1-y0} px")
    l1, l2 = pies_ingles("02-muirway-azul-profundo", "Isabela & Fernandina Volcanoes")
    p06, m06 = componer_lamina_ingles(hoja02[y0:y1, x0:x1], 1414, 2000, l1, l2, bg_rgb=PALETAS["02-muirway-azul-profundo"]["bg"])
    guardar_vista_max(p06, AVANCES / "06-poster-isabela-fernandina-3d.png", max_side=2000)

    # 07: Central Platform & Seamounts 3D (Muir Way, horizontal)
    x0, y0, x1, y1 = recortes["centro_plataforma"]
    print(f"  07 centro_plataforma: bbox=({x0},{y0})-({x1},{y1}) → {x1-x0}×{y1-y0} px")
    l1, l2 = pies_ingles("02-muirway-azul-profundo", "Central Platform & Seamounts")
    p07, m07 = componer_lamina_ingles(hoja02[y0:y1, x0:x1], 2000, 1414, l1, l2, bg_rgb=PALETAS["02-muirway-azul-profundo"]["bg"])
    guardar_vista_max(p07, AVANCES / "07-poster-centro-plataforma-3d.png", max_side=2000)

    # 3 recortes de auditoría 100 % y 300 % (píxeles nativos 1:1 del pliego 8770 × 7368)
    print("  Generando 3 recortes de auditoría 100 % / 300 %...")
    f_at = ImageFont.truetype(str(FONT_SANS_BOOK), 22)
    f_as = ImageFont.truetype(str(FONT_SANS_BOOK), 16)
    zonas_aud = [
        ("auditoria-100-300-isabela.png", "Isabela & Fernandina — Volcán Wolf / Bolívar Strait (3D shadow, micro-texture, ink)", (1520, 2900), (0.50, 0.50)),
        ("auditoria-100-300-costa-sondajes.png", "Coastline transition, soundings, decimals & ocean texture (zero halo / zero banding)", (2880, 3260), (0.48, 0.45)),
        ("auditoria-100-300-darwin-wolf-borde.png", "Darwin & Wolf islands + NW tick-mark neatline border (zero color bleed)", (635, 960), (0.38, 0.40)),
    ]
    cw, ch = 420, 420
    zw, zh = 140, 140
    for fname, title, (ax0, ay0), (zcx, zcy) in zonas_aud:
        cols = [
            ("Restored 1949 (Flat)", orig),
            ("01 · Original 1949 3D", h01),
            ("02 · Deep Pacific 3D", h02),
        ]
        pad_x = 18
        sheet = Image.new("RGB", (cw * 3 + pad_x * 4, ch * 2 + 150), (245, 241, 233))
        ds = ImageDraw.Draw(sheet)
        ds.text((pad_x, 16), f"Audit 1:1 native pixels — {title}", font=f_at, fill=INK_PRIMARY)
        zx = ax0 + int(round(cw * zcx)) - zw // 2
        zy = ay0 + int(round(ch * zcy)) - zh // 2
        for i, (clbl, arr) in enumerate(cols):
            ds.text((pad_x + i * (cw + pad_x), 54), f"{clbl} · 100 %", font=f_as, fill=INK_SECONDARY)
            ds.text((pad_x + i * (cw + pad_x), 80 + ch + 14), f"{clbl} · 300 %", font=f_as, fill=INK_SECONDARY)
            c100 = Image.fromarray(arr[ay0 : ay0 + ch, ax0 : ax0 + cw])
            c300 = Image.fromarray(arr[zy : zy + zh, zx : zx + zw]).resize((cw, ch), Image.Resampling.NEAREST)
            sheet.paste(c100, (pad_x + i * (cw + pad_x), 80))
            sheet.paste(c300, (pad_x + i * (cw + pad_x), 80 + ch + 40))
        sheet.save(str(AVANCES / fname), optimize=True)
    print("  OK pósters cortados y 3 auditorías guardadas.")


def etapa_imprimir() -> None:
    """Exporta todos los juegos A0/A1/A2 y pósters cortados cuidando el espacio en disco."""
    import shutil
    print("=== ETAPA 4: EXPORTACIONES DE IMPRESIÓN (300 ppp, sRGB, TIFF + JPG + PDF) ===")
    calib = json.loads(CALIB_JSON.read_text(encoding="utf-8"))
    recortes = obtener_recortes(calib)
    manifiesto = {}

    free_gb = shutil.disk_usage("/").free / (1024 ** 3)
    print(f"  Espacio libre inicial: {free_gb:.1f} GiB")

    plan = [
        ("01-fiel-1949-relieve3d", ["A0", "A1", "A2"], True),
        ("02-muirway-azul-profundo", ["A0", "A1", "A2"], False),
        ("03-sepia-atlas-dorado", ["A1", "A2"], False),
        ("04-esmeralda-pacifico", ["A1", "A2"], False),
    ]
    for pid, sizes, do_16 in plan:
        free_now = shutil.disk_usage("/").free / (1024 ** 3)
        print(f"  Renderizando e imprimiendo {pid} ({', '.join(sizes)}) · libre={free_now:.1f} GiB...")
        # Reutilizar caché uint8 en memoria si existe (ahorra recalcular 01 y 02!)
        cache_p = TRABAJO / ("tmp_01.png" if pid == "01-fiel-1949-relieve3d" else "tmp_02.png" if pid == "02-muirway-azul-profundo" else "__none__")
        if cache_p.exists():
            print(f"    (cargando desde {cache_p.name} para ahorrar CPU)")
            hoja = np.asarray(Image.open(str(cache_p)).convert("RGB"), dtype=np.float32) / 255.0
        else:
            hoja = renderizar_hoja_color(pid)
        l1, l2 = pies_ingles(pid)
        out_dir = IMPRESION / pid
        manifiesto[pid] = []
        for sk in sizes:
            w_mm, h_mm, pw, ph = SIZES_LANDSCAPE[sk]
            pieza = f"ags1948_3d_{pid.split('-', 1)[1].replace('-', '_')}"
            allow_16 = bool(do_16 and sk == "A0" and (shutil.disk_usage("/").free / (1024 ** 3)) >= 20.0)
            if do_16 and sk == "A0" and not allow_16:
                print("    (omitiendo máster 16 bits extra porque disco libre < 20 GiB)")
            manifiesto[pid].append(
                exportar_juego_impresion(
                    hoja, out_dir, pieza, sk, w_mm, h_mm, pw, ph, l1, l2,
                    bg_rgb=PALETAS[pid]["bg"],
                    guardar_16bit=allow_16,
                )
            )

        # Aprovechar `02-muirway-azul-profundo` ya en memoria para exportar pósters cortados!
        if pid == "02-muirway-azul-profundo":
            pdir = IMPRESION / "posters-cortados"
            manifiesto["posters_cortados"] = []
            # 1) Solo Galápagos A2 vertical (Muir Way)
            x0, y0, x1, y1 = recortes["solo_galapagos"]
            lp1, lp2 = pies_ingles(pid, "Galápagos Archipelago")
            w_mm, h_mm, pw, ph = SIZES_PORTRAIT["A2"]
            manifiesto["posters_cortados"].append(
                exportar_juego_impresion(
                    hoja[y0:y1, x0:x1], pdir, "ags1948_3d_solo_galapagos_muirway", "A2",
                    w_mm, h_mm, pw, ph, lp1, lp2, bg_rgb=PALETAS[pid]["bg"],
                )
            )
            # 2) Isabela & Fernandina A2 vertical (Muir Way)
            x0, y0, x1, y1 = recortes["isabela_fernandina"]
            lp1, lp2 = pies_ingles(pid, "Isabela & Fernandina Volcanoes")
            manifiesto["posters_cortados"].append(
                exportar_juego_impresion(
                    hoja[y0:y1, x0:x1], pdir, "ags1948_3d_isabela_fernandina_muirway", "A2",
                    w_mm, h_mm, pw, ph, lp1, lp2, bg_rgb=PALETAS[pid]["bg"],
                )
            )

    # Limpiar cachés temporales pesados (tmp_01.png, tmp_02.png) tras exportar
    for tp in (TRABAJO / "tmp_01.png", TRABAJO / "tmp_02.png"):
        if tp.exists():
            tp.unlink()
            print(f"  Limpiado caché temporal: {tp.name}")

    (TRABAJO / "manifiesto_impresion.json").write_text(json.dumps(manifiesto, indent=2, ensure_ascii=False))
    print("  OK manifiesto_impresion.json escrito.")


def main() -> None:
    asegurar_dirs()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "todo"
    if cmd in ("calibrar", "todo"):
        etapa_calibrar()
    if cmd in ("relieve", "todo"):
        etapa_relieve()
    if cmd in ("avances", "todo"):
        etapa_avances()
    if cmd == "posters":
        etapa_posters()
    if cmd in ("imprimir", "todo"):
        etapa_imprimir()


if __name__ == "__main__":
    main()
