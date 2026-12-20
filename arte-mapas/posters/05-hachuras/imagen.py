# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Del PDF vectorial al píxel, por franjas y con el doble de resolución interna."""
import numpy as np
import pypdfium2 as pdfium
import pypdfium2.raw as fp


def pagina(ruta, ppp, caja_mm=None, sobre=2, franja=600):
    """Arreglo RGB. `caja_mm` = (x0, y0, ancho, alto) para sacar solo una ventana."""
    doc = pdfium.PdfDocument(ruta)
    pg = doc[0]
    an, al = pg.get_size()
    W, H = round(an / 72 * ppp), round(al / 72 * ppp)
    x0, y0, w, h = 0, 0, W, H
    if caja_mm:
        x0, y0, w, h = (round(v / 25.4 * ppp) for v in caja_mm)
    sal = np.empty((h, w, 3), np.uint8)
    for a in range(0, h, franja):
        n = min(franja, h - a)
        bm = pdfium.PdfBitmap.new_native(w * sobre, n * sobre, fp.FPDFBitmap_BGRx)
        bm.fill_rect((255, 255, 255, 255), 0, 0, w * sobre, n * sobre)
        fp.FPDF_RenderPageBitmap(bm, pg, -x0 * sobre, -(y0 + a) * sobre, W * sobre, H * sobre, 0, fp.FPDF_ANNOT)
        b = bm.to_numpy()[:, :, 2::-1].astype(np.uint16)
        b = b.reshape(n, sobre, w, sobre, 3).sum((1, 3))
        sal[a:a + n] = (b + sobre * sobre // 2) // (sobre * sobre)
        bm.close()
    return sal
