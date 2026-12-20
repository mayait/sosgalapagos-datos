# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Hoja antigua con relieve · paso 0 (carta de FitzRoy): reconstruir la tinta para imprimir en grande.

El mejor escaneo de dominio público de la carta de 1841 mide 5793 × 7828 px: en un A0 son unos
187 ppp. Aquí se rehace la «piel» de la carta al tamaño de impresión sin inventar nada:

  1. Papel y tinta se separan. El papel es el color del papel limpio más cercano (no el gris de
     los huecos de un achurado apretado); la tinta es cuánto oscurece cada píxel respecto a él.
  2. La tinta se amplía con un spline cúbico al doble de la resolución final y se le sube el
     contraste local con una curva suave (una sigmoide entre el hueco y el trazo vecinos), sin
     umbral duro: el borde conserva sus grises y el trazo queda del ancho del escaneo. Después se
     promedia 2 × 2. Lo que no llega a trazo (suciedad, velo) no se afila: queda como en el
     escaneo. No se reconoce ni se redibuja ninguna letra.
  3. El papel se amplía suave y se le añade un grano fino (ruido con semilla fija).
  4. Se quita lo que no es de la carta (cajas en fitzroy_1841.json): el sello rojo de la
     biblioteca, la signatura a lápiz y una mancha de suciedad en la cumbre de Santa Cruz.

Salidas en geodatos/descargas/hoja-antigua/1841/: piel_<ancho>.npy (uint8, alto × ancho × 3, al
tamaño final), piel_<ancho>.json y densidad.npy (cuánta tinta hay alrededor de cada píxel del
escaneo; el paso 4 la usa para que la sombra no tape los rótulos).

Uso:  geodatos/.venv/bin/python -I arte-mapas/hoja-antigua-relieve/00_reconstruir_tinta.py --ancho 9277
          [--escaneo RUTA] [--prueba DIR]
