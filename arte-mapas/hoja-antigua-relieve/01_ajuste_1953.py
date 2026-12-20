# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Hoja antigua con relieve · paso 1: casar el relieve moderno con la carta de 1953.

La piel es la carta 1375 del Almirantazgo británico, «Archipiélago de Colón (Galapagos
Islands)», edición de 1953 (dominio público; ver LEEME.md). Aquí NO se deforma la carta:
se lleva el relieve Copernicus GLO-30 al espacio de píxeles del escaneo, para que la
letra y el grabado queden intactos.

  1. Retícula: se localizan los meridianos 92°–89° O y los paralelos 1° N, 0° y 1° S
     del escaneo y se ajusta una transformación afín (la carta es Mercator y a ±2° del
     ecuador la latitud creciente es lineal a 1 parte en 5000).
  2. Máscara de tierra de la carta: el tinte ocre de las islas.
  3. Ajuste local: cada isla de la carta se casa con la costa moderna con una traslación
     propia (correlación de máscaras). Las cartas anteriores al satélite tienen las islas
     corridas cientos de metros unas respecto a otras.
  4. Alturas: para cada píxel de la carta, la cota Copernicus del punto que le corresponde
     según la isla más cercana.

Salidas (en geodatos/descargas/hoja-antigua/, fuera de git):
  alturas.npz        parches de alturas por isla, en píxeles del escaneo
  ajuste.json        retícula, traslación y solape de cada isla
  control_ajuste.jpg carta con la costa moderna encima, para mirarla

Uso:  geodatos/.venv/bin/python -I arte-mapas/hoja-antigua-relieve/01_ajuste_1953.py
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

Image.MAX_IMAGE_PIXELS = None
RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
W = os.path.join(RAIZ, "geodatos", "descargas", "hoja-antigua")
ESCANEO = os.path.join(W, "escaneo", "carta1375_1953.jpg")
# Teselas Copernicus GLO-30: las nueve del repo (geodatos/descargas/dem) y dos más para Darwin y Wolf.
DEMS = [os.environ.get("DEM_DIR", os.path.join(RAIZ, "geodatos", "descargas", "dem")), os.path.join(W, "dem")]

# Recuadro del mapa principal en el escaneo (dentro del marco graduado), en píxeles.
PANEL = (500, 540, 9060, 10680)  # x0, y0, x1, y1


def merc(lat):
    return np.degrees(np.log(np.tan(np.pi / 4 + np.radians(lat) / 2)))


def inv_merc(y):
    return np.degrees(2 * np.arctan(np.exp(np.radians(y))) - np.pi / 2)


def reticula(gris):
    """Afín (lon, latitud creciente) → (x, y) a partir de las líneas de la retícula."""
    def centro(perfil, base):
        perfil = perfil - np.median(perfil)
        i = int(perfil.argmax())
        j = np.arange(max(i - 3, 0), min(i + 4, len(perfil)))
        return base + (perfil[j] * j).sum() / perfil[j].sum(), perfil[i]

    w = 90
    mer, par = {}, {}
    for lon, x0 in [(-92, 1198), (-91, 3530), (-90, 5860), (-89, 8190)]:
        pts = []
        for y in range(700, 10400, 400):
            c, f = centro(np.median(255 - gris[y:y + 400, x0 - w:x0 + w], 0), x0 - w)
            if f > 60:
                pts.append((y + 200, c))
        pts = np.array(pts)
        mer[lon] = np.polyfit(pts[:, 0], pts[:, 1], 1)      # x = a·y + b
    for lat, y0 in [(1, 2630), (0, 4960), (-1, 7310)]:
        pts = []
        for x in range(600, 8900, 400):
            c, f = centro(np.median(255 - gris[y0 - w:y0 + w, x:x + 400], 1), y0 - w)
            if f > 60:
                pts.append((x + 200, c))
        pts = np.array(pts)
        par[lat] = np.polyfit(pts[:, 0], pts[:, 1], 1)      # y = c·x + d
    src, dst = [], []
    for lon, (a, b) in mer.items():
        for lat, (c, d) in par.items():
            y = (c * b + d) / (1 - a * c)
            src.append((lon, merc(lat), 1.0))
            dst.append((a * y + b, y))
    src, dst = np.array(src), np.array(dst)
    A, *_ = np.linalg.lstsq(src, dst, rcond=None)           # (3, 2)
    res = src @ A - dst
    return A, float(np.abs(res).max())


