# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Base espacial del estudio de refugios y rutas de evacuación ante inundaciones en Santa Cruz.

Prepara los insumos del modelo de rutas (no calcula rutas):
  red_vial.geojson          tramos de ≤ 50 m con topología de nodos de OSM, más las vías que solo tiene el IGM
  peligro_tramos.csv        peligro de cada tramo, con prefijo según su origen, SIN mezclar:
                              obs_  observado (reportes, foto aérea, ortofotos, informe de campo)
                              m_    modelo 2D (script 24) por escenario; vacío fuera del dominio, nunca 0
                              sus_  susceptibilidad (HAND, cañadas del GAD, CGREG, drenaje USFQ)
                              der_  llenado topográfico calibrado con lo observado el 21-nov (no es observación)
  cruces_via_quebrada.*     cruces de 16_cruces_quebradas_vias.py más los del drenaje USFQ, con criticidad
  refugios_candidatos.geojson, demanda_viviendas.geojson, demanda_barrios.geojson, edificaciones.geojson
  resumen.json, topologia_revision.csv    (auditoria_capas.csv se escribe a mano)

Transitabilidad (umbrales en UMBRAL; las magnitudes h, v y h·v van siempre al lado para poder cambiarlos):
  clases H1–H6: AIDR (2017), Guideline 7-3 Flood Hazard, tablas 1 y 2; Smith, Davey y Cox (2014), WRL TR 2014/07.
  personas: Cox, Shand y Blacka (2010), ARR Project 10, en WRL TR 2014/07, tabla 4-1. Límite de niños en buenas condiciones; la nota 2
    pide que bebés y personas mayores eviten el agua en cualquier condición (47_evacuacion_rutas.py añade ese modo).
  vehículos: Shand et al. (2011), ARR Project 10, en WRL TR 2014/07, tabla 4-2.
  emergencia: 0,6 m de vado (Kramer et al. 2016, citado en las tablas 1 y 2 de Pregnolato et al. 2017). El límite h·v ≤ 0,6
  de esta clase es un supuesto propio, tomado del 4x4 grande de Shand: esos autores dicen que no hay datos para emergencia.

Uso (desde geodatos/):
  .venv/bin/python -I scripts/46_evacuacion_base.py empacar <carpeta modelo2d>   junta los rasters del script 24 en insumos/
  .venv/bin/python -I scripts/46_evacuacion_base.py                              calcula todo
