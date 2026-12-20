# Art Galápagos · mapas históricos con relieve
# Autoría: Julián Maya · Apache 2.0 (ver LEEME.md)
"""Hoja de contacto: las versiones lado a lado, a la misma altura, con su rótulo.
Uso: python -I 06_hoja_contacto.py <salida.png> <fuentes> <img1> <rótulo1> [<img2> <rótulo2> ...]
"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

out, fdir = sys.argv[1], Path(sys.argv[2])
pares = list(zip(sys.argv[3::2], sys.argv[4::2]))
alto = 320
ims = []
for p, r in pares:
    im = Image.open(p).convert("RGB")
    ims.append((im.resize((round(im.width * alto / im.height), alto), Image.LANCZOS), r))
m, rot = 18, 40
W = sum(i.width for i, _ in ims) + m * (len(ims) + 1)
hoja = Image.new("RGB", (W, alto + 2 * m + rot), (246, 243, 236))
d = ImageDraw.Draw(hoja)
f = ImageFont.truetype(str(fdir / "Jost-400-Book.ttf"), 15)
x = m
for im, r in ims:
    hoja.paste(im, (x, m))
    d.text((x, m + alto + 10), r, font=f, fill=(60, 55, 48))
    x += im.width + m
hoja.save(out)
print(out, hoja.size)
