# Propuesta: auditorías de todo tipo (módulo `auditorias`)

**Estado:** propuesta redactada el 30-11-2026; **decisiones D1–D14 tomadas el 30-11-2026** (§7). **F0 hecha el
30-11-2026** (datos, migración `225_auditorias` desde Certificaciones con los mismos ids, semillas, capacidades,
GRC y BPM base; sin probar, tests escritos). **F1 hecha el 30-11-2026** (motor de formularios: constructor en
`/auditorias/formularios`, validación, evaluación con paridad Python/TS, versiones, biblioteca, bancos, «generar desde
norma», traducción; sin migración; sin probar, tests escritos): manual técnico en [docs/AUDITORIAS.md](../AUDITORIAS.md)
§10. **F2 hecha el 30-11-2026** (ejecución web, puntuación y semáforo, hallazgos → acciones, informe PDF, bandeja
única, API `/api/v1/auditorias`, menú «Auditorías» y SoD del módulo; sin migración; sin probar, tests escritos):
[docs/AUDITORIAS.md](../AUDITORIAS.md) §11. **F3 hecha el 30-11-2026** (planificación recurrente con programas y planes RRULE, asignación con rotación e independencia, generación por el planificador común, calendario y cumplimiento; LPA con banco por ejecución y cobertura por capa; escalado por reglas con avisos comunes y BPM; migración `231_auditorias_f3`; sin probar, tests escritos): [docs/AUDITORIAS.md](../AUDITORIAS.md) §12; D9 medido en §12.5 (reglas propias). **F4 hecha el 30-11-2026** (móvil sin conexión sobre la PWA, D7: descarga con la definición congelada y el ámbito mínimo, ejecutor móvil con la evaluación común, cola local cifrada por persona y empresa, sincronización por las rutas de F2 con registro de captura y sincronización, conflictos guardados como copia en el servidor, caducidad por empresa y borrado al salir; migración `234_auditorias_f4`; sin probar, tests escritos): [docs/AUDITORIAS.md](../AUDITORIAS.md) §13; §4.6 aplicado con dos cambios medidos: si otro auditor la tomó, la copia se guarda en el servidor (no solo en el dispositivo) para que no se pierda al caducar o salir, y la anotación de fotos queda para más adelante. **F5 hecha el 30-11-2026** (externos que ejecutan: auditor externo por enlace con alcance mínimo, código por correo opcional, intentos limitados y registro; autoevaluaciones de proveedores y clientes en sus portales con la misma ejecución; D-19: la autoevaluación del proveedor alimenta su evaluación de riesgo de Proveedores; BPM `external_audit` y `supplier_audit`; migración `236_auditorias_f5`; sin probar, tests escritos): [docs/AUDITORIAS.md](../AUDITORIAS.md) §14; D6, D13 y D14 aplicados (ver §14.2–§14.4). **F6 hecha el 30-11-2026** (analítica sobre el motor analítico propio: 6 vistas `ana_v_*` y 14 métricas de auditorías con las mismas funciones que la pantalla, panel con teselas del catálogo y Nexus; los 14 alias de Certificaciones, obsoletos y sin uso en pantalla —D2—; auditorías como evidencia automática de controles —programa de auditoría interna, acciones correctivas a tiempo, LPA al día—; SoD «quien propone el programa no lo aprueba», calendario por semana y reprogramar arrastrando, imágenes del estándar fuera y enlace por plan; migración `239_auditorias_f6`, solo vistas; sin probar, tests escritos): [docs/AUDITORIAS.md](../AUDITORIAS.md) §15. **F7 hecha el 30-11-2026 (estado final: propuesta COMPLETADA)** (los otros cinco formularios —desempeño, PIR, actas de ALM, formularios públicos y campos dinámicos del Service Desk; medido: las pistas de enrutado del SD no son un formulario y se quedan con el mismo dialecto— en el motor común con sus datos, mismos ids y comprobación fila a fila; ejecutor y constructor comunes; `aplica_si` de Certificaciones al lenguaje común; IA opcional por empresa y siempre propuesta con el Hub de IA y la clasificación; migraciones `241_formularios_comunes` y `242_formularios_comunes_datos`; sin probar, tests escritos): [docs/AUDITORIAS.md](../AUDITORIAS.md) §16. D3 y D11 aplicadas.
**Pedido del usuario:** en la parte de auditoría se tienen que poder hacer **todo tipo de auditorías**; lo que hay
gusta mucho y se conserva; hay que poder **hacer formularios** y **sacar auditorías** de ellos. Referencia funcional:
la solución de auditorías de un fabricante de software lean para planta (mlean, enlaces en §1.4). Se usa solo como
referencia de funciones: no se copian textos, nombres ni marca.
**Criterios de siempre:** sin duplicados (lo que ya hay se reutiliza o se unifica), sin hardcodear (tipos, escalas,
niveles y plantillas son datos por empresa), multitenant (`organization_id` NOT NULL más RLS), medido, documentado,
BPM y GRC (auditoría encadenada, retención, RGPD, privilegios, SoD), i18n es/en/zh (portal con sus 8 idiomas), diseño
con el kit.

---

## Resumen

- **La referencia** vende «todas las auditorías en un solo sitio»: auditorías de cualquier tipo (calidad, seguridad
  y salud, medio ambiente, 5S, Gemba, LPA, trabajo estándar, habilidades/ILUO) con criterios que llevan la imagen de
  cómo debe estar el puesto, fotos y vídeo de la anomalía, OK/NOK por pregunta, gráficos de evolución, **no
  conformidad → acción, riesgo o idea de mejora** con seguimiento, app móvil (iOS/iPad/Mac) en 24 idiomas e IA que
  rellena en parte la auditoría (siempre con aprobación final de una persona) y traduce los hallazgos.
- **contecflow ya tiene la mitad dura**: auditorías, hallazgos y CAPA con segregación de funciones en
  Certificaciones (3 tablas, 14 rutas, una pantalla), auditor externo con acceso temporal y registro, evidencias
  sobre Documentos, catálogo de 11 normas y 207 controles comunes, tareas, BPM (`cert_audit_capa`), motor analítico
  con métricas certificadas, cadena de auditoría, retención y RGPD, PWA con colas sin conexión (imputaciones y
  cuaderno). **Le falta la mitad de campo**: no hay constructor de formularios/checklists con puntuación, ni
  planificación recurrente con rotación, ni LPA por niveles, ni ejecución en móvil sin conexión con fotos y firma.
  Y hay **seis formularios distintos** que hacen lo mismo cada uno a su manera (§2.3).
