# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Carta de la Vénus (1842) · paso 2: la hoja gofrada, alumbrada por una ventana.

Calcula la luz que llega a cada punto de un papel mate con las islas levantadas, sin Blender:
  sol     un disco muy ancho (decenas de grados), sumado con muchos soles puntuales; cada uno arroja su
          sombra exacta sobre el relieve, y de la suma sale la penumbra;
  cielo   bóveda de estudio, más clara del lado de la ventana, con su oclusión, y el rebote pardo del propio
          papel en lo que queda tapado.
La sombra de cada dirección se obtiene girando el relieve y acumulando el horizonte por filas.
La escena equivale a la de carta-1953-relieve/luz-fisica (Art Galápagos), hecha en Blender.

Uso: python -I 02_luz.py manana|tarde [grupo ...]     (variables EXAG, ALT y DISCO para pruebas)
"""
import math, os, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from scipy import ndimage as ndi

D = os.environ["DATOS"]
L = {"manana": dict(az=315, alt=36, disco=26, exag=4.8), "tarde": dict(az=290, alt=27, disco=22, exag=4.4)}[sys.argv[1]]
for k, v in (("exag", "EXAG"), ("alt", "ALT"), ("disco", "DISCO")):
    L[k] = float(os.environ.get(v, L[k]))
MPP, F, ES, PED = 63.9, 2, 1.5, 26.0        # m por px de la carta; celdas por px; px de salida por px; pedestal (m)
G, EL0 = 0.8, math.radians(35)               # cuánto más clara es la bóveda hacia la ventana
PAPEL = np.array([.80, .68, .50], np.float32)
GRUPOS = {
    "oeste": ([2380, 5780, 4220, 8230], ["Albemarle", "Narborough"]),
    "centro": ([3800, 6330, 5300, 7700], ["James", "Jervis", "Duncan", "Indefatigable", "Seymour"]),
    "pinta": ([4050, 5000, 4400, 5370], ["Abingdon"]), "marchena": ([4450, 5400, 4900, 5840], ["Bindloe"]),
    "genovesa": ([5450, 5480, 5780, 5800], ["Tower"]), "san-cristobal": ([6000, 7200, 7000, 7900], ["Chatam"]),
    "santa-fe": ([5270, 7400, 5640, 7740], ["Barrington"]), "floreana": ([4530, 8230, 5050, 8750], ["Charles"]),
    "espanola": ([5770, 8370, 6280, 8790], ["Hood"]), "norte": ([1980, 3160, 2520, 3900], ["Culpepper", "Wenman"]),
}
A = np.load(f"{D}/alturas.npz")


def vec(az, el):                             # este, norte, arriba
    return np.array([math.sin(az)*math.cos(el), math.cos(az)*math.cos(el), math.sin(el)])


def visible(h, az, el):
    """1 donde el rayo hacia (az, el) sale libre, 0 en la sombra arrojada."""
    H, W = h.shape; n = int(math.hypot(H, W)) + 4
    ux, uy = -math.sin(az), math.cos(az)     # avance de la luz en la imagen (x a la derecha, y hacia abajo)
    R = np.array([[ux, uy], [-uy, ux]])      # filas: eje transversal (y, x) y eje de avance (y, x)
    # salida (i = transversal, j = avance) → entrada (y, x)
    M = np.array([[ux, uy], [-uy, ux]]); c = np.array([H, W]) / 2 - .5; c2 = np.array([n, n]) / 2 - .5
    g = ndi.affine_transform(h, M, c - M @ c2, output_shape=(n, n), order=1, mode="constant", cval=0)
    s = g + (np.arange(n, dtype=np.float32) * math.tan(el))[None]
    v = np.clip(1 - (np.maximum.accumulate(s, 1) - s - .12) / .5, 0, 1)
    Mi = M.T
    return ndi.affine_transform(v, Mi, c2 - Mi @ c, output_shape=(H, W), order=1, mode="nearest").astype(np.float32)


def grupo(g):
    (x0, y0, x1, y1), islas = GRUPOS[g]
    W, H = round((x1-x0)*ES), round((y1-y0)*ES); h = np.zeros((H, W), np.float32)
    px, py = x0 + (np.arange(W)+.5)/ES - .5, y0 + (np.arange(H)+.5)/ES - .5
    for k in islas:
        t, z, (ox, oy) = A["t_"+k], A["z_"+k], A["o_"+k]
        zz = (z + PED) * t / MPP * L["exag"] * ES
        Y, X = np.meshgrid((py-oy+.5)*F-.5, (px-ox+.5)*F-.5, indexing="ij")
        h = np.maximum(h, ndi.map_coordinates(zz, [Y, X], order=1, cval=0))
    gy, gx = np.gradient(h); nz = 1 / np.sqrt(1 + gx*gx + gy*gy); N = (-gx*nz, gy*nz, nz)      # este, norte, arriba
    az, el = math.radians(L["az"]), math.radians(L["alt"]); sx = vec(az, el)
    e1 = np.cross([0, 0, 1], sx); e1 /= np.linalg.norm(e1); e2 = np.cross(sx, e1); r = math.tan(math.radians(L["disco"]/2))
    dirs = []
    for i in range(56):                      # disco solar en espiral de Vogel, con el borde más tenue
        q = math.sqrt((i+.5)/56); a = i*2.39996; d = sx + r*q*(math.cos(a)*e1 + math.sin(a)*e2); d /= np.linalg.norm(d)
        dirs.append(("sol", d, (1 - .55*q*q)))
    vent = vec(az, EL0)
    for i in range(5):                       # bóveda, muestreo por coseno
        for j in range(20):
            s2 = (i+.5)/5; e = math.acos(math.sqrt(s2)); d = vec((j + (i % 2)/2)/20*2*math.pi, e); dirs.append(("cielo", d, max(0, 1 + G*float(d @ vent))))
    S = np.zeros((H, W), np.float32); C = np.zeros_like(S); O = np.zeros_like(S); ps = pc = 0.
    def uno(t):
        tipo, d, w = t; v = visible(h, math.atan2(d[0], d[1]), math.asin(d[2]))
        return tipo, d, w, v * np.clip(N[0]*d[0] + N[1]*d[1] + N[2]*d[2], 0, None).astype(np.float32)
    with ThreadPoolExecutor(int(os.environ.get("HILOS", 6))) as ex:
        for k in range(0, len(dirs), 6):
            for tipo, d, w, v in ex.map(uno, dirs[k:k+6]):
                if tipo == "sol": S += w*v; ps += w*d[2]
                else: C += w*v/d[2]; pc += w; O += v/d[2]/100
    S /= ps; C /= pc; O = np.clip(1 - O, 0, 1)
    cie = C[..., None] + (O * .55)[..., None] * PAPEL       # lo tapado ve papel alumbrado
    sol = S[..., None] + (O * .22)[..., None] * PAPEL
    np.savez_compressed(f"{D}/luz/{sys.argv[1]}_{g}.npz", sol=sol.astype(np.float16), cielo=cie.astype(np.float16), caja=[x0, y0, x1, y1], escala=ES)
    print("LISTO", g, sol.shape, round(float(S.min()), 2), round(float(S.max()), 2), flush=True)


if __name__ == "__main__":
    os.makedirs(f"{D}/luz", exist_ok=True)
    for g in sys.argv[2:] or GRUPOS: grupo(g)
