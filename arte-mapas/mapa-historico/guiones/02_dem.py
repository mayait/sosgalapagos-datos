# Art Galápagos · mapas históricos con relieve
# Autoría: Julián Maya · Apache 2.0 (ver LEEME.md)
"""Mosaico del relieve Copernicus GLO-30 (© DLR e.V. 2010-2014 y © Airbus Defence and Space GmbH
2014-2018, provisto bajo COPERNICUS por la Unión Europea y la ESA) para todo el archipiélago.

Salida: trabajo/dem_<res>s.tif (EPSG:4326). Uso: python -I 02_dem.py [arcosegundos=1]
"""
import sys, shutil, urllib.request
from pathlib import Path
import numpy as np, rasterio
from rasterio.merge import merge
from rasterio.enums import Resampling
sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import DESCARGAS, TRABAJO, TESELAS, DEM_DIRS

URL = "https://copernicus-dem-30m.s3.amazonaws.com/{n}/{n}.tif"  # cubo público de AWS Open Data
res_s = float(sys.argv[1]) if len(sys.argv) > 1 else 1.0
carpeta = DESCARGAS / "dem"; carpeta.mkdir(exist_ok=True)
rutas = []
for lat, lon in TESELAS:
    n = f"Copernicus_DSM_COG_10_{lat}_00_{lon}_00_DEM"
    dst = carpeta / f"{n}.tif"
    if not dst.exists():
        for d in DEM_DIRS:
            if (d / f"{n}.tif").exists():
                shutil.copy(d / f"{n}.tif", dst); break
    if not dst.exists():
        try:
            urllib.request.urlretrieve(URL.format(n=n), dst)
        except Exception:
            continue  # tesela de puro mar: no existe
    rutas.append(dst)
print("teselas:", len(rutas))
# Encuadre del archipiélago
W, E, S, N = -92.10, -89.15, -1.50, 1.72
srcs = [rasterio.open(r) for r in rutas]
res = res_s / 3600
arr, tr = merge(srcs, bounds=(W, S, E, N), res=res, nodata=0, resampling=Resampling.bilinear)
z = arr[0].astype(np.float32); z[z < 0] = 0
perfil = dict(driver="GTiff", height=z.shape[0], width=z.shape[1], count=1, dtype="float32",
              crs="EPSG:4326", transform=tr, compress="deflate", nodata=None)
out = TRABAJO / f"dem_{res_s:g}s.tif"
with rasterio.open(out, "w", **perfil) as d:
    d.write(z, 1)
print(out, z.shape, float(z.max()))
