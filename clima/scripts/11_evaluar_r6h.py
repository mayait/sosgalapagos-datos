#!/usr/bin/env python3
# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""¿Aporta algo una ventana de 6 horas (R6h) a la regla del nivel de lluvia? Contraste con la lluvia medida.

Usa el ZIP público del clima y las mismas funciones de replicar/nivel.py (pesos, estaciones dañadas, cobertura, humedad
previa, persistencia de 8 h). Evalúa cada zona cada 5 min en toda su historia y compara la regla vigente (1, 3, 24 y 72 h)
con la misma regla más un umbral de 6 h, barriendo ese umbral:
  - en los eventos con inundación conocida: a qué hora se llega a cada nivel, con y sin R6h;
  - en el resto: cuántos episodios y cuántas horas de más pasarían a cada nivel solo por R6h.

Lo que hay que tener presente:
  - La Cascada tiene DOS desbordamientos con hora conocida. No hay estadística posible: es un contraste, no una calibración.
  - «Sin inundación» quiere decir «sin inundación CONOCIDA»: nadie llevó un registro sistemático (issue #80).
  - Hasta abril de 2026 solo hay una estación (Evolución, en la costa): esa parte no representa la red de hoy.
  - Cota de la regla «basta superar uno»: R6h solo añade avisos si U3h < U6h < mín(U24h, 2·U3h). Si U6h ≥ 2·U3h, una de las
    dos mitades de 3 h ya pasó U3h; si U6h ≥ U24h, R24h salta antes.

Uso (desde clima/):  python3 -I scripts/11_evaluar_r6h.py [--zip RUTA] [--propuesta docs/propuesta_umbrales_r6h.json]
Salidas: eventos/evaluacion_r6h/{episodios.csv, barrido.csv, resumen.json}
Modelo propio y preliminar, no es una alerta oficial.
"""
import argparse
import csv
import datetime as dt
import importlib.util
import json
from pathlib import Path

AQUI = Path(__file__).resolve().parent.parent
SALIDA = AQUI / "eventos" / "evaluacion_r6h"
spec = importlib.util.spec_from_file_location("nivel", AQUI / "replicar" / "nivel.py")
N = importlib.util.module_from_spec(spec)
spec.loader.exec_module(N)

UTC, GAL = N.UTC, dt.timedelta(hours=-6)
CLAVES = ("R1h", "R3h", "R6h", "R24h", "R72h")
NIVELES = ("medio", "alto", "muy alto")
DESDE = dt.datetime(2024, 8, 15, tzinfo=UTC)
SEPARACION_H = 24            # dos episodios son distintos si pasan 24 h sin llegar a «medio»
# Inundaciones conocidas. «hora» (UTC) solo donde se sabe; «nivel_real» es lo que pasó, según la coordinación.
EVENTOS = {
    "la-cascada": [
        dict(id="2026-10-30", hora="2026-10-31T03:20:00Z", desde="2026-10-30T12:00:00Z", que="desbordamiento (informe de La Cascada)"),
        dict(id="2026-11-21", hora="2026-11-21T11:00:00Z", desde="2026-11-20T12:00:00Z", que="desbordamiento, hora aproximada (reporte de campo)")],
    "santa-cruz-alta": [
        dict(id="2026-11-15", hora=None, desde="2026-11-13T12:00:00Z", hasta="2026-11-16T06:00:00Z", que="inundación por saturación; sin hora exacta"),
        dict(id="2026-11-21", hora="2026-11-21T11:00:00Z", desde="2026-11-20T12:00:00Z", que="inundación de la parte alta, hora aproximada")],
    "san-cristobal": [
        dict(id="2026-11-12", hora="2026-11-12T16:00:00Z", desde="2026-11-12T00:00:00Z", que="nivel medio: ~15 cm frente a la USFQ (pico 10:00–11:00)")],
}
# Días con huellas o reportes que impiden contarlos como «sin inundación»
DUDOSOS = {"la-cascada": {"2026-11-02": "huellas del 30-oct y del 2-nov en las ortofotos (PR 149), no separables"}}
BARRIDO = {"la-cascada": {"medio": (32.5, 35, 37.5, 40, 45), "alto": (65, 70, 75, 80, 85, 90, 95), "muy alto": (95, 100, 105, 110, 115, 120, 125, 130, 135, 140)},
           "san-cristobal": {"medio": (40, 45, 50, 55, 60, 65), "alto": (105, 110, 115, 120, 125, 130, 140, 150), "muy alto": (150, 165, 180, 195, 210)}}
BARRIDO["santa-cruz-alta"] = BARRIDO["la-cascada"]


def umbrales(regla, zona, nivel):
    return dict((zona.get("umbrales") or {}).get(nivel) or next(n["si_alguno"] for n in regla["niveles"] if n["nivel"] == nivel))


def serie(D, zona, desde, hasta):
    filas, t = [], desde
    while t <= hasta:
        nivel, R, P5d, factor, validas, _ = N.evaluar(D, zona, t)
        if nivel is not None:
            filas.append((t, R, P5d, factor, len(validas)))
        t += dt.timedelta(minutes=N.PASO_MIN)
    return filas


def supera(fila, u):
    _, R, _, f, _ = fila
    return any(R[k] >= v * (1.0 if k == "R72h" else f) for k, v in u.items())


def episodios(S, u):
    """Tramos en que la regla con umbrales u está encendida; se unen si los separan menos de SEPARACION_H."""
    out = []
    for fila in S:
        if supera(fila, u):
            if out and fila[0] - out[-1]["fin"] <= dt.timedelta(hours=SEPARACION_H):
                out[-1]["fin"] = fila[0]
            else:
                out.append(dict(inicio=fila[0], fin=fila[0]))
    return out


def horas_encendida(S, u, persistencia_h):
    """Horas con el nivel mostrado (persistencia incluida)."""
    total, hasta = 0, None
    for fila in S:
        if supera(fila, u):
            hasta = fila[0] + dt.timedelta(hours=persistencia_h)
        total += hasta is not None and fila[0] <= hasta
    return total * N.PASO_MIN / 60


def primera(S, u, desde, hasta):
    return next((f[0] for f in S if desde <= f[0] <= hasta and supera(f, u)), None)


def local(t):
    return (t + GAL).strftime("%Y-%m-%d %H:%M") if t else None


def main():
    a = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    a.add_argument("--zip")
    a.add_argument("--propuesta", default=str(AQUI / "docs" / "propuesta_umbrales_r6h.json"))
    o = a.parse_args()
    z = N.abrir_zip(o.zip)
    ultimo = max(n for n in z.namelist() if n.startswith("mediciones/"))
    hasta = max(N.fecha(f["ts_utc"]) for f in N.leer_csv(z, ultimo) if f["variable"] == "lluvia_mm")
    D = N.Datos(z, DESDE, hasta)
    regla, pers = D.regla, D.regla["persistencia_horas"]
    prop = json.loads(Path(o.propuesta).read_text())["umbrales_r6h"] if Path(o.propuesta).exists() else {}
    res = dict(nota="Lluvia medida por estaciones; el nivel es la estimación preliminar de SOS Galápagos, no una alerta oficial. Horas de Galápagos (UTC−6).",
               datos_hasta=N.iso(hasta), zonas={})
    F_ep, F_ba = [], []
    for zona in regla["zonas"]:
        zid = zona["id"]
        if zid not in EVENTOS:
            continue
        S = serie(D, zona, DESDE, hasta)
        base = {nv: umbrales(regla, zona, nv) for nv in NIVELES}
        evs = [dict(e, _desde=N.fecha(e["desde"]), _hasta=N.fecha(e["hora"] or e["hasta"])) for e in EVENTOS[zid]]

        def evento_de(ep):
            for e in evs:
                if ep["inicio"] <= e["_hasta"] + dt.timedelta(hours=12) and ep["fin"] >= e["_desde"]:
                    return e["id"]
            return ""
        # episodios de «medio» o más con la regla vigente: máximos en cada ventana
        for ep in episodios(S, base["medio"]):
            tramo = [f for f in S if ep["inicio"] <= f[0] <= ep["fin"]]
            m = {k: max(f[1][k] for f in tramo) for k in CLAVES}
            nivel = next((nv for nv in reversed(NIVELES) if any(supera(f, base[nv]) for f in tramo)), "")
            dia = local(ep["inicio"])[:10]
            duda = next((v for d, v in DUDOSOS.get(zid, {}).items() if local(ep["inicio"])[:10] <= d <= local(ep["fin"])[:10]), "")
            F_ep.append(dict(zona=zid, inicio=local(ep["inicio"]), fin=local(ep["fin"]), **m, razon_R6h_R3h=round(m["R6h"] / max(m["R3h"], 0.1), 2),
                             P5d_max=max((f[2] or 0) for f in tramo), factor_min=min(f[3] for f in tramo), estaciones_max=max(f[4] for f in tramo),
                             nivel_vigente=nivel, inundacion_conocida=evento_de(ep), duda=duda))
        rz = dict(evaluaciones=len(S), con_dos_o_mas_estaciones=sum(f[4] >= 2 for f in S), desde=local(S[0][0]), niveles={}, eventos={})
        for nv in NIVELES:
            eb, hb = episodios(S, base[nv]), horas_encendida(S, base[nv], pers)
            u3, u24 = base[nv]["R3h"], base[nv]["R24h"]
            rz["niveles"][nv] = dict(umbrales_vigentes=base[nv], rango_util_R6h=[u3, min(u24, 2 * u3)], episodios=len(eb), horas=round(hb, 1),
                                     episodios_sin_inundacion_conocida=sum(not evento_de(e) for e in eb))
            for u6 in sorted({*BARRIDO[zid][nv], *([prop[zid][nv]] if zid in prop else [])}):
                u = {**base[nv], "R6h": u6}
                en = episodios(S, u)
                nuevos = [e for e in en if not any(b["inicio"] <= e["fin"] and b["fin"] >= e["inicio"] for b in eb)]
                fila = dict(zona=zid, nivel=nv, R6h=u6, propuesto="sí" if prop.get(zid, {}).get(nv) == u6 else "", episodios=len(en), episodios_nuevos=len(nuevos),
                            episodios_nuevos_sin_inundacion_conocida=sum(not evento_de(e) for e in nuevos),
                            inicio_nuevos=" · ".join(local(e["inicio"]) for e in nuevos), horas_extra=round(horas_encendida(S, u, pers) - hb, 1))
                for e in evs:
                    antes, despues = primera(S, base[nv], e["_desde"], e["_hasta"]), primera(S, u, e["_desde"], e["_hasta"])
                    fila[f"minutos_ganados_{e['id']}"] = (None if despues is None else "nuevo" if antes is None else round((antes - despues).total_seconds() / 60))
                F_ba.append(fila)
        for e in evs:
            tramo = [f for f in S if e["_desde"] <= f[0] <= e["_hasta"]]
            d = dict(que=e["que"], hora_inundacion=local(N.fecha(e["hora"])) if e["hora"] else None,
                     maximos_hasta_la_inundacion={k: max(f[1][k] for f in tramo) for k in CLAVES}, primera_vez={})
            for nv in NIVELES:
                fila = {}
                for nombre, u in (("vigente", base[nv]), *((("con_R6h", {**base[nv], "R6h": prop[zid][nv]}),) if zid in prop else ()),
                                  *((k, {k: v}) for k, v in base[nv].items()), *((("R6h", {"R6h": prop[zid][nv]}),) if zid in prop else ())):
                    t = primera(S, u, e["_desde"], e["_hasta"])
                    fila[nombre] = None if t is None else dict(hora=local(t), **({"horas_antes": round((N.fecha(e["hora"]) - t).total_seconds() / 3600, 2)} if e["hora"] else {}))
                d["primera_vez"][nv] = fila
            rz["eventos"][e["id"]] = d
        res["zonas"][zid] = rz
        print(zid, "lista", flush=True)
    SALIDA.mkdir(parents=True, exist_ok=True)
    for nombre, filas in (("episodios.csv", F_ep), ("barrido.csv", F_ba)):
        cols = list(dict.fromkeys(k for f in filas for k in f))
        with open(SALIDA / nombre, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=cols)
            w.writeheader()
            w.writerows(filas)
    (SALIDA / "resumen.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
