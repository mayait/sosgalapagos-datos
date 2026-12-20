# Póster 05 · Hachuras

Galápagos dibujada como la carta Dufour: solo trazos de tinta que bajan por la pendiente, sin sombreado, sin grises y sin imágenes. Lámina de la colección «Art Galápagos».

| Archivo | Qué hace |
|---|---|
| `geografia.py` | Costas (OpenStreetMap) y relieve (Copernicus GLO-30) en milímetros de papel; líneas de agua |
| `trazos.py` | El grabador: curvas auxiliares, semillas, trazos que siguen la máxima pendiente, grosor por pendiente y luz |
| `pdf.py` | PDF vectorial por capas, con perfil sRGB y las letras convertidas a curvas |
| `hachuras.py` | Las tres versiones: escala, rótulos, cartela, recuadro, pie |
| `imagen.py`, `exportar.py` | TIFF, JPEG, vistas, recortes y hoja de contacto |

## Rehacerlo

```bash
PY=../../../geodatos/.venv/bin/python
export HACHURAS_DATOS=datos HACHURAS_FUENTES=datos/fuentes HACHURAS_DEM=/ruta/a/geodatos/descargas/dem
export HACHURAS_EMBLEMA=/ruta/a/emblema-art-galapagos.svg
mkdir -p datos/fuentes salida
for t in N01_00_W092 N01_00_W093; do n=Copernicus_DSM_COG_10_${t}_00_DEM
  curl -fo datos/$t.tif https://copernicus-dem-30m.s3.amazonaws.com/$n/$n.tif; done   # Darwin y Wolf
# costas de OpenStreetMap (vías natural=coastline, con su geometría)
# (consulta sin probar: el 20-dic-2026 Overpass no respondía; las láminas usan una descarga del 19-dic-2026)
curl -fo datos/osm_costa.json https://overpass-api.de/api/interpreter --data-urlencode \
  'data=[out:json][timeout:180];way["natural"="coastline"](-1.8,-92.4,2.0,-88.9);out geom;'
# datos/fuentes: OldStandard-Regular.ttf, OldStandard-Italic.ttf y LibreCaslonDisplay-Regular.ttf (Google Fonts, SIL OFL)
for v in v1 v2 v3; do $PY hachuras.py $v salida/$v.pdf; done
$PY exportar.py salida carpeta/de/entrega
```

La semilla es fija: con los mismos datos sale el mismo dibujo. Cada versión tarda de uno a dos minutos.

No se versionan ni el DEM, ni las costas, ni las tipografías, ni las láminas. Las fuentes y sus licencias están en el LEEME de la entrega.
