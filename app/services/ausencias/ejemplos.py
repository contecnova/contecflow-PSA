"""«Cargar ejemplos» de ausencias: el caso del cliente, listo para revisar.

Tres turnos al día (mañana, tarde, noche), como mucho DOS personas de
vacaciones por día y turno, plaza por orden de llegada AL PEDIR, lista de
espera, aprobación del responsable y luego de RRHH, e informar al jefe de
equipo.

Nunca se aplica solo:
  · la política se crea como BORRADOR (hay que publicarla en Políticas);
  · el flujo se crea DESACTIVADO y sin enlazar a ningún tipo (hay que activarlo
    y elegirlo en el tipo «Vacaciones»);
  · los turnos se crean, pero no cambian nada hasta que alguien tenga
    cuadrante (rotación o cambios por día).
Es idempotente: lo que ya existe con ese nombre no se duplica.

01-12-2026 (cierre del 12d): los nombres, descripciones y mensajes salen del catálogo
(`ejemplo.ausencias.*`) en el IDIOMA DE LA EMPRESA; antes, castellano fijo. Para no duplicar
si la empresa cambió de idioma, «ya existe» mira el nombre en los tres idiomas.
"""
from __future__ import annotations

import uuid
from datetime import time

from sqlalchemy.orm import Session

from app.models.ausencias import Turno
from app.models.billing_reports import ApprovalStep, ApprovalWorkflow
from app.models.politicas import Politica
from app.services.ausencias import turnos
from app.services.formato_regional import idioma_en_curso
from app.services.politicas import servicio
from app.services.textos_de_salida import texto

#: (clave del nombre en el catálogo, inicio, fin, color, orden) de cada turno.
TURNOS = (("turno_manana", "06:00", "14:00", "#f5b83d", 10), ("turno_tarde", "14:00", "22:00", "#4f8cff", 20),
          ("turno_noche", "22:00", "06:00", "#6b5bd6", 30))
_IDIOMAS = ("es", "en", "zh")


def _t(clave: str, idioma: str) -> str:
    return texto(f"ejemplo.ausencias.{clave}", idioma)


def _en_todos(clave: str) -> set[str]:
    """El nombre en los tres idiomas (para no duplicar si la empresa cambió de idioma)."""
    return {_t(clave, i) for i in _IDIOMAS}


def _idioma(db: Session, usuario) -> str:
    # import tardío: los tests sustituyen `idioma_de_salida`
    from app.services.formato_regional import idioma_de_salida
    return idioma_de_salida(db, org_id=getattr(usuario, "organization_id", None))


def politica_de_ejemplo(idioma: str | None = None) -> dict:
    """El documento de la política (formato de `politicas.servicio.crear`), en `idioma` (sin él, el de la petición
    y si no hay, el de la instalación: PENDIENTE 64)."""
    idioma = idioma_en_curso(idioma)
    return {
        "dominio": "ausencias", "nombre": _t("politica", idioma), "prioridad": 200, "activa": True,
        "descripcion": _t("politica_desc", idioma),
        "ambito": {"departamentos": [], "equipos": [], "roles": [], "ubicaciones": [], "personas": []},
        "reglas": [{
            "nombre": _t("regla_cupo", idioma), "activa": True, "detener": False, "exceso": None,
            "condicion": {"tipo": "grupo", "op": "and", "hijos": [
                {"tipo": "condicion", "campo": "tipo", "operador": "eq", "valor": "vacation"}]},
            "resultados": [{
                "tipo": "cupo", "clave": str(uuid.uuid4()), "maximo": 2, "agrupar_por": "empresa",
                "por_turno": True, "momento": "solicitud",
                "si_lleno": [{"tipo": "waitlist", "mensaje": _t("lista_de_espera", idioma)}],
                "avisar_al_promover": [{"tipo": "solicitante"}, {"tipo": "rol", "valor": "team_lead"}],
                "canales": ["app", "email"],
            }],
        }],
    }


def cargar(db: Session, usuario) -> dict:
    org = usuario.organization_id
    idioma = _idioma(db, usuario)
    creados = {"turnos": [], "flujo": None, "politica": None}
    existentes = {t.nombre for t in turnos.turnos(db, incluir_inactivos=True)}
    for clave, ini, fin, color, orden in TURNOS:
        if _en_todos(clave) & existentes:
            continue
        nombre = _t(clave, idioma)
        h0, h1 = (time(*map(int, x.split(":"))) for x in (ini, fin))
        db.add(Turno(id=str(uuid.uuid4()), organization_id=org, nombre=nombre, color=color, hora_inicio=h0,
                     hora_fin=h1, dias_semana=None, personas_requeridas=0, trabaja_festivos=True, activo=True,
                     orden=orden))
        creados["turnos"].append(nombre)
    wf = db.query(ApprovalWorkflow).filter(ApprovalWorkflow.name.in_(sorted(_en_todos("flujo")))).first()
    if wf is None:
        wf = ApprovalWorkflow(id=str(uuid.uuid4()), organization_id=org, name=_t("flujo", idioma), entity_type="leave",
                              is_active=False, is_default=False, trigger_conditions="{}",
                              description=_t("flujo_desc", idioma))
        db.add(wf)
        db.flush()
        for orden, nombre, tipo, rol, kind in ((1, _t("paso_responsable", idioma), "manager", None, "approve"),
                                               (2, _t("paso_rrhh", idioma), "role", "hr", "approve"),
                                               (3, _t("paso_informar", idioma), "role", "team_lead", "inform")):
            db.add(ApprovalStep(id=str(uuid.uuid4()), organization_id=org, workflow_id=wf.id, step_order=orden,
                                name=nombre, approver_type=tipo, approver_role=rol, kind=kind, timeout_hours=72,
                                on_timeout="escalate", required_approvals=1))
        creados["flujo"] = wf.id
    db.commit()
    hay = db.query(Politica.id).filter(Politica.dominio == "ausencias",
                                       Politica.nombre.in_(sorted(_en_todos("politica")))).first()
    if hay is None:
        creados["politica"] = servicio.crear(db, usuario, politica_de_ejemplo(idioma))["id"]
    return {**creados, "flujo_id": wf.id, "flujo_activo": bool(wf.is_active),
            "pasos_siguientes": ["publicar_politica", "activar_flujo", "elegir_flujo_en_vacaciones", "asignar_cuadrante"]}
