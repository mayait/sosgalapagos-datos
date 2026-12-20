# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Carta de 1953 en tinta de época · paso 1: el sombreado del cartógrafo.

Dibuja el relieve como lo haría un sombreador de oficio (escuela suiza), no como un render:
formas grandes generalizadas y detalle fino encima, luz del noroeste que gira un poco según
la ladera, pendiente fuerte siempre algo más oscura y más contraste cuanto más alto.

Entrada: escaneo/carta1375_1953.jpg y 1953/{alturas.npz,ajuste.json}, que deja
laminas/hoja-antigua-relieve/01_ajuste_1953.py. Salida: tinta/planchas.npz, en píxeles del escaneo:
  tono   plancha de sombra (0 = papel, 1 = tinta llena)
  verde  plancha de la franja húmeda
  tierra máscara de la tierra impresa en 1953 (la tinta no cruza la costa dibujada)
  dx,dy  dirección del trazo del lápiz (cuesta abajo)

Uso: python -I arte-mapas/carta-1953-relieve/tinta-de-epoca/01_sombreado.py
"""
import json
import os

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
RAIZ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 3))
W = os.path.join(RAIZ, "geodatos", "descargas", "hoja-antigua")
ZONA = (1840, 3340, 7880, 8420)            # x0, y0, x1, y1: todas las islas salvo Darwin y Wolf
G = ndi.gaussian_filter


def suave(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def alturas(aj):
    x0, y0, x1, y1 = ZONA
    z = np.zeros((y1 - y0, x1 - x0), np.float32)
    npz = np.load(os.path.join(W, "1953", "alturas.npz"))
    for k, (xa, ya, xb, yb) in enumerate(aj["parches"], start=1):
        if xa < x0 or ya < y0:
            continue
        s = z[ya - y0:yb - y0, xa - x0:xb - x0]
        np.maximum(s, npz[f"z{k}"], out=s)
    return z


def mascara_tierra(rgb, z):
    """La tierra de 1953 es lo que encierra la línea de costa impresa.

    La tinta parte la hoja en recintos; cada recinto es tierra si la mayor parte lo es en el relieve
    de hoy. Así la mancha se detiene en la línea dibujada y las manchas de humedad no cuentan."""
    tinta = rgb.min(2) < 165
    et, n = ndi.label(~tinta)
    total = np.bincount(et.ravel(), minlength=n + 1)
    firme = np.bincount(et.ravel(), weights=(z > 0.5).ravel(), minlength=n + 1)
    es = firme > 0.5 * total
    es[0] = False
    tierra = es[et]
    for k in np.argsort(-total[1:])[:6] + 1:
        print(f"  recinto de {total[k]} px, tierra {firme[k] / total[k]:.2f}")
    # Entran la propia línea de costa y los rótulos; los recintos sueltos del mar (ojos de letras) salen.
    tierra = ndi.binary_fill_holes(ndi.binary_closing(tierra, iterations=4))
    tierra = ndi.binary_opening(tierra, iterations=4)
    et, n = ndi.label(tierra)
    area = np.bincount(et.ravel())
    print("  islas (px):", sorted(area[1:][area[1:] > 900])[::-1])
    return np.isin(et, np.flatnonzero(area > 900)[1:])


def derivadas(z, sigma, mpp):
    zs = G(z, sigma)
    gy, gx = np.gradient(zs)
    return gx / mpp, gy / mpp


def main():
    aj = json.load(open(os.path.join(W, "1953", "ajuste.json")))
    mpp = aj["m_por_px"]
    rgb = np.asarray(Image.open(os.path.join(W, "escaneo", "carta1375_1953.jpg")).crop(ZONA).convert("RGB"))
    z = alturas(aj)
    tierra = mascara_tierra(rgb, z)
    del rgb

    # (σ en px, exageración, peso): cuerpo del volcán, lomas y barrancos, coladas y conos.
    escalas = [(16, 9.0, 0.42), (4.5, 6.0, 0.28), (1.0, 4.8, 0.34)]
    sombra = np.zeros_like(z)
    luz = np.zeros_like(z)
    pend = np.zeros_like(z)
    # Azimut local: la luz gira hasta 25° para no correr paralela a la ladera grande.
    gx, gy = derivadas(z, 16, mpp)
    rumbo = np.arctan2(gy, gx)
    az = np.radians(225) + np.radians(25) * np.sin(2 * (rumbo - np.radians(225)))  # hacia el NO, con y hacia abajo
    lx, ly = np.cos(az), np.sin(az)
    for s, ex, peso in escalas:
        gx, gy = derivadas(z, s, mpp)
        gx, gy = gx * ex, gy * ex
        norma = 1 / np.sqrt(1 + gx * gx + gy * gy)
        # Subir hacia la luz = ladera de espaldas a ella.
        d = 0.70 * (gx * lx + gy * ly) + 0.16 * (-gx) + 0.14 * (-gy)
        d *= norma
        sombra += peso * np.clip(d, 0, None)
        luz += peso * np.clip(-d, 0, None)
        pend += peso * (1 - norma)
    # El trazo baja por la ladera ya generalizada: si siguiera cada barranco, parecería pelo.
    gx, gy = derivadas(z, 20, mpp)
    hx, hy = derivadas(z, 7, mpp)
    dx, dy = -(0.8 * gx + 0.2 * hx), -(0.8 * gy + 0.2 * hy)
    # Hondonadas y fondos de caldera, un punto más oscuros; aristas, un punto más claras.
    hueco = np.clip((G(z, 9) - G(z, 1.0)) / 90.0, -1, 1)

    alto = suave(60, 1300, G(z, 10))                          # perspectiva aérea
    contraste = 0.74 + 0.42 * alto
    tono = 0.085 + contraste * (1.75 * sombra + 0.85 * pend - 0.60 * luz) + 0.12 * hueco * contraste
    tono = np.maximum(tono, 0.06 + 0.45 * pend)            # ni la ladera al sol se queda sin lápiz
    tono = 0.92 * (1 - np.exp(-1.5 * tono))                  # hombro: la sombra no se empasta
    # El lápiz aclara al llegar a la costa, y la orilla al sol se queda en papel.
    dist = ndi.distance_transform_edt(tierra)
    tono *= 0.55 + 0.45 * suave(0, 26, dist)

    # Franja húmeda: entre 250 y 900 m, más ancha en las laderas del sur y del este.
    zs = G(z, 5)
    sur = G(np.clip(0.5 * (-dy * 1.0 - dx * 0.0), -1, 1), 18)  # > 0 cara norte
    verde = suave(90, 520, zs) * (1 - suave(780, 1250, zs + 160 * sur))

    n = np.hypot(dx, dy) + 1e-6
    # En lo llano la mano raya en diagonal, como se raya de oficio.
    f = n / (n + 0.008)
    dx, dy = f * dx / n + (1 - f) * 0.71, f * dy / n + (1 - f) * 0.71
    q = lambda a: np.clip(a * 255 + 0.5, 0, 255).astype(np.uint8)
    os.makedirs(os.path.join(W, "tinta", "v"), exist_ok=True)
    np.savez(os.path.join(W, "tinta", "planchas.npz"), tono=q(tono), verde=q(verde), tierra=tierra.astype(np.uint8),
             dx=dx.astype(np.float16), dy=dy.astype(np.float16), zona=np.array(ZONA))
    t = tono[tierra]
    print("tono p5/p50/p95/p99:", np.percentile(t, [5, 50, 95, 99]).round(2))
    Image.fromarray(255 - q(tono * tierra)).reduce(3).save(os.path.join(W, "tinta", "v", "tono.png"))


if __name__ == "__main__":
    main()
