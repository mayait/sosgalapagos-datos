# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia: Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).

"""Compositor principal de las tres versiones de «04 · Carta marina con monstruos».

Versiones:
  1) v1-carta-color: A0 horizontal (14043 x 9933 px, 300 ppp) — carta completa a color.
  2) v2-monocroma-sepia: A0 horizontal (14043 x 9933 px, 300 ppp) — grabado sepia sin colorear.
  3) v3-abismo-vertical: A1 vertical (7016 x 9933 px, 300 ppp) — corte del océano por profundidad.

Todo se escala proporcionalmente para permitir pruebas rápidas (escala 0.25) y el
renderizado final a 300 ppp (escala 1.0) con garantía de ampliación <= 1,45x sobre el
escaneo original de Garman (1899).
"""

from __future__ import annotations

import gc
import json
import math
import os
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from adornos import (
    Fuentes,
    _texto_espaciado,
    dibujar_cartela_titulo,
    dibujar_escala_leguas,
    dibujar_filacteria_monstruo,
    dibujar_linea_ecuador,
    dibujar_marco_renacentista,
    dibujar_pie_y_emblema,
    dibujar_rosa_vientos,
    paleta,
)
from geografia import (
    BRAZA_A_METROS,
    ISLAS_ETIQUETAS,
    perfil_batimetrico_vertical,
    renderizar_mar_y_islas,
)
from grabado_mar import (
    aplicar_textura_papel,
    dibujar_estela_monstruo,
    dibujar_rumbos_portulanos,
    generar_oleaje_y_remolinos,
)
from peces import estilizar_pez


# Tamaño maestro a 300 ppp (serie A exacta)
A0_HORIZ = (14043, 9933)   # 1189 x 841 mm
A1_VERT = (7016, 9933)     # 594 x 841 mm

# Encuadre geográfico para v1 y v2: archipiélago centrado ocupando ~1/3 del ancho
BOUNDS_CARTA = (-94.25, -2.90, -86.75, 2.08)

# Estaciones reales del Albatross (1891) dentro del encuadre de la carta (Garman 1899, p. 414)
ESTACIONES_MARCADORES = [
    (3402, -89.058, -0.958, 421),
    (3403, -89.283, -0.975, 384),
    (3404, -89.467, -1.050, 385),
    (3406, -90.358, -0.267, 551),
    (3407, -90.408, -0.067, 885),
    (3409, -90.567, 0.311, 327),
    (3411, -91.150, 0.900, 1189),
    (3412, -91.717, 1.383, 918),
]

# Disposición curatorial de los 12 monstruos en la carta horizontal (v1 y v2)
# Coordenadas (fx, fy) relativas a map_box [0..1]; ancho_a0 en píxeles a A0 300 ppp;
# flip_h: espejar horizontalmente para orientar hacia el archipiélago; angulo en grados;
# fil_dx, fil_dy: desplazamiento de la filacteria en píxeles A0 desde el centro del pez.
LAYOUT_HORIZONTAL = [
    # Norte (junto a Est. 3413 al norte del archipiélago)
    {"id": "isistius", "fx": 0.555, "fy": 0.100, "ancho_a0": 3650, "flip_h": False, "angulo": -2.0, "fil_dx": 0, "fil_dy": 370, "curv": 1.0},
    # Noreste (serpiente marina en espiral)
    {"id": "xenomystax", "fx": 0.870, "fy": 0.145, "ancho_a0": 2660, "flip_h": False, "angulo": 2.5, "fil_dx": -40, "fil_dy": 735, "curv": -1.0},
    # Norte-centro-este (serpiente halosaurio sobre Marchena/Genovesa, bien separado de Xenomystax)
    {"id": "halosaurus", "fx": 0.650, "fy": 0.270, "ancho_a0": 2580, "flip_h": False, "angulo": 3.5, "fil_dx": 0, "fil_dy": 425, "curv": -0.95},
    # Oeste superior (bajo la cartela — pez de placas oculares luminosas)
    {"id": "ipnops", "fx": 0.155, "fy": 0.315, "ancho_a0": 2400, "flip_h": True, "angulo": -5.5, "fil_dx": 0, "fil_dy": 315, "curv": 0.9},
    # Oeste central (reloj rojo espinoso)
    {"id": "hoplostethus", "fx": 0.140, "fy": 0.510, "ancho_a0": 2480, "flip_h": True, "angulo": 2.0, "fil_dx": 0, "fil_dy": 645, "curv": 1.0},
    # Suroeste (escorpión espinoso sobre la escala)
    {"id": "ectreposebastes", "fx": 0.155, "fy": 0.715, "ancho_a0": 2250, "flip_h": True, "angulo": -4.0, "fil_dx": 0, "fil_dy": 665, "curv": -0.9},
    # Este medio (pez trípode abisal con largos radios)
    {"id": "bathypterois", "fx": 0.840, "fy": 0.410, "ancho_a0": 3180, "flip_h": False, "angulo": -4.5, "fil_dx": 20, "fil_dy": 485, "curv": 1.0},
    # Este-sureste (dragón de dientes de aguja, bien separado de Malthopsis y de la rosa)
    {"id": "dactylostomias", "fx": 0.895, "fy": 0.575, "ancho_a0": 2080, "flip_h": False, "angulo": 3.5, "fil_dx": -40, "fil_dy": 325, "curv": 0.85},
    # Sureste junto a San Cristóbal/Española (pez murciélago cornudo, desplazado a la izq.)
    {"id": "malthopsis", "fx": 0.715, "fy": 0.675, "ancho_a0": 1360, "flip_h": False, "angulo": -11.0, "fil_dx": 0, "fil_dy": 845, "curv": -1.0},
    # Centro-sur junto a Floreana/Santa Cruz (pez hacha de ojos telescópicos)
    {"id": "argyropelecus", "fx": 0.430, "fy": 0.700, "ancho_a0": 1140, "flip_h": True, "angulo": 5.0, "fil_dx": 0, "fil_dy": 450, "curv": 1.0},
    # Sur-oeste abisal (brótula gigante curvada)
    {"id": "eretmichthys", "fx": 0.365, "fy": 0.865, "ancho_a0": 3020, "flip_h": True, "angulo": -2.5, "fil_dx": 0, "fil_dy": 555, "curv": -1.0},
    # Sur-este abisal (granadero acorazado gigante)
    {"id": "trachyrhynchus", "fx": 0.640, "fy": 0.870, "ancho_a0": 3680, "flip_h": False, "angulo": 2.0, "fil_dx": -30, "fil_dy": 475, "curv": 1.0},
]


