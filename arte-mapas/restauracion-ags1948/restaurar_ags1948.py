#!/usr/bin/env python3
# SOS Galápagos · Universidad San Francisco de Quito (USFQ) · Julián Maya <jamaya@usfq.edu.ec>
# Restauración archivística para impresión de gran formato (colección «Art Galápagos»).
"""
Restaura la hoja histórica de la American Geographical Society (AGS):
  South America 1:1,000,000 · Sheet N.A-17 · Río Mira – Islas Galápagos
  Edición provisional 1927, revisada oct. 1948 (© 1949)
  Fuente: AGS Library, UWM Libraries, id/5009 (am002101), maestro JP2 8880 × 7470 px.

Salidas en $ENTREGAS/restauracion-ags1948/:
  - hoja-completa/: A0, A1 y A2 horizontal (TIFF 8 bits, JPEG q96 4:4:4 baseline, PDF sin recomprimir)
                    + máster A0 en TIFF 16 bits RGB.
  - avances/: comparativa original vs restaurado, lámina completa, encuadre solo Galápagos
              y 3 láminas de auditoría al 100 % y 300 % (original | bicúbico | restaurado).
"""

from __future__ import annotations

import io
import math
import os
import subprocess
import sys
import zlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageCms, ImageDraw, ImageFilter, ImageFont
from scipy.ndimage import binary_dilation, gaussian_filter, median_filter
import tifffile

Image.MAX_IMAGE_PIXELS = None

# ── Rutas ──────────────────────────────────────────────────────────────────────
BASE = Path(os.environ.get("ENTREGAS", "entregas") + "/restauracion-ags1948")
TRABAJO = BASE / "trabajo"
OUT_HOJA = BASE / "hoja-completa"
OUT_AVANCES = BASE / "avances"
FUENTE_JP2 = TRABAJO / "agdm_5009.jp2"
EMBLEMA_SVG = Path(os.environ.get("ENTREGAS", "entregas") + "/carta-galapagos/emblema-art-galapagos.svg")
RSVG_CONVERT = "/opt/homebrew/bin/rsvg-convert"
FUENTES_DIR = Path(os.environ.get("GEODATOS_DESCARGAS", "geodatos/descargas") + "/arte/fuentes")

FONT_SERIF_SEMI = FUENTES_DIR / "CormorantGaramond-SemiBold.ttf"
FONT_SERIF_REG = FUENTES_DIR / "CormorantGaramond-Regular.ttf"
FONT_SANS_LIGHT = FUENTES_DIR / "Jost-300-Light.ttf"
FONT_SANS_BOOK = FUENTES_DIR / "Jost-400-Book.ttf"

# Perfil sRGB estándar en bytes (incrustado en TIFF, JPEG y PDF)
SRGB_PROFILE = ImageCms.createProfile("sRGB")
SRGB_BYTES = ImageCms.ImageCmsProfile(SRGB_PROFILE).tobytes()

# Tamaños de la serie A horizontal a 300 ppp exactos (mm -> px)
TAMANOS = [
    ("A0", 1189, 841, 14043, 9933),
    ("A1", 841, 594, 9933, 7016),
    ("A2", 594, 420, 7016, 4961),
]

PIEZA = "ags1948_hoja_completa"

# Color de fondo de la lámina (papel algodón cálido sutilmente más claro que el pliego de 1949)
COLOR_MARCO_PAGINA = (250, 246, 237)   # #FAF6ED
COLOR_FILETE = (206, 196, 178)         # #CEC4B2 (borde finísimo del pliego histórico)
COLOR_TINTA_PIE = (42, 38, 33)         # #2A2621
COLOR_TINTA_SEC = (92, 84, 73)         # #5C5449


def asegurar_dirs() -> None:
    OUT_HOJA.mkdir(parents=True, exist_ok=True)
    OUT_AVANCES.mkdir(parents=True, exist_ok=True)
    TRABAJO.mkdir(parents=True, exist_ok=True)


# ── 1. Corrección de franjas verticales de calibración CCD del escáner ─────────
def corregir_franjas_ccd(arr: np.ndarray) -> tuple[np.ndarray, list[dict]]:
    """
    Corrige exclusivamente las franjas verticales de 1-5 px causadas por polvo en la
    barra de referencia blanca del escáner de rodillo (ganancia multiplicativa fija
    por columna y canal). Solo se aplica cuando la anomalía coincide en signo y
    magnitud en el margen superior blanco, el margen inferior blanco y la franja del
    océano — garantizando que no se altera ningún rasgo cartográfico.
    """
    h, w, _ = arr.shape
    top_m = np.median(arr[25:80, :, :], axis=0)
    bot_m = np.median(arr[7250:7420, :, :], axis=0)
    oc_m = np.median(arr[600:950, :, :], axis=0)

    def dev_ratio(prof: np.ndarray) -> np.ndarray:
        base = median_filter(prof, size=(31, 1), mode="nearest")
        return (prof - base) / np.maximum(base, 1.0)

    rt, rb, ro = dev_ratio(top_m), dev_ratio(bot_m), dev_ratio(oc_m)
    out = arr.copy()
    registro = []

    for x in range(120, w - 120):
        for c in range(3):
            vt, vb, vo = float(rt[x, c]), float(rb[x, c]), float(ro[x, c])
            # Deben coincidir los 3 tramos en signo y magnitud (> 1.1 % en al menos dos)
            if (
                abs(vt) > 0.011
                and abs(vb) > 0.011
                and abs(vo) > 0.009
                and np.sign(vt) == np.sign(vb) == np.sign(vo)
                and max(abs(vt), abs(vb), abs(vo)) - min(abs(vt), abs(vb), abs(vo)) < 0.045
            ):
                r_med = float(np.median([vt, vb, vo]))
                factor = 1.0 / (1.0 + r_med)
                out[:, x, c] *= factor
                registro.append({"x": x, "canal": "RGB"[c], "pct": round(r_med * 100.0, 2)})

    return np.clip(out, 0.0, 255.0), registro


# ── 2. Limpieza selectiva de sellos y anotaciones en márgenes exteriores ───────
def _parche_papel_real(
    arr: np.ndarray,
    x0: int,
    y0: int,
    x1: int,
    y1: int,
    src_box: tuple[int, int, int, int],
    rng: np.random.Generator,
) -> np.ndarray:
    """
    Construye un parche del tamaño (y1-y0, x1-x0, 3) usando grano real de papel
    de una zona limpia cercana (src_box), igualando su tono medio/suave a la zona
    destino para evitar cualquier escalón de brillo o textura plástica.
    """
    h_t, w_t = y1 - y0, x1 - x0
    sx0, sy0, sx1, sy1 = src_box
    src = arr[sy0:sy1, sx0:sx1].copy()
    sh, sw, _ = src.shape

    # Extrae solo la microtextura de alta frecuencia del papel real
    src_low = gaussian_filter(src, sigma=(14.0, 14.0, 0.0))
    grain = np.clip(src - src_low, -6.5, 6.5)

    # Recorta / tesela con desplazamiento aleatorio suave (con espejo para evitar costuras)
    tiled = np.concatenate([grain, grain[:, ::-1, :]], axis=1)
    tiled = np.concatenate([tiled, tiled[::-1, :, :]], axis=0)
    th, tw, _ = tiled.shape
    reps_y = math.ceil((h_t + 64) / th)
    reps_x = math.ceil((w_t + 64) / tw)
    big = np.tile(tiled, (reps_y, reps_x, 1))
    oy = int(rng.integers(0, max(1, big.shape[0] - h_t)))
    ox = int(rng.integers(0, max(1, big.shape[1] - w_t)))
    patch_grain = big[oy : oy + h_t, ox : ox + w_t]

    # Tono base local interpolado con los píxeles limpios del entorno inmediato
    return patch_grain