"""
import argparse
import json
import os

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(AQUI))
W = os.path.join(RAIZ, "geodatos", "descargas", "hoja-antigua")
D = os.path.join(W, "1841")
ESCANEO = os.environ.get("HOJA_ESCANEO", os.path.join(W, "escaneo", "carta1375_1841_rmg.tiff"))
CAJAS = json.load(open(os.path.join(AQUI, "fitzroy_1841.json"), encoding="utf-8"))
TINTA = np.array([41, 32, 24], np.float32)      # sepia muy oscuro: la tinta vieja no es negra del todo
OPACIDAD = 0.96
VENTANA = 7                                     # px del escaneo: vecindad donde se miden hueco y trazo
CORTE, PENDIENTE = 0.46, 0.16                   # la sigmoide: dónde cruza entre hueco y trazo, y cuán suave
PRUEBAS = {"ladera-santa-cruz": (3330, 5230), "cumbre-santa-cruz": (3060, 5020), "chatham": (5080, 5560),
           "cartela-titulo": (2350, 900)}


def lum(a):
    return 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]


def suave(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def separar(rgb, cajas):
    """Papel (RGB suave), tinta (0–1) y trazo vecino (0–1) a la resolución del escaneo."""
    L = lum(rgb)
    H, Wd = L.shape
    no_papel = L < ndi.gaussian_filter(L, 12) - 12
    # En un achurado apretado los huecos no llegan a blanco: no son papel limpio. Ahí (donde hay mucho
    # contraste fino) se comparan con lo más claro que hay cerca, y el papel se trae de más lejos. En una
    # mancha del papel no hay contraste fino: la mancha sigue siendo papel, con su color.
    fino = ndi.gaussian_filter(ndi.maximum_filter(L, VENTANA) - ndi.minimum_filter(L, VENTANA), 4) > 45
    no_papel |= fino & (L < ndi.gaussian_filter(ndi.maximum_filter(L, 31), 8) - 14)
    del fino
    borrar = np.zeros(L.shape, bool)
    if cajas:
        x0, y0, x1, y1 = cajas["sello"]
        s = rgb[y0:y1, x0:x1]
        borrar[y0:y1, x0:x1] = ndi.binary_dilation((s[..., 0] - s[..., 1] > 22) & (s[..., 0] > 120), iterations=3)
        x0, y0, x1, y1 = cajas["signatura"]
        borrar[y0:y1, x0:x1] = True
    no_papel |= borrar
    w = (~ndi.binary_dilation(no_papel, iterations=1)).astype(np.float32)
    del no_papel
    papel = np.empty_like(rgb)
    pesos = [(2.5, 0.25), (10.0, 0.05), (40.0, 0.01)]
    ws = [ndi.gaussian_filter(w, s_) for s_, _ in pesos]
    # Lo más ancho (σ = 160 px) se calcula a 1/8 de resolución; si ni así hay papel, el color mediano.
    h8, w8 = H // 8 * 8, Wd // 8 * 8
    wg = ndi.gaussian_filter(w[:h8, :w8].reshape(h8 // 8, 8, w8 // 8, 8).mean((1, 3)), 20)
    jj = np.clip((np.arange(H) + 0.5) / 8 - 0.5, 0, h8 // 8 - 1)
    ii = np.clip((np.arange(Wd) + 0.5) / 8 - 0.5, 0, w8 // 8 - 1)
    for c in range(3):
        g = ndi.gaussian_filter((rgb[:h8, :w8, c] * w[:h8, :w8]).reshape(h8 // 8, 8, w8 // 8, 8).mean((1, 3)), 20)
        g = np.where(wg > 0.002, g / np.maximum(wg, 1e-5), float(np.median(rgb[..., c][w > 0][::97])))
        v = ndi.map_coordinates(g, np.meshgrid(jj, ii, indexing="ij"), order=1, mode="nearest").astype(np.float32)
        for (s_, umbral), wk in zip(reversed(pesos), reversed(ws)):       # de lo más ancho a lo más fino
            v = np.where(wk > umbral, ndi.gaussian_filter(rgb[..., c] * w, s_) / np.maximum(wk, 1e-4), v)
        papel[..., c] = v
    del ws, w
    Lp = lum(papel)
    a = np.clip((Lp - L - 4.0) / np.maximum(Lp - 45.0, 30.0), 0, 1).astype(np.float32)
    a[borrar] = 0
    hi = ndi.gaussian_filter(ndi.maximum_filter(a, VENTANA), 2.0)
    if cajas:
        # Suciedad en una zona que el grabador dejó en blanco: se quita lo que no está junto a un trazo.
        m = np.zeros(L.shape, np.float32)
        for x0, y0, x1, y1 in cajas["limpiar"]:
            m[y0:y1, x0:x1] = 1
        m = ndi.gaussian_filter(m, 4)
        a *= 1 - m * (1 - suave(hi, 0.50, 0.78))
        hi = ndi.gaussian_filter(ndi.maximum_filter(a, VENTANA), 2.0)
    lo = ndi.gaussian_filter(ndi.minimum_filter(a, VENTANA), 2.0)
    return papel, a, hi, lo


def trozo(papel, a_s, hi, lo, esc, j0, j1, i0, i1, grano=None):
    """Piel reconstruida del recuadro [j0:j1, i0:i1] de la imagen final (esc = px finales por px de escaneo)."""
    yy, xx = np.mgrid[2 * j0:2 * j1, 2 * i0:2 * i1].astype(np.float32)
    co = [(yy + 0.5) / (2 * esc) - 0.5, (xx + 0.5) / (2 * esc) - 0.5]
    A = ndi.map_coordinates(a_s, co, order=3, prefilter=False, mode="nearest")
    HI = ndi.map_coordinates(hi, co, order=1, mode="nearest")
    LO = ndi.map_coordinates(lo, co, order=1, mode="nearest")
    c = np.maximum(HI - LO, 1e-3)
    s = 1 / (1 + np.exp(np.clip(-(A - (LO + CORTE * c)) / (PENDIENTE * c), -40, 40)))
    # Solo se afila donde hay trazo de verdad: contraste local suficiente y tinta vecina oscura. Una mancha
    # tenue o un velo se quedan como en el escaneo, sin convertirse en motas.
    wc = suave(c, 0.10, 0.32) * suave(HI, 0.30, 0.55)
    hi2 = np.minimum(1.0, HI * 1.12) ** 0.85
    lo2 = LO * (1 - 0.85 * wc) * np.clip(LO / 0.6, 0, 1) ** 0.5
    out = (1 - wc) * A + wc * (lo2 + (hi2 - lo2) * s)
    out = (np.clip((out - 0.05) / 0.95, 0, 1) * OPACIDAD).reshape(j1 - j0, 2, i1 - i0, 2).mean((1, 3))
    yy, xx = np.mgrid[j0:j1, i0:i1].astype(np.float32)
    co = [(yy + 0.5) / esc - 0.5, (xx + 0.5) / esc - 0.5]
    res = np.empty((j1 - j0, i1 - i0, 3), np.float32)
    g = 1.0 if grano is None else grano
    for ch in range(3):
        p = ndi.map_coordinates(papel[..., ch], co, order=1, mode="nearest") * g
        res[..., ch] = p * (1 - out) + TINTA[ch] * out
    return np.clip(res + 0.5, 0, 255).astype(np.uint8)


def grano_fino(forma, semilla):
    """Grano de papel: ruido fino multiplicativo, ±1,5 %, con una pizca de mota más ancha."""
    rng = np.random.default_rng(semilla)
    n = ndi.gaussian_filter(rng.standard_normal(forma).astype(np.float32), 0.8) * 0.020
    n += ndi.gaussian_filter(rng.standard_normal(forma).astype(np.float32), 3.0) * 0.022
    return 1.0 + n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ancho", type=int, default=9277, help="ancho final de la carta en px (9277 = lámina A0 a 300 ppp)")
    ap.add_argument("--escaneo", default=ESCANEO, help="archivo de origen (también con la variable HOJA_ESCANEO)")
    ap.add_argument("--prueba", default=None, help="solo saca recortes comparados con la ampliación corriente, en esta carpeta")
    a = ap.parse_args()
    os.makedirs(D, exist_ok=True)
    img = Image.open(a.escaneo).convert("RGB")
    rgb = np.asarray(img).astype(np.float32)
    H, Wd = rgb.shape[:2]
    cajas = CAJAS if [Wd, H] == CAJAS["escaneo_px"] else None
    if cajas is None:
        print("aviso: el escaneo no mide lo que fitzroy_1841.json espera; no se quita el sello ni la suciedad")
    papel, tinta, hi, lo = separar(rgb, cajas)
    del rgb
    esc = a.ancho / Wd
    alto = round(H * esc)
    print(f"tinta: cobertura {tinta.mean():.3f}; escala {esc:.4f} → {a.ancho} × {alto} px", flush=True)
    a_s = ndi.spline_filter(tinta, order=3, output=np.float32)

    if a.prueba:
        os.makedirs(a.prueba, exist_ok=True)
        for nombre, (cx, cy) in PRUEBAS.items():
            i0, j0 = int(cx * esc) - 900, int(cy * esc) - 600
            r = trozo(papel, a_s, hi, lo, esc, j0, j0 + 1200, i0, i0 + 1800, grano_fino((1200, 1800), 1))
            llano = img.resize((1800, 1200), Image.LANCZOS, box=(i0 / esc, j0 / esc, (i0 + 1800) / esc, (j0 + 1200) / esc))
            o = Image.new("RGB", (3620, 1200))
            o.paste(llano, (0, 0))
            o.paste(Image.fromarray(r), (1820, 0))
            o.save(os.path.join(a.prueba, f"prueba_tinta_{nombre}_{a.ancho}.png"))
        return

    np.save(os.path.join(D, "densidad.npy"), ndi.gaussian_filter(tinta, 6.0).astype(np.float16))
    del tinta
    piel = np.lib.format.open_memmap(os.path.join(D, f"piel_{a.ancho}.npy"), mode="w+", dtype=np.uint8,
                                     shape=(alto, a.ancho, 3))
    T = 1024
    for j0 in range(0, alto, T):
        j1 = min(alto, j0 + T)
        for i0 in range(0, a.ancho, T):
            i1 = min(a.ancho, i0 + T)
            piel[j0:j1, i0:i1] = trozo(papel, a_s, hi, lo, esc, j0, j1, i0, i1,
                                       grano_fino((j1 - j0, i1 - i0), 1000 * (j0 // T) + i0 // T))
        print(f"  fila {j1}/{alto}", flush=True)
    piel.flush()
    json.dump({"ancho": a.ancho, "alto": alto, "escala": esc, "tinta_rgb": [float(v) for v in TINTA],
               "escaneo": os.path.basename(a.escaneo)}, open(os.path.join(D, f"piel_{a.ancho}.json"), "w"))
    print("listo:", os.path.join(D, f"piel_{a.ancho}.npy"))


if __name__ == "__main__":
    main()
