"""Historia · flujos tardíos y comprobación de cobertura de la bandeja.

ORDEN 950: después de los módulos de dominio (100-899) y antes del relleno (`zz_relleno`, 999),
porque las entidades de algunos tipos de aprobación las siembran otros módulos (ALM, licencias,
vulnerabilidades, cartera, catálogo del service desk). Para cada tipo de `fuentes.TIPOS` que aún
no tenga solicitudes crea solicitudes sobre esas entidades en todos los estados, y garantiza que
toda persona de la plantilla tiene flujos (como solicitante o aprobador). Al final MIDE y escribe:
personas sin ningún flujo y tipos sin instancias (ambos deben ser 0).
"""
from __future__ import annotations

from sqlalchemy import func, or_, select

from datetime import timedelta

from app.db.seed_parts.historia._util_b import Lote, M, Recuento, plantilla, utc
from app.db.seed_parts.historia.p50_aprobaciones_bpm import FLUJOS, _Bandeja

ORDEN = 950
#: Se ejecuta en cada siembra: solo completa lo que falte (idempotente por sí mismo) y vuelve a medir.
SIEMPRE = True

#: tipo → (tabla de la entidad, columna de quien la pide o None, cómo resumirla).
ENTIDADES = {
    "alm_assignment": ("alm_license_assignments", "holder_user_id", "Asignación de licencia o equipo"),
    "license_reclaim": ("alm_uso_recuperaciones", "user_id", "Recuperación de licencia sin uso"),
    "vuln_exception": ("sw_vuln_exceptions", "requested_by", "Excepción de vulnerabilidad"),
    "portfolio_gate": ("portfolio_proposals", "requested_by", "Fase de cartera"),
    "catalog_request": ("sd_tickets", None, "Petición del catálogo"),
    "demand_step": ("demand_step_states", None, "Paso de demanda"),
    "bpmn_step": ("bpmn_instance_steps", None, "Paso de proceso"),
    "document": ("documents", None, "Revisión de documento"),
}
ESTADOS = ("approved", "approved", "rejected", "pending", "cancelled", "approved")


def sembrar(db, ctx) -> dict[str, int]:
    # import tardío: core/db no cargan servicios y sin ciclo de carga (156)
    from app.services.approval_engine.fuentes import TIPOS
    r, lote = Recuento(db, ctx), Lote()
    personas = plantilla(db, ctx)
    b = _Bandeja(db, ctx, lote, personas)
    if not _cargar_flujos(db, ctx, b):
        print("  historia.p60: no hay flujos de p50; nada que completar")
        return {}
    AR = M("approval_requests")
    con = {t for (t,) in db.execute(select(AR.entity_type).where(AR.organization_id == ctx.org_id).distinct())}
    for tipo in [t for t in (*TIPOS, "document") if t not in con and t in ENTIDADES]:
        if tipo in CREAR:
            CREAR[tipo](db, ctx, r, personas)
        _tipo(db, ctx, b, tipo, personas)
    _cubrir_personas(db, ctx, b, personas)
    lote.volcar(r, ["approval_requests", "approval_request_steps", "approval_decisions"])
    db.flush()
    _medir(db, ctx, personas, TIPOS)
    return r.filas


def _cargar_flujos(db, ctx, b: _Bandeja) -> bool:
    W = M("approval_workflows")
    for tipo, variantes in FLUJOS.items():
        nombre, _defecto, _cond, pasos = variantes[0]
        wid = db.execute(select(W.id).where(W.organization_id == ctx.org_id, W.entity_type == tipo,
                                            W.name == nombre)).scalar()
        if wid:
            b.flujo[tipo] = (wid, pasos)
    return bool(b.flujo)


def _tipo(db, ctx, b: _Bandeja, tipo: str, personas) -> None:
    tabla, col_quien, texto = ENTIDADES[tipo]
    T = M(tabla)
    fecha = getattr(T, "created_at", None)
    cols = [T.id, fecha if fecha is not None else T.id] + ([getattr(T, col_quien)] if col_quien else [])
    filas = db.execute(select(*cols).where(T.organization_id == ctx.org_id).limit(60)).all()
    activos = [p for p in personas if p.baja is None] or personas
    for n, f in enumerate(filas):
        quien = (f[2] if col_quien and len(f) > 2 and f[2] in b.personas else None) or ctx.elegir(activos).id
        cuando = f[1] if fecha is not None and f[1] else ctx.instante()
        b.solicitud(tipo, f.id, f"{texto} · {cuando:%d/%m/%Y} · nº {n + 1}", quien, cuando, ESTADOS[n % len(ESTADOS)])


