# Art Galápagos · la colección

Láminas, pósters y objetos de **Art Galápagos**: mapas de Galápagos hechos con datos abiertos y cartas históricas, para imprimir y vender como arte. Son piezas decorativas: no sirven para navegar ni son datos oficiales.

Aquí está solo el código y la documentación de cada pieza. Las láminas terminadas (TIFF, JPEG, PDF, STL) pesan más de 20 GB y no van a git: están en la carpeta de entregas, y el [inventario](inventario/INVENTARIO.md) dice qué versiones, tamaños y formatos tiene cada una. Las reglas de trabajo están en [NORMAS.md](NORMAS.md).

## Cómo empezar a cambiar una pieza

1. Lee su LEEME (cómo se rehace y dónde se cambia lo habitual) y su `ficha.json` (estado y carpeta en entregas).
2. Sal de `main` al día con una rama corta: `git switch -c arte/<pieza> origin/main`.
3. Haz el cambio en la carpeta de la pieza. Las rutas a datos y a entregas se pasan con variables de entorno (`ENTREGAS`, `GEODATOS_DESCARGAS`; ver [NORMAS.md](NORMAS.md)), nunca con rutas de tu máquina.
4. Rehaz lo que cambió, actualiza la ficha y el LEEME, y corre el inventario:
   `geodatos/.venv/bin/python -I arte-mapas/inventario/inventario.py "$ENTREGAS"`.
5. Abre un pull request que diga qué pieza es, su estado y qué falta.

El entorno de Python es el del repositorio (`geodatos/.venv`, ver `geodatos/requirements.txt`); algunas piezas piden algo más (scikit-image, numba, img2pdf) y lo dicen en su LEEME. Los pasos de relieve usan Blender 4 o 5 en modo de fondo.

## La colección

Estado al 20-dic-2026, tomado de cada ficha. El inventario lo vuelve a leer cada vez que se corre.

### Cartas antiguas con relieve

| Pieza | Carpeta | Estado | PR |
|---|---|---|---|
| Carta de FitzRoy 1841 con relieve (hoja entera) | [`hoja-antigua-relieve/`](hoja-antigua-relieve/) | terminada | 162 |
| FitzRoy por zonas: color de época (5 pósters) | [`fitzroy-zonas/color-de-epoca/`](fitzroy-zonas/color-de-epoca/) | terminada | 175 |
| FitzRoy por zonas: antiguo y moderno, y con los nombres británicos (5 + 5 pósters) | [`fitzroy-zonas/antiguo-y-moderno/`](fitzroy-zonas/antiguo-y-moderno/) | terminada | 180 |
| FitzRoy por zonas: composiciones | [`fitzroy-zonas/composiciones/`](fitzroy-zonas/composiciones/) | en proceso (código en `arte/en-proceso`) | — |
| Carta de 1953 «Archipiélago de Colón»: tinta de época | [`carta-1953-relieve/tinta-de-epoca/`](carta-1953-relieve/tinta-de-epoca/) | terminada | 168 |
| Carta de 1953 «Archipiélago de Colón»: luz física | [`carta-1953-relieve/luz-fisica/`](carta-1953-relieve/luz-fisica/) | terminada | 169 |
| Carta de La Vénus 1842 con relieve | [`disenos/otra-carta-antigua-con-relieve/`](disenos/otra-carta-antigua-con-relieve/) | faltan formatos | 173 |
| Volcanes del oeste (carta de 1953) | [`volcanes-del-oeste/`](volcanes-del-oeste/) | espera a Julián | 166 |
| Colección Galápagos (acercamientos de la carta de 1953) | [`coleccion-galapagos/`](coleccion-galapagos/) | sin revisar; no estaba en el catálogo (código en `arte/en-proceso`) | — |
| Archipiélago con fondo marino (AGS 1927) | [`archipielago-con-fondo-marino/`](archipielago-con-fondo-marino/) | falta el final (rama a medias) | 164 |
| Litografía a color (AGS 1927) | [`litografia-a-color/`](litografia-a-color/) | falta el final de imprenta; receta documentada (en `main` desde la 165) | 165 |
| Serie de islas en hojas | [`serie-de-islas-en-hojas/`](serie-de-islas-en-hojas/) | en proceso (rama a medias) | 167 |
| Acercamientos AGS 1927 | [`acercamientos-ags1927/`](acercamientos-ags1927/) | sin revisar (entró en `main` el 20-dic con la 178) | 178 |
| Restauración de la hoja AGS 1948 | [`restauracion-ags1948/`](restauracion-ags1948/) | sin revisar (código en `arte/en-proceso`) | — |
| AGS 1948 con relieve 3D | [`restauracion-ags1948-3d/`](restauracion-ags1948-3d/) | sin revisar (código en `arte/en-proceso`) | — |
| Mapas históricos con relieve (1827, 1832, 1908) | [`mapa-historico/`](mapa-historico/) | falta el final | 158 |

