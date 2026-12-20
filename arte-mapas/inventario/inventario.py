# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Inventario de Art Galápagos: lee las fichas (arte-mapas/**/ficha.json) y los archivos finales de la carpeta de entregas.

Uso (desde la raíz del repositorio):
  python3 arte-mapas/inventario/inventario.py ENTREGAS                 # escribe aquí INVENTARIO.md e inventario.csv
  python3 arte-mapas/inventario/inventario.py ENTREGAS --salida DIR    # los escribe en DIR

ENTREGAS es la carpeta donde están las láminas (no va a git). La ficha de cada pieza es la única fuente de su
título, grupo, estado, nota, item, pull request y carpeta en entregas; INVENTARIO.md e inventario.csv no se
editan a mano. Si Pillow está instalado, mide además los píxeles de cada TIFF y JPEG y calcula los ppp reales.
"""
import argparse
import csv
import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path

try:
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None
except ImportError:  # sin Pillow no se miden los píxeles
    Image = None

AQUI = Path(__file__).resolve().parent
ARTE = AQUI.parent
REPO = "https://github.com/mayait/sosgalapagos-datos"
FUERA = {"avances", "trabajo", "control", "control-calidad", "recortes", "referencias", "miniaturas",
         "generadas", "vistas", "encargos", "__pycache__", "inventario"}
NOMBRES = {".tif": "TIFF", ".tiff": "TIFF", ".jpg": "JPEG", ".jpeg": "JPEG", ".pdf": "PDF",
           ".stl": "STL", ".svg": "SVG", ".dxf": "DXF", ".3mf": "3MF", ".obj": "OBJ"}
TAM = re.compile(r"[_-](A[0-4]|B0|\d+(?:x\d+)?\s?mm)(?=[_.-]|$)")
ORDEN = {k: i for i, k in enumerate(["B0", "A0", "A1", "A2", "A3", "A4"])}
ISO = {"B0": (1000, 1414), "A0": (841, 1189), "A1": (594, 841), "A2": (420, 594), "A3": (297, 420), "A4": (210, 297)}


def formato(f):
    n = NOMBRES.get(f.suffix.lower())
    if n == "TIFF" and re.search(r"16[-_]?bits?", f.stem):
        n = "TIFF 16 bits"
    return n


def finales(base):
    if not base.is_dir():
        return
    for f in sorted(base.rglob("*")):
        if f.is_file() and formato(f) and not (FUERA & set(f.relative_to(base).parts[:-1])):
            yield f


def peso(b):
    return f"{b/1e9:.1f} GB" if b > 1e9 else f"{b/1e6:.0f} MB"


def mm_del_tamano(t):
    if t in ISO:
        return max(ISO[t])
    m = re.match(r"(\d+)(?:x(\d+))?", t)
    return max(int(m.group(1)), int(m.group(2) or 0)) if m else None


def pixeles(f):
    """(ancho, alto) en píxeles de un TIFF o JPEG, o None."""
    if Image is None or f.suffix.lower() not in (".tif", ".tiff", ".jpg", ".jpeg"):
        return None
    try:
        with Image.open(f) as im:
            return im.size
    except Exception:
        return None


def cuantas(vs):
    """Versiones de la pieza, sin contar capas de corte ni las variantes (molde, ligero) de un STL."""
    n = {re.sub(r" \(.*", "", v) for v, ts in vs.items() if any(t != "—" for t in ts)}
    return len(n) or ("sí" if vs else "solo avances")


def leer_fichas():
    piezas = []
    for ficha in sorted(ARTE.rglob("ficha.json")):
        if "inventario" in ficha.relative_to(ARTE).parts:
            continue
        datos = json.loads(ficha.read_text(encoding="utf-8"))
        for p in datos if isinstance(datos, list) else [datos]:
            p["carpeta"] = str(ficha.parent.relative_to(ARTE.parent))
            piezas.append(p)
    return piezas


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("entregas", type=Path, help="carpeta de entregas (las láminas, fuera de git)")
    ap.add_argument("--salida", type=Path, default=AQUI, help="dónde escribir INVENTARIO.md e inventario.csv")
    a = ap.parse_args()
    ent = a.entregas.expanduser().resolve()
    if not ent.is_dir():
        ap.error(f"no existe la carpeta de entregas: {ent}")
    a.salida.mkdir(parents=True, exist_ok=True)

    piezas = leer_fichas()
    filas, grupos = [], defaultdict(list)
    for p in piezas:
        vs = defaultdict(lambda: defaultdict(set))
        medidas = defaultdict(set)   # (versión, tamaño) -> {"6000×8000 px · 300 ppp"}
        total = 0
        for f in finales(ent / p["entregas"]) if p.get("entregas") else []:
            m = TAM.search(f.stem)
            tam = m.group(1) if m else "—"
            ver = f.stem[:m.start()] if m else f.stem
            if f.suffix == ".stl":
                t = re.search(r"_(positivo|molde|ligero)", f.stem)
                ver = ver + (f" ({t.group(1)})" if t else "")
            ppp_nombre = re.search(r"(\d{3})ppp", f.stem)
            px = pixeles(f)
            ppp_real = ""
            if px and mm_del_tamano(tam):
                ppp_real = round(max(px) / mm_del_tamano(tam) * 25.4)
                medidas[(ver, tam)].add(f"{px[0]}×{px[1]} px, {ppp_real} ppp")
            vs[ver][tam].add(formato(f))
            total += f.stat().st_size
            filas.append([p["titulo"], ver, tam, formato(f), ppp_nombre.group(1) if ppp_nombre else "",
                          ppp_real, f"{px[0]}x{px[1]}" if px else "", f.stat().st_size,
                          str(f.relative_to(ent)), p["estado"], p.get("item") or "", p.get("pr") or "", p["carpeta"]])
        grupos[p["grupo"]].append((p, vs, medidas, total))

    with open(a.salida / "inventario.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow("pieza versión tamaño formato ppp_nombre ppp_real pixeles bytes archivo estado item pr carpeta".split())
        w.writerows(filas)

    L = ["# Inventario de Art Galápagos", "",
         f"Generado el {datetime.now():%Y-%m-%d %H:%M} con `arte-mapas/inventario/inventario.py` a partir de las fichas "
         "(`arte-mapas/<pieza>/ficha.json`) y de los archivos que hay en la carpeta de entregas. No lo edites a mano: "
         "el estado y los enlaces se cambian en la ficha de cada pieza; la lista archivo por archivo está en `inventario.csv`.", "",
         f"{len(piezas)} piezas · {len(filas)} archivos finales · {peso(sum(f[7] for f in filas))}. "
         "Los avances y recortes de control no se cuentan.", ""]
    for g, ps in grupos.items():
        L += [f"## {g}", "", "| Pieza | Estado | Versiones | Tamaños | Formatos | Peso | Código |",
              "|---|---|---|---|---|---|---|"]
        for p, vs, _, total in ps:
            tams = sorted({t for v in vs.values() for t in v if t != "—"}, key=lambda t: (ORDEN.get(t, 9), t))
            fms = sorted({x for v in vs.values() for s in v.values() for x in s})
            est = p["estado"] + (f". {p['nota']}" if p.get("nota") else "")
            cod = f"[`{p['carpeta']}`]({REPO}/tree/main/{p['carpeta']})"
            if p.get("pr"):
                cod += f" · [PR {p['pr']}]({REPO}/pull/{p['pr']})"
            L.append(f"| {p['titulo']} | {est} | {cuantas(vs)} | {', '.join(tams) or '—'} | {', '.join(fms) or '—'} | "
                     f"{peso(total) if total else '—'} | {cod} |")
        L.append("")
    L += ["# Detalle por versión", "",
          "Píxeles y ppp reales medidos en el TIFF o el JPEG (el lado largo frente al lado largo del tamaño nominal).", ""]
    for g, ps in grupos.items():
        for p, vs, medidas, total in ps:
            if not vs:
                continue
            L += [f"## {p['titulo']}", "", f"Carpeta en entregas: `{p['entregas']}/` · código: `{p['carpeta']}/`", "",
                  "| Versión | Tamaño | Formatos | Píxeles y ppp reales |", "|---|---|---|---|"]
            for v, ts in vs.items():
                for t, s in sorted(ts.items(), key=lambda x: (ORDEN.get(x[0], 9), x[0])):
                    L.append(f"| {v} | {t} | {', '.join(sorted(s))} | {'; '.join(sorted(medidas.get((v, t), []))) or '—'} |")
            L.append("")
    (a.salida / "INVENTARIO.md").write_text("\n".join(L), encoding="utf-8")

    cubiertas = {p["entregas"].split("/")[0] for p in piezas if p.get("entregas")} | {"inventario"}
    for d in sorted(x.name for x in ent.iterdir() if x.is_dir()):
        if d not in cubiertas:
            print("SIN CATALOGAR:", d)
    con_ficha = {ARTE.parent / p["carpeta"] for p in piezas}
    sin_ficha = sorted({str(x.parent.relative_to(ARTE.parent)) for x in ARTE.rglob("*.py")
                        if AQUI not in (x.parent, *x.parents) and not (con_ficha & {x.parent, *x.parents})})
    for c in sin_ficha:
        print("CARPETA SIN FICHA:", c)
    print(len(piezas), "piezas,", len(filas), "archivos")


if __name__ == "__main__":
    main()