- **Propuesta:** un módulo `auditorias` transversal con un **motor de formularios único** (constructor, versiones,
  lógica condicional, ponderación, evidencias) del que salen las auditorías; Certificaciones pasa a ser **un tipo**
  de auditoría (sus tablas de auditoría/hallazgo/acción se generalizan y migran sin perder nada); planificación con
  calendario, recurrencia, LPA por capas y rotación; ejecución en móvil sin conexión sobre la PWA; hallazgos → no
  conformidades → acciones (contención, correctiva, preventiva, 5 porqués, 8D) que nacen como tareas; escalado por
  reglas y BPM; paneles en el motor analítico. Plan en 8 fases (F0–F7) para 1–3 agentes, ≈ 6–8 rondas de trabajo.
- **Decisiones:** las 14 tomadas el 30-11-2026 (§7).

---

## 1. Qué hace la referencia (resumen funcional)

Fuentes leídas el 30-11-2026: página de la solución de auditorías, página de soluciones, Shop Floor Management,
Estandarización, artículo de checklist 5S del blog, ficha de la app «Master Audit» en la App Store y resultados de
búsqueda sobre sus apps (LPA, QAudits, ILUO, Standard Work Audit) y casos de cliente. **La web pública describe poco**
(es de marketing); lo que no aparece en ninguna fuente se marca como «no documentado» y se completa en §1.3 con la
práctica habitual del sector (LPA, ISO 19011), marcada como tal.

### 1.1 Documentado por la referencia

| Área | Qué hace |
|---|---|
| Alcance | Todas las auditorías de una planta (y de varias plantas) en un solo sistema colaborativo; estandarizar auditorías entre áreas y plantas. |
| Tipos | Gemba walks, seguridad y salud, calidad, medio ambiente, 5S, LPA (auditoría de procesos por capas), auditoría de trabajo estándar, auditoría de habilidades (ILUO), auditorías multidepartamento. Una app por tipo además de la general. |
| Formularios | Criterios con descripción e **imagen del estándar** (cómo tiene que estar) para guiar al auditor; respuesta OK/NOK por pregunta; mismo checklist para todas las áreas (comparables). |
| Evidencias | Fotos y vídeo de la anomalía desde el móvil. |
| Resultados | Estado de las auditorías, puntos de fallo principales y acciones pendientes en tiempo real; gráfico de evolución de resultados en el tiempo (un cliente pasó del 67 % al 82 % de nota global en seis años). |
| No conformidades | Cada NC se convierte en **acción**, **riesgo** o **idea de mejora**, con enlace semiautomático detección → acción. |
| Acciones | Asignadas y seguidas hasta el cierre; filtros por responsable, fecha y sección; acciones atrasadas resaltadas en el tablero; tareas no terminadas que se arrastran solas hasta hacerse. |
| Ciclo | PDCA (la auditoría periódica es el «sostener» del 5S). |
| Gemba | Recorridos por planta digitalizados: desviaciones con evidencia, lo que hay que comprobar estandarizado, hallazgos enlazados a acciones y alertas. |
| Integración interna | El módulo de auditoría toma datos de los otros módulos (no se teclea dos veces); resultados de auditorías de trabajo estándar alimentan formación y matriz de habilidades. |
| Tablero | Tablero de planta que junta KPI, acciones y problemas críticos (reuniones diarias por niveles). |
| Móvil | Apps iPhone/iPad/Mac, 24 idiomas. |
| IA | Autocompleta en parte la auditoría (aprobación final obligatoria de una persona) y traduce hallazgos a más de 20 idiomas. |

### 1.2 No documentado públicamente por la referencia

Constructor de formularios (tipos de pregunta, lógica), puntuación y ponderación, planificación/recurrencia/rotación,
LPA por niveles (cómo se asignan), funcionamiento sin conexión, firma, geolocalización, escalado explícito,
formatos de informe e integraciones externas.

### 1.3 Práctica del sector que completa lo anterior (no es de la referencia)

- **LPA:** el mismo proceso lo auditan varios niveles (jefe de equipo a diario, supervisor semanal, jefe de planta
  mensual, dirección trimestral); preguntas cortas, objetivas y basadas en el riesgo del proceso; banco de preguntas
  con **orden y selección aleatorios** para que no se respondan de memoria; corrección inmediata en el sitio de lo
  que se pueda; indicador de cumplimiento del plan por nivel.
- **ISO 19011:** programa anual de auditorías basado en riesgo, competencia e **imparcialidad del auditor** (no audita
  su propia área), plan, ejecución, informe, seguimiento.
- **Apps de inspección del mercado:** sin conexión, programación y recordatorios de auditorías recurrentes
  multinivel, foto con anotación, firma en pantalla, ubicación, puntuación con semáforo, informe PDF al terminar.

### 1.4 Enlaces

- https://www.mlean.com/es/soluciones/auditorias/
- https://www.mlean.com/es/soluciones/shop-floor-management/
- https://www.mlean.com/es/soluciones/estandarizacion/
- https://www.mlean.com/blog/5s-audit-checklist/
- https://apps.apple.com/us/app/id1671559706 (ficha de la app de auditorías)
- Práctica LPA: https://goaudits.com/blog/layered-process-audits , https://lumiformapp.com/es/checklists-recursos/auditoria-por-capas

---

## 2. Qué tiene contecflow (medido el 30-11-2026)

### 2.1 Auditorías, hallazgos y CAPA (Certificaciones)

