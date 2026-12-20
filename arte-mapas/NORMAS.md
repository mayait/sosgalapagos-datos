# Normas de Art Galápagos en el repositorio

Valen para toda persona o agente que toque `arte-mapas/`. Salen de lo que pidió Julián el 19 y el 20-dic-2026: «Quiero que todo vaya llegando al repositorio de forma organizada, estructurada y que luego podamos hacer los cambios que hagan falta» y «todos tenemos un inventario de todo lo que se está haciendo y de todos los formatos que tiene». Lee también el [`AGENTS.md`](../AGENTS.md) del repositorio.

## Dónde va

- Todo el arte vive en `arte-mapas/`. Nada nuevo en `arte/`, `laminas/` ni `geodatos/scripts/`.
- Una carpeta por pieza: `arte-mapas/<pieza>/`. Las series llevan subcarpetas: `arte-mapas/posters/<nn-nombre>/`, `arte-mapas/fitzroy-zonas/<tanda>/`, `arte-mapas/carta-1953-relieve/<versión>/`.
- Código que usan varias piezas (la tinta de FitzRoy, el revelado, las mallas): una sola copia, en la carpeta de la pieza de la que salió, y las demás la importan desde allí. No se copia. Ejemplos: `fitzroy-zonas/*` y `carta-1953-relieve/tinta-de-epoca` importan `hoja-antigua-relieve/`; `relieve-galapagos/esculpido_stl.py` importa `relieve-stl/`.

## Qué se sube y qué no

- Se sube: guiones, configuraciones, textos, LEEME, la ficha, emblemas en SVG y tipografías libres **con su licencia al lado** (`fuentes/OFL-….txt`).
- No se sube: TIFF, JPEG, PDF, PNG, STL, rejillas (`.npy`, `.npz`), escaneos ni renders. El repositorio es público y las láminas son para vender; además pesan más de 20 GB. Se quedan en la carpeta de entregas y el inventario dice dónde. El `.gitignore` de `arte-mapas/` ya los deja fuera; cada pieza puede añadir el suyo.
- Sin claves ni rutas personales (`/Users/…`, `~/…`) en el código. Las carpetas se pasan por argumento o por variable de entorno, con un valor por omisión relativo al repositorio:

| Variable | Qué es | Valor por omisión |
|---|---|---|
| `ENTREGAS` | La carpeta de entregas (las láminas terminadas y sus avances) | `entregas` |
| `GEODATOS_DESCARGAS` | Datos descargados (DEM, GMRT, GEBCO, escaneos, tipografías) | `geodatos/descargas` |
| `ARTE_TRABAJO` | Carpeta temporal de trabajo | `trabajo` |
| `EMBLEMA_SVG` | El emblema de Art Galápagos, en las piezas que lo leen así | `$ENTREGAS/carta-galapagos/emblema-art-galapagos.svg` |

Algunas piezas tienen además sus propias variables (`DEM_DIR`, `RELIEVE_STL`, `NG07_SALIDA`…): están en su LEEME.

## El LEEME de cada pieza

1. Qué es, en dos frases, y su estado: en proceso, falta el final, faltan formatos, terminada o descartada.
2. Versiones, con una línea de cada una.
3. Tabla de formatos: versión, tamaño, ppp reales, TIFF, JPEG, PDF (o STL, SVG) y cuál se recomienda. Los tamaños y los ppp salen del inventario (`inventario/INVENTARIO.md`, «Detalle por versión»), no de memoria.
4. Cómo rehacerla: órdenes exactas, en orden, qué descarga, cuánto tarda y cuánta memoria usa.
5. Dónde se cambia lo habitual: títulos, colores, tamaños, encuadre y luz (archivo y variable).
6. Fuentes y licencias, con la columna «¿Permite venta?» y la atribución exacta.
7. Decisiones de Julián sobre la pieza, con fecha.

Lo que no se ha podido comprobar se dice («sin comprobar»), no se supone.

## La ficha y el inventario

- Cada pieza tiene una sola ficha, `arte-mapas/<pieza>/ficha.json`, con `titulo`, `grupo`, `estado`, `nota`, `item`, `pr` y `entregas` (su carpeta dentro de la carpeta de entregas). Si una carpeta de código sirve a dos piezas, la ficha es una lista con las dos. Es la única fuente: así dos ramas nunca editan el mismo archivo.
- `inventario/inventario.py` lee las fichas y los archivos finales de la carpeta de entregas, y escribe `inventario/INVENTARIO.md` e `inventario/inventario.csv`, que no se editan a mano:

  ```sh
  geodatos/.venv/bin/python -I arte-mapas/inventario/inventario.py "$ENTREGAS"
  ```

  Con Pillow mide además los píxeles de cada TIFF y JPEG y calcula los ppp reales; sin Pillow corre igual con `python3`.
