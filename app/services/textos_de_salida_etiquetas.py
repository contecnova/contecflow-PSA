"""Tablas código → etiqueta que el servidor devuelve, en es/en/zh (01-12-2026, cierre del punto 12d).

Medido (docs/auditoria/2026-11-22/ESTADO_Y_COLA.md §8, 12d): quedaban tablas `{código: "Etiqueta"}`
en castellano fijo en los servicios (etapas de oportunidad, estados y tipos de contrato, riesgo,
tipos de activo, niveles y categorías de habilidad, motores semánticos, estados de UAT del portal...)
y en las métricas de informes (con rótulos sueltos como «Sin asignar» o «A tiempo»). Cualquier
persona, en cualquier idioma, las veía en castellano.

Ahora cada código tiene su clave aquí y la tabla del servicio es un `Rotulos`: se lee igual que el
diccionario de antes (`TABLA.get(codigo, codigo)`, `TABLA[codigo]`), pero cada lectura pinta la
etiqueta en el idioma de la petición (`texto`, `X-Idioma`). Un código que no está sale tal cual.
Los que ya tenían clave (`ticket.estado.*`, `ticket.tipo.*`, `ticket.prioridad.*`, `cr.estado.*`,
`ausencia.tipo.*`, `ausencia.estado.*`, `gasto.categoria.*`) se reutilizan: no se duplica nada.

Lo registra `textos_de_salida.py` (`TEXTOS.update`). El vigilante
`tests/test_textos_de_salida_sin_frases_fijas.py` ya no deja escribir una tabla así a mano.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Iterable, Optional


def _grupo(prefijo: str, filas) -> dict[str, dict[str, str]]:
    return {f"{prefijo}.{codigo}": {"es": es, "en": en, "zh": zh} for codigo, es, en, zh in filas}


def _grupo_portal(prefijo: str, filas) -> dict[str, dict[str, str]]:
    idiomas = ("es", "en", "zh", "fr", "de", "it", "pt", "pl")
    return {f"{prefijo}.{fila[0]}": dict(zip(idiomas, fila[1:])) for fila in filas}


TEXTOS_ETIQUETAS: dict[str, dict[str, str]] = {
    **_grupo("etiqueta.oportunidad_etapa", (
        ("lead", "Lead", "Lead", "潜在客户"),
        ("qualification", "Cualificación", "Qualification", "资格确认"),
        ("proposal", "Propuesta", "Proposal", "提案"),
        ("negotiation", "Negociación", "Negotiation", "谈判"),
        ("won", "Ganada", "Won", "赢单"),
        ("lost", "Perdida", "Lost", "丢单"),
        ("cancelled", "Cancelada", "Cancelled", "已取消"))),
    **_grupo("etiqueta.contrato_estado", (
        ("draft", "Borrador", "Draft", "草稿"),
        ("active", "Activo", "Active", "生效中"),
        ("expired", "Vencido", "Expired", "已到期"),
        ("completed", "Completado", "Completed", "已完成"),
        ("cancelled", "Cancelado", "Cancelled", "已取消"))),
    **_grupo("etiqueta.contrato_tipo", (
        ("fixed_price", "Precio fijo", "Fixed price", "固定价格"),
        ("time_material", "Tiempo y materiales", "Time and materials", "工时与材料"),
        ("retainer", "Retainer mensual", "Monthly retainer", "月度预付"),
        ("hourly_bag", "Bolsa de horas", "Hour bank", "工时包"))),
    **_grupo("etiqueta.activo_tipo", (
        ("laptop", "Portátil", "Laptop", "笔记本电脑"),
        ("desktop", "Sobremesa", "Desktop", "台式机"),
        ("server", "Servidor", "Server", "服务器"),
        ("mobile", "Móvil", "Mobile phone", "手机"),
        ("tablet", "Tableta", "Tablet", "平板电脑"),
        ("network", "Red", "Network device", "网络设备"),
        ("printer", "Impresora", "Printer", "打印机"),
        ("monitor", "Monitor", "Monitor", "显示器"),
        ("peripheral", "Periférico", "Peripheral", "外设"),
        ("vm", "Máquina virtual", "Virtual machine", "虚拟机"),
        ("other", "Otro", "Other", "其他"))),
    **_grupo("etiqueta.motor_semantico", (
        ("semantic", "Semántico", "Semantic", "语义"),
        ("llm", "Modelo de lenguaje", "Language model", "语言模型"),
        ("hybrid", "Híbrido", "Hybrid", "混合"),
        ("expert_cache_exact", "Caché exacta", "Exact cache", "精确缓存"),
        ("expert_cache_semantic", "Caché semántica", "Semantic cache", "语义缓存"),
        ("rules_only", "Solo reglas", "Rules only", "仅规则"))),
    **_grupo("etiqueta.riesgo_probabilidad", (
        ("very_low", "Muy baja (<10%)", "Very low (<10%)", "很低（<10%）"),
        ("low", "Baja (10-30%)", "Low (10-30%)", "低（10-30%）"),
        ("medium", "Media (30-60%)", "Medium (30-60%)", "中（30-60%）"),
        ("high", "Alta (60-80%)", "High (60-80%)", "高（60-80%）"),
        ("very_high", "Muy alta (>80%)", "Very high (>80%)", "很高（>80%）"))),
    **_grupo("etiqueta.riesgo_impacto", (
        ("negligible", "Insignificante", "Negligible", "可忽略"),
        ("minor", "Menor", "Minor", "轻微"),
        ("moderate", "Moderado", "Moderate", "中等"),
        ("major", "Mayor", "Major", "重大"),
        ("critical", "Crítico", "Critical", "严重"))),
    **_grupo("etiqueta.riesgo_estado", (
        ("identified", "Identificado", "Identified", "已识别"),
        ("analyzing", "Analizando", "Analysing", "分析中"),
        ("mitigating", "Mitigando", "Mitigating", "缓解中"),
        ("monitoring", "Monitorizando", "Monitoring", "监控中"),
        ("closed", "Cerrado", "Closed", "已关闭"),
        ("materialized", "Materializado", "Materialised", "已发生"))),
    **_grupo("etiqueta.riesgo_categoria", (
        ("technical", "Técnico", "Technical", "技术"),
        ("financial", "Financiero", "Financial", "财务"),
        ("schedule", "Planificación", "Schedule", "进度"),
        ("resource", "Recursos", "Resources", "资源"),
        ("external", "Externo", "External", "外部"),
        ("quality", "Calidad", "Quality", "质量"))),
    **_grupo("etiqueta.habilidad_nivel", (
        ("basic", "Básico", "Basic", "基础"),
        ("intermediate", "Intermedio", "Intermediate", "中级"),
        ("advanced", "Avanzado", "Advanced", "高级"),
        ("expert", "Experto", "Expert", "专家"))),
    **_grupo("etiqueta.habilidad_categoria", (
        ("technical", "Técnica", "Technical", "技术"),
        ("language", "Idioma", "Language", "语言"),
        ("methodology", "Metodología", "Methodology", "方法论"),
        ("tool", "Herramienta", "Tool", "工具"),
        ("soft", "Habilidad blanda", "Soft skill", "软技能"),
        ("certification", "Certificación", "Certification", "认证"))),
    # Códigos que las métricas de informes devolvían en crudo como rótulo (`app/services/metrics/*`).
    **_grupo("etiqueta.tarea_prioridad", (
        ("critical", "Crítica", "Critical", "紧急"), ("high", "Alta", "High", "高"),
        ("medium", "Media", "Medium", "中"), ("low", "Baja", "Low", "低"))),
    **_grupo("etiqueta.factura_estado", (
        ("draft", "Borrador", "Draft", "草稿"), ("sent", "Enviada", "Sent", "已发送"),
        ("paid", "Pagada", "Paid", "已付款"), ("overdue", "Vencida", "Overdue", "逾期"),
        ("cancelled", "Cancelada", "Cancelled", "已取消"))),
    **_grupo("etiqueta.alerta_severidad", (
        ("info", "Información", "Information", "信息"), ("warning", "Aviso", "Warning", "警告"),
        ("low", "Baja", "Low", "低"), ("medium", "Media", "Medium", "中"), ("high", "Alta", "High", "高"),
        ("critical", "Crítica", "Critical", "严重"))),
    **_grupo("etiqueta.alerta_tipo", (
        ("overload", "Sobrecarga", "Overload", "超负荷"),
        ("burnout_risk", "Riesgo de desgaste", "Burnout risk", "倦怠风险"),
        ("budget_exceeded", "Presupuesto casi agotado", "Budget nearly used up", "预算即将用尽"),
        ("budget_critical", "Presupuesto superado", "Budget exceeded", "预算超支"),
        ("deadline_risk", "Riesgo de plazo", "Deadline risk", "工期风险"),
        ("task_blocked", "Tarea bloqueada", "Blocked task", "任务受阻"),
        ("hours_deviation", "Desviación de horas", "Hours deviation", "工时偏差"),
        ("no_imputation", "Sin horas imputadas", "No time logged", "未记录工时"),
        ("automation", "Automatización", "Automation", "自动化"),
        ("budget_forecast_overrun", "Previsión por encima del presupuesto", "Forecast over budget", "预测超出预算"),
        ("project_risk", "Riesgo de proyecto", "Project risk", "项目风险"))),
    **_grupo("etiqueta.sla_incumplimiento", (
        ("response", "Respuesta", "Response", "响应"), ("resolution", "Resolución", "Resolution", "解决"))),
    **_grupo("etiqueta.epica_estado", (
        ("open", "Abierta", "Open", "打开"), ("in_progress", "En curso", "In progress", "进行中"),
        ("done", "Terminada", "Done", "已完成"), ("cancelled", "Cancelada", "Cancelled", "已取消"))),
    **_grupo("etiqueta.ci_estado", (
        ("operational", "Operativo", "Operational", "运行中"), ("degraded", "Degradado", "Degraded", "降级"),
        ("maintenance", "En mantenimiento", "Under maintenance", "维护中"), ("retired", "Retirado", "Retired", "已退役"))),
    **_grupo("etiqueta.ci_tipo", (
        ("application", "Aplicación", "Application", "应用"), ("server", "Servidor", "Server", "服务器"),
        ("database", "Base de datos", "Database", "数据库"), ("network", "Red", "Network", "网络"),
        ("service", "Servicio", "Service", "服务"), ("module", "Módulo", "Module", "模块"),
        ("integration", "Integración", "Integration", "集成"),
        ("virtual_machine", "Máquina virtual", "Virtual machine", "虚拟机"),
        ("container", "Contenedor", "Container", "容器"), ("cloud", "Nube", "Cloud", "云"),
        ("endpoint", "Puesto de trabajo", "Endpoint", "终端"), ("storage", "Almacenamiento", "Storage", "存储"),
        ("other", "Otro", "Other", "其他"))),
    **_grupo("etiqueta.entorno", (
        ("production", "Producción", "Production", "生产"), ("staging", "Preproducción", "Staging", "预生产"),
        ("development", "Desarrollo", "Development", "开发"), ("dev", "Desarrollo", "Development", "开发"),
        ("test", "Pruebas", "Test", "测试"), ("qa", "Control de calidad", "Quality assurance", "质量保证"))),
    **_grupo("etiqueta.parte_estado", (
        ("draft", "Borrador", "Draft", "草稿"), ("submitted", "Enviado", "Submitted", "已提交"),
        ("approved", "Aprobado", "Approved", "已批准"), ("rejected", "Rechazado", "Rejected", "已驳回"))),
    # Rótulos sueltos de las métricas de informes (`app/services/metrics/*`).
    **_grupo("etiqueta.metrica", (
        ("sin_asignar", "Sin asignar", "Unassigned", "未分配"),
        ("desconocido", "Desconocido", "Unknown", "未知"),
        ("contrato_desconocido", "Contrato desconocido", "Unknown contract", "未知合同"),
        ("sin_estado", "Sin estado", "No status", "无状态"),
        ("sin_prioridad", "Sin prioridad", "No priority", "无优先级"),
        ("sin_tipo", "Sin tipo", "No type", "无类型"),
        ("sin_severidad", "Sin severidad", "No severity", "无严重程度"),
        ("sin_sector", "Sin sector", "No industry", "无行业"),
        ("sin_propietario", "Sin responsable", "No owner", "无负责人"),
        ("sin_categoria", "Sin categoría", "No category", "无类别"),
        ("sin_entorno", "Sin entorno", "No environment", "无环境"),
        ("sin_departamento", "Sin departamento", "No department", "无部门"),
        ("a_tiempo", "A tiempo", "On time", "按时"),
        ("facturable", "Facturable", "Billable", "可计费"),
        ("interno", "Interno", "Internal", "内部"),
        ("con_retraso", "Con retraso", "Late", "延迟"),
        ("exitosa", "Correcta", "Succeeded", "成功"),
        ("fallida", "Fallida", "Failed", "失败"),
        ("promotores", "Promotores (9-10)", "Promoters (9-10)", "推荐者（9-10）"),
        ("pasivos", "Pasivos (7-8)", "Passives (7-8)", "中立者（7-8）"),
        ("detractores", "Detractores (0-6)", "Detractors (0-6)", "贬损者（0-6）"),
        ("ingreso_pipeline", "Ingreso del pipeline (ponderado)", "Pipeline revenue (weighted)", "管道收入（加权）"),
        ("ingreso_proyectos", "Ingreso de proyectos activos", "Revenue from active projects", "活跃项目收入"),
        ("ingreso_contratos", "Ingreso de contratos vigentes", "Revenue from current contracts", "有效合同收入"))),
    **_grupo("etiqueta.mes_corto", (
        ("1", "Ene", "Jan", "1月"), ("2", "Feb", "Feb", "2月"), ("3", "Mar", "Mar", "3月"), ("4", "Abr", "Apr", "4月"),
        ("5", "May", "May", "5月"), ("6", "Jun", "Jun", "6月"), ("7", "Jul", "Jul", "7月"), ("8", "Ago", "Aug", "8月"),
        ("9", "Sep", "Sep", "9月"), ("10", "Oct", "Oct", "10月"), ("11", "Nov", "Nov", "11月"),
        ("12", "Dic", "Dec", "12月"))),
    "etiqueta.mes_y_anio": {"es": "{mes} {anio}", "en": "{mes} {anio}", "zh": "{anio}年{mes}"},
    "etiqueta.metrica.sprint_n": {"es": "Sprint {n}", "en": "Sprint {n}", "zh": "冲刺 {n}"},
    "etiqueta.metrica.licencia_de": {"es": "{proveedor}/{licencia}", "en": "{proveedor}/{licencia}",
                                     "zh": "{proveedor}/{licencia}"},
    # Portal de clientes (los 8 idiomas del portal): estado de una campaña de UAT.
    **_grupo_portal("portal_etiqueta.uat_estado", (
        ("pending", "Pendiente", "Pending", "待处理", "En attente", "Ausstehend", "In attesa", "Pendente",
         "Oczekujące"),
        ("in_progress", "En curso", "In progress", "进行中", "En cours", "In Bearbeitung", "In corso", "Em curso",
         "W toku"),
        ("passed", "Aprobado", "Passed", "已通过", "Validé", "Bestanden", "Superato", "Aprovado", "Zaliczone"),
        ("failed", "Rechazado", "Failed", "未通过", "Échoué", "Nicht bestanden", "Non superato", "Reprovado",
         "Niezaliczone"),
        ("conditional", "Aprobado con reservas", "Passed with reservations", "有保留通过", "Validé avec réserves",
         "Mit Vorbehalt bestanden", "Superato con riserva", "Aprovado com reservas", "Zaliczone z zastrzeżeniami"),
    )),
}


class Rotulos(Mapping):
    """Tabla código → etiqueta del catálogo que se pinta al leerla (idioma de la petición).

    Sustituye a los diccionarios `{código: "Etiqueta en castellano"}`: se lee igual
    (`tabla.get(codigo, defecto)`, `tabla[codigo]`, `codigo in tabla`, recorrerla). Con
    `idioma`, en ese idioma (`tabla.en(idioma)`), para quien escribe a otra persona.
    """

    def __init__(self, prefijo: str, codigos: Iterable[str], idioma: Optional[str] = None):
        self.prefijo = prefijo
        self.codigos = tuple(codigos)
        self.idioma = idioma

    def en(self, idioma: Optional[str]) -> "Rotulos":
        return Rotulos(self.prefijo, self.codigos, idioma)

    def __getitem__(self, codigo):
        codigo = getattr(codigo, "value", codigo)
        if codigo not in self.codigos:
            raise KeyError(codigo)
        from app.services.textos_de_salida import rotulo
        return rotulo(self.prefijo, codigo, self.idioma)

    def __iter__(self):
        return iter(self.codigos)

    def __len__(self) -> int:
        return len(self.codigos)

    def __contains__(self, codigo) -> bool:
        return getattr(codigo, "value", codigo) in self.codigos


def etiqueta_de_metrica(clave: str, **params) -> str:
    """Rótulo suelto de una métrica (`etiqueta.metrica.<clave>`) en el idioma de la petición."""
    from app.services.textos_de_salida import texto
    return texto(f"etiqueta.metrica.{clave}", **params)


def etiqueta_de_mes(d) -> str:
    """«Ene 2024» / «Jan 2024» / «2024年1月»: el mes de una fecha en el idioma de la petición.

    01-12-2026 (cierre del 12d): había tres copias con las abreviaturas castellanas fijas
    (`analytics_service.month_label`, `metrics/costs.py`, `metrics/hours.py`)."""
    if not hasattr(d, "month"):
        return str(d)
    from app.services.textos_de_salida import texto
    return texto("etiqueta.mes_y_anio", mes=texto(f"etiqueta.mes_corto.{d.month}"), anio=d.year)


def etiqueta_de_codigo(prefijo: str, codigo, vacio: str = "sin_estado") -> str:
    """Rótulo de un código (`<prefijo>.<código>`); sin código, el rótulo suelto `vacio`.

    Un código que no está en el catálogo (dato que escribe la empresa) sale tal cual."""
    codigo = getattr(codigo, "value", codigo)
    if codigo in (None, ""):
        return etiqueta_de_metrica(vacio)
    from app.services.textos_de_salida import rotulo
    return rotulo(prefijo, codigo)
