# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""El relieve esculpido como objeto: STL para imprimir en 3D y vaciar en yeso.

Parte de las alturas de la ronda 3 (la aprobada, `esculpido.py --px 1800`), las mismas cifras, y solo las
adapta al yeso: detalle mínimo de 0,8 mm, pendiente máxima, placa algo más gruesa y sello legible.
Triángulos, comprobaciones y escritura salen de la carpeta `relieve-stl` (malla.py, comprobar.py, alturas.py), la
misma de las calderas. Si no está en esta rama, se indica con RELIEVE_STL=/ruta/a/relieve-stl.

    .venv/bin/python -I esculpido_stl.py SALIDA [exacta 200 300 400 guia color200 color300]
"""
import json
import os
import pathlib
import sys

import contourpy
import numpy as np
from manifold3d import Manifold, Mesh, triangulate
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage as ndi
from shapely.geometry import Polygon
from skimage.morphology import skeletonize

AQUI = pathlib.Path(__file__).resolve().parent
MALLAS = next((c for c in (pathlib.Path(os.environ.get("RELIEVE_STL", "/no")), AQUI.parents[1] / "arte-mapas" / "relieve-stl",
                          AQUI.parents[1] / "laminas" / "relieve-stl") if (c / "malla.py").exists()), None)
if MALLAS is None:
    sys.exit("Falta la carpeta relieve-stl (malla.py, comprobar.py, alturas.py): indícala con RELIEVE_STL=…")
sys.path[:0] = [str(AQUI), str(MALLAS)]
import esculpido as E  # noqa: E402
import malla as M  # noqa: E402
from alturas import DETALLE, PENDIENTE, limita  # noqa: E402
from comprobar import comprueba, lee  # noqa: E402

N_APROBADA = 1574                       # ancho en celdas de la ronda 3
SIMP = (.00003, .0004, .0002, .0007, .0001, .001, .0015)     # mm: solo quita astillas; se prueban en orden hasta que la malla sale limpia
LABIO = 1.0                             # mm: pared recta (2° de salida) por debajo del canto redondeado
TD = np.tan(np.radians(M.DESMOLDEO))
# lado: celda (mm), grosor mínimo, sello (aumento, ancho mínimo del trazo, ¿lleva el año?)
TAM = {200: (.125, 4.0, 1.50, .60, False), 300: (.16, 5.0, 1.15, .65, False), 400: (.20, 6.0, 1.0, .75, True)}
CORTE_X, CORTE_O, CORTE_E = 188.2, 189.0, 170.4         # mm desde la esquina noroeste en la pieza de 400


def partes():
    f = E.TRAB / "esc_1800_partes.npz"
    if not f.exists():
        E.esculpir(N_APROBADA, "1800", partes=True)
    d = dict(np.load(f))
    aprobada = E.TRAB / "esc_1800_h.npy"
    if aprobada.exists():
        assert np.array_equal(np.load(aprobada), d["h"]), "las alturas ya no son las de la ronda 3"
    return d


def sello_mm(aum, trazo, anio, mm_placa):
    """El sello dibujado a 0,02 mm por píxel, óvalo de 0,8 mm y ninguna letra más fina que `trazo`. Cobertura 0–1."""
    p = .02
    W, H = 96 * mm_placa * aum / p, (34 if anio else 27) * mm_placa * aum / p
    w, h = int(W), int(H)
    im = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(im)
    g = int(.8 / p)
    d.rounded_rectangle([2, 2, w - 3, h - 3], radius=h // 2, outline=255, width=g)
    m = np.zeros((h, w), bool)

    def linea(txt, fuente, tam, y, ancho, tr):
        """Letra a letra: se engordan solo los trazos finos, sin invadir la letra de al lado."""
        f = ImageFont.truetype(str(E.FUENTES / fuente), int(tam / p))
        av = [f.getlength(c) for c in txt]
        aire = (ancho * w - sum(av)) / (len(txt) - 1)
        x, hueco = (w - ancho * w) / 2, .22 / p
        for q, a in zip(txt, av):
            if q != " ":
                im1 = Image.new("L", (w, h), 0)
                ImageDraw.Draw(im1).text((x, y * h), q, font=f, fill=255, anchor="ls")
                g1 = np.asarray(im1) > 127
                g1 = g1 | (ndi.distance_transform_edt(~skeletonize(g1)) <= tr / 2 / p)
                g1 = ndi.gaussian_filter(g1.astype(np.float32), .07 / p) > .5
                g1[:, :int(x - aire / 2 + hueco)] = False
                g1[:, int(x + a + aire / 2 - hueco):] = False
                np.logical_or(m, g1, out=m)
            x += a + aire
    linea("ART GALÁPAGOS", "OldStandard-Bold.ttf", (9.6 if anio else 9.4) * mm_placa * aum, .57 if anio else .65, .86, trazo)
    if anio:
        linea("MMXXVI", "OldStandard-Regular.ttf", 4.9 * mm_placa * aum, .83, .30, .6 * trazo)     # el año, a 0,5 mm
    return np.maximum(np.asarray(im, np.float32) / 255, m.astype(np.float32)), p


def superficie(d, lado, exacta=False):
    """Alturas en mm sobre una rejilla, función del contorno (>0 dentro) y datos de la pieza."""
    px = float(d["ancho_km"]) / N_APROBADA
    base, f = float(d["base"]), d["dentro_km"].astype(np.float32)
    ny, nx = f.shape
    cs = max(contourpy.contour_generator(z=f).lines(0), key=len)    # contorno en píxeles
    (x0, y0), (x1, y1) = cs.min(0), cs.max(0)
    mm = (lado - 2 * LABIO * TD) / ((x1 - x0) * px)                 # mm por km de maqueta
    c = lado / ((x1 - x0) * 1.0) if exacta else TAM[lado][0]
    paso = px * mm                                                  # mm por píxel de la ronda 3
    m = 64
    W, H = (int(np.ceil(((b - a) * paso + 3) / c / m)) * m for a, b in ((x0, x1), (y0, y1)))
    ox, oy = ((x0 + x1) / 2 - W * c / 2 / paso, (y0 + y1) / 2 - H * c / 2 / paso)
    R, C = np.meshgrid(oy + np.arange(H + 1) * c / paso, ox + np.arange(W + 1) * c / paso, indexing="ij")

    def rej(a, orden=3):
        return ndi.map_coordinates(a, [R, C], order=orden, mode="nearest").astype(np.float32)

    inf = {"mm_por_km": mm, "escala": round(1e6 / mm), "celda_mm": c}
    F = rej(f, 1) if exacta else rej(f)
    gy, gx = np.gradient(F, c)
    dist = F / np.maximum(np.hypot(gx, gy), 1e-6)                   # mm hasta el contorno (fiel cerca de él)
    if exacta:
        Z = rej((d["h"] - base) * mm) + LABIO
        Z = np.maximum(Z, LABIO)
        inf["extra_mm"] = LABIO
        return Z, F, dist, c, inf
    _, grosor, aum, trazo, anio = TAM[lado]
    dentro = f > 0
    # sin la franja del borde, para que el filtro no mezcle el canto con la mesa
    # Detalle mínimo: se quita toda cresta y todo surco de menos de 0,8 mm, pero los escalones siguen nítidos
    # (un desenfoque del mismo ancho borraba las terrazas y la línea de costa).
    k = 2 if paso > .2 else 1
    z = ndi.zoom(((d["relieve"] - base) * mm).astype(np.float32), k, order=1, grid_mode=True, mode="nearest") if k > 1 \
        else (d["relieve"] - base) * mm
    rr = DETALLE / 2 * k / paso
    n = int(np.ceil(rr))
    ii, jj = np.mgrid[-n:n + 1, -n:n + 1]
    disco = np.hypot(ii, jj) <= rr
    ab = lambda a: ndi.grey_dilation(ndi.grey_erosion(a, footprint=disco), footprint=disco)
    ce = lambda a: ndi.grey_erosion(ndi.grey_dilation(a, footprint=disco), footprint=disco)
    z = ndi.gaussian_filter((ab(ce(z)) + ce(ab(z))) / 2, .12 * k / paso)
    if k > 1:
        z = z.reshape(ny, k, nx, k).mean((1, 3))
    # pinceladas: las mismas, ensanchadas a 0,8 mm (0,5 en las grandes; miden centésimas de alto). Su fuerza es la de la malla más la del «bump» (0,03 km)
    t = ndi.gaussian_filter(d["trazos"], (DETALLE if lado == 200 else .5) / 2.355 / paso)
    fuerza = float(np.hypot(d["trazos"][dentro].std(), .03)) * mm
    t *= fuerza / t[dentro].std()
    inf["pincelada_mm"] = round(fuerza, 3)
    extra = max(0.0, grosor - float(z[dentro].min()))
    inf["extra_mm"] = round(extra, 2)
    cruda = rej((d["relieve"] - base) * mm) + extra
    Z = rej(z + t) + extra
    L = np.tan(np.radians(PENDIENTE))
    antes = Z.copy()
    Z = (limita(Z.copy(), L, c, c) - limita(-Z, L, c, c)) / 2       # reparte el recorte: baja crestas y sube fondos
    en = (dist > 8 * mm) & (F > 8)
    inf["recorte_max_mm"] = round(float(np.abs(Z - antes)[en].max()), 2)
    inf["recorte_area_pct"] = round(float((np.abs(Z - antes) > .05)[en].mean() * 100), 2)
    inf["cumbre_original_mm"], inf["cumbre_mm"] = round(float(cruda.max()), 2), round(float(Z.max()), 2)
    # sello: misma esquina y misma hondura que en el render
    ms, p = sello_mm(aum, trazo, anio, mm * float(d["ancho_km"]) / E.PLACA_MM)
    sx, sy, sw, sh = (float(v) * paso for v in d["caja"])
    sx0, sy1 = sx - ox * paso, sy + sh - oy * paso                  # esquina inferior izquierda, en mm de la rejilla
    ms = ndi.gaussian_filter(ms, .07 / p)
    yy = (np.arange(H + 1) * c - (sy1 - ms.shape[0] * p)) / p
    xx = (np.arange(W + 1) * c - sx0) / p
    G = ndi.map_coordinates(ms, np.meshgrid(yy, xx, indexing="ij"), order=1, mode="constant")
    hondo = .9 * mm
    Z -= G * hondo
    inf["sello_mm"] = [round(ms.shape[1] * p, 1), round(ms.shape[0] * p, 1), round(hondo, 2)]
    # canto redondeado del render, hasta el labio
    k = np.clip(F / 7.0, 0, 1)
    Z = LABIO + (Z - LABIO) * np.sqrt(1 - (1 - k) ** 2)
    cerca = np.abs(dist) < 1.0
    # un reborde plano de poco más de una celda: así la pared lo corta limpio, sin astillas
    Z = np.where(cerca, np.minimum(Z, LABIO + L * np.maximum(dist - 1.3 * c, 0)), np.where(F < 0, LABIO, Z)).astype(np.float32)
    Z = np.maximum(limita(Z, L, c, c), LABIO)
    inf["grosor_min_mm"] = round(float(Z[F > 7].min()), 2)
    inf["altura_mm"] = round(float(Z.max()), 2)
    return Z, F, dist, c, inf


def solido(Z, F, dist, c, tol, tope):
    """Bloque con el relieve arriba, recortado por un prisma con el contorno irregular y 2° de salida."""
    H, W = Z.shape
    r = np.random.default_rng(1)
    pinchos = np.where(np.abs(dist) < 2.5 * c, r.uniform(50, 99, Z.shape), 0).astype(np.float32)   # malla fina en el contorno
    plano = np.where(F < 0, LABIO, Z).astype(np.float32)
    i, j, T, tol = M.relieve(plano + pinchos, tol, tope)
    z = Z[i, j]
    V = np.column_stack([j * c, (H - 1 - i) * c, z])
    n = len(V)
    r = np.arange(n)
    sur, este, nor, oes = (r[m] for m in (i == H - 1, j == W - 1, i == 0, j == 0))
    loop = np.concatenate([sur[np.argsort(j[sur])][:-1], este[np.argsort(-i[este])][:-1],
                           nor[np.argsort(-j[nor])][:-1], oes[np.argsort(i[oes])][:-1]])
    k = len(loop)
    ab, s = n + np.arange(k), np.roll(np.arange(k), -1)
    V = np.vstack([V, np.column_stack([V[loop, :2], np.full(k, -.5)]), [[W * c / 2, H * c / 2, -.5]]])
    T = np.vstack([T, np.column_stack([loop, ab, ab[s]]), np.column_stack([loop, ab[s], loop[s]]),
                   np.column_stack([np.full(k, n + k), ab[s], ab])])
    bloque = Manifold(Mesh(V.astype(np.float32), T.astype(np.uint32)))
    assert bloque.status().name == "NoError", bloque.status()
    # contorno
    cs = max(contourpy.contour_generator(z=F).lines(0), key=len)
    P = Polygon(cs * c).simplify(.008).buffer(0)
    q = np.asarray(P.exterior.coords)[:-1]
    g = np.column_stack([ndi.map_coordinates(v, [q[:, 1] / c, q[:, 0] / c], order=1)
                         for v in np.gradient(ndi.gaussian_filter(F, 2), c)[::-1]])
    nor_ = -g / np.linalg.norm(g, axis=1)[:, None]                  # hacia fuera, fila hacia el sur
    q, nor_ = q * [1, -1] + [0, (H - 1) * c], nor_ * [1, -1]
    if Polygon(q).exterior.is_ccw is False:
        q, nor_ = q[::-1], nor_[::-1]
    an = [(0, LABIO * TD), (LABIO + 1, -TD), (200, -TD)]            # (z, cuánto se abre); el dorso queda en z = 0
    k = len(q)
    V = np.vstack([np.column_stack([q + nor_ * e, np.full(k, z)]) for z, e in an])
    s = np.roll(np.arange(k), -1)
    T = []
    for a in (0, k):
        T += [np.column_stack([a + np.arange(k), a + s, a + k + s]), np.column_stack([a + np.arange(k), a + k + s, a + k + np.arange(k)])]
    T += [triangulate([V[:k, :2]])[:, ::-1], triangulate([V[2 * k:, :2]]) + 2 * k]
    prisma = Manifold(Mesh(V.astype(np.float32), np.vstack(T).astype(np.uint32)))
    assert prisma.status().name == "NoError", prisma.status()
    m = bloque ^ prisma
    b = m.bounding_box()
    return m.translate((-b[0], -b[1], -b[2])), tol


def caja_molde(m, simp, cortes=(0, 0)):
    """Molde: la pieza girada media vuelta (no reflejada) dentro de una caja. `cortes`: lado cortado en x e y
    (−1, 0 o 1), que queda abierto y a ras: ahí se apoya el tabique."""
    b = m.bounding_box()
    T = M.FONDO + b[5]
    p = m.rotate((0, 180, 0)).translate((0, 0, T))
    b = p.bounding_box()
    cx, cy = -cortes[0], cortes[1]                                  # al girar, el este pasa al oeste
    lo = [b[0] - (0 if cx < 0 else M.PARED), b[1] - (0 if cy < 0 else M.PARED)]
    hi = [b[3] + (0 if cx > 0 else M.PARED), b[4] + (0 if cy > 0 else M.PARED)]
    caja = Manifold.cube((hi[0] - lo[0], hi[1] - lo[1], T)).translate((lo[0], lo[1], 0))
    r = (caja - p).simplify(simp)
    tab = None
    if any(cortes):                                                 # una «L» que cierra los dos lados cortados
        e, q = M.PARED, 3.0                                         # acaba 3 mm antes que la caja, para caber en 220 mm
        tx = Manifold.cube((e, hi[1] - lo[1] + e - q, T)).translate((lo[0] - e if cx < 0 else hi[0], lo[1] - e if cy < 0 else lo[1] + q, 0))
        ty = Manifold.cube((hi[0] - lo[0] + e - q, e, T)).translate((lo[0] - e if cx < 0 else lo[0] + q, lo[1] - e if cy < 0 else hi[1], 0))
        tab = (tx + ty).simplify(simp)
    return tuple(v.translate((-lo[0], -lo[1], 0)) for v in (r, tab) if v is not None) if tab else (r, None)


def guarda(m, ruta, molde=False, cortes=(0, 0), simp=0.0):
    s = m.to_mesh()
    V, F = np.asarray(s.vert_properties)[:, :3], np.asarray(s.tri_verts).astype(np.int64)
    V = (V - V.min(0)).astype(np.float32)
    if any(cortes):                                                 # los planos de corte, planos de verdad
        for e in (0, 1):
            for v in (np.float32(0), V[:, e].max()):
                V[np.abs(V[:, e] - v) < max(2 * simp, 5e-5), e] = v
    ruta.parent.mkdir(parents=True, exist_ok=True)
    M.escribe_stl(ruta, V, F, f"{ruta.stem} mm. Copernicus GLO-30 + GMRT CC BY 4.0. SOS Galapagos USFQ")
    r = comprueba(str(ruta), molde)
    if molde:                                                       # la salida se mide sin los planos de corte
        t = lee(str(ruta))["v"].astype(np.float64)
        cr = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
        nz = cr[:, 2] / np.linalg.norm(cr, axis=1)
        lo, hi = t.reshape(-1, 3).min(0), t.reshape(-1, 3).max(0)
        hueco = (t[:, :, 2].min(1) > 1e-6) & (np.linalg.norm(cr, axis=1) > 2e-4)    # sin astillas de redondeo
        for e in (0, 1):
            for v in (lo[e], hi[e]):
                hueco &= ~(np.abs(t[:, :, e] - v) < 1e-4).all(1)
        # una cara de menos de 0,0001 mm² es redondeo del formato STL, no un socavado
        abajo = int((nz[hueco] < -1e-9).sum())
        r["astillas_de_redondeo"], r["hueco_mirando_abajo"] = r["hueco_mirando_abajo"] - abajo, abajo
        r["cerrado"] = not (abajo or r["aristas_abiertas"] or r["aristas_repetidas"] or r["caras_repetidas"]
                            or r["caras_sin_area"]) and r["piezas"] == 1 and r["euler"] == 2 and r["volumen_ml"] > 0
        r["desmoldeo_min_grados"] = round(float(np.degrees(np.arcsin(nz[hueco].min()))), 2)
        p = np.degrees(np.arccos(np.clip(nz[hueco], -1, 1)))
        r["pendiente_p999"] = round(float(np.percentile(p[p < 87], 99.9)), 1)
    if r["cerrado"]:
        print(ruta.name, r, flush=True)
    return r


def limpia(m, positivo, molde=None, tabique=None, cortes=(0, 0)):
    """Guarda la pieza y su molde, y los relee del disco; si queda una astilla, repite con otra tolerancia."""
    for s in SIMP:
        p = m.simplify(s)
        sal = {"positivo": guarda(p, positivo, False, cortes, s)}
        if molde:
            mo, ta = caja_molde(p, s, cortes)
            sal["molde"] = guarda(mo, molde, True, cortes, s)
            if ta:
                sal["tabique"] = guarda(ta, tabique)
        if all(v["cerrado"] for v in sal.values()):
            return sal
        print("   astilla con", s, flush=True)
    raise SystemExit(f"{positivo}: no sale limpia")


PARED_COLOR = {200: 3.0, 300: 3.5}      # mm: grosor de la pieza a color, hueca por debajo
CREMA = (226, 224, 212)                 # el yeso que asoma en el canto: también el dorso y el hueco


def color(d, lado, sal, n=4096):
    """La pieza a color para un servicio de impresión 3D: 3MF con textura y OBJ + MTL + JPEG en un ZIP, en mm."""
    import io
    import zipfile
    Z, F, dist, c, inf = superficie(d, lado)
    m, _ = solido(Z, F, dist, c, .015, 700_000)
    # hueco por debajo: el techo queda a `g` mm del relieve en cualquier dirección
    g = PARED_COLOR[lado]
    q = max(1, round(.5 / c))
    dentro = np.where(F > 0, Z, 0)[::q, ::q]
    k = int(np.ceil(g / (c * q)))
    ii, jj = np.mgrid[-k:k + 1, -k:k + 1]
    techo = ndi.grey_erosion(dentro, footprint=ii * ii + jj * jj <= (g / (c * q)) ** 2) - g
    techo = ndi.gaussian_filter(techo, 1.0) - .2
    techo = np.where(techo > 1.0, techo, -1.0).astype(np.float32)
    H, W = (v // 32 * 32 for v in (techo.shape[0] - 1, techo.shape[1] - 1))
    techo = techo[:H + 1, :W + 1]
    techo[[0, -1]] = -1
    techo[:, [0, -1]] = -1
    i, j, T, _ = M.relieve(techo, .05, 120_000)
    cc, alto = c * q, (Z.shape[0] - 1) * c
    V = np.column_stack([j * cc, alto - i * cc, techo[i, j]])
    sur, este, nor, oes = (np.flatnonzero(v) for v in (i == H, j == W, i == 0, j == 0))
    lp = np.concatenate([sur[np.argsort(j[sur])][:-1], este[np.argsort(-i[este])][:-1],
                         nor[np.argsort(-j[nor])][:-1], oes[np.argsort(i[oes])][:-1]])
    b, sg, nv = len(V) + np.arange(len(lp)), np.roll(np.arange(len(lp)), -1), len(V)
    V = np.vstack([V, np.column_stack([V[lp, :2], np.full(len(lp), -3.)]), [[W * cc / 2, alto - H * cc / 2, -3]]])
    T = np.vstack([T, np.column_stack([lp, b, b[sg]]), np.column_stack([lp, b[sg], lp[sg]]),
                   np.column_stack([np.full(len(lp), nv + len(lp)), b[sg], b])])
    macho = Manifold(Mesh(V.astype(np.float32), T.astype(np.uint32)))
    assert macho.status().name == "NoError"
    # `solido` deja la pieza con su esquina en el cero: el macho se mueve igual
    cs = max(contourpy.contour_generator(z=d["dentro_km"].astype(np.float32)).lines(0), key=len)
    cf = max(contourpy.contour_generator(z=F).lines(0), key=len) * c
    off = LABIO * TD
    macizo = m.volume()
    m = m - macho.translate((off - cf[:, 0].min(), off - (alto - cf[:, 1].max()), 0))
    m = max(m.decompose(), key=lambda v: v.volume()).simplify(.002)
    base = f"archipielago-esculpido_{lado}mm_color"
    tmp = E.TRAB / f"{base}.stl"
    rep = guarda(m, tmp)
    assert rep["aristas_abiertas"] == 0 and rep["piezas"] == 1, rep
    t = lee(str(tmp))["v"]
    tmp.unlink()
    V, T = np.unique(t.reshape(-1, 3), axis=0, return_inverse=True)
    T = T.reshape(-1, 3)

    # pintura: la del render, con el sello de esta pieza en lugar del original
    paso = inf["mm_por_km"] * float(d["ancho_km"]) / N_APROBADA     # mm por celda de la ronda 3
    E.REF = (round(N_APROBADA * E.PROP), N_APROBADA)
    _, _, aum, trazo, anio = TAM[lado]

    def sello(shape, px_mm, g_):
        ms, p = sello_mm(aum, trazo, anio, inf["mm_por_km"] * float(d["ancho_km"]) / E.PLACA_MM)
        f = shape[1] / N_APROBADA                                   # celdas de la textura por celda de la ronda 3
        esc = paso / f                                              # mm por píxel de la textura
        im = Image.fromarray((ms * 255).astype(np.uint8)).resize(
            (round(ms.shape[1] * p / esc), round(ms.shape[0] * p / esc)), Image.LANCZOS)
        a = np.asarray(im, np.float32) / 255
        x0, y1 = round(float(d["caja"][0]) * f), round(float(d["caja"][1] + d["caja"][3]) * f)
        lleno = np.zeros(shape, np.float32)
        lleno[y1 - a.shape[0]:y1, x0:x0 + a.shape[1]] = a
        return lleno, (x0, y1 - a.shape[0], a.shape[1], a.shape[0])
    previo, E.sello = E.sello, sello
    E.esculpir(n, f"color{lado}")
    E.sello = previo
    im = Image.open(E.TRAB / f"esc_color{lado}_color.png").convert("RGB")
    ny, nx = round(n * E.PROP), n
    ImageDraw.Draw(im).rectangle([0, 0, 40, 40], fill=CREMA)        # fuera de la pieza: color del dorso
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=96, subsampling=0)
    jpg = buf.getvalue()
    u = (cs[:, 0].min() + (V[:, 0] - off) / paso + .5) / N_APROBADA
    w = 1 - (cs[:, 1].min() + (V[:, 1].max() - V[:, 1] - off) / paso + .5) / E.REF[0]
    uv = np.vstack([np.column_stack([u, w]), [[20 / nx, 1 - 20 / ny]]])
    cr = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]])
    TU = np.where((cr[:, 2] < 0)[:, None], len(V), T)               # lo que mira hacia abajo, color yeso

    def lineas(fmt, a):
        return "\n".join(map(fmt.__mod__, map(tuple, a.tolist()))) + "\n"
    obj = (f"# SOS Galapagos USFQ. Milimetros.\nmtllib {base}.mtl\nusemtl pintura\n" + lineas("v %.4f %.4f %.4f", V)
           + lineas("vt %.6f %.6f", uv) + lineas("f %d/%d %d/%d %d/%d", np.stack([T, TU], -1).reshape(-1, 6) + 1))
    mtl = f"newmtl pintura\nKa 1 1 1\nKd 1 1 1\nKs 0 0 0\nd 1\nillum 1\nmap_Kd {base}.jpg\n"
    with zipfile.ZipFile(sal / f"{base}_obj.zip", "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"{base}.obj", obj)
        zf.writestr(f"{base}.mtl", mtl)
        zf.writestr(f"{base}.jpg", jpg)
    del obj
    modelo = ('<?xml version="1.0" encoding="UTF-8"?>\n<model unit="millimeter" xml:lang="es" '
              'xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02" '
              'xmlns:m="http://schemas.microsoft.com/3dmanufacturing/material/2015/02" requiredextensions="m">\n'
              '<metadata name="Title">Archipielago esculpido. Art Galapagos</metadata>\n<resources>\n'
              '<m:texture2d id="1" path="/3D/Textures/pintura.jpg" contenttype="image/jpeg"/>\n<m:texture2dgroup id="2" texid="1">\n'
              + lineas('<m:tex2coord u="%.6f" v="%.6f"/>', uv) + '</m:texture2dgroup>\n'
              '<object id="3" type="model" pid="2" pindex="0"><mesh><vertices>\n' + lineas('<vertex x="%.4f" y="%.4f" z="%.4f"/>', V)
              + '</vertices><triangles>\n' + lineas('<triangle v1="%d" v2="%d" v3="%d" pid="2" p1="%d" p2="%d" p3="%d"/>', np.hstack([T, TU]))
              + '</triangles></mesh></object>\n</resources>\n<build><item objectid="3"/></build>\n</model>\n')
    R = '<?xml version="1.0" encoding="UTF-8"?>\n<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    with zipfile.ZipFile(sal / f"{base}.3mf", "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", '<?xml version="1.0" encoding="UTF-8"?>\n<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                    '<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/>'
                    '<Default Extension="jpg" ContentType="image/jpeg"/></Types>')
        zf.writestr("_rels/.rels", R + '<Relationship Target="/3D/3dmodel.model" Id="rel0" '
                    'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>')
        zf.writestr("3D/_rels/3dmodel.model.rels", R + '<Relationship Target="/3D/Textures/pintura.jpg" Id="rel1" '
                    'Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dtexture"/></Relationships>')
        zf.writestr("3D/3dmodel.model", modelo)
        zf.writestr("3D/Textures/pintura.jpg", jpg)
    print(base, rep["mm"], rep["triangulos"], "triángulos;", rep["volumen_ml"], "ml de material; maciza,", round(macizo / 1000, 1), flush=True)
    return {"mm": rep["mm"], "triangulos": rep["triangulos"], "volumen_ml": rep["volumen_ml"], "maciza_ml": round(macizo / 1000, 1)}


def guia(sal, px=7000):
    """`guia-de-color`: la pieza pintada como en el render aprobado, desde arriba, con las mismas manchas."""
    import tifffile
    from PIL import ImageCms
    Image.MAX_IMAGE_PIXELS = None
    E.REF = (round(N_APROBADA * E.PROP), N_APROBADA)
    et = f"guia{px}"
    info = E.esculpir(round(px * E.PLACA_MM / E.LIENZO_MM), et)
    png = E.TRAB / f"{et}.png"
    E.renderizar(info, et, px, 160, 3000, "cenital", png)
    im = Image.open(png)
    blanco = Image.new("RGB", im.size, (255, 255, 255))
    blanco.paste(im, mask=im.getchannel("A"))
    mx, my = round(px * .045), round(px * .105)                     # se quita el blanco que sobra alrededor
    blanco = blanco.crop((mx, my, px - mx, px - my))
    icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    tifffile.imwrite(sal / "guia-de-color.tif", np.asarray(blanco), photometric="rgb", compression="zlib", predictor=True,
                     iccprofile=icc, resolution=(300, 300), resolutionunit="INCH")
    blanco.save(sal / "guia-de-color.jpg", quality=96, subsampling=0, dpi=(300, 300), icc_profile=icc)
    print("guía", blanco.size)


def main():
    sal = pathlib.Path(sys.argv[1])
    que = sys.argv[2:] or ["exacta", "200", "300", "400"]
    d = partes()
    rj = E.TRAB / "esculpido_stl_medidas.json"
    res = json.loads(rj.read_text()) if rj.exists() else {}
    for q in que:
        if q.startswith("color"):                                   # color200 o color300
            res[q] = color(d, int(q[5:]), sal)
            json.dump(res, open(rj, "w"), indent=1, ensure_ascii=False)
            continue
        if q == "guia":
            guia(sal)
            continue
        if q == "exacta":
            Z, F, dist, c, inf = superficie(d, 400, True)
            m, tol = solido(Z, F, dist, c, .004, 3_000_000)
            inf["archivos"] = {"exacta": limpia(m, sal / "archipielago-esculpido_400mm_exacta.stl")["positivo"]}
            res[q] = inf
            json.dump(res, open(rj, "w"), indent=1, ensure_ascii=False)
            continue
        lado = int(q)
        Z, F, dist, c, inf = superficie(d, lado)
        np.savez(E.TRAB / f"esculpido_stl_{lado}.npz", Z=Z, F=F, c=c)
        print(inf, flush=True)
        n = f"archipielago-esculpido_{lado}mm"
        ar = inf["archivos"] = {}
        ligero, _ = solido(Z, F, dist, c, .06, 200_000)
        m, inf["tolerancia_mm"] = solido(Z, F, dist, c, .01, 2_000_000)
        ar["ligero"] = limpia(ligero, sal / f"{n}_ligero.stl")["positivo"]
        if lado < 400:
            ar.update(limpia(m, sal / f"{n}_positivo.stl", sal / f"{n}_molde.stl"))
        else:
            ar["positivo"] = limpia(m, sal / f"{n}_positivo.stl")["positivo"]
            sub = sal / f"{n}_losetas"
            alto = m.bounding_box()[4]
            oe = m.split_by_plane((1, 0, 0), CORTE_X)               # (este, oeste)
            for nom, parte, cy, cx in (("noroeste", oe[1], CORTE_O, 1), ("suroeste", oe[1], CORTE_O, 1),
                                       ("noreste", oe[0], CORTE_E, -1), ("sureste", oe[0], CORTE_E, -1)):
                norte = nom.startswith("nor")
                dos = parte.split_by_plane((0, 1, 0), alto - cy)
                r = limpia(dos[0 if norte else 1], *(sub / f"{n}_{nom}_{t}.stl" for t in ("positivo", "molde", "tabique")),
                           cortes=(cx, -1 if norte else 1))
                ar.update({f"{nom}_{t}": v for t, v in r.items()})
        res[q] = inf
        json.dump(res, open(rj, "w"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
