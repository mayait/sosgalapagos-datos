# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Orquestador principal de «15 · Cuatro vistas»: separación vectorial, impresión A2/A3, vistas y recortes."""

from __future__ import annotations
import os

import argparse
import gc
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from PIL import Image

from imprimir import FUENTE_DEFAULT, imprimir_lamina
from montar import extraer_recorte_100, guardar_cuatro_juntas, guardar_hoja_de_contacto
from paletas import RECETAS_V1
from separar import separar_escena

ENTREGA_DEFAULT = Path(os.environ.get("ENTREGAS", "entregas") + "/posters/15-cuatro-vistas")
PLANCHAS_CACHE = Path(
    os.environ.get("ARTE_TRABAJO", "trabajo") + "/planchas"
)

ESCENAS_ORDEN = ["01_alba", "02_mediodia", "03_garua", "04_noche"]
NOMBRES_SALIDA_V1 = {
    "01_alba": "v1-01-alba-leon-dormido",
    "02_mediodia": "v1-02-mediodia-bartolome",
    "03_garua": "v1-03-garua-santa-cruz",
    "04_noche": "v1-04-noche-fernandina",
}
NOMBRES_SALIDA_V2 = {
    "01_alba": "v2-01-leon-dormido-alba",
    "02_mediodia": "v2-02-leon-dormido-mediodia",
    "03_garua": "v2-03-leon-dormido-garua",
    "04_noche": "v2-04-leon-dormido-noche",
}
NOMBRES_SALIDA_V3 = {
    "01_alba": "v3-01-aizuri-alba-leon-dormido",
    "02_mediodia": "v3-02-aizuri-mediodia-bartolome",
    "03_garua": "v3-03-aizuri-garua-santa-cruz",
    "04_noche": "v3-04-aizuri-noche-fernandina",
}

FUENTES_ELEGIDAS = {
    "01_alba": "01_alba_leon_dormido_b.jpg",
    "02_mediodia": "02_mediodia_bartolome_final.jpg",
    "03_garua": "03_garua_santa_cruz_b.jpg",
    "04_noche": "04_noche_fernandina_final.jpg",
}


def asegurar_planchas(escenas: list[str], dir_entrega: Path, dir_planchas: Path, forzar: bool = False) -> None:
    dir_gen = dir_entrega / "generadas"
    for esc in escenas:
        src = dir_gen / FUENTES_ELEGIDAS[esc]
        if not src.exists():
            raise FileNotFoundError(f"Falta la ilustración base de {esc}: {src}")
        t0 = time.time()
        separar_escena(src, dir_planchas / esc, esc, RECETAS_V1[esc], forzar=forzar)
        print(f"[separar] {esc} listo en {time.time() - t0:.1f}s", flush=True)


def construir_v1(dir_entrega: Path, dir_planchas: Path, escenas: list[str], tamanos: list[str]) -> None:
    dir_master = dir_entrega / "master"
    rutas_a2 = []
    for esc in escenas:
        for tam in tamanos:
            t0 = time.time()
            base = dir_master / NOMBRES_SALIDA_V1[esc]
            _, files = imprimir_lamina(dir_planchas / esc, esc, "v1", tam, base)
            print(f"[v1] {esc} {tam} en {time.time() - t0:.1f}s -> {files['tif'].name}", flush=True)
            if tam == "A2":
                rutas_a2.append(files["tif"])
            gc.collect()
    if len(rutas_a2) == 4:
        guardar_cuatro_juntas(
            rutas_a2,
            dir_entrega / "v1-serie-completa.png",
            base_master=dir_master / "v1-serie-completa-cuatro-juntas",
        )
        # Recortes al 100 % del máster A2 (1500 x 1000 px)
        rec = dir_entrega / "recortes"
        # Línea fina: tortuga y helechos de Santa Cruz (o peñón)
        extraer_recorte_100(rutas_a2[2], 2480, 5050, rec / "v1-01-linea-fina.png")
        # Color y textura bokashi: horizonte y reflejos de León Dormido / Bartolomé
        extraer_recorte_100(rutas_a2[1], 2480, 4450, rec / "v1-02-color-textura.png")
        # Texto pequeño y emblema en el margen de León Dormido
        extraer_recorte_100(rutas_a2[0], 3950, 6520, rec / "v1-03-texto-pequeno.png")
        print("[v1] Vista conjunta y recortes al 100 % listos.", flush=True)


