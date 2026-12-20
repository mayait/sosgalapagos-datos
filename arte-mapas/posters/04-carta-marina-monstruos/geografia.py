# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia: Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).

"""Base geográfica real de Galápagos: relieve Copernicus GLO-30 y batimetría GMRT.

Produce:
- Fondo marino suave con batimetría GMRT apenas insinuada e isóbatas en brazas.
- Archipiélago en el centro con relleno ocre (#C8A46A), relieve en línea grabada
  sencilla (achurados direccionales y curvas de nivel suaves) y líneas de agua
  concéntricas alrededor de cada costa al estilo de carta grabada del siglo XVI.
- Perfil batimétrico real de GMRT para la lámina vertical del abismo (v3).
"""

from __future__ import annotations

import glob
from pathlib import Path

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.merge import merge
from rasterio.transform import from_bounds
from rasterio.warp import reproject
from scipy import ndimage


BRAZA_A_METROS = 1.8288

# Coordenadas y etiquetas de las islas principales (en versalitas en la carta)
ISLAS_ETIQUETAS = [
    ("ISABELA", -91.02, -0.58, 1.15, (0, 0)),
    ("FERNANDINA", -91.52, -0.37, 0.85, (-175, -18)),
    ("SANTIAGO", -90.72, -0.25, 0.90, (12, -88)),
    ("SANTA CRUZ", -90.35, -0.63, 0.95, (15, 86)),
    ("SAN CRISTÓBAL", -89.43, -0.82, 0.90, (98, 72)),
    ("FLOREANA", -90.44, -1.29, 0.82, (0, 62)),
    ("ESPAÑOLA", -89.68, -1.38, 0.78, (55, 48)),
    ("PINTA", -90.75, 0.58, 0.75, (0, -48)),
    ("MARCHENA", -90.47, 0.33, 0.75, (72, -32)),
    ("GENOVESA", -89.96, 0.32, 0.72, (78, -18)),
    ("SANTA FE", -90.06, -0.82, 0.68, (52, 28)),
    ("PINZÓN", -90.66, -0.61, 0.65, (-54, 24)),
    ("RÁBIDA", -90.71, -0.41, 0.62, (-48, 16)),
    ("WOLF", -91.82, 1.38, 0.68, (55, -8)),
    ("DARWIN", -92.00, 1.68, 0.68, (72, -8)),
]

# Volcanes y hitos sutiles (opcional, muy discretos)
VOLCANES = [
    ("V. Wolf", -91.34, 0.02),
    ("V. Sierra Negra", -91.15, -0.83),
    ("La Cumbre", -91.55, -0.37),
]


def cargar_batimetría_gmrt(
    gmrt_path: Path,
    bounds: tuple[float, float, float, float],
    width: int,
    height: int,
) -> np.ndarray:
    """Reproyecta el GeoTIFF de GMRT a la grilla del mapa (metros, negativo bajo el mar)."""
    west, south, east, north = bounds
    dst_transform = from_bounds(west, south, east, north, width, height)
    dst = np.full((height, width), np.nan, dtype=np.float32)

    with rasterio.open(gmrt_path) as src:
        reproject(
            source=rasterio.band(src, 1),
            destination=dst,
            src_transform=src.transform,
            src_crs=src.crs,
            dst_transform=dst_transform,
            dst_crs="EPSG:4326",
            resampling=Resampling.bilinear,
        )

    # Rellenar posibles NaN con el valor más cercano
    if np.isnan(dst).any():
        mask = np.isnan(dst)
        idx = ndimage.distance_transform_edt(mask, return_distances=False, return_indices=True)
        dst = dst[tuple(idx)]
    return dst


def cargar_dem_copernicus(
    dem_dir: Path,
    bounds: tuple[float, float, float, float],
    width: int,
    height: int,
) -> np.ndarray:
    """Fusiona las hojas Copernicus GLO-30 y reproyecta al marco del mapa (en metros)."""
    west, south, east, north = bounds
    tif_files = sorted(glob.glob(str(dem_dir / "Copernicus_DSM_*.tif")))
    if not tif_files:
        raise FileNotFoundError(f"No se hallaron archivos Copernicus DEM en {dem_dir}")

    srcs = [rasterio.open(f) for f in tif_files]
    try:
        mosaic, out_trans = merge(srcs)
        src_arr = mosaic[0].astype(np.float32)
        src_crs = srcs[0].crs
    finally:
        for s in srcs:
            s.close()

    dst_transform = from_bounds(west, south, east, north, width, height)
    dst = np.zeros((height, width), dtype=np.float32)
    reproject(
        source=src_arr,
        destination=dst,
        src_transform=out_trans,
        src_crs=src_crs,
        dst_transform=dst_transform,
        dst_crs="EPSG:4326",
        resampling=Resampling.bilinear,
        dst_nodata=0.0,
    )
    dst = np.where(np.isfinite(dst) & (dst > 0.0), dst, 0.0)
    return dst


