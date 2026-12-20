# Art Galápagos · Serie de islas en hojas (`serie-de-islas-en-hojas`)

Serie de cuatro cuadrángulos topográfico-hidrográficos del mismo tamaño y la misma mano —**Isla Santa Cruz (Hoja I), Isla San Cristóbal (Hoja II), Isla Floreana (Hoja III) e Isla Santiago (Hoja IV)**— inspirados en los cuadrángulos del USGS con relieve de Scott Reinhard. Diseñados para colgarse por separado, en fila horizontal o en cuadrícula de 2 × 2.

## Método híbrido (cero fuentes de pago, 100 % apto para uso comercial)

No existen en línea escaneos gratuitos en dominio público de hojas topográficas o náuticas individuales a gran escala para las cuatro islas (las cartas NGA 22521–22549 en papel cuestan USD $28 c/u y los escaneos digitales de Stanford son de Land Info, restringidos; la licencia gratuita del IGM Ecuador prohíbe expresamente la venta). Por eso reconstruimos la hoja entera combinando:

1. **Base histórica real (dominio público):** *Admiralty Chart No. 1375 — Archipiélago de Colón (Galapagos Islands)*, publicada en 1953 sobre cartas del gobierno de EE. UU. hasta 1946 (Wikimedia Commons, 16 342 × 11 237 px). Aporta el grano real de papel de archivo, la paleta litográfica y la subcapa marina grabada (sondeos en brazas, isóbatas punteadas y arcos de rosa de los vientos), alineada sobre WGS 84 por retícula y correlación costera, sin umbral duro y con los destellos violetas de faros posteriores neutralizados.
2. **Cartografía vectorial reconstruida a resolución nativa (datos abiertos):** curvas de nivel cada 25 m (maestras cada 100 m) y costa desde **Copernicus DEM GLO-30**; vías, pistas, poblados, lagunas interiores, cobertura vegetal y toponimia desde **OpenStreetMap (ODbL)**; marco graduado al minuto, retícula geográfica, cabecera en tres columnas, mapa índice del archipiélago, barras de escala y emblema de Art Galápagos dibujados a resolución exacta de impresión.
3. **Relieve tridimensional en Blender Cycles:** receta del banco de relieve de Art Galápagos (PR #157 y #158) sobre Copernicus DEM GLO-30 con *resolution bumping* (σ = 1,2 km, peso fino 0,50), sol rasante del noroeste (315°, altura 24°, disco 3°) y pase independiente de cielo difuso en 16 bits lineales, compuestos sobre la piel con protección de tinta para no lavar textos ni curvas.

## Guiones

- `islas.json`: definición declarativa de las cuatro hojas (encuadres, escalas, equidistancias, exageración vertical y toponimia curada).
- `01_preparar_datos.py`: recorta el mosaico Copernicus DEM GLO-30 (con 10 % de margen para sombras), calibra la retícula Mercator de la carta de 1953, ajusta el corrimiento local por isla y extrae la muestra limpia de papel de archivo.
- `02_piel_cuadrangulo.py`: genera la piel cartográfica híbrida completa y la máscara de protección de tinta a cualquier altura (`--alto 2000` para vista previa, `--alto 7016` para A2 a 300 ppp).
- `03_relieve_blender.py`: renderiza los pases `_sol.png` y `_cielo.png` en Blender Cycles (admite `--subventana` para recortes al 100 % sin renderizar la lámina entera).
- `04_componer.py`: aplica la curva tonal por percentiles, la sombra sepia-oliva y las sombras arrojadas sobre el mar plano (`reinhard` y `suave`).
- `05_montaje_y_recortes.py`: genera los montajes de galería (2 × 2 y en fila) a 2000 px y los tres recortes de 1500 × 1000 px al 100 % de A2 (300 ppp).
- `correr_todo.sh`: ejecuta el flujo completo respetando los candados (`/tmp/art-galapagos-ligero.lock` y `/tmp/art-galapagos-blender.lock`), `nice -n 10` y 4 hilos en Blender.

Los escaneos, DEM, datos OSM, fuentes tipográficas y renders quedan en `datos/`, `render/` y `salida/` (excluidos en `.gitignore`).

## Fuentes y licencias

| Fuente | Uso en la pieza | Licencia | ¿Permite venta? | Atribución |
|---|---|---|---|---|
| Admiralty Chart No. 1375 (1953, sobre cartas de EE. UU. hasta 1946) | Textura de papel y subcapa marina grabada | Dominio público (UK Crown Copyright expirado) | Sí | Carta del Almirantazgo n.º 1375 (1953, dominio público) |
| Copernicus DEM GLO-30 | Relieve 3D, costa y curvas de nivel | Licencia Copernicus (UE / ESA) | Sí | Copernicus DEM GLO-30 (© DLR e.V. 2010–2014 y © Airbus Defence and Space GmbH 2014–2018, provisto bajo COPERNICUS por la UE y la ESA) |
| OpenStreetMap | Vías, poblados, lagunas, cobertura vegetal y toponimia | ODbL 1.0 | Sí | © colaboradores de OpenStreetMap (ODbL) |
| Old Standard TT, Cormorant Garamond, Jost | Tipografía de cuadrángulo y marginalia | SIL OFL 1.1 | Sí | Tipografías bajo SIL OFL 1.1 |
| Emblema Art Galápagos (`emblema-art-galapagos.svg`) | Sello editorial en el pie | Propio de Art Galápagos | Sí | Art Galápagos · USFQ · SOS Galápagos |

## Reproducir

```sh
bash arte-mapas/serie-de-islas-en-hojas/correr_todo.sh \
  /Users/julian/.orca/bots/sosgalapagos/entregas/relieve-sobre-carta/serie-de-islas-en-hojas
```

Requiere el entorno Python en `geodatos/.venv` (`numpy`, `scipy`, `rasterio`, `pillow`, `matplotlib`, `scikit-image`), `rsvg-convert`, Blender en `/Applications/Blender.app`, las teselas Copernicus en `geodatos/descargas/dem/`, la carta de 1953 en `datos/fuentes_historicas/admiralty_1375_1953.jpg`, el extracto OSM en `datos/osm/galapagos_4islas.json` y las fuentes SIL OFL en `datos/fuentes/`.
