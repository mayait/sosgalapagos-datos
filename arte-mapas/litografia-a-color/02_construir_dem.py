# Art Galápagos · SOS Galápagos · Universidad San Francisco de Quito (USFQ) · Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE).
"""Construye la matriz de elevación (Copernicus GLO-30) alineada a los píxeles de AGS 1927 (Rio Mira – Islas Galápagos).

No deforma la carta: proyecta el DEM hacia los píxeles de la litografía escaneada (a escala `escala`,
p. ej. 0.5 para 4416x3875 px), tanto en el recuadro de Galápagos como en el mapa principal (costa y
Andes del norte de Ecuador / sur de Colombia).
También guarda una máscara `region.npy` (0=fuera/mar, 1=Galápagos, 2=continente) y una vista de
control de registro para verificar la alineación con las costas grabadas.
"""
import json
import sys
from pathlib import Path
import numpy as np
from PIL import Image
import rasterio
from rasterio.windows import from_bounds
from rasterio.warp import reproject, Resampling

Image.MAX_IMAGE_PIXELS = None


def ajustar_afin(cruces_lonlat, cruces_xy):
    """Ajusta lon,lat -> x,y (y viceversa) con transformación afín por mínimos cuadrados."""
    A = np.column_stack([cruces_lonlat[:, 0], cruces_lonlat[:, 1], np.ones(len(cruces_lonlat))])
    cx, *_ = np.linalg.lstsq(A, cruces_xy[:, 0], rcond=None)
    cy, *_ = np.linalg.lstsq(A, cruces_xy[:, 1], rcond=None)
    B = np.column_stack([cruces_xy[:, 0], cruces_xy[:, 1], np.ones(len(cruces_xy))])
    clon, *_ = np.linalg.lstsq(B, cruces_lonlat[:, 0], rcond=None)
    clat, *_ = np.linalg.lstsq(B, cruces_lonlat[:, 1], rcond=None)
    # Residuo en píxeles
    rx = A @ cx - cruces_xy[:, 0]
    ry = A @ cy - cruces_xy[:, 1]
    err = float(np.sqrt(np.mean(rx**2 + ry**2)))
    return (cx, cy), (clon, clat), err


def linea_v(gris, x_ap, y0, y1, r=90):
    p = np.median(gris[y0:y1, x_ap - r:x_ap + r], axis=0)
    return float(x_ap - r + int(np.argmin(p)))


def linea_h(gris, y_ap, x0, x1, r=90):
    p = np.median(gris[y_ap - r:y_ap + r, x0:x1], axis=1)
    return float(y_ap - r + int(np.argmin(p)))


def interseccion_hv(m_v, b_v, m_h, b_h):
    """Intersección de x = m_v*y + b_v y y = m_h*x + b_h."""
    y = (m_h * b_v + b_h) / (1.0 - m_h * m_v)
    x = m_v * y + b_v
    return x, y


