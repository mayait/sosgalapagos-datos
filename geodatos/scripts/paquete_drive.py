# SOS Galápagos · © 2026 Universidad San Francisco de Quito (USFQ) · Autor: Julián Maya <jamaya@usfq.edu.ec>
# Licencia Apache 2.0 (ver LICENSE y NOTICE): puede reutilizarse dando crédito.
"""Arma y actualiza el paquete de datos para científicos en Google Drive (carpeta SOSGALAPAGOS de Julián).

Copia a la carpeta sincronizada de Google Drive para escritorio lo crudo y lo procesado del repositorio, ordenado
por tipo, con un LEEME por carpeta y un inventario (00_INVENTARIO.csv) con descripción, autor, licencia, fecha,
formato, CRS, resolución, tamaño, nombre original y SHA-256 de cada archivo. Drive sube los cambios solo.
Guía completa: docs/paquete-drive.md.

  01_originales_por_fuente/        lo que entregó o publicó cada fuente, tal como llegó
  02_capas_vectoriales_GeoJSON/    las capas de sosgalapagos.org/riesgos/, por tema
  03_raster_relieve_e_imagenes/    DTM SGIAR, DEM SIGTIERRAS, relieve de los modelos, foto aérea, crecimiento urbano
  04_series_clima_y_mareas/        lluvia, clima, El Niño y mareas
  05_estudios_SOS_datos/           datos de los estudios
  06_documentacion_y_metodos/      métodos, fuentes, licencias y créditos

La entrega del GAD de Santa Cruz (01_originales_por_fuente/GAD_…, 35 GB) **no está en el repositorio**: vive solo en
Drive y en el disco KINGSTON de Julián. Este script no la toca; solo reescribe su LEEME.

Uso (desde geodatos/, con /mapas ya generado por 10_publicar_web.py):
  .venv/bin/python -I scripts/paquete_drive.py            actualiza el paquete
  .venv/bin/python -I scripts/paquete_drive.py --seco     dice qué copiaría, sin escribir nada
  .venv/bin/python -I scripts/paquete_drive.py --sin-hash no calcula SHA-256 nuevos (los ya calculados se conservan)
La carpeta de Drive se busca en ~/Library/CloudStorage/GoogleDrive-*/{Mi unidad,My Drive}/SOSGALAPAGOS, o en $SOS_DRIVE.
"""
import csv, datetime, filecmp, glob, hashlib, json, os, re, shutil, sys, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]          # geodatos/
REPO = ROOT.parent
HOY = datetime.date.today().isoformat()
SECO = "--seco" in sys.argv
SIN_HASH = "--sin-hash" in sys.argv
ZENODO_GAD = Path.home() / "dev/sosgalapagos-zenodo/gad-santa-cruz-2026-11/README.md"


def carpeta_drive():
    if os.environ.get("SOS_DRIVE"): return Path(os.environ["SOS_DRIVE"])
    c = [Path(p) for p in glob.glob(str(Path.home() / "Library/CloudStorage/GoogleDrive-*/*/SOSGALAPAGOS"))]
    if len(c) != 1: raise SystemExit(f"No encuentro una sola carpeta SOSGALAPAGOS en Google Drive para escritorio ({len(c)}). Usa SOS_DRIVE=…")
    return c[0]


D = carpeta_drive()
O = D / "01_originales_por_fuente"
V = D / "02_capas_vectoriales_GeoJSON"
R = D / "03_raster_relieve_e_imagenes"
C = D / "04_series_clima_y_mareas"
E = D / "05_estudios_SOS_datos"
DOC = D / "06_documentacion_y_metodos"
GAD = O / "GAD_Santa_Cruz_2026-11_dron_canadas"
META = {}         # ruta relativa a D -> metadatos; cada archivo hereda los de sus carpetas
COPIADOS = []


def rel(p): return str(Path(p).relative_to(D))
def meta(p, **kw): META.setdefault(rel(p), {}).update(kw)


def copiar(src, dst, excluir=("._", ".DS_Store")):
    src = Path(src)
    if not src.exists():
        print("   falta en el repositorio:", src); return
    if src.is_dir():
        for p in sorted(src.rglob("*")):
            if p.is_file() and not any(p.name.startswith(x) for x in excluir): copiar(p, dst / p.relative_to(src))
        return
    if dst.exists() and dst.stat().st_size == src.stat().st_size:
        # misma fecha o más nueva en Drive: igual. Si no (p. ej. un worktree recién creado), se compara el contenido.
        if dst.stat().st_mtime >= src.stat().st_mtime or filecmp.cmp(src.resolve(), dst, shallow=False): return
    COPIADOS.append(rel(dst))
    if SECO: return
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src.resolve(), dst)


def leeme(carpeta, texto):
    if SECO: return
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "LEEME.md").write_text(texto.strip() + "\n", encoding="utf-8")


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"\(.*?\)", "", s) if len(s) > 70 else s
    return re.sub(r"[^A-Za-z0-9]+", "_", s).strip("_").lower()[:80]


# ============================================================ 01 originales por fuente
ORTOS_GAD = {  # nombre en Drive -> (nombre original del GAD, zona, fecha, píxel, respecto al evento)
    "orto_tomas-berlanga_mira-mar_2026-11-03.tif": ("TOMAS MIRA MAR .tif.tiff", "Tomás de Berlanga y Mira Mar", "2026-11-03", "4,8 cm", "después"),
    "orto_barrio-la-cascada_2026-11-03.tif": ("PUERTO LA CASCADA.tiff", "Barrio La Cascada", "2026-11-03", "2,1 cm", "después"),
    "orto_curva-brava_la-cascada_2026-11-05.tif": ("CURVA CASCADA.tiff", "Curva Brava a La Cascada (escarpe)", "2026-11-05", "5,2 cm", "después"),
    "orto_bellavista_2026-11-20.tif": ("BELLAVISTA .tiff", "Bellavista", "2026-11-20", "4,8 cm", "después"),
    "orto_via-al-cascajo_2026-11-22.tif": ("VIA AL CASCAJO TOMAS .tiff", "Vía al Cascajo", "2026-11-22", "7,5 cm", "después"),
    "orto_parque-artesanal_2026-03.tif": ("Artezanal SX-orthomosaic.tiff", "Parque Artesanal", "2026-03", "2,5 cm", "antes"),
    "orto_patio-de-carga_2025-07.tif": ("Patio de carga Santa Cruz-orthomosaic.tiff", "Patio de carga", "2025-07", "2,2 cm", "antes"),
}

