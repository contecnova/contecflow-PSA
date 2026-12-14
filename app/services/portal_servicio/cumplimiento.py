"""Cumplimiento para el auditor del cliente (PENDIENTE 76, bloque 5; docs/portal/PORTAL_SERVICIO.md §1.6).

Lo que el cliente descarga para su auditor, sin pedirlo al equipo:

- **SLA certificado** por mes (incidencias resueltas a tiempo, el mismo cálculo que el informe ejecutivo
  `portal_valor.informes._servicio`): PDF con la marca, las cifras y su huella SHA-256; cada emisión queda en la
  cadena de auditoría (cualquiera puede verificar la huella con el rastro).
- **Informe de seguridad**: alertas recibidas por su empresa con lectura y aplicación agregadas (CSV).
- **Formación**: evidencia de formación de su gente (PDF/CSV; administrador o responsable de formación).
- **RGPD**: qué se guarda de ellos, cuánto tiempo (ajustes de retención) y el enlace a «Mis datos» (exportación).
"""
from __future__ import annotations

import hashlib
import json
from datetime import date
from typing import Optional

from app.core.codigos_de_error import error
from app.services.analitica.salida.exportar import csv_texto
from app.services.portal_servicio import comun


def _mes(periodo: str) -> tuple[date, date]:
    try:
        anio, mes = (int(x) for x in periodo.split("-", 1))
        inicio = date(anio, mes, 1)
    except (ValueError, TypeError):
        raise error(422, "valor_no_valido", valor=periodo)
    fin = date(anio + (mes // 12), mes % 12 + 1, 1)
    return inicio, fin


def _sla(db, org: str, client_id: str, periodo: str) -> dict:
    from app.services.portal_valor.informes import _servicio
    inicio, fin = _mes(periodo)
    return _servicio(db, org, client_id, inicio, fin)


def resumen(db, cliente) -> dict:
    client_id = comun.cliente_de(db, cliente)
    org = cliente.organization_id
    hoy = comun.hoy()
    meses = []
    anio, mes = hoy.year, hoy.month
    for _ in range(12):
        mes -= 1
        if mes == 0:
            anio, mes = anio - 1, 12
        periodo = f"{anio:04d}-{mes:02d}"
        s = _sla(db, org, client_id, periodo)
        meses.append({"periodo": periodo, "resueltas": s["resueltas"], "a_tiempo": s["a_tiempo"],
                      "sla_pct": s["sla_pct"]})
    aj = comun.ajustes(db, org)
    from app.services.portal_valor.comun import ajustes as ajustes_pv
    pv = ajustes_pv(db, org)
    retencion = [
        {"dato": "acuses_de_alertas", "dias": int(aj.PORTAL_ALERTAS_ACUSES_RETENCION_DIAS or 0)},
        {"dato": "avance_de_formacion", "dias": int(aj.PORTAL_FORMACION_RETENCION_DIAS or 0)},
        {"dato": "comentarios", "dias": int(aj.PORTAL_COMENTARIOS_RETENCION_DIAS or 0)},
        {"dato": "votos", "dias": int(getattr(pv, "PORTAL_VOTOS_RETENCION_DIAS", 0) or 0)},
    ]
    puede_formacion = (comun.tiene_papel(db, cliente, comun.PAPEL_ADMIN)
                       or comun.tiene_papel(db, cliente, comun.PAPEL_FORMACION))
    return {"sla": meses, "retencion": retencion, "evidencia_formacion": puede_formacion}


def certificado_sla(db, cliente, periodo: str) -> tuple[bytes, str]:
    from app.services.textos_de_salida import texto
    client_id = comun.cliente_de(db, cliente)
    org = cliente.organization_id
    s = _sla(db, org, client_id, periodo)
    ref = comun.ref_cliente(db, org, client_id) or {}
    cifras = {"cliente": ref.get("nombre"), "periodo": periodo, "resueltas": s["resueltas"],
              "a_tiempo": s["a_tiempo"], "sla_pct": s["sla_pct"]}
    huella = hashlib.sha256(json.dumps(cifras, sort_keys=True).encode()).hexdigest()
    idioma = getattr(cliente, "language", None)
    inicio, fin = _mes(periodo)
    parrafos = [texto("ps.sla.cliente", idioma, cliente=ref.get("nombre") or ""),
                texto("ps.sla.periodo", idioma, desde=inicio.isoformat(), hasta=fin.isoformat()),
                texto("ps.sla.cumplimiento", idioma, pct=s["sla_pct"]),
                texto("ps.sla.incidencias", idioma, resueltas=s["resueltas"], a_tiempo=s["a_tiempo"])]
    contenido = comun.pdf_sencillo(db, org, idioma, texto("ps.sla.titulo", idioma), parrafos,
                                   pie=texto("ps.sla.huella", idioma, huella=huella))
    comun.auditar_cliente(db, cliente, "certify_sla", "portal_cumplimiento", client_id, periodo,
                          {**cifras, "sha256": huella})
    db.commit()
    return contenido, f"SLA-{periodo}"


def evidencia_alertas(db, cliente) -> str:
    """CSV de alertas recibidas por su empresa con lectura y aplicación agregadas (sin datos de cada persona)."""
    from app.services.portal_servicio.integraciones import exportar
    from app.services.textos_de_salida import texto
    client_id = comun.cliente_de(db, cliente)
    idioma = getattr(cliente, "language", None)
    filas = exportar(db, cliente.organization_id, client_id)["alertas"]
    cols = ("codigo", "tipo", "gravedad", "publicada", "destinatarios", "leidas", "aplicadas")
    # El exportador único: separador regional y fórmulas neutralizadas (`celdas_seguras`).
    contenido = csv_texto([texto(f"ps.csv.{c}", idioma) for c in cols], ([f[c] for c in cols] for f in filas),
                          idioma=idioma)
    comun.auditar_cliente(db, cliente, "export", "portal_cumplimiento", client_id, "alertas", {"filas": len(filas)})
    db.commit()
    return contenido


def evidencia_formacion(db, cliente, formato: str = "pdf") -> tuple[bytes, str, str]:
    from app.services.portal_servicio import formacion_informe
    if not (comun.tiene_papel(db, cliente, comun.PAPEL_ADMIN)
            or comun.tiene_papel(db, cliente, comun.PAPEL_FORMACION)):
        raise error(403, "portal_sin_permiso", permiso=comun.PAPEL_FORMACION)
    client_id = comun.cliente_de(db, cliente)
    idioma: Optional[str] = getattr(cliente, "language", None)
    comun.auditar_cliente(db, cliente, "export", "portal_cumplimiento", client_id, "formacion", {"formato": formato})
    db.commit()
    if formato == "csv":
        return (formacion_informe.informe_csv(db, cliente.organization_id, client_id, idioma).encode("utf-8-sig"),
                "text/csv", "formacion.csv")
    return formacion_informe.informe_pdf(db, cliente.organization_id, client_id, idioma), "application/pdf", \
        "formacion.pdf"
