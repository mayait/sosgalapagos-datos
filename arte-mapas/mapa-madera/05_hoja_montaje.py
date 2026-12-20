# Autoría: Universidad San Francisco de Quito (USFQ) · SOS Galápagos · Julián Maya <jamaya@usfq.edu.ec>
# Licencia: Apache-2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Hoja de montaje (PDF A4 apaisado) y comprobación de fabricación de las dos medidas.

Mide en cada tablero lo que un láser no cortaría bien (material o ranura de menos de ANCHO_MIN) y
cuenta piezas sueltas, para la pieza grande (800 × 600) y la reducida (400 × 300).

Uso: .venv/bin/python -I 05_hoja_montaje.py     → salida/fabricacion/hoja-de-montaje.pdf y comprobacion.json
"""
import json
import pickle
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.font_manager import FontProperties  # noqa: E402
from matplotlib.patches import PathPatch, Rectangle  # noqa: E402
from matplotlib.path import Path as MPath  # noqa: E402
from shapely.geometry import box  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comun as C  # noqa: E402

F_TIT = FontProperties(fname=str(C.DESCARGAS / "fuentes" / "Cormorant-600.ttf"))
F_TXT = FontProperties(fname=str(C.DESCARGAS / "fuentes" / "Jost-500.ttf"))
TINTA = "#2b2118"
MADERA = "#dcc39a"
W, H = C.TABLERO


def partes(g):
    return [p for p in getattr(g, "geoms", [g]) if p.geom_type == "Polygon" and not p.is_empty]


def parche(g, **kw):
    vs, cs = [], []
    for p in partes(g):
        for an in [p.exterior, *p.interiors]:
            c = list(an.coords)
            vs += c
            cs += [MPath.MOVETO] + [MPath.LINETO] * (len(c) - 2) + [MPath.CLOSEPOLY]
    return PathPatch(MPath(vs, cs), **kw)


def comprobar(d):
    """Por tablero: área de material y de hueco más fina que ANCHO_MIN (mm² reales) y piezas sueltas."""
    f = d["factor"]
    r = C.ANCHO_MIN / f / 2 * 0.97            # 3 % de holgura numérica
    tablero = box(0, 0, W, H)
    filas = []
    for k, g in enumerate(d["capas"]):
        abierta = g.buffer(-r, quad_segs=4).buffer(r, quad_segs=4)
        fino = [p for p in partes(g.difference(abierta.buffer(0.35 / f))) if p.area > 0.05 / f ** 2]
        hueco = tablero.difference(g)
        habierto = hueco.buffer(-r, quad_segs=4).buffer(r, quad_segs=4)
        ranura = [p for p in partes(hueco.difference(habierto.buffer(0.35 / f))) if p.area > 0.05 / f ** 2]
        piezas = partes(g)
        sueltas = [p for p in piezas if not p.intersects(d["paspartu"].buffer(-1))]
        filas.append(dict(capa=k + 1, rango=C.RANGOS[k], piezas_sueltas=len(sueltas),
                          suelta_menor_mm2=round(min((p.area for p in sueltas), default=0) * f ** 2, 1),
                          material_fino_mm2=round(sum(p.area for p in fino) * f ** 2, 2),
                          ranura_fina_mm2=round(sum(p.area for p in ranura) * f ** 2, 2),
                          corte_m=round(g.length * f / 1000, 2)))
    islotes = len(d["principal"]["islotes"]) + len(d["recuadro"]["islotes"])
    return dict(factor=f, capas=filas, islotes_a_grabado=islotes,
                medida_tablero_mm=[W * f, H * f], medida_final_mm=[C.MARCO_EXT[0] * f, C.MARCO_EXT[1] * f])


def pagina(pdf, titulo):
    fig = plt.figure(figsize=(11.69, 8.27))
    fig.text(0.05, 0.93, titulo, fontproperties=F_TIT, fontsize=22, color=TINTA)
    fig.text(0.95, 0.935, "ART GALÁPAGOS  ·  MAPAS EN MADERA", fontproperties=F_TXT, fontsize=7.5, color=TINTA, ha="right")
    fig.add_artist(plt.Line2D([0.05, 0.95], [0.915, 0.915], color=TINTA, lw=0.6))
    fig.text(0.05, 0.035, "Archipiélago de Galápagos · hoja de montaje · geometría y render salen de los mismos archivos (arte-mapas/mapa-madera)",
             fontproperties=F_TXT, fontsize=6.5, color="#6b5a48")
    return fig


def parrafo(fig, x, y, lineas, tam=8.6, salto=0.027, negrita_primera=False):
    for i, l in enumerate(lineas):
        fig.text(x, y - i * salto, l, fontproperties=F_TXT, fontsize=tam + (1.2 if negrita_primera and i == 0 else 0), color=TINTA)


def main():
    d = pickle.load(open(C.SALIDA / "geom" / "capas.pkl", "rb"))
    dr = pickle.load(open(C.SALIDA / "geom-reducida" / "capas.pkl", "rb"))
    comp, compr = comprobar(d), comprobar(dr)
    fab = C.SALIDA / "fabricacion"
    (fab / "comprobacion.json").write_text(json.dumps(dict(grande=comp, reducida=compr), ensure_ascii=False, indent=1))
    n = C.N_CAPAS
    alto_pila = n * C.GROSOR

    with PdfPages(fab / "hoja-de-montaje.pdf") as pdf:
        # ── 1. Ficha ───────────────────────────────────────────────────────
        fig = pagina(pdf, "Archipiélago de Galápagos · mapa batimétrico de madera por capas")
        frente = C.SALIDA / "vistas" / "frente.png"
        if frente.exists():
            ax = fig.add_axes([0.05, 0.36, 0.50, 0.52])
            ax.imshow(plt.imread(frente))
            ax.axis("off")
        parrafo(fig, 0.59, 0.86, [
            "FICHA",
            f"Medida final con marco: {C.MARCO_EXT[0]:.0f} × {C.MARCO_EXT[1]:.0f} mm, fondo ≈ {alto_pila + 15:.0f} mm.",
            f"Tableros: {n} de {W:.0f} × {H:.0f} mm, contrachapado de abedul de {C.GROSOR:g} mm",
            "   (calidad B/BB, una cara limpia). Cabe en una cama de 900 × 600.",
            f"Pila: {n} × {C.GROSOR:g} = {alto_pila:g} mm. 8 niveles de mar + 1 de islas y paspartú.",
            f"Escala 1 : {C.ESCALA:,} (1 mm = {C.ESCALA / 1e6:.2f} km). Proyección plana.".replace(",", " "),
            f"Marco: listón de {C.MARCO_CARA:.0f} mm de cara y ≈ 42 mm de fondo, con galce de",
            f"   {C.MARCO_PESTANA:.0f} mm que pisa el tablero y tapa los pasadores.",
            f"Registro: 5 pasadores de Ø {C.PASADOR:g} mm (varilla de haya) que atraviesan",
            "   las 9 capas; el quinto, descentrado, impide montar una capa volteada.",
            f"Corte total ≈ {sum(c['corte_m'] for c in comp['capas']):.0f} m de trazo.",
            "",
            "CONVENCIÓN DE LOS ARCHIVOS (SVG en mm, escala 1:1)",
            "Rojo, trazo 0,1 mm: corte (pasante).",
            "Negro, relleno: grabado (barrido).",
            "Azul, trazo 0,1 mm: marcado (línea fina, baja potencia):",
            "   curvas de nivel, ecuador, retícula y la huella de la capa de encima.",
            "Orden en máquina: grabado, marcado y, al final, corte.",
        ], negrita_primera=True)
        parrafo(fig, 0.05, 0.31, [
            "VERSIÓN REDUCIDA  (carpeta reducida-400x300)",
            f"Medida final {compr['medida_final_mm'][0]:.0f} × {compr['medida_final_mm'][1]:.0f} mm; tableros de {compr['medida_tablero_mm'][0]:.0f} × {compr['medida_tablero_mm'][1]:.0f} mm, también de 3 mm (pila de 27 mm) o de 2 mm (18 mm) si se quiere menos fondo.",
            f"No es la grande encogida: se recalcula con las tolerancias en milímetros reales (nada cortado de menos de {C.ANCHO_MIN} mm, anillo de costa ≥ 0,9 mm, escalón ≥ 0,45 mm).",
            "Pasadores de Ø 2 mm a 2,6 mm del borde: el galce del marco de la reducida debe pisar 4 mm.",
            f"Islotes que pasan a grabado: {compr['islotes_a_grabado']} (en la grande, {comp['islotes_a_grabado']}). Curvas de nivel cada 400 m en vez de 200 m; rótulos menores engordados hasta 1,5 mm de alto o suprimidos.",
            f"Material más fino de {C.ANCHO_MIN} mm que queda: {sum(c['material_fino_mm2'] for c in compr['capas']):.1f} mm² en total (grande: {sum(c['material_fino_mm2'] for c in comp['capas']):.1f} mm²). Detalle por capa en la página 4 y en comprobacion.json.",
        ], negrita_primera=True)
        pdf.savefig(fig)
        plt.close(fig)

        # ── 2. Capas ───────────────────────────────────────────────────────
        fig = pagina(pdf, "Las nueve capas: qué profundidad representa cada una y cómo se tiñe")
        for k in range(n):
            col, fila = k % 3, k // 3
            ax = fig.add_axes([0.05 + col * 0.305, 0.635 - fila * 0.285, 0.285, 0.21])
            ax.add_patch(Rectangle((0, 0), W, H, fc="#f3efe8", ec="none"))
            ax.add_patch(parche(d["capas"][k], fc=C.TINTES[k] or MADERA, ec="#c0392b", lw=0.25))
            ax.set_xlim(0, W)
            ax.set_ylim(0, H)
            ax.set_aspect("equal")
            ax.axis("off")
            c = comp["capas"][k]
            fig.text(0.05 + col * 0.305, 0.855 - fila * 0.285,
                     f"CAPA {k + 1}  ·  {C.RANGOS[k]}  ·  cota de la cara: {(k + 1) * C.GROSOR:g} mm",
                     fontproperties=F_TXT, fontsize=7.6, color=TINTA)
            fig.text(0.05 + col * 0.305, 0.622 - fila * 0.285,
                     f"Tinte: {C.NOMBRE_TINTE[k]}" + (f" {C.TINTES[k]}" if C.TINTES[k] else "") +
                     f"  ·  {c['piezas_sueltas']} piezas sueltas  ·  {c['corte_m']:.1f} m de corte",
                     fontproperties=F_TXT, fontsize=6.6, color="#5b4a3a")
        pdf.savefig(fig)
        plt.close(fig)

        # ── 3. Montaje ─────────────────────────────────────────────────────
        fig = pagina(pdf, "Montaje")
        ax = fig.add_axes([0.05, 0.60, 0.90, 0.27])
        # sección esquemática oeste-este por el paralelo de Santa Cruz
        y_sec = C.geo_a_mm(0, -0.62)[1]
        corte = box(0, y_sec - 0.05, W, y_sec + 0.05)
        ex = 4.0                                              # exageración vertical del dibujo
        for k, g in enumerate(d["capas"]):
            tramo = g.intersection(corte)
            for p in partes(tramo):
                x0, _, x1, _ = p.bounds
                ax.add_patch(Rectangle((x0, k * C.GROSOR * ex), x1 - x0, C.GROSOR * ex, fc=C.TINTES[k] or MADERA, ec="#3a2414", lw=0.3))
        ax.add_patch(Rectangle((-C.MARCO_CARA + C.P, -8 * ex), C.MARCO_CARA, (alto_pila + 15) * ex, fc="#3d2817", ec="none"))
        ax.add_patch(Rectangle((W - C.P, -8 * ex), C.MARCO_CARA, (alto_pila + 15) * ex, fc="#3d2817", ec="none"))
        ax.set_xlim(-30, W + 30)
        ax.set_ylim(-10 * ex, (alto_pila + 10) * ex)
        ax.axis("off")
        fig.text(0.05, 0.875, f"Sección oeste–este por Santa Cruz (0° 37' S), con la altura exagerada × {ex:g}: Fernandina e Isabela a la izquierda, San Cristóbal a la derecha.",
                 fontproperties=F_TXT, fontsize=7.6, color=TINTA)
        parrafo(fig, 0.05, 0.56, [
            "1.  Lijar a grano 240 la cara buena de los nueve tableros antes de cortar. Cubrir con cinta de carrocero la cara de la capa 9 (islas y paspartú) para que el humo no la manche.",
            "2.  Teñir las capas 1 a 8 con tinte al agua o anilina, cada una con su azul (página 2), a muñequilla y en el sentido de la veta; la capa 1 lleva dos manos. Dejar secar 12 h. La capa 9 no se tiñe.",
            "3.  Cortar. En las capas de mar se graba después de teñir: el láser levanta el tinte y el rótulo queda en el color de la madera (claro sobre azul oscuro, tostado sobre azul claro).",
            "4.  En cada tablero va marcada en azul la huella de la capa siguiente, 0,45 mm hacia dentro: queda tapada al pegar y dice dónde va cada pieza suelta. Arriba, bajo el paspartú, va grabado su número.",
            "5.  Pegar de abajo arriba con cola blanca D3 en película fina (rodillo de espuma), sin llegar a 2 mm del borde de cada pieza para que no rebose. Cada capa se enhebra en los cinco pasadores.",
            "6.  Las piezas sueltas de mar (bancos y montes submarinos) y las islas se colocan sobre su huella con pinzas; las islas llevan el nombre o la cota grabados, que sirven de guía.",
            "7.  Prensar entre dos tableros planos con peso repartido (≈ 20 kg) durante 2 h. Cortar los pasadores al ras por detrás.",
            "8.  Acabado: dos manos de barniz al agua mate en aerosol sobre todo el conjunto. Montar en el marco: el galce pisa 6 mm del tablero y tapa los pasadores; cerrar por detrás con un tablero de 3 mm y dos colgadores.",
            "",
            "Los islotes de menos de 1,5 mm de ancho no se cortan: van grabados como punto sobre la capa de mar que les toca (Darwin y Wolf entre ellos; a esta escala miden entre 1,5 y 3 mm).",
            "Un rótulo de mar que cruza un escalón queda repartido entre dos tableros: es normal, los pasadores lo alinean. Si se prefiere evitarlo, se borra de un tablero y se pinta a mano.",
        ], tam=8.0, salto=0.03)
        pdf.savefig(fig)
        plt.close(fig)

        # ── 4. Comprobación ────────────────────────────────────────────────
        fig = pagina(pdf, "Comprobación de fabricación: grande y reducida")
        cab = ["Capa", "Profundidad", "Piezas sueltas", "La menor (mm²)", f"Material < {C.ANCHO_MIN} mm (mm²)", f"Ranura < {C.ANCHO_MIN} mm (mm²)", "Corte (m)"]
        xs = [0.05, 0.10, 0.25, 0.37, 0.50, 0.68, 0.86]
        for bloque, (nombre, cc), y0 in zip(range(2), (("GRANDE · 800 × 600 mm", comp), ("REDUCIDA · 400 × 300 mm", compr)), (0.87, 0.48)):
            fig.text(0.05, y0, nombre, fontproperties=F_TXT, fontsize=9.5, color=TINTA)
            for x, t in zip(xs, cab):
                fig.text(x, y0 - 0.035, t, fontproperties=F_TXT, fontsize=7.4, color="#6b5a48")
            for i, c in enumerate(cc["capas"]):
                y = y0 - 0.065 - i * 0.027
                vals = [c["capa"], c["rango"], c["piezas_sueltas"], c["suelta_menor_mm2"] or "–", c["material_fino_mm2"], c["ranura_fina_mm2"], c["corte_m"]]
                for x, v in zip(xs, vals):
                    fig.text(x, y, str(v).replace(".", ","), fontproperties=F_TXT, fontsize=8, color=TINTA)
        parrafo(fig, 0.05, 0.135, [
            "«Material fino» es la superficie de madera que una fresa imaginaria de 1,5 mm no podría recorrer (puntas de cabos, istmos); «ranura fina», lo mismo en lo vaciado.",
            "Valores de pocos mm² repartidos son puntas de cabo redondeables con el propio haz; un valor alto en una capa pide revisar ese tablero en pantalla antes de cortar.",
        ], tam=7.6, salto=0.027)
        pdf.savefig(fig)
        plt.close(fig)

        # ── 5. Antes de cortar y créditos ──────────────────────────────────
        fig = pagina(pdf, "Antes de mandarlo a cortar · fuentes y licencias")
        parrafo(fig, 0.05, 0.86, [
            "REVISAR ANTES DE CORTAR",
            "•  Probar el corte y el grabado en un retal del mismo tablero: el ancho de corte (≈ 0,15–0,2 mm) no está compensado en los archivos.",
            "•  Probar cada tinte en un retal: los colores hexadecimales son el objetivo en pantalla, no una fórmula; el abedul amarillea los azules claros.",
            "•  Medir el grosor real del tablero (los de «3 mm» suelen dar 2,7–3,2): cambia el fondo del marco, no los archivos.",
            "•  Confirmar con el taller que su programa toma el trazo rojo de 0,1 mm como corte; si pide «línea de pelo», cambiar el grosor a 0,01 mm.",
            "•  Las cotas grabadas salen del modelo Copernicus GLO-30 (máximo del modelo, no cota oficial): cotejarlas con el IGM si se quiere la cifra oficial.",
            "•  Los nombres y su posición se han colocado a mano sobre la vista; repasar ortografía y que ninguno quede partido de forma fea por un escalón.",
            "•  La batimetría está suavizada (≈ 250–500 m) para que los escalones sean cortables y hay un escalón mínimo forzado alrededor de las islas:",
            "    es una pieza decorativa, no sirve para navegar.",
            "",
            "FUENTES Y LICENCIAS",
            "•  Batimetría: GMRT Synthesis (Ryan et al., 2009; Lamont-Doherty Earth Observatory), rejilla de ≈ 120 m, CC BY 4.0;",
            "    huecos y valores anómalos rellenados con GEBCO_2021 Grid (15 segundos de arco), de dominio público.",
            "•  Línea de costa: © colaboradores de OpenStreetMap, licencia ODbL 1.0.",
            "•  Relieve, curvas y cotas: Copernicus DEM GLO-30 © DLR e.V. 2010-2014 y © Airbus Defence and Space GmbH 2014-2018,",
            "    facilitado por la Unión Europea y la ESA; uso libre con esta mención.",
            "•  Tipografías: Cormorant Garamond (Christian Thalmann) y Jost (Owen Earl), SIL Open Font License 1.1.",
            "•  Guiones: Apache 2.0. Diseño de la pieza: CC BY 4.0.",
        ], tam=8.2, salto=0.031, negrita_primera=True)
        pdf.savefig(fig)
        plt.close(fig)
    print("hoja:", fab / "hoja-de-montaje.pdf")
    for nombre, cc in (("grande", comp), ("reducida", compr)):
        print(nombre, "material fino total", round(sum(c["material_fino_mm2"] for c in cc["capas"]), 2), "ranura fina total",
              round(sum(c["ranura_fina_mm2"] for c in cc["capas"]), 2), "sueltas", sum(c["piezas_sueltas"] for c in cc["capas"]))


if __name__ == "__main__":
    main()
