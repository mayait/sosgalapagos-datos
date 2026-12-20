# Art Galápagos · Archipiélago con fondo marino (AGS 1927 N.A-17)
# Autoría: SOS Galápagos · Universidad San Francisco de Quito (USFQ) · Julián Maya · Apache 2.0
"""Renderiza en Blender (Cycles) el relieve combinado de tierra y fondo marino en dos pases
lineales de 16 bits (sol del noroeste y cielo suave), sin paredes ni sombras falsas en el
borde de los paneles.

Uso (siempre detrás del candado compartido y con 4 hilos):
  /usr/bin/lockf -k /tmp/art-galapagos-blender.lock /Applications/Blender.app/Contents/MacOS/Blender \
    -b --factory-startup -t 4 -P 02_relieve_blender.py -- \
    <z_sheet.npy> <mask_gal.npy> <mask_main.npy> <salida_prefijo> <m_per_px> \
    [exag_land=4.5] [exag_sea=2.6] [az=315] [el=26] [muestras=32] [diam_sol=4.0]
"""
import math
import sys
import numpy as np
import bpy


def fft_gaussian(arr: np.ndarray, sigma_px: float) -> np.ndarray:
    """Suavizado gaussiano por FFT (Blender no incluye scipy)."""
    if sigma_px <= 0.25:
        return arr
    p = min(max(int(3.0 * sigma_px) + 1, 4), 120)
    zp = np.pad(arr, p, mode="edge")
    fy = np.fft.fftfreq(zp.shape[0])[:, None]
    fx = np.fft.rfftfreq(zp.shape[1])[None, :]
    k = np.exp(-2.0 * (np.pi * sigma_px) ** 2 * (fx ** 2 + fy ** 2))
    out = np.fft.irfft2(np.fft.rfft2(zp) * k, s=zp.shape)
    return out[p:-p, p:-p].astype(np.float32)


