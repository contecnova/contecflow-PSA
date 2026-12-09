"""Vínculo por persona entre contecflow y el bot de Teams (29-11-2026, docs/seguridad/multitenant.md §6.2).

Antes el bot de Teams identificaba a quien escribe por su NOMBRE VISIBLE
(`from.name`) dentro de la empresa del tenant. El nombre lo elige cada uno (y
en un tenant puede haber dos «Ana García»): bastaba con llamarse como otra
persona para actuar como ella (ver y resolver tickets, leer la base de
conocimiento).

Ahora identifica SOLO por el vínculo `(tenant, from.aadObjectId)`, los dos
firmados por Microsoft en la actividad del Bot Framework:

1. La persona pide un código en contecflow (Perfil › Seguridad › Teams;
   `POST /bots/teams/codigo`). Vale 30 minutos y solo se guarda su huella.
2. Escribe al bot `vincular <código>`. El código dice la persona y la empresa;
   la actividad firmada dice el tenant y el `aadObjectId`. Si la empresa tiene
   `TEAMS_TENANT_ID`, el tenant tiene que ser ese.
3. Desde ese momento el bot la reconoce por el `aadObjectId`. Sin vínculo no
   identifica a nadie y contesta cómo vincularse.

Cada alta y baja de vínculo queda en la auditoría (`BOT_VINCULO_*`). La persona
quita el suyo; quien administra integraciones ve y quita los de su empresa.
Al desactivar a la persona o quitarle la empresa, el vínculo deja de valer
(se comprueba en cada mensaje) y la supresión RGPD lo borra (clave ajena en cascada).
"""
from __future__ import annotations

import logging
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Optional

from app.core.codigos_de_error import error

logger = logging.getLogger(__name__)

CANAL = "teams"


@contextmanager
def _entre_empresas(db):
    """El vínculo se busca antes de saber la empresa: la dice el vínculo."""
    from app.db.session import sin_filtro_de_tenant
    with sin_filtro_de_tenant(db):
        yield


def _tenant(v: Optional[str]) -> str:
    return (v or "").strip().lower()


def _auditar(db, usuario, accion: str, vinculo_id: Optional[str], **datos) -> None:
    from app.services.audit import audit_log
    audit_log(db, usuario, accion, "vinculo_de_bot", vinculo_id, CANAL, new_values=datos or None)


def generar_codigo(db, usuario) -> dict:
    """Código de un solo uso para escribir `vincular <código>` al bot."""
    from app.services.identificadores_reclamables import MINUTOS_DE_VALIDEZ, crear_codigo
    if not getattr(usuario, "organization_id", None):
        raise error(409, "empresa_requerida")
    codigo = crear_codigo(db, usuario, "vincular_bot", clave=CANAL)
    _auditar(db, usuario, "BOT_VINCULO_CODIGO", None)
    db.commit()
    return {"codigo": codigo, "orden": f"vincular {codigo}", "caduca_en_minutos": MINUTOS_DE_VALIDEZ}


def _tenant_de_la_empresa(db, org_id: str) -> str:
    from app.services.settings_service import get_runtime_str
    return _tenant(get_runtime_str(db, "TEAMS_TENANT_ID", org_id))


def vincular_desde_teams(db, tenant_id: Optional[str], aad_object_id: Optional[str],
                         nombre_visible: Optional[str], codigo: str) -> tuple[bool, str]:
    """`vincular <código>` escrito al bot. Devuelve (hecho, código del mensaje)."""
    from app.db.session import con_empresa
    from app.models.cierres_multitenant import VinculoDeBot
    from app.models.user import User
    from app.services.entrada_service import pertenece, pertenece_a_activa
    from app.services.identificadores_reclamables import _huella, codigo_vigente

    tenant, externo = _tenant(tenant_id), (aad_object_id or "").strip()
    if not tenant or not externo:
        return False, "sin_identidad"
    fila = codigo_vigente(db, _huella(codigo or ""), "vincular_bot", CANAL)
    if fila is None:
        return False, "codigo"
    org = fila.organization_id
    with con_empresa(db, org):
        usuario = db.get(User, fila.user_id)
        if usuario is None or not usuario.is_active or not pertenece(db, usuario, org) \
                or not pertenece_a_activa(db, org):
            return False, "codigo"
        declarado = _tenant_de_la_empresa(db, org)
        if declarado and declarado != tenant:
            _auditar(db, usuario, "BOT_VINCULO_RECHAZADO", None, motivo="tenant_distinto")
            db.commit()
            return False, "tenant"
        fila.consumed_at = datetime.now(timezone.utc)
        db.query(VinculoDeBot).filter(
            VinculoDeBot.organization_id == org, VinculoDeBot.canal == CANAL,
            (VinculoDeBot.user_id == usuario.id)
            | ((VinculoDeBot.tenant_id == tenant) & (VinculoDeBot.external_id == externo)),
        ).delete(synchronize_session=False)
        vinculo = VinculoDeBot(organization_id=org, user_id=usuario.id, canal=CANAL, tenant_id=tenant,
                               external_id=externo, display_name=(nombre_visible or "")[:200] or None)
        db.add(vinculo)
        db.flush()
        _auditar(db, usuario, "BOT_VINCULO_CREADO", vinculo.id, tenant_id=tenant)
        db.commit()
    return True, "hecho"


