# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia: Apache 2.0 (ver LICENSE y NOTICE en la raíz del repositorio).

"""Descarga las láminas de Garman (1899) y la batimetría GMRT necesarias.

Descarga únicamente las hojas JP2 individuales del tomo de láminas en Internet Archive
(mobot31753003646186, dominio público / Biodiversity Heritage Library) y el GeoTIFF
de batimetría GMRT v4 (CC BY 4.0) para el entorno del archipiélago de Galápagos.
"""

from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path


IA_BASE = (
    "https://archive.org/download/mobot31753003646186/"
    "mobot31753003646186_jp2.tar/mobot31753003646186_jp2%2F"
    "mobot31753003646186_{hoja}.jp2"
)

GMRT_URL = (
    "https://www.gmrt.org/services/GridServer?"
    "west=-96.5&east=-84.5&south=-4.5&north=3.5"
    "&layer=topo&format=geotiff&resolution=high"
)


def _descargar(url: str, destino: Path) -> None:
    if destino.exists() and destino.stat().st_size > 10_000:
        return
    destino.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "ArtGalapagos/1.0"})
    with urllib.request.urlopen(req, timeout=120) as resp, open(destino, "wb") as f:
        while True:
            bloque = resp.read(1 << 16)
            if not bloque:
                break
            f.write(bloque)


def asegurar_insumos(work_dir: Path, especies_json: Path) -> None:
    especies = json.loads(especies_json.read_text(encoding="utf-8"))
    plates_dir = work_dir / "plates"
    plates_dir.mkdir(parents=True, exist_ok=True)

    vistos: set[str] = set()
    for sp in especies:
        archivo = sp["archivo_jp2"]
        if archivo in vistos:
            continue
        vistos.add(archivo)
        url = IA_BASE.format(hoja=sp["hoja_ia"])
        dest = plates_dir / archivo
        print(f"Asegurando {archivo} (hoja {sp['hoja_ia']})...")
        _descargar(url, dest)

    gmrt_path = work_dir / "gmrt_galapagos.tif"
    print("Asegurando batimetría GMRT...")
    _descargar(GMRT_URL, gmrt_path)


if __name__ == "__main__":
    work = Path(os.environ.get(
        "CARTA_WORK",
        os.environ.get("ARTE_TRABAJO", "trabajo") + "/04-carta-marina",
    ))
    asegurar_insumos(work, Path(__file__).parent / "especies.json")
