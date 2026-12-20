# Banco de relieve · receta «vintage» para los volcanes de Galápagos

Banco de pruebas de la colección «Art Galápagos». Busca qué receta de relieve sombreado sirve para los volcanes de escudo, que son muy tendidos. No produce un mapa terminado: produce **la receta** que usan los demás mapas.

## Estado y formatos

- **referencia**.

Los archivos no van a git: están en la carpeta de entregas, en `versiones-opus/banco-de-relieve/`. Esta tabla sale del inventario del 20-dic-2026 (`arte-mapas/inventario/`): versiones, tamaños y formatos que existen de verdad, con los píxeles y los ppp medidos en cada TIFF o JPEG. Si cambian los archivos, se vuelve a correr el inventario y se copia de su «Detalle por versión».

Todavía no hay archivos finales con nombre de tamaño (solo avances).

## Dónde se cambia lo habitual

Sacado del código; no se ha vuelto a correr para comprobarlo.

| Qué | Dónde |
|---|---|
| Exageraciones que se prueban | `banco.py`: `EXAGS` |
| Papel y sombra | `banco.py`: `PAPEL`, `TINTA_SOMBRA` |
| Zonas y tamaño | `banco.py --zonas --px` |
| Peso del cielo | `componer.py --cielo-peso` |

## Lo que falta para cumplir las normas

Visto al ordenar la colección (20-dic-2026):

- la tabla de fuentes no tiene la columna «¿Permite venta?» con la atribución exacta de cada una: falta revisarla.
- «Cómo se rehace» no dice cuánto tarda cada paso ni cuánta memoria usa: no se ha medido.
- no hay sección «Decisiones de Julián» con fecha; lo que se sabe está en la nota de la ficha.

## La receta (copiar esto)

| | Una isla (≈ 40–80 km de ancho) | Archipiélago (≈ 300 km) |
|---|---|---|
| Modelo | Copernicus GLO-30, con *resolution bumping* al **50 %**: `z = g + 0,5·(z − g)`, donde `g` es un gaussiano de σ = 1,2 km | igual, a ~200 m/px |
| Mar | plano (0) | GMRT, con una rampa de 1 km desde la costa y **las profundidades a la mitad** (`--mar 0.5`) |
| Exageración vertical | **4×** (relieve/ancho ≈ 1700 m / 67 km en Isabela; 860 m / 49 km en Santa Cruz) | **5×**, con el mar a la mitad (2,5× efectivo) |
| Sol | azimut **315°** (NO), altura **25°**, disco **3°** | igual |
| Luz | Cycles, dos pases: sol solo y cielo blanco solo. Mezcla **65 % sol + 35 % cielo**, cada pase dividido por su mediana en tierra | **55 / 45** |
| Tono | percentiles de la tierra: **5 % → 0,14 · 50 % → 0,64 · 95 % → 1,04** | igual |
| Color de la sombra | se multiplica la piel por `t + (1 − t)·luz`, con t = (0,32 0,19 0,11), un sepia rojizo; lo que pasa de 1 aclara el papel | igual |

Comandos (Blender siempre en cola, con `-t 4`):

```sh
/usr/bin/lockf -k /tmp/art-galapagos-blender.lock \
  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -t 4 \
  -P receta_blender.py -- --dem isla.npy --km-px 0.0334 --px 2000 --salida render/isla
.venv/bin/python -I componer.py --sol render/isla_sol.png --cielo render/isla_cielo.png \
  --piel piel.png --tierra tierra.png --salida isla.png
# archipiélago: añade --exag 5 --mar 0.5 a Blender y --cielo-peso 0.45 a componer.py
```

- `receta_blender.py` es el guion mínimo y comentado. Recibe un `.npy` en metros (fila 0 = norte, con un ~8 % de margen fuera de cuadro), aplica el *bumping* y la escala del mar, arma la malla, pone la cámara ortográfica cenital y saca los pases `_sol` y `_cielo` en gris lineal de 16 bits.
- `componer.py` los multiplica sobre la piel del mapa: papel, curvas y textos ya dibujados en plano y con el mismo encuadre.
- La luz se calcula en gris y la piel se multiplica después; no se usa la textura dentro de Blender. Así el tono se ajusta sin volver a renderizar, y textos y curvas no se deforman.

## Qué se probó (hojas en `salida/`, copiadas a entregas)

Todas las pruebas usan la misma piel (papel, curvas sepia), el mismo encuadre y, en las hojas de técnicas, la misma «exposición»: los percentiles 5, 50 y 95 de la tierra se igualan.

