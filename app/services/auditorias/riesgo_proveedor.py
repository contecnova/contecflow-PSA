"""Auditorías F5: la autoevaluación (o la auditoría) de un proveedor alimenta su evaluación de riesgo (D13, D-19).

D-19 de docs/propuestas/DUPLICADOS.md («3 evaluaciones de proveedores»), medido de nuevo el 30-11-2026:

- `supplier_risk_assessments` (Proveedores): riesgo y diligencia debida del tercero (criterios 1–5, nivel en la
  ficha, avisos y controles GRC). ES lo mismo que la autoevaluación de riesgo del proveedor: aquí se hace que la
  autoevaluación vaya por ESTE camino (`proveedores.grc.evaluar`, la misma puntuación y el mismo nivel) en vez de
  crear una evaluación paralela. La evaluación nueva lleva `auditoria_id` (migración 236) y en la nota el código.
- `vendor_scores`: desempeño periódico del fabricante (SLA, calidad, precio); es otra pregunta. Desde el
  01-12-2026 (migración 255, maestro único de terceros) cuelga del MISMO tercero (`subcontractor_id`), no de
  `alm_vendors` (retirada).
- `cert_proveedores` (Certificaciones): si el proveedor entra en el alcance de un programa (criticidad, resultado);
  desde la 255, también sobre el mismo tercero (enlace obligatorio). Las tres se ven juntas en la ficha
  (`proveedores.terceros.evaluaciones`).

Sin datos que migrar: ninguna evaluación existente se movió ni se perdió (solo se añade el enlace).

Criterios propuestos: cada pregunta del formulario puede llevar `etiquetas_riesgo` con los criterios de Proveedores
(`data_access`, `criticality`, `dependency`, `financial`, `location`, `security`). Por criterio, el cumplimiento de
sus preguntas (puntos / puntos posibles de la evaluación común) pasa a riesgo 1–5 (100 % → 1, 0 % → 5). Es una
PROPUESTA: la persona que revisa la ve, la cambia si quiere y la confirma; sin preguntas etiquetadas tiene que dar
los criterios a mano.
"""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.models.auditorias import AudAmbito, AudAuditoria
from app.services.auditorias import ejecucion
from app.services.auditorias.comun import auditar, exigir_capacidad
from app.services.auditorias.nucleo import cargar


def proveedor_de(db: Session, a: AudAuditoria) -> Optional[str]:
    """El proveedor de la auditoría: el que la responde por su portal o al que apunta su ámbito (D4)."""
    if a.ejecutor_externo == "proveedor" and a.externo_objeto_id:
        return a.externo_objeto_id
    amb = db.get(AudAmbito, a.ambito_id) if a.ambito_id else None
    if amb is not None and amb.organization_id == a.organization_id and amb.objeto_tipo == "proveedor":
        return amb.objeto_id
    return None


def _proveedor(db: Session, a: AudAuditoria):
    from app.models.enterprise import Subcontractor
    sid = proveedor_de(db, a)
    sub = db.get(Subcontractor, sid) if sid else None
    if sub is None or sub.organization_id != a.organization_id:
        raise error(409, "aud_no_es_de_proveedor")
    return sub


def criterios_propuestos(db: Session, a: AudAuditoria) -> tuple[dict, dict]:
    """({criterio: 1..5}, {criterio: {preguntas, cumplimiento}}) desde las etiquetas de riesgo y la evaluación."""
    from app.services.formularios.evaluar import redondear
    from app.services.proveedores.tipos import RISK_CRITERIA
    defi = ejecucion.definicion(db, a)
    ev = ejecucion.evaluacion(db, a, defi)
    sumas: dict[str, list] = {}
    for s in defi["secciones"]:
        for p in s.get("preguntas") or []:
            e = ev["preguntas"].get(p["clave"]) or {}
            maximo = e.get("puntos_max") or 0
            if not maximo:
                continue                     # oculta, N/A o sin puntos: no cuenta
            for c in p.get("etiquetas_riesgo") or []:
                if c in RISK_CRITERIA:
                    par = sumas.setdefault(c, [0.0, 0.0, []])
                    par[0] += e.get("puntos") or 0
                    par[1] += maximo
                    par[2].append(p["clave"])
    criterios, detalle = {}, {}
    for c, (puntos, maximo, preguntas) in sumas.items():
        pct = puntos / maximo if maximo else 0
        criterios[c] = max(1, min(5, 1 + round((1 - pct) * 4)))
        detalle[c] = {"preguntas": preguntas, "cumplimiento": redondear(100 * pct)}
    return criterios, detalle


def propuesta(db: Session, usuario, auditoria_id: str) -> dict:
    from app.models.proveedores import SupplierRiskAssessment
    from app.services.proveedores.grc import puntuar
    from app.services.proveedores.serializar import evaluacion
    a = cargar(db, usuario, auditoria_id)
    sub = _proveedor(db, a)
    criterios, detalle = criterios_propuestos(db, a)
    score = nivel = None
    if criterios:
        score, nivel = puntuar(criterios)
    previas = db.query(SupplierRiskAssessment).filter(SupplierRiskAssessment.organization_id == a.organization_id,
                                                      SupplierRiskAssessment.auditoria_id == a.id).all()
    return {"proveedor": {"id": sub.id, "nombre": sub.name, "nivel_actual": sub.risk_level},
            "criterios": criterios, "detalle": detalle, "score": score, "nivel": nivel,
            "evaluaciones": [evaluacion(x) for x in previas], "estado": a.estado,
            "se_puede": a.estado in ("en_revision", "cerrada") and not previas}


def crear(db: Session, usuario, auditoria_id: str, datos: dict) -> dict:
    """Confirma la evaluación de riesgo del proveedor desde la auditoría revisada (una por auditoría). Exige además
    `proveedores.gestionar` (es la evaluación de Proveedores, con su misma regla)."""
    from app.models.proveedores import SupplierRiskAssessment
    from app.services.proveedores import grc
    exigir_capacidad(db, usuario, "proveedores.gestionar")
    a = cargar(db, usuario, auditoria_id)
    if a.estado not in ("en_revision", "cerrada"):
        raise error(409, "aud_estado_no_permite", estado=a.estado)
    sub = _proveedor(db, a)
    if db.query(SupplierRiskAssessment.id).filter(SupplierRiskAssessment.organization_id == a.organization_id,
                                                  SupplierRiskAssessment.auditoria_id == a.id).first():
        raise error(409, "aud_riesgo_ya_evaluado")
    criterios = datos.get("criteria") or criterios_propuestos(db, a)[0]
    if not criterios:
        raise error(422, "aud_sin_criterios_de_riesgo")
    nota = (datos.get("notes") or "").strip()
    salida = grc.evaluar(db, sub, {"criteria": criterios, "due_diligence_done": bool(datos.get("due_diligence_done")),
                                   "notes": f"{a.codigo}{(' · ' + nota) if nota else ''}"[:4000]}, usuario)
    fila = db.get(SupplierRiskAssessment, salida["id"])
    fila.auditoria_id = a.id
    auditar(db, usuario, "ROUTE", "auditoria", a.id, a.codigo,
            despues={"destino": "supplier_risk_assessments", "evaluacion_id": fila.id, "score": fila.score,
                     "nivel": fila.level, "criterios": criterios})
    db.commit()
    return {**salida, "auditoria_id": a.id}