def main():
    rgb = np.asarray(Image.open(ESCANEO).convert("RGB"))
    gris = rgb.mean(2).astype(np.float32)
    A, res = reticula(gris)
    print(f"retícula: residuo máximo {res:.2f} px; {abs(A[0, 0]):.1f} px por grado")
    M = np.vstack([A.T, [0, 0, 1]])                         # (lon, m, 1) → (x, y, 1)
    Minv = np.linalg.inv(M)

    x0, y0, x1, y1 = PANEL
    sub = rgb[y0:y1, x0:x1].astype(np.int16)
    H, Wd = sub.shape[:2]

    # --- relieve moderno llevado a los píxeles del escaneo ---
    rutas = sorted(p for d in DEMS for p in glob.glob(os.path.join(d, "Copernicus_DSM_COG_10_*_DEM.tif")))
    if not rutas:
        sys.exit("Faltan las teselas Copernicus GLO-30 (geodatos/descargas/dem). Ver LEEME.md.")
    fuentes = [rasterio.open(p) for p in rutas]
    mos, tr = merge(fuentes, nodata=0)
    dem = np.nan_to_num(mos[0].astype(np.float32))
    dem[dem < 0] = 0

    def muestrea(xs, ys, orden=1):
        """Cota Copernicus en los píxeles (xs, ys) del escaneo."""
        lon = Minv[0, 0] * xs + Minv[0, 1] * ys + Minv[0, 2]
        lat = inv_merc(Minv[1, 0] * xs + Minv[1, 1] * ys + Minv[1, 2])
        col = (lon - tr.c) / tr.a - 0.5
        fil = (lat - tr.f) / tr.e - 0.5
        return ndi.map_coordinates(dem, [fil, col], order=orden, mode="constant", cval=0)

    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    moderno = np.empty((H, Wd), np.float32)
    for i in range(0, H, 1024):                             # por franjas, para no llenar la memoria
        moderno[i:i + 1024] = muestrea(xx[i:i + 1024], yy[i:i + 1024])
    m_mod = moderno > 0.5

    # --- máscara de tierra de la carta: tinte ocre ---
    # El papel del mar es ≈ (254, 253, 230) y el ocre va de (248, 234, 208) en Isabela a (227, 217, 194)
    # en Santa Cruz: lo que los separa es que el ocre tiene más rojo que verde.
    r, g = sub[..., 0], sub[..., 1]
    ocre = (r > 185) & (r - g > 6) & (r - g < 30)
    ocre = ndi.median_filter(ocre.astype(np.uint8), size=7).astype(bool)
    # Las manchas de humedad del papel también son ocres: solo cuenta lo que está a menos de 1,2 km de
    # tierra moderna (la carta de 1953 sale de levantamientos aéreos y las islas casan a menos de 1 km).
    ocre &= ndi.distance_transform_edt(~m_mod) < 25
    ocre = ndi.binary_closing(ocre, iterations=6)           # tapa rótulos, curvas y la línea de costa
    ocre = ndi.binary_fill_holes(ocre)
    ocre = ndi.binary_opening(ocre, iterations=2)
    et, n = ndi.label(ocre)
    print(f"islas en la carta: {n}")

    # --- traslación por isla ---
    dxs, dys = np.zeros(n + 1, np.float32), np.zeros(n + 1, np.float32)
    informe = []
    for k, sl in enumerate(ndi.find_objects(et), start=1):
        m = 80
        ya, yb = max(sl[0].start - m, 0), min(sl[0].stop + m, H)
        xa, xb = max(sl[1].start - m, 0), min(sl[1].stop + m, Wd)
        c = (et[ya:yb, xa:xb] == k).astype(np.float32)
        mo = m_mod[ya:yb, xa:xb].astype(np.float32)
        # correlación por FFT; se busca el desplazamiento (≤ m px) de mayor solape
        f = np.fft.irfft2(np.fft.rfft2(mo) * np.conj(np.fft.rfft2(c)), s=c.shape)
        f = np.fft.fftshift(f)
        cy, cx = c.shape[0] // 2, c.shape[1] // 2
        v = f[cy - m:cy + m + 1, cx - m:cx + m + 1]
        j, i = np.unravel_index(v.argmax(), v.shape)
        dy, dx = j - m, i - m                               # la tierra moderna está corrida (dx, dy) respecto a la carta
        a_c = float(c.sum())
        solape0 = float((c * mo).sum()) / a_c
        solape = float(v.max()) / a_c
        if solape < 0.5 or a_c < 400:                       # islote que no casa con nada: sin traslación
            dx = dy = 0
            solape = solape0
        dxs[k], dys[k] = dx, dy
        cyx = ndi.center_of_mass(c)
        informe.append({"isla": k, "x": int(xa + cyx[1] + x0), "y": int(ya + cyx[0] + y0), "area_px": int(a_c),
                        "dx_px": int(dx), "dy_px": int(dy), "solape_sin": round(solape0, 3), "solape": round(solape, 3)})
    mpp = 111320.0 / abs(A[0, 0])
    for d in sorted(informe, key=lambda d: -d["area_px"])[:16]:
        print(f"  isla en ({d['x']},{d['y']}) {d['area_px'] * mpp * mpp / 1e6:8.1f} km²  "
              f"corrida {np.hypot(d['dx_px'], d['dy_px']) * mpp / 1000:4.1f} km  solape {d['solape_sin']:.2f} → {d['solape']:.2f}")

    # --- alturas en el espacio de la carta ---
    idx = ndi.distance_transform_edt(~ocre, return_distances=False, return_indices=True)
    cerc = et[idx[0], idx[1]]                               # isla de la carta más cercana a cada píxel
    del idx
    z = np.zeros((H, Wd), np.float32)
    for i in range(0, H, 1024):
        s = slice(i, i + 1024)
        z[s] = muestrea(xx[s] + dxs[cerc[s]], yy[s] + dys[cerc[s]], orden=3)
    z = np.clip(z, 0, None)
    costa_mod = np.zeros((H, Wd), bool)
    for i in range(0, H, 1024):
        s = slice(i, i + 1024)
        costa_mod[s] = muestrea(xx[s] + dxs[cerc[s]], yy[s] + dys[cerc[s]]) > 0.5
    print(f"cota máxima {z.max():.0f} m; tierra moderna fuera del ocre: "
          f"{(costa_mod & ~ocre).sum() * mpp * mpp / 1e6:.0f} km²; ocre sin tierra moderna: {(ocre & ~costa_mod).sum() * mpp * mpp / 1e6:.0f} km²")

    # --- parches por isla ---
    parches = {}
    meta = []
    et_d, nd = ndi.label(ndi.binary_dilation(z > 0, iterations=12))
    for k, sl in enumerate(ndi.find_objects(et_d), start=1):
        ya, yb = max(sl[0].start - 4, 0), min(sl[0].stop + 4, H)
        xa, xb = max(sl[1].start - 4, 0), min(sl[1].stop + 4, Wd)
        parches[f"z{k}"] = z[ya:yb, xa:xb]
        meta.append([int(xa + x0), int(ya + y0), int(xb + x0), int(yb + y0)])
    np.savez_compressed(os.path.join(W, "1953", "alturas.npz"), **parches)
    json.dump({"escaneo_px": [rgb.shape[1], rgb.shape[0]], "panel": PANEL, "m_por_px": mpp, "afin": A.tolist(),
               "residuo_reticula_px": res, "parches": meta, "islas": informe},
              open(os.path.join(W, "1953", "ajuste.json"), "w"), indent=1)

    # --- imagen de control: costa moderna ajustada (rojo) y sin ajustar (azul) sobre la carta ---
    ctl = rgb[y0:y1, x0:x1].copy()
    for masc, color in [(m_mod, (40, 90, 255)), (costa_mod, (230, 30, 30))]:
        orilla = masc ^ ndi.binary_erosion(masc, iterations=2)
        ctl[orilla] = color
    Image.fromarray(ctl).save(os.path.join(W, "1953", "control_ajuste.jpg"), quality=90)
    print("listo:", os.path.join(W, "1953", "alturas.npz"))


if __name__ == "__main__":
    main()
