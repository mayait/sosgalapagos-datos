# Art Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: puede reutilizarse dando crédito.
"""Carteles turísticos de época de Galápagos con la isla en relieve (Blender).

    python cartel.py v1 [v2 …]      # todas si no se da ninguna
    ESCALA=0.5 python cartel.py v1  # prueba rápida a media resolución

Cada versión es una función que compone el cartel en 50 × 70 cm (vista previa
de 2143 × 3000 px). El relieve lo hace `relieve.py` con Blender; aquí se ponen
las tintas planas, los textos, las rutas, la luz del relieve y el envejecido.
"""
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))   # con python -I
import imprenta as I
import relieve
import terreno

AQUI = Path(__file__).resolve().parent
SALIDA = Path(os.environ.get("SALIDA", AQUI / "salida"))
ESC = float(os.environ.get("ESCALA", str(2 / 3)))   # vista previa: 2000 px de alto
W, H = round(2143 * ESC), round(3000 * ESC)

CREDITOS = ("RELIEVE: COPERNICUS GLO-30 © DLR E.V. 2010–2014 Y © AIRBUS DEFENCE AND SPACE GMBH 2014–2018, "
            "PROGRAMA COPERNICUS (UE/ESA)  ·  COSTA: © COLABORADORES DE OPENSTREETMAP (ODBL)")

# Lugares (lon, lat). Puertos y cumbres comprobados con la carta y el DEM.
LUG = {
    "Puerto Villamil": (-90.966, -0.957), "Puerto Ayora": (-90.313, -0.745),
    "Puerto Baquerizo Moreno": (-89.610, -0.901), "Puerto Velasco Ibarra": (-90.486, -1.275),
    "Baltra": (-90.266, -0.453),
    "Wolf": (-91.36, 0.02), "Darwin": (-91.28, -0.18), "Alcedo": (-91.12, -0.43),
    "Sierra Negra": (-91.17, -0.82), "Cerro Azul": (-91.41, -0.92), "Ecuador": (-91.53, -0.02),
    "La Cumbre": (-91.55, -0.37),
}


def s(v):
    """Escala px de la vista previa (los diseños se escriben para 2143 × 3000)."""
    return v * ESC


def mapa(lz, marco, x0, y0, semillas, vecinas, tintas, luz_kw, tinte_alto=None, antes_isla=None,
         sobre_isla=None, aguas=None):
    """Pinta el recuadro del mapa en el lienzo: mar, islas planas, textos bajo la isla, isla, luz.

    tintas: dict con mar, tierra, vecina, costa, sombra_mar, sombra_tierra, luz.
    antes_isla(capa_fn): pinta lo que la isla tapa (los rótulos grandes sobre el mar).
    sobre_isla(): pinta lo que va sobre la isla y recibe la luz (rótulos, rutas).
    """
    Wm, Hm = marco.W, marco.H
    sub = I.Lienzo(Wm, Hm, tintas["mar"])
    todas = terreno.mascara(terreno.elegir(semillas + vecinas) if vecinas else [], marco)
    isla = terreno.mascara(terreno.elegir(semillas), marco)
    # todas las tierras del recuadro que no son la protagonista ni vecinas elegidas: planas también
    resto = terreno.mascara([p for p in terreno.poligonos()
                             if p.bounds[2] > marco.lon0 and p.bounds[0] < marco.lon1
                             and p.bounds[3] > marco.lat0 and p.bounds[1] < marco.lat1], marco)
    planas = np.clip(resto - isla, 0, 1)
    if aguas:   # «líneas de agua» de los grabados del XIX: costas repetidas mar adentro
        from scipy import ndimage as ndi
        dist = ndi.distance_transform_edt(np.maximum(resto, isla) < 0.5)
        for dpx, op in aguas:
            sub.pintar(np.clip(1 - np.abs(dist - dpx) / s(1.6), 0, 1), tintas["costa"], op)
    sub.pintar(planas, tintas["vecina"])
    sub.pintar(I.contorno(planas, s(1.3) + 0.4), tintas["costa"], 0.85)
    if antes_isla:
        antes_isla(sub)
    sub.pintar(isla, tintas["tierra"])
    if tinte_alto:
        z = terreno.dem(marco, Wm, Hm)
        # tintas hipsométricas en rampa continua: (cota, color) de abajo arriba
        cotas = np.array([k for k, _ in tinte_alto], np.float32)
        cols = np.array([I.hexa(cc) for _, cc in tinte_alto])
        piel = np.stack([np.interp(z, cotas, cols[:, i]) for i in range(3)], -1)
        sub.a = sub.a * (1 - isla[..., None]) + piel * isla[..., None]
    sub.pintar(I.contorno(isla, s(1.2) + 0.4), tintas["costa"], 0.7)
    if sobre_isla:
        sobre_isla(sub)
    # luz del relieve (receta del banco de relieve; el mar no se ilumina por rebote)
    L = relieve.luz(luz_kw.pop("nombre"), marco, semillas, isla, **luz_kw)
    sm, st = I.hexa(tintas["sombra_mar"]), I.hexa(tintas.get("sombra_tierra", "#52301c"))
    sombra = sm * (1 - isla[..., None]) + st * isla[..., None]
    Lc = np.clip(L, 0, None)[..., None]
    a = sub.a
    oscuro = a * (sombra + (1 - sombra) * np.clip(Lc, 0, 1))
    claro = a + (I.hexa(tintas["luz"]) - a) * np.clip((Lc - 1) * 1.2, 0, 0.6)
    sub.a = np.where(Lc < 1, oscuro, claro)
    lz.a[y0:y0 + Hm, x0:x0 + Wm] = sub.a
    return isla


