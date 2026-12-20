# Estado · hoja antigua con relieve (20-dic-2026)

## Entregado
- Carta de FitzRoy (1841) con relieve, segunda versión (tinta sin umbral duro, luz sin parches): láminas A1 (la recomendada), A2 y A0 y máster de 1000 × 1333 mm, a 300 ppp, cada una en TIFF, JPEG y PDF; el máster también en TIFF de 16 bits. Están en `~/.orca/bots/sosgalapagos/entregas/hoja-antigua-relieve/`, con recortes al 100 % y al 300 % en `avances/`.
- Carta de 1953: vistas 02 (sepia) y 03 (tinta de color) en `avances/`. Su render de impresión no está hecho.

## Pendiente
- Revisar con navegador las bibliotecas que bloquean las consultas automáticas (lista en `LEEME.md`). Si aparece un escaneo mejor que permita venta, se vuelve a correr todo con `HOJA_ESCANEO`.
- Carta de 1953 a tamaño de impresión, con la misma regla de formatos.
- Tower y los islotes menores de 1 km quedan planos: no casan solos con el relieve de hoy.

## Para retomar
Los comandos están en `LEEME.md`. El render por teselas salta las que ya existen; si se cambia el ajuste o la receta de la luz hay que usar otra `carpeta` o borrar la que hay. Las teselas de la versión entregada están en `geodatos/descargas/hoja-antigua/1841/teselas_c/`.
