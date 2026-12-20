# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Carta de la Vénus (1842) · paso 4: papel × tinta × luz, por franjas, directo al TIFF.

  papel   el color del propio escaneo, con sus manchas, más fibra generada que recibe el mismo sol;
  tinta   la del grabado (paso 3), multiplicada: nunca pasa por el render;
  luz     los dos pases de Blender (paso 2). En la tierra no hay ningún color de relleno: solo papel.

Uso: python -I 04_componer.py v1|v2|v3 salida.tif --ancho 9933 --ppp 300 [--bits 16]
La fibra se dibuja a su tamaño real en la página que indican ancho y ppp.
"""
import argparse, glob, io, os, subprocess
import numpy as np, tifffile
from PIL import Image, ImageDraw, ImageFont, ImageCms
from scipy import ndimage as ndi

Image.MAX_IMAGE_PIXELS = None
D = os.environ["DATOS"]
CREDITO = ["« Carte d’une partie de l’archipel des Galapagos », U. de Tessan, fragata La Vénus, 1838. Dépôt général de la Marine, París, 1842.",
           "Fuente: Bibliothèque Sainte-Geneviève, París, FOL LA ROQ 1494 NOR (dominio público).",
           "Relieve: Copernicus DEM GLO-30 © DLR e.V. 2010–2014 y © Airbus Defence and Space GmbH 2014–2018, provisto por COPERNICUS",
           "para la Unión Europea y la ESA; todos los derechos reservados. Alturas exageradas. No sirve para navegar."]
A = 2 ** .5
# Todo en píxeles del escaneo. piezas: (x0, y0, x1, y1) del escaneo → (dx, dy) en la página, y si lleva luz.
PAG = {
 "v1": dict(w=8290, h=round(8290*A), luz="manana", papel=(241, 229, 207), tinta=(38, 33, 30),
            piezas=[((330, 560, 8540, 12150), 50, 0, 1, 90)],
            emblema=(4145, 11070, 330), texto=(4145, 11330, 46)),
 "v2": dict(w=6600, h=round(6600*A), luz="manana", papel=(241, 229, 207), tinta=(38, 33, 30),
            piezas=[((1220, 1225, 3416, 2690), 2170, 430, 0, 10), ((2060, 4880, 7560, 8960), 550, 2010, 1, 0),
                    ((5595, 1560, 7360, 1935), 528, 6230, 0, 10), ((5625, 2075, 7340, 2465), 2400, 6215, 0, 10),
                    ((5570, 3745, 7415, 4080), 4224, 6270, 0, 10),
                    ((5308, 2560, 7672, 3010), 776, 6680, 0, 10), ((5375, 3185, 7612, 3545), 3589, 6770, 0, 10),
                    ((4605, 9785, 7685, 10210), 792, 7230, 0, 10), ((5390, 10690, 6900, 11020), 4338, 7290, 0, 10),
                    ((4565, 10290, 7694, 10620), 1735, 7720, 0, 10)],
            borra=[(800, 7225, 905, 7308), (3800, 7225, 3890, 7308), (2700, 6690, 3060, 6885)],   # cabos sueltos de otras líneas
            marco=(550, 2010, 6050, 6090), emblema=(3300, 8390, 330), texto=(3300, 8660, 42)),
 "v3": dict(w=7000, h=round(7000/A), luz="tarde", papel=(241, 234, 218), tinta=(24, 50, 86),
            piezas=[((1560, 4960, 7600, 8790), 480, 380, 1, 0), ((1478, 1535, 3470, 1672), 480, 4400, 0, 10)],
            marco=(480, 380, 6520, 4210), emblema=(3500, 4530, 270), texto=(6520, 4475, 37), derecha=True),
}
LUZ = {"manana": dict(sol=.66, cielo=.34, cs=(1.04, 1., .91), cc=(1., 1., 1.), gama=1.7, mar=1.0, fibra=.085, alza=.42),
       "tarde": dict(sol=.60, cielo=.40, cs=(1.10, .99, .80), cc=(1., 1., 1.02), gama=1.5, mar=.95, fibra=.075, alza=.27)}

lin = lambda v: np.where(np.asarray(v) <= 10.31, np.asarray(v) / 3294.6, ((np.asarray(v) / 255 + .055) / 1.055) ** 2.4).astype(np.float32)


def srgb(v):
    v = np.clip(v, 0, 1)
    return np.where(v <= .0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - .055) * 255


def fibra(n=1536):
    """Altura de la fibra de un papel de trapo a 300 ppp, en una tesela sin costuras (media 0, σ 1)."""
    r = np.random.default_rng(1842); ac = np.zeros((n, n), np.float32)
    for _ in range(8):
        im = Image.new("L", (2*n, 2*n)); d = ImageDraw.Draw(im)
        for _ in range(4200):
            x, y = r.uniform(0, 2*n, 2); th, cu, la = r.uniform(0, np.pi), r.normal(0, .2), r.uniform(5, 24); p = [(x, y)]
            for _ in range(5):
                th += cu; p.append((p[-1][0] + la*np.cos(th), p[-1][1] + la*np.sin(th)))
            k, g = int(r.uniform(80, 255)), int(r.integers(1, 4))
            for dx in (-2*n, 0, 2*n):
                for dy in (-2*n, 0, 2*n):
                    if -150 < x+dx < 2*n+150 and -150 < y+dy < 2*n+150:
                        d.line([(a+dx, b+dy) for a, b in p], fill=k, width=g)
        ac += np.asarray(im.resize((n, n), Image.BOX), np.float32)
    ac = ndi.gaussian_filter(ac, .6, mode="wrap") - ndi.gaussian_filter(ac, 14, mode="wrap")
    q = lambda *ss: sum(ndi.gaussian_filter(r.normal(size=(n, n)), s, mode="wrap") * s * k for s, k in ss)
    z = q((.8, 1), (1.7, .8), (3.5, .6), (7, .35)); f = .5 * ac / ac.std() + .9 * z / z.std()
    return f.astype(np.float32)


def pie(P, e, W, H):
    """Emblema, créditos y filete del marco, como tinta (0 a 1) a tamaño final; devuelve trozos (y, x, máscara)."""
    sal = []; cx, cy, t = P["emblema"]; t = round(t * e)
    png = subprocess.run(["rsvg-convert", "-w", str(t), "-h", str(t), f"{D}/emblema-art-galapagos.svg"], check=True, capture_output=True).stdout
    s = Image.open(io.BytesIO(png)).convert("RGBA"); f = Image.new("RGBA", s.size, "white")
    sal.append((round(cy*e - t/2), round(cx*e - t/2), 1 - np.asarray(Image.alpha_composite(f, s).convert("L"), np.float32) / 255))
    tx, ty, c = P["texto"]; q = 3; ft = ImageFont.truetype(f"{D}/CormorantGaramond-Medium.ttf", round(c*e*q))
    for i, l in enumerate(CREDITO):
        a = round(ft.getlength(l)); im = Image.new("L", (a + 8*q, round(c*e*q*1.5))); ImageDraw.Draw(im).text((4*q, 0), l, font=ft, fill=255)
        im = im.resize((im.width//q, im.height//q), Image.BOX)
        x = tx*e - (im.width if P.get("derecha") else im.width/2)
        sal.append((round((ty + i*c*1.28) * e), round(x), np.asarray(im, np.float32) / 255 * .92))
    return sal


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("v"); ap.add_argument("salida"); ap.add_argument("--ancho", type=int, default=2000)
    ap.add_argument("--ppp", type=int, default=300); ap.add_argument("--bits", type=int, choices=(8, 16), default=8); a = ap.parse_args()
    P = PAG[a.v]; W = a.ancho; e = W / P["w"]; H = {("v1", 9933): 14043, ("v1", 7016): 9933, ("v1", 4961): 7016, ("v2", 7016): 9933, ("v2", 4961): 7016,
         ("v3", 7016): 4961}.get((a.v, W), round(P["h"] * e))   # A0, A1 y A2 exactos a 300 ppp
    Q = LUZ[P["luz"]]; R = np.load(f"{D}/tinta.npy", mmap_mode="r"); pap = np.load(f"{D}/papel8.npy").astype(np.float32); hoja = np.load(f"{D}/hoja8.npy")
    pap = np.stack([ndi.gaussian_filter(pap[..., c], 5) for c in range(3)], -1)
    viejo = lin(pap); viejo /= np.median(viejo[hoja], 0); viejo = viejo ** .7
    hd = np.clip((ndi.distance_transform_edt(ndi.binary_erosion(hoja, iterations=4))) / 14, 0, 1).astype(np.float32)
    luces = [np.load(p) for p in sorted(glob.glob(f"{D}/luz/{P['luz']}_*.npz"))]
    luces = [(l["caja"], float(l["escala"]), l["sol"].astype(np.float32), l["cielo"].astype(np.float32)) for l in luces]
    az, alt = np.radians(315 if P["luz"] == "manana" else 290), np.radians(36 if P["luz"] == "manana" else 27)
    F = fibra(); nF = F.shape[0]; kf = a.ppp / 300
    masc = np.load(f"{D}/alturas.npz"); tierra = []
    for k in masc.files:
        if k.startswith("t_"): o = masc["o_"+k[2:]]; tierra.append((o, np.clip(masc[k][::2, ::2] * 1.0, 0, 1)))
    # papel liso del escaneo para lo que cae fuera de la hoja y para los márgenes compuestos
    liso = np.asarray(R[4660:5200, 1880:2360], np.float32); liso = liso / ndi.gaussian_filter(liso, 25)
    liso = np.clip(liso, .94, 1.08); e2 = np.concatenate([liso, liso[::-1]], 0); liso = np.concatenate([e2, e2[:, ::-1]], 1)
    blanco, negro = lin(P["papel"]), lin(P["tinta"])
    pp = pie(P, e, W, H); m = P.get("marco"); rng = np.random.default_rng(7)
    icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    tmp = a.salida + ".dat"; dt, top = (np.uint16, 65535) if a.bits == 16 else (np.uint8, 255)
    out = np.memmap(tmp, dt, "w+", shape=(H, W, 3)); B = 768
    for y in range(0, H, B):
        h = min(B, H - y)
        px = (np.arange(W) + .5) / e - .5; py = (np.arange(y, y+h) + .5) / e - .5
        r = liso[np.ix_(np.rint(py).astype(int) % liso.shape[0], np.rint(px).astype(int) % liso.shape[1])].copy()
        if e < .8: r = 1 + (r - 1) * e                       # vista reducida: el grano se promedia
        fondo = r.copy()
        col = np.ones((h, W, 3), np.float32); S = np.ones((h, W, 3), np.float32); C = np.ones((h, W, 3), np.float32); T = np.zeros((h, W), np.float32)
        for (x0, y0, x1, y1), dx, dy, con, fu in P["piezas"]:
            i0, i1 = max(0, int(np.ceil(dx*e))), min(W, int((dx+x1-x0)*e)); j0, j1 = max(y, int(np.ceil(dy*e))), min(y+h, int((dy+y1-y0)*e))
            if j1 <= j0: continue
            sx = x0 - dx + np.array([i0, i1]) / e; sy = y0 - dy + np.array([j0, j1]) / e
            X0, Y0, X1, Y1 = int(sx[0])-6, int(sy[0])-6, int(sx[1])+8, int(sy[1])+8
            X0, Y0 = max(X0, 0), max(Y0, 0); tr = np.asarray(R[Y0:Y1, X0:X1], np.float32)
            t = np.asarray(Image.fromarray(tr).resize((i1-i0, j1-j0), Image.LANCZOS, box=(sx[0]-X0, sy[0]-Y0, min(sx[1]-X0, tr.shape[1]), min(sy[1]-Y0, tr.shape[0]))))
            q = np.s_[j0-y:j1-y, i0:i1]
            if not con: u = np.clip((t - .84) / .09, 0, 1); t = t * (1-u) + np.minimum(r[q], 1.1) * u      # título y vistas: solo la tinta
            ex, ey = (np.arange(i0, i1)+.5)/e - .5 - dx + x0, (np.arange(j0, j1)+.5)/e - .5 - dy + y0
            YY, XX = np.meshgrid((ey+.5)/8-.5, (ex+.5)/8-.5, indexing="ij")
            p = ndi.map_coordinates(hd, [YY, XX], order=1, mode="constant")
            if fu:
                g = lambda v, a, b: np.clip(np.minimum(v - a, b - v) / fu, 0, 1)      # borde fundido con el papel
                p = p * np.minimum.outer(g(ey, y0, y1), g(ex, x0, x1))
            r[q] = r[q] * (1-p) + t * p
            if con:
                vj = np.stack([ndi.map_coordinates(viejo[..., c], [YY, XX], order=1, mode="nearest") for c in range(3)], -1)
                b = np.clip(np.minimum.outer(np.minimum(np.arange(j0, j1)-dy*e, (dy+y1-y0)*e-np.arange(j0, j1)), np.full(i1-i0, 1e9)), 0, None)
                b = np.minimum(b, np.minimum(np.arange(i0, i1)-dx*e, (dx+x1-x0)*e-np.arange(i0, i1))[None]); b = np.clip(b / (300*e), 0, 1)[..., None]
                col[q] = 1 + (vj - 1) * b * (1 if a.v == "v1" else .6)
            if con:
                for (a0, b0, a1, b1), es, sol, cie in luces:
                    u0, u1 = np.searchsorted(ex, [a0+1, a1-1]); w0, w1 = np.searchsorted(ey, [b0+1, b1-1])
                    if u1 <= u0 or w1 <= w0: continue
                    GY, GX = np.meshgrid((ey[w0:w1]+.5-b0)*es-.5, (ex[u0:u1]+.5-a0)*es-.5, indexing="ij"); k = np.s_[j0-y+w0:j0-y+w1, i0+u0:i0+u1]
                    for Z, N in ((S, sol), (C, cie)):
                        Z[k] *= np.stack([ndi.map_coordinates(N[..., c], [GY, GX], order=1, mode="nearest") for c in range(3)], -1)
                for (a0, b0), N in tierra:
                    u0, u1 = np.searchsorted(ex, [a0, a0+N.shape[1]-1]); w0, w1 = np.searchsorted(ey, [b0, b0+N.shape[0]-1])
                    if u1 <= u0 or w1 <= w0: continue
                    GY, GX = np.meshgrid(ey[w0:w1]-b0, ex[u0:u1]-a0, indexing="ij"); k = np.s_[j0-y+w0:j0-y+w1, i0+u0:i0+u1]
                    T[k] = np.maximum(T[k], ndi.map_coordinates(N, [GY, GX], order=1))
        for x0, y0, x1, y1 in P.get("borra", ()):
            q = np.s_[max(0, np.searchsorted(py, y0)):np.searchsorted(py, y1), np.searchsorted(px, x0):np.searchsorted(px, x1)]
            r[q] = fondo[q]
        if m:                                                  # filete doble, como el de la carta
            for d, g in ((0, 5), (-32, 17)):
                x0, y0, x1, y1 = m[0]+d, m[1]+d, m[2]-d, m[3]-d; g2 = g/2
                fx = lambda v, c: np.clip((g2 - np.abs(v - c)) * e + .5, 0, 1)
                dentroX = ((px > x0-g2) & (px < x1+g2)).astype(np.float32); dentroY = ((py > y0-g2) & (py < y1+g2)).astype(np.float32)
                l = np.maximum(np.outer(np.maximum(fx(py, y0), fx(py, y1)), dentroX), np.outer(dentroY, np.maximum(fx(px, x0), fx(px, x1))))
                r *= 1 - .93 * l
        for ty, tx, K in pp:
            j0, j1 = max(y, ty), min(y+h, ty+K.shape[0])
            if j1 > j0: r[j0-y:j1-y, tx:tx+K.shape[1]] *= 1 - .9 * K[j0-ty:j1-ty]
        # tinta: el negro del grabado vuelve a ser negro, sin tocar los medios tonos del buril
        n = np.clip(r, 0, 1.12); ti = np.clip((1 - n) / .92, 0, 1) ** .92; luzp = np.maximum(n, 1)
        alb = (blanco * col) * (1 - ti[..., None]) * luzp[..., None] + negro * ti[..., None]
        # fibra: pendiente del papel alumbrada por el mismo sol; en la sombra se apaga
        if kf * 1.0 > .5:
            gy, gx = np.gradient(F)
            iy, ix = (np.arange(y, y+h) / kf).astype(int) % nF, (np.arange(W) / kf).astype(int) % nF
            mi = (np.sin(az) * -gx + np.cos(az) * gy)[np.ix_(iy, ix)] * Q["fibra"] / np.tan(alt)
            alb *= 1 + .022 * F[np.ix_(iy, ix)][..., None]       # y un resto de textura propia, también en la sombra
            S = np.maximum(S + (np.clip(S.mean(2) * 1.5, 0, 1) * mi)[..., None], 0)
        cs, cc = np.array(Q["cs"], np.float32), np.array(Q["cc"], np.float32); w = Q["sol"]*cs + Q["cielo"]*cc
        L = np.maximum((Q["sol"]*cs*S + Q["cielo"]*cc*C) / w, 1e-3); T = T[..., None]
        L = np.where(L > 1, 1 + (L - 1) * Q["alza"], L)                 # la ladera al sol se aclara sin quemarse
        L = L ** Q["gama"] * T + L ** Q["mar"] * (1 - T); L = .10 + .90 * L ** np.array([1, 1.09, 1.24], np.float32)     # la sombra, parda: rebote del papel
        v = alb * L; v = np.where(v > .90, .90 + .075 * (1 - np.exp(-(v - .90) / .075)), v)
        out[y:y+h] = np.clip(srgb(v) * (top / 255) + rng.uniform(-.5, .5, v.shape) + .5, 0, top).astype(dt)   # con ruido de medio escalón: sin bandas
    out.flush()
    if a.salida.endswith(".png"): Image.fromarray(np.asarray(out)).save(a.salida)
    else:
        tifffile.imwrite(a.salida, out, photometric="rgb", compression="deflate", predictor=True, rowsperstrip=256,
                         resolution=(a.ppp, a.ppp), resolutionunit="INCH", iccprofile=icc, maxworkers=8)
    os.remove(tmp); print(a.salida, W, H, "ppp reales", round(a.ppp / e))


main()
