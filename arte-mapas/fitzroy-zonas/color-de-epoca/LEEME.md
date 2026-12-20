# FitzRoy por zonas · color de época

Cinco pósters A1 de zonas de la carta de FitzRoy (1841), iluminados como se coloreaban a mano los mapas del siglo XIX. Para «Art Galápagos». Parte de la pieza [`hoja-antigua-relieve`](../../hoja-antigua-relieve/LEEME.md): usa su tinta reconstruida, su ajuste del relieve a la costa dibujada y su luz de Blender.

## Estado y formatos

- **terminada**. Los cinco van a imprenta.

Los archivos no van a git: están en la carpeta de entregas, en `fitzroy-zonas/color-de-epoca/`. Esta tabla sale del inventario del 20-dic-2026 (`arte-mapas/inventario/`): versiones, tamaños y formatos que existen de verdad, con los píxeles y los ppp medidos en cada TIFF o JPEG. Si cambian los archivos, se vuelve a correr el inventario y se copia de su «Detalle por versión».

| Versión | Tamaño | Formatos | Píxeles y ppp reales |
|---|---|---|---|
| `v1-isabela-aguada-clasica` | A1 | JPEG, PDF, TIFF, TIFF 16 bits | 7016 × 9933 px, 300 ppp |
| `v2-islas-del-norte-mar-de-prusia` | A1 | JPEG, PDF, TIFF, TIFF 16 bits | 9933 × 7016 px, 300 ppp |
| `v3-san-cristobal-dos-tintas` | A1 | JPEG, PDF, TIFF, TIFF 16 bits | 7016 × 9933 px, 300 ppp |
| `v4-santa-cruz-papel-azul` | A1 | JPEG, PDF, TIFF, TIFF 16 bits | 7016 × 9933 px, 300 ppp |
| `v5-islas-de-poniente-iluminadas` | A1 | JPEG, PDF, TIFF, TIFF 16 bits | 9933 × 7016 px, 300 ppp |

## Dónde se cambia lo habitual

Sacado del código; no se ha vuelto a correr para comprobarlo.

| Qué | Dónde |
|---|---|
| Crédito y textos | `lamina.py`: `CREDITO` |
| Peso del cielo en la luz | `lamina.py`: `CIELO` |
| Costa e islotes | `costa.py`: `ISLOTES`, `MAR_MANCHADO`, `NO_ES_TIERRA` |
| Acuarela | `acuarela.py`, `recetas.py` |
| Carpetas de luz y de trabajo | variables `LUZ_DIR`, `HOJA_DIR`, `ZONAS_DIR` |

## Lo que falta para cumplir las normas

Visto al ordenar la colección (20-dic-2026):

- «Cómo se rehace» no dice cuánto tarda cada paso ni cuánta memoria usa: no se ha medido.
- no hay sección «Decisiones de Julián» con fecha; lo que se sabe está en la nota de la ficha.

## Qué hace cada archivo

| Archivo | Qué hace |
|---|---|
| `tinta.py` | Separa la tinta del papel en la zona, limpia el polvo del escaneo y traza el grabado con potrace sin engordar la línea |
| `costa.py` | Saca la tierra y el mar de la costa que dibujó FitzRoy, no de la de hoy |
| `acuarela.py` | El papel y el pigmento: orilla irregular, pigmento acumulado en el borde, granulación en los valles del papel |
| `recetas.py` | Los cinco pósters: zona, papel, título y receta de color |
| `alturas_sin_doble.py` | Quita las islas repetidas de los parches de altura (ver abajo) |
| `lamina.py` | Monta la lámina y la guarda: TIFF de 16 y de 8 bits, JPEG 4:4:4, PDF, vista de 2000 px y recortes |

## Cómo se rehace

Hacen falta `potrace` (`brew install potrace`), el entorno de `geodatos/.venv` y los datos del paso 01 de `hoja-antigua-relieve`. Nada de eso va a git.

```
export HOJA_DIR=…/geodatos/descargas/hoja-antigua          # escaneo, fuentes y 1841/
export EMBLEMA_SVG=…/emblema-art-galapagos.svg
python lamina.py v1 --prueba 0.25 prueba.png                # guarda de paso la costa en tierra_oeste.npz
python alturas_sin_doble.py …/1841/alturas2.npz             # en una carpeta propia, nunca sobre el original
/usr/bin/lockf -k /tmp/art-galapagos-blender.lock Blender -b --factory-startup \
  -P ../../hoja-antigua-relieve/02_relieve_blender.py -- '{"pieza":"1841","escala":1.5,"paso":2,"factor":2,"exag":6,"sol_altura":15,"sol_tamano":10,"suaviza_m":75,"muestras":128,"tesela":1024,"margen":40,"carpeta":"teselas_zonas"}'
python lamina.py v1 --salida DESTINO                        # LUZ_DIR cambia la carpeta de teselas
```

**Ojo:** `02_relieve_blender.py` no mira `HOJA_DIR`. Lee `geodatos/descargas/hoja-antigua/1841/` de este mismo repositorio: ahí tienen que estar `ajuste.json`, `alturas.npz` y el `alturas2.npz` limpio. Si el limpio queda en otra carpeta, vuelve a salir el relieve doble.

Los intermedios se guardan en `geodatos/descargas/fitzroy-color-de-epoca/`. Si cambias `tinta.py` o `costa.py`, borra los `zona_*.npz`; si cambias `costa.py`, también `tierra_oeste.npz`.

La primera prueba necesita alguna luz: sirve la de la hoja entera (`LUZ_DIR=…/1841/teselas_c`).

## El relieve repetido

En `alturas.npz` y `alturas2.npz`, el parche de Isabela trae también media Fernandina y la punta oeste de Santiago, que tienen su propio parche. Blender levanta dos mallas casi iguales en el mismo sitio, se hacen sombra, y la luz sale con bandas negras y puntitos. Le pasa también a `teselas_c`, la luz de la hoja entera; una vez compuesta, ahí solo se nota en que Fernandina queda más oscura y con menos volumen. `alturas_sin_doble.py` deja cada isla en un solo parche. El origen está en `01_ajuste_1841.py` y ahí no se ha tocado.

## Licencias

Todo permite venta. La carta está en dominio público, el relieve es Copernicus DEM GLO-30 (con su atribución completa al pie de la lámina) y la tipografía es Cormorant Garamond (SIL OFL). El código va bajo Apache 2.0.
