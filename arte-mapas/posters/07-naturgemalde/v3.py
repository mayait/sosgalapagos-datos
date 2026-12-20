# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Versión 3 · vertical A1 (594 × 841 mm): solo la ladera del sur, con un friso de las seis regiones."""
import sys

from escena import *

PPP = int(sys.argv[1]) if len(sys.argv) > 1 else 300
FINAL = "--final" in sys.argv
W, HH = 594, 841
X0, X1, MY0, MY1 = 46, 548, 136, 560
ESC, EXA = 1000 / 30, 12               # 1:30 000, alturas × 12
KALT = ESC / 1000 * EXA
XC, YB = X0 + 30, MY1 - 44
SEPIA, TC, TMAR = (84, 62, 40), (34, 54, 66), (34, 56, 64)

carga_fuentes()
km, ele, PICO = perfil(dem())
X = lambda k: XC + np.asarray(k) * ESC
Y = lambda e: YB - np.asarray(e) * KALT
ypx = lambda x: np.interp(x, X(km), Y(ele))
altura = lambda x: float(np.interp(x, X(km), ele))
x_sur = float(X(km[ele > 0].max()))
H = Hoja(W, HH, PPP, 17)
R = np.random.default_rng(1803)


def lad(e):
    q = km >= 0
    return float(np.interp(-e, -ele[q], X(km[q])))


# ── cielo y banco de garúa ──
v = H.ventana(X0, MY0, X1, YB)
ys, xs = H.ejes(v)
h, w = len(ys), len(xs)
alto = 1 - (ys - MY0) / (YB - MY0)
n1, n2 = ruido(h, w, 45 * H.k, 21, 4), ruido(h, w, 9 * H.k, 22, 3)
f = np.clip(.42 + .62 * alto[:, None] ** 1.1 + .05 * n1 + .025 * n2, 0, 1)
t = suave(.25, 1., alto)[:, None, None]
H.aguada(v, np.array(CIELO, np.float32) * (1 - t) + np.array((160, 187, 193), np.float32) * t, f)
H.tinta(v, np.clip(.07 + .24 * alto[:, None] ** 1.25 + .035 * n1 + .012 * n2, .02, .5), (74, 104, 114), paso=.38, alfa=.62)
del f, n1, n2, t
B = []
for capa in range(8):
    q = capa / 7
    x = XC + 60 + 8 * q
    while x < X1 + 14:
        u = (x - XC) / (X1 - XC)
        techo = 735 - 60 * max(0, u - .55) - 60 * max(0, .3 - u) * 4 + 34 * math.sin(x * .05) + 22 * math.sin(x * .12 + 1)
        B.append((x, Y(techo * (1 - .56 * q) + 110 * q) + R.normal(0, 4), R.uniform(11, 28) * (1 - .28 * q)))
        x += R.uniform(9, 18)
nube(H, H.ventana(XC, Y(890), X1, YB), B, R, tinta=.38)

# ── mar ──
v = H.ventana(X0, YB, X1, MY1)
ys, xs = H.ejes(v)
h, w = len(ys), len(xs)
hondo = (ys - YB) / (MY1 - YB)
n1 = ruido(h, w, 30 * H.k, 31, 4)
ond = np.sin((ys[:, None] + ruido(h, w, 14 * H.k, 33, 2) * .5) * (2 * np.pi / (1.15 + 1.5 * hondo[:, None])))
H.aguada(v, np.asarray(MAR, np.float32), np.clip(.5 + .34 * hondo[:, None] + .06 * n1, 0, .96))
H.tinta(v, np.clip(.10 + .12 * hondo[:, None] + .15 * ond + .03 * n1, 0, .6), TINTA_MAR, paso=.36, alfa=.6)
del n1, ond

