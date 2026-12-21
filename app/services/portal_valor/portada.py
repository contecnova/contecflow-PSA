"""«Lo que hemos conseguido juntos»: la portada del portal (PENDIENTE 76, bloque 1; docs/portal/PORTAL_DE_VALOR.md §3).

Solo lo que el FDE publica (`valor_resultados.publicado_en_portal`, `app/services/fde/valor.py`): por resultado, el
indicador con su partida, objetivo y real (última medición) y la serie para el gráfico. Indicadores de la portada,
calculados SOLO con lo publicado (nunca se enseña lo que el FDE no ha publicado):

- ROI acumulado = (ahorro anual de los resultados publicados conseguidos − coste de los proyectos del cliente) / coste;
  el coste sale del cálculo único de rentabilidad (`fde.valor._coste_de_cliente`). Solo si el usuario tiene
  `can_view_budget` (es dinero); si no, `None`. Sin ahorro conseguido todavía no se calcula (sería un −100 % que no
  dice nada).
- Tiempo hasta el primer valor = días desde la primera asignación FDE de la cuenta hasta la primera medición de un
  resultado publicado que alcanza su objetivo.
- % de objetivos cumplidos entre los publicados vivos.

Además, un resumen de lo pendiente (aprobaciones, facturas, semáforo del servicio y último informe) para que la
portada lleve a donde hay algo que hacer.
"""
from __future__ import annotations

from app.services.portal_valor import comun


def _resultados(db, org: str, client_id: str) -> list:
    from app.models.fde import ValorResultado as R
    return (db.query(R).filter(R.organization_id == org, R.client_id == client_id, R.publicado_en_portal.is_(True))
            .order_by(R.codigo).all())


def _indicadores(db, org: str, client_id: str, filas: list, med: dict, ve_dinero: bool) -> dict:
    from sqlalchemy import func
    from app.models.fde import AsignacionFde as A
    from app.services.fde import valor as v
    vivos = [r for r in filas if r.estado in v.VIVOS]
    conseguidos = [r for r in vivos if r.estado == "conseguido"]
    primera = None
    for r in filas:
        for m in med[r.id]:
            if v._alcanza(r, m.valor):
                primera = m.fecha if primera is None or m.fecha < primera else primera
                break
    inicio = db.query(func.min(A.desde)).filter(A.organization_id == org, A.client_id == client_id).scalar()
    dias = (primera - inicio).days if primera and inicio and primera >= inicio else None
    salida = {
        "resultados": len(filas), "conseguidos": len(conseguidos),
        "pct_objetivos_cumplidos": round(len(conseguidos) / len(vivos) * 100, 1) if vivos else None,
        "dias_hasta_primer_valor": dias, "fecha_primer_valor": comun.iso(primera),
        "ahorro_anual": None, "roi_pct": None, "moneda": None,
    }
    if ve_dinero:
        ahorro = round(sum(float(r.ahorro_anual or 0) for r in conseguidos), 2)
        coste = v._coste_de_cliente(db, org, client_id)
        from app.services.settings_service.por_empresa import moneda_de_empresa
        salida.update({"moneda": moneda_de_empresa(db, org), "ahorro_anual": ahorro, "roi_pct": round((ahorro - coste) / coste * 100, 1) if coste and ahorro else None})
    return salida


def valor(db, cliente, *, con_pendiente: bool = True, con_dinero: bool = True) -> dict:
    """La portada. PENDIENTE 93: la herramienta `cuenta_valor` del asistente pide solo resultados e indicadores
    (`con_pendiente=False`: ni aprobaciones, ni facturas, ni semáforo, ni informe) y sin dinero (`con_dinero=False`:
    ni ahorro ni ROI, que su tarjeta no enseña); la pantalla, todo como siempre."""
    from app.services.fde import valor as v
    org = cliente.organization_id
    client_id = comun.cliente_de(db, cliente)
    filas = _resultados(db, org, client_id)
    med = v._mediciones(db, org, [r.id for r in filas])
    ve_dinero = con_dinero and bool(getattr(cliente, "can_view_budget", False))
    resultados = []
    for r in filas:
        serie = med[r.id]
        ultima = serie[-1] if serie else None
        resultados.append({
            "codigo": r.codigo, "indicador": r.indicador, "unidad": r.unidad, "estado": r.estado,
            "valor_partida": comun.num(r.valor_partida), "objetivo": comun.num(r.objetivo),
            "real": comun.num(ultima.valor) if ultima else None, "fecha_real": comun.iso(ultima.fecha) if ultima else None,
            "fecha_comprometida": comun.iso(r.fecha_comprometida),
            "progreso": v.progreso(r.valor_partida, r.objetivo, ultima.valor if ultima else None),
            "ahorro_anual": comun.num(r.ahorro_anual) if ve_dinero else None,
            "serie": [{"fecha": comun.iso(m.fecha), "valor": comun.num(m.valor)} for m in serie],
        })
    salida = {"indicadores": _indicadores(db, org, client_id, filas, med, ve_dinero), "resultados": resultados}
    if con_pendiente:
        salida["pendiente"] = _pendiente(db, cliente, client_id)
    return salida


def _pendiente(db, cliente, client_id: str) -> dict:
    from app.models.billing_reports import Invoice, InvoiceStatus
    from app.models.portal_valor import AprobacionDelCliente as A, InformeEjecutivo as I
    from app.services.portal_valor import estado
    org = cliente.organization_id
    aprobaciones = db.query(A.id).filter(A.organization_id == org, A.client_id == client_id,
                                         A.estado == "pendiente").count()
    facturas = None
    if getattr(cliente, "can_view_budget", False):
        facturas = db.query(Invoice.id).filter(Invoice.organization_id == org, Invoice.client_id == client_id,
                                               Invoice.total > 0, Invoice.status.in_((InvoiceStatus.sent, InvoiceStatus.overdue))).count()
    ultimo = (db.query(I).filter(I.organization_id == org, I.client_id == client_id, I.estado == "publicado")
              .order_by(I.periodo.desc()).first())
    return {
        "aprobaciones": aprobaciones, "facturas": facturas,
        "semaforo": estado.semaforo_global(db, org, client_id),
        "ultimo_informe": {"codigo": ultimo.codigo, "periodo": ultimo.periodo} if ultimo else None,
    }
