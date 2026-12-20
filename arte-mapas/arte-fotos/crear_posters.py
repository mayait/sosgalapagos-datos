# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Genera la serie de 5 pósters «Archivo Vivo · Galápagos» (2400 × 3200 px, 3:4).

Cada lámina combina una fotografía o lámina histórica REAL de dominio público
(BnF/Gallica, NARA/DPLA, U.S. Navy, Harvard MCZ/BHL, NYZS/BHL) con capas
modernas de color, relieves 3D propios de sosgalapagos-datos o fondos
artísticos generados con Nano Banana, bajo una dirección editorial de museo.

Modos:
  - Normal (por defecto): 2400 × 3200 px en arte-fotos/salidas/
  - Imprenta ISO A (IMPRENTA_ISO_A=1): renderizado 100 % nativo a 4961 × 6615 px
    encuadrado centrado verticalmente en lienzo ISO A exacto 4961 × 7016 px
    (1:√2, 300 DPI) con papel y grano continuo en arte-fotos/salidas/imprenta/.

Uso:
  geodatos/.venv/bin/python -I arte-fotos/crear_posters.py
  IMPRENTA_ISO_A=1 geodatos/.venv/bin/python -I arte-fotos/crear_posters.py
"""
import gc
import os
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import binary_closing, binary_fill_holes, gaussian_filter

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

from componer_helpers import (  # noqa: E402
    DESCARGAS,
    SALIDAS,
    TRABAJO,
    ajustar_cover,
    aplicar_grano,
    cargar_fuente,
    dibujar_marcas_registro,
    dibujar_rosa_nautica,
    duotono,
    limpiar_polvo_placa,
    normalizar_contraste,
    texto_espaciado,
    tritono,
)

IMPRENTA = os.environ.get("IMPRENTA_ISO_A") == "1"
BASE_W, BASE_H = 2400, 3200
if IMPRENTA:
    W, H = 4961, 6615
    ISO_W, ISO_H = 4961, 7016
    S = W / BASE_W  # ≈ 2.0670833333
    OUT_DIR = SALIDAS / "imprenta"
else:
    W, H = BASE_W, BASE_H
    ISO_W, ISO_H = BASE_W, BASE_H
    S = 1.0
    OUT_DIR = SALIDAS
Y_OFF = (ISO_H - H) // 2  # 200 px arriba, 201 px abajo en IMPRENTA_ISO_A=1; 0 en normal

NB = TRABAJO / "nb"
VISTA_SOL_NPY = AQUI.parent / "arte-mapas" / "volcanes-del-oeste" / "trabajo" / "renders" / "vista_sol.npy"


def _sc(v: float) -> int:
    return int(round(v * S))


def _scf(v: float) -> float:
    return v * S


def _sw(v: float) -> int:
    return max(1, int(round(v * S)))


def _y(v: float) -> int:
    return Y_OFF + int(round(v * S))


def _f(nombre: str, tam: float):
    return cargar_fuente(nombre, max(1, int(round(tam * S))))


def _tx(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    texto: str,
    fuente,
    fill,
    espacio: float = 2.0,
    alinear: str = "left",
) -> float:
    return texto_espaciado(draw, xy, texto, fuente, fill, espacio=espacio * S, alinear=alinear)


def _ruta_foto(nombre: str) -> Path:
    if IMPRENTA:
        cand = DESCARGAS / "full" / nombre
        if cand.exists():
            return cand
    return DESCARGAS / nombre


def _crop_escalado(img: Image.Image, box: tuple[int, int, int, int], ref_w: int, ref_h: int) -> Image.Image:
    sx = img.width / ref_w
    sy = img.height / ref_h
    x0, y0, x1, y1 = box
    return img.crop((int(round(x0 * sx)), int(round(y0 * sy)), int(round(x1 * sx)), int(round(y1 * sy))))


def _ajustar_cover_nb(img: Image.Image, target_w: int, target_h: int, ax: float = 0.5, ay: float = 0.5) -> Image.Image:
    res = ajustar_cover(img, target_w, target_h, ax=ax, ay=ay)
    if IMPRENTA:
        res = res.filter(ImageFilter.UnsharpMask(radius=1.2, percent=55, threshold=2))
    return res


def _aplicar_grano_nativo(rgb_f: np.ndarray, fuerza: float = 0.018, semilla: int = 42, sigma: float = 0.65) -> np.ndarray:
    """Aplica grano continuo de papel de algodón a todo el lienzo ISO A escalando sigma por S."""
    if not IMPRENTA:
        return aplicar_grano(rgb_f, fuerza=fuerza, semilla=semilla)
    h, w, _ = rgb_f.shape
    rng = np.random.default_rng(semilla)
    n = rng.standard_normal((h, w)).astype(np.float32)
    sig = sigma * S
    if sig > 0:
        n = gaussian_filter(n, sigma=sig)
        n /= max(float(n.std()), 1e-6)
    n *= fuerza
    rgb_f += n[:, :, None]
    np.clip(rgb_f, 0.0, 1.0, out=rgb_f)
    return rgb_f


def _guardar(img: Image.Image, nombre: str) -> Path:
    out = OUT_DIR / nombre
    if IMPRENTA:
        img.save(out, dpi=(300, 300), compress_level=3)
    else:
        img.save(out, compress_level=3)
    return out


def asegurar_dirs():
    OUT_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# PÓSTER 1 · AMBLYRHYNCHUS · 1933 (Colorización selectiva + Neo-Archivo)
# ---------------------------------------------------------------------------
def poster_01_iguana():
    print("→ Construyendo 01_amblyrhynchus_1933...")
    bg_rgb = (20, 25, 29)  # obsidiana pizarra profunda
    papel = np.full((ISO_H, ISO_W, 3), np.array(bg_rgb, np.float32) / 255.0, dtype=np.float32)

    # Original 1933 (BnF / Gallica, Agence Rol neg. 176863) — sin marco negro de escáner
    orig_full = Image.open(_ruta_foto("iguana_1933.jpg")).convert("L")
    # Ligero recorte interior que quita el borde negro pero preserva la firma blanca 176863 abajo a la izq.
    orig_crop = _crop_escalado(orig_full, (105, 95, 3680, 2690), 3840, 2823)
    del orig_full
    orig_u8 = limpiar_polvo_placa(np.asarray(orig_crop), umbral=44.0, radio=5)
    del orig_crop
    orig_luma = normalizar_contraste(orig_u8.astype(np.float32) / 255.0, 1.2, 99.2)
    del orig_u8

    # Transferencia de crominancia desde la colorización de Nano Banana hacia la luminancia 1933
    nb_col = Image.open(NB / "iguana_color.jpg").convert("RGB")
    marco_w, marco_h = _sc(2080), _sc(1660)
    x0, y0 = (W - marco_w) // 2, _y(430)

    # Alinear ambas a (marco_w, marco_h)
    ig_bn_img = ajustar_cover(Image.fromarray((orig_luma * 255).astype(np.uint8)), marco_w, marco_h, ax=0.48, ay=0.48)
    del orig_luma
    ig_col_img = _ajustar_cover_nb(nb_col, marco_w, marco_h, ax=0.48, ay=0.48)
    del nb_col

    # En YCbCr tomamos la nitidez óptica REAL de 1933 (68%) + riqueza tonal limpia (32%) y 100% del color NB
    bn_y = np.asarray(ig_bn_img, dtype=np.float32)
    col_ycbcr = np.asarray(ig_col_img.convert("YCbCr"), dtype=np.float32)
    del ig_bn_img, ig_col_img
    # Suave mezcla para limpiar manchas químicas extremas del fondo manteniendo escamas 1933 intactas
    y_hibrido = np.clip(0.68 * bn_y + 0.32 * col_ycbcr[:, :, 0], 0, 255)
    # Incrementar levemente la saturación para que dialogue con el fondo petróleo-marino
    cb = np.clip(128.0 + (col_ycbcr[:, :, 1] - 128.0) * 1.18, 0, 255)
    cr = np.clip(128.0 + (col_ycbcr[:, :, 2] - 128.0) * 1.18, 0, 255)
    del col_ycbcr
    merged_ycbcr = np.stack([y_hibrido, cb, cr], axis=-1).astype(np.uint8)
    del y_hibrido, cb, cr
    col_sharp = np.asarray(Image.fromarray(merged_ycbcr, mode="YCbCr").convert("RGB"), dtype=np.float32) / 255.0
    del merged_ycbcr

    # Lado izquierdo histórico: gelatina de plata tibia-basalto (preserva la estética de placa de vidrio)
    arch_silver = duotono(bn_y / 255.0, (0.09, 0.095, 0.105), (0.91, 0.88, 0.82), gamma=0.98)
    del bn_y

    # Corte temporal limpio en la proporción áurea izquierda (37.5%)
    corte_x = int(marco_w * 0.375)
    xs = np.arange(marco_w, dtype=np.float32)[None, :]
    # Transición ultra fina (3 px base escalado por S) tipo bisturí editorial
    ancho_trans = 3.0 * S
    blend = np.clip((xs - (corte_x - ancho_trans * 0.5)) / ancho_trans, 0.0, 1.0)[:, :, None]
    comp = arch_silver * (1.0 - blend) + col_sharp * blend
    del arch_silver, col_sharp, blend

    # Viñeta muy suave en el perímetro de la foto
    yy, xx = np.mgrid[0:marco_h, 0:marco_w].astype(np.float32)
    r2 = ((xx - marco_w * 0.5) / (marco_w * 0.65)) ** 2 + ((yy - marco_h * 0.5) / (marco_h * 0.65)) ** 2
    comp *= np.clip(1.0 - 0.18 * r2, 0.72, 1.0)[:, :, None]
    del yy, xx, r2

    # Incrustar ventana en papel con grano continuo en todo el lienzo
    papel[y0 : y0 + marco_h, x0 : x0 + marco_w] = comp
    del comp
    papel = _aplicar_grano_nativo(papel, fuerza=0.014, semilla=11)

    img = Image.fromarray((np.clip(papel, 0, 1) * 255).astype(np.uint8), mode="RGB")
    del papel
    draw = ImageDraw.Draw(img)

    crema = (237, 230, 218)
    gris_claro = (168, 174, 176)
    terracota = (196, 108, 82)
    linea = (96, 106, 110)
    m_x = _sc(160)

    # Filete superior + cabecera de colección
    draw.line((m_x, _y(145), W - m_x, _y(145)), fill=linea, width=_sw(2))
    _tx(draw, (m_x, _y(170)), "ARCHIVO VIVO · GALÁPAGOS", _f("Jost-500-Medium.ttf", 28), gris_claro, espacio=7)
    _tx(draw, (W - m_x, _y(170)), "LÁMINA I / V", _f("Jost-400-Book.ttf", 26), terracota, espacio=6, alinear="right")

    # Título principal encima de la fotografía
    _tx(draw, (W // 2, _y(248)), "AMBLYRHYNCHUS", _f("CormorantGaramond-SemiBold.ttf", 122), crema, espacio=12, alinear="center")

    # Marco sutil y marcas de imprenta
    b_off = _sw(2)
    draw.rectangle((x0 - b_off, y0 - b_off, x0 + marco_w + b_off, y0 + marco_h + b_off), outline=linea, width=_sw(2))
    dibujar_marcas_registro(draw, (x0, y0, x0 + marco_w, y0 + marco_h), (120, 130, 134), largo=_sc(26), sep=_sc(18), ancho=_sw(2))

    # Línea de corte temporal + micro-etiquetas 1933 / COLORIZACIÓN
    cx_abs = x0 + corte_x
    r_dot = _sc(5)
    draw.line((cx_abs, y0 - _sc(22), cx_abs, y0 + marco_h + _sc(22)), fill=crema, width=_sw(2))
    draw.ellipse((cx_abs - r_dot, y0 - _sc(22) - r_dot, cx_abs + r_dot, y0 - _sc(22) + r_dot), fill=terracota)
    _tx(draw, (cx_abs - _sc(24), y0 + marco_h + _sc(36)), "PLACA DE VIDRIO · 1933", _f("Jost-400-Book.ttf", 22), gris_claro, espacio=4, alinear="right")
    _tx(draw, (cx_abs + _sc(24), y0 + marco_h + _sc(36)), "COLORIZACIÓN BIOLÓGICA · 2026", _f("Jost-400-Book.ttf", 22), terracota, espacio=4, alinear="left")

    # Bloque editorial inferior
    yb = y0 + marco_h + _sc(150)
    draw.line((m_x, yb, W - m_x, yb), fill=linea, width=_sw(2))
    draw.rectangle((W // 2 - _sc(44), yb - _sw(4), W // 2 + _sc(44), yb + _sw(4)), fill=terracota)

    _tx(draw, (W // 2, yb + _sc(52)), "Iguana marina de Galápagos · Amblyrhynchus cristatus", _f("OldStandard-Italic.ttf", 54), crema, espacio=1.5, alinear="center")
    _tx(draw, (W // 2, yb + _sc(148)), "00° 44' S  ·  90° 18' W  ·  ARCHIPIÉLAGO DE GALÁPAGOS", _f("Jost-400-Book.ttf", 27), gris_claro, espacio=6, alinear="center")

    # Bloque técnico / créditos de archivo (dos columnas equilibradas)
    yc = yb + _sc(275)
    f_lbl = _f("Jost-500-Medium.ttf", 21)
    f_txt = _f("OldStandard-Regular.ttf", 26)
    _tx(draw, (m_x, yc), "FUENTE HISTÓRICA", f_lbl, terracota, espacio=4)
    draw.text((m_x, yc + _sc(34)), "Agence Rol, neg. 176863 (1933) · BnF / Gallica", font=f_txt, fill=crema)
    draw.text((m_x, yc + _sc(70)), "Dominio público · Restauración digital de grano", font=f_txt, fill=gris_claro)

    _tx(draw, (W - m_x, yc), "INTERVENCIÓN VISUAL", f_lbl, terracota, espacio=4, alinear="right")
    t1 = "Transferencia cromática (Nano Banana) sobre"
    t2 = "luminancia óptica original de 1933"
    draw.text((W - m_x - draw.textlength(t1, font=f_txt), yc + _sc(34)), t1, font=f_txt, fill=crema)
    draw.text((W - m_x - draw.textlength(t2, font=f_txt), yc + _sc(70)), t2, font=f_txt, fill=gris_claro)

    # Pie institucional
    yf = _y(BASE_H - 150)
    draw.line((m_x, yf - _sc(26), W - m_x, yf - _sc(26)), fill=(68, 76, 80), width=_sw(1))
    _tx(draw, (m_x, yf), "SOS GALÁPAGOS · USFQ · CC BY 4.0 (INTERVENCIÓN)", _f("Jost-400-Book.ttf", 20), gris_claro, espacio=4)
    _tx(draw, (W - m_x, yf), "BASALTO Y PLATA · SERIE DE ARCHIVO", _f("Jost-400-Book.ttf", 20), gris_claro, espacio=4, alinear="right")

    return _guardar(img, "01_amblyrhynchus_1933.png")


# ---------------------------------------------------------------------------
# PÓSTER 2 · EL PROGRESO · 1888 → 2026 (Rephotography / Fusión diagonal)
# ---------------------------------------------------------------------------
def poster_02_el_progreso():
    print("→ Construyendo 02_el_progreso_1888...")
    bg_rgb = (239, 232, 219)  # papel pergamino algodón cálido
    papel = np.full((ISO_H, ISO_W, 3), np.array(bg_rgb, np.float32) / 255.0, dtype=np.float32)

    ep_full = Image.open(_ruta_foto("el_progreso_1888.jpg")).convert("RGB")
    # Recorte exacto de la fotografía sepia interna (medido por gradiente de borde en ref 3840×3235)
    ep_inner = _crop_escalado(ep_full, (258, 200, 3458, 2768), 3840, 3235)
    # Recorte auténtico de la anotación original a lápiz en el cartón inferior
    nota_pencil = _crop_escalado(ep_full, (1410, 2810, 3790, 3190), 3840, 3235)
    del ep_full

    modern = Image.open(NB / "el_progreso_modern.jpg").convert("RGB")

    marco_w, marco_h = _sc(2080), _sc(1660)
    x0, y0 = (W - marco_w) // 2, _y(460)

    ep_fit = ajustar_cover(ep_inner, marco_w, marco_h, ax=0.5, ay=0.5)
    del ep_inner
    # Ligera compensación vertical para alinear exactamente los picos volcánicos de 1888 y 2026
    mod_fit = _ajustar_cover_nb(modern, marco_w, marco_h, ax=0.5, ay=0.45)
    del modern

    # Realce suave del sepia 1888 para recuperar el detalle de los techos de paja y la sierra
    ep_l = np.asarray(ep_fit.convert("L"), dtype=np.float32) / 255.0
    del ep_fit
    ep_l = normalizar_contraste(ep_l, 1.5, 98.8)
    sepia = tritono(
        ep_l,
        sombra_rgb=(0.18, 0.14, 0.11),
        medio_rgb=(0.56, 0.47, 0.37),
        luz_rgb=(0.95, 0.90, 0.81),
        punto_medio=0.52,
    )
    del ep_l
    mod_arr = np.asarray(mod_fit, dtype=np.float32) / 255.0
    del mod_fit
    # Pequeña calidez editorial al color moderno para armonizar con el papel de algodón
    mod_arr = np.clip(mod_arr * np.array([1.02, 1.00, 0.95], np.float32), 0.0, 1.0)

    # Fusión diagonal limpia (baja-izq 1888 sepia ↔ alta-der 2026 verde esmeralda y cielo dorado)
    yy, xx = np.mgrid[0:marco_h, 0:marco_w].astype(np.float32)
    xn = xx / marco_w
    yn = yy / marco_h
    del xx, yy
    # d > 0 es la zona superior-derecha (2026), d < 0 es inferior-izquierda (1888)
    d = (xn - 0.50) * 1.15 - (yn - 0.46) * 0.92
    del xn, yn
    mask_mod = np.clip((d + 0.004) / 0.008, 0.0, 1.0)[:, :, None]
    comp = sepia * (1.0 - mask_mod) + mod_arr * mask_mod
    del sepia, mod_arr, mask_mod

    # Línea de costura dorada/marfil sutil a lo largo de la diagonal
    costura = np.exp(-((d) / 0.0022) ** 2)[:, :, None]
    del d
    comp = comp * (1.0 - costura * 0.92) + np.array([0.96, 0.93, 0.86], np.float32)[None, None, :] * (costura * 0.92)
    del costura

    papel[y0 : y0 + marco_h, x0 : x0 + marco_w] = comp
    del comp

    # Tira de la caligrafía ORIGINAL a lápiz del cartón de 1888 (fondo limpiado para fundirse con el pergamino)
    nota_w = _sc(1080)
    nota_h = int(round(nota_pencil.height * nota_w / nota_pencil.width))
    nota_rs = nota_pencil.resize((nota_w, nota_h), Image.Resampling.LANCZOS).convert("L")
    del nota_pencil
    # Normalización ajustada para llevar el cartón gris a blanco puro y dejar solo el grafito
    nota_arr = normalizar_contraste(np.asarray(nota_rs, dtype=np.float32) / 255.0, 2.0, 72.0)
    del nota_rs
    nota_arr = np.clip((nota_arr - 0.10) / 0.85, 0.0, 1.0)
    # Desvanecimiento suave en los cuatro bordes de la tira
    ny_g, nx_g = np.mgrid[0:nota_h, 0:nota_w].astype(np.float32)
    fx = _scf(70.0)
    fy = _scf(30.0)
    fade = (
        np.clip(nx_g / fx, 0, 1)
        * np.clip((nota_w - 1 - nx_g) / fx, 0, 1)
        * np.clip(ny_g / fy, 0, 1)
        * np.clip((nota_h - 1 - ny_g) / fy, 0, 1)
    )
    del ny_g, nx_g
    nota_arr = 1.0 - (1.0 - nota_arr) * fade
    del fade
    nota_rgb = duotono(nota_arr, (0.24, 0.19, 0.15), (1.0, 1.0, 1.0), gamma=0.90)
    del nota_arr
    nx0 = (W - nota_w) // 2
    ny0 = y0 + marco_h + _sc(40)
    papel[ny0 : ny0 + nota_h, nx0 : nx0 + nota_w] *= np.clip(nota_rgb, 0.0, 1.0)
    del nota_rgb

    # Grano de papel de algodón continuo en todo el lienzo (incluye bandas ISO A y caligrafía)
    papel = _aplicar_grano_nativo(papel, fuerza=0.017, semilla=23)

    img = Image.fromarray((np.clip(papel, 0, 1) * 255).astype(np.uint8), mode="RGB")
    del papel
    draw = ImageDraw.Draw(img)

    tinta = (43, 36, 30)
    tinta2 = (104, 91, 76)
    oliva = (68, 98, 66)
    regla = (166, 152, 132)
    m_x = _sc(160)

    # Cabecera editorial
    draw.line((m_x, _y(145), W - m_x, _y(145)), fill=regla, width=_sw(2))
    _tx(draw, (m_x, _y(170)), "ARCHIVO VIVO · GALÁPAGOS", _f("Jost-500-Medium.ttf", 28), tinta2, espacio=7)
    _tx(draw, (W - m_x, _y(170)), "LÁMINA II / V", _f("Jost-400-Book.ttf", 26), oliva, espacio=6, alinear="right")

    _tx(draw, (W // 2, _y(245)), "EL PROGRESO", _f("CormorantGaramond-SemiBold.ttf", 132), tinta, espacio=12, alinear="center")
    _tx(draw, (W // 2, _y(386)), "ISLA SAN CRISTÓBAL (CHATHAM)  ·  1888  —  2026", _f("Jost-400-Book.ttf", 25), oliva, espacio=7, alinear="center")

    # Marco y marcas
    b_off = _sw(2)
    draw.rectangle((x0 - b_off, y0 - b_off, x0 + marco_w + b_off, y0 + marco_h + b_off), outline=tinta2, width=_sw(2))
    dibujar_marcas_registro(draw, (x0, y0, x0 + marco_w, y0 + marco_h), regla, largo=_sc(26), sep=_sc(18), ancho=_sw(2))

    # Etiquetas de época dentro del encuadre (esquinas limpias)
    draw.rectangle((x0 + _sc(34), y0 + marco_h - _sc(86), x0 + _sc(290), y0 + marco_h - _sc(32)), fill=(36, 30, 25))
    _tx(draw, (x0 + _sc(162), y0 + marco_h - _sc(72)), "1888 · ARCHIVO", _f("Jost-500-Medium.ttf", 22), (242, 234, 220), espacio=4, alinear="center")

    draw.rectangle((x0 + marco_w - _sc(330), y0 + _sc(34), x0 + marco_w - _sc(34), y0 + _sc(88)), fill=(32, 58, 42))
    _tx(draw, (x0 + marco_w - _sc(182), y0 + _sc(48)), "2026 · VISIÓN COLOR", _f("Jost-500-Medium.ttf", 22), (242, 238, 228), espacio=4, alinear="center")

    # Línea de cita y texto editorial inferior
    yb = ny0 + nota_h + _sc(36)
    draw.line((m_x, yb, W - m_x, yb), fill=regla, width=_sw(2))
    draw.rectangle((W // 2 - _sc(44), yb - _sw(4), W // 2 + _sc(44), yb + _sw(4)), fill=oliva)

    _tx(draw, (W // 2, yb + _sc(44)), "Una de las fotografías más antiguas de Galápagos", _f("OldStandard-Italic.ttf", 52), tinta, espacio=1.5, alinear="center")
    _tx(draw, (W // 2, yb + _sc(128)), "00° 54' S  ·  89° 33' W  ·  HACIENDA EL PROGRESO, TIERRAS ALTAS", _f("Jost-400-Book.ttf", 26), tinta2, espacio=6, alinear="center")

    # Créditos en dos columnas
    yc = yb + _sc(225)
    f_lbl = _f("Jost-500-Medium.ttf", 21)
    f_txt = _f("OldStandard-Regular.ttf", 25)
    _tx(draw, (m_x, yc), "FUENTE HISTÓRICA", f_lbl, oliva, espacio=4)
    draw.text((m_x, yc + _sc(34)), "U.S. Fish Commission, vapor USS Albatross (1888)", font=f_txt, fill=tinta)
    draw.text((m_x, yc + _sc(68)), "NARA / DPLA · Dominio público · Caligrafía original conservada", font=f_txt, fill=tinta2)

    _tx(draw, (W - m_x, yc), "CAPA MODERNA (RECREACIÓN)", f_lbl, oliva, espacio=4, alinear="right")
    t1 = "Paisaje contemporáneo alineado a la cresta de 1888"
    t2 = "Generado con Nano Banana · Referencia artística"
    draw.text((W - m_x - draw.textlength(t1, font=f_txt), yc + _sc(34)), t1, font=f_txt, fill=tinta)
    draw.text((W - m_x - draw.textlength(t2, font=f_txt), yc + _sc(68)), t2, font=f_txt, fill=tinta2)

    yf = _y(BASE_H - 145)
    draw.line((m_x, yf - _sc(26), W - m_x, yf - _sc(26)), fill=regla, width=_sw(1))
    _tx(draw, (m_x, yf), "SOS GALÁPAGOS · USFQ · CC BY 4.0 (INTERVENCIÓN)", _f("Jost-400-Book.ttf", 20), tinta2, espacio=4)
    _tx(draw, (W - m_x, yf), "REPHOTOGRAPHY · SERIE DE ARCHIVO", _f("Jost-400-Book.ttf", 20), tinta2, espacio=4, alinear="right")

    return _guardar(img, "02_el_progreso_1888.png")


# ---------------------------------------------------------------------------
# PÓSTER 3 · SEYMOUR · 1942 (Fusión temporal marítima + Carta náutica)
# ---------------------------------------------------------------------------
def poster_03_seymour():
    print("→ Construyendo 03_seymour_1942...")
    bg_rgb = (13, 32, 46)  # azul abisal marino
    papel = np.full((ISO_H, ISO_W, 3), np.array(bg_rgb, np.float32) / 255.0, dtype=np.float32)

    pby_raw = Image.open(_ruta_foto("pby5_1942.jpg")).convert("L")
    ocean_raw = Image.open(NB / "ocean_modern.jpg").convert("RGB")

    marco_w, marco_h = _sc(2080), _sc(1660)
    x0, y0 = (W - marco_w) // 2, _y(440)

    pby_fit = ajustar_cover(pby_raw, marco_w, marco_h, ax=0.50, ay=0.55)
    del pby_raw
    oc_fit = _ajustar_cover_nb(ocean_raw, marco_w, marco_h, ax=0.50, ay=0.50)
    del ocean_raw

    pby_l = normalizar_contraste(np.asarray(pby_fit, dtype=np.float32) / 255.0, 1.5, 99.0)
    del pby_fit
    oc_arr = np.asarray(oc_fit, dtype=np.float32) / 255.0
    del oc_fit

    # Fusión temporal: el avión PBY-5 y el bote de rescate (en el tercio central/inferior) emergen en
    # plata-archivo dentro del océano turquesa contemporáneo, mediante máscara suave orgánica
    yy, xx = np.mgrid[0:marco_h, 0:marco_w].astype(np.float32)
    xn, yn = xx / marco_w, yy / marco_h
    del xx, yy

    # Elipse inclinada centrada sobre el Catalina (0.56, 0.52) y uniendo la lancha (0.20, 0.69)
    dx1, dy1 = (xn - 0.56) / 0.34, (yn - 0.52) / 0.24
    m_plane = np.exp(-1.55 * (dx1 ** 2 + dy1 ** 2) ** 1.35)
    dx2, dy2 = (xn - 0.20) / 0.22, (yn - 0.69) / 0.14
    m_boat = np.exp(-1.6 * (dx2 ** 2 + dy2 ** 2) ** 1.45)
    del xn, yn, dx1, dy1, dx2, dy2

    # Mezcla global de textura real 1942 en las olas + ventana nítida donde están las naves
    m_subject = np.clip(np.maximum(m_plane, m_boat) * 1.18, 0.0, 1.0)
    del m_plane, m_boat
    # También teñimos el océano moderno con 24% de luminancia real de 1942 (coherencia de oleaje)
    ocean_blend = oc_arr * (0.76 + 0.38 * (pby_l[:, :, None] - 0.35))
    del oc_arr
    np.clip(ocean_blend, 0.0, 1.0, out=ocean_blend)

    # Las embarcaciones/avión en plata-marfil cálido ligeramente contrastado
    pby_plate = duotono(pby_l, (0.04, 0.11, 0.17), (0.97, 0.96, 0.92), gamma=0.92)

    # Resaltar espuma y silueta metálica (screen suave con la foto de archivo en el área del sujeto)
    comp = ocean_blend * (1.0 - m_subject[:, :, None] * 0.92) + pby_plate * (m_subject[:, :, None] * 0.92)
    del ocean_blend, pby_plate
    # Además, realzar las altas luces del fuselaje y las crestas blancas
    espuma = np.clip((pby_l - 0.72) / 0.28, 0.0, 1.0) * m_subject
    del pby_l, m_subject
    comp = np.clip(comp + espuma[:, :, None] * np.array([0.16, 0.18, 0.17], np.float32), 0.0, 1.0)
    del espuma

    papel[y0 : y0 + marco_h, x0 : x0 + marco_w] = comp
    del comp
    papel = _aplicar_grano_nativo(papel, fuerza=0.015, semilla=37)

    img = Image.fromarray((np.clip(papel, 0, 1) * 255).astype(np.uint8), mode="RGB")
    del papel
    draw = ImageDraw.Draw(img, "RGBA")

    marfil = (240, 236, 224)
    turquesa = (98, 198, 206)
    pizarra = (146, 174, 188)
    linea_a = (240, 236, 224, 92)
    turq_a = (98, 198, 206, 125)
    m_x = _sc(160)

    # Cabecera editorial
    draw.line((m_x, _y(145), W - m_x, _y(145)), fill=turq_a, width=_sw(2))
    _tx(draw, (m_x, _y(170)), "ARCHIVO VIVO · GALÁPAGOS", _f("Jost-500-Medium.ttf", 28), pizarra, espacio=7)
    _tx(draw, (W - m_x, _y(170)), "LÁMINA III / V", _f("Jost-400-Book.ttf", 26), turquesa, espacio=6, alinear="right")
    _tx(draw, (W // 2, _y(245)), "SEYMOUR · 1942", _f("OldStandard-Bold.ttf", 118), marfil, espacio=10, alinear="center")

    # Capa gráfica náutica moderna SOBRE la fusión fotográfica
    # Círculo de marcación / sonar centrado sobre el PBY-5 Catalina
    cx_p = x0 + int(marco_w * 0.56)
    cy_p = y0 + int(marco_h * 0.51)
    for rad_b, col, w_l in [(395, linea_a, 2), (440, (98, 198, 206, 110), 1)]:
        rad = _sc(rad_b)
        draw.ellipse((cx_p - rad, cy_p - rad, cx_p + rad, cy_p + rad), outline=col, width=_sw(w_l))
    # Ticks de brújula cada 15 grados
    for deg in range(0, 360, 15):
        ang = np.deg2rad(deg)
        r_in = _scf(395)
        r_out = _scf(418 if deg % 45 == 0 else 407)
        draw.line(
            (cx_p + r_in * np.cos(ang), cy_p + r_in * np.sin(ang), cx_p + r_out * np.cos(ang), cy_p + r_out * np.sin(ang)),
            fill=marfil + (165,),
            width=_sw(2 if deg % 45 == 0 else 1),
        )
    # Líneas de coordenada finísimas cruzando la lámina
    gap_r = _sc(450)
    draw.line((x0, cy_p, cx_p - gap_r, cy_p), fill=linea_a, width=_sw(1))
    draw.line((cx_p + gap_r, cy_p, x0 + marco_w, cy_p), fill=linea_a, width=_sw(1))
    draw.line((cx_p, y0, cx_p, cy_p - gap_r), fill=linea_a, width=_sw(1))
    draw.line((cx_p, cy_p + gap_r, cx_p, y0 + marco_h), fill=linea_a, width=_sw(1))

    # Rosa náutica minimalista en la esquina superior izquierda del mar
    dibujar_rosa_nautica(draw, x0 + _sc(145), y0 + _sc(145), _scf(76), marfil + (225,), ancho=_sw(3))
    draw.rounded_rectangle((x0 + _sc(68), y0 + _sc(230), x0 + _sc(222), y0 + _sc(298)), radius=_sc(6), fill=(13, 32, 46, 165))
    _tx(draw, (x0 + _sc(145), y0 + _sc(238)), "00° 26' S", _f("Jost-400-Book.ttf", 20), marfil + (235,), espacio=3, alinear="center")
    _tx(draw, (x0 + _sc(145), y0 + _sc(266)), "90° 17' W", _f("Jost-400-Book.ttf", 20), turquesa + (240,), espacio=3, alinear="center")

    # Etiqueta discreta del aeroplano sobre fondo translúcido marino
    draw.rounded_rectangle((cx_p - _sc(260), cy_p - _sc(492), cx_p + _sc(260), cy_p - _sc(454)), radius=_sc(4), fill=(13, 32, 46, 165))
    _tx(draw, (cx_p, cy_p - _sc(484)), "PBY-5 CATALINA · VP-52 · 17 ENE 1942", _f("Jost-500-Medium.ttf", 21), marfil + (235,), espacio=4, alinear="center")

    # Marco exterior y marcas de registro
    b_off = _sw(2)
    draw.rectangle((x0 - b_off, y0 - b_off, x0 + marco_w + b_off, y0 + marco_h + b_off), outline=pizarra + (135,), width=_sw(2))
    dibujar_marcas_registro(draw, (x0, y0, x0 + marco_w, y0 + marco_h), turquesa + (155,), largo=_sc(26), sep=_sc(18), ancho=_sw(2))

    # Pie editorial inferior
    yb = y0 + marco_h + _sc(108)
    draw.line((m_x, yb, W - m_x, yb), fill=(98, 198, 206, 120), width=_sw(2))
    draw.rectangle((W // 2 - _sc(44), yb - _sw(4), W // 2 + _sc(44), yb + _sw(4)), fill=turquesa)

    _tx(draw, (W // 2, yb + _sc(50)), "Ecos sobre la bahía de Seymour (Baltra)", _f("CormorantGaramond-Medium.ttf", 62), marfil, espacio=2, alinear="center")
    _tx(draw, (W // 2, yb + _sc(142)), "ESCENA NAVAL DE 1942 INTEGRADA EN EL PACÍFICO CONTEMPORÁNEO", _f("Jost-400-Book.ttf", 24), pizarra, espacio=6, alinear="center")

    yc = yb + _sc(260)
    f_lbl = _f("Jost-500-Medium.ttf", 21)
    f_txt = _f("OldStandard-Regular.ttf", 25)
    _tx(draw, (m_x, yc), "FUENTE HISTÓRICA", f_lbl, turquesa, espacio=4)
    draw.text((m_x, yc + _sc(34)), "U.S. Navy, escuadrón VP-52 (17 de enero de 1942)", font=f_txt, fill=marfil)
    draw.text((m_x, yc + _sc(68)), "Dominio público · Archivo vía Wikimedia Commons", font=f_txt, fill=pizarra)

    _tx(draw, (W - m_x, yc), "INTERVENCIÓN VISUAL", f_lbl, turquesa, espacio=4, alinear="right")
    t1 = "Fusión temporal sobre mar moderno (Nano Banana)"
    t2 = "Retícula náutica y rosa de los vientos editorial"
    draw.text((W - m_x - draw.textlength(t1, font=f_txt), yc + _sc(34)), t1, font=f_txt, fill=marfil)
    draw.text((W - m_x - draw.textlength(t2, font=f_txt), yc + _sc(68)), t2, font=f_txt, fill=pizarra)

    yf = _y(BASE_H - 148)
    draw.line((m_x, yf - _sc(26), W - m_x, yf - _sc(26)), fill=(62, 92, 108, 180), width=_sw(1))
    _tx(draw, (m_x, yf), "SOS GALÁPAGOS · USFQ · CC BY 4.0 (INTERVENCIÓN)", _f("Jost-400-Book.ttf", 20), pizarra, espacio=4)
    _tx(draw, (W - m_x, yf), "FUSIÓN TEMPORAL · SERIE DE ARCHIVO", _f("Jost-400-Book.ttf", 20), pizarra, espacio=4, alinear="right")

    rgb_out = img.convert("RGB")
    del img
    return _guardar(rgb_out, "03_seymour_1942.png")


# ---------------------------------------------------------------------------
# PÓSTER 4 · CHELONOIDIS · 1917 (Collage surreal: Lámina MCZ + Volcanes 3D)
# ---------------------------------------------------------------------------
def _aislar_silueta_caparazon(crop_rgb: np.ndarray, umbral: float = 216.0) -> np.ndarray:
    """Devuelve máscara suave [0..1] de un caparazón oscuro sobre fondo crema de lámina científica."""
    luma = crop_rgb.mean(axis=2)
    raw = luma < umbral
    # Cerrar huecos de las líneas blancas entre placas del caparazón
    closed = binary_closing(raw, iterations=9)
    filled = binary_fill_holes(closed)
    # Suavizar levemente el borde para antialias editorial
    soft = gaussian_filter(filled.astype(np.float32), sigma=1.6)
    return np.clip(soft, 0.0, 1.0)


def poster_04_tortuga():
    print("→ Construyendo 04_chelonoidis_1917...")
    crema_papel = np.array([242, 235, 222], np.float32) / 255.0
    papel = np.full((ISO_H, ISO_W, 3), crema_papel, dtype=np.float32)

    plate = Image.open(_ruta_foto("tortuga_1917.jpg")).convert("RGB")
    p_arr = np.asarray(plate, dtype=np.float32)
    del plate

    # Tres vistas ortogonales de la lámina 19 de Harvard MCZ (Samuel Garman, 1917)
    b1 = p_arr[200:1205, 495:1810]   # Dorsal (superior)
    b2 = p_arr[1220:1880, 445:1835]  # Perfil (media) — recorte limpio sin el "2" impreso
    b3 = p_arr[1875:2945, 485:1840]  # Plastrón con "4476" (inferior)

    # Máscaras limpias de cada caparazón
    m1 = _aislar_silueta_caparazon(b1, 215.0)
    m2 = _aislar_silueta_caparazon(b2, 214.0)
    m3 = _aislar_silueta_caparazon(b3, 214.0)

    # Textura moderna Nano Banana (lava basáltica, poza turquesa, oro, helechos) para la vista dorsal
    inlay_nb = Image.open(NB / "tortoise_inlay.jpg").convert("RGB")
    inlay1 = np.asarray(_ajustar_cover_nb(inlay_nb, b1.shape[1], b1.shape[0]), dtype=np.float32) / 255.0
    # Mezcla surreal: el relieve de las placas hexagonales de 1917 (grabado fino) modela la textura viva
    b1_l = normalizar_contraste(b1.mean(axis=2) / 255.0, 2.0, 96.0)
    s1 = np.clip(inlay1 * (0.62 + 0.72 * b1_l[:, :, None]) + 0.08 * b1_l[:, :, None], 0.0, 1.0)
    # Resaltar las suturas claras entre escudos con tinta crema suave
    suturas1 = np.clip((b1_l - 0.68) / 0.30, 0.0, 1.0) * m1
    s1 = np.clip(s1 + suturas1[:, :, None] * np.array([0.22, 0.20, 0.16], np.float32), 0.0, 1.0)

    # Vista media (perfil): ¡nuestro render 3D REAL de las calderas volcánicas de Isabela/Fernandina!
    if VISTA_SOL_NPY.exists():
        vs = np.load(VISTA_SOL_NPY).astype(np.float32)
        # Rotar 90° para que las calderas se tiendan horizontalmente dentro del domo del caparazón
        vs_rot = np.rot90(vs)
        vs_n = normalizar_contraste(vs_rot, 2.0, 99.0)
        vs_img = Image.fromarray((vs_n * 255).astype(np.uint8))
        vs_fit = np.asarray(ajustar_cover(vs_img, b2.shape[1], b2.shape[0], ax=0.5, ay=0.45), dtype=np.float32) / 255.0
        # Paleta mineral cálida-malva (guiño directo a arte-mapas/volcanes-del-oeste)
        rel_rgb = tritono(
            vs_fit,
            sombra_rgb=(0.17, 0.14, 0.18),
            medio_rgb=(0.64, 0.45, 0.37),
            luz_rgb=(0.97, 0.90, 0.78),
            punto_medio=0.48,
        )
    else:
        rel_rgb = np.asarray(_ajustar_cover_nb(inlay_nb, b2.shape[1], b2.shape[0]), dtype=np.float32) / 255.0
    del inlay_nb
    b2_l = normalizar_contraste(b2.mean(axis=2) / 255.0, 2.0, 96.0)
    # Las líneas de crecimiento del caparazón atraviesan las calderas reales
    s2 = np.clip(rel_rgb * (0.64 + 0.62 * b2_l[:, :, None]), 0.0, 1.0)
    suturas2 = np.clip((b2_l - 0.74) / 0.25, 0.0, 1.0) * m2
    s2 = np.clip(s2 + suturas2[:, :, None] * np.array([0.28, 0.24, 0.19], np.float32), 0.0, 1.0)

    # Vista inferior (plastrón con número de museo "4476"): pura tinta archival sepia-grafito
    b3_l = normalizar_contraste(b3.mean(axis=2) / 255.0, 2.0, 96.0)
    s3 = duotono(b3_l, (0.14, 0.12, 0.10), (0.94, 0.90, 0.83), gamma=0.95)
    del p_arr, b1, b2, b3, b1_l, b2_l, b3_l, inlay1, suturas1, suturas2, rel_rgb

    # Colocar las 3 piezas a escala armónica y centradas sobre el papel crema
    def pegar_mascara(canvas, rgb_patch, mask_patch, cy, target_w):
        ph, pw = rgb_patch.shape[:2]
        th = int(round(ph * target_w / pw))
        rgb_rs = np.asarray(
            Image.fromarray((np.clip(rgb_patch, 0, 1) * 255).astype(np.uint8)).resize((target_w, th), Image.Resampling.LANCZOS),
            dtype=np.float32,
        ) / 255.0
        m_rs = np.asarray(
            Image.fromarray((np.clip(mask_patch, 0, 1) * 255).astype(np.uint8)).resize((target_w, th), Image.Resampling.LANCZOS),
            dtype=np.float32,
        ) / 255.0
        px = (W - target_w) // 2
        py = cy - th // 2
        sub = canvas[py : py + th, px : px + target_w]
        canvas[py : py + th, px : px + target_w] = sub * (1.0 - m_rs[:, :, None]) + rgb_rs * m_rs[:, :, None]
        return (px, py, px + target_w, py + th)

    pegar_mascara(papel, s1, m1, cy=_y(905), target_w=_sc(1080))
    pegar_mascara(papel, s2, m2, cy=_y(1650), target_w=_sc(1180))
    pegar_mascara(papel, s3, m3, cy=_y(2315), target_w=_sc(1030))
    del s1, s2, s3, m1, m2, m3

    papel = _aplicar_grano_nativo(papel, fuerza=0.017, semilla=53)
    img = Image.fromarray((np.clip(papel, 0, 1) * 255).astype(np.uint8), mode="RGB")
    del papel
    draw = ImageDraw.Draw(img)

    tinta = (38, 32, 27)
    tinta2 = (108, 94, 80)
    terracota = (182, 84, 56)
    regla = (168, 152, 132)
    m_x = _sc(160)

    # Marco editorial de museo
    draw.rectangle((_sc(100), _y(100), W - _sc(100), _y(BASE_H - 100)), outline=regla, width=_sw(2))
    draw.line((m_x, _y(150), W - m_x, _y(150)), fill=regla, width=_sw(2))
    _tx(draw, (m_x, _y(174)), "ARCHIVO VIVO · GALÁPAGOS", _f("Jost-500-Medium.ttf", 26), tinta2, espacio=7)
    _tx(draw, (W - m_x, _y(174)), "LÁMINA IV / V", _f("Jost-400-Book.ttf", 25), terracota, espacio=6, alinear="right")

    _tx(draw, (W // 2, _y(248)), "CHELONOIDIS", _f("CormorantGaramond-SemiBold.ttf", 124), tinta, espacio=12, alinear="center")
    _tx(draw, (W // 2, _y(384)), "ANATOMÍA DEL TIEMPO  ·  ESPÉCIMEN 4476  ·  1917", _f("Jost-400-Book.ttf", 24), terracota, espacio=7, alinear="center")

    # Etiquetas de lámina científica en los márgenes (guiño al 1 / 2 / 3 original de MCZ)
    f_num = _f("OldStandard-Italic.ttf", 44)
    f_cap = _f("Jost-400-Book.ttf", 20)
    lx = _sc(220)
    draw.text((lx, _y(880)), "I", font=f_num, fill=terracota)
    _tx(draw, (lx, _y(938)), "CAPARAZÓN", f_cap, tinta2, espacio=3)
    _tx(draw, (lx, _y(964)), "FLORA Y LAVA", f_cap, tinta2, espacio=3)

    draw.text((lx, _y(1625)), "II", font=f_num, fill=terracota)
    _tx(draw, (lx, _y(1683)), "PERFIL", f_cap, tinta2, espacio=3)
    _tx(draw, (lx, _y(1709)), "CALDERAS 3D", f_cap, tinta2, espacio=3)

    draw.text((lx, _y(2290)), "III", font=f_num, fill=terracota)
    _tx(draw, (lx, _y(2348)), "PLASTRÓN", f_cap, tinta2, espacio=3)
    _tx(draw, (lx, _y(2374)), "TINTA 1917", f_cap, tinta2, espacio=3)

    # Guías punteadas ultra sutiles en el margen derecho
    for yy_b, lbl_r in [(905, "ESCUDO · BASALTO"), (1650, "ISABELA / FERNANDINA"), (2315, "MCZ · PLATE 19")]:
        yy_c = _y(yy_b)
        draw.line((W - _sc(460), yy_c, W - _sc(400), yy_c), fill=regla, width=_sw(1))
        _tx(draw, (W - _sc(385), yy_c - _sc(12)), lbl_r, f_cap, tinta2, espacio=3)

    # Pie editorial limpio
    yb = _y(2795)
    draw.line((m_x, yb, W - m_x, yb), fill=regla, width=_sw(2))
    draw.rectangle((W // 2 - _sc(44), yb - _sw(4), W // 2 + _sc(44), yb + _sw(4)), fill=terracota)
    _tx(draw, (W // 2, yb + _sc(34)), "Tortuga gigante de Galápagos · Collage científico", _f("OldStandard-Italic.ttf", 46), tinta, espacio=1.5, alinear="center")
    _tx(draw, (W // 2, yb + _sc(106)), "LÁMINA 19 DE SAMUEL GARMAN (1917, HARVARD MCZ / BHL, DP)  ·  RELIEVE 3D PROPIO + NANO BANANA", _f("Jost-400-Book.ttf", 20), tinta2, espacio=4, alinear="center")

    yf = _y(BASE_H - 150)
    _tx(draw, (m_x, yf), "SOS GALÁPAGOS · USFQ · CC BY 4.0 (INTERVENCIÓN)", _f("Jost-400-Book.ttf", 19), tinta2, espacio=4)
    _tx(draw, (W - m_x, yf), "COLLAGE EDITORIAL · SERIE DE ARCHIVO", _f("Jost-400-Book.ttf", 19), tinta2, espacio=4, alinear="right")

    return _guardar(img, "04_chelonoidis_1917.png")


# ---------------------------------------------------------------------------
# PÓSTER 5 · ARCTURUS · 1925 (Estilo Fifty-Nine Parks × NASA JPL × Archivo)
# ---------------------------------------------------------------------------
def poster_05_arcturus():
    print("→ Construyendo 05_arcturus_1925...")
    crema_rgb = (245, 239, 228)
    papel = np.full((ISO_H, ISO_W, 3), np.array(crema_rgb, np.float32) / 255.0, dtype=np.float32)

    backdrop = Image.open(NB / "arcturus_backdrop.png").convert("RGB")
    bw, bh = _sc(2080), _sc(2320)
    bx0, by0 = (W - bw) // 2, _y(160)
    bd_fit = np.asarray(_ajustar_cover_nb(backdrop, bw, bh, ax=0.5, ay=0.5), dtype=np.float32) / 255.0
    del backdrop

    # Pegar el fondo serigráfico moderno (cielo coral-ocre + horizonte volcánico + océano índigo)
    papel[by0 : by0 + bh, bx0 : bx0 + bw] = bd_fit
    del bd_fit

    # Fotografía real de 1925: The Boom-Walk over the Side of the Arcturus (BHL / NYZS)
    arc_raw = Image.open(_ruta_foto("arcturus_fig3.jpg")).convert("L")
    arc_crop = arc_raw.crop((458, 146, 3092, 1932))
    del arc_raw
    arc_l = normalizar_contraste(np.asarray(arc_crop, dtype=np.float32) / 255.0, 2.0, 98.5)
    del arc_crop

    # Ventana de arco / portal clásico mid-century incrustada sobre la zona oceánica del póster
    pw, ph = _sc(1480), _sc(1020)
    px0 = (W - pw) // 2
    py0 = by0 + _sc(1140)

    arc_fit = np.asarray(ajustar_cover(Image.fromarray((arc_l * 255).astype(np.uint8)), pw, ph, ax=0.56, ay=0.52), dtype=np.float32) / 255.0
    del arc_l
    # Tratamiento duotono serigrafía (índigo profundo y crema solar cálida — armoniza con el fondo)
    arc_duo = tritono(
        arc_fit,
        sombra_rgb=(0.08, 0.16, 0.26),
        medio_rgb=(0.24, 0.44, 0.56),
        luz_rgb=(0.96, 0.90, 0.78),
        punto_medio=0.52,
    )
    del arc_fit

    # Máscara con esquinas suavemente redondeadas (cápsula de museo / portal moderno)
    mask_im = Image.new("L", (pw, ph), 0)
    md = ImageDraw.Draw(mask_im)
    md.rounded_rectangle((0, 0, pw, ph), radius=_sc(42), fill=255)
    m_arr = np.asarray(mask_im, dtype=np.float32) / 255.0
    del mask_im

    sub_b = papel[py0 : py0 + ph, px0 : px0 + pw]
    papel[py0 : py0 + ph, px0 : px0 + pw] = sub_b * (1.0 - m_arr[:, :, None]) + arc_duo * m_arr[:, :, None]
    del arc_duo, m_arr

    # Sutil textura unificada de papel de algodón / risografía en todo el lienzo ISO A
    papel = _aplicar_grano_nativo(papel, fuerza=0.019, semilla=71)

    img = Image.fromarray((np.clip(papel, 0, 1) * 255).astype(np.uint8), mode="RGB")
    del papel
    draw = ImageDraw.Draw(img)

    indigo = (18, 36, 56)
    coral = (196, 86, 62)
    ocre = (196, 138, 62)
    crema = (245, 239, 228)
    tinta2 = (92, 82, 74)
    m_x = _sc(160)

    # Borde crema nítido alrededor de la foto incrustada (estilo Fifty-Nine Parks)
    o1, o2 = _sc(10), _sc(18)
    draw.rounded_rectangle((px0 - o1, py0 - o1, px0 + pw + o1, py0 + ph + o1), radius=_sc(50), outline=crema, width=_sw(10))
    draw.rounded_rectangle((px0 - o2, py0 - o2, px0 + pw + o2, py0 + ph + o2), radius=_sc(56), outline=indigo, width=_sw(2))

    # Etiqueta superior dentro del cielo serigráfico
    _tx(draw, (W // 2, by0 + _sc(130)), "GALÁPAGOS  ·  EXPEDICIÓN OCEANOGRÁFICA  ·  1925", _f("Jost-500-Medium.ttf", 28), indigo, espacio=7, alinear="center")
    _tx(draw, (W // 2, by0 + _sc(205)), "ARCTURUS", _f("Jost-500-Medium.ttf", 210), indigo, espacio=22, alinear="center")
    # Línea fina de acento coral bajo el título
    draw.rectangle((W // 2 - _sc(120), by0 + _sc(448), W // 2 + _sc(120), by0 + _sc(455)), fill=coral)
    _tx(draw, (W // 2, by0 + _sc(485)), "El mundo perdido de William Beebe", _f("CormorantGaramond-SemiBold.ttf", 58), indigo, espacio=2, alinear="center")

    # Etiqueta pie dentro del portal (margen limpio)
    draw.rectangle((px0 + _sc(38), py0 + ph - _sc(82), px0 + _sc(505), py0 + ph - _sc(32)), fill=indigo)
    _tx(draw, (px0 + _sc(271), py0 + ph - _sc(69)), "THE BOOM-WALK · FIG. 3 · BHL", _f("Jost-400-Book.ttf", 20), crema, espacio=4, alinear="center")

    # Marco exterior fino del póster
    b_off = _sw(2)
    draw.rectangle((bx0 - b_off, by0 - b_off, bx0 + bw + b_off, by0 + bh + b_off), outline=indigo, width=_sw(3))

    # Bloque tipográfico inferior sobre el papel crema (estilo parque nacional moderno)
    yb = by0 + bh + _sc(70)
    draw.line((m_x, yb, W - m_x, yb), fill=indigo, width=_sw(3))
    _tx(draw, (m_x, yb + _sc(34)), "LÁMINA V / V", _f("Jost-500-Medium.ttf", 26), coral, espacio=6)
    _tx(draw, (W // 2, yb + _sc(24)), "ARCHIVO VIVO · GALÁPAGOS", _f("Jost-500-Medium.ttf", 30), indigo, espacio=8, alinear="center")
    _tx(draw, (W - m_x, yb + _sc(34)), "NYZS · 1925", _f("Jost-500-Medium.ttf", 26), indigo, espacio=6, alinear="right")

    f_s = _f("OldStandard-Italic.ttf", 40)
    _tx(draw, (W // 2, yb + _sc(102)), "«Treinta pies sobre aguas vírgenes del Pacífico»", f_s, tinta2, espacio=1.2, alinear="center")

    # Créditos de archivo
    yf = _y(BASE_H - 235)
    f_c = _f("Jost-400-Book.ttf", 20)
    _tx(draw, (W // 2, yf), "FOTO: THE ARCTURUS ADVENTURE (1926, WILLIAM BEEBE / RUTH ROSE, BHL — SIN RESTRICCIONES)", f_c, tinta2, espacio=3, alinear="center")
    _tx(draw, (W // 2, yf + _sc(38)), "ILUSTRACIÓN SERIGRÁFICA: NANO BANANA  ·  SOS GALÁPAGOS · USFQ · CC BY 4.0 (INTERVENCIÓN)", f_c, tinta2, espacio=3, alinear="center")

    # Cinco pastillas de paleta (detalle de diseño gráfico contemporáneo)
    swatches = [indigo, (42, 92, 114), coral, ocre, (238, 196, 128)]
    sw_w, sw_h, sw_gap = _sc(42), _sc(24), _sc(16)
    sw_total = len(swatches) * sw_w + (len(swatches) - 1) * sw_gap
    sx = (W - sw_total) // 2
    sy_top = _y(BASE_H - 134)
    for col in swatches:
        draw.rectangle((sx, sy_top, sx + sw_w, sy_top + sw_h), fill=col)
        sx += sw_w + sw_gap

    return _guardar(img, "05_arcturus_1925.png")


def main():
    asegurar_dirs()
    modo = f"IMPRENTA ISO A ({ISO_W}×{ISO_H} px @ 300 DPI, interno {W}×{H}, S={S:.4f})" if IMPRENTA else f"NORMAL ({W}×{H} px)"
    print(f"Modo: {modo}\nSalida: {OUT_DIR}")
    hechos = []
    for fn in (
        poster_01_iguana,
        poster_02_el_progreso,
        poster_03_seymour,
        poster_04_tortuga,
        poster_05_arcturus,
    ):
        p = fn()
        hechos.append(p)
        gc.collect()
    print("\n✓ Pósters generados:")
    for p in hechos:
        mb = p.stat().st_size / (1024 * 1024)
        print(f"  - {p} ({mb:.1f} MB)")


if __name__ == "__main__":
    main()
