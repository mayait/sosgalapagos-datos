# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Hoja antigua con relieve · paso 0 (carta de FitzRoy): reconstruir la tinta para imprimir en grande.

El mejor escaneo de dominio público de la carta de 1841 mide 5793 × 7828 px: a 1 m de ancho son
unos 150 ppp. Aquí se rehace la «piel» de la carta al tamaño de impresión sin inventar nada:

  1. Papel y tinta se separan. El papel (color, manchas, pliegues) se estima rellenando por debajo
     de la tinta con el papel vecino; la tinta es cuánto oscurece cada píxel respecto a ese papel.
  2. La tinta se amplía con un spline cúbico al doble de la resolución final y se le afila el borde
     (una curva empinada alrededor del medio tono). Es lo que hace un vectorizador: quedarse con la
     curva de nivel del trazo, suave y por debajo del píxel. Después se promedia 2 × 2, así que el
     borde queda limpio y sin dientes. No se reconoce ni se redibuja ninguna letra.
  3. El papel se amplía suave y se le añade un grano fino (ruido con semilla fija) para que no
     quede plástico; las manchas y pliegues son los del original.
  4. Se quita lo que no es de la carta: el sello rojo de la biblioteca y la signatura a lápiz.

Salidas en geodatos/descargas/hoja-antigua/1841/: piel.npy (uint8, alto × ancho × 3, al tamaño final)
y piel.json. Con --prueba saca solo tres recortes comparados con la ampliación corriente.

