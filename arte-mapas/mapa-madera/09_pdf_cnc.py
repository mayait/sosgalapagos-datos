# Autoría: Universidad San Francisco de Quito (USFQ) · SOS Galápagos · Julián Maya <jamaya@usfq.edu.ec>
# Licencia: Apache-2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""PDF de instrucciones para el taller que fabrica el mapa de madera con fresadora CNC.

Lee salida/cnc/datos.json y las figuras de 08_cnc.py, escribe un HTML y lo imprime a PDF con Chrome sin
interfaz (texto vectorial, tipografías de la pieza). La marca es Noventa Oeste, en letras y sin logos.

Uso: .venv/bin/python -I 09_pdf_cnc.py [--chrome RUTA]     → salida/cnc/instrucciones-cnc.pdf
"""
import argparse
import html
import json
import math
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comun as C  # noqa: E402

SAL = C.SALIDA / "cnc"
CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
MARCA = "Noventa Oeste"
FECHA = "diciembre de 2026"

# Herramientas: avance = rpm × filos × avance por diente (orientativo; se ajusta en un retal)
FRESAS = [
    # nombre, uso, rpm, filos, fz (mm), bajada (mm/min), pasada (mm)
    ("Recta en espiral descendente Ø 3,175 mm (1/8″)", "Desbaste de huecos y contornos; contorno del tablero", 18000, 2, 0.050, 600, 1.6),
    ("Recta en espiral Ø 1,5 mm", "Restos: ranuras y entrantes donde no entra la de 3,175; pasadores", 20000, 2, 0.020, 250, 0.75),
    ("Recta en espiral Ø 1,0 mm", "Restos finos (opcional, para no perder nada)", 22000, 2, 0.012, 150, 0.5),
]
V30 = ("En V de 30°, punta ≤ 0,1 mm", "Grabado de letras, rosa, sello y líneas", 18000, 1000, 300)


def e(t):
    return html.escape(str(t))


def coma(x, dec=1):
    return f"{x:.{dec}f}".replace(".", ",")


def mil(x):
    return f"{x:,.0f}".replace(",", "\u00a0")


def css(fuentes):
    return f"""
