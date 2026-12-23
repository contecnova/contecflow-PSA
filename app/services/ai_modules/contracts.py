"""ai_modules.contracts — extracted from the former ai_modules_service god-file."""

from __future__ import annotations
import json
import time
import logging
from datetime import datetime

from sqlalchemy.orm import Session

from app.models.ai_chat import (
    AIContract, AIContractClause,
)
from app.models.project import Project
from sqlalchemy.orm import joinedload

_log = logging.getLogger(__name__)


from app.services.ai_modules._base import (
    log_action, map_reduce_analysis,
)
import re
from app.core.codigos_de_error import error
from app.models.clients import Client
from app.models.pipeline import Contract

def _enlaces(db: Session, c: AIContract) -> dict:
    """Proyecto del análisis y su cliente; sin proyecto, el cliente que se llama exactamente igual en su empresa."""
    p = c.project
    cliente_id = p.client_id if p else None
    if cliente_id is None and c.client_name:
        cliente_id = db.query(Client.id).filter(Client.organization_id == c.organization_id,
                                                Client.name == c.client_name).limit(1).scalar()
    k = c.contrato
    return {"project_code": p.code if p else None, "project_name": p.name if p else None, "client_id": cliente_id,
            "client_name": c.client_name or (p.client_name if p else None),
            "contract_id": c.contract_id, "contract_code": k.code if k else None, "contract_name": k.name if k else None}


def enlazar_con_contrato(db: Session, analisis_id: str, contrato_id, current_user) -> dict | None:
    """PENDIENTE 90: enlaza el análisis con un contrato de la empresa (o lo desenlaza con `None`). Auditado.

    `None` si el análisis no existe o no se ve (como el detalle); 422 si el contrato no es de la empresa.
    """
    # import tardío: los tests sustituyen `audit_log`
    from app.services.audit import audit_log
    if get_ai_contract(db, analisis_id, current_user=current_user) is None:
        return None
    analisis = db.get(AIContract, analisis_id)
    if contrato_id:
        contrato = db.query(Contract).filter(Contract.id == contrato_id,
                                             Contract.organization_id == analisis.organization_id).first()
        if contrato is None:
            raise error(422, "no_encontrado", que="contrato")
    antes = analisis.contract_id
    analisis.contract_id = contrato_id or None
    audit_log(db, current_user, "UPDATE", "ai_contracts", analisis.id, analisis.filename or analisis.client_name,
              old_values={"contract_id": antes}, new_values={"contract_id": analisis.contract_id})
    db.commit()
    return get_ai_contract(db, analisis_id, current_user=current_user)


def list_ai_contracts(db: Session, project_id=None, current_user=None):
    # H22: filtro multi-tenant — los AIContract sin project_id (textos pegados
    # ad-hoc) se filtran por created_by; los enlazados a project se filtran
    # vía Project.organization_id. Superadmin sin filtro.
    q = db.query(AIContract).options(joinedload(AIContract.clauses))
    if project_id:
        q = q.filter(AIContract.project_id == project_id)
    if current_user is not None and not bool(getattr(current_user, "is_superadmin", False)):
        cu_org = getattr(current_user, "organization_id", None)
        cu_id  = getattr(current_user, "id", None)
        if cu_org:
            # AIContract ligado a project: filtrar por org del proyecto
            q_proj = q.join(Project, AIContract.project_id == Project.id).filter(
                Project.organization_id == cu_org
            )
            # AIContract ad-hoc (sin project) creado por el caller
            q_adhoc = q.filter(AIContract.project_id.is_(None), AIContract.created_by == cu_id)
            contracts = (q_proj.all() + q_adhoc.all())
            # Dedupe + sort
            seen = set()
            uniq = []
            for c in sorted(contracts, key=lambda c: c.created_at or datetime.min, reverse=True):
                if c.id in seen:
                    continue
                seen.add(c.id)
                uniq.append(c)
            contracts = uniq[:50]
        else:
            contracts = q.filter(AIContract.created_by == cu_id).order_by(
                AIContract.created_at.desc()
            ).limit(50).all()
    else:
        contracts = q.order_by(AIContract.created_at.desc()).limit(50).all()
    return [{
        "id": c.id, "client_name": c.client_name, "project_id": c.project_id, "contract_id": c.contract_id,
        "filename": c.filename, "status": c.status,
        "total_value": c.total_value, "risk_level": c.risk_level,
        "scope_creep_alerts": c.scope_creep_alerts,
        "clauses_count": len(c.clauses),
        "at_risk_clauses": sum(1 for cl in c.clauses if cl.is_at_risk),
        "created_at": str(c.created_at)[:16],
    } for c in contracts]