| Pieza | Medida |
|---|---|
| Servicio `app/services/certificaciones/auditorias.py` | 346 líneas. Tipos fijos en código: `interna, certificacion_f1, certificacion_f2, seguimiento, renovacion, cliente, regulatoria`; estados `planificada → en_curso → informe → cerrada`; conclusión `favorable / con_condiciones / desfavorable`; plan, agenda y muestras (JSON); entidad certificadora y auditor. |
| Hallazgos | `nc_mayor, nc_menor, observacion, oportunidad`; `abierto → en_correccion → corregido → cerrado`; no se cierra la auditoría como favorable con NC mayor abierta (409). |
| Acciones (CAPA) | Análisis de causa (texto libre), plan, responsable, plazo; nace como **tarea** del proyecto del programa (o del proyecto de CAPA de la configuración), prioridad alta si NC mayor; `abierta → en_curso → hecha → verificada / no_eficaz`; aviso `capa_asignada`. |
| SoD | Quien corrige un hallazgo (o hace alguna de sus acciones) no lo cierra; quien hace una acción no verifica su eficacia (`exigir_segregacion`, 403 con código). |
| Tablas | `cert_auditorias`, `cert_hallazgos`, `cert_acciones` (de 21 tablas `cert_*` del módulo). |
| API | 14 rutas de auditorías/hallazgos/acciones de las 76 de `endpoints/certificaciones.py` (783 líneas). |
| Pantalla | `frontend/src/components/certificaciones/AuditoriasCert.tsx` (232 líneas), dentro de `CertificacionesPage`. |
| Auditor externo | `cert_auditores`, `cert_accesos` (token con huella, desde/hasta, revocable, usos) y `cert_accesos_registro` (qué consultó, IP); `externos.py` 245 líneas; pantalla `ExternosCert.tsx` y vista sin sesión `AuditorPublicoPage.tsx` (`/auditor/:token`, solo lectura, paquete firmado). |
| Evidencias | `evidencias.py` 161 líneas: sobre **Documentos** (versiones, permisos, retención, bloqueo legal, aprobación), caducidad, origen manual/plantilla/tarea/sistema/grc. |
| Catálogo | `app/data/certificaciones/`: 11 marcos, 207 controles comunes, 7 plantillas de programa (TISAX, ISO 27001, NIS2, SOX, J-SOX, IEC 62443, integrado), textos i18n. |
| Traducción | `certificaciones/traduccion.py` (143 líneas). |
| RGPD | `certificaciones/rgpd.py`: copia y supresión (seudonimización) de auditores externos; se conserva qué auditó; respeta bloqueo legal. |
| Capacidades | `certificaciones.ver / gestionar / auditar / administrar` (de 223 en `app/core/capacidades.py`). |
| BPM | Procesos lineales `cert_program` (9 pasos) y `cert_audit_capa` (8 pasos). |
| Proveedores | `cert_proveedores` (evaluación de proveedores para la norma). |

### 2.2 Resto de piezas relacionadas

| Área | Qué hay | Medida |
|---|---|---|
| GRC | Matriz de permisos, reglas y violaciones SoD, informe de cumplimiento medido, explicador de accesos, registro GRC. **No hay programa de auditoría interna** (planificar/ejecutar auditorías): «auditoría» en GRC es el registro de eventos. | `endpoints/grc.py` 14 rutas; tablas `grc_role_permissions, grc_sod_rules, grc_sod_violations, grc_audit_log`; pantallas `Grc*.tsx` (6); BPM `grc_audit`. |
| Formularios públicos | Formulario de alta de ticket o tarea con token público; campos en JSON (`fields_config`), envíos con IP. Sin puntuación ni lógica. | `endpoints/public_forms.py` 8 rutas; `public_forms`, `public_form_submissions`; `PublicFormsPage.tsx`, `IntakeFormPage.tsx`. |
| Formularios dinámicos | Reglas de visibilidad (`visible_when`) y de asignación (`when → set`) para el formulario de tickets del Service Desk, con historial. | `service_desk/dynamic_forms_service.py` 468 líneas; `sd_dynamic_form_rules(_history)`. |
| Campos personalizados | Por proyecto: `text, number, date, select, url, user, boolean`, obligatorio. | `endpoints/custom_fields.py` 19 rutas; `project_custom_fields(_values)`, `custom_fields(_values)`. |
| Encuestas | Encuesta de satisfacción de cliente con puntuaciones fijas por columna; NPS. | `client_surveys`, `client_nps`; `endpoints/nps.py` 8 rutas. |
| Evaluaciones de desempeño | **Constructor de preguntas** por ciclo: `rating_5, rating_10, scale_likert, yes_no, text_short, text_long`, orden, obligatoria, escala. | `review_questions` y 5 tablas más (`performance.py`). |
| PIR | Revisiones post-implantación con plantillas, criterios `[{clave, texto, resultado, comentario}]`, acciones. | `endpoints/pir.py` 25 rutas; `pir_revisiones, pir_acciones, pir_plantillas, pir_configuracion`; `PirPage.tsx`. |
| Lecciones aprendidas | Origen proyecto/ticket/problema/incidente…, estados, acciones, usos. | `endpoints/lecciones.py` 17 rutas; `lecciones, leccion_usos, leccion_acciones`. |
| ALM (activos) | **Acta de entrega/devolución con checklist** `[{item, ok, note}]`, estado del activo, PDF y firma (sobre e-firma); adjuntos tipo **foto**. Es la única «inspección» de campo que existe. | `alm_actas`, `alm_adjuntos`; `endpoints/alm.py` 69 rutas. |
| CMDB | Elementos de configuración, relaciones, riesgo; sin inspecciones. | `endpoints/cmdb.py` 28 rutas, `cmdb_riesgo.py`. |
| Proveedores | Evaluación de riesgo con criterios JSON 1–5, nota, nivel y próxima revisión; diligencia debida; portal del proveedor (subir informes y evidencias con adjuntos). | `endpoints/proveedores.py` 65 rutas, `proveedores_portal.py` 10 rutas; `supplier_risk_assessments` y 9 tablas `supplier_*`; `vendor_scores`. |
| Aprobaciones | Flujos, pasos, grupos, solicitudes y decisiones; diseñador gráfico. | `endpoints/approvals.py` 36 rutas + `approval_builder.py` 2; 6 tablas `approval_*`. |
| BPM | Procesos versionados e instancias con pasos; catálogo con 61 procesos de estructura y lineales. | `bpmn_processes.py` 15 rutas, `bpmn_instances.py` 13; 4 tablas `bpmn_*`. |
| Tareas | Tareas y tareas recurrentes (frecuencia tipo rrule). | `endpoints/tasks.py` 18 rutas; `recurring_tasks`. |
| Motor analítico | Capa semántica por empresa, métricas certificadas (BPM `metric_certification`, SoD), recibos firmados, paneles, informes. | `endpoints/analitica.py` 38 rutas, `analitica_informes.py` 7; `app/services/analitica/` (catálogo con semilla y vistas `ana_v_*`). |
| Firma electrónica | Sobres y firmantes con proveedores externos (DocuSign, Adobe) o marcado manual. **No hay firma manuscrita en pantalla.** | `endpoints/esign.py` 18 rutas; `esign_envelopes, esign_signers`; `ESignPage.tsx`. |
| Adjuntos | Documentos con versiones, permisos, retención y bloqueo legal (gestor documental F1/F2 en curso). | `documents.py` 22 rutas, `documentos_gestor.py`. |
| PWA y sin conexión | `manifest.json` y `sw.js` (74 líneas, caché `contecflow-pwa-v26`, app shell); cola IndexedDB de imputaciones por persona (`services/offlineQueue.ts`, 185 líneas); cuaderno sin conexión con Dexie por empresa y persona, `base_version` y copia en conflicto (`cuaderno/colaOffline.ts`, 162 líneas); `OfflineIndicator`, `useOnlineStatus`, `useOfflineSync`. **No hay captura de cámara ni geolocalización** en ningún sitio (solo micrófono). | |
| Cadena de auditoría | `app/db/cadena_auditoria.py`, `app/db/auditoria_inmutable.py`; envío a SIEM. | |
| Retención | `app/services/retencion.py` (tipos, políticas, bloqueo legal). | |
| i18n | Operadores es/en/zh; portal con 8 idiomas (`portalTranslations.ts`). | |
| Totales | 158 ficheros de endpoints; `RUTAS_ESPERADAS` = 1495; cabeza de Alembic `224_indice_de_conocimiento`. | |