1. **Técnicas** (`hoja-tecnicas-*`):
   - (a) Blender, solo sol;
   - (b) Blender, sol + cielo;
   - (c0) sombreado clásico 315°/45°;
   - (c) multidireccional de gdaldem, reimplementado en numpy;
   - (d) *texture shading* de Leland Brown (FFT, α = 0,5);
   - (d+c) y (d+b), las mezclas al 40 %;
   - (e) *resolution bumping* de Patterson + (b).

   La hoja del archipiélago se cortó al pausar los renders y no se rehízo.
2. **Dramatismo** (`hoja-drama-*`): 6–9× con el sol a 15–20°. **Se pasa.** Las sombras arrojadas tapan flancos enteros con una mancha plana: es la «maqueta deformada». En el archipiélago, a 14–20×, las islas desaparecen entre sombras de montes submarinos.
3. **Moderada** (`hoja-drama2-*`): 3–4×, sol a 20–32°, disco 3° y 8°. Con una curva fija (gamma) el resultado sale lavado.
4. **Tono** (`hoja-tono-*`): la misma luz con cuatro curvas. Gana la «fuerte» (0,14-0,64-1,04).
5. **Receta** (`hoja-receta.png`, `v1`–`v3` a 2000 px).

## Veredicto franco

- **Sirve: (b) + (e).** Cycles con sol bajo y algo de cielo, sobre un modelo con *resolution bumping*. Es lo único que hace leer los volcanes como volcanes: el modelo de 30 m de Galápagos es casi todo rugosidad de lava y bosque (es un DSM), y sin *bumping* la isla parece una lija plana.
- **El cielo (oclusión) es imprescindible.** Sin él (a), las sombras arrojadas son negras y sin forma. Con el 35 % conservan modelado.
- **El tono pesa tanto como la exageración.** El «dramatismo» de las láminas de referencia sale de la curva de tono y de la sombra rojiza, no de exagerar más. Pasar de 4× a 6× empeora; bajar los percentiles oscuros mejora.
- **SIG multidireccional (c):** limpio y barato, sin Blender, pero sin sombras arrojadas. Sirve de respaldo o para miniaturas; no da el aspecto «vintage».
- **Sombreado clásico (c0):** como (c), pero más pobre. No merece la pena.
- **Texture shading (d):** no merece la pena en Galápagos. El escalón de la costa lo domina todo: halo oscuro en el borde, interior blanco. Mezclado al 40 % solo añade grano.
- **Disco del sol:** 0,5° corta las sombras a cuchillo y 8° las vuelve barro; 3° es el punto.
- **Dirección:** 315° (NO). No se barrieron otras direcciones (ver «Falta»).
- **rayshader (f):** no se probó, porque R no está en esta Mac y no valía instalarlo.
- **Batimetría:**
  - Con la misma exageración que la tierra, el fondo (hasta −4000 m) aplasta las islas. **El mar a la mitad** de la exageración de la tierra funciona.
  - Unir fuentes (Copernicus en tierra + GMRT en el mar, con rampa de 1 km) es mejor que GMRT solo, que en tierra es más grueso.
  - GMRT trae rayas de las pasadas de multihaz al sur de Isabela, visibles en la v3. Para el render final conviene suavizar el mar (σ ≈ 1–2 km) o usar SRTM15+ en las zonas rayadas.

## Falta para el render final

- Barridos que no se corrieron (las funciones ya existen en `banco.py`): dirección del sol (270/340/20°), dureza fina, suavizado gaussiano y la hoja de batimetría completa.
- Probar la receta sobre San Cristóbal y Fernandina.
- Suavizar el GMRT del mar contra las rayas.
- Para imprenta: el mismo guion con `--px` al tamaño final, 128 muestras o más, y modelo a resolución completa (30 m) en las islas.

## Fuentes y licencias

- Relieve: Copernicus DEM GLO-30, © DLR e.V. 2010-2014 y © Airbus Defence and Space GmbH 2014-2018, provisto bajo COPERNICUS por la Unión Europea y la ESA. Uso libre con atribución.
- Batimetría: GMRT (Global Multi-Resolution Topography, Ryan et al. 2009), CC BY 4.0.
- Teselas leídas de los workspaces `seadevil` (Copernicus) y `weakfish` (GMRT), sin escribir en ellos.

## Reproducir

```sh
python3 -m venv .venv && .venv/bin/pip install numpy scipy rasterio pillow
.venv/bin/python -I prep.py --cop <carpeta teselas Copernicus> --gmrt <gmrt.tif>
.venv/bin/python -I banco.py tecnicas|drama|drama2|tono|final [--zonas …] [--px 1100]
```

`zonas.json` fija los tres encuadres. `datos/`, `render/` y `salida/` no se suben al repositorio.