# ── corte ──
v = H.ventana(X0, Y(920), X1, MY1)
ys, xs = H.ejes(v)
yp = ypx(xs)
fondo_mar = YB + np.interp((xs - XC) / ESC, [0, 8.2, 10.8, 13.2, 14.6], [46, 40, 24, 0, -1])
cara = (ys[:, None] > yp[None]) & (ys[:, None] <= YB) & (xs[None] < x_sur)
roca = (ys[:, None] > YB) & (ys[:, None] < fondo_mar[None])
nz = ruido(len(ys), len(xs), 16 * H.k, 51, 4)
tin = color_por_altura(np.clip((YB - ys) / KALT, 0, 900)[:, None] + 14 * nz, ZONAS_SUR, 24)
bajo = np.clip(ys[:, None] - yp[None], 0, 400)
orilla = np.exp(-bajo / 6.)
m = nd.gaussian_filter(cara.astype(np.float32), .12 * H.k)
H.aguada(v, np.asarray(PAPEL, np.float32) + 3, m * .97)
H.aguada(v, tin, m * np.clip(.26 + .05 * nz + .32 * orilla, 0, .75))
H.tinta(v, m * np.clip(.055 + .16 * orilla + .012 * nz, 0, .5), (92, 74, 54), paso=.62, ancho=.22, alfa=.85, semilla=8)
m = nd.gaussian_filter(roca.astype(np.float32), .12 * H.k)
H.aguada(v, np.asarray((222, 199, 162), np.float32), m * np.clip(.84 + .06 * nz, 0, 1))
col = np.sin((ys[:, None] + 1.6 * nz + (xs[None] - XC) * .012) * 2 * np.pi / 5.2)
H.tinta(v, m * np.clip(.09 + .12 * np.clip(col, 0, 1) ** 4 + .02 * nz, 0, .6), (88, 66, 46), paso=.40, alfa=.8, semilla=8)
del m, cara, roca, tin, nz, orilla, bajo, col