### 2.3 Solapes que hay que resolver (seis formularios distintos)

| Formulario | Preguntas | Puntuación | Lógica | Evidencias |
|---|---|---|---|---|
| Formularios públicos | JSON libre | no | no | no |
| Reglas dinámicas SD | campos del ticket | no | sí (`visible_when`) | no |
| Preguntas de desempeño | tabla, 6 tipos | escala | no | no |
| Criterios PIR | JSON | resultado | no | no |
| Checklist de acta ALM | JSON `{item, ok, note}` | no | no | foto, firma |
| Riesgo de proveedor | JSON 1–5 | nota y nivel | no | no |

Ninguno sirve tal cual para auditar; los seis juntos tienen todas las piezas. La propuesta crea **un motor de
formularios** y, en una fase final y opcional (F7), pasa a él los otros cinco.

### 2.4 Lo que gusta y se conserva

Segregación de funciones (corrige ≠ cierra, ejecuta ≠ verifica), CAPA que nace como tarea, no cerrar favorable con
NC mayor abierta, auditor externo con token temporal y registro de lo que consulta, evidencias sobre Documentos con
caducidad, paquete firmado, RGPD de auditores externos. Todo esto pasa al módulo nuevo **sin cambiar de
comportamiento** y Certificaciones lo sigue usando.

---

## 3. Huecos frente a la referencia y a la práctica del sector

| Función | contecflow hoy | Hueco |
|---|---|---|
| Tipos de auditoría | 7 fijos, solo de certificación | Tipos configurables por empresa (proceso, producto, sistema, 5S, SST, medio ambiente, calidad, proveedor, cliente, LPA, Gemba, inspección, autoevaluación…) |
| Formularios/checklists | no | Constructor con tipos de pregunta, ponderación, obligatorias, críticas, evidencias, lógica, versiones, imagen del estándar |
| Biblioteca de plantillas | plantillas de programa (proyecto), no de checklist | Biblioteca con semillas (5S, LPA, ISO 9001/14001/45001, Gemba, proveedor) y generadas desde el catálogo de controles |
| Planificación | fecha en la auditoría | Programa anual, calendario, recurrencia, ventana, rotación de auditores, LPA por niveles, avisos, vencidas |
| Ejecución en campo | formulario web de oficina | Móvil, sin conexión, foto (con anotación), vídeo corto, firma en pantalla, ubicación opcional, QR del sitio |
| Puntuación | conclusión manual | Nota ponderada, semáforo por umbrales, pregunta crítica que suspende, N/A que no penaliza |
| NC → acción | sí (CAPA) | Además: corrección en el sitio, contención, 5 porqués, 8D, Ishikawa; NC → riesgo o → idea de mejora |
| Escalado | no | Reglas: NC crítica, acción vencida, auditoría no hecha, nota baja → aviso a nivel superior / BPM |
| Informes/paneles | panel de Certificaciones | Informe PDF por auditoría, paneles y métricas certificadas (cumplimiento del plan, notas, NC, eficacia) |
| Externos y portales | auditor externo (solo lectura) | Auditor externo que **ejecuta**; autoevaluación de proveedor y auditoría de cliente por portal |
| IA | traducción en Certificaciones | Sugerir clasificación de hallazgos y borrador de acción, traducir; siempre con aprobación humana |

---

## 4. Diseño propuesto

### 4.1 Nombre y ubicación

- Backend: `app/services/auditorias/` (paquete) y `app/services/formularios/` (motor de formularios, reutilizable);
  endpoints `app/api/v1/endpoints/auditorias.py` (+ `auditorias_publico.py` para externos sin sesión).
- Frontend: `frontend/src/pages/auditorias/` (página «Auditorías» en el menú principal, no dentro de
  Certificaciones) y `frontend/src/components/formularios/` (constructor y ejecutor, reutilizables).
- Documentación: `docs/AUDITORIAS.md` (manual técnico) y sección en el manual de usuario.

### 4.2 Modelo de datos (todas con `organization_id` NOT NULL, FK a `organizations`, RLS y alta en `scripts/tenant_audit_baseline.txt`)

**Motor de formularios (`frm_*`)**

| Tabla | Para qué |
|---|---|
| `frm_plantillas` | Cabecera: clave, nombre (textos por idioma), uso (`auditoria`, luego `pir`, `acta`, `riesgo_proveedor`, `encuesta`…), estado `borrador / publicada / retirada`, versión vigente, autor. |
| `frm_versiones` | Versión **inmutable** al publicar: número, huella SHA-256 del contenido, publicada por/en, notas de cambio. Una ejecución apunta siempre a la versión con la que se hizo. |
| `frm_secciones` | Secciones de una versión (orden, título por idioma, peso de la sección, visible si…). |
| `frm_preguntas` | Por versión: clave estable entre versiones, tipo, texto y ayuda por idioma, **imagen del estándar** (documento), obligatoria, **crítica** (suspende si falla), peso, puntos por opción, permite N/A, evidencia exigida (`ninguna / foto / adjunto / firma / comentario`, y si solo cuando falla), lógica `visible_si` / `obligatoria_si`, tolerancias (mín/máx para números → NC automática), control común enlazado (`cert_controles.clave_comun`), niveles LPA a los que aplica, etiquetas de riesgo. |
| `frm_bancos` | Banco de preguntas (para LPA y selección aleatoria: «n preguntas al azar del banco X»). |

