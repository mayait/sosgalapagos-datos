# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Carta de la Vénus (1842) · paso 1: meter el relieve real en las costas que dibujó la carta.

La carta no se toca. La costa punteada se sigue con un camino de coste mínimo sobre la tinta, entre
los puntos de costas.json; las islas achuradas se sacan por densidad de tinta. Cada isla dibujada se
empareja con su isla real del Copernicus GLO-30: recuadro con recuadro y, después, una placa delgada
que lleva costa con costa. El relieve se lee con ese campo.

Salida en $DATOS/: alturas.npz (z por isla, en píxeles del escaneo), control.jpg
"""
import glob, json, os
import numpy as np, rasterio
from PIL import Image, ImageDraw
from rasterio.merge import merge
from scipy import ndimage as ndi
from scipy.interpolate import RBFInterpolator
from skimage.graph import route_through_array

Image.MAX_IMAGE_PIXELS = None
AQUI = os.path.dirname(os.path.abspath(__file__))
D = os.environ["DATOS"]
DEM = os.environ["DEM_DIR"]
F = 2                       # celdas de relieve por píxel del escaneo
PX_GRADO = 1742.0           # px por grado en la carta (retícula impresa)

def borde(m): return m & ~ndi.binary_erosion(m)

def mayor(m, sem=None):
    e, n = ndi.label(m)
    if not n: return m
    a = np.bincount(e.ravel()); a[0] = 0
    return e == a.argmax()

def costa_punteada(g, pts):
    p = np.array(pts); x0, y0 = p.min(0) - 60; x1, y1 = p.max(0) + 60
    r = g[y0:y1, x0:x1]
    t = np.clip((ndi.median_filter(r, 25) - r) / 60, 0, 1)
    c = 1 / (0.06 + ndi.gaussian_filter(t, 0.7))
    q = [tuple(v) for v in (p - (x0, y0))[:, ::-1]]
    h = []                              # cada punto se pega a la tinta más cercana
    for y, x in q:
        v = c[max(0, y-7):y+8, max(0, x-7):x+8]; j = np.unravel_index(v.argmin(), v.shape)
        h.append((max(0, y-7)+j[0], max(0, x-7)+j[1]))
    cam = []
    for a, b in zip(h, h[1:] + h[:1]):
        cam += route_through_array(c, a, b, fully_connected=True, geometric=True)[0]
    im = Image.new("L", (x1-x0, y1-y0), 0)
    ImageDraw.Draw(im).polygon([(x, y) for y, x in cam], fill=1, outline=1)
    return x0, y0, mayor(ndi.binary_opening(np.asarray(im) > 0))

def achurada(g, caja, quitar=()):
    x0, y0, x1, y1 = caja; x0 -= 30; y0 -= 30; x1 += 30; y1 += 30
    r = g[y0:y1, x0:x1]
    t = ndi.median_filter(np.pad(r, 60, mode="edge"), 51)[60:-60, 60:-60]
    t = np.clip((np.percentile(r, 85) - r) / 50, 0, 1)
    chica = (x1 - x0) < 130
    m = ndi.gaussian_filter(t, 1.2 if chica else 2.6) > 0.3
    for a, b, c, d in quitar:            # rótulos grabados encima de la orilla
        m[max(0, b-y0):max(0, d-y0), max(0, a-x0):max(0, c-x0)] = False
    m = ndi.binary_fill_holes(ndi.binary_closing(np.pad(m, 20), iterations=2 if chica else 4))[20:-20, 20:-20]
    if chica:
        return x0, y0, mayor(ndi.binary_opening(m))
    # Los rótulos pegados a la costa son franjas estrechas: no sobreviven a una apertura de 14 px de radio.
    yy, xx = np.mgrid[-14:15, -14:15]
    n = mayor(ndi.binary_opening(np.pad(m, 20), xx**2 + yy**2 <= 14**2)[20:-20, 20:-20])
    return x0, y0, mayor(ndi.binary_fill_holes(m & ndi.binary_dilation(n, iterations=5)))

def main():
    g = np.asarray(Image.open(f"{D}/fuentes/venus/plano.tif").convert("L")).astype(np.float32)
    cfg = json.load(open(f"{AQUI}/costas.json"))
    mos, tr = merge([rasterio.open(p) for p in sorted(glob.glob(f"{DEM}/*_DEM.tif"))], nodata=0)
    dem = np.clip(np.nan_to_num(mos[0]), 0, None).astype(np.float32); del mos
    extra = sorted(glob.glob(f"{D}/dem/*_DEM.tif"))      # Darwin y Wolf
    real = ndi.label(dem > 0.5)[0]
    sal, ctl = {}, np.asarray(Image.open(f"{D}/fuentes/venus/plano.tif")).copy()
    for tipo in ("punteadas", "achuradas"):
        for nom, v in cfg[tipo].items():
            x0, y0, m = costa_punteada(g, v["puntos"]) if tipo == "punteadas" else achurada(g, v["caja"], v.get("quitar", ()))
            lon, lat = v["lonlat"]
            base, T, R = dem, tr, real
            if lat > 1 and extra:
                ms, T = merge([rasterio.open(p) for p in extra], nodata=0)
                base = np.clip(np.nan_to_num(ms[0]), 0, None).astype(np.float32); R = ndi.label(base > 0.5)[0]
            c, f = int((lon - T.c) / T.a), int((lat - T.f) / T.e)
            w = R[max(0, f-60):f+60, max(0, c-60):c+60]
            ids = np.bincount(w[w > 0].ravel()) if (w > 0).any() else None
            ys, xs = np.nonzero(m)
            info = [nom, m.sum()]
            if ids is None:
                print(*info, "sin relieve real: solo gofrado"); z = np.zeros((m.shape[0]*F, m.shape[1]*F), np.float32)
            else:
                R1 = R == ids.argmax()
                s = ndi.find_objects(R1.astype(np.uint8))[0]
                s = tuple(slice(max(0, q.start-40), q.stop+40) for q in s)
                M = R1[s]; Z = np.where(M, base[s], 0)
                M = ndi.binary_fill_holes(M)
                ry, rx = np.nonzero(M)
                # recuadro → recuadro
                ax = (rx.max()-rx.min()) / (xs.max()-xs.min()); ay = (ry.max()-ry.min()) / (ys.max()-ys.min())
                ini = lambda P: np.stack([(P[:, 0]-ys.min())*ay+ry.min(), (P[:, 1]-xs.min())*ax+rx.min()], 1)
                pc = np.argwhere(borde(m)).astype(float); pm = np.argwhere(borde(M)).astype(float)
                pc = pc[::max(1, len(pc)//700)]; pm = pm[::max(1, len(pm)//700)]
                dst = ini(pc); ix = ndi.distance_transform_edt(~borde(M), return_distances=False, return_indices=True)
                if m.sum() > 1500:
                    for su in (3e4, 1e4, 3e3, 1500, 800):
                        q = np.clip(np.rint(dst), 0, np.array(M.shape)-1).astype(int)
                        oc = np.stack([ix[0][q[:, 0], q[:, 1]], ix[1][q[:, 0], q[:, 1]]], 1).astype(float)
                        cu = ((pm[:, None]-dst[None])**2).sum(-1).argmin(1)
                        A = np.vstack([pc, pc[cu]]); B = np.vstack([oc, pm])
                        tps = RBFInterpolator(A, B - ini(A), kernel="thin_plate_spline", smoothing=su)
                        dst = ini(pc) + tps(pc)
                    info += ["residuo px", round(float(np.hypot(*(dst-oc).T).mean()), 1)]
                    fn = lambda P: ini(P) + tps(P)
                else: fn = ini
                gy, gx = np.meshgrid(np.arange(0, m.shape[0]+8, 8.), np.arange(0, m.shape[1]+8, 8.), indexing="ij")
                P = np.stack([gy.ravel(), gx.ravel()], 1); C0 = ini(P).reshape(gy.shape + (2,))
                C = fn(P).reshape(gy.shape + (2,))       # se alisa la deformación: sin pliegues en las bahías
                C = C0 + ndi.gaussian_filter(C - C0, (2.5, 2.5, 0), mode="nearest") if m.sum() > 1e5 else C
                yy, xx = np.meshgrid((np.arange(m.shape[0]*F)+.5)/F-.5, (np.arange(m.shape[1]*F)+.5)/F-.5, indexing="ij")
                cc = [ndi.map_coordinates(C[..., k], [yy/8, xx/8], order=1, mode="nearest") for k in (0, 1)]
                # el mar que quede dentro de la costa dibujada toma la altura de la tierra vecina
                i2 = ndi.distance_transform_edt(~R1[s], return_distances=False, return_indices=True)
                Zl = Z[i2[0], i2[1]]
                jac = np.linalg.det(np.stack(np.gradient(C, axis=(0, 1)), -1)); info += ["pliegues", round(float((jac[2:-2, 2:-2] <= 0).mean()), 3)]
                z = np.clip(ndi.map_coordinates(Zl, cc, order=3, mode="nearest"), 0, None)
                info += ["cota", int(z.max())]
                print(*info, flush=True)
            # canto del gofrado: de 0 en la costa dibujada a 1 unos 4 px tierra adentro, redondeado
            mf = ndi.gaussian_filter(np.repeat(np.repeat(m.astype(np.float32), F, 0), F, 1), 1.5)
            t = np.sin(np.clip(ndi.distance_transform_edt(np.pad(mf > 0.5, 1))[1:-1, 1:-1] / (4.0 * F), 0, 1) * np.pi / 2)
            g8 = ndi.gaussian_filter(z, 7)             # la copa de los árboles, a medias; conos y calderas, enteros
            fu = np.sqrt(ndi.gaussian_filter((z - g8) ** 2, 9))
            z = g8 + (z - g8) * (0.55 + 0.45 * np.clip((fu - 5) / 14, 0, 1))
            sal["t_"+nom] = t.astype(np.float32)
            sal["z_"+nom] = z.astype(np.float32); sal["m_"+nom] = m; sal["o_"+nom] = np.array([x0, y0])
            b = ndi.binary_dilation(borde(m)); H = ctl[y0:y0+m.shape[0], x0:x0+m.shape[1]]; H[b] = (230, 30, 30)
            zz = z[::F, ::F]; gyy, gxx = np.gradient(ndi.gaussian_filter(zz, 1)); sh = np.clip(1 + (gyy + gxx) * 0.02, .35, 1.2)[..., None]
            H[m] = np.clip(H[m] * sh[m], 0, 255)
    np.savez_compressed(f"{D}/alturas.npz", **sal)
    Image.fromarray(ctl[4900:9000, 2200:7200]).resize((2000, 1640), Image.LANCZOS).save(f"{D}/ver/control.jpg", quality=90)

main()
