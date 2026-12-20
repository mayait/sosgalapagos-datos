# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Pruebas ligeras (cero Blender) para la edición en inglés:
  1. Comparativa de 3 paletas litográficas (hoja entera de Santa Cruz + recorte 100 % Puerto Ayora)
     reutilizando los pases Cycles ya renderizados, con texto en inglés y estilo tinta.
  2. Vista previa de composición de la suite de 5 pósters (Archipiélago completo + 4 islas con
     encuadre más abierto / "un poquito más lejos") en dos arreglos de pared.
"""
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import subprocess
import sys

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import rasterio
from rasterio.windows import from_bounds
from scipy import ndimage as ndi
from skimage import measure

from tinta_litografica import (
    aplicar_efecto_tinta_mascara,
    campo_desplazamiento,
    mapa_densidad_tinta,
    multiplicar_tinta,
)

Image.MAX_IMAGE_PIXELS = None

BASE = Path(__file__).resolve().parent
DEM_DIR = BASE / "datos" / "dem"
HIST_DIR = BASE / "datos" / "fuentes_historicas"
OSM_PATH = BASE / "datos" / "osm" / "galapagos_4islas.json"
FONT_DIR = BASE / "datos" / "fuentes"
RENDER_DIR = BASE / "render"
DEM_SRC = Path(os.environ.get("DEM_DIR", os.path.join(os.environ.get("GEODATOS_DESCARGAS", str(BASE.parents[1] / "geodatos" / "descargas")), "dem")))
ENTREGAS_DIR = Path(os.environ.get("ENTREGAS", "entregas"))
EMBLEMA_SVG = Path(os.environ.get("EMBLEMA_SVG", str(ENTREGAS_DIR / "carta-galapagos" / "emblema-art-galapagos.svg")))
ENTREGA = ENTREGAS_DIR / "relieve-sobre-carta" / "serie-de-islas-en-hojas"

_spec = importlib.util.spec_from_file_location("componer", BASE / "04_componer.py")
componer = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(componer)


PALETAS = {
    "botanical": {
        "nombre": "A. BOTANICAL SAGE & SEA-GLASS (Original)",
        "papel": (243, 238, 226),
        "mar": (216, 229, 228),
        "mar_lit": (196, 217, 217),
        "agua_lin": (64, 84, 90),
        "mar_1953": (72, 90, 96),
        "tierra_0": (236, 224, 196),
        "tierra_1": (183, 203, 158),
        "tierra_2": (154, 182, 132),
        "tinta": (44, 38, 32),
        "tinta_suave": (78, 70, 60),
        "tinta_agua": (48, 74, 84),
        "curva_min": (118, 88, 64),
        "curva_maj": (86, 60, 42),
        "via_prin": (88, 48, 34),
        "via_fill": (158, 96, 68),
        "via_sec": (82, 62, 48),
        "grid": (68, 78, 80),
        "sombra_tinte": (0.84, 0.87, 0.80),
    },
    "terracotta_slate": {
        "nombre": "B. VOLCANIC TERRACOTTA & SLATE BLUE",
        "papel": (245, 239, 228),
        "mar": (176, 196, 206),
        "mar_lit": (154, 178, 191),
        "agua_lin": (52, 74, 90),
        "mar_1953": (56, 74, 88),
        "tierra_0": (239, 225, 201),
        "tierra_1": (214, 172, 138),
        "tierra_2": (182, 130, 98),
        "tinta": (42, 33, 28),
        "tinta_suave": (76, 66, 58),
        "tinta_agua": (34, 54, 70),
        "curva_min": (126, 78, 54),
        "curva_maj": (92, 52, 36),
        "via_prin": (76, 36, 26),
        "via_fill": (166, 98, 70),
        "via_sec": (86, 58, 46),
        "grid": (58, 74, 86),
        "sombra_tinte": (0.86, 0.84, 0.83),
    },
    "sepia_ivory": {
        "nombre": "C. ARCHIVAL SEPIA & IVORY LITHOGRAPH",
        "papel": (246, 241, 229),
        "mar": (235, 229, 214),
        "mar_lit": (223, 215, 197),
        "agua_lin": (106, 92, 74),
        "mar_1953": (96, 84, 68),
        "tierra_0": (238, 228, 205),
        "tierra_1": (212, 194, 162),
        "tierra_2": (182, 158, 124),
        "tinta": (48, 36, 26),
        "tinta_suave": (88, 74, 58),
        "tinta_agua": (86, 70, 52),
        "curva_min": (124, 98, 68),
        "curva_maj": (88, 64, 42),
        "via_prin": (78, 48, 30),
        "via_fill": (152, 114, 78),
        "via_sec": (94, 74, 54),
        "grid": (104, 92, 76),
        "sombra_tinte": (0.88, 0.84, 0.78),
    },
}


def merc(lat):
    return np.degrees(np.log(np.tan(np.pi / 4.0 + np.radians(lat) / 2.0)))


def inv_merc(y):
    return np.degrees(2.0 * np.arctan(np.exp(np.radians(y))) - np.pi / 2.0)


def cargar_fuente(nombre, tam):
    return ImageFont.truetype(str(FONT_DIR / nombre), max(8, int(round(tam))))


def c01(rgb):
    return np.array(rgb, np.float32) / 255.0


def teselar_papel(w, h, tono=(243, 238, 226), fuerza=0.80):
    tile = np.asarray(Image.open(HIST_DIR / "papel_1953_tile.png").convert("RGB"), np.float32)
    th, tw = tile.shape[:2]
    rep = np.tile(tile, (h // th + 2, w // tw + 2, 1))[:h, :w]
    med = rep.mean(axis=(0, 1), keepdims=True, dtype=np.float64).astype(np.float32)
    res = np.array(tono, np.float32)[None, None, :] + (rep - med) * fuerza
    return np.clip(res / 255.0, 0.0, 1.0)


def render_capa_lineas(w, h, draw_fn):
    dpi = 100.0
    fig = plt.figure(figsize=(w / dpi, h / dpi), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w)
    ax.set_ylim(h, 0)
    ax.axis("off")
    fig.patch.set_alpha(0.0)
    ax.patch.set_alpha(0.0)
    draw_fn(ax)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, transparent=True)
    plt.close(fig)
    buf.seek(0)
    return np.asarray(Image.open(buf).convert("RGBA"), np.float32)[..., 3] / 255.0


def texto_espaciado(draw, xy, texto, font, fill, tracking=0, anchor="mm"):
    if tracking <= 0:
        draw.text(xy, texto, font=font, fill=fill, anchor=anchor)
        return
    chars = list(texto)
    widths = [draw.textlength(c, font=font) for c in chars]
    total_w = sum(widths) + tracking * max(0, len(chars) - 1)
    x, y = xy
    cx = x - total_w / 2.0 if anchor[0] == "m" else (x - total_w if anchor[0] == "r" else x)
    va = anchor[1] if len(anchor) > 1 else "m"
    for c, cw in zip(chars, widths):
        draw.text((cx, y), c, font=font, fill=fill, anchor="l" + va)
        cx += cw + tracking


def rasterizar_emblema(tam_px, tinta=(44, 38, 32)):
    png_bytes = subprocess.check_output(["rsvg-convert", "-w", str(tam_px), "-h", str(tam_px), str(EMBLEMA_SVG)])
    im = Image.open(io.BytesIO(png_bytes)).convert("RGBA")
    arr = np.asarray(im, np.uint8).copy()
    arr[..., 0], arr[..., 1], arr[..., 2] = tinta[0], tinta[1], tinta[2]
    return Image.fromarray(arr, "RGBA")


def fmt_coord(val, pos, neg):
    hem = pos if val >= 0 else neg
    av = abs(val)
    deg = int(math.floor(av + 1e-9))
    mn = int(round((av - deg) * 60.0))
    if mn == 60:
        deg += 1
        mn = 0
    return f"{deg}°{mn:02d}′{hem}"


def aplicar_luz_paleta(mapa_rgb, T, tinta_prot, sombra_tinte):
    preset = dict(componer.PRESETS["reinhard"])
    preset["sombra_tinte"] = sombra_tinte
    return componer.aplicar_luz(mapa_rgb, T, tinta_prot, preset)


def construir_recorte_puerto_ayora(pal_key, osm, nodes, cfg_en, lay, meta, z_pad, stats, sol, cie):
    pal = PALETAS[pal_key]
    ic = cfg_en["islas"]["santa_cruz"]
    W, H = lay["W"], lay["H"]
    x0, y0, mw, mh = lay["x0"], lay["y0"], lay["mw"], lay["mh"]
    s = H / 2000.0
    cw, ch = 1500, 1000
    lon0_m, lon1_m = meta["lon_min"], meta["lon_max"]
    ym0_m, ym1_m = meta["y_min"], meta["y_max"]
    # Misma subventana exacta de Puerto Ayora del recorte anterior
    cx_n = (-90.3134 - lon0_m) / (lon1_m - lon0_m)
    cy_n = (ym1_m - float(merc(-0.7472))) / (ym1_m - ym0_m)
    cx_p = int(round(x0 + cx_n * mw))
    cy_p = int(round(y0 + cy_n * mh))
    rx0 = max(x0, min(x0 + mw - cw, cx_p - cw // 2))
    ry0 = max(y0, min(y0 + mh - ch, cy_p - int(ch * 0.54)))

    u0, u1 = (rx0 - x0) / mw, (rx0 + cw - x0) / mw
    v0, v1 = (ry0 - y0) / mh, (ry0 + ch - y0) / mh
    lon0 = lon0_m + u0 * (lon1_m - lon0_m)
    lon1 = lon0_m + u1 * (lon1_m - lon0_m)
    ym1 = ym1_m - v0 * (ym1_m - ym0_m)
    ym0 = ym1_m - v1 * (ym1_m - ym0_m)
    dlon, dy_m = lon1 - lon0, ym1 - ym0

    m = meta["margen_dem"]
    f0, f1 = m / (1.0 + 2.0 * m), (1.0 + m) / (1.0 + 2.0 * m)
    ph, pw = z_pad.shape
    z_in = z_pad[int(round(ph * f0)):int(round(ph * f1)), int(round(pw * f0)):int(round(pw * f1))]
    ys = np.linspace(v0 * (z_in.shape[0] - 1), v1 * (z_in.shape[0] - 1), ch)
    xs = np.linspace(u0 * (z_in.shape[1] - 1), u1 * (z_in.shape[1] - 1), cw)
    z_sub = ndi.map_coordinates(z_in, np.meshgrid(ys, xs, indexing="ij"), order=1, mode="nearest")
    tierra = z_sub > 0.6

    papel = teselar_papel(cw, ch, tono=pal["papel"], fuerza=0.80)
    m_ancho = dlon * 111320.0 * math.cos(math.radians(ic["lat_centro"]))
    px_por_km = cw / (m_ancho / 1000.0)
    dist_mar = ndi.distance_transform_edt(~tierra)
    litoral = np.exp(-((dist_mar / max(2.0, 0.55 * px_por_km)) ** 1.5))
    mapa = c01(pal["mar"]) * (1.0 - 0.70 * litoral[..., None]) + c01(pal["mar_lit"]) * (0.70 * litoral[..., None])

    im1953 = Image.open(HIST_DIR / "santa_cruz_1953.png").convert("RGB")
    w19, h19 = im1953.size
    sub1953 = im1953.crop((int(round(u0 * w19)), int(round(v0 * h19)), int(round(u1 * w19)), int(round(v1 * h19)))).resize((cw, ch), Image.LANCZOS)
    c19 = np.asarray(sub1953, np.float32) / 255.0
    lum19 = 0.30 * c19[..., 0] + 0.59 * c19[..., 1] + 0.11 * c19[..., 2]
    bg19 = ndi.gaussian_filter(lum19, sigma=max(12.0, 20.0 * s))
    tinta19 = np.clip((bg19 - lum19) / 0.48, 0.0, 1.0) ** 1.12
    guarda = np.clip((dist_mar - 0.35 * px_por_km) / max(3.0, 0.35 * px_por_km), 0.0, 1.0)
    mapa = multiplicar_tinta(mapa, tinta19 * guarda, c01(pal["mar_1953"]), opacidad=0.52)

    def rast_poly(pred):
        m_im = Image.new("L", (cw, ch), 0)
        dr = ImageDraw.Draw(m_im)
        for e in osm["elements"]:
            if e["type"] != "way" or not pred(e.get("tags", {})):
                continue
            pts, inside = [], False
            for nid in e.get("nodes", []):
                nd = nodes.get(nid)
                if not nd:
                    continue
                x = (nd["lon"] - lon0) / dlon * cw
                y = (ym1 - float(merc(nd["lat"]))) / dy_m * ch
                pts.append((x, y))
                if -80 <= x <= cw + 80 and -80 <= y <= ch + 80:
                    inside = True
            if inside and len(pts) >= 3:
                dr.polygon(pts, fill=255)
        return np.asarray(m_im, np.float32) / 255.0

    veg_osm = ndi.gaussian_filter(
        rast_poly(lambda t: t.get("natural") in ("wood", "scrub", "grassland") or t.get("landuse") in ("forest", "farmland", "meadow", "orchard")),
        sigma=max(3.0, 0.35 * px_por_km),
    )
    z_sm_l = ndi.gaussian_filter(z_sub, sigma=max(2.0, 0.25 * px_por_km))
    gy, gx = np.gradient(z_sm_l)
    barl = np.clip((gy * 0.8 + gx * 0.5) / (np.hypot(gx, gy) + 1e-4), -1.0, 1.0)
    veg_alt = np.clip((z_sm_l - (ic["cota_humeda"] - 35.0 * barl)) / 140.0, 0.0, 1.0)
    rng = np.random.default_rng(42)
    ruido = ndi.gaussian_filter(rng.standard_normal((ch // 4, cw // 4)).astype(np.float32), sigma=3.5)
    ruido = np.asarray(Image.fromarray(ruido).resize((cw, ch), Image.BILINEAR), np.float32)
    ruido = ruido / (np.std(ruido) + 1e-5)
    verde_w = np.clip(np.maximum(veg_alt * 0.88, veg_osm * 0.85) + 0.08 * ruido * (veg_alt > 0.05), 0.0, 1.0)

    tierra_col = c01(pal["tierra_0"]) * (1.0 - verde_w[..., None]) + c01(pal["tierra_1"]) * verde_w[..., None]
    cumbre_v = np.clip((z_sm_l - (ic["cota_humeda"] + 260)) / 280.0, 0.0, 1.0) * verde_w
    tierra_col = tierra_col * (1.0 - 0.52 * cumbre_v[..., None]) + c01(pal["tierra_2"]) * (0.52 * cumbre_v[..., None])
    w_tierra = ndi.gaussian_filter(tierra.astype(np.float32), sigma=0.8)
    mapa = mapa * (1.0 - w_tierra[..., None]) + tierra_col * w_tierra[..., None]

    papel_med = papel.mean(axis=(0, 1), keepdims=True, dtype=np.float64).astype(np.float32)
    mapa = np.clip(mapa * (0.35 + 0.65 * (papel / (papel_med + 1e-5))), 0.0, 1.0)

    escala_tinta = s / 3.5
    dy_i, dx_i = campo_desplazamiento(ch, cw, escala_px=escala_tinta, semilla=1953, amp_fino=0.28, amp_medio=0.42)
    dens_tinta = mapa_densidad_tinta(ch, cw, papel, escala_px=escala_tinta, semilla=1954, fuerza_fibra=0.12)

    et_im = Image.new("L", (cw, ch), 0)
    et_agua_im = Image.new("L", (cw, ch), 0)
    et_st_im = Image.new("L", (cw, ch), 0)
    d_et, d_ag, d_st = ImageDraw.Draw(et_im), ImageDraw.Draw(et_agua_im), ImageDraw.Draw(et_st_im)
    f_ciudad = cargar_fuente("OldStandard-Bold.ttf", 14.5 * s)
    f_pueblo = cargar_fuente("OldStandard-Regular.ttf", 13.0 * s)
    f_agua = cargar_fuente("Cormorant-Italic-600.ttf", 15.2 * s)
    f_cabo = cargar_fuente("OldStandard-Regular.ttf", 11.8 * s)

    for et in ic["etiquetas"]:
        px = (et["lon"] - lon0) / dlon * cw
        py = (ym1 - float(merc(et["lat"]))) / dy_m * ch
        tx, ty = px + et.get("dx", 0) * s, py + et.get("dy", 0) * s
        if not (-250 <= tx <= cw + 250 and -120 <= ty <= ch + 120):
            continue
        tipo = et["tipo"]
        if tipo == "ciudad":
            r1, r2 = 3.6 * s, 1.6 * s
            d_et.ellipse([px - r1, py - r1, px + r1, py + r1], outline=255, width=max(2, int(round(1.0 * s))))
            d_et.ellipse([px - r2, py - r2, px + r2, py + r2], fill=255)
            d_et.text((tx, ty), et["texto"], font=f_ciudad, fill=255, anchor="mm")
            d_st.text((tx, ty), et["texto"], font=f_ciudad, fill=255, anchor="mm")
        elif tipo == "pueblo":
            r1 = 2.4 * s
            d_et.ellipse([px - r1, py - r1, px + r1, py + r1], fill=255)
            d_et.text((tx, ty), et["texto"], font=f_pueblo, fill=255, anchor="mm")
            d_st.text((tx, ty), et["texto"], font=f_pueblo, fill=255, anchor="mm")
        elif tipo == "cabo":
            d_et.text((tx, ty), et["texto"], font=f_cabo, fill=255, anchor="mm")
            d_st.text((tx, ty), et["texto"], font=f_cabo, fill=255, anchor="mm")
        elif tipo == "agua":
            d_ag.text((tx, ty), et["texto"], font=f_agua, fill=255, anchor="mm")

    et_t_a = np.asarray(et_im, np.float32) / 255.0
    et_a_a = np.asarray(et_agua_im, np.float32) / 255.0
    et_st_a = np.asarray(et_st_im, np.float32) / 255.0
    despeje = np.clip(ndi.gaussian_filter(np.maximum(et_t_a, et_a_a), sigma=5.0 * escala_tinta) * 2.8, 0.0, 0.90)
    despeje_costa = np.clip(ndi.gaussian_filter(et_st_a, sigma=2.6 * escala_tinta) * 3.4, 0.0, 0.92)

    paso = ic["graticula_min"] / 60.0
    lat0, lat1 = float(inv_merc(ym0)), float(inv_merc(ym1))

    def draw_grid(ax):
        lv = math.ceil(lon0 / paso) * paso
        while lv < lon1 - 1e-6:
            px = (lv - lon0) / dlon * cw
            ax.plot([px, px], [0, ch], color="black", lw=0.42 * s)
            lv += paso
        av = math.ceil(lat0 / paso) * paso
        while av < lat1 - 1e-6:
            py = (ym1 - float(merc(av))) / dy_m * ch
            ax.plot([0, cw], [py, py], color="black", lw=0.42 * s)
            av += paso

    grid_ink = aplicar_efecto_tinta_mascara(render_capa_lineas(cw, ch, draw_grid), dy_i * 0.35, dx_i * 0.35, dens_tinta, escala_tinta, sangrado=0.52, fuerza_bleed=0.22) * (1.0 - despeje * 0.92)
    mapa = multiplicar_tinta(mapa, grid_ink, c01(pal["grid"]), opacidad=0.34)

    urb = rast_poly(lambda t: t.get("landuse") == "residential")
    yy_u, xx_u = np.meshgrid(np.arange(ch, dtype=np.float32), np.arange(cw, dtype=np.float32), indexing="ij")
    ach = np.clip((np.sin(((xx_u + yy_u) / (2.8 * s)) * math.pi * 2.0) - 0.56) / 0.30, 0.0, 1.0) * urb
    ach_ink = aplicar_efecto_tinta_mascara(ach, dy_i * 0.25, dx_i * 0.25, dens_tinta, escala_tinta, sangrado=0.48, fuerza_bleed=0.22, nucleo_sigma=0.30)
    mapa = multiplicar_tinta(mapa, urb * 0.13, c01(pal["via_sec"]), opacidad=0.7)
    mapa = multiplicar_tinta(mapa, ach_ink * (1.0 - despeje * 0.8), c01(pal["via_sec"]), opacidad=0.24)

    z_sm_c = ndi.gaussian_filter(z_sub, sigma=max(2.5, cw / 450.0))
    segs_min, segs_maj = [], []
    for niv in np.arange(ic["curva_menor"], float(z_sm_c.max()), ic["curva_menor"]):
        dst = segs_maj if int(round(niv)) % ic["curva_maestra"] == 0 else segs_min
        for c in measure.find_contours(z_sm_c, float(niv)):
            if len(c) >= 8:
                dst.append(np.column_stack([c[:, 1], c[:, 0]]))

    cmin_ink = aplicar_efecto_tinta_mascara(render_capa_lineas(cw, ch, lambda ax: ax.add_collection(LineCollection(segs_min, colors=["black"], linewidths=0.40 * s)) if segs_min else None), dy_i * 0.95, dx_i * 0.95, dens_tinta, escala_tinta, sangrado=0.68, fuerza_bleed=0.26) * (1.0 - despeje)
    cmaj_ink = aplicar_efecto_tinta_mascara(render_capa_lineas(cw, ch, lambda ax: ax.add_collection(LineCollection(segs_maj, colors=["black"], linewidths=0.74 * s)) if segs_maj else None), dy_i * 0.95, dx_i * 0.95, dens_tinta, escala_tinta, sangrado=0.72, fuerza_bleed=0.28) * (1.0 - despeje * 0.88)
    mapa = multiplicar_tinta(mapa, cmin_ink, c01(pal["curva_min"]), opacidad=0.44)
    mapa = multiplicar_tinta(mapa, cmaj_ink, c01(pal["curva_maj"]), opacidad=0.70)

    vias = {"principal": [], "secundaria": [], "sendero": []}
    for e in osm["elements"]:
        if e["type"] != "way":
            continue
        hw = e.get("tags", {}).get("highway", "")
        cat = "principal" if hw in ("primary", "secondary") else ("secundaria" if hw in ("tertiary", "unclassified", "residential") else ("sendero" if hw == "track" else None))
        if not cat:
            continue
        pts, inside = [], False
        for nid in e.get("nodes", []):
            nd = nodes.get(nid)
            if not nd:
                continue
            x = (nd["lon"] - lon0) / dlon * cw
            y = (ym1 - float(merc(nd["lat"]))) / dy_m * ch
            pts.append((x, y))
            if -40 <= x <= cw + 40 and -40 <= y <= ch + 40:
                inside = True
        if inside and len(pts) >= 2:
            vias[cat].append(np.array(pts, np.float32))

    def draw_vsec(ax):
        if vias["sendero"]:
            ax.add_collection(LineCollection(vias["sendero"], colors=["black"], linewidths=0.44 * s, linestyles=(0, (3.2, 2.6))))
        if vias["secundaria"]:
            ax.add_collection(LineCollection(vias["secundaria"], colors=["black"], linewidths=0.44 * s))

    vsec_ink = aplicar_efecto_tinta_mascara(render_capa_lineas(cw, ch, draw_vsec), dy_i * 0.70, dx_i * 0.70, dens_tinta, escala_tinta, sangrado=0.60, fuerza_bleed=0.25) * (1.0 - despeje * 0.88)
    mapa = multiplicar_tinta(mapa, vsec_ink, c01(pal["via_sec"]), opacidad=0.54)

    vp_out = render_capa_lineas(cw, ch, lambda ax: ax.add_collection(LineCollection(vias["principal"], colors=["black"], linewidths=1.22 * s, capstyle="round", joinstyle="round")) if vias["principal"] else None)
    vp_in = render_capa_lineas(cw, ch, lambda ax: ax.add_collection(LineCollection(vias["principal"], colors=["black"], linewidths=0.48 * s, capstyle="round", joinstyle="round")) if vias["principal"] else None)
    vp_ink = aplicar_efecto_tinta_mascara(np.clip(vp_out - 0.84 * vp_in, 0.0, 1.0), dy_i * 0.65, dx_i * 0.65, dens_tinta, escala_tinta, sangrado=0.65, fuerza_bleed=0.26) * (1.0 - despeje * 0.80)
    mapa = multiplicar_tinta(mapa, vp_in * 0.16, c01(pal["via_fill"]), opacidad=1.0)
    mapa = multiplicar_tinta(mapa, vp_ink, c01(pal["via_prin"]), opacidad=0.82)

    t_sm = ndi.gaussian_filter(tierra.astype(np.float32), sigma=1.1)
    costas = [np.column_stack([c[:, 1], c[:, 0]]) for c in measure.find_contours(t_sm, 0.48) if len(c) >= 4]
    costa_ink = aplicar_efecto_tinta_mascara(render_capa_lineas(cw, ch, lambda ax: ax.add_collection(LineCollection(costas, colors=["black"], linewidths=0.86 * s)) if costas else None), dy_i * 0.72, dx_i * 0.72, dens_tinta, escala_tinta, sangrado=0.76, fuerza_bleed=0.30, nucleo_sigma=0.40) * (1.0 - despeje_costa)
    mapa = multiplicar_tinta(mapa, costa_ink, c01(pal["tinta"]), opacidad=0.86)

    for d_px, op_w in [(3.2 * s, 0.25), (7.2 * s, 0.14)]:
        wl = np.exp(-(((dist_mar - d_px) / max(0.8, 0.55 * s)) ** 2)) * (~tierra)
        wl_ink = aplicar_efecto_tinta_mascara(wl, dy_i * 0.65, dx_i * 0.65, dens_tinta, escala_tinta, sangrado=0.58, fuerza_bleed=0.24)
        mapa = multiplicar_tinta(mapa, wl_ink * (1.0 - despeje * 0.85), c01(pal["agua_lin"]), opacidad=op_w)

    et_t_ink = aplicar_efecto_tinta_mascara(et_t_a, dy_i * 0.40, dx_i * 0.40, dens_tinta, escala_tinta, sangrado=0.78, fuerza_bleed=0.32, ganancia=1.08, nucleo_sigma=0.42, mod_densidad=0.60)
    et_a_ink = aplicar_efecto_tinta_mascara(et_a_a, dy_i * 0.45, dx_i * 0.45, dens_tinta, escala_tinta, sangrado=0.80, fuerza_bleed=0.32, ganancia=1.06, nucleo_sigma=0.44, mod_densidad=0.65)
    mapa = multiplicar_tinta(mapa, et_t_ink, c01(pal["tinta"]), opacidad=0.92)
    mapa = multiplicar_tinta(mapa, et_a_ink, c01(pal["tinta_agua"]), opacidad=0.86)

    tinta_prot = np.clip(np.maximum.reduce([et_t_ink * 0.90, et_a_ink * 0.85, costa_ink * 0.70, cmaj_ink * 0.45]), 0.0, 1.0)
    preset = componer.PRESETS["reinhard"]
    ps = preset["cielo_peso"]
    L = (1.0 - ps) * (sol / max(stats["med_sol"], 1e-6)) + ps * (cie / max(stats["med_cie"], 1e-6))
    p5, p50, p95 = stats["p5"], stats["p50"], stats["p95"]
    o5, o50, o95 = preset["tono"]
    T_t = np.where(L < p50, o5 + (L - p5) * (o50 - o5) / max(p50 - p5, 1e-4), o50 + (L - p50) * (o95 - o50) / max(p95 - p50, 1e-4))
    T_m = 1.0 - (1.0 - np.clip(L / max(stats["med_mar"], 1e-6), 0.0, 1.0)) * preset["sombra_mar"]
    w_t = np.clip(ndi.gaussian_filter(tierra.astype(np.float32), 2.0) * 1.5, 0.0, 1.0)
    T = w_t * T_t + (1.0 - w_t) * T_m

    final = aplicar_luz_paleta(mapa, T, tinta_prot, pal["sombra_tinte"])
    return Image.fromarray(np.round(np.clip(final, 0.0, 1.0) * 255.0).astype(np.uint8), "RGB")


def dibujar_hoja_completa_en(
    ic, pal_key, z_in, lon0, lon1, ym0, ym1, H=1600,
    sol_render=None, cie_render=None, stats=None, usar_1953=None,
    osm=None, nodes=None, indice_arch=None, indice_meta=None,
):
    """Genera una hoja completa en inglés con collar clásico, estilo tinta y relieve (Cycles o hillshade rápido)."""
    pal = PALETAS[pal_key]
    W = int(round(H * 0.70710678))
    s = H / 2000.0
    x0 = int(round(W * 0.082))
    mw = W - 2 * x0
    y0 = int(round(H * 0.098))
    mh = H - y0 - int(round(H * 0.120))
    dlon, dy_m = lon1 - lon0, ym1 - ym0
    lat0, lat1 = float(inv_merc(ym0)), float(inv_merc(ym1))

    hoja_arr = teselar_papel(W, H, tono=pal["papel"], fuerza=0.75)

    ys = np.linspace(0, z_in.shape[0] - 1, mh)
    xs = np.linspace(0, z_in.shape[1] - 1, mw)
    z_map = ndi.map_coordinates(z_in, np.meshgrid(ys, xs, indexing="ij"), order=1, mode="nearest")
    tierra = z_map > 0.6

    m_ancho = dlon * 111320.0 * math.cos(math.radians(ic["lat_centro"]))
    px_por_km = mw / (m_ancho / 1000.0)
    dist_mar = ndi.distance_transform_edt(~tierra)
    litoral = np.exp(-((dist_mar / max(2.0, (0.55 if not ic.get("es_archipielago") else 3.2) * px_por_km)) ** 1.5))
    mapa = c01(pal["mar"]) * (1.0 - 0.70 * litoral[..., None]) + c01(pal["mar_lit"]) * (0.70 * litoral[..., None])

    if usar_1953 is not None and usar_1953.exists():
        c19 = np.asarray(Image.open(usar_1953).convert("RGB").resize((mw, mh), Image.LANCZOS), np.float32) / 255.0
        lum19 = 0.30 * c19[..., 0] + 0.59 * c19[..., 1] + 0.11 * c19[..., 2]
        bg19 = ndi.gaussian_filter(lum19, sigma=max(10.0, 18.0 * s))
        t19 = np.clip((bg19 - lum19) / 0.48, 0.0, 1.0) ** 1.12
        g19 = np.clip((dist_mar - 0.38 * px_por_km) / max(3.0, 0.35 * px_por_km), 0.0, 1.0)
        mapa = multiplicar_tinta(mapa, t19 * g19, c01(pal["mar_1953"]), opacidad=0.45)

    # Vegetación / elevación por paleta
    z_sm = ndi.gaussian_filter(z_map, sigma=max(1.5, 0.25 * px_por_km))
    gy, gx = np.gradient(z_sm)
    barl = np.clip((gy * 0.8 + gx * 0.5) / (np.hypot(gx, gy) + 1e-4), -1.0, 1.0)
    veg = np.clip((z_sm - (ic["cota_humeda"] - 35.0 * barl)) / (150.0 if not ic.get("es_archipielago") else 260.0), 0.0, 1.0)
    tierra_col = c01(pal["tierra_0"]) * (1.0 - veg[..., None]) + c01(pal["tierra_1"]) * veg[..., None]
    cumbre = np.clip((z_sm - (ic["cota_humeda"] + 250)) / (300.0 if not ic.get("es_archipielago") else 600.0), 0.0, 1.0) * veg
    tierra_col = tierra_col * (1.0 - 0.52 * cumbre[..., None]) + c01(pal["tierra_2"]) * (0.52 * cumbre[..., None])
    w_t = ndi.gaussian_filter(tierra.astype(np.float32), sigma=0.8)
    mapa = mapa * (1.0 - w_t[..., None]) + tierra_col * w_t[..., None]

    papel_sub = hoja_arr[y0:y0 + mh, x0:x0 + mw]
    p_med = papel_sub.mean(axis=(0, 1), keepdims=True, dtype=np.float64).astype(np.float32)
    mapa = np.clip(mapa * (0.35 + 0.65 * (papel_sub / (p_med + 1e-5))), 0.0, 1.0)

    # Tinta litográfica (rápida en 2000/1600 px)
    escala_t = max(0.35, s * 0.55)
    dy_i, dx_i = campo_desplazamiento(mh, mw, escala_px=escala_t, semilla=1953, amp_fino=0.26, amp_medio=0.38)
    dens = mapa_densidad_tinta(mh, mw, papel_sub, escala_px=escala_t, semilla=1954, fuerza_fibra=0.11)

    # Etiquetas primero para máscara de despeje
    et_im = Image.new("L", (mw, mh), 0)
    et_ag = Image.new("L", (mw, mh), 0)
    et_st = Image.new("L", (mw, mh), 0)
    de, da, ds = ImageDraw.Draw(et_im), ImageDraw.Draw(et_ag), ImageDraw.Draw(et_st)
    f_pico = cargar_fuente("OldStandard-Bold.ttf", 14.0 * s)
    f_ele = cargar_fuente("OldStandard-Italic.ttf", 11.5 * s)
    f_ciudad = cargar_fuente("OldStandard-Bold.ttf", (15.5 if ic.get("es_archipielago") else 14.0) * s)
    f_pueblo = cargar_fuente("OldStandard-Regular.ttf", 12.6 * s)
    f_isla_m = cargar_fuente("OldStandard-Bold.ttf" if ic.get("es_archipielago") else "OldStandard-Italic.ttf", (13.0 if ic.get("es_archipielago") else 12.4) * s)
    f_agua = cargar_fuente("Cormorant-Italic-600.ttf", 14.8 * s)
    f_cabo = cargar_fuente("OldStandard-Regular.ttf", 11.4 * s)
    f_mar = cargar_fuente("Cormorant-Italic-600.ttf", 20.0 * s)

    for et in ic["etiquetas"]:
        px = (et["lon"] - lon0) / dlon * mw
        py = (ym1 - float(merc(et["lat"]))) / dy_m * mh
        tx, ty = px + et.get("dx", 0) * s, py + et.get("dy", 0) * s
        tipo = et["tipo"]
        if tipo == "pico":
            r = 3.2 * s
            de.polygon([(px, py - r), (px - r * 0.9, py + r * 0.7), (px + r * 0.9, py + r * 0.7)], fill=255)
            de.text((tx, ty), et["texto"], font=f_pico, fill=255, anchor="mm")
            ds.text((tx, ty), et["texto"], font=f_pico, fill=255, anchor="mm")
            if et.get("ele"):
                de.text((tx, ty + 13.0 * s), et["ele"], font=f_ele, fill=255, anchor="mm")
                ds.text((tx, ty + 13.0 * s), et["ele"], font=f_ele, fill=255, anchor="mm")
        elif tipo == "ciudad":
            if not ic.get("es_archipielago"):
                r1, r2 = 3.6 * s, 1.6 * s
                de.ellipse([px - r1, py - r1, px + r1, py + r1], outline=255, width=max(1, int(round(1.0 * s))))
                de.ellipse([px - r2, py - r2, px + r2, py + r2], fill=255)
            de.text((tx, ty), et["texto"], font=f_ciudad, fill=255, anchor="mm")
            ds.text((tx, ty), et["texto"], font=f_ciudad, fill=255, anchor="mm")
        elif tipo == "pueblo":
            r1 = 2.2 * s
            de.ellipse([px - r1, py - r1, px + r1, py + r1], fill=255)
            de.text((tx, ty), et["texto"], font=f_pueblo, fill=255, anchor="mm")
            ds.text((tx, ty), et["texto"], font=f_pueblo, fill=255, anchor="mm")
        elif tipo == "isla_menor":
            de.text((tx, ty), et["texto"], font=f_isla_m, fill=255, anchor="mm")
            ds.text((tx, ty), et["texto"], font=f_isla_m, fill=255, anchor="mm")
        elif tipo == "lugar":
            de.text((tx, ty), et["texto"], font=f_ele, fill=255, anchor="mm")
            ds.text((tx, ty), et["texto"], font=f_ele, fill=255, anchor="mm")
        elif tipo == "cabo":
            de.text((tx, ty), et["texto"], font=f_cabo, fill=255, anchor="mm")
            ds.text((tx, ty), et["texto"], font=f_cabo, fill=255, anchor="mm")
        elif tipo == "agua":
            da.text((tx, ty), et["texto"], font=f_agua, fill=255, anchor="mm")
        elif tipo == "mar":
            texto_espaciado(da, (tx, ty), et["texto"], f_mar, 255, tracking=4.5 * s, anchor="mm")

    et_t_a = np.asarray(et_im, np.float32) / 255.0
    et_a_a = np.asarray(et_ag, np.float32) / 255.0
    et_st_a = np.asarray(et_st, np.float32) / 255.0
    despeje = np.clip(ndi.gaussian_filter(np.maximum(et_t_a, et_a_a), sigma=max(2.0, 4.0 * s)) * 2.8, 0.0, 0.90)
    despeje_costa = np.clip(ndi.gaussian_filter(et_st_a, sigma=max(1.2, 2.2 * s)) * 3.4, 0.0, 0.92)

    # Retícula (+ Ecuador punteado en el mapa del archipiélago)
    paso = ic["graticula_min"] / 60.0

    def draw_grid(ax):
        lv = math.ceil(lon0 / paso) * paso
        while lv < lon1 - 1e-6:
            px = (lv - lon0) / dlon * mw
            ax.plot([px, px], [0, mh], color="black", lw=0.40 * s)
            lv += paso
        av = math.ceil(lat0 / paso) * paso
        while av < lat1 - 1e-6:
            py = (ym1 - float(merc(av))) / dy_m * mh
            if ic.get("es_archipielago") and abs(av) < 1e-4:
                ax.plot([0, mw], [py, py], color="black", lw=0.85 * s, linestyle=(0, (6, 4)))
            else:
                ax.plot([0, mw], [py, py], color="black", lw=0.40 * s)
            av += paso

    grid_ink = aplicar_efecto_tinta_mascara(render_capa_lineas(mw, mh, draw_grid), dy_i * 0.3, dx_i * 0.3, dens, escala_t, sangrado=0.45, fuerza_bleed=0.20) * (1.0 - despeje * 0.90)
    mapa = multiplicar_tinta(mapa, grid_ink, c01(pal["grid"]), opacidad=0.34)

    # Curvas de nivel
    z_sc = ndi.gaussian_filter(z_map, sigma=max(1.2, mw / 520.0))
    segs_min, segs_maj = [], []
    for niv in np.arange(ic["curva_menor"], float(z_sc.max()), ic["curva_menor"]):
        dst = segs_maj if int(round(niv)) % ic["curva_maestra"] == 0 else segs_min
        for c in measure.find_contours(z_sc, float(niv)):
            if len(c) >= 6:
                dst.append(np.column_stack([c[:, 1], c[:, 0]]))

    cmin_ink = aplicar_efecto_tinta_mascara(render_capa_lineas(mw, mh, lambda ax: ax.add_collection(LineCollection(segs_min, colors=["black"], linewidths=0.36 * s)) if segs_min else None), dy_i * 0.8, dx_i * 0.8, dens, escala_t, sangrado=0.55, fuerza_bleed=0.24) * (1.0 - despeje)
    cmaj_ink = aplicar_efecto_tinta_mascara(render_capa_lineas(mw, mh, lambda ax: ax.add_collection(LineCollection(segs_maj, colors=["black"], linewidths=0.68 * s)) if segs_maj else None), dy_i * 0.8, dx_i * 0.8, dens, escala_t, sangrado=0.58, fuerza_bleed=0.25) * (1.0 - despeje * 0.88)
    mapa = multiplicar_tinta(mapa, cmin_ink, c01(pal["curva_min"]), opacidad=0.42)
    mapa = multiplicar_tinta(mapa, cmaj_ink, c01(pal["curva_maj"]), opacidad=0.68)

    # Vías OSM en hojas individuales
    if osm is not None and not ic.get("es_archipielago"):
        vias = {"principal": [], "secundaria": []}
        for e in osm["elements"]:
            if e["type"] != "way":
                continue
            hw = e.get("tags", {}).get("highway", "")
            cat = "principal" if hw in ("primary", "secondary") else ("secundaria" if hw in ("tertiary", "unclassified", "residential") else None)
            if not cat:
                continue
            pts, inside = [], False
            for nid in e.get("nodes", []):
                nd = nodes.get(nid)
                if not nd:
                    continue
                x = (nd["lon"] - lon0) / dlon * mw
                y = (ym1 - float(merc(nd["lat"]))) / dy_m * mh
                pts.append((x, y))
                if -20 <= x <= mw + 20 and -20 <= y <= mh + 20:
                    inside = True
            if inside and len(pts) >= 2:
                vias[cat].append(np.array(pts, np.float32))
        if vias["secundaria"]:
            vs_ink = aplicar_efecto_tinta_mascara(render_capa_lineas(mw, mh, lambda ax: ax.add_collection(LineCollection(vias["secundaria"], colors=["black"], linewidths=0.38 * s))), dy_i * 0.6, dx_i * 0.6, dens, escala_t, sangrado=0.50, fuerza_bleed=0.22) * (1.0 - despeje * 0.88)
            mapa = multiplicar_tinta(mapa, vs_ink, c01(pal["via_sec"]), opacidad=0.50)
        if vias["principal"]:
            vp_o = render_capa_lineas(mw, mh, lambda ax: ax.add_collection(LineCollection(vias["principal"], colors=["black"], linewidths=1.15 * s, capstyle="round", joinstyle="round")))
            vp_i = render_capa_lineas(mw, mh, lambda ax: ax.add_collection(LineCollection(vias["principal"], colors=["black"], linewidths=0.44 * s, capstyle="round", joinstyle="round")))
            vp_ink = aplicar_efecto_tinta_mascara(np.clip(vp_o - 0.84 * vp_i, 0.0, 1.0), dy_i * 0.6, dx_i * 0.6, dens, escala_t, sangrado=0.55, fuerza_bleed=0.24) * (1.0 - despeje * 0.80)
            mapa = multiplicar_tinta(mapa, vp_i * 0.16, c01(pal["via_fill"]), opacidad=1.0)
            mapa = multiplicar_tinta(mapa, vp_ink, c01(pal["via_prin"]), opacidad=0.82)

    # Costa + waterlining grabado
    t_sm = ndi.gaussian_filter(tierra.astype(np.float32), sigma=0.9)
    costas = [np.column_stack([c[:, 1], c[:, 0]]) for c in measure.find_contours(t_sm, 0.48) if len(c) >= 4]
    costa_ink = aplicar_efecto_tinta_mascara(render_capa_lineas(mw, mh, lambda ax: ax.add_collection(LineCollection(costas, colors=["black"], linewidths=0.82 * s)) if costas else None), dy_i * 0.6, dx_i * 0.6, dens, escala_t, sangrado=0.62, fuerza_bleed=0.26, nucleo_sigma=0.36) * (1.0 - despeje_costa)
    mapa = multiplicar_tinta(mapa, costa_ink, c01(pal["tinta"]), opacidad=0.86)

    wl_dists = [(4.0 * s, 0.25), (9.0 * s, 0.14), (15.0 * s, 0.08)] if not ic.get("es_archipielago") else [(3.2 * s, 0.22), (7.5 * s, 0.12)]
    for d_px, op_w in wl_dists:
        wl = np.exp(-(((dist_mar - d_px) / max(0.7, 0.75 * s)) ** 2)) * (~tierra)
        mapa = multiplicar_tinta(mapa, wl * (1.0 - despeje * 0.85), c01(pal["agua_lin"]), opacidad=op_w)

    # En la hoja del Archipiélago, recuadros finos punteados indicando las 4 hojas (Sheets I–IV)
    if ic.get("es_archipielago") and indice_meta is not None:
        cfg_all = indice_meta
        def draw_boxes(ax):
            for key, rom in [("santa_cruz", "I"), ("san_cristobal", "II"), ("floreana", "III"), ("santiago", "IV")]:
                sub = cfg_all["islas"][key]
                slon0, slon1 = sub["lon_min"], sub["lon_max"]
                symc = float(merc(sub["lat_centro"]))
                sdy = (slon1 - slon0) * (mh / mw)
                sym0, sym1 = symc - sdy / 2.0, symc + sdy / 2.0
                bx0 = (slon0 - lon0) / dlon * mw
                bx1 = (slon1 - lon0) / dlon * mw
                by0 = (ym1 - sym1) / dy_m * mh
                by1 = (ym1 - sym0) / dy_m * mh
                ax.plot([bx0, bx1, bx1, bx0, bx0], [by0, by0, by1, by1, by0], color="black", lw=0.65 * s, linestyle=(0, (3, 3)))
        box_a = render_capa_lineas(mw, mh, draw_boxes)
        mapa = multiplicar_tinta(mapa, box_a, c01(pal["via_prin"]), opacidad=0.45)

    # Tipografía
    et_t_ink = aplicar_efecto_tinta_mascara(et_t_a, dy_i * 0.35, dx_i * 0.35, dens, escala_t, sangrado=0.60, fuerza_bleed=0.26, ganancia=1.06, nucleo_sigma=0.36, mod_densidad=0.55)
    et_a_ink = aplicar_efecto_tinta_mascara(et_a_a, dy_i * 0.38, dx_i * 0.38, dens, escala_t, sangrado=0.62, fuerza_bleed=0.28, ganancia=1.05, nucleo_sigma=0.38, mod_densidad=0.60)
    mapa = multiplicar_tinta(mapa, et_t_ink, c01(pal["tinta"]), opacidad=0.92)
    mapa = multiplicar_tinta(mapa, et_a_ink, c01(pal["tinta_agua"]), opacidad=0.86)

    tinta_prot = np.clip(np.maximum.reduce([et_t_ink * 0.90, et_a_ink * 0.85, costa_ink * 0.65, cmaj_ink * 0.45]), 0.0, 1.0)

    # Luz: real Blender Cycles si se entrega, o hillshade rápido para boceto de encuadre
    if sol_render is not None and cie_render is not None:
        sol_r = np.asarray(Image.fromarray(sol_render).resize((mw, mh), Image.BILINEAR), np.float32)
        cie_r = np.asarray(Image.fromarray(cie_render).resize((mw, mh), Image.BILINEAR), np.float32)
        preset = componer.PRESETS["reinhard"]
        ps = preset["cielo_peso"]
        L = (1.0 - ps) * (sol_r / max(stats["med_sol"], 1e-6)) + ps * (cie_r / max(stats["med_cie"], 1e-6))
        p5, p50, p95 = stats["p5"], stats["p50"], stats["p95"]
        o5, o50, o95 = preset["tono"]
        T_t = np.where(L < p50, o5 + (L - p5) * (o50 - o5) / max(p50 - p5, 1e-4), o50 + (L - p50) * (o95 - o50) / max(p95 - p50, 1e-4))
        T_m = 1.0 - (1.0 - np.clip(L / max(stats["med_mar"], 1e-6), 0.0, 1.0)) * preset["sombra_mar"]
        wt = np.clip(ndi.gaussian_filter(tierra.astype(np.float32), 2.0) * 1.5, 0.0, 1.0)
        T = wt * T_t + (1.0 - wt) * T_m
        mapa_lit = aplicar_luz_paleta(mapa, T, tinta_prot, pal["sombra_tinte"])
    else:
        # Hillshade rápido noroeste (315°, alt 26°) + sombra ambiental suave para boceto de encuadre
        dx_m = m_ancho / mw
        zf = ndi.gaussian_filter(z_map, sigma=max(0.8, 0.08 * px_por_km)) * ic["exag"]
        gy_h, gx_h = np.gradient(zf, dx_m)
        az, alt = math.radians(315.0), math.radians(26.0)
        sx, sy, sz = math.sin(az) * math.cos(alt), -math.cos(az) * math.cos(alt), math.sin(alt)
        nx, ny, nz = -gx_h, -gy_h, np.ones_like(gx_h)
        nrm = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-6
        hs = np.clip((nx * sx + ny * sy + nz * sz) / nrm, 0.0, 1.0)
        # Normalización tipo Reinhard
        vt = hs[tierra]
        p5, p50, p95 = np.percentile(vt, [5, 50, 95]) if vt.size > 100 else (0.15, 0.45, 0.85)
        T_t = np.where(hs < p50, 0.46 + (hs - p5) * (0.98 - 0.46) / max(p50 - p5, 1e-4), 0.98 + (hs - p50) * (1.16 - 0.98) / max(p95 - p50, 1e-4))
        T_t = np.clip(T_t, 0.38, 1.20)
        T = np.where(tierra, T_t, 1.0)
        mapa_lit = aplicar_luz_paleta(mapa, T, tinta_prot, pal["sombra_tinte"])

    hoja_arr[y0:y0 + mh, x0:x0 + mw] = mapa_lit
    hoja = Image.fromarray(np.round(np.clip(hoja_arr, 0.0, 1.0) * 255.0).astype(np.uint8), "RGB")

    # Collar y marco en INGLÉS
    d = ImageDraw.Draw(hoja, "RGBA")
    tinta = (*pal["tinta"], 255)
    tinta_s = (*pal["tinta_suave"], 240)
    tinta_r = (*pal["tinta_suave"], 230)
    papel_c = (*pal["papel"], 255)

    bw = max(4, int(round(5.5 * s)))
    gap = max(2, int(round(3.0 * s)))
    d.rectangle([x0 - bw, y0 - bw, x0 + mw + bw, y0], fill=papel_c)
    d.rectangle([x0 - bw, y0 + mh, x0 + mw + bw, y0 + mh + bw], fill=papel_c)
    d.rectangle([x0 - bw, y0, x0, y0 + mh], fill=papel_c)
    d.rectangle([x0 + mw, y0, x0 + mw + bw, y0 + mh], fill=papel_c)

    paso_b = (10.0 / 60.0) if ic.get("es_archipielago") else (1.0 / 60.0)
    for k in range(int(math.floor(lon0 / paso_b)), int(math.ceil(lon1 / paso_b))):
        a, b = max(lon0, k * paso_b), min(lon1, (k + 1) * paso_b)
        if b > a and k % 2 == 0:
            xa, xb = x0 + (a - lon0) / dlon * mw, x0 + (b - lon0) / dlon * mw
            d.rectangle([xa, y0 - bw, xb, y0], fill=tinta_r)
            d.rectangle([xa, y0 + mh, xb, y0 + mh + bw], fill=tinta_r)
    for k in range(int(math.floor(lat0 / paso_b)), int(math.ceil(lat1 / paso_b))):
        a, b = max(lat0, k * paso_b), min(lat1, (k + 1) * paso_b)
        if b > a and k % 2 == 0:
            ya, yb = y0 + (ym1 - float(merc(b))) / dy_m * mh, y0 + (ym1 - float(merc(a))) / dy_m * mh
            d.rectangle([x0 - bw, ya, x0, yb], fill=tinta_r)
            d.rectangle([x0 + mw, ya, x0 + mw + bw, yb], fill=tinta_r)
    for cx0, cy0 in [(x0 - bw, y0 - bw), (x0 + mw, y0 - bw), (x0 - bw, y0 + mh), (x0 + mw, y0 + mh)]:
        d.rectangle([cx0, cy0, cx0 + bw, cy0 + bw], fill=tinta_r)
    d.rectangle([x0, y0, x0 + mw, y0 + mh], outline=tinta, width=max(1, int(round(1.0 * s))))
    d.rectangle([x0 - bw, y0 - bw, x0 + mw + bw, y0 + mh + bw], outline=tinta, width=max(2, int(round(1.8 * s))))
    d.rectangle([x0 - bw - gap, y0 - bw - gap, x0 + mw + bw + gap, y0 + mh + bw + gap], outline=tinta_s, width=max(1, int(round(0.75 * s))))

    # Coordenadas
    f_coord = cargar_fuente("OldStandard-Regular.ttf", 11.2 * s)
    pad_c = bw + gap + int(round(9.5 * s))
    lv = math.ceil(lon0 / paso) * paso
    while lv < lon1 - 1e-6:
        px = x0 + (lv - lon0) / dlon * mw
        lbl = fmt_coord(lv, "E", "W")
        d.text((px, y0 - pad_c), lbl, font=f_coord, fill=tinta_s, anchor="mb")
        d.text((px, y0 + mh + pad_c), lbl, font=f_coord, fill=tinta_s, anchor="mt")
        lv += paso
    av = math.ceil(lat0 / paso) * paso
    while av < lat1 - 1e-6:
        py = y0 + (ym1 - float(merc(av))) / dy_m * mh
        lbl = "0°00′" if abs(av) < 1e-4 else fmt_coord(av, "N", "S")
        d.text((x0 - pad_c, py), lbl, font=f_coord, fill=tinta_s, anchor="rm")
        d.text((x0 + mw + pad_c, py), lbl, font=f_coord, fill=tinta_s, anchor="lm")
        av += paso

    # Cabecera en INGLÉS
    lx, rx, cx = x0 - bw - gap, x0 + mw + bw + gap, W / 2.0
    f_ser = cargar_fuente("Jost-500-Medium.ttf", 12.2 * s)
    f_sub = cargar_fuente("Jost-400-Book.ttf", 10.6 * s)
    f_tit = cargar_fuente("OldStandard-Bold.ttf", (29.0 if ic.get("es_archipielago") else 32.5) * s)
    f_hist = cargar_fuente("CormorantGaramond-Medium.ttf", 14.2 * s)

    y_top = int(round(H * 0.028))
    texto_espaciado(d, (lx, y_top), "GALAPAGOS ARCHIPELAGO · ECUADOR", f_ser, tinta, tracking=1.6 * s, anchor="lt")
    d.text((lx, y_top + 17 * s), "TOPOGRAPHIC QUADRANGLE SERIES · SHADED RELIEF", font=f_sub, fill=tinta_s, anchor="lt")
    texto_espaciado(d, (rx, y_top), ic["hoja"], f_ser, tinta, tracking=1.5 * s, anchor="rt")
    d.text((rx, y_top + 17 * s), f"SCALE {ic['escala_a2']}  ·  {ic['centro_texto']}", font=f_sub, fill=tinta_s, anchor="rt")

    y_tit = int(round(H * 0.055))
    texto_espaciado(d, (cx, y_tit), ic["titulo"], f_tit, tinta, tracking=3.2 * s, anchor="mm")
    texto_espaciado(d, (cx, y_tit + 25 * s), f"—  {ic['subtitulo']}  —", f_hist, tinta_s, tracking=2.2 * s, anchor="mm")

    # Pie en INGLÉS: mapa índice + barras de escala + atribución + emblema Art Galápagos
    y_pie_top = y0 + mh + bw + gap + int(round(28 * s))
    y_pie_bot = H - int(round(H * 0.020))
    pie_h = y_pie_bot - y_pie_top
    yc_pie = (y_pie_top + y_pie_bot) / 2.0

    # Barra de escala en km y NM
    km_total = 50 if ic.get("es_archipielago") else (5 if dlon < 0.36 else 10)
    km_pasos = 5
    bar_w_km = km_total * px_por_km
    bh = max(4, int(round(4.8 * s)))
    y_b1 = y_pie_top + int(round(pie_h * 0.14))
    bx1 = cx - bar_w_km / 2.0
    f_esc = cargar_fuente("OldStandard-Regular.ttf", 10.4 * s)
    f_et = cargar_fuente("Jost-500-Medium.ttf", 9.4 * s)
    texto_espaciado(d, (cx, y_b1 - 11 * s), "GRAPHIC SCALE", f_et, tinta, tracking=1.6 * s, anchor="mb")
    for i in range(km_pasos):
        xa, xb = bx1 + i * (bar_w_km / km_pasos), bx1 + (i + 1) * (bar_w_km / km_pasos)
        d.rectangle([xa, y_b1, xb, y_b1 + bh], fill=(tinta if i % 2 == 0 else papel_c), outline=tinta, width=max(1, int(round(0.75 * s))))
    for val in [0, km_total // 2, km_total]:
        vx = bx1 + (val / float(km_total)) * bar_w_km
        d.text((vx, y_b1 + bh + 4 * s), f"{val}{' km' if val == km_total else ''}", font=f_esc, fill=tinta_s, anchor="mt")

    mn_total = 30 if ic.get("es_archipielago") else (3 if km_total == 5 else 6)
    bar_w_mn = mn_total * 1.852 * px_por_km
    y_b2 = y_b1 + bh + int(round(21 * s))
    bx2 = cx - bar_w_mn / 2.0
    for i in range(mn_total if mn_total <= 6 else 6):
        nseg = mn_total if mn_total <= 6 else 6
        xa, xb = bx2 + i * (bar_w_mn / nseg), bx2 + (i + 1) * (bar_w_mn / nseg)
        d.rectangle([xa, y_b2, xb, y_b2 + bh], fill=(tinta_s if i % 2 == 0 else papel_c), outline=tinta_s, width=max(1, int(round(0.75 * s))))
    for val in [0, mn_total // 2, mn_total]:
        vx = bx2 + (val / float(mn_total)) * bar_w_mn
        d.text((vx, y_b2 + bh + 4 * s), f"{val}{' NM' if val == mn_total else ''}", font=f_esc, fill=tinta_s, anchor="mt")

    f_leg = cargar_fuente("CormorantGaramond-Medium.ttf", 10.4 * s)
    y_leg = y_b2 + bh + int(round(19 * s))
    d.text((cx, y_leg), f"Contemporary vintage-style cartographic drawing · Contour interval {ic['curva_menor']} m (index {ic['curva_maestra']} m)", font=f_leg, fill=tinta_s, anchor="mt")
    d.text((cx, y_leg + 14 * s), "Elevations in meters · Mercator Projection (WGS 84) · Relief: Copernicus DEM GLO-30 (EU / ESA)", font=f_leg, fill=tinta_s, anchor="mt")
    d.text((cx, y_leg + 28 * s), "Base data: © OpenStreetMap contributors (ODbL) · Archival paper & soundings: Admiralty Chart 1375 (1953, PD)", font=f_leg, fill=tinta_s, anchor="mt")

    # Mini mapa índice a la izquierda (en las 4 islas)
    if not ic.get("es_archipielago") and indice_arch is not None:
        idx_h = int(round(pie_h * 0.72))
        idx_w = int(round(idx_h * (indice_arch.shape[1] / indice_arch.shape[0])))
        ix0, iy0 = lx, int(round(yc_pie - idx_h * 0.56))
        mask_im = Image.fromarray((indice_arch * 255).astype(np.uint8), "L").resize((idx_w, idx_h), Image.BILINEAR)
        m_a = np.asarray(mask_im, np.float32) / 255.0
        idx_rgb = np.zeros((idx_h, idx_w, 3), np.float32)
        idx_rgb[:] = c01(pal["mar"]) * (1.0 - m_a[..., None]) + c01(pal["tierra_1"]) * 0.72 * m_a[..., None]
        hoja.paste(Image.fromarray(np.round(idx_rgb * 255).astype(np.uint8), "RGB"), (ix0, iy0))
        d.rectangle([ix0, iy0, ix0 + idx_w, iy0 + idx_h], outline=tinta_s, width=max(1, int(round(0.9 * s))))
        rx0 = ix0 + (lon0 - (-91.85)) / (-89.10 - (-91.85)) * idx_w
        rx1 = ix0 + (lon1 - (-91.85)) / (-89.10 - (-91.85)) * idx_w
        ry0 = iy0 + (0.70 - ym1) / (0.70 - (-1.55)) * idx_h
        ry1 = iy0 + (0.70 - ym0) / (0.70 - (-1.55)) * idx_h
        d.rectangle([rx0, ry0, rx1, ry1], outline=(165, 58, 38, 255), width=max(2, int(round(1.6 * s))))
        d.text((ix0 + idx_w / 2.0, iy0 + idx_h + 6 * s), "LOCATION IN ARCHIPELAGO", font=cargar_fuente("Jost-400-Book.ttf", 8.6 * s), fill=tinta_s, anchor="mt")
    elif ic.get("es_archipielago"):
        d.text((lx, yc_pie - 8 * s), "KEY TO QUADRANGLE SHEETS", font=cargar_fuente("Jost-500-Medium.ttf", 9.6 * s), fill=tinta, anchor="lm")
        d.text((lx, yc_pie + 10 * s), "I. Santa Cruz · II. San Cristobal", font=cargar_fuente("CormorantGaramond-Medium.ttf", 11.4 * s), fill=tinta_s, anchor="lm")
        d.text((lx, yc_pie + 25 * s), "III. Floreana · IV. Santiago", font=cargar_fuente("CormorantGaramond-Medium.ttf", 11.4 * s), fill=tinta_s, anchor="lm")

    # Emblema Art Galápagos a la derecha
    emb_sz = int(round(pie_h * 0.72))
    emb = rasterizar_emblema(emb_sz, tinta=pal["tinta"])
    hoja.paste(emb, (rx - emb_sz, int(round(yc_pie - emb_sz * 0.56))), emb)
    return hoja


def muestrear_dem_archipielago(lon0, lon1, ym0, ym1, w, h):
    """Lee un recorte liviano del DEM Copernicus directo desde los GeoTIFF locales (con padding océano=0)."""
    lat0, lat1 = float(inv_merc(ym0)), float(inv_merc(ym1))
    ys_merc = np.linspace(ym1, ym0, h)
    lats = inv_merc(ys_merc)
    lons = np.linspace(lon0, lon1, w)
    out = np.zeros((h, w), np.float32)

    for tif in sorted(DEM_SRC.glob("*.tif")):
        with rasterio.open(tif) as ds:
            b = ds.bounds
            if b.right < lon0 or b.left > lon1 or b.top < lat0 or b.bottom > lat1:
                continue
            r_mask = (lats >= b.bottom) & (lats <= b.top)
            c_mask = (lons >= b.left) & (lons <= b.right)
            if not (r_mask.any() and c_mask.any()):
                continue
            ri = np.where(r_mask)[0]
            ci = np.where(c_mask)[0]
            win = from_bounds(max(lon0, b.left), max(lat0, b.bottom), min(lon1, b.right), min(lat1, b.top), ds.transform)
            arr = ds.read(1, window=win, out_shape=(len(ri), len(ci)), resampling=rasterio.enums.Resampling.bilinear).astype(np.float32)
            arr = np.where(np.isfinite(arr) & (arr > -100), arr, 0.0)
            out[np.ix_(ri, ci)] = np.maximum(out[np.ix_(ri, ci)], arr)
    return out


def main():
    cfg_en = json.loads((BASE / "islas_en.json").read_text(encoding="utf-8"))
    osm = json.loads(OSM_PATH.read_text(encoding="utf-8"))
    nodes = {e["id"]: e for e in osm["elements"] if e["type"] == "node"}
    indice_arch = np.load(DEM_DIR / "archipielago_indice.npy")

    # -------------------------------------------------------------------------
    # 1. PRUEBA DE 3 PALETAS EN PUERTO AYORA 100 % (reutiliza Cycles real)
    # -------------------------------------------------------------------------
    lay = json.loads((RENDER_DIR / "santa_cruz_layout_7016.json").read_text(encoding="utf-8"))
    meta_sc = json.loads((DEM_DIR / "santa_cruz_meta.json").read_text(encoding="utf-8"))
    z_sc_pad = np.load(DEM_DIR / "santa_cruz_dem.npy")
    stats_sc = json.loads((RENDER_DIR / "santa_cruz_stats_reinhard.json").read_text(encoding="utf-8"))
    sol_crop = np.asarray(Image.open(RENDER_DIR / "santa_cruz_recorte-100-tinta-fina_sol.png"), np.float32)
    cie_crop = np.asarray(Image.open(RENDER_DIR / "santa_cruz_recorte-100-tinta-fina_cielo.png"), np.float32)

    crops = {}
    for pk in ["botanical", "terracotta_slate", "sepia_ivory"]:
        crops[pk] = construir_recorte_puerto_ayora(pk, osm, nodes, cfg_en, lay, meta_sc, z_sc_pad, stats_sc, sol_crop, cie_crop)

    # Tira 3 paneles lado a lado centrados en Puerto Ayora + Bahía Academy (640 x 880 cada uno)
    pw, ph_c = 640, 880
    box = (450, 90, 450 + pw, 90 + ph_c)
    strip = Image.new("RGB", (pw * 3 + 48, ph_c + 70), (236, 232, 224))
    ds = ImageDraw.Draw(strip)
    ft = cargar_fuente("Jost-500-Medium.ttf", 20)
    for idx, pk in enumerate(["botanical", "terracotta_slate", "sepia_ivory"]):
        x = 12 + idx * (pw + 12)
        strip.paste(crops[pk].crop(box), (x, 58))
        ds.text((x + pw / 2.0, 30), PALETAS[pk]["nombre"], font=ft, fill=(60, 54, 46), anchor="mm")
    p_strip = ENTREGA / "avances" / "prueba-paletas-puerto-ayora-100-en.png"
    strip.save(p_strip)
    print("Guardada tira 100 % paletas:", p_strip)

    # -------------------------------------------------------------------------
    # 2. PRUEBA DE 3 PALETAS EN HOJA ENTERA SANTA CRUZ (reutiliza Cycles real 2000 px)
    # -------------------------------------------------------------------------
    sol_2k = np.asarray(Image.open(RENDER_DIR / "santa_cruz_2000_sol.png"), np.float32)
    cie_2k = np.asarray(Image.open(RENDER_DIR / "santa_cruz_2000_cielo.png"), np.float32)
    m = meta_sc["margen_dem"]
    f0, f1 = m / (1.0 + 2.0 * m), (1.0 + m) / (1.0 + 2.0 * m)
    z_sc_in = z_sc_pad[int(round(z_sc_pad.shape[0] * f0)):int(round(z_sc_pad.shape[0] * f1)),
                       int(round(z_sc_pad.shape[1] * f0)):int(round(z_sc_pad.shape[1] * f1))]

    hojas_pal = {}
    for pk in ["botanical", "terracotta_slate", "sepia_ivory"]:
        hojas_pal[pk] = dibujar_hoja_completa_en(
            cfg_en["islas"]["santa_cruz"], pk, z_sc_in,
            meta_sc["lon_min"], meta_sc["lon_max"], meta_sc["y_min"], meta_sc["y_max"],
            H=1200, sol_render=sol_2k, cie_render=cie_2k, stats=stats_sc,
            usar_1953=HIST_DIR / "santa_cruz_1953.png", osm=osm, nodes=nodes, indice_arch=indice_arch,
        )

    hw, hh = hojas_pal["botanical"].size
    panel_pal = Image.new("RGB", (hw * 3 + 96, hh + 120), (222, 217, 208))
    dp = ImageDraw.Draw(panel_pal)
    f_hdr = cargar_fuente("Jost-500-Medium.ttf", 22)
    for idx, pk in enumerate(["botanical", "terracotta_slate", "sepia_ivory"]):
        x = 24 + idx * (hw + 24)
        # Sombra sutil de hoja sobre pared
        dp.rectangle([x + 6, 76 + 6, x + hw + 6, 76 + hh + 6], fill=(185, 180, 172))
        panel_pal.paste(hojas_pal[pk], (x, 76))
        dp.text((x + hw / 2.0, 42), PALETAS[pk]["nombre"], font=f_hdr, fill=(56, 50, 44), anchor="mm")
    panel_pal = panel_pal.resize((2000, int(round(2000 * panel_pal.size[1] / panel_pal.size[0]))), Image.LANCZOS)
    p_hojas = ENTREGA / "avances" / "prueba-paletas-hoja-en.png"
    panel_pal.save(p_hojas)
    print("Guardada comparativa 3 hojas paletas:", p_hojas)

    # -------------------------------------------------------------------------
    # 3. SUITE DE 5 PÓSTERS EN INGLÉS (ARCHIPIÉLAGO + 4 ISLAS MÁS LEJOS)
    # -------------------------------------------------------------------------
    # Aspecto interior de ventana mapa: 0.7559
    asp_map = (0.70710678 * (1.0 - 2 * 0.082)) / (1.0 - 0.098 - 0.120)
    hojas_suite = {}
    for key in ["archipielago", "santa_cruz", "san_cristobal", "floreana", "santiago"]:
        ic = cfg_en["islas"][key]
        lon0, lon1 = ic["lon_min"], ic["lon_max"]
        ymc = float(merc(ic["lat_centro"]))
        dy = (lon1 - lon0) / asp_map
        ym0, ym1 = ymc - dy / 2.0, ymc + dy / 2.0
        # Muestreo ligero directo del Copernicus DEM para el nuevo encuadre más abierto
        z_nuevo = muestrear_dem_archipielago(lon0, lon1, ym0, ym1, 700, int(round(700 / asp_map)))
        H_sh = 1100 if key == "archipielago" else 820
        hojas_suite[key] = dibujar_hoja_completa_en(
            ic, "botanical", z_nuevo, lon0, lon1, ym0, ym1,
            H=H_sh, sol_render=None, cie_render=None, stats=None,
            usar_1953=None, osm=(osm if key != "archipielago" else None), nodes=nodes,
            indice_arch=indice_arch, indice_meta=(cfg_en if key == "archipielago" else None),
        )

    # Composición de pared (2000 px de ancho):
    # Arriba: Archipiélago grande a la izquierda (A1) + cuadrícula 2x2 de las 4 islas a la derecha (cuatro A3 -> misma altura!)
    # Abajo: Las 5 hojas del mismo tamaño en fila horizontal con el Archipiélago al centro
    W_gal = 2000
    bg_wall = (226, 222, 214)
    # Bloque superior: 2x2 de islas con altura cada una = 460 -> total 2*460 + 24 = 944 px; Archipiélago = 944 px alto!
    h_small = 460
    w_small = int(round(h_small * 0.70710678))
    gap_g = 24
    h_big = h_small * 2 + gap_g
    w_big = int(round(h_big * 0.70710678))
    tot_top_w = w_big + 48 + w_small * 2 + gap_g
    ox_top = (W_gal - tot_top_w) // 2

    # Bloque inferior: 5 hojas iguales en fila
    w_row = 344
    h_row = int(round(w_row / 0.70710678))
    tot_bot_w = 5 * w_row + 4 * 22
    ox_bot = (W_gal - tot_bot_w) // 2

    H_gal = 95 + h_big + 100 + h_row + 65
    gal = Image.new("RGB", (W_gal, H_gal), bg_wall)
    dg = ImageDraw.Draw(gal)
    f_sec = cargar_fuente("Jost-500-Medium.ttf", 22)
    f_note = cargar_fuente("CormorantGaramond-Medium.ttf", 19)

    def pegar_con_marco(im, x, y, w, h):
        r = im.resize((w, h), Image.LANCZOS)
        dg.rectangle([x + 6, y + 6, x + w + 6, y + h + 6], fill=(188, 183, 174))
        dg.rectangle([x - 4, y - 4, x + w + 4, y + h + 4], fill=(48, 44, 40))
        gal.paste(r, (x, y))

    dg.text((W_gal / 2.0, 38), "5-POSTER WALL SUITE (ENGLISH · ZOOMED-OUT FRAMING) — OPTION 1: ARCHIPELAGO (A1/A0) + 2×2 ISLANDS (A3/A2)", font=f_sec, fill=(56, 50, 44), anchor="mm")
    dg.text((W_gal / 2.0, 66), "Framing & composition preview (final masters will render with Blender Cycles 3D relief)", font=f_note, fill=(96, 88, 78), anchor="mm")

    y_t = 96
    pegar_con_marco(hojas_suite["archipielago"], ox_top, y_t, w_big, h_big)
    grid_keys = [["santa_cruz", "san_cristobal"], ["floreana", "santiago"]]
    for r_i in range(2):
        for c_i in range(2):
            kx = ox_top + w_big + 48 + c_i * (w_small + gap_g)
            ky = y_t + r_i * (h_small + gap_g)
            pegar_con_marco(hojas_suite[grid_keys[r_i][c_i]], kx, ky, w_small, h_small)

    y_b_hdr = y_t + h_big + 52
    dg.text((W_gal / 2.0, y_b_hdr), "OPTION 2: FIVE EQUAL SHEETS IN A HORIZONTAL ROW (ARCHIPELAGO CENTERPIECE)", font=f_sec, fill=(56, 50, 44), anchor="mm")
    y_b = y_b_hdr + 34
    for idx, k in enumerate(["santiago", "santa_cruz", "archipielago", "san_cristobal", "floreana"]):
        pegar_con_marco(hojas_suite[k], ox_bot + idx * (w_row + 22), y_b, w_row, h_row)

    p_suite = ENTREGA / "avances" / "prueba-suite-5-hojas-encuadre-en.png"
    gal.save(p_suite)
    print("Guardada vista previa suite 5 hojas:", p_suite)


if __name__ == "__main__":
    main()
