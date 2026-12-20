# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Carta de 1953, luz física · paso 1: alturas finas recortadas por la costa dibujada.

Parte del ajuste que ya hizo arte-mapas/hoja-antigua-relieve/01_ajuste_1953.py (ajuste.json y
alturas.npz) y vuelve a muestrear el Copernicus GLO-30 al doble de resolución (≈ 24 m por
celda), con la misma traslación de cada isla. Diferencias con la vista previa:
  · el relieve termina donde la carta dibuja la costa: ninguna mancha se sale de la línea;
  · toda la tierra dibujada se levanta un poco, con el canto redondeado, como un gofrado;
  · se conserva el detalle fino (coladas, conos) y solo se quita el ruido de una celda.

Salida: alturas_finas.npz (z y máscara de tierra por parche) en geodatos/descargas/carta-1953/.
"""
import glob
import json
import os

import numpy as np
import rasterio
from PIL import Image
from rasterio.merge import merge
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(AQUI)))
D = os.environ.get("DATOS_1953", os.path.join(RAIZ, "geodatos", "descargas", "carta-1953"))
DEMS = [os.environ.get("DEM_DIR", os.path.join(RAIZ, "geodatos", "descargas", "dem")), os.path.join(D, "dem")]
F = 2                                  # celdas por píxel del escaneo
PEDESTAL = 14.0                        # m: lo que se levanta toda la tierra dibujada


def inv_merc(y):
    return np.degrees(2 * np.arctan(np.exp(np.radians(y))) - np.pi / 2)


def mascara_tierra(rgb, z):
    """Tierra dibujada: lo que la línea de costa encierra y está teñido de ocre.

    La línea de costa hace de barrera. Cada recinto que queda entre trazos es tierra si su tinte
    (rojo menos verde, promediado en todo el recinto) es ocre y cae sobre tierra moderna; así ni las
    manchas del papel ni el borde rojizo que deja el escáner junto a las letras pasan por tierra.
    """
    r, g, b = (np.pad(rgb[..., i].astype(np.float32), 12, mode="edge") for i in range(3))
    z = np.pad(z, 12)
    trazo = ndi.binary_closing((r + g + b) / 3 < 165, iterations=3)
    et, n = ndi.label(~trazo)
    ks = np.arange(1, n + 1)
    area = ndi.sum_labels(np.ones_like(z), et, ks)
    tinte = ndi.mean(r - g, et, ks)
    moderna = ndi.mean(z > 0.5, et, ks)
    buenos = ks[(tinte > 4.5) & (moderna > 0.5) & (area > 10)]
    m = ndi.binary_fill_holes(ndi.binary_closing(np.isin(et, buenos), iterations=7))
    et, n = ndi.label(ndi.binary_opening(m, iterations=1))
    if n:
        area = ndi.sum_labels(m, et, np.arange(1, n + 1))
        m = np.isin(et, 1 + np.flatnonzero(area > 250))
    return m[12:-12, 12:-12]


def main():
    aj = json.load(open(os.path.join(D, "ajuste.json")))
    alt = np.load(os.path.join(D, "alturas.npz"))
    esc = Image.open(os.path.join(D, "carta1375_1953.jpg")).convert("RGB")
    rutas = sorted(p for d in DEMS for p in glob.glob(os.path.join(d, "Copernicus_DSM_COG_10_*_DEM.tif")))
    mos, tr = merge([rasterio.open(p) for p in rutas], nodata=0)
    dem = np.clip(np.nan_to_num(mos[0].astype(np.float32)), 0, None)
    Mi = np.linalg.inv(np.vstack([np.array(aj["afin"]).T, [0, 0, 1]]))

    def muestrea(xs, ys):
        lon = Mi[0, 0] * xs + Mi[0, 1] * ys + Mi[0, 2]
        lat = inv_merc(Mi[1, 0] * xs + Mi[1, 1] * ys + Mi[1, 2])
        c, f = (lon - tr.c) / tr.a - 0.5, (lat - tr.f) / tr.e - 0.5
        c0, c1, f0, f1 = int(c.min()) - 8, int(c.max()) + 9, int(f.min()) - 8, int(f.max()) + 9
        assert c0 >= 0 and f0 >= 0 and c1 <= dem.shape[1] and f1 <= dem.shape[0], "faltan teselas del Copernicus (DEM_DIR)"
        return np.clip(ndi.map_coordinates(dem[f0:f1, c0:c1], [f - f0, c - c0], order=3, mode="nearest"), 0, None)

    sal = {}
    for k, (xa, ya, xb, yb) in enumerate(aj["parches"], start=1):
        z0 = alt[f"z{k}"]
        rgb = np.asarray(esc.crop((xa, ya, xb, yb)))
        m = mascara_tierra(rgb, z0)
        if not m.any():
            print(f"parche {k}: sin tierra dibujada, queda plano")
            continue
        # Traslación de cada isla: se prueba cada una y se queda la que reproduce alturas.npz.
        yy, xx = np.mgrid[ya:yb, xa:xb].astype(np.float64)
        tras = sorted({(i["dx_px"], i["dy_px"]) for i in aj["islas"]
                       if xa - 5 <= i["x"] <= xb + 5 and ya - 5 <= i["y"] <= yb + 5} | {(0, 0)})
        et, n = ndi.label(m)
        mejor, cual = np.full(n + 1, 1e18), np.zeros((n + 1, 2))
        for t in tras:
            d = np.abs(muestrea(xx[::2, ::2] + t[0], yy[::2, ::2] + t[1]) - z0[::2, ::2])
            s = ndi.mean(d, et[::2, ::2], np.arange(n + 1))
            s = np.where(np.isfinite(s), s, 1e17)
            g = s < mejor
            mejor[g], cual[g] = s[g], t
        idx = ndi.distance_transform_edt(~m, return_distances=False, return_indices=True)
        cerc = et[idx[0], idx[1]]
        H, W = m.shape
        fy = ya + (np.arange(H * F) + 0.5) / F - 0.5
        fx = xa + (np.arange(W * F) + 0.5) / F - 0.5
        YY, XX = np.meshgrid(fy, fx, indexing="ij")
        C = np.repeat(np.repeat(cerc, F, 0), F, 1)
        z = muestrea(XX + cual[C, 0], YY + cual[C, 1]).astype(np.float32)
        z = ndi.gaussian_filter(z, 0.9)                     # ruido de una celda
        # El Copernicus mide copas de árboles: esa rugosidad menuda se aplana a medias. Lo que de
        # verdad sobresale (conos, bordes de caldera, coladas) se queda entero.
        g = ndi.gaussian_filter(z, 8)
        fuerza = np.sqrt(ndi.gaussian_filter((z - g) ** 2, 10))
        z = g + (z - g) * (0.6 + 0.4 * np.clip((fuerza - 5) / 14, 0, 1))
        # Canto del gofrado: rampa suave hacia dentro de la costa dibujada.
        mf = ndi.gaussian_filter(np.repeat(np.repeat(m.astype(np.float32), F, 0), F, 1), 1.6)
        dist = ndi.distance_transform_edt(mf > 0.5).astype(np.float32)
        r = np.clip(dist / (3.0 * F), 0, 1)
        z = (z + PEDESTAL) * np.sin(r * np.pi / 2)
        sal[f"z{k}"], sal[f"m{k}"] = z, (mf * 255).astype(np.uint8)
        print(f"parche {k}: {W}×{H} px, {n} islas, cota máx. {z.max():.0f} m, ajuste {mejor[1:].max():.1f} m", flush=True)
    np.savez_compressed(os.path.join(D, "alturas_finas.npz"), **sal)


if __name__ == "__main__":
    main()
