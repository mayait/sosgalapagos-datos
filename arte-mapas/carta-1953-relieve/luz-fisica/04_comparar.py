# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Carta de 1953, luz física · hojas de comparación de tres columnas, todas al 100 % de un A0.

Uso: python -I 04_comparar.py anterior.png nueva.png fitzroy.png salida.png
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

AQUI = os.path.dirname(os.path.abspath(__file__))
D = os.environ.get("DATOS_1953", os.path.join(AQUI, "..", "..", "..", "geodatos", "descargas", "carta-1953"))
f = ImageFont.truetype(os.path.join(D, "fuentes", "CormorantGaramond-SemiBold.ttf"), 44)
rotulos = ["1953 · vista previa anterior", "1953 · luz física (esta versión)", "FitzRoy 1841 · la que le gusta a Julián"]
hoja = Image.new("RGB", (1500 * 3 + 40, 1080), (244, 242, 236))
d = ImageDraw.Draw(hoja)
for i, (ruta, r) in enumerate(zip(sys.argv[1:4], rotulos)):
    hoja.paste(Image.open(ruta).convert("RGB").crop((0, 0, 1500, 1000)), (i * 1520, 80))
    d.text((i * 1520 + 16, 54), r, font=f, fill=(40, 36, 32), anchor="ls")
hoja.save(sys.argv[4])