Tipos de pregunta: `ok_nok_na`, `si_no_na`, `escala` (1–5, 0–10, configurable), `opcion_unica`, `opcion_multiple`,
`numero` (con unidad y tolerancias), `texto_corto`, `texto_largo`, `fecha`, `foto`, `adjunto`, `firma`, `ubicacion`,
`codigo` (QR/barras del sitio o del activo), `usuario`, `muestreo` (repetir la pregunta n muestras: piezas, expedientes,
registros) e `instruccion` (solo texto). Lógica en JSON validado (igual forma que `visible_when` del Service Desk,
para no tener dos dialectos).

**Auditorías (`aud_*`)**

| Tabla | Para qué |
|---|---|
| `aud_tipos` | Por empresa: clave, nombre por idioma, familia (`sistema, proceso, producto, cinco_s, sst, medio_ambiente, calidad, seguridad_informacion, proveedor, cliente, lpa, gemba, inspeccion, autoevaluacion, certificacion, regulatoria, otra`), escala de nota, umbrales del semáforo, clasificación de hallazgos permitida, si exige independencia del auditor, si exige firma del auditado, proceso BPM, tipo de retención, color e icono. Semilla con todos los de la familia; la empresa los edita. |
| `aud_ambitos` | Qué se audita, en árbol por empresa (sede › planta › área › línea › puesto, o proceso, departamento): nombre, responsable, código QR. Además, un ámbito puede **apuntar** a una entidad existente (`objeto_tipo/objeto_id`: proveedor, cliente, proyecto, elemento de CMDB, activo de ALM, programa de certificación) para no duplicarlas (D4). |
| `aud_programas` | Programa anual (ISO 19011): objetivos, riesgos, alcance, responsable, estado, aprobación. Opcional. |
| `aud_planes` | Regla de planificación: plantilla, tipo, ámbitos, recurrencia (RRULE), ventana para hacerla (días), nivel LPA, grupo de auditores, estrategia de asignación (`fija, rotacion, aleatoria, por_carga`), aviso previo, generar con N días de antelación. |
| `aud_niveles_lpa` | Por empresa: nivel (1…n), nombre, rol o grupo, frecuencia por defecto, a quién escala. |
| `aud_auditorias` | Instancia: código `AUD-`, tipo, versión de plantilla, plan, programa, ámbito, nivel LPA, auditor interno (`users`) o externo (`cert_auditores` → generalizado en D6), equipo, responsable del área auditada, fechas prevista/ventana/inicio/fin, estado `planificada → asignada → en_curso → enviada → en_revision → cerrada` (+ `anulada`, `vencida`), nota, semáforo, conclusión, plan/agenda/muestras (lo de Certificaciones), firma del auditor y del auditado (documentos), ubicación de inicio/fin si el tipo la pide, dispositivo e indicador «hecha sin conexión», `programa_cert_id` y `marco_id` para las de certificación, idioma. |
| `aud_respuestas` | Una fila por pregunta respondida (y por muestra): valor (JSON tipado), N/A, puntos, comentario, respondida en (hora del dispositivo), recibida en (servidor), clave de idempotencia. Filas, no JSON, para poder medir «preguntas que más fallan». |
| `aud_evidencias` | Foto, vídeo corto, adjunto o firma de una respuesta o de la auditoría: `document_id` en Documentos, huella, tipo, anotada (sí/no), ubicación si se permite. |
| `aud_hallazgos` | Generaliza `cert_hallazgos`: auditoría, respuesta de origen, clasificación (configurable por tipo: `nc_mayor, nc_menor, observacion, oportunidad, buena_practica, corregido_en_sitio`), crítica, estado `abierto → en_correccion → corregido → cerrado`, destino (`accion, riesgo, mejora`), enlaces a riesgo (`risks`) o lección aprendida. |
| `aud_acciones` | Generaliza `cert_acciones`: clase (`contencion, correctiva, preventiva, mejora`), método (`simple, cinco_porques, ishikawa, ocho_d, a3`) con su contenido estructurado (JSON validado por método), plan, responsable, plazo, tarea, estado `abierta → en_curso → hecha → verificada / no_eficaz`, verificación de eficacia con fecha de verificación diferida. |
| `aud_escalados` | Reglas (evento, condición, a quién, tras cuánto, nivel siguiente) y registro de escalados hechos. |
| `aud_accesos` / `aud_accesos_registro` | Generalizan `cert_accesos(_registro)`: token con huella, alcance (auditoría, programa o plan), modo (`lectura` / `ejecucion`), desde/hasta, revocado, usos; registro de lo consultado. |
| `aud_configuracion` | Por empresa: proyecto por defecto de las acciones, días de verificación de eficacia, política de fotos (ubicación sí/no, máximo, tamaño), firma exigida, independencia del auditor, IA activada. |

Unificación con Certificaciones (D2): `cert_auditorias`, `cert_hallazgos`, `cert_acciones`, `cert_accesos` y
`cert_accesos_registro` se migran a las tablas `aud_*` (mismos ids, mismos códigos), los tipos fijos pasan a filas de
`aud_tipos` de familia `certificacion` (`interna, certificacion_f1, certificacion_f2, seguimiento, renovacion, cliente,
regulatoria`), y `certificaciones/auditorias.py` y `externos.py` pasan a llamar al servicio de auditorías (fachada fina
mientras haya pantallas que lo usen). Las 14 rutas de `/certificaciones/auditorias|hallazgos|acciones` se mantienen
como alias durante una fase y luego se retiran (D2). `cert_auditores` y `cert_entidades` se quedan donde están (son
del dominio de certificación) y el módulo nuevo las usa.

### 4.3 Servicios

