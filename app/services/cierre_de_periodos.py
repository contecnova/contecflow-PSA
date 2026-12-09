"""Cierre de periodos común — PENDIENTE 54 (09-12-2026), docs/CIERRE_DE_PERIODOS.md.

- **Cerrar** un mes por ámbito (`imputaciones`, `gastos`, `facturas`, `ingresos`) con `cierre.gestionar`. Los ingresos
  usan el cierre de siempre del reconocimiento de ingresos (`revenue_service.close_period`, `rev_period_closes`); los
  demás, `periodos_cerrados`. Solo meses ya empezados.
- **Bloqueo:** la guarda `app/db/periodos_cerrados.py` corta (409 `periodo_cerrado`) cualquier alta, cambio o baja de
  imputaciones, gastos, facturas y sus líneas con fecha en un mes cerrado, venga de donde venga (en facturas se deja
  el cobro: `CIERRE_FACTURAS_CAMPOS_LIBRES`).
- **Reabrir:** nunca directo. Se pide con motivo (`RPE-0001`); lo aprueba OTRA persona con `cierre.aprobar` por su rol
  (SoD, 409 `cierre_sod_misma_persona`); una petición sin decidir caduca (`CIERRE_REAPERTURA_CADUCA_HORAS`).
- Todo en la cadena de auditoría (`periodos_cerrados`: `CLOSE`, `REQUEST`, `APPROVE`, `REJECT`, `REOPEN`, `EXPIRE`).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Optional

from app.core.codigos_de_error import error
from app.models.cierre_de_periodos import AMBITOS
from app.services.audit import audit_log

RECURSO = "periodos_cerrados"


def _ahora() -> datetime:
    return datetime.now(timezone.utc)


def _aware(v: Optional[datetime]) -> Optional[datetime]:
    return v if v is None or v.tzinfo else v.replace(tzinfo=timezone.utc)


def _ajuste_int(db, clave: str, org) -> int:
    from app.core.config import settings
    from app.services.settings_service import get_runtime_int
    leido = get_runtime_int(db, clave, org)
    return int(leido if leido is not None else getattr(settings, clave))


def _periodo(anio: int, mes: int) -> str:
    return f"{int(anio)}-{int(mes):02d}"


def _validar(ambito: str, anio: int, mes: int) -> None:
    if ambito not in AMBITOS:
        raise error(422, "cierre_ambito_no_valido", ambito=ambito, validos=", ".join(AMBITOS))
    if not (1 <= int(mes) <= 12) or int(anio) < 2000:
        raise error(422, "cierre_periodo_no_valido", periodo=_periodo(anio, mes))


# ── Consulta (la usa la guarda) ───────────────────────────────────────────────

def cerrados(db, org: str, ambito: str) -> set[tuple[int, int]]:
    """Los (año, mes) cerrados de un ámbito en la empresa."""
    if ambito == "ingresos":
        from app.models.revenue import RevenuePeriodClose as R
        filas = db.query(R.period_year, R.period_month).filter(R.organization_id == org).all()
    else:
        from app.models.cierre_de_periodos import PeriodoCerrado as P
        filas = db.query(P.anio, P.mes).filter(P.organization_id == org, P.ambito == ambito).all()
    return {(int(a), int(m)) for a, m in filas}


def esta_cerrado(db, org: str, ambito: str, fecha: Optional[date]) -> bool:
    return bool(fecha) and (fecha.year, fecha.month) in cerrados(db, org, ambito)


# ── Pantalla ──────────────────────────────────────────────────────────────────

def listar(db, user) -> dict:
    from app.models.cierre_de_periodos import PeriodoCerrado as P, ReaperturaDePeriodo as RP
    from app.models.revenue import RevenuePeriodClose as R
    from app.models.user import User
    org = user.organization_id
    caducar(db, org)
    nombres = {u.id: u.full_name for u in db.query(User).filter(User.organization_id == org)}
    periodos = [{"ambito": p.ambito, "periodo": _periodo(p.anio, p.mes), "cerrado_por": nombres.get(p.cerrado_por_user_id),
                 "cerrado_el": p.created_at, "notas": p.notas}
                for p in db.query(P).filter(P.organization_id == org).all()]
    periodos += [{"ambito": "ingresos", "periodo": _periodo(r.period_year, r.period_month),
                  "cerrado_por": nombres.get(r.closed_by), "cerrado_el": r.closed_at, "notas": r.notes}
                 for r in db.query(R).filter(R.organization_id == org).all()]
    periodos.sort(key=lambda d: (d["periodo"], d["ambito"]), reverse=True)
    reaperturas = [{"codigo": r.codigo, "ambito": r.ambito, "periodo": _periodo(r.anio, r.mes), "motivo": r.motivo,
                    "estado": r.estado, "pedida_por": nombres.get(r.pedida_por_user_id), "pedida_el": r.created_at,
                    "es_mia": r.pedida_por_user_id == user.id, "decidida_por": nombres.get(r.decidida_por_user_id),
                    "decidida_el": r.decidida_el, "comentario": r.comentario}
                   for r in db.query(RP).filter(RP.organization_id == org).order_by(RP.created_at.desc()).limit(500)]
    from app.core.capacidades import capacidades_de
    return {"ambitos": list(AMBITOS), "periodos": periodos, "reaperturas": reaperturas,
            "puede_aprobar": "cierre.aprobar" in capacidades_de(db, user)}


def cerrar(db, user, ambito: str, anio: int, mes: int, notas: Optional[str]) -> dict:
    _validar(ambito, anio, mes)
    org = user.organization_id
    hoy = _ahora().date()
    if (int(anio), int(mes)) > (hoy.year, hoy.month):
        raise error(422, "cierre_periodo_futuro", periodo=_periodo(anio, mes))
    if (int(anio), int(mes)) in cerrados(db, org, ambito):
        raise error(409, "periodo_ya_cerrado", anio=anio, mes=mes)
    if ambito == "ingresos":
        from app.services import revenue_service
        revenue_service.close_period(db, org, int(anio), int(mes), user.id, notas)   # audita y confirma
    else:
        from app.models.cierre_de_periodos import PeriodoCerrado as P
        db.add(P(organization_id=org, ambito=ambito, anio=int(anio), mes=int(mes), cerrado_por_user_id=user.id,
                 notas=(notas or "").strip() or None))
        audit_log(db, user, "CLOSE", RECURSO, f"{ambito}:{_periodo(anio, mes)}", f"{ambito} {_periodo(anio, mes)}",
                  new_values={"ambito": ambito, "anio": int(anio), "mes": int(mes), "notas": notas}, organization_id=org)
        db.commit()
    return {"ambito": ambito, "periodo": _periodo(anio, mes)}


def pedir_reapertura(db, user, ambito: str, anio: int, mes: int, motivo: str) -> dict:
    from app.models.cierre_de_periodos import ReaperturaDePeriodo as RP
    _validar(ambito, anio, mes)
    org = user.organization_id
    motivo = (motivo or "").strip()
    if not motivo:
        raise error(422, "cierre_motivo_obligatorio")
    if (int(anio), int(mes)) not in cerrados(db, org, ambito):
        raise error(404, "periodo_no_cerrado")
    abierta = db.query(RP.codigo).filter(RP.organization_id == org, RP.ambito == ambito, RP.anio == int(anio),
                                         RP.mes == int(mes), RP.estado == "pendiente").first()
    if abierta:
        raise error(409, "cierre_reapertura_ya_pedida", reapertura=abierta[0])
    n = db.query(RP).filter(RP.organization_id == org).count()
    r = RP(organization_id=org, codigo=f"RPE-{n + 1:04d}", ambito=ambito, anio=int(anio), mes=int(mes), motivo=motivo,
           estado="pendiente", pedida_por_user_id=user.id,
           solicitud_caduca_el=_ahora() + timedelta(hours=_ajuste_int(db, "CIERRE_REAPERTURA_CADUCA_HORAS", org)))
    db.add(r)
    db.flush()
    audit_log(db, user, "REQUEST", RECURSO, r.id, r.codigo,
              new_values={"ambito": ambito, "periodo": _periodo(anio, mes), "motivo": motivo}, organization_id=org)
    db.commit()
    _avisar(db, user, r)
    return {"codigo": r.codigo, "estado": r.estado}


def _avisar(db, user, r) -> None:
    try:
        from app.core.capacidades import capacidades_de
        from app.models.user import User
        from app.services.notifications import notify_user
        datos = {"codigo": r.codigo, "ambito": r.ambito, "periodo": _periodo(r.anio, r.mes)}
        for otro in db.query(User).filter(User.organization_id == user.organization_id, User.is_active.is_(True),
                                          User.id != user.id).all():
            if "cierre.aprobar" in capacidades_de(db, otro):
                notify_user(db, otro.id, "cierre_reapertura", r.codigo, resource=RECURSO, resource_id=r.id,
                            action_url="/settings/cierre-de-periodos",
                            aviso={"titulo": "cierre.aviso.reapertura", "cuerpo": None, "params": datos})
        db.commit()
    except Exception:
        import logging
        logging.getLogger(__name__).info("cierre: aviso de reapertura no enviado", exc_info=True)


def decidir(db, user, codigo: str, aprobar: bool, comentario: Optional[str]) -> dict:
    from app.core.capacidades import capacidades_de
    from app.models.cierre_de_periodos import PeriodoCerrado as P, ReaperturaDePeriodo as RP
    org = user.organization_id
    caducar(db, org)
    if "cierre.aprobar" not in capacidades_de(db, user):      # por rol: una elevación no aprueba reaperturas
        raise error(403, "capacidad_requerida", capacidad="cierre.aprobar")
    r = db.query(RP).filter(RP.organization_id == org, RP.codigo == codigo).first()
    if r is None:
        raise error(404, "cierre_reapertura_no_encontrada", reapertura=codigo)
    if r.pedida_por_user_id == user.id:
        raise error(409, "cierre_sod_misma_persona")
    if r.estado != "pendiente":
        raise error(409, "cierre_estado_no_valido", estado=r.estado)
    r.estado = "aprobada" if aprobar else "rechazada"
    r.decidida_por_user_id, r.decidida_el, r.comentario = user.id, _ahora(), (comentario or "").strip() or None
    audit_log(db, user, "APPROVE" if aprobar else "REJECT", RECURSO, r.id, r.codigo,
              new_values={"ambito": r.ambito, "periodo": _periodo(r.anio, r.mes), "comentario": r.comentario,
                          "pedida_por_id": r.pedida_por_user_id}, organization_id=org)
    if aprobar:
        if r.ambito == "ingresos":
            from app.services import revenue_service
            revenue_service.reopen_period(db, org, r.anio, r.mes, user.id)        # audita REOPEN y confirma
        else:
            fila = db.query(P).filter(P.organization_id == org, P.ambito == r.ambito, P.anio == r.anio,
                                      P.mes == r.mes).first()
            if fila is not None:
                db.delete(fila)
            audit_log(db, user, "REOPEN", RECURSO, f"{r.ambito}:{_periodo(r.anio, r.mes)}",
                      f"{r.ambito} {_periodo(r.anio, r.mes)}", new_values={"reapertura": r.codigo}, organization_id=org)
    db.commit()
    return {"codigo": r.codigo, "estado": r.estado}


def caducar(db, org) -> int:
    from app.models.cierre_de_periodos import ReaperturaDePeriodo as RP
    ahora, n = _ahora(), 0
    for r in db.query(RP).filter(RP.organization_id == org, RP.estado == "pendiente").all():
        if _aware(r.solicitud_caduca_el) and _aware(r.solicitud_caduca_el) <= ahora:
            r.estado = "caducada"
            audit_log(db, None, "EXPIRE", RECURSO, r.id, r.codigo, old_values={"estado": "pendiente"},
                      new_values={"estado": "caducada"}, organization_id=org)
            n += 1
    if n:
        db.commit()
    return n
