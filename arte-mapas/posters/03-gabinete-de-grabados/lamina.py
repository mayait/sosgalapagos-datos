# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: ver LICENSE y NOTICE en la raíz del repositorio.
"""Gabinete de grabados: compone las tres láminas.

    python lamina.py v1|v2|v3 <ppp> <salida.png|.tif>
"""
import sys, json
sys.path.insert(0, __file__.rsplit("/", 1)[0] if "/" in __file__ else ".")
from taller import *
import isla

PRUSIA = COLOR["azul"]
SEPIA = (34, 30, 27)

NOMBRE = {                          # nombre común, nombre de la especie o el grupo que muestra la lámina
    "iguana-marina": ("Iguana marina", "Amblyrhynchus cristatus"),
    "iguana-terrestre": ("Iguana terrestre", "Conolophus subcristatus"),
    "fragata": ("Fragata", "Fregata"), "fragata-volando": ("Fragata", "Fregata"),
    "rabijunco": ("Rabijunco", "Phaethon aethereus"), "rabijunco-volando": ("Rabijunco", "Phaethon aethereus"),
    "tortuga-cuello": ("Tortuga gigante", "Chelonoidis niger"), "tortuga-echada": ("Tortuga gigante", "Chelonoidis niger"),
    "tortuga-caparazon": ("Tortuga gigante", "Chelonoidis niger"), "tortuga-andando": ("Tortuga gigante", "Chelonoidis niger"),
    "lobo-marino": ("Lobo marino", "Otariidae"), "buho": ("Búho campestre", "Asio flammeus"),
    "garza": ("Garza blanca", "Ardea alba"), "flamenco": ("Flamenco", "Phoenicopterus"),
    "tiburon-martillo": ("Tiburón martillo", "Sphyrna"), "delfin": ("Delfín común", "Delphinus delphis"),
    "cachalote": ("Cachalote", "Physeter macrocephalus"), "caballito": ("Caballito de mar", "Hippocampus"),
    "pez-erizo": ("Pez erizo", "Diodon hystrix"), "carey": ("Tortuga carey", "Eretmochelys imbricata"),
    "carey-nadando": ("Tortuga carey", "Eretmochelys imbricata"), "zayapa": ("Zayapa", "Grapsus grapsus"),
    "piquero": ("Piquero de patas azules", "Sula nebouxii"), "cormoran": ("Cormorán no volador", "Nannopterum harrisi"),
    "gavilan": ("Gavilán de Galápagos", "Buteo galapagoensis"), "cucuve": ("Cucuve de San Cristóbal", "Mimus melanotis"),
    "pinzones-opuntia": ("Pinzón de cactus", "Geospiza scandens"), "pinzon-negro": ("Pinzón de tierra", "Geospiza"),
    "paloma": ("Paloma de Galápagos", "Zenaida galapagoensis"), "lagartija": ("Lagartija de lava", "Microlophus"),
    "aguila-pescadora": ("Águila pescadora", "Pandion haliaetus"), "petrel": ("Golondrina de tormenta", "Hydrobatidae"),
}


def titulo(L, x, y, k, sub):
    L.texto("GALÁPAGOS", x, y, 60 * k, "PlayfairDisplaySC-Regular", esp=7.5 * k)
    L.texto("GABINETE DE HISTORIA NATURAL", x, y + 12.5 * k, 19 * k, "PlayfairDisplaySC-Regular", esp=2.6 * k)
    if sub:
        L.texto(sub, x, y + 21.5 * k, 14.5 * k, "EBGaramond-Italic")


def pie(L, izq, der, y, k, lineas):
    L.emblema(der - 9 * k, y - 3 * k, 18 * k)
    L.texto("ART GALÁPAGOS", der - 21 * k, y - 1.6 * k, 10.5 * k, "PlayfairDisplaySC-Regular", al="d", esp=.9 * k)
    for i, t in enumerate(lineas):
        L.texto(t, izq, y - (len(lineas) - 1 - i) * 4.4 * k, 10.5 * k, "EBGaramond", al="i", color=(84, 74, 64))


