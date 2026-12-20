# Autoría: Universidad San Francisco de Quito (USFQ) · SOS Galápagos · Julián Maya <jamaya@usfq.edu.ec>
# Licencia: Apache-2.0 (ver LICENSE y NOTICE en la raíz del repositorio).
"""Render de la pieza de madera en Blender (Cycles), a partir de las mismas capas que se cortan.

Lee salida/render/capa-NN.npz (mallas de 03_grabado.py), grabado.png y cantos.png.
Materiales procedurales: contrachapado de abedul, tinte azul por capa, canto quemado por el láser,
grabado que deja ver la madera cruda, marco de nogal.

Uso (siempre con el candado compartido y 4 hilos):
  /usr/bin/lockf -k /tmp/art-galapagos-blender.lock /Applications/Blender.app/Contents/MacOS/Blender -b -t 4 \
      -P 04_blender.py -- --vista frente --ancho 2000 --muestras 64 --salida salida/vistas/frente.png
Vistas: frente (ortográfica), trescuartos, pared.
Para la lámina grande: --tesela i,j,n,m reparte el cuadro en n × m trozos y renderiza el (i, j).
"""
import argparse
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import comun as C  # noqa: E402

MM = 0.001
W, H = C.TABLERO
N = C.N_CAPAS
ALTO_PILA = N * C.GROSOR
MARCO_Z0, MARCO_Z1 = -8.0, ALTO_PILA + 7.0
FACTOR = 1.0
LUZ = [108.0, 14.0, 15.0, 0.20]
REAL = False            # --madera real: texturas fotográficas en vez de la veta de procedimiento


