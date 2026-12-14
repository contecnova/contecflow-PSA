"""
Mapa de cobertura ABAC — qué prefijos de la API deben aplicar políticas ABAC.

╔══════════════════════════════════════════════════════════════════════════════╗
║ Esto SÍ se lee en caliente (corregido 23-11-2026, auditoría 01 §4): la capa  ║
║ ABAC por prefijo usa `ABAC_COVERED_PREFIXES` en cada petición               ║
║ (`app/core/abac_dependency.py::_resolve_coverage`, aplicada con el principal ║
║ resuelto en `get_current_user` → `aplicar_abac_a_principal`). Además, cada   ║
║ endpoint puede llamar a `enforce_abac(...)` con su resource_type y action.   ║
╚══════════════════════════════════════════════════════════════════════════════╝

(La cabecera anterior decía «Nada lo lee en caliente»: era cierto antes de que
`abac_dependency.py` lo importara, y dejó de serlo; cambiar un prefijo aquí
cambia qué políticas se aplican.)

Auditoría 2026-08 (hallazgo P1-5). Hasta ahora este dict se llamaba
`ABAC_ROUTE_REGISTRY` y lo consumía `ABACMiddleware`, que se creía la capa de
aplicación global. Ese middleware era un no-op absoluto: se saltaba el chequeo
cuando `request.state.user` era None, y ninguna línea del proyecto asignaba ese
atributo nunca. Los 110 prefijos de aquí no se comprobaron ni una vez.

Peor: `tests/test_abac_registry_completeness.py` verificaba con cuidado que este
registro estuviera completo, dando garantía sobre un mecanismo inerte. Es el
patrón más peligroso del informe — un test verde sobre código muerto.

El middleware se borró. Este mapa se conserva porque la clasificación de los 127
prefijos de la API sí es conocimiento útil, y ahora
`tests/test_abac_coverage.py` la contrasta contra la realidad: cada prefijo
listado aquí debe tener al menos una ruta que llame de verdad a
`enforce_abac()`, o estar en ABAC_EXEMPT_PREFIXES con su motivo.

Formato — clave: prefijo de ruta sin barra final. Valor: (resource_type, action).
`action` es informativo: se conserva de la versión anterior para no perder la
intención, pero el action que cuenta es el que pasa cada endpoint en su llamada.

Recordatorio de semántica: `enforce_abac()` es FAIL-OPEN. Que un prefijo esté
aquí no cierra nada por sorpresa; significa «si un admin define una política para
este resource_type, se aplicará también a estas rutas». La autorización de verdad
son el filtro de tenant (estructural, fail-closed) y el RBAC. Ver la cabecera de
app/core/abac_enforce.py.
"""

