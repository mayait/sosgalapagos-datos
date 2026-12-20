# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Hoja antigua con relieve · paso 4: la carta de FitzRoy a tamaño grande (1000 × 1333 mm a 300 ppp).

Junta la piel reconstruida (paso 0, piel.npy) con la luz de Blender renderizada por teselas
(paso 2 con "tesela") y monta la lámina: fondo claro, sombra de la hoja, emblema y una línea de
crédito. Todo se hace por franjas para no pasar de unos pocos GB de memoria.

Uso:
  geodatos/.venv/bin/python -I laminas/hoja-antigua-relieve/04_fitzroy_grande.py --recortes DIR   # tres recortes al 100 %
  geodatos/.venv/bin/python -I laminas/hoja-antigua-relieve/04_fitzroy_grande.py --salida DIR     # máster, serie A y recortes
"""
import argparse
import json
import os
import re

import numpy as np
from PIL import Image, ImageChops, ImageCms, ImageDraw, ImageFont
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(AQUI))
W = os.path.join(RAIZ, "geodatos", "descargas", "hoja-antigua")
D = os.path.join(W, "1841")
FUENTES = os.environ.get("FUENTES_DIR", os.path.join(W, "fuentes"))
EMBLEMA = os.environ.get("EMBLEMA_SVG", os.path.join(W, "emblema.svg"))

PPP = 300.0
FONDO = (234, 230, 221)
TINTA = (52, 44, 38)
TINTA2 = (112, 101, 90)
SOMBRA = np.array([0.32, 0.19, 0.11], np.float32)
TONO = (0.26, 0.86, 1.04)               # el achurado ya oscurece la tierra: curva suave
CIELO = 0.45
CREDITO = ("Carta n.º 1375 del Almirantazgo británico, levantada por el capitán Robert FitzRoy y los oficiales del "
           "H.M.S. Beagle en 1836, edición de 1841 · Escaneo: Royal Museums Greenwich en Wikimedia Commons, dominio "
           "público · Relieve: Copernicus DEM GLO-30 (ESA) · Carta histórica: no sirve para navegar")
SOMBRA_MAR = 0.6                        # densidad de la sombra arrojada sobre el mar: las sondas se leen debajo
# Rótulos y cotas escritos sobre la tierra (x0, y0, x1, y1 en px del escaneo): debajo de ellos la sombra se
# aclara hasta el medio tono para que se lean completos. La tinta no se toca.
ROTULOS_TIERRA = [
    (850, 4132, 958, 4172), (915, 4205, 1032, 4240),                       # Turtle Pt., Tagus Cove
    (1565, 4935, 1745, 5055),                                              # Perry Isthmus
    (500, 4383, 562, 4414), (738, 3693, 780, 3720), (552, 3738, 614, 3766), (1468, 4691, 1530, 4719),
    (740, 5700, 806, 5730), (1312, 5433, 1402, 5464),                      # cotas de Narborough y Albemarle
    (1985, 4195, 2160, 4242), (2302, 4181, 2348, 4207), (2490, 4226, 2538, 4252),   # Sugar-loaf y cotas de James
    (3724, 5478, 3780, 5509), (2850, 2834, 2894, 2863), (2280, 2302, 2327, 2333),   # Barrington, Bindloe, Abingdon
    (4945, 5572, 4978, 5591), (5023, 5590, 5056, 5607), (5095, 5535, 5128, 5553), (5312, 5287, 5343, 5306),
    (5489, 5275, 5523, 5292), (4937, 5695, 5058, 5723),                    # Chatham y Watering Pl.
    (2812, 6590, 2866, 6622), (2855, 6610, 2905, 6636), (3070, 6510, 3106, 6538),   # Charles
] + [(250 + 1.5 * x - 30, 4800 + 1.5 * y - 30, 250 + 1.5 * x + 30, 4800 + 1.5 * y + 30) for x, y in
     ((478, 400), (540, 368), (600, 340), (662, 320), (735, 300), (820, 290), (885, 290), (955, 292), (1035, 300),
      (1150, 322))]                                                        # las letras de «ALBEMARLE I.d»
# Centros de los recortes al 100 %, en px del escaneo.
RECORTES = {"volcan-isabela": (1320, 4050), "cartela-titulo": (2350, 900), "sondas-y-rotulos": (2950, 4250)}

LUT = np.arange(256) / 255.0
LUT = np.where(LUT <= 0.04045, LUT / 12.92, ((LUT + 0.055) / 1.055) ** 2.4).astype(np.float32)


def a_srgb(v):
    v = np.clip(v, 0, 1)
    return np.where(v <= 0.0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - 0.055) * 255.0


class Carta:
    """La carta con relieve, por recuadros de la imagen final."""

    def __init__(self):
        self.piel = np.load(os.path.join(D, "piel.npy"), mmap_mode="r")
        self.H, self.Wd = self.piel.shape[:2]
        self.aj = json.load(open(os.path.join(D, "ajuste.json")))
        self.esc = self.Wd / self.aj["escaneo_px"][0]
        self.tes = json.load(open(os.path.join(D, "teselas", "teselas.json")))
        assert (self.tes["ancho"], self.tes["alto"]) == (self.Wd, self.H), "las teselas no son del tamaño de la piel"
        self.alt = np.load(os.path.join(D, "alturas2.npz"))
        self.cache = {}
        # El papel plano y los percentiles de la curva salen del render de baja resolución (misma luz).
        sol = np.load(os.path.join(D, "luz_sol.npy")).astype(np.float32)
        cielo = np.load(os.path.join(D, "luz_cielo.npy")).astype(np.float32)
        self.plano = (float(np.median(sol)), float(np.median(cielo)))
        luz = (1 - CIELO) * sol / self.plano[0] + CIELO * cielo / self.plano[1]
        Ws, Hs = self.aj["escaneo_px"]
        z = np.zeros((Hs, Ws), np.float32)
        gruesa = np.load(os.path.join(D, "alturas.npz"))
        for k, (xa, ya, xb, yb) in enumerate(self.aj["parches"], start=1):
            z[ya:yb, xa:xb] = np.maximum(z[ya:yb, xa:xb], gruesa[f"z{k}"])
        jj = np.minimum(((np.arange(luz.shape[0]) + 0.5) * Hs / luz.shape[0]).astype(int), Hs - 1)
        ii = np.minimum(((np.arange(luz.shape[1]) + 0.5) * Ws / luz.shape[1]).astype(int), Ws - 1)
        z = z[jj][:, ii]
        rot = np.zeros((Hs, Ws), np.float32)
        for xa, ya, xb, yb in ROTULOS_TIERRA:
            rot[int(ya) - 8:int(yb) + 8, int(xa) - 8:int(xb) + 8] = 1
        self.rotulos = ndi.gaussian_filter(rot, 5)
        self.perc = np.percentile(luz[z > 0.5], [5, 50, 95])

    def luz(self, j0, j1, i0, i1):
        T = self.tes["tesela"]
        sol = np.full((j1 - j0, i1 - i0), self.plano[0], np.float32)
        cielo = np.full((j1 - j0, i1 - i0), self.plano[1], np.float32)
        for tj in range(j0 // T, (j1 - 1) // T + 1):
            for ti in range(i0 // T, (i1 - 1) // T + 1):
                if (tj, ti) not in self.cache:
                    f = os.path.join(D, "teselas", f"t_{tj:02d}_{ti:02d}.npz")
                    if len(self.cache) > 14:
                        self.cache.clear()
                    self.cache[tj, ti] = dict(np.load(f)) if os.path.exists(f) else None
                t = self.cache[tj, ti]
                if t is None:
                    continue
                a, b = max(j0, tj * T), min(j1, tj * T + t["sol"].shape[0])
                c, d = max(i0, ti * T), min(i1, ti * T + t["sol"].shape[1])
                sol[a - j0:b - j0, c - i0:d - i0] = t["sol"][a - tj * T:b - tj * T, c - ti * T:d - ti * T]
                cielo[a - j0:b - j0, c - i0:d - i0] = t["cielo"][a - tj * T:b - tj * T, c - ti * T:d - ti * T]
        return (1 - CIELO) * sol / self.plano[0] + CIELO * cielo / self.plano[1]

    def alturas(self, j0, j1, i0, i1):
        z = np.zeros((j1 - j0, i1 - i0), np.float32)
        e = self.esc
        for k, (xa, ya, xb, yb) in enumerate(self.aj["parches"], start=1):
            ja, jb = max(j0, int(ya * e)), min(j1, int(np.ceil(yb * e)))
            ia, ib = max(i0, int(xa * e)), min(i1, int(np.ceil(xb * e)))
            if jb <= ja or ib <= ia:
                continue
            yy, xx = np.mgrid[ja:jb, ia:ib].astype(np.float32)
            # px final → px del escaneo → celda de la rejilla fina (dos por px)
            v = ndi.map_coordinates(self.alt[f"z{k}"], [((yy + 0.5) / e - ya) * 2 - 0.5, ((xx + 0.5) / e - xa) * 2 - 0.5],
                                    order=1, cval=0)
            s = (slice(ja - j0, jb - j0), slice(ia - i0, ib - i0))
            z[s] = np.maximum(z[s], v)
        return z

    def region(self, j0, j1, i0, i1):
        """RGB (uint8) del recuadro [j0:j1, i0:i1] de la carta final."""
        m = 6
        ja, jb, ia, ib = max(0, j0 - m), min(self.H, j1 + m), max(0, i0 - m), min(self.Wd, i1 + m)
        luz = self.luz(ja, jb, ia, ib)
        tierra = self.alturas(ja, jb, ia, ib) > 0.5
        p5, p50, p95 = self.perc
        t_tierra = np.interp(luz, [0, p5, p50, p95, p95 + 2 * (p95 - p50)], [0.05, TONO[0], TONO[1], TONO[2], TONO[2] + 0.15])
        yy, xx = np.mgrid[ja:jb, ia:ib].astype(np.float32)
        w = ndi.map_coordinates(self.rotulos, [(yy + 0.5) / self.esc - 0.5, (xx + 0.5) / self.esc - 0.5], order=1)
        t_tierra += 0.85 * w * (np.maximum(t_tierra, TONO[1]) - t_tierra)
        # En el mar el papel al sol se queda como está; la sombra arrojada baja, pero no tanto que tape una sonda.
        t_mar = 1 - SOMBRA_MAR * (1 - np.minimum(luz / 0.99, 1.0) ** 2.3)
        peso = ndi.gaussian_filter(tierra.astype(np.float32), 1.3)
        tono = (peso * t_tierra + (1 - peso) * t_mar)[j0 - ja:j1 - ja, i0 - ia:i1 - ia]
        piel = LUT[self.piel[j0:j1, i0:i1]]
        out = np.empty(piel.shape, np.uint8)
        for c in range(3):
            out[..., c] = np.clip(a_srgb(piel[..., c] * (SOMBRA[c] + (1 - SOMBRA[c]) * tono)) + 0.5, 0, 255)
        return out


def emblema_poligonos():
    """El emblema (un solo trazado M/L/Z, par-impar) como lista de polígonos en una caja de 0 a 1."""
    svg = open(EMBLEMA, encoding="utf-8").read()
    vb = [float(v) for v in re.search(r'viewBox="([^"]+)"', svg).group(1).split()]
    d = re.search(r'<path[^>]*\sd="([^"]+)"', svg).group(1)
    pols, act = [], []
    fichas = re.findall(r"[MLZz]|-?\d*\.?\d+(?:e-?\d+)?", d)
    i = 0
    while i < len(fichas):
        f = fichas[i]
        if f in "MLZz":
            if f in "MZz" and len(act) > 2:
                pols.append(act)
            if f in "MZz":
                act = []
            i += 1
            continue
        act.append(((float(f) - vb[0]) / vb[2], (float(fichas[i + 1]) - vb[1]) / vb[3]))
        i += 2
    if len(act) > 2:
        pols.append(act)
    return pols


def emblema_mascara(px):
    s = 4
    m = Image.new("1", (px * s, px * s), 0)
    for pol in emblema_poligonos():
        capa = Image.new("1", m.size, 0)
        ImageDraw.Draw(capa).polygon([(x * px * s, y * px * s) for x, y in pol], fill=1)
        m = ImageChops.logical_xor(m, capa)
    return m.convert("L").resize((px, px), Image.LANCZOS)


def fuente(nombre, px):
    return ImageFont.truetype(os.path.join(FUENTES, nombre), max(1, round(px)))


def texto_png(d, xy, s, f, color, interletra=0.0, ancla="l"):
    anchos = [d.textlength(ch, font=f) for ch in s]
    total = sum(anchos) + interletra * (len(s) - 1)
    x, y = xy
    if ancla == "r":
        x -= total
    for ch, w in zip(s, anchos):
        d.text((x, y), ch, font=f, fill=color, anchor="ls")
        x += w + interletra


# Láminas que se montan desde la misma carta: (nombre, ancho, alto, margen lateral, parte del sobrante que va arriba).
MAESTRA = ("1000x1333mm", 1000.0, 1333.3, 40.0, 0.40)
# En A3 las sondas quedarían de menos de 1 mm de alto: no se entrega (se puede pedir con --solo A3).
SERIE_A = [("A0", 841.0, 1189.0), ("A1", 594.0, 841.0), ("A2", 420.0, 594.0), ("A3", 297.0, 420.0)]
POR_DEFECTO = ("1000x1333mm", "A0", "A1", "A2")
PT = 25.4 / 72                          # un punto tipográfico, en mm
F_CRED = "CormorantGaramond-Regular.ttf"


def partir(texto, ancho_mm, cuerpo_mm):
    """Parte el crédito en líneas que quepan (mide con la misma fuente, a 100 px por mm)."""
    f = fuente(F_CRED, cuerpo_mm * 100)
    lineas, act = [], ""
    for pal in texto.split(" "):
        cand = (act + " " + pal).strip()
        if act and f.getlength(cand) / 100 > ancho_mm:
            lineas.append(act)
            act = pal
        else:
            act = cand
    return lineas + [act]


def montar(carta_img, nombre, LW, LH, lado, arriba, salida, base):
    """Monta la carta en una lámina de LW × LH mm a 300 ppp: fondo, sombra de la hoja, crédito y emblema."""
    k = PPP / 25.4
    Wp, Hp = round(LW * k), round(LH * k)
    cw = Wp - 2 * round(lado * k)
    ch = round(cw * carta_img.height / carta_img.width)
    cx, cy = (Wp - cw) // 2, round((Hp - ch) * arriba)
    esc = LW / MAESTRA[1]

    # Fondo con la sombra de la hoja (cae al sureste, como la de las islas), calculada en pequeño.
    r = 8
    s = np.zeros((Hp // r + 1, Wp // r + 1), np.float32)
    d = 2.4 * esc * k / r
    s[round(cy / r + d):round((cy + ch) / r + d), round(cx / r + d):round((cx + cw) / r + d)] = 1
    s = ndi.gaussian_filter(s, 2.6 * esc * k / r)
    lam = np.empty((Hp, Wp, 3), np.uint8)
    claro = np.array(FONDO, np.float32)
    oscuro = claro * (SOMBRA + (1 - SOMBRA) * 0.55)
    for j in range(0, Hp, 1024):
        n = min(1024, Hp - j)
        yy, xx = np.mgrid[j:j + n, 0:Wp].astype(np.float32)
        sj = ndi.map_coordinates(s, [yy / r, xx / r], order=1, mode="nearest")[..., None]
        lam[j:j + n] = np.clip(claro * (1 - sj) + oscuro * sj + 0.5, 0, 255)
    lam = Image.fromarray(lam)
    lam.paste(carta_img if carta_img.size == (cw, ch) else carta_img.resize((cw, ch), Image.LANCZOS), (cx, cy))

    # Pie: el crédito a la izquierda (nunca por debajo de 5 pt) y el emblema a la derecha, centrados en el margen.
    izq, der = cx / k, (cx + cw) / k
    abajo = (Hp - cy - ch) / k
    emb_mm = max(20.0 * esc, 9.0)
    centro = (cy + ch) / k + abajo * 0.52
    cuerpo = max(3.7 * esc, 5.0 * PT)
    lineas = partir(CREDITO, der - izq - emb_mm - 8 * esc, cuerpo)
    y0 = centro - (len(lineas) - 1) * cuerpo * 1.3 / 2 + cuerpo * 0.3
    textos = [(izq, y0 + i * cuerpo * 1.3, li, F_CRED, cuerpo, TINTA2, 0.016 * cuerpo, "l") for i, li in enumerate(lineas)]
    emb_x, emb_y = der - emb_mm, centro - emb_mm / 2
    hay_emblema = os.path.exists(EMBLEMA)

    # El pie se dibuja en la imagen: las láminas se entregan en TIFF sin pérdida (RGB de 8 bits, Deflate,
    # perfil sRGB incrustado y la resolución escrita, para que abran a su tamaño en milímetros).
    dib = ImageDraw.Draw(lam)
    for x, y, s_, fu, cu, color, inter, ancla in textos:
        texto_png(dib, (x * k, y * k), s_, fuente(fu, cu * k), color, inter * k, ancla)
    if hay_emblema:
        px = round(emb_mm * k)
        lam.paste(Image.new("RGB", (px, px), TINTA), (round(emb_x * k), round(emb_y * k)), emblema_mascara(px))
    tif = os.path.join(salida, f"{base}_{nombre}_300ppp.tif")
    lam.save(tif, compression="tiff_adobe_deflate", dpi=(PPP, PPP),
             icc_profile=ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes())
    print(f"listo: {tif}  {lam.size} px; {LW:.0f} × {LH:.0f} mm; carta de {cw / k:.0f} mm de ancho; "
          f"crédito a {cuerpo / PT:.1f} pt en {len(lineas)} línea(s)")
    lam.resize((round(2000 * Wp / Hp), 2000), Image.LANCZOS).save(
        os.path.join(salida, f"{base}_{nombre}_vista-2000px.jpg"), quality=92)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--salida", default=os.path.join(W, "salida"))
    ap.add_argument("--recortes", default=None, help="solo saca los tres recortes al 100 %% en esta carpeta")
    ap.add_argument("--prefijo", default="")
    ap.add_argument("--base", default="fitzroy-1841-relieve")
    ap.add_argument("--solo", default=None, help="solo estas láminas, separadas por comas (1000x1333mm, A0, A1…)")
    a = ap.parse_args()
    carta = Carta()
    cw, ch = carta.Wd, carta.H
    print(f"carta {cw} × {ch} px; percentiles de luz {carta.perc.round(3)}")

    def recortes(carpeta, prefijo):
        os.makedirs(carpeta, exist_ok=True)
        for nombre, (x, y) in RECORTES.items():
            i0, j0 = int(x * carta.esc) - 900, int(y * carta.esc) - 600
            f = os.path.join(carpeta, f"{prefijo}{nombre}.png")
            Image.fromarray(carta.region(j0, j0 + 1200, i0, i0 + 1800)).save(f, dpi=(PPP, PPP))
            print("recorte:", f)

    if a.recortes:
        recortes(a.recortes, a.prefijo)
        return
    os.makedirs(a.salida, exist_ok=True)
    entera = np.empty((ch, cw, 3), np.uint8)
    for j in range(0, ch, 1024):
        n = min(1024, ch - j)
        entera[j:j + n] = carta.region(j, j + n, 0, cw)
        print(f"  carta {j + n}/{ch}", flush=True)
    carta.cache.clear()
    entera = Image.fromarray(entera)
    quiero = a.solo.split(",") if a.solo else POR_DEFECTO
    laminas = [MAESTRA] + [(n, w, h, round(0.033 * w, 1), 0.40) for n, w, h in SERIE_A]
    for nombre, LW, LH, lado, arriba in laminas:
        if nombre in quiero:
            montar(entera, nombre, LW, LH, lado, arriba, a.salida, a.base)
    recortes(a.salida, a.base + "_recorte-100_")


if __name__ == "__main__":
    main()