def limpiar_marca_en_roi(
    arr: np.ndarray,
    roi: tuple[int, int, int, int],
    src_box: tuple[int, int, int, int],
    modo: str,
    rng: np.random.Generator,
    dil_px: int = 4,
    feather_sigma: float = 2.6,
    umbral: float = 16.0,
) -> int:
    """
    Detecta tinta de sello o lápiz dentro de `roi` (solo márgenes blancos exteriores),
    la dilata ligeramente con borde difuminado y la sustituye por tono local del papel
    limpio + microtextura real de papel de `src_box`.
    """
    x0, y0, x1, y1 = roi
    sub = arr[y0:y1, x0:x1]
    h_t, w_t, _ = sub.shape

    # Papel local de referencia: percentil 82 por canal (evita contaminar con tinta oscura)
    p_ref = np.percentile(sub.reshape(-1, 3), 82, axis=0)
    lum_ref = float(p_ref.mean())
    lum = sub.mean(axis=2)

    if modo == "oscuro":
        # Sellos grises/negros y lápiz grafito
        dist_rgb = np.linalg.norm(sub - p_ref, axis=2)
        mask = (lum < lum_ref - umbral * 0.75) | (dist_rgb > umbral * 1.15)
    elif modo == "rojo":
        # Lápiz rojo ("AGS 1948")
        r_ex = (sub[:, :, 0] - sub[:, :, 1]) - (p_ref[0] - p_ref[1])
        dist_rgb = np.linalg.norm(sub - p_ref, axis=2)
        mask = (r_ex > 10.0) | (dist_rgb > umbral)
    elif modo == "verde":
        # Subrayado lápiz verde bajo "1948"
        g_ex = (sub[:, :, 1] - sub[:, :, 0]) - (p_ref[1] - p_ref[0])
        mask = (g_ex > 7.0) | (lum < lum_ref - 14.0)
    elif modo == "todo":
        dist_rgb = np.linalg.norm(sub - p_ref, axis=2)
        mask = dist_rgb > umbral
    else:
        raise ValueError(f"Modo desconocido: {modo}")

    px_detectados = int(mask.sum())
    if px_detectados == 0:
        return 0

    # Dilata ligeramente para cubrir halos tenues del sello/lápiz
    struct = np.ones((dil_px * 2 + 1, dil_px * 2 + 1), dtype=bool)
    mask_dil = binary_dilation(mask, structure=struct)

    # Ajusta un fondo muy suave a partir de los píxeles limpios (fuera de mask_dil)
    clean_w = (~mask_dil).astype(np.float32)
    # Convolución normalizada para interpolar suavemente el tono real del papel bajo el sello
    sigma_bg = 38.0
    bg = np.empty_like(sub)
    w_blur = gaussian_filter(clean_w, sigma=sigma_bg, mode="nearest")
    for c in range(3):
        num = gaussian_filter(sub[:, :, c] * clean_w, sigma=sigma_bg, mode="nearest")
        bg[:, :, c] = np.where(w_blur > 0.02, num / np.maximum(w_blur, 1e-4), p_ref[c])

    # Suma el grano real del papel de 1949 muestreado del margen vecino limpio
    grain = _parche_papel_real(arr, x0, y0, x1, y1, src_box, rng)
    reparado = np.clip(bg + grain * 0.92, 0.0, 255.0)

    # Mezcla suave con feathering gaussiano
    alpha = gaussian_filter(mask_dil.astype(np.float32), sigma=feather_sigma)
    # Garantiza cobertura completa en el núcleo del trazo
    alpha = np.clip(np.maximum(alpha, mask.astype(np.float32)), 0.0, 1.0)[..., None]

    arr[y0:y1, x0:x1] = sub * (1.0 - alpha) + reparado * alpha
    return px_detectados


def quitar_sellos_y_motas_margen(arr: np.ndarray) -> dict[str, int]:
    """
    Limpia sellos de archivo, marcas de lápiz y motas aisladas en los márgenes
    exteriores blancos. NUNCA toca el interior del marco del mapa ni ningún texto impreso.
    """
    rng = np.random.default_rng(19481949)
    stats: dict[str, int] = {}

    # Coordenadas verificadas sobre el maestro JP2 crudo (8880 × 7470 px)
    # Todos los src_box están verificados como papel en blanco puro (sin texto ni bordes)
    rois = [
        # (nombre, roi(x0,y0,x1,y1), parche_limpio(sx0,sy0,sx1,sy1), modo, dil, sigma, umbral)
        ("RECEIVED_NOV_1949", (485, 50, 1405, 252), (1600, 50, 2400, 250), "oscuro", 5, 2.8, 16.0),
        ("MAP_ROOM_COPY", (2035, 6090, 3235, 6450), (2200, 5940, 3100, 6080), "oscuro", 5, 2.8, 14.0),
        ("SCAN_AM002101_050b", (25, 7215, 2060, 7440), (2150, 7220, 3100, 7420), "oscuro", 5, 2.8, 14.0),
        ("AGS_1948_rojo", (8040, 7058, 8590, 7225), (6700, 7240, 7450, 7415), "rojo", 5, 2.8, 15.0),
        ("NA_17_lapiz", (8395, 7245, 8750, 7435), (6700, 7240, 7450, 7415), "oscuro", 4, 2.4, 14.0),
        ("H_lapiz_izquierda", (275, 5930, 355, 6050), (140, 6050, 340, 6250), "oscuro", 4, 2.2, 13.0),
        ("Subrayado_verde_1948", (8290, 5935, 8395, 5970), (8420, 5940, 8720, 6050), "verde", 4, 2.2, 12.0),
    ]
    for nombre, roi, src_box, modo, dil, sig, umb in rois:
        sx0, sy0, sx1, sy1 = src_box
        src_lum = arr[sy0:sy1, sx0:sx1].mean(axis=2)
        if np.percentile(src_lum, 2) < 215.0:
            raise RuntimeError(f"src_box contaminado para {nombre}: p2={np.percentile(src_lum, 2):.1f}")
        stats[nombre] = limpiar_marca_en_roi(arr, roi, src_box, modo, rng, dil, sig, umb)

    # Motas diminutas aisladas en bandas puramente vacías del margen superior e inferior
    # (excluyendo el título, subtítulos, créditos y leyendas)
    bandas_vacias = [
        (1450, 45, 3100, 340),
        (5800, 45, 7100, 340),
        (7800, 45, 8820, 210),
        (2060, 7240, 3500, 7420),
        (5350, 7240, 7600, 7420),
    ]
    motas_tot = 0
    for (x0, y0, x1, y1) in bandas_vacias:
        sub = arr[y0:y1, x0:x1]
        p_med = np.median(sub.reshape(-1, 3), axis=0)
        dist = np.linalg.norm(sub - p_med, axis=2)
        m = dist > 26.0
        # Solo motas realmente pequeñas (no líneas)
        if 0 < m.sum() < 400:
            m_d = binary_dilation(m, structure=np.ones((5, 5), dtype=bool))
            alpha = gaussian_filter(m_d.astype(np.float32), sigma=1.6)[..., None]
            bg = median_filter(sub, size=(9, 9, 1), mode="nearest")
            arr[y0:y1, x0:x1] = sub * (1.0 - alpha) + bg * alpha
            motas_tot += int(m.sum())
    stats["motas_margen_vacio"] = motas_tot
    return stats


