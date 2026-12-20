# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Versión 2 · corte entero en tinta: las dos laderas, sin color, llenas de nombres. 1100 × 733 mm."""
import sys

from escena import *

PPP = int(sys.argv[1]) if len(sys.argv) > 1 else 300
FINAL = "--final" in sys.argv
P.SOLO_TINTA = True
W, HH = 1100, 733
ESC, EXA = 31.25, 10                   # 1:32 000, alturas × 10
KALT = ESC / 1000 * EXA
YB = 512
X0, X1 = 50, W - 50

carga_fuentes()
km, ele, PICO = perfil(dem())
XC = W / 2 + (15.9 - 13.25) / 2 * ESC
X = lambda k: XC + np.asarray(k) * ESC
Y = lambda e: YB - np.asarray(e) * KALT
ypx = lambda x: np.interp(x, X(km), Y(ele))
altura = lambda x: float(np.interp(x, X(km), ele))
x_sur, x_norte = float(X(km[ele > 0].max())), float(X(km[ele > 0].min()))
H = Hoja(W, HH, PPP, 15)
R = np.random.default_rng(1802)


def lad(e, sur=True):
    q = km >= 0
    return float(np.interp(-e, -ele[q], X(km[q]))) if sur else float(np.interp(e, ele[~q], X(km[~q])))


# ── cielo: solo trama, que se apaga hacia arriba y hacia los lados ──
v = H.ventana(X0 - 20, 120, X1 + 20, YB)
ys, xs = H.ejes(v)
h, w = len(ys), len(xs)
n1, n2 = ruido(h, w, 60 * H.k, 21, 4), ruido(h, w, 10 * H.k, 22, 3)
lados = suave(X0 - 16, X0 + 60, xs) * (1 - suave(X1 - 60, X1 + 16, xs))
alto = suave(150, 345, ys) ** 1.5 * (1 - .55 * suave(380, YB, ys))
H.tinta(v, np.clip((.15 + .07 * n1 + .02 * n2) * alto[:, None] * lados[None], 0, .4), TINTA, paso=.40, alfa=.72)
B = []
for capa in range(7):
    q = capa / 6
    x = XC + 46 + 10 * q
    while x < X1 - 62:
        u = (x - XC) / (X1 - XC)
        if x > X1 - 70 - 60 * abs(q - .45) - 25 * R.random():
            break
        techo = 735 - 120 * max(0, u - .55) - 70 * max(0, .25 - u) * 4 + 38 * math.sin(x * .04) + 22 * math.sin(x * .1)
        B.append((x, Y(techo * (1 - .58 * q) + 130 * q) + R.normal(0, 3.5), R.uniform(11, 27) * (1 - .3 * q) * (1 - .5 * suave(X1 - 190, X1 - 60, x)) * R.uniform(.8, 1.1)))
        x += R.uniform(9, 18)
nube(H, H.ventana(XC, Y(880), X1 + 20, YB), B, R, color_luz=(250, 244, 230), color_sombra=(240, 232, 214), fuerza=1., tinta=.52, trama_color=TINTA, paso=.40)

# ── corte ──
v = H.ventana(x_norte - 2, Y(900), x_sur + 2, YB + 80)
ys, xs = H.ejes(v)
yp = ypx(xs)
nz = ruido(len(ys), len(xs), 16 * H.k, 51, 4)
cara = nd.gaussian_filter(((ys[:, None] > yp[None]) & (ys[:, None] <= YB)).astype(np.float32), .12 * H.k)
H.aguada(v, np.asarray(PAPEL, np.float32) + 4, cara)
bajo = np.clip(ys[:, None] - yp[None], 0, 400)
H.tinta(v, cara * np.clip(.030 + .17 * np.exp(-bajo / 5.) + .008 * nz, 0, .5), TINTA, paso=.66, ancho=.22, alfa=.8, semilla=8)
del cara, bajo
# roca bajo el nivel del mar: coladas que se desvanecen
hondo = (ys - YB) / 62
fondo = YB + np.interp((xs - XC) / ESC, [-18, -17, -15.9, 13.25, 14.2, 15.2], [26, 18, 0, 0, 12, 24])
roca = (ys[:, None] > np.maximum(fondo, YB)[None]) * (1 - suave(.25, 1.0, hondo))[:, None] * (suave(x_norte - 4, x_norte + 60, xs) * (1 - suave(x_sur - 60, x_sur + 4, xs)))[None]
col = np.sin((ys[:, None] + 1.7 * nz + (xs[None] - XC) * .010 * np.sign(xs[None] - XC)) * 2 * np.pi / 5.4)
H.tinta(v, roca * np.clip(.13 + .20 * np.clip(col, 0, 1) ** 3 + .02 * nz, 0, .6), TINTA, paso=.42, alfa=.75, semilla=8)
del roca, col, nz

