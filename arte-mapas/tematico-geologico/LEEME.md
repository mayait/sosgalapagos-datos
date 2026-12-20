# Lavas y vegetación de Galápagos: mapa temático con relieve («tipo geológico»)

Pieza de la colección «Art Galápagos». Sigue el género de los mapas geológicos antiguos con relieve 3D: tintas planas vivas sobre papel crema, relieve de Blender con sombras largas, leyenda con las muestras en resalte, título grabado, marco graduado y un corte al pie.

## Estado y formatos

- **falta el final**. A imprenta Lavas de Isabela.

Los archivos no van a git: están en la carpeta de entregas, en `versiones-opus/tematico-geologico/`. Esta tabla sale del inventario del 20-dic-2026 (`arte-mapas/inventario/`): versiones, tamaños y formatos que existen de verdad, con los píxeles y los ppp medidos en cada TIFF o JPEG. Si cambian los archivos, se vuelve a correr el inventario y se copia de su «Detalle por versión».

Todavía no hay archivos finales con nombre de tamaño (solo avances).

## Dónde se cambia lo habitual

Sacado del código; no se ha vuelto a correr para comprobarlo.

| Qué | Dónde |
|---|---|
| Encuadres | `guiones/comun.py`: `ENCUADRES` |
| Paletas | `guiones/comun.py`: `PALETAS` |
| Leyenda de las clases | `guiones/comun.py`: `CLASES` |
| Exageración y tamaño | `guiones/componer.py --exag-mapa --exag-perfil --lado` |
| Luz del relieve | `guiones/relieve_blender.py --elev --exag --bumping` |
| Datos | variables `TG_COPERNICUS`, `TG_GMRT`, `GEODATOS_DESCARGAS` |

## Lo que falta para cumplir las normas

Visto al ordenar la colección (20-dic-2026):

- la tabla de fuentes no tiene la columna «¿Permite venta?» con la atribución exacta de cada una: falta revisarla.
- «Cómo se rehace» no dice cuánto tarda cada paso ni cuánta memoria usa: no se ha medido.
- no hay sección «Decisiones de Julián» con fecha; lo que se sabe está en la nota de la ficha.

## Lo primero: la fuente (por qué no es un mapa geológico)

Busqué un mapa geológico de Galápagos que se pudiera usar: del IIGE (antes INIGEMM), del USGS, de la Fundación Charles Darwin o del Parque, artículos de acceso abierto sobre Fernandina, Isabela o Santiago, y el Global Volcanism Program (GVP). **No encontré ninguno con licencia abierta.**
- El IIGE vende sus mapas en papel.
- Los artículos traen figuras, no capas, y el más cercano (GSA Today, 2025) es CC BY-NC: no sirve si las láminas se venden.
- El GVP solo da puntos: el volcán, su tipo y su última erupción.

Por eso **no se inventa geología**. Es un mapa temático honesto con el mismo lenguaje gráfico, titulado por lo que es: **«Lavas y vegetación»**.

