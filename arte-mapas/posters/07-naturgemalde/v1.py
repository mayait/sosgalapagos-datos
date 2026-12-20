# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Versión 1 · Humboldt coloreado: ladera norte pintada, ladera sur cortada y llena de nombres. 1100 × 733 mm."""
import sys

from escena import *
from escena import _visible

PPP = int(sys.argv[1]) if len(sys.argv) > 1 else 300
FINAL = "--final" in sys.argv
W, HH = 1100, 733
MX, MY0, MY1 = 60, 146, 655            # recuadro
COLI, COLD = 95, 95                  # ancho de los bloques de columnas
EXA = 10
ESC = 25.0                             # mm por km (1:40 000)
KALT = ESC / 1000 * EXA                # mm por metro de altura
X0, X1 = MX + COLI, W - MX - COLD      # cuadro pintado
XC = X0 + 18 + 15.9 * ESC              # abscisa de la cumbre
YB = MY1 - 72                          # nivel del mar
KPROF = 2.3                           # mm de caída por km de profundidad (vista desde el oeste, algo en alto)
XT = XC - 30                           # rasgadura entre la mitad pintada y el corte

carga_fuentes()
A = dem()
km, ele, PICO = perfil(A)
X = lambda k: XC + np.asarray(k) * ESC
Y = lambda e: YB - np.asarray(e) * KALT
ypx = lambda x: np.interp(x, X(km), Y(ele))
x_sur = float(X(km[ele > 0].max()))
x_norte = float(X(km[ele > 0].min()))
H = Hoja(W, HH, PPP)
R = np.random.default_rng(1807)

# ── cielo ──
v = H.ventana(X0, MY0, X1, YB)
ys, xs = H.ejes(v)
h, w = len(ys), len(xs)
alto = 1 - (ys - MY0) / (YB - MY0)                     # 1 arriba, 0 en el horizonte
n1 = ruido(h, w, 45 * H.k, 21, 4)
n2 = ruido(h, w, 9 * H.k, 22, 3)
f = np.clip(.42 + .62 * alto[:, None] ** 1.1 + .05 * n1 + .025 * n2, 0, 1)
arriba, abajo = np.array((158, 186, 192), np.float32), np.array(CIELO, np.float32)
t = suave(.25, 1., alto)[:, None, None]
H.aguada(v, abajo * (1 - t) + arriba * t, f)
tono = np.clip(.07 + .27 * alto[:, None] ** 1.25 + .035 * n1 + .012 * n2, .02, .5) * np.ones((1, w), np.float32)
H.tinta(v, tono, (74, 104, 114), paso=.38, alfa=.62)
del f, tono, n1, n2, t

# jirón alto, a todo lo ancho
B = []
for x in np.arange(X0 - 6, X1 + 8, 3.1):
    g = .5 + .5 * math.sin(x * .043) * math.sin(x * .017 + 1)
    for _ in range(2):
        B.append((x + R.normal(0, 2), Y(1285) + 4 * math.sin(x * .02) + R.normal(0, 1.2), R.uniform(1.4, 3.2) + 3.0 * g))
B.sort(key=lambda q: q[1])
nube(H, H.ventana(X0, Y(1285) - 26, X1, Y(1285) + 30), B, R, fuerza=.85, tinta=.3)

# banco de garúa contra la ladera sur; techo ≈ 800 m
B = []
for capa in range(7):
    q = capa / 6
    x = XC + 26 + 10 * q
    while x < X1 + 12:
        u = (x - XC) / (X1 - XC)
        techo = 770 - 90 * max(0, u - .55) - 70 * max(0, .25 - u) * 4 + 38 * math.sin(x * .045) + 25 * math.sin(x * .11)
        y = Y(techo * (1 - .60 * q) + 110 * q) + R.normal(0, 3.5)
        B.append((x, y, R.uniform(10, 25) * (1 - .30 * q)))
        x += R.uniform(8, 17)
nube(H, H.ventana(XC, Y(900), X1, YB), B, R, tinta=.36)
# unas pocas borlas bajas al norte, lejos, donde la ladera es seca
B = [(x, Y(250) + 5 * math.sin(x * .07) + R.normal(0, 2), R.uniform(3.5, 8)) for x in np.arange(X0 - 5, X0 + 66, 4.2)]
nube(H, H.ventana(X0, Y(420), X0 + 84, YB), B, R, fuerza=.7, tinta=.26)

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