ABAC_COVERED_PREFIXES: dict[str, tuple[str, str]] = {
    # ── Entrega: proyectos, trabajo y planificación ─────────────────────────────
    "/api/v1/projects":              ("project",          "read"),
    "/api/v1/project-workflows":     ("project",          "read"),
    "/api/v1/smart-schedule":        ("project",          "read"),
    # Rev. 173: fuera "/api/v1/raci" (sus rutas cuelgan de /projects/{id}/raci y
    # las cubre "/api/v1/projects") y "/api/v1/task-dependencies" (rutas
    # retiradas; las dependencias viven bajo "/api/v1/tasks").
    "/api/v1/planning":              ("project",          "read"),   # rev. 173: planificador, nivelación, EVM y vistas
    "/api/v1/portfolio-intake":      ("portfolio",        "read"),   # rev. 173: intake de cartera
    "/api/v1/portfolios":            ("portfolio",        "read"),
    "/api/v1/tasks":                 ("task",             "read"),
    "/api/v1/issue-types":           ("task",             "read"),
    "/api/v1/epics":                 ("epic",             "read"),
    "/api/v1/epic-dependencies":     ("epic",             "read"),
    "/api/v1/sprints":               ("sprint",           "read"),
    "/api/v1/milestones":            ("milestone",        "read"),
    "/api/v1/deliverables":          ("deliverable",      "read"),
    "/api/v1/custom-fields":         ("custom_field",     "read"),
    "/api/v1/templates":             ("project_template", "read"),
    "/api/v1/advanced-config":       ("project_template", "read"),

    # ── Personas, capacidad y organización ──────────────────────────────────────
    "/api/v1/users":                 ("user",             "read"),
    "/api/v1/permissions":           ("permission",       "read"),
    "/api/v1/organizations":         ("organization",     "read"),
    "/api/v1/orgs":                  ("organization",     "read"),
    "/api/v1/settings":              ("setting",          "read"),
    "/api/v1/resources":             ("resource",         "read"),
    "/api/v1/resource-forecast":     ("resource",         "read"),
    "/api/v1/resource-demand":       ("resource",         "read"),
    "/api/v1/capacity":              ("capacity",         "read"),
    "/api/v1/absences":              ("absence",          "read"),
    "/api/v1/overtime":              ("overtime",         "read"),   # horas extra (rev. 184)
    "/api/v1/skills":                ("skill",            "read"),
    "/api/v1/training":              ("training",         "read"),
    "/api/v1/performance":           ("performance_review", "read"),
    "/api/v1/onboarding":            ("onboarding",       "read"),
    "/api/v1/user-costs":            ("user_cost",        "read"),
    "/api/v1/suppliers":             ("supplier",         "read"),   # proveedores (rev. 189)
    "/api/v1/supplier-portal":       ("supplier_portal",  "read"),   # portal del proveedor (rev. 191)
    "/api/v1/internal-clients":      ("internal_client",  "read"),   # clientes internos (rev. 193)
    "/api/v1/internal-portal":       ("internal_portal",  "read"),   # portal interno (rev. 193)
    "/api/v1/demand":                ("demand_request",   "read"),   # flujo de demanda (rev. 195); /portal/demand va por /api/v1/portal

    # ── Tiempo y dinero ────────────────────────────────────────────────────────
    "/api/v1/timesheets":            ("timesheet",        "read"),
    "/api/v1/imputations":           ("imputation",       "read"),
    "/api/v1/expenses":              ("expense",          "read"),
    "/api/v1/policies":              ("policy",           "read"),   # motor de políticas (#26)
    "/api/v1/invoices":              ("invoice",          "read"),
    "/api/v1/billing-reports":       ("invoice",          "read"),
    "/api/v1/budgets":               ("budget",           "read"),
    "/api/v1/budget-templates":      ("budget",           "read"),   # revisión 2026-11: plantillas de presupuesto
    "/api/v1/budget-campaigns":      ("budget",           "read"),   # revisión 2026-11: campañas de presupuesto
    "/api/v1/budget-commitments":    ("budget",           "read"),   # revisión 2026-11: pedidos comprometidos
    "/api/v1/budget-transfers":      ("budget",           "read"),   # revisión 2026-11: traspasos y ampliaciones
    "/api/v1/rate-cards":            ("rate_card",        "read"),
    "/api/v1/profitability":         ("profitability",    "read"),
    "/api/v1/revenue-forecast":      ("revenue",          "read"),
    "/api/v1/revenue-recognition":   ("revenue",          "read"),
    "/api/v1/currency":              ("currency",         "read"),
    "/api/v1/accounting":            ("accounting",       "read"),
    "/api/v1/scenarios":             ("scenario",         "read"),
    "/api/v1/approvals":             ("approval",         "read"),
    "/api/v1/approval-workflows":    ("approval",         "read"),

    # ── CRM ────────────────────────────────────────────────────────────────────
    "/api/v1/clients":               ("client",           "read"),
    "/api/v1/customers":             ("client",           "read"),
    "/api/v1/contracts":             ("contract",         "read"),
    "/api/v1/contracts-ai":          ("contract",         "read"),
    "/api/v1/pipeline":              ("opportunity",      "read"),
    "/api/v1/nps":                   ("nps",              "read"),

    # ── Estrategia ─────────────────────────────────────────────────────────────
    "/api/v1/okrs":                  ("okr",              "read"),

    # ── Riesgo, cambio y cumplimiento ──────────────────────────────────────────
    "/api/v1/risks":                 ("risk",             "read"),
    "/api/v1/risk-scores":           ("risk",             "read"),
    "/api/v1/overrun-prediction":    ("risk",             "read"),
    "/api/v1/predictions":           ("prediction",       "read"),
    "/api/v1/changes":               ("change_request",   "read"),
    "/api/v1/cab":                   ("change_request",   "read"),
    "/api/v1/grc":                   ("grc",              "read"),
    "/api/v1/governance":            ("governance",       "read"),
    "/api/v1/gdpr":                  ("gdpr",             "read"),
    "/api/v1/security-observability": ("security_event",  "read"),
    "/api/v1/abac":                  ("abac_policy",      "read"),
    "/api/v1/ai-governance":         ("ai_governance",    "read"),
    "/api/v1/activity":              ("activity_log",     "read"),
    "/api/v1/events":                ("activity_log",     "read"),

    # ── Service Desk / ITSM ────────────────────────────────────────────────────
    "/api/v1/sd":                    ("service_desk",     "read"),
    "/api/v1/cmdb":                  ("cmdb",             "read"),
    "/api/v1/kb":                    ("kb_article",       "read"),
    "/api/v1/alm":                   ("alm",              "read"),
    "/api/v1/bpmn-processes":        ("process",          "read"),
    "/api/v1/automations":           ("automation",       "read"),
    "/api/v1/enterprise":            ("enterprise",       "read"),

    # ── Documentos y comunicación ──────────────────────────────────────────────
    "/api/v1/documents":             ("document",         "read"),
    # Índice de conocimiento F2 (30-11-2026): búsqueda y preguntas sobre documentos, mismo recurso.
    "/api/v1/conocimiento":          ("document",         "read"),
    "/api/v1/pdf":                   ("document",         "read"),
    "/api/v1/esign":                 ("document",         "read"),
    "/api/v1/meetings":              ("meeting",          "read"),
    "/api/v1/bookings":              ("booking",          "read"),
    "/api/v1/notifications":         ("notification",     "read"),
    "/api/v1/email":                 ("notification",     "read"),
    "/api/v1/alerts":                ("alert",            "read"),

    # ── Analítica y BI ─────────────────────────────────────────────────────────
    "/api/v1/bi":                    ("bi",               "read"),
    "/api/v1/analytics":             ("analytics",        "read"),
    "/api/v1/dashboard":             ("dashboard",        "read"),
    "/api/v1/dashboard-widgets":     ("dashboard",        "read"),
    # 01-12-2026: `/reports/*` se retiró (cierre de F5 del motor analítico); el generador único de
    # informes, las métricas y el SQL validado cuelgan de `/analitica` y heredan su resource_type.
    "/api/v1/analitica":             ("report",           "read"),
    "/api/v1/fts":                   ("search",           "read"),
    "/api/v1/global-search":         ("search",           "read"),
    "/api/v1/semantic":              ("search",           "read"),

    # ── IA ─────────────────────────────────────────────────────────────────────
    "/api/v1/ai":                    ("ai",               "read"),
    "/api/v1/ai-planning":           ("ai",               "read"),
    "/api/v1/ai-providers":          ("ai",               "read"),
    "/api/v1/oracle":                ("ai",               "read"),
    "/api/v1/voice":                 ("ai",               "read"),
    "/api/v1/translation":           ("ai",               "read"),   # 16-11-2026: traducción en tiempo real (IA)

    # ── Integraciones ──────────────────────────────────────────────────────────
    "/api/v1/integrations":          ("integration",      "read"),
    "/api/v1/integrations-hub":      ("integration",      "read"),
    "/api/v1/oauth-integrations":    ("integration",      "read"),
    "/api/v1/jira":                  ("integration",      "read"),
    "/api/v1/git":                   ("integration",      "read"),
    "/api/v1/slack":                 ("integration",      "read"),
    "/api/v1/m365":                  ("integration",      "read"),
    "/api/v1/salesforce-sync":       ("integration",      "read"),
    "/api/v1/developer":             ("developer_app",    "read"),
}


