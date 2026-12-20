# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0: ver LICENSE y NOTICE en la raíz del repositorio.
"""Papel y lavado de acuarela: cada color se aparta un poco del contorno, se carga en el borde y granula."""
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from grabado import PX


def ruido(forma, escala, rng):
    """Ruido suave de media 0 y desviación 1 (escala en píxeles)."""
    a = rng.normal(size=(int(forma[0] / escala) + 5, int(forma[1] / escala) + 5)).astype('f4')
    r = ndi.zoom(a, (forma[0] / (a.shape[0] - 4), forma[1] / (a.shape[1] - 4)), order=3)[:forma[0], :forma[1]]
    return r / r.std()


def _capa(R, rng, carga, mancha, T=None, desvio=True):
    """Densidad del pigmento dentro de una región (misma malla que el dibujo, fila 0 abajo)."""
    ii, jj = np.nonzero(R)
    m = 14
    i0, i1, j0, j1 = max(0, ii.min() - m), min(R.shape[0], ii.max() + m), max(0, jj.min() - m), min(R.shape[1], jj.max() + m)
    r = np.pad(R[i0:i1, j0:j1], 1)
    d = (ndi.distance_transform_edt(r) - ndi.distance_transform_edt(~r))[1:-1, 1:-1].astype('f4') * PX
    f = d.shape
    # casi siempre llega a la tinta; a ratos se queda corto o se pasa un poco
    borde = .16 + .42 * ruido(f, 17 / PX, rng) + .10 * ruido(f, 3.5 / PX, rng)
    d = d - np.clip(borde, -.5, min(1.5, .3 * d.max()))  # en un islote estrecho no se come el color
    if desvio:
        d = ndi.shift(d, rng.uniform(-1.8, 1.8, 2), order=1, mode='nearest')
    a = np.clip(d / .30 + .5, 0, 1)
    agua = 1 + mancha * (.10 * ruido(f, 38 / PX, rng) + .065 * ruido(f, 9 / PX, rng)) + .05 * ruido(f, 1.1 / PX, rng)
    a = a * carga * np.clip(agua, .45, 1.6) * (1 + .34 * np.exp(-np.maximum(d, 0) / .5))
    if T is not None:  # segunda mano en la ladera de la sombra
        a = a * (.74 + .62 * T[i0:i1, j0:j1])
    return (slice(i0, i1), slice(j0, j1)), a


def pintar(cfg, regiones, rng, ppp, papel):
    """Imagen RGB de la página entera a ppp, con el papel y los lavados."""
    W, H = cfg['W'], cfg['H']
    nx, ny = int(round(W / PX)), int(round(H / PX))
    pap = np.array(papel, 'f4') / 255
    im = np.broadcast_to(pap, (ny, nx, 3)).copy()  # fila 0 abajo
    if cfg.get('papel_vivo', True):
        t = (.0045 * ruido((ny, nx), 160, rng) + .0025 * ruido((ny, nx), 14, rng))[..., None]
        im *= 1 + t * np.array([.8, 1, 1.5], 'f4')
    if cfg.get('plancha'):  # huella de la plancha en el papel húmedo
        a, b, c, d = cfg['plancha']
        X = (np.arange(nx) + .5) * PX
        Y = ((np.arange(ny) + .5) * PX)[:, None]
        q = 4.0
        dx, dy = np.maximum(np.maximum(a + q - X, X - c + q), 0), np.maximum(np.maximum(b + q - Y, Y - d + q), 0)
        dist = np.where((dx > 0) & (dy > 0), np.hypot(dx, dy) - q, np.maximum(np.maximum(a - X, X - c), np.maximum(b - Y, Y - d)))
        som = -.020 / (1 + np.exp(np.clip(dist / .12, -50, 50)))  # dentro, una veladura mínima de tinta
        lado = np.where(np.abs(X - (a + c) / 2) - (c - a) / 2 > np.abs(Y - (b + d) / 2) - (d - b) / 2,
                        np.sign((a + c) / 2 - X), np.sign(Y - (b + d) / 2))
        som += (-.085 * lado - .02) * np.exp(-(dist / .42) ** 2)
        im *= (1 + som)[..., None].astype('f4')
    ox, oy = int(round(cfg['x0'] / PX)), int(round(cfg['y0'] / PX))

    def mezcla(sl, a, col):
        c = np.array(col, 'f4') / 255 / pap
        z = im[sl]
        z *= 1 - a[..., None] * (1 - c)
    if cfg['color']:
        for R, col, lej, T in regiones:
            if not R.any():
                continue
            (si, sj), a = _capa(R, rng, cfg['carga'] * (1 - .18 * lej), 1.0, T)
            h = np.linspace(0, 1, a.shape[0], dtype='f4')[:, None]
            a *= .84 + .24 * h  # más aguado hacia el pie
            mezcla((slice(si.start + oy, si.stop + oy), slice(sj.start + ox, sj.stop + ox)), np.clip(a, 0, 1.12), col)
        for (x0, y0, x1, y1), col, q in cfg['bandas']:
            R = np.zeros((int((y1 - y0) / PX) + 30, int((x1 - x0) / PX) + 30), bool)
            R[15:-15, 15:-15] = True
            (si, sj), a = _capa(R, rng, q, .8)
            i, j = int(y0 / PX) - 15, int(x0 / PX) - 15
            mezcla((slice(i + si.start, i + si.stop), slice(j + sj.start, j + sj.stop)), a, col)
    np.clip(im, 0, 1, out=im)
    b = (im[::-1] * 255)
    tw, th = round(W / 25.4 * ppp), round(H / 25.4 * ppp)
    sal = Image.new('RGB', (tw, th))
    peque = Image.fromarray(np.round(b).astype('u1'))
    del im, b
    k = ny / th
    q = max(1.0, ppp / 425)  # el grano mide lo mismo en el papel a cualquier resolución
    for y in range(0, th, 1024):  # por franjas, con el grano a resolución final
        alto = min(1024, th - y)
        f = np.asarray(peque.resize((tw, alto), Image.BICUBIC, box=(0, y * k, nx, min(ny, (y + alto) * k))), 'f4')
        g = ndi.gaussian_filter(rng.normal(size=(alto, tw)).astype('f4'), .8 * q) * q * cfg.get('grano', 2.6)
        osc = 1 + (245 - f.min(2)) / 60  # el pigmento granula más que el papel
        sal.paste(Image.fromarray(np.clip(f + (g * osc)[..., None], 0, 255).astype('u1')), (0, y))
    return sal