| En la lámina | Qué es | ¿Dato o interpretación? |
|---|---|---|
| Unidades de color | Clases de ESA WorldCover 2021 (10 m): suelo desnudo o vegetación rala → «Lava y roca desnuda o con vegetación rala»; arbustos → matorral; árboles → bosque; herbazal → pastizal y pampa; cultivos; construcciones; manglar; agua interior | **Dato.** Los nombres de la leyenda son redacción mía, fieles a la clase. La clase 60 mezcla lava reciente y lava antigua poco vegetada: **no se pueden separar** con datos abiertos, así que va en un solo tono |
| Matorral bajo y alto | El matorral se parte por la cota: por debajo y desde **300 m** (Copernicus) | **Interpretación mía**, dicha en la leyenda. Evoca la zona árida y la de transición sin afirmar sus límites reales |
| Generalización | De 10 m a la celda del mapa por moda; tintas suavizadas (gaussiana de σ = 1,6–2 px por clase, gana la mayor); manchas de menos de 60 px fundidas con su vecina | Cartografía (no cambia qué es cada cosa, solo el detalle) |
| Relieve | Copernicus GLO-30 | Dato, exagerado (ver «Parámetros») |
| Veriles finos del mar (200, 1000, 2000 y 3000 m) | GMRT | Dato |
| Volcanes y «última erupción» | GVP (Smithsonian), años tal cual: Fernandina 2024, Wolf 2022, Sierra Negra 2018, Cerro Azul 2008, Alcedo 1993, Marchena 1991, Santiago 1906, Darwin 1813, Ecuador c. 1150. Sin cartela los que el GVP no fecha | Dato |
| Corte al pie | Perfil real de 297 km por Fernandina, Alcedo, Santa Cruz y San Cristóbal: Copernicus en tierra y GMRT en el mar, con exageración rotulada. El cuerpo va en un relleno neutro con una banda fina del color de la superficie | Dato. **No hay estratos inventados** |

## Versiones (vista previa de 2000 px de lado largo)

| | Encuadre | Paleta |
|---|---|---|
| `v1-archipielago-litografia.png` | Archipiélago entero (apaisado, leyenda a la izquierda) | Litografía: fiel a la referencia, tintas vivas apagadas por el papel |
| `v2-isabela-fernandina-litografia.png` | Isabela y Fernandina (vertical, como la referencia) | Litografía |
| `v3-isabela-fernandina-atrevida.png` | Isabela y Fernandina | Atrevida, propia: lava casi negra violácea, naranjas de cadmio, verde esmeralda |
| `v4-archipielago-atrevida.png` | Archipiélago | Atrevida |

`hoja-de-contacto.png` las pone lado a lado.

**Recomiendo la v2** (Isabela y Fernandina, litografía).
- Es la más cercana al género. Los seis volcanes de escudo y sus calderas se leen solos, y el formato vertical recibe bien el título, la leyenda y el corte.
- La v3 es la alternativa si se quiere una pieza más gráfica.
- En el archipiélago (v1) las islas quedan pequeñas y el relieve pierde fuerza a esa escala. Es mejor como mapa de conjunto que como cuadro.

## Parámetros

- **Receta del banco de relieve** (`entregas/versiones-opus/banco-de-relieve/RECETA.md`):
  - *resolution bumping* al 50 % (`z = g + 0,5·(z − g)`, con g gaussiano de σ = 1,2 km);
  - exageración **×4** en Isabela y **×5** en el archipiélago;
  - sol a **315°** y **25°** de altura, con un disco de **3°**;
  - Cycles con 24 muestras y eliminación de ruido.
- **Pases de luz:**
  - dos pases, sol solo y cielo solo, mezclados 65/35 (55/45 en el archipiélago);
  - curva de tono por percentiles de la tierra: 5 % → 0,14, 50 % → 0,64 y 95 % → 1,04;
  - la sombra se tiñe de sepia rojizo (t = 0,32 · 0,19 · 0,11).
- **Mar:** plano, como en la referencia. La tierra se alza sobre él con un escalón de costa de 60 m reales, para que la sombra caiga sobre el papel.
- **Pruebas descartadas:** sobre Sierra Negra probé ×2,5, ×4 y ×7, con el sol a 20 y 32° y una curva gamma. A ×7 y 20° la sombra tapa flancos enteros. El dramatismo sale de la curva de tono, no de exagerar más.
- **Corte:** su exageración baja hasta caber en la caja: ×9 en Isabela y ×5 en el archipiélago (va rotulada).

## Fuentes y licencias

