# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Del PDF a los archivos de entrega. Uso: python exportar.py carpeta_de_pdf carpeta_de_entrega [v1 v2 v3]

Por versión: PDF vectorial, TIFF sRGB y JPEG 4:4:4 a 300 ppp, vista de 2000 px y tres recortes al 100 %.
En v1 y v2, además, un TIFF en grises con la tinta sola (sin papel), para imprimir a una tinta.
"""
import os
import shutil
import sys

import numpy as np
from PIL import Image, ImageCms, ImageDraw, ImageFont

import imagen

Image.MAX_IMAGE_PIXELS = None
PIEZAS = {
    "v1": ("v1-archipielago", "hachuras-archipielago", "A0"),
    "v2": ("v2-isabela-fernandina", "hachuras-isabela-fernandina", "A1"),
    "v3": ("v3-dos-tintas", "hachuras-dos-tintas", "A1"),
}
# centro de cada recorte, en mm de página
RECORTES = {
    "v1": dict(linea=(240, 411), textura=(318, 355), texto=(140, 752)),
    "v2": dict(linea=(131, 394), textura=(345, 415), texto=(117, 780)),
    "v3": dict(linea=(290, 408), textura=(350, 300), texto=(146, 172)),
}
NOMBRES = {"v1": "v1 · Archipiélago · A0", "v2": "v2 · Isabela y Fernandina · A1", "v3": "v3 · Dos tintas · A1"}
LETRA = os.path.join(os.environ.get("HACHURAS_FUENTES", "/tmp/hach/font"), "OldStandard-Regular.ttf")
SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def una(v, pdfs, sal):
    vista, pieza, tam = PIEZAS[v]
    m = os.path.join(sal, "master")
    os.makedirs(m, exist_ok=True)
    os.makedirs(os.path.join(sal, "recortes"), exist_ok=True)
    shutil.copy(os.path.join(pdfs, v + ".pdf"), os.path.join(m, f"{pieza}_{tam}.pdf"))
    a = imagen.pagina(os.path.join(pdfs, v + ".pdf"), 300)
    im = Image.fromarray(a)
    k = dict(dpi=(300, 300), icc_profile=SRGB)
    base = os.path.join(m, f"{pieza}_{tam}_300ppp")
    im.save(base + ".tif", compression="tiff_adobe_deflate", **k)
    im = Image.open(base + ".tif")
    im.load()
    im.save(base + ".jpg", quality=96, subsampling=0, progressive=False, **k)
    if v != "v3":
        p, t = a[5, 5, 1].astype(np.float32), a[:, :, 1].min().astype(np.float32)
        g = np.empty(a.shape[:2], np.uint8)
        for f in range(0, len(a), 1000):
            g[f:f + 1000] = np.clip((a[f:f + 1000, :, 1] - t) / (p - t) * 255 + .5, 0, 255)
        g = Image.fromarray(g)
        g.save(base + "_tinta-sola-grises.tif", compression="tiff_adobe_deflate", dpi=(300, 300))
        g.save(base + "_tinta-sola-grises.jpg", quality=96, progressive=False, dpi=(300, 300))
    r = 2000 / max(im.size)
    # Lanczos directo desde el TIFF: promedia los trazos y no deja muaré
    im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS).save(
        os.path.join(sal, vista + ".png"), icc_profile=SRGB)
    for n, (x, y) in RECORTES[v].items():
        x, y = round(x / 25.4 * 300) - 750, round(y / 25.4 * 300) - 500
        im.crop((x, y, x + 1500, y + 1000)).save(os.path.join(sal, "recortes", f"{v}-{n}.png"), **k)
    print(v, im.size, flush=True)


def hoja(sal):
    """Las tres láminas a la misma altura, sobre un gris claro."""
    hueco = 50
    vs = [Image.open(os.path.join(sal, PIEZAS[v][0] + ".png")).convert("RGB") for v in PIEZAS]
    an = [i.width / i.height for i in vs]
    alto = int((2000 - hueco * 4) / sum(an))
    h = Image.new("RGB", (2000, alto + 150), "#D9D5CC")
    d, f, x = ImageDraw.Draw(h), ImageFont.truetype(LETRA, 24), hueco
    for i, v in zip(vs, PIEZAS):
        w = int(alto * i.width / i.height)
        h.paste(i.resize((w, alto), Image.LANCZOS), (x, hueco))
        d.text((x, hueco + alto + 20), NOMBRES[v], font=f, fill="#1E1A17")
        x += w + hueco
    h.save(os.path.join(sal, "hoja-de-contacto.png"), icc_profile=SRGB)


if __name__ == "__main__":
    for v in sys.argv[3:] or PIEZAS:
        una(v, sys.argv[1], sys.argv[2])
    hoja(sys.argv[2])