FUENTES_DESCARGAS = (   # carpeta en Drive, carpeta en geodatos/descargas, autor, licencia, descripción
    ("IGM_cartografia_1-25000", "igm", "IGM, Instituto Geográfico Militar del Ecuador", "Información pública con cita al IGM",
     "Cartografía base 1:25 000 de Galápagos descargada de los servicios WFS/WCS del IGM, con las capacidades de cada servicio."),
    ("OpenStreetMap_2026-10-31", "osm", "© colaboradores de OpenStreetMap", "ODbL 1.0",
     "Extracto de OpenStreetMap del 31-oct-2026: el PBF de Ecuador y las consultas de Santa Cruz (vías, edificios, hidrografía, servicios, poblado)."),
    ("GHSL_WSF_crecimiento_urbano", "crecimiento_urbano", "JRC GHSL (Comisión Europea) y DLR World Settlement Footprint", "CC BY 4.0",
     "Mosaicos originales de superficie construida (GHSL) y evolución de los asentamientos (WSF) que cubren Galápagos."),
    ("Estaciones_lluvia_y_mareografo_crudos", "lluvia_mareas", "Estaciones meteorológicas de Galápagos e IOC Sea Level Monitoring (Baltra)", "Ver la licencia de cada fuente",
     "Descargas crudas de lluvia por estación (mensual) y del mareógrafo de Baltra (IOC), usadas en el estudio de lluvia y mareas."),
)


