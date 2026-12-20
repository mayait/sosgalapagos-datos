# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: ver LICENSE y NOTICE en la raíz del repositorio.
"""Segmenta cada animal con Segment Anything (Apache 2.0) a partir de los puntos de figuras.json.
Solo recorta: no genera ni retoca imagen. Guarda trabajo/mascaras/<figura>.png (recorte = caja + margen)."""
import sys, json, os
import numpy as np, cv2
from PIL import Image
from scipy import ndimage as ndi
Image.MAX_IMAGE_PIXELS = None
AQUI = os.path.dirname(os.path.abspath(__file__))
T = os.environ.get("GABINETE", os.path.expanduser("~/.cache/gabinete"))
M = 60
F = json.load(open(AQUI + "/figuras.json"))
cual = sys.argv[1:] or list(F)
os.makedirs(T + "/mascaras", exist_ok=True)
pred = None


def caja(f):
    if "box" in f:
        b = f["box"]
    else:
        B = np.array([p["box"] for p in f["partes"]])
        b = [B[:, 0].min(), B[:, 1].min(), B[:, 2].max(), B[:, 3].max()]
    return b


def limpia(m, n=4000):
    l, k = ndi.label(m)
    if k > 1:
        s = ndi.sum(m, l, range(1, k + 1))
        m = np.isin(l, 1 + np.flatnonzero(s > max(n, s.max() * .01)))
    h = ~m
    l, k = ndi.label(h)
    if k:
        s = ndi.sum(h, l, range(1, k + 1))
        m = m | np.isin(l, 1 + np.flatnonzero(s < 2500))
    return m


for n in cual:
    f = F[n]
    im = Image.open(f"{T}/fuentes/{f['src']}").convert("RGB")
    b = caja(f)
    x0, y0, x1, y1 = max(b[0] - M, 0), max(b[1] - M, 0), min(b[2] + M, im.width), min(b[3] + M, im.height)
    a = np.asarray(im.crop((x0, y0, x1, y1)))
    if f.get("metodo") in ("tinta", "papel"):
        g = a.astype(np.float32)
        fondo = cv2.GaussianBlur(cv2.dilate(cv2.resize(g, None, fx=.1, fy=.1, interpolation=3), np.ones((25, 25))), (0, 0), 12)
        d = np.abs(g / cv2.resize(fondo, (g.shape[1], g.shape[0])) - 1).max(2)
        t = d > (.28 if f["metodo"] == "tinta" else .16)
        c = f.get("cierre", 13)
        e = cv2.getStructuringElement(2, (c, c))
        m = cv2.morphologyEx(t.astype(np.uint8), 3, e)
        m = ndi.binary_fill_holes(m)
        m = cv2.morphologyEx(m.astype(np.uint8), 2, cv2.getStructuringElement(2, (5, 5))) > 0
        m = limpia(m, 20000)
    else:
        if pred is None:
            from segment_anything import sam_model_registry, SamPredictor
            s = sam_model_registry["vit_b"](checkpoint=T + "/sam_vit_b.pth").to("cpu")
            pred = SamPredictor(s)
        m = np.zeros(a.shape[:2], bool)
        for p in f["partes"]:
            q = p["box"]
            u0, v0 = max(q[0] - M, x0), max(q[1] - M, y0)
            u1, v1 = min(q[2] + M, x1), min(q[3] + M, y1)
            sub = a[v0 - y0:v1 - y0, u0 - x0:u1 - x0]
            # ver la mancha, no la trama: se suaviza el rayado antes de segmentar
            pred.set_image(cv2.GaussianBlur(sub, (0, 0), f.get("suave", 2.5)))
            pt = np.array(p["mas"] + p["menos"], float) - [u0, v0]
            lb = np.array([1] * len(p["mas"]) + [0] * len(p["menos"]))
            bx = np.array(q, float) - [u0, v0, u0, v0]
            _, _, lo = pred.predict(pt, lb, bx, multimask_output=False)
            for _ in range(2):
                mm, sc, lo = pred.predict(pt, lb, bx, mask_input=lo, multimask_output=False, return_logits=True)
            lg = cv2.GaussianBlur(mm[0].astype(np.float32), (0, 0), 3)
            m[v0 - y0:v1 - y0, u0 - x0:u1 - x0] |= lg > 0
    for q in f.get("quitar", []):
        z = np.zeros(m.shape, np.uint8)
        cv2.fillPoly(z, [np.array(q, int) - [x0, y0]], 1)
        m &= z == 0
    for q in f.get("poner", []):
        z = np.zeros(m.shape, np.uint8)
        cv2.fillPoly(z, [np.array(q, int) - [x0, y0]], 1)
        m |= z > 0
    m = limpia(m)
    if f.get("solo_mayor"):
        l, k = ndi.label(ndi.binary_dilation(m, iterations=6))
        m &= l == 1 + np.argmax(ndi.sum(m, l, range(1, k + 1)))
    Image.fromarray((m * 255).astype(np.uint8)).save(f"{T}/mascaras/{n}.png")
    json.dump([int(v) for v in (x0, y0, x1, y1)], open(f"{T}/mascaras/{n}.json", "w"))
    print(n, m.shape, round(m.mean(), 3), flush=True)
