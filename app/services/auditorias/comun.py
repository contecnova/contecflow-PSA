"""Auditorías: utilidades comunes (empresa, fila propia y auditoría encadenada)."""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.services.formato_regional import IDIOMA_DE_RESPALDO, idioma_en_curso

#: Recurso de `audit_log` del módulo (el detalle va en `resource_name` y en los metadatos).
RECURSO = "auditorias"


def org_de(usuario) -> str:
    org = getattr(usuario, "organization_id", None)
    if not org:
        raise error(403, "aud_sin_empresa")
    return org


def propio(db: Session, modelo, id_: Optional[str], usuario, que: str):
    """La fila `id_` de `modelo` si es de la empresa del usuario; 404 si no (no se distingue «ajena»)."""
    fila = db.get(modelo, id_) if id_ else None
    if fila is None or fila.organization_id != org_de(usuario):
        raise error(404, "no_encontrado", que=f"aud_{que}")
    return fila


def auditar(db: Session, usuario, accion: str, que: str, id_: Optional[str], nombre: Optional[str] = None,
            antes: Optional[dict] = None, despues: Optional[dict] = None, meta: Optional[dict] = None) -> None:
    """Cada cambio del módulo queda en el registro de auditoría encadenado (recurso `auditorias`)."""
    from app.services.audit import audit_log
    audit_log(db, usuario, accion, RECURSO, id_, f"{que}:{nombre or id_ or ''}"[:255],
              old_values=antes, new_values=despues, metadata={"entidad": que, **(meta or {})})


def auditar_sistema(db: Session, org: str, accion: str, que: str, id_: Optional[str], nombre: Optional[str] = None,
                    despues: Optional[dict] = None, meta: Optional[dict] = None) -> None:
    """F3: lo que hace el planificador o el escalado (sin persona) también queda en el registro encadenado, con la
    empresa explícita y el actor «sistema»."""
    from app.services.audit import audit_log
    audit_log(db, None, accion, RECURSO, id_, f"{que}:{nombre or id_ or ''}"[:255], new_values=despues,
              metadata={"entidad": que, "actor": "sistema", **(meta or {})}, organization_id=org,
              user_name="sistema")


def texto(nombres: Optional[dict], idioma: Optional[str] = None) -> str:
    """El texto en el idioma pedido, si no en castellano, si no el primero que haya."""
    idioma = idioma_en_curso(idioma)  # PENDIENTE 64: sin idioma, la cadena
    nombres = nombres or {}
    return nombres.get(idioma) or nombres.get(IDIOMA_DE_RESPALDO) or next(iter(nombres.values()), "")


# ── F2: utilidades de ejecución, SoD y avisos (docs/AUDITORIAS.md §11) ───────

def org_o_nada(usuario) -> Optional[str]:
    """La empresa del usuario o None (lecturas que, sin empresa, devuelven vacío en vez de 403)."""
    return getattr(usuario, "organization_id", None) or None


def puede(db: Session, usuario, capacidad: str) -> bool:
    """¿Tiene el usuario la capacidad? (el superadministrador, todas)."""
    if getattr(usuario, "is_superadmin", False):
        return True
    from app.core.capacidades import tiene
    try:
        return tiene(db, usuario, capacidad)
    except KeyError:
        return False


def exigir_capacidad(db: Session, usuario, capacidad: str) -> None:
    if not puede(db, usuario, capacidad):
        raise error(403, "aud_sin_permiso", capacidad=capacidad)


#: Reglas SoD del módulo en `grc_sod_rules` (módulo `auditorias`): (acción A, acción B) → código del 403.
#: Las siembra `grc_sod.DEFAULT_SOD_RULES` (salen en la matriz y en el informe de cumplimiento).
REGLAS_SOD = {
    ("ser_auditado", "auditar"): "aud_sod_auditor_es_auditado",
    ("ejecutar", "cerrar"): "aud_sod_ejecutor_no_cierra",
    ("corregir", "cerrar_hallazgo"): "aud_sod_corrector_no_cierra",
    ("hacer_accion", "verificar"): "aud_sod_ejecutor_no_verifica",
    ("disenar", "publicar"): "frm_sod_publicar",
    ("proponer_programa", "aprobar_programa"): "aud_sod_proponente_no_aprueba",   # F6 (§15.4)
}


