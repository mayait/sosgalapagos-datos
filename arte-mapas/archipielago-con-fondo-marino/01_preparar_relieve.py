# Art Galápagos · Archipiélago con fondo marino (AGS 1927 N.A-17)
# Autoría: SOS Galápagos · Universidad San Francisco de Quito (USFQ) · Julián Maya · Apache 2.0
"""Calibra ambos paneles de la hoja AGS 1927 N.A-17 (recuadro de Galápagos y panel principal
Río Mira) ajustando rectas a los meridianos y paralelos impresos, y construye las mallas de
elevación y batimetría alineadas al píxel de la carta (sin deformar nunca el escaneo antiguo).

Salidas en trabajo/<id>/:
  - calib.json         parámetros afines (px <-> lon/lat) y polígonos de borde interior
  - z_gal.npy          elevación (m) de Galápagos (Copernicus GLO-30 + GMRT + GEBCO 2026)
  - z_main.npy         elevación (m) del panel principal (GMRT)
  - z_sheet.npy        mosaico continuo en las coordenadas reducidas de la hoja
  - mask_gal.npy       máscara booleana interior del recuadro de Galápagos
  - mask_main.npy      máscara booleana interior del panel principal (excluye el recuadro)
  - check_costa.png    superposición visual de la costa real (magenta) sobre la carta

Uso:
  python -I 01_preparar_relieve.py <id> [lado=2400]
  donde <id> es "uncolored" (33889, 11881x10615) o "color" (4991, 8833x7751).
"""
import json
import sys
from pathlib import Path

import numpy as np
import rasterio
from rasterio.merge import merge
from rasterio.warp import reproject, Resampling
from rasterio.transform import from_bounds
from scipy.ndimage import map_coordinates, gaussian_filter, distance_transform_edt
from scipy.signal import find_peaks
from PIL import Image, ImageDraw

Image.MAX_IMAGE_PIXELS = None
BASE = Path(__file__).resolve().parent
DATOS = BASE / "datos"
TRABAJO = BASE / "trabajo"
DEM_DIR = Path("/Users/julian/dev/sosgalapagos-datos/geodatos/descargas/dem")
DEM_DARWIN_WOLF_DIR = Path("/Users/julian/orca/workspaces/sosgalapagos-datos/nursehound/geodatos/descargas/carta_nautica/dem")
GMRT_GAL = Path("/Users/julian/orca/workspaces/sosgalapagos-datos/seadevil/geodatos/descargas/laminas/gmrt/archipielago.tif")
GEBCO_NC = Path("/Users/julian/orca/workspaces/sosgalapagos-datos/nursehound/geodatos/descargas/carta_nautica/gebco_2026.nc")
GMRT_MAIN = DATOS / "gmrt_main_panel.tif"

FUENTES = {
    "uncolored": {
        "archivo": DATOS / "ags1927_na17_uncolored_full.png",
        "size": (11881, 10615),
    },
    "color": {
        "archivo": DATOS / "ags1927_na17_color.jpg",
        "size": (8833, 7751),
    },
}


