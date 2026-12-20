# Póster 03 · Gabinete de grabados

Collage de grabados y litografías de fauna, de 1791 a 1902, con la línea intacta y tintas planas debajo. Tres láminas: la isla hecha de animales (v1), los animales sobre la carta de 1908 (v2) y un friso de diez (v3). Los másteres no se versionan. Son láminas para mirar, no para navegar.

## Estado y formatos

- **terminada**.

Los archivos no van a git: están en la carpeta de entregas, en `posters/03-gabinete-de-grabados/`. Esta tabla sale del inventario del 20-dic-2026 (`arte-mapas/inventario/`): versiones, tamaños y formatos que existen de verdad, con los píxeles y los ppp medidos en cada TIFF o JPEG. Si cambian los archivos, se vuelve a correr el inventario y se copia de su «Detalle por versión».

| Versión | Tamaño | Formatos | Píxeles y ppp reales |
|---|---|---|---|
| `v1-isla-collage` | A0 | JPEG, PDF, TIFF | 9933 × 14043 px, 300 ppp |
| `v1-isla-collage` | A1 | JPEG, PDF, TIFF | 7016 × 9933 px, 300 ppp |
| `v1-isla-collage` | A2 | JPEG, PDF, TIFF | 4961 × 7016 px, 300 ppp |
| `v2-carta-1908` | A0 | JPEG, PDF, TIFF | 9933 × 14043 px, 300 ppp |
| `v2-carta-1908` | A1 | JPEG, PDF, TIFF | 7016 × 9933 px, 300 ppp |
| `v2-carta-1908` | A2 | JPEG, PDF, TIFF | 4961 × 7016 px, 300 ppp |
| `v3-friso` | A1 | JPEG, PDF, TIFF | 9933 × 7016 px, 300 ppp |
| `v3-friso` | A2 | JPEG, PDF, TIFF | 7016 × 4961 px, 300 ppp |
| `v3-friso` | A3 | JPEG, PDF, TIFF | 4961 × 3508 px, 300 ppp |

## Dónde se cambia lo habitual

Sacado del código; no se ha vuelto a correr para comprobarlo.

| Qué | Dónde |
|---|---|
| Colores | `taller.py`: `COLOR`, `NOMBRES`, `TINTA` |
| Resolución y recortes | `06_exporta.py`: `PPP`, `RECORTES` |

## Lo que falta para cumplir las normas

Visto al ordenar la colección (20-dic-2026):

- «Cómo se rehace» no dice cuánto tarda cada paso ni cuánta memoria usa: no se ha medido.
- no hay sección «Decisiones de Julián» con fecha; lo que se sabe está en la nota de la ficha.

## Cómo se rehace

```bash
python -m venv ve && ve/bin/pip install -r requirements.txt
export GABINETE=~/.cache/gabinete     # escaneos, máscaras y planchas
export GEODATOS=…/geodatos            # costa OSM y descargas/dem (Copernicus)
export EMBLEMA=…/emblema-art-galapagos.svg   # por omisión, en la carpeta de trabajo
python 01_baja.py                     # escaneos, letras y modelo de recorte
python 03_segmentar.py                # silueta de cada animal (figuras.json)
python 04_planchas.py                 # tinta, forma y zonas de color (color.json)
python 05_carta.py full.jpg           # tinta de la carta de 1908
python 06_exporta.py v1 <salida>      # también v2 y v3: TIFF, JPEG, PDF, vista y recortes
python 07_hoja.py <salida>
```

Para una prueba rápida: `python lamina.py v1 60 prueba.png`. Las posiciones están en `V1`, `V2` y `V3`, en milímetros. `muestrario.py` saca una hoja con todas las figuras.

El recorte usa Segment Anything (Apache 2.0) a partir de puntos marcados a mano: solo separa la figura del papel, no dibuja nada.

## Fuentes