def usuario_de_teams(db, tenant_id: Optional[str], aad_object_id: Optional[str]):
    """La persona vinculada a `(tenant, aadObjectId)`, ya en la empresa del vínculo, o None.

    - Si el tenant lo declara una empresa (`TEAMS_TENANT_ID`), solo cuentan los
      vínculos de esa empresa.
    - Un vínculo de una empresa que declara OTRO tenant no vale.
    - La persona tiene que seguir activa y en la empresa (activa) del vínculo.
    - Vinculada en varias empresas sin tenant declarado: nadie (no se adivina).
    """
    from app.models.cierres_multitenant import VinculoDeBot
    from app.models.user import User
    from app.services.entrada_service import fijar_empresa_fuera_de_peticion, pertenece, pertenece_a_activa
    from app.services.integrations import VinculoAmbiguo, _organizacion_vinculada

    tenant, externo = _tenant(tenant_id), (aad_object_id or "").strip()
    if not tenant or not externo:
        return None
    try:
        duena = _organizacion_vinculada(db, "TEAMS_TENANT_ID", tenant_id, "Teams")
    except VinculoAmbiguo:
        return None
    with _entre_empresas(db):
        vinculos = db.query(VinculoDeBot).filter(
            VinculoDeBot.canal == CANAL, VinculoDeBot.tenant_id == tenant,
            VinculoDeBot.external_id == externo).all()
        if duena:
            vinculos = [v for v in vinculos if v.organization_id == duena]
        vinculos = [v for v in vinculos
                    if _tenant_de_la_empresa(db, v.organization_id) in ("", tenant)]
        if len(vinculos) != 1:
            if len(vinculos) > 1:
                logger.warning("Teams: identidad vinculada en %d empresas sin tenant declarado; nadie",
                               len(vinculos))
            return None
        vinculo = vinculos[0]
        usuario = db.get(User, vinculo.user_id)
        if usuario is None or not usuario.is_active or not pertenece(db, usuario, vinculo.organization_id) \
                or not pertenece_a_activa(db, vinculo.organization_id):
            return None
        vinculo.last_seen_at = datetime.now(timezone.utc)
        db.flush()
    # PENDIENTE 57: un superadmin vinculado, en la empresa elegida vigente o en ninguna (nunca `libre`).
    fijar_empresa_fuera_de_peticion(db, usuario, vinculo.organization_id)
    return usuario


def _a_dict(v) -> dict:
    return {"id": v.id, "user_id": v.user_id, "canal": v.canal, "tenant_id": v.tenant_id,
            "display_name": v.display_name, "created_at": v.created_at, "last_seen_at": v.last_seen_at}


def mis_vinculos(db, usuario) -> list[dict]:
    from app.models.cierres_multitenant import VinculoDeBot
    return [_a_dict(v) for v in db.query(VinculoDeBot).filter(
        VinculoDeBot.user_id == usuario.id, VinculoDeBot.organization_id == usuario.organization_id).all()]


def vinculos_de_la_empresa(db, usuario) -> list[dict]:
    from app.models.cierres_multitenant import VinculoDeBot
    return [_a_dict(v) for v in db.query(VinculoDeBot).filter(
        VinculoDeBot.organization_id == usuario.organization_id).order_by(VinculoDeBot.created_at.desc()).all()]


def quitar(db, usuario, vinculo_id: str, *, como_administrador: bool = False) -> None:
    from app.models.cierres_multitenant import VinculoDeBot
    q = db.query(VinculoDeBot).filter(VinculoDeBot.id == vinculo_id,
                                      VinculoDeBot.organization_id == usuario.organization_id)
    if not como_administrador:
        q = q.filter(VinculoDeBot.user_id == usuario.id)
    vinculo = q.first()
    if vinculo is None:
        raise error(404, "no_encontrado", que="vinculo_de_bot")
    _auditar(db, usuario, "BOT_VINCULO_QUITADO", vinculo.id, de_usuario=vinculo.user_id,
             como_administrador=como_administrador)
    db.delete(vinculo)
    db.commit()