| Servicio | Hace |
|---|---|
| `formularios/esquema.py` | Validar versión (tipos, claves únicas, lógica sin ciclos, pesos), publicar (inmutable con huella), copiar a borrador, diferencias entre versiones. |
| `formularios/evaluar.py` | Una sola función, usada en servidor y portada a TypeScript para el móvil: visibilidad y obligatoriedad, validación de una respuesta, nota de la sección y total, N/A, preguntas críticas, tolerancias → hallazgo propuesto. Test de paridad Python/TS. |
| `formularios/biblioteca.py` | Semillas en `app/data/auditorias/plantillas/*.yaml` (igual que el catálogo de Certificaciones) y **generar plantilla desde un marco** del catálogo (una pregunta por control común aplicable). |
| `auditorias/planificador.py` | Expande los planes (RRULE) en auditorías con antelación; asigna (rotación, aleatoria, por carga, respetando independencia y ausencias); LPA por niveles; marca vencidas. Tarea periódica en Celery + planificador espejo. |
| `auditorias/ejecucion.py` | Empezar (bloqueo de quién la hace), guardar respuestas por lotes idempotentes, enviar (valida obligatorias y evidencias), revisar, cerrar (regla de NC mayor abierta), informe. |
| `auditorias/hallazgos.py` | Lo de `certificaciones/auditorias.py` generalizado: hallazgos, acciones, tarea, SoD, verificación de eficacia, destino riesgo/mejora. |
| `auditorias/escalado.py` | Evalúa reglas (tarea periódica y eventos) y avisa / abre instancia BPM. Si el motor de políticas existente cubre la condición, se usa ese motor y no uno nuevo (D9). |
| `auditorias/externos.py` | Accesos temporales (lectura o ejecución) para auditores externos, proveedores y clientes. |
| `auditorias/informe.py` | PDF del informe (portada, nota, semáforo, respuestas, fotos, hallazgos, acciones, firmas, huella) guardado en Documentos. |
| `auditorias/rgpd.py` | Copia y supresión (fotos, firmas, ubicación) con bloqueo legal (§4.9). |
| `auditorias/ia.py` | Opcional (D11): sugerir clasificación y redacción del hallazgo, borrador de acción y traducción; siempre propuesta que acepta una persona; usa el proveedor de IA y la gobernanza existentes. |

### 4.4 API (estimación ≈ 90–110 rutas nuevas, de las que ≈ 55 de escritura con capacidad)

`/api/v1/formularios/plantillas` (CRUD, versiones, publicar, retirar, copiar, diferencias, importar/exportar YAML,
generar desde marco), `/api/v1/auditorias/tipos|ambitos|niveles|programas|planes|configuracion`,
`/api/v1/auditorias` (listar con filtros, calendario, crear, asignar, empezar, respuestas por lote, evidencias, enviar,
revisar, cerrar, anular, informe), `/hallazgos`, `/acciones`, `/escalados`, `/accesos`, `/mis-auditorias` (lo que
el móvil descarga), `/sincronizar` (lote idempotente), `/publico/{token}` (externo). Capacidades nuevas:
`auditorias.ver`, `auditorias.ejecutar`, `auditorias.gestionar` (planes, asignación, hallazgos, acciones),
`auditorias.plantillas` (constructor y publicar), `auditorias.administrar` (tipos, niveles, configuración, accesos).
Las `certificaciones.auditar` actuales se mapean a `auditorias.gestionar` dentro del ámbito de certificación.
`RUTAS_ESPERADAS` se sube en cada fase con lo contado.

### 4.5 Pantallas (kit y diseño estándar; nada de estilos propios)

1. **Mis auditorías** (inicio, también en móvil): hoy, esta semana, vencidas, sin sincronizar.
2. **Calendario y planificación**: vista mes/semana/lista, filtros por tipo/ámbito/auditor/nivel LPA; planes y
   programa anual; arrastrar para reprogramar.
3. **Ejecutor**: una pregunta o una sección por pantalla en móvil, todas en escritorio; OK/NOK grandes, imagen del
   estándar, cámara directa, anotar foto, firma, progreso y nota en vivo, guardado continuo local.
4. **Ficha de auditoría**: cabecera, respuestas, evidencias, hallazgos, acciones, firmas, historial, informe.
5. **Hallazgos y acciones** (bandeja única para todos los tipos, sustituye a la sección de Certificaciones).
6. **Constructor de plantillas**: árbol de secciones y preguntas, panel de propiedades, lógica, vista previa en
   móvil, versiones con diferencias, publicar.
7. **Biblioteca**: plantillas de la empresa y semillas; generar desde una norma del catálogo.
8. **Paneles** (motor analítico, §4.8).
9. **Configuración**: tipos, ámbitos y QR, niveles LPA, reglas de escalado, accesos externos.
10. **Portal** del proveedor/cliente: autoevaluaciones y auditorías recibidas.

`AuditoriasCert.tsx` pasa a ser la misma bandeja filtrada por el programa.

### 4.6 Móvil y sin conexión (sobre la PWA existente)

- Misma pauta que el cuaderno: base Dexie **por empresa y persona** (`contecflow_auditorias_<empresa>_<usuario>`),
  nada fuera de sesión, se borra al cerrar sesión si la configuración lo pide.
- Descarga previa: auditorías asignadas de los próximos N días con su versión de plantilla, ámbito e imágenes del
  estándar. Se puede empezar sin red.
- Respuestas y evidencias (blobs comprimidos en el dispositivo, sin EXIF salvo ubicación si el tipo la pide) se
  suben por lotes con **clave de idempotencia** al volver la red; un auditor por auditoría (bloqueo al empezar), así
  que no hay fusión: si otro la tomó, lo hecho sin red se guarda como **copia** y se avisa (no se pierde nada).
- Cámara con `<input type="file" accept="image/*" capture="environment">` (funciona en iOS y Android sin permisos
  extra); anotación sobre canvas; firma en canvas → PNG; ubicación con `navigator.geolocation` solo si el tipo lo
  exige, con aviso.
- Subir la versión de caché del `sw.js` y precachear las rutas del ejecutor. `OfflineIndicator` muestra también las
  auditorías pendientes de subir.
- App nativa: no (D7); la PWA instalada cubre cámara, firma y sin conexión.

### 4.7 Puntuación, semáforo y LPA

- Nota = Σ(puntos obtenidos × peso) / Σ(puntos posibles × peso) de lo aplicable (N/A fuera), por sección y total;
  una pregunta crítica fallada pone el semáforo en rojo aunque la nota sea alta. Umbrales por tipo (p. ej. ≥ 85 verde,
  70–85 ámbar, < 70 rojo), configurables.
- NOK en una pregunta → hallazgo propuesto (clasificación por defecto de la pregunta); «corregido en el sitio» lo
  cierra con evidencia sin acción (habitual en LPA).
- LPA: cada nivel tiene su frecuencia y grupo; el planificador reparte los ámbitos entre las personas del nivel en
  rotación; el banco de preguntas da n al azar por auditoría (orden aleatorio); indicadores por nivel: % del plan
  hecho a tiempo, % de NOK, NOK repetidos.

### 4.8 Informes y paneles (motor analítico, sin BI propio)

