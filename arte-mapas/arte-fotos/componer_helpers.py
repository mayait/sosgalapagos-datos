# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Utilidades compartidas de composición editorial, grano de papel y tipografía para arte-fotos."""
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter, median_filter

AQUI = Path(__file__).resolve().parent
FUENTES = AQUI / "fuentes"
DESCARGAS = AQUI / "descargas"
TRABAJO = AQUI / "trabajo"
SALIDAS = AQUI / "salidas"


def cargar_fuente(nombre: str, tam: int) -> ImageFont.FreeTypeFont:
    p = FUENTES / nombre
    if p.exists():
        return ImageFont.truetype(str(p), tam)
    return ImageFont.load_default(size=tam)


def texto_espaciado(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    texto: str,
    fuente: ImageFont.FreeTypeFont,
    fill,
    espacio: float = 2.0,
    alinear: str = "left",
) -> float:
    """Dibuja texto con tracking (espaciado entre letras) real, esencial para estética editorial."""
    anchos = []
    for ch in texto:
        bb = draw.textbbox((0, 0), ch, font=fuente)
        anchos.append(draw.textlength(ch, font=fuente) if hasattr(draw, "textlength") else (bb[2] - bb[0]))
    total = sum(anchos) + espacio * max(0, len(texto) - 1)
    x, y = xy
    if alinear == "center":
        x -= total / 2.0
    elif alinear == "right":
        x -= total
    for ch, w in zip(texto, anchos):
        draw.text((x, y), ch, font=fuente, fill=fill)
        x += w + espacio
    return total


def grano_papel(h: int, w: int, fuerza: float = 0.018, semilla: int = 42, sigma: float = 0.65) -> np.ndarray:
    """Genera grano orgánico tipo papel de algodón en float32 centrado en 0."""
    rng = np.random.default_rng(semilla)
    n = rng.standard_normal((h, w)).astype(np.float32)
    if sigma > 0:
        n = gaussian_filter(n, sigma=sigma)
        n /= max(float(n.std()), 1e-6)
    return n * fuerza


def aplicar_grano(rgb_f: np.ndarray, fuerza: float = 0.018, semilla: int = 42) -> np.ndarray:
    h, w, _ = rgb_f.shape
    g = grano_papel(h, w, fuerza=fuerza, semilla=semilla)[:, :, None]
    return np.clip(rgb_f + g, 0.0, 1.0)


def limpiar_polvo_placa(gris_u8: np.ndarray, umbral: float = 42.0, radio: int = 5) -> np.ndarray:
    """Suaviza pelos y motas finas de placas de vidrio sin emborronar texturas reales."""
    med = median_filter(gris_u8, size=radio)
    diff = np.abs(gris_u8.astype(np.float32) - med.astype(np.float32))
    out = gris_u8.copy()
    mask = diff > umbral
    out[mask] = med[mask]
    return out


def normalizar_contraste(arr_f: np.ndarray, p_bajo: float = 1.0, p_alto: float = 99.0) -> np.ndarray:
    lo = float(np.percentile(arr_f, p_bajo))
    hi = float(np.percentile(arr_f, p_alto))
    if hi <= lo:
        return arr_f
    return np.clip((arr_f - lo) / (hi - lo), 0.0, 1.0)


def duotono(gris_f: np.ndarray, sombra_rgb, luz_rgb, gamma: float = 1.0) -> np.ndarray:
    t = np.clip(gris_f, 0.0, 1.0) ** gamma
    s = np.asarray(sombra_rgb, dtype=np.float32)[None, None, :]
    l = np.asarray(luz_rgb, dtype=np.float32)[None, None, :]
    return s * (1.0 - t[:, :, None]) + l * t[:, :, None]


def tritono(gris_f: np.ndarray, sombra_rgb, medio_rgb, luz_rgb, punto_medio: float = 0.5) -> np.ndarray:
    t = np.clip(gris_f, 0.0, 1.0)
    s = np.asarray(sombra_rgb, dtype=np.float32)[None, None, :]
    m = np.asarray(medio_rgb, dtype=np.float32)[None, None, :]
    l = np.asarray(luz_rgb, dtype=np.float32)[None, None, :]
    a = np.clip(t / max(punto_medio, 1e-4), 0.0, 1.0)[:, :, None]
    b = np.clip((t - punto_medio) / max(1.0 - punto_medio, 1e-4), 0.0, 1.0)[:, :, None]
    low = s * (1.0 - a) + m * a
    high = m * (1.0 - b) + l * b
    return np.where((t < punto_medio)[:, :, None], low, high)


def ajustar_cover(img: Image.Image, target_w: int, target_h: int, ax: float = 0.5, ay: float = 0.5) -> Image.Image:
    """Recorta y redimensiona tipo CSS object-fit: cover con ancla (ax, ay)."""
    sw, sh = img.size
    scale = max(target_w / sw, target_h / sh)
    nw, nh = int(round(sw * scale)), int(round(sh * scale))
    resized = img.resize((nw, nh), Image.Resampling.LANCZOS)
    x0 = int(round((nw - target_w) * ax))
    y0 = int(round((nh - target_h) * ay))
    return resized.crop((x0, y0, x0 + target_w, y0 + target_h))


def dibujar_rosa_nautica(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, color, ancho: int = 2):
    """Rosa náutica minimalista de línea fina."""
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), outline=color, width=max(1, ancho // 2))
    draw.ellipse((cx - r * 0.72, cy - r * 0.72, cx + r * 0.72, cy + r * 0.72), outline=color, width=1)
    for dx, dy, largo in [(0, -1, 1.18), (0, 1, 1.08), (-1, 0, 1.08), (1, 0, 1.08)]:
        draw.line((cx, cy, cx + dx * r * largo, cy + dy * r * largo), fill=color, width=ancho)
    # Punta norte sólida
    punta = [(cx, cy - r * 1.18), (cx - r * 0.14, cy - r * 0.35), (cx, cy - r * 0.5), (cx + r * 0.14, cy - r * 0.35)]
    draw.polygon(punta, fill=color)
    # Diagonales cortas
    d = 0.7071 * r * 0.85
    draw.line((cx - d, cy - d, cx + d, cy + d), fill=color, width=1)
    draw.line((cx - d, cy + d, cx + d, cy - d), fill=color, width=1)


def dibujar_marcas_registro(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], color, largo: int = 26, sep: int = 16, ancho: int = 2):
    """Marcas sutiles de imprenta/archivo en las esquinas de una ventana fotográfica."""
    x0, y0, x1, y1 = box
    # NO
    draw.line((x0 - sep - largo, y0, x0 - sep, y0), fill=color, width=ancho)
    draw.line((x0, y0 - sep - largo, x0, y0 - sep), fill=color, width=ancho)
    # NE
    draw.line((x1 + sep, y0, x1 + sep + largo, y0), fill=color, width=ancho)
    draw.line((x1, y0 - sep - largo, x1, y0 - sep), fill=color, width=ancho)
    # SO
    draw.line((x0 - sep - largo, y1, x0 - sep, y1), fill=color, width=ancho)
    draw.line((x0, y1 + sep, x0, y1 + sep + largo), fill=color, width=ancho)
    # SE
    draw.line((x1 + sep, y1, x1 + sep + largo, y1), fill=color, width=ancho)
    draw.line((x1, y1 + sep, x1, y1 + sep + largo), fill=color, width=ancho)
