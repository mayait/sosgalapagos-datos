# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: ver LICENSE y NOTICE en la raíz del repositorio.
"""De los PDF vectoriales: TIFF a 300 ppp, JPEG sacado del TIFF, vista de 2000 px, recortes y hoja de contacto."""
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageCms, ImageDraw, ImageFont

from lamina import AQUI, PAPEL, PIEZAS, SALIDA

Image.MAX_IMAGE_PIXELS = None
SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
# recortes al 100 %: nombre → esquina superior izquierda en mm (desde arriba)
RECORTES = {
    'v1': {'linea-fina': (292, 140), 'textura-cerro-azul': (440, 140), 'texto-pequeno': (30, 290)},
    'v2': {'linea-fina': (292, 140), 'lavado-san-cristobal': (1320, 140), 'texto-pequeno': (30, 290)},
    'v3': {'linea-fina': (335, 90), 'isabela-desde-el-este': (720, 90), 'texto-pequeno': (30, 310)},
}
TITULOS = {'v1': 'v1 · Grabado en línea negra · 1500 × 375 mm', 'v2': 'v2 · Coloreada a mano · 1500 × 375 mm',
           'v3': 'v3 · Dos filas · 1189 × 396 mm'}


def main():
    (SALIDA / 'recortes').mkdir(exist_ok=True)
    vistas = {}
    for v, piezas in PIEZAS.items():
        for n, (nombre, W, H, *_) in enumerate(piezas):
            pdf = SALIDA / f'master/{nombre}.pdf'
            with tempfile.TemporaryDirectory() as t:
                subprocess.run(['pdftoppm', '-r', '300', '-singlefile', '-tiff', str(pdf), f'{t}/a'], check=True)
                im = Image.open(f'{t}/a.tif').convert('RGB')
                im.load()
            base = SALIDA / f'master/{nombre}_300ppp'
            im.save(f'{base}.tif', compression='tiff_lzw', dpi=(300, 300), icc_profile=SRGB)
            tif = Image.open(f'{base}.tif')
            tif.save(f'{base}.jpg', quality=97, subsampling=0, dpi=(300, 300), icc_profile=SRGB)
            print(nombre, im.size)
            if n:
                continue
            p = im.resize((2000, round(2000 * im.height / im.width)), Image.LANCZOS, reducing_gap=4)
            p.save(SALIDA / f"{nombre.split('_')[0]}.png", icc_profile=SRGB)
            vistas[v] = p
            for r, (x, y) in RECORTES[v].items():
                a, b = round(x / 25.4 * 300), round(y / 25.4 * 300)
                im.crop((a, b, a + 1500, b + 1000)).save(SALIDA / f'recortes/{v}-{r}.png', icc_profile=SRGB)
    f = ImageFont.truetype(str(AQUI / 'fuentes/IMFeENrm28P.ttf'), 30)
    alto = sum(round(p.height * .94) + 100 for p in vistas.values()) + 40
    hoja = Image.new('RGB', (2000, alto), '#D9D2C2')
    d = ImageDraw.Draw(hoja)
    y = 40
    for v, p in vistas.items():
        q = p.resize((1880, round(p.height * .94)), Image.LANCZOS)
        d.rectangle((64, y + 5, 1944, y + q.height + 5), fill='#BDB5A3')
        hoja.paste(q, (60, y))
        d.text((60, y + q.height + 18), TITULOS[v], font=f, fill='#2A241E')
        y += q.height + 100
    assert hoja.getbbox() and PAPEL
    hoja.save(SALIDA / 'hoja-de-contacto.png', icc_profile=SRGB)


if __name__ == '__main__':
    main()
