# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Colección «ARTELÁPAGOS» — 20 pósters minimalistas ISO A + 20 tarjetas de historia de muro.

Cada póster (4961 × 7016 px, 300 DPI, ISO 1:sqrt(2), válido para A3/A2/A1/A0)
mantiene una dirección minimalista sobre papel blanco algodón (#FDFDFB), con
únicamente título icónico, isla/año y micro-crédito legal en inglés.

A su lado va una tarjeta pequeña de museo (1500 × 2100 px, 300 DPI, ~A6/5×7")
que cuenta la historia breve de la fotografía o lámina en inglés.

Todas las fuentes son REALES, verificadas visualmente y bajo licencia abierta
(Dominio público, CC0, CC BY o «No restrictions» — sin restricciones SA/NC).

Uso:
  geodatos/.venv/bin/python -I arte-fotos/crear_artelapagos_20.py
"""
import gc
from pathlib import Path
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy.ndimage import binary_closing, binary_fill_holes, gaussian_filter

Image.MAX_IMAGE_PIXELS = None

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

from componer_helpers import (  # noqa: E402
    DESCARGAS,
    SALIDAS,
    ajustar_cover,
    cargar_fuente,
    duotono,
    grano_papel,
    normalizar_contraste,
    texto_espaciado,
    tritono,
)

W, H = 4961, 7016
CW, CH = 1500, 2100  # Tarjeta de muro A6/5×7" (300 DPI ≈ 127 × 178 mm)

ART_SRC = DESCARGAS / "artelapagos"
MAPAS_CARTA = AQUI.parent / "arte-mapas" / "volcanes-del-oeste" / "descargas" / "carta1375_1953.jpg"
MAPAS_DEM = AQUI.parent / "arte-mapas" / "volcanes-del-oeste" / "trabajo" / "renders" / "vista_sol.npy"

OUT = SALIDAS / "artelapagos_20"
OUT_POSTERS = OUT / "posters"
OUT_CARDS = OUT / "cards"

WHITE = (253, 253, 251)
INK = (24, 25, 27)
MUTED = (128, 126, 122)
LIGHT_RULE = (212, 208, 200)


# ---------------------------------------------------------------------------
# Catálogo curado de 20 obras (todas con fuentes abiertas reales de Galápagos)
# ---------------------------------------------------------------------------
CATALOGO = [
    dict(
        id="A01", slug="isabela_calderas", island="ISABELA", title="VOLCANIC WEST",
        subtitle="ISABELA & FERNANDINA  ·  DEM", coords="00° 25' S  ·  91° 18' W",
        accent=(126, 88, 108), font="CormorantGaramond-SemiBold.ttf", size=202,
        credit="COPERNICUS DEM · 3D BLENDER RENDER  ·  ARTELAPAGOS",
        story_title="Five shields of the western edge",
        story=(
            "Isabela is forged by six coalescing shield volcanoes, five of them active. "
            "Rendered from satellite elevation data under low raking light, this relief "
            "exposes the immense collapsed calderas of Wolf, Darwin, Alcedo, and Sierra Negra "
            "rising above the cold Humboldt upwelling."
        ),
        source="Copernicus DEM / 3D Blender render · SOS Galapagos (CC BY 4.0)",
        license="CC BY 4.0", kind="dem_3d",
    ),
    dict(
        id="A02", slug="isabela_chart_1953", island="ISABELA", title="ALBEMARLE",
        subtitle="NAUTICAL CHART 1375  ·  1953", coords="00° 57' S  ·  90° 58' W",
        accent=(34, 72, 106), font="OldStandard-Bold.ttf", size=214,
        credit="HYDROGRAPHIC CHART 1375 (1953)  ·  INDIGO ARCHIVAL STUDY",
        story_title="Ink lines of a shifting archipelago",
        story=(
            "Mid-century nautical surveys charted Isabela—then called Albemarle—through "
            "hundreds of hand-plotted depth soundings and compass bearings. Isolated in "
            "Prussian indigo on cotton paper, those engraved contours read as pure abstract "
            "geometry between sea and lava."
        ),
        source="Chart 1375 (1953), archival scan · Artelapagos study",
        license="Archival / CC BY 4.0", kind="chart_1953",
    ),
    dict(
        id="A03", slug="isabela_microphyes_1917", island="ISABELA", title="MICROPHYES",
        subtitle="HARVARD MCZ · PLATE 20  ·  1917", coords="00° 38' S  ·  91° 04' W",
        accent=(188, 86, 56), font="CormorantGaramond-SemiBold.ttf", size=206,
        credit="SAMUEL GARMAN, 1917 (HARVARD MCZ / BHL, PUBLIC DOMAIN)",
        story_title="Three views of an island giant",
        story=(
            "In 1917, herpetologist Samuel Garman published heliotype plates comparing "
            "tortoise shells collected across Isabela's isolated volcanoes. Each lava barrier "
            "carved a distinct dome—evolution recorded in bone and keratin."
        ),
        source="Samuel Garman, Plate 20 (1917) · Harvard MCZ / BHL",
        license="Public Domain", kind="tortoise_plate", src="tortoise_p20.jpg",
        sombra=(0.14, 0.08, 0.07), medio=(0.66, 0.30, 0.22), luz=(0.98, 0.93, 0.86),
    ),
    dict(
        id="A04", slug="fernandina_lacumbre", island="FERNANDINA", title="LA CUMBRE",
        subtitle="FERNANDINA CALDERA  ·  ISS", coords="00° 22' S  ·  91° 33' W",
        accent=(46, 118, 108), font="Jost-500-Medium.ttf", size=206,
        credit="NASA EARTH OBSERVATORY / ISS (PUBLIC DOMAIN)  ·  ORBITAL APERTURE",
        story_title="Looking straight into Earth's young skin",
        story=(
            "Astronauts aboard the International Space Station captured this vertical view "
            "of La Cumbre, Fernandina's steep-walled caldera. One of the most active oceanic "
            "volcanoes on Earth, its rim encloses a quiet emerald lake framed by barren basalt."
        ),
        source="NASA ISS orbital photograph · Public Domain",
        license="Public Domain", kind="circle_orbital", src="fernandina_iss.jpg",
    ),
    dict(
        id="A05", slug="fernandina_eruption", island="FERNANDINA", title="PLUME",
        subtitle="FERNANDINA  ·  ORBITAL VIEW", coords="00° 22' S  ·  91° 33' W",
        accent=(198, 86, 52), font="Jost-500-Medium.ttf", size=232,
        credit="NASA EARTH OBSERVATORY (PUBLIC DOMAIN)  ·  GALAPAGOS ARCHIPELAGO",
        story_title="Fire drifting into the Pacific trade winds",
        story=(
            "From orbit, the entire western archipelago emerges against deep blue water as "
            "Fernandina exhales a silver volcanic plume toward the west. Barely touched by "
            "introduced species, the island remains a rare mirror of prehistoric Earth."
        ),
        source="NASA Earth Observatory photograph · Public Domain",
        license="Public Domain", kind="square_matte", src="fernandina_eruption.jpg",
    ),
    dict(
        id="A06", slug="santacruz_crab", island="SANTA CRUZ", title="GRAPSUS",
        subtitle="SALLY LIGHTFOOT  ·  COAST", coords="00° 44' S  ·  90° 18' W",
        accent=(210, 56, 42), font="Jost-500-Medium.ttf", size=228,
        credit="WIKIMEDIA COMMONS (CC0)  ·  MONOCHROME × COLOR STUDY",
        story_title="Living vermilion against black basalt",
        story=(
            "Darting through the splash zone along Santa Cruz and across the archipelago, "
            "Grapsus grapsus carries impossible pigments of coral, cobalt, and gold. Split "
            "against timeless silver-gelatin lava, its color erupts straight out of the shore."
        ),
        source="Sally Lightfoot Crab 2019 · Wikimedia Commons (CC0)",
        license="CC0", kind="split_color", src="crab_cc0.jpg", split=0.42,
    ),
    dict(
        id="A07", slug="santacruz_cyanotype_p15", island="SANTA CRUZ", title="CARAPACE",
        subtitle="LINE STUDY  ·  1917", coords="00° 38' S  ·  90° 22' W",
        accent=(24, 74, 138), font="CormorantGaramond-SemiBold.ttf", size=214,
        credit="SAMUEL GARMAN, PLATE 15 (HARVARD MCZ / BHL, PUBLIC DOMAIN)  ·  CYANOTYPE",
        story_title="Architecture drawn in Prussian blue",
        story=(
            "Rendered as pure architectural line work in Garman's 1917 monograph, these "
            "carapace sutures trace the geometry of endurance. Printed in an Anna Atkins "
            "cyanotype palette, scientific taxonomy becomes contemplative minimalism."
        ),
        source="Samuel Garman, Plate 15 (1917) · Harvard MCZ / BHL",
        license="Public Domain", kind="cyanotype_plate", src="tortoise_p15.jpg",
    ),
    dict(
        id="A08", slug="santacruz_racer_1924", island="SANTA CRUZ", title="RACER",
        subtitle="ISABEL COOPER  ·  1924", coords="00° 44' S  ·  90° 18' W",
        accent=(122, 82, 56), font="CormorantGaramond-SemiBold.ttf", size=232,
        credit="ISABEL COOPER, GALAPAGOS: WORLD'S END (1924, PUBLIC DOMAIN)",
        story_title="Painted from life on the 1923 voyage",
        story=(
            "Expedition artist Isabel Cooper accompanied William Beebe in 1923 to paint "
            "endemic reptiles in natural color before cameras could reliably capture them. "
            "Her delicate study of the Galapagos racer remains a masterwork of field illustration."
        ),
        source="Isabel Cooper (1924), Galápagos: World's End · Public Domain",
        license="Public Domain", kind="white_specimen", src="cooper_snake.jpg",
    ),
    dict(
        id="A09", slug="sancristobal_tortoise_p27", island="SAN CRISTOBAL", title="CHATHAM",
        subtitle="HARVARD MCZ · PLATE 27  ·  1917", coords="00° 53' S  ·  89° 26' W",
        accent=(76, 98, 78), font="OldStandard-Bold.ttf", size=214,
        credit="SAMUEL GARMAN, PLATE 27 (HARVARD MCZ / BHL, PUBLIC DOMAIN)",
        story_title="Saddlebacks of the easternmost island",
        story=(
            "Named for San Cristobal's historic English title, Chatham Island, Plate 27 "
            "preserves a rare early morphological record. Reinterpreted in muted highland sage "
            "and charcoal, it echoes the dry scrub and mist forests of the eastern archipelago."
        ),
        source="Samuel Garman, Plate 27 (1917) · Harvard MCZ / BHL",
        license="Public Domain", kind="tortoise_plate", src="tortoise_p27.jpg",
        sombra=(0.10, 0.14, 0.11), medio=(0.36, 0.46, 0.37), luz=(0.95, 0.94, 0.89),
    ),
    dict(
        id="A10", slug="sancristobal_boomwalk_1925", island="SAN CRISTOBAL", title="ARCTURUS",
        subtitle="BOOM-WALK  ·  1925", coords="00° 54' S  ·  89° 36' W",
        accent=(32, 68, 98), font="Jost-500-Medium.ttf", size=206,
        credit="THE ARCTURUS ADVENTURE, FIG. 3 (1926, BHL, NO RESTRICTIONS)",
        story_title="Walking thirty feet above the open Pacific",
        story=(
            "During the 1925 New York Zoological Society expedition, William Beebe's team "
            "rigged a steel gantry straight over the ship's bow to observe marine life in "
            "real time—a daring feat of early twentieth-century oceanography."
        ),
        source="William Beebe / Ruth Rose (1926), BHL · No restrictions",
        license="No restrictions", kind="duotone_window", src="arcturus_fig3_local",
        sombra=(0.07, 0.14, 0.22), luz=(0.96, 0.92, 0.84), crop=(458, 146, 3092, 1932),
    ),
    dict(
        id="A11", slug="floreana_flamingo", island="FLOREANA", title="FLAMINGO",
        subtitle="FLOREANA LAGOON  ·  CC0", coords="01° 14' S  ·  90° 27' W",
        accent=(224, 118, 126), font="CormorantGaramond-SemiBold.ttf", size=214,
        credit="WIKIMEDIA COMMONS (CC0)  ·  HIGH-KEY FINE ART PRINT",
        story_title="Stillness in the coastal salt lagoon",
        story=(
            "Less than five hundred American flamingos nest in the quiet brackish lagoons "
            "of Galapagos, with Floreana among their classic haunts. Against luminous pale "
            "sand, a single silhouette holds all the warmth of the equatorial morning."
        ),
        source="American flamingo in Galápagos · Wikimedia Commons (CC0)",
        license="CC0", kind="clean_window", src="floreana_flamingo.jpg", ay=0.38,
    ),
    dict(
        id="A12", slug="floreana_asilo", island="FLOREANA", title="ASILO",
        subtitle="FLOREANA HIGHLANDS  ·  CC BY", coords="01° 18' S  ·  90° 27' W",
        accent=(74, 108, 68), font="CormorantGaramond-SemiBold.ttf", size=238,
        credit="WIKIMEDIA COMMONS (CC BY 4.0)  ·  ARCHIVE × COLOR SPLIT",
        story_title="High above the mystery of Floreana",
        story=(
            "From the misty basalt ridge of Asilo de la Paz, freshwater springs drew the "
            "island's earliest settlers—from nineteenth-century pioneers to the eccentric "
            "1930s colonists whose stories turned Floreana into Pacific legend."
        ),
        source="View of Floreana from Asilo de la Paz · CC BY 4.0",
        license="CC BY 4.0", kind="split_color", src="floreana_asilo.jpg", split=0.40,
    ),
    dict(
        id="A13", slug="floreana_doves", island="FLOREANA", title="ZENAIDA",
        subtitle="GALAPAGOS DOVES  ·  FLOREANA", coords="01° 17' S  ·  90° 26' W",
        accent=(146, 104, 86), font="CormorantGaramond-SemiBold.ttf", size=222,
        credit="WIKIMEDIA COMMONS (CC BY 4.0)  ·  QUIET DUO PORTRAIT",
        story_title="Fearless birds of an isolated world",
        story=(
            "Evolving without terrestrial mammalian predators, Galapagos doves often walk "
            "within arm's reach of visitors on dry volcanic stone. A faint sapphire ring "
            "around each eye lends subtle mineral color to muted earth plumage."
        ),
        source="Two Galápagos doves on Floreana · Wikimedia Commons (CC BY 4.0)",
        license="CC BY 4.0", kind="clean_window", src="floreana_doves.jpg", ay=0.45,
    ),
    dict(
        id="A14", slug="espanola_albatross", island="ESPANOLA", title="ALBATROSS",
        subtitle="WAVED ALBATROSS  ·  CC0", coords="01° 22' S  ·  89° 41' W",
        accent=(178, 138, 62), font="CormorantGaramond-SemiBold.ttf", size=206,
        credit="WIKIMEDIA COMMONS (CC0)  ·  ESPANOLA ISLAND",
        story_title="A courtship dance found nowhere else",
        story=(
            "Virtually the entire global population of the Waved Albatross breeds on the "
            "wind-scoured southern cliffs of Espanola. Mated pairs reunite each season with "
            "an intricate clacking ballet before lifting off across the open Pacific."
        ),
        source="Mated pair of Waved albatross · Wikimedia Commons (CC0)",
        license="CC0", kind="clean_window", src="espanola_albatross.jpg", ay=0.48,
    ),
    dict(
        id="A15", slug="espanola_hood", island="ESPANOLA", title="HOOD",
        subtitle="ESPANOLA SHORE  ·  CC BY", coords="01° 22' S  ·  89° 40' W",
        accent=(76, 86, 94), font="OldStandard-Bold.ttf", size=238,
        credit="WIKIMEDIA COMMONS (CC BY 2.0)  ·  FINE-ART MONOCHROME",
        story_title="Basalt rounded by ten thousand tides",
        story=(
            "Known to historic whalers as Hood Island, Espanola is among the oldest islands "
            "in the archipelago. Millions of Pacific swells have polished its black lava into "
            "smooth dark stones beneath soft equatorial mist."
        ),
        source="Espanola - Hood, Galapagos · Wikimedia Commons (CC BY 2.0)",
        license="CC BY 2.0", kind="silver_bw", src="espanola_hood.jpg",
    ),
    dict(
        id="A16", slug="genovesa_gulls", island="GENOVESA", title="SWALLOW-TAIL",
        subtitle="GENOVESA  ·  OPUNTIA CLIFF", coords="00° 19' N  ·  89° 57' W",
        accent=(196, 68, 62), font="CormorantGaramond-SemiBold.ttf", size=192,
        credit="WIKIMEDIA COMMONS (CC BY 2.0)  ·  GENOVESA ISLAND",
        story_title="The only nocturnal gull in the world",
        story=(
            "Perched beside prickly-pear cactus on Genovesa's sunlit ledges, swallow-tailed "
            "gulls wait for nightfall to hunt bioluminescent squid offshore. Large dark eyes "
            "and scarlet eye rings make them unmistakable guardians of Tower Island."
        ),
        source="Swallow Tail gulls perched · Wikimedia Commons (CC BY 2.0)",
        license="CC BY 2.0", kind="clean_window", src="genovesa_gulls.jpg", ay=0.35,
    ),
    dict(
        id="A17", slug="genovesa_darwinbay_1923", island="GENOVESA", title="DARWIN BAY",
        subtitle="TOWER ISLAND  ·  1923", coords="00° 19' N  ·  89° 57' W",
        accent=(106, 92, 74), font="OldStandard-Bold.ttf", size=206,
        credit="HARRISON WILLIAMS EXPEDITION, 1923 (PUBLIC DOMAIN)",
        story_title="Inside a drowned volcanic crater",
        story=(
            "In 1923, the Harrison Williams Galapagos Expedition anchored inside Darwin Bay—"
            "the flooded southern flank of Genovesa's caldera. This quiet group portrait "
            "captures naturalists standing beside candelabra lava and sea-worn cliffs."
        ),
        source="Galápagos: World's End (1924) · Public Domain",
        license="Public Domain", kind="duotone_window", src="darwin_bay_1923_local",
        sombra=(0.12, 0.10, 0.08), luz=(0.96, 0.92, 0.85),
    ),
    dict(
        id="A18", slug="bartolome_pinnacle", island="BARTOLOME", title="PINNACLE",
        subtitle="BARTOLOME  ·  SULLIVAN BAY", coords="00° 17' S  ·  90° 33' W",
        accent=(42, 138, 152), font="Jost-500-Medium.ttf", size=214,
        credit="WIKIMEDIA COMMONS (CC BY 2.0)  ·  ARCHIVE × COLOR SPLIT",
        story_title="A volcanic spire between two turquoise bays",
        story=(
            "Carved from golden tuff beside Santiago's blackened lava fields, Pinnacle Rock "
            "is the silhouette most travelers carry home from Galapagos. Divided between silver "
            "monochrome and living daylight, geology becomes timeless sculpture."
        ),
        source="Bartolome Island, Galapagos · Wikimedia Commons (CC BY 2.0)",
        license="CC BY 2.0", kind="split_color", src="bartolome_pinnacle.jpg", split=0.44, diag=True,
    ),
    dict(
        id="A19", slug="pinta_radar", island="PINTA", title="PINTA · SAR",
        subtitle="RADAR TOPOGRAPHY  ·  2023", coords="00° 35' N  ·  90° 45' W",
        accent=(58, 62, 70), font="Jost-500-Medium.ttf", size=214,
        credit="UMBRA-05 SAR SATELLITE (2023, CC BY 4.0)  ·  ARTELAPAGOS",
        story_title="Seeing a volcano through clouds and night",
        story=(
            "Synthetic aperture radar penetrates equatorial garua mist to reveal Pinta's "
            "rough lava flows, shield slopes, and central crater in silver-on-obsidian detail. "
            "Captured in 2023, orbital science reads like an abstract charcoal etching."
        ),
        source="Umbra-05 SAR imagery (Nov 2023) · CC BY 4.0",
        license="CC BY 4.0", kind="sar_dark", src="pinta_sar.jpg",
    ),
    dict(
        id="A20", slug="pacific_surgeonfish_1926", island="PACIFIC SEA", title="ARCTURUS VI",
        subtitle="PLATE VI  ·  1926", coords="00° 15' S  ·  90° 50' W",
        accent=(212, 166, 48), font="CormorantGaramond-SemiBold.ttf", size=206,
        credit="THE ARCTURUS ADVENTURE, PLATE VI (1926, BHL, PUBLIC DOMAIN)",
        story_title="Color studies from the 1925 voyage",
        story=(
            "Illustrated from fresh specimens aboard the research vessel Arcturus, Plate VI "
            "captures the luminous yellowtail and crisp charcoal bars of a Pacific surgeonfish. "
            "A century later, its hand-tinted pigment still glows effortlessly on white cotton."
        ),
        source="The Arcturus Adventure, Plate VI (1926) · BHL",
        license="Public Domain", kind="white_specimen", src="arcturus_p6.jpg",
    ),
]


def _grano(arr: np.ndarray, fuerza: float = 0.009, semilla: int = 42, sigma: float = 1.25) -> np.ndarray:
    g = grano_papel(arr.shape[0], arr.shape[1], fuerza=fuerza, semilla=semilla, sigma=sigma)
    arr += g[:, :, None]
    np.clip(arr, 0.0, 1.0, out=arr)
    return arr


def _aislar_tortuga(arr_rgb: np.ndarray, umbral: float = 216.0) -> np.ndarray:
    raw = arr_rgb.mean(axis=2) < umbral
    filled = binary_fill_holes(binary_closing(raw, iterations=8))
    return np.clip(gaussian_filter(filled.astype(np.float32), sigma=1.5), 0.0, 1.0)


def _cargar_imagen_item(item: dict) -> Image.Image:
    s = item.get("src", "")
    if s == "arcturus_fig3_local":
        im = Image.open(DESCARGAS / "arcturus_fig3.jpg")
        return im.crop(item["crop"]) if "crop" in item else im
    if s == "darwin_bay_1923_local":
        return Image.open(DESCARGAS / "darwin_bay_1923.jpg")
    return Image.open(ART_SRC / s)


def render_poster(item: dict, idx: int) -> Path:
    mw, mh = 4360, 5600
    x0, y0 = (W - mw) // 2, 280
    papel = np.full((H, W, 3), np.array(WHITE, np.float32) / 255.0, dtype=np.float32)
    kind = item["kind"]
    draw_border = True

    if kind == "dem_3d":
        vs = np.load(MAPAS_DEM).astype(np.float32)
        vs_n = normalizar_contraste(vs, 1.5, 99.2)
        vs_fit = np.asarray(ajustar_cover(Image.fromarray((vs_n * 255).astype(np.uint8)), mw, mh, ax=0.5, ay=0.48), dtype=np.float32) / 255.0
        comp = tritono(vs_fit, (0.17, 0.13, 0.18), (0.64, 0.56, 0.62), (0.97, 0.93, 0.87), 0.50)
        papel[y0 : y0 + mh, x0 : x0 + mw] = comp

    elif kind == "chart_1953":
        ch = Image.open(MAPAS_CARTA).convert("L")
        # Recorte elegante centrado sobre Isabela / Fernandina
        cw_c, ch_c = ch.size
        crop = ch.crop((int(cw_c * 0.08), int(ch_c * 0.08), int(cw_c * 0.62), int(ch_c * 0.84)))
        ch_fit = ajustar_cover(crop, mw, mh, ax=0.5, ay=0.5)
        cl = normalizar_contraste(np.asarray(ch_fit, dtype=np.float32) / 255.0, 2.0, 96.0)
        papel[y0 : y0 + mh, x0 : x0 + mw] = duotono(cl, (0.09, 0.21, 0.34), (0.98, 0.97, 0.94), gamma=0.92)
        ch.close()

    elif kind == "tortoise_plate":
        draw_border = False
        p_arr = np.asarray(_cargar_imagen_item(item).convert("RGB"), dtype=np.float32)
        # Detectar tres bandas horizontales reales de la lámina MCZ
        td = p_arr.mean(axis=2) < 200
        rd = td.mean(axis=1)
        bands, in_b, st = [], False, 0
        for yy, val in enumerate(rd):
            if val > 0.06 and not in_b:
                st = yy; in_b = True
            elif val <= 0.06 and in_b:
                if yy - st > 220: bands.append((st, yy))
                in_b = False
        if len(bands) >= 3:
            ys_c = bands[:3]
        else:
            ys_c = [(220, 1180), (1230, 1870), (1890, 2930)]
        centers = [1320, 3070, 4760]
        widths = [2420, 2620, 2320]
        for (s_y, e_y), cy, tw in zip(ys_c, centers, widths):
            sub = p_arr[max(0, s_y - 18) : min(p_arr.shape[0], e_y + 18), 380:1880]
            # Limpiar pequeño número lateral impreso "1/2/3" a la extrema izq.
            xs_ok = np.where((sub.mean(axis=2) < 200).mean(axis=0) > 0.04)[0]
            if len(xs_ok) > 10:
                sub = sub[:, max(0, xs_ok[0] - 12) : min(sub.shape[1], xs_ok[-1] + 12)]
            mk = _aislar_tortuga(sub, 214.0)
            ll = normalizar_contraste(sub.mean(axis=2) / 255.0, 2.0, 96.0)
            rgb = tritono(ll, item["sombra"], item["medio"], item["luz"], 0.50)
            th = int(round(sub.shape[0] * tw / sub.shape[1]))
            rr = np.asarray(Image.fromarray((rgb * 255).astype(np.uint8)).resize((tw, th), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
            mm = np.asarray(Image.fromarray((mk * 255).astype(np.uint8)).resize((tw, th), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
            px, py = (W - tw) // 2, cy - th // 2
            papel[py : py + th, px : px + tw] = papel[py : py + th, px : px + tw] * (1.0 - mm[:, :, None]) + rr * mm[:, :, None]

    elif kind == "cyanotype_plate":
        draw_border = False
        im_l = np.asarray(_cargar_imagen_item(item).convert("L"), dtype=np.float32) / 255.0
        # Recortar márgenes de libro / encabezados superiores
        crop = im_l[210:2960, 320:1940]
        cl = normalizar_contraste(crop, 2.0, 88.0)
        # Azul de Prusia auténtico sobre blanco puro
        rgb = duotono(cl, (0.06, 0.22, 0.48), (0.992, 0.992, 0.985), gamma=0.85)
        tw = 3560
        th = int(round(rgb.shape[0] * tw / rgb.shape[1]))
        if th > mh - 80:
            th = mh - 80
            tw = int(round(rgb.shape[1] * th / rgb.shape[0]))
        rr = np.asarray(Image.fromarray((rgb * 255).astype(np.uint8)).resize((tw, th), Image.Resampling.LANCZOS), dtype=np.float32) / 255.0
        px, py = (W - tw) // 2, y0 + (mh - th) // 2
        papel[py : py + th, px : px + tw] = rr

    elif kind == "circle_orbital":
        draw_border = False
        im = _cargar_imagen_item(item).convert("RGB")
        diam = 4120
        fit = ajustar_cover(im, diam, diam, ax=0.50, ay=0.50)
        arr = np.asarray(fit, dtype=np.float32) / 255.0
        yy, xx = np.mgrid[0:diam, 0:diam].astype(np.float32)
        r = np.hypot(xx - diam / 2.0, yy - diam / 2.0) / (diam / 2.0)
        mk = np.clip((0.995 - r) / 0.008, 0.0, 1.0)[:, :, None]
        px, py = (W - diam) // 2, y0 + (mh - diam) // 2
        papel[py : py + diam, px : px + diam] = papel[py : py + diam, px : px + diam] * (1.0 - mk) + arr * mk

    elif kind == "square_matte":
        im = _cargar_imagen_item(item).convert("RGB")
        fit = ajustar_cover(im, mw, mh, ax=0.52, ay=0.50)
        papel[y0 : y0 + mh, x0 : x0 + mw] = np.asarray(fit, dtype=np.float32) / 255.0

    elif kind == "split_color":
        im = _cargar_imagen_item(item).convert("RGB")
        fit = ajustar_cover(im, mw, mh, ax=0.50, ay=0.50)
        col = np.asarray(fit, dtype=np.float32) / 255.0
        bn = normalizar_contraste(np.asarray(fit.convert("L"), dtype=np.float32) / 255.0, 1.5, 98.5)
        silver = duotono(bn, (0.09, 0.095, 0.10), (0.94, 0.92, 0.88), gamma=0.98)
        yy, xx = np.mgrid[0:mh, 0:mw].astype(np.float32)
        if item.get("diag"):
            d = (xx / mw - item.get("split", 0.44)) * 1.12 - (yy / mh - 0.50) * 0.72
            m = np.clip((d + 0.002) / 0.004, 0.0, 1.0)[:, :, None]
            line = np.exp(-(d / 0.0014) ** 2)[:, :, None]
        else:
            cx = item.get("split", 0.42) * mw
            m = np.clip((xx - (cx - 2.0)) / 4.0, 0.0, 1.0)[:, :, None]
            line = np.exp(-((xx - cx) / 2.2) ** 2)[:, :, None]
        comp = silver * (1.0 - m) + col * m
        comp = comp * (1.0 - line * 0.92) + np.array([0.98, 0.97, 0.95], np.float32)[None, None, :] * (line * 0.92)
        papel[y0 : y0 + mh, x0 : x0 + mw] = comp

    elif kind == "white_specimen":
        draw_border = False
        im = _cargar_imagen_item(item).convert("RGB")
        # Quitar leve borde amarillo de escaneo en láminas antiguas y llevar fondo a blanco galería puro
        arr = np.asarray(im, dtype=np.float32) / 255.0
        # Recorte suave del texto impreso pequeño "PLATE VI" / bordes
        sh, sw = arr.shape[:2]
        if item["src"] == "arcturus_p6.jpg":
            arr = arr[int(sh * 0.06) : int(sh * 0.94), int(sw * 0.04) : int(sw * 0.96)]
        elif item["src"] == "cooper_snake.jpg":
            arr = arr[int(sh * 0.03) : int(sh * 0.97), int(sw * 0.04) : int(sw * 0.96)]
        # Llevar papel amarillento a blanco puro sin alterar pigmentos del espécimen
        lum = arr.mean(axis=2)
        sat = arr.max(axis=2) - arr.min(axis=2)
        bg_m = np.clip((lum - 0.78) / 0.12, 0.0, 1.0) * np.clip((0.28 - sat) / 0.16, 0.0, 1.0)
        pure = np.array(WHITE, np.float32)[None, None, :] / 255.0
        arr = arr * (1.0 - bg_m[:, :, None]) + pure * bg_m[:, :, None]
        # Ajustar contain dentro de (mw - 200, mh - 200)
        sub_im = Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8))
        sub_im.thumbnail((mw - 240, mh - 360), Image.Resampling.LANCZOS)
        px = (W - sub_im.width) // 2
        py = y0 + (mh - sub_im.height) // 2
        papel[py : py + sub_im.height, px : px + sub_im.width] = np.asarray(sub_im, dtype=np.float32) / 255.0

    elif kind == "duotone_window":
        im = _cargar_imagen_item(item).convert("L")
        fit = ajustar_cover(im, mw, mh, ax=0.50, ay=0.50)
        ll = normalizar_contraste(np.asarray(fit, dtype=np.float32) / 255.0, 2.0, 98.5)
        papel[y0 : y0 + mh, x0 : x0 + mw] = duotono(ll, item["sombra"], item["luz"], gamma=0.98)

    elif kind == "clean_window":
        im = _cargar_imagen_item(item).convert("RGB")
        fit = ajustar_cover(im, mw, mh, ax=0.50, ay=item.get("ay", 0.50))
        papel[y0 : y0 + mh, x0 : x0 + mw] = np.asarray(fit, dtype=np.float32) / 255.0

    elif kind == "silver_bw":
        im = _cargar_imagen_item(item).convert("L")
        fit = ajustar_cover(im, mw, mh, ax=0.50, ay=0.52)
        ll = normalizar_contraste(np.asarray(fit, dtype=np.float32) / 255.0, 1.5, 98.8)
        papel[y0 : y0 + mh, x0 : x0 + mw] = duotono(ll, (0.07, 0.08, 0.09), (0.95, 0.95, 0.93), gamma=1.02)

    elif kind == "sar_dark":
        im = _cargar_imagen_item(item).convert("L")
        fit = ajustar_cover(im, mw, mh, ax=0.50, ay=0.50)
        ll = normalizar_contraste(np.asarray(fit, dtype=np.float32) / 255.0, 1.0, 99.4)
        # Realce plateado sobre obsidiana profunda
        ll = np.clip(ll ** 0.88, 0.0, 1.0)
        papel[y0 : y0 + mh, x0 : x0 + mw] = duotono(ll, (0.04, 0.05, 0.06), (0.94, 0.95, 0.96), gamma=1.0)

    _grano(papel, fuerza=0.0085, semilla=100 + idx)
    img = Image.fromarray((papel * 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(img)

    if draw_border:
        draw.rectangle((x0 - 2, y0 - 2, x0 + mw + 2, y0 + mh + 2), outline=(218, 214, 206), width=2)

    # Tipografía ultra minimalista (idéntica en toda la colección Artelápagos)
    f_t = cargar_fuente(item["font"], item["size"])
    texto_espaciado(draw, (W // 2, 6135), item["title"], f_t, INK, espacio=22, alinear="center")
    texto_espaciado(draw, (W // 2, 6135 + item["size"] + 38), item["subtitle"], cargar_fuente("Jost-400-Book.ttf", 44), item["accent"], espacio=13, alinear="center")
    texto_espaciado(draw, (W // 2, H - 155), f"ARTELAPAGOS · {item['id']}  ·  {item['credit']}", cargar_fuente("Jost-400-Book.ttf", 26), (148, 146, 142), espacio=4.5, alinear="center")

    out = OUT_POSTERS / f"{item['id']}_{item['slug']}.png"
    img.save(out, dpi=(300, 300), compress_level=3)
    del papel, img
    gc.collect()
    return out


def render_story_card(item: dict, idx: int) -> Path:
    """Tarjeta pequeña de museo (1500 × 2100 px, 300 DPI ≈ 127 × 178 mm) para ir al lado del póster."""
    papel = np.full((CH, CW, 3), np.array(WHITE, np.float32) / 255.0, dtype=np.float32)
    _grano(papel, fuerza=0.007, semilla=300 + idx, sigma=1.0)
    img = Image.fromarray((papel * 255).astype(np.uint8), mode="RGB")
    dr = ImageDraw.Draw(img)

    pad = 128
    # Marco muy sutil de cartón museo
    dr.rectangle((48, 48, CW - 48, CH - 48), outline=(222, 218, 210), width=2)

    # Marca superior + número de lámina + isla
    texto_espaciado(dr, (pad, 130), "ARTELAPAGOS", cargar_fuente("Jost-500-Medium.ttf", 28), INK, espacio=9)
    texto_espaciado(dr, (CW - pad, 130), item["id"], cargar_fuente("Jost-500-Medium.ttf", 28), item["accent"], espacio=6, alinear="right")
    dr.line((pad, 190, CW - pad, 190), fill=LIGHT_RULE, width=2)

    # Pequeño punto cromático + nombre de isla y coordenadas
    dr.ellipse((pad, 254, pad + 26, 280), fill=item["accent"])
    texto_espaciado(dr, (pad + 44, 250), f"{item['island']}  ·  {item['coords']}", cargar_fuente("Jost-400-Book.ttf", 24), MUTED, espacio=4)

    # Título de la obra + subtítulo poético
    texto_espaciado(dr, (pad, 368), item["title"], cargar_fuente(item["font"], 114), INK, espacio=8)
    dr.text((pad, 526), item["story_title"], font=cargar_fuente("OldStandard-Italic.ttf", 48), fill=item["accent"])

    dr.rectangle((pad, 622, pad + 96, 629), fill=item["accent"])

    # Historia breve y super legible (wrap manual con textlength)
    f_body = cargar_fuente("OldStandard-Regular.ttf", 46)
    max_w = CW - pad * 2
    words, lines, cur = item["story"].split(), [], ""
    for w in words:
        test = f"{cur} {w}".strip()
        if dr.textlength(test, font=f_body) <= max_w or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)

    cy = 700
    for ln in lines:
        dr.text((pad, cy), ln, font=f_body, fill=(44, 42, 40))
        cy += 72

    # Bloque inferior minimalista de archivo y licencia
    yb = CH - 350
    dr.line((pad, yb, CW - pad, yb), fill=LIGHT_RULE, width=2)
    texto_espaciado(dr, (pad, yb + 38), "ARCHIVE & CREDIT", cargar_fuente("Jost-500-Medium.ttf", 21), item["accent"], espacio=5)
    dr.text((pad, yb + 76), item["source"], font=cargar_fuente("OldStandard-Regular.ttf", 30), fill=(58, 56, 54))
    texto_espaciado(dr, (pad, yb + 132), f"LICENSE: {item['license'].upper()}", cargar_fuente("Jost-400-Book.ttf", 20), MUTED, espacio=4)

    # Pie sutil de colección
    texto_espaciado(dr, (pad, CH - 122), "SOS GALAPAGOS · USFQ", cargar_fuente("Jost-400-Book.ttf", 20), MUTED, espacio=5)
    texto_espaciado(dr, (CW - pad, CH - 122), "WALL PLACARD", cargar_fuente("Jost-400-Book.ttf", 20), MUTED, espacio=5, alinear="right")

    out = OUT_CARDS / f"CARD_{item['id']}_{item['slug']}.png"
    img.save(out, dpi=(300, 300), compress_level=3)
    return out


def construir_muros_y_pdfs(posters: list[Path], cards: list[Path]):
    # 1. Muro 4×5 de los 20 pósters sobre pared blanca suave de museo
    pw, ph, gap, pad, rgap = 360, 509, 32, 54, 38
    cols, rows = 5, 4
    wall = Image.new("RGB", (pad * 2 + pw * cols + gap * (cols - 1), pad * 2 + ph * rows + rgap * (rows - 1)), (232, 230, 226))
    dw = ImageDraw.Draw(wall)
    for i, p in enumerate(posters):
        r, c = divmod(i, cols)
        x, y = pad + c * (pw + gap), pad + r * (ph + rgap)
        dw.rectangle((x + 5, y + 7, x + pw + 5, y + ph + 7), fill=(208, 205, 200))
        wall.paste(Image.open(p).resize((pw, ph), Image.Resampling.LANCZOS), (x, y))
        dw.rectangle((x, y, x + pw, y + ph), outline=(216, 214, 210), width=1)
    wall.save(OUT / "gallery_artelapagos_20_posters.jpg", quality=93)

    # 2. Hoja 4×5 de las 20 tarjetas de historia
    tw, th = 300, 420
    csheet = Image.new("RGB", (pad * 2 + tw * cols + gap * (cols - 1), pad * 2 + th * rows + rgap * (rows - 1)), (232, 230, 226))
    dc = ImageDraw.Draw(csheet)
    for i, p in enumerate(cards):
        r, c = divmod(i, cols)
        x, y = pad + c * (tw + gap), pad + r * (th + rgap)
        dc.rectangle((x + 4, y + 5, x + tw + 4, y + th + 5), fill=(208, 205, 200))
        csheet.paste(Image.open(p).resize((tw, th), Image.Resampling.LANCZOS), (x, y))
    csheet.save(OUT / "gallery_artelapagos_20_cards.jpg", quality=93)

    # 3. Mock de exhibición real: póster A19 (Pinta SAR) + su tarjeta de historia al lado sobre pared de galería
    mock = Image.new("RGB", (2200, 1500), (235, 233, 229))
    dm = ImageDraw.Draw(mock)
    p_demo = Image.open(posters[18]).resize((860, 1216), Image.Resampling.LANCZOS)
    c_demo = Image.open(cards[18]).resize((310, 434), Image.Resampling.LANCZOS)
    # Póster enmarcado fino negro
    px, py = 460, 142
    dm.rectangle((px + 14, py + 18, px + 888, py + 1244), fill=(205, 202, 196))
    dm.rectangle((px - 14, py - 14, px + 874, py + 1230), fill=(28, 28, 30))
    mock.paste(p_demo, (px, py))
    # Tarjeta de historia al lado a la altura de los ojos
    cx, cy = px + 960, py + 760
    dm.rectangle((cx + 6, cy + 8, cx + 316, cy + 442), fill=(206, 203, 197))
    mock.paste(c_demo, (cx, cy))
    mock.save(OUT / "mock_poster_and_card.jpg", quality=94)

    # 4. Catálogos multipágina PDF (pósters A2 + tarjetas A6)
    p_pdf = OUT / "artelapagos_20_posters_A2_catalog.pdf"
    first_p = Image.open(posters[0]).convert("RGB").resize((3508, 4961), Image.Resampling.LANCZOS)
    rest_p = [Image.open(p).convert("RGB").resize((3508, 4961), Image.Resampling.LANCZOS) for p in posters[1:]]
    # Guardar a 212 DPI → tamaño físico exacto A2 (420 × 594 mm) ágil para compartir; los PNG maestros siguen en 4961×7016 @ 300 DPI!
    first_p.save(p_pdf, "PDF", save_all=True, append_images=rest_p, resolution=212.0, quality=89)
    for r in rest_p: r.close()
    first_p.close()

    c_pdf = OUT / "artelapagos_20_story_cards_A6.pdf"
    first_c = Image.open(cards[0]).convert("RGB")
    rest_c = [Image.open(p).convert("RGB") for p in cards[1:]]
    first_c.save(c_pdf, "PDF", save_all=True, append_images=rest_c, resolution=300.0, quality=92)
    for r in rest_c: r.close()
    first_c.close()

    print(f"✓ Gallery wall: {OUT/'gallery_artelapagos_20_posters.jpg'}")
    print(f"✓ Cards sheet : {OUT/'gallery_artelapagos_20_cards.jpg'}")
    print(f"✓ Mock wall   : {OUT/'mock_poster_and_card.jpg'}")
    print(f"✓ Posters PDF : {p_pdf} ({p_pdf.stat().st_size/(1024*1024):.1f} MB)")
    print(f"✓ Cards PDF   : {c_pdf} ({c_pdf.stat().st_size/(1024*1024):.1f} MB)")


def main():
    OUT_POSTERS.mkdir(parents=True, exist_ok=True)
    OUT_CARDS.mkdir(parents=True, exist_ok=True)
    posters, cards = [], []
    for i, item in enumerate(CATALOGO, start=1):
        print(f"→ [{i:02d}/20] {item['id']} · {item['island']} · {item['title']}")
        posters.append(render_poster(item, i))
        cards.append(render_story_card(item, i))
    construir_muros_y_pdfs(posters, cards)
    print("\n✓ Colección ARTELÁPAGOS completa: 20 pósters (4961×7016 @ 300 DPI) + 20 tarjetas (1500×2100 @ 300 DPI)")


if __name__ == "__main__":
    main()