def originales():
    print("01 originales por fuente")
    # ---- GAD: solo en Drive; se documenta
    meta(GAD, autor="GAD Municipal de Santa Cruz", licencia="CC BY 4.0 (autorizada por el GAD)", fecha="2025-07 a 2026-11-22",
         descripcion="Entrega del GAD Municipal de Santa Cruz (carpeta «SIG EMER»): ortofotos de dron, modelo 3D, cañadas, shapefiles, perfiles, fotos y videos.")
    for nuevo, (viejo, zona, fecha, px, mom) in ORTOS_GAD.items():
        meta(GAD / "ortofotos_geotiff" / nuevo, descripcion=f"Ortofoto de dron RGB+alfa, {zona}, {mom} del evento. Píxel {px}.", fecha=fecha, nombre_original=viejo)
    for sub, desc in (("ortofotos_geotiff", "Ortofotos de dron (PIX4Dmatic), GeoTIFF RGB+alfa, EPSG:32715, tal como las entregó el GAD."),
                      ("ortofotos_jpg_vista_previa", "Copias JPG de ortomosaicos, sin georreferencia. Solo para mirar."),
                      ("modelo3d_bellavista", "Malla 3D texturizada de Bellavista (OBJ). Coordenadas locales: sumar offset.xyz (E 797069, N 9922657, Z 307; EPSG:32715)."),
                      ("fotos_y_videos_de_campo", "Fotos (DNG, JPG) y videos de campo del GAD. Revisar si aparecen personas antes de compartir."),
                      ("vectoriales_shapefile", "Shapefiles del GAD: curvas de nivel (derivadas del Copernicus de 30 m), cortes, cauces y cañadas priorizadas."),
                      ("relieve_entregado_es_copernicus", "Relieve que venía en la entrega: es el Copernicus GLO-30 (30 m, público) recortado, no un relieve del dron."),
                      ("canadas_gpx", "Cañadas trazadas por el GAD (26 rutas; una vacía). Versión procesada en 02_capas_vectoriales_GeoJSON."),
                      ("perfiles_cortes_jpg", "Perfiles topográficos (cortes) en imagen, del GAD."),
                      ("documentos", "Documento firmado del GAD con la lista de productos cartográficos entregados."),
                      ("otros_archivos_auxiliares", "Archivos .aux.xml de ArcGIS sin su imagen (proyectos que no vinieron en la entrega).")):
        meta(GAD / sub, descripcion=desc)
    meta(GAD / "relieve_entregado_es_copernicus", crs="EPSG:4326")
    tabla = "\n".join(f"| `{n}` | {z} | {px} | {f} | {m} | `{v}` |" for n, (v, z, f, px, m) in ORTOS_GAD.items())
    leeme(GAD, f"""
# GAD Municipal de Santa Cruz: ortofotos de dron, modelo 3D y cañadas (nov-2026)

**Autor:** GAD Municipal de Santa Cruz. **Licencia:** CC BY 4.0, autorizada por el GAD. **Cita:** «GAD Municipal de Santa Cruz (2026)». Curaduría: SOS Galápagos · USFQ.

Es la carpeta «SIG EMER» que entregó el GAD, ordenada y con nombres que dicen qué es cada cosa. Los píxeles y los datos no se tocaron: solo cambiaron los nombres. El nombre original de cada archivo está en `00_INVENTARIO.csv` (columna `nombre_original`).

## Ortofotos (`ortofotos_geotiff/`)

GeoTIFF RGB + alfa, EPSG:32715 (WGS 84 / UTM 15 S), procesadas con PIX4Dmatic.

| Archivo | Zona | Píxel | Fecha | Respecto al evento | Nombre original |
|---|---|---|---|---|---|
{tabla}

**Posición:** no hay puntos de control ni reporte de calidad. Contra el DSM de 1 m de la SGIAR están corridas **1,4 a 5 m hacia el norte** (Bellavista, la peor: ≈ 2 m al oeste y 5 m al norte). Antes de medir cambios de pocos metros hay que corregirlas; SOS Galápagos tiene una transformación afín por ortofoto.

## Demás carpetas

- `ortofotos_jpg_vista_previa/`: JPG sin georreferencia, solo para mirar.
- `modelo3d_bellavista/`: malla OBJ texturizada. Coordenadas locales; suma `offset.xyz` (E 797 069, N 9 922 657, Z 307 m) para pasarlas a EPSG:32715.
- `canadas_gpx/`: cañadas trazadas por el GAD. La versión limpia en GeoJSON está en `02_capas_vectoriales_GeoJSON/03_hidrografia_cuencas_y_cauces/`.
- `vectoriales_shapefile/`: curvas de nivel (2 y 5 m), cortes, cauces y cañadas priorizadas. Las curvas salen del Copernicus de 30 m: **no tienen precisión de 2 m**.
- `relieve_entregado_es_copernicus/`: el «DEM» de la entrega es el Copernicus GLO-30 recortado (el 83 % de los píxeles es idéntico). No es relieve del dron.
- `perfiles_cortes_jpg/`, `documentos/`: perfiles en imagen y el documento firmado de la entrega.
- `fotos_y_videos_de_campo/`: fotos DNG y JPG, y videos. **Revisa si aparecen personas antes de compartir.**
- `otros_archivos_auxiliares/`: .aux.xml de ArcGIS de proyectos cuya imagen no vino.

Falta pedir al GAD: los DSM de Pix4D de estos vuelos, el reporte de calidad (puntos de control, RMSE) y el LiDAR de G3M.
""")
    # ---- ESPOL
    es = O / "ESPOL_2026-11-28_cuencas_de_interes"
    copiar(ROOT / "descargas/espol/secciones_cuenca.kmz", es / "secciones_cuenca.kmz")
    meta(es, autor="ESPOL: Maurizio Mulas, Daniel Garcés, Erwin Larreta, Victoria Rosado y Valeria Vaca", licencia="CC BY 4.0", fecha="2026-11-28", crs="EPSG:4326",
         descripcion="KMZ original: secciones alta y baja de las subcuencas SCW01, SCW02 y SCW24 y dos microcuencas alrededor de Puerto Ayora.")
    leeme(es, (ROOT / "datos/espol_cuencas/LEEME.md").read_text(encoding="utf-8"))
    # ---- USFQ Geografía
    us = O / "USFQ_Geografia_2026-11-24_cuencas_SAGA_DEM10m"
    copiar(ROOT / "descargas/usfq_geografia/GALAPAGOS-SCRUZ.zip", us / "GALAPAGOS-SCRUZ.zip")
    meta(us, autor="Instituto de Geografía USFQ (María Belén Zapata); DEM de SIGTIERRAS (MAG)", fecha="2026-11-24", crs="EPSG:32715",
         licencia="CC BY 4.0 (capas); DEM SIGTIERRAS: información pública, redistribución por confirmar",
         descripcion="ZIP original: cuencas, subcuencas y red de drenaje (shapefiles de SAGA GIS) y el DEM de 10 m de SIGTIERRAS de Santa Cruz.")
    leeme(us, (ROOT / "datos/usfq_geografia/LEEME.md").read_text(encoding="utf-8"))
    # ---- SGIAR
    sg = O / "SGIAR_2026-07_DTM_DSM_1m_Santa_Cruz"
    copiar(ROOT / "descargas/sgiar/7032308101286995205.zip", sg / "sgiar_pedido_7032308101286995205_dtm_dsm_1m.zip")
    meta(sg / "sgiar_pedido_7032308101286995205_dtm_dsm_1m.zip", nombre_original="7032308101286995205.zip")
    meta(sg, autor="SGIAR, Subsecretaría de Gestión de la Información y Análisis de Riesgo (producto Vricon/Maxar)", crs="EPSG:32715", resolucion="1 m",
         licencia="EULA Vricon/Maxar; la SGIAR autorizó redistribuirlo con la cita «DTM 1 m: SGIAR (Vricon/Maxar)»", fecha="imágenes 2020-2024; pedido 2026-07-25",
         descripcion="ZIP original del pedido: DTM (terreno) y DSM (superficie) de 1 m de Puerto Ayora, el escarpe y Bellavista, en 4 teselas.")
    leeme(sg, (ROOT / "datos/dtm_sgiar/LEEME.md").read_text(encoding="utf-8"))
    # ---- Copernicus
    cp = O / "Copernicus_DEM_GLO30_DSM_30m"
    for sub in ("dem", "dem_situacion"):
        for p in sorted((ROOT / "descargas" / sub).glob("*.tif")): copiar(p, cp / p.name)
    meta(cp, autor="Copernicus DEM GLO-30 (© DLR e.V. 2010-2014 y © Airbus 2014-2018, Comisión Europea)", licencia="Licencia Copernicus DEM (libre con atribución)",
         fecha="2011-2015", crs="EPSG:4326", resolucion="1 segundo de arco (≈ 30 m)", descripcion="Teselas 1°×1° del modelo de superficie (DSM) Copernicus GLO-30 que cubren Galápagos.")
    leeme(cp, """
# Copernicus DEM GLO-30 (DSM de 30 m)

Teselas originales de 1° × 1° del Copernicus DEM GLO-30 que cubren las islas. Es un modelo de **superficie** (incluye techos y copas de árboles), con cotas sobre el geoide EGM2008. Frente a los puntos acotados del IGM tiene un sesgo de −2 a −3 m.

**Cita:** Copernicus DEM GLO-30, © DLR e.V. 2010-2014 y © Airbus 2014-2018, proporcionado por la Comisión Europea. Licencia Copernicus DEM (libre con atribución).
""")
    # ---- IGM, OSM, GHSL/WSF, estaciones
    for nombre, sub, autor, lic, desc in FUENTES_DESCARGAS:
        dst = O / nombre
        copiar(ROOT / "descargas" / sub, dst)
        meta(dst, autor=autor, licencia=lic, descripcion=desc)
        leeme(dst, f"# {nombre.replace('_', ' ')}\n\n**Fuente:** {autor}. **Licencia:** {lic}.\n\n{desc}\n\nSon los archivos tal como se descargaron (`geodatos/descargas/{sub}/` en el repositorio `sosgalapagos-datos`).")
    meta(O, descripcion="Datos originales, tal como los entregó o publicó cada fuente. Solo se cambiaron nombres de archivo donde no decían nada.")
    leeme(O, """
# 01 · Originales por fuente

Cada subcarpeta es una fuente. Adentro están los archivos **tal como llegaron** (solo se renombró lo que no tenía un nombre legible; el nombre original está en el inventario).

| Carpeta | Fuente | Qué es |
|---|---|---|
| `GAD_Santa_Cruz_2026-11_dron_canadas/` | GAD Municipal de Santa Cruz | Ortofotos de dron (2–7,5 cm), modelo 3D, cañadas, shapefiles, fotos y videos |
| `ESPOL_2026-11-28_cuencas_de_interes/` | ESPOL (Mulas, Garcés, Larreta, Rosado, Vaca) | Cuencas de interés de Puerto Ayora (KMZ) |
| `USFQ_Geografia_2026-11-24_cuencas_SAGA_DEM10m/` | Instituto de Geografía USFQ (María Belén Zapata) | Cuencas, subcuencas y drenaje de SAGA, y el DEM de 10 m de SIGTIERRAS |
| `SGIAR_2026-07_DTM_DSM_1m_Santa_Cruz/` | SGIAR (Vricon/Maxar) | DTM y DSM de 1 m de Puerto Ayora, el escarpe y Bellavista |
| `Copernicus_DEM_GLO30_DSM_30m/` | Copernicus | DSM de 30 m de las islas |
| `IGM_cartografia_1-25000/` | IGM | Cartografía base 1:25 000 |
| `OpenStreetMap_2026-10-31/` | OpenStreetMap | Vías, edificios, hidrografía y servicios |
| `GHSL_WSF_crecimiento_urbano/` | JRC GHSL, DLR WSF | Superficie construida y su evolución |
| `Estaciones_lluvia_y_mareografo_crudos/` | Estaciones y mareógrafo de Baltra (IOC) | Series crudas |

**No se incluyen** las capas oficiales crudas de la SNGR y el MSP, porque traen nombres y teléfonos de personas; las versiones depuradas están en `02_capas_vectoriales_GeoJSON/`.
""")


