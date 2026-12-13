"""Trabajo de fondo de los bloques 5-7 del portal (PENDIENTE 76): `app.worker.portal_servicio`, cada hora y por empresa.

- Alertas: caducar las vencidas, reenvío único de las críticas sin leer, fuentes automáticas (solo borradores) cada
  `PORTAL_ALERTAS_FUENTES_HORAS` y retención de acuses.
- Formación (a las 6:00 de la empresa, una vez al día): materializar asignaciones (altas nuevas), reglas de alta y
  de despliegue, recordatorios, renovación de certificados caducados y retención.
- Documentación: retención de comentarios.
"""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def cada_hora(db, org) -> dict:
    from app.services.formato_regional import ahora_local
    from app.services.portal_servicio import alertas, alertas_fuentes, documentacion, formacion_asignar
    from app.services.portal_servicio import formacion_informe
    org_id = getattr(org, "id", org)
    salida = {"alertas_caducadas": alertas.caducar(db, org_id),
              "alertas_reenviadas": alertas.reenvio_automatico(db, org_id)}
    hora = ahora_local(db, org_id).hour
    salida["borradores_de_fuentes"] = alertas_fuentes.leer_si_toca(db, org_id, hora)
    if hora == 6:
        salida["inscripciones_nuevas"] = formacion_asignar.materializar_todas(db, org_id)
        salida["bienvenidas"] = formacion_asignar.por_altas(db, org_id)
        salida["formacion_de_despliegues"] = formacion_asignar.por_despliegues(db, org_id)
        salida["recordatorios"] = formacion_informe.recordatorios(db, org_id)
        salida["renovaciones"] = formacion_informe.renovar_caducados(db, org_id)
        salida["formacion_purgada"] = formacion_informe.purgar(db, org_id)
        salida["acuses_purgados"] = alertas.purgar_acuses(db, org_id)
        salida["comentarios_purgados"] = documentacion.purgar_comentarios(db, org_id)
    db.commit()
    return salida