Uso:  geodatos/.venv/bin/python -I laminas/hoja-antigua-relieve/00_reconstruir_tinta.py [--ancho 10866] [--prueba]
"""
import argparse
import json
import os

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
W = os.path.join(RAIZ, "geodatos", "descargas", "hoja-antigua")
D = os.path.join(W, "1841")
ESCANEO = os.path.join(W, "escaneo", "carta1375_1841.jpg")
SELLO = (5200, 7140, 5500, 7440)        # sello rojo de la biblioteca (x0, y0, x1, y1): solo se quita lo rojo
SIGNATURA = (5040, 7535, 5430, 7665)    # signatura a lápiz bajo el marco
FUERZA = 0.90                           # opacidad del trazo: la tinta vieja no es negra del todo
T0, T1 = 0.21, 0.53                     # la tinta ampliada pasa de papel a tinta entre estos dos valores


def lum(a):
    return 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]


def separar():
    """Papel (RGB suave) y tinta (0–1) a la resolución del escaneo."""
    rgb = np.asarray(Image.open(ESCANEO).convert("RGB")).astype(np.float32)
    L = lum(rgb)
    fondo = ndi.gaussian_filter(L, 12)
    no_papel = L < fondo - 12
    x0, y0, x1, y1 = SELLO
    s = rgb[y0:y1, x0:x1]
    rojo = np.zeros(L.shape, bool)
    rojo[y0:y1, x0:x1] = ndi.binary_dilation((s[..., 0] - s[..., 1] > 22) & (s[..., 0] > 120), iterations=3)
    borrar = rojo.copy()
    x0, y0, x1, y1 = SIGNATURA
    borrar[y0:y1, x0:x1] = True
    no_papel |= borrar
    w = (~ndi.binary_dilation(no_papel, iterations=1)).astype(np.float32)
    papel = np.empty_like(rgb)
    pesos = [(2.5, 0.25), (10.0, 0.05), (40.0, 0.0)]
    ws = [ndi.gaussian_filter(w, s_) for s_, _ in pesos]
    for c in range(3):
        v = None
        for (s_, umbral), wk in zip(reversed(pesos), reversed(ws)):       # de lo más ancho a lo más fino
            cand = ndi.gaussian_filter(rgb[..., c] * w, s_) / np.maximum(wk, 1e-4)
            v = cand if v is None else np.where(wk > umbral, cand, v)
        papel[..., c] = v
    Lp = lum(papel)
    tinta = np.clip((Lp - L - 7.0) / np.maximum(Lp - 42.0 - 7.0, 30.0), 0, 1)
    tinta[borrar] = 0
    color = np.median(rgb[tinta > 0.93][::50], 0) + 12.0     # un punto más clara que el negro del marco
    return papel, tinta.astype(np.float32), color


def trozo(papel, tinta_s, color, esc, j0, j1, i0, i1, grano=None):
    """Piel reconstruida del recuadro [j0:j1, i0:i1] de la imagen final (esc = px finales por px de escaneo)."""
    yy, xx = np.mgrid[2 * j0:2 * j1, 2 * i0:2 * i1].astype(np.float32)
    a = ndi.map_coordinates(tinta_s, [(yy + 0.5) / (2 * esc) - 0.5, (xx + 0.5) / (2 * esc) - 0.5], order=3,
                            prefilter=False, mode="nearest")
    t = np.clip((a - T0) / (T1 - T0), 0, 1)
    nit = t * t * (3 - 2 * t)                                # el trazo nítido
    # Lo que no llega a trazo (suciedad, moho, el velo alrededor de la tinta) no se borra: queda como
    # una veladura suave, que es parte del carácter del papel.
    velo = np.clip(a, 0, 1) * (1 - nit) * 0.85
    a = (nit * FUERZA + velo * (1 - nit * FUERZA)).reshape(j1 - j0, 2, i1 - i0, 2).mean((1, 3))
    yy, xx = np.mgrid[j0:j1, i0:i1].astype(np.float32)
    co = [(yy + 0.5) / esc - 0.5, (xx + 0.5) / esc - 0.5]
    out = np.empty((j1 - j0, i1 - i0, 3), np.float32)
    g = 1.0 if grano is None else grano
    for c in range(3):
        p = ndi.map_coordinates(papel[..., c], co, order=1, mode="nearest") * g
        out[..., c] = p * (1 - a) + color[c] * a
    return np.clip(out + 0.5, 0, 255).astype(np.uint8)


def grano_fino(forma, semilla):
    """Grano de papel: ruido fino multiplicativo, ±1,5 %, con una pizca de mota más ancha."""
    rng = np.random.default_rng(semilla)
    n = ndi.gaussian_filter(rng.standard_normal(forma).astype(np.float32), 0.8) * 0.020
    n += ndi.gaussian_filter(rng.standard_normal(forma).astype(np.float32), 3.0) * 0.022
    return 1.0 + n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ancho", type=int, default=10866, help="ancho final de la carta en px")
    ap.add_argument("--prueba", action="store_true")
    a = ap.parse_args()
    os.makedirs(D, exist_ok=True)
    papel, tinta, color = separar()
    H, Wd = tinta.shape
    esc = a.ancho / Wd
    alto = round(H * esc)
    print(f"tinta: color {color.round()}, cobertura {tinta.mean():.3f}; escala {esc:.4f} → {a.ancho} × {alto} px")
    tinta_s = ndi.spline_filter(tinta, order=3, output=np.float32)
    del tinta

    if a.prueba:
        esc_img = Image.open(ESCANEO).convert("RGB")
        for nombre, (cx, cy) in {"volcan": (1320, 4050), "titulo": (2350, 900), "sondas": (2950, 4250)}.items():
            i0, j0 = int(cx * esc) - 500, int(cy * esc) - 375
            r = trozo(papel, tinta_s, color, esc, j0, j0 + 750, i0, i0 + 1000, grano_fino((750, 1000), 1))
            llano = esc_img.resize((a.ancho, alto), Image.LANCZOS, box=None).crop((i0, j0, i0 + 1000, j0 + 750))
            o = Image.new("RGB", (2000, 750))
            o.paste(llano, (0, 0))
            o.paste(Image.fromarray(r), (1000, 0))
            o.save(os.path.join(D, f"prueba_tinta_{nombre}.png"))
        return

    piel = np.lib.format.open_memmap(os.path.join(D, "piel.npy"), mode="w+", dtype=np.uint8, shape=(alto, a.ancho, 3))
    T = 1024
    for j0 in range(0, alto, T):
        j1 = min(alto, j0 + T)
        for i0 in range(0, a.ancho, T):
            i1 = min(a.ancho, i0 + T)
            piel[j0:j1, i0:i1] = trozo(papel, tinta_s, color, esc, j0, j1, i0, i1,
                                       grano_fino((j1 - j0, i1 - i0), 1000 * (j0 // T) + i0 // T))
        print(f"  fila {j1}/{alto}", flush=True)
    piel.flush()
    json.dump({"ancho": a.ancho, "alto": alto, "escala": esc, "tinta_rgb": [float(v) for v in color]},
              open(os.path.join(D, "piel.json"), "w"))
    print("listo:", os.path.join(D, "piel.npy"))


if __name__ == "__main__":
    main()