def escala(c, marco, x, y, km, f, tramos=5):
    """Escala gráfica de época: barra de tramos alternos y cifras en km."""
    from PIL import ImageDraw
    d = ImageDraw.Draw(c)
    largo = km / marco.km_px
    alto = max(3, s(12))
    paso = largo / tramos
    d.rectangle([x, y, x + largo, y + alto], outline=255, width=max(1, round(s(2))))
    for i in range(tramos):
        if i % 2 == 0:
            d.rectangle([x + i * paso, y, x + (i + 1) * paso, y + alto], fill=255)
    for i in (0, tramos):
        I.rotulo(c, str(int(km * i / tramos)), f, x + i * paso, y - s(10), "c")
    I.rotulo(c, "kilómetros", f, x + largo + s(16), y + alto, "i")


def marco_poster(lz, rect, color, grosor=3, doble=None):
    x0, y0, x1, y1 = rect
    c = lz.capa()
    from PIL import ImageDraw
    d = ImageDraw.Draw(c)
    d.rectangle([x0, y0, x1, y1], outline=255, width=max(1, round(grosor)))
    if doble:
        g = doble
        d.rectangle([x0 - g, y0 - g, x1 + g, y1 + g], outline=255, width=max(1, round(grosor * 0.4)))
    lz.pintar(lz.m(c), color)


def emblema(px):
    """Emblema de Art Galápagos (emblema.svg) como máscara L de px × px; None si no se puede."""
    import shutil
    import subprocess
    svg = AQUI / "emblema.svg"
    rsvg = shutil.which("rsvg-convert")
    if not (svg.exists() and rsvg):
        return None
    png = AQUI / "trabajo" / f"emblema-{px}.png"
    if not png.exists():
        png.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run([rsvg, "-w", str(px), "-h", str(px), "-o", str(png), str(svg)], check=True)
    return Image.open(png).getchannel("A")


def pie(lz, y, color, ancho_txt):
    """Pie fuera del marco: marca y créditos de los datos, como el pie de imprenta."""
    c = lz.capa()
    f = I.fuente("Jost[wght].ttf", s(17), 500)
    x0, x1 = I.rotulo(c, "ART GALÁPAGOS", f, W / 2, y, "c", interletra=0.35)
    em = emblema(round(s(40)))
    if em is not None:   # el emblema de la colección, a la izquierda de la marca
        c.paste(255, (round(x0 - s(14) - em.width), round(y - s(9) - em.height / 2)), em)
    f2 = I.fuente("Jost[wght].ttf", s(10.5), 400)
    I.rotulo(c, CREDITOS, f2, W / 2, y + s(24), "c", interletra=0.06)
    lz.pintar(lz.m(c), color, 0.85)


