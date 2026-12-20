# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Pósters de zonas de FitzRoy · paso 3: componer y exportar los cinco pósters «antiguo y moderno».

Cada póster es papel + pigmento + luz + tinta, calculado por franjas en luz lineal:
  · papel: el del escaneo, aclarado hacia un crema parejo, con grano y fibra;
  · pigmento: una tinta plana o aguada que multiplica el papel, con el moteado de una plancha;
  · luz: los dos pases de Blender de la zona (o, si aún no están, la luz de la hoja entera);
  · tinta: la del grabado de 1841, oscura sobre lo claro o en reserva (crema) sobre lo oscuro.

Uso:  … python -I posters.py v1 [v2 …] --salida DIR [--nombres actuales|britanicos] [--k 0.2]
      --nombres: el título grande con los nombres de hoy (por omisión) o con los británicos de la carta, y el otro en pequeño.
      --k: vista rápida a esa fracción.

El PDF lleva el mapa como imagen y, encima, los títulos y textos en vectorial (salvo lo que el mapa tapa, como el
nombre de v5, que va detrás de la isla y queda en la imagen). El TIFF y el JPEG llevan todo en la imagen.
"""
import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image, ImageChops, ImageCms, ImageDraw, ImageFont
from scipy import ndimage as ndi

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tinta as T  # noqa: E402

Image.MAX_IMAGE_PIXELS = None
TRABAJO = os.environ.get("TRABAJO", os.path.join(T.RAIZ, "geodatos", "descargas", "fitzroy-zonas"))
F = os.path.join(TRABAJO, "fuentes")
ZONAS = json.load(open(os.path.join(T.AQUI, "zonas.json"), encoding="utf-8"))
paso4 = T._modulo("paso4", "04_fitzroy_grande.py")
PPP = 300.0
CREMA = (240, 232, 214)
SEPIA = (38, 30, 25)
suave = T.paso0.suave


def lin(c):
    v = np.asarray(c, np.float32) / 255.0
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4).astype(np.float32)


def mezcla(a, b, t):
    return a + (b - a) * t[..., None]


def rampa(v, paradas):
    """Color (lineal) por interpolación de una lista de (valor, rgb)."""
    xs = [p[0] for p in paradas]
    cs = np.stack([lin(p[1]) for p in paradas])
    return np.stack([np.interp(v, xs, cs[:, c]) for c in range(3)], -1).astype(np.float32)


class Ruido:
    """Campos de ruido que se repiten sin costura: grano, fibra y moteado de plancha."""

    def __init__(self, k, semilla=1841, n=2048):
        r = np.random.default_rng(semilla)
        g = lambda *s: ndi.gaussian_filter(r.standard_normal((n, n)).astype(np.float32), [max(v * k, .01) for v in s], mode="wrap")
        u = lambda a: a / a.std()
        self.n = n
        self.grano = u(g(0.9, 0.9)) * 0.6 + u(g(1.2, 7)) * 0.4 + u(g(7, 1.2)) * 0.4 + u(g(5, 5)) * 0.5
        self.mota = u(g(14, 14)) * 0.35 + u(g(160, 160)) * 0.35 + u(g(3, 3)) * 0.5

    def __call__(self, cual, j0, j1, i0, i1):
        c = getattr(self, cual)
        return c[np.ix_(np.arange(j0, j1) % self.n, np.arange(i0, i1) % self.n)]


class Zona:
    """Una zona de la carta a `esc` px de salida por px del escaneo; `rec` es el recorte, en px del escaneo."""

    def __init__(self, nombre, rec, esc, borrar=(), quita=None, luz=None):
        self.nombre, self.rec, self.esc, self.luz = nombre, rec, esc, luz or nombre
        self.W, self.H = round((rec[2] - rec[0]) * esc), round((rec[3] - rec[1]) * esc)
        self.caja = ZONAS[nombre]["caja"]
        self.t = T.Tinta(rec)
        self.tierra = np.load(os.path.join(TRABAJO, f"tierra_{nombre}.npy")).astype(np.float32)
        if quita:                                    # islas vecinas que no salen en este póster
            x0, y0, x1, y1 = [2 * (v - self.caja[i % 2]) for i, v in enumerate(quita)]
            et, _ = ndi.label(self.tierra > .5)
            vecinas = [g for g, s in enumerate(ndi.find_objects(et), 1) if s[1].start >= x0 and s[0].start >= y0 and s[0].stop <= y1]
            self.tierra[ndi.binary_dilation(np.isin(et, vecinas), iterations=4)] = 0
        d = np.load(os.path.join(TRABAJO, f"zona_{nombre}.npz"))
        M = 260
        self.z = ndi.gaussian_filter(d["z"][M:-M, M:-M], 5)
        self.fondo = d["fondo"][M:-M, M:-M] if "fondo" in d else None
        yy, xx = np.mgrid[0:self.t.a.shape[0], 0:self.t.a.shape[1]].astype(np.float32)
        mar = self.lee(self.tierra, 2.0, yy + rec[1] - self.t.oy, xx + rec[0] - self.t.ox) < .5
        self.t.limpia(mar, ZONAS["borrar"] + list(borrar))
        self.dens = ndi.gaussian_filter(self.t.a, 6.0)
        # papel en blanco de las cimas: claros de más de unos 25 px, sin los pequeños de las laderas
        b = ndi.gaussian_filter(self.t.a, 3.0) < .12
        b = ndi.distance_transform_edt(b) >= 12
        b = ndi.distance_transform_edt(~b) < 12
        self.blanco = ndi.gaussian_filter(b.astype(np.float32), 5.0)
        self._luz(quita)
        h, w = self.z.shape
        rot = np.zeros((h, w), np.float32)
        for xa, ya, xb, yb in paso4.CAJAS["rotulos_tierra"]:
            xa, xb, ya, yb = xa - self.caja[0] - 6, xb - self.caja[0] + 6, ya - self.caja[1] - 6, yb - self.caja[1] + 6
            if xb > 0 and yb > 0 and xa < w and ya < h:
                rot[max(0, ya):yb, max(0, xa):xb] = 1
        self.rot = ndi.gaussian_filter(rot, 6)
        # distancia al mar y a la tierra (px del escaneo), para sombras de recorte y aguadas de orilla
        tt = self.tierra[::2, ::2] > 0.5
        self.d_mar = ndi.distance_transform_edt(~tt).astype(np.float32)

    def _luz(self, quita=None):
        f = os.path.join(TRABAJO, f"luz_{self.luz}.npz")
        if os.path.exists(f):
            d = np.load(f)
            sol, cielo, self.e_luz = d["sol"].astype(np.float32), d["cielo"].astype(np.float32), float(d["escala"])
        else:
            print("aviso: sin luz propia de", self.nombre, "; uso la de la hoja entera")
            dt = os.path.join(T.HOJA, "1841", "teselas_c")
            m = json.load(open(os.path.join(dt, "teselas.json")))
            e, TT = m["escala"], m["tesela"]
            x0, y0, x1, y1 = [round(v * e) for v in self.caja]
            sol = np.full((y1 - y0, x1 - x0), np.nan, np.float32)
            cielo = sol.copy()
            for tj in range(y0 // TT, y1 // TT + 1):
                for ti in range(x0 // TT, x1 // TT + 1):
                    g = os.path.join(dt, f"t_{tj:02d}_{ti:02d}.npz")
                    if not os.path.exists(g):
                        continue
                    q = np.load(g)
                    a, b = max(y0, tj * TT), min(y1, tj * TT + q["sol"].shape[0])
                    c, dd = max(x0, ti * TT), min(x1, ti * TT + q["sol"].shape[1])
                    if b > a and dd > c:
                        s1, s2 = (slice(a - y0, b - y0), slice(c - x0, dd - x0)), (slice(a - tj * TT, b - tj * TT), slice(c - ti * TT, dd - ti * TT))
                        sol[s1], cielo[s1] = q["sol"][s2], q["cielo"][s2]
            for a in (sol, cielo):
                a[np.isnan(a)] = np.nanmedian(a)
            self.e_luz = e
        mar = ndi.zoom(self.tierra[::2, ::2], np.array(sol.shape) / np.array(self.tierra[::2, ::2].shape), order=1)
        lejos = ndi.distance_transform_edt(mar < 0.5) > 40
        self.plano = (float(np.median(sol[lejos])), float(np.median(cielo[lejos])))
        self.sol, self.cielo = sol / self.plano[0], cielo / self.plano[1]
        # Los bordes de sombra dentro de la isla (paredes de caldera) salen rectos, como recortados: se abren
        # unos 6 px del escaneo. Por separado en tierra y mar, para que el canto de la costa siga limpio.
        s, tierra = 6.0 * self.e_luz, (mar > 0.5).astype(np.float32)
        dentro = ndi.gaussian_filter(self.sol * tierra, s) / np.maximum(ndi.gaussian_filter(tierra, s), 1e-3)
        self.sol = np.where(tierra > 0, dentro, self.sol)
        if quita:                                                  # sin isla no hay sombra de la isla
            y0, y1 = [int((quita[i] - self.caja[1]) * self.e_luz) for i in (1, 3)]
            i0 = int((quita[0] - self.caja[0]) * self.e_luz)
            q = np.zeros(self.sol.shape, np.float32)
            q[max(0, y0):y1, i0:] = 1
            q = np.where(mar > .5, 0, ndi.gaussian_filter(q, 3))
            self.sol, self.cielo = self.sol * (1 - q) + q, self.cielo * (1 - q) + q
        L = 0.6 * self.sol + 0.4 * self.cielo
        self.perc = np.percentile(L[mar > 0.9], [3, 25, 60, 97])

    def lee(self, m, e, ys, xs, orden=1):
        """Muestrea una matriz de la caja de la zona, de `e` celdas por px, en coordenadas del escaneo."""
        py, px = (ys - self.caja[1] + 0.5) * e - 0.5, (xs - self.caja[0] + 0.5) * e - 0.5
        j0, i0 = max(0, int(py.min()) - 12), max(0, int(px.min()) - 12)
        j1, i1 = int(py.max()) + 13, int(px.max()) + 13
        return ndi.map_coordinates(m[j0:j1, i0:i1].astype(np.float32), [py - j0, px - i0], order=orden, mode="nearest")

    def capas(self, j0, j1, i0, i1):
        """Todo lo que hace falta para pintar un recuadro de salida de la zona."""
        yy, xx = np.mgrid[j0:j1, i0:i1].astype(np.float32)
        ys, xs = (yy + .5) / self.esc - .5 + self.rec[1], (xx + .5) / self.esc - .5 + self.rec[0]
        c = {"xs": xs, "ys": ys}
        c["tinta"] = self.t.alfa(self.esc, j0, j1, i0, i1)
        c["tierra"] = self.lee(self.tierra, 2.0, ys, xs)
        c["sol"] = np.clip(self.lee(self.sol, self.e_luz, ys, xs, 3), 0, None)
        c["cielo"] = np.clip(self.lee(self.cielo, self.e_luz, ys, xs, 3), 0, None)
        c["z"] = self.lee(self.z, 1.0, ys, xs)
        c["rot"] = self.lee(self.rot, 1.0, ys, xs)
        c["d_mar"] = self.lee(self.d_mar, 1.0, ys, xs)
        if self.fondo is not None:
            c["prof"] = self.lee(self.fondo, 1.0, ys, xs)
        co = [ys - self.rec[1] + self.t.oy, xs - self.rec[0] + self.t.ox]
        c["dens"] = ndi.map_coordinates(self.dens, co, order=1, mode="nearest")
        # En las cimas que el grabador dejó en blanco no hay trazo que sostenga una sombra fuerte y parecería de
        # aerógrafo: ahí la sombra se queda en un velo. Las ondulaciones suaves del papel se conservan.
        blanco = ndi.map_coordinates(self.blanco, co, order=1, mode="nearest") * suave(c["z"], 350, 600)
        for n, velo in (("sol", .18), ("cielo", .09)):
            d = np.maximum(1 - c[n], 0)
            c[n] = c[n] + blanco * (d - velo * (1 - np.exp(-d / velo)))
        c["papel"] = np.stack([ndi.map_coordinates(self.t.papel[..., q], co, order=1, mode="nearest") for q in range(3)], -1)
        return c

    def tono(self, c, fondo, medio, alto, suelo=0.42):
        """Multiplicador de luz de la tierra: curva por percentiles, frenada donde la tinta ya es densa o hay rótulo."""
        L = 0.6 * c["sol"] + 0.4 * c["cielo"]
        a, b, m, z = self.perc
        t = np.interp(L, [0, a, b, m, z, z + (z - m)], [fondo * .6, fondo, (fondo + medio) * .56, medio, alto, alto * 1.06]).astype(np.float32)
        t = np.maximum(t, np.minimum(suelo / np.maximum(1 - c["dens"], .05), medio))
        return t + .85 * c["rot"] * (np.maximum(t, .97) - t)


def sombra_mar(c, fuerza):
    """Sombra arrojada sobre el mar: la del render, aclarada; 1 = papel al sol."""
    L = .6 * np.minimum(c["sol"], 1) + .4 * np.minimum(c["cielo"], 1)
    return 1 - fuerza * (1 - L)


def con_luz(base, tono, sombra):
    """Multiplica por la luz; la sombra va al color `sombra` (proporción por canal) y no a negro."""
    s = np.asarray(sombra, np.float32)
    return base * (s + (1 - s) * tono[..., None])


def papel(c, r, j0, j1, i0, i1, viejo=0.35, crema=CREMA):
    """Papel crema con parte del color y las manchas del papel de 1841, más el grano. j, i: px de la lámina."""
    n, m = j1 - j0, i1 - i0
    p = np.broadcast_to(lin(crema), (n, m, 3))
    if c is not None and viejo:
        p = p * (1 - viejo) + lin(c["papel"]) * 1.08 * viejo
    return p * (1 + .016 * r("grano", j0, j1, i0, i1))[..., None]


def reserva(t):
    """La tinta del mar dejada en papel: borde firme, sin el velo tenue que en claro sobre oscuro se ve como un halo."""
    return np.clip((t - .22) / .50, 0, 1)


def entinta(out, c, color, tono=None, fuerza=1.0):
    a = c["tinta"] * fuerza
    col = np.broadcast_to(lin(color), out.shape) if not isinstance(color, np.ndarray) else color
    if tono is not None:
        col = col * (.55 + .45 * np.minimum(tono, 1.1))[..., None]
    return out * (1 - a)[..., None] + col * a[..., None]


# ---------- la lámina ----------

def fuente(nombre, px, peso=None):
    f = ImageFont.truetype(os.path.join(F, nombre), max(1, round(px)))
    if peso is not None:
        f.set_variation_by_axes([peso])
    return f


JOST, GLOOCK = "Jost[wght].ttf", "Gloock-Regular.ttf"


class Lamina:
    """Lámina en mm, a 300 ppp × k. `mapa` y `fondo` pintan por franjas; el texto va como máscara entintada.

    Cada texto se apunta también en `vector`, para ponerlo en vectorial en el PDF. `img_fondo` es la lámina sin
    esos textos (con el emblema y los filetes, que sí van en la imagen)."""

    def __init__(self, ancho, alto, k):
        self.mm = PPP / 25.4 * k
        self.k, self.ancho, self.alto = k, ancho, alto
        self.W, self.H = round(ancho * self.mm), round(alto * self.mm)
        self.img = np.zeros((self.H, self.W, 3), np.uint8)
        self.img_fondo = np.zeros((self.H, self.W, 3), np.uint8)
        self.r = Ruido(k)
        self.masc = Image.new("L", (self.W, self.H), 0)
        self.d = ImageDraw.Draw(self.masc)
        self.masc_fondo = Image.new("L", (self.W, self.H), 0)
        self.vector = []

    def px(self, v):
        return round(v * self.mm)

    def ancho_de(self, s, f, cuerpo, peso=None, inter=0.0):
        """Ancho en mm de un texto, medido como lo compone `texto`."""
        fu = fuente(f, 1000, peso)
        w = fu.getlength(s) if not inter else sum(fu.getlength(ch) for ch in s) + inter * 1000 * (len(s) - 1)
        return w / 1000 * cuerpo

    def marco(self, caja, ancho):
        """Filete del mapa: va en la imagen también en el PDF."""
        for m in (self.masc, self.masc_fondo):
            ImageDraw.Draw(m).rectangle(caja, outline=255, width=ancho)

    def texto(self, x, y, s, f, cuerpo, peso=None, inter=0.0, ancla="l", ancho_max=None, masc=None):
        """Texto con línea base en y (mm). inter: interletra en fracción del cuerpo. Devuelve el ancho en mm."""
        d = self.d if masc is None else ImageDraw.Draw(masc)
        if ancho_max:
            fu = fuente(f, 1000, peso)
            w = sum(fu.getlength(ch) for ch in s) + inter * 1000 * (len(s) - 1)
            cuerpo = min(cuerpo, ancho_max / (w / 1000))
        fu = fuente(f, cuerpo * self.mm, peso)
        paso = inter * cuerpo * self.mm
        w = (fu.getlength(s) if not inter else sum(fu.getlength(ch) for ch in s) + paso * (len(s) - 1))
        px = x * self.mm - (w if ancla == "r" else w / 2 if ancla == "c" else 0)
        if masc is None:
            # posición de cada letra (mm desde el comienzo), con el mismo interletraje y kerning que la imagen
            f1 = fuente(f, 1000, peso)
            pos = [(sum(f1.getlength(ch) for ch in s[:i]) + inter * 1000 * i if inter
                    else f1.getlength(s[:i + 1]) - f1.getlength(s[i])) / 1000 * cuerpo
                   for i in range(len(s))]
            self.vector.append(dict(x=px / self.mm, y=y, s=s, f=f, cuerpo=cuerpo, peso=peso, pos=pos))
        if not inter:
            d.text((px, y * self.mm), s, font=fu, fill=255, anchor="ls")
        else:
            for ch in s:
                d.text((px, y * self.mm), ch, font=fu, fill=255, anchor="ls")
                px += fu.getlength(ch) + paso
        return w / self.mm

    def emblema(self, x, y, lado):
        p = self.px(lado)
        e = paso4.emblema_mascara(p)
        for m in (self.masc, self.masc_fondo):
            m.paste(255, (self.px(x), self.px(y)), e)

    def pinta(self, f, franja=384, hilos=4):
        """f(j0, j1) → RGB lineal de la franja; se tiñe el texto con `self.color_texto` y se pasa a sRGB con punteado."""
        rng = np.random.default_rng(7)
        semillas = rng.integers(1 << 31, size=self.H // franja + 1)

        def una(j0):
            j1 = min(self.H, j0 + franja)
            o = f(j0, j1)
            # el texto es tinta de imprenta: un pelo irregular, como el resto de las planchas
            irr = np.clip(0.97 + .01 * self.r("mota", j0, j1, 0, self.W) + .012 * self.r("grano", j0, j1, 0, self.W), 0, 1)
            pun = np.random.default_rng(semillas[j0 // franja]).random(o.shape[:2] + (1,), np.float32) - .5
            for masc, img in ((self.masc, self.img), (self.masc_fondo, self.img_fondo)):
                m = np.asarray(masc.crop((0, j0, self.W, j1)), np.float32) / 255 * irr
                q = paso4.a_srgb(o * (1 - m[..., None]) + lin(self.color_texto) * m[..., None]) + pun
                img[j0:j1] = np.clip(q + .5, 0, 255).astype(np.uint8)
        with ThreadPoolExecutor(hilos) as ex:
            list(ex.map(una, range(0, self.H, franja)))


CRED = ("Carta n.º 1375 del Almirantazgo británico (capitán Robert FitzRoy y oficiales del H.M.S. Beagle, 1836; edición de 1841). "
        "Escaneo: Royal Museums Greenwich, dominio público. Relieve: Copernicus DEM GLO-30, © DLR e.V. 2010–2014 y © Airbus Defence and Space GmbH 2014–2018, provisto bajo COPERNICUS por la Unión Europea y la ESA.{} "
        "Pieza artística: no sirve para navegar.")
GMRT = " Fondo marino: GMRT (Ryan et al., 2009), CC BY 4.0."


def pie(L, x0, x1, y, cuerpo=2.6, gmrt=False, emb=15.0, lado="d"):
    """Crédito en líneas cortas y emblema. y: línea base de la última línea."""
    fu = fuente(JOST, 1000, 400)
    lim, lineas, act = min(x1 - x0 - emb - 14, 290) / cuerpo * 1000, [], ""
    for p in CRED.format(GMRT if gmrt else "").split():
        if fu.getlength(act + " " + p) > lim:
            lineas.append(act)
            act = p
        else:
            act = (act + " " + p).strip()
    lineas.append(act)
    for i, li in enumerate(reversed(lineas)):
        L.texto(x0, y - i * cuerpo * 1.42, li, JOST, cuerpo, 400)
    L.emblema(x1 - emb, y - emb + 1.2, emb)


def bajo_palabras(L, x, y, titulo, f, cuerpo, pequenos, c2, inter):
    """Bajo cada palabra del título (separadas por espacios), su nombre de hoy, alineado a su comienzo; None la salta."""
    pal = titulo.split(" ")
    for i, s in enumerate(pequenos):
        if s:
            L.texto(x + L.ancho_de(" ".join(pal[:i]) + (" " if i else ""), f, cuerpo), y, s, JOST, c2, 400, inter)


def recorte_mapa(L, z, x, y):
    """Posición en px del mapa de la zona z con su esquina en (x, y) mm."""
    return L.px(x), L.px(y), L.px(x) + z.W, L.px(y) + z.H


# ---------- los pósters ----------

HIPSO = [(0, (158, 166, 142)), (150, (172, 174, 144)), (400, (193, 182, 142)), (750, (205, 180, 138)), (1050, (218, 197, 162)),
         (1400, (236, 224, 202)), (1700, (246, 240, 227))]
MAR = [(0, (146, 174, 175)), (60, (143, 172, 174)), (300, (128, 162, 169)), (1000, (102, 143, 157)), (2200, (75, 118, 139)), (3600, (57, 98, 122))]


def v1(k, nombres="actuales"):
    """Isabela y Fernandina: tintas de altura apagadas y fondo marino real."""
    L = Lamina(594, 841, k)
    L.color_texto = SEPIA
    rec = [220, 3140, 2430, 6150]                # desde la «C.» de C. Hammond
    mx = 35.6
    esc = (L.W - 2 * L.px(mx)) / (rec[2] - rec[0])
    z = Zona("oeste", rec, esc, ZONAS["hammond"])
    X0, Y0, X1, Y1 = recorte_mapa(L, z, mx, 36)
    base = (Y1 / L.mm)
    if nombres == "britanicos":
        # cada nombre de hoy, pequeño, bajo el nombre británico que le corresponde
        L.texto(mx - 1, base + 23, "Albemarle & Narborough", GLOOCK, 23)
        bajo_palabras(L, mx - 1, base + 34.5, "Albemarle & Narborough", GLOOCK, 23, ["Isabela", None, "Fernandina"], 5.2, .04)
        L.texto(594 - mx, base + 23, "0° 24' S   91° 20' O   ·   1836", JOST, 5.2, 400, .04, "r")
    else:
        L.texto(mx - 1, base + 25, "Isabela y Fernandina", GLOOCK, 23)
        L.texto(594 - mx, base + 15.5, "Albemarle & Narborough", JOST, 5.2, 400, .04, "r")
        L.texto(594 - mx, base + 24.3, "0° 24' S   91° 20' O   ·   1836", JOST, 5.2, 400, .04, "r")
    pie(L, mx, 594 - mx, 841 - 17, gmrt=True, emb=14)
    filete = max(1, L.px(.35))
    L.marco((X0 - 1, Y0 - 1, X1, Y1), filete)

    def f(j0, j1):
        o = papel(None, L.r, j0, j1, 0, L.W).copy()
        a, b = max(j0, Y0), min(j1, Y1)
        if b > a:
            c = z.capas(a - Y0, b - Y0, 0, z.W)
            s = (slice(a - j0, b - j0), slice(X0, X1))
            pa = papel(c, L.r, a, b, X0, X1, .55)
            mota = L.r("mota", a, b, X0, X1)
            h = c["z"] * (1 + .03 * mota) + 12 * mota
            tie = rampa(h, HIPSO)
            mar = rampa(c["prof"] * (1 + .03 * mota), MAR)
            tn = z.tono(c, .20, .95, 1.22)
            # la tinta de color es transparente: multiplica al papel, y deja un resto de papel a la vista
            tie = con_luz(pa * (tie / lin(CREMA) * .92 + .08), tn, (.20, .13, .11))
            lm = np.clip(.6 * c["sol"] + .4 * c["cielo"], 0, 1.35)
            tm = 1 - .62 * (1 - np.minimum(lm, 1)) + .30 * np.maximum(lm - 1, 0)
            mar = con_luz(pa * (mar / lin(CREMA) * .94 + .06) * (1 + .012 * mota)[..., None], tm, (.12, .20, .28))
            q = mezcla(mar, tie, c["tierra"])
            o[s] = entinta(q, c, SEPIA, None, 1.0)
        return o
    L.pinta(f)
    return L, z


def v2(k, nombres="actuales"):
    """San Cristóbal, Santa Fe y la rosa de los vientos: un solo color plano, con la tinta en reserva."""
    L = Lamina(594, 841, k)
    L.color_texto = (244, 236, 218)
    coral = (207, 88, 66)
    m = 24.0
    rec = [3568, 4935, 5646, 6990]
    esc = (L.W - 2 * L.px(m)) / (rec[2] - rec[0])
    z = Zona("sureste", rec, esc, ZONAS["borrar_v2"])
    X0, Y0, X1, Y1 = recorte_mapa(L, z, m, m)
    PY1 = L.H - L.px(m)
    if nombres == "britanicos":
        # una sola palabra: más grande, a todo el ancho de la plancha, sobre la misma línea de base
        L.texto(m + 17, 744, "Chatham", GLOOCK, 140, ancho_max=594 - 2 * (m + 17))
        L.texto(m + 20, 763, "San Cristóbal, 1836", JOST, 8.6, 400, .02)
    else:
        L.texto(m + 17, 655, "San", GLOOCK, 104)
        L.texto(m + 17, 744, "Cristóbal", GLOOCK, 104)
        L.texto(m + 20, 763, "Chatham Island, 1836", JOST, 8.6, 400, .02)
    L.texto(594 - m - 20, 763, "0° 50' S   89° 26' O", JOST, 8.6, 400, .02, "r")
    pie(L, m + 20, 594 - m - 20, 841 - m - 17, emb=16)
    cor = lin(coral)
    sup = lin(CREMA)

    def f(j0, j1):
        o = papel(None, L.r, j0, j1, 0, L.W).copy()
        a, b = max(j0, Y0), min(j1, PY1)
        if b <= a:
            return o
        s = (slice(a - j0, b - j0), slice(X0, X1))
        mota, gr = L.r("mota", a, b, X0, X1), L.r("grano", a, b, X0, X1)
        # plancha plana: casi opaca, con moteado leve y poros donde el papel no la tomó
        cob = np.clip(.975 + .006 * mota - .05 * suave(gr, 1.8, 3.4), 0, 1)
        pl = o[s] * (1 - cob[..., None]) + cor * (1 + .010 * gr + .012 * mota)[..., None] * cob[..., None]
        o[s] = pl
        b2 = min(b, Y1)
        if b2 > a:
            n = b2 - a
            c = z.capas(a - Y0, b2 - Y0, 0, z.W)
            q = pl[:n]
            q = con_luz(q, sombra_mar(c, .72), (.34, .16, .20))
            res = reserva(c["tinta"]) * .97
            q = mezcla(q, np.broadcast_to(sup, q.shape), res)           # la tinta del mar, en reserva de papel
            pa = papel(c, L.r, a, b2, X0, X1, .45)
            tn = z.tono(c, .24, .97, 1.10)
            tie = entinta(con_luz(pa, tn, (.34, .17, .13)), c, SEPIA)
            o[s][:n] = mezcla(q, tie, c["tierra"])
        return o
    L.pinta(f)
    return L, z


def v3(k, nombres="actuales"):
    """Santiago y Santa Cruz: una hoja de hoy puesta sobre la carta de 1841, cortada en diagonal."""
    L = Lamina(594, 841, k)
    L.color_texto = SEPIA
    m = 34.0
    rec = [1829, 3790, 3750, 5630]
    esc = (L.W - 2 * L.px(m)) / (rec[2] - rec[0])
    z = Zona("centro", rec, esc, ZONAS["borrar_v3"])
    X0, Y0, X1, Y1 = recorte_mapa(L, z, m, m)
    base = Y1 / L.mm
    if nombres == "britanicos":
        # en escalera, como los de hoy; cada nombre de hoy va en la línea de base de su nombre británico
        w = L.texto(m - 2, base + 84, "James", GLOOCK, 74)
        L.texto(m - 2 + w + 9, base + 84, "Santiago", JOST, 6.0, 400, .02)
        w = L.texto(594 - m + 1, base + 156, "Indefatigable", GLOOCK, 74, ancla="r")
        L.texto(594 - m + 1 - w - 9, base + 156, "Santa Cruz", JOST, 6.0, 400, .02, "r")
        L.texto(m, base + 176, "0° 27' S   90° 33' O   ·   1836", JOST, 6.0, 400, .02)
    else:
        L.texto(m - 2, base + 84, "Santiago", GLOOCK, 74)
        L.texto(594 - m + 1, base + 156, "Santa Cruz", GLOOCK, 74, ancla="r")
        L.texto(m, base + 146.5, "James & Indefatigable, 1836", JOST, 6.0, 400, .02)
        L.texto(m, base + 156, "0° 27' S   90° 33' O", JOST, 6.0, 400, .02)
    pie(L, m, 594 - m, 841 - 20, emb=15)
    verde = lin((35, 84, 76))
    # el corte pasa por las dos cumbres: Santiago (2300, 4205) y Santa Cruz (3070, 4985)
    ax, ay, bx, by = 2300, 4205, 3070, 4985
    n_ = np.hypot(bx - ax, by - ay)

    def lado(c):
        return ((c["xs"] - ax) * (by - ay) - (c["ys"] - ay) * (bx - ax)) / n_ * z.esc / L.mm    # mm; > 0 = hoy

    def f(j0, j1):
        o = papel(None, L.r, j0, j1, 0, L.W).copy()
        a, b = max(j0, Y0), min(j1, Y1)
        if b > a:
            c = z.capas(a - Y0, b - Y0, 0, z.W)
            s = (slice(a - j0, b - j0), slice(X0, X1))
            mota, gr = L.r("mota", a, b, X0, X1), L.r("grano", a, b, X0, X1)
            d = lado(c)
            # 1841: la carta tal cual, su papel y su tinta
            pa = papel(c, L.r, a, b, X0, X1, 1.0)
            vieja = entinta(pa / 1.08, c, (41, 32, 24))
            som = np.where(d < 0, np.exp(-np.maximum(-d - .2, 0) / 1.9), 1)
            vieja = con_luz(vieja, 1 - .50 * som, (.32, .19, .11))
            # hoy: mar de tinta plana con la tinta en reserva, tierra con relieve y color de altura
            cob = np.clip(.975 + .006 * mota - .05 * suave(gr, 1.8, 3.4), 0, 1)
            mar = pa * .0 + o[s] * (1 - cob[..., None]) + verde * (1 + .014 * gr + .02 * mota)[..., None] * cob[..., None]
            mar = con_luz(mar, sombra_mar(c, .75), (.18, .24, .28))
            mar = mezcla(mar, np.broadcast_to(lin(CREMA), mar.shape), reserva(c["tinta"]) * .96)
            tn = z.tono(c, .17, .95, 1.22)
            h = c["z"] * 1.5 * (1 + .03 * mota) + 10 * mota
            tie = con_luz(papel(c, L.r, a, b, X0, X1, .4) * (rampa(h, HIPSO) / lin(CREMA) * .9 + .1), tn, (.20, .13, .11))
            hoy = mezcla(mar, entinta(tie, c, SEPIA), c["tierra"])
            canto = np.exp(-((d - .10) / .10) ** 2) * .55                    # el canto de la hoja, que coge luz
            hoy = mezcla(hoy, np.broadcast_to(lin((250, 246, 236)), hoy.shape), np.where(d >= 0, canto, 0))
            px = 1 / L.mm
            o[s] = mezcla(vieja, hoy, np.clip(d / px + .5, 0, 1))
        return o
    L.pinta(f)
    return L, z


def v4(k, nombres="actuales"):
    """Pinta, Marchena y Genovesa: añil de imprenta con el grabado en dorado pálido."""
    L = Lamina(841, 594, k)
    oro = (226, 200, 148)
    L.color_texto = oro
    anil = lin((32, 41, 66))
    m = 22.0
    rec = [1372, 2062, 4400, 3655]
    ma = m
    esc = (L.W - 2 * L.px(ma)) / (rec[2] - rec[0])
    z = Zona("norte", rec, esc)
    X0, Y0, X1, Y1 = recorte_mapa(L, z, ma, m)
    PY1 = L.H - L.px(m)
    if nombres == "britanicos":
        L.texto(m + 18, 594 - m - 52, "Abingdon, Bindloe & Tower", GLOOCK, 50)
        bajo_palabras(L, m + 18, 594 - m - 52 + 16, "Abingdon, Bindloe & Tower", GLOOCK, 50, ["Pinta", "Marchena", None, "Genovesa"], 6.6, .02)
        L.texto(841 - m - 20, 594 - m - 52, "1836", JOST, 6.6, 400, .02, "r")
    else:
        L.texto(m + 18, 594 - m - 49, "Las islas del norte", GLOOCK, 50)
        L.texto(841 - m - 20, 594 - m - 60, "Pinta, Marchena y Genovesa", JOST, 6.6, 400, .02, "r")
        L.texto(841 - m - 20, 594 - m - 49.5, "Abingdon, Bindloe & Tower, 1836", JOST, 6.6, 400, .02, "r")
    pie(L, m + 20, 841 - m - 20, 594 - m - 15, emb=16)

    def f(j0, j1):
        o = papel(None, L.r, j0, j1, 0, L.W).copy()
        a, b = max(j0, Y0), min(j1, PY1)
        if b <= a:
            return o
        s = (slice(a - j0, b - j0), slice(X0, X1))
        mota, gr = L.r("mota", a, b, X0, X1), L.r("grano", a, b, X0, X1)
        cob = np.clip(.985 + .002 * mota - .05 * suave(gr, 1.9, 3.4), 0, 1)
        pl = o[s] * (1 - cob[..., None]) + anil * (1 + .03 * gr + .02 * mota)[..., None] * cob[..., None]
        o[s] = pl
        b2 = min(b, Y1)
        if b2 > a:
            n = b2 - a
            c = z.capas(a - Y0, b2 - Y0, 0, z.W)
            q = con_luz(pl[:n], sombra_mar(c, .8), (.3, .3, .35))
            # la tierra: una segunda tinta dorada, modelada por la luz; el achurado queda en añil
            tn = z.tono(c, .14, .90, 1.25, suelo=.34)
            tie = con_luz(np.broadcast_to(lin(oro), q.shape) * (1 + .02 * gr[:n])[..., None], tn, (.10, .10, .14))
            tie = mezcla(tie, np.broadcast_to(anil, q.shape), c["tinta"])
            q = mezcla(q, np.broadcast_to(lin(oro), q.shape), reserva(c["tinta"]) * .95)
            o[s][:n] = mezcla(q, tie, c["tierra"])
        return o
    L.pinta(f)
    return L, z


def v5(k, nombres="actuales"):
    """Isabela recortada, flotando sobre mostaza y sobre su propio nombre."""
    L = Lamina(594, 841, k)
    L.color_texto = SEPIA
    most = lin((221, 164, 62))
    rec = [220, 3140, 2430, 6360]
    alto_mm = 655.0
    esc = alto_mm * L.mm / (rec[3] - rec[1])
    z = Zona("oeste", rec, esc, ZONAS["hammond"] + ZONAS["borrar_v5"], quita=[1965, 3700, 2440, 5100], luz="oeste_llano")
    X0, Y0 = round(L.W / 2 - z.W * .4589), L.px(33)
    X1, Y1 = X0 + z.W, Y0 + z.H
    # el nombre, en otra plancha (crema), detrás de la isla
    L2 = Image.new("L", (L.W, L.H), 0)
    fu = fuente("Anton-Regular.ttf", 1000)
    titulo, bajo, linea = ("ALBEMARLE", 841 - 88, "Isabela, 1836") if nombres == "britanicos" else \
        ("ISABELA", 841 - 92, "Albemarle & Narborough Islands, 1836")
    cu = (594 - 2 * 30) / (fu.getlength(titulo) / 1000)
    L.texto(297, bajo, titulo, "Anton-Regular.ttf", cu, ancla="c", masc=L2)
    L.texto(32, 841 - 62, linea, JOST, 8.2, 500, .01)
    L.texto(594 - 32, 841 - 62, "0° 24' S   91° 20' O", JOST, 8.2, 500, .01, "r")
    pie(L, 32, 594 - 32, 841 - 24, emb=16)
    def f(j0, j1):
        pa = papel(None, L.r, j0, j1, 0, L.W)
        mota, gr = L.r("mota", j0, j1, 0, L.W), L.r("grano", j0, j1, 0, L.W)
        cob = np.clip(.975 + .006 * mota - .05 * suave(gr, 1.8, 3.4), 0, 1)
        o = pa * (1 - cob[..., None]) + most * (1 + .012 * gr + .014 * mota)[..., None] * cob[..., None]
        mt = np.asarray(L2.crop((0, j0, L.W, j1)), np.float32) / 255
        o = mezcla(o, pa, mt * np.clip(.97 + .015 * mota, 0, 1))
        a, b = max(j0, Y0), min(j1, Y1)
        if b > a:
            ia, ib = max(0, -X0), min(z.W, L.W - X0)
            c = z.capas(a - Y0, b - Y0, ia, ib)
            s = (slice(a - j0, b - j0), slice(X0 + ia, X0 + ib))
            tm = sombra_mar(c, .95)
            q = con_luz(o[s], tm, (.36, .22, .14))
            q = entinta(q, c, (104, 66, 18), None, .92)
            tn = z.tono(c, .22, .97, 1.12)
            tie = entinta(con_luz(papel(c, L.r, a, b, X0 + ia, X0 + ib, .4), tn, (.32, .19, .11)), c, SEPIA)
            o[s] = mezcla(q, tie, c["tierra"])
        return o

    L.pinta(f)
    return L, z


NOMBRES = {
    "actuales": {"v1": "v1-isabela-y-fernandina-fondo-marino", "v2": "v2-san-cristobal-coral", "v3": "v3-santiago-y-santa-cruz-dos-tiempos",
                 "v4": "v4-islas-del-norte-anil", "v5": "v5-isabela-mostaza"},
    "britanicos": {"v1": "v1-albemarle-y-narborough-fondo-marino", "v2": "v2-chatham-coral", "v3": "v3-james-e-indefatigable-dos-tiempos",
                   "v4": "v4-abingdon-bindloe-y-tower-anil", "v5": "v5-albemarle-mostaza"},
}


def fuente_pdf(f, peso):
    """Registra la tipografía en reportlab. De Jost (variable) se saca antes la instancia estática de ese peso."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    nombre = f.split(".")[0].split("[")[0] + (f"-{peso}" if peso else "")
    if nombre not in pdfmetrics.getRegisteredFontNames():
        ruta = os.path.join(F, f)
        if peso:
            from fontTools.ttLib import TTFont as FT
            from fontTools.varLib import instancer
            ruta = os.path.join(F, f"{nombre}-estatica.ttf")
            if not os.path.exists(ruta):
                instancer.instantiateVariableFont(FT(os.path.join(F, f)), {"wght": peso}).save(ruta)
        pdfmetrics.registerFont(TTFont(nombre, ruta))
    return nombre


def pdf_vectorial(jpg_fondo, pdf, L, f, an, al, px, icc):
    """PDF de página exacta: la lámina sin textos (el JPEG, sin recomprimir) y encima los textos en vectorial."""
    import io
    from pypdf import PdfReader, PdfWriter
    from reportlab.pdfgen import canvas
    base = pdf + ".fondo.pdf"
    paso4.pdf_de_jpeg(jpg_fondo, base, an, al, px, icc)
    pt = 72 / 25.4 * f                                   # pt por mm de la lámina A1
    b = io.BytesIO()
    c = canvas.Canvas(b, pagesize=(an * 72 / 25.4, al * 72 / 25.4), pageCompression=1)
    for t in L.vector:
        n = fuente_pdf(t["f"], t["peso"])
        tam = t["cuerpo"] * pt
        # en la imagen la tinta del texto deja ver un 3 % de lo que tiene debajo: el mismo tono aquí
        x0, x1 = L.px(t["x"]), L.px(t["x"] + t["pos"][-1] + .5 * t["cuerpo"])
        y0, y1 = L.px(t["y"] - .6 * t["cuerpo"]), L.px(t["y"])
        debajo = np.median(L.img_fondo[max(0, y0):y1, max(0, x0):x1].reshape(-1, 3), 0)
        col = paso4.a_srgb(.97 * lin(L.color_texto) + .03 * lin(debajo)) / 255
        c.setFillColorRGB(*[float(v) for v in np.clip(col, 0, 1)])
        c.setFont(n, tam)
        # letra a letra, en la posición que tiene en la imagen: así el kerning y los anchos coinciden
        for ch, x in zip(t["s"], t["pos"]):
            if ch != " ":
                c.drawString((t["x"] + x) * pt, (L.alto - t["y"]) * pt, ch)
    c.save()
    hoja = PdfReader(base).pages[0]
    hoja.merge_page(PdfReader(io.BytesIO(b.getvalue())).pages[0])
    w = PdfWriter()
    w.add_page(hoja)
    w.add_metadata({"/Title": os.path.basename(pdf)[:-4], "/Author": "Art Galápagos"})
    with open(pdf, "wb") as o:
        w.write(o)
    os.remove(base)


def exporta(L, z, nombre, salida):
    """TIFF sin pérdida, JPEG 4:4:4 y PDF (imagen y textos en vectorial) del máster A1, más el A2 reducido desde él."""
    icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    m = os.path.join(salida, "master")
    os.makedirs(m, exist_ok=True)
    im, fo = Image.fromarray(L.img), Image.fromarray(L.img_fondo)
    for tam, f in (("A1", 1.0), ("A2", 420 / 594)):
        an, al = (L.ancho * f, L.alto * f) if tam == "A1" else ((420, 594) if L.ancho < L.alto else (594, 420))
        dim = (round(an * PPP / 25.4), round(al * PPP / 25.4))
        q, qf = (im, fo) if tam == "A1" else (im.resize(dim, Image.LANCZOS), fo.resize(dim, Image.LANCZOS))
        b = os.path.join(m, f"{nombre}_{tam}")
        q.save(b + "_300ppp.tif", compression="tiff_adobe_deflate", dpi=(PPP, PPP), icc_profile=icc)
        q.save(b + "_300ppp.jpg", quality=96, subsampling=0, optimize=True, dpi=(300, 300), icc_profile=icc)
        jf = b + ".fondo.jpg"
        qf.save(jf, quality=96, subsampling=0, optimize=True, dpi=(300, 300), icc_profile=icc)
        pdf_vectorial(jf, b + ".pdf", L, f, an, al, q.size, icc)
        os.remove(jf)
        print(f"  {tam}: {q.size} px; mapa a {z.esc * f:.2f} px por px; {300 / z.esc / f:.0f} ppp reales", flush=True)
    im.thumbnail((2000, 2000) if L.ancho < L.alto else (2000, 2000), Image.LANCZOS)
    im.save(os.path.join(salida, nombre + ".png"), icc_profile=icc)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cuales", nargs="+")
    ap.add_argument("--salida", required=True)
    ap.add_argument("--nombres", choices=sorted(NOMBRES), default="actuales")
    ap.add_argument("--k", type=float, default=1.0)
    a = ap.parse_args()
    os.makedirs(a.salida, exist_ok=True)
    for v in a.cuales:
        L, z = globals()[v](a.k, a.nombres)
        if a.k == 1:
            exporta(L, z, NOMBRES[a.nombres][v], a.salida)
        else:
            Image.fromarray(L.img).save(os.path.join(a.salida, f"prueba_{v}.png"))
        print("listo:", v, flush=True)


if __name__ == "__main__":
    main()
