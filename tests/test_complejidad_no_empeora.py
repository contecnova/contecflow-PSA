"""La complejidad de `app/` no puede empeorar.

Auditoría 2026-08 (hallazgo 18). El hallazgo decía «complejidad excesiva» y
llevaba abierto toda la auditoría por una razón que no era la falta de ganas:
**no había ninguna medida**. `ruff.toml` selecciona `E, F, W, S, B`, y `C901` no
está entre ellas, así que una función podía pasar de 10 a 20 sin que nada dijera
nada. Sin medida no hay «mejor» ni «peor», sólo opiniones.

Este fichero es el trinquete. La medida la hace `scripts/audit_complejidad.py`,
que **llama a ruff** en vez de reimplementar McCabe: la definición de
complejidad ya existe y tener dos sería peor que tener una.

## Corrección del 02-12-2026: la lista NO estaba vacía

Lo que sigue se escribió creyendo que la medida funcionaba. No era así: sin ruff instalado,
`scripts/audit_complejidad.py` devolvía `{}` y el vigilante pasaba en vacío. Al instalar ruff (01-12-2026)
aparecieron 283 funciones por encima de 10 (máximo 56). Ya no puede volver a pasar en vacío (el script falla
si falta ruff). Las 283 están en `CONOCIDAS` como deuda registrada y se refactorizan en la auditoría final.

## Historia (texto original)

`CONOCIDAS` está **vacía**: hoy no queda ni una función de `app/` por encima de
10. Se llegó ahí desde 94 / 253 / 17 (funciones / exceso / máximo), pasando por
74 / 173 / 16 cuando se escribió este fichero.

**Y ninguna se quitó partiéndola para bajar un número.** Casi todas eran una de
estas dos cosas:

* **Una tabla escrita como cascada de `if`.** Los bytes mágicos de un fichero,
  las palabras clave de un triaje, las once reglas de una retrospectiva, los
  nueve operadores de una expresión de flujo, los 19 pasos de un plan de
  pruebas, los 15 avisos de un plan de comunicación, los cinco tipos de
  aprobador, los pesos de un cálculo de riesgo de sesión. Escritas como tabla se
  leen enteras de un vistazo —que es lo que hace falta para revisarlas con quien
  las usa— y añadir una fila deja de ser añadir una rama.

* **El mismo bloque escrito dos o más veces.** El diccionario de respuesta de
  `run_query`, escrito **tres** veces. El respaldo a JSON de `resolve_comment`,
  dos. La aritmética de solapamiento de reservas, dos. El `try/except` de
  registro de `test_provider`, **cuatro**. DocuSign y Adobe, dos bloques
  idénticos de cuarenta líneas. La lista de permisos del portal, dos. Una tabla
  de impacto, dos. Una cadena de umbrales de carga, **tres veces en el mismo
  fichero**.

Y de paso salieron defectos que nadie estaba buscando:

* `useTaskComments` leía comentarios haciendo **POST** al endpoint de crearlos.
* El refinamiento con Claude de `estimate_task_hours` **nunca se ejecutó**:
  iteraba filas `(Task, horas)` como si fueran tareas.
* El chequeo SSRF de las automatizaciones distinguía sus propios errores
  **comparando el texto del mensaje**.
* `ml_predict_project_overrun_lgbm` tenía dos expresiones `... if x or True else`
  cuyo resultado se pisaba dos líneas después.
* Y el más incómodo: al partir `enforce_abac`, el guardián de cobertura ABAC se
  puso rojo sobre 65 rutas — porque **se satisfacía a sí mismo** escaneando el
  código de `enforce_abac` como si fuera otro control. Ver
  `tests/test_abac_coverage.py`.

## Las tres reglas

1. Una función que **no está** en la lista no puede superar 10. Con la lista
   vacía, eso es *todas*: el código nuevo nace por debajo del umbral.
2. Una función que **sí está** no puede subir de su valor registrado.
3. Si una **mejora** —baja o desaparece—, el test también falla, y pide que
   actualices la lista. Es a propósito: mantiene la foto honesta y convierte
   cada mejora en un cambio deliberado y visible en el diff.

Para regenerar la lista después de una mejora:

    python scripts/audit_complejidad.py --lista

"""
import pytest

from scripts.audit_complejidad import UMBRAL, medir


