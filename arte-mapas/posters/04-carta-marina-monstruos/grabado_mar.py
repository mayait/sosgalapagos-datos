# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia: Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).

"""Grabado marino estilo Olaus Magnus (1539): oleaje a buril, remolinos, rumbos y grano de papel.

Todo el trazo marino se genera por código a resolución nativa (300 ppp) con grosor
ahusado en los extremos (huella de buril sobre cobre/madera), evitando ruido digital
o patrones mecánicos repetitivos.
"""

from __future__ import annotations

import math
from typing import Iterable

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage


def _dibujar_arco_buril(
    draw: ImageDraw.ImageDraw,
    pts: list[tuple[float, float]],
    grosor_max: float,
    color: tuple[int, int, int, int],
) -> None:
    """Dibuja un trazo curvo ahusado en los extremos, imitando la entrada y salida del buril."""
    n = len(pts)
    if n < 2:
        return
    # Dividir en segmentos con grosor que crece en el centro y se afina en las puntas
    for i in range(n - 1):
        t = (i + 0.5) / (n - 1)
        perfil = math.sin(math.pi * t) ** 0.75
        w = max(1, int(round(grosor_max * (0.28 + 0.72 * perfil))))
        draw.line([pts[i], pts[i + 1]], fill=color, width=w)


