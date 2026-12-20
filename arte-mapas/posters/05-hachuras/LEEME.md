# Póster 05 · Hachuras

Galápagos dibujada como la carta Dufour: solo trazos de tinta que bajan por la pendiente, sin sombreado, sin grises y sin imágenes. Lámina de la colección «Art Galápagos».

| Archivo | Qué hace |
|---|---|
| `geografia.py` | Costas (OpenStreetMap) y relieve (Copernicus GLO-30) en milímetros de papel; líneas de agua |
| `trazos.py` | El grabador: curvas auxiliares, semillas, trazos que siguen la máxima pendiente, grosor por pendiente y luz |
| `pdf.py` | PDF vectorial por capas, con perfil sRGB y las letras convertidas a curvas |
| `hachuras.py` | Las tres versiones: escala, rótulos, cartela, recuadro, pie |
| `imagen.py`, `exportar.py` | TIFF, JPEG, vistas, recortes y hoja de contacto |

## Estado y formatos

- **terminada**.

Los archivos no van a git: están en la carpeta de entregas, en `posters/05-hachuras/`. Esta tabla sale del inventario del 20-dic-2026 (`arte-mapas/inventario/`): versiones, tamaños y formatos que existen de verdad, con los píxeles y los ppp medidos en cada TIFF o JPEG. Si cambian los archivos, se vuelve a correr el inventario y se copia de su «Detalle por versión».

| Versión | Tamaño | Formatos | Píxeles y ppp reales |
|---|---|---|---|
| `hachuras-archipielago` | A0 | JPEG, PDF, TIFF | 14043 × 9933 px, 300 ppp |
| `hachuras-dos-tintas` | A1 | JPEG, PDF, TIFF | 9933 × 7016 px, 300 ppp |
| `hachuras-isabela-fernandina` | A1 | JPEG, PDF, TIFF | 7016 × 9933 px, 300 ppp |

## Dónde se cambia lo habitual

Sacado del código; no se ha vuelto a correr para comprobarlo.

| Qué | Dónde |
|---|---|
| Versiones y encuadres | `hachuras.py`: `VERSIONES` |
| Trazo de las hachuras | `hachuras.py`: `PLUMA` |
| Nombres de las versiones | `exportar.py`: `NOMBRES` |
| DEM | variable `HACHURAS_DEM` |

## Lo que falta para cumplir las normas

Visto al ordenar la colección (20-dic-2026):

- la tabla de fuentes no tiene la columna «¿Permite venta?» con la atribución exacta de cada una: falta revisarla.
- no hay sección «Decisiones de Julián» con fecha; lo que se sabe está en la nota de la ficha.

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
