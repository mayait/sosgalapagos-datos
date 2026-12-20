# Art Galápagos · mapas históricos con relieve
# Autoría: Julián Maya · Apache 2.0 (ver LEEME.md)
"""Relieve deformado hacia una carta muy antigua, isla por isla.

En cartas como la de Colnett (1793-94, ed. 1832) las islas están corridas decenas de km,
con otra forma y otro tamaño, y ningún ajuste global las hace casar. Aquí se respeta la carta:
  1. Se extrae de la propia carta la tierra que dibuja: el grabado cierra cada costa, así que
     todo lo que no se alcanza rellenando el mar desde fuera es tierra. Las costas punteadas
     («sin levantar») se completan con polígonos a mano (tierra_extra_px).
  2. Cada isla dibujada se empareja con su isla real (semilla en la carta + lon/lat real).
  3. El recuadro de la isla dibujada se lleva al recuadro de la isla real (escala distinta en
     x y en y, sin giro) y se lee ahí la altura, solo de esa isla real.
  4. El relieve se recorta a la silueta grabada, con un borde suave: el volcán queda dentro de
     la costa que dibujó Colnett, aunque la costa real sea otra.
Las islas que no se emparejan quedan planas, como se imprimieron.

Uso: python -I 03c_por_islas.py <fuente>   (lee puntos/<fuente>_islas.json)
Salidas en trabajo/: <fuente>_r<red>_carta.png, _z.npy, _tierra.png, _info.json
"""
import sys, json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as nd
import rasterio

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import RAIZ, TRABAJO

Image.MAX_IMAGE_PIXELS = None
fuente = sys.argv[1]
cfg = json.loads((RAIZ / "puntos" / f"{fuente}_islas.json").read_text())
red = cfg.get("red", 3)
dem_path = TRABAJO / cfg.get("dem", "dem_2s.tif")


def merc(lat):
    return np.degrees(np.log(np.tan(np.pi / 4 + np.radians(lat) / 2)))


def imerc(y):
    return np.degrees(2 * np.arctan(np.exp(np.radians(y))) - np.pi / 2)


im = Image.open(RAIZ / cfg["imagen"]).convert("RGB")
if "recorte_px" in cfg:  # todas las coordenadas del json son de la imagen ya recortada
    im = im.crop(tuple(cfg["recorte_px"]))
if red > 1:
    im = im.reduce(red)
W, H = im.size
im.save(TRABAJO / f"{fuente}_r{red}_carta.png")
gris = np.asarray(im.convert("L"), np.float32)

# 1. Tierra dibujada
if cfg.get("tierra_color") == "verde":  # carta iluminada a mano: la tierra va en verde
    rgb = np.asarray(im, np.float32)
    verde = (rgb[..., 1] - rgb[..., 0]) > cfg.get("umbral_verde", 25)
    verde = nd.binary_closing(nd.binary_opening(verde, iterations=1), iterations=3)
    dib = nd.binary_fill_holes(verde)
    for poly in cfg.get("tierra_extra_px", []):
        m = Image.new("L", (W, H), 0)
        ImageDraw.Draw(m).polygon([(x / red, y / red) for x, y in poly], fill=255)
        dib |= np.asarray(m) > 0
    labd, _ = nd.label(dib)
if cfg.get("tierra_color") != "verde":
    tinta = (255 - gris) - nd.gaussian_filter(255 - gris, 20) > cfg.get("umbral_tinta", 18)
    tinta = nd.binary_closing(tinta, iterations=2)
    x0, y0, x1, y1 = [int(v / red) for v in cfg["marco_px"]]
    marco = np.zeros_like(tinta); marco[y0:y1, x0:x1] = True
    lab, n = nd.label(~tinta & marco)
    tam = nd.sum(np.ones_like(lab), lab, range(1, n + 1))
    mar = lab == (np.argmax(tam) + 1)
    dib = marco & ~mar
    dib = nd.binary_opening(dib, iterations=cfg.get("apertura", 4))
    for poly in cfg.get("tierra_extra_px", []):
        m = Image.new("L", (W, H), 0)
        ImageDraw.Draw(m).polygon([(x / red, y / red) for x, y in poly], fill=255)
        dib |= np.asarray(m) > 0
    labd, _ = nd.label(dib)

