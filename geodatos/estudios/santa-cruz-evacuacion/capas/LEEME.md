# Capas del estudio «Refugios y rutas de evacuación ante inundaciones en Santa Cruz»

Las genera `geodatos/scripts/50_evacuacion_capas.py` a partir de `datos/`. No se editan a mano. GeoJSON en EPSG:4326. No están en el visor ni publicadas.

## Antes de usarlas

- Ningún sitio está declarado apto ni inspeccionado. «Con candidato» quiere decir que hay camino a un sitio por comprobar, no que haya plaza.
- El coliseo (RF-02) no cuenta como candidato: no usar hasta comprobar cota y marcas de agua.
- Fuera de `dominio_del_modelo` no hay estimación de agua. No significa seco.
- `plan` junta cierres de horas y eventos distintos: no es la foto de una inundación.
- Las cifras valen a pie para niños y adultos sanos, salvo que el campo diga otro modo.
- La población es el censo de 2022 repartido entre viviendas, sin turistas.

## Escenarios

| Código | Qué calles cierra |
|---|---|
| `b_bajo`, `b_central`, `b_alto` | Modelo 2D del 30-oct, tres casos |
| `obs_21nov` | Lo observado o reportado el 21-nov |
| `plan` | `b_central` más todo lo observado |
| `estres` | `b_alto` más lo observado y lo posible |

## Capas

| Archivo | Qué es | Campos principales | Certeza | Licencia |
|---|---|---|---|---|
| `refugios_evaluados` | Los sitios evaluados | `papel`, `evidencia_de_agua`, `lo_inunda_el_modelo`, `techado`, `uso_en_2026`, `capacidad_segun_registro`, `comprobar_en_campo` | Media: posición y uso de fuentes públicas; ninguno visitado | ODbL 1.0 |
| `islas_accesibilidad` | Zonas que quedan unidas por dentro y separadas del resto, a pie | `escenario`, `personas`, `con_candidato`, `candidatos`, `calles_que_la_separan`, `pct_de_vias_sin_modelo` | Depende del escenario | ODbL 1.0 |
| `zonas_sin_refugio` | Zonas sin candidato, o que solo tienen el coliseo | `escenario`, `personas`, `barrios_y_personas`, `edificios_grandes_para_ir_a_mirar` | Depende del escenario | ODbL 1.0 |
| `rutas_a_refugio` | Personas que pasan por cada calle hacia el candidato más cercano | `personas_antes_del_agua`, `personas_plan`, `personas_obs_21nov`, `se_corta_en_plan`, `por_que_se_corta` | Camino más corto en la red; nadie lo caminó | ODbL 1.0 |
| `rutas_tipo_por_barrio` | Un camino de ejemplo por barrio | `momento`, `candidato_nombre`, `minutos_a_pie`, `calles`, `pct_que_se_corta_en_plan` | Ejemplo desde el centro del barrio | ODbL 1.0 |
| `acceso_por_manzana` | Situación de cada manzana | `en_plan`, `pct_…_en_plan`, `antes_del_agua_ir_a`, `con_agua_plan_ir_a`, `certeza` | `certeza` resume las 22 pruebas a pie | INEC; resultado ODbL 1.0 |
| `tramos_criticos` | Cuadras que dejarían a más gente sin camino, y corredor a Bellavista | `personas_a_pie`, `personas_en_auto`, `escenario_…`, `orden_…`, `personas_sin_conexion_con_el_hospital` | Las cifras no se suman entre cuadras ni entre modos | ODbL 1.0 |
| `calles_libres` | Calles sin estacionamiento, por clase: `a` salida, `b` botes, `c` cauce | `clase`, `prioridad`, `ultima_salida`, `estado`, `por_verificar`, `conflicto`, `uso_con_agua` | `estado` separa lo apoyado en datos de lo que falta verificar | ODbL 1.0 |
| `botadura_botes` | Puntos donde podría entrar un bote | `calle_seca`, `personas_mas_cercanas`, `conexion_con_la_rampa_del_parque` | Propuesta de gabinete | ODbL 1.0 |
| `zonas_navegables` | Donde podría flotar un bote inflable cargado | `personas`, `barrios_y_viviendas` (son viviendas), `criterio` | Nivel máximo | ODbL 1.0 |
| `indicios_rescate` | Zonas donde alguna fuente sitúa botes en 2026 | `medio`, `lugar`, `lectura` | Indicio de zona, no ruta | CC BY 4.0 |
| `cierres_observados` | Agua o cierre reportado, por fecha | `fecha`, `certeza`, `tipo`, `lugar` | Observado, posible o sin calle precisa; sin reporte no es seco | ODbL 1.0 |
| `dominio_del_modelo` | Hasta dónde llega el modelo 2D | `superficie_km2` | Exacta | CC BY 4.0 |
| `verificacion_campo` | Qué ir a comprobar | `prioridad`, `tema`, `comprobar`, `por_que` | Lista de trabajo | ODbL 1.0 |

La licencia exacta va en el `metadata` de cada archivo. `resumen_capas.json` guarda las cuentas que usa el informe.

## `papel` en `refugios_evaluados`

| Valor | Significado |
|---|---|
| `uno_por_zona` | Propuesto para su zona, por comprobar. En varias zonas hay equivalentes |
| `depende_del_cierre_del_estadio` | Solo hace falta si se confirma que el paso del estadio de Bellavista se corta |
| `otro_candidato` | Posible alternativa, por comprobar |
| `usado_en_2026` | Funcionó en 2026, pero el modelo lo inunda (RF-01) |
| `no_usar_hasta_comprobar` | Coliseo (RF-02) |
| `agua_reportada_sede_por_confirmar` | Hubo agua en un sitio con ese nombre y no se sabe en cuál sede |
| `solo_punto_de_encuentro` | Sin techo |
| `no_proponer` | Hubo agua en 2026 |

## Fuentes

OpenStreetMap (ODbL 1.0), IGM, INEC, SNGR, CGREG, USFQ Geografía, reportes ciudadanos de 2026 curados por SOS Galápagos y modelo 2D del 30-oct de SOS Galápagos (USFQ). DTM 1 m: SGIAR (Vricon/Maxar).
