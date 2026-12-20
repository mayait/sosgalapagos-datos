# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Prueba comparativa de estilo tinta litográfica sobre el recorte 100 % de Puerto Ayora (A2 300 ppp).

Reutiliza los pases de luz Blender ya calculados para el recorte de Puerto Ayora (cero Blender)
y aplica el modelo físico de tinta litográfica / plumilla sobre papel de algodón para que los
trazos nuevos (costa, curvas, vías, trama urbana achurada y tipografía) armonicen con los
sondeos grabados de la carta histórica de 1953.
"""
import importlib.util
import io
import json
import math
import os
from pathlib import Path
import sys

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
import numpy as np
from PIL import Image, ImageDraw, ImageFont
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
ENTREGA = Path(os.environ.get("ENTREGAS", "entregas")) / "relieve-sobre-carta" / "serie-de-islas-en-hojas"

_spec = importlib.util.spec_from_file_location("componer", BASE / "04_componer.py")
componer = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(componer)


def merc(lat):
    return np.degrees(np.log(np.tan(np.pi / 4.0 + np.radians(lat) / 2.0)))


def inv_merc(y):
    return np.degrees(2.0 * np.arctan(np.exp(np.radians(y))) - np.pi / 2.0)


def cargar_fuente(nombre, tam):
    return ImageFont.truetype(str(FONT_DIR / nombre), max(8, int(round(tam))))


def teselar_papel(w, h, tono=(243, 238, 226), fuerza=0.85):
    tile = np.asarray(Image.open(HIST_DIR / "papel_1953_tile.png").convert("RGB"), np.float32)
    media = tile.mean(axis=(0, 1), keepdims=True, dtype=np.float64).astype(np.float32)
    grano = (tile - media) * fuerza
    th, tw = grano.shape[:2]
    tiled = np.tile(grano, (int(math.ceil(h / th)), int(math.ceil(w / tw)), 1))[:h, :w]
    return np.clip((np.array(tono, np.float32)[None, None, :] + tiled) / 255.0, 0.0, 1.0)


def render_capa_lineas(w, h, fn_dibujo):
    """Renderiza una capa de líneas monocroma (alpha float32 [0,1]) con matplotlib Agg."""
    dpi = 200.0
    fig = plt.figure(figsize=(w / dpi, h / dpi), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w)
    ax.set_ylim(h, 0)
    ax.axis("off")
    fig.patch.set_alpha(0.0)
    ax.patch.set_alpha(0.0)
    fn_dibujo(ax)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=dpi, transparent=True)
    plt.close(fig)
    buf.seek(0)
    return np.asarray(Image.open(buf).convert("RGBA"), np.float32)[..., 3] / 255.0


def main():
    isla = "santa_cruz"
    cfg = json.loads((BASE / "islas.json").read_text(encoding="utf-8"))
    ic = cfg["islas"][isla]
    meta = json.loads((DEM_DIR / f"{isla}_meta.json").read_text(encoding="utf-8"))
    lay = json.loads((RENDER_DIR / f"{isla}_layout_7016.json").read_text(encoding="utf-8"))
    stats = json.loads((RENDER_DIR / f"{isla}_stats_reinhard.json").read_text(encoding="utf-8"))

    # Ventana exacta de recorte-100-tinta-fina (1500 x 1000 px en A2 300 ppp)
    W_full, H_full = lay["W"], lay["H"]
    x0_m, y0_m, mw, mh = lay["x0"], lay["y0"], lay["mw"], lay["mh"]
    s = H_full / 2000.0  # ~3.508 en A2 300 ppp

    cw, ch = 1500, 1000
    rx0 = x0_m + int(mw * 0.40)
    ry0 = y0_m + int(mh * 0.64)
    # Coordenadas dentro del mapa interior [0..mw, 0..mh]
    mx0, my0_px = rx0 - x0_m, ry0 - y0_m
    mx1, my1_px = mx0 + cw, my0_px + ch
    u0, v0 = mx0 / float(mw), my0_px / float(mh)
    u1, v1 = mx1 / float(mw), my1_px / float(mh)

    lon0_f, lon1_f = meta["lon_min"], meta["lon_max"]
    ym0_f, ym1_f = meta["y_min"], meta["y_max"]
    lon0 = lon0_f + u0 * (lon1_f - lon0_f)
    lon1 = lon0_f + u1 * (lon1_f - lon0_f)
    ym1 = ym1_f - v0 * (ym1_f - ym0_f)
    ym0 = ym1_f - v1 * (ym1_f - ym0_f)
    dlon, dy_m = lon1 - lon0, ym1 - ym0

    m_ancho_full = (lon1_f - lon0_f) * 111320.0 * math.cos(math.radians(ic["lat_centro"]))
    px_por_km = mw / (m_ancho_full / 1000.0)

    # 1. DEM exacto de la ventana
    dem_pad = np.load(DEM_DIR / f"{isla}_dem.npy")
    ph, pw = dem_pad.shape
    m = meta["margen_dem"]
    f0, f1 = m / (1.0 + 2.0 * m), (1.0 + m) / (1.0 + 2.0 * m)
    z_in = dem_pad[int(round(ph * f0)):int(round(ph * f1)), int(round(pw * f0)):int(round(pw * f1))]
    ys_sub = np.linspace(v0 * (z_in.shape[0] - 1), v1 * (z_in.shape[0] - 1), ch)
    xs_sub = np.linspace(u0 * (z_in.shape[1] - 1), u1 * (z_in.shape[1] - 1), cw)
    z_sub = ndi.map_coordinates(z_in, np.meshgrid(ys_sub, xs_sub, indexing="ij"), order=1, mode="nearest")
    tierra = z_sub > 0.6

    # 2. Papel de archivo y fondo marino plano azul pálido + sondeos reales 1953
    papel = teselar_papel(cw, ch, tono=(243, 238, 226), fuerza=0.90)
    mar_base = np.array([216, 229, 228], np.float32) / 255.0
    mar_lit = np.array([199, 219, 219], np.float32) / 255.0
    dist_mar = ndi.distance_transform_edt(~tierra)
    litoral = np.exp(-((dist_mar / max(2.0, 0.45 * px_por_km)) ** 1.6))
    mapa = mar_base * (1.0 - 0.65 * litoral[..., None]) + mar_lit * (0.65 * litoral[..., None])

    # Recortar la ventana exacta de la carta 1953
    im_1953 = Image.open(HIST_DIR / f"{isla}_1953.png").convert("RGB")
    w19, h19 = im_1953.size
    crop_1953 = im_1953.crop((
        int(round(u0 * w19)), int(round(v0 * h19)),
        int(round(u1 * w19)), int(round(v1 * h19))
    )).resize((cw, ch), Image.LANCZOS)
    c1953 = np.asarray(crop_1953, np.float32) / 255.0
    lum_1953 = 0.30 * c1953[..., 0] + 0.59 * c1953[..., 1] + 0.11 * c1953[..., 2]
    bg_1953 = ndi.gaussian_filter(lum_1953, sigma=max(12.0, 20.0 * s))
    tinta_1953 = np.clip((bg_1953 - lum_1953) / 0.48, 0.0, 1.0) ** 1.12
    guarda_mar = np.clip((dist_mar - 0.36 * px_por_km) / max(3.0, 0.32 * px_por_km), 0.0, 1.0)
    tinta_mar_1953 = tinta_1953 * guarda_mar
    # Mezclar los sondeos históricos con multiplicación en tinta pizarra-azul de archivo
    mapa = multiplicar_tinta(mapa, tinta_mar_1953, (64 / 255.0, 82 / 255.0, 88 / 255.0), opacidad=0.46)

    # 3. Lavado de tierra en verdes y ocres suaves sobre papel
    with open(OSM_PATH, encoding="utf-8") as f:
        osm = json.load(f)
    nodes = {e["id"]: e for e in osm["elements"] if e["type"] == "node"}

    def rast_poly(filtro_fn):
        m_im = Image.new("L", (cw, ch), 0)
        dr = ImageDraw.Draw(m_im)
        for e in osm["elements"]:
            if e["type"] != "way" or not filtro_fn(e.get("tags", {})):
                continue
            nids = e.get("nodes", [])
            if len(nids) < 3 or nids[0] != nids[-1]:
                continue
            pts, inside = [], False
            for nid in nids:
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

    ocre = np.array([236, 224, 196], np.float32) / 255.0
    verde_cl = np.array([183, 203, 158], np.float32) / 255.0
    verde_al = np.array([154, 182, 132], np.float32) / 255.0
    tierra_col = ocre * (1.0 - verde_w[..., None]) + verde_cl * verde_w[..., None]
    cumbre_v = np.clip((z_sm_l - (ic["cota_humeda"] + 260)) / 280.0, 0.0, 1.0) * verde_w
    tierra_col = tierra_col * (1.0 - 0.45 * cumbre_v[..., None]) + verde_al * (0.45 * cumbre_v[..., None])

    w_tierra = ndi.gaussian_filter(tierra.astype(np.float32), sigma=0.8)
    mapa = mapa * (1.0 - w_tierra[..., None]) + tierra_col * w_tierra[..., None]

    # Grano del papel de 1953 sobre el lavado base
    papel_med = papel.mean(axis=(0, 1), keepdims=True, dtype=np.float64).astype(np.float32)
    grano_rel = papel / (papel_med + 1e-5)
    mapa = np.clip(mapa * (0.35 + 0.65 * grano_rel), 0.0, 1.0)

    # =========================================================================
    # 4. CAPAS DE TINTA FÍSICA (ESTILO LITOGRAFÍA / PLUMILLA EN PAPEL)
    # =========================================================================
    escala_tinta = s / 3.5  # ~1.0 a 300 ppp en A2
    dy_i, dx_i = campo_desplazamiento(ch, cw, escala_px=escala_tinta, semilla=1953, amp_fino=0.28, amp_medio=0.42)
    dens_tinta = mapa_densidad_tinta(ch, cw, papel, escala_px=escala_tinta, semilla=1954, fuerza_fibra=0.12)

    # 4a. Máscara de despeje alrededor de etiquetas (técnica de grabador: atenuar trazos bajo el texto, SIN halo blanco)
    et_im = Image.new("L", (cw, ch), 0)
    et_agua_im = Image.new("L", (cw, ch), 0)
    et_solo_texto_im = Image.new("L", (cw, ch), 0)
    d_et = ImageDraw.Draw(et_im)
    d_ag = ImageDraw.Draw(et_agua_im)
    d_st = ImageDraw.Draw(et_solo_texto_im)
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

    et_tierra_a = np.asarray(et_im, np.float32) / 255.0
    et_agua_a = np.asarray(et_agua_im, np.float32) / 255.0
    et_txt_a = np.asarray(et_solo_texto_im, np.float32) / 255.0
    despeje_texto = ndi.gaussian_filter(np.maximum(et_tierra_a, et_agua_a), sigma=5.0 * escala_tinta)
    despeje_texto = np.clip(despeje_texto * 2.8, 0.0, 0.90)
    # Corte fino de grabador sobre la línea de costa solo donde pasan las letras (mantiene el papel y el mar intactos)
    despeje_costa = ndi.gaussian_filter(et_txt_a, sigma=2.6 * escala_tinta)
    despeje_costa = np.clip(despeje_costa * 3.4, 0.0, 0.92)

    # 4b. Retícula geográfica fina (a plumilla, con ligera variación de tinta)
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

    grid_a = render_capa_lineas(cw, ch, draw_grid)
    grid_ink = aplicar_efecto_tinta_mascara(grid_a, dy_i * 0.35, dx_i * 0.35, dens_tinta, escala_tinta, sangrado=0.52, fuerza_bleed=0.22)
    grid_ink *= (1.0 - despeje_texto * 0.92)
    mapa = multiplicar_tinta(mapa, grid_ink, (68 / 255.0, 78 / 255.0, 80 / 255.0), opacidad=0.34)

    # 4c. Mancha urbana de Puerto Ayora y Bellavista: rayado reglado fino a 45° + lavado cálido (respeta el trazado real de calles)
    urb = rast_poly(lambda t: t.get("landuse") == "residential")
    yy_u, xx_u = np.meshgrid(np.arange(ch, dtype=np.float32), np.arange(cw, dtype=np.float32), indexing="ij")
    # Rayado fino de regla litográfica a 45° cada ~9 px (recto como en grabado USGS, con micro-grano de papel)
    fase = ((xx_u + yy_u) / (2.8 * s)) * math.pi * 2.0
    achurado = np.clip((np.sin(fase) - 0.56) / 0.30, 0.0, 1.0) * urb
    achurado_ink = aplicar_efecto_tinta_mascara(
        achurado, dy_i * 0.25, dx_i * 0.25, dens_tinta, escala_tinta, sangrado=0.48, fuerza_bleed=0.22, nucleo_sigma=0.30
    )
    mapa = multiplicar_tinta(mapa, urb * 0.13, (148 / 255.0, 122 / 255.0, 98 / 255.0), opacidad=1.0)
    mapa = multiplicar_tinta(mapa, achurado_ink * (1.0 - despeje_texto * 0.8), (88 / 255.0, 68 / 255.0, 52 / 255.0), opacidad=0.24)

    # 4d. Curvas de nivel (25 m menores y 100 m maestras) con efecto plumilla/litografía
    z_sm_c = ndi.gaussian_filter(z_sub, sigma=max(2.5, cw / 450.0))
    z_max_c = float(z_sm_c.max())
    segs_min, segs_maj = [], []
    for niv in np.arange(ic["curva_menor"], z_max_c, ic["curva_menor"]):
        es_m = (int(round(niv)) % ic["curva_maestra"] == 0)
        dst = segs_maj if es_m else segs_min
        for c in measure.find_contours(z_sm_c, float(niv)):
            if len(c) >= 8:
                dst.append(np.column_stack([c[:, 1], c[:, 0]]))

    cmin_a = render_capa_lineas(cw, ch, lambda ax: ax.add_collection(LineCollection(segs_min, colors=["black"], linewidths=0.40 * s)) if segs_min else None)
    cmaj_a = render_capa_lineas(cw, ch, lambda ax: ax.add_collection(LineCollection(segs_maj, colors=["black"], linewidths=0.74 * s)) if segs_maj else None)
    cmin_ink = aplicar_efecto_tinta_mascara(cmin_a, dy_i * 0.95, dx_i * 0.95, dens_tinta, escala_tinta, sangrado=0.68, fuerza_bleed=0.26) * (1.0 - despeje_texto)
    cmaj_ink = aplicar_efecto_tinta_mascara(cmaj_a, dy_i * 0.95, dx_i * 0.95, dens_tinta, escala_tinta, sangrado=0.72, fuerza_bleed=0.28) * (1.0 - despeje_texto * 0.88)
    mapa = multiplicar_tinta(mapa, cmin_ink, (118 / 255.0, 88 / 255.0, 64 / 255.0), opacidad=0.44)
    mapa = multiplicar_tinta(mapa, cmaj_ink, (86 / 255.0, 60 / 255.0, 42 / 255.0), opacidad=0.70)

    # 4e. Vías (estilo plumilla de mapa antiguo: trazos finos en sepia cálido + doble filete en vía principal)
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

    # Calles urbanas, caminos secundarios y senderos: trama fina a pluma legible sobre el rayado urbano
    def draw_vias_sec(ax):
        if vias["sendero"]:
            ax.add_collection(LineCollection(vias["sendero"], colors=["black"], linewidths=0.44 * s, linestyles=(0, (3.2, 2.6))))
        if vias["secundaria"]:
            ax.add_collection(LineCollection(vias["secundaria"], colors=["black"], linewidths=0.44 * s))

    vsec_a = render_capa_lineas(cw, ch, draw_vias_sec)
    vsec_ink = aplicar_efecto_tinta_mascara(vsec_a, dy_i * 0.70, dx_i * 0.70, dens_tinta, escala_tinta, sangrado=0.60, fuerza_bleed=0.25) * (1.0 - despeje_texto * 0.88)
    mapa = multiplicar_tinta(mapa, vsec_ink, (82 / 255.0, 62 / 255.0, 48 / 255.0), opacidad=0.54)

    # Carretera principal: doble trazo fino dibujado a pluma (dos paralelas finas, sin centro blanco artificial)
    def draw_via_prin(ax):
        if vias["principal"]:
            ax.add_collection(LineCollection(vias["principal"], colors=["black"], linewidths=1.22 * s, capstyle="round", joinstyle="round"))

    def draw_via_core(ax):
        if vias["principal"]:
            ax.add_collection(LineCollection(vias["principal"], colors=["black"], linewidths=0.48 * s, capstyle="round", joinstyle="round"))

    vp_out = render_capa_lineas(cw, ch, draw_via_prin)
    vp_in = render_capa_lineas(cw, ch, draw_via_core)
    vp_doble = np.clip(vp_out - 0.84 * vp_in, 0.0, 1.0)
    vp_ink = aplicar_efecto_tinta_mascara(vp_doble, dy_i * 0.65, dx_i * 0.65, dens_tinta, escala_tinta, sangrado=0.65, fuerza_bleed=0.26) * (1.0 - despeje_texto * 0.80)
    mapa = multiplicar_tinta(mapa, vp_in * 0.16, (158 / 255.0, 96 / 255.0, 68 / 255.0), opacidad=1.0)
    mapa = multiplicar_tinta(mapa, vp_ink, (88 / 255.0, 48 / 255.0, 34 / 255.0), opacidad=0.82)

    # 4f. Línea de costa grabada + sutiles líneas de orilla (waterlining clásico que une costa nueva y mar de 1953)
    t_sm = ndi.gaussian_filter(tierra.astype(np.float32), sigma=1.1)
    costas = [np.column_stack([c[:, 1], c[:, 0]]) for c in measure.find_contours(t_sm, 0.48) if len(c) >= 4]
    costa_a = render_capa_lineas(cw, ch, lambda ax: ax.add_collection(LineCollection(costas, colors=["black"], linewidths=0.86 * s)) if costas else None)
    costa_ink = aplicar_efecto_tinta_mascara(
        costa_a, dy_i * 0.72, dx_i * 0.72, dens_tinta, escala_tinta, sangrado=0.76, fuerza_bleed=0.30, nucleo_sigma=0.40
    ) * (1.0 - despeje_costa)
    mapa = multiplicar_tinta(mapa, costa_ink, (48 / 255.0, 42 / 255.0, 36 / 255.0), opacidad=0.86)

    # Dos delicadas líneas paralelas de agua grabada en el mar (waterlining a ~11 px y ~25 px de la costa)
    for d_px, op_w in [(3.2 * s, 0.24), (7.2 * s, 0.13)]:
        wl = np.exp(-(((dist_mar - d_px) / max(0.8, 0.55 * s)) ** 2)) * (~tierra)
        wl_ink = aplicar_efecto_tinta_mascara(wl, dy_i * 0.65, dx_i * 0.65, dens_tinta, escala_tinta, sangrado=0.58, fuerza_bleed=0.24)
        mapa = multiplicar_tinta(mapa, wl_ink * (1.0 - despeje_texto * 0.85), (64 / 255.0, 84 / 255.0, 90 / 255.0), opacidad=op_w)

    # 4g. Tipografía con ganancia de tinta tipográfica / litográfica real (SIN halo blanco artificial)
    et_t_ink = aplicar_efecto_tinta_mascara(
        et_tierra_a, dy_i * 0.40, dx_i * 0.40, dens_tinta, escala_tinta, sangrado=0.78, fuerza_bleed=0.32, ganancia=1.08, nucleo_sigma=0.42, mod_densidad=0.60
    )
    et_a_ink = aplicar_efecto_tinta_mascara(
        et_agua_a, dy_i * 0.45, dx_i * 0.45, dens_tinta, escala_tinta, sangrado=0.80, fuerza_bleed=0.32, ganancia=1.06, nucleo_sigma=0.44, mod_densidad=0.65
    )
    mapa = multiplicar_tinta(mapa, et_t_ink, (44 / 255.0, 38 / 255.0, 32 / 255.0), opacidad=0.92)
    mapa = multiplicar_tinta(mapa, et_a_ink, (48 / 255.0, 74 / 255.0, 84 / 255.0), opacidad=0.86)

    # Máscara de protección de tinta para el paso de luz Blender
    tinta_prot = np.clip(np.maximum.reduce([et_t_ink * 0.90, et_a_ink * 0.85, costa_ink * 0.70, cmaj_ink * 0.45]), 0.0, 1.0)

    # 5. Aplicar el relieve Blender Cycles YA renderizado (exactamente la misma luz que antes!)
    sol = np.asarray(Image.open(RENDER_DIR / f"{isla}_recorte-100-tinta-fina_sol.png"), np.float32)
    cie = np.asarray(Image.open(RENDER_DIR / f"{isla}_recorte-100-tinta-fina_cielo.png"), np.float32)
    preset = componer.PRESETS["reinhard"]
    ps = preset["cielo_peso"]
    L = (1.0 - ps) * (sol / max(stats["med_sol"], 1e-6)) + ps * (cie / max(stats["med_cie"], 1e-6))
    p5, p50, p95 = stats["p5"], stats["p50"], stats["p95"]
    o5, o50, o95 = preset["tono"]
    T_tierra = np.where(L < p50, o5 + (L - p5) * (o50 - o5) / max(p50 - p5, 1e-4), o50 + (L - p50) * (o95 - o50) / max(p95 - p50, 1e-4))
    T_mar = 1.0 - (1.0 - np.clip(L / max(stats["med_mar"], 1e-6), 0.0, 1.0)) * preset["sombra_mar"]
    w_t = np.clip(ndi.gaussian_filter(tierra.astype(np.float32), 2.0) * 1.5, 0.0, 1.0)
    T = w_t * T_tierra + (1.0 - w_t) * T_mar

    final = componer.aplicar_luz(mapa, T, tinta_prot, preset)
    out_p = ENTREGA / "avances" / "recorte-100-tinta-puerto-ayora-estilo-tinta.png"
    out_im = Image.fromarray(np.round(np.clip(final, 0.0, 1.0) * 255.0).astype(np.uint8), "RGB")
    out_im.save(out_p)
    print("Guardado estilo tinta 100 %:", out_p)

    # Comparativa lado a lado (Antes vs Estilo Tinta) sobre Puerto Ayora + zoom 300 %
    antes = Image.open(ENTREGA / "avances" / "recorte-100-tinta-fina.png").convert("RGB")
    # Parche 720x900 centrado en Puerto Ayora + Bahía Academy + sondeos 1953
    box_cmp = (420, 80, 1140, 980)
    a_c = antes.crop(box_cmp)
    n_c = out_im.crop(box_cmp)
    cmp_im = Image.new("RGB", (720 * 2 + 24, 900 + 56), (236, 232, 224))
    cmp_im.paste(a_c, (0, 56))
    cmp_im.paste(n_c, (744, 56))
    dc = ImageDraw.Draw(cmp_im)
    ft = cargar_fuente("Jost-500-Medium.ttf", 22)
    dc.text((360, 28), "ANTES (trazo vectorial limpio)", font=ft, fill=(70, 64, 56), anchor="mm")
    dc.text((744 + 360, 28), "ESTILO TINTA (plumilla, achurado, capilaridad y grano)", font=ft, fill=(70, 64, 56), anchor="mm")
    p_cmp = ENTREGA / "avances" / "comparativa-puerto-ayora-estilo-tinta.png"
    cmp_im.save(p_cmp)
    print("Guardada comparativa:", p_cmp)

    # Zoom 300 % exacto sobre Puerto Ayora + costa + sondeos
    z_box = (580, 360, 930, 610)
    out_im.crop(z_box).resize((1050, 750), Image.NEAREST).save("/tmp/zoom300_puerto_ayora_estilo_tinta.png")


if __name__ == "__main__":
    main()
