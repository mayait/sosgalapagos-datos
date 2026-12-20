# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Carta de 1953 en tinta de época · paso 4: archivos de imprenta.

Cuatro piezas (papel levantado o solo tinta × lámina entera o encuadre cercano) en A0, A1, A2 y A3 a 300 ppp.
Cada tamaño se estampa de nuevo, no se reduce del A0: el achurado, el grano y el pie salen a la medida de
esa hoja. Se compone en 16 bits por canal y de ahí salen:

  <pieza>_A0_300ppp_16bit.tif   máster (Deflate)
  <pieza>_A?_300ppp.tif         8 bits, LZW, sRGB incrustado
  <pieza>_A?_300ppp.jpg         del TIFF: calidad 96, 4:4:4, línea base
  <pieza>_A?.pdf                página exacta en milímetros; lleva dentro el JPEG, byte a byte

Uso: python -I 04_finales.py --salida DIR [--versiones levantado tinta] [--encuadres entera cercano] [--tamanos A0 A1 A2 A3]
"""
import argparse
import base64
import importlib.util
import os
import warnings
import zlib
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import rasterio
from PIL import Image, ImageCms, ImageDraw
from rasterio.windows import Window

AQUI = os.path.dirname(os.path.abspath(__file__))
_e = importlib.util.spec_from_file_location("laminas", os.path.join(AQUI, "03_laminas.py"))
L = importlib.util.module_from_spec(_e)
_e.loader.exec_module(L)
T, MM = L.T, L.MM
warnings.filterwarnings("ignore", category=rasterio.errors.NotGeoreferencedWarning)
MEDIDAS = {"A0": (841, 1189), "A1": (594, 841), "A2": (420, 594), "A3": (297, 420)}
ICC = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
PIE_MIN = 2.3                                              # mm de cuerpo: 6,5 pt, el crédito nunca baja de ahí
PIE_CERCA = ["Carta n.º 1375 del Almirantazgo británico, Londres, 1953,",
             "con correcciones hasta 1979: detalle. Título llevado al margen.",
             "Escaneo: Wikimedia Commons, dominio público.",
             "Relieve dibujado por Art Galápagos. Produced using Copernicus",
             "WorldDEM-30 © DLR e.V. 2010–2014 and © Airbus Defence and Space",
             "GmbH 2014–2018 provided under COPERNICUS by the European",
             "Union and ESA; all rights reserved.",
             "Carta histórica: no sirve para navegar."]
# La carta está girada 0,13° en el escaneo: un recorte recto parte su marco por la derecha. Se toma un
# recuadro algo mayor y se corta por el canto exterior del marco impreso, medido en diez puntos por lado.
CARTA = (342, 370, 9190, 10824)


def dentro_del_marco(X, Y):
    """1 dentro del marco impreso (incluido) y 0 fuera, con el canto suave. X, Y en px del escaneo."""
    izq, der = 345.5 + (Y - 450) * 24 / 9900, 9158.5 + (Y - 450) * 27 / 9900
    sup, inf = 386.5 - (X - 450) * 13 / 8100, 10819.5 - (X - 450) * 19 / 8100
    return np.clip(np.minimum(np.minimum(X - izq, der - X), np.minimum(Y - sup, inf - Y)) + 0.5, 0, 1)


def quita_lapiz():
    """Número a lápiz que cruza el marco abajo a la derecha: se tapa con el papel de justo encima."""
    img = T.datos()["img"]
    caja = (9108, 10690, 9171, 10782)
    w, h = caja[2] - caja[0], caja[3] - caja[1]
    m = Image.fromarray((np.clip(np.minimum.outer(np.minimum(np.arange(h), np.arange(h)[::-1]),
                                                  np.minimum(np.arange(w), np.arange(w)[::-1])) / 5, 0, 1) * 255).astype(np.uint8))
    img.paste(img.crop((caja[0], caja[1] - 110, caja[2], caja[3] - 110)), caja[:2], m)


class Lamina:
    """Hoja en 16 bits por canal."""

    def __init__(self, w, h, semilla):
        self.w, self.h = w, h
        self.a = np.empty((h, w, 3), np.uint16)
        for j, t in L.papel_franjas(w, h, semilla):
            self.a[j:j + len(t)] = np.clip(t * 257 + 0.5, 0, 65535)

    def carta(self, x, y, caja, esc, levantado):
        x0, y0, x1, y1 = caja
        w, h, p = int((x1 - x0) * esc), int((y1 - y0) * esc), 1400
        T.estampa(x0, y0, 64, 64, esc, levantado)          # deja cargado lo que comparten los hilos
        T.achurado(esc)

        def tesela(ij):
            i, j = ij
            t = T.estampa(x0 + i / esc, y0 + j / esc, min(p, w - i), min(p, h - j), esc, levantado, bits=16)
            s = self.a[y + j:y + j + t.shape[0], x + i:x + i + t.shape[1]]
            if caja == CARTA:
                X, Y = np.meshgrid(x0 + (i + np.arange(t.shape[1]) + 0.5) / esc, y0 + (j + np.arange(t.shape[0]) + 0.5) / esc)
                m = dentro_del_marco(X, Y)[..., None]
                t = s * (1 - m) + t * m + 0.5
            s[:] = t

        with ThreadPoolExecutor(6) as ex:
            list(ex.map(tesela, [(i, j) for j in range(0, h, p) for i in range(0, w, p)]))
        return w, h

    def multiplica(self, capa, x, y):
        s = self.a[y:y + capa.height, x:x + capa.width]
        s[:] = s * (np.asarray(capa, np.float32) / 255)

    def tinta(self, mascara, x, y, color):
        s = self.a[y:y + mascara.height, x:x + mascara.width]
        m = np.asarray(mascara, np.float32)[..., None] / 255
        s[:] = s * (1 - m) + np.array(color, np.float32) * 257 * m + 0.5

    def texto(self, x, y, s, fuente, color, ancla):
        op = {"font": fuente, "anchor": ancla, "features": ["lnum"]}
        x0, y0, x1, y1 = ImageDraw.Draw(Image.new("L", (1, 1))).textbbox((0, 0), s, **op)
        m = Image.new("L", (int(x1 - x0) + 4, int(y1 - y0) + 4), 0)
        ImageDraw.Draw(m).text((2 - x0, 2 - y0), s, fill=255, **op)
        self.tinta(m, round(x + x0) - 2, round(y + y0) - 2, color)

    def pie(self, x, y, lineas, cuerpo, ancla):
        for i, s in enumerate(lineas):
            self.texto(x, y + i * cuerpo * 1.45 * MM, s, L.letra("Medium", cuerpo), L.TINTA2, ancla)

    def marco(self, x0, y0, x1, y1, g):
        """Filete de `g` px por fuera del recuadro."""
        for a, b, c, d in ((x0 - g, y0 - g, x1 + g, y0), (x0 - g, y1, x1 + g, y1 + g),
                           (x0 - g, y0, x0, y1), (x1, y0, x1 + g, y1)):
            self.a[b:d, a:c] = np.array(L.TINTA) * 257


def entera(tam, lev):
    w, h = (round(v * MM) for v in MEDIDAS[tam])
    k = w / L.A0[0]
    u = L.R * k                                            # unidades de la maqueta (px de la vista de 2000)
    esc = round(L.ESC_ENTERA * k, 4)
    lam = Lamina(w, h, 5)
    cw = int((CARTA[2] - CARTA[0]) * esc)
    x, y = (w - cw) // 2, round(92 * u)
    cw, ch = lam.carta(x, y, CARTA, esc, lev)
    yb = y + ch
    e = L.emblema(round(190 * u))
    ye = yb + (h - yb - e.height) // 2 - round(8 * u)
    lam.multiplica(e, x + cw - e.width, ye)
    lam.texto(x, ye + 40 * u, "La carta de 1953, con las islas " + ("levantadas del papel" if lev else "achuradas"),
              L.letra("Italic", max(9 * k, 4.2)), L.TINTA, "ls")
    lam.pie(x, ye + 78 * u, L.PIE, max(3.8 * k, PIE_MIN), "la")
    return lam, esc


def cercano(tam, lev):
    h, w = (round(v * MM) for v in MEDIDAS[tam])
    k = w / L.A0[1]
    u = L.R * k
    esc = round(L.ESC_CERCA * k, 4)
    lam = Lamina(w, h, 6)
    ch = int((L.CERCA[3] - L.CERCA[1]) * esc)
    x = y = (h - ch) // 2
    cw, ch = lam.carta(x, y, L.CERCA, esc, lev)
    lam.marco(x, y, x + cw, y + ch, max(2, round(5 * k)))
    s = round(40 * k)
    lam.marco(x - s, y - s, x + cw + s, y + ch + s, max(5, round(20 * k)))
    xc = (x + cw + round(60 * k) + w) // 2
    t = L.titulo_impreso(1.05 * k)
    lam.multiplica(t, xc - t.width // 2, y + round(10 * u))
    e = L.emblema(round(150 * u))
    cuerpo = max(3.1 * k, PIE_MIN)
    yp = y + ch - round(len(PIE_CERCA) * cuerpo * 1.45 * MM)
    lam.multiplica(e, xc - e.width // 2, yp - e.height - round(30 * u))
    lam.pie(xc, yp, PIE_CERCA, cuerpo, "ma")
    return lam, esc


def tiff16(a, ruta):
    h, w = a.shape[:2]
    with rasterio.open(ruta, "w", driver="GTiff", width=w, height=h, count=3, dtype="uint16", photometric="RGB",
                       interleave="pixel", compress="DEFLATE", predictor=2, zlevel=6, num_threads="ALL_CPUS",
                       blockysize=64, BIGTIFF="IF_SAFER", SOURCE_ICC_PROFILE=base64.b64encode(ICC).decode()) as d:
        d.update_tags(TIFFTAG_XRESOLUTION="300", TIFFTAG_YRESOLUTION="300", TIFFTAG_RESOLUTIONUNIT="2")
        for j in range(0, h, 1024):
            m = min(1024, h - j)
            d.write(a[j:j + m].transpose(2, 0, 1), window=Window(0, j, w, m))


def pdf(jpg, ruta, mm, px):
    """PDF de una página de `mm` exactos con el JPEG dentro, sin recomprimir, y su perfil sRGB."""
    datos, icc = open(jpg, "rb").read(), zlib.compress(ICC)
    pw, ph = (f"{v / 25.4 * 72:.4f}" for v in mm)
    dib = f"q {pw} 0 0 {ph} 0 0 cm /I Do Q".encode()
    obj = [b"<< /Type /Catalog /Pages 2 0 R >>",
           b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
           f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 {pw} {ph}] /TrimBox [0 0 {pw} {ph}] "
           f"/Resources << /XObject << /I 5 0 R >> >> /Contents 4 0 R >>".encode(),
           f"<< /Length {len(dib)} >>\nstream\n".encode() + dib + b"\nendstream",
           f"<< /Type /XObject /Subtype /Image /Width {px[0]} /Height {px[1]} /BitsPerComponent 8 "
           f"/ColorSpace [/ICCBased 6 0 R] /Filter /DCTDecode /Length {len(datos)} >>\nstream\n".encode()
           + datos + b"\nendstream",
           f"<< /N 3 /Alternate /DeviceRGB /Filter /FlateDecode /Length {len(icc)} >>\nstream\n".encode()
           + icc + b"\nendstream"]
    with open(ruta, "wb") as f:
        f.write(b"%PDF-1.5\n%\xe2\xe3\xcf\xd3\n")
        pos = []
        for i, o in enumerate(obj, start=1):
            pos.append(f.tell())
            f.write(f"{i} 0 obj\n".encode() + o + b"\nendobj\n")
        x = f.tell()
        f.write(f"xref\n0 {len(obj) + 1}\n0000000000 65535 f \n".encode())
        f.writelines(f"{p:010d} 00000 n \n".encode() for p in pos)
        f.write(f"trailer\n<< /Size {len(obj) + 1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF\n".encode())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", required=True)
    ap.add_argument("--versiones", nargs="+", default=["levantado", "tinta"])
    ap.add_argument("--encuadres", nargs="+", default=["entera", "cercano"])
    ap.add_argument("--tamanos", nargs="+", default=["A0", "A1", "A2", "A3"])
    a = ap.parse_args()
    os.makedirs(a.salida, exist_ok=True)
    quita_lapiz()
    for en in a.encuadres:
        for tam in a.tamanos:
            for ver in a.versiones:
                lam, esc = {"entera": entera, "cercano": cercano}[en](tam, ver == "levantado")
                pieza = os.path.join(a.salida, f"carta-1953-{ver}-{en}_{tam}")
                if tam == "A0":
                    tiff16(lam.a, pieza + "_300ppp_16bit.tif")
                im = np.empty(lam.a.shape, np.uint8)
                for j in range(0, lam.h, 1000):
                    im[j:j + 1000] = (lam.a[j:j + 1000].astype(np.uint32) + 128) // 257
                im = Image.fromarray(im)
                im.save(pieza + "_300ppp.tif", compression="tiff_lzw", dpi=(300, 300), icc_profile=ICC)
                im.save(pieza + "_300ppp.jpg", quality=96, subsampling=0, dpi=(300, 300), icc_profile=ICC)
                mm = MEDIDAS[tam] if en == "entera" else MEDIDAS[tam][::-1]
                pdf(pieza + "_300ppp.jpg", pieza + ".pdf", mm, im.size)
                print(os.path.basename(pieza), im.size, f"escala {esc}, escaneo a {300 / esc:.0f} ppp reales", flush=True)
            T._achurado.clear()


if __name__ == "__main__":
    main()
