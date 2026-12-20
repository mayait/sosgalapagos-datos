# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: ver LICENSE y NOTICE en la raíz del repositorio.
"""Hoja de contacto de 2000 px con las tres láminas.   python 07_hoja.py <carpeta de entregas>"""
import sys
from PIL import Image, ImageFilter
s = sys.argv[1]
im = [Image.open(f"{s}/{n}.png").convert("RGB") for n in ("v1-isla-collage", "v2-carta-1908", "v3-friso")]
m, alto = 40, 0
# las dos verticales lado a lado, el friso debajo a todo lo ancho
w = (2000 - 3 * m) // 2
p = [im[0].resize((w, w * im[0].height // im[0].width), Image.LANCZOS), im[1].resize((w, w * im[1].height // im[1].width), Image.LANCZOS),
     im[2].resize((2000 - 2 * m, (2000 - 2 * m) * im[2].height // im[2].width), Image.LANCZOS)]
h = Image.new("RGB", (2000, 3 * m + p[0].height + p[2].height), (196, 190, 180))
for q, (x, y) in zip(p, ((m, m), (2 * m + w, m), (m, 2 * m + p[0].height))):
    z = Image.new("L", h.size, 0); z.paste(120, (x + 4, y + 8, x + q.width + 4, y + q.height + 8))
    h.paste((90, 82, 72), mask=z.filter(ImageFilter.GaussianBlur(9))); h.paste(q, (x, y))
h.save(f"{s}/hoja-de-contacto.png")
