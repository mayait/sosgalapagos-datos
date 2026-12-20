# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Relieve en STL · escribe el LEEME de la entrega con las medidas leídas de cada archivo.  python leeme.py SALIDA"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import alturas as A  # noqa: E402

T = os.environ.get("TRABAJO", os.path.join(A.RAIZ, "geodatos", "descargas", "relieve-stl"))
d = json.load(open(os.path.join(T, "medidas.json")))
c = lambda v, n=1: f"{v:.{n}f}".replace(".", ",")
mil = lambda v: f"{v:,}".replace(",", " ")


def tabla(filtro):
    f = ["| Pieza | Escala | Dorso (mm) | Relieve (mm) | Grosor total (mm) | Yeso (ml) | Molde por fuera (mm) | Triángulos: positivo / ligero / molde |",
         "|---|---|---|---|---|---|---|---|"]
    for k, v in d.items():
        if not filtro(k):
            continue
        p, l, m = (v["archivos"][t] for t in ("positivo", "ligero", "molde"))
        f.append(f"| {v['nombre']} | 1:{mil(v['escala'])} | {c(p['mm'][0])} × {c(p['mm'][1])} | {c(v['relieve_mm'])} | {c(p['mm'][2])} | "
                 f"{round(p['volumen_ml'])} | {c(m['mm'][0])} × {c(m['mm'][1])} × {c(m['mm'][2])} | "
                 f"{mil(p['triangulos'])} / {mil(l['triangulos'])} / {mil(m['triangulos'])} |")
    return "\n".join(f)


