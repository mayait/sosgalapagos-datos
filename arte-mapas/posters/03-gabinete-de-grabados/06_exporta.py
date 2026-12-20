# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: ver LICENSE y NOTICE en la raíz del repositorio.
"""Saca los másteres de una lámina: TIFF, JPEG (desde el TIFF) y PDF por tamaño, la vista de 2000 px y los recortes.

    python 06_exporta.py v1|v2|v3 <carpeta de entregas>

Se compone una sola vez al tamaño mayor, a 300 ppp. Los tamaños menores son reducciones de ese máster.
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cv2, img2pdf, numpy as np, tifffile
from PIL import Image, ImageCms
import lamina

MM = {"A0": (841, 1189), "A1": (594, 841), "A2": (420, 594), "A3": (297, 420)}
PIEZA = {"v1": ("v1-isla-collage", ["A0", "A1", "A2"], False), "v2": ("v2-carta-1908", ["A0", "A1", "A2"], False),
         "v3": ("v3-friso", ["A1", "A2", "A3"], True)}
RECORTES = {                                                 # centro en mm: línea, color, letra pequeña
    "v1": {"linea": (600, 795), "color": (245, 225), "letra": (115, 1158)},
    "v2": {"linea": (222, 620), "color": (262, 330), "letra": (115, 1158)},
    "v3": {"linea": (185, 225), "color": (425, 330), "letra": (115, 561)}}
PPP = 300

v, sal = sys.argv[1:3]
nombre, tams, apaisado = PIEZA[v]
os.makedirs(f"{sal}/master", exist_ok=True); os.makedirs(f"{sal}/recortes", exist_ok=True)
icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
L = getattr(lamina, v)(PPP)
a = L.a
print(nombre, a.shape, {k: round(q) for k, q in sorted(L.ppp_fig.items(), key=lambda t: t[1])}, flush=True)
for t in tams:
    w, h = MM[t][::-1] if apaisado else MM[t]
    W, H = round(w / 25.4 * PPP), round(h / 25.4 * PPP)
    q = a if (H, W) == a.shape[:2] else cv2.resize(a, (W, H), interpolation=cv2.INTER_AREA)
    b = f"{sal}/master/{nombre}_{t}"
    tifffile.imwrite(f"{b}_{PPP}ppp.tif", q, photometric="rgb", compression="deflate", predictor=True, rowsperstrip=256,
                     resolution=(PPP, PPP), resolutionunit="INCH", iccprofile=icc, metadata=None)
    z = Image.fromarray(tifffile.imread(f"{b}_{PPP}ppp.tif"))
    z.save(f"{b}_{PPP}ppp.jpg", quality=95, subsampling=0, dpi=(PPP, PPP), icc_profile=icc, progressive=False)
    with open(f"{b}.pdf", "wb") as f:
        f.write(img2pdf.convert(f"{b}_{PPP}ppp.jpg", layout_fun=img2pdf.get_layout_fun((img2pdf.mm_to_pt(w), img2pdf.mm_to_pt(h)))))
    print(t, W, H, flush=True)
for k, (x, y) in RECORTES[v].items():
    x0 = int(np.clip(x * L.e - 750, 0, L.w - 1500)); y0 = int(np.clip(y * L.e - 500, 0, L.h - 1000))
    Image.fromarray(a[y0:y0 + 1000, x0:x0 + 1500]).save(f"{sal}/recortes/{nombre}_{k}.png", dpi=(PPP, PPP))
k = 2000 / max(a.shape)
Image.fromarray(a).resize((round(a.shape[1] * k), round(a.shape[0] * k)), Image.LANCZOS).save(f"{sal}/{nombre}.png")
