"""Textos de salida de «Certificar contecflow» (PENDIENTE 54, 09-12-2026): avisos de la elevación temporal y de la
reapertura de periodos, y la columna de clasificación de las exportaciones. es/en/zh obligatorios."""
from __future__ import annotations

TEXTOS_CERTIFICAR: dict[str, dict[str, str]] = {
    "pam.aviso.pedida": {"es": "Elevación {codigo} pendiente de aprobar ({solicitante})",
                         "en": "Elevation {codigo} awaiting approval ({solicitante})",
                         "zh": "权限提升 {codigo} 等待批准（{solicitante}）"},
    "pam.aviso.decidida": {"es": "Tu elevación {codigo}: {estado}",
                           "en": "Your elevation {codigo}: {estado}",
                           "zh": "你的权限提升 {codigo}：{estado}"},
    "cierre.aviso.reapertura": {"es": "Reapertura {codigo} pendiente de aprobar ({ambito} {periodo})",
                                "en": "Reopening {codigo} awaiting approval ({ambito} {periodo})",
                                "zh": "重新开放 {codigo} 等待批准（{ambito} {periodo}）"},
    "cierre.motivo_desde_ingresos": {"es": "Reapertura pedida desde Reconocimiento de ingresos",
                                     "en": "Reopening requested from Revenue recognition",
                                     "zh": "从收入确认中申请重新开放"},
    "export.col.clasificacion": {"es": "Clasificación", "en": "Classification", "zh": "密级"},
    "clasificacion.publico": {"es": "Público", "en": "Public", "zh": "公开"},
    "clasificacion.interno": {"es": "Interno", "en": "Internal", "zh": "内部"},
    "clasificacion.confidencial": {"es": "Confidencial", "en": "Confidential", "zh": "机密"},
    "clasificacion.restringido": {"es": "Restringido", "en": "Restricted", "zh": "受限"},
}
