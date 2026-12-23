"""Herramientas financieras: gastos, facturas, rentabilidad y aprobaciones."""
from __future__ import annotations

from app.db.buscar_texto import contiene
from sqlalchemy import func

from app.core import dinero

from app.models.billing_reports import Invoice, ApprovalRequest
from app.models.project import Project
from app.services.ai_chat.tool_execution.politica import buscar_proyecto, por_proyecto_visible, proyectos_visibles
from app.core.abac_enforce import enforce_abac
from app.services.approval_engine._base import scope_request_query
from app.services.billing_reports_service._comun import _scope_invoice_query
from app.services.expense_service import query_team_expenses
from app.services.settings_service.por_empresa import moneda_de_empresa
from datetime import date as _date
from sqlalchemy import or_


def _get_expenses(tool_input, db, user, now, is_financial_role):
    # Segunda auditoría 2026-11: como `GET /expenses/team` (rol en la política y
    # ABAC `expense/read`) y con SU alcance: `query_team_expenses` (gastos activos
    # de la empresa de quien pregunta). Rev. 166: el proyecto pedido (id, nombre o
    # código) se busca entre los de la empresa, como el filtro `project_id` del
    # endpoint; antes se buscaba entre los que la persona dirige y un PM no veía
    # los gastos de un proyecto ajeno que el endpoint sí le enseña.
    enforce_abac(db, user, "expense", action="read")
    pid = tool_input.get("project_id", "")
    proyecto_id = None
    if pid:
        p = _proyecto_de_la_empresa(db, user, pid)
        if not p:
            return {"total_amount": 0, "expenses": []}
        proyecto_id = p.id
    status = tool_input.get("status", "")
    q = query_team_expenses(db, user, status=status if status and status != "all" else None, project_id=proyecto_id)
    expenses = q.limit(tool_input.get("limit", 30)).all()
    proj_ids = {e.project_id for e in expenses if e.project_id}
    proj_map = {p.id: p for p in db.query(Project).filter(Project.id.in_(proj_ids)).all()}
    # M13 (auditoría 22-11-2026): el total es de TODOS los gastos del filtro (no
    # de la página de `limit`) y en la moneda de la empresa (antes se sumaban
    # monedas tal cual). Los tipos que falten se dicen en `fx_warnings`.
    total, moneda, avisos = _total_en_moneda(db, [(e.amount, e.currency, e.expense_date) for e in q.all()])
    return {
        "total_amount": total, "currency": moneda, "fx_warnings": avisos, "count": q.count(),
        "expenses": [{
            "id": e.id, "description": e.description,
            "amount": e.amount, "category": str(e.category) if e.category else None,
            "status": str(e.status) if e.status else None,
            "date": str(e.expense_date) if e.expense_date else None,
            "project_name": proj_map[e.project_id].name if e.project_id and e.project_id in proj_map else None,
        } for e in expenses]
    }


def _total_en_moneda(db, partidas) -> tuple[float, str, list]:
    """(total en la moneda de la empresa, moneda, tipos que faltaron) de [(importe, moneda, fecha)]."""
    # import tardío: los tests sustituyen `tipo_o_aviso`
    from app.services.currency_rates_service import TablaDeTipos, TiposQueFaltan, tipo_o_aviso
    moneda = moneda_de_empresa(db)
    total = dinero.CERO
    with TiposQueFaltan() as faltan, TablaDeTipos(db):
        for importe, de, fecha in partidas:
            de = (de or moneda).upper()
            # PENDIENTE 105: cada importe convertido y redondeado en Decimal; la suma, exacta.
            total += dinero.convertir(importe, tipo_o_aviso(db, de, moneda, fecha) if de != moneda and fecha else 1)
    return dinero.a_float(total), moneda, sorted(faltan)


def _proyecto_de_la_empresa(db, user, texto: str):
    """Proyecto por id, nombre o código entre los de la empresa de `user` (superadmin: todos)."""
    q = db.query(Project).filter(or_(Project.id == texto, contiene(Project.name, texto),
                                     contiene(Project.code, texto)))
    if not getattr(user, "is_superadmin", False) and getattr(user, "organization_id", None):
        q = q.filter(Project.organization_id == user.organization_id)
    return q.order_by((Project.id == texto).desc(), Project.code).first()


def _get_invoices(tool_input, db, user, now, is_financial_role):
    # Segunda auditoría 2026-11: rol y matriz de `GET /invoices` (política) y su alcance.
    q = _scope_invoice_query(db)
    status = tool_input.get("status", "")
    if status and status != "all": q = q.filter(Invoice.status == status)
    if tool_input.get("project_id"):
        q = por_proyecto_visible(q, Invoice.project_id, tool_input, db, user)
    if tool_input.get("client_name"):
        q = q.filter(contiene(Invoice.client_name, tool_input['client_name']))
    invoices = q.order_by(Invoice.issue_date.desc()).limit(tool_input.get("limit", 30)).all()
    # M13: totales de todo el filtro y en la moneda de la empresa.
    todas = q.all()
    total_paid, moneda, av1 = _total_en_moneda(
        db, [(i.total, i.currency, i.issue_date) for i in todas if i.status == "paid"])
    total_pending, _, av2 = _total_en_moneda(
        db, [(i.total, i.currency, i.issue_date) for i in todas if i.status in ("sent", "overdue")])
    return {
        "total_paid": total_paid,
        "total_pending": total_pending, "currency": moneda, "fx_warnings": sorted(set(av1) | set(av2)),
        "invoices": [{
            "id": inv.id, "number": inv.number,
            "client_name": inv.client_name, "status": str(inv.status),
            "total": dinero.a_float(inv.total), "currency": inv.currency,
            "issue_date": str(inv.issue_date) if inv.issue_date else None,
            "due_date": str(inv.due_date) if inv.due_date else None,
            "paid_date": str(inv.paid_date) if inv.paid_date else None,
        } for inv in invoices]
    }