def get_ai_contract(db: Session, contract_id: str, current_user=None) -> dict:
    """Detalle de un AIContract con todas sus cláusulas. Respeta multi-tenant."""
    contract = db.query(AIContract).options(joinedload(AIContract.clauses)).filter(
        AIContract.id == contract_id
    ).first()
    if not contract:
        return None
    # Visibility check: o eres superadmin, o lo creaste, o el project pertenece
    # a tu org.
    if current_user is not None and not bool(getattr(current_user, "is_superadmin", False)):
        cu_id  = getattr(current_user, "id", None)
        cu_org = getattr(current_user, "organization_id", None)
        allowed = False
        if contract.created_by and contract.created_by == cu_id:
            allowed = True
        elif contract.project_id and cu_org:
            proj = db.query(Project).filter(Project.id == contract.project_id).first()
            if proj and getattr(proj, "organization_id", None) == cu_org:
                allowed = True
        if not allowed:
            return None
    return {
        "id": contract.id,
        **_enlaces(db, contract),
        "project_id": contract.project_id,
        "filename": contract.filename,
        "status": contract.status,
        "total_value": contract.total_value,
        "scope_summary": contract.scope_summary,
        "risk_level": contract.risk_level,
        "scope_creep_alerts": contract.scope_creep_alerts,
        "created_at": str(contract.created_at)[:16],
        "clauses": [{
            "id": cl.id,
            "clause_type": cl.clause_type,
            "title": cl.title,
            "description": cl.description,
            "original_text": cl.original_text,
            "impact_amount": cl.impact_amount,
            "due_date": str(cl.due_date)[:10] if cl.due_date else None,
            "is_at_risk": cl.is_at_risk,
            "risk_reason": cl.risk_reason,
        } for cl in contract.clauses],
    }

def extract_pdf_text(pdf_bytes: bytes, max_paginas: int | None = None) -> str:
    """Extrae texto plano de un PDF (pypdf). Devuelve "" si falla.

    Baja (auditoría 22-11-2026): como mucho `AI_CONTRACT_MAX_PAGES` páginas
    (antes todas: un PDF de miles de páginas bloqueaba el proceso y el texto no
    cabía en el modelo de todas formas).
    """
    try:
        from pypdf import PdfReader
        from io import BytesIO
        from app.core.config import settings
        tope = int(max_paginas or getattr(settings, "AI_CONTRACT_MAX_PAGES", 0) or 0)
        reader = PdfReader(BytesIO(pdf_bytes))
        chunks = []
        paginas = reader.pages if not tope else list(reader.pages)[:tope]
        for page in paginas:
            try:
                chunks.append(page.extract_text() or "")
            except Exception:
                _log.debug("PDF page extract_text failed, skipping page", exc_info=True)
                continue
        return "\n\n".join(chunks).strip()
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning("PDF extraction failed: %s", exc)
        return ""

