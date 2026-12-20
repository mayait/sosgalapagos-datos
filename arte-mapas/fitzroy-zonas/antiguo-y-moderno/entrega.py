# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Pósters de zonas de FitzRoy · paso 4: recortes al 100 % del máster, hoja de contacto y comprobación.

Comprueba cada máster: tamaño en píxeles, 300 ppp, perfil sRGB, JPEG sin submuestreo y PDF con la página exacta
(que envuelve el JPEG o, si lleva los textos en vectorial, una imagen del mismo tamaño).

Uso:  python -I entrega.py DIR
"""
import glob
import os
import re
import sys

from PIL import Image

Image.MAX_IMAGE_PIXELS = None
# Esquina superior izquierda de cada recorte de 1500 × 1000 px, en fracción del máster A1.
RECORTES = {
    "v1": {"tinta-sobre-relieve": (.235, .735), "color-y-sombra": (.22, .20), "rotulos-y-cotas": (.63, .25)},
    "v2": {"tinta-sobre-relieve": (.62, .205), "color-y-sombra": (.70, .255), "rotulos-y-cotas": (.50, .145)},
    "v3": {"tinta-sobre-relieve": (.56, .40), "color-y-sombra": (.15, .12), "rotulos-y-cotas": (.38, .33)},
    "v4": {"tinta-sobre-relieve": (.40, .30), "color-y-sombra": (.25, .07), "rotulos-y-cotas": (.11, .18)},
    "v5": {"tinta-sobre-relieve": (.46, .57), "color-y-sombra": (.43, .70), "rotulos-y-cotas": (.14, .37)},
}


def main():
    d = sys.argv[1]
    os.makedirs(os.path.join(d, "recortes"), exist_ok=True)
    vistas = []
    for f in sorted(glob.glob(os.path.join(d, "master", "v*_A1_300ppp.tif"))):
        base = os.path.basename(f)[:-len("_A1_300ppp.tif")]
        im = Image.open(f)
        for n, (x, y) in RECORTES[base[:2]].items():
            i, j = min(round(x * im.width), im.width - 1500), min(round(y * im.height), im.height - 1000)
            im.crop((i, j, i + 1500, j + 1000)).save(os.path.join(d, "recortes", f"{base}_{n}.png"), icc_profile=im.info["icc_profile"])
        vistas.append(Image.open(os.path.join(d, base + ".png")).convert("RGB"))
    for f in sorted(glob.glob(os.path.join(d, "master", "*.tif"))):
        t, j = Image.open(f), Image.open(f[:-4] + ".jpg")
        pdf = open(f[:-len("_300ppp.tif")] + ".pdf", "rb").read()
        mb = [float(v) for v in re.search(rb"MediaBox\s*\[\s*0 0 ([\d.]+) ([\d.]+)", pdf).groups()]
        assert t.size == j.size and t.mode == "RGB" and round(float(t.info["dpi"][0])) == 300 and j.info["dpi"][0] == 300
        assert t.info.get("icc_profile") and j.info.get("icc_profile") and all(c[1:3] == (1, 1) for c in j.layer)
        if b"/Font" in pdf:          # PDF con los textos en vectorial: la imagen es la lámina sin ellos, del mismo tamaño
            assert re.search(rb"/Width %d\b" % t.size[0], pdf) and re.search(rb"/Height %d\b" % t.size[1], pdf) and b"/ICCBased" in pdf
            tipo = "imagen + texto vectorial"
        else:
            assert open(f[:-4] + ".jpg", "rb").read() in pdf
            tipo = "imagen"
        print(os.path.basename(f), t.size, [round(v / 72 * 25.4, 1) for v in mb], "mm,", tipo + ": bien")
    # hoja de contacto: los verticales en una fila y el horizontal debajo, sobre gris cálido claro
    v = [i for i in vistas if i.height > i.width]
    h = [i for i in vistas if i.height <= i.width]
    g, W = 50, 2000
    a = (W - g * 3) // 2
    filas, fila = [], []
    for im in v:
        fila.append(im.resize((a, round(a * im.height / im.width)), Image.LANCZOS))
        if len(fila) == 2:
            filas.append(fila)
            fila = []
    if fila:
        filas.append(fila)
    for im in h:
        filas.append([im.resize((W - 2 * g, round((W - 2 * g) * im.height / im.width)), Image.LANCZOS)])
    H = g + sum(max(i.height for i in f) + g for f in filas)
    s, y = Image.new("RGB", (W, H), (205, 201, 194)), g
    for f in filas:
        x = (W - sum(i.width for i in f) - g * (len(f) - 1)) // 2
        for i in f:
            s.paste(i, (x, y))
            x += i.width + g
        y += f[0].height + g
    s.save(os.path.join(d, "hoja-de-contacto.png"))


if __name__ == "__main__":
    main()
