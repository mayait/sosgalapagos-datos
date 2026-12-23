# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Compila el informe de refugios y rutas de evacuación de Santa Cruz, y anota de dónde sale cada cifra.

Une estudios/santa-cruz-evacuacion/texto/*.md (locales) con las láminas de figuras/atlas/. Usa el Markdown de 14_cascada_informe.py más:
  [[LAMINA archivo.png | pie]]   lámina del atlas a página completa, apaisada

Ninguna cifra de resultados se escribe a mano: el texto lleva marcas y este script las resuelve. Si una falta, se detiene.
  {{R:escenarios/plan, pie/personas_sin_refugio}}   valor en resumen_rutas.json (R), resumen.json (B), resumen_capas.json (C), refugios_evaluados (F) o sensibilidad.csv (S)
  {{R:a/b - R:c/d}}                                resta o suma de valores
  {{H:h077:1 000}}                                 cifra literal de hechos_historicos.json; se comprueba que ese hecho la dice
  {{L:clave:0,5 m}}                                cifra de la bibliografía: queda anotada con su referencia
Formato tras «|»: c (a la centena), d1 (un decimal), b (barrio), l (lista de lugares), n (cuántos hay), calle, sitios (ids a nombres), p (proporción a porcentaje), esc_pie y esc_auto (de qué escenario sale el peor caso de un tramo).
En una lista, «clave=valor,clave=valor» elige el elemento.
Escribe el PDF (local) y resumen_informe.json (clave, valor, archivo y ruta de cada cifra, también las dibujadas en el atlas).

Uso (desde geodatos/): .venv/bin/python -I scripts/52_evacuacion_informe.py
"""
import importlib.util, json, pathlib, re, sys
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.units import cm
from reportlab.platypus import Frame, Image, NextPageTemplate, PageBreak, PageTemplate, Paragraph, Spacer, Table
from reportlab.platypus.tableofcontents import TableOfContents

ROOT = pathlib.Path(__file__).resolve().parents[1]; sys.dont_write_bytecode = True
_s = importlib.util.spec_from_file_location("inf14", ROOT / "scripts/14_cascada_informe.py"); I = importlib.util.module_from_spec(_s); _s.loader.exec_module(I)
EST = ROOT / "estudios/santa-cruz-evacuacion"; TXT = EST / "texto"; FIG = EST / "figuras"; OUT = EST / "Informe_Santa_Cruz_refugios_y_evacuacion.pdf"
ROJO = colors.HexColor("#E11B22"); I.EST, I.TXT, I.FIG, I.ACENTO = EST, TXT, FIG, ROJO; I.TMP = I.TMP.parent / "evacuacion_fig_recortes"; I.S["h1"].textColor = ROJO
I.Linea.__init__.__defaults__ = (ROJO, 1.2)
ARCH = {"R": "datos/resumen_rutas.json", "B": "datos/resumen.json", "C": "capas/resumen_capas.json"}; DAT = {k: json.loads((EST / v).read_text()) for k, v in ARCH.items()}
_c = importlib.util.spec_from_file_location("capas50", ROOT / "scripts/50_evacuacion_capas.py"); C50 = importlib.util.module_from_spec(_c); _c.loader.exec_module(C50)
ARCH["F"] = "datos/rutas/refugios_evaluados.geojson"; DAT["F"] = {f["properties"]["id"]: f["properties"] for f in json.loads((EST / ARCH["F"]).read_text())["features"]}
import csv
ARCH["S"] = "datos/rutas/sensibilidad.csv"; DAT["S"] = [{k: int(v) if v.isdigit() else v for k, v in q.items()} for q in csv.DictReader((EST / ARCH["S"]).open())]
HECHOS = {h["id"]: h for h in json.loads((EST / "datos/hechos_historicos.json").read_text())["hechos"]}; CIFRAS = []; FALLOS = []


def tabla(rows, cap=None):
    """La tabla del 14, pero ninguna columna es más angosta que su palabra más larga, y el título no se separa de la tabla."""
    from reportlab.pdfbase.pdfmetrics import stringWidth
    f = I_TABLA(rows, cap); t = next(x for x in f if isinstance(x, Table)); txt = [[re.sub(r"<[^>]+>", "", c.text) for c in q] for q in t._cellvalues]; n = len(txt[0])
    mn = [max(stringWidth(w, "Sans-B", 7.6) for q in txt for w in q[j].split() or [""]) + 13 for j in range(n)]; an = [min(max(stringWidth(q[j], "Sans-B", 7.6) for q in txt) + 14, 260) for j in range(n)]
    sobra = I.CW - sum(mn); pide = [max(a - m, 0) for a, m in zip(an, mn)]; tot = sum(pide) or 1; t._argW = t._colWidths = [m + sobra * q / tot for m, q in zip(mn, pide)]
    for x in f[:f.index(t)]: x.keepWithNext = 1
    return f


I_INLINE = I.inline; I.inline = lambda t: re.sub(r'(<link href="[^"]+") color="#1f4e79">(.*?)</link>', r'\1 color="#111111"><u>\2</u></link>', I_INLINE(t))     # enlaces en negro subrayado: el azul no es de la marca
I_TABLA, I.tabla = I.tabla, tabla
I.Linea.keepWithNext = 1
for _k in ("h1", "h2", "h3"): I.S[_k].keepWithNext = 1
I.S["body"].allowWidows = I.S["body"].allowOrphans = 0


def buscar(ref):
    f, ruta = ref.split(":", 1); d = DAT[f]
    for k in ruta.replace("²/2g", "²÷2g").split("/"):
        k = k.replace("÷", "/")
        if isinstance(d, list) and k.lstrip("-").isdigit(): d = d[int(k)]
        elif isinstance(d, list) and "=" in k: d = next((x for x in d if all(str(x.get(a.split("=")[0])) == a.split("=")[1].replace(";", ",") for a in k.split(","))), None)
        elif isinstance(d, dict) and k in d: d = d[k]
        else: raise KeyError(f"{ref}: falta «{k}»")
    return d


def fmt(v, f):
    if f in ("esc_pie", "esc_auto"): k = f[4:]; return "Planificación" if v[f"plan_{k}"] >= v[f"obs_{k}"] else "Observado el 21-nov"
    if f == "p": v = 100 * v
    if f == "b": return C50.barrio(v) or "Fuera de barrios"
    if f == "l": return C50.lugar(v)
    if f == "n": return str(len(v)) if isinstance(v, (list, dict)) else str(v)
    if f == "calle": return v.replace("Avenida", "Av.").replace("(sin nombre)", "Calle sin nombre")
    if f == "sitios": return ", ".join(C50.limpio(DAT["F"][i]["nombre"]) for i in v)
    if not isinstance(v, (int, float)) or isinstance(v, bool): return str(v)
    if f == "c": v = round(v, -2)
    if f in ("d1", "d2"): return f"{v:,.{f[1]}f}".replace(",", " ").replace(".", ",")
    if isinstance(v, float) and abs(v - round(v)) > 1e-9: return f"{v:g}".replace(".", ",")
    return f"{int(round(v)):,}".replace(",", "\u00a0")


def resolver(texto, archivo):
    def uno(m):
        t = m.group(1)
        try:
            if t.startswith("H:"):
                _, i, lit = t.split(":", 2); pl = lambda x: re.sub(r"(?<=\d)[\s.\u00a0](?=\d{3})", "", x)
                if pl(lit) not in pl(json.dumps(HECHOS[i], ensure_ascii=False)): raise KeyError(f"{i} no dice «{lit}»")
                CIFRAS.append(dict(donde=archivo, valor=lit, archivo="datos/hechos_historicos.json", ruta=[i])); return re.sub(r"(?<=\d)[ .](?=\d{3}\b)", "\u00a0", lit)
            if t.startswith("L:"): _, i, lit = t.split(":", 2); CIFRAS.append(dict(donde=archivo, valor=lit, archivo="bibliografía", ruta=[i])); return lit
            e, _, f = t.partition("|"); pz = re.split(r" ([-+]) ", e); v = buscar(pz[0])
            for op, x in zip(pz[1::2], pz[2::2]): v = v + buscar(x) if op == "+" else v - buscar(x)
            CIFRAS.append(dict(donde=archivo, valor=fmt(v, f) if f.startswith("esc_") else v, texto=fmt(v, f), archivo=" y ".join(dict.fromkeys(ARCH[x[0]] for x in pz[::2])), ruta=e)); return fmt(v, f)
        except (KeyError, ValueError, TypeError) as x: FALLOS.append(f"{archivo}: {x}"); return "¿?"
    r = re.sub(r"\{\{(.+?)\}\}", uno, texto)
    sueltos = [x for l in re.sub(r"\{\{.+?\}\}", "", texto).splitlines() if not l.startswith(("[[", "#")) and "http" not in l for x in re.findall(r"(?<![\w-])\d[\d ]*\d{3}(?!\d)", l)]
    sueltos = [x for x in sueltos if not re.fullmatch(r"(19|20)\d\d", x)]
    if sueltos: print("  a mano en", archivo, sueltos)
    return r


def lamina(arg):
    f, _, pie = arg.partition("|"); p = FIG / "atlas" / f.strip()
    if not p.exists(): FALLOS.append(f"falta la lámina {f}"); return []
    W, H = landscape(A4); from reportlab.lib.utils import ImageReader
    iw, ih = ImageReader(str(p)).getSize(); w = W - 1.0 * cm; h = w * ih / iw
    if h > H - 1.7 * cm: h = H - 1.7 * cm; w = h * iw / ih
    k = f.strip(); n = f"{'Mapa' if k[0] == 'm' else 'Hoja'} {int(re.match(r'[mh](\d+)', k).group(1))}"     # las láminas se numeran como Mapa u Hoja; «Figura» queda para los gráficos del texto
    return [NextPageTemplate("lamina"), PageBreak(), Image(str(p), w, h), Paragraph(f"<b>{n}.</b> {I.inline(pie.strip())}", I.ParagraphStyle("pl", parent=I.S["cap"], alignment=1, spaceAfter=0))]


def componer(texto):
    out = []; ap = False
    for z in re.split(r"(?m)^(\[\[LAMINA .+\]\])\s*$", texto):
        m = re.fullmatch(r"\[\[LAMINA (.+)\]\]", z.strip())
        if m: out += lamina(m.group(1)); ap = True
        elif z.strip():
            if ap: out += [NextPageTemplate("normal"), PageBreak()]; ap = False
            q = I.md(z)
            for a, b in zip(q, q[1:]):
                if isinstance(a, I.Linea): b.keepWithNext = 1
            out += q
    return out, ap


def main():
    meta = json.loads((TXT / "portada.json").read_text()); I.PIE_TXT = meta["pie"]; W, H = A4; M = I.M
    partes = [(f.name, resolver(f.read_text(), f.name)) for f in sorted(TXT.glob("*.md"))]
    if FALLOS: sys.exit("Cifras sin resolver:\n  " + "\n  ".join(FALLOS))
    doc = I.Doc(str(OUT), pagesize=A4, leftMargin=M, rightMargin=M, topMargin=1.8 * cm, bottomMargin=2 * cm, title=" ".join(meta["titulo"]), author=meta["autor_pdf"], subject=meta["asunto"], creator="geodatos/scripts/52_evacuacion_informe.py", lang="es-EC")
    LW, LH = landscape(A4)
    def pie_lam(c, d): c.saveState(); c.setFont("Sans", 7.2); c.setFillColor(I.GRIS); c.drawRightString(LW - 1 * cm, .45 * cm, f"{d.page}"); c.restoreState()
    doc.addPageTemplates([PageTemplate("portada", [Frame(M, M, I.CW, H - 2 * M)], onPage=I.portada), PageTemplate("normal", [Frame(M, 2 * cm, I.CW, H - 3.8 * cm, id="f")], onPage=I.pie, pagesize=A4),
                          PageTemplate("lamina", [Frame(.5 * cm, .55 * cm, LW - 1 * cm, LH - .7 * cm, 0, 0, 0, 0, id="l")], onPage=pie_lam, pagesize=(LW, LH))])
    toc = TableOfContents(); toc.levelStyles = [I.S["toc1"], I.S["toc2"]]; toc.dotsMinLevel = 0; st = [NextPageTemplate("normal"), PageBreak()]; ap = False
    for n, (f, t) in enumerate(partes):
        q, a = componer(t)
        if ap: st += [NextPageTemplate("normal"), PageBreak()]
        st += q; ap = a
        if n == 0: st += [PageBreak(), Paragraph("Contenido", I.ParagraphStyle("h1toc", parent=I.S["h1"])), I.Linea(I.CW), Spacer(1, 8), toc, Spacer(1, 14)]     # el resumen de una página va antes del índice
    if FALLOS: sys.exit("\n".join(FALLOS))
    doc.multiBuild(st); atl = json.loads((FIG / "cifras_atlas.json").read_text())
    lim = lambda q: q if not isinstance(q["valor"], float) else dict(q, valor=round(q["valor"], 3))
    (EST / "resumen_informe.json").write_text(json.dumps(dict(informe=OUT.name, fecha=meta["fecha"], nota="Cada cifra del PDF y de las láminas, con el archivo (relativo a este directorio) y la ruta de donde se lee. Las cita el texto; no se escriben a mano.", texto=[lim(c) for c in CIFRAS], laminas=[lim(c) for c in atl]), ensure_ascii=False, indent=1))
    from pypdf import PdfReader
    R = PdfReader(str(OUT)); T = "\n".join(p.extract_text() for p in R.pages); T1 = re.sub(r"\s+", " ", T); print("PDF:", OUT, len(R.pages), "páginas,", I.NFIG[0], "gráficos,", sum(p.mediabox.width > p.mediabox.height for p in R.pages), "láminas,", I.NTAB[0], "tablas,", len(CIFRAS), "cifras en el texto,", len(atl), "en las láminas")
    for x in (r"\{\{", r"[Aa]lbergue", r"[Zz]onas? segur", r"no oficial", r"¿\?", r"b_central|obs_21nov|T0+\d"): print(f"  «{x}»:", [T1[max(m.start() - 45, 0):m.end() + 30] for m in re.finditer(x, T1)])


if __name__ == "__main__": main()
