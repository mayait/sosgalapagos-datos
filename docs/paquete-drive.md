# El paquete de datos para científicos en Google Drive

> **Resumen.** Desde el 28-nov-2026 hay en Google Drive una copia ordenada de **todo lo crudo y lo procesado** de SOS Galápagos, pensada para que un científico la pueda usar sin conocer este repositorio. Es la carpeta `SOSGALAPAGOS` del Drive de Julián. Es **privada** y se comparte a mano. La arma y la actualiza `geodatos/scripts/paquete_drive.py`.

## Qué relación tiene con el repositorio

| | Repositorio `sosgalapagos-datos` | Paquete `SOSGALAPAGOS` en Google Drive |
|---|---|---|
| Para quién | Quien desarrolla y regenera los datos | Quien investiga y solo quiere usarlos |
| Orden | Por script y por etapa (`descargas/`, `capas/`, `export/`, `publicar/`) | Por tipo de dato y por fuente, con nombres legibles |
| Qué trae | Código, datos versionados y, fuera de git, `geodatos/descargas/` | Originales, capas, rásters, series, estudios y documentación, con inventario |
| Lo crudo del GAD (35 GB) | **No está** (las ortofotos COG para Zenodo están en `~/dev/sosgalapagos-zenodo/`) | **Sí está**, ordenado y renombrado |
| Se actualiza | Con cada PR | Con `paquete_drive.py`, cuando se pida |
| Público | Sí (GitHub) | No: privado, se comparte a mano |

Ninguno reemplaza al otro. La fuente de verdad de todo lo procesado es el repositorio. El paquete es una **copia de lectura**: **no edites a mano los archivos del paquete**. Si algo está mal, se corrige en el repositorio y se vuelve a correr el script.

## Estructura

```
SOSGALAPAGOS/
├── 00_LEEME.md                      qué hay, cómo citar, licencias y advertencias
├── 00_INVENTARIO.csv                un renglón por archivo (≈ 1 250 archivos, ≈ 40 GB)
├── 01_originales_por_fuente/        lo que entregó o publicó cada fuente, tal como llegó
│   ├── GAD_Santa_Cruz_2026-11_dron_canadas/     ortofotos de dron, modelo 3D, cañadas, SHP, fotos y videos (solo en Drive)
│   ├── ESPOL_2026-11-28_cuencas_de_interes/      ← geodatos/descargas/espol/
│   ├── USFQ_Geografia_2026-11-24_cuencas_SAGA_DEM10m/  ← geodatos/descargas/usfq_geografia/
│   ├── SGIAR_2026-07_DTM_DSM_1m_Santa_Cruz/      ← geodatos/descargas/sgiar/ (el zip del pedido)
│   ├── Copernicus_DEM_GLO30_DSM_30m/             ← geodatos/descargas/dem/ y dem_situacion/
│   ├── IGM_cartografia_1-25000/                  ← geodatos/descargas/igm/
│   ├── OpenStreetMap_2026-10-31/                 ← geodatos/descargas/osm/
│   ├── GHSL_WSF_crecimiento_urbano/              ← geodatos/descargas/crecimiento_urbano/
│   └── Estaciones_lluvia_y_mareografo_crudos/    ← geodatos/descargas/lluvia_mareas/
├── 02_capas_vectoriales_GeoJSON/    ← geodatos/publicar/mapas/datos/completo/ (las capas de /riesgos/), en 12 temas
├── 03_raster_relieve_e_imagenes/    ← geodatos/datos/{dtm_sgiar, dem_recortes, foto_aerea_21nov, crecimiento_urbano} y el DEM de SIGTIERRAS
├── 04_series_clima_y_mareas/        ← clima/datos/*, geodatos/datos/mareas/ y los resúmenes de geodatos/datos/marburg_darwin/
├── 05_estudios_SOS_datos/           ← geodatos/estudios/*/datos/
└── 06_documentacion_y_metodos/      ← docs/, geodatos/docs/, mapas-galapagos/documentacion/, LICENCIA-DATOS.md, creditos.json
```

**El inventario** (`00_INVENTARIO.csv`, UTF-8 con BOM para que Excel lo abra bien) tiene estas columnas: `ruta`, `carpeta_principal`, `archivo`, `descripcion`, `autor_o_fuente`, `licencia`, `fecha_del_dato`, `formato`, `crs`, `resolucion`, `elementos`, `tamano_MB`, `nombre_original` y `sha256`.
- Los metadatos salen de `paquete_drive.py`. Las capas vectoriales los toman del `capas.json` publicado: título, descripción, atribución y licencia.
- La huella SHA-256 de un archivo que no cambió se conserva de la corrida anterior.