def regla_activa(db: Session, org: str, accion_a: str, accion_b: str) -> bool:
    """¿La empresa tiene activa la regla SoD `auditorias.<a>` ↔ `auditorias.<b>`? (F6: las reglas que no son de
    siempre se apagan desactivándolas en la matriz SoD, sin columnas de configuración nuevas.) Siembra si falta."""
    from app.db.session import sin_filtro_de_tenant
    from app.models.billing_reports import SodRule
    from app.services.grc_sod import sembrar_reglas_por_defecto
    sembrar_reglas_por_defecto(db, org, commit=False)
    with sin_filtro_de_tenant(db):   # la empresa se nombra explícitamente
        regla = db.query(SodRule).filter(SodRule.organization_id == org, SodRule.module_a == RECURSO,
                                         SodRule.action_a == accion_a, SodRule.module_b == RECURSO,
                                         SodRule.action_b == accion_b).first()
    return regla is not None and bool(getattr(regla, "is_active", True))


def exigir_segregacion(db: Session, usuario, otros: Optional[object], accion_a: str, accion_b: str, entidad: str,
                       entidad_id: Optional[str]) -> None:
    """SoD del módulo: el usuario no puede ser `otros` (un id o varios). 403 con código; la infracción queda
    registrada en `grc_sod_violations` (con la regla `auditorias.<a>` ↔ `auditorias.<b>` de la empresa) y en la
    auditoría encadenada."""
    ids = {otros} if isinstance(otros, str) else {x for x in (otros or ()) if x}
    if usuario.id in ids:
        denegar_por_sod(db, usuario, usuario.id, accion_a, accion_b, entidad, entidad_id)


def denegar_por_sod(db: Session, usuario, infractor_id: Optional[str], accion_a: str, accion_b: str, entidad: str,
                    entidad_id: Optional[str]) -> None:
    """Registra la infracción de `infractor_id` (la persona que acumularía las dos funciones; puede no ser quien
    hace la petición, p. ej. al asignar como auditor al responsable del ámbito) y deniega con el código de la regla."""
    codigo = REGLAS_SOD[(accion_a, accion_b)]
    org, uid = org_de(usuario), usuario.id
    rol_actor = getattr(getattr(usuario, "role", None), "value", getattr(usuario, "role", None))
    # Lo que se intentaba hacer no se guarda: se deshace antes de registrar la infracción (que sí se confirma).
    db.rollback()
    try:
        from app.db.session import sin_filtro_de_tenant
        from app.models.billing_reports import SodRule
        from app.services.grc_sod import record_sod_violation, sembrar_reglas_por_defecto
        sembrar_reglas_por_defecto(db, org, commit=False)
        with sin_filtro_de_tenant(db):   # la empresa se nombra explícitamente
            regla = db.query(SodRule).filter(SodRule.organization_id == org, SodRule.module_a == RECURSO,
                                             SodRule.action_a == accion_a, SodRule.module_b == RECURSO,
                                             SodRule.action_b == accion_b).first()
        if regla is not None:
            rol = rol_actor if infractor_id in (None, uid) else None
            record_sod_violation(db, regla.id, infractor_id or uid, rol, f"auditorias.{entidad}",
                                 str(entidad_id), organization_id=org)
        auditar(db, usuario, "SOD_BLOCKED", entidad, entidad_id, meta={"regla": codigo, "persona": infractor_id})
        db.commit()
    except Exception:
        db.rollback()
        import logging
        logging.getLogger("contecflow.auditorias").warning("Auditorías: no se pudo registrar la SoD %s", codigo,
                                                           exc_info=True)
    raise error(403, codigo)


def avisar(db: Session, user_id: Optional[str], clave: str, ref: str, id_: str, url: str, **params) -> None:
    """Aviso en la aplicación en el idioma de quien lo recibe (`aud.aviso.<clave>`); no rompe el flujo si falla."""
    if not user_id:
        return
    try:
        from app.services.notifications import notify_user
        notify_user(db, user_id, "system", ref, None, RECURSO, id_, url,
                    aviso={"titulo": f"aud.aviso.{clave}", "cuerpo": f"aud.aviso.{clave}_cuerpo",
                           "params": {"ref": ref, **params}})
    except Exception:
        import logging
        logging.getLogger("contecflow.auditorias").warning("Auditorías: no se pudo avisar a %s (%s)", user_id, clave,
                                                           exc_info=True)


def usuario_de_la_empresa(db: Session, org: str, user_id: Optional[str], campo: str) -> Optional[str]:
    if not user_id:
        return None
    from app.models.user import User
    u = db.get(User, user_id)
    if u is None or u.organization_id != org:
        raise error(422, "aud_campo_no_valido", campo=campo)
    return u.id


def nombre_de(db: Session, user_id: Optional[str]) -> Optional[str]:
    if not user_id:
        return None
    from app.models.user import User
    u = db.get(User, user_id)
    return (u.full_name or u.username) if u else None
