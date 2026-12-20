# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Hoja antigua con relieve · paso 1 (carta de FitzRoy): encajar el relieve moderno en el dibujo de 1836.

La piel es la carta 1375 del Almirantazgo, «Galapagos Islands», levantada por FitzRoy y los
oficiales del Beagle en 1836 (edición de 1841; dominio público, ver LEEME.md). La carta NO se
deforma: es el relieve Copernicus GLO-30 el que se estira para caber en la costa que dibujó
FitzRoy, que está corrida y deformada respecto a la real.

  1. Retícula: meridianos 91° y 90° O y paralelos 0° y 1° S → afín aproximada.
  2. Tierra de la carta: las islas van achuradas, así que tierra = donde hay mucha tinta fina
     junta (más los claros encerrados, como la cumbre «sin explorar» de Indefatigable).
  3. Ajuste local, isla por isla: primero una traslación (correlación de máscaras) y después una
     deformación suave (placa delgada) que lleva la costa de la carta a la costa moderna y al
     revés, en varias pasadas. Los islotes solo se trasladan.
  4. Alturas: cada píxel de tierra de la carta toma la cota Copernicus del punto que le toca.

Salidas en geodatos/descargas/hoja-antigua/1841/: alturas.npz, ajuste.json y control_ajuste.jpg
(la costa moderna encajada, en rojo, sobre la carta).

