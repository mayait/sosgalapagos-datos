# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Serie C · Suite de 5 pósters en inglés (Archipiélago completo + 4 islas con encuadre abierto)
en las tres paletas litográficas aprobadas por Julián (botanical, terracotta, sepia), con opción
de trazo con toque de tinta (tinta_litografica.py) y variante adicional de trazo limpio.

Flujo eficiente en memoria y CPU (un solo proceso pesado a la vez):
  1. Prepara los DEM Copernicus GLO-30 (con 10 % de margen) para las 5 hojas de islas_en.json.
  2. Renderiza Blender Cycles UNA sola vez por hoja a resolución A0 (200 ppp = 6622 × 9362 px)
     en 2 × 2 teselas exactas detrás de /tmp/art-galapagos-blender.lock (-t 4, nice -n 10).
  3. Calcula las máscaras de tinta litográfica UNA sola vez por hoja y compone las 3 paletas
     (botanical, terracotta, sepia) exportando TIFF 8 bits, TIFF 16 bits, JPEG q=96 4:4:4 y PDF
     sin recomprimir con tamaño físico exacto en mm y perfil sRGB incrustado.
  4. Genera vistas previas de 2000 px, montajes de pared (Archipiélago grande + 2×2 islas,
     y 5 hojas en fila) para cada paleta, y recortes 1500 × 1000 px al 100 % real de A0.

Uso:
  ENTREGAS=... GEODATOS_DESCARGAS=... nice -n 10 python -I C01_suite_5hojas_en.py
