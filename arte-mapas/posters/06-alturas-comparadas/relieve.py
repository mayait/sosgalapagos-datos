# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: ver LICENSE y NOTICE en la raíz del repositorio.
"""Del Copernicus GLO-30 a la vista en alzado de cada cumbre.

Cada volcán se mira en horizontal desde un rumbo dado (proyección paralela). Para cada punto del alzado se
guarda a qué profundidad está el terreno que se ve: de ahí salen la silueta, las crestas interiores y la luz.
"""
import math
import os
from pathlib import Path

import numpy as np
import rasterio
from numba import njit, prange
from scipy import ndimage as ndi
from skimage.segmentation import watershed

DEM = Path(os.environ.get('DEM_GLO30', Path(os.environ.get('GEODATOS_DESCARGAS', 'geodatos/descargas')) / 'dem'))
CACHE = Path(os.environ.get('CACHE_06', '/tmp/p06/cache'))
SESGO = 2.5  # m: el Copernicus queda 2 a 3 m por debajo de las cotas del IGM
MLAT = 110574.0
MLON = 111320.0

# clave: nombre, isla, lat, lon de la cumbre (medidas en el DEM), rumbo hacia el que mira el observador
CUMBRES = {
    'wolf': ('Volcán Wolf', 'Isabela', .0425, -91.3350, 180),
    'azul': ('Cerro Azul', 'Isabela', -.9286, -91.4097, 50),
    'fernandina': ('La Cumbre', 'Fernandina', -.3531, -91.5256, 90),
    'darwin': ('Volcán Darwin', 'Isabela', -.1733, -91.2736, 90),
    'alcedo': ('Volcán Alcedo', 'Isabela', -.3950, -91.1083, 270),
    'negra': ('Sierra Negra', 'Isabela', -.7817, -91.1358, 0),
    'santiago': ('Isla Santiago', '', -.2122, -90.7833, 90),
    'ecuador': ('Volcán Ecuador', 'Isabela', -.0119, -91.5508, 90),
    'crocker': ('Cerro Crocker', 'Santa Cruz', -.6425, -90.3258, 0),
    'joaquin': ('Cerro San Joaquín', 'San Cristóbal', -.8969, -89.5150, 0),
    'pinta': ('Isla Pinta', '', .5842, -90.7533, 90),
    'pajas': ('Cerro Pajas', 'Floreana', -1.2936, -90.4575, 180),
    'pinzon': ('Isla Pinzón', '', -.6103, -90.6664, 0),
    'rabida': ('Isla Rábida', '', -.4133, -90.7081, 0),
    'marchena': ('Isla Marchena', '', .3506, -90.4631, 0),
    'santafe': ('Isla Santa Fe', '', -.8161, -90.0836, 0),
    'espanola': ('Isla Española', '', -1.3806, -89.6947, 0),
    'hermanosur': ('Cuatro Hermanos, el del sur', '', -.8614, -90.7769, 0),
    'hermanomed': ('Cuatro Hermanos, el del centro', '', -.8483, -90.8000, 0),
    'daphne': ('Daphne Mayor', '', -.4239, -90.3722, 0),
    'bartolome': ('Isla Bartolomé', '', -.2836, -90.5508, 0),
    'eden': ('Islote Edén', '', -.5594, -90.5372, 0),
    'cowley': ('Islote Cowley', '', -.3844, -90.9617, 0),
    'genovesa': ('Isla Genovesa', '', .3319, -89.9589, 0),
    'baltra': ('Isla Baltra', '', -.4608, -90.2514, 90),
    'gardner': ('Islote Gardner', 'junto a Española', -1.3428, -89.6431, 0),
    'chino': ('Sombrero Chino', '', -.3697, -90.5828, 0),
    'seymour': ('Seymour Norte', '', -.3947, -90.2803, 0),
    'plaza': ('Plaza Sur', '', -.5833, -90.1658, 0),
}
# altura que se rotula y a la que se lleva el perfil, en metros, y de dónde sale (criterio y demás cifras, en el LEEME):
# GVP = Smithsonian, Global Volcanism Program; FCD = Fundación Charles Darwin, 1994; JR = Johnson y Raven, 1973;
# None = sin cifra publicada fiable: la del DEM más SESGO, a la decena, y se rotula con «≈»
ALTURAS = {
    'wolf': (1707, 'FCD'), 'azul': (1640, 'GVP'), 'fernandina': (1476, 'GVP'), 'darwin': (1330, 'GVP'),
    'alcedo': (1130, 'GVP'), 'negra': (1124, 'GVP'), 'santiago': (920, 'GVP'), 'crocker': (864, 'GVP'),
    'ecuador': (790, 'GVP'), 'joaquin': (730, 'FCD'), 'pajas': (640, 'GVP'), 'pinta': (635, 'FCD'),
    'pinzon': (458, 'GVP'), 'marchena': (343, 'GVP'), 'rabida': (340, 'FCD'), 'santafe': (255, 'FCD'),
    'espanola': (220, 'FCD'), 'hermanosur': (180, None), 'hermanomed': (150, None), 'daphne': (120, 'FCD'),
    'bartolome': (114, 'FCD'), 'baltra': (100, 'FCD'), 'cowley': (80, None), 'genovesa': (76, 'FCD'),
    'eden': (71, 'JR'), 'gardner': (49, 'JR'), 'chino': (40, None), 'seymour': (30, 'FCD'), 'plaza': (25, 'FCD'),
}
ISABELA = ('wolf', 'azul', 'darwin', 'alcedo', 'negra', 'ecuador')


