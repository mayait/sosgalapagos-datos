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
LISTA = {"S": "con servicios", "T": "todos"}; KS = (1, 2, 3, 5, 8)
CREDITO = "SOS Galápagos · Universidad San Francisco de Quito (USFQ) · Julián Maya · CC BY 4.0"


def guardar(nombre, feats, nota):
    (CAP / f"{nombre}.geojson").write_text(json.dumps({"type": "FeatureCollection", "name": nombre, "nota": nota, "credito": CREDITO, "features": feats}, ensure_ascii=False)); print(nombre, len(feats))


pto = lambda lon, lat, p: {"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(lon, 5), round(lat, 5)]}, "properties": p}

# ------------------------------------------------------------------ 1. red actual
ESTADO = {"ambient_evolucion": "segura", "wu_casa_marina": "segura", "ambient_epmapasc": "segura", "ambient_miconia": "segura", "ierse_n_glps09": "segura", "ierse_n_glps06": "segura",
          "ierse_n_glps05": "por confirmar", "ambient_manzanillo": "intermitente", "inamhi_m0191": "intermitente", "ierse_n_glps08": "nueva", "ierse_n_glps01": "dañada", "weatherlink_pa": "caída", "tempest_punta_estrada": "caída", "pikaia": "en instalación"}
DET = {"segura": "Mide la lluvia y registró al menos el 80 % de las horas de los últimos 30 días.", "por confirmar": "Volvió a dar valores coherentes con sus vecinas desde el 14-dic-2026; sigue en la lista de dañadas.", "intermitente": "Mide, pero con muchos huecos.",
       "nueva": "Primer día de datos: 22-dic-2026.", "dañada": "Registra muy por debajo de sus vecinas desde agosto de 2026.", "caída": "Sin datos recientes.", "en instalación": "Equipo comprometido; ubicación por confirmar."}
red = []
for f in leer(LOC / "entrada/estaciones_actuales.geojson")["features"]:
    p = f["properties"]
    if p["id"] not in ESTADO: continue
    red.append(pto(*f["geometry"]["coordinates"], dict(id=p["id"], nombre=p["nombre"], operador=p["operador"], cota_m=p["altitud_dem_m"], estado=ESTADO[p["id"]], detalle=DET[ESTADO[p["id"]]], cobertura_horas_30d_pct=p["cobertura_horas_30d_pct"], en_regla_vigente=p["en_regla_riesgo_vivo"])))
guardar("red_actual", red, "Pluviómetros automáticos de Santa Cruz al 22-dic-2026. Estudio propio de SOS Galápagos, no oficial.")

# ------------------------------------------------------------------ 2. sitios recomendados por escalón
A_ = leer(LOC / "entrada/ajustes_recomendacion.json"); VERIF, ALT, CUB = A_["verificar"], A_["alternativas"], A_["cubre"]      # textos por sitio: locales, llevan anfitriones
# el tercer escalón recomendado es el trío del contraste a igual tasa de falsas alarmas (script 49); los demás salen de la escalera
clave = lambda l, k: "recomendado|3" if (l, k) == ("S", 3) else f"{LISTA[l]}|{k}"
A0 = lambda l, k, r="i", w="A": O["escalones"][clave(l, k)][r][w]
ESCALON = lambda l, k: O["recomendado_3"] if (l, k) == ("S", 3) else O["escalera"][LISTA[l]][str(k)]
rec = []
for l in "ST":
    orden = list(O["escalera"][LISTA[l]]["8"]["sitios"])
    if l == "S": orden = O["recomendado_3"]["sitios"] + [i for i in orden if i not in O["recomendado_3"]["sitios"]]
    for n, i in enumerate(orden, 1):
        k = next(k for k in KS if k >= n); q = O["individuales"][i]; c = C[i]["properties"]
        rec.append(pto(*C[i]["geometry"]["coordinates"], dict(lista="recomendada (cumple o probable)" if l == "S" else "si se verifican los servicios", orden=n, entra_con=f"{k} equipo" + ("s" if k > 1 else ""), recomendado="sí, tras la visita" if l == "S" and n <= 3 else ("no todavía: casi no mejora la alerta" if l == "S" else "solo si se comprueban electricidad e internet"), id=i, anfitrion=c["nombre"], cota_m=c["cota_m"], zona=c["zona"], requisito=c["clase"], cubre=CUB[i],
                   solo_varianza_pct=round(q["i"]["varianza_pct"][0], 1), solo_avisos_perdidos_reduce_pct=round(q["i"]["perdidos_reduce_pct"][0], 1), solo_avisos_perdidos_reduce_igual_falsas_pct=round(q["i"]["perdidos_igual_reduce_pct"][0], 1), certeza_del_escalon=ESCALON(l, k)["nivel"] + " (frente a lo mejor de su lista, no por el valor del sitio)", verificar=VERIF[i], alternativas=[C[a]["properties"]["nombre"] for a in ALT.get(i, [])])))
guardar("sitios_recomendados", rec, "Orden de instalación por escalón. Trabajo de gabinete: nadie ha visitado los sitios ni hablado con los anfitriones. Porcentajes: índices del modelo, no probabilidades.")
m = O["individuales"]["media_luna"]; guardar("opcion_autonoma", [pto(*C["media_luna"]["geometry"]["coordinates"], dict(nombre="Media Luna", cota_m=C["media_luna"]["properties"]["cota_m"], requisito="no cumple: sin energía ni internet", opcion="autónoma solar + radioenlace, fuera del requisito",
        solo_varianza_pct=round(m["i"]["varianza_pct"][0], 1), solo_avisos_perdidos_reduce_pct=round(m["i"]["perdidos_reduce_pct"][0], 1)))], "Fuera del requisito de energía e internet. No forma parte de la recomendación.")

# ------------------------------------------------------------------ 3. malla de valor y cuencas con su error
ma = leer(P.DATOS / "valor_informacion_malla_500m.geojson")["features"]
guardar("malla_valor_informacion", [dict(f, properties=dict(cota_m=f["properties"]["z_m"], valor_red_segura_pct=f["properties"]["voi_pct"], p05=f["properties"]["voi_p05"], p95=f["properties"]["voi_p95"], valor_con_guayabillos_y_pikaia_pct=f["properties"]["voi_con_guayabillos_y_pikaia"])) for f in ma],
        "Índice, no probabilidad: % de la varianza de la lluvia media de las cuencas (3 h) que quitaría un pluviómetro en la celda.")
ER = pd.read_csv(P.DATOS / "error_por_cuenca.csv"); e3 = ER[(ER.horas == 3) & (ER.red == "hoy segura")].set_index("cuenca"); e3b = ER[(ER.horas == 3) & (ER.red == "hoy + Guayabillos + Pikaia")].set_index("cuenca")
pc = O["acciones"]["Añadir Miconia y EPMAPASC a la regla de La Cascada"]["perdidos_por_cuenca_pct"]; CU = leer(P.DATOS / "cuencas_interes.geojson")["features"]
guardar("cuencas_error_actual", [dict(f, properties=dict(cuenca=n, area_km2=round(float(e3.area_km2[n]), 1), varianza_sin_explicar_3h_pct=float(e3.varianza_sin_explicar_pct[n]), ic90_lo=float(e3.ic90_lo[n]), ic90_hi=float(e3.ic90_hi[n]), si_estima_60mm_real_lo90=int(e3.real_lo90_mm[n]), si_estima_60mm_real_hi90=int(e3.real_hi90_mm[n]),
        con_guayabillos_y_pikaia_pct=float(e3b.varianza_sin_explicar_pct[n]), avisos_perdidos_regla_vigente_pct=round(pc[n][0]))) for f in CU for n in [f["properties"]["cuenca"]]], "Cuencas anidadas: Bellavista y Tomás de Berlanga están dentro de La Cascada. Índices del modelo, no probabilidades.")

# ------------------------------------------------------------------ 4. resumen de cifras (claves planas)
R = {}
def pon(k, o):
    v, q = o["varianza_pct"], o["perdidos_reduce_pct"]; R.update({f"{k}.var": v[0], f"{k}.var_lo": v[1], f"{k}.var_hi": v[2], f"{k}.avi": q[0], f"{k}.avi_lo": q[1], f"{k}.avi_hi": q[2], f"{k}.antes": o["perdidos_antes_pct"], f"{k}.desp": o["perdidos_despues_pct"], f"{k}.lejos0": o["avisos_sin_lluvia_en_la_cuenca_pct"][0], f"{k}.lejos1": o["avisos_sin_lluvia_en_la_cuenca_pct"][1]})
    g_ = o["perdidos_igual_reduce_pct"]; R.update({f"{k}.ig": g_[0], f"{k}.ig_lo": g_[1], f"{k}.ig_hi": g_[2], f"{k}.ig_desp": o["perdidos_igual_falsas_pct"][1]})
    for d, x in o["perdidos_por_ventana_pct"].items(): R[f"{k}.antes_{d[:-2]}h"], R[f"{k}.desp_{d[:-2]}h"] = x
    for z, s in (("La Cascada", "lc"), ("Bellavista", "be"), ("Tomás de Berlanga", "tb")):
        t = o["tormentas_celdas"][z]; h = t["igual_falsas"]; R.update({f"{k}.{s}.n": t["n"], f"{k}.{s}.min": t["minutos_ganados"], f"{k}.{s}.min_lo": t["minutos_ganados_ic90"][0], f"{k}.{s}.min_hi": t["minutos_ganados_ic90"][1], f"{k}.{s}.igual": t["minutos_ganados_igual_falsas"], f"{k}.{s}.igual_lo": t["minutos_ganados_igual_falsas_ic90"][0],
            f"{k}.{s}.igual_hi": t["minutos_ganados_igual_falsas_ic90"][1], f"{k}.{s}.min0": t["antes"]["minutos"], f"{k}.{s}.min1": t["despues"]["minutos"], f"{k}.{s}.falsas0": 100 * t["antes"]["falsas"], f"{k}.{s}.falsas1": 100 * t["despues"]["falsas"], f"{k}.{s}.perd0": 100 * t["antes"]["perdidos"], f"{k}.{s}.perd1": 100 * t["despues"]["perdidos"],
            f"{k}.{s}.tard0": 100 * t["antes"]["tardios"], f"{k}.{s}.tard1": 100 * t["despues"]["tardios"]})
        t = o["tormentas_todas"][z]; R.update({f"{k}.{s}.todas_n": t["n"], f"{k}.{s}.todas_perd0": 100 * t["antes"]["perdidos"], f"{k}.{s}.todas_falsas0": 100 * t["antes"]["falsas"]})


ACC = {"mic_epma": "Añadir Miconia y EPMAPASC a la regla de La Cascada", "mic": "Añadir solo Miconia", "epma": "Añadir solo EPMAPASC", "guaya": "Devolver Los Guayabillos a la regla", "crocker": "Reparar Cerro Crocker", "manza": "Estabilizar El Manzanillo", "m0191": "Asegurar la estación del INAMHI (M0191)", "pikaia": "Terminar Pikaia", "todas": "Todas las anteriores"}
for s, n in ACC.items(): pon(f"acc.{s}", O["acciones"][n])
for l in "ST":
    R[f"n.{l}"] = O["candidatos_en_la_busqueda"][LISTA[l]]
    for k in KS:
        for r in ("i", "ii"):
            for w in "ABC": pon(f"esc.{l}{k}.{r}.{w}", A0(l, k, r, w))
        v = ESCALON(l, k); R.update({f"esc.{l}{k}.nivel": v["nivel"], f"esc.{l}{k}.supA": v["pct_supuestos_a"], f"esc.{l}{k}.supB": v["pct_supuestos_b"], f"esc.{l}{k}.minA": 100 * v["ef_a_min"], f"esc.{l}{k}.minB": 100 * v["ef_b_min"]})
for i, v in O["individuales"].items():
    for r in v: pon(f"ind.{i}.{r}", v[r])
    c = C[i]["properties"]; R[f"sit.{i}.cota"] = c["cota_m"]; R[f"sit.{i}.nombre"] = c["nombre"]; R[f"sit.{i}.clase"] = c["clase"]
N1 = {}
for k, v in O["fallos"].items():
    s = k if "|" not in k else "|".join([{"con servicios": "S", "todos": "T", "recomendado": "R"}[k.split("|")[0]] + k.split("|")[1], k.split("|")[2]]); x = {a: b["perdidos_pct"] for a, b in v.items()}; uno = {a: b for a, b in x.items() if a != "sin fallo" and not a.startswith("apagón")}; pe = max(uno, key=uno.get)
    N1[s] = x; R.update({f"fal.{s}.sin": x["sin fallo"], f"fal.{s}.peor": uno[pe], f"fal.{s}.peor_cual": C[pe[6:]]["properties"]["nombre"] if pe.startswith("sin c:") else pe[4:].replace("pikaia", "Pikaia"), f"fal.{s}.apagon": x["apagón rural del 30-oct"], f"fal.{s}.var_sin": v["sin fallo"]["varianza_sin_explicar_pct"], f"fal.{s}.var_apagon": v["apagón rural del 30-oct"]["varianza_sin_explicar_pct"]})
    if "apagón rural y los nuevos sin batería" in x: R[f"fal.{s}.sinbat"] = x["apagón rural y los nuevos sin batería"]
OP = pd.read_csv(LOC / "optimos_por_supuesto.csv"); OP = OP[(OP.lista == "con servicios") & (OP.equipos == 1)]; s1 = O["escalera"]["con servicios"]["1"]["sitios"][0]
for q, n in (("avisos perdidos", "avi"), ("varianza", "var")): R[f"uno.gana.{n}"] = int((OP[OP.criterio == q].sitios == s1).sum()); R["uno.casos"] = int((OP.criterio == q).sum())
# contraste con dos equipos: el par que más veces gana a igual tasa de falsas alarmas (3 pesos × 2 redes, correlación central)
c2 = [q for q in O["contraste_igual_falsas"] if q["equipos"] == 2]; par = pd.Series([q["mejor"] for q in c2]).mode()[0]; R.update({"par.veces": sum(q["mejor"] == par for q in c2), "par.casos": len(c2)})
for q in c2:
    if q["peso"] == "A" and q["mejor"] == par: R[f"par.{q['red']}.ig"] = q["mejor_reduce_pct"]
q = O["recomendado_3"]; R.update({"trio.veces": q["veces_mejor"], "trio.casos": q["casos"], "celdas": O["celdas_total"]})
for r in ("i", "ii"): R[f"trio.{r}.supA"], R[f"trio.{r}.supB"] = q["pct_supuestos_por_red"][r]
esc3 = O["escalera"]["con servicios"]["3"]; R["trio.regla"] = esc3["nivel"]; pon("regla3.i", O["escalones"]["con servicios|3"]["i"]["A"]); pon("regla3.ii", O["escalones"]["con servicios|3"]["ii"]["A"])
for m_, v in O["latencia"].items(): R[f"lat.{m_}.lc"], R[f"lat.{m_}.be"], R[f"lat.{m_}.tb"] = v["La Cascada"], v["Bellavista"], v["Tomás de Berlanga"]
for ev, v in O["eventos_reales"].items():
    for a, n in (("vig", "regla vigente"), ("amp", "+ Miconia y EPMAPASC"), ("sinsr", "ampliada sin Santa Rosa"), ("sinmic", "ampliada sin Miconia")): R[f"real.{ev}.{a}.hora"], R[f"real.{ev}.{a}.h"] = v[n]["hora"].split(" ")[1], v[n]["horas_antes"]
R["real.n"] = O["episodios_reales"]["regla vigente"]["episodios"]; R["real.vig"] = O["episodios_reales"]["regla vigente"]["llegan_a_alto"]; R["real.amp"] = O["episodios_reales"]["+ Miconia y EPMAPASC"]["llegan_a_alto"]
for i in A_["condicionada"]:
    for ev in ("30-oct", "21-nov"): R[f"con.{i}.{ev}"] = O["condicionada"][ev]["sitios"].get(i, {}).get("antes_que_la_red_pct")
q = O["comprobaciones"]; R.update({"comp.dif45": q["dif_maxima_con_script_45_pp"], "comp.n45": q["sitios_comparados"], "comp.r_med": q["correlacion_3h_medida_media"], "comp.r_sim": q["correlacion_3h_simulada_media"], "comp.pares": q["pares"]})
for a, b, s in (("Miconia", "Santa Rosa", "ms"), ("Miconia", "Evolución", "me"), ("Evolución", "Miconia", "em")): R[f"comp.{s}"], R[f"comp.{s}_n"] = q[f"1 h ≥30 mm en {a}: también en {b} (medido)"]
R["comp.ms_sim"], R["comp.me_sim"] = q["1 h ≥30 mm en Miconia: también en Santa Rosa (simulado, %)"], q["1 h ≥30 mm en Miconia: también en Evolución (simulado, %)"]
for h in (1, 3, 6, 24): a = EST[f"fuerte_{h}h"]; R[f"km.{h}"], R[f"km.{h}_lo"], R[f"km.{h}_hi"] = a["km_r05"], *a["km_r05_ic90"]
for n in e3.index:
    s = {"La Cascada": "lc", "Bellavista": "be", "Tomás de Berlanga": "tb", "El Cascajo": "ec", "Santa Rosa": "sr", "Occidente": "oc", "El Bosque y Miramar": "bm", "Las Acacias (Puerto Ayora)": "ac"}[n]
    R.update({f"cu.{s}.area": e3.area_km2[n], f"cu.{s}.err": e3.varianza_sin_explicar_pct[n], f"cu.{s}.err_lo": e3.ic90_lo[n], f"cu.{s}.err_hi": e3.ic90_hi[n], f"cu.{s}.mm_lo": e3.real_lo90_mm[n], f"cu.{s}.mm_hi": e3.real_hi90_mm[n], f"cu.{s}.err_ii": e3b.varianza_sin_explicar_pct[n], f"cu.{s}.perd": pc[n][0]})
    for w in "ABC": R[f"cu.{s}.peso{w}"] = 100 * O["pesos"][w]["cuencas"][n]
v = VAL["validacion_cruzada"]; R.update({"vc.grupo_n": v["3h, sin un grupo"]["n_alto"], "vc.grupo_visto": v["3h, sin un grupo"]["alto_visto"], "vc.una_n": v["3h, sin una estación"]["n_alto"], "vc.una_visto": v["3h, sin una estación"]["alto_visto"]})
AN = O["cuencas_anidadas_pct"]; R.update({"an.be_lc": AN["Bellavista dentro de La Cascada"], "an.be_tb": AN["Bellavista dentro de Tomás de Berlanga"], "an.tb_lc": AN["Tomás de Berlanga dentro de La Cascada"]})
cl = pd.Series([c["properties"]["clase"] for c in C.values()]).value_counts(); R.update({"cand.total": len(C), "cand.cumple": cl["cumple con evidencia"], "cand.probable": cl["probable"], "cand.sin": cl["sin verificar"], "cand.no": cl["no cumple"]})
for l in "ST":
    for z in O["zonas_primer_equipo"]:
        if z["lista"] == LISTA[l]: R[f"zona.{l}.{z['zona'].split(' (')[0]}.var"], R[f"zona.{l}.{z['zona'].split(' (')[0]}.avi"] = z["eficiencia_media_varianza"], z["eficiencia_media_avisos"]
cal = pd.read_csv(P.DATOS / "calidad_estaciones.csv").set_index("estacion"); R["cal.manzanillo"] = cal.cobertura_pct["manzanillo_espol"]
R = {k: (v if isinstance(v, str) or v is None else round(float(v), 2)) for k, v in R.items()}
fu = {"esc, ind, acc, fal, lat, real, con, comp, zona, n": "local/optimizacion.json (script 49)", "km": "datos/estructura.json (script 43)", "cu": "datos/error_por_cuenca.csv (script 45) y local/optimizacion.json", "vc": "datos/valor_informacion.json (script 45)", "cand, sit": "local/capas/candidatos_clasificados.geojson (script 48)", "cal": "datos/calidad_estaciones.csv (script 42)"}
(LOC / "cifras_estudio.json").write_text(json.dumps({"_nota": "Cifras del estudio. S = lista con servicios (cumple o probable); T = todos los sitios; i = red segura; ii = más Los Guayabillos y Pikaia; A, B, C = pesos de las cuencas; var = % de varianza que se quita; avi = % de avisos perdidos que se evita; antes/desp = avisos perdidos (%). Índices del modelo, no probabilidades.", "_fuentes": fu, "cifras": R}, ensure_ascii=False, indent=1)); print("cifras", len(R))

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
pos = {"Los Guayabillos": (-7, -9, "right"), "Pikaia Lodge (en instalación)": (7, 0, "left"), "Cerro Crocker": (0, 11, "center"), "Santa Rosa": (-7, 6, "right"), "Miconia (parte alta)": (0, -11, "center"), "El Manzanillo – ESPOL": (-7, 0, "right"), "EPMAPASC – ESPOL": (-7, 4, "right")}
for f in red:
    p = f["properties"]; x, y = f["geometry"]["coordinates"]
    if y > -.58: continue
    s = SIM[p["estado"]]; ax.plot(x, y, ls="", ms=10, mew=1.6, zorder=8, **s); vis[p["estado"] if p["estado"] != "nueva" else "intermitente"] = s
    if p["nombre"] in pos: etiqueta(ax, x, y, f"{p['nombre'].split(' (')[0].split(' – ')[0]} · {p['cota_m']} m", *pos[p["nombre"]][:2], pos[p["nombre"]][2])
etiqueta(ax, -90.300, -.7475, "Costa: Evolución y Casa Marina miden;\nINAMHI M0191 a ratos; IERSE nueva;\ndos más, caídas", -52, -20, "right", fs=7.5)
etiqueta(ax, -90.300, -.715, "Cuenca de\nLa Cascada", 8, 0, fs=8.5, fontweight="bold"); ax.text(-90.443, -.59, "Fuera del mapa: Militar (canal de Itabaca), mide.", fontsize=7.5, color=GRIS)
nom = {"segura": "Mide con seguridad", "por confirmar": "Recuperada, por confirmar", "en instalación": "En instalación", "intermitente": "Intermitente o nueva", "dañada": "Dañada", "caída": "Sin datos"}
ax.legend([plt.Line2D([], [], ls="", ms=9, mew=1.6, **vis[k]) for k in nom if k in vis], [nom[k] for k in nom if k in vis], loc="upper center", bbox_to_anchor=(.5, -.01), ncol=3, fontsize=8.5, frameon=False); fig.savefig(P.FIG / "mapa_red.png"); plt.close(fig)

# mapa de la recomendación, sobre el valor de información
ROJOS = LinearSegmentedColormap.from_list("rojos", ["#ffffff", "#fbd9da", "#f3a3a6", "#e6666b"]); G = pd.read_csv(P.DATOS / "valor_informacion_malla_500m.csv")
fig, ax = plt.subplots(figsize=(8.4, 7.4)); base(ax, cotas=False); g = G[(G.voi_pct > 3) & G.lon.between(-90.45, -90.23)]
s_ = ax.scatter(g.lon, g.lat, c=g.voi_pct, cmap=ROJOS, vmin=0, vmax=42, marker="s", s=92, lw=0, zorder=1.5, alpha=.8)
for f in red:
    if f["properties"]["estado"] == "segura" and f["geometry"]["coordinates"][1] < -.58: ax.plot(*f["geometry"]["coordinates"], "o", ms=6, mfc="#8a8a8a", mec="white", zorder=6)
off, COR = A_["mapa_posicion"], A_["mapa_nombre"]
for q in rec:
    p = q["properties"]; x, y = q["geometry"]["coordinates"]
    if p["lista"].startswith("rec"):
        f5 = p["orden"] <= 5; ax.plot(x, y, "o", ms=17 if f5 else 12, mfc=ROJO if f5 else "white", mec="white" if f5 else ROJO, mew=1.4, zorder=10); ax.text(x, y - .0002, str(p["orden"]), color="white" if f5 else ROJO, ha="center", va="center", fontsize=9 if f5 else 7.5, fontweight="bold", zorder=11); etiqueta(ax, x, y, COR[p["id"]], *off[p["id"]], fs=8 if f5 else 7)
for i, t in A_["zonas_sin_verificar"]: x, y = C[i]["geometry"]["coordinates"]; ax.plot(x, y, "s", ms=13, mfc="white", mec=NEGRO, mew=1.4, zorder=9); ax.text(x, y - .0002, t, ha="center", va="center", fontsize=8.5, fontweight="bold", zorder=11)
x, y = C["media_luna"]["geometry"]["coordinates"]; ax.plot(x, y, "^", ms=11, mfc="white", mec=NEGRO, mew=1.2, zorder=9); etiqueta(ax, x, y, "Media Luna\n(fuera del requisito)", 0, 17, "center", fs=7)
cb = fig.colorbar(s_, ax=ax, shrink=.5, pad=.01); cb.set_label("Varianza de la lluvia que quitaría un equipo (%)", fontsize=8); cb.outline.set_visible(False); cb.ax.tick_params(labelsize=8)
L = [plt.Line2D([], [], ls="", marker="o", ms=11, mfc=ROJO, mec="white"), plt.Line2D([], [], ls="", marker="o", ms=9, mfc="white", mec=ROJO), plt.Line2D([], [], ls="", marker="s", ms=9, mfc="white", mec=NEGRO), plt.Line2D([], [], ls="", marker="o", ms=6, mfc="#8a8a8a", mec="white")]
ax.legend(L, ["Orden recomendado, 1 a 5", "6 a 8: aportan muy poco", A_["leyenda_zonas"], "Pluviómetro que mide hoy"], loc="upper center", bbox_to_anchor=(.5, -.01), ncol=2, fontsize=8, frameon=False); fig.savefig(P.FIG / "mapa_recomendacion.png"); plt.close(fig)

# compromiso entre los dos criterios: cada sitio solo, con el frente de los no dominados; y el frente con 1, 2 y 3 equipos
def frente(p): return [q for q in sorted(p, reverse=True) if not any(o[0] >= q[0] and o[1] >= q[1] and o != q for o in p)]
fig, axs = plt.subplots(1, 2, figsize=(11, 5)); ax = axs[0]; ax.grid(color=REJA, lw=.7); pts = {}
for i, q in O["individuales"].items():
    x, y = q["i"]["varianza_pct"][0], q["i"]["perdidos_reduce_pct"][0]; c = C[i]["properties"]["clase"]; s = "S" if c in ("cumple con evidencia", "probable") else ("N" if i == "media_luna" else "T"); pts.setdefault(s, []).append((x, y))
    ax.plot(x, y, "^" if s == "N" else "o", ms=8, mfc={"S": ROJO, "N": "white", "T": "#8f8f8f"}[s], mec=NEGRO if s == "N" else "white", mew=1, zorder=4 if s == "S" else 3)
fr = frente(pts["S"] + pts["T"]); ax.plot(*zip(*fr), color=NEGRO, lw=1.4, zorder=2)
for i, (dx, dy, ha, n) in A_["etiquetas_compromiso"]["i"].items(): etiqueta(ax, O["individuales"][i]["i"]["varianza_pct"][0], O["individuales"][i]["i"]["perdidos_reduce_pct"][0], n, dx, dy, ha, fs=7.8)
bal = O["individuales"]["aeropuerto_baltra"]["i"]["perdidos_reduce_pct"][0]; ax.axhline(bal, color=NEGRO, lw=1, ls=":"); ax.text(46, bal - 1, "un equipo en Baltra, que no mide estas cuencas", fontsize=7.5, ha="right", va="top", color=GRIS)
ax.set_title("Un equipo nuevo, sitio por sitio"); ax.set(xlabel="Varianza que quita (%)", ylabel="Avisos perdidos que evita (%)", xlim=(-2, 47), ylim=(0, 60))
FC = pd.read_csv(LOC / "frente_compromiso.csv"); FC = FC[(FC.red == "i") & (FC.peso == "A") & (FC.equipos <= 3)]; ax = axs[1]; ax.grid(color=REJA, lw=.7)
for l, col, mk in (("con servicios", ROJO, "o"), ("todos", GRIS, "s")):
    for k, g in FC[FC.lista == l].groupby("equipos"):
        g = g.sort_values("reduce_varianza_pct"); ax.plot(g.reduce_varianza_pct, g.reduce_perdidos_pct, color=col, marker=mk, ms=8, mec="white", lw=1.6); f_ = g.iloc[-1]; ax.annotate(f"{k} equipo" + ("s" if k > 1 else ""), (f_.reduce_varianza_pct, f_.reduce_perdidos_pct), (9, -3), textcoords="offset points", fontsize=8.5)
ax.set_title("El mejor compromiso posible con 1, 2 y 3 equipos"); ax.set(xlabel="Varianza que quita (%)", xlim=(30, 72), ylim=(38, 82))
fig.legend([plt.Line2D([], [], ls="", marker="o", ms=8, mfc=ROJO, mec="white"), plt.Line2D([], [], ls="", marker="o", ms=8, mfc="#8f8f8f", mec="white"), plt.Line2D([], [], ls="", marker="^", ms=8, mfc="white", mec=NEGRO), plt.Line2D([], [], color=NEGRO, lw=1.4)], ["Con servicios (evidencia o probable)", "Todos o sin verificar", "No cumple el requisito", "Frente: ningún otro sitio gana en los dos"], loc="lower center", ncol=4, frameon=False, fontsize=8.5, bbox_to_anchor=(.5, -.05)); fig.tight_layout(); fig.savefig(P.FIG / "compromiso.png"); plt.close(fig)

# acciones frente a un pluviómetro nuevo, todo desde la regla vigente
fila = [("Todas las acciones juntas", O["acciones"][ACC["todas"]], 0), ("Los Guayabillos: confirmarla y devolverla", O["acciones"][ACC["guaya"]], 0), ("Pikaia: terminar la instalación", O["acciones"][ACC["pikaia"]], 0), ("Cerro Crocker: reparar", O["acciones"][ACC["crocker"]], 0), ("Miconia y EPMAPASC: añadirlas a la regla", O["acciones"][ACC["mic_epma"]], 0), ("El Manzanillo: estabilizar", O["acciones"][ACC["manza"]], 0), ("INAMHI M0191: asegurar", O["acciones"][ACC["m0191"]], 0)] + [(n, O["individuales"][i]["vigente"], 1) for n, i in A_["nuevos"]] + [("Un equipo en Baltra (control: no aporta)", O["individuales"]["aeropuerto_baltra"]["vigente"], 1)]
fig, axs = plt.subplots(1, 3, figsize=(12, 5), sharey=True)
for ax, c, t in zip(axs, ("varianza_pct", "perdidos_reduce_pct", "perdidos_igual_reduce_pct"), ("Varianza que quita (%)", "Avisos perdidos que evita (%),\numbral vigente", "Avisos perdidos que evita (%),\na igual tasa de falsas alarmas")):
    ax.grid(axis="x", color=REJA, lw=.7)
    for y, (n, o, nue) in enumerate(fila[::-1]):
        y += 0 if nue else .5; v, lo, hi = o[c]; col = ROJO if nue else NEGRO; ax.plot([lo, hi], [y, y], color=col, lw=2.2, alpha=.45, solid_capstyle="round"); ax.plot(v, y, "o" if nue else "s", ms=8, color=col, mec="white"); ax.text(max(v, hi) + 2, y, "0" if abs(v) < .5 else coma(v).replace("-", "−"), va="center", fontsize=8.5)
    ax.axvline(0, color="#9a9a9a", lw=.8, zorder=0); ax.axhline(4.75, color="#bdbdbd", lw=.8, ls=":"); ax.set_title(t); ax.set_xlim(-20, 95); ax.set_yticks([y + (0 if q[2] else .5) for y, q in enumerate(fila[::-1])], [q[0] for q in fila[::-1]]); ax.tick_params(axis="y", length=0); ax.spines["left"].set_visible(False)
fig.legend([plt.Line2D([], [], marker="s", color=NEGRO, ms=8, mec="white"), plt.Line2D([], [], marker="o", color=ROJO, ms=8, mec="white")], ["Acción con equipos que ya existen o están comprometidos", "Un pluviómetro nuevo"], loc="lower center", ncol=2, frameon=False, fontsize=9, bbox_to_anchor=(.55, -.06)); fig.tight_layout(); fig.savefig(P.FIG / "acciones.png"); plt.close(fig)

# rendimiento por número de equipos: con el umbral vigente y a igual tasa de falsas alarmas
fig, axs = plt.subplots(1, 2, figsize=(10.5, 4), sharey=True)
for ax, c, t in zip(axs, ("v", "ig"), ("Con el umbral vigente (más falsas alarmas)", "A igual tasa de falsas alarmas")):
    ax.grid(axis="y", color=REJA, lw=.7)
    for l, col, mk, n in (("S", ROJO, "o", "Sitios con servicios"), ("T", GRIS, "s", "Todos, si se verifican")):
        x = (0,) + KS; y = [A0(l, 1)["perdidos_antes_pct"]] + [A0(l, k)["perdidos_despues_pct"] if c == "v" else A0(l, k)["perdidos_igual_falsas_pct"][1] for k in KS]; ax.plot(x, y, color=col, lw=2, marker=mk, ms=8, mec="white", label=n)
        for k in ((0, 1, 3, 8) if l == "S" else (3, 8)): ax.annotate(coma(y[x.index(k)]), (k, y[x.index(k)]), (0, 9 if l == "S" else -15), textcoords="offset points", ha="center", fontsize=8.5)
    ax.set_title(t); ax.set(xlabel="Pluviómetros nuevos", xticks=(0,) + KS, ylim=(-3, 48))
axs[0].set_ylabel("Avisos perdidos (%)"); axs[0].legend(frameon=False, fontsize=9); fig.tight_layout(); fig.savefig(P.FIG / "rendimiento.png"); plt.close(fig)

# fallos
fs_ = [("Regla vigente", "vigente"), ("Red segura, regla ampliada", "i"), ("+ 1 equipo nuevo", "S1|i"), ("+ 2 equipos nuevos", "S2|i"), ("+ 3 equipos nuevos", "R3|i"), ("Con Los Guayabillos y Pikaia", "ii"), ("Lo anterior + 1 equipo nuevo", "S1|ii"), ("Lo anterior + 3 equipos nuevos", "R3|ii")]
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
    for t, h in refs: ax.axvline(pd.Timestamp(h), color=ROJO, lw=1.6); ax.text(pd.Timestamp(h), len(orden) - .35, t, fontsize=8, ha="right" if "Loma" in t else "center", color=NEGRO)
    ax.set_xlim(pd.Timestamp(a), pd.Timestamp(b)); ax.set_ylim(-.6, len(orden) - .1); ax.set_yticks(range(len(orden)), orden); ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%H:%M")); ax.set_xlabel(f"{e}, hora de Galápagos"); ax.tick_params(axis="y", length=0)
fig.tight_layout(); fig.savefig(P.FIG / "eventos_reales.png"); plt.close(fig); print("figuras listas")