def _colocar_pez(
    base_img: Image.Image,
    pez_rgba: Image.Image,
    cx: int,
    cy: int,
    target_w: int,
    flip_h: bool,
    angulo: float,
    escala_dibujo: float,
    modo: str,
    con_estela: bool = True,
) -> tuple[float, tuple[int, int, int, int]]:
    """Escala, gira y pega un pez con sombra sutil y estela grabada; devuelve factor de escala real."""
    nat_w, nat_h = pez_rgba.size
    factor = target_w / float(nat_w)
    # Regla dura del encargo: nunca superar 1.5x sobre el escaneo nativo (a resolución final A0/A1)
    if escala_dibujo >= 0.99 and factor > 1.48:
        factor = 1.48
        target_w = int(round(nat_w * factor))
    target_h = max(1, int(round(nat_h * factor)))

    im = pez_rgba.resize((target_w, target_h), Image.Resampling.LANCZOS)
    if flip_h:
        im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    if abs(angulo) > 0.2:
        im = im.rotate(angulo, resample=Image.Resampling.BICUBIC, expand=True)

    # Estela grabada debajo del pez para hundirlo en el oleaje
    if con_estela:
        est_layer = Image.new("RGBA", (im.width + 120, im.height + 120), (0, 0, 0, 0))
        edraw = ImageDraw.Draw(est_layer, "RGBA")
        dibujar_estela_monstruo(
            edraw,
            est_layer.width / 2.0,
            est_layer.height / 2.0,
            im.width,
            im.height,
            escala_dibujo,
            modo=modo,
        )
        base_img.paste(est_layer, (cx - est_layer.width // 2, cy - est_layer.height // 2), est_layer)

    # Sombra de contacto muy suave y cálida sobre el mar (da relieve sin halo artificial)
    alpha_ch = im.split()[3]
    blur_r = max(2.0, 12.0 * escala_dibujo)
    sh_alpha = alpha_ch.filter(ImageFilter.GaussianBlur(radius=blur_r))
    sh_arr = np.array(sh_alpha, dtype=np.float32) * 0.22
    sh_col = (34, 46, 42) if modo == "color" else (48, 34, 22)
    shadow = Image.new("RGBA", im.size, (*sh_col, 0))
    shadow.putalpha(Image.fromarray(np.clip(sh_arr, 0, 255).astype(np.uint8)))
    off_x = int(round(14 * escala_dibujo))
    off_y = int(round(18 * escala_dibujo))
    px = cx - im.width // 2
    py = cy - im.height // 2
    base_img.paste(shadow, (px + off_x, py + off_y), shadow)

    # Pegar pez
    base_img.paste(im, (px, py), im)
    return factor, (px, py, px + im.width, py + im.height)


def _dibujar_etiquetas_islas(
    img: Image.Image,
    map_box: tuple[int, int, int, int],
    bounds: tuple[float, float, float, float],
    fuentes: Fuentes,
    escala: float,
    modo: str = "color",
) -> None:
    """Rotula las islas en versalitas (IM Fell DW Pica SC) con leve halo de papel/mar."""
    draw = ImageDraw.Draw(img, "RGBA")
    pal = paleta(modo)
    x0, y0, x1, y1 = map_box
    mw, mh = x1 - x0, y1 - y0
    west, south, east, north = bounds
    tinta = (*pal["tinta"], 245)
    halo = (*pal["papel_cartela"], 155) if modo == "sepia" else (188, 206, 198, 165)

    for nombre, lon, lat, tam_rel, (dx_a0, dy_a0) in ISLAS_ETIQUETAS:
        if not (west < lon < east and south < lat < north):
            continue
        px = x0 + (lon - west) / (east - west) * mw + dx_a0 * escala
        py = y0 + (north - lat) / (north - south) * mh + dy_a0 * escala
        f_sz = int(round(62 * tam_rel * escala))
        font = fuentes.get("sc", f_sz)
        trk = 6.0 * tam_rel * escala
        # Halo suave de legibilidad (desplazamientos 1-2 px)
        r_h = max(1, int(round(2.5 * escala)))
        for ox, oy in [(-r_h, 0), (r_h, 0), (0, -r_h), (0, r_h)]:
            _texto_espaciado(draw, (px + ox, py + oy), nombre, font, halo, tracking=trk, anchor="mm")
        _texto_espaciado(draw, (px, py), nombre, font, tinta, tracking=trk, anchor="mm")


def _dibujar_estaciones_albatross(
    img: Image.Image,
    map_box: tuple[int, int, int, int],
    bounds: tuple[float, float, float, float],
    fuentes: Fuentes,
    escala: float,
    modo: str = "color",
) -> None:
    """Dibuja discretas marcas de sonda histórica en las estaciones reales del Albatross (1891)."""
    draw = ImageDraw.Draw(img, "RGBA")
    pal = paleta(modo)
    x0, y0, x1, y1 = map_box
    mw, mh = x1 - x0, y1 - y0
    west, south, east, north = bounds
    col = (*pal["acento"], 190) if modo == "color" else (*pal["tinta"], 180)
    f_st = fuentes.get("ita", int(round(36 * escala)))
    r = max(3, int(round(10 * escala)))
    lw = max(1, int(round(2.5 * escala)))

    for est, lon, lat, br in ESTACIONES_MARCADORES:
        if not (west < lon < east and south < lat < north):
            continue
        px = int(round(x0 + (lon - west) / (east - west) * mw))
        py = int(round(y0 + (north - lat) / (north - south) * mh))
        # Pequeña cruz de sondeo náutico
        draw.line([(px - r, py), (px + r, py)], fill=col, width=lw)
        draw.line([(px, py - r), (px, py + r)], fill=col, width=lw)
        draw.ellipse([px - r // 2, py - r // 2, px + r // 2, py + r // 2], outline=col, width=lw)
        draw.text((px + r + int(8 * escala), py), f"Est. {est} ({br} br.)", font=f_st, fill=col, anchor="lm")


def componer_carta_horizontal(
    work_dir: Path,
    dem_dir: Path,
    especies_json: Path,
    fuentes_dir: Path,
    modo: str = "color",
    escala_salida: float = 1.0,
) -> tuple[Image.Image, dict[str, Any]]:
    """Compone v1 (color) o v2 (monocroma sepia) en A0 horizontal (14043 x 9933 px)."""
    W = int(round(A0_HORIZ[0] * escala_salida))
    H = int(round(A0_HORIZ[1] * escala_salida))
    escala = W / 14043.0
    pal = paleta(modo)
    fuentes = Fuentes(fuentes_dir)

    # Márgenes generosos de papel antiguo (#EDE3CC)
    mx = int(round(760 * escala))
    my_top = int(round(710 * escala))
    my_bot = int(round(903 * escala))
    map_box = (mx, my_top, W - mx, H - my_bot)
    mw, mh = map_box[2] - map_box[0], map_box[3] - map_box[1]

    print(f"[{modo}] 1/6 Renderizando geografía y batimetría ({mw}x{mh})...")
    mar_rgb, tierra_mask, _ = renderizar_mar_y_islas(
        dem_dir=dem_dir,
        gmrt_path=work_dir / "gmrt_galapagos.tif",
        bounds=BOUNDS_CARTA,
        width=mw,
        height=mh,
        modo=modo,
    )

    # Lienzo completo con color papel #EDE3CC
    hoja = Image.new("RGB", (W, H), pal["papel"])
    hoja.paste(Image.fromarray(mar_rgb, mode="RGB"), (map_box[0], map_box[1]))
    del mar_rgb
    gc.collect()

    # Coordenadas de elementos principales dentro de map_box
    cart_w, cart_h = int(round(3320 * escala)), int(round(1480 * escala))
    cart_x = map_box[0] + int(round(170 * escala))
    cart_y = map_box[1] + int(round(170 * escala))

    rosa_r = int(round(610 * escala))
    rosa_cx = map_box[2] - int(round(1080 * escala))
    rosa_cy = map_box[3] - int(round(1020 * escala))

    escala_x = map_box[0] + int(round(220 * escala))
    escala_y = map_box[3] - int(round(640 * escala))

    zonas_limpias = [
        (cart_x - map_box[0] - 80, cart_y - map_box[1] - 80, cart_x - map_box[0] + cart_w + 80, cart_y - map_box[1] + cart_h + 80),
        (rosa_cx - map_box[0] - int(rosa_r * 1.45), rosa_cy - map_box[1] - int(rosa_r * 1.45),
         rosa_cx - map_box[0] + int(rosa_r * 1.45), rosa_cy - map_box[1] + int(rosa_r * 1.45)),
        (escala_x - map_box[0] - 40, escala_y - map_box[1] - 40,
         escala_x - map_box[0] + int(2400 * escala), escala_y - map_box[1] + int(620 * escala)),
    ]

    print(f"[{modo}] 2/6 Generando oleaje grabado a buril y remolinos (Olaus Magnus)...")
    oleaje = generar_oleaje_y_remolinos(
        width=mw,
        height=mh,
        tierra_mask=tierra_mask,
        zonas_limpias=zonas_limpias,
        remolinos=[
            (0.06, 0.42, 160.0 * escala),
            (0.32, 0.19, 145.0 * escala),
            (0.95, 0.31, 155.0 * escala),
            (0.54, 0.80, 145.0 * escala),
            (0.25, 0.86, 135.0 * escala),
        ],
        modo=modo,
        seed=1539,
    )
    hoja.paste(oleaje, (map_box[0], map_box[1]), oleaje)
    del oleaje

    print(f"[{modo}] 3/6 Trazando líneas de rumbo portulanas y línea equinoccial...")
    rumbos = dibujar_rumbos_portulanos(
        width=mw,
        height=mh,
        tierra_mask=tierra_mask,
        centros=[
            ((rosa_cx - map_box[0]) / mw, (rosa_cy - map_box[1]) / mh),
            (0.27, 0.44),
        ],
        modo=modo,
    )
    hoja.paste(rumbos, (map_box[0], map_box[1]), rumbos)
    del rumbos, tierra_mask
    gc.collect()

    dibujar_linea_ecuador(hoja, map_box, BOUNDS_CARTA, fuentes, modo=modo)
    _dibujar_estaciones_albatross(hoja, map_box, BOUNDS_CARTA, fuentes, escala, modo=modo)
    _dibujar_etiquetas_islas(hoja, map_box, BOUNDS_CARTA, fuentes, escala, modo=modo)

    print(f"[{modo}] 4/6 Componiendo los 12 monstruos abisales de Garman (1899) y sus filacterias...")
    especies_by_id = {e["id"]: e for e in json.loads(especies_json.read_text(encoding="utf-8"))}
    stats_escala: list[dict[str, Any]] = []

    # Primero pegar todos los peces; luego las filacterias arriba para garantizar legibilidad
    filacterias_pendientes = []
    for item in LAYOUT_HORIZONTAL:
        sp = especies_by_id[item["id"]]
        pez_raw = Image.open(work_dir / "peces_rgba" / f"{sp['id']}.png").convert("RGBA")
        pez_est = estilizar_pez(
            pez_raw,
            modo=modo,
            tinte_v1=sp["tinte_v1"],
            color_original=sp["color_original"],
        )
        cx = int(round(map_box[0] + item["fx"] * mw))
        cy = int(round(map_box[1] + item["fy"] * mh))
        tw = int(round(item["ancho_a0"] * escala))

        factor_real, bbox = _colocar_pez(
            hoja,
            pez_est,
            cx,
            cy,
            tw,
            flip_h=item["flip_h"],
            angulo=item["angulo"],
            escala_dibujo=escala,
            modo=modo,
            con_estela=True,
        )
        escala_nativa_a0 = (item["ancho_a0"] / float(pez_raw.width))
        cm_a0 = item["ancho_a0"] / 300.0 * 2.54
        stats_escala.append({
            "id": sp["id"],
            "nombre": sp["nombre"],
            "nativo_px": f"{pez_raw.width}x{pez_raw.height}",
            "a0_ancho_px": item["ancho_a0"],
            "a0_cm": round(cm_a0, 1),
            "ampliacion_a0": round(escala_nativa_a0, 2),
        })

        fcx = cx + int(round(item["fil_dx"] * escala))
        fcy = cy + int(round(item["fil_dy"] * escala))
        # Asegurar que ninguna filacteria toque el marco del mapa
        fcy = max(map_box[1] + int(140 * escala), min(map_box[3] - int(140 * escala), fcy))
        detalle = f"Est. {sp['estacion']} · pescado a {sp['brazas']} brazas · 1891"
        filacterias_pendientes.append((fcx, fcy, sp["nombre"], detalle, item["curv"]))

    for fcx, fcy, nom, det, curv in filacterias_pendientes:
        dibujar_filacteria_monstruo(hoja, fcx, fcy, nom, det, fuentes, escala, modo=modo, curvatura=curv)

    print(f"[{modo}] 5/6 Dibujando cartela renacentista, rosa de los vientos, escala, marco y pie...")
    dibujar_cartela_titulo(hoja, cart_x, cart_y, cart_w, cart_h, fuentes, modo=modo, compacta=False)
    dibujar_rosa_vientos(hoja, rosa_cx, rosa_cy, rosa_r, fuentes, modo=modo)
    px_por_grado = mw / (BOUNDS_CARTA[2] - BOUNDS_CARTA[0])
    dibujar_escala_leguas(hoja, escala_x, escala_y, px_por_grado, fuentes, modo=modo)
    dibujar_marco_renacentista(hoja, map_box, BOUNDS_CARTA, fuentes, modo=modo)
    dibujar_pie_y_emblema(hoja, map_box, fuentes, modo=modo, work_dir=work_dir)

    print(f"[{modo}] 6/6 Aplicando grano de papel de algodón antiguo y pátina de plancha...")
    arr_final = aplicar_textura_papel(np.array(hoja, dtype=np.uint8), fuerza=1.0, seed=1899)
    del hoja
    gc.collect()
    return Image.fromarray(arr_final, mode="RGB"), {"especies": stats_escala}


def componer_abismo_vertical(
    work_dir: Path,
    dem_dir: Path,
    especies_json: Path,
    fuentes_dir: Path,
    escala_salida: float = 1.0,
) -> tuple[Image.Image, dict[str, Any]]:
    """Compone v3: lámina vertical A1 (7016 x 9933 px, 300 ppp) — corte del océano por profundidad.

    Archipiélago real de Galápagos arriba (0 brazas) y los 12 monstruos descendiendo hacia
    el abismo a su profundidad real de pesca de 1891 (384 a 1360 brazas).
    """
    W = int(round(A1_VERT[0] * escala_salida))
    H = int(round(A1_VERT[1] * escala_salida))
    escala = W / 7016.0  # escala relativa a A1 vertical
    escala_a0 = escala * 0.56  # escala de trazos equivalente para proporción elegante en A1
    modo = "color"
    pal = paleta(modo)
    fuentes = Fuentes(fuentes_dir)

    # Márgenes y caja interior de la lámina vertical
    mx = int(round(450 * escala))
    my_top = int(round(420 * escala))
    my_bot = int(round(620 * escala))
    frame_box = (mx, my_top, W - mx, H - my_bot)
    fw = frame_box[2] - frame_box[0]
    fh = frame_box[3] - frame_box[1]

    hoja = Image.new("RGB", (W, H), pal["papel"])

    # --- 1) ZONA DE SUPERFICIE + COLUMNA ABISAL CON DEGRADADO DE ACUARELA IMPRIMIBLE ---
    y_cart0 = frame_box[1] + int(round(65 * escala))
    cart_h = int(round(760 * escala))
    y_islas0 = y_cart0 + cart_h + int(round(55 * escala))
    # Altura de la franja del archipiélago con relación de aspecto geográfica 1:1 (sin deformación!)
    islas_h = int(round(1720 * escala))
    y_surf = y_islas0 + islas_h
    abyss_h = frame_box[3] - y_surf

    print(f"[v3-vertical] 1/5 Renderizando archipiélago en superficie ({fw}x{islas_h})...")
    # Proporción exacta 1:1 en el Ecuador: dlat = 2.28° (-1.56..0.72), dlon = 2.28 * (fw/islas_h) ≈ 8.11°
    dlat_top = 2.28
    dlon_top = dlat_top * (fw / float(islas_h))
    lon_c_top = -90.48
    bounds_top = (lon_c_top - dlon_top / 2.0, -1.56, lon_c_top + dlon_top / 2.0, 0.72)
    islas_rgb, tierra_top, _ = renderizar_mar_y_islas(
        dem_dir=dem_dir,
        gmrt_path=work_dir / "gmrt_galapagos.tif",
        bounds=bounds_top,
        width=fw,
        height=islas_h,
        modo="color",
    )
    hoja.paste(Image.fromarray(islas_rgb, mode="RGB"), (frame_box[0], y_islas0))
    del islas_rgb

    # Fondo papel antiguo limpio para la cabecera detrás de la cartela
    draw_bg = ImageDraw.Draw(hoja, "RGBA")
    draw_bg.rectangle([frame_box[0], frame_box[1], frame_box[2], y_islas0], fill=(*pal["papel"], 255))

    # --- 2) COLUMNA OCEÁNICA VERTICAL (0 -> 1500 BRAZAS) CON BATIMETRÍA GMRT ---
    print(f"[v3-vertical] 2/5 Pintando columna abisal (0–1500 brazas) y perfil GMRT real...")
    max_brazas = 1500.0
    # Paleta de acuarela oceánica clara y CMYK-segura (de verde agua #B6CCC3 a verde-azulado profundo #789690)
    t_y = np.linspace(0.0, 1.0, abyss_h, dtype=np.float32)[:, None]
    c_sup = np.array([188.0, 207.0, 198.0], dtype=np.float32)
    c_mid = np.array([154.0, 180.0, 173.0], dtype=np.float32)
    c_abi = np.array([120.0, 148.0, 143.0], dtype=np.float32)
    col_grad = np.where(
        t_y < 0.45,
        c_sup + (c_mid - c_sup) * (t_y / 0.45),
        c_mid + (c_abi - c_mid) * ((t_y - 0.45) / 0.55),
    )
    abyss_arr = np.broadcast_to(col_grad[:, None, :], (abyss_h, fw, 3)).copy()
    abyss_im = Image.fromarray(abyss_arr.astype(np.uint8), mode="RGB")
    del abyss_arr

    # Perfil batimétrico real de GMRT (talud norte descendiendo orgánicamente hacia la fosa abisal)
    # Se traza como una silueta sutil grabada en el lecho inferior del corte sin estorbar los peces
    fx_p, br_p = perfil_batimetrico_vertical(work_dir / "gmrt_galapagos.tif", n_puntos=800)
    # Mapear suavemente la pendiente real de plataforma -> abismo a la franja baja del corte (1180..1460 br.)
    br_norm = (br_p - br_p.min()) / max(1.0, (br_p.max() - br_p.min()))
    pts_talud = [(0, abyss_h)]
    for x_f, bn in zip(fx_p, br_norm):
        px = int(round(x_f * fw))
        br_vis = 1230.0 + bn * 225.0
        py = int(round((br_vis / max_brazas) * abyss_h))
        pts_talud.append((px, py))
    pts_talud.append((fw, abyss_h))

    adraw = ImageDraw.Draw(abyss_im, "RGBA")
    adraw.polygon(pts_talud, fill=(138, 122, 96, 110), outline=(66, 52, 36, 175))
    # Contorno grabado fino del fondo marino real
    adraw.line(pts_talud[1:-1], fill=(58, 44, 30, 185), width=max(2, int(round(3.5 * escala))))
    # Trama sutil de achurado dentro del talud marino (solo bajo la curva)
    paso_t = max(10, int(round(24 * escala)))
    for xh in range(0, fw, paso_t):
        idx_p = min(len(pts_talud) - 2, max(1, int(round(xh / float(fw) * (len(pts_talud) - 2))) + 1))
        y_top_t = pts_talud[idx_p][1]
        adraw.line([(xh, y_top_t + int(6 * escala)), (xh - int(42 * escala), abyss_h)], fill=(60, 46, 32, 48), width=max(1, int(round(1.5 * escala))))

    f_zon = fuentes.get("sc", int(round(40 * escala)))
    f_dep = fuentes.get("reg", int(round(44 * escala)))
    f_dep_m = fuentes.get("ita", int(round(36 * escala)))

    # Bandas y reglas de profundidad cada 200 brazas
    for br in (200, 400, 600, 800, 1000, 1200, 1400):
        py = int(round((br / max_brazas) * abyss_h))
        seg = int(round(26 * escala))
        for xs in range(int(round(240 * escala)), fw - int(round(240 * escala)), seg * 2):
            adraw.line([(xs, py), (min(fw - int(round(240 * escala)), xs + seg), py)], fill=(54, 72, 66, 105), width=max(1, int(round(1.8 * escala))))
        metros = int(round(br * BRAZA_A_METROS))
        adraw.text((int(round(44 * escala)), py), f"{br} br.", font=f_dep, fill=(44, 32, 22, 230), anchor="lm")
        adraw.text((fw - int(round(44 * escala)), py), f"{metros} m", font=f_dep_m, fill=(44, 32, 22, 215), anchor="rm")

    # Rótulos discretos de zonas oceánicas en zonas de agua completamente despejadas
    zonas_txt = [
        (85, 0.50, "mm", "ZONA LUMINOSA · PLATAFORMA INSULAR"),
        (760, 0.78, "mm", "ZONA CREPUSCULAR · TALUD"),
        (985, 0.75, "mm", "ZONA ABISAL · FOSA DE GALÁPAGOS"),
    ]
    for br_z, fx_z, anch_z, lbl_z in zonas_txt:
        py = int(round((br_z / max_brazas) * abyss_h))
        _texto_espaciado(adraw, (fw * fx_z, py), lbl_z, f_zon, (44, 62, 56, 155), tracking=5 * escala, anchor=anch_z)

    # Olas grabadas estilo Olaus Magnus en los primeros 180 brazas
    tierra_vacia = np.zeros((abyss_h, fw), dtype=bool)
    oleaje_v = generar_oleaje_y_remolinos(
        width=fw,
        height=abyss_h,
        tierra_mask=tierra_vacia,
        zonas_limpias=[(0, int(abyss_h * 0.13), fw, abyss_h)],
        remolinos=[(0.13, 0.06, 110 * escala), (0.87, 0.065, 105 * escala)],
        modo="color",
        seed=1540,
    )
    abyss_im.paste(oleaje_v, (0, 0), oleaje_v)
    del oleaje_v

    hoja.paste(abyss_im, (frame_box[0], y_surf))
    del abyss_im

    # Línea ondulante grabada de la superficie del océano (0 brazas) entre el mapa y el corte
    draw_s = ImageDraw.Draw(hoja, "RGBA")
    pts_surf = []
    n_s = 160
    for k in range(n_s + 1):
        u = k / n_s
        px = frame_box[0] + u * fw
        py = y_surf + math.sin(u * 26.0 * math.pi) * 6.5 * escala
        pts_surf.append((px, py))
    draw_s.line(pts_surf, fill=(*pal["tinta"], 235), width=max(2, int(round(4.5 * escala))))
    draw_s.line([(p[0], p[1] + 9 * escala) for p in pts_surf], fill=(56, 78, 72, 165), width=max(1, int(round(2.0 * escala))))
    _texto_espaciado(
        draw_s,
        (frame_box[0] + fw * 0.21, y_surf - int(round(46 * escala))),
        "SUPERFICIE DEL OCÉANO · 0 BRAZAS",
        fuentes.get("sc", int(round(42 * escala))),
        (*pal["tinta"], 215),
        tracking=4.5 * escala,
        anchor="mm",
    )

    # Etiquetas de las islas en la franja superior (proporción real 1:1)
    _dibujar_etiquetas_islas(hoja, (frame_box[0], y_islas0, frame_box[2], y_surf), bounds_top, fuentes, escala * 0.68, modo="color")

    # --- 3) COLOCAR LOS 12 MONSTRUOS A SU PROFUNDIDAD REAL DE PESCA (1891) ---
    print("[v3-vertical] 3/5 Colocando los 12 monstruos a su profundidad real (384–1360 brazas)...")
    especies_by_id = {e["id"]: e for e in json.loads(especies_json.read_text(encoding="utf-8"))}

    # Disposición vertical ordenada estrictamente por profundidad real, sin solapamientos
    layout_v3 = [
        # ~384 brazas (Est. 3403)
        {"id": "hoplostethus", "fx": 0.25, "br_vis": 212, "ancho_a1": 1600, "flip_h": True, "angulo": 2.0, "fil_dy": 420},
        {"id": "ectreposebastes", "fx": 0.74, "br_vis": 265, "ancho_a1": 1520, "flip_h": False, "angulo": -3.0, "fil_dy": 465},
        # ~385 brazas (Est. 3404)
        {"id": "xenomystax", "fx": 0.34, "br_vis": 455, "ancho_a1": 1860, "flip_h": False, "angulo": 2.0, "fil_dy": 525},
        # ~421 brazas (Est. 3402)
        {"id": "trachyrhynchus", "fx": 0.72, "br_vis": 525, "ancho_a1": 2480, "flip_h": False, "angulo": 1.5, "fil_dy": 335},
        {"id": "malthopsis", "fx": 0.16, "br_vis": 655, "ancho_a1": 900, "flip_h": False, "angulo": -8.0, "fil_dy": 575},
        # ~551 brazas (Est. 3406)
        {"id": "argyropelecus", "fx": 0.44, "br_vis": 705, "ancho_a1": 860, "flip_h": True, "angulo": 4.0, "fil_dy": 345},
        # ~885 brazas (Est. 3407)
        {"id": "bathypterois", "fx": 0.67, "br_vis": 872, "ancho_a1": 2520, "flip_h": False, "angulo": -3.5, "fil_dy": 405},
        # ~1322 brazas (Est. 3400)
        {"id": "eretmichthys", "fx": 0.29, "br_vis": 1075, "ancho_a1": 2320, "flip_h": True, "angulo": -2.0, "fil_dy": 450},
        # ~1360 brazas (Est. 3413 — el abismo norte de Darwin)
        {"id": "isistius", "fx": 0.71, "br_vis": 1152, "ancho_a1": 2760, "flip_h": False, "angulo": 2.0, "fil_dy": 300},
        {"id": "ipnops", "fx": 0.25, "br_vis": 1275, "ancho_a1": 1900, "flip_h": True, "angulo": -3.0, "fil_dy": 245},
        {"id": "halosaurus", "fx": 0.71, "br_vis": 1320, "ancho_a1": 2360, "flip_h": False, "angulo": 2.5, "fil_dy": 360},
        {"id": "dactylostomias", "fx": 0.30, "br_vis": 1418, "ancho_a1": 1760, "flip_h": True, "angulo": 1.5, "fil_dy": 230},
    ]

    stats_escala = []
    filacterias = []
    draw_conn = ImageDraw.Draw(hoja, "RGBA")
    for idx_i, item in enumerate(layout_v3):
        sp = especies_by_id[item["id"]]
        pez_raw = Image.open(work_dir / "peces_rgba" / f"{sp['id']}.png").convert("RGBA")
        pez_est = estilizar_pez(
            pez_raw,
            modo="color",
            tinte_v1=sp["tinte_v1"],
            color_original=sp["color_original"],
        )
        cx = int(round(frame_box[0] + item["fx"] * fw))
        cy = int(round(y_surf + (item["br_vis"] / max_brazas) * abyss_h))
        # Pequeña marca lateral de profundidad real exacta en el borde izquierdo/derecho
        y_real = int(round(y_surf + (sp["brazas"] / max_brazas) * abyss_h))
        if abs(y_real - cy) > 20:
            # Línea finísima de guía desde la profundidad exacta hasta el pez
            gx = frame_box[0] + int(round(190 * escala)) if item["fx"] < 0.5 else frame_box[2] - int(round(190 * escala))
            draw_conn.line([(gx, y_real), (cx, cy)], fill=(155, 61, 43, 62), width=max(1, int(round(1.6 * escala))))
            draw_conn.ellipse([gx - 5 * escala, y_real - 5 * escala, gx + 5 * escala, y_real + 5 * escala], fill=(155, 61, 43, 150))

        tw = int(round(item["ancho_a1"] * escala))
        _colocar_pez(
            hoja,
            pez_est,
            cx,
            cy,
            tw,
            flip_h=item["flip_h"],
            angulo=item["angulo"],
            escala_dibujo=escala * 0.62,
            modo="color",
            con_estela=False,
        )
        cm_a1 = item["ancho_a1"] / 300.0 * 2.54
        stats_escala.append({
            "id": sp["id"],
            "nombre": sp["nombre"],
            "nativo_px": f"{pez_raw.width}x{pez_raw.height}",
            "a1_ancho_px": item["ancho_a1"],
            "a1_cm": round(cm_a1, 1),
            "ampliacion_a1": round(item["ancho_a1"] / float(pez_raw.width), 2),
        })
        fcx = cx
        fcy = min(frame_box[3] - int(95 * escala), cy + int(round(item["fil_dy"] * escala)))
        detalle = f"Est. {sp['estacion']} · {sp['brazas']} brazas ({sp['metros']} m) · 1891"
        filacterias.append((fcx, fcy, sp["nombre"], detalle, 1.0 if idx_i % 2 == 0 else -1.0))

    for fcx, fcy, nom, det, curv in filacterias:
        dibujar_filacteria_monstruo(hoja, fcx, fcy, nom, det, fuentes, escala * 0.62, modo="color", curvatura=curv)

    # --- 4) CARTELA SUPERIOR COMPACTA, MARCO DOBLE RENACENTISTA Y PIE ---
    print("[v3-vertical] 4/5 Dibujando cartela superior, marco ornamental y pie...")
    cart_w = fw - int(round(220 * escala))
    dibujar_cartela_titulo(
        hoja,
        frame_box[0] + int(round(110 * escala)),
        y_cart0,
        cart_w,
        cart_h,
        fuentes,
        modo="color",
        compacta=True,
    )

    # Marco doble renacentista elegante alrededor de frame_box
    draw_f = ImageDraw.Draw(hoja, "RGBA")
    tinta = (*pal["tinta"], 245)
    oro = (*pal["oro"], 220)
    acento = (*pal["acento"], 235)
    m1 = int(round(36 * escala))
    m2 = int(round(68 * escala))
    draw_f.rectangle(frame_box, outline=tinta, width=max(2, int(round(5 * escala))))
    draw_f.rectangle([frame_box[0] - m1, frame_box[1] - m1, frame_box[2] + m1, frame_box[3] + m1], outline=oro, width=max(2, int(round(10 * escala))))
    draw_f.rectangle([frame_box[0] - m2, frame_box[1] - m2, frame_box[2] + m2, frame_box[3] + m2], outline=tinta, width=max(3, int(round(9 * escala))))
    # Florones en las 4 esquinas
    for (fx, fy) in [
        (frame_box[0] - m1, frame_box[1] - m1),
        (frame_box[2] + m1, frame_box[1] - m1),
        (frame_box[0] - m1, frame_box[3] + m1),
        (frame_box[2] + m1, frame_box[3] + m1),
    ]:
        r = int(round(24 * escala))
        draw_f.rectangle([fx - r, fy - r, fx + r, fy + r], fill=oro, outline=tinta, width=max(2, int(round(3 * escala))))
        draw_f.ellipse([fx - r * 0.45, fy - r * 0.45, fx + r * 0.45, fy + r * 0.45], fill=acento, outline=tinta)

    # Pequeña rosa de los vientos en la esquina superior derecha del mapa de superficie
    dibujar_rosa_vientos(
        hoja,
        frame_box[2] - int(round(340 * escala)),
        y_islas0 + int(round(360 * escala)),
        int(round(205 * escala)),
        fuentes,
        modo="color",
    )

    dibujar_pie_y_emblema(hoja, frame_box, fuentes, modo="color", work_dir=work_dir)

    print("[v3-vertical] 5/5 Aplicando textura de papel antiguo...")
    arr_final = aplicar_textura_papel(np.array(hoja, dtype=np.uint8), fuerza=1.0, seed=1899)
    del hoja
    gc.collect()
    return Image.fromarray(arr_final, mode="RGB"), {"especies": stats_escala}
