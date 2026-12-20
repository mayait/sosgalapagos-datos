# Autoría: Universidad San Francisco de Quito (USFQ) · SOS Galápagos · Julián Maya <jamaya@usfq.edu.ec>
# Licencia: Apache-2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Comparación lado a lado de dos versiones de la lámina, para elegir.

Escribe, junto al segundo prefijo:
  <b>_comparacion_vista.png          las dos láminas A0 enteras
  <b>_comparacion_vista-A2.png       las dos láminas A2 (pieza reducida), si existen
  <b>_comparacion_100_<zona>.png     los tres recortes del A0 al 100 %
  <b>_comparacion_300_<zona>.png     los mismos al 300 %
  comparacion.html                   una página que los reúne (en la carpeta del segundo prefijo)

Uso: .venv/bin/python -I 07_comparar.py salida/laminas/galapagos-madera salida/laminas-madera-real/galapagos-madera-real
     (prefijos de los archivos que escribe 06_lamina.py)
"""
import html
import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comun as C  # noqa: E402

ROTULOS = ("Versión 1 · veta de procedimiento", "Versión 2 · maderas reales (fotos CC0)")
ZONAS = {"veta-y-borde-de-capas": "Veta y borde de capas", "rotulo-grabado": "Rótulo grabado", "cartela": "Cartela"}


def lado_a_lado(a, b, ancho=2000, titulo=58):
    fuente = ImageFont.truetype(str(C.DESCARGAS / "fuentes" / "Jost-500.ttf"), 30)
    w = (ancho - 30) // 2
    ims = [Image.open(f).convert("RGB") for f in (a, b)]
    ims = [im.resize((w, round(w * im.size[1] / im.size[0])), Image.LANCZOS) if im.size[0] != w else im for im in ims]
    h = max(im.size[1] for im in ims)
    lienzo = Image.new("RGB", (ancho, h + titulo + 10), (246, 244, 240))
    d = ImageDraw.Draw(lienzo)
    for i, im in enumerate(ims):
        x = 10 + i * (w + 10)
        lienzo.paste(im, (x, titulo))
        d.text((x + w / 2, titulo / 2), ROTULOS[i], font=fuente, fill=(50, 44, 40), anchor="mm")
    return lienzo


def main():
    a, b = Path(sys.argv[1]), Path(sys.argv[2])
    hechos = []                                     # (título, archivo)
    for tam in ("A0", "A2"):
        fa, fb = Path(f"{a}_{tam}_vista-2000px.png"), Path(f"{b}_{tam}_vista-2000px.png")
        if fa.exists() and fb.exists():
            sal = Path(f"{b}_comparacion_vista{'' if tam == 'A0' else '-' + tam}.png")
            lado_a_lado(fa, fb, ancho=4030).save(sal)
            hechos.append((f"Lámina {tam} entera" + (" (pieza grande, 800 × 600 mm)" if tam == "A0" else " (pieza reducida, 400 × 300 mm)"), sal))
    for z, nombre in ZONAS.items():
        for zoom, ancho in (("100", 4030), ("300", 4032)):              # 300 %: 2001 px por lado, sin remuestrear
            fa, fb = Path(f"{a}_A0_recorte-{zoom}_{z}.png"), Path(f"{b}_A0_recorte-{zoom}_{z}.png")
            if fa.exists() and fb.exists():
                sal = Path(f"{b}_comparacion_{zoom}_{z}.png")
                lado_a_lado(fa, fb, ancho=ancho).save(sal)
                hechos.append((f"{nombre}, A0 al {zoom} %", sal))

    carpeta = b.parent
    filas = "\n".join(
        f'<h2>{html.escape(t)}</h2>\n<a href="{html.escape(os.path.relpath(f, carpeta))}">'
        f'<img src="{html.escape(os.path.relpath(f, carpeta))}" alt="{html.escape(t)}"></a>' for t, f in hechos)
    (carpeta / "comparacion.html").write_text(f"""<!doctype html>
<html lang="es"><meta charset="utf-8"><title>Mapa de madera: versión 1 y versión 2</title>
<style>body{{font:16px/1.5 system-ui,sans-serif;background:#f6f4f0;color:#322c28;margin:2rem auto;max-width:1600px;padding:0 1rem}}
img{{width:100%;height:auto;border:1px solid #ddd}}h2{{margin-top:2.5rem;font-weight:500}}</style>
<h1>Mapa de madera por capas: ¿cuál de las dos?</h1>
<p>A la izquierda, la versión 1 (veta de procedimiento, luz de pared). A la derecha, la versión 2 (fotos de madera CC0 de ambientCG,
tinte que se mete en el poro, canto tostado por el láser y luz de estudio). La geometría y los archivos de corte son los mismos.
Clic en una imagen para verla a tamaño completo.</p>
{filas}
</html>
""")
    print("escrito:", f"{b}_comparacion_*.png", carpeta / "comparacion.html")


if __name__ == "__main__":
    main()