# ============================================================ 02 capas vectoriales
TEMAS = {"emergencia": "01_evento_21nov_2026", "lluvia": "02_amenaza_inundacion_por_lluvia", "hidrografia": "03_hidrografia_cuencas_y_cauces",
         "puntos": "04_puntos_clave_salud_refugios_servicios", "vias": "05_vias_y_calles", "poblacion": "06_poblacion_y_edificios",
         "territorio": "07_limites_parque_y_zona_agricola", "relieve": "08_relieve", "inundacion": "09_otros_peligros_marea_oleaje_tsunami",
         "estudio_santa-cruz": "10_estudio_santa_cruz_30oct", "estudio_san-cristobal": "11_estudio_san_cristobal_30oct", "otras": "12_otras"}


def vectoriales():
    print("02 capas vectoriales")
    pub = ROOT / "publicar/mapas"
    if not (pub / "capas.json").exists(): raise SystemExit("Falta publicar/mapas/: corre antes scripts/10_publicar_web.py")
    man = json.loads((pub / "capas.json").read_text())
    vigentes, hechos = set(), set()
    for g in man["grupos"]:
        tema = TEMAS.get(g["id"], "12_otras")
        for c in g["capas"]:
            arch = c.get("archivo")
            src = pub / "datos/completo" / arch if arch else None
            if not arch or arch in hechos or not src.exists(): continue
            hechos.add(arch)
            dst = V / tema / (slug(c["titulo"]) + ".geojson")
            copiar(src, dst); vigentes.add(rel(dst))
            meta(dst, descripcion=(c["titulo"] + ". " + c.get("descripcion", "")).strip(), autor=c.get("atribucion") or c.get("fuente", ""),
                 licencia=c.get("licencia", ""), crs="EPSG:4326", nombre_original=arch)
        meta(V / tema, descripcion=g.get("titulo", ""))
    for src in sorted((pub / "datos/completo").glob("*.geojson")):    # publicadas fuera de los grupos
        if src.name in hechos: continue
        dst = V / "12_otras" / src.name
        copiar(src, dst); vigentes.add(rel(dst))
        meta(dst, crs="EPSG:4326", nombre_original=src.name, autor="SOS Galápagos · USFQ", licencia="CC BY 4.0")
    for viejo, nuevo in (("todo-completo-shp.zip", "todas_las_capas_shapefile.zip"), ("todo-completo-geojson.zip", "todas_las_capas_geojson.zip")):
        copiar(pub / "descargas/completo" / viejo, V / nuevo); vigentes.add(rel(V / nuevo))
        meta(V / nuevo, nombre_original=viejo, descripcion=f"Todas las capas en un solo ZIP ({'Shapefile' if 'shp' in nuevo else 'GeoJSON'}), con LEEME y licencia por capa.")
    for p in sorted(V.rglob("*.geojson")) if V.exists() else []:     # capas que ya no se publican
        if rel(p) not in vigentes:
            print("   retirada (ya no se publica):", rel(p))
            if not SECO: p.unlink()
    meta(V, autor="Varios (ver cada archivo)", fecha=HOY, crs="EPSG:4326",
         descripcion="Capas vectoriales listas para usar, las mismas que muestra sosgalapagos.org/riesgos/, ordenadas por tema.")
    filas = "\n".join(f"| `{t}/` | {next((g['titulo'] for g in man['grupos'] if TEMAS.get(g['id']) == t), '')} |" for t in sorted(set(TEMAS.values())))
    leeme(V, f"""
# 02 · Capas vectoriales (GeoJSON, EPSG:4326)

Son las capas del mapa de sosgalapagos.org/riesgos/ (versión publicada el {HOY}), una por archivo, ordenadas por tema. Cada GeoJSON trae dentro sus créditos (`creditos`, `atribucion`) y su `licencia`. La descripción, el autor y la licencia de cada archivo también están en `00_INVENTARIO.csv`.

| Carpeta | Tema |
|---|---|
{filas}

- `todas_las_capas_shapefile.zip` y `todas_las_capas_geojson.zip`: todo junto, con un LEEME y la licencia de cada capa.
- **Modelos de SOS Galápagos** (susceptibilidad HAND, cruces, vasos, modelo 2D, costa baja): son estimaciones propias para priorizar, **no datos oficiales**. Cada capa explica su método en la descripción.
- **Capas de científicos** (ESPOL, Instituto de Geografía USFQ) y del GAD: cita a sus autores con nombre (ver `atribucion`).
- Reportes ciudadanos: sin nombres ni teléfonos; sin verificar.
""")


