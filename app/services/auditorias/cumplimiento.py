"""Auditorías como evidencia automática de cumplimiento (F6, 30-11-2026).

Docs: docs/AUDITORIAS.md §15.3 y docs/CERTIFICACIONES.md §3.6. Tres controles del informe de cumplimiento
(`app/services/informe_de_cumplimiento.generar`), medidos sobre los datos vivos de la empresa, que Certificaciones
toma como medida automática de sus controles comunes (`catalogo.MEDIDAS` → `programas._medida`, sin repetir el
cálculo):

- `audit_programme_executed` (medida `programa_auditoria_interna`, control común `auditoria-interna`): en los últimos
  12 meses hay auditorías hechas (de los dos orígenes) y ninguna del módulo está vencida; da el cumplimiento del plan
  de esos 12 meses con la MISMA función que la pantalla y el catálogo (`planificacion.cumplimiento_de`).
- `audit_capa_on_time` (medida `acciones_correctivas_a_tiempo`, control común `no-conformidades-acciones-correctivas`):
  acciones de los hallazgos hechas a tiempo, tarde, abiertas vencidas y verificadas eficaces o no (12 meses).
- `audit_lpa_up_to_date` (medida `lpa_al_dia`, para los controles propios de la empresa): ninguna auditoría por capas
  (LPA) vencida y cumplimiento por capa de los últimos 90 días (`lpa.cobertura_de`).

Nada fijo salvo las ventanas (12 meses y 90 días, como el resto del informe); sin datos → `info` (no se inventa un
«cumple»). Sin datos personales en lo medido (solo cifras).
"""
from __future__ import annotations

from datetime import date, timedelta

#: Estados que cuentan como auditoría hecha (los dos orígenes: el módulo y Certificaciones).
_HECHAS = ("enviada", "en_revision", "informe", "cerrada")
_ABIERTAS = ("planificada", "asignada", "en_curso")
_MARCOS_PROGRAMA = ("ISO27001 9.2", "ISO9001 9.2", "ISO14001 9.2", "ISO45001 9.2", "TISAX 1.5.1", "IEC62443 SM-12")
_MARCOS_CAPA = ("ISO27001 10.2", "ISO9001 10.2", "NIS2 art.21.4", "IEC62443 SM-11", "SOX ELC-04")
_MARCOS_LPA = ("IATF16949 9.2.2.3", "ISO9001 9.1.1")


def _hoy() -> date:
    from app.core.timeutil import utcnow_aware  # PENDIENTE 146: un único reloj
    return utcnow_aware().date()


def medir(db, org: str, hoy: date | None = None) -> dict:
    """Las cifras de los tres controles (las usa `controles` y los tests)."""
    from app.models.auditorias import ORIGEN_MODULO, AudAccion, AudAuditoria
    from app.services.auditorias.lpa import cobertura_de
    from app.services.auditorias.planificacion import cumplimiento_de
    dia = hoy or _hoy()
    hace_un_anio = dia - timedelta(days=365)

    auds = db.query(AudAuditoria).filter(AudAuditoria.organization_id == org, AudAuditoria.estado != "anulada")
    hechas = 0
    for a in auds.filter(AudAuditoria.estado.in_(_HECHAS)).all():
        cuando = a.enviada_en or a.cerrada_en
        fecha = cuando.date() if cuando else (a.fecha_fin or a.fecha_prevista)
        if fecha is not None and fecha >= hace_un_anio:
            hechas += 1
    vencidas = sum(1 for a in auds.filter(AudAuditoria.origen == ORIGEN_MODULO, AudAuditoria.estado.in_(_ABIERTAS))
                   .all() if (a.ventana_hasta or a.fecha_prevista) is not None
                   and (a.ventana_hasta or a.fecha_prevista) < dia)
    plan = cumplimiento_de(db, org, hace_un_anio, dia, agrupar="tipo")["total"]

    acciones = db.query(AudAccion).filter(AudAccion.organization_id == org).all()
    a_tiempo = tarde = abiertas_vencidas = eficaces = no_eficaces = 0
    for x in acciones:
        if x.estado in ("abierta", "en_curso"):
            abiertas_vencidas += int(x.fecha_limite is not None and x.fecha_limite < dia)
            continue
        hecho = x.hecho_en
        if hecho is None or hecho.date() < hace_un_anio:
            continue
        if x.fecha_limite is None or hecho.date() <= x.fecha_limite:
            a_tiempo += 1
        else:
            tarde += 1
        eficaces += int(x.estado == "verificada")
        no_eficaces += int(x.estado == "no_eficaz")

    lpa = cobertura_de(db, org, dia - timedelta(days=90), dia)
    lpa_vencidas = sum(n.get("vencida", 0) for n in lpa["niveles"])
    lpa_previstas = sum(n.get("total", 0) for n in lpa["niveles"])
    return {
        "programa": {"audits_done_12m": hechas, "module_audits_overdue": vencidas,
                     "plan_compliance_pct_12m": plan["cumplimiento"], "planned_12m": plan["total"]},
        "capa": {"done_on_time_12m": a_tiempo, "done_late_12m": tarde, "open_overdue": abiertas_vencidas,
                 "verified_effective_12m": eficaces, "verified_not_effective_12m": no_eficaces,
                 "on_time_pct_12m": round(100 * a_tiempo / (a_tiempo + tarde), 2) if a_tiempo + tarde else None},
        "lpa": {"layers": len(lpa["niveles"]), "planned_90d": lpa_previstas, "overdue_90d": lpa_vencidas,
                "by_layer_pct_90d": {str(n["nivel"]): n.get("cumplimiento") for n in lpa["niveles"]}},
    }


def controles(db, org: str, _control, hoy: date | None = None) -> list[dict]:
    m = medir(db, org, hoy)
    p, c, lpa = m["programa"], m["capa"], m["lpa"]
    if p["audits_done_12m"] == 0 and p["planned_12m"] == 0:
        estado_programa = "info"           # sin auditorías ni plan: no hay qué medir (no se inventa un «cumple»)
    else:
        estado_programa = "pass" if p["audits_done_12m"] > 0 and p["module_audits_overdue"] == 0 else "attention"
    if c["done_on_time_12m"] + c["done_late_12m"] + c["open_overdue"] == 0:
        estado_capa = "info"
    else:
        estado_capa = "pass" if c["open_overdue"] == 0 and c["done_late_12m"] == 0 else "attention"
    estado_lpa = "info" if lpa["planned_90d"] == 0 else ("pass" if lpa["overdue_90d"] == 0 else "attention")
    return [
        _control("audit_programme_executed", estado_programa, p,
                 "aud_auditorias (hechas en 12 meses, vencidas del módulo y cumplimiento del plan)", _MARCOS_PROGRAMA),
        _control("audit_capa_on_time", estado_capa, c,
                 "aud_acciones (hechas a tiempo o tarde en 12 meses, abiertas vencidas, eficacia)", _MARCOS_CAPA),
        _control("audit_lpa_up_to_date", estado_lpa, lpa,
                 "aud_auditorias con capa LPA (90 días) y aud_niveles_lpa", _MARCOS_LPA),
    ]
