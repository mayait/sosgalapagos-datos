# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Prepara las rejillas de altura de las tres zonas del banco de pruebas.

Uso:
    .venv/bin/python -I prep.py --cop <carpeta con teselas Copernicus GLO-30> \
                                --gmrt <gmrt.tif del archipiélago>

Escribe datos/<zona>.npz con:
  cop   alturas Copernicus GLO-30 en metros (mar = 0), con margen;
  gmrt  GMRT remuestreado a la misma rejilla (tierra y mar), metros;
  tierra máscara de tierra (Copernicus ≠ 0);
  meta  JSON: tamaño, margen en píxeles, km por píxel.
Fila 0 = norte. Lat/lon sin reproyectar: en el ecuador 1° ≈ 111 km en ambos ejes.
"""
import argparse
import glob
import json
from pathlib import Path

import numpy as np
import rasterio
from rasterio.merge import merge
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject

AQUI = Path(__file__).resolve().parent
KM_GRADO = 111.32

ap = argparse.ArgumentParser()
ap.add_argument("--cop", required=True)
ap.add_argument("--gmrt", required=True)
ap.add_argument("--zonas", nargs="*")
a = ap.parse_args()

zonas = json.loads((AQUI / "zonas.json").read_text())
(AQUI / "datos").mkdir(exist_ok=True)
teselas = sorted(glob.glob(str(Path(a.cop) / "*.tif")))

for clave, zn in zonas.items():
    if clave.startswith("_") or (a.zonas and clave not in a.zonas):
        continue
    paso = zn["paso"]
    w, e = zn["lon"]
    s, n = zn["lat"]
    m = zn["margen"]
    dx, dy = (e - w) * m, (n - s) * m
    W, E, S, N = w - dx, e + dx, s - dy, n + dy
    nx = int(round((E - W) / paso))
    ny = int(round((N - S) / paso))
    tr = from_origin(W, N, paso, paso)

    # Copernicus: promedio de los píxeles de 30 m que caen en cada celda
    fuentes = [rasterio.open(t) for t in teselas]
    cop, _ = merge(fuentes, bounds=(W, S, W + nx * paso, N), res=paso,
                   resampling=Resampling.average, nodata=0)
    cop = cop[0, :ny, :nx].astype(np.float32)
    for f in fuentes:
        f.close()
    tierra = cop > 0.05
    cop = np.where(tierra, cop, 0).astype(np.float32)

    # GMRT (tierra y mar) a la misma rejilla
    gm = np.full((ny, nx), np.nan, np.float32)
    with rasterio.open(a.gmrt) as g:
        reproject(rasterio.band(g, 1), gm, dst_transform=tr, dst_crs="EPSG:4326",
                  resampling=Resampling.bilinear, dst_nodata=np.nan)
    gm = np.where(np.isfinite(gm), gm, 0).astype(np.float32)

    pad_x = int(round(dx / paso))
    pad_y = int(round(dy / paso))
    meta = dict(clave=clave, nombre=zn["nombre"], nx=nx, ny=ny, pad_x=pad_x, pad_y=pad_y,
                km_px=paso * KM_GRADO, ancho_km=nx * paso * KM_GRADO,
                bounds=[W, S, W + nx * paso, N], **{k: zn[k] for k in zn if k not in ("nombre",)})
    np.savez_compressed(AQUI / "datos" / f"{clave}.npz", cop=cop, gmrt=gm, tierra=tierra,
                        meta=json.dumps(meta))
    print(clave, nx, ny, "max", cop.max(), "gmrt min", gm.min())
