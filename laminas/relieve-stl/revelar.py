# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Relieve en STL · revela la foto: luz lineal (.npy) → TIFF de 16 bits y JPEG de calidad 96 sin submuestreo.

  python revelar.py foto.npy SALIDA/vista-relieve_x
"""
import sys

import numpy as np
import tifffile
from PIL import Image, ImageCms

a = np.load(sys.argv[1], mmap_mode="r")
blanco = float(np.percentile(np.asarray(a[::7, ::7], np.float32), 99.7))
icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
azar = np.random.default_rng(1841)
s16 = np.empty(a.shape, np.uint16)
for j in range(0, a.shape[0], 512):
    x = np.clip(np.asarray(a[j:j + 512], np.float32) / blanco * .90, 0, None)
    x = np.where(x > .75, .75 + .25 * np.tanh((x - .75) / .25), x)              # hombro suave: el yeso nunca se quema
    y = np.where(x <= .0031308, 12.92 * x, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - .055)
    s16[j:j + 512] = np.clip(y * 65535 + .5, 0, 65535)
tifffile.imwrite(sys.argv[2] + ".tif", s16, photometric="rgb", compression="zlib", predictor=True, iccprofile=icc, resolution=(300, 300), resolutionunit="INCH")
s8 = np.clip(s16 / 257.0 + azar.uniform(0, 1, s16.shape[:2] + (1,)), 0, 255).astype(np.uint8)    # tramado: sin bandas en el fondo
Image.fromarray(s8).save(sys.argv[2] + ".jpg", quality=96, subsampling=0, icc_profile=icc, dpi=(300, 300))
print("listo:", sys.argv[2], a.shape)