def _get_profitability(tool_input, db, user, now, is_financial_role):
    # Segunda auditoría 2026-11: rol de `GET /profitability/projects` (política)
    # y solo los proyectos que ve (el PM, los suyos).
    pid = tool_input.get("project_id", "")
    if pid:
        projects = buscar_proyecto(db, user, pid, limite=5)
    else:
        projects = db.query(Project).filter(
            Project.id.in_(proyectos_visibles(db, user)),
            Project.status.in_(["active","planning","completed"]),
        ).limit(20).all()
    # Auditoría 22-11-2026 (§7.2): el margen del asistente es el del cálculo
    # único en bloque (`margen_de_proyectos`), el mismo de rentabilidad, panel,
    # EVM y BI. Antes era otro más: contrato o facturado contra horas + gastos,
    # con borradas y monedas mezcladas, y cuatro consultas por proyecto.
    # F4 del motor analítico (29-11-2026): el margen es el de la métrica `margen_por_proyecto`
    # del catálogo (calculada sobre `margen_en_bloque`), con su periodo (el de BI: los
    # últimos 12 meses), auditada y con recibo. El desglose sale del MISMO cálculo y periodo,
    # así que cuadra con la métrica. Si el catálogo no la sirve: el cálculo de siempre (toda
    # la vida del proyecto) y `origen` dice por qué.
    # import tardío: ciclo con app.services.ai_chat.tool_execution.analitica
    from app.services.ai_chat.tool_execution.analitica import cifra_del_catalogo, origen_de
    # import tardío: los tests sustituyen `margen_en_bloque`
    from app.services.margen_de_proyectos import margen_en_bloque
    r, sin_catalogo = cifra_del_catalogo(db, user, "margen_por_proyecto", pregunta="nexus: get_profitability")
    desde = hasta = None
    if r is not None:
        meta = r.get("metrica") or {}
        try:
            desde, hasta = _date.fromisoformat(meta["desde"][:10]), _date.fromisoformat(meta["hasta"][:10])
        except (KeyError, TypeError, ValueError):
            desde = hasta = None
    origen = origen_de(r) if r is not None else sin_catalogo
    if r is not None:
        origen["periodo"] = {"desde": desde.isoformat() if desde else None, "hasta": hasta.isoformat() if hasta else None}
    cifras = margen_en_bloque(db, list(projects), desde, hasta)
    facturado = dict(db.query(Invoice.project_id, func.sum(Invoice.total)).filter(
        Invoice.project_id.in_([p.id for p in projects] or [""]), Invoice.status.in_(["sent", "paid"]),
    ).group_by(Invoice.project_id).all())
    result = []
    for p in projects:
        c = cifras[p.id]
        result.append({
            "id": p.id, "code": p.code, "name": p.name, "client": p.client_name,
            "status": p.status, "contract_amount": p.contract_amount,
            "hours_logged": round(c["hours"], 1), "cost_labour": c["internal_cost"],
            "expenses": c["expenses_cost"], "subcontract": c["subcontract_cost"], "licenses": c["alm_cost"],
            "total_cost": c["total_cost"], "revenue": c["revenue"],
            "invoiced": dinero.a_float(facturado.get(p.id)),
            "gross_margin": c["margin"], "margin_pct": c["margin_pct"],
            "currency": c["currency"], "fx_warnings": c["fx_warnings"],
        })
    result.sort(key=lambda x: (x["margin_pct"] or 0))
    return {"profitability": result, "origen": origen}


def _get_approvals(tool_input, db, user, now, is_financial_role):
    q = scope_request_query(db.query(ApprovalRequest), db, user)
    status = tool_input.get("status", "")
    if status and status != "all": q = q.filter(ApprovalRequest.status == status)
    else: q = q.filter(ApprovalRequest.status == "pending")
    approvals = q.order_by(ApprovalRequest.created_at.desc()).limit(tool_input.get("limit", 20)).all()
    return {"approvals": [{
        "id": a.id, "entity_type": a.entity_type, "entity_summary": a.entity_summary,
        "status": a.status, "requested_by": a.requested_by,
        "current_step": a.current_step,
        "created_at": str(a.created_at)[:10] if a.created_at else None,
    } for a in approvals]}


HANDLERS = {
    "get_expenses": _get_expenses,
    "get_invoices": _get_invoices,
    "get_profitability": _get_profitability,
    "get_approvals": _get_approvals,
}
