# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""FitzRoy por zonas · color de época: las cinco vistas en una hoja de 2000 px de ancho.

  python hoja_de_contacto.py CARPETA_DE_ENTREGA
"""
import glob
import os
import sys

from PIL import Image, ImageCms

D = sys.argv[1]
W, M, G = 2000, 60, 40
v = [Image.open(sorted(glob.glob(os.path.join(D, f"v{k}-*.png")))[0]).convert("RGB") for k in range(1, 6)]


def fila(ims, y, o=None):
    """Las láminas de una fila, todas a la misma altura y al ancho de la hoja."""
    h = (W - 2 * M - G * (len(ims) - 1)) / sum(i.width / i.height for i in ims)
    x = M
    for i in ims:
        a = round(h * i.width / i.height)
        if o:
            o.paste(i.resize((a, round(h)), Image.LANCZOS), (x, round(y)))
        x += a + G
    return y + h + G


filas = [[v[0], v[2], v[3]], [v[1], v[4]]]
alto = fila(filas[1], fila(filas[0], M)) - G + M
hoja = Image.new("RGB", (W, round(alto)), (92, 88, 82))
fila(filas[1], fila(filas[0], M, hoja), hoja)
hoja.save(os.path.join(D, "hoja-de-contacto.png"), icc_profile=ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
print(hoja.size)
