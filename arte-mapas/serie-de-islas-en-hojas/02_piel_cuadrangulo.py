# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Paso 2: construir la piel cartográfica híbrida (carta histórica 1953 + datos abiertos).

Combina:
  - Papel de archivo y subcapa marina grabada de Admiralty Chart No. 1375 (1953,
    dominio público), alineada sobre WGS 84 y sin umbral duro.
  - Lavado suave en verdes y ocres al estilo de los cuadrángulos del USGS (Scott Reinhard),
    combinando cobertura OpenStreetMap (ODbL) con un modelo de humedad orográfica sobre
    Copernicus DEM GLO-30.
  - Curvas de nivel (25 m y 100 m), línea de costa, vías, poblados, retícula, marco
    graduado al minuto, cabecera de cuadrángulo, mapa índice del archipiélago, barras
    de escala, emblema de Art Galápagos y atribución legal a resolución nativa.

Salida:
  render/<isla>_piel_<alto>.png   piel completa de la hoja (o recorte si --recorte)
  render/<isla>_tinta_<alto>.png  máscara suave de tinta oscura (protege textos y curvas)
  render/<isla>_layout_<alto>.json geometría exacta del marco interior en píxeles

Uso:
  nice -n 10 python -I 02_piel_cuadrangulo.py --isla santa_cruz --alto 2000
