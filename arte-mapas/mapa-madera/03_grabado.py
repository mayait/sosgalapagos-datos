# Autoría: Universidad San Francisco de Quito (USFQ) · SOS Galápagos · Julián Maya <jamaya@usfq.edu.ec>
# Licencia: Apache-2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Compone los grabados y escribe los archivos de fabricación y lo que necesita el render.

Entra: salida/geom[-reducida]/capas.pkl (02_capas.py).
Sale, en salida/fabricacion[-reducida]/:
  · capa-NN-….svg      un SVG por tablero a escala real: corte en rojo (trazo fino), grabado en negro
                       (relleno) y marcado en azul (trazo fino);
  · todas-las-capas.pdf
y en salida/render[-reducida]/: mallas (.npz), texturas de grabado y de canto, y una vista plana rápida.

Lo que se graba en cada tablero es lo que queda a la vista en él; el resto lo tapa la capa de encima.

Uso: .venv/bin/python -I 03_grabado.py [--factor 0.5] [--textura 8000]
"""
import argparse
import math
import os
import pickle
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))   # con «python -I» la carpeta del guion no entra sola
import comun as C  # noqa: E402
from tipos import ancho_texto, texto  # noqa: E402

from shapely import affinity  # noqa: E402
from shapely.geometry import LineString, MultiLineString, Point, Polygon, box  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

# El emblema de Art Galápagos es el de la carta náutica (una sola copia). EMBLEMA_SVG, si se da, manda.
EMBLEMA = Path(os.environ.get("EMBLEMA_SVG", C.RAIZ / "arte-mapas" / "carta-nautica" / "carta_nautica_emblema.svg"))
# Sello de la marca en la cartela. 08_cnc.py los cambia (Noventa Oeste, sin emblema) para los archivos de CNC.
MARCA = "ART GALÁPAGOS"
SUBMARCA = "MAPAS EN MADERA"
CON_EMBLEMA = True

V = C.VENTANA
P = C.P
W, H = C.TABLERO


class Grabados:
    """Lista de cosas que se graban: relleno («grabado») o línea («marcado»)."""

    def __init__(self):
        self.rellenos = []      # (geometría, zona)   zona: "tapa", "mar", "todo"
        self.lineas = []

    def relleno(self, g, zona="todo"):
        if g is not None and not g.is_empty:
            self.rellenos.append((g, zona))

    def linea(self, g, zona="todo"):
        if g is not None and not g.is_empty:
            self.lineas.append((g, zona))

    def txt(self, cadena, clave, alto, x, y, zona="todo", **kw):
        self.relleno(texto(cadena, clave, alto, x, y, **kw), zona)


def polar(c, r, grados):
    a = math.radians(grados)
    return c[0] + r * math.sin(a), c[1] + r * math.cos(a)      # 0° = norte, sentido horario


def rosa(G, c, R):
    """Rosa de los vientos de 16 puntas con medias puntas grabadas."""
    ocupado = None
    for largo, base, giro, n in [(R * 0.86, R * 0.115, 0, 4), (R * 0.60, R * 0.10, 45, 4), (R * 0.40, R * 0.07, 22.5, 8)]:
        paso = 360 / n
        llenas, vacias = [], []
        for i in range(n):
            a = giro + i * paso
            if n == 8 and i % 2 == 0 and False:
                continue
            punta = polar(c, largo, a)
            izq = polar(c, base / math.sin(math.radians(paso / 2)) * 1.0, a - paso / 2)
            der = polar(c, base / math.sin(math.radians(paso / 2)) * 1.0, a + paso / 2)
            llenas.append(Polygon([c, der, punta]))
            vacias.append(Polygon([c, izq, punta]))
        llenas, vacias = unary_union(llenas), unary_union(vacias)
        estrella = llenas.union(vacias)
        if ocupado is not None:
            llenas, estrella_vista = llenas.difference(ocupado), estrella.difference(ocupado)
        else:
            estrella_vista = estrella
        G.relleno(llenas, "tapa")
        G.linea(estrella_vista.boundary, "tapa")
        ocupado = estrella if ocupado is None else ocupado.union(estrella)
    for r in (R, R * 0.955):
        G.linea(Point(c).buffer(r, quad_segs=90).exterior, "tapa")
    for a in range(0, 360, 5):
        r0 = R * (0.955 - (0.07 if a % 45 == 0 else 0.045 if a % 15 == 0 else 0.025))
        if a % 90:
            G.linea(LineString([polar(c, r0, a), polar(c, R * 0.955, a)]), "tapa")
    hueco = Point(c).buffer(R * 0.05, quad_segs=24)
    G.linea(hueco.exterior, "tapa")
    G.txt("N", "titulo", R * 0.15, *polar(c, R * 1.07, 0), zona="tapa")
    for letra, a in (("E", 90), ("S", 180), ("O", 270)):
        x, y = polar(c, R * 1.115, a)
        G.txt(letra, "titulo", R * 0.095, x, y, zona="tapa", vertical="medio")


def leer_emblema():
    ruta = EMBLEMA
    if not ruta.exists():
        return None
    svg = ruta.read_text()
    d = " ".join(re.findall(r'\sd="([^"]+)"', svg))
    if re.search(r"[CcSsQqAaHhVv]", d):
        print("emblema con curvas: no se usa (solo M, L y Z)")
        return None
    g = None
    for sub in re.findall(r"M[^M]+", d):
        nums = [float(n) for n in re.findall(r"-?\d+\.?\d*", sub)]
        pts = list(zip(nums[0::2], nums[1::2]))
        if len(pts) < 3:
            continue
        p = Polygon(pts)
        p = p if p.is_valid else p.buffer(0)
        g = p if g is None else g.symmetric_difference(p)        # fill-rule evenodd
    vb = [float(n) for n in re.search(r'viewBox="([^"]+)"', svg).group(1).split()]
    g = affinity.translate(g, -vb[0] - vb[2] / 2, -vb[1] - vb[3] / 2)
    return affinity.scale(g, 1 / vb[2], -1 / vb[3], origin=(0, 0))       # ancho 1, «y» hacia arriba


def grados_min(valor, pos, neg):
    g = abs(valor)
    return f"{int(g)}° {int(round((g - int(g)) * 60)):02d}′ {pos if valor >= 0 else neg}"


# ── Rótulos geográficos: (texto, lon, lat, alto, ancla, giro, espaciado) ─────
ISLAS_TIERRA = [
    ("ISABELA", -91.075, -0.925, 3.4, "c", 0, 0.42),
    ("FERNANDINA", -91.515, -0.468, 2.5, "c", 0, 0.22),
    ("SANTIAGO", -90.735, -0.305, 2.8, "c", 0, 0.28),
    ("SANTA CRUZ", -90.365, -0.575, 3.0, "c", 0, 0.28),
    ("SAN CRISTÓBAL", -89.425, -0.795, 2.5, "c", 28, 0.22),
]
ISLAS_MAR = [
    ("FLOREANA", -90.43, -1.400, 2.8, "c", 0, 0.22), ("ESPAÑOLA", -89.68, -1.462, 2.8, "c", 0, 0.22),
    ("SANTA FE", -89.965, -0.823, 2.5, "i", 0, 0.18), ("PINZÓN", -90.715, -0.640, 2.5, "d", 0, 0.18),
    ("RÁBIDA", -90.71, -0.462, 2.3, "c", 0, 0.16), ("BALTRA", -90.225, -0.432, 2.3, "i", 0, 0.16),
    ("MARCHENA", -90.47, 0.245, 2.8, "c", 0, 0.22), ("PINTA", -90.695, 0.585, 2.8, "i", 0, 0.22),
    ("GENOVESA", -89.955, 0.265, 2.8, "c", 0, 0.22),
]
PUERTOS = [  # nombre, lon, lat, dx, dy (mm), ancla
    ("Puerto Ayora", -90.313, -0.745, 2.0, -3.2, "i"),
    ("Puerto Baquerizo Moreno", -89.612, -0.902, -2.2, -1.0, "d"),
    ("Puerto Villamil", -90.967, -0.957, 1.8, -2.9, "i"),
    ("Puerto Velasco Ibarra", -90.489, -1.275, -1.8, -0.7, "d"),
]
CUMBRES = {  # nombre: (rótulo, dx, dy, ancla)  desplazamiento del rótulo respecto al triángulo, en mm
    "Volcán Wolf": ("Volcán Wolf", 2.0, -0.4, "i"), "Volcán Darwin": ("Volcán Darwin", 2.0, -0.4, "i"),
    "Volcán Alcedo": ("Volcán Alcedo", 2.0, -0.4, "i"), "Sierra Negra": ("Sierra Negra", 0.0, -4.6, "c"),
    "Cerro Azul": ("Cerro Azul", 0.0, 2.2, "c"), "Volcán Ecuador": ("Volcán Ecuador", 2.0, -0.4, "i"),
    "La Cumbre": ("La Cumbre", 0.0, 2.2, "c"), "Santiago": ("", 2.0, -0.4, "i"),
    "Cerro Crocker": ("Cerro Crocker", 0.0, -4.6, "c"), "San Joaquín": ("Cerro San Joaquín", 2.0, -0.4, "i"),
    "Cerro Pajas": ("", 1.8, -0.4, "i"), "Pinta": ("", 1.8, -0.4, "i"), "Marchena": ("", 1.8, -0.4, "i"),
}
MARES = [  # texto, lon, lat, alto, giro, espaciado, fuente
    ("OCÉANO PACÍFICO", -89.36, 0.30, 4.6, 0, 1.25, "titulo"),
    ("Canal Bolívar", -91.365, -0.255, 1.8, -58, 0.06, "cursiva"),
    ("Canal de Santa Fe", -90.215, -0.835, 1.6, -30, 0.04, "cursiva"),
]


def componer(d, f):
    """Devuelve los grabados de la pieza. f < 1: versión reducida (letras pequeñas engordadas o fuera)."""
    G = Grabados()
    chico = f < 1

    def alto(a, minimo=1.5):
        """Altura de mayúsculas que, ya reducida, no baja del mínimo legible con láser."""
        return max(a, minimo / f)

    cx = W / 2
    # ── Título ────────────────────────────────────────────────────────────
    G.txt("ARCHIPIÉLAGO DE GALÁPAGOS", "titulo", 9.0, cx, P + 46.5, "tapa", espaciado=0.16)
    a_tit = ancho_texto("ARCHIPIÉLAGO DE GALÁPAGOS", "titulo", 9.0, 0.16)
    G.txt("ECUADOR", "titulo", 3.7, cx, P + 33.6, "tapa", espaciado=0.95)
    a_ecu = ancho_texto("ECUADOR", "titulo", 3.7, 0.95)
    for s in (-1, 1):
        x0, x1 = cx + s * (a_ecu / 2 + 7), cx + s * (a_tit / 2)
        G.linea(LineString([(x0, P + 35.4), (x1, P + 35.4)]), "tapa")
        G.relleno(Point(x0 - s * 2.6, P + 35.4).buffer(0.55, quad_segs=1), "tapa")

    # escala gráfica
    km = 1e6 / C.ESCALA
    largo = 50 * km
    ex0, ey = cx - largo / 2, P + (21.5 if chico else 20.0)
    for i in range(5):
        tramo = box(ex0 + i * 10 * km, ey, ex0 + (i + 1) * 10 * km, ey + 1.3)
        (G.relleno if i % 2 == 0 else lambda g, z: G.linea(g.exterior, z))(tramo, "tapa")
    G.linea(box(ex0, ey, ex0 + largo, ey + 1.3).exterior, "tapa")
    for i in range(0, 6):
        G.txt(f"{i * 10}", "palo", alto(1.55), ex0 + i * 10 * km, ey + 2.5, "tapa")
    G.txt("km", "palo", alto(1.55), ex0 + largo + 4.6, ey + 2.5, "tapa", ancla="i")
    G.txt(f"ESCALA 1 : {int(C.ESCALA / f):,}".replace(",", " "), "palo", alto(1.55), cx, ey - (5.6 if chico else 3.6), "tapa", espaciado=0.16)

    # pie: latitud, longitud y créditos
    G.txt("LATITUD  " + grados_min(-0.5, "N", "S"), "titulo", 2.7, V[0], P + 8.2, "tapa", ancla="i", espaciado=0.14)
    G.txt("LONGITUD  " + grados_min(-90.5, "E", "O"), "titulo", 2.7, V[2], P + 8.2, "tapa", ancla="d", espaciado=0.14)
    if not chico:
        G.txt("BATIMETRÍA: GMRT Y GEBCO  ·  COSTA: OPENSTREETMAP (ODBL)  ·  RELIEVE: COPERNICUS DEM", "palo", 1.5, cx, P + 8.4, "tapa", espaciado=0.12)

    # sello de la colección
    emb = leer_emblema() if CON_EMBLEMA else None
    sx, sy = V[0] + 2.0, P + 40.0
    if emb is not None:
        diam = 27.0
        G.relleno(affinity.translate(affinity.scale(emb, diam, diam, origin=(0, 0)), sx + diam / 2, sy), "tapa")
        tx = sx + diam + 5.0
    else:
        tx = sx
    G.txt(MARCA, "titulo", 4.0, tx, sy - 1.0, "tapa", ancla="i", espaciado=0.24)
    a_sello = ancho_texto(MARCA, "titulo", 4.0, 0.24)
    G.linea(LineString([(tx, sy + 6.2), (tx + a_sello, sy + 6.2)]), "tapa")
    G.linea(LineString([(tx, sy - 4.2), (tx + a_sello, sy - 4.2)]), "tapa")
    G.txt(SUBMARCA, "palo", alto(1.55), tx, sy - 8.4, "tapa", ancla="i", espaciado=0.42)

    # leyenda de profundidades
    lx0, ly0, lw, lh, lsep = d["leyenda_caja"]
    G.txt("PROFUNDIDAD EN METROS", "palo", alto(1.6), lx0 + (8 * lw + 7 * lsep) / 2, ly0 + lh + 3.4, "tapa", espaciado=0.3)
    for i, corte in enumerate([0] + C.CORTES):
        G.txt(str(corte), "palo", alto(1.55), lx0 + i * (lw + lsep) - (lsep / 2 if i else 0), ly0 - 3.9, "tapa", ancla="i" if i == 0 else "c")

    # ── Rosa de los vientos ───────────────────────────────────────────────
    rosa(G, (C.ROSA_C[0] - 1.0, C.ROSA_C[1] - 1.0), 33.0)

    # ── Retícula: marcas cada 30′ en el borde del paspartú ─────────────────
    lon0, lat0 = C.mm_a_geo(V[0], V[1])
    lon1, lat1 = C.mm_a_geo(V[2], V[3])
    libre = d["w_principal"]
    for lon in np.arange(math.ceil(lon0 * 2) / 2, lon1, 0.5):
        x = C.geo_a_mm(lon, 0)[0]
        entero = abs(lon - round(lon)) < 1e-6
        for y, s in ((V[3], 1), (V[1], -1)):
            if libre.buffer(0.2).contains(Point(x, y - s * 0.5)) and libre.boundary.distance(Point(x, y)) < 0.05:
                G.linea(LineString([(x, y + s * 0.8), (x, y + s * (3.4 if entero else 2.2))]), "tapa")
                if entero:
                    G.txt(f"{abs(round(lon))}° O", "palo", alto(1.6), x, y + (5.0 if s > 0 else -6.6), "tapa")
    for lat in np.arange(math.ceil(lat0 * 2) / 2, lat1, 0.5):
        y = C.geo_a_mm(0, lat)[1]
        entero = abs(lat - round(lat)) < 1e-6
        for x, s in ((V[2], 1), (V[0], -1)):
            if libre.buffer(0.2).contains(Point(x - s * 0.5, y)) and libre.boundary.distance(Point(x, y)) < 0.05:
                G.linea(LineString([(x + s * 0.8, y), (x + s * (3.4 if entero else 2.2), y)]), "tapa")
                if entero:
                    r = "0°" if round(lat) == 0 else f"{abs(round(lat))}° {'N' if lat > 0 else 'S'}"
                    G.txt(r, "palo", alto(1.6), x + s * 5.0, y, "tapa", ancla="i" if s > 0 else "d", vertical="medio")

    # ── Línea ecuatorial ──────────────────────────────────────────────────
    yec = C.geo_a_mm(0, 0)[1]
    ecuador = LineString([(V[0], yec), (V[2], yec)]).intersection(libre)
    rot = texto("LÍNEA ECUATORIAL  ·  0°", "palo", alto(1.7), V[2] - 12.0, yec + 1.6, ancla="d", espaciado=0.34)
    G.linea(ecuador, "todo")
    G.relleno(rot, "mar")

    # ── Islas: nombres, puertos, cumbres, curvas, islotes ──────────────────
    tierra = d["principal"]["tierra"]
    for nombre, lon, lat, a, ancla, giro, esp in ISLAS_TIERRA:
        x, y = C.geo_a_mm(lon, lat)
        G.txt(nombre, "serif", alto(a, 1.35), x, y, "tapa", ancla=ancla, giro=giro, espaciado=esp * (0.6 if chico else 1), vertical="medio")
    for nombre, lon, lat, a, ancla, giro, esp in ISLAS_MAR:
        x, y = C.geo_a_mm(lon, lat)
        G.txt(nombre, "serif", alto(a, 1.7), x, y, "mar", ancla=ancla, giro=giro, espaciado=esp, vertical="medio")
    for nombre, lon, lat, a, giro, esp, fuente in MARES:
        if chico and fuente == "cursiva":
            continue
        x, y = C.geo_a_mm(lon, lat)
        G.txt(nombre, fuente, a, x, y, "mar", giro=giro, espaciado=esp, vertical="medio")
    for nombre, lon, lat, dx, dy, ancla in PUERTOS:
        x, y = C.geo_a_mm(lon, lat)
        G.relleno(Point(x, y).buffer(0.75, quad_segs=12).difference(Point(x, y).buffer(0.32, quad_segs=12)), "todo")
        G.txt(nombre, "palo", alto(2.0, 1.6), x + dx, y + dy, "mar", ancla=ancla, espaciado=0.05)

    rotulos = []
    for clave, (rotulo, dx, dy, ancla) in CUMBRES.items():
        lon, lat, z = d["cumbres"][clave]
        x, y = C.geo_a_mm(lon, lat)
        G.relleno(Polygon([(x - 0.95, y - 0.6), (x + 0.95, y - 0.6), (x, y + 1.05)]), "tapa")
        cota = f"{z:.0f} m"
        if rotulo and not chico:
            sube = 2.9 if (ancla == "c" and dy > 0) else 0.0      # rótulo encima del triángulo: la cota no lo pisa
            g1 = texto(rotulo, "cursiva", 1.75, x + dx, y + dy + sube, ancla=ancla, espaciado=0.03)
            g2 = texto(cota, "palo", 1.45, x + dx, y + dy + sube - 2.9, ancla=ancla, espaciado=0.06)
            rotulos += [g1, g2]
        else:
            rotulos.append(texto(cota, "palo", alto(1.45, 1.5), x + dx, y + dy - 0.2, ancla=ancla, espaciado=0.06))
    for g in rotulos:
        G.relleno(g, "tapa")

    # curvas de nivel: marcado fino, sin pasar por debajo de los rótulos
    reserva = unary_union([g.minimum_rotated_rectangle.buffer(1.1) for g, z in G.rellenos if z == "tapa" and g.intersects(tierra)])
    for cota, lineas in d["principal"]["curvas"].items():
        resto = lineas.difference(reserva)
        tramos = [t for t in getattr(resto, "geoms", [resto]) if t.length >= 4.0]     # sin restos sueltos junto a los rótulos
        G.linea(MultiLineString(tramos), "curvas")
    for cota, lineas in d["recuadro"]["curvas"].items():
        G.linea(lineas, "curvas")
    for bloque in (d["principal"], d["recuadro"]):
        for isl in bloque["islotes"]:
            r = max(0.3 / f, math.sqrt(isl.area / math.pi))
            G.relleno(isl.centroid.buffer(r, quad_segs=8) if isl.area < 0.6 / f ** 2 else isl.buffer(0.05), "mar")

    # ── Recuadro de Darwin y Wolf ─────────────────────────────────────────
    R = C.REC_VENTANA
    G.txt("ISLAS DARWIN Y WOLF", "palo", alto(1.6), (R[0] + R[2]) / 2 + 2.0, R[1] - 6.6, "tapa", espaciado=0.26)
    for nombre, clave, dx, dy, ancla in (("Darwin", "Darwin", 3.0, 0.0, "i"), ("Wolf", "Wolf", -3.0, 0.0, "d")):
        lon, lat, _ = d["cumbres"][clave]
        x, y = C.geo_a_mm(lon, lat, C.REC_VENTANA, C.REC_CENTRO)
        G.txt(nombre, "cursiva", alto(1.9, 1.6), x + dx, y + dy, "mar", ancla=ancla, vertical="medio", espaciado=0.03)
    return G


# ── Reparto por capas ───────────────────────────────────────────────────────
def repartir(d, G):
    """Cada grabado va al tablero que se ve en ese punto."""
    capas = d["capas"]
    n = len(capas)
    vistas = [capas[k].difference(capas[k + 1]) if k < n - 1 else capas[k] for k in range(n)]
    por_capa = []
    for k in range(n):
        zona_tapa = k == n - 1
        rell, lin = [], []
        vista = vistas[k]
        for g, zona in G.rellenos:
            if (zona == "tapa" and not zona_tapa) or (zona == "mar" and zona_tapa):
                continue
            if g.intersects(vista):
                r = g.intersection(vista)
                if r.area > 0.004:
                    rell.append(r)
        for g, zona in G.lineas:
            if (zona in ("tapa", "curvas") and not zona_tapa) or (zona == "mar" and zona_tapa):
                continue
            if g.intersects(vista):
                r = g.intersection(vista)
                if r.length > 0.3:
                    lin.append(r)
        por_capa.append(dict(rellenos=unary_union(rell) if rell else None, lineas=lin))
    return vistas, por_capa


def montaje(d, k):
    """Lo que se marca u oculta en el tablero k para montarlo: huella de la capa siguiente y su nombre."""
    capas, f = d["capas"], d["factor"]
    marcas, textos = [], []
    if k < len(capas) - 1:
        arriba = capas[k + 1].difference(d["paspartu"].buffer(0.3 / f))
        huella = arriba.buffer(-0.45 / f)
        if not huella.is_empty:
            marcas.append(huella.boundary)
        rotulo = f"CAPA {k + 1} DE {len(capas)}  ·  {C.RANGOS[k].upper()}  ·  TINTE {C.NOMBRE_TINTE[k].upper()}"
        textos.append(texto(rotulo, "palo", 2.6 / f, W / 2, H - P - C.MARGEN / 2 - 2, espaciado=0.1, vertical="medio"))
    return marcas, textos


# ── Escritura ───────────────────────────────────────────────────────────────
def anillo_d(coords, f):
    pts = [f"{x * f:.3f},{(H - y) * f:.3f}" for x, y in coords]
    return "M" + " L".join(pts)


def geom_d(g, f, cerrar=True):
    trozos = []
    for p in getattr(g, "geoms", [g]):
        if p.is_empty:
            continue
        if p.geom_type == "Polygon":
            for an in [p.exterior, *p.interiors]:
                trozos.append(anillo_d(an.coords[:-1], f) + " Z")
        elif p.geom_type in ("LineString", "LinearRing"):
            trozos.append(anillo_d(p.coords, f))
        elif hasattr(p, "geoms"):
            trozos.append(geom_d(p, f))
    return " ".join(t for t in trozos if t)


def svg_capa(d, k, por_capa, f, ruta):
    g = d["capas"][k]
    marcas, textos = montaje(d, k)
    rell = [por_capa[k]["rellenos"]] if por_capa[k]["rellenos"] is not None else []
    partes = [f'<?xml version="1.0" encoding="UTF-8"?>',
              f'<svg xmlns="http://www.w3.org/2000/svg" width="{W * f:g}mm" height="{H * f:g}mm" viewBox="0 0 {W * f:g} {H * f:g}">',
              f'<title>Archipiélago de Galápagos · capa {k + 1} de {len(d["capas"])} · {C.RANGOS[k]}</title>',
              f'<desc>Art Galápagos. Contrachapado de {C.GROSOR:g} mm. Rojo = corte; negro relleno = grabado; azul = marcado. '
              f'Tinte: {C.NOMBRE_TINTE[k]}{" " + C.TINTES[k] if C.TINTES[k] else ""}. Medidas en mm, escala 1:1.</desc>']
    if rell or textos:
        partes.append(f'<g id="grabado" fill="#000000" stroke="none" fill-rule="evenodd"><path d="{geom_d(unary_union(rell + textos), f)}"/></g>')
    lin = por_capa[k]["lineas"] + marcas
    if lin:
        partes.append(f'<g id="marcado" fill="none" stroke="#0000ff" stroke-width="0.1" stroke-linecap="round" stroke-linejoin="round"><path d="{geom_d(unary_union(lin), f)}"/></g>')
    partes.append(f'<g id="corte" fill="none" stroke="#ff0000" stroke-width="0.1" stroke-linejoin="round"><path d="{geom_d(g, f)}"/></g>')
    partes.append("</svg>")
    ruta.write_text("\n".join(partes))


def mallas(d, destino):
    """Malla de cada tablero: cara de arriba triangulada y cantos, con normales propias.

    Las normales van por vértice (arriba en la cara, horizontales en el canto) porque la triangulación
    deja triángulos muy afilados y su normal calculada sale con ruido.
    """
    import mapbox_earcut as earcut
    from shapely.geometry.polygon import orient
    for k, g in enumerate(d["capas"]):
        vs, ns, tris, base = [], [], [], 0
        z0, z1 = k * C.GROSOR, (k + 1) * C.GROSOR
        for p in getattr(g, "geoms", [g]):
            p = orient(p, 1.0)                     # exterior antihorario, huecos horarios: el material queda a la izquierda
            anillos = [np.asarray(a.coords[:-1]) for a in [p.exterior, *p.interiors]]
            pts = np.vstack(anillos)
            fin = np.cumsum([len(a) for a in anillos]).astype(np.uint32)
            t = earcut.triangulate_float64(pts, fin).reshape(-1, 3)
            n = len(pts)
            vs.append(np.column_stack([pts, np.full(n, z1)]))
            ns.append(np.tile([0.0, 0.0, 1.0], (n, 1)))
            tris.append(t + base)
            base += n
            for a in anillos:
                m = len(a)
                sig = np.roll(a, -1, axis=0) - a
                nor = np.column_stack([sig[:, 1], -sig[:, 0]])
                nor /= np.maximum(np.linalg.norm(nor, axis=1, keepdims=True), 1e-9)
                nv = nor + np.roll(nor, 1, axis=0)                      # media de las dos aristas que llegan al vértice
                nv /= np.maximum(np.linalg.norm(nv, axis=1, keepdims=True), 1e-9)
                vs.append(np.column_stack([a, np.full(m, z1)]))
                vs.append(np.column_stack([a, np.full(m, z0)]))
                nn = np.column_stack([nv, np.zeros(m)])
                ns += [nn, nn]
                i = np.arange(m) + base
                j = np.roll(i, -1)
                tris.append(np.column_stack([i, i + m, j + m]))
                tris.append(np.column_stack([i, j + m, j]))
                base += 2 * m
        np.savez(destino / f"capa-{k + 1:02d}.npz", v=np.vstack(vs).astype("float32"), n=np.vstack(ns).astype("float32"),
                 t=np.vstack(tris).astype("int32"))


def vista_svg(d, por_capa, ruta, grabado_solo=False, ancho_linea=0.22):
    """SVG de todo lo que se ve desde arriba. grabado_solo: máscara en blanco y negro para la textura del render."""
    f = 1.0
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}mm" height="{H}mm" viewBox="0 0 {W} {H}">']
    if grabado_solo:
        out.append(f'<rect width="{W}" height="{H}" fill="#ffffff"/>')
    else:
        out.append('<defs><filter id="s" x="-5%" y="-5%" width="110%" height="110%"><feDropShadow dx="0.7" dy="0.9" stdDeviation="0.6" flood-color="#000" flood-opacity="0.55"/></filter></defs>')
        for k, g in enumerate(d["capas"]):
            color = C.TINTES[k] or "#dcc39a"
            out.append(f'<path d="{geom_d(g, f)}" fill="{color}" fill-rule="evenodd" stroke="#3a2414" stroke-width="0.12" filter="url(#s)"/>')
    tinta = "#000000" if grabado_solo else "#5a3a22"
    for k in range(len(d["capas"])):
        if por_capa[k]["rellenos"] is not None:
            out.append(f'<path d="{geom_d(por_capa[k]["rellenos"], f)}" fill="{tinta}" fill-rule="evenodd"/>')
        if por_capa[k]["lineas"]:
            out.append(f'<path d="{geom_d(unary_union(por_capa[k]["lineas"]), f)}" fill="none" stroke="{tinta}" stroke-width="{ancho_linea}" stroke-linecap="round"/>')
    out.append("</svg>")
    ruta.write_text("\n".join(out))


def textura_cantos(d, ruta, px=0.2):
    """Distancia al canto cortado más cercano de la capa visible: sirve para ahumar los bordes en el render."""
    import rasterio.features
    from affine import Affine
    from PIL import Image
    from scipy import ndimage as ndi
    nx, ny = int(W / px), int(H / px)
    af = Affine(px, 0, 0, 0, -px, H)
    tope = np.zeros((ny, nx), "uint8")
    for k, g in enumerate(d["capas"]):
        m = rasterio.features.rasterize([(g, 1)], out_shape=(ny, nx), transform=af, dtype="uint8").astype(bool)
        tope[m] = k
    borde = np.zeros_like(tope, bool)
    borde[:, 1:] |= tope[:, 1:] != tope[:, :-1]
    borde[1:, :] |= tope[1:, :] != tope[:-1, :]
    dist = ndi.distance_transform_edt(~borde) * px
    Image.fromarray((np.clip(dist / 2.0, 0, 1) * 255).astype("uint8")).save(ruta)
    Image.fromarray((tope * 28).astype("uint8")).save(ruta.with_name("capa-visible.png"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--factor", type=float, default=1.0)
    ap.add_argument("--textura", type=int, default=8000, help="ancho en píxeles de la textura de grabado")
    a = ap.parse_args()
    f = a.factor
    suf = "" if f == 1 else "-reducida"
    d = pickle.load(open(C.SALIDA / f"geom{suf}" / "capas.pkl", "rb"))
    fab = C.SALIDA / f"fabricacion{suf}"
    ren = C.SALIDA / f"render{suf}"
    for c in (fab, ren):
        c.mkdir(parents=True, exist_ok=True)

    G = componer(d, f)
    vistas, por_capa = repartir(d, G)
    pickle.dump(dict(por_capa=por_capa), open(ren / "grabados.pkl", "wb"))

    nombres = []
    for k in range(len(d["capas"])):
        rango = re.sub(r"[^0-9a-z]+", "-", C.RANGOS[k].replace("más de", "mas-de").lower()).strip("-")
        ruta = fab / f"capa-{k + 1:02d}-{rango}.svg"
        svg_capa(d, k, por_capa, f, ruta)
        nombres.append(ruta)
    pdfs = []
    for r in nombres:
        pdf = r.with_suffix(".pdf")
        subprocess.run(["rsvg-convert", "-f", "pdf", "-o", str(pdf), str(r)], check=True)
        pdfs.append(pdf)
    import pymupdf
    todo = pymupdf.open()
    for p in pdfs:
        with pymupdf.open(p) as doc:
            todo.insert_pdf(doc)
        p.unlink()
    todo.save(fab / "todas-las-capas.pdf", deflate=True, garbage=3)
    print("fabricación:", fab)

    mallas(d, ren)
    textura_cantos(d, ren / "cantos.png")
    vista_svg(d, por_capa, ren / "vista-plana.svg")
    subprocess.run(["rsvg-convert", "-w", "2000", "-o", str(ren / "vista-plana.png"), str(ren / "vista-plana.svg")], check=True)
    if True:
        vista_svg(d, por_capa, ren / "grabado.svg", grabado_solo=True, ancho_linea=0.22 / f)
        subprocess.run(["rsvg-convert", "-w", str(a.textura), "-o", str(ren / "grabado.png"), str(ren / "grabado.svg")], check=True)
    print("render:", ren)


if __name__ == "__main__":
    main()
