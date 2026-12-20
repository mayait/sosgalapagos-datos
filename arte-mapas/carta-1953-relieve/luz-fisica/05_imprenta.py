# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Carta de 1953, luz física · paso 5: archivos de imprenta.

Una sola luz, calculada por teselas a 1,4 px por px del escaneo (la escala del encuadre en A0), sirve
para los dos encuadres y los cuatro tamaños. Cada tamaño se compone desde el escaneo, no se reduce
del A0: la fibra y el grano quedan siempre a su tamaño real. Todo va por bloques, así que un A0
cabe en poca memoria.

  python -I 05_imprenta.py trabajos              imprime los trabajos de Blender que faltan, uno por línea
  python -I 05_imprenta.py luz                   une las teselas en un solo archivo
  python -I 05_imprenta.py lamina A0 --salida DIR [--master]
"""
import argparse
import importlib.util
import json
import os
import zlib
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import tifffile
from PIL import Image, ImageCms
from scipy import ndimage as ndi

AQUI = os.path.dirname(os.path.abspath(__file__))
_e = importlib.util.spec_from_file_location("componer", os.path.join(AQUI, "03_componer.py"))
C = importlib.util.module_from_spec(_e)
_e.loader.exec_module(C)

E_LUZ, TW, TH, SOLAPE = 1.4, 1060, 1000, 60                  # escala de la luz y teselas, en px del escaneo
ZONA = (1900, 3300, 7900, 8500)                              # donde hay islas levantadas
MM = {"A0": (841, 1189), "A1": (594, 841), "A2": (420, 594), "A3": (297, 420)}
LUZ = os.path.join(C.D, "luz_imprenta.npy")


def teselas(c):
    """Teselas con tierra o a las que les puede llegar sombra desde el noroeste."""
    x0, y0, x1, y1 = ZONA
    m = c.mascara((x0 - 300, y0 - 300, x1, y1), 0.1) > 0.01
    for j, y in enumerate(range(y0, y1 - SOLAPE, TH - SOLAPE)):
        for i, x in enumerate(range(x0, x1 - SOLAPE, TW - SOLAPE)):
            a, b = (x - x0) // 10, (y - y0) // 10
            if m[b:b + (TH + 330) // 10, a:a + (TW + 330) // 10].any():
                yield {"nombre": f"t_{j}_{i}", "caja": [x, y, x + TW, y + TH], "escala": E_LUZ}


def unir(c):
    """Luz de toda la zona: el mar sale del render pequeño de la lámina y encima van las teselas."""
    x0, y0, x1, y1 = ZONA
    w, h = round((x1 - x0) * E_LUZ), round((y1 - y0) * E_LUZ)
    sal = np.lib.format.open_memmap(LUZ, mode="w+", dtype=np.float16, shape=(h, w, 6))
    base = Base()
    for j in range(0, h, 512):
        sal[j:j + 512] = base.mar((x0, y0 + j / E_LUZ, x1, y0 + min(h, j + 512) / E_LUZ), w, min(h, j + 512) - j)
    for t in teselas(c):
        s, k, _ = C.leer_luz(os.path.join(C.D, f"luz_{t['nombre']}.npz"))
        a = np.concatenate([s, k], -1)
        th, tw = a.shape[:2]
        b = (SOLAPE / 2 - 4) * E_LUZ
        peso = [C.suave(np.minimum(np.arange(n), np.arange(n)[::-1]) / b, 0, 1) for n in (tw, th)]
        peso = (peso[0][None, :] * peso[1][:, None])[..., None]
        i, j = round((t["caja"][0] - x0) * E_LUZ), round((t["caja"][1] - y0) * E_LUZ)
        v = sal[j:j + th, i:i + tw]
        n, q = v.shape[:2]
        v[:] = v * (1 - peso[:n, :q]) + a[:n, :q] * peso[:n, :q]
    sal.flush()


class Base:
    def __init__(self):
        s, k, self.par = C.leer_luz(os.path.join(C.D, "luz_lamina.npz"))
        self.a = np.concatenate([s, k], -1)
        self.z = np.load(LUZ, mmap_mode="r") if os.path.exists(LUZ) else None

    def _muestra(self, a, ox, oy, e, caja, w, h):
        xs = caja[0] + (np.arange(w) + 0.5) * (caja[2] - caja[0]) / w
        ys = caja[1] + (np.arange(h) + 0.5) * (caja[3] - caja[1]) / h
        fx, fy = (xs - ox) * e - 0.5, (ys - oy) * e - 0.5
        pad = 6
        i0, i1 = max(0, int(fx[0]) - pad), min(a.shape[1], int(fx[-1]) + pad + 2)
        j0, j1 = max(0, int(fy[0]) - pad), min(a.shape[0], int(fy[-1]) + pad + 2)
        if i1 - i0 < 2 or j1 - j0 < 2:
            return None, None, None
        t = np.asarray(a[j0:j1, i0:i1], np.float32)
        red = e * (caja[2] - caja[0]) / w
        if red > 1.05:                                       # al reducir, se promedia antes
            t = ndi.gaussian_filter(t, (0.4 * red, 0.4 * red, 0), mode="nearest")
        YY, XX = np.meshgrid(fy - j0, fx - i0, indexing="ij")
        return np.stack([ndi.map_coordinates(t[..., q], [YY, XX], order=1, mode="nearest") for q in range(6)], -1), xs, ys

    def mar(self, caja, w, h):
        x0, y0 = self.par["caja"][:2]
        return self._muestra(self.a, x0, y0, self.par["escala"], caja, w, h)[0]

    def luz(self, caja, w, h):
        v = self.mar(caja, w, h)
        f, xs, ys = self._muestra(self.z, ZONA[0], ZONA[1], E_LUZ, caja, w, h)
        if f is not None:
            b = 40
            px = C.suave(np.minimum(xs - ZONA[0], ZONA[2] - xs) / b, 0, 1)
            py = C.suave(np.minimum(ys - ZONA[1], ZONA[3] - ys) / b, 0, 1)
            p = (px[None, :] * py[:, None])[..., None]
            v = v * (1 - p) + f * p
        return v[..., :3], v[..., 3:], self.par


def pagina(c, que, tam, crudo, hilos=6):
    """Compone la página entera, por bloques, en un archivo crudo de 16 bits. Devuelve (alto, ancho)."""
    pag = C.PAGINAS[que]
    corto, largo = (round(v / 25.4 * 300) for v in MM[tam])
    w, h = (corto, largo) if que == "lamina" else (largo, corto)
    x0, y0, x1, _ = pag["caja"]
    e = w / (x1 - x0)
    # La página manda: el alto sobrante (menos de 1 px) se reparte abajo.
    sal = np.lib.format.open_memmap(crudo, mode="w+", dtype=np.uint16, shape=(h, w, 3))
    base, tinta = Base(), C.pie_capas(pag, e)
    p = {**C.P, "afilar": que == "encuadre" and e > 0.95}
    T, M = 1024, 56

    def bloque(ji):
        j, i = ji
        j0, j1, i0, i1 = max(0, j - M), min(h, j + T + M), max(0, i - M), min(w, i + T + M)
        caja = (x0 + i0 / e, y0 + j0 / e, x0 + i1 / e, y0 + j1 / e)
        luz = base.luz(caja, i1 - i0, j1 - j0)
        capa = np.zeros((j1 - j0, i1 - i0), np.float32)
        for ty, tx, t in tinta:
            a, b = max(ty, j0), min(ty + t.shape[0], j1)
            q, r = max(tx, i0), min(tx + t.shape[1], i1)
            if a < b and q < r:
                capa[a - j0:b - j0, q - i0:r - i0] = np.maximum(capa[a - j0:b - j0, q - i0:r - i0], t[a - ty:b - ty, q - tx:r - tx])
        v = C.componer(c, caja, e, luz, p, piezas=pag["piezas"], pie=capa, borrar=pag.get("borrar", ()),
                       origen=(x0, y0, i0, j0))
        a, b = min(h, j + T), min(w, i + T)
        v = v[j - j0:a - j0, i - i0:b - i0]
        sal[j:a, i:b] = np.clip(C.srgb(v) * 257 + 0.5, 0, 65535).astype(np.uint16)

    C.fibra(8, 8)                                            # la tesela de fibra se genera una sola vez
    with ThreadPoolExecutor(hilos) as ex:
        list(ex.map(bloque, [(j, i) for j in range(0, h, T) for i in range(0, w, T)]))
    sal.flush()
    return h, w


def escribir_pdf(jpg, icc, w, h, mm, ruta, titulo):
    """PDF de una página exacta con el JPEG dentro, byte a byte."""
    datos = open(jpg, "rb").read()
    W, H = (v * 72 / 25.4 for v in mm)
    perfil = zlib.compress(icc)
    cont = f"q {W:.4f} 0 0 {H:.4f} 0 0 cm /I Do Q".encode()
    caja = f"[0 0 {W:.4f} {H:.4f}]"
    tit = ("\ufeff" + titulo).encode("utf-16-be").hex()
    obs = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
           f"<</Type/Page/Parent 2 0 R/MediaBox{caja}/TrimBox{caja}/Resources<</XObject<</I 5 0 R>>>>/Contents 4 0 R>>".encode(),
           b"<</Length %d>>stream\n" % len(cont) + cont + b"\nendstream",
           f"<</Type/XObject/Subtype/Image/Width {w}/Height {h}/BitsPerComponent 8/ColorSpace[/ICCBased 6 0 R]"
           f"/Filter/DCTDecode/Length {len(datos)}>>stream\n".encode() + datos + b"\nendstream",
           f"<</N 3/Alternate/DeviceRGB/Filter/FlateDecode/Length {len(perfil)}>>stream\n".encode() + perfil + b"\nendstream",
           f"<</Title<{tit}>/Author(Art Gal\\341pagos)>>".encode()]
    with open(ruta, "wb") as f:
        f.write(b"%PDF-1.6\n%\xe2\xe3\xcf\xd3\n")
        pos = []
        for i, o in enumerate(obs, 1):
            pos.append(f.tell())
            f.write(b"%d 0 obj\n" % i + o + b"\nendobj\n")
        x = f.tell()
        f.write(b"xref\n0 %d\n0000000000 65535 f \n" % (len(obs) + 1) + b"".join(b"%010d 00000 n \n" % q for q in pos))
        f.write(b"trailer<</Size %d/Root 1 0 R/Info 7 0 R>>\nstartxref\n%d\n%%%%EOF\n" % (len(obs) + 1, x))


def exportar(crudo, que, tam, dest, master):
    a = np.load(crudo, mmap_mode="r")
    h, w = a.shape[:2]
    icc = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    nombre = os.path.join(dest, f"carta-1953-luz-fisica-{que}_{tam}")
    if master:
        tifffile.imwrite(nombre + "_300ppp_master-16bits.tif", a, photometric="rgb", compression="zlib", rowsperstrip=64,
                         resolution=(300, 300), resolutionunit="INCH", iccprofile=icc, metadata=None)
    b = np.empty((h, w, 3), np.uint8)
    r = np.random.default_rng(1953)
    for j in range(0, h, 512):                               # a 8 bits con tramado: sin bandas en las sombras
        t = a[j:j + 512].astype(np.float32) / 257
        b[j:j + 512] = np.clip(t + r.random(t.shape, np.float32), 0, 255).astype(np.uint8)
    im = Image.fromarray(b)
    im.save(nombre + "_300ppp.tif", compression="tiff_deflate", dpi=(300, 300), icc_profile=icc, tiffinfo={317: 2})
    im.save(nombre + "_300ppp.jpg", quality=96, subsampling=0, progressive=False, dpi=(300, 300), icc_profile=icc)
    mm = MM[tam] if que == "lamina" else MM[tam][::-1]
    escribir_pdf(nombre + "_300ppp.jpg", icc, w, h, mm, nombre + ".pdf", "Archipiélago de Colón, 1953 · Art Galápagos")
    print("listo:", nombre, w, "×", h, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("que", choices=["trabajos", "luz", "lamina", "encuadre"])
    ap.add_argument("tam", nargs="?", choices=sorted(MM))
    ap.add_argument("--salida")
    ap.add_argument("--master", action="store_true")
    a = ap.parse_args()
    c = C.Carta()
    if a.que == "trabajos":
        for t in teselas(c):
            if not os.path.exists(os.path.join(C.D, f"luz_{t['nombre']}.npz")):
                print(json.dumps(t))
    elif a.que == "luz":
        unir(c)
    else:
        c.ref = np.median(C.lin(c.papel[60:1330, 60:1130]).reshape(-1, 3), 0)
        os.makedirs(a.salida, exist_ok=True)
        crudo = os.path.join(C.D, f"crudo_{a.que}_{a.tam}.npy")
        pagina(c, a.que, a.tam, crudo)
        exportar(crudo, a.que, a.tam, a.salida, a.master)


if __name__ == "__main__":
    main()
