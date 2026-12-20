#!/usr/bin/env python3
# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Lámina batimétrica del Archipiélago de Galápagos con el oficio gráfico de una carta náutica (B0, PDF vectorial).

Es una pieza ARTÍSTICA de la edición «Art Galápagos», hecha solo con datos abiertos. NO es una carta oficial
ni sirve para navegar: no copia ninguna carta publicada ni lleva sellos, nombres o numeración de instituciones.

Fuentes (todas se descargan a descargas/carta_nautica/, que no va a git)
  Batimetría ....... GEBCO_2026 Grid, 15 segundos de arco (GEBCO Compilation Group, 2026). Dominio público.
  Costa y nombres .. OpenStreetMap (ODbL 1.0) y GeoNames (CC BY 4.0).
  Relieve .......... Copernicus DEM GLO-90 (© DLR e.V. 2010-2014 y © Airbus Defence and Space GmbH 2014-2018,
                     facilitado por la Unión Europea y la ESA).
  Reservas marinas . Trazo propio y aproximado, sin capas de terceros: la Reserva Marina de Galápagos es la línea de
                     40 millas náuticas alrededor de la envolvente de las islas (costa de OpenStreetMap), y la
                     Reserva Marina Hermandad sale de los siete vértices del Acuerdo Ministerial MAATE-2022-041.
                     Todas las fuentes permiten la venta de la lámina: ver arte-mapas/carta-nautica/LEEME.md.
  Declinación ...... Modelo Magnético Mundial WMM2025 (NOAA NCEI y BGS). Dominio público.
  Tipografía ....... Liberation Serif y Liberation Sans (SIL OFL 1.1), incrustadas en el PDF.

Qué hace
  1. Descarga lo que falte y lo deja en caché.
  2. Proyecta en Mercator (WGS 84) a escala 1:700 000 en el ecuador y arma la lámina en milímetros de papel.
  3. Saca de la rejilla los veriles (200, 500, 1000, 2000 y 3000 m), la tinta azul hasta 200 m y las sondas,
     que reparte más juntas cerca de las islas y sin pisar líneas ni rótulos.
  4. Dibuja tierra, curvas de nivel, cotas, retícula, marco graduado, reservas, rosas náuticas con la declinación,
     cartela, notas, escalas gráficas y los sellos de «Art Galápagos».
  5. Escribe el PDF, comprueba su tamaño y sus fuentes, y saca las vistas PNG.

El emblema se lee de arte-mapas/carta-nautica/carta_nautica_emblema.svg. Si se borra, se vuelve a dibujar; si Julián tiene el
suyo, lo pone ahí (trazados con relleno; ver arte-mapas/carta-nautica/LEEME.md).

Uso, desde geodatos/:
  geodatos/.venv/bin/python -I arte-mapas/carta-nautica/carta_nautica.py                # todo: descarga, PDF y vistas
  geodatos/.venv/bin/python -I arte-mapas/carta-nautica/carta_nautica.py --sin-vistas   # solo el PDF
  geodatos/.venv/bin/python -I arte-mapas/carta-nautica/carta_nautica.py --sin-reservas # sin los límites de las reservas marinas
