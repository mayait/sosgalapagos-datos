# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Póster 05 · Hachuras. Uso: python hachuras.py v1|v2|v3 salida.pdf

Dibuja Galápagos como la carta Dufour: solo trazos de tinta, sin grises ni imágenes.
"""
import os
import sys
import time
from multiprocessing import Pool

import numpy as np
from rasterio.features import rasterize
from rasterio.transform import Affine
from shapely import affinity
from shapely.geometry import box
from shapely.ops import unary_union

import geografia as G
import pdf as P
import trazos as T

AQUI = os.path.dirname(os.path.abspath(__file__))
FUENTES = os.environ.get("HACHURAS_FUENTES", "/tmp/hach/font")
EMBLEMA = os.environ.get("HACHURAS_EMBLEMA",
                         "/Users/julian/.orca/bots/sosgalapagos/entregas/carta-galapagos/emblema-art-galapagos.svg")
NEGRO, HUESO, SEPIA, AZUL = "#1E1A17", "#F3EEE2", "#4A3524", "#5D7C88"
R, I, TIT = (P.Letra(os.path.join(FUENTES, f)) for f in
             ("OldStandard-Regular.ttf", "OldStandard-Italic.ttf", "LibreCaslonDisplay-Regular.ttf"))
PLUMA = dict(corte=2.0, llena=30, gamma=.52, claro=.13, oscuro=1.75, curva_luz=1.5, largo=2.5, sep=.34, wmax=.45)

# nombre, longitud, latitud, cuerpo relativo, ángulo
ISLAS = [
    ("Isabela", -91.13, -1.135, 1.7, 0), ("Fernandina", -91.60, -0.585, 1.1, 0), ("Santiago", -90.72, -0.085, 1.1, 0),
    ("Santa Cruz", -90.335, -0.845, 1.2, 0), ("San Cristóbal", -89.40, -1.03, 1.2, 0),
    ("Floreana", -90.43, -1.425, 1.0, 0), ("Española", -89.68, -1.475, .85, 0), ("Pinta", -90.64, .60, .85, 0),
    ("Marchena", -90.47, .235, .85, 0), ("Genovesa", -89.955, .255, .8, 0), ("Santa Fe", -90.06, -.895, .75, 0),
    ("Pinzón", -90.665, -.69, .75, 0), ("Baltra", -90.185, -.42, .65, 0), ("Rábida", -90.70, -.475, .65, 0),
]
VOLCANES = [
    ("Wolf", -91.215, .075, 0), ("Ecuador", -91.63, .075, 0), ("Darwin", -91.075, -.185, 0), ("Alcedo", -90.865, -.50, 0),
    ("Sierra Negra", -91.12, -.992, 0), ("Cerro Azul", -91.60, -.865, 0), ("La Cumbre", -91.63, -.215, 0), ("Roca Redonda", -91.50, .268, 0),
]

VERSIONES = {
    "v1": dict(
        titulo="Islas Galápagos · hachuras · archipiélago", pagina=(1189, 841), margen=84.1, escala=370000,
        centro=(-90.45, -.408), pos=(573, 420.5), celda=.10, sigma=105, tierra=NEGRO, agua=NEGRO,
        pasos=(.6, 1.45, 2.6, 4.2, 6.4), gruesos=(.16, .13, .11, .085, .07), isla_pt=21, volcan_pt=15,
        islas=ISLAS, volcanes=VOLCANES, darwin_wolf=True, ecuador=True, cartela=(985, 160), cuerpo=1.0,
        oceano=(-91.43, -1.36), pie=8.0),
    "v2": dict(
        titulo="Isabela y Fernandina · hachuras", pagina=(594, 841), margen=59.4, escala=220000,
        centro=(-91.221, -.4455), pos=(294, 432), celda=.12, sigma=85, tierra=NEGRO, agua=NEGRO,
        pasos=(.6, 1.45, 2.6, 4.2, 6.4), gruesos=(.15, .12, .10, .08, .065), isla_pt=19, volcan_pt=14,
        islas=[("Isabela", -91.13, -1.114, 1.7, 0), ("Fernandina", -91.55, -.56, 1.15, 0),
               ("Santiago", -90.81, -.105, .8, 0)],
        volcanes=[(n, {"Roca Redonda": -91.555, "Ecuador": -91.60, "Darwin": -91.10}.get(n, lo), la, a)
                  for n, lo, la, a in VOLCANES], darwin_wolf=False, ecuador=True, cartela=(425, 118), cuerpo=.62, oceano=None, pie=6.2),
    "v3": dict(
        titulo="Islas Galápagos · hachuras · dos tintas", pagina=(841, 594), margen=59.4, escala=525000,
        centro=(-90.45, -.408), pos=(490, 297), celda=.09, sigma=140, tierra=SEPIA, agua=AZUL,
        pasos=(.75, 1.9, 3.6, 6.0, 9.2), gruesos=(.36, .30, .25, .20, .16), isla_pt=15, volcan_pt=10.5,
        islas=ISLAS, volcanes=VOLCANES, darwin_wolf=False, ecuador=True, cartela=(146, 120), cuerpo=.70,
        oceano=(-91.95, -1.32), pie=6.2),
}


def grabar_isla(a):
    k, hoja, isla, celda, sigma, recorte, estorbo, pluma = a
    z, za, dist, (x0, y0) = G.relieve(hoja, isla, celda, sigma, recorte)
    libre = np.ones(z.shape, bool)
    tr = Affine(celda, 0, x0, 0, celda, y0)
    if estorbo is not None and estorbo.intersects(box(*isla.bounds)):
        libre &= rasterize([estorbo], z.shape, transform=tr, dtype=np.uint8) == 0
    if recorte:
        libre &= rasterize([box(*recorte).buffer(-.3)], z.shape, transform=tr, dtype=np.uint8) > 0
    px, py, pw, ini = T.hachuras(z, za, dist, libre, celda, hoja.mm, pluma, semilla=1835 + k)
    return k, px + x0, py + y0, pw, ini


def barra(capa, x, y, total_mm, partes, alto=1.5, g=.12):
    """Escala gráfica de dos filas de cuadros alternos, centrada en x."""
    x0 = x - total_mm / 2
    capa.rect(x0, y, x0 + total_mm, y + alto, g)
    for i in range(partes):
        a = x0 + total_mm * i / partes
        m = y if i % 2 == 0 else y + alto / 2
        capa.rect(a, m, a + total_mm / partes, m + alto / 2)
    return x0


def rotular(capa, huecos, letra, s, x, y, pt, aire=.9, **k):
    ops, w = P.texto(letra, s, x, y, pt, **k)
    capa.trazado(ops)
    # se cierra el hueco entre palabras: que no quede un trozo de línea entre «Santa» y «Fe»
    huecos.append(P.hueco(ops, aire).buffer(pt * .13).buffer(-pt * .13))
    return w


def costa(capa, islas, recorte, grueso=.17, sombra=.2):
    """Contorno fino, cargado de tinta al sureste: la costa también recibe la luz del noroeste."""
    u = unary_union(islas)
    if recorte is not None:
        capa.linea(unary_union([i.exterior for i in islas]).intersection(recorte), grueso)
        u = u.intersection(recorte)
    else:
        for i in islas:
            capa.linea(i.exterior, grueso)
    capa.superficie(affinity.translate(u, sombra, sombra).difference(u))


def main(v, salida):
    c, t0 = VERSIONES[v], time.time()
    W, H = c["pagina"]
    doc = P.PDF(W, H, c["titulo"])
    doc.capa("Papel", HUESO).rect(0, 0, W, H)
    marco, agua, orilla = doc.capa("Marco", c["tierra"]), doc.capa("Líneas de agua", c["agua"]), doc.capa("Costas", c["tierra"])
    m, q = c["margen"], c["cuerpo"]
    marco.rect(m, m, W - m, H - m, .55 * max(q, .8))
    marco.rect(m + 2.2 * q, m + 2.2 * q, W - m - 2.2 * q, H - m - 2.2 * q, .18)
    dentro = (m + 2.2 * q, m + 2.2 * q, W - m - 2.2 * q, H - m - 2.2 * q)
    caja = box(*dentro)

    hoja = G.Hoja(c["escala"], *c["centro"], *c["pos"])
    islas = [i for i in G.costas(hoja) if i.intersects(caja)]
    corta = not all(caja.contains(i) for i in islas)
    rot = P.Capa("Rótulos", c["tierra"])
    azul = P.Capa("Rótulos del mar", c["agua"])
    huecos = []

    # --- nombres
    for n, lo, la, k, ang in c["islas"]:
        x, y = hoja.xy(lo, la)
        rotular(rot, huecos, R, n, x, y, c["isla_pt"] * k, aire=1.5 * q ** .5, espacio=.30 if k > 1.5 else .20,
                versalita=.80, angulo=ang)
    for n, lo, la, ang in c["volcanes"]:
        x, y = hoja.xy(lo, la)
        rotular(rot, huecos, I, n, x, y, c["volcan_pt"], aire=.75, espacio=.04, angulo=ang)
    if c["oceano"]:
        x, y = hoja.xy(*c["oceano"])
        rotular(azul, huecos, I, "Océano Pacífico", x, y, 30 * q, espacio=.35)

    # --- cartela
    x, y = c["cartela"]
    if v == "v2":
        rotular(rot, huecos, TIT, "ISABELA", x, y, 52, espacio=.16)
        rotular(rot, huecos, I, "y", x, y + 11, 21)
        rotular(rot, huecos, TIT, "FERNANDINA", x, y + 24, 33, espacio=.14)
        y += 33
        sub = "Islas Galápagos"
    else:
        rotular(rot, huecos, TIT, "ISLAS", x, y, 46 * q, espacio=.42)
        rotular(rot, huecos, TIT, "GALÁPAGOS", x, y + 31 * q, 78 * q, espacio=.12)
        y += 42 * q
        sub = "dibujadas con hachuras"
    rotular(rot, huecos, I, sub, x, y, 21 * max(q, .72), espacio=.03)
    y += 7 * q
    rot.linea(G.LineString([(x - 11 * q, y), (x + 11 * q, y)]), .15)
    y += 10 * q
    cu = 10.5 * max(q, .78)
    rotular(rot, huecos, R, "Escala 1:" + format(c["escala"], ",").replace(",", "\u00a0"), x, y, cu + .5, espacio=.05)
    km, mn, pk, pm = {"v1": (40, 20, 4, 4), "v2": (20, 10, 4, 5), "v3": (40, 20, 4, 4)}[v]
    for total, uni, partes, nombre in ((km, 1000, pk, "kilómetros"), (mn, 1852, pm, "millas náuticas")):
        y += 8.5 * max(q, .75)
        largo = total * uni / hoja.mm
        x0 = barra(rot, x, y, largo, partes)
        for i in range(partes + 1):
            rotular(rot, huecos, R, str(total * i // partes), x0 + largo * i / partes, y - 1.1, cu * .78)
        rotular(rot, huecos, I, nombre, x, y + 5.0 * max(q, .85), cu * .9, espacio=.03)
        y += 5.0 * max(q, .85)

    # --- Darwin y Wolf, en recuadro y a mayor escala
    extra = []
    if c["darwin_wolf"]:
        bx0, by0 = dentro[0] + 14, dentro[1] + 14
        bw, bh = 124, 72
        marco.rect(bx0, by0, bx0 + bw, by0 + bh, .18); marco.rect(bx0 + 1, by0 + 1, bx0 + bw - 1, by0 + bh - 1, .10)
        huecos.append(box(bx0, by0, bx0 + bw, by0 + bh).buffer(1))
        for nom, lo, la, fx in (("Darwin", -92.0032, 1.6775, .27), ("Wolf", -91.8185, 1.3845, .71)):
            h2 = G.Hoja(100000, lo, la, bx0 + bw * fx, by0 + 29)
            zona = box(bx0 + 2, by0 + 2, bx0 + bw - 2, by0 + bh - 2)
            dw = [i for i in G.costas(h2, .05) if zona.contains(i) and i.distance(zona.centroid) < 60]
            extra.append((h2, dw))
            rotular(rot, huecos, R, nom, bx0 + bw * fx, by0 + 57.5, c["isla_pt"] * .72, espacio=.2, versalita=.8)
        rotular(rot, huecos, I, "al noroeste del archipiélago, a escala 1:100\u00a0000", bx0 + bw / 2, by0 + 66, 10.5, espacio=.02)

    estorbo = unary_union(huecos)
    # --- mar
    if c["ecuador"]:
        _, ye = hoja.xy(-90.5, 0)
        ye = float(ye)
        s = "Línea equinoccial"
        xe = {"v1": hoja.xy(-89.62, 0)[0], "v2": hoja.xy(-91.045, 0)[0], "v3": hoja.xy(-89.62, 0)[0]}[v]
        ops, _ = P.texto(I, s, float(xe), ye - 1.3, 12.5 * max(q, .8), espacio=.08)
        azul.trazado(ops)
        lin = G.LineString([(dentro[0], ye), (dentro[2], ye)])
        lejos = unary_union([i.buffer(c["pasos"][-1] + 1.6) for i in islas])
        agua.linea(lin.difference(lejos).difference(estorbo), .10)
    for g, lin in zip(c["gruesos"], G.lineas_de_agua(islas, c["pasos"], dentro, estorbo)):
        agua.linea(lin, g)
    for h2, dw in extra:
        for g, lin in zip(c["gruesos"][:4], G.lineas_de_agua(dw, c["pasos"][:4], dentro, None)):
            agua.linea(lin, g)
    costa(orilla, islas, caja if corta else None)

    # --- tierra: un proceso por isla
    tareas, nombres = [], {}
    for k, isla in enumerate(islas):
        if isla.area < .8:
            continue
        rec = dentro if not caja.contains(isla) else None
        tareas.append((k, hoja, isla, c["celda"], c["sigma"], rec, estorbo, PLUMA | c.get("pluma", {})))
    k = len(islas)
    for h2, dw in extra:
        costa(orilla, dw, None)
        for isla in dw:
            if isla.area > 4:
                tareas.append((k, h2, isla, .1, 45, None, None, PLUMA))
                k += 1
    for t in tareas:
        ce = t[2].representative_point()
        nombres[t[0]] = min(ISLAS, key=lambda n: np.hypot(*(np.array(hoja.xy(n[1], n[2])) - [ce.x, ce.y])))[0]
    nombres.update({t[0]: n for t, n in zip([t for t in tareas if t[0] >= len(islas)], ("Darwin", "Wolf"))})
    capas, total, finos = {}, 0, 9.
    # las islas grandes primero y aparte: Isabela sola pide más de 1 GB
    with Pool(int(os.environ.get("HACHURAS_PROCESOS", 4)), maxtasksperchild=4) as pool:
        for k, px, py, pw, ini in pool.imap(grabar_isla, tareas):
            n = nombres[k]
            if n not in capas:
                capas[n] = doc.capa("Hachuras · " + n, c["tierra"])
            capas[n].poligonos(T.contornos(px, py, pw, ini))
            total += len(ini) - 1
            if len(pw):
                finos = min(finos, pw.min())

    # --- pie y emblema, fuera del marco
    yb = H - m + 9 * max(q, .75)
    lado = 24 * max(q, .72)
    rot2 = doc.capa("Pie", c["tierra"])
    for ops, regla in P.svg_emblema(EMBLEMA, W / 2 - lado / 2, H - m + (m - lado) / 2, lado):
        rot2.trazado(ops, regla)
    pies = ("Relieve: Copernicus DEM GLO-30, © DLR e.V. 2010–2014 y © Airbus Defence and Space GmbH 2014–2018,",
            "facilitado bajo COPERNICUS por la Unión Europea y la ESA; todos los derechos reservados.")
    pied = ("Costas: © colaboradores de OpenStreetMap (ODbL). Lámina para mirar,", "no para navegar. Art Galápagos, 2026.")
    for j, s in enumerate(pies):
        rot2.trazado(P.texto(R, s, m, yb + j * c["pie"] * .47, c["pie"], ancla="i", espacio=.01)[0])
    for j, s in enumerate(pied):
        rot2.trazado(P.texto(R, s, W - m, yb + j * c["pie"] * .47, c["pie"], ancla="f", espacio=.01)[0])
    doc.capas += [azul, rot]
    doc.guardar(salida)
    print(f"{v}: {total} trazos, grosor mínimo {finos:.3f} mm, {os.path.getsize(salida) / 1e6:.1f} MB, {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
