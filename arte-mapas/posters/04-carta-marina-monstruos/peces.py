# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia: Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).

"""Extracción limpia de las litografías de Garman (1899) a resolución nativa.

Separa cada pez de su papel crema antiguo mediante un mateado híbrido de dos capas:
1) Máscara interior opaca del cuerpo (preserva ojos blancos, placas luminosas y
   pigmentos claros de las cromolitografías).
2) Alfa óptica de tinta fina fuera del cuerpo (preserva barbillones, dientes de aguja,
   radios de aletas y punteado litográfico sin halos claros).
Además corrige el pliegue central en las láminas desplegables (Plates G e I).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage


def _sanar_pliegue(arr: np.ndarray, pliegue_x_frac: float) -> np.ndarray:
    """Corrige la sombra vertical del doblez en láminas desplegables (Plates G e I).

    Mide el perfil de oscurecimiento del pliegue en las franjas de papel en blanco
    arriba y abajo del pez, y lo compensa en toda la columna; luego repara la
    arista central de unos pocos píxeles por interpolación horizontal suave.
    """
    h, w, _ = arr.shape
    cx = int(round(pliegue_x_frac * w))
    half = max(36, int(w * 0.028))
    x0 = max(0, cx - half)
    x1 = min(w, cx + half)
    if x1 - x0 < 10:
        return arr

    out = arr.astype(np.float32).copy()
    # Buscar la columna más oscura real cerca de cx en el papel superior/inferior
    band_top = out[:max(20, int(h * 0.10)), x0:x1, :]
    band_bot = out[min(h - 20, int(h * 0.90)):, x0:x1, :]
    paper_strip = np.concatenate([band_top, band_bot], axis=0)
    col_profile = np.median(paper_strip, axis=0)  # (band_w, 3)

    # Referencia de papel sano a izquierda y derecha del pliegue
    ref_l = np.median(out[:max(20, int(h * 0.12)), max(0, x0 - 40):x0, :], axis=(0, 1))
    ref_r = np.median(out[:max(20, int(h * 0.12)), x1:min(w, x1 + 40), :], axis=(0, 1))
    t = np.linspace(0.0, 1.0, x1 - x0, dtype=np.float32)[:, None]
    ref_profile = ref_l[None, :] * (1.0 - t) + ref_r[None, :] * t

    # Compensar sombra del doblez (sin pasarse ni generar NaN)
    gain = np.clip(ref_profile / np.maximum(col_profile, 40.0), 0.95, 1.85)
    out[:, x0:x1, :] = np.clip(out[:, x0:x1, :] * gain[None, :, :], 0.0, 255.0)

    # Localizar la arista exacta del doblez (columna con mayor ganancia)
    seam_rel = int(np.argmax(gain.mean(axis=1)))
    seam_x = x0 + seam_rel
    # Suavizar la estrecha grieta central (±7 px) interpolando izquierda-derecha
    gap = 7
    gx0 = max(2, seam_x - gap)
    gx1 = min(w - 2, seam_x + gap + 1)
    l_edge = np.median(out[:, max(0, gx0 - 5):gx0, :], axis=1, keepdims=True)
    r_edge = np.median(out[:, gx1:min(w, gx1 + 5), :], axis=1, keepdims=True)
    ti = np.linspace(0.0, 1.0, gx1 - gx0, dtype=np.float32)[None, :, None]
    interp = l_edge * (1.0 - ti) + r_edge * ti
    win = np.maximum(0.0, np.sin(np.linspace(0.0, np.pi, gx1 - gx0, dtype=np.float32)))[None, :, None] ** 0.7
    out[:, gx0:gx1, :] = out[:, gx0:gx1, :] * (1.0 - win) + interp * win
    return np.clip(out, 0, 255).astype(np.uint8)


def _estimar_papel_local(rgb: np.ndarray) -> np.ndarray:
    """Estima el color del papel crema de fondo de forma robusta y suave."""
    # Usar percentiles altos en bloques para ignorar la figura del pez
    h, w, _ = rgb.shape
    # Muestrear el perímetro exterior (borde de 8% o 30 px)
    b = max(18, min(50, int(min(h, w) * 0.06)))
    border_pixels = np.concatenate([
        rgb[:b, :, :].reshape(-1, 3),
        rgb[-b:, :, :].reshape(-1, 3),
        rgb[:, :b, :].reshape(-1, 3),
        rgb[:, -b:, :].reshape(-1, 3),
    ], axis=0)
    # Tomar mediana de los píxeles más claros (descarta cualquier mota o borde oscuro)
    lum = border_pixels.mean(axis=1)
    good = border_pixels[lum > np.percentile(lum, 35)]
    base_rgb = np.median(good, axis=0).astype(np.float32)

    # Estimar variación espacial muy suave (iluminación del escáner) con grilla gruesa
    gy, gx = 6, 8
    grid = np.zeros((gy, gx, 3), dtype=np.float32)
    for iy in range(gy):
        y0, y1 = iy * h // gy, (iy + 1) * h // gy
        for ix in range(gx):
            x0, x1 = ix * w // gx, (ix + 1) * w // gx
            patch = rgb[y0:y1, x0:x1].reshape(-1, 3)
            pl = patch.mean(axis=1)
            # Solo si el bloque tiene suficiente papel claro
            p85 = np.percentile(pl, 85)
            if p85 > base_rgb.mean() - 18:
                top = patch[pl >= np.percentile(pl, 78)]
                grid[iy, ix] = np.median(top, axis=0)
            else:
                grid[iy, ix] = base_rgb
    # Interpolar grilla gruesa con zoom bicúbico
    bg = np.stack([
        np.array(Image.fromarray(grid[..., ch]).resize((w, h), Image.Resampling.BICUBIC), dtype=np.float32)
        for ch in range(3)
    ], axis=2)
    return np.clip(bg, 160.0, 255.0)


def extraer_pez(
    jp2_path: Path,
    spec: dict[str, Any],
    out_rgba: Path,
) -> dict[str, Any]:
    """Extrae un pez en RGBA a resolución nativa de escaneo y devuelve sus medidas."""
    im = Image.open(jp2_path).convert("RGB")
    ow, oh = im.size
    x0f, y0f, x1f, y1f = spec["crop"]
    x0, y0 = int(round(x0f * ow)), int(round(y0f * oh))
    x1, y1 = int(round(x1f * ow)), int(round(y1f * oh))
    crop_im = im.crop((x0, y0, x1, y1))
    arr = np.array(crop_im, dtype=np.uint8)

    # 1) Sanar pliegue si es lámina desplegable
    if spec.get("pliegue_x") is not None:
        rel_px = (spec["pliegue_x"] - x0f) / (x1f - x0f)
        arr = _sanar_pliegue(arr, rel_px)

    h, w, _ = arr.shape
    bg = _estimar_papel_local(arr)

    # 2) Blanquear zonas excluidas (números de figura, diagramas vecinos) con color papel
    for ex in spec.get("excluir", []):
        ex0, ey0, ex1, ey1 = ex
        px0, py0 = int(round(ex0 * w)), int(round(ey0 * h))
        px1, py1 = int(round(ex1 * w)), int(round(ey1 * h))
        arr[py0:py1, px0:px1] = bg[py0:py1, px0:px1].astype(np.uint8)

    # 3) Diferencia respecto al papel local (luminancia + croma)
    arr_f = arr.astype(np.float32)
    diff = bg - arr_f  # positivo donde hay tinta más oscura que el papel
    lum_diff = 0.299 * diff[..., 0] + 0.587 * diff[..., 1] + 0.114 * diff[..., 2]
    # Distancia cromática (crucial para aletas rojizas/amarillas claras en Plates A, H, K)
    bg_chroma = bg - bg.mean(axis=2, keepdims=True)
    px_chroma = arr_f - arr_f.mean(axis=2, keepdims=True)
    chroma_dist = np.linalg.norm(px_chroma - bg_chroma, axis=2)

    # Señal combinada de tinta/pigmento
    ink_signal = np.maximum(lum_diff, chroma_dist * 0.85)

    # 4) Construir máscara de tinta conectada principal (descarta motas de papel aisladas)
    # Umbral suave para detectar trazo real vs grano de papel (papel tiene sigma ~3-4)
    strong = ink_signal > 16.0
    # Cerrar huecos pequeños en contornos del cuerpo para detectar interior opaco
    yy, xx = np.ogrid[-4:5, -4:5]
    struct = (xx * xx + yy * yy) <= 16
    closed = ndimage.binary_closing(strong, structure=struct)

    # Quedarnos con la componente principal + componentes cercanas (aletas/barbillones finos)
    labels, num_lab = ndimage.label(closed, structure=np.ones((3, 3), dtype=int))
    if num_lab > 0:
        counts = np.bincount(labels.ravel())
        counts[0] = 0
        main_idx = int(np.argmax(counts))
        main_mask = (labels == main_idx)
        # Incluir cualquier componente mediana/pequeña que esté cerca del cuerpo principal
        dil_near = ndimage.binary_dilation(main_mask, iterations=18)
        near_labels = np.unique(labels[dil_near])
        keep = main_mask.copy()
        for lid in near_labels:
            if lid == 0 or lid == main_idx:
                continue
            if counts[lid] < 12:
                continue
            keep |= (labels == lid)
    else:
        keep = strong

    # Rellenar SOLO agujeros internos pequeños (ojos, placas luminosas, escamas claras),
    # nunca grandes huecos de agua atrapados entre aletas filamentosas y el cuerpo (p. ej. Bathypterois)
    all_filled = ndimage.binary_fill_holes(keep)
    holes = all_filled & (~keep)
    h_lab, h_num = ndimage.label(holes)
    body_filled = keep.copy()
    if h_num > 0:
        h_counts = np.bincount(h_lab.ravel())
        max_hole = max(4500, int(keep.sum() * 0.045))
        small_holes = np.where((np.arange(len(h_counts)) > 0) & (h_counts <= max_hole))[0]
        if len(small_holes) > 0:
            body_filled |= np.isin(h_lab, small_holes)
    body_core = ndimage.binary_erosion(body_filled, iterations=2)
    # Mantener rellenos los pequeños huecos dentro de body_core
    c_filled = ndimage.binary_fill_holes(body_core)
    c_holes = c_filled & (~body_core)
    ch_lab, ch_num = ndimage.label(c_holes)
    if ch_num > 0:
        ch_counts = np.bincount(ch_lab.ravel())
        max_hole = max(4500, int(keep.sum() * 0.045))
        small_ch = np.where((np.arange(len(ch_counts)) > 0) & (ch_counts <= max_hole))[0]
        if len(small_ch) > 0:
            body_core |= np.isin(ch_lab, small_ch)

    # 5) Calcular alfa híbrida:
    # - Dentro de body_core: alfa = 1.0 (opaco, preserva ojos/brillos claros)
    # - Alrededor (hasta 38 px fuera de body_filled): alfa óptica continua por señal de tinta
    #   (cubre barbillones larguísimos como el de Dactylostomias y radios de Bathypterois)
    near_fish = ndimage.binary_dilation(body_filled, iterations=38)
    # Rampa suave de opacidad para trazos finos (de señal 8 -> 0 hasta señal 44 -> 1)
    fine_alpha = np.clip((ink_signal - 8.0) / 36.0, 0.0, 1.0)
    fine_alpha = np.where(near_fish, fine_alpha, 0.0)

    # Suavizar el borde del cuerpo opaco
    body_alpha = ndimage.gaussian_filter(body_core.astype(np.float32), sigma=1.6)
    alpha = np.maximum(body_alpha, fine_alpha)
    alpha = np.clip(alpha, 0.0, 1.0)

    # Si es lámina desplegable con pliegue, limpiar cualquier lengüeta de sombra del lomo
    # que sobresalga por encima o por debajo de la silueta del pez en la banda del doblez
    if spec.get("pliegue_x") is not None:
        rel_px = (spec["pliegue_x"] - x0f) / (x1f - x0f)
        cx_p = int(round(rel_px * w))
        band = max(140, int(w * 0.052))
        xl_ref = max(0, cx_p - band - 60)
        xr_ref = min(w, cx_p + band + 60)
        # Medir silueta del pez a izquierda y derecha limpias del doblez
        ys_l = np.where(body_core[:, xl_ref:max(xl_ref + 1, cx_p - band)].any(axis=1))[0]
        ys_r = np.where(body_core[:, min(w - 1, cx_p + band):xr_ref].any(axis=1))[0]
        if len(ys_l) > 0 and len(ys_r) > 0:
            y_top_l, y_bot_l = int(ys_l.min()), int(ys_l.max())
            y_top_r, y_bot_r = int(ys_r.min()), int(ys_r.max())
            gx0 = max(0, cx_p - band)
            gx1 = min(w, cx_p + band)
            for gx in range(gx0, gx1):
                t = (gx - gx0) / max(1, gx1 - gx0 - 1)
                yt = int(round(y_top_l * (1.0 - t) + y_top_r * t)) - 6
                yb = int(round(y_bot_l * (1.0 - t) + y_bot_r * t)) + 6
                if yt > 0:
                    alpha[:yt, gx] = 0.0
                if yb < h:
                    alpha[yb:, gx] = 0.0

    # 6) Descontaminación de color en bordes semitransparentes (elimina el halo crema)
    # Donde alpha está entre 0.05 y 0.95, el píxel escaneado es mezcla de tinta y papel:
    # C_obs = alpha * C_ink + (1 - alpha) * C_bg  =>  C_ink = (C_obs - (1 - alpha) * C_bg) / alpha
    a_safe = np.maximum(alpha, 0.18)[..., None]
    decont = (arr_f - (1.0 - alpha[..., None]) * bg) / a_safe
    decont = np.clip(decont, 0.0, 255.0)
    # Mezclar suavemente hacia el color descontaminado solo en bordes exteriores (fuera de body_core)
    edge_weight = np.clip(1.0 - body_alpha, 0.0, 1.0)[..., None]
    rgb_clean = arr_f * (1.0 - edge_weight) + decont * edge_weight

    # 7) Recortar al bounding box ajustado de alfa > 0.05 (con 12 px de margen)
    ys, xs = np.where(alpha > 0.08)
    pad = 14
    ty0, ty1 = max(0, int(ys.min()) - pad), min(h, int(ys.max()) + pad + 1)
    tx0, tx1 = max(0, int(xs.min()) - pad), min(w, int(xs.max()) + pad + 1)

    rgba = np.zeros((ty1 - ty0, tx1 - tx0, 4), dtype=np.uint8)
    rgba[..., :3] = np.clip(rgb_clean[ty0:ty1, tx0:tx1], 0, 255).astype(np.uint8)
    rgba[..., 3] = np.clip(alpha[ty0:ty1, tx0:tx1] * 255.0, 0, 255).astype(np.uint8)

    out_rgba.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(rgba, mode="RGBA").save(out_rgba, compress_level=3)

    return {
        "id": spec["id"],
        "nombre": spec["nombre"],
        "w": int(rgba.shape[1]),
        "h": int(rgba.shape[0]),
        "brazas": spec["brazas"],
        "estacion": spec["estacion"],
        "color_original": spec["color_original"],
    }


def estilizar_pez(
    rgba_im: Image.Image,
    modo: str = "color",
    tinte_v1: list[float] | None = None,
    color_original: bool = True,
) -> Image.Image:
    """Ajusta el color y tono del pez para que se integre en el papel y tinta de la carta.

    modo:
      - 'color': cromolitografías ligeramente suavizadas y cálidas; litografías B/N
        con lavado suave de acuarela histórica (tinte_v1).
      - 'sepia': monocromo sepia de grabado en cobre sin colorear (#2B1B11 sobre papel).
    """
    arr = np.array(rgba_im, dtype=np.float32)
    rgb = arr[..., :3] / 255.0
    a = arr[..., 3:4] / 255.0

    # Luminancia perceptual
    lum = 0.299 * rgb[..., 0:1] + 0.587 * rgb[..., 1:2] + 0.114 * rgb[..., 2:3]

    if modo == "sepia":
        # Curva rica de grabado sepia (negros en bistre cálido #24160D, claros en papel #ECE1C7)
        # Estirar rango de las litografías B/N que suelen ser más grises (0.35..0.95)
        if not color_original:
            lum_n = np.clip((lum - 0.30) / 0.64, 0.0, 1.0) ** 1.25
        else:
            lum_n = np.clip((lum - 0.08) / 0.86, 0.0, 1.0) ** 1.12
        dark = np.array([38.0, 24.0, 15.0], dtype=np.float32) / 255.0
        light = np.array([236.0, 224.0, 198.0], dtype=np.float32) / 255.0
        out_rgb = dark * (1.0 - lum_n) + light * lum_n
    else:
        if color_original:
            # Rebajar saturación ~16% y calentar suavemente hacia el papel #EDE3CC
            desat = lum * 0.16 + rgb * 0.84
            # Leve ajuste tonal para dar cuerpo de tinta grabada
            out_rgb = np.clip((desat - 0.5) * 1.08 + 0.48, 0.0, 1.0)
            warm = np.array([0.99, 0.96, 0.89], dtype=np.float32)
            out_rgb = out_rgb * warm
        else:
            # Litografía monocroma -> estirar contraste de lápiz litográfico y dar
            # lavado rico de acuarela renacentista con tinta oscura profunda
            lum_c = np.clip((lum - 0.30) / 0.64, 0.0, 1.0) ** 1.32
            tint = np.array(tinte_v1 if tinte_v1 else [0.55, 0.50, 0.42], dtype=np.float32)
            ink = np.array([34.0, 26.0, 20.0], dtype=np.float32) / 255.0
            paper_hi = np.array([232.0, 220.0, 194.0], dtype=np.float32) / 255.0
            mid = tint * 0.68 + paper_hi * 0.32
            out_rgb = np.where(
                lum_c < 0.58,
                ink + (mid - ink) * (lum_c / 0.58),
                mid + (paper_hi - mid) * ((lum_c - 0.58) / 0.42),
            )

    out = np.concatenate([
        np.clip(out_rgb * 255.0, 0, 255),
        np.clip(a * 255.0, 0, 255),
    ], axis=2).astype(np.uint8)
    return Image.fromarray(out, mode="RGBA")


def extraer_todos(plates_dir: Path, out_dir: Path, especies_json: Path) -> list[dict[str, Any]]:
    """Extrae los 12 peces y genera una hoja de verificación sobre fondo mar #A9C2B8."""
    especies = json.loads(especies_json.read_text(encoding="utf-8"))
    resultados = []
    for sp in especies:
        jp2 = plates_dir / sp["archivo_jp2"]
        out_png = out_dir / f"{sp['id']}.png"
        info = extraer_pez(jp2, sp, out_png)
        resultados.append(info)
        print(f"  {sp['id']:16s} -> {info['w']:4d} x {info['h']:4d} px  (Est. {sp['estacion']}, {sp['brazas']} brazas)")

    # Hoja de inspección sobre color de mar #A9C2B8 para verificar ausencia de halos
    cols, rows = 4, 3
    cw, ch = 560, 400
    sheet = Image.new("RGB", (cols * cw, rows * ch), (169, 194, 184))
    draw = ImageDraw.Draw(sheet)
    for i, sp in enumerate(especies):
        im = Image.open(out_dir / f"{sp['id']}.png").convert("RGBA")
        styled = estilizar_pez(im, modo="color", tinte_v1=sp["tinte_v1"], color_original=sp["color_original"])
        styled.thumbnail((cw - 40, ch - 60), Image.Resampling.LANCZOS)
        r, c = divmod(i, cols)
        ox = c * cw + (cw - styled.width) // 2
        oy = r * ch + 14 + (ch - 55 - styled.height) // 2
        sheet.paste(styled, (ox, oy), styled)
        lbl = f"{sp['nombre']} ({resultados[i]['w']}x{resultados[i]['h']} px | {sp['brazas']} br.)"
        draw.text((c * cw + 16, r * ch + ch - 32), lbl, fill=(45, 32, 22))
    sheet.save(out_dir / "verificacion_recortes.png")
    return resultados


if __name__ == "__main__":
    work = Path(os.environ.get(
        "CARTA_WORK",
        os.environ.get("ARTE_TRABAJO", "trabajo") + "/04-carta-marina",
    ))
    extraer_todos(
        plates_dir=work / "plates",
        out_dir=work / "peces_rgba",
        especies_json=Path(__file__).parent / "especies.json",
    )
