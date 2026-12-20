# Art Galápagos · mapas históricos con relieve
# Autoría: Julián Maya · Apache 2.0 (ver LEEME.md)
"""Lleva el relieve moderno al espacio de píxeles de una carta antigua.

La carta no se toca: para cada píxel de la carta se calcula a qué lon/lat corresponde y se lee
ahí la altura del relieve Copernicus. Así el grabado, los rótulos y el marco quedan intactos, y el
relieve sigue el dibujo de la carta (de ahí que en las cartas antiguas se «deforme el relieve
hacia el mapa»).

Modelo píxel → lon/lat:
  1. Ajuste global (polinomio de grado 1 o 2) en Mercator contra los puntos «reticula» (cruces
     de meridianos y paralelos impresos en la carta).
  2. Corrección local por isla (opcional): puntos «isla» (cabos, puntas) con su posición moderna.
     Los residuos se interpolan con un *thin plate spline*; los puntos de la retícula anclan el
     residuo a cero lejos de las islas.
  Islas declaradas en «planas» se dejan sin relieve (no casan con la geografía real).

Uso: python -I 03_georef.py <fuente> <reducción> [dem]
Salidas en trabajo/: <fuente>_carta.png, <fuente>_z.npy, <fuente>_control.png, <fuente>_info.json
"""
import sys, json
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy.interpolate import RBFInterpolator
from scipy import ndimage
import rasterio

sys.path.insert(0, str(Path(__file__).resolve().parent))
from comun import RAIZ, TRABAJO

Image.MAX_IMAGE_PIXELS = None
fuente = sys.argv[1]
red = int(sys.argv[2]) if len(sys.argv) > 2 else 3
dem_path = Path(sys.argv[3]) if len(sys.argv) > 3 else TRABAJO / "dem_2s.tif"
cfg = json.loads((RAIZ / "puntos" / f"{fuente}.json").read_text())


def merc(lat):
    return np.degrees(np.log(np.tan(np.pi / 4 + np.radians(lat) / 2)))


def imerc(y):
    return np.degrees(2 * np.arctan(np.exp(np.radians(y))) - np.pi / 2)


def poly_terms(x, y, grado):
    t = [np.ones_like(x), x, y]
    if grado >= 2:
        t += [x * x, x * y, y * y]
    return np.stack(t, -1)


pts = cfg["puntos"]
ret = [p for p in pts if p["tipo"] == "reticula"]
import os
isl = [p for p in pts if p["tipo"] == "isla"]
if os.environ.get("SOLO_RETICULA"):
    isl = [p for p in isl if p.get("origen") != "auto"]
grado = cfg.get("grado", 1)
escala = 1000.0  # normaliza píxeles para el ajuste
P = np.array([[p["px"], p["py"]] for p in ret]) / escala
G = np.array([[p["lon"], merc(p["lat"])] for p in ret])
A = poly_terms(P[:, 0], P[:, 1], grado)
coef, *_ = np.linalg.lstsq(A, G, rcond=None)
res_ret = A @ coef - G
info = {"fuente": fuente, "grado": grado, "rms_reticula_grados": float(np.sqrt((res_ret ** 2).mean()))}


def global_model(px, py):
    g = poly_terms(px / escala, py / escala, grado) @ coef
    return g[..., 0], g[..., 1]


tps = None
if isl:
    Pi = np.array([[p["px"], p["py"]] for p in isl])
    gx, gy = global_model(Pi[:, 0], Pi[:, 1])
    Ri = np.stack([np.array([p["lon"] for p in isl]) - gx,
                   merc(np.array([p["lat"] for p in isl])) - gy], -1)
    info["residuo_islas_km"] = {p.get("nombre", str(i)): float(np.hypot(*Ri[i]) * 111)
                               for i, p in enumerate(isl)}
    Pr = np.array([[p["px"], p["py"]] for p in ret])
    Pall = np.vstack([Pi, Pr]) / escala
    Rall = np.vstack([Ri, np.zeros((len(Pr), 2))])
    tps = RBFInterpolator(Pall, Rall, kernel="thin_plate_spline",
                          smoothing=cfg.get("suavizado", 0.0))

# Imagen de trabajo
src = RAIZ / cfg["imagen"]
im = Image.open(src).convert("RGB")
if red > 1:
    im = im.reduce(red)