# ── friso: suelo de las seis regiones ──
FRISO = [
    ("pampa", "Pampa de helechos y ciperáceas", "de 580 metros a la cumbre", 24,
     "No hay árboles: helechos, juncias y pantanos de musgo *Sphagnum*. Solo se alza el helecho arbóreo, *Cyathea* *weatherbyana*, que no crece fuera de Galápagos. Lava desnuda, ninguna."),
    ("miconia", "Región de la Miconia", "de 420 a 580 metros", 19,
     "Matorral casi de una sola planta, de 2 a 3 metros de alto, con hojas de cuero y ramas vestidas de musgos y helechos. Falta en la ladera del norte. Lava desnuda, ninguna."),
    ("parda", "Región parda, de las hepáticas", "de 280 a 420 metros", 29,
     "Debe el nombre a las hepáticas pardas, casi todas *Frullania,* que cuelgan de las ramas del guayabillo. El bosque primitivo se perdió antes de 1964 y no se sabe bien cómo era."),
    ("scalesia", "Región de la Scalesia", "de 180 a 280 metros", 36,
     "Bosque de 8 a 12 metros de alto, casi todo de *Scalesia* *pedunculata,* un árbol de la familia de las margaritas. Debajo, arbustos siempre verdes, helechos y orquídeas. Lava desnuda, 12 partes de 100."),
    ("transicion", "Región de transición", "de 40 a 180 metros", 31,
     "Los palos santos llegan a 10 metros y los cactos casi desaparecen. De las ramas cuelgan líquenes como barbas; más arriba entran el guayabillo y el pega pega. Lava desnuda, 65 partes de 100."),
    ("arida", "Región seca y orilla", "del mar a 40 metros", 26,
     "Manglar y playa; después cactos, muyuyos y árboles de corteza blanca, sin hojas buena parte del año. Apenas hay tierra donde echar raíces. Lava desnuda, 99 partes de 100."),
]
AN, GAP = 154, 20
SUELO = (613, 711)
for i in range(6):
    x, y = X0 + (i % 3) * (AN + GAP), SUELO[i // 3]
    v = H.ventana(x - 6, y - 40, x + AN + 6, y + 7)
    ys, xs = H.ejes(v)
    nz = ruido(len(ys), len(xs), 14 * H.k, 90 + i, 4)
    lados = suave(x - 5, x + 16, xs) * (1 - suave(x + AN - 16, x + AN + 5, xs))
    z = FRISO[i][0]
    c_ = np.asarray(COLOR_ZONA[z], np.float32)
    cielo_ = suave(y - 40, y - 10, ys) * (ys < y)
    H.aguada(v, c_ * .35 + np.array(CIELO, np.float32) * .65, np.clip(cielo_[:, None] * lados[None] * (.34 + .12 * nz), 0, .6))
    piso = (ys >= y - .3) * (1 - suave(y + 1, y + 6.5, ys))
    H.aguada(v, c_ * .9, np.clip(piso[:, None] * lados[None] * (.75 + .1 * nz), 0, .9))
    H.tinta(v, np.clip(piso[:, None] * lados[None] * (.30 + .03 * nz), 0, .5), (88, 66, 46), paso=.42, alfa=.8, semilla=9)

# ── nombres ──
ESP = especies()
T = Rotulos(62)
CURVAS = []
qx = np.arange(XC + 3, x_sur, .5)
CORTE = Polygon([(XC + 3, YB)] + list(zip(qx, ypx(qx) + 2.6)) + [(x_sur, YB)]).buffer(0)
banda = lambda a, b: Polygon([(0, Y(a)), (W, Y(a)), (W, Y(b)), (0, Y(b))])


def rotulo(t, e0, pt, esp):
    xa, xb = XC + 8, lad(e0) - 11
    while ancho(t, "im", pt, esp) > xb - xa:
        pt, esp = pt * .97, esp * .85
    w_, m = ancho(t, "im", pt, esp), (xa + xb) / 2
    q = np.linspace(m - w_ / 2 - 1.5, m + w_ / 2 + 1.5, 70)
    u = (q - m) / w_ * 2
    pts = np.c_[q, Y(e0) + 3 * u ** 2 + 2.6 * u]
    CURVAS.append((t, pts, pt, esp))
    T.estorba(LineString(pts).buffer(pt * PT * .6))


rotulo("Región de transición", 110, 24, 5.5)
rotulo("Región de la Scalesia", 230, 21, 3)
rotulo("Región parda, de las hepáticas", 350, 18, 1)
rotulo("Región de la Miconia", 500, 17, .8)

pend = lambda x: math.degrees(math.atan2(ypx(x + 8) - ypx(x - 8), 16))


def ang(x, y, r):
    base = pend(x) * math.exp(-(y - ypx(x)) / 28.)
    u = r.random()
    return base + r.normal(0, 5) if u < .6 else base * .4 - r.uniform(6, 22) if u < .84 else base + r.uniform(8, 24)


faltan = []
for z, a, b in reversed(ZONAS_SUR):
    L = sorted([q for q in ESP if q["sur"] == z], key=lambda q: (q["nombre"] not in CLAVE, -len(q["nombre"])))
    if z == "arida":
        hiladas(T, L, [(Y(5.5), XC + 5, x_sur - 112), (Y(15), XC + 5, x_sur - 121), (Y(24.5), XC + 5, lad(37) - 4), (Y(34), XC + 5, lad(48) - 6)],
                lambda q: 11 if q["nombre"] in CLAVE else 9.6, aire=2)
        continue
    reg = CORTE.intersection(banda(a, min(b, 861)))
    for q in L:
        gr = q["nombre"] in CLAVE
        tam = (12, 10.4, 9.2, 8) if z == "pampa" else (17, 15, 13) if gr else (12.5, 11, 9.6, 8.4, 7.6)
        fu = "r" if q["clase"] == "a" else "i"
        if not any(T.coloca(q["nombre"], reg, ang, fu, pt, 1.5 if pt > 9 else .5, 9000, 14) for pt in tam):
            faltan.append(q["nombre"])
print("no caben dentro:", faltan, "| puestos:", len(T.puestos), flush=True)

TM = Rotulos(7)
agua = Polygon([(x_sur + 3, YB + 3), (X1 - 3, YB + 3), (X1 - 3, MY1 - 3), (X(8.8), MY1 - 3), (X(10.9), YB + 27), (X(12.4), YB + 12)]).buffer(0)
MARES = sorted([q for q in ESP if q["clase"] == "m"], key=lambda q: -len(q["nombre"]))
en_mar = [q["nombre"] for q in MARES if any(TM.coloca(q["nombre"], agua, lambda x, y, r: r.normal(0, 4), "i", pt, 1.2, 9000) for pt in (10, 9, 8, 7.4))]
print("en el mar:", len(en_mar), "de", len(MARES), [q["nombre"] for q in MARES if q["nombre"] not in en_mar])


def parrafo_mixto(c, txt, x, y, w, pt, inter=1.17):
    """Párrafo en redonda con las palabras entre asteriscos en cursiva (nombres científicos)."""
    esp, cx = ancho(" a", "r", pt) - ancho("a", "r", pt), x
    for p_ in txt.split(" "):
        f, t = ("i", p_.replace("*", "")) if p_[0] == "*" else ("r", p_)
        a = ancho(t, f, pt)
        if cx + a > x + w and cx > x:
            cx, y = x, y + pt * PT * inter
        texto(c, t, cx, y, f, pt)
        cx += a + esp
    return y


def dibuja(c):
    r = np.random.default_rng(97)
    c.save()
    c.clipRect(skia.Rect.MakeLTRB(X0, MY0, X1, MY1), True)
    q = np.arange(X0 - 1, x_sur, .4)
    linea(c, trazo_vivo(np.c_[q, ypx(q)], r, .05), .38)
    plantas_perfil(c, r, X0 - 1, XC, altura, ypx, ZONAS_NORTE, 1.2)
    plantas_perfil(c, r, XC, x_sur - .6, altura, ypx, ZONAS_SUR, 1.2, orilla_d=x_sur - 34)
    linea(c, trazo_vivo([(X0, YB), (x_sur, YB)], r, .05), .28)
    linea(c, trazo_vivo([(x_sur - 1, YB), (X1, YB)], r, .03), .2, TINTA_MAR)
    for e in (40, 180, 280, 420, 580):
        puntos_limite(c, r, Y(e), XC, lad(e), lambda a, b: b > ypx(a) + .6)
    for t, pts, pt, esp in CURVAS:
        texto_curvo(c, t, pts, "im", pt, SEPIA, 255, esp)
    T.dibuja(c)
    TM.dibuja(c, TMAR)
    lit = [q for q in ESP if q["sur"] == "litoral"]
    for i, q in enumerate(lit):
        x = x_sur - 100 + i * 98 / (len(lit) - 1)
        y = min(YB - 10.5, float(min(ypx(x - 5), ypx(x))) - 9.5) if i < 4 else YB - 10.5 - 1.6 * max(0, 8 - i) / 8
        texto(c, q["nombre"], x + 1, y, "r" if q["clase"] == "a" else "i", 10, "i", ang=-52)
    texto(c, "Orilla: manglar y playa", x_sur - 44, YB - 56, "im", 15, "c", SEPIA, esp=.4)
    texto(c, "Región seca", lad(40) + 4, YB - 56, "im", 15, "c", SEPIA, esp=.4)
    texto(c, "Coladas de basalto, una sobre otra", XC + 40, YB + 27, "i", 17, "i", SEPIA, esp=1.2)
    texto(c, "Pampa", lad(735) + 23, Y(735) - 3, "im", 17, "i", TC, esp=2)
    for i in range(0, len(faltan), 2):
        texto(c, "  ·  ".join(faltan[i:i + 2]), lad(735) + 23, Y(735) + 3 + 5.2 * (i // 2), "i", 10.6, "i")
    texto(c, f"Cerro Crocker, {PICO:.0f} metros", XC + 9, Y(861) - 6, "i", 16, "i")
    texto(c, "Garúa, de junio a diciembre", X1 - 10, Y(815), "i", 16, "d", TC, esp=.5)
    # alturas, dentro del cuadro
    for m in range(0, 901, 50):
        linea(c, [(X0, Y(m)), (X0 + (3.6 if m % 100 == 0 else 2), Y(m))], .2)
        linea(c, [(X1, Y(m)), (X1 - (3.6 if m % 100 == 0 else 2), Y(m))], .2)
        if m % 100 == 0 and m:
            texto(c, f"{m} m" if m == 900 else str(m), X0 + 5.4, Y(m) + 1.3, "r", 10.5, "i")
            texto(c, f"{m} m" if m == 900 else str(m), X1 - 5.4, Y(m) + 1.3, "r", 10.5, "d")
    c.restore()
    for d, g in ((0, .28), (-2.2, .95)):
        linea(c, [(X0 + d, MY0 + d), (X1 - d, MY0 + d), (X1 - d, MY1 - d), (X0 + d, MY1 - d)], g, cerrada=True)
    # friso
    for i, (z, t, alt, hp, tx) in enumerate(FRISO):
        x, y = X0 + (i % 3) * (AN + GAP), SUELO[i // 3]
        linea(c, trazo_vivo([(x - 3, y), (x + AN + 3, y)], r, .10), .3)
        turno = 0
        for capa, (k_, dy) in enumerate(((.8, -.2), (1., 1.4))):
            px = x + 2 + 5 * capa
            while px < x + AN - 3:
                zz = "litoral" if z == "arida" and px > x + AN * .74 else z
                g, rel = P.elige(r, zz)
                turno += 1
                if z == "pampa" and (g is P.miconia or turno in (9, 12, 41)):     # arriba solo se alza el helecho arbóreo
                    g, rel = P.helecho_arboreo, .9
                if zz == "arida":                                                  # que no falte ninguna figura del paisaje seco
                    g, rel = ((P.palo_santo, 1.), (P.matorral, .5), (P.opuntia, 1.05), (P.matorral, .45), (P.candelabro, 1.1), (P.matorral, .5))[turno % 6]
                hh = hp * rel * k_ * r.uniform(.82, 1.12)
                if g is P.miconia:
                    g, hh = P.miconia_grande, hp * k_ * r.uniform(.82, 1.12)
                g(c, r, min(max(px, x + hh * .42 - 3), x + AN + 3 - hh * .42), y + dy, hh, tam=1.25)
                px += r.uniform(.6, 1.) * hp * (.5 if rel > .7 else .4)
        texto(c, t, x, y + 14.5, "im", 18, "i", SEPIA)
        texto(c, alt, x, y + 20.6, "i", 13, "i")
        parrafo_mixto(c, tx, x, y + 27.4, AN, 13)
    texto(c, "CUADRO FÍSICO", W / 2, 68, "t", 92, "c", esp=2.4)
    texto(c, "DE LA ISLA SANTA CRUZ", W / 2, 97, "t", 58, "c", esp=2.2)
    texto(c, "Geografía de las plantas en la ladera del sur, del manglar a la pampa", W / 2, 119, "i", 26, "c", esp=.2)
    y = 777
    parrafo(c, "Corte del Cerro Crocker a Puerto Ayora. Escala de las distancias, 1:30 000; las alturas van aumentadas 12 veces. Plantas en cursiva, animales en redonda, cada uno en la región donde vive. "
               "Los árboles del friso no guardan una misma escala.", X0, y, 390, "r", 10.6, 1.17)
    parrafo(c, "Regiones, alturas y lava: S. Itow, Noticias de Galápagos 17 (1971) y Pacific Science 46 (1992). Garúa: M. Trueman y N. d’Ozouville, Galapagos Research 67 (2010). Nombres: Galapagos Species Database, Fundación Charles Darwin; "
               "presencia en la isla, GBIF. Relieve: Copernicus DEM GLO-30, © DLR e.V. 2010–2014 y © Airbus Defence and Space GmbH 2014–2018, facilitado bajo COPERNICUS por la Unión Europea y la ESA; todos los derechos reservados. "
               "A la manera de Humboldt y Bonpland, 1807.", X0, y + 10.5, 390, "r", 8.6, 1.17, (84, 72, 58))
    emblema(c, X1 - 21, y - 4, 21)
    texto(c, "ART GALÁPAGOS", X1 - 25, y + 6.2, "r", 11, "d", esp=.9)
    texto(c, "Lámina para mirar, no para navegar", X1 - 25, y + 11.2, "i", 9, "d")


entrega(H, dibuja, "v3-ladera-del-sur_A1-594x841mm", "Cuadro físico de la isla Santa Cruz, ladera del sur", FINAL, "v3",
        ((XC - 4, Y(330)), (X0 + 2 * (AN + GAP) + 10, SUELO[1] - 42), (x_sur - 118, YB - 66)))
