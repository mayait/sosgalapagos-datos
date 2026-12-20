# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Carta de 1953 en tinta de época · paso 1: el sombreado del cartógrafo.

Dibuja el relieve como lo haría un sombreador de oficio (escuela suiza), no como un render:
formas grandes generalizadas y detalle fino encima, luz del noroeste que gira un poco según
la ladera, pendiente fuerte siempre algo más oscura y más contraste cuanto más alto.

Entrada: escaneo/carta1375_1953.jpg y 1953/{alturas.npz,ajuste.json}, que deja
arte-mapas/hoja-antigua-relieve/01_ajuste_1953.py. Salida: tinta/planchas.npz, en píxeles del escaneo:
  tono   aguada: sombreado con todo el detalle (0 = papel, 1 = tinta llena)
  trazo  grosor del achurado: solo formas generalizadas, sin manchas
  luz    luz que recibe el papel gofrado (128 = papel plano)
  verde  plancha de la franja húmeda
  tierra máscara de la tierra impresa en 1953 (la tinta no cruza la costa dibujada)
  dx,dy  dirección del trazo del lápiz (cuesta abajo)

Uso: python -I arte-mapas/carta-1953-relieve/tinta-de-epoca/01_sombreado.py
"""
import json
import os

import numpy as np
from numba import njit, prange
from PIL import Image
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
RAIZ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 3))
W = os.path.join(RAIZ, "geodatos", "descargas", "hoja-antigua")
ZONA = (1840, 3340, 7880, 8420)            # x0, y0, x1, y1: todas las islas salvo Darwin y Wolf
EXAG_PAPEL = 4.0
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


@njit(parallel=True, fastmath=True)
def cielo(h, alcance):
    """Parte del cielo que ve cada punto del gofrado (16 rumbos): la sombra blanda de los rincones."""
    H, W_ = h.shape
    o = np.empty_like(h)
    for i in prange(H):
        for j in range(W_):
            s = 0.0
            for k in range(16):
                a = 2 * np.pi * (k + 0.5) / 16
                c, d = np.cos(a), np.sin(a)
                m, r = 0.0, 1.5
                while r < alcance:
                    y, x = int(i + d * r + 0.5), int(j + c * r + 0.5)
                    if y < 0 or x < 0 or y >= H or x >= W_:
                        break
                    m = max(m, (h[y, x] - h[i, j]) / r)
                    r *= 1.28
                s += 1 - m / np.sqrt(1 + m * m)
            o[i, j] = s / 16
    return o


def gofrado(z, tierra, mpp):
    """Luz sobre el papel levantado: ventana ancha al noroeste más cielo. Nadie arroja sombra sobre el mar.

    El papel sube en la costa dibujada con un hombro redondo, como en un gofrado, y sobre esa meseta
    va el relieve de hoy, suavizado como lo suaviza la fibra."""
    z = np.where(tierra, z, 0)
    m = tierra.astype(np.float32)
    h = EXAG_PAPEL * (0.45 * G(z, 1.6) + 0.55 * G(z, 6)) / mpp + 3.2 * G(m, 3.5)      # en px
    gy, gx = np.gradient(h)
    n = 1 / np.sqrt(1 + gx * gx + gy * gy)
    sol, total = 0, 0
    for az in range(275, 360, 10):                          # una ventana, no un foco
        for al in (24, 36, 50):
            a, e = np.radians(az), np.radians(al)
            lx, ly, lz = np.sin(a) * np.cos(e), -np.cos(a) * np.cos(e), np.sin(e)
            sol = sol + np.clip((-gx * lx - gy * ly + lz) * n, 0, None)
            total += lz
    v = cielo(h, 60.0)
    return 0.62 * sol / total + 0.38 * G(v, 0.8)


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
    # Achurado: mismo criterio de luz, pero solo con las formas que un grabador resumiría.
    gx, gy = derivadas(z, 7, mpp)
    fx, fy = derivadas(z, 14, mpp)
    ax, ay = derivadas(z, 24, mpp)
    firme = suave(0.025, 0.09, np.hypot(fx, fy))             # en lo casi llano manda la ladera grande
    dx, dy = -(firme * gx + (1 - firme) * ax), -(firme * gy + (1 - firme) * ay)      # cuesta abajo
    tx, ty = 8 * (0.45 * gx + 0.55 * fx), 8 * (0.45 * gy + 0.55 * fy)
    norma = 1 / np.sqrt(1 + tx * tx + ty * ty)
    cara = (0.78 * (tx * lx + ty * ly) - 0.11 * tx - 0.11 * ty) * norma
    trazo = 0.95 * (1 - norma) ** 0.6 + 0.62 * np.clip(cara, 0, None) - 0.42 * np.clip(-cara, 0, None)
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

    trazo = np.clip(trazo * (0.80 + 0.30 * alto) - 0.03, 0, 0.74) * (0.45 + 0.55 * suave(0, 30, dist))
    trazo *= suave(0.018, 0.050, np.hypot(ax, ay) * 0.5 + np.hypot(fx, fy) * 0.5)      # y lo llano queda en papel
    luz_papel = gofrado(z, tierra, mpp)

    # Franja húmeda: entre 250 y 900 m, más ancha en las laderas del sur y del este.
    zs = G(z, 5)
    sur = G(np.clip(0.5 * (-dy * 1.0 - dx * 0.0), -1, 1), 18)  # > 0 cara norte
    verde = suave(90, 520, zs) * (1 - suave(780, 1250, zs + 160 * sur))

    q = lambda a: np.clip(a * 255 + 0.5, 0, 255).astype(np.uint8)
    os.makedirs(os.path.join(W, "tinta", "v"), exist_ok=True)
    np.savez(os.path.join(W, "tinta", "planchas.npz"), tono=q(tono), trazo=q(trazo), luz=q(luz_papel * 128 / 255), verde=q(verde), tierra=tierra.astype(np.uint8),
             dx=dx.astype(np.float32), dy=dy.astype(np.float32), zona=np.array(ZONA))
    t = tono[tierra]
    print("tono p5/p50/p95/p99:", np.percentile(t, [5, 50, 95, 99]).round(2))
    print("trazo p5/p50/p95/p99:", np.percentile(trazo[tierra], [5, 50, 95, 99]).round(2))
    print("luz p1/p5/p50/p95/p99:", np.percentile(luz_papel[tierra], [1, 5, 50, 95, 99]).round(2))
    Image.fromarray(q(luz_papel * 0.75)).reduce(3).save(os.path.join(W, "tinta", "v", "luz.png"))
    Image.fromarray(255 - q(tono * tierra)).reduce(3).save(os.path.join(W, "tinta", "v", "tono.png"))


if __name__ == "__main__":
    main()
