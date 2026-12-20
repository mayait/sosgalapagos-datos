# Art Galápagos · mapas históricos con relieve
# Autoría: Julián Maya · Apache 2.0 (ver LEEME.md)
"""Pasada de sombreado en Blender (Cycles): un plano blanco desplazado por el relieve, cámara
ortográfica cenital y sol bajo. Solo se renderiza la luz, en dos pases (sol y cielo); la carta se
multiplica después en 05_componer.py, así los rótulos quedan nítidos y la sombra se ajusta sin
volver a renderizar.

Uso (siempre en cola con las demás sesiones):
  /usr/bin/lockf -k /tmp/art-galapagos-blender.lock /Applications/Blender.app/Contents/MacOS/Blender \
     -b -t 4 -P 04_relieve_blender.py -- <z.npy> <salida.png> <m_por_px> <exageracion> \
     [azimut=315] [elevacion=25] [muestras=48] [diametro_sol=3] [cielo=sin uso] [bumping=0.5]
Escribe <salida>_sol.png y <salida>_cielo.png (gris lineal de 16 bits).
"""
import sys, math
import numpy as np
import bpy

a = sys.argv[sys.argv.index("--") + 1:]
z_path, out = a[0], a[1]
m_px, exag = float(a[2]), float(a[3])
az = float(a[4]) if len(a) > 4 else 315.0
el = float(a[5]) if len(a) > 5 else 25.0
muestras = int(a[6]) if len(a) > 6 else 48
diam = float(a[7]) if len(a) > 7 else 3.0
cielo = float(a[8]) if len(a) > 8 else 0.35

z = np.load(z_path).astype(np.float32)
H, W = z.shape
# «Resolution bumping» (Patterson) al 50 %: el DSM de 30 m es casi todo rugosidad de lava y
# bosque; se atenúa el detalle fino frente a la forma del volcán (sigma = 1,2 km).
bump = float(a[9]) if len(a) > 9 else 0.5
if bump < 1:
    # Gaussiano por FFT (el Python de Blender no trae scipy), con relleno contra el borde
    sig = 1200.0 / m_px
    p = int(3 * sig) + 1
    zp = np.pad(z, p, mode="edge")
    fy = np.fft.fftfreq(zp.shape[0])[:, None]; fx = np.fft.rfftfreq(zp.shape[1])[None, :]
    k = np.exp(-2 * (np.pi * sig) ** 2 * (fx ** 2 + fy ** 2))
    g = np.fft.irfft2(np.fft.rfft2(zp) * k, s=zp.shape)[p:-p, p:-p]
    z = np.where(z > 0, g + bump * (z - g), 0).astype(np.float32)
# Unidades: 1 px = 1 unidad de Blender
alt = z / m_px * exag

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

# Malla: una fila de vértices por píxel (centros de píxel)
xs = np.arange(W, dtype=np.float32) - (W - 1) / 2
ys = (H - 1) / 2 - np.arange(H, dtype=np.float32)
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
me.polygons.foreach_set("loop_total", np.full(len(q), 4, np.int32))
me.update(); me.validate()
me.polygons.foreach_set("use_smooth", np.ones(len(q), bool))
ob = bpy.data.objects.new("relieve", me)
sc.collection.objects.link(ob)

mat = bpy.data.materials.new("mate")
mat.use_nodes = True
b = mat.node_tree.nodes["Principled BSDF"]
b.inputs["Base Color"].default_value = (0.8, 0.8, 0.8, 1)
b.inputs["Roughness"].default_value = 1.0
for k in ("Specular IOR Level", "Specular"):
    if k in b.inputs:
        b.inputs[k].default_value = 0.0
ob.data.materials.append(mat)

# Sol
sol = bpy.data.lights.new("sol", "SUN")
sol.energy = 3.0
sol.angle = math.radians(diam)
so = bpy.data.objects.new("sol", sol)
sc.collection.objects.link(so)
# Dirección: la luz viene DESDE el azimut (315 = noroeste), elevación sobre el horizonte
# El sol apunta a -Z local; inclinar en X lo hace viajar hacia el norte; girar en Z lo orienta.
# Viaja hacia azimut+180, o sea que la luz llega DESDE el azimut.
so.rotation_euler = (math.radians(90 - el), 0, math.radians(-(az + 180)))

# Cielo suave para rellenar sombras
w = bpy.data.worlds.new("cielo"); sc.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (1, 1, 1, 1)
w.node_tree.nodes["Background"].inputs["Strength"].default_value = cielo

# Cámara ortográfica cenital que encuadra la imagen exacta
cd = bpy.data.cameras.new("cam"); cd.type = "ORTHO"
cd.ortho_scale = max(W, H)
cd.clip_end = 100000
co = bpy.data.objects.new("cam", cd); co.location = (0, 0, 5000)
sc.collection.objects.link(co); sc.camera = co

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
# Dos pases en gris lineal: sol solo y cielo solo (se mezclan en 05_componer.py)
sc.view_settings.view_transform = "Standard"
fondo = w.node_tree.nodes["Background"].inputs["Strength"]
fondo.default_value = 0.0
sc.render.filepath = out + "_sol.png"
bpy.ops.render.render(write_still=True)
sol.energy = 0.0
fondo.default_value = 1.0
sc.render.filepath = out + "_cielo.png"
bpy.ops.render.render(write_still=True)
print("OK", out, W, H)
