# Lo que queda por hacer en contecflow — lista única (24-12-2026)

Única fuente de TODO lo pendiente. Aquí **solo está lo que falta**: al cerrar un punto se quita su fila y lo hecho queda
en el [CHANGELOG](../../CHANGELOG.md), en el documento del módulo y en el historial de git (la lista completa con lo ya
hecho, hasta el commit `7cc22faf`). Los números no se reutilizan: el siguiente libre es el **278**. Las decisiones del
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
| 277 | Rentabilidad | En proyectos por horas, «Margen final» compara el ingreso de hoy con el coste al terminar: a medio proyecto sale peor de lo que es (`profitability_service.py`, `margin_at_completion`) | Medio | S |
| 156 | Imports y tests | 1.487 imports dentro de funciones sin motivo anotado; ordenar los tests por módulo | Bajo | > 3 días |

## 5. Auditoría completa del 24-12-2026

110 hallazgos, por impacto y esfuerzo (cerrados el 25-12-2026: 167 a 175 y 217). El número es el de la auditoría más 166. Aquí el esfuerzo es: S, unas horas; M, uno o
dos días; L, varios días.

| # | Área | Qué pasa | Dónde | Arreglo | Impacto | Esfuerzo |
|---|---|---|---|---|---|---|
| 177 | Seguridad | Cualquier empleado ve ingresos y costes de toda la empresa, y los presupuestos de las carteras. | `bi_intelligence.py:42`, `revenue.py`, `portfolio.py:38` | Exigir el permiso financiero en esas rutas | Alto | S |
| 178 | Dinero | Una imputación ya facturada se puede cambiar, rechazar o borrar (administrador, por API). | `imputation_service/alta.py:372`, `psa_flows.py:58` | Rechazar con «ya facturada», también a administradores | Alto | S |
| 179 | Dinero | Una hora borrada reaparece al facturar y luego impide crear la factura. | `psa_flows.py:330` | Filtrar las borradas en las dos consultas | Alto | S |
| 180 | Dinero | «Total facturado» suma borradores y anuladas. | `facturas.py:582`, `InvoicesPage.tsx:225` | Excluirlas | Alto | S |
| 181 | Dinero | El reconocimiento de ingresos cuenta horas borradas y no facturables. | `revenue_service.py`, `_recognize_over_time` | Añadir los dos filtros | Alto | S |
| 184 | Fiabilidad | La firma electrónica da error interno si no se configura Adobe, aunque no se use. Es la configuración de fábrica. | `comprobacion_de_produccion.py:80`, `esign_service.py:357` | Pedir la dirección de Adobe solo al usar Adobe | Alto | S |
| 195 | Uso | El buscador general abre la lista entera, no lo elegido. | `cab_service/busqueda.py:118,129,140` | Dirección con el identificador | Alto | S |
| 176 | Control interno | Un administrador puede aprobar, reembolsar y cambiar de importe su propio gasto (por API; no he visto pantalla que lo haga). | `expense_service.py:529` | Quitar estado y persona de esa edición; bloquear los ya aprobados | Alto | S-M |
| 182 | Datos personales | La misma persona abre y procesa una solicitud RGPD, aunque el manual dice que no. El borrado usa el mismo código (no ejecutado). | `cab_service/gdpr.py:319`; `admin-integraciones.md:96` | Misma comprobación al procesar y en BI, o corregir el manual | Alto | S-M |
| 189 | Fiabilidad | Ausencias iguales pedidas a la vez se aceptan todas, sin saldo. | `ausencias/solicitudes.py` | Bloquear por persona al pedir | Alto | S-M |
| 183 | Fiabilidad | Dos facturas creadas a la vez: una da error interno y se pierde lo escrito. | `facturas.py:215`, `numbering.py:78` | Reintentar sola cuando choquen | Alto | M |
| 185 | Dinero | El alta de facturas acepta cantidades negativas, IVA de −21 % o 500 %, sin líneas y vencimientos pasados. | `schemas/billing_reports.py:346` | Usar en el alta las mismas reglas que en la edición | Alto | M |
| 187 | Uso | El campo de fecha enseña una fecha y se guarda otra. Es el componente común; demostrado en Ausencias. | `SelectorDeFecha.tsx:166-177` | Avisar al formulario y bloquear el envío | Alto | M |
| 188 | Soporte | Quien abre un tique puede falsear su SLA: su comentario cuenta como primera respuesta y puede parar el reloj. | `comment_service.py:62`, `service_desk/tickets.py:396` | No contar los comentarios del solicitante; reservar la pausa a los agentes | Alto | M |
| 190 | Fiabilidad | Dos personas editan la misma tarea o proyecto y el último borra lo del primero sin aviso. La protección existe pero no actúa. | `task_service.py:367`, `project_service.py:489` | Declarar y enviar la versión; responder 409 | Alto | M |
| 191 | Uso | Cuando un administrador abre la matriz de permisos GRC, los empleados empiezan a recibir avisos de «sin permiso» en casi todas las pantallas. | `grc.py:120,134,279` | No sembrar la matriz al consultarla y corregir sus valores de fábrica | Alto | M |
| 193 | Uso | El tablero de Tareas muestra columnas vacías con cientos de tareas dentro (tope de 500; PENDIENTE 138). | `/tasks` | Cargar por columna | Alto | M |
| 194 | Uso | Los indicadores cuentan solo lo descargado: Riesgos 50 de 629, CMDB 500 de 624, Alertas 50 de 195. | Esas pantallas | Pedir el total al servidor | Alto | M |
| 197 | Dinero | Los totales de gastos suman monedas distintas (solo afecta con varias divisas). | `expense_service.py:383,464` | Convertir a la fecha del gasto | Alto | M |
| 192 | Dinero | Los paneles no cuadran: «Presupuesto consumido» 1.131 %, y la misma cifra cambia según la pantalla. | `dashboard_service.py:191`, `metrics/projects.py:103` | Una sola definición por cifra | Alto | S (el %), L (todo) |
| 196 | Uso | Los flujos de estado de tareas no funcionan: un estado propio no se puede asignar y las flechas no limitan nada. | `custom_fields_service.py:437`; `admin-proyectos.md:49-59` | Quitarlo ya del manual y luego decidir: hacerlo de verdad o retirarlo | Alto | S manual, L código |
| 186 | Uso | Si el servidor falla, 17 de 30 pantallas dicen que no hay datos («No tienes solicitudes pendientes», «Todavía no hay facturas»). | Varias; incumple `GUIA_DE_DISENO.md:39` | Estado de error común con «Reintentar» | Alto | L |
| 202 | Seguridad | Pillow 13.0.0 con una vulnerabilidad publicada (CVE-2026-137940; PENDIENTE 163). | Dependencias | Actualizar cuando haya versión corregida | Medio | S |
| 208 | Horas | Se pueden añadir horas a un parte ya enviado. | Alta de imputaciones | Mismo criterio que al editar | Medio | S |
| 211 | Dinero | El informe multimoneda omite los gastos reembolsados (solo por API). | `currency_rates.py:239` | Usar el estado correcto | Medio | S |
| 212 | Dinero | El control de presupuesto compara gastos sin convertir la moneda. | `presupuestos_seguir.py:541` | Convertir antes | Medio | S |
| 215 | Dinero | Registrar una factura de subcontrata con sus partes de horas falla siempre (ninguna pantalla lo usa). | `subcontratas.py:745-750` | Guardar la factura antes de enlazar | Medio | S |
| 216 | Dinero | «Marcar pagada» en subcontratas falla si falta la fecha de pago. | `SubcontractorsFicha.tsx:112,331` | Pedir o poner la fecha | Medio | S |
| 220 | Soporte | Pausar y reanudar un tique incumplido registra otro incumplimiento (si el vigilante pasa durante la pausa). | `sla_monitor_service.py` | Un incumplimiento por objetivo | Medio | S |
| 221 | Fiabilidad | Error interno en vez de un aviso cuando un código tiene formato no válido. | `fde/comun.py:61`; igual en `cmdb_zonas.py:57` y `bpmn_engine.py:625` (código) | Renombrar el parámetro | Medio | S |
| 225 | Accesibilidad | Todas las pestañas se titulan «Contecflow». | 103 de 103 rutas | Título por pantalla | Medio | S |
| 227 | Diseño | El texto de ejemplo parece un dato ya escrito (decisión del 24-11-2026; propongo revisarla). | `index.css:198` | Aclararlo | Medio | S |
| 228 | Uso | Pedir una ausencia muestra un error falso con fechas correctas y no confirma el éxito. | `FormularioDeAusencia.tsx:86-104` | Esperar a tener fechas y avisar al guardar | Medio | S |
| 230 | Diseño | Secciones de Configuración descolocadas al entrar directamente. | Catálogos, Fuentes de licencias, Plantillas de propuesta | Cargarla en cada sección | Medio | S |
| 234 | Manual | Dice que los jefes de proyecto configuran Jira, y a ellos les sale 403. | `admin-integraciones.md:9` | Corregir | Medio | S |
| 237 | Manual | Informes se contradice sobre si se guardan los filtros. | `informes.md:28` y `:93` | Borrar la línea 93 | Medio | S |
| 238 | Documentos | README, guía de implantación y `.env.example` proponen SQLite, que ya no funciona. | README:16, GUIA:409, `.env.example:31` | Quitarlo | Medio | S |
| 203 | Calidad | Cuatro pruebas automáticas fallan hoy en `main`: migraciones con volumen, direcciones validadas, API sin acceso a base y sin commits en la API. | `schemas/salidas.py:115`, `ai_governance.py:245`, `smart_catalog.py:168,186` | Corregirlas | Medio | S-M |
| 210 | Dinero | Con precios de más de dos decimales la línea no cuadra y el total cambia al volver a guardar. | `facturas.py`, `importe_de_linea` | Redondear el precio antes de calcular | Medio | S-M |
| 222 | Base de datos | Una instalación nueva carece de 3 reglas de unicidad que sí tiene una actualizada, y de 11 índices de búsqueda y una columna de texto. | `paridad_postgres.py:62-75` | Crear esas reglas también en instalaciones nuevas | Medio | S-M |
| 198 | Despliegue | Contenedores sin límite de memoria ni CPU, sin recorte de privilegios y sin rotación de registros. | `docker-compose.yml` | Añadirlas | Medio | M |
| 200 | Seguridad | Quien conozca un usuario puede dejarlo fuera 15 minutos, una y otra vez. | `auth_core.py:151`, `estado_efimero.py:194` | Desbloqueo por correo, o frenar en vez de bloquear | Medio | M |
| 201 | Seguridad | Las copias de seguridad se guardan sin cifrar, con permisos 664 igual que `.env`. Lo atenúa que `Documents` es privada. | `backups/`, `.env` | Cifrar las copias y poner 600 | Medio | M |
| 204 | Calidad | No hay comprobación automática al subir código, por eso esos fallos llegaron a `main`. | No existe `.github/workflows` | Pasar las pruebas en cada subida | Medio | M |
| 205 | Rendimiento | Tareas e Imputaciones se llevan casi el 70 % del tiempo de la base; la máquina llega a unas 26 peticiones por segundo. | Listas de tareas e imputaciones | No contar el total en cada página y revisar esas consultas | Medio | M |
| 206 | Rendimiento | El plan de riesgo de software tarda unos 19 s. | `/cmdb/software/risk/plan` | Precalcularlo | Medio | M |
| 213 | Dinero | Si se cobra una parte a mano y el cliente paga el total por Stripe, el exceso no consta. | `payments_service.py:137-153` | Anotar lo recibido y abrir una incidencia | Medio | M |
| 214 | Dinero | Facturas de proveedor negativas, con IVA negativo o repetidas. | `create_sub_invoice` | Validar e impedir repetidas | Medio | M |
| 218 | Datos | Proyectos, tareas, contratos y oportunidades aceptan datos imposibles. La web filtra una parte. | Esquemas de entrada | Validar en el servidor | Medio | M |
| 219 | Soporte | Cerrar un tique sin resolverlo no deja fecha de resolución; un estado desconocido da 500. | `PATCH /sd/tickets/{id}` | Reglas de cambio de estado | Medio | M |
| 223 | Uso | Los indicadores muestran 0 mientras cargan. | Contratos, Pipeline, Recursos y otras | Estado de carga | Medio | M |
| 224 | Diseño | Ingreso y coste salen casi del mismo color. | Rentabilidad, Oracle, Calendario | Paleta propia para gráficos | Medio | M |
| 226 | Accesibilidad | Hay textos con menos contraste del recomendado (AA), aunque la guía dice lo contrario. | Varias | Ajustar colores | Medio | M |
| 229 | Uso | Se pierde lo escrito al salir de Imputar, o con «Atrás» en Nueva tarea. | `useCambiosSinGuardar.ts`, `ImputarPage.tsx` | Preguntar antes de salir | Medio | M |
| 231 | Uso | Textos en inglés o claves técnicas en la interfaz en castellano. | `integration_credentials_service.py:55`, matriz GRC, `es.mjs:9624` | Traducir | Medio | M |
| 232 | Accesibilidad | Desplegables y botones sin nombre, y foco inicial en «Cerrar». | Facturas, Aprobaciones, diálogos | Etiquetarlos | Medio | M |
| 235 | Manual | En 12 pantallas «Ayuda» lleva a la portada para parte de los usuarios. | Entre ellas `/raci` y `/settings/elevaciones` | Alinear permisos de página y pantalla | Medio | M |
| 236 | Manual | Unas 35 de las 105 capturas en castellano son pantallas vacías. | `frontend/public/manual/es` | Rehacerlas con datos | Medio | M |
| 199 | Seguridad | La separación entre empresas en la base se abre si falta el contexto: sin él se ve todo. Es así por diseño y no he encontrado ninguna fuga por la API. | `app/db/rls.py:22-25` | Que sin contexto no se vea nada, con un rol aparte para las tareas globales | Medio | L |
| 207 | Rendimiento | Primera visita de 1.111 KB (436 KB, el idioma) y listas de hasta 40.417 elementos. | Configuración › Documentos, Habilidades, CMDB | Partir el idioma y pintar solo lo visible | Medio | L |
| 209 | Dinero | Borrar un borrador deja un hueco en la numeración de facturas. Consúltalo con la asesoría: no he comprobado la norma. | `facturas.py`, `create_invoice` | Número definitivo solo al emitir | Medio | L |
| 233 | Uso | En móvil y tableta la cabecera ocupa casi toda la pantalla (móvil: PENDIENTE 143). | Todas | Cabecera compacta | Medio | L |
| 239 | Fiabilidad | Desactivar el segundo factor sin código da error interno (no desactiva nada). | `auth_mfa.py:319` | Validar vacío | Bajo | S |
| 240 | Seguridad | Se confía en cualquier equipo de la red interna como intermediario. | `docker-compose.yml:421` | Limitar a la red de nginx | Bajo | S |
| 241 | Seguridad | El canal en vivo no comprueba el origen. No es explotable: exige un pase de un solo uso. | `ws.py:430` | Comprobarlo | Bajo | S |
| 242 | Seguridad | Hay contraseñas antiguas en el historial de git. Ninguna coincide con las de este equipo; las de otras máquinas no las sé. | Historial, 15-09 a 25-11 | Confirmar que se cambiaron en las otras máquinas | Bajo | S |
| 243 | Despliegue | Imágenes base con etiqueta que cambia sola, y el instalador no avisa si Docker apunta a otro contexto (te pasó hoy). | Dockerfiles, `setup.sh` | Fijar versiones y avisar | Bajo | S |
| 244 | Fiabilidad | 26 filtros fuera de rango dan error interno en 17 rutas. | Año, mes, límite | Poner rangos | Bajo | S |
| 245 | Fiabilidad | Un tique con prioridad no válida da error interno (por API). | `sla_service.py:536` | Validar la lista | Bajo | S |
| 246 | Horas | Horas vacías dan error interno; 0,001 h se guarda como 0. | `consultas_y_edicion.py:74` | Validar | Bajo | S |
| 247 | Datos | El registro de correos y los modelos de predicción fallan con los datos de la demo. | `correo.py:256`, `ml_trainer.py:539` | Corregir la demo y tolerar una fila mala | Bajo | S |
| 248 | Control interno | Borrar un borrador deja su aprobación pendiente en la bandeja. | `borrar_factura` | Cerrarla al borrar | Bajo | S |
| 250 | Datos | Gastos con moneda o fecha imposibles. | Alta de gastos | Validar | Bajo | S |
| 252 | Control interno | Varias reaperturas de mes a la vez: solo entra una y las demás dan un mensaje confuso. | `cierre_de_periodos.py:127` | Usar el numerador común | Bajo | S |
| 253 | Dinero | Los traspasos de presupuesto ganan o pierden céntimos. | `presupuestos_seguir.py` | Ajustar el último mes | Bajo | S |
| 254 | Base de datos | 23 migraciones no se deshacen (18 lo explican). | Migraciones | Explicar las 5 restantes | Bajo | S |
| 255 | Integraciones | Los avisos salientes no llevan identificador de entrega. | `entrega_de_webhooks.py` | Añadirlo | Bajo | S |
| 265 | Calidad | Dos pruebas fallan a veces. Una apunta a un caso real: dos personas en lista de espera a la misma hora se ordenan al azar. | `cupos.py:446`, `test_consultas_por_peticion` | Desempate fijo | Bajo | S |
| 266 | Diseño | Rutas de navegación en inglés (5), cifras pegadas al borde y filtros de fecha demasiado anchos. | `Layout.tsx:543`, Rentabilidad, Hojas de horas | Ajustes menores | Bajo | S |
| 268 | Accesibilidad | Contraste justo en el tema claro. | Temas | Ajustar | Bajo | S |
| 269 | Uso | Algunas pantallas piden datos sin permiso y salta un aviso. | Estado del sistema, ficha de tique | No pedirlos | Bajo | S |
| 270 | Documentos | README y guía dicen 207 migraciones y la 260 como última; son 261 y 386. | README:18, GUIA:427 | Actualizar o generar | Bajo | S |
| 271 | Documentos | El README enlaza una página de API que en producción no existe. | README | Aclararlo | Bajo | S |
| 272 | Documentos | Faltan una dirección en SECURITY.md, el fichero LICENSE y 3 tareas en WORKER_TASKS; hay 4 rutas de ficheros inexistentes. | `DOCUMENTOS.md:729`, `IMPORTAR_DESDE_EXCEL.md:96`, `INVENTARIO_GRC_BPM.md:17`, `nexus.agent.md` | Completar | Bajo | S |
| 274 | Manual | Un «{max}» sin sustituir, tres rótulos que no usa ninguna pantalla y frases que se rompen. | `admin-integraciones.md:120` y otras | Corregir | Bajo | S |
| 275 | Documentos | Rutas retiradas o mal escritas y 4 ajustes con valor de fábrica equivocado. | `SERVICE_DESK.md:60`, `GUIA:1792`, `REFERENCIA_DE_AJUSTES.md` | Corregir | Bajo | S |
| 249 | Soporte | El SLA de 24 h se desvía una hora en los cambios de hora. | `sla_service.py` | Sumar en hora universal | Bajo | M |
| 256 | Fiabilidad | Más de 60 rutas responden «vacío» para algo que no existe. | Consultas por identificador | Responder 404 donde toque | Bajo | M |
| 257 | Datos | La demo tiene datos incoherentes. | Siembra | Corregir la siembra | Bajo | M |
| 258 | Uso | Mensajes de error en inglés por API; en la web se traducen bien. | API | Unificar | Bajo | M |
| 259 | Base de datos | 18 índices repetidos, 133 de 2.103 relaciones sin índice y 40 fechas sin zona horaria. | Esquema | Limpiar los repetidos; medir antes de añadir | Bajo | M |
| 262 | Código | Código sin uso en el servidor y 10 grupos de funciones repetidas. | `_en_claro`, `mark_outcome`, `invalidate_policies`, `SLAScheduleCreate`, `JiraFieldMapIn`, `_pg_margin_evolution`, 8 ajustes `*_DOCS_URL`, `WHISPER_LOCAL`, PENDIENTE 137 | Borrarlo | Bajo | M |
| 263 | Código | Código sin uso en la interfaz y restos de Plotly. | `useProjects.ts`, `main.tsx:4-17` | Borrarlo | Bajo | M |
| 267 | Uso | Botones apagados que no dicen qué falta; «Eliminar tarea» no dice cuál y en realidad la cancela. | Altas; `tasks.py:417` | Explicarlo | Bajo | M |
| 251 | Fiabilidad | Dos envíos iguales crean dos registros. | Proyectos y gastos | Clave contra repetidos | Bajo | L |
| 260 | Código | Capas mezcladas: el núcleo importa servicios 47 veces y la base 76. | `app/core`, `app/db` | Separar poco a poco | Bajo | L |
| 261 | Código | 1.161 capturas genéricas de errores y 33 funciones de más de 100 líneas (máx. 233). | `app/` | Reducir al tocar cada zona | Bajo | L |
| 264 | Arquitectura | 3.071 rutas sin respuesta declarada (PENDIENTE 149), una dirección con prefijo doble y un identificador repetido. | `/salesforce-sync/integrations/salesforce/…`, `listar_aprobaciones` | Declararlas y renombrar | Bajo | L |
| 273 | Manual | Inglés y chino sin revisar por una persona (142) y pruebas de aceptación sin ejecutar (126). | Manual, `docs/uat` | Revisarlas | Bajo | días |
| 276 | Documentos | Cifras viejas, 31 documentos sin enlazar en el README, documentos que mezclan historia y manual, y cifras desfasadas en PENDIENTE. | Ver informe | Actualizar y ordenar | Bajo | S a días |