### Pósters

| Pieza | Carpeta | Estado | PR |
|---|---|---|---|
| 01 · Calderas de Galápagos | [`posters/01-calderas/`](posters/01-calderas/) | terminada | 174 |
| 02 · Perfiles de costa | [`posters/02-perfiles-de-costa/`](posters/02-perfiles-de-costa/) | terminada | 171 |
| 03 · Gabinete de grabados | [`posters/03-gabinete-de-grabados/`](posters/03-gabinete-de-grabados/) | terminada | 179 |
| 04 · Carta marina con monstruos | [`posters/04-carta-marina-monstruos/`](posters/04-carta-marina-monstruos/) | en proceso (código en `arte/en-proceso`) | — |
| 05 · Hachuras | [`posters/05-hachuras/`](posters/05-hachuras/) | terminada | 172 |
| 06 · Alturas comparadas | [`posters/06-alturas-comparadas/`](posters/06-alturas-comparadas/) | terminada (en `main` desde la 176) | 176 |
| 07 · Cuadro físico de Santa Cruz | [`posters/07-naturgemalde/`](posters/07-naturgemalde/) | terminada | 177 |
| 15 · Cuatro vistas | [`posters/15-cuatro-vistas/`](posters/15-cuatro-vistas/) | en proceso (código en `arte/en-proceso`) | — |
| Carteles turísticos de época | [`cartel-turistico/`](cartel-turistico/) | falta el final | 160 |
| Pósters modernos | [`posters-modernos/`](posters-modernos/) | sin revisar (código en `arte/en-proceso`) | — |
| Arte con fotos históricas | [`arte-fotos/`](arte-fotos/) | sin revisar; no estaba en el catálogo (código en `arte/en-proceso`) | — |

### Mapas nuevos

| Pieza | Carpeta | Estado | PR |
|---|---|---|---|
| Carta náutica batimétrica | [`carta-nautica/`](carta-nautica/) | faltan formatos | 163 |
| Carta batimétrica vintage y relieve esculpido | [`relieve-galapagos/`](relieve-galapagos/) | terminadas | 161 |
| Lavas y vegetación (temático) | [`tematico-geologico/`](tematico-geologico/) | falta el final | 159 |
| Serie de islas en cuatro paletas | [`mapas-islas/`](mapas-islas/) | falta el final (código en `arte/en-proceso`) | — |

### Objetos

| Pieza | Carpeta | Estado | PR |
|---|---|---|---|
| Relieves en STL para yeso | [`relieve-stl/`](relieve-stl/) | terminada | 181 |
| Mapa de madera por capas | [`mapa-madera/`](mapa-madera/) | falta el final: dos versiones completas, falta que Julián elija | 170 |

### Estudio (no se venden)

| Pieza | Carpeta | Estado | PR |
|---|---|---|---|
| Banco de pruebas del relieve | [`banco-de-relieve/`](banco-de-relieve/) | referencia | 157 |
| Hipsométrico vibrante y tablero de referencias | [`versiones-modernas/`](versiones-modernas/) | descartada (código en `arte/en-proceso`) | — |

## Dónde están hoy los datos descargados

Los guiones leen sus datos de `geodatos/descargas/` (o de `$GEODATOS_DESCARGAS`), que no va a git. El 20-dic-2026, en la copia principal del Mac (`~/dev/sosgalapagos-datos/geodatos/descargas/`) solo estaba `dem/`; lo demás se bajó en el espacio de trabajo de cada agente. Antes de rehacer una pieza, copia esa carpeta a la copia principal o apunta `GEODATOS_DESCARGAS` a la `geodatos/descargas` del espacio donde está. **Hasta entonces, esos guiones no encuentran sus datos** (sin comprobar a fondo: solo se miró que la carpeta exista).

| Carpeta en `geodatos/descargas/` | Espacio de trabajo donde está | La usan |
|---|---|---|
| `dem/` | copia principal | casi todas |
| `arte/` (`osm/costa.json`, `gmrt/`, `fuentes/`) | `volute` | `relieve-galapagos`, `cartel-turistico`, `tematico-geologico`, `restauracion-ags1948`, `posters-modernos` |
| `laminas/` (`dem/`, `gmrt/`) | `seadevil` | `tematico-geologico`, `mapas-islas`, `restauracion-ags1948-3d` |
| `hoja-antigua/` | `bladderwrack`, `knifefish`, `kraken`, `waspfish` | `hoja-antigua-relieve`, `fitzroy-zonas/*`, `carta-1953-relieve/tinta-de-epoca` |
| `fitzroy-color-de-epoca/` | `waspfish` | `fitzroy-zonas/color-de-epoca` |
| `fitzroy-zonas/` | `goldeye` | `fitzroy-zonas/antiguo-y-moderno` |
| `carta-1953/` | `isopod` | `carta-1953-relieve/luz-fisica` |
| `relieve-stl/` | `chiton` | `relieve-stl`, `relieve-galapagos/esculpido_stl.py` |
| `carta_nautica/` | `nursehound` | `carta-nautica`, `restauracion-ags1948-3d` |

