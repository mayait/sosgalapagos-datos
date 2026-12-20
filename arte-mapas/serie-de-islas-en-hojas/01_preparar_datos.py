# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Paso 1: preparar DEM Copernicus GLO-30 y georreferenciar la carta histórica de 1953.

Para cada isla definida en islas.json:
  1. Recorta y proyecta (Mercator) el mosaico Copernicus DEM GLO-30 al marco exacto
     de la hoja, con un margen exterior del 10 % para sombras arrojadas en Blender.
  2. Calibra la retícula Mercator de Admiralty Chart No. 1375 (1953, dominio público,
     16 342 × 11 237 px) y calcula el corrimiento local de cada isla por correlación
     entre la máscara ocre de la carta y la costa moderna Copernicus.
  3. Extrae y alinea la subcapa histórica marina de 1953 (desaturando los faros
     violetas añadidos después a tinta sepia de archivo) y una muestra limpia de
     papel de archivo para la textura de toda la hoja.
  4. Genera la silueta general del archipiélago para el mapa índice del pie.

Uso:
  nice -n 10 geodatos/.venv/bin/python -I \
    arte-mapas/serie-de-islas-en-hojas/01_preparar_datos.py [--islas santa_cruz ...]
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

Image.MAX_IMAGE_PIXELS = None

BASE = Path(__file__).resolve().parent
DEM_DIR = Path(os.environ.get("DEM_DIR", os.path.join(os.environ.get("GEODATOS_DESCARGAS", str(BASE.parents[1] / "geodatos" / "descargas")), "dem")))
CARTA_1953 = BASE / "datos" / "fuentes_historicas" / "admiralty_1375_1953.jpg"
OUT_DEM = BASE / "datos" / "dem"
OUT_HIST = BASE / "datos" / "fuentes_historicas"


def merc(lat):
    return np.degrees(np.log(np.tan(np.pi / 4.0 + np.radians(lat) / 2.0)))


def inv_merc(y):
    return np.degrees(2.0 * np.arctan(np.exp(np.radians(y))) - np.pi / 2.0)


def geometria_marco(cfg, isla_cfg):
    """Devuelve (lon_min, lon_max, lat_min, lat_max, y_min, y_max, aspecto_mapa)."""
    asp_hoja = cfg["aspecto_hoja"]
    w_frac = 1.0 - 2.0 * cfg["margen_x"]
    h_frac = 1.0 - cfg["margen_sup"] - cfg["margen_inf"]
    asp_mapa = (w_frac * asp_hoja) / h_frac
    lon0, lon1 = isla_cfg["lon_min"], isla_cfg["lon_max"]
    yc = float(merc(isla_cfg["lat_centro"]))
    dy = (lon1 - lon0) / asp_mapa
    y0, y1 = yc - dy / 2.0, yc + dy / 2.0
    lat0, lat1 = float(inv_merc(y0)), float(inv_merc(y1))
    return lon0, lon1, lat0, lat1, y0, y1, asp_mapa


def calibrar_reticula_1953(gris):
    """Ajuste afín (lon, merc(lat)) -> (x, y) sobre las líneas de retícula de la carta 1953."""
    def centro(perfil, base):
        perfil = perfil - np.median(perfil)
        i = int(perfil.argmax())
        j = np.arange(max(i - 3, 0), min(i + 4, len(perfil)))
        s = perfil[j].sum()
        if s <= 0:
            return base + i, 0.0
        return base + (perfil[j] * j).sum() / s, float(perfil[i])

    w = 90
    mer, par = {}, {}
    for lon, x0 in [(-92, 1198), (-91, 3530), (-90, 5860), (-89, 8190)]:
        pts = []
        for y in range(700, 10400, 400):
            c, f = centro(np.median(255.0 - gris[y:y + 400, x0 - w:x0 + w], 0), x0 - w)
            if f > 55:
                pts.append((y + 200, c))
        pts = np.array(pts)
        mer[lon] = np.polyfit(pts[:, 0], pts[:, 1], 1)
    for lat, y0 in [(1, 2630), (0, 4960), (-1, 7310)]:
        pts = []
        for x in range(600, 8900, 400):
            c, f = centro(np.median(255.0 - gris[y0 - w:y0 + w, x:x + 400], 1), y0 - w)
            if f > 55:
                pts.append((x + 200, c))
        pts = np.array(pts)
        par[lat] = np.polyfit(pts[:, 0], pts[:, 1], 1)

    src, dst = [], []
    for lon, (a, b) in mer.items():
        for lat, (c, d) in par.items():
            y = (c * b + d) / (1.0 - a * c)
            src.append((lon, float(merc(lat)), 1.0))
            dst.append((a * y + b, y))
    src, dst = np.array(src), np.array(dst)
    A, *_ = np.linalg.lstsq(src, dst, rcond=None)
    res = float(np.abs(src @ A - dst).max())
    return A, res


