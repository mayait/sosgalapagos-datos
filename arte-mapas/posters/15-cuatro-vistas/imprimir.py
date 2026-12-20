# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Impresión digital mokuhanga a 300 ppp (A2 y A3) a partir de planchas vectoriales SVG."""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageCms, ImageDraw, ImageFont
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas as pdf_canvas
from scipy import ndimage

from paletas import (
    AIZURI_BOKASHI,
    AIZURI_ESCALA,
    PAPEL_WASHI,
    RECETAS_V1,
    RECETAS_V2_HORAS,
    hex_a_rgb,
    interpolar_rampa,
)

Image.MAX_IMAGE_PIXELS = None

ICC_PATH = Path("/System/Library/ColorSync/Profiles/sRGB Profile.icc")
EMBLEMA_SVG = Path(os.environ.get("ENTREGAS", "entregas") + "/carta-galapagos/emblema-art-galapagos.svg")
FUENTE_DEFAULT = Path(
    os.environ.get("ARTE_TRABAJO", "trabajo") + "/fonts/ShipporiMincho-Regular.ttf"
)

# Geometría exacta en mm: la ventana de arte mantiene proporción exacta 2:3 en A2 y A3.
FORMATOS = {
    "A2": {
        "ancho_mm": 420.0,
        "alto_mm": 594.0,
        "ancho_px": 4961,
        "alto_px": 7016,
        "margen_x_mm": 40.0,
        "margen_sup_mm": 36.0,
        "margen_inf_mm": 48.0,
        "arte_w_mm": 340.0,
        "arte_h_mm": 510.0,
        "titulo_pt": 11.0,
        "pie_pt": 6.2,
        "emblema_mm": 11.5,
        "marco_mm": 0.32,
    },
    "A3": {
        "ancho_mm": 297.0,
        "alto_mm": 420.0,
        "ancho_px": 3508,
        "alto_px": 4961,
        "margen_x_mm": 28.5,
        "margen_sup_mm": 25.5,
        "margen_inf_mm": 34.5,
        "arte_w_mm": 240.0,
        "arte_h_mm": 360.0,
        "titulo_pt": 8.5,
        "pie_pt": 5.5,
        "emblema_mm": 8.5,
        "marco_mm": 0.28,
    },
}


def cargar_srgb_icc() -> bytes:
    if ICC_PATH.exists():
        return ICC_PATH.read_bytes()
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def mm_a_px(valor_mm: float, dpi: int = 300) -> int:
    return int(round(valor_mm / 25.4 * dpi))


def pt_a_px(valor_pt: float, dpi: int = 300) -> int:
    return int(round(valor_pt / 72.0 * dpi))


