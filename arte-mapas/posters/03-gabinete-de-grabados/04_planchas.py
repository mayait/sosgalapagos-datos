# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: ver LICENSE y NOTICE en la raíz del repositorio.
"""De cada escaneo saca tres planchas, como en una estampa a varias tintas:
   - tinta:   la línea del grabado, en blanco y negro puro a 3x (umbral sobre ampliación cúbica suavizada);
              así el papel amarillento del escaneo desaparece y el borde queda limpio a cualquier aumento.
   - forma:   la silueta de recorte, suavizada.
   - zonas:   dónde va cada tinta plana de color (color.json), con el borde un poco corrido y tembloroso.
Las litografías (lápiz graso) usan un umbral local para conservar su grano."""
import sys, json, os
import numpy as np, cv2
from PIL import Image
from scipy import ndimage as ndi
Image.MAX_IMAGE_PIXELS = None
AQUI = os.path.dirname(os.path.abspath(__file__))
T = os.environ.get("GABINETE", os.path.expanduser("~/.cache/gabinete"))
F, C = json.load(open(AQUI + "/figuras.json")), json.load(open(AQUI + "/color.json"))
GIRO = {"piquero": -1}         # cuartos de vuelta (la izquierda es positiva) (la lámina original va de costado)
K = 3
os.makedirs(T + "/planchas", exist_ok=True)


def ruido(forma, s, semilla):
    r = np.random.default_rng(semilla).standard_normal((forma[0] // 8 + 2, forma[1] // 8 + 2)).astype(np.float32)
    r = cv2.GaussianBlur(r, (0, 0), s / 8)
    return cv2.resize(r / r.std(), (forma[1], forma[0]), interpolation=cv2.INTER_CUBIC)


for n in sys.argv[1:] or list(F):
    c = C[n]
    b = json.load(open(f"{T}/mascaras/{n}.json"))
    m = np.asarray(Image.open(f"{T}/mascaras/{n}.png")).astype(np.float32) / 255
    a = np.asarray(Image.open(f"{T}/fuentes/{F[n]['src']}").convert("RGB").crop(b)).astype(np.float32)
    h, w = m.shape
    g = a @ np.float32([.35, .5, .15])
    p = cv2.resize(g, None, fx=.125, fy=.125, interpolation=cv2.INTER_AREA)
    p = cv2.GaussianBlur(cv2.dilate(p, np.ones((31, 31))), (0, 0), 10)
    g = np.clip(g / cv2.resize(p, (w, h)), 0, 1.15)
    if c.get("juntas"):                      # juntas del taco de madera: líneas blancas horizontales de lado a lado
        an = 160
        for x in range(0, w, an):
            M = m[:, x:x + an] > .5
            k = M.sum(1)
            fila = np.where(k > 40, (g[:, x:x + an] * M).sum(1) / np.maximum(k, 1), np.nan)
            med = ndi.generic_filter(fila, np.nanmedian, 23, mode="nearest")
            alto = ndi.binary_dilation(np.nan_to_num(fila - med) > .13, iterations=2)
            lab, k = ndi.label(alto)
            for y0, y1 in ((o[0].start, o[0].stop) for o in ndi.find_objects(lab)):
                if y1 - y0 < 16 and y0 > 4 and y1 < h - 4:
                    q = np.linspace(0, 1, y1 - y0)[:, None]
                    g[y0:y1, x:x + an] = np.minimum(g[y0:y1, x:x + an], g[y0 - 1, x:x + an] * (1 - q) + g[y1, x:x + an] * q)
    if F[n].get("metodo") == "tinta":
        g = g / np.percentile(g, 90)
    G = cv2.resize(g, (w * K, h * K), interpolation=cv2.INTER_CUBIC)
    G = cv2.GaussianBlur(G, (0, 0), 1.25)
    if c.get("tipo") == "lito":
        M = cv2.resize(m, (w * K, h * K), interpolation=cv2.INTER_LINEAR)
        den = cv2.GaussianBlur(cv2.resize(M, None, fx=.25, fy=.25), (0, 0), 11) + 1e-3
        mu = cv2.GaussianBlur(cv2.resize(G * M, None, fx=.25, fy=.25), (0, 0), 11) / den
        mu = cv2.resize(mu, (w * K, h * K))
        t = G < np.minimum(mu * c.get("local", .955), .88)
        t |= G < c.get("contraste", .6) * mu
        t = cv2.morphologyEx(t.astype(np.uint8), cv2.MORPH_OPEN, np.ones((2, 2), np.uint8)) > 0
    else:
        t = G < c.get("umbral", .54)
    # fuera motas: componentes de tinta diminutos
    nl, lab, st, _ = cv2.connectedComponentsWithStats(t.astype(np.uint8), connectivity=8)
    t = (st[:, 4] >= (45 if c.get("tipo") == "lito" else 25))[lab] & t
    forma = cv2.GaussianBlur(cv2.resize(m, (w * K, h * K), interpolation=cv2.INTER_CUBIC), (0, 0), 5) > .5
    # zonas de color a 1x
    Z = np.zeros((h, w, 2), np.uint8)        # [índice de tinta, fuerza]
    nom = ["papel", "coral", "turquesa", "ocre", "azul", "musgo"]
    sem = sum(map(ord, n))
    dx, dy = ruido((h, w), 60, sem) * 7, ruido((h, w), 60, sem + 1) * 7
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    dentro = cv2.GaussianBlur(m, (0, 0), 5) > .72          # no llega del todo al borde
    if "base" in c:
        Z[dentro] = (nom.index(c["base"][0]), int(c["base"][1] * 200))
    for tinta, f, pol in c["zonas"]:
        z = np.zeros((h, w), np.uint8)
        cv2.fillPoly(z, [np.array(pol, int) - b[:2]], 255)
        z = cv2.GaussianBlur(z, (0, 0), 14)
        z = cv2.remap(z, xx + dx, yy + dy, cv2.INTER_LINEAR) > 127
        Z[z & dentro] = (nom.index(tinta), int(f * 200))
    q = GIRO.get(n, 0)
    sal = [t, forma, Z]
    if q:
        sal = [np.rot90(v, q) for v in sal]
    # recorte ajustado a la forma
    ys, xs = np.where(cv2.resize(sal[1].astype(np.uint8), (sal[2].shape[1], sal[2].shape[0]), interpolation=0))
    x0, x1, y0, y1 = max(xs.min() - 12, 0), xs.max() + 12, max(ys.min() - 12, 0), ys.max() + 12
    t, fo, Z = sal[0][y0 * K:y1 * K, x0 * K:x1 * K], sal[1][y0 * K:y1 * K, x0 * K:x1 * K], sal[2][y0:y1, x0:x1]
    Image.fromarray(t & fo).save(f"{T}/planchas/{n}_tinta.png", optimize=False)
    Image.fromarray(fo).save(f"{T}/planchas/{n}_forma.png")
    Image.fromarray(np.dstack([Z, Z[..., :1] * 0])).save(f"{T}/planchas/{n}_zonas.png")
    print(n, Z.shape[1], "x", Z.shape[0], f"tinta {t[fo].mean():.2f}", flush=True)