def mosaico():
    """Teselas unidas en una malla de 1″ (las del sur de 1° traen el mismo ancho)."""
    f = CACHE / 'mosaico.npy'
    if f.exists():
        return np.load(f, mmap_mode='r')
    CACHE.mkdir(parents=True, exist_ok=True)
    m = np.zeros((3 * 3600, 3 * 3600), 'f4')  # 1°N a 2°S, 92°O a 89°O
    for t in sorted(DEM.glob('Copernicus_DSM_COG_10_*_DEM.tif')):
        p = t.name.split('_')
        la = int(p[4][1:]) * (1 if p[4][0] == 'N' else -1)
        lo = -int(p[6][1:])
        with rasterio.open(t) as d:
            a = d.read(1)
            assert a.shape == (3600, 3600), (t.name, a.shape)
        m[(0 - la) * 3600:(1 - la) * 3600, (lo + 92) * 3600:(lo + 93) * 3600] = a
    np.save(f, m)
    return np.load(f, mmap_mode='r')


def fila_col(la, lo):
    return (1 - la) * 3600, (lo + 92) * 3600


def recorte(clave):
    """Ventana del DEM con solo la isla (o, en Isabela, solo el volcán) de la cumbre; lo demás, mar."""
    f = CACHE / f'rec-{clave}.npz'
    if f.exists():
        z = np.load(f)
        return z['h'], z['o']
    m = mosaico()
    if clave in ISABELA:
        i0, j0, i1, j1 = 3000, 600, 7700, 4400
        h = np.array(m[i0:i1, j0:j1])
        tierra = ndi.binary_opening(h > .5, iterations=1)
        lab, _ = ndi.label(tierra)
        g = ndi.gaussian_filter(h, 12)
        marc = np.zeros(h.shape, 'i4')
        for k, c in enumerate(ISABELA, 1):
            a, b = fila_col(*CUMBRES[c][2:4])
            a, b = int(a) - i0, int(b) - j0
            marc[a - 3:a + 4, b - 3:b + 4] = k
        isla = lab == lab[int(fila_col(*CUMBRES['wolf'][2:4])[0]) - i0, int(fila_col(*CUMBRES['wolf'][2:4])[1]) - j0]
        seg = watershed(-g, marc, mask=isla)
        for k, c in enumerate(ISABELA, 1):
            s = ndi.find_objects((seg == k).astype('u1'))[0]
            q = tuple(slice(max(0, x.start - 20), x.stop + 20) for x in s)
            np.savez_compressed(CACHE / f'rec-{c}.npz', h=np.where(seg[q] == k, h[q], 0),
                                o=np.array([q[0].start + i0, q[1].start + j0]))
        z = np.load(f)
        return z['h'], z['o']
    a, b = (int(x) for x in fila_col(*CUMBRES[clave][2:4]))
    R = 1300
    i0, j0 = max(0, a - R), max(0, b - R)
    h = np.array(m[i0:a + R, j0:b + R])
    lab, _ = ndi.label(h > .7, np.ones((3, 3)))
    k = lab[a - i0 - 2:a - i0 + 3, b - j0 - 2:b - j0 + 3].max()
    s = ndi.find_objects((lab == k).astype('u1'))[0]
    q = tuple(slice(max(0, x.start - 8), x.stop + 8) for x in s)
    h, o = np.where(lab[q] == k, h[q], 0), np.array([q[0].start + i0, q[1].start + j0])
    np.savez_compressed(f, h=h, o=o)
    return h, o


