# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Hoja antigua con relieve · paso 6: comprobar que la tinta del original se lee en toda la lámina.

Compara la lámina A0 terminada con el escaneo, bloque a bloque: mide el contraste local (desviación de
la claridad L*) en los dos y busca los sitios donde la lámina conserva menos de lo que tenía el escaneo,
que es donde una sombra puede estar tapando un rótulo o una cota. Saca un mapa de toda la hoja y los
peores sitios, lado a lado con el escaneo, para mirarlos.

Uso:  geodatos/.venv/bin/python -I arte-mapas/hoja-antigua-relieve/06_comprobar_tinta.py LAMINA_A0.tif DIR
"""
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
AQUI = os.path.dirname(os.path.abspath(__file__))
W = os.path.join(os.path.dirname(os.path.dirname(AQUI)), "geodatos", "descargas", "hoja-antigua")
ESCANEO = os.environ.get("HOJA_ESCANEO", os.path.join(W, "escaneo", "carta1375_1841_rmg.tiff"))
VENTANA = 28            # px del escaneo: más o menos una cota
MINIMO = 0.60           # parte del contraste del escaneo que tiene que quedar


def claridad(img):
    """L* de CIELAB (0–100)."""
    a = np.asarray(img, np.float32) / 255.0
    a = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    y = 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]
    return np.where(y > 0.008856, 116 * np.cbrt(y) - 16, 903.3 * y).astype(np.float32)


def contraste(L):
    m = ndi.uniform_filter(L, VENTANA)
    return np.sqrt(np.maximum(ndi.uniform_filter(L * L, VENTANA) - m * m, 0))


def main():
    lamina, salida = sys.argv[1], sys.argv[2]
    os.makedirs(salida, exist_ok=True)
    esc = Image.open(ESCANEO).convert("RGB")
    lam = Image.open(lamina).convert("RGB")
    # la carta dentro de la lámina: mismo cálculo que en el paso 4 (margen lateral del 3,3 %, 40 % del sobrante arriba)
    k = lam.width / 841.0
    cw = lam.width - 2 * round(round(0.033 * 841, 1) * k)
    ch = round(cw * esc.height / esc.width)
    cx, cy = (lam.width - cw) // 2, round((lam.height - ch) * 0.40)
    carta = lam.crop((cx, cy, cx + cw, cy + ch))
    c_esc = contraste(claridad(esc))
    c_lam = contraste(claridad(carta.resize(esc.size, Image.BOX)))
    hay = c_esc > 7.0                                   # donde el escaneo tiene tinta que leer
    razon = np.where(hay, c_lam / np.maximum(c_esc, 1e-3), 1.0)
    print(f"contraste conservado donde hay tinta: mediana {np.median(razon[hay]):.2f}; "
          f"p5 {np.percentile(razon[hay], 5):.2f}; p1 {np.percentile(razon[hay], 1):.2f}; "
          f"por debajo de {MINIMO}: {100 * (razon[hay] < MINIMO).mean():.2f} % de la tinta")
    mapa = np.clip(razon[::4, ::4], 0, 1.2) / 1.2
    rgb = np.stack([255 * (1 - mapa), 200 * mapa, 60 + 0 * mapa], -1)
    rgb[~hay[::4, ::4]] = 235
    Image.fromarray(rgb.astype(np.uint8)).save(os.path.join(salida, "contraste-conservado.jpg"), quality=90)
    # los peores sitios: mínimos locales de la razón, alisada al tamaño de un rótulo
    r = ndi.uniform_filter(np.where(hay, razon, 1.2), 40)
    e = cw / esc.width
    for n in range(12):
        j, i = np.unravel_index(np.argmin(r), r.shape)
        v = float(r[j, i])
        r[max(0, j - 150):j + 150, max(0, i - 150):i + 150] = 9
        a, b = 110, 75
        izq = esc.crop((i - a, j - b, i + a, j + b)).resize((880, 600), Image.LANCZOS)
        der = carta.crop((round((i - a) * e), round((j - b) * e), round((i + a) * e), round((j + b) * e))).resize((880, 600), Image.LANCZOS)
        o = Image.new("RGB", (1770, 600), "white")
        o.paste(izq, (0, 0))
        o.paste(der, (890, 0))
        o.save(os.path.join(salida, f"peor-{n + 1:02d}_x{i}_y{j}.jpg"), quality=92)
        print(f"  {n + 1:2d}. escaneo ({i}, {j}): contraste conservado {v:.2f}")


if __name__ == "__main__":
    main()