# Prefijos deliberadamente FUERA de ABAC, con su motivo. El guard-test exige que
# cada prefijo de la API esté aquí o en el registro de arriba, así que un dominio
# nuevo no puede quedarse sin decisión por descuido.
ABAC_EXEMPT_PREFIXES: dict[str, str] = {
    # Auditoria 2026-11: informe de error de render del frontend; solo escribe en el log.
    "/api/v1/client-errors": "Publico: solo registra el error en el log; tamaño y frecuencia limitados",
    # Lecciones aprendidas: conocimiento compartido de la empresa, acotado por
    # organización (TenantSession); configurar exige admin.
    "/api/v1/lessons": "Conocimiento compartido de la empresa, acotado por organización; configurar exige admin",
    # Auditoria 2026-11: instancias del motor BPMN. Cada consulta se acota a la
    # organizacion del usuario y completar un paso exige el rol de su calle
    # (`bpmn_engine.puede_completar`); no hay recurso ABAC por instancia.
    "/api/v1/bpmn-instances": "Acotado por organización y por el rol de la calle del paso (bpmn_engine)",
    # 19-11-2026: asistente de reuniones (docs/ASISTENTE_DE_REUNIONES.md). Cada
    # ruta exige una capacidad `reuniones.*` y la visibilidad es por
    # reunión (asistente, responsable de una acción, gestor o `reuniones.ver_todas`,
    # en `reuniones/consultas.py`), con 404 si no es visible. Sus avisos firmados
    # cuelgan de `/api/v1/webhooks/meetings`, ya exento arriba.
    "/api/v1/meeting-assistant": "Capacidades reuniones.* y visibilidad por reunión (asistentes, responsables, gestor); 404 si no es visible",
    # Migración 202: «Mi cuaderno». Privado por dueño y compartición expresa
    # (`services/cuaderno/acceso.py`, 404 fuera); una política ABAC de empresa no
    # puede abrir notas ajenas. El acceso excepcional va con su propia capacidad.
    # Migración 203: «Del ticket al PR». Cada ejecución sigue la visibilidad de su ticket
    # (`scope_ticket_query`) o tarea (proyectos visibles); 404 fuera. Repositorios y
    # configuración, de la empresa y con `ticket_pr.config`.
    "/api/v1/ticket-pr": "Ejecuciones acotadas por la visibilidad del ticket o la tarea de origen (servicio.obtener_origen); capacidades ticket_pr.*",
    "/api/v1/notebook": "Privado por dueño y compartición expresa (cuaderno.acceso); 404 si no es visible; capacidades cuaderno.*",
    # Migración 206: revisión posterior a la implantación (docs/PIR.md). Capacidades
    # pir.* por ruta; el servicio acota a la empresa y, con sólo `pir.ver`, a las
    # revisiones propias (responsable o participante). No hay recurso ABAC por fila.
    "/api/v1/pir": "Capacidades pir.* por ruta; el servicio acota a la empresa y, sin pir.gestionar, a las revisiones propias",
    # Auditorías F1 (30-11-2026, docs/AUDITORIAS.md §10): plantillas de formulario, versiones y bancos.
    # Configuración de la empresa: capacidades auditorias.ver / auditorias.plantillas por ruta; el
    # servicio acota a la empresa (404 fuera). No hay recurso ABAC por fila.
    "/api/v1/formularios": "Capacidades auditorias.ver y auditorias.plantillas por ruta; el servicio acota a la empresa (404 fuera)",
    # Auditorías F2 (30-11-2026, docs/AUDITORIAS.md §11): ejecución, hallazgos, acciones, informe y bandeja.
    # Capacidades auditorias.ver/ejecutar/gestionar/plantillas por ruta; el servicio acota a la empresa (404
    # fuera) y, sin auditorias.gestionar, a las auditorías en las que la persona participa (auditor, equipo,
    # responsable, auditado) y a las acciones a su cargo. Las filas de Certificaciones exigen además
    # certificaciones.auditar. No hay recurso ABAC por fila.
    "/api/v1/auditorias": "Capacidades auditorias.* por ruta; el servicio acota a la empresa (404 fuera) y, sin "
                          "auditorias.gestionar, a las auditorías en las que se participa; SoD en el servicio",
    # Migración 212 (docs/CERTIFICACIONES.md): faltaba en el registro (se añade con Auditorías F2). Capacidades
    # certificaciones.ver/gestionar/auditar/administrar por ruta; el servicio acota a la empresa (404 fuera);
    # el auditor externo entra sin sesión por token con huella, plazo y registro (aud_accesos).
    "/api/v1/certificaciones": "Capacidades certificaciones.* por ruta; el servicio acota a la empresa (404 fuera); "
                               "auditor externo por token temporal con registro; SoD en el servicio",
    # 29-11-2026 (migración 217, docs/seguridad/multitenant.md §6.1-§6.2).
    "/api/v1/identidad-externa": "Capacidad integraciones.usar (lo propio) o integraciones.administrar (la empresa) por ruta; "
                                 "el servicio acota a la empresa de la sesión y, sin administrar, a la propia persona",
    # 23-11-2026: seguridad de cuentas (docs/seguridad/politicas_de_cuenta.md).
    # Configuración de la empresa activa con `seguridad.administrar` (o
    # `seguridad.recertificar` / dispositivos propios), auditada en audit_log.
    "/api/v1/security": "Configuración de seguridad de la empresa activa con capacidades seguridad.*; auditada; sin recurso ABAC por fila",
    # Revisión 2026-11: servidor MCP. Cada herramienta se ejecuta como el dueño
    # de la credencial con sus permisos (execute_tool), bajo la gobernanza del
    # módulo «mcp» (encendido, límite diario, auditoría) y MCP_WRITE_MODE.
    # 23-11-2026 (agentes de código): cada herramienta de trabajo diario aplica el
    # ABAC del prefijo de su ruta REST equivalente (`mcp_herramientas.aplicar_abac`)
    # y el de recurso que llame su endpoint (tareas).
    "/api/v1/mcp": "Herramientas ejecutadas como el dueño de la credencial con el ABAC de su ruta REST equivalente; gobierno del módulo mcp y MCP_WRITE_MODE",
    # 10-12-2026 (PENDIENTE 62, decisión que faltaba tras fusionar PENDIENTE 54 y el autoservicio RGPD):
    # módulos de plataforma con capacidad propia por ruta y sin recurso ABAC por fila.
    "/api/v1/pam": "Capacidades pam.pedir (lo propio) y pam.aprobar (por rol, nunca elevada; SoD en el servicio); "
                   "acotado a la empresa; auditado en app/services/pam.py",
    "/api/v1/cifrado": "Solo cifrado.administrar (admin de la empresa); claves de la propia empresa, sin recurso de "
                       "negocio por fila; auditado en el servicio",
    "/api/v1/clasificacion": "Capacidades clasificacion.administrar/asignar por ruta; asignar exige ver el proyecto o el "
                             "ticket (su propia visibilidad); catálogo de la empresa; auditado",
    "/api/v1/cierre": "Capacidades cierre.gestionar y cierre.aprobar (SoD: quien pide no aprueba); periodos de la "
                      "propia empresa; auditado en app/services/cierre_de_periodos.py",
    "/api/v1/mis-datos-rgpd": "Autoservicio del interesado: el sujeto sale de la sesión, nunca del cuerpo; solo lo "
                              "propio; la tramitación sigue en /api/v1/gdpr (ABAC gdpr)",
    # Autenticación: ABAC evalúa a un usuario ya autenticado, no puede gobernar el
    # propio flujo de login.
    "/api/v1/auth":            "flujo de autenticación",
    # 16-11-2026: periodo libre de informes. Solo devuelve los límites de periodo
    # de la empresa de quien pregunta (get_current_user); no hay recurso de negocio.
    "/api/v1/periodo":         "límites de configuración del periodo de informes de la propia empresa; sin recurso de negocio",
    # 30-11-2026 (docs/seguridad/multitenant.md §5.1): empresa elegida de la sesión del superadmin.
    "/api/v1/plataforma":      "solo superadmin (require_superadmin), que ABAC no evalúa; rutas de la plataforma, "
                               "sin recurso de empresa; cada elección queda auditada con motivo",

    # Principal distinto: el portal de cliente autentica ClientUser, no User, y ABAC
    # se evalúa sobre atributos de User. Su aislamiento es por cliente/proyecto.
    "/api/v1/portal":          "principal ClientUser, no User",
    "/api/v1/portal-ai":       "principal ClientUser, no User",
    # 24-11-2026 (migración 214): grabación con consentimiento de las llamadas del portal. Prefijo
    # mixto: `/portal/*` lo usa el cliente (principal ClientUser) y el resto el operador con
    # capacidades clientes.llamar / clientes.gestionar; el servicio acota a la llamada y su empresa.
    "/api/v1/portal-call-recording": "mixto: cliente del portal (principal ClientUser) y operador con capacidades "
                                     "clientes.llamar/gestionar; acotado a la llamada y su empresa",

    # Colaboración: la membresía por canal/conversación ya es la fuente de verdad.
    # enforce_abac() además hace early-return para resource_type 'collaboration_*'.
    "/api/v1/collaboration":   "membresía por canal es la autoridad",

    # 14-12-2026 (PENDIENTE 75 y 76): lado del equipo del FDE y de los portales de servicio y de valor. Sin recurso
    # ABAC por ruta: cada ruta exige su capacidad (`requiere_capacidad`), las decisiones tienen SoD en el servicio
    # (quien redacta o crea no aprueba) y todo se acota por organización (TenantSession) y por cliente.
    "/api/v1/fde":                 "capacidades fde.trabajo/fde.gestionar; acotado por organización y cuenta; "
                                   "sin recurso ABAC por ruta",
    "/api/v1/formacion-portal":    "capacidad formacion.gestionar; aprobar con SoD (quien crea no aprueba); "
                                   "acotado por organización",
    "/api/v1/portal-alertas":      "capacidades portal.alertas.gestionar/aprobar con SoD (quien redacta no aprueba); "
                                   "acotado por organización",
    "/api/v1/portal-autoservicio": "capacidad clientes.gestionar; acotado por organización y cliente",
    "/api/v1/portal-valor":        "capacidad fde.trabajo; acotado por organización "
                                   "y cliente",

    # Sin usuario autenticado en la request: el middleware se salta la comprobación
    # cuando request.state.user es None, así que registrarlos no aportaría nada.
    # Revisión GRC 2026-11b: el prefijo es mixto. Sólo `/fire/{slug}` y
    # `/public/{token}` son públicos; la gestión exige admin (webhooks) o
    # admin/PM (formularios), la matriz GRC sí la gobierna, y borrar un
    # disparador llama a `enforce_abac("cab_webhook")`.
    "/api/v1/webhooks":        "disparo público firmado (/fire); gestión require_admin, sin recurso ABAC por ruta",
    "/api/v1/forms":           "envío público por token (/public); gestión require_admin_or_pm, sin recurso ABAC por ruta",
    "/api/v1/scim":            "token de máquina SCIM (RFC 7644)",
    "/api/v1/ws":              "WebSocket, autenticado por ticket en el handshake",

    # Metadatos y stubs: no hay recurso de negocio que gobernar.
    "/api/v1/translations":    "catálogo i18n",
    # /api/v1/docs, /api/v1/redoc y /api/v1/openapi.json se retiraron de esta
    # lista en la auditoría 2026-08: no son rutas del router de la aplicación
    # (FastAPI las monta aparte, y quedan deshabilitadas por entorno), así que
    # declararlas exentas de ABAC no describía nada real y hacía fallar el test
    # de prefijos obsoletos.
}
