# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Hoja antigua con relieve · paso 5: boceto de la carta repartida en varios cuadros.

Solo es una vista de cómo quedaría en la pared: parte la vista de 2000 px de una lámina de la
serie A en una cuadrícula de cuadros iguales (2 × 2 cuadros A2 suman un A0) con su marco y su
separación. No genera archivos de impresión.

Uso:  geodatos/.venv/bin/python -I arte-mapas/hoja-antigua-relieve/05_propuesta_cuadros.py VISTA.jpg SALIDA.jpg \
          [--filas 2] [--columnas 2] [--cuadro A2] [--separacion-mm 40]
"""
import argparse

from PIL import Image, ImageDraw, ImageFilter

PARED = (226, 222, 214)
MARCO = (58, 48, 40)
A_MM = {"A1": (594, 841), "A2": (420, 594), "A3": (297, 420)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("vista")
    ap.add_argument("salida")
    ap.add_argument("--filas", type=int, default=2)
    ap.add_argument("--columnas", type=int, default=2)
    ap.add_argument("--cuadro", default="A2", choices=sorted(A_MM))
    ap.add_argument("--separacion-mm", type=float, default=40.0)
    a = ap.parse_args()
    lam = Image.open(a.vista).convert("RGB")
    cw, ch = A_MM[a.cuadro]
    sep, marco, aire = a.separacion_mm, 12.0, 260.0          # mm: entre cuadros, ancho del marco, pared alrededor
    total_w = a.columnas * (cw + 2 * marco) + (a.columnas - 1) * sep + 2 * aire
    total_h = a.filas * (ch + 2 * marco) + (a.filas - 1) * sep + 2 * aire
    k = 2000 / max(total_w, total_h)                         # px por mm
    pared = Image.new("RGB", (round(total_w * k), round(total_h * k)), PARED)
    sombra = Image.new("L", pared.size, 0)
    ds = ImageDraw.Draw(sombra)
    cajas = []
    for f in range(a.filas):
        for c in range(a.columnas):
            x = aire + c * (cw + 2 * marco + sep)
            y = aire + f * (ch + 2 * marco + sep)
            cajas.append((f, c, x, y))
            ds.rectangle([(x + 6) * k, (y + 9) * k, (x + cw + 2 * marco + 6) * k, (y + ch + 2 * marco + 9) * k], fill=110)
    pared.paste(Image.new("RGB", pared.size, (120, 110, 100)), (0, 0), sombra.filter(ImageFilter.GaussianBlur(9 * k)))
    d = ImageDraw.Draw(pared)
    for f, c, x, y in cajas:
        d.rectangle([x * k, y * k, (x + cw + 2 * marco) * k, (y + ch + 2 * marco) * k], fill=MARCO)
        trozo = lam.crop((round(c * lam.width / a.columnas), round(f * lam.height / a.filas),
                          round((c + 1) * lam.width / a.columnas), round((f + 1) * lam.height / a.filas)))
        pared.paste(trozo.resize((round(cw * k), round(ch * k)), Image.LANCZOS), (round((x + marco) * k), round((y + marco) * k)))
    pared.save(a.salida, quality=92)
    print("listo:", a.salida, pared.size)


if __name__ == "__main__":
    main()