# ── nombres ──
ESP = especies()
T = Rotulos(61)
CURVAS, FUERA = [], []


def poli(sur):
    xx = np.arange(XC + 3, x_sur, .5) if sur else np.arange(x_norte, XC - 3, .5)
    return Polygon([(xx[0], YB)] + list(zip(xx, ypx(xx) + 2.4)) + [(xx[-1], YB)]).buffer(0)


CORTE = {True: poli(True), False: poli(False)}
banda = lambda a, b: Polygon([(0, Y(a)), (W, Y(a)), (W, Y(b)), (0, Y(b))])


def rotulo(z, a, b, e0, pt, esp, sur):
    t = f"{NOMBRE_ZONA[z]}, de {a} a {b} metros" if b < 890 else f"Pampa, de {a} a la cumbre"
    xa, xb = (XC + 8, lad(e0) - 11) if sur else (lad(e0, False) + 11, XC - 8)
    if not sur and z != "arida":       # arriba no cabe dentro: se escribe en el cielo, a su altura
        FUERA.append((t, lad(e0, False) - (36 if z == "scalesia" else 27), Y(e0)))
        return
    while ancho(t, "im", pt, esp) > xb - xa:
        pt, esp = pt * .97, esp * .85
    w_ = ancho(t, "im", pt, esp)
    m = (xa + xb) / 2
    q = np.linspace(m - w_ / 2 - 1.5, m + w_ / 2 + 1.5, 70)
    u = (q - m) / w_ * 2 * (1 if sur else -1)
    pts = np.c_[q, Y(e0) + 3 * u ** 2 + 2.4 * u]
    CURVAS.append((t, pts, pt, esp))
    T.estorba(LineString(pts).buffer(pt * PT * .6))


rotulo("transicion", 40, 180, 112, 18, 2.6, True)
rotulo("scalesia", 180, 280, 231, 16, 1.8, True)
rotulo("parda", 280, 420, 350, 16, 1.1, True)
rotulo("miconia", 420, 580, 500, 15, .7, True)
rotulo("arida", 0, 430, 205, 22, 5., False)
rotulo("transicion", 430, 560, 488, 15, .6, False)
rotulo("scalesia", 560, 670, 612, 13, .2, False)
rotulo("pampa", 670, 900, 735, 13, .2, False)

pend = lambda x: math.degrees(math.atan2(ypx(x + 8) - ypx(x - 8), 16))


def ang(x, y, r):
    base = pend(x) * math.exp(-(y - ypx(x)) / 30.)
    s = 1 if x > XC else -1
    u = r.random()
    return base + r.normal(0, 5) if u < .6 else base * .4 - s * r.uniform(6, 22) if u < .84 else base + s * r.uniform(8, 24)


faltan = []
LIT = {True: [], False: []}
for sur, zonas in ((True, ZONAS_SUR), (False, ZONAS_NORTE)):
    k = "sur" if sur else "norte"
    mia = [q for q in ESP if q["v2"] == ("S" if sur else "N") and q["clase"] != "m"]
    LIT[sur] = [q for q in mia if q[k] == "litoral"]
    for z, a, b in reversed(zonas):
        L = sorted([q for q in mia if q[k] == z], key=lambda q: (q["nombre"] not in CLAVE, -len(q["nombre"])))
        if z == "arida" and sur:
            hiladas(T, L, [(Y(6.5), XC + 5, x_sur - 118), (Y(19), XC + 5, x_sur - 122), (Y(31.5), XC + 5, lad(44) - 3)], lambda q: 11.6 if q["nombre"] in CLAVE else 10.6, aire=2)
            continue
        reg = CORTE[sur].intersection(banda(max(a, 2), min(b, 861)))
        for q in L:
            gr = q["nombre"] in CLAVE
            tam = (9.6, 8.6, 7.6, 7.2) if z == "pampa" else ((16, 14, 12) if gr else (12.5, 11, 9.4, 8.2, 7.4))
            if z == "arida":
                tam = (19,) if gr else (14.5, 13)
            fu = "r" if q["clase"] == "a" else "i"
            if not any(T.coloca(q["nombre"], reg, ang, fu, pt, 1.6 if pt > 9 else .5, 9000, 14) for pt in tam):
                faltan.append((k, z, q["nombre"]))
