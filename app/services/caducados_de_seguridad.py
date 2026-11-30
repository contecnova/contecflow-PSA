"""Limpieza por retención de lo caducado de los cierres multitenant (29-11-2026, multitenant §6.5).

Los tokens de BI embebido, los enlaces públicos de estado de proyecto y los
códigos de verificación son filas con caducidad. Caducados (o usados) dejan de
valer al instante; la fila se conserva `DIAS_DE_RETENCION` días más para poder
contestar «¿estaba revocado?» y luego se borra. El alta, la revocación y la
verificación ya están en el registro de auditoría, que no se purga aquí.

Una empresa cada vez (`en_cada_organizacion`, tarea `purgar_caducados_de_seguridad`).
Los vínculos de bot y los identificadores verificados no caducan: se quitan a
mano o con la persona (RGPD) o la empresa (baja).
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

#: Días que se guarda una fila después de caducar o usarse.
DIAS_DE_RETENCION = 30


def purgar(db, org_id: str) -> dict:
    from app.models.cierres_multitenant import BiEmbedToken, CodigoDeVerificacion, EnlaceDeEstadoDeProyecto

    corte = datetime.now(timezone.utc) - timedelta(days=DIAS_DE_RETENCION)
    borrados = {
        "bi_embed_tokens": db.query(BiEmbedToken).filter(
            BiEmbedToken.organization_id == org_id, BiEmbedToken.expires_at < corte,
        ).delete(synchronize_session=False),
        "enlaces_de_estado_de_proyecto": db.query(EnlaceDeEstadoDeProyecto).filter(
            EnlaceDeEstadoDeProyecto.organization_id == org_id, EnlaceDeEstadoDeProyecto.expires_at < corte,
        ).delete(synchronize_session=False),
        "codigos_de_verificacion": db.query(CodigoDeVerificacion).filter(
            CodigoDeVerificacion.organization_id == org_id,
            (CodigoDeVerificacion.expires_at < corte) | (CodigoDeVerificacion.consumed_at < corte),
        ).delete(synchronize_session=False),
    }
    return borrados
