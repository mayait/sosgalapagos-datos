# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: ver LICENSE y NOTICE en la raíz del repositorio.
"""Pegado de recortes sobre papel: lo que comparten las tres láminas."""
import os, re
import numpy as np, cv2
from PIL import Image, ImageDraw, ImageFont
Image.MAX_IMAGE_PIXELS = None
AQUI = os.path.dirname(os.path.abspath(__file__))
T = os.environ.get("GABINETE", os.path.expanduser("~/.cache/gabinete"))
EMBLEMA = os.environ.get("EMBLEMA", T + "/emblema-art-galapagos.svg")
NOMBRES = ["papel", "coral", "turquesa", "ocre", "azul", "musgo"]
COLOR = {"papel": (247, 240, 223), "coral": (217, 119, 90), "turquesa": (94, 156, 154),
         "ocre": (201, 160, 78), "azul": (37, 68, 94), "musgo": (122, 132, 85)}
TINTA = np.float32([34, 30, 27])
CREMA = np.float32([241, 232, 212])


class Lamina:
    def __init__(s, ancho, alto, ppp, papel=CREMA, semilla=7):
        s.W, s.H, s.ppp, s.e = ancho, alto, ppp, ppp / 25.4
        s.w, s.h = round(ancho * s.e), round(alto * s.e)
        s.a = np.empty((s.h, s.w, 3), np.uint8)
        s.rng = np.random.default_rng(semilla)
        s.ppp_fig = {}
        s._papel(papel)

    def _papel(s, papel):
        """Papel de algodón: nubes muy suaves y fibra fina. Se hace por franjas para no gastar memoria."""
        nube = cv2.GaussianBlur(s.rng.standard_normal((s.h // 64 + 4, s.w // 64 + 4)).astype(np.float32), (0, 0), max(s.ppp / 60, .6))
        nube /= nube.std()
        for y in range(0, s.h, 1024):
            y1 = min(y + 1024, s.h)
            mx = np.tile((np.arange(s.w, dtype=np.float32) / 64)[None], (y1 - y, 1))
            my = np.tile((np.arange(y, y1, dtype=np.float32) / 64)[:, None], (1, s.w))
            n = cv2.remap(nube, mx, my, cv2.INTER_CUBIC) * .55
            f = s.rng.standard_normal((y1 - y, s.w)).astype(np.float32)
            f = cv2.GaussianBlur(f, (0, 0), s.ppp / 260) if s.ppp > 120 else f * .5
            n += f * (1.6 / max(f.std(), .2)) * .6
            s.a[y:y1] = np.clip(papel[None, None] + n[..., None], 0, 255).astype(np.uint8)

    def ventana(s, x0, y0, w, h):
        X0, Y0, X1, Y1 = max(x0, 0), max(y0, 0), min(x0 + w, s.w), min(y0 + h, s.h)
        return (slice(Y0, Y1), slice(X0, X1)), (slice(Y0 - y0, Y1 - y0), slice(X0 - x0, X1 - x0))

    def pega(s, n, x, y, ancho, giro=0, espejo=False, recorte=None, sombra=1.0, tam=None, colores=None, contorno=.2):
        """Centro (x, y) y ancho del animal sin girar, en mm. recorte: máscara uint8 de la lámina (recorta a la costa)."""
        ti, fo, zo = (np.asarray(Image.open(f"{T}/planchas/{n}_{k}.png")) for k in ("tinta", "forma", "zonas"))
        ti, fo = ti.astype(np.uint8) * 255, fo.astype(np.uint8) * 255
        if espejo:
            ti, fo, zo = ti[:, ::-1], fo[:, ::-1], zo[:, ::-1]
        S = 2                                                # se trabaja al doble y se reduce al final
        w = ancho * s.e * S
        h = w * fo.shape[0] / fo.shape[1]
        s.ppp_fig[n] = min(s.ppp_fig.get(n, 1e9), zo.shape[1] / (ancho / 25.4))
        ancho_fuente = zo.shape[1]
        tw, th = max(round(w), 8), max(round(h), 8)
        red = lambda v: cv2.resize(np.ascontiguousarray(v), (tw, th), interpolation=cv2.INTER_AREA if tw < v.shape[1] else cv2.INTER_CUBIC)
        ti, fo = red(ti), red(fo)
        capas = [red(cv2.GaussianBlur((zo[..., 0] == k) * (zo[..., 1].astype(np.float32) / 200), (0, 0), 1.3)) for k in range(6)]      # sin escalones
        # giro
        rad = np.radians(giro)
        c, d = abs(np.cos(rad)), abs(np.sin(rad))
        mg = int(6 * s.e * S)
        gw, gh = (int(tw * c + th * d) + 2 * mg) // S * S, (int(tw * d + th * c) + 2 * mg) // S * S
        R = cv2.getRotationMatrix2D((tw / 2, th / 2), giro, 1)
        R[:, 2] += (gw / 2 - tw / 2, gh / 2 - th / 2)
        wa = lambda v: cv2.warpAffine(v, R, (gw, gh), flags=cv2.INTER_CUBIC if giro else cv2.INTER_LINEAR)
        ti, fo = wa(ti), wa(fo)
        des = s.rng.uniform(.12, .28) * s.e * S               # registro imperfecto
        an = s.rng.uniform(0, 2 * np.pi)
        R2 = R.copy(); R2[:, 2] += (des * np.cos(an), des * np.sin(an))
        capas = [cv2.warpAffine(v, R2, (gw, gh), flags=cv2.INTER_LINEAR) for v in capas]
        # contorno a tinta en el filo del recorte
        r = max(int(round(contorno * s.e * S)), 1)
        ke = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))
        ti = np.maximum(ti, 255 - cv2.erode(fo, ke))         # también fuera de la forma: así el borde suavizado no deja un hilo claro
        baja = lambda v: cv2.resize(v, (gw // S, gh // S), interpolation=cv2.INTER_AREA)
        ti, fo = baja(ti).astype(np.float32) / 255, baja(fo).astype(np.float32) / 255
        ti, fo = np.clip(ti, 0, 1), np.clip(fo, 0, 1)
        capas = [np.clip(baja(v), 0, 1.2) for v in capas]
        gh, gw = fo.shape
        x0, y0 = round(x * s.e - gw / 2), round(y * s.e - gh / 2)
        L, P = s.ventana(x0, y0, gw, gh)
        if L[0].stop <= L[0].start or L[1].stop <= L[1].start:
            return
        fo_ = fo[P]
        if recorte is not None:
            fo_ = fo_ * (recorte[L].astype(np.float32) / 255)
        v = s.a[L].astype(np.float32)
        # sombra de papel pegado
        if sombra:
            sx, sy = .9 * s.e, 1.3 * s.e
            M = np.float32([[1, 0, sx], [0, 1, sy]])
            base = np.zeros_like(fo); base[P] = fo_
            z = cv2.GaussianBlur(cv2.warpAffine(base, M, (gw, gh)), (0, 0), 1.1 * s.e)[P]
            z2 = cv2.GaussianBlur(base, (0, 0), .45 * s.e)[P]
            q = np.clip(.24 * z + .14 * z2, 0, 1) * sombra
            if recorte is not None and recorte is not False:
                q = q * (recorte[L].astype(np.float32) / 255)
            v *= 1 - q[..., None] * np.float32([.82, .9, 1.0])
        # interior: papel claro + tintas planas + línea
        it = np.empty(fo_.shape + (3,), np.float32); it[:] = np.float32(COLOR["papel"])
        gr = s.rng.standard_normal((gh // 3 + 2, gw // 3 + 2)).astype(np.float32)
        gr = cv2.resize(cv2.GaussianBlur(gr, (0, 0), max(s.ppp / 220, .5)), (gw, gh), interpolation=cv2.INTER_CUBIC)
        gr = 1 - np.clip(gr / gr.std() * .045 + .05, 0, .2)[P]          # la tinta no cubre parejo
        for k in range(1, 6):
            nombre = (colores or {}).get(NOMBRES[k], NOMBRES[k])
            f = (capas[k][P] * gr)[..., None]
            if f.max() > 0:
                it *= 1 - f * (1 - np.float32(COLOR[nombre]) / np.float32(COLOR["papel"]))
        it += (TINTA - it) * (ti[P] * .97)[..., None]
        v += (it - v) * fo_[..., None]
        s.a[L] = np.clip(v, 0, 255).astype(np.uint8)
        return (x0 / s.e, y0 / s.e, (x0 + gw) / s.e, (y0 + gh) / s.e)

    def tinta(s, mascara, color, f=1.0, xy=(0, 0)):
        """Estampa una máscara uint8 con un color (multiplicada sobre el papel)."""
        h, w = mascara.shape
        for y in range(0, h, 1024):
            L, P = s.ventana(xy[0], xy[1] + y, w, min(1024, h - y))
            if L[0].stop <= L[0].start or L[1].stop <= L[1].start:
                continue
            m = mascara[y:y + 1024][P].astype(np.float32)[..., None] / 255 * f
            v = s.a[L].astype(np.float32)
            s.a[L] = np.clip(v * (1 - m * (1 - np.float32(color) / CREMA)), 0, 255).astype(np.uint8)

    def fuente(s, nombre, pt):
        return ImageFont.truetype(f"{T}/letra/{nombre}.ttf", 1) if pt is None else ImageFont.truetype(f"{T}/letra/{nombre}.ttf", pt / 72 * s.ppp * 4)

    def texto(s, t, x, y, pt, letra="EBGaramond", color=(34, 30, 27), al="c", esp=0, giro=0, f=1.0, halo=0):
        """Línea base en (x, y) mm. Dibuja al cuádruple y reduce. esp: espaciado en mm."""
        fu = s.fuente(letra, pt)
        E = esp * s.e * 4
        anc = [fu.getlength(ch) for ch in t] if esp else [fu.getlength(t)]
        tot = sum(anc) + E * (len(t) - 1 if esp else 0)
        as_, de = fu.getmetrics()
        im = Image.new("L", (int(tot) + 80, as_ + de + 80))
        d = ImageDraw.Draw(im)
        if esp:
            X = 40
            for i, ch in enumerate(t):
                d.text((X, 40), ch, font=fu, fill=255)
                X += (fu.getlength(t[i:i + 2]) - fu.getlength(t[i + 1:i + 2]) if i + 1 < len(t) else anc[i]) + E
        else:
            d.text((40, 40), t, font=fu, fill=255)
        bx, by = {"c": tot / 2, "i": 0, "d": tot}[al] + 40, as_ + 40
        if giro:
            r = im.width                                     # lienzo holgado: si no, el giro corta las puntas
            g = Image.new("L", (im.width + 2 * r, im.height + 2 * r)); g.paste(im, (r, r))
            bx, by = bx + r, by + r
            im = g.rotate(giro, expand=False, center=(bx, by), resample=Image.BICUBIC)
        # caja múltiplo de 4
        px, py = x * s.e * 4 - bx, y * s.e * 4 - by
        ox, oy = int(np.floor(px / 4)), int(np.floor(py / 4))
        m = np.zeros(((im.height + 11) // 4 * 4, (im.width + 11) // 4 * 4), np.uint8)
        fx, fy = int(px - ox * 4), int(py - oy * 4)
        m[fy:fy + im.height, fx:fx + im.width] = np.asarray(im)
        m = cv2.resize(m, (m.shape[1] // 4, m.shape[0] // 4), interpolation=cv2.INTER_AREA)
        if halo:
            r = halo * s.e
            z = cv2.GaussianBlur(cv2.dilate(m, np.ones((int(r) | 1, int(r) | 1))), (0, 0), r / 2)
            L, P = s.ventana(ox, oy, m.shape[1], m.shape[0])
            q = (z[P].astype(np.float32) / 255 * .85)[..., None]
            s.a[L] = (s.a[L] * (1 - q) + CREMA * q).astype(np.uint8)
        s.tinta(m, color, f, (ox, oy))
        return tot / 4 / s.e

    def trazo(s, pts, grosor, color=(34, 30, 27), f=1.0, cerrado=False):
        """Polilínea fina en mm, suavizada por supermuestreo en su caja."""
        p = np.asarray(pts, float) * s.e
        x0, y0 = np.floor(p.min(0) - 3 - grosor * s.e).astype(int)
        x1, y1 = np.ceil(p.max(0) + 3 + grosor * s.e).astype(int)
        S = 4
        paso = 2048
        for yy in range(y0, y1, paso):
            for xx in range(x0, x1, paso):
                h, w = min(paso, y1 - yy), min(paso, x1 - xx)
                m = np.zeros((h * S, w * S), np.uint8)
                q = np.round((p - [xx, yy]) * S * 16).astype(np.int32)
                cv2.polylines(m, [q], cerrado, 255, max(1, round(grosor * s.e * S)), cv2.LINE_AA, 4)
                if m.any():
                    s.tinta(cv2.resize(m, (w, h), interpolation=cv2.INTER_AREA), color, f, (xx, yy))

    def papelito(s, caja, color=(247, 241, 226)):
        """Rectángulo de papel pegado, con sombra suave. caja: cuatro esquinas en mm."""
        (x0, y0), _, (x1, y1), _ = [(round(a * s.e), round(b * s.e)) for a, b in caja]
        g = round(4 * s.e)
        m = np.zeros((y1 - y0 + 2 * g, x1 - x0 + 2 * g), np.uint8)
        m[g:-g, g:-g] = 255
        z = cv2.GaussianBlur(np.roll(m, (round(.7 * s.e), round(.45 * s.e)), (0, 1)), (0, 0), .7 * s.e)
        s.tinta(z, (110, 96, 82), .5, (x0 - g, y0 - g))
        L, _ = s.ventana(x0, y0, x1 - x0, y1 - y0)
        s.a[L] = np.clip(np.float32(color) + s.rng.standard_normal((y1 - y0, x1 - x0, 1)) * 1.2, 0, 255).astype(np.uint8)

    def emblema(s, x, y, lado, color=(34, 30, 27)):
        """Emblema de Art Galápagos (SVG de trazos): centro (x, y) mm."""
        S = 4
        n = round(lado * s.e) * S
        svg = open(EMBLEMA).read()
        vb = [float(v) for v in re.search(r'viewBox="([^"]+)"', svg).group(1).split()]
        m = np.zeros((n, n), np.uint8)
        for d in re.findall(r'<path[^>]* d="([^"]+)"', svg):
            polis, cur = [], []
            for op, a in re.findall(r'([MLCQZz])([^MLCQZz]*)', d):
                v = np.array([float(q) for q in re.findall(r'-?[\d.]+', a)]).reshape(-1, 2) if op not in "Zz" else None
                if op == "M":
                    if len(cur) > 2: polis.append(np.array(cur))
                    cur = list(v)
                elif op == "L":
                    cur += list(v)
                elif op in "CQ":
                    g = 3 if op == "C" else 2
                    u = np.linspace(0, 1, 13)[1:, None]
                    for i in range(0, len(v), g):
                        p0, q = cur[-1], v[i:i + g]
                        cur += list((1-u)**3*p0+3*(1-u)**2*u*q[0]+3*(1-u)*u*u*q[1]+u**3*q[2] if g == 3 else (1-u)**2*p0+2*(1-u)*u*q[0]+u*u*q[1])
                else:
                    if len(cur) > 2: polis.append(np.array(cur))
            if len(cur) > 2 and (not polis or not np.array_equal(polis[-1], np.array(cur))): polis.append(np.array(cur))
            t = np.zeros_like(m)
            cv2.fillPoly(t, [np.round((q - vb[:2]) / vb[2] * n * 16).astype(np.int32) for q in polis], 255, cv2.LINE_AA, 4)
            m = np.maximum(m, t)
        s.tinta(cv2.resize(m, (n // S, n // S), interpolation=cv2.INTER_AREA), color, 1, (round(x * s.e - n / S / 2), round(y * s.e - n / S / 2)))

    def guarda(s, ruta, vista=None):
        im = Image.fromarray(s.a)
        if vista:
            im.thumbnail((vista, vista), Image.LANCZOS)
        im.save(ruta)


def desglose(svg=EMBLEMA):
    return open(svg).read()[:600]
