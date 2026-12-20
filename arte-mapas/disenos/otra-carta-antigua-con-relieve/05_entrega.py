# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Carta de la Vénus (1842) · paso 5: de cada máster TIFF, el JPEG 4:4:4, la vista de 2000 px y los recortes.

Uso: python -I 05_entrega.py CARPETA_DE_ENTREGA
"""
import sys
import numpy as np, tifffile
from PIL import Image, ImageDraw, ImageFont
import os
Image.MAX_IMAGE_PIXELS = None
E = sys.argv[1]; D = os.environ["DATOS"]
V = {"v1-hoja-entera": ("A0", "v1 · La hoja entera de 1842"), "v2-islas-y-perfiles": ("A1", "v2 · Las islas y sus perfiles"),
     "v3-azul-luz-de-tarde": ("A2", "v3 · Tinta azul, luz de tarde")}
# recortes al 100 %: fracción (x, y) del centro en la página
R = {"v1-hoja-entera": {"tinta": (.795, .592), "relieve": (.365, .545), "texto": (.22, .745)},
     "v2-islas-y-perfiles": {"tinta": (.31, .743), "relieve": (.21, .425), "texto": (.5, .115)},
     "v3-azul-luz-de-tarde": {"tinta": (.755, .60), "relieve": (.30, .42), "texto": (.79, .925)}}
os.makedirs(f"{E}/recortes", exist_ok=True)
vistas = []
for n, (t, rot) in V.items():
    b = f"{E}/master/{n}_{t}_300ppp"
    with tifffile.TiffFile(b + ".tif") as f:
        im = f.asarray(); icc = f.pages[0].tags[34675].value
    im = Image.fromarray(im)
    im.save(b + ".jpg", quality=96, subsampling=0, dpi=(300, 300), icc_profile=icc)
    for k, (x, y) in R[n].items():
        x0 = min(max(0, int(x*im.width) - 750), im.width - 1500); y0 = min(max(0, int(y*im.height) - 500), im.height - 1000)
        c = im.crop((x0, y0, x0+1500, y0+1000)); c.save(f"{E}/recortes/{n}_{k}_100.png", icc_profile=icc)
    k = 2000 / max(im.size)
    v = im.resize((round(im.width*k), round(im.height*k)), Image.LANCZOS, reducing_gap=3); v.save(f"{E}/{n}.png", icc_profile=icc)
    vistas.append((v, rot)); print(n, im.size, flush=True); del im
# hoja de contacto
W, m, alto = 2000, 50, 0
an = [v.width / v.height for v, _ in vistas]; h = int((W - m*(len(an)+1)) / sum(an))
hoja = Image.new("RGB", (W, h + 2*m + 60), (250, 248, 243)); d = ImageDraw.Draw(hoja); ft = ImageFont.truetype(f"{D}/CormorantGaramond-Medium.ttf", 30)
x = m
for v, rot in vistas:
    q = v.resize((int(h * v.width / v.height), h), Image.LANCZOS)
    for s in range(14, 0, -1): d.rectangle((x-s+3, m-s+6, x+q.width+s+3, m+h+s+6), fill=tuple(int(c - 1.6*(14-s)) for c in (249, 247, 242)))
    hoja.paste(q, (x, m)); d.text((x, m + h + 28), rot, font=ft, fill=(60, 52, 46)); x += q.width + m
hoja.save(f"{E}/hoja-de-contacto.png")
