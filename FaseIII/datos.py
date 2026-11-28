"""Contrato de los conjuntos congelados de VidaSegura ES V3."""

import csv
import hashlib
import io
from zipfile import ZipFile

from modelo import PAQUETE, REVISION, comprobar_sha

ESQUEMA_SINTETICO = (
    "id", "consulta_es", "categoria", "grupo_particion", "rol", "procedencia",
    "id_documental_base", "paginas_pdf", "clausula", "sha256_documento",
)
ESQUEMA_DIAGNOSTICO = ("id", "pregunta", "categoria_referencia", "observaciones")
CONJUNTOS = {
    "desarrollo_v3.csv": (448, ESQUEMA_SINTETICO, ESQUEMA_SINTETICO[:6]),
    "prueba_sintetica_63.csv": (63, ESQUEMA_SINTETICO, ESQUEMA_SINTETICO[:6]),
    "referencia_humana_74.csv": (74, ESQUEMA_DIAGNOSTICO, ESQUEMA_DIAGNOSTICO[:3]),
}


def validar_conjunto(nombre, contenido):
    cantidad, esquema, obligatorios = CONJUNTOS[nombre]
    lector = csv.DictReader(io.StringIO(contenido.decode("utf-8-sig"), newline=""), strict=True)
    if tuple(lector.fieldnames or ()) != esquema:
        raise ValueError(f"{nombre}: encabezado inválido")
    filas = list(lector)
    if len(filas) != cantidad:
        raise ValueError(f"{nombre}: se esperaban {cantidad} filas")
    ids = set()
    for numero, fila in enumerate(filas, start=2):
        if None in fila or None in fila.values() or any(not fila[c].strip() for c in obligatorios):
            raise ValueError(f"{nombre}: campos faltantes o inválidos en fila {numero}")
        identificador = fila["id"].strip()
        if identificador in ids:
            raise ValueError(f"{nombre}: ID duplicado en fila {numero}")
        ids.add(identificador)
        if fila[esquema[2]] not in REVISION["categorias"]:
            raise ValueError(f"{nombre}: categoría inválida en fila {numero}")
    if {fila[esquema[2]] for fila in filas} != set(REVISION["categorias"]):
        raise ValueError(f"{nombre}: cobertura de categorías incompleta")
    return filas


def validar_separacion(desarrollo, sinteticas):
    for columna in ("id", "consulta_es", "grupo_particion"):
        claves_desarrollo = {" ".join(fila[columna].casefold().split()) for fila in desarrollo}
        claves_prueba = {" ".join(fila[columna].casefold().split()) for fila in sinteticas}
        if claves_desarrollo & claves_prueba:
            raise ValueError(f"Desarrollo y prueba sintética comparten {columna}")


def validar_paquete_datos():
    datos = PAQUETE.read_bytes()
    comprobar_sha(datos, REVISION["paquete_sha256"])
    resultados = {}
    conjuntos = {}
    with ZipFile(io.BytesIO(datos)) as paquete:
        for nombre in CONJUNTOS:
            contenido = paquete.read(f"VidaSegura_ES_V3/insumos/{nombre}")
            filas = validar_conjunto(nombre, contenido)
            conjuntos[nombre] = filas
            resultados[nombre] = {
                "filas": len(filas),
                "sha256": hashlib.sha256(contenido).hexdigest(),
            }
    validar_separacion(conjuntos["desarrollo_v3.csv"], conjuntos["prueba_sintetica_63.csv"])
    return resultados