# ── mitad pintada ──
v = H.ventana(X0, Y(920), XT + 8, MY1)
ys, xs = H.ejes(v)
lat = LAT_CUMBRE - (xs - XC) / ESC / KM_GRADO
dp = .030
nprof = int(27 / dp)
lon = LON_CUMBRE - np.arange(nprof) * dp / KM_GRADO
suavizado = nd.gaussian_filter(A, 1.5)
LA, LO = np.meshgrid(lat, lon, indexing="ij")
E = muestra(suavizado, LA, LO).astype(np.float32)
E[:, 0] = np.interp(-(xs - XC) / ESC, -km[::-1], ele[::-1])  # la cresta coincide con el perfil del corte
dz = nd.gaussian_filter(A, 2.2)
gy, gx = np.gradient(dz, 30.)
G1, G2 = muestra(gx, LA, LO), muestra(gy, LA, LO)
prof = _visible(E, KPROF, KALT, dp, YB - ys[0], len(ys), H.k)
cols = np.broadcast_to(np.arange(len(xs), dtype=np.float32), prof.shape)
toma = lambda M: nd.map_coordinates(M, [cols, np.maximum(prof, 0)], order=1)
EV = toma(E)
tierra = (prof >= 0) & (EV > .6)
borde = xs[None] < XT + 1.8 + 1.2 * np.sin(ys[:, None] * .21)
tierra &= borde
# junto al corte, los cerros de atrás bajan hasta el perfil: si no, el borde los deja como una astilla en el cielo
tierra &= (xs[None] < XT - 30) | (ys[:, None] > ypx(xs)[None] - np.clip(XT - .5 - xs, 0, 99)[None] * 3.2)
lado = suave(.05, .95, tierra.astype(np.float32))
nz = ruido(len(ys), len(xs), 7 * H.k, 42, 4)
ng = ruido(len(ys), len(xs), 28 * H.k, 43, 3)
col = color_por_altura(np.maximum(EV + 26 * nz * suave(60, 240, EV) + 12 * ng, 1), ZONAS_NORTE, 30)
luz = np.clip(.5 + 8. * toma(G1) * .9 + 8. * toma(G2) * -.6, 0, 1)        # luz desde el noroeste
som = (luz - .5)[..., None]
col = col * (1 + .34 * np.minimum(som, 0)) + (250 - col) * np.maximum(som, 0) * .42
costa = np.clip(1 - EV / 9, 0, 1) * (prof > 0)
col = col * (1 - .22 * costa[..., None])
blanco = np.clip(.86 + .07 * nz + .05 * ng, 0, 1)                              # la aguada deja ver el papel
H.aguada(v, col, lado * blanco)
H.tinta(v, lado * np.clip(.07 + .75 * np.clip(.5 - luz, 0, .5) + .03 * nz + .10 * costa, 0, .6), (74, 60, 44), paso=.34, alfa=.72)
# costa del oeste tal como se ve: última fila de tierra de cada columna
hay = tierra.any(0)
ult = np.where(hay, len(ys) - 1 - tierra[::-1].argmax(0), int((YB - ys[0]) * H.k))
COSTA = (xs[::4].copy(), nd.maximum_filter1d(ys[np.clip(ult, 0, len(ys) - 1)], int(4 * H.k))[::4].copy())
# orilla: filete claro de rompiente
rom = nd.gaussian_filter((~tierra & (ys[:, None] > YB - .5) & borde).astype(np.float32) * nd.gaussian_filter(tierra.astype(np.float32), .55 * H.k), .12 * H.k)
H.aguada(v, (240, 238, 226), np.clip(rom * 2.2, 0, .75))

# plantas de la mitad pintada: muestreo en la hoja, de lejos a cerca
PL = []
MOTA = ruido(len(ys), len(xs), 10 * H.k, 77, 3)
SOMB = np.clip(.5 - luz, -.3, .4)
ni = 90000
px = R.uniform(X0, XT - .8, ni); py = R.uniform(ys[0], MY1, ni)
orden = []
for x, y in zip(px, py):
    j, i = int((x - xs[0]) * H.k), int((y - ys[0]) * H.k)
    if 0 <= i < prof.shape[0] and 0 <= j < prof.shape[1] and tierra[i, j]:
        orden.append((prof[i, j], x, y, EV[i, j]))
