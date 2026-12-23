# contecflow PSA

**contecflow** es una plataforma multiempresa de *Professional Services Automation* (PSA) e ITSM: proyectos y entrega, tiempo y recursos, CRM y finanzas, Service Desk (incidencias, peticiones, problemas, cambios, CMDB, activos, SLA/OLA/UC), BI e inteligencia artificial, portales para clientes y proveedores, y administración de varias empresas en una sola instalación, con auditoría y cumplimiento (GRC) de serie.

Este README es la **entrada**: qué es, cómo arrancarlo en cinco minutos y dónde está cada cosa. La documentación completa:

- **[Guía de implantación y operación](docs/GUIA_DE_IMPLANTACION.md)** (§1-§16), para quien instala, configura, opera y mantiene la plataforma.
- **[Manual funcional](docs/MANUAL_FUNCIONAL.md)** (§17-§44), para usuarios finales y responsables de cada área, con roles y capacidades, glosario y preguntas frecuentes. Dentro de la aplicación, en `/ayuda`.

Todo lo que aquí se describe está comprobado en el código. Las referencias largas (lista completa de ajustes, manuales detallados por módulo) están en `docs/` y se enlazan desde cada sección; el [índice de la documentación](#45-índice-de-la-documentación) las reúne.

| Dato | Valor |
|---|---|
| Backend | Python, FastAPI, SQLAlchemy, Alembic, Celery + Redis |
| Frontend | React + TypeScript + Vite |
| Base de datos | PostgreSQL (producción, con RLS) o SQLite (desarrollo) |
| Migraciones | 207 revisiones en una sola cadena; cabeza `260_ip_de_accesos_externos` (medida el 01-12-2026 con `ScriptDirectory.walk_revisions`) |
| Idiomas | Aplicación: español, inglés y chino. Portal de clientes: más idiomas (ver [§17](docs/MANUAL_FUNCIONAL.md#17-primeros-pasos-entrar-navegar-menú-e-idiomas)) |
| Arranque | `setup.bat` (Windows) y `setup.sh` (Linux/macOS), también todo en Docker con observabilidad |

## Cómo leer este manual

- **Vas a instalarlo**: [Inicio rápido](#inicio-rápido) → [§2 Requisitos](docs/GUIA_DE_IMPLANTACION.md#2-requisitos) → [§3 Instalación](docs/GUIA_DE_IMPLANTACION.md#3-instalación-y-arranque-setupsh-y-setupbat) → [§6 Configuración](docs/GUIA_DE_IMPLANTACION.md#6-configuración-y-variables-de-entorno).
- **Vas a ponerlo en producción**: [§12 Despliegue en producción](docs/GUIA_DE_IMPLANTACION.md#12-despliegue-en-producción) (lista de comprobación), [§8 Seguridad](docs/GUIA_DE_IMPLANTACION.md#8-seguridad), [§10 Copias](docs/GUIA_DE_IMPLANTACION.md#10-copias-de-seguridad-y-restauración) y [§13 Monitorización](docs/GUIA_DE_IMPLANTACION.md#13-monitorización-y-tareas-programadas).
- **Vas a usarlo**: empieza por [§17 Primeros pasos](docs/MANUAL_FUNCIONAL.md#17-primeros-pasos-entrar-navegar-menú-e-idiomas) y ve al módulo que te toque. Si no ves una pantalla, mira [§42 Roles y capacidades](docs/MANUAL_FUNCIONAL.md#42-roles-y-capacidades).
- **Algo falla**: [§14 Resolución de problemas](docs/GUIA_DE_IMPLANTACION.md#14-resolución-de-problemas) y [§44 Preguntas frecuentes](docs/MANUAL_FUNCIONAL.md#44-preguntas-frecuentes).

Convenciones: las pantallas se nombran como aparecen en español y con su ruta (`/service-desk`); las variables de entorno y ajustes en `MAYÚSCULAS`; las capacidades como `sd.ver`.

## Índice

- [Inicio rápido](#inicio-rápido)
- [Cómo leer este manual](#cómo-leer-este-manual)
- **Parte A — Implantación y configuración**
  - [1. Qué es contecflow y cómo está construido](docs/GUIA_DE_IMPLANTACION.md#1-qué-es-contecflow-y-cómo-está-construido)
  - [2. Requisitos](docs/GUIA_DE_IMPLANTACION.md#2-requisitos)
  - [3. Instalación y arranque (setup.sh y setup.bat)](docs/GUIA_DE_IMPLANTACION.md#3-instalación-y-arranque-setupsh-y-setupbat)
  - [4. Docker y observabilidad](docs/GUIA_DE_IMPLANTACION.md#4-docker-y-observabilidad)
  - [5. Base de datos y migraciones](docs/GUIA_DE_IMPLANTACION.md#5-base-de-datos-y-migraciones)
  - [6. Configuración y variables de entorno](docs/GUIA_DE_IMPLANTACION.md#6-configuración-y-variables-de-entorno)
  - [7. Multiempresa y aislamiento de datos](docs/GUIA_DE_IMPLANTACION.md#7-multiempresa-y-aislamiento-de-datos)
  - [8. Seguridad](docs/GUIA_DE_IMPLANTACION.md#8-seguridad)
  - [9. Integraciones y pruebas de conexión](docs/GUIA_DE_IMPLANTACION.md#9-integraciones-y-pruebas-de-conexión)
  - [10. Copias de seguridad y restauración](docs/GUIA_DE_IMPLANTACION.md#10-copias-de-seguridad-y-restauración)
  - [11. Actualizar a una versión nueva](docs/GUIA_DE_IMPLANTACION.md#11-actualizar-a-una-versión-nueva)
  - [12. Despliegue en producción](docs/GUIA_DE_IMPLANTACION.md#12-despliegue-en-producción)
    - [12.5 Versiones del producto: revisión independiente, SBOM y firma](docs/GUIA_DE_IMPLANTACION.md#125-versiones-del-producto-revisión-independiente-sbom-y-firma)
  - [13. Monitorización y tareas programadas](docs/GUIA_DE_IMPLANTACION.md#13-monitorización-y-tareas-programadas)
  - [14. Resolución de problemas](docs/GUIA_DE_IMPLANTACION.md#14-resolución-de-problemas)
  - [15. GRC: auditoría, retención, RGPD y cumplimiento](docs/GUIA_DE_IMPLANTACION.md#15-grc-auditoría-retención-rgpd-y-cumplimiento)
    - [15.11 Todo módulo con su proceso BPM y su GRC (vigilantes)](docs/GUIA_DE_IMPLANTACION.md#1511-todo-módulo-con-su-proceso-bpm-y-su-grc-vigilantes)
  - [16. Desarrollo](docs/GUIA_DE_IMPLANTACION.md#16-desarrollo)
- **Parte B — Uso de la aplicación**
  - [17. Primeros pasos: entrar, navegar, menú e idiomas](docs/MANUAL_FUNCIONAL.md#17-primeros-pasos-entrar-navegar-menú-e-idiomas)
  - [18. Mi trabajo y Mi día](docs/MANUAL_FUNCIONAL.md#18-mi-trabajo-y-mi-día)
    - [18.5 Documentos (gestor documental: explorador, ficha, papelera, preguntar con cita)](docs/MANUAL_FUNCIONAL.md#185-documentos)
  - [19. Mi cuaderno](docs/MANUAL_FUNCIONAL.md#19-mi-cuaderno)
  - [20. Proyectos y planificación](docs/MANUAL_FUNCIONAL.md#20-proyectos-y-planificación)
  - [21. Imputaciones y partes de horas](docs/MANUAL_FUNCIONAL.md#21-imputaciones-y-partes-de-horas)
  - [22. Ausencias](docs/MANUAL_FUNCIONAL.md#22-ausencias)
  - [23. Personas y recursos](docs/MANUAL_FUNCIONAL.md#23-personas-y-recursos)
  - [24. Service Desk](docs/MANUAL_FUNCIONAL.md#24-service-desk)
  - [25. CMDB, software y vulnerabilidades](docs/MANUAL_FUNCIONAL.md#25-cmdb-software-y-vulnerabilidades)
  - [26. Licencias y activos (ALM)](docs/MANUAL_FUNCIONAL.md#26-licencias-y-activos-alm)
  - [27. Clientes, CRM y pipeline](docs/MANUAL_FUNCIONAL.md#27-clientes-crm-y-pipeline)
  - [28. Clientes internos](docs/MANUAL_FUNCIONAL.md#28-clientes-internos)
  - [29. Portal de clientes](docs/MANUAL_FUNCIONAL.md#29-portal-de-clientes)
  - [30. Proveedores y portal de proveedores](docs/MANUAL_FUNCIONAL.md#30-proveedores-y-portal-de-proveedores)
  - [31. Flujo de demanda](docs/MANUAL_FUNCIONAL.md#31-flujo-de-demanda)
  - [32. Finanzas: facturación, gastos, rentabilidad y presupuestos](docs/MANUAL_FUNCIONAL.md#32-finanzas-facturación-gastos-rentabilidad-y-presupuestos)
  - [33. BI y analítica](docs/MANUAL_FUNCIONAL.md#33-bi-y-analítica)
    - [33.10 Motor analítico: preguntar a los datos, métricas y capa semántica](docs/MANUAL_FUNCIONAL.md#3310-motor-analítico-preguntar-a-los-datos-métricas-y-capa-semántica)
  - [34. BPM: procesos](docs/MANUAL_FUNCIONAL.md#34-bpm-procesos)
    - [34.1 Flujos de otros editores en el BPM](docs/MANUAL_FUNCIONAL.md#341-flujos-de-otros-editores-en-el-bpm)
  - [35. Automatizaciones](docs/MANUAL_FUNCIONAL.md#35-automatizaciones)
  - [36. Aprobaciones](docs/MANUAL_FUNCIONAL.md#36-aprobaciones)
  - [37. Colaboración: chat, llamadas y reuniones](docs/MANUAL_FUNCIONAL.md#37-colaboración-chat-llamadas-y-reuniones)
  - [38. Inteligencia artificial](docs/MANUAL_FUNCIONAL.md#38-inteligencia-artificial)
  - [39. MCP: agentes de código externos](docs/MANUAL_FUNCIONAL.md#39-mcp-agentes-de-código-externos)
  - [40. Del ticket al PR](docs/MANUAL_FUNCIONAL.md#40-del-ticket-al-pr)
  - [41. Configuración: mapa de secciones](docs/MANUAL_FUNCIONAL.md#41-configuración-mapa-de-secciones)
- **Común**
  - [42. Roles y capacidades](docs/MANUAL_FUNCIONAL.md#42-roles-y-capacidades)
  - [43. Glosario](docs/MANUAL_FUNCIONAL.md#43-glosario)
  - [44. Preguntas frecuentes](docs/MANUAL_FUNCIONAL.md#44-preguntas-frecuentes)
  - [45. Índice de la documentación](#45-índice-de-la-documentación)

## Inicio rápido

Desde el 02-12-2026 el setup levanta **todo en Docker, igual que en producción** (PostgreSQL, Redis,
almacén S3, migraciones, API, worker, beat, web y observabilidad), con controles previos del equipo,
copias y actualización. Necesita Docker Desktop (en Windows, si falta, el setup lo instala con winget).

```bash
./setup.sh install     # Linux / macOS (o Git Bash): controles, construye y arranca; base vacía: pregunta demo/clean
./setup.sh demo        # base NUEVA desde cero (copia previa de la actual) + demo de 10 años
./setup.sh clean       # borra todos los datos salvo el usuario admin (sin copia previa)
./setup.sh start       # arranques siguientes (conserva la base)
./setup.sh stop        # para los contenedores (conserva los datos)
./setup.sh update      # git pull, copia previa, imágenes nuevas, migraciones y salud
./setup.sh status | check | backup | restore <carpeta>
```

```bat
rem Windows, en la carpeta del repositorio (en PowerShell: .\setup.bat demo)
setup.bat install
setup.bat start
setup.bat stop
setup.bat update
```

**Modo programador** (`setup dev ...`): la API y la web corren en el equipo con recarga en caliente
para programar; PostgreSQL y Redis siguen en Docker (ya no hay SQLite). Mismos subcomandos:
`setup dev install|demo|clean|start|stop|update|backup|restore`. No es «la versión de pruebas»: las
pruebas y la demo van con el stack Docker.

| Qué | URL con `setup dev` | URL con el stack Docker (por defecto) |
|---|---|---|
| Aplicación web | <http://localhost:3000> | <http://localhost:8080> |
| API | <http://localhost:8000/api/v1> | <http://localhost:8080/api/v1> (por nginx) |
| Documentación OpenAPI | <http://localhost:8000/api/v1/docs> | <http://localhost:8080/api/v1/docs> |
| Portal de clientes | <http://localhost:3000/portal> | <http://localhost:8080/portal> |

**Primer acceso.** Usuario `admin` (o su correo, `admin@company.com`) con la contraseña `SUPERADMIN_PASSWORD` del `.env`. El setup la genera al azar si falta o es débil, y la semilla la vuelve a aplicar al superadmin en cada ejecución. Los demás usuarios demo (`ana.torres`, `luis.vega`, `rrhh`…) entran con `DEFAULT_USER_PASSWORD`. El resumen final del setup muestra la de cada usuario (la de `admin` es `SUPERADMIN_PASSWORD`) y solo de los que existen; fuera de `development`/`test` no imprime contraseñas (detalle en [3.9](docs/GUIA_DE_IMPLANTACION.md#39-primer-acceso-y-usuarios-demo)). La documentación OpenAPI no se publica con `ENVIRONMENT=production` salvo `EXPOSE_API_DOCS=1`.

---

## 45. Índice de la documentación

Este README es la guía principal. Los documentos siguientes amplían una parte concreta; cada uno se enlaza desde su sección.

**Estado, decisiones y auditoría**

| Documento | Para qué sirve |
|---|---|
| [docs/auditoria/PENDIENTE.md](docs/auditoria/PENDIENTE.md) | Lista única y priorizada de todo lo que queda por hacer. |
| [docs/DECISIONES.md](docs/DECISIONES.md) | Decisiones del usuario y especificaciones aprobadas (reglas de trabajo, producto, Certificaciones, actualizaciones, gestor documental). |
| [docs/auditoria/LINEA_BASE_AUDITORIA.md](docs/auditoria/LINEA_BASE_AUDITORIA.md) | Línea base medida para la auditoría final: mapa de páginas y rutas, código muerto, valores fijos y GRC frente al código. |
| [docs/INVENTARIO_GRC_BPM.md](docs/INVENTARIO_GRC_BPM.md) | Inventario de módulos frente a su GRC y su BPM (30-11-2026). |
| [docs/grc/REGISTRO_DE_CONTROLES.md](docs/grc/REGISTRO_DE_CONTROLES.md) | Registro auditable de controles GRC (dueño, frecuencia, evidencia); el inventario es el diario por cambio. |

**Implantación y operación**

| Documento | Para qué sirve |
|---|---|
| [docs/REFERENCIA_DE_AJUSTES.md](docs/REFERENCIA_DE_AJUSTES.md) | Lista completa de variables de entorno (`Settings`) y de ajustes en vivo, con su valor por defecto. La comprueba `tests/test_readme_ajustes_completo.py`. |
| [docs/DESPLIEGUE.md](docs/DESPLIEGUE.md) | Despliegue de un entorno nuevo y actualización de uno existente, paso a paso. |
| [docs/OBSERVABILIDAD.md](docs/OBSERVABILIDAD.md) | Prometheus, Alertmanager, Grafana, métricas por empresa y alertas. |
| [docs/WORKER_TASKS.md](docs/WORKER_TASKS.md) | Tareas programadas del worker (Celery beat) una a una. |
| [docs/CONFIGURACION.md](docs/CONFIGURACION.md) | Pantalla de Configuración: grupos, secciones y menú por defecto. |
| [CHANGELOG.md](CHANGELOG.md) | Cambios por versión. |

**Seguridad e integraciones**

| Documento | Para qué sirve |
|---|---|
| [docs/seguridad/politicas_de_cuenta.md](docs/seguridad/politicas_de_cuenta.md) | Contraseñas, bloqueo, MFA, sesiones, restricciones por IP, restablecimiento. |
| [docs/seguridad/entrada_y_salida.md](docs/seguridad/entrada_y_salida.md) | Subidas de ficheros, salidas de red (SSRF), correo con IP fijada. |
| [docs/seguridad/multitenant.md](docs/seguridad/multitenant.md) | Aislamiento entre empresas: las 16 capas, guardianes, tabla de lo revisado el 29-11-2026, lo que queda abierto (decisiones de producto) y los cierres de la migración 217. |
| [docs/seguridad/rutas_anonimas.md](docs/seguridad/rutas_anonimas.md) | Rutas sin sesión y cómo fijan el contexto de empresa. |
| [docs/seguridad/empresa_obligatoria.md](docs/seguridad/empresa_obligatoria.md) | Empresa obligatoria en todas las filas: excepciones, deducción, migración 208 y procesos de fondo. |
| [docs/seguridad/guardas_por_capacidad.md](docs/seguridad/guardas_por_capacidad.md) | Qué capacidad exige cada ruta de la API. |
| [docs/seguridad/ip_de_accesos_externos.md](docs/seguridad/ip_de_accesos_externos.md) | IP de las consultas de los auditores externos por enlace: fuera de la cadena de auditoría, base legal, plazo, supresión y ficha para el registro de tratamientos (migración 260). |
| [docs/seguridad/avisos_de_seguridad.md](docs/seguridad/avisos_de_seguridad.md) | Registro público de los avisos de seguridad del producto (ver SECURITY.md). |
| [docs/seguridad/mapa_de_acceso.md](docs/seguridad/mapa_de_acceso.md) | Mapa de autenticación, empresa activa y autorización: de la petición a los datos. |
| [docs/integraciones/pruebas_de_conexion.md](docs/integraciones/pruebas_de_conexion.md) | Qué comprueba cada botón de prueba de conexión. |
| [docs/integraciones/MCP.md](docs/integraciones/MCP.md) | Servidor MCP para agentes de código. |
| [docs/integraciones/TICKET_A_PR.md](docs/integraciones/TICKET_A_PR.md) | «Del ticket al PR»: diseño, seguridad y límites. |

**Manuales por módulo**

| Documento | Módulo |
|---|---|
| [docs/SERVICE_DESK.md](docs/SERVICE_DESK.md) | Service Desk (manual detallado). |
| [docs/CMDB_SOFTWARE_Y_VULNERABILIDADES.md](docs/CMDB_SOFTWARE_Y_VULNERABILIDADES.md) | CMDB, software, vulnerabilidades e índice de riesgo. |
| [docs/CLIENTES_INTERNOS.md](docs/CLIENTES_INTERNOS.md) | Clientes internos, showback y chargeback. |
| [docs/PROVEEDORES_Y_EXTERNALIZACION.md](docs/PROVEEDORES_Y_EXTERNALIZACION.md) | Proveedores, externalización y portal del proveedor. |
| [docs/FLUJO_DE_DEMANDA.md](docs/FLUJO_DE_DEMANDA.md) | Flujo de demanda configurable. |
| [docs/PIPELINE_COMERCIAL.md](docs/PIPELINE_COMERCIAL.md) | Regla de cálculo de los totales del pipeline. |
| [docs/APPROVAL_ENGINE.md](docs/APPROVAL_ENGINE.md) | Motor de aprobaciones y motor de políticas. |
| [docs/BPM.md](docs/BPM.md) | BPM: motor de procesos. |
| [docs/CUADERNO.md](docs/CUADERNO.md) | Mi cuaderno. |
| [docs/ASISTENTE_DE_REUNIONES.md](docs/ASISTENTE_DE_REUNIONES.md) | Asistente de reuniones. |
| [docs/portal/CHAT_DEL_PORTAL.md](docs/portal/CHAT_DEL_PORTAL.md) | Chats del portal (formal, «Chat» y chat en vivo): funciones, llamadas solo desde el operador y GRC. |
| [docs/CERTIFICACIONES.md](docs/CERTIFICACIONES.md) | Certificaciones y cumplimiento continuo: manual técnico (modelo, API, capacidades, SoD, GRC, migraciones 212 y 213). |
| [docs/CERTIFICACIONES_CONTENIDO.md](docs/CERTIFICACIONES_CONTENIDO.md) | Contenido de Certificaciones: controles, correspondencias entre normas y plantillas. |
| [docs/AUDITORIAS.md](docs/AUDITORIAS.md) | Auditorías de todo tipo y motor de formularios común: manual técnico (modelo de datos, migración 225 desde Certificaciones, semillas, capacidades, GRC, BPM, F1: constructor de formularios, versiones, paridad Python/TS, biblioteca, bancos, norma y traducción; fases pendientes). |
| [docs/propuestas/AUDITORIAS.md](docs/propuestas/AUDITORIAS.md) | Inventario medido, decisiones D1–D14 y diseño del módulo de Auditorías. |
| [docs/MOTOR_ANALITICO.md](docs/MOTOR_ANALITICO.md) | Motor analítico: manual técnico (capa semántica, métricas certificadas, política del SQL, enrutado PostgreSQL y almacén DuckDB, recibos firmados, pregunta en lenguaje natural, pantallas, Nexus y MCP, BI consolidado, GRC y cierre F6). |
| [docs/propuestas/MOTOR_ANALITICO.md](docs/propuestas/MOTOR_ANALITICO.md) | Inventario medido, decisiones D1–D9 y diseño del motor analítico. |

**Desarrollo**

| Documento | Para qué sirve |
|---|---|
| [docs/GUIA_DE_DISENO.md](docs/GUIA_DE_DISENO.md) | Guía de diseño de la interfaz. |
| [frontend/src/components/ui/DESIGN_SYSTEM.md](frontend/src/components/ui/DESIGN_SYSTEM.md) | Kit de componentes del frontend y reglas de ESLint que lo imponen. |
| [frontend/kit-migracion-plan.md](frontend/kit-migracion-plan.md) | Plan generado por `frontend/scripts/kit_pendientes.mjs` (no se edita a mano). |
| [alembic/NAMING_CONVENTION.md](alembic/NAMING_CONVENTION.md) | Cómo nombrar migraciones y lista de revisiones destructivas (la comprueba un test). |
| [.github/agents/nexus.agent.md](.github/agents/nexus.agent.md) | Instrucciones del agente «Nexus» para asistentes de código. |
