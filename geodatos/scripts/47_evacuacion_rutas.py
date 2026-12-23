# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Redes y evacuación ante inundaciones en Santa Cruz: islas, rutas, refugios, tramos críticos y calles libres.

Lee lo que deja 46_evacuacion_base.py y el calado cada 10 min del script 24. No corre el modelo 2D. Escribe en
estudios/santa-cruz-evacuacion/datos/rutas/ (EPSG:4326) y resumen_rutas.json.

Escenarios (qué tramos están cerrados):
  seco                 ninguno (línea base: lo que ya está desconectado sin lluvia)
  b_bajo/central/alto  modelo 2D del 30-oct con los umbrales de 46_evacuacion_base.py, por modo
  obs_21nov            calles con agua observada «si» el 21-nov, más los cierres que cuentan los reportes (ver CORTES_RELATO)
  obs_21nov_posible    lo mismo, más lo «posible»
  obs_30oct_2nov       observado «si» el 30-oct o el 2-nov (muy incompleto: 0,8 km)
  plan                 b_central más todo lo observado «si». Escenario de planificación: el modelo no anula lo observado
  estres               b_alto más todo lo observado «si» o «posible»
Lo observado cierra los tres modos: es un supuesto (los reportes rara vez dan profundidad). Sin reporte no significa seco.

Modos: pie (niños y adultos sanos, en buenas condiciones: WRL TR 2014/07, tabla 4-1); pie_vulnerable (bebés, personas mayores o con movilidad
reducida: la nota 2 de esa tabla dice que deben evitar el agua en cualquier condición); liviano (solo vías aptas para cualquier auto, sin las pistas de 4x4); emergencia (incluye las «condicionado»).

Refugios: conjunto A = techado (o declarado techado por el COE), con posición confiable, sin agua observada en su huella y sin
agua modelada (b_central; b_alto en los de estrés). Conjunto B = A más los que el modelo inunda pero ya funcionaron en 2026
(RF-01 y RF-02: hay que comprobarlos). A se usa en los escenarios con modelo; B, en seco y en los observados. El conjunto mínimo
sale solo de A en todos los escenarios. «Con refugio» quiere decir «tiene camino a un candidato»: ni aptitud ni plazas están comprobadas.
Un sitio con agua reportada y sede por confirmar (RF-10, RF-11) no entra en ninguno.

