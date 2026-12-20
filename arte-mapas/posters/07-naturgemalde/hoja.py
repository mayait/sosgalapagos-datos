# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Hoja de contacto: las tres versiones a la misma escala, 2000 px de ancho."""
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from base import SALIDA, TRABAJO

f = ImageFont.truetype(str(TRABAJO / "fonts/ebg-r.ttf"), 30)
piezas = [("v1-humboldt-coloreado", "1 · Humboldt coloreado, 1100 × 733 mm"), ("v2-corte-en-tinta", "2 · Corte en tinta, 1100 × 733 mm"),
          ("v3-ladera-del-sur", "3 · Ladera del sur, A1 vertical, 594 × 841 mm")]
MM = {0: (1100, 733), 1: (1100, 733), 2: (594, 841)}
M, G, PIE = 60, 60, 60
alto2 = 733 * 2                                    # 1 y 2 apiladas a la izquierda; la 3, a la derecha
k = (2000 - 2 * M - G) / (1100 + 594)
h = round(alto2 * k) + G + 2 * PIE + 2 * M
hoja = Image.new("RGB", (2000, h), (226, 220, 208))
d = ImageDraw.Draw(hoja)
x3 = M + round(1100 * k) + G
pos = [(M, M), (M, M + round(733 * k) + PIE + G), (x3, M + (round(alto2 * k) + G + PIE - round(841 * k)) // 2)]
for i, (n, t) in enumerate(piezas):
    im = Image.open(SALIDA / f"{n}.png").convert("RGB").resize([round(a * k) for a in MM[i]], Image.LANCZOS)
    s = Image.new("L", hoja.size, 0)
    ImageDraw.Draw(s).rectangle([pos[i][0] + 4, pos[i][1] + 8, pos[i][0] + im.width + 4, pos[i][1] + im.height + 8], fill=90)
    hoja.paste((90, 78, 62), (0, 0), s.filter(ImageFilter.GaussianBlur(10)))
    hoja.paste(im, pos[i])
    d.text((pos[i][0] + im.width / 2, pos[i][1] + im.height + 16), t, font=f, fill=(58, 46, 34), anchor="ma")
hoja.save(SALIDA / "hoja-de-contacto.png")