def renderizar_mar_y_islas(
    dem_dir: Path,
    gmrt_path: Path,
    bounds: tuple[float, float, float, float],
    width: int,
    height: int,
    modo: str = "color",
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Genera el mapa base (RGB uint8), la máscara de tierra y la batimetría (m).

    modo:
      - 'color': mar #A9C2B8 con batimetría suave + islas ocre #C8A46A con grabado sepia.
      - 'sepia': papel antiguo #EDE3CC con mar ligeramente sombreado en sepia claro
        e islas grabadas en tinta sepia.
    """
    bati = cargar_batimetría_gmrt(gmrt_path, bounds, width, height)
    dem = cargar_dem_copernicus(dem_dir, bounds, width, height)

    # Añadir islotes Wolf y Darwin (al norte de 1°N, fuera de las 9 hojas Copernicus locales)
    # usando los valores positivos de GMRT en esa zona norte
    lat_grid = np.linspace(bounds[3], bounds[1], height, dtype=np.float32)[:, None]
    norte_extra = (lat_grid > 1.05) & (bati > 2.0)
    dem = np.where(norte_extra, np.maximum(dem, bati), dem)

    # Máscara limpia de tierra (elimina motas de 1-2 píxeles)
    tierra_raw = dem > 1.0
    tierra = ndimage.binary_closing(tierra_raw, iterations=1)
    tierra = ndimage.binary_opening(tierra, iterations=1)
    # Preservar Wolf y Darwin aunque sean pequeños
    tierra |= norte_extra

    # --- 1) FONDO MARINO CON BATIMETRÍA GMRT APENAS INSINUADA ---
    # Suavizar batimetría para eliminar huellas de derrota de barcos y dejar solo grandes formas
    sigma_bati = max(4.0, width / 900.0)
    bati_suave = ndimage.gaussian_filter(np.minimum(bati, 0.0), sigma=sigma_bati)
    prof_m = np.clip(-bati_suave, 0.0, 3600.0)
    # Curva suave: plataforma de Galápagos (0-1200 m) más clara, abismo (>2500 m) algo más hondo
    t_prof = np.clip((prof_m / 3300.0) ** 0.72, 0.0, 1.0)

    # Sombreado submarino muy sutil (luz del noroeste, apenas insinuado)
    gy, gx = np.gradient(bati_suave / 160.0)
    shade_mar = (-gx * 0.7 - gy * 0.7) / np.sqrt(gx * gx + gy * gy + 1.0)
    shade_mar = np.clip(shade_mar, -0.45, 0.45)

    if modo == "color":
        # Paleta del encargo: mar verde agua grisáceo #A9C2B8 (169, 194, 184)
        c_somero = np.array([194.0, 211.0, 200.0], dtype=np.float32)  # plataforma clara
        c_hondo = np.array([148.0, 175.0, 166.0], dtype=np.float32)   # abismo suave
        mar = c_somero * (1.0 - t_prof[..., None]) + c_hondo * t_prof[..., None]
        mar += shade_mar[..., None] * 11.0
        tinta_isob = np.array([78.0, 102.0, 96.0], dtype=np.float32)
        tinta_ola_costa = np.array([62.0, 82.0, 76.0], dtype=np.float32)
        c_tierra_baja = np.array([204.0, 171.0, 114.0], dtype=np.float32)  # ~#C8A46A
        c_tierra_alta = np.array([224.0, 199.0, 148.0], dtype=np.float32)
        tinta_isla = np.array([52.0, 35.0, 22.0], dtype=np.float32)
    else:
        # Monocromo sepia sobre papel antiguo #EDE3CC (237, 227, 204)
        c_somero = np.array([235.0, 225.0, 202.0], dtype=np.float32)
        c_hondo = np.array([218.0, 205.0, 180.0], dtype=np.float32)
        mar = c_somero * (1.0 - t_prof[..., None]) + c_hondo * t_prof[..., None]
        mar += shade_mar[..., None] * 9.0
        tinta_isob = np.array([130.0, 110.0, 86.0], dtype=np.float32)
        tinta_ola_costa = np.array([92.0, 72.0, 52.0], dtype=np.float32)
        c_tierra_baja = np.array([225.0, 212.0, 184.0], dtype=np.float32)
        c_tierra_alta = np.array([239.0, 229.0, 205.0], dtype=np.float32)
        tinta_isla = np.array([48.0, 32.0, 20.0], dtype=np.float32)

    # --- 2) ISÓBATAS SUBMARINAS FINÍSIMAS (200, 500, 1000, 1500 BRAZAS) ---
    bati_cont = ndimage.gaussian_filter(bati_suave, sigma=max(2.5, width / 1600.0))
    del bati_suave
    isob_mask = np.zeros((height, width), dtype=np.float32)
    # Punteado sutil en las isóbatas usando broadcasting (sin alojar mgrid gigante)
    yy_i = np.arange(height, dtype=np.int32)[:, None]
    xx_i = np.arange(width, dtype=np.int32)[None, :]
    dash_step = max(4, width // 1400)
    dash = ((xx_i + yy_i) // dash_step) % 2 == 0
    for br in (200, 500, 1000, 1500):
        nivel_m = -br * BRAZA_A_METROS
        signo = bati_cont > nivel_m
        borde = signo ^ ndimage.binary_erosion(signo, iterations=1)
        borde = ndimage.binary_dilation(borde, iterations=max(0, width // 7000))
        peso = 0.28 if br in (500, 1000) else 0.18
        isob_mask = np.maximum(isob_mask, np.where(borde & dash & (~tierra), peso, 0.0))
    del bati_cont, dash
    mar = mar * (1.0 - isob_mask[..., None]) + tinta_isob * isob_mask[..., None]
    del isob_mask

    # --- 3) LÍNEAS DE AGUA CONCÉNTRICAS ALREDEDOR DE LAS COSTAS (GRABADO S. XVI) ---
    dist_costa = ndimage.distance_transform_edt(~tierra)
    escala_px = width / 12500.0  # normalizado al ancho A0
    anillos = [
        (7.5 * escala_px, 1.15 * escala_px, 0.46),
        (17.0 * escala_px, 1.05 * escala_px, 0.36),
        (29.0 * escala_px, 0.95 * escala_px, 0.27),
        (44.0 * escala_px, 0.85 * escala_px, 0.19),
        (62.0 * escala_px, 0.75 * escala_px, 0.12),
    ]
    agua_lineas = np.zeros((height, width), dtype=np.float32)
    for radio, ancho, opac in anillos:
        banda = np.exp(-0.5 * ((dist_costa - radio) / max(0.7, ancho)) ** 2) * opac
        agua_lineas = np.maximum(agua_lineas, banda)
    agua_lineas = np.where(tierra, 0.0, agua_lineas)
    mar = mar * (1.0 - agua_lineas[..., None]) + tinta_ola_costa * agua_lineas[..., None]

    # --- 4) TIERRA Y RELIEVE EN LÍNEA GRABADA SENCILLA ---
    dem_suave = ndimage.gaussian_filter(dem, sigma=max(1.8, width / 3200.0))
    t_alt = np.clip((dem_suave / 1500.0) ** 0.7, 0.0, 1.0)
    tierra_rgb = c_tierra_baja * (1.0 - t_alt[..., None]) + c_tierra_alta * t_alt[..., None]

    # Relieve grabado: iluminación oblicua del noroeste convertida en tramas de grabado
    # (achurado fino diagonal + curvas de nivel suaves cada 250 m)
    dy, dx = np.gradient(dem_suave)
    pend = np.hypot(dx, dy)
    # Normalizar pendiente relativa al tamaño de píxel
    pend_norm = np.clip(pend / (6.5 / max(0.3, escala_px)), 0.0, 1.0)
    # Sombras en laderas sureste (luz desde NW: vector (-1, -1))
    sombra_ladera = np.clip((dx * 0.72 + dy * 0.69) / (5.5 / max(0.3, escala_px)), 0.0, 1.0)
    luz_ladera = np.clip((-dx * 0.72 - dy * 0.69) / (7.5 / max(0.3, escala_px)), 0.0, 0.45)

    # Trama de líneas grabadas paralelas ligeramente onduladas (estilo talla dulce)
    paso = max(3.0, 6.2 * escala_px)
    yy_f = yy_i.astype(np.float32)
    xx_f = xx_i.astype(np.float32)
    sin_x = (1.8 * np.sin(xx_f / (18.0 * max(0.4, escala_px)))).astype(np.float32)
    fase = (yy_f * 0.85 - xx_f * 0.52 + sin_x) / paso
    trama1 = (0.5 + 0.5 * np.cos(2.0 * np.pi * fase)) ** 3.2
    del fase
    # Segunda trama cruzada solo en las laderas muy empinadas/calderas en sombra
    fase2 = (yy_f * 0.45 + xx_f * 0.89) / (paso * 1.15)
    trama2 = (0.5 + 0.5 * np.cos(2.0 * np.pi * fase2)) ** 3.5
    del fase2, sin_x

    tinta_achurado = np.clip(sombra_ladera * 0.78 * trama1 + np.clip(sombra_ladera - 0.35, 0, 1) * 0.55 * trama2, 0.0, 0.82)
    # Ligera modulación de luz en laderas iluminadas
    tierra_rgb = np.clip(tierra_rgb + luz_ladera[..., None] * 18.0, 0, 255)
    # Curvas de nivel grabadas finas cada 250 m (suaves, estilo antiguo)
    curvas = np.zeros((height, width), dtype=np.float32)
    for alt in (200, 450, 750, 1050, 1350):
        s_alt = dem_suave > alt
        b_alt = s_alt ^ ndimage.binary_erosion(s_alt, iterations=1)
        curvas = np.maximum(curvas, np.where(b_alt, 0.30, 0.0))

    trazo_tierra = np.clip(np.maximum(tinta_achurado, curvas), 0.0, 0.85)
    # Sombra suave hacia dentro desde la costa (profundidad de placa grabada)
    dist_in = ndimage.distance_transform_edt(tierra)
    sombra_borde = np.exp(-dist_in / max(3.0, 9.0 * escala_px)) * 0.16
    tierra_rgb = tierra_rgb * (1.0 - sombra_borde[..., None]) + tinta_isla * sombra_borde[..., None]
    tierra_rgb = tierra_rgb * (1.0 - trazo_tierra[..., None]) + tinta_isla * trazo_tierra[..., None]

    # Combinar mar y tierra
    img = np.where(tierra[..., None], tierra_rgb, mar)

    # --- 5) LÍNEA DE COSTA GRABADA NÍTIDA ---
    # Borde exterior de tierra (1-2 px más grueso al sureste para sensación de relieve)
    costa_borde = tierra ^ ndimage.binary_erosion(tierra, iterations=max(1, int(round(1.6 * escala_px))))
    costa_sombra = ndimage.shift(costa_borde.astype(np.float32), shift=(max(1, int(round(1.5 * escala_px))), max(1, int(round(1.5 * escala_px)))), order=0)
    costa_opac = np.clip(costa_borde.astype(np.float32) * 0.90 + costa_sombra * 0.35, 0.0, 0.92)
    costa_opac = ndimage.gaussian_filter(costa_opac, sigma=0.55)
    img = img * (1.0 - costa_opac[..., None]) + tinta_isla * costa_opac[..., None]

    return np.clip(img, 0, 255).astype(np.uint8), tierra, bati


def perfil_batimetrico_vertical(gmrt_path: Path, n_puntos: int = 1200) -> tuple[np.ndarray, np.ndarray]:
    """Extrae un perfil batimétrico real de GMRT descendiendo por el talud de Galápagos hacia el abismo.

    Muestrea el fondo marino real a lo largo de la fosa norte-noroeste desde la plataforma
    de Fernandina/Pinta hacia el abismo de la Estación 3413 (~1360-1500 brazas).
    """
    with rasterio.open(gmrt_path) as src:
        arr = src.read(1)
        # Transecto real desde el talud submarino al noroeste de Pinta (-90.8, 0.85) hacia el
        # abismo de la Est. 3413 (-92.4, 2.55) y llanura abisal occidental (-94.2, 2.1)
        lons = np.linspace(-90.75, -94.3, n_puntos)
        lats = np.linspace(0.75, 2.55, n_puntos)
        rows, cols = rasterio.transform.rowcol(src.transform, lons, lats)
        rows = np.clip(rows, 0, src.height - 1)
        cols = np.clip(cols, 0, src.width - 1)
        elev_m = arr[rows, cols].astype(np.float32)
        if np.isnan(elev_m).any():
            elev_m = np.nan_to_num(elev_m, nan=-2500.0)
    prof_brazas = np.clip(-elev_m / BRAZA_A_METROS, 120.0, 1850.0)
    prof_brazas = ndimage.gaussian_filter1d(prof_brazas, sigma=max(12, n_puntos // 45))
    return np.linspace(0.0, 1.0, n_puntos), prof_brazas
