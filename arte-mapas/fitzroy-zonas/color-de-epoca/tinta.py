# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""FitzRoy por zonas · color de época: la tinta de una zona, sola y a cualquier tamaño.

Reutiliza la separación de papel y tinta de la hoja entera (hoja-antigua-relieve/00_reconstruir_tinta.py),
pero en vez de devolver la carta ya compuesta devuelve la cobertura de tinta (0–1), para poder poner el
color entre el papel y el grabado.

  · modo «pixel»: el spline con la curva suave del paso 00;
  · modo «trazo»: la misma tinta, llevada a vectores con potrace sobre una máscara muy ampliada. El corte
    es local (a medio camino entre el hueco y el trazo vecinos), así que cada línea conserva su ancho.
"""
import importlib.util
import os
import subprocess
import tempfile

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(AQUI)))
HOJA = os.path.join(RAIZ, "arte-mapas", "hoja-antigua-relieve")
# Insumos de la hoja entera (solo lectura) y carpeta propia de intermedios.
BASE = os.environ.get("HOJA_DIR", os.path.join(RAIZ, "geodatos", "descargas", "hoja-antigua"))
TRABAJO = os.environ.get("ZONAS_DIR", os.path.join(RAIZ, "geodatos", "descargas", "fitzroy-color-de-epoca"))
ESCANEO = os.environ.get("HOJA_ESCANEO", os.path.join(BASE, "escaneo", "carta1375_1841_rmg.tiff"))
# Manchas de humedad del escaneo que dejan motas sueltas entre los rótulos: ahí se quita también la mota pequeña.
CON_POLVO = [(150, 4560, 345, 4860), (160, 4990, 275, 5420), (535, 4892, 592, 4955), (425, 4836, 454, 4864), (670, 4848, 692, 4882),
             (462, 5598, 585, 5646), (520, 5240, 590, 5300)]
MARGEN = 400                            # px del escaneo alrededor de la zona, para los filtros anchos


def modulo(nombre, archivo):
    s = importlib.util.spec_from_file_location(nombre, os.path.join(HOJA, archivo))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


paso00 = modulo("paso00", "00_reconstruir_tinta.py")
suave = paso00.suave


class Tinta:
    """Papel y tinta de la caja (x0, y0, x1, y1), en px del escaneo."""

    def __init__(self, caja):
        self.caja = caja
        x0, y0, x1, y1 = caja
        im = Image.open(ESCANEO).convert("RGB")
        self.ox, self.oy = max(0, x0 - MARGEN), max(0, y0 - MARGEN)
        rgb = np.asarray(im.crop((self.ox, self.oy, min(im.width, x1 + MARGEN), min(im.height, y1 + MARGEN)))).astype(np.float32)
        # Las cajas de limpieza de la hoja entera, llevadas a este recorte (las que caen fuera quedan vacías).
        H, W = rgb.shape[:2]

        def cae(c):
            return [int(np.clip(v - o, 0, m)) for v, o, m in zip(c, (self.ox, self.oy) * 2, (W, H) * 2)]

        cj = {"sello": cae(paso00.CAJAS["sello"]), "signatura": cae(paso00.CAJAS["signatura"]),
              "limpiar": [cae(c) for c in paso00.CAJAS["limpiar"]]}
        if cj["sello"][0] >= cj["sello"][2] or cj["sello"][1] >= cj["sello"][3]:
            cj["sello"] = [0, 0, 1, 1]
        self.papel, self.a, self.hi, self.lo = paso00.separar(rgb, cj)
        self.a_s = ndi.spline_filter(self.a, order=3, output=np.float32)

    def limpiar(self, tierra, caja):
        """Quita del mar las manchas del papel que la separación tomó por tinta tenue (nunca un trazo oscuro)."""
        s = (slice(caja[1] - self.oy, caja[3] - self.oy), slice(caja[0] - self.ox, caja[2] - self.ox))
        a = self.a[s]
        et, n = ndi.label(a > 0.10, structure=np.ones((3, 3)))
        ind = np.arange(n + 1)
        pico = ndi.maximum(a, et, ind)
        area = np.bincount(et.ravel(), minlength=n + 1)
        oscuro = ndi.sum(a > 0.55, et, ind)
        mancha = (pico < 0.52) | ((area > 25) & (oscuro < 0.14 * area))
        mancha[0] = True
        a = np.where(mancha[et] & ~ndi.binary_dilation(tierra, iterations=5), 0, a)
        # Dentro de las cajas con polvo solo queda lo que es trazo: un núcleo oscuro del tamaño de una letra o una cruz.
        polvo = np.zeros(a.shape, bool)
        for xa, ya, xb, yb in CON_POLVO:
            polvo[max(ya - caja[1], 0):max(yb - caja[1], 0), max(xa - caja[0], 0):max(xb - caja[0], 0)] = True
        et, n = ndi.label(a > 0.45, structure=np.ones((3, 3)))
        ind = np.arange(n + 1)
        firme = (ndi.maximum(a, et, ind) > 0.80) & (np.bincount(et.ravel(), minlength=n + 1) >= 11) & (ndi.mean(a, et, ind) > 0.64)
        firme[0] = False
        a = np.where(polvo & ~ndi.binary_dilation(tierra, iterations=3) & ~ndi.binary_dilation(firme[et], iterations=2), 0, a)
        self.a[s] = a
        self.hi = ndi.gaussian_filter(ndi.maximum_filter(self.a, paso00.VENTANA), 2.0)
        self.lo = ndi.gaussian_filter(ndi.minimum_filter(self.a, paso00.VENTANA), 2.0)
        self.a_s = ndi.spline_filter(self.a, order=3, output=np.float32)

    def calibrar(self, n=3):
        """Busca en cada sitio el corte con el que la línea trazada lleva la misma tinta que el escaneo.

        Con un corte fijo, el achurado pálido (líneas finas que el escaneo ve grises) saldría gordo y negro.
        Aquí se prueba una serie de cortes y se toma el que conserva la cobertura media de alrededor.
        """
        H, W = self.a.shape
        cortes = np.linspace(0.30, 0.90, 7)
        cob = np.zeros((len(cortes), H, W), np.float32)
        caja = self.caja
        self.caja = (self.ox, self.oy, self.ox + W, self.oy + H)
        for j in range(0, H, 256):
            j1 = min(H, j + 256)
            A, HI, LO = self._campos(n, n * j, n * j1, 0, n * W)
            for k, c in enumerate(cortes):
                m = (A > LO + c * np.maximum(HI - LO, 1e-3)) & (HI > 0.22)
                cob[k, j:j1] = m.reshape(j1 - j, n, W, n).mean((1, 3))
        self.caja = caja
        for k in range(len(cortes)):
            cob[k] = ndi.gaussian_filter(cob[k], 3.0)
        meta = ndi.gaussian_filter(np.clip((self.a - 0.04) / 0.96, 0, 1), 3.0)
        corte = np.full((H, W), cortes[0], np.float32)
        for k in range(len(cortes) - 1):                  # la cobertura baja al subir el corte
            t = np.clip((cob[k] - meta) / np.maximum(cob[k] - cob[k + 1], 1e-4), 0, 1)
            corte = np.where(cob[k] >= meta, cortes[k] + t * (cortes[k + 1] - cortes[k]), corte)
        self.corte = ndi.gaussian_filter(corte, 1.5).astype(np.float32)

    def _campos(self, esc, j0, j1, i0, i1):
        yy, xx = np.mgrid[j0:j1, i0:i1].astype(np.float32)
        co = [(yy + 0.5) / esc - 0.5 + self.caja[1] - self.oy, (xx + 0.5) / esc - 0.5 + self.caja[0] - self.ox]
        A = ndi.map_coordinates(self.a_s, co, order=3, prefilter=False, mode="nearest")
        HI = ndi.map_coordinates(self.hi, co, order=1, mode="nearest")
        LO = ndi.map_coordinates(self.lo, co, order=1, mode="nearest")
        return A, HI, LO

    def pixel(self, esc, j0, j1, i0, i1):
        """Cobertura de tinta del recuadro final [j0:j1, i0:i1] (esc = px finales por px del escaneo)."""
        A, HI, LO = self._campos(2 * esc, 2 * j0, 2 * j1, 2 * i0, 2 * i1)
        c = np.maximum(HI - LO, 1e-3)
        s = 1 / (1 + np.exp(np.clip(-(A - (LO + paso00.CORTE * c)) / (paso00.PENDIENTE * c), -40, 40)))
        wc = suave(c, 0.10, 0.32) * suave(HI, 0.30, 0.55)
        hi2 = np.minimum(1.0, HI * 1.12) ** 0.85
        lo2 = LO * (1 - 0.85 * wc) * np.clip(LO / 0.6, 0, 1) ** 0.5
        o = (1 - wc) * A + wc * (lo2 + (hi2 - lo2) * s)
        return np.clip((o - 0.05) / 0.95, 0, 1).reshape(j1 - j0, 2, i1 - i0, 2).mean((1, 3))

    def trazo(self, esc, j0, j1, i0, i1, fino=3, solape=24, mota=10, alfamax=1.15):
        """La misma cobertura, trazada: máscara a `fino`× el tamaño final, curvas de potrace y alisado de borde."""
        ja, jb, ia, ib = j0 - solape, j1 + solape, i0 - solape, i1 + solape
        A, HI, LO = self._campos(fino * esc, fino * ja, fino * jb, fino * ia, fino * ib)
        yy, xx = np.mgrid[fino * ja:fino * jb, fino * ia:fino * ib].astype(np.float32)
        co = [(yy + 0.5) / (fino * esc) - 0.5 + self.caja[1] - self.oy, (xx + 0.5) / (fino * esc) - 0.5 + self.caja[0] - self.ox]
        corte = ndi.map_coordinates(self.corte, co, order=1, mode="nearest")
        del yy, xx, co
        c = HI - LO
        m = (A > LO + corte * np.maximum(c, 1e-3)) & (HI > 0.22) & (c > 0.06)
        m |= (A > 0.62) & (c <= 0.25)                      # masas negras sin huecos (marcos, letras gruesas)
        with tempfile.TemporaryDirectory() as t:
            f, g = os.path.join(t, "m.pbm"), os.path.join(t, "m.pgm")
            Image.fromarray(~m).save(f)
            subprocess.run(["potrace", "-b", "pgm", "-G", "1", "-t", str(int(mota * (esc / 2.2) ** 2 * fino * fino / 9)),
                            "-a", str(alfamax), "-O", "0.4", "-x", str(1 / fino), "-o", g, f], check=True)
            r = np.asarray(Image.open(g), np.float32)
        r = 1 - r / 255.0
        return r[solape:solape + j1 - j0, solape:solape + i1 - i0]

    def grabado(self, esc, j0, j1, i0, i1, trazo=0.62):
        """La tinta de la lámina: el borde limpio del trazo con los grises de la tinta del escaneo dentro."""
        return trazo * self.trazo(esc, j0, j1, i0, i1) + (1 - trazo) * self.pixel(esc, j0, j1, i0, i1)

    def letra(self, ys, xs):
        """Cuánto de letra (1) y cuánto de achurado (0) hay en cada sitio: la letra es más gruesa y más negra.

        Solo se usa bajo los rótulos escritos sobre la tierra, para aclarar el achurado que los tapa.
        """
        if not hasattr(self, "_g"):
            self._g = suave(ndi.gaussian_filter(self.a, 1.1), 0.56, 0.70)
        yy, xx = np.meshgrid(ys - self.oy, xs - self.ox, indexing="ij")
        return ndi.map_coordinates(self._g, [yy, xx], order=1, mode="nearest")