Salidas: ../informes/carta-galapagos/ (solo local, no va a git)
"""
import argparse
import csv
import io
import json
import math
import re
import sys
import tarfile
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np
import requests
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection
from matplotlib.font_manager import FontProperties
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MPath
from matplotlib.textpath import TextPath, TextToPath

import contourpy
import shapely
from shapely import affinity
from shapely.geometry import LineString, MultiLineString, Point, Polygon, box
from shapely.ops import linemerge, polygonize, polylabel, substring, unary_union

Image.MAX_IMAGE_PIXELS = None

RAIZ = Path(__file__).resolve().parents[2] / "geodatos"  # carpeta geodatos/ (la carta vivía en geodatos/scripts/)
CACHE = RAIZ / "descargas" / "carta_nautica"
SALIDA = RAIZ.parent / "informes" / "carta-galapagos"
EMBLEMA_SVG = Path(__file__).with_name("carta_nautica_emblema.svg")

# ───────────────────────────── La lámina ─────────────────────────────
ANCHO, ALTO = 1000.0, 1414.0            # B0 vertical, en mm
FX0, FX1, FY0, FY1 = 50.0, 950.0, 56.0, 1362.0   # marco del mapa
ESCALA = 700_000                        # 1 : ESCALA en el ecuador
LON_O = -93.18                          # borde oeste del marco
LAT_C = -0.07                           # latitud del centro del marco
ANIO = 2026
EPOCA_MAG = 2026.5
SELLO = "ART GALÁPAGOS"

PAPEL = "#f3ebd7"
TINTA = "#211d1a"
OCRE = "#dcab4f"
OCRE_BORDE = "#5b4320"
AZUL = "#a7bbcb"
SEPIA = "#8b5a2b"
MAGENTA = "#b9285f"
ROSA = "#f0cfd0"
INDIGO = "#2f2c63"
VERILES = [200, 500, 1000, 2000, 3000]

# Formatos de salida. La lámina se compone siempre en «milímetros de B0» y al final se reduce al tamaño pedido.
# Para que al reducir se siga leyendo, los cuerpos de letra y los grosores tienen un suelo que depende del formato.
FORMATOS = {"B0": (1000.0, 1414.0), "A0": (841.0, 1189.0), "A1": (594.0, 841.0), "A2": (420.0, 594.0),
            "A3": (297.0, 420.0)}
PT_MIN_PAPEL, LINEA_MIN_PAPEL = 5.05, 0.2     # en el papel final: cuerpo mínimo y grosor mínimo, en puntos
K = 1.0            # reducción del formato (ancho final / 1000)
PMIN, LMIN = PT_MIN_PAPEL, LINEA_MIN_PAPEL
_LIBRE = [False]   # dentro de los sellos, que se escalan enteros, no se aplica el suelo letra a letra
_CUERPOS = []      # cuerpos realmente usados (para comprobar el mínimo)


def fijar_formato(nombre):
    global K, PMIN, LMIN
    K = FORMATOS[nombre][0] / ANCHO
    PMIN, LMIN = PT_MIN_PAPEL / K, LINEA_MIN_PAPEL / K
    _CUERPOS.clear()


def cuerpo(pt):
    """Cuerpo de letra con el suelo del formato; los cuerpos mayores crecen menos, para guardar la jerarquía."""
    if _LIBRE[0]:
        return pt
    return max(pt, PMIN * max(1.0, (pt / 5.2) ** (0.5 if pt > 16 else 0.35)))


def razon(pt):
    return cuerpo(pt) / pt


def grosor_min(g):
    return max(g, LMIN) if g else g


class libre:
    def __enter__(self):
        _LIBRE[0] = True

    def __exit__(self, *a):
        _LIBRE[0] = False


A_WGS, E_WGS = 6378137.0, 0.0818191908426215
MM_M = 1000.0 / ESCALA
PT = 25.4 / 72.0                        # mm por punto tipográfico
MILLA = 1852.0 * MM_M                   # mm por milla náutica en el ecuador


def _merc(lat):
    s = np.sin(np.radians(lat))
    return A_WGS * (np.arctanh(s) - E_WGS * np.arctanh(E_WGS * s))


def _merc_inv(y):
    lat = np.degrees(2 * np.arctan(np.exp(y / A_WGS)) - np.pi / 2)
    for _ in range(6):
        s = np.sin(np.radians(lat))
        lat = np.degrees(2 * np.arctan(np.exp(y / A_WGS + E_WGS * np.arctanh(E_WGS * s))) - np.pi / 2)
    return lat


_YC = float(_merc(LAT_C))
_Y0 = _YC - (FY1 - FY0) / 2 / MM_M
LON_E = LON_O + math.degrees((FX1 - FX0) / MM_M / A_WGS)
LAT_S, LAT_N = float(_merc_inv(_Y0)), float(_merc_inv(_Y0 + (FY1 - FY0) / MM_M))
MARCO = box(FX0, FY0, FX1, FY1)


def P(lon, lat):
    """Longitud y latitud (grados) → milímetros en la lámina."""
    x = FX0 + np.radians(np.asarray(lon, float) - LON_O) * A_WGS * MM_M
    y = FY0 + (_merc(np.asarray(lat, float)) - _Y0) * MM_M
    return x, y


def P_inv(x, y):
    lon = LON_O + np.degrees((np.asarray(x, float) - FX0) / MM_M / A_WGS)
    lat = _merc_inv(_Y0 + (np.asarray(y, float) - FY0) / MM_M)
    return lon, lat


def a_mm(geom):
    def f(c):
        x, y = P(c[:, 0], c[:, 1])
        return np.column_stack([x, y])
    return shapely.transform(geom, f)


# ───────────────────────────── Descargas ─────────────────────────────
AGENTE = {"User-Agent": "lamina-batimetrica/1.0 (python-requests)"}
MARGEN = 0.5   # grados de más alrededor del marco


def _baja(url, destino, params=None, data=None, minimo=200):
    if destino.exists() and destino.stat().st_size >= minimo:
        return destino
    destino.parent.mkdir(parents=True, exist_ok=True)
    print(f"  descargo {destino.name}…", flush=True)
    urls = [url] if isinstance(url, str) else list(url)
    for intento in range(3 * len(urls)):
        url = urls[intento % len(urls)]
        try:
            r = (requests.post(url, data=data, headers=AGENTE, timeout=600) if data is not None
                 else requests.get(url, params=params, headers=AGENTE, timeout=600))
            if r.status_code == 404:
                return None
            r.raise_for_status()
            if len(r.content) < minimo:
                raise OSError("respuesta vacía")
            destino.write_bytes(r.content)
            return destino
        except (requests.RequestException, OSError) as e:
            print(f"    intento {intento + 1}: {e}", flush=True)
            import time
            time.sleep(10)
    sys.exit(f"No pude descargar {destino.name} de {urls}")


def descargar():
    o, e, s, n = LON_O - MARGEN, LON_E + MARGEN, LAT_S - MARGEN, LAT_N + MARGEN
    d = {}
    d["gebco"] = _baja(
        "https://dap.ceda.ac.uk/thredds/ncss/grid/bodc/gebco/global/gebco_2026/ice_surface_elevation/netcdf/"
        "GEBCO_2026.nc", CACHE / "gebco_2026.nc",
        params=dict(var="elevation", north=n, south=s, west=o, east=e, accept="netcdf"), minimo=10**6)
    caja = f"({s:.2f},{o:.2f},{n:.2f},{e:.2f})"
    op = ["https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter",
          "https://overpass.kumi.systems/api/interpreter"]
    d["costa"] = _baja(op, CACHE / "osm_costa.json", minimo=10**5,
                       data={"data": f'[out:json][timeout:180];way["natural"="coastline"]{caja};out geom;'})
    d["nombres"] = _baja(op, CACHE / "osm_nombres.json", minimo=10**4, data={"data": (
        '[out:json][timeout:180];('
        f'nwr["place"~"^(island|islet|town|village)$"]["name"]{caja};'
        f'nwr["natural"~"^(bay|cape|strait|peak|volcano|reef|shoal|rock)$"]["name"]{caja};'
        ');out center tags;')})
    d["geonames"] = _baja("https://download.geonames.org/export/dump/EC.zip", CACHE / "geonames_EC.zip", minimo=10**5)
    d["wmm"] = _baja("https://www.ncei.noaa.gov/sites/default/files/2024-12/WMM2025COF.zip", CACHE / "WMM2025COF.zip")
    d["fuentes"] = _baja("https://github.com/liberationfonts/liberation-fonts/files/7261482/"
                         "liberation-fonts-ttf-2.1.5.tar.gz", CACHE / "liberation-fonts.tar.gz", minimo=10**5)
    d["dem"] = []
    for la in range(-2, 2):
        for lo in range(-93, -89):
            nom = f"Copernicus_DSM_COG_30_{'N' if la >= 0 else 'S'}{abs(la):02d}_00_W{abs(lo):03d}_00_DEM"
            marca = CACHE / "dem" / f"{nom}.sin_tierra"
            if marca.exists():
                continue
            f = _baja(f"https://copernicus-dem-90m.s3.amazonaws.com/{nom}/{nom}.tif", CACHE / "dem" / f"{nom}.tif",
                      minimo=10**4)
            if f is None:
                marca.parent.mkdir(parents=True, exist_ok=True)
                marca.write_text("Sin tierra: no existe la tesela.\n")
            else:
                d["dem"].append((la, lo, f))
    fdir = CACHE / "fuentes"
    if not (fdir / "LiberationSerif-Regular.ttf").exists():
        fdir.mkdir(parents=True, exist_ok=True)
        with tarfile.open(d["fuentes"]) as t:
            for m in t.getmembers():
                if m.name.endswith(".ttf") and m.isfile():
                    (fdir / Path(m.name).name).write_bytes(t.extractfile(m).read())
    d["fdir"] = fdir
    return d


# ───────────────────────────── Tipografía ─────────────────────────────
FP = {}
_T2P = TextToPath()


def cargar_fuentes(fdir):
    for clave, arch in {
        "serif": "LiberationSerif-Regular", "serif_b": "LiberationSerif-Bold", "serif_i": "LiberationSerif-Italic",
        "serif_bi": "LiberationSerif-BoldItalic", "sans": "LiberationSans-Regular", "sans_b": "LiberationSans-Bold",
        "sans_i": "LiberationSans-Italic", "sans_bi": "LiberationSans-BoldItalic",
    }.items():
        FP[clave] = FontProperties(fname=str(fdir / f"{arch}.ttf"))


_medidas = {}


def medir(s, f, pt):
    """Ancho y alto (mm) de un texto."""
    k = (s, f)
    if k not in _medidas:
        w, h, _d = _T2P.get_text_width_height_descent(s, FP[f].copy(), False)
        _medidas[k] = (w / FP[f].get_size_in_points(), 0.70)
    w, h = _medidas[k]
    pt = cuerpo(pt)
    return w * pt * PT, h * pt * PT


def espaciar(s, n=1):
    return (" " * (2 * n + 1)).join((" " * n).join(p) for p in s.split(" "))


def sin_acentos(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


# ───────────────────────────── Geometría ─────────────────────────────
def chaikin(c, cerrado, veces=2):
    c = np.asarray(c, float)
    for _ in range(veces):
        if cerrado:
            p, q = c[:-1], c[1:]
            n = np.empty((2 * len(p), 2))
            n[0::2], n[1::2] = 0.75 * p + 0.25 * q, 0.25 * p + 0.75 * q
            c = np.vstack([n, n[:1]])
        else:
            p, q = c[:-1], c[1:]
            n = np.empty((2 * len(p), 2))
            n[0::2], n[1::2] = 0.75 * p + 0.25 * q, 0.25 * p + 0.75 * q
            c = np.vstack([c[:1], n, c[-1:]])
    return c


def suave(linea, sigma=1.6, paso=0.4):
    """Redondea una línea (mm): la remuestrea y promedia sus vértices a lo largo, como un trazo a mano."""
    largo = linea.length
    n = int(largo / paso)
    if n < 8:
        return linea
    c = shapely.get_coordinates(shapely.line_interpolate_point(linea, np.linspace(0, largo, n)))
    cerrado = bool(np.allclose(c[0], c[-1]))
    if cerrado:
        c = ndi.gaussian_filter1d(c[:-1], sigma / paso, axis=0, mode="wrap")
        c = np.vstack([c, c[:1]])
    else:
        ini, fin = c[0].copy(), c[-1].copy()
        c = ndi.gaussian_filter1d(c, sigma / paso, axis=0, mode="nearest")
        c[0], c[-1] = ini, fin
    return LineString(c).simplify(0.02)


def suave_pol(geom, tol=1.0):
    res = []
    for p in getattr(geom, "geoms", [geom]):
        if p.is_empty or p.geom_type != "Polygon":
            continue
        anillos = []
        for r in [p.exterior, *p.interiors]:
            anillos.append(np.asarray(suave(LineString(r.coords), tol).coords))
        q = Polygon(anillos[0], [a for a in anillos[1:] if len(a) >= 4])
        res.append(q if q.is_valid else q.buffer(0))
    return unary_union(res)


def lineas_de(geom):
    if geom.is_empty:
        return []
    if geom.geom_type == "LineString":
        return [geom]
    if geom.geom_type in ("MultiLineString", "GeometryCollection"):
        return [g for g in geom.geoms if g.geom_type == "LineString" and not g.is_empty]
    if geom.geom_type == "LinearRing":
        return [LineString(geom.coords)]
    return []


def poligonos_de(geom):
    if geom.is_empty:
        return []
    if geom.geom_type == "Polygon":
        return [geom]
    return [g for g in getattr(geom, "geoms", []) if g.geom_type == "Polygon" and not g.is_empty]


def a_path(geom):
    """Polígonos de shapely → trazado de matplotlib (exterior en un sentido, huecos en el otro)."""
    v, c = [], []
    for p in poligonos_de(geom):
        p = shapely.geometry.polygon.orient(p, 1.0)
        for r in [p.exterior, *p.interiors]:
            xy = np.asarray(r.coords)
            v.append(xy)
            c.append(np.r_[MPath.MOVETO, np.full(len(xy) - 2, MPath.LINETO), MPath.CLOSEPOLY])
    if not v:
        return None
    return MPath(np.vstack(v), np.concatenate(c))


def texto_geom(s, f, pt):
    """Texto → polígonos (mm), con el origen en la línea de base, a la izquierda."""
    pt = cuerpo(pt)
    tp = TextPath((0, 0), s, size=pt * 20, prop=FP[f])
    anillos = [Polygon(a) for a in tp.to_polygons(closed_only=True) if len(a) >= 4]
    anillos = [a if a.is_valid else a.buffer(0) for a in anillos]
    g = Polygon()
    for a in sorted(anillos, key=lambda a: -a.area):
        g = g.symmetric_difference(a)
    return affinity.scale(g, PT / 20, PT / 20, origin=(0, 0))


def avance(ch, f, pt):
    w, _h, _d = _T2P.get_text_width_height_descent(ch, FP[f].copy(), False)
    return w / FP[f].get_size_in_points() * cuerpo(pt) * PT


def texto_arco(s, f, pt, radio, centro=90.0, arriba=True, tracking=0.0):
    """Texto sobre un círculo de radio dado (mm), centrado en el ángulo «centro». Devuelve polígonos."""
    anchos = [avance(ch, f, pt) + tracking for ch in s]
    total = sum(anchos)
    piezas, pos = [], 0.0
    for ch, w in zip(s, anchos):
        medio = pos + w / 2 - total / 2
        pos += w
        if ch == " ":
            continue
        g = affinity.translate(texto_geom(ch, f, pt), -(w - tracking) / 2, 0)
        if arriba:
            ang = centro - math.degrees(medio / radio)
            g = affinity.rotate(affinity.translate(g, 0, radio), ang - 90, origin=(0, 0))
        else:
            ang = centro + math.degrees(medio / radio)
            g = affinity.rotate(affinity.translate(g, 0, -radio), ang + 90, origin=(0, 0))
        piezas.append(g)
    return unary_union(piezas)


def anillo(r_ext, r_int, n=180):
    return Point(0, 0).buffer(r_ext, n // 4).difference(Point(0, 0).buffer(r_int, n // 4))


# ───────────────────────────── Ocupación (para no pisar) ─────────────────────────────
class Ocupacion:
    """Máscaras de 0,25 mm: rótulos, líneas y tierra."""
    RES = 4

    def __init__(self):
        self.w, self.h = int(ANCHO * self.RES), int(ALTO * self.RES)
        self.texto = np.zeros((self.h, self.w), bool)
        self.lineas = np.zeros((self.h, self.w), bool)
        self.tierra = np.zeros((self.h, self.w), bool)

    def _px(self, xy):
        xy = np.asarray(xy, float)
        return np.column_stack([xy[:, 0] * self.RES, (ALTO - xy[:, 1]) * self.RES])

    def _ventana(self, pol):
        x0, y0, x1, y1 = pol.bounds
        c0, c1 = max(0, int(x0 * self.RES) - 1), min(self.w, int(x1 * self.RES) + 2)
        f0, f1 = max(0, int((ALTO - y1) * self.RES) - 1), min(self.h, int((ALTO - y0) * self.RES) + 2)
        if c1 <= c0 or f1 <= f0:
            return None
        im = Image.new("1", (c1 - c0, f1 - f0), 0)
        px = self._px(pol.exterior.coords) - [c0, f0]
        ImageDraw.Draw(im).polygon([tuple(p) for p in px], fill=1, outline=1)
        return (slice(f0, f1), slice(c0, c1)), np.asarray(im, bool)

    def choca(self, pol, capas=("texto",)):
        v = self._ventana(pol)
        if v is None:
            return True
        sl, m = v
        return any((getattr(self, c)[sl] & m).any() for c in capas)

    def fraccion(self, pol, capa="tierra"):
        v = self._ventana(pol)
        if v is None:
            return 1.0
        sl, m = v
        return float((getattr(self, capa)[sl] & m).sum()) / max(1, m.sum())

    def marcar(self, pol, capa="texto"):
        v = self._ventana(pol)
        if v is not None:
            sl, m = v
            getattr(self, capa)[sl] |= m

    def pintar(self, geoms, capa, ancho_mm=0.0):
        im = Image.new("1", (self.w, self.h), 0)
        d = ImageDraw.Draw(im)
        for g in geoms:
            for p in poligonos_de(g):
                d.polygon([tuple(q) for q in self._px(p.exterior.coords)], fill=1, outline=1)
            for ln in lineas_de(g):
                d.line([tuple(q) for q in self._px(ln.coords)], fill=1, width=max(1, int(round(ancho_mm * self.RES))))
        setattr(self, capa, getattr(self, capa) | np.asarray(im, bool))


def caja_rot(x, y, w, h, rot=0.0, margen=0.0):
    b = box(x - w / 2 - margen, y - h / 2 - margen, x + w / 2 + margen, y + h / 2 + margen)
    return affinity.rotate(b, rot, origin=(x, y)) if rot else b


# ───────────────────────────── Declinación magnética (WMM) ─────────────────────────────
def leer_wmm(zip_wmm):
    with zipfile.ZipFile(zip_wmm) as z:
        nombre = next(n for n in z.namelist() if n.endswith("WMM.COF") or n.endswith("WMM2025.COF"))
        lineas = z.read(nombre).decode().splitlines()
    epoca = float(lineas[0].split()[0])
    g, h, gd, hd = (np.zeros((13, 13)) for _ in range(4))
    for ln in lineas[1:]:
        p = ln.split()
        if len(p) < 6 or p[0].startswith("9999"):
            continue
        n, m = int(p[0]), int(p[1])
        g[n, m], h[n, m], gd[n, m], hd[n, m] = map(float, p[2:6])
    return epoca, g, h, gd, hd


def declinacion(wmm, lat, lon, anio, alt_km=0.0):
    """Declinación magnética (grados, + al este) con el Modelo Magnético Mundial."""
    epoca, g0, h0, gd, hd = wmm
    g, h = g0 + (anio - epoca) * gd, h0 + (anio - epoca) * hd
    a, b, re = 6378.137, 6356.7523142, 6371.2
    fi, lam = math.radians(lat), math.radians(lon)
    e2 = 1 - (b / a) ** 2
    nn = a / math.sqrt(1 - e2 * math.sin(fi) ** 2)
    p, z = (nn + alt_km) * math.cos(fi), (nn * (1 - e2) + alt_km) * math.sin(fi)
    r, fic = math.hypot(p, z), math.atan2(z, p)
    ct, st = math.sin(fic), math.cos(fic)      # coseno y seno de la colatitud geocéntrica
    Pn, dP = np.zeros((13, 13)), np.zeros((13, 13))
    Pn[0, 0] = 1.0
    for n in range(1, 13):
        for m in range(n + 1):
            if n == m:
                k = 1.0 if n == 1 else math.sqrt(1 - 1 / (2 * n))
                Pn[n, n] = k * st * Pn[n - 1, n - 1]
                dP[n, n] = k * (st * dP[n - 1, n - 1] + ct * Pn[n - 1, n - 1])
            else:
                d = math.sqrt(n * n - m * m)
                k2 = math.sqrt((n - 1) ** 2 - m * m) if n - 2 >= m else 0.0
                p2, dp2 = (Pn[n - 2, m], dP[n - 2, m]) if n - 2 >= m else (0.0, 0.0)
                Pn[n, m] = ((2 * n - 1) * ct * Pn[n - 1, m] - k2 * p2) / d
                dP[n, m] = ((2 * n - 1) * (ct * dP[n - 1, m] - st * Pn[n - 1, m]) - k2 * dp2) / d
    bt = bl = br = 0.0
    for n in range(1, 13):
        f = (re / r) ** (n + 2)
        for m in range(n + 1):
            c, s = math.cos(m * lam), math.sin(m * lam)
            br += (n + 1) * f * (g[n, m] * c + h[n, m] * s) * Pn[n, m]
            bt -= f * (g[n, m] * c + h[n, m] * s) * dP[n, m]
            bl += f * m * (g[n, m] * s - h[n, m] * c) * Pn[n, m] / st
    xg, yg, zg = -bt, bl, -br
    psi = fic - fi
    x = xg * math.cos(psi) - zg * math.sin(psi)
    return math.degrees(math.atan2(yg, x))


def probar_wmm(zip_wmm, wmm):
    """Compara con los valores de prueba que publica la NOAA junto a los coeficientes."""
    with zipfile.ZipFile(zip_wmm) as z:
        nombre = next(n for n in z.namelist() if n.endswith("TestValues.txt"))
        peor = 0.0
        for ln in z.read(nombre).decode().splitlines():
            if ln.startswith("#") or not ln.strip():
                continue
            a, alt, la, lo, dec = map(float, ln.split()[:5])
            peor = max(peor, abs((declinacion(wmm, la, lo, a, alt) - dec + 180) % 360 - 180))
    if peor > 0.02:
        sys.exit(f"El cálculo de la declinación no coincide con los valores de prueba de la NOAA (error {peor:.3f}°).")
    return peor


def gm(valor, signo=("E", "W")):
    """Grados decimales → «2°15′ E»."""
    m = int(round(abs(valor) * 60))
    return f"{m // 60}°{m % 60:02d}′ {signo[0] if valor >= 0 else signo[1]}"


# ───────────────────────────── Datos ─────────────────────────────
def leer_gebco(ruta):
    import netCDF4
    with netCDF4.Dataset(ruta) as d:
        z = np.asarray(d["elevation"][:], float)
        return np.asarray(d["lon"][:], float), np.asarray(d["lat"][:], float), z


def superficie_veriles(z):
    """Fondo suavizado para los veriles: poco en las laderas, mucho en los llanos (un solo fondo: no se cruzan)."""
    zc = np.minimum(z, 2.0)
    fino, grueso = ndi.gaussian_filter(zc, 2.0), ndi.gaussian_filter(zc, 10.0)
    gy, gx = np.gradient(ndi.gaussian_filter(zc, 4.0))
    w = np.clip((np.hypot(gx, gy) - 9.0) / 30.0, 0, 1)
    w = ndi.gaussian_filter(w, 3.0)
    return w * fino + (1 - w) * grueso


def tierra_osm(ruta):
    ways = json.loads(Path(ruta).read_text())["elements"]
    lineas = [LineString([(p["lon"], p["lat"]) for p in w["geometry"]]) for w in ways if len(w["geometry"]) > 1]
    pols = [a_mm(p) for p in polygonize(linemerge(lineas))]
    return [p for p in pols if p.is_valid and p.area > 0.0005]


def nombres_osm(ruta):
    res = []
    for e in json.loads(Path(ruta).read_text())["elements"]:
        t = e["tags"]
        if "name" not in t:
            continue
        lon, lat = (e["lon"], e["lat"]) if "lon" in e else (e["center"]["lon"], e["center"]["lat"])
        tipo = t.get("place") or t.get("natural")
        res.append(dict(nombre=(t.get("name:es") or t["name"]).strip(), tipo=tipo, lon=lon, lat=lat, origen="osm"))
    return res


GEONAMES_TIPOS = {"PT": "cape", "CAPE": "cape", "BAY": "bay", "COVE": "bay", "CHN": "strait", "CHNM": "strait",
                  "STRT": "strait", "RK": "rock", "RKS": "rock", "RF": "reef", "ISL": "islet", "ISLS": "islet",
                  "ANCH": "bay"}


def nombres_geonames(ruta):
    res = []
    with zipfile.ZipFile(ruta) as z:
        for r in csv.reader(io.TextIOWrapper(z.open("EC.txt"), "utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
            lat, lon = float(r[4]), float(r[5])
            if r[7] in GEONAMES_TIPOS and LAT_S < lat < LAT_N and LON_O < lon < LON_E:
                res.append(dict(nombre=r[1].strip(), tipo=GEONAMES_TIPOS[r[7]], lon=lon, lat=lat, origen="geonames"))
    return res


def leer_dem(teselas):
    import rasterio
    n = 1200
    lat_n, lon_o = 2, -93
    m = np.zeros((4 * n, 4 * n), np.float32)
    for la, lo, f in teselas:
        with rasterio.open(f) as src:
            a = src.read(1, out_shape=(n, n))
        fila, col = (lat_n - 1 - la) * n, (lo - lon_o) * n
        m[fila:fila + n, col:col + n] = np.where(np.isfinite(a), a, 0)
    lons = lon_o + (np.arange(4 * n) + 0.5) / n
    lats = lat_n - (np.arange(4 * n) + 0.5) / n
    return lons, lats[::-1].copy(), m[::-1].copy()


# Vértices de la Reserva Marina Hermandad (WGS 84), del Acuerdo Ministerial MAATE-2022-041 de Ecuador, como los
# recoge la tabla 1 de su Plan de Manejo (2023): latitud norte y longitud oeste en grados, minutos y segundos.
HERMANDAD = [((0, 0, 0.0), (92, 23, 41.799894)), ((0, 0, 0.0), (92, 33, 49.682268)),
             ((1, 30, 25.2273924), (92, 59, 34.2118896)), ((2, 39, 47.6722692), (92, 13, 5.4636924)),
             ((3, 23, 44.7659844), (89, 36, 31.6403496)), ((2, 23, 55.853682), (87, 55, 25.5407916)),
             ((1, 34, 47.330976), (90, 50, 30.4973412))]


def reservas_propias(islas):
    """Límites APROXIMADOS de las dos reservas, de trazo propio: no se toma la geometría de ninguna capa ajena.

    Reserva Marina de Galápagos: 40 millas náuticas alrededor de la envolvente de las islas, que hace de línea
    base (la legal une los puntos más salientes del archipiélago). La envolvente es convexa salvo al norte, donde
    la línea base va de Darwin a Pinta y de Pinta a Genovesa: por eso se unen dos envolventes, una sin Genovesa
    y otra sin Darwin ni Wolf. Reserva Marina Hermandad: según el texto
    de su acuerdo, del vértice 1 al 2 por el ecuador, al 3, de ahí por la línea de 60 millas hasta el 4, rectas
    al 5, al 6 y al 7, y de vuelta al 1 por el límite de la otra reserva. Devuelve también cuánto se apartan
    nuestras líneas de 40 y 60 millas de los vértices oficiales que caen sobre ellas (en millas náuticas).
    """
    (_x, y_norte), (x_o, y_s), (x_e, y_n) = P(0, 1.2), P(-90.1, 0.2), P(-89.8, 0.45)
    c = [i.representative_point() for i in islas]
    lejanas = [c[k].y > y_norte for k in range(len(islas))]                              # Darwin y Wolf
    genovesa = [x_o < c[k].x < x_e and y_s < c[k].y < y_n for k in range(len(islas))]
    base = unary_union([unary_union([i for i, g in zip(islas, genovesa) if not g]).convex_hull,
                        unary_union([i for i, l in zip(islas, lejanas) if not l]).convex_hull])
    rmg, amp = base.buffer(40 * MILLA, 48), base.buffer(60 * MILLA, 48)
    gms = lambda g: g[0] + g[1] / 60 + g[2] / 3600
    v = [Point(*P(-gms(lon), gms(lat))) for lat, lon in HERMANDAD]
    aro = LineString(amp.exterior.coords)
    s3, s4 = aro.project(v[2]), aro.project(v[3])
    a, b = min(s3, s4), max(s3, s4)
    directo = list(substring(aro, a, b).coords)
    vuelta = list(substring(aro, b, aro.length).coords) + list(substring(aro, 0, a).coords)[1:]
    arco = directo if b - a <= aro.length / 2 else vuelta
    if (s3 > s4) == (arco is directo):
        arco = arco[::-1]
    c = base.centroid
    cerco = Polygon([(p.x, p.y) for p in v[:3]] + arco + [(p.x, p.y) for p in v[3:]] + [(c.x, c.y)])
    rmh = max(poligonos_de(cerco.buffer(0).difference(rmg)), key=lambda p: p.area)
    desvio = {"RMG_40_millas": [round(rmg.exterior.distance(v[k]) / MILLA, 2) for k in (0, 6)],
              "linea_60_millas": [round(amp.exterior.distance(v[k]) / MILLA, 2) for k in (2, 3)]}
    return rmg, Polygon(rmh.exterior), desvio


# ───────────────────────────── Emblema y sellos ─────────────────────────────
def emblema_original():
    """Emblema de «Art Galápagos»: dibujo propio, a una tinta. Radio 1, con el norte arriba."""
    with libre():
        return _emblema_original()


def _emblema_original():
    piezas = [anillo(1.0, 0.955), anillo(0.93, 0.918), anillo(0.665, 0.652), anillo(0.63, 0.622)]
    piezas.append(affinity.scale(texto_arco(SELLO, "serif_b", 64, 100 * 0.735, 90, True, 2.6), 0.01, 0.01, origin=(0, 0)))
    piezas.append(affinity.scale(texto_arco("ISLAS GALÁPAGOS · ECUADOR", "serif", 34, 100 * 0.875, -90, False, 1.5),
                                 0.01, 0.01, origin=(0, 0)))
    for ang in (180, 0):   # estrellas que separan las dos leyendas
        c = (0.79 * math.cos(math.radians(ang)), 0.79 * math.sin(math.radians(ang)))
        piezas.append(Polygon([(c[0] + (0.055 if k % 2 == 0 else 0.022) * math.cos(math.radians(90 + 36 * k)),
                                c[1] + (0.055 if k % 2 == 0 else 0.022) * math.sin(math.radians(90 + 36 * k)))
                               for k in range(10)]))
    for k in range(72):    # limbo graduado
        ang = math.radians(5 * k)
        r0 = 0.585 if k % 2 else 0.565
        piezas.append(LineString([(r0 * math.cos(ang), r0 * math.sin(ang)),
                                  (0.622 * math.cos(ang), 0.622 * math.sin(ang))]).buffer(0.0045, cap_style=2))
    # rosa de los vientos de 16 puntas, con media punta llena y media en hueco, como en los grabados
    for largo, base, angs in ((0.30, 0.055, range(22, 360, 45)), (0.42, 0.085, range(45, 360, 90)),
                              (0.555, 0.12, range(0, 360, 90))):
        for ang in angs:
            ang += 0.5 if largo == 0.30 else 0.0
            punta = Polygon([(0, 0), (base, base), (0, largo)])
            hueco = Polygon([(0, 0), (-base, base), (0, largo)])
            hueco = hueco.difference(hueco.buffer(-0.011))
            piezas += [affinity.rotate(punta, ang, origin=(0, 0)), affinity.rotate(hueco, ang, origin=(0, 0))]
    piezas.append(anillo(0.075, 0.058))
    return unary_union([p for p in piezas if not p.is_empty])


def escribir_svg(geom, ruta, lado=400):
    k = lado / 2 * 0.97
    d = []
    for p in poligonos_de(geom):
        p = shapely.geometry.polygon.orient(p, 1.0)
        for r in [p.exterior, *p.interiors]:
            c = np.asarray(r.coords)[:-1]
            d.append("M" + " L".join(f"{lado / 2 + x * k:.2f},{lado / 2 - y * k:.2f}" for x, y in c) + " Z")
    ruta.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<!-- Emblema de «Art Galápagos» para la lámina batimétrica: dibujo original, a una tinta.\n'
        '     Lo genera arte-mapas/carta-nautica/carta_nautica.py si este archivo no existe. Para usar otro emblema,\n'
        '     reemplaza este archivo por un SVG de trazados con relleno (textos convertidos a curvas).\n'
        '     SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya. Apache 2.0. -->\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {lado} {lado}" width="{lado}" height="{lado}">\n'
        f'  <path fill="#211d1a" fill-rule="evenodd" d="{" ".join(d)}"/>\n</svg>\n', encoding="utf-8")


_NUM = re.compile(r"[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?")


def _matriz(tr):
    m = np.eye(3)
    for nombre, args in re.findall(r"(\w+)\s*\(([^)]*)\)", tr or ""):
        a = [float(v) for v in _NUM.findall(args)]
        t = np.eye(3)
        if nombre == "matrix" and len(a) == 6:
            t = np.array([[a[0], a[2], a[4]], [a[1], a[3], a[5]], [0, 0, 1]])
        elif nombre == "translate":
            t[0, 2], t[1, 2] = a[0], (a[1] if len(a) > 1 else 0)
        elif nombre == "scale":
            t[0, 0], t[1, 1] = a[0], (a[1] if len(a) > 1 else a[0])
        elif nombre == "rotate":
            c, s = math.cos(math.radians(a[0])), math.sin(math.radians(a[0]))
            r = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
            if len(a) == 3:
                t1, t2 = np.eye(3), np.eye(3)
                t1[0, 2], t1[1, 2], t2[0, 2], t2[1, 2] = a[1], a[2], -a[1], -a[2]
                r = t1 @ r @ t2
            t = r
        m = m @ t
    return m


def _trazado_svg(d):
    """Atributo «d» de un <path> → vértices y códigos de matplotlib (M L H V C S Q T Z; sin arcos)."""
    fichas = re.findall(r"[MmLlHhVvCcSsQqTtZzAa]|" + _NUM.pattern, d)
    v, c, i, cmd = [], [], 0, None
    act, ini, ctrl = np.zeros(2), np.zeros(2), None

    def num():
        nonlocal i
        i += 1
        return float(fichas[i - 1])
    while i < len(fichas):
        if fichas[i].isalpha():
            cmd = fichas[i]
            i += 1
            if cmd in "Zz":
                v.append(ini.copy()); c.append(MPath.CLOSEPOLY)
                act, ctrl = ini.copy(), None
                continue
        if cmd in "Aa":
            raise ValueError("El emblema SVG tiene arcos (A): conviértelos a curvas al exportar.")
        rel = cmd.islower()
        base = act if rel else np.zeros(2)
        k = cmd.upper()
        if k == "M":
            act = base + [num(), num()]
            ini = act.copy()
            v.append(act.copy()); c.append(MPath.MOVETO)
            cmd, ctrl = ("l" if rel else "L"), None
        elif k == "L":
            act = base + [num(), num()]
            v.append(act.copy()); c.append(MPath.LINETO); ctrl = None
        elif k == "H":
            act = np.array([(act[0] if rel else 0) + num(), act[1]])
            v.append(act.copy()); c.append(MPath.LINETO); ctrl = None
        elif k == "V":
            act = np.array([act[0], (act[1] if rel else 0) + num()])
            v.append(act.copy()); c.append(MPath.LINETO); ctrl = None
        elif k in "CS":
            p1 = (2 * act - ctrl[1] if ctrl and ctrl[0] == "C" else act.copy()) if k == "S" else base + [num(), num()]
            p2 = base + [num(), num()]
            p3 = base + [num(), num()]
            v += [p1, p2, p3]; c += [MPath.CURVE4] * 3
            act, ctrl = p3.copy(), ("C", p2)
        elif k in "QT":
            p1 = (2 * act - ctrl[1] if ctrl and ctrl[0] == "Q" else act.copy()) if k == "T" else base + [num(), num()]
            p2 = base + [num(), num()]
            v += [p1, p2]; c += [MPath.CURVE3] * 2
            act, ctrl = p2.copy(), ("Q", p1)
        else:
            raise ValueError(f"Orden SVG no reconocida: {cmd}")
    return np.array(v), c


def leer_svg(ruta):
    """Lee un SVG de trazados con relleno y lo devuelve como trazados en un círculo de radio 1 (norte arriba)."""
    raiz = ET.parse(ruta).getroot()
    vb = [float(x) for x in _NUM.findall(raiz.get("viewBox") or "")]
    if len(vb) != 4:
        vb = [0, 0, float(_NUM.findall(raiz.get("width", "100"))[0]), float(_NUM.findall(raiz.get("height", "100"))[0])]
    cx, cy, k = vb[0] + vb[2] / 2, vb[1] + vb[3] / 2, max(vb[2], vb[3]) / 2
    trazados = []

    def anda(nodo, m):
        m = m @ _matriz(nodo.get("transform"))
        etiqueta = nodo.tag.split("}")[-1]
        estilo = dict(p.split(":", 1) for p in (nodo.get("style") or "").split(";") if ":" in p)
        if etiqueta == "path" and (nodo.get("fill") or estilo.get("fill", "")).strip() != "none":
            v, c = _trazado_svg(nodo.get("d", ""))
            if len(v):
                h = np.column_stack([v, np.ones(len(v))]) @ m.T
                trazados.append(MPath(np.column_stack([(h[:, 0] - cx) / k, -(h[:, 1] - cy) / k]), c))
        elif etiqueta in ("defs", "clipPath", "mask", "metadata"):
            return
        for hijo in nodo:
            anda(hijo, m)
    anda(raiz, np.eye(3))
    if not trazados:
        raise ValueError(f"{ruta} no tiene trazados con relleno.")
    return trazados


def gastar(geom, semilla, motas=9.0, calvas=0.012):
    """Tinta irregular de sello de caucho: le quita motas y calvas al dibujo (sigue siendo vectorial)."""
    rng = np.random.default_rng(semilla)
    x0, y0, x1, y1 = geom.bounds
    area = (x1 - x0) * (y1 - y0)
    quita = []
    for _ in range(int(area * calvas) + 2):          # zonas donde el sello apoyó menos
        cx, cy, r = rng.uniform(x0, x1), rng.uniform(y0, y1), rng.uniform(2.5, 6.5)
        for _ in range(int(55 * r)):
            a, d = rng.uniform(0, 2 * math.pi), abs(rng.normal(0, r * 0.55))
            quita.append(Point(cx + d * math.cos(a), cy + d * math.sin(a)).buffer(rng.uniform(0.05, 0.3), 2))
    for _ in range(int(area * motas)):               # grano fino por todo el sello
        quita.append(Point(rng.uniform(x0, x1), rng.uniform(y0, y1)).buffer(abs(rng.normal(0.035, 0.05)) + 0.02, 2))
    res = geom.difference(unary_union(quita))
    return res.buffer(-0.02).buffer(0.02)


def sello_rectangular():
    """Sello de caucho rectangular (mm, centrado en el origen)."""
    with libre():
        return _sello_rectangular()


def _sello_rectangular():
    t = texto_geom(SELLO, "sans_b", 30)
    x0, y0, x1, y1 = t.bounds
    t = affinity.translate(t, -(x0 + x1) / 2, -(y0 + y1) / 2 + 2.6)
    sub = texto_geom(espaciar("ISLAS GALÁPAGOS · ECUADOR"), "sans_b", 8.6)
    a0, b0, a1, b1 = sub.bounds
    sub = affinity.translate(sub, -(a0 + a1) / 2, -(b0 + b1) / 2 - 7.2)
    w, h = (x1 - x0) / 2 + 6.5, 13.5
    marco = box(-w, -h, w, h).buffer(1.6).difference(box(-w, -h, w, h).buffer(0.5))
    filete = box(-w + 1.5, -h + 1.5, w - 1.5, h - 1.5)
    filete = filete.difference(filete.buffer(-0.35))
    return unary_union([t, sub, marco, filete])


def sello_redondo(con_lema=True):
    """Sello de caucho redondo (mm, centrado en el origen)."""
    with libre():
        return _sello_redondo(con_lema)


def _sello_redondo(con_lema):
    r = 23.0
    piezas = [anillo(r, r - 1.1), anillo(r - 1.9, r - 2.25), anillo(r - 9.6, r - 9.95)]
    piezas.append(texto_arco(SELLO, "sans_b", 15.5, r - 7.6, 90, True, 0.55))
    piezas.append(texto_arco("ISLAS GALÁPAGOS · ECUADOR", "sans_b", 8.6, r - 4.7, -90, False, 0.45))
    for ang in (180, 0):
        c = ((r - 5.8) * math.cos(math.radians(ang)), (r - 5.8) * math.sin(math.radians(ang)))
        piezas.append(Polygon([(c[0] + (1.5 if k % 2 == 0 else 0.6) * math.cos(math.radians(90 + 36 * k)),
                                c[1] + (1.5 if k % 2 == 0 else 0.6) * math.sin(math.radians(90 + 36 * k)))
                               for k in range(10)]))
    for txt, f, pt, y in (("EDICIÓN", "sans_b", 9.5, 4.3), (str(ANIO), "sans_b", 21, -3.6), ("LÁMINA ARTÍSTICA", "sans_b", 5.6, -8.6)):
        if txt.startswith("LÁMINA") and not con_lema:
            continue
        g = texto_geom(txt, f, pt)
        a0, b0, a1, b1 = g.bounds
        piezas.append(affinity.translate(g, -(a0 + a1) / 2, y - (b0 + b1) / 2))
    piezas += [box(-9.5, 0.2, 9.5, 0.55), box(-9.5, -6.6, 9.5, -6.25)]
    return unary_union(piezas)


# ───────────────────────────── La carta ─────────────────────────────
class Carta:
    def __init__(self, datos, con_reservas=True):
        self.d = datos
        self.con_reservas = con_reservas
        self.oc = Ocupacion()
        self.fig = plt.figure(figsize=(ANCHO / 25.4, ALTO / 25.4))
        self.ax = self.fig.add_axes([0, 0, 1, 1])
        self.ax.set_xlim(0, ANCHO)
        self.ax.set_ylim(0, ALTO)
        self.ax.axis("off")
        self.fig.patch.set_facecolor(PAPEL)
        self.huecos = []       # cajas de rótulos que cortan veriles y curvas
        self.pendientes = []   # textos por dibujar: (x, y, s, fuente, pt, color, rot)
        self.resumen = {}

    # ── primitivas ──
    def texto(self, x, y, s, f, pt, color=TINTA, rot=0.0, ha="center", va="center", z=30):
        pt = cuerpo(pt)
        _CUERPOS.append(pt)
        self.ax.text(x, y, s, fontproperties=FP[f], fontsize=pt, color=color, rotation=rot, ha=ha, va=va,
                     rotation_mode="anchor", zorder=z)

    def rotulo(self, x, y, s, f, pt, color=TINTA, rot=0.0, margen=0.35, hueco=True, z=30):
        """Texto centrado en (x, y) que reserva su sitio."""
        w, h = medir(s, f, pt)
        c = caja_rot(x, y, w, h * 1.25, rot, margen)
        self.oc.marcar(c)
        if hueco:
            self.huecos.append(caja_rot(x, y, w, h * 1.25, rot, 0.25))
        self.texto(x, y, s, f, pt, color, rot, z=z)

    def cabe(self, x, y, s, f, pt, rot=0.0, margen=0.5, capas=("texto",)):
        w, h = medir(s, f, pt)
        c = caja_rot(x, y, w, h * 1.25, rot, margen)
        if not MARCO.buffer(-1.5).contains(c):
            return None
        return None if self.oc.choca(c, capas) else c

    def relleno(self, geom, color, z, borde=None, grosor=0.0):
        p = a_path(geom)
        if p is not None:
            self.ax.add_patch(PathPatch(p, facecolor=color, edgecolor=borde or "none", linewidth=grosor_min(grosor), zorder=z,
                                        joinstyle="round"))

    def lineas(self, geoms, color, grosor, z, estilo="solid"):
        segs = [np.asarray(l.coords) for g in geoms for l in lineas_de(g)]
        if segs:
            self.ax.add_collection(LineCollection(segs, colors=color, linewidths=grosor_min(grosor), zorder=z, linestyles=estilo,
                                                  capstyle="round", joinstyle="round"))

    # ── preparación ──
    def preparar(self):
        d = self.d
        print("Tierra y costa (OpenStreetMap)…", flush=True)
        self.islas = tierra_osm(d["costa"])
        self.tierra = unary_union(self.islas)
        self.oc.pintar([self.tierra], "tierra")

        print("Batimetría y veriles (GEBCO_2026)…", flush=True)
        lons, lats, z = leer_gebco(d["gebco"])
        self.lons, self.lats, self.z = lons, lats, z
        zs = superficie_veriles(z)
        self.zs = zs
        fino = ndi.zoom(zs, 2, order=3)
        lf = np.linspace(lons[0], lons[-1], fino.shape[1])
        tf = np.linspace(lats[0], lats[-1], fino.shape[0])
        gen = contourpy.contour_generator(x=lf, y=tf, z=fino, line_type=contourpy.LineType.Separate,
                                          fill_type=contourpy.FillType.OuterOffset)
        # tinta azul: fondo de menos de 200 m, unido a una franja mínima alrededor de toda tierra
        pts, offs = gen.filled(-200.0, 1e6)
        pols = []
        for p, o in zip(pts, offs):
            x, y = P(p[:, 0], p[:, 1])
            xy = np.column_stack([x, y])
            an = [xy[o[i]:o[i + 1]] for i in range(len(o) - 1)]
            if len(an[0]) >= 4:
                q = Polygon(an[0], [a for a in an[1:] if len(a) >= 4])
                pols.append(q if q.is_valid else q.buffer(0))
        somero = unary_union(pols + [self.tierra.buffer(0.9)])
        somero = suave_pol(somero.buffer(0.5).buffer(-0.5), 0.9)
        somero = unary_union([somero, self.tierra.buffer(0.55)])
        somero = unary_union([p for p in poligonos_de(somero) if p.area > 1.2])
        somero = unary_union([Polygon(p.exterior, [h for h in p.interiors if Polygon(h).area > 3.0])
                              for p in poligonos_de(somero)])
        self.somero = somero.intersection(MARCO)
        self.veriles = {200: [l for p in poligonos_de(somero) for l in
                              lineas_de(unary_union([LineString(r.coords) for r in [p.exterior, *p.interiors]])
                                        .intersection(MARCO))]}
        for nivel in VERILES[1:]:
            ls = []
            for c in gen.lines(-float(nivel)):
                x, y = P(c[:, 0], c[:, 1])
                ln = LineString(np.column_stack([x, y]))
                cerrado = np.allclose(c[0], c[-1])
                if ln.length < (30.0 if cerrado else 12.0):
                    continue
                ls += lineas_de(suave(ln, 2.2).intersection(MARCO))
            self.veriles[nivel] = [l for l in ls if l.length > 2.0]

        print("Relieve en tierra (Copernicus GLO-90)…", flush=True)
        dl, dt, dem = leer_dem(d["dem"])
        self.dem = (dl, dt, dem)
        ds = ndi.gaussian_filter(dem, 2.2)
        gd = contourpy.contour_generator(x=dl, y=dt, z=ds, line_type=contourpy.LineType.Separate)
        self.curvas = {}
        dentro = self.tierra.buffer(-0.15)
        for nivel in range(200, 1800, 200):
            ls = []
            for c in gen_lineas(gd, nivel):
                x, y = P(c[:, 0], c[:, 1])
                ln = LineString(np.column_stack([x, y]))
                if ln.length < 3.0:
                    continue
                ls += [l for l in lineas_de(suave(ln, 0.35, 0.2).intersection(dentro)) if l.length > 1.5]
            if ls:
                self.curvas[nivel] = ls

        if self.con_reservas:
            self.rmg, self.rmh, self.resumen["reservas_desvio_millas"] = reservas_propias(self.islas)
        else:
            self.rmg = self.rmh = None
        self.wmm = leer_wmm(d["wmm"])
        self.resumen["wmm_error_prueba_grados"] = round(probar_wmm(d["wmm"], self.wmm), 4)

    # ── fondo, mar y tierra ──
    def dibujar_base(self):
        self.relleno(box(0, 0, ANCHO, ALTO), PAPEL, 0)
        self.relleno(self.somero, AZUL, 2)
        self.relleno(self.tierra.intersection(MARCO), OCRE, 8, OCRE_BORDE, 0.45)

    def dibujar_reticula(self):
        ls = []
        for lon in range(math.ceil(LON_O), math.floor(LON_E) + 1):
            x, _ = P(lon, 0)
            ls.append(LineString([(x, FY0), (x, FY1)]))
        for lat in range(math.ceil(LAT_S), math.floor(LAT_N) + 1):
            _, y = P(0, lat)
            ls.append(LineString([(FX0, y), (FX1, y)]))
        self.reticula = ls

    # ── reservas marinas ──
    def dibujar_reservas(self):
        self.limites = []
        if not self.con_reservas:
            return
        for pol, sigla, nombre, marcas in ((self.rmg, "RMG", "RESERVA MARINA DE GALÁPAGOS", True),
                                           (self.rmh, "RMH", "RESERVA MARINA HERMANDAD", False)):
            if pol is None:
                continue
            pol = pol.simplify(0.05)
            tapa = unary_union(self.huecos)     # cartela, notas y sellos interrumpen el límite
            borde = LineString(pol.exterior.coords).difference(tapa)
            franja = pol.difference(pol.buffer(-2.6)).intersection(MARCO).difference(tapa)
            if sigla == "RMH" and self.rmg is not None:
                franja = franja.difference(self.rmg.buffer(0.3))
                borde = borde.difference(self.rmg.buffer(0.3))
            self.relleno(franja, ROSA, 3)
            visibles = lineas_de(borde.intersection(MARCO))
            self.lineas(visibles, MAGENTA, 0.75, 14, estilo=(0, (7, 2.6)))
            self.limites += visibles
            if marcas:   # rayitas hacia dentro, como en los límites de zona de las cartas
                ticks = []
                for ln in visibles:
                    for s in np.arange(4.0, ln.length, 8.0):
                        a, b = ln.interpolate(s - 0.2), ln.interpolate(s + 0.2)
                        nx, ny = -(b.y - a.y), (b.x - a.x)
                        n = math.hypot(nx, ny) or 1
                        p = ln.interpolate(s)
                        q = Point(p.x + nx / n * 1.5, p.y + ny / n * 1.5)
                        if not pol.contains(q):
                            q = Point(p.x - nx / n * 1.5, p.y - ny / n * 1.5)
                        ticks.append(LineString([(p.x, p.y), (q.x, q.y)]))
                self.lineas(ticks, MAGENTA, 0.6, 14)
            # rótulos a lo largo del límite, por dentro
            for ln in visibles:
                if ln.length < 120:
                    continue
                n = max(1, int(ln.length // (420 * razon(9.5))))
                for k in range(n):
                    self._rotulo_en_linea(ln, ln.length * (k + 0.5) / n, f"{sigla} (ver nota)", "sans_i", 9.5, pol)
            self.resumen[f"limite_{sigla}"] = ("trazo propio: 40 millas desde la envolvente de las islas" if marcas
                                               else "trazo propio: vértices del Acuerdo Ministerial MAATE-2022-041")

    def _rotulo_en_linea(self, ln, s0, txt, f, pt, pol, separa=3.6):
        w, h = medir(txt, f, pt)
        for ds in [0, 15, -15, 30, -30, 50, -50, 75, -75, 100, -100]:
            s = s0 + ds
            if s - w < 0 or s + w > ln.length:
                continue
            a, m, b = ln.interpolate(s - w / 2), ln.interpolate(s), ln.interpolate(s + w / 2)
            if LineString([(a.x, a.y), (b.x, b.y)]).distance(m) > 0.5:
                continue
            ang = math.degrees(math.atan2(b.y - a.y, b.x - a.x))
            if ang > 90 or ang < -90:
                ang = (ang + 180) % 360
                ang = ang - 360 if ang > 90 else ang
            nx, ny = -math.sin(math.radians(ang)), math.cos(math.radians(ang))
            for signo in (1, -1):
                x, y = m.x + signo * nx * separa, m.y + signo * ny * separa
                if pol.contains(Point(x, y)):
                    break
            if self.cabe(x, y, txt, f, pt, ang):
                self.rotulo(x, y, txt, f, pt, MAGENTA, ang)
                return True
        return False

    # ── cartela, notas y sellos ──
    def dibujar_cartela(self):
        rc = razon(6.6)
        semi = max(106.0, 53.0 * rc + 6)
        cx = FX0 + max(152.0, semi + 14)
        y = FY1 - 30
        # emblema (su letra menor mide 7,1 pt con radio 21)
        r = 21.0 * max(1.0, PMIN / 7.1)
        self._emblema(cx, y - r, r)
        self.sellos = {"emblema": Point(cx, y - r).buffer(r + 7)}
        self.oc.marcar(Point(cx, y - r).buffer(r + 2))
        self.huecos.append(Point(cx, y - r).buffer(r + 1.2))
        y -= 2 * r + 9
        for txt, f, pt, salto in (("AMÉRICA DEL SUR", "serif_b", 13, 7.4), ("REPÚBLICA DEL ECUADOR", "serif_b", 17, 10.5),
                                  ("ARCHIPIÉLAGO DE GALÁPAGOS", "serif_b", 30, 11.5)):
            y -= salto * (razon(pt) - 1) * 0.5
            self.rotulo(cx, y, txt, f, pt, margen=1.2)
            y -= salto * (1 + (razon(pt) - 1) * 0.5)
        y -= 0.5
        parrafo = ("Lámina batimétrica de la edición «Art Galápagos», compuesta con el oficio de las",
                   "cartas náuticas a partir de datos abiertos: batimetría de la rejilla GEBCO_2026",
                   "(15 segundos de arco); línea de costa y topónimos de OpenStreetMap y GeoNames;",
                   "relieve de Copernicus DEM; límites aproximados de las reservas marinas.")
        for txt in (parrafo if rc < 1.5 else ()):   # en los formatos pequeños las fuentes van solo en las notas
            self.rotulo(cx, y, txt, "serif", 6.6, margen=0.8)
            y -= 3.35 * rc
        y -= 3.4 * rc
        for txt, f, pt, salto in (
                ("SONDAS EN METROS", "serif_b", 9.5, 4.3),
                ("Profundidades de la rejilla, referidas al nivel medio del mar", "serif", 6.6, 3.3),
                (f"Veriles de {', '.join(str(v) for v in VERILES[:-1])} y {VERILES[-1]} metros", "serif", 6.6, 6.2),
                ("ALTURAS EN METROS SOBRE EL NIVEL MEDIO DEL MAR", "serif_b", 8, 3.9),
                ("Intervalo de las curvas de nivel: 200 metros", "serif", 6.6, 6.6),
                ("PROYECCIÓN MERCATOR", "serif_b", 9.5, 4.6),
                ("DATUM WGS 84", "serif_b", 9.5, 4.9),
                (f"ESCALA 1:{round(ESCALA / K, -3):,.0f}".replace(",", " ") + f" en la latitud media {gm(LAT_C, ('N', 'S'))}",
                 "serif_b", 9.5, 7.4),
                ("NO APTO PARA LA NAVEGACIÓN", "serif_b", 9.5, 4.2),
                ("Lámina decorativa elaborada con datos abiertos.", "serif_i", 7.4, 0)):
            if rc >= 2.2 and txt.startswith(("Profundidades", "Veriles", "Intervalo")):
                y -= salto * 0.6          # en A3 la cartela va sin las líneas menores, para no tapar el mapa
                continue
            self.rotulo(cx, y, txt, f, pt, MAGENTA if "NAVEGACIÓN" in txt or "decorativa" in txt else TINTA, margen=0.8)
            y -= salto * razon(pt)
        y = self._escalas(cx, y - 15 * razon(6.2))
        self.reservar(box(cx - semi, y + 4, cx + semi, FY1 - 4))

    def reservar(self, zona):
        """Deja un bloque en papel limpio: ni sondas ni rótulos, y los veriles se cortan."""
        self.oc.marcar(zona)
        self.huecos.append(zona)

    def _emblema(self, cx, cy, r, color=TINTA, z=40):
        if not EMBLEMA_SVG.exists():
            escribir_svg(emblema_original(), EMBLEMA_SVG)
            print(f"  emblema dibujado en {EMBLEMA_SVG}", flush=True)
        for p in leer_svg(EMBLEMA_SVG):
            self.ax.add_patch(PathPatch(MPath(p.vertices * r + [cx, cy], p.codes), facecolor=color, edgecolor="none",
                                        zorder=z))

    def _escalas(self, cx, y):
        """Escalas gráficas en millas náuticas y kilómetros (en el ecuador)."""
        km = 1000.0 * MM_M
        for unidad, paso, n, sub, mm, rot in (("MILLAS NÁUTICAS", 10, 6, 10, MILLA, "millas"),
                                              ("KILÓMETROS", 20, 5, 10, km, "km"))[:1 if razon(6.6) >= 2.2 else 2]:
            largo = paso * n * mm
            x0 = cx - (largo - paso * mm) / 2
            alto = 1.25
            self.relleno(box(x0 - paso * mm, y, x0 + largo, y + alto), PAPEL, 31, TINTA, 0.45)
            for k in range(n):
                if k % 2 == 0:
                    self.relleno(box(x0 + k * paso * mm, y, x0 + (k + 1) * paso * mm, y + alto), TINTA, 32)
            for k in range(sub):
                if k % 2 == 0:
                    a = x0 - paso * mm + k * paso * mm / sub
                    self.relleno(box(a, y, a + paso * mm / sub, y + alto), TINTA, 32)
            for k in range(n + 1):
                self.texto(x0 + k * paso * mm, y + alto + 0.9, str(k * paso), "serif", 6.2, va="bottom")
            self.texto(x0 - paso * mm, y + alto + 0.9, str(paso), "serif", 6.2, va="bottom")
            self.texto(cx, y - 1.1, unidad, "serif", 6.2, va="top")
            y -= 12.5 * razon(6.2)
        return y

    def dibujar_notas(self):
        rn = razon(7.4)
        x = FX0 + 14
        ancho = 150.0 * math.sqrt(rn)
        notas = [
            ("RESERVA MARINA DE GALÁPAGOS (RMG)", TINTA,
             "Creada en 1998. Se extiende 40 millas náuticas mar afuera de la línea base que une los puntos más "
             "salientes del archipiélago. Límite APROXIMADO, de trazo propio: 40 millas alrededor de la envolvente de "
             "las islas. Va en magenta, con las rayas hacia el interior."),
            ("RESERVA MARINA HERMANDAD (RMH)", TINTA,
             "Creada en 2022. Añade unos 60 000 km² de aguas protegidas al norte y al nordeste de la RMG, sobre la "
             "ruta de las especies migratorias hacia la isla del Coco. Límite APROXIMADO, de trazo propio, a partir "
             "de los vértices del Acuerdo Ministerial MAATE-2022-041."),
            ("SONDAS Y VERILES", TINTA,
             "Las profundidades salen de la rejilla GEBCO_2026, que une sondeos reales con fondos estimados desde "
             "satélite: lejos de las islas son aproximadas. Los veriles se han suavizado para la lámina."),
            ("ALTURAS", TINTA,
             "Curvas de nivel cada 200 metros y cotas de las cumbres tomadas de Copernicus DEM GLO-90."),
            ("DECLINACIÓN MAGNÉTICA", TINTA,
             f"Calculada para {ANIO} con el Modelo Magnético Mundial WMM2025 (NOAA NCEI y British Geological Survey). "
             "Las rosas llevan el norte verdadero por fuera y el magnético por dentro."),
            ("PRECAUCIÓN", MAGENTA,
             "NO APTO PARA LA NAVEGACIÓN. Lámina decorativa elaborada con datos abiertos. No es una carta oficial "
             "ni la reemplaza: para navegar se usan las cartas náuticas oficiales vigentes y sus avisos."),
            ("FUENTES Y LICENCIAS", TINTA,
             "Batimetría: GEBCO Compilation Group (2026), GEBCO_2026 Grid, doi:10.5285/4f68d5c7-45eb-f999-e063-"
             "7086abc036fa; dominio público. Costa, islas y topónimos: © colaboradores de OpenStreetMap, licencia "
             "ODbL 1.0 (openstreetmap.org/copyright). Topónimos: GeoNames (geonames.org), CC BY 4.0. Relieve: Copernicus DEM GLO-90, © DLR e.V. 2010-2014 y "
             "© Airbus Defence and Space GmbH 2014-2018, facilitado bajo COPERNICUS por la Unión Europea y la ESA; "
             "todos los derechos reservados. Reservas marinas: límites aproximados, de trazo propio (Art Galápagos); "
             "Hermandad, con los vértices del Acuerdo Ministerial MAATE-2022-041 (Ecuador). Declinación: WMM2025, dominio público. Tipografía: Liberation, SIL OFL 1.1."),
        ]
        if not self.con_reservas:
            notas = [n for n in notas if "RESERVA" not in n[0]]
            notas[-1] = (notas[-1][0], notas[-1][1], re.sub(r" Reservas marinas:.*?\(Ecuador\)\.", "", notas[-1][2]))
        if rn > 1.6:   # en los formatos pequeños solo caben las notas imprescindibles
            notas = [n for n in notas if n[0].startswith(("RESERVA", "PRECAUCIÓN", "FUENTES"))]
        pt, inter, salto_t, salto_n = 7.4, 3.65 * rn, 4.8 * rn, 4.2 * rn
        partidas = [(t, c, partir(txt, "serif", pt, ancho)) for t, c, txt in notas]
        alto = sum(salto_t + inter * len(ls) + salto_n for _t, _c, ls in partidas)
        y = y_ini = FY0 + 12 + alto
        for titulo, color, ls in partidas:
            self.texto(x + ancho / 2, y, titulo, "serif_b", 8.8, color)
            y -= salto_t
            for linea, ultima in ls:
                self._justificada(x, y, linea, "serif", pt, ancho, color if titulo == "PRECAUCIÓN" else TINTA, ultima)
                y -= inter
            y -= salto_n
        self.reservar(box(FX0 + 1.5, FY0 + 1.5, x + ancho + 5, y_ini + 6 * rn))

    def _justificada(self, x, y, linea, f, pt, ancho, color, ultima):
        palabras = linea.split(" ")
        if ultima or len(palabras) < 3:
            self.texto(x, y, linea, f, pt, color, ha="left", va="baseline")
            return
        anchos = [medir(p, f, pt)[0] for p in palabras]
        hueco = (ancho - sum(anchos)) / (len(palabras) - 1)
        cx = x
        for p, w in zip(palabras, anchos):
            self.texto(cx, y, p, f, pt, color, ha="left", va="baseline")
            cx += w + hueco

    def dibujar_sellos(self):
        # sello de edición, para numerar y firmar a mano
        # Cada sello se dibuja a su tamaño de B0 y se agranda entero lo que haga falta para que su letra menor
        # llegue al mínimo del formato.
        con_emblema = PMIN / 5.2 <= 1.25    # el emblema pequeño (orla de 5,2 pt) solo si basta agrandar poco
        e = max(1.0, PMIN / (5.2 if con_emblema else 9.0))   # sin él, la letra menor del sello mide 9 pt
        con_lema = PMIN / 5.6 < 1.3         # el lema menudo del sello redondo solo en los formatos grandes
        er = max(1.0, PMIN / (5.6 if con_lema else 8.6))
        ec = max(1.0, PMIN / 8.6)           # sello rectangular: 8.6 pt
        rr = 23.0 * er
        w, h = 132.0 * e, 46.0 * e
        cx = min(FX0 + 612.0, FX1 - 28 - 2 * rr - 14 - w / 2)
        cy = FY0 + 35 + h / 2
        caja = box(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
        marco = caja.buffer(1.2 * e, join_style=1).difference(caja.buffer(0.55 * e, join_style=1))
        filete = caja.buffer(-1.2 * e).difference(caja.buffer(-1.45 * e))
        self.relleno(unary_union([marco, filete]), MAGENTA, 33)
        tx = cx + (17 * e if con_emblema else 0)
        if con_emblema:
            self._emblema(cx - w / 2 + 21 * e, cy, 15.5 * e, MAGENTA, 33)
        with libre():
            self.texto(tx, cy + 15.2 * e, espaciar(SELLO), "serif_b", 13 * e, MAGENTA)
            self.texto(tx, cy + 9.0 * e, f"LÁMINA BATIMÉTRICA · EDICIÓN {ANIO}", "serif", 9 * e, MAGENTA)
            self.relleno(box(tx - 44 * e, cy + 5.7 * e, tx + 44 * e, cy + 5.9 * e), MAGENTA, 33)
            self.texto(tx - 44 * e, cy - 2.0 * e, "Ejemplar n.º", "serif_i", 9 * e, MAGENTA, ha="left", va="baseline")
            self.texto(tx + 9 * e, cy - 2.0 * e, "/", "serif", 12 * e, MAGENTA, va="baseline")
            self.texto(tx - 44 * e, cy - 14.0 * e, "Firma", "serif_i", 9 * e, MAGENTA, ha="left", va="baseline")
        for a, b, yy in ((tx - 22 * e, tx + 6 * e, cy - 2.6 * e), (tx + 12 * e, tx + 44 * e, cy - 2.6 * e),
                         (tx - 32 * e, tx + 44 * e, cy - 14.6 * e)):
            self.lineas([LineString([(a, yy), (b, yy)])], MAGENTA, 0.5, 33, estilo=(0, (0.6, 1.8)))
        self.reservar(caja.buffer(3.5 * e))
        self.sellos["edicion"] = caja.buffer(6 * e)
        # sellos de caucho, algo girados y con la tinta irregular
        centro = (cx + w / 2 + 14 + rr, FY0 + 38 + rr)
        c = affinity.rotate(gastar(sello_redondo(con_lema), 11, motas=7.0), 13, origin=(0, 0))
        c = affinity.translate(affinity.scale(c, er, er, origin=(0, 0)), *centro)
        self.relleno(c, INDIGO, 45)
        self.reservar(Point(*centro).buffer(rr + 3))
        self.sellos["caucho_redondo"] = box(*c.bounds).buffer(6)
        r = affinity.rotate(gastar(sello_rectangular(), 7), -11, origin=(0, 0))
        r = affinity.scale(r, ec, ec, origin=(0, 0))
        ancho_r = r.bounds[2] - r.bounds[0]
        r = affinity.translate(r, min(FX0 + 372.0, cx - w / 2 - 16 - ancho_r / 2), FY0 + 22 + (r.bounds[3] - r.bounds[1]) / 2)
        sitio = r.minimum_rotated_rectangle.buffer(2.5)
        if not self.oc.choca(sitio):        # si no cabe junto a las notas, la lámina lleva solo el redondo
            self.relleno(r, TINTA, 45)
            self.reservar(sitio)
            self.sellos["caucho_rectangular"] = box(*r.bounds).buffer(6)

    # ── rosas náuticas ──
    def dibujar_rosas(self):
        self.resumen["declinacion"] = []
        for lon, lat, radio in ((-88.03, 0.2, 45.0), (-91.72, -2.36, 45.0), (-88.5, -2.6, 45.0)):
            cx, cy = (float(v) for v in P(lon, lat))
            if self.oc.choca(Point(cx, cy).buffer(radio + 9, 30)):
                continue                    # no cabe (en los formatos pequeños las notas ocupan su sitio)
            dec = declinacion(self.wmm, lat, lon, EPOCA_MAG)
            anual = (declinacion(self.wmm, lat, lon, EPOCA_MAG + 1) - dec) * 60
            self.resumen["declinacion"].append(dict(lon=lon, lat=lat, grados=round(dec, 3), min_por_anio=round(anual, 2)))
            segs_f, segs_g = [], []

            def limbo(r, giro, paso_num, pt, fino):
                for k in range(360):
                    if not fino and k % 5:
                        continue
                    largo = 2.9 if k % 10 == 0 else (2.0 if k % 5 == 0 else 1.15)
                    a = math.radians(90 - k - giro)
                    (segs_g if k % 10 == 0 else segs_f).append(
                        [(cx + r * math.cos(a), cy + r * math.sin(a)),
                         (cx + (r - largo) * math.cos(a), cy + (r - largo) * math.sin(a))])
                    if k % paso_num == 0 and k and (cuerpo(pt) <= 8.2 or paso_num == 90):
                        rr = r - largo - 2.1 * razon(pt)
                        self.texto(cx + rr * math.cos(a), cy + rr * math.sin(a), str(k), "sans", pt, MAGENTA,
                                   rot=-(k + giro), z=16)
            for r in (radio, radio * 0.70):
                c = Point(cx, cy).buffer(r, 90).exterior
                self.lineas([LineString(c.coords)], MAGENTA, 0.45, 15)
            limbo(radio, 0.0, 30 if cuerpo(6.2) <= 8.2 else 90, 6.2, True)
            limbo(radio * 0.70, dec, 30, 5.2, False)
            self.ax.add_collection(LineCollection(segs_f, colors=MAGENTA, linewidths=grosor_min(0.3), zorder=15))
            self.ax.add_collection(LineCollection(segs_g, colors=MAGENTA, linewidths=grosor_min(0.5), zorder=15))
            # cruz verdadera y estrella del norte
            self.lineas([LineString([(cx, cy - radio * 0.32), (cx, cy + radio * 0.32)]),
                         LineString([(cx - radio * 0.32, cy), (cx + radio * 0.32, cy)])], MAGENTA, 0.4, 15)
            est = Polygon([(cx + (3.3 if k % 2 == 0 else 1.3) * math.cos(math.radians(90 + 36 * k)),
                            cy + radio + 4.6 + (3.3 if k % 2 == 0 else 1.3) * math.sin(math.radians(90 + 36 * k)))
                           for k in range(10)])
            self.relleno(est.difference(est.buffer(-0.28)), MAGENTA, 15)
            # flecha del norte magnético
            a = math.radians(90 - dec)
            ux, uy = math.cos(a), math.sin(a)
            r1 = radio * 0.70 - 4.5
            self.lineas([LineString([(cx - ux * r1, cy - uy * r1), (cx + ux * r1, cy + uy * r1)])], MAGENTA, 0.5, 15)
            punta = Polygon([(cx + ux * r1, cy + uy * r1), (cx + ux * (r1 - 5.5) - uy * 1.5, cy + uy * (r1 - 5.5) + ux * 1.5),
                             (cx + ux * (r1 - 5.5), cy + uy * (r1 - 5.5))])
            self.relleno(punta, MAGENTA, 15)
            giro = 90 - dec
            for txt, dist, pt in ((f"Decl. {gm(dec)} ({ANIO})", 5.4, 7.0),
                                  (f"Variación anual {abs(int(round(anual)))}′ {'E' if anual >= 0 else 'W'}", -5.0, 6.2)):
                if cuerpo(pt) > 9 and dist < 0:
                    continue
                dist *= razon(pt)
                px, py = cx + ux * radio * 0.30 - uy * dist * -1, cy + uy * radio * 0.30 + ux * dist * -1
                w, h = medir(txt, "sans_i", pt)
                self.oc.marcar(caja_rot(px, py, w, h * 1.3, giro, 0.6))
                self.texto(px, py, txt, "sans_i", pt, MAGENTA, rot=giro, z=16)
            self._reserva_rosa(cx, cy, radio)

    def _reserva_rosa(self, cx, cy, radio):
        """Las sondas no entran en los limbos (sí en los huecos de la rosa)."""
        m = Image.new("1", (self.oc.w, self.oc.h), 0)
        d = ImageDraw.Draw(m)
        for r, g in ((radio, 7.2), (radio * 0.70, 6.0)):
            pol = Point(cx, cy).buffer(r + 0.8, 60).difference(Point(cx, cy).buffer(r - g, 60))
            ext = [tuple(q) for q in self.oc._px(pol.exterior.coords)]
            inte = [tuple(q) for q in self.oc._px(pol.interiors[0].coords)]
            d.polygon(ext, fill=1)
            d.polygon(inte, fill=0)
        self.oc.marcar(Point(cx, cy).buffer(radio + 1.5, 60))
        self.oc.marcar(Point(cx, cy + radio + 4.6).buffer(4.5))

    # ── marco graduado y márgenes ──
    def dibujar_marco(self):
        ax = self.ax
        rb = razon(11)
        g1, g2 = 1.5, 9.4 + 6.2 * (rb - 1)   # escalera y filete exterior fino
        g3 = g2 + 1.8                         # filete exterior grueso
        for g, lw in ((0.0, 0.55), (g1, 0.35), (g2, 0.35), (g3, 1.7)):
            b = box(FX0 - g, FY0 - g, FX1 + g, FY1 + g)
            self.lineas([LineString(b.exterior.coords)], TINTA, lw, 50)
        negros, cortos, largos = [], [], []

        def minutos(a, b):
            return range(math.ceil(a * 60 - 1e-9), math.floor(b * 60 + 1e-9) + 1)
        for m in minutos(LON_O, LON_E):
            x = float(P(m / 60, 0)[0])
            largo = 3.3 if m % 10 == 0 else (2.5 if m % 5 == 0 else 1.3)
            for y0, s in ((FY0, -1), (FY1, 1)):
                (largos if m % 5 == 0 else cortos).append([(x, y0 + s * g1), (x, y0 + s * (g1 + largo))])
            if m % 10 == 0 or (m % 5 == 0 and (m // 5) % 2 == 0):
                pass
            if (m // 5) % 2 == 0 and m % 5 == 0:
                x2 = min(float(P((m + 5) / 60, 0)[0]), FX1)
                for y0, s in ((FY0, -1), (FY1, 1)):
                    negros.append(box(x, min(y0, y0 + s * g1), x2, max(y0, y0 + s * g1)))
            if m % 30 == 0:
                grados = abs(m) // 60
                txt, pt = (f"{grados}°", 11) if m % 60 == 0 else ("30′", 8)
                self.texto(x, FY1 + g1 + 3.9, txt, "sans", pt, va="bottom", z=51)
                self.texto(x, FY0 - g1 - 3.9, txt, "sans", pt, va="top", z=51)
        for m in minutos(LAT_S, LAT_N):
            y = float(P(0, m / 60)[1])
            largo = 3.3 if m % 10 == 0 else (2.5 if m % 5 == 0 else 1.3)
            for x0, s in ((FX0, -1), (FX1, 1)):
                (largos if m % 5 == 0 else cortos).append([(x0 + s * g1, y), (x0 + s * (g1 + largo), y)])
            if (m // 5) % 2 == 0 and m % 5 == 0:
                y2 = min(float(P(0, (m + 5) / 60)[1]), FY1)
                for x0, s in ((FX0, -1), (FX1, 1)):
                    negros.append(box(min(x0, x0 + s * g1), y, max(x0, x0 + s * g1), y2))
            if m % 30 == 0:
                txt, pt = (f"{abs(m) // 60}°", 11) if m % 60 == 0 else ("30′", 8)
                self.texto(FX0 - g1 - 3.9, y, txt, "sans", pt, rot=90, va="bottom", z=51)
                self.texto(FX1 + g1 + 3.9, y, txt, "sans", pt, rot=-90, va="bottom", z=51)
        self.relleno(unary_union(negros), TINTA, 50)
        ax.add_collection(LineCollection(cortos, colors=TINTA, linewidths=grosor_min(0.3), zorder=50))
        ax.add_collection(LineCollection(largos, colors=TINTA, linewidths=grosor_min(0.45), zorder=50))
        # márgenes
        ys, yi = (FY1 + g3 + ALTO) / 2 + 3, (FY0 - g3) / 2 - 3
        if razon(6) < 1.5:
            self.texto(FX0 + 600, ys, "SONDAS EN METROS", "sans", 24, MAGENTA)
            self.texto(FX0 + 215, ys + 1.5, "LAS POSICIONES WGS 84", "sans", 11.5, MAGENTA)
            self.texto(FX0 + 215, ys - 3.6 * razon(6), "Posiciones de sistemas de satélite: se llevan directamente a la lámina",
                       "sans", 6, MAGENTA)
            self.texto(FX0 + 300, yi, "SONDAS EN METROS", "sans", 24, MAGENTA)
            self.texto(FX0 + 690, yi + 1.5, "LAS POSICIONES WGS 84", "sans", 11.5, MAGENTA)
            self.texto(FX0 + 690, yi - 3.6 * razon(6), "Posiciones de sistemas de satélite: se llevan directamente a la lámina",
                       "sans", 6, MAGENTA)
            self.texto(ANCHO / 2, FY0 - g3 - 4.6 * razon(6.2), f"Art Galápagos · {ANIO}", "serif_b", 8.5)
            self.texto(ANCHO / 2, FY0 - g3 - 8.6 * razon(6.2),
                       "No apto para la navegación. Lámina decorativa elaborada con datos abiertos (GEBCO, OpenStreetMap, "
                       "GeoNames, Copernicus, WMM).", "serif_i", 6.2)
        else:   # formatos pequeños: una sola línea por margen
            self.texto(FX0 + 330, ys, "SONDAS EN METROS", "sans", 24, MAGENTA)
            self.texto(FX0 + 640, ys, "LAS POSICIONES WGS 84", "sans", 11.5, MAGENTA)
            self.texto(FX0 + 95, yi, "SONDAS EN METROS", "sans", 24, MAGENTA, ha="center")
            self.texto(ANCHO / 2, yi, f"Art Galápagos · {ANIO} · No apto para la navegación", "serif_b", 8.5)
        self.texto(FX1 + g3, yi - 0.5, f"{SELLO} · {ANIO}", "sans", 15, ha="right")
        self.texto(FX0 - g3, ys + 0.5, f"{SELLO} · {ANIO}", "sans", 15, rot=180, ha="right")

    # ── nombres ──
    def rotular_nombres(self):
        osm, geo = nombres_osm(self.d["nombres"]), nombres_geonames(self.d["geonames"])
        for n in osm + geo:
            n["x"], n["y"] = (float(v) for v in P(n["lon"], n["lat"]))
            n["clave"] = clave_nombre(n["nombre"])
        osm = [n for n in osm if MARCO.contains(Point(n["x"], n["y"]))]
        # 1. islas: cada polígono toma el nombre del punto que cae dentro (o pegado)
        arbol = shapely.STRtree(self.islas)
        candidatos, sueltos = {}, []
        for n in [n for n in osm + geo if n["tipo"] in ("island", "islet", "rock")]:
            if n["clave"] in OMITIR:
                continue
            pt = Point(n["x"], n["y"])
            i = int(arbol.nearest(pt))
            pol = self.islas[i]
            km2 = pol.area * (ESCALA / 1e6) ** 2
            menor = n["nombre"].lower().startswith(("roca", "islote", "arco")) or n["tipo"] == "rock"
            if pol.distance(pt) < (0.3 if km2 > 3 else 1.2) and not (menor and km2 > 3):
                # gana el nombre de OpenStreetMap, de isla, y el más cercano al centro del polígono
                candidatos.setdefault(i, []).append(
                    ((n["origen"] != "osm", n["tipo"] != "island", pol.centroid.distance(pt)), n["nombre"]))
            elif pol.distance(pt) > 0.8:
                sueltos.append(n)
        nombre_isla = {i: min(c)[1] for i, c in candidatos.items()}
        self.resumen["islas_mayores"] = [nombre_isla[i] for i in sorted(nombre_isla, key=lambda i: -self.islas[i].area)[:14]]
        usados = []
        menores = []

        def con_aire(x, y, radio):
            return all(math.hypot(x - a, y - b) >= radio for a, b in menores)

        def repetido(clave, x, y, radio=28.0):
            return any(c == clave and math.hypot(x - a, y - b) < radio for c, a, b in usados)

        orden = sorted(nombre_isla, key=lambda i: -self.islas[i].area)
        puertos = {}
        for n in osm:   # un solo punto por puerto (en OSM hay nodo y contorno)
            if n["nombre"] in PUERTOS and (n["nombre"] not in puertos or n["tipo"] == "town"):
                puertos.setdefault(n["nombre"], n)
        for n in puertos.values():
            p = Point(n["x"], n["y"])
            p = shapely.ops.nearest_points(self.tierra.boundary, p)[0] if self.tierra.boundary.distance(p) < 6 else p
            self.ax.add_patch(plt.Circle((p.x, p.y), 0.8, facecolor=PAPEL, edgecolor=TINTA, linewidth=grosor_min(0.55), zorder=20))
            self.oc.marcar(p.buffer(1.1))
            self._junto_a(p.buffer(1.0), n["nombre"], "serif", 7.2, sep=0.5, agua=True, tope=2.0)
            menores.append((p.x, p.y))
        for i in orden:
            pol, nom = self.islas[i], nombre_isla[i]
            if not nom.lower().startswith(("isla", "islote", "roca", "arco", "las ", "león")) and pol.area > 20:
                nom = "Isla " + nom
            km2 = pol.area * (ESCALA / 1e6) ** 2
            k = clave_nombre(nom)
            c = pol.representative_point() if pol.area < 4 else polylabel(pol, tolerance=0.5)
            if km2 > 400:
                x, y = AJUSTE_ISLAS.get(k, (0, 0))
                lineas = PARTIDOS.get(k, nom.upper().split(" ", 1))
                pt_ = 15 if km2 > 800 else 12.5
                alto_l = cuerpo(pt_) * PT
                for j, ln in enumerate(lineas):
                    self.rotulo(c.x + x, c.y + y + (len(lineas) - 1) * alto_l * 0.6 - j * alto_l * 1.2, ln,
                                "serif_b", pt_, margen=1.0)
                usados.append((k, c.x, c.y))
            elif km2 > 9:
                txt = nom.upper()
                w, h = medir(txt, "serif_b", 8.2)
                if pol.buffer(-0.6).contains(caja_rot(c.x, c.y, w, h * 1.3)):
                    self.rotulo(c.x, c.y, txt, "serif_b", 8.2)
                    usados.append((k, c.x, c.y))
                elif self._junto_a(pol, txt, "serif_b", 8.2, preferir=AJUSTE_LADO.get(k)):
                    usados.append((k, c.x, c.y))
            else:
                if any(k.startswith(c0 + " ") for c0, _, _ in usados) or repetido(k, c.x, c.y):
                    continue
                if km2 < 0.6 * razon(6) ** 4 and not con_aire(c.x, c.y, 7.0 * razon(6)):
                    continue
                if self._junto_a(pol, nom, "serif_b", 6.6 if km2 > 1 else 6.0, sep=0.7):
                    usados.append((k, c.x, c.y))
                    menores.append((c.x, c.y))
        # 3. canales, con la letra espaciada y girada
        for n in geo + osm:
            if n["tipo"] == "strait" and n["clave"] in CANALES and not repetido(n["clave"], n["x"], n["y"], 500):
                dx, dy, ang, pt_ = CANALES[n["clave"]]
                txt = espaciar(n["nombre"].upper())
                if self.cabe(n["x"] + dx, n["y"] + dy, txt, "serif_i", pt_, ang, 0.3):
                    self.rotulo(n["x"] + dx, n["y"] + dy, txt, "serif_i", pt_, rot=ang)
                    usados.append((n["clave"], n["x"], n["y"]))
        # 4. cumbres con su cota
        self._cumbres(osm)
        # 5. islotes sin polígono, bahías, puntas, rocas y arrecifes
        resto = sueltos + [n for n in osm + geo if n["tipo"] in ("bay", "cape", "reef")]
        prioridad = {"islet": 0, "island": 0, "rock": 1, "bay": 2, "reef": 3, "cape": 4}
        resto.sort(key=lambda n: (prioridad.get(n["tipo"], 9), n["origen"] != "osm"))
        puestos = 0
        for n in resto:
            if not MARCO.buffer(-3).contains(Point(n["x"], n["y"])) or repetido(n["clave"], n["x"], n["y"]):
                continue
            if n["clave"] in OMITIR or any(k == n["clave"] for k, _, _ in usados if n["tipo"] in ("islet", "rock")):
                continue
            if not con_aire(n["x"], n["y"], AIRE[n["tipo"]] * razon(5.6)):
                continue
            nom = abreviar(n["nombre"])
            if n["tipo"] in ("islet", "island", "rock"):
                ok = self._junto_a(Point(n["x"], n["y"]).buffer(0.7), nom, "serif_b", 6.0, sep=0.4)
                if ok:
                    self.lineas([LineString([(n["x"] - 0.55, n["y"]), (n["x"] + 0.55, n["y"])]),
                                 LineString([(n["x"], n["y"] - 0.55), (n["x"], n["y"] + 0.55)])], TINTA, 0.4, 20)
            elif n["tipo"] == "bay":
                ok = self._junto_a(Point(n["x"], n["y"]).buffer(0.3), nom, "serif_i", 6.2, sep=0.3, agua=True, encima=True)
            elif n["tipo"] == "reef":
                ok = self._junto_a(Point(n["x"], n["y"]).buffer(0.5), nom, "serif_i", 6.0, sep=0.4, agua=True)
            else:
                ok = self._junto_a(Point(n["x"], n["y"]).buffer(0.4), nom, "serif", 5.6, sep=0.4, agua=True)
            if ok:
                usados.append((n["clave"], n["x"], n["y"]))
                menores.append((n["x"], n["y"]))
                puestos += 1
        self.resumen["nombres"] = len(usados)

    def _junto_a(self, geom, txt, f, pt, sep=0.8, agua=False, encima=False, preferir=None, tope=None):
        """Pone un rótulo al lado de una figura, donde quepa y pise menos tierra."""
        w, h = medir(txt, f, pt)
        x0, y0, x1, y1 = geom.bounds
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        hh = h * 1.25
        cand = {"E": (x1 + sep + w / 2, cy), "O": (x0 - sep - w / 2, cy), "S": (cx, y0 - sep - hh / 2),
                "N": (cx, y1 + sep + hh / 2), "NE": (x1 + sep * 0.6 + w / 2, y1 + hh / 2),
                "SE": (x1 + sep * 0.6 + w / 2, y0 - hh / 2), "NO": (x0 - sep * 0.6 - w / 2, y1 + hh / 2),
                "SO": (x0 - sep * 0.6 - w / 2, y0 - hh / 2)}
        if encima:
            cand = {"C": (cx, cy), **cand}
        orden = ([preferir] if preferir else []) + [k for k in cand if k != preferir]
        mejor = None
        for i, k in enumerate(orden):
            x, y = cand[k]
            c = self.cabe(x, y, txt, f, pt, 0, 0.35)
            if c is None:
                continue
            coste = self.oc.fraccion(c, "tierra") * (3.0 if agua else 1.5) + i * 0.04
            if k == preferir:
                coste = -1
            if mejor is None or coste < mejor[0]:
                mejor = (coste, x, y)
        if mejor is None or mejor[0] > (tope or (0.9 if agua else 1.2)):
            return False
        self.rotulo(mejor[1], mejor[2], txt, f, pt)
        return True

    def _cumbres(self, osm):
        """Cota de la cumbre de cada isla (y de cada volcán grande), leída del relieve."""
        dl, dt, dem = self.dem
        cimas = []
        mx = ndi.maximum_filter(dem, size=121)
        ys, xs = np.where((dem == mx) & (dem >= 300))
        for i, j in zip(ys, xs):
            cimas.append((float(dl[j]), float(dt[i]), float(dem[i, j])))
        # la cumbre de las islas que no llegan a 300 m
        for pol in self.islas:
            km2 = pol.area * (ESCALA / 1e6) ** 2
            if km2 < 55:
                continue
            x0, y0, x1, y1 = pol.bounds
            (lo0, lo1), (la0, la1) = P_inv([x0, x1], [y0, y0])[0], P_inv([x0, x0], [y0, y1])[1]
            j0, j1 = np.searchsorted(dl, [lo0, lo1])
            i0, i1 = np.searchsorted(dt, [la0, la1])
            sub = dem[i0:i1, j0:j1]
            if sub.size and 40 <= sub.max() < 300:
                i, j = np.unravel_index(np.argmax(sub), sub.shape)
                cimas.append((float(dl[j0 + j]), float(dt[i0 + i]), float(sub[i, j])))
        volcanes = [n for n in osm if n["tipo"] in ("volcano", "peak") and n["nombre"].startswith(("Volcán", "Cerro"))]
        puestas = []
        for lon, lat, alt in sorted(cimas, key=lambda c: -c[2]):
            x, y = (float(v) for v in P(lon, lat))
            if not self.tierra.contains(Point(x, y)) or any(math.hypot(x - a, y - b) < 16 * razon(6.2) for a, b in puestas):
                continue
            txt = str(int(round(alt)))
            w, h = medir(txt, "serif", 6.2)
            for dx, dy in ((w / 2 + 1.0, 0), (-w / 2 - 1.0, 0), (0, 1.9), (0, -1.9)):
                if self.cabe(x + dx, y + dy, txt, "serif", 6.2, 0, 0.2):
                    self.relleno(Point(x, y).buffer(0.32), TINTA, 21)
                    self.oc.marcar(Point(x, y).buffer(0.6))
                    self.rotulo(x + dx, y + dy, txt, "serif", 6.2)
                    puestas.append((x, y))
                    cerca = [v for v in volcanes if math.hypot(v["x"] - x, v["y"] - y) < 9 and alt > 600]
                    if cerca:
                        v = min(cerca, key=lambda v: math.hypot(v["x"] - x, v["y"] - y))
                        nom = re.sub(r"^Volcán ", "Vn. ", v["nombre"])
                        nom = re.sub(r"^Cerro ", "Co. ", nom)
                        for ddy in (-3.1 * razon(6.2), 3.1 * razon(6.2), -5.4 * razon(6.2), 5.4 * razon(6.2)):
                            if self.cabe(x, y + ddy, nom, "serif", 6.2, 0, 0.2):
                                self.rotulo(x, y + ddy, nom, "serif", 6.2)
                                break
                    break
        self.resumen["cotas"] = len(puestas)

    # ── veriles y curvas ──
    def rotular_veriles(self):
        self.cifras_veril = []
        for nivel, ls in self.veriles.items():
            txt = str(nivel)
            w, h = medir(txt, "sans", 5.8)
            for ln in ls:
                L = ln.length
                if L < 30:
                    continue
                n = max(1, int(round(L / (300 * razon(5.8)))))
                for k in range(n):
                    s0 = L * (k + 0.5) / n
                    for ds in (0, 8, -8, 16, -16, 26, -26, 40, -40, 60, -60):
                        s = s0 + ds
                        if s < w or s > L - w:
                            continue
                        a, m, b = ln.interpolate(s - w / 2 - 0.4), ln.interpolate(s), ln.interpolate(s + w / 2 + 0.4)
                        if LineString([(a.x, a.y), (b.x, b.y)]).distance(m) > 0.28:
                            continue
                        ang = math.degrees(math.atan2(b.y - a.y, b.x - a.x))
                        if ang > 90:
                            ang -= 180
                        elif ang < -90:
                            ang += 180
                        c = self.cabe(m.x, m.y, txt, "sans", 5.8, ang, 0.9, ("texto", "tierra"))
                        if c is None:
                            continue
                        self.oc.marcar(caja_rot(m.x, m.y, w, h * 1.3, ang, 0.5))
                        self.cifras_veril.append((m.x, m.y, txt, ang, caja_rot(m.x, m.y, w + 1.0, h * 1.5, ang)))
                        break

    def dibujar_lineas(self):
        """Corta veriles, curvas y retícula donde hay rótulos, y los dibuja."""
        cortes = unary_union(self.huecos + [c[4] for c in self.cifras_veril])
        cortes_ret = unary_union(self.huecos)
        self.veriles = {n: [l for g in ls for l in lineas_de(g.difference(cortes))] for n, ls in self.veriles.items()}
        for nivel, ls in self.veriles.items():
            self.lineas(ls, TINTA, 0.42 if nivel == 200 else 0.36, 6)
        for x, y, txt, ang, _c in self.cifras_veril:
            self.texto(x, y, txt, "sans", 5.8, rot=ang, z=7)
        for nivel, ls in self.curvas.items():
            ls = [l for g in ls for l in lineas_de(g.difference(cortes_ret))]
            self.lineas(ls, SEPIA, 0.42 if nivel % 1000 == 0 else 0.26, 10)
        ret = [l for g in self.reticula for l in lineas_de(g.difference(cortes_ret))]
        self.lineas(ret, TINTA, 0.22, 12)
        todas = [l for ls in self.veriles.values() for l in ls] + ret + self.limites
        self.oc.pintar(todas, "lineas", 0.35)

    # ── sondas ──
    def poner_sondas(self):
        """Reparte las sondas: más juntas junto a las islas, sin pisar líneas, rótulos ni tierra."""
        paso = 0.5
        nx, ny = int((FX1 - FX0) / paso), int((FY1 - FY0) / paso)
        xs = FX0 + (np.arange(nx) + 0.5) * paso
        ys = FY0 + (np.arange(ny) + 0.5) * paso
        lon, _ = P_inv(xs, np.full(nx, FY0))
        _, lat = P_inv(np.full(ny, FX0), ys)
        ci = (lon - self.lons[0]) / (self.lons[1] - self.lons[0])
        fi = (lat - self.lats[0]) / (self.lats[1] - self.lats[0])
        ff, cc = np.meshgrid(fi, ci, indexing="ij")
        prof = -ndi.map_coordinates(self.z, [ff, cc], order=1)
        banda_s = np.digitize(-ndi.map_coordinates(self.zs, [ff, cc], order=1), VERILES)
        tierra = self.oc.tierra[::-1][int(FY0 * 4):int(FY1 * 4):2, int(FX0 * 4):int(FX1 * 4):2][:ny, :nx]
        dist = ndi.distance_transform_edt(~tierra) * paso
        rng = np.random.default_rng(1835)

        def separacion(d):
            return np.interp(d, [0, 4, 14, 40, 90, 200], [4.8, 5.8, 8.4, 13.0, 19.0, 27.0])
        cand = []
        # bajos: los puntos menos profundos de su vecindad van primero
        suav = ndi.gaussian_filter(prof, 1.2)
        maxl = (suav == ndi.minimum_filter(suav, size=19)) & (prof > 3)
        for i, j in zip(*np.where(maxl)):
            cand.append((0, rng.random(), i, j))
        minl = (suav == ndi.maximum_filter(suav, size=41)) & (prof > 3)
        for i, j in zip(*np.where(minl)):
            cand.append((1, rng.random(), i, j))
        for i in range(2, ny - 2, 5):
            for j in range(2 + (i // 5 % 2) * 2, nx - 2, 5):
                cand.append((2, rng.random(), i + int(rng.integers(-2, 3)), j + int(rng.integers(-2, 3))))
        cand.sort()
        celda = 6.0
        rejilla = {}
        puestas = []
        pt = 6.6
        for _pri, _r, i, j in cand:
            if not (0 <= i < ny and 0 <= j < nx) or tierra[i, j]:
                continue
            x, y = xs[j], ys[i]
            sep = float(separacion(dist[i, j])) * razon(pt)
            gx, gy = int(x // celda), int(y // celda)
            alc = int(sep // celda) + 1
            if any((x - a) ** 2 + (y - b) ** 2 < sep * sep
                   for u in range(gx - alc, gx + alc + 1) for v in range(gy - alc, gy + alc + 1)
                   for a, b in rejilla.get((u, v), ())):
                continue
            for dx, dy in ((0, 0), (1.2, 0.6), (-1.2, -0.6), (0.6, -1.4), (-0.6, 1.4), (2.2, 0), (-2.2, 0), (0, 2.0), (0, -2.0),
                           (3.5, 1.5), (-3.5, -1.5), (1.5, -3.5), (-1.5, 3.5)):
                ii, jj = i + int(round(dy / paso)), j + int(round(dx / paso))
                if not (2 <= ii < ny - 2 and 2 <= jj < nx - 2):
                    continue
                p = float(prof[ii, jj])
                if p < 1.5 or np.digitize(p, VERILES) != banda_s[ii, jj]:
                    continue
                txt = str(int(round(p)))
                w, h = medir(txt, "sans_i", pt)
                c = caja_rot(xs[jj], ys[ii], w, h * 1.2, 0, 0.55)
                if not MARCO.buffer(-2.0).contains(c) or self.oc.choca(c, ("texto", "lineas", "tierra")):
                    continue
                self.oc.marcar(c)
                self.texto(xs[jj], ys[ii], txt, "sans_i", pt, z=18)
                puestas.append((xs[jj], ys[ii], int(round(p))))
                rejilla.setdefault((gx, gy), []).append((x, y))
                break
        self.resumen["sondas"] = len(puestas)

    # ── todo ──
    def componer(self):
        self.preparar()
        self.dibujar_base()
        self.dibujar_reticula()
        self.dibujar_marco()
        self.dibujar_cartela()
        self.dibujar_notas()
        self.dibujar_sellos()
        self.dibujar_rosas()
        self.dibujar_reservas()
        print("Rótulos…", flush=True)
        self.rotular_nombres()
        self.rotular_veriles()
        self.dibujar_lineas()
        print("Sondas…", flush=True)
        self.poner_sondas()


def gen_lineas(gen, nivel):
    return [c for c in gen.lines(float(nivel)) if len(c) >= 4]


def partir(txt, f, pt, ancho):
    """Parte un párrafo en líneas de un ancho dado. Devuelve (línea, es_la_última)."""
    lineas, act = [], ""
    for p in txt.split(" "):
        prueba = f"{act} {p}".strip()
        if medir(prueba, f, pt)[0] > ancho and act:
            lineas.append(act)
            act = p
        else:
            act = prueba
    lineas.append(act)
    return [(l, i == len(lineas) - 1) for i, l in enumerate(lineas)]


def clave_nombre(s):
    s = sin_acentos(s.lower())
    s = re.sub(r"\b(isla|islas|islote|islotes|de|del|la|las|los|el)\b", " ", s)
    return " ".join(s.split())


def abreviar(s):
    return s.replace("Punta ", "Pta. ").replace("Cabo ", "C. ").replace("Bahía ", "Ba. ").replace("Bahia ", "Ba. ")


# Decisiones de diseño (no son datos): dónde y cómo se rotula lo principal.
PUERTOS = {"Puerto Ayora", "Puerto Baquerizo Moreno", "Puerto Villamil", "Puerto Velasco Ibarra"}
PARTIDOS = {"san cristobal": ["ISLA", "SAN CRISTÓBAL"], "santa cruz": ["ISLA", "SANTA CRUZ"]}
AJUSTE_ISLAS = {}
AJUSTE_LADO = {}
OMITIR = {"chino", "galapagos islands", "galapagos", "archipielago colon", "archipielago galapagos"}
AIRE = {"islet": 6.0, "island": 6.0, "rock": 7.0, "bay": 9.0, "reef": 9.0, "cape": 11.0}   # mm entre rótulos menores
# canal → (dx, dy, giro en grados, cuerpo)
CANALES = {
    "canal bolivar": (0, 0, 62, 7.2), "canal isabela": (0, 0, -52, 7.2), "canal san salvador": (0, 0, -38, 7.0),
    "canal pinzon": (0, 0, 58, 6.4), "canal santa cruz": (0, 0, 33, 7.0), "canal santa fe": (0, 0, 58, 7.0),
    "canal marchena": (0, 0, 72, 7.0), "canal pinta": (0, 0, -30, 7.0), "canal norte": (0, 0, 0, 6.4),
}


# ───────────────────────────── Salida ─────────────────────────────
def reducir_pdf(origen, destino, formato):
    """Reduce la página compuesta en milímetros de B0 al formato pedido. Sigue siendo vectorial."""
    from pypdf import PdfReader, PdfWriter, Transformation
    from pypdf.generic import RectangleObject
    w, h = FORMATOS[formato]
    pag = PdfReader(str(origen)).pages[0]
    dy = (h - ALTO * K) / 2            # la serie A y la B difieren en décimas de milímetro: se centra
    pag.add_transformation(Transformation().scale(K, K).translate(0, dy / PT))
    caja = RectangleObject([0, 0, w / PT, h / PT])
    pag.mediabox = pag.cropbox = pag.trimbox = pag.bleedbox = pag.artbox = caja
    esc = PdfWriter()
    pag = esc.add_page(pag)
    pag.compress_content_streams()
    esc.add_metadata({"/Title": "Archipiélago de Galápagos. Lámina batimétrica (no apta para la navegación)",
                      "/Author": "Art Galápagos", "/Subject": f"Lámina decorativa elaborada con datos abiertos. {formato}",
                      "/Keywords": "GEBCO_2026; OpenStreetMap (ODbL); GeoNames (CC BY 4.0); Copernicus DEM; WMM2025"})
    with open(destino, "wb") as f:
        esc.write(f)


def comprobar_pdf(ruta, formato):
    from pypdf import PdfReader
    r = PdfReader(str(ruta))
    pag = r.pages[0]
    w, h = float(pag.mediabox.width) * PT, float(pag.mediabox.height) * PT
    fuentes = {}
    for f in (pag["/Resources"].get("/Font") or {}).values():
        f = f.get_object()
        desc = f.get("/FontDescriptor") or (f["/DescendantFonts"][0].get_object().get("/FontDescriptor")
                                             if "/DescendantFonts" in f else None)
        desc = desc.get_object() if desc is not None else {}
        fuentes[str(f.get("/BaseFont")).split("+")[-1]] = any(k in desc for k in ("/FontFile", "/FontFile2", "/FontFile3"))
    imagenes = sum(1 for o in (pag["/Resources"].get("/XObject") or {}).values()
                   if str(o.get_object().get("/Subtype")) == "/Image")
    ancho, alto = FORMATOS[formato]
    texto_min = round(min(_CUERPOS) * K, 2)
    ok = (len(r.pages) == 1 and abs(w - ancho) < 0.5 and abs(h - alto) < 0.5 and all(fuentes.values())
          and imagenes == 0 and texto_min >= 5.0)
    return dict(paginas=len(r.pages), ancho_mm=round(w, 2), alto_mm=round(h, 2), fuentes_incrustadas=fuentes,
                imagenes=imagenes, texto_minimo_pt=texto_min, linea_minima_pt=round(LMIN * K, 2), correcto=ok)


def _pagina(pdf):
    import pypdfium2
    return pypdfium2.PdfDocument(str(pdf))[0]


def vista(pdf, destino, alto_px=2000):
    pag = _pagina(pdf)
    im = pag.render(scale=alto_px / pag.get_height()).to_pil().convert("RGB")
    im.save(destino, optimize=True)
    return im


def recortes(pdf, carta, carpeta, formato, ppp=300):
    """Recortes al 100 % (a los puntos por pulgada de impresión). Las cajas van en milímetros de B0."""
    pag = _pagina(pdf)
    res = {}

    def recorte(nombre, x0, y0, x1, y1):
        x0, y0, x1, y1 = (max(0.0, v * K) for v in (x0, y0, x1, y1))
        w, h = FORMATOS[formato]
        r = pag.render(scale=ppp / 72, crop=(x0 / PT, y0 / PT, max(0, (w - x1) / PT), max(0, (h - y1) / PT)))
        r.to_pil().convert("RGB").save(carpeta / nombre, optimize=True)
        res[nombre] = [round(x1 - x0), round(y1 - y0)]

    def zona(lon0, lat0, lon1, lat1):
        (x0, x1), (y0, y1) = P([lon0, lon1], [lat0, lat0])[0], P([lon0, lon0], [lat0, lat1])[1]
        return float(x0), float(y0), float(x1), float(y1)
    recorte(f"recorte-{formato}-cartela.png", FX0 - 14, FY1 - 215, FX0 + 300, FY1 + 30)
    recorte(f"recorte-{formato}-veriles-y-sondas.png", *zona(-90.15, -1.75, -88.9, -0.6))
    recorte(f"recorte-{formato}-isla-con-rotulos.png", *zona(-91.0, -0.95, -90.05, -0.1))
    for nombre, caja in carta.sellos.items():
        recorte(f"sello-{formato}-{nombre.replace('_', '-')}.png", *caja.bounds)
    return res


def tiff(pdf, destino, formato, ppp=300):
    """TIFF sin pérdida del formato: RGB de 8 bits, Deflate, perfil sRGB y la resolución escrita."""
    from PIL import ImageCms
    im = _pagina(pdf).render(scale=ppp / 72).to_pil().convert("RGB")
    perfil = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    im.save(destino, compression="tiff_adobe_deflate", dpi=(ppp, ppp), icc_profile=perfil)
    return list(im.size)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--formato", default="B0", help="B0, A0, A1, A2, A3 o «todos» (por defecto, B0)")
    ap.add_argument("--borrador", action="store_true", help="solo el PDF y una vista de 2000 px, para revisar")
    ap.add_argument("--sin-reservas", action="store_true", help="no dibuja los límites de las reservas marinas")
    ap.add_argument("--salida", type=Path, default=SALIDA)
    a = ap.parse_args()
    formatos = list(FORMATOS) if a.formato == "todos" else [a.formato.upper()]
    a.salida.mkdir(parents=True, exist_ok=True)
    (a.salida / "vistas").mkdir(exist_ok=True)
    print(f"Marco: {LON_O:.3f} a {LON_E:.3f} de longitud, {LAT_S:.3f} a {LAT_N:.3f} de latitud; 1:{ESCALA} en el ecuador (B0).")
    datos = descargar()
    cargar_fuentes(datos["fdir"])
    plt.rcParams["pdf.fonttype"] = 42
    plt.rcParams["path.simplify"] = False
    resumen = {"marco": dict(oeste=round(LON_O, 4), este=round(LON_E, 4), sur=round(LAT_S, 4), norte=round(LAT_N, 4)),
               "formatos": {}}
    fallos = []
    for formato in formatos:
        print(f"── {formato} ──", flush=True)
        fijar_formato(formato)
        carta = Carta(datos, not a.sin_reservas)
        carta.componer()
        pdf = a.salida / f"carta-galapagos-{formato}.pdf"
        temporal = a.salida / f".carta-{formato}.tmp.pdf"
        carta.fig.savefig(temporal, facecolor=PAPEL)
        plt.close(carta.fig)
        reducir_pdf(temporal, pdf, formato)
        temporal.unlink()
        r = carta.resumen
        r["pdf"] = comprobar_pdf(pdf, formato)
        r["escala"] = f"1:{round(ESCALA / K, -3):.0f} en el ecuador"
        vista(pdf, a.salida / "vistas" / f"vista-{formato}.png")
        if not a.borrador:
            if formato == "A0":
                r["recortes"] = recortes(pdf, carta, a.salida / "vistas", formato)
                r["tiff_px"] = tiff(pdf, a.salida / "carta-galapagos-A0-300ppp.tif", formato)
        resumen["formatos"][formato] = r
        if not r["pdf"]["correcto"]:
            fallos.append(formato)
        del carta
    ruta = a.salida / "resumen.json"
    previo = json.loads(ruta.read_text()) if ruta.exists() and len(formatos) == 1 else {}
    if "formatos" in previo:
        previo["formatos"].update(resumen["formatos"])
        resumen["formatos"] = previo["formatos"]
    ruta.write_text(json.dumps(resumen, ensure_ascii=False, indent=1), encoding="utf-8")
    for f in formatos:
        r = resumen["formatos"][f]
        print(f, r["escala"], "| sondas", r.get("sondas"), "| nombres", r.get("nombres"), "|", r["pdf"])
    if fallos:
        sys.exit(f"No pasaron la comprobación de tamaño, fuentes, vectores o texto mínimo: {fallos}")


if __name__ == "__main__":
    main()