# ── 3. Medición y enderezado (deskew) de precisión ─────────────────────────────
def medir_angulo_marco(arr_u8: np.ndarray) -> dict[str, float]:
    gray = arr_u8.mean(axis=2)
    xs = np.linspace(800, 8100, 20, dtype=int)
    y_top = np.array([350 + int(np.argmin(gray[350:550, x])) for x in xs])
    y_bot = np.array([5800 + int(np.argmin(gray[5800:5960, x])) for x in xs])
    st, it = np.polyfit(xs, y_top, 1)
    sb, ib = np.polyfit(xs, y_bot, 1)
    ang_top = math.degrees(math.atan(st))
    ang_bot = math.degrees(math.atan(sb))
    return {
        "ang_top_deg": ang_top,
        "ang_bot_deg": ang_bot,
        "ang_promedio_deg": (ang_top + ang_bot) / 2.0,
        "res_top_px": float(np.std(y_top - (st * xs + it))),
        "res_bot_px": float(np.std(y_bot - (sb * xs + ib))),
    }


def enderezar_y_recortar(arr: np.ndarray) -> tuple[np.ndarray, dict[str, float]]:
    # Mide sobre la imagen limpia
    med_antes = medir_angulo_marco(np.clip(arr, 0, 255).astype(np.uint8))
    ang = med_antes["ang_promedio_deg"]  # negativo (~ -0.33 deg) => girar horario = PIL.rotate(+ang)
    # PIL.rotate usa ángulo antihorario; un borde que sube a la derecha (pendiente < 0)
    # necesita giro HORARIO => rotate(ang) con ang < 0!
    pil_im = Image.fromarray(np.clip(np.round(arr), 0, 255).astype(np.uint8), mode="RGB")
    color_relleno = (250, 241, 219)
    rot = pil_im.rotate(ang, resample=Image.Resampling.BICUBIC, expand=False, fillcolor=color_relleno)
    rot_arr = np.asarray(rot, dtype=np.float32)

    # Recorte limpio solo de las tiras grises del respaldo del escáner y del borde inclinado
    # (sin perder ni una letra de título, escala ni leyenda)
    recorte_l, recorte_r, recorte_t, recorte_b = 58, 52, 46, 56
    h, w, _ = rot_arr.shape
    cropped = rot_arr[recorte_t : h - recorte_b, recorte_l : w - recorte_r]
    med_desp = medir_angulo_marco(np.clip(cropped, 0, 255).astype(np.uint8))

    info = {
        "antes_top_deg": round(med_antes["ang_top_deg"], 4),
        "antes_bot_deg": round(med_antes["ang_bot_deg"], 4),
        "giro_aplicado_deg": round(ang, 4),
        "despues_top_deg": round(med_desp["ang_top_deg"], 4),
        "despues_bot_deg": round(med_desp["ang_bot_deg"], 4),
        "recorte_px": (recorte_l, recorte_t, recorte_r, recorte_b),
        "size_recortado": (int(cropped.shape[1]), int(cropped.shape[0])),
    }
    return cropped, info