def detectar_reticula(gris):
    # Galápagos: meridianos -91, -90; paralelos +1, 0, -1
    gal_v = {}
    for lon, x_ap in [(-91.0, 2165), (-90.0, 3474)]:
        ys = np.array([2000.0, 3200.0, 4400.0])
        xs = np.array([
            linea_v(gris, x_ap, 1400, 2600, 80),
            linea_v(gris, x_ap, 2600, 3800, 80),
            linea_v(gris, x_ap, 3800, 5000, 80),
        ])
        m, b = np.polyfit(ys, xs, 1)
        gal_v[lon] = (m, b)
    gal_h = {}
    for lat, y_ap in [(1.0, 1957), (0.0, 3265), (-1.0, 4581)]:
        xs = np.array([1700.0, 2900.0, 3950.0])
        ys = np.array([
            linea_h(gris, y_ap, 1100, 2300, 80),
            linea_h(gris, y_ap, 2300, 3500, 80),
            linea_h(gris, y_ap, 3500, 4400, 80),
        ])
        m, b = np.polyfit(xs, ys, 1)
        gal_h[lat] = (m, b)

    g_ll, g_xy = [], []
    for lon, (mv, bv) in gal_v.items():
        for lat, (mh, bh) in gal_h.items():
            g_ll.append((lon, lat))
            g_xy.append(interseccion_hv(mv, bv, mh, bh))
    g_ll, g_xy = np.array(g_ll), np.array(g_xy)
    gal_fwd, gal_inv, gal_err = ajustar_afin(g_ll, g_xy)
    print(f"GAL affine RMSE = {gal_err:.2f} px")

    # Continente: meridianos -80, -79, -78; paralelos +3, +2, +1
    main_v = {}
    for lon, x_ap in [(-80.0, 5749), (-79.0, 7059), (-78.0, 8368)]:
        ys = np.array([1200.0, 2750.0, 4350.0])
        xs = np.array([
            linea_v(gris, x_ap, 600, 1800, 80),
            linea_v(gris, x_ap, 2000, 3500, 80),
            linea_v(gris, x_ap, 3500, 5200, 80),
        ])
        m, b = np.polyfit(ys, xs, 1)
        main_v[lon] = (m, b)
    main_h = {}
    for lat, y_ap in [(3.0, 1786), (2.0, 3099), (1.0, 4412)]:
        xs = np.array([5450.0, 6950.0])
        ys = np.array([
            linea_h(gris, y_ap, 4700, 6200, 80),
            linea_h(gris, y_ap, 6200, 7700, 80),
        ])
        m, b = np.polyfit(xs, ys, 1)
        main_h[lat] = (m, b)

    m_ll, m_xy = [], []
    for lon, (mv, bv) in main_v.items():
        for lat, (mh, bh) in main_h.items():
            m_ll.append((lon, lat))
            m_xy.append(interseccion_hv(mv, bv, mh, bh))
    m_ll, m_xy = np.array(m_ll), np.array(m_xy)
    main_fwd, main_inv, main_err = ajustar_afin(m_ll, m_xy)
    print(f"MAIN affine RMSE = {main_err:.2f} px")

    # Bordes interiores exactos (donde vive el mapa; el relieve se recorta estrictamente adentro)
    # Galápagos inset inner map box (dentro del marco fino interior, sin pisar la banda graduada)
    gal_bbox = [790, 1084, 4555, 5454]   # ajustado para cubrir Darwin/Wolf arriba-izq y San Cristóbal der
    # Continente inner map box (excluyendo el rectángulo exterior del recuadro de Galápagos)
    main_bbox = [520, 480, 8370, 5728]
    gal_outer = [685, 978, 4660, 5558]   # excluir del continente (incluye marco blanco)

    return {
        "gal_fwd": [gal_fwd[0].tolist(), gal_fwd[1].tolist()],
        "gal_inv": [gal_inv[0].tolist(), gal_inv[1].tolist()],
        "gal_rmse_px": gal_err,
        "gal_bbox": gal_bbox,
        "gal_outer": gal_outer,
        "main_fwd": [main_fwd[0].tolist(), main_fwd[1].tolist()],
        "main_inv": [main_inv[0].tolist(), main_inv[1].tolist()],
        "main_rmse_px": main_err,
        "main_bbox": main_bbox,
    }


def muestrear_mosaico(dem_files, lon_grid, lat_grid, mask):
    """Lee las teselas GeoTIFF Copernicus GLO-30 y muestrea con interpolación bilineal sobre (lon_grid, lat_grid)."""
    out = np.zeros(lon_grid.shape, dtype=np.float32)
    lon_m = lon_grid[mask]
    lat_m = lat_grid[mask]
    if len(lon_m) == 0:
        return out
    vals = np.zeros(len(lon_m), dtype=np.float32)
    for fp in dem_files:
        with rasterio.open(fp) as src:
            b = src.bounds
            sel = (lon_m >= b.left) & (lon_m <= b.right) & (lat_m >= b.bottom) & (lat_m <= b.top)
            if not np.any(sel):
                continue
            data = src.read(1).astype(np.float32)
            # nodata a 0
            if src.nodata is not None:
                data[data == src.nodata] = 0.0
            data[~np.isfinite(data)] = 0.0
            # Transformada inversa exacta
            inv = ~src.transform
            cols, rows = inv * (lon_m[sel], lat_m[sel])
            cols = np.clip(cols - 0.5, 0, src.width - 1.001)
            rows = np.clip(rows - 0.5, 0, src.height - 1.001)
            c0 = np.floor(cols).astype(np.int32)
            r0 = np.floor(rows).astype(np.int32)
            dc = (cols - c0).astype(np.float32)
            dr = (rows - r0).astype(np.float32)
            v00 = data[r0, c0]
            v01 = data[r0, c0 + 1]
            v10 = data[r0 + 1, c0]
            v11 = data[r0 + 1, c0 + 1]
            v = (v00 * (1 - dc) * (1 - dr) +
                 v01 * dc * (1 - dr) +
                 v10 * (1 - dc) * dr +
                 v11 * dc * dr)
            vals[sel] = np.maximum(v, 0.0)
    out[mask] = vals
    return out