# ============================================================ 03 ráster
def raster():
    print("03 ráster")
    for nombre, src, kw in (
        ("DTM_SGIAR_1m_y_5m_Santa_Cruz", ROOT / "datos/dtm_sgiar", dict(
            autor="SGIAR (Vricon/Maxar); recompresión SOS Galápagos", crs="EPSG:32715", fecha="imágenes 2020-2024",
            licencia="EULA Vricon/Maxar; redistribución autorizada con la cita «DTM 1 m: SGIAR (Vricon/Maxar)»",
            descripcion="DTM de 1 m de la SGIAR recomprimido (COG LERC, ±1 cm), su mosaico VRT y una versión promediada a 5 m.")),
        ("relieve_usado_en_los_modelos_SOS", ROOT / "datos/dem_recortes", dict(
            autor="SOS Galápagos · USFQ, sobre Copernicus, SIGTIERRAS y SGIAR", licencia="CC BY 4.0 (citar las fuentes del relieve)", crs="EPSG:4326",
            descripcion="Relieve fusionado por isla que usan el modelo HAND y el modelo 2D (30 m; en Santa Cruz con SIGTIERRAS y SGIAR; 5 m en la cobertura del DTM) y su versión con los cauces IGM «quemados» 3 m.")),
        ("foto_aerea_21nov_Puerto_Ayora_Tui_De_Roy", ROOT / "datos/foto_aerea_21nov", dict(
            autor="Foto: Tui De Roy; rectificación y estimación: SOS Galápagos", fecha="2026-11-21",
            licencia="La foto y su versión rectificada son de su autora (no CC BY); lo derivado, CC BY 4.0 citando «Foto: Tui De Roy»",
            descripcion="Foto aérea de las 14:00 del 21-nov-2026 en Puerto Ayora, rectificada, y la zona afectada y los edificios estimados a partir de ella.")),
        ("crecimiento_urbano_GHSL_WSF", ROOT / "datos/crecimiento_urbano", dict(
            autor="JRC GHSL y DLR WSF; recortes SOS Galápagos", licencia="CC BY 4.0", resolucion="10 m",
            descripcion="Fracción construida (GHSL) y año de aparición de lo construido (WSF) en Santa Cruz y San Cristóbal, con resúmenes por zona.")),
    ):
        copiar(src, R / nombre); meta(R / nombre, **kw)
    sig = R / "DEM_SIGTIERRAS_10m_Santa_Cruz"
    copiar(ROOT / "descargas/usfq_geografia/santa_cruz_sigtierras_10m.tif", sig / "dem_sigtierras_10m_santa_cruz.tif")
    meta(sig, autor="SIGTIERRAS (MAG), entregado por el Instituto de Geografía USFQ", licencia="Información pública; redistribución por confirmar", crs="EPSG:32715",
         resolucion="10 m", descripcion="DEM de 10 m de SIGTIERRAS de toda Santa Cruz (sin dato = −9999, cotas al cm). Error medio 0,52 m frente a 7 859 puntos acotados del IGM.")
    meta(R, descripcion="Rásters de relieve e imágenes ya procesados.")
    leeme(R, """
# 03 · Relieve e imágenes (ráster)

| Carpeta | Qué es | Resolución | CRS |
|---|---|---|---|
| `DTM_SGIAR_1m_y_5m_Santa_Cruz/` | Modelo del **terreno** de la SGIAR (Puerto Ayora, escarpe, Bellavista) | 1 m y 5 m | EPSG:32715 |
| `DEM_SIGTIERRAS_10m_Santa_Cruz/` | DEM de toda Santa Cruz (SIGTIERRAS) | 10 m | EPSG:32715 |
| `relieve_usado_en_los_modelos_SOS/` | Relieve fusionado que usan la HAND y el modelo 2D, por isla | 30, 10 y 5 m | EPSG:4326 |
| `foto_aerea_21nov_Puerto_Ayora_Tui_De_Roy/` | Foto aérea del 21-nov rectificada y lo estimado con ella | ≈ 0,3 m | EPSG:32715 |
| `crecimiento_urbano_GHSL_WSF/` | Superficie construida y su evolución | 10 m | EPSG:32715 |

**Cotas:** el DTM de la SGIAR queda ≈ 1 m bajo los puntos del IGM; SIGTIERRAS, ≈ 0 m; el Copernicus, ≈ 1,9 m bajo (y es de superficie). **No mezcles umbrales de un relieve con los de otro.**
Citas obligatorias: «DTM 1 m: SGIAR (Vricon/Maxar)», «DEM 10 m: SIGTIERRAS», «Foto: Tui De Roy».
""")


