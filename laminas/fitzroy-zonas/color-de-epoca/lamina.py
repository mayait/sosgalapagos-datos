# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""FitzRoy por zonas · color de época: monta cada póster (papel, aguadas, luz de Blender y grabado) y lo guarda.

Uso (ver LEEME.md):
  HOJA_DIR=…/hoja-antigua python lamina.py v1 --prueba 0.25 DIR              # la lámina entera, en pequeño
  HOJA_DIR=…/hoja-antigua python lamina.py v1 --recorte 900,4300 DIR         # 1500 × 1000 px al 100 %
  HOJA_DIR=…/hoja-antigua python lamina.py v1 --salida DIR                   # máster, vista y recortes
"""
import argparse
import json
import os
import time

import numpy as np
import tifffile
from PIL import Image, ImageCms, ImageDraw
from scipy import ndimage as ndi

import acuarela as ac
import costa
import tinta as ti
from acuarela import PXMM, ampliar, lin, suave
from recetas import POSTERS

m04 = ti.modulo("m04", "04_fitzroy_grande.py")
m04.FUENTES = os.environ.get("FUENTES_DIR", os.path.join(ti.BASE, "fuentes"))
m04.EMBLEMA = os.environ.get("EMBLEMA_SVG", os.path.join(ti.BASE, "emblema.svg"))
LUZ = os.environ.get("LUZ_DIR", os.path.join(ti.RAIZ, "geodatos", "descargas", "hoja-antigua", "1841", "teselas_zonas"))
CREDITO = ("Grabado: carta n.º 1375 del Almirantazgo británico, levantada por el capitán Robert FitzRoy y los oficiales del H.M.S. Beagle "
           "en 1836, edición de 1841. Escaneo: Royal Museums Greenwich en Wikimedia Commons, dominio público. Relieve: Copernicus DEM GLO-30, "
           "© DLR e.V. 2010-2014 y © Airbus Defence and Space GmbH 2014-2018, proporcionado en el marco de COPERNICUS por la Unión Europea y la "
           "ESA; todos los derechos reservados. Color y relieve: Art Galápagos. Carta histórica: no sirve para navegar.")
FRANJA = 512
OESTE = (160, 3060, 4050, 6200)
CIELO = 0.45
# Cotas con el achurado sin tocar: «3720 ft» ya se lee sola y la de Pinta tampoco se lee en el escaneo.
SIN_ACLARAR = [(1390, 5450), (2300, 2320)]


class Luz:
    """La luz de Blender relativa al papel plano (1 = plano), a la resolución de las teselas."""

    def __init__(self, caja):
        tes = json.load(open(os.path.join(LUZ, "teselas.json")))
        self.e, T = tes["escala"], tes["tesela"]
        m = 60
        self.x, self.y = int(caja[0] * self.e) - m, int(caja[1] * self.e) - m
        H, W = int((caja[3] - caja[1]) * self.e) + 2 * m, int((caja[2] - caja[0]) * self.e) + 2 * m
        sol0 = float(np.median(np.load(os.path.join(ti.BASE, "1841", "luz_sol.npy")).astype(np.float32)))
        cie0 = float(np.median(np.load(os.path.join(ti.BASE, "1841", "luz_cielo.npy")).astype(np.float32)))
        L = np.ones((H, W), np.float32)
        for tj in range(max(0, self.y // T), (self.y + H) // T + 1):
            for t_i in range(max(0, self.x // T), (self.x + W) // T + 1):
                f = os.path.join(LUZ, f"t_{tj:02d}_{t_i:02d}.npz")
                if not os.path.exists(f):
                    continue
                t = np.load(f)
                v = (1 - CIELO) * t["sol"].astype(np.float32) / sol0 + CIELO * t["cielo"].astype(np.float32) / cie0
                a, b = max(self.y, tj * T), min(self.y + H, tj * T + v.shape[0])
                c, d = max(self.x, t_i * T), min(self.x + W, t_i * T + v.shape[1])
                if b > a and d > c:
                    L[a - self.y:b - self.y, c - self.x:d - self.x] = v[a - tj * T:b - tj * T, c - t_i * T:d - t_i * T]
        r = max(2, round(8 * self.e / 0.938))                # rellena las sombritas sueltas, como en la hoja entera
        k = costa.disco(r)
        cer = ndi.grey_erosion(ndi.grey_dilation(L, footprint=k), footprint=k)
        self.L = L + ndi.gaussian_filter(cer - L, r * 0.35)

    def leer(self, ys, xs):
        return np.maximum(ampliar(self.L, (ys + 0.5) * self.e - 0.5 - self.y, (xs + 0.5) * self.e - 0.5 - self.x), 0)


class Poster:
    def __init__(self, clave, k=1.0):
        """k < 1 saca la lámina entera en pequeño (los mm siguen siendo los de la lámina)."""
        self.clave, p = clave, POSTERS[clave]
        self.p = p
        self.k = k
        self.ppp = 300 * k
        ac.PXMM = self.pxmm = PXMM * k
        self.W, self.H = round(p["hoja"][0] * self.pxmm), round(p["hoja"][1] * self.pxmm)
        x0, y0, x1, y1 = self.caja = p["caja"]
        self.ax, self.ay = round((p["hoja"][0] - p["ancho"]) / 2 * self.pxmm), round(p["arriba"] * self.pxmm)
        self.aw = round(p["ancho"] * self.pxmm)
        self.esc = self.aw / (x1 - x0)
        self.ah = round((y1 - y0) * self.esc)
        self.mmpx = self.esc / self.pxmm                      # mm de lámina por px del escaneo
        t0 = time.time()
        self._insumos()
        self.ruido = ac.Ruido(self.W, self.H)
        self.h, self.hl, self.poso = ac.grano_de_papel(tela=p.get("tela", 0.0))
        self._rotular()
        self.luz = Luz(self.cz)
        if p.get("luz_suave"):                               # mm: funde los conos sueltos del relieve, que sobre papel liso parecen bolitas
            self.luz.L = ndi.gaussian_filter(self.luz.L, p["luz_suave"] / self.mmpx * self.luz.e)
        print(f"{clave}: {self.W} × {self.H} px, zona de {x1 - x0} × {y1 - y0} px a ×{self.esc:.3f} "
              f"({300 * k / self.esc:.0f} ppp reales en la lámina); insumos en {time.time() - t0:.0f} s", flush=True)

    def _insumos(self):
        os.makedirs(ti.TRABAJO, exist_ok=True)
        f = os.path.join(ti.TRABAJO, "zona_" + "_".join(map(str, self.caja)) + ".npz")
        if os.path.exists(f):
            d = np.load(f)
            T = ti.Tinta.__new__(ti.Tinta)
            T.caja, (T.ox, T.oy) = self.caja, d["o"].tolist()
            for c in ("papel", "a", "hi", "lo", "a_s", "corte"):
                setattr(T, c, d[c].astype(np.float32))
            self.T, self.cz, t, z = T, tuple(d["cz"].tolist()), d["t"], d["z"].astype(np.float32)
        else:
            T = ti.Tinta(self.caja)
            x0, y0, x1, y1 = self.caja
            if x1 <= OESTE[2] and y0 >= OESTE[1]:
                # La máscara de las islas de poniente se hace una vez, entera: una isla cortada por el recuadro no se reconoce sola.
                g = os.path.join(ti.TRABAJO, "tierra_oeste.npz")
                if not os.path.exists(g):
                    t, z, c = costa.tierra(ti.Tinta(OESTE))
                    np.savez_compressed(g, t=t, z=z.astype(np.float16), c=c)
                g = np.load(g)
                c = g["c"]
                self.cz = (max(x0 - 300, int(c[0])), max(y0 - 300, int(c[1])), min(x1 + 300, int(c[2])), min(y1 + 300, int(c[3])))
                s = (slice(self.cz[1] - c[1], self.cz[3] - c[1]), slice(self.cz[0] - c[0], self.cz[2] - c[0]))
                t, z = g["t"][s], g["z"][s].astype(np.float32)
            else:
                t, z, self.cz = costa.tierra(T)
            T.limpiar(t, self.cz)
            T.calibrar()
            lum = ndi.gaussian_filter(T.papel, (5, 5, 0))
            T.papel = lum
            np.savez(f, papel=lum.astype(np.float16), a=T.a.astype(np.float16), hi=T.hi.astype(np.float16), lo=T.lo.astype(np.float16),
                     a_s=T.a_s, corte=T.corte.astype(np.float16), o=[T.ox, T.oy], cz=self.cz, t=t, z=z.astype(np.float16))
            self.T = T
        ds = ndi.distance_transform_edt(~t) - ndi.distance_transform_edt(t)
        self.mar = ndi.gaussian_filter(ds.astype(np.float32), 1.6) * self.mmpx      # mm a la costa: + en el mar, − en tierra
        # Las cotas llegan lisas y sin escalón en la costa.
        w = ndi.gaussian_filter((z > 0.5).astype(np.float32), 5)
        self.z = ndi.gaussian_filter(z, 5) / np.maximum(w, 0.05)
        et, n = ndi.label(ndi.binary_dilation(t, iterations=3))
        self.et = et
        self.centros = ndi.center_of_mass(t, et, range(1, n + 1))
        self.areas = ndi.sum(t, et, range(1, n + 1))
        # ¿De qué isla es cada píxel? La más cercana (para los filetes de color por isla).
        ij = ndi.distance_transform_edt(et == 0, return_distances=False, return_indices=True)
        self.duena = et[ij[0], ij[1]]
        rot, chicas = np.zeros(t.shape, np.float32), np.zeros(t.shape, np.float32)
        for xa, ya, xb, yb in m04.CAJAS["rotulos_tierra"]:
            a, b, c, d_ = [int(v) for v in (ya - 8 - self.cz[1], yb + 8 - self.cz[1], xa - 8 - self.cz[0], xb + 8 - self.cz[0])]
            s = (slice(max(a, 0), max(b, 0)), slice(max(c, 0), max(d_, 0)))
            rot[s] = 1
            if yb - ya < 55 and not any(xa < x < xb and ya < y < yb for x, y in SIN_ACLARAR):
                chicas[s] = 1
        self.rot = ndi.gaussian_filter(rot, 6)
        # Las cotas pequeñas metidas en el achurado: ahí además se aclara el achurado. ALBEMARLE y Perry Isthmus no lo necesitan.
        self.cota = ndi.gaussian_filter(np.where(chicas > 0, rot, 0), 4)
        s = (slice(self.cz[1] - self.T.oy, self.cz[3] - self.T.oy), slice(self.cz[0] - self.T.ox, self.cz[2] - self.T.ox))
        self.dens = ndi.gaussian_filter(self.T.a, 6)[s]
        pm = np.median(self.T.papel.reshape(-1, 3)[::31], 0)
        self.manchas = ndi.gaussian_filter(self.T.papel.mean(2) / pm.mean(), 8)

    def tarjeta(self):
        """Caja de la cartela pegada, en px de la lámina (o None)."""
        c = self.p.get("cartela")
        if not c:
            return None
        return [round(self.ax + (c[0] - self.caja[0]) * self.esc), round(self.ay + (c[1] - self.caja[1]) * self.esc),
                round(self.ax + (c[2] - self.caja[0]) * self.esc), round(self.ay + (c[3] - self.caja[1]) * self.esc)]

    def _rotular(self):
        """Recuadro, título, crédito y emblema: una máscara de tinta del tamaño de la lámina."""
        p, q = self.p, self.pxmm
        L = Image.new("L", (self.W, self.H), 0)
        d = ImageDraw.Draw(L)

        def marco(x0, y0, x1, y1, filetes):
            for sep, gr in filetes:                           # separación y grueso, en mm, hacia fuera
                s, g = sep * q, max(gr * q, 0.6)
                a = [x0 - s - g, y0 - s - g, x1 + s + g, y1 + s + g]
                for r in ((a[0], a[1], a[2], a[1] + g), (a[0], a[3] - g, a[2], a[3]), (a[0], a[1], a[0] + g, a[3]), (a[2] - g, a[1], a[2], a[3])):
                    x_, y_ = round(r[0]), round(r[1])
                    d.rectangle([x_, y_, max(x_, round(r[2] - 1)), max(y_, round(r[3] - 1))], fill=255)

        marco(self.ax, self.ay, self.ax + self.aw, self.ay + self.ah, p.get("filetes", [(0, 0.22), (1.5, 0.95)]))
        t = self.tarjeta()

        def linea(txt, cx, y, cuerpo, fuente, inter=0.0):
            f = m04.fuente(fuente, cuerpo * q)
            an = sum(d.textlength(c, font=f) for c in txt) + inter * q * (len(txt) - 1)
            m04.texto_png(d, (cx - an / 2, y), txt, f, 255, inter * q)

        S, I = "CormorantGaramond-SemiBold.ttf", "CormorantGaramond-Italic.ttf"
        tam = p.get("titulo_mm", 13.0)
        fondo = self.ay + self.ah
        if t:
            marco(t[0] + 2.2 * q, t[1] + 2.2 * q, t[2] - 2.2 * q, t[3] - 2.2 * q, [(0, 0.2)])
            cx, y = (t[0] + t[2]) / 2, (t[1] + t[3]) / 2
            for k, (txt, cu, fu, inter) in enumerate(p["cartela_txt"]):
                linea(txt, cx, y + (k * 9.0 - 2.5) * q, cu, fu, inter)
        if p["titulo"]:
            cx, y = self.W / 2, fondo + p.get("titulo_y", 34.0) * q
            linea(p["titulo"], cx, y, tam, S, tam * 0.2)
            linea(p["sub"], cx, y + tam * 0.98 * q, tam * 0.50, I, 0.08)
        # Crédito (nunca por debajo de 5 pt) y emblema, al pie.
        em = 15.0
        cu = 2.15
        lineas = m04.partir(CREDITO, min(p["ancho"] - em - 14, 400.0), cu)
        pie = self.H - p.get("pie", 25.0) * q
        for k, li in enumerate(lineas):
            m04.texto_png(d, (self.ax, pie + (k * cu * 1.3 - (len(lineas) - 1) * cu * 0.65 + cu * 0.3) * q), li,
                          m04.fuente("CormorantGaramond-Medium.ttf", cu * q), 205, 0.02 * q)
        px = round(em * q)
        L.paste(255, (self.ax + self.aw - px, round(pie - px / 2)), m04.emblema_mascara(px))
        self.rotulo = np.asarray(L)
        self.rojo = [round(v) for v in (fondo + 4 * q, fondo + (p.get("titulo_y", 34.0) + 3.5) * q)] if p.get("titulo_rojo") else None
        self.cuerpo_pt = cu / (25.4 / 72)

    def region(self, j0, j1, i0, i1):
        """RGB lineal→sRGB (float 0–255) del recuadro de la lámina."""
        p, q, n = self.p, self.pxmm, self.h.shape[0]
        fr = (j0, j1, i0, i1)
        ij = np.ix_(np.arange(j0, j1) % n, np.arange(i0, i1) % n)
        h, hl = self.h[ij], self.hl[ij]
        P = ac.Pincel(self.ruido, self.poso[ij], fr)
        # coordenadas del escaneo
        ys, xs = (np.arange(j0, j1) + 0.5 - self.ay) / self.esc - 0.5 + self.caja[1], (np.arange(i0, i1) + 0.5 - self.ax) / self.esc - 0.5 + self.caja[0]
        yz, xz = ys - self.cz[1], xs - self.cz[0]
        yy, xx = np.arange(j0, j1, dtype=np.float32)[:, None], np.arange(i0, i1, dtype=np.float32)[None]
        dentro = np.minimum(np.minimum(yy - self.ay, self.ay + self.ah - yy), np.minimum(xx - self.ax, self.ax + self.aw - xx)) / q
        t = self.tarjeta()
        tarj = None
        if t:
            tarj = np.minimum(np.minimum(yy - t[1], t[3] - yy), np.minimum(xx - t[0], t[2] - xx)) / q
            dentro = np.minimum(dentro, -tarj)
        en = suave(dentro, -0.04, 0.04)
        mar = ampliar(self.mar, yz, xz)
        z = np.maximum(ampliar(self.z, yz, xz), 0)
        luz = self.luz.leer(ys, xs)
        tierra = suave(-mar, -0.12, 0.12)
        # --- papel ---
        yr, xr = [np.abs(v) for v in (ys - self.T.oy, xs - self.T.ox)]
        Hm, Wm = self.manchas.shape
        yr, xr = (Hm - 1) - np.abs((Hm - 1) - yr), (Wm - 1) - np.abs((Wm - 1) - xr)
        viejo = self._viejo(yr, xr)
        papel = lin(p["papel"])[None, None] * np.ones(h.shape + (3,), np.float32)
        nube = 0.5 * P.n(60.0, 5) + 0.35 * P.n(17.0, 6) + 0.25 * P.n(5.0, 7)
        edad = np.clip(1.0 - viejo, -0.05, 0.3) * p.get("edad", 0.7) + 0.011 * nube
        papel *= np.exp(-edad[..., None] * np.array(p.get("tono_edad", [0.85, 1.1, 1.55]), np.float32) * 1.8)
        # --- color ---
        c = dict(mar=mar, z=z, dentro=dentro, luz=luz, tierra=tierra, xs=xs, ys=ys, P=P, q=q, poster=self, yz=yz, xz=xz, fr=fr, tarjeta=tarj)
        p["pintar"](c)
        col = papel * P.transmision()
        # --- luz sobre el papel levantado ---
        dens = ampliar(self.dens, yz, xz)
        w = np.clip(ampliar(self.rot, yz, xz), 0, 1)
        to = p.get("tono", (0.27, 0.90, 1.12))
        p5, p50, p95 = self.perc()
        tt = np.interp(luz, [0, p5, p50, p95, p95 + 2 * (p95 - p50)], [0.10, to[0], to[1], to[2], to[2] + 0.13]).astype(np.float32)
        tt = np.maximum(tt, np.minimum(p.get("fondo_min", 0.42) / np.maximum(1 - dens, 0.05), to[1]))
        tt += 0.9 * w * (np.maximum(tt, 1.0) - tt)
        tm = 1 - p.get("sombra_mar", 0.6) * (1 - np.minimum(luz / 0.99, 1.0) ** 2.3)
        sua = suave(-mar, -0.25, 0.25)
        tono = sua * tt + (1 - sua) * tm
        tono = 1 + (tono - 1) * en
        if p.get("sombra_lavada"):                           # la sombra, como una aguada más: con grano y orilla viva
            tono = tono - p["sombra_lavada"] * np.clip(1 - tono, 0, 1) * np.clip(0.55 * self.poso[ij] + 0.5 * P.n(7.0, 95) + 0.4 * P.trazos(16.0, 1.3, 96), -2, 2)
        if "gouache" in p:
            col = p["gouache"](c, col, tono)
        # --- tinta ---
        al = np.zeros(h.shape, np.float32)
        a, b, e, f = max(j0, self.ay), min(j1, self.ay + self.ah), max(i0, self.ax), min(i1, self.ax + self.aw)
        if b > a and f > e:
            m = self.T.grabado(self.esc, a - self.ay, b - self.ay, e - self.ax, f - self.ax)
            r_ = np.clip(ampliar(self.cota, yz[a - j0:b - j0], xz[e - i0:f - i0]), 0, 1)
            if r_.max() > 0.02:
                le = self.T.letra(ys[a - j0:b - j0], xs[e - i0:f - i0])
                # solo donde el achurado es espeso: en el pálido la cota ya se lee sola y aclararlo dejaría un halo
                espeso = suave(dens[a - j0:b - j0, e - i0:f - i0], 0.32, 0.46)
                m = m * (1 - r_ * p.get("aclarar", 0.78) * espeso * (1 - le))
            al[a - j0:b - j0, e - i0:f - i0] = m
            al *= en
        al = np.maximum(al, self.rotulo[j0:j1, i0:i1].astype(np.float32) / 255)
        al = np.clip(al * (0.95 + 0.022 * P.n(1.2, 91) - 0.030 * h + 0.02 * P.n(9.0, 92)), 0, 0.985)
        ink = np.array(p.get("tinta", (38, 30, 24)), np.float32)
        if self.rojo:                                        # rúbrica: el título va en la segunda tinta
            ink = np.where(((yy > self.rojo[0]) & (yy < self.rojo[1]))[..., None], np.array(p["titulo_rojo"], np.float32), ink)
        s = m04.a_srgb(col) * (1 - al[..., None]) + ink * al[..., None]
        # --- sombra teñida, grano y huella de la plancha ---
        S = np.array(p.get("sombra", (0.32, 0.19, 0.11)), np.float32)
        grano = 1 + p.get("relieve_papel", 0.020) * self.k * hl - 0.006 * h
        grano *= self._huella(yy, xx, P)
        if tarj is not None:
            so = np.minimum(np.minimum(yy - t[1] - 0.9 * q, t[3] + 0.9 * q - yy), np.minimum(xx - t[0] - 0.9 * q, t[2] + 0.9 * q - xx)) / q
            grano *= 1 - 0.30 * suave(so, -1.1, 0.9) * (1 - suave(tarj, -0.06, 0.06))
            grano *= 1 + 0.05 * np.exp(-(tarj / 0.12) ** 2)
        s = np.clip(s, 0, 255) / 255
        l = np.where(s <= 0.04045, s / 12.92, ((s + 0.055) / 1.055) ** 2.4)
        return m04.a_srgb(l * (S + (1 - S) * tono[..., None]) * grano[..., None])

    def _viejo(self, yr, xr):
        """Manchas reales del papel del escaneo, leídas por coordenadas cualesquiera (fuera se reflejan)."""
        m = self.manchas
        a, b = np.clip(yr, 0, m.shape[0] - 1.01), np.clip(xr, 0, m.shape[1] - 1.01)
        ia, ib = a.astype(int), b.astype(int)
        fa, fb = (a - ia)[:, None].astype(np.float32), (b - ib)[None].astype(np.float32)
        return (m[ia][:, ib] * (1 - fa) + m[ia + 1][:, ib] * fa) * (1 - fb) + (m[ia][:, ib + 1] * (1 - fa) + m[ia + 1][:, ib + 1] * fa) * fb

    def perc(self):
        if not hasattr(self, "_perc"):
            H, W = self.mar.shape
            ys, xs = np.arange(0, H, 3), np.arange(0, W, 3)
            v = self.luz.leer(ys + self.cz[1], xs + self.cz[0])
            v = v[(self.mar[::3, ::3] < -0.3) & (np.abs(v - 1) > 1e-4)]
            self._perc = np.percentile(v, [5, 50, 95])
        return self._perc

    def _huella(self, yy, xx, P):
        """El escalón que deja la plancha de cobre en el papel húmedo."""
        q, hu = self.pxmm, self.p.get("huella")
        if not hu:
            return 1.0
        x0, y0, x1, y1 = self.ax - hu[0] * q, self.ay - hu[1] * q, self.ax + self.aw + hu[0] * q, self.ay + self.ah + hu[2] * q
        r = 3 * q
        dx, dy = np.abs(xx - (x0 + x1) / 2) - (x1 - x0) / 2 + r, np.abs(yy - (y0 + y1) / 2) - (y1 - y0) / 2 + r
        d = (np.hypot(np.maximum(dx, 0), np.maximum(dy, 0)) + np.minimum(np.maximum(dx, dy), 0) - r) / q + 0.05 * P.n(6.0, 71)
        b = np.exp(-(d / 0.42) ** 2)
        oscuro = ((yy < (y0 + y1) / 2) & (dy >= dx)) | ((xx < (x0 + x1) / 2) & (dx > dy))      # la luz viene del noroeste
        return 1 + b * np.where(oscuro, -0.085, 0.045) - 0.010 * suave(-d, 0, 0.5)


def guardar(po, salida):
    base = po.p["archivo"]
    ms = os.path.join(salida, "master")
    for d in (ms, os.path.join(salida, "recortes")):
        os.makedirs(d, exist_ok=True)
    rng = np.random.default_rng(7)
    f16 = os.path.join(ti.TRABAJO, f"{base}.npy")
    im = np.lib.format.open_memmap(f16, mode="w+", dtype=np.uint16, shape=(po.H, po.W, 3))
    for j in range(0, po.H, FRANJA):
        j1 = min(po.H, j + FRANJA)
        im[j:j1] = np.clip(po.region(j, j1, 0, po.W) * 257 + 0.5, 0, 65535).astype(np.uint16)
        print(f"  {base} {j1}/{po.H}", flush=True)
    im.flush()
    icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    nom = os.path.join(ms, f"{base}_{po.p['tam']}_300ppp")
    tifffile.imwrite(nom + "_16bits.tif", im, photometric="rgb", compression="zlib", predictor=True, rowsperstrip=64,
                     resolution=(300, 300), resolutionunit="INCH", iccprofile=icc)
    o8 = np.empty(im.shape, np.uint8)
    for j in range(0, po.H, FRANJA):
        o8[j:j + FRANJA] = np.clip(im[j:j + FRANJA] / 257.0 + rng.random((min(FRANJA, po.H - j), po.W, 1), np.float32), 0, 255)
    del im
    os.remove(f16)
    o = Image.fromarray(o8)
    o.save(nom + ".tif", compression="tiff_adobe_deflate", dpi=(300, 300), icc_profile=icc)
    o.save(nom + ".jpg", quality=97, subsampling=0, progressive=False, optimize=True, dpi=(300, 300), icc_profile=icc)
    m04.pdf_de_jpeg(nom + ".jpg", os.path.join(ms, f"{base}_{po.p['tam']}.pdf"), po.W / PXMM, po.H / PXMM, (po.W, po.H), icc)
    e = 2000 / max(po.W, po.H)
    o.resize((round(po.W * e), round(po.H * e)), Image.LANCZOS).save(os.path.join(salida, f"{base}.png"), icc_profile=icc)
    for nombre, (x, y) in po.p["recortes"].items():
        cx, cy = po.ax + (x - po.caja[0]) * po.esc, po.ay + (y - po.caja[1]) * po.esc
        i, j = int(np.clip(cx - 750, 0, po.W - 1500)), int(np.clip(cy - 500, 0, po.H - 1000))
        o.crop((i, j, i + 1500, j + 1000)).save(os.path.join(salida, "recortes", f"{base}_{nombre}.png"), dpi=(300, 300), icc_profile=icc)
    print("listo:", nom, o.size, f"{300 / po.esc:.0f} ppp reales; crédito a {po.cuerpo_pt:.1f} pt", flush=True)


def main():
    a = argparse.ArgumentParser()
    a.add_argument("poster")
    a.add_argument("--prueba", nargs=2, default=None, metavar=("K", "PNG"))
    a.add_argument("--recorte", nargs="+", default=None, metavar="x,y … PNG")
    a.add_argument("--salida", default=None)
    a = a.parse_args()
    if a.prueba:
        po = Poster(a.poster, float(a.prueba[0]))
        o = np.vstack([np.clip(po.region(j, min(po.H, j + FRANJA), 0, po.W) + 0.5, 0, 255).astype(np.uint8) for j in range(0, po.H, FRANJA)])
        Image.fromarray(o).save(a.prueba[1])
    if a.recorte:
        po = Poster(a.poster)
        for s in a.recorte[:-1]:
            x, y = map(float, s.split(","))
            i, j = int(po.ax + (x - po.caja[0]) * po.esc) - 750, int(po.ay + (y - po.caja[1]) * po.esc) - 500
            Image.fromarray(np.clip(po.region(j, j + 1000, i, i + 1500) + 0.5, 0, 255).astype(np.uint8)).save(a.recorte[-1] + f"_{int(x)}_{int(y)}.png")
    if a.salida:
        guardar(Poster(a.poster), a.salida)


if __name__ == "__main__":
    main()
