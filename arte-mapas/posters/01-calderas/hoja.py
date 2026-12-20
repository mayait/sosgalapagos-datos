# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Recortes de 1500 × 1000 px al 100 % del máster y hoja de contacto. Uso: hoja.py <carpeta de entrega>"""
import sys
from pathlib import Path

import tifffile
from PIL import Image, ImageDraw, ImageFont

from componer import ICC
from medir import AQUI

E = Path(sys.argv[1]); (E / "recortes").mkdir(exist_ok=True)
# esquinas en milímetros de la lámina
RECORTES = {
    "v1-hueso-y-sepia_840mm": {"linea-wolf": (368, 278), "color-sierra-negra": (192, 112), "texto-pinta-y-escala": (356, 700)},
    "v2-grabado-de-curvas_840mm": {"linea-wolf": (368, 278), "textura-san-cristobal": (530, 640), "texto-genovesa-y-pie": (176, 690)},
    "v3-dieciseis-volcanes_700mm": {"linea-cerro-azul": (505, 240), "color-fernandina": (505, 85), "texto-crocker-y-pie": (500, 572)},
}
for m, rs in RECORTES.items():
    a = tifffile.imread(next((E / "master").glob(m + "_*.tif")))
    for n, (x, y) in rs.items():
        x, y = round(x / 25.4 * 300), round(y / 25.4 * 300)
        c = a[y:y + 1000, x:x + 1500]
        if c.dtype != "u1":
            c = (c / 257).round().astype("u1")
        assert c.shape == (1000, 1500, 3), (m, n, c.shape)
        Image.fromarray(c).save(E / "recortes" / f"{m.split('-')[0]}-{n}.png", icc_profile=ICC, dpi=(300, 300))

ROT = [("v1-hueso-y-sepia", "v1 · Hueso y sepia", "840 y 594 mm"), ("v2-grabado-de-curvas", "v2 · Solo curvas de nivel", "840 y 594 mm"),
       ("v3-dieciseis-volcanes", "v3 · Dieciséis volcanes", "700 mm")]
W, g = 2000, 44
l = (W - 4 * g) // 3
H = Image.new("RGB", (W, l + 2 * g + 74), (0xD5, 0xCF, 0xC4)); d = ImageDraw.Draw(H)
f = ImageFont.truetype(str(AQUI / "datos/fuentes/CormorantGaramond-SemiBold.ttf"), 32)
f2 = ImageFont.truetype(str(AQUI / "datos/fuentes/CormorantGaramond-Medium.ttf"), 25)
for i, (a, t, s) in enumerate(ROT):
    x = g + i * (l + g)
    H.paste(Image.open(E / f"{a}.png").convert("RGB").resize((l, l), Image.LANCZOS), (x, g))
    d.text((x, g + l + 12), t, font=f, fill=(0x3B, 0x34, 0x2C)); d.text((x, g + l + 48), s, font=f2, fill=(0x6B, 0x61, 0x55))
H.save(E / "hoja-de-contacto.png", icc_profile=ICC)