- Cobertura: © ESA WorldCover project 2021 / Contains modified Copernicus Sentinel data (2021) processed by ESA WorldCover consortium. CC BY 4.0.
- Relieve: Copernicus DEM GLO-30, © DLR e.V. 2010-2014 y © Airbus Defence and Space GmbH 2014-2018, provisto bajo COPERNICUS por la Unión Europea y la ESA.
- Fondo marino: GMRT, Global Multi-Resolution Topography (Ryan et al., 2009). CC BY 4.0.
- Volcanes: Global Volcanism Program, *Volcanoes of the World*, Smithsonian Institution (servicio WFS). Se cita.
- Tipos de letra del sistema (Copperplate, Baskerville, Gill Sans): solo se usan para la imagen.
- Las teselas de Copernicus y GMRT se leen de los workspaces `seadevil` y `volute` sin escribir en ellos. Las rutas se cambian con `TG_COPERNICUS` y `TG_GMRT`.

## Reproducir

Desde esta carpeta, con un Python que tenga `requirements.txt`:

```sh
# datos/ (no va a git): WorldCover (4 teselas) y los volcanes del GVP
mkdir -p datos/wc datos/gvp
for t in S03W093 N00W093 S03W090 N00W090; do curl -so datos/wc/$t.tif \
  https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_${t}_Map.tif; done
curl -so datos/gvp/holoceno.json "https://webservices.volcano.si.edu/geoserver/GVP-VOTW/ows?service=WFS&version=1.0.0&request=GetFeature&typeName=GVP-VOTW:Smithsonian_VOTW_Holocene_Volcanoes&outputFormat=application/json&bbox=-92.2,-1.8,-88.8,1.8"
python -I guiones/preparar.py                     # rejillas
B="/usr/bin/lockf -k /tmp/art-galapagos-blender.lock /Applications/Blender.app/Contents/MacOS/Blender -b -t 4"
$B -P guiones/relieve_blender.py -- isabela --exag 4 --elev 25 --blando 3 --escalon 60 --muestras 24 --salida salida/isabela/r2
$B -P guiones/relieve_blender.py -- archipielago --exag 5 --elev 25 --blando 3 --escalon 60 --muestras 24 --salida salida/archipielago/r2
python -I guiones/componer.py archipielago litografia salida/archipielago/r2 salida/v1-archipielago-litografia.png --exag-mapa 5 --peso-cielo 0.45
python -I guiones/componer.py isabela litografia salida/isabela/r2 salida/v2-isabela-fernandina-litografia.png --exag-mapa 4
python -I guiones/componer.py isabela atrevida salida/isabela/r2 salida/v3-isabela-fernandina-atrevida.png --exag-mapa 4
python -I guiones/componer.py archipielago atrevida salida/archipielago/r2 salida/v4-archipielago-atrevida.png --exag-mapa 5 --peso-cielo 0.45
python -I guiones/contactos.py
```

## Qué haría falta para el render final

1. **Resolución:** subir `px` en `comun.py` hasta la de imprenta (60 × 80 cm a 300 ppp ≈ 7000 × 9400 px). En Isabela eso pide la malla de 30 m a resolución completa (≈ 1 vértice por píxel) y 128 muestras o más. El texto se escala con la lámina: hoy los tamaños están en píxeles de la vista previa, y habría que pasarlos a milímetros.
2. **Cartelas:** revisar a mano la posición de las cartelas y rótulos a tamaño final.
3. **Pie:** poner la atribución completa de las licencias, como en este LEEME.
4. **Marca:** usar el emblema de Art Galápagos cuando exista. Hoy la marca es solo texto.
5. **Islas que faltan:**
   - el encuadre del archipiélago deja fuera Darwin y Wolf (al norte); podrían ir en un recuadro;
   - el filtro de manchas borra islotes de menos de ~2 px, como Plaza y Daphne, y el render final debería conservarlos;
   - el sur de Floreana y Española queda cerca del marco.
6. **Datos:** si algún día aparece un mapa geológico con licencia abierta (por ejemplo, si el IIGE libera su cartografía), `componer.py` acepta otra «piel» cambiando `tintas()`.