# ═════════════════════════════ V1 · ISABELA ═════════════════════════════
def v1():
    """Isabela y Fernandina. Cartel de 1905 en la paleta de la referencia: mar celeste,
    tierra crema, rutas rojas; rotulación art nouveau y grotescas condensadas."""
    tin = dict(papel="#efe6d2", mar="#a9c3d6", tierra="#e4cf9c", vecina="#e8dab4", costa="#4a3b2c",
               tinta="#1c1a1f", rojo="#b5402a", sombra_mar="#3d4a66", sombra_tierra="#52301c",
               luz="#fffaf0")
    lz = I.Lienzo(W, H, tin["papel"], semilla=11)
    X0, Y0, X1, Y1 = round(s(78)), round(s(250)), round(s(2065)), round(s(2745))
    marco = terreno.Marco(-92.30, -90.50, 0.83, X1 - X0, Y1 - Y0)

    def P(nom):
        x, y = marco.px(*LUG[nom])
        return float(x), float(y)

    def antes(sub):
        c = Image.new("L", (sub.W, sub.H), 0)
        # gran rótulo «ISABELA» que la isla tapa en parte, como «LA CORSE»
        f = I.fuente("Smythe-Regular.ttf", s(560))
        I.rotulo(c, "ISABELA", f, s(40), s(905), "i", interletra=-0.01, escala_x=1.0, ancho=s(1900))
        t = I.ajustar("LAS ISLAS ENCANTADAS", "LeagueGothic[wdth].ttf", s(1900), 0.02)
        I.rotulo(c, "LAS ISLAS ENCANTADAS", I.fuente("LeagueGothic[wdth].ttf", t), s(44), s(300), "i",
                 interletra=0.02)
        f = I.fuente("Federant-Regular.ttf", s(84))
        I.rotulo(c, "del Pacífico ecuatorial", f, s(1945), s(420), "d")
        sub.pintar(I.Lienzo.m(c), tin["tinta"])
        # subrayado doble, como en los carteles de época
        r = np.zeros((sub.H, sub.W), np.float32)
        r[round(s(330)):round(s(337)), round(s(44)):round(s(1100))] = 1
        r[round(s(350)):round(s(353)), round(s(44)):round(s(1100))] = 1
        sub.pintar(r, tin["tinta"])

    def sobre(sub):
        Wm, Hm = sub.W, sub.H
        # Línea equinoccial
        _, ye = marco.px(-91, 0.0)
        eq = I.trazo(Wm, Hm, [(0, float(ye)), (Wm, float(ye))], s(2.4), trazos=(s(16), s(10)), curva=False)
        sub.pintar(eq, tin["tinta"], 0.85)
        c = Image.new("L", (Wm, Hm), 0)
        f = I.fuente("Jost[wght].ttf", s(30), 500)
        I.rotulo(c, "LÍNEA EQUINOCCIAL  0°", f, s(36), ye + s(44), "i", interletra=0.25)
        # travesía: de Puerto Ayora (fuera del mapa, al este) a Puerto Villamil, y la vuelta
        # por el oeste de Isabela y el canal Bolívar
        pv = P("Puerto Villamil")
        ruta = [(Wm + 20, marco.px(-90.30, -0.80)[1]), marco.px(-90.62, -0.93), pv]
        ruta = [tuple(map(float, q)) for q in ruta]
        sub.pintar(I.trazo(Wm, Hm, ruta, s(4.2)), tin["rojo"])
        crucero = [pv, marco.px(-91.10, -1.11), marco.px(-91.50, -1.06), marco.px(-91.73, -0.76),
                   marco.px(-91.80, -0.40), marco.px(-91.72, -0.13), marco.px(-91.60, 0.08),
                   marco.px(-91.40, 0.24), marco.px(-91.12, 0.25), marco.px(-90.90, 0.12),
                   marco.px(-90.72, -0.06), (Wm + 20, marco.px(-90.4, -0.10)[1])]
        crucero = [tuple(map(float, q)) for q in crucero]
        sub.pintar(I.trazo(Wm, Hm, crucero, s(3.0), trazos=(s(22), s(12))), tin["rojo"])
        # puertos
        cp = Image.new("L", (Wm, Hm), 0)
        I.punto(cp, *pv, s(11))
        fp = I.fuente("LeagueGothic[wdth].ttf", s(56))
        I.rotulo(c, "PUERTO VILLAMIL", fp, pv[0] + s(24), pv[1] + s(70), "i", interletra=0.04)
        sub.pintar(I.Lienzo.m(cp), tin["rojo"])
        fr = I.fuente("Federant-Regular.ttf", s(40))
        I.rotulo(c, "a Puerto Ayora", fr, Wm - s(34), marco.px(-90.3, -0.80)[1] - s(18), "d")
        # cumbres
        fc = I.fuente("IMFeENit28P.ttf", s(36))
        for nom, alt, dx, dy, al in [("Wolf", 1707, 30, 62, "c"), ("Darwin", 1330, 50, 10, "i"),
                                      ("Alcedo", 1130, 60, 10, "i"), ("Sierra Negra", 1124, 10, -60, "c"),
                                      ("Cerro Azul", 1640, -20, 60, "c"), ("Ecuador", 790, 16, 50, "i"),
                                      ("La Cumbre", 1476, 0, 70, "c")]:
            x, y = P(nom)
            I.rotulo(c, f"V. {nom}" if nom not in ("Cerro Azul", "La Cumbre") else nom, fc,
                     x + s(dx), y + s(dy), al)
            I.rotulo(c, f"{alt} m", I.fuente("IMFeENit28P.ttf", s(26)), x + s(dx), y + s(dy) + s(28), al)
        fi = I.fuente("IMFeENsc28P.ttf", s(46))
        I.rotulo(c, "FERNANDINA", fi, *marco.px(-91.555, -0.535), "c", interletra=0.12)
        I.rotulo(c, "SANTIAGO", I.fuente("IMFeENsc28P.ttf", s(34)), *marco.px(-90.72, -0.30), "c",
                 interletra=0.12)
        x, y = marco.px(-91.445, -0.265)
        I.punto(c, x, y, s(4))
        I.rotulo(c, "Punta Espinoza", I.fuente("IMFeENit28P.ttf", s(30)), x - s(10), y - s(10), "d")
        x, y = marco.px(-91.03, -0.99)
        I.rotulo(c, "Muro de las Lágrimas", I.fuente("IMFeENit28P.ttf", s(30)), x - s(20), y, "d")
        # océano y escala gráfica, en el mar vacío del sur
        I.rotulo(c, "OCÉANO  PACÍFICO", I.fuente("IMFeENit28P.ttf", s(64)), Wm * 0.62, Hm - s(150), "c",
                 interletra=0.45)
        escala(c, marco, s(60), Hm - s(70), 50, I.fuente("IMFeENrm28P.ttf", s(26)))
        sub.pintar(I.Lienzo.m(c), tin["tinta"])

    mapa(lz, marco, X0, Y0, [LUG["Sierra Negra"], LUG["La Cumbre"]], [],
         dict(mar=tin["mar"], tierra=tin["tierra"], vecina=tin["vecina"], costa=tin["costa"],
              sombra_mar=tin["sombra_mar"], sombra_tierra=tin["sombra_tierra"], luz=tin["luz"]),
         dict(nombre="isabela", exag=5.0, zocalo_km=1.0, azimut=315, elevacion=22, disco=3, malla=1.5,
              bumping=0.8),
         tinte_alto=[(0, "#f2e4c0"), (250, "#ead4a2"), (650, "#dfc08a"), (1100, "#cfa977"), (1700, "#ba9262")],
         antes_isla=antes, sobre_isla=sobre)

    # textos sobre el papel: cabecera y pie dentro del marco, columna izquierda sobre el mar
    c = lz.capa()
    f = I.fuente("Jost[wght].ttf", s(92), 400)
    I.rotulo(c, "ISLAS GALÁPAGOS · ECUADOR", f, W / 2, s(200), "c", interletra=0.14, ancho=s(1860))
    lz.pintar(lz.m(c), tin["tinta"])
    marco_poster(lz, (X0, Y0, X1, Y1), tin["tinta"], s(3.2))
    marco_poster(lz, (X0, s(70), X1, Y1 + s(170)), tin["tinta"], s(3.2))
    # columna izquierda (sobre el mar, plana)
    c = lz.capa()
    xi = X0 + s(60)
    fA = I.fuente("Federant-Regular.ttf", s(96))
    fB = I.fuente("Federant-Regular.ttf", s(64))
    fC = I.fuente("LeagueGothic[wdth].ttf", s(92))
    y = Y0 + s(1300)
    I.rotulo(c, "Seis volcanes", fA, xi, y, "i"); y += s(86)
    I.rotulo(c, "en una sola isla", fB, xi + s(30), y, "i"); y += s(170)
    I.rotulo(c, "PINGÜINOS", fC, xi, y, "i"); y += s(84)
    I.rotulo(c, "en la línea del ecuador", fB, xi, y, "i"); y += s(150)
    I.rotulo(c, "Cormoranes", fA, xi, y, "i"); y += s(80)
    I.rotulo(c, "que no vuelan", fB, xi + s(30), y, "i"); y += s(150)
    I.rotulo(c, "IGUANAS MARINAS", fC, xi, y, "i"); y += s(80)
    I.rotulo(c, "sobre la lava", fB, xi + s(30), y, "i")
    # pie dentro del marco
    yb = Y1 + s(100)
    fD = I.fuente("Josefin Sans[wght].ttf".replace(" ", ""), s(56), 400)
    I.rotulo(c, "A mil kilómetros", fD, X0 + s(40), yb - s(16), "i", interletra=0.06)
    I.rotulo(c, "del continente", fD, X0 + s(140), yb + s(52), "i", interletra=0.06)
    lz.pintar(lz.m(c), tin["tinta"])
    c = lz.capa()
    I.rotulo(c, "LAT. 0°", I.fuente("LeagueGothic[wdth].ttf", s(150)), X1 - s(60), yb + s(55), "d",
             interletra=0.25)
    lz.pintar(lz.m(c), tin["rojo"])
    pie(lz, Y1 + s(215), tin["tinta"], W)
    lz.envejecer(1.0)
    return lz


