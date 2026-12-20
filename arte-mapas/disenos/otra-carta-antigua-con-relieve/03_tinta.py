# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Carta de la Vénus (1842) · paso 3: separar la tinta del papel.

Guarda en $DATOS: tinta.npy (luminancia del escaneo dividida por la del papel que hay debajo: 1 = papel
limpio, con su grano real), papel8.npy (color del papel a 1/8: manchas y pliegues) y hoja8.npy (dónde hay
hoja). No se redibuja nada. Se tapan con papel vecino los sellos y números que puso la biblioteca.
"""
import os
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
D = os.environ["DATOS"]
im = np.asarray(Image.open(f"{D}/fuentes/venus/plano.tif"))
H, W = im.shape[0] // 8 * 8, im.shape[1] // 8 * 8
im = im[:H, :W]
b = np.empty((H//8, W//8, 3), np.float32)
for i in range(0, H//8, 64):
    t = im[i*8:(i+64)*8]
    b[i:i+64] = np.percentile(t.reshape(-1, 8, W//8, 8, 3).transpose(0, 2, 1, 3, 4).reshape(t.shape[0]//8, W//8, 64, 3), 56, axis=2)
hoja = ndi.binary_erosion(ndi.binary_fill_holes(ndi.binary_opening(b[..., 2] < 224, iterations=3)), iterations=6)
L = b.mean(2)
alto = ndi.percentile_filter(L, 70, size=41)
rojo = ndi.gaussian_filter(b[..., 0] - b[..., 1], 1) > 22
bien = hoja & (L > alto - 5) & ~rojo
bien = ndi.binary_erosion(bien)
num, den = np.zeros_like(b), np.zeros(L.shape, np.float32)
for s, k in ((2.5, 1.), (8, 1e-2), (30, 1e-4), (120, 1e-7)):
    num += k * np.stack([ndi.gaussian_filter(b[..., c] * bien, s) for c in range(3)], -1)
    den += k * ndi.gaussian_filter(bien.astype(np.float32), s)
pap = num / np.maximum(den, 1e-20)[..., None]
np.save(f"{D}/papel8.npy", pap.astype(np.float16)); np.save(f"{D}/hoja8.npy", hoja)

lin = lambda v: np.where(v <= 10.31, v / 3294.6, ((v / 255 + .055) / 1.055) ** 2.4)
tab = lin(np.arange(256)).astype(np.float32)
r = np.lib.format.open_memmap(f"{D}/tinta.npy", "w+", np.float16, (H, W))
coef = np.array([.25, .6, .15], np.float32)
for y in range(0, H, 512):
    n = min(512, H - y)
    yy, xx = np.meshgrid((np.arange(y, y+n) + .5) / 8 - .5, (np.arange(W) + .5) / 8 - .5, indexing="ij")
    p = sum(coef[c] * lin(ndi.map_coordinates(pap[..., c], [yy, xx], order=1, mode="nearest")) for c in range(3))
    r[y:y+n] = np.clip(tab[im[y:y+n]] @ coef / p, 0, 1.4)
# Marcas de la biblioteca: (x, y, radio o caja) ← trozo de papel limpio desplazado (dx, dy)
def tapa(x0, y0, x1, y1, dx, dy):
    d = np.array(r[y0+dy:y1+dy, x0+dx:x1+dx]); e = 14
    f = np.minimum.outer(np.minimum(np.arange(y1-y0), np.arange(y1-y0)[::-1]), np.full(x1-x0, 1e9))
    g = np.minimum(f, np.minimum(np.arange(x1-x0), np.arange(x1-x0)[::-1])[None]); g = np.clip(g / e, 0, 1)
    r[y0:y1, x0:x1] = r[y0:y1, x0:x1] * (1-g) + d * g
for q in ((4865, 6212, 5045, 6372, -260, 0), (3955, 10010, 4125, 10190, 260, 0),
          (1390, 11312, 1960, 11500, 700, 0), (8040, 6820, 8480, 7310, 0, 620)):   # sellos, lápiz y número
    tapa(*q)
r.flush()
Image.fromarray(np.clip(np.asarray(r[::4, ::4], np.float32) * 225, 0, 255).astype(np.uint8)).save(f"{D}/ver/tinta.png")
Image.fromarray(np.clip(pap, 0, 255).astype(np.uint8)).save(f"{D}/ver/papel.png")
