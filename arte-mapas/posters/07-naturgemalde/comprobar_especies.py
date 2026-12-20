# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Comprueba especies.tsv: sin duplicados, nombre reconocido por GBIF y registros en la ventana de Santa Cruz."""
import csv
import json
import time
import urllib.parse
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

VENTANA = "POLYGON((-90.56 -0.80,-90.16 -0.80,-90.16 -0.47,-90.56 -0.47,-90.56 -0.80))"
API = "https://api.gbif.org/v1/"


def pide(ruta):
    for intento in range(7):
        try:
            with urllib.request.urlopen(urllib.request.Request(API + ruta, headers={"User-Agent": "species-check/1.0"}), timeout=40) as r:
                return json.load(r)
        except OSError:
            if intento == 6:
                raise
            time.sleep(3 * 2 ** intento)      # GBIF limita la frecuencia


def revisa(n):
    m = pide("species/match?strict=true&name=" + urllib.parse.quote(n))
    if "usageKey" not in m:
        return n, "SIN COINCIDENCIA", 0
    clave = m.get("acceptedUsageKey", m["usageKey"])
    o = pide(f"occurrence/search?limit=0&taxonKey={clave}&geometry={urllib.parse.quote(VENTANA)}")
    return n, m.get("species", ""), o["count"]


with open(Path(__file__).with_name("especies.tsv"), encoding="utf8") as f:
    nombres = [q["nombre"] for q in csv.DictReader(f, delimiter="\t")]
print(len(nombres), "nombres; repetidos:", [n for n, k in Counter(nombres).items() if k > 1])
with ThreadPoolExecutor(2) as ex:
    for n, acepta, cuantos in ex.map(revisa, nombres):
        nota = "" if acepta == n else f"  (GBIF: {acepta})"
        print(f"{cuantos:6d}  {n}{nota}")