# ---------------------------------------------------------------- 1 · isla-collage
V1 = [  # nombre, x, y, ancho (mm), giro, espejo, ¿sale de la costa?
    ("pinzones-opuntia", 320, 160, 98, 8, False, False),
    ("fragata", 338, 312, 134, 0, False, False),
    ("gavilan", 400, 252, 118, 0, False, False),
    ("flamenco", 374, 374, 128, 0, False, False),
    ("aguila-pescadora", 468, 446, 100, 0, False, False),
    ("garza", 392, 466, 140, 0, True, False),
    ("caballito", 572, 556, 54, 0, False, False),
    ("buho", 486, 548, 160, 0, False, False),
    ("tortuga-andando", 503, 632, 156, 0, False, False),
    ("cormoran", 596, 655, 96, 0, False, False),
    ("rabijunco", 602, 712, 135, 0, False, False),
    ("carey-nadando", 526, 762, 120, 0, False, False),
    ("lagartija", 265, 857, 150, 42, False, False),
    ("pinzon-negro", 358, 803, 100, 0, False, False),
    ("paloma", 453, 792, 128, 0, False, False),
    ("cucuve", 556, 806, 118, 0, False, False),
    ("piquero", 628, 786, 176, 0, False, False),
    ("pez-erizo", 352, 988, 74, 0, False, False),
    ("lobo-marino", 600, 892, 214, 0, True, False),
    ("tortuga-echada", 284, 926, 186, 0, False, False),
    ("tortuga-caparazon", 438, 894, 212, 0, False, False),
    ("delfin", 516, 988, 158, 2, False, False),
    ("iguana-terrestre", 246, 232, 232, 0, False, True),
    ("zayapa", 746, 812, 66, 8, False, True),
    ("iguana-marina", 189, 520, 214, 0, False, True),
    ("petrel", 112, 742, 62, 0, False, True),
    ("fragata-volando", 610, 190, 112, 0, False, True),
    ("rabijunco-volando", 715, 330, 70, 0, False, True),
]


def v1(ppp):
    L = Lamina(841, 1189, ppp)
    e = L.e
    # retícula fina: un meridiano y un paralelo cada 10'
    izq, der, sup, inf = 40, 801, 40, 1072
    for k in range(-5510, -5440, 10):
        x = isla.mm(k / 60, 0)[0]
        if izq < x < der:
            L.trazo([(x, sup), (x, inf)], .12, f=.55)
            g, m = divmod(-k, 60)
            L.texto(f"{g}°{m:02d}′ O" if m else f"{g}° O", x, sup - 3, 10.5, color=(84, 74, 64))
    for k in range(-70, 20, 10):
        y = isla.mm(0, k / 60)[1]
        if sup < y < inf:
            L.trazo([(izq, y), (der, y)], .12 if k else .3, f=.55)
            g, m = divmod(abs(k), 60)
            t = "Ecuador" if k == 0 else f"{g}°{m:02d}′ {'S' if k < 0 else 'N'}"
            L.texto(t, izq - 3, y, 10.5, color=(84, 74, 64), giro=90)
    L.trazo([(izq, sup), (der, sup), (der, inf), (izq, inf)], .3, cerrado=True)
    r = isla.islas()
    P = [p for v in r.values() for p in v]
    grande = [p for p in P if p.area > 1000]
    # la isla: papel recortado azul de Prusia, con su sombra
    M = isla.mascara(P, L.w, L.h, e)
    for y in range(0, L.h, 2048):
        y0, y1 = max(y - 200, 0), min(y + 2248, L.h)
        z = M[y0:y1]
        s1 = cv2.GaussianBlur(cv2.warpAffine(z, np.float32([[1, 0, 1.6 * e], [0, 1, 2.4 * e]]), (L.w, z.shape[0])), (0, 0), 2 * e)
        a, b = y - y0, min(y + 2048, L.h) - y0
        v = L.a[y:y + 2048].astype(np.float32)
        v *= 1 - .30 * s1[a:b, :, None].astype(np.float32) / 255 * np.float32([.82, .9, 1])
        m = z[a:b, :, None].astype(np.float32) / 255
        fibra = L.rng.standard_normal(v.shape[:2] + (1,)).astype(np.float32) * 1.4      # grano de papel teñido
        v += (np.float32(PRUSIA) * (v / v.mean((0, 1), keepdims=True).clip(1)).clip(.93, 1.05) + fibra - v) * m
        L.a[y:y + 2048] = np.clip(v, 0, 255).astype(np.uint8)
    pega = lambda fs: [L.pega(n, x, y, w, g, esp, None if libre else M, sombra=1.25) for n, x, y, w, g, esp, libre in fs]
    pega([f for f in V1 if not f[6]])
    for p in grande:                                         # filo de tinta en la costa; lo que sale de ella va encima
        L.trazo(np.array(p.exterior.coords), .35, cerrado=True)
    pega([f for f in V1 if f[6]])
    titulo(L, 420.5, 1106, 1.15, None)
    esp = sorted({NOMBRE[f[0]][1] for f in V1})
    t, fila = [], ""
    for s in esp:
        if len(fila) + len(s) > 150:
            t.append(fila.rstrip(" ·")); fila = ""
        fila += s + " · "
    t.append(fila.rstrip(" ·"))
    for i, q in enumerate(t):
        L.texto(q, 420.5, 1133.5 + i * 5.4, 12, "EBGaramond-Italic", color=(60, 52, 45))
    pie(L, 40, 801, 1163, 1, PIE["v1"])
    return L