# 02-12-2026: deuda EXISTENTE (medida por primera vez de verdad: antes el vigilante pasaba en vacío
# porque ruff no estaba instalado). Ninguna es de la ronda 30-11/02-12. Decisión del usuario: se
# registran para que nada nuevo pase del umbral ni crezca lo registrado, y se refactorizan TODAS en la
# auditoría final (docs/auditoria/PENDIENTE.md §8, 3x): la lista debe acabar vacía.
CONOCIDAS: dict[tuple[str, str], int] = {
    ("app/api/v1/endpoints/ai_chat.py", "chat"): 13,
    ("app/api/v1/endpoints/documents.py", "serve_local_file"): 14,
    ("app/api/v1/endpoints/esign.py", "adobe_webhook"): 11,
    ("app/api/v1/endpoints/resource_forecast.py", "utilization_trend"): 12,
    ("app/api/v1/endpoints/ws.py", "ws_notifications"): 11,
    ("app/api/v1/routers/auth_core.py", "login"): 12,
    ("app/api/v1/routers/auth_mfa.py", "mfa_validate"): 15,
    ("app/core/deps.py", "_resolver_usuario"): 11,
    ("app/core/limite_de_cuerpo.py", "__call__"): 17,
    ("app/core/periodo.py", "periodo"): 15,
    ("app/db/formularios_congelados.py", "antes_de_guardar"): 11,
    # 06-12-2026: medida en HEAD (31a994b3) ya era 16; la foto del 02-12 decía 14 (se quedó vieja, no subió ahora).
    ("app/db/session.py", "_enforce_tenant_isolation"): 16,
    ("app/db/session.py", "_sellar_organizacion"): 14,
    ("app/db/session.py", "_vigilar_escrituras_entre_empresas"): 12,
    ("app/main.py", "_sincronizar_catalogo_bpm"): 12,
    ("app/services/ai_chat/agente_en_segundo_plano.py", "ejecutar_agente"): 12,
    ("app/services/ai_chat/tool_execution/software.py", "_search_software_inventory"): 12,
    ("app/services/ai_modules/voice.py", "process_voice_core"): 11,
    ("app/services/ai_provider_service/gestion.py", "update_provider"): 11,
    ("app/services/alm_asignaciones.py", "_comprobar_licencia"): 18,
    ("app/services/alm_asignaciones.py", "asignar"): 16,
    ("app/services/alm_asignaciones.py", "liberar"): 11,
    ("app/services/alm_ciclo_de_vida.py", "transicion"): 12,
    ("app/services/alm_conciliacion.py", "conciliar"): 18,
    ("app/services/alm_costes.py", "_lineas_de_activo"): 12,
    ("app/services/alm_costes.py", "_lineas_de_licencia"): 17,
    ("app/services/alm_renovaciones.py", "aplicar_al_vencer"): 12,
    ("app/services/alm_renovaciones.py", "decidir"): 12,
    ("app/services/alm_uso/conciliacion.py", "guardar_dispositivos"): 13,
    ("app/services/alm_uso/conexiones.py", "guardar"): 13,
    ("app/services/alm_uso/estado.py", "evaluar"): 11,
    ("app/services/alm_uso/no_controlado.py", "registrar_de_lectura"): 14,
    ("app/services/alm_uso/proveedores/microsoft.py", "_informes"): 11,
    ("app/services/alm_uso/proveedores/okta.py", "leer"): 17,
    ("app/services/analitica/catalogo/repositorio.py", "editar_columna"): 16,
    ("app/services/analitica/catalogo/semilla.py", "_sincronizar_entidades"): 12,
    ("app/services/analitica/informes.py", "guardar"): 11,
    ("app/services/analitica/informes.py", "validar_bloques"): 12,
    ("app/services/analitica/metricas/compilador.py", "compilar"): 42,
    ("app/services/analitica/metricas/gobierno.py", "_validar_campos"): 22,
    ("app/services/analitica/motor/enrutador.py", "decidir"): 13,
    ("app/services/analitica/pregunta/contexto.py", "texto_del_esquema"): 13,
    ("app/services/analitica/pregunta/flujo.py", "_ejecutar"): 12,
    ("app/services/analitica/pregunta/flujo.py", "eventos"): 25,
    ("app/services/analitica/pregunta/verificacion.py", "verificar"): 16,
    ("app/services/analitica/salida/exportar.py", "_xlsx_panel"): 12,
    ("app/services/analitica/salida/graficos.py", "encaja"): 16,
    ("app/services/analitica/salida/legible.py", "_presentar"): 21,
    ("app/services/analitica/sql/politica.py", "aplicar"): 36,
    ("app/services/approval_engine/_base.py", "aprobadores_del_paso"): 12,
    ("app/services/approval_engine/diagrama.py", "validar"): 26,
    ("app/services/approval_engine/fuentes.py", "aplicar"): 24,
    ("app/services/approval_engine/requests.py", "create_approval_request"): 18,
    ("app/services/auditorias/bandeja.py", "bandeja"): 21,
    ("app/services/auditorias/catalogo.py", "cargar"): 14,
    ("app/services/auditorias/ejecucion.py", "_aplicar"): 17,
    ("app/services/auditorias/ejecucion.py", "aplicar_lote"): 11,
    ("app/services/auditorias/escalado.py", "_aplicar_regla"): 16,
    ("app/services/auditorias/escalado.py", "candidatos"): 13,
    ("app/services/auditorias/escalado.py", "evaluar"): 12,
    ("app/services/auditorias/externos.py", "conceder"): 20,
    ("app/services/auditorias/hallazgos.py", "validar_analisis"): 17,
    ("app/services/auditorias/planificacion.py", "_aplicar_plan"): 34,
    ("app/services/auditorias/planificacion.py", "calendario"): 14,
    ("app/services/auditorias/planificacion.py", "generar_plan"): 14,
    ("app/services/auditorias/recurrencia.py", "normalizar"): 21,
    ("app/services/auditorias/rgpd.py", "suprimir"): 17,
    ("app/services/auditorias/sin_conexion.py", "aplicar"): 14,
    ("app/services/ausencias/bolsa.py", "recalcular"): 20,
    ("app/services/ausencias/catalogo.py", "_validar_tipo"): 31,
    ("app/services/ausencias/consultas.py", "bandeja"): 11,
    ("app/services/ausencias/cupos.py", "reservar"): 15,
    ("app/services/ausencias/cupos.py", "sembrar_politica"): 11,
    ("app/services/ausencias/documentos.py", "subir"): 13,
    ("app/services/ausencias/saldos.py", "saldo"): 13,
    ("app/services/ausencias/solicitudes.py", "construir"): 15,
    ("app/services/ausencias/turnos.py", "cobertura"): 11,
    ("app/services/ausencias/turnos.py", "efectivo"): 13,
    ("app/services/ausencias/turnos.py", "guardar_patron"): 12,
    ("app/services/ausencias/turnos.py", "guardar_turno"): 11,
    ("app/services/auth_service/saml.py", "validar_respuesta"): 22,
    ("app/services/auth_service/sso.py", "create_or_update_sso_user"): 14,
    ("app/services/baja_de_empresa_service.py", "purgar"): 18,
    ("app/services/bi_collaboration_service/rgpd.py", "suprimir"): 18,
    ("app/services/bi_etl_service.py", "configurar"): 12,
    ("app/services/billing_reports_service/facturas.py", "update_invoice_status"): 11,
    ("app/services/bookings_service/facturacion_recurrente.py", "generate_recurring_now_record"): 11,
    ("app/services/bpm/flujos/adaptadores.py", "leer"): 14,
    ("app/services/bpm/flujos/grafo.py", "_capas"): 13,
    ("app/services/bpm/flujos/grafo.py", "a_bpmn"): 25,
    ("app/services/bpm/flujos/registro.py", "sincronizar_origen"): 11,
    ("app/services/bpmn_engine.py", "_asignar"): 12,
    ("app/services/bpmn_engine.py", "_comprobar"): 37,
    ("app/services/bpmn_engine.py", "_tipar"): 17,
    ("app/services/bpmn_engine.py", "completar"): 14,
    ("app/services/bpmn_engine.py", "correlacionar"): 11,
    ("app/services/bpmn_engine.py", "entrar"): 16,
    ("app/services/bpmn_engine.py", "leer"): 32,
    ("app/services/bpmn_engine.py", "simular"): 28,
    ("app/services/bpmn_gobierno.py", "suprimir"): 12,
    ("app/services/budgets_service.py", "_preparar_linea"): 12,
    ("app/services/budgets_service.py", "_real_mensual"): 15,
    ("app/services/cab_service/gdpr.py", "_ejecutar_solicitud"): 19,
    ("app/services/certificaciones/auditorias.py", "_aplicar"): 16,
    ("app/services/certificaciones/catalogo.py", "_validar_plantilla"): 32,
    ("app/services/certificaciones/catalogo.py", "editar_marco"): 13,
    ("app/services/certificaciones/catalogo.py", "sembrar"): 22,
    ("app/services/certificaciones/catalogo.py", "validar"): 20,
    ("app/services/certificaciones/certificados.py", "guardar"): 19,
    ("app/services/certificaciones/externos.py", "guardar_auditor"): 15,
    ("app/services/certificaciones/externos.py", "guardar_entidad"): 16,
    ("app/services/certificaciones/generacion.py", "generar"): 11,
    ("app/services/certificaciones/generacion.py", "objetivos"): 14,
    ("app/services/certificaciones/programas.py", "_medida"): 22,
    ("app/services/certificaciones/proveedores.py", "guardar"): 14,
    ("app/services/certificaciones/trabajos.py", "revisar_vencimientos"): 12,
    ("app/services/client_portal_service/clientes.py", "create_client"): 14,
    ("app/services/client_portal_service/clientes.py", "update_client"): 14,
    ("app/services/client_portal_service/clientes.py", "update_my_profile"): 11,
    ("app/services/clientes_internos/unidades.py", "validar"): 22,
    ("app/services/cmdb/discovery.py", "_sondear_snmp"): 13,
    ("app/services/cmdb/models.py", "reconcile_cis"): 15,
    ("app/services/cmdb_software/ajustes.py", "guardar"): 16,
    ("app/services/cmdb_software/analisis.py", "donde_se_usa"): 11,
    ("app/services/cmdb_software/analisis.py", "grafo"): 29,
    ("app/services/cmdb_software/analisis.py", "impacto"): 15,
    ("app/services/cmdb_software/avisos.py", "desde_csv"): 12,
    ("app/services/cmdb_software/avisos.py", "desde_nvd"): 14,
    ("app/services/cmdb_software/avisos.py", "desde_osv"): 12,
    ("app/services/cmdb_software/avisos.py", "guardar_avisos"): 21,
    ("app/services/cmdb_software/avisos.py", "leer_fichero"): 11,
    ("app/services/cmdb_software/catalogo.py", "_aplicar_instancia"): 15,
    ("app/services/cmdb_software/catalogo.py", "_aplicar_producto"): 12,
    ("app/services/cmdb_software/catalogo.py", "buscar_o_crear_producto"): 13,
    ("app/services/cmdb_software/catalogo.py", "fusionar_productos"): 11,
    ("app/services/cmdb_software/configuracion.py", "evaluar_regla"): 12,
    ("app/services/cmdb_software/configuracion.py", "parsear_nginx"): 12,
    ("app/services/cmdb_software/correlacion.py", "reevaluar"): 14,
    ("app/services/cmdb_software/escaneos.py", "_ssh"): 12,
    ("app/services/cmdb_software/escaneos.py", "guardar"): 11,
    ("app/services/cmdb_software/escaneos.py", "recoger_api"): 12,
    ("app/services/cmdb_software/escaneos.py", "recoger_linux"): 12,
    ("app/services/cmdb_software/formatos.py", "_pom_info"): 11,
    ("app/services/cmdb_software/formatos.py", "cyclonedx_xml"): 18,
    ("app/services/cmdb_software/formatos.py", "leer"): 22,
    ("app/services/cmdb_software/formatos.py", "pom_xml"): 16,
    ("app/services/cmdb_software/formatos.py", "spdx_tag_value"): 14,
    ("app/services/cmdb_software/gestion.py", "listar"): 12,
    ("app/services/cmdb_software/gestion.py", "remediar"): 11,
    ("app/services/cmdb_software/importacion.py", "aplicar_componentes"): 11,
    ("app/services/cmdb_software/importacion.py", "aplicar_inventario"): 15,
    ("app/services/cmdb_software/importacion.py", "importar_csv"): 12,
    ("app/services/cmdb_software/riesgo/alertas.py", "revisar"): 13,
    ("app/services/cmdb_software/riesgo/calculo.py", "contexto"): 14,
    ("app/services/cmdb_software/riesgo/calculo.py", "plan"): 11,
    ("app/services/cmdb_software/riesgo/controles.py", "aplicar_eventos"): 11,
    ("app/services/cmdb_software/riesgo/informes.py", "_aplicar"): 15,
    ("app/services/cmdb_software/riesgo/metricas.py", "_validar_vista"): 12,
    ("app/services/cmdb_software/riesgo/metricas.py", "hallazgos"): 16,
    ("app/services/cmdb_software/riesgo/terceros.py", "aplicar"): 35,
    ("app/services/cmdb_software/riesgo/terceros.py", "leer_fichero"): 12,
    ("app/services/cmdb_software/versiones.py", "rango_de_texto"): 14,
    ("app/services/conocimiento/buscar.py", "buscar"): 11,
    ("app/services/conocimiento/extraer.py", "extraer"): 13,
    ("app/services/conocimiento/trocear.py", "trocear"): 12,
    ("app/services/costes_de_proyecto.py", "partidas_externas"): 11,
    ("app/services/cuaderno/acciones.py", "_uno"): 15,
    ("app/services/cuaderno/acciones.py", "buscar"): 12,
    ("app/services/cuaderno/compartir.py", "compartir"): 11,
    ("app/services/cuaderno/config.py", "validar"): 11,
    ("app/services/cuaderno/contenido.py", "_attrs"): 14,
    ("app/services/cuaderno/contenido.py", "_md_en_linea"): 13,
    ("app/services/cuaderno/contenido.py", "a_markdown"): 25,
    ("app/services/cuaderno/contenido.py", "a_pdf"): 34,
    ("app/services/cuaderno/contenido.py", "bloque"): 12,
    ("app/services/cuaderno/contenido.py", "en_linea"): 13,
    ("app/services/cuaderno/servicio.py", "mover_pagina"): 11,
    ("app/services/demanda/config.py", "guardar_tipo"): 15,
    ("app/services/demanda/definicion.py", "validar"): 56,
    ("app/services/demanda/expediente.py", "crear"): 12,
    ("app/services/demanda/motor.py", "decidir"): 26,
    ("app/services/demanda/serializacion.py", "detalle"): 16,
    ("app/services/documentos/carpetas.py", "actualizar"): 15,
    ("app/services/documentos/tipos.py", "_politicas"): 12,
    ("app/services/documentos/tipos.py", "_valor_de_campo"): 14,
    ("app/services/documents_service.py", "add_document_permission"): 11,
    ("app/services/documents_service.py", "query_documents"): 13,
    ("app/services/enterprise_service/sso.py", "validar_entrada_sso"): 35,
    ("app/services/enterprise_service/subcontratas.py", "update_sub_invoice"): 12,
    ("app/services/enterprise_service/subcontratas.py", "update_worker"): 11,
    ("app/services/entrada_service.py", "decidir"): 12,
    ("app/services/entrega_de_webhooks.py", "entregar_webhook"): 12,
    ("app/services/explicar_acceso.py", "explicar"): 25,
    ("app/services/externos/asignaciones.py", "crear"): 11,
    ("app/services/flujos_comunes/condiciones.py", "comparar_libre"): 30,
    ("app/services/flujos_comunes/condiciones.py", "desde_aprobacion"): 13,
    ("app/services/flujos_comunes/ejecuciones.py", "ejecuciones"): 12,
    ("app/services/flujos_comunes/en_bpmn.py", "_vista"): 16,
    ("app/services/flujos_comunes/reloj.py", "vencimientos"): 11,
    ("app/services/flujos_comunes/traduccion.py", "traducir_disenador"): 20,
    ("app/services/formularios/biblioteca.py", "validar"): 13,
    ("app/services/formularios/esquema.py", "_pregunta"): 13,
    ("app/services/formularios/esquema.py", "_referencias"): 13,
    ("app/services/formularios/esquema.py", "_textos"): 11,
    ("app/services/formularios/esquema.py", "guardar"): 16,
    ("app/services/formularios/esquema.py", "validar"): 40,
    ("app/services/formularios/evaluar.py", "_calificar"): 40,
    ("app/services/formularios/evaluar.py", "cumple"): 33,
    ("app/services/formularios/evaluar.py", "evaluar"): 34,
    ("app/services/formularios/evaluar.py", "igual"): 13,
    ("app/services/formularios/traduccion.py", "traducir"): 11,
    ("app/services/horario/efectivo.py", "horarios"): 14,
    ("app/services/horario/jornadas.py", "guardar_jornada"): 11,
    ("app/services/horas_extra/config.py", "_validar_presupuesto"): 11,
    ("app/services/horas_extra/config.py", "guardar"): 12,
    ("app/services/horas_extra/consultas.py", "resumen"): 20,
    ("app/services/horas_extra/solicitudes.py", "construir"): 19,
    ("app/services/integration_credentials_service.py", "set_credential"): 14,
    ("app/services/jira_service.py", "sync_jira_issues"): 16,
    ("app/services/lecciones.py", "borrador"): 11,
    ("app/services/lecciones.py", "pendientes"): 15,
    ("app/services/lecciones.py", "recomendar"): 11,
    ("app/services/margen_de_proyectos.py", "cifras_por_tramo"): 23,
    ("app/services/mcp_herramientas.py", "validar"): 20,
    ("app/services/mcp_service.py", "despachar"): 12,
    ("app/services/perf_reminder_service.py", "send_pending_review_reminders"): 11,
    ("app/services/pir/plantillas.py", "guardar_config"): 12,
    ("app/services/pir/plantillas.py", "guardar_plantilla"): 14,
    ("app/services/pir/servicio.py", "crear"): 12,
    ("app/services/pir/servicio.py", "guardar"): 28,
    ("app/services/planificador/cpm.py", "calcular"): 15,
    ("app/services/planificador/nivelacion.py", "_calcular"): 29,
    ("app/services/planificador/sin_fecha.py", "proponer"): 19,
    ("app/services/plantillas_de_proyecto.py", "crear"): 11,
    ("app/services/politicas/condiciones.py", "comparar"): 26,
    ("app/services/politicas/condiciones.py", "validar_arbol"): 17,
    ("app/services/politicas/motor.py", "evaluar_con"): 12,
    ("app/services/politicas/resultados.py", "_validar_propio"): 13,
    ("app/services/politicas/resultados.py", "combinar"): 22,
    ("app/services/politicas/resultados.py", "validar"): 21,
    ("app/services/politicas/servicio.py", "validar"): 17,
    ("app/services/presupuestos_preparar.py", "calcular"): 17,
    ("app/services/presupuestos_preparar.py", "copiar_de_otro"): 13,
    ("app/services/presupuestos_seguir.py", "detalle_del_real"): 11,
    ("app/services/proveedores/facturacion.py", "_lineas_de"): 11,
    ("app/services/proveedores/ficha.py", "clasificar"): 12,
    ("app/services/reuniones/analisis.py", "analizar"): 13,
    ("app/services/reuniones/config.py", "guardar"): 20,
    ("app/services/reuniones/rgpd.py", "suprimir"): 12,
    ("app/services/reuniones/servicio.py", "consentir"): 12,
    ("app/services/reuniones/trabajos.py", "retencion"): 12,
    ("app/services/reuniones/trabajos.py", "sondeo"): 13,
    ("app/services/revenue_service.py", "recognize_on_milestone"): 11,
    ("app/services/seguridad_de_cuentas/politica.py", "validar"): 15,
    ("app/services/service_desk/cambios_estandar_service.py", "motivo_de_no_estandar"): 14,
    ("app/services/service_desk/canal_slack.py", "procesar_evento"): 14,
    ("app/services/service_desk/change_impact_service/textos.py", "_traducir_con_ia"): 16,
    ("app/services/service_desk/ciclos_de_vida.py", "guardar"): 12,
    ("app/services/service_desk/customer_context_service.py", "contexto_del_ticket"): 11,
    ("app/services/service_desk/escalation_service.py", "_should_fire_rule"): 11,
    ("app/services/service_desk/escalation_service.py", "validate_escalation_rule"): 11,
    ("app/services/service_desk/inbound_mail.py", "autenticacion_del_remitente"): 11,
    ("app/services/service_desk/kb_calidad.py", "_contradicciones"): 12,
    ("app/services/service_desk/ticket_event_processor.py", "destinatarios"): 33,
    ("app/services/service_desk/ticket_update_service.py", "apply_ticket_update"): 14,
    ("app/services/service_desk/workflow_triggers.py", "lanzar_flujos_del_evento"): 14,
    ("app/services/settings_service/generales.py", "ajustes_generales_para"): 11,
    ("app/services/settings_service/runtime.py", "set_runtime_value"): 12,
    ("app/services/settings_service/valores_de_negocio.py", "validar"): 12,
    ("app/services/supresion_service.py", "suprimir_persona"): 23,
    ("app/services/tasks/bulk.py", "bulk_update_tasks"): 12,
    ("app/services/tasks/scheduling.py", "cascade_reschedule"): 16,
    ("app/services/ticket_a_pr/config.py", "validar"): 31,
    ("app/services/ticket_a_pr/diff.py", "comprobar"): 11,
    ("app/services/ticket_a_pr/diff.py", "leer_tar"): 11,
    ("app/services/ticket_a_pr/servicio.py", "ejecutar_build"): 12,
    ("app/services/traduccion/mensajes.py", "traducir_mensajes"): 15,
    ("app/services/traduccion/servicio.py", "_traducir_pendientes"): 17,
    ("app/services/user_service.py", "create_user_record"): 12,
    ("app/services/user_service.py", "update_preferences_record"): 17,
    ("app/services/webhooks_entrantes/recepciones.py", "anotar"): 12,
}