def _con_flujo(db, ctx) -> set:
    AR, AD, AS = M("approval_requests"), M("approval_decisions"), M("approval_request_steps")
    ids = {u for (u,) in db.execute(select(AR.requested_by).where(AR.organization_id == ctx.org_id).distinct())}
    ids |= {u for (u,) in db.execute(select(AD.approver_id).where(AD.organization_id == ctx.org_id).distinct())}
    ids |= {u for (u,) in db.execute(select(AS.approver_user_id).where(AS.organization_id == ctx.org_id).distinct())}
    return ids


def _cubrir_personas(db, ctx, b: _Bandeja, personas) -> None:
    """Quien no tenga ninguna solicitud ni decisión recibe una revisión de su ficha (tipo `document`)."""
    ya = _con_flujo(db, ctx) | {f["requested_by"] for f in b.lote.tablas.get("approval_requests", [])}
    D = M("documents")
    doc = db.execute(select(D.id).where(D.organization_id == ctx.org_id).limit(1)).scalar()
    for p in personas:
        if p.id not in ya and doc and "document" in b.flujo:
            cuando = max(p.alta, ctx.inicio)
            b.solicitud("document", doc, f"Revisión de documento · contrato y anexos de {p.nombre}", p.id, cuando,
                        "approved" if p.baja else "pending")


def _medir(db, ctx, personas, tipos) -> None:
    AR = M("approval_requests")
    sin_flujo = [p for p in personas if p.id not in _con_flujo(db, ctx)]
    por_tipo = dict(db.execute(select(AR.entity_type, func.count()).where(AR.organization_id == ctx.org_id)
                               .group_by(AR.entity_type)).all())
    vacios = [t for t in tipos if not por_tipo.get(t)]
    U = M("users")
    jefes = {m for (m,) in db.execute(select(U.manager_id).where(U.organization_id == ctx.org_id, U.is_active.is_(True),
                                                                 U.manager_id.isnot(None)).distinct())}
    AS = M("approval_request_steps")
    con_pendiente = {u for (u,) in db.execute(
        select(AS.approver_user_id).join(AR, AR.id == AS.request_id)
        .where(AR.organization_id == ctx.org_id, AR.status == "pending", AS.step_order == AR.current_step,
               or_(AS.approver_user_id.in_(jefes), AS.approver_user_id.is_(None))).distinct())}
    print(f"  historia.p60: personas sin ningún flujo = {len(sin_flujo)} de {len(personas)}; "
          f"tipos sin instancias = {len(vacios)} {vacios or ''}; "
          f"responsables con pendientes hoy = {len(con_pendiente & jefes)} de {len(jefes)}")


# ── Entidades mínimas cuando ningún otro módulo las sembró ───────────────────────

def _vacia(db, ctx, tabla: str) -> bool:
    T = M(tabla)
    return db.execute(select(T.id).where(T.organization_id == ctx.org_id).limit(1)).first() is None


def _crear_propuestas(db, ctx, r: Recuento, personas) -> None:
    if not _vacia(db, ctx, "portfolio_proposals"):
        return
    rng = ctx.rng
    pmo = [p for p in personas if p.departamento in ("PMO", "Dirección")] or personas
    cartera = r.insertar(M("portfolios"), [{"name": "Cartera de iniciativas estratégicas", "status": "active",
                                            "is_active": True, "owner_id": pmo[0].id, "budget_total": 2500000.0,
                                            "start_date": ctx.inicio, "created_at": utc(ctx.inicio)}])[0]
    filas = []
    for n in range(24):
        quien = rng.choice(pmo)
        cuando = ctx.fecha()
        filas.append({"portfolio_id": cartera, "title": f"Iniciativa {n + 1}: {rng.choice(['nube', 'datos', 'ERP', 'portal', 'IA'])}",
                      "description": "Propuesta de inversión evaluada por la PMO", "requested_by": quien.id,
                      "sponsor_id": pmo[0].id, "estimated_budget": float(rng.choice((80000, 150000, 400000))),
                      "estimated_hours": float(rng.choice((800, 1600, 4000))), "status": rng.choice(
                          ["draft", "in_review", "approved", "rejected"]), "gate_index": rng.randint(0, 3),
                      "score": round(rng.uniform(40, 95), 1), "created_at": utc(cuando)})
    r.insertar(M("portfolio_proposals"), filas)


