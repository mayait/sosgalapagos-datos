# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Carta de 1953, luz física · paso 3: papel, tinta y luz.

La imagen final es albedo × luz, en luz lineal, como una fotografía:
  papel   el del propio escaneo (color, manchas y pliegue, estimado por debajo de la tinta),
          llevado a un crema de tono medio para que la ladera al sol pueda brillar más que él;
  tinta   la del escaneo, separada del papel, sin umbral; se le quita el desajuste de color
          del escáner (bordes azules y rojos) y se respeta la morada de los faros;
  tierra  el ocre litográfico de 1953, más cargado y con grano de piedra;
  fibra   microrrelieve generado por código (semilla fija) que recibe el MISMO sol: rasante
          en la ladera se nota, en la sombra desaparece;
  luz     los dos pases de Blender (paso 2): ventana cálida + cielo.

Uso:
  python -I 03_componer.py trabajo lamina            imprime el trabajo de Blender de esa página
  python -I 03_componer.py recorte santa-cruz --salida X.png
  python -I 03_componer.py lamina --salida X.png     (o encuadre)
"""
import argparse
import io
import json
import os
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(AQUI)))
D = os.environ.get("DATOS_1953", os.path.join(RAIZ, "geodatos", "descargas", "carta-1953"))
EMBLEMA = os.environ.get("EMBLEMA_SVG", os.path.join(D, "emblema.svg"))
P = {
    "crema": (243, 228, 203),                               # papel al sol, sRGB
    "manchas": 0.6,                                        # cuánto se conserva del envejecido del escaneo
    "tinta_tierra": (0.90, 0.845, 0.76), "carga": 1.0,       # segunda tinta ocre sobre el ocre original
    "sol": 0.66, "cielo": 0.34,
    "color_sol": (1.04, 1.00, 0.92), "color_cielo": (1.0, 1.0, 1.02),
    "fibra": 0.08, "fibra_albedo": 0.018, "grano": 0.16,
    "mar": 0.75,                                            # exponente de la sombra sobre el mar (1 = física)
    "relleno": [(2275, 5838, 80, 1.1)],                    # x, y, radio (px del escaneo) y fuerza: caldera de Fernandina
    "contraste": 1.4, "suelo": 0.16,
}


def lin(v):
    v = np.asarray(v, np.float32) / 255
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4).astype(np.float32)


def srgb(v):
    v = np.clip(v, 0, 1)
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - 0.055) * 255


def gauss(a, s):
    return ndi.gaussian_filter(a, (s, s) + (0,) * (a.ndim - 2), mode="nearest")


def suave(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Carta:
    """Escaneo + papel estimado + máscara de tierra, muestreables en cualquier caja y escala."""

    def __init__(self):
        self.aj = json.load(open(os.path.join(D, "ajuste.json")))
        self.alt = np.load(os.path.join(D, "alturas_finas.npz"))
        self.esc = Image.open(os.path.join(D, "carta1375_1953.jpg")).convert("RGB")
        self._g = {}
        cache = os.path.join(D, "papel8.npz")
        if not os.path.exists(cache):
            self._papel(cache)
        c = np.load(cache)
        self.papel, self.ocre = c["papel"], c["ocre"]

    def _papel(self, cache):
        """Color del papel y del ocre a 1/8, rellenando por debajo de la tinta con lo vecino."""
        w, h = 9400 // 8, self.esc.height // 8
        # percentil alto de cada bloque: el papel entre los trazos
        a = np.asarray(self.esc.crop((0, 0, w * 8, h * 8)))
        b = np.empty((h, w, 3), np.float32)
        for i in range(0, h, 64):
            t = a[i * 8:(i + 64) * 8].reshape(-1, 8, w, 8, 3).transpose(0, 2, 1, 3, 4).reshape(-1, w, 64, 3)
            b[i:i + 64] = np.percentile(t, 70, axis=2)
        b = ndi.percentile_filter(b, 60, size=(5, 5, 1))
        m = self.mascara((0, 0, w * 8, h * 8), 1 / 8)
        # fuera los trazos gruesos, los marcos y la tinta morada
        clara = (b.mean(2) > 150) & (np.minimum(b[..., 0], b[..., 2]) - b[..., 1] < 12)
        sal = []
        for zona in (ndi.binary_dilation(m > 0.05, iterations=2), ndi.binary_dilation(m < 0.95, iterations=2)):
            peso = (clara & ~zona).astype(np.float32)
            num, den = np.zeros_like(b), np.zeros((h, w), np.float32)
            for s, k in ((2, 1.0), (8, 1e-2), (30, 1e-4), (120, 1e-7)):   # de lo fino a lo ancho
                num += k * gauss(b * peso[..., None], s)
                den += k * gauss(peso, s)
            sal.append(num / np.maximum(den, 1e-20)[..., None])
        np.savez_compressed(cache, papel=sal[0].astype(np.float32), ocre=sal[1].astype(np.float32))

    def _coords(self, caja, e):
        x0, y0, x1, y1 = caja
        w, h = round((x1 - x0) * e), round((y1 - y0) * e)
        return w, h, x0 + (np.arange(w) + 0.5) / e - 0.5, y0 + (np.arange(h) + 0.5) / e - 0.5

    def capa(self, g, caja, e, paso):
        """Interpola una capa reducida «paso» veces en la caja pedida."""
        w, h, xs, ys = self._coords(caja, e)
        YY, XX = np.meshgrid((ys + 0.5) / paso - 0.5, (xs + 0.5) / paso - 0.5, indexing="ij")
        if g.ndim == 2:
            return ndi.map_coordinates(g, [YY, XX], order=1, mode="nearest")
        return np.stack([ndi.map_coordinates(g[..., c], [YY, XX], order=1, mode="nearest") for c in range(3)], -1)

    def mascara(self, caja, e, campo="m"):
        w, h, xs, ys = self._coords(caja, e)
        sal = np.zeros((h, w), np.float32)
        for k, (xa, ya, xb, yb) in enumerate(self.aj["parches"], start=1):
            if (k, campo, e) not in self._g:
                g = self.alt[f"{campo}{k}"].astype(np.float32) / (255 if campo == "m" else 1) if f"m{k}" in self.alt else None
                self._g[k, campo, e] = ndi.gaussian_filter(g, 0.5 / e) if g is not None and e < 1 else g
            g = self._g[k, campo, e]
            if g is None:
                continue
            i0, i1 = np.searchsorted(xs, [xa, xb])
            j0, j1 = np.searchsorted(ys, [ya, yb])
            if i1 <= i0 or j1 <= j0:
                continue
            YY, XX = np.meshgrid((ys[j0:j1] - ya) * 2 + 0.5, (xs[i0:i1] - xa) * 2 + 0.5, indexing="ij")
            sal[j0:j1, i0:i1] = np.maximum(sal[j0:j1, i0:i1], ndi.map_coordinates(g, [YY, XX], order=1))
        return sal

    def escaneo(self, caja, e):
        x0, y0, x1, y1 = caja
        w, h, _, _ = self._coords(caja, e)
        return np.asarray(self.esc.resize((w, h), Image.LANCZOS if e < 1 else Image.BICUBIC, box=caja))


_tesela = {}


def fibra(h, w, oy=0, ox=0, n=1536, k=1.0):
    """Hoja de papel a 300 ppp: (altura de la fibra, formación del pliego, grano de piedra), media 0 y σ 1."""
    if not _tesela:
        r = np.random.default_rng(1375)
        acc = np.zeros((n, n), np.float32)
        for _ in range(10):                                  # fibras curvas sueltas, en capas que se suman
            im = Image.new("L", (n * 2, n * 2), 0)
            d = ImageDraw.Draw(im)
            for _ in range(5200):
                x, y = r.uniform(0, n * 2, 2)
                th, cur, lar = r.normal(0.12, 0.75), r.normal(0, 0.18), r.uniform(5, 22)
                pts = [(x, y)]
                for _ in range(5):
                    th += cur
                    pts.append((pts[-1][0] + lar * np.cos(th), pts[-1][1] + lar * np.sin(th)))
                for dx in (-2 * n, 0, 2 * n):
                    if 0 <= x + dx < 2 * n or dx == 0 or abs(dx) and (min(p[0] for p in pts) + dx < 2 * n):
                        d.line([(a + dx, b) for a, b in pts], fill=int(r.uniform(90, 255)), width=int(r.integers(1, 4)))
            acc += np.asarray(im.resize((n, n), Image.BOX), np.float32)
        def ruido(*ss):
            s = sum(ndi.gaussian_filter(r.normal(size=(n, n)).astype(np.float32), q, mode="wrap") * q * k for q, k in ss)
            return (s - s.mean()) / s.std()
        acc = ndi.gaussian_filter(acc, 0.6, mode="wrap")
        acc -= ndi.gaussian_filter(acc, 14, mode="wrap")
        _tesela["f"] = 0.45 * acc / acc.std() + 0.9 * ruido((0.8, 1.0), (1.7, 0.8), (3.5, 0.5))
        _tesela["n"] = ruido((5, 0.6), (16, 1.0), (45, 1.0))
        g = ruido((0.75, 1.0), (1.6, 0.8))
        _tesela["g"] = g
    t = _tesela
    if k < 0.99:                                             # vista reducida: se promedia la fibra real
        n = round(n * k)
        t = {q: np.asarray(Image.fromarray(v).resize((n, n), Image.BOX)) for q, v in _tesela.items()}
    ii, jj = (np.arange(h) + oy) % n, (np.arange(w) + ox) % n
    return [t[q][np.ix_(ii, jj)] for q in "fng"]


def leer_luz(ruta):
    z = np.load(ruta)
    return z["sol"].astype(np.float32), z["cielo"].astype(np.float32), json.loads(str(z["parametros"]))


def limpiar(c, r, caja, e, borrar):
    """Quita lo que no es de la lámina: el texto de debajo del marco, el «35» a lápiz de la esquina
    (anotación de archivo, no impresa) y los rótulos de la graduación que el encuadre deja a medias."""
    _, _, xs, ys = c._coords(caja, e)
    fuera = ys[:, None] > 10823 - 0.0019 * (xs[None, :] - 340)
    fuera |= xs[None, :] > 9158 + 0.0027 * (ys[:, None] - 580)     # y lo que asoma de los planos de bahías
    r[fuera] = 1
    s = np.ix_((ys > 10690) & (ys < 10772), (xs > 9118) & (xs < 9188))
    if r[s].size:
        z = r[s]
        r[s] = z + (1 - z) * suave(z.mean(2, keepdims=True), 0.12, 0.30)
    for x0, y0, x1, y1 in borrar:
        r[np.ix_((ys > y0) & (ys < y1), (xs > x0) & (xs < x1))] = 1
    return r


def afilar(c, caja, e, base, lum):
    """Tinta con el borde limpio para ampliar el escaneo, como en la carta de FitzRoy.

    El escaneo se amplía al doble del tamaño final, la cobertura de tinta pasa por una curva suave
    centrada en el borde del trazo (así no engorda ni adelgaza) y se promedia 2 × 2. Solo actúa donde
    hay trazos: el papel, las manchas y el lápiz se quedan como están.
    """
    h, w = lum.shape[:2]
    im = lin(np.asarray(c.esc.resize((2 * w, 2 * h), Image.BICUBIC, box=caja)))
    a = 1 - (im / np.maximum(np.repeat(np.repeat(base, 2, 0), 2, 1), 0.02)).mean(2)
    pico = ndi.gaussian_filter(ndi.maximum_filter(a, 9), 2)  # densidad del trazo que hay al lado
    techo = np.clip(pico, 0.3, 0.94)
    nit = suave(a / techo, 0.26, 0.86) * techo
    peso = suave(pico, 0.25, 0.50)
    a = a + peso * (nit - a)
    return 1 - a.reshape(h, 2, w, 2).mean((1, 3))[..., None]


def albedo(c, caja, e, p, borrar=()):
    """Tinta, envejecido del papel, tinte ocre y máscara de tierra de una caja del escaneo."""
    img = lin(c.escaneo(caja, e))
    pap, ocr = lin(c.capa(c.papel, caja, e, 8)), lin(c.capa(c.ocre, caja, e, 8))
    m = c.mascara(caja, e)[..., None]
    base = pap * (1 - m) + ocr * m
    r = img / np.maximum(base, 0.02)                         # 1 = sin tinta
    lum = r.mean(2, keepdims=True)
    # Sin el desajuste de color del escáner: el color del trazo se promedia con su entorno y la
    # forma la da solo la luminancia. Las tintas de color (faros morados) se dejan como están.
    s = max(0.6, 3.0 * e)
    mor = suave(gauss(np.minimum(r[..., 0], r[..., 2]) - r[..., 1], 1.2 * e), 0.06, 0.16)[..., None]
    q = 1 - ndi.maximum_filter(mor, (5, 5, 1)) + 1e-3
    crom = gauss(r * q, s) / np.maximum(gauss(lum * q, s), 1e-5)
    if p.get("afilar"):
        lum = afilar(c, caja, e, base, lum)
    r = limpiar(c, (lum * crom) * (1 - mor) + r * mor, caja, e, borrar)
    return r, (pap / c.ref) ** p["manchas"], ocr / np.maximum(pap, 0.02), m


def montar(c, caja, e, p, piezas, borrar=(), origen=None):
    """Compone una página con trozos de la carta: [(caja en el escaneo, dx, dy, con su papel), ...].

    «origen» = (x, y de la página en el escaneo, columna, fila) cuando «caja» es solo un bloque de ella.
    """
    w, h, _, _ = c._coords(caja, e)
    ox, oy, ci, fi = origen or (caja[0], caja[1], 0, 0)
    r, viejo, ocre = (np.ones((h, w, 3), np.float32) for _ in range(3))
    m = np.zeros((h, w, 1), np.float32)
    for (x0, y0, x1, y1), dx, dy, con_papel in piezas:
        # la pieza se ajusta a píxeles enteros de la página
        I0, J0, I1, J1 = (round(v * e) for v in (x0 + dx - ox, y0 + dy - oy, x1 + dx - ox, y1 + dy - oy))
        i0, i1, j0, j1 = max(I0, ci), min(I1, ci + w), max(J0, fi), min(J1, fi + h)
        if i1 <= i0 or j1 <= j0:
            continue
        sx, sy = ox + i0 / e - dx, oy + j0 / e - dy
        pr, pv, po, pm = albedo(c, (sx, sy, sx + (i1 - i0) / e, sy + (j1 - j0) / e), e, p, borrar)
        s = np.s_[j0 - fi:j1 - fi, i0 - ci:i1 - ci]
        if con_papel:                                        # el envejecido se funde con el margen
            b = 260 * e
            i, j = np.arange(i0, i1), np.arange(j0, j1)
            fx = suave(np.minimum(i - I0, I1 - 1 - i) / b, 0, 1)
            fy = suave(np.minimum(j - J0, J1 - 1 - j) / b, 0, 1)
            viejo[s] = 1 + (pv - 1) * (fx[None, :] * fy[:, None])[..., None]
        r[s], ocre[s], m[s] = pr, po, pm
    return r, viejo, ocre, m


def componer(c, caja, e, luz, p, k=1.0, sin_sombra_mar=False, piezas=None, pie=None, borrar=(),
             origen=None):
    """k: px de salida por px de un A0 a 300 ppp (la fibra se ve siempre a su tamaño real)."""
    sol, cie, par = luz
    h, w = sol.shape[:2]
    partes = montar(c, caja, e, p, piezas, borrar, origen) if piezas else albedo(c, caja, e, p)
    r, viejo, ocre, m = (v[:h, :w] for v in partes)
    papel = lin(p["crema"]) * viejo
    if pie is not None:                                      # el pie es tinta sobre el mismo papel
        r = r * (1 - pie[:h, :w, None] * (1 - lin((62, 54, 50))))
    f, nub, g = fibra(h, w, *(origen[:1:-1] if origen else (int(caja[1] * e), int(caja[0] * e))), k=k)

    # --- albedo ---
    piedra = np.clip(1 + p["grano"] * g[..., None] + 0.05 * nub[..., None], 0.3, 1.6)     # la tinta agarra en el grano
    carga = m * p["carga"] * piedra
    tinta2 = np.array(p["tinta_tierra"], np.float32) ** carga
    alb = papel * (1 + m * (ocre - 1)) * tinta2 * r
    alb *= 1 + p["fibra_albedo"] * (0.6 * f + 0.5 * nub)[..., None]

    # --- luz: los dos pases y la fibra alumbrada por el mismo sol ---
    el = np.radians(par["sol_altura"])
    gy, gx = np.gradient(f * p["fibra"])
    micro = (gx + gy) * 0.7071 / np.tan(el)
    visible = np.clip(sol.mean(2) * 1.6, 0, 1)               # en la sombra arrojada la fibra no recibe sol
    sol = np.maximum(sol + (visible * micro)[..., None], 0)
    L = p["sol"] * sol * np.array(p["color_sol"], np.float32) + p["cielo"] * cie * np.array(p["color_cielo"], np.float32)
    blanco = p["sol"] * np.array(p["color_sol"]) + p["cielo"] * np.array(p["color_cielo"])
    L /= blanco.astype(np.float32)
    LL = np.maximum(L, 1e-3) ** p["contraste"]
    mar = np.maximum(L, 1e-3) ** p["mar"]
    if sin_sombra_mar:
        mar = np.maximum(mar, 0.97)
    L = LL * m + mar * (1 - m)
    for x, y, radio, fuerza in p["relleno"]:                 # sombras hondas que tapaban un rótulo
        _, _, xs, ys = c._coords(caja, e)
        d = np.hypot(xs[None, :w] - x, ys[:h, None] - y) / radio
        hondo = suave(gauss(L.mean(2), 3 * e), 0.85, 0.35)
        L = L * (1 + fuerza * suave(d, 1.5, 0.95) * hondo)[..., None]
    L = p["suelo"] + (1 - p["suelo"]) * L                    # luz de relleno: ninguna sombra se cierra
    v = alb * L
    # Hombro suave: la ladera al sol se acerca al blanco cálido sin quemarse.
    return np.where(v > 0.70, 0.70 + 0.26 * (1 - np.exp(-(v - 0.70) / 0.26)), v)


def guardar(v, ruta):
    r = np.random.default_rng(7)
    a = srgb(v) + r.uniform(-0.5, 0.5, v.shape)              # tramado: los degradados no hacen bandas
    Image.fromarray(np.clip(a + 0.5, 0, 255).astype(np.uint8)).save(ruta, dpi=(300, 300))


# Páginas A0 a 300 ppp. «caja» está en píxeles del escaneo, medidos en el trozo principal de la carta.
CREDITOS = [
    "Carta n.º 1375 del Almirantazgo británico, «Archipiélago de Colón (Galapagos Islands)», Londres, "
    "edición de 1953 con correcciones hasta 1979. Escaneo: Wikimedia Commons.",
    "Relieve hecho con Copernicus WorldDEM-30 © DLR e.V. 2010–2014 y © Airbus Defence and Space GmbH 2014–2018, provisto por COPERNICUS para la Unión Europea y la ESA;",
    "todos los derechos reservados. Alturas exageradas 6 veces. Carta histórica: no sirve para navegar.",
]
PAGINAS = {
    # La carta general completa, sin los planos de bahías.
    "lamina": {"px": (9933, 14043), "caja": (39, -322, 9490, 13040), "piezas": [((340, 372, 9188, 10830), 0, 0, True)],
               "emblema": (4765, 11480, 560), "textos": (4765, 11960, 86)},
    # Solo la zona de las islas, con la graduación, el título y el escudo de la propia carta acercados.
    "encuadre": {"px": (14043, 9933), "caja": (-260, 2070, 9771, 9165), "ventana": [340, 3050, 9170, 8600], "borrar": [(368, 3045, 461, 3085), (9072, 3045, 9138, 3085)],
                 # las tiras de graduación se corren lo que se inclinan los meridianos del papel
                 "piezas": [((340, 3050, 9188, 8600), 0, 0, True),
                            ((340, 372, 9188, 560), 7.3, 2490, False),
                            ((340, 10641, 9188, 10830), -5.3, -2041, False),
                            ((1205, 8572, 1232, 8600), 0, 26, False),       # el meridiano 92° llega al marco
                            ((6380, 985, 8740, 1590), 4755 - 7557, 1195, False),
                            ((7395, 530, 7740, 945), 2980 - 7567, 2480 - 738, False)],
                 "emblema": (6530, 2480, 430), "textos": (4755, 8910, 62)},
}


def pie_capas(pag, e):
    """Emblema de Art Galápagos y créditos: [(fila, columna, máscara de tinta de 0 a 1), ...]."""
    q = 4
    x0, y0 = pag["caja"][:2]
    cx, cy, lado = pag["emblema"]
    t = max(2, round(lado * e))
    png = subprocess.run(["rsvg-convert", "-w", str(t * q), "-h", str(t * q), EMBLEMA], check=True, capture_output=True).stdout
    sello = Image.open(io.BytesIO(png)).convert("RGBA")
    sello = Image.alpha_composite(Image.new("RGBA", sello.size, (255, 255, 255, 255)), sello).convert("L").resize((t, t), Image.BOX)
    capas = [(round((cy - y0) * e - t / 2), round((cx - x0) * e - t / 2), 1 - np.asarray(sello, np.float32) / 255)]
    tx, ty, cuerpo = pag["textos"]
    f = ImageFont.truetype(os.path.join(D, "fuentes", "CormorantGaramond-Medium.ttf"), round(cuerpo * e * q))
    for i, linea in enumerate(CREDITOS):
        w, h = int(f.getlength(linea) / q) + 8, int(cuerpo * e * 1.6) + 2
        im = Image.new("L", (w * q, h * q), 0)
        ImageDraw.Draw(im).text((w * q / 2, h * q * 0.7), linea, font=f, fill=235, anchor="ms")
        capas.append((round((ty - y0 + i * cuerpo * 1.3) * e - h * 0.7), round((tx - x0) * e - w / 2),
                      np.asarray(im.resize((w, h), Image.BOX), np.float32) / 255))
    return capas


def pie(pag, w, h, e):
    sal = np.zeros((h, w), np.float32)
    for j, i, t in pie_capas(pag, e):
        v = sal[j:j + t.shape[0], i:i + t.shape[1]]
        np.maximum(v, t, out=v)
    return sal


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("que", choices=["recorte", "lamina", "encuadre", "trabajo"])
    ap.add_argument("nombre", nargs="?", default="")
    ap.add_argument("--luz")
    ap.add_argument("--salida")
    ap.add_argument("--ancho", type=int, default=2000, help="ancho de la vista de página, en px")
    ap.add_argument("--param", default="{}")
    ap.add_argument("--sin-sombra-mar", action="store_true")
    a = ap.parse_args()
    if a.que == "trabajo":                                   # JSON del render de una página, para render.sh
        pag = PAGINAS[a.nombre]
        x0, _, x1, _ = pag["caja"]
        print(json.dumps({"nombre": a.nombre, "caja": pag["caja"], "escala": a.ancho / (x1 - x0), "paso": 3,
                          "ventana": pag.get("ventana")}))
        return
    p = {**P, **json.loads(a.param)}
    c = Carta()
    c.ref = np.median(lin(c.papel[60:1330, 60:1130]).reshape(-1, 3), 0)
    luz = leer_luz(a.luz or os.path.join(D, f"luz_{a.nombre or a.que}.npz"))
    caja, e, extra = luz[2]["caja"], luz[2]["escala"], {}
    if a.que != "recorte":
        pag = PAGINAS[a.que]
        h, w = luz[0].shape[:2]
        extra = {"k": w / pag["px"][0], "piezas": pag["piezas"], "pie": pie(pag, w, h, e), "borrar": pag.get("borrar", ())}
    guardar(componer(c, caja, e, luz, p, sin_sombra_mar=a.sin_sombra_mar, **extra), a.salida)


if __name__ == "__main__":
    main()