# ============================================================ 04 clima y mareas · 05 estudios · 06 documentación
SERIES = (   # carpeta en Drive, origen, autor, licencia, descripción
    ("clima_fcd", REPO / "clima/datos/fcd", "Fundación Charles Darwin (FCD)", "CC BY-NC-SA (uso no comercial)", "Series históricas de clima de la FCD en Puerto Ayora y Bellavista."),
    ("clima_ierse_wsn", REPO / "clima/datos/ierse-wsn", "IERSE (Universidad del Azuay), red de estaciones de Santa Cruz", "Uso con cita; revisar condiciones de la fuente", "Lluvia y clima cada 5 min, horaria y diaria de la red IERSE, con las estaciones y los archivos crudos."),
    ("clima_inamhi", REPO / "clima/datos/inamhi", "INAMHI", "Información pública con cita al INAMHI", "Historial de estaciones del INAMHI (hora continental, UTC−5)."),
    ("clima_nino", REPO / "clima/datos/nino", "NOAA (ONI, OISST, Coral Reef Watch)", "Dominio público (NOAA)", "Índices de El Niño y temperatura del mar en Galápagos."),
    ("clima_uhslc", REPO / "clima/datos/uhslc", "University of Hawaii Sea Level Center (UHSLC)", "Libre con cita", "Nivel del mar horario de las estaciones de Galápagos (fast delivery y research quality)."),
    ("mareas_Galapagos", ROOT / "datos/mareas", "SOS Galápagos · USFQ sobre IOC y UHSLC", "CC BY 4.0", "Nivel del mar cada 10 min, constituyentes de marea y pleamares y bajamares."),
)
DOCUMENTOS = (
    (REPO / "docs/modelo-hand.md", "metodo_modelo_HAND_susceptibilidad.md"),
    (REPO / "docs/paquete-drive.md", "como_se_arma_este_paquete.md"),
    (ROOT / "docs/fuentes-oficiales.md", "fuentes_de_datos.md"),
    (REPO / "LICENCIA-DATOS.md", "licencias_de_los_datos.md"),
    (REPO / "mapas-galapagos/documentacion/01-catalogo-de-capas.md", "catalogo_de_capas.md"),
    (REPO / "mapas-galapagos/documentacion/02-metodologia.md", "metodologia_de_las_capas.md"),
    (REPO / "mapas-galapagos/documentacion/03-fuentes-y-licencias.md", "fuentes_y_licencias_atribuciones.md"),
    (ROOT / "publicar/mapas/creditos.json", "creditos_autores_y_licencias.json"),
    (ZENODO_GAD, "GAD_ortofotos_ficha_para_Zenodo.md"),
)


def series_estudios_docs():
    print("04 series · 05 estudios · 06 documentación")
    for nombre, src, autor, lic, desc in SERIES:
        copiar(src, C / nombre); meta(C / nombre, autor=autor, licencia=lic, descripcion=desc)
    copiar(REPO / "clima/datos/LEEME.md", C / "LEEME_series_de_clima_detalle.md")
    gar = C / "lluvia_historica_GAR_Marburg_y_FCD"
    for p in sorted((ROOT / "datos/marburg_darwin").glob("*")):
        if p.is_file(): copiar(p, gar / p.name)
    meta(gar, autor="Universidad de Marburg (GAR) y FCD; análisis SOS Galápagos", licencia="Ver el acuerdo de datos de cada fuente",
         descripcion="Máximos anuales, períodos de retorno y gradiente con la altitud de la lluvia histórica (resúmenes; los crudos de GAR no se incluyen por su acuerdo de datos).")
    meta(C, descripcion="Series temporales de lluvia, clima, temperatura del mar y mareas.")
    leeme(C, """
# 04 · Series de clima y mareas

Horas: se guardan en **UTC**. Galápagos está en UTC−6. **INAMHI y GSC usan la hora continental (UTC−5)** aunque marquen «Z». IERSE usa UTC−6.

| Carpeta | Fuente | Licencia |
|---|---|---|
| `clima_ierse_wsn/` | IERSE (Universidad del Azuay) | Uso con cita; revisar condiciones |
| `clima_fcd/` | Fundación Charles Darwin | CC BY-NC-SA |
| `clima_inamhi/` | INAMHI | Información pública |
| `clima_nino/` | NOAA | Dominio público |
| `clima_uhslc/` | UHSLC | Libre con cita |
| `mareas_Galapagos/` | SOS Galápagos sobre IOC y UHSLC | CC BY 4.0 |
| `lluvia_historica_GAR_Marburg_y_FCD/` | U. de Marburg (GAR), FCD | Ver el acuerdo de datos |

El detalle de cada serie (campos, unidades, trampas conocidas) está en `LEEME_series_de_clima_detalle.md`.
""")
    for est in sorted((ROOT / "estudios").glob("*/datos")):
        copiar(est, E / est.parent.name)
        meta(E / est.parent.name, autor="SOS Galápagos · USFQ (citar también las fuentes de cada capa)", licencia="CC BY 4.0",
             descripcion=f"Datos del estudio «{est.parent.name}» de SOS Galápagos (análisis de gabinete; no verificado en campo salvo donde se indica).")
    meta(E, descripcion="Datos de los estudios de SOS Galápagos.")
    leeme(E, """
# 05 · Datos de los estudios de SOS Galápagos

| Carpeta | Estudio |
|---|---|
| `la-cascada/` | Vaso cerrado de La Cascada (Puerto Ayora): cuenca, cota de rebose, volumen, lluvia del 30-oct |
| `santa-cruz/` | Inundaciones del 30-oct y del 21-nov en Santa Cruz: puntos potenciales, cruces con vías, modelo 2D, ajuste con lo observado el 21-nov |
| `san-cristobal/` | Inundaciones del 30–31-oct en San Cristóbal: cañadas, tomas de agua, modelo 2D |
| `idf/` | Curvas intensidad-duración-frecuencia |
| `tormentas/` | Tormentas sintéticas |

Son **modelos y análisis propios**: sirven para priorizar, no son datos oficiales.
""")
    for src, nombre in DOCUMENTOS: copiar(src, DOC / nombre)
    meta(DOC, autor="SOS Galápagos · USFQ", licencia="CC BY 4.0", descripcion="Métodos, fuentes, licencias y créditos.")
    leeme(DOC, """
# 06 · Documentación y métodos

- `metodo_modelo_HAND_susceptibilidad.md`: cómo se calcula la susceptibilidad a inundación por quebradas, sus límites y su validación.
- `metodologia_de_las_capas.md` y `catalogo_de_capas.md`: método y contenido de cada capa.
- `fuentes_de_datos.md`: de dónde sale cada dato, con fechas.
- `licencias_de_los_datos.md` y `fuentes_y_licencias_atribuciones.md`: licencias y textos de atribución.
- `creditos_autores_y_licencias.json`: registro de autores, instituciones y licencias que usa el mapa.
- `GAD_ortofotos_ficha_para_Zenodo.md`: ficha de las ortofotos del GAD preparada para Zenodo.
- `como_se_arma_este_paquete.md`: cómo se genera y actualiza este paquete desde el repositorio.
""")