@pytest.fixture(scope="module")
def medicion():
    return medir()


def test_ninguna_funcion_nueva_por_encima_del_umbral(medicion):
    """La regla que de verdad importa: lo nuevo nace por debajo de 10."""
    nuevas = {k: v for k, v in medicion.items() if k not in CONOCIDAS}
    assert not nuevas, (
        "funciones por encima de "
        f"{UMBRAL} que no estaban registradas:\n"
        + "\n".join(f"  {v:3}  {f}  {n}" for (f, n), v in sorted(nuevas.items()))
        + "\n\nNo la añadas a CONOCIDAS para que pase: pártela, o saca lo que "
          "esconde. La lista es la deuda que ya había, no un buzón."
    )


def test_ninguna_conocida_ha_empeorado(medicion):
    peores = {
        k: (CONOCIDAS[k], medicion[k])
        for k in CONOCIDAS
        if k in medicion and medicion[k] > CONOCIDAS[k]
    }
    assert not peores, (
        "funciones registradas que han crecido:\n"
        + "\n".join(f"  {f}  {n}: {antes} -> {ahora}"
                     for (f, n), (antes, ahora) in sorted(peores.items()))
    )


def test_la_foto_sigue_siendo_la_de_la_lista(medicion):
    """Si algo ha mejorado, hay que bajar el registro. A mano y a la vista.

    Falla ante una mejora **a propósito**. Un trinquete que sólo mira hacia
    arriba deja la foto envejecer: al cabo de unos meses la lista dice 16 donde
    el código dice 11, y entonces alguien puede subir de 11 a 16 sin que salte
    nada. Mantenerla exacta cuesta un comando y evita eso.
    """
    mejoradas = {
        k: (CONOCIDAS[k], medicion.get(k))
        for k in CONOCIDAS
        if k not in medicion or medicion[k] < CONOCIDAS[k]
    }
    assert not mejoradas, (
        "la complejidad ha bajado — enhorabuena, y actualiza la lista con "
        "`python scripts/audit_complejidad.py --lista`:\n"
        + "\n".join(f"  {f}  {n}: {antes} -> {ahora or 'por debajo del umbral'}"
                     for (f, n), (antes, ahora) in sorted(mejoradas.items()))
    )


def test_los_totales_registrados_cuadran(medicion):
    """Que los números de la cabecera no se queden viejos."""
    assert len(medicion) == len(CONOCIDAS)
    assert sum(v - UMBRAL for v in medicion.values()) == EXCESO_REGISTRADO
    # `max()` de un diccionario vacío levanta, y con la lista en cero el
    # máximo registrado es cero.
    assert max(medicion.values(), default=0) == MAXIMO_REGISTRADO


EXCESO_REGISTRADO = 1632  # 02-12-2026: deuda existente medida (1634); 06-12-2026: 1632; debe bajar a 0
MAXIMO_REGISTRADO = 56
