"""Textos del resumen ejecutivo de demanda (PDF y PPTX), en es/en/zh.

30-11-2026 (duplicados, bloque 4): `demanda/resumen_ejecutivo.py` escribía sus rótulos en castellano fijo
(«Dictámenes», «Trazabilidad», «Comité:», «Sí/No», «Iniciativa independiente»…) y el número con formato
español, fuese cual fuese el idioma de quien lo pedía. Ahora salen en el idioma del usuario
(`formato_regional.idioma_de_salida`). Mismo formato que `textos_de_salida.py`, que los registra.
"""
from __future__ import annotations

TEXTOS_DEMANDA: dict[str, dict[str, str]] = {
    "demanda.resumen.titulo": {"es": "Resumen ejecutivo", "en": "Executive summary", "zh": "执行摘要"},
    "demanda.resumen.si": {"es": "Sí", "en": "Yes", "zh": "是"},
    "demanda.resumen.no": {"es": "No", "en": "No", "zh": "否"},
    "demanda.resumen.ambito_proyecto": {"es": "Proyecto", "en": "Project", "zh": "项目"},
    "demanda.resumen.ambito_independiente": {"es": "Iniciativa independiente", "en": "Standalone initiative",
                                             "zh": "独立举措"},
    "demanda.resumen.comite": {"es": "Comité: {fecha}", "en": "Committee: {fecha}", "zh": "委员会：{fecha}"},
    "demanda.resumen.business_case": {"es": "Caso de negocio", "en": "Business case", "zh": "业务论证"},
    "demanda.resumen.motivos_comite": {"es": "Motivos para el comité: {motivos}",
                                       "en": "Reasons for the committee: {motivos}", "zh": "提交委员会的理由：{motivos}"},
    "demanda.resumen.dictamenes": {"es": "Dictámenes", "en": "Opinions", "zh": "审议意见"},
    "demanda.resumen.trazabilidad": {"es": "Trazabilidad", "en": "Audit trail", "zh": "可追溯记录"},
    "demanda.resumen.col_fecha": {"es": "Fecha", "en": "Date", "zh": "日期"},
    "demanda.resumen.col_decision": {"es": "Decisión", "en": "Decision", "zh": "决定"},
    "demanda.resumen.col_fase": {"es": "Fase", "en": "Phase", "zh": "阶段"},
    "demanda.resumen.col_actor": {"es": "Quién", "en": "Who", "zh": "执行人"},
    "demanda.resumen.col_justificacion": {"es": "Justificación", "en": "Justification", "zh": "理由"},
    # Resultado de un paso (DemandStepState.status).
    "demanda.resumen.estado.approved": {"es": "aprobado", "en": "approved", "zh": "已批准"},
    "demanda.resumen.estado.rejected": {"es": "rechazado", "en": "rejected", "zh": "已拒绝"},
    "demanda.resumen.estado.done": {"es": "hecho", "en": "done", "zh": "已完成"},
    "demanda.resumen.estado.skipped": {"es": "omitido", "en": "skipped", "zh": "已跳过"},
    "demanda.resumen.estado.pending": {"es": "pendiente", "en": "pending", "zh": "待处理"},
    # Decisiones del log (DemandTransition.decision) que escribe el motor; las propias de un flujo salen tal cual.
    "demanda.resumen.decision.create": {"es": "alta", "en": "created", "zh": "创建"},
    "demanda.resumen.decision.submit": {"es": "enviada", "en": "submitted", "zh": "已提交"},
    "demanda.resumen.decision.approve": {"es": "aprobada", "en": "approved", "zh": "已批准"},
    "demanda.resumen.decision.reject": {"es": "rechazada", "en": "rejected", "zh": "已拒绝"},
    "demanda.resumen.decision.hold": {"es": "en espera", "en": "on hold", "zh": "暂停"},
    "demanda.resumen.decision.complete": {"es": "completada", "en": "completed", "zh": "已完成"},
    "demanda.resumen.decision.request_info": {"es": "información pedida", "en": "information requested",
                                              "zh": "已请求信息"},
    "demanda.resumen.decision.info_provided": {"es": "información aportada", "en": "information provided",
                                               "zh": "已提供信息"},
    "demanda.resumen.decision.committee_scheduled": {"es": "comité agendado", "en": "committee scheduled",
                                                     "zh": "已安排委员会"},
    "demanda.resumen.decision.executive_summary": {"es": "resumen ejecutivo", "en": "executive summary",
                                                   "zh": "执行摘要"},
    "demanda.resumen.decision.execute": {"es": "ejecución", "en": "execution", "zh": "执行"},
    "demanda.resumen.decision.action": {"es": "acción", "en": "action", "zh": "操作"},
}