W, H = im.size
im.save(TRABAJO / f"{fuente}_r{red}_carta.png")

# Malla de píxeles (centros, en coordenadas de la imagen completa)
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
fx = (xx + 0.5) * red
fy = (yy + 0.5) * red
lon, my = global_model(fx, fy)
if tps is not None:
    # TPS en una malla gruesa y luego se interpola (rápido)
    paso = 16
    gy_, gx_ = np.mgrid[0:H + paso:paso, 0:W + paso:paso]
    q = np.stack([(gx_.ravel() + 0.5) * red, (gy_.ravel() + 0.5) * red], -1) / escala
    r = tps(q).reshape(gy_.shape + (2,))
    cy, cx = yy / paso, xx / paso
    lon = lon + ndimage.map_coordinates(r[..., 0], [cy, cx], order=1)
    my = my + ndimage.map_coordinates(r[..., 1], [cy, cx], order=1)
lat = imerc(my)
np.save(TRABAJO / f"{fuente}_r{red}_lonlat.npy", np.stack([lon, lat]).astype(np.float32))

with rasterio.open(dem_path) as d:
    dem = d.read(1)
    T = ~d.transform
c, rr = T * (lon, lat)
z = ndimage.map_coordinates(dem, [rr - 0.5, c - 0.5], order=1, mode="constant", cval=0).astype(np.float32)

# Islotes que la carta dibuja algo corridos: se mueve SOLO el relieve de esa isla (componente
# conexa), sin deformar las vecinas. «mover»: [{"px","py" (punto dentro de la isla moderna,
# imagen completa), "dx","dy" (píxeles de la imagen completa), "nombre"}]
if cfg.get("mover"):
    lab, _ = ndimage.label(z > 0.5)
    for mv in cfg["mover"]:
        cy, cx = int(mv["py"] / red), int(mv["px"] / red)
        r = 12  # el punto puede caer en el hueco de un cráter: se busca la isla más cercana
        win = lab[max(0, cy - r):cy + r + 1, max(0, cx - r):cx + r + 1]
        i = 0
        if win.any():
            yy_, xx_ = np.nonzero(win)
            k = np.argmin((yy_ - min(r, cy)) ** 2 + (xx_ - min(r, cx)) ** 2)
            i = win[yy_[k], xx_[k]]
        if i == 0:
            print("aviso: no hay isla en", mv.get("nombre")); continue
        sel = lab == i
        trozo = np.where(sel, z, 0)
        z = np.where(sel, 0, z)
        dy, dx = int(round(mv["dy"] / red)), int(round(mv["dx"] / red))
        z = np.maximum(z, ndimage.shift(trozo, (dy, dx), order=0))

# Zona útil: dentro del marco (neatline) de la carta, si se declara
mask = np.ones_like(z, bool)
if "marco_px" in cfg:  # [x0, y0, x1, y1] en píxeles de la imagen completa
    x0, y0, x1, y1 = [v / red for v in cfg["marco_px"]]
    mask &= (xx >= x0) & (xx <= x1) & (yy >= y0) & (yy <= y1)
for rect in cfg.get("excluir_px", []):  # recuadros (cartelas, insertos) sin relieve
    x0, y0, x1, y1 = [v / red for v in rect]
    mask &= ~((xx >= x0) & (xx <= x1) & (yy >= y0) & (yy <= y1))
for poly in cfg.get("planas_px", []):  # islas que no casan: sin relieve
    m = Image.new("L", (W, H), 0)
    ImageDraw.Draw(m).polygon([(x / red, y / red) for x, y in poly], fill=255)
    mask &= np.asarray(m) == 0
z = np.where(mask, z, 0)
np.save(TRABAJO / f"{fuente}_r{red}_z.npy", z)

# Control: costa moderna (z > 1 m) en rojo sobre la carta
costa = (z > 1) ^ ndimage.binary_erosion(z > 1, iterations=1)
ctl = np.asarray(im).copy()
ctl[ndimage.binary_dilation(costa, iterations=1)] = (220, 0, 0)
Image.fromarray(ctl).save(TRABAJO / f"{fuente}_r{red}_control.png")
info.update(ancho=W, alto=H, reduccion=red, z_max=float(z.max()))
(TRABAJO / f"{fuente}_r{red}_info.json").write_text(json.dumps(info, indent=1, ensure_ascii=False))
print(json.dumps(info, ensure_ascii=False))
