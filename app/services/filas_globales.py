"""Asignar a su empresa las filas de `app_settings` que se escribieron como globales (29-11-2026).

Docs: docs/seguridad/multitenant.md §6.6. Antes de la revisión multitenant del
29-11-2026, seis servicios guardaban su estado en `app_settings` buscando solo
por la clave y creaban filas SIN empresa (`organization_id IS NULL`), que
leían todas. El código ya está arreglado (`settings_service.por_empresa`); las
filas antiguas siguen ahí como respaldo de lectura y una empresa no puede
cambiarlas (403 `valor_sistema_no_editable`).

Este módulo decide, fila a fila y solo entre las claves de esos servicios, a
qué empresa pertenece cada una:

| Clave | Empresa deducida de |
|---|---|
| `bi.embed.tokens.<org>`, `bi.embed.config.<org>` | el sufijo |
| `bi.versioning.meta.<dataset>.<org>`, `bi.versioning.data.<dataset>.<v>.<org>` | el sufijo |
| `bi.etl.sync_data.<dataset>.<org>` | el sufijo |
| `sd.auto_resolution.<algo>::<org>` | el sufijo (`::global` no es una empresa) |
| `report_templates:<user_id>` | la empresa de ficha de ese usuario |
| `sd.change.{rollout,impact,rollback,testing,comms}.<change_id>` | la empresa del cambio |

Las claves heredadas sin empresa (`sd.auto_resolution.feedback_stats`,
`.config`, `.job_runtime`, `.job_history` sin `::`) no se pueden atribuir: se
dejan y se anotan (`no_deducible`). La marca del aviso de rotación de claves es
global por diseño y no se mira.

Resultado por fila: `asignada`, `conflicto` (la empresa ya tiene su propia fila
con esa clave: manda la suya y la global se deja), `no_deducible` u
`org_inexistente`. Idempotente: solo mira filas con `organization_id IS NULL`;
una vez asignadas ya no lo son. Sin `aplicar` no escribe nada.
"""
from __future__ import annotations

from app.db.buscar_texto import empieza_por
import re
from typing import Optional

_SUFIJO = (
    re.compile(r"^bi\.embed\.(?:tokens|config)\.(?P<org>[^.]+)$"),
    re.compile(r"^bi\.versioning\.(?:meta|data)\..+\.(?P<org>[^.]+)$"),
    re.compile(r"^bi\.etl\.sync_data\..+\.(?P<org>[^.]+)$"),
    re.compile(r"^sd\.auto_resolution\.[a-z_]+::(?P<org>.+)$"),
)
_USUARIO = re.compile(r"^report_templates:(?P<user>.+)$")
_CAMBIO = re.compile(r"^sd\.change\.(?:rollout|impact|rollback|testing|comms)\.(?P<change>.+)$")
#: Claves heredadas que nunca llevaron empresa.
_HEREDADAS = re.compile(r"^sd\.auto_resolution\.(?:feedback_stats|config|job_runtime|job_history)$")

#: Prefijos que se miran (el resto de filas globales son catálogo o plataforma).
PREFIJOS = ("bi.embed.", "bi.versioning.", "bi.etl.sync_data.", "sd.auto_resolution.",
            "report_templates:", "sd.change.")


def deducir(db, clave: str) -> tuple[Optional[str], str]:
    """(empresa, motivo) de una clave; empresa None si no se puede deducir."""
    from app.models.service_desk.changes import ITSMChangeRequest
    from app.models.user import User
    for patron in _SUFIJO:
        m = patron.match(clave)
        if m:
            org = m.group("org")
            return (None, "sufijo_global") if org == "global" else (org, "sufijo")
    m = _USUARIO.match(clave)
    if m:
        fila = db.query(User.organization_id).filter(User.id == m.group("user")).first()
        return (fila[0], "usuario") if fila and fila[0] else (None, "usuario_sin_empresa")
    m = _CAMBIO.match(clave)
    if m:
        fila = db.query(ITSMChangeRequest.organization_id).filter(ITSMChangeRequest.id == m.group("change")).first()
        return (fila[0], "cambio") if fila and fila[0] else (None, "cambio_inexistente")
    if _HEREDADAS.match(clave):
        return None, "clave_heredada_sin_empresa"
    return None, "patron_desconocido"


def asignar(db, *, aplicar: bool = False) -> list[dict]:
    """Recorre las filas globales de esos servicios y devuelve qué se hace con cada una.

    `db` es una sesión con contexto de sistema declarado (lee y escribe filas de
    todas las empresas). Con `aplicar`, asigna y confirma; si no, solo informa.
    """
    from sqlalchemy import or_

    from app.models.mfa import Organization
    from app.models.settings import AppSetting

    empresas = {o for (o,) in db.query(Organization.id).all()}
    filas = db.query(AppSetting).filter(
        AppSetting.organization_id.is_(None),
        or_(*[empieza_por(AppSetting.key, p) for p in PREFIJOS]),
    ).order_by(AppSetting.key).all()
    informe = []
    for fila in filas:
        org, motivo = deducir(db, fila.key)
        if org is None:
            accion = "no_deducible"
        elif org not in empresas:
            accion, motivo = "org_inexistente", motivo
        elif db.query(AppSetting.id).filter(AppSetting.key == fila.key, AppSetting.organization_id == org).first():
            accion = "conflicto"
        else:
            accion = "asignada"
            if aplicar:
                fila.organization_id = org
        informe.append({"id": fila.id, "clave": fila.key, "accion": accion, "empresa": org, "motivo": motivo})
    if aplicar:
        db.commit()
    return informe


def resumen(informe: list[dict]) -> dict:
    salida: dict = {}
    for f in informe:
        salida[f["accion"]] = salida.get(f["accion"], 0) + 1
    return salida