# ============================================================ inventario y LEEME general
FORMATO = {".tif": "GeoTIFF", ".tiff": "GeoTIFF", ".geojson": "GeoJSON", ".zip": "ZIP", ".kmz": "KMZ", ".gpx": "GPX", ".shp": "Shapefile (.shp)",
           ".dbf": "Shapefile (.dbf)", ".shx": "Shapefile (.shx)", ".prj": "Shapefile (.prj)", ".cpg": "Shapefile (.cpg)", ".qmd": "Metadatos QGIS",
           ".csv": "CSV", ".gz": "Comprimido (gzip)", ".json": "JSON", ".md": "Texto (Markdown)", ".pdf": "PDF", ".jpg": "JPEG", ".png": "PNG",
           ".dng": "Foto RAW (DNG)", ".mov": "Video (MOV)", ".mp4": "Video (MP4)", ".obj": "Malla 3D (OBJ)", ".mtl": "Material 3D (MTL)",
           ".xyz": "Texto (desplazamiento)", ".vrt": "Mosaico GDAL (VRT)", ".xml": "XML", ".html": "HTML", ".pbf": "OpenStreetMap PBF", ".txt": "Texto"}


def heredado(r, clave):
    partes = Path(r).parts
    for i in range(len(partes), 0, -1):
        v = META.get(str(Path(*partes[:i])), {}).get(clave)
        if v: return v
    return ""


def info_archivo(p):
    crs = res = el = ""
    try:
        if p.suffix.lower() in (".tif", ".tiff"):
            import rasterio
            with rasterio.open(p) as d:
                crs = f"EPSG:{d.crs.to_epsg()}" if d.crs and d.crs.to_epsg() else ""
                res = f"{abs(d.res[0]):.4g} {'°' if d.crs and d.crs.is_geographic else 'm'}; {d.width}×{d.height}; {d.count} banda(s)"
        elif p.suffix.lower() == ".geojson" and p.stat().st_size < 60e6:
            fs = json.loads(p.read_text())["features"]
            el = f"{len(fs)} ({', '.join(sorted({f['geometry']['type'] for f in fs if f.get('geometry')}))})"
    except Exception as e:
        res = f"(no se pudo leer: {type(e).__name__})"
    return crs, res, el


def sha256(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(8 << 20), b""): h.update(b)
    return h.hexdigest()


def inventario():
    print("inventario")
    inv = D / "00_INVENTARIO.csv"
    previo = {}
    if inv.exists():   # conserva nombres originales y huellas ya calculadas de archivos que no cambiaron
        t = inv.stat().st_mtime
        for f in csv.DictReader(open(inv, encoding="utf-8-sig")): previo[f["ruta"]] = (f, t)
    filas = []
    for p in sorted(D.rglob("*")):
        if not p.is_file() or p.name.startswith((".", "~")) or (p.parent == D and p.name.startswith("00_")): continue
        r = rel(p); m = META.get(r, {}); viejo, t = previo.get(r, ({}, 0))
        crs, res, el = info_archivo(p)
        igual = viejo and float(viejo.get("tamano_MB") or -1) == round(p.stat().st_size / 1e6, 3) and p.stat().st_mtime <= t
        filas.append({
            "ruta": r, "carpeta_principal": r.split("/")[0], "archivo": p.name,
            "descripcion": m.get("descripcion") or heredado(r, "descripcion"),
            "autor_o_fuente": m.get("autor") or heredado(r, "autor"),
            "licencia": m.get("licencia") or heredado(r, "licencia"),
            "fecha_del_dato": m.get("fecha") or heredado(r, "fecha"),
            "formato": FORMATO.get(p.suffix.lower(), p.suffix.lstrip(".").upper() or "—"),
            "crs": crs or m.get("crs") or heredado(r, "crs"),
            "resolucion": res or heredado(r, "resolucion"), "elementos": el,
            "tamano_MB": round(p.stat().st_size / 1e6, 3),
            "nombre_original": m.get("nombre_original") or viejo.get("nombre_original", ""),
            "sha256": viejo.get("sha256", "") if igual else ("" if SIN_HASH else sha256(p))})
    if not SECO:
        with open(inv, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=list(filas[0])); w.writeheader(); w.writerows(filas)
    return filas


