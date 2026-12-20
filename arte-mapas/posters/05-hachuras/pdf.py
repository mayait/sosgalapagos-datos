# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""PDF vectorial mínimo: capas con nombre, color sRGB por perfil ICC y unidades en milímetros.
También las letras, convertidas a curvas (con su interletraje y sus pares de kerning)."""
import re
import zlib

import numpy as np
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont
from PIL import ImageCms
from shapely.geometry import MultiPoint, Polygon
from shapely.ops import unary_union

PT = 72 / 25.4


def srgb():
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


def rgb(h):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


class PDF:
    def __init__(self, ancho, alto, titulo):
        self.w, self.h, self.titulo, self.capas = ancho, alto, titulo, []

    def capa(self, nombre, color):
        c = Capa(nombre, color)
        self.capas.append(c)
        return c

    def guardar(self, ruta):
        obj = []

        def nuevo(b):
            obj.append(b)
            return len(obj)

        def flujo(d, extra=b""):
            z = zlib.compress(d, 9)
            return nuevo(b"<< /Length %d /Filter /FlateDecode %s>>\nstream\n" % (len(z), extra) + z + b"\nendstream")

        icc = flujo(srgb(), b"/N 3 ")
        ocg, cont = [], []
        ini = flujo(b"q %.8f 0 0 %.8f 0 %.5f cm /CS0 cs /CS0 CS 1 J 1 j\n" % (PT, -PT, self.h * PT))
        for k, c in enumerate(self.capas):
            t = ("\ufeff" + c.nombre).encode("utf-16-be").hex().encode()
            ocg.append(nuevo(b"<< /Type /OCG /Name <%s> >>" % t))
            col = b"%.4f %.4f %.4f" % rgb(c.color)
            cont.append(flujo(b"/OC /C%d BDC q %s sc %s SC\n" % (k, col, col) + "".join(c.ops).encode() + b"Q EMC\n"))
        fin = flujo(b"Q\n")
        refs = b" ".join(b"%d 0 R" % o for o in ocg)
        prop = b" ".join(b"/C%d %d 0 R" % (k, o) for k, o in enumerate(ocg))
        n = len(obj)
        nuevo(b"<< /Type /Catalog /Pages %d 0 R /OCProperties << /OCGs [%s] /D << /Order [%s] /ON [%s] >> >> "
              b"/OutputIntents [<< /Type /OutputIntent /S /GTS_PDFA1 /OutputConditionIdentifier (sRGB) "
              b"/DestOutputProfile %d 0 R >>] >>" % (n + 2, refs, refs, refs, icc))
        nuevo(b"<< /Type /Pages /Kids [%d 0 R] /Count 1 >>" % (n + 3))
        nuevo(b"<< /Type /Page /Parent %d 0 R /MediaBox [0 0 %.4f %.4f] /Contents [%s] /Resources << "
              b"/ColorSpace << /CS0 [/ICCBased %d 0 R] >> /Properties << %s >> >> >>"
              % (n + 2, self.w * PT, self.h * PT, b" ".join(b"%d 0 R" % o for o in [ini] + cont + [fin]), icc, prop))
        inf = nuevo(b"<< /Title <%s> /Author <%s> /Creator (hachuras.py) >>" % tuple(
            ("\ufeff" + t).encode("utf-16-be").hex().encode() for t in (self.titulo, "Art Galápagos")))
        with open(ruta, "wb") as f:
            f.write(b"%PDF-1.6\n%\xe2\xe3\xcf\xd3\n")
            pos = []
            for i, b in enumerate(obj, 1):
                pos.append(f.tell())
                f.write(b"%d 0 obj\n" % i + b + b"\nendobj\n")
            x = f.tell()
            f.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(obj) + 1))
            f.write(b"".join(b"%010d 00000 n \n" % p for p in pos))
            f.write(b"trailer\n<< /Size %d /Root %d 0 R /Info %d 0 R >>\nstartxref\n%d\n%%%%EOF\n"
                    % (len(obj) + 1, n + 1, inf, x))


def _n(v):
    return ("%.3f" % v).rstrip("0").rstrip(".")


class Capa:
    def __init__(self, nombre, color):
        self.nombre, self.color, self.ops = nombre, color, []

    def poligonos(self, lista, grupo=250):
        """Muchos polígonos sueltos, en paquetes de un solo relleno."""
        for a in range(0, len(lista), grupo):
            t = []
            for q in lista[a:a + grupo]:
                pts = [_n(x) + " " + _n(y) for x, y in q]
                t.append(pts[0] + " m " + " l ".join(pts[1:]) + " l h\n")
            self.ops.append("".join(t) + "f\n")

    def superficie(self, g):
        for q in getattr(g, "geoms", [g]):
            if q.geom_type != "Polygon" or q.is_empty:
                continue
            for r in [q.exterior, *q.interiors]:
                pts = [_n(x) + " " + _n(y) for x, y in r.coords[:-1]]
                self.ops.append(pts[0] + " m " + " l ".join(pts[1:]) + " l h\n")
            self.ops.append("f*\n")

    def linea(self, g, grosor):
        self.ops.append("%s w\n" % _n(grosor))
        for q in getattr(g, "geoms", [g]):
            if q.geom_type not in ("LineString", "LinearRing") or q.is_empty:
                continue
            pts = [_n(x) + " " + _n(y) for x, y in q.coords]
            self.ops.append(pts[0] + " m " + " l ".join(pts[1:]) + " l S\n")

    def rect(self, x0, y0, x1, y1, grosor=None):
        self.ops.append(("%s w " % _n(grosor) if grosor else "") + "%s %s %s %s re %s\n" % (
            _n(x0), _n(y0), _n(x1 - x0), _n(y1 - y0), "S" if grosor else "f"))

    def trazado(self, ops, regla="f"):
        t = []
        for o, p in ops:
            t.append(" ".join(_n(v) for q in p for v in q) + " " + o)
        self.ops.append("\n".join(t) + "\n" + regla + "\n")


class Letra:
    def __init__(self, ruta):
        self.f = TTFont(ruta)
        self.gs, self.cmap, self.em = self.f.getGlyphSet(), self.f.getBestCmap(), self.f["head"].unitsPerEm
        self.pares = []
        if "GPOS" in self.f:
            g = self.f["GPOS"].table
            idx = {i for r in g.FeatureList.FeatureRecord if r.FeatureTag == "kern" for i in r.Feature.LookupListIndex}
            for i in sorted(idx):
                for s in g.LookupList.Lookup[i].SubTable:
                    s = getattr(s, "ExtSubTable", s)
                    if s.LookupType == 2:
                        self.pares.append(s)

    def kern(self, a, b):
        for s in self.pares:
            if a not in s.Coverage.glyphs:
                continue
            if s.Format == 1:
                for r in s.PairSet[s.Coverage.glyphs.index(a)].PairValueRecord:
                    if r.SecondGlyph == b:
                        return getattr(r.Value1, "XAdvance", 0) or 0
            else:
                r = s.Class1Record[s.ClassDef1.classDefs.get(a, 0)].Class2Record[s.ClassDef2.classDefs.get(b, 0)]
                v = getattr(r.Value1, "XAdvance", 0) or 0
                if v:
                    return v
        return 0


def texto(letra, cadena, x, y, pt, ancla="m", espacio=0.0, versalita=None, angulo=0.0):
    """Trazados de un texto. `pt` es el cuerpo en puntos; `espacio`, el interletraje en cuerpos.
    Con `versalita`, las minúsculas se dibujan como mayúsculas a esa proporción."""
    mm = pt / PT
    pl, cur, ant = [], 0.0, None
    for ch in cadena:
        k = 1.0
        if versalita and ch.islower():
            ch, k = ch.upper(), versalita
        g = letra.cmap.get(ord(ch))
        if g is None:
            raise ValueError("la letra no tiene «%s»" % ch)
        if ant:
            cur += letra.kern(ant, g) * k / letra.em * mm
        pl.append((g, cur, k))
        cur += (letra.gs[g].width * k / letra.em + espacio) * mm
        ant = g
    cur -= espacio * mm
    dx = {"i": 0, "m": -cur / 2, "f": -cur}[ancla]
    ca, sa = np.cos(np.radians(angulo)), np.sin(np.radians(angulo))
    ops = []
    for g, gx, k in pl:
        e = mm * k / letra.em
        pen = DecomposingRecordingPen(letra.gs)
        letra.gs[g].draw(pen)

        def T(p):
            u, v = gx + dx + p[0] * e, -p[1] * e
            return (x + u * ca + v * sa, y - u * sa + v * ca)
        pos = None
        for o, a in pen.value:
            if o == "moveTo":
                ops.append(("m", [T(a[0])])); pos = a[0]
            elif o == "lineTo":
                ops.append(("l", [T(a[0])])); pos = a[0]
            elif o == "curveTo":
                ops.append(("c", [T(p) for p in a])); pos = a[-1]
            elif o == "qCurveTo":
                a = list(a)
                if a[-1] is None:  # contorno sin puntos sobre la curva
                    a = a[:-1]
                    pos = ((a[-1][0] + a[0][0]) / 2, (a[-1][1] + a[0][1]) / 2)
                    ops.append(("m", [T(pos)])); a.append(pos)
                for i, q in enumerate(a[:-1]):
                    fin = a[-1] if i == len(a) - 2 else ((q[0] + a[i + 1][0]) / 2, (q[1] + a[i + 1][1]) / 2)
                    c1 = (pos[0] + 2 / 3 * (q[0] - pos[0]), pos[1] + 2 / 3 * (q[1] - pos[1]))
                    c2 = (fin[0] + 2 / 3 * (q[0] - fin[0]), fin[1] + 2 / 3 * (q[1] - fin[1]))
                    ops.append(("c", [T(c1), T(c2), T(fin)])); pos = fin
            elif o == "closePath":
                ops.append(("h", []))
    return ops, cur


def hueco(ops, aire):
    """Superficie que rodea a las letras: ahí no entra ningún trazo."""
    formas, act = [], []
    for o, p in ops:
        if o == "m":
            act = []
        act += p
        if o == "h" and len(act) > 2:
            formas.append(MultiPoint(act).convex_hull.buffer(aire * 1.6))
    return unary_union(formas).buffer(-aire * 0.6)


def svg_emblema(ruta, x, y, lado):
    """El emblema de Art Galápagos, pasado tal cual a trazados."""
    s = open(ruta, encoding="utf-8").read()
    sal = []
    for d, attrs in [(m.group(2), m.group(0)) for m in re.finditer(r'<path([^>]*?)\sd="([^"]+)"[^>]*>', s)]:
        e, ops = lado / 400.0, []
        for m in re.finditer(r"([MLCZ])([^MLCZ]*)", d):
            v = [float(q) for q in re.findall(r"-?\d+\.?\d*", m.group(2))]
            p = [(x + v[i] * e, y + v[i + 1] * e) for i in range(0, len(v), 2)]
            if m.group(1) == "C":
                ops += [("c", p[i:i + 3]) for i in range(0, len(p), 3)]
            elif m.group(1) == "Z":
                ops.append(("h", []))
            else:
                ops += [("m" if (m.group(1) == "M" and i == 0) else "l", [q]) for i, q in enumerate(p)]
        sal.append((ops, "f*" if "evenodd" in attrs else "f"))
    return sal