orden.sort()
ocup = {}
for d, x, y, e in orden:
    cerca = d * dp / 24
    z = zona_de(max(1, e + R.normal(0, 22) * min(1, e / 120)), ZONAS_NORTE)
    if e < 5 and d > 3 and R.random() < .3:
        z = "litoral"
    sep = {"litoral": 2.1, "arida": 5.0, "transicion": 3.0, "scalesia": 2.2, "pampa": 2.3}[z] * (.8 + .6 * cerca)
    q = float(MOTA[int((y - ys[0]) * H.k), int((x - xs[0]) * H.k)])
    sep *= math.exp(-.34 * q) * ((1.25 - .6 * min(1, e / 400)) if z == 'arida' else 1) * R.uniform(.75, 1.25)
    cl = (int(x / 2.5), int(y / 2.5))
    if any((x - q[0]) ** 2 + ((y - q[1]) * 1.75) ** 2 < sep * sep for a in (-2, -1, 0, 1, 2) for b in (-2, -1, 0, 1, 2) for q in ocup.get((cl[0] + a, cl[1] + b), ())):
        continue
    ocup.setdefault(cl, []).append((x, y))
    PL.append((x, y, z, cerca))
print("plantas pintadas", len(PL), flush=True)
del E, G1, G2, EV, prof, col, luz, som, nz, ng, lado, blanco, costa, rom, LA, LO

# ── corte ──
v = H.ventana(XT - 8, Y(920), X1, MY1)
ys, xs = H.ejes(v)
yp = ypx(xs)
borde = xs[None] > XT + 1.2 * np.sin(ys[:, None] * .21)
fondo_mar = YB + np.interp((xs - XC) / ESC, [0, 13.2, 13.6, 14.6, 15.6, 17], [0, 0, 4, 15, 24, 28])   # plataforma, a la misma escala
cara = (ys[:, None] > yp[None]) & (ys[:, None] <= YB) & borde & (xs[None] < x_sur)
roca = (ys[:, None] > np.maximum(fondo_mar[None], YB)) & borde
nz = ruido(len(ys), len(xs), 16 * H.k, 51, 4)
eh = np.clip((YB - ys) / KALT, 0, 900)[:, None] + 16 * nz
tin = color_por_altura(eh, ZONAS_SUR, 26)
bajo = np.clip((ys[:, None] - yp[None]), 0, 400)
orilla = np.exp(-bajo / 5.)
m = nd.gaussian_filter(cara.astype(np.float32), .12 * H.k)
H.aguada(v, np.asarray(PAPEL, np.float32) + 3, m * .97)
H.aguada(v, tin, m * np.clip(.20 + .05 * nz + .30 * orilla, 0, .7))
izq = np.exp(-np.clip(xs[None] - XT, 0, 99) / 6.)
H.tinta(v, m * np.clip(.055 + .16 * orilla + .20 * izq + .012 * nz, 0, .5), (92, 74, 54), paso=.62, ancho=.22, alfa=.85, semilla=8)
m = nd.gaussian_filter(roca.astype(np.float32), .12 * H.k)
prof_r = (ys[:, None] - YB) / (MY1 - YB)
H.aguada(v, np.asarray((222, 199, 162), np.float32) * (1 - .07 * prof_r[..., None]), m * np.clip(.82 + .06 * nz, 0, 1))
col = np.sin((ys[:, None] + 1.6 * nz + (xs[None] - XC) * .012) * 2 * np.pi / 5.2)
H.tinta(v, m * np.clip(.07 + .10 * prof_r + .12 * np.clip(col, 0, 1) ** 4 + .16 * izq + .02 * nz, 0, .6), (88, 66, 46), paso=.40, alfa=.8, semilla=8)
del m, cara, roca, tin, eh, nz, orilla, bajo

# ── nombres ──
xx = np.arange(XT + 4, x_sur, .5)
yy = ypx(xx)
corte = Polygon([(XT + 4, YB)] + list(zip(xx, yy + 2.2)) + [(x_sur, YB)]).buffer(0)
banda = lambda a, b: Polygon([(X0, Y(a)), (X1, Y(a)), (X1, Y(b)), (X0, Y(b))])
T = Rotulos(60)
NZ = {"arida": ("Región seca", "de 0 a 40 metros"), "transicion": ("Región de transición", "de 40 a 180 metros"),
      "scalesia": ("Región de la Scalesia", "de 180 a 280 metros"), "parda": ("Región parda, de las hepáticas", "de 280 a 420 metros"),
      "miconia": ("Región de la Miconia", "de 420 a 580 metros"), "pampa": ("Pampa de helechos y ciperáceas", "de 580 metros a la cumbre")}