def analyze_contract(db: Session, payload, current_user) -> dict:

    t0 = time.time()
    # Item #69: registramos truncación. El LLM analiza ``contract_text``
    # completo vía map-reduce; en DB solo guardamos los primeros 20K para no
    # inflar la tabla. Si el contrato es más largo, anotamos el tamaño
    # original en ``scope_summary`` (queda registrado aunque el LLM falle).
    _full_contract = payload.contract_text or ""
    _was_truncated = len(_full_contract) > 20000
    contract = AIContract(
        project_id=payload.project_id,
        client_name=payload.client_name,
        filename=payload.filename,
        file_content=_full_contract[:20000],
        status="analyzing",
        created_by=current_user.id,
    )
    if _was_truncated:
        contract.scope_summary = (
            f"[TRUNCADO: contrato original {len(_full_contract)} chars; "
            f"guardados primeros 20000. Citas LLM pueden referirse a partes no persistidas.]"
        )
    db.add(contract); db.commit(); db.refresh(contract)

    try:
        from app.services.formato_regional import instruccion_de_idioma_para
        MAP_SYSTEM = (
            "Eres un experto en análisis de contratos de servicios profesionales. "
            "Analiza el fragmento dado y extrae cláusulas relevantes, penalizaciones, "
            "entregables, hitos de pago, SLAs, terminación y riesgos. "
            # 18-11-2026: el informe en el idioma del usuario; las citas, tal cual.
            + instruccion_de_idioma_para(db, user_id=current_user.id)
            + " Copia `original_text` tal cual, sin traducirlo."
        )
        REDUCE_SYSTEM = MAP_SYSTEM
        MAP_PREFIX = "Analiza este fragmento del contrato:"
        REDUCE_SUFFIX = """Basándote en el análisis anterior del contrato completo, genera el informe consolidado.

Responde SOLO con JSON:
{
  "total_value": 0.0,
  "scope_summary": "...",
  "risk_level": "medium",
  "clauses": [
    {"type": "deliverable|penalty|milestone|sla|termination|payment|scope",
     "title": "...", "description": "...", "original_text": "...",
     "impact_amount": null, "due_date": null, "is_at_risk": false, "risk_reason": null}
  ]
}"""
        text = map_reduce_analysis(
            payload.contract_text,
            map_system=MAP_SYSTEM, map_user_prefix=MAP_PREFIX,
            reduce_system=REDUCE_SYSTEM, reduce_user_suffix=REDUCE_SUFFIX,
            db=db, module="contract_intelligence", user_id=current_user.id,
            map_tokens=1500, reduce_tokens=3000,
        )
        match = re.search(r'\{.*\}', text, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group())
            except json.JSONDecodeError:
                _cleaned = re.sub(r",\s*([}\]])", r"\1", match.group())
                data = json.loads(_cleaned)
            contract.total_value   = data.get("total_value")
            contract.scope_summary = data.get("scope_summary")
            contract.risk_level    = data.get("risk_level", "medium")
            at_risk = 0
            for cl_data in data.get("clauses", []):
                cl = AIContractClause(
                    contract_id=contract.id,
                    clause_type=cl_data.get("type", "scope"),
                    title=cl_data.get("title", "")[:255],
                    description=cl_data.get("description"),
                    original_text=cl_data.get("original_text"),
                    impact_amount=cl_data.get("impact_amount"),
                    is_at_risk=cl_data.get("is_at_risk", False),
                    risk_reason=cl_data.get("risk_reason"),
                )
                if cl_data.get("due_date"):
                    try:
                        cl.due_date = datetime.fromisoformat(cl_data["due_date"])
                    except ValueError:
                        _log.warning(f"Invalid due_date in contract clause: {cl_data.get('due_date')}")
                db.add(cl)
                if cl.is_at_risk: at_risk += 1
            contract.scope_creep_alerts = at_risk
        contract.status = "done"
    except Exception as e:
        _log.exception("Contract intelligence analysis failed for contract=%s", getattr(contract, "id", None))
        contract.scope_summary = f"Error: {str(e)[:100]}"
        contract.status = "failed"

    latency = int((time.time() - t0) * 1000)
    log_action(db, current_user.id, "contract_intelligence", "analyze",
               f"contract_len={len(payload.contract_text)}", f"risk={contract.risk_level}",
               latency=latency)
    db.commit(); db.refresh(contract)

    return {
        "contract_id": contract.id, "status": contract.status,
        "risk_level": contract.risk_level, "scope_summary": contract.scope_summary,
        "total_value": contract.total_value,
        "clauses_count": len(contract.clauses),
        "at_risk_clauses": contract.scope_creep_alerts, "latency_ms": latency,
    }
