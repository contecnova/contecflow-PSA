# Lo que queda por hacer en contecflow — lista única (24-12-2026)

Única fuente de TODO lo pendiente. Aquí **solo está lo que falta**: al cerrar un punto se quita su fila y lo hecho queda
en el [CHANGELOG](../../CHANGELOG.md), en el documento del módulo y en el historial de git (la lista completa con lo ya
hecho, hasta el commit `7cc22faf`). Los números no se reutilizan: el siguiente libre es el **167**. Las decisiones del
usuario están en [`docs/DECISIONES.md`](../DECISIONES.md). Regla: **lo que no está completo y probado no está hecho**.

Esfuerzo: S < 1 h · M 1–3 h · L 3–8 h · días = jornadas de ~8 h. «—»: depende de otros o no está estimado.

## 1. Solo puede hacerlo el usuario u otra persona

| # | Tarea | Qué falta | Impacto | Esfuerzo |
|---|---|---|---|---|
| 1 | Secretos del historial de GitHub | Cambiar los que estuvieron en el `.env` subido | Crítico | S |
| 160 | Actualizaciones desde Configuración | `gh auth login` para subir la primera versión; nombrar un segundo superadmin; repositorio en privado con `ACTUALIZACIONES_TOKEN` | Alto | S |
| 5 | Comprobaciones a mano | Certificaciones desde la pantalla; «Mi cuaderno» en Docker (también tras el arreglo del 66) | Alto | S |
| 126 | Pasada UAT manual | Hacerla y anotarla una persona | Alto | 1–3 días |
| 47 | Integraciones con cuentas reales | Probarlas con credenciales ([lista](../integraciones/INTEGRACIONES_SIN_CREDENCIALES.md)) | Alto | días, según cuentas |
| 85 | Facturas rectificativas | Probar con cuentas reales de Xero y QuickBooks; que la asesoría confirme la validez fiscal | Alto | — |
| 45 | «Del ticket al PR» con GitLab | Probar contra gitlab.com con un token real | Medio | S |
| 142 | Manual en inglés y chino | Que lo revise una persona nativa (antes también en el 82) | Medio | 1–3 días |
| 83 | `setup.sh` en Mac | Probarlo en un Mac real | Medio | S |
| 145 | Registro de controles GRC | Revisión anual por el responsable de cumplimiento; añadir ISO 27001 y SOC 2 solo cuando los documentos los citen | Medio | — |

## 2. Falta una decisión del usuario

| # | Tarea | Qué falta | Impacto | Esfuerzo |
|---|---|---|---|---|
| 35 | Estados propios de tarea | `tasks.status` es una lista cerrada: un estado propio sale como columna del tablero, pero no se puede asignar. Decidir si se admiten | Medio | — |
| 119 | Gunicorn con `--preload` | Medido en el 127: 1,11 GB con 4 workers, frente a 2,75 GB. Decidir si pasa a ser el servidor por defecto (hoy, uvicorn) | Alto | S |
| 137 | 13 funciones que parecen sin uso | Decidir si se borran: tocan seguridad, empresa o reglas de negocio. `network._ip_is_disallowed`, `ai_chat._check_rate_limit`, `cadena_auditoria.clave_heredada_en_base64`, `contexto_de_tenant.declarar_trabajo_de_sistema` y `retirar_trabajo_de_sistema`, `cierre_de_periodos.esta_cerrado`, `sla_service.advisory_lock_key`, `documentos.permisos.puede_administrar_politicas`, `recertificacion.pendientes_de`, `procesos_de_modulo.procesos_de`, `kb_calidad.pasada_diaria_job` (las dos de `absence_service` ya se quitaron en el 129) | Medio | S |
| 133 | Conectores HubSpot, Zendesk y ServiceNow | Decidir si se programan. Hoy están escondidos por código; sus filas siguen en la base | Medio | — |

## 3. Medir y probar en condiciones reales