def construir_v2(dir_entrega: Path, dir_planchas: Path, tamanos: list[str]) -> None:
    """Versión 2: mismas planchas de León Dormido impresas en las cuatro luces (sin generar más imágenes)."""
    dir_master = dir_entrega / "master"
    rutas_a2 = []
    for hora in ESCENAS_ORDEN:
        for tam in tamanos:
            t0 = time.time()
            base = dir_master / NOMBRES_SALIDA_V2[hora]
            _, files = imprimir_lamina(dir_planchas / "01_alba", "01_alba", "v2", tam, base, hora_v2=hora)
            print(f"[v2] {hora} {tam} en {time.time() - t0:.1f}s -> {files['tif'].name}", flush=True)
            if tam == "A2":
                rutas_a2.append(files["tif"])
            gc.collect()
    if len(rutas_a2) == 4:
        guardar_cuatro_juntas(
            rutas_a2,
            dir_entrega / "v2-mismas-planchas-cuatro-horas.png",
            base_master=dir_master / "v2-mismas-planchas-cuatro-juntas",
        )
        rec = dir_entrega / "recortes"
        # Línea fina en los peñones (Mediodía)
        extraer_recorte_100(rutas_a2[1], 2200, 2900, rec / "v2-01-linea-fina.png")
        # Color y textura bokashi lunar + reflejos (Noche)
        extraer_recorte_100(rutas_a2[3], 3100, 1850, rec / "v2-02-color-textura.png")
        # Título a lápiz en el margen (Garúa)
        extraer_recorte_100(rutas_a2[2], 1150, 6520, rec / "v2-03-texto-pequeno.png")
        print("[v2] Vista conjunta y recortes al 100 % listos.", flush=True)


def construir_v3(dir_entrega: Path, dir_planchas: Path, escenas: list[str], tamanos: list[str]) -> None:
    """Versión 3: aizuri-e (índigo solo), las cuatro escenas impresas solo en azules #2F4A63."""
    dir_master = dir_entrega / "master"
    rutas_a2 = []
    for esc in escenas:
        for tam in tamanos:
            t0 = time.time()
            base = dir_master / NOMBRES_SALIDA_V3[esc]
            _, files = imprimir_lamina(dir_planchas / esc, esc, "v3", tam, base)
            print(f"[v3] {esc} {tam} en {time.time() - t0:.1f}s -> {files['tif'].name}", flush=True)
            if tam == "A2":
                rutas_a2.append(files["tif"])
            gc.collect()
    if len(rutas_a2) == 4:
        guardar_cuatro_juntas(
            rutas_a2,
            dir_entrega / "v3-aizuri-e-indigo.png",
            base_master=dir_master / "v3-aizuri-e-cuatro-juntas",
        )
        rec = dir_entrega / "recortes"
        extraer_recorte_100(rutas_a2[3], 2450, 5200, rec / "v3-01-linea-fina.png")
        extraer_recorte_100(rutas_a2[0], 2480, 4450, rec / "v3-02-color-textura.png")
        extraer_recorte_100(rutas_a2[2], 1150, 6520, rec / "v3-03-texto-pequeno.png")
        print("[v3] Vista conjunta y recortes al 100 % listos.", flush=True)


def construir_contacto(dir_entrega: Path) -> None:
    filas = [
        (
            "v1 · Serie completa a color",
            "Cuatro lugares y cuatro horas: Alba (León Dormido), Mediodía (Bartolomé), Garúa (Santa Cruz) y Noche (Fernandina)",
            dir_entrega / "v1-serie-completa.png",
        ),
        (
            "v2 · Mismas planchas, otra hora",
            "León Dormido impreso con las mismas planchas vectoriales en las cuatro luces (sin generar más imágenes)",
            dir_entrega / "v2-mismas-planchas-cuatro-horas.png",
        ),
        (
            "v3 · Índigo solo (aizuri-e)",
            "Las cuatro vistas impresas en gama monocroma de índigo (#2F4A63) y sus diluciones sobre papel crema",
            dir_entrega / "v3-aizuri-e-indigo.png",
        ),
    ]
    if all(r.exists() for _, _, r in filas):
        guardar_hoja_de_contacto(filas, dir_entrega / "hoja-de-contacto.png", ruta_fuente=FUENTE_DEFAULT)
        print("[contacto] hoja-de-contacto.png lista.", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Genera las láminas de «15 · Cuatro vistas».")
    parser.add_argument("--entrega", type=Path, default=ENTREGA_DEFAULT)
    parser.add_argument("--planchas", type=Path, default=PLANCHAS_CACHE)
    parser.add_argument("--versiones", nargs="+", default=["v1", "v2", "v3"], choices=["v1", "v2", "v3", "contacto"])
    parser.add_argument("--escenas", nargs="+", default=ESCENAS_ORDEN, choices=ESCENAS_ORDEN)
    parser.add_argument("--tamanos", nargs="+", default=["A2", "A3"], choices=["A2", "A3"])
    parser.add_argument("--forzar-planchas", action="store_true")
    args = parser.parse_args()

    esc_necesarias = set()
    if "v1" in args.versiones or "v3" in args.versiones:
        esc_necesarias.update(args.escenas)
    if "v2" in args.versiones:
        esc_necesarias.add("01_alba")

    if esc_necesarias:
        asegurar_planchas(sorted(esc_necesarias), args.entrega, args.planchas, forzar=args.forzar_planchas)

    if "v1" in args.versiones:
        construir_v1(args.entrega, args.planchas, args.escenas, args.tamanos)
    if "v2" in args.versiones:
        construir_v2(args.entrega, args.planchas, args.tamanos)
    if "v3" in args.versiones:
        construir_v3(args.entrega, args.planchas, args.escenas, args.tamanos)
    if "contacto" in args.versiones or set(args.versiones) >= {"v1", "v2", "v3"}:
        construir_contacto(args.entrega)


if __name__ == "__main__":
    main()
