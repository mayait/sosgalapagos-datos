# Art Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE del repositorio): puede reutilizarse dando crédito.
"""Prepara las rejillas de cada encuadre: relieve (Copernicus GLO-30), cobertura (ESA WorldCover)
generalizada en tintas planas, máscara de tierra y altura para Blender.

Uso:  python -I guiones/preparar.py [archipielago|isabela]
Sale: salida/<encuadre>/rejilla.npz y altura.png (16 bits, para desplazar el plano en Blender).
"""
import pathlib
import sys

import numpy as np
import rasterio
from PIL import Image
from rasterio.enums import Resampling
from rasterio.merge import merge
from rasterio.transform import from_bounds
from scipy import ndimage as ndi

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from comun import CODIGOS, COPERNICUS, DATOS, ENCUADRES, SALIDA  # noqa: E402


def rejilla(nombre):
    o, s, e, n = ENCUADRES[nombre]["lim"]
    px = ENCUADRES[nombre]["px"]
    paso = max(e - o, n - s) / px
    w, h = round((e - o) / paso), round((n - s) / paso)
    return (o, s, e, n), w, h, paso


def mosaico(archivos, lim, paso, metodo, nodata=None):
    fuentes = [rasterio.open(f) for f in archivos]
    a, t = merge(fuentes, bounds=lim, res=(paso, paso), resampling=metodo, nodata=nodata)
    for f in fuentes:
        f.close()
    return a[0], t


def generalizar(cls, sigma, minimo):
    """Tintas planas: cada clase se suaviza (gaussiana sobre su indicador) y gana la mayor.
    Después se borran las manchas de menos de `minimo` píxeles (se funden con su vecina)."""
    pres = [c for c in CODIGOS if (cls == c).any()]
    pila = np.stack([ndi.gaussian_filter((cls == c).astype(np.float32), sigma) for c in pres])
    out = np.array(pres, np.uint8)[pila.argmax(0)]
    for c in pres:
        lab, k = ndi.label(out == c)
        if k == 0:
            continue
        tam = ndi.sum(np.ones_like(lab), lab, index=np.arange(1, k + 1))
        chicas = np.isin(lab, np.nonzero(tam < minimo)[0] + 1)
        if chicas.any():
            # vecino más cercano que no sea chico
            idx = ndi.distance_transform_edt(chicas, return_distances=False, return_indices=True)
            out[chicas] = out[tuple(i[chicas] for i in idx)]
    return out


def main(nombre):
    lim, w, h, paso = rejilla(nombre)
    sal = SALIDA / nombre
    sal.mkdir(parents=True, exist_ok=True)
    print(f"{nombre}: {w}×{h} px, {paso * 111.32:.3f} km/px")

    # Cobertura: moda de los píxeles de 10 m dentro de cada celda
    wc = sorted((DATOS / "wc").glob("*.tif"))
    cls, _ = mosaico(wc, lim, paso, Resampling.mode, nodata=0)
    cls = cls[:h, :w]
    # Mar = agua conectada al borde del encuadre (las lagunas interiores quedan como «agua»)
    agua = (cls == 80) | (cls == 0)
    lab, _ = ndi.label(agua)
    borde = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
    mar = np.isin(lab, borde[borde > 0])
    tierra = ~mar
    # quitar islotes de un solo píxel (ruido del clasificador en la rompiente)
    tierra = ndi.binary_opening(tierra, iterations=1)
    sigma = 1.6 if nombre == "archipielago" else 2.0
    c2 = np.where(tierra, cls, 0).astype(np.uint8)
    c2[tierra & ((c2 == 0))] = 60
    c2 = generalizar(np.where(tierra, c2, 255).astype(np.uint8), sigma, minimo=60)
    c2[~tierra] = 0

    # Relieve: Copernicus GLO-30 (promedio a la celda)
    cop = sorted(COPERNICUS.glob("Copernicus_DSM_COG_10_*_DEM.tif"))
    dem, _ = mosaico(cop, lim, paso, Resampling.average, nodata=-9999)
    dem = dem[:h, :w].astype(np.float32)
    dem[(dem < -100) | ~np.isfinite(dem)] = 0
    dem = np.where(tierra, np.clip(dem, 0, None), 0)
    print(f"  cota máx. {dem.max():.0f} m; clases {np.unique(c2)}")

    np.savez_compressed(sal / "rejilla.npz", dem=dem, cls=c2, tierra=tierra,
                        lim=np.array(lim), paso=paso)
    # altura para Blender: 0 = mar; la tierra arranca en 1/65535 (el relieve de costa lo da el escalón en Blender)
    Image.fromarray(np.clip(dem / 1800 * 65535, 0, 65535).astype(np.uint16)).save(sal / "altura.png")
    Image.fromarray((tierra * 255).astype(np.uint8)).save(sal / "tierra.png")


if __name__ == "__main__":
    for n in (sys.argv[1:] or ENCUADRES):
        main(n)