def nearest_fill_panel(z: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Rellena fuera de la máscara extendiendo suavemente el borde de la propia escena
    (evita el escalón/pared artificial en el marco del mapa)."""
    out = z.copy()
    # Difusión rápida iterativa en banda cercana (suficiente para neutralizar la sombra del marco)
    base = np.where(mask, z, float(np.median(z[mask & (z < 0)])) if (mask & (z < 0)).any() else 0.0)
    cur = base.astype(np.float32)
    inv = ~mask
    for _ in range(18):
        pad = np.pad(cur, 1, mode="edge")
        avg = 0.25 * (pad[:-2, 1:-1] + pad[2:, 1:-1] + pad[1:-1, :-2] + pad[1:-1, 2:])
        cur = np.where(inv, avg, base)
    return cur


def main() -> None:
    args = sys.argv[sys.argv.index("--") + 1:]
    z_path, mg_path, mm_path, out_prefix = args[0], args[1], args[2], args[3]
    m_px = float(args[4])
    exag_land = float(args[5]) if len(args) > 5 else 4.5
    exag_sea = float(args[6]) if len(args) > 6 else 2.6
    az = float(args[7]) if len(args) > 7 else 315.0
    el = float(args[8]) if len(args) > 8 else 26.0
    muestras = int(args[9]) if len(args) > 9 else 32
    diam_sol = float(args[10]) if len(args) > 10 else 4.0

    z_raw = np.load(z_path).astype(np.float32)
    mask_gal = np.load(mg_path).astype(bool)
    mask_main = np.load(mm_path).astype(bool)
    mask_all = mask_gal | mask_main
    H, W = z_raw.shape
    print(f"[blender] Relieve {W}x{H}, m_px={m_px:.1f}, exag_land={exag_land}, exag_sea={exag_sea}, az={az}, el={el}, muestras={muestras}")

    # Rellenar el exterior de cada panel con su propio borde oceánico para que el marco no
    # proyecte sombras falsas sobre Darwin, Wolf o Malpelo.
    z_gal = nearest_fill_panel(z_raw, mask_gal)
    z_main = nearest_fill_panel(z_raw, mask_main)
    # Separar suavemente ambos paneles: todo lo que está a la izquierda del borde del panel
    # principal usa z_gal; el resto usa z_main.
    z_cont = np.where(mask_main, z_main, z_gal)

    # «Resolution bumping» suave: conserva calderas y dorsales submarinas, elimina ruido fino
    g_land = fft_gaussian(np.maximum(z_cont, 0.0), 850.0 / m_px)
    z_land = g_land + 0.58 * (np.maximum(z_cont, 0.0) - g_land)
    z_land = np.where(z_cont > 0.0, np.maximum(z_land, 0.0), 0.0)

    # En los Andes del panel principal (> 1200 m), compresión suave para no arrojar negros duros
    land_comp = np.where(
        mask_main & (z_land > 1200.0),
        1200.0 + (z_land - 1200.0) * 0.52,
        z_land,
    )

    # En el mar: suavizado muy ligero para quitar trazas de sonar ruidosas sin borrar montes submarinos
    z_sea_raw = np.minimum(z_cont, 0.0)
    z_sea = fft_gaussian(z_sea_raw, 0.85)
    z_sea = np.where(z_cont < 0.0, np.minimum(z_sea, 0.0), 0.0)

    # Transición C1 continua a través del nivel del mar (sin escalón en la costa)
    # Usamos un escalado suave que preserva la forma de la plataforma y las cordilleras.
    z_pos = land_comp * exag_land
    # Compresión batimétrica muy suave para que las fosas profundas no oculten las islas
    abs_sea = np.abs(z_sea)
    z_neg = -exag_sea * (abs_sea / (1.0 + abs_sea / 6500.0))

    # Mezcla en z en unidades de Blender (1 px = 1 unidad)
    alt = (z_pos + z_neg) / m_px
    # Suavizado mínimo de 0.55 px solo cerca de la costa para evitar escalón en la línea de 0 m
    alt_s = fft_gaussian(alt, 0.7)
    near_coast = (np.abs(z_cont) < 120.0).astype(np.float32)
    near_coast = fft_gaussian(near_coast, 1.5)
    alt = (1.0 - near_coast) * alt + near_coast * alt_s

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene

    xs = np.arange(W, dtype=np.float32) - (W - 1) / 2.0
    ys = (H - 1) / 2.0 - np.arange(H, dtype=np.float32)
    X, Y = np.meshgrid(xs, ys)
    verts = np.stack([X, Y, alt], -1).reshape(-1, 3)
    ii = np.arange(H * W).reshape(H, W)
    q = np.stack([ii[:-1, :-1], ii[1:, :-1], ii[1:, 1:], ii[:-1, 1:]], -1).reshape(-1, 4)

    me = bpy.data.meshes.new("relieve")
    me.vertices.add(len(verts))
    me.vertices.foreach_set("co", verts.ravel())
    me.loops.add(q.size)
    me.loops.foreach_set("vertex_index", q.ravel().astype(np.int32))
    me.polygons.add(len(q))
    me.polygons.foreach_set("loop_start", np.arange(0, q.size, 4, dtype=np.int32))
    me.polygons.foreach_set("loop_total", np.full(len(q), 4, dtype=np.int32))
    me.update()
    me.validate()
    me.polygons.foreach_set("use_smooth", np.ones(len(q), bool))

    ob = bpy.data.objects.new("relieve", me)
    sc.collection.objects.link(ob)

    mat = bpy.data.materials.new("mate")
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (0.82, 0.82, 0.82, 1.0)
    bsdf.inputs["Roughness"].default_value = 1.0
    for k in ("Specular IOR Level", "Specular"):
        if k in bsdf.inputs:
            bsdf.inputs[k].default_value = 0.0
    ob.data.materials.append(mat)

    sol = bpy.data.lights.new("sol", "SUN")
    sol.energy = 3.2
    sol.angle = math.radians(diam_sol)
    so = bpy.data.objects.new("sol", sol)
    sc.collection.objects.link(so)
    so.rotation_euler = (math.radians(90.0 - el), 0.0, math.radians(-(az + 180.0)))

    world = bpy.data.worlds.new("cielo")
    sc.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (1.0, 1.0, 1.0, 1.0)

    cd = bpy.data.cameras.new("cam")
    cd.type = "ORTHO"
    cd.ortho_scale = max(W, H)
    cd.clip_end = 100000.0
    co = bpy.data.objects.new("cam", cd)
    co.location = (0.0, 0.0, 5000.0)
    sc.collection.objects.link(co)
    sc.camera = co

    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = muestras
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 2
    sc.render.resolution_x, sc.render.resolution_y = W, H
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_depth = "16"
    sc.render.image_settings.color_mode = "BW"

    # Pase 1: sol rasante del noroeste
    bg.inputs["Strength"].default_value = 0.0
    sc.render.filepath = out_prefix + "_sol.png"
    bpy.ops.render.render(write_still=True)

    # Pase 2: cielo difuso (oclusión ambiental limpia en fosas y calderas)
    sol.energy = 0.0
    bg.inputs["Strength"].default_value = 1.0
    sc.render.filepath = out_prefix + "_cielo.png"
    bpy.ops.render.render(write_still=True)
    print(f"[blender] OK {out_prefix} ({W}x{H})")


if __name__ == "__main__":
    main()
