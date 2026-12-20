# Art Galápagos · mapas históricos con relieve
# Autoría: Julián Maya · Apache 2.0 (ver LEEME.md)
"""Rutas y utilidades comunes. Todo vive dentro de arte-mapas/mapa-historico/."""
from pathlib import Path
import os

RAIZ = Path(__file__).resolve().parent.parent
DESCARGAS = RAIZ / "descargas"
TRABAJO = RAIZ / "trabajo"
SALIDA = Path(os.environ.get("SALIDA", RAIZ / "salida"))
for d in (DESCARGAS, TRABAJO, SALIDA):
    d.mkdir(parents=True, exist_ok=True)

# Teselas Copernicus GLO-30 que cubren el archipiélago (incluye Darwin y Wolf).
TESELAS = [(lat, lon) for lat in ("N01", "N00", "S01", "S02") for lon in ("W090", "W091", "W092", "W093")]
# Carpetas donde buscar teselas ya bajadas antes de ir a la red (variable DEM_DIRS, separadas por «:»).
DEM_DIRS = [Path(p) for p in os.environ.get("DEM_DIRS", "").split(":") if p]
