# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Pósters de zonas de FitzRoy · la tinta de una zona, separada del papel y ampliada.

Parte del paso 0 de la hoja entera (`hoja-antigua-relieve/00_reconstruir_tinta.py`): usa su separación del
papel y su curva suave entre el hueco y el trazo vecinos. Cambia dos cosas, porque aquí se amplía más:

  · la tinta conserva CUÁNTO oscurece. En el escaneo una cota o una letra llegan a negro y el achurado fino
    que tienen debajo se queda en gris. Si la curva lleva los dos al mismo negro, la cota desaparece;
  · un alisado muy corto a lo largo del trazo, a media fuerza y solo donde hay líneas paralelas, que quita
    los dientes de la compresión JPEG del escaneo. Bajo las cotas y los rótulos no se aplica.
"""
import importlib.util
import os

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(AQUI)))
# Carpeta con el escaneo, el ajuste y las alturas de la hoja entera (solo se lee).
HOJA = os.environ.get("HOJA_DIR", os.path.join(RAIZ, "geodatos", "descargas", "hoja-antigua"))
ESCANEO = os.path.join(HOJA, "escaneo", "carta1375_1841_rmg.tiff")
NEGRO = 12.0                        # luminancia de la tinta más oscura del escaneo
CORTE, PENDIENTE = 0.48, 0.15       # la curva: dónde cruza entre hueco y trazo, y cuán firme es el borde


def _modulo(nombre, archivo):
    s = importlib.util.spec_from_file_location(nombre, os.path.join(RAIZ, "arte-mapas", "hoja-antigua-relieve", archivo))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    return m


paso0 = _modulo("paso0", "00_reconstruir_tinta.py")
suave = paso0.suave


def alisar_a_lo_largo(a, protege, fuerza=0.5):
    """Promedia cada píxel con sus vecinos en la dirección del trazo (solo donde la hay)."""
    H, W = a.shape
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    g = ndi.gaussian_filter(a, 0.7)
    gy, gx = ndi.sobel(g, 0), ndi.sobel(g, 1)

    def tensor(s):
        jxx, jyy, jxy = (ndi.gaussian_filter(v, s) for v in (gx * gx, gy * gy, gx * gy))
        coh = np.sqrt((jxx - jyy) ** 2 + 4 * jxy ** 2) / np.maximum(jxx + jyy, 1e-4)
        return coh, 0.5 * np.arctan2(2 * jxy, jxx - jyy) + np.pi / 2
    coh, ang = tensor(1.8)
    # La costa rizada es una sola línea que cambia de rumbo: en una vecindad ancha pierde dirección y se respeta.
    coh2, _ = tensor(4.5)
    dx, dy = np.cos(ang).astype(np.float32), np.sin(ang).astype(np.float32)
    ac, pt = a.copy(), 1.0
    for t in (-2, -1, 1, 2):
        w = float(np.exp(-0.5 * (t / 1.2) ** 2))
        ac += w * ndi.map_coordinates(a, [yy + t * dy, xx + t * dx], order=3, mode="nearest")
        pt += w
    m = fuerza * suave(coh, 0.40, 0.75) * suave(coh2, 0.30, 0.60) * (1 - protege)
    return np.clip(a * (1 - m) + ac / pt * m, 0, 1.1).astype(np.float32)


class Tinta:
    """Papel y tinta de una caja (x0, y0, x1, y1) del escaneo, para pedirlos a cualquier tamaño."""

    def __init__(self, caja, alisar=True, margen=60):
        x0, y0, x1, y1 = caja
        im = Image.open(ESCANEO).convert("RGB")
        mx0, my0 = max(0, x0 - margen), max(0, y0 - margen)
        rgb = np.asarray(im.crop((mx0, my0, min(im.width, x1 + margen), min(im.height, y1 + margen)))).astype(np.float32)
        self.ox, self.oy, self.caja = x0 - mx0, y0 - my0, caja
        self.papel, tope, hi, _ = paso0.separar(rgb, None)
        L, Lp = paso0.lum(rgb), paso0.lum(self.papel)
        a = np.clip((Lp - L - 5) / np.maximum(Lp - NEGRO - 5, 30), 0, 1.1).astype(np.float32)
        a[tope <= 0] = 0
        self.rot = np.zeros(a.shape, np.float32)                     # cotas y rótulos escritos sobre la tierra
        for X0, Y0, X1, Y1 in paso0.CAJAS["rotulos_tierra"]:
            if X1 > mx0 and Y1 > my0 and X0 < mx0 + a.shape[1] and Y0 < my0 + a.shape[0]:
                self.rot[max(0, Y0 - my0 - 3):Y1 - my0 + 3, max(0, X0 - mx0 - 3):X1 - mx0 + 3] = 1
        self.rot = ndi.gaussian_filter(self.rot, 3)
        for X0, Y0, X1, Y1 in paso0.CAJAS["limpiar"]:                # la mancha de la cumbre de Santa Cruz
            m = np.zeros(a.shape, np.float32)
            m[max(0, Y0 - my0):max(0, Y1 - my0), max(0, X0 - mx0):max(0, X1 - mx0)] = 1
            m = ndi.gaussian_filter(m, 4)
            a = a * (1 - m * (1 - suave(hi, 0.50, 0.78)))
        self._pon(alisar_a_lo_largo(a, self.rot) if alisar else a)

    def _pon(self, a):
        self.a = a.astype(np.float32)
        self.hi = ndi.gaussian_filter(ndi.maximum_filter(self.a, 5), 1.2)
        self.lo = ndi.gaussian_filter(ndi.minimum_filter(self.a, 7), 2.0)
        self.spl = ndi.spline_filter(self.a, order=3, output=np.float32)

    def limpia(self, mar, cajas):
        """Quita del mar la suciedad del papel (motas sueltas y manchas tenues) y las cajas indicadas.

        `mar`: matriz booleana del tamaño de `self.a`. Un signo de la carta es tinta oscura y va acompañado
        (cifras, letras, puntos de una línea); una mota es un grupo minúsculo y solo, o no llega a tinta.
        """
        a = self.a.copy()
        x0, y0 = self.caja[0] - self.ox, self.caja[1] - self.oy
        for X0, Y0, X1, Y1 in cajas:
            m = np.zeros(a.shape, bool)
            m[max(0, Y0 - y0):max(0, Y1 - y0), max(0, X0 - x0):max(0, X1 - x0)] = True
            a[m & mar] = 0
        t = (a > 0.10) & mar
        g, n = ndi.label(ndi.binary_dilation(t, iterations=6))
        ids = np.arange(n + 1)
        fuerte = ndi.sum((a > 0.38) & t, g, ids)
        tope = ndi.maximum(np.where(t, a, 0), g, ids)
        a[t & ((fuerte < 30) | (tope < 0.60))[g]] = 0
        cerca = ndi.gaussian_filter(ndi.maximum_filter(a, 5), 1.0)      # el velo y los borrones tenues no son tinta
        a = np.where(mar, np.clip((a - 0.09) / 0.80, 0, 1.1) * suave(cerca, 0.25, 0.46), a)
        self._pon(a)

    def alfa(self, esc, j0, j1, i0, i1):
        """Tinta (0–1) del recuadro de salida; (0, 0) de salida = esquina de la caja; esc = px de salida por px.

        Se calcula al doble de la resolución de salida y se promedia 2 × 2, como en el paso 0.
        """
        yy, xx = np.mgrid[2 * j0:2 * j1, 2 * i0:2 * i1].astype(np.float32)
        co = [(yy + 0.5) / (2 * esc) - 0.5 + self.oy, (xx + 0.5) / (2 * esc) - 0.5 + self.ox]
        A = ndi.map_coordinates(self.spl, co, order=3, prefilter=False, mode="nearest")
        HI, LO, ROT = (ndi.map_coordinates(v, co, order=1, mode="nearest") for v in (self.hi, self.lo, self.rot))
        c = np.maximum(HI - LO, 1e-3)
        s = 1 / (1 + np.exp(np.clip(-(A - (LO + CORTE * c)) / (PENDIENTE * c), -40, 40)))
        w = suave(c, 0.08, 0.25)
        lo2 = LO * 0.45
        o = (1 - w) * A + w * (lo2 + (np.minimum(1, HI * 1.06) - lo2) * s)
        o = np.maximum(o, suave(A, 0.82, 0.97))
        # Bajo una cota o un rótulo: la tinta tal como está en el escaneo, con el achurado (más gris) algo aclarado.
        cota = np.clip(A, 0, 1) * (0.62 + 0.38 * suave(A, 0.45, 0.72))
        o = np.clip(o * (1 - ROT) + np.maximum(cota, suave(A, 0.60, 0.88)) * ROT, 0, 1)
        return o.reshape(j1 - j0, 2, i1 - i0, 2).mean((1, 3)).astype(np.float32)