def _crear_recuperaciones(db, ctx, r: Recuento, personas) -> None:
    if not _vacia(db, ctx, "alm_uso_recuperaciones"):
        return
    A, L = M("alm_license_assignments"), M("alm_licenses")
    licencias = [x for (x,) in db.execute(select(L.id).where(L.organization_id == ctx.org_id))]
    hay = db.execute(select(A.id).where(A.organization_id == ctx.org_id, A.license_id.isnot(None)).limit(1)).first()
    if licencias and not hay:
        activos = [p for p in personas if p.baja is None]
        r.insertar(A, [{"resource_type": "license", "license_id": ctx.elegir(licencias), "holder_type": "user",
                        "holder_user_id": p.id, "mode": "assignment", "quantity": 1, "status": "active",
                        "valid_from": max(p.alta, ctx.inicio), "source": "manual", "assigned_at": utc(max(p.alta, ctx.inicio))}
                       for p in ctx.elegir(activos, k=25)])
    asign = db.execute(select(A.id, A.license_id, A.holder_user_id).where(A.organization_id == ctx.org_id,
                                                                          A.license_id.isnot(None)).limit(30)).all()
    r.insertar(M("alm_uso_recuperaciones"), [
        {"assignment_id": a.id, "license_id": a.license_id, "user_id": a.holder_user_id,
         "estado": ctx.elegir(["aviso_persona", "pendiente_aprobacion", "recuperada", "conservada"]),
         "politica": "Sin uso en 60 días", "dias_sin_uso": ctx.rng.randint(60, 200),
         "coste_anual": float(ctx.rng.choice((120, 480, 900))), "iniciada_at": ctx.instante(),
         "motivo": "Licencia sin uso detectada por el conector"} for a in asign])


def _crear_excepciones(db, ctx, r: Recuento, personas) -> None:
    if not _vacia(db, ctx, "sw_vuln_exceptions"):
        return
    rng = ctx.rng
    sec = [p for p in personas if p.departamento in ("Ciberseguridad", "Infraestructura")] or personas
    if _vacia(db, ctx, "sw_findings"):
        prod = r.insertar(M("sw_products"), [{"name": "OpenSSL", "category": "library", "vendor_name": "OpenSSL Project",
                                              "match_key": "generic:openssl", "created_at": utc(ctx.inicio)}])[0]
        vulns = r.insertar(M("sw_vulnerabilities"), [
            {"vuln_id": f"CVE-{2018 + n}-{1000 + n * 37}", "title": "Fallo de validación en la librería", "severity":
             rng.choice(["high", "critical", "medium"]), "cvss_score": round(rng.uniform(5, 9.8), 1), "source": "nvd",
             "created_at": utc(ctx.inicio)} for n in range(8)])
        r.insertar(M("sw_findings"), [
            {"finding_key": f"openssl:{v}", "vulnerability_id": v, "product_id": prod, "status": "open",
             "severity": "high", "environment": "production", "first_seen_at": ctx.instante()} for v in vulns])
    F = M("sw_findings")
    hallazgos = [f for (f,) in db.execute(select(F.id).where(F.organization_id == ctx.org_id).limit(20))]
    r.insertar(M("sw_vuln_exceptions"), [
        {"finding_id": f, "reason": "Sistema heredado sin parche disponible del fabricante",
         "compensating_controls": "Segmentación de red y WAF", "expires_at": ctx.hoy + timedelta(days=rng.randint(-60, 180)),
         "status": rng.choice(["pending", "approved", "rejected", "expired"]), "requested_by": rng.choice(sec).id,
         "created_at": ctx.instante()} for f in hallazgos])


CREAR = {"portfolio_gate": _crear_propuestas, "license_reclaim": _crear_recuperaciones,
         "vuln_exception": _crear_excepciones}