"""
import csv, json, math, pathlib, sys, warnings
from collections import Counter, defaultdict
warnings.filterwarnings("ignore")
import numpy as np, rasterio, networkx as nx, shapely
from shapely.geometry import shape, mapping, Point, LineString
from shapely.ops import unary_union, substring
from shapely.strtree import STRtree
from pyproj import Transformer

ROOT = pathlib.Path(__file__).resolve().parents[1]
SAL = ROOT / "estudios/santa-cruz-evacuacion/datos"; INS = SAL / "insumos"
ESCENARIOS = ["b_bajo", "b_central", "b_alto", "central", "alto"]
VECINOS_M = 1500; TRAMO_M = 50.0; EMPALME_M = 5.0; MUESTRA_M = 8.0
_a = Transformer.from_crs(4326, 32715, always_xy=True); _b = Transformer.from_crs(32715, 4326, always_xy=True)

# profundidad máx. (m), h·v máx. (m²/s), velocidad máx. (m/s). Por encima, el tramo cuenta como cortado para ese modo
UMBRAL = {"pie": (0.5, 0.4, 3.0),          # niños y adultos sanos (Cox 2010); no vale para bebés ni personas mayores: ver 47
          "rescatista": (1.2, 0.8, 3.0),   # personal entrenado y equipado (Cox 2010)
          "liviano": (0.3, 0.3, 3.0),      # auto pequeño (Shand 2011)
          "4x4": (0.5, 0.6, 3.0),          # 4x4 grande (Shand 2011)
          "emergencia": (0.6, 0.6, 3.0)}   # vado (Kramer 2016); h·v supuesto
AIDR = [(0.3, 0.3, 2.0), (0.5, 0.6, 2.0), (1.2, 0.6, 2.0), (2.0, 1.0, 2.0), (4.0, 4.0, 4.0)]
H_MIN_V = 0.05                              # el script 24 solo da velocidad con más de 5 cm de agua

MOTOR = {"primary", "secondary", "tertiary", "residential", "unclassified", "service", "living_street", "track"}
ANCHO_TIPO = {"primary": 8, "secondary": 7, "tertiary": 7, "residential": 6, "unclassified": 5, "living_street": 5, "service": 4,
              "track": 3.5, "cycleway": 2, "path": 1.5, "footway": 1.5, "steps": 1.5}
CARRIL_TIPO = {"primary": 2, "secondary": 2, "tertiary": 2, "residential": 2, "unclassified": 2, "living_street": 1, "service": 1, "track": 1}


def utm(g): return shapely.transform(g, lambda c: np.c_[_a.transform(c[:, 0], c[:, 1])])
def geo(g): return shapely.transform(g, lambda c: np.round(np.c_[_b.transform(c[:, 0], c[:, 1])], 7))


def leer(rel, cond=lambda p: True):
    """[(geometría UTM válida, propiedades)] de las entidades de Santa Cruz."""
    out = []
    for f in json.loads((ROOT / rel).read_text())["features"]:
        p = f["properties"]
        if p.get("isla", "Santa Cruz") != "Santa Cruz" or not f["geometry"] or not cond(p): continue
        g = shapely.force_2d(shape(f["geometry"]))
        if g.geom_type.endswith("Polygon"): g = g.buffer(0)
        out.append((utm(g), p))
    return out


def escribir(nombre, filas, meta=None):
    fc = {"type": "FeatureCollection", "name": nombre.split(".")[0]}
    if meta: fc["metadata"] = meta
    fc["features"] = [{"type": "Feature", "geometry": mapping(geo(g)), "properties": p} for g, p in filas]
    (SAL / nombre).write_text(json.dumps(fc, ensure_ascii=False, separators=(",", ":")))


def escribir_csv(nombre, filas):
    with open(SAL / nombre, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(filas[0])); w.writeheader(); w.writerows(filas)


def r(v, n=2): return None if v is None or (isinstance(v, float) and math.isnan(v)) else round(float(v), n)


def empacar(carpeta):
    """Máximos y calado cada 10 min del script 24 en un npz versionable (los .tif no van a git)."""
    d = {}
    for e in ESCENARIOS:
        for k, f in (("h", "calado_max_m"), ("v", "velocidad_max_ms"), ("hv", "hv_max_m2s")):
            with rasterio.open(pathlib.Path(carpeta) / e / f"{f}.tif") as s:
                a = s.read(1); d["transform"] = np.array(s.transform)[:6]
            d[f"{e}_{k}"] = np.where(a == -9999, np.nan, a).astype("float16")
        q = np.load(pathlib.Path(carpeta) / e / "cuadros_10min.npz")
        c = q["calado"].astype("float32"); t = q["horas_desde_12h"]
        for mm in (0.3, 0.5):
            d[f"{e}_horas_{int(mm * 100)}cm"] = ((c >= mm).sum(0) / 6).astype("float16")
        d[f"{e}_inicio_30cm"] = np.where((c >= 0.3).any(0), 12 + t[(c >= 0.3).argmax(0)], np.nan).astype("float16")
    np.savez_compressed(INS / "modelo2d_30oct_maximos.npz", **d)
    print("insumos/modelo2d_30oct_maximos.npz")


# ================================================================ red vial
def construir_red():
    d = json.loads((INS / "osm_vias_etiquetas.json").read_text())
    XY = {int(k): tuple(_a.transform(*v)) for k, v in d["nodos"].items()}
    vias = [dict(id=f"w{v['id']}", n=list(v["nodos"]), t=v["etiquetas"], f="OSM") for v in d["vias"] if "highway" in v["etiquetas"]]
    rev, nuevo = [], [-1]

    def nodo(x, y):
        nuevo[0] -= 1; XY[nuevo[0]] = (x, y); return nuevo[0]

    def linea(v): return LineString([XY[n] for n in v["n"]])

    def insertar(v, p):
        """Inserta en la vía v un nodo en el punto más cercano a p (o usa uno existente a < 1 m)."""
        L = linea(v); s = L.project(p); q = L.interpolate(s)
        for n in v["n"]:
            if math.dist(XY[n], (q.x, q.y)) < 1: return n
        ac = 0
        for i in range(len(v["n"]) - 1):
            ac += math.dist(XY[v["n"][i]], XY[v["n"][i + 1]])
            if ac >= s: break
        k = nodo(q.x, q.y); v["n"].insert(i + 1, k); return k

    # 1. cruces sin nodo común: solo se listan (en OSM hay pasos elevados peatonales legítimos)
    Ls = [linea(v) for v in vias]; arb = STRtree(Ls)
    for i, a in enumerate(Ls):
        for j in arb.query(a, predicate="intersects"):
            if j <= i: continue
            com = [XY[n] for n in set(vias[i]["n"]) & set(vias[j]["n"])]
            for q in getattr(a.intersection(Ls[j]), "geoms", [a.intersection(Ls[j])]):
                if q.geom_type == "Point" and all(math.dist((q.x, q.y), c) > .5 for c in com):
                    rev.append(("cruce_sin_nodo", vias[i]["id"], vias[j]["id"], 0, f"{vias[i]['t']['highway']} × {vias[j]['t']['highway']}; puente o nivel distinto en OSM", "no se une", q))
    # 2. extremos sueltos a ≤ 5 m de otra vía: se empalman; de 5 a 12 m se listan
    uso = Counter(n for v in vias for n in set(v["n"])); emp = []
    for i, v in enumerate(vias):
        for n in (v["n"][0], v["n"][-1]):
            if uso[n] != 1: continue
            p = Point(XY[n]); c = sorted((Ls[j].distance(p), j) for j in arb.query(p.buffer(12)) if j != i and Ls[j].distance(p) <= 12)
            if not c: continue
            acc = "empalmado" if c[0][0] <= EMPALME_M else "sin cambio: revisar"
            rev.append(("extremo_suelto", v["id"], vias[c[0][1]]["id"], round(c[0][0], 1), f"{v['t']['highway']} → {vias[c[0][1]]['t']['highway']}", acc, p))
            if c[0][0] <= EMPALME_M: emp.append((n, c[0][1], v))
    for n, j, v in emp:
        k = insertar(vias[j], Point(XY[n]))
        if k != n: vias.append(dict(id=v["id"] + "-e", n=[n, k], t=dict(v["t"]), f="empalme"))
    # 3. vías que solo tiene el IGM: lejos (> 25 m) de OSM por más de 60 m, y que no sean la misma vía desplazada
    U = unary_union(Ls); B = U.buffer(25); n_osm = len(vias); k_i = 0
    for g, p in leer("capas/igm/via.geojson"):
        dif = g.difference(B)
        for q in getattr(dif, "geoms", [dif]):
            if q.length < 60: continue
            med = np.median([U.distance(q.interpolate(x, True)) for x in np.linspace(0, 1, 15)])
            if med < 45:
                rev.append(("igm_paralela", p["capa_igm"], "", round(med, 1), f"{p['rdt_desc']}, {q.length:.0f} m", "descartada: misma vía desplazada", q.interpolate(.5, True))); continue
            k_i += 1; ns = [nodo(*c) for c in q.coords]
            t = {"highway": "track" if p["rdt_desc"] == "SENDA DE SERVICIO" else "unclassified", "surface": "unpaved"}
            vias.append(dict(id=f"igm{k_i}", n=ns, t=t, f="IGM", igm=p))
            for e in (ns[0], ns[-1]):
                pe = Point(XY[e]); c = min((Ls[j].distance(pe), j) for j in arb.query_nearest(pe))
                if c[0] <= 35: vias.append(dict(id=f"igm{k_i}-e", n=[e, insertar(vias[c[1]], pe)], t=t, f="IGM", igm=p))
            rev.append(("igm_agregada", f"igm{k_i}", "", 0, f"{p['rdt_desc']}, {q.length:.0f} m", "agregada con confianza baja", q.interpolate(.5, True)))
    # 4. partir en nodos compartidos y luego en tramos de ≤ 50 m
    uso = Counter(n for v in vias for n in v["n"]); ar = []
    for v in vias:
        ini = 0; parte = 0
        for i in range(1, len(v["n"])):
            if i < len(v["n"]) - 1 and uso[v["n"][i]] < 2: continue
            ns = v["n"][ini:i + 1]; ini = i
            L = LineString([XY[n] for n in ns])
            if L.length < 0.05: continue
            parte += 1; m = max(1, math.ceil(L.length / TRAMO_M)); ant = ns[0]
            for k in range(m):
                sig = ns[-1] if k == m - 1 else None
                s = substring(L, k / m, (k + 1) / m, normalized=True)
                if sig is None: sig = nodo(*s.coords[-1])
                ar.append(dict(padre=f"{v['id']}/{parte}", via=v, u=ant, v=sig, g=s)); ant = sig
    return ar, XY, rev, {int(k): b for k, b in d["barreras"].items()}, d["fecha_osm"]


def atributos(ar, barreras, XY):
    igm = leer("capas/igm/via.geojson"); ti = STRtree([g for g, _ in igm])
    mz = [g for g, _ in leer("capas/final/manzanas_inec.geojson")]; tm = STRtree(mz)
    ed = [g for g, _ in leer("capas/final/edificios_exposicion.geojson")]; te = STRtree(ed)
    dtm = rasterio.open(ROOT / "datos/dtm_sgiar/dtm_sgiar_1m.vrt"); d30 = rasterio.open(ROOT / "descargas/dem_recortes/santa_cruz_dem.tif")

    def ancho(L, geoms, arb, mx):
        """Distancia libre a ambos lados del eje, en transectos cada 10 m. Solo cuenta si hay algo a los dos lados."""
        out = []
        for s in np.arange(min(5, L.length / 2), L.length, 10):
            a, b = L.interpolate(max(s - 1, 0)), L.interpolate(min(s + 1, L.length)); n = math.dist((a.x, a.y), (b.x, b.y))
            if n < .1: continue
            c = L.interpolate(s); nx_, ny_ = -(b.y - a.y) / n, (b.x - a.x) / n; lados = []
            for sg in (1, -1):
                ray = LineString([(c.x, c.y), (c.x + sg * nx_ * mx, c.y + sg * ny_ * mx)])
                ds = [geoms[j].distance(c) if geoms[j].contains(c) else ray.intersection(geoms[j]).distance(c) for j in arb.query(ray, predicate="intersects")]
                lados.append(min(ds) if ds else None)
            if None not in lados and min(lados) > .3: out.append(sum(lados))
        return out

    def cota(x, y):
        v = next(dtm.sample([(x, y)]))[0]
        if v > -100: return float(v), "DTM 1 m SGIAR"
        v = next(d30.sample([_b.transform(x, y)]))[0]
        return (float(v), "SIGTIERRAS 10 m (malla 30 m; Copernicus donde falta)") if v > -100 else (None, None)
    for i, a in enumerate(ar):
        barr_xy = [(Point(XY[n]), barreras[n]) for n in a["via"]["n"] if n in barreras]
        t = a["via"]["t"]; hw = t["highway"]; L = a["g"]; med = L.interpolate(.5, True)
        ig = a["via"].get("igm")
        if ig is None and hw in MOTOR:
            c = [(igm[j][0].distance(med), j) for j in ti.query(med.buffer(15)) if igm[j][0].distance(med) <= 15]
            ig = igm[min(c)[1]][1] if c else None
        am = ancho(L, mz, tm, 20); ae = ancho(L, ed, te, 15)
        am_ = float(np.median(am)) if am else None
        try: w = float(t.get("width", ""))
        except ValueError: w = None
        if w: aw = (w, "OSM (etiqueta)")
        elif am_ and 2.5 <= am_ <= 25 and hw in MOTOR: aw = (am_, "medido entre manzanas del INEC (incluye veredas)")
        else: aw = (ANCHO_TIPO.get(hw, 3), "supuesto por tipo de vía")
        if "lanes" in t: ca = (int(t["lanes"]), "OSM (etiqueta)")
        elif ig and ig.get("ltn") in (1, 2, 3, 4) and hw in MOTOR: ca = (ig["ltn"], "IGM 1:25 000")
        else: ca = (CARRIL_TIPO.get(hw, 0), "supuesto por tipo de vía")
        su = (t["surface"], "OSM") if "surface" in t else ((ig["rst_desc"].lower(), "IGM 1:25 000") if ig and ig.get("rst_desc") else (None, None))
        one = t.get("oneway"); sen = "directo" if one in ("yes", "1", "true") or (t.get("junction") == "roundabout" and one != "no") else "inverso" if one == "-1" else "doble"
        zu, fu = cota(*L.coords[0]); zv, fv = cota(*L.coords[-1])
        pend = abs(zu - zv) / L.length * 100 if zu is not None and zv is not None and fu == fv and L.length > 15 else None
        blando = t.get("tracktype") in ("grade4", "grade5") or su[0] in ("grass", "dirt", "ground", "mud", "sand", "temporal") or (ig or {}).get("wtc_desc", "").upper().startswith("EPOCA")
        motor = hw in MOTOR and t.get("motor_vehicle") != "no" and t.get("vehicle") != "no"
        veh = "no" if not motor else "4x4" if hw == "track" and (blando or a["via"]["f"] == "IGM" or "tracktype" not in t and su[0] is None) else "si"
        rem = "no" if veh == "no" else "si" if veh == "si" and aw[0] >= 4 and (pend is None or pend <= 15) else "condicionado"
        a["p"] = dict(id=f"T{i + 1:05d}", id_via=a["padre"], u=a["u"], v=a["v"], nombre=t.get("name"), tipo=hw, longitud_m=r(L.length, 1),
                      ancho_m=r(aw[0], 1), ancho_origen=aw[1], libre_edificios_min_m=r(min(ae), 1) if ae else None, carriles=ca[0], carriles_origen=ca[1],
                      superficie=su[0], superficie_origen=su[1], sentido=sen, sentido_origen="OSM (etiqueta)" if one or t.get("junction") else "supuesto: sin etiqueta",
                      acceso="privado" if t.get("access") in ("private", "no") else "publico" if t.get("access") else "sin_dato",
                      barrera=barreras.get(a["u"]) or barreras.get(a["v"]) or next((b for k, b in barr_xy if L.distance(k) < .3), None),
                      puente_osm=t.get("bridge") == "yes", apto_pie="no" if t.get("foot") == "no" else "si", apto_vehiculo=veh,
                      apto_emergencia="no" if veh == "no" else "si" if veh == "si" and aw[0] >= 3.5 else "condicionado", apto_remolque_bote=rem,
                      pendiente_pct=r(pend, 1), cota_min_m=r(min(z for z in (zu, zv) if z is not None), 1) if zu is not None or zv is not None else None, cota_relieve=fu or fv,
                      fuente="IGM 1:25 000 (confianza baja)" if a["via"]["f"] == "IGM" else "OSM + empalme propio" if a["via"]["f"] == "empalme" else "OSM")
    return ar


# ================================================================ grafos
def grafo(ar, veh, cerrados=frozenset()):
    G = nx.MultiGraph()
    for a in ar:
        p = a["p"]; G.add_node(a["u"]); G.add_node(a["v"])
        if p["id"] in cerrados: continue
        if (p["apto_vehiculo"] != "no") if veh else (p["apto_pie"] == "si"): G.add_edge(a["u"], a["v"], id=p["id"], w=p["longitud_m"])
    return G


def anclar(puntos, ar, veh, mx=1e9):
    """Nodo de la red más cercano a cada punto (extremo más próximo del tramo más cercano) y distancia al tramo."""
    s = [a for a in ar if (a["p"]["apto_vehiculo"] != "no" if veh else a["p"]["apto_pie"] == "si")]; t = STRtree([a["g"] for a in s])
    out = []
    for p in puntos:
        a = s[int(t.nearest(p))]; d = a["g"].distance(p)
        out.append((a["u"] if a["g"].project(p, True) < .5 else a["v"], d, a["p"]["id"]) if d <= mx else (None, d, None))
    return out


def aislados_por_puente(G, peso):
    """Para cada arista-puente, viviendas y personas del lado menor si se corta."""
    out = {}
    for comp in nx.connected_components(G):
        S = nx.Graph(); mult = Counter()
        for u, v, d in G.subgraph(comp).edges(data=True):
            if u != v: mult[frozenset((u, v))] += 1; S.add_edge(u, v, id=d["id"])
        if S.number_of_edges() == 0: continue
        pu = [(u, v) for u, v in nx.bridges(S) if mult[frozenset((u, v))] == 1]
        H = S.copy(); H.remove_edges_from(pu); cc = {}; W = []
        for i, c in enumerate(nx.connected_components(H)):
            W.append(np.sum([peso.get(n, (0, 0)) for n in c], axis=0));
            for n in c: cc[n] = i
        A = nx.Graph(); A.add_nodes_from(range(len(W)))
        for u, v in pu: A.add_edge(cc[u], cc[v], id=S[u][v]["id"])
        tot = np.sum(W, axis=0); raiz = 0; sub = [np.array(w, float) for w in W]
        for p, h in reversed(list(nx.bfs_edges(A, raiz))): sub[p] += sub[h]
        for p, h in nx.bfs_edges(A, raiz):
            lado = sub[h] if sub[h][1] <= tot[1] - sub[h][1] else tot - sub[h]
            out[A[p][h]["id"]] = (int(round(lado[0])), int(round(lado[1])))
    return out


# ================================================================ peligro
def clase_aidr(h, hv, v):
    for i, (a, b, c) in enumerate(AIDR):
        if h <= a and hv <= b and v <= c: return i + 1
    return 6


# Áreas de areas_afectadas.geojson cuyo trazo sale de calles o barrios que los reportes nombran (o de un punto con GPS sobre la
# vía, c02). Las demás son círculos alrededor de un punto aproximado, o una avenida entera sin tramo (c08): quedan «posible».
AREAS_CON_CALLE = {"a01", "a02", "a03", "a04", "a05", "a06", "c01", "c02"}


class Modelo:
    def __init__(s):
        z = np.load(INS / "modelo2d_30oct_maximos.npz"); s.d = {k: z[k].astype("float32") for k in z.files if k != "transform"}
        s.inv = ~rasterio.Affine(*z["transform"]); s.sh = s.d["b_central_h"].shape

    def celdas(s, pts):
        out = set(); fuera = 0
        for x, y in pts:
            c, f = s.inv * (x, y); f, c = int(math.floor(f)), int(math.floor(c))
            if 0 <= f < s.sh[0] and 0 <= c < s.sh[1] and not np.isnan(s.d["b_central_h"][f, c]): out.add((f, c))
            else: fuera += 1
        return list(out), fuera

    def evaluar(s, pts):
        cel, fuera = s.celdas(pts); o = {"m_dominio": "fuera" if not cel else "parcial" if fuera else "dentro"}
        for e in ESCENARIOS:
            if not cel:
                o.update({f"m_{e}_{k}": None for k in ("h_m", "v_ms", "hv_m2s", "aidr")} | {f"m_{e}_corte_{m}": None for m in UMBRAL}); continue
            q = [(float(s.d[e + "_h"][i]), float(s.d[e + "_hv"][i]), float(s.d[e + "_v"][i])) for i in cel]
            o[f"m_{e}_h_m"] = r(max(x[0] for x in q)); o[f"m_{e}_v_ms"] = r(max(x[2] for x in q)); o[f"m_{e}_hv_m2s"] = r(max(x[1] for x in q))
            o[f"m_{e}_aidr"] = f"H{max(clase_aidr(*x) for x in q)}"
            for m, (a, b, c) in UMBRAL.items(): o[f"m_{e}_corte_{m}"] = int(any(x[0] > a or x[1] > b or x[2] > c for x in q))
        for e in ("b_central", "b_alto"):
            o[f"m_{e}_horas_30cm"] = r(max(float(s.d[e + "_horas_30cm"][i]) for i in cel), 1) if cel else None
            q = [float(s.d[e + "_inicio_30cm"][i]) for i in cel if not np.isnan(s.d[e + "_inicio_30cm"][i])]
            o[f"m_{e}_inicio_30cm"] = f"{int(min(q)) % 24:02d}:{int(round(min(q) % 1 * 60)) % 60:02d}" if q else None
        o["m_concordancia_b_liviano"] = sum(o[f"m_{e}_corte_liviano"] for e in ("b_bajo", "b_central", "b_alto")) if cel else None
        return o


class Observado:
    """Evidencia de agua observada. «si» = la fuente nombra la calle o el punto; «posible» = ubicación aproximada."""
    RADIO = {"exacta": 30, "cruce": 30, "calle": 30}

    def __init__(s):
        s.ev = []                                                    # (geom, id, evento, corte, profundidad, tramo mínimo)
        prof = {p["reporte"]: p["prof_obs_m"] for _, p in leer("estudios/santa-cruz/datos/ajuste_21nov/puntos_control_21nov.geojson")}
        for g, p in leer("../reportes/eventos/2026-11-21/reportes.geojson"):
            if p["tipo"] == "refugio" or p["precision"] not in s.RADIO: continue
            s.ev.append((g.buffer(s.RADIO[p["precision"]]), p["id"], "21nov", "si" if p["tipo"] == "via_cortada" or (p["gravedad"] or 0) >= 3 else "posible", prof.get(p["id"]), 0))
        for g, p in leer("../reportes/eventos/2026-11-21/flujo_observado.geojson", lambda p: p["tipo"] in ("flujo", "salida", "remolino")):
            s.ev.append((g.buffer(12 if g.geom_type != "Polygon" else 0), p["id"], "21nov", "si", None, 10))
        for g, p in leer("estudios/santa-cruz/datos/flujo_experto_eden.geojson"): s.ev.append((g.buffer(10), "experto-eden", "21nov", "posible", None, 10))
        s.areas = {}
        for g, p in leer("capas/operativas/areas_afectadas.geojson", lambda p: p["tipo"] in ("inundacion", "riesgo")):
            s.areas[p["id"]] = c = "si" if p["id"] in AREAS_CON_CALLE else "posible"
            s.ev.append((g, p["id"], "21nov", c, None, 10))
        for g, p in leer("datos/foto_aerea_21nov/zona_inundada_foto_21nov.geojson"):
            s.ev.append((g, f"foto21nov-g{p['gravedad']}", "21nov", "si" if p["gravedad"] >= 3 else "posible", None, 10))
        for g, p in leer("estudios/santa-cruz/datos/observaciones_campo_tomas_de_berlanga.geojson"):
            for f in str(p["fechas"]).split(";"):
                f = f.strip(); k = {"2026-10-30": "30oct", "2026-11-02": "2nov"}.get(f)
                if k: s.ev.append((g.buffer(30), p["id"], "30oct" if k == "30oct" else "2nov", "si", prof.get(p["id"]), 0))
        for g, p in leer("estudios/santa-cruz-evacuacion/datos/insumos/huellas_y_danos_ortofotos.geojson", lambda p: p["tipo"] != "seco"):
            s.ev.append((g.buffer(20 if p["origen"] == "danos_ortofoto" else 12), p["id"], "ortofotos", "posible", None, 0))
        s.t = STRtree([e[0] for e in s.ev])

    def evaluar(s, g):
        o = {f"obs_{k}": "sin_reporte" for k in ("30oct", "2nov", "21nov", "ortofotos")}; ids = []; pr = []
        for j in s.t.query(g, predicate="intersects"):
            e = s.ev[j]
            if e[5] and g.geom_type == "LineString" and g.intersection(e[0]).length < min(e[5], g.length * .5): continue
            k = f"obs_{e[2]}"; ids.append(e[1])
            if o[k] != "si": o[k] = e[3]
            if e[4]: pr.append(e[4])
        o["obs_prof_max_a_ojo_m"] = max(pr) if pr else None; o["obs_evidencias"] = " ".join(sorted(set(ids))) or None
        return o


class Suscep:
    def __init__(s):
        s.h = leer("capas/dem/santa_cruz_susc_inundacion.geojson"); s.th = STRtree([g for g, _ in s.h])
        s.gad = unary_union([g for g, _ in leer("datos/gad_santa_cruz/canadas_santa_cruz.geojson")])
        s.corre = unary_union([g for g, _ in leer("datos/gad_santa_cruz/vias_con_canada.geojson")]).buffer(3)
        s.fr = [g for g, _ in leer("capas/final/quebradas_franja20m_cgreg.geojson")]; s.tf = STRtree(s.fr)
        s.cg = unary_union([g for g, p in leer("capas/final/riesgos_cgreg.geojson") if p["tipo"] in ("Riesgo de inundación", "Flujos lodo y escombros en el fenómeno del Niño")])
        s.dr = leer("datos/usfq_geografia/drenaje_santa_cruz.geojson"); s.td = STRtree([g for g, _ in s.dr])
        s.es = leer("datos/espol_cuencas/cuencas_interes_santa_cruz.geojson")
        s.va = leer("estudios/santa-cruz/datos/ajuste_21nov/vaso_21nov.geojson"); s.aj = leer("estudios/santa-cruz/datos/ajuste_21nov/susceptibilidad_ajuste_21nov.geojson")

    def evaluar(s, g):
        c = g.centroid
        return dict(sus_hand=max([s.h[j][1]["nivel"] for j in s.th.query(g, predicate="intersects")] or [0]),
                    sus_dist_canada_gad_m=r(g.distance(s.gad), 0), sus_corre_canada_gad=int(g.intersection(s.corre).length > 10) if g.geom_type == "LineString" else int(g.distance(s.corre) == 0),
                    sus_franja_20m_cgreg=int(len(s.tf.query(g, predicate="intersects")) > 0), sus_zona_cgreg=int(g.intersects(s.cg)),
                    sus_drenaje_usfq_orden=max([s.dr[j][1]["orden_strahler"] for j in s.td.query(g.buffer(10), predicate="intersects")] or [0]),
                    sus_cuenca_espol=next((p["cuenca"] or p["titulo"] for q, p in s.es if q.contains(c)), None),
                    der_llenado_21nov_prof_min_m=max([p["prof_min_m"] for q, p in s.va if q.intersects(g)], default=None),
                    der_ajuste_21nov=max([p["nivel"] for q, p in s.aj if q.intersects(g)], default=0))


def puntos_de(L): return [L.interpolate(x).coords[0] for x in np.linspace(0, L.length, max(2, math.ceil(L.length / MUESTRA_M) + 1))]


# ================================================================ programa
def main():
    ar, XY, rev, barr, fecha_osm = construir_red(); atributos(ar, barr, XY)
    por = {a["p"]["id"]: a for a in ar}
    print(f"tramos {len(ar)}; {sum(a['g'].length for a in ar) / 1000:.1f} km", flush=True)
    viv = leer("capas/final/viviendas_sngr.geojson"); vp = [g for g, _ in viv]
    anc = {m: anclar(vp, ar, m == "veh") for m in ("pie", "veh")}
    G0 = {m: grafo(ar, m == "veh") for m in anc}; peso = {m: {} for m in anc}
    for m in anc:
        for (n, _, _), (_, p) in zip(anc[m], viv): q = peso[m].get(n, (0, 0)); peso[m][n] = (q[0] + 1, q[1] + p["pob_x_casa"])
    comps = {}
    for m in anc:
        cc = [c for c in sorted(nx.connected_components(G0[m]), key=lambda c: -sum(d["w"] for *_, d in G0[m].subgraph(c).edges(data=True))) if G0[m].subgraph(c).number_of_edges()]
        comps[m] = {n: i + 1 for i, c in enumerate(cc) for n in c}
        ais = aislados_por_puente(G0[m], peso[m])
        for a in ar:
            p = a["p"]; ok = p["apto_vehiculo"] != "no" if m == "veh" else p["apto_pie"] == "si"
            p[f"componente_{m}"] = comps[m].get(a["u"]) if ok else None
            q = ais.get(p["id"]); p[f"unico_paso_{m}"] = q is not None; p[f"personas_tras_unico_paso_{m}"] = q[1] if q else None
        print(m, "componentes", len(cc), flush=True)

    M, O, S = Modelo(), Observado(), Suscep(); pel = []
    # SitRep/prensa del 31-oct: «vía Parque Artesanal–Bellavista interrumpida», sin punto exacto → «posible» en la troncal de ese trecho
    y0, y1 = _a.transform(-90.33, -0.7176)[1], _a.transform(-90.33, -0.697)[1]
    for a in ar:
        o = O.evaluar(a["g"])
        if a["p"]["tipo"] == "primary" and y0 < a["g"].centroid.y < y1 and -90.34 < _b.transform(*a["g"].centroid.coords[0])[0] < -90.315 and o["obs_30oct"] == "sin_reporte":
            o["obs_30oct"] = "posible"; o["obs_evidencias"] = ((o["obs_evidencias"] or "") + " texto-31oct-via-interrumpida").strip()
        a["h"] = o | M.evaluar(puntos_de(a["g"])) | S.evaluar(a["g"]); pel.append({"id": a["p"]["id"]} | a["h"])
    print("peligro listo", flush=True)

    # ---- escenarios de cierre (solo comprobación de conexión; las rutas las calcula la fase siguiente)
    si, sp = ("si",), ("si", "posible"); f1, f2 = ("obs_30oct", "obs_2nov"), ("obs_21nov",)
    OBS = {"obs_21nov": (f2, si), "obs_21nov_o_posible": (f2, sp), "obs_30oct_2nov": (f1, si), "obs_30oct_2nov_o_posible": (f1, sp)}
    def cerr(k, modo):
        if k in OBS: return frozenset(i for i, a in por.items() if any(a["h"][c] in OBS[k][1] for c in OBS[k][0]))
        return frozenset(i for i, a in por.items() if a["h"][f"m_{k}_corte_{modo}"] == 1)
    CASOS = {("b_central", "pie"): "pie", ("b_central", "liviano"): "veh", ("b_central", "emergencia"): "veh", ("b_alto", "pie"): "pie", ("b_alto", "liviano"): "veh",
             ("b_alto", "emergencia"): "veh", } | {(k, modo): m for k in OBS for modo, m in (("pie", "pie"), ("liviano", "veh"))}; KS = ["b_central", "b_alto", *OBS]
    firme = [a["g"] for a in ar if "si" in (a["h"]["obs_21nov"], a["h"]["obs_30oct"], a["h"]["obs_2nov"])]; tfirme = STRtree(firme)
    comp = {}
    for (k, modo), m in CASOS.items():
        c = cerr(k, modo)
        cc = {n: i for i, q in enumerate(nx.connected_components(grafo(ar, m == "veh", c))) for n in q}
        w = Counter()
        for n, (_, pb) in peso[m].items(): w[cc[n]] += pb
        comp[(k, modo)] = (cc, w, c)
    vxy = np.array([(g.x, g.y) for g in vp]); vpob = np.array([p["pob_x_casa"] for _, p in viv])
    vcc = {q: np.array([comp[q][0][n] for n, _, _ in anc[m]]) for q, m in CASOS.items()}
    totp = sum(p["pob_x_casa"] for _, p in viv)

    # ---- refugios
    osm_ed = {p.get("osm_id"): g for g, p in leer("capas/final/edificios_exposicion.geojson") if p.get("osm_id")}; ed = leer("capas/final/edificios_exposicion.geojson"); te = STRtree([g for g, _ in ed])
    ts = unary_union([g for g, _ in leer("capas/final/tsunami_inundacion_inocar.geojson")]); barrios = leer("capas/final/barrios.geojson")
    def barrio(g): return next((p["nombre"] for q, p in barrios if q.contains(g)), None)
    dtm = rasterio.open(ROOT / "datos/dtm_sgiar/dtm_sgiar_1m.vrt"); d30 = rasterio.open(ROOT / "descargas/dem_recortes/santa_cruz_dem.tif"); ref = []
    for q in json.loads((INS / "refugios_curados.json").read_text())["refugios"]:
        pt = Point(_a.transform(q["lon"], q["lat"])); hu = osm_ed.get(q["osm"])
        cerca = [ed[j][0] for j in te.query(pt.buffer(25)) if ed[j][0].distance(pt) <= 25] if hu is None else []
        z = hu or (min(cerca, key=lambda g: g.distance(pt)) if cerca else None)
        zona = (z or pt).buffer(15)
        v = next(dtm.sample([(pt.x, pt.y)]))[0]; rel = "DTM 1 m SGIAR"
        if v < -100: v = next(d30.sample([(q["lon"], q["lat"])]))[0]; rel = "SIGTIERRAS 10 m (malla 30 m)"
        o = O.evaluar(zona); o0 = O.evaluar(z or pt); m0 = M.evaluar([pt.coords[0]] + (list(z.exterior.coords) if z is not None and z.geom_type == "Polygon" else [])); mm = M.evaluar([(x, y) for x, y in zona.exterior.coords] + [(pt.x, pt.y)]); su = S.evaluar(zona)
        nod = {m: anclar([pt], ar, m == "veh")[0] for m in ("pie", "veh")}
        # accesos: nodos de la red a ≤ 60 m del predio
        P = dict(id=q["id"], nombre=q["nombre"], tipo=q["tipo"], estado=q["estado"], techado=q["techado"], barrio=barrio(pt), uso_en_el_evento=q["uso_en_el_evento"],
                 capacidad_personas=q["capacidad_personas"], capacidad_fuente=q["capacidad_fuente"], huella_m2=r(z.area, 0) if z else None, posicion=q["posicion"],
                 cota_m=r(v, 1), cota_relieve=rel, dist_red_pie_m=r(nod["pie"][1], 0), dist_red_vehiculo_m=r(nod["veh"][1], 0), nodo_pie=nod["pie"][0], nodo_vehiculo=nod["veh"][0])
        P |= {k: o[k] for k in o} | {k: mm[k] for k in mm if k == "m_dominio" or k.endswith("_h_m") or k.endswith("_hv_m2s")} | {k: su[k] for k in ("sus_hand", "sus_zona_cgreg", "sus_dist_canada_gad_m", "der_llenado_21nov_prof_min_m", "der_ajuste_21nov")}
        P["zona_tsunami"] = bool(ts.distance(pt) == 0)
        for (k, modo), m in CASOS.items():
            cc = comp[(k, modo)][0][nod[m][0]]; cerca_ = np.hypot(*(vxy - (pt.x, pt.y)).T) <= VECINOS_M; aqui = vcc[(k, modo)] == cc
            P[f"pct_vecinos_conectados_{k}_{modo}"] = r(100 * vpob[cerca_ & aqui].sum() / max(vpob[cerca_].sum(), 1e-9), 0)
        exp_o = "si" if "si" in (o0["obs_21nov"], o0["obs_30oct"], o0["obs_2nov"]) else "entorno" if "si" in (o["obs_21nov"], o["obs_30oct"], o["obs_2nov"]) else "posible" if "posible" in (o["obs_21nov"], o["obs_30oct"], o["obs_2nov"], o["obs_ortofotos"]) else "sin_reporte"
        exp_m = "sin_modelo" if mm["m_dominio"] == "fuera" else "si" if (m0["m_b_central_h_m"] or 0) >= .3 else "entorno" if mm["m_b_central_h_m"] >= .3 else "solo_b_alto" if mm["m_b_alto_h_m"] >= .3 else "no"
        P["dist_calle_con_agua_observada_m"] = r(firme[tfirme.nearest(pt)].distance(pt), 0)
        P["m_b_central_h_en_huella_m"] = m0["m_b_central_h_m"]
        ac = [k for k in KS if P[f"pct_vecinos_conectados_{k}_liviano"] < 50]
        P["expuesto_observado"] = exp_o; P["expuesto_modelado"] = exp_m; P["aislado_de_sus_vecinos_en"] = " ".join(ac) or None
        P["puerta_cortada_en"] = " ".join(k for k in KS if comp[(k, "liviano")][1][comp[(k, "liviano")][0][nod["veh"][0]]] < 50) or None
        # el agua modelada sola no descarta un sitio: el modelo llena hoyos del relieve, y dos sitios que marca funcionaron como refugio
        P["contradiccion"] = ("el modelo lo inunda, pero funcionó como refugio" + ("; hay evidencia posible de agua" if exp_o == "posible" else " y no hay reporte de agua en el sitio")) if exp_m == "si" and exp_o != "si" and q["estado"] == "usado_2026" else None
        P["semaforo"] = "agua_observada" if exp_o == "si" else "agua_modelada_verificar" if exp_m == "si" else "revisar" if exp_o in ("posible", "entorno") or exp_m in ("solo_b_alto", "entorno") or ac or P["puerta_cortada_en"] or P["zona_tsunami"] or P["dist_calle_con_agua_observada_m"] <= 200 or su["sus_hand"] == 3 or q["techado"] != "si" or q["posicion"] == "dudosa" else "sin_objecion_en_los_datos" if exp_m != "sin_modelo" else "sin_modelo"
        P["fuentes"] = "; ".join(q["fuentes"]); P["nota"] = q["nota"]; ref.append((pt, P))
    escribir("refugios_candidatos.geojson", ref, {"nota": "Candidatos, no habilitados: la habilitación la decide el COE. semaforo es un cribado con los datos disponibles, no una inspección. pct_vecinos_conectados: de la población a 1,5 km o menos en línea recta, el % que sigue unido a la puerta del sitio si se cierran los tramos cortados. aislado_de_sus_vecinos_en: ese % baja de 50 en auto liviano. puerta_cortada_en: desde la puerta se llega en auto a menos de 50 personas. expuesto = en la huella; entorno = solo a 15 m o menos."})

    # ---- demanda
    # preliminar: hogares cuyo trozo de red no tiene ningún candidato techado y sin agua en su huella (no mira distancia ni capacidad)
    # los cierres observados solo descartan sitios con agua observada; los del modelo descartan además los que el modelo inunda
    util = [p for _, p in ref if p["semaforo"] != "agua_observada" and p["techado"] == "si" and p["posicion"] != "dudosa"]
    llega = lambda q, m, us: {comp[q][0][p["nodo_pie" if m == "pie" else "nodo_vehiculo"]] for p in us}
    ok_ = {q: llega(q, m, util if q[0] in OBS else [p for p in util if p["expuesto_modelado"] != "si"]) for q, m in CASOS.items()}
    sin_descarte = {f"{q[0]}, {q[1]}": round(vpob[~np.isin(vcc[q], list(llega(q, m, util)))].sum()) for q, m in CASOS.items() if q[0] not in OBS}
    dem = []; bar = defaultdict(lambda: defaultdict(float))
    secs = leer("capas/final/sectores_inec.geojson"); ts_ = STRtree([g for g, _ in secs])
    for i, (g, p) in enumerate(viv):
        b = barrio(g); j = ts_.query(g, predicate="within"); cel, _ = M.celdas([(g.x, g.y)])
        q = dict(id=f"V{i + 1:04d}", personas=r(p["pob_x_casa"], 2), parroquia=p["parroquia"], barrio=b, sector_inec=secs[j[0]][1]["codigo"] if len(j) else None,
                 nodo_pie=anc["pie"][i][0], dist_red_pie_m=r(anc["pie"][i][1], 0), nodo_vehiculo=anc["veh"][i][0], dist_red_vehiculo_m=r(anc["veh"][i][1], 0),
                 m_b_central_h_m=r(float(M.d["b_central_h"][cel[0]])) if cel else None, m_b_alto_h_m=r(float(M.d["b_alto_h"][cel[0]])) if cel else None, sus_hand=p["susc_inundacion"])
        dem.append((g, q)); B = bar[b or f"(fuera de barrios) {p['parroquia'].title()}"]; B["viviendas"] += 1; B["personas"] += p["pob_x_casa"]
        if cel and M.d["b_central_h"][cel[0]] >= .3: B["personas_agua_30cm_b_central"] += p["pob_x_casa"]
        for (k, modo), m in CASOS.items():
            if vcc[(k, modo)][i] not in ok_[(k, modo)]: B[f"personas_sin_refugio_{k}_{modo}"] += p["pob_x_casa"]
    escribir("demanda_viviendas.geojson", dem, {"fuente": "SNGR, viviendas con población estimada (pob_x_casa). Es la misma fuente de la población por manzana: no se suman."})
    edf = []
    for i, (g, p) in enumerate(ed):
        c = g.representative_point(); edf.append((c, dict(id=f"E{i + 1:05d}", area_m2=r(g.area, 0), fuente=p["fuente"], uso_osm=p.get("tipo"), barrio=barrio(c), sus_hand=p["susc_inundacion"])))
        bar[barrio(c) or "(fuera de barrios) sin parroquia"]["edificaciones"] += 1
    escribir("edificaciones.geojson", edf)
    kb = ["viviendas", "personas", "edificaciones", "personas_agua_30cm_b_central"] + [f"personas_sin_refugio_{k}_{m}" for k, m in CASOS]
    gb = {p["nombre"]: g for g, p in barrios}
    escribir("demanda_barrios.geojson", [(gb[n], {"barrio": n} | {k: round(bar[n][k]) for k in kb}) for n in gb], {"nota": "personas_sin_refugio (preliminar): al cerrar los tramos cortados, su trozo de red no tiene ningún candidato techado y útil (obs_: sin agua observada en su huella; b_: tampoco modelada). No mira distancia ni capacidad."})
    fuera = {n: {k: round(v[k]) for k in kb} for n, v in bar.items() if n not in gb}

    # ---- cruces
    cr = leer("estudios/santa-cruz/datos/cruces.geojson"); arb = STRtree([a["g"] for a in ar]); pts = [g for g, _ in cr]; tc = STRtree(pts); cru = []
    for g, p in cr: cru.append((g, {k: p[k] for k in ("id", "via_nombre", "quebrada_nombre", "quebrada_fuente", "area_km2", "estructura", "edificios_50m", "q100", "q30oct", "prioridad")}))
    n = 0; dre = [(g, p) for g, p in S.dr if p["orden_strahler"] >= 3]; nuevos = []
    for g, p in dre:
        for j in arb.query(g, predicate="intersects"):
            if ar[j]["p"]["tipo"] not in MOTOR: continue
            for q in getattr(g.intersection(ar[j]["g"]), "geoms", [g.intersection(ar[j]["g"])]):
                q = q.centroid
                if len(tc.query(q.buffer(40), predicate="intersects")) or any(q.distance(z) < 40 for z in nuevos): continue
                nuevos.append(q); n += 1
                cru.append((q, dict(id=f"CR-USFQ-{n:03d}", via_nombre=ar[j]["p"]["nombre"], quebrada_nombre=None, quebrada_fuente=f"Drenaje USFQ sobre SIGTIERRAS 10 m (Strahler {p['orden_strahler']})", area_km2=None, estructura="sin cartografiar", edificios_50m=None, q100=None, q30oct=None, prioridad=None)))
    for g, p in cru:
        c = sorted((ar[j]["g"].distance(g), 0 if ar[j]["p"]["tipo"] in MOTOR else 1, j) for j in arb.query(g.buffer(30)) if ar[j]["g"].distance(g) <= 30)
        a = ar[min(c, key=lambda x: (x[0] > 8, x[1], x[0]))[2]] if c else None
        z = a["g"].intersection(g.buffer(40)) if a else None; o = O.evaluar(g.buffer(25)); mm = M.evaluar([(g.x + dx, g.y + dy) for dx in (-15, 0, 15) for dy in (-15, 0, 15)])
        q = a["p"] if a else {}
        obs = "si" if "si" in (o["obs_21nov"], o["obs_30oct"], o["obs_2nov"]) else "posible" if set(v for k, v in o.items() if k in ("obs_21nov", "obs_30oct", "obs_2nov", "obs_ortofotos")) & {"posible"} else "sin_reporte"
        p |= dict(id_tramo=q.get("id"), via_tipo=q.get("tipo"), vehicular=q.get("apto_vehiculo", "no") != "no", unico_paso_vehicular=q.get("unico_paso_veh"), personas_tras_el_paso=q.get("personas_tras_unico_paso_veh"),
                  observado=obs, obs_evidencias=o["obs_evidencias"], m_dominio=mm["m_dominio"], m_b_central_h_m=mm["m_b_central_h_m"], m_b_central_hv_m2s=mm["m_b_central_hv_m2s"], m_b_alto_h_m=mm["m_b_alto_h_m"],
                  m_b_central_corte_liviano=mm["m_b_central_corte_liviano"], m_b_alto_corte_liviano=mm["m_b_alto_corte_liviano"], sus_hand=S.evaluar(g.buffer(10))["sus_hand"])
        principal = p["via_tipo"] in ("primary", "secondary", "tertiary"); encierra = (p["personas_tras_el_paso"] or 0) >= 20
        pel_ = 2 if obs == "si" or p["m_b_central_corte_liviano"] == 1 else 1 if obs == "posible" or p["m_b_alto_corte_liviano"] == 1 or (p["m_dominio"] == "fuera" and (p["area_km2"] or 0) >= 1) else 0
        p["criticidad"] = "no_vehicular" if not p["vehicular"] else "critico" if pel_ == 2 and (principal or encierra) else "alto" if pel_ == 2 or (pel_ == 1 and (principal or encierra)) else "medio" if pel_ == 1 or (p["area_km2"] or 0) >= 1 else "bajo"
    meta = {"criticidad": "critico = agua observada o modelada (b_central) que corta a un auto liviano, en vía principal o único paso de ≥ 20 personas; alto = lo mismo en otra vía, o peligro posible en vía principal o único paso; medio = peligro posible o cuenca ≥ 1 km²; bajo = resto"}
    escribir("cruces_via_quebrada.geojson", cru, meta)

    # ---- contraste del modelo (30-oct) con la foto aérea del 21-nov, por tramo, solo donde la foto ve el suelo
    with rasterio.open(ROOT / "datos/foto_aerea_21nov/ortofoto_21nov.tif") as f: mk = f.dataset_mask(); iv = ~f.transform
    agua = unary_union([g for g, _ in leer("datos/foto_aerea_21nov/zona_inundada_foto_21nov.geojson")]); tab = Counter(); tab3 = Counter()
    for a in ar:
        q = [tuple(int(v) for v in (iv * xy)[::-1]) for xy in puntos_de(a["g"])]
        if a["h"]["m_dominio"] != "dentro" or not all(0 <= i < mk.shape[0] and 0 <= j < mk.shape[1] and mk[i, j] for i, j in q): continue
        ob = a["g"].intersection(agua).length > a["g"].length * .5; tab[(ob, a["h"]["m_b_central_h_m"] >= .1)] += 1; tab3[(ob, a["h"]["m_b_central_corte_liviano"] == 1)] += 1
    foto = {n: {"mojado_y_modelo_si": t[(True, True)], "mojado_y_modelo_no": t[(True, False)], "seco_y_modelo_si": t[(False, True)], "seco_y_modelo_no": t[(False, False)],
                "POD": r(t[(True, True)] / (t[(True, True)] + t[(True, False)])), "FAR": r(t[(False, True)] / (t[(False, True)] + t[(True, True)]))} for n, t in (("b_central ≥ 0,1 m", tab), ("b_central corta a un auto liviano", tab3))}

    # ---- ¿sigue unido Puerto Ayora con Bellavista?
    def une(cer, a=(-90.3143, -0.7450), b=(-90.3247, -0.6936)):
        G = grafo(ar, True, cer); q = [anclar([Point(_a.transform(*x))], ar, True)[0][0] for x in (a, b)]
        if not nx.has_path(G, *q): return {"unidos": False}
        ruta = nx.shortest_path(G, *q, weight="w"); H = nx.Graph()
        for u, v, d in G.edges(data=True):
            if not H.has_edge(u, v) or d["w"] < H[u][v]["w"]: H.add_edge(u, v, **d)
        km = Counter(); fuera_km = sum(H[u][v]["w"] for u, v in zip(ruta, ruta[1:]) if por[H[u][v]["id"]]["h"]["m_dominio"] != "dentro") / 1000
        for u, v in zip(ruta, ruta[1:]): km[(por[H[u][v]["id"]]["p"]["nombre"] or "(sin nombre)") + " · " + por[H[u][v]["id"]]["p"]["tipo"]] += H[u][v]["w"] / 1000
        return {"unidos": True, "km": round(sum(km.values()), 2), "km_sin_modelo": round(fuera_km, 2), "por": {k: round(v, 2) for k, v in km.most_common(6)}}
    def alrededor(lon, lat, m): p = Point(_a.transform(lon, lat)); return {i for i, a in por.items() if a["g"].distance(p) <= m}
    cb = alrededor(-90.32591, -0.71333, 40); cv = alrededor(-90.32197, -0.70631, 40)
    prueba = {"red completa": une(set()), "sin Curva Brava": une(cb), "sin camino viejo (alcantarilla, btb-pc1)": une(cv), "sin Curva Brava ni camino viejo": une(cb | cv),
              "cortes observados el 21-nov (solo «si»)": une(comp[("obs_21nov", "liviano")][2]),
              "cortes observados el 21-nov («si» y «posible»)": une(comp[("obs_21nov_o_posible", "liviano")][2]), "cortes observados el 30-oct o el 2-nov («si»)": une(comp[("obs_30oct_2nov", "liviano")][2]),
              "cortes observados el 30-oct o el 2-nov («si» y «posible»)": une(comp[("obs_30oct_2nov_o_posible", "liviano")][2])} | {f"modelo {k}, {m}": une(comp[(k, m)][2]) for k, m in CASOS if m != "pie" and k not in OBS}

    # ---- salidas de la red y resumen
    for a in ar: a["p"]["isla"] = "Baltra" if _b.transform(*a["g"].centroid.coords[0])[1] > -0.4875 else "Santa Cruz"   # el canal de Itabaca
    escribir("red_vial.geojson", [(a["g"], a["p"]) for a in ar], {"fuente": "© colaboradores de OpenStreetMap (ODbL 1.0) e IGM 1:25 000", "fecha_osm": fecha_osm, "union": "peligro_tramos.csv se une por id", "sentido": "directo = solo de u a v; inverso = solo de v a u"})
    escribir_csv("peligro_tramos.csv", pel)
    escribir_csv("topologia_revision.csv", [dict(caso=a, via=b, otra_via=c, distancia_m=d, detalle=e, accion=f, lon=r(_b.transform(g.x, g.y)[0], 6), lat=r(_b.transform(g.x, g.y)[1], 6)) for a, b, c, d, e, f, g in rev])
    km = lambda f: round(sum(a["g"].length for a in ar if f(a)) / 1000, 1); nt = lambda f: sum(1 for a in ar if f(a)); veh = lambda a: a["p"]["apto_vehiculo"] != "no"
    dom = lambda a: a["h"]["m_dominio"] != "fuera"
    res = {"fecha_osm": fecha_osm,
        "red": {"tramos": len(ar), "km": km(lambda a: True), "tramos_vehiculares": nt(veh), "km_vehiculares": km(veh), "por_isla": {i: dict(tramos=nt(lambda a: a["p"]["isla"] == i), km=km(lambda a: a["p"]["isla"] == i), tramos_vehiculares=nt(lambda a: veh(a) and a["p"]["isla"] == i), km_vehiculares=km(lambda a: veh(a) and a["p"]["isla"] == i),
                    km_dentro_del_modelo=km(lambda a: a["p"]["isla"] == i and a["h"]["m_dominio"] == "dentro"), km_fuera_del_modelo=km(lambda a: a["p"]["isla"] == i and a["h"]["m_dominio"] == "fuera"), km_vehiculares_fuera_del_modelo=km(lambda a: veh(a) and a["p"]["isla"] == i and a["h"]["m_dominio"] == "fuera")) for i in ("Santa Cruz", "Baltra")}, "km_igm": km(lambda a: a["p"]["fuente"].startswith("IGM")), "vias_osm": len({a["p"]["id_via"].split("/")[0] for a in ar if a["p"]["fuente"] == "OSM"}),
                "km_por_tipo": {t: km(lambda a: a["p"]["tipo"] == t) for t in sorted({a["p"]["tipo"] for a in ar})}, "revision": dict(Counter(f"{x[0]}: {x[5]}" for x in rev)),
                "componentes": {m: [dict(n=i, km=round(sum(a["g"].length for a in ar if a["p"][f"componente_{m}"] == i) / 1000, 1), centro=[round(v, 4) for v in _b.transform(*unary_union([a["g"] for a in ar if a["p"][f"componente_{m}"] == i]).centroid.coords[0])]) for i in range(1, min(8, max(comps[m].values())) + 1)] for m in comps},
                "n_componentes": {m: max(comps[m].values()) for m in comps}, "ancho_origen_vehiculares": dict(Counter(a["p"]["ancho_origen"] for a in ar if veh(a))), "sentido_vehiculares": dict(Counter(f"{a['p']['sentido']} ({a['p']['sentido_origen']})" for a in ar if veh(a))),
                "unico_paso_vehicular_tramos": nt(lambda a: a["p"]["unico_paso_veh"])},
        "peligro": {"observado_si": {k: dict(tramos=nt(lambda a: a["h"][f"obs_{k}"] == "si"), km=km(lambda a: a["h"][f"obs_{k}"] == "si"), km_vehiculares=km(lambda a: veh(a) and a["h"][f"obs_{k}"] == "si")) for k in ("30oct", "2nov", "21nov", "ortofotos")},
                "observado_posible": {k: dict(tramos=nt(lambda a: a["h"][f"obs_{k}"] == "posible"), km=km(lambda a: a["h"][f"obs_{k}"] == "posible")) for k in ("30oct", "2nov", "21nov", "ortofotos")},
                "dominio_2d": {k: dict(tramos=nt(lambda a: a["h"]["m_dominio"] == k), km=km(lambda a: a["h"]["m_dominio"] == k)) for k in ("dentro", "parcial", "fuera")},
                "km_vehiculares_en_dominio": km(lambda a: veh(a) and dom(a)),
                "modelado": {e: {m: dict(tramos=nt(lambda a: a["h"][f"m_{e}_corte_{m}"] == 1), km=km(lambda a: a["h"][f"m_{e}_corte_{m}"] == 1), km_vehiculares=km(lambda a: veh(a) and a["h"][f"m_{e}_corte_{m}"] == 1)) for m in UMBRAL} for e in ESCENARIOS},
                "concordancia_b_liviano_vehiculares": dict(Counter(str(a["h"]["m_concordancia_b_liviano"]) for a in ar if veh(a))),
                "contraste_21nov_en_dominio": {"tramos_obs_si": nt(lambda a: dom(a) and a["h"]["obs_21nov"] == "si"), "de_ellos_b_central_corta_liviano": nt(lambda a: dom(a) and a["h"]["obs_21nov"] == "si" and a["h"]["m_b_central_corte_liviano"] == 1), "de_ellos_b_central_seco_<0.1m": nt(lambda a: dom(a) and a["h"]["obs_21nov"] == "si" and a["h"]["m_b_central_h_m"] < .1), "tramos_obs_si_fuera_de_susc_hand": nt(lambda a: a["h"]["obs_21nov"] == "si" and a["h"]["sus_hand"] == 0)},
                "contraste_foto_21nov_por_tramo (eventos distintos)": foto,
                "susceptibilidad_hand_km": {str(k): km(lambda a: a["h"]["sus_hand"] == k) for k in range(4)}, "corre_canada_gad_km": km(lambda a: a["h"]["sus_corre_canada_gad"] == 1), "areas_clasificadas": O.areas},
        "cruces": {"total": len(cru), "nuevos_drenaje_usfq": n, "criticidad": dict(Counter(p["criticidad"] for _, p in cru)), "observado": dict(Counter(p["observado"] for _, p in cru)), "sin_tramo_a_30m": sum(p["id_tramo"] is None for _, p in cru)},
        "refugios": {"total": len(ref), "semaforo": dict(Counter(p["semaforo"] for _, p in ref)), "expuesto_observado": dict(Counter(p["expuesto_observado"] for _, p in ref)), "expuesto_modelado": dict(Counter(p["expuesto_modelado"] for _, p in ref)), "aislados_de_sus_vecinos": {k: sum(k in (p["aislado_de_sus_vecinos_en"] or "").split() for _, p in ref) for k in KS},
                     "puerta_cortada": {k: sum(k in (p["puerta_cortada_en"] or "").split() for _, p in ref) for k in KS}, "con_capacidad": sum(p["capacidad_personas"] is not None for _, p in ref)},
        "demanda": {"viviendas_sngr": len(viv), "personas": round(totp), "edificaciones": len(ed), "por_fuente": dict(Counter(p["fuente"] for _, p in ed)), "fuera_de_barrios": fuera, "viviendas_a_mas_de_100m_de_la_red": sum(d > 100 for _, d, _ in anc["pie"])},
        "personas_sin_refugio_alcanzable_preliminar": {f"{k}, {m}": round(sum(v[f"personas_sin_refugio_{k}_{m}"] for v in bar.values())) for k, m in CASOS},
        "idem, sin descartar sitios que solo inunda el modelo": sin_descarte,
        "puerto_ayora_bellavista": prueba, "umbrales_h_hv_v": UMBRAL}
    (SAL / "resumen.json").write_text(json.dumps(res, ensure_ascii=False, indent=1)); print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    empacar(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[1] == "empacar" else main()