"""
import argparse
import io
import json
import math
import os
import subprocess
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage as ndi
from skimage import measure

Image.MAX_IMAGE_PIXELS = None

BASE = Path(__file__).resolve().parent
DEM_DIR = BASE / "datos" / "dem"
HIST_DIR = BASE / "datos" / "fuentes_historicas"
OSM_PATH = BASE / "datos" / "osm" / "galapagos_4islas.json"
FONT_DIR = BASE / "datos" / "fuentes"
RENDER_DIR = BASE / "render"
ENTREGAS_DIR = Path(os.environ.get("ENTREGAS", "entregas"))
EMBLEMA_SVG = Path(os.environ.get("EMBLEMA_SVG", str(ENTREGAS_DIR / "carta-galapagos" / "emblema-art-galapagos.svg")))


def merc(lat):
    return np.degrees(np.log(np.tan(np.pi / 4.0 + np.radians(lat) / 2.0)))


def inv_merc(y):
    return np.degrees(2.0 * np.arctan(np.exp(np.radians(y))) - np.pi / 2.0)


def fmt_coord(val, pos_hem, neg_hem):
    hem = pos_hem if val >= 0 else neg_hem
    av = abs(val)
    d = int(math.floor(av + 1e-7))
    m = int(round((av - d) * 60.0))
    if m == 60:
        d += 1
        m = 0
    return f"{d}°{m:02d}′{hem}"


def cargar_fuente(nombre, tam):
    p = FONT_DIR / nombre
    if p.exists():
        return ImageFont.truetype(str(p), max(6, int(round(tam))))
    return ImageFont.load_default(size=max(6, int(round(tam))))


def teselar_papel(w, h, tono_objetivo=(243, 238, 226), fuerza_grano=0.85, sintetico=False):
    """Genera papel de archivo continuo (muestra de 1953 o grano procedural de algodón para Serie C)."""
    if sintetico:
        # Grano procedural suave de papel de algodón (sin depender de escaneo)
        rng = np.random.default_rng(1953)
        tw, th = 512, 512
        g_fino = rng.standard_normal((th, tw)).astype(np.float32) * 2.2
        g_medio = ndi.gaussian_filter(rng.standard_normal((th, tw)).astype(np.float32), sigma=3.0) * 5.0
        g_fibra = ndi.gaussian_filter(rng.standard_normal((th, tw)).astype(np.float32), sigma=(0.8, 4.5)) * 2.4
        grano_1c = np.clip((g_fino + g_medio + g_fibra) * fuerza_grano, -7.0, 7.0)
        grano = np.stack([grano_1c, grano_1c * 0.98, grano_1c * 0.92], axis=-1)
        # Hacer tesela simétrica sin costuras
        top = np.concatenate([grano, grano[:, ::-1]], axis=1)
        tile_g = np.concatenate([top, top[::-1, :]], axis=0)
    else:
        p_path = HIST_DIR / "papel_1953_tile.png"
        tile = np.asarray(Image.open(p_path).convert("RGB"), np.float32)
        media = tile.mean(axis=(0, 1), keepdims=True, dtype=np.float64).astype(np.float32)
        tile_g = (tile - media) * fuerza_grano
    th, tw = tile_g.shape[:2]
    ny = int(math.ceil(h / th))
    nx = int(math.ceil(w / tw))
    tiled = np.tile(tile_g, (ny, nx, 1))[:h, :w]
    base = np.array(tono_objetivo, np.float32)[None, None, :]
    return np.clip((base + tiled) / 255.0, 0.0, 1.0)


def rasterizar_poligonos_osm(osm, lon0, lon1, y0, y1, w, h, filtro_fn):
    """Rasteriza polígonos OSM (wood/scrub/farmland/water/urban) en una máscara booleana."""
    nodes = {e["id"]: e for e in osm["elements"] if e["type"] == "node"}
    mask_img = Image.new("L", (w, h), 0)
    draw = ImageDraw.Draw(mask_img)
    dlon = lon1 - lon0
    dy = y1 - y0
    for e in osm["elements"]:
        if e["type"] != "way":
            continue
        tags = e.get("tags", {})
        if not filtro_fn(tags):
            continue
        nids = e.get("nodes", [])
        if len(nids) < 3 or nids[0] != nids[-1]:
            continue
        pts = []
        dentro = False
        for nid in nids:
            nd = nodes.get(nid)
            if not nd:
                continue
            x = (nd["lon"] - lon0) / dlon * w
            y = (y1 - float(merc(nd["lat"]))) / dy * h
            pts.append((x, y))
            if -50 <= x <= w + 50 and -50 <= y <= h + 50:
                dentro = True
        if dentro and len(pts) >= 3:
            draw.polygon(pts, fill=255)
    return np.asarray(mask_img, np.float32) / 255.0


def extraer_lineas_osm(osm, lon0, lon1, y0, y1, w, h):
    """Devuelve listas de polilíneas (en píxeles del mapa) por categoría de vía y pistas."""
    nodes = {e["id"]: e for e in osm["elements"] if e["type"] == "node"}
    dlon = lon1 - lon0
    dy = y1 - y0
    vias = {"principal": [], "secundaria": [], "sendero": [], "pista": []}
    for e in osm["elements"]:
        if e["type"] != "way":
            continue
        tags = e.get("tags", {})
        hw = tags.get("highway", "")
        aw = tags.get("aeroway", "")
        if hw in ("primary", "secondary"):
            cat = "principal"
        elif hw in ("tertiary", "unclassified", "residential"):
            cat = "secundaria"
        elif hw == "track":
            cat = "sendero"
        elif aw == "runway":
            cat = "pista"
        else:
            continue
        pts = []
        dentro = False
        for nid in e.get("nodes", []):
            nd = nodes.get(nid)
            if not nd:
                continue
            x = (nd["lon"] - lon0) / dlon * w
            y = (y1 - float(merc(nd["lat"]))) / dy * h
            pts.append((x, y))
            if -20 <= x <= w + 20 and -20 <= y <= h + 20:
                dentro = True
        if dentro and len(pts) >= 2:
            vias[cat].append(np.array(pts, np.float32))
    return vias


def dibujar_vectores_mapa(z_map, tierra, vias, cfg_isla, lon0, lon1, y0, y1, w, h, escala_px):
    """Dibuja curvas de nivel, línea de costa, vías y retícula con antialiasing limpio vía matplotlib Agg."""
    dpi = 200.0
    fig = plt.figure(figsize=(w / dpi, h / dpi), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w)
    ax.set_ylim(h, 0)
    ax.axis("off")
    fig.patch.set_alpha(0.0)
    ax.patch.set_alpha(0.0)

    # Factor de trazo proporcional al tamaño de imagen (1.0 a 2000 px de alto)
    s = escala_px

    # 1. Retícula geográfica fina cada graticula_min minutos
    paso = cfg_isla["graticula_min"] / 60.0
    lat0, lat1 = float(inv_merc(y0)), float(inv_merc(y1))
    dlon, dy = lon1 - lon0, y1 - y0
    lon_start = math.ceil(lon0 / paso) * paso
    lon_val = lon_start
    while lon_val < lon1 - 1e-6:
        px = (lon_val - lon0) / dlon * w
        ax.plot([px, px], [0, h], color=(0.30, 0.36, 0.37, 0.34), lw=0.42 * s, zorder=1)
        lon_val += paso
    lat_start = math.ceil(lat0 / paso) * paso
    lat_val = lat_start
    while lat_val < lat1 - 1e-6:
        py = (y1 - float(merc(lat_val))) / dy * h
        ax.plot([0, w], [py, py], color=(0.30, 0.36, 0.37, 0.34), lw=0.42 * s, zorder=1)
        lat_val += paso

    # 2. Curvas de nivel sobre DEM suavizado (suavizado ligero para quitar ruido de copas)
    # Remuestrear DEM a ~1200 px de ancho para contornos suaves y rápidos
    zh, zw = z_map.shape
    z_sm = ndi.gaussian_filter(z_map, sigma=max(1.5, zw / 750.0))
    z_max = float(z_sm.max())
    step_min = cfg_isla["curva_menor"]
    step_maj = cfg_isla["curva_maestra"]

    segs_min, segs_maj = [], []
    sx_c = w / float(zw - 1)
    sy_c = h / float(zh - 1)
    niveles = np.arange(step_min, z_max, step_min)
    for niv in niveles:
        conts = measure.find_contours(z_sm, float(niv))
        es_maestra = (int(round(niv)) % step_maj == 0)
        destino = segs_maj if es_maestra else segs_min
        for c in conts:
            if len(c) < 6:
                continue
            # c tiene (row, col) -> (x, y)
            xy = np.column_stack([c[:, 1] * sx_c, c[:, 0] * sy_c])
            destino.append(xy)

    if segs_min:
        lc_min = LineCollection(segs_min, colors=[(0.52, 0.39, 0.27, 0.44)], linewidths=0.38 * s, zorder=3)
        ax.add_collection(lc_min)
    if segs_maj:
        lc_maj = LineCollection(segs_maj, colors=[(0.36, 0.25, 0.16, 0.72)], linewidths=0.72 * s, zorder=4)
        ax.add_collection(lc_maj)

    # 3. Línea de costa grabada (sobre máscara de tierra suavizada sutilmente)
    tierra_sm = ndi.gaussian_filter(tierra.astype(np.float32), sigma=max(0.8, zw / 1600.0))
    costas = measure.find_contours(tierra_sm, 0.48)
    segs_costa = [np.column_stack([c[:, 1] * sx_c, c[:, 0] * sy_c]) for c in costas if len(c) >= 4]
    if segs_costa:
        lc_c = LineCollection(segs_costa, colors=[(0.19, 0.16, 0.13, 0.90)], linewidths=0.88 * s, zorder=5)
        ax.add_collection(lc_c)

    # 4. Vías y pistas de OpenStreetMap
    if vias["sendero"]:
        ax.add_collection(LineCollection(
            vias["sendero"], colors=[(0.38, 0.30, 0.23, 0.48)],
            linewidths=0.45 * s, linestyles=(0, (3, 2.2)), zorder=6
        ))
    if vias["secundaria"]:
        ax.add_collection(LineCollection(
            vias["secundaria"], colors=[(0.36, 0.28, 0.22, 0.62)],
            linewidths=0.55 * s, zorder=7
        ))
    if vias["principal"]:
        ax.add_collection(LineCollection(
            vias["principal"], colors=[(0.42, 0.22, 0.15, 0.88)],
            linewidths=1.35 * s, capstyle="round", joinstyle="round", zorder=8
        ))
        ax.add_collection(LineCollection(
            vias["principal"], colors=[(0.94, 0.90, 0.80, 0.85)],
            linewidths=0.52 * s, capstyle="round", joinstyle="round", zorder=9
        ))
    if vias["pista"]:
        ax.add_collection(LineCollection(
            vias["pista"], colors=[(0.26, 0.23, 0.20, 0.85)],
            linewidths=1.6 * s, capstyle="butt", zorder=10
        ))

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, transparent=True)
    plt.close(fig)
    buf.seek(0)
    return Image.open(buf).convert("RGBA")


def texto_con_halo(draw, xy, texto, font, fill, halo, radio=1, anchor="mm"):
    x, y = xy
    if radio > 0:
        for dx in range(-radio, radio + 1):
            for dy in range(-radio, radio + 1):
                if dx == 0 and dy == 0:
                    continue
                if dx * dx + dy * dy <= radio * radio + 1:
                    draw.text((x + dx, y + dy), texto, font=font, fill=halo, anchor=anchor)
    draw.text((x, y), texto, font=font, fill=fill, anchor=anchor)


def texto_espaciado(draw, xy, texto, font, fill, tracking=0, anchor="mm"):
    """Dibuja texto con espaciado (tracking) elegante entre letras."""
    if tracking <= 0:
        draw.text(xy, texto, font=font, fill=fill, anchor=anchor)
        return
    chars = list(texto)
    widths = [draw.textlength(c, font=font) for c in chars]
    total_w = sum(widths) + tracking * max(0, len(chars) - 1)
    x, y = xy
    if anchor[0] == "m":
        cx = x - total_w / 2.0
    elif anchor[0] == "r":
        cx = x - total_w
    else:
        cx = x
    v_anchor = anchor[1] if len(anchor) > 1 else "m"
    for c, cw in zip(chars, widths):
        draw.text((cx, y), c, font=font, fill=fill, anchor="l" + v_anchor)
        cx += cw + tracking


def dibujar_etiquetas_mapa(img_rgba, cfg_isla, lon0, lon1, y0, y1, w, h, escala_px):
    """Dibuja toponimia curada (picos, poblados, bahías, cabos, islotes, canales) sobre el mapa."""
    capa = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(capa)
    s = escala_px
    dlon, dy = lon1 - lon0, y1 - y0

    f_pico = cargar_fuente("OldStandard-Bold.ttf", 14.5 * s)
    f_ele = cargar_fuente("OldStandard-Italic.ttf", 12.0 * s)
    f_ciudad = cargar_fuente("OldStandard-Bold.ttf", 14.5 * s)
    f_pueblo = cargar_fuente("OldStandard-Regular.ttf", 13.0 * s)
    f_isla_m = cargar_fuente("OldStandard-Italic.ttf", 12.8 * s)
    f_agua = cargar_fuente("Cormorant-Italic-600.ttf", 15.0 * s)
    f_cabo = cargar_fuente("OldStandard-Regular.ttf", 11.8 * s)
    f_lugar = cargar_fuente("OldStandard-Italic.ttf", 12.2 * s)
    f_mar = cargar_fuente("Cormorant-Italic-600.ttf", 18.5 * s)

    tinta_tierra = (44, 36, 28, 238)
    tinta_agua = (42, 70, 82, 228)
    tinta_mar = (52, 82, 95, 190)
    halo_tierra = (232, 227, 208, 175)
    halo_agua = (216, 229, 228, 185)
    r_halo = max(1, int(round(1.4 * s)))

    for et in cfg_isla["etiquetas"]:
        px = (et["lon"] - lon0) / dlon * w
        py = (y1 - float(merc(et["lat"]))) / dy * h
        ox = et.get("dx", 0) * s
        oy = et.get("dy", 0) * s
        tipo = et["tipo"]
        tx, ty = px + ox, py + oy

        if tipo == "pico":
            # Triángulo topográfico grabado
            r = 3.6 * s
            tri = [(px, py - r), (px - r * 0.9, py + r * 0.7), (px + r * 0.9, py + r * 0.7)]
            d.polygon(tri, fill=(44, 36, 28, 240))
            texto_con_halo(d, (tx, ty), et["texto"], f_pico, tinta_tierra, halo_tierra, r_halo, "mm")
            if et.get("ele"):
                texto_con_halo(d, (tx, ty + 13.5 * s), et["ele"], f_ele, (66, 52, 38, 230), halo_tierra, r_halo, "mm")
        elif tipo == "ciudad":
            r1, r2 = 3.8 * s, 1.8 * s
            d.ellipse([px - r1, py - r1, px + r1, py + r1], outline=(44, 36, 28, 245), fill=(242, 236, 220, 230), width=max(1, int(round(1.1 * s))))
            d.ellipse([px - r2, py - r2, px + r2, py + r2], fill=(44, 36, 28, 245))
            texto_con_halo(d, (tx, ty), et["texto"], f_ciudad, tinta_tierra, halo_tierra, r_halo, "mm")
        elif tipo == "pueblo":
            r1 = 2.5 * s
            d.ellipse([px - r1, py - r1, px + r1, py + r1], fill=(56, 45, 34, 230))
            texto_con_halo(d, (tx, ty), et["texto"], f_pueblo, tinta_tierra, halo_tierra, r_halo, "mm")
        elif tipo == "isla_menor":
            texto_con_halo(d, (tx, ty), et["texto"], f_isla_m, tinta_tierra, halo_agua, r_halo, "mm")
        elif tipo == "agua":
            texto_con_halo(d, (tx, ty), et["texto"], f_agua, tinta_agua, halo_agua, r_halo, "mm")
        elif tipo == "cabo":
            texto_con_halo(d, (tx, ty), et["texto"], f_cabo, (58, 48, 38, 220), halo_agua, r_halo, "mm")
        elif tipo == "lugar":
            texto_con_halo(d, (tx, ty), et["texto"], f_lugar, (62, 50, 38, 225), halo_tierra, r_halo, "mm")
        elif tipo == "mar":
            texto_espaciado(d, (tx, ty), et["texto"], f_mar, tinta_mar, tracking=3.5 * s, anchor="mm")

    return Image.alpha_composite(img_rgba, capa), capa


def rasterizar_emblema(tam_px, tinta=(44, 38, 32)):
    """Rasteriza emblema-art-galapagos.svg a tamaño exacto y lo tiñe en tinta sepia de archivo."""
    png_bytes = subprocess.check_output(
        ["rsvg-convert", "-w", str(tam_px), "-h", str(tam_px), str(EMBLEMA_SVG)]
    )
    im = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
    arr = np.asarray(im, np.uint8).copy()
    arr[..., 0] = tinta[0]
    arr[..., 1] = tinta[1]
    arr[..., 2] = tinta[2]
    return Image.fromarray(arr, "RGBA")


def dibujar_collar_y_marco(hoja, cfg, cfg_isla, meta, x0, y0, mw, mh, s, modo_c=False):
    """Dibuja marco graduado al minuto, coordenadas, cabecera de cuadrángulo y pie completo."""
    H, W = hoja.size[1], hoja.size[0]
    d = ImageDraw.Draw(hoja, "RGBA")
    tinta = (42, 36, 30, 255)
    tinta_suave = (78, 70, 60, 240)
    tinta_regla = (60, 52, 44, 235)
    papel_claro = (244, 239, 228, 255)

    # 1. Marco graduado clásico (doble línea + barra alterna por minuto de arco)
    lon0, lon1 = meta["lon_min"], meta["lon_max"]
    lat0, lat1 = meta["lat_min"], meta["lat_max"]
    my0, my1 = meta["y_min"], meta["y_max"]
    dlon, dy = lon1 - lon0, my1 - my0

    bw = max(4, int(round(5.5 * s)))   # grosor de la banda graduada
    lw_out = max(2, int(round(1.8 * s)))
    lw_in = max(1, int(round(1.0 * s)))

    # Relleno crema de la banda del marco
    d.rectangle([x0 - bw, y0 - bw, x0 + mw + bw, y0], fill=papel_claro)
    d.rectangle([x0 - bw, y0 + mh, x0 + mw + bw, y0 + mh + bw], fill=papel_claro)
    d.rectangle([x0 - bw, y0, x0, y0 + mh], fill=papel_claro)
    d.rectangle([x0 + mw, y0, x0 + mw + bw, y0 + mh], fill=papel_claro)

    # Bloques alternos de 1 minuto de longitud (arriba y abajo)
    paso_m = 1.0 / 60.0
    m0 = int(math.floor(lon0 / paso_m))
    m1 = int(math.ceil(lon1 / paso_m))
    for k in range(m0, m1):
        a = max(lon0, k * paso_m)
        b = min(lon1, (k + 1) * paso_m)
        if b <= a:
            continue
        xa = x0 + (a - lon0) / dlon * mw
        xb = x0 + (b - lon0) / dlon * mw
        if k % 2 == 0:
            d.rectangle([xa, y0 - bw, xb, y0], fill=tinta_regla)
            d.rectangle([xa, y0 + mh, xb, y0 + mh + bw], fill=tinta_regla)

    # Bloques alternos de 1 minuto de latitud (izquierda y derecha)
    n0 = int(math.floor(lat0 / paso_m))
    n1 = int(math.ceil(lat1 / paso_m))
    for k in range(n0, n1):
        a = max(lat0, k * paso_m)
        b = min(lat1, (k + 1) * paso_m)
        if b <= a:
            continue
        ya = y0 + (my1 - float(merc(b))) / dy * mh
        yb = y0 + (my1 - float(merc(a))) / dy * mh
        if k % 2 == 0:
            d.rectangle([x0 - bw, ya, x0, yb], fill=tinta_regla)
            d.rectangle([x0 + mw, ya, x0 + mw + bw, yb], fill=tinta_regla)

    # Cuadros de esquina y líneas del marco interior y exterior
    for cx0, cy0 in [(x0 - bw, y0 - bw), (x0 + mw, y0 - bw), (x0 - bw, y0 + mh), (x0 + mw, y0 + mh)]:
        d.rectangle([cx0, cy0, cx0 + bw, cy0 + bw], fill=tinta_regla)
    d.rectangle([x0, y0, x0 + mw, y0 + mh], outline=tinta, width=lw_in)
    d.rectangle([x0 - bw, y0 - bw, x0 + mw + bw, y0 + mh + bw], outline=tinta, width=lw_out)
    # Filete exterior fino adicional (detalle clásico de lámina cartográfica)
    gap = max(2, int(round(3.0 * s)))
    d.rectangle([x0 - bw - gap, y0 - bw - gap, x0 + mw + bw + gap, y0 + mh + bw + gap], outline=tinta_suave, width=max(1, int(round(0.75 * s))))

    # 2. Etiquetas de coordenadas cada graticula_min minutos en los cuatro bordes
    f_coord = cargar_fuente("OldStandard-Regular.ttf", 11.5 * s)
    paso_g = cfg_isla["graticula_min"] / 60.0
    pad_c = bw + gap + int(round(9.5 * s))

    lon_v = math.ceil(lon0 / paso_g) * paso_g
    while lon_v < lon1 - 1e-6:
        px = x0 + (lon_v - lon0) / dlon * mw
        lbl = fmt_coord(lon_v, "E", "W")
        d.text((px, y0 - pad_c), lbl, font=f_coord, fill=tinta_suave, anchor="mb")
        d.text((px, y0 + mh + pad_c), lbl, font=f_coord, fill=tinta_suave, anchor="mt")
        lon_v += paso_g

    lat_v = math.ceil(lat0 / paso_g) * paso_g
    while lat_v < lat1 - 1e-6:
        py = y0 + (my1 - float(merc(lat_v))) / dy * mh
        lbl = fmt_coord(lat_v, "N", "S")
        # Rotar verticalmente o colocar limpio al margen
        d.text((x0 - pad_c + 2 * s, py), lbl, font=f_coord, fill=tinta_suave, anchor="rm")
        d.text((x0 + mw + pad_c - 2 * s, py), lbl, font=f_coord, fill=tinta_suave, anchor="lm")
        lat_v += paso_g

    # 3. Cabecera superior estilo cuadrángulo USGS (3 columnas equilibradas)
    f_sup_k = cargar_fuente("Jost-500-Medium.ttf", 10.5 * s)
    f_sup_s = cargar_fuente("OldStandard-Regular.ttf", 12.0 * s)
    f_titulo = cargar_fuente("OldStandard-Bold.ttf", 31.0 * s)
    f_sub = cargar_fuente("CormorantGaramond-SemiBold.ttf", 15.0 * s)

    y_top = int(round(y0 * 0.46))
    y_sub = int(round(y0 * 0.68))
    lx = x0 - bw - gap
    rx = x0 + mw + bw + gap

    # Izquierda
    texto_espaciado(d, (lx, y_top - 2 * s), "ARCHIPIÉLAGO DE GALÁPAGOS", f_sup_k, tinta_suave, tracking=1.5 * s, anchor="lm")
    d.text((lx, y_sub - 6 * s), "Ecuador · Serie de Islas", font=f_sup_s, fill=tinta_suave, anchor="lm")

    # Centro
    texto_espaciado(d, (W / 2.0, y_top - 4 * s), cfg_isla["titulo"], f_titulo, tinta, tracking=3.2 * s, anchor="mm")
    sub_txt = f"{cfg_isla['subtitulo']}  ·  {cfg_isla['hoja']}"
    texto_espaciado(d, (W / 2.0, y_sub + 2 * s), sub_txt, f_sub, tinta_suave, tracking=2.2 * s, anchor="mm")

    # Derecha
    if modo_c:
        # Escala exacta referida a A0 (ancho interior ≈ 703 mm)
        dlon_m = (meta["lon_max"] - meta["lon_min"]) * 111320.0 * math.cos(math.radians(cfg_isla["lat_centro"]))
        esc_a0 = int(round((dlon_m / 0.703) / 2500.0) * 2500)
        esc_txt = f"CUADRÁNGULO 1 : {esc_a0:,}".replace(",", " ")
    else:
        esc_txt = f"CUADRÁNGULO {cfg_isla['escala_a2']}"
    texto_espaciado(d, (rx, y_top - 2 * s), esc_txt, f_sup_k, tinta_suave, tracking=1.3 * s, anchor="rm")
    d.text((rx, y_sub - 6 * s), cfg_isla["centro_texto"], font=f_sup_s, fill=tinta_suave, anchor="rm")

    # 4. Pie de cuadrángulo (mapa índice + norte | escalas + leyenda | emblema + atribución)
    y_pie0 = y0 + mh + bw + gap + int(round(28 * s))
    pie_h = H - y_pie0 - int(round(20 * s))
    yc_pie = y_pie0 + pie_h * 0.48

    # 4a. Mapa índice del archipiélago (izquierda)
    idx_arr = np.load(DEM_DIR / "archipielago_indice.npy")
    idx_meta = json.loads((DEM_DIR / "archipielago_indice.json").read_text(encoding="utf-8"))
    idx_h = int(round(pie_h * 0.78))
    idx_w = int(round(idx_h * (idx_meta["w"] / float(idx_meta["h"]))))
    # Crear imagen del índice
    idx_rgb = np.zeros((idx_arr.shape[0], idx_arr.shape[1], 3), np.uint8)
    idx_rgb[:] = (224, 232, 230)
    idx_rgb[idx_arr > 0] = (140, 126, 108)
    idx_im = Image.fromarray(idx_rgb).resize((idx_w, idx_h), Image.LANCZOS)
    ix0, iy0_p = lx, int(round(yc_pie - idx_h * 0.56))
    hoja.paste(idx_im, (ix0, iy0_p))
    d.rectangle([ix0, iy0_p, ix0 + idx_w, iy0_p + idx_h], outline=tinta_regla, width=max(1, int(round(0.9 * s))))
    # Rectángulo de ubicación de esta isla en terracota
    bx0 = ix0 + (lon0 - idx_meta["lon_min"]) / (idx_meta["lon_max"] - idx_meta["lon_min"]) * idx_w
    bx1 = ix0 + (lon1 - idx_meta["lon_min"]) / (idx_meta["lon_max"] - idx_meta["lon_min"]) * idx_w
    by0 = iy0_p + (idx_meta["y_max"] - my1) / (idx_meta["y_max"] - idx_meta["y_min"]) * idx_h
    by1 = iy0_p + (idx_meta["y_max"] - my0) / (idx_meta["y_max"] - idx_meta["y_min"]) * idx_h
    d.rectangle([bx0, by0, bx1, by1], outline=(156, 62, 42, 255), width=max(2, int(round(1.6 * s))))
    f_mini = cargar_fuente("Jost-400-Book.ttf", 8.8 * s)
    d.text((ix0 + idx_w / 2.0, iy0_p + idx_h + 7 * s), "UBICACIÓN", font=f_mini, fill=tinta_suave, anchor="mt")

    # Flecha de Norte junto al mapa índice
    nx_a = ix0 + idx_w + int(round(28 * s))
    ny_bot = iy0_p + idx_h - int(round(6 * s))
    ny_top = iy0_p + int(round(16 * s))
    d.line([(nx_a, ny_bot), (nx_a, ny_top)], fill=tinta, width=max(1, int(round(1.1 * s))))
    ah = 11 * s
    d.polygon([(nx_a, ny_top - 4 * s), (nx_a - ah * 0.45, ny_top + ah), (nx_a, ny_top + ah * 0.72)], fill=tinta)
    d.polygon([(nx_a, ny_top - 4 * s), (nx_a + ah * 0.45, ny_top + ah), (nx_a, ny_top + ah * 0.72)], outline=tinta, fill=papel_claro)
    f_n = cargar_fuente("OldStandard-Bold.ttf", 11.5 * s)
    d.text((nx_a, ny_top - 12 * s), "N", font=f_n, fill=tinta, anchor="mb")
    d.text((nx_a, ny_bot + 6 * s), "8°25′E", font=f_mini, fill=tinta_suave, anchor="mt")

    # 4b. Escalas gráficas (kilómetros y millas náuticas) + leyenda técnica en el centro
    cx = W / 2.0
    m_ancho_mapa = dlon * 111320.0 * math.cos(math.radians(cfg_isla["lat_centro"]))
    px_por_km = mw / (m_ancho_mapa / 1000.0)
    # Elegir barra de 10 km (o 5 km en Floreana)
    km_total = 5 if m_ancho_mapa < 38000 else 10
    km_pasos = 5
    bar_w_km = km_total * px_por_km
    bh = max(3, int(round(4.0 * s)))
    y_bar1 = iy0_p + int(round(14 * s))
    bx_start = cx - bar_w_km / 2.0
    f_esc = cargar_fuente("OldStandard-Regular.ttf", 10.5 * s)
    f_esc_t = cargar_fuente("Jost-500-Medium.ttf", 9.5 * s)

    texto_espaciado(d, (cx, y_bar1 - 12 * s), "ESCALA GRÁFICA", f_esc_t, tinta, tracking=1.6 * s, anchor="mb")
    for i in range(km_pasos):
        xa = bx_start + i * (bar_w_km / km_pasos)
        xb = bx_start + (i + 1) * (bar_w_km / km_pasos)
        col = tinta if i % 2 == 0 else papel_claro
        d.rectangle([xa, y_bar1, xb, y_bar1 + bh], fill=col, outline=tinta, width=max(1, int(round(0.75 * s))))
    for val in [0, km_total // 2, km_total]:
        vx = bx_start + (val / float(km_total)) * bar_w_km
        suf = " km" if val == km_total else ""
        d.text((vx, y_bar1 + bh + 4 * s), f"{val}{suf}", font=f_esc, fill=tinta_suave, anchor="mt")

    # Segunda barra: millas náuticas
    mn_total = 3 if km_total == 5 else 6
    bar_w_mn = mn_total * 1.852 * px_por_km
    y_bar2 = y_bar1 + bh + int(round(22 * s))
    bx_mn = cx - bar_w_mn / 2.0
    for i in range(mn_total):
        xa = bx_mn + i * (bar_w_mn / mn_total)
        xb = bx_mn + (i + 1) * (bar_w_mn / mn_total)
        col = tinta_suave if i % 2 == 0 else papel_claro
        d.rectangle([xa, y_bar2, xb, y_bar2 + bh], fill=col, outline=tinta_suave, width=max(1, int(round(0.75 * s))))
    for val in [0, mn_total // 2, mn_total]:
        vx = bx_mn + (val / float(mn_total)) * bar_w_mn
        suf = " MN" if val == mn_total else ""
        d.text((vx, y_bar2 + bh + 4 * s), f"{val}{suf}", font=f_esc, fill=tinta_suave, anchor="mt")

    # Líneas técnicas debajo de las escalas (con holgura respecto al emblema y al borde inferior)
    f_leg = cargar_fuente("CormorantGaramond-Medium.ttf", 10.6 * s)
    y_leg = y_bar2 + bh + int(round(20 * s))
    if modo_c:
        d.text(
            (cx, y_leg),
            f"Dibujo cartográfico contemporáneo en estilo de época (no es escaneo histórico) · Curvas cada {cfg_isla['curva_menor']} m (maestras {cfg_isla['curva_maestra']} m)",
            font=f_leg, fill=tinta_suave, anchor="mt"
        )
        d.text(
            (cx, y_leg + 14 * s),
            "Altitudes en metros · Proyección Mercator (Datum WGS 84) · Escala referida al formato A0 (841 × 1 189 mm)",
            font=f_leg, fill=tinta_suave, anchor="mt"
        )
        d.text(
            (cx, y_leg + 28 * s),
            "Relieve: Copernicus DEM GLO-30 (© DLR / Airbus, UE y ESA) · Cartografía base: © OpenStreetMap (ODbL)",
            font=f_leg, fill=tinta_suave, anchor="mt"
        )
    else:
        d.text(
            (cx, y_leg),
            f"Curvas de nivel cada {cfg_isla['curva_menor']} m (maestras {cfg_isla['curva_maestra']} m) · Altitudes en metros · Mercator (WGS 84)",
            font=f_leg, fill=tinta_suave, anchor="mt"
        )
        d.text(
            (cx, y_leg + 14 * s),
            "Base histórica: Carta del Almirantazgo n.º 1375 (1953, sobre cartas de EE. UU. hasta 1946, dominio público)",
            font=f_leg, fill=tinta_suave, anchor="mt"
        )
        d.text(
            (cx, y_leg + 28 * s),
            "Relieve: Copernicus DEM GLO-30 (ESA / UE) · Cartografía base: © OpenStreetMap (ODbL)",
            font=f_leg, fill=tinta_suave, anchor="mt"
        )

    # 4c. Emblema de Art Galápagos (derecha)
    emb_sz = int(round(pie_h * 0.72))
    emb = rasterizar_emblema(emb_sz, tinta=(44, 38, 32))
    ex0 = rx - emb_sz
    ey0 = int(round(yc_pie - emb_sz * 0.56))
    hoja.paste(emb, (ex0, ey0), emb)


def generar_piel(nombre, alto=2000, modo_c=False, sufijo=""):
    RENDER_DIR.mkdir(parents=True, exist_ok=True)
    cfg = json.loads((BASE / "islas.json").read_text(encoding="utf-8"))
    cfg_isla = cfg["islas"][nombre]
    meta = json.loads((DEM_DIR / f"{nombre}_meta.json").read_text(encoding="utf-8"))

    # Geometría de la hoja completa (1 : sqrt(2))
    H = int(alto)
    W = int(round(H * cfg["aspecto_hoja"]))
    s = H / 2000.0  # factor tipográfico / de trazos respecto a vista previa 2000 px

    x0 = int(round(W * cfg["margen_x"]))
    mw = W - 2 * x0
    y0 = int(round(H * cfg["margen_sup"]))
    mh = H - y0 - int(round(H * cfg["margen_inf"]))

    # 1. Papel de archivo de toda la hoja
    hoja_arr = teselar_papel(W, H, tono_objetivo=(243, 238, 226), fuerza_grano=0.80, sintetico=modo_c)

    # 2. Recortar el DEM al marco interior (sin el 10 % de padding de Blender)
    dem_pad = np.load(DEM_DIR / f"{nombre}_dem.npy")
    ph, pw = dem_pad.shape
    m = meta["margen_dem"]
    f0 = m / (1.0 + 2.0 * m)
    f1 = (1.0 + m) / (1.0 + 2.0 * m)
    r0, r1 = int(round(ph * f0)), int(round(ph * f1))
    c0, c1 = int(round(pw * f0)), int(round(pw * f1))
    z_in = dem_pad[r0:r1, c0:c1]

    ys_m = np.linspace(0, z_in.shape[0] - 1, mh)
    xs_m = np.linspace(0, z_in.shape[1] - 1, mw)
    z_map = ndi.map_coordinates(z_in, np.meshgrid(ys_m, xs_m, indexing="ij"), order=1, mode="nearest")
    tierra = z_map > 0.6

    # 3. Fondo marino plano en azul pálido de archivo + cinta litoral suave
    mar_base = np.array([216, 229, 228], np.float32) / 255.0
    mar_litoral = np.array([196, 217, 217], np.float32) / 255.0
    lon0, lon1 = meta["lon_min"], meta["lon_max"]
    my0, my1 = meta["y_min"], meta["y_max"]
    m_ancho = (lon1 - lon0) * 111320.0 * math.cos(math.radians(cfg_isla["lat_centro"]))
    px_por_km = mw / (m_ancho / 1000.0)
    dist_mar = ndi.distance_transform_edt(~tierra)
    litoral = np.exp(-((dist_mar / max(2.0, 0.55 * px_por_km)) ** 1.5))
    mapa = mar_base * (1.0 - 0.70 * litoral[..., None]) + mar_litoral * (0.70 * litoral[..., None])

    if modo_c:
        # Serie C (dibujo nuevo en estilo de época, 100 % nítido para A0 sin escaneo reescalado):
        # bandas de agua grabadas (líneas costeras concéntricas clásicas tipo agua grabada en cobre)
        for d_km, op in [(0.35, 0.28), (0.85, 0.20), (1.55, 0.13), (2.40, 0.08)]:
            dist_px = d_km * px_por_km
            banda = np.exp(-(((dist_mar - dist_px) / max(0.7, 0.85 * s)) ** 2))
            col_lin = np.array([104, 134, 140], np.float32) / 255.0
            mapa = mapa * (1.0 - op * banda[..., None]) + col_lin * (op * banda[..., None])
        c1953 = None
    else:
        # 4. Integrar el grabado marino REAL de 1953 (sondeos, isóbatas, brújula) sin umbral duro
        im_1953 = Image.open(HIST_DIR / f"{nombre}_1953.png").convert("RGB").resize((mw, mh), Image.LANCZOS)
        c1953 = np.asarray(im_1953, np.float32) / 255.0
        lum_1953 = 0.30 * c1953[..., 0] + 0.59 * c1953[..., 1] + 0.11 * c1953[..., 2]
        bg_1953 = ndi.gaussian_filter(lum_1953, sigma=max(12.0, 20.0 * s))
        tinta_1953 = np.clip((bg_1953 - lum_1953) / 0.48, 0.0, 1.0) ** 1.12
        guarda_mar = np.clip((dist_mar - 0.38 * px_por_km) / max(3.0, 0.35 * px_por_km), 0.0, 1.0)
        tinta_mar_1953 = tinta_1953 * guarda_mar
        color_tinta_mar = np.array([72, 90, 96], np.float32) / 255.0
        fuerza_mar_1953 = 0.44
        mapa = mapa * (1.0 - fuerza_mar_1953 * tinta_mar_1953[..., None]) + color_tinta_mar * (fuerza_mar_1953 * tinta_mar_1953[..., None])

    # 5. Tierra en verdes y ocres suaves al estilo cuadrángulo USGS (Scott Reinhard)
    with open(OSM_PATH, encoding="utf-8") as f:
        osm = json.load(f)

    # Cobertura vegetal real desde OpenStreetMap (wood, scrub, forest, farmland, meadow, orchard)
    veg_osm = rasterizar_poligonos_osm(
        osm, lon0, lon1, my0, my1, mw, mh,
        lambda t: (t.get("natural") in ("wood", "scrub", "grassland") or t.get("landuse") in ("forest", "farmland", "meadow", "orchard"))
    )
    veg_osm = ndi.gaussian_filter(veg_osm, sigma=max(3.0, 0.35 * px_por_km))

    # Modelo orográfico de humedad (laderas a barlovento S/SE y parte alta en Galápagos)
    z_suave = ndi.gaussian_filter(z_map, sigma=max(2.0, 0.25 * px_por_km))
    gy, gx = np.gradient(z_suave)
    # Componente hacia el sur-sureste (barlovento de los alisios)
    barlovento = np.clip((gy * 0.8 + gx * 0.5) / (np.hypot(gx, gy) + 1e-4), -1.0, 1.0)
    cota_h = cfg_isla["cota_humeda"] - 35.0 * barlovento
    veg_alt = np.clip((z_suave - cota_h) / 140.0, 0.0, 1.0)
    # Textura orgánica sutil en el borde del verde (como trama litográfica USGS)
    rng = np.random.default_rng(42)
    ruido = ndi.gaussian_filter(rng.standard_normal((mh // 4, mw // 4)).astype(np.float32), sigma=3.5)
    ruido = np.asarray(Image.fromarray(ruido).resize((mw, mh), Image.BILINEAR), np.float32)
    ruido = ruido / (np.std(ruido) + 1e-5)
    verde_w = np.clip(np.maximum(veg_alt * 0.88, veg_osm * 0.85) + 0.08 * ruido * (veg_alt > 0.05), 0.0, 1.0)

    # Zonas de lava joven / cumbres rocosas muy altas (> 85% de altura o bare_rock OSM)
    lava_osm = rasterizar_poligonos_osm(
        osm, lon0, lon1, my0, my1, mw, mh,
        lambda t: t.get("natural") in ("bare_rock", "scree", "lava")
    )
    lava_osm = ndi.gaussian_filter(lava_osm, sigma=max(2.0, 0.20 * px_por_km))
    verde_w = verde_w * (1.0 - 0.7 * lava_osm)

    # Paleta USGS / Reinhard: ocre crema cálido + verde salvia suave + verde musgo botánico
    ocre = np.array([236, 224, 196], np.float32) / 255.0
    verde_claro = np.array([183, 203, 158], np.float32) / 255.0
    verde_alto = np.array([154, 182, 132], np.float32) / 255.0
    lava_col = np.array([218, 203, 178], np.float32) / 255.0

    tierra_col = ocre * (1.0 - verde_w[..., None]) + verde_claro * (verde_w[..., None])
    cumbre_v = np.clip((z_suave - (cfg_isla["cota_humeda"] + 260)) / 280.0, 0.0, 1.0) * verde_w
    tierra_col = tierra_col * (1.0 - 0.45 * cumbre_v[..., None]) + verde_alto * (0.45 * cumbre_v[..., None])
    tierra_col = tierra_col * (1.0 - 0.55 * lava_osm[..., None]) + lava_col * (0.55 * lava_osm[..., None])

    # Sutil pátina histórica del tinte de papel/tierra de 1953 (solo si no es modo_c)
    if c1953 is not None:
        patina_1953 = ndi.gaussian_filter(c1953, sigma=(max(3.0, 5.0 * s), max(3.0, 5.0 * s), 0))
        patina_med = float(patina_1953.mean(dtype=np.float64))
        tierra_col = tierra_col * 0.88 + (tierra_col * (patina_1953 / (patina_med + 1e-5))) * 0.12

    # Asentamientos urbanos OSM (trama sepia suave)
    urb_osm = rasterizar_poligonos_osm(
        osm, lon0, lon1, my0, my1, mw, mh,
        lambda t: t.get("landuse") == "residential"
    )
    urb_col = np.array([178, 152, 132], np.float32) / 255.0
    tierra_col = tierra_col * (1.0 - 0.42 * urb_osm[..., None]) + urb_col * (0.42 * urb_osm[..., None])

    # Lagunas interiores OSM (p. ej. Laguna El Junco en San Cristóbal)
    agua_int = rasterizar_poligonos_osm(
        osm, lon0, lon1, my0, my1, mw, mh,
        lambda t: t.get("natural") == "water"
    )
    tierra_col = tierra_col * (1.0 - agua_int[..., None]) + mar_litoral * agua_int[..., None]

    # Mezcla suave tierra / mar en la costa
    w_tierra = ndi.gaussian_filter(tierra.astype(np.float32), sigma=0.7)
    mapa = mapa * (1.0 - w_tierra[..., None]) + tierra_col * w_tierra[..., None]

    # Aplicar grano del papel de archivo de 1953 al mapa interior
    papel_sub = hoja_arr[y0:y0 + mh, x0:x0 + mw]
    papel_med = papel_sub.mean(axis=(0, 1), keepdims=True, dtype=np.float64).astype(np.float32)
    grano_rel = papel_sub / (papel_med + 1e-5)
    mapa = np.clip(mapa * (0.35 + 0.65 * grano_rel), 0.0, 1.0)

    # 6. Superponer vectores nítidos (curvas de nivel, costa, vías, retícula) y etiquetas
    vias = extraer_lineas_osm(osm, lon0, lon1, my0, my1, mw, mh)
    vec_rgba = dibujar_vectores_mapa(z_map, tierra, vias, cfg_isla, lon0, lon1, my0, my1, mw, mh, s)
    mapa_pil = Image.fromarray((mapa * 255).astype(np.uint8)).convert("RGBA")
    mapa_pil = Image.alpha_composite(mapa_pil, vec_rgba)
    mapa_pil, capa_etiq = dibujar_etiquetas_mapa(mapa_pil, cfg_isla, lon0, lon1, my0, my1, mw, mh, s)

    # Máscara de tinta (para proteger textos y trazos nítidos al aplicar luz en 04_componer.py)
    vec_a = np.asarray(vec_rgba, np.float32)[..., 3] / 255.0
    etiq_a = np.asarray(capa_etiq, np.float32)[..., 3] / 255.0
    tinta_mask = np.clip(np.maximum(etiq_a * 0.92, vec_a * 0.55), 0.0, 1.0)

    # 7. Pegar mapa interior en la hoja completa y dibujar marco + cabecera + pie
    hoja_pil = Image.fromarray((hoja_arr * 255).astype(np.uint8)).convert("RGB")
    hoja_pil.paste(mapa_pil.convert("RGB"), (x0, y0))
    dibujar_collar_y_marco(hoja_pil, cfg, cfg_isla, meta, x0, y0, mw, mh, s, modo_c=modo_c)

    tag = f"{sufijo}_{H}" if sufijo else f"{H}"
    piel_path = RENDER_DIR / f"{nombre}_piel_{tag}.png"
    tinta_path = RENDER_DIR / f"{nombre}_tinta_{tag}.png"
    layout_path = RENDER_DIR / f"{nombre}_layout_{tag}.json"

    hoja_pil.save(piel_path)
    Image.fromarray((tinta_mask * 255).astype(np.uint8)).save(tinta_path)
    layout_path.write_text(json.dumps({
        "nombre": nombre, "W": W, "H": H, "x0": x0, "y0": y0, "mw": mw, "mh": mh
    }, indent=2), encoding="utf-8")
    print(f"Piel guardada: {piel_path} ({W}x{H}, mapa interior {mw}x{mh}, modo_c={modo_c})")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--isla", required=True)
    ap.add_argument("--alto", type=int, default=2000)
    ap.add_argument("--modo-c", action="store_true", help="Dibujo contemporáneo estilo época sin escaneo 1953 (para Serie C A0)")
    ap.add_argument("--sufijo", default="")
    args = ap.parse_args()
    generar_piel(args.isla, args.alto, modo_c=args.modo_c, sufijo=args.sufijo)


if __name__ == "__main__":
    main()
