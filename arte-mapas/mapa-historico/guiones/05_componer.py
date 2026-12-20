# Art Galápagos · mapas históricos con relieve
# Autoría: Julián Maya · Apache 2.0 (ver LEEME.md)
"""Funde la pasada de luz de Blender con la carta antigua y añade el pie de Art Galápagos.

La luz se normaliza con el valor del mar plano (= 1). Donde es menor que 1 (laderas en sombra,
sombras proyectadas) la carta se oscurece por multiplicación; donde es mayor (laderas al sol) se
aclara hacia el papel. El marco y los márgenes no tienen relieve, así que quedan intactos.

Uso: python -I 05_componer.py <carta.png> <luz.png> <salida.png> [opciones clave=valor]
  sombra=1.0     fuerza de las sombras        luz=0.6   fuerza de las luces
  recorte=x0,y0,x1,y1  (píxeles de la carta)  lado=2000 lado largo de la salida
  pie="texto de la fuente"                     fuentes=<carpeta con Jost y Cormorant>
"""
import sys, os
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

Image.MAX_IMAGE_PIXELS = None
carta_p, luz_p, out_p = sys.argv[1:4]
op = dict(a.split("=", 1) for a in sys.argv[4:])
k_s = float(op.get("sombra", 1.0))
k_l = float(op.get("luz", 0.6))
lado = int(op.get("lado", 2000))
fuentes = Path(op.get("fuentes", os.environ.get("FUENTES", "")))

carta = np.asarray(Image.open(carta_p).convert("RGB"), np.float32) / 255
L = np.asarray(Image.open(luz_p), np.float32)
L = L / np.median(L)  # el mar plano domina la imagen: su valor es la luz de referencia
sh = np.clip(L, 0, 1) ** k_s
hi = np.clip(L - 1, 0, None) * k_l
# Sombras algo cálidas (como la tinta sepia del papel), luces hacia el papel claro
tinte = np.array([1.0, 0.97, 0.93], np.float32)
mult = sh[..., None] * (tinte + (1 - tinte) * sh[..., None])
papel = np.array([0.97, 0.93, 0.84], np.float32)
res = carta * mult
res = res + (papel - res) * np.clip(hi, 0, 1)[..., None]
img = Image.fromarray((np.clip(res, 0, 1) * 255).astype(np.uint8))

if "recorte" in op:
    img = img.crop(tuple(int(v) for v in op["recorte"].split(",")))
img.thumbnail((lado, lado), Image.LANCZOS)

# Pie fuera de la hoja: banda de papel neutro con la marca discreta y la fuente
W, H = img.size
m = int(W * 0.035)
pie_h = int(W * 0.05)
fondo = (236, 232, 224)
lienzo = Image.new("RGB", (W + 2 * m, H + m + pie_h), fondo)
# sombra suave de la hoja sobre el fondo
s = Image.new("L", lienzo.size, 0)
ImageDraw.Draw(s).rectangle([m + 6, m + 8, m + W + 6, m + H + 8], fill=110)
s = s.filter(ImageFilter.GaussianBlur(10))
lienzo.paste(Image.new("RGB", lienzo.size, (150, 140, 128)), (0, 0), s)
lienzo.paste(img, (m, m))


def fuente(nombre, tam):
    for p in [fuentes / nombre]:
        if p.exists():
            return ImageFont.truetype(str(p), tam)
    return ImageFont.load_default(size=tam)


d = ImageDraw.Draw(lienzo)
f1 = fuente("Jost-500-Medium.ttf", int(pie_h * 0.26))
f2 = fuente("CormorantGaramond-Regular.ttf", int(pie_h * 0.28))
y = m + H + int(pie_h * 0.30)
marca = "A R T   G A L Á P A G O S"
d.text((m, y), marca, font=f1, fill=(70, 64, 56))
texto = op.get("pie", "")
if texto:
    tw = d.textlength(texto, font=f2)
    d.text((m + W - tw, y - int(pie_h * 0.02)), texto, font=f2, fill=(90, 84, 76))
lienzo.save(out_p)
print(out_p, lienzo.size)
