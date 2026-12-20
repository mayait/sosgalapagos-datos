# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Hoja antigua con relieve · paso 2: la luz, en Blender (Cycles) y sin ventana.

    /usr/bin/lockf -k /tmp/art-galapagos-blender.lock blender -b -t 4 --factory-startup \
        -P arte-mapas/hoja-antigua-relieve/02_relieve_blender.py -- '{"pieza": "1953", "escala": 0.2}'

Levanta las islas de `<pieza>/alturas.npz` (paso 1) sobre una hoja blanca y las mira desde
el cenit con cámara ortográfica. Como la cámara es cenital y el relieve solo sube, la carta
no se mueve de su sitio: basta renderizar la LUZ (arcilla blanca) y multiplicarla después
por el escaneo (paso 3). Así la letra queda tan nítida como en el escaneo.

Sigue la receta del banco de relieve de la colección (volcanes de escudo): Copernicus con
«resolution bumping» al 50 % (gaussiano de 1,2 km), exageración moderada, sol del noroeste
a 25° con disco de 3°, y dos pases en gris lineal que se mezclan después:
  · luz_sol.npy:   solo el sol, con sus sombras arrojadas;
  · luz_cielo.npy: solo el cielo blanco (oclusión: calderas y quebradas).

Parámetros (JSON): pieza, escala (px de salida por px de escaneo), paso (diezmado de la
malla), exag, bump, sol_acimut, sol_altura, sol_tamano (grados), muestras.
"""
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
p = {"pieza": "1953", "escala": 0.2, "paso": 3, "exag": 6.0, "bump": 0.5, "bump_km": 1.2, "sol_acimut": 315.0,
     "sol_altura": 25.0, "sol_tamano": 3.0, "muestras": 64,
     "factor": 1, "tesela": 0, "margen": 48, "solo": None, "suaviza_m": 0.0, "carpeta": "teselas"}
if "--" in sys.argv:
    p.update(json.loads(sys.argv[sys.argv.index("--") + 1]))
W = os.path.join(os.path.dirname(os.path.dirname(AQUI)), "geodatos", "descargas", "hoja-antigua", p["pieza"])

aj = json.load(open(os.path.join(W, "ajuste.json")))
F = int(p["factor"])                                          # 2 = alturas en rejilla dos veces más fina (alturas2.npz)
alt = np.load(os.path.join(W, "alturas.npz" if F == 1 else f"alturas{F}.npz"))
x0, y0, x1, y1 = aj["panel"]
mpp = aj["m_por_px"]
U = 0.001                                                    # 1 unidad de Blender = 1000 px del escaneo

bpy.ops.wm.read_factory_settings(use_empty=True)
esc = bpy.context.scene

arcilla = bpy.data.materials.new("arcilla")
arcilla.use_nodes = True
bsdf = arcilla.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (0.8, 0.8, 0.8, 1)
bsdf.inputs["Roughness"].default_value = 1.0
for nombre in ("Specular IOR Level", "Specular"):
    if nombre in bsdf.inputs:
        bsdf.inputs[nombre].default_value = 0.0


def gauss(z, sigma):
    """Gaussiano por FFT (Blender no trae scipy). Fuera del parche es mar: cero."""
    m = int(3 * sigma) + 1
    zz = np.pad(z, m)
    fy = np.fft.fftfreq(zz.shape[0])[:, None]
    fx = np.fft.rfftfreq(zz.shape[1])[None, :]
    filtro = np.exp(-2 * (np.pi * sigma) ** 2 * (fx * fx + fy * fy))
    return np.fft.irfft2(np.fft.rfft2(zz) * filtro, s=zz.shape)[m:-m, m:-m].astype(np.float32)


def malla(nombre, xs, ys, z, solo_tierra=True):
    """Rejilla de cuadriláteros; xs, ys en px del escaneo, z en px."""
    ny, nx = z.shape
    X, Y = np.meshgrid(xs, ys)
    v = np.stack([X * U, -Y * U, z * U], -1).reshape(-1, 3).astype(np.float32)
    i = np.arange((ny - 1) * (nx - 1))
    a = i + i // (nx - 1)                                    # vértice superior izquierdo de cada celda
    caras = np.stack([a, a + nx, a + nx + 1, a + 1], -1).astype(np.int32)
    if solo_tierra:                                          # sin las celdas de mar: los parches vecinos se solapan
        zc = z.ravel()[caras]
        caras = caras[(zc > 0).any(1)]
    me = bpy.data.meshes.new(nombre)
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.ravel())
    me.loops.add(caras.size)
    me.loops.foreach_set("vertex_index", caras.ravel())
    me.polygons.add(len(caras))
    me.polygons.foreach_set("loop_start", np.arange(0, caras.size, 4, dtype=np.int32))
    me.polygons.foreach_set("loop_total", np.full(len(caras), 4, np.int32))
    me.polygons.foreach_set("use_smooth", np.ones(len(caras), bool))
    me.update()
    me.validate()
    ob = bpy.data.objects.new(nombre, me)
    esc.collection.objects.link(ob)
    me.materials.append(arcilla)
    return ob


# La hoja: un plano justo debajo del cero de las islas (para que no coincidan caras).
m = 3000.0
malla("hoja", np.array([x0 - m, x1 + m]), np.array([y0 - m, y1 + m]), np.full((2, 2), -0.03, np.float32),
      solo_tierra=False)
paso = int(p["paso"])
n_v = 0
for k, (xa, ya, xb, yb) in enumerate(aj["parches"], start=1):
    z = alt[f"z{k}"].astype(np.float32)
    if min(z.shape) < 2 * paso + 2:
        continue
    if p["suaviza_m"] > 0:
        # El Copernicus trae rugosidad de pocos metros (lava, copas de árboles). Con el sol a 15° y exagerada,
        # cada grumo arroja su sombrita y la luz queda a parches. Se alisa lo más fino antes de modelar.
        z = np.where(z > 0, np.maximum(gauss(z, p["suaviza_m"] / mpp * F), 0.01), 0)
    if p["bump"] < 1:
        # «Resolution bumping»: se aplana a medias la rugosidad fina (lava, bosque) frente a la forma grande.
        g = gauss(z, p["bump_km"] * 1000 / mpp * F)
        z = np.where(z > 0, g + p["bump"] * (z - g), 0)
    z = z[::paso, ::paso] / mpp * p["exag"]
    z[0, :] = z[-1, :] = z[:, 0] = z[:, -1] = 0
    d = (0.5 / F - 0.5) if F > 1 else 0.0                    # centro de la celda fina dentro del píxel del escaneo
    malla(f"isla{k}", xa + d + np.arange(z.shape[1]) * paso / F, ya + d + np.arange(z.shape[0]) * paso / F, z)
    n_v += z.size
print(f"malla: {n_v / 1e6:.2f} M de vértices")

# Cámara cenital ortográfica sobre el recuadro del mapa.
ancho, alto = (x1 - x0) * U, (y1 - y0) * U
cam = bpy.data.cameras.new("cam")
cam.type = "ORTHO"
cam.ortho_scale = max(ancho, alto)
cam.clip_start, cam.clip_end = 0.1, 100
oc = bpy.data.objects.new("cam", cam)
oc.location = ((x0 + x1) / 2 * U, -(y0 + y1) / 2 * U, 20)
esc.collection.objects.link(oc)
esc.camera = oc
esc.render.resolution_x = round((x1 - x0) * p["escala"])
esc.render.resolution_y = round((y1 - y0) * p["escala"])
esc.render.resolution_percentage = 100

sol = bpy.data.lights.new("sol", "SUN")
sol.angle = math.radians(p["sol_tamano"])
os_ = bpy.data.objects.new("sol", sol)
az, el = math.radians(p["sol_acimut"]), math.radians(p["sol_altura"])
hacia_sol = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
os_.rotation_euler = hacia_sol.to_track_quat("Z", "Y").to_euler()
esc.collection.objects.link(os_)
mundo = bpy.data.worlds.new("cielo")
mundo.use_nodes = True
fondo = mundo.node_tree.nodes["Background"]
fondo.inputs["Color"].default_value = (1, 1, 1, 1)
esc.world = mundo

esc.render.engine = "CYCLES"
cy = esc.cycles
cy.samples = int(p["muestras"])
cy.use_adaptive_sampling = True
cy.adaptive_threshold = 0.01
cy.use_denoising = True
cy.max_bounces = 2
cy.diffuse_bounces = 1
cy.device = "CPU"                                            # en una Mac de 16 GB compartida, la GPU se queda sin memoria
esc.view_settings.view_transform = "Raw"
esc.render.image_settings.file_format = "OPEN_EXR"
esc.render.image_settings.color_depth = "32"



def a_npy(exr):
    """El EXR lineal pasa a matriz (fila 0 = norte)."""
    im = bpy.data.images.load(exr)
    a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
    im.pixels.foreach_get(a)
    a = a.reshape(im.size[1], im.size[0], 4)[::-1, :, 0].copy()
    bpy.data.images.remove(im)
    os.remove(exr)
    return a


PASES = (("sol", 3.0, 0.0), ("cielo", 0.0, 1.0))
if not p["tesela"]:
    for pase, e_sol, e_cielo in PASES:
        sol.energy = e_sol
        fondo.inputs["Strength"].default_value = e_cielo
        esc.render.filepath = os.path.join(W, f"luz_{pase}.exr")
        bpy.ops.render.render(write_still=True)
        a = a_npy(esc.render.filepath)
        np.save(os.path.join(W, f"luz_{pase}.npy"), a.astype(np.float16))
        print("listo:", pase, a.shape, "plano:", float(np.median(a)))
else:
    # Tamaño de impresión: por teselas, con margen para que el quitarruido no deje costuras. Cada tesela
    # se guarda al terminar, así que el trabajo se puede cortar y retomar. Solo se renderizan las que
    # tienen tierra o le puede caer sombra (al sureste de la tierra); el resto es papel plano.
    T, mg = int(p["tesela"]), int(p["margen"])
    Rx, Ry = esc.render.resolution_x, esc.render.resolution_y
    e = p["escala"]
    largo = p["exag"] / math.tan(el) * 1750 / mpp * e               # sombra más larga posible, en px de salida
    dx_s, dy_s = -math.sin(az) * largo, math.cos(az) * largo    # hacia dónde cae (y hacia abajo en la imagen)
    cajas = []
    for k, (xa, ya, xb, yb) in enumerate(aj["parches"], start=1):
        hk = float(alt[f"z{k}"].max())
        if hk <= 0:
            continue
        r = hk / 1750.0
        ca = [(xa - x0) * e, (ya - y0) * e, (xb - x0) * e, (yb - y0) * e]
        cajas.append((min(ca[0], ca[0] + dx_s * r) - 8, min(ca[1], ca[1] + dy_s * r) - 8,
                      max(ca[2], ca[2] + dx_s * r) + 8, max(ca[3], ca[3] + dy_s * r) + 8))
    dt = os.path.join(W, p["carpeta"])
    os.makedirs(dt, exist_ok=True)
    esc.render.use_border = True
    esc.render.use_crop_to_border = True
    esc.render.use_persistent_data = True
    lista = [(j, i) for j in range(0, Ry, T) for i in range(0, Rx, T)]
    hechas = 0
    for j, i in lista:
        j1, i1 = min(Ry, j + T), min(Rx, i + T)
        if p["solo"] and [j // T, i // T] not in p["solo"]:
            continue
        if not any(c[0] < i1 and c[2] > i and c[1] < j1 and c[3] > j for c in cajas):
            continue
        dest = os.path.join(dt, f"t_{j // T:02d}_{i // T:02d}.npz")
        if os.path.exists(dest):
            continue
        ja, jb, ia, ib = max(0, j - mg), min(Ry, j1 + mg), max(0, i - mg), min(Rx, i1 + mg)
        esc.render.border_min_x, esc.render.border_max_x = ia / Rx, ib / Rx
        esc.render.border_min_y, esc.render.border_max_y = 1 - jb / Ry, 1 - ja / Ry
        capas = {}
        for pase, e_sol, e_cielo in PASES:
            sol.energy = e_sol
            fondo.inputs["Strength"].default_value = e_cielo
            esc.render.filepath = os.path.join(dt, f"tmp_{pase}.exr")
            bpy.ops.render.render(write_still=True)
            a = a_npy(esc.render.filepath)
            capas[pase] = a[j - ja:j - ja + (j1 - j), i - ia:i - ia + (i1 - i)].astype(np.float16)
        np.savez_compressed(dest + ".tmp.npz", **capas)
        os.replace(dest + ".tmp.npz", dest)
        hechas += 1
        print(f"tesela {j // T:02d}_{i // T:02d} lista ({hechas})", flush=True)
    json.dump({"tesela": T, "ancho": Rx, "alto": Ry, "escala": e}, open(os.path.join(dt, "teselas.json"), "w"))
    print("listo: teselas en", dt)
