# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: ver LICENSE y NOTICE en la raíz del repositorio.
"""De los PDF de master/: TIFF a 600 ppp (400 en el tamaño mayor), JPEG sacado del TIFF, vista de 2000 px, recortes y hoja de contacto.

Uso: python master.py [v1 v2 v3]   (sin argumentos, todas y la hoja de contacto)
"""
import subprocess
import sys
import tempfile

from PIL import Image, ImageCms, ImageDraw, ImageFont

from lamina import AQUI, ENTREGA
from versiones import VERSIONES

Image.MAX_IMAGE_PIXELS = None
SRGB = ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes()
PPP = (600, 400)  # tamaño base y tamaño mayor
# recortes al 100 % del tamaño base: centro en mm desde la esquina superior izquierda
RECORTES = {
    'v1': {'linea-caldera-del-wolf': (365, 225), 'color-macizo': (330, 520), 'texto-lista-y-garua': (452, 778)},
    'v2': {'linea-cumbres-altas': (190, 120), 'color-islotes': (675, 490), 'texto-lista': (672, 222)},
    'v3': {'linea-cerro-azul': (330, 175), 'trama-volcan-ecuador': (215, 330), 'texto-lista-y-pie': (322, 553)},
}
TITULOS = {'v1': 'v1 · Macizo coloreado · A1, A0', 'v2': 'v2 · Cordillera en fila · A1, A0',
           'v3': 'v3 · Solo tinta · A2, A1'}


def exportar(v):
    cfg = VERSIONES[v]()
    (ENTREGA / 'recortes').mkdir(exist_ok=True)
    for n, ((t, _), ppp) in enumerate(zip(cfg['tamanos'], PPP)):
        base = ENTREGA / 'master' / f"{cfg['archivo']}_{t}"
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(['pdftoppm', '-r', str(ppp), '-singlefile', '-tiff', f'{base}.pdf', f'{tmp}/a'], check=True)
            im = Image.open(f'{tmp}/a.tif').convert('RGB')
            im.load()
        im.save(f'{base}_{ppp}ppp.tif', compression='tiff_lzw', tiffinfo={317: 2}, dpi=(ppp, ppp), icc_profile=SRGB)
        with Image.open(f'{base}_{ppp}ppp.tif') as tif:
            tif.save(f'{base}_{ppp}ppp.jpg', quality=96, subsampling=0, dpi=(ppp, ppp), icc_profile=SRGB)
        print(base.name, im.size, flush=True)
        if n:
            continue
        im = im.reduce(2)  # vista y recortes, a 300 ppp
        k = 2000 / max(im.size) if im.width > im.height else 2000 / im.width
        p = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS, reducing_gap=4)
        p.save(ENTREGA / f"{cfg['archivo']}.png", icc_profile=SRGB)
        for r, (x, y) in RECORTES[v].items():
            a = min(max(0, round(x / 25.4 * 300) - 750), im.width - 1500)
            b = min(max(0, round(y / 25.4 * 300) - 500), im.height - 1000)
            im.crop((a, b, a + 1500, b + 1000)).save(ENTREGA / f'recortes/{v}-{r}.png', icc_profile=SRGB)


def contacto():
    f = ImageFont.truetype(str(AQUI / 'fuentes/OldStandardTT-Regular.ttf'), 28)
    vs = {v: Image.open(ENTREGA / f"{VERSIONES[v]()['archivo']}.png") for v in VERSIONES}
    alto, m = 860, 50
    anchos = {v: round(p.width * alto / p.height) for v, p in vs.items()}
    k = (2000 - m * (len(vs) + 1)) / sum(anchos.values())
    alto = round(alto * k)
    hoja = Image.new('RGB', (2000, alto + 2 * m + 60), '#D9D2C2')
    d = ImageDraw.Draw(hoja)
    x = m
    for v, p in vs.items():
        w = round(anchos[v] * k)
        d.rectangle((x + 5, m + 5, x + w + 4, m + alto + 4), fill='#BDB5A3')
        hoja.paste(p.convert('RGB').resize((w, alto), Image.LANCZOS), (x, m))
        d.text((x, m + alto + 18), TITULOS[v], font=f, fill='#33291F')
        x += w + m
    hoja.save(ENTREGA / 'hoja-de-contacto.png', icc_profile=SRGB)


if __name__ == '__main__':
    for v in sys.argv[1:] or VERSIONES:
        exportar(v)
    if all((ENTREGA / f"{c()['archivo']}.png").exists() for c in VERSIONES.values()):
        contacto()
