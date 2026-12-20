# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Carta de 1953, luz física · paso 2: la lámina como objeto, alumbrada en Blender (Cycles).

Una hoja de papel mate con las islas gofradas, una ventana ancha al noroeste (sol con disco
de muchos grados: la sombra nace nítida al pie y se deshace al alejarse) y un cielo de estudio.
El papel tiene su color solo para los rebotes: las laderas se prestan luz cálida unas a otras
y las sombras no quedan grises ni opacas. Para la cámara el papel es blanco, así que lo que
sale es la LUZ que llega a cada punto, en color; la carta se multiplica después (paso 3) sin
pasar por el render, y la letra queda tan nítida como en el escaneo.

  blender -b -t 4 --factory-startup -P 02_luz.py -- '[{"nombre": "santa-cruz", ...}, ...]'

Cada trabajo: nombre, caja [x0, y0, x1, y1] en px del escaneo, escala (px de salida por px
del escaneo), paso (diezmado de la malla fina), ventana (opcional: solo las islas que caben en ella), exag, sol_altura, sol_disco, muestras.
"""
import gc
import json
import math
import os
import sys

import bpy
import numpy as np
from mathutils import Vector

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(AQUI)))
D = os.environ.get("DATOS_1953", os.path.join(RAIZ, "geodatos", "descargas", "carta-1953"))
BASE = {"paso": 1, "exag": 6.0, "sol_acimut": 315.0, "sol_altura": 32.0, "sol_disco": 16.0, "muestras": 96,
        "ondulacion": 1.0}
F, U = 2, 0.001
PAPEL = (0.80, 0.66, 0.47, 1)                               # papel crema y tinta ocre, para los rebotes
trabajos = json.loads(sys.argv[sys.argv.index("--") + 1])
aj = json.load(open(os.path.join(D, "ajuste.json")))
alt = np.load(os.path.join(D, "alturas_finas.npz"))
mpp = aj["m_por_px"]


def ondulacion(X, Y):
    """Alabeo mínimo de una hoja vieja, en px: ondas anchas de semilla fija (pendiente ≈ 1 %)."""
    r = np.random.default_rng(1953)
    z = np.zeros(X.shape, np.float32)
    for _ in range(14):
        lam, th, fa = r.uniform(420, 1900), r.uniform(0, math.pi), r.uniform(0, 2 * math.pi)
        z += 0.0045 * lam / 6.283 * np.sin(6.283 / lam * (X * math.cos(th) + Y * math.sin(th)) + fa)
    return z


def malla(esc, mat, nombre, xs, ys, z, tierra):
    ny, nx = z.shape
    X, Y = np.meshgrid(xs.astype(np.float32), ys.astype(np.float32))
    v = np.stack([X * U, -Y * U, z * U], -1).reshape(-1, 3).astype(np.float32)
    i = np.arange((ny - 1) * (nx - 1), dtype=np.int32)
    a = i + i // (nx - 1)
    if tierra is not None:
        t = tierra
        a = a[(t[:-1, :-1] | t[1:, :-1] | t[:-1, 1:] | t[1:, 1:]).ravel()]
    caras = np.stack([a, a + nx, a + nx + 1, a + 1], -1).astype(np.int32)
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
    esc.collection.objects.link(bpy.data.objects.new(nombre, me))
    me.materials.append(mat)


def render(t):
    p = {**BASE, **t}
    x0, y0, x1, y1 = p["caja"]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    esc = bpy.context.scene
    mat = bpy.data.materials.new("papel")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    sal = nt.nodes.new("ShaderNodeOutputMaterial")
    mez = nt.nodes.new("ShaderNodeMixShader")
    cam_r = nt.nodes.new("ShaderNodeLightPath")
    blanco, papel = nt.nodes.new("ShaderNodeBsdfDiffuse"), nt.nodes.new("ShaderNodeBsdfDiffuse")
    blanco.inputs["Color"].default_value = (1, 1, 1, 1)
    papel.inputs["Color"].default_value = PAPEL
    for b in (blanco, papel):
        b.inputs["Roughness"].default_value = 0.6           # Oren-Nayar: papel mate, no plástico
    nt.links.new(cam_r.outputs["Is Camera Ray"], mez.inputs[0])
    nt.links.new(papel.outputs[0], mez.inputs[1])
    nt.links.new(blanco.outputs[0], mez.inputs[2])
    nt.links.new(mez.outputs[0], sal.inputs["Surface"])

    m, q = 1500, 24
    xs, ys = np.arange(x0 - m, x1 + m + q, q), np.arange(y0 - m, y1 + m + q, q)
    X, Y = np.meshgrid(xs, ys)
    malla(esc, mat, "hoja", xs, ys, ondulacion(X, Y) * p["ondulacion"] - 0.05, None)
    n, paso = 0, int(p["paso"])
    for k, (xa, ya, xb, yb) in enumerate(aj["parches"], start=1):
        v = p.get("ventana")                                 # solo las islas de este encuadre
        if v and not (v[0] <= xa and xb <= v[2] and v[1] <= ya and yb <= v[3]):
            continue
        if f"z{k}" not in alt or xb < x0 - 700 or xa > x1 + 300 or yb < y0 - 700 or ya > y1 + 300:
            continue
        z = alt[f"z{k}"]
        px, py = xa + (np.arange(z.shape[1]) + 0.5) / F - 0.5, ya + (np.arange(z.shape[0]) + 0.5) / F - 0.5
        ia, ib = np.searchsorted(px, [x0 - 700, x1 + 300])
        ja, jb = np.searchsorted(py, [y0 - 700, y1 + 300])
        z, px, py = z[ja:jb:paso, ia:ib:paso], px[ia:ib:paso], py[ja:jb:paso]
        if min(z.shape) < 3:
            continue
        X, Y = np.meshgrid(px, py)
        zz = z / mpp * p["exag"] + ondulacion(X, Y) * p["ondulacion"]
        malla(esc, mat, f"isla{k}", px, py, zz, z > 0.3)
        n += z.size
    print(f"{p['nombre']}: {n / 1e6:.2f} M de vértices", flush=True)

    cam = bpy.data.cameras.new("cam")
    cam.type = "ORTHO"
    cam.ortho_scale = max(x1 - x0, y1 - y0) * U
    cam.clip_start, cam.clip_end = 0.1, 100
    oc = bpy.data.objects.new("cam", cam)
    oc.location = ((x0 + x1 - 1) / 2 * U, -(y0 + y1 - 1) / 2 * U, 20)
    esc.collection.objects.link(oc)
    esc.camera = oc
    esc.render.resolution_x = round((x1 - x0) * p["escala"])
    esc.render.resolution_y = round((y1 - y0) * p["escala"])

    sol = bpy.data.lights.new("sol", "SUN")
    sol.angle = math.radians(p["sol_disco"])
    os_ = bpy.data.objects.new("sol", sol)
    az, el = math.radians(p["sol_acimut"]), math.radians(p["sol_altura"])
    hacia = Vector((math.sin(az) * math.cos(el), math.cos(az) * math.cos(el), math.sin(el)))
    os_.rotation_euler = hacia.to_track_quat("Z", "Y").to_euler()
    esc.collection.objects.link(os_)
    mundo = bpy.data.worlds.new("cielo")
    mundo.use_nodes = True
    fondo = mundo.node_tree.nodes["Background"]
    esc.world = mundo
    # Cielo de estudio: el lado de la ventana da más luz que el de enfrente, y así las laderas en
    # sombra conservan su forma. Radiancia = 1 + G · (dirección · hacia_ventana).
    wt, G, l35 = mundo.node_tree, 0.75, math.radians(35)
    ventana = (math.sin(az) * math.cos(l35), math.cos(az) * math.cos(l35), math.sin(l35))
    geo, dot = wt.nodes.new("ShaderNodeTexCoord"), wt.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = ventana
    mad, por = wt.nodes.new("ShaderNodeMath"), wt.nodes.new("ShaderNodeMath")
    mad.operation, por.operation = "MULTIPLY_ADD", "MULTIPLY"
    mad.inputs[1].default_value, mad.inputs[2].default_value = G, 1.0
    wt.links.new(geo.outputs["Generated"], dot.inputs[0])
    wt.links.new(dot.outputs["Value"], mad.inputs[0])
    wt.links.new(mad.outputs[0], por.inputs[0])
    wt.links.new(por.outputs[0], fondo.inputs["Strength"])
    cielo_plano = 1 + G * 2 / 3 * math.sin(l35)

    esc.render.engine = "CYCLES"
    cy = esc.cycles
    cy.device = "CPU"
    cy.samples = int(p["muestras"])
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.015
    cy.use_denoising = True
    cy.max_bounces = cy.diffuse_bounces = 3
    esc.view_settings.view_transform = "Raw"
    esc.render.image_settings.file_format = "OPEN_EXR"
    esc.render.image_settings.color_depth = "32"
    capas = {}
    for pase, e_sol, e_cielo in (("sol", 3.0, 0.0), ("cielo", 0.0, 1.0)):
        sol.energy = e_sol
        por.inputs[1].default_value = e_cielo
        fondo.inputs["Color"].default_value = (1, 1, 1, 1)
        esc.render.filepath = os.path.join(D, f"tmp_luz_{pase}.exr")
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(esc.render.filepath)
        a = np.empty(im.size[0] * im.size[1] * 4, np.float32)
        im.pixels.foreach_get(a)
        a = a.reshape(im.size[1], im.size[0], 4)[::-1, :, :3].copy()
        bpy.data.images.remove(im)
        os.remove(esc.render.filepath)
        plano = 3.0 * math.sin(el) / math.pi if pase == "sol" else cielo_plano     # luz de una hoja lisa
        capas[pase] = (a / plano).astype(np.float16)
    np.savez_compressed(os.path.join(D, f"luz_{p['nombre']}.npz"), **capas, parametros=json.dumps(p))
    print("listo:", p["nombre"], a.shape, [float(np.median(v)) for v in capas.values()], flush=True)


for t in trabajos:
    render(t)
    gc.collect()
