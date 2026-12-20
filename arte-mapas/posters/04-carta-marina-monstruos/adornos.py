# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia: Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).

"""Adornos renacentistas por código a 300 ppp: marco, rosa, escala, cartela, filacterias y pie.

Tipografías (SIL OFL 1.1):
- IM Fell DW Pica (Regular, Italic, Small Caps) para rótulos, cartela y versalitas.
- UnifrakturMaguntia exclusivamente para la letra capitular «C» del título.
"""

from __future__ import annotations
import os

import math
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont


EMBLEMA_SVG = Path(os.environ.get("ENTREGAS", "entregas") + "/carta-galapagos/emblema-art-galapagos.svg")


class Fuentes:
    """Cargador centralizado de tipografías SIL OFL en la carpeta fuentes/."""

    def __init__(self, fuentes_dir: Path) -> None:
        self.reg = str(fuentes_dir / "IMFellDWPica-Regular.ttf")
        self.ita = str(fuentes_dir / "IMFellDWPica-Italic.ttf")
        self.sc = str(fuentes_dir / "IMFellDWPicaSC-Regular.ttf")
        self.frak = str(fuentes_dir / "UnifrakturMaguntia-Regular.ttf")
        self._cache: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}

    def get(self, estilo: str, tam_px: int) -> ImageFont.FreeTypeFont:
        tam = max(8, int(round(tam_px)))
        key = (estilo, tam)
        if key not in self._cache:
            path = getattr(self, estilo)
            self._cache[key] = ImageFont.truetype(path, tam)
        return self._cache[key]


def paleta(modo: str) -> dict[str, tuple[int, int, int]]:
    """Devuelve la paleta armónica según la versión ('color' o 'sepia')."""
    if modo == "sepia":
        return {
            "papel": (237, 227, 204),         # #EDE3CC
            "papel_cartela": (242, 233, 212),
            "papel_sombra": (205, 190, 162),
            "tinta": (44, 30, 19),            # sepia profundo
            "tinta_suave": (88, 66, 46),
            "acento": (68, 42, 24),           # sepia cálido (sin rojo en monocroma)
            "oro": (162, 134, 92),
            "mar_borde": (212, 199, 173),
        }
    return {
        "papel": (237, 227, 204),             # #EDE3CC
        "papel_cartela": (244, 236, 216),
        "papel_sombra": (206, 191, 163),
        "tinta": (46, 33, 23),                # sepia oscuro
        "tinta_suave": (82, 62, 46),
        "acento": (155, 61, 43),              # #9B3D2B rojo óxido
        "oro": (200, 164, 106),               # #C8A46A ocre antiguo
        "mar_borde": (169, 194, 184),         # #A9C2B8
    }


def _texto_espaciado(
    draw: ImageDraw.ImageDraw,
    xy: tuple[float, float],
    texto: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, ...],
    tracking: float = 0.0,
    anchor: str = "la",
) -> None:
    """Dibuja texto con espaciado entre letras (tracking) para versalitas y títulos."""
    if tracking <= 0.1:
        draw.text(xy, texto, font=font, fill=fill, anchor=anchor)
        return
    anchos = [draw.textlength(ch, font=font) for ch in texto]
    total_w = sum(anchos) + tracking * max(0, len(texto) - 1)
    bbox = font.getbbox(texto)
    th = bbox[3] - bbox[1]
    x, y = xy
    if anchor.startswith("m"):
        x -= total_w / 2.0
    elif anchor.startswith("r"):
        x -= total_w
    if anchor.endswith("m"):
        y -= th / 2.0 + bbox[1]
    elif anchor.endswith("b") or anchor.endswith("d"):
        y -= bbox[3]
    else:
        y -= bbox[1]

    cur_x = x
    for ch, cw in zip(texto, anchos):
        draw.text((cur_x, y), ch, font=font, fill=fill)
        cur_x += cw + tracking