CURVAS = []


def ladera_x(e):
    """abscisa de la ladera sur a la altura e"""
    q = km >= 0
    return float(np.interp(-e, -ele[q], X(km[q])))


def rotulo_zona(z, e0, pt, esp, xa=None, comba=3.2):
    t = NZ[z][0] + ", " + NZ[z][1]
    xa = xa or XT + 9
    xb = ladera_x(e0) - 9
    m = (xa + xb) / 2
    while ancho(t, "im", pt, esp) > xb - xa:
        pt, esp = pt * .97, esp * .85
    w = ancho(t, "im", pt, esp)
    xs_ = np.linspace(m - w / 2 - 1.5, m + w / 2 + 1.5, 60)
    u = (xs_ - m) / w * 2
    pts = np.c_[xs_, Y(e0) + comba * u ** 2 * .8 + comba * .7 * u]
    CURVAS.append((z, pts, pt, esp))
    T.estorba(LineString(pts).buffer(pt * PT * .6))


rotulo_zona("transicion", 112, 16, 2.2)
rotulo_zona("scalesia", 231, 13, 1.7)
rotulo_zona("parda", 350, 14, .9)
rotulo_zona("miconia", 500, 13, .5)
T.estorba(Polygon([(0, 0), (XC - 2, 0), (XC - 2, Y(670)), (0, Y(670))]).buffer(0).intersection(Polygon([(0, Y(675)), (W, Y(675)), (W, Y(560)), (0, Y(560))])))

pend = lambda x: math.degrees(math.atan2(ypx(x + 8) - ypx(x - 8), 16))


def ang(x, y, r):
    lejos = (y - ypx(x))
    s = pend(x)
    q = math.exp(-lejos / 26.)
    base = s * q
    u = r.random()
    if u < .60:
        return base + r.normal(0, 5)
    if u < .84:
        return base * .4 - r.uniform(6, 24)
    return base + r.uniform(8, 26)


def ang_bajo(x, y, r):
    return r.normal(0, 3.2)


ESP = especies()
faltan = []


def hiladas(L, reg, clave):
    # la región seca mide 10 mm de alto y más de 300 de largo: los nombres van en tres hiladas que tiemblan un poco
    r = np.random.default_rng(12)
    L = [L[i] for i in r.permutation(len(L))]
    filas = [[], [], []]
    largo = [0, 0, 0]
    tam = lambda q: 8.2 if q["nombre"] in clave else 7.4
    fu = lambda q: "r" if q["clase"] == "a" else "i"
    yl = [Y(6.8), Y(19.2), Y(31.6)]
    lim = [x_sur - 104, ladera_x(19.2 + 9) - 3, ladera_x(31.6 + 9) - 3]
    xa = XT + 6
    for q in sorted(L, key=lambda q: -len(q["nombre"])):
        i = int(np.argmin([largo[j] / (lim[j] - xa) for j in range(3)]))
        filas[i].append(q)
        largo[i] += ancho(q["nombre"], fu(q), tam(q)) + 3
    for i in range(3):
        f = [filas[i][j] for j in r.permutation(len(filas[i]))]
        w = [ancho(q["nombre"], fu(q), tam(q)) for q in f]
        hueco = (lim[i] - xa - sum(w)) / max(1, len(f) - 1 + .6)
        print("hilada", i, "hueco", round(hueco, 1))
        x = xa + hueco * .3
        for q, a in zip(f, w):
            T.puestos.append((q["nombre"], x + a / 2, yl[i] + r.normal(0, .22), r.normal(0, .9), fu(q), tam(q), a))
            x += a + hueco