- Al terminar tu turno: actualiza tu ficha, corre el inventario y comprueba que tu pieza sale con todas sus versiones, tamaños y formatos. Si avisa «SIN CATALOGAR» o «CARPETA SIN FICHA», falta una ficha.
- Nombres de archivo que el inventario entiende: `<versión>_<A0|A1|A2|A3|NNNxNNNmm>_300ppp.tif`, `….jpg`, `<versión>_<tamaño>.pdf`; el de 16 bits termina en `_16bits.tif`. No cuenta lo que está en `avances/`, `trabajo/`, `recortes/`, `control/` ni `vistas/`.

## Ramas y pull requests

- Una rama por pieza, con nombre `arte/<pieza>`, salida de `main` al día. Un cambio a una pieza que ya está en `main` es otra rama corta, no una copia de la carpeta.
- El trabajo a medias que aún no tiene rama propia va en la rama común `arte/en-proceso`, en la carpeta de su pieza, no en una rama nueva.
- Nunca una rama apilada sobre otra pieza sin fusionar.
- Nada se queda sin guardar: al acabar el turno, o al pausar, `git status` limpio y la rama subida, aunque esté a medias (pull request en borrador).
- El pull request dice qué pieza es, su estado y qué falta. Con la pieza terminada y revisada se fusiona en `main` y su rama se borra.
- Commits como en el resto del repositorio: `tipo(arte-mapas): descripción`, en español.

## Formatos de impresión (Julián, 19 y 20-dic-2026)

- Página de la serie A (1:√2), vertical u horizontal según la pieza. Si el arte tiene otra proporción, va centrado con márgenes; no se recorta ni se deforma.
- Máster al mayor tamaño A que la fuente sostenga con detalle real: objetivo A0 a 300 ppp; como mínimo A0 a 200 ppp o, si no, A1, y se dice el motivo. Desde el máster, un archivo por tamaño (A0, A1, A2, A3) con márgenes y pie reajustados. El texto más pequeño debe medir 5 pt o más; el tamaño donde no se lea no se entrega.
- Cada tamaño en TIFF y en JPEG de muy alta calidad, y un PDF de imprenta:
  - TIFF sin pérdida (RGB de 8 bits, LZW o Deflate), perfil sRGB incrustado y la resolución escrita. Si el render tiene degradados suaves, además el máster del tamaño mayor en TIFF de 16 bits.
  - JPEG de calidad 95 o más, 4:4:4, línea base, sRGB y la misma resolución; sale del TIFF del mismo tamaño.
  - PDF: en las piezas vectoriales, el vectorial; en las de imagen, la imagen envuelta sin recomprimir (`img2pdf`). Sin pasar a CMYK.
- Siempre un máster de alta calidad de cada versión que se enseñe, aunque sea un borrador de estilo (Julián, 20-dic): nada se entrega solo como vista de 2000 px.
- Más de 300 ppp solo donde Julián lo pida (el póster 06 va a 600 ppp). En las piezas que salen de un escaneo, exportar a más no añade detalle: se dicen los ppp reales.
- Antes de entregar, mira el A0 al 100 % y al 300 % en la tinta fina, el relieve y el texto pequeño.
- Un proceso pesado a la vez: un solo Blender, detrás de `/usr/bin/lockf -k /tmp/art-galapagos-blender.lock`, y los pasos de más de 4 GB detrás de `/usr/bin/lockf -k /tmp/art-galapagos-memoria.lock`, con `nice -n 10`.

## Uso comercial (Julián, 19-dic-2026: «Es para vender como arte»)

- Toda fuente (datos, escaneos, tipografías, texturas, emblemas) debe permitir uso comercial. Sirven dominio público, CC0, CC BY, ODbL, Copernicus, SIL OFL y Apache. No sirven CC BY-NC ni «solo uso educativo o no comercial» (por ejemplo WDPA, o los escaneos de David Rumsey o de Harvard con esa condición).
- Si una fuente no permite venta, se sustituye por otra o se quita esa capa, y se dice.
- La tabla de fuentes del LEEME lleva la columna «¿Permite venta?» y la atribución exacta, que va también en el pie de la lámina.
- Son piezas decorativas: no sirven para navegar ni son datos oficiales (regla 3 de `AGENTS.md`). Lo dice la lámina, como cualquier cosa que sale de la página.
- Licencia del código: Apache 2.0, con el aviso de autoría de dos líneas al principio de cada guion (regla 8 de `AGENTS.md`).