def dibujar_marco_renacentista(
    img: Image.Image,
    map_box: tuple[int, int, int, int],
    bounds: tuple[float, float, float, float],
    fuentes: Fuentes,
    modo: str = "color",
) -> None:
    """Dibuja el doble marco graduado de carta renacentista con divisiones de grado."""
    draw = ImageDraw.Draw(img, "RGBA")
    pal = paleta(modo)
    x0, y0, x1, y1 = map_box
    mw, mh = x1 - x0, y1 - y0
    escala = img.width / 14043.0
    b_gros = int(round(135.0 * escala))
    b_ext = int(round(36.0 * escala))

    # Rectángulos exterior e interior del marco graduado
    ox0, oy0, ox1, oy1 = x0 - b_gros, y0 - b_gros, x1 + b_gros, y1 + b_gros
    ex0, ey0, ex1, ey1 = ox0 - b_ext, oy0 - b_ext, ox1 + b_ext, oy1 + b_ext

    # Fondo papel limpio para la banda del marco (tapa cualquier resto)
    tinta = (*pal["tinta"], 245)
    tinta_m = (*pal["tinta"], 190)
    acento = (*pal["acento"], 230)
    oro = (*pal["oro"], 195)
    papel = (*pal["papel"], 255)

    # Banda graduada de 1° (alternando tinta sepia y papel claro, con sub-marcas de 30')
    west, south, east, north = bounds
    deg_step = 0.5  # bloques de 30 minutos de arco

    # Top y Bottom
    band_h = int(round(44.0 * escala))
    y_top0, y_top1 = y0 - band_h, y0
    y_bot0, y_bot1 = y1, y1 + band_h
    lon_start = math.floor(west / deg_step) * deg_step
    idx = 0
    lon = lon_start
    while lon < east + deg_step:
        a = max(west, lon)
        b = min(east, lon + deg_step)
        if b > a:
            px0 = int(round(x0 + (a - west) / (east - west) * mw))
            px1 = int(round(x0 + (b - west) / (east - west) * mw))
            lleno = (idx % 2 == 0)
            fill_b = tinta if lleno else papel
            draw.rectangle([px0, y_top0, px1, y_top1], fill=fill_b, outline=tinta, width=max(1, int(round(2.5 * escala))))
            draw.rectangle([px0, y_bot0, px1, y_bot1], fill=fill_b, outline=tinta, width=max(1, int(round(2.5 * escala))))
        idx += 1
        lon += deg_step

    # Left y Right
    x_lef0, x_lef1 = x0 - band_h, x0
    x_rig0, x_rig1 = x1, x1 + band_h
    lat_start = math.floor(south / deg_step) * deg_step
    idx = 0
    lat = lat_start
    while lat < north + deg_step:
        a = max(south, lat)
        b = min(north, lat + deg_step)
        if b > a:
            py1 = int(round(y0 + (north - a) / (north - south) * mh))
            py0 = int(round(y0 + (north - b) / (north - south) * mh))
            lleno = (idx % 2 == 0)
            fill_b = tinta if lleno else papel
            draw.rectangle([x_lef0, py0, x_lef1, py1], fill=fill_b, outline=tinta, width=max(1, int(round(2.5 * escala))))
            draw.rectangle([x_rig0, py0, x_rig1, py1], fill=fill_b, outline=tinta, width=max(1, int(round(2.5 * escala))))
        idx += 1
        lat += deg_step

    # Esquinas cuadradas con florón / cruz renacentista
    for (cx0, cy0, cx1, cy1) in [
        (x_lef0, y_top0, x0, y0),
        (x1, y_top0, x_rig1, y0),
        (x_lef0, y1, x0, y_bot1),
        (x1, y1, x_rig1, y_bot1),
    ]:
        draw.rectangle([cx0, cy0, cx1, cy1], fill=oro, outline=tinta, width=max(2, int(round(3.0 * escala))))
        mx, my = (cx0 + cx1) / 2.0, (cy0 + cy1) / 2.0
        r = (cx1 - cx0) * 0.28
        draw.polygon([(mx, my - r), (mx + r, my), (mx, my + r), (mx - r, my)], fill=acento, outline=tinta)

    # Doble filete exterior fino y grueso (estilo placa de cobre)
    draw.rectangle([ox0, oy0, ox1, oy1], outline=tinta, width=max(2, int(round(4.0 * escala))))
    draw.rectangle([ex0, ey0, ex1, ey1], outline=tinta, width=max(4, int(round(10.0 * escala))))
    pad_in = int(round(12.0 * escala))
    draw.rectangle([ex0 + pad_in, ey0 + pad_in, ex1 - pad_in, ey1 - pad_in], outline=tinta_m, width=max(1, int(round(2.5 * escala))))

    # Etiquetas de grados en la banda entre el ajedrezado y el filete exterior
    f_deg = fuentes.get("reg", int(round(52.0 * escala)))
    for lon_i in range(math.ceil(west), math.floor(east) + 1):
        px = int(round(x0 + (lon_i - west) / (east - west) * mw))
        lbl = f"{abs(lon_i)}° O"
        draw.text((px, (oy0 + y_top0) / 2.0), lbl, font=f_deg, fill=tinta, anchor="mm")
        draw.text((px, (oy1 + y_bot1) / 2.0), lbl, font=f_deg, fill=tinta, anchor="mm")

    for lat_i in range(math.ceil(south), math.floor(north) + 1):
        py = int(round(y0 + (north - lat_i) / (north - south) * mh))
        if lat_i == 0:
            lbl = "0°"
        elif lat_i > 0:
            lbl = f"{lat_i}° N"
        else:
            lbl = f"{abs(lat_i)}° S"
        draw.text(((ox0 + x_lef0) / 2.0, py), lbl, font=f_deg, fill=tinta, anchor="mm")
        draw.text(((ox1 + x_rig1) / 2.0, py), lbl, font=f_deg, fill=tinta, anchor="mm")


def dibujar_linea_ecuador(
    img: Image.Image,
    map_box: tuple[int, int, int, int],
    bounds: tuple[float, float, float, float],
    fuentes: Fuentes,
    modo: str = "color",
) -> None:
    """Dibuja la Línea Equinoccial (Ecuador 0°) cruzando la carta con rotulación antigua."""
    west, south, east, north = bounds
    if not (south < 0.0 < north):
        return
    draw = ImageDraw.Draw(img, "RGBA")
    pal = paleta(modo)
    x0, y0, x1, y1 = map_box
    escala = img.width / 14043.0
    py = int(round(y0 + (north - 0.0) / (north - south) * (y1 - y0)))
    col_eq = (*pal["acento"], 155) if modo == "color" else (*pal["tinta"], 150)

    # Doble línea fina clásica de línea equinoccial
    w_main = max(2, int(round(3.2 * escala)))
    w_sub = max(1, int(round(1.5 * escala)))
    sep = max(3, int(round(7.0 * escala)))
    draw.line([(x0, py), (x1, py)], fill=col_eq, width=w_main)
    draw.line([(x0, py - sep), (x1, py - sep)], fill=(*col_eq[:3], 85), width=w_sub)
    draw.line([(x0, py + sep), (x1, py + sep)], fill=(*col_eq[:3], 85), width=w_sub)

    f_eq = fuentes.get("ita", int(round(46.0 * escala)))
    _texto_espaciado(
        draw,
        (x0 + int(round(320 * escala)), py - int(round(32 * escala))),
        "LÍNEA EQUINOCCIAL · 0°",
        f_eq,
        (*pal["acento"], 215) if modo == "color" else (*pal["tinta"], 215),
        tracking=3.5 * escala,
        anchor="lm",
    )