def generar_oleaje_y_remolinos(
    width: int,
    height: int,
    tierra_mask: np.ndarray,
    zonas_limpias: list[tuple[int, int, int, int]] | None = None,
    remolinos: list[tuple[float, float, float]] | None = None,
    modo: str = "color",
    seed: int = 1539,
) -> Image.Image:
    """Genera una capa RGBA con el oleaje grabado al estilo de la Carta marina (1539).

    - zonas_limpias: lista de cajas (x0, y0, x1, y1) donde el oleaje se atenúa (cartelas, rosa).
    - remolinos: lista de (cx_frac, cy_frac, radio_px) para vórtices grabados en el mar.
    """
    rng = np.random.default_rng(seed)
    escala = width / 12500.0
    capa = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(capa)

    if modo == "color":
        tinta_base = (52, 74, 68)
        tinta_suave = (68, 92, 85)
    else:
        tinta_base = (68, 50, 35)
        tinta_suave = (92, 72, 52)

    # Distancia a la costa para no superponer olas sobre tierra ni sobre los 5 anillos costeros
    dist_costa = ndimage.distance_transform_edt(~tierra_mask)
    min_dist_costa = 72.0 * escala

    # Máscara rápida de exclusión de zonas de cartelas/rosa
    excl = np.zeros((height, width), dtype=bool)
    if zonas_limpias:
        for (x0, y0, x1, y1) in zonas_limpias:
            excl[max(0, y0):min(height, y1), max(0, x0):min(width, x1)] = True

    # --- 1) GRUPOS RÍTMICOS DE OLAS CURVAS DE BURIL ---
    # Al estilo de Olaus Magnus: mechones de 3-4 trazos paralelos ondulados repartidos
    # en filas orgánicas escalonadas, dejando respirar el mar entre grupos.
    paso_y = int(round(135.0 * escala))
    paso_x = int(round(420.0 * escala))
    margen = int(round(80.0 * escala))

    fila_idx = 0
    for y_nom in range(margen, height - margen, max(16, paso_y)):
        fila_idx += 1
        offset_x = (paso_x // 2) if (fila_idx % 2 == 1) else 0
        for x_nom in range(margen + offset_x, width - margen, max(40, paso_x)):
            # Desplazamiento orgánico
            cx = int(x_nom + rng.uniform(-0.28, 0.28) * paso_x)
            cy = int(y_nom + rng.uniform(-0.28, 0.28) * paso_y)
            if cx < margen or cx >= width - margen or cy < margen or cy >= height - margen:
                continue
            if dist_costa[cy, cx] < min_dist_costa:
                continue
            if excl[cy, cx]:
                continue
            # Dejar ~22% de huecos serenos para que el mar respire y no sature
            if rng.random() < 0.22:
                continue

            # Longitud y amplitud de la familia de olas
            largo = rng.uniform(195.0, 340.0) * escala
            n_crestas = int(rng.choice([2, 3, 3, 4]))
            amp = rng.uniform(6.5, 13.5) * escala
            n_lineas = int(rng.choice([2, 3, 3]))
            sep_v = rng.uniform(10.5, 15.0) * escala
            fase0 = rng.uniform(0.0, 2.0 * math.pi)
            inclin = rng.uniform(-0.025, 0.025)

            for il in range(n_lineas):
                # Cada línea del mechón es un poco más corta y ligera que la principal
                factor_l = 1.0 - 0.16 * abs(il - (n_lineas - 1) * 0.5)
                l_cur = largo * factor_l
                y_off = (il - (n_lineas - 1) * 0.5) * sep_v
                opac = int(round((86 - 16 * il) * rng.uniform(0.82, 1.08)))
                grosor = max(1.0, (2.6 - 0.45 * il) * escala)
                col = (*tinta_base, opac) if il == 0 else (*tinta_suave, opac)

                # Muestrear puntos de la ola con crestas ligeramente puntiagudas (talla en madera)
                n_pts = 18
                pts: list[tuple[float, float]] = []
                valido = True
                for k in range(n_pts):
                    u = k / (n_pts - 1)  # 0..1
                    px = cx + (u - 0.5) * l_cur
                    env = math.sin(math.pi * u) ** 0.65
                    # Forma de ola ligeramente trocoidal (crestas más vivas, senos suaves)
                    ang = u * n_crestas * 2.0 * math.pi + fase0
                    ola = (math.sin(ang) + 0.22 * math.sin(2.0 * ang)) * amp * env
                    py = cy + y_off + ola + (u - 0.5) * l_cur * inclin
                    ix, iy = int(round(px)), int(round(py))
                    if ix < 0 or ix >= width or iy < 0 or iy >= height or dist_costa[iy, ix] < min_dist_costa * 0.72:
                        valido = False
                        break
                    pts.append((px, py))
                if valido and len(pts) >= 4:
                    _dibujar_arco_buril(draw, pts, grosor, col)

    # --- 2) REMOLINOS MARINOS GRABADOS (ESTILO MAELSTROM DE OLAUS MAGNUS) ---
    if remolinos is None:
        remolinos = [
            (0.11, 0.56, 170.0 * escala),
            (0.88, 0.22, 155.0 * escala),
            (0.24, 0.84, 150.0 * escala),
            (0.75, 0.87, 145.0 * escala),
        ]
    for rcx_f, rcy_f, r_max in remolinos:
        rcx = rcx_f * width
        rcy = rcy_f * height
        ix, iy = int(round(rcx)), int(round(rcy))
        if 0 <= ix < width and 0 <= iy < height and (dist_costa[iy, ix] < min_dist_costa * 1.4 or excl[iy, ix]):
            continue
        # Dos brazos espirales entrelazados con trazos entrecortados de buril
        for brazo in range(3):
            ang0 = brazo * (2.0 * math.pi / 3.0) + rng.uniform(-0.2, 0.2)
            # Espiral de 2.4 vueltas en arcos cortos
            n_arcos = 9
            for ia in range(n_arcos):
                t0 = 0.08 + (ia / n_arcos) * 0.88
                t1 = t0 + 0.075
                pts_s: list[tuple[float, float]] = []
                for k in range(14):
                    t = t0 + (t1 - t0) * (k / 13.0)
                    r = r_max * (t ** 1.15)
                    ang = ang0 + t * 2.5 * 2.0 * math.pi
                    # Ligero achatamiento horizontal (perspectiva de superficie del mar)
                    px = rcx + r * math.cos(ang) * 1.25
                    py = rcy + r * math.sin(ang) * 0.72
                    pts_s.append((px, py))
                opac = int(round(105 * (1.0 - 0.45 * t0)))
                gros = max(1.0, (2.8 - 1.1 * t0) * escala)
                _dibujar_arco_buril(draw, pts_s, gros, (*tinta_base, opac))

    return capa


def dibujar_rumbos_portulanos(
    width: int,
    height: int,
    tierra_mask: np.ndarray,
    centros: list[tuple[float, float]],
    modo: str = "color",
) -> Image.Image:
    """Dibuja la red de 32 líneas de rumbo portulanas desde la rosa y nodos secundarios."""
    escala = width / 12500.0
    capa = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(capa)

    if modo == "color":
        col_cardinal = (128, 56, 40, 72)   # rojo óxido muy sutil
        col_colateral = (54, 74, 68, 58)   # verde-sepia fino
        col_cuarto = (62, 78, 72, 34)      # línea casi imperceptible
    else:
        col_cardinal = (62, 42, 26, 76)
        col_colateral = (78, 58, 38, 52)
        col_cuarto = (95, 75, 52, 30)

    diag = math.hypot(width, height) * 1.2
    w_card = max(1, int(round(2.0 * escala)))
    w_col = max(1, int(round(1.3 * escala)))
    w_cuar = max(1, int(round(1.0 * escala)))

    for idx_c, (cx_f, cy_f) in enumerate(centros):
        cx, cy = cx_f * width, cy_f * height
        n_dirs = 32 if idx_c == 0 else 16
        for k in range(n_dirs):
            ang = k * (2.0 * math.pi / n_dirs)
            # Evitar rayar justo el centro donde va la rosa
            r0 = (280.0 if idx_c == 0 else 40.0) * escala
            x0 = cx + r0 * math.cos(ang)
            y0 = cy + r0 * math.sin(ang)
            x1 = cx + diag * math.cos(ang)
            y1 = cy + diag * math.sin(ang)

            if idx_c == 0:
                if k % 8 == 0:
                    col, w = col_cardinal, w_card
                elif k % 4 == 0:
                    col, w = col_colateral, w_col
                else:
                    col, w = col_cuarto, w_cuar
            else:
                col = col_cuarto
                w = w_cuar
            draw.line([(x0, y0), (x1, y1)], fill=col, width=w)

    # Borrar las líneas de rumbo sobre la tierra firme de las islas
    arr = np.array(capa, dtype=np.uint8)
    arr[tierra_mask, 3] = 0
    return Image.fromarray(arr, mode="RGBA")


def dibujar_estela_monstruo(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    ancho: float,
    alto: float,
    escala: float,
    modo: str = "color",
) -> None:
    """Dibuja 3 arcos grabados de espuma/oleaje alrededor del monstruo para integrarlo en el mar."""
    col = (48, 68, 62, 105) if modo == "color" else (62, 44, 28, 108)
    for il in range(3):
        rx = ancho * (0.42 + 0.08 * il)
        ry = alto * (0.20 + 0.06 * il)
        y_base = cy + alto * (0.28 + 0.09 * il)
        pts = []
        for k in range(18):
            u = k / 17.0
            ang = math.pi * (0.12 + 0.76 * u)
            px = cx + rx * math.cos(ang)
            py = y_base + ry * math.sin(ang) * 0.48 + math.sin(u * 5.0 * math.pi) * 3.5 * escala
            pts.append((px, py))
        _dibujar_arco_buril(draw, pts, max(1.2, (2.6 - 0.5 * il) * escala), col)


def aplicar_textura_papel(
    img_rgb: np.ndarray,
    fuerza: float = 1.0,
    seed: int = 1899,
) -> np.ndarray:
    """Aplica grano táctil de papel de algodón antiguo y leve pátina en los bordes.

    Opera por franjas horizontales para mantener bajo el consumo de memoria incluso en A0.
    """
    h, w, _ = img_rgb.shape
    rng = np.random.default_rng(seed)

    # 1) Manchas muy sutiles de envejecimiento (baja frecuencia a 1/16)
    sh, sw = max(64, h // 16), max(64, w // 16)
    low = rng.normal(0.0, 1.0, (sh, sw)).astype(np.float32)
    low = ndimage.gaussian_filter(low, sigma=9.0)
    low = low / (np.std(low) + 1e-6)
    low_im = Image.fromarray(low)

    # 2) Fibra media de papel verjurado / algodón (1/4 de resolución)
    mh, mw = max(128, h // 4), max(128, w // 4)
    mid = rng.normal(0.0, 1.0, (mh, mw)).astype(np.float32)
    mid = ndimage.gaussian_filter(mid, sigma=(0.9, 1.8))
    mid = mid / (np.std(mid) + 1e-6)
    mid_im = Image.fromarray(mid)

    # 3) Procesar en 8 franjas horizontales in-place para ahorrar >2 GB en A0
    out = img_rgb.copy()
    xx = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
    xx2 = xx * xx * 0.72
    n_bandas = 8
    for ib in range(n_bandas):
        y0 = ib * h // n_bandas
        y1 = (ib + 1) * h // n_bandas
        bh = y1 - y0
        ly0, ly1 = y0 * sh / h, y1 * sh / h
        my0, my1 = y0 * mh / h, y1 * mh / h
        low_b = np.array(
            low_im.resize((w, bh), Image.Resampling.BILINEAR, box=(0, ly0, sw, ly1)),
            dtype=np.float32,
        )
        mid_b = np.array(
            mid_im.resize((w, bh), Image.Resampling.BILINEAR, box=(0, my0, mw, my1)),
            dtype=np.float32,
        )
        yy = np.linspace(-1.0 + 2.0 * y0 / h, -1.0 + 2.0 * y1 / h, bh, dtype=np.float32)[:, None]
        r2 = np.clip(xx2 + yy * yy * 0.72, 0.0, 1.5)
        vig = np.clip((r2 - 0.52) * 11.0, 0.0, 9.0) * fuerza
        delta = (low_b * 4.2 + mid_b * 3.1) * fuerza

        band = out[y0:y1].astype(np.float32)
        band[..., 0] = np.clip(band[..., 0] + delta * 0.92 - vig * 0.55, 0, 255)
        band[..., 1] = np.clip(band[..., 1] + delta * 0.96 - vig * 0.75, 0, 255)
        band[..., 2] = np.clip(band[..., 2] + delta * 1.08 - vig * 1.05, 0, 255)
        out[y0:y1] = band.astype(np.uint8)
    return out
