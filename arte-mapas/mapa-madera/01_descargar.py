# Autoría: Universidad San Francisco de Quito (USFQ) · SOS Galápagos · Julián Maya <jamaya@usfq.edu.ec>
# Licencia: Apache-2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Baja los datos abiertos del mapa de madera a geodatos/descargas/mapa-madera/ (fuera de git).

  · Batimetría GMRT (Ryan et al., 2009), síntesis multihaz sobre GEBCO, ~120 m.  CC BY 4.0
  · Batimetría GEBCO_2021, 15".                                                 Dominio público
  · Costa de OpenStreetMap (natural=coastline) por Overpass.                    ODbL
  · Relieve Copernicus DEM GLO-30 (ESA), teselas de 1°.                         Licencia Copernicus (libre con cita)
  · Tipografías Cormorant Garamond y Jost.                                      SIL OFL 1.1

Uso: .venv/bin/python -I 01_descargar.py
"""
import json
import urllib.parse
import urllib.request

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))   # con «python -I» la carpeta del guion no entra sola
from comun import DESCARGAS  # noqa: E402

CAJA = dict(o=-92.5, e=-88.4, s=-1.9, n=1.95)
UA = {"User-Agent": "mapa-madera/1.0"}


def bajar(url, destino, datos=None):
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists() and destino.stat().st_size > 1000:
        print("ya está:", destino.name)
        return
    print("bajando:", destino.name)
    pet = urllib.request.Request(url, data=datos, headers=UA)
    with urllib.request.urlopen(pet, timeout=900) as r:
        destino.write_bytes(r.read())


def main():
    c = CAJA
    bajar("https://www.gmrt.org/services/GridServer?"
          f"minlongitude={c['o']}&maxlongitude={c['e']}&minlatitude={c['s']}&maxlatitude={c['n']}"
          "&format=geotiff&resolution=high&layer=topo", DESCARGAS / "bati" / "gmrt_high.tif")
    consulta = urllib.parse.quote(f"elevation[({c['s']}):1:({c['n']})][({c['o']}):1:({c['e']})]", safe="():,.-")
    bajar(f"https://erddap.ifremer.fr/erddap/griddap/gebco2021.nc?{consulta}", DESCARGAS / "bati" / "gebco2021.nc")

    overpass = '[out:json][timeout:180];way["natural"="coastline"](-1.6,-92.3,1.8,-89.0);out geom;'
    bajar("https://overpass-api.de/api/interpreter", DESCARGAS / "osm" / "costa_overpass.json",
          datos=urllib.parse.urlencode({"data": overpass}).encode())
    json.loads((DESCARGAS / "osm" / "costa_overpass.json").read_text())

    for lat in ("N01", "N00", "S01", "S02"):
        for lon in ("W090", "W091", "W092", "W093"):
            n = f"Copernicus_DSM_COG_10_{lat}_00_{lon}_00_DEM"
            try:
                bajar(f"https://copernicus-dem-30m.s3.amazonaws.com/{n}/{n}.tif", DESCARGAS / "dem" / f"{n}.tif")
            except Exception as e:          # teselas de puro mar no existen
                print("  sin tesela", n, type(e).__name__)

    g = "https://raw.githubusercontent.com/google/fonts/main/ofl"
    bajar(f"{g}/cormorantgaramond/CormorantGaramond%5Bwght%5D.ttf", DESCARGAS / "fuentes" / "CormorantGaramond-VF.ttf")
    bajar(f"{g}/cormorantgaramond/CormorantGaramond-Italic%5Bwght%5D.ttf", DESCARGAS / "fuentes" / "CormorantGaramond-Italic-VF.ttf")
    bajar(f"{g}/jost/Jost%5Bwght%5D.ttf", DESCARGAS / "fuentes" / "Jost-VF.ttf")
    bajar(f"{g}/cormorantgaramond/OFL.txt", DESCARGAS / "fuentes" / "OFL.txt")

    # Pesos fijos a partir de las variables (matplotlib y Blender no eligen el eje «wght»)
    from fontTools.ttLib import TTFont
    from fontTools.varLib import instancer
    for origen, salida, peso in [("CormorantGaramond-VF.ttf", "Cormorant-600.ttf", 600),
                                 ("CormorantGaramond-VF.ttf", "Cormorant-700.ttf", 700),
                                 ("CormorantGaramond-Italic-VF.ttf", "Cormorant-Italic-600.ttf", 600),
                                 ("Jost-VF.ttf", "Jost-500.ttf", 500)]:
        if not (DESCARGAS / "fuentes" / salida).exists():
            f = TTFont(DESCARGAS / "fuentes" / origen)
            instancer.instantiateVariableFont(f, {"wght": peso}, inplace=True)
            f.save(DESCARGAS / "fuentes" / salida)

    # Texturas fotográficas de madera para «04_blender.py --madera real»: ambientCG, licencia CC0 1.0
    import zipfile
    for paquete in ("Wood095_16K-JPG", "Wood067_8K-JPG"):
        carpeta = DESCARGAS / "texturas" / paquete.split("_")[0]
        if not (carpeta / f"{paquete}_Color.jpg").exists():
            z = DESCARGAS / "texturas" / f"{paquete}.zip"
            bajar(f"https://ambientcg.com/get?file={paquete}.zip", z)
            with zipfile.ZipFile(z) as f:
                f.extractall(carpeta)
            z.unlink()


if __name__ == "__main__":
    main()
