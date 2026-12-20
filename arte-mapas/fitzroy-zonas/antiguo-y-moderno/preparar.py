# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Pósters de zonas de FitzRoy · paso 1: tierra, alturas y fondo marino de cada zona.

  · alturas: las de la hoja entera (Copernicus encajado en la costa de 1836), una celda por px del escaneo;
  · tierra: máscara a 2 celdas por px cuyo borde cae sobre la línea de costa grabada (cuenca hidrográfica
    sobre la tinta, con semillas dentro y fuera de la isla);
  · fondo: GMRT corrido con cada isla. FitzRoy puso las islas hasta 10 km fuera de su sitio, así que el
    fondo se mueve con la isla más cercana, se suaviza y llega a cero en la costa dibujada.

Uso:  HOJA_DIR=… DEM_DIR=… GMRT_DIR=… TRABAJO=… python -I preparar.py oeste [sureste …]
"""
import glob
import json
import os
import sys

import numpy as np
import rasterio
from PIL import Image
from rasterio.merge import merge
from scipy import ndimage as ndi
from scipy.interpolate import RBFInterpolator
from skimage.segmentation import watershed

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tinta as T  # noqa: E402

ZONAS = json.load(open(os.path.join(T.AQUI, "zonas.json"), encoding="utf-8"))
TRABAJO = os.environ.get("TRABAJO", os.path.join(T.RAIZ, "geodatos", "descargas", "fitzroy-zonas"))
D = os.path.join(T.HOJA, "1841")
MARGEN = 260                                   # px alrededor de la zona: lo que le puede echar sombra o luz


def inv_merc(y):
    return np.degrees(2 * np.arctan(np.exp(np.radians(y))) - np.pi / 2)


def alturas(aj, caja):
    x0, y0, x1, y1 = caja
    z = np.zeros((y1 - y0, x1 - x0), np.float32)
    a = np.load(os.path.join(D, "alturas2.npz"))
    for k, (xa, ya, xb, yb) in enumerate(aj["parches"], start=1):
        ia, ib, ja, jb = max(xa, x0), min(xb, x1), max(ya, y0), min(yb, y1)
        if ib <= ia or jb <= ja:
            continue
        f = a[f"z{k}"]
        g = f.reshape(f.shape[0] // 2, 2, f.shape[1] // 2, 2).mean((1, 3))
        s = (slice(ja - y0, jb - y0), slice(ia - x0, ib - x0))
        z[s] = np.maximum(z[s], g[ja - ya:jb - ya, ia - xa:ib - xa])
    return z


def mascara_tierra(nombre, caja, z):
    """Tierra a 2 celdas por px, dentro de la caja de la zona."""
    x0, y0, x1, y1 = caja
    t = T.Tinta(caja, alisar=False)
    h, w = 2 * (y1 - y0), 2 * (x1 - x0)
    a = np.concatenate([t.alfa(2.0, j, min(h, j + 1024), 0, w) for j in range(0, h, 1024)])
    tz = ndi.zoom((z > 0.5).astype(np.float32), 2, order=1) > 0.5
    marcas = np.zeros((h, w), np.int32)
    marcas[ndi.distance_transform_edt(tz) > 16] = 1
    marcas[ndi.distance_transform_edt(~tz) > 14] = 2
    caja2 = lambda c: (slice(max(0, 2 * (c[1] - y0)), max(0, 2 * (c[3] - y0))), slice(max(0, 2 * (c[0] - x0)), max(0, 2 * (c[2] - x0))))
    for c in ZONAS["duda"]:
        marcas[caja2(c)] = 0
    for c in ZONAS["es_mar"]:
        marcas[caja2(c)] = 2
    for c in ZONAS["es_tierra"]:
        marcas[caja2(c)] = 1
    m = watershed(ndi.gaussian_filter(a, 1.0), marcas) == 1
    # Los arrecifes punteados de la orilla no son tierra: el papel que se alcanza desde el mar entre punto y
    # punto vuelve a ser mar. Solo cerca del borde, y sin colarse por huecos de menos de 5 celdas.
    cerca = ndi.distance_transform_edt(m) < 60
    # Si por un hueco se vaciara un tramo entero de costa (más de 5000 celdas), ahí se exige un hueco mayor.
    def arrecife(it):
        paso = ndi.binary_opening((a < 0.22) & (cerca | ~m), iterations=it)
        fuera = ndi.binary_propagation(paso & (ndi.distance_transform_edt(~m) > 6), mask=paso)
        return m & ndi.binary_dilation(fuera, iterations=4)
    q = arrecife(2)
    g, _ = ndi.label(q)
    fuga = (np.bincount(g.ravel()) > 5000)[g] & q
    m &= ~np.where(fuga, arrecife(3), q)
    m = ndi.binary_fill_holes(ndi.binary_opening(m, iterations=3))
    for xa, ya, xb, yb in ZONAS["islotes"]:
        ja, jb, ia, ib = 2 * (ya - y0), 2 * (yb - y0), 2 * (xa - x0), 2 * (xb - x0)
        if ja < 0 or ia < 0 or jb > h or ib > w:
            continue
        c = ndi.binary_fill_holes(ndi.binary_closing(a[ja:jb, ia:ib] > 0.35, iterations=2))
        c = ndi.binary_opening(c, iterations=5)
        m[ja:jb, ia:ib] |= c
    return ndi.gaussian_filter(m.astype(np.float32), 1.0)


def recorta_fernandina(z, t, x0):
    """En Fernandina el relieve de hoy se sale por el oeste de la costa que dibujó FitzRoy: baja a cero hasta ella.

    Es la corrección de `color-de-epoca/alturas_sin_doble.py`. La otra mitad de aquel arreglo (islas repetidas en
    dos parches) no hace falta: aquí los parches se funden en una sola malla y las copias difieren en 4 m o menos.
    """
    q = np.clip(ndi.distance_transform_edt(t[::2, ::2] > 0.5) / 22.0, 0, 1)
    baja = np.pad(q * q * (3 - 2 * q), MARGEN)
    oeste = np.clip((520 - (np.arange(z.shape[1]) + x0 - MARGEN)) / 80.0, 0, 1)
    ys = slice(MARGEN + 4207 - ZONAS["oeste"]["caja"][1], MARGEN + 4827 - ZONAS["oeste"]["caja"][1])
    z[ys] *= (1 - oeste * (1 - baja[ys])).astype(np.float32)


def fondo_marino(aj, caja, z):
    """Profundidad (m, positiva) en la zona, con el fondo corrido igual que las islas."""
    A = np.array(aj["afin"])
    Mi = np.linalg.inv(np.vstack([A.T, [0, 0, 1]]))

    def lonlat(xs, ys):
        return Mi[0, 0] * xs + Mi[0, 1] * ys + Mi[0, 2], inv_merc(Mi[1, 0] * xs + Mi[1, 1] * ys + Mi[1, 2])

    def lector(rutas, rellena=False):
        mos, tr = merge([rasterio.open(p) for p in sorted(rutas)])
        mos = np.nan_to_num(mos[0].astype(np.float32))
        for j in np.nonzero((mos == 0).mean(1) > 0.6)[0]:         # costura vacía entre dos teselas
            if rellena and 4 < j < mos.shape[0] - 4:
                mos[j] = mos[j - 3]
        for i in np.nonzero((mos == 0).mean(0) > 0.6)[0]:
            if rellena and 4 < i < mos.shape[1] - 4:
                mos[:, i] = mos[:, i - 3]
        return lambda lon, lat, o=1: ndi.map_coordinates(mos, [(lat - tr.f) / tr.e - .5, (lon - tr.c) / tr.a - .5],
                                                         order=o, mode="nearest")
    dem = lector(glob.glob(os.path.join(os.environ["DEM_DIR"], "Copernicus_DSM_COG_10_*_DEM.tif")))
    gm = lector([os.path.join(os.environ["GMRT_DIR"], f"gmrt_{o}_{a}.tif") for o in (-92, -91, -90) for a in (-2, -1, 0)], True)
    alt = np.load(os.path.join(D, "alturas2.npz"))
    ctr, desp = [], []
    for k, (xa, ya, xb, yb) in enumerate(aj["parches"], start=1):
        g = alt[f"z{k}"][::2, ::2]
        if g.max() < 20 or g.size < 8000:
            continue
        m = 230
        yy, xx = np.mgrid[ya - m:yb + m, xa - m:xb + m].astype(np.float32)
        h = np.clip(dem(*lonlat(xx, yy)), 0, None)
        # correlación normalizada de forma (tierra sí/no y altura): cuánto corrió FitzRoy esta isla
        q = np.zeros_like(h)
        q[m:m + g.shape[0], m:m + g.shape[1]] = np.sqrt(g)
        f = np.fft.irfft2(np.fft.rfft2(np.sqrt(h)) * np.conj(np.fft.rfft2(q)), s=h.shape)
        f = np.fft.fftshift(f)
        c0, c1 = h.shape[0] // 2, h.shape[1] // 2
        v = f[c0 - 220:c0 + 221, c1 - 220:c1 + 221]
        j, i = np.unravel_index(v.argmax(), v.shape)
        for fx, fy in ((.25, .25), (.75, .25), (.25, .75), (.75, .75)):
            ctr.append((xa + fx * (xb - xa), ya + fy * (yb - ya)))
            desp.append((i - 220, j - 220))
        print(f"  isla {k}: corrida ({i - 220}, {j - 220}) px")
    x0, y0, x1, y1 = caja
    gy, gx = np.arange(y0, y1 + 32, 32.0), np.arange(x0, x1 + 32, 32.0)
    G = np.stack(np.meshgrid(gx, gy), -1).reshape(-1, 2)
    d = RBFInterpolator(np.array(ctr), np.array(desp, float), kernel="linear", smoothing=5)(G).reshape(len(gy), len(gx), 2)
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    co = [(yy - y0) / 32, (xx - x0) / 32]
    dx, dy = (ndi.map_coordinates(d[..., c], co, order=1) for c in (0, 1))
    p = gm(*lonlat(xx + dx, yy + dy), 3)
    mar = z < 0.5
    # Donde el GMRT aún ve tierra fuera de la costa dibujada, se rellena con el mar vecino.
    vale = (mar & (p < -8)).astype(np.float32)
    rel = sum(ndi.gaussian_filter(np.where(vale > 0, p, 0), s) * w for s, w in ((6, 1), (25, .1), (90, .01)))
    pes = sum(ndi.gaussian_filter(vale, s) * w for s, w in ((6, 1), (25, .1), (90, .01)))
    prof = -np.where(vale > 0, p, rel / np.maximum(pes, 1e-6))
    prof = ndi.gaussian_filter(prof, 6.0)
    t = np.clip(ndi.distance_transform_edt(mar) / 100.0, 0, 1)
    return (prof * (t * t * (3 - 2 * t)) * mar).astype(np.float32)


def main():
    os.makedirs(TRABAJO, exist_ok=True)
    aj = json.load(open(os.path.join(D, "ajuste.json")))
    for n in sys.argv[1:]:
        x0, y0, x1, y1 = ZONAS[n]["caja"]
        ancha = [x0 - MARGEN, y0 - MARGEN, x1 + MARGEN, y1 + MARGEN]
        z = alturas(aj, ancha)
        t = mascara_tierra(n, ZONAS[n]["caja"], z[MARGEN:-MARGEN, MARGEN:-MARGEN])
        np.save(os.path.join(TRABAJO, f"tierra_{n}.npy"), t.astype(np.float16))
        if n == "oeste":
            recorta_fernandina(z, t, x0)
        sal = {"z": z, "caja": np.array(ancha), "mpp": aj["m_por_px"]}
        if ZONAS[n]["fondo"]:
            sal["fondo"] = fondo_marino(aj, ancha, z)
        np.savez_compressed(os.path.join(TRABAJO, f"zona_{n}.npz"), **sal)
        Image.fromarray((t[::2, ::2] * 255).astype(np.uint8)).save(os.path.join(TRABAJO, f"control_tierra_{n}.png"))
        print("listo:", n, z.shape, flush=True)


if __name__ == "__main__":
    main()
