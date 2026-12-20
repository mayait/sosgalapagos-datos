# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Colección Art Galápagos · paso 1: alinear Copernicus GLO-30 para cada spot de la carta de 1953.

Reutiliza la retícula de la carta n.º 1375 (1953) y calcula un ajuste local por isla
(correlación entre el tinte ocre del escaneo y la máscara Copernicus) para cada spot
definido en `spots.json`.

Uso:
  /usr/bin/lockf -k /tmp/art-galapagos-ligero.lock nice -n 10 \
    geodatos/.venv/bin/python -I \
    arte-mapas/coleccion-galapagos/01_alinear_serie.py [spot1 spot2 ...]
"""
import glob
import json
import os
import sys
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image
from rasterio.merge import merge
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None

AQUI = Path(__file__).resolve().parent
ESCANEO = Path(os.environ.get(
    "ESCANEO_1953",
    AQUI.parent / "volcanes-del-oeste" / "descargas" / "carta1375_1953.jpg",
))
DEM_DIR = Path(os.environ.get("DEM_DIR", os.environ.get("GEODATOS_DESCARGAS", "geodatos/descargas") + "/dem"))
TRABAJO = AQUI / "trabajo"
TRABAJO.mkdir(parents=True, exist_ok=True)


def merc(lat):
    return np.degrees(np.log(np.tan(np.pi / 4.0 + np.radians(lat) / 2.0)))


def inv_merc(y):
    return np.degrees(2.0 * np.arctan(np.exp(np.radians(y))) - np.pi / 2.0)


def detectar_reticula(gris):
    def centro(perfil, base):
        perfil = perfil - np.median(perfil)
        i = int(perfil.argmax())
        j = np.arange(max(i - 3, 0), min(i + 4, len(perfil)))
        return base + float((perfil[j] * j).sum() / perfil[j].sum()), float(perfil[i])

    w = 90
    mer, par = {}, {}
    for lon, x0 in [(-92, 1198), (-91, 3530), (-90, 5860), (-89, 8190)]:
        pts = []
        for y in range(700, 10400, 400):
            c, f = centro(np.median(255.0 - gris[y:y + 400, x0 - w:x0 + w], axis=0), x0 - w)
            if f > 55:
                pts.append((y + 200.0, c))
        pts = np.array(pts)
        mer[lon] = np.polyfit(pts[:, 0], pts[:, 1], 1)

    for lat, y0 in [(1, 2630), (0, 4960), (-1, 7310)]:
        pts = []
        for x in range(600, 8900, 400):
            c, f = centro(np.median(255.0 - gris[y0 - w:y0 + w, x:x + 400], axis=1), y0 - w)
            if f > 55:
                pts.append((x + 200.0, c))
        pts = np.array(pts)
        par[lat] = np.polyfit(pts[:, 0], pts[:, 1], 1)

    src, dst = [], []
    for lon, (a, b) in mer.items():
        for lat, (c, d) in par.items():
            y = (c * b + d) / (1.0 - a * c)
            src.append((lon, merc(lat), 1.0))
            dst.append((a * y + b, y))
    src, dst = np.array(src), np.array(dst)
    A, *_ = np.linalg.lstsq(src, dst, rcond=None)
    res = src @ A - dst
    return A, float(np.abs(res).max())


def mascara_tierra_carta(rgb_u8, m_mod):
    r = rgb_u8[..., 0].astype(np.int16)
    g = rgb_u8[..., 1].astype(np.int16)
    ocre = (r > 180) & ((r - g) > 5) & ((r - g) < 34)
    ocre = ndi.median_filter(ocre.astype(np.uint8), size=5).astype(bool)
    ocre &= ndi.distance_transform_edt(~m_mod) < 30
    ocre = ndi.binary_closing(ocre, iterations=5)
    ocre = ndi.binary_fill_holes(ocre)
    ocre = ndi.binary_opening(ocre, iterations=2)
    return ocre


def correlacion_desplazamiento(m_carta, m_dem, max_shift=22):
    best_s, best_dx, best_dy = -1.0, 0, 0
    c_f = ndi.gaussian_filter(m_carta.astype(np.float32), 2.0)
    d_f = ndi.gaussian_filter(m_dem.astype(np.float32), 2.0)
    h, w = c_f.shape
    for paso, radio, cx0, cy0 in [(3, max_shift, 0, 0), (1, 4, None, None)]:
        if cx0 is None:
            cx0, cy0 = best_dx, best_dy
        for dy in range(cy0 - radio, cy0 + radio + 1, paso):
            for dx in range(cx0 - radio, cx0 + radio + 1, paso):
                y0c = max(0, dy); y1c = min(h, h + dy)
                x0c = max(0, dx); x1c = min(w, w + dx)
                y0d = max(0, -dy); y1d = min(h, h - dy)
                x0d = max(0, -dx); x1d = min(w, w - dx)
                if y1c <= y0c or x1c <= x0c:
                    continue
                inter = float((c_f[y0c:y1c, x0c:x1c] * d_f[y0d:y1d, x0d:x1d]).sum())
                if inter > best_s:
                    best_s, best_dx, best_dy = inter, dx, dy
    return best_dx, best_dy


def main():
    cfg_all = json.loads((AQUI / "spots.json").read_text())["spots"]
    nombres = sys.argv[1:] if len(sys.argv) > 1 else list(cfg_all.keys())

    print("1. Leyendo carta 1375 (1953) y retícula...", flush=True)
    im = Image.open(ESCANEO).convert("RGB")
    rgb = np.asarray(im)
    gris = rgb.mean(axis=2).astype(np.float32)
    A, res_max = detectar_reticula(gris)
    px_por_grado = float(np.hypot(A[0, 0], A[0, 1]))
    m_por_px = 111319.5 / px_por_grado
    M = np.vstack([A.T, [0.0, 0.0, 1.0]])
    Minv = np.linalg.inv(M)
    print(f"   Retícula: residuo máx={res_max:.2f} px | {px_por_grado:.1f} px/° | {m_por_px:.2f} m/px", flush=True)

    print("2. Cargando mosaico Copernicus GLO-30...", flush=True)
    rutas = sorted(glob.glob(str(DEM_DIR / "Copernicus_DSM_COG_10_*_DEM.tif")))
    srcs = [rasterio.open(r) for r in rutas]
    dem_arr, trans = merge(srcs)
    for s in srcs:
        s.close()
    dem = np.maximum(dem_arr[0].astype(np.float32), 0.0)
    Tinv = ~trans

    def muestrear_dem(xx_px, yy_px):
        lon = Minv[0, 0] * xx_px + Minv[0, 1] * yy_px + Minv[0, 2]
        my = Minv[1, 0] * xx_px + Minv[1, 1] * yy_px + Minv[1, 2]
        lat = inv_merc(my)
        col, row = Tinv * (lon, lat)
        z_out = ndi.map_coordinates(dem, [row - 0.5, col - 0.5], order=3, mode="constant", cval=0.0)
        return np.maximum(z_out, 0.0).astype(np.float32)

    for nombre in nombres:
        sp = cfg_all[nombre]
        x0, y0, x1, y1 = sp["recorte"]
        margen = int(sp["margen"])
        px0, py0, px1, py1 = x0 - margen, y0 - margen, x1 + margen, y1 + margen
        Hp, Wp = py1 - py0, px1 - px0
        print(f"\n=== Spot: {nombre} ({x1-x0}x{y1-y0} px) ===", flush=True)

        im.crop((x0, y0, x1, y1)).save(TRABAJO / f"{nombre}_carta.png")
        sub_rgb = rgb[py0:py1, px0:px1]

        yy, xx = np.mgrid[py0:py1, px0:px1].astype(np.float32)
        z0 = muestrear_dem(xx, yy)
        m_carta = mascara_tierra_carta(sub_rgb, z0 > 0.5)

        desplazamientos = {}
        centros, shifts = [], []
        for s_nom, (sxa, sya, sxb, syb) in sp["sectores"].items():
            xa, ya = max(0, sxa - px0), max(0, sya - py0)
            xb, yb = min(Wp, sxb - px0), min(Hp, syb - py0)
            if xb <= xa + 20 or yb <= ya + 20:
                continue
            mc = m_carta[ya:yb, xa:xb]
            md = z0[ya:yb, xa:xb] > 1.0
            if mc.sum() < 80 or md.sum() < 80:
                continue
            dx, dy = correlacion_desplazamiento(mc, md, max_shift=22)
            md_s = ndi.shift(md.astype(np.float32), (dy, dx), order=0) > 0.5
            iou_a = float((mc & md).sum() / max(1, (mc | md).sum()))
            iou_d = float((mc & md_s).sum() / max(1, (mc | md_s).sum()))
            desplazamientos[s_nom] = {"dx": int(dx), "dy": int(dy), "iou_antes": round(iou_a, 4), "iou_despues": round(iou_d, 4)}
            print(f"   {s_nom:15s}: dx={dx:+3d}, dy={dy:+3d} | IoU {iou_a:.3f} → {iou_d:.3f}", flush=True)
            cy, cx = ndi.center_of_mass(md)
            centros.append((cx + xa, cy + ya))
            shifts.append((dx, dy))

        dx_map = np.zeros((Hp, Wp), dtype=np.float32)
        dy_map = np.zeros((Hp, Wp), dtype=np.float32)
        if centros:
            paso = 16
            gy, gx = np.mgrid[0:Hp:paso, 0:Wp:paso].astype(np.float32)
            wsum = np.zeros_like(gx)
            dx_g = np.zeros_like(gx)
            dy_g = np.zeros_like(gx)
            sigma = 320.0
            for (cx, cy), (sdx, sdy) in zip(centros, shifts):
                d2 = (gx - cx) ** 2 + (gy - cy) ** 2
                w = np.exp(-d2 / (2.0 * sigma * sigma)) + 1e-6
                dx_g += w * sdx
                dy_g += w * sdy
                wsum += w
            dx_g /= wsum
            dy_g /= wsum
            cy_i, cx_i = np.mgrid[0:Hp, 0:Wp].astype(np.float32) / paso
            dx_map = ndi.map_coordinates(dx_g, [cy_i, cx_i], order=1, mode="nearest")
            dy_map = ndi.map_coordinates(dy_g, [cy_i, cx_i], order=1, mode="nearest")

        z_final = muestrear_dem(xx - dx_map, yy - dy_map)
        z_final = np.where(z_final < 0.5, 0.0, z_final).astype(np.float32)
        np.save(TRABAJO / f"{nombre}_z.npy", z_final)

        info = {
            "spot": nombre,
            "recorte": [x0, y0, x1, y1],
            "margen": margen,
            "tamano_recorte": [x1 - x0, y1 - y0],
            "m_por_px": m_por_px,
            "cota_max_m": float(z_final.max()),
            "desplazamientos": desplazamientos,
        }
        (TRABAJO / f"{nombre}_ajuste.json").write_text(json.dumps(info, indent=2, ensure_ascii=False))

        # Control visual rápido
        ctl = sub_rgb[margen:-margen, margen:-margen].copy()
        zc = z_final[margen:-margen, margen:-margen]
        m_mod = zc > 1.0
        borde = m_mod ^ ndi.binary_erosion(m_mod, iterations=2)
        ctl[borde] = (220, 35, 35)
        ci = Image.fromarray(ctl)
        ci.thumbnail((1400, 1400), Image.LANCZOS)
        ci.save(TRABAJO / f"{nombre}_control.jpg", quality=90)
        print(f"   Guardado {nombre}_z.npy ({z_final.shape}, max={z_final.max():.1f} m)", flush=True)


if __name__ == "__main__":
    main()