| Figuras | Obra y lámina | Escaneo | Píxeles | Licencia | ¿Permite venta? |
|---|---|---|---|---|---|
| Iguana marina, iguana terrestre, tortuga carey | *Brehms Tierleben*, 3.ª ed., vol. 7, 1892 | [Internet Archive](https://archive.org/details/brehmstierlebena71892breh), n103, n106, n648 | 3147 × 4842 | Dominio público | Sí |
| Fragata, rabijunco, garza, flamenco | *Brehms Tierleben*, vol. 6, 1892 | [Internet Archive](https://archive.org/details/brehmstierlebena61892breh), n615, n619, n530, n588 | 3110 × 4838 | Dominio público | Sí |
| Búho | *Brehms Tierleben*, vol. 5, 1891 | [Internet Archive](https://archive.org/details/brehmstierlebena51891breh), n220 | 3136 × 4823 | Dominio público | Sí |
| Lobo marino (W. Kuhnert) | *Brehms Tierleben*, vol. 2, 1890 | [Internet Archive](https://archive.org/details/brehmstierlebena21890breh), n372 | 3194 × 4803 | Dominio público | Sí |
| Delfín, cachalote | *Brehms Tierleben*, vol. 3, 1891 | [Internet Archive](https://archive.org/details/brehmstierlebena31891breh), n675, n688 | 3122 × 4858 | Dominio público | Sí |
| Caballito, pez erizo, tiburón martillo | *Brehms Tierleben*, vol. 8, 1892 | [Internet Archive](https://archive.org/details/brehmstierlebena81892breh), n450, n459, n489 | 3126 × 4851 | Dominio público | Sí |
| Tortugas gigantes (G. Mützel) | R. Lydekker, *The Royal Natural History*, 1896 | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Engraving_of_Giant_Tortoises_of_the_Gal%C3%A1pagos_Islands_from_%22The_Royal_Natural_History%22_edited_by_Richard_Lydekker_(1896).jpg) | 4800 × 7200 | Dominio público | Sí |
| Águila pescadora, golondrina de tormenta | *The Royal Natural History*, vol. 4 | [Internet Archive](https://archive.org/details/royalnaturalhist04lydeuoft), n198, n568 | 2528 × 3744 y 2496 × 3860 | Dominio público | Sí |
| Piquero de patas azules (Terrier) | A. Milne-Edwards, *Recherches sur la faune des régions australes* | [Internet Archive](https://archive.org/details/recherchessurlaf31edwa), n202 | 2128 × 3516 | Dominio público | Sí |
| Cormorán no volador (J. G. Keulemans) | *Novitates Zoologicae* IX, 1902, lám. X | [Internet Archive](https://archive.org/details/novitateszoologi09lond), n456 | 1757 × 2734 | Dominio público | Sí |
| Gavilán, cucuve, pinzones, paloma (J. y E. Gould) | *The Zoology of the Voyage of H.M.S. Beagle: Birds*, 1841 | [Internet Archive](https://archive.org/details/zoologyofvoyageo31841fitz), n182, n212, n252, n262, n270 | ≈ 3050 × 4064 | Dominio público | Sí |
| Lagartija de lava | F. Steindachner, *Die Schlangen und Eidechsen der Galapagos-Inseln*, 1876 | [Internet Archive](https://archive.org/details/Dieschlangenund00n), n32 | 3236 × 4432 | Dominio público | Sí |
| Zayapa | *Encyclopédie méthodique*, lám. 305; Iconographia Zoologica, Universidad de Ámsterdam | [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Grapsus_pictus_-_-_Print_-_Iconographia_Zoologica_-_Special_Collections_University_of_Amsterdam_-_UBAINV0274_094_04_0003.tif) | 2551 × 3296 | Dominio público | Sí |
| Carta de la versión 2 | Carta núm. 1798, Oficina Hidrográfica de EE. UU., 1908 | [Stanford University Libraries](https://purl.stanford.edu/xm057sb2070) | 18611 × 15802 | Marca de dominio público | Sí |
| Costa de la versión 1 | OpenStreetMap | [openstreetmap.org/copyright](https://www.openstreetmap.org/copyright) | vectorial | ODbL | Sí, citando «© colaboradores de OpenStreetMap» (va en el pie) |
| Perfiles de la versión 3 | Copernicus DEM GLO-30 | [Copernicus](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM) | 30 m | Licencia Copernicus | Sí, con el aviso de DLR, Airbus, UE y ESA (va en el pie) |
| Letras | [Playfair Display SC](https://fonts.google.com/specimen/Playfair+Display+SC) y [EB Garamond](https://fonts.google.com/specimen/EB+Garamond) | Google Fonts | vectorial | SIL OFL | Sí |

No se usó ningún escaneo de David Rumsey, Gallica ni Harvard, ni ampliadores o generadores de imagen.

## Nombres

La mayoría de las láminas muestra la especie de Galápagos. Donde el grabado es de un pariente, el rótulo lleva solo el género o la familia, sin prometer más:

- **Lobo marino → *Otariidae*.** El original es un león marino de Steller. No apareció un grabado del lobo de Galápagos (*Zalophus wollebaeki*) que sirviera.
- **Flamenco → *Phoenicopterus*.** El original es el flamenco común (*P. roseus*).
- **Caballito, martillo, fragata y golondrina de tormenta** llevan género o familia por lo mismo.
- **Tortugas → *Chelonoidis niger*,** la especie en sentido amplio. El encargo pedía una tortuga de montura en Española: la puesta ahí es la de cuello más largo de la lámina de Mützel, no un ejemplar de esa isla.
- **Pingüino y albatros de Galápagos no están:** no encontré grabados de época y de dominio público de esas especies.
