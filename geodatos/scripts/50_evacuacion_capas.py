# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Capas finales del estudio de refugios y rutas de evacuación ante inundaciones en Santa Cruz.

Lee lo que dejan 46_evacuacion_base.py y 47_evacuacion_rutas.py y escribe en estudios/santa-cruz-evacuacion/capas/ capas ligeras,
con nombres claros y sin horas ni minutos del modelo (solo vale el orden). No recalcula resultados: reconstruye los cierres con las
mismas reglas del 47 y comprueba que los kilómetros cerrados coinciden con resumen_rutas.json; si no, se detiene.
Lo único nuevo es la «ruta tipo» de cada barrio (de su vivienda central al candidato más cercano), que se traza con la red del 47.

Uso (desde geodatos/): .venv/bin/python -I scripts/50_evacuacion_capas.py
"""
import importlib.util, json, math, pathlib, re, sys
from collections import Counter, defaultdict
import numpy as np, shapely
from shapely.geometry import Point, shape, mapping
from shapely.ops import unary_union
from shapely.strtree import STRtree

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
_s = importlib.util.spec_from_file_location("rutas47", ROOT / "scripts/47_evacuacion_rutas.py"); R47 = importlib.util.module_from_spec(_s); _s.loader.exec_module(R47)
B46 = R47.B46; utm, geo = B46.utm, B46.geo
EST = ROOT / "estudios/santa-cruz-evacuacion"; DAT = EST / "datos"; RUT = DAT / "rutas"; SAL = EST / "capas"

AVISO = "Estimación técnica propia de SOS Galápagos (USFQ), no dato oficial. Los refugios los habilita el COE."
LICENCIA = "ODbL 1.0 (deriva de OpenStreetMap)"
ESCENARIOS = {"b_central": "Modelo 2D del 30-oct, caso central", "b_alto": "Modelo 2D del 30-oct, caso alto",
              "obs_21nov": "Cierres observados el 21-nov (envolvente de horas distintas)",
              "plan": "Planificación: modelo central más todo lo observado (envolvente de eventos distintos)",
              "estres": "Estrés: modelo alto más lo observado y lo posible"}
NO_CONFIRMADO = getattr(R47, "NO_CONFIRMADO", {"RF-02"})          # coliseo: el modelo lo inunda y hay antecedentes; no se manda a nadie allí
SEDE_DUDOSA = getattr(R47, "AGUA_SEDE_POR_CONFIRMAR", {"RF-10": "", "RF-11": ""})   # agua en «el Colegio San Francisco», sin saber en cuál sede
DEPENDE_ESTADIO = ("RF-26", "RF-36")     # resumen_rutas.json, refugios.lectura_del_conjunto_minimo
# Regla única: todo sitio que el modelo inunda lleva «no usar hasta comprobar», también el que funcionó en 2026
AVISO_SITIO = "Es el sitio que el estudio propone comprobar en la zona, no un refugio abierto. No sabemos cuántas personas caben ni si tiene llaves. Confirme con el COE antes de salir."
AVISO_CAZARES = "Colegio Cazares: refugio oficial en 2026, pero el modelo lo inunda y el 21-nov sus accesos tuvieron agua. Vaya solo si el COE confirma que está abierto y que se puede llegar. Otro destino: por confirmar con el COE."
AVISO_AGUA = "Si ya hay agua en la calle, no la cruce. Llame al 911 y siga al COE. Este estudio no evaluó si es seguro quedarse en un piso alto."
OBJECION = {   # lo que hay que saber de cada sitio y no sale de los datos de agua; fuentes: SitRep 05 y 08 de la SNGR, hechos_historicos.json (h011)
    "RF-01": "Funcionó en 2026, pero el modelo lo inunda y el 21-nov se avisó de agua en las vías para llegar",
    "RF-03": "Se puede llegar, pero queda aislada con la calle cortada: necesita agua, comida y atención médica propias",
    "RF-05": "Confirmar techo, paredes y ubicación exacta",
    "RF-07": "Dos sedes llevan ese nombre: confirmar cuál se abrió en 2026. La que está junto al hospital queda en zona de tsunami",
    "RF-16": "El parte de la SNGR del 2-dic cita desbordes en este sector el 21-nov. Comprobar si llegaron al colegio o a su acceso",
    "RF-17": "Tuvo agua acumulada en abril de 2023",
    "RF-26": "Es un techo sin paredes. Solo hace falta si se confirma que el paso del estadio se corta",
    "RF-36": "Solo hace falta si se confirma que el paso del estadio se corta"}
AVISO_BOTE_B = "Ignacio Hernández estuvo cerrada el 21-nov y el parte del 2-dic la incluye en la zona del hundimiento. El punto B no debe usarse hasta comprobar el tramo"
MODO = {"pie": "a pie", "liviano": "en auto", "emergencia": "vehículo de emergencia"}
CLASE = {"a_ultima_salida_o_corredor": "a", "b_acceso_de_botes": "b", "c_calle_cauce": "c"}
CLASE_TXT = {"a": "Última salida o corredor a un candidato", "b": "Acceso de botes con remolque", "c": "Calle por donde baja el agua"}


def leer(p): return json.loads(pathlib.Path(p).read_text())
def entidades(nombre): return [(utm(shape(f["geometry"])), f["properties"]) for f in leer(RUT / f"{nombre}.geojson")["features"]]
TILDES = {"El Eden": "El Edén", "Las Orquideas": "Las Orquídeas", "La Union": "La Unión", "Tuneles": "Túneles", "Tomas de": "Tomás de", "Ecologico": "Ecológico", "Bella Vista": "Bellavista rural"}
def barrio(b):
    """Nombre del barrio para leer: sin mayúsculas sostenidas y con las tildes que la capa del CGREG no trae."""
    if b is None: return None
    t = " ".join(w if w in ("de", "del") else w.capitalize() for w in b.replace("PELIKAN", "PELICAN").lower().split()).replace("(bellavista)", "(Bellavista)").replace("(puerto", "(Puerto").replace("(santa", "(Santa")
    for a, c in TILDES.items(): t = t.replace(a, c)
    return t.replace("Bellavista rural (fuera de Barrios)", "Bellavista, fuera de barrios").replace(" (fuera de Barrios)", ", fuera de barrios")


def limpio(t): return t.replace("Wordon Wolf", "Gordon Wolf")      # errata de la base

def lugar(t):
    """«CALLE (BARRIO)» o listas «BARRIO (n); …»: pasa a texto legible solo lo que va en mayúsculas."""
    return re.sub(r"[A-ZÁÉÍÓÚÑ]{2,}(?: [A-ZÁÉÍÓÚÑ0-9]{1,})*(?: \((?:Bellavista|Puerto Ayora|Santa Rosa)\))?", lambda m: barrio(m.group(0)), t).replace("Bella Vista (fuera de barrios)", "Bellavista, fuera de barrios")


def refugio_rol(p, minimo):
    if p["agua_observada"] == "si": return "no_proponer"
    if p["id"] in SEDE_DUDOSA: return "agua_reportada_sede_por_confirmar"
    if p["id"] in NO_CONFIRMADO or p["agua_modelada"] == "si": return "no_usar_hasta_comprobar"
    if p["techado"] == "no": return "solo_punto_de_encuentro"
    if p["id"] in minimo: return "uno_por_zona"
    return "otro_candidato"


def evidencia_refugio(p):
    """Texto con lo observado y lo modelado juntos: la etiqueta «sin_agua_en_los_datos» del 47 esconde calados de hasta 0,3 m."""
    o = {"si": "agua observada en el sitio", "posible": "agua posible cerca", "entorno": "agua observada alrededor", "sin_reporte": "sin reporte de agua"}[p["agua_observada"]]
    h, a = p["calado_b_central_en_huella_m"], p["calado_b_alto_alrededor_m"]
    if p["agua_modelada"] == "sin_modelo": return f"{o}; sin modelo: no se sabe"
    c = lambda x: f"{x:.2f}".replace(".", ",")
    return f"{o}; el modelo da {c(h or 0)} m en la huella (caso central) y {c(a or 0)} m alrededor (caso alto)"


LIBRES = ("motivo", "por_que", "comprobar", "comprobar_en_campo", "uso_en_2026", "evidencia_de_agua", "certeza", "lectura", "lugar", "nombre")
ESC_TXT = {"b_central": "el caso central", "b_alto": "el caso alto", "b_bajo": "el caso bajo", "obs_21nov_posible": "lo observado o posible el 21-nov", "obs_21nov": "lo observado el 21-nov", "plan": "planificación", "estres": "estrés"}


def humano(t):
    """Quita de los textos libres los nombres internos: escenarios, etiquetas con guion bajo y decimales con punto."""
    t = limpio(t).replace("refugio propuesto", "candidato propuesto"); t = re.sub(r"\b(en )?modelo b_central\b", "modelo, caso central", t)
    t = re.sub(r"\bescenario (plan|estres)\b", lambda m: "escenario de " + ESC_TXT[m.group(1)], t)
    for k in ("b_central", "b_alto", "b_bajo", "obs_21nov_posible", "obs_21nov"): t = re.sub(rf"(?<![a-z0-9]){k}(?![a-z0-9_])(#\d+)?", ESC_TXT[k], t)
    t = re.sub(r"\bplan#\d+", "planificación", t); t = re.sub(r"(?<=\d)\.(?=\d{1,2}(?!\d))", ",", t)
    return re.sub(r"(?<=[a-záéíóúñ])_(?=[a-záéíóúñ])", " ", t)


def escribir(nombre, filas, descripcion, licencia=LICENCIA, dec=5):
    def corto(c): return [corto(x) for x in c] if isinstance(c[0], (list, tuple)) else [round(c[0], dec), round(c[1], dec)]
    fe = []
    for g, p in filas:
        p = {k: humano(v) if k in LIBRES and isinstance(v, str) else v for k, v in p.items()}
        m = mapping(geo(g)); fe.append({"type": "Feature", "properties": p, "geometry": {"type": m["type"], "coordinates": corto(m["coordinates"])}})
    fc = {"type": "FeatureCollection", "name": nombre, "metadata": {"descripcion": descripcion, "aviso": AVISO, "licencia": licencia, "generado_por": "geodatos/scripts/50_evacuacion_capas.py"}, "features": fe}
    f = SAL / f"{nombre}.geojson"; f.write_text(json.dumps(fc, ensure_ascii=False, separators=(",", ":"))); print(f"{f.name:32s} {len(fe):5d} entidades  {f.stat().st_size / 1e3:7.0f} kB", flush=True)


class Estado:
    """Red, viviendas, refugios y cierres por escenario, con las reglas del 47."""

    def __init__(s):
        s.res = leer(DAT / "resumen_rutas.json"); T, V, R = R47.cargar(); s.T, s.V, s.R = T, V, R; s.red = R47.Red(T, V, R); red = s.red
        H = lambda k: np.array([t["h"][k] for t in T], object)
        s.o21, s.o30, s.o2 = H("obs_21nov"), H("obs_30oct"), H("obs_2nov"); s.fuera = H("m_dominio") != "dentro"
        s.barrios = [(g, p) for g, p in B46.leer("capas/final/barrios.geojson")]; tb = STRtree([g for g, _ in s.barrios]); s.tbar = np.array([None] * red.nT, object)
        for i, j in zip(*tb.query(np.array([t["g"].interpolate(.5, True) for t in T]), predicate="within")): s.tbar[i] = s.barrios[j][1]["nombre"]
        # cierres que cuentan los reportes: misma construcción del 47
        usable = np.array([t["apto_pie"] == "si" or t["apto_vehiculo"] != "no" for t in T]); U = lambda lo, la: Point(B46._a.transform(lo, la)); s.U = U
        s.REL = {k: np.array([g.distance(U(lo, la)) <= d for g in red.gs]) & usable for k, (lo, la, d) in R47.CORTES_RELATO.items()}
        pe = U(*R47.CORTES_RELATO["Estadio de Bellavista"][:2]); s.dren = min((g for g, _ in B46.leer("datos/usfq_geografia/drenaje_santa_cruz.geojson")), key=lambda g: g.distance(pe))
        s.REL["Estadio de Bellavista"] |= np.array([g.crosses(s.dren) and g.distance(pe) <= R47.ENCANADA_ESTADIO_M for g in red.gs]) & usable
        s.bosque = unary_union([g for g, p in s.barrios if p["nombre"] == R47.BARRIO_AISLADO]); s.REL["El Bosque"] = np.array([g.crosses(s.bosque) for g in red.gs]) & usable
        s.relato = np.logical_or.reduce(list(s.REL.values())); siv = (s.o30 == "si") | (s.o2 == "si")
        s.agua = (s.o21 == "si") | siv; s.obs = s.agua | s.relato; s.obs21 = (s.o21 == "si") | s.relato
        s.pos = ~s.obs & ((s.o21 == "posible") | (s.o30 == "posible") | (s.o2 == "posible"))
        s.mod = {e: np.array([t["h"][f"m_{e}_corte_pie"] == 1 for t in T]) for e in ("b_central", "b_alto")}
        s.plan = s.mod["b_central"] | s.obs
        for e, c in (("obs_21nov", s.obs21), ("b_central", s.mod["b_central"]), ("plan", s.plan)):
            km = red.w[red.apto["pie"] & c].sum() / 1000; ref = s.res["km_cerrados"][f"{e}, pie"]
            assert abs(km - ref) <= .06, f"{e}: {km:.2f} km cerrados aquí, {ref} en resumen_rutas.json"
            print(f"cierres {e}, a pie: {km:.2f} km (resumen: {ref})")

    def destinos(s, viv):
        """Destino = el sitio propuesto más cercano (uno por zona), no el candidato más cercano: así nadie sale mandado a un sitio que el estudio objeta o no propone.
        Llegan las mismas personas que contando todos los candidatos. Sin agua no hacen falta los dos sitios que dependen del cierre del estadio, y a la Casa de los Mormones,
        que queda aislada, solo van los barrios donde al menos una de cada diez personas queda, en planificación, dentro de su misma zona."""
        red = s.red; idr = [q["id"] for q in s.R]; pob = red.pob; s.flujo = {}; mi = s.res["refugios"]["conjunto_minimo"]; caz = idr.index("RF-01"); suyos = np.ones(red.nV, bool)
        for e, cer in (("plan", s.plan), ("obs_21nov", s.obs21), ("seco", np.zeros(red.nT, bool))):
            us = [idr.index(i) for i in mi if e != "seco" or i not in DEPENDE_ESTADIO]; S = red.resolver("pie", cer, us); d, nod = red.viviendas("pie", S); mo = [idr[i] for i in us].index("RF-03")
            if e == "seco": d = d.copy(); d[mo, ~suyos] = np.inf
            mn = d.min(0); k1 = d.argmin(0); ok = np.isfinite(mn); f = np.zeros(red.nT); fu = np.zeros(red.nV, bool)
            for k in np.unique(k1[ok]):
                vs = np.flatnonzero(ok & (k1 == k)); c = np.zeros(red.nN); np.add.at(c, nod[k, vs], pob[vs]); D, P = S["D"][k], S["P"][k]; o = np.argsort(D[:red.nN]); o = o[np.isfinite(D[o])]; sm = np.zeros(red.nN, bool)
                for n in o:
                    if 0 <= P[n] < red.nN: sm[n] = sm[P[n]] or s.fuera[S["tr"][P[n], n]]
                fu[vs] = sm[nod[k, vs]]
                for n in o[::-1]:
                    q = P[n]
                    if 0 <= q < red.nN and c[n]: f[S["tr"][q, n]] += c[n]; c[q] += c[n]
                np.add.at(f, red.vt["pie"][vs], pob[vs] * .5)
            s.flujo[e] = f; llegan = int(round(pob[ok].sum())); ref = s.res["escenarios"][f"{e}, pie"]["personas_sin_refugio"]; assert abs(pob.sum() - llegan - ref) <= 1, f"{e}: llegan {llegan}, y el resumen deja a {ref} sin camino"
            if e == "plan": bv = np.array([p["barrio"] or "" for p in viv]); bm = {b for b in set(bv) - {""} if pob[(bv == b) & ok & (k1 == mo)].sum() >= .1 * pob[bv == b].sum()}; suyos = np.array([p["barrio"] in bm for p in viv]); s.barrios_mormones = sorted(barrio(b) for b in bm); s.ruta_sin_modelo = int(round(pob[ok & fu].sum()))
            for v, p in enumerate(viv): p[f"{e}_pie_refugio"] = idr[us[k1[v]]] if ok[v] else None; p[f"{e}_pie_m"] = float(mn[v]) if ok[v] else None
        # dónde es el Cazares el sitio más cercano, o el segundo: ahí la gente irá por costumbre y hay que advertirlo
        otros = [i for i, q in enumerate(s.R) if q["techado"] == "si" and q["posicion"] != "dudosa" and q["expuesto_observado"] != "si" and q["expuesto_modelado"] != "si" and q["id"] not in SEDE_DUDOSA]
        d = red.viviendas("pie", red.resolver("pie", np.zeros(red.nT, bool), [caz] + otros))[0]; cerca = np.isfinite(d[0]) & ((d[1:] < d[0]).sum(0) <= 1)
        for v, p in enumerate(viv): p["cazares_cerca"] = bool(cerca[v])

    def origen(s, i):
        return "agua observada en la calle" if s.agua[i] else "cierre según reportes, calle sin precisar" if s.relato[i] else "solo el modelo" if s.mod["b_central"][i] else None


def rutas_tipo(s, viv):
    """Ruta de la vivienda central de cada barrio al sitio propuesto más frecuente, antes del agua (seco) y con agua (plan). Sin minutos si sirve a menos de la mitad del barrio."""
    red = s.red; idr = [q["id"] for q in s.R]; nom = {q["id"]: limpio(q["nombre"]) for q in s.R}; por = defaultdict(list); cero = np.zeros(red.nT, bool); out = []
    for v, p in enumerate(viv): por[p["barrio"]].append(v)
    for e, cer in (("seco", cero), ("plan", s.plan)):
        us = sorted({idr.index(p[f"{e}_pie_refugio"]) for p in viv if p[f"{e}_pie_refugio"]}); S = red.resolver("pie", cer, us); d, nod = red.viviendas("pie", S)
        for b, vs in sorted((k, x) for k, x in por.items() if k):
            c = Counter()
            for v in vs:
                if viv[v][f"{e}_pie_refugio"]: c[viv[v][f"{e}_pie_refugio"]] += viv[v]["personas"]
            if not c: continue
            r_, w = c.most_common(1)[0]; k = us.index(idr.index(r_)); vs2 = [v for v in vs if viv[v][f"{e}_pie_refugio"] == r_]
            pt = np.array([(s.V[v]["g"].x, s.V[v]["g"].y) for v in vs2]); pe = np.array([viv[v]["personas"] for v in vs2]); m = np.average(pt, axis=0, weights=pe); v0 = vs2[int(np.hypot(*(pt - m).T).argmin())]
            n = nod[k, v0]; ix = []
            while S["P"][k][n] >= 0 and S["P"][k][n] < red.nN: a = S["P"][k][n]; ix.append(S["tr"][a, n]); n = a
            cal = []
            for i in ix:
                q = s.T[i]["nombre"] or ("sendero sin nombre" if s.T[i]["tipo"] in ("path", "track", "footway") else "calle sin nombre")
                if cal and cal[-1][0] == q: cal[-1][1] += red.w[i]
                else: cal.append([q, red.w[i]])
            L = [x for x in cal if x[1] >= 25] or cal; L2 = []
            for x in L:
                if not L2 or L2[-1] != x[0]: L2.append(x[0])
            gs = [red.gs[i] for i in ix]; pts = []                       # línea continua, de la vivienda al refugio
            n = nod[k, v0]
            for i in ix:
                co = list(red.gs[i].coords); co = co if red.eu[i] == n else co[::-1]; pts += co if not pts else co[1:]; n = red.ev[i] if red.eu[i] == n else red.eu[i]
            if len(pts) < 2: v_ = s.V[v0]["g"]; r2 = s.R[idr.index(r_)]["g"]; pts = [(v_.x, v_.y), (r2.x, r2.y)]; L2 = L2 or ["en la misma calle"]      # vive en la calle del candidato
            ac = sum(red.w[i] for i in ix if s.plan[i]); tot = sum(red.w[i] for i in ix); dm = float(d[k, v0]); tp = sum(viv[v]["personas"] for v in vs)
            out.append((shapely.LineString(pts).simplify(1), dict(barrio=barrio(b), momento="antes_del_agua" if e == "seco" else "con_agua_plan", sitio_propuesto=r_, sitio_nombre=nom[r_], personas_del_barrio=int(round(tp)), personas_con_este_sitio=int(round(w)),
                        distancia_m=int(round(dm, -1)), minutos_a_pie=int(math.ceil(dm / R47.V_GRUPO / 60)) if w >= tp / 2 else None, calles=" → ".join(L2[:8]), metros_que_se_cortan_en_plan=int(ac), pct_que_se_corta_en_plan=int(round(100 * ac / tot)) if tot else 0)))
    return out


def main():
    SAL.mkdir(exist_ok=True); s = Estado(); red = s.red; viv = [p for _, p in entidades("viviendas_rutas")]; minimo = set(s.res["refugios"]["conjunto_minimo"])
    s.destinos(viv); nombre = {q["id"]: limpio(q["nombre"]) for q in s.R}; casco = lambda b: barrio(b) or "Fuera de barrios"

    # 1. refugios
    f = []
    for g, p in entidades("refugios_evaluados"):
        f.append((g, dict(id=p["id"], nombre=limpio(p["nombre"]), barrio=barrio(p["barrio"]), papel=refugio_rol(p, minimo), objecion=OBJECION.get(p["id"]), mismo_edificio_que=R47.MISMO_EDIFICIO.get(p["id"]), evidencia_de_agua=evidencia_refugio(p), lo_inunda_el_modelo={"si": "si", "solo_b_alto": "solo en el caso alto", "entorno": "alrededor", "no": "no", "sin_modelo": "sin modelo"}[p["agua_modelada"]],
                          techado=p["techado"], capacidad_segun_registro=p["capacidad_verificada"], uso_en_2026=p["uso_en_2026"], en_zona_de_tsunami=p["zona_tsunami"], escenarios_con_acceso=p["escenarios_con_acceso_a_200_personas"],
                          personas_que_lo_tienen_mas_cerca_en_plan=p.get("plan_es_el_mas_cercano_para"), comprobar_en_campo=p["comprobar_en_campo"], fuentes=p["fuentes"])))
    RF = f; escribir("refugios_evaluados", f, "44 sitios evaluados como posible refugio. Ninguno queda declarado apto: el campo «papel» dice qué propone el estudio y «comprobar_en_campo», qué falta.")

    # 2. islas a pie
    f = []
    for g, p in entidades("islas"):
        if p["modo"] != "pie" or p["escenario"] not in ESCENARIOS: continue
        f.append((g.simplify(6), dict(escenario=p["escenario"], escenario_texto=ESCENARIOS[p["escenario"]], isla=p["isla"], personas=p["personas"], viviendas=p["viviendas"], barrios_y_personas=lugar(p["barrios"]), con_candidato="no" if not p["refugios"] and not p["refugios_que_solo_inunda_el_modelo"] else "si" if set((p["refugios"] or "").split()) - set(NO_CONFIRMADO) else "sin refugio confirmado: solo hay uno que el modelo inunda",
                                      candidatos=p["refugios"], candidatos_que_el_modelo_inunda=p["refugios_que_solo_inunda_el_modelo"], calles_que_la_separan=lugar(p["barreras"]) if p["barreras"] else None, pct_de_vias_sin_modelo=p["pct_km_sin_modelo"])))
    escribir("islas_accesibilidad", f, "Zonas que quedan unidas a pie entre sí y separadas del resto cuando se cierran las calles, por escenario. Solo las de 30 personas o más. El borde es un margen alrededor de las calles abiertas, no un límite exacto.")

    # 3. zonas sin candidato
    f = [(g.simplify(5), dict(escenario=p["escenario"], escenario_texto=ESCENARIOS[p["escenario"]], personas=p["personas"], viviendas=p["viviendas"], barrios_y_personas=lugar(p["barrios"]), edificios_grandes_para_ir_a_mirar=p["edificios_de_250_m2_o_mas_sin_agua_en_los_datos"])) for g, p in entidades("zonas_sin_refugio")]
    escribir("zonas_sin_refugio", f, "Islas a pie de 30 personas o más donde no hay ningún candidato, ni contando los que el modelo inunda. Ahí hace falta buscar un sitio nuevo o salir antes. El número de edificios es una lista para ir a mirar, no una propuesta.")

    # 4. rutas, sumadas por cuadra
    via = {t["id"]: t["id_via"] for t in s.T}; ix = {t["id"]: i for i, t in enumerate(s.T)}; gr = defaultdict(list); fp = s.flujo["plan"]
    for i in np.flatnonzero(np.maximum.reduce([fp, s.flujo["seco"], s.flujo["obs_21nov"]]) >= 5):
        t = s.T[i]; gr[t["id_via"], s.origen(i) if s.plan[i] else "", bool(s.fuera[i])].append((red.gs[i], dict(calle=t["nombre"], barrio=s.tbar[i], seco=s.flujo["seco"][i], plan=fp[i], obs=s.flujo["obs_21nov"][i])))
    f = []
    for (v, o, fu), z in gr.items():
        m = lambda k: int(round(max(p[k] for _, p in z))); f.append((shapely.line_merge(shapely.union_all([g for g, _ in z])).simplify(1.5), dict(calle=z[0][1]["calle"] or "(sin nombre)", barrio=casco(z[0][1]["barrio"]), personas_antes_del_agua=m("seco"), personas_plan=m("plan"), personas_obs_21nov=m("obs"),
                                                              se_corta_en_plan="si" if o else "no", por_que_se_corta=o or None, modelo="sin modelo: no se sabe" if fu else "dentro del modelo")))
    escribir("rutas_a_refugio", f, "Caminos a pie al sitio propuesto más cercano, sumados por cuadra: cuántas personas pasarían antes del agua y cuántas tendrían ese camino abierto en cada escenario. No es una indicación de caminar con agua. Es el camino más corto en la red, no una ruta señalizada ni probada.")

    # 5. rutas tipo por barrio
    escribir("rutas_tipo_por_barrio", rutas_tipo(s, viv), "Un ejemplo por barrio: de su vivienda central al sitio propuesto que más gente del barrio tiene cerca, antes del agua y el que sigue conectado en planificación. Ningún sitio es un refugio abierto, y con agua en la calle no hay que cruzarla. Sin minutos cuando el ejemplo sirve a menos de la mitad del barrio. Tiempo a 0,75 m/s, paso de un grupo con niños o adultos mayores.")

    # 6. acceso por manzana (sin datos de viviendas sueltas)
    man = [(g, p) for g, p in B46.leer("capas/final/manzanas_inec.geojson")]; t = STRtree([g for g, _ in man]); pt = np.array([v["g"] for v in s.V]); j, d = t.query_nearest(pt, return_distance=True, all_matches=False); m_ = defaultdict(list)
    for v, k in zip(j[0], j[1]):
        if man[k][0].distance(pt[v]) <= 100: m_[k].append(v)
    f = []; den = 0
    for k, vs in m_.items():
        w = np.array([viv[v]["personas"] for v in vs]); tot = w.sum(); den += tot; pc = lambda c: int(round(100 * w[np.array(c)].sum() / tot)); mas = lambda c: (lambda q: q.most_common(1)[0][0] if q else None)(Counter({x: sum(viv[v]["personas"] for v in vs if viv[v][c] == x) for x in {viv[v][c] for v in vs} if x}))
        est = {x: pc([viv[v]["plan_pie_estado"] == x for v in vs]) for x in ("con_refugio", "calle_cortada", "encerrada")}; ce = {x: pc([viv[v]["certeza_pie"] == x for v in vs]) for x in ("sin_refugio_en_todas_las_pruebas", "con_refugio_en_todas_las_pruebas")}
        lec = "con candidato alcanzable en plan" if est["con_refugio"] >= 50 else "su propia calle se corta: hay que salir antes" if est["calle_cortada"] >= est["encerrada"] else "queda aislada sin candidato: hace falta un sitio nuevo"
        a, pl = mas("seco_pie_refugio"), mas("plan_pie_refugio"); cz = pc([viv[v]["cazares_cerca"] for v in vs]) >= 50
        f.append((man[k][0].simplify(1), dict(barrio=casco(mas("barrio")), personas=int(round(tot)), en_plan=lec, pct_con_candidato_en_plan=est["con_refugio"], pct_calle_cortada_en_plan=est["calle_cortada"], pct_aislada_en_plan=est["encerrada"], sitio_propuesto_antes_del_agua=f"{a} {nombre[a]}" if a else None, aviso=(AVISO_SITIO + (f" {OBJECION[a]}." if a in OBJECION else "")) if a else None, aviso_cazares=AVISO_CAZARES if cz else None,
                                              sitio_conectado_en_plan=f"{pl} {nombre[pl]}" if pl and est["con_refugio"] >= 50 else None, si_ya_hay_agua=AVISO_AGUA, certeza="sin candidato en todas las pruebas" if ce["sin_refugio_en_todas_las_pruebas"] >= 50 else "con candidato en todas las pruebas" if ce["con_refugio_en_todas_las_pruebas"] >= 50 else "depende del escenario")))
    MZ = f; escribir("acceso_por_manzana", f, "Por manzana: el sitio propuesto para la zona antes del agua, y si en el escenario de planificación queda algún camino. «sitio_conectado_en_plan» describe el cálculo, no manda a caminar con agua. Leer siempre los avisos. Las viviendas a más de 100 m de una manzana del INEC (zona rural) no están.", "Manzanas: INEC (información pública). Resultado: ODbL 1.0")

    # 7. tramos críticos y corredor
    f = []; av = np.array([(t["nombre"] or "") == "Avenida Padre Julio Herrera" and b is None for t, b in zip(s.T, s.tbar)]) & red.apto["emergencia"]; hs = s.res["tramos_criticos"]["hospital_en_seco"][0]
    assert hs["calle"] == "Avenida Padre Julio Herrera", "cambió el primer tramo hacia el hospital: revisar el corredor"
    cb = s.U(*R47.CORTES_RELATO["Curva Brava"][:2]); eje = av | (s.REL["Curva Brava"] & np.array([(t["nombre"] or "") == "Avenida Padre Julio Herrera" for t in s.T]))
    f.append((shapely.line_merge(shapely.union_all(red.gs[eje])).simplify(1.5), dict(grupo="corredor Curva Brava–Av. Padre Julio Herrera", calle="Avenida Padre Julio Herrera", barrio="Entre Puerto Ayora y Bellavista", personas_sin_conexion_con_el_hospital=hs["valor"], modo="vehículo de emergencia hacia el hospital, sin lluvia", ya_cortada_en_plan="si",
                                                             lectura="Enlace principal entre Puerto Ayora y Bellavista. Curva Brava estuvo cerrada el 21-nov: por eso no encabeza la lista de «lo que pasaría si se corta», porque en los escenarios ya está cortada.")))
    cri = []
    for g, p in entidades("tramos_criticos"):
        q = {m: max((("plan", p[f"aisla_plan_{m}"]), ("obs_21nov", p[f"aisla_obs_21nov_{m}"])), key=lambda x: x[1]) for m in ("pie", "liviano")}
        if max(q["pie"][1], q["liviano"][1]) >= 50: cri.append((g, p, q))
    og = {m: {p["id_cuadra"]: n for n, (_, p, q) in enumerate(sorted((c for c in cri if c[2][m][1] >= 50), key=lambda c: -c[2][m][1]), 1)} for m in ("pie", "liviano")}
    for g, p, q in cri:
        i = p["id_cuadra"]; f.append((g.simplify(1.5), dict(grupo="última salida", calle=p["calle"], barrio=casco(p["barrio"]), id_cuadra=i, personas_a_pie=q["pie"][1], escenario_a_pie=q["pie"][0] if q["pie"][1] else None, orden_a_pie=og["pie"].get(i), personas_en_auto=q["liviano"][1], escenario_en_auto=q["liviano"][0] if q["liviano"][1] else None, orden_en_auto=og["liviano"].get(i),
                                       lectura=f"si además se corta, quedan sin candidato alcanzable {q['pie'][1]} personas más a pie y {q['liviano'][1]} más en auto", ya_cortada_en_plan="si" if p["se_corta_en_plan"] else "no", evidencia_de_agua=p["evidencia_de_agua"], ancho="supuesto: medir" if p["ancho_supuesto"] else "medido o en OSM")))
    TC = f; escribir("tramos_criticos", f, "Cuadras que, si se cortan además de lo ya cortado, dejan a 50 personas o más sin candidato alcanzable. Fíjate en el modo: a pie y en auto no son lo mismo. La primera entidad es el corredor a Bellavista, ya cortado en los escenarios.")

    # 8. calles libres
    gr = defaultdict(list); lib = entidades("calles_libres"); cl = defaultdict(set); [cl[p["id_tramo"]].add(CLASE[p["clase"]]) for _, p in lib]; cp = {p["id_cuadra"]: q for _, p, q in cri}; w = {t["id"]: t["longitud_m"] for t in s.T}
    def conflicto(t, c): return {"a": "además es calle-cauce", "b": "además es calle-cauce", "c": "además es " + " y ".join(x for k, x in (("a", "última salida o corredor"), ("b", "acceso de botes")) if k in cl[t])}[c] if "c" in cl[t] and cl[t] & {"a", "b"} else None
    for g, p in lib: c = CLASE[p["clase"]]; gr[c, via[p["id_tramo"]], p["prioridad"], p["medir_ancho"], p["certeza"], bool(p["abierta_en_estres"]), conflicto(p["id_tramo"], c), p.get("uso"), p.get("modo_ultima_salida")].append((g, p))
    choque = {k: round(sum(w[t] for t, x in cl.items() if {k, "c"} <= x) / 1000, 2) for k in "ab"}
    f = []
    for (c, vv, pr, me, ce, es, cf, us, mo), z in gr.items():
        ve = [x for x, q in (("ancho supuesto", me), ("solo lo ve el modelo", ce.startswith("por verificar")), ("fuera del modelo", "fuera del modelo" in ce)) if q]; p = z[0][1]
        f.append((shapely.line_merge(shapely.union_all([g for g, _ in z])).simplify(1.5), dict(clase=c, clase_texto=CLASE_TXT[c], conflicto=cf, uso_con_agua=us if cf and c != "c" else None, ultima_salida={"pie": "a pie", "liviano": "en auto", "pie liviano": "a pie y en auto"}[mo] if mo else None, calle=p["calle"], barrio=casco(p["barrio"]), prioridad=pr, motivo=max((q["motivo"] for _, q in z), key=len), por_verificar="; ".join(ve) or None, estado="por verificar" if ve else "apoyada en datos", certeza=ce, abierta_en_estres="si" if es else "no", ancho_m=min(q["ancho_m"] for _, q in z), longitud_m=int(round(sum(q["longitud_m"] for _, q in z))))))
    CL = f; escribir("calles_libres", f, "Calles que conviene mantener sin estacionamiento, en tres clases que se cuentan por separado (un tramo puede estar en dos). La clase b se justifica por el ancho y el giro que pide un remolque.")

    # 9. botes
    escribir("botadura_botes", [(g, dict(id=p["id"], calle_seca=p["calle_seca"], calle_con_agua=p["calle_con_agua"], barrio=barrio(p["barrio"]), personas_mas_cercanas=p["personas_mas_cercanas"], advertencia=AVISO_BOTE_B if p["id"].endswith("B") else None, se_alcanza_en_estres="si" if p["id"] in s.res["botes"]["bases_por_escenario"]["estres"]["puntos_que_alcanza"]["MUELLE"] else "no", agua="observada" if p["agua_observada"] else "solo modelada", conexion_con_la_rampa_del_parque="cortada en plan" if p["dist_desde_png_m"] is None else f"{p['dist_desde_png_m']} m",
                                          distancia_desde_bomberos_m=p["dist_desde_bomberos_m"], distancia_desde_el_muelle_m=p["dist_desde_muelle_m"], comprobar_en_campo=p["comprobar_en_campo"])) for g, p in entidades("botadura_botes")], "Última esquina a la que llega un vehículo de emergencia en el escenario de planificación, junto a una calle con agua navegable. Con menos agua, el borde está más adentro. Sin prueba con remolque.")
    escribir("zonas_navegables", [(g.simplify(4), dict(zona=p["zona"], personas=p["personas"], viviendas=p["viviendas"], barrios_y_viviendas=lugar(p["barrios"]), criterio=f"{str(R47.BOTE_H).replace('.', ',')} m de agua o más en el caso central, o inundación observada el 21-nov")) for g, p in entidades("zonas_navegables")], "Zona donde podría flotar un bote inflable cargado. Es el máximo, no un momento.")
    escribir("indicios_rescate", [(g, dict(fecha=p["fecha"], medio=p["medio"], lugar=p["lugar"], confianza=p["confianza"], lectura=p["lectura"], fuente=p["fuente"])) for g, p in entidades("indicios_rescate")], "Zonas donde alguna fuente sitúa botes o kayaks en 2026. No son rutas: ninguna fuente dice por qué calles entraron.", "CC BY 4.0")

    # 10. cierres observados
    gr = defaultdict(list)
    for i in np.flatnonzero(s.agua | s.pos):
        for ev, o in (("2026-11-21", s.o21), ("2026-10-30", s.o30), ("2026-11-02", s.o2)):
            if o[i] != "sin_reporte": gr[ev, "observado" if o[i] == "si" else "posible", s.T[i]["id_via"]].append(i)
    f = [(shapely.line_merge(shapely.union_all(red.gs[z])).simplify(1.5), dict(fecha=ev, certeza=c, tipo="agua en la calle", lugar=s.T[z[0]]["nombre"] or "(sin nombre)", barrio=casco(s.tbar[z[0]]), longitud_m=int(red.w[z].sum()), profundidad_a_ojo_m=max((s.T[i]["h"]["obs_prof_max_a_ojo_m"] for i in z if s.T[i]["h"]["obs_prof_max_a_ojo_m"]), default=None), evidencias=" ".join(sorted({x for i in z for x in (s.T[i]["h"]["obs_evidencias"] or "").split()})) or None)) for (ev, c, _), z in gr.items()]
    RELTXT = {"Curva Brava": "Sin paso el 21-nov entre las 05:42 y las 11:02 según los chats; el ECU 911 da de 08:20 a 12:10", "Parque Artesanal": "Sin paso el 21-nov a las 07:48; no dice en qué calle", "Estadio de Bellavista": "El 21-nov a las 07:34 no había paso a la parte alta ni a Santa Rosa", "El Bosque": "Aislado entre dos encañadas el 21-nov, de 05:27 a 08:03", "Pelican Bay": "Calle cortada por la corriente el 21-nov a las 07:25; ubicación a nivel de barrio", "Cementerio": "Sin salida el 21-nov entre las 08:58 y las 09:38", "Salida de Miramar": "Salida del barrio colapsada el 21-nov a las 05:26"}
    for k, x in s.REL.items():
        z = s.bosque if k == "El Bosque" else s.U(*R47.CORTES_RELATO[k][:2]).buffer(R47.CORTES_RELATO[k][2], quad_segs=8)
        f.append((z.simplify(2), dict(fecha="2026-11-21", certeza="según reportes, calle sin precisar", tipo="zona sin paso", lugar=k, barrio=None, longitud_m=int(red.w[x].sum()), profundidad_a_ojo_m=None, evidencias=RELTXT.get(k, "Reportes del 21-nov"))))
    CI = f; escribir("cierres_observados", f, "Calles con agua observada o posible en octubre y noviembre de 2026, y zonas que los reportes dan por cerradas. Donde nadie reportó no se sabe: sin reporte no significa seco. Las horas son de los reportes, no del modelo.")

    # 11. dominio del modelo: fuera de él no se sabe
    M = B46.Modelo(); ok = np.isfinite(M.d["b_central_h"]); tr = ~M.inv; caj = []
    for fi in range(ok.shape[0]):
        x = np.flatnonzero(np.diff(np.r_[0, ok[fi].astype(int), 0]))
        for a, b in zip(x[::2], x[1::2]): (x0, y0), (x1, y1) = tr * (int(a), fi), tr * (int(b), fi + 1); caj.append(shapely.box(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
    dom = shapely.union_all(caj).buffer(45).buffer(-45).simplify(25); escribir("dominio_del_modelo", [(dom, dict(lectura="Dentro hay estimación de agua. Fuera no hay modelo: no significa seco.", superficie_km2=round(ok.sum() * abs(tr.a * tr.e) / 1e6, 1)))], "Hasta dónde llega el modelo 2D del 30-oct. Santa Rosa y casi toda la vía a Baltra quedan fuera.", "CC BY 4.0")

    # 12. verificación de campo, con el modo de cada última salida
    TEMA = {"cruce_decisivo": "Cruce que decide el resultado", "refugio": "Refugio", "ultima_salida": "Última salida", "botadura": "Botadura de botes", "observado_vs_modelo": "Hubo agua y el modelo no la ve", "refugio_nuevo": "Buscar sitio nuevo", "ancho_de_calle": "Medir ancho de calle"}; f = []
    for g, p in entidades("verificacion_campo"):
        q = p["por_que"]
        if p["tema"] == "ultima_salida": assert "a pie" in q, q          # el 47 ya da las dos cifras, a pie y en auto
        if p["tema"] == "refugio":
            rf = next(x for x in s.R if x["id"] == p["id_ref"]); q = q.replace("sin_agua_en_los_datos: comprobar en campo", "sin agua observada en el sitio").replace("el_modelo_lo_inunda", "el modelo lo inunda").replace("sin_techo", "sin techo").replace("fuera_del_modelo", "fuera del modelo")
        f.append((g, dict(prioridad=p["prioridad"], tema=TEMA.get(p["tema"], p["tema"].replace("_", " ")), lugar=limpio(p["lugar"]) if p["tema"] == "refugio" else lugar(p["lugar"]), comprobar=p["comprobar"], por_que=q.replace("hay antecedente de 1982-83", "hay un testimonio de inundación en el sector en 1983, con ubicación aproximada") if q else q, id_ref=p["id_ref"])))
    escribir("verificacion_campo", f, "Qué hay que ir a comprobar. Prioridad 1: cambia una conclusión del estudio.")
    # resumen de lo que añade este script, para que el informe lo lea de un archivo
    cl = lambda c, q=lambda p: True: round(sum(p["longitud_m"] for _, p in CL if p["clase"] == c and q(p)) / 1000, 1); mz = Counter()
    for _, p in MZ: mz[p["en_plan"]] += 1
    pf = np.array([not any(ok[tuple(c)] for c in M.celdas([(v["g"].x, v["g"].y)])[0]) for v in s.V])
    zp = [p["personas"] for _, p in entidades("zonas_sin_refugio") if p["escenario"] == "plan" and p["personas"] >= 50]; enc = s.res["escenarios"]["plan, pie"]["personas_encerradas_en_isla_sin_refugio"]
    obs = Counter(); [obs.update({(p["fecha"], p["certeza"]): p["longitud_m"]}) for _, p in CI]
    out = dict(nota="Cuentas de las capas finales (50_evacuacion_capas.py). Todo lo demás sale de resumen.json y resumen_rutas.json.", sitios_evaluados=len(RF), sitios_por_papel=dict(Counter(p["papel"] for _, p in RF)), uno_por_zona=sorted(p["id"] for _, p in RF if p["papel"] == "uno_por_zona"),
               personas_que_viven_fuera_del_modelo=int(round(red.pob[pf].sum())), personas_con_ruta_en_plan_por_tramos_sin_modelo=s.ruta_sin_modelo, personas_aisladas_en_plan=dict(en_zonas_de_50_o_mas=sum(zp), en_zonas_de_menos_de_50=enc - sum(zp)),
               personas_por_sitio_antes_del_agua={i: int(round(sum(p["personas"] for p in viv if p["seco_pie_refugio"] == i))) for i in sorted(minimo)}, plazas_orientativas={q["id"]: q["plazas_orientativas"] for _, q in entidades("refugios_evaluados") if q["id"] in minimo}, personas_en_el_mapa_por_manzana=int(round(den)), manzanas=dict(mz), manzanas_total=len(MZ), cuadras_criticas_de_50_personas_o_mas=dict(total=len(TC) - 1, a_pie=len(og["pie"]), en_auto=len(og["liviano"])), km_en_conflicto_con_calle_cauce=dict(ultimas_salidas=choque["a"], acceso_de_botes=choque["b"]), calles_libres_km={c: dict(total=cl(c), por_verificar=cl(c, lambda p: p["estado"] == "por verificar"), ancho_supuesto=cl(c, lambda p: "ancho supuesto" in (p["por_verificar"] or "")), solo_modelo=cl(c, lambda p: "solo lo ve el modelo" in (p["por_verificar"] or ""))) for c in "abc"},
               km_observados={f"{a}, {b}": round(v / 1000, 1) for (a, b), v in sorted(obs.items())}, pruebas_a_pie=dict(total=s.res["robustez_a_pie"]["pruebas"], distintas=s.res["robustez_a_pie"]["pruebas"] - (4 if s.res["robustez_a_pie"]["pruebas"] == 26 else 0)))
    (SAL / "resumen_capas.json").write_text(json.dumps(out, ensure_ascii=False, indent=1)); print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__": main()