"""
import argparse
import gc
import importlib.util
import io
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import rasterio
from rasterio.windows import from_bounds
from scipy import ndimage as ndi
from skimage import measure

if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from exportar_formatos import guardar_formatos
from tinta_litografica import (
    aplicar_efecto_tinta_mascara,
    campo_desplazamiento,
    mapa_densidad_tinta,
    multiplicar_tinta,
)

Image.MAX_IMAGE_PIXELS = None

BASE = Path(__file__).resolve().parent
DEM_SRC = Path(os.environ.get("DEM_DIR", os.path.join(os.environ.get("GEODATOS_DESCARGAS", str(BASE.parents[1] / "geodatos" / "descargas")), "dem")))
DEM_EN_DIR = BASE / "datos" / "dem_en"
DEM_ORIG_DIR = BASE / "datos" / "dem"
OSM_PATH = BASE / "datos" / "osm" / "galapagos_4islas.json"
FONT_DIR = BASE / "datos" / "fuentes"
RENDER_DIR = BASE / "render" / "serie_C_en"
ENTREGAS_DIR = Path(os.environ.get("ENTREGAS", "entregas"))
EMBLEMA_SVG = Path(os.environ.get("EMBLEMA_SVG", str(ENTREGAS_DIR / "carta-galapagos" / "emblema-art-galapagos.svg")))
BLENDER = os.environ.get("BLENDER", "/Applications/Blender.app/Contents/MacOS/Blender")
LOCK_BLENDER = "/tmp/art-galapagos-blender.lock"

_spec = importlib.util.spec_from_file_location("componer", BASE / "04_componer.py")
componer = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(componer)


PALETAS = {
    "botanical": {
        "etiqueta": "Botanical Sage & Sea-Glass",
        "papel": (243, 238, 226),
        "mar": (216, 229, 228),
        "mar_lit": (196, 217, 217),
        "agua_lin": (64, 84, 90),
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
    "terracotta": {
        "etiqueta": "Volcanic Terracotta & Slate Blue",
        "papel": (245, 239, 228),
        "mar": (176, 196, 206),
        "mar_lit": (154, 178, 191),
        "agua_lin": (52, 74, 90),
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
    "sepia": {
        "etiqueta": "Archival Sepia & Ivory Lithograph",
        "papel": (246, 241, 229),
        "mar": (235, 229, 214),
        "mar_lit": (223, 215, 197),
        "agua_lin": (106, 92, 74),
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

ORDEN_HOJAS = [
    ("santa_cruz", "01-santa-cruz"),
    ("san_cristobal", "02-san-cristobal"),
    ("floreana", "03-floreana"),
    ("santiago", "04-santiago"),
    ("archipielago", "05-archipelago"),
]


def merc(lat):
    return np.degrees(np.log(np.tan(np.pi / 4.0 + np.radians(lat) / 2.0)))


def inv_merc(y):
    return np.degrees(2.0 * np.arctan(np.exp(np.radians(y))) - np.pi / 2.0)


def c01(rgb):
    return np.array(rgb, np.float32) / 255.0


def cargar_fuente(nombre, tam):
    p = FONT_DIR / nombre
    if p.exists():
        return ImageFont.truetype(str(p), max(8, int(round(tam))))
    return ImageFont.load_default(size=max(8, int(round(tam))))


def fmt_coord(val, pos, neg):
    hem = pos if val >= 0 else neg
    av = abs(val)
    deg = int(math.floor(av + 1e-9))
    mn = int(round((av - deg) * 60.0))
    if mn == 60:
        deg += 1
        mn = 0
    return f"{deg}°{mn:02d}′{hem}"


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
    png = subprocess.check_output(["rsvg-convert", "-w", str(tam_px), "-h", str(tam_px), str(EMBLEMA_SVG)])
    im = Image.open(io.BytesIO(png)).convert("RGBA")
    arr = np.asarray(im, np.uint8).copy()
    arr[..., 0], arr[..., 1], arr[..., 2] = tinta
    return Image.fromarray(arr, "RGBA")


def grano_papel_sintetico(w, h, fuerza=0.80):
    """Genera grano procedural suave de papel de algodón (sin escaneo) como variación aditiva en [-1,1]."""
    rng = np.random.default_rng(1953)
    tw, th = 512, 512
    g_fino = rng.standard_normal((th, tw)).astype(np.float32) * 2.1
    g_medio = ndi.gaussian_filter(rng.standard_normal((th, tw)).astype(np.float32), sigma=3.0) * 4.8
    g_fibra = ndi.gaussian_filter(rng.standard_normal((th, tw)).astype(np.float32), sigma=(0.8, 4.5)) * 2.2
    g1 = np.clip((g_fino + g_medio + g_fibra) * fuerza, -7.0, 7.0)
    g3 = np.stack([g1, g1 * 0.98, g1 * 0.92], axis=-1)
    top = np.concatenate([g3, g3[:, ::-1]], axis=1)
    tile = np.concatenate([top, top[::-1, :]], axis=0)
    ny = int(math.ceil(h / tile.shape[0]))
    nx = int(math.ceil(w / tile.shape[1]))
    return np.tile(tile, (ny, nx, 1))[:h, :w]


def preparar_dem_hoja(key, cfg):
    """Prepara y guarda el DEM Copernicus GLO-30 en Mercator con 10 % de margen para Blender."""
    DEM_EN_DIR.mkdir(parents=True, exist_ok=True)
    dem_p = DEM_EN_DIR / f"{key}_dem.npy"
    meta_p = DEM_EN_DIR / f"{key}_meta.json"
    if dem_p.exists() and meta_p.exists():
        return np.load(dem_p), json.loads(meta_p.read_text(encoding="utf-8"))

    ic = cfg["islas"][key]
    asp_hoja = cfg["aspecto_hoja"]
    w_frac = 1.0 - 2.0 * cfg["margen_x"]
    h_frac = 1.0 - cfg["margen_sup"] - cfg["margen_inf"]
    asp_mapa = (w_frac * asp_hoja) / h_frac

    lon0, lon1 = ic["lon_min"], ic["lon_max"]
    yc = float(merc(ic["lat_centro"]))
    dy = (lon1 - lon0) / asp_mapa
    ym0, ym1 = yc - dy / 2.0, yc + dy / 2.0
    lat0, lat1 = float(inv_merc(ym0)), float(inv_merc(ym1))

    margen = 0.10
    dlon = lon1 - lon0
    plon0, plon1 = lon0 - dlon * margen, lon1 + dlon * margen
    pym0, pym1 = ym0 - dy * margen, ym1 + dy * margen
    plat0, plat1 = float(inv_merc(pym0)), float(inv_merc(pym1))

    # Resolución nativa Copernicus GLO-30 (~30 m/px), tope 2200 px de ancho para Blender
    m_ancho_pad = (plon1 - plon0) * 111320.0 * math.cos(math.radians(ic["lat_centro"]))
    w_dem = min(2200, max(1200, int(round(m_ancho_pad / 30.0))))
    h_dem = int(round(w_dem / asp_mapa))
    m_px = m_ancho_pad / float(w_dem)

    ys_merc = np.linspace(pym1, pym0, h_dem)
    lats = inv_merc(ys_merc)
    lons = np.linspace(plon0, plon1, w_dem)
    out = np.zeros((h_dem, w_dem), np.float32)

    for tif in sorted(DEM_SRC.glob("*.tif")):
        with rasterio.open(tif) as ds:
            b = ds.bounds
            if b.right < plon0 or b.left > plon1 or b.top < plat0 or b.bottom > plat1:
                continue
            r_mask = (lats >= b.bottom) & (lats <= b.top)
            c_mask = (lons >= b.left) & (lons <= b.right)
            if not (r_mask.any() and c_mask.any()):
                continue
            ri = np.where(r_mask)[0]
            ci = np.where(c_mask)[0]
            win = from_bounds(max(plon0, b.left), max(plat0, b.bottom), min(plon1, b.right), min(plat1, b.top), ds.transform)
            arr = ds.read(1, window=win, out_shape=(len(ri), len(ci)), resampling=rasterio.enums.Resampling.bilinear).astype(np.float32)
            arr = np.where(np.isfinite(arr) & (arr > -100), arr, 0.0)
            out[np.ix_(ri, ci)] = np.maximum(out[np.ix_(ri, ci)], arr)

    out = np.where(out < 0.3, 0.0, out).astype(np.float32)
    meta = {
        "lon_min": lon0, "lon_max": lon1,
        "lat_min": lat0, "lat_max": lat1,
        "y_min": ym0, "y_max": ym1,
        "margen_dem": margen,
        "w_dem": w_dem, "h_dem": h_dem,
        "m_px": round(m_px, 3),
        "z_max": round(float(out.max()), 1),
    }
    np.save(dem_p, out)
    meta_p.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"DEM EN {key:14s}: {w_dem}x{h_dem} ({m_px:.1f} m/px, zmax={meta['z_max']} m)")
    return out, meta


def render_blender_luz(key, mw, mh, meta, ic, muestras=48, factor_luz=0.5):
    """Renderiza sol y cielo en una sola pasada sin costuras a resolución que supera el DEM 30 m
    (por defecto 0.5x de A0 ≈ 2768×3660 px, >1.3x del DEM GLO-30) detrás del candado común,
    y reescala suavemente en float32 bicúbico al tamaño exacto de la piel A0."""
    RENDER_DIR.mkdir(parents=True, exist_ok=True)
    rw = max(1200, int(round(mw * factor_luz)))
    rh = max(1200, int(round(mh * factor_luz)))
    sigma_km = 2.6 if ic.get("es_archipielago") else 1.2
    pref = str(RENDER_DIR / f"{key}_luz_{rw}x{rh}")
    sol_p = Path(pref + "_sol.png")
    cie_p = Path(pref + "_cielo.png")
    necesita = True
    if sol_p.exists() and cie_p.exists():
        with Image.open(sol_p) as chk:
            if chk.size == (rw, rh):
                necesita = False
    if necesita:
        cmd = [
            "/usr/bin/lockf", "-k", LOCK_BLENDER, "nice", "-n", "10",
            BLENDER, "-b", "--factory-startup", "-t", "4",
            "-P", str(BASE / "03_relieve_blender.py"), "--",
            "--dem", str(DEM_EN_DIR / f"{key}_dem.npy"),
            "--m-px", str(meta["m_px"]),
            "--margen", str(meta["margen_dem"]),
            "--exag", str(ic["exag"]),
            "--sigma-km", str(sigma_km),
            "--ancho", str(rw), "--alto", str(rh),
            "--muestras", str(muestras),
            "--salida", pref,
        ]
        print(f"  Blender Serie C {key} ({rw}x{rh}, muestras={muestras})...")
        subprocess.run(cmd, check=True)
    sol_s = np.asarray(Image.open(sol_p), np.float32)
    cie_s = np.asarray(Image.open(cie_p), np.float32)
    if sol_s.shape != (mh, mw):
        sol_full = np.asarray(Image.fromarray(sol_s).resize((mw, mh), Image.BICUBIC), np.float32)
        cie_full = np.asarray(Image.fromarray(cie_s).resize((mw, mh), Image.BICUBIC), np.float32)
    else:
        sol_full, cie_full = sol_s, cie_s
    return sol_full, cie_full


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


def preparar_capas_cartograficas(key, cfg, ic, meta, z_map, tierra, mw, mh, s, papel_ref, osm, nodes, usar_tinta=True):
    """Calcula una sola vez todas las máscaras cartográficas (vegetación, curvas, vías, costa, etiquetas)."""
    lon0, lon1 = meta["lon_min"], meta["lon_max"]
    ym0, ym1 = meta["y_min"], meta["y_max"]
    lat0, lat1 = meta["lat_min"], meta["lat_max"]
    dlon, dy_m = lon1 - lon0, ym1 - ym0
    m_ancho = dlon * 111320.0 * math.cos(math.radians(ic["lat_centro"]))
    px_por_km = mw / (m_ancho / 1000.0)
    es_arch = bool(ic.get("es_archipielago"))

    dist_mar = ndi.distance_transform_edt(~tierra)
    litoral = np.exp(-((dist_mar / max(2.0, (3.2 if es_arch else 0.55) * px_por_km)) ** 1.5))

    def rast_poly(pred):
        if osm is None or es_arch:
            return np.zeros((mh, mw), np.float32)
        m_im = Image.new("L", (mw, mh), 0)
        dr = ImageDraw.Draw(m_im)
        for e in osm["elements"]:
            if e["type"] != "way" or not pred(e.get("tags", {})):
                continue
            pts, inside = [], False
            for nid in e.get("nodes", []):
                nd = nodes.get(nid)
                if not nd:
                    continue
                x = (nd["lon"] - lon0) / dlon * mw
                y = (ym1 - float(merc(nd["lat"]))) / dy_m * mh
                pts.append((x, y))
                if -60 <= x <= mw + 60 and -60 <= y <= mh + 60:
                    inside = True
            if inside and len(pts) >= 3:
                dr.polygon(pts, fill=255)
        return np.asarray(m_im, np.float32) / 255.0

    veg_osm = ndi.gaussian_filter(
        rast_poly(lambda t: t.get("natural") in ("wood", "scrub", "grassland") or t.get("landuse") in ("forest", "farmland", "meadow", "orchard")),
        sigma=max(2.5, 0.35 * px_por_km),
    ) if not es_arch else np.zeros((mh, mw), np.float32)
    urb = rast_poly(lambda t: t.get("landuse") == "residential") if not es_arch else np.zeros((mh, mw), np.float32)

    z_sm_l = ndi.gaussian_filter(z_map, sigma=max(2.0, (0.60 if es_arch else 0.25) * px_por_km))
    gy, gx = np.gradient(z_sm_l)
    barl = np.clip((gy * 0.8 + gx * 0.5) / (np.hypot(gx, gy) + 1e-4), -1.0, 1.0)
    veg_alt = np.clip((z_sm_l - (ic["cota_humeda"] - 35.0 * barl)) / (260.0 if es_arch else 145.0), 0.0, 1.0)
    rng = np.random.default_rng(42)
    ruido = ndi.gaussian_filter(rng.standard_normal((mh // 8, mw // 8)).astype(np.float32), sigma=3.0)
    ruido = np.asarray(Image.fromarray(ruido).resize((mw, mh), Image.BILINEAR), np.float32)
    ruido = ruido / (np.std(ruido) + 1e-5)
    verde_w = np.clip(np.maximum(veg_alt * 0.88, veg_osm * 0.85) + 0.07 * ruido * (veg_alt > 0.05), 0.0, 1.0)
    cumbre_v = np.clip((z_sm_l - (ic["cota_humeda"] + 250)) / (600.0 if es_arch else 290.0), 0.0, 1.0) * verde_w
    w_tierra = ndi.gaussian_filter(tierra.astype(np.float32), sigma=0.8)

    # Tinta litográfica (o paso limpio si usar_tinta=False)
    escala_t = max(0.55, s * 0.30)
    if usar_tinta:
        dy_i, dx_i = campo_desplazamiento(mh, mw, escala_px=escala_t, semilla=1953, amp_fino=0.26, amp_medio=0.38)
        dens = mapa_densidad_tinta(mh, mw, papel_ref, escala_px=escala_t, semilla=1954, fuerza_fibra=0.11)
    else:
        dy_i = dx_i = dens = None

    def to_ink(alpha, mult_d=0.75, sang=0.62, bleed=0.25, gan=1.04, nuc=0.36, mod_d=1.0):
        if not usar_tinta:
            return alpha
        return aplicar_efecto_tinta_mascara(
            alpha, dy_i * mult_d, dx_i * mult_d, dens, escala_t,
            sangrado=sang, fuerza_bleed=bleed, ganancia=gan, nucleo_sigma=nuc, mod_densidad=mod_d,
        )

    # Etiquetas primero (para despeje de grabador sin halo blanco)
    et_im = Image.new("L", (mw, mh), 0)
    et_ag = Image.new("L", (mw, mh), 0)
    et_st = Image.new("L", (mw, mh), 0)
    de, da, ds = ImageDraw.Draw(et_im), ImageDraw.Draw(et_ag), ImageDraw.Draw(et_st)
    f_pico = cargar_fuente("OldStandard-Bold.ttf", 14.0 * s)
    f_ele = cargar_fuente("OldStandard-Italic.ttf", 11.5 * s)
    f_ciudad = cargar_fuente("OldStandard-Bold.ttf", (15.5 if es_arch else 14.0) * s)
    f_pueblo = cargar_fuente("OldStandard-Regular.ttf", 12.6 * s)
    f_isla_m = cargar_fuente("OldStandard-Bold.ttf" if es_arch else "OldStandard-Italic.ttf", (13.0 if es_arch else 12.4) * s)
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
            if not es_arch:
                r1, r2 = 3.6 * s, 1.6 * s
                de.ellipse([px - r1, py - r1, px + r1, py + r1], outline=255, width=max(2, int(round(1.0 * s))))
                de.ellipse([px - r2, py - r2, px + r2, py + r2], fill=255)
            de.text((tx, ty), et["texto"], font=f_ciudad, fill=255, anchor="mm")
            ds.text((tx, ty), et["texto"], font=f_ciudad, fill=255, anchor="mm")
        elif tipo == "pueblo":
            r1 = 2.3 * s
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
    despeje = np.clip(ndi.gaussian_filter(np.maximum(et_t_a, et_a_a), sigma=max(2.5, 4.2 * s)) * 2.8, 0.0, 0.90)
    despeje_costa = np.clip(ndi.gaussian_filter(et_st_a, sigma=max(1.5, 2.2 * s)) * 3.4, 0.0, 0.92)

    # Retícula (+ Ecuador punteado en Archipiélago)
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
            if es_arch and abs(av) < 1e-4:
                ax.plot([0, mw], [py, py], color="black", lw=0.85 * s, linestyle=(0, (6, 4)))
            else:
                ax.plot([0, mw], [py, py], color="black", lw=0.40 * s)
            av += paso

    grid_ink = to_ink(render_capa_lineas(mw, mh, draw_grid), mult_d=0.35, sang=0.48, bleed=0.20) * (1.0 - despeje * 0.92)

    # Rayado urbano reglado a 45°
    if not es_arch and urb.max() > 0.01:
        yy_u, xx_u = np.meshgrid(np.arange(mh, dtype=np.float32), np.arange(mw, dtype=np.float32), indexing="ij")
        ach = np.clip((np.sin(((xx_u + yy_u) / (2.8 * s)) * math.pi * 2.0) - 0.56) / 0.30, 0.0, 1.0) * urb
        ach_ink = to_ink(ach, mult_d=0.25, sang=0.45, bleed=0.20, nuc=0.30) * (1.0 - despeje * 0.85)
        del yy_u, xx_u, ach
    else:
        ach_ink = None

    # Curvas de nivel
    z_sc = ndi.gaussian_filter(z_map, sigma=max(2.0, mw / 520.0))
    segs_min, segs_maj = [], []
    for niv in np.arange(ic["curva_menor"], float(z_sc.max()), ic["curva_menor"]):
        dst = segs_maj if int(round(niv)) % ic["curva_maestra"] == 0 else segs_min
        for c in measure.find_contours(z_sc, float(niv)):
            if len(c) >= 8:
                dst.append(np.column_stack([c[:, 1], c[:, 0]]))

    cmin_ink = to_ink(render_capa_lineas(mw, mh, lambda ax: ax.add_collection(LineCollection(segs_min, colors=["black"], linewidths=0.38 * s)) if segs_min else None), mult_d=0.85, sang=0.60, bleed=0.25) * (1.0 - despeje)
    cmaj_ink = to_ink(render_capa_lineas(mw, mh, lambda ax: ax.add_collection(LineCollection(segs_maj, colors=["black"], linewidths=0.70 * s)) if segs_maj else None), mult_d=0.85, sang=0.64, bleed=0.26) * (1.0 - despeje * 0.88)

    # Vías OSM (solo en islas individuales)
    vsec_ink = vp_in = vp_ink = None
    if osm is not None and not es_arch:
        vias = {"principal": [], "secundaria": [], "sendero": [], "pista": []}
        for e in osm["elements"]:
            if e["type"] != "way":
                continue
            tags = e.get("tags", {})
            hw = tags.get("highway", "")
            aw = tags.get("aeroway", "")
            cat = "pista" if aw == "runway" else ("principal" if hw in ("primary", "secondary") else ("secundaria" if hw in ("tertiary", "unclassified", "residential") else ("sendero" if hw == "track" else None)))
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
                if -40 <= x <= mw + 40 and -40 <= y <= mh + 40:
                    inside = True
            if inside and len(pts) >= 2:
                vias[cat].append(np.array(pts, np.float32))

        def draw_vsec(ax):
            if vias["sendero"]:
                ax.add_collection(LineCollection(vias["sendero"], colors=["black"], linewidths=0.40 * s, linestyles=(0, (3.2, 2.6))))
            if vias["secundaria"]:
                ax.add_collection(LineCollection(vias["secundaria"], colors=["black"], linewidths=0.40 * s))
            if vias["pista"]:
                ax.add_collection(LineCollection(vias["pista"], colors=["black"], linewidths=1.35 * s, capstyle="butt"))

        vsec_ink = to_ink(render_capa_lineas(mw, mh, draw_vsec), mult_d=0.65, sang=0.55, bleed=0.24) * (1.0 - despeje * 0.88)
        if vias["principal"]:
            vp_o = render_capa_lineas(mw, mh, lambda ax: ax.add_collection(LineCollection(vias["principal"], colors=["black"], linewidths=1.18 * s, capstyle="round", joinstyle="round")))
            vp_in = render_capa_lineas(mw, mh, lambda ax: ax.add_collection(LineCollection(vias["principal"], colors=["black"], linewidths=0.46 * s, capstyle="round", joinstyle="round")))
            vp_ink = to_ink(np.clip(vp_o - 0.84 * vp_in, 0.0, 1.0), mult_d=0.60, sang=0.60, bleed=0.25) * (1.0 - despeje * 0.80)
            del vp_o

    # Costa + waterlining grabado
    t_sm = ndi.gaussian_filter(tierra.astype(np.float32), sigma=1.0)
    costas = [np.column_stack([c[:, 1], c[:, 0]]) for c in measure.find_contours(t_sm, 0.48) if len(c) >= 4]
    costa_ink = to_ink(render_capa_lineas(mw, mh, lambda ax: ax.add_collection(LineCollection(costas, colors=["black"], linewidths=0.84 * s)) if costas else None), mult_d=0.68, sang=0.68, bleed=0.28, nuc=0.38) * (1.0 - despeje_costa)

    wl_list = []
    wl_dists = [(3.4 * s, 0.24), (7.8 * s, 0.14), (13.2 * s, 0.08)] if not es_arch else [(3.2 * s, 0.22), (7.5 * s, 0.12)]
    for d_px, op_w in wl_dists:
        wl = np.exp(-(((dist_mar - d_px) / max(0.8, 0.70 * s)) ** 2)) * (~tierra)
        wl_list.append((wl * (1.0 - despeje * 0.85), op_w))

    # Recuadros índice en Archipiélago (Sheets I–IV)
    boxes_ink = None
    if es_arch:
        def draw_boxes(ax):
            for k_sub in ["santa_cruz", "san_cristobal", "floreana", "santiago"]:
                sub = cfg["islas"][k_sub]
                slon0, slon1 = sub["lon_min"], sub["lon_max"]
                symc = float(merc(sub["lat_centro"]))
                sdy = (slon1 - slon0) * (mh / mw)
                sym0, sym1 = symc - sdy / 2.0, symc + sdy / 2.0
                bx0 = (slon0 - lon0) / dlon * mw
                bx1 = (slon1 - lon0) / dlon * mw
                by0 = (ym1 - sym1) / dy_m * mh
                by1 = (ym1 - sym0) / dy_m * mh
                ax.plot([bx0, bx1, bx1, bx0, bx0], [by0, by0, by1, by1, by0], color="black", lw=0.65 * s, linestyle=(0, (3.5, 3.0)))
        boxes_ink = render_capa_lineas(mw, mh, draw_boxes) * (1.0 - despeje * 0.85)

    et_t_ink = to_ink(et_t_a, mult_d=0.38, sang=0.66, bleed=0.28, gan=1.06, nuc=0.38, mod_d=0.55)
    et_a_ink = to_ink(et_a_a, mult_d=0.40, sang=0.68, bleed=0.28, gan=1.05, nuc=0.40, mod_d=0.60)
    tinta_prot = np.clip(np.maximum.reduce([et_t_ink * 0.90, et_a_ink * 0.85, costa_ink * 0.68, cmaj_ink * 0.45]), 0.0, 1.0)

    del dy_i, dx_i, dens, dist_mar, z_sm_l, z_sc
    gc.collect()
    return {
        "px_por_km": px_por_km,
        "litoral": litoral, "verde_w": verde_w, "cumbre_v": cumbre_v, "w_tierra": w_tierra,
        "grid_ink": grid_ink, "urb": urb, "ach_ink": ach_ink,
        "cmin_ink": cmin_ink, "cmaj_ink": cmaj_ink,
        "vsec_ink": vsec_ink, "vp_in": vp_in, "vp_ink": vp_ink,
        "costa_ink": costa_ink, "wl_list": wl_list, "boxes_ink": boxes_ink,
        "et_t_ink": et_t_ink, "et_a_ink": et_a_ink, "tinta_prot": tinta_prot,
    }


def componer_hoja_paleta(pal_key, key, cfg, ic, meta, capas, T, grano_hoja, indice_arch, W, H, x0, y0, mw, mh, s, es_trazo_limpio=False):
    """Pinta el mapa en la paleta elegida, aplica luz Cycles y dibuja marco y collar en inglés."""
    pal = PALETAS[pal_key]
    es_arch = bool(ic.get("es_archipielago"))
    hoja_arr = np.clip((np.array(pal["papel"], np.float32)[None, None, :] + grano_hoja) / 255.0, 0.0, 1.0)

    # Mar y tierra base
    mapa = c01(pal["mar"]) * (1.0 - 0.70 * capas["litoral"][..., None]) + c01(pal["mar_lit"]) * (0.70 * capas["litoral"][..., None])
    tierra_col = c01(pal["tierra_0"]) * (1.0 - capas["verde_w"][..., None]) + c01(pal["tierra_1"]) * capas["verde_w"][..., None]
    tierra_col = tierra_col * (1.0 - 0.52 * capas["cumbre_v"][..., None]) + c01(pal["tierra_2"]) * (0.52 * capas["cumbre_v"][..., None])
    mapa = mapa * (1.0 - capas["w_tierra"][..., None]) + tierra_col * capas["w_tierra"][..., None]

    # Grano del papel sobre el lavado base
    papel_sub = hoja_arr[y0:y0 + mh, x0:x0 + mw]
    p_med = papel_sub.mean(axis=(0, 1), keepdims=True, dtype=np.float64).astype(np.float32)
    mapa = np.clip(mapa * (0.35 + 0.65 * (papel_sub / (p_med + 1e-5))), 0.0, 1.0)

    # Capas de tinta multiplicadas
    mapa = multiplicar_tinta(mapa, capas["grid_ink"], c01(pal["grid"]), opacidad=0.34)
    if capas["ach_ink"] is not None:
        mapa = multiplicar_tinta(mapa, capas["urb"] * 0.12, c01(pal["via_sec"]), opacidad=0.70)
        mapa = multiplicar_tinta(mapa, capas["ach_ink"], c01(pal["via_sec"]), opacidad=0.24)
    mapa = multiplicar_tinta(mapa, capas["cmin_ink"], c01(pal["curva_min"]), opacidad=0.44)
    mapa = multiplicar_tinta(mapa, capas["cmaj_ink"], c01(pal["curva_maj"]), opacidad=0.70)
    if capas["vsec_ink"] is not None:
        mapa = multiplicar_tinta(mapa, capas["vsec_ink"], c01(pal["via_sec"]), opacidad=0.52)
    if capas["vp_ink"] is not None:
        mapa = multiplicar_tinta(mapa, capas["vp_in"] * 0.16, c01(pal["via_fill"]), opacidad=1.0)
        mapa = multiplicar_tinta(mapa, capas["vp_ink"], c01(pal["via_prin"]), opacidad=0.82)
    mapa = multiplicar_tinta(mapa, capas["costa_ink"], c01(pal["tinta"]), opacidad=0.86)
    for wl, op_w in capas["wl_list"]:
        mapa = multiplicar_tinta(mapa, wl, c01(pal["agua_lin"]), opacidad=op_w)
    if capas["boxes_ink"] is not None:
        mapa = multiplicar_tinta(mapa, capas["boxes_ink"], c01(pal["via_prin"]), opacidad=0.45)
    mapa = multiplicar_tinta(mapa, capas["et_t_ink"], c01(pal["tinta"]), opacidad=0.92)
    mapa = multiplicar_tinta(mapa, capas["et_a_ink"], c01(pal["tinta_agua"]), opacidad=0.86)

    # Aplicar luz Blender Cycles con tinte de sombra propio de la paleta
    preset = dict(componer.PRESETS["reinhard"])
    preset["sombra_tinte"] = pal["sombra_tinte"]
    hoja_arr[y0:y0 + mh, x0:x0 + mw] = componer.aplicar_luz(mapa, T, capas["tinta_prot"], preset)
    del mapa

    # Dibujar marco, coordenadas, cabecera y pie en INGLÉS sobre una copia RGBA limpia y devolver float32
    hoja_u8 = np.round(np.clip(hoja_arr, 0.0, 1.0) * 255.0).astype(np.uint8)
    hoja_pil = Image.fromarray(hoja_u8, "RGB")
    d = ImageDraw.Draw(hoja_pil, "RGBA")

    tinta = (*pal["tinta"], 255)
    tinta_s = (*pal["tinta_suave"], 240)
    tinta_r = (*pal["tinta_suave"], 230)
    papel_c = (*pal["papel"], 255)

    lon0, lon1 = meta["lon_min"], meta["lon_max"]
    lat0, lat1 = meta["lat_min"], meta["lat_max"]
    ym0, ym1 = meta["y_min"], meta["y_max"]
    dlon, dy_m = lon1 - lon0, ym1 - ym0

    bw = max(4, int(round(5.5 * s)))
    gap = max(2, int(round(3.0 * s)))
    d.rectangle([x0 - bw, y0 - bw, x0 + mw + bw, y0], fill=papel_c)
    d.rectangle([x0 - bw, y0 + mh, x0 + mw + bw, y0 + mh + bw], fill=papel_c)
    d.rectangle([x0 - bw, y0, x0, y0 + mh], fill=papel_c)
    d.rectangle([x0 + mw, y0, x0 + mw + bw, y0 + mh], fill=papel_c)

    paso_b = (10.0 / 60.0) if es_arch else (1.0 / 60.0)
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
    paso = ic["graticula_min"] / 60.0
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
    f_tit = cargar_fuente("OldStandard-Bold.ttf", (29.0 if es_arch else 32.5) * s)
    f_hist = cargar_fuente("CormorantGaramond-Medium.ttf", 14.2 * s)

    y_top = int(round(H * 0.028))
    texto_espaciado(d, (lx, y_top), "GALAPAGOS ARCHIPELAGO · ECUADOR", f_ser, tinta, tracking=1.6 * s, anchor="lt")
    d.text((lx, y_top + 17 * s), "TOPOGRAPHIC QUADRANGLE SERIES · SHADED RELIEF", font=f_sub, fill=tinta_s, anchor="lt")
    texto_espaciado(d, (rx, y_top), ic["hoja"], f_ser, tinta, tracking=1.5 * s, anchor="rt")
    d.text((rx, y_top + 17 * s), f"SCALE {ic['escala_a0']} (A0)  ·  {ic['centro_texto']}", font=f_sub, fill=tinta_s, anchor="rt")

    y_tit = int(round(H * 0.055))
    texto_espaciado(d, (cx, y_tit), ic["titulo"], f_tit, tinta, tracking=3.2 * s, anchor="mm")
    texto_espaciado(d, (cx, y_tit + 25 * s), f"—  {ic['subtitulo']}  —", f_hist, tinta_s, tracking=2.2 * s, anchor="mm")

    # Pie en INGLÉS
    y_pie_top = y0 + mh + bw + gap + int(round(28 * s))
    y_pie_bot = H - int(round(H * 0.020))
    pie_h = y_pie_bot - y_pie_top
    yc_pie = (y_pie_top + y_pie_bot) / 2.0

    px_por_km = capas["px_por_km"]
    km_total = 50 if es_arch else (5 if dlon < 0.36 else 10)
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

    mn_total = 30 if es_arch else (3 if km_total == 5 else 6)
    bar_w_mn = mn_total * 1.852 * px_por_km
    y_b2 = y_b1 + bh + int(round(21 * s))
    bx2 = cx - bar_w_mn / 2.0
    nseg = mn_total if mn_total <= 6 else 6
    for i in range(nseg):
        xa, xb = bx2 + i * (bar_w_mn / nseg), bx2 + (i + 1) * (bar_w_mn / nseg)
        d.rectangle([xa, y_b2, xb, y_b2 + bh], fill=(tinta_s if i % 2 == 0 else papel_c), outline=tinta_s, width=max(1, int(round(0.75 * s))))
    for val in [0, mn_total // 2, mn_total]:
        vx = bx2 + (val / float(mn_total)) * bar_w_mn
        d.text((vx, y_b2 + bh + 4 * s), f"{val}{' NM' if val == mn_total else ''}", font=f_esc, fill=tinta_s, anchor="mt")

    f_leg = cargar_fuente("CormorantGaramond-Medium.ttf", 10.4 * s)
    y_leg = y_b2 + bh + int(round(19 * s))
    d.text((cx, y_leg), f"Contemporary vintage-style cartographic drawing (not a historical scan) · Contours {ic['curva_menor']} m (index {ic['curva_maestra']} m)", font=f_leg, fill=tinta_s, anchor="mt")
    d.text((cx, y_leg + 14 * s), "Elevations in meters · Mercator Projection (WGS 84) · Decorative relief print, not for navigation or official use", font=f_leg, fill=tinta_s, anchor="mt")
    d.text((cx, y_leg + 28 * s), "Relief: Copernicus DEM GLO-30 (© DLR e.V. / © Airbus, EU & ESA) · Base data: © OpenStreetMap contributors (ODbL)", font=f_leg, fill=tinta_s, anchor="mt")

    # Mapa índice (izquierda) o clave de hojas (en Archipiélago)
    if not es_arch and indice_arch is not None:
        idx_h = int(round(pie_h * 0.72))
        idx_w = int(round(idx_h * (indice_arch.shape[1] / indice_arch.shape[0])))
        ix0, iy0 = lx, int(round(yc_pie - idx_h * 0.56))
        mask_im = Image.fromarray((indice_arch * 255).astype(np.uint8), "L").resize((idx_w, idx_h), Image.BILINEAR)
        m_a = np.asarray(mask_im, np.float32) / 255.0
        idx_rgb = c01(pal["mar"]) * (1.0 - m_a[..., None]) + c01(pal["tierra_1"]) * 0.72 * m_a[..., None]
        hoja_pil.paste(Image.fromarray(np.round(idx_rgb * 255).astype(np.uint8), "RGB"), (ix0, iy0))
        d.rectangle([ix0, iy0, ix0 + idx_w, iy0 + idx_h], outline=tinta_s, width=max(1, int(round(0.9 * s))))
        rx0 = ix0 + (lon0 - (-91.85)) / (-89.10 - (-91.85)) * idx_w
        rx1 = ix0 + (lon1 - (-91.85)) / (-89.10 - (-91.85)) * idx_w
        ry0 = iy0 + (0.70 - ym1) / (0.70 - (-1.55)) * idx_h
        ry1 = iy0 + (0.70 - ym0) / (0.70 - (-1.55)) * idx_h
        d.rectangle([rx0, ry0, rx1, ry1], outline=(165, 58, 38, 255), width=max(2, int(round(1.6 * s))))
        d.text((ix0 + idx_w / 2.0, iy0 + idx_h + 6 * s), "LOCATION IN ARCHIPELAGO", font=cargar_fuente("Jost-400-Book.ttf", 8.6 * s), fill=tinta_s, anchor="mt")
    elif es_arch:
        d.text((lx, yc_pie - 10 * s), "KEY TO QUADRANGLE SHEETS", font=cargar_fuente("Jost-500-Medium.ttf", 9.6 * s), fill=tinta, anchor="lm")
        d.text((lx, yc_pie + 9 * s), "I. Santa Cruz  ·  II. San Cristobal", font=cargar_fuente("CormorantGaramond-Medium.ttf", 11.4 * s), fill=tinta_s, anchor="lm")
        d.text((lx, yc_pie + 24 * s), "III. Floreana  ·  IV. Santiago", font=cargar_fuente("CormorantGaramond-Medium.ttf", 11.4 * s), fill=tinta_s, anchor="lm")

    emb_sz = int(round(pie_h * 0.72))
    emb = rasterizar_emblema(emb_sz, tinta=pal["tinta"])
    hoja_pil.paste(emb, (rx - emb_sz, int(round(yc_pie - emb_sz * 0.56))), emb)

    # Mezclar collar dibujado con precisión float32 del mapa (preservando 16 bits en el relieve!)
    collar_f32 = np.asarray(hoja_pil, np.float32) / 255.0
    # Reemplazar el interior exacto [y0+2:y0+mh-2, x0+2:x0+mw-2] por hoja_arr float32 puro para mantener gradiente de 16 bits sin cuantizar
    collar_f32[y0 + 2:y0 + mh - 2, x0 + 2:x0 + mw - 2] = hoja_arr[y0 + 2:y0 + mh - 2, x0 + 2:x0 + mw - 2]
    del hoja_arr, hoja_u8, hoja_pil
    return collar_f32


def generar_montaje_5hojas(previews_dict, pal_key, out_path):
    """Genera el montaje de pared de las 5 hojas (Archipiélago A0 + 2×2 A2 arriba; 5 en fila abajo)."""
    W_gal = 2000
    bg_wall = (228, 224, 217)
    h_small = 460
    w_small = int(round(h_small * 0.70710678))
    gap_g = 24
    h_big = h_small * 2 + gap_g
    w_big = int(round(h_big * 0.70710678))
    tot_top_w = w_big + 48 + w_small * 2 + gap_g
    ox_top = (W_gal - tot_top_w) // 2

    w_row = 344
    h_row = int(round(w_row / 0.70710678))
    tot_bot_w = 5 * w_row + 4 * 22
    ox_bot = (W_gal - tot_bot_w) // 2

    H_gal = 96 + h_big + 96 + h_row + 64
    gal = Image.new("RGB", (W_gal, H_gal), bg_wall)
    dg = ImageDraw.Draw(gal)
    f_sec = cargar_fuente("Jost-500-Medium.ttf", 21)
    f_note = cargar_fuente("CormorantGaramond-Medium.ttf", 19)

    def pegar(im, x, y, w, h):
        r = im.resize((w, h), Image.LANCZOS)
        dg.rectangle([x + 6, y + 6, x + w + 6, y + h + 6], fill=(186, 181, 173))
        dg.rectangle([x - 4, y - 4, x + w + 4, y + h + 4], fill=(48, 44, 40))
        gal.paste(r, (x, y))

    tit = f"ART GALAPAGOS · SERIES C ({PALETAS[pal_key]['etiqueta'].upper()}) · 5-POSTER WALL SUITE"
    dg.text((W_gal / 2.0, 38), tit, font=f_sec, fill=(56, 50, 44), anchor="mm")
    dg.text((W_gal / 2.0, 66), "Option 1: Galapagos Archipelago (A0/A1) + Four Island Quadrangles (2×2 A2/A3) · Blender Cycles 3D Relief", font=f_note, fill=(94, 86, 78), anchor="mm")

    y_t = 96
    pegar(previews_dict["archipielago"], ox_top, y_t, w_big, h_big)
    for r_i, fila in enumerate([["santa_cruz", "san_cristobal"], ["floreana", "santiago"]]):
        for c_i, k in enumerate(fila):
            pegar(previews_dict[k], ox_top + w_big + 48 + c_i * (w_small + gap_g), y_t + r_i * (h_small + gap_g), w_small, h_small)

    y_bh = y_t + h_big + 50
    dg.text((W_gal / 2.0, y_bh), "Option 2: Five Equal Sheets in a Horizontal Row (Archipelago Centerpiece)", font=f_note, fill=(94, 86, 78), anchor="mm")
    y_b = y_bh + 32
    for idx, k in enumerate(["santiago", "santa_cruz", "archipielago", "san_cristobal", "floreana"]):
        pegar(previews_dict[k], ox_bot + idx * (w_row + 22), y_b, w_row, h_row)

    gal.save(out_path)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--entrega", default=str(ENTREGAS_DIR / "relieve-sobre-carta" / "serie-de-islas-en-hojas"))
    ap.add_argument("--dpi", type=int, default=200, help="PPP para máster A0 (200 ppp = 6622x9362 px)")
    ap.add_argument("--muestras", type=int, default=48)
    ap.add_argument("--paletas", nargs="+", default=["botanical", "terracotta", "sepia"])
    ap.add_argument("--hojas", nargs="+", default=[k for k, _ in ORDEN_HOJAS])
    ap.add_argument("--solo-preparar-dem", action="store_true")
    ap.add_argument("--solo-blender", action="store_true")
    ap.add_argument("--incluir-limpio", action="store_true", help="Añade versión alternativa trazo limpio en Santa Cruz botanical")
    ap.add_argument("--exportar-a2", action="store_true", help="Exporta además A2 300 ppp de las 4 islas en botanical (para 1 A0 + 2×2 A2)")
    args = ap.parse_args()

    cfg = json.loads((BASE / "islas_en.json").read_text(encoding="utf-8"))
    H = int(round(1189.0 / 25.4 * args.dpi))
    W = int(round(H * cfg["aspecto_hoja"]))
    s = H / 2000.0
    x0 = int(round(W * cfg["margen_x"]))
    mw = W - 2 * x0
    y0 = int(round(H * cfg["margen_sup"]))
    mh = H - y0 - int(round(H * cfg["margen_inf"]))

    # Paso 1: DEMs
    dems_meta = {}
    for key, _ in ORDEN_HOJAS:
        if key in args.hojas:
            _, meta = preparar_dem_hoja(key, cfg)
            dems_meta[key] = meta
    if args.solo_preparar_dem:
        return

    # Paso 2: Blender (si --solo-blender, solo renderiza y sale)
    if args.solo_blender:
        for key, _ in ORDEN_HOJAS:
            if key not in args.hojas:
                continue
            render_blender_luz(key, mw, mh, dems_meta[key], cfg["islas"][key], muestras=args.muestras)
        return

    osm = json.loads(OSM_PATH.read_text(encoding="utf-8"))
    nodes = {e["id"]: e for e in osm["elements"] if e["type"] == "node"}
    indice_arch = np.load(DEM_ORIG_DIR / "archipielago_indice.npy")
    grano_hoja = grano_papel_sintetico(W, H, fuerza=0.80)
    papel_ref_base = np.clip((np.array(PALETAS["botanical"]["papel"], np.float32)[None, None, :] + grano_hoja[y0:y0 + mh, x0:x0 + mw]) / 255.0, 0.0, 1.0)

    entrega = Path(args.entrega)
    dir_c = entrega / "serie-C-suite-5-hojas"
    dir_av = dir_c / "avances"
    dir_av.mkdir(parents=True, exist_ok=True)
    previews_por_pal = {p: {} for p in args.paletas}

    preset_base = componer.PRESETS["reinhard"]
    slug_map = dict(ORDEN_HOJAS)

    for key, slug in ORDEN_HOJAS:
        if key not in args.hojas:
            continue
        ic = cfg["islas"][key]
        meta = dems_meta[key]
        print(f"\n=== Serie C A0 ({W}x{H}, {args.dpi} ppp) · {key} ===")

        sol, cie = render_blender_luz(key, mw, mh, meta, ic, muestras=args.muestras)

        dem_pad = np.load(DEM_EN_DIR / f"{key}_dem.npy")
        ph, pw = dem_pad.shape
        m = meta["margen_dem"]
        f0, f1 = m / (1.0 + 2.0 * m), (1.0 + m) / (1.0 + 2.0 * m)
        z_in = dem_pad[int(round(ph * f0)):int(round(ph * f1)), int(round(pw * f0)):int(round(pw * f1))]
        ys_m = np.linspace(0, z_in.shape[0] - 1, mh)
        xs_m = np.linspace(0, z_in.shape[1] - 1, mw)
        z_map = ndi.map_coordinates(z_in, np.meshgrid(ys_m, xs_m, indexing="ij"), order=1, mode="nearest")
        tierra = z_map > 0.6
        del dem_pad, z_in

        T, _ = componer.calcular_relieve_T(sol, cie, tierra, preset_base)
        del sol, cie
        gc.collect()

        capas = preparar_capas_cartograficas(key, cfg, ic, meta, z_map, tierra, mw, mh, s, papel_ref_base, osm, nodes, usar_tinta=True)

        for pal_key in args.paletas:
            dir_m = dir_c / f"masters-A0-{pal_key}"
            hoja_f32 = componer_hoja_paleta(pal_key, key, cfg, ic, meta, capas, T, grano_hoja, indice_arch, W, H, x0, y0, mw, mh, s)
            ver_name = f"serieC-{pal_key}-{slug}"
            im8, p_tif, p_tif16, p_jpg, p_pdf = guardar_formatos(hoja_f32, dir_m, ver_name, "A0", dpi=args.dpi, guardar_16bits=True)
            print(f"  [{pal_key:10s}] A0 -> {p_tif.name}, {p_tif16.name}, {p_jpg.name}, {p_pdf.name}")

            # Vista previa 2000 px
            prev = im8.copy()
            prev.thumbnail((2000, 2000), Image.LANCZOS)
            prev.save(dir_av / f"C-{pal_key}-{slug}.png")
            previews_por_pal[pal_key][key] = prev

            # Exportar A2 (300 ppp = 4961x7016) de las 4 islas en botanical (para colgar con Archipiélago A0)
            if args.exportar_a2 and pal_key == "botanical" and key != "archipielago":
                im_a2 = im8.resize((4961, 7016), Image.LANCZOS)
                arr_a2 = np.asarray(im_a2, np.float32) / 255.0
                guardar_formatos(arr_a2, dir_c / "masters-A2-botanical", ver_name, "A2", dpi=300, guardar_16bits=False)
                print(f"  [{pal_key:10s}] A2 -> {ver_name}_A2_300ppp.tif/.jpg/.pdf")
                del im_a2, arr_a2

            # Recortes 1500 × 1000 px al 100 % real de A0 en Santa Cruz (botanical + terracotta + sepia) y Archipiélago
            if key == "santa_cruz":
                cw, ch = 1500, 1000
                ventanas = {
                    f"recorte-100-A0-{pal_key}-tinta-fina.png": (x0 + int(mw * 0.44), y0 + int(mh * 0.62)),
                    f"recorte-100-A0-{pal_key}-relieve.png": (x0 + int(mw * 0.36), y0 + int(mh * 0.48)),
                    f"recorte-100-A0-{pal_key}-texto-pequeno.png": (W // 2 - cw // 2, H - ch - int(H * 0.012)),
                }
                for fn, (rx0, ry0) in ventanas.items():
                    rx0 = max(0, min(rx0, W - cw))
                    ry0 = max(0, min(ry0, H - ch))
                    im8.crop((rx0, ry0, rx0 + cw, ry0 + ch)).save(dir_av / fn)
            elif key == "archipielago" and pal_key == "botanical":
                cw, ch = 1500, 1000
                im8.crop((x0 + int(mw * 0.14), y0 + int(mh * 0.36), x0 + int(mw * 0.14) + cw, y0 + int(mh * 0.36) + ch)).save(
                    dir_av / "recorte-100-A0-archipielago-isabela.png"
                )

            del hoja_f32, im8
            gc.collect()

        # Versión alternativa de trazo limpio (sin efecto tinta) en Santa Cruz botanical para comparar al 100 %
        if args.incluir_limpio and key == "santa_cruz":
            del capas
            gc.collect()
            capas_l = preparar_capas_cartograficas(key, cfg, ic, meta, z_map, tierra, mw, mh, s, papel_ref_base, osm, nodes, usar_tinta=False)
            hoja_l = componer_hoja_paleta("botanical", key, cfg, ic, meta, capas_l, T, grano_hoja, indice_arch, W, H, x0, y0, mw, mh, s, es_trazo_limpio=True)
            im8_l, p_tif_l, p_tif16_l, p_jpg_l, p_pdf_l = guardar_formatos(
                hoja_l, dir_c / "masters-A0-botanical-limpio", f"serieC-botanical-limpio-{slug}", "A0", dpi=args.dpi, guardar_16bits=True
            )
            print(f"  [botanical-limpio] A0 -> {p_tif_l.name}, {p_tif16_l.name}, {p_jpg_l.name}, {p_pdf_l.name}")
            prev_l = im8_l.copy()
            prev_l.thumbnail((2000, 2000), Image.LANCZOS)
            prev_l.save(dir_av / f"C-botanical-limpio-{slug}.png")
            im8_l.crop((x0 + int(mw * 0.44), y0 + int(mh * 0.62), x0 + int(mw * 0.44) + 1500, y0 + int(mh * 0.62) + 1000)).save(
                dir_av / "recorte-100-A0-botanical-limpio-tinta-fina.png"
            )
            del capas_l, hoja_l, im8_l
        else:
            del capas

        del z_map, tierra, T
        gc.collect()

    # Montajes de pared de las 5 hojas por paleta
    for pal_key in args.paletas:
        if len(previews_por_pal[pal_key]) == 5:
            out_m = dir_av / f"C-montaje-5-hojas-{pal_key}.png"
            generar_montaje_5hojas(previews_por_pal[pal_key], pal_key, out_m)
            print("Montaje 5 hojas:", out_m)


if __name__ == "__main__":
    main()