def find_line_x(gray: np.ndarray, x_guess: float, y0: int, y1: int, half: int = 35, step: int = 300) -> tuple[float, float]:
    """Ajusta x = m*y + b a una línea vertical oscura en [y0, y1] buscando el mínimo en franjas."""
    ys, xs = [], []
    for ya in range(y0, y1 - step // 2, step):
        yb = min(ya + step, y1)
        xc = int(round(x_guess))
        xa0, xa1 = max(0, xc - half), min(gray.shape[1], xc + half)
        prof = np.median(gray[ya:yb, xa0:xa1], axis=0)
        bg = np.percentile(prof, 85)
        dark = bg - prof
        p = int(np.argmax(dark))
        if dark[p] > 20:
            ys.append(0.5 * (ya + yb))
            xs.append(xa0 + p)
    m, b = np.polyfit(ys, xs, 1)
    return float(m), float(b)


def find_line_y(gray: np.ndarray, y_guess: float, x0: int, x1: int, half: int = 35, step: int = 300) -> tuple[float, float]:
    """Ajusta y = m*x + b a una línea horizontal oscura en [x0, x1] buscando el mínimo en franjas."""
    xs, ys = [], []
    for xa in range(x0, x1 - step // 2, step):
        xb = min(xa + step, x1)
        yc = int(round(y_guess))
        ya0, ya1 = max(0, yc - half), min(gray.shape[0], yc + half)
        prof = np.median(gray[ya0:ya1, xa:xb], axis=1)
        bg = np.percentile(prof, 85)
        dark = bg - prof
        p = int(np.argmax(dark))
        if dark[p] > 20:
            xs.append(0.5 * (xa + xb))
            ys.append(ya0 + p)
    m, b = np.polyfit(xs, ys, 1)
    return float(m), float(b)


def intersect(vline, hline):
    """Intersección de x = mv*y + bv con y = mh*x + bh."""
    mv, bv = vline
    mh, bh = hline
    y = (mh * bv + bh) / (1.0 - mh * mv)
    x = mv * y + bv
    return float(x), float(y)


def fit_affine(lonlat_pts, xy_pts):
    """Ajuste afín mínimo-cuadrático (x, y) -> (lon, lat)."""
    X = np.array([[x, y, 1.0] for x, y in xy_pts], dtype=np.float64)
    L = np.array(lonlat_pts, dtype=np.float64)
    coef, _, _, _ = np.linalg.lstsq(X, L, rcond=None)
    pred = X @ coef
    err = np.abs(pred - L)
    return coef.tolist(), {"max_deg": float(err.max()), "rms_deg": float(np.sqrt((err ** 2).mean()))}


def calibrar_hoja(fid: str, gray: np.ndarray) -> dict:
    H, W = gray.shape
    s_x = W / 11881.0
    s_y = H / 10615.0

    # Líneas aproximadas en la hoja sin color (11881 x 10615) escaladas a cada copia
    if fid == "uncolored":
        ig = {
            "v": {-92.0: 1146, -91.0: 2872, -90.0: 4606},
            "h": {1.0: 2738, 0.0: 4491, -1.0: 6250},
            "box": {"left": 1046, "right": 6062, "top": 1570, "bot": 7421},
            "yr": (1650, 7350), "xr": (1000, 5950),
        }
        mn = {
            "v": {-80.0: 7610, -79.0: 9345},
            "h": {3.0: 2516, 2.0: 4274, 1.0: 6032},
            "box": {"left": 680, "right": 11075, "top": 755, "bot": 7812},
            "yr": (900, 7650), "xr": (6300, 10950),
        }
        # Borde interior del recuadro para enmascarar (excluyendo la doble línea blanca con ticks)
        outer_gal_box = (894, 1552, 6060, 7438)
        outer_gal_excl = (680, 1280, 6202, 7582)
        outer_main_box = (680, 755, 11075, 7812)
        # Borde exterior de la hoja entera (para saber dónde termina el papel impreso)
        # Buscaremos la línea gruesa más exterior por separado
    else:
        # color (4991): 8833 x 7751, ligera inclinación horaria (~0.36°)
        ig = {
            "v": {-92.0: 858, -91.0: 2164, -90.0: 3474},
            "h": {1.0: 1957, 0.0: 3264, -1.0: 4580},
            "box": {"left": 665, "right": 4576, "top": 1080, "bot": 5460},
            "yr": (1180, 5350), "xr": (820, 4460),
        }
        mn = {
            "v": {-80.0: 5746, -79.0: 7058},
            "h": {3.0: 1788, 2.0: 3101, 1.0: 4413},
            "box": {"left": 665, "right": 8375, "top": 480, "bot": 5733},
            "yr": (650, 5600), "xr": (4800, 8250),
        }
        outer_gal_box = (665, 1080, 4576, 5460)
        outer_gal_excl = (560, 958, 4688, 5575)
        outer_main_box = (560, 480, 8375, 5733)

    # Ajustar rectas finas en los 3 meridianos y 3 paralelos del recuadro de Galápagos
    gal_v = {lon: find_line_x(gray, xg, ig["yr"][0], ig["yr"][1], half=45) for lon, xg in ig["v"].items()}
    gal_h = {lat: find_line_y(gray, yg, ig["xr"][0], ig["xr"][1], half=45) for lat, yg in ig["h"].items()}
    gal_lonlat, gal_xy = [], []
    for lon, vl in gal_v.items():
        for lat, hl in gal_h.items():
            gal_lonlat.append([lon, lat])
            gal_xy.append(list(intersect(vl, hl)))
    gal_coef, gal_err = fit_affine(gal_lonlat, gal_xy)

    # Ajustar rectas finas del recuadro interior de Galápagos (los 4 lados reales del mapa)
    gv_l = find_line_x(gray, ig["box"]["left"], ig["yr"][0], ig["yr"][1], half=40)
    gv_r = find_line_x(gray, ig["box"]["right"], ig["yr"][0], ig["yr"][1], half=40)
    gh_t = find_line_y(gray, ig["box"]["top"], ig["xr"][0], ig["xr"][1], half=40)
    gh_b = find_line_y(gray, ig["box"]["bot"], ig["xr"][0], ig["xr"][1], half=40)
    gal_poly = [
        list(intersect(gv_l, gh_t)),
        list(intersect(gv_r, gh_t)),
        list(intersect(gv_r, gh_b)),
        list(intersect(gv_l, gh_b)),
    ]

    # Ajustar rectas del panel principal (Río Mira: océano y costa Ecuador-Colombia)
    mn_v = {lon: find_line_x(gray, xg, mn["yr"][0], mn["yr"][1], half=45) for lon, xg in mn["v"].items()}
    mn_h = {lat: find_line_y(gray, yg, mn["xr"][0], mn["xr"][1], half=45) for lat, yg in mn["h"].items()}
    mn_lonlat, mn_xy = [], []
    for lon, vl in mn_v.items():
        for lat, hl in mn_h.items():
            mn_lonlat.append([lon, lat])
            mn_xy.append(list(intersect(vl, hl)))
    # Añadir también bordes derecho (78° W), superior (4° N) e inferior (0°) del panel principal
    mv_r = find_line_x(gray, mn["box"]["right"], mn["yr"][0], mn["yr"][1], half=45)
    mh_t = find_line_y(gray, mn["box"]["top"], mn["xr"][0], mn["xr"][1], half=45)
    mh_b = find_line_y(gray, mn["box"]["bot"], mn["xr"][0], mn["xr"][1], half=45)
    for lat, hl in list(mn_h.items()) + [(4.0, mh_t), (0.0, mh_b)]:
        mn_lonlat.append([-78.0, lat])
        mn_xy.append(list(intersect(mv_r, hl)))
    for lon, vl in mn_v.items():
        mn_lonlat.append([lon, 4.0])
        mn_xy.append(list(intersect(vl, mh_t)))
        mn_lonlat.append([lon, 0.0])
        mn_xy.append(list(intersect(vl, mh_b)))
    mn_coef, mn_err = fit_affine(mn_lonlat, mn_xy)

    mv_l = find_line_x(gray, mn["box"]["left"], mn["yr"][0], mn["yr"][1], half=45)
    main_poly = [
        list(intersect(mv_l, mh_t)),
        list(intersect(mv_r, mh_t)),
        list(intersect(mv_r, mh_b)),
        list(intersect(mv_l, mh_b)),
    ]

    # Polígono exterior del marco del recuadro (excluye ticks/doble línea del recuadro de Galápagos)
    ex_x0, ex_y0, ex_x1, ex_y1 = outer_gal_excl
    gal_excl_poly = [
        [ex_x0, ex_y0], [ex_x1, ex_y0], [ex_x1, ex_y1], [ex_x0, ex_y1]
    ]

    # Comprobar la longitud/latitud de las esquinas calculadas del recuadro
    def apply(coef, pts):
        c = np.array(coef)
        P = np.array([[x, y, 1.0] for x, y in pts])
        return (P @ c).tolist()

    return {
        "id": fid,
        "width": W,
        "height": H,
        "gal": {
            "coef_xy_to_lonlat": gal_coef,
            "error": gal_err,
            "poly_px": gal_poly,
            "poly_lonlat": apply(gal_coef, gal_poly),
            "excl_px": gal_excl_poly,
            "vlines": {str(k): v for k, v in gal_v.items()},
            "hlines": {str(k): v for k, v in gal_h.items()},
        },
        "main": {
            "coef_xy_to_lonlat": mn_coef,
            "error": mn_err,
            "poly_px": main_poly,
            "poly_lonlat": apply(mn_coef, main_poly),
            "vlines": {str(k): v for k, v in mn_v.items()},
            "hlines": {str(k): v for k, v in mn_h.items()},
        },
    }


def poly_mask(H: int, W: int, poly_px, scale_x: float, scale_y: float) -> np.ndarray:
    m = Image.new("L", (W, H), 0)
    pts = [(x * scale_x, y * scale_y) for x, y in poly_px]
    ImageDraw.Draw(m).polygon(pts, fill=255)
    return np.asarray(m) > 127


def sample_raster(path: Path, lon: np.ndarray, lat: np.ndarray, band: int = 1, order: int = 1, fill=np.nan) -> np.ndarray:
    with rasterio.open(path) as src:
        data = src.read(band).astype(np.float32)
        if src.nodata is not None:
            data = np.where(data == src.nodata, np.nan, data)
        # Reemplazar NaN por interpolación nearest antes de map_coordinates
        invalid = ~np.isfinite(data)
        if invalid.any() and not invalid.all():
            _, idx = distance_transform_edt(invalid, return_indices=True)
            data_clean = data[tuple(idx)]
        else:
            data_clean = np.nan_to_num(data, nan=0.0)
        inv = ~src.transform
        col, row = inv * (lon, lat)
        inside = (col >= 0) & (col <= src.width - 1) & (row >= 0) & (row <= src.height - 1)
        out = np.full(lon.shape, fill, dtype=np.float32)
        if inside.any():
            vals = map_coordinates(data_clean, [row[inside], col[inside]], order=order, mode="nearest")
            out[inside] = vals
    return out


def build_copernicus_mosaic() -> Path:
    """Crea un mosaico Copernicus GLO-30 (solo una vez) en trabajo/copernicus_gal.tif."""
    out = TRABAJO / "copernicus_gal.tif"
    if out.exists():
        return out
    files = sorted(DEM_DIR.glob("Copernicus_DSM_COG_10_*_DEM.tif"))
    # Añadir teselas de Darwin y Wolf (N01_W092 y N01_W093) si están disponibles localmente
    for extra in ("Copernicus_DSM_COG_30_N01_00_W092_00_DEM.tif", "Copernicus_DSM_COG_30_N01_00_W093_00_DEM.tif"):
        ep = DEM_DARWIN_WOLF_DIR / extra
        if ep.exists():
            files.append(ep)
    assert files, f"No hay archivos DEM en {DEM_DIR}"
    srcs = [rasterio.open(f) for f in files]
    mosaic, tr = merge(srcs, res=0.001, nodata=0.0)  # ~110 m, suficiente y rápido para vistas
    meta = srcs[0].meta.copy()
    meta.update({
        "height": mosaic.shape[1],
        "width": mosaic.shape[2],
        "transform": tr,
        "dtype": "float32",
        "compress": "deflate",
        "nodata": -9999.0,
    })
    for s in srcs:
        s.close()
    TRABAJO.mkdir(parents=True, exist_ok=True)
    with rasterio.open(out, "w", **meta) as dst:
        dst.write(mosaic[0].astype(np.float32), 1)
    print(f"Mosaico Copernicus creado: {out.name} {mosaic.shape[1]}x{mosaic.shape[2]}")
    return out


def sample_gebco(lon: np.ndarray, lat: np.ndarray) -> np.ndarray:
    """Lee GEBCO 2026 (NetCDF) mediante rasterio/GDAL."""
    with rasterio.open(f'NETCDF:"{GEBCO_NC}":elevation') as src:
        data = src.read(1).astype(np.float32)
        inv = ~src.transform
        col, row = inv * (lon, lat)
        inside = (col >= 0) & (col <= src.width - 1) & (row >= 0) & (row <= src.height - 1)
        out = np.full(lon.shape, np.nan, dtype=np.float32)
        if inside.any():
            out[inside] = map_coordinates(data, [row[inside], col[inside]], order=1, mode="nearest")
    return out


def main() -> None:
    fid = sys.argv[1] if len(sys.argv) > 1 else "uncolored"
    lado = int(sys.argv[2]) if len(sys.argv) > 2 else 2400
    assert fid in FUENTES, f"id inválido: {fid}"

    out_dir = TRABAJO / fid
    out_dir.mkdir(parents=True, exist_ok=True)

    im = Image.open(FUENTES[fid]["archivo"]).convert("RGB")
    W, H = im.size
    print(f"[{fid}] Abierta {W}x{H}")
    gray = np.asarray(im.convert("L"), np.float32)

    calib = calibrar_hoja(fid, gray)
    (out_dir / "calib.json").write_text(json.dumps(calib, indent=2), encoding="utf-8")
    print(f"  Galápagos error ajuste: max={calib['gal']['error']['max_deg']:.5f}°, rms={calib['gal']['error']['rms_deg']:.5f}°")
    print(f"  Galápagos esquinas lon/lat: {[(round(a,3), round(b,3)) for a,b in calib['gal']['poly_lonlat']]}")
    print(f"  Principal error ajuste: max={calib['main']['error']['max_deg']:.5f}°, rms={calib['main']['error']['rms_deg']:.5f}°")
    print(f"  Principal esquinas lon/lat: {[(round(a,3), round(b,3)) for a,b in calib['main']['poly_lonlat']]}")

    # Rejilla reducida proporcional para el render de vista previa
    scale = lado / max(W, H)
    w, h = int(round(W * scale)), int(round(H * scale))
    sx, sy = w / W, h / H
    print(f"  Rejilla de trabajo: {w}x{h} (escala {scale:.4f})")

    # Coordenadas originales (en px del escaneo completo) de cada píxel de la rejilla
    xs = (np.arange(w, dtype=np.float64) + 0.5) / sx
    ys = (np.arange(h, dtype=np.float64) + 0.5) / sy
    XX, YY = np.meshgrid(xs, ys)

    mask_gal = poly_mask(h, w, calib["gal"]["poly_px"], sx, sy)
    mask_gal_excl = poly_mask(h, w, calib["gal"]["excl_px"], sx, sy)
    mask_main = poly_mask(h, w, calib["main"]["poly_px"], sx, sy) & (~mask_gal_excl)

    # Muestrear Galápagos: Copernicus GLO-30 en tierra + GMRT alta res + GEBCO 2026 en bordes
    cop_path = build_copernicus_mosaic()
    cg = np.array(calib["gal"]["coef_xy_to_lonlat"])
    lon_g = cg[0, 0] * XX + cg[1, 0] * YY + cg[2, 0]
    lat_g = cg[0, 1] * XX + cg[1, 1] * YY + cg[2, 1]

    z_gal = np.zeros((h, w), np.float32)
    g_bathy = sample_raster(GMRT_GAL, lon_g[mask_gal], lat_g[mask_gal], order=1, fill=np.nan)
    geb = sample_gebco(lon_g[mask_gal], lat_g[mask_gal])
    bathy_g = np.where(np.isfinite(g_bathy), g_bathy, geb)
    bathy_g = np.nan_to_num(bathy_g, nan=-2500.0)
    cop_g = sample_raster(cop_path, lon_g[mask_gal], lat_g[mask_gal], order=1, fill=0.0)
    # Tierra: Copernicus > 0.5 m; mar: GMRT/GEBCO (< 0). Sin escalón duro: usamos la elevación real.
    z_g_comb = np.where(cop_g > 0.5, cop_g, np.minimum(bathy_g, -0.5))
    z_gal[mask_gal] = z_g_comb

    # Muestrear Panel Principal: GMRT (incluye topografía terrestre + batimetría continua)
    cm = np.array(calib["main"]["coef_xy_to_lonlat"])
    lon_m = cm[0, 0] * XX + cm[1, 0] * YY + cm[2, 0]
    lat_m = cm[0, 1] * XX + cm[1, 1] * YY + cm[2, 1]

    z_main = np.zeros((h, w), np.float32)
    gm_m = sample_raster(GMRT_MAIN, lon_m[mask_main], lat_m[mask_main], order=1, fill=-2500.0)
    z_main[mask_main] = np.nan_to_num(gm_m, nan=-2500.0)

    # Combinar en z_sheet (0 fuera de los paneles)
    z_sheet = np.where(mask_gal, z_gal, np.where(mask_main, z_main, 0.0)).astype(np.float32)

    # Calcular metros/px aprox en cada panel
    deg_per_px_gal = float(np.hypot(cg[0, 0], cg[1, 0])) / sx
    m_per_px_gal = deg_per_px_gal * 111_320.0
    print(f"  Resolución de trabajo: ~{m_per_px_gal:.0f} m/px en Galápagos")

    np.save(out_dir / f"z_sheet_{lado}.npy", z_sheet)
    np.save(out_dir / f"mask_gal_{lado}.npy", mask_gal)
    np.save(out_dir / f"mask_main_{lado}.npy", mask_main)

    # Diagnóstico visual: carta reducida + contorno real de costa (magenta) + borde paneles (cian)
    prev = im.resize((w, h), Image.LANCZOS)
    pa = np.asarray(prev, np.float32).copy()
    land = (z_sheet > 0.5) & (mask_gal | mask_main)
    from scipy.ndimage import binary_dilation
    coast = binary_dilation(land, iterations=1) & (~land)
    pa[coast] = [255, 0, 180]
    edge_g = binary_dilation(mask_gal, iterations=1) & (~mask_gal)
    edge_m = binary_dilation(mask_main, iterations=1) & (~mask_main)
    pa[edge_g | edge_m] = [0, 210, 255]
    Image.fromarray(pa.clip(0, 255).astype(np.uint8)).save(out_dir / f"check_costa_{lado}.png")

    # También guardar versión RGB reducida para componer rápido la vista de 2000 px
    prev.save(out_dir / f"carta_{lado}.png")
    print(f"  Guardado check_costa_{lado}.png, z_sheet_{lado}.npy, mask_*_{lado}.npy")
    print(f"  Rango Galápagos: {z_gal[mask_gal].min():.0f} m .. {z_gal[mask_gal].max():.0f} m")
    print(f"  Rango Principal: {z_main[mask_main].min():.0f} m .. {z_main[mask_main].max():.0f} m")


if __name__ == "__main__":
    main()
