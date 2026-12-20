# Autoría: Universidad San Francisco de Quito (USFQ) · SOS Galápagos · Julián Maya <jamaya@usfq.edu.ec>
# Licencia: Apache-2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Archivos para fresadora CNC (DXF y SVG por capa) y los datos y figuras del PDF de instrucciones.

Sale de la misma geometría que los archivos de láser (salida/geom*/capas.pkl): el corte no cambia,
y aquí se comprueba anillo por anillo contra los SVG de salida/fabricacion*/. Lo único que cambia es el
sello de la cartela, que dice «NOVENTA OESTE» en letras y sin emblema.

Cada capa va en un DXF (R2000, milímetros, «y» hacia arriba, origen en la esquina inferior izquierda) y en
un SVG con las mismas capas de dibujo:
  1_GRABADO_RELLENO     letras, rosa, sello, islotes: grabado en V (cajeado plano de 0,4 mm en lo ancho)
  2_GRABADO_LINEA       curvas de nivel, ecuador, retícula: grabado de línea con fresa en V
  3_GUIA_MONTAJE        huella de la capa de encima y número de capa: quedan tapados al pegar
  4_TALADRO_PASADORES   agujeros de los pasadores (círculos)
  5_CORTE_PIEZAS_SUELTAS  islas, bancos y montes sueltos: la fresa va por fuera
  6_CORTE_HUECOS        huecos del tablero: la fresa va por dentro
  7_CORTE_CONTORNO      el rectángulo del tablero: la fresa va por fuera; aquí van las pestañas
El número es el orden de mecanizado.

