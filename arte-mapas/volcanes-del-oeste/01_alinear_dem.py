# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Volcanes del oeste · paso 1: alinear el DEM Copernicus GLO-30 a la carta de 1953.

No se deforma la carta: se lleva la elevación moderna (Copernicus GLO-30, 30 m)
al espacio de píxeles exacto del escaneo de la carta 1375 del Almirantazgo (1953),
conservando intactos la tinta, las curvas de nivel, las sondas y las etiquetas.

  1. Retícula: detecta los meridianos 92°–89° O y los paralelos 1° N, 0° y 1° S
     para obtener una transformación afín global (lon, latitud Mercator) → (x, y).
  2. Ajuste fino por isla / sector: compara la máscara de tierra pintada en la carta
     con la máscara moderna de Copernicus y calcula el pequeño desplazamiento (en px)
     de Fernandina, Isabela (por sectores norte/centro/sur suavemente interpolados),
     Roca Redonda, Tortuga, Pinzón y Santiago oeste.
  3. Rejilla con margen de 250 px alrededor del encuadre vertical (3100 × 4384 px)
     para que las sombras muy rasantes entren completas desde los bordes.

Salidas en trabajo/:
  z_oeste.npy          elevación (m, float32) en la rejilla con margen (3600 × 4884)
  carta_recorte.png    recorte exacto sin comprimir del escaneo (3100 × 4384)
  ajuste.json          parámetros de retícula, encuadre y desplazamientos
  control_ajuste.jpg   comprobación visual: costa y calderas modernas sobre la carta

Uso:
  /Users/julian/dev/sosgalapagos-datos/geodatos/.venv/bin/python -I arte-mapas/volcanes-del-oeste/01_alinear_dem.py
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
ESCANEO = Path(os.environ.get("ESCANEO_1953", AQUI / "descargas" / "carta1375_1953.jpg"))
DEM_DIR = Path(os.environ.get("DEM_DIR", "/Users/julian/dev/sosgalapagos-datos/geodatos/descargas/dem"))
TRABAJO = AQUI / "trabajo"
TRABAJO.mkdir(parents=True, exist_ok=True)

# Encuadre vertical principal (proporción exacta 1:√2 = 3100 × 4384 px)
# Cubre Roca Redonda, Fernandina, Canal Bolívar e Isabela completa (Wolf, Darwin,
# Alcedo, Sierra Negra, Cerro Azul e I. Tortuga), con 92° O y 91° O dentro del marco
# y sin recortar rótulos de Pinta/Marchena en la esquina superior derecha.
RECORTE = (1120, 4020, 4220, 8404)  # x0, y0, x1, y1
MARGEN = 250                        # px extra a cada lado para sombras rasantes


def merc(lat):
    return np.degrees(np.log(np.tan(np.pi / 4.0 + np.radians(lat) / 2.0)))


def inv_merc(y):
    return np.degrees(2.0 * np.arctan(np.exp(np.radians(y))) - np.pi / 2.0)


def detectar_reticula(gris):
    """Ajusta una afín (lon, merc(lat)) → (x, y) usando los meridianos y paralelos grabados."""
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
        mer[lon] = np.polyfit(pts[:, 0], pts[:, 1], 1)  # x = a*y + b

    for lat, y0 in [(1, 2630), (0, 4960), (-1, 7310)]:
        pts = []
        for x in range(600, 8900, 400):
            c, f = centro(np.median(255.0 - gris[y0 - w:y0 + w, x:x + 400], axis=1), y0 - w)
            if f > 55:
                pts.append((x + 200.0, c))
        pts = np.array(pts)
        par[lat] = np.polyfit(pts[:, 0], pts[:, 1], 1)  # y = c*x + d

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
    """Detecta el tinte ocre de las islas en la carta de 1953 (separado del mar por R - G)."""
    r = rgb_u8[..., 0].astype(np.int16)
    g = rgb_u8[..., 1].astype(np.int16)
    # Mar ≈ (254, 255, 242) → R - G ≈ -1; tierra ocre ≈ (245, 232, 206) → R - G ≈ +13.
    ocre = (r > 185) & ((r - g) > 6) & ((r - g) < 32)
    ocre = ndi.median_filter(ocre.astype(np.uint8), size=5).astype(bool)
    # Descarta manchas de humedad lejos de la tierra moderna (carta aérea de 1942: error < 1 km)
    ocre &= ndi.distance_transform_edt(~m_mod) < 30
    ocre = ndi.binary_closing(ocre, iterations=6)
    ocre = ndi.binary_fill_holes(ocre)
    ocre = ndi.binary_opening(ocre, iterations=2)
    return ocre