Vistas `ana_v_auditorias`, `ana_v_auditoria_respuestas`, `ana_v_hallazgos`, `ana_v_acciones` en la semilla de la
capa semántica (es/en/zh) y métricas propuestas para certificar (BPM `metric_certification`): cumplimiento del plan
(hechas a tiempo / planificadas), nota media y tendencia, % semáforo rojo, NC abiertas por clasificación y antigüedad,
tiempo medio de cierre de NC, % acciones vencidas, eficacia de CAPA (verificadas / hechas), preguntas que más fallan,
NOK repetidos, cumplimiento LPA por nivel, nota de proveedores. Paneles predefinidos: dirección, calidad, planta
(LPA), proveedores. La nota de auditoría de proveedor alimenta `supplier_risk_assessments` (no se duplica).

### 4.9 GRC

- **Auditoría encadenada** (`cadena_auditoria.py`) de: publicar/retirar plantilla, asignar/reasignar, empezar,
  enviar, cambiar una respuesta después de enviada (con motivo), cerrar, reabrir, hallazgos, acciones, verificación,
  accesos externos y lo que consultan.
- **Retención:** tipos nuevos `auditorias`, `auditoria_evidencias` (fotos/firmas) y `auditoria_accesos_registro`
  con plazos por tipo de auditoría (certificación y SST suelen exigir años) y bloqueo legal; las evidencias viven en
  Documentos y heredan su retención.
- **RGPD:** fotos (pueden salir personas: instrucción en pantalla de no fotografiar caras y opción de difuminar en
  la anotación), firmas manuscritas y ubicación son datos personales: minimizar (ubicación solo si el tipo la exige,
  solo al empezar y terminar), informar en el ejecutor, copia (art. 15/20) y supresión/seudonimización de auditores y
  auditados conservando qué se auditó si hay obligación legal; entrada en el registro de actividades de tratamiento.
- **Privilegios:** las cinco capacidades de §4.4; el portal solo ve lo suyo por token o por su usuario de portal.
- **SoD:** auditor ≠ responsable del ámbito auditado (si el tipo exige independencia; ISO 19011); quien corrige no
  cierra; quien hace la acción no verifica; quien diseña la plantilla no la publica (opcional por empresa); reglas
  registradas en `grc_sod_rules` para que salgan en la matriz y en el informe de cumplimiento.
- **Informe de cumplimiento:** controles nuevos (plan de auditorías interno cumplido, CAPA verificadas) enlazados a
  los controles comunes de auditoría interna de ISO 27001/9001 del catálogo, para que Certificaciones los mida.

### 4.10 BPM

Procesos (es/en/zh): `audit_program` (programa anual: proponer, aprobar, publicar), `audit_execution` (planificar →
ejecutar → revisar → cerrar), `audit_nonconformity_capa` (generaliza `cert_audit_capa`, que se conserva como
variante), `lpa_escalation`, `supplier_audit` (autoevaluación → revisión → auditoría in situ si hace falta),
`audit_template_publication` (borrador → revisión → publicación). Actualizar catálogo y tests de catálogo.

### 4.11 i18n

Textos de la aplicación en es/en/zh; las plantillas guardan sus textos por idioma (la versión publicada lleva los
idiomas que tenga) con traducción asistida reutilizando `certificaciones/traduccion.py` (se mueve a un servicio común);
portal en sus 8 idiomas; el informe se emite en el idioma elegido.

### 4.12 Qué se reutiliza y qué se unifica

| Se reutiliza tal cual | Se unifica / generaliza | Se crea |
|---|---|---|
| Tareas (las acciones nacen como tarea), Documentos (evidencias, informe), avisos y preferencias, BPM, motor analítico, cadena de auditoría, retención, RGPD de GDPR, capacidades, portal de proveedores y de clientes, `cert_auditores`/`cert_entidades`, catálogo de controles, `recurring_tasks` como referencia de RRULE, pauta del cuaderno sin conexión, riesgos (`risks`), lecciones aprendidas. | Auditorías/hallazgos/acciones/accesos de Certificaciones → `aud_*`; traducción de Certificaciones → servicio común; reglas `visible_when` → dialecto único del motor de formularios; evaluación de riesgo de proveedor alimentada por la nota de auditoría; en F7, formularios públicos, criterios PIR, checklist de actas ALM, riesgo de proveedor y preguntas de desempeño sobre el motor. | Motor de formularios, tipos/ámbitos/niveles/planes, ejecutor móvil, puntuación, escalado, informe PDF, paneles. |

---

## 5. Plan por fases (1–3 agentes; cada fase con su cierre: docs, BPM, GRC, setup, una sola cabeza de Alembic)

| Fase | Contenido | Tamaño | Agentes | Riesgos |
|---|---|---|---|---|
| F0 | Migración y núcleo de datos: tablas `frm_*` y `aud_*`, RLS, baseline, semilla de tipos; migrar `cert_auditorias/hallazgos/acciones/accesos(_registro)` con los mismos ids; fachada en `certificaciones/auditorias.py` y `externos.py`; capacidades. | M (≈ 1 migración, 19 tablas, 1.500 líneas) | 1 (secuencial, nadie más toca migraciones) | Romper Certificaciones; RLS; una sola cabeza. |
| F1 | Motor de formularios: esquema, validación, versiones, evaluación (Python + TS con test de paridad), constructor en pantalla, biblioteca con semillas (5S, LPA genérica, ISO 9001 interna, ISO 14001, ISO 45001, Gemba, proveedor, inspección de seguridad) y «generar desde norma». | L | 1–2 (backend / constructor) | Lógica condicional compleja; paridad Python/TS. |
| F2 | Ejecución web, puntuación y semáforo, hallazgos → acciones (métodos 5 porqués / 8D / Ishikawa), destino riesgo/mejora, informe PDF, bandeja única; Certificaciones usa la bandeja. | L | 2 (backend / pantallas) | Regresión en SoD y en el cierre con NC mayor. |
| F3 | Planificación: programa anual, planes RRULE, calendario, asignación (rotación, carga, independencia, ausencias), LPA por niveles y banco aleatorio, avisos, vencidas, escalado. | M | 1 | Generación duplicada si dos procesos planifican (bloqueo). |
| F4 | Móvil y sin conexión: Dexie por empresa/persona, descarga previa, cola idempotente, cámara/anotación/firma/ubicación, SW. | L | 1 | El más delicado: pérdida de datos, iOS Safari, tamaño de fotos, cuota de almacenamiento. |
| F5 | Externos y portales: auditor externo que ejecuta, autoevaluación de proveedores en su portal (alimenta su riesgo), auditorías de cliente, 8 idiomas. | M | 1 | Exposición de datos por token; permisos del portal. |
| F6 | Analítica, BPM, GRC, cierre: vistas y métricas certificadas, paneles, procesos BPM, controles en el informe de cumplimiento, retención y RGPD, manuales, vigilantes, retirar alias de rutas de Certificaciones. | M | 1–2 | Métricas mal definidas; textos i18n. |
| F7 (opcional) | Pasar al motor los otros cinco formularios (públicos, PIR, actas ALM, riesgo de proveedor, desempeño) y la IA de §4.3. | M–L | 1–2 | Migrar datos de cinco módulos vivos. |