## Qué no entra, y por qué

- **Capas oficiales crudas de la SNGR y el MSP** (`geodatos/descargas/oficiales/`): traen nombres y teléfonos de personas. Sus versiones depuradas sí están en `02_capas_vectoriales_GeoJSON/`.
- **Crudos de lluvia de GAR** (Universidad de Marburg, `geodatos/datos/marburg_darwin/bruto/`, 2,8 GB): tienen un acuerdo de datos. Solo entran los resúmenes.
- **Las ortofotos COG del GAD** (`~/dev/sosgalapagos-zenodo/`, 25 GB): tienen los mismos píxeles que los GeoTIFF originales que ya están en el paquete. Irán a Zenodo.
- Reportes ciudadanos crudos, datos de `estudiantes-riesgo-nino` y todo lo que tenga datos personales.
- Ojo con dos cosas que sí entran:
  - las **fotos y videos de campo del GAD** pueden mostrar personas;
  - la **redistribución del DEM de SIGTIERRAS** está por confirmar.

  Antes de compartir el paquete fuera del equipo, revísalas.

## La entrega del GAD solo vive en Drive

La carpeta «SIG EMER» del GAD Municipal de Santa Cruz (35 GB: ortofotos de 2 a 7,5 cm, modelo 3D de Bellavista, GPX, shapefiles, fotos y videos) **no está en git** por su tamaño.
- **Copias que existen:** el disco KINGSTON de Julián (`SIG EMER/`, con los nombres originales) y este paquete (ordenada y renombrada).
- **Nombres:** el script guarda la equivalencia entre el nombre original y el nuevo de las ortofotos (`ORTOS_GAD`). El inventario conserva el nombre original de todo lo renombrado.
- **Al correr el script:** no copia ni borra nada de esa carpeta; solo reescribe su `LEEME.md`.
- **Si llega una entrega nueva del GAD**, se copia a mano a esa carpeta con nombres legibles. Después se agrega su equivalencia en `ORTOS_GAD` y se corre el script.

## Cómo se actualiza

Requisitos:
- Google Drive para escritorio en la Mac, con la carpeta `SOSGALAPAGOS` en «Mi unidad». El script la busca en `~/Library/CloudStorage/GoogleDrive-*/*/SOSGALAPAGOS`; si hay más de una, se le indica con `SOS_DRIVE=…`.
- `/mapas` generado (`geodatos/scripts/10_publicar_web.py`).

```bash
cd geodatos
.venv/bin/python -I scripts/10_publicar_web.py          # si cambió alguna capa
.venv/bin/python -I scripts/paquete_drive.py --seco     # qué copiaría, sin escribir nada
.venv/bin/python -I scripts/paquete_drive.py            # actualiza (copia lo nuevo, retira capas que ya no se publican, rehace LEEME e inventario)
```

- Copia solo lo nuevo o lo que cambió de tamaño o de fecha. Las capas que dejaron de publicarse se retiran de `02_capas_vectoriales_GeoJSON/`.
- Drive para escritorio sube los cambios solo. Lo grande tarda: 35 GB son horas. El avance se ve en el ícono de Drive de la barra de menú. Hasta que termine, la Mac no debe suspenderse.
- Mover o renombrar dentro de la carpeta sincronizada no vuelve a subir los archivos: Drive solo aplica el cambio.

## Cuándo correrlo

- Cuando llega un dato nuevo de una fuente externa (universidad, institución, GAD): se agrega primero al repositorio (`geodatos/descargas/`, su script y su `LEEME`) y después se actualiza el paquete.
- Después de publicar `/mapas` con capas nuevas o retiradas.
- **No hace falta correrlo con cada PR**: es una entrega para científicos, no un espejo en vivo.

## Historia

- **28-nov-2026:** primera versión. Se ordenó lo que se había subido a mano ese día (capas de la ESPOL, del Instituto de Geografía USFQ y del GAD, más la carpeta «SIG EMER») y se sumaron los originales de la SGIAR, el Copernicus, el IGM, OpenStreetMap, GHSL/WSF, las estaciones, las series de clima y los datos de los estudios. Quedaron 1 254 archivos y 39,7 GB.