def rayos(sub, cx, cy, n, color, op=1.0):
    """Abanico de rayos art déco centrado en (cx, cy), en tinta plana (n rayos claros)."""
    H2, W2 = sub.H * 2, sub.W * 2
    yy, xx = np.mgrid[0:H2, 0:W2].astype(np.float32)
    ang = np.arctan2(yy - cy * 2, xx - cx * 2)
    m = (np.sin(ang * n) > 0.15).astype(np.float32)
    m = np.asarray(Image.fromarray(m).resize((sub.W, sub.H), Image.BILINEAR), np.float32)
    sub.pintar(m, color, op)


# ═════════════════════════════ V2 · SANTA CRUZ ═════════════════════════════
def v2():
    """Santa Cruz en el centro del archipiélago. Cartel art déco de 1930: mar turquesa con
    abanico de rayos, letras de palo seco condensadas y una display déco, coral y oro."""
    tin = dict(papel="#f0e7d3", mar="#3f8f93", rayo="#4c9b9c", vecina="#e9dcb8", costa="#1f3340",
               tinta="#1b2633", rojo="#d4552f", oro="#d8a444", sombra_mar="#0f2a33",
               sombra_tierra="#52301c", luz="#fff6e2")
    lz = I.Lienzo(W, H, tin["papel"], semilla=23)
    X0, Y0, X1, Y1 = round(s(96)), round(s(560)), round(s(2047)), round(s(2640))
    marco = terreno.Marco(-90.745, -90.025, -0.370, X1 - X0, Y1 - Y0)
    sc = (-90.35, -0.63)

    def P(lon, lat):
        x, y = marco.px(lon, lat)
        return float(x), float(y)

    def antes(sub):
        rayos(sub, *P(-90.34, -0.62), 18, tin["rayo"])
        # la travesía a Floreana pasa por detrás del título
        flo = [P(-90.313, -0.745), P(-90.36, -0.85), P(-90.42, -0.98), (P(-90.47, 0)[0], sub.H + 20)]
        sub.pintar(I.trazo(sub.W, sub.H, flo, s(4.4)), tin["rojo"])
        c = Image.new("L", (sub.W, sub.H), 0)
        f = I.fuente("BigShouldersDisplay[wght].ttf", s(470), 900)
        I.rotulo(c, "SANTA CRUZ", f, sub.W / 2 - s(40), s(1780), "c", interletra=0.03, ancho=s(1640))
        sub.pintar(I.Lienzo.m(c), tin["papel"])
        c = Image.new("L", (sub.W, sub.H), 0)
        f = I.fuente("PoiretOne-Regular.ttf", s(74))
        I.rotulo(c, "EN EL CENTRO DEL ARCHIPIÉLAGO", f, sub.W / 2 - s(40), s(1930), "c", interletra=0.16)
        sub.pintar(I.Lienzo.m(c), tin["oro"])

    def sobre(sub):
        Wm, Hm = sub.W, sub.H
        pa = P(-90.313, -0.745)
        # travesías en lancha desde Puerto Ayora (los otros puertos quedan fuera del mapa)
        rutas = [([pa, P(-90.45, -0.80), P(-90.62, -0.845), (-20, P(0, -0.86)[1])], "a Puerto Villamil · Isabela"),
                 ([pa, P(-90.22, -0.80), P(-90.10, -0.865), (Wm + 20, P(0, -0.875)[1])], "a Puerto Baquerizo Moreno")]
        for ruta, _ in rutas:
            sub.pintar(I.trazo(Wm, Hm, ruta, s(4.4)), tin["rojo"])
        # carretera: canal de Itabaca → parte alta → Puerto Ayora
        ca = [P(-90.276, -0.488), P(-90.30, -0.53), P(-90.355, -0.585), P(-90.385, -0.625),
              P(-90.36, -0.665), P(-90.33, -0.695), P(-90.318, -0.725), pa]
        sub.pintar(I.trazo(Wm, Hm, ca, s(3.4), trazos=(s(14), s(9))), tin["rojo"], 0.95)
        # Baltra–Itabaca (barcaza)
        sub.pintar(I.trazo(Wm, Hm, [P(-90.272, -0.465), P(-90.276, -0.488)], s(3.4)), tin["rojo"])
        c = Image.new("L", (Wm, Hm), 0)
        cp = Image.new("L", (Wm, Hm), 0)
        I.punto(cp, *pa, s(12))
        I.punto(cp, *P(-90.266, -0.455), s(8))
        sub.pintar(I.Lienzo.m(cp), tin["rojo"])
        fP = I.fuente("BigShouldersDisplay[wght].ttf", s(60), 800)
        I.rotulo(c, "PUERTO AYORA", fP, pa[0] + s(70), pa[1] + s(92), "i", interletra=0.08)
        fl = I.fuente("JosefinSans[wght].ttf", s(31), 600)
        fi = I.fuente("JosefinSans[wght].ttf", s(27), 600)
        for txt, lon, lat, al, dx, dy in [("Los Gemelos", -90.385, -0.625, "d", -18, 8),
                                          ("Bellavista", -90.33, -0.695, "i", 16, 6),
                                          ("Santa Rosa", -90.40, -0.655, "d", -14, 26),
                                          ("Bahía Tortuga", -90.338, -0.763, "d", -40, 62)]:
            x, y = P(lon, lat)
            I.punto(c, x, y, s(5))
            I.rotulo(c, txt, fi, x + s(dx), y + s(dy), al)
        x, y = P(-90.326, -0.643)
        I.rotulo(c, "Cerro Crocker  864 m", fi, x + s(20), y - s(6), "i")
        I.rotulo(c, "Canal de Itabaca", fi, *P(-90.318, -0.462), "d")
        for txt, lon, lat, al in [("BALTRA", -90.235, -0.42, "i"), ("SANTA FE", -90.065, -0.775, "c"),
                                  ("PINZÓN", -90.665, -0.665, "c"), ("RÁBIDA", -90.69, -0.43, "i")]:
            I.rotulo(c, txt, fl, *P(lon, lat), al, interletra=0.22)
        I.rotulo(c, "AEROPUERTO", I.fuente("JosefinSans[wght].ttf", s(24), 600), *P(-90.225, -0.455), "i",
                 interletra=0.2)
        f2 = I.fuente("JosefinSans[wght].ttf", s(30), 400)
        I.rotulo(c, "A PUERTO VILLAMIL · ISABELA", f2, s(30), P(0, -0.86)[1] - s(22), "i", interletra=0.18)
        I.rotulo(c, "A PUERTO BAQUERIZO MORENO", f2, Wm - s(30), P(0, -0.875)[1] + s(48), "d", interletra=0.18)
        sub.pintar(I.Lienzo.m(c), tin["tinta"])
        c = Image.new("L", (Wm, Hm), 0)
        I.rotulo(c, "A FLOREANA", f2, P(-90.47, 0)[0] + s(16), Hm - s(30), "i", interletra=0.18)
        escala(c, marco, s(60), Hm - s(60), 20, I.fuente("JosefinSans[wght].ttf", s(24), 500),
               tramos=4)
        sub.pintar(I.Lienzo.m(c), tin["papel"])

    isla = mapa(lz, marco, X0, Y0, [sc], [],
                dict(mar=tin["mar"], tierra="#e4cf9c", vecina=tin["vecina"], costa=tin["costa"],
                     sombra_mar=tin["sombra_mar"], sombra_tierra=tin["sombra_tierra"], luz=tin["luz"]),
                dict(nombre="santa-cruz", exag=3.5, zocalo_km=0.45, azimut=315, elevacion=28, disco=3,
                     malla=1.5, bumping=0.55, tono=(0.26, 0.70, 1.05)),
                tinte_alto=[(0, "#f1dfb4"), (150, "#e8cf98"), (400, "#d6b77e"), (650, "#c0a06c"), (870, "#a98e62")],
                antes_isla=antes, sobre_isla=sobre)

    # marco déco: filete grueso y fino
    marco_poster(lz, (X0, Y0, X1, Y1), tin["tinta"], s(5))
    marco_poster(lz, (s(52), s(52), W - s(52), s(2860)), tin["tinta"], s(9), doble=s(16))
    c = lz.capa()
    t = I.ajustar("GALÁPAGOS", "Limelight-Regular.ttf", s(1780), 0.06)
    I.rotulo(c, "GALÁPAGOS", I.fuente("Limelight-Regular.ttf", t), W / 2, s(400), "c", interletra=0.06)
    f = I.fuente("JosefinSans[wght].ttf", s(46), 600)
    I.rotulo(c, "LAS ISLAS ENCANTADAS DEL PACÍFICO", f, W / 2, s(160), "c", interletra=0.36)
    f = I.fuente("PoiretOne-Regular.ttf", s(52))
    I.rotulo(c, "Tortugas gigantes en la parte alta", f, W / 2, s(500), "c", interletra=0.05)
    yb = s(2760)
    f = I.fuente("JosefinSans[wght].ttf", s(40), 600)
    I.rotulo(c, "DEL MANGLAR AL BOSQUE DE SCALESIA", f, X0 + s(10), yb - s(26), "i", interletra=0.2)
    I.rotulo(c, "TRAVESÍAS A ISABELA, SAN CRISTÓBAL Y FLOREANA", I.fuente("JosefinSans[wght].ttf", s(30), 400),
             X0 + s(10), yb + s(34), "i", interletra=0.2)
    lz.pintar(lz.m(c), tin["tinta"])
    c = lz.capa()
    I.rotulo(c, "ECUADOR", I.fuente("BigShouldersDisplay[wght].ttf", s(130), 900), X1, yb + s(40), "d",
             interletra=0.18)
    from PIL import ImageDraw
    d = ImageDraw.Draw(c)
    d.rectangle([W / 2 - s(520), s(432), W / 2 + s(520), s(438)], fill=255)
    lz.pintar(lz.m(c), tin["rojo"])
    pie(lz, s(2925), tin["tinta"], W)
    lz.envejecer(0.9)
    return lz


