# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Genera la serie «WARHOL GALÁPAGOS» (2 pósters Pop Art de museo, 2400 × 3200 px, 3:4).

Combina la fotografía histórica REAL de la iguana marina (Agence Rol, 1933,
BnF/Gallica, DP) y la lámina científica 19 de tortugas gigantes (Samuel Garman,
1917, Harvard MCZ / BHL, DP) con auténticas técnicas de serigrafía de
The Factory: planos planos de color saturado, semitonos Ben-Day rotados,
desregistro intencional de planchas (4–10 px), placa clave de tinta y grano
sutil de papel de algodón / racleta.

Modo imprenta ISO A (4961 × 7016 px, 1:√2 @ 300 DPI para A2):
  IMPRENTA_ISO_A=1 geodatos/.venv/bin/python -I arte-fotos/crear_warhol.py

Uso normal (2400 × 3200 px):
  geodatos/.venv/bin/python -I arte-fotos/crear_warhol.py
"""
import gc
import os
from pathlib import Path
import shutil
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import (
    binary_closing,
    binary_fill_holes,
    binary_opening,
    gaussian_filter,
    label,
    median_filter,
    shift as nd_shift,
    sobel,
)

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

from componer_helpers import (  # noqa: E402
    DESCARGAS,
    SALIDAS,
    aplicar_grano,
    cargar_fuente,
    limpiar_polvo_placa,
    normalizar_contraste,
    texto_espaciado,
)

IMPRENTA = os.environ.get("IMPRENTA_ISO_A", "0") == "1"
if IMPRENTA:
    W, H = 4961, 6615
    OUT_W, OUT_H = 4961, 7016
    OUT_DIR = SALIDAS / "imprenta"
    S = W / 2400.0
else:
    W, H = 2400, 3200
    OUT_W, OUT_H = W, H
    OUT_DIR = SALIDAS
    S = 1.0
Y_PAD = (OUT_H - H) // 2

ARTIFACTS_DIR = Path(
    os.environ.get("ARTE_TRABAJO", "trabajo") + "/"
    "639a0f619d65f2c5d58991d2fd7df125/brain/"
    "adda13d2-1860-4ac0-90ad-4c59a5394b57"
)


def _sc(v: float) -> int:
    return int(round(v * S))


def _sc1(v: float) -> int:
    return max(1, int(round(v * S)))


def _scf(v: float) -> float:
    return float(v) * S


def _scxy(xy: tuple[float, float]) -> tuple[float, float]:
    return (xy[0] * S, xy[1] * S)


def _fuente(nombre: str, tam: float):
    return cargar_fuente(nombre, _sc1(tam))


def _rgb(c: tuple[int, int, int]) -> np.ndarray:
    return np.asarray(c, dtype=np.float32) / 255.0


def _desplazar(arr: np.ndarray, dx: float, dy: float, fill: float = 0.0) -> np.ndarray:
    """Desplaza una máscara o capa en (dx, dy) píxeles simulando desregistro serigráfico."""
    return nd_shift(arr, shift=(dy, dx), order=1, mode="constant", cval=fill)


def _moteado_tinta(h: int, w: int, semilla: int, fuerza: float = 0.028) -> np.ndarray:
    """Sutil variación de presión de racleta sobre planos sólidos de tinta acrílica."""
    rng = np.random.default_rng(semilla)
    paso_moteado = _sc1(12)
    sh, sw = max(8, h // paso_moteado), max(8, w // paso_moteado)
    bajo = rng.standard_normal((sh, sw)).astype(np.float32)
    bajo = gaussian_filter(bajo, sigma=2.2)
    bajo /= max(float(bajo.std()), 1e-6)
    im = Image.fromarray(np.clip(128 + bajo * 42, 0, 255).astype(np.uint8))
    up = np.asarray(im.resize((w, h), Image.Resampling.BILINEAR), dtype=np.float32)
    up = (up - 128.0) / 42.0
    # Pequeña porosidad fina de malla serigráfica
    fino = rng.standard_normal((h, w)).astype(np.float32)
    fino = gaussian_filter(fino, sigma=0.7 * S)
    fino /= max(float(fino.std()), 1e-6)
    return (up * 0.65 + fino * 0.35) * fuerza


def _semitono_benday(
    tono_oscuro: np.ndarray,
    paso: float = 7.0,
    angulo_deg: float = 28.0,
    nitidez: float = 7.5,
) -> np.ndarray:
    """Trama Ben-Day circular rotada. tono_oscuro en [0..1] (1 = tinta sólida)."""
    h, w = tono_oscuro.shape
    yy = np.arange(h, dtype=np.float32)[:, None]
    xx = np.arange(w, dtype=np.float32)[None, :]
    th = np.deg2rad(angulo_deg)
    u = (xx * np.cos(th) + yy * np.sin(th)) / paso
    v = (-xx * np.sin(th) + yy * np.cos(th)) / paso
    # Rejilla periódica suave en [0..1] donde 1 es el centro del punto y 0 el valle
    campo = 0.5 * (np.cos(2.0 * np.pi * u) + np.cos(2.0 * np.pi * v)) * 0.5 + 0.5
    # Umbral suave que produce puntos redondos nítidos con antialias orgánico
    umbral = 1.0 - np.clip(tono_oscuro, 0.0, 1.0)
    dots = 1.0 / (1.0 + np.exp(-nitidez * (campo - umbral)))
    return dots.astype(np.float32)


def _serigrafia_panel(
    luma: np.ndarray,
    fg_mask: np.ndarray,
    bg_rgb: tuple[int, int, int],
    mid_rgb: tuple[int, int, int],
    hi_rgb: tuple[int, int, int],
    ink_rgb: tuple[int, int, int],
    accent_rgb: tuple[int, int, int],
    off_accent: tuple[float, float] = (10.0, 8.0),
    off_mid: tuple[float, float] = (-5.0, 4.0),
    off_hi: tuple[float, float] = (6.0, -4.0),
    paso_trama: float = 7.5,
    angulo_trama: float = 28.0,
    umbral_hi: float = 0.63,
    rampa_hi: float = 0.14,
    fuerza_tinta: float = 0.96,
    semitono_fondo: float = 0.0,
    semilla: int = 1,
    peso_detalle: float = 0.52,
    tinta_clave_en_negro: bool = False,
) -> np.ndarray:
    """Compone un panel auténtico de serigrafía Pop Art con 4–5 planchas desregistradas."""
    h, w = luma.shape
    m_bg = _moteado_tinta(h, w, semilla * 17 + 1, fuerza=0.022)[:, :, None]
    m_mid = _moteado_tinta(h, w, semilla * 17 + 2, fuerza=0.030)[:, :, None]
    m_ink = _moteado_tinta(h, w, semilla * 17 + 3, fuerza=0.035)[:, :, None]

    c_bg = _rgb(bg_rgb)[None, None, :]
    c_mid = _rgb(mid_rgb)[None, None, :]
    c_hi = _rgb(hi_rgb)[None, None, :]
    c_ink = _rgb(ink_rgb)[None, None, :]
    c_acc = _rgb(accent_rgb)[None, None, :]

    # 1. Plancha de fondo opaca con micro-textura de racleta
    canvas = np.clip(c_bg + m_bg, 0.0, 1.0)

    # Trama Ben-Day decorativa opcional y sutil en el fondo (solo en algunos paneles Pop)
    if semitono_fondo > 0.0:
        yy = np.arange(h, dtype=np.float32)[:, None]
        grad_bg = np.broadcast_to(np.clip(0.10 + 0.24 * (yy / max(h - 1, 1)), 0.0, 0.36), (h, w))
        bd = _semitono_benday(grad_bg, paso=paso_trama * 1.45, angulo_deg=angulo_trama + 15.0, nitidez=9.0 * S)
        canvas = canvas * (1.0 - bd[:, :, None] * semitono_fondo) + c_acc * (bd[:, :, None] * semitono_fondo)

    # 2. Plancha de sombra / acento desregistrada detrás de la silueta
    fg_acc = np.clip(_desplazar(fg_mask, off_accent[0], off_accent[1], fill=0.0), 0.0, 1.0)
    fg_acc = np.clip((fg_acc - 0.18) / 0.64, 0.0, 1.0)
    canvas = canvas * (1.0 - fg_acc[:, :, None]) + np.clip(c_acc + m_mid * 0.7, 0.0, 1.0) * fg_acc[:, :, None]

    # 3. Plancha plana de color del cuerpo (ligero desregistro distinto!)
    fg_mid = np.clip(_desplazar(fg_mask, off_mid[0], off_mid[1], fill=0.0), 0.0, 1.0)
    fg_mid = np.clip((fg_mid - 0.16) / 0.68, 0.0, 1.0)
    canvas = canvas * (1.0 - fg_mid[:, :, None]) + np.clip(c_mid + m_mid, 0.0, 1.0) * fg_mid[:, :, None]

    # 4. Plancha de luces altas / suturas / espinas / "4476" desregistrada
    hi_raw = np.clip((luma - umbral_hi) / max(rampa_hi, 1e-4), 0.0, 1.0) * fg_mask
    # Suave realce para que zonas claras como el rostro o el 4476 impriman sólidos y nítidos
    hi_plate = np.clip(hi_raw * 1.12, 0.0, 1.0)
    hi_shift = np.clip(_desplazar(hi_plate, off_hi[0], off_hi[1], fill=0.0), 0.0, 1.0)
    canvas = canvas * (1.0 - hi_shift[:, :, None]) + np.clip(c_hi + m_bg * 0.4, 0.0, 1.0) * hi_shift[:, :, None]

    # 5. Plancha clave de tinta (acetato fotográfico de alto contraste + trama Ben-Day)
    # Realce local de microcontraste para preservar escamas, ojo y anillos del caparazón
    base_blur = gaussian_filter(luma, sigma=3.5 * S)
    detalle = np.clip(luma + (luma - base_blur) * 0.78, 0.0, 1.0)
    # Oscuridad objetivo dentro del sujeto
    if tinta_clave_en_negro:
        # En el panel central invertido mantenemos contraste máximo y nitidez
        oscuridad = np.clip((0.76 - detalle) / 0.60, 0.0, 1.0)
    else:
        oscuridad = np.clip((0.74 - detalle) / 0.62, 0.0, 1.0)

    # Curva S decidida pero respetando el modelado del ojo y escamas
    oscuridad_s = np.clip((oscuridad - 0.14) / 0.78, 0.0, 1.0) ** 1.16

    # Trama Ben-Day + detalle fotográfico tipo emulsión serigráfica
    halftone = _semitono_benday(oscuridad_s, paso=paso_trama, angulo_deg=angulo_trama, nitidez=7.2 * S)
    # Las sombras muy densas (>0.72) imprimen tinta sólida plena; medios tones combinan trama + escama
    solido = np.clip((oscuridad_s - 0.66) / 0.18, 0.0, 1.0)
    trama_mix = np.clip(
        np.maximum(solido, (1.0 - peso_detalle) * halftone + peso_detalle * oscuridad_s),
        0.0,
        1.0,
    )
    # Limpiar ruido de tinta fuera de la silueta y en luces máximas (como el 4476)
    trama_mix = trama_mix * fg_mask
    # Recorte sutil para dejar respirar las altas luces de color plano
    limpiar_luz = np.clip((luma - (umbral_hi + 0.08)) / 0.10, 0.0, 1.0)
    trama_mix = trama_mix * (1.0 - 0.90 * limpiar_luz)

    # Micro-variación de cobertura de tinta (efecto papel real de The Factory)
    ink_alpha = np.clip(trama_mix * (fuerza_tinta + m_ink[:, :, 0] * 1.4), 0.0, 1.0)
    # Ligera imperfección de contorno: pequeña textura seca en el borde del acetato
    canvas = canvas * (1.0 - ink_alpha[:, :, None]) + c_ink * ink_alpha[:, :, None]

    return np.clip(canvas, 0.0, 1.0)


def _preparar_iguana(panel_w: int, panel_h: int) -> tuple[np.ndarray, np.ndarray]:
    """Recorta y segmenta limpiamente la iguana marina REAL de 1933 sin marco ni fondo gris."""
    full_path = DESCARGAS / "full" / "iguana_1933.jpg"
    # Recorte interior limpio que elimina bordes negros de escáner, manchas y números 176823,
    # con un pequeño margen izquierdo (x=140) para dar aire al hocico entero.
    if IMPRENTA and full_path.exists():
        ig_full = Image.open(full_path).convert("L")
        fw, fh = ig_full.size
        rx, ry = fw / 3840.0, fh / 2823.0
        crop_box = (
            int(round(140 * rx)),
            int(round(165 * ry)),
            int(round(3555 * rx)),
            int(round(2505 * ry)),
        )
        print(f"  [imprenta] maestra completa {full_path.name} ({fw}×{fh}), crop={crop_box}")
        crop = ig_full.crop(crop_box)
        del ig_full
    else:
        ig_full = Image.open(DESCARGAS / "iguana_1933.jpg").convert("L")
        crop = ig_full.crop((140, 165, 3555, 2505))
        del ig_full

    # Ancla hacia la izquierda (ax=0.0) con ligera escala para mostrar el hocico completo,
    # la fosa nasal, los dientes y el crestado dorsal con aire de galería.
    sw, sh = crop.size
    scale_w = panel_w / sw
    scale_h = panel_h / sh
    scale = max(scale_w, scale_h)
    nw, nh = int(round(sw * scale)), int(round(sh * scale))
    x0 = 0
    y0 = int(round((nh - panel_h) * 0.45))

    if IMPRENTA:
        # Redimensionar primero desde la maestra óptica completa (8940×6573) y limpiar
        # polvo/pelo a la escala nativa del panel (mucho más rápido sin perder detalle óptico).
        resized = crop.resize((nw, nh), Image.Resampling.LANCZOS)
        panel_crop_u8 = np.asarray(resized.crop((x0, y0, x0 + panel_w, y0 + panel_h)))
        del resized, crop
        arr_u8 = limpiar_polvo_placa(panel_crop_u8, umbral=42.0, radio=5)
        arr_f = arr_u8.astype(np.float32) / 255.0
        h_p, w_p = arr_f.shape
        # En el modo normal size=13 corre sobre el recorte de 3415 px; ajustamos a escala de panel.
        k_hair = max(3, int(round(13.0 * nw / 3415.0)) | 1)
        x_end = int(np.ceil(w_p * 0.20))
        y_start = int(np.floor(h_p * 0.56))
        pad = k_hair // 2
        sub = arr_f[max(0, y_start - pad) : h_p, 0 : min(w_p, x_end + pad)]
        sub_med = median_filter(sub, size=k_hair)
        y_off = y_start - max(0, y_start - pad)
        roi = arr_f[y_start:h_p, 0:x_end]
        roi_med = sub_med[y_off : y_off + (h_p - y_start), 0:x_end]
        luma_raw = arr_f.copy()
        luma_raw[y_start:h_p, 0:x_end] = np.where(np.abs(roi - roi_med) > 0.08, roi_med, roi)
        del arr_u8, arr_f, sub, sub_med, roi, roi_med
    else:
        arr_u8 = limpiar_polvo_placa(np.asarray(crop), umbral=42.0, radio=5)
        arr_f = arr_u8.astype(np.float32) / 255.0
        h0, w0 = arr_f.shape
        med = median_filter(arr_f, size=13)
        hair_zone = (np.arange(w0)[None, :] < w0 * 0.20) & (np.arange(h0)[:, None] > h0 * 0.56)
        arr_clean = np.where(hair_zone & (np.abs(arr_f - med) > 0.08), med, arr_f)
        img_arr = Image.fromarray((np.clip(arr_clean, 0, 1) * 255).astype(np.uint8))
        resized = img_arr.resize((nw, nh), Image.Resampling.LANCZOS)
        panel_luma_im = resized.crop((x0, y0, x0 + panel_w, y0 + panel_h))
        luma_raw = np.asarray(panel_luma_im, dtype=np.float32) / 255.0

    # Crear máscara sobre el mismo crop alineado (coordenadas exactas!)
    env_full = Image.new("L", (nw, nh), 0)
    ed = ImageDraw.Draw(env_full)
    # Envolvente generosa calibrada a la silueta real de iguana_1933.jpg (140,165,3555,2505)
    # — sigue la curva orgánica real del cuello y elimina el pelo vertical bajo la barbilla.
    pts_norm = [
        (0.015, 0.51), (0.012, 0.42), (0.032, 0.31), (0.075, 0.24),
        (0.145, 0.18), (0.285, 0.19), (0.390, 0.20), (0.435, 0.115),
        (0.555, 0.085), (0.655, 0.085), (0.765, 0.21), (0.855, 0.295),
        (0.935, 0.245), (1.000, 0.265), (1.000, 1.000), (0.260, 1.000),
        (0.240, 0.89), (0.205, 0.79), (0.165, 0.715), (0.125, 0.665),
        (0.075, 0.642), (0.035, 0.608), (0.016, 0.558),
    ]
    ed.polygon([(p[0] * nw, p[1] * nh) for p in pts_norm], fill=255)
    env_rs = env_full.crop((x0, y0, x0 + panel_w, y0 + panel_h))
    env = np.asarray(env_rs, dtype=np.float32) > 127.0

    # Segmentación por energía de textura + luminancia local para abrir huecos del cielo entre espinas
    arr_s = gaussian_filter(luma_raw, sigma=1.4 * S)
    gx = sobel(arr_s, axis=1)
    gy = sobel(arr_s, axis=0)
    grad = np.hypot(gx, gy) * S
    loc_m = gaussian_filter(arr_s, sigma=3.5 * S)
    loc_q = gaussian_filter(arr_s * arr_s, sigma=3.5 * S)
    loc_std = np.sqrt(np.maximum(loc_q - loc_m * loc_m, 0.0))
    tex = grad * 0.95 + loc_std * 4.5

    yy = np.arange(panel_h, dtype=np.float32)[:, None]
    xx = np.arange(panel_w, dtype=np.float32)[None, :]
    xn, yn = xx / panel_w, yy / panel_h

    # Fondo suave en zona de espinas superiores, cuello y cráneo (quita halo gris y cuña sobre espinas)
    halo_superior = (yn < 0.43) & (tex < 0.26) & (arr_s > 0.34) & (arr_s < 0.86)
    halo_cuello = (xn < 0.56) & (yn > 0.62) & (tex < 0.24) & (arr_s > 0.36)
    # También las espinas frontales tienen borde marcado: rescatar solo si hay textura real o muy brillantes frente al fondo
    loc_bg = gaussian_filter(arr_s, sigma=24.0 * S)
    espina_alta = (arr_s - loc_bg > 0.075) & (yn < 0.44) & (xn > 0.40) & (tex > 0.14)
    # Cuña gris específica entre cresta y espinas altas (muy lisa y clara)
    cuna_lisa = (xn > 0.36) & (xn < 0.62) & (yn < 0.28) & (tex < 0.19) & (arr_s > 0.56)

    raw_fg = env & ~halo_superior & ~halo_cuello & ~cuna_lisa
    # Mantener cuerpo sólido interior (dejando que toda la silueta del cuello siga las escamas reales)
    cuerpo_solido = (yn > 0.56) & (xn > 0.56) & env
    rostro_solido = (xn > 0.08) & (xn < 0.46) & (yn > 0.26) & (yn < 0.62) & (tex > 0.12) & env
    raw_fg = raw_fg | cuerpo_solido | rostro_solido | (espina_alta & env)

    raw_fg = binary_opening(raw_fg, iterations=_sc1(2))
    raw_fg = binary_closing(raw_fg, iterations=_sc1(5))
    raw_fg = binary_fill_holes(raw_fg)

    # Conservar la componente principal (la iguana)
    lbl, n = label(raw_fg)
    if n > 0:
        sizes = np.bincount(lbl.ravel())
        sizes[0] = 0
        fg = lbl == np.argmax(sizes)
    else:
        fg = raw_fg

    # Borde suavizado fino tipo recorte de acetato fotográfico
    fg_soft = np.clip(gaussian_filter(fg.astype(np.float32), sigma=1.1 * S), 0.0, 1.0)
    # Normalizar luminancia SÓLO dentro de la iguana para contraste serigráfico vibrante
    luma_fg_vals = luma_raw[fg]
    lo = float(np.percentile(luma_fg_vals, 2.5))
    hi = float(np.percentile(luma_fg_vals, 97.0))
    luma_norm = np.clip((luma_raw - lo) / max(hi - lo, 1e-4), 0.0, 1.0)
    return luma_norm, fg_soft


# ---------------------------------------------------------------------------
# PÓSTER 6 · WARHOL · AMBLYRHYNCHUS (Cuadríptico serigráfico 2×2 · 1933)
# ---------------------------------------------------------------------------
def poster_06_warhol_iguana() -> Path:
    print(f"→ Construyendo 06_warhol_iguana_1933 ({OUT_W}×{OUT_H}, interno {W}×{H}, S={S:.4f})...")
    # Negro galería mate profundo para máxima vibración cromática de las 4 planchas
    fondo_galeria = np.full((OUT_H, OUT_W, 3), _rgb((14, 14, 17)), dtype=np.float32)

    margen_x = _sc(126)
    gap = _sc(34)
    pw = (W - 2 * margen_x - gap) // 2   # 1057 px (normal) / 2185 px (imprenta)
    ph = _sc(1016)                       # casi cuadrado, proporción clásica de lienzo Warhol
    grid_y0 = _sc(492)

    luma, fg = _preparar_iguana(pw, ph)

    # 4 paletas eléctricas icónicas inspiradas en Endangered Species (1983) / Marilyn Diptych
    paletas = [
        dict(
            etiqueta="01 · ÁCIDO / MAGENTA",
            bg=(255, 22, 134),       # Magenta fluorescente
            mid=(250, 238, 22),      # Amarillo ácido
            hi=(255, 252, 206),      # Crema luminosa
            ink=(12, 10, 14),        # Negro tinta
            accent=(255, 118, 0),    # Naranja neón de desregistro
            off_accent=(11.0, 9.0),
            off_mid=(-6.0, 4.0),
            off_hi=(7.0, -5.0),
            paso=7.2,
            angulo=26.0,
            umbral_hi=0.75,
            semitono_fondo=0.14,
            semilla=101,
        ),
        dict(
            etiqueta="02 · CIAN / BERMELLÓN",
            bg=(0, 206, 228),        # Cian eléctrico
            mid=(255, 72, 48),       # Bermellón coral
            hi=(238, 252, 255),      # Blanco hielo
            ink=(10, 26, 76),        # Azul Prusia profundo
            accent=(255, 228, 24),   # Amarillo flash de desregistro
            off_accent=(-10.0, 8.0),
            off_mid=(6.0, -4.0),
            off_hi=(-7.0, -5.0),
            paso=7.4,
            angulo=38.0,
            umbral_hi=0.74,
            semitono_fondo=0.10,
            semilla=202,
        ),
        dict(
            etiqueta="03 · FUCSIA / LIMA",
            bg=(148, 238, 24),       # Verde lima tropical
            mid=(255, 58, 162),      # Rosa chicle / fucsia
            hi=(248, 255, 214),      # Menta ácida clara
            ink=(14, 12, 18),        # Negro obsidiana
            accent=(0, 194, 214),    # Turquesa de desregistro
            off_accent=(10.0, -8.0),
            off_mid=(-5.0, -5.0),
            off_hi=(8.0, 5.0),
            paso=7.0,
            angulo=18.0,
            umbral_hi=0.75,
            semitono_fondo=0.11,
            semilla=303,
        ),
        dict(
            etiqueta="04 · MANDARINA / CIRUELA",
            bg=(94, 26, 126),        # Violeta ciruela
            mid=(255, 162, 18),      # Naranja mandarina / oro
            hi=(252, 244, 218),      # Crema marfil
            ink=(26, 8, 36),         # Tinta ciruela-negra
            accent=(255, 54, 132),   # Fucsia de desregistro
            off_accent=(-11.0, -7.0),
            off_mid=(6.0, 5.0),
            off_hi=(-6.0, 6.0),
            paso=7.3,
            angulo=44.0,
            umbral_hi=0.74,
            semitono_fondo=0.12,
            semilla=404,
        ),
    ]

    posiciones = [
        (margen_x, grid_y0),
        (margen_x + pw + gap, grid_y0),
        (margen_x, grid_y0 + ph + gap),
        (margen_x + pw + gap, grid_y0 + ph + gap),
    ]

    for (px, py), p in zip(posiciones, paletas):
        panel = _serigrafia_panel(
            luma=luma,
            fg_mask=fg,
            bg_rgb=p["bg"],
            mid_rgb=p["mid"],
            hi_rgb=p["hi"],
            ink_rgb=p["ink"],
            accent_rgb=p["accent"],
            off_accent=_scxy(p["off_accent"]),
            off_mid=_scxy(p["off_mid"]),
            off_hi=_scxy(p["off_hi"]),
            paso_trama=_scf(p["paso"]),
            angulo_trama=p["angulo"],
            umbral_hi=p["umbral_hi"],
            rampa_hi=0.15,
            fuerza_tinta=0.96,
            semitono_fondo=p["semitono_fondo"],
            semilla=p["semilla"],
            peso_detalle=0.58,
        )
        fondo_galeria[Y_PAD + py : Y_PAD + py + ph, px : px + pw] = panel
        del panel

    del luma, fg
    # Sutil textura unificada de papel de algodón / litografía de galería (continua sin costuras en todo OUT_W×OUT_H)
    fondo_galeria = aplicar_grano(fondo_galeria, fuerza=0.011, semilla=606)
    img = Image.fromarray((np.clip(fondo_galeria, 0, 1) * 255).astype(np.uint8), mode="RGB")
    del fondo_galeria
    draw = ImageDraw.Draw(img)

    blanco = (248, 245, 238)
    gris = (176, 174, 170)
    amarillo = (250, 238, 22)
    magenta = (255, 28, 138)
    cian = (0, 206, 228)
    lima = (148, 238, 24)
    naranja = (255, 162, 18)

    # Cabecera Pop Art × Galería contemporánea
    draw.line((margen_x, Y_PAD + _sc(118), W - margen_x, Y_PAD + _sc(118)), fill=blanco, width=_sc1(3))
    texto_espaciado(draw, (margen_x, Y_PAD + _sc(144)), "THE FACTORY  ·  ARCHIVO POP  ·  GALÁPAGOS", _fuente("Jost-500-Medium.ttf", 26), gris, espacio=_scf(6))
    texto_espaciado(draw, (W - margen_x, Y_PAD + _sc(144)), "CUADRÍPTICO 2×2  ·  1933", _fuente("Jost-500-Medium.ttf", 26), amarillo, espacio=_scf(6), alinear="right")

    # Título monumental con sutil sombra de desregistro magenta/cian
    f_titulo = _fuente("Jost-500-Medium.ttf", 148)
    t_esp = _scf(12)
    texto_espaciado(draw, (W // 2 + _sc(8), Y_PAD + _sc(222 + 6)), "AMBLYRHYNCHUS", f_titulo, magenta, espacio=t_esp, alinear="center")
    texto_espaciado(draw, (W // 2 - _sc(5), Y_PAD + _sc(222 - 4)), "AMBLYRHYNCHUS", f_titulo, cian, espacio=t_esp, alinear="center")
    texto_espaciado(draw, (W // 2, Y_PAD + _sc(222)), "AMBLYRHYNCHUS", f_titulo, blanco, espacio=t_esp, alinear="center")

    # Barra cromática de 4 planchas bajo el título
    sw_y = Y_PAD + _sc(408)
    sw_cols = [magenta, amarillo, cian, (255, 72, 48), lima, naranja, (94, 26, 126)]
    sw_w = _sc(56)
    sw_gap = _sc(12)
    sw_h = _sc(20)
    sx0 = margen_x
    for c in sw_cols:
        draw.rectangle((sx0, sw_y, sx0 + sw_w, sw_y + sw_h), fill=c)
        sx0 += sw_w + sw_gap
    texto_espaciado(
        draw,
        (W - margen_x, sw_y - _sc(2)),
        "WARHOL · SERIGRAFÍA SOBRE PLACA DE VIDRIO · NEG. 176863",
        _fuente("Jost-400-Book.ttf", 22),
        gris,
        espacio=_scf(4),
        alinear="right",
    )

    # Micro-etiquetas de prueba de color en la esquina inferior izquierda de cada panel
    f_tag = _fuente("Jost-500-Medium.ttf", 18)
    tag_esp = _scf(2.5)
    for (px, py), p in zip(posiciones, paletas):
        txt_w = sum(draw.textlength(ch, font=f_tag) for ch in p["etiqueta"]) + tag_esp * (len(p["etiqueta"]) - 1)
        box_w = int(round(txt_w + _sc(32)))
        draw.rectangle((px + _sc(20), Y_PAD + py + ph - _sc(50), px + _sc(20) + box_w, Y_PAD + py + ph - _sc(18)), fill=(14, 14, 17))
        texto_espaciado(draw, (px + _sc(36), Y_PAD + py + ph - _sc(43)), p["etiqueta"], f_tag, blanco, espacio=tag_esp)
        # Borde fino crisp de galería
        draw.rectangle((px, Y_PAD + py, px + pw, Y_PAD + py + ph), outline=(248, 245, 238), width=_sc1(2))

    # Marcas sutiles de registro serigráfico en los centros de los costados de la grilla
    gy_mid = Y_PAD + grid_y0 + ph + gap // 2
    gx_mid = W // 2
    r_reg = _sc(9)
    arm_reg = _sc(15)
    for cx, cy in [(gx_mid, Y_PAD + grid_y0 - _sc(20)), (gx_mid, Y_PAD + grid_y0 + 2 * ph + gap + _sc(20))]:
        draw.ellipse((cx - r_reg, cy - r_reg, cx + r_reg, cy + r_reg), outline=amarillo, width=_sc1(2))
        draw.line((cx - arm_reg, cy, cx + arm_reg, cy), fill=amarillo, width=_sc1(1))
        draw.line((cx, cy - arm_reg, cx, cy + arm_reg), fill=amarillo, width=_sc1(1))
    for cx, cy in [(margen_x - _sc(32), gy_mid), (W - margen_x + _sc(32), gy_mid)]:
        draw.ellipse((cx - r_reg, cy - r_reg, cx + r_reg, cy + r_reg), outline=cian, width=_sc1(2))
        draw.line((cx - arm_reg, cy, cx + arm_reg, cy), fill=cian, width=_sc1(1))
        draw.line((cx, cy - arm_reg, cx, cy + arm_reg), fill=cian, width=_sc1(1))

    # Bloque editorial inferior
    yb = grid_y0 + 2 * ph + gap + _sc(82)
    draw.line((margen_x, Y_PAD + yb, W - margen_x, Y_PAD + yb), fill=blanco, width=_sc1(3))
    bar_w = _sc(120)
    bar_h = _sc(4)
    draw.rectangle((margen_x, Y_PAD + yb - bar_h, margen_x + bar_w, Y_PAD + yb + bar_h), fill=magenta)
    draw.rectangle((margen_x + bar_w, Y_PAD + yb - bar_h, margen_x + 2 * bar_w, Y_PAD + yb + bar_h), fill=amarillo)
    draw.rectangle((margen_x + 2 * bar_w, Y_PAD + yb - bar_h, margen_x + 3 * bar_w, Y_PAD + yb + bar_h), fill=cian)
    draw.rectangle((margen_x + 3 * bar_w, Y_PAD + yb - bar_h, margen_x + 4 * bar_w, Y_PAD + yb + bar_h), fill=lima)

    texto_espaciado(
        draw,
        (W // 2, Y_PAD + yb + _sc(50)),
        "Iguana marina de Galápagos · Amblyrhynchus cristatus",
        _fuente("OldStandard-Italic.ttf", 52),
        blanco,
        espacio=_scf(1.5),
        alinear="center",
    )
    texto_espaciado(
        draw,
        (W // 2, Y_PAD + yb + _sc(138)),
        "HOMENAJE A ENDANGERED SPECIES (1983)  ·  00° 44' S · 90° 18' W  ·  ECUADOR",
        _fuente("Jost-400-Book.ttf", 24),
        gris,
        espacio=_scf(5),
        alinear="center",
    )

    # Créditos de archivo e intervención
    yc = yb + _sc(225)
    f_lbl = _fuente("Jost-500-Medium.ttf", 20)
    f_txt = _fuente("OldStandard-Regular.ttf", 24)
    texto_espaciado(draw, (margen_x, Y_PAD + yc), "FOTOGRAFÍA HISTÓRICA", f_lbl, amarillo, espacio=_scf(4))
    draw.text((margen_x, Y_PAD + yc + _sc(32)), "Agence Rol 1933 · BnF / Gallica · Dominio público", font=f_txt, fill=blanco)
    texto_espaciado(draw, (W - margen_x, Y_PAD + yc), "TÉCNICA", f_lbl, cian, espacio=_scf(4), alinear="right")
    t_tec = "Serigrafía digital 4 tintas · Ben-Day · Desregistro real"
    draw.text((W - margen_x - draw.textlength(t_tec, font=f_txt), Y_PAD + yc + _sc(32)), t_tec, font=f_txt, fill=blanco)

    yf = H - _sc(108)
    draw.line((margen_x, Y_PAD + yf - _sc(22), W - margen_x, Y_PAD + yf - _sc(22)), fill=(72, 72, 78), width=_sc1(1))
    texto_espaciado(draw, (margen_x, Y_PAD + yf), "USFQ · SOS GALÁPAGOS · CÓDIGO APACHE 2.0 · OBRA CC BY 4.0", _fuente("Jost-400-Book.ttf", 19), gris, espacio=_scf(3.5))
    texto_espaciado(draw, (W - margen_x, Y_PAD + yf), "EDICIÓN DE GALERÍA · SERIE WARHOL", _fuente("Jost-400-Book.ttf", 19), gris, espacio=_scf(3.5), alinear="right")

    out = OUT_DIR / "06_warhol_iguana_1933.png"
    if IMPRENTA:
        img.save(out, dpi=(300, 300), compress_level=3)
    else:
        img.save(out, compress_level=3)
    return out


# ---------------------------------------------------------------------------
# PÓSTER 7 · POP 4476 · CHELONOIDIS (Matriz 3×3 estilo Campbell's Soup · 1917)
# ---------------------------------------------------------------------------
def _aislar_tortuga(crop_rgb: np.ndarray, umbral: float = 216.0) -> tuple[np.ndarray, np.ndarray]:
    """Aísla silueta limpia y luminancia normalizada de una vista de tortuga_1917.jpg."""
    luma_raw = crop_rgb.mean(axis=2).astype(np.float32) / 255.0
    raw = (crop_rgb.mean(axis=2) < umbral)
    closed = binary_closing(raw, iterations=9)
    filled = binary_fill_holes(closed)
    # Conservar la componente principal (elimina restos de números de lámina)
    lbl, n = label(filled)
    if n > 0:
        sizes = np.bincount(lbl.ravel())
        sizes[0] = 0
        main = lbl == np.argmax(sizes)
    else:
        main = filled
    soft = np.clip(gaussian_filter(main.astype(np.float32), sigma=1.4), 0.0, 1.0)
    vals = luma_raw[main]
    lo = float(np.percentile(vals, 2.0))
    hi = float(np.percentile(vals, 96.5))
    luma_n = np.clip((luma_raw - lo) / max(hi - lo, 1e-4), 0.0, 1.0)
    return luma_n, soft


def _encajar_en_tile(
    luma: np.ndarray,
    mask: np.ndarray,
    tile_w: int,
    tile_h: int,
    pad_x: int = 34,
    pad_y: int = 30,
) -> tuple[np.ndarray, np.ndarray]:
    """Coloca la silueta centrada dentro de un bloque (tile) conservando su proporción real."""
    sh, sw = luma.shape
    avail_w = tile_w - 2 * pad_x
    avail_h = tile_h - 2 * pad_y
    scale = min(avail_w / sw, avail_h / sh)
    nw, nh = int(round(sw * scale)), int(round(sh * scale))
    l_rs = np.asarray(
        Image.fromarray((np.clip(luma, 0, 1) * 255).astype(np.uint8)).resize((nw, nh), Image.Resampling.LANCZOS),
        dtype=np.float32,
    ) / 255.0
    m_rs = np.asarray(
        Image.fromarray((np.clip(mask, 0, 1) * 255).astype(np.uint8)).resize((nw, nh), Image.Resampling.LANCZOS),
        dtype=np.float32,
    ) / 255.0

    canvas_l = np.ones((tile_h, tile_w), dtype=np.float32)
    canvas_m = np.zeros((tile_h, tile_w), dtype=np.float32)
    x0 = (tile_w - nw) // 2
    y0 = (tile_h - nh) // 2
    canvas_l[y0 : y0 + nh, x0 : x0 + nw] = l_rs
    canvas_m[y0 : y0 + nh, x0 : x0 + nw] = m_rs
    return canvas_l, canvas_m


def poster_07_warhol_tortuga() -> Path:
    print(f"→ Construyendo 07_warhol_tortuga_1917 ({OUT_W}×{OUT_H}, interno {W}×{H}, S={S:.4f})...")
    # Papel crema cálido de museo (contrapunto luminoso al cuadríptico negro de la iguana)
    papel = np.full((OUT_H, OUT_W, 3), _rgb((248, 242, 229)), dtype=np.float32)

    plate = Image.open(DESCARGAS / "tortuga_1917.jpg").convert("RGB")
    p_arr = np.asarray(plate, dtype=np.float32)

    # Tres vistas ortogonales reales de la lámina 19 de Harvard MCZ (Samuel Garman, 1917)
    b1 = p_arr[200:1205, 495:1810]   # Vista 1: Dorsal
    b2 = p_arr[1220:1880, 445:1835]  # Vista 2: Perfil
    b3 = p_arr[1875:2945, 485:1840]  # Vista 3: Plastrón con "4476" pintado a mano

    l1, m1 = _aislar_tortuga(b1, 215.0)
    l2, m2 = _aislar_tortuga(b2, 214.0)
    l3, m3 = _aislar_tortuga(b3, 214.0)
    del plate, p_arr, b1, b2, b3

    margen_x = _sc(120)
    gap = _sc(28)
    tw = (W - 2 * margen_x - 2 * gap) // 3
    tw_total = 3 * tw + 2 * gap
    mx = (W - tw_total) // 2

    row_heights = [_sc(648), _sc(492), _sc(686)]  # Dorsal, Perfil (banda dinámica), Plastrón 4476 (monumental!)
    grid_y0 = _sc(588)
    row_ys = [
        grid_y0,
        grid_y0 + row_heights[0] + gap,
        grid_y0 + row_heights[0] + gap + row_heights[1] + gap,
    ]

    # Encajar las 3 vistas reales al tamaño exacto de cada fila
    vistas_tile = [
        _encajar_en_tile(l1, m1, tw, row_heights[0], pad_x=_sc(34), pad_y=_sc(36)),
        _encajar_en_tile(l2, m2, tw, row_heights[1], pad_x=_sc(28), pad_y=_sc(40)),
        _encajar_en_tile(l3, m3, tw, row_heights[2], pad_x=_sc(34), pad_y=_sc(38)),
    ]
    del l1, m1, l2, m2, l3, m3

    # Matriz 3×3: ninguna casilla vecina repite fondo ni relleno
    filas_paletas = [
        # Fila 1: Dorsal (1)
        [
            dict(tag="1·A", bg=(0, 196, 204), mid=(255, 224, 24), hi=(255, 252, 228), ink=(14, 14, 18), acc=(255, 42, 138), oa=(10, 8), om=(-4, 3), oh=(5, -3), ang=24, sf=0.14, uhi=0.71, rhi=0.16, inv=False),
            dict(tag="1·B", bg=(255, 42, 138), mid=(0, 212, 218), hi=(255, 249, 226), ink=(14, 14, 18), acc=(255, 224, 24), oa=(-10, 7), om=(5, -3), oh=(-4, 4), ang=38, sf=0.12, uhi=0.72, rhi=0.16, inv=False),
            dict(tag="1·C", bg=(255, 218, 16), mid=(255, 76, 48), hi=(255, 250, 232), ink=(16, 14, 22), acc=(0, 186, 204), oa=(9, -7), om=(-4, -4), oh=(5, 4), ang=16, sf=0.11, uhi=0.71, rhi=0.16, inv=False),
        ],
        # Fila 2: Perfil (2) — centro héroe sobre negro tinta!
        [
            dict(tag="2·A", bg=(255, 78, 52), mid=(14, 214, 210), hi=(255, 248, 226), ink=(14, 14, 18), acc=(255, 226, 28), oa=(-9, 8), om=(4, 3), oh=(-5, -3), ang=32, sf=0.12, uhi=0.70, rhi=0.16, inv=False),
            dict(tag="2·B", bg=(18, 18, 24), mid=(255, 222, 24), hi=(255, 252, 236), ink=(196, 12, 100), acc=(255, 42, 138), oa=(10, 8), om=(-4, -3), oh=(5, 3), ang=45, sf=0.0, uhi=0.72, rhi=0.15, inv=True),
            dict(tag="2·C", bg=(0, 198, 210), mid=(255, 58, 152), hi=(255, 250, 230), ink=(14, 14, 18), acc=(255, 224, 26), oa=(9, -8), om=(-5, 3), oh=(4, -4), ang=20, sf=0.13, uhi=0.70, rhi=0.16, inv=False),
        ],
        # Fila 3: Plastrón con el icónico "4476" pintado a mano (3)
        [
            dict(tag="3·A", bg=(255, 222, 22), mid=(255, 52, 146), hi=(255, 252, 232), ink=(14, 14, 18), acc=(0, 188, 204), oa=(10, 8), om=(-4, 3), oh=(4, -3), ang=28, sf=0.12, uhi=0.54, rhi=0.15, inv=False),
            dict(tag="3·B", bg=(0, 194, 206), mid=(255, 82, 48), hi=(255, 240, 68), ink=(12, 14, 20), acc=(255, 42, 138), oa=(-10, -7), om=(5, 3), oh=(-4, 3), ang=42, sf=0.14, uhi=0.54, rhi=0.15, inv=False),
            dict(tag="3·C", bg=(255, 42, 138), mid=(255, 224, 24), hi=(255, 254, 246), ink=(14, 12, 20), acc=(0, 208, 218), oa=(10, -7), om=(-4, -3), oh=(4, 4), ang=15, sf=0.12, uhi=0.54, rhi=0.15, inv=False),
        ],
    ]

    for r_idx, (ry, rh) in enumerate(zip(row_ys, row_heights)):
        tl, tm = vistas_tile[r_idx]
        for c_idx, p in enumerate(filas_paletas[r_idx]):
            cx = mx + c_idx * (tw + gap)
            tile = _serigrafia_panel(
                luma=tl,
                fg_mask=tm,
                bg_rgb=p["bg"],
                mid_rgb=p["mid"],
                hi_rgb=p["hi"],
                ink_rgb=p["ink"],
                accent_rgb=p["acc"],
                off_accent=_scxy(p["oa"]),
                off_mid=_scxy(p["om"]),
                off_hi=_scxy(p["oh"]),
                paso_trama=_scf(6.1),
                angulo_trama=p["ang"],
                umbral_hi=p["uhi"],
                rampa_hi=p["rhi"],
                fuerza_tinta=0.96,
                semitono_fondo=p["sf"],
                semilla=700 + r_idx * 10 + c_idx,
                peso_detalle=0.58,
                tinta_clave_en_negro=p["inv"],
            )
            papel[Y_PAD + ry : Y_PAD + ry + rh, cx : cx + tw] = tile
            del tile

    del vistas_tile
    # Grano orgánico de papel de museo (continuo sin costuras en todo OUT_W×OUT_H)
    papel = aplicar_grano(papel, fuerza=0.013, semilla=777)
    img = Image.fromarray((np.clip(papel, 0, 1) * 255).astype(np.uint8), mode="RGB")
    del papel
    draw = ImageDraw.Draw(img)

    tinta = (16, 16, 20)
    gris = (96, 90, 82)
    turquesa = (0, 178, 190)
    fucsia = (244, 34, 128)
    cadmio = (245, 196, 10)
    coral = (242, 70, 44)

    # Doble filete de galería en el borde superior
    draw.rectangle((mx, Y_PAD + _sc(108), mx + tw_total, Y_PAD + _sc(118)), fill=tinta)
    texto_espaciado(draw, (mx, Y_PAD + _sc(140)), "THE FACTORY  ·  SERIE DE REPETICIÓN  ·  GALÁPAGOS", _fuente("Jost-500-Medium.ttf", 25), gris, espacio=_scf(6))
    texto_espaciado(draw, (mx + tw_total, Y_PAD + _sc(140)), "LÁMINA 19 · HARVARD MCZ · 1917", _fuente("Jost-500-Medium.ttf", 25), fucsia, espacio=_scf(5), alinear="right")

    # Cabecera ultra contemporánea: «POP 4476» gigante centrado con precisión suiza + «CHELONOIDIS»
    f_pop = _fuente("Jost-500-Medium.ttf", 220)
    pop_esp = _scf(10)
    # Bloque de acento amarillo con POP 4476 perfectamente centrado
    box_yw = _sc(1230)
    cx_pop = mx + box_yw // 2
    draw.rectangle((mx, Y_PAD + _sc(214), mx + box_yw, Y_PAD + _sc(456)), fill=cadmio)
    texto_espaciado(draw, (cx_pop + _sc(10), Y_PAD + _sc(210 + 8)), "POP 4476", f_pop, turquesa, espacio=pop_esp, alinear="center")
    texto_espaciado(draw, (cx_pop - _sc(5), Y_PAD + _sc(210 - 4)), "POP 4476", f_pop, fucsia, espacio=pop_esp, alinear="center")
    texto_espaciado(draw, (cx_pop, Y_PAD + _sc(210)), "POP 4476", f_pop, tinta, espacio=pop_esp, alinear="center")

    # Panel derecho de cabecera negro tinta con nombre científico y etiqueta
    rx0 = mx + _sc(1260)
    draw.rectangle((rx0, Y_PAD + _sc(214), mx + tw_total, Y_PAD + _sc(456)), fill=tinta)
    texto_espaciado(draw, (rx0 + _sc(42), Y_PAD + _sc(248)), "CHELONOIDIS", _fuente("Jost-500-Medium.ttf", 84), (248, 242, 229), espacio=_scf(6))
    draw.line((rx0 + _sc(42), Y_PAD + _sc(356), mx + tw_total - _sc(42), Y_PAD + _sc(356)), fill=fucsia, width=_sc1(4))
    texto_espaciado(
        draw,
        (rx0 + _sc(42), Y_PAD + _sc(378)),
        "Tortuga gigante de Galápagos · Tríptico × 3",
        _fuente("OldStandard-Italic.ttf", 36),
        (248, 242, 229),
        espacio=_scf(0.5),
    )

    # Tira índice sobre la grilla 3×3
    y_idx = _sc(508)
    draw.line((mx, Y_PAD + y_idx, mx + tw_total, Y_PAD + y_idx), fill=tinta, width=_sc1(3))
    draw.line((mx, Y_PAD + y_idx + _sc(52), mx + tw_total, Y_PAD + y_idx + _sc(52)), fill=tinta, width=_sc1(3))
    f_idx = _fuente("Jost-500-Medium.ttf", 22)
    idx_esp = _scf(5)
    texto_espaciado(draw, (mx + _sc(8), Y_PAD + y_idx + _sc(14)), "I · DORSAL", f_idx, turquesa, espacio=idx_esp)
    texto_espaciado(draw, (mx + tw_total // 2, Y_PAD + y_idx + _sc(14)), "II · PERFIL", f_idx, coral, espacio=idx_esp, alinear="center")
    texto_espaciado(draw, (mx + tw_total - _sc(8), Y_PAD + y_idx + _sc(14)), "III · PLASTRÓN «4476»", f_idx, fucsia, espacio=idx_esp, alinear="right")

    # Etiquetas de prueba y marco fino en cada una de las 9 casillas
    f_tag = _fuente("Jost-500-Medium.ttf", 20)
    for r_idx, (ry, rh) in enumerate(zip(row_ys, row_heights)):
        for c_idx, p in enumerate(filas_paletas[r_idx]):
            cx = mx + c_idx * (tw + gap)
            # Marco negro rotundo estilo serigrafía enmarcada
            draw.rectangle((cx, Y_PAD + ry, cx + tw, Y_PAD + ry + rh), outline=tinta, width=_sc1(4))
            # Sello minimalista en esquina superior izquierda
            tag = p["tag"]
            draw.rectangle((cx + _sc(18), Y_PAD + ry + _sc(18), cx + _sc(96), Y_PAD + ry + _sc(52)), fill=tinta)
            texto_espaciado(draw, (cx + _sc(57), Y_PAD + ry + _sc(23)), tag, f_tag, (248, 242, 229), espacio=_scf(2), alinear="center")

    # Tira de muestra de paleta debajo de la grilla (3 columnas alineadas a la matriz)
    y_pal = row_ys[-1] + row_heights[-1] + _sc(54)
    pal_labels = [
        ("PRUEBA A", [turquesa, cadmio, coral, fucsia]),
        ("PRUEBA B", [fucsia, turquesa, tinta, coral]),
        ("PRUEBA C", [cadmio, coral, fucsia, turquesa]),
    ]
    f_pal = _fuente("Jost-500-Medium.ttf", 20)
    for c_idx, (lbl, cols) in enumerate(pal_labels):
        cx = mx + c_idx * (tw + gap)
        draw.line((cx, Y_PAD + y_pal, cx + tw, Y_PAD + y_pal), fill=tinta, width=_sc1(3))
        sx = cx
        for col in cols:
            draw.rectangle((sx, Y_PAD + y_pal + _sc(14), sx + _sc(38), Y_PAD + y_pal + _sc(38)), fill=col, outline=tinta, width=_sc1(1))
            sx += _sc(48)
        texto_espaciado(draw, (cx + tw, Y_PAD + y_pal + _sc(15)), lbl, f_pal, tinta, espacio=_scf(4), alinear="right")

    # Bloque editorial inferior
    yb = y_pal + _sc(86)
    bh = _sc(10)
    draw.rectangle((mx, Y_PAD + yb, mx + tw_total, Y_PAD + yb + bh), fill=tinta)
    draw.rectangle((mx, Y_PAD + yb, mx + _sc(540), Y_PAD + yb + bh), fill=turquesa)
    draw.rectangle((mx + _sc(540), Y_PAD + yb, mx + _sc(1080), Y_PAD + yb + bh), fill=cadmio)
    draw.rectangle((mx + _sc(1080), Y_PAD + yb, mx + _sc(1620), Y_PAD + yb + bh), fill=fucsia)
    draw.rectangle((mx + _sc(1620), Y_PAD + yb, mx + tw_total, Y_PAD + yb + bh), fill=coral)

    texto_espaciado(
        draw,
        (W // 2, Y_PAD + yb + _sc(52)),
        "Anatomía en serie del espécimen n.º 4476 · Chelonoidis",
        _fuente("OldStandard-Italic.ttf", 52),
        tinta,
        espacio=_scf(1.5),
        alinear="center",
    )
    texto_espaciado(
        draw,
        (W // 2, Y_PAD + yb + _sc(136)),
        "SAMUEL GARMAN · MEM. MUS. COMP. ZOÖL. (1917) · PLATE 19 · HARVARD MCZ / BHL · DOMINIO PÚBLICO",
        _fuente("Jost-400-Book.ttf", 21),
        gris,
        espacio=_scf(4),
        alinear="center",
    )

    yc = yb + _sc(210)
    draw.line((mx, Y_PAD + yc, mx + tw_total, Y_PAD + yc), fill=(180, 172, 158), width=_sc1(2))
    texto_espaciado(draw, (mx, Y_PAD + yc + _sc(26)), "INTERVENCIÓN", _fuente("Jost-500-Medium.ttf", 20), fucsia, espacio=_scf(4))
    draw.text(
        (mx + _sc(225), Y_PAD + yc + _sc(23)),
        "Serigrafía digital 4 tintas · Ben-Day rotado · Desregistro manual · Homenaje Pop Art",
        font=_fuente("OldStandard-Regular.ttf", 24),
        fill=tinta,
    )

    yf = H - _sc(102)
    texto_espaciado(draw, (mx, Y_PAD + yf), "USFQ · SOS GALÁPAGOS · CÓDIGO APACHE 2.0 · OBRA CC BY 4.0", _fuente("Jost-400-Book.ttf", 19), gris, espacio=_scf(3.5))
    texto_espaciado(draw, (mx + tw_total, Y_PAD + yf), "SERIE WARHOL · MATRIZ 3×3", _fuente("Jost-400-Book.ttf", 19), gris, espacio=_scf(3.5), alinear="right")

    out = OUT_DIR / "07_warhol_tortuga_1917.png"
    if IMPRENTA:
        img.save(out, dpi=(300, 300), compress_level=3)
    else:
        img.save(out, compress_level=3)
    return out


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    if not IMPRENTA:
        ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    hechos = []
    hechos.append(poster_06_warhol_iguana())
    gc.collect()
    hechos.append(poster_07_warhol_tortuga())
    gc.collect()
    modo = f"IMPRENTA ISO A ({OUT_W}×{OUT_H} @ 300 DPI)" if IMPRENTA else f"NORMAL ({OUT_W}×{OUT_H})"
    print(f"\n✓ Pósters Warhol generados [{modo}]:")
    for p in hechos:
        mb = p.stat().st_size / (1024 * 1024)
        if IMPRENTA:
            print(f"  - {p} ({mb:.1f} MB)")
        else:
            dest = ARTIFACTS_DIR / p.name
            shutil.copy2(p, dest)
            print(f"  - {p} ({mb:.1f} MB) -> copiado a {dest}")


if __name__ == "__main__":
    main()