def lin(c):
    """sRGB (0-1) → lineal."""
    return tuple(((v / 12.92) if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in c) + (1.0,)


def hexlin(h):
    return lin(C.hex_rgb(h))


# ── Ayudas para nodos ───────────────────────────────────────────────────────
class Nodos:
    def __init__(self, mat):
        self.t = mat.node_tree
        self.n = self.t.nodes
        self.l = self.t.links

    def nodo(self, tipo, **props):
        n = self.n.new(tipo)
        for k, v in props.items():
            setattr(n, k, v)
        return n

    def une(self, a, b):
        self.l.new(a, b)

    def val(self, v):
        n = self.nodo("ShaderNodeValue")
        n.outputs[0].default_value = v
        return n.outputs[0]

    def mat(self, op, a, b=None, c=None):
        n = self.nodo("ShaderNodeMath", operation=op)
        for i, x in enumerate((a, b, c)):
            if x is None:
                continue
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            else:
                self.une(x, n.inputs[i])
        return n.outputs[0]

    def mezcla(self, f, a, b, modo="MIX"):
        n = self.nodo("ShaderNodeMix", data_type="RGBA", blend_type=modo)
        n.clamp_factor = True
        for i, x in ((0, f), (6, a), (7, b)):
            if isinstance(x, (int, float)):
                n.inputs[i].default_value = x
            elif isinstance(x, tuple):
                n.inputs[i].default_value = x
            else:
                self.une(x, n.inputs[i])
        return n.outputs[2]

    def rampa(self, f, paradas, interp="LINEAR"):
        n = self.nodo("ShaderNodeValToRGB")
        cr = n.color_ramp
        cr.interpolation = interp
        while len(cr.elements) < len(paradas):
            cr.elements.new(0.5)
        for e, (pos, col) in zip(cr.elements, paradas):
            e.position = pos
            e.color = col if isinstance(col, tuple) else (col, col, col, 1)
        self.une(f, n.inputs[0])
        return n.outputs[0]

    def ruido(self, vec, escala, detalle=4.0, rug=0.55, w=None):
        n = self.nodo("ShaderNodeTexNoise", noise_dimensions="4D" if w is not None else "3D")
        n.inputs["Scale"].default_value = escala
        n.inputs["Detail"].default_value = detalle
        n.inputs["Roughness"].default_value = rug
        if w is not None:
            n.inputs["W"].default_value = w
        self.une(vec, n.inputs["Vector"])
        return n.outputs[0]

    def mapa(self, vec, loc=(0, 0, 0), rot=(0, 0, 0), esc=(1, 1, 1)):
        n = self.nodo("ShaderNodeMapping")
        n.inputs["Location"].default_value = loc
        n.inputs["Rotation"].default_value = rot
        n.inputs["Scale"].default_value = esc
        self.une(vec, n.inputs["Vector"])
        return n.outputs[0]

    def imagen(self, ruta, vec, color=False, ext="EXTEND"):
        n = self.nodo("ShaderNodeTexImage", extension=ext, interpolation="Cubic")
        img = bpy.data.images.get(Path(ruta).name) or bpy.data.images.load(str(ruta))
        img.colorspace_settings.name = "sRGB" if color else "Non-Color"
        n.image = img
        self.une(vec, n.inputs["Vector"])
        return n.outputs[0]


def veta(nd, pos, semilla, giro=0.0, escala=1.0):
    """Valor 0-1 de la veta: bandas anchas onduladas + hebra fina + poro. La veta corre a lo largo de X."""
    p = nd.mapa(pos, loc=(semilla * 3.1, semilla * 1.7, semilla * 0.37), rot=(0, 0, giro))
    onda = nd.ruido(p, 2.2 * escala, 2.0, 0.5)
    sep = nd.nodo("ShaderNodeSeparateXYZ")
    nd.une(p, sep.inputs[0])
    y = nd.mat("ADD", sep.outputs[1], nd.mat("MULTIPLY", onda, 0.035 / escala))
    comb = nd.nodo("ShaderNodeCombineXYZ")
    nd.une(sep.outputs[0], comb.inputs[0])
    nd.une(y, comb.inputs[1])
    nd.une(sep.outputs[2], comb.inputs[2])
    q = comb.outputs[0]
    ancha = nd.ruido(nd.mapa(q, esc=(1.6, 34, 1)), 4.0 * escala, 3.0, 0.5)
    media = nd.ruido(nd.mapa(q, esc=(3.0, 160, 1)), 6.0 * escala, 4.0, 0.6)
    fina = nd.ruido(nd.mapa(q, esc=(14.0, 900, 1)), 9.0 * escala, 3.0, 0.65)
    # aguas del desenrollo: bandas anchas y sinuosas, como en el abedul cortado a la plana
    onda2 = nd.nodo("ShaderNodeTexWave", wave_type="BANDS", bands_direction="Y", wave_profile="SIN")
    onda2.inputs["Scale"].default_value = 7.0 * escala
    onda2.inputs["Distortion"].default_value = 9.0
    onda2.inputs["Detail"].default_value = 3.5
    onda2.inputs["Detail Scale"].default_value = 0.6
    nd.une(nd.mapa(q, esc=(0.16, 1.0, 1.0)), onda2.inputs["Vector"])
    aguas = onda2.outputs[0]
    v = nd.mat("ADD", nd.mat("MULTIPLY", ancha, 0.42), nd.mat("ADD", nd.mat("MULTIPLY", media, 0.30), nd.mat("ADD", nd.mat("MULTIPLY", fina, 0.18), nd.mat("MULTIPLY", aguas, 0.10))))
    return v, fina


def material_capa(k, texturas):
    mat = bpy.data.materials.new(f"capa-{k + 1:02d}")
    mat.use_nodes = True
    nd = Nodos(mat)
    nd.n.clear()
    salida = nd.nodo("ShaderNodeOutputMaterial")
    bsdf = nd.nodo("ShaderNodeBsdfPrincipled")
    nd.une(bsdf.outputs[0], salida.inputs[0])
    geo = nd.nodo("ShaderNodeNewGeometry")
    pos = geo.outputs["Position"]

    v, fina = veta(nd, pos, semilla=k + 1.0, giro=math.radians((k * 37) % 7 - 3) * 0.4)
    clara, oscura = lin((0.83, 0.735, 0.585)), lin((0.66, 0.535, 0.385))
    madera = nd.rampa(v, [(0.33, oscura), (0.47, lin((0.77, 0.66, 0.50))), (0.64, clara)])
    if C.TINTES[k]:
        tinte = hexlin(C.TINTES[k])
        gris = nd.rampa(v, [(0.25, 0.66), (0.5, 0.92), (0.75, 1.14)])
        cara = nd.mezcla(1.0, tinte, gris, "MULTIPLY")
        if k >= N - 3:      # sobre los dos tintes más claros el grabado se lee oscuro (madera tostada)
            tinta_grabado = nd.mezcla(1.0, lin((0.36, 0.20, 0.10)), madera, "MULTIPLY")
        else:               # sobre los oscuros, claro: el láser levanta el tinte y asoma la madera cruda
            tinta_grabado = nd.mezcla(0.5, lin((0.90, 0.74, 0.50)), madera)
    else:
        cara = madera
        tinta_grabado = nd.mezcla(0.55, lin((0.23, 0.12, 0.055)), nd.mezcla(1.0, lin((0.23, 0.12, 0.055)), madera, "MULTIPLY"))

    # texturas ancladas al tablero
    uv = nd.mapa(pos, loc=(0.5, 0.5, 0), esc=(1 / (W * MM), 1 / (H * MM), 1))
    grab = nd.imagen(texturas / "grabado.png", uv)                  # 1 = madera intacta, 0 = grabado
    f_grab = nd.mat("SUBTRACT", 1.0, grab)
    canto_d = nd.imagen(texturas / "cantos.png", uv)                # 0 en el canto … 1 a 2 mm
    ahumado = nd.rampa(canto_d, [(0.0, 0.55), (0.12, 0.22), (0.38, 0.0)])
    cara = nd.mezcla(ahumado, cara, nd.mezcla(1.0, cara, lin((0.30, 0.17, 0.08)), "MULTIPLY"))
    cara = nd.mezcla(f_grab, cara, tinta_grabado)

    # canto: carbón del láser con las chapas apenas insinuadas
    sep = nd.nodo("ShaderNodeSeparateXYZ")
    nd.une(pos, sep.inputs[0])
    chapas = nd.mat("SINE", nd.mat("MULTIPLY", sep.outputs[2], 2 * math.pi / (1.0 * MM)))
    quemado = nd.ruido(pos, 900.0, 3.0, 0.6)
    canto = nd.mezcla(nd.mat("ADD", nd.mat("MULTIPLY", chapas, 0.18), quemado), lin((0.045, 0.026, 0.016)), lin((0.17, 0.095, 0.05)))

    sepn = nd.nodo("ShaderNodeSeparateXYZ")
    nd.une(geo.outputs["Normal"], sepn.inputs[0])
    es_cara = nd.mat("GREATER_THAN", nd.mat("ABSOLUTE", sepn.outputs[2]), 0.5)
    nd.une(nd.mezcla(es_cara, canto, cara), bsdf.inputs["Base Color"])
    rug = nd.mat("ADD", 0.62 if C.TINTES[k] else 0.55, nd.mat("MULTIPLY", f_grab, 0.3))
    nd.une(nd.mat("ADD", rug, nd.mat("MULTIPLY", nd.mat("SUBTRACT", 1.0, es_cara), 0.3)), bsdf.inputs["Roughness"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.22 if C.TINTES[k] else 0.32

    # relieve: hebra de la madera + surco del grabado, y arista matada
    b1 = nd.nodo("ShaderNodeBump")
    b1.inputs["Strength"].default_value = 0.10
    b1.inputs["Distance"].default_value = 0.05 * MM
    nd.une(fina, b1.inputs["Height"])
    b2 = nd.nodo("ShaderNodeBump")
    b2.inputs["Strength"].default_value = 0.9
    b2.inputs["Distance"].default_value = 0.22 * MM
    nd.une(grab, b2.inputs["Height"])
    nd.une(b1.outputs[0], b2.inputs["Normal"])
    nd.une(b2.outputs[0], bsdf.inputs["Normal"])
    return mat


# ── Madera fotográfica (--madera real) ──────────────────────────────────────
# Texturas CC0 de ambientCG (01_descargar.py las baja a geodatos/descargas/mapa-madera/texturas/).
# clave: (carpeta, resolución, metros de pieza que cubre la foto (ancho, alto), luminancia media lineal del color)
# Wood095 mide 16 384 × 8192 px: a 1,2 m de ancho da 13,7 px por mm y cubre el tablero entero sin repetirse.
MADERA = {"clara": ("Wood095", "16K", (1.20, 0.60), 0.381), "marco": ("Wood067", "8K", (0.28, 0.28), 0.020)}
MEDIA_ABEDUL = 0.477   # luminancia media de Wood095 ya aclarada (ver material_capa_real)
GIRO_VETA = {"clara": 0.0, "marco": 0.0}      # 90° si la veta de la foto corre a lo alto


def tex_madera(nd, clave, vec):
    """Color, rugosidad y normal de la foto, repetidos sin costura."""
    carpeta, res = MADERA[clave][:2]
    base = str(C.DESCARGAS / "texturas" / carpeta / f"{carpeta}_{res}-JPG_")
    return (nd.imagen(base + "Color.jpg", vec, color=True, ext="REPEAT"),
            nd.imagen(base + "Roughness.jpg", vec, ext="REPEAT"),
            nd.imagen(base + "NormalGL.jpg", vec, ext="REPEAT"))


def tinte_real(k):
    """El tinte del tablero, algo menos saturado y con una diferencia leve de tono y de valor entre tableros."""
    import colorsys
    h, sat, v = colorsys.rgb_to_hsv(*C.hex_rgb(C.TINTES[k]))
    dv = (0.04, -0.035, 0.03, -0.04, 0.035, -0.03, 0.04, -0.02)[k % 8]
    dh = (0.006, -0.008, 0.004, -0.006, 0.008, -0.004, 0.006, -0.007)[k % 8]
    return lin(colorsys.hsv_to_rgb((h + dh) % 1.0, sat * 0.80, min(1.0, v * (1 + dv))))


def material_capa_real(k, texturas):
    """Contrachapado con foto de madera: la veta y el poro se ven a través del tinte; canto tostado por el láser."""
    mat = bpy.data.materials.new(f"capa-{k + 1:02d}")
    mat.use_nodes = True
    nd = Nodos(mat)
    nd.n.clear()
    salida = nd.nodo("ShaderNodeOutputMaterial")
    bsdf = nd.nodo("ShaderNodeBsdfPrincipled")
    nd.une(bsdf.outputs[0], salida.inputs[0])
    geo = nd.nodo("ShaderNodeNewGeometry")
    pos = geo.outputs["Position"]

    # cada tablero sale de otro sitio de la chapa, y uno de cada dos va girado 180°
    lado, media = MADERA["clara"][2], MADERA["clara"][3]
    rng = np.random.default_rng(100 + k)
    vuelta = (k % 2 == 1)
    giro = GIRO_VETA["clara"] + (math.pi if vuelta else 0.0) + math.radians(rng.uniform(-1.5, 1.5))
    vec = nd.mapa(pos, loc=(rng.uniform(0, 1), rng.uniform(0, 1), 0), rot=(0, 0, giro), esc=(1 / lado[0], 1 / lado[1], 1))
    foto, rug_t, nor_t = tex_madera(nd, "clara", vec)
    bw = nd.nodo("ShaderNodeRGBToBW")
    nd.une(foto, bw.inputs[0])
    g = nd.mat("DIVIDE", bw.outputs[0], media)                       # veta normalizada, ≈ 1 de media
    # la foto es de un arce anaranjado: se aclara y se le baja el color hasta el tono del abedul
    hsv = nd.nodo("ShaderNodeHueSaturation")
    hsv.inputs["Hue"].default_value = 0.518                          # del rosado hacia el amarillo
    hsv.inputs["Saturation"].default_value = 0.72
    hsv.inputs["Value"].default_value = 1.08
    nd.une(foto, hsv.inputs["Color"])
    madera = hsv.outputs[0]
    madera_n = nd.mezcla(1.0, madera, (1 / MEDIA_ABEDUL, 1 / MEDIA_ABEDUL, 1 / MEDIA_ABEDUL, 1), "MULTIPLY")

    if C.TINTES[k]:
        tinte = tinte_real(k)
        # el tinte se queda más en el poro: la veta gana contraste; y la madera amarilla lo entibia un poco
        # (en los tintes claros, menos: si no, el aguamarina se va a gris)
        claro = k >= N - 3
        veta_t = nd.mat("POWER", g, 1.15 if claro else 1.7)
        cara = nd.mezcla(0.10 if claro else 0.32, nd.mezcla(1.0, tinte, veta_t, "MULTIPLY"), nd.mezcla(1.0, tinte, madera_n, "MULTIPLY"))
        mancha = nd.rampa(nd.ruido(pos, 5.5, 3.0, 0.5, w=float(k)), [(0.32, 0.90), (0.68, 1.07)])
        cara = nd.mezcla(1.0, cara, mancha, "MULTIPLY")              # el tinte nunca queda parejo
        if k >= N - 3:      # sobre los tintes claros el grabado se lee oscuro (madera tostada)
            tinta_grabado = nd.mezcla(1.0, lin((0.36, 0.20, 0.10)), madera_n, "MULTIPLY")
        else:               # sobre los oscuros, claro: el láser levanta el tinte y asoma la madera
            tinta_grabado = nd.mezcla(0.55, lin((0.95, 0.82, 0.60)), madera)
        hollin = lin((0.30, 0.22, 0.16)) if claro else lin((0.20, 0.15, 0.12))
    else:
        cara = madera
        osc = lin((0.20, 0.105, 0.05))
        tinta_grabado = nd.mezcla(0.6, osc, nd.mezcla(1.0, osc, madera_n, "MULTIPLY"))
        hollin = lin((0.34, 0.19, 0.09))

    # texturas ancladas al tablero
    uv = nd.mapa(pos, loc=(0.5, 0.5, 0), esc=(1 / (W * MM), 1 / (H * MM), 1))
    grab = nd.imagen(texturas / "grabado.png", uv)                  # 1 = madera intacta, 0 = grabado
    f_grab = nd.mat("SUBTRACT", 1.0, grab)
    canto_d = nd.imagen(texturas / "cantos.png", uv)                # 0 en el canto … 1 a 2 mm
    # halo tostado junto al corte, irregular como lo deja el humo del láser
    halo = nd.rampa(canto_d, [(0.0, 0.88), (0.10, 0.50), (0.30, 0.14), (0.60, 0.0)])
    irregular = nd.rampa(nd.ruido(pos, 330.0, 3.0, 0.6), [(0.25, 0.55), (0.75, 1.25)])
    ahumado = nd.mat("MINIMUM", nd.mat("MULTIPLY", halo, irregular), 1.0)
    cara = nd.mezcla(ahumado, cara, nd.mezcla(1.0, cara, hollin, "MULTIPLY"))
    cara = nd.mezcla(f_grab, cara, tinta_grabado)

    # canto: madera quemada por el láser, del marrón tostado al carbón, con las chapas a la vista
    sep = nd.nodo("ShaderNodeSeparateXYZ")
    nd.une(pos, sep.inputs[0])
    chapas = nd.mat("SINE", nd.mat("MULTIPLY", sep.outputs[2], 2 * math.pi / (1.0 * MM / FACTOR)))
    quemado = nd.ruido(pos, 700.0, 4.0, 0.65)
    vetas_canto = nd.ruido(nd.mapa(pos, esc=(1, 1, 14)), 160.0, 3.0, 0.6)
    f_canto = nd.mat("ADD", nd.mat("MULTIPLY", chapas, 0.20), nd.mat("ADD", nd.mat("MULTIPLY", quemado, 0.75), nd.mat("MULTIPLY", vetas_canto, 0.35)))
    canto = nd.rampa(f_canto, [(0.25, lin((0.028, 0.017, 0.011))), (0.60, lin((0.105, 0.058, 0.030))), (0.95, lin((0.26, 0.15, 0.075)))])

    sepn = nd.nodo("ShaderNodeSeparateXYZ")
    nd.une(geo.outputs["Normal"], sepn.inputs[0])
    es_cara = nd.mat("GREATER_THAN", nd.mat("ABSOLUTE", sepn.outputs[2]), 0.5)
    nd.une(nd.mezcla(es_cara, canto, cara), bsdf.inputs["Base Color"])
    rug = nd.mat("ADD", 0.30 if C.TINTES[k] else 0.27, nd.mat("MULTIPLY", rug_t, 0.48))
    rug = nd.mat("ADD", rug, nd.mat("MULTIPLY", f_grab, 0.25))
    nd.une(nd.mat("MINIMUM", nd.mat("ADD", rug, nd.mat("MULTIPLY", nd.mat("SUBTRACT", 1.0, es_cara), 0.35)), 1.0), bsdf.inputs["Roughness"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.30

    # relieve: el poro de la foto + el surco del grabado. La cara mira a +Z y la pieza está en el plano XY,
    # así que el mapa de normales (tangente) vale tal cual como normal de mundo; girado 180°, se invierten X e Y.
    if vuelta:
        sc = nd.nodo("ShaderNodeSeparateColor")
        nd.une(nor_t, sc.inputs[0])
        cc = nd.nodo("ShaderNodeCombineColor")
        nd.une(nd.mat("SUBTRACT", 1.0, sc.outputs[0]), cc.inputs[0])
        nd.une(nd.mat("SUBTRACT", 1.0, sc.outputs[1]), cc.inputs[1])
        nd.une(sc.outputs[2], cc.inputs[2])
        nor_t = cc.outputs[0]
    nm = nd.nodo("ShaderNodeNormalMap", space="WORLD")
    nd.une(nor_t, nm.inputs["Color"])
    nd.une(nd.mat("MULTIPLY", es_cara, 0.22), nm.inputs["Strength"])      # lijado fino: el poro apenas se nota
    b2 = nd.nodo("ShaderNodeBump")
    b2.inputs["Strength"].default_value = 0.9
    b2.inputs["Distance"].default_value = 0.22 * MM
    nd.une(grab, b2.inputs["Height"])
    nd.une(nm.outputs[0], b2.inputs["Normal"])
    nd.une(b2.outputs[0], bsdf.inputs["Normal"])
    return mat


def material_marco_real():
    """Marco con foto de madera oscura; cada listón toma otro trozo de la tabla."""
    mat = bpy.data.materials.new("marco")
    mat.use_nodes = True
    nd = Nodos(mat)
    nd.n.clear()
    salida = nd.nodo("ShaderNodeOutputMaterial")
    bsdf = nd.nodo("ShaderNodeBsdfPrincipled")
    nd.une(bsdf.outputs[0], salida.inputs[0])
    tc = nd.nodo("ShaderNodeTexCoord")
    info = nd.nodo("ShaderNodeObjectInfo")
    lado = MADERA["marco"][2]
    des = nd.nodo("ShaderNodeCombineXYZ")
    nd.une(nd.mat("MULTIPLY", info.outputs["Random"], 7.31), des.inputs[0])
    nd.une(nd.mat("MULTIPLY", info.outputs["Random"], 3.17), des.inputs[1])
    suma = nd.nodo("ShaderNodeVectorMath", operation="ADD")
    nd.une(nd.mapa(tc.outputs["Object"], rot=(0, 0, GIRO_VETA["marco"]), esc=(1 / lado[0], 1 / lado[1], 1)), suma.inputs[0])
    nd.une(des.outputs[0], suma.inputs[1])
    foto, rug_t, _ = tex_madera(nd, "marco", suma.outputs[0])
    # la foto es casi negra: se sube hasta un nogal y se le quita algo de rojo
    hsv = nd.nodo("ShaderNodeHueSaturation")
    hsv.inputs["Saturation"].default_value = 0.78
    hsv.inputs["Value"].default_value = 2.3
    nd.une(foto, hsv.inputs["Color"])
    color = hsv.outputs[0]
    nd.une(color, bsdf.inputs["Base Color"])
    nd.une(nd.mat("ADD", 0.28, nd.mat("MULTIPLY", rug_t, 0.5)), bsdf.inputs["Roughness"])
    bsdf.inputs["Specular IOR Level"].default_value = 0.35
    bisel = nd.nodo("ShaderNodeBevel", samples=4)
    bisel.inputs["Radius"].default_value = 0.8 * MM
    bw = nd.nodo("ShaderNodeRGBToBW")
    nd.une(color, bw.inputs[0])
    b = nd.nodo("ShaderNodeBump")
    b.inputs["Strength"].default_value = 0.25
    b.inputs["Distance"].default_value = 0.08 * MM
    nd.une(bw.outputs[0], b.inputs["Height"])
    nd.une(bisel.outputs[0], b.inputs["Normal"])
    nd.une(b.outputs[0], bsdf.inputs["Normal"])
    return mat


def material_marco():
    mat = bpy.data.materials.new("marco")
    mat.use_nodes = True
    nd = Nodos(mat)
    nd.n.clear()
    salida = nd.nodo("ShaderNodeOutputMaterial")
    bsdf = nd.nodo("ShaderNodeBsdfPrincipled")
    nd.une(bsdf.outputs[0], salida.inputs[0])
    tc = nd.nodo("ShaderNodeTexCoord")
    v, fina = veta(nd, tc.outputs["Object"], semilla=23.0, escala=1.6)
    color = nd.rampa(v, [(0.28, lin((0.13, 0.08, 0.05))), (0.5, lin((0.23, 0.145, 0.09))), (0.72, lin((0.33, 0.215, 0.135)))])
    nd.une(color, bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.62
    bsdf.inputs["Specular IOR Level"].default_value = 0.3
    bisel = nd.nodo("ShaderNodeBevel", samples=4)
    bisel.inputs["Radius"].default_value = 0.8 * MM
    b = nd.nodo("ShaderNodeBump")
    b.inputs["Strength"].default_value = 0.25
    b.inputs["Distance"].default_value = 0.12 * MM
    nd.une(fina, b.inputs["Height"])
    nd.une(bisel.outputs[0], b.inputs["Normal"])
    nd.une(b.outputs[0], bsdf.inputs["Normal"])
    return mat


def material_liso(nombre, color, rug=0.9, grano=0.0):
    mat = bpy.data.materials.new(nombre)
    mat.use_nodes = True
    nd = Nodos(mat)
    bsdf = nd.n["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = lin(color)
    bsdf.inputs["Roughness"].default_value = rug
    if grano:
        geo = nd.nodo("ShaderNodeNewGeometry")
        r = nd.ruido(geo.outputs["Position"], 260.0, 5.0, 0.7)
        b = nd.nodo("ShaderNodeBump")
        b.inputs["Strength"].default_value = grano
        b.inputs["Distance"].default_value = 0.4 * MM
        nd.une(r, b.inputs["Height"])
        nd.une(b.outputs[0], bsdf.inputs["Normal"])
        m = nd.ruido(geo.outputs["Position"], 3.0, 3.0, 0.5)
        nd.une(nd.mezcla(nd.mat("MULTIPLY", m, 0.5), lin(color), lin(tuple(c * 0.94 for c in color))), bsdf.inputs["Base Color"])
    return mat


# ── Geometría ───────────────────────────────────────────────────────────────
def malla(nombre, v, t, mat, normales=None):
    me = bpy.data.meshes.new(nombre)
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", np.asarray(v, "float32").ravel())
    me.loops.add(t.size)
    me.loops.foreach_set("vertex_index", np.asarray(t, "int32").ravel())
    me.polygons.add(len(t))
    me.polygons.foreach_set("loop_start", np.arange(0, t.size, 3, dtype="int32"))
    me.polygons.foreach_set("loop_total", np.full(len(t), 3, "int32"))
    me.update(calc_edges=True)
    if normales is not None:
        me.polygons.foreach_set("use_smooth", np.ones(len(t), bool))
        me.normals_split_custom_set_from_vertices(np.asarray(normales, "float32"))
    ob = bpy.data.objects.new(nombre, me)
    bpy.context.scene.collection.objects.link(ob)
    me.materials.append(mat)
    return ob


def caja(nombre, x0, y0, z0, x1, y1, z1, mat):
    v = np.array([(x, y, z) for z in (z0, z1) for y in (y0, y1) for x in (x0, x1)], "float32") * MM
    q = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    t = np.array([tri for a, b, c, d in q for tri in ((a, b, c), (a, c, d))], "int32")
    return malla(nombre, v, t, mat)


def pieza(texturas):
    """Capas + marco, centrados en el origen, con el fondo de la pila en z = 0."""
    for k in range(N):
        d = np.load(texturas / f"capa-{k + 1:02d}.npz")
        v = d["v"].copy()
        v[:, 2] /= FACTOR
        v[:, 0] -= W / 2
        v[:, 1] -= H / 2
        malla(f"capa-{k + 1:02d}", v * MM, d["t"], (material_capa_real if REAL else material_capa)(k, texturas), d["n"])
    # marco a inglete: cuatro listones con la veta a lo largo
    mm = material_marco_real() if REAL else material_marco()
    ex, ey = C.MARCO_EXT[0] / 2, C.MARCO_EXT[1] / 2
    c = C.MARCO_CARA
    for i, (a, b) in enumerate([((-ex, -ey), (ex, -ey)), ((ex, -ey), (ex, ey)), ((ex, ey), (-ex, ey)), ((-ex, ey), (-ex, -ey))]):
        a, b = Vector((*a, 0)), Vector((*b, 0))
        dire = (b - a).normalized()
        dentro = Vector((-dire.y, dire.x, 0))
        base = [a, b, b - dire * c + dentro * c, a + dire * c + dentro * c]
        v = np.array([(p.x, p.y, z) for z in (MARCO_Z0, MARCO_Z1) for p in base], "float32") * MM
        q = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        t = np.array([tri for p0, p1, p2, p3 in q for tri in ((p0, p1, p2), (p0, p2, p3))], "int32")
        ob = malla(f"marco-{i}", v, t, mm)
        # la textura usa coordenadas de objeto: giro el objeto, no la malla, para que la veta siga al listón
        ang = math.atan2(dire.y, dire.x)
        ob.data.transform(__import__("mathutils").Matrix.Rotation(-ang, 4, "Z"))
        ob.rotation_euler = (0, 0, ang)
        ob.location = (0, 0, 0)
    # trasera que tapa las ranuras de los pasadores
    caja("trasera", -W / 2, -H / 2, -3.0, W / 2, H / 2, 0.0, material_liso("trasera", (0.05, 0.04, 0.035)))


def revolucion(nombre, perfil, mat, pasos=64, centro=(0, 0, 0)):
    """Sólido de revolución alrededor del eje «y» (vertical). perfil = [(radio, altura), …] en mm."""
    v, t = [], []
    for r, h in perfil:
        for i in range(pasos):
            a = 2 * math.pi * i / pasos
            v.append((centro[0] + r * math.cos(a), centro[1] + h, centro[2] + r * math.sin(a)))
    for j in range(len(perfil) - 1):
        for i in range(pasos):
            a, b = j * pasos + i, j * pasos + (i + 1) % pasos
            c, d = a + pasos, b + pasos
            t += [(a, c, b), (b, c, d)]
    ob = malla(nombre, np.array(v, "float32") * MM, np.array(t, "int32"), mat)
    ob.data.polygons.foreach_set("use_smooth", np.ones(len(t), bool))
    return ob


def ambiente():
    """Un rincón sobrio: repisa de roble bajo la pieza, jarrón de cerámica, libros y un cuenco."""
    roble = bpy.data.materials.new("roble")
    roble.use_nodes = True
    nd = Nodos(roble)
    bsdf = nd.n["Principled BSDF"]
    tc = nd.nodo("ShaderNodeTexCoord")
    v, fina = veta(nd, tc.outputs["Object"], semilla=41.0, escala=1.2)
    nd.une(nd.rampa(v, [(0.28, lin((0.42, 0.30, 0.19))), (0.5, lin((0.58, 0.44, 0.29))), (0.72, lin((0.68, 0.54, 0.37)))]), bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.5
    y_rep = -C.MARCO_EXT[1] / 2 - 330.0                     # cara superior de la repisa
    caja("repisa", -880, y_rep - 42, MARCO_Z0, 760, y_rep, MARCO_Z0 + 300, roble)

    ceramica = material_liso("ceramica", (0.83, 0.80, 0.74), 0.55, grano=0.05)
    perfil = [(0, 0), (48, 0), (62, 14), (78, 60), (84, 110), (76, 165), (52, 215), (33, 240), (30, 262), (36, 272), (31, 272), (26, 262), (28, 240), (0, 236)]
    revolucion("jarron", perfil, ceramica, centro=(-660, y_rep, MARCO_Z0 + 150))
    tallo = material_liso("tallo", (0.36, 0.29, 0.20), 0.8)
    rng = np.random.default_rng(7)
    for i in range(7):
        cu = bpy.data.curves.new(f"tallo-{i}", "CURVE")
        cu.dimensions = "3D"
        cu.bevel_depth = 0.0016
        sp = cu.splines.new("BEZIER")
        sp.bezier_points.add(2)
        x0, z0 = -660 + rng.uniform(-8, 8), MARCO_Z0 + 150 + rng.uniform(-8, 8)
        dx, dz, alto = rng.uniform(-190, 110), rng.uniform(-30, 80), rng.uniform(250, 430)
        pts = [(x0, y_rep + 120, z0), (x0 + dx * 0.35, y_rep + 270 + alto * 0.35, z0 + dz * 0.4), (x0 + dx, y_rep + 270 + alto, z0 + dz)]
        for bp, p in zip(sp.bezier_points, pts):
            bp.co = Vector(p) * MM
            bp.handle_left_type = bp.handle_right_type = "AUTO"
        ob = bpy.data.objects.new(f"tallo-{i}", cu)
        ob.data.materials.append(tallo)
        bpy.context.scene.collection.objects.link(ob)
        esp = material_liso(f"espiga-{i}", (0.74, 0.63, 0.44), 0.85)
        for u in range(9):
            f = 1 - u * 0.045
            q = Vector(pts[1]) * (1 - f) + Vector(pts[2]) * f
            q += Vector((rng.uniform(-9, 9), rng.uniform(-6, 6), rng.uniform(-9, 9)))
            revolucion(f"espiga-{i}-{u}", [(0, 0), (5.5, 7), (6.5, 16), (3, 27), (0, 31)], esp, pasos=10, centro=tuple(q))

    for i, (col, ancho, fondo, alto, giro) in enumerate([((0.16, 0.24, 0.33), 250, 180, 30, 4), ((0.70, 0.66, 0.58), 235, 170, 24, -3), ((0.48, 0.24, 0.17), 215, 160, 20, 7)]):
        base = y_rep + sum(h for _, _, _, h, _ in [((0, 0, 0), 0, 0, 30, 0), ((0, 0, 0), 0, 0, 24, 0), ((0, 0, 0), 0, 0, 20, 0)][:i])
        ob = caja(f"libro-{i}", -ancho / 2, 0, -fondo / 2, ancho / 2, alto, fondo / 2, material_liso(f"tapa-{i}", col, 0.6, grano=0.05))
        ob.location = (0.40, base * MM, (MARCO_Z0 + 150) * MM)
        ob.rotation_euler = (0, math.radians(giro), 0)
        pag = caja(f"hojas-{i}", -ancho / 2 + 3, 3, -fondo / 2 + 4, ancho / 2 + 0.5, alto - 3, fondo / 2 + 0.5, material_liso(f"hojas-{i}", (0.90, 0.87, 0.80), 0.9))
        pag.location, pag.rotation_euler = ob.location, ob.rotation_euler
    laton = material_liso("laton", (0.72, 0.56, 0.30), 0.35)
    laton.node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value = 1.0
    revolucion("cuenco", [(0, 3), (30, 0), (52, 14), (62, 38), (59, 38), (49, 16), (29, 4), (0, 6)], laton, centro=(400, y_rep + 74, MARCO_Z0 + 150))


def orientar(ob, pos, hacia, arriba=(0, 1, 0)):
    """Apunta el objeto (su −Z) hacia un punto, con «y» del mundo como arriba: la pieza cuelga en el plano XY."""
    from mathutils import Matrix
    f = (Vector(hacia) - Vector(pos)).normalized()
    der = f.cross(Vector(arriba))
    if der.length < 1e-6:
        der = Vector((1, 0, 0))
    der.normalize()
    up = der.cross(f)
    ob.location = pos
    ob.rotation_euler = Matrix((der, up, -f)).transposed().to_euler()


def luz_area(nombre, pos, tam, potencia, color=(1, 1, 1), hacia=(0, 0, 0), alto=None):
    l = bpy.data.lights.new(nombre, "AREA")
    l.shape = "DISK" if alto is None else "RECTANGLE"
    l.size = tam
    if alto is not None:
        l.size_y = alto
    l.energy = potencia
    l.color = color
    ob = bpy.data.objects.new(nombre, l)
    orientar(ob, pos, hacia)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def camara(nombre, pos, hacia, orto=None, lente=70):
    cam = bpy.data.cameras.new(nombre)
    ob = bpy.data.objects.new(nombre, cam)
    orientar(ob, pos, hacia)
    if orto:
        cam.type = "ORTHO"
        cam.ortho_scale = orto
    else:
        cam.lens = lente
    cam.clip_start, cam.clip_end = 0.01, 50
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.scene.camera = ob
    return ob


def mundo(fuerza, color=(1.0, 0.97, 0.93)):
    w = bpy.data.worlds.new("mundo")
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (*color, 1)
    bg.inputs[1].default_value = fuerza
    bpy.context.scene.world = w


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vista", default="frente")
    ap.add_argument("--ancho", type=int, default=2000)
    ap.add_argument("--muestras", type=int, default=64)
    ap.add_argument("--salida", default=str(C.SALIDA / "vistas" / "frente.png"))
    ap.add_argument("--texturas", default=str(C.SALIDA / "render"))
    ap.add_argument("--margen", type=float, default=0.06, help="aire alrededor de la pieza en la vista de frente (fracción)")
    ap.add_argument("--tesela", default="", help="i,j,n,m: renderiza la tesela (i, j) de una rejilla n × m (j = 0 abajo)")
    ap.add_argument("--rejilla", default="", help="n,m: renderiza todas las teselas de la rejilla en un solo proceso")
    ap.add_argument("--primero", default="", help="con --rejilla: i,j de la tesela que se renderiza primero")
    ap.add_argument("--aspecto", type=float, default=0.75, help="alto / ancho del cuadro en la vista de frente (A apaisado: 0.7071)")
    ap.add_argument("--factor", type=float, default=1.0, help="0.5: la pieza reducida (texturas de salida/render-reducida)")
    ap.add_argument("--luz", default="108,14,15,0.20", help="con --madera real: potencia de clave, relleno, contra y mundo")
    ap.add_argument("--madera", default="procedural", choices=["procedural", "real"], help="real: fotos CC0 de madera y luz de estudio")
    a = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])

    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    try:
        pref = bpy.context.preferences.addons["cycles"].preferences
        pref.compute_device_type = "METAL"
        pref.get_devices()
        for dv in pref.devices:
            dv.use = dv.type == "METAL"
        cy.device = "GPU"
    except Exception as e:
        print("sin GPU:", e)
    cy.samples = a.muestras
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.02
    cy.use_denoising = True
    cy.use_auto_tile = False                # sin el búfer de teselas en disco: con el disco casi lleno, falla al escribirlo
    cy.max_bounces = 6
    cy.diffuse_bounces = 3
    cy.glossy_bounces = 3
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.look = "None"
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_depth = "16"
    sc.render.film_transparent = False

    global ALTO_PILA, MARCO_Z1, FACTOR, REAL
    REAL = a.madera == "real"
    global LUZ
    LUZ = [float(x) for x in a.luz.split(",")]
    FACTOR = a.factor                       # la reducida se dibuja al doble: sus 3 mm de tablero valen 6
    ALTO_PILA = N * C.GROSOR / FACTOR
    MARCO_Z1 = ALTO_PILA + 7.0
    pieza(Path(a.texturas))
    pared = material_liso("pared", (0.87, 0.86, 0.84) if a.vista != "pared" else (0.80, 0.79, 0.765), 0.92, grano=0.12)
    caja("pared", -4000, -3000, MARCO_Z0 - 20, 4000, 3000, MARCO_Z0, pared)

    # La pieza cuelga en el plano XY: «y» es arriba y «z» sale de la pared hacia quien mira.
    aspecto = a.aspecto
    if a.vista == "frente":
        ancho_m = C.MARCO_EXT[0] * MM * (1 + 2 * a.margen)
        camara("cam", (0, 0, 2.0), (0, 0, 0), orto=ancho_m)
        if REAL:
            # estudio: caja de luz grande y cercana, algo rasante (la sombra cambia de largo y de dureza a lo
            # ancho de la pieza), un relleno frío muy suave y un contra tenue que dobla algunas sombras
            luz_area("clave", (-1.25, 1.45, 1.45), 1.9, LUZ[0], (1.0, 0.962, 0.915), alto=1.3)
            luz_area("relleno", (1.5, -1.0, 1.7), 2.8, LUZ[1], (0.91, 0.95, 1.0))
            luz_area("contra", (1.15, 1.25, 0.95), 0.7, LUZ[2], (1.0, 0.95, 0.88), hacia=(0.1, 0.0, 0.0))
            mundo(LUZ[3])
        else:
            luz_area("clave", (-1.1, 1.3, 1.9), 1.6, 128, (1.0, 0.965, 0.92))
            luz_area("relleno", (1.4, -0.9, 1.6), 2.4, 22, (0.92, 0.95, 1.0))
            mundo(0.25)
    elif a.vista == "trescuartos":
        camara("cam", (1.03, -0.45, 1.33), (0.035, 0.0, 0.0), lente=50)
        luz_area("clave", (-1.3, 1.2, 1.5), 1.4, 125, (1.0, 0.965, 0.92))
        luz_area("relleno", (1.4, -0.9, 1.6), 2.4, 20, (0.92, 0.95, 1.0))
        mundo(0.22)
        aspecto = 2 / 3
    elif a.vista == "detalle":
        cam = camara("cam", (-0.03, -0.50, 0.20), (-0.085, -0.02, 0.012), lente=50)
        cam.data.dof.use_dof = True
        cam.data.dof.focus_distance = 0.42
        cam.data.dof.aperture_fstop = 5.6
        luz_area("clave", (-1.3, 1.2, 1.5), 1.4, 170, (1.0, 0.965, 0.92))
        luz_area("relleno", (1.4, -0.9, 1.6), 2.4, 20, (0.92, 0.95, 1.0))
        mundo(0.22)
        aspecto = 2 / 3
    elif a.vista == "pared":
        ambiente()
        camara("cam", (-0.42, -0.16, 2.28), (-0.035, -0.175, 0.0), lente=50)
        luz_area("ventana", (-2.6, 0.9, 1.9), 1.7, 250, (1.0, 0.955, 0.90), hacia=(0.1, -0.1, 0.0))
        luz_area("relleno", (1.8, 0.2, 2.2), 2.6, 30, (0.90, 0.94, 1.0))
        mundo(0.16)
        aspecto = 2 / 3
    sc.render.resolution_x = a.ancho
    sc.render.resolution_y = int(round(a.ancho * aspecto))
    sc.render.resolution_percentage = 100

    salida = Path(a.salida)
    if a.rejilla:
        # Todas las teselas en un solo proceso: las texturas de 16K se cargan una vez y el candado se pide una
        # sola vez. Salta las que ya existen, así que se puede retomar.
        n, m = (int(x) for x in a.rejilla.split(","))
        rx, ry, sol = sc.render.resolution_x, sc.render.resolution_y, 24
        tw, th = -(-rx // n), -(-ry // m)
        sc.render.use_border = True
        sc.render.use_crop_to_border = True
        salida.parent.mkdir(parents=True, exist_ok=True)
        orden = [(i, j) for j in range(m) for i in range(n)]
        if a.primero:                                         # la tesela que conviene revisar antes que el resto
            pi, pj = (int(x) for x in a.primero.split(","))
            orden.sort(key=lambda t: t != (pi, pj))
        for i, j in orden:
            if True:
                x0, x1 = max(0, i * tw - sol), min(rx, (i + 1) * tw + sol)
                y0, y1 = max(0, j * th - sol), min(ry, (j + 1) * th + sol)
                final = salida.with_name(f"{salida.stem}-x{x0:05d}-y{y0:05d}{salida.suffix}")
                if final.exists():
                    continue
                sc.render.border_min_x, sc.render.border_max_x = x0 / rx, x1 / rx
                sc.render.border_min_y, sc.render.border_max_y = y0 / ry, y1 / ry
                tmp = final.with_name("en-curso" + final.suffix)
                sc.render.filepath = str(tmp)
                bpy.ops.render.render(write_still=True)
                tmp.rename(final)
                print("tesela lista:", i, j, final.name, flush=True)
        print("escrito: rejilla completa")
        return
    if a.tesela:
        # Teselas con bordes en píxeles enteros y 24 px de solape; 06_lamina.py las une por su nombre.
        i, j, n, m = (int(x) for x in a.tesela.split(","))
        rx, ry, sol = sc.render.resolution_x, sc.render.resolution_y, 24
        tw, th = -(-rx // n), -(-ry // m)
        x0, x1 = max(0, i * tw - sol), min(rx, (i + 1) * tw + sol)
        y0, y1 = max(0, j * th - sol), min(ry, (j + 1) * th + sol)
        sc.render.use_border = True
        sc.render.use_crop_to_border = True
        sc.render.border_min_x, sc.render.border_max_x = x0 / rx, x1 / rx
        sc.render.border_min_y, sc.render.border_max_y = y0 / ry, y1 / ry
        salida = salida.with_name(f"{salida.stem}-x{x0:05d}-y{y0:05d}{salida.suffix}")
    salida.parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(salida)
    bpy.ops.render.render(write_still=True)
    print("escrito:", salida)


if __name__ == "__main__":
    main()
