# Art Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE del repositorio): puede reutilizarse dando crédito.
"""Hoja de contacto: todas las versiones lado a lado y rotuladas.  Uso: python -I guiones/contactos.py"""
import pathlib

from PIL import Image, ImageDraw, ImageFont

SAL = pathlib.Path(__file__).resolve().parents[1] / "salida"
VERS = [("v1-archipielago-litografia.png", "v1 · Archipiélago · litografía"),
        ("v2-isabela-fernandina-litografia.png", "v2 · Isabela y Fernandina · litografía"),
        ("v3-isabela-fernandina-atrevida.png", "v3 · Isabela y Fernandina · atrevida"),
        ("v4-archipielago-atrevida.png", "v4 · Archipiélago · atrevida")]
ALTO, M = 1000, 50
ims = [Image.open(SAL / f) for f, _ in VERS]
ims = [im.resize((round(im.width * ALTO / im.height), ALTO), Image.LANCZOS) for im in ims]
W = sum(im.width for im in ims) + M * (len(ims) + 1)
hoja = Image.new("RGB", (W, ALTO + 3 * M), (40, 36, 34))
f = ImageFont.truetype("/System/Library/Fonts/Supplemental/GillSans.ttc", 34)
x = M
dr = ImageDraw.Draw(hoja)
for im, (_, txt) in zip(ims, VERS):
    hoja.paste(im, (x, M))
    dr.text((x, ALTO + M + 24), txt, font=f, fill=(235, 226, 205))
    x += im.width + M
hoja = hoja.resize((3000, round(hoja.height * 3000 / hoja.width)), Image.LANCZOS)
hoja.save(SAL / "hoja-de-contacto.png", optimize=True)
print("escrito", SAL / "hoja-de-contacto.png", hoja.size)