Uso: .venv/bin/python -I 08_cnc.py        → salida/cnc/ (archivos, datos.json y figuras)
"""
import importlib.util
import json
import math
import pickle
import re
import subprocess
import sys
from pathlib import Path

import ezdxf
import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.font_manager import FontProperties  # noqa: E402
from matplotlib.patches import PathPatch, Rectangle, Polygon as MPoly  # noqa: E402
from matplotlib.path import Path as MPath  # noqa: E402
from shapely import affinity  # noqa: E402
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, box  # noqa: E402
from shapely.geometry.polygon import orient  # noqa: E402
from shapely.ops import unary_union  # noqa: E402

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import comun as C  # noqa: E402

spec = importlib.util.spec_from_file_location("grabado03", AQUI / "03_grabado.py")
GR = importlib.util.module_from_spec(spec)
spec.loader.exec_module(GR)
GR.MARCA = "NOVENTA OESTE"
GR.SUBMARCA = "MAPAS EN MADERA"
GR.CON_EMBLEMA = False

SAL = C.SALIDA / "cnc"
FIG = SAL / "figuras"
W, H = C.TABLERO
F_TXT = FontProperties(fname=str(C.DESCARGAS / "fuentes" / "Jost-500.ttf"))
TINTA = "#2b2118"
MADERA = "#e3cfa8"
DIAMETROS = [0.8, 1.0, 1.5, 2.0, 3.175]
CAPAS_DXF = [("1_GRABADO_RELLENO", 7), ("2_GRABADO_LINEA", 5), ("3_GUIA_MONTAJE", 8),
             ("4_TALADRO_PASADORES", 3), ("5_CORTE_PIEZAS_SUELTAS", 1), ("6_CORTE_HUECOS", 6),
             ("7_CORTE_CONTORNO", 4)]
ESTILO_SVG = {"1_GRABADO_RELLENO": 'fill="#000000" stroke="none" fill-rule="evenodd"',
              "2_GRABADO_LINEA": 'fill="none" stroke="#0000ff" stroke-width="0.1" stroke-linecap="round" stroke-linejoin="round"',
              "3_GUIA_MONTAJE": 'fill="none" stroke="#ff9900" stroke-width="0.1" stroke-linecap="round" stroke-linejoin="round"',
              "4_TALADRO_PASADORES": 'fill="none" stroke="#00aa00" stroke-width="0.1"',
              "5_CORTE_PIEZAS_SUELTAS": 'fill="none" stroke="#ff0000" stroke-width="0.1" stroke-linejoin="round"',
              "6_CORTE_HUECOS": 'fill="none" stroke="#ff00ff" stroke-width="0.1" stroke-linejoin="round"',
              "7_CORTE_CONTORNO": 'fill="none" stroke="#00aaff" stroke-width="0.1" stroke-linejoin="round"'}
LUGARES = ([(t, lon, lat) for t, lon, lat, *_ in GR.ISLAS_TIERRA + GR.ISLAS_MAR]
           + [("Canal Bolívar", -91.365, -0.255), ("Canal de Santa Fe", -90.215, -0.835)])


def partes(g):
    if g is None or g.is_empty:
        return []
    if g.geom_type == "Polygon":
        return [g]
    if hasattr(g, "geoms"):
        return [p for q in g.geoms for p in partes(q)]
    return []


def lineas(g):
    if g is None or g.is_empty:
        return []
    if g.geom_type in ("LineString", "LinearRing"):
        return [g]
    if g.geom_type == "Polygon":
        return [g.exterior, *g.interiors]
    if hasattr(g, "geoms"):
        return [l for q in g.geoms for l in lineas(q)]
    return []


def esc(g, f):
    return g if f == 1 else affinity.scale(g, f, f, origin=(0, 0))


def redondo(coords):
    return tuple((round(x, 3), round(y, 3)) for x, y in coords)


# ── Archivos ────────────────────────────────────────────────────────────────
def separar(d, k, por_capa, f):
    """Las seis capas de dibujo del tablero k, en milímetros reales."""
    g = esc(d["capas"][k], f)
    pines = [Point(x * f, y * f) for x, y in d["pasadores"]]
    marco = esc(d["paspartu"], f).buffer(-1)
    ext, suel, inte, tal = [], [], [], []
    for p in partes(g):
        p = orient(p, 1.0)
        (ext if p.intersects(marco) else suel).append(p.exterior)
        for an in p.interiors:
            pa = Polygon(an)
            cerca = [q for q in pines if pa.centroid.distance(q) < 0.6]
            if cerca and pa.area < 30 * f * f:
                tal.append((pa.centroid.x, pa.centroid.y, math.sqrt(4 * pa.area / math.pi), an))
            else:
                inte.append(an)
    marcas, textos = GR.montaje(d, k)
    rell = por_capa[k]["rellenos"]
    return dict(capa=g, ext=ext, suel=suel, int=inte, tal=tal,
                relleno=[orient(p, 1.0) for p in partes(esc(rell, f))] if rell is not None else [],
                linea=[l for g2 in por_capa[k]["lineas"] for l in lineas(esc(g2, f))],
                guia=[l for m in marcas for l in lineas(esc(m, f))] + [l for t in textos for l in lineas(esc(t, f))])


def escribir_dxf(s, ruta, titulo):
    doc = ezdxf.new("R2000", setup=False)
    doc.units = ezdxf.units.MM
    doc.header["$INSUNITS"] = 4
    doc.header["$MEASUREMENT"] = 1
    for nombre, color in CAPAS_DXF:
        doc.layers.add(nombre, color=color)
    msp = doc.modelspace()

    def pl(coords, capa, cerrado):
        pts = list(redondo(coords))
        if cerrado and pts[0] == pts[-1]:
            pts = pts[:-1]
        msp.add_lwpolyline(pts, close=cerrado, dxfattribs={"layer": capa})

    for p in s["relleno"]:
        pl(p.exterior.coords, "1_GRABADO_RELLENO", True)
        for an in p.interiors:
            pl(an.coords, "1_GRABADO_RELLENO", True)
    for l in s["linea"]:
        pl(l.coords, "2_GRABADO_LINEA", l.is_ring)
    for l in s["guia"]:
        pl(l.coords, "3_GUIA_MONTAJE", l.is_ring)
    for x, y, dia, _ in s["tal"]:
        msp.add_circle((round(x, 3), round(y, 3)), round(dia / 2, 3), dxfattribs={"layer": "4_TALADRO_PASADORES"})
    for an in s["suel"]:
        pl(an.coords, "5_CORTE_PIEZAS_SUELTAS", True)
    for an in s["int"]:
        pl(an.coords, "6_CORTE_HUECOS", True)
    for an in s["ext"]:
        pl(an.coords, "7_CORTE_CONTORNO", True)
    doc.header["$EXTMIN"] = (0, 0, 0)
    doc.header["$EXTMAX"] = (s["W"], s["H"], 0)
    doc.saveas(ruta)


def svg_d(coords, alto, cerrado):
    pts = [f"{x:.3f},{alto - y:.3f}" for x, y in redondo(coords)]
    return "M" + " L".join(pts) + (" Z" if cerrado else "")


def escribir_svg(s, ruta, titulo, desc):
    w, h = s["W"], s["H"]
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape" '
           f'width="{w:g}mm" height="{h:g}mm" viewBox="0 0 {w:g} {h:g}">',
           f"<title>{titulo}</title>", f"<desc>{desc}</desc>"]
    trozos = {
        "1_GRABADO_RELLENO": [svg_d(an.coords[:-1], h, True) for p in s["relleno"] for an in [p.exterior, *p.interiors]],
        "2_GRABADO_LINEA": [svg_d(l.coords, h, l.is_ring) for l in s["linea"]],
        "3_GUIA_MONTAJE": [svg_d(l.coords, h, l.is_ring) for l in s["guia"]],
        "5_CORTE_PIEZAS_SUELTAS": [svg_d(an.coords[:-1], h, True) for an in s["suel"]],
        "6_CORTE_HUECOS": [svg_d(an.coords[:-1], h, True) for an in s["int"]],
        "7_CORTE_CONTORNO": [svg_d(an.coords[:-1], h, True) for an in s["ext"]],
    }
    for nombre, _ in CAPAS_DXF:
        out.append(f'<g inkscape:groupmode="layer" inkscape:label="{nombre}" id="{nombre}" {ESTILO_SVG[nombre]}>')
        if nombre == "4_TALADRO_PASADORES":
            out += [f'<circle cx="{x:.3f}" cy="{h - y:.3f}" r="{dia / 2:.3f}"/>' for x, y, dia, _ in s["tal"]]
        elif trozos[nombre]:
            out.append(f'<path d="{" ".join(trozos[nombre])}"/>')
        out.append("</g>")
    out.append("</svg>")
    ruta.write_text("\n".join(out))


def anillos_svg_laser(ruta, alto):
    """Anillos del grupo «corte» de un SVG de láser, con la «y» hacia arriba."""
    txt = ruta.read_text()
    d = re.search(r'<g id="corte"[^>]*><path d="([^"]+)"', txt).group(1)
    res = []
    for sub in re.findall(r"M([^MZ]+)Z", d):
        pts = [tuple(float(v) for v in par.split(",")) for par in sub.replace("L", " ").split()]
        res.append(tuple((round(x, 3), round(alto - y, 3)) for x, y in pts))
    return res


def comprobar(s, ruta_dxf, ruta_laser):
    """El corte del DXF es el mismo que el del SVG de láser, anillo por anillo (a 0,001 mm)."""
    alto = s["H"]
    ref = sorted(redondo(an.coords[:-1]) for p in partes(s["capa"]) for an in [p.exterior, *p.interiors])
    laser = sorted(anillos_svg_laser(ruta_laser, alto))
    doc = ezdxf.readfile(ruta_dxf)
    aud = doc.audit()
    msp = doc.modelspace()
    leidos = [tuple((round(x, 3), round(y, 3)) for x, y, *_ in e.get_points()) for e in msp.query("LWPOLYLINE")
              if e.dxf.layer.split("_")[1] == "CORTE"]
    circ = [e for e in msp.query("CIRCLE")]
    pines = sorted(redondo(an.coords[:-1]) for *_, an in s["tal"])
    canon = lambda a: tuple(sorted(a))   # el mismo anillo, sin importar dónde empieza ni el sentido
    iguales_laser = sorted(map(canon, ref)) == sorted(map(canon, laser))
    iguales_dxf = sorted(map(canon, leidos + pines)) == sorted(map(canon, ref))
    largo = (sum(LineString(a + (a[0],)).length for a in leidos)
             + sum(2 * math.pi * e.dxf.radius for e in circ)) / 1000
    return dict(igual_al_laser=iguales_laser, dxf_igual=iguales_dxf, anillos=len(ref), pasadores=len(circ),
                errores_audit=len(aud.errors), corte_m=round(largo, 2))


# ── Fresas ──────────────────────────────────────────────────────────────────
def nombre_lugar(x, y, f, d):
    if Polygon(esc(d["w_recuadro"], f).exterior).buffer(2).contains(Point(x, y)):
        return "recuadro de Darwin y Wolf"
    lon, lat = C.mm_a_geo(x / f, y / f)
    mejor = min(LUGARES, key=lambda t: (t[1] - lon) ** 2 + (t[2] - lat) ** 2)
    dist = math.hypot(mejor[1] - lon, mejor[2] - lat) * 111
    nombre = mejor[0].title() if mejor[0].isupper() else mejor[0]
    return nombre if dist < 25 else f"a {dist:.0f} km de {nombre}"


def perdidas(d, f):
    """Por capa y diámetro: el desperdicio que la fresa no alcanza (ranuras y huecos que quedan sin cortar)."""
    tablero = box(0, 0, W * f, H * f)
    filas, zonas = [], {}
    pines = unary_union([Point(x * f, y * f).buffer(2.5 * f) for x, y in d["pasadores"]])
    for k, g0 in enumerate(d["capas"]):
        g = esc(g0, f).union(pines)            # los pasadores se taladran: no cuentan como hueco perdido
        fila = dict(capa=k + 1)
        for D in DIAMETROS:
            r = D / 2
            cerrada = g.buffer(r, quad_segs=8).buffer(-r, quad_segs=8).intersection(tablero)
            perdido = cerrada.difference(g)
            trozos = [p for p in partes(perdido) if p.area > 0.5]
            huecos = sum(1 for p in partes(g) for an in p.interiors if Polygon(an).difference(cerrada).area < 0.01)
            fila[str(D)] = dict(area=round(sum(p.area for p in trozos), 1), zonas=len(trozos), huecos=huecos)
            for p in trozos:
                zonas.setdefault(str(D), []).append((p.area, k + 1, p.representative_point().x, p.representative_point().y))
        filas.append(fila)
    peores = {}
    for D, lista in zonas.items():
        lista.sort(reverse=True)
        peores[D] = [dict(area=round(a, 1), capa=k, lugar=nombre_lugar(x, y, f, d), x=round(x, 1), y=round(y, 1)) for a, k, x, y in lista[:6]]
    return filas, peores


def trazos_grabado(por_capa, f):
    """Qué parte del relleno grabado es más fina que un ancho dado (lo que una punta de ese ancho no resuelve)."""
    todo = unary_union([esc(c["rellenos"], f) for c in por_capa if c["rellenos"] is not None])
    res = {}
    for w in (0.1, 0.2, 0.3, 0.4):
        r = w / 2
        abierto = todo.buffer(-r, quad_segs=4).buffer(r, quad_segs=4)
        res[str(w)] = round(100 * (1 - abierto.area / todo.area), 1)
    return dict(area_mm2=round(todo.area, 1), porcentaje_mas_fino=res)


# ── Figuras ─────────────────────────────────────────────────────────────────
def parche(g, simpl=0.0, **kw):
    vs, cs = [], []
    for p in partes(g.simplify(simpl) if simpl else g):
        for an in [p.exterior, *p.interiors]:
            c = list(an.coords)
            if len(c) < 3:
                continue
            vs += c
            cs += [MPath.MOVETO] + [MPath.LINETO] * (len(c) - 2) + [MPath.CLOSEPOLY]
    return PathPatch(MPath(vs, cs), **kw) if vs else None


def poner(ax, g, **kw):
    p = parche(g, **kw)
    if p is not None:
        ax.add_patch(p)


def tintes(version):
    import colorsys
    out = []
    for k, t in enumerate(C.TINTES):
        if t is None:
            out.append(None)
            continue
        if version == 1:
            out.append(t)
            continue
        h, s, v = colorsys.rgb_to_hsv(*C.hex_rgb(t))
        dv = (0.04, -0.035, 0.03, -0.04, 0.035, -0.03, 0.04, -0.02)[k % 8]
        dh = (0.006, -0.008, 0.004, -0.006, 0.008, -0.004, 0.006, -0.007)[k % 8]
        r, g, b = colorsys.hsv_to_rgb((h + dh) % 1.0, s * 0.80, min(1.0, v * (1 + dv)))
        out.append("#%02x%02x%02x" % tuple(round(c * 255) for c in (r, g, b)))
    return out


def fig_plana(d, por_capa, ruta, ancho_px=2400, version=1):
    """La pieza vista de frente (sin marco), con los tintes y el grabado: lo que sale del taller."""
    col = tintes(version)
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=ancho_px / (W / 100))
    ax = fig.add_axes([0, 0, 1, 1])
    for k, g in enumerate(d["capas"]):
        poner(ax, g, simpl=0.05, fc=col[k] or MADERA, ec="#3a2414" if k else "none", lw=0.25)
    for k, c in enumerate(por_capa):
        oscuro = k < 6
        tinta = "#eadbc0" if oscuro else "#3a2414"
        if c["rellenos"] is not None:
            poner(ax, c["rellenos"], fc=tinta, ec="none")
        for l in c["lineas"]:
            for li in lineas(l):
                xs, ys = li.xy
                ax.plot(xs, ys, color=tinta, lw=0.25)
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.savefig(ruta)
    plt.close(fig)


def fig_miniatura(d, k, ruta, col):
    fig = plt.figure(figsize=(3.8, 2.8), dpi=170)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.add_patch(Rectangle((0, 0), W, H, fc="#f4f1ec", ec="#9b8f80", lw=0.5, ls=(0, (2, 2))))
    poner(ax, d["capas"][k], simpl=0.3, fc=col or MADERA, ec="#b02020", lw=0.35)
    for x, y in d["pasadores"]:
        ax.add_patch(plt.Circle((x, y), 5, fc="#1a8a1a", ec="none"))
    ax.set_xlim(-4, W + 4)
    ax.set_ylim(-4, H + 4)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.savefig(ruta)
    plt.close(fig)


def fig_despiece(d, ruta, col):
    """Vista axonométrica despiezada: capa 1 abajo, capa 9 arriba."""
    fig = plt.figure(figsize=(7.2, 8.6), dpi=200)
    ax = fig.add_axes([0, 0, 1, 1])
    sep = 120.0

    def tr(g, z):
        g = affinity.affine_transform(g, [1, 0.42, 0, 0.36, 0, z])   # x + 0.42 y, 0.36 y + z
        return g

    for k, g in enumerate(d["capas"]):
        z = k * sep
        gs = g.simplify(0.6)
        # canto: la misma figura bajada 3 mm (exagerado ×3), en marrón
        poner(ax, tr(gs, z - 9), fc="#7a5a3a", ec="none")
        poner(ax, tr(gs, z), fc=col[k] or MADERA, ec="#3a2414", lw=0.3)
        bx = tr(box(0, 0, W, H), z)
        x0, y0 = bx.exterior.coords[1]
        ax.text(x0 + 30, y0 - 10, f"Capa {k + 1}  ·  {C.RANGOS[k]}", fontproperties=F_TXT, fontsize=7.2, color=TINTA, va="center")
    for x, y in d["pasadores"][:4]:
        p0 = tr(Point(x, y), 0)
        p1 = tr(Point(x, y), (len(d["capas"]) - 1) * sep)
        ax.plot([p0.x, p1.x], [p0.y, p1.y], color="#1a8a1a", lw=0.6, ls=(0, (3, 2)))
    ax.set_aspect("equal")
    ax.autoscale_view()
    xl = ax.get_xlim()
    ax.set_xlim(xl[0] - 10, xl[1] + 260)
    ax.axis("off")
    fig.savefig(ruta, transparent=False, facecolor="white")
    plt.close(fig)


def fig_perdidas(d, ruta, zonas):
    """Lo que queda sin cortar con cada fresa (rojo) en las zonas donde más se pierde. zonas: (capa, x, y, título)."""
    fig, axs = plt.subplots(len(zonas), 4, figsize=(11, 3.1 * len(zonas)), dpi=200)
    for fila, (k, cx, cy, tit) in zip(axs, zonas):
        x0, y0, x1, y1 = cx - 24, cy - 16, cx + 24, cy + 16
        g = d["capas"][k - 1].intersection(box(x0 - 5, y0 - 5, x1 + 5, y1 + 5))
        for ax, D in zip(fila, (1.0, 1.5, 2.0, 3.175)):
            r = D / 2
            perdido = g.buffer(r, quad_segs=8).buffer(-r, quad_segs=8).difference(g).intersection(box(x0, y0, x1, y1))
            ax.add_patch(Rectangle((x0, y0), x1 - x0, y1 - y0, fc="#f4f1ec", ec="none"))
            poner(ax, g, fc=C.TINTES[k - 1] or MADERA, ec="#1d3550", lw=0.3)
            poner(ax, perdido, fc="#e0301e", ec="none")
            ax.set_xlim(x0, x1)
            ax.set_ylim(y0, y1)
            ax.set_aspect("equal")
            ax.set_xticks([])
            ax.set_yticks([])
            a = sum(p.area for p in partes(perdido))
            ax.set_title(f"Ø {D:g} mm  ·  sin cortar: {a:.1f} mm²".replace(".", ","), fontproperties=F_TXT, fontsize=8.5, color=TINTA)
            ax.plot([x0 + 3, x0 + 13], [y0 + 3, y0 + 3], color=TINTA, lw=1.5)
            ax.text(x0 + 8, y0 + 4.5, "10 mm", color=TINTA, fontproperties=F_TXT, fontsize=6.5, ha="center")
        fila[0].text(x0 - 3, (y0 + y1) / 2, tit, rotation=90, ha="right", va="center", fontproperties=F_TXT, fontsize=8, color=TINTA)
    fig.tight_layout()
    fig.savefig(ruta)
    plt.close(fig)


def fig_tablero(d, ruta):
    """Tablero con los pasadores acotados y el borde que tapa el marco."""
    fig = plt.figure(figsize=(7.6, 5.9), dpi=200)
    ax = fig.add_axes([0.06, 0.06, 0.9, 0.9])
    ax.add_patch(Rectangle((0, 0), W, H, fc="#efe6d6", ec="#3a2414", lw=0.8))
    p = C.MARCO_PESTANA
    ax.add_patch(Rectangle((p, p), W - 2 * p, H - 2 * p, fc="none", ec="#7a6a5a", lw=0.6, ls=(0, (4, 3))))
    poner(ax, d["capas"][8], simpl=0.4, fc="#e3cfa8", ec="#b02020", lw=0.3, alpha=0.6)
    for i, (x, y) in enumerate(d["pasadores"]):
        ax.add_patch(plt.Circle((x, y), 7, fc="#1a8a1a", ec="none"))
        ax.text(x + (14 if x < W / 2 else -14), y + (14 if y < H / 2 else -14),
                f"P{i + 1}  ({x:.1f} ; {y:.1f})".replace(".", ","), fontproperties=F_TXT, fontsize=7, color="#155e15",
                ha="left" if x < W / 2 else "right", va="bottom" if y < H / 2 else "top")
    ax.annotate("", xy=(0, -14), xytext=(W, -14), arrowprops=dict(arrowstyle="<->", color=TINTA, lw=0.6))
    ax.text(W / 2, -28, f"{W:.0f} mm", ha="center", fontproperties=F_TXT, fontsize=8, color=TINTA)
    ax.annotate("", xy=(-14, 0), xytext=(-14, H), arrowprops=dict(arrowstyle="<->", color=TINTA, lw=0.6))
    ax.text(-28, H / 2, f"{H:.0f} mm", va="center", rotation=90, fontproperties=F_TXT, fontsize=8, color=TINTA)
    ax.text(W / 2, -50, f"Línea de trazos: lo que tapa el galce del marco ({p:g} mm por lado)",
            ha="center", va="top", fontproperties=F_TXT, fontsize=7, color="#5b4a3a")
    ax.annotate("origen (0 ; 0)", xy=(0, 0), xytext=(-40, -30), fontproperties=F_TXT, fontsize=6.5, color=TINTA,
                arrowprops=dict(arrowstyle="->", color=TINTA, lw=0.5))
    ax.set_xlim(-45, W + 10)
    ax.set_ylim(-70, H + 10)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.savefig(ruta)
    plt.close(fig)


def fig_marco(ruta):
    """Sección del listón del marco con el tablero y el fondo (cotas de comun.py)."""
    alto_pila = C.N_CAPAS * C.GROSOR
    cara, pest = C.MARCO_CARA, C.MARCO_PESTANA
    labio, atras = 7.0, 8.0
    fondo_liston = alto_pila + labio + atras
    fig = plt.figure(figsize=(7.4, 4.0), dpi=220)
    ax = fig.add_axes([0.02, 0.02, 0.96, 0.96])
    # listón (x: hacia dentro del cuadro, y: hacia el frente). Cara delantera en y = 0
    lis = Polygon([(0, 0), (cara, 0), (cara, -labio), (cara - pest - 0.5, -labio), (cara - pest - 0.5, -fondo_liston), (0, -fondo_liston)])
    poner(ax, lis, fc="#5b3a22", ec="#2a1a0e", lw=0.8)
    # pila de 9 tableros y fondo
    x_tab = cara - pest
    for k in range(C.N_CAPAS):
        y = -labio - (C.N_CAPAS - k) * C.GROSOR
        ax.add_patch(Rectangle((x_tab, y), 60, C.GROSOR, fc=(C.TINTES[k] or "#e3cfa8"), ec="#3a2414", lw=0.4))
    ax.add_patch(Rectangle((x_tab, -labio - alto_pila - 3), 60, 3, fc="#c9b79a", ec="#3a2414", lw=0.4))
    ax.add_patch(Rectangle((x_tab - 0.5, -labio - alto_pila - 3 - 2), 4, 2, fc="#888", ec="none"))
    def cota(x0, y0, x1, y1, t, dx=0, dy=0, rot=0):
        ax.annotate("", xy=(x0, y0), xytext=(x1, y1), arrowprops=dict(arrowstyle="<->", color=TINTA, lw=0.5))
        ax.text((x0 + x1) / 2 + dx, (y0 + y1) / 2 + dy, t, fontproperties=F_TXT, fontsize=7, color=TINTA, ha="center", va="center", rotation=rot)
    cota(0, 4, cara, 4, f"{cara:g} mm (cara)", dy=3)
    cota(x_tab, -labio + 4, cara, -labio + 4, f"{pest:g}", dy=0, dx=0)
    cota(-5, 0, -5, -fondo_liston, f"{fondo_liston:g} mm", dx=-5, rot=90)
    cota(x_tab + 66, -labio, x_tab + 66, -labio - alto_pila, f"pila {alto_pila:g} mm", dx=8, rot=90)
    cota(cara + 3, 0, cara + 3, -labio, f"{labio:g}", dx=4)
    ax.text(x_tab + 30, -labio - alto_pila - 9, "fondo de 3 mm + puntas o grapas", fontproperties=F_TXT, fontsize=6.8, color=TINTA, ha="center")
    ax.text(x_tab + 30, 6, "frente", fontproperties=F_TXT, fontsize=6.8, color="#6b5a48", ha="center")
    ax.text(x_tab + 64, -labio - alto_pila / 2, "", fontproperties=F_TXT)
    ax.set_xlim(-22, x_tab + 90)
    ax.set_ylim(-fondo_liston - 14, 14)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.savefig(ruta)
    plt.close(fig)


def fig_sello(d, G, ruta):
    """La cartela de abajo con el sello nuevo, para ver que no choca con nada."""
    fig = plt.figure(figsize=(9, 2.2), dpi=250)
    ax = fig.add_axes([0, 0, 1, 1])
    poner(ax, d["capas"][8], fc=MADERA, ec="#b02020", lw=0.3)
    for g, zona in G.rellenos:
        poner(ax, g, fc="#3a2414", ec="none")
    for g, zona in G.lineas:
        for li in lineas(g):
            xs, ys = li.xy
            ax.plot(xs, ys, color="#3a2414", lw=0.4)
    ax.set_xlim(0, W)
    ax.set_ylim(0, 95)
    ax.set_aspect("equal")
    ax.axis("off")
    fig.savefig(ruta)
    plt.close(fig)


def main():
    SAL.mkdir(parents=True, exist_ok=True)
    FIG.mkdir(parents=True, exist_ok=True)
    datos = {}
    for f, suf, carpeta in ((1.0, "", "800x600"), (0.5, "-reducida", "reducida-400x300")):
        d = pickle.load(open(C.SALIDA / f"geom{suf}" / "capas.pkl", "rb"))
        G = GR.componer(d, f)
        _, por_capa = GR.repartir(d, G)
        dest = SAL / carpeta
        dest.mkdir(exist_ok=True)
        filas = []
        for k in range(len(d["capas"])):
            s = separar(d, k, por_capa, f)
            s["W"], s["H"] = W * f, H * f
            rango = re.sub(r"[^0-9a-z]+", "-", C.RANGOS[k].replace("más de", "mas-de").lower()).strip("-")
            base = dest / f"capa-{k + 1:02d}-{rango}"
            titulo = f"Archipiélago de Galápagos · capa {k + 1} de 9 · {C.RANGOS[k]} · Noventa Oeste"
            desc = (f"Noventa Oeste · mapa de madera por capas. Tablero de {W * f:g} × {H * f:g} mm, {C.GROSOR:g} mm de grueso. "
                    f"Milímetros, escala 1:1. Capas: 1 grabado relleno, 2 grabado línea, 3 guía de montaje, 4 taladro, "
                    f"5 corte de piezas sueltas, 6 corte de huecos, 7 contorno del tablero; el número es el orden de mecanizado. Tinte: {C.NOMBRE_TINTE[k]}.")
            escribir_dxf(s, base.with_suffix(".dxf"), titulo)
            escribir_svg(s, base.with_suffix(".svg"), titulo, desc)
            laser = C.SALIDA / f"fabricacion{suf}" / f"capa-{k + 1:02d}-{rango}.svg"
            ok = comprobar(s, base.with_suffix(".dxf"), laser)
            ok.update(capa=k + 1, rango=C.RANGOS[k], contornos=len(s["ext"]), sueltas=len(s["suel"]), huecos=len(s["int"]),
                      pasador_mm=round(float(np.mean([t[2] for t in s["tal"]])), 2) if s["tal"] else None,
                      rellenos=len(s["relleno"]), lineas=len(s["linea"]), guia=len(s["guia"]))
            filas.append(ok)
            print(f"{carpeta} capa {k + 1}: {ok}")
        # PDF 1:1 de todas las capas (una página por tablero, para imprimir plantillas o revisar)
        import pymupdf
        todo = pymupdf.open()
        for svg in sorted(dest.glob("capa-*.svg")):
            pdf = svg.with_suffix(".tmp.pdf")
            subprocess.run(["rsvg-convert", "-f", "pdf", "-o", str(pdf), str(svg)], check=True)
            with pymupdf.open(pdf) as doc:
                todo.insert_pdf(doc)
            pdf.unlink()
        todo.save(dest / "todas-las-capas-1a1.pdf", deflate=True, garbage=3)

        pf, peores = perdidas(d, f)
        datos[carpeta] = dict(factor=f, capas=filas, perdidas=pf, peores=peores,
                              grabado=trazos_grabado(por_capa, f),
                              pasadores=[[round(x * f, 2), round(y * f, 2)] for x, y in d["pasadores"]],
                              piezas_sueltas=[sum(1 for p in partes(esc(g, f)) if not p.intersects(esc(d["paspartu"], f).buffer(-1)))
                                              for g in d["capas"]],
                              menor_pieza_mm2=[round(min((p.area for p in partes(esc(g, f))), default=0), 1) for g in d["capas"]])
        if f == 1:
            for v in (1, 2):
                fig_plana(d, por_capa, FIG / f"pieza-version-{v}.png", version=v)
            for k in range(len(d["capas"])):
                fig_miniatura(d, k, FIG / f"capa-{k + 1:02d}.png", tintes(1)[k])
            fig_despiece(d, FIG / "despiece.png", tintes(1))
            z1, z3 = peores["1.5"][0], peores["3.175"][0]
            fig_perdidas(d, FIG / "perdidas-por-fresa.png",
                         [(z1["capa"], z1["x"], z1["y"], f"capa {z1['capa']} · {z1['lugar']}"),
                          (z3["capa"], z3["x"], z3["y"], f"capa {z3['capa']} · {z3['lugar']}")])
            fig_tablero(d, FIG / "tablero-pasadores.png")
            fig_marco(FIG / "marco-seccion.png")
            fig_sello(d, G, FIG / "cartela.png")
    datos["tintes"] = dict(version1=tintes(1), version2=tintes(2))
    (SAL / "datos.json").write_text(json.dumps(datos, ensure_ascii=False, indent=1))
    print("escrito:", SAL)


if __name__ == "__main__":
    main()
