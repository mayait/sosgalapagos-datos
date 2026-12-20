# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Pone la luz de receta_blender.py sobre la piel del mapa (receta del banco de relieve).

  python3 -I componer.py --sol render/isla_sol.png --cielo render/isla_cielo.png \
      --piel piel.png [--tierra mascara.png] --salida isla.png

  piel    RGB del mapa plano (papel, curvas, textos, colores) del mismo encuadre.
  tierra  opcional: PNG blanco en tierra; si no se da, la mediana se toma de todo el cuadro.
Receta: luz = 65 % sol + 35 % cielo (cada pase dividido por su mediana en tierra;
archipiélago: 55/45). Tono por percentiles de la tierra: el 5 % más oscuro va a 0,14,
la mediana a 0,64 y el 95 % a 1,04 (tramos lineales). Así la receta se adapta sola a
cada isla. La sombra se tiñe de rojizo (0,32 0,19 0,11) en vez de gris; lo que pasa
de 1 aclara el papel. Con --tierra, el mar queda claro (0,92) y solo guarda las sombras
arrojadas por la costa.
"""
import argparse

import numpy as np
from PIL import Image

ap = argparse.ArgumentParser()
ap.add_argument("--sol", required=True)
ap.add_argument("--cielo", required=True)
ap.add_argument("--piel", required=True)
ap.add_argument("--tierra")
ap.add_argument("--salida", required=True)
ap.add_argument("--cielo-peso", type=float, default=0.35)
ap.add_argument("--tono", type=float, nargs=3, default=(0.14, 0.64, 1.04))
ap.add_argument("--tinta", type=float, nargs=3, default=(0.32, 0.19, 0.11))
a = ap.parse_args()

sol = np.asarray(Image.open(a.sol), np.float32) / 65535
cie = np.asarray(Image.open(a.cielo), np.float32) / 65535
piel = Image.open(a.piel).convert("RGB").resize(sol.shape[::-1], Image.LANCZOS)
piel = np.asarray(piel, np.float32) / 255
msk = np.ones(sol.shape, bool)
if a.tierra:
    msk = np.asarray(Image.open(a.tierra).convert("L").resize(sol.shape[::-1])) > 127

luz = (1 - a.cielo_peso) * sol / np.median(sol[msk]) + a.cielo_peso * cie / np.median(cie[msk])
p5, p50, p95 = np.percentile(luz[msk], [5, 50, 95])
lo, me, hi = a.tono
s = np.where(luz < p50, me + (luz - p50) * (me - lo) / (p50 - p5), me + (luz - p50) * (hi - me) / (p95 - p50))
s = np.clip(s, 0, 1.06)
if a.tierra:
    mar = ~msk
    s = np.where(msk, s, np.clip(luz / np.median(luz[mar]), 0, 1) * 0.92)
s = s[..., None]
tinta = np.array(a.tinta)
out = piel * (tinta + (1 - tinta) * np.clip(s, 0, 1))
out = out + (1 - out) * np.clip(s - 1, 0, 1) * 1.5
Image.fromarray((np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)).save(a.salida)
