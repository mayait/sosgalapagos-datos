# Autoría: Universidad San Francisco de Quito (USFQ) · SOS Galápagos · Julián Maya <jamaya@usfq.edu.ec>
# Licencia: Apache-2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Comparación lado a lado de dos versiones de la lámina: la vista entera y los tres recortes al 100 %.

Uso: .venv/bin/python -I 07_comparar.py salida/laminas/galapagos-madera salida/laminas-madera-real/galapagos-madera-real
     (prefijos de los archivos que escribe 06_lamina.py; el resultado va junto al segundo)
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import comun as C  # noqa: E402

ROTULOS = ("Versión 1 · veta de procedimiento", "Versión 2 · madera fotográfica")
ZONAS = ("veta-y-borde-de-capas", "rotulo-grabado", "cartela")


def lado_a_lado(a, b, ancho=2000, titulo=58):
    fuente = ImageFont.truetype(str(C.DESCARGAS / "fuentes" / "Jost-500.ttf"), 30)
    w = (ancho - 30) // 2
    ims = [Image.open(f).convert("RGB") for f in (a, b)]
    ims = [im.resize((w, round(w * im.size[1] / im.size[0])), Image.LANCZOS) for im in ims]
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
    tam = "A0"
    lado_a_lado(f"{a}_{tam}_vista-2000px.png", f"{b}_{tam}_vista-2000px.png").save(f"{b}_comparacion_vista.png")
    for z in ZONAS:
        lado_a_lado(f"{a}_{tam}_recorte-100_{z}.png", f"{b}_{tam}_recorte-100_{z}.png", ancho=4030).save(f"{b}_comparacion_100_{z}.png")
    print("escrito:", f"{b}_comparacion_*.png")


if __name__ == "__main__":
    main()