for z, a, b in reversed(ZONAS_SUR):
    reg = corte.intersection(banda(a, min(b, 861)))
    L = [q for q in ESP if q["sur"] == z]
    L.sort(key=lambda q: -len(q["nombre"]))
    clave = {"Scalesia pedunculata", "Miconia robinsoniana", "Opuntia echios", "Cyathea weatherbyana", "Pernettya howellii", "Zanthoxylum fagara", "Bursera graveolens", "Chelonoidis porteri", "Psidium galapageium"}
    L.sort(key=lambda q: (q["nombre"] not in clave, -len(q["nombre"])))
    if z == "arida":
        hiladas(L, reg, clave)
        continue
    for q in L:
        gr = q["nombre"] in clave
        tam = (14, 12, 10.5) if gr and z in ("transicion", "scalesia", "parda") else (11.5, 10) if gr else (8.6, 7.8) if z == "pampa" else (10.4, 9.4, 8.4) if z != "scalesia" else (8.2, 7.6)
        fu = "r" if q["clase"] == "a" else "i"
        fn = ang_bajo if z == "arida" else ang
        if not (any(T.coloca(q["nombre"], reg, fn, fu, pt, 1.0, 3500) for pt in tam) or T.coloca(q["nombre"], reg, fn, fu, 7.3, .5, 14000)
                or T.coloca(q["nombre"], reg, ang_bajo, fu, 7.3, .25, 60000)):
            faltan.append((z, q["nombre"]))
print("sin sitio:", faltan, "| puestos:", len(T.puestos), flush=True)

# nombres del mar: a la derecha, en el agua del corte; a la izquierda, en primer término
TM = Rotulos(7)
agua_d = Polygon([(x_sur + 2, YB + 1.6), (X1 - 2, YB + 1.6), (X1 - 2, YB + 22), (XC + 14.5 * ESC, YB + 13)])
cx = np.arange(X0 + 4, XT - 12, 2.)
agua_i = Polygon([(X0 + 4, MY1 - 4)] + [(x, float(np.interp(x, COSTA[0], COSTA[1])) + 3) for x in cx] + [(XT - 12, MY1 - 4)]).buffer(0)
mar = [q for q in ESP if q["clase"] == "m"]
iz = [q for q in mar if q["v2"] == "N"]
de = [q for q in mar if q["nombre"] in ("Eucidaris galapagensis",)]
iz = [q for q in mar if q not in de]


def perfil_sky(c, r):
    """Arbolitos a lo largo del perfil cortado, cada uno en su zona."""
    for pasada, (dy, f) in enumerate(((.0, .95), (.55, 1.12))):
        x = XT - 2
        while x < x_sur - .6:
            e = float(np.interp(x, X(km), ele))
            z = zona_de(max(1, e + r.normal(0, 14) * min(1, e / 60)), ZONAS_SUR)
            if x > x_sur - 30 and r.random() < .8:
                z = "litoral"
            g, rel = P.elige(r, z)
            alto_ = {"litoral": 6.2, "arida": 7., "transicion": 7.8, "scalesia": 9.6, "parda": 8.6, "miconia": 8.0, "pampa": 7.}[z]
            g(c, r, x, float(ypx(x)) + dy, alto_ * rel * f * r.uniform(.8, 1.15))
            x += r.uniform(.5, 1.) * {"litoral": 4.6, "arida": 6., "transicion": 4.6, "scalesia": 4.1, "parda": 4.4, "miconia": 3.8, "pampa": 3.3}[z]