def neutralizar_magenta(rgb_f):
    """Desatura los símbolos de faros en magenta/violeta añadidos en correcciones tardías."""
    r, g, b = rgb_f[..., 0], rgb_f[..., 1], rgb_f[..., 2]
    # Magenta/púrpura: R y B claramente superiores a G
    exceso = np.minimum(r - g, b - g)
    m = np.clip((exceso - 0.06) / 0.14, 0.0, 1.0)
    # Reemplazar por tono de papel o tinta neutra cálida según oscuridad
    # Los destellos de faro son manchas semitransparentes magenta: al quitar el color,
    # acercar hacia el fondo cálido del mar/papel para que no queden manchas negras.
    papel = np.array([0.96, 0.94, 0.88], np.float32)
    out = rgb_f * (1.0 - m[..., None]) + papel * m[..., None]
    return np.clip(out, 0.0, 1.0)


def extraer_papel(rgb):
    """Extrae una tesela limpia de grano de papel de archivo desde un área despejada de 1953."""
    # Zona despejada del margen/mar abierto (limpiando cualquier píxel de tinta o polvo)
    parche = rgb[1520:1920, 2240:2640].astype(np.float32)
    lum = parche.mean(axis=2)
    med_lum = np.median(lum)
    base = np.median(parche, axis=(0, 1), keepdims=True)
    # Sustituir cualquier marca o sondeo aislado (más oscuro que la mediana - 8) por el papel medio
    sucio = ndi.binary_dilation(lum < (med_lum - 8.0), iterations=4)
    if sucio.any():
        parche[sucio] = base[0, 0]
    suave = ndi.gaussian_filter(parche, sigma=(24, 24, 0))
    grano = np.clip(parche - suave, -7.0, 7.0)
    p = np.clip(base + grano, 0, 255).astype(np.uint8)
    top = np.concatenate([p, p[:, ::-1]], axis=1)
    tile = np.concatenate([top, top[::-1, :]], axis=0)
    Image.fromarray(tile).save(OUT_HIST / "papel_1953_tile.png")
    print("Papel de archivo extraído:", tile.shape, "color medio RGB:", base[0, 0].round(1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--islas", nargs="*", default=None)
    args = ap.parse_args()

    OUT_DEM.mkdir(parents=True, exist_ok=True)
    OUT_HIST.mkdir(parents=True, exist_ok=True)

    cfg = json.loads((BASE / "islas.json").read_text(encoding="utf-8"))
    islas_sel = args.islas or list(cfg["islas"].keys())

    # 1. Cargar mosaico Copernicus DEM GLO-30
    rutas = sorted(glob.glob(str(DEM_DIR / "Copernicus_DSM_COG_10_*_DEM.tif")))
    assert rutas, f"No se encontraron teselas Copernicus en {DEM_DIR}"
    fuentes = [rasterio.open(p) for p in rutas]
    mos, tr = merge(fuentes, nodata=0)
    dem_full = np.nan_to_num(mos[0].astype(np.float32))
    dem_full[dem_full < 0] = 0.0
    for f in fuentes:
        f.close()
    print(f"Copernicus DEM mosaico: {dem_full.shape}, paso={tr.a:.6f}°")

    # 1b. Silueta del archipiélago para el mapa índice del pie
    # Recorte: lon [-91.85, -89.10], lat [-1.55, 0.70]
    idx_lon0, idx_lon1 = -91.85, -89.10
    idx_lat0, idx_lat1 = -1.55, 0.70
    iy0, iy1 = float(merc(idx_lat0)), float(merc(idx_lat1))
    iW = 600
    iH = int(round(iW * (iy1 - iy0) / (idx_lon1 - idx_lon0)))
    xs_i = np.linspace(idx_lon0, idx_lon1, iW)
    ys_i = np.linspace(iy1, iy0, iH)
    L_i, Y_i = np.meshgrid(xs_i, ys_i)
    Lat_i = inv_merc(Y_i)
    c_i = (L_i - tr.c) / tr.a - 0.5
    r_i = (Lat_i - tr.f) / tr.e - 0.5
    z_idx = ndi.map_coordinates(dem_full, [r_i, c_i], order=1, mode="constant", cval=0.0)
    np.save(OUT_DEM / "archipielago_indice.npy", (z_idx > 1.0).astype(np.uint8))
    (OUT_DEM / "archipielago_indice.json").write_text(json.dumps({
        "lon_min": idx_lon0, "lon_max": idx_lon1, "lat_min": idx_lat0, "lat_max": idx_lat1,
        "y_min": iy0, "y_max": iy1, "w": iW, "h": iH,
    }, indent=2), encoding="utf-8")

    # 2. Cargar y calibrar Admiralty Chart 1375 (1953)
    rgb = np.asarray(Image.open(CARTA_1953).convert("RGB"))
    gris = rgb.mean(axis=2).astype(np.float32)
    A, res = calibrar_reticula_1953(gris)
    print(f"Retícula 1953: residuo máx {res:.2f} px; escala {abs(A[0,0]):.1f} px/grado")
    extraer_papel(rgb)

    # 3. Preparar cada isla
    for nombre in islas_sel:
        ic = cfg["islas"][nombre]
        lon0, lon1, lat0, lat1, y0, y1, asp_mapa = geometria_marco(cfg, ic)
        margen = 0.10
        dlon = lon1 - lon0
        dy = y1 - y0
        mlon0, mlon1 = lon0 - margen * dlon, lon1 + margen * dlon
        my0, my1 = y0 - margen * dy, y1 + margen * dy

        # Resolución nativa Copernicus (~1 arcseg = 1/3600° ~ 30.9 m)
        step = abs(tr.a)
        nW = int(round((mlon1 - mlon0) / step))
        nH = int(round((my1 - my0) / step))
        # Asegurar al menos 1600 px de ancho para malla suave
        if nW < 1600:
            nW = 1600
            nH = int(round(nW * (my1 - my0) / (mlon1 - mlon0)))

        xs = np.linspace(mlon0, mlon1, nW)
        ys = np.linspace(my1, my0, nH)
        LON, YM = np.meshgrid(xs, ys)
        LAT = inv_merc(YM)
        cols = (LON - tr.c) / tr.a - 0.5
        rows = (LAT - tr.f) / tr.e - 0.5
        z = ndi.map_coordinates(dem_full, [rows, cols], order=1, mode="constant", cval=0.0).astype(np.float32)
        z[z < 0] = 0.0

        # Enmascarar islas vecinas no deseadas muy cerca del borde? No: dejar el relieve real
        # dentro del marco; fuera del marco (en el padding del 10%) se mantiene para que entren sombras.
        m_px = ((mlon1 - mlon0) * 111320.0 * math.cos(math.radians(ic["lat_centro"]))) / (nW - 1)
        np.save(OUT_DEM / f"{nombre}_dem.npy", z)

        # --- Calibración fina (corrimiento local) de la carta de 1953 para esta isla ---
        # Muestrear la carta 1953 a 1x resolución sobre el marco interior
        w_1953 = int(round(dlon * abs(A[0, 0])))
        h_1953 = int(round(w_1953 / asp_mapa))
        # Subir 2x con orden cúbico suave para guardar una base limpia de trabajo
        w_out = max(2000, w_1953 * 2)
        h_out = int(round(w_out / asp_mapa))

        # Correlación en baja resolución (400 px) entre tinte ocre 1953 y máscara DEM
        cw = 400
        ch = int(round(cw / asp_mapa))
        l_c = np.linspace(lon0, lon1, cw)
        y_c = np.linspace(y1, y0, ch)
        Lc, Yc = np.meshgrid(l_c, y_c)
        sx0 = A[0, 0] * Lc + A[1, 0] * Yc + A[2, 0]
        sy0 = A[0, 1] * Lc + A[1, 1] * Yc + A[2, 1]
        r_s = ndi.map_coordinates(rgb[..., 0], [sy0, sx0], order=1, mode="nearest")
        g_s = ndi.map_coordinates(rgb[..., 1], [sy0, sx0], order=1, mode="nearest")
        b_s = ndi.map_coordinates(rgb[..., 2], [sy0, sx0], order=1, mode="nearest")
        # Tierra en 1953: ocre (R > B + 14 y no demasiado oscuro)
        tierra_1953 = ((r_s - b_s) > 14) & (g_s > 170) & (r_s < 248)
        tierra_1953 = ndi.binary_closing(tierra_1953, iterations=2)
        # Máscara DEM a la misma rejilla
        Lat_c = inv_merc(Yc)
        z_c = ndi.map_coordinates(dem_full, [(Lat_c - tr.f) / tr.e - 0.5, (Lc - tr.c) / tr.a - 0.5], order=1, mode="constant", cval=0.0)
        tierra_dem = z_c > 1.5

        # Búsqueda de traslación (dx, dy en píxeles de la carta 1953) por correlación FFT
        f1 = np.fft.rfft2(tierra_dem.astype(np.float32) - tierra_dem.mean())
        f2 = np.fft.rfft2(tierra_1953.astype(np.float32) - tierra_1953.mean())
        corr = np.fft.irfft2(f1 * np.conj(f2), s=tierra_dem.shape)
        # Limitar búsqueda a ±30 px en rejilla 400
        rmax, cmax = np.unravel_index(np.argmax(corr), corr.shape)
        if rmax > ch // 2:
            rmax -= ch
        if cmax > cw // 2:
            cmax -= cw
        # Convertir a desplazamiento en píxeles originales de la carta 1953
        # Nota: rmax/cmax indica cuánto desplazar tierra_1953 para coincidir con tierra_dem
        px_per_cell = w_1953 / float(cw)
        dx_1953 = -cmax * px_per_cell
        dy_1953 = -rmax * px_per_cell
        # Limitar a corrimiento razonable (< 45 px en 1953 ≈ 2 km)
        if abs(dx_1953) > 45 or abs(dy_1953) > 45:
            dx_1953, dy_1953 = 0.0, 0.0

        # Muestrear la carta 1953 alineada con orden cúbico (spline=3, sin dientes de sierra)
        l_o = np.linspace(lon0, lon1, w_out)
        y_o = np.linspace(y1, y0, h_out)
        Lo, Yo = np.meshgrid(l_o, y_o)
        sx = A[0, 0] * Lo + A[1, 0] * Yo + A[2, 0] + dx_1953
        sy = A[0, 1] * Lo + A[1, 1] * Yo + A[2, 1] + dy_1953
        warped = np.empty((h_out, w_out, 3), dtype=np.float32)
        for ch_i in range(3):
            warped[..., ch_i] = ndi.map_coordinates(
                rgb[..., ch_i].astype(np.float32), [sy, sx], order=3, mode="nearest"
            ) / 255.0
        warped = np.clip(warped, 0.0, 1.0)
        warped = neutralizar_magenta(warped)
        Image.fromarray((warped * 255).astype(np.uint8)).save(OUT_HIST / f"{nombre}_1953.png")

        meta = {
            "nombre": nombre,
            "lon_min": lon0, "lon_max": lon1,
            "lat_min": lat0, "lat_max": lat1,
            "y_min": y0, "y_max": y1,
            "margen_dem": margen,
            "dem_shape": [int(nH), int(nW)],
            "m_px": float(m_px),
            "z_max": float(z.max()),
            "px_1953_nativos": [int(w_1953), int(h_1953)],
            "ajuste_1953_px": [round(float(dx_1953), 2), round(float(dy_1953), 2)],
            "residuo_reticula_px": round(res, 2),
        }
        (OUT_DEM / f"{nombre}_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
        print(
            f"  {nombre:14s}: DEM {nW}x{nH} ({m_px:.1f} m/px, zmax={z.max():.0f} m) | "
            f"1953 nativo {w_1953}x{h_1953} px, ajuste ({dx_1953:+.1f}, {dy_1953:+.1f}) px"
        )


if __name__ == "__main__":
    main()
