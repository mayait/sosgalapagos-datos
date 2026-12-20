# Art Galápagos · mapas históricos con relieve
# Autoría: Julián Maya · Apache 2.0 (ver LEEME.md)
"""Funde la pasada de luz de Blender con la carta antigua y añade el pie de Art Galápagos.

Receta del banco de relieve de Art Galápagos: mezcla de los pases de sol y cielo, curva de tono
por percentiles de la tierra y sombra sepia rojiza que multiplica la carta; lo que pasa de 1 aclara
hacia el papel. En el mar (plano) solo cuentan las sombras arrojadas. Marco y márgenes quedan
intactos.

Uso: python -I 05_componer.py <carta.png> <prefijo_luz> <salida.png> z=<z.npy> [opciones clave=valor]
  (lee <prefijo_luz>_sol.png y <prefijo_luz>_cielo.png de 04_relieve_blender.py)
  sombra=1.0  sombras arrojadas en el mar   luz=0.6  aclarado de laderas al sol
  cielo_peso=0.45   tono=0.14,0.64,1.04   tinte=0.32,0.19,0.11
  recorte=x0,y0,x1,y1  (píxeles de la carta)  lado=2000 lado largo de la salida
  pie="texto de la fuente"                     fuentes=<carpeta con Jost y Cormorant>
"""
import sys, os
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy import ndimage


def ndi_dilate(m, n):
    return ndimage.binary_dilation(m, iterations=n)


def gauss(a, s):
    return ndimage.gaussian_filter(a, s)

Image.MAX_IMAGE_PIXELS = None
carta_p, luz_p, out_p = sys.argv[1:4]
op = dict(a.split("=", 1) for a in sys.argv[4:])
k_s = float(op.get("sombra", 1.0))
k_l = float(op.get("luz", 0.6))
lado = int(op.get("lado", 2000))
fuentes = Path(op.get("fuentes", os.environ.get("FUENTES", "")))

carta = np.asarray(Image.open(carta_p).convert("RGB"), np.float32) / 255
# Receta del banco de relieve: pases de sol y de cielo, cada uno dividido por su mediana en
# tierra, mezclados 55/45; curva de tono por percentiles de la tierra (5 % -> 0,14, 50 % -> 0,64,
# 95 % -> 1,04) y sombra sepia rojiza t = (0,32 0,19 0,11).
z = np.load(op["z"])
tierra = z > 0.5
sol = np.asarray(Image.open(luz_p + "_sol.png"), np.float32)
cie = np.asarray(Image.open(luz_p + "_cielo.png"), np.float32)
ps = float(op.get("cielo_peso", 0.45))
L = (1 - ps) * sol / np.median(sol[tierra]) + ps * cie / np.median(cie[tierra])
p5, p50, p95 = np.percentile(L[tierra], [5, 50, 95])
o5, o50, o95 = [float(v) for v in op.get("tono", "0.14,0.64,1.04").split(",")]
def tono(x):
    return np.where(x < p50, o5 + (x - p5) * (o50 - o5) / (p50 - p5),
                    o50 + (x - p50) * (o95 - o50) / (p95 - p50))
T_tierra = tono(L)
# En el mar (plano en la carta) solo cuentan las sombras arrojadas: luz relativa al mar libre
mar_libre = ~ndi_dilate(tierra, 25)
T_mar = np.clip(L / np.median(L[mar_libre]), 0, 1)
T_mar = 1 - (1 - T_mar) * k_s
w = np.clip(gauss(tierra.astype(np.float32), 1.5) * 1.6, 0, 1)
T = w * T_tierra + (1 - w) * T_mar
t = np.array([float(v) for v in op.get("tinte", "0.32,0.19,0.11").split(",")], np.float32)
sh = np.clip(T, 0, 1)[..., None]
res = carta * (t + (1 - t) * sh)
papel = np.array([0.97, 0.93, 0.84], np.float32)
res = res + (papel - res) * np.clip((T - 1) * k_l * 4, 0, 1)[..., None]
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
