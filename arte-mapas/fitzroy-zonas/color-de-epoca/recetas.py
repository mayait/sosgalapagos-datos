# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""FitzRoy por zonas · color de época: los cinco pósters (zona, papel, título) y la receta de color de cada uno.

Los colores son pigmentos de la época, dados por el tono que dejan sobre papel blanco a densidad 1. Las cajas van
en px del escaneo de 5793 × 7828; las medidas, en mm de la lámina.
"""
import numpy as np

from acuarela import ampliar, lin, suave

ANIL = (112, 142, 160)                  # añil con una pizca de negro
PRUSIA = (84, 128, 142)                 # azul de Prusia lavado
OCRE = (228, 194, 134)
GUTAGAMBA = (232, 200, 116)
VERDE = (154, 164, 116)                  # verde vejiga
SIENA = (200, 136, 100)                  # siena tostada
SOMBRA = (132, 98, 74)                  # tierra de sombra
CARMIN = (206, 122, 112)
BERMELLON = (214, 112, 78)


def lavado_de_mar(c, pigmento, fuerza, capas=((0.45, 0.0), (0.55, 46.0), (0.75, 19.0), (1.0, 5.5)), semilla=100):
    """El mar por capas: una aguada general y otras cada vez más estrechas contra la costa, con la orilla de fuera deshecha."""
    P, mar, dentro = c["P"], c["mar"], c["dentro"]
    borde = suave(dentro + 0.04 * P.n(2.5, semilla + 90), -0.20, -0.05)      # nunca pasa del recuadro
    for k, (d, hasta) in enumerate(capas):
        s = np.minimum(mar + 0.15, dentro + 0.25)
        if hasta:
            # ondas largas y bajas: si cambian más deprisa que la distancia a la costa, salen manchas sueltas como islotes
            onda = hasta * (1 + 0.16 * P.n(130.0, semilla + 40 + k)) + min(0.20 * hasta, 3.6) * P.n(46.0, semilla + 60 + k)
            onda = onda + min(0.10 * hasta, 0.6) * P.n(11.0, semilla + 50 + k)
            s = np.minimum(s, onda - mar)
        m = P.mancha(s, semilla + 10 * k, orilla=0.42 if hasta else 0.6, perdida=(2.2 if hasta > 30 else 1.02) if hasta else 0.12,
                     ancho_perdida=0.62 * hasta + 1.0, marea=0.13, grano=0.17)
        P.dar(m * d * fuerza * borde, pigmento)


def tierra_por_alturas(c, fuerza=1.0, semilla=300):
    """Ocre en la orilla, verde apagado en las laderas, siena y sombra en las cumbres: lo decide la cota real."""
    P = c["P"]
    z = c["z"] * (1 + 0.16 * P.n(9.0, semilla)) + 45 * P.n(14.0, semilla + 1) + 18 * P.n(3.0, semilla + 2)
    s = np.minimum(-c["mar"] + 0.10, c["dentro"] - 0.1)
    b = P.mancha(s, semilla + 10, orilla=0.55, perdida=0.10, marea=0.20, grano=0.17)
    w_o = 1 - 0.60 * suave(z, 120, 480)
    w_v = suave(z, 70, 420) * (1 - 0.75 * suave(z, 600, 1100))
    w_s = suave(z, 600, 1150)
    w_u = suave(z, 1080, 1450)
    P.dar(b * w_o * 0.95 * fuerza, OCRE)
    P.dar(b * w_v * 1.05 * fuerza, VERDE)
    P.dar(b * w_s * 0.80 * fuerza, SIENA)
    P.dar(b * w_u * 0.35 * fuerza, SOMBRA)


def filete(c, pigmento, fuerza, ancho=1.5, semilla=500, dentro=True):
    """El filete de color que repasa la costa, a pincel: carga y descarga a lo largo de la línea."""
    P = c["P"]
    s = -c["mar"] if dentro else c["mar"]
    an = ancho * (1 + 0.22 * P.n(12.0, semilla + 7))
    m = P.mancha(np.minimum(np.minimum(s + 0.2, an - s), c["dentro"] - 0.1), semilla, temblor=0.20, orilla=0.35, perdida=0.30,
                 ancho_perdida=1.1, marea=0.30)
    P.dar(m * fuerza, pigmento)


def clasica(c):
    lavado_de_mar(c, ANIL, 0.34)
    tierra_por_alturas(c, 0.62)
    filete(c, CARMIN, 0.55, 1.6)


def solo_mar(c):
    lavado_de_mar(c, PRUSIA, 0.40, capas=((0.55, 0.0), (0.45, 90.0), (0.6, 44.0), (0.7, 18.0), (0.9, 5.0)))


def dos_tintas(c):
    """Segunda plancha: un solo bermellón plano, corrido 0,6 mm. Tinta grasa: cubre parejo, con algo de calvas."""
    P, po = c["P"], c["poster"]
    dx, dy = 0.62 / po.mmpx, -0.38 / po.mmpx
    mar = ampliar(po.mar, c["yz"] - dy, c["xz"] - dx)
    s = np.minimum(-mar - 0.05, c["dentro"] + 0.1)
    m = suave(s + 0.03 * P.n(0.8, 700), -0.05, 0.07)
    reb = 1 + 0.16 * np.exp(-((s - 0.16) / 0.12) ** 2)
    sal = suave(P.h * 0.55 + 0.75 * P.n(0.55, 701) + 0.30 * P.n(5.0, 702), 1.75, 2.5)
    P.dar(m * reb * (0.92 + 0.05 * P.n(20.0, 703) - 0.05 * P.h) * (1 - 0.6 * sal), BERMELLON)


def papel_azul(c):
    """Sobre papel azul el color lo pone el papel: solo una aguada de añil que hunde el mar junto a la costa."""
    lavado_de_mar(c, (120, 140, 158), 0.30, capas=((1.0, 26.0), (1.0, 9.0)), semilla=800)


def realce_blanco(c, col, tono):
    """Realces de gouache blanco en las laderas al sol, a pincel casi seco, como en los dibujos sobre papel azul."""
    P = c["P"]
    s = np.minimum(-c["mar"] - 0.2, c["dentro"] - 0.2)
    luz = suave(c["luz"] + 0.035 * P.n(2.2, 820) + 0.03 * P.n(8.0, 821), 0.99, 1.24)
    seco = np.clip(0.84 - 0.13 * P.h + 0.17 * P.trazos(9.0, 0.55, 822) + 0.08 * P.trazos(22.0, 1.6, 825), 0, 1)
    cub = np.clip(luz * seco * 0.78 + 0.13, 0, 0.88) * suave(s, 0, 0.35)
    orla = np.minimum(c["mar"] - 0.1, 1.25 + 0.35 * P.n(9.0, 823) - c["mar"])
    cub = np.maximum(cub, 0.52 * suave(np.minimum(orla, c["dentro"]), 0, 0.45) * np.clip(0.85 - 0.16 * P.h + 0.25 * P.n(6.0, 824), 0, 1))
    return col * (1 - cub[..., None]) + lin((240, 234, 220)) * cub[..., None]


# Un color por isla, como las cartas de atlas iluminadas: (x, y) del escaneo → pigmento.
POR_ISLA = [((1300, 4600), (228, 190, 112)), ((560, 4500), (208, 130, 104)), ((2330, 4200), (146, 172, 136)), ((3100, 4950), (214, 148, 128)),
            ((2425, 4970), (226, 190, 110)), ((2336, 4553), (206, 132, 104)), ((3780, 5510), (146, 172, 136)), ((4100, 4000), (228, 190, 112))]


def por_islas(c):
    P, po = c["P"], c["poster"]
    lavado_de_mar(c, ANIL, 0.26, capas=((0.9, 0.0), (1.0, 20.0), (1.2, 5.0)), semilla=600)
    iy, ix = np.clip(np.rint(c["yz"]).astype(int), 0, po.duena.shape[0] - 1), np.clip(np.rint(c["xz"]).astype(int), 0, po.duena.shape[1] - 1)
    d = po.duena[iy][:, ix]
    s = np.minimum(-c["mar"] + 0.10, c["dentro"] - 0.1)
    b = P.mancha(s, 610, orilla=0.55, perdida=0.10, marea=0.24, grano=0.18)
    f = P.mancha(np.minimum(s, 2.1 * (1 + 0.2 * P.n(12.0, 640)) + c["mar"]), 630, temblor=0.2, orilla=0.3, perdida=0.5, ancho_perdida=1.6)
    cen = np.array([(x - po.cz[0], y - po.cz[1]) for (x, y), _ in POR_ISLA], np.float32)
    for k in np.unique(d):
        cy, cx = po.centros[k - 1]
        pig = POR_ISLA[int(np.hypot(cen[:, 0] - cx, cen[:, 1] - cy).argmin())][1]
        P.dar(np.where(d == k, b * (0.50 + 0.15 * suave(c["z"], 100, 900)) + 0.62 * f, 0), pig)


A1V, A1H = (594.0, 841.0), (841.0, 594.0)
POSTERS = {
    "v1": dict(archivo="v1-isabela-aguada-clasica", tam="A1", hoja=A1V, caja=(160, 3078, 2400, 6200), ancho=466.0, arriba=58.0,
               papel=(238, 229, 210), aclarar=0.45, pintar=clasica, titulo="ISABELA Y FERNANDINA", huella=(13.0, 13.0, 66.0),
               sub="Albemarle y Narborough en la carta del capitán FitzRoy, H.M.S. Beagle, 1836",
               recortes={"tinta-sobre-relieve": (1560, 5420), "color-y-sombra": (700, 5750), "rotulo-y-cotas": (560, 4860)}),
    "v2": dict(archivo="v2-islas-del-norte-mar-de-prusia", tam="A1", hoja=A1H, caja=(1180, 2060, 4300, 3600), ancho=735.0, arriba=76.0,
               papel=(239, 231, 213), pintar=solo_mar, titulo="LAS ISLAS DEL NORTE", huella=(13.0, 13.0, 57.0), titulo_y=33.0, pie=24.0,
               sub="Pinta, Marchena y Genovesa en la carta del capitán FitzRoy, H.M.S. Beagle, 1836",
               recortes={"tinta-sobre-relieve": (2850, 2830), "color-del-mar": (1990, 3060), "rotulo-y-cotas": (2330, 2420)}),
    "v3": dict(archivo="v3-san-cristobal-dos-tintas", tam="A1", hoja=A1V, caja=(3545, 4790, 5650, 6965), ancho=486.0, arriba=112.0, edad=0.45, titulo_mm=15.0,
               papel=(238, 232, 218), pintar=dos_tintas, titulo="SAN CRISTÓBAL", titulo_rojo=(176, 70, 42), cartela=(3545, 6690, 4375, 6965),
               sub="Chatham, Hood y Barrington en la carta del capitán FitzRoy, H.M.S. Beagle, 1836", titulo_y=44.0,
               cartela_txt=[("San Cristóbal, Española y Santa Fe", 7.4, "CormorantGaramond-Italic.ttf", 0.1),
                            ("ESTAMPA A DOS TINTAS", 4.2, "CormorantGaramond-SemiBold.ttf", 0.9)],
               tinta=(30, 27, 26), huella=(13.0, 13.0, 78.0), sombra=(0.24, 0.20, 0.18),
               recortes={"tinta-sobre-relieve": (5060, 5560), "segunda-plancha": (3780, 5510), "rotulo-y-cotas": (4760, 5760)}),
    "v4": dict(archivo="v4-santa-cruz-papel-azul", tam="A1", hoja=A1V, caja=(1800, 3440, 3612, 5800), ancho=474.0, arriba=58.0,
               papel=(158, 174, 180), pintar=papel_azul, gouache=realce_blanco, titulo="SANTIAGO Y SANTA CRUZ", huella=(13.0, 13.0, 66.0),
               tinta=(26, 29, 36), sombra=(0.16, 0.19, 0.26), tono_edad=[1.3, 1.1, 0.9], edad=0.5, tela=0.35,
               luz_suave=1.3, sombra_lavada=0.30, aclarar=0.45,
               sub="James e Indefatigable en la carta del capitán FitzRoy, H.M.S. Beagle, 1836",
               recortes={"tinta-sobre-relieve": (3180, 5200), "realce-blanco": (3050, 5020), "rotulo-y-cotas": (2150, 4200)}),
    "v5": dict(archivo="v5-islas-de-poniente-iluminadas", tam="A1", hoja=A1H, caja=(160, 3078, 4050, 6200), ancho=588.0, arriba=38.0,
               papel=(240, 232, 214), aclarar=0.45, luz_suave=0.7, sombra_lavada=0.20, pintar=por_islas, titulo="ISLAS DE PONIENTE", titulo_mm=11.0, titulo_y=24.0, pie=19.0, huella=(11.0, 11.0, 42.0),
               sub="Cada isla con su color, en la carta del capitán FitzRoy, H.M.S. Beagle, 1836",
               recortes={"tinta-sobre-relieve": (1300, 4560), "color-y-sombra": (3300, 5200), "rotulo-y-cotas": (2230, 4170)}),
}