Orden y paralelismo (máx. 3 a la vez): F0 solo → F1 (2 agentes) → F2 y F3 en paralelo (3 agentes en total) → F4 y F5
en paralelo → F6 → F7. Cada fase termina con la prueba general obligatoria antes de darla por hecha.

### Reglas para no pisarse

Una sola migración por fase y solo la toca el agente de datos; los agentes del frontend no tocan servicios; nadie toca
los módulos que estén en obra en ese momento (gestor documental, motor analítico) salvo por su API pública; los
vigilantes de diseño y de i18n se pasan al cerrar cada fase.

---

## 6. Riesgos generales

1. **Alcance:** es un módulo grande (≈ 19 tablas, ≈ 100 rutas, ≈ 10 pantallas); el valor llega ya en F2 (auditorías
   con formularios desde el escritorio) aunque F4 (móvil) tarde.
2. **Unificar Certificaciones** toca algo que funciona y gusta: por eso F0 migra con los mismos ids y deja fachada y
   alias; los tests actuales de Certificaciones deben pasar sin cambios.
3. **Sin conexión** en navegadores móviles (iOS borra IndexedDB de PWA no usadas; cuotas): aviso visible de pendientes
   y subida en cuanto haya red; nunca borrar lo local hasta confirmar el servidor.
4. **Datos personales** en fotos y ubicación: §4.9.
5. **Lógica condicional** con evaluación en dos lenguajes: test de paridad obligatorio.

---

## 7. Decisiones del usuario (tomadas el 30-11-2026)

Tomadas por el usuario el 30-11-2026: **D1** módulo propio «Auditorías» en el menú principal; **D2** unificar las
auditorías de Certificaciones (mismos identificadores; las rutas actuales siguen activas una fase y luego se
retiran); **D3** motor de formularios COMÚN para todo el sistema (los otros cinco formularios se pasan en F7);
**D7** PWA; **D8** GPS por tipo, apagado por defecto. El resto (D4–D6, D9–D14), **como recomienda** la tabla.
Cómo se ha aplicado en F0: [docs/AUDITORIAS.md](../AUDITORIAS.md).

| # | Decisión | Decisión tomada (30-11-2026) |
|---|---|---|
| D1 | ¿Módulo propio «Auditorías» en el menú principal, transversal, o seguir dentro de Certificaciones? | **Módulo propio.** Certificaciones lo usa como un tipo. |
| D2 | ¿Unificar las auditorías/hallazgos/acciones/accesos de Certificaciones en el módulo nuevo (migrando datos) o dejarlas aparte? | **Unificar** con los mismos ids, fachada y alias de rutas una fase; luego retirar alias. Evita dos bandejas de NC y dos CAPA. |
| D3 | ¿Motor de formularios común (también para PIR, actas, riesgo de proveedor, públicos, desempeño) o solo para auditorías? | **Común**, empezando por auditorías; pasar los otros cinco en F7 (opcional, tú decides cuándo). |
| D4 | Ámbitos auditados: ¿árbol propio (sede › planta › área › línea › puesto) además de enlazar entidades existentes? | **Sí, árbol propio** con enlace opcional a proveedor, cliente, proyecto, CMDB, ALM y programa; no hay en contecflow un árbol de planta que reutilizar. |
| D5 | Tipos de auditoría: ¿sembrar todas las familias (§4.2) y que cada empresa active/edite las suyas? | **Sí**, semilla completa desactivable; nada fijo en código salvo las familias. |
| D6 | Auditores externos: ¿generalizar `cert_accesos` para que puedan **ejecutar** (no solo leer) cualquier tipo? | **Sí**, con modo `lectura`/`ejecucion`, plazo y registro; sin cuenta de usuario. |
| D7 | Móvil: ¿PWA instalada o app nativa? | **PWA** (cámara, firma y sin conexión funcionan); app nativa solo si un cliente lo exige. |
| D8 | Ubicación (GPS) en auditorías: ¿nunca, por tipo o siempre? | **Por tipo**, apagada por defecto; solo al empezar y terminar. |
| D9 | Escalado: ¿reglas propias del módulo o el motor de políticas existente + BPM? | **Motor existente + BPM** si cubre las condiciones; reglas propias solo para lo que no cubra (se mide en F3). **Medido en F3 (30-11-2026):** el motor de políticas decide sobre una entidad cuando el dominio la evalúa y no barre en el tiempo ni sube de nivel; las automatizaciones son de proyectos y tareas: van reglas propias (`aud_reglas_escalado`) con avisos, BPM y registro comunes ([docs/AUDITORIAS.md](../AUDITORIAS.md) §12.5). |
| D10 | Métodos de análisis de causa: ¿cuáles? | **Simple, 5 porqués, Ishikawa y 8D** en F2; A3 más adelante si se pide. |
| D11 | IA (sugerir hallazgo y acción, traducir, autocompletar): ¿sí y cuándo? | **Sí, opcional por empresa y siempre con aceptación humana**, en F7; traducción de plantillas ya en F1 (reutiliza la de Certificaciones). |
| D12 | NC → riesgo / → idea de mejora: ¿enlazar con Riesgos y con Lecciones aprendidas existentes? | **Sí, enlazar** (no crear registros paralelos). |
| D13 | Portal: ¿autoevaluaciones de proveedores y auditorías de cliente en F5? | **Sí**; la nota de proveedor alimenta su evaluación de riesgo actual. |
| D14 | Independencia del auditor (auditor ≠ responsable del ámbito): ¿obligatoria siempre o por tipo? | **Por tipo**, activada por defecto en internas de sistema y certificación; desactivada en LPA nivel 1 y autoevaluaciones (las hace el propio responsable por definición). |
