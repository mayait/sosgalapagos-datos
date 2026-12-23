# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Estudio de pluviómetros (9): arma el PDF con los textos de estudios/pluviometros/texto/*.md (locales) y el formato del script 14.

Ninguna cifra del estudio se escribe a mano: en el texto van marcadores {{clave}} o {{clave:decimales}} (con «+» delante, muestra el signo) que se llenan desde local/cifras_estudio.json
(script 50). Si falta una clave, el script se detiene. Las cifras citadas, con su valor y su origen, quedan en local/resumen_estudio.json.
Comprueba que el resumen ejecutivo ocupe una sola página y que «no oficial» aparezca una sola vez.

Uso: .venv/bin/python -I scripts/51_pluviometros_informe.py
Salida (local): estudios/pluviometros/Estudio_pluviometros_Santa_Cruz.pdf
"""
import json
import pathlib
import re
import types

from reportlab.platypus import CondPageBreak

RAIZ = pathlib.Path(__file__).resolve().parents[1]; EST = RAIZ / "estudios/pluviometros"; LOC = EST / "local"; TXT = EST / "texto"
# el mismo compositor del informe de La Cascada, con la marca USFQ (rojo, negro y blanco)
fuente = RAIZ / "scripts/14_cascada_informe.py"; codigo = fuente.read_text()
for a, b in (("#9b1c1c", "#E11B22"), ("#1b1b1b", "#000000"), ("#3a3a3a", "#111111"), ("#f3f1ec", "#f4f4f4"), ("#1f4e79", "#9c1217")):
    assert a in codigo, a; codigo = codigo.replace(a, b)
C = types.ModuleType("compositor"); C.__file__ = str(fuente); exec(compile(codigo, str(fuente), "exec"), C.__dict__)


def tabla(filas, pie=None):
    """Como la del script 14, pero ninguna columna es más angosta que su palabra más larga y el pie no se separa de la tabla."""
    f = [[c.strip() for c in q.strip().strip("|").split("|")] for q in filas]; f = [q for q in f if not all(re.fullmatch(r":?-{2,}:?", c) for c in q)]; n = max(map(len, f)); f = [q + [""] * (n - len(q)) for q in f]; lim = lambda c: re.sub(r"[*`]", "", c)
    mi = [max(C.pdfmetrics.stringWidth(w, "Sans-B", 7.6) for q in f for w in (lim(q[j]).split() or [""])) + 14 for j in range(n)]; de = [min(max(len(lim(q[j])) for q in f), 60) + 6 for j in range(n)]
    li = C.CW - sum(mi); an = [m + li * max(d * 4 - m, 0) / max(sum(max(e * 4 - k, 0) for e, k in zip(de, mi)), 1) for m, d in zip(mi, de)]; an = [a * C.CW / sum(an) for a in an]
    t = C.Table([[C.Paragraph(C.inline(c), C.S["cellh" if i == 0 else "cell"]) for c in q] for i, q in enumerate(f)], colWidths=an, repeatRows=1)
    t.setStyle(C.TableStyle([("BACKGROUND", (0, 0), (-1, 0), C.colors.HexColor("#111111")), ("VALIGN", (0, 0), (-1, -1), "TOP"), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [C.colors.white, C.FONDO]), ("LINEBELOW", (0, -1), (-1, -1), .6, C.GRIS), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    o = [t]
    if pie: C.NTAB[0] += 1; o.insert(0, C.Paragraph(f"<b>Tabla {C.NTAB[0]}.</b> {C.inline(pie)}", C.S["cap"]))
    return [C.Spacer(1, 3)] + ([C.KeepTogether(o)] if len(f) < 14 else o) + [C.Spacer(1, 8)]


def sin_huerfanos(h):                        # un título no se queda solo al pie de la página
    o = []
    for x in h:
        if isinstance(x, C.Paragraph) and x.style.name in ("h1", "h2"): o.append(CondPageBreak((11 if x.style.name == "h1" else 4) * C.cm))
        o.append(x)
    return o


C.tabla = tabla
C.EST, C.TXT, C.FIG = EST, TXT, EST / "figuras"; OUT = EST / "Estudio_pluviometros_Santa_Cruz.pdf"

J = json.loads((LOC / "cifras_estudio.json").read_text()); R, citadas = J["cifras"], {}
# cifras derivadas de las anteriores
R["real.gana21"] = 60 * (R["real.21-nov.amp.h"] - R["real.21-nov.vig.h"]); R["real.dif"] = R["real.amp"] - R["real.vig"]; R["txt.requisito"] = R["op.ML.ii.avi"] - R["op.T.ii.avi"]
R["txt.guaya"] = next(f["properties"]["cota_m"] for f in json.loads((LOC / "capas/red_actual.geojson").read_text())["features"] if f["properties"]["id"] == "ierse_n_glps05")


def cifra(m):
    k, _, f = m.group(1).partition(":"); mas_ = "+" in f; f = f.replace("+", "")
    if k not in R or R[k] is None: raise SystemExit(f"Falta la cifra «{k}»")
    v = R[k]
    if isinstance(v, str): s = v
    else: s = f"{v + 1e-9 if v >= 0 else v - 1e-9:.{int(f or 0)}f}".replace(".", ",").replace("-", "−"); s = "0" if s == "−0" else s; s = "+" + s if mas_ and v > 0 and s != "0" else s
    citadas[k] = v; return s


def anexo():
    f = [q["properties"] for q in json.loads((LOC / "capas/candidatos_clasificados.geojson").read_text())["features"]]; o = ["cumple con evidencia", "probable", "preguntar al Parque", "sin verificar", "no cumple"]
    f.sort(key=lambda p: (o.index(p["clase"]), -p["cota_m"])); return "\n".join(["| Sitio | Cota (m) | Zona | Electricidad | Internet | Clase |", "|---|---|---|---|---|---|"] + [f"| {p['nombre'].replace('|', '/')} | {p['cota_m']} | {p['zona']} | {p['energia']} | {p['internet']} | {p['clase']} |" for p in f])


textos = [re.sub(r"\{\{([^}]+)\}\}", cifra, p.read_text()).replace("[[CANDIDATOS]]", anexo()).replace(" %", "\u00a0%") for p in sorted(TXT.glob("*.md"))]
meta = json.loads((TXT / "portada.json").read_text()); C.PIE_TXT = meta["pie"]
assert (" ".join(textos) + json.dumps(meta, ensure_ascii=False)).lower().count("no oficial") == 1, "«no oficial» debe decirse una vez"
for mal in ("albergue", "zona segura", "Erna"): assert mal not in " ".join(textos), mal
doc = C.Doc(str(OUT), pagesize=C.A4, leftMargin=C.M, rightMargin=C.M, topMargin=1.8 * C.cm, bottomMargin=2 * C.cm, title=" ".join(meta["titulo"]), author=meta["autor_pdf"], subject=meta["asunto"], creator="geodatos/scripts/51_pluviometros_informe.py")
doc.addPageTemplates([C.PageTemplate("portada", [C.Frame(C.M, C.M, C.CW, C.H - 2 * C.M)], onPage=C.portada), C.PageTemplate("normal", [C.Frame(C.M, 2 * C.cm, C.CW, C.H - 3.8 * C.cm, id="f")], onPage=C.pie)])
toc = C.TableOfContents(); toc.levelStyles = [C.S["toc1"], C.S["toc2"]]; toc.dotsMinLevel = 0
h = [C.NextPageTemplate("normal"), C.PageBreak()] + C.md(textos[0]) + [C.PageBreak(), C.Paragraph("Contenido", C.ParagraphStyle("h1toc", parent=C.S["h1"])), C.Linea(C.CW), C.Spacer(1, 8), toc, C.PageBreak()]
for t in textos[1:]: h += sin_huerfanos(C.md(t))
doc.multiBuild(h)
(LOC / "resumen_estudio.json").write_text(json.dumps({"nota": J["_nota"], "fuentes": J["_fuentes"], "pdf": OUT.name, "cifras_citadas": dict(sorted(citadas.items()))}, ensure_ascii=False, indent=1))
from pypdf import PdfReader
pg = [p.extract_text() for p in PdfReader(str(OUT)).pages]; assert "Contenido" in pg[2][:200], "el resumen ejecutivo no cabe en una página"
print("PDF:", OUT, len(pg), "páginas;", len(citadas), "cifras citadas;", C.NFIG[0], "figuras,", C.NTAB[0], "tablas")
