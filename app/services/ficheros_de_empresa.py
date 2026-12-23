"""Ficheros de una empresa en los almacenes: dónde se apuntan y cómo se borran en su baja (PENDIENTE 99, RGPD).

La purga de una empresa (`baja_de_empresa_service.purgar`) borraba todas sus filas y dejaba sus ficheros en los
almacenes: documentos y sus versiones, adjuntos del chat, logotipo, actas, justificantes de gastos, informes y
certificados del portal, audio de reuniones... Ahora:

1. **Antes** de borrar las filas, `recoger` lee las claves de las columnas de `COLUMNAS_CON_FICHERO` (una consulta
   por tabla, solo filas de la empresa) y `destinos` fija dónde están (también el destino propio de la empresa,
   PENDIENTE 52: después ya no se sabría, su configuración se borra con ella).
2. **Tras el `commit`**, `borrar` borra cada clave en todos sus destinos y barre las carpetas de la empresa
   (`PREFIJOS_DE_EMPRESA`): lo que no está en ninguna columna (miniaturas, restos de subidas a medias) también se va.
   Un fallo no deshace la purga (las filas ya no están): se registra con la clave y se cuenta.

Una clave que también apunta una fila de OTRA empresa no se borra (ni la carpeta que la contiene).

Tres almacenes:

- `documentos`: `s3_service.file_storage` (plataforma y destino propio de la empresa).
- `chat`: `collaboration._storage.storage` (adjuntos del chat interno, del portal y del chat en vivo; D-27: sus
  versiones están en `document_versions` con `almacen = 'chat'`).
- `reuniones`: `reuniones.almacen` (audio de las reuniones, disco local, retención corta).

**Lista única**: `COLUMNAS_CON_FICHERO`. Vigilante: `tests/test_ficheros_de_empresa_99.py` falla si aparece una
columna con nombre de clave de almacén sin declarar o un fichero nuevo que escribe en un almacén sin decir en qué
columna guarda la clave. Documentado en `docs/INVENTARIO_GRC_BPM.md` §7.52 y `docs/ALMACENAMIENTO.md` §5.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Optional

import sqlalchemy as sa
from sqlalchemy.orm import Session
from app.db.base import Base

logger = logging.getLogger(__name__)

DOCUMENTOS, CHAT, REUNIONES = "documentos", "chat", "reuniones"
ALMACENES = (DOCUMENTOS, CHAT, REUNIONES)


@dataclass(frozen=True)
class ColumnaDeFichero:
    """Una columna que guarda la clave de un fichero. `almacen_en`: columna de la fila que dice en qué almacén está
    (si no, `almacen`)."""
    tabla: str
    columna: str
    almacen: str = DOCUMENTOS
    almacen_en: Optional[str] = None

    @property
    def nombre(self) -> str:
        return f"{self.tabla}.{self.columna}"


#: Todas las columnas con claves de los almacenes. Toda tabla aquí tiene `organization_id`.
COLUMNAS_CON_FICHERO: tuple[ColumnaDeFichero, ...] = (
    # Gestor documental: documentos, adjuntos de los módulos (gastos, cuaderno, demanda, ausencias, proveedores,
    # tickets, evidencias de auditorías, actas de ALM y de reuniones, grabaciones del portal) y del chat.
    ColumnaDeFichero("document_versions", "file_key", almacen_en="almacen"),
    ColumnaDeFichero("org_brandings", "logo_clave"),                        # PENDIENTE 96: logotipo de la empresa
    ColumnaDeFichero("portal_informes_ejecutivos", "pdf_clave"),            # portal de valor: informe del mes
    ColumnaDeFichero("training_courses", "contenido_clave"),                # portal de servicio: material del curso
    ColumnaDeFichero("user_certifications", "pdf_clave"),                   # portal de servicio: certificado
    ColumnaDeFichero("collaboration_recordings", "storage_key", almacen=CHAT),
    ColumnaDeFichero("ai_meeting_audio", "storage_key", almacen=REUNIONES),
)

#: Carpetas de la empresa en cada almacén: se barren enteras tras borrar las claves.
PREFIJOS_DE_EMPRESA: dict[str, tuple[str, ...]] = {
    DOCUMENTOS: ("documents/{org}/", "portal_valor/{org}/"),
    CHAT: ("{org}/", "portal-chat/{org}/", "livechat/{org}/"),
    REUNIONES: ("{org}/",),
}

#: (método que borra una clave, si admite `estricto`, método que borra una carpeta) de cada almacén.
_METODOS: dict[str, tuple[str, bool, str]] = {
    DOCUMENTOS: ("delete_file", True, "delete_prefix"),
    CHAT: ("delete", True, "delete_prefix"),
    REUNIONES: ("borrar", False, "borrar_prefijo"),
}

_LOTE = 500


@dataclass
class FicherosDeEmpresa:
    """Lo recogido antes de la purga: claves por almacén y las que también son de otra empresa (no se borran)."""
    claves: dict[str, set] = field(default_factory=lambda: {a: set() for a in ALMACENES})
    compartidas: dict[str, set] = field(default_factory=lambda: {a: set() for a in ALMACENES})


# ── Recoger (antes de borrar las filas) ──────────────────────────────────────────────────────────────────────────

def _tabla(decl: ColumnaDeFichero):
    return Base.metadata.tables[decl.tabla]


def _almacen_de(decl: ColumnaDeFichero, fila) -> str:
    if decl.almacen_en and len(fila) > 1 and fila[1] in ALMACENES:
        return fila[1]
    return decl.almacen


def _de_otra_empresa(db: Session, org: str, candidatas: set) -> set:
    """Las claves de `candidatas` que también apunta una fila de otra empresa (por lotes)."""
    if not candidatas:
        return set()
    otras: set = set()
    lista = sorted(candidatas)
    for decl in COLUMNAS_CON_FICHERO:
        t = _tabla(decl)
        col = t.c[decl.columna]
        for i in range(0, len(lista), _LOTE):
            otras.update(c for (c,) in db.execute(sa.select(col).where(
                t.c.organization_id != org, col.in_(lista[i:i + _LOTE]))))
    return otras


def recoger(db: Session, org: str) -> FicherosDeEmpresa:
    """Las claves de la empresa en `COLUMNAS_CON_FICHERO` (una consulta por tabla). Sin filtro de tenant: lo llama
    la purga dentro de `sin_filtro_de_tenant`."""
    out = FicherosDeEmpresa()
    for decl in COLUMNAS_CON_FICHERO:
        t = _tabla(decl)
        col = t.c[decl.columna]
        columnas = [col] + ([t.c[decl.almacen_en]] if decl.almacen_en else [])
        for fila in db.execute(sa.select(*columnas).where(t.c.organization_id == org, col.isnot(None), col != "")):
            out.claves[_almacen_de(decl, fila)].add(fila[0])
    otras = _de_otra_empresa(db, org, set().union(*out.claves.values()))
    for almacen in ALMACENES:
        out.compartidas[almacen] = out.claves[almacen] & otras
        out.claves[almacen] -= otras
    if otras:
        logger.warning("baja de empresa %s: %d ficheros también son de otra empresa; no se borran", org, len(otras))
    return out


def _almacen_del_chat():
    # import tardío: los tests sustituyen `storage`
    from app.services.collaboration._storage import storage
    return storage


def _almacen_de_reuniones():
    # import tardío: `almacen` es aquí el nombre de parámetro de varias funciones
    from app.services.reuniones import almacen
    return almacen


def destinos(db: Session, org: str) -> dict[str, list]:
    """Dónde están los ficheros de la empresa, fijado ANTES de borrar sus filas (su destino propio incluido)."""
    from app.services import s3_service
    almacen = s3_service.file_storage
    de_la_empresa = getattr(almacen, "destinos_de_empresa", None)   # un almacén sin enrutador: él mismo
    return {DOCUMENTOS: list(de_la_empresa(org, db=db)) if de_la_empresa else [almacen],
            CHAT: [_almacen_del_chat()], REUNIONES: [_almacen_de_reuniones()]}


# ── Borrar (tras el commit de la purga) ──────────────────────────────────────────────────────────────────────────

def _borrar_clave(almacen: str, lista: list, clave: str, org: str) -> bool:
    """Borra la clave en todos los destinos; False si alguno falló (queda en el registro con la clave)."""
    metodo, estricto, _ = _METODOS[almacen]
    extra = {"estricto": True} if estricto else {}
    ok = True
    for destino in lista:
        try:
            getattr(destino, metodo)(clave, **extra)
        except Exception:  # un fichero que falla no para la baja; queda contado y registrado
            logger.error("baja de empresa %s: no se pudo borrar %s (almacén %s)", org, clave, almacen, exc_info=True)
            ok = False
    return ok


def _barrer(res: dict, almacen: str, lista: list, prefijo: str, org: str) -> None:
    """Borra la carpeta `prefijo` en cada destino que sabe hacerlo."""
    metodo = _METODOS[almacen][2]
    for destino in lista:
        if not hasattr(destino, metodo):
            continue
        try:
            res["en_carpetas"] += int(getattr(destino, metodo)(prefijo) or 0)
        except Exception:  # como `_borrar_clave`
            logger.error("baja de empresa %s: no se pudo barrer %s (almacén %s)", org, prefijo, almacen,
                         exc_info=True)
            res["carpetas_fallidas"] += 1


def _barrer_carpetas(res: dict, org: str, recogido: FicherosDeEmpresa, lista_por_almacen: dict) -> None:
    for almacen, plantillas in PREFIJOS_DE_EMPRESA.items():
        for plantilla in plantillas:
            prefijo = plantilla.format(org=org)
            if any(c.startswith(prefijo) for c in recogido.compartidas[almacen]):
                logger.warning("baja de empresa %s: %s tiene ficheros de otra empresa; no se barre", org, prefijo)
                res["carpetas_omitidas"] += 1
                continue
            _barrer(res, almacen, lista_por_almacen.get(almacen, []), prefijo, org)


def borrar(org: str, recogido: FicherosDeEmpresa, lista_por_almacen: dict) -> dict:
    """Borra los ficheros recogidos y barre las carpetas de la empresa. Nunca lanza: devuelve el resumen.

    `borrados`/`fallidos`: claves de las columnas; `en_carpetas`: ficheros que quedaban en sus carpetas (sin fila);
    `compartidos`: claves que también son de otra empresa (no se tocan)."""
    res = {"claves": 0, "borrados": 0, "fallidos": 0, "en_carpetas": 0, "carpetas_fallidas": 0,
           "carpetas_omitidas": 0, "compartidos": sum(len(v) for v in recogido.compartidas.values())}
    for almacen, claves in recogido.claves.items():
        for clave in sorted(claves):
            res["claves"] += 1
            ok = _borrar_clave(almacen, lista_por_almacen.get(almacen, []), clave, org)
            res["borrados" if ok else "fallidos"] += 1
    _barrer_carpetas(res, org, recogido, lista_por_almacen)
    try:
        from app.services.almacen_por_empresa import olvidar
        olvidar(org)
    except Exception:  # solo es la caché de su configuración
        logger.debug("baja de empresa %s: no se pudo olvidar la configuración del almacén", org, exc_info=True)
    return res


__all__ = ["ALMACENES", "CHAT", "COLUMNAS_CON_FICHERO", "ColumnaDeFichero", "DOCUMENTOS", "FicherosDeEmpresa",
           "PREFIJOS_DE_EMPRESA", "REUNIONES", "borrar", "destinos", "recoger"]