## Código compartido

- `hoja-antigua-relieve/` reconstruye la tinta y ajusta el relieve a las cartas de 1841 y 1953. La importan `fitzroy-zonas/color-de-epoca`, `fitzroy-zonas/antiguo-y-moderno`, `fitzroy-zonas/composiciones` y `carta-1953-relieve/tinta-de-epoca`.
- `relieve-stl/` hace las mallas (`malla.py`, `comprobar.py`, `alturas.py`, `revelar.py`). La importa `relieve-galapagos/esculpido_stl.py`; si se quiere otra copia, se indica con `RELIEVE_STL=/ruta/a/relieve-stl`.

## La mudanza del 20-dic-2026 (rama `arte/ordenar`)

Antes el arte estaba repartido en `laminas/`, `arte/`, `geodatos/scripts/` y `docs/`. Se movió con `git mv` (la historia se conserva):

| Antes | Ahora |
|---|---|
| `laminas/hoja-antigua-relieve/` | `arte-mapas/hoja-antigua-relieve/` |
| `laminas/fitzroy-zonas/color-de-epoca/` | `arte-mapas/fitzroy-zonas/color-de-epoca/` |
| `laminas/fitzroy-zonas/antiguo-y-moderno/` | `arte-mapas/fitzroy-zonas/antiguo-y-moderno/` |
| `laminas/relieve-stl/` | `arte-mapas/relieve-stl/` |
| `arte/relieve-galapagos/` | `arte-mapas/relieve-galapagos/` |
| `geodatos/scripts/42_carta_nautica.py` | `arte-mapas/carta-nautica/carta_nautica.py` |
| `geodatos/scripts/carta_nautica_emblema.svg` | `arte-mapas/carta-nautica/carta_nautica_emblema.svg` |
| `docs/carta-nautica.md` | `arte-mapas/carta-nautica/LEEME.md` |

Las rutas de los guiones del Mac de Julián se cambiaron por las variables `ENTREGAS` y `GEODATOS_DESCARGAS`. Las piezas que ya estaban en `arte-mapas/` no cambiaron de carpeta.

### Cómo se pone al día una rama a medias

Las ramas que no entraron en `arte/ordenar` siguen con sus carpetas de antes. Cuando `arte/ordenar` esté en `main`, quien retome la pieza hace esto (y no vuelve a subir a la rama vieja sin ponerla al día):

| PR | Rama | Carpeta en la rama | Carpeta nueva | Qué hacer |
|---|---|---|---|---|
| 164 | `mayait/relieve-moderno-carta-antigua-2` | `arte-mapas/archipielago-con-fondo-marino/` | la misma | `git merge origin/main`: solo entra su `ficha.json`. Cambia sus rutas `/Users/…` por `ENTREGAS` y `GEODATOS_DESCARGAS`. |
| 167 | `mayait/relieve-moderno-carta-antigua-4` | `arte-mapas/serie-de-islas-en-hojas/` | la misma | `git merge origin/main`. Los guiones que estaban sin subir en el espacio `batfish` están en la rama `arte/en-proceso`, carpeta `serie-de-islas-en-hojas/pendiente-sin-subir/`: muévelos a la carpeta de la pieza, aplica `02_piel_cuadrangulo.patch` y borra esa carpeta. |
| 170 | `mayait/mapa-madera-galapagos` | `arte/mapa-madera/` | `arte-mapas/mapa-madera/` | **Hecho el 20-dic-2026.** Primero `git merge origin/main` (entra la ficha), luego `git mv arte/mapa-madera/* arte-mapas/mapa-madera/` (también `.gitignore`) y arregla las rutas relativas a la raíz (`parents[…]`). Lo que estaba sin subir en `weakfish` está en `arte/en-proceso`, carpeta `mapa-madera/pendiente-sin-subir/` (`07_comparar.py` y un parche con rutas `arte/mapa-madera/`: aplícalo antes de mover). |

Las piezas que solo estaban en el Mac (pósters 04 y 15, composiciones de FitzRoy, islas en cuatro paletas, versiones modernas, colección Galápagos, arte con fotos, restauración AGS 1948 y su versión 3D, pósters modernos) están en la rama común `arte/en-proceso`, ya en sus carpetas nuevas. En `arte/ordenar` solo tienen la ficha y, salvo las tres que traen el LEEME de entregas (restauración AGS 1948, su versión 3D y pósters modernos), un LEEME corto que dice «en proceso».
