# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Estudio de pluviómetros (8): capas, figuras y resumen de cifras para el PDF. No calcula nada nuevo: ordena las salidas de los scripts 42–49.

Salidas (todas locales: llevan nombres de anfitriones):
    estudios/pluviometros/local/capas/{red_actual,sitios_recomendados,opcion_autonoma,malla_valor_informacion,cuencas_error_actual}.geojson
    estudios/pluviometros/figuras/{mapa_red,mapa_recomendacion,compromiso,acciones,rendimiento,fallos,eventos_reales}.png
    estudios/pluviometros/local/cifras_estudio.json   todas las cifras; el script 51 deja en resumen_estudio.json las que cita el PDF
"""
import json
import pathlib
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from matplotlib.colors import LightSource, LinearSegmentedColormap
from rasterio.vrt import WarpedVRT

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pluviometros_comun as P

LOC = P.EST / "local"; CAP = LOC / "capas"; P.FIG.mkdir(exist_ok=True)
leer = lambda f: json.loads(pathlib.Path(f).read_text())
O = leer(LOC / "optimizacion.json"); C = {f["properties"]["id"]: f for f in leer(CAP / "candidatos_clasificados.geojson")["features"]}
VAL = leer(P.DATOS / "valor_informacion.json"); EST = leer(P.DATOS / "estructura.json")["ajustes"]
LISTA = {"S": "con servicios", "T": "todos"}; A_ = leer(LOC / "entrada/ajustes_recomendacion.json"); OP, IND = O["opciones"], O["individuales"]      # textos, nombres y combinaciones por sitio: locales
CREDITO = "SOS Galápagos · Universidad San Francisco de Quito (USFQ) · Julián Maya · CC BY 4.0"


def guardar(nombre, feats, nota):
    (CAP / f"{nombre}.geojson").write_text(json.dumps({"type": "FeatureCollection", "name": nombre, "nota": nota, "credito": CREDITO, "features": feats}, ensure_ascii=False)); print(nombre, len(feats))


pto = lambda lon, lat, p: {"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(lon, 5), round(lat, 5)]}, "properties": p}

# ------------------------------------------------------------------ 1. red actual
ESTADO = {"ambient_evolucion": "segura", "wu_casa_marina": "segura", "ambient_epmapasc": "segura", "ambient_miconia": "segura", "ierse_n_glps09": "segura", "ierse_n_glps06": "segura",
          "ierse_n_glps05": "por confirmar", "ambient_manzanillo": "intermitente", "inamhi_m0191": "intermitente", "ierse_n_glps08": "nueva", "ierse_n_glps01": "dañada", "weatherlink_pa": "caída", "tempest_punta_estrada": "caída", "en_instalacion": "en instalación"}
DET = {"segura": "Mide la lluvia y registró al menos el 80 % de las horas de los últimos 30 días.", "por confirmar": "Volvió a dar valores coherentes con sus vecinas desde el 14-dic-2026; sigue en la lista de dañadas.", "intermitente": "Mide, pero con muchos huecos.",
       "nueva": "Primer día de datos: 22-dic-2026.", "dañada": "Registra muy por debajo de sus vecinas desde agosto de 2026.", "caída": "Sin datos recientes.", "en instalación": "Equipo comprometido; ubicación por confirmar."}
red = []
for f in leer(LOC / "entrada/estaciones_actuales.geojson")["features"]:
    p = f["properties"]
    if p["id"] not in ESTADO: continue
    red.append(pto(*f["geometry"]["coordinates"], dict(id=p["id"], nombre=p["nombre"], operador=p["operador"], cota_m=p["altitud_dem_m"], estado=ESTADO[p["id"]], detalle=DET[ESTADO[p["id"]]], cobertura_horas_30d_pct=p["cobertura_horas_30d_pct"], en_regla_vigente=p["en_regla_riesgo_vivo"])))
guardar("red_actual", red, "Pluviómetros automáticos de Santa Cruz al 22-dic-2026. Estudio propio de SOS Galápagos, no oficial.")

# ------------------------------------------------------------------ 2. sitios: un equipo ahora (orden de visita), los condicionados y los de respaldo
VERIF, ALT, CUB = A_["verificar"], A_["alternativas"], A_["cubre"]; rec = []
tres = lambda q: {f"{t}_{n}": round(q[r_][c][0], 1) for r_, t in (("i", "hoy"), ("g", "con_guayabillos"), ("ii", "con_guayabillos_y_en_instalacion")) for c, n in (("varianza_pct", "varianza_pct"), ("perdidos_reduce_pct", "avisos_perdidos_evita_pct"), ("perdidos_igual_reduce_pct", "avisos_perdidos_evita_igual_falsas_pct"))}
for papel, ids in (("primer equipo: orden de visita", A_["orden_visita"]), ("segundo o tercero: solo tras confirmar la red", A_["condicionados"]), ("respaldo: no comprar ahora", A_["respaldo"])):
    for n, i in enumerate(ids, 1):
        c = C[i]["properties"]; rec.append(pto(*C[i]["geometry"]["coordinates"], dict(papel=papel, orden_visita=n if papel.startswith("primer") else None, id=i, anfitrion=c["nombre"], cota_m=c["cota_m"], zona=c["zona"], requisito=c["clase"], en_que_nos_basamos=c["evidencia"], cubre=CUB[i], verificar=VERIF[i], alternativas=[C[a]["properties"]["nombre"] for a in ALT.get(i, [])]) | tres(IND[i])))
guardar("sitios_recomendados", rec, "Se recomienda comprar UN equipo ahora, tras visitar los sitios en orden. Trabajo de gabinete: nadie ha visitado los sitios ni hablado con los anfitriones, y ninguno tiene servicios comprobados. Porcentajes: índices del modelo, no probabilidades.")
guardar("opcion_autonoma", [pto(*C[i]["geometry"]["coordinates"], dict(id=i, nombre=C[i]["properties"]["nombre"], cota_m=C[i]["properties"]["cota_m"], requisito=C[i]["properties"]["clase"], opcion="autónoma: panel, batería y enlace propios; fuera del requisito", aviso="cota por encima de las estaciones medidas: extrapolación", verificar=VERIF[i]) | tres(IND[i])) for i in A_["fuera_del_requisito"]], "Fuera del requisito de electricidad e internet. El Parque decide si lo mantiene.")

# ------------------------------------------------------------------ 3. malla de valor y cuencas con su error
ma = leer(P.DATOS / "valor_informacion_malla_500m.geojson")["features"]
guardar("malla_valor_informacion", [dict(f, properties=dict(cota_m=f["properties"]["z_m"], valor_red_de_hoy_pct=f["properties"]["voi_pct"], p05=f["properties"]["voi_p05"], p95=f["properties"]["voi_p95"], valor_con_guayabillos_y_en_instalacion_pct=f["properties"]["voi_con_guayabillos_y_en_instalacion"], extrapolacion=bool((f["properties"]["z_m"] or 0) > 422))) for f in ma],
        "Índice, no probabilidad: % de la varianza de la lluvia media de las cuencas (3 h) que quitaría un pluviómetro en la celda.")
ER = pd.read_csv(P.DATOS / "error_por_cuenca.csv"); e3 = ER[(ER.horas == 3) & (ER.red == "hoy segura")].set_index("cuenca"); e3b = ER[(ER.horas == 3) & (ER.red == "hoy + Guayabillos + en instalación")].set_index("cuenca")
pc = O["acciones"]["Añadir Miconia y EPMAPASC a la regla de La Cascada"]["perdidos_por_cuenca_pct"]; CU = leer(P.DATOS / "cuencas_interes.geojson")["features"]
guardar("cuencas_error_actual", [dict(f, properties=dict(cuenca=n, area_km2=round(float(e3.area_km2[n]), 1), varianza_sin_explicar_3h_pct=float(e3.varianza_sin_explicar_pct[n]), ic90_lo=float(e3.ic90_lo[n]), ic90_hi=float(e3.ic90_hi[n]), si_estima_60mm_real_lo90=int(e3.real_lo90_mm[n]), si_estima_60mm_real_hi90=int(e3.real_hi90_mm[n]),
        con_guayabillos_y_en_instalacion_pct=float(e3b.varianza_sin_explicar_pct[n]), avisos_perdidos_regla_vigente_pct=round(pc[n][0]))) for f in CU for n in [f["properties"]["cuenca"]]], "Cuencas anidadas: Bellavista y Tomás de Berlanga están dentro de La Cascada. Índices del modelo, no probabilidades.")

# ------------------------------------------------------------------ 4. resumen de cifras (claves planas)
R = {}
def pon(k, o):
    v, q, g_ = o["varianza_pct"], o["perdidos_reduce_pct"], o["perdidos_igual_reduce_pct"]; R.update({f"{k}.var": v[0], f"{k}.var_lo": v[1], f"{k}.var_hi": v[2], f"{k}.pts": o["varianza_total_quita_puntos"], f"{k}.avi": q[0], f"{k}.avi_lo": q[1], f"{k}.avi_hi": q[2], f"{k}.ig": g_[0], f"{k}.ig_lo": g_[1], f"{k}.ig_hi": g_[2],
        f"{k}.antes": o["perdidos_antes_pct"], f"{k}.desp": o["perdidos_despues_pct"], f"{k}.ig_desp": o["perdidos_igual_falsas_pct"][1], f"{k}.lejos0": o["avisos_sin_lluvia_en_la_cuenca_pct"][0], f"{k}.lejos1": o["avisos_sin_lluvia_en_la_cuenca_pct"][1]})
    for d, x in o["perdidos_por_ventana_pct"].items(): R[f"{k}.antes_{d[:-2]}h"], R[f"{k}.desp_{d[:-2]}h"] = x
    for z, s in (("La Cascada", "lc"), ("Bellavista", "be"), ("Tomás de Berlanga", "tb")) if "tormentas_celdas" in o else ():
        t = o["tormentas_celdas"][z]; R.update({f"{k}.{s}.n": t["n"], f"{k}.{s}.min": t["minutos_ganados"], f"{k}.{s}.min_lo": t["minutos_ganados_ic90"][0], f"{k}.{s}.min_hi": t["minutos_ganados_ic90"][1], f"{k}.{s}.igual": t["minutos_ganados_igual_falsas"], f"{k}.{s}.igual_lo": t["minutos_ganados_igual_falsas_ic90"][0], f"{k}.{s}.igual_hi": t["minutos_ganados_igual_falsas_ic90"][1],
            f"{k}.{s}.min0": t["antes"]["minutos"], f"{k}.{s}.min1": t["despues"]["minutos"], f"{k}.{s}.falsas0": 100 * t["antes"]["falsas"], f"{k}.{s}.falsas1": 100 * t["despues"]["falsas"], f"{k}.{s}.perd0": 100 * t["antes"]["perdidos"], f"{k}.{s}.perd1": 100 * t["despues"]["perdidos"], f"{k}.{s}.tard0": 100 * t["antes"]["tardios"], f"{k}.{s}.tard1": 100 * t["despues"]["tardios"]})


ACC = {"mic_epma": "Añadir Miconia y EPMAPASC a la regla de La Cascada", "mic": "Añadir solo Miconia", "epma": "Añadir solo EPMAPASC", "guaya": "Devolver Los Guayabillos a la regla", "crocker": "Reparar Cerro Crocker", "manza": "Estabilizar El Manzanillo", "m0191": "Si falla la estación del INAMHI (M0191)", "inst": "Terminar la estación en instalación", "todas": "Todas las anteriores"}
for s, n in ACC.items(): pon(f"acc.{s}", O["acciones"][n])
R["acc.m0191.sube"] = R["acc.m0191.desp"]
for n, v in O["base"].items(): R.update({f"base.{n}.perd": v["perdidos_pct"], f"base.{n}.lo": v["ic90"][0], f"base.{n}.hi": v["ic90"][1], f"base.{n}.falta": v["varianza_sin_explicar_pct"], f"base.{n}.falta_lo": v["varianza_ic90"][0], f"base.{n}.falta_hi": v["varianza_ic90"][1]})
for n, v in OP.items():
    if n == "RP_en_las_dos_zonas": [pon(f"rp2.{a}.{r_}", x) for a, q in v.items() for r_, x in q.items()]; continue
    if n == "S8_forzado": [pon(f"forz.{k}", x) for k, x in v.items()]; continue
    for r_, x in v.items():
        if r_ != "sitios": pon(f"op.{n}.{r_}", x)
for l in "ST": R[f"n.{l}"] = O["candidatos_en_la_busqueda"][LISTA[l]]
for n, v in O["certeza_opciones"].items(): R.update({f"cer.{n}.nivel": v["nivel"], f"cer.{n}.supA": v["pct_supuestos_a"], f"cer.{n}.supB": v["pct_supuestos_b"]} | {f"cer.{n}.{r_}.{c}": x for r_, q in v["por_red"].items() for c, x in zip("AB", q)})
for i in C: c = C[i]["properties"]; R[f"sit.{i}.cota"], R[f"sit.{i}.nombre"], R[f"sit.{i}.clase"] = c["cota_m"], c["nombre"], c["clase"]
for i, v in IND.items(): [pon(f"ind.{i}.{r_}", x) for r_, x in v.items()]
for n, v in O["pares"].items():
    for r_, q in v.items():
        for c, k in (("varianza", "var"), ("avisos", "avi"), ("avisos_igual_falsas", "ig")): R[f"par.{n}.{r_}.{k}"], R[f"par.{n}.{r_}.{k}_lo"], R[f"par.{n}.{r_}.{k}_hi"] = q[c]["gana_pct"], *q[c]["diferencia_ic90"]
for l, a in (("S", "con servicios"), ("T", "todos")):
    for r_, q in O["mejor_en_remuestreo"][a].items():
        for c, k in (("varianza", "var"), ("avisos", "avi"), ("avisos_igual_falsas", "ig")):
            for n, S in A_["opciones"].items():
                if len(S) == 1: R[f"mej.{l}.{n}.{r_}.{k}"] = q[c].get(S[0], 0)
N1 = {}
for k, v in O["fallos"].items():
    x = {a: b["perdidos_pct"] for a, b in v.items()}; uno = {a: b for a, b in x.items() if a != "sin fallo" and not a.startswith("apagón")}; pe = max(uno, key=uno.get)
    N1[k] = x; R.update({f"fal.{k}.sin": x["sin fallo"], f"fal.{k}.peor": uno[pe], f"fal.{k}.peor_cual": C[pe[6:]]["properties"]["nombre"] if pe.startswith("sin c:") else pe[4:], f"fal.{k}.apagon": x["apagón rural del 30-oct"]})
    if "apagón rural y los nuevos sin batería" in x: R[f"fal.{k}.sinbat"] = x["apagón rural y los nuevos sin batería"]
for c, n in (("avisos perdidos", "avi"), ("varianza", "var")):
    q = O["mejor_primer_equipo"][c]; R["uno.casos"] = sum(q.values())
    for a in ("T", "CAM", "JP"): R[f"uno.{a}.{n}"] = q.get(A_["opciones"][a][0], 0)
for k in (1, 2, 3):                          # a igual tasa de falsas alarmas: en cuántos de los 9 casos es la mejor combinación, y su peor puesto
    q = [x for x in O["contraste_igual_falsas"] if x["equipos"] == k]; R["con9.casos"] = len(q)
    for n in q[0]["puestos"]: R[f"con9.{n}.veces"] = sum(int(x["puestos"][n][0]) == 1 for x in q); R[f"con9.{n}.peor"] = max(int(x["puestos"][n][0]) for x in q); R[f"con9.{k}.combinaciones"] = q[0]["combinaciones"]
for nom, d in (("sol", "cuencas_sin_solape"),):
    for n, v in O[d].items():
        for r_, x in v.items(): R[f"{nom}.{n}.{r_}.var"], R[f"{nom}.{n}.{r_}.avi"], R[f"{nom}.{n}.{r_}.ig"] = x
for n, v in O["factor_por_zona"].items(): R.update({f"fz.{n}.{r_}": x for r_, x in v.items()})
R["celdas"] = O["celdas_total"]; R["torm.r"] = O["correlacion_tormentas_miconia_santa_rosa_3h"]["celdas"]
for m_, v in O["latencia"].items(): R[f"lat.{m_}.lc"], R[f"lat.{m_}.be"], R[f"lat.{m_}.tb"] = v["La Cascada"], v["Bellavista"], v["Tomás de Berlanga"]
for ev, v in O["eventos_reales"].items():
    for a, n in (("vig", "regla vigente"), ("amp", "+ Miconia y EPMAPASC"), ("sinsr", "ampliada sin Santa Rosa"), ("sinmic", "ampliada sin Miconia")): R[f"real.{ev}.{a}.hora"], R[f"real.{ev}.{a}.h"] = v[n]["hora"].split(" ")[1], v[n]["horas_antes"]
nv = O["evento_14_15_nov"]; R.update({"nov.mic24": nv["maximos_mm"]["Miconia"]["24 h"], "nov.mic72": nv["maximos_mm"]["Miconia"]["72 h"], "nov.sr24": nv["maximos_mm"]["Santa Rosa"]["24 h"], "nov.sr72": nv["maximos_mm"]["Santa Rosa"]["72 h"], "nov.mic_hora": nv["primera_72h_200mm"]["Miconia"].split(" ")[1]})
for n, a, b in (("costa", ("Evolución", "Casa Marina", "EPMAPASC", "INAMHI M0191", "Erna"), None), ("dentro", ("Miconia", "Santa Rosa", "Los Guayabillos"), None)):      # validación por estación: ventanas de 3 h con 60 mm o más
    q = pd.read_csv(P.DATOS / "validacion_cruzada.csv"); q = q[(q.horas == 3) & (q.esquema == "una estación") & q.estacion.isin(a)]; R[f"vc.{n}_n"], R[f"vc.{n}_visto"] = int(q.n_alto.sum()), int(q.alto_visto.sum())
EN = leer(LOC / "enlaces.json"); FI = json.loads((P.DATOS / "estructura.json").read_text())["sensibilidad"]; k_ = next(k for k in FI if "Manzanillo" in k and "3 h" in k); R["km.3_sin_manz"] = FI[k_]["km_r05"]; k0 = EST["fuerte_3h"]; R["kappa"], R["kappa_lo"], R["kappa_hi"] = k0["kappa"], *k0["kappa_ic90"]
PC = pd.read_csv(P.DATOS / "correlacion_pares.csv"); PC = PC[(PC.clase == "fuerte") & (PC.horas == 3)]; R["pares.2_9"], R["pares.2_4"] = int(PC.dist_km.between(2.01, 9).sum()), int(PC.dist_km.between(2.01, 4).sum()); R["pares.ms"] = float(PC[((PC.a == "Miconia") & (PC.b == "Santa Rosa")) | ((PC.b == "Miconia") & (PC.a == "Santa Rosa"))].r_raiz.iloc[0])
R["real.n"] = O["episodios_reales"]["regla vigente"]["episodios"]; R["real.vig"] = O["episodios_reales"]["regla vigente"]["llegan_a_alto"]; R["real.amp"] = O["episodios_reales"]["+ Miconia y EPMAPASC"]["llegan_a_alto"]
for i in A_["condicionada"]:
    for ev in ("30-oct", "21-nov"): R[f"con.{i}.{ev}"] = O["condicionada"][ev]["sitios"].get(i, {}).get("antes_que_la_red_pct")
q = O["comprobaciones"]; R.update({"comp.dif45": q["dif_maxima_con_script_45_pp"], "comp.n45": q["sitios_comparados"], "remu.n": O["remuestreo"]["n"],  "comp.r_med": q["correlacion_3h_medida_media"], "comp.r_sim": q["correlacion_3h_simulada_media"], "comp.pares": q["pares"]})
for a, b, s in (("Miconia", "Santa Rosa", "ms"), ("Miconia", "Evolución", "me"), ("Evolución", "Miconia", "em")): R[f"comp.{s}"], R[f"comp.{s}_n"] = q[f"1 h ≥30 mm en {a}: también en {b} (medido)"]
R["comp.ms_sim"], R["comp.me_sim"] = q["1 h ≥30 mm en Miconia: también en Santa Rosa (simulado, %)"], q["1 h ≥30 mm en Miconia: también en Evolución (simulado, %)"]
for h in (1, 3, 6, 24): a = EST[f"fuerte_{h}h"]; R[f"km.{h}"], R[f"km.{h}_lo"], R[f"km.{h}_hi"] = a["km_r05"], *a["km_r05_ic90"]
for n in e3.index:
    s = {"La Cascada": "lc", "Bellavista": "be", "Tomás de Berlanga": "tb", "El Cascajo": "ec", "Santa Rosa": "sr", "Occidente": "oc", "El Bosque y Miramar": "bm", "Las Acacias (Puerto Ayora)": "ac"}[n]
    R.update({f"cu.{s}.area": e3.area_km2[n], f"cu.{s}.err": e3.varianza_sin_explicar_pct[n], f"cu.{s}.err_lo": e3.ic90_lo[n], f"cu.{s}.err_hi": e3.ic90_hi[n], f"cu.{s}.mm_lo": e3.real_lo90_mm[n], f"cu.{s}.mm_hi": e3.real_hi90_mm[n], f"cu.{s}.err_ii": e3b.varianza_sin_explicar_pct[n], f"cu.{s}.perd": pc[n][0]})
    for w in "ABC": R[f"cu.{s}.peso{w}"] = 100 * O["pesos"][w]["cuencas"][n]
v = VAL["validacion_cruzada"]; R.update({"vc.grupo_n": v["3h, sin un grupo"]["n_alto"], "vc.grupo_visto": v["3h, sin un grupo"]["alto_visto"], "vc.una_n": v["3h, sin una estación"]["n_alto"], "vc.una_visto": v["3h, sin una estación"]["alto_visto"]})
AN = O["cuencas_anidadas_pct"]; R.update({"an.be_lc": AN["Bellavista dentro de La Cascada"], "an.be_tb": AN["Bellavista dentro de Tomás de Berlanga"], "an.tb_lc": AN["Tomás de Berlanga dentro de La Cascada"]})
cl = pd.Series([c["properties"]["clase"] for c in C.values()]).value_counts(); R.update({"cand.total": len(C), "cand.cumple": cl["cumple con evidencia"], "cand.probable": cl["probable"], "cand.sin": cl["sin verificar"], "cand.no": cl["no cumple"], "cand.pregunta": cl["preguntar al Parque"]})
for l in "ST":
    for z in O["zonas_primer_equipo"]:
        if z["lista"] == LISTA[l]: R[f"zona.{l}.{z['zona'].split(' (')[0]}.var"], R[f"zona.{l}.{z['zona'].split(' (')[0]}.avi"] = z["eficiencia_media_varianza"], z["eficiencia_media_avisos"]
cal = pd.read_csv(P.DATOS / "calidad_estaciones.csv").set_index("estacion"); R["cal.manzanillo"] = cal.cobertura_pct["manzanillo_espol"]
R = {k: (v if isinstance(v, str) or v is None else round(float(v), 2)) for k, v in R.items()}
fu = {"op, base, par, mej, cer, con9, forz, rp2, sol, fz, ind, acc, fal, uno, lat, real, nov, con, comp, zona, n": "local/optimizacion.json (script 49)", "km": "datos/estructura.json (script 43)", "cu": "datos/error_por_cuenca.csv (script 45) y local/optimizacion.json", "vc": "datos/valor_informacion.json (script 45)", "cand, sit": "local/capas/candidatos_clasificados.geojson (script 48)", "cal": "datos/calidad_estaciones.csv (script 42)"}
(LOC / "cifras_estudio.json").write_text(json.dumps({"_nota": "Cifras del estudio. S = lista con servicios (cumple o probable); T = todos los sitios; i = red de hoy; g = más Los Guayabillos; ii = más Los Guayabillos y la estación en instalación; op = combinación con nombre (local/entrada/ajustes_recomendacion.json); par.X|Y = % de los remuestreos en que X gana a Y; pts = puntos de la varianza total; A, B, C = pesos de las cuencas; var = % que se quita de la varianza que la red aún no explica; avi = % de avisos perdidos que se evita; antes/desp = avisos perdidos (%). Índices del modelo, no probabilidades.", "_fuentes": fu, "cifras": R}, ensure_ascii=False, indent=1)); print("cifras", len(R))

# ------------------------------------------------------------------ 5. figuras (rojo, negro, blanco y grises)
ROJO, NEGRO, GRIS, CLARO, REJA = "#E11B22", "#111111", "#5c5c5c", "#a8a8a8", "#e4e4e4"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": "#bdbdbd", "axes.labelcolor": GRIS, "xtick.color": GRIS, "ytick.color": NEGRO, "text.color": NEGRO, "axes.spines.top": False, "axes.spines.right": False, "axes.titlesize": 11, "axes.titlelocation": "left", "savefig.dpi": 170, "savefig.bbox": "tight", "axes.axisbelow": True})
coma = lambda x, d=0: f"{x:.{d}f}".replace(".", ","); BL = dict(facecolor="white", edgecolor="none", pad=1, alpha=.85)
with rasterio.open(P.DEM) as d, WarpedVRT(d, crs="EPSG:4326") as v:
    w = v.window(-90.47, -.78, -90.20, -.56); z = v.read(1, window=w, out_shape=(733, 900), masked=True).filled(np.nan); EXT = (-90.47, -90.20, -.78, -.56)
z = np.where(z < .5, np.nan, z); som = LightSource(315, 45).hillshade(np.nan_to_num(z), vert_exag=.02, dx=1, dy=1); som = np.where(np.isfinite(z), .80 + .17 * som, np.nan)


def anillos(g):
    for p in ([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]): yield np.array(p[0])[:, :2]


def base(ax, x=(-90.45, -90.23), y=(-.765, -.58), cotas=True):
    ax.imshow(som, extent=EXT, cmap="gray", vmin=0, vmax=1, aspect="equal", zorder=0)
    if cotas:
        c = ax.contour(np.linspace(EXT[0], EXT[1], z.shape[1]), np.linspace(EXT[3], EXT[2], z.shape[0]), np.nan_to_num(z), levels=[100, 200, 300, 400, 500, 600, 700, 800], colors="#b4b4b4", linewidths=.5, zorder=1); ax.clabel(c, levels=[200, 400, 600], fmt="%d m", fontsize=6.5, colors=GRIS)
    for f in CU:
        for a in anillos(f["geometry"]): ax.plot(a[:, 0], a[:, 1], color=NEGRO if f["properties"]["cuenca"] == "La Cascada" else "#7d7d7d", lw=1.6 if f["properties"]["cuenca"] == "La Cascada" else .8, zorder=2)
    ax.set(xlim=x, ylim=y, xticks=[], yticks=[]); [s.set_visible(False) for s in ax.spines.values()]
    x0, y0 = x[0] + .008, y[0] + .006; ax.plot([x0, x0 + 5 / 111.3], [y0, y0], color=NEGRO, lw=2, zorder=9); ax.text(x0, y0 + .002, "5 km", fontsize=8, zorder=9)


SIM = {"segura": dict(marker="o", mfc=NEGRO, mec="white"), "por confirmar": dict(marker="o", mfc="white", mec=ROJO), "en instalación": dict(marker="D", mfc="white", mec=ROJO), "intermitente": dict(marker="o", mfc="white", mec=NEGRO), "nueva": dict(marker="o", mfc="white", mec=NEGRO), "dañada": dict(marker="X", mfc=ROJO, mec="white"), "caída": dict(marker="X", mfc=CLARO, mec="white")}
def etiqueta(ax, x, y, t, dx=6, dy=0, ha="left", fs=8, **k): ax.annotate(t, (x, y), (dx, dy), textcoords="offset points", ha=ha, va="center", fontsize=fs, bbox=BL, zorder=12, **k)


# mapa de la red
fig, ax = plt.subplots(figsize=(8.2, 7)); base(ax); vis = {}
pos = {"Los Guayabillos": (-7, -9, "right"), "Cerro Crocker": (0, 11, "center"), "Santa Rosa": (-7, 6, "right"), "Miconia (parte alta)": (0, -11, "center"), "El Manzanillo – ESPOL": (-7, 0, "right"), "EPMAPASC – ESPOL": (-7, 4, "right")}
for f in red:
    p = f["properties"]; x, y = f["geometry"]["coordinates"]
    if y > -.58: continue
    s = SIM[p["estado"]]; ax.plot(x, y, ls="", ms=10, mew=1.6, zorder=8, **s); vis[p["estado"] if p["estado"] != "nueva" else "intermitente"] = s
    if p["id"] == "en_instalacion": etiqueta(ax, x, y, f"{A_['etiqueta_en_instalacion']} · {p['cota_m']} m", 7, 0)
    if p["nombre"] in pos: etiqueta(ax, x, y, f"{p['nombre'].split(' (')[0].split(' – ')[0]} · {p['cota_m']} m", *pos[p["nombre"]][:2], pos[p["nombre"]][2])
etiqueta(ax, -90.300, -.7475, "En el puerto hay seis puntos juntos.\nMiden: Evolución y Casa Marina.\nA ratos: INAMHI M0191. Nueva: IERSE.\nCaídas: WeatherLink y Punta Estrada.", -52, -10, "right", fs=6.8)
etiqueta(ax, -90.300, -.715, "Cuenca de\nLa Cascada", 8, 0, fs=8.5, fontweight="bold"); ax.text(-90.443, -.59, "Fuera del mapa: Militar (canal de Itabaca), mide con huecos.", fontsize=7.5, color=GRIS)
nom = {"segura": "Mide y transmite", "por confirmar": "Recuperada, por confirmar", "en instalación": "En instalación", "intermitente": "Intermitente o nueva", "dañada": "Dañada", "caída": "Sin datos"}
ax.legend([plt.Line2D([], [], ls="", ms=9, mew=1.6, **vis[k]) for k in nom if k in vis], [nom[k] for k in nom if k in vis], loc="upper center", bbox_to_anchor=(.5, -.01), ncol=3, fontsize=8.5, frameon=False); fig.savefig(P.FIG / "mapa_red.png"); plt.close(fig)

# mapa de la recomendación, sobre el valor de información (en grises: no es un mapa de lluvia ni de riesgo)
GRISES = LinearSegmentedColormap.from_list("grises", ["#ffffff", "#e2e2e2", "#bdbdbd", "#8c8c8c"]); G = pd.read_csv(P.DATOS / "valor_informacion_malla_500m.csv"); XL, YL = (-90.42, -90.24), (-.755, -.625)
fig, ax = plt.subplots(figsize=(8.4, 7.2)); base(ax, XL, YL, cotas=False); g = G[(G.voi_pct > 3) & G.lon.between(*XL) & G.lat.between(*YL)]
s_ = ax.scatter(g.lon, g.lat, c=g.voi_pct, cmap=GRISES, vmin=0, vmax=42, marker="s", s=150, lw=0, zorder=1.5, alpha=.85); ax.contour(np.linspace(EXT[0], EXT[1], z.shape[1]), np.linspace(EXT[3], EXT[2], z.shape[0]), np.nan_to_num(z), levels=[422], colors=NEGRO, linewidths=.9, linestyles=":", zorder=3)
off, COR = A_["mapa_posicion"], A_["mapa_nombre"]
for f in red:
    p = f["properties"]; x, y = f["geometry"]["coordinates"]
    if y > -.58: continue
    if p["estado"] == "segura": ax.plot(x, y, "o", ms=7, mfc=NEGRO, mec="white", zorder=6)
    if p["id"] in ("ierse_n_glps05", "en_instalacion"): ax.plot(x, y, "D", ms=8, mfc="white", mec=NEGRO, mew=1.4, zorder=8); etiqueta(ax, x, y, A_["etiqueta_en_instalacion"] + ", en instalación" if p["id"] == "en_instalacion" else "Los Guayabillos,\npor confirmar", *off[p["id"]], fs=7.5)
for i in A_["otras_fincas"]: ax.plot(*C[i]["geometry"]["coordinates"], "o", ms=8, mfc=ROJO, mec="white", zorder=9)
for q in rec:
    p = q["properties"]; x, y = q["geometry"]["coordinates"]; ll = p["papel"].startswith("primer")
    if ll: ax.plot(x, y, "o", ms=17, mfc=ROJO, mec="white", mew=1.4, zorder=10); ax.text(x, y - .0002, str(p["orden_visita"]), color="white", ha="center", va="center", fontsize=9.5, fontweight="bold", zorder=11)
    else: ax.plot(x, y, "o", ms=12 if p["papel"].startswith("segundo") else 8, mfc="white", mec=ROJO if p["papel"].startswith("segundo") else GRIS, mew=1.8, zorder=10)
    etiqueta(ax, x, y, COR[p["id"]], *off[p["id"]], fs=8)
for i in A_["fuera_del_requisito"]: x, y = C[i]["geometry"]["coordinates"]; ax.plot(x, y, "^", ms=12, mfc="white", mec=NEGRO, mew=1.4, zorder=9); etiqueta(ax, x, y, COR[i], *off[i], fs=7.5)
ax.set_title("Dónde aportaría más un equipo nuevo", fontsize=14, fontweight="bold", pad=20); ax.text(0, 1.012, "No es un mapa de lluvia ni de riesgo. Más oscuro: un pluviómetro allí enseñaría más sobre la lluvia de las cuencas.", transform=ax.transAxes, fontsize=8.5, color=GRIS)
cb = fig.colorbar(s_, ax=ax, shrink=.45, pad=.01); cb.set_label("Varianza que quitaría un equipo,\n% de lo que falta por explicar hoy", fontsize=8); cb.outline.set_visible(False); cb.ax.tick_params(labelsize=8)
M_ = lambda **k: plt.Line2D([], [], **({"ls": ""} | k)); L = [(M_(marker="o", ms=11, mfc=ROJO, mec="white"), "Un equipo ahora: orden de visita, 1 a 4"), (M_(marker="o", ms=9, mfc="white", mec=ROJO, mew=1.8), "Segundo o tercero, solo si hace falta"), (M_(marker="^", ms=9, mfc="white", mec=NEGRO), "Fuera del requisito: preguntar al Parque"), (M_(marker="o", ms=7, mfc="white", mec=GRIS, mew=1.8), "Respaldo"), (M_(marker="o", ms=7, mfc=NEGRO, mec="white"), "Pluviómetro que mide hoy"), (M_(marker="D", ms=7, mfc="white", mec=NEGRO), "Estación por confirmar o en instalación"), (M_(ls=":", color=NEGRO, lw=1), "Por encima de 422 m: extrapolación"), (M_(ls="-", color=NEGRO, lw=1.6), "Cuenca de La Cascada")]
ax.legend(*zip(*L), loc="upper center", bbox_to_anchor=(.55, -.01), ncol=2, fontsize=8, frameon=False); fig.savefig(P.FIG / "mapa_recomendacion.png"); plt.close(fig)

# compromiso entre los dos criterios: cada sitio solo, con la red de hoy y con la red reparada
def frente(p): return [q for q in sorted(p, reverse=True) if not any(o[0] >= q[0] and o[1] >= q[1] and o != q for o in p)]
fig, axs = plt.subplots(1, 2, figsize=(11.5, 5.2), sharey=True)
for ax, r_, t in zip(axs, ("i", "ii"), ("Con la red de hoy", "Con Los Guayabillos y " + A_["etiqueta_en_instalacion"])):
    ax.grid(color=REJA, lw=.7); pts = []
    for i, q in IND.items():
        if i == "aeropuerto_baltra": continue
        x, y = q[r_]["varianza_pct"][0], q[r_]["perdidos_igual_reduce_pct"][0]; c = C[i]["properties"]["clase"]; s = "S" if c in ("cumple con evidencia", "probable") else ("N" if c == "preguntar al Parque" else "T"); pts.append((x, y)); ax.plot(x, y, "^" if s == "N" else "o", ms=9 if s == "N" else 8, mfc={"S": ROJO, "N": "white", "T": "#8f8f8f"}[s], mec=NEGRO if s == "N" else "white", mew=1.2, zorder=4 if s != "T" else 3)
    fr = frente(pts); ax.plot(*zip(*fr), color=NEGRO, lw=1.2, zorder=2)
    for i, (dx, dy, ha, n) in A_["etiquetas_compromiso"][r_].items(): etiqueta(ax, IND[i][r_]["varianza_pct"][0], IND[i][r_]["perdidos_igual_reduce_pct"][0], n, dx, dy, ha, fs=7.5)
    ax.set_title(t); ax.set(xlabel="Varianza que quita (% de lo que falta por explicar)", xlim=(-2, 50), ylim=(-6, 52))
axs[0].set_ylabel("Avisos perdidos que evita (%),\nsin más falsas alarmas")
fig.legend([plt.Line2D([], [], ls="", marker="o", ms=8, mfc=ROJO, mec="white"), plt.Line2D([], [], ls="", marker="o", ms=8, mfc="#8f8f8f", mec="white"), plt.Line2D([], [], ls="", marker="^", ms=9, mfc="white", mec=NEGRO), plt.Line2D([], [], color=NEGRO, lw=1.2)], ["Con servicios (evidencia o probable)", "Sin verificar", "Fuera del requisito (preguntar al Parque)", "Frente: ningún otro sitio gana en los dos"], loc="lower center", ncol=4, frameon=False, fontsize=8.5, bbox_to_anchor=(.5, -.05)); fig.tight_layout(); fig.savefig(P.FIG / "compromiso.png"); plt.close(fig)

# acciones frente a un pluviómetro nuevo, todo desde la regla vigente
fila = [("Todas las acciones juntas", O["acciones"][ACC["todas"]], 0), ("Los Guayabillos: confirmarla y devolverla", O["acciones"][ACC["guaya"]], 0), (A_["etiqueta_en_instalacion"] + ": terminar la instalación", O["acciones"][ACC["inst"]], 0), ("Cerro Crocker: reparar", O["acciones"][ACC["crocker"]], 0), ("Miconia y EPMAPASC: añadirlas a la regla", O["acciones"][ACC["mic_epma"]], 0), ("El Manzanillo: estabilizar", O["acciones"][ACC["manza"]], 0)] + [(n, OP[i]["vigente"], 1) for n, i in A_["nuevos"]] + [("Un equipo en Baltra (control: no aporta)", OP["CONTROL"]["vigente"], 1)]
fig, axs = plt.subplots(1, 3, figsize=(12, 5.6), sharey=True)
for ax, c, t in zip(axs, ("varianza_pct", "perdidos_reduce_pct", "perdidos_igual_reduce_pct"), ("Varianza que quita\n(% de lo que falta por explicar)", "Avisos perdidos que evita (%),\numbral vigente", "Avisos perdidos que evita (%),\na igual tasa de falsas alarmas")):
    ax.grid(axis="x", color=REJA, lw=.7)
    for y, (n, o, nue) in enumerate(fila[::-1]):
        y += 0 if nue else .5; v, lo, hi = o[c]; col = ROJO if nue else NEGRO; ax.plot([lo, hi], [y, y], color=col, lw=2.2, alpha=.45, solid_capstyle="round"); ax.plot(v, y, "o" if nue else "s", ms=8, color=col, mec="white"); ax.text(max(v, hi) + 2, y, "0" if abs(v) < .5 else coma(v).replace("-", "−"), va="center", fontsize=8.5)
    ax.axvline(0, color="#9a9a9a", lw=.8, zorder=0); ax.axhline(sum(q[2] for q in fila) - .25, color="#bdbdbd", lw=.8, ls=":"); ax.set_title(t); ax.set_xlim(-20, 95); ax.set_yticks([y + (0 if q[2] else .5) for y, q in enumerate(fila[::-1])], [q[0] for q in fila[::-1]]); ax.tick_params(axis="y", length=0); ax.spines["left"].set_visible(False)
fig.legend([plt.Line2D([], [], marker="s", color=NEGRO, ms=8, mec="white"), plt.Line2D([], [], marker="o", color=ROJO, ms=8, mec="white")], ["Acción con equipos que ya existen o están comprometidos", "Un pluviómetro nuevo"], loc="lower center", ncol=2, frameon=False, fontsize=9, bbox_to_anchor=(.55, -.06)); fig.tight_layout(); fig.savefig(P.FIG / "acciones.png"); plt.close(fig)

# rendimiento por número de equipos en los tres estados de la red
KN = [(1, "T"), (2, "T_CAM"), (3, "T_JP_CAM"), (4, "S4"), (5, "S5"), (8, "S8")]; KM_ = [(1, "EST"), (2, "T_EST"), (3, "T_CAM_EST")]; fig, axs = plt.subplots(1, 3, figsize=(12, 4), sharey=True)
for ax, r_, t in zip(axs, ("i", "g", "ii"), ("Red de hoy", "Con Los Guayabillos", "Con Los Guayabillos y " + A_["etiqueta_en_instalacion"])):
    ax.grid(axis="y", color=REJA, lw=.7); b0 = O["base"][r_]["perdidos_pct"]
    for K_, col, mk, n in ((KM_, NEGRO, "^", "El primero en el estacionamiento de Media Luna (fuera del requisito)"), (KN, ROJO, "o", "Solo sitios con servicios probables")):
        x = [0] + [k for k, _ in K_]; y = [b0] + [OP[a][r_]["perdidos_igual_falsas_pct"][1] for _, a in K_]; ax.plot(x, y, color=col, lw=2, marker=mk, ms=8, mec="white", label=n)
        for k in ((0, 1, 2, 3, 8) if col == ROJO else (1, 3)): ax.annotate(coma(y[x.index(k)]), (k, y[x.index(k)]), (0, 9 if col == ROJO else -15), textcoords="offset points", ha="center", fontsize=8.5)
    ax.set_title(t); ax.set(xlabel="Pluviómetros nuevos", xticks=[0, 1, 2, 3, 4, 5, 8], ylim=(0, 48))
axs[0].set_ylabel("Avisos perdidos (%),\nsin más falsas alarmas"); fig.legend(*axs[0].get_legend_handles_labels(), frameon=False, fontsize=9, loc="lower center", ncol=2, bbox_to_anchor=(.5, -.07)); fig.tight_layout(); fig.savefig(P.FIG / "rendimiento.png"); plt.close(fig)

# fallos
ein = A_["etiqueta_en_instalacion"]; fs_ = [("Regla vigente", "vigente"), ("Red de hoy, regla ampliada", "i"), ("+ 1 equipo nuevo", "T|i"), ("+ 3 equipos nuevos", "T_JP_CAM|i"), ("Con Los Guayabillos", "g"), ("Lo anterior + 1 equipo nuevo", "T|g"), (f"Con Los Guayabillos y {ein}", "ii"), ("Lo anterior + 1 equipo nuevo ", "T|ii")]
fig, ax = plt.subplots(figsize=(9.5, 4.3)); ax.grid(axis="x", color=REJA, lw=.7)
for y, (n, k) in enumerate(fs_[::-1]):
    a = [R[f"fal.{k}.sin"], R[f"fal.{k}.peor"], R.get(f"fal.{k}.sinbat", R[f"fal.{k}.apagon"])]; ax.plot([min(a), max(a)], [y, y], color="#d0d0d0", lw=2, zorder=1)
    for v, mk, mfc, mec in zip(a, ("o", "D", "X"), (NEGRO, "white", ROJO), ("white", NEGRO, "white")): ax.plot(v, y, mk, ms=10, mfc=mfc, mec=mec, mew=1.3, zorder={"o": 3, "D": 2, "X": 4}[mk])
ax.set_yticks(range(len(fs_)), [q[0] for q in fs_[::-1]]); ax.tick_params(axis="y", length=0); ax.spines["left"].set_visible(False); ax.set(xlabel="Avisos perdidos (%)", xlim=(0, 65))
ax.legend([plt.Line2D([], [], ls="", marker=m_, ms=9, mfc=f, mec=e) for m_, f, e in (("o", NEGRO, "white"), ("D", "white", NEGRO), ("X", ROJO, "white"))], ["Todo funciona", "Falla la estación que más duele", "Apagón rural sin batería en los equipos"], loc="upper center", bbox_to_anchor=(.4, 1.13), ncol=3, frameon=False, fontsize=8.5); fig.savefig(P.FIG / "fallos.png"); plt.close(fig)

# los dos eventos reales
ev = pd.read_csv(P.DATOS / "eventos_estaciones.csv"); fig, axs = plt.subplots(1, 2, figsize=(11, 3.9), sharey=True); orden = ["Evolución", "Casa Marina", "EPMAPASC", "Los Guayabillos", "Santa Rosa", "Miconia"]
for ax, (e, a, b, refs) in zip(axs, (("30-oct", "2026-10-30 14:00", "2026-10-31 02:00", [("informe de inundación 21:20", "2026-10-30 21:20")]), ("21-nov", "2026-11-21 01:00", "2026-11-21 05:30", [("agua en Loma Linda 03:00", "2026-11-21 03:00"), ("desborde 04:21", "2026-11-21 04:21")]))):
    q = ev[ev.evento == e].set_index("estacion"); ts = lambda s: pd.to_datetime("2026-" + s, format="%Y-%d-%b %H:%M"); ax.grid(axis="y", color=REJA, lw=.7)
    for y, n in enumerate(orden):
        if not isinstance(q.hora_alto[n], str): ax.text(pd.Timestamp(a) + (pd.Timestamp(b) - pd.Timestamp(a)) * .02, y, "sin datos", va="center", fontsize=8, color=GRIS); continue
        ax.plot(ts(q.hora_alto[n]), y, "o", ms=9, color=NEGRO, mec="white"); ax.annotate(q.hora_alto[n].split(" ")[1], (ts(q.hora_alto[n]), y), (8 if e == "30-oct" else -8, 0), textcoords="offset points", ha="left" if e == "30-oct" else "right", va="center", fontsize=8.5)
    for t, h in refs: ax.plot([pd.Timestamp(h)] * 2, [-.6, len(orden) - .45], color=ROJO, lw=1.6); ax.text(pd.Timestamp(h), len(orden) - .35, t, fontsize=8, ha="right" if "Loma" in t else ("left" if "desborde" in t else "center"), color=NEGRO)
    ax.set_xlim(pd.Timestamp(a), pd.Timestamp(b)); ax.set_ylim(-.6, len(orden) - .1); ax.set_yticks(range(len(orden)), orden); ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%H:%M")); ax.set_xlabel(f"{e}, hora de Galápagos"); ax.tick_params(axis="y", length=0)
fig.tight_layout(); fig.savefig(P.FIG / "eventos_reales.png"); plt.close(fig); print("figuras listas")