# ---------------------------------------------------------------- 2 · sobre la carta de 1908
V2 = [  # nombre, x, y, ancho, giro, espejo, isla (x, y) o None, rótulo (dx, dy) respecto al centro
    ("tiburon-martillo", 150, 270, 128, 0, False, (98, 133), (0, 78)),
    ("fragata", 420, 140, 180, 0, False, (557, 388), (-70, 48)),
    ("pinzones-opuntia", 262, 335, 84, 0, False, (352, 330), (0, 70)),
    ("paloma", 455, 322, 84, 0, False, (424, 378), (30, 32)),
    ("rabijunco-volando", 642, 430, 106, 0, False, (562, 389), (30, 56)),
    ("cormoran", 112, 470, 92, 0, False, (196, 520), (-40, 79)),
    ("gavilan", 486, 470, 96, 0, False, (380, 530), (6, 70)),
    ("piquero", 716, 560, 150, 0, False, (690, 655), (16, 53)),
    ("iguana-terrestre", 592, 590, 148, 0, False, (470, 620), (-8, 56)),
    ("iguana-marina", 116, 690, 148, 0, False, (152, 590), (-12, 64)),
    ("cucuve", 756, 762, 74, 0, False, (668, 694), (0, 48)),
    ("tortuga-echada", 226, 812, 146, 0, False, (222, 730), (4, 68)),
    ("carey-nadando", 566, 748, 92, 0, False, None, (2, 38)),
    ("flamenco", 384, 892, 92, 0, False, (432, 805), (-12, 68)),
    ("tortuga-andando", 606, 900, 176, 0, False, (618, 826), (-6, 68)),
    ("cachalote", 168, 990, 220, 0, False, None, (0, 72)),
    ("delfin", 452, 1010, 160, 0, False, None, (14, 46)),
    ("lobo-marino", 722, 1000, 138, 0, True, None, (0, 58)),
]


def rotulo(L, n, x, y, pt=17, ficha=False):
    a, b = NOMBRE[n]
    if ficha:                                                # ficha de gabinete: papelito pegado con su filete
        fu = lambda t, q, f, es: L.fuente(f, q).getlength(t) / 4 / L.e + es * len(t)
        w = max(fu(a.upper(), pt * .62, "PlayfairDisplaySC-Regular", .55), fu(b, pt, "EBGaramond-Italic", 0)) / 2 + 3.4
        caja = lambda m: [(x - w + m, y - 5 + m), (x + w - m, y - 5 + m), (x + w - m, y + 9 - m), (x - w + m, y + 9 - m)]
        L.papelito(caja(0))
        L.trazo(caja(.9), .13, color=(120, 104, 88), cerrado=True)
    L.texto(a.upper(), x, y, pt * .62, "PlayfairDisplaySC-Regular", esp=.55)
    L.texto(b, x, y + pt * .36, pt, "EBGaramond-Italic")


def orilla(n, x, y, w, esp, isla_):
    """Dónde sale del animal el hilo que va a su isla: el último punto de la recta que cae sobre la figura."""
    fo = np.asarray(Image.open(f"{T}/planchas/{n}_forma.png").convert("L"))
    fo = fo[:, ::-1] if esp else fo
    k = fo.shape[1] / w
    p = np.linspace((x, y), isla_, 800)
    q = np.int32(np.c_[(p[:, 0] - x) * k + fo.shape[1] / 2, (p[:, 1] - y) * k + fo.shape[0] / 2])
    ok = [i for i, (a, b) in enumerate(q) if 0 <= a < fo.shape[1] and 0 <= b < fo.shape[0] and fo[b, a]]
    return p[max(ok[-1] - 4, 0)] if ok else p[0]