suma = {s: sum(v["archivos"]["positivo"]["volumen_ml"] for k, v in d.items() if k.startswith("caldera-") and k.endswith(s)) / 1000 for s in ("100mm", "150mm")}
pl = d["calderas-las-doce_plancha"]
corte = lambda k: d[k]["recorte_pendiente_max_mm"]
txt = f"""# Calderas de Galápagos en yeso

Los doce cuadros del póster 01, «Calderas de Galápagos», como placas para vaciar en yeso: mismos encuadres de 12 × 12 km, misma exageración y todas a la misma escala. Sin lagos, curvas ni letras: solo la forma.

Las fotos son cálculos hechos con estos mismos STL, no piezas reales: `vista-relieve.jpg` (las doce desde arriba) y `vista-relieve_perspectiva.jpg`. Cada una va también en TIFF de 16 bits.

## Qué hay

| Carpeta | Contenido |
|---|---|
| `1-calderas_100mm/` | Las doce placas sueltas, cara de 100 mm |
| `1-calderas_150mm/` | Las mismas, cara de 150 mm. Con más detalle: no es la de 100 ampliada |
| `2-las-doce-en-una-plancha/` | Las doce en una sola plancha, con la retícula del póster (3 × 4) |
| `3-` a `6-` | Extras: Isabela y Fernandina, archipiélago, Santa Cruz y Santiago, San Cristóbal |

De cada pieza hay tres archivos, en milímetros:

- **`_positivo.stl`**: la pieza terminada, sobre una placa de 4 mm.
- **`_molde.stl`**: la caja donde se vierte el yeso. La pieza va boca abajo; al desmoldar sale del derecho, con el norte arriba.
- **`_ligero.stl`**: el positivo con menos triángulos, para verlo en el teléfono o en un visor.

## Para vaciar

1. **Cómo hacer el molde.** Para una sola prueba, imprime `_molde.stl` con la boca hacia arriba, sin soportes, en PETG o PLA, con capa de 0,12 mm. Para varias copias, o para Fernandina, Wolf, Darwin y Cerro Azul, que son hondas, imprime el `_positivo.stl`, ponle un cerco y cuélale encima silicona de platino (Shore A 20–30): el yeso sale mucho mejor de la silicona que del plástico rígido. No hace falta imprimir los dos.
2. **Desmoldante.** En plástico, sella las capas con dos manos de laca y frota vaselina líquida, muy poca, sin charcos en los cráteres. En silicona no hace falta para yeso.
3. **Yeso.** Usa escayola dura o yeso piedra, no yeso de construcción. La columna «Yeso (ml)» es el volumen de mezcla ya batida. Prepara un 10 % más. Como guía, un litro de mezcla de escayola lleva cerca de 1 kg de polvo y 0,7 l de agua; manda lo que diga el saco.
4. **Vertido.** Pinta primero el relieve con mezcla líquida y un pincel, para que no queden burbujas en los bordes. Después llena, golpea la mesa y enrasa el dorso.
5. **Desmoldeo.** Espera a que se caliente y se enfríe (unos 45 a 60 minutos) y tira recto hacia arriba, sin hacer palanca. Seca varios días antes de pintar o sellar.

Conviene empezar por **Marchena de 100 mm**: gasta poco yeso ({round(d['caldera-03-marchena_100mm']['archivos']['positivo']['volumen_ml'])} ml) y tiene detalle fino. No he fabricado ninguna pieza: los archivos están comprobados por cálculo, no en el taller.

## Placas de 100 mm

{tabla(lambda k: k.startswith('caldera-') and k.endswith('100mm'))}

Las doce suman {c(suma['100mm'])} litros de yeso.

## Placas de 150 mm

{tabla(lambda k: k.startswith('caldera-') and k.endswith('150mm'))}

Las doce suman {c(suma['150mm'])} litros de yeso.

## Las doce en una plancha

{tabla(lambda k: k == 'calderas-las-doce_plancha')}

- Los cuadros miden 100 mm, con 17,4 mm entre uno y otro, la misma proporción que en el póster. Cada cuadro asoma 1 mm del fondo para que se lea su marco. Los bordes altos bajan hacia el hueco en talud de unos 78°.
- **El molde no cabe en una impresora casera**: hay que partirlo (ver abajo) o fresarlo. Macizo serían {c(pl['archivos']['molde']['volumen_ml'] / 1000)} litros de plástico: imprímelo con poco relleno.
- En yeso pesa unos 2,5 a 3 kg y la placa mide 4 mm entre cuadros. Mete una malla de fibra de vidrio en el dorso.

## Lo que conviene saber

- **Exageración:** la del póster, 3,2 veces la forma del volcán y 2,1 el detalle. Igual en las doce.
- **Las placas no tienen el mismo grosor.** Con la misma escala para todas, Genovesa levanta {c(d['caldera-10-genovesa_100mm']['relieve_mm'])} mm y Cerro Azul {c(d['caldera-08-cerro-azul_100mm']['relieve_mm'])} mm en la de 100. Cada placa empieza en el punto más bajo de su cuadro, no en el nivel del mar: así Sierra Negra se ahorra 14 mm de yeso macizo.
- **El dorso es algo mayor que la cara** ({c(d['caldera-05-wolf_100mm']['archivos']['positivo']['mm'][0])} mm en la de 100 y {c(d['caldera-05-wolf_150mm']['archivos']['positivo']['mm'][0])} en la de 150) por la arista redondeada de 1,5 mm y los 2° de desmoldeo. Todas las placas de una serie tienen el mismo dorso.

**Qué se suavizó para que salga del molde:**

- El detalle más fino queda en 0,8 mm.
- La pendiente máxima queda en unos 80°. Solo toca el 0,3 % del cuadro o menos. Donde más se nota es en los acantilados; recorte máximo en la placa de 100 y en la de 150: Ecuador, {c(corte('caldera-07-ecuador_100mm'))} y {c(corte('caldera-07-ecuador_150mm'))} mm; Pinta, {c(corte('caldera-11-pinta_100mm'))} y {c(corte('caldera-11-pinta_150mm'))} mm; Cerro Azul, {c(corte('caldera-08-cerro-azul_100mm'))} y {c(corte('caldera-08-cerro-azul_150mm'))} mm.
- La costa lleva un escalón añadido de 0,5 mm. Sin él, las orillas bajas se confundirían con el mar.
- Se rellenó la esquina de mar que se ve arriba a la derecha de Wolf en el póster, y dos astillas en Cerro Azul y Santiago: en el molde serían púas que se rompen.
- Se quitaron los islotes de menos de 0,5 mm² en la pieza.

## Cambiar el tamaño o partir el molde

- Escala los tres ejes por igual en el laminador. De 100 a 200 mm es el 200 %. El volumen crece con el cubo: 8 veces más yeso. Al reducir, el detalle baja de 0,8 mm y se puede perder.
- **Para un molde más grande que la impresora**, córtalo en el laminador con planos verticales, en losetas de 200 mm o menos, con clavijas. En la plancha salen doce losetas, una por cuadro, de unos 120 a 135 mm: corta por el centro de los huecos; la junta queda en el fondo liso, donde se lija en el yeso. Une con cianoacrilato, atornilla a un tablero plano y sella las juntas con cera.

## Extras

Geografía real, mar plano, exageración 6, la de los renders de la lámina.

{tabla(lambda k: not k.startswith('caldera'))}

- Las de 200 mm caben, con molde y todo, en una impresora de 220 × 220 mm. Las de 300 mm necesitan una cama de 312 mm o partir el molde.
- El archipiélago no incluye Darwin ni Wolf, las islas del extremo noroeste. En las otras piezas se quitaron las islas vecinas que el marco cortaba.
- No se aplanó la rugosidad como en los renders: el mínimo de 0,8 mm ya hace ese trabajo y las calderas quedan más marcadas.

## Comprobaciones

Se volvieron a leer del disco los {sum(len(v['archivos']) for v in d.values())} STL. Todos son un solo sólido cerrado: cero aristas abiertas, cero caras repetidas o sin área, y normales hacia fuera. En los {len(d)} moldes ninguna cara del hueco mira hacia abajo, y la pared más vertical tiene 2° de salida. También se comparó cada molde con su positivo: coinciden y no hay espejo. El punto más alto del archipiélago cae en el volcán Wolf.

## Fuente

| Fuente | Uso | Licencia | ¿Permite venta? | Mención obligatoria |
|---|---|---|---|---|
| Copernicus DEM GLO-30 | Todo el relieve | Licencia libre de Copernicus | Sí, con mención | «Producido con Copernicus WorldDEM-30 © DLR e.V. 2010–2014 y © Airbus Defence and Space GmbH 2014–2018, provisto bajo COPERNICUS por la Unión Europea y la ESA; todos los derechos reservados» |

Si se venden las piezas, la mención puede ir en una etiqueta en el dorso o en la caja. Las organizaciones a cargo de Copernicus no responden por el uso de estos datos. Es una pieza artística, no un dato oficial ni una carta para navegar.

Guion: `arte-mapas/relieve-stl/` en el repositorio `sosgalapagos-datos`.
"""
open(os.path.join(sys.argv[1], "LEEME.md"), "w", encoding="utf-8").write(txt)
