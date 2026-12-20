# Art Galápagos · USFQ · SOS Galápagos · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Exportador de formatos de imprenta (TIFF 8 bits, TIFF 16 bits, JPEG q=96 4:4:4 y PDF sin recomprimir).

Cumple FORMATOS.md y las reglas de nombres de arte-mapas/inventario/inventario.py:
  - <version>_<A0|A1|A2|A3>_<dpi>ppp.tif
  - <version>_<A0|A1|A2|A3>_<dpi>ppp_16bits.tif
  - <version>_<A0|A1|A2|A3>_<dpi>ppp.jpg
  - <version>_<A0|A1|A2|A3>.pdf

Todos llevan perfil sRGB incrustado y tamaño físico exacto en milímetros / ppp.
El PDF envuelve los bytes exactos del JPEG 4:4:4 baseline (/DCTDecode) con /ICCBased sRGB
y /MediaBox exacto en puntos tipográficos (1 pt = 1/72 in), sin recomprimir la imagen.
"""
import io
from pathlib import Path
import zlib

import numpy as np
import tifffile
from PIL import Image, ImageCms

Image.MAX_IMAGE_PIXELS = None

SRGB_ICC = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()

ISO_MM = {
    "A0": (841.0, 1189.0),
    "A1": (594.0, 841.0),
    "A2": (420.0, 594.0),
    "A3": (297.0, 420.0),
    "A4": (210.0, 297.0),
}


def escribir_pdf_desde_jpeg(jpg_bytes, w_px, h_px, w_mm, h_mm, ruta_pdf, icc_bytes=SRGB_ICC):
    """Envuelve un JPEG baseline RGB sin recomprimir en un PDF 1.4 con MediaBox exacto en mm e ICC sRGB."""
    w_pt = w_mm / 25.4 * 72.0
    h_pt = h_mm / 25.4 * 72.0

    icc_comp = zlib.compress(icc_bytes, level=6)
    content = f"q\n{w_pt:.4f} 0 0 {h_pt:.4f} 0 0 cm\n/Im0 Do\nQ\n".encode("ascii")

    objs = []
    # 1: Catalog
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    # 2: Pages
    objs.append(b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>")
    # 3: Page
    objs.append(
        f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {w_pt:.4f} {h_pt:.4f}] "
        f"/Resources << /XObject << /Im0 5 0 R >> /ColorSpace << /CS0 4 0 R >> >> "
        f"/Contents 6 0 R >>".encode("ascii")
    )
    # 4: ICCBased ColorSpace (array pointing to stream 7)
    objs.append(b"[/ICCBased 7 0 R]")
    # 5: Image XObject (raw JPEG /DCTDecode, zero recompression)
    img_dict = (
        f"<< /Type /XObject /Subtype /Image /Width {w_px} /Height {h_px} "
        f"/ColorSpace 4 0 R /BitsPerComponent 8 /Filter /DCTDecode /Length {len(jpg_bytes)} >>"
    ).encode("ascii")
    objs.append(img_dict + b"\nstream\n" + jpg_bytes + b"\nendstream")
    # 6: Content stream
    objs.append(
        f"<< /Length {len(content)} >>\nstream\n".encode("ascii") + content + b"endstream"
    )
    # 7: ICC Profile stream
    icc_dict = (
        f"<< /N 3 /Alternate /DeviceRGB /Filter /FlateDecode /Length {len(icc_comp)} >>"
    ).encode("ascii")
    objs.append(icc_dict + b"\nstream\n" + icc_comp + b"\nendstream")

    out = io.BytesIO()
    out.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for i, body in enumerate(objs, 1):
        offsets.append(out.tell())
        out.write(f"{i} 0 obj\n".encode("ascii"))
        out.write(body)
        out.write(b"\nendobj\n")

    xref_pos = out.tell()
    out.write(f"xref\n0 {len(objs) + 1}\n".encode("ascii"))
    out.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        out.write(f"{off:010d} 00000 n \n".encode("ascii"))
    out.write(
        f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    Path(ruta_pdf).write_bytes(out.getvalue())


def guardar_formatos(arr_f32, dir_destino, nombre_version, tam_iso, dpi, guardar_16bits=True, calidad_jpg=96):
    """Guarda TIFF 8 bits, TIFF 16 bits (opcional), JPEG 4:4:4 baseline y PDF de imprenta."""
    dir_destino = Path(dir_destino)
    dir_destino.mkdir(parents=True, exist_ok=True)
    arr_clip = np.clip(arr_f32, 0.0, 1.0)
    h_px, w_px = arr_clip.shape[:2]

    w_mm, h_mm = ISO_MM[tam_iso]
    if w_px > h_px:
        w_mm, h_mm = h_mm, w_mm

    u8 = np.round(arr_clip * 255.0).astype(np.uint8)
    im8 = Image.fromarray(u8, "RGB")

    p_tif = dir_destino / f"{nombre_version}_{tam_iso}_{dpi}ppp.tif"
    im8.save(p_tif, format="TIFF", compression="tiff_lzw", dpi=(dpi, dpi), icc_profile=SRGB_ICC)

    p_tif16 = None
    if guardar_16bits:
        p_tif16 = dir_destino / f"{nombre_version}_{tam_iso}_{dpi}ppp_16bits.tif"
        u16 = np.round(arr_clip * 65535.0).astype(np.uint16)
        tifffile.imwrite(
            str(p_tif16),
            u16,
            photometric="rgb",
            compression="deflate",
            resolution=(dpi, dpi),
            resolutionunit="INCH",
            extratags=[(34675, "B", len(SRGB_ICC), SRGB_ICC, False)],
        )

    p_jpg = dir_destino / f"{nombre_version}_{tam_iso}_{dpi}ppp.jpg"
    buf_jpg = io.BytesIO()
    im8.save(
        buf_jpg,
        format="JPEG",
        quality=calidad_jpg,
        subsampling=0,
        progressive=False,
        optimize=True,
        dpi=(dpi, dpi),
        icc_profile=SRGB_ICC,
    )
    jpg_bytes = buf_jpg.getvalue()
    p_jpg.write_bytes(jpg_bytes)

    p_pdf = dir_destino / f"{nombre_version}_{tam_iso}.pdf"
    escribir_pdf_desde_jpeg(jpg_bytes, w_px, h_px, w_mm, h_mm, p_pdf)

    return im8, p_tif, p_tif16, p_jpg, p_pdf