def rombo(c, x, y, r):
    from PIL import ImageDraw
    ImageDraw.Draw(c).polygon([(x - r, y), (x, y - r * 0.7), (x + r, y), (x, y + r * 0.7)], fill=255)


# ═════════════════════════════ V3 · ARCHIPIÉLAGO ═════════════════════════════
ISLAS = {"Isabela": (-91.15, -0.83), "Fernandina": (-91.55, -0.37), "Santiago": (-90.75, -0.22),
         "Santa Cruz": (-90.35, -0.63), "San Cristóbal": (-89.45, -0.85), "Floreana": (-90.43, -1.29),
         "Española": (-89.68, -1.38), "Marchena": (-90.47, 0.33), "Pinta": (-90.75, 0.58),
         "Genovesa": (-89.96, 0.32), "Santa Fe": (-90.06, -0.82), "Pinzón": (-90.665, -0.61),
         "Rábida": (-90.71, -0.41), "Baltra": (-90.27, -0.44)}


def v3():
    """El archipiélago entero con las travesías entre puertos. Cartel de tipos de madera de 1890:
    egipcias gruesas y romanas de grabado, papel ocre, líneas de agua alrededor de las costas."""
    tin = dict(papel="#ecdcb6", mar="#b9cbbf", vecina="#e8d6ad", costa="#3a2a1e", tinta="#2a1d16",
               rojo="#b8321d", sombra_mar="#2e3d3a", sombra_tierra="#52301c", luz="#fff4dc")
    lz = I.Lienzo(W, H, tin["papel"], semilla=5)
    X0, Y0, X1, Y1 = round(s(96)), round(s(760)), round(s(2047)), round(s(2580))
    marco = terreno.Marco(-91.80, -89.16, 0.74, X1 - X0, Y1 - Y0)

    def P(lon, lat):
        x, y = marco.px(lon, lat)
        return float(x), float(y)

    def sobre(sub):
        Wm, Hm = sub.W, sub.H
        _, ye = P(0, 0.0)
        sub.pintar(I.trazo(Wm, Hm, [(0, ye), (Wm, ye)], s(2.2), trazos=(s(12), s(9)), curva=False),
                   tin["tinta"], 0.8)
        pa, pb = P(-90.313, -0.745), P(-89.610, -0.901)
        pv, pf = P(-90.966, -0.957), P(-90.486, -1.275)
        rutas = [[pa, P(-90.15, -0.86), P(-89.85, -0.95), pb],
                 [pa, P(-90.55, -0.85), P(-90.78, -0.98), pv],
                 [pa, P(-90.36, -0.95), P(-90.45, -1.16), pf],
                 [pb, P(-89.40, -0.98), P(-89.25, -1.02), (Wm + 30, P(0, -1.05)[1])]]
        for i, r in enumerate(rutas):
            sub.pintar(I.trazo(Wm, Hm, r, s(4.6) if i < 3 else s(3.6),
                               trazos=None if i < 3 else (s(18), s(11))), tin["rojo"])
        cp = Image.new("L", (Wm, Hm), 0)
        for q in (pa, pb, pv, pf):
            I.punto(cp, *q, s(11))
        sub.pintar(I.Lienzo.m(cp), tin["rojo"])
        c = Image.new("L", (Wm, Hm), 0)
        fp = I.fuente("Rokkitt[wght].ttf", s(36), 700)
        for (txt, q, al, dx, dy) in [("Puerto Ayora", pa, "i", 16, 42), ("Pto. Baquerizo Moreno", pb, "d", -18, 40),
                                     ("Puerto Villamil", pv, "c", 0, 50), ("Pto. Velasco Ibarra", pf, "d", -18, -8)]:
            I.rotulo(c, txt, fp, q[0] + s(dx), q[1] + s(dy), al)
        sub.pintar(I.Lienzo.m(c), tin["tinta"])
        # nombres de las islas, grabados en versalitas
        c = Image.new("L", (Wm, Hm), 0)
        for nom, lon, lat, tam, al in [("ISABELA", -91.42, -1.13, 50, "c"), ("FERNANDINA", -91.55, -0.15, 36, "c"),
                                       ("SANTIAGO", -90.75, -0.06, 36, "c"), ("SANTA CRUZ", -90.40, -0.455, 36, "c"),
                                       ("SAN CRISTÓBAL", -89.45, -0.62, 40, "c"), ("FLOREANA", -90.43, -1.42, 32, "c"),
                                       ("ESPAÑOLA", -89.68, -1.48, 32, "c"), ("MARCHENA", -90.47, 0.45, 30, "c"),
                                       ("PINTA", -90.75, 0.70, 30, "c"), ("GENOVESA", -89.96, 0.42, 30, "c"),
                                       ("SANTA FE", -90.06, -0.73, 24, "c"), ("PINZÓN", -90.665, -0.69, 24, "c"),
                                       ("BALTRA", -90.22, -0.39, 22, "i"), ("RÁBIDA", -90.72, -0.48, 20, "d")]:
            I.rotulo(c, nom, I.fuente("IMFeENsc28P.ttf", s(tam)), *P(lon, lat), al, interletra=0.16)
        fi = I.fuente("IMFeENit28P.ttf", s(40))
        I.rotulo(c, "Línea Equinoccial", I.fuente("IMFeENit28P.ttf", s(30)), Wm - s(30), ye - s(14), "d")
        I.rotulo(c, "Al continente", fi, Wm - s(36), P(0, -1.05)[1] + s(60), "d")
        I.rotulo(c, "Guayaquil, a mil kilómetros", I.fuente("IMFeENit28P.ttf", s(32)), Wm - s(36),
                 P(0, -1.05)[1] + s(104), "d")
        # cartela de fauna en el mar del suroeste
        fa = I.fuente("IMFeENit28P.ttf", s(44))
        fA = I.fuente("IMFeENsc28P.ttf", s(40))
        xc, y = s(400), Hm - s(300)
        I.rotulo(c, "TIERRA DE", fA, xc, y, "c", interletra=0.3); y += s(58)
        for linea_ in ("tortugas gigantes y lobos marinos,", "iguanas de mar y de tierra,",
                       "piqueros de patas azules", "y albatros en Española"):
            I.rotulo(c, linea_, fa, xc, y, "c"); y += s(50)
        rombo(c, xc, Hm - s(360), s(9))
        I.rotulo(c, "OCÉANO PACÍFICO", I.fuente("IMFeENsc28P.ttf", s(50)), Wm * 0.76, s(140), "c", interletra=0.3)
        escala(c, marco, Wm * 0.56, Hm - s(60), 100, I.fuente("IMFeENrm28P.ttf", s(26)), tramos=4)
        # rosa de los vientos sencilla
        xr, yr = Wm * 0.80, s(320)
        from PIL import ImageDraw
        d = ImageDraw.Draw(c)
        d.polygon([(xr, yr - s(90)), (xr + s(16), yr), (xr, yr + s(60)), (xr - s(16), yr)], fill=255)
        d.ellipse([xr - s(40), yr - s(40), xr + s(40), yr + s(40)], outline=255, width=round(s(2.5)))
        I.rotulo(c, "N", I.fuente("IMFeENsc28P.ttf", s(42)), xr, yr - s(102), "c")
        sub.pintar(I.Lienzo.m(c), tin["tinta"])

    semillas = list(ISLAS.values())
    mapa(lz, marco, X0, Y0, semillas, [],
         dict(mar=tin["mar"], tierra="#e4cf9c", vecina=tin["vecina"], costa=tin["costa"],
              sombra_mar=tin["sombra_mar"], sombra_tierra=tin["sombra_tierra"], luz=tin["luz"]),
         dict(nombre="archipielago", exag=5.0, zocalo_km=0.8, azimut=315, elevacion=24, disco=3,
              malla=1.25, bumping=0.5, pesos=(0.55, 0.45)),
         tinte_alto=[(0, "#efdcae"), (250, "#e3c690"), (650, "#d4ae78"), (1100, "#c09766"), (1700, "#a88058")],
         sobre_isla=sobre, aguas=[(s(7), 0.55), (s(14), 0.42), (s(23), 0.3), (s(35), 0.18)])

    marco_poster(lz, (X0, Y0, X1, Y1), tin["tinta"], s(4))
    marco_poster(lz, (s(60), s(60), W - s(60), s(2880)), tin["tinta"], s(4), doble=s(12))
    c = lz.capa()
    I.rotulo(c, "REPÚBLICA DEL ECUADOR", I.fuente("Rokkitt[wght].ttf", s(46), 600), W / 2, s(170), "c",
             interletra=0.35)
    I.rotulo(c, "ISLAS", I.fuente("PlayfairDisplaySC-Bold.ttf", s(110)), W / 2, s(300), "c", interletra=0.25)
    t_ = I.ajustar("GALÁPAGOS", "Ultra-Regular.ttf", s(1800), 0.02)
    I.rotulo(c, "GALÁPAGOS", I.fuente("Ultra-Regular.ttf", t_), W / 2, s(560), "c", interletra=0.02)
    I.rotulo(c, "ARCHIPIÉLAGO DE COLÓN", I.fuente("Rokkitt[wght].ttf", s(64), 700), W / 2, s(680), "c",
             interletra=0.3)
    for xx in (W / 2 - s(690), W / 2 + s(690)):
        rombo(c, xx, s(662), s(14))
    from PIL import ImageDraw
    d = ImageDraw.Draw(c)
    for yy in (s(195), s(205)):
        d.rectangle([W / 2 - s(680), yy, W / 2 + s(680), yy + s(3)], fill=255)
    yb = s(2665)
    I.rotulo(c, "Travesías entre las islas habitadas", I.fuente("IMFeENit28P.ttf", s(60)), W / 2, yb, "c")
    I.rotulo(c, "SANTA CRUZ · SAN CRISTÓBAL · ISABELA · FLOREANA", I.fuente("Rokkitt[wght].ttf", s(44), 600),
             W / 2, yb + s(72), "c", interletra=0.22)
    lz.pintar(lz.m(c), tin["tinta"])
    c = lz.capa()
    I.rotulo(c, "A MIL KILÓMETROS DEL CONTINENTE", I.fuente("AlfaSlabOne-Regular.ttf", s(58)), W / 2, s(2838),
             "c", interletra=0.08)
    lz.pintar(lz.m(c), tin["rojo"])
    pie(lz, s(2932), tin["tinta"], W)
    lz.envejecer(1.2)
    return lz


VERSIONES = {"v1": (v1, "v1-isabela-fernandina-1905"),
             "v2": (v2, "v2-santa-cruz-1930"),
             "v3": (v3, "v3-archipielago-1890")}

if __name__ == "__main__":
    pedidas = sys.argv[1:] or list(VERSIONES)
    for v in pedidas:
        fn, nombre = VERSIONES[v]
        lz = fn()
        ruta = SALIDA / f"{nombre}.png"
        lz.guardar(ruta)
        print("listo", ruta)