# lo que no cabe en la punta del cerro va en el cielo, a la misma altura
AFUERA = []
for k, z, e, x, anc, n in (("norte", "pampa", 735, lad(735, False) - 27, "d", 2), ("norte", "scalesia", 612, lad(612, False) - 36, "d", 2), ("sur", "pampa", 842, lad(842) + 15, "i", 2)):
    L = [q[2] for q in faltan if q[:2] == (k, z)]
    faltan = [q for q in faltan if q[:2] != (k, z)]
    for i in range(0, len(L), n):
        AFUERA.append(("  ·  ".join(L[i:i + n]), x, Y(e) + 5.2 * (i // n + 1), anc))
print("fuera:", AFUERA)
print("sin sitio:", faltan, "| puestos:", len(T.puestos), flush=True)

TM = Rotulos(7)
for q in sorted([q for q in ESP if q["clase"] == "m"], key=lambda q: -len(q["nombre"])):
    reg = Polygon([(X0 + 4, YB + 34), (X0 + 4, YB + 72), (XC - 40, YB + 88), (XC + 40, YB + 88), (X1 - 4, YB + 72), (X1 - 4, YB + 34), (x_sur - 60, YB + 64), (XC, YB + 66), (x_norte + 60, YB + 64)]).buffer(0)
    TM.coloca(q["nombre"], reg, lambda x, y, r: r.normal(0, 3), "i", 11.5, 4) or print("mar sin sitio", q["nombre"])


def dibuja(c):
    r = np.random.default_rng(98)
    # mar: renglones de agua a pluma, abiertos donde hay nombres
    libres = unary_union([g.buffer(1.2) for g in TM.cajas])
    for i, y in enumerate(np.arange(YB + 1.1, YB + 112, 1.5)):
        d = (y - YB) / 112
        x = X0 - 6 + 40 * d * r.random()
        fin = X1 + 6 - 40 * d * r.random()
        while x < fin:
            l = r.uniform(6, 34) * (1.1 - .7 * d)
            xb = min(x + l, fin)
            mx = (x + xb) / 2
            bajo = 46 * min(1, max(0, min(mx - x_norte, x_sur - mx)) / 70) ** .6 + 5 * math.sin(mx * .03)
            en_roca = x_norte < mx < x_sur and y < YB + bajo + r.normal(0, 2)
            seg = LineString([(x, y), (xb, y)])
            if not en_roca and r.random() > 1.05 * d ** 1.6 and not seg.intersects(libres):
                q = np.linspace(x, xb, max(3, int(l / 2)))
                linea(c, np.c_[q, y + .16 * np.sin(q * 1.3 + i) + r.normal(0, .03, len(q))], .20 - .08 * d)
            x = xb + r.uniform(.8, 4) * (1 + 2 * d)
    for xa, xb in ((X0 - 10, x_norte + 1), (x_sur - 1, X1 + 10)):
        linea(c, trazo_vivo([(xa, YB), (xb, YB)], r, .03), .28)
    linea(c, trazo_vivo([(x_norte, YB), (x_sur, YB)], r, .05), .26)
    plantas_perfil(c, r, x_norte + 1, XC, altura, ypx, ZONAS_NORTE, 1.15, orilla_i=x_norte + 32)
    plantas_perfil(c, r, XC, x_sur - .6, altura, ypx, ZONAS_SUR, 1.15, orilla_d=x_sur - 36)
    q = np.arange(x_norte, x_sur, .4)           # el perfil va encima: así ninguna mata lo interrumpe
    linea(c, trazo_vivo(np.c_[q, ypx(q)], r, .05), .42)
    dentro = lambda a, b: b > ypx(a) + .6
    for e in (40, 180, 280, 420, 580):
        puntos_limite(c, r, Y(e), XC, lad(e), dentro)
    for e in (430, 560, 670):
        puntos_limite(c, r, Y(e), lad(e, False), XC, dentro)
    for t, pts, pt, esp in CURVAS:
        texto_curvo(c, t, pts, "im", pt, TINTA, 255, esp)
    for t, x, y in FUERA:
        texto(c, t, x, y, "im", 13, "d", esp=.3)
    for t, x, y, anc in AFUERA:
        texto(c, t, x, y, "i", 10.6, anc)
    T.dibuja(c)
    TM.dibuja(c)
    for sur in (False, True):
        L = LIT[sur]
        for i, q in enumerate(L):
            f = "r" if q["clase"] == "a" else "i"
            if sur:
                x = x_sur - 116 + i * 114 / (len(L) - 1)
                texto(c, q["nombre"], x + 1, YB - 10.4 - 9 * max(0, 2 - i) / 2, f, 11, "i", ang=-50)
            else:
                x = x_norte + 4 + i * 66 / (len(L) - 1)
                texto(c, q["nombre"], x, min(YB - 12, float(ypx(x + 4)) - 12), f, 11, "d", ang=50)
    texto(c, "Orilla del sur: manglar y playa", x_sur - 62, YB - 58, "im", 15, "c", esp=.4)
    texto(c, "Región seca, de 0 a 40 metros", lad(40) + 4, YB - 58, "im", 15, "d", esp=.4)
    texto(c, "Orilla del norte", x_norte + 8, YB - 56, "im", 15, "c", esp=.4)
    texto(c, f"Cerro Crocker, {PICO:.0f} metros", XC, Y(861) - 18, "i", 17, "c")
    linea(c, [(XC, Y(861) - 15.5), (XC, Y(861) - 10.5)], .2)
    texto(c, "Ladera del norte, a la sombra de la lluvia", X0 + 120, Y(500), "i", 17, "i", esp=.3)
    texto(c, "Ladera del sur, la de la garúa", X1 - 60, Y(800), "i", 17, "d", esp=.3)
    # regla de alturas a los lados
    for x, s, anc in ((X0 + 1, 1, "i"), (X1 - 1, -1, "d")):
        linea(c, [(x, YB), (x, Y(900))], .22)
        for m in range(0, 901, 50):
            linea(c, [(x, Y(m)), (x + s * (3.4 if m % 100 == 0 else 1.8), Y(m))], .2)
            if m % 100 == 0 and m:
                texto(c, str(m), x + s * 5, Y(m) + 1.3, "r", 10.5, anc)
        texto(c, "metros", x, Y(900) - 4, "i", 11, anc)
    texto(c, "CUADRO FÍSICO DE LA ISLA SANTA CRUZ", W / 2, 122, "t", 96, "c", esp=1.9)
    texto(c, "Geografía de las plantas, del manglar a la pampa", W / 2, 153, "i", 40, "c", esp=.3)
    linea(c, [(W / 2 - 42, 166), (W / 2 + 42, 166)], .25)
    y = 648
    parrafo(c, "Corte de norte a sur por el Cerro Crocker hasta Puerto Ayora. Escala de las distancias, 1:32 000; las alturas van aumentadas 10 veces. Cada nombre está escrito en la región donde crece la planta (en cursiva) "
               "o vive el animal (en redonda), y una sola vez, aunque la especie pase de una ladera a la otra. Los límites son graduales: nadie los cruza de un paso.", 62, y, 780, "r", 11.4, 1.18)
    parrafo(c, "Regiones y alturas: S. Itow, Noticias de Galápagos 17 (1971) y Pacific Science 46 (1992). Nombres: Galapagos Species Database, Fundación Charles Darwin; presencia en la isla, GBIF. "
               "Relieve: Copernicus DEM GLO-30, © DLR e.V. 2010–2014 y © Airbus Defence and Space GmbH 2014–2018, facilitado bajo COPERNICUS por la Unión Europea y la ESA; todos los derechos reservados. "
               "A la manera de Humboldt y Bonpland, 1807.", 62, y + 12, 780, "r", 9, 1.18)
    emblema(c, W - 62 - 21, y - 5, 21)
    texto(c, "ART GALÁPAGOS", W - 62 - 25, y + 5.2, "r", 11, "d", esp=.9)
    texto(c, "Lámina para mirar, no para navegar", W - 62 - 25, y + 10.2, "i", 9, "d")


entrega(H, dibuja, "v2-corte-en-tinta_1100x733mm", "Cuadro físico de la isla Santa Cruz, corte en tinta", FINAL, "v2",
        ((lad(300, False), Y(300)), (XC + 70, Y(760)), (x_sur - 125, YB - 62)))