# ── 4. Nivelado sutil de iluminación y ajuste tonal fiel (en float32) ──────────
def igualar_iluminacion_y_color(arr: np.ndarray) -> tuple[np.ndarray, dict]:
    """
    Corrige suavemente el ligero oscurecimiento del borde inferior del escaneo (~4 %)
    ajustando una superficie cuadrática 2D SOLO sobre muestras de papel limpio en los
    márgenes exteriores. Conserva el tono crema cálido antiguo (~250, 241, 219).
    Aplica después una limpieza muy discreta del velo gris en las tintas oscuras
    (curva suave en la base de sombras) y una saturación mínima (1.05x) sin aspecto digital.
    """
    h, w, _ = arr.shape
    # Zonas verificadas de papel limpio (coordenadas post-recorte)
    cajas_papel = [
        (1400, 25, 2900, 200),
        (5800, 25, 7000, 200),
        (7600, 25, 8600, 170),
        (30, 1500, 200, 2800),
        (30, 3500, 200, 4800),
        (w - 220, 1500, w - 35, 2800),
        (w - 220, 3500, w - 35, 4800),
        (2100, h - 220, 3300, h - 40),
        (5300, h - 220, 6800, h - 40),
        (6900, h - 220, 7900, h - 40),
    ]
    pts_x, pts_y, vals = [], [], []
    for (x0, y0, x1, y1) in cajas_papel:
        sub = arr[y0:y1, x0:x1]
        med = np.median(sub.reshape(-1, 3), axis=0)
        pts_x.append(((x0 + x1) / 2.0) / w - 0.5)
        pts_y.append(((y0 + y1) / 2.0) / h - 0.5)
        vals.append(med)
    pts_x = np.asarray(pts_x)
    pts_y = np.asarray(pts_y)
    vals = np.asarray(vals)  # (N, 3)

    # Tono objetivo cálido de papel antiguo (conserva pátina crema, NUNCA #FFFFFF)
    target = np.array([250.0, 241.0, 219.0], dtype=np.float32)

    # Ajuste plano cuadrático por canal: a + b*x + c*y + d*x^2 + e*x*y + f*y^2
    A = np.column_stack([np.ones_like(pts_x), pts_x, pts_y, pts_x**2, pts_x * pts_y, pts_y**2])
    # Regularización ligera hacia plano suave (evita sobreajuste con 10 puntos)
    reg = np.diag([0.0, 1e-4, 1e-4, 0.08, 0.08, 0.08])
    coefs = np.linalg.solve(A.T @ A + reg, A.T @ vals)  # (6, 3)

    # Reconstruye superficie a 1/16 de resolución y reescala (rápido y exacto)
    gh, gw = max(8, h // 16), max(8, w // 16)
    yy, xx = np.meshgrid(
        np.linspace(-0.5, 0.5, gh, dtype=np.float32),
        np.linspace(-0.5, 0.5, gw, dtype=np.float32),
        indexing="ij",
    )
    surf_small = np.empty((gh, gw, 3), dtype=np.float32)
    for c in range(3):
        a, b, cc, d, e, f = coefs[:, c]
        surf_small[:, :, c] = a + b * xx + cc * yy + d * xx**2 + e * xx * yy + f * yy**2
    gain_small = np.clip(target / np.maximum(surf_small, 180.0), 0.94, 1.07)

    # Interpolación bilineal suave a tamaño completo
    gain = np.empty((h, w, 3), dtype=np.float32)
    for c in range(3):
        g_im = Image.fromarray(gain_small[:, :, c], mode="F").resize((w, h), resample=Image.Resampling.BILINEAR)
        gain[:, :, c] = np.asarray(g_im, dtype=np.float32)

    eq = np.clip(arr * gain, 0.0, 255.0)

    # Anclaje muy sutil del negro (quita velo gris del escaneo en tinta negra y líneas finas
    # sin aplastar ni oscurecer los tonos medios pastel del océano ni de las islas)
    x = eq / 255.0
    # Solo tira abajo suavemente los valores < 0.25 (velo de sombra)
    toe = np.exp(-((x / 0.19) ** 2))
    x = np.clip(x - 0.022 * toe * (x / 0.10).clip(0.0, 1.0), 0.0, 1.0)
    # Micro-profundidad ultra discreta: levanta el rango 0.03..0.985 -> 0..1 suavemente
    black_pt = 0.022
    white_pt = 0.992
    x = np.clip((x - black_pt) / (white_pt - black_pt), 0.0, 1.0)

    # Ajuste muy contenido de saturación (1.06x) para compensar ligera desaturación al imprimir en mate
    lum = (0.299 * x[:, :, 0] + 0.587 * x[:, :, 1] + 0.114 * x[:, :, 2])[..., None]
    x = np.clip(lum + (x - lum) * 1.06, 0.0, 1.0)

    info = {
        "muestras_papel_min_rgb": np.round(vals.min(axis=0), 1).tolist(),
        "muestras_papel_max_rgb": np.round(vals.max(axis=0), 1).tolist(),
        "objetivo_papel_rgb": target.tolist(),
        "gain_rango": [round(float(gain.min()), 4), round(float(gain.max()), 4)],
    }
    return x, info  # float32 [0..1]


# ── 5. Escalado fino + enfoque micro-controlado (sin halos ni moiré) ───────────
def escalar_con_detalle_conservado(arr_f32: np.ndarray, out_w: int, out_h: int, aplicar_enfoque: bool) -> np.ndarray:
    """
    Escala en float32/16 bits usando Lanczos por canal (evita cuantización prematura
    y bandas en el océano). Para ampliaciones leves (como A0 ≈ 1.19×) aplica un
    enfoque de radio muy pequeño y umbralizado en luminancia, respetando el tramado
    diagonal litográfico de 1949 sin halos ni ruido.
    """
    in_h, in_w, _ = arr_f32.shape
    if (out_w, out_h) == (in_w, in_h):
        res = arr_f32.copy()
    else:
        # Escalado float32 con Lanczos en Pillow (canal por canal en modo 'F')
        res = np.empty((out_h, out_w, 3), dtype=np.float32)
        for c in range(3):
            ch = Image.fromarray(arr_f32[:, :, c], mode="F")
            ch_r = ch.resize((out_w, out_h), resample=Image.Resampling.LANCZOS)
            res[:, :, c] = np.asarray(ch_r, dtype=np.float32)
        res = np.clip(res, 0.0, 1.0)

    if aplicar_enfoque:
        # Enfoque suave SOLO sobre bordes reales (texto/costa/curvas), NO sobre trama lisa del mar
        lum = 0.299 * res[:, :, 0] + 0.587 * res[:, :, 1] + 0.114 * res[:, :, 2]
        blur = gaussian_filter(lum, sigma=0.80)
        hp = lum - blur
        # Máscara suave: solo activa donde |hp| > 0.022 (suprime ruido y rayado diagonal tenue)
        peso = np.clip((np.abs(hp) - 0.020) / 0.045, 0.0, 1.0)
        # Limita la corrección máxima para impedir halos claros/oscuros en tinta negra
        delta = np.clip(hp * 0.34 * peso, -0.045, 0.045)
        res = np.clip(res + delta[..., None], 0.0, 1.0)

    return res


def float_a_u8_con_dither(arr_f32: np.ndarray, seed: int = 42) -> np.ndarray:
    """Convierte float32 [0..1] a uint8 con dithering triangular ±0.4 LSB (cero banding)."""
    rng = np.random.default_rng(seed)
    noise = (rng.random(arr_f32.shape, dtype=np.float32) - rng.random(arr_f32.shape, dtype=np.float32)) * 0.42
    return np.clip(np.round(arr_f32 * 255.0 + noise), 0, 255).astype(np.uint8)


# ── 6. Composición editorial de página 1:√2 con emblema y pie discreto ────────
def rasterizar_emblema(tam_px: int) -> Image.Image:
    png_path = TRABAJO / f"emblema_{tam_px}.png"
    subprocess.run(
        [RSVG_CONVERT, "-w", str(tam_px), "-h", str(tam_px), str(EMBLEMA_SVG), "-o", str(png_path)],
        check=True,
    )
    im = Image.open(png_path).convert("RGBA")
    # Tinta ligeramente cálida (#2A2621) en vez de negro puro digital
    a = np.asarray(im, dtype=np.uint8).copy()
    mask = a[:, :, 3] > 0
    a[mask, 0] = COLOR_TINTA_PIE[0]
    a[mask, 1] = COLOR_TINTA_PIE[1]
    a[mask, 2] = COLOR_TINTA_PIE[2]
    return Image.fromarray(a, mode="RGBA")


def componer_lamina(
    sheet_f32: np.ndarray,
    page_w: int,
    page_h: int,
    es_16bit: bool = False,
) -> tuple[np.ndarray, dict]:
    """
    Coloca el pliego restaurado centrado sobre una página exacta 1:√2 (A0/A1/A2 horizontal),
    sin recortar ni deformar, con márgenes equilibrados, filete finísimo exterior,
    emblema discreto de Art Galápagos y dos líneas limpias de atribución en SIL OFL.
    """
    in_h, in_w, _ = sheet_f32.shape
    aspect = in_w / in_h

    # Márgenes proporcionales: hoja ocupa ~89 % del alto, dejando un pie editorial limpio
    margen_sup = int(round(page_h * 0.028))
    alto_pie = int(round(page_h * 0.072))
    max_h = page_h - margen_sup - alto_pie
    max_w = int(round(page_w * 0.94))

    if max_w / max_h > aspect:
        sh = max_h
        sw = int(round(sh * aspect))
    else:
        sw = max_w
        sh = int(round(sw / aspect))

    ox = (page_w - sw) // 2
    oy = margen_sup + (max_h - sh) // 2

    # Escala el pliego (enfoque micro-controlado solo si se amplía o está cerca de 1:1)
    factor_escala = sh / in_h
    sheet_scaled_f32 = escalar_con_detalle_conservado(sheet_f32, sw, sh, aplicar_enfoque=(factor_escala >= 0.95))

    # Construye lienzo en float32 para poder guardar 16 bits sin bandas
    canvas_f32 = np.empty((page_h, page_w, 3), dtype=np.float32)
    canvas_f32[:, :, 0] = COLOR_MARCO_PAGINA[0] / 255.0
    canvas_f32[:, :, 1] = COLOR_MARCO_PAGINA[1] / 255.0
    canvas_f32[:, :, 2] = COLOR_MARCO_PAGINA[2] / 255.0
    canvas_f32[oy : oy + sh, ox : ox + sw] = sheet_scaled_f32

    # Filete sutil de borde alrededor del pliego histórico
    b = max(1, round(page_h / 4500))
    fcol = np.array(COLOR_FILETE, dtype=np.float32) / 255.0
    canvas_f32[oy - b : oy, ox - b : ox + sw + b] = fcol
    canvas_f32[oy + sh : oy + sh + b, ox - b : ox + sw + b] = fcol
    canvas_f32[oy : oy + sh, ox - b : ox] = fcol
    canvas_f32[oy : oy + sh, ox + sw : ox + sw + b] = fcol

    # Dibuja pie editorial sobre una tira RGBA separada para componer en alta precisión
    footer_y0 = oy + sh + b
    footer_h = page_h - footer_y0
    strip = Image.new("RGBA", (page_w, footer_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(strip)

    # Tamaño de emblema ≈ 56 % del alto de la banda del pie (discreto, proporcionado)
    emb_px = int(round(footer_h * 0.56))
    emb = rasterizar_emblema(emb_px)
    emb_y = (footer_h - emb_px) // 2

    # Tipografías SIL OFL (tamaño proporcional a la página; >= 7 pt en A2!)
    # 300 ppp => 1 pt = 300 / 72 = 4.1667 px
    pt_px = 300.0 / 72.0
    escala_pag = page_h / 9933.0  # 1.0 en A0, 0.706 en A1, 0.499 en A2
    sz_titulo = max(int(round(8.2 * pt_px)), int(round(13.0 * pt_px * escala_pag)))
    sz_sub = max(int(round(6.6 * pt_px)), int(round(9.8 * pt_px * escala_pag)))

    f_tit = ImageFont.truetype(str(FONT_SERIF_SEMI), sz_titulo)
    f_sub = ImageFont.truetype(str(FONT_SANS_LIGHT), sz_sub)

    linea1 = (
        "ART GALÁPAGOS   ·   «Río Mira – Islas Galápagos», hoja N.A-17 (1:1 000 000)   ·   "
        "American Geographical Society of New York, ed. prov. 1927, rev. oct. 1948 (© 1949)"
    )
    linea2 = (
        "Escaneo original: AGS Library, University of Wisconsin–Milwaukee Libraries (id/5009, am002101)   ·   "
        "Restauración fiel al original: Colección Art Galápagos · SOS Galápagos"
    )

    bb1 = draw.textbbox((0, 0), linea1, font=f_tit)
    bb2 = draw.textbbox((0, 0), linea2, font=f_sub)
    tw1, th1 = bb1[2] - bb1[0], bb1[3] - bb1[1]
    tw2, th2 = bb2[2] - bb2[0], bb2[3] - bb2[1]
    gap_emb = int(round(emb_px * 0.42))
    gap_lin = int(round(sz_sub * 0.55))

    # Alinea el bloque completo (emblema + texto) centrado bajo el pliego
    total_w = emb_px + gap_emb + max(tw1, tw2)
    start_x = (page_w - total_w) // 2
    if start_x < ox:
        start_x = ox

    strip.alpha_composite(emb, (start_x, emb_y))
    tx = start_x + emb_px + gap_emb
    block_h = th1 + gap_lin + th2
    ty1 = (footer_h - block_h) // 2 - bb1[1]
    ty2 = ty1 + bb1[1] + th1 + gap_lin - bb2[1]

    draw.text((tx, ty1), linea1, font=f_tit, fill=(*COLOR_TINTA_PIE, 255))
    draw.text((tx, ty2), linea2, font=f_sub, fill=(*COLOR_TINTA_SEC, 255))

    # Línea finísima superior dentro de la banda del pie (a la altura del emblema)
    regla_y = int(round(footer_h * 0.14))
    regla_h = max(1, round(page_h / 9933))
    draw.rectangle([ox, regla_y, ox + sw, regla_y + regla_h - 1], fill=(*COLOR_FILETE, 200))

    # Compone tira del pie en float32
    s_arr = np.asarray(strip, dtype=np.float32) / 255.0
    a_f = s_arr[:, :, 3:4]
    canvas_f32[footer_y0:page_h] = canvas_f32[footer_y0:page_h] * (1.0 - a_f) + s_arr[:, :, :3] * a_f

    meta = {
        "sheet_rect": (ox, oy, sw, sh),
        "factor_escala": round(factor_escala, 4),
        "ppp_nativos_pliego": round(in_h / (sh / 300.0), 1),
        "pt_linea1": round(sz_titulo / pt_px, 1),
        "pt_linea2": round(sz_sub / pt_px, 1),
    }
    return canvas_f32, meta


# ── 7. Exportación TIFF (8/16 bits), JPEG (q96 4:4:4 baseline) y PDF sin pérdida ─
def guardar_tiff_16bits(arr_f32: np.ndarray, ruta: Path) -> None:
    arr16 = np.clip(np.round(arr_f32 * 65535.0), 0, 65535).astype(np.uint16)
    # Tag 34675 = ICC Profile en TIFF
    extratags = [(34675, 7, len(SRGB_BYTES), SRGB_BYTES, False)]
    tifffile.imwrite(
        str(ruta),
        arr16,
        photometric="rgb",
        compression="zlib",
        compressionargs={"level": 6},
        resolution=(300.0, 300.0),
        resolutionunit="INCH",
        extratags=extratags,
        predictor=True,
    )


def guardar_tiff_8bits(arr_u8: np.ndarray, ruta: Path) -> None:
    im = Image.fromarray(arr_u8, mode="RGB")
    im.save(
        str(ruta),
        format="TIFF",
        compression="tiff_lzw",
        dpi=(300, 300),
        icc_profile=SRGB_BYTES,
    )


def guardar_jpeg_desde_tiff(ruta_tif: Path, ruta_jpg: Path, quality: int = 96) -> None:
    """Genera el JPEG de alta calidad directamente desde el TIFF del mismo tamaño."""
    im = Image.open(str(ruta_tif))
    im.save(
        str(ruta_jpg),
        format="JPEG",
        quality=quality,
        subsampling=0,      # 4:4:4 sin submuestreo de croma
        progressive=False,  # línea base (compatible con cualquier RIP de imprenta)
        optimize=True,
        dpi=(300, 300),
        icc_profile=SRGB_BYTES,
    )


def envolver_jpeg_en_pdf_sin_recompresion(ruta_jpg: Path, ruta_pdf: Path, w_mm: float, h_mm: float) -> None:
    """
    Crea un PDF 1.4 válido que incrusta los bytes EXACTOS del JPEG (/Filter /DCTDecode)
    sin recomprimirlo, con MediaBox exacto en milímetros y perfil ICC sRGB incrustado.
    """
    jpg_bytes = ruta_jpg.read_bytes()
    with Image.open(io.BytesIO(jpg_bytes)) as im:
        img_w, img_h = im.size

    w_pt = w_mm * 72.0 / 25.4
    h_pt = h_mm * 72.0 / 25.4
    icc_comp = zlib.compress(SRGB_BYTES, level=9)
    content = f"q\n{w_pt:.4f} 0 0 {h_pt:.4f} 0 0 cm\n/Im0 Do\nQ\n".encode("ascii")

    objs: list[bytes] = []
    # 1: Catalog
    objs.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    # 2: Pages
    objs.append(b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n")
    # 3: Page
    objs.append(
        (
            f"3 0 obj\n<< /Type /Page /Parent 2 0 R "
            f"/MediaBox [0 0 {w_pt:.4f} {h_pt:.4f}] "
            f"/Resources << /XObject << /Im0 5 0 R >> >> "
            f"/Contents 4 0 R >>\nendobj\n"
        ).encode("ascii")
    )
    # 4: Contents
    objs.append(
        f"4 0 obj\n<< /Length {len(content)} >>\nstream\n".encode("ascii") + content + b"endstream\nendobj\n"
    )
    # 5: Image XObject (JPEG exacto sin recomprimir)
    objs.append(
        (
            f"5 0 obj\n<< /Type /XObject /Subtype /Image /Width {img_w} /Height {img_h} "
            f"/ColorSpace [/ICCBased 6 0 R] /BitsPerComponent 8 "
            f"/Filter /DCTDecode /Length {len(jpg_bytes)} >>\nstream\n"
        ).encode("ascii")
        + jpg_bytes
        + b"\nendstream\nendobj\n"
    )
    # 6: ICC sRGB Profile
    objs.append(
        f"6 0 obj\n<< /N 3 /Filter /FlateDecode /Length {len(icc_comp)} >>\nstream\n".encode("ascii")
        + icc_comp
        + b"\nendstream\nendobj\n"
    )

    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for obj in objs:
        offsets.append(len(out))
        out.extend(obj)

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(objs) + 1}\n".encode("ascii"))
    out.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
    out.extend(
        (
            f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_pos}\n%%EOF\n"
        ).encode("ascii")
    )
    ruta_pdf.write_bytes(bytes(out))


# ── 8. Generación de vistas y recortes de auditoría (100 % y 300 %) ───────────
def generar_avances(
    raw_u8: np.ndarray,
    rest_pliego_u8: np.ndarray,
    a0_u8: np.ndarray,
    a0_rect: tuple[int, int, int, int],
    recorte_px: tuple[int, int, int, int],
) -> dict:
    # 01: Original vs restaurado lado a lado (≤ 2000 px ancho)
    h1, w1 = raw_u8.shape[:2]
    tw = 960
    th = int(round(tw * h1 / w1))
    im_raw_s = Image.fromarray(raw_u8).resize((tw, th), Image.Resampling.LANCZOS)
    im_res_s = Image.fromarray(rest_pliego_u8).resize((tw, th), Image.Resampling.LANCZOS)

    f_lbl = ImageFont.truetype(str(FONT_SANS_BOOK), 26)
    comp = Image.new("RGB", (tw * 2 + 36, th + 68), (245, 241, 233))
    comp.paste(im_raw_s, (12, 52))
    comp.paste(im_res_s, (tw + 24, 52))
    d = ImageDraw.Draw(comp)
    d.text((16, 14), "Original (escaneo UWM id/5009, 8880×7470 px)", font=f_lbl, fill=COLOR_TINTA_PIE)
    d.text((tw + 28, 14), "Restaurado (sin franjas CCD, enderezado, márgenes limpios, color fiel)", font=f_lbl, fill=COLOR_TINTA_PIE)
    comp.save(str(OUT_AVANCES / "01-original-vs-restaurado.png"))

    # 02: Lámina completa A0 restaurada (≤ 2000 px ancho)
    lam_w = 1920
    lam_h = int(round(lam_w * a0_u8.shape[0] / a0_u8.shape[1]))
    Image.fromarray(a0_u8).resize((lam_w, lam_h), Image.Resampling.LANCZOS).save(
        str(OUT_AVANCES / "02-hoja-completa-restaurada.png")
    )

    # 03: Recuadro solo Islas Galápagos (detecta marco exacto sobre el pliego restaurado)
    g = rest_pliego_u8.mean(axis=2)
    # Coordenadas del recuadro Galápagos en el pliego enderezado y recortado
    gx0 = int(round(658 - recorte_px[0]))
    gx1 = int(round(4622 - recorte_px[0]))
    gy0 = int(round(982 - recorte_px[1]))
    gy1 = int(round(5602 - recorte_px[1]))
    # Ajusta fino al trazo negro del marco interior de Galápagos
    gy0_f = gy0 - 30 + int(np.argmin(g[gy0 - 30 : gy0 + 30, (gx0 + gx1) // 2]))
    gy1_f = gy1 - 30 + int(np.argmin(g[gy1 - 30 : gy1 + 30, (gx0 + gx1) // 2]))
    gx0_f = gx0 - 30 + int(np.argmin(g[(gy0 + gy1) // 2, gx0 - 30 : gx0 + 30]))
    gx1_f = gx1 - 30 + int(np.argmin(g[(gy0 + gy1) // 2, gx1 - 30 : gx1 + 30]))
    # Incluye el borde doble exterior del recuadro (14 px de aire)
    pad = 16
    gal_crop = rest_pliego_u8[gy0_f - pad : gy1_f + pad, gx0_f - pad : gx1_f + pad]
    gal_h, gal_w = gal_crop.shape[:2]
    gv_h = 1800
    gv_w = int(round(gv_h * gal_w / gal_h))
    gal_prev = Image.fromarray(gal_crop).resize((gv_w, gv_h), Image.Resampling.LANCZOS)
    gal_canvas = Image.new("RGB", (gv_w + 80, gv_h + 130), COLOR_MARCO_PAGINA)
    gal_canvas.paste(gal_prev, (40, 40))
    dg = ImageDraw.Draw(gal_canvas)
    f_gt = ImageFont.truetype(str(FONT_SERIF_SEMI), 30)
    f_gs = ImageFont.truetype(str(FONT_SANS_LIGHT), 20)
    def ppp_vertical(w_mm: float, h_mm: float) -> float:
        # El recuadro (aspect ~0.859) es más ancho que A-series vertical (~0.707):
        # manda el ancho o el alto que limite primero con 88 % de área útil.
        esc = min((0.88 * w_mm) / gal_w, (0.88 * h_mm) / gal_h)
        return 25.4 / esc

    gal_ppp_a2 = ppp_vertical(420.0, 594.0)
    gal_ppp_a1 = ppp_vertical(594.0, 841.0)
    gal_ppp_a0 = ppp_vertical(841.0, 1189.0)

    dg.text((44, gv_h + 54), f"Recuadro «Islas Galápagos» restaurado — resolución nativa real: {gal_w} × {gal_h} px", font=f_gt, fill=COLOR_TINTA_PIE)
    dg.text(
        (44, gv_h + 92),
        f"En página vertical con márgenes (88 % del ancho útil): A2 = {gal_ppp_a2:.0f} ppp  ·  "
        f"A1 = {gal_ppp_a1:.0f} ppp  ·  A0 = {gal_ppp_a0:.0f} ppp",
        font=f_gs,
        fill=COLOR_TINTA_SEC,
    )
    gal_canvas.save(str(OUT_AVANCES / "03-solo-galapagos-restaurado.png"))

    # Verificación visual antes/después de los 7 sellos y lápices retirados
    check_rois = [
        ("RECEIVED NOV 1949", (460, 45, 1440, 265)),
        ("MAP ROOM COPY", (2020, 6080, 3260, 6465)),
        ("SCAN AM002101 / 050-b", (20, 7205, 2080, 7445)),
        ("AGS 1948 (rojo)", (8010, 7045, 8620, 7235)),
        ("NA-17 (lápiz)", (8360, 7235, 8790, 7440)),
        ("H lápiz izq.", (240, 5915, 420, 6070)),
        ("Subrayado verde 1948", (8220, 5870, 8450, 6000)),
    ]
    rows_imgs = []
    f_chk = ImageFont.truetype(str(FONT_SANS_BOOK), 18)
    for lbl, (rx0, ry0, rx1, ry1) in check_rois:
        # Ajusta al desplazamiento aproximado de recorte (el giro es de solo 0.34°)
        px0 = max(0, rx0 - recorte_px[0])
        py0 = max(0, ry0 - recorte_px[1])
        px1 = min(rest_pliego_u8.shape[1], rx1 - recorte_px[0])
        py1 = min(rest_pliego_u8.shape[0], ry1 - recorte_px[1])
        a_im = Image.fromarray(raw_u8[ry0:ry1, rx0:rx1])
        b_im = Image.fromarray(rest_pliego_u8[py0:py1, px0:px1])
        tw_c = 620
        th_c = max(90, int(round(tw_c * a_im.height / a_im.width)))
        a_s = a_im.resize((tw_c, th_c), Image.Resampling.LANCZOS)
        b_s = b_im.resize((tw_c, th_c), Image.Resampling.LANCZOS)
        row = Image.new("RGB", (tw_c * 2 + 36, th_c + 34), (245, 241, 233))
        row.paste(a_s, (12, 28))
        row.paste(b_s, (tw_c + 24, 28))
        dr = ImageDraw.Draw(row)
        dr.text((14, 5), f"{lbl} — ANTES", font=f_chk, fill=COLOR_TINTA_PIE)
        dr.text((tw_c + 26, 5), f"{lbl} — DESPUÉS", font=f_chk, fill=COLOR_TINTA_PIE)
        rows_imgs.append(row)
    tot_h = sum(r.height + 6 for r in rows_imgs) + 12
    grid = Image.new("RGB", (rows_imgs[0].width, tot_h), (235, 229, 218))
    cy = 8
    for r in rows_imgs:
        grid.paste(r, (0, cy))
        cy += r.height + 6
    grid.save(str(TRABAJO / "check_7_sellos.png"))

    # ── Tres láminas de auditoría al 100 % y 300 %: original | bicúbico (A0) | restaurado (A0) ──
    ox, oy, sw, sh = a0_rect
    pliego_a0_rest = a0_u8[oy : oy + sh, ox : ox + sw]
    # Referencia bicúbica simple desde el original crudo recortado (sin nuestra limpieza ni enfoque)
    rl, rt, rr, rb = recorte_px
    raw_rec = raw_u8[rt : raw_u8.shape[0] - rb, rl : raw_u8.shape[1] - rr]
    pliego_a0_bic = np.asarray(Image.fromarray(raw_rec).resize((sw, sh), Image.Resampling.BICUBIC))

    zonas = [
        (
            "04-auditoria-isabela-fernandina.png",
            "Isabela / Fernandina (relieve, curvas de nivel, tinta fina y volcanes)",
            (1750, 3150, 2350, 3750),  # coordenadas en el pliego recortado
            (0.50, 0.50),              # centro del zoom 300 % sobre C. Marshall
        ),
        (
            "05-auditoria-centro-sondajes.png",
            "Centro del archipiélago y océano (sondajes, decimales, isobatas y trama diagonal)",
            (2950, 3250, 3550, 3850),
            (0.58, 0.16),              # centro del zoom 300 % sobre 805 / isobata 500 y trama diagonal
        ),
        (
            "06-auditoria-sello-y-texto.png",
            "Zona del sello «MAP ROOM COPY» retirado + textura de papel sin franja CCD",
            (2150, 5960, 2750, 6560),
            (0.45, 0.50),              # centro del zoom 300 % justo sobre donde estaba MAP ROOM COPY
        ),
    ]

    sx_f = sw / rest_pliego_u8.shape[1]
    sy_f = sh / rest_pliego_u8.shape[0]
    f_aud_t = ImageFont.truetype(str(FONT_SANS_BOOK), 22)
    f_aud_s = ImageFont.truetype(str(FONT_SANS_BOOK), 16)

    for fname, titulo, (x0, y0, x1, y1), (zcx, zcy) in zonas:
        # 100 %: recorte nativo de 420×420 px en escala A0 (y su equivalente exacto en original)
        cw, ch = 420, 420
        ax0 = int(round(x0 * sx_f))
        ay0 = int(round(y0 * sy_f))
        # Original en resolución nativa (escalado a mismo encuadre solo para alineación visual)
        orig_w = int(round(cw / sx_f))
        orig_h = int(round(ch / sy_f))
        c_orig_100 = Image.fromarray(raw_rec[y0 : y0 + orig_h, x0 : x0 + orig_w]).resize((cw, ch), Image.Resampling.NEAREST)
        c_bic_100 = Image.fromarray(pliego_a0_bic[ay0 : ay0 + ch, ax0 : ax0 + cw])
        c_res_100 = Image.fromarray(pliego_a0_rest[ay0 : ay0 + ch, ax0 : ax0 + cw])

        # 300 %: recorte de 140×140 px de A0 ampliado con NEAREST 3x -> 420×420 px (píxeles reales visibles!)
        zw, zh = 140, 140
        zx = max(0, min(pliego_a0_rest.shape[1] - zw, ax0 + int(round(cw * zcx)) - zw // 2))
        zy = max(0, min(pliego_a0_rest.shape[0] - zh, ay0 + int(round(ch * zcy)) - zh // 2))
        ozw = int(round(zw / sx_f))
        ozh = int(round(zh / sy_f))
        oxc = max(0, min(raw_rec.shape[1] - ozw, x0 + int(round(orig_w * zcx)) - ozw // 2))
        oyc = max(0, min(raw_rec.shape[0] - ozh, y0 + int(round(orig_h * zcy)) - ozh // 2))
        c_orig_300 = Image.fromarray(raw_rec[oyc : oyc + ozh, oxc : oxc + ozw]).resize((cw, ch), Image.Resampling.NEAREST)
        c_bic_300 = Image.fromarray(pliego_a0_bic[zy : zy + zh, zx : zx + zw]).resize((cw, ch), Image.Resampling.NEAREST)
        c_res_300 = Image.fromarray(pliego_a0_rest[zy : zy + zh, zx : zx + zw]).resize((cw, ch), Image.Resampling.NEAREST)

        pad_x = 18
        sheet = Image.new("RGB", (cw * 3 + pad_x * 4, ch * 2 + 150), (245, 241, 233))
        ds = ImageDraw.Draw(sheet)
        ds.text((pad_x, 16), f"Auditoría A0 (300 ppp) — {titulo}", font=f_aud_t, fill=COLOR_TINTA_PIE)

        cols_lbl = ["Original (sin restaurar, escala vecina)", "Bicúbico simple (A0)", "Restaurado + Lanczos micro (A0)"]
        for i, lbl in enumerate(cols_lbl):
            ds.text((pad_x + i * (cw + pad_x), 54), f"{lbl} · 100 %", font=f_aud_s, fill=COLOR_TINTA_SEC)
            ds.text((pad_x + i * (cw + pad_x), 80 + ch + 14), f"{lbl} · 300 %", font=f_aud_s, fill=COLOR_TINTA_SEC)

        for i, im_p in enumerate([c_orig_100, c_bic_100, c_res_100]):
            sheet.paste(im_p, (pad_x + i * (cw + pad_x), 80))
        for i, im_p in enumerate([c_orig_300, c_bic_300, c_res_300]):
            sheet.paste(im_p, (pad_x + i * (cw + pad_x), 80 + ch + 40))

        sheet.save(str(OUT_AVANCES / fname))

    return {
        "galapagos_px": (int(gal_w), int(gal_h)),
        "galapagos_bbox_post_recorte": (int(gx0_f - pad), int(gy0_f - pad), int(gx1_f + pad), int(gy1_f + pad)),
        "galapagos_ppp_A2": round(gal_ppp_a2, 1),
        "galapagos_ppp_A1": round(gal_ppp_a1, 1),
        "galapagos_ppp_A0": round(gal_ppp_a0, 1),
    }


def main() -> None:
    asegurar_dirs()
    print("1) Cargando maestro oficial JP2:", FUENTE_JP2)
    raw_im = Image.open(str(FUENTE_JP2)).convert("RGB")
    raw_u8 = np.asarray(raw_im)
    print(f"   Dimensiones crudas: {raw_u8.shape[1]} × {raw_u8.shape[0]} px")

    print("2) Corrigiendo franjas verticales de calibración CCD del escáner...")
    arr_f = raw_u8.astype(np.float32)
    arr_f, reg_ccd = corregir_franjas_ccd(arr_f)
    print(f"   Columnas/canales CCD corregidos: {len(reg_ccd)}")

    print("3) Retirando sellos de biblioteca y anotaciones a lápiz en márgenes blancos...")
    stats_sellos = quitar_sellos_y_motas_margen(arr_f)
    for k, v in stats_sellos.items():
        print(f"   - {k}: {v} px")

    print("4) Enderezando por marco exterior (deskew rígido) y recortando respaldo gris...")
    arr_deskew, info_deskew = enderezar_y_recortar(arr_f)
    print(f"   {info_deskew}")

    print("5) Igualando iluminación suave del escaneo y pulido tonal fiel (float32)...")
    pliego_f32, info_color = igualar_iluminacion_y_color(arr_deskew)
    print(f"   {info_color}")

    # Guarda copia de pliego restaurado u8 para avances
    pliego_u8 = float_a_u8_con_dither(pliego_f32, seed=1948)

    resultados = {}
    a0_u8_ref = None
    a0_rect_ref = None

    for nombre, w_mm, h_mm, pw, ph in TAMANOS:
        print(f"6) Componiendo y exportando {nombre} ({w_mm}×{h_mm} mm, {pw}×{ph} px @ 300 ppp)...")
        lam_f32, meta = componer_lamina(pliego_f32, pw, ph, es_16bit=(nombre == "A0"))
        print(f"   Meta {nombre}: {meta}")

        ruta_tif8 = OUT_HOJA / f"{PIEZA}_{nombre}_300ppp.tif"
        ruta_jpg = OUT_HOJA / f"{PIEZA}_{nombre}_300ppp.jpg"
        ruta_pdf = OUT_HOJA / f"{PIEZA}_{nombre}.pdf"

        if nombre == "A0":
            ruta_tif16 = OUT_HOJA / f"{PIEZA}_A0_300ppp_16bits.tif"
            print("   Guardando máster 16 bits Deflate TIFF:", ruta_tif16.name)
            guardar_tiff_16bits(lam_f32, ruta_tif16)

        lam_u8 = float_a_u8_con_dither(lam_f32, seed=1949 + pw)
        print("   Guardando TIFF 8 bits LZW:", ruta_tif8.name)
        guardar_tiff_8bits(lam_u8, ruta_tif8)

        print("   Generando JPEG q96 4:4:4 baseline desde el TIFF:", ruta_jpg.name)
        guardar_jpeg_desde_tiff(ruta_tif8, ruta_jpg, quality=96)

        print("   Envolviendo JPEG sin recomprimir en PDF exacto:", ruta_pdf.name)
        envolver_jpeg_en_pdf_sin_recompresion(ruta_jpg, ruta_pdf, w_mm, h_mm)

        if nombre == "A0":
            a0_u8_ref = lam_u8
            a0_rect_ref = meta["sheet_rect"]

        resultados[nombre] = {
            **meta,
            "w_mm": w_mm,
            "h_mm": h_mm,
            "px": (pw, ph),
            "tif_mb": round(ruta_tif8.stat().st_size / 1e6, 1),
            "jpg_mb": round(ruta_jpg.stat().st_size / 1e6, 1),
            "pdf_mb": round(ruta_pdf.stat().st_size / 1e6, 1),
        }
        if nombre == "A0":
            resultados[nombre]["tif16_mb"] = round((OUT_HOJA / f"{PIEZA}_A0_300ppp_16bits.tif").stat().st_size / 1e6, 1)

    print("7) Generando vistas previas y 3 láminas de auditoría (100 % y 300 %)...")
    info_gal = generar_avances(raw_u8, pliego_u8, a0_u8_ref, a0_rect_ref, info_deskew["recorte_px"])
    print(f"   Galápagos recuadro: {info_gal}")
    print("\n=== RESUMEN FINAL ===")
    import json
    resumen = {
        "ccd_cols_corregidas": reg_ccd,
        "sellos_px": stats_sellos,
        "deskew": info_deskew,
        "color": info_color,
        "tamanos": resultados,
        "galapagos": info_gal,
    }
    (TRABAJO / "resumen_restauracion.json").write_text(json.dumps(resumen, indent=2, ensure_ascii=False))
    print(json.dumps(resultados, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
