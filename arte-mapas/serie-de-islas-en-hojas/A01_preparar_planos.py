# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Serie A · paso 1: recortar los 4 planos 1:36 000 de 1953 y alinear el DEM Copernicus.

NO deforma el escaneo histórico: conserva intacta la tinta grabada de Admiralty Chart
No. 1375 (1953, dominio público, 16 342 × 11 237 px) y proyecta el relieve Copernicus
DEM GLO-30 a los píxeles exactos de cada plano.

Para cada plano (Bahía Academy, Bahía Stephens, Villamil, Bahía Elizabeth):
  1. Recorta el plano completo con su marco graduado al minuto original, limpiando solo
     los restos del borde vecino fuera del marco exterior.
  2. Ajusta una transformación afín (lon, lat) -> (x, y) maximizando la correlación entre
     la máscara ocre de tierra del plano de 1953 y la costa moderna de Copernicus GLO-30.
  3. Genera el DEM proyectado a los píxeles exactos del plano (con 10 % de margen exterior
     para sombras arrojadas en Blender y suavizado suave de subpíxel en las alturas).
  4. Guarda una imagen de control con la costa Copernicus sobre el escaneo de 1953.

Uso:
  nice -n 10 python -I A01_preparar_planos.py [--planos bahia_stephens ...]