def v2(ppp):
    L = Lamina(841, 1189, ppp)
    e = L.e
    izq, der, sup, inf = 40, 801, 40, 1080
    c = cv2.imread(f"{T}/planchas/carta1908.png", 0)
    w, h = round((der - izq) * e), round((inf - sup) * e)
    c = cv2.resize(c, (w, h), interpolation=cv2.INTER_AREA if w < c.shape[1] else cv2.INTER_CUBIC)
    c = cv2.GaussianBlur(c, (0, 0), .01 + ppp / 500)
    ve = np.uint8([[255]])                                   # velo apenas más frío en el mar, como papel de carta
    L.tinta(np.repeat(np.repeat(ve, h, 0), w, 1), COLOR["turquesa"], .10, (round(izq * e), round(sup * e)))
    L.tinta(c, PRUSIA, .62, (round(izq * e), round(sup * e)))
    del c
    for g, q in ((0, .5), (2.2, .18)):
        L.trazo([(izq - g, sup - g), (der + g, sup - g), (der + g, inf + g), (izq - g, inf + g)], q, cerrado=True)
    for n, x, y, w, g, esp, isl, r in V2:
        if isl:                                              # hilo fino del animal a su isla
            L.trazo([orilla(n, x, y, w, esp, isl), isl], .22, color=(150, 78, 58))
            a = np.linspace(0, 2 * np.pi, 40)
            L.trazo(np.c_[isl[0] + 1.1 * np.cos(a), isl[1] + 1.1 * np.sin(a)], .9, color=(217, 119, 90), cerrado=True)
    for n, x, y, w, g, esp, isl, r in V2:
        L.pega(n, x, y, w, g, esp, sombra=1.25)
    for n, x, y, w, g, esp, isl, r in V2:
        rotulo(L, n, x + r[0], y + r[1], ficha=True)
    titulo(L, 420.5, 1114, 1.1, None)
    L.texto("Dieciocho grabados sobre la carta náutica de 1908", 420.5, 1140, 15, "EBGaramond-Italic", color=(60, 52, 45))
    pie(L, 40, 801, 1163, 1, PIE["v2"])
    return L


# ---------------------------------------------------------------- 3 · friso de diez
V3 = [  # nombre, x, ancho, espejo, altura de los pies sobre la línea de suelo (mm). De atrás hacia delante
    ("flamenco", 132, 186, False, 0),
    ("garza", 702, 180, False, 0),
    ("cormoran", 310, 138, False, 0),
    ("iguana-terrestre", 214, 184, False, -3),
    ("tortuga-andando", 434, 172, False, -2),
    ("gavilan", 422, 116, False, 46),
    ("lobo-marino", 604, 164, True, -3),
    ("piquero", 518, 134, False, -5),
    ("iguana-marina", 742, 132, False, -4),
    ("zayapa", 640, 58, False, -9),
]
FILA = [("flamenco", 122), ("iguana-terrestre", 206), ("cormoran", 300), ("gavilan", 390), ("tortuga-andando", 458), ("piquero", 530),
        ("lobo-marino", 598), ("zayapa", 644), ("garza", 696), ("iguana-marina", 762)]      # x del rótulo: bajo su animal
SUELO = 436


def perfiles():
    """Altura máxima de cada latitud, vista desde el oeste: Isabela detrás y Fernandina delante (Copernicus GLO-30)."""
    import tifffile
    d = GEO_DEM
    t = {(a, o): tifffile.imread(f"{d}/Copernicus_DSM_COG_10_{a}_00_W{o}_00_DEM.tif") for a in ("N00", "S01", "S02") for o in ("092",)}
    col = np.vstack([t[(a, "092")] for a in ("N00", "S01", "S02")])          # 1° N a 2° S, 92° a 91° O
    e91 = np.vstack([tifffile.imread(f"{d}/Copernicus_DSM_COG_10_{a}_00_W091_00_DEM.tif") for a in ("N00", "S01", "S02")])
    isa = np.maximum(np.where(np.arange(3600) > 1410, col, 0).max(1), e91[:, :760].max(1))     # al este de 91,61° O
    fer = col[:, 800:2180].copy()
    fer[:int(1.22 * 3600)] = 0; fer[int(1.52 * 3600):] = 0
    lon = np.arange(800, 2180) / 3600 - 92
    fer = np.where(lon[None] < -91.385, fer, 0).max(1)
    return isa[2900:7700], fer[4350:5500]