def leeme_general(filas):
    tam = {}
    for f in filas: tam[f["carpeta_principal"]] = tam.get(f["carpeta_principal"], 0) + f["tamano_MB"]
    def gb(k): v = tam.get(k, 0); return f"{v / 1000:.1f} GB" if v >= 1000 else f"{v:.0f} MB"
    if SECO: return
    (D / "00_LEEME.md").write_text(f"""# SOS Galápagos · Datos de las inundaciones de 2026 en Galápagos

Paquete de datos para investigación de **SOS Galápagos · Universidad San Francisco de Quito (USFQ)**, actualizado el {HOY}. Reúne los datos originales que entregaron instituciones y universidades, las capas procesadas del mapa sosgalapagos.org/riesgos/, el relieve, las series de clima y mareas, y los datos de los estudios.

Contacto: Julián Maya <jamaya@usfq.edu.ec>.

## Estructura

| Carpeta | Qué hay | Tamaño |
|---|---|---|
| `01_originales_por_fuente/` | Lo que entregó o publicó cada fuente, tal como llegó (GAD de Santa Cruz, ESPOL, Instituto de Geografía USFQ, SGIAR, Copernicus, IGM, OpenStreetMap, GHSL/WSF, estaciones) | {gb('01_originales_por_fuente')} |
| `02_capas_vectoriales_GeoJSON/` | Las capas del mapa, una por archivo, ordenadas por tema, con créditos y licencia adentro | {gb('02_capas_vectoriales_GeoJSON')} |
| `03_raster_relieve_e_imagenes/` | DTM de 1 m de la SGIAR, DEM de 10 m de SIGTIERRAS, relieve de los modelos, foto aérea del 21-nov, crecimiento urbano | {gb('03_raster_relieve_e_imagenes')} |
| `04_series_clima_y_mareas/` | Lluvia, clima, El Niño y mareas | {gb('04_series_clima_y_mareas')} |
| `05_estudios_SOS_datos/` | Datos de los estudios de SOS Galápagos | {gb('05_estudios_SOS_datos')} |
| `06_documentacion_y_metodos/` | Métodos, fuentes, licencias y créditos | {gb('06_documentacion_y_metodos')} |
| `00_INVENTARIO.csv` | **Un renglón por archivo** ({len(filas)} archivos): descripción, autor, licencia, fecha, formato, CRS, resolución, elementos, tamaño, nombre original y SHA-256 | — |

Cada carpeta tiene su `LEEME.md`. El inventario se abre en Google Sheets o Excel (UTF-8).

## Cómo citar

- **Este paquete:** SOS Galápagos · Universidad San Francisco de Quito (USFQ) ({HOY[:4]}). *Datos de las inundaciones de 2026 en Galápagos.* Julián Maya <jamaya@usfq.edu.ec>.
- **Cada dato de terceros se cita a su autor**, como indica el inventario (columna `autor_o_fuente`):
  - «DTM 1 m: SGIAR (Vricon/Maxar)»;
  - «DEM 10 m: SIGTIERRAS»;
  - «Foto: Tui De Roy»;
  - «GAD Municipal de Santa Cruz»;
  - «ESPOL: Maurizio Mulas, Daniel Garcés, Erwin Larreta, Victoria Rosado y Valeria Vaca»;
  - «Instituto de Geografía USFQ (María Belén Zapata)»;
  - «© colaboradores de OpenStreetMap»;
  - «Copernicus DEM GLO-30 © DLR, Airbus».

## Licencias

- Lo propio de SOS Galápagos: **CC BY 4.0**.
- Lo de terceros conserva su licencia, que prevalece (columna `licencia` del inventario).
  - OpenStreetMap obliga a compartir lo derivado bajo ODbL.
  - La serie de la FCD no admite uso comercial.
- El DTM de la SGIAR se puede redistribuir citándola.
- La redistribución del DEM de SIGTIERRAS **está por confirmar**.

## Advertencias

- **Modelo ≠ dato oficial.** La susceptibilidad HAND, las cuencas y cauces de SOS, la costa baja, los vasos, los cruces y el modelo 2D son estimaciones propias para priorizar. No son delimitaciones oficiales ni tienen período de retorno.
- **Ortofotos del GAD:** sin puntos de control. Están corridas 1,4 a 5 m hacia el norte frente al DSM de la SGIAR.
- **Coordenadas:** lo vectorial va en EPSG:4326. Los rásters de Santa Cruz, en EPSG:32715 (UTM 15 S), salvo donde se indica.
- **Horas:** en UTC. Galápagos está en UTC−6.
- **Privacidad:**
  - No se incluyen las capas oficiales crudas que traen nombres y teléfonos.
  - Los reportes ciudadanos no llevan nombres.
  - Las fotos y videos de campo del GAD pueden mostrar personas: revísalos antes de compartirlos.
- **No incluido:**
  - los crudos de lluvia de GAR (Universidad de Marburg), por su acuerdo de datos;
  - la versión COG de las ortofotos del GAD, que tiene los mismos píxeles que los GeoTIFF de `01_originales_por_fuente/`.
""", encoding="utf-8")


if __name__ == "__main__":
    print("Carpeta de Drive:", D)
    originales(); vectoriales(); raster(); series_estudios_docs()
    if SECO:
        for r in COPIADOS: print("   copiaría:", r)
    filas = inventario(); leeme_general(filas)
    print(f"{'(seco) ' if SECO else ''}{len(COPIADOS)} archivos nuevos o cambiados; paquete: {len(filas)} archivos, {sum(f['tamano_MB'] for f in filas) / 1000:.1f} GB")