# ───────────────────────── todo lo vectorial ─────────────────────────
def columnas(c):
    g = lambda *a, **k: linea(c, *a, **k)
    izq = [("METROS", 15), ("TEMPERATURA|media del año", 36), ("LLUVIA|Y GARÚA", 44)]
    der = [("ANIMALES|según la altura", 44), ("SUELO|lava desnuda", 36), ("PIES", 15)]
    yh = MY0 + 24
    ymil = lambda n: f"{n:,}".replace(",", " ")
    for lado, x in ((izq, MX), (der, X1)):
        g([(x, yh), (x + 95, yh)], .22)
        for k, (t, a) in enumerate(lado):
            if k:
                g([(x, MY0), (x, MY1)], .22)
            ls = t.split("|")
            y = MY0 + 13.5 - (len(ls) - 1) * 2.6
            for i, l in enumerate(ls):
                cab = i == 0 or l.isupper()
                texto(c, l, x + a / 2, y, "r" if cab else "i", (8.6 if a < 20 else 10.5) if cab else 10.5, "c", esp=(.1 if a < 20 else .5) if cab else 0)
                y += 5.4
            caja_col[ls[0]] = (x, a)
            x += a
    for m in range(0, 1701, 100):
        if Y(m) < yh + 5:
            continue
        x, a = caja_col["METROS"]
        texto(c, ymil(m), x + a - 3.4, Y(m) + 1.2, "r", 9.6, "d")
        for xx_, s_ in ((X0, -1), (X1, 1)):
            g([(xx_, Y(m)), (xx_ + s_ * (3.6 if m % 500 == 0 else 2.0), Y(m))], .2)
    for p_ in range(0, 5001, 500):
        x, a = caja_col["PIES"]
        texto(c, ymil(p_), x + 3.4, Y(p_ * .3048) + 1.2, "r", 9.6, "i")

    def celda(col, e, t, pt=10.6, cab=None):
        x, a = caja_col[col]
        paso = pt * PT * 1.16
        n = parrafo(c, t, x + 3, 0, a - 6, "i", pt, 1.16, dibuja=False) / paso
        y = Y(e) - (n - 1) / 2 * paso + pt * PT * .3 + (3.2 if cab else 0)
        if cab:
            texto(c, cab, x + a / 2, y - paso - .6, "r", 13, "c")
        parrafo(c, t, x + a / 2 - (a - 6) / 2, y, a - 6, "i", pt, 1.16, ancla="c")

    def filete(col, e):
        x, a = caja_col[col]
        g([(x, Y(e)), (x + a, Y(e))], .18)

    celda("TEMPERATURA", 18, "Puerto Ayora,|a 5 metros", cab="23,8°")
    celda("TEMPERATURA", 205, "La Caseta, a 200;|valor estimado", cab="21,6°")
    celda("TEMPERATURA", 620, "Media Luna, a 620;|valor estimado", cab="16,9°")
    celda("TEMPERATURA", 412, "El aire pierde 0,8° por cada 100 metros de subida.")
    celda("TEMPERATURA", 1330, "Sobre la cumbre del Crocker ya no hay isla, solo aire. En Isabela la tierra sigue hasta 1 705 metros.")
    celda("LLUVIA", 45, "Puerto Ayora, mediana del año. En 1985 cayeron 64; en 1983, con El Niño, 2 769. La garúa deja unos 10 al mes.", cab="277 mm")
    celda("LLUVIA", 290, "Bellavista, a 194 metros, mediana. De junio a diciembre garúa casi a diario, unos 70 al mes.", cab="813 mm")
    celda("LLUVIA", 620, "Media Luna; media estimada. Buena parte es niebla que gotea de las hojas.", cab="1 845 mm")
    celda("LLUVIA", 845, "Aquí se acaba el estrato de la garúa.")
    celda("LLUVIA", 1330, "Dos estaciones. De enero a mayo, calor, sol y aguaceros de capricho. De junio a diciembre, fresco, viento del sureste y garúa.")
    celda("ANIMALES", 12, "Iguanas y lobos marinos,|cangrejos, garzas.")
    celda("ANIMALES", 100, "Lagartijas de lava, cucuves, pinzones de tierra, iguanas terrestres.")
    celda("ANIMALES", 228, "Tortugas gigantes, que suben y bajan con las lluvias.")
    celda("ANIMALES", 350, "Pinzones de árbol, pinzón cantor, lechuza de campanario.")
    celda("ANIMALES", 500, "Petreles: pescan lejos y anidan en tierra, bajo la Miconia.")
    celda("ANIMALES", 690, "Pachay, un rascón diminuto que casi no vuela. Búhos de campo.")
    celda("ANIMALES", 1330, "Fragatas, piqueros y gaviotines van y vienen por todas las alturas.")
    celda("SUELO", 16, "99 de cada 100 partes.")
    celda("SUELO", 110, "65 partes de 100.")
    celda("SUELO", 230, "12 partes.")
    celda("SUELO", 350, "Sin medir.")
    celda("SUELO", 500, "Ninguna: todo es tierra.")
    celda("SUELO", 715, "Ninguna. Turberas de Sphagnum.")
    celda("SUELO", 1330, "La lluvia gasta la lava y hace suelo. Donde falta, queda la piedra como salió del volcán.")
    for e in (40, 180, 280, 420, 580, 861):
        filete("SUELO", e)
        filete("ANIMALES", e)


caja_col = {}
OTRAS = [("Volcán Wolf, Isabela", 1705, "i"), ("Cerro Azul, Isabela", 1674, "d"), ("La Cumbre, Fernandina", 1474, "i"), ("Volcán Darwin, Isabela", 1401, "d"),
         ("Volcán Alcedo, Isabela", 1173, "i"), ("Sierra Negra, Isabela", 1132, "d"), ("cerro más alto de Santiago", 908, "i"), ("cerro más alto de San Cristóbal", 724, "i")]


