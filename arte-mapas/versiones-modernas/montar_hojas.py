# USFQ · SOS Galápagos · Julián Maya
# Art Galápagos: descarga miniaturas y monta hojas de contacto por familia. Uso: python3 -I montar_hojas.py [familia...]
import csv, io, os, sys, subprocess
from PIL import Image, ImageDraw, ImageFont
R = os.path.dirname(os.path.abspath(__file__))
MIN = os.path.join(R, 'miniaturas')
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36'
def leer(n):
    with open(os.path.join(R, n), newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f, delimiter='|'))
def fuente(tam, negrita=False):
    for p in (['/System/Library/Fonts/Supplemental/Georgia Bold.ttf'] if negrita else []) + ['/System/Library/Fonts/Supplemental/Georgia.ttf', '/System/Library/Fonts/Helvetica.ttc']:
        if os.path.exists(p): return ImageFont.truetype(p, tam)
    return ImageFont.load_default()
def envolver(d, texto, f, ancho):
    lineas, actual = [], ''
    for p in texto.split(' '):
        prueba = (actual + ' ' + p).strip()
        if d.textlength(prueba, font=f) <= ancho or not actual: actual = prueba
        else: lineas.append(actual); actual = p
    return lineas + ([actual] if actual else [])
def miniatura(o):
    dst = os.path.join(MIN, o['id'] + '.jpg')
    if os.path.exists(dst): return dst
    datos = subprocess.run(['curl', '-sL', '-m', '40', '-A', UA, '-e', o['url'], o['img']], capture_output=True).stdout
    im = Image.open(io.BytesIO(datos)).convert('RGB')
    im.thumbnail((600, 600), Image.LANCZOS)
    im.save(dst, quality=86)
    return dst
def hoja(fam, obras):
    W, M, G = 2000, 80, 50
    cols = 2 if len(obras) == 4 else (4 if len(obras) >= 9 else 3)
    cw = (W - 2 * M - (cols - 1) * G) // cols
    t1, t2, t3, t4 = fuente(64, True), fuente(32), fuente(28, True), fuente(24)
    celdas = []
    for o in obras:
        im = Image.open(miniatura(o)); im.thumbnail((cw, int(cw * 1.1)), Image.LANCZOS)
        celdas.append((o, im))
    filas = [celdas[i:i + cols] for i in range(0, len(celdas), cols)]
    def alto_fila(f): return max(im.height for _, im in f) + 190
    H = 260 + sum(alto_fila(f) for f in filas) + M
    lienzo = Image.new('RGB', (W, H), (247, 244, 236)); d = ImageDraw.Draw(lienzo)
    d.text((M, 70), f"{fam['num']}. {fam['nombre']}", font=t1, fill=(30, 30, 30))
    d.text((M, 160), fam['linea'], font=t2, fill=(90, 85, 75))
    d.line((M, 225, W - M, 225), fill=(190, 180, 160), width=2)
    y = 260
    for f in filas:
        h = alto_fila(f)
        for i, (o, im) in enumerate(f):
            x = M + i * (cw + G)
            lienzo.paste(im, (x + (cw - im.width) // 2, y))
            ty = y + max(i2.height for _, i2 in f) + 18
            yy = ty
            for linea in envolver(d, f"{o['autor']} · {o['anio']}", t3, cw)[:2]:
                d.text((x, yy), linea, font=t3, fill=(30, 30, 30)); yy += 36
            for linea in envolver(d, o['titulo'], t4, cw)[:3]:
                d.text((x, yy + 2), linea, font=t4, fill=(100, 95, 85)); yy += 30
        y += h
    out = os.path.join(R, f"familia-{fam['num']}-{fam['slug']}.png")
    lienzo.save(out, optimize=True); print(out, lienzo.size)
os.makedirs(MIN, exist_ok=True)
obras, familias = leer('obras.csv'), leer('familias.csv')
pedidas = sys.argv[1:]
for fam in familias:
    if pedidas and fam['num'] not in pedidas: continue
    hoja(fam, [o for o in obras if o['familia'] == fam['num']])
