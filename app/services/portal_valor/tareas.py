"""Trabajo de fondo del portal de valor (PENDIENTE 76): `app.worker.portal_valor`, cada hora y por empresa."""
from __future__ import annotations
from app.services.portal_valor import informes, votos


def cada_hora(db, org) -> dict:
    """Informe ejecutivo (preparar y enviar), avisos de peticiones votadas ya entregadas y retención."""
    org_id = getattr(org, "id", org)
    salida = informes.tarea_mensual(db, org_id)
    salida["avisos_de_votos"] = votos.avisar_entregadas(db, org_id)
    salida["votos_purgados"] = votos.purgar(db, org_id)
    salida["destinatarios_purgados"] = informes.purgar_destinatarios(db, org_id)
    db.commit()
    return salida
