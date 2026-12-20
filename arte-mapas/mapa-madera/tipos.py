# Autoría: Universidad San Francisco de Quito (USFQ) · SOS Galápagos · Julián Maya <jamaya@usfq.edu.ec>
# Licencia: Apache-2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Texto convertido a contornos (polígonos shapely en mm), para que el láser no dependa de la tipografía."""
from functools import lru_cache

import numpy as np
from fontTools.ttLib import TTFont
from matplotlib.font_manager import FontProperties
from matplotlib.textpath import TextPath
from shapely import affinity
from shapely.geometry import LinearRing, Polygon
from shapely.ops import polygonize, unary_union

import comun as C

FUENTES = {
    "titulo": "Cormorant-600.ttf",
    "serif": "Cormorant-700.ttf",
    "cursiva": "Cormorant-Italic-600.ttf",
    "palo": "Jost-500.ttf",
}


@lru_cache(maxsize=None)
def _fuente(clave):
    ruta = C.DESCARGAS / "fuentes" / FUENTES[clave]
    tt = TTFont(ruta)
    upm = tt["head"].unitsPerEm
    cap = getattr(tt["OS/2"], "sCapHeight", 0) or upm * 0.65
    return str(ruta), tt.getBestCmap(), tt["hmtx"], upm, cap / upm


def _vueltas(co, pt):
    """Número de vueltas del anillo alrededor del punto (vale aunque el anillo se cruce a sí mismo)."""
    x, y = co[:, 0] - pt.x, co[:, 1] - pt.y
    x0, y0, x1, y1 = x[:-1], y[:-1], x[1:], y[1:]
    lado = x0 * y1 - x1 * y0
    sube = (y0 <= 0) & (y1 > 0) & (lado > 0)
    baja = (y0 > 0) & (y1 <= 0) & (lado < 0)
    return int(sube.sum()) - int(baja.sum())


@lru_cache(maxsize=None)
def _glifo(clave, car):
    """Polígono del carácter con el cuerpo (em) = 1."""
    ruta, cmap, hmtx, upm, _ = _fuente(clave)
    avance = hmtx[cmap.get(ord(car), ".notdef")][0] / upm if ord(car) in cmap else 0.3
    if car == " ":
        return None, avance
    tp = TextPath((0, 0), car, size=1, prop=FontProperties(fname=ruta))
    # Regla de relleno «no cero», como la aplica un rasterizador: las fuentes variables traen contornos
    # solapados (la barra de una «t») y huecos (el ojo de una «o»), y solo el número de vueltas los distingue.
    anillos = [LinearRing(p) for p in tp.to_polygons() if len(p) >= 4]
    anillos = [a for a in anillos if Polygon(a).area > 0]
    g = None
    if anillos:
        caras = list(polygonize(unary_union(anillos)))
        coords = [np.asarray(a.coords) for a in anillos]
        llenas = [c for c in caras if sum(_vueltas(co, c.representative_point()) for co in coords) != 0]
        g = unary_union(llenas) if llenas else None
    return g, avance


def texto(cadena, clave, alto, x, y, ancla="c", espaciado=0.0, giro=0.0, vertical="base"):
    """Devuelve el texto como geometría. alto = altura de las mayúsculas en mm; espaciado en fracción del cuerpo."""
    cap = _fuente(clave)[4]
    cuerpo = alto / cap
    piezas, cursor = [], 0.0
    for car in cadena:
        g, avance = _glifo(clave, car)
        if g is not None:
            piezas.append(affinity.translate(g, cursor, 0))
        cursor += avance + espaciado
    ancho = cursor - espaciado
    g = unary_union(piezas)
    dx = {"c": -ancho / 2, "i": 0.0, "d": -ancho}[ancla]
    dy = {"base": 0.0, "medio": -cap / 2}[vertical]
    g = affinity.translate(g, dx, dy)
    g = affinity.scale(g, cuerpo, cuerpo, origin=(0, 0))
    if giro:
        g = affinity.rotate(g, giro, origin=(0, 0))
    return affinity.translate(g, x, y)


def ancho_texto(cadena, clave, alto, espaciado=0.0):
    cap = _fuente(clave)[4]
    return (sum(_glifo(clave, c)[1] + espaciado for c in cadena) - espaciado) * alto / cap
