"""Valores de fábrica de los catálogos comunes: siempre filas GLOBALES (30-11-2026).

Docs: docs/seguridad/multitenant.md §7.5. Los catálogos con
`_tenant_filter_include_global` (tipos y estados de proyecto, estados de tarea,
sectores, categorías de gasto, tipos de servicio y unidades de proveedor,
conectores del marketplace) se siembran la primera vez que alguien los abre.
Antes, esa siembra escribía filas sin empresa y el sellado decidía: en estado
`libre` (el superadmin sin empresa) quedaban globales; en estado `empresa` (un
usuario de una empresa o, desde B2, el superadmin con empresa elegida) quedaban
como propias de esa empresa y la siguiente empresa volvía a sembrar su copia.

Ahora los valores de fábrica son de la plataforma pase lo que pase: se escriben
como filas globales (`fila_de_plataforma`, solo durante el bloque, y solo con
los valores fijos del código) y cada empresa los lee junto a los suyos. Editar o
desactivar un global sigue siendo cosa del superadmin
(`settings_service.catalogos._exigir_propio`).

Lo que es de cada empresa (biblioteca de Certificaciones, auditorías, BPM, SoD,
roles, tipos de tarea, numeración…) se sigue sembrando en su empresa: ver la
tabla de §7.5.
"""
from __future__ import annotations

import logging
from typing import Iterable

logger = logging.getLogger(__name__)

MOTIVO = "catálogo de fábrica: valores globales comunes"


def sembrar_globales_si_faltan(db, modelo, filas: Iterable[dict], filtro=None) -> int:
    """Siembra `filas` como valores GLOBALES de `modelo` si quien mira no ve ninguno.

    Devuelve cuántas filas creó. Confirma (como la siembra de antes). Si ya hay
    globales (otra petición las sembró a la vez), no hace nada.

    `filtro`: condición que delimita el catálogo cuando el modelo guarda más cosas (D-29: los estados
    de tarea del catálogo son las filas de `WorkflowState` sin proyecto).
    """
    def _consulta(q):
        return q.filter(filtro) if filtro is not None else q

    if _consulta(db.query(modelo)).count() > 0:   # visibles: globales + propios de la empresa
        return 0
    from sqlalchemy.exc import IntegrityError
    from app.db.contexto_de_tenant import contexto_de_sistema
    from app.services.acceso_de_superadmin import fila_de_plataforma
    filas = list(filas)
    try:
        with fila_de_plataforma(db), contexto_de_sistema(db, MOTIVO):
            if _consulta(db.query(modelo.id)).filter(modelo.organization_id.is_(None)).first() is not None:
                return 0
            for fila in filas:
                db.add(modelo(**{**fila, "organization_id": None}))
            # Dentro del bloque: el sellado del flush ve `fila_global` y no las mete en la empresa.
            db.flush()
        db.commit()
    except IntegrityError:
        db.rollback()
        logger.info("catálogo de fábrica %s: otra petición lo sembró a la vez", modelo.__name__)
        return 0
    return len(filas)