"""
import argparse
import glob
import json
import math
import os
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image
from rasterio.merge import merge
from scipy import ndimage as ndi
from scipy.optimize import minimize

Image.MAX_IMAGE_PIXELS = None

BASE = Path(__file__).resolve().parent
DEM_DIR = Path(os.environ.get("DEM_DIR", os.path.join(os.environ.get("GEODATOS_DESCARGAS", str(BASE.parents[1] / "geodatos" / "descargas")), "dem")))
CARTA_1953 = BASE / "datos" / "fuentes_historicas" / "admiralty_1375_1953.jpg"
OUT_DIR = BASE / "datos" / "serie_A"


def mascara_tierra_1953(rgb_u8, margen_px):
    """Detecta el lavado ocre de tierra dentro del marco interior del plano de 1953."""
    r = rgb_u8[..., 0].astype(np.float32)
    g = rgb_u8[..., 1].astype(np.float32)
    b = rgb_u8[..., 2].astype(np.float32)
    # En los planos de 1953:
    # - Mar abierto: casi blanco-crema (R~253, G~252, B~235) -> R-B ~ 18, G-B ~ 17
    # - Bajíos (<3 brazas): verde-celadón pálido (G >= R-2, G > B+8)
    # - Tierra: ocre/salmón pálido (R > G + 4 y R > B + 20)
    tierra = ((r - g) > 4.5) & ((r - b) > 20.0) & (r > 185.0)
    # Excluir el borde exterior graduado
    ml, mt, mr, mb = margen_px
    h, w = tierra.shape
    tierra[:mt, :] = False
    tierra[h - mb:, :] = False
    tierra[:, :ml] = False
    tierra[:, w - mr:] = False
    # Cerrar huecos de texto/escalas impresas sobre tierra
    tierra = ndi.binary_closing(tierra, iterations=6)
    tierra = ndi.binary_opening(tierra, iterations=2)
    return tierra


def optimizar_ajuste(tierra_scan, dem_full, tr, lon_aprox, lat_aprox, margen_px):
    """Encuentra (lon_c, lat_c, deg_per_px_x, deg_per_px_y, rot_rad) maximizando IoU con Copernicus."""
    H, W = tierra_scan.shape
    ml, mt, mr, mb = margen_px
    # Trabajar sobre una rejilla reducida (~320 px de ancho) para búsqueda rápida y robusta
    escala = 320.0 / float(W)
    sw = int(round(W * escala))
    sh = int(round(H * escala))
    t_small = np.asarray(
        Image.fromarray((tierra_scan * 255).astype(np.uint8)).resize((sw, sh), Image.BILINEAR),
        np.float32
    ) > 127.0
    # Máscara válida interior (sin marco graduado)
    val = np.zeros((sh, sw), bool)
    val[int(mt * escala):sh - int(mb * escala), int(ml * escala):sw - int(mr * escala)] = True

    xs = (np.arange(sw, dtype=np.float32) - sw / 2.0) / escala
    ys = (np.arange(sh, dtype=np.float32) - sh / 2.0) / escala
    X, Y = np.meshgrid(xs, ys)

    # Estimación inicial desde la escala natural 1:36 000 (~48 500 px/grado) y bbox aproximado
    iw = W - ml - mr
    ih = H - mt - mb
    lon_c0 = 0.5 * (lon_aprox[0] + lon_aprox[1])
    lat_c0 = 0.5 * (lat_aprox[0] + lat_aprox[1])
    dpx0 = (lon_aprox[1] - lon_aprox[0]) / float(iw)
    dpy0 = (lat_aprox[1] - lat_aprox[0]) / float(ih)

    # Distancia suavizada para gradiente suave en la optimización
    dt_in = ndi.distance_transform_edt(t_small)
    dt_out = ndi.distance_transform_edt(~t_small)
    campo = np.clip(dt_in - dt_out, -25.0, 25.0)

    def evaluar(params, usar_iou=False):
        lon_c, lat_c, dpx, dpy, ang = params
        ca, sa = math.cos(ang), math.sin(ang)
        xr = ca * X - sa * Y
        yr = sa * X + ca * Y
        lon = lon_c + xr * dpx
        lat = lat_c - yr * dpy
        col = (lon - tr.c) / tr.a - 0.5
        row = (lat - tr.f) / tr.e - 0.5
        z = ndi.map_coordinates(dem_full, [row, col], order=1, mode="constant", cval=0.0)
        td = (z > 1.0) & val
        ts = t_small & val
        if usar_iou:
            inter = np.logical_and(td, ts).sum()
            union = np.logical_or(td, ts).sum()
            return -(inter / max(union, 1))
        # Puntuación combinada IoU + campo de distancia (evita mínimos locales)
        inter = np.logical_and(td, ts).sum()
        union = np.logical_or(td, ts).sum()
        iou = inter / max(union, 1)
        # Borde de td debería caer cerca de 0 en campo
        borde = td ^ ndi.binary_erosion(td)
        pen = float(np.abs(campo[borde]).mean()) if borde.any() else 25.0
        return -iou + 0.015 * pen

    # Barrido grueso de (lon_c, lat_c) en 7x7 alrededor de la estimación inicial
    best_p = [lon_c0, lat_c0, dpx0, dpy0, 0.0]
    best_v = evaluar(best_p)
    for dl in np.linspace(-0.010, 0.010, 9):
        for da in np.linspace(-0.010, 0.010, 9):
            p = [lon_c0 + dl, lat_c0 + da, dpx0, dpy0, 0.0]
            v = evaluar(p)
            if v < best_v:
                best_v = v
                best_p = p

    # Refinamiento Powell / Nelder-Mead sobre los 5 parámetros
    res1 = minimize(
        evaluar, best_p, method="Nelder-Mead",
        options={"xatol": 1e-6, "fatol": 1e-4, "maxiter": 400}
    )
    res2 = minimize(
        lambda p: evaluar(p, usar_iou=True), res1.x, method="Nelder-Mead",
        options={"xatol": 1e-6, "fatol": 1e-4, "maxiter": 300}
    )
    p_fin = res2.x if res2.fun <= evaluar(res1.x, usar_iou=True) else res1.x
    iou_fin = -evaluar(p_fin, usar_iou=True)
    return [float(v) for v in p_fin], float(iou_fin)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--planos", nargs="*", default=None)
    args = ap.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    cfg = json.loads((BASE / "serie_A_planos_1953.json").read_text(encoding="utf-8"))
    sel = args.planos or list(cfg["planos"].keys())

    # Cargar mosaico Copernicus DEM GLO-30
    rutas = sorted(glob.glob(str(DEM_DIR / "Copernicus_DSM_COG_10_*_DEM.tif")))
    assert rutas, f"Faltan teselas Copernicus en {DEM_DIR}"
    fuentes = [rasterio.open(p) for p in rutas]
    mos, tr = merge(fuentes, nodata=0)
    dem_full = np.nan_to_num(mos[0].astype(np.float32))
    dem_full[dem_full < 0] = 0.0
    for f in fuentes:
        f.close()

    carta = Image.open(CARTA_1953).convert("RGB")
    margen_dem = 0.10

    for nombre in sel:
        pc = cfg["planos"][nombre]
        x0, y0, x1, y1 = pc["bbox_1953"]
        crop = carta.crop((x0, y0, x1, y1))
        W, H = crop.size
        rgb = np.asarray(crop)

        # Guardar recorte sin pérdida del escaneo original de 1953 (sin deformar jamás!)
        crop.save(OUT_DIR / f"{nombre}_scan.png")

        # Detectar tierra en 1953 y ajustar Copernicus DEM a los píxeles exactos del escaneo
        t_scan = mascara_tierra_1953(rgb, pc["margen_borde_px"])
        params, iou = optimizar_ajuste(
            t_scan, dem_full, tr, pc["lon_aprox"], pc["lat_aprox"], pc["margen_borde_px"]
        )
        lon_c, lat_c, dpx, dpy, ang = params
        ca, sa = math.cos(ang), math.sin(ang)

        # Muestrear Copernicus DEM en una malla con 10 % de padding (resolución ~1800 px ancho
        # para Blender: mucho más fina que el DEM 30 m y muy suave con spline cúbico)
        dw = 1800
        dh = int(round(dw * (H / float(W))))
        pw = int(round(dw * (1.0 + 2.0 * margen_dem)))
        ph = int(round(dh * (1.0 + 2.0 * margen_dem)))

        # Coordenadas en píxeles del escaneo original (de -margen*W a (1+margen)*W)
        ux = np.linspace(-margen_dem * W, (1.0 + margen_dem) * W, pw) - W / 2.0
        uy = np.linspace(-margen_dem * H, (1.0 + margen_dem) * H, ph) - H / 2.0
        UX, UY = np.meshgrid(ux, uy)
        xr = ca * UX - sa * UY
        yr = sa * UX + ca * UY
        lon = lon_c + xr * dpx
        lat = lat_c - yr * dpy
        col = (lon - tr.c) / tr.a - 0.5
        row = (lat - tr.f) / tr.e - 0.5
        # Interpolación bilineal + ligero suavizado para evitar facetas del paso 30 m al ampliar 1:36 000
        z = ndi.map_coordinates(dem_full, [row, col], order=1, mode="constant", cval=0.0).astype(np.float32)
        z[z < 0] = 0.0
        # Suavizado ligero de 1,8 celdas del DEM (~55 m) respetando el cero marino
        tierra_z = z > 0.4
        z_s = ndi.gaussian_filter(z, sigma=max(1.5, pw / 360.0))
        z = np.where(tierra_z, np.maximum(0.0, z_s), 0.0).astype(np.float32)
        np.save(OUT_DIR / f"{nombre}_dem.npy", z)

        # Tamaño del píxel de la malla DEM en metros
        span_lon_pad = (1.0 + 2.0 * margen_dem) * W * abs(dpx)
        m_px = (span_lon_pad * 111320.0 * math.cos(math.radians(lat_c))) / (pw - 1)

        # Imagen de control de ajuste (costa Copernicus en rojo sobre el escaneo de 1953)
        f0 = margen_dem / (1.0 + 2.0 * margen_dem)
        f1 = (1.0 + margen_dem) / (1.0 + 2.0 * margen_dem)
        z_in = z[int(round(ph * f0)):int(round(ph * f1)), int(round(pw * f0)):int(round(pw * f1))]
        t_in = z_in > 0.8
        borde_c = t_in ^ ndi.binary_erosion(t_in, iterations=2)
        prev = crop.copy()
        prev.thumbnail((1100, 1100), Image.LANCZOS)
        p_arr = np.asarray(prev).copy()
        b_small = np.asarray(
            Image.fromarray((borde_c * 255).astype(np.uint8)).resize(prev.size, Image.NEAREST)
        ) > 127
        p_arr[b_small] = (210, 45, 35)
        Image.fromarray(p_arr).save(OUT_DIR / f"{nombre}_control_ajuste.png")

        meta = {
            "nombre": nombre,
            "scan_size": [W, H],
            "margen_borde_px": pc["margen_borde_px"],
            "margen_dem": margen_dem,
            "dem_shape": [int(ph), int(pw)],
            "m_px": float(m_px),
            "z_max": float(z.max()),
            "ajuste_params": {
                "lon_c": lon_c, "lat_c": lat_c,
                "deg_per_px_x": dpx, "deg_per_px_y": dpy,
                "rot_deg": math.degrees(ang),
            },
            "iou_costa": round(iou, 4),
        }
        (OUT_DIR / f"{nombre}_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        print(
            f"  {nombre:16s}: scan={W}x{H} | DEM={pw}x{ph} ({m_px:.2f} m/px, zmax={z.max():.1f} m) | "
            f"IoU={iou:.3f} | rot={math.degrees(ang):+.2f}°"
        )


if __name__ == "__main__":
    main()