def correlacion_desplazamiento(m_carta, m_dem, max_shift=35):
    """Encuentra (dx, dy) entero que maximiza el solape de m_dem desplazada sobre m_carta."""
    # Correlación rápida en un entorno [-max_shift, max_shift]
    best_s, best_dx, best_dy = -1.0, 0, 0
    # Usa los bordes + relleno suavizado para gran precisión costera
    c_f = ndi.gaussian_filter(m_carta.astype(np.float32), 2.0)
    d_f = ndi.gaussian_filter(m_dem.astype(np.float32), 2.0)
    # Búsqueda gruesa paso 3, luego fina paso 1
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
    if not ESCANEO.exists():
        sys.exit(f"Falta el escaneo: {ESCANEO}")

    print("1. Leyendo escaneo y detectando retícula...", flush=True)
    im = Image.open(ESCANEO).convert("RGB")
    rgb = np.asarray(im)
    gris = rgb.mean(axis=2).astype(np.float32)

    A, res_max = detectar_reticula(gris)
    px_por_grado = float(np.hypot(A[0, 0], A[0, 1]))
    m_por_px = 111319.5 / px_por_grado
    print(f"   Retícula: residuo máx = {res_max:.2f} px | {px_por_grado:.1f} px/° | {m_por_px:.2f} m/px", flush=True)

    M = np.vstack([A.T, [0.0, 0.0, 1.0]])
    Minv = np.linalg.inv(M)

    x0, y0, x1, y1 = RECORTE
    px0, py0 = x0 - MARGEN, y0 - MARGEN
    px1, py1 = x1 + MARGEN, y1 + MARGEN
    Hp, Wp = py1 - py0, px1 - px0

    # Guarda el recorte exacto sin pérdida (PNG) para la composición
    im.crop(RECORTE).save(TRABAJO / "carta_recorte.png")
    sub_rgb = rgb[py0:py1, px0:px1]

    print("2. Leyendo teselas Copernicus GLO-30...", flush=True)
    rutas = sorted(glob.glob(str(DEM_DIR / "Copernicus_DSM_COG_10_*_DEM.tif")))
    if not rutas:
        sys.exit(f"No hay teselas DEM en {DEM_DIR}")
    srcs = [rasterio.open(r) for r in rutas]
    dem_arr, trans = merge(srcs)
    for s in srcs:
        s.close()
    dem = np.maximum(dem_arr[0].astype(np.float32), 0.0)
    Tinv = ~trans
    print(f"   Mosaico DEM: {dem.shape}, cota máx = {dem.max():.1f} m", flush=True)

    def muestrear_dem(xx_px, yy_px):
        lon = Minv[0, 0] * xx_px + Minv[0, 1] * yy_px + Minv[0, 2]
        my = Minv[1, 0] * xx_px + Minv[1, 1] * yy_px + Minv[1, 2]
        lat = inv_merc(my)
        col, row = Tinv * (lon, lat)
        z_out = ndi.map_coordinates(dem, [row - 0.5, col - 0.5], order=3, mode="constant", cval=0.0)
        return np.maximum(z_out, 0.0).astype(np.float32)

    print("3. Muestreando DEM global en la rejilla con margen...", flush=True)
    yy, xx = np.mgrid[py0:py1, px0:px1].astype(np.float32)
    z0 = muestrear_dem(xx, yy)

    print("4. Ajuste fino local por isla (correlación con la máscara ocre de la carta)...", flush=True)
    m_carta = mascara_tierra_carta(sub_rgb, z0 > 0.5)
    # Cajas aproximadas en coordenadas de la subimagen (x - px0, y - py0) para cada isla/sector
    sectores = {
        "roca_redonda":  (1950 - px0, 4100 - py0, 2400 - px0, 4480 - py0),
        "fernandina":    (1900 - px0, 5400 - py0, 2720 - px0, 6150 - py0),
        "isabela_norte": (2100 - px0, 4480 - py0, 3300 - px0, 5680 - py0),  # Wolf + Darwin
        "isabela_centro":(2850 - px0, 5600 - py0, 3700 - px0, 6420 - py0),  # Alcedo + Istmo Perry
        "isabela_sur":   (2250 - px0, 6350 - py0, 4050 - px0, 7550 - py0),  # Sierra Negra + Cerro Azul
        "santiago_oeste":(3650 - px0, 5150 - py0, 4520 - px0, 6080 - py0),  # borde este
        "pinzon":        (4020 - px0, 6100 - py0, 4380 - px0, 6450 - py0),
    }

    desplazamientos = {}
    centros = []
    shifts = []
    for nombre, (xa, ya, xb, yb) in sectores.items():
        xa, ya = max(0, xa), max(0, ya)
        xb, yb = min(Wp, xb), min(Hp, yb)
        mc = m_carta[ya:yb, xa:xb]
        md = z0[ya:yb, xa:xb] > 1.0
        if mc.sum() < 150 or md.sum() < 150:
            desplazamientos[nombre] = {"dx": 0, "dy": 0, "nota": "sin masa suficiente"}
            continue
        dx, dy = correlacion_desplazamiento(mc, md, max_shift=20)
        # Comprueba solape IoU antes y después
        md_s = ndi.shift(md.astype(np.float32), (dy, dx), order=0) > 0.5
        iou_antes = float((mc & md).sum() / max(1, (mc | md).sum()))
        iou_desp = float((mc & md_s).sum() / max(1, (mc | md_s).sum()))
        desplazamientos[nombre] = {
            "dx": int(dx), "dy": int(dy),
            "iou_antes": round(iou_antes, 4),
            "iou_despues": round(iou_desp, 4),
        }
        print(f"   {nombre:16s}: dx={dx:+3d} px, dy={dy:+3d} px | IoU {iou_antes:.3f} → {iou_desp:.3f}", flush=True)
        # Centro de masa de la isla en la subimagen para interpolar suavemente el campo
        cy, cx = ndi.center_of_mass(md)
        centros.append((cx + xa, cy + ya))
        shifts.append((dx, dy))

    # Campo suave de desplazamiento (IDW suavizado) para no partir Isabela entre sectores
    dx_map = np.zeros((Hp, Wp), dtype=np.float32)
    dy_map = np.zeros((Hp, Wp), dtype=np.float32)
    if centros:
        # Calcula sobre rejilla gruesa (paso 16) y amplía bilinealmente
        paso = 16
        gy, gx = np.mgrid[0:Hp:paso, 0:Wp:paso].astype(np.float32)
        wsum = np.zeros_like(gx)
        dx_g = np.zeros_like(gx)
        dy_g = np.zeros_like(gx)
        sigma = 380.0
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

    print("5. Remuestreando DEM final con el campo de ajuste local...", flush=True)
    # Si la tierra del DEM necesita moverse (+dx, +dy) para caer sobre la carta,
    # entonces el píxel (x, y) de la carta lee el DEM en (x - dx, y - dy).
    z_final = muestrear_dem(xx - dx_map, yy - dy_map)
    # Limpia micro-ruido costero (< 0.5 m)
    z_final = np.where(z_final < 0.5, 0.0, z_final).astype(np.float32)
    np.save(TRABAJO / "z_oeste.npy", z_final)

    info = {
        "escaneo": str(ESCANEO),
        "recorte": list(RECORTE),
        "margen": MARGEN,
        "rejilla_margen": [px0, py0, px1, py1],
        "tamano_recorte": [x1 - x0, y1 - y0],
        "tamano_rejilla": [Wp, Hp],
        "px_por_grado": px_por_grado,
        "m_por_px": m_por_px,
        "residuo_reticula_px": res_max,
        "cota_max_m": float(z_final.max()),
        "desplazamientos": desplazamientos,
    }
    (TRABAJO / "ajuste.json").write_text(json.dumps(info, indent=2, ensure_ascii=False))

    # Imagen de control visual sobre el recorte (sin margen)
    ctl = sub_rgb[MARGEN:-MARGEN, MARGEN:-MARGEN].copy()
    zc = z_final[MARGEN:-MARGEN, MARGEN:-MARGEN]
    m_mod = zc > 1.0
    borde = m_mod ^ ndi.binary_erosion(m_mod, iterations=2)
    ctl[borde] = (220, 35, 35)
    # Curvas de control cada 400 m (1200 m ≈ 4000 ft) en azul fino para ver calderas
    for nivel in (300, 600, 900, 1200, 1500):
        mn = zc > nivel
        bn = mn ^ ndi.binary_erosion(mn, iterations=1)
        ctl[bn] = (30, 95, 220)
    ctrl_im = Image.fromarray(ctl)
    ctrl_im.thumbnail((1600, 2200), Image.LANCZOS)
    ctrl_im.save(TRABAJO / "control_ajuste.jpg", quality=92)
    print(f"Listo: {TRABAJO / 'z_oeste.npy'} ({z_final.shape}, max={z_final.max():.1f} m)", flush=True)


if __name__ == "__main__":
    main()