def v3(ppp):
    L = Lamina(841, 594, ppp)
    e = L.e
    izq, der = 40, 801
    a = np.linspace(0, 2 * np.pi, 400)                       # un sol de papel, sin más
    sol = np.zeros((L.h, L.w), np.uint8)
    cv2.circle(sol, (round(330 * e * 16), round(206 * e * 16)), round(98 * e * 16), 255, -1, cv2.LINE_AA, 4)
    L.tinta(sol, COLOR["ocre"], .45)
    L.trazo(np.c_[330 + 98 * np.cos(a), 206 + 98 * np.sin(a)], .14, color=(90, 80, 70), f=.8, cerrado=True)
    for alto, color, f, (a, b) in zip(perfiles(), ("turquesa", "ocre"), (.42, .50), ((izq, der), (330, der))):
        z = cv2.GaussianBlur(alto.astype(np.float32)[None], (9, 1), 2)[0]
        x = np.linspace(a, b, len(z))
        pts = np.c_[np.r_[a, x, b], np.r_[SUELO, SUELO - z * .078, SUELO]]
        y0 = round((SUELO - 260) * e)
        m = np.zeros((round(SUELO * e) - y0, L.w), np.uint8)
        cv2.fillPoly(m, [np.round((pts * e - [0, y0]) * 16).astype(np.int32)], 255, cv2.LINE_AA, 4)
        s1 = cv2.GaussianBlur(cv2.warpAffine(m, np.float32([[1, 0, .8 * e], [0, 1, -.2 * e]]), (m.shape[1], m.shape[0])), (0, 0), 1.2 * e)
        L.tinta(cv2.subtract(s1, m), (120, 104, 88), .35, (0, y0))
        L.tinta(m, COLOR[color], f, (0, y0))
        L.trazo(pts[1:-1], .14, color=(90, 80, 70), f=.8)
    L.trazo([(izq, SUELO), (der, SUELO)], .35)
    for n, x, w, esp, sube in V3:
        fo = Image.open(f"{T}/planchas/{n}_forma.png")
        L.pega(n, x, SUELO - sube - w * fo.height / fo.width / 2, w, 0, esp, sombra=1.1)
    for n, x in FILA:
        rotulo(L, n, x, SUELO + 19)
    titulo(L, 420.5, 514, 1.05, None)
    pie(L, 40, 801, 566, 1, PIE["v3"])
    return L


GEO_DEM = isla.GEO + "/descargas/dem"
PIE = {
    "v1": ["Islas Isabela y Fernandina, hechas de fauna. Grabados y litografías de 1791 a 1902, en dominio público: Mützel, Specht, Kuhnert, Gould,",
           "Steindachner, Terrier y Keulemans, entre otros. Costa: © colaboradores de OpenStreetMap (ODbL)."],
    "v2": ["Carta núm. 1798 de la Oficina Hidrográfica de EE. UU., edición de 1908 (Stanford University Libraries, dominio público). No sirve para navegar.",
           "Grabados y litografías de 1841 a 1902, en dominio público: Mützel, Specht, Kuhnert, Gould, Terrier y Keulemans, entre otros."],
    "v3": ["Grabados y litografías de 1791 a 1902, en dominio público: Mützel, Kuhnert, Gould, Terrier y Keulemans, entre otros. Al fondo, Isabela y Fernandina vistas desde el oeste,",
           "con la altura exagerada: Copernicus DEM GLO-30, © DLR e.V. 2010-2014 y © Airbus Defence and Space GmbH 2014-2018, provisto por la UE y la ESA."]}

if __name__ == "__main__":
    L = globals()[sys.argv[1]](float(sys.argv[2]))
    L.guarda(sys.argv[3])
    print(L.w, L.h, {k: round(v) for k, v in sorted(L.ppp_fig.items(), key=lambda q: q[1])})