def dibuja(c):
    r = np.random.default_rng(99)
    clip = skia.Rect.MakeLTRB(X0, MY0, X1, MY1)
    c.save()
    c.clipRect(clip, True)
    # alturas de otras cumbres, escritas en el cielo como en la lámina de 1807
    tc = (34, 54, 66)
    for n, e, lado in OTRAS:
        pt = 13
        x = X0 + 60 if lado == "i" else X1 - 190
        if e < 1000:
            x = X0 + 14
        t = f"Altura del {n}" if n[0] in "VCc" else f"Altura de {n}"
        a_ = texto(c, f"{t}, {e:,} m".replace(",", " ", 0).replace(f"{e:,}", f"{e:,}".replace(",", " ")), x, Y(e) + 1, "im", pt, "i", tc, 255)
        xa, xb = x + a_ + 2, x + a_ + 34
        for q in np.arange(xa, xb, 1.15):
            c.drawCircle(float(q), float(Y(e)), .13, skia.Paint(Color=sk(tc, 220), AntiAlias=True))
    for x, y, z, cerca in PL:
        g, rel = P.elige(r, z)
        hb_ = {"litoral": 2.3, "arida": 3.9, "transicion": 3.8, "scalesia": 4.0, "pampa": 3.4}[z]
        g(c, r, x, y, hb_ * rel * (.78 + .75 * cerca) * r.uniform(.8, 1.2), tam=.62 + .3 * cerca)
    # línea del perfil y plantas del corte
    xx_ = np.arange(XT - 1, x_sur, .4)
    linea(c, trazo_vivo(np.c_[xx_, ypx(xx_)], r, .05), .34)
    perfil_sky(c, r)
    yr = np.arange(ypx(XT) - .5, MY1, .6)
    k_ = int((ypx(XT)) * H.k)
    linea(c, trazo_vivo(np.c_[XT + 1.2 * np.sin(yr * .21), yr], r, .16), .30, (70, 54, 38))
    # nivel del mar
    linea(c, trazo_vivo([(x_sur - 1, YB), (X1, YB)], r, .03), .2, TINTA_MAR)
    linea(c, trazo_vivo([(XT, YB), (x_sur, YB)], r, .05), .26)
    # límites difusos: puntos sueltos, no líneas
    for e in (40, 180, 280, 420, 580):
        xa = XT + 3
        xb = float(np.interp(-e, -ele[km >= 0], X(km[km >= 0]))) if e else x_sur
        n = int((xb - xa) * 2.6)
        xs_ = r.uniform(xa, xb, n)
        ys_ = Y(e) + r.normal(0, .55, n)
        p = skia.Paint(Color=sk(TINTA, 120), AntiAlias=True)
        for a, b in zip(xs_, ys_):
            if b > ypx(a) + .5:
                c.drawCircle(float(a), float(b), float(r.uniform(.06, .12)), p)
    for z, pts, pt, esp in CURVAS:
        t = NZ[z][0] + ", " + NZ[z][1]
        texto_curvo(c, t, pts, "im", pt, (84, 62, 40), 255, esp)
    T.dibuja(c)
    # pampa: el rótulo, y los nombres que no caben en la punta, van en el cielo a su altura
    xp, yp_ = XC - 15, Y(838)
    texto(c, "Pampa de helechos y ciperáceas, de 580 metros a la cumbre", xp, yp_, "im", 13, "d", (84, 62, 40))
    fp = [n_ for z_, n_ in faltan if z_ == "pampa"]
    for i in range(0, len(fp), 3):
        texto(c, "  ·  ".join(fp[i:i + 3]), xp, yp_ + 5 + 4.6 * (i // 3), "i", 10.4, "d")
    # litoral: los nombres brotan de la orilla, como los mangles
    lit = [q for q in ESP if q["sur"] == "litoral"]
    n = len(lit)
    for i, q in enumerate(lit):
        x = x_sur - 101 + i * 99 / (n - 1)
        texto(c, q["nombre"], x + .8, min(YB - 8.4, float(ypx(x - 4)) - 8.6) if i < 4 else YB - 8.4 - 1.6 * max(0, 8 - i) / 8, "r" if q["clase"] == "a" else "i", 8.6, "i", ang=-50)
    texto(c, "Orilla: manglar y playa", x_sur - 50, YB - 43, "im", 13, "c", (84, 62, 40), esp=.4)
    texto(c, "Región seca, de 0 a 40 metros", ladera_x(40) + 3, YB - 43, "im", 13, "d", (84, 62, 40), esp=.4)
    TM.dibuja(c, (34, 56, 64))
    texto(c, "Coladas de basalto, una sobre otra", XC + 70, YB + 34, "i", 15, "i", (84, 62, 40), esp=1.2)
    # cumbre
    texto(c, f"Cerro Crocker, {PICO:.0f} m", XC + 2, Y(861) - 15, "i", 14, "c")
    linea(c, [(XC, Y(861) - 13), (XC, Y(861) - 9)], .18)
    texto(c, "NORTE", X0 + 5, Y(330), "r", 13, "i", tc, esp=2.2)
    texto(c, "SUR", X1 - 5, Y(80), "r", 13, "d", tc, esp=2.2)
    c.restore()
    columnas(c)
    # filetes del recuadro
    for d, g in ((0, .28), (-2.2, .95)):
        linea(c, [(MX + d, MY0 + d), (W - MX - d, MY0 + d), (W - MX - d, MY1 - d), (MX + d, MY1 - d)], g, cerrada=True)
    linea(c, [(X0, MY0), (X0, MY1)], .28); linea(c, [(X1, MY0), (X1, MY1)], .28)
    # título
    texto(c, "CUADRO FÍSICO DE LA ISLA SANTA CRUZ", W / 2, 96, "t", 82, "c", esp=1.6)
    texto(c, "Geografía de las plantas, del manglar a la pampa", W / 2, 123, "i", 36, "c", esp=.3)
    # pie
    y = MY1 + 10.5
    an = 800
    parrafo(c, "Corte de norte a sur por el Cerro Crocker hasta Puerto Ayora. Escala de las distancias, 1:40 000; las alturas van aumentadas 10 veces. Ladera del norte, a la izquierda, pintada como se ve desde el oeste: más seca, su región árida sube hasta los 430 metros, la de transición hasta los 560 y la Scalesia hasta los 670. "
               "Ladera del sur, la de la garúa, cortada, con el nombre de cada planta (en cursiva) y de cada animal (en redonda) dentro de la región donde vive. "
               "Los límites son graduales: nadie los cruza de un paso.", MX, y, an, "r", 11.4, 1.18)
    parrafo(c, "Regiones, alturas, lava y temperaturas: S. Itow, Noticias de Galápagos 17 (1971) y Pacific Science 46 (1992). Lluvia y garúa: M. Trueman y N. d’Ozouville, Galapagos Research 67 (2010). "
               "Nombres: Galapagos Species Database, Fundación Charles Darwin; presencia en la isla, GBIF. Relieve: Copernicus DEM GLO-30, © DLR e.V. 2010–2014 y © Airbus Defence and Space GmbH 2014–2018, "
               "facilitado bajo COPERNICUS por la Unión Europea y la ESA; todos los derechos reservados. A la manera de Humboldt y Bonpland, 1807.", MX, y + 20, an, "r", 9, 1.18, (84, 72, 58))
    emblema(c, W - MX - 21, MY1 + 7, 21)
    texto(c, "ART GALÁPAGOS", W - MX - 25, MY1 + 17.2, "r", 11, "d", esp=.9)
    texto(c, "Lámina para mirar, no para navegar", W - MX - 25, MY1 + 22.2, "i", 8, "d")


for q in sorted(de, key=lambda q: -len(q["nombre"])):
    TM.coloca(q["nombre"], agua_d, lambda x, y, r: r.normal(3, 4), "i", 7.6, .6) or print("mar sin sitio", q["nombre"])
for q in sorted(iz, key=lambda q: -len(q["nombre"])):
    TM.coloca(q["nombre"], agua_i, lambda x, y, r: r.normal(0, 5), "i", 9.6, 2.2) or print("mar sin sitio", q["nombre"])

entrega(H, dibuja, "v1-humboldt-coloreado_1100x733mm", "Cuadro físico de la isla Santa Cruz", FINAL, "v1",
        ((XT - 8, YB - 110), (XT - 120, Y(760)), (XC - 45, Y(900))))
