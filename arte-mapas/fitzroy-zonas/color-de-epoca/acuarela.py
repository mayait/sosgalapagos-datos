# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""FitzRoy por zonas · color de época: el papel y las aguadas.

Una aguada no es un relleno: es pigmento disuelto que se queda donde el agua lo deja. Cada mancha se describe
por su distancia al borde (mm, positiva por dentro) y se convierte en una densidad de pigmento con

  · el borde irregular y casi siempre más oscuro (el agua arrastra el pigmento hacia la orilla al secarse);
  · trozos de orilla perdida, donde el pincel húmedo la deshizo;
  · mareas lentas de densidad dentro de la mancha;
  · granulación: el pigmento se deposita en los valles del mismo grano de papel que se ve debajo.

La densidad se vuelve color por absorción (la transmisión del pigmento elevada a la densidad), así que dos
aguadas superpuestas se oscurecen como vidrio sobre vidrio y el papel siempre se ve a través.
"""
import numpy as np
from scipy import ndimage as ndi

PXMM = 300 / 25.4


def suave(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def lin(rgb):
    v = np.asarray(rgb, np.float32) / 255
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4).astype(np.float32)


class Ruido:
    """Ruido suave y continuo en toda la lámina: (tamaño de la mota en mm, semilla) → valores de media 0 y σ 1."""

    def __init__(self, ancho, alto):
        self.W, self.H, self.c = ancho, alto, {}

    def __call__(self, mm, semilla, j0, j1, i0, i1):
        paso = max(1.0, mm * PXMM / 5)
        if (mm, semilla) not in self.c:
            f = (int(self.H / paso) + 12, int(self.W / paso) + 12)
            n = ndi.gaussian_filter(np.random.default_rng(semilla).standard_normal(f).astype(np.float32), 2.0)
            self.c[mm, semilla] = n / n.std()
        n = self.c[mm, semilla]
        fj, fi = (np.arange(j0, j1) / paso + 4).astype(np.float32), (np.arange(i0, i1) / paso + 4).astype(np.float32)
        a, b, c, d = int(fj[0]) - 2, int(fj[-1]) + 4, int(fi[0]) - 2, int(fi[-1]) + 4
        # separable: primero filas, después columnas (mucho más rápido que map_coordinates en 2D)
        t = n[max(a, 0):b, max(c, 0):d]
        return _lin(_lin(t, fj - max(a, 0), 0), fi - max(c, 0), 1)


def _lin(t, x, eje):
    """Interpolación cúbica suave (Catmull-Rom) a lo largo de un eje."""
    k = np.floor(x).astype(int)
    f = x - k
    n = t.shape[eje]
    w = [-.5 * f ** 3 + f ** 2 - .5 * f, 1.5 * f ** 3 - 2.5 * f ** 2 + 1, -1.5 * f ** 3 + 2 * f ** 2 + .5 * f, .5 * f ** 3 - .5 * f ** 2]
    o = 0
    for q, p in enumerate(w):
        g = np.take(t, np.clip(k + q - 1, 0, n - 1), axis=eje)
        o = o + g * (p[:, None] if eje == 0 else p[None, :]).astype(np.float32)
    return o


def ampliar(campo, ys, xs):
    """Campo grueso leído en las coordenadas (ys, xs), vectores de fila y de columna."""
    a, b = max(0, int(ys.min()) - 3), min(campo.shape[0], int(ys.max()) + 5)
    if b - a < 2:
        a, b = (0, 4) if ys.max() < 2 else (campo.shape[0] - 4, campo.shape[0])
    return _lin(_lin(campo[a:b], np.clip(ys, 0, campo.shape[0] - 1) - a, 0), np.clip(xs, 0, campo.shape[1] - 1), 1)


def grano_de_papel(n=3072, semilla=1841, tela=0.0):
    """Altura del papel (media 0, σ 1) en una loseta periódica: fieltro, fibras y una ondulación ancha."""
    rng = np.random.default_rng(semilla)

    def g(s, sx=None):
        v = ndi.gaussian_filter(rng.standard_normal((n, n)).astype(np.float32), (s, sx or s), mode="wrap")
        return v / v.std()

    fino, medio, ancho = g(1.1), g(2.4), g(5.0)
    h = 0.30 * fino + 0.60 * medio + 0.50 * ancho + 0.20 * g(14)
    # Donde se posa el pigmento: los valles más finos del grano, con los hoyos más marcados que las crestas.
    poso = 0.62 * fino + 0.62 * medio + 0.26 * ancho
    poso = np.where(poso < 0, poso * 1.25, poso * 0.8)
    # Fibras: trazos cortos en direcciones al azar, hundidos o levantados.
    f = np.zeros((n, n), np.float32)
    m = 26000
    x, y, t = rng.random(m) * n, rng.random(m) * n, rng.random(m) * np.pi
    largo, curva, signo = rng.uniform(14, 60, m), rng.normal(0, 0.02, m), rng.choice([-1.0, 1.0], m)
    for k in range(60):
        v = k < largo
        f[(y[v]).astype(int) % n, (x[v]).astype(int) % n] += signo[v]
        x[v] += np.cos(t[v])
        y[v] += np.sin(t[v])
        t[v] += curva[v]
    f = ndi.gaussian_filter(f, 0.8, mode="wrap")
    h += 0.17 * f / f.std()
    if tela:
        # papel verjurado: los hilos de la forma, muy tenues
        yy, xx = np.mgrid[0:n, 0:n]
        p = n / round(n / (1.15 * PXMM))
        q = n / round(n / (25 * PXMM))
        h += tela * (np.sin(2 * np.pi * yy / p) + 1.6 * np.exp(-((xx % q - q / 2) / 2.5) ** 2)).astype(np.float32)
    h -= h.mean()
    h /= h.std()
    luz = np.roll(h, -1, 0) + np.roll(h, -1, 1) - np.roll(h, 1, 0) - np.roll(h, 1, 1)   # luz del noroeste
    poso -= poso.mean()
    return h.astype(np.float32), (luz / luz.std()).astype(np.float32), (poso / poso.std()).astype(np.float32)


class Pincel:
    """Las aguadas de una franja de la lámina: guarda la absorción acumulada de todas las capas."""

    def __init__(self, ruido, h, franja):
        self.r, self.h, self.f = ruido, h, franja
        self.absorcion = np.zeros(h.shape + (3,), np.float32)

    def n(self, mm, semilla):
        return self.r(mm, semilla, *self.f)

    def trazos(self, largo, ancho, semilla, angulo=-0.7):
        """Ruido estirado en una dirección: el rastro de un pincel casi seco (mm de largo y de ancho)."""
        j0, j1, i0, i1 = self.f
        yy, xx = np.mgrid[j0:j1, i0:i1].astype(np.float32)
        u, v = xx * np.cos(angulo) + yy * np.sin(angulo), yy * np.cos(angulo) - xx * np.sin(angulo)
        n = 1024
        if ("t", semilla) not in self.r.c:
            t = ndi.gaussian_filter(np.random.default_rng(semilla).standard_normal((n, n)).astype(np.float32), 1.6, mode="wrap")
            self.r.c["t", semilla] = t / t.std()
        co = [(v / (ancho * PXMM / 4)) % n, (u / (largo * PXMM / 4)) % n]
        return ndi.map_coordinates(self.r.c["t", semilla], co, order=1, mode="grid-wrap")

    def mancha(self, s, semilla, temblor=0.30, orilla=0.5, perdida=0.35, ancho_perdida=3.0, marea=0.22, grano=0.16):
        """Densidad de una aguada cuyo borde está en s = 0 (s en mm, positiva hacia dentro)."""
        s = s + temblor * (0.8 * self.n(3.2, semilla) + 0.35 * self.n(0.9, semilla + 1))
        # 0 = orilla seca y nítida; 1 = orilla deshecha con el pincel húmedo
        p = suave(self.n(16.0, semilla + 2), 1.2 - 2.4 * perdida, 1.9 - 2.4 * perdida)
        an = 0.10 + p * ancho_perdida
        m = suave(s, -0.5 * p * an, an)
        fr = np.clip(s, 0, None)
        viva = (1 - p) * (0.75 + 0.35 * self.n(7.0, semilla + 3))
        e = 1 + orilla * np.clip(viva, 0, 1.6) * np.exp(-fr / 0.28) + 0.30 * orilla * np.exp(-fr / 1.7) * (1 - p)
        t = 1 + marea * (0.85 * self.n(48.0, semilla + 4) + 0.38 * self.n(13.0, semilla + 5) + 0.16 * self.n(2.4, semilla + 6))
        return m * e * np.clip(t, 0.25, 2.0) * np.clip(1 - grano * self.h, 0.35, 1.8)

    def dar(self, densidad, pigmento):
        """Suma una capa: `pigmento` es el color sRGB que deja sobre papel blanco a densidad 1."""
        k = -np.log(np.maximum(lin(pigmento), 1e-3))
        self.absorcion += densidad[..., None] * k

    def transmision(self):
        return np.exp(-self.absorcion)
