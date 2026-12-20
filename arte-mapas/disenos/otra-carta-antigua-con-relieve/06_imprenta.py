# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Carta de la Vénus (1842) · paso 6: de cada TIFF de 8 bits, su JPEG de imprenta y su PDF a página exacta.

  JPEG  calidad 96, 4:4:4, línea base, sRGB incrustado y 300 ppp escritos; sale del TIFF del mismo tamaño.
  PDF   una página del tamaño A exacto en milímetros que envuelve ese mismo JPEG sin recomprimirlo
        (DCTDecode), con el perfil sRGB como espacio de color (ICCBased). En RGB: la imprenta convierte.

Uso: python -I 06_imprenta.py master/v1-hoja-entera_A1_300ppp.tif [más TIFF…]
Escribe junto a cada TIFF el .jpg del mismo nombre y <versión>_<tamaño>.pdf.
"""
import os, re, sys, zlib
import tifffile
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
MM = {"A0": (841, 1189), "A1": (594, 841), "A2": (420, 594), "A3": (297, 420)}


def pdf(jpg, ancho, alto, mm, icc, salida):
    """PDF de una página: mm (ancho, alto) en milímetros; la imagen la llena entera."""
    pw, ph = (round(v / 25.4 * 72, 3) for v in mm)
    dib = f"q {pw} 0 0 {ph} 0 0 cm /Im0 Do Q".encode()
    ic = zlib.compress(icc, 9)
    obj = [b"<< /Type /Catalog /Pages 2 0 R >>",
           b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
           (f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {pw} {ph}] /TrimBox [0 0 {pw} {ph}] "
            f"/Resources << /XObject << /Im0 4 0 R >> >> /Contents 5 0 R >>").encode(),
           (f"<< /Type /XObject /Subtype /Image /Width {ancho} /Height {alto} /ColorSpace 6 0 R "
            f"/BitsPerComponent 8 /Filter /DCTDecode /Length {len(jpg)} >>\nstream\n").encode() + jpg + b"\nendstream",
           f"<< /Length {len(dib)} >>\nstream\n".encode() + dib + b"\nendstream",
           f"[/ICCBased 7 0 R]".encode(),
           f"<< /N 3 /Alternate /DeviceRGB /Filter /FlateDecode /Length {len(ic)} >>\nstream\n".encode() + ic + b"\nendstream"]
    with open(salida, "wb") as f:
        f.write(b"%PDF-1.6\n%\xe2\xe3\xcf\xd3\n"); pos = []
        for i, o in enumerate(obj, 1):
            pos.append(f.tell()); f.write(f"{i} 0 obj\n".encode() + o + b"\nendobj\n")
        x = f.tell(); f.write(f"xref\n0 {len(obj)+1}\n0000000000 65535 f \n".encode())
        f.write(b"".join(f"{p:010d} 00000 n \n".encode() for p in pos))
        f.write(f"trailer\n<< /Size {len(obj)+1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n".encode())


for t in sys.argv[1:]:
    m = re.match(r"(.+)_(A[0-3])_300ppp\.tif$", os.path.basename(t)); assert m, t
    v, tam = m.groups(); d = os.path.dirname(t) or "."
    with tifffile.TiffFile(t) as f:
        im = f.asarray(); icc = f.pages[0].tags[34675].value
    assert im.dtype.name == "uint8", "el JPEG sale del TIFF de 8 bits"
    alto, ancho = im.shape[:2]
    mm = MM[tam] if alto >= ancho else MM[tam][::-1]
    assert abs(ancho / (mm[0] / 25.4) - 300) < 1 and abs(alto / (mm[1] / 25.4) - 300) < 1, (t, ancho, alto)
    j = t[:-4] + ".jpg"
    Image.fromarray(im).save(j, quality=96, subsampling=0, optimize=True, progressive=False, dpi=(300, 300), icc_profile=icc)
    del im
    pdf(open(j, "rb").read(), ancho, alto, mm, icc, f"{d}/{v}_{tam}.pdf")
    print(v, tam, f"{ancho}×{alto}", f"{mm[0]}×{mm[1]} mm", flush=True)
