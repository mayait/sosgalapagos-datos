# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Atlas del estudio de refugios y rutas de evacuación en Santa Cruz: mapas generales, temáticos, hojas por barrio y gráficos.

Lee estudios/santa-cruz-evacuacion/capas/ (50_evacuacion_capas.py) y los resúmenes JSON. Escribe PNG en
estudios/santa-cruz-evacuacion/figuras/atlas/ (locales, no van a git) y cifras_atlas.json con cada número dibujado y su origen.

Uso (desde geodatos/): .venv/bin/python -I scripts/51_evacuacion_atlas.py [prefijo de hoja, p. ej. h3]
"""
import importlib.util, json, math, pathlib, sys, textwrap
from collections import defaultdict
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, matplotlib.patheffects as pe, numpy as np, shapely
from matplotlib import font_manager as fm
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.patches import FancyArrowPatch, Patch, PathPatch, Rectangle
from matplotlib.path import Path as MPath
from shapely.geometry import shape, box, Polygon, Point
from shapely.ops import unary_union

ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.dont_write_bytecode = True
_s = importlib.util.spec_from_file_location("capas50", ROOT / "scripts/50_evacuacion_capas.py"); C50 = importlib.util.module_from_spec(_s); _s.loader.exec_module(C50)
B46, utm = C50.B46, C50.utm
EST = ROOT / "estudios/santa-cruz-evacuacion"; CAP = EST / "capas"; FIG = EST / "figuras/atlas"
for f in ("Arial.ttf", "Arial Bold.ttf", "Arial Italic.ttf", "Arial Bold Italic.ttf"):
    q = pathlib.Path("/System/Library/Fonts/Supplemental") / f
    if q.exists(): fm.fontManager.addfont(str(q))
plt.rcParams.update({"font.family": ["Arial", "DejaVu Sans"], "font.size": 7.5, "hatch.linewidth": .5, "hatch.color": "#9a9a9a", "axes.unicode_minus": False})

ROJO, NEGRO, AMBAR, GRIS, CLARO, ROSA = "#E11B22", "#111111", "#F2A900", "#8c8c8c", "#efefec", "#F6C5C7"
A4 = (11.69, 8.27); DPI = 230
FUENTE = "Fuentes: OpenStreetMap (ODbL 1.0), INEC, SNGR, CGREG vía FCD, reportes ciudadanos de 2026 y modelo 2D del 30-oct de SOS Galápagos. DTM 1 m: SGIAR (Vricon/Maxar).\nElaboración: SOS Galápagos · Universidad San Francisco de Quito (USFQ). Coordenadas: UTM 15S. Fecha: "
CORTO = {"RF-01": "Colegio Cazares", "RF-02": "Coliseo: no usar\nhasta comprobar", "RF-03": "Casa de los Mormones", "RF-04": "Estadio de Bellavista", "RF-05": "Cancha Las Palmas", "RF-06": "Polideportivo de Santa Rosa", "RF-07": "U. E. Nacional Galápagos", "RF-08": "Colegio Nacional\n(junto al hospital)",
         "RF-09": "Escuela Galo Plaza", "RF-11": "U. E. San Francisco\nde Asís", "RF-15": "Unidad de Educación\nEspecializada", "RF-16": "U. E. Tomás de Berlanga", "RF-17": "Escuela Caupolicán Marín", "RF-18": "Escuela J. Puebla (El Cascajo)", "RF-19": "Escuela Delia Ibarra", "RF-20": "Escuela El Carmen",
         "RF-22": "Sede U. Central", "RF-23": "Jardín Los Pingüinitos", "RF-26": "Plaza de toros", "RF-30": "Junta Parroquial", "RF-31": "GAD Parroquial", "RF-32": "Iglesia S. Francisco", "RF-36": "Iglesia San Antonio", "RF-37": "Iglesia del Cisne", "RF-38": "Iglesia del Carmen", "RF-39": "Iglesia Hosanna", "RF-42": "Iglesia Universal", "RF-43": "Iglesia Apostólica", "RF-44": "Iglesia Evangélica"}
CIFRAS = []
DUDA = ("no_usar_hasta_comprobar", "agua_reportada_sede_por_confirmar")


def leer(p): return json.loads(pathlib.Path(p).read_text())
def num(x): return f"{int(round(x)):,}".replace(",", " ")


class Datos:
    def __init__(s):
        s.res = leer(EST / "datos/resumen_rutas.json"); s.base = leer(EST / "datos/resumen.json"); s.rc = leer(CAP / "resumen_capas.json"); s.fecha = s.base["fecha_osm"][:10]
        s.c = {f.stem: [(utm(shape(q["geometry"])), q["properties"]) for q in leer(f)["features"]] for f in CAP.glob("*.geojson")}
        s.barrios = [(g, C50.barrio(p["nombre"]), p["nombre"]) for g, p in B46.leer("capas/final/barrios.geojson")]; s.gb = {n: g for g, n, _ in s.barrios}; s.crudo = {n: c for _, n, c in s.barrios}
        s.manz = [g for g, _ in B46.leer("capas/final/manzanas_inec.geojson")]
        s.edif = [utm(shape(f["geometry"])) for f in leer(EST / "datos/edificaciones.geojson")["features"]]
        s.costa = [g for g, _ in B46.leer("capas/osm/islas.geojson")]; e = C50.Estado(); s.e = e; s.red = e.red; s.T = e.T
        s.ref = {p["id"]: (g, p) for g, p in s.c["refugios_evaluados"]}; s.tierra = s.costa
        s.ancho = np.array([1.5 if t["tipo"] in ("primary", "secondary") else 1.0 if t["tipo"] in ("tertiary", "residential", "unclassified", "living_street") else .45 for t in s.T]); s.motor = np.array([t["tipo"] in B46.MOTOR for t in s.T])

    def cifra(s, hoja, texto, archivo, *ruta):
        d = {"resumen_rutas.json": s.res, "resumen.json": s.base, "resumen_capas.json": s.rc}[archivo]
        for k in ruta: d = d[k]
        CIFRAS.append(dict(donde=f"atlas/{hoja}", que=texto, valor=d, archivo=("capas/" if archivo == "resumen_capas.json" else "datos/") + archivo, ruta=list(ruta))); return d


class Mapa:
    """Un panel de mapa con extensión fija, y rótulos que no se pisan."""

    def __init__(s, fig, rect, ext, D, fondo=True, edificios=False, titulo=None, color_titulo=NEGRO):
        s.fig, s.D = fig, D; s.ax = fig.add_axes(rect); W, H = fig.get_size_inches(); r = (rect[2] * W) / (rect[3] * H); x0, y0, x1, y1 = ext; w, h = x1 - x0, y1 - y0
        if w / h < r: d = (h * r - w) / 2; x0 -= d; x1 += d
        else: d = (w / r - h) / 2; y0 -= d; y1 += d
        s.ext = (x0, y0, x1, y1); s.caja = box(*s.ext); a = s.ax; a.set_xlim(x0, x1); a.set_ylim(y0, y1); a.set_xticks([]); a.set_yticks([]); a.set_facecolor("#e3e6e8"); s.mpp = (x1 - x0) / (rect[2] * W * 72)   # metros por punto
        for q in a.spines.values(): q.set_linewidth(.8); q.set_color("#444444")
        s.oc = []
        if titulo: a.set_title(titulo, loc="left", fontsize=9.6, fontweight="bold", color=color_titulo, pad=4)
        if fondo:
            s.poli(D.tierra, fc="white", ec="#777777", lw=.6, z=0)
            s.poli(D.manz, fc=CLARO, ec="none", z=.5)
            if edificios: s.poli(D.edif, fc="#d9d9d5", ec="none", z=1.2)

    def dentro(s, gs): gs = np.asarray(gs, object); return [g for g, k in zip(gs, shapely.intersects(gs, s.caja)) if k] if len(gs) else []

    def poli(s, gs, fc="none", ec="none", lw=.5, z=1, alpha=1, hatch=None, ls="-"):
        for g in s.dentro(gs):
            for p in getattr(g, "geoms", [g]):
                if p.geom_type != "Polygon" or p.is_empty: continue
                v, c = [], []
                for r in (p.exterior, *p.interiors): k = np.asarray(r.coords); v += k.tolist(); c += [MPath.MOVETO] + [MPath.LINETO] * (len(k) - 2) + [MPath.CLOSEPOLY]
                s.ax.add_patch(PathPatch(MPath(v, c), fc=fc, ec=ec, lw=lw, zorder=z, alpha=alpha, hatch=hatch, ls=ls))

    def linea(s, gs, color=NEGRO, lw=1., z=3, ls="-", alpha=1, cap="round"):
        gs = list(gs); lw = np.broadcast_to(lw, len(gs)); L, w = [], []
        for g, a in zip(gs, lw):
            if not g.intersects(s.caja): continue
            for p in getattr(g, "geoms", [g]):
                if p.geom_type == "LineString": L.append(np.asarray(p.coords)[:, :2]); w.append(a)
        if L: s.ax.add_collection(LineCollection(L, colors=color, linewidths=w, zorder=z, linestyles=ls, alpha=alpha, capstyle=cap, joinstyle="round"))

    def calles(s, minimo=.4):
        i = np.flatnonzero(s.D.ancho > minimo); s.linea(s.D.red.gs[i], "#c4c4c0", s.D.ancho[i] * 1.5, 2); s.linea(s.D.red.gs[i], "white", s.D.ancho[i] * .75, 2.1)

    # --- rótulos
    def _libre(s, t, forzar=False, holg=1.0):
        r = s.fig.canvas.get_renderer(); rot = t.get_rotation(); t.set_rotation(0); b = t.get_window_extent(r); t.set_rotation(rot); X, Y = s.ax.transData.transform(t.get_position()); ox, oy = getattr(t, "_dxy", (0, 0)); k = s.fig.dpi / 72
        w, h = b.width / 2 + holg * k, b.height / 2 + holg * k; cx, cy = (b.x0 + b.x1) / 2, (b.y0 + b.y1) / 2; ca, sa = math.cos(math.radians(rot)), math.sin(math.radians(rot)); q = Polygon([(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in ((-w, -h), (w, -h), (w, h), (-w, h))])
        a = s.ax.get_window_extent(r); ok = box(a.x0 + 2, a.y0 + 2, a.x1 - 2, a.y1 - 2).contains(q) and not any(q.intersects(o) for o in s.oc)
        if ok or forzar: s.oc.append(q); return True
        t.remove(); return False

    def ocupar(s, x, y, rad_pt):
        X, Y = s.ax.transData.transform((x, y)); s.oc.append(Point(X, Y).buffer(rad_pt * s.fig.dpi / 72))

    def rotulo(s, x, y, txt, size=6.5, color=NEGRO, peso="normal", rot=0, halo=2.0, estilo="normal", forzar=False, z=20, ha="center", va="center", desp=(0, 0)):
        t = s.ax.annotate(txt, (x, y), xytext=desp, textcoords="offset points", fontsize=size, color=color, fontweight=peso, rotation=rot, ha=ha, va=va, zorder=z, style=estilo, rotation_mode="anchor" if rot else "default", linespacing=1.12, path_effects=[pe.withStroke(linewidth=halo, foreground="white")] if halo else None, annotation_clip=True)
        return s._libre(t, forzar)

    def refugio(s, i, etiqueta=True, tam=8.5):
        """Cuadro negro = propuesto (uno por zona); blanco = otro candidato; rojo con «!» = no usar hasta comprobar; «!» rojo = el modelo lo inunda; aspa gris = hubo agua."""
        g, p = s.D.ref[i]; x, y = g.x, g.y
        if not s.caja.contains(g): return
        pa = p["papel"]; mal = p["lo_inunda_el_modelo"] == "si"
        if pa == "no_proponer": s.ax.plot(x, y, "X", ms=tam * .8, mfc=GRIS, mec="white", mew=.7, zorder=14); s.ocupar(x, y, tam * .5); return
        if pa == "solo_punto_de_encuentro": s.ax.plot(x, y, "^", ms=tam * .8, mfc="white", mec=GRIS, mew=1.1, zorder=14); s.ocupar(x, y, tam * .5); return
        nu = pa == "uno_por_zona"; du = pa in DUDA; t = tam if nu or du or pa == "usado_en_2026" else tam * .72
        s.ax.plot(x, y, "s", ms=t + 2, mfc="white", mec="none", zorder=14); s.ax.plot(x, y, "s", ms=t, mfc=NEGRO if nu else "white", mec=ROJO if du else NEGRO, mew=1.7 if du else 1.2, zorder=15)
        if mal or du: s.ax.text(x, y, "?" if pa == "agua_reportada_sede_por_confirmar" else "!", color="#ff5a5f" if nu else ROJO, fontsize=t * .95, fontweight="bold", ha="center", va="center_baseline", zorder=16)
        s.ocupar(x, y, t * .62)
        if etiqueta: s.D.pend.append((s, i, t))

    def etiquetar_refugios(s, size=6.6):
        for m, i, t in [q for q in s.D.pend if q[0] is s]:
            g, p = s.D.ref[i]; txt = CORTO.get(i, p["nombre"]); nu = p["papel"] in ("uno_por_zona", "usado_en_2026", "no_usar_hasta_comprobar"); d = t * .5 + 3
            for dx, dy, ha, va in ((d, 0, "left", "center"), (-d, 0, "right", "center"), (0, d, "center", "bottom"), (0, -d, "center", "top"), (d, d, "left", "bottom"), (-d, d, "right", "bottom"), (d, -d, "left", "top"), (-d, -d, "right", "top"), (2.6 * d, 2 * d, "left", "bottom"), (-2.6 * d, 2 * d, "right", "bottom"), (2.6 * d, -2 * d, "left", "top"), (-2.6 * d, -2 * d, "right", "top")):
                if s.rotulo(g.x, g.y, txt, size=size if nu else size - .7, peso="bold" if nu else "normal", desp=(dx, dy), ha=ha, va=va, z=22, halo=2.6): break
            else: print("   sin sitio para", i, txt.replace("\n", " "))
        s.D.pend = [q for q in s.D.pend if q[0] is not s]

    def nombres_calles(s, gs_nom, size=5.6, maxn=40, color="#444444", minimo_m=None):
        """gs_nom = {nombre: [geometrías]}. Un rótulo por calle, sobre su trozo más largo y recto dentro del panel."""
        n = 0
        for nom, gs in gs_nom.items():
            if n >= maxn: break
            g = shapely.line_merge(shapely.union_all(gs)).intersection(s.caja); pz = [p for p in getattr(g, "geoms", [g]) if p.geom_type == "LineString" and p.length > 0]; pz.sort(key=lambda p: -p.length)
            for p in pz[:3]:
                nec = len(nom) * size * .5 * s.mpp
                if p.length < nec * 1.0: break
                hecho = False
                for f_ in (.5, .3, .7, .2, .8):
                    a, b = p.interpolate(max(f_ * p.length - nec / 2, 0)), p.interpolate(min(f_ * p.length + nec / 2, p.length)); c = p.interpolate(f_, True); rec = math.dist((a.x, a.y), (b.x, b.y))
                    if rec < nec * .82: continue
                    an = math.degrees(math.atan2(b.y - a.y, b.x - a.x)); an = an - 180 if an > 90 else an + 180 if an < -90 else an
                    if s.rotulo(c.x, c.y, nom, size, color, rot=an, halo=1.8, z=18, ha="center", va="center"): hecho = True; n += 1; break
                if hecho: break

    def flechas(s, g, color=NEGRO, cada_pt=46, z=9, tam=7.5):
        L = g.length; paso = cada_pt * s.mpp; k = max(int(L / paso), 1)
        for j in range(k):
            d = (j + .6) * L / k; a, b = g.interpolate(max(d - 4 * s.mpp, 0)), g.interpolate(min(d + 2 * s.mpp, L))
            if a.distance(b) > 0 and s.caja.contains(b): s.ax.add_patch(FancyArrowPatch((a.x, a.y), (b.x, b.y), arrowstyle="-|>,head_length=.45,head_width=.32", mutation_scale=tam, color=color, lw=0, zorder=z, shrinkA=0, shrinkB=0))

    def escala(s, esquina="ii"):
        an = (s.ext[2] - s.ext[0]) * .2; q = min((50, 100, 200, 250, 500, 1000, 2000), key=lambda v: abs(v - an)); x = s.ext[0] + 9 * s.mpp; y = s.ext[1] + 9 * s.mpp
        s.ax.add_patch(Rectangle((x - 5 * s.mpp, y - 5 * s.mpp), q + 28 * s.mpp, 21 * s.mpp, fc="white", ec="none", alpha=.88, zorder=24)); s.ax.plot([x, x + q], [y, y], color=NEGRO, lw=2.2, zorder=25, solid_capstyle="butt")
        s.ax.text(x + q / 2, y + 3 * s.mpp, f"{q} m" if q < 1000 else f"{q // 1000} km", ha="center", va="bottom", fontsize=6.3, zorder=25); xn = x + q + 13 * s.mpp
        s.ax.annotate("", (xn, y + 14 * s.mpp), (xn, y - 2 * s.mpp), arrowprops=dict(arrowstyle="-|>", color=NEGRO, lw=1), zorder=25); s.ax.text(xn + 4 * s.mpp, y + 3 * s.mpp, "N", fontsize=6.8, fontweight="bold", zorder=25)
        a, b = s.ax.transData.transform((x - 5 * s.mpp, y - 5 * s.mpp)), s.ax.transData.transform((x + q + 23 * s.mpp, y + 16 * s.mpp)); s.oc.append(box(*a, *b))

    def sin_modelo(s, txt=True):
        z = s.caja.intersection(unary_union(s.D.tierra)).difference(s.D.c["dominio_del_modelo"][0][0])
        if z.area < .01 * s.caja.area: return
        s.poli([z], fc="none", ec="#bdbdbd", lw=0, hatch="////", z=2.6); s.linea([s.D.c["dominio_del_modelo"][0][0].boundary], "#777777", .9, 2.7, (0, (4, 3)))
        if txt:
            p = max(getattr(z, "geoms", [z]), key=lambda q: q.area).representative_point(); s.rotulo(p.x, p.y, "SIN MODELO\nno se sabe si hay agua", 7, "#555555", "bold", halo=3)


def ext_de(gs, m=60):
    b = np.array([g.bounds for g in gs]); return b[:, 0].min() - m, b[:, 1].min() - m, b[:, 2].max() + m, b[:, 3].max() + m


def hoja(D, titulo, sub, n=None):
    fig = plt.figure(figsize=A4, dpi=DPI, facecolor="white"); D.pend = []
    fig.add_artist(Rectangle((.028, .925), .006, .052, fc=ROJO, ec="none", transform=fig.transFigure)); fig.text(.041, .957, titulo, fontsize=15, fontweight="bold", va="center"); fig.text(.041, .932, sub, fontsize=9, color="#444444", va="center")
    if n: fig.text(.972, .957, n, fontsize=9, ha="right", color=GRIS, va="center")
    fig.text(.028, .013, FUENTE + D.fecha + ". Ningún sitio está habilitado por figurar aquí: lo decide el COE.", fontsize=5.7, color="#555555", va="bottom", linespacing=1.25); return fig


def guardar(fig, nombre): FIG.mkdir(parents=True, exist_ok=True); fig.savefig(FIG / f"{nombre}.png", dpi=DPI); plt.close(fig); print("  ", nombre, flush=True)


# símbolos de leyenda
def L_(c, lw=2, ls="-", t=""): return Line2D([], [], color=c, lw=lw, ls=ls, label=t)
def P_(fc, t, ec="none", h=None): return Patch(fc=fc, ec=ec, hatch=h, label=t, lw=.6)
def S_(m, fc, ec, t, ms=7, mew=1.2): return Line2D([], [], marker=m, ls="", mfc=fc, mec=ec, ms=ms, mew=mew, label=t)
REFS_LEY = [S_("s", NEGRO, NEGRO, "Propuesto para su zona, por comprobar"), S_("s", "white", NEGRO, "Otro candidato, por comprobar"), S_("s", "white", ROJO, "No usar hasta comprobar («?»: sede dudosa)", 7, 1.7), S_("$!$", ROJO, ROJO, "«!» el modelo inunda ese sitio", 5, .4), S_("X", GRIS, "white", "Se inundó en 2026: no usar", 7, .7)]


def anchos(p): return .7 + 3.3 * np.sqrt(np.clip(np.asarray(p, float), 0, 900) / 900)


def panel_antes(m, D, bs, refs):
    m.calles(); R = [(g, p) for g, p in D.c["rutas_a_refugio"] if p["personas_antes_del_agua"] >= 5]
    ab = [(g, p) for g, p in R if p["se_corta_en_plan"] == "no"]; co = [(g, p) for g, p in R if p["se_corta_en_plan"] == "si"]
    m.linea([g for g, _ in ab], NEGRO, anchos([p["personas_antes_del_agua"] for _, p in ab]), 6); m.linea([g for g, _ in co], ROJO, anchos([p["personas_antes_del_agua"] for _, p in co]) + .3, 6.2)
    for g, p in D.c["rutas_tipo_por_barrio"]:
        if p["momento"] == "antes_del_agua" and p["barrio"] in bs: m.flechas(g)


def panel_plan(m, D, bs, refs):
    col = {"su propia calle se corta: hay que salir antes": ROSA, "queda aislada sin candidato: hace falta un sitio nuevo": AMBAR}
    for k, c in col.items(): m.poli([g for g, p in D.c["acceso_por_manzana"] if p["en_plan"] == k], fc=c, ec="white", lw=.4, z=.8)
    m.calles(); e, red = D.e, D.red; ap = red.apto["pie"]
    i = np.flatnonzero(e.mod["b_central"] & ~e.obs & ap); m.linea(red.gs[i], ROJO, 1.5, 5, (0, (1.2, 1.2)), cap="butt"); i = np.flatnonzero(e.obs & ap); m.linea(red.gs[i], ROJO, 2.1, 5.2)
    R = [(g, p) for g, p in D.c["rutas_a_refugio"] if p["personas_plan"] >= 5 and p["se_corta_en_plan"] == "no"]; m.linea([g for g, _ in R], NEGRO, anchos([p["personas_plan"] for _, p in R]), 6)
    for g, p in D.c["rutas_tipo_por_barrio"]:
        if p["momento"] == "con_agua_plan" and p["barrio"] in bs: m.flechas(g)


def nombres_barrios(m, D, solo=None, size=7.4, color="#6b6b6b", salvo=()):
    for g, n, _ in D.barrios:
        q = g.intersection(m.caja)
        if q.is_empty or n in salvo or (solo and n not in solo): continue
        z = q.buffer(-min(25, .2 * math.sqrt(q.area))); z = q if z.is_empty else z; ps = [q.representative_point(), q.centroid] + [Point(x, y) for x in np.linspace(q.bounds[0], q.bounds[2], 7)[1:-1] for y in np.linspace(q.bounds[1], q.bounds[3], 9)[1:-1]]; ps = [p for p in ps if z.contains(p)]
        for sz in (size, size - 1.2):
            if any(m.rotulo(p.x, p.y, textwrap.fill(n.upper(), 13), sz, color, "bold", halo=2.4, z=19) for p in ps[:60]): break


def calles_en(m, D, gs=None, tipos=None):
    """Nombres de las calles que se ven, primero las de más uso."""
    q = defaultdict(list); w = defaultdict(float); uso = defaultdict(float)
    for g, p in D.c["rutas_a_refugio"]: uso[p["calle"]] = max(uso[p["calle"]], p["personas_antes_del_agua"], p["personas_plan"])
    for t in D.T:
        if t["nombre"] and t["g"].intersects(m.caja) and (tipos is None or t["tipo"] in tipos): q[t["nombre"]].append(t["g"]); w[t["nombre"]] += t["g"].length
    ab = lambda n: n.replace("Avenida ", "Av. ").replace("Avenida", "Av.")
    return {ab(n): q[n] for n in sorted(q, key=lambda n: -(w[n] + 1.5 * uso[n]))}


def leyenda(fig, items, xy, ncol=1, size=6.7, titulo=None, w=None):
    l = fig.legend(handles=items, loc="upper left", bbox_to_anchor=xy, ncol=ncol, fontsize=size, frameon=False, handlelength=2.1, labelspacing=.55, columnspacing=1.4, title=titulo, title_fontsize=size + .6, alignment="left", borderpad=0)
    if titulo: l.get_title().set_fontweight("bold")
    return l


def tabla(fig, filas, cab, x, y, anchos_, alto=.0205, size=6.9):
    """Tabla de texto sencilla en coordenadas de figura; filas de una o más líneas."""
    X = np.r_[x, x + np.cumsum(anchos_)]
    fig.add_artist(Rectangle((x, y - alto), sum(anchos_), alto, fc=NEGRO, ec="none", transform=fig.transFigure))
    for c, a in zip(cab, X): fig.text(a + .004, y - alto / 2, c, fontsize=size - .3, color="white", fontweight="bold", va="center")
    y -= alto
    for k, f in enumerate(filas):
        nl = max(str(c).count("\n") + 1 for c in f); h = alto * (.42 + .62 * nl)
        if k % 2: fig.add_artist(Rectangle((x, y - h), sum(anchos_), h, fc="#f5f5f3", ec="none", transform=fig.transFigure))
        for j, (c, a) in enumerate(zip(f, X)): fig.text(a + .004, y - h / 2, c, fontsize=size, va="center", fontweight="bold" if j == 0 else "normal", linespacing=1.05)
        y -= h
    fig.add_artist(Line2D([x, x + sum(anchos_)], [y, y], color="#999999", lw=.6, transform=fig.transFigure)); return y


# ---------------------------------------------------------------- hojas por barrio
HOJAS = [("h1", "La Cascada y Las Orquídeas", ["La Cascada", "Las Orquídeas"], ["RF-02"], "Con agua no queda camino a pie a ningún candidato en el escenario de planificación: hay que salir antes. El coliseo queda más cerca y se usó en 2026,\npero el modelo lo inunda y hay un antecedente de 1982-83: no se manda a nadie allí hasta comprobar cota y marcas de agua."),
         ("h2", "La Unión y Los Cactus", ["La Unión", "Los Cactus"], ["RF-02", "RF-01", "RF-07"], "La parte ámbar queda como una isla: se puede caminar dentro, pero no hay refugio confirmado.\nUna parte no tiene ningún candidato y otra solo llega al coliseo, que no se debe usar hasta comprobarlo."),
         ("h3", "Escalesia y Los Arrayanes", ["Escalesia", "Los Arrayanes"], ["RF-03"], "Quien vive hacia José de Villamil conserva un camino a la Casa de los Mormones, sin comprobar todavía. El resto tiene que salir antes."),
         ("h4", "El Edén, Matazarnos y Pelican Bay", ["El Edén", "Matazarnos", "Pelican Bay"], ["RF-03", "RF-11", "RF-23", "RF-09"], "El barrio se parte en dos por las calles que bajan con agua. El candidato depende de en qué lado estás: no cruces la corriente para llegar a otro."),
         ("h5", "El Mirador, Pampas Coloradas y Las Acacias", ["El Mirador", "Pampas Coloradas", "Las Acacias"], ["RF-01", "RF-39", "RF-15", "RF-43"], "El Colegio Cazares fue el refugio principal en 2026, pero el modelo le pone agua. Por eso, con agua, el cálculo manda a la Iglesia Hosanna, que no consta\ncomo refugio en 2026. Antes de cambiar nada hay que medir marcas y cota en el colegio.\nLa manzana rosada del estadio Pampas Coloradas se cuenta en El Mirador."),
         ("h6", "El Bosque, Miramar, Parque Artesanal y Tomás de Berlanga", ["El Bosque", "Miramar", "Parque Ecológico Artesanal", "Tomás de Berlanga"], ["RF-16"], "Curva Brava y las encañadas parten esta zona. El Bosque quedó aislado el 21-nov y dentro no hay ningún candidato."),
         ("h7", "Bellavista", ["Central (Bellavista)", "Gordon Wolf", "Miconia", "Las Palmas", "13 de Junio"], ["RF-05", "RF-17", "RF-26", "RF-31", "RF-36"], "El 21-nov se desbordó la encañada del estadio y no había paso a la parte alta. El estadio no tiene techo: es punto de encuentro, no refugio.\nLa plaza de toros y la iglesia San Antonio dependen de ese cierre.")]


def hoja_barrio(D, cod, tit, bs, refs, nota, num_):
    fig = hoja(D, tit, "Desde mi casa, ¿a qué refugio puedo ir y por dónde?", f"Hoja {num_}"); W = .462
    usados = set(refs); rt = {(p["barrio"], p["momento"]): p for _, p in D.c["rutas_tipo_por_barrio"]}
    for b in bs:
        for k in ("antes_del_agua", "con_agua_plan"):
            if (b, k) in rt and rt[b, k]["personas_con_este_candidato"] >= 20: usados.add(rt[b, k]["candidato"])
    ext = ext_de([D.gb[b] for b in bs] + [D.ref[r][0].buffer(30) for r in usados], 55); y0 = .287; h = .6
    ms = []
    for k, (x, t, c, fn) in enumerate(((.028, "1 · ANTES DEL AGUA: el camino y la parte que se corta", NEGRO, panel_antes), (.51, "2 · CON AGUA: lo que queda abierto (escenario de planificación)", ROJO, panel_plan))):
        m = Mapa(fig, [x, y0, W, h], ext, D, edificios=True, titulo=t, color_titulo=c); fn(m, D, bs, usados); m.escala()
        m.linea([D.gb[b].boundary for b in bs], "#555555", 1.0, 4, (0, (5, 2.5)))
        if cod == "h6": m.sin_modelo(False)
        for r in D.ref: m.refugio(r, r in usados or D.ref[r][1]["papel"] in ("uno_por_zona", "usado_en_2026", "no_usar_hasta_comprobar"))
        m.etiquetar_refugios(); nombres_barrios(m, D, bs); nombres_barrios(m, D, None, 5.8, "#9a9a9a", bs); m.nombres_calles(calles_en(m, D), 5.5, 34); ms.append(m)
    # tabla
    filas = []
    for b in bs:
        q = D.crudo[b]; tot = D.cifra(cod, f"{b}: personas", "resumen_rutas.json", "por_barrio", q, "personas"); sin = D.cifra(cod, f"{b}: sin candidato alcanzable a pie en plan", "resumen_rutas.json", "por_barrio", q, "sin_refugio_plan_pie"); a = rt.get((b, "antes_del_agua")); c = rt.get((b, "con_agua_plan")); nom = lambda r: CORTO.get(r, r).replace("\n", " ")
        for k, z in (("antes_del_agua", a), ("con_agua_plan", c)):
            if z: CIFRAS.append(dict(donde=f"atlas/{cod}", que=f"{b}: ruta tipo {k}, minutos a pie", valor=z["minutos_a_pie"], archivo="capas/rutas_tipo_por_barrio.geojson", ruta=[b, k, "minutos_a_pie"]))
        t1 = f"{nom(a['candidato'])}: unos {a['minutos_a_pie']} min a pie" if a else "—"; con = tot - sin
        t2 = "Nadie tiene un candidato alcanzable" if con <= 0 else f"{num(sin)} de {num(tot)} sin candidato alcanzable" if sin else "Todos conservan un candidato alcanzable"
        t3 = "Salir antes. No esperar a ver el agua" if con <= 0 or not c else f"Quien pueda: {nom(c['candidato'])}, {c['minutos_a_pie']} min.\nLos demás, salir antes" if sin >= 1 else f"{nom(c['candidato'])}: unos {c['minutos_a_pie']} min"
        filas.append((b, num(tot), t1, t2, t3))
    y = tabla(fig, filas, ("Barrio", "Personas", "Antes del agua, el más cercano", "Con agua (planificación)", "Qué hacer"), .028, .272, (.115, .05, .17, .172, .163), size=6.3)
    fig.text(.028, y - .008, nota, fontsize=6.7, va="top", color=NEGRO, linespacing=1.25, style="italic") if y > .105 else fig.text(.028, .076, nota, fontsize=6.4, va="center", linespacing=1.2, style="italic")
    leyenda(fig, [L_(NEGRO, 2.6, t="Camino al candidato más cercano (más grueso: más gente)"), L_(ROJO, 2.4, t="Calle que se corta: hubo agua o cierre en 2026"), L_(ROJO, 1.6, (0, (1.2, 1.2)), "Calle que se corta solo según el modelo"), P_(ROSA, "Manzanas cuya calle se corta: salir antes"), P_(AMBAR, "Manzanas aisladas, sin candidato"), P_(CLARO, "Manzanas con camino abierto")] + REFS_LEY + [L_("#555555", 1, (0, (5, 2.5)), "Límite de los barrios de la hoja")], (.715, .275), 1, 6.1)
    fig.text(.715, .066, "En el panel 1, el rojo marca la parte del camino que se corta después.\nEl estudio no evalúa quedarse en un segundo piso.", linespacing=1.2, fontsize=5.9, color="#444444"); guardar(fig, f"{cod}_{tit.split(',')[0].split(' y ')[0].lower().replace(' ', '_').replace('ó', 'o').replace('é', 'e')}")


# ---------------------------------------------------------------- mapas generales
PA = ["Central (Puerto Ayora)", "Pelican Bay", "Las Ninfas", "La Alborada", "Las Acacias", "El Edén", "Los Arrayanes", "Escalesia", "La Cascada", "Las Orquídeas", "La Unión", "Matazarnos", "El Mirador", "Los Cactus", "Miraflores", "Pampas Coloradas"]


def decisivo(m, D):
    t = next(t for t in D.T if t["id"] == getattr(C50.R47, "TRAMO_DECISIVO", "T00516")); q = t["g"].interpolate(.5, True); m.ax.plot(q.x, q.y, "D", ms=8, mfc=AMBAR, mec=NEGRO, mew=1.1, zorder=23); m.ocupar(q.x, q.y, 6)


def general_pa(D):
    fig = hoja(D, "Puerto Ayora: qué queda unido y qué queda aislado", "Escenario de planificación, a pie: agua observada en 2026 más el caso central del modelo. Junta horas y eventos distintos: no es la foto de un momento", "Mapa 1")
    m = Mapa(fig, [.028, .075, .665, .835], ext_de([D.gb[b] for b in PA], 30), D); panel_plan(m, D, [], []); m.escala()
    for r in D.ref: m.refugio(r)
    m.etiquetar_refugios(6.8); nombres_barrios(m, D, None, 7.6); m.nombres_calles(calles_en(m, D, tipos=("primary", "secondary", "tertiary", "residential")), 5.4, 30)
    e = D.res["escenarios"]; p = lambda k, a: D.cifra("m01", f"{k}: {a}", "resumen_rutas.json", "escenarios", f"{k}, pie", a); x = .71
    fig.text(x, .893, f"{num(p('plan', 'personas_sin_refugio'))}", fontsize=27, fontweight="bold", color=ROJO, va="top"); fig.text(x, .835, f"de {num(D.cifra('m01', 'población', 'resumen.json', 'demanda', 'personas'))} personas no tienen camino a pie\na un candidato en este escenario. Son dos grupos:", fontsize=8.2, va="top", linespacing=1.25)
    fig.text(x, .775, f"{num(p('plan', 'personas_en_calle_cortada'))}  tienen cortada su propia calle: un sitio\n            nuevo no les sirve si no salen antes.\n{num(p('plan', 'personas_encerradas_en_isla_sin_refugio'))}  pueden caminar, pero en su zona no hay\n            refugio confirmado: hacen falta sitios.", fontsize=7.8, va="top", linespacing=1.35)
    fig.text(x, .672, f"Entre escenarios va de {num(p('b_bajo', 'personas_sin_refugio'))} a {num(p('estres', 'personas_sin_refugio'))}.", fontsize=7.8, va="top", fontweight="bold")
    leyenda(fig, [P_(ROSA, "Su propia calle se corta: salir antes"), P_(AMBAR, "Aislada, sin refugio confirmado"), P_(CLARO, "Con camino abierto a un candidato")], (x, .635), titulo="Manzanas")
    leyenda(fig, [L_(ROJO, 2.4, t="Se corta: hubo agua o cierre en 2026"), L_(ROJO, 1.6, (0, (1.2, 1.2)), "Se corta solo según el modelo"), L_(NEGRO, 2.6, t="Camino al candidato más cercano\n(más grueso: más gente)")], (x, .535), titulo="Calles")
    leyenda(fig, REFS_LEY + [S_("^", "white", GRIS, "Sin techo: solo punto de encuentro"), S_("D", AMBAR, NEGRO, "Cruce que decide el resultado", 6.5, 1)], (x, .425), titulo="Sitios evaluados")
    decisivo(m, D)
    fig.text(x, .235, textwrap.fill("Todos los sitios están por comprobar en campo. El camino negro es el más corto en la red de calles, no una ruta señalizada ni probada. Donde el mapa no marca agua no quiere decir que sea seguro llegar: puede que nadie haya reportado. El estudio no evalúa quedarse en un segundo piso.", 58), fontsize=7, va="top", color="#444444", linespacing=1.3); guardar(fig, "m01_puerto_ayora")


def general_alta(D):
    fig = hoja(D, "De Bellavista a Santa Rosa: el modelo no llega a toda la parte alta", "Escenario de planificación, a pie. En la zona rayada no hay modelo: no significa que esté seca", "Mapa 2")
    m = Mapa(fig, [.028, .40, .944, .505], ext_de([D.gb["Central (Santa Rosa)"], D.gb["24 de Mayo"], D.gb["Los Túneles 1"], D.gb["Tomás de Berlanga"], D.ref["RF-18"][0].buffer(100)], 350), D); m.sin_modelo(False); panel_plan(m, D, [], []); m.escala()
    for r in ("RF-06", "RF-16", "RF-18", "RF-20", "RF-05"): m.refugio(r)
    m.etiquetar_refugios(6.6)
    for n, (lo, la) in {"SANTA ROSA": (-90.4073, -.6455), "BELLAVISTA": (-90.3250, -.6885), "EL CASCAJO": (-90.2718, -.6625), "TOMÁS DE BERLANGA": (-90.3135, -.7135), "EL CARMEN": (-90.3835, -.6700)}.items(): q = D.e.U(lo, la); m.rotulo(q.x, q.y, n, 8, "#333333", "bold", halo=3)
    q = D.e.U(-90.366, -.700); m.rotulo(q.x, q.y, "SIN MODELO: no se sabe si hay agua", 8.5, "#555555", "bold", halo=4); q = D.e.U(-90.345, -.6585); m.rotulo(q.x, q.y, "SIN MODELO", 8.5, "#555555", "bold", halo=4); m.nombres_calles(calles_en(m, D, tipos=("primary", "secondary", "tertiary")), 6, 8)
    m2 = Mapa(fig, [.028, .075, .40, .288], ext_de([D.gb[b] for b in ("Central (Bellavista)", "Gordon Wolf", "Miconia", "Las Palmas", "13 de Junio")], 60), D, titulo="Bellavista"); panel_plan(m2, D, [], []); m2.escala()
    for r in D.ref: m2.refugio(r)
    m2.etiquetar_refugios(6.1); nombres_barrios(m2, D, None, 6.4)
    m3 = Mapa(fig, [.44, .075, .255, .288], ext_de([D.ref[r][0] for r in ("RF-06", "RF-19", "RF-30", "RF-44")], 260), D, titulo="Santa Rosa (sin modelo)"); m3.sin_modelo(False); panel_plan(m3, D, [], []); m3.escala()
    for r in D.ref: m3.refugio(r)
    m3.etiquetar_refugios(6.1)
    leyenda(fig, [L_(ROJO, 2.4, t="Se corta: hubo agua o cierre en 2026"), L_(ROJO, 1.6, (0, (1.2, 1.2)), "Se corta solo según el modelo"), L_(NEGRO, 2.6, t="Camino al candidato más cercano"), P_("white", "Sin modelo: no se sabe", "#999999", "////"), P_(ROSA, "Manzanas cuya calle se corta"), P_(AMBAR, "Manzanas aisladas, sin candidato")] + REFS_LEY + [S_("^", "white", GRIS, "Sin techo: solo punto de encuentro")], (.712, .362), size=6.8); guardar(fig, "m02_bellavista_santa_rosa")


def evidencia(D):
    fig = hoja(D, "Tres clases de evidencia que no se deben mezclar", "Lo que alguien vio, lo que calcula el modelo y lo que sugiere el relieve", "Mapa 3"); ext = ext_de([D.gb[b] for b in PA + ["Tomás de Berlanga", "Miramar", "El Bosque", "Gordon Wolf", "Central (Bellavista)", "Los Túneles 1"]], 60); w = .305
    ms = [Mapa(fig, [.028 + k * (w + .0145), .185, w, .70], ext, D, titulo=t) for k, t in enumerate(("Observado en 2026", "Modelado (30-oct, caso central)", "Susceptibilidad (relieve)"))]
    for m in ms: m.calles(.9); m.escala()
    m = ms[0]; ci = D.c["cierres_observados"]; m.linea([g for g, p in ci if p["certeza"] == "posible"], AMBAR, 1.5, 5); m.linea([g for g, p in ci if p["certeza"] == "observado"], ROJO, 1.9, 6); m.poli([g for g, p in ci if p["tipo"] == "zona sin paso"], fc="none", ec=ROJO, lw=1.1, z=7, ls=(0, (3, 2)))
    for g, p in ci:
        if p["tipo"] == "zona sin paso": q = g.centroid; m.rotulo(g.bounds[0], q.y, {"Estadio de Bellavista": "Estadio de\nBellavista", "Parque Artesanal": "Parque\nArtesanal"}.get(p["lugar"], p["lugar"]), 6.5, ROJO, "bold", desp=(-3, 0), ha="right")
    M = B46.Modelo(); h = M.d["b_central_h"]; tr = ~M.inv; im = np.where(np.nan_to_num(h) >= .1, h, np.nan); x0, y0 = tr * (0, 0); x1, y1 = tr * (h.shape[1], h.shape[0]); cm = matplotlib.colors.ListedColormap(["#c9c9c9", "#8f8f8f", "#4d4d4d", "#000000"]); nr = matplotlib.colors.BoundaryNorm([.1, .5, 1, 2, 10], 4)
    m = ms[1]; m.ax.imshow(im, extent=(x0, x1, y1, y0), cmap=cm, norm=nr, zorder=4, interpolation="nearest", aspect="auto"); m.ax.set_xlim(m.ext[0], m.ext[2]); m.ax.set_ylim(m.ext[1], m.ext[3]); m.sin_modelo(False)
    m = ms[2]; S = B46.leer("capas/dem/santa_cruz_susc_inundacion.geojson"); k = "susceptibilidad"; cs = {"alta": "#6b6b6b", "media": "#a9a9a9", "baja": "#dadada"}
    for n, c in reversed(cs.items()): m.poli([g for g, p in S if str(p[k]).lower().startswith(n)], fc=c, z=1.5)
    for m in ms:
        for n in ("La Cascada", "Tomás de Berlanga", "Miramar"): q = D.gb[n].centroid; m.rotulo(q.x, q.y, n, 6.6, "#222222", "bold", halo=2.6)
        q = D.gb["Central (Puerto Ayora)"].centroid; m.rotulo(q.x, q.y, "Puerto Ayora", 6.6, "#222222", "bold", halo=2.6); q = D.gb["Central (Bellavista)"].centroid; m.rotulo(q.x, q.y, "Bellavista", 6.6, "#222222", "bold", halo=2.6)
    leyenda(fig, [L_(ROJO, 2.2, t="Agua en la calle (la fuente nombra el lugar)"), L_(AMBAR, 2, t="Agua posible (ubicación aproximada)"), L_(ROJO, 1.1, (0, (3, 2)), "Zona sin paso según reportes del 21-nov")], (.028, .175)); leyenda(fig, [P_(c, t) for c, t in zip(("#c9c9c9", "#8f8f8f", "#4d4d4d", "#000000"), ("0,1 a 0,5 m de agua", "0,5 a 1 m", "1 a 2 m", "más de 2 m"))] + [P_("white", "Sin modelo: no se sabe", "#999999", "////")], (.348, .175), 2); leyenda(fig, [P_(c, f"Susceptibilidad {n}") for n, c in cs.items()], (.667, .175))
    fig.text(.028, .098, "Donde nadie reportó no se sabe si hubo agua. Lo observado junta varias\nhoras del 21-nov y, en menor medida, el 30-oct y el 2-nov.", fontsize=6.5, color="#444444", va="top"); fig.text(.348, .098, "Celdas de 30 m, más anchas que una calle, sin alcantarillas ni muros.\nEs el máximo de cada celda, no un momento.", fontsize=6.5, color="#444444", va="top"); fig.text(.667, .098, "Sale solo de la forma del terreno: no da profundidad ni velocidad\ny no se usa para cerrar calles.", fontsize=6.5, color="#444444", va="top"); guardar(fig, "m03_evidencia")


def criticos(D):
    fig = hoja(D, "Tramos críticos: las calles que no pueden fallar", "Si además de lo ya cortado se corta una de estas cuadras, más gente se queda sin candidato alcanzable", "Mapa 4"); T = D.c["tramos_criticos"]
    e1 = ext_de([D.gb[b] for b in PA if b not in ("Las Ninfas",)], 10); e2 = ext_de([D.gb[b] for b in ("Parque Ecológico Artesanal", "Miramar", "El Bosque", "Tomás de Berlanga", "Gordon Wolf", "Central (Bellavista)")] + [D.gb["El Mirador"].centroid.buffer(300)], 60)
    ms = [Mapa(fig, [.028, .235, .50, .655], e1, D, titulo="Puerto Ayora"), Mapa(fig, [.54, .235, .255, .655], e2, D, titulo="Corredor Curva Brava–Bellavista")];
    for m in ms:
        m.calles(); red, e = D.red, D.e; i = np.flatnonzero(e.plan & red.apto["pie"]); m.linea(red.gs[i], ROSA, 1.7, 3); m.escala()
        cor = [g for g, p in T if p["grupo"] != "última salida"]; m.linea(cor, NEGRO, 5.2, 4); m.linea(cor, AMBAR, 3.2, 4.1)
        for col, c, z in (("personas_en_auto", NEGRO, 6), ("personas_a_pie", ROJO, 6.5)):
            for g, p in T:
                if p["grupo"] == "última salida" and p[col] >= 50: m.linea([g], c, 1.6 + 3.6 * min(p[col] / 600, 1) + (1.8 if c == NEGRO and p["personas_a_pie"] >= 50 else 0), z)
    tab = {}; pies = []
    for mo, col in (("pie", "personas_a_pie"), ("auto", "personas_en_auto")):
        vis, fl = [], []
        for g, p in sorted((x for x in T if x[1]["grupo"] == "última salida" and x[1][col] >= 50), key=lambda x: -x[1][col]):
            if any(c == p["calle"] and (c != "(sin nombre)" or h.distance(g) < 400) for c, h in vis): continue      # cuadras seguidas de la misma calle: solo la peor
            vis.append((p["calle"], g)); n = f"{'P' if mo == 'pie' else 'A'}{len(fl) + 1}"; q = g.interpolate(.5, True) if g.geom_type == "LineString" else g.centroid; fuera = not any(m.caja.contains(q) for m in ms); CIFRAS.append(dict(donde="atlas/m04", que=f"tramo {n}: {p['calle']}", valor=p[col], archivo="capas/tramos_criticos.geojson", ruta=[p["id_cuadra"], col]))
            for m in ms:
                if not m.caja.contains(q): continue
                qx = q.x + (13 * m.mpp if mo == "auto" and any(c == p["calle"] and h.distance(g) < 5 for c, h in pies) else 0)      # la misma cuadra manda a pie y en auto: marcas lado a lado
                m.ax.plot(qx, q.y, "o", ms=11.5, mfc="white", mec=ROJO if mo == "pie" else NEGRO, mew=1.2, zorder=23); m.ax.text(qx, q.y, n, fontsize=5.8, fontweight="bold", ha="center", va="center_baseline", zorder=24); m.ocupar(qx, q.y, 7)
            e = p["escenario_a_pie" if mo == "pie" else "escenario_en_auto"]; fl.append((f"{n}  {p['calle'].replace('Avenida', 'Av.').replace('(sin nombre)', 'Calle sin nombre')}" + (" *" if fuera else ""), p["barrio"], num(p[col]), num(p["personas_en_auto" if mo == "pie" else "personas_a_pie"]), {"plan": "planificación", "obs_21nov": "observado 21-nov"}[e]))
            if len(fl) == 6: break
        tab[mo] = fl; pies = pies or vis
    q = D.e.U(*C50.R47.CORTES_RELATO["Curva Brava"][:2]); ms[1].ax.plot(q.x, q.y, "D", ms=7, mfc=ROJO, mec="white", mew=1, zorder=22); ms[1].rotulo(q.x, q.y, "Curva Brava:\ncerrada el 21-nov", 7, ROJO, "bold", desp=(9, 0), ha="left", halo=3)
    for m in ms: nombres_barrios(m, D, None, 6.6); m.nombres_calles(calles_en(m, D, tipos=("primary", "secondary", "tertiary", "residential")), 5.4, 22)
    for k, (mo, t, o) in enumerate((("pie", "Últimas salidas A PIE", "En auto"), ("auto", "Últimas salidas EN AUTO", "A pie"))): tabla(fig, tab[mo], (t, "Barrio", "Personas", o, "Escenario"), .028 + k * .392, .222, (.13, .1, .046, .038, .066), size=6)
    x = .81; v = D.cifra("m04", "personas sin conexión con el hospital si se corta el corredor en seco", "resumen_rutas.json", "tramos_criticos", "hospital_en_seco", 0, "valor")
    fig.text(x, .888, "El corredor a Bellavista", fontsize=9.5, fontweight="bold", va="top"); fig.text(x, .862, textwrap.fill("La Av. Padre Julio Herrera por Curva Brava no encabeza la lista porque en los escenarios ya está cortada. Es el tramo que más importa mantener:", 40), fontsize=7.3, va="top", linespacing=1.3); fig.text(x, .762, num(v), fontsize=22, fontweight="bold", color=ROJO, va="top"); fig.text(x, .715, textwrap.fill("personas pierden la conexión de un vehículo de emergencia con el hospital si se corta su peor cuadra, aun sin lluvia.", 40), fontsize=7.3, va="top", linespacing=1.3)
    leyenda(fig, [L_(AMBAR, 4, t="Corredor a Bellavista"), L_(ROJO, 4, t="Última salida a pie (P)"), L_(NEGRO, 4, t="Última salida en auto (A)"), L_(ROSA, 2.2, t="Ya cortado en planificación"), S_("o", "white", NEGRO, "Número en la tabla"), S_("D", ROJO, "white", "Curva Brava")], (x, .60), size=7.2, titulo="Leyenda (más grueso: más gente)")
    fig.text(x, .42, textwrap.fill("Personas: las que quedarían sin camino a un candidato si, además de lo ya cortado, se corta esa cuadra. La columna siguiente da el otro modo: lo que es crítico en auto puede no serlo a pie. * Queda fuera de estos recuadros.", 40), fontsize=6.8, va="top", color="#444444", linespacing=1.3); guardar(fig, "m04_tramos_criticos")


def libres(D):
    fig = hoja(D, "Calles que deben quedar libres", "Tres clases que se cuentan por separado. Lo punteado está por verificar: ancho supuesto o agua que solo ve el modelo", "Mapa 5"); K = D.c["calles_libres"]
    e1 = ext_de([D.gb[b] for b in PA if b not in ("Las Ninfas",)], 10); e2 = ext_de([D.gb[b] for b in ("Miramar", "El Bosque", "Tomás de Berlanga", "Gordon Wolf", "Central (Bellavista)", "Los Túneles 1")], 60); col = {"c": ROJO, "a": NEGRO, "b": AMBAR}
    ms = [Mapa(fig, [.028, .075, .525, .815], e1, D, titulo="Puerto Ayora"), Mapa(fig, [.565, .335, .20, .555], e2, D, titulo="Bellavista y Tomás de Berlanga")]
    for m in ms:
        m.calles(); m.escala()
        for c, lw, z in (("c", 2.0, 4), ("a", 2.4, 5), ("b", 4.4, 4.5)):
            m.linea([g for g, p in K if p["clase"] == c and p["estado"] != "por verificar"], col[c], lw, z); m.linea([g for g, p in K if p["clase"] == c and p["estado"] == "por verificar"], col[c], lw, z, (0, (1.1, 1.3)), cap="butt")
        m.linea([g for g, p in K if p["conflicto"] and p["clase"] == "c"], ROSA, 9.5, 3.5)
        for g, p in D.c["botadura_botes"]:
            if m.caja.contains(g): m.ax.plot(g.x, g.y, "o", ms=9, mfc="white", mec=NEGRO, mew=1.5, zorder=20); m.ax.text(g.x, g.y, p["id"][-1], fontsize=6.6, fontweight="bold", ha="center", va="center_baseline", zorder=21); m.ocupar(g.x, g.y, 6)
        nombres_barrios(m, D, None, 6.6); m.nombres_calles(calles_en(m, D, tipos=("primary", "secondary", "tertiary", "residential")), 5.4, 34)
    x = .783; y = .888; k = lambda c, q: D.cifra("m05", f"clase {c}: km {q}", "resumen_capas.json", "calles_libres_km", c, q); f = lambda v: f"{v:.1f}".replace(".", ",")
    for c, t, d in (("a", "Últimas salidas", "Si se bloquean, alguien se queda sin camino. O pasa mucha gente hacia un candidato."), ("b", "Acceso de botes", "Lo que necesita un camión con remolque para llegar al borde del agua y girar."), ("c", "Calles-cauce", "Por ahí baja el agua: un auto aparcado se vuelve un obstáculo que flota.")):
        fig.add_artist(Rectangle((x, y - .013), .022, .011, fc=col[c], ec="none", transform=fig.transFigure)); fig.text(x + .028, y, f"Clase {c}: {t}", fontsize=8.8, fontweight="bold", va="top"); fig.text(x, y - .026, textwrap.fill(d, 46), fontsize=7, va="top", linespacing=1.25); fig.text(x, y - .078, f"{f(k(c, 'total'))} km, de ellos {f(k(c, 'por_verificar'))} por verificar", fontsize=7.6, fontweight="bold", va="top"); y -= .118
    leyenda(fig, [L_(ROSA, 8, t="Conflicto: es salida o acceso de botes\ny a la vez baja el agua"), L_("#444444", 2.4, t="Apoyada en datos"), L_("#444444", 2.4, (0, (1.1, 1.3)), "Por verificar"), S_("o", "white", NEGRO, "Punto de botadura (A, B, C)")], (x, .50), size=7.2); fig.text(.565, .30, textwrap.fill("Medir antes de proponer una ordenanza: el ancho de muchas calles es un supuesto según el tipo de vía. La clase b se justifica por el ancho y el giro que pide un remolque. Los kilómetros son de toda la isla; el mapa muestra las zonas pobladas. Por los tramos en conflicto también baja agua, así que conviene usarlos antes: "+f"{D.cifra('m05', 'km última salida y cauce', 'resumen_capas.json', 'km_en_conflicto_con_calle_cauce', 'ultimas_salidas'):.1f}".replace(".", ",")+" km de la clase a y "+f"{D.cifra('m05', 'km botes y cauce', 'resumen_capas.json', 'km_en_conflicto_con_calle_cauce', 'acceso_de_botes'):.1f}".replace(".", ",")+" km de la b.", 78), fontsize=7.4, va="top", linespacing=1.35, color="#333333"); guardar(fig, "m05_calles_libres")


def botes(D):
    fig = hoja(D, "Botes: dónde podrían entrar al agua", "Zona donde podría flotar un bote inflable cargado y última esquina a la que llega un vehículo, en el nivel máximo", "Mapa 6"); B = D.c["botadura_botes"]; Z = D.c["zonas_navegables"]
    m = Mapa(fig, [.028, .075, .665, .815], ext_de([Z[0][0], D.ref["RF-09"][0].buffer(200), D.e.U(-90.30667, -.74168).buffer(80), D.e.U(-90.313774, -.748261).buffer(60)], 40), D, edificios=True); m.poli([g for g, _ in Z], fc="#bfc5c9", ec="#5d666c", lw=1, z=1.5, alpha=.85); m.calles()
    m.linea([g for g, p in D.c["calles_libres"] if p["clase"] == "b"], AMBAR, 3.6, 5); i = np.flatnonzero(D.e.plan & D.red.apto["emergencia"]); m.linea(D.red.gs[i], ROSA, 1.5, 4); m.escala()
    m.poli([g for g, _ in D.c["indicios_rescate"]], fc="none", ec=NEGRO, lw=1, ls=(0, (2, 2)), z=7)
    for g, p in B: m.ax.plot(g.x, g.y, "o", ms=13, mfc=NEGRO, mec="white", mew=1.4, zorder=20); m.ax.text(g.x, g.y, p["id"][-1], color="white", fontsize=8.5, fontweight="bold", ha="center", va="center_baseline", zorder=21); m.ocupar(g.x, g.y, 8)
    for n, (lo, la) in {k: v[1:] for k, v in C50.R47.BASES.items()}.items():
        q = D.e.U(lo, la); m.ax.plot(q.x, q.y, "P", ms=9, mfc="white", mec=NEGRO, mew=1.2, zorder=20); m.ocupar(q.x, q.y, 6); t = {"MUELLE": "Muelle", "ARMADA": "Armada", "BOMBEROS": "Bomberos", "PNG": "Rampa del\nParque Nacional"}[n]
        any(m.rotulo(q.x, q.y, t, 7.4, NEGRO, "bold", desp=dd, ha=h, va="center", halo=3) for dd, h in (((8, 0), "left"), ((-8, 0), "right"), ((0, 13), "center"), ((0, -13), "center")))
    nombres_barrios(m, D, None, 6.8); m.nombres_calles(calles_en(m, D, tipos=("primary", "secondary", "tertiary", "residential")), 5.6, 30); x = .71
    z = D.cifra("m06", "personas en la zona navegable", "resumen_rutas.json", "botes", "zonas", 0, "personas"); fig.text(x, .888, num(z), fontsize=25, fontweight="bold", color=ROJO, va="top"); fig.text(x, .832, "personas viven en la zona donde un bote\npodría flotar en el nivel máximo.", fontsize=8, va="top", linespacing=1.25)
    y = tabla(fig, [(p["id"][-1], p["calle_seca"], p["barrio"], num(D.cifra("m06", f"{p['id']}: personas más cercanas", "resumen_rutas.json", "botes", "puntos", n, "personas_mas_cercanas")), p["agua"]) for n, (g, p) in enumerate(B)], ("", "Desde la calle", "Barrio", "Personas", "Agua"), x, .775, (.02, .082, .058, .048, .066), size=6.7)
    fig.text(x, y - .018, textwrap.fill("La rampa del Parque Nacional queda sin conexión por calle con estos tres puntos en planificación: conviene mover los botes antes, o tener uno guardado del otro lado.", 56), fontsize=7.6, va="top", fontweight="bold", linespacing=1.3)
    leyenda(fig, [P_("#bfc5c9", "Zona donde flotaría un bote (0,45 m o más,\no inundación observada)", "#5d666c"), S_("o", NEGRO, "white", "Punto de botadura propuesto", 9), S_("P", "white", NEGRO, "Base o rampa", 8), L_(AMBAR, 3.6, t="Acceso que debe quedar libre (clase b)"), L_(ROSA, 2, t="Cortada para vehículo de emergencia o\ncerrada por agua observada"), L_(NEGRO, 1, (0, (2, 2)), "Zona donde alguna fuente sitúa botes o\nkayaks en 2026: indicio, no ruta")], (x, .53), size=7.1)
    fig.text(x, .295, textwrap.fill("Falta comprobar ancho y giro con remolque, pendiente, tendido eléctrico y objetos hundidos. Con menos agua el borde está más adentro. Ninguna fuente dice por qué calles entraron los botes en 2026.", 56), fontsize=7.1, va="top", color="#444444", linespacing=1.3); guardar(fig, "m06_botes")


def certeza(D):
    fig = hoja(D, "Qué tan firme es el resultado", "A pie, al cambiar el escenario y los umbrales de agua que cortan el paso", "Mapa 7"); col = {"sin candidato en todas las pruebas": ROJO, "depende del escenario": AMBAR, "con candidato en todas las pruebas": "#c9c9c4"}
    m = Mapa(fig, [.028, .075, .52, .815], ext_de([D.gb[b] for b in PA], 20), D, titulo="Puerto Ayora"); m2 = Mapa(fig, [.56, .075, .165, .815], ext_de([D.gb[b] for b in ("Parque Ecológico Artesanal", "Miramar", "El Bosque", "Tomás de Berlanga", "Gordon Wolf", "Central (Bellavista)")], 60), D, titulo="Hacia Bellavista")
    for q in (m, m2):
        for k, c in col.items(): q.poli([g for g, p in D.c["acceso_por_manzana"] if p["certeza"] == k], fc=c, ec="white", lw=.4, z=.8)
        q.calles(.9); q.escala(); nombres_barrios(q, D, None, 6.8, "#222222")
    x = .74; y = .885; r = lambda k: D.cifra("m07", k, "resumen_rutas.json", "robustez_a_pie", k)
    for k, c, t in (("sin_refugio_en_todas_las_pruebas", ROJO, "personas se quedan sin camino a un candidato en todas las pruebas, casi siempre porque se corta su propia calle."), ("depende_del_escenario", AMBAR, "personas lo tienen o no según el escenario. Aquí es donde más ayuda la verificación de campo."), ("con_refugio_en_todas_las_pruebas", "#9a9a94", "personas conservan el camino en todas las pruebas. Falta saber si el sitio sirve y si hay plazas.")): fig.text(x, y, num(r(k)), fontsize=22, fontweight="bold", color=c, va="top"); fig.text(x, y - .05, textwrap.fill(t, 46), fontsize=7.4, va="top", linespacing=1.3); y -= .15
    d = D.cifra("m07", "pruebas distintas", "resumen_capas.json", "pruebas_a_pie", "distintas"); fig.text(x, y - .005, textwrap.fill(f"Son {d} pruebas a pie: seis escenarios con agua y umbrales más estrictos o más laxos en cuatro de ellos. No incluyen cambios en la infiltración, que mueven mucho el resultado, ni otros conjuntos de refugios. El color de cada manzana es el de la mayoría de sus habitantes.", 50), fontsize=7, va="top", color="#444444", linespacing=1.3)
    leyenda(fig, [P_(c, k[0].upper() + k[1:]) for k, c in col.items()], (x, .25), size=7.4, titulo="Manzanas"); guardar(fig, "m07_firmeza")


# ---------------------------------------------------------------- gráficos
def graficos(D):
    import csv
    S = list(csv.DictReader(open(EST / "datos/rutas/sensibilidad.csv"))); E = [("b_bajo", "Modelo, caso bajo"), ("b_central", "Modelo, caso central"), ("b_alto", "Modelo, caso alto"), ("obs_21nov", "Observado el 21-nov"), ("plan", "Planificación"), ("estres", "Estrés")]
    fig, ax = plt.subplots(figsize=(7.2, 3.1), dpi=DPI); tot = D.cifra("g1", "población", "resumen.json", "demanda", "personas")
    for i, (e, t) in enumerate(E[::-1]):
        v = D.cifra("g1", f"{e}: sin candidato a pie", "resumen_rutas.json", "escenarios", f"{e}, pie", "personas_sin_refugio"); q = [int(s["personas_sin_refugio"]) for s in S if s["escenario"] == e and s["modo"] == "pie"] + [v]; a, b = min(q), max(q)
        if b > a: ax.plot([a, b], [i, i], color="#bdbdb8", lw=7, solid_capstyle="round", zorder=1); CIFRAS.append(dict(donde="graficos/g1", que=f"{e}: rango de sensibilidad a pie", valor=[a, b], archivo="datos/rutas/sensibilidad.csv", ruta=[e, "pie", "personas_sin_refugio"]))
        c = ROJO if e == "plan" else NEGRO; ax.plot(v, i, "o", ms=8, color=c, zorder=3); ax.text(v, i + .27, num(v), ha="center", va="bottom", fontsize=8, fontweight="bold", color=c)
    ax.set_yticks(range(6), [t for _, t in E[::-1]], fontsize=8.5); ax.set_ylim(-.5, 5.75); ax.set_xlim(0, 9200); ax.set_xticks(range(0, 9001, 1500), [num(x) for x in range(0, 9001, 1500)]); ax.set_xlabel(f"Personas sin candidato alcanzable a pie, de {num(tot)}", fontsize=8.5); ax.grid(axis="x", color="#e5e5e5", lw=.7); ax.set_axisbelow(True)
    for k in ("top", "right", "left"): ax.spines[k].set_visible(False)
    ax.tick_params(length=0); fig.tight_layout(); guardar(fig, "g1_escenarios")
    o = D.res["dinamica"]["orden_de_corte_por_barrio_min_respecto_a_T0"]; gr = defaultdict(list); [gr[v].append(C50.barrio(k)) for k, v in o.items()]; CIFRAS.append(dict(donde="graficos/g2", que="orden de corte por barrio (solo el orden)", valor=[C50.barrio(k) for k in o], archivo="datos/resumen_rutas.json", ruta=["dinamica", "orden_de_corte_por_barrio_min_respecto_a_T0"]))
    fig, ax = plt.subplots(figsize=(7.2, 1.75), dpi=DPI); n = len(gr); ax.set_xlim(-.6, n - .4); ax.set_ylim(-1.35, .75); ax.axis("off"); ax.annotate("", (n - .45, 0), (-.55, 0), arrowprops=dict(arrowstyle="-|>", color=NEGRO, lw=1.6), zorder=1)
    for i, v in enumerate(sorted(gr)): ca = "La Cascada" in gr[v]; ax.plot(i, 0, "o", ms=17, mfc=ROJO if ca else NEGRO, mec="white", mew=2, zorder=3); ax.text(i, 0, str(i + 1), color="white", ha="center", va="center", fontsize=9, fontweight="bold", zorder=4); ax.text(i, -.38, "\n".join(gr[v]), ha="center", va="top", fontsize=7.6, fontweight="bold" if ca else "normal", linespacing=1.2)
    ax.text(-.55, .52, "Se cortan primero", fontsize=8, color="#555555"); ax.text(n - .45, .52, "Se cortan después", fontsize=8, ha="right", color="#555555"); fig.tight_layout(); guardar(fig, "g2_orden_de_corte")


def main():
    D = Datos(); f = sys.argv[1] if len(sys.argv) > 1 else ""; T = {"m01": general_pa, "m02": general_alta, "m03": evidencia, "m04": criticos, "m05": libres, "m06": botes, "m07": certeza, "g": graficos}
    for k, fn in T.items():
        if k.startswith(f) or f.startswith(k): fn(D)
    for n, (cod, *q) in enumerate(HOJAS, 1):
        if cod.startswith(f): hoja_barrio(D, cod, *q, n)
    if not f: (EST / "figuras/cifras_atlas.json").write_text(json.dumps(CIFRAS, ensure_ascii=False, indent=1)); print(len(CIFRAS), "cifras en cifras_atlas.json")


if __name__ == "__main__": main()