| # | Tarea | Qué falta | Impacto | Esfuerzo |
|---|---|---|---|---|
| 101 | Control de admisión (503 rápido) | Repetir la carga de 60 concurrentes y medir el p95 | Crítico | S |
| 100 | Tiempos límite de la base | Medir con carga | Crítico | S |
| 53 | Sistema de actualizaciones | Prueba en un servidor real con dos versiones publicadas; el servicio `vigilar` en Windows | Alto | L |
| 54 | Seguridad de la plataforma | KMS real; recuperación ante desastre en infraestructura real; escaneo ZAP autenticado; las 3 alertas medias de la CSP y 2 bajas (CAPA) | Alto | — |
| 164 | `setup demo` en una red lenta | Repetir una demo completa con el orden nuevo (hasta ahora, solo con tests; con `setup start` ya se recuperó solo de un corte de red real el 24-12-2026). En cada equipo que construyó antes del 24-12-2026, borrar las imágenes viejas: pueden llevar copias de la base dentro | Alto | M |
| 121 | Antivirus en las subidas | Probar con clamd real en Docker (EICAR por cada pantalla, UAT-SEG-163/164); que en el portal el bloqueo quede siempre en la auditoría | Alto | M |
| 118 | PgBouncer | Medir con carga y con réplicas tras un balanceador (también lo que quedó del 127); decidir entonces si va activado | Alto | L |
| 128 | Candado de la cadena de auditoría | Medir con carga con escrituras (10 % de la mezcla) | Alto | M |
| 74 | Suite de PostgreSQL con la demo | Pasarla completa con `--con-siembra-demo` | Medio | L |
| 130 | Redis de caché y exportador de PostgreSQL | Con el stack levantado, comprobar que la caché va a `redis-cache` y que se aplican los topes del exportador | Medio | S |
| 143 | Móvil | `python scripts/e2e.py --movil` y corregir lo que salga a 360 px | Medio | L |
| 148 | Tablas particionadas | Medir con la demo ×10 | Medio | M |
| 140 | Clave de cifrado separada | Ejecutar `scripts/recifrar_campos.py --aplicar` en cada instalación tras actualizar | Medio | S |

## 4. Código

| # | Tarea | Qué falta | Impacto | Esfuerzo |
|---|---|---|---|---|
| 105 | Dinero en `Decimal` | Siguen en `float`: gastos, presupuestos, contratos, hitos, subcontratas, proveedores, rentabilidad, EVM y tipos de cambio; decimales por moneda en facturas | Crítico | > 3 días |
| 66 | Pruebas de migraciones | Que no puedan ejecutarse contra la base en uso (si se les niega `CREATE DATABASE`, van a la viva) | Alto | M |
| 117 | Tareas de envío (correo, webhook) | Revisar una a una que repetirlas no envíe dos veces | Alto | 1 día |
| 120 | Coste fijo por petición | `CSRFMiddleware` y el límite de slowapi siguen en `BaseHTTPMiddleware`; medir la ganancia | Alto | L |
| 123 | Listados con tope | 26 consultas se cortan sin avisar a la persona (solo al log) | Alto | 1–3 días |
| 124 | `except` que solo registran en debug | Los 4 de `app/main.py` y 246 con otras sentencias, sin revisar uno a uno | Alto | 1–3 días |
| 122 | Plazos escritos en el código | 192 `timedelta` de calendario e informes; se dejaron a propósito, pasar a ajuste solo si hace falta | Bajo | — |
| 41 | Motor analítico | Llamada por lotes de un panel y caché del resultado | Medio | 1–2 días |
| 60 | Tareas | `Task.imputations` y `Task.comments` se cargan siempre (`selectin`) | Medio | L |
| 163 | `pillow` 13.0.0 (CVE-2026-137940) | Subirla cuando salga la versión corregida | Medio | S |
| 135 | WebSocket de documentos | `_doc_redis_subscriber` (`ws.py`) aún no se reinicia solo | Medio | S |
| 138 | Listas completas | `todasLasPaginas` en usuarios, ausencias y clientes; `TaskSelect` con búsqueda en servidor (~15 llamadas reciben solo 500 tareas); Kanban y Gantt por proyecto, hasta 500 | Medio | 1–3 días |
| 139 | Contadores en vivo | Los `UPDATE` masivos («marcar todo leído») no avisan a otras pestañas; sigue el bucle de 15 s de `ws.py`; `AlertsDrawer` y el chat abiertos siguen sondeando | Medio | L |
| 141 | Límites de peticiones | Valor por empresa (hoy, solo por entorno) | Medio | L |
| 144 | Menú por rol | Elegir «Lo esencial» en «Personalizar menú» y en «Menú por defecto» | Medio | L |
| 149 | Esquema de respuesta | 3.154 rutas sin `response_model`; 9 con paginación antigua | Medio | > 3 días |
| 73 | Formularios | Filas de lista editable sin etiqueta; `InvoicesPage` y `SeccionUsuariosYRoles` siguen en la lista de permitidas; prueba visual | Medio | 1 día |
| 75 | FDE ([§7](../FDE.md)) | Búsqueda de activos en Nexus; `DocumentosDeFicha` para despliegues; elegir el artículo del runbook en la ficha; desplegable de integraciones sin `integraciones.ver` | Medio | 1–2 días |
| 129 | Divisas | `profitability_service.get_fx_rate` sigue como envoltorio con caché propia (13 llamadores) | Bajo | M |
| 152 | Datos de demo | Repasarlos | Bajo | M |
| 154 | Listas virtualizadas | El Gantt pinta todas sus filas; Excel exporta solo lo pintado | Bajo | 1 día |
| 156 | Imports y tests | 1.487 imports dentro de funciones sin motivo anotado; ordenar los tests por módulo | Bajo | > 3 días |