@font-face {{ font-family: Jost; src: url('{(fuentes / "Jost-VF.ttf").as_uri()}'); font-weight: 100 900; }}
@font-face {{ font-family: Cormorant; src: url('{(fuentes / "CormorantGaramond-VF.ttf").as_uri()}'); font-weight: 300 700; }}
@page {{ size: A4; margin: 16mm 15mm 16mm 15mm; }}
* {{ box-sizing: border-box; }}
body {{ font-family: Jost, sans-serif; font-weight: 400; font-size: 9.6pt; line-height: 1.42; color: #2b2118; margin: 0; }}
h1 {{ font-family: Cormorant, serif; font-weight: 600; font-size: 27pt; line-height: 1.1; margin: 0 0 4mm; }}
h2 {{ font-family: Cormorant, serif; font-weight: 600; font-size: 17pt; margin: 0 0 3mm; border-bottom: 0.5pt solid #2b2118; padding-bottom: 1mm; }}
h3 {{ font-weight: 600; font-size: 10.4pt; margin: 4mm 0 1.5mm; }}
p {{ margin: 0 0 2.2mm; }}
ul, ol {{ margin: 0 0 2.5mm; padding-left: 5mm; }}
li {{ margin-bottom: 1mm; }}
.pag {{ page-break-after: always; }}
.pag:last-child {{ page-break-after: auto; }}
table {{ border-collapse: collapse; width: 100%; margin: 1mm 0 3mm; font-size: 8.6pt; }}
th, td {{ border-bottom: 0.4pt solid #b9ab98; padding: 1.1mm 1.4mm; text-align: left; vertical-align: top; }}
th {{ font-weight: 600; border-bottom: 0.8pt solid #2b2118; }}
td.n, th.n {{ text-align: right; font-variant-numeric: tabular-nums; }}
.marca {{ font-size: 9pt; letter-spacing: 0.32em; text-transform: uppercase; margin-bottom: 10mm; }}
.sub {{ font-size: 12pt; margin-bottom: 6mm; }}
.nota {{ font-size: 8.3pt; color: #5b4a3a; }}
.caja {{ border: 0.6pt solid #2b2118; padding: 2.5mm 3.5mm; margin: 2mm 0 3mm; }}
.aviso {{ border-left: 2.2pt solid #b02020; padding: 1mm 0 1mm 3mm; margin: 2mm 0 3mm; }}
img {{ max-width: 100%; display: block; }}
.fig {{ margin: 2mm 0 3mm; }}
.fig .pie {{ font-size: 8pt; color: #5b4a3a; margin-top: 1mm; }}
.dos {{ display: flex; gap: 6mm; }}
.dos > div {{ flex: 1; }}
.muestra {{ display: inline-block; width: 9mm; height: 5mm; border: 0.4pt solid #2b2118; vertical-align: middle; }}
.capa td {{ vertical-align: middle; }}
.capa img {{ width: 62mm; }}
.capa td:first-child {{ width: 64mm; }}
.check li {{ list-style: none; margin-left: -5mm; padding-left: 6mm; text-indent: -6mm; }}
.check li::before {{ content: "☐  "; }}
.pie-pag {{ font-size: 7.4pt; color: #6b5a48; margin-top: 4mm; }}
"""


def construir(d):
    g, r = d["800x600"], d["reducida-400x300"]
    t1, t2 = d["tintes"]["version1"], d["tintes"]["version2"]
    W, H = C.TABLERO
    n = C.N_CAPAS
    pila = n * C.GROSOR
    ext = C.MARCO_EXT
    cara, pest = C.MARCO_CARA, C.MARCO_PESTANA
    labio, atras = 7.0, 8.0
    fondo_liston = pila + labio + atras
    largo_corte = sum(c["corte_m"] for c in g["capas"])
    largo_r = sum(c["corte_m"] for c in r["capas"])
    sueltas = sum(g["piezas_sueltas"])
    fig = lambda nombre: (SAL / "figuras" / nombre).as_uri()

    def perd(datos, D):
        filas = datos["perdidas"]
        return (sum(f[D]["area"] for f in filas), sum(f[D]["zonas"] for f in filas), sum(f[D]["huecos"] for f in filas),
                max((p["area"] for p in datos["peores"].get(D, [])), default=0))

    # tiempos de corte orientativos (solo trazado, sin grabado ni movimientos en vacío)
    def minutos(L, pasada, avance, esp=C.GROSOR + 0.2):
        return L * 1000 * math.ceil(esp / pasada) / avance

    a3, a15, a10 = (FRESAS[0][2] * FRESAS[0][3] * FRESAS[0][4], FRESAS[1][2] * FRESAS[1][3] * FRESAS[1][4],
                    FRESAS[2][2] * FRESAS[2][3] * FRESAS[2][4])
    t_3 = minutos(largo_corte, 1.6, a3)
    t_15 = minutos(largo_corte, 0.75, a15)
    t_10 = minutos(largo_corte, 0.5, a10)

    P = []
    # ── Portada ─────────────────────────────────────────────────────────────
    P.append(f"""<section class="pag">
<div class="marca">{MARCA}</div>
<h1>Archipiélago de Galápagos<br>Mapa batimétrico de madera por capas</h1>
<div class="sub">Instrucciones para fabricarlo con fresadora CNC · {FECHA}</div>
<div class="fig"><img src="{fig('pieza-version-2.png')}"><div class="pie">La pieza vista de frente, sin marco (dibujo de los mismos archivos de corte, con los tintes de la versión de maderas reales).</div></div>
<div class="caja">
<b>En una frase.</b> Nueve tableros de contrachapado de {coma(C.GROSOR, 0)} mm, de {W:.0f} × {H:.0f} mm, se cortan y se graban en la CNC, se tiñen de azul (el mar, cada vez más oscuro hacia lo hondo) y se pegan uno sobre otro con cinco pasadores de registro. La capa de arriba lleva las islas y el paspartú en madera natural. Todo va dentro de un marco de {ext[0]:.0f} × {ext[1]:.0f} mm.
</div>
<p>Este documento basta para fabricar la pieza sin preguntar. Si algo no cuadra con lo que ve en los archivos, mandan los archivos (son la geometría exacta) y este documento explica cómo usarlos. Las medidas van en milímetros. Los avances y velocidades son orientativos: pruébelos en un retal del mismo tablero.</p>
<p class="nota">Mapa decorativo: la batimetría está suavizada y no sirve para navegar. Escala 1 : {mil(C.ESCALA)}, proyección plana.</p>
</section>""")

    # ── Índice y resumen ────────────────────────────────────────────────────
    P.append(f"""<section class="pag">
<h2>Resumen para el taller</h2>
<table>
<tr><th>Qué</th><th>Valor</th></tr>
<tr><td>Medida final con marco</td><td>{ext[0]:.0f} × {ext[1]:.0f} mm; fondo del marco ≈ {fondo_liston:.0f} mm</td></tr>
<tr><td>Tableros</td><td>{n} de {W:.0f} × {H:.0f} × {coma(C.GROSOR, 0)} mm (más 1 de reserva y 1 de fondo)</td></tr>
<tr><td>Altura de la pila</td><td>{n} × {coma(C.GROSOR, 0)} = {pila:.0f} mm</td></tr>
<tr><td>Material</td><td>Contrachapado de cara clara (abedul ideal), mismo lote para las 9 capas</td></tr>
<tr><td>Corte total</td><td>{coma(largo_corte)} m de trazo en las 9 capas; {sueltas} piezas sueltas (islas, bancos y montes submarinos)</td></tr>
<tr><td>Fresas</td><td>Ø 3,175 mm para desbastar y Ø 1,5 mm para los restos (Ø 1,0 mm si se quiere todo el detalle); en V de 30° para grabar</td></tr>
<tr><td>Registro</td><td>5 pasadores de Ø {coma(C.PASADOR, 0)} mm que atraviesan las 9 capas, bajo el galce del marco</td></tr>
<tr><td>Grabado</td><td>Letras, rosa de los vientos, curvas de nivel, retícula; 0,15–0,35 mm de hondo, con fresa en V</td></tr>
<tr><td>Acabado</td><td>Tinte al agua por capa, cantos teñidos de oscuro, barniz al agua mate</td></tr>
<tr><td>Versión reducida</td><td>{ext[0] / 2:.0f} × {ext[1] / 2:.0f} mm (archivos aparte, página 16)</td></tr>
</table>
<h3>Contenido</h3>
<ol>
<li>Medidas finales y capas (págs. 3–6)</li>
<li>Despiece (pág. 7)</li>
<li>Material, especies y acabados por capa (págs. 8–9)</li>
<li>Archivos y cómo prepararlos en el programa de CAM (pág. 10)</li>
<li>Fresas, avances, pasadas y qué detalle se pierde con cada fresa (págs. 11–12)</li>
<li>Sujeción, pestañas y orden de corte (pág. 13)</li>
<li>Qué se graba y qué se corta (pág. 14)</li>
<li>Registro, montaje y acabado (pág. 15)</li>
<li>Marco y fondo; versión reducida (pág. 16)</li>
<li>Lista de comprobación (pág. 17)</li>
</ol>
<h3>Orden general del trabajo</h3>
<ol>
<li>Comprar el material, medir el grueso real y cortar los tableros en bruto con 20 mm de sobra.</li>
<li>Lijar la cara buena, teñir cada tablero con su color (página 9) y sellar.</li>
<li>Poner máscara en la cara, grabar, taladrar los pasadores y cortar, capa por capa.</li>
<li>Rellenar de oscuro el grabado de las capas 7, 8 y 9; quitar la máscara; teñir los cantos.</li>
<li>Montar en seco, pegar de abajo arriba con los pasadores, prensar y dejar curar 24 h.</li>
<li>Barnizar, enmarcar, cerrar con el fondo y colgar.</li>
</ol>
</section>""")

    # ── Medidas ─────────────────────────────────────────────────────────────
    P.append(f"""<section class="pag">
<h2>1. Medidas finales</h2>
<table>
<tr><th>Elemento</th><th class="n">Medida (mm)</th></tr>
<tr><td>Exterior del marco</td><td class="n">{ext[0]:.0f} × {ext[1]:.0f}</td></tr>
<tr><td>Cara del listón del marco</td><td class="n">{cara:.0f}</td></tr>
<tr><td>Hueco visto del marco (luz)</td><td class="n">{ext[0] - 2 * cara:.0f} × {ext[1] - 2 * cara:.0f}</td></tr>
<tr><td>Cada tablero</td><td class="n">{W:.0f} × {H:.0f}</td></tr>
<tr><td>Cuánto pisa el marco sobre el tablero</td><td class="n">{pest:.0f} por lado</td></tr>
<tr><td>Grueso de cada tablero</td><td class="n">{coma(C.GROSOR, 0)}</td></tr>
<tr><td>Pila de {n} tableros</td><td class="n">{pila:.0f}</td></tr>
<tr><td>Fondo del listón del marco</td><td class="n">{fondo_liston:.0f}</td></tr>
<tr><td>Mapa (ventana de mar)</td><td class="n">{C.VENTANA[2] - C.VENTANA[0]:.0f} × {C.VENTANA[3] - C.VENTANA[1]:.0f}</td></tr>
<tr><td>Franja inferior (título y leyenda)</td><td class="n">{C.BANDA:.0f}</td></tr>
</table>
<p>El tablero es exactamente de {W:.0f} × {H:.0f} mm: el rectángulo exterior está en los archivos (capa de dibujo 7). Corte los tableros en bruto más grandes ({W + 40:.0f} × {H + 40:.0f}) y deje que la CNC haga el contorno final al terminar cada capa.</p>
<p>Si el contrachapado no mide 3 mm (pasa a menudo: 2,7 a 3,3 mm), no cambia ningún archivo: solo cambian la altura de la pila y el galce del marco. Con 4 mm, la pila mide 36 mm y el listón necesita {36 + labio + atras:.0f} mm de fondo.</p>
<div class="fig"><img src="{fig('tablero-pasadores.png')}" style="width: 140mm; margin: 0 auto;"><div class="pie">Tablero visto de frente, con el origen abajo a la izquierda, los cinco pasadores (P1–P5) y, en trazos, lo que tapa el galce del marco. El quinto pasador está descentrado: impide montar una capa girada.</div></div>
</section>""")

    # ── Capas: tabla ────────────────────────────────────────────────────────
    filas = []
    for k, c in enumerate(g["capas"]):
        cota_cara = (k + 1) * C.GROSOR
        filas.append(f"<tr><td class='n'>{k + 1}</td><td>{e(C.RANGOS[k])}</td><td class='n'>{coma(C.GROSOR, 0)}</td>"
                     f"<td class='n'>{cota_cara:.0f}</td><td class='n'>{c['sueltas']}</td><td class='n'>{c['huecos']}</td>"
                     f"<td class='n'>{coma(c['corte_m'], 2)}</td>"
                     f"<td><span class='muestra' style='background:{t1[k] or '#e3cfa8'}'></span> <span class='muestra' style='background:{t2[k] or '#e3cfa8'}'></span></td></tr>")
    P.append(f"""<section class="pag">
<h2>2. Las nueve capas</h2>
<p>Cada capa es un tablero entero de {W:.0f} × {H:.0f} mm. La capa 1 es el fondo del mar (lo más hondo) y no lleva huecos; cada capa de encima tiene un hueco donde el mar es más hondo que su profundidad, de modo que se ven las de abajo. La capa 9 es la tierra emergida (las islas, que son piezas sueltas) y el paspartú con el título.</p>
<table>
<tr><th class="n">Capa</th><th>Profundidad que representa</th><th class="n">Grueso (mm)</th><th class="n">Cara a (mm del fondo)</th><th class="n">Piezas sueltas</th><th class="n">Huecos</th><th class="n">Corte (m)</th><th>Color: versión 1 · versión 2</th></tr>
{''.join(filas)}
<tr><th></th><th>Total</th><th></th><th class="n">{pila:.0f}</th><th class="n">{sueltas}</th><th class="n">{sum(c['huecos'] for c in g['capas'])}</th><th class="n">{coma(largo_corte, 2)}</th><th></th></tr>
</table>
<p class="nota">«Piezas sueltas»: islas, bancos y montes submarinos que no tocan el borde del tablero; se cortan aparte y se pegan sobre su huella. La más pequeña mide {coma(min(x for x in g['menor_pieza_mm2'] if x > 0), 1)} mm² (un islote de la capa 9). «Huecos» no cuenta los cinco pasadores.</p>
<p>Escalones de profundidad del mar: 0, 100, 250, 500, 1000, 1500, 2000 y 3000 m. La leyenda de la capa 9 los muestra como ocho ventanas que dejan ver cada capa.</p>
</section>""")

    # ── Capas: miniaturas ───────────────────────────────────────────────────
    for bloque in ((0, 5), (5, 9)):
        filas = []
        for k in range(*bloque):
            c = g["capas"][k]
            filas.append(f"<tr class='capa'><td><img src='{fig(f'capa-{k + 1:02d}.png')}'></td><td><b>Capa {k + 1}</b> · {e(C.RANGOS[k])}<br>"
                         f"Archivo: <code>{next((SAL / '800x600').glob(f'capa-{k + 1:02d}-*.dxf')).stem}</code><br>{c['sueltas']} piezas sueltas · {c['huecos']} huecos · {coma(c['corte_m'], 2)} m de corte<br>"
                         f"Color: {e(C.NOMBRE_TINTE[k])} <span class='muestra' style='background:{t1[k] or '#e3cfa8'}'></span> "
                         f"<span class='muestra' style='background:{t2[k] or '#e3cfa8'}'></span></td></tr>")
        P.append(f"""<section class="pag">
<h2>2. Las nueve capas (miniaturas{', continuación' if bloque[0] else ''})</h2>
<p class="nota">En color, la madera que queda; en blanco, lo que se quita; en rojo, la línea de corte; en verde, los pasadores.</p>
<table>{''.join(filas)}</table>
</section>""")

    # ── Despiece ────────────────────────────────────────────────────────────
    P.append(f"""<section class="pag">
<h2>3. Despiece</h2>
<div class="fig"><img src="{fig('despiece.png')}" style="width: 150mm; margin: 0 auto;"><div class="pie">Las nueve capas separadas, de la 1 (abajo) a la 9 (arriba), con los colores de la versión 1. En verde, los pasadores que las atraviesan. Los cantos se dibujan más gruesos de lo que son.</div></div>
</section>""")

    # ── Material y acabados ─────────────────────────────────────────────────
    filas = []
    for k in range(n):
        filas.append(f"<tr><td class='n'>{k + 1}</td><td>{e(C.RANGOS[k])}</td>"
                     f"<td><span class='muestra' style='background:{t1[k] or '#e3cfa8'}'></span> {e(t1[k] or 'natural')}</td>"
                     f"<td><span class='muestra' style='background:{t2[k] or '#e3cfa8'}'></span> {e(t2[k] or 'natural')}</td>"
                     f"<td>{e(C.NOMBRE_TINTE[k])}</td><td>{'claro (deja ver la madera)' if k < 6 else 'relleno oscuro'}</td></tr>")
    P.append(f"""<section class="pag">
<h2>4. Material y especie</h2>
<h3>Lo que pide la pieza</h3>
<p>Las nueve capas son del <b>mismo contrachapado de {coma(C.GROSOR, 0)} mm</b>, del mismo lote y con la veta en el mismo sentido (a lo largo de los {W:.0f} mm). Cara clara, lisa, sin parches ni nudos (calidad B/BB o mejor), y alma sin huecos: en las costas hay tiras de 1,5 mm de ancho y un hueco en el alma las rompe.</p>
<table>
<tr><th>Opción</th><th>Para qué</th><th>Comentario</th></tr>
<tr><td><b>Contrachapado de abedul de 3 mm</b> (abedul báltico o ruso, importado)</td><td>Las 9 capas; es la madera de los dos renders</td><td>La mejor: cara clara y pareja, alma maciza, toma bien el tinte. Pregunte en importadores de tableros.</td></tr>
<tr><td><b>Triplex nacional de 3 a 4 mm con cara clara</b> (en Ecuador lo fabrica, entre otros, Endesa-Botrosa)</td><td>Las 9 capas</td><td>Pida chapa clara y uniforme y revise el canto: sin huecos en el alma. Más blando y con más pelusa al fresar: use fresa descendente y máscara.</td></tr>
<tr><td><b>MDF de 3 mm</b> (por ejemplo, de Novopan)</td><td>Solo capas 1 a 8, pintadas</td><td>No tiene veta: sirve para un acabado de color liso, más cercano a la versión 1, pintando en vez de teñir. Corta muy limpio, pero los cantos absorben mucho y el polvo es fino: aspiración obligatoria. La capa 9 debe ser de madera.</td></tr>
<tr><td>Chapa natural sobre MDF (o un contrachapado con cara de chapa clara)</td><td>Capa 9, si se quiere una madera natural concreta</td><td>Por ejemplo, chapa de cedro claro, seique o arce. Debe medir lo mismo que las otras capas.</td></tr>
</table>
<p class="nota">No pudimos confirmar qué gruesos de 3 mm hay en existencia en Ecuador: pregunte por «triplex de 3 mm» o «plywood de 3 mm» de cara clara, y si solo hay de 4 mm, úselo en las nueve capas (página 3).</p>
<h3>Cantidades</h3>
<ul>
<li>Tableros: 9 + 1 de reserva + 1 de fondo = 11. De una plancha de 1220 × 2440 mm salen 6 tableros de {W + 40:.0f} × {H + 40:.0f} con la veta a lo largo: <b>2 planchas</b>.</li>
<li>Retales para pruebas de fresa, tinte y grabado (de las mismas planchas).</li>
<li>Pasadores: varilla de haya de Ø 3 mm (o palillos de brocheta de bambú de 3 mm, comprobando el diámetro), 5 trozos de {pila + 8:.0f} mm.</li>
<li>Cola blanca de carpintería tipo D3, unos 200 g.</li>
<li>Marco: listón de nogal de {cara:.0f} × {fondo_liston:.0f} mm, unos 3,2 m (página 16).</li>
</ul>
</section>""")

    P.append(f"""<section class="pag">
<h2>4. Acabado por capa: las dos versiones</h2>
<p>Hay dos versiones del mismo mapa; los archivos de corte son los mismos. Elija una antes de teñir.</p>
<div class="dos">
<div><h3>Versión 1 · color parejo</h3><p>Azules lisos y uniformes, la madera se adivina poco. Tinte al agua concentrado o anilina, en dos o tres manos finas, lijando a grano 320 entre manos, hasta un color parejo. En MDF, pintura acrílica al agua muy diluida.</p></div>
<div><h3>Versión 2 · maderas reales</h3><p>El tinte deja ver la veta: anilina al agua transparente, una mano a muñequilla en el sentido de la veta, sin igualar del todo. Azules algo menos saturados y una leve diferencia de tono entre capas. La capa 9, natural. El marco, nogal oscuro.</p></div>
</div>
<table>
<tr><th class="n">Capa</th><th>Profundidad</th><th>Versión 1</th><th>Versión 2</th><th>Nombre</th><th>Grabado</th></tr>
{''.join(filas)}
</table>
<div class="aviso"><b>Los colores de pantalla e impresos son una referencia.</b> El tinte cambia con la madera. Haga una tira de muestras con los ocho azules en un retal del mismo tablero, barnícela y compárela con esta tabla antes de teñir las capas. Las capas deben ir de más oscura (1) a más clara (8) sin saltos.</div>
<h3>Cantos</h3>
<p>En los renders, el canto de cada capa se ve oscuro (tostado). La fresa deja el canto claro. Para que se parezca: después de cortar y antes de pegar, pase por los cantos visibles tinte nogal oscuro al alcohol con pincel fino o rotulador de retoque para madera, sin tocar la cara. Si se prefiere un canto claro, se deja natural: es otra pieza, también bonita, pero no la de los renders.</p>
<h3>Barniz</h3>
<p>Barniz al agua mate (no amarillea y respeta los azules), dos manos a pistola o en aerosol: con brocha no se llega bien a los escalones. Alternativa con aceite (solo versión 2): un aceite-cera incoloro realza la veta, pero oscurece algo la madera natural y no se puede aplicar sobre tintes al agua sin sellar. Si lo usa, aplíquelo a muñequilla en todas las capas ya selladas, después de pegar, y no barnice encima.</p>
</section>""")

    # ── Archivos ────────────────────────────────────────────────────────────
    P.append(f"""<section class="pag">
<h2>5. Archivos y preparación en CAM</h2>
<table>
<tr><th>Archivo</th><th>Qué es</th></tr>
<tr><td><code>instrucciones-cnc.pdf</code></td><td>Este documento.</td></tr>
<tr><td><code>800x600/capa-01-mas-de-3000-m.dxf</code> … <code>capa-09-tierra-emergida.dxf</code></td><td>Un DXF por tablero (R2000, milímetros, escala 1:1). Es el archivo para el CAM.</td></tr>
<tr><td><code>800x600/capa-NN-….svg</code></td><td>Lo mismo en SVG (milímetros, capas con nombre), para Inkscape, Illustrator o para un láser.</td></tr>
<tr><td><code>800x600/todas-las-capas-1a1.pdf</code></td><td>Las nueve capas en PDF a tamaño real, una por página: para revisar o imprimir plantillas.</td></tr>
<tr><td><code>reducida-400x300/…</code></td><td>Los mismos archivos para la versión reducida de {ext[0] / 2:.0f} × {ext[1] / 2:.0f} mm.</td></tr>
<tr><td><code>vista-version-1.png</code>, <code>vista-version-2.png</code></td><td>Cómo debe verse la pieza terminada, sin marco, en cada versión (referencia de color).</td></tr>
</table>
<h3>Capas de dibujo dentro de cada archivo (el número es el orden de mecanizado)</h3>
<table>
<tr><th>Capa</th><th>Contenido</th><th>Operación</th></tr>
<tr><td><code>1_GRABADO_RELLENO</code></td><td>Letras, números, rosa de los vientos, sello, islotes muy pequeños (polígonos cerrados)</td><td>Grabado en V (V-carve) con fondo plano a 0,35 mm</td></tr>
<tr><td><code>2_GRABADO_LINEA</code></td><td>Curvas de nivel, ecuador, retícula de grados (líneas)</td><td>Grabado siguiendo la línea, fresa en V a 0,25 mm</td></tr>
<tr><td><code>3_GUIA_MONTAJE</code></td><td>Huella de la capa de encima y el número de capa. Quedan tapados al pegar</td><td>Grabado en V a 0,15 mm (o se omite y se usan solo los pasadores)</td></tr>
<tr><td><code>4_TALADRO_PASADORES</code></td><td>5 círculos de Ø {coma(C.PASADOR, 0)} mm (Ø 2 en la reducida)</td><td>Agujero pasante: fresa de 1,5 mm en hélice o broca</td></tr>
<tr><td><code>5_CORTE_PIEZAS_SUELTAS</code></td><td>Contorno de islas, bancos y montes sueltos</td><td>Corte pasante, fresa por fuera de la línea</td></tr>
<tr><td><code>6_CORTE_HUECOS</code></td><td>Huecos del tablero (el mar más hondo)</td><td>Corte pasante, fresa por dentro de la línea</td></tr>
<tr><td><code>7_CORTE_CONTORNO</code></td><td>El rectángulo de {W:.0f} × {H:.0f}</td><td>Corte pasante, fresa por fuera, con pestañas</td></tr>
</table>
<h3>Al preparar el CAM</h3>
<ul>
<li><b>La línea es el borde terminado.</b> Compense la fresa hacia el desperdicio: por fuera en las capas 5 y 7, por dentro en la 6. No corte sobre la línea.</li>
<li>Origen en la esquina inferior izquierda del tablero (0 ; 0), «y» hacia arriba, cara buena hacia arriba. No espejar.</li>
<li>Los contornos son polilíneas cerradas con muchos vértices (la costa). No las simplifique ni las convierta a arcos con tolerancia mayor de 0,02 mm.</li>
<li>Cinco piezas sueltas tienen un hueco dentro (un monte con cráter, en las capas 6, 7 y 8): corte ese hueco antes que su contorno. En general, de dentro hacia fuera.</li>
<li>Profundidad del corte pasante: grueso medido del tablero + 0,2 mm (no el nominal).</li>
<li>Los archivos se comprobaron uno por uno: el corte coincide al milésimo de milímetro con la geometría original, y los DXF pasan la auditoría de ezdxf sin errores.</li>
</ul>
</section>""")

    # ── Fresas ──────────────────────────────────────────────────────────────
    filas_p = []
    for D, txt in (("0.8", "0,8"), ("1.0", "1,0"), ("1.5", "1,5"), ("2.0", "2,0"), ("3.175", "3,175")):
        a, z, h, mx = perd(g, D)
        filas_p.append(f"<tr><td class='n'>Ø {txt}</td><td class='n'>{coma(a)}</td><td class='n'>{z}</td><td class='n'>{h}</td><td class='n'>{coma(mx)}</td></tr>")
    filas_f = []
    for nombre, uso, rpm, z, fz, baj, pas in FRESAS:
        filas_f.append(f"<tr><td>{e(nombre)}</td><td>{e(uso)}</td><td class='n'>{mil(rpm)}</td><td class='n'>{z}</td><td class='n'>{coma(fz, 3)}</td>"
                       f"<td class='n'>{mil(rpm * z * fz)}</td><td class='n'>{baj}</td><td class='n'>{coma(pas, 2)} ({math.ceil((C.GROSOR + 0.2) / pas)} pasadas)</td></tr>")
    filas_f.append(f"<tr><td>{e(V30[0])}</td><td>{e(V30[1])}</td><td class='n'>{mil(V30[2])}</td><td class='n'>—</td><td class='n'>—</td>"
                   f"<td class='n'>{mil(V30[3])}</td><td class='n'>{V30[4]}</td><td class='n'>una pasada</td></tr>")
    P.append(f"""<section class="pag">
<h2>6. Fresas</h2>
<h3>¿Qué detalle se pierde con cada diámetro?</h3>
<p>Una fresa no entra en una ranura más estrecha que ella ni hace un rincón interior más agudo que su radio. Lo que no alcanza queda sin cortar: un canal se cierra, un hueco pequeño desaparece o una isla queda unida a lo de al lado. Lo hemos medido en los archivos, capa por capa (pieza de {ext[0]:.0f} × {ext[1]:.0f}):</p>
<table>
<tr><th class="n">Fresa</th><th class="n">Superficie sin cortar (mm², las 9 capas)</th><th class="n">Puntos afectados</th><th class="n">Huecos que desaparecen</th><th class="n">El mayor (mm²)</th></tr>
{''.join(filas_p)}
</table>
<div class="fig"><img src="{fig('perdidas-por-fresa.png')}"><div class="pie">En rojo, lo que cada fresa deja sin cortar en las dos zonas donde más se pierde. Arriba: un monte submarino al lado del recuadro de Darwin y Wolf; con 1,5 mm queda un puente de madera. Abajo: un canal fino junto a Floreana, que con la fresa de 3,175 mm no se corta.</div></div>
<div class="caja"><b>Recomendación.</b> Desbastar todo con la de <b>Ø 3,175 mm</b> y repasar los restos con la de <b>Ø 1,5 mm</b> («mecanizado de restos» en el CAM). Quedan {perd(g, '1.5')[1]} puntos de menos de {coma(perd(g, '1.5')[3])} mm² sin cortar, casi invisibles; se limpian a mano con cúter y lima. Si el taller tiene fresa de <b>Ø 1,0 mm</b>, úsela en lugar de la de 1,5 para los restos: quedan {perd(g, '1.0')[1]} puntos de menos de {coma(perd(g, '1.0')[3])} mm². <b>No corte la pieza solo con la de 3,175 mm</b>: se pierden {perd(g, '3.175')[2]} huecos enteros y muchos canales entre islas.</div>
</section>""")

    P.append(f"""<section class="pag">
<h2>6. Avances, velocidades y pasadas</h2>
<p>Avance = revoluciones × filos × avance por diente. Los valores son de partida para contrachapado de 3 mm en una fresadora de husillo (router); pruébelos en un retal y ajústelos: si la madera se quema, suba el avance o baje las revoluciones; si se astilla la cara, use fresa descendente, baje el avance y ponga máscara.</p>
<table>
<tr><th>Fresa</th><th>Uso</th><th class="n">rpm</th><th class="n">Filos</th><th class="n">mm/diente</th><th class="n">Avance (mm/min)</th><th class="n">Bajada (mm/min)</th><th class="n">Pasada</th></tr>
{''.join(filas_f)}
</table>
<ul>
<li>Entradas en rampa (no en vertical) con las fresas de 1,5 y 1,0 mm: se rompen con facilidad.</li>
<li>Profundidad total: grueso medido + 0,2 mm en el tablero de sacrificio.</li>
<li>Fresa en V: grabado con fondo plano máximo de 0,35 mm. La primera chapa del contrachapado mide 0,3–0,6 mm; más hondo asoma la cola o la chapa cruzada.</li>
<li>Pasadores: agujero de Ø {coma(C.PASADOR, 0)} mm con la fresa de 1,5 mm en hélice. Pruebe la varilla: debe entrar a presión con la mano; si entra muy dura, haga Ø 3,1.</li>
</ul>
<h3>Tiempo orientativo de corte (las 9 capas, solo el trazado)</h3>
<table>
<tr><th>Estrategia</th><th class="n">Tiempo</th></tr>
<tr><td>Todo con Ø 3,175 mm (no recomendado: pierde detalle)</td><td class="n">≈ {coma(t_3 / 60)} h</td></tr>
<tr><td>Ø 3,175 mm + restos con Ø 1,5 mm (recomendado)</td><td class="n">≈ {coma(t_3 / 60 + 0.5)}–{coma(t_3 / 60 + 1.5)} h</td></tr>
<tr><td>Todo con Ø 1,5 mm</td><td class="n">≈ {coma(t_15 / 60)} h</td></tr>
<tr><td>Todo con Ø 1,0 mm</td><td class="n">≈ {coma(t_10 / 60)} h</td></tr>
</table>
<p class="nota">Sin contar el grabado (la capa 9 es la que más tiene: calcule de 30 a 60 min) ni los cambios de herramienta y de tablero.</p>
</section>""")

    # ── Sujeción y orden ────────────────────────────────────────────────────
    P.append(f"""<section class="pag">
<h2>7. Sujeción, pestañas y orden de corte</h2>
<h3>Sujeción</h3>
<ul>
<li>Lo mejor: mesa de vacío con un tablero de sacrificio de MDF recién planeado. Un tablero de 3 mm se comba: compruebe que asienta plano en toda su superficie.</li>
<li>Sin vacío: cinta de doble cara fina repartida por toda la hoja (sobre todo bajo las islas y montes) y tornillos o mordazas en el sobrante de 20 mm, fuera del rectángulo de corte.</li>
<li>Los recortes de los huecos grandes son desperdicio, pero sujételos (vacío o cinta): si se sueltan, golpean la fresa.</li>
</ul>
<h3>Pestañas</h3>
<ul>
<li><b>Solo en el contorno del tablero</b> (capa de dibujo 7): 8 pestañas de 6 mm de largo y 1 mm de alto, repartidas. Quedan bajo el galce del marco y no se ven.</li>
<li><b>Ninguna pestaña en las costas</b>: cada borde de isla o de capa es un escalón que se ve. Las {sueltas} piezas sueltas se sujetan con cinta de doble cara o con «piel de cebolla»: en la última pasada de la operación 5 (piezas sueltas) deje 0,2 mm sin cortar y suelte las piezas con un cúter, lijando luego la cara de atrás.</li>
<li>Las piezas más pequeñas miden de 3 a 15 mm²: cuéntelas al terminar cada capa contra las miniaturas (págs. 5–6).</li>
</ul>
<h3>Orden en cada tablero</h3>
<ol>
<li>Máscara de transferencia (papel o vinilo) sobre la cara ya teñida y sellada.</li>
<li><code>1_GRABADO_RELLENO</code> y <code>2_GRABADO_LINEA</code> con la fresa en V.</li>
<li><code>3_GUIA_MONTAJE</code> con la misma fresa en V, a 0,15 mm.</li>
<li><code>4_TALADRO_PASADORES</code>, antes de cortar nada: así los cinco agujeros quedan en el mismo sitio en todas las capas.</li>
<li><code>5_CORTE_PIEZAS_SUELTAS</code>, mientras el tablero está entero y firme.</li>
<li><code>6_CORTE_HUECOS</code>.</li>
<li><code>7_CORTE_CONTORNO</code>, al final, con pestañas.</li>
</ol>
<p>Marque a lápiz en la cara de atrás de cada tablero y de cada pieza suelta su número de capa en cuanto salga de la máquina.</p>
</section>""")

    # ── Grabado ─────────────────────────────────────────────────────────────
    gg = g["grabado"]["porcentaje_mas_fino"]
    P.append(f"""<section class="pag">
<h2>8. Qué se graba y qué se corta</h2>
<table>
<tr><th>Elemento</th><th>Dónde</th><th>Cómo</th></tr>
<tr><td>Costas, bancos, montes submarinos, islas</td><td>Todas las capas</td><td>Corte pasante</td></tr>
<tr><td>Ventanas de la leyenda de profundidad, recuadro de Darwin y Wolf, lóbulo de la rosa</td><td>Capas 2 a 9</td><td>Corte pasante (son huecos)</td></tr>
<tr><td>Nombres de islas, puertos, cumbres y mares</td><td>La capa que se ve en ese punto</td><td>Grabado relleno, 0,35 mm máx.</td></tr>
<tr><td>Título, «ECUADOR», escala, latitud y longitud, créditos de las fuentes, leyenda</td><td>Capa 9 (franja de abajo)</td><td>Grabado relleno, 0,35 mm máx.</td></tr>
<tr><td>Sello «NOVENTA OESTE · MAPAS EN MADERA»</td><td>Capa 9, abajo a la izquierda</td><td>Grabado relleno, 0,35 mm máx.</td></tr>
<tr><td>Rosa de los vientos (estrella y letras N, S, E, O)</td><td>Capa 9, abajo a la izquierda</td><td>Grabado relleno (cajeado plano de 0,35 mm en las puntas anchas)</td></tr>
<tr><td>Curvas de nivel (cada 200 m), ecuador, marcas de grados</td><td>Capas 9 y de mar</td><td>Grabado de línea, 0,25 mm</td></tr>
<tr><td>Islotes de menos de 1,5 mm</td><td>Capa de mar que les toca</td><td>Grabado relleno (un punto): son demasiado pequeños para cortarlos</td></tr>
<tr><td>Huella de la capa de encima y número de capa</td><td>Capas 1 a 8, bajo la capa siguiente</td><td>Grabado de línea, 0,15 mm (no se ve)</td></tr>
</table>
<h3>Lo fino del grabado</h3>
<p>Las letras más pequeñas miden 1,5 mm de alto. Del área grabada, el {coma(gg['0.2'])} % son trazos de menos de 0,2 mm de ancho y el {coma(gg['0.3'])} % de menos de 0,3 mm. Por eso: fresa en V de 30° con punta de 0,1 mm o menos y la estrategia de grabado en V (V-carve), que ajusta la profundidad al ancho del trazo. Una fresa en V de 60° o de punta gruesa engorda las letras pequeñas hasta volverlas ilegibles.</p>
<p><b>Si el taller tiene láser</b>, es mejor grabar con láser y cortar con la CNC: los archivos SVG sirven igual (las capas de dibujo 1 a 3 son el grabado) y el láser da contraste sin rellenar.</p>
<h3>Contraste</h3>
<ul>
<li><b>Capas 1 a 6 (azules oscuros y medios):</b> el grabado levanta el tinte y deja ver la madera clara. No hace falta rellenar.</li>
<li><b>Capas 7, 8 y 9 (azules claros y madera natural):</b> madera clara sobre madera clara casi no se lee. Hay que rellenar: con la máscara todavía puesta, pase pintura acrílica marrón muy oscura (sombra tostada) sobre el grabado, déjela secar y retire la máscara. La pintura solo queda en las letras.</li>
</ul>
</section>""")

    # ── Montaje y acabado ───────────────────────────────────────────────────
    P.append(f"""<section class="pag">
<h2>9. Registro, montaje y acabado</h2>
<h3>Antes de cortar</h3>
<ol>
<li>Lijar la cara buena de los 9 tableros a grano 180 y luego 240, en el sentido de la veta. Quitar el polvo.</li>
<li>Teñir las capas 1 a 8 con su color (página 9); la capa 1 suele pedir dos manos. Dejar secar 12 h. La capa 9 no se tiñe.</li>
<li>Una mano fina de sellador al agua en las nueve capas: protege el tinte durante el corte y evita que la cola y el relleno lo manchen.</li>
</ol>
<h3>Montaje en seco</h3>
<p>Antes de pegar nada, monte las nueve capas con los pasadores y coloque todas las piezas sueltas sobre su huella. Compruebe que cada escalón se ve, que ninguna pieza falta (compare con las miniaturas) y que no hay restos sin cortar (límpielos con cúter y lima).</p>
<h3>Pegado</h3>
<ol>
<li>Pegar los cinco pasadores en la capa 1 (una gota de cola en cada agujero), verticales.</li>
<li>Extender cola blanca D3 en película fina con rodillo de espuma sobre la cara de la capa de abajo, solo dentro de la huella grabada de la capa siguiente y sin llegar a 2 mm de ningún borde, para que no rebose.</li>
<li>Bajar la capa siguiente enhebrada en los cinco pasadores. El quinto (P5, descentrado) solo deja una posición.</li>
<li>Pegar las piezas sueltas de esa capa sobre su huella con pinzas (cola en su cara de atrás). Las islas llevan su nombre o su cota grabados, que ayudan a orientarlas.</li>
<li>Prensar cada dos o tres capas entre dos tableros planos con peso repartido (unos 20 kg) o en bolsa de vacío, 2 h. Limpiar en el momento cualquier gota de cola con un paño húmedo.</li>
<li>Repetir hasta la capa 9. Cortar los pasadores al ras por detrás. Dejar curar 24 h.</li>
</ol>
<h3>Acabado</h3>
<ol>
<li>Si no se hizo antes, teñir los cantos visibles de oscuro (página 9), con cuidado de no tocar la cara.</li>
<li>Quitar el polvo con aire o brocha suave.</li>
<li>Dos manos de barniz al agua mate a pistola o en aerosol, sobre todo el conjunto, con un lijado muy suave a grano 400 entre manos solo en las superficies planas grandes.</li>
</ol>
</section>""")

    # ── Marco, fondo y reducida ─────────────────────────────────────────────
    a3r, a15r, a10r = perd(r, "3.175"), perd(r, "1.5"), perd(r, "1.0")
    P.append(f"""<section class="pag">
<h2>10. Marco y fondo</h2>
<div class="fig"><img src="{fig('marco-seccion.png')}" style="width: 140mm;"><div class="pie">Sección del listón con la pila de tableros y el fondo (medidas en mm).</div></div>
<ul>
<li>Listón de nogal (en Ecuador, nogal andino o tocte; si no, una madera dura teñida de nogal oscuro) de <b>{cara:.0f} mm de cara × {fondo_liston:.0f} mm de fondo</b>, a inglete, con medida exterior de <b>{ext[0]:.0f} × {ext[1]:.0f} mm</b>.</li>
<li>Galce por detrás de {coma(pest + 0.5)} mm de ancho (el marco pisa {pest:.0f} mm sobre el tablero, más 0,5 mm de holgura) y {fondo_liston - labio:.0f} mm de hondo. El labio delantero queda de {labio:.0f} mm.</li>
<li>Medida interior del galce: {W + 1:.0f} × {H + 1:.0f} mm. La luz vista: {ext[0] - 2 * cara:.0f} × {ext[1] - 2 * cara:.0f} mm.</li>
<li>Fondo: tablero de 3 mm (MDF o triplex) de {W:.0f} × {H:.0f} mm, sujeto con puntas flexibles o grapas de enmarcar. Dos colgadores de argolla o un cable, a un cuarto de la altura desde arriba.</li>
<li>La pila pesa poco (unos 4 kg con el marco): no hace falta tornillería, pero sí que el galce sea recto para que la pieza no baile.</li>
</ul>
<h2>11. Versión reducida ({ext[0] / 2:.0f} × {ext[1] / 2:.0f} mm)</h2>
<p>Archivos en <code>reducida-400x300/</code>. No es la grande encogida: se recalculó con las mismas tolerancias en milímetros reales, menos rótulos y letras más grandes. Tableros de {W / 2:.0f} × {H / 2:.0f} mm, también de 3 mm (pila de 27 mm) o de 2 mm (18 mm). Corte total: {coma(largo_r)} m.</p>
<ul>
<li>Pasadores de Ø 2 mm, centrados a 2,6 mm del borde; el marco ({cara / 2:.0f} mm de cara) debe pisar 4 mm.</li>
<li>Fresas: con Ø 1,5 mm quedan {a15r[1]} puntos sin cortar (el mayor, {coma(a15r[3])} mm²); con Ø 1,0 mm, {a10r[1]}. Con Ø 3,175 mm se pierden {a3r[2]} huecos enteros: aquí la de 1,0 mm es la recomendada para los restos.</li>
<li>Grabado: la mitad del área grabada son trazos de menos de 0,3 mm. Con fresa en V se pierde legibilidad; si se puede, grabe con láser.</li>
</ul>
</section>""")

    # ── Lista de comprobación ───────────────────────────────────────────────
    P.append(f"""<section class="pag">
<h2>12. Lista de comprobación para el taller</h2>
<h3>Antes de empezar</h3>
<ul class="check">
<li>Versión elegida (1, color parejo, o 2, maderas reales) y tamaño (800 × 600 o 400 × 300).</li>
<li>11 tableros del mismo lote, cara clara, alma sin huecos; grueso medido: ______ mm.</li>
<li>Tira de muestras de los ocho azules hecha, barnizada y aprobada.</li>
<li>Prueba en retal: corte con 3,175 y 1,5 mm, grabado en V de letras de 1,5 mm y agujero de pasador con la varilla.</li>
<li>Los DXF abren a escala 1:1 en milímetros (el tablero mide {W:.0f} × {H:.0f}).</li>
</ul>
<h3>Por cada capa (1 a 9)</h3>
<ul class="check">
<li>Lijada, teñida con su color, sellada y con máscara.</li>
<li>Origen en la esquina inferior izquierda, cara buena arriba, sin espejar.</li>
<li>Grabado → guía → pasadores → piezas sueltas → huecos → contorno.</li>
<li>Compensación de fresa hacia el desperdicio; profundidad = grueso + 0,2 mm.</li>
<li>Restos repasados con la fresa fina; puentes limpiados a mano.</li>
<li>Piezas sueltas contadas contra la miniatura y numeradas por detrás.</li>
<li>Grabado rellenado de oscuro en las capas 7, 8 y 9.</li>
</ul>
<h3>Montaje y entrega</h3>
<ul class="check">
<li>Montaje en seco completo, sin piezas que falten ni rocen.</li>
<li>Cantos teñidos (si se eligió canto oscuro).</li>
<li>Pegado de abajo arriba con los cinco pasadores; sin cola a la vista.</li>
<li>24 h de curado; pasadores cortados al ras.</li>
<li>Dos manos de barniz al agua mate.</li>
<li>Marco de {ext[0]:.0f} × {ext[1]:.0f}, galce recto, fondo cerrado y colgador puesto.</li>
<li>Fotografía de la pieza terminada enviada a {MARCA}.</li>
</ul>
<p class="pie-pag">{MARCA} · Archipiélago de Galápagos, mapa batimétrico de madera por capas. Fuentes de los datos (grabadas en la pieza): batimetría GMRT Synthesis (Ryan et al., 2009, CC BY 4.0) y GEBCO 2021; costa © OpenStreetMap contributors (ODbL 1.0); relieve Copernicus DEM GLO-30 (© DLR e.V. 2010-2014 y © Airbus Defence and Space GmbH 2014-2018, Copernicus, UE y ESA). Tipografías Cormorant Garamond y Jost (SIL OFL 1.1). Diseño CC BY 4.0. Mapa decorativo; no sirve para navegar.</p>
</section>""")

    return P


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--chrome", default=CHROME)
    a = ap.parse_args()
    d = json.loads((SAL / "datos.json").read_text())
    paginas = construir(d)
    doc = (f'<!doctype html><html lang="es"><head><meta charset="utf-8"><title>{MARCA} · mapa de madera · instrucciones CNC</title>'
           f"<style>{css(C.DESCARGAS / 'fuentes')}</style></head><body>" + "\n".join(paginas) + "</body></html>")
    html_ruta = SAL / "instrucciones-cnc.html"
    html_ruta.write_text(doc)
    pdf = SAL / "instrucciones-cnc.pdf"
    subprocess.run([a.chrome, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", "--allow-file-access-from-files",
                    f"--print-to-pdf={pdf}", html_ruta.as_uri()], check=True, capture_output=True)
    import pymupdf
    with pymupdf.open(pdf) as p:
        print(f"escrito: {pdf} ({p.page_count} páginas, {pdf.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