# Relieve real y sus islas
with rasterio.open(dem_path) as d:
    dem = d.read(1); T = d.transform
labr, _ = nd.label(dem > 0.5)
rows = np.arange(dem.shape[0]); lat_fila = (T * (np.zeros_like(rows), rows + 0.5))[1]


def comp_cerca(labm, x, y, r=40):
    y, x = int(y), int(x)
    v = labm[max(0, y - r):y + r + 1, max(0, x - r):x + r + 1]
    if not v.any():
        return 0
    yy, xx = np.nonzero(v)
    k = np.argmin((yy - min(r, y)) ** 2 + (xx - min(r, x)) ** 2)
    return v[yy[k], xx[k]]


z = np.zeros((H, W), np.float32)
peso = np.zeros((H, W), np.float32)
info = {"fuente": fuente, "reduccion": red, "islas": {}}
Ti = ~T
for isla in cfg["islas"]:
    ids = [comp_cerca(labd, *(np.array(isla["semilla_px"]) / red))]
    ids += [comp_cerca(labd, *(np.array(p) / red)) for p in isla.get("unir_px", [])]
    ids = [i for i in ids if i]
    if not ids:
        info["islas"][isla["nombre"]] = "sin silueta en la carta: plana"; continue
    sil = np.isin(labd, ids)
    c, r = Ti * tuple(isla["lonlat"])
    idr = comp_cerca(labr, c, r, 60)
    if not idr:
        info["islas"][isla["nombre"]] = "sin isla real: plana"; continue
    real = labr == idr
    if "lat_min" in isla:
        real &= (lat_fila >= isla["lat_min"])[:, None]
    if "lat_max" in isla:
        real &= (lat_fila <= isla["lat_max"])[:, None]
    # recuadros
    sy, sx = np.nonzero(sil)
    ry, rx = np.nonzero(real)
    lon_r = (T * (rx + 0.5, ry + 0.5))[0]; lat_r = (T * (rx + 0.5, ry + 0.5))[1]
    a_lon, b_lon = lon_r.min(), lon_r.max()
    a_my, b_my = merc(lat_r.max()), merc(lat_r.min())  # arriba = norte
    px0, px1, py0, py1 = sx.min(), sx.max() + 1, sy.min(), sy.max() + 1
    # píxeles de la silueta (con 3 px de holgura para el borde suave)
    zona = nd.binary_dilation(sil, iterations=3)
    yy, xx = np.nonzero(zona)
    lon = a_lon + (xx + 0.5 - px0) / (px1 - px0) * (b_lon - a_lon)
    lat = imerc(a_my + (yy + 0.5 - py0) / (py1 - py0) * (b_my - a_my))
    cc, rr = Ti * (lon, lat)
    zz = nd.map_coordinates(np.where(real, dem, 0), [rr - 0.5, cc - 0.5], order=1, cval=0)
    z[yy, xx] = np.maximum(z[yy, xx], zz)
    sx_km = (b_lon - a_lon) * 111.3 / (px1 - px0); sy_km = (a_my - b_my) * 111.3 / (py1 - py0)
    info["islas"][isla["nombre"]] = {"km_por_px_x": round(float(sx_km), 3), "km_por_px_y": round(float(sy_km), 3)}

# 4. Recorte a la silueta grabada, con borde suave (el relieve baja a 0 en la costa dibujada)
borde = nd.gaussian_filter(dib.astype(np.float32), 1.2)
z = z * np.clip(borde * 1.5, 0, 1)
np.save(TRABAJO / f"{fuente}_r{red}_z.npy", z.astype(np.float32))
ver = np.asarray(im).copy()
ver[dib] = (ver[dib] * 0.6 + np.array([0, 110, 0]) * 0.4).astype(np.uint8)
Image.fromarray(ver).save(TRABAJO / f"{fuente}_r{red}_tierra.png")
# escala media (para la exageración): km por píxel en la carta
esc = [v["km_por_px_x"] for v in info["islas"].values() if isinstance(v, dict)]
info["m_por_px_mediana"] = float(np.median(esc) * 1000)
info.update(ancho=W, alto=H, z_max=float(z.max()))
(TRABAJO / f"{fuente}_r{red}_info.json").write_text(json.dumps(info, indent=1, ensure_ascii=False))
print(json.dumps(info, ensure_ascii=False, indent=1))