@njit(parallel=True, cache=True)
def _alzar(H, dz, nz):
    """H[u, v] con v creciente alejándose. Devuelve la profundidad (en pasos de v) visible en cada (z, u)."""
    nu, nv = H.shape
    D = np.full((nz, nu), np.nan, np.float32)
    for u in prange(nu):
        M = 0.0
        ant = 0.0
        k = 0
        for v in range(nv):
            h = H[u, v]
            if h > M:
                while k < nz and k * dz <= h:
                    z = k * dz
                    t = (z - ant) / (h - ant) if h > ant and z > ant else 0.0
                    D[k, u] = v - 1 + t
                    k += 1
                M = h
            ant = h
    return D


def girar(clave, rumbo, paso, suave, corte=None):
    """Terreno remuestreado en ejes del observador: H[u, v], u a la derecha y v hacia el fondo (metros)."""
    h, o = recorte(clave)
    la = 1 - (o[0] + h.shape[0] / 2) / 3600
    mx, my = MLON * math.cos(math.radians(la)) / 3600, MLAT / 3600
    if suave:
        h = ndi.gaussian_filter(h, suave / 30.0) * np.clip(ndi.gaussian_filter((h > 0).astype('f4'), .6) * 1.6, 0, 1)
    ii, jj = np.nonzero(h > .5)
    r = math.radians(rumbo)
    s, c = math.sin(r), math.cos(r)  # dirección de la mirada: (este, norte) = (s, c)
    e, n = jj * mx, -ii * my
    U, V = e * c - n * s, e * s + n * c
    m = 3 * 30
    a, b = fila_col(*CUMBRES[clave][2:4])
    pu = (b - o[1]) * mx * c + (a - o[0]) * my * s
    ua, ub = U.min() - m, U.max() + m
    if corte:
        ua, ub = max(ua, pu + corte[0]), min(ub, pu + corte[1])
    u = np.arange(ua, ub, paso, 'f4')
    pv = max(paso, min(20.0, 2 * paso))
    v = np.arange(V.min() - m, V.max() + m, pv, 'f4')
    uu, vv = np.meshgrid(u, v, indexing='ij')
    E, N = uu * c + vv * s, -uu * s + vv * c
    H = ndi.map_coordinates(h, [-N / my, E / mx], order=3 if h.size < 4e5 else 1, mode='constant').astype('f4')
    np.maximum(H, 0, out=H)
    return H, float(pu - u[0]), pv


def vista(clave, rumbo, paso, dz, suave, corte=None, suave_luz=None):
    """Alzado: profundidad D[z, u] en m, pendientes visibles (gu, gv) y silueta, llevada en vertical a la altura del rótulo."""
    crudo, alto = float(recorte(clave)[0].max()), float(ALTURAS[clave][0])
    H, pu, pv = girar(clave, rumbo, paso, suave, corte)
    H *= alto / H.max()
    nz = int(alto / dz) + 2
    D = _alzar(H, dz, nz)
    sil = H.max(1)
    if suave_luz:
        H = ndi.gaussian_filter(H, (suave_luz / paso, suave_luz / pv))
    zz, uu = np.nonzero(~np.isnan(D))
    co = np.array([uu, np.clip(D[zz, uu], 0, H.shape[1] - 1)], 'f4')
    sal = []
    for eje, p in ((0, paso), (1, pv)):
        G = np.full(D.shape, np.nan, 'f4')
        G[zz, uu] = ndi.map_coordinates(np.gradient(H, p, axis=eje), co, order=1, mode='nearest')
        sal.append(G)
    return dict(D=D * pv, gu=sal[0], gv=sal[1], sil=sil, pu=pu, paso=paso, dz=dz, alto=alto, medido=crudo)