Uso (desde geodatos/): .venv/bin/python -I scripts/47_evacuacion_rutas.py
"""
import csv, heapq, importlib.util, itertools, json, math, pathlib, sys
from collections import Counter, defaultdict
import numpy as np, shapely
from scipy.optimize import Bounds, LinearConstraint, linprog, milp
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.stats import spearmanr
from shapely.geometry import Point, shape, mapping
from shapely.ops import unary_union
from shapely.strtree import STRtree

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
_s = importlib.util.spec_from_file_location("base46", ROOT / "scripts/46_evacuacion_base.py"); B46 = importlib.util.module_from_spec(_s); _s.loader.exec_module(B46)
ENT = ROOT / "estudios/santa-cruz-evacuacion/datos"; SAL = ENT / "rutas"; SAL.mkdir(exist_ok=True)

MODOS = ("pie", "pie_vulnerable", "liviano", "emergencia")
MODO_TXT = {"pie": "a pie, niños y adultos sanos en buenas condiciones", "pie_vulnerable": "a pie, personas vulnerables (bebés, mayores, movilidad reducida)", "liviano": "en auto liviano", "emergencia": "en vehículo de emergencia"}
# La fuente no da calado admisible para personas vulnerables: dice que eviten el agua. 0,15 m es un supuesto propio: lo menos que el modelo (celdas de 30 m)
# permite llamar «sin vadear». El h·v apenas cuenta con tan poca agua. Lo observado cierra igual que para los demás.
UMBRAL_VULNERABLE = (.15, .4, 3.)
ESC = ("seco", "b_bajo", "b_central", "b_alto", "obs_21nov", "obs_21nov_posible", "obs_30oct_2nov", "plan", "estres")
PRINCIPALES = ("seco", "b_central", "b_alto", "obs_21nov", "plan", "estres")
CON_MODELO = {"b_bajo", "b_central", "b_alto", "plan", "estres"}
V_GRUPO, V_ADULTO = 0.75, 1.1        # m/s: grupo con niños o adultos mayores (el que se usa) y adulto solo. Supuestos
ACCESO_M = 60                        # un refugio se alcanza por cualquier tramo abierto a esta distancia (o el más cercano + 15 m)
ACCESO_VIV_M = {"pie": 1e9, "pie_vulnerable": 1e9, "liviano": 150, "emergencia": 150}
ISLA_MIN = 30                        # personas: por debajo, el trozo de red cuenta como fragmento
# Cierres que cuentan los reportes del 21-nov y que la base no cierra del todo (dejaba «posible», o un rodeo que contradice el relato).
# Criterio único: todo reporte ubicado del 21-nov que diga «no hay paso», «no hay salida», «calle cortada» o «aislado» cierra las vías a la distancia de su
# precisión (60-160 m). No se cierran los que no se pueden ubicar (h061, accesos a Cázares; un acceso junto al pozo profundo, ±300 m). Fuentes de cada uno en RELATO_FUENTES.
# Punto y radio en metros; r = reporte curado, h = datos/hechos_historicos.json.
CORTES_RELATO = {
    "Curva Brava": (-90.325905, -0.71333, 160),        # r21, h051: sin paso de 05:42 a 11:02 (ECU 911: 08:20 a 12:10). Incluye el lazo residencial sobre la misma encañada
    "Parque Artesanal": (-90.33068, -0.71764, 100),    # r32, h057: sin paso a las 07:48; no dice en qué calle, precisión 100 m
    "Estadio de Bellavista": (-90.326541, -0.69496, 100),   # r25, h056: a las 07:34 no hay paso a la parte alta ni a Santa Rosa
    "Pelican Bay": (-90.31356, -0.73978, 60),           # r19: calle cortada por la corriente a las 07:25; ubicación a nivel de barrio
    "Cementerio": (-90.30939, -0.74213, 80),            # r33, h058: sin salida de 08:58 a 09:38
    "Salida de Miramar": (-90.32679, -0.71092, 80)}     # r23, h054: la salida estaba «colapsada»
RELATO_FUENTES = {"Curva Brava": ("r21, h051", "varias fuentes"), "Parque Artesanal": ("r32, h057", "una fuente, sin verificar; no dice en qué calle"), "Estadio de Bellavista": ("r25, h056", "varias fuentes; que cruce toda la encañada a 300 m es un supuesto propio"),
                  "Pelican Bay": ("r19", "2 fuentes; ubicación a nivel de barrio"), "Cementerio": ("r33, h058", "4 fuentes"), "Salida de Miramar": ("r23, h054", "la salida estaba «colapsada»"), "El Bosque": ("r24, h055", "varias fuentes")}
ENCANADA_ESTADIO_M = 300             # la encañada del estadio (trazo de drenaje USFQ más cercano) corta también las calles que la cruzan a esta distancia: si no, un rodeo de 700 m contradice el «no hay paso a Santa Rosa»
BARRIO_AISLADO = "EL BOSQUE"         # r24, h055: aislado entre dos encañadas de 05:27 a 08:03. Se cierran las vías que cruzan el borde del barrio; dentro se circula
TECHADO_DECLARADO = {"RF-05"}        # el COE la anunció como «espacio techado»; la base no tiene el dato
# Reportes del 21-nov que están en reportes.json como «sin_ubicar» y no en el geojson
AGUA_SEDE_POR_CONFIRMAR = {i: "agua dentro del coliseo del «Colegio San Francisco» el 21-nov, de 08:15 a 08:34 (r27, h101); no se sabe si es esta sede o la otra" for i in ("RF-10", "RF-11")}
ACCESO_REPORTADO = {i: "el 21-nov la encañada de Las Monjas se desbordó y corrió junto a la vía a El Cascajo, de 09:40 a 11:08 (r44, una fuente, sin ubicar): comprobar el acceso" for i in ("RF-18", "RF-37")}
SIN_UBICAR = [dict(reporte="r26", lugar="Divino Niño", que="la encañada baja con mucho caudal, 03:06 a 05:05", efecto="no cierra nada: sin coordenada; afecta a la iglesia Divino Niño, que fue refugio"),
              dict(reporte="r27, h101", lugar="Colegio San Francisco", que="el coliseo se inunda, 08:15 a 08:34", efecto="RF-10 y RF-11 quedan «sede por confirmar» y fuera de los candidatos"),
              dict(reporte="r29", lugar="sector de la cabeza de Darwin, La Cascada", que="primera planta tapada desde las 04:47; pedidos de rescate hasta las 14:14", efecto="no cierra nada nuevo: las calles de La Cascada ya están cerradas; alarga la duración"),
              dict(reporte="r44", lugar="vía a El Cascajo, encañada de Las Monjas", que="se desborda junto a la vía, 09:40 a 11:08", efecto="no cierra nada: sin coordenada; anotado en RF-18 y RF-37")]
ANTECEDENTE_COLISEO = "En 1982-83 se inundó el sector del actual Coliseo y hubo que sacar a nado a un residente (recopilación de Neon, confianza alta, ±1500 m, pero nombra el sitio). La ortofoto de 2026 muestra lodo y charcos junto a la cancha (HU-051)"
NO_ASIGNAR = {"RF-01", "RF-02"}      # el modelo los inunda: ninguna vivienda se asigna a ellos en viviendas_rutas.geojson, tampoco en seco ni con lo observado
NO_CONFIRMADO = {"RF-02"}            # el modelo lo inunda y hay antecedentes: no cuenta como candidato hasta comprobar cota y marcas
M2_PERSONA = 3.5                     # m² techados por persona (Esfera): plazas orientativas por huella, sin descontar muros ni otros usos
CAPACIDAD_OFICIAL = [dict(plazas=1000, sitios="RF-03, RF-06, RF-01, RF-07 y RF-05 juntos (lista de cinco del COE, 31-oct)", fuente="h077"), dict(plazas=500, sitios="RF-02 y RF-03 juntos", fuente="h076")]
TRAMO_DECISIVO = "T00516"            # calle sin nombre de 48 m junto a Delfín: que se corte o no mueve unas 1 800 personas
MISMO_EDIFICIO = {"RF-28": "RF-12", "RF-35": "RF-13"}
OCUPACION_2026 = {"RF-01": 221, "RF-02": 110, "RF-03": 65, "RF-05": 21, "RF-07": 200}   # máximo registrado; fuentes en USO_2026
USO_2026 = {  # SitRep 08 (corte 7-nov) y 05 (corte 2-dic) de la SNGR, leídos aquí; lo marcado con h viene de datos/hechos_historicos.json
    "RF-01": "Refugio principal desde el 3 o 4-nov-2026: 221 personas el 21-nov (h079) y 143 el 2-dic (SitRep 05). El 21-nov, a las 07:59, se avisó de que las vías para llegar estaban inundadas (r20)",
    "RF-02": "Primer refugio del 31-oct-2026: 100 o 110 personas ese día, 76 el 1-nov (h074)",
    "RF-03": "65 personas el 31-oct-2026 (h075)",
    "RF-05": "Refugio del 13 al 30-nov-2026, entre 13 y 21 personas (h082); lista del COE del 31-oct",
    "RF-06": "Designado el 31-oct, el 14-nov y el 21-nov-2026; sin ocupación registrada (h084)",
    "RF-07": "Refugio del 31-oct al 4-nov-2026 (SitRep 08), unas 200 personas según prensa (h078). El nombre también es el de la sede junto al hospital (RF-08): confirmar cuál se abrió"}
BASES = {"MUELLE": ("Muelle de Puerto Ayora (carga)", -90.313774, -0.748261), "ARMADA": ("Capitanía y oficinas de la Armada", -90.31229, -0.74727),
         "BOMBEROS": ("Cuerpo de Bomberos", -90.32116, -0.741158), "PNG": ("Rampa del muelle del Parque Nacional", -90.30667, -0.74168)}
DURACION = dict(lectura="Los escenarios son el máximo: no dicen cuánto dura el corte. El 21-nov el aislamiento duró más que la crecida y el aviso llegó de noche, entre las 03:00 y las 04:40 (h087).", cierres=[
    dict(lugar="Curva Brava", fecha="2026-11-21", desde="05:42", hasta="11:02", horas=5.3, fuente="r21, h051 (chats)"), dict(lugar="Curva Brava", fecha="2026-11-21", desde="08:20", hasta="12:10", horas=3.8, fuente="h051 (ECU 911)"),
    dict(lugar="El Bosque", fecha="2026-11-21", desde="05:27", hasta="08:03", horas=2.6, fuente="r24, h055"), dict(lugar="La Unión: unas 100 personas sin acceso de autos", fecha="2026-11-21", desde="05:49", hasta="después de las 18:10", horas=">12", fuente="r12, h060; el inicio es la hora en que el agua llega a la cancha"),
    dict(lugar="Ignacio Hernández", fecha="2026-11-21", desde="06:29", hasta="después de las 12:32", horas=">6", fuente="r10, h059"), dict(lugar="Calle Miconia, tapada por una palizada", fecha="2026-11-23", desde="21-nov", hasta="después del 23-nov a las 11:31", horas=">48", fuente="h062")])
BLOQUEOS = dict(documentados=["calles y pasajes angostos de La Cascada (h023)", "escombros y palizadas: calle Miconia y pasaje 5, 23-nov (h062, h063)", "maquinaria que no cabía en los pasajes, 24-nov (h064)", "autos hundidos y señales dentro de La Cascada, 31-oct (crónica de Bitácora Ambiental)"],
    no_confirmado="Botes bloqueados por vehículos estacionados: es un recuerdo del equipo (confianza baja), sin ninguna fuente. No entra en el modelo ni justifica la clase b, que se apoya en el ancho y el giro que pide un remolque.")
PEDIDOS = ["ECU 911: cámaras y registro de llamadas del 30-31 de octubre y del 21 de noviembre (calles, horas, bloqueos)", "Bomberos, Armada y Parque Nacional: partes con las rutas reales de los botes, los puntos de botadura y las horas",
    "COE cantonal y Distrito de Educación: capacidad por refugio, llaves, y cuál de las dos sedes del Colegio Nacional Galápagos se abrió el 31-oct", "GAD: plan de contingencia de 2026, ordenanza de estacionamiento y anchos de calle"]
HOSPITAL = (-90.313807, -0.747136)
BOTE_H = 0.45                        # m de agua para que flote un zodiac cargado (supuesto operativo)

utm, geo, r = B46.utm, B46.geo, B46.r


def escribir(nombre, filas, nota):
    feats = [{"type": "Feature", "geometry": mapping(geo(g)), "properties": p} for g, p in filas]
    def corto(c): return [corto(x) for x in c] if isinstance(c[0], (list, tuple)) else [round(c[0], 6), round(c[1], 6)]
    for f in feats: f["geometry"] = {"type": f["geometry"]["type"], "coordinates": corto(f["geometry"]["coordinates"])}
    meta = {"nota": nota, "aviso": "Estimación técnica propia de SOS Galápagos (USFQ), no dato oficial. Los refugios los habilita el COE.", "licencia": "ODbL 1.0 (deriva de OpenStreetMap)"}
    (SAL / nombre).write_text(json.dumps({"type": "FeatureCollection", "name": nombre.split(".")[0], "metadata": meta, "features": feats}, ensure_ascii=False, separators=(",", ":")))


def leer_csv(p):
    def v(x):
        if x == "": return None
        try: return float(x)
        except ValueError: return x
    return {q["id"]: {k: v(x) for k, x in q.items() if k != "id"} for q in csv.DictReader(open(p))}


# ================================================================ datos
def cargar():
    pel = leer_csv(ENT / "peligro_tramos.csv"); T = []
    for f in json.loads((ENT / "red_vial.geojson").read_text())["features"]:
        p = f["properties"]; T.append(dict(p, g=utm(shape(f["geometry"])), h=pel[p["id"]]))
    V = [dict(f["properties"], g=utm(shape(f["geometry"]))) for f in json.loads((ENT / "demanda_viviendas.geojson").read_text())["features"]]
    R = [dict(f["properties"], g=utm(shape(f["geometry"]))) for f in json.loads((ENT / "refugios_candidatos.geojson").read_text())["features"]]
    return T, V, R


class Red:
    """Red vial en arreglos. Un tramo cerrado no se atraviesa; una vivienda cuyo tramo está cerrado no tiene salida."""

    def __init__(s, T, V, R):
        s.T, s.V, s.R = T, V, R; s.nT, s.nV, s.nR = len(T), len(V), len(R)
        nid = {}; s.eu = np.array([nid.setdefault(t["u"], len(nid)) for t in T]); s.ev = np.array([nid.setdefault(t["v"], len(nid)) for t in T]); s.nN = len(nid)
        s.w = np.array([t["longitud_m"] for t in T]); s.pob = np.array([v["personas"] for v in V]); s.sentido = np.array([t["sentido"] for t in T])
        ap = {"pie": lambda t: t["apto_pie"] == "si", "pie_vulnerable": lambda t: t["apto_pie"] == "si", "liviano": lambda t: t["apto_vehiculo"] == "si", "emergencia": lambda t: t["apto_emergencia"] != "no"}
        s.apto = {m: np.array([ap[m](t) for t in T]) for m in MODOS}
        s.bloque = np.array([t["id_via"] for t in T]); gs = np.array([t["g"] for t in T]); vg = np.array([v["g"] for v in V])
        s.vt, s.vdu, s.vdv, s.vd = {}, {}, {}, {}; s.acc = {}
        for m in MODOS:
            i = np.flatnonzero(s.apto[m]); s.vt[m], s.vdu[m], s.vdv[m], s.vd[m] = s.enganchar(vg, i, gs)
            arb = STRtree(gs[i]); s.acc[m] = []
            for q in R:
                d0 = gs[i[arb.nearest(q["g"])]].distance(q["g"]); mx = max(ACCESO_M, d0 + 15); c = i[arb.query(q["g"].buffer(mx))]
                s.acc[m].append([(t, *[gs[t].distance(q["g"]) + x for x in (gs[t].project(q["g"]), s.w[t] - gs[t].project(q["g"]))]) for t in c if gs[t].distance(q["g"]) <= mx])
        s.gs = gs

    def enganchar(s, pts, i, gs):
        t = i[STRtree(gs[i]).nearest(pts)]; d = shapely.distance(gs[t], pts); a = shapely.line_locate_point(gs[t], pts)
        return t, d + a, d + np.maximum(s.w[t] - a, 0), d

    def matriz(s, abierto, sentido=False):
        """CSR dirigida, con la arista más corta de cada par (scipy suma las repetidas), y el tramo de cada arista."""
        i = np.flatnonzero(abierto); a, b_ = s.eu[i], s.ev[i]
        ida = np.ones(len(i), bool) if not sentido else s.sentido[i] != "inverso"; vta = np.ones(len(i), bool) if not sentido else s.sentido[i] != "directo"
        # se busca del refugio hacia afuera: la arista guardada es la contraria al avance de la gente
        x = np.r_[b_[ida], a[vta]]; y = np.r_[a[ida], b_[vta]]; w = np.r_[s.w[i][ida], s.w[i][vta]]; t = np.r_[i[ida], i[vta]]
        o = np.lexsort((w, y, x)); x, y, w, t = x[o], y[o], w[o], t[o]; k = np.r_[True, (np.diff(x) != 0) | (np.diff(y) != 0)] & (x != y)
        return x[k], y[k], np.maximum(w[k], .01), t[k]

    def resolver(s, m, cerrado, refs, sentido=False, arbol=True):
        """Distancia y árbol desde cada refugio a todos los nodos. refs = índices de R."""
        ab = s.apto[m] & ~cerrado; x, y, w, t = s.matriz(ab, sentido); X, Y, W = [x], [y], [w]
        for k, q in enumerate(refs):
            mej = {}
            for tr, du, dv in s.acc[m][q]:
                if ab[tr]:
                    for n, d in ((s.eu[tr], du), (s.ev[tr], dv)): mej[n] = min(d, mej.get(n, 1e18))
            X.append(np.full(len(mej), s.nN + k)); Y.append(np.array(list(mej), int)); W.append(np.array(list(mej.values()), float) + .01)
        n = s.nN + len(refs); M = csr_matrix((np.concatenate(W), (np.concatenate(X).astype(int), np.concatenate(Y).astype(int))), shape=(n, n))
        if not len(refs): return dict(D=np.zeros((0, n)), P=None, refs=refs, ab=ab, tr={})
        res = dijkstra(M, indices=np.arange(s.nN, n), return_predecessors=arbol); D, P = res if arbol else (res, None)
        return dict(D=D, P=P, refs=refs, ab=ab, tr=dict(zip(zip(x.tolist(), y.tolist()), t.tolist())) if arbol else None)

    def viviendas(s, m, S):
        """Distancia de cada vivienda a cada refugio, y el nodo por el que sale."""
        D = S["D"]; t = s.vt[m]; a = D[:, s.eu[t]] + s.vdu[m]; b_ = D[:, s.ev[t]] + s.vdv[m]
        d = np.minimum(a, b_); nod = np.where(a <= b_, s.eu[t], s.ev[t]); malo = ~S["ab"][t] | (s.vd[m] > ACCESO_VIV_M[m]); d[:, malo] = np.inf
        return d, nod

    def islas(s, m, cerrado):
        ab = s.apto[m] & ~cerrado; i = np.flatnonzero(ab)
        lab = connected_components(csr_matrix((np.ones(len(i)), (s.eu[i], s.ev[i])), shape=(s.nN, s.nN)), directed=False)[1]
        con = np.zeros(s.nN, bool); con[s.eu[i]] = con[s.ev[i]] = True; lab = np.where(con, lab, -1)
        t = s.vt[m]; v = np.where(ab[t] & (s.vd[m] <= ACCESO_VIV_M[m]), lab[s.eu[t]], -1)
        return lab, v


def main():
    T, V, R = cargar(); red = Red(T, V, R); pob = red.pob; tot = pob.sum(); H = {k: np.array([t["h"][k] for t in T], object) for k in T[0]["h"]}
    idr = [q["id"] for q in R]; idt = np.array([t["id"] for t in T]); barrios = B46.leer("capas/final/barrios.geojson")
    U = lambda lo, la: Point(B46._a.transform(lo, la)); print("red", red.nT, "viviendas", red.nV, flush=True)
    tb = STRtree([g for g, _ in barrios]); cen = np.array([t["g"].interpolate(.5, True) for t in T])
    tbar = np.array([None] * red.nT, object)
    for i, j in zip(*tb.query(cen, predicate="within")): tbar[i] = barrios[j][1]["nombre"]
    casco = np.array([b_ is not None for b_ in tbar])

    # ------------------------------------------------ cierres (celda por celda del modelo, sin el redondeo a 2 decimales del CSV)
    UMB = B46.UMBRAL | {"pie_vulnerable": UMBRAL_VULNERABLE}; M = B46.Modelo(); cels = [M.celdas(B46.puntos_de(g))[0] for g in red.gs]; tc_ = np.repeat(np.arange(red.nT), [len(c) for c in cels]); fc = np.array([x for c in cels for x in c])
    MAG = {e: tuple(M.d[f"{e}_{k}"][fc[:, 0], fc[:, 1]].astype(float) for k in ("h", "hv", "v")) for e in B46.ESCENARIOS}
    def corte(e, m, u=None):
        u = u or UMB[m]; h, hv, v = MAG[e]; q = (h > u[0]) | (hv > u[1]) | (v > u[2])
        if len(u) > 3: q |= (h + v * v / 19.62 >= u[3]) & (h > .05)
        return np.bincount(tc_, q, minlength=red.nT) > 0
    for e in B46.ESCENARIOS:
        for m in B46.UMBRAL.keys() & set(MODOS): assert (corte(e, m) == np.array([x == 1 for x in H[f"m_{e}_corte_{m}"]])).all(), "los cortes no coinciden con la base"
    obs = {k: H[f"obs_{k}"] for k in ("21nov", "30oct", "2nov")}
    usable = np.array([t["apto_pie"] == "si" or t["apto_vehiculo"] != "no" for t in T])
    REL = {k: np.array([g.distance(U(lo, la)) <= d for g in red.gs]) & usable for k, (lo, la, d) in CORTES_RELATO.items()}
    pe = U(*CORTES_RELATO["Estadio de Bellavista"][:2]); dren = min((g for g, _ in B46.leer("datos/usfq_geografia/drenaje_santa_cruz.geojson")), key=lambda g: g.distance(pe))
    REL["Estadio de Bellavista"] |= np.array([g.crosses(dren) and g.distance(pe) <= ENCANADA_ESTADIO_M for g in red.gs]) & usable
    zb = unary_union([g for g, p in barrios if p["nombre"] == BARRIO_AISLADO]); REL["El Bosque"] = np.array([g.crosses(zb) for g in red.gs]) & usable
    relato = np.logical_or.reduce(list(REL.values())); print("cierres añadidos por relato:", {k: int((x & (obs["21nov"] != "si")).sum()) for k, x in REL.items()}, flush=True)
    si21 = (obs["21nov"] == "si") | relato; po21 = si21 | (obs["21nov"] == "posible"); siv = (obs["30oct"] == "si") | (obs["2nov"] == "si"); pov = siv | (obs["30oct"] == "posible") | (obs["2nov"] == "posible")
    osr = (obs["21nov"] == "si") | siv; osi = si21 | siv   # osr: agua observada en la calle; osi: además, cierres por relato (zona sin calle exacta)
    opo = po21 | pov; cero = np.zeros(red.nT, bool)
    def cerrados(e, m, u=None):
        return {"seco": lambda: cero, "obs_21nov": lambda: si21, "obs_21nov_posible": lambda: po21, "obs_30oct_2nov": lambda: siv, "plan": lambda: corte("b_central", m, u) | osi,
                "estres": lambda: corte("b_alto", m, u) | opo}.get(e, lambda: corte(e, m, u))()

    # ------------------------------------------------ refugios por escenario
    oficial = {i for i, q in enumerate(R) if q["estado"] in ("usado_2026", "oficial") or q["id"] in USO_2026}
    conjB = [i for i, q in enumerate(R) if (q["expuesto_modelado"] != "si" or i in oficial) and (q["techado"] == "si" or q["id"] in TECHADO_DECLARADO) and q["posicion"] != "dudosa" and q["expuesto_observado"] != "si" and q["id"] not in AGUA_SEDE_POR_CONFIRMAR]
    def refs(e, c=None):
        c = c or ("A" if e in CON_MODELO else "B")
        if c == "B": return conjB
        mal = ("si", "solo_b_alto") if e in ("b_alto", "estres") else ("si",); return [i for i in conjB if R[i]["expuesto_modelado"] not in mal]
    sinref = lambda d: ~np.isfinite(d.min(0)) if len(d) else np.ones(red.nV, bool)
    P_ = lambda x: int(round(pob[x].sum()))

    # ------------------------------------------------ regresión con las cifras preliminares de la base (definición vieja)
    base = json.loads((ENT / "resumen.json").read_text()); reg = {}
    util = [i for i, q in enumerate(R) if q["semaforo"] != "agua_observada" and q["techado"] == "si" and q["posicion"] != "dudosa"]
    nidx = {}; [nidx.setdefault(t[k], n) for t, a, b_ in zip(T, red.eu, red.ev) for k, n in (("u", a), ("v", b_))]
    for clave, val in base["personas_sin_refugio_alcanzable_preliminar"].items():
        e, m = clave.split(", "); ok = red.apto["pie"] if m == "pie" else np.array([t["apto_vehiculo"] != "no" for t in T])
        cer = {"obs_21nov": obs["21nov"] == "si", "obs_21nov_o_posible": obs["21nov"] != "sin_reporte", "obs_30oct_2nov": siv, "obs_30oct_2nov_o_posible": pov}.get(e); us = util if cer is not None else [i for i in util if R[i]["expuesto_modelado"] != "si"]
        i = np.flatnonzero(ok & ~(cer if cer is not None else corte(e, m))); lab = connected_components(csr_matrix((np.ones(len(i)), (red.eu[i], red.ev[i])), shape=(red.nN, red.nN)), directed=False)[1]
        c = "nodo_pie" if m == "pie" else "nodo_vehiculo"; buenos = {lab[nidx[R[k][c]]] for k in us}; reg[clave] = (val, P_(np.array([lab[nidx[v[c]]] not in buenos for v in V])))
    print("regresión base/esta:", reg, flush=True)
    assert all(abs(a - b_) <= 1 for a, b_ in reg.values()), "no se reproduce la base"

    # ------------------------------------------------ islas, rutas y viviendas
    def extremo_seco(e, m, S, nor):
        """El tramo cortado no se atraviesa, pero la vivienda puede salir por el extremo al que llega sin pisar agua del modelo. No vale para lo observado."""
        k = {"plan": "b_central", "estres": "b_alto"}.get(e, e); u = UMB[m]; bl = osi if e == "plan" else opo if e == "estres" else cero; t = red.vt[m]; ok = np.zeros(red.nV, bool); D = S["D"].min(0) if len(S["D"]) else np.full(red.nN, np.inf)
        bad = (np.nan_to_num(M.d[f"{k}_h"]) > u[0]) | (np.nan_to_num(M.d[f"{k}_hv"]) > u[1]) | (np.nan_to_num(M.d[f"{k}_v"]) > u[2])
        def moja(g, a, b_):
            q = [g.interpolate(x) for x in np.linspace(a, b_, max(2, int(abs(b_ - a) / 2) + 1))]; return any(bad[tuple(c)] for c in M.celdas([(x.x, x.y) for x in q])[0])
        for v in np.flatnonzero(nor & ~S["ab"][t] & ~bl[t] & (red.vd[m] <= ACCESO_VIV_M[m])):
            i = t[v]; g = red.gs[i]; x = g.project(V[v]["g"]); ok[v] = np.isfinite(D[red.eu[i]]) and not moja(g, x, 0) or np.isfinite(D[red.ev[i]]) and not moja(g, x, g.length)
        return ok
    SOL, RES, isl_f, bar_f = {}, {}, [], []; VP = [dict(id=v["id"], personas=v["personas"], barrio=v["barrio"], parroquia=v["parroquia"]) for v in V]
    ev_mod = np.array([sum((t["h"][f"m_{e}_corte_liviano"] or 0) == 1 for e in ("b_bajo", "b_central", "b_alto")) for t in T])
    def evidencia(i):
        o = "observado" if osr[i] else "cierre según relato, calle sin precisar" if osi[i] else "posible" if opo[i] else None; m = f"modelo {ev_mod[i]}/3" if ev_mod[i] else None
        return " + ".join(x for x in (o, m) if x) or ("susceptibilidad" if (T[i]["h"]["sus_hand"] or 0) >= 2 else "sin modelo" if T[i]["h"]["m_dominio"] != "dentro" else "sin evidencia de agua")
    def nombres(ix, n=5):
        c = Counter()
        for i in ix: c[T[i]["nombre"] or f"(sin nombre, {tbar[i] or 'fuera de barrios'})"] += red.w[i]
        return [k for k, _ in c.most_common(n)]
    LAB = {}
    for e in ESC:
        for m in MODOS:
            cer = cerrados(e, m); us = refs(e); S = red.resolver(m, cer, us); d, nod = red.viviendas(m, S); lab, vl = red.islas(m, cer); LAB[e, m] = (lab, vl)
            SOL[e, m] = (S, d, nod); nor = sinref(d); t = red.vt[m]; dB = d if us is conjB else red.viviendas(m, red.resolver(m, cer, conjB, arbol=False))[0]
            w = np.bincount(vl[vl >= 0], pob[vl >= 0], minlength=lab.max() + 1); nv = np.bincount(vl[vl >= 0], minlength=lab.max() + 1); gr = [i for i in np.argsort(-w) if w[i] >= ISLA_MIN]
            cort = cer[t]; lejos = red.vd[m] > ACCESO_VIV_M[m]; mn = d.min(0) if len(d) else np.full(red.nV, np.inf)
            q = dict(islas_30_personas_o_mas=len(gr), fragmentos_con_gente=int(((w > 0) & (w < ISLA_MIN)).sum()), personas_en_fragmentos=int(round(w[w < ISLA_MIN].sum())), personas_isla_mayor=int(round(w[gr[0]])) if gr else 0,
                     viviendas_sin_refugio=int(nor.sum()), personas_sin_refugio=P_(nor), personas_en_calle_cortada=P_(cort & ~lejos), personas_lejos_de_via_apta=P_(lejos), personas_encerradas_en_isla_sin_refugio=P_(nor & ~cort & ~lejos),
                     personas_sin_refugio_conjunto_B=P_(sinref(dB)), personas_sin_refugio_sin_contar_RF02=P_(sinref(d[[j for j, i in enumerate(us) if idr[i] not in NO_CONFIRMADO]])), refugios_usados=len(us))
            if e in CON_MODELO: q["personas_sin_refugio_si_salen_por_el_extremo_seco"] = P_(nor & ~extremo_seco(e, m, S, nor))
            if m in ("pie", "pie_vulnerable"):
                for mi in (15, 30, 60): q[f"personas_a_{mi}_min_o_menos"] = P_(mn / V_GRUPO / 60 <= mi)
                f = np.isfinite(mn); o = np.argsort(mn[f]); cp = np.cumsum(pob[f][o]); q["mediana_m"] = int(mn[f][o][np.searchsorted(cp, cp[-1] / 2)]) if f.any() else None
            RES[f"{e}, {m}"] = q
            # islas y barreras
            nombre = {k: f"{n + 1}" for n, k in enumerate(gr)}; te = np.flatnonzero(red.apto[m] & ~cer); tc = np.flatnonzero(red.apto[m] & cer); vecinos = defaultdict(set); bars = defaultdict(list)
            if len(tc):
                cc = connected_components(csr_matrix((np.ones(len(tc)), (red.eu[tc], red.ev[tc])), shape=(red.nN, red.nN)), directed=False)[1]
                for i in tc:
                    bars[cc[red.eu[i]]].append(i)
                for k, ix in bars.items():
                    toca = {nombre[lab[n]] for i in ix for n in (red.eu[i], red.ev[i]) if lab[n] in nombre}
                    if len(toca) >= 2 and e in PRINCIPALES:
                        bar_f.append((shapely.union_all(red.gs[ix]), dict(escenario=e, modo=m, separa_islas=" ".join(sorted(toca, key=int)), longitud_m=int(red.w[ix].sum()), calles="; ".join(nombres(ix, 8)),
                                      m_observados=int(red.w[[i for i in ix if osi[i]]].sum()), m_solo_modelo=int(red.w[[i for i in ix if not osi[i] and not opo[i]]].sum()))))
                    for z in toca: vecinos[z] |= {i for i in ix if lab[red.eu[i]] >= 0 and nombre.get(lab[red.eu[i]]) == z or lab[red.ev[i]] >= 0 and nombre.get(lab[red.ev[i]]) == z}
            if e not in PRINCIPALES: continue
            arb = {k: te[lab[red.eu[te]] == k] for k in gr}
            rl = {i: {lab[n] for x in red.acc[m][i] if S["ab"][x[0]] for n in (red.eu[x[0]],)} for i in range(red.nR)}
            for k in gr:
                en = vl == k; g = shapely.buffer(red.gs[arb[k]], 22, quad_segs=2); g = shapely.union_all(g).buffer(12, quad_segs=2).buffer(-12, quad_segs=2).simplify(3)
                rb = [idr[i] for i in us if k in rl[i]]; rx = [idr[i] for i in conjB if k in rl[i] and i not in us]; c = Counter(); [c.update({V[i]["barrio"] or V[i]["parroquia"].title() + " (fuera de barrios)": pob[i]}) for i in np.flatnonzero(en)]
                bx = vecinos[nombre[k]]; Lk = red.w[arb[k]]; fue = np.array([T[i]["h"]["m_dominio"] != "dentro" for i in arb[k]])
                isl_f.append((g, dict(escenario=e, modo=m, isla=int(nombre[k]), viviendas=int(nv[k]), personas=int(round(w[k])), barrios="; ".join(f"{a} ({b_:.0f})" for a, b_ in c.most_common(6)), tiene_refugio=bool(rb), refugios=" ".join(rb) or None,
                                      refugios_que_solo_inunda_el_modelo=" ".join(rx) or None, barreras="; ".join(nombres(bx, 6)) or None, tramos_de_barrera_observados=sum(bool(osi[i]) for i in bx), tramos_de_barrera_solo_modelo=sum(not osi[i] and not opo[i] for i in bx),
                                      km_vias=r(Lk.sum() / 1000, 1), pct_km_sin_modelo=int(round(100 * Lk[fue].sum() / Lk.sum())))))
        print(e, {m: (RES[f"{e}, {m}"]["islas_30_personas_o_mas"], RES[f"{e}, {m}"]["personas_sin_refugio"]) for m in MODOS}, flush=True)

    # recorrido por vivienda: calles, metros sin modelo y con agua posible; y personas por tramo
    sinm = np.array([t["h"]["m_dominio"] != "dentro" for t in T]); dud = (opo & ~osi) | np.array([(t["h"]["sus_hand"] or 0) == 3 for t in T]); flujo = {}
    def asignar(e, m, detalle, sin=()):
        S, d, nod = SOL[e, m]; d = np.where([[idr[i] in sin] for i in S["refs"]], np.inf, d) if sin else d; mn = d.min(0); k1 = d.argmin(0); f = np.zeros(red.nT); nT_ = np.isfinite(mn); info = [None] * red.nV
        orden = {}
        for k in np.unique(k1[nT_]):
            c = np.zeros(red.nN); vs = np.flatnonzero(nT_ & (k1 == k)); np.add.at(c, nod[k, vs], pob[vs]); Dk, Pk = S["D"][k], S["P"][k]; o = np.argsort(Dk[:red.nN]); o = o[np.isfinite(Dk[o])]
            for n in o[::-1]:
                p = Pk[n]
                if p >= 0 and p < red.nN and c[n]: f[S["tr"][p, n]] += c[n]; c[p] += c[n]
            np.add.at(f, red.vt[m][vs], pob[vs] * 0.5)   # medio tramo propio, en promedio
            if not detalle: continue
            acu = {}
            for n in o:
                p = Pk[n]
                if p < 0 or p >= red.nN: acu[n] = (0., 0., ()); continue
                i = S["tr"][p, n]; a = acu[p]; no = T[i]["nombre"]; no = no or ("sendero o pista sin nombre" if T[i]["tipo"] in ("path", "track", "footway") else "calle sin nombre")
                L = a[2]; L = (((no, L[0][1] + red.w[i]),) + L[1:]) if L and L[0][0] == no else ((no, red.w[i]),) + L
                acu[n] = (a[0] + red.w[i] * sinm[i], a[1] + red.w[i] * dud[i], L[:14])
            for v in vs: info[v] = acu[nod[k, v]]
        if not sin: flujo[e, m] = f          # los flujos (tramos críticos, calles libres) siguen contando a todos los candidatos del escenario
        return mn, k1, info
    for e in PRINCIPALES:
        for m in MODOS:
            det = m == "pie" and e in ("obs_21nov", "plan"); mn, k1, info = asignar(e, m, det); S, d, _ = SOL[e, m]; c = f"{e}_{m}"; us = S["refs"]
            if m == "pie" and any(idr[i] in NO_ASIGNAR for i in us):
                antes = np.isfinite(mn); mn, k1, info = asignar(e, m, det, NO_ASIGNAR); d = np.where([[idr[i] in NO_ASIGNAR] for i in us], np.inf, d)
                assert (antes == np.isfinite(mn)).all(), f"{e}: hay viviendas que solo llegan a un sitio que el modelo inunda"
            cer = cerrados(e, m)[red.vt[m]]; lej = red.vd[m] > ACCESO_VIV_M[m]
            d2 = d.copy()
            for j, i in enumerate(us):   # el segundo refugio no puede ser el mismo edificio
                mismo = [np.flatnonzero(k1 == jj) for jj, ii in enumerate(us) if ii == i or MISMO_EDIFICIO.get(idr[ii]) == idr[i] or MISMO_EDIFICIO.get(idr[i]) == idr[ii]]
                for z in mismo: d2[j, z] = np.inf
            k2 = d2.argmin(0); m2 = d2.min(0)
            if e == "estres" and m != "pie": continue
            for v in range(red.nV):
                ok = np.isfinite(mn[v]); o = VP[v]; o[f"{c}_estado"] = "con_refugio" if ok else "calle_cortada" if cer[v] else "lejos_de_via_apta" if lej[v] else "encerrada"
                if m == "pie": o[f"{c}_refugio"] = idr[us[k1[v]]] if ok else None; o[f"{c}_m"] = int(mn[v]) if ok else None
                if m == "pie":
                    o[f"{c}_min"] = int(math.ceil(mn[v] / V_GRUPO / 60)) if ok else None; a = np.isfinite(m2[v]); o[f"{c}_refugio_2"] = idr[us[k2[v]]] if a else None; o[f"{c}_2_m"] = int(m2[v]) if a else None
                if det and ok:
                    x = info[v]; o[f"{c}_m_sin_modelo"] = int(x[0]); o[f"{c}_m_dudosos"] = int(x[1]); o[f"{c}_calles"] = " → ".join(n for n, l in x[2] if l >= 20)[:300] or (x[2][0][0] if x[2] else None)

    # ------------------------------------------------ antes y durante la crecida: última salida (solo modelo)
    hor = {}; dyn = {}
    def primera(c, t, cel, mm):
        if not cel: return None
        s = np.max([c[:, i, j] for i, j in cel], axis=0) >= mm; return float(t[s.argmax()]) if s.any() else None
    for e in ("b_central", "b_alto"):
        z = np.load(ROOT / f"estudios/santa-cruz/datos/modelo2d/{e}/cuadros_10min.npz"); c, t = z["calado"].astype("float32"), z["horas_desde_12h"]
        hc = np.full(red.nT, np.inf); ht = hc.copy(); aprox = np.zeros(red.nT, bool); cor = corte(e, "pie")
        for i in np.flatnonzero(cor):
            cel = cels[i]; x = primera(c, t, cel, B46.UMBRAL["pie"][0])
            if x is None or T[i]["h"][f"m_{e}_hv_m2s"] > B46.UMBRAL["pie"][1]:   # corta por h·v: no hay velocidad en el tiempo; se toma la hora de 30 o 10 cm (conservador)
                y = next((q for q in (primera(c, t, cel, .3), primera(c, t, cel, .1)) if q is not None), 0.); aprox[i] = True
                ht[i] = x if x is not None else float(t[np.max([c[:, a, b_] for a, b_ in cel], axis=0).argmax()]); x = min(ht[i], y)   # tardía: 50 cm o, si no llega, el máximo
            else: ht[i] = x
            hc[i] = x
        ag = np.array([primera(c, t, M.celdas([(v["g"].x, v["g"].y)])[0], .1) or np.inf for v in V]); hor[e] = hc
        cas = (tbar == "LA CASCADA") & np.isfinite(hc); T0 = float(np.median(hc[cas]))     # referencia: la mitad de las calles de La Cascada ya cortada
        S, d, nod = SOL[e, "pie"]; ab = red.apto["pie"]; ady = defaultdict(list)
        for i in np.flatnonzero(ab): ady[red.eu[i]].append((red.ev[i], i)); ady[red.ev[i]].append((red.eu[i], i))
        S0 = red.resolver("pie", cero, S["refs"], arbol=False); d0 = red.viviendas("pie", S0)[0]
        tv = red.vt["pie"]
        def ultima(hc, us):
            L = np.full(red.nN, -np.inf); cola = []; k = V_GRUPO * 3600
            for q in us:
                for tr, du, dv in red.acc["pie"][q]:
                    for n, x in ((red.eu[tr], du), (red.ev[tr], dv)):
                        l = hc[tr] - x / k
                        if l > L[n]: L[n] = l; heapq.heappush(cola, (-l, n))
            while cola:
                l, n = heapq.heappop(cola); l = -l
                if l < L[n]: continue
                for o, i in ady[n]:
                    x = min(l, hc[i]) - red.w[i] / k
                    if x > L[o]: L[o] = x; heapq.heappush(cola, (-x, o))
            return np.maximum(np.minimum(L[red.eu[tv]], hc[tv]) - red.vdu["pie"] / k, np.minimum(L[red.ev[tv]], hc[tv]) - red.vdv["pie"] / k)
        lv, lt = ultima(hc, S["refs"]), ultima(ht, S["refs"]); lB = ultima(hc, conjB)
        seco = np.isfinite(d0.min(0)); ab_ = np.isinf(lv) & (lv > 0); cie = seco & ~ab_; tarde = cie & (lv < ag); nunca = tarde & np.isinf(ag); tarde2 = cie & (lt < ag)
        ag15 = np.array([primera(c, t, M.celdas([(v["g"].x + a, v["g"].y + b_) for a in (-15, 0, 15) for b_ in (-15, 0, 15)])[0], .1) or np.inf for v in V]); lBt = ultima(ht, conjB); moj = np.isfinite(ag); an = {}
        for nm, l in (("hora temprana, sin RF-01 ni RF-02", lv), ("hora tardía, sin RF-01 ni RF-02", lt), ("hora temprana, contando RF-01 y RF-02", lB), ("hora tardía, contando RF-01 y RF-02", lBt)):
            k = seco & ~(np.isinf(l) & (l > 0)); an[nm] = dict(personas=P_(k & moj & (l < ag)), con_agua_a_15_m_de_la_casa=P_(k & np.isfinite(ag15) & moj & (l < ag15)), aparte_la_casa_nunca_se_moja=P_(k & ~moj))
        val = [x for q in an.values() for x in (q["personas"], q["con_agua_a_15_m_de_la_casa"])]; tarde = tarde & moj; tarde2 = tarde2 & moj
        for v in range(red.nV):
            VP[v][f"{e}_vivienda_se_moja"] = bool(moj[v]); VP[v][f"{e}_salida"] = "sin_ruta_en_seco" if not seco[v] else "sigue_abierta" if ab_[v] else "se_corta"; VP[v][f"{e}_ultima_salida_min"] = int(round((lv[v] - T0) * 60)) if cie[v] else None; VP[v][f"{e}_ultima_salida_tardia_min"] = int(round((lt[v] - T0) * 60)) if cie[v] else None
            VP[v][f"{e}_ruta_se_corta_antes_de_ver_agua"] = bool(tarde[v]) if cie[v] else None
        def cuan(l):
            mar = (l[cie] - T0) * 60; o = np.argsort(mar); cp = np.cumsum(pob[cie][o]); return {f"p{f}": int(mar[o][np.searchsorted(cp, f / 100 * cp[-1])]) for f in (10, 25, 50, 90)}
        dyn[e] = dict(personas_ruta_sigue_abierta=P_(seco & ab_), personas_ruta_se_corta=P_(cie), ruta_se_corta_antes_de_10_cm_en_la_vivienda=dict(rango=[min(val), max(val)], casos=an, lectura="Solo viviendas que el modelo moja. Para las que nunca se mojan no hay «antes»: van aparte. Es el 30-oct modelado; el modelo no guarda la velocidad en el tiempo y las horas de los tramos que cortan por h·v son aproximadas"), personas_sin_ruta_en_seco=P_(~seco),
                      ultima_salida_min_respecto_a_T0=dict(hora_temprana=cuan(lv), hora_tardia=cuan(lt)), tramos_cortados=int(cor.sum()), tramos_con_hora_aproximada=int(aprox.sum()))
        if e == "b_central":
            ordb = {}
            for b_ in sorted(set(tbar[casco])):
                x = hc[(tbar == b_) & np.isfinite(hc)]
                if len(x) >= 5: ordb[b_] = int(round((np.median(x) - T0) * 60))
            ob = {"LA CASCADA": 4 + 21 / 60, "LA UNION": 5 + 49 / 60, "ESCALESIA": 6 + 29 / 60, "MATAZARNOS": 6 + 37 / 60, "LOS ARRAYANES": 6 + 38 / 60, "EL EDEN": 7 + 5 / 60, "PELIKAN BAY": 7 + 25 / 60}
            cm = [k for k in ob if k in ordb]; sp = spearmanr([ob[k] for k in cm], [ordb[k] for k in cm]) if len(cm) > 3 else None
            dyn["orden_de_corte_por_barrio_min_respecto_a_T0"] = dict(sorted(ordb.items(), key=lambda x: x[1])); dyn["contraste_con_la_hora_del_primer_reporte_del_21nov"] = dict(barrios=cm, spearman=r(sp.statistic) if sp else None, p_exacta=r(np.mean([abs(spearmanr([ob[k] for k in cm], q).statistic) >= abs(sp.statistic) - 1e-9 for q in itertools.permutations([ordb[k] for k in cm])]), 3) if sp and len(cm) < 8 else None, p_lectura="todas las permutaciones, dos colas; por encima de 0,05 no se distingue del azar", nota="eventos distintos (30-oct modelado, 21-nov reportado); solo compara el orden")
    print("dinámica", dyn, flush=True)

    # ------------------------------------------------ peso de cada cierre por relato y del tramo decisivo
    s21 = obs["21nov"] == "si"; PCB = ((-90.3143, -.7450), (-90.3247, -.6936)); ob_ = lambda m, c: P_(sinref(red.viviendas(m, red.resolver(m, c, conjB, arbol=False))[0]))
    def fuente_punto(m, ab, p):
        i = np.flatnonzero(red.apto[m]); t, du, dv, _ = red.enganchar(np.array([p]), i, red.gs); return [(red.eu[t[0]], du[0]), (red.ev[t[0]], dv[0])]
    def unidos(m, c, a, b_):
        lab = red.islas(m, c)[0]; fa, fb_ = ({lab[f[0]] for f in fuente_punto(m, None, U(*p))} - {-1} for p in (a, b_)); return bool(fa & fb_)
    rel_r = {"sin ningún cierre por relato": {"personas_sin_refugio_a_pie": ob_("pie", s21), "centro_y_bellavista_unidos": {m: unidos(m, s21, *PCB) for m in MODOS}}}
    for k, x in REL.items():
        otros = s21 | np.logical_or.reduce([z for q, z in REL.items() if q != k])
        rel_r[k] = dict(tramos=int(x.sum()), no_estaban_en_la_base=int((x & ~s21).sum()), km=r(red.w[x].sum() / 1000), fuentes=RELATO_FUENTES[k][0], respaldo=RELATO_FUENTES[k][1], personas_sin_refugio_a_pie_si_solo_se_anade_este=ob_("pie", s21 | x), personas_sin_refugio_a_pie_si_solo_se_quita_este=ob_("pie", otros),
                        centro_y_bellavista_unidos_si_solo_se_anade_este={m: unidos(m, s21 | x, *PCB) for m in MODOS}, centro_y_bellavista_unidos_si_solo_se_quita_este={m: unidos(m, otros, *PCB) for m in MODOS})
    dec = {}; iD = int(np.flatnonzero(idt == TRAMO_DECISIVO)[0])
    for e in sorted(CON_MODELO):
        for m in MODOS:
            c = cerrados(e, m).copy(); x = bool(c[iD]); c[iD] = False; dec[f"{e}, {m}"] = dict(el_modelo_lo_corta=x, personas_sin_refugio_si_esta_cortado=RES[f"{e}, {m}"]["personas_sin_refugio"] if x else None, personas_sin_refugio_si_sigue_abierto=P_(sinref(red.viviendas(m, red.resolver(m, c, refs(e), arbol=False))[0])))
    tramo_dec = dict(id_tramo=TRAMO_DECISIVO, centro=[round(v, 5) for v in geo(red.gs[iD].centroid).coords[0]], longitud_m=int(red.w[iD]), calado_b_central_m=T[iD]["h"]["m_b_central_h_m"], agua_observada_21nov=obs["21nov"][iD], lectura="Una sola cuadra decide buena parte del resultado: presentar siempre las dos cifras hasta medirla en campo", por_escenario=dec)
    print("relato", json.dumps(rel_r, ensure_ascii=False), "\ndecisivo", json.dumps(dec, ensure_ascii=False), flush=True)

    # ------------------------------------------------ tramos críticos (cuadra completa entre dos esquinas)
    ix_b = defaultdict(list); [ix_b[b_].append(i) for i, b_ in enumerate(red.bloque)]; CR = defaultdict(dict); hosp = [(U(*HOSPITAL))]
    def multi(m, ab, fuentes):
        x, y, w, _ = red.matriz(ab); n = red.nN + 1; X = np.r_[x, np.full(len(fuentes), red.nN)]; Y = np.r_[y, [f[0] for f in fuentes]]; W = np.r_[w, [f[1] + .01 for f in fuentes]]
        D = dijkstra(csr_matrix((W, (X.astype(int), Y.astype(int))), shape=(n, n)), indices=red.nN); t = red.vt[m]; d = np.minimum(D[red.eu[t]] + red.vdu[m], D[red.ev[t]] + red.vdv[m]); return d
    def fuentes_ref(m, ab, us):
        mej = {}
        for q in us:
            for tr, du, dv in red.acc[m][q]:
                if ab[tr]:
                    for n, x in ((red.eu[tr], du), (red.ev[tr], dv)): mej[n] = min(x, mej.get(n, 1e18))
        return list(mej.items())
    casos = [("seco", "pie"), ("b_central", "pie"), ("b_alto", "pie"), ("obs_21nov", "pie"), ("plan", "pie"), ("estres", "pie"), ("seco", "liviano"), ("obs_21nov", "liviano"), ("plan", "liviano"), ("plan", "emergencia"), ("plan", "pie_vulnerable")]
    for e, m in casos + [("seco", "hospital"), ("obs_21nov", "hospital"), ("plan", "hospital")]:
        hs = m == "hospital"; mm = "emergencia" if hs else m; ab = red.apto[mm] & ~cerrados(e, mm)
        if hs:
            tt = red.vt[mm]; f0 = fuente_punto(mm, ab, hosp[0]); x, y, w, tr = red.matriz(ab); n = red.nN + 1
            D, Pd = dijkstra(csr_matrix((np.r_[w, [f[1] + .01 for f in f0]], (np.r_[x, [red.nN] * 2].astype(int), np.r_[y, [f[0] for f in f0]].astype(int))), shape=(n, n)), indices=red.nN, return_predecessors=True); trd = dict(zip(zip(x.tolist(), y.tolist()), tr.tolist()))
            dentro = set()
            for v in np.flatnonzero(ab[tt]):
                k = red.eu[tt[v]] if D[red.eu[tt[v]]] <= D[red.ev[tt[v]]] else red.ev[tt[v]]
                while Pd[k] >= 0 and Pd[k] < red.nN and k not in dentro: dentro.add(k); k = Pd[k]
            cand = {red.bloque[trd[Pd[k], k]] for k in dentro}; fu = lambda a: f0
        else: cand = {red.bloque[i] for i in np.flatnonzero(flujo[e, m] > 0)}; us = refs(e); fu = lambda a: fuentes_ref(mm, a, us)
        val = ab[red.vt[mm]] & (red.vd[mm] <= ACCESO_VIV_M[mm]); d0 = multi(mm, ab, fu(ab)); d0[~val] = np.inf; f0_ = np.isfinite(d0)
        for b_ in cand:
            a2 = ab.copy(); a2[ix_b[b_]] = False; d1 = multi(mm, a2, fu(a2)); perd = f0_ & ~np.isfinite(d1); sig = f0_ & np.isfinite(d1)
            if perd.any() or (d1[sig] - d0[sig] > 1).any(): CR[b_][f"{e}_{m}"] = (P_(perd), int(perd.sum()), float((pob[sig] * np.maximum(d1[sig] - d0[sig], 0)).sum() / 1000))
        print("críticos", e, m, len(cand), flush=True)
    crit = []
    for b_, q in CR.items():
        ix = ix_b[b_]; ai = {k: v[0] for k, v in q.items()}; de = {k: v[2] for k, v in q.items()}; g = lambda k: ai.get(k, 0)
        refu = {k: v for k, v in ai.items() if not k.endswith(("hospital", "vulnerable"))}; ap_, au_ = max(g("plan_pie"), g("obs_21nov_pie")), max(g("plan_liviano"), g("obs_21nov_liviano")); pn = max(refu.get("plan_pie", 0), refu.get("plan_liviano", 0), refu.get("obs_21nov_pie", 0), refu.get("obs_21nov_liviano", 0)); se = max(g("seco_pie"), g("seco_liviano"))
        peor = max(((k, v) for k, v in refu.items() if k in ("plan_pie", "plan_liviano", "obs_21nov_pie", "obs_21nov_liviano")), key=lambda x: x[1], default=(None, 0)); i0 = max(ix, key=lambda i: red.w[i]); cerr = bool((corte("b_central", "liviano") | osi)[ix].any())
        crit.append((shapely.line_merge(shapely.union_all(red.gs[ix])), dict(id_cuadra=b_, tramos=" ".join(idt[ix]), calle=T[i0]["nombre"] or "(sin nombre)", tipo=T[i0]["tipo"], barrio=tbar[i0], longitud_m=int(red.w[ix].sum()),
                     personas_sin_refugio_si_se_corta_seco=se, personas_sin_refugio_si_se_corta_con_agua=pn, peor_caso=peor[0] if peor[1] else None, modo_peor_caso=peor[0].rsplit("_", 1)[1] if peor[1] else None, a_pie_si_se_corta_con_agua=ap_, en_auto_si_se_corta_con_agua=au_, a_pie_si_se_corta_seco=g("seco_pie"), en_auto_si_se_corta_seco=g("seco_liviano"),
                     modos_con_20_o_mas=" ".join(k for k, x in (("pie", ap_), ("liviano", au_)) if x >= 20) or None, paso_unico_solo_con_agua_a_pie=ap_ >= 20 and g("seco_pie") < 20, paso_unico_solo_con_agua_en_auto=au_ >= 20 and g("seco_liviano") < 20, personas_sin_refugio_si_se_corta_max=max(refu.values(), default=0), personas_sin_hospital_si_se_corta_seco=g("seco_hospital"), personas_sin_hospital_si_se_corta_obs_21nov=g("obs_21nov_hospital"), personas_sin_hospital_si_se_corta_plan=g("plan_hospital"),
                     **{f"aisla_{k}": g(k) for k in (f"{e}_{m}" for e, m in casos)}, **{f"km_persona_extra_{k}": round(de.get(k, 0)) for k in ("seco_pie", "obs_21nov_pie", "plan_pie", "plan_liviano")},
                     paso_unico_solo_con_agua=pn >= 20 and se < 20, se_corta_en_plan=cerr, evidencia_de_agua=evidencia(max(ix, key=lambda i: (osi[i], ev_mod[i]))), ancho_supuesto=T[i0]["ancho_origen"].startswith("supuesto"), ancho_m=T[i0]["ancho_m"])))
    crit = [c for c in crit if max(c[1]["personas_sin_refugio_si_se_corta_max"], c[1]["personas_sin_hospital_si_se_corta_seco"], c[1]["personas_sin_hospital_si_se_corta_obs_21nov"], c[1]["personas_sin_hospital_si_se_corta_plan"]) >= 20 or c[1]["aisla_plan_pie_vulnerable"] >= 20 or max(c[1][f"km_persona_extra_{k}"] for k in ("seco_pie", "obs_21nov_pie", "plan_pie")) >= 50]
    crit.sort(key=lambda c: (-c[1]["a_pie_si_se_corta_con_agua"], -c[1]["en_auto_si_se_corta_con_agua"], -c[1]["personas_sin_refugio_si_se_corta_max"], -c[1]["km_persona_extra_plan_pie"]))
    def corredores(clave, n=10):
        """Junta cuadras seguidas de la misma calle con impacto parecido: si no, la lista la llena una sola avenida."""
        o = sorted((c for c in crit if c[1][clave] > 0), key=lambda c: -c[1][clave]); L = []
        for g, p in o:
            for x in L:
                if x["calle"] == p["calle"] and (p["calle"] != "(sin nombre)" or x["g"].distance(g) < 60) and x["g"].distance(g) < 400: x["g"] = x["g"].union(g); x["cuadras"].append(p["id_cuadra"]); x["m"] += p["longitud_m"]; break
            else: L.append(dict(calle=p["calle"], barrio=p["barrio"], valor=p[clave], cuadras=[p["id_cuadra"]], m=p["longitud_m"], g=g, evidencia=p["evidencia_de_agua"], corta=p["se_corta_en_plan"], a_pie=p["a_pie_si_se_corta_con_agua"], en_auto=p["en_auto_si_se_corta_con_agua"], a_pie_seco=p["a_pie_si_se_corta_seco"], en_auto_seco=p["en_auto_si_se_corta_seco"], plan_pie=p["aisla_plan_pie"], obs_pie=p["aisla_obs_21nov_pie"], plan_auto=p["aisla_plan_liviano"], obs_auto=p["aisla_obs_21nov_liviano"], tramos=p["tramos"]))
        return [{k: v for k, v in x.items() if k not in ("g", "cuadras") and not (clave.startswith("personas_sin_hosp") and k in ("a_pie", "en_auto", "a_pie_seco", "en_auto_seco", "plan_pie", "obs_pie", "plan_auto", "obs_auto"))} | {"n_cuadras": len(x["cuadras"]), "cuadra_peor": x["cuadras"][0], "centro": [round(v, 5) for v in geo(x["g"].centroid).coords[0]]} for x in L[:n]]

    # ------------------------------------------------ conjunto mínimo de refugios
    def castigo(i):
        q = R[i]; return .001 * (0 if i in oficial else 3) + .001 * {"si": 6, "entorno": 2, "solo_b_alto": 2, "sin_modelo": 1}.get(q["expuesto_modelado"], 0) + .001 * (3 if q["expuesto_observado"] == "posible" else 0) + .002 * bool(q["zona_tsunami"]) + .001 * (q["posicion"] != "buena") - .000001 * min(q["huella_m2"] or 0, 900)
    elegible = lambda e: refs(e, "A")   # RF-01 y RF-02 quedan fuera hasta comprobar cota y marcas
    ecas = ("b_central", "b_alto", "obs_21nov", "plan", "estres"); filas, sin = [], []; quien = []
    for e in ecas:
        lab, vl = LAB[e, "pie"]; us = elegible(e); S = SOL[e, "pie"][0]; w = np.bincount(vl[vl >= 0], pob[vl >= 0], minlength=lab.max() + 1); n = 0
        for k in np.argsort(-w):
            if w[k] < ISLA_MIN: break
            n += 1; c = {i for i in us if any(S["ab"][x[0]] and lab[red.eu[x[0]]] == k for x in red.acc["pie"][i])}
            if c: filas.append(c); quien.append((e, n, int(round(w[k]))))
            else: sin.append((e, n, k, int(round(w[k])), [idr[i] for i in conjB if any(S["ab"][x[0]] and lab[red.eu[x[0]]] == k for x in red.acc["pie"][i])]))
    def cubrir(filas, peso=None):
        c = np.array([1 + castigo(i) for i in range(red.nR)]); A = np.zeros((len(filas), red.nR)); [A.__setitem__((j, list(f)), 1) for j, f in enumerate(filas)]
        z = milp(c, constraints=LinearConstraint(A, 1), integrality=np.ones(red.nR), bounds=Bounds(0, 1)); return [i for i in range(red.nR) if z.x[i] > .5]
    def optimos(filas, mx=3000):
        """Todos los conjuntos del menor tamaño: el elegido es uno entre equivalentes."""
        A = np.zeros((len(filas), red.nR)); [A.__setitem__((j, list(f)), 1) for j, f in enumerate(filas)]; cons = [LinearConstraint(A, 1)]; sol = []
        while len(sol) < mx:
            z = milp(np.ones(red.nR), constraints=cons, integrality=np.ones(red.nR), bounds=Bounds(0, 1))
            if z.x is None: break
            q = [i for i in range(red.nR) if z.x[i] > .5]
            if sol and len(q) > len(sol[0]): break
            sol.append(q); a = np.zeros((1, red.nR)); a[0, q] = 1; cons.append(LinearConstraint(a, -np.inf, len(q) - 1))
        return sol
    minimo = cubrir(filas); opt = optimos(filas); assert len(opt[0]) == len(minimo); fmin = [f for f in {frozenset(f) for f in filas} if not any(g < f for g in map(frozenset, filas))]; frec = Counter(i for q in opt for i in q)
    zonas_min = [dict(elegido=" ".join(idr[i] for i in minimo if i in f), a_elegir_entre=[idr[i] for i in sorted(f)], islas=[f"{q[0]}#{q[1]} ({q[2]} pers.)" for g, q in zip(filas, quien) if g == set(f)]) for f in sorted(fmin, key=lambda f: min(f))]
    LAB_sr = lambda e: s21 if e == "obs_21nov" else corte("b_central", "pie") | osr if e == "plan" else cerrados(e, "pie"); fsr = []
    for e in ecas:
        c = LAB_sr(e); lab, vl = red.islas("pie", c); w = np.bincount(vl[vl >= 0], pob[vl >= 0], minlength=lab.max() + 1); ab = red.apto["pie"] & ~c
        for k in np.flatnonzero(w >= ISLA_MIN):
            f = {i for i in elegible(e) if any(ab[x[0]] and lab[red.eu[x[0]]] == k for x in red.acc["pie"][i])}
            if f: fsr.append(f)
    min_sr = cubrir(fsr); cub30, f30 = {}, set()
    for e in ecas:                       # ampliado: nadie que hoy tenga un candidato a 30 min o menos lo pierde
        us = elegible(e); ok = red.viviendas("pie", red.resolver("pie", cerrados(e, "pie"), us, arbol=False))[0] / V_GRUPO / 60 <= 30
        for v in range(red.nV):
            c = frozenset(np.array(us)[ok[:, v]].tolist())
            if c: f30.add(c); cub30[e] = cub30.get(e, 0) + pob[v]
    f30 = [f for f in f30 if not any(g < f for g in f30)]; ampliado = cubrir(filas + f30)
    unico = {i: [f"{q[0]}#{q[1]} ({q[2]} pers.)" for f, q in zip(filas, quien) if f == {i}] for i in range(red.nR)}
    def equivalentes(sel):
        o = {}
        for i in sel:
            solo = [f for f in filas if i in f and not (f & (set(sel) - {i}))]; o[idr[i]] = [idr[j] for j in sorted(set.intersection(*map(set, solo)) - {i})] if solo else []
        return o
    def cobertura(sel, con=False):
        o = {}
        for e in ecas:
            u = [i for i in sel if i in (elegible(e) if not con else conjB)]; d = red.viviendas("pie", red.resolver("pie", cerrados(e, "pie"), u, arbol=False))[0]; mn = d.min(0) if len(u) else np.full(red.nV, np.inf)
            o[e] = dict(personas_con_camino_a_un_candidato=P_(np.isfinite(mn)), a_30_min=P_(mn / V_GRUPO / 60 <= 30))
        return o
    # islas sin ningún candidato: dónde habría que buscar uno nuevo
    ed = [dict(f["properties"], g=utm(shape(f["geometry"]))) for f in json.loads((ENT / "edificaciones.geojson").read_text())["features"] if f["properties"]["area_m2"] >= 250]; arbt = {}; nuevos = []; oa = unary_union([red.gs[i].buffer(25) for i in np.flatnonzero(osi)])
    for e, n, k, p, solo in sin:
        lab, vl = LAB[e, "pie"]; en = np.flatnonzero(vl == k); te = np.flatnonzero(red.apto["pie"] & ~cerrados(e, "pie") & (lab[red.eu] == k)); z = shapely.union_all(red.gs[te]).buffer(40)
        c = Counter(); [c.update({V[i]["barrio"] or V[i]["parroquia"].title() + " (fuera de barrios)": pob[i]}) for i in en]; el = []
        for x in ed:
            if z.contains(x["g"]) and not oa.contains(x["g"]):
                cel, _ = M.celdas([(x["g"].x, x["g"].y)]); h = float(M.d["b_alto_h"][cel[0]]) if cel else None
                if (h is None or h < .3) and x["sus_hand"] < 3: el.append(x["id"])
        g = shapely.union_all(red.gs[te]).buffer(30, quad_segs=2).simplify(3)
        nuevos.append((g, dict(escenario=e, isla=n, personas=p, viviendas=len(en), barrios="; ".join(f"{a} ({b_:.0f})" for a, b_ in c.most_common(4)), motivo=f"sin refugio confirmado: solo {' y '.join(solo)}, que el modelo inunda{'' if any(R[idr.index(x)]['expuesto_modelado'] == 'si' for x in solo) else ' solo en b_alto'}" if solo else "isla a pie sin ningún refugio candidato, ni contando los que el modelo inunda", solo_candidato_inundado=" ".join(solo) or None, edificios_de_250_m2_o_mas_sin_agua_en_los_datos=len(el), ejemplos_a_revisar=" ".join(el[:8]) or None)))
    escribir("zonas_sin_refugio.geojson", nuevos, "Islas a pie de 30 personas o más sin ningún refugio candidato alcanzable, o con uno solo que el modelo inunda (solo_candidato_inundado), por escenario. Los edificios son huellas grandes para ir a mirar, no propuestas.")

    # ------------------------------------------------ plazas: huella entre 3,5 m² por persona; no es capacidad comprobada
    plz = np.array([0 if q["id"] in MISMO_EDIFICIO else int((q["huella_m2"] or 0) / M2_PERSONA) for q in R]); capd = {}
    for e in ("b_central", "obs_21nov", "plan"):
        for m in ("pie", "pie_vulnerable"):
            if e == "obs_21nov" and m != "pie": continue
            us = refs(e); fin = np.isfinite(SOL[e, m][1]); pat = defaultdict(float)
            for v in np.flatnonzero(fin.any(0)): pat[tuple(np.flatnonzero(fin[:, v]))] += pob[v]
            vs = [(k, j) for k, t_ in enumerate(pat) for j in t_]; o = dict(personas_con_camino_a_un_candidato=int(round(sum(pat.values()))), plazas_de_esos_candidatos=int(sum(plz[i] for i in us)))
            for f, nm in ((1., "caben_si_sirve_toda_la_huella"), (.6, "caben_si_sirve_el_60_por_ciento")):
                fi = [k for k, _ in vs] + [len(pat) + j for _, j in vs]; A = csr_matrix((np.ones(2 * len(vs)), (fi, list(range(len(vs))) * 2)), shape=(len(pat) + len(us), len(vs))); o[nm] = int(round(-linprog(-np.ones(len(vs)), A_ub=A, b_ub=np.r_[list(pat.values()), f * plz[us]]).fun))
            capd[f"{e}, {m}"] = o
    print("capacidad", capd, flush=True)

    # ------------------------------------------------ refugios evaluados
    ref_f, verif = [], []
    for i, q in enumerate(R):
        o = dict(id=q["id"], nombre=q["nombre"], tipo=q["tipo"], barrio=q["barrio"], techado=q["techado"], capacidad_verificada=q["capacidad_personas"], huella_m2=q["huella_m2"], plazas_orientativas=int((q["huella_m2"] or 0) / M2_PERSONA) or None, ocupacion_maxima_registrada_2026=OCUPACION_2026.get(q["id"]), uso_en_2026=USO_2026.get(q["id"]) or q["uso_en_el_evento"], agua_observada="posible" if q["id"] in AGUA_SEDE_POR_CONFIRMAR and q["expuesto_observado"] == "sin_reporte" else q["expuesto_observado"], agua_reportada_sin_ubicar=AGUA_SEDE_POR_CONFIRMAR.get(q["id"]), acceso_reportado=ACCESO_REPORTADO.get(q["id"]), antecedente=ANTECEDENTE_COLISEO if q["id"] == "RF-02" else None, agua_modelada=q["expuesto_modelado"],
                 calado_b_central_en_huella_m=q["m_b_central_h_en_huella_m"], calado_b_alto_alrededor_m=q["m_b_alto_h_m"], susceptibilidad_hand=q["sus_hand"], zona_tsunami=q["zona_tsunami"], dist_calle_con_agua_observada_m=q["dist_calle_con_agua_observada_m"])
        acc = []
        for e in ecas:
            S, d, _ = SOL[e, "pie"]; lab, vl = LAB[e, "pie"]; ll = {lab[red.eu[x[0]]] for x in red.acc["pie"][i] if S["ab"][x[0]]}; en = np.isin(vl, list(ll)) if ll else np.zeros(red.nV, bool); w = np.bincount(vl[vl >= 0], pob[vl >= 0], minlength=lab.max() + 1)
            rk = {k: n + 1 for n, k in enumerate(np.argsort(-w)) if w[k] >= ISLA_MIN}; o[f"{e}_islas_a_pie"] = " ".join(str(rk[k]) for k in sorted(ll, key=lambda k: -w[k]) if k in rk) or None; o[f"{e}_personas_en_su_isla"] = P_(en); acc.append(P_(en) >= 200)
            if i in S["refs"]:
                j = S["refs"].index(i); o[f"{e}_es_el_mas_cercano_para"] = P_(np.isfinite(d[j]) & (d.argmin(0) == j)); o[f"{e}_personas_a_30_min"] = P_(d[j] / V_GRUPO / 60 <= 30)
            for m in ("emergencia",):
                if e in ("plan", "obs_21nov"): o[f"{e}_llega_vehiculo_desde_hospital"] = None
        for e in ("obs_21nov", "plan"):
            ab = red.apto["emergencia"] & ~cerrados(e, "emergencia"); lab = LAB[e, "emergencia"][0]; h = {lab[f[0]] for f in fuente_punto("emergencia", ab, hosp[0])} - {-1}; o[f"{e}_llega_vehiculo_desde_hospital"] = bool({lab[red.eu[x[0]]] for x in red.acc["emergencia"][i] if ab[x[0]]} & h)
        o["escenarios_con_acceso_a_200_personas"] = f"{sum(acc)}/5"; o["unico_refugio_de"] = "; ".join(unico[i]) or None
        o["conjunto_minimo"] = i in minimo; o["conjunto_ampliado_30min"] = i in ampliado
        o["situacion"] = ("agua_observada: no proponer" if q["expuesto_observado"] == "si" else "agua_reportada, sede por confirmar: no proponer hasta saber cuál se inundó" if q["id"] in AGUA_SEDE_POR_CONFIRMAR else "sin_techo: solo punto de encuentro" if q["techado"] == "no" else "posicion_dudosa" if q["posicion"] == "dudosa" else ("el_modelo_lo_inunda y hay antecedente de 1982-83: no usar hasta comprobar cota y marcas" if q["id"] == "RF-02" else "el_modelo_lo_inunda, pero funcionó en 2026: comprobar cota y marcas") if q["expuesto_modelado"] == "si" and i in oficial else
                          "el_modelo_lo_inunda: comprobar cota y marcas" if q["expuesto_modelado"] == "si" else "techo_por_confirmar" if q["techado"] != "si" and q["id"] not in TECHADO_DECLARADO else "fuera_del_modelo: sin estimación de agua" if q["expuesto_modelado"] == "sin_modelo" else "agua_posible_cerca: preguntar a vecinos antes de proponer" if q["expuesto_observado"] in ("posible", "entorno") else
                          "el_modelo_lo_inunda_solo_en_b_alto: comprobar cota" if q["expuesto_modelado"] == "solo_b_alto" else "agua_modelada_alrededor: comprobar cota y accesos" if q["expuesto_modelado"] == "entorno" else "sin_agua_en_los_datos: comprobar en campo")
        c = ["área techada útil, baños, agua para 72 h, energía y accesibilidad (sin datos)", "quién tiene las llaves y si abre de noche"]
        if q["expuesto_modelado"] in ("si", "entorno", "solo_b_alto"): c.insert(0, f"marca de agua del 30-oct y 21-nov y cota del piso: el modelo da {q['m_b_central_h_en_huella_m']} m en la huella y {q['m_b_alto_h_m']} m alrededor en b_alto")
        if q["expuesto_observado"] in ("posible", "entorno"): c.insert(0, "preguntar a vecinos si entró agua: hay evidencia posible cerca")
        if q["m_dominio"] == "fuera": c.insert(0, "cañadas cercanas y agua en eventos pasados: el modelo no llega aquí")
        if q["posicion"] != "buena": c.insert(0, "ubicación exacta")
        if q["techado"] == "sin_dato": c.insert(0, "si tiene techo")
        if q["id"] in MISMO_EDIFICIO or q["id"] in MISMO_EDIFICIO.values(): c.append("comparte edificio o predio con otro candidato: no sumar capacidades")
        if q["zona_tsunami"]: c.append("está en la zona de inundación por tsunami: definir qué pasa si coinciden las alertas")
        if q.get("nota"): c.append("nota de la base: " + q["nota"])
        if q["id"] in AGUA_SEDE_POR_CONFIRMAR: c.insert(0, "si es la sede del coliseo inundado el 21-nov")
        if q["id"] in ACCESO_REPORTADO: c.insert(0, "si la vía a El Cascajo quedó cortada el 21-nov por la encañada de Las Monjas")
        if q["id"] == "RF-01": c.insert(0, "accesos: el 21-nov a las 07:59 se reportó que las vías para llegar estaban inundadas")
        o["comprobar_en_campo"] = "; ".join(c); o["fuentes"] = q["fuentes"]; ref_f.append((q["g"], o))
    escribir("refugios_evaluados.geojson", ref_f, "Evidencia por candidato; ninguno queda declarado apto. Islas y personas: a pie. conjunto_minimo = una de varias soluciones del mismo tamaño que dan un candidato a cada isla que tiene alguno, en los cinco escenarios con agua, sin contar los sitios que el modelo inunda (ver zonas en resumen_rutas.json). plazas_orientativas = huella / 3,5 m²; no es capacidad comprobada.")
    print("mínimo", [idr[i] for i in minimo], "ampliado", [idr[i] for i in ampliado], "sin candidato", [(a, b_, d) for a, b_, _, d, _ in sin], "óptimos", len(opt), "sin relato", [idr[i] for i in min_sr], zonas_min, flush=True)

    # ------------------------------------------------ calles libres
    LIB = []; propuestos = set(ampliado) | {idr.index("RF-01"), idr.index("RF-02")}; veh = red.apto["liviano"]; ab_pie = ~cerrados("plan", "pie"); ab_est = ~cerrados("estres", "pie"); ab_em = red.apto["emergencia"] & ~cerrados("plan", "emergencia"); Cd = {p["id_cuadra"]: p for _, p in crit}
    near = np.zeros(red.nT, bool)
    for i in propuestos: near |= np.array([g.distance(R[i]["g"]) <= 150 for g in red.gs])
    flp, fla = np.maximum(flujo["plan", "pie"], flujo["obs_21nov", "pie"]), np.maximum(flujo["plan", "liviano"], flujo["obs_21nov", "liviano"]); fl = np.maximum(flp, fla)
    liv = corte("b_central", "liviano"); gad = np.array([t["h"]["sus_corre_canada_gad"] == 1 for t in T]); cauce = veh & (osr | gad | liv) & (casco | np.array([t["tipo"] in ("primary", "secondary", "tertiary") for t in T]))
    def choque(i, bote=False):
        """Un tramo puede ser corredor y cauce a la vez: decir para qué sirve."""
        if not cauce[i]: return dict(conflicto_con=None, uso="sin conflicto en los datos")
        return dict(conflicto_con="c_calle_cauce", uso=("solo vehículo de emergencia y con agua: no hay rodeo seco" if bote else "solo a pie y con agua: el modelo pasa el límite de un auto liviano") if liv[i] else "cañada trazada por el GAD: comprobar si lleva agua" if gad[i] else "con agua observada")
    def ancho(i): return dict(ancho_m=T[i]["ancho_m"], ancho_origen=T[i]["ancho_origen"], medir_ancho=T[i]["ancho_origen"].startswith("supuesto"))
    def fila(i, clase, motivo, prio, **k): LIB.append((red.gs[i], dict(id_tramo=idt[i], clase=clase, calle=T[i]["nombre"] or "(sin nombre)", barrio=tbar[i], ambito="casco" if casco[i] else "rural", tipo=T[i]["tipo"], longitud_m=T[i]["longitud_m"], motivo=motivo, prioridad=prio, evidencia_de_agua=evidencia(i), abierta_en_estres=bool(ab_est[i]), fuera_del_modelo=T[i]["h"]["m_dominio"] != "dentro", **ancho(i), **k)))
    a_ix = set()
    for i in np.flatnonzero(veh & ab_pie):
        p = Cd.get(red.bloque[i], {}); aip, aia = max(p.get("aisla_plan_pie", 0), p.get("aisla_obs_21nov_pie", 0)), max(p.get("aisla_plan_liviano", 0), p.get("aisla_obs_21nov_liviano", 0)); ai = max(aip, aia); mt = []
        for q, sq, tx in ((aip, p.get("a_pie_si_se_corta_seco", 0), "a pie"), (aia, p.get("en_auto_si_se_corta_seco", 0), "en auto")):
            if q >= 50: mt.append(f"última salida {tx}: si se bloquea, {q} personas se quedan sin camino {tx} a un candidato" + (" (solo con agua: en seco hay otra vía)" if sq < 20 else ""))
        if fl[i] >= 200: mt.append("pasan camino a un candidato: " + " y ".join(f"{int(q)} personas {tx}" for q, tx in ((flp[i], "a pie"), (fla[i], "en auto")) if q >= 1))
        if near[i] and fl[i] >= 30: mt.append("acceso a un refugio propuesto")
        if mt: a_ix.add(i); fila(i, "a_ultima_salida_o_corredor", "; ".join(mt), 1 if ai >= 50 else 2, personas_que_pasan=int(fl[i]), personas_que_pasan_a_pie=int(flp[i]), personas_que_pasan_en_auto=int(fla[i]), personas_que_aisla=ai, personas_que_aisla_a_pie=aip, personas_que_aisla_en_auto=aia, modo_ultima_salida=" ".join(k for k, q in (("pie", aip), ("liviano", aia)) if q >= 50) or None, **choque(i), certeza="media: sigue abierta en el modelo y sin agua observada" if T[i]["h"]["m_dominio"] == "dentro" else "baja: fuera del modelo")

    # botes: zonas donde flota un zodiac y borde al que llega un vehículo
    af = json.loads((ROOT / "capas/operativas/areas_afectadas.geojson").read_text())["features"]; obz = [utm(shape(f["geometry"])).buffer(0) for f in af if f["properties"]["tipo"] == "inundacion" and f["properties"]["id"] in B46.AREAS_CON_CALLE]
    tr_ = ~M.inv; hh = M.d["b_central_h"]; cel = [shapely.box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)) for f, c in zip(*np.where(np.nan_to_num(hh) >= BOTE_H)) for (x0, y0), (x1, y1) in [(tr_ * (int(c), int(f)), tr_ * (int(c) + 1, int(f) + 1))]]
    zona = shapely.union_all(cel + obz).buffer(16).buffer(-16); vg = np.array([v["g"] for v in V]); vasos = []
    for z in getattr(zona, "geoms", [zona]):
        en = shapely.contains(z, vg)
        if pob[en].sum() >= 100: vasos.append((z, en))
    vasos.sort(key=lambda x: -pob[x[1]].sum()); botes, res_b = [], []; usados = defaultdict(set); bz = []; cer_e = red.apto["emergencia"] & ~ab_em; grado = defaultdict(list)
    for i in np.flatnonzero(cer_e): grado[red.eu[i]].append(i); grado[red.ev[i]].append(i)
    bas = {k: fuente_punto("emergencia", ab_em, U(*q[1:])) for k, q in BASES.items()}; x, y, w, tr = red.matriz(ab_em); trd = dict(zip(zip(x.tolist(), y.tolist()), tr.tolist())); n = red.nN + len(bas); XX = np.r_[x, np.repeat(np.arange(red.nN, n), 2)]; fb = [f for k in bas for f in bas[k]]
    pen = np.where(liv | gad, 20., 1.)   # el camión rodea los cauces si puede; la distancia se mide después sin esta penalización
    DB, PB = dijkstra(csr_matrix((np.r_[w * pen[tr], [f[1] + .01 for f in fb]], (XX.astype(int), np.r_[y, [f[0] for f in fb]].astype(int))), shape=(n, n)), indices=np.arange(red.nN, n), return_predecessors=True); kb = list(bas)
    XY = {}; [XY.__setitem__(a, g.coords[j]) for g, u_, v_ in zip(red.gs, red.eu, red.ev) for a, j in ((u_, 0), (v_, -1))]; alc = {k: int(np.isfinite(DB[j, :red.nN]).sum()) for j, k in enumerate(kb)}
    def largo(j, nd):
        q, l = nd, 0.
        while PB[j, q] >= 0 and PB[j, q] < red.nN: l += red.w[trd[PB[j, q], q]]; q = PB[j, q]
        return l + DB[j, q]
    for nz, (z, en) in enumerate(vasos, 1):
        ca = []
        for nd, cs in grado.items():
            if not np.isfinite(DB[:, nd]).any(): continue
            ag = [i for i in cs if red.gs[i].intersects(z.buffer(5))]
            se = [i for i in np.flatnonzero(ab_em & ((red.eu == nd) | (red.ev == nd))) if T[i]["apto_remolque_bote"] != "no"]
            if ag and se: ca.append((nd, ag, se))
        pv = pob[en]; X = np.array([(v.x, v.y) for v in vg[en]]); bz.append((z, dict(zona=nz, personas=P_(en), viviendas=int(en.sum()), barrios="; ".join(f"{a} ({b_})" for a, b_ in Counter(v["barrio"] or "fuera" for v, q in zip(V, en) if q).most_common(6)), puntos_de_botadura=0)))
        mejor = np.full(len(X), np.inf); eleg = []; ca0 = list(ca)
        while ca and len(eleg) < (5 if P_(en) >= 800 else 2):
            pun = []
            for nd, ag, se in ca:
                d_ = np.hypot(*(X - XY[nd]).T); vm = max(T[i]["h"]["m_b_central_v_ms"] or 0 for i in ag); pun.append((float((pv * np.minimum(mejor, d_)).sum()) * (1.15 if vm > 1 else 1) * (1.05 if any(T[i]["apto_remolque_bote"] != "si" for i in se) else 1), nd, ag, se, vm, d_))
            b0 = min(pun, key=lambda q: q[0])
            if eleg and b0[0] > .95 * float((pv * mejor).sum()): break
            mejor = np.minimum(mejor, b0[5]); eleg.append(b0); ca = [q for q in ca if q[0] != b0[1]]
        for j, b_ in enumerate(kb):           # una base que queda aislada necesita su propio punto
            c1 = [q for q in ca0 if np.isfinite(DB[j, q[0]])]
            if c1 and not any(np.isfinite(DB[j, q[1]]) for q in eleg): nd, ag, se = min(c1, key=lambda q: float((pv * np.hypot(*(X - XY[q[0]]).T)).sum())); eleg.append((0, nd, ag, se, max(T[i]["h"]["m_b_central_v_ms"] or 0 for i in ag), np.hypot(*(X - XY[nd]).T)))
        for k, (_, nd, ag, se, vm, d_) in enumerate(eleg, 1):
            di = {b_: int(largo(j, nd)) if np.isfinite(DB[j, nd]) else None for j, b_ in enumerate(kb)}; idp = f"BOT-{nz}{'ABCDEFGH'[k - 1]}"; ip = se[0]
            prop = np.array([d_ <= np.min([np.hypot(*(X - XY[q[1]]).T) for q in eleg], axis=0)]).ravel()
            o = dict(id=idp, zona=nz, calle_seca=T[ip]["nombre"] or "(sin nombre)", calle_con_agua="; ".join(nombres(ag, 3)), barrio=tbar[ip] or tbar[ag[0]], personas_mas_cercanas=int(round(pv[prop].sum())), distancia_media_m=int(np.average(d_[prop], weights=pv[prop])) if prop.any() else None,
                     **{f"dist_desde_{b_.lower()}_m": v for b_, v in di.items()}, velocidad_max_modelada_ms=r(vm), corriente_fuerte=vm > 1, calado_modelado_en_la_calle_con_agua_m=r(max(T[i]["h"]["m_b_central_h_m"] or 0 for i in ag)), agua_observada=any(osi[i] for i in ag), remolque=T[ip]["apto_remolque_bote"],
                     comprobar_en_campo="ancho y giro de camión con remolque; pendiente de la botadura; tendido eléctrico; objetos hundidos; el borde se mueve con el nivel del agua"); botes.append((Point(XY[nd]), o)); bz[-1][1]["puntos_de_botadura"] += 1
            for j, b_ in enumerate(kb):
                q = nd
                if not np.isfinite(DB[j, nd]): continue
                while PB[j, q] >= 0 and PB[j, q] < red.nN: p = PB[j, q]; usados[trd[p, q]].add((b_, idp)); q = p
    for i, q in usados.items():
        bs = sorted({a for a, _ in q}); cb_ = "condicionado" if T[i]["apto_remolque_bote"] != "si" else "si"
        fila(i, "b_acceso_de_botes", f"ruta de {', '.join(bs)} a {', '.join(sorted({c for _, c in q}))}", 1, bases=" ".join(bs), destinos=" ".join(sorted({c for _, c in q})), remolque=cb_, **choque(i, True), certeza="media: abierta a vehículo de emergencia en b_central y sin agua observada; sin prueba con remolque" if T[i]["h"]["m_dominio"] == "dentro" else "baja: fuera del modelo")
    # cauces
    for i in np.flatnonzero(cauce):
        h = T[i]["h"]; o, md, g = bool(osr[i]), bool(liv[i]), bool(gad[i]); ce = "alta: observado y modelado" if o and md else "media-alta: observado; el modelo la da seca o no llega" if o else "media: cañada del GAD y modelo" if g and md else "media: trazo de cañada del GAD" if g else "por verificar: solo modelo" + (" (3 de 3 escenarios)" if ev_mod[i] == 3 else "")
        mt = [x for x, c in (("agua observada en 2026", o), (f"modelo b_central: {h['m_b_central_h_m']} m, {h['m_b_central_v_ms']} m/s", md), ("el GAD traza una cañada por la calle", g)) if c]
        fila(i, "c_calle_cauce", "; ".join(mt), 1 if o else 2 if g else 3, certeza=ce, calado_b_central_m=h["m_b_central_h_m"], hv_b_central_m2s=h["m_b_central_hv_m2s"])
    escribir("calles_libres.geojson", LIB, "Propuesta de calles sin estacionamiento, en tres clases que se cuentan por separado; un tramo puede estar en varias. Si un corredor (a o b) es además cauce (c), lo dicen conflicto_con y uso. Los campos *_a_pie y *_en_auto no se suman. fuera_del_modelo: ahí no hay estimación de agua, que no es lo mismo que seco. La clase b responde a lo que ocupa un remolque; no consta en ninguna fuente que en 2026 un auto estacionado bloqueara botes. Prioridad 1 a 3. El ancho supuesto hay que medirlo antes de proponer una ordenanza.")
    escribir("botadura_botes.geojson", botes, "Puntos de botadura: última esquina a la que llega un vehículo de emergencia en el escenario plan, junto a una calle con agua navegable. Son del nivel máximo modelado; con menos agua el borde está más adentro.")
    escribir("zonas_navegables.geojson", bz, f"Zonas de 100 personas o más con {BOTE_H} m de agua o más en b_central, o inundación observada el 21-nov trazada por calles.")

    # ¿desde qué base se llega a cada punto, en cada escenario?
    bas_e = {}
    for e in ("seco", "b_central", "obs_21nov", "plan", "estres"):
        lab = LAB[e, "emergencia"][0]; lb = {k: {lab[f[0]] for f in fuente_punto("emergencia", None, U(*q[1:]))} - {-1} for k, q in BASES.items()}
        bas_e[e] = dict(nodos_que_alcanza={k: int(np.isin(lab, list(q)).sum()) if q else 0 for k, q in lb.items()}, puntos_que_alcanza={k: [o["id"] for g, o in botes if lab[min(XY, key=lambda n: g.distance(Point(XY[n])))] in q] for k, q in lb.items()})
    print("bases", bas_e, flush=True)

    # ------------------------------------------------ sensibilidad
    sens = []; nref = {}
    VAR = {"pie": {"base (h 0,5 · hv 0,4 · v 3)": (.5, .4, 3.), "intermedio (0,3 · 0,3 · 1,5)": (.3, .3, 1.5), "adulto sano (1,2 · 0,6 · 3)": (1.2, .6, 3.), "base −10 %": (.45, .36, 2.7), "base +10 %": (.55, .44, 3.3)},
           "pie_vulnerable": {"base (0,15 · 0,4 · 3)": UMBRAL_VULNERABLE, "sin pisar agua (0,05)": (.05, .4, 3.), "0,10 m": (.1, .4, 3.), "0,20 m": (.2, .4, 3.), "0,30 m": (.3, .4, 3.)},
           "liviano": {"base (0,3 · 0,3 · 3)": (.3, .3, 3.), "estricto (0,15 · 0,2 · 2)": (.15, .2, 2.), "con energía h+v²/2g ≥ 0,3": (.3, .3, 2., .3), "4x4 grande (0,5 · 0,6 · 3)": (.5, .6, 3.), "base −10 %": (.27, .27, 2.7), "base +10 %": (.33, .33, 3.3)},
           "emergencia": {"base (0,6 · 0,6 · 3)": (.6, .6, 3.), "4x4 grande (0,5 · 0,6 · 3)": (.5, .6, 3.), "con energía h+v²/2g ≥ 0,6": (.6, .6, 2., .6), "carga total h+v²/2g ≥ 0,6 con v ≤ 3": (.6, .6, 3., .6), "vado de 0,9 m (0,9 · 0,8 · 3)": (.9, .8, 3.), "base −10 %": (.54, .54, 2.7), "base +10 %": (.66, .66, 3.3)}}
    def prueba(e, m, nom, cer, us=None, sentido=False):
        us = refs(e) if us is None else us; d = red.viviendas(m, red.resolver(m, cer, us, sentido, arbol=False))[0]; x = sinref(d); vl = red.islas(m, cer)[1]; w = np.bincount(vl[vl >= 0], pob[vl >= 0])
        sens.append(dict(escenario=e, modo=m, prueba=nom, personas_sin_refugio=P_(x), viviendas_sin_refugio=int(x.sum()), islas_30_personas_o_mas=int((w >= ISLA_MIN).sum()), personas_encerradas=P_(x & ~cer[red.vt[m]] & (red.vd[m] <= ACCESO_VIV_M[m])))); return x
    priv = np.array([t["acceso"] == "privado" or t["barrera"] in ("gate", "lift_gate") for t in T]); casos_v = []
    for m in MODOS:
        for nom, u in VAR[m].items():
            for e in ("b_bajo", "b_central", "b_alto", "plan"):
                x = prueba(e, m, nom, cerrados(e, m, u)); casos_v.append((m, e, nom, x))
        for e in ("central", "alto"): prueba(e, m, "otra familia de pérdidas del modelo", corte(e, m), refs("b_central"))
        for e in ("plan", "obs_21nov"):
            prueba(e, m, "refugios del conjunto B", cerrados(e, m), conjB); prueba(e, m, "refugios del conjunto A", cerrados(e, m), refs(e, "A")); prueba(e, m, "sin vías privadas ni con portón", cerrados(e, m) | priv)
            prueba(e, m, "solo sitios ya usados en 2026", cerrados(e, m), [i for i in refs(e) if i in oficial])
        prueba("obs_21nov_posible", m, "cierres posibles", po21); prueba("obs_21nov", m, "sin ningún cierre añadido por relato", obs["21nov"] == "si")
        for k in REL: prueba("obs_21nov", m, f"sin el cierre de {k}", (obs["21nov"] == "si") | np.logical_or.reduce([x for q, x in REL.items() if q != k]))
        if m != "pie":
            for e in ("plan", "obs_21nov"): prueba(e, m, "respetando el sentido único", cerrados(e, m), sentido=True)
        if m == "emergencia":
            for e in ("plan", "obs_21nov"): prueba(e, m, "solo vías «si», sin las condicionadas", cerrados(e, m) | np.array([t["apto_emergencia"] != "si" for t in T]))
            prueba("b_central", m, "lo observado no corta a emergencia", cerrados("b_central", m))
    # infiltración: solo hay calado en el tiempo, no velocidad; se compara con b_central evaluado igual (solo h > 0,5 o 0,15 m)
    inf = {}
    for n in ("b_central", "b_central_F10", "b_central_F15", "b_central_F20", "b_central_F30", "b_central_F35", "b_manning_bajo", "b_manning_alto"):
        z = np.load(ROOT / f"estudios/santa-cruz/datos/modelo2d/{n}/cuadros_10min.npz"); hx = np.nan_to_num(z["calado"].max(0)); iv = ~type(M.inv)(*[float(x) for x in z["transform"].ravel()[:6]]); cx = []
        for g in red.gs:
            q = [iv * tuple(x) for x in B46.puntos_de(g)]; cx.append(max((float(hx[int(math.floor(f)), int(math.floor(c))]) for c, f in q if 0 <= f < hx.shape[0] and 0 <= c < hx.shape[1]), default=0.))
        for m in ("pie", "pie_vulnerable"): prueba(n, m, "infiltración y rugosidad, solo calado", np.array(cx) > UMB[m][0], refs("b_central")); inf[f"{n}, {m}"] = sens[-1]["personas_sin_refugio"]
    print("infiltración", inf, flush=True)
    with open(SAL / "sensibilidad.csv", "w", newline="") as fh: z = csv.DictWriter(fh, fieldnames=list(sens[0])); z.writeheader(); z.writerows(sens)
    seco_pie = sinref(SOL["seco", "pie"][1]); X = np.array([sinref(SOL[e, "pie"][1]) for e in ("b_bajo", "b_central", "b_alto", "obs_21nov", "plan", "estres")] + [x for m, e, nom, x in casos_v if m == "pie" and not nom.startswith("base (")]); nx_ = X.sum(0)
    for v in range(red.nV):
        VP[v]["certeza_pie"] = "sin_refugio_ya_en_seco" if seco_pie[v] else "sin_refugio_en_todas_las_pruebas" if nx_[v] == len(X) else "con_refugio_en_todas_las_pruebas" if nx_[v] == 0 else "depende_del_escenario"; VP[v]["pruebas_sin_refugio_pie"] = f"{nx_[v]}/{len(X)}"
    rob = {k: P_(np.array([p["certeza_pie"] == k for p in VP])) for k in ("sin_refugio_ya_en_seco", "sin_refugio_en_todas_las_pruebas", "con_refugio_en_todas_las_pruebas", "depende_del_escenario")}; rob["pruebas"] = len(X); rob["composicion"] = "22 distintas: seis escenarios con agua y cuatro variantes del umbral a pie en b_bajo, b_central, b_alto y plan. No incluye infiltración, otras pérdidas ni personas vulnerables"
    pb = defaultdict(lambda: defaultdict(float))
    for v, p in enumerate(VP):
        q = pb[p["barrio"] or p["parroquia"].title() + " (fuera de barrios)"]; q["personas"] += pob[v]; q[p["certeza_pie"]] += pob[v]
        for e in PRINCIPALES: q[f"sin_refugio_{e}_pie"] += pob[v] * (p[f"{e}_pie_estado"] != "con_refugio")
        for e in ("b_central", "plan"): q[f"sin_refugio_{e}_pie_vulnerable"] += pob[v] * (p[f"{e}_pie_vulnerable_estado"] != "con_refugio")
        q["ruta_se_corta_antes_de_ver_agua_b_central"] += pob[v] * bool(p["b_central_ruta_se_corta_antes_de_ver_agua"])
    # ¿las conclusiones centrales aguantan? pares de lugares unidos o no, por escenario y umbral
    PAR = {"El Edén ↔ RF-01 Colegio Cázares": ((-90.3107, -.7395), (-90.31824, -.73851)), "Pelican Bay ↔ RF-01 Colegio Cázares": ((-90.3105, -.7425), (-90.31824, -.73851)), "Centro ↔ RF-01 Colegio Cázares": ((-90.3143, -.7450), (-90.31824, -.73851)), "Centro ↔ Bellavista": ((-90.3143, -.7450), (-90.3247, -.6936)),
           "Bellavista ↔ Santa Rosa": ((-90.3247, -.6936), (-90.4073, -.6520)), "Bomberos ↔ Hospital": (BASES["BOMBEROS"][1:], HOSPITAL), "Bomberos ↔ rampa del Parque": (BASES["BOMBEROS"][1:], BASES["PNG"][1:]), "Muelle ↔ Bomberos": (BASES["MUELLE"][1:], BASES["BOMBEROS"][1:]), "Centro ↔ El Mirador": ((-90.3143, -.7450), (-90.3215, -.7300))}
    pares = {}
    for nm, (a, b_) in PAR.items():
        q = {}
        for m in MODOS:
            for e in ESC:
                cs = [None] if e in ("seco", "obs_21nov", "obs_21nov_posible", "obs_30oct_2nov") else list(VAR[m].values()); si = sum(unidos(m, cerrados(e, m, u), a, b_) for u in cs)
                q[f"{e}, {m}"] = f"unidos en {si} de {len(cs)}"
        pares[nm] = q

    # ------------------------------------------------ ¿se podía llegar al Colegio Cázares? (r20: vías inundadas a las 07:59, sin decir cuáles)
    kz = idr.index("RF-01"); caz = {}; GOLP = ("LA CASCADA", "LAS ORQUIDEAS", "ESCALESIA", "LA UNION", "MATAZARNOS", "LOS ARRAYANES", "EL EDEN", "PELIKAN BAY"); bv = np.array([v["barrio"] in GOLP for v in V])
    aro = {d: np.array([g.crosses(R[kz]["g"].buffer(d).exterior) or g.intersects(R[kz]["g"].buffer(d).exterior) for g in red.gs]) for d in (150, 300)}
    for e in ("seco", "obs_21nov", "obs_21nov_posible", "b_central", "plan", "estres"):
        for m in MODOS:
            cer = cerrados(e, m); d = red.viviendas(m, red.resolver(m, cer, [kz], arbol=False))[0]; ll = np.isfinite(d[0])
            caz[f"{e}, {m}"] = dict(personas_que_llegan=P_(ll), de_los_barrios_mas_golpeados=P_(ll & bv), poblacion_de_esos_barrios=P_(bv), calles_abiertas_a_150_m=int((aro[150] & red.apto[m] & ~cer).sum()), de=int((aro[150] & red.apto[m]).sum()), calles_abiertas_a_300_m=int((aro[300] & red.apto[m] & ~cer).sum()), de_300=int((aro[300] & red.apto[m]).sum()))
    cer = cerrados("obs_21nov_posible", "pie"); caz["calles_a_300_m_con_agua_posible_o_modelada"] = nombres(np.flatnonzero(aro[300] & (cer | corte("b_central", "pie"))), 8)
    # ------------------------------------------------ rutas de tsunami que suben hacia calles con agua
    ts = [(g, p) for g, p in B46.leer("capas/final/tsunami_rutas_evacuacion.geojson") if p.get("localidad") == "PUERTO AYORA"]; tsu = {}
    for nm, x in (("agua_observada_21nov", obs["21nov"] == "si"), ("modelo_b_central_corta_a_pie", corte("b_central", "pie"))):
        z = shapely.union_all(shapely.buffer(red.gs[x], 8)); l = np.array([g.intersection(z).length for g, _ in ts]); tsu[nm] = dict(rutas_con_mas_de_20_m=int((l > 20).sum()), de=len(ts), km=r(l.sum() / 1000), vias=sorted({p["via"].title() for (_, p), q in zip(ts, l) if q > 20 and p.get("via")}))
    # ------------------------------------------------ indicios de por dónde anduvieron los botes: zonas, no rutas
    mic = [i for i in range(red.nT) if (T[i]["nombre"] or "").lower() == "miconia"]
    ind = [(shapely.union_all(red.gs[mic]).buffer(25), dict(fecha="2026-11-21", hora="08:42", medio="kayak", lugar="calle Miconia, La Cascada", precision_m=None, confianza="media", fuente="r07, h067", lectura="se circuló por esta calle; no se sabe por dónde entraron")),
           (U(-90.3115, -.7383).buffer(250), dict(fecha="2026-11-21", hora="07:44", medio="bote", lugar="entre Los Arrayanes y El Edén, junto a Juan León Mera", precision_m=250, confianza="media", fuente="h065", lectura="zona, no ruta: el video nombra el sector, no la calle, y el bote no se distingue")),
           (R[idr.index("RF-14")]["g"].buffer(150), dict(fecha="2026-10-31", hora="01:15 a 01:20", medio="zodiac del Parque, en camión desde el muelle", lugar="tienda junto a la escuela Loma Linda", precision_m=150, confianza="media", fuente="crónica con testigos de Bitácora Ambiental (una sola fuente)", lectura="punto de llegada; las calles del recorrido no se nombran"))]
    escribir("indicios_rescate.geojson", ind, "Zonas donde alguna fuente sitúa botes o kayaks. No son rutas: ninguna fuente dice por qué calles entraron. No dibujarlas como línea.")

    # ------------------------------------------------ salidas
    escribir("viviendas_rutas.geojson", [(v["g"], p) for v, p in zip(V, VP)], "Un punto por vivienda (SNGR). <escenario>_<modo>_estado: con_refugio, calle_cortada (el tramo de su puerta está cortado), encerrada (su isla no tiene refugio), lejos_de_via_apta. Tiempo a pie a 0,75 m/s. ultima_salida_min: minutos respecto al momento en que el modelo ya cortó la mitad de las calles de La Cascada; negativo = hay que salir antes. Es orden relativo, no hora de reloj. Nadie se asigna a RF-01 ni a RF-02: no usar hasta comprobar.")
    escribir("rutas_tramos.geojson", [(red.gs[i], dict(id_tramo=idt[i], calle=T[i]["nombre"], tipo=T[i]["tipo"], barrio=tbar[i], longitud_m=T[i]["longitud_m"], **{f"personas_{e}_pie": int(round(flujo[e, "pie"][i])) for e in PRINCIPALES}, **{f"personas_{e}_liviano": int(round(flujo[e, "liviano"][i])) for e in ("seco", "obs_21nov", "plan")},
             abierta_plan_pie=bool(ab_pie[i]), abierta_estres_pie=bool(ab_est[i]), sin_modelo=bool(sinm[i]), evidencia_de_agua=evidencia(i), corte_b_central_min=int(round((hor["b_central"][i] - np.median(hor["b_central"][(tbar == "LA CASCADA") & np.isfinite(hor["b_central"])])) * 60)) if np.isfinite(hor["b_central"][i]) else None)) for i in range(red.nT) if max(flujo[e, "pie"][i] for e in PRINCIPALES) >= 1 or max(flujo[e, "liviano"][i] for e in ("seco", "obs_21nov", "plan")) >= 1],
             "Rutas de todas las viviendas sumadas por tramo: cuántas personas pasan camino a su refugio más cercano, por escenario. corte_b_central_min: cuándo se corta a pie, en minutos relativos (ver viviendas_rutas). En seco y obs_21nov incluye los caminos hacia RF-01 y RF-02, que no deben usarse hasta comprobar.")
    escribir("islas.geojson", isl_f, "Zonas que quedan unidas entre sí y separadas del resto al cerrar los tramos, por escenario y modo; 1 = la de más gente. Solo islas de 30 personas o más. El borde es un margen de 34 m alrededor de las calles abiertas.")
    escribir("barreras.geojson", bar_f, "Grupos de tramos cortados que separan dos o más islas del mismo escenario y modo.")
    escribir("tramos_criticos.geojson", crit, "Por cuadra: personas que pierden todo refugio (aisla_*) y kilómetros-persona añadidos si esa cuadra se corta, además de lo ya cortado en el escenario. Usar los campos por modo (a_pie_*, en_auto_*, aisla_*): personas_sin_refugio_si_se_corta_con_agua, _seco, _max y paso_unico_solo_con_agua son el mayor de los modos, se conservan por compatibilidad y no deben citarse sin decir el modo. *_hospital: personas que pierden la conexión de un vehículo de emergencia con el hospital.")
    # verificación de campo. Primero, la cuadra que más mueve el resultado
    q = dec["b_central, pie"]; verif.append((red.gs[iD].interpolate(.5, True), dict(prioridad=1, tema="cruce_decisivo", id_ref=TRAMO_DECISIVO, lugar=f"calle sin nombre de {int(red.w[iD])} m ({tbar[iD]})", comprobar="marca de agua del 30-oct y del 21-nov, cota de la calzada y si se podía cruzar a pie", por_que=f"si se corta, {q['personas_sin_refugio_si_esta_cortado']} personas sin camino a un candidato en b_central; si sigue abierta, {q['personas_sin_refugio_si_sigue_abierto']}")))
    npl = [R[i]["id"] for i in minimo]
    for i, q in enumerate(R):
        o = ref_f[i][1]
        if i in minimo or i in ampliado or i in oficial: verif.append((q["g"], dict(prioridad=1 if i in minimo or i in oficial else 2, tema="refugio", id_ref=q["id"], lugar=q["nombre"], comprobar=o["comprobar_en_campo"], por_que=f"{o['situacion']}; " + ("conjunto mínimo" if i in minimo else "conjunto ampliado" if i in ampliado else "se usó en 2026 o es oficial"))))
    top = {}; [top.setdefault(c[1]["id_cuadra"], c) for k in ("a_pie_si_se_corta_con_agua", "en_auto_si_se_corta_con_agua") for c in sorted(crit, key=lambda c: -c[1][k])[:20]]   # las peores a pie y las peores en auto
    for g, p in top.values():
        if p["personas_sin_refugio_si_se_corta_con_agua"] >= 50: verif.append((g.interpolate(.5, True) if g.geom_type == "LineString" else g.representative_point(), dict(prioridad=1 if p["personas_sin_refugio_si_se_corta_con_agua"] >= 200 else 2, tema="ultima_salida", id_ref=p["id_cuadra"], lugar=f"{p['calle']} ({p['barrio'] or 'fuera de barrios'})", comprobar="si de verdad no hay otra salida (pasajes, predios), si se mojó en 2026 y qué ancho libre queda con autos estacionados", por_que=f"si se corta, se quedan sin camino a un candidato {p['a_pie_si_se_corta_con_agua']} personas a pie y {p['en_auto_si_se_corta_con_agua']} en auto (no se suman)", a_pie=p["a_pie_si_se_corta_con_agua"], en_auto=p["en_auto_si_se_corta_con_agua"])))
    for g, o in botes: verif.append((g, dict(prioridad=1, tema="botadura", id_ref=o["id"], lugar=f"{o['calle_seca']} ({o['barrio']})", comprobar=o["comprobar_en_campo"], por_que=f"acceso a la zona {o['zona']} con agua navegable")))
    con = [i for i in range(red.nT) if osr[i] and T[i]["h"]["m_dominio"] == "dentro" and T[i]["h"]["m_b_central_h_m"] < .1 and T[i]["apto_vehiculo"] != "no"]; gr = connected_components(csr_matrix((np.ones(len(con)), (red.eu[con], red.ev[con])), shape=(red.nN, red.nN)), directed=False)[1]; gg = defaultdict(list); [gg[gr[red.eu[i]]].append(i) for i in con]
    for ix in gg.values(): verif.append((shapely.union_all(red.gs[ix]).representative_point(), dict(prioridad=1 if any(T[i]["tipo"] == "primary" for i in ix) else 2, tema="observado_vs_modelo", id_ref=" ".join(idt[ix][:12]), lugar="; ".join(nombres(ix, 3)), comprobar="marca de agua, alcantarilla y por dónde cruza la encañada: hubo agua y el modelo la da seca", por_que=f"{int(red.w[ix].sum())} m con agua observada que b_central no ve")))
    for g, p in nuevos:
        if p["escenario"] in ("plan", "obs_21nov"): verif.append((g.representative_point(), dict(prioridad=1 if p["personas"] >= 200 else 2, tema="refugio_nuevo", id_ref=f"{p['escenario']}#{p['isla']}", lugar=p["barrios"], comprobar="buscar un edificio techado en alto; probar si hay paso a pie hacia otra isla", por_que=f"{p['personas']} personas sin ningún candidato alcanzable")))
    med = defaultdict(list); [med[(p["calle"], p["barrio"])].append((g, p)) for g, p in LIB if p["medir_ancho"] and p["prioridad"] == 1 and p["clase"] != "c_calle_cauce" and p["ambito"] == "casco"]
    for (c, b_), z in med.items(): verif.append((shapely.union_all([g for g, _ in z]).representative_point(), dict(prioridad=2, tema="ancho_de_calle", id_ref=" ".join(sorted({p["id_tramo"] for _, p in z})[:12]), lugar=f"{c} ({b_})", comprobar="ancho libre entre bordillos y con autos estacionados", por_que="ancho supuesto por tipo de vía; clases " + " ".join(sorted({p["clase"][0] for _, p in z})))))
    escribir("verificacion_campo.geojson", sorted(verif, key=lambda x: x[1]["prioridad"]), "Qué hay que ir a comprobar. Prioridad 1 = cambia una conclusión del estudio. Falta un punto para la iglesia Divino Niño (Bellavista), que fue refugio desde el 1-nov según la SNGR: no hay coordenada confiable. Allí cerca, la encañada bajó con mucho caudal el 21-nov (r26).")
    def km(c, f=lambda p: True): return r(sum(p["longitud_m"] for _, p in LIB if p["clase"].startswith(c) and f(p)) / 1000)
    def calles(c, f=lambda p: True, n=25):
        o = Counter(); [o.update({p["calle"] + f" [{p['barrio'].title()}]": p["longitud_m"]}) for _, p in LIB if p["clase"].startswith(c) and f(p) and p["ambito"] == "casco"]; return {k: int(v) for k, v in o.most_common(n)}
    un = {p["id_tramo"]: p["longitud_m"] for _, p in LIB}; mz = [p for _, p in B46.leer("capas/final/manzanas_inec.geojson")]; minec = dict(manzanas=len(mz), personas=int(round(sum(p.get("pob_estimada") or 0 for p in mz))), viviendas=int(sum(p.get("viviendas") or 0 for p in mz)))
    res = dict(nota="Estimación propia. plan = modelo b_central + agua observada; a pie, 0,75 m/s. Sin frecuencia: no hay periodo de retorno por tramo.", poblacion=dict(viviendas=red.nV, personas=int(round(tot)), origen="17 233 es el total del cantón en el censo de 2022 (cifra que dan Wikipedia y citypopulation.de; no se comprobó en un documento del INEC) repartido entre las viviendas de la SNGR: no es un conteo por casa", contraste_manzanas_inec=minec, advertencia="Contra las manzanas del INEC salen unas 1 600 personas y unas 900 viviendas más; el reparto por barrio tiene ese margen. No cuenta turistas"),
               regresion_con_la_base={k: dict(base=a, reproducido=b_) for k, (a, b_) in reg.items()}, cierres_por_relato_21nov=rel_r, tramo_decisivo=tramo_dec, km_cerrados={f"{e}, {m}": r(red.w[red.apto[m] & cerrados(e, m)].sum() / 1000, 1) for e in ESC for m in MODOS},
               escenarios=RES, adicional_por_la_inundacion={k: v["personas_sin_refugio"] - RES["seco, " + k.split(", ")[1]]["personas_sin_refugio"] for k, v in RES.items() if not k.startswith("seco")}, acceso_al_colegio_cazares=caz, rutas_de_tsunami_con_agua=tsu, duracion_observada=DURACION, bloqueos_documentados=BLOQUEOS, pedidos_de_informacion=PEDIDOS, dinamica=dyn, por_barrio={k: {a: int(round(b_)) for a, b_ in q.items()} for k, q in sorted(pb.items())},
               refugios=dict(lectura_del_conjunto_minimo=f"Es una de {len(opt)} soluciones del mismo tamaño ({len(minimo)}): hay que leerlo como «uno por zona, a elegir entre equivalentes» (zonas). RF-01 y RF-02 no cuentan hasta comprobar cota y marcas. Sin los cierres por relato del 21-nov bastarían {len(min_sr)}. Da camino, no plazas (ver capacidad).", conjunto_minimo=npl, numero_de_soluciones_del_mismo_tamano=len(opt), siempre_presentes=[idr[i] for i in sorted(frec) if frec[i] == len(opt)], zonas=zonas_min, conjunto_minimo_sin_cierres_por_relato=[idr[i] for i in min_sr], capacidad=dict(m2_por_persona=M2_PERSONA, lectura="Plazas = huella del edificio / 3,5 m². No es capacidad comprobada y puede fallar en los dos sentidos: no descuenta muros ni otros usos, y en RF-01 (74 plazas, 221 personas el 21-nov) y RF-03 (44 plazas, 65 personas el 31-oct) queda por debajo de la gente que durmió allí. Sirve para ver que faltan plazas, no para asignar", cifras_oficiales=CAPACIDAD_OFICIAL, plazas_del_conjunto_minimo=int(plz[minimo].sum()), por_escenario=capd),
                alternativas_equivalentes=equivalentes(minimo), conjunto_ampliado=[idr[i] for i in ampliado], cobertura_conjunto_minimo=cobertura(minimo), cobertura_conjunto_ampliado=cobertura(ampliado), cobertura_conjunto_minimo_si_se_confirman_RF01_y_RF02=cobertura(sorted(set(minimo) | {idr.index("RF-01"), idr.index("RF-02")}), True), cobertura_todos_los_candidatos=cobertura(conjB), cobertura_todos_contando_RF01_y_RF02=cobertura(conjB, True), situacion=dict(Counter(o["situacion"].split(":")[0] for _, o in ref_f)), islas_con_un_solo_candidato={idr[i]: v for i, v in unico.items() if v}, islas_sin_candidato=[p for _, p in nuevos], falta="Iglesia Divino Niño (Bellavista): refugio desde el 1-nov (48 personas en el pico, SitRep 08), sin coordenada confiable"),
               tramos_criticos=dict(cuadras=len(crit), paso_unico_solo_con_agua_a_pie=sum(p["paso_unico_solo_con_agua_a_pie"] for _, p in crit), paso_unico_solo_con_agua_en_auto=sum(p["paso_unico_solo_con_agua_en_auto"] for _, p in crit), cuadras_de_50_o_mas_a_pie=sum(p["a_pie_si_se_corta_con_agua"] >= 50 for _, p in crit), cuadras_de_50_o_mas_en_auto=sum(p["en_auto_si_se_corta_con_agua"] >= 50 for _, p in crit), con_agua_a_pie=corredores("a_pie_si_se_corta_con_agua"), con_agua_en_auto=corredores("en_auto_si_se_corta_con_agua"), en_seco_a_pie=corredores("a_pie_si_se_corta_seco"), en_seco_en_auto=corredores("en_auto_si_se_corta_seco"), plan_a_pie_vulnerable=corredores("aisla_plan_pie_vulnerable"),
                                    lectura="«valor» = personas que se quedan sin camino a ningún candidato, en el modo que dice el nombre de la lista. Las listas hospital_* son de vehículo de emergencia", modelo_b_central_a_pie=corredores("aisla_b_central_pie"), hospital_en_seco=corredores("personas_sin_hospital_si_se_corta_seco", 5), hospital_obs_21nov=corredores("personas_sin_hospital_si_se_corta_obs_21nov", 5), hospital_plan=corredores("personas_sin_hospital_si_se_corta_plan", 5), desvio_plan_pie=corredores("km_persona_extra_plan_pie", 5), desvio_seco_pie=corredores("km_persona_extra_seco_pie", 5)),
               calles_libres=dict(km_unicos=r(sum(un.values()) / 1000), a=dict(km=km("a"), km_casco=km("a", lambda p: p["ambito"] == "casco"), km_prioridad_1=km("a", lambda p: p["prioridad"] == 1), km_prioridad_1_a_pie=km("a", lambda p: p["personas_que_aisla_a_pie"] >= 50), km_prioridad_1_solo_en_auto=km("a", lambda p: p["prioridad"] == 1 and p["personas_que_aisla_a_pie"] < 50), km_fuera_del_modelo=km("a", lambda p: p["fuera_del_modelo"]), km_que_tambien_son_cauce=km("a", lambda p: p["conflicto_con"]), km_solo_a_pie_y_con_agua=km("a", lambda p: p["uso"].startswith("solo")), km_que_siguen_abiertos_en_estres=km("a", lambda p: p["abierta_en_estres"]), calles_casco=calles("a"), calles_casco_prioridad_1=calles("a", lambda p: p["prioridad"] == 1)),
                                  b=dict(km=km("b"), km_fuera_del_modelo=km("b", lambda p: p["fuera_del_modelo"]), km_que_tambien_son_cauce=km("b", lambda p: p["conflicto_con"]), km_solo_con_agua=km("b", lambda p: p["uso"].startswith("solo")), km_casco=km("b", lambda p: p["ambito"] == "casco"), km_que_siguen_abiertos_en_estres=km("b", lambda p: p["abierta_en_estres"]), calles_casco=calles("b")), c=dict(km=km("c"), km_observado=km("c", lambda p: p["prioridad"] == 1), km_gad=km("c", lambda p: p["prioridad"] == 2), km_solo_modelo=km("c", lambda p: p["prioridad"] == 3), calles_observadas=calles("c", lambda p: p["prioridad"] == 1), calles_solo_modelo=calles("c", lambda p: p["prioridad"] == 3)),
                                  km_con_ancho_supuesto=r(sum({p["id_tramo"]: p["longitud_m"] for _, p in LIB if p["medir_ancho"]}.values()) / 1000)),
               botes=dict(lectura="La rampa del Parque queda aislada en b_central, 21-nov, plan y estrés: desde ella no se llega a ningún punto de botadura. En estrés, las otras tres bases solo llegan a uno de los tres (ver bases_por_escenario). Los puntos de botadura salen del escenario plan", bases_por_escenario=bas_e, nodos_alcanzables_en_plan_desde_cada_base=alc, zonas=[p for _, p in bz], puntos=[p | {"centro": [round(v, 5) for v in geo(g).coords[0]]} for g, p in botes], historico="31-oct: un camión del Parque llevó un zodiac del muelle a una tienda junto a la escuela Loma Linda (llegó entre 01:15 y 01:20). Crónica de Bitácora Ambiental con testigos; sin coordenada"),
               modos=dict({m: MODO_TXT[m] for m in MODOS}, umbrales={m: dict(calado_m=UMB[m][0], hv_m2s=UMB[m][1], v_ms=UMB[m][2]) for m in MODOS}, fuentes="a pie: WRL TR 2014/07, tabla 4-1. La nota 2 de esa tabla pide que bebés y personas mayores eviten el agua en cualquier condición; no da un calado, y los 0,15 m son un supuesto propio. Emergencia: 0,6 m, de Kramer et al. (2016) citado en Pregnolato et al. (2017); no se pudo leer el original, que podría referirse a carga total: ver esa variante en sensibilidad.csv"),
               infiltracion=dict(lectura="Personas sin camino a un candidato usando solo el calado, porque estas corridas no guardan velocidad. Comparar entre sí, no con escenarios. F10 a F35: pérdida por infiltración, de menor a mayor. Su malla está corrida unos 10 m respecto a la de b_central, y cada una se lee con la suya", personas_sin_refugio=inf), reportes_sin_ubicar=SIN_UBICAR,
               limites=["«Sin refugio» quiere decir sin camino a un candidato. Incluye a quien podría subir a un piso alto: no se evaluó", "«Con refugio» no garantiza plaza ni que el sitio sea apto", "Personas en calle cortada y personas encerradas son cosas distintas y se dan por separado; la alternativa del extremo seco muestra cuánto baja la primera", "El modelo es el 30-oct reconstruido: no tiene periodo de retorno", "Los calados máximos de cada calle no ocurren a la vez", "No se modelan turistas, noche ni lluvia; las personas vulnerables, solo con un calado menor", "Fuera del modelo no hay estimación de agua, y eso no significa seco"],
               robustez_a_pie=rob, pares_unidos=pares, verificacion=dict(Counter(f"P{p['prioridad']} {p['tema']}" for _, p in verif)))
    (SAL.parent / "resumen_rutas.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=lambda x: x.item() if hasattr(x, "item") else str(x)))
    print(json.dumps({k: res[k] for k in ("robustez_a_pie", "verificacion")}, ensure_ascii=False)); [print(p.name, round(p.stat().st_size / 1e6, 2), "MB") for p in sorted(SAL.iterdir())]


if __name__ == "__main__": main()