def _rasterizar_svg_mascara(args: tuple[Path, int, int]) -> tuple[str, np.ndarray]:
    """Rasteriza un SVG de potrace a una máscara uint8 [0..255] exacta (w x h) mediante rsvg-convert."""
    ruta_svg, w, h = args
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
        png_tmp = Path(tf.name)
    try:
        subprocess.run(
            ["rsvg-convert", "-w", str(w), "-h", str(h), "-o", str(png_tmp), str(ruta_svg)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        im = Image.open(png_tmp).convert("RGBA")
        arr = np.asarray(im)
        alpha = arr[:, :, 3]
        if int(alpha.min()) > 253:
            alpha = (255 - arr[:, :, :3].mean(axis=2)).astype(np.uint8)
        else:
            alpha = alpha.copy()
        return ruta_svg.name, alpha
    finally:
        if png_tmp.exists():
            png_tmp.unlink()


def _generar_papel_washi(h: int, w: int, semilla: int = 101) -> tuple[np.ndarray, np.ndarray]:
    """Genera fondo de papel japonés (washi) cálido y mapa de fibra táctil [~0.96..1.03]."""
    rng = np.random.default_rng(semilla)
    # Grano fino de algodón/papel generado a 1/2 resolución y ampliado suavemente (rápido y orgánico)
    h2, w2 = max(64, h // 4), max(64, w // 4)
    ruido_fino = rng.standard_normal((h2, w2)).astype(np.float32)
    ruido_fino = ndimage.gaussian_filter(ruido_fino, sigma=0.9)
    # Fibras horizontales largas (típicas de papel kozo/washi hecho a mano)
    fibras_h = rng.standard_normal((h2, max(16, w2 // 10))).astype(np.float32)
    fibras_h = ndimage.gaussian_filter(fibras_h, sigma=(0.6, 1.8))
    fibras_h = ndimage.zoom(fibras_h, (1.0, w2 / fibras_h.shape[1]), order=1)[:h2, :w2]
    # Ondulación suave de tono de papel
    h4, w4 = max(16, h // 32), max(16, w // 32)
    nube = ndimage.gaussian_filter(rng.standard_normal((h4, w4)).astype(np.float32), sigma=2.0)

    def _subir(a: np.ndarray) -> np.ndarray:
        im = Image.fromarray(((a - a.min()) / max(1e-6, a.max() - a.min()) * 255).astype(np.uint8))
        res = np.asarray(im.resize((w, h), Image.BILINEAR), dtype=np.float32) / 255.0
        return res - res.mean()

    tex = 0.022 * _subir(ruido_fino) + 0.014 * _subir(fibras_h) + 0.012 * _subir(nube)
    base_rgb = np.array(hex_a_rgb(PAPEL_WASHI), dtype=np.float32)
    papel = np.empty((h, w, 3), dtype=np.float32)
    for c in range(3):
        papel[:, :, c] = np.clip(base_rgb[c] + tex * (1.0 if c < 2 else 1.15), 0.0, 1.0)
    # Mapa de diente del papel para modular la tinta (1.0 = liso, ligeras variaciones 0.95..1.02)
    diente = np.clip(1.0 + tex * 1.4, 0.92, 1.04)
    return papel, diente


def _generar_veta_madera(h: int, w: int, semilla: int) -> np.ndarray:
    """Genera una veta de madera (mokume) muy sutil horizontal, distinta por plancha."""
    rng = np.random.default_rng(semilla)
    hs, ws = max(32, h // 6), max(32, w // 24)
    g = rng.standard_normal((hs, ws)).astype(np.float32)
    # Estira horizontalmente para simular vetas de cerezo japonés (sakura)
    g = ndimage.gaussian_filter(g, sigma=(0.8, 2.2))
    # Ligera ondulación vertical de la veta
    y = np.linspace(0, 1, hs, dtype=np.float32)[:, None]
    x = np.linspace(0, 1, ws, dtype=np.float32)[None, :]
    anillos = np.sin(2.0 * np.pi * (y * rng.uniform(5.0, 9.0) + 0.35 * g + 0.25 * np.sin(x * 3.1)))
    campo = 0.6 * anillos + 0.4 * g
    campo = (campo - campo.min()) / max(1e-6, campo.max() - campo.min())
    im = Image.fromarray((campo * 255).astype(np.uint8)).resize((w, h), Image.BILINEAR)
    arr = np.asarray(im, dtype=np.float32) / 255.0 - 0.5
    return arr  # [-0.5, 0.5]


def _generar_bokashi_vertical(
    h: int,
    w: int,
    rampa: list[tuple[float, str]],
    semilla: int,
    intensidad_baren: float = 0.012,
) -> np.ndarray:
    """Genera un degradado bokashi suave en float32 con leve variación de frotado manual (baren)."""
    ys = np.linspace(0.0, 1.0, h, dtype=np.float32)
    grad = np.zeros((h, 3), dtype=np.float32)
    for i in range(len(rampa) - 1):
        t0, c0 = rampa[i]
        t1, c1 = rampa[i + 1]
        rgb0 = np.array(hex_a_rgb(c0), dtype=np.float32)
        rgb1 = np.array(hex_a_rgb(c1), dtype=np.float32)
        m = (ys >= t0) & (ys <= t1 if i == len(rampa) - 2 else ys < t1)
        if np.any(m):
            f = np.zeros_like(ys[m]) if t1 == t0 else (ys[m] - t0) / (t1 - t0)
            # Curva suave hermite para transiciones sin bandas ni aristas
            f_s = f * f * (3.0 - 2.0 * f)
            grad[m] = rgb0[None, :] * (1.0 - f_s[:, None]) + rgb1[None, :] * f_s[:, None]

    # Sutil variación orgánica de baren + veta horizontal muy leve
    veta = _generar_veta_madera(h, w, semilla)
    out = grad[:, None, :] + (veta[:, :, None] * intensidad_baren)
    return np.clip(out, 0.0, 1.0)


def _aplicar_halo_lunar(cielo: np.ndarray, halo: dict) -> np.ndarray:
    """Imprime una luna llena nítida y su halo bokashi radial plateado en el bloque de cielo nocturno."""
    h, w, _ = cielo.shape
    cx = halo["cx"] * w
    cy = halo["cy"] * h
    r_luna = halo["r_luna"] * w
    yy, xx = np.ogrid[:h, :w]
    dist = np.hypot(xx - cx, yy - cy).astype(np.float32)

    # Halo bokashi radial suave
    sigma = r_luna * 4.2
    w_halo = np.exp(-0.5 * (dist / sigma) ** 2) * 0.42
    c_halo = np.array(hex_a_rgb(halo["color_halo"]), dtype=np.float32)
    out = cielo * (1.0 - w_halo[:, :, None]) + c_halo[None, None, :] * w_halo[:, :, None]

    # Disco lunar con borde suave antialiasado (1.5 px)
    disco = np.clip((r_luna - dist) / 1.8 + 0.5, 0.0, 1.0)
    c_luna = np.array(hex_a_rgb(halo["color_luna"]), dtype=np.float32)
    out = out * (1.0 - disco[:, :, None]) + c_luna[None, None, :] * disco[:, :, None]
    return np.clip(out, 0.0, 1.0)


def _estampar_plancha(
    lienzo: np.ndarray,
    mascara: np.ndarray,
    color_rgb: tuple[float, float, float],
    diente_papel: np.ndarray,
    veta: np.ndarray,
    opacidad: float = 0.90,
    fuerza_veta: float = 0.026,
    mezcla_multiplicar: float = 0.14,
) -> None:
    """Estampa una tinta mineral sobre el lienzo in-place con grano de madera y absorción de papel."""
    c = np.array(color_rgb, dtype=np.float32)
    # Modulación sutil de madera y fibra de papel
    mod = np.clip(diente_papel + veta * fuerza_veta, 0.88, 1.07)
    tinta = np.clip(c[None, None, :] * mod[:, :, None], 0.0, 1.0)

    a = np.clip(mascara * opacidad, 0.0, 1.0)[:, :, None]
    # Mezcla híbrida: cobertura mineral (enogu) + ligera translucidez multiplicativa de grabado
    normal = lienzo * (1.0 - a) + tinta * a
    mult = lienzo * (1.0 - a + a * tinta)
    lienzo[:] = normal * (1.0 - mezcla_multiplicar) + mult * mezcla_multiplicar


def _color_plancha_para_version(
    plancha_meta: dict,
    version: str,
    clave_escena: str,
    hora_v2: str | None = None,
) -> tuple[float, float, float]:
    """Determina el color final de tinta de una plancha según la versión (v1, v2 o v3 aizuri-e)."""
    if version == "v1":
        return tuple(plancha_meta["rgb"])

    if version == "v3":
        # Aizuri-e: todas las tintas en escala monocroma de índigo #2F4A63 según su luminancia real
        L = float(plancha_meta["luminancia"])
        t = float(np.clip((L - 12.0) / 80.0, 0.0, 1.0))
        return interpolar_rampa(AIZURI_ESCALA, t)

    if version == "v2":
        assert hora_v2 is not None
        rec = RECETAS_V2_HORAS[hora_v2]
        if rec["mapa_roca"] is None:
            return tuple(plancha_meta["rgb"])
        rampa = rec["mapa_reflejo"] if plancha_meta["grupo"] == "reflejo" else rec["mapa_roca"]
        return interpolar_rampa(rampa, float(plancha_meta["nivel_luz"]))

    raise ValueError(f"Versión desconocida: {version}")


def _dibujar_titulo_lapiz(
    hoja: np.ndarray,
    diente_papel: np.ndarray,
    texto: str,
    x_px: int,
    y_px: int,
    tam_px: int,
    ruta_fuente: Path,
    color_hex: str = "#55524C",
) -> None:
    """Dibuja el título en el margen con aspecto de grafito fino sobre papel japonés."""
    h, w, _ = hoja.shape
    fuente = ImageFont.truetype(str(ruta_fuente), tam_px)
    # Renderizamos en una franja pequeña alrededor del texto (rápido y sin memoria extra)
    bbox = fuente.getbbox(texto)
    tw = int(bbox[2] - bbox[0]) + 40
    th = int(bbox[3] - bbox[1]) + 40
    cap = Image.new("L", (tw, th), 0)
    draw = ImageDraw.Draw(cap)
    draw.text((20 - bbox[0], 20 - bbox[1]), texto, fill=255, font=fuente)
    m = np.asarray(cap, dtype=np.float32) / 255.0

    y0 = max(0, y_px - 20)
    x0 = max(0, x_px - 20)
    y1 = min(h, y0 + th)
    x1 = min(w, x0 + tw)
    m = m[: y1 - y0, : x1 - x0]
    d = diente_papel[y0:y1, x0:x1]

    # Textura de lápiz: el grafito prende ligeramente más en las crestas del papel (diente)
    rng = np.random.default_rng(777)
    grano_grafito = 0.88 + 0.18 * rng.random(m.shape, dtype=np.float32)
    alfa = np.clip(m * 0.86 * grano_grafito * np.clip(d, 0.90, 1.05), 0.0, 0.92)[:, :, None]
    col = np.array(hex_a_rgb(color_hex), dtype=np.float32)[None, None, :]
    hoja[y0:y1, x0:x1] = hoja[y0:y1, x0:x1] * (1.0 - alfa) + col * alfa


def _dibujar_pie_y_emblema(
    hoja: np.ndarray,
    diente_papel: np.ndarray,
    geom: dict,
    ruta_fuente: Path,
    tinta_hex: str = "#525C66",
) -> None:
    """Coloca el emblema de Art Galápagos y la línea de crédito en el margen inferior derecho."""
    h, w, _ = hoja.shape
    x_der = mm_a_px(geom["margen_x_mm"] + geom["arte_w_mm"])
    y_arte_inf = mm_a_px(geom["margen_sup_mm"] + geom["arte_h_mm"])

    emb_px = mm_a_px(geom["emblema_mm"])
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
        emb_png = Path(tf.name)
    try:
        subprocess.run(
            ["rsvg-convert", "-w", str(emb_px), "-h", str(emb_px), "-o", str(emb_png), str(EMBLEMA_SVG)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        im_e = Image.open(emb_png).convert("RGBA")
        arr_e = np.asarray(im_e, dtype=np.float32) / 255.0
        alfa_e = arr_e[:, :, 3] * 0.72
    finally:
        if emb_png.exists():
            emb_png.unlink()

    ex0 = x_der - emb_px
    ey0 = y_arte_inf + mm_a_px(7.5 if geom["ancho_mm"] > 350 else 5.5)
    ex1, ey1 = min(w, ex0 + emb_px), min(h, ey0 + emb_px)
    ae = alfa_e[: ey1 - ey0, : ex1 - ex0, None]
    col_e = np.array(hex_a_rgb(tinta_hex), dtype=np.float32)[None, None, :]
    hoja[ey0:ey1, ex0:ex1] = hoja[ey0:ey1, ex0:ex1] * (1.0 - ae) + col_e * ae

    # Crédito discreto alineado a la derecha junto al emblema (siempre >= 5.5 pt)
    pie_texto = "Art Galápagos · USFQ · CC BY 4.0 · Tipografía: Shippori Mincho (SIL OFL) · Lámina artística"
    pie_px = pt_a_px(geom["pie_pt"])
    fuente_pie = ImageFont.truetype(str(ruta_fuente), pie_px)
    bbox = fuente_pie.getbbox(pie_texto)
    tw = int(bbox[2] - bbox[0]) + 20
    th = int(bbox[3] - bbox[1]) + 20
    cap = Image.new("L", (tw, th), 0)
    ImageDraw.Draw(cap).text((10 - bbox[0], 10 - bbox[1]), pie_texto, fill=255, font=fuente_pie)
    m = np.asarray(cap, dtype=np.float32) / 255.0

    px0 = ex0 - mm_a_px(4.5 if geom["ancho_mm"] > 350 else 3.2) - (bbox[2] - bbox[0])
    py0 = ey0 + (emb_px - (bbox[3] - bbox[1])) // 2 - 10
    py1, px1 = min(h, py0 + th), min(w, px0 + tw)
    if px0 >= 0 and py0 >= 0:
        mp = (m[: py1 - py0, : px1 - px0] * 0.78)[:, :, None]
        col_p = np.array(hex_a_rgb("#68645E"), dtype=np.float32)[None, None, :]
        hoja[py0:py1, px0:px1] = hoja[py0:py1, px0:px1] * (1.0 - mp) + col_p * mp


def guardar_maestros(hoja_u8: np.ndarray, base_salida: Path, tam_nombre: str) -> dict[str, Path]:
    """Guarda TIFF sin pérdida (sRGB, 300 ppp), JPEG 4:4:4 calidad 96 desde el TIFF, y PDF en mm exactos."""
    geom = FORMATOS[tam_nombre]
    srgb = cargar_srgb_icc()
    base_salida.parent.mkdir(parents=True, exist_ok=True)

    ruta_tif = base_salida.parent / f"{base_salida.name}_{tam_nombre}_300ppp.tif"
    ruta_jpg = base_salida.parent / f"{base_salida.name}_{tam_nombre}_300ppp.jpg"
    ruta_pdf = base_salida.parent / f"{base_salida.name}_{tam_nombre}.pdf"

    im = Image.fromarray(hoja_u8, mode="RGB")
    im.save(ruta_tif, compression="tiff_adobe_deflate", dpi=(300, 300), icc_profile=srgb)

    # El JPEG sale del TIFF del mismo tamaño, calidad 96, 4:4:4, línea base
    im_tif = Image.open(ruta_tif)
    im_tif.load()
    im_tif.save(
        ruta_jpg,
        quality=96,
        subsampling=0,
        progressive=False,
        dpi=(300, 300),
        icc_profile=srgb,
    )

    # PDF de imprenta con el tamaño exacto en mm envolviendo la imagen a 300 ppp sin recomprimirla en JPEG
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tf:
        png_tmp = Path(tf.name)
    try:
        im_tif.save(png_tmp, compress_level=4, dpi=(300, 300), icc_profile=srgb)
        c = pdf_canvas.Canvas(str(ruta_pdf), pagesize=(geom["ancho_mm"] * mm, geom["alto_mm"] * mm))
        c.setTitle(base_salida.name)
        c.setAuthor("SOS Galápagos · USFQ · Julián Maya")
        c.drawImage(
            str(png_tmp),
            0,
            0,
            width=geom["ancho_mm"] * mm,
            height=geom["alto_mm"] * mm,
            preserveAspectRatio=False,
            mask=None,
        )
        c.showPage()
        c.save()
    finally:
        if png_tmp.exists():
            png_tmp.unlink()

    return {"tif": ruta_tif, "jpg": ruta_jpg, "pdf": ruta_pdf}


def imprimir_lamina(
    dir_planchas: Path,
    clave_escena: str,
    version: str,
    tam_nombre: str,
    base_salida: Path,
    hora_v2: str | None = None,
    ruta_fuente: Path = FUENTE_DEFAULT,
) -> tuple[np.ndarray, dict[str, Path]]:
    """Reimprime digitalmente una lámina a partir de sus planchas SVG vectoriales a 300 ppp."""
    manifiesto = json.loads((dir_planchas / "planchas.json").read_text(encoding="utf-8"))
    geom = FORMATOS[tam_nombre]
    W_hoja, H_hoja = geom["ancho_px"], geom["alto_px"]
    x_art = mm_a_px(geom["margen_x_mm"])
    y_art = mm_a_px(geom["margen_sup_mm"])
    W_art = mm_a_px(geom["arte_w_mm"])
    H_art = mm_a_px(geom["arte_h_mm"])
    y_h = int(round(manifiesto["horizonte_frac"] * H_art))

    # Selección de receta de bokashi, tinta clave y título según versión
    if version == "v1":
        rec = RECETAS_V1[clave_escena]
        rampa_cielo = rec["bokashi_cielo"]
        rampa_agua = rec["bokashi_agua"]
        tinta_clave = rec["tinta_clave"]
        tinta_marco = rec["tinta_marco"]
        titulo = rec["titulo"]
        halo_lunar = None
    elif version == "v2":
        assert hora_v2 is not None
        rec = RECETAS_V2_HORAS[hora_v2]
        rampa_cielo = rec["bokashi_cielo"]
        rampa_agua = rec["bokashi_agua"]
        tinta_clave = rec["tinta_clave"]
        tinta_marco = rec["tinta_marco"]
        titulo = rec["titulo"]
        halo_lunar = rec.get("halo_lunar")
    elif version == "v3":
        rec_base = RECETAS_V1[clave_escena]
        rampa_cielo = AIZURI_BOKASHI[clave_escena]["cielo"]
        rampa_agua = AIZURI_BOKASHI[clave_escena]["agua"]
        tinta_clave = "#1C3247"
        tinta_marco = "#2F4A63"
        titulo = rec_base["titulo"]
        halo_lunar = None
    else:
        raise ValueError(version)

    # 1. Rasterización en paralelo de todas las planchas SVG a resolución plena 300 ppp
    svgs = [dir_planchas / "mascara_cielo.svg", dir_planchas / "plancha_clave.svg"]
    if manifiesto.get("tiene_silueta_sujeto"):
        svgs.append(dir_planchas / "silueta_sujeto.svg")
    for p in manifiesto["planchas"]:
        svgs.append(dir_planchas / p["archivo"])

    with ThreadPoolExecutor(max_workers=os.cpu_count() or 8) as pool:
        mascaras = dict(pool.map(_rasterizar_svg_mascara, [(s, W_art, H_art) for s in svgs]))

    # 2. Papel japonés washi en toda la hoja
    semilla_base = abs(hash((clave_escena, version, hora_v2 or "", tam_nombre))) % 100_000
    hoja, diente_hoja = _generar_papel_washi(H_hoja, W_hoja, semilla=semilla_base + 1)
    lienzo = hoja[y_art : y_art + H_art, x_art : x_art + W_art].copy()
    diente = diente_hoja[y_art : y_art + H_art, x_art : x_art + W_art]

    # 3. Bloques de degradado bokashi (cielo arriba del horizonte, agua debajo del horizonte)
    cielo_bok = _generar_bokashi_vertical(y_h, W_art, rampa_cielo, semilla=semilla_base + 11, intensidad_baren=0.015)
    if halo_lunar is not None:
        cielo_bok = _aplicar_halo_lunar(cielo_bok, halo_lunar)

    agua_bok = _generar_bokashi_vertical(H_art - y_h, W_art, rampa_agua, semilla=semilla_base + 17, intensidad_baren=0.018)

    # Estampa cielo y agua base sobre el washi dejando respirar ligeramente la fibra del papel
    lienzo[:y_h] = lienzo[:y_h] * 0.08 + cielo_bok * (0.92 * np.clip(diente[:y_h, :, None], 0.94, 1.03))
    lienzo[y_h:] = lienzo[y_h:] * 0.08 + agua_bok * (0.92 * np.clip(diente[y_h:, :, None], 0.94, 1.03))

    # 4. Base de silueta del sujeto (cubre con tono claro para impedir cualquier rendija de cielo entre tintas)
    if manifiesto.get("tiene_silueta_sujeto") and "silueta_sujeto.svg" in mascaras:
        m_sil = mascaras["silueta_sujeto.svg"].astype(np.float32) / 255.0
        # Tono base claro correspondiente a la plancha más clara del sujeto
        suj_planchas = [p for p in manifiesto["planchas"] if p["grupo"] == "sujeto"]
        if suj_planchas:
            c_base = _color_plancha_para_version(suj_planchas[0], version, clave_escena, hora_v2)
        else:
            c_base = hex_a_rgb(PAPEL_WASHI)
        veta_base = _generar_veta_madera(H_art, W_art, semilla=semilla_base + 23)
        _estampar_plancha(lienzo, m_sil, c_base, diente, veta_base, opacidad=0.97, fuerza_veta=0.020, mezcla_multiplicar=0.08)

    # 5. Estampado secuencial de cada plancha de color (de clara a oscura, cobertura mineral limpia sin halos dobles)
    for idx, p in enumerate(manifiesto["planchas"]):
        m = mascaras[p["archivo"]].astype(np.float32) / 255.0
        col = _color_plancha_para_version(p, version, clave_escena, hora_v2)
        veta = _generar_veta_madera(H_art, W_art, semilla=semilla_base + 40 + idx * 7)
        if p["grupo"] == "reflejo":
            # Los reflejos se imprimen algo más translúcidos sobre el bokashi del agua
            _estampar_plancha(lienzo, m, col, diente, veta, opacidad=0.88, fuerza_veta=0.040, mezcla_multiplicar=0.14)
        else:
            _estampar_plancha(lienzo, m, col, diente, veta, opacidad=0.98, fuerza_veta=0.036, mezcla_multiplicar=0.04)

    # 6. Línea sutil de horizonte donde el mar toca el cielo (en vistas marinas)
    if manifiesto["modo_cielo"] in ("mar_abierto", "noche_luna"):
        m_cielo = mascaras["mascara_cielo.svg"].astype(np.float32) / 255.0
        grosor_h = max(2, mm_a_px(0.20))
        franja_h = np.zeros((grosor_h, W_art), dtype=np.float32)
        # Solo donde el cielo toca el agua (no atraviesa los peñones)
        abierto = m_cielo[max(0, y_h - 4) : y_h, :].mean(axis=0) > 0.4
        franja_h[:, abierto] = 0.48
        c_hor = np.array(hex_a_rgb(tinta_clave), dtype=np.float32)[None, None, :]
        y0h = max(0, y_h - grosor_h // 2)
        y1h = min(H_art, y0h + grosor_h)
        a_h = franja_h[: y1h - y0h, :, None]
        lienzo[y0h:y1h] = lienzo[y0h:y1h] * (1.0 - a_h) + c_hor * a_h

    # 7. Plancha clave (sumi-han): contorno fino de tinta gris azulada (algo más suave sobre el agua)
    m_clave = mascaras["plancha_clave.svg"].astype(np.float32) / 255.0
    if manifiesto["modo_cielo"] in ("mar_abierto", "noche_luna"):
        m_clave[y_h:] *= 0.78
    veta_clave = _generar_veta_madera(H_art, W_art, semilla=semilla_base + 199)
    _estampar_plancha(
        lienzo,
        m_clave,
        hex_a_rgb(tinta_clave),
        diente,
        veta_clave,
        opacidad=0.84,
        fuerza_veta=0.022,
        mezcla_multiplicar=0.22,
    )

    # Coloca la estampa impresa dentro de la hoja de papel washi
    hoja[y_art : y_art + H_art, x_art : x_art + W_art] = lienzo

    # 8. Filete perimetral del bloque de madera (kento hairline)
    grosor_m = max(2, mm_a_px(geom["marco_mm"]))
    col_m = np.array(hex_a_rgb(tinta_marco), dtype=np.float32)
    a_m = 0.78
    for sl in [
        (slice(y_art - grosor_m, y_art), slice(x_art - grosor_m, x_art + W_art + grosor_m)),
        (slice(y_art + H_art, y_art + H_art + grosor_m), slice(x_art - grosor_m, x_art + W_art + grosor_m)),
        (slice(y_art, y_art + H_art), slice(x_art - grosor_m, x_art)),
        (slice(y_art, y_art + H_art), slice(x_art + W_art, x_art + W_art + grosor_m)),
    ]:
        hoja[sl] = hoja[sl] * (1.0 - a_m) + col_m[None, None, :] * a_m

    # 9. Título a lápiz simulado abajo a la izquierda (Shippori Mincho, SIL OFL)
    y_tit = y_art + H_art + mm_a_px(10.5 if tam_nombre == "A2" else 7.5)
    _dibujar_titulo_lapiz(
        hoja,
        diente_hoja,
        titulo,
        x_px=x_art,
        y_px=y_tit,
        tam_px=pt_a_px(geom["titulo_pt"]),
        ruta_fuente=ruta_fuente,
    )

    # 10. Emblema de Art Galápagos y atribución discreta abajo a la derecha
    _dibujar_pie_y_emblema(hoja, diente_hoja, geom, ruta_fuente=ruta_fuente, tinta_hex=tinta_marco)

    # Cuantización a 8 bits con leve tramado triangular (dithering) para cero bandas en los bokashi
    rng_d = np.random.default_rng(semilla_base + 999)
    dither = (rng_d.random(hoja.shape, dtype=np.float32) + rng_d.random(hoja.shape, dtype=np.float32) - 1.0) / 255.0
    hoja_u8 = np.clip(np.round((hoja + dither) * 255.0), 0, 255).astype(np.uint8)

    archivos = guardar_maestros(hoja_u8, base_salida, tam_nombre)
    return hoja_u8, archivos