def main():
    img_path = Path(sys.argv[1])
    gal_dem_dir = Path(sys.argv[2])
    cont_dem_dir = Path(sys.argv[3])
    out_dir = Path(sys.argv[4])
    escala = float(sys.argv[5]) if len(sys.argv) > 5 else 0.5
    out_dir.mkdir(parents=True, exist_ok=True)

    im = Image.open(img_path).convert("RGB")
    W, H = im.size
    gris = np.asarray(im.convert("L"), np.float32)
    reg = detectar_reticula(gris)
    (out_dir / "registro.json").write_text(json.dumps(reg, indent=2))

    w = int(round(W * escala))
    h = int(round(H * escala))
    print(f"Construyendo DEM en {w}x{h} (escala={escala}) ...")

    xs = (np.arange(w, dtype=np.float64) + 0.5) / escala
    ys = (np.arange(h, dtype=np.float64) + 0.5) / escala
    X, Y = np.meshgrid(xs, ys)

    # 1. Galápagos inset (con corrección local suave para las islas que las cartas antiguas corrían:
    #    Española ~4 km al sur, Santa Fe ~3 km al sur, etc. — verificado en ctrl_gal_*.jpg)
    gx0, gy0, gx1, gy1 = reg["gal_bbox"]
    m_gal = (X >= gx0) & (X <= gx1) & (Y >= gy0) & (Y <= gy1)
    clon, clat = reg["gal_inv"]
    lon_gal = clon[0] * X + clon[1] * Y + clon[2]
    lat_gal = clat[0] * X + clat[1] * Y + clat[2]

    # Desplazamientos locales (en píxeles a escala 0.5 -> se convierten a escala 1.0):
    # (cx_05, cy_05, dx_carta_menos_dem, dy_carta_menos_dem, sigma_05)
    # Si la costa dibujada está ABAJO del contorno magenta, dy > 0 -> hay que muestrear el DEM un poco más ARRIBA (Y - dy)
    ajustes_gal = [
        # Española (Hood): la costa dibujada está ~15 px abajo y ~5 px izq respecto al DEM en escala 0.5
        (1930, 2550, -4, 17, 130),
        # Santa Fe (Barrington): la costa dibujada está ~15 px abajo y ~5 px izq respecto al DEM
        (1688, 2170, -6, 17, 85),
        # San Cristóbal: encaja casi perfecto; leve ajuste de -4, +6 para alinear Punta Naufragio y Bahía de Hobb
        (2060, 2150, -6, 6, 170),
        # Santa Cruz: la costa real sobresale ligeramente al este y sur (~5 px); leve centrado
        (1505, 1985, -3, -2, 160),
        # Isabela centro-norte (Alcedo / Wolf): la carta corre la costa este ~8 px a la izquierda
        (930, 1780, -9, -1, 140),
        # Isabela sur (Sierra Negra / Cerro Azul): encaja casi exacto
        (920, 2240, -1, 4, 180),
        # Fernandina: encaja casi exacto (~-2, +2)
        (690, 1880, 0, 2, 120),
        # Santiago: casi exacto (~-4, +4)
        (1240, 1780, -4, 3, 130),
    ]
    # Aplicar desplazamiento inverso en coordenadas de píxel (a escala 1.0) sobre el muestreo
    sx_off = np.zeros((h, w), dtype=np.float32)
    sy_off = np.zeros((h, w), dtype=np.float32)
    yy_s, xx_s = np.indices((h, w), dtype=np.float32)
    for cx_s, cy_s, dx_s, dy_s, sig_s in ajustes_gal:
        # Escalar a la `escala` actual (los valores se midieron a escala 0.5)
        f = escala / 0.5
        r2 = (xx_s - cx_s * f) ** 2 + (yy_s - cy_s * f) ** 2
        wt = np.exp(-0.5 * r2 / ((sig_s * f) ** 2))
        sx_off += wt * (dx_s * f)
        sy_off += wt * (dy_s * f)
    # Limitar desplazamiento por si dos gaussianas se solapan y convertir a coords full
    X_adj = X - sx_off / escala
    Y_adj = Y - sy_off / escala
    lon_gal = clon[0] * X_adj + clon[1] * Y_adj + clon[2]
    lat_gal = clat[0] * X_adj + clat[1] * Y_adj + clat[2]

    todos_tif = sorted(list(gal_dem_dir.glob("*.tif")) + list(cont_dem_dir.glob("*.tif")))
    gal_files = [p for p in todos_tif if any(k in p.name for k in ("W090_", "W091_", "W092_", "W093_"))]
    z_gal = muestrear_mosaico(gal_files, lon_gal, lat_gal, m_gal)
    print(f"Galápagos: {len(gal_files)} teselas, max={z_gal.max():.1f} m, land_px={(z_gal > 1).sum()}")

    # 2. Continente (excluyendo el rectángulo exterior del recuadro de Galápagos)
    mx0, my0, mx1, my1 = reg["main_bbox"]
    ox0, oy0, ox1, oy1 = reg["gal_outer"]
    m_cont = (X >= mx0) & (X <= mx1) & (Y >= my0) & (Y <= my1)
    m_cont &= ~((X >= ox0) & (X <= ox1) & (Y >= oy0) & (Y <= oy1))
    clon, clat = reg["main_inv"]
    lon_cont = clon[0] * X + clon[1] * Y + clon[2]
    lat_cont = clat[0] * X + clat[1] * Y + clat[2]
    cont_files = [p for p in todos_tif if any(k in p.name for k in ("W078_", "W079_", "W080_", "W081_", "W082_"))]
    z_cont = muestrear_mosaico(cont_files, lon_cont, lat_cont, m_cont)
    print(f"Continente: {len(cont_files)} teselas, max={z_cont.max():.1f} m, land_px={(z_cont > 1).sum()}")

    # Guardar separados (para poder equilibrar exageración entre Galápagos 1700m y Andes 4700m) y región
    np.save(out_dir / "z_gal.npy", z_gal)
    np.save(out_dir / "z_cont.npy", z_cont)

    # Tamaño real aproximado de 1 px del escaneo en metros (1° ≈ 111.32 km en el ecuador; 1° ≈ 1310 px)
    m_px_full = 111320.0 / 1310.0  # ~85 m/px a escala 1.0
    m_px = m_px_full / escala
    info = {
        "W_full": W, "H_full": H,
        "w": w, "h": h, "escala": escala,
        "m_px": m_px,
        "gal_max_m": float(z_gal.max()),
        "cont_max_m": float(z_cont.max()),
    }
    (out_dir / "dem_info.json").write_text(json.dumps(info, indent=2))
    print("Info:", info)

    # Control visual: superponer contorno z>5 m en rojo translúcido sobre la carta reducida a 2000 px
    ctrl = im.resize((w, h), Image.LANCZOS)
    arr = np.asarray(ctrl, dtype=np.float32).copy()
    tierra_g = z_gal > 3.0
    tierra_c = z_cont > 3.0
    arr[tierra_g, 0] = arr[tierra_g, 0] * 0.55 + 255 * 0.45
    arr[tierra_g, 1] *= 0.65
    arr[tierra_g, 2] *= 0.65
    arr[tierra_c, 2] = arr[tierra_c, 2] * 0.55 + 255 * 0.45
    arr[tierra_c, 0] *= 0.65
    arr[tierra_c, 1] *= 0.65
    ctrl_im = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    ctrl_im.thumbnail((2000, 2000), Image.LANCZOS)
    ctrl_im.save(out_dir / "control_registro.jpg", quality=90)
    print("Guardado control_registro.jpg")


if __name__ == "__main__":
    main()