Uso:  geodatos/.venv/bin/python -I arte-mapas/hoja-antigua-relieve/01_ajuste_1841.py
"""
import glob
import json
import os
import sys

import numpy as np
import rasterio
from PIL import Image
from rasterio.merge import merge
from scipy import ndimage as ndi
from scipy.interpolate import RBFInterpolator

Image.MAX_IMAGE_PIXELS = None
RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
W = os.path.join(RAIZ, "geodatos", "descargas", "hoja-antigua")
D = os.path.join(W, "1841")
ESCANEO = os.environ.get("HOJA_ESCANEO", os.path.join(W, "escaneo", "carta1375_1841_rmg.tiff"))
DEMS = [os.environ.get("DEM_DIR", os.path.join(RAIZ, "geodatos", "descargas", "dem")), os.path.join(W, "dem")]
# Zona de la carta general donde se buscan islas (fuera quedan el título y los planos de fondeaderos).
EXCLUIR = [(3300, 250, 5793, 4750), (0, 6725, 4350, 7828), (0, 0, 1100, 1560), (1500, 250, 3000, 1500),
           (0, 0, 250, 7828), (5548, 0, 5793, 7828),    # el marco, que toca a Narborough y a Chatham
           (3050, 4500, 3175, 4540)]                    # el rótulo «Daphne I.s», escrito justo donde está la Daphne real


def merc(lat):
    return np.degrees(np.log(np.tan(np.pi / 4 + np.radians(lat) / 2)))


def inv_merc(y):
    return np.degrees(2 * np.arctan(np.exp(np.radians(y))) - np.pi / 2)


def linea(gris, eje, pos, a, b, w=70):
    """Centro de una línea fina de la retícula cerca de `pos`, entre a y b en el otro eje."""
    cs = []
    for t in range(a, b, 300):
        seg = 255 - (gris[t:t + 300, pos - w:pos + w] if eje == "v" else gris[pos - w:pos + w, t:t + 300])
        perfil = np.median(seg, 0 if eje == "v" else 1)
        perfil = perfil - np.median(perfil)
        i = int(perfil.argmax())
        if perfil[i] > 25:
            j = np.arange(max(i - 3, 0), min(i + 4, len(perfil)))
            cs.append((t + 150, pos - w + (perfil[j] * j).sum() / perfil[j].sum()))
    cs = np.array(cs)
    cs = cs[np.abs(cs[:, 1] - np.median(cs[:, 1])) < 12]
    return np.polyfit(cs[:, 0], cs[:, 1], 1)


def borde(m):
    return m & ~ndi.binary_erosion(m)


def main():
    os.makedirs(D, exist_ok=True)
    rgb = np.asarray(Image.open(ESCANEO).convert("RGB"))
    gris = rgb.mean(2).astype(np.float32)
    H, Wd = gris.shape

    # --- 1. retícula ---
    mer = {-91: linea(gris, "v", 1898, 1700, 6200), -90: linea(gris, "v", 4110, 1700, 6200)}
    par = {0: linea(gris, "h", 3620, 300, 4500), -1: linea(gris, "h", 5862, 300, 5400)}
    src, dst = [], []
    for lon, (a, b) in mer.items():
        for lat, (c, d) in par.items():
            y = (c * b + d) / (1 - a * c)
            src.append((lon, merc(lat), 1.0))
            dst.append((a * y + b, y))
    A, *_ = np.linalg.lstsq(np.array(src), np.array(dst), rcond=None)
    M = np.vstack([A.T, [0, 0, 1]])
    Minv = np.linalg.inv(M)
    mpp = 111320.0 / abs(A[0, 0])
    print(f"retícula: {abs(A[0, 0]):.1f} px por grado de longitud, {abs(A[1, 1]):.1f} por grado de latitud; {mpp:.1f} m/px")

    rutas = sorted(p for d in DEMS for p in glob.glob(os.path.join(d, "Copernicus_DSM_COG_10_*_DEM.tif")))
    if not rutas:
        sys.exit("Faltan las teselas Copernicus GLO-30 (geodatos/descargas/dem). Ver LEEME.md.")
    mos, tr = merge([rasterio.open(p) for p in rutas], nodata=0)
    dem = np.nan_to_num(mos[0].astype(np.float32))
    dem[dem < 0] = 0

    def muestrea(xs, ys, orden=1):
        """Cota Copernicus en las coordenadas (xs, ys) de la retícula de la carta."""
        lon = Minv[0, 0] * xs + Minv[0, 1] * ys + Minv[0, 2]
        lat = inv_merc(Minv[1, 0] * xs + Minv[1, 1] * ys + Minv[1, 2])
        return ndi.map_coordinates(dem, [(lat - tr.f) / tr.e - 0.5, (lon - tr.c) / tr.a - 0.5], order=orden,
                                   mode="constant", cval=0)

    yy, xx = np.mgrid[0:H, 0:Wd].astype(np.float32)
    moderno = np.empty((H, Wd), np.float32)
    for i in range(0, H, 1024):
        moderno[i:i + 1024] = muestrea(xx[i:i + 1024], yy[i:i + 1024])
    m_mod = moderno > 0.5
    del moderno

    # --- 2. tierra de la carta: densidad de achurado ---
    tinta = ndi.gaussian_filter((gris < 150).astype(np.float32), 5)
    carta = tinta > 0.16
    carta = ndi.binary_closing(carta, iterations=5)
    carta = ndi.binary_fill_holes(carta)
    carta = ndi.binary_opening(carta, iterations=4)
    # Los rótulos pegados a la costa también son «tinta junta». Se separan inundando el mar: el papel claro
    # conectado con mar abierto rodea cada letra, pero no cruza la línea de costa. Lo que queda de un rótulo
    # son trazos finos, que una apertura borra. El interior de cada isla (a más de 12 px de su orilla) se
    # protege, por si la línea de costa tiene algún hueco por donde se cuele el mar.
    barrera = ndi.binary_closing(gris < 165, structure=np.ones((3, 3), bool))
    et_p, _ = ndi.label(~barrera)
    # El mar abierto no es una sola pieza: los paralelos, los meridianos y las líneas de rumbo lo parten en
    # recuadros. Vale como mar todo papel de más de 250 km² (las calderas en blanco son mucho menores).
    n_p = np.bincount(et_p.ravel())
    # … y que esté casi todo fuera de la tierra: las llanuras que FitzRoy dejó sin achurar (el norte de la
    # Albemarle del sur, el istmo de Perry) también son papel en blanco, pero quedan dentro de la costa.
    grande = (n_p > 100000) & (np.bincount(et_p[carta].ravel(), minlength=len(n_p)) < 0.5 * n_p)
    grande[0] = False
    mar = grande[et_p]
    del et_p
    # Un rótulo o una fila de sondas pegados a la costa son un borrón sin fondo: todo él queda a pocos píxeles
    # del papel del mar, que se cuela entre las letras. La tierra de verdad tiene un núcleo lejos de ese papel.
    # Solo se conserva lo que está junto a un núcleo; lo suelto y pequeño (islotes, sondas aisladas) sigue
    # adelante y lo decide el casado de islotes.
    nucleo = carta & (ndi.distance_transform_edt(~mar) >= 8)
    et0, n0 = ndi.label(carta)
    con_nucleo = np.zeros(n0 + 1, bool)
    con_nucleo[np.unique(et0[nucleo])] = True
    suelto = ~con_nucleo & (np.bincount(et0.ravel(), minlength=n0 + 1) < 1200)
    suelto[0] = False
    carta = (carta & (ndi.distance_transform_edt(~nucleo) <= 11)) | suelto[et0]
    del et0, nucleo
    interior = ndi.distance_transform_edt(carta) > 12
    carta &= ~(ndi.binary_dilation(mar, iterations=1) & ~interior)
    carta = ndi.binary_opening(carta, structure=ndi.generate_binary_structure(2, 2), iterations=3)
    carta = ndi.binary_fill_holes(ndi.binary_closing(carta, iterations=2))
    for xa, ya, xb, yb in EXCLUIR:
        carta[ya:yb, xa:xb] = False
    et, n = ndi.label(carta)
    areas = ndi.sum(carta, et, np.arange(n + 1))
    # Vale como isla lo que tiene tierra moderna cerca (los rótulos grandes también son «tinta junta»).
    cerca = ndi.distance_transform_edt(~m_mod) < 160
    toca = np.zeros(n + 1, bool)
    toca[np.unique(et[cerca])] = True
    vale = toca & (areas > 60)
    vale[0] = False
    carta = vale[et]
    et, n = ndi.label(carta)
    et_mod, n_mod = ndi.label(m_mod)
    a_mod = ndi.sum(m_mod, et_mod, np.arange(n_mod + 1))
    print(f"islas en la carta: {n}")

    # --- 3. ajuste por isla ---
    # campo[0], campo[1]: para cada píxel de la carta, a qué (x, y) de la retícula hay que ir a leer la cota.
    cx = xx.copy()
    cy = yy.copy()
    informe = []
    orden = np.argsort(-ndi.sum(carta, et, np.arange(1, n + 1))) + 1
    objs = ndi.find_objects(et)
    grandes = []                                             # (x, y, dx, dy) de las islas grandes ya casadas
    for k in orden:
        sl = objs[k - 1]
        mg = 260
        ya, yb = max(sl[0].start - mg, 0), min(sl[0].stop + mg, H)
        xa, xb = max(sl[1].start - mg, 0), min(sl[1].stop + mg, Wd)
        c = et[ya:yb, xa:xb] == k
        a_c = float(c.sum())
        # traslación: correlación con la tierra moderna de la ventana
        mo = m_mod[ya:yb, xa:xb]
        chica = a_c < 12000                                  # < 30 km²
        if chica:
            # Un islote solo puede casar con un islote: si se le deja casar con la tierra de una isla grande,
            # las sondas y los rótulos pegados a la costa «casan» con ella y se levantan.
            mo = mo & (a_mod[et_mod[ya:yb, xa:xb]] < max(4 * a_c, 400))
        f = np.fft.fftshift(np.fft.irfft2(np.fft.rfft2(mo.astype(np.float32)) * np.conj(np.fft.rfft2(c.astype(np.float32))),
                                          s=c.shape))
        qy, qx = c.shape[0] // 2, c.shape[1] // 2
        b = min(mg - 20, qy - 1, qx - 1)
        v = f[qy - b:qy + b + 1, qx - b:qx + b + 1]
        if chica and grandes:
            # Islote: solo vale si casa cerca de donde lo pone la traslación de su isla grande más próxima.
            # Así no se levantan los rótulos ni las sondas, que también son «tinta junta».
            g = np.array(grandes)
            gx_, gy_, gdx, gdy = g[np.hypot(g[:, 0] - (xa + qx), g[:, 1] - (ya + qy)).argmin()]
            lim = np.ones_like(v, bool)
            j0, i0 = int(np.clip(gdy + b, 45, 2 * b - 45)), int(np.clip(gdx + b, 45, 2 * b - 45))
            lim[j0 - 45:j0 + 46, i0 - 45:i0 + 46] = False
            v = np.where(lim, 0, v)
        j, i = np.unravel_index(v.argmax(), v.shape)
        dy, dx = j - b, i - b
        solape = float(v.max()) / a_c
        if solape < (0.75 if chica else 0.35):
            informe.append({"x": int((sl[1].start + sl[1].stop) / 2), "y": int((sl[0].start + sl[0].stop) / 2),
                            "km2": round(a_c * mpp * mpp / 1e6, 1), "casa": False})
            carta[sl][et[sl] == k] = False                   # no es una isla (rótulo, rosa de rumbos…)
            continue
        # islas modernas que le tocan a esta isla de la carta
        c_des = ndi.shift(c.astype(np.float32), (dy, dx), order=0) > 0.5
        etm = et_mod[ya:yb, xa:xb]
        ids, cuenta = np.unique(etm[c_des & (etm > 0)], return_counts=True)
        ids = [i_ for i_, n_ in zip(ids, cuenta) if n_ > 0.25 * a_mod[i_] or n_ > 0.25 * a_c]
        mo_k = np.isin(etm, ids)
        pc = np.argwhere(borde(c)).astype(np.float32)        # (fila, col) en la ventana
        pm = np.argwhere(borde(mo_k)).astype(np.float32)
        metodo = "traslación"
        res = None
        if a_c > 1500 and len(pm) > 40:
            pc = pc[:: max(1, len(pc) // 500)]
            pm = pm[:: max(1, len(pm) // 500)]
            _, idx_m = ndi.distance_transform_edt(~borde(mo_k), return_indices=True)
            dst_c = pc + (dy, dx)                            # a dónde va cada punto de la costa de la carta
            for suav in (3000.0, 800.0, 200.0, 60.0, 20.0):
                # carta → moderna: el punto de costa moderna más cercano a donde cae ahora
                q = np.clip(np.rint(dst_c), 0, np.array(c.shape) - 1).astype(int)
                obj_c = np.stack([idx_m[0][q[:, 0], q[:, 1]], idx_m[1][q[:, 0], q[:, 1]]], 1).astype(np.float32)
                # moderna → carta: para cada punto de costa moderna, el punto de la carta que cae más cerca
                d2 = ((pm[:, None, :] - dst_c[None, :, :]) ** 2).sum(-1)
                cual = d2.argmin(1)
                src_p = np.vstack([pc, pc[cual]])
                dst_p = np.vstack([obj_c, pm])
                tps = RBFInterpolator(src_p, dst_p - src_p, kernel="thin_plate_spline", smoothing=suav)
                dst_c = pc + tps(pc)
            res = float(np.sqrt(((dst_c - obj_c) ** 2).sum(1)).mean())
            # campo en una rejilla gruesa de la ventana de la isla, ampliado después
            gy = np.arange(sl[0].start - ya - 24, sl[0].stop - ya + 25, 8, dtype=np.float32)
            gx = np.arange(sl[1].start - xa - 24, sl[1].stop - xa + 25, 8, dtype=np.float32)
            GY, GX = np.meshgrid(gy, gx, indexing="ij")
            desp = tps(np.stack([GY.ravel(), GX.ravel()], 1)).reshape(len(gy), len(gx), 2)
            metodo = "placa delgada"
        # píxeles a los que se aplica: los de esta isla y su orilla
        zona = ndi.binary_dilation(c, iterations=10)
        fi, co = np.nonzero(zona)
        if metodo == "placa delgada":
            u = (fi - gy[0]) / 8.0
            v_ = (co - gx[0]) / 8.0
            ddy = ndi.map_coordinates(desp[..., 0], [u, v_], order=1, mode="nearest")
            ddx = ndi.map_coordinates(desp[..., 1], [u, v_], order=1, mode="nearest")
        else:
            ddy, ddx = float(dy), float(dx)
        cy[fi + ya, co + xa] = fi + ya + ddy
        cx[fi + ya, co + xa] = co + xa + ddx
        if not chica:
            grandes.append((xa + qx, ya + qy, dx, dy))
        informe.append({"x": int((sl[1].start + sl[1].stop) / 2), "y": int((sl[0].start + sl[0].stop) / 2),
                        "km2": round(a_c * mpp * mpp / 1e6, 1), "casa": True, "metodo": metodo,
                        "corrida_km": round(float(np.hypot(dx, dy)) * mpp / 1000, 1), "solape_traslacion": round(solape, 2),
                        "residuo_costa_km": None if res is None else round(res * mpp / 1000, 2)})
    for d in sorted(informe, key=lambda d: -d["km2"])[:18]:
        print("  ", d)

    # --- 4. alturas ---
    z = np.zeros((H, Wd), np.float32)
    for i in range(0, H, 1024):
        s = slice(i, i + 1024)
        z[s] = muestrea(cx[s], cy[s], orden=3)
    # Canales que la carta no dibuja (el de Itabaca, entre Baltra y Santa Cruz, que FitzRoy dio por tierra) y
    # pliegues del ajuste: dentro de la tierra de la carta no queda mar; se rellena con el relieve vecino.
    hueco = (ndi.distance_transform_edt(carta) > 6) & (z < 2)
    if hueco.any():
        hay = (z >= 2).astype(np.float32)
        z = np.where(hueco, ndi.gaussian_filter(np.clip(z, 0, None) * hay, 8) / np.maximum(ndi.gaussian_filter(hay, 8), 1e-3), z)
    dentro = ndi.distance_transform_edt(ndi.binary_dilation(carta, iterations=3))
    t = np.clip(dentro / 4.0, 0, 1)
    orilla = (t * t * (3 - 2 * t)).astype(np.float32)
    z_relleno = np.clip(z, 0, None)
    z = z_relleno * orilla                                   # el relieve no se sale de la costa dibujada
    print(f"cota máxima {z.max():.0f} m; tierra de la carta sin relieve: "
          f"{(carta & (z < 0.5)).sum() * mpp * mpp / 1e6:.0f} km² de {carta.sum() * mpp * mpp / 1e6:.0f}")

    parches, meta = {}, []
    et_d, _ = ndi.label(ndi.binary_dilation(z > 0, iterations=12))
    for k, sl in enumerate(ndi.find_objects(et_d), start=1):
        ya, yb = max(sl[0].start - 4, 0), min(sl[0].stop + 4, H)
        xa, xb = max(sl[1].start - 4, 0), min(sl[1].stop + 4, Wd)
        parches[f"z{k}"] = z[ya:yb, xa:xb]
        meta.append([int(xa), int(ya), int(xb), int(yb)])
    np.savez_compressed(os.path.join(D, "alturas.npz"), **parches)

    # Para imprimir en grande: las mismas alturas en una rejilla dos veces más fina (≈ 25 m, la resolución
    # completa del Copernicus), leyendo el relieve con el mismo campo de ajuste.
    fino = {}
    for k, (xa, ya, xb, yb) in enumerate(meta, start=1):
        gy, gx = np.mgrid[0:2 * (yb - ya), 0:2 * (xb - xa)].astype(np.float32)
        co = [(gy + 0.5) / 2 - 0.5, (gx + 0.5) / 2 - 0.5]
        ux = ndi.map_coordinates(cx[ya:yb, xa:xb], co, order=1, mode="nearest")
        uy = ndi.map_coordinates(cy[ya:yb, xa:xb], co, order=1, mode="nearest")
        zf = np.clip(muestrea(ux, uy, orden=3), 0, None)     # el campo ya lleva la posición con decimales
        hu = ndi.map_coordinates(hueco[ya:yb, xa:xb].astype(np.float32), co, order=1, mode="nearest")
        zr = ndi.map_coordinates(z_relleno[ya:yb, xa:xb], co, order=1, mode="nearest")
        zf = zf * (1 - hu) + zr * hu
        fino[f"z{k}"] = (zf * ndi.map_coordinates(orilla[ya:yb, xa:xb], co, order=1, mode="nearest")).astype(np.float32)
    np.savez_compressed(os.path.join(D, "alturas2.npz"), **fino)
    json.dump({"escaneo_px": [Wd, H], "panel": [0, 0, Wd, H], "m_por_px": mpp, "afin": A.tolist(), "parches": meta,
               "islas": informe}, open(os.path.join(D, "ajuste.json"), "w"), indent=1)

    ctl = rgb.copy()
    ctl[borde(ndi.binary_dilation(z > 0.5))] = (230, 30, 30)
    ctl[borde(carta)] = (40, 90, 255)
    Image.fromarray(ctl).save(os.path.join(D, "control_ajuste.jpg"), quality=88)
    print("listo:", os.path.join(D, "alturas.npz"))


if __name__ == "__main__":
    main()