def dibujar_rosa_vientos(
    img: Image.Image,
    cx: int,
    cy: int,
    radio: int,
    fuentes: Fuentes,
    modo: str = "color",
) -> None:
    """Dibuja una rosa de los vientos renacentista de 32 puntas con flor de lis al norte."""
    # Renderizar a 2x supermuestreo para bordes y puntas perfectamente nítidos
    s = 2
    size = int(radio * 2.75) * s
    rosa = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(rosa, "RGBA")
    pal = paleta(modo)
    tinta = (*pal["tinta"], 255)
    acento = (*pal["acento"], 255)
    oro = (*pal["oro"], 245)
    papel = (*pal["papel_cartela"], 248)
    sombra_mar = (*pal["mar_borde"], 120)

    rc = size / 2.0
    R = radio * s

    # Disco de papel suave detrás de la rosa para que destaque sobre el oleaje
    draw.ellipse([rc - R * 0.96, rc - R * 0.96, rc + R * 0.96, rc + R * 0.96], fill=(*pal["papel_cartela"], 165))

    # Anillos concéntricos exteriores con divisiones de 32 rumbos
    for rf, w in [(0.96, 4.5), (0.90, 2.2), (0.81, 3.0), (0.76, 1.8), (0.28, 2.5)]:
        rr = R * rf
        draw.ellipse([rc - rr, rc - rr, rc + rr, rc + rr], outline=tinta, width=max(2, int(round(w * R / 420.0))))

    # Marcas de los 32 rumbos entre r=0.81 y r=0.90
    for k in range(64):
        ang = k * (2.0 * math.pi / 64.0) - math.pi / 2.0
        r_in = R * (0.76 if k % 2 == 0 else 0.84)
        r_out = R * 0.90
        draw.line(
            [(rc + r_in * math.cos(ang), rc + r_in * math.sin(ang)),
             (rc + r_out * math.cos(ang), rc + r_out * math.sin(ang))],
            fill=tinta,
            width=max(1, int(round((2.6 if k % 4 == 0 else 1.5) * R / 420.0))),
        )

    def _punta(ang: float, r_tip: float, r_base: float, d_ang: float, col_izq: tuple, col_der: tuple) -> None:
        tip = (rc + r_tip * math.cos(ang), rc + r_tip * math.sin(ang))
        p_l = (rc + r_base * math.cos(ang - d_ang), rc + r_base * math.sin(ang - d_ang))
        p_r = (rc + r_base * math.cos(ang + d_ang), rc + r_base * math.sin(ang + d_ang))
        c0 = (rc, rc)
        draw.polygon([c0, tip, p_l], fill=col_izq, outline=tinta)
        draw.polygon([c0, tip, p_r], fill=col_der, outline=tinta)

    # 16 puntas terciarias (más finas)
    for k in range(16):
        ang = (k + 0.5) * (2.0 * math.pi / 16.0) - math.pi / 2.0
        _punta(ang, R * 0.68, R * 0.14, 0.14, sombra_mar, papel)

    # 8 puntas secundarias (intercardinales + medios)
    for k in range(8):
        ang = (k + 0.5) * (2.0 * math.pi / 8.0) - math.pi / 2.0
        _punta(ang, R * 0.80, R * 0.19, 0.22, oro, papel)

    # 4 puntas colaterales (NE, SE, SO, NO)
    for k in range(4):
        ang = (k + 0.5) * (2.0 * math.pi / 4.0) - math.pi / 2.0
        _punta(ang, R * 0.88, R * 0.21, 0.27, acento, papel)

    # 4 puntas cardinales principales (N, E, S, O)
    for k in range(4):
        ang = k * (2.0 * math.pi / 4.0) - math.pi / 2.0
        _punta(ang, R * 0.99, R * 0.23, 0.30, tinta, papel)

    # Rosetón central
    for rf, col in [(0.13, oro), (0.075, acento), (0.032, papel)]:
        rr = R * rf
        draw.ellipse([rc - rr, rc - rr, rc + rr, rc + rr], fill=col, outline=tinta, width=max(2, int(round(2.5 * R / 420.0))))

    # Flor de lis renacentista sobre la punta Norte
    fy = rc - R * 1.09
    fw = R * 0.15
    fh = R * 0.23
    # Pétalo central
    draw.polygon([
        (rc, fy - fh * 0.85),
        (rc + fw * 0.36, fy - fh * 0.18),
        (rc + fw * 0.18, fy + fh * 0.42),
        (rc - fw * 0.18, fy + fh * 0.42),
        (rc - fw * 0.36, fy - fh * 0.18),
    ], fill=acento, outline=tinta)
    # Pétalos laterales curvos
    for signo in (-1, 1):
        draw.polygon([
            (rc + signo * fw * 0.16, fy + fh * 0.28),
            (rc + signo * fw * 0.95, fy - fh * 0.12),
            (rc + signo * fw * 0.72, fy - fh * 0.36),
            (rc + signo * fw * 0.28, fy + fh * 0.05),
        ], fill=acento, outline=tinta)
    # Cintillo horizontal de la flor de lis
    draw.rectangle([rc - fw * 0.48, fy + fh * 0.18, rc + fw * 0.48, fy + fh * 0.32], fill=oro, outline=tinta)

    # Letras cardinales N / E / S / O (Norte en rojo óxido)
    f_card = fuentes.get("sc", int(round(R * 0.21)))
    etiquetas = [("S", math.pi / 2.0, tinta), ("E", 0.0, tinta), ("O", math.pi, tinta)]
    for txt, ang, col in etiquetas:
        tx = rc + R * 1.14 * math.cos(ang)
        ty = rc + R * 1.14 * math.sin(ang)
        draw.text((tx, ty), txt, font=f_card, fill=col, anchor="mm")
    draw.text((rc, rc - R * 1.32), "N", font=f_card, fill=acento, anchor="mm")

    # Reducir con antialiasing de máxima calidad y pegar
    rosa_final = rosa.resize((size // s, size // s), Image.Resampling.LANCZOS)
    img.paste(rosa_final, (cx - rosa_final.width // 2, cy - rosa_final.height // 2), rosa_final)


def dibujar_cartela_titulo(
    img: Image.Image,
    x: int,
    y: int,
    ancho: int,
    alto: int,
    fuentes: Fuentes,
    modo: str = "color",
    compacta: bool = False,
) -> None:
    """Dibuja la gran cartela renacentista con volutas y la inicial gótica UnifrakturMaguntia."""
    s = 2
    W, H = ancho * s, alto * s
    pad = int(60 * s * (ancho / 3400.0))
    canvas = Image.new("RGBA", (W + 2 * pad, H + 2 * pad), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas, "RGBA")
    pal = paleta(modo)

    tinta = (*pal["tinta"], 255)
    tinta_s = (*pal["tinta_suave"], 235)
    acento = (*pal["acento"], 255)
    oro = (*pal["oro"], 235)
    papel_c = (*pal["papel_cartela"], 248)
    sombra = (*pal["tinta"], 52)
    escala = W / 6800.0

    # Sombra suave proyectada sobre el mar
    sh_off = int(round(24 * escala))
    draw.rounded_rectangle(
        [pad + sh_off, pad + sh_off, pad + W + sh_off, pad + H + sh_off],
        radius=int(round(48 * escala)),
        fill=sombra,
    )

    # Pergamino principal con esquinas recortadas (escudo renacentista)
    ch = int(round(76 * escala))
    x0, y0, x1, y1 = pad, pad, pad + W, pad + H
    poly_ext = [
        (x0 + ch, y0), (x1 - ch, y0), (x1, y0 + ch), (x1, y1 - ch),
        (x1 - ch, y1), (x0 + ch, y1), (x0, y1 - ch), (x0, y0 + ch),
    ]
    draw.polygon(poly_ext, fill=papel_c, outline=tinta)
    # Contorno exterior grueso + banda decorativa ocre + contorno interior fino
    w_ext = max(3, int(round(10 * escala)))
    w_int = max(2, int(round(4 * escala)))
    for i in range(len(poly_ext)):
        draw.line([poly_ext[i], poly_ext[(i + 1) % len(poly_ext)]], fill=tinta, width=w_ext)

    m1 = int(round(28 * escala))
    m2 = int(round(52 * escala))
    for m, col_l, wl in [(m1, oro, max(2, int(round(12 * escala)))), (m2, tinta, w_int)]:
        ch_m = max(12, ch - int(m * 0.45))
        poly_i = [
            (x0 + m + ch_m, y0 + m), (x1 - m - ch_m, y0 + m),
            (x1 - m, y0 + m + ch_m), (x1 - m, y1 - m - ch_m),
            (x1 - m - ch_m, y1 - m), (x0 + m + ch_m, y1 - m),
            (x0 + m, y1 - m - ch_m), (x0 + m, y0 + m + ch_m),
        ]
        for i in range(len(poly_i)):
            draw.line([poly_i[i], poly_i[(i + 1) % len(poly_i)]], fill=col_l, width=wl)

    # Volutas ornamentales en las 4 esquinas y remates centrales (strapwork sencillo)
    mx = (x0 + x1) / 2.0
    for wy, dir_y in [(y0, -1), (y1, 1)]:
        # Remate diamante central en el borde superior e inferior
        rw, rh = 115 * escala, 34 * escala
        draw.polygon([
            (mx, wy + dir_y * rh),
            (mx + rw, wy),
            (mx, wy - dir_y * rh * 0.55),
            (mx - rw, wy),
        ], fill=oro, outline=tinta)
        draw.ellipse([mx - 14 * escala, wy - 14 * escala, mx + 14 * escala, wy + 14 * escala], fill=acento, outline=tinta)

    # Florones en los 4 chaflanes
    for (fx, fy) in [
        (x0 + ch * 0.5, y0 + ch * 0.5), (x1 - ch * 0.5, y0 + ch * 0.5),
        (x0 + ch * 0.5, y1 - ch * 0.5), (x1 - ch * 0.5, y1 - ch * 0.5),
    ]:
        r = 22 * escala
        draw.ellipse([fx - r, fy - r, fx + r, fy + r], fill=acento, outline=tinta, width=max(2, int(round(3 * escala))))

    # --- TIPOGRAFÍA DE LA CARTELA ---
    # Inicial gótica "C" en UnifrakturMaguntia + resto en IM Fell DW Pica
    if not compacta:
        # Escala local ligada directamente al tamaño del lienzo de la cartela (W x H)
        sc = W / 6800.0
        f_init = fuentes.get("frak", int(round(820 * sc)))
        f_t1 = fuentes.get("reg", int(round(405 * sc)))
        f_t2 = fuentes.get("reg", int(round(295 * sc)))
        f_t3 = fuentes.get("sc", int(round(225 * sc)))
        f_sub = fuentes.get("ita", int(round(178 * sc)))

        # Bloque superior: capitular gótica «C» + «ARTA MARINA / DE LAS ISLAS GALÁPAGOS»
        cap_x = x0 + int(round(260 * sc))
        cap_y = y0 + int(round(220 * sc))
        box_w, box_h = int(round(760 * sc)), int(round(810 * sc))
        draw.rectangle([cap_x, cap_y, cap_x + box_w, cap_y + box_h], fill=(*pal["oro"], 78), outline=tinta, width=max(2, int(round(5 * sc))))
        draw.rectangle([cap_x + int(20 * sc), cap_y + int(20 * sc), cap_x + box_w - int(20 * sc), cap_y + box_h - int(20 * sc)], outline=acento, width=max(1, int(round(3 * sc))))
        draw.text((cap_x + box_w * 0.50, cap_y + box_h * 0.49), "C", font=f_init, fill=acento, anchor="mm")

        tx_left = cap_x + box_w + int(round(95 * sc))
        _texto_espaciado(draw, (tx_left, cap_y + int(round(220 * sc))), "ARTA MARINA", f_t1, tinta, tracking=18 * sc, anchor="lm")
        _texto_espaciado(draw, (tx_left, cap_y + int(round(610 * sc))), "DE LAS ISLAS GALÁPAGOS", f_t2, tinta, tracking=11 * sc, anchor="lm")

        # Filete separador ornamental
        ly = cap_y + box_h + int(round(165 * sc))
        draw.line([(x0 + int(340 * sc), ly), (x1 - int(340 * sc), ly)], fill=acento, width=max(2, int(round(6 * sc))))
        draw.polygon([(mx, ly - 24 * sc), (mx + 34 * sc, ly), (mx, ly + 24 * sc), (mx - 34 * sc, ly)], fill=acento)

        # Segunda parte del título en dos líneas equilibradas y solemnes
        _texto_espaciado(
            draw,
            (mx, ly + int(round(235 * sc))),
            "Y DE LOS MONSTRUOS QUE HABITAN",
            f_t3,
            tinta,
            tracking=14 * sc,
            anchor="mm",
        )
        _texto_espaciado(
            draw,
            (mx, ly + int(round(510 * sc))),
            "SUS ABISMOS",
            f_t3,
            acento,
            tracking=24 * sc,
            anchor="mm",
        )

        # Pequeño florón náutico ornamental entre el título y el colofón
        fy_orn = ly + int(round(765 * sc))
        draw.line([(mx - int(520 * sc), fy_orn), (mx - int(90 * sc), fy_orn)], fill=(*pal["oro"], 220), width=max(2, int(round(4 * sc))))
        draw.line([(mx + int(90 * sc), fy_orn), (mx + int(520 * sc), fy_orn)], fill=(*pal["oro"], 220), width=max(2, int(round(4 * sc))))
        draw.polygon([(mx, fy_orn - 28 * sc), (mx + 42 * sc, fy_orn), (mx, fy_orn + 28 * sc), (mx - 42 * sc, fy_orn)], fill=oro, outline=tinta)
        draw.ellipse([mx - 12 * sc, fy_orn - 12 * sc, mx + 12 * sc, fy_orn + 12 * sc], fill=acento)

        # Subtítulo histórico en cursiva al pie de la cartela
        draw.text(
            (mx, y1 - int(round(420 * sc))),
            "Según las pescas abisales del vapor Albatross (1891)",
            font=f_sub,
            fill=tinta_s,
            anchor="mm",
        )
        draw.text(
            (mx, y1 - int(round(220 * sc))),
            "Litografías de Samuel Garman · Memoirs MCZ vol. XXIV (1899)",
            font=fuentes.get("ita", int(round(148 * sc))),
            fill=tinta_s,
            anchor="mm",
        )
    else:
        # Cartela ancha horizontal para el encabezado de la lámina vertical A1 (v3)
        sc = W / 11600.0
        f_init = fuentes.get("frak", int(round(660 * sc)))
        f_t1 = fuentes.get("reg", int(round(330 * sc)))
        f_t2 = fuentes.get("sc", int(round(215 * sc)))
        f_sub = fuentes.get("ita", int(round(170 * sc)))

        cap_x = x0 + int(round(340 * sc))
        cap_y = y0 + int(round(200 * sc))
        box_w, box_h = int(round(620 * sc)), int(round(650 * sc))
        draw.rectangle([cap_x, cap_y, cap_x + box_w, cap_y + box_h], fill=(*pal["oro"], 75), outline=tinta, width=max(2, int(round(4 * sc))))
        draw.rectangle([cap_x + int(18 * sc), cap_y + int(18 * sc), cap_x + box_w - int(18 * sc), cap_y + box_h - int(18 * sc)], outline=acento, width=max(1, int(round(2.5 * sc))))
        draw.text((cap_x + box_w * 0.50, cap_y + box_h * 0.49), "C", font=f_init, fill=acento, anchor="mm")

        tx_left = cap_x + box_w + int(round(105 * sc))
        _texto_espaciado(draw, (tx_left, cap_y + int(round(155 * sc))), "ARTA MARINA · EL ABISMO DE GALÁPAGOS", f_t1, tinta, tracking=14 * sc, anchor="lm")
        _texto_espaciado(draw, (tx_left, cap_y + int(round(415 * sc))), "LOS MONSTRUOS REALES SEGÚN SU PROFUNDIDAD DE PESCA", f_t2, acento, tracking=10 * sc, anchor="lm")
        draw.text(
            (tx_left, cap_y + int(round(615 * sc))),
            "Expedición del vapor Albatross (1891) · Litografías de Samuel Garman (1899)",
            font=f_sub,
            fill=tinta_s,
            anchor="lm",
        )

    cartela_final = canvas.resize((canvas.width // s, canvas.height // s), Image.Resampling.LANCZOS)
    img.paste(cartela_final, (x - pad // s, y - pad // s), cartela_final)


def dibujar_escala_leguas(
    img: Image.Image,
    x: int,
    y: int,
    px_por_grado: float,
    fuentes: Fuentes,
    modo: str = "color",
) -> None:
    """Dibuja una escala renacentista en leguas marinas y millas náuticas con compás de puntas."""
    # En el ecuador: 1° = 60 millas náuticas = 20 leguas marinas (1 legua = 3 mn = 5.556 km)
    px_por_legua = px_por_grado / 20.0
    n_leguas = 20  # barra de 20 leguas = 1° exacto (~111.1 km)
    barra_w = int(round(n_leguas * px_por_legua))
    escala = img.width / 14043.0

    s = 2
    W = int((barra_w + 560 * escala) * s)
    H = int(560 * escala * s)
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas, "RGBA")
    pal = paleta(modo)
    tinta = (*pal["tinta"], 255)
    acento = (*pal["acento"], 255)
    oro = (*pal["oro"], 240)
    papel_c = (*pal["papel_cartela"], 242)

    # Fondo suave de cartela baja
    m = int(round(28 * escala * s))
    draw.rounded_rectangle([m, int(115 * escala * s), W - m, H - m], radius=int(24 * escala * s), fill=papel_c, outline=tinta, width=max(2, int(round(4 * escala * s))))
    m2 = int(round(42 * escala * s))
    draw.rounded_rectangle([m2, int(129 * escala * s), W - m2, H - m2], radius=int(18 * escala * s), outline=oro, width=max(2, int(round(3 * escala * s))))

    # Compás de puntas (dividers) grabado coronando la escala
    cx = W / 2.0
    cy_top = int(round(26 * escala * s))
    p_h = int(round(170 * escala * s))
    p_w = int(round(110 * escala * s))
    # Cabeza del compás
    r_head = int(round(24 * escala * s))
    draw.ellipse([cx - r_head, cy_top, cx + r_head, cy_top + 2 * r_head], fill=oro, outline=tinta, width=max(2, int(round(3.5 * escala * s))))
    draw.ellipse([cx - r_head * 0.42, cy_top + r_head * 0.58, cx + r_head * 0.42, cy_top + r_head * 1.42], fill=acento, outline=tinta)
    # Dos piernas afiladas del compás
    for signo in (-1, 1):
        draw.polygon([
            (cx + signo * r_head * 0.45, cy_top + r_head * 1.6),
            (cx + signo * r_head * 0.95, cy_top + r_head * 1.5),
            (cx + signo * p_w, cy_top + p_h),
            (cx + signo * (p_w - 14 * escala * s), cy_top + p_h),
        ], fill=oro if signo == -1 else papel_c, outline=tinta)
    # Arco de compás
    draw.arc([cx - p_w * 0.65, cy_top + p_h * 0.32, cx + p_w * 0.65, cy_top + p_h * 0.88], start=25, end=155, fill=tinta, width=max(2, int(round(3 * escala * s))))

    # Título de la escala
    f_tit = fuentes.get("sc", int(round(56 * escala * s)))
    f_num = fuentes.get("reg", int(round(48 * escala * s)))
    f_sub = fuentes.get("ita", int(round(44 * escala * s)))
    _texto_espaciado(draw, (cx, int(236 * escala * s)), "ESCALA DE LEGUAS MARINAS", f_tit, tinta, tracking=5 * escala * s, anchor="mm")

    # Barra ajedrezada de 20 leguas (0, 5, 10, 15, 20; primer tramo subdividido en 5 de 1 legua)
    bx0 = int(round(cx - (barra_w * s) / 2.0))
    bx1 = bx0 + int(round(barra_w * s))
    by0 = int(round(305 * escala * s))
    by1 = int(round(345 * escala * s))
    bw_tot = bx1 - bx0

    # Primeros 5 tramos de 1 legua
    for i in range(5):
        sx0 = bx0 + int(round(i / 20.0 * bw_tot))
        sx1 = bx0 + int(round((i + 1) / 20.0 * bw_tot))
        col = tinta if (i % 2 == 0) else papel_c
        draw.rectangle([sx0, by0, sx1, by1], fill=col, outline=tinta, width=max(2, int(round(2.5 * escala * s))))
    # Tramos de 5 a 20 (cada 5 leguas)
    for idx_b, (a, b) in enumerate([(5, 10), (10, 15), (15, 20)]):
        sx0 = bx0 + int(round(a / 20.0 * bw_tot))
        sx1 = bx0 + int(round(b / 20.0 * bw_tot))
        col = acento if (idx_b % 2 == 0) else papel_c
        draw.rectangle([sx0, by0, sx1, by1], fill=col, outline=tinta, width=max(2, int(round(2.5 * escala * s))))

    for val in (0, 5, 10, 15, 20):
        px = bx0 + int(round(val / 20.0 * bw_tot))
        draw.text((px, by1 + int(36 * escala * s)), str(val), font=f_num, fill=tinta, anchor="mm")

    draw.text((cx, H - int(74 * escala * s)), "20 leguas al grado  ·  60 millas náuticas  ·  111 kilómetros", font=f_sub, fill=tinta, anchor="mm")

    escala_im = canvas.resize((W // s, H // s), Image.Resampling.LANCZOS)
    img.paste(escala_im, (x, y), escala_im)


def dibujar_filacteria_monstruo(
    img: Image.Image,
    cx: int,
    cy: int,
    nombre: str,
    detalle: str,
    fuentes: Fuentes,
    escala: float,
    modo: str = "color",
    curvatura: float = 1.0,
) -> None:
    """Dibuja una cartela ondulante (filacteria renacentista) con el nombre y profundidad del pez."""
    s = 2
    pal = paleta(modo)
    tinta = (*pal["tinta"], 255)
    tinta_s = (*pal["tinta_suave"], 240)
    acento = (*pal["acento"], 255)
    papel_c = (*pal["papel_cartela"], 244)
    papel_sh = (*pal["papel_sombra"], 235)
    sombra = (*pal["tinta"], 52)

    f_nom = fuentes.get("ita", int(round(78 * escala * s)))
    f_det = fuentes.get("reg", int(round(52 * escala * s)))

    # Medir textos para dimensionar la filacteria con aire generoso
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    w_nom = tmp.textlength(nombre, font=f_nom)
    w_det = tmp.textlength(detalle, font=f_det)
    body_w = int(round(max(w_nom, w_det) + 195 * escala * s))
    body_h = int(round(198 * escala * s))
    tail_w = int(round(105 * escala * s))
    amp = 18.0 * escala * s * curvatura

    W = body_w + 2 * tail_w + int(round(80 * escala * s))
    H = body_h + int(round(120 * escala * s))
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas, "RGBA")

    mid_x = W / 2.0
    mid_y = H / 2.0
    x_l = mid_x - body_w / 2.0
    x_r = mid_x + body_w / 2.0
    n_seg = 28

    def _y_wave(u: float) -> float:
        # Onda suave en arco/S (u en 0..1)
        return -amp * math.sin(math.pi * u) + 0.35 * amp * math.sin(2.0 * math.pi * u)

    # 1) Colas ahorquilladas plegadas detrás de los extremos
    for signo, xe in [(-1, x_l), (1, x_r)]:
        ye = mid_y + _y_wave(0.0 if signo == -1 else 1.0)
        dy_fold = 26 * escala * s
        # Triángulo de doblez en sombra
        fold_tri = [
            (xe, ye + body_h * 0.48),
            (xe - signo * 34 * escala * s, ye + body_h * 0.48 + dy_fold * 0.75),
            (xe + signo * 18 * escala * s, ye + body_h * 0.48 + dy_fold * 0.3),
        ]
        # Lengüeta ahorquillada
        tx_end = xe + signo * tail_w
        notch_x = xe + signo * (tail_w * 0.68)
        ty_c = ye + dy_fold
        tail_poly = [
            (xe - signo * 12 * escala * s, ty_c - body_h * 0.38),
            (tx_end, ty_c - body_h * 0.35),
            (notch_x, ty_c),
            (tx_end, ty_c + body_h * 0.38),
            (xe - signo * 12 * escala * s, ty_c + body_h * 0.40),
        ]
        # Sombra de cola
        sh_t = [(px + 8 * escala * s, py + 10 * escala * s) for px, py in tail_poly]
        draw.polygon(sh_t, fill=sombra)
        draw.polygon(tail_poly, fill=papel_sh, outline=tinta)
        draw.polygon(fold_tri, fill=(*pal["tinta_suave"], 180), outline=tinta)

    # 2) Cuerpo ondulante principal del pergamino
    top_pts = []
    bot_pts = []
    for k in range(n_seg + 1):
        u = k / n_seg
        px = x_l + u * body_w
        wy = _y_wave(u)
        top_pts.append((px, mid_y + wy - body_h / 2.0))
        bot_pts.append((px, mid_y + wy + body_h / 2.0))

    ribbon_poly = top_pts + list(reversed(bot_pts))
    sh_poly = [(px + 10 * escala * s, py + 12 * escala * s) for px, py in ribbon_poly]
    draw.polygon(sh_poly, fill=sombra)
    draw.polygon(ribbon_poly, fill=papel_c, outline=tinta)

    # Doble filete interior siguiendo exactamente la curva de la cinta
    ins = 12 * escala * s
    top_in = [(px, py + ins) for px, py in top_pts[1:-1]]
    bot_in = [(px, py - ins) for px, py in bot_pts[1:-1]]
    lw_ext = max(2, int(round(3.6 * escala * s)))
    lw_in = max(1, int(round(1.8 * escala * s)))
    draw.line(top_pts, fill=tinta, width=lw_ext)
    draw.line(bot_pts, fill=tinta, width=lw_ext)
    draw.line([top_pts[0], bot_pts[0]], fill=tinta, width=lw_ext)
    draw.line([top_pts[-1], bot_pts[-1]], fill=tinta, width=lw_ext)
    draw.line(top_in, fill=(*pal["tinta_suave"], 165), width=lw_in)
    draw.line(bot_in, fill=(*pal["tinta_suave"], 165), width=lw_in)

    # 3) Textos centrados siguiendo la elevación central de la onda
    y_cen = mid_y + _y_wave(0.5)
    draw.text((mid_x, y_cen - body_h * 0.16), nombre, font=f_nom, fill=acento, anchor="mm")
    draw.text((mid_x, y_cen + body_h * 0.22), detalle, font=f_det, fill=tinta, anchor="mm")

    final = canvas.resize((W // s, H // s), Image.Resampling.LANCZOS)
    img.paste(final, (cx - final.width // 2, cy - final.height // 2), final)


def dibujar_pie_y_emblema(
    img: Image.Image,
    map_box: tuple[int, int, int, int],
    fuentes: Fuentes,
    modo: str = "color",
    work_dir: Path | None = None,
) -> None:
    """Coloca en el margen inferior el emblema de Art Galápagos y las atribuciones legales."""
    draw = ImageDraw.Draw(img, "RGBA")
    pal = paleta(modo)
    escala = img.width / 14043.0
    x0, y0, x1, y1 = map_box
    tinta = (*pal["tinta"], 230)
    tinta_s = (*pal["tinta_suave"], 210)

    # Rasterizar emblema SVG de Art Galápagos a alta nitidez
    emb_tam = int(round(290 * escala))
    emb_png = (work_dir or Path("/tmp")) / f"emblema_{emb_tam}.png"
    if not emb_png.exists() and EMBLEMA_SVG.exists():
        subprocess.run(
            ["rsvg-convert", "-w", str(emb_tam), "-h", str(emb_tam), str(EMBLEMA_SVG), "-o", str(emb_png)],
            check=True,
        )

    y_pie_centro = int(round((y1 + int(175 * escala) + img.height) / 2.0))
    if emb_png.exists():
        emb = Image.open(emb_png).convert("RGBA")
        # Teñir el emblema exactamente con la tinta sepia de la lámina
        earr = np.array(emb, dtype=np.uint8)
        earr[..., 0] = pal["tinta"][0]
        earr[..., 1] = pal["tinta"][1]
        earr[..., 2] = pal["tinta"][2]
        earr[..., 3] = (earr[..., 3].astype(np.float32) * 0.88).astype(np.uint8)
        emb = Image.fromarray(earr, mode="RGBA")
        emb_x = x1 - emb.width + int(round(145 * escala))
        emb_y = min(img.height - emb.height - int(55 * escala), y_pie_centro - emb.height // 2)
        img.paste(emb, (emb_x, emb_y), emb)
        max_text_x = emb_x - int(round(80 * escala))
    else:
        max_text_x = x1

    # Atribuciones completas y legibles (> 7 pt a tamaño A0/A1)
    f_pie = fuentes.get("reg", int(round(44 * escala)))
    f_pie_it = fuentes.get("ita", int(round(44 * escala)))
    tx = x0 - int(round(140 * escala))

    linea1 = (
        "Monstruos abisales: litografías originales de S. Garman (1899), The Fishes, Memoirs MCZ vol. 24 "
        "(expedición del vapor Albatross, 1891), dominio público vía Biodiversity Heritage Library / Missouri Botanical Garden."
    )
    linea2 = (
        "Relieve: Copernicus DEM GLO-30 (© DLR e.V. 2010–2014 y © Airbus Defence and Space GmbH 2014–2018, UE/ESA) · "
        "Fondo marino: GMRT v4 (CC BY 4.0) · Costas y topónimos: © colaboradores de OpenStreetMap (ODbL) · "
        "Lámina artística, no apta para navegación."
    )
    # Si la lámina es vertical A1 (relación alto > ancho), partir en 3 líneas cortas
    if img.height > img.width:
        f_pie = fuentes.get("reg", int(round(60 * escala)))
        f_pie_it = fuentes.get("ita", int(round(60 * escala)))
        l1 = "Litografías: S. Garman (1899), The Fishes, Mem. MCZ vol. 24 (Albatross, 1891), dominio público (BHL / MBG)."
        l2 = "Relieve: Copernicus DEM GLO-30 (© DLR/Airbus, UE/ESA) · Batimetría: GMRT v4 (CC BY 4.0) · Costas: © OpenStreetMap (ODbL)."
        l3 = "Art Galápagos · SOS Galápagos · USFQ · Lámina artística para contemplar, no apta para navegación."
        draw.text((tx, y_pie_centro - int(74 * escala)), l1, font=f_pie, fill=tinta, anchor="lm")
        draw.text((tx, y_pie_centro), l2, font=f_pie, fill=tinta_s, anchor="lm")
        draw.text((tx, y_pie_centro + int(74 * escala)), l3, font=f_pie_it, fill=tinta_s, anchor="lm")
    else:
        draw.text((tx, y_pie_centro - int(42 * escala)), linea1, font=f_pie, fill=tinta, anchor="lm")
        draw.text((tx, y_pie_centro + int(32 * escala)), linea2, font=f_pie_it, fill=tinta_s, anchor="lm")
