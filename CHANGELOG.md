# Registro de cambios

Cambios que afectan a quien implanta, configura o usa contecflow, de lo más reciente a lo más antiguo. La versión que informa la API (`VERSION`, `/health`) es la `23.10.0` (la primera publicada como versión, 23-12-2026); desde el 24-11-2026 las versiones a producción se publican como etiquetas firmadas `vX.Y.Z` con revisión independiente y SBOM ([docs/seguridad/ciclo_de_desarrollo_seguro.md](docs/seguridad/ciclo_de_desarrollo_seguro.md)); hasta la primera, los cambios se agrupan por la migración de base de datos que los acompaña (la cabeza indica en qué punto está una instalación: `alembic current`).

Para actualizar una instalación: [Guía de implantación §11](docs/GUIA_DE_IMPLANTACION.md#11-actualizar-a-una-versión-nueva) y [docs/DESPLIEGUE.md](docs/DESPLIEGUE.md).

## 25-12-2026 — Dinero y aprobaciones: los críticos de la auditoría (PENDIENTE 167 a 175 y 217; migración 387)

- **Coste de quien cobra en otra moneda (172).** Se convertía dos veces: rentabilidad, valor ganado, panel y presupuestos
  daban un coste falso. El coste se guarda ya en la moneda de la empresa y no se vuelve a convertir. En los proyectos en
  otra moneda, lo que se convierte ahora es el ingreso, que antes se sumaba sin convertir.
- **Ingreso según el contrato (173).** A precio cerrado y con cuota se contaba horas × tarifa. Ahora:
  - a precio cerrado, el contrato × el avance de las tareas, sin pasar nunca del contrato;
  - con cuota mensual, la cuota de cada mes, esté facturada o no.
  - La evolución del margen, los ingresos por cliente y la previsión del BI usan ese mismo cálculo.
- **Rectificar una parte (168).** «Volver a facturar» dejaba libres todas las horas e hitos de la factura, y se podían
  cobrar dos veces. Ahora solo los de las líneas rectificadas enteras.
- **Facturas con aprobación (169).** Mientras espera, no se puede cambiar. Solo se emite el importe que se aprobó.
- **Mes cerrado (170).** Ya no se puede anular una factura emitida ni enviar un borrador de ese mes. Cobrar y rectificar, sí.
- **Facturas de cuota (171).** Salen con su línea, su impuesto y su vencimiento (`INVOICE_PAYMENT_TERMS_DAYS`, 30 días), y
  no se crean para proyectos terminados.
- **Decidir a la vez (174, 217).** Dos responsables que deciden a la vez ya no dejan la solicitud rechazada y la factura
  emitida. Una solicitud ya decidida no se puede cancelar.
- **Quien aprueba no paga (175).** En las facturas de proveedor, ni con un pago ni con «Marcar pagada».
- **Previsiones (167).** Pedir una previsión con un número enorme de meses agotaba la memoria de la API: ahora tiene tope. El
  panel y la previsión de ingresos piden el permiso de ver finanzas.

**Avisos al actualizar:**

- Las cifras de coste y margen cambian en las empresas con personas o proyectos en otra moneda. Las nuevas son las buenas.
- El ingreso y el margen de los proyectos a precio cerrado y con cuota también cambian. A precio cerrado, unas tareas sin
  actualizar bajan el ingreso.
- La cuota mensual de un proyecto es ahora la base, y el impuesto se suma. Si la habías escrito con impuestos, corrígela.
- Los borradores de cuota creados antes siguen sin línea ni impuesto: bórralos o complétalos antes de enviarlos.
- La demo guardaba el coste de México y Reino Unido en su moneda. Para ver cifras correctas, vuelve a cargarla.

## 24-12-2026 — Listas de tareas y proyectos legibles y logotipo roto (PENDIENTE 166; sin migración)

- **Tareas y proyectos, vista «Lista».** Los títulos largos se montaban sobre la fila siguiente. Ahora ocupan dos líneas
  como máximo y se leen enteros al pasar el ratón.
- **Logotipo.** Si el fichero del logotipo no está en el almacén, la cabecera enseña el icono del producto y no una
  imagen rota. La demo ya no crea logotipos inventados.

## 24-12-2026 — Instalar con Docker en una red lenta y sin perder datos (PENDIENTE 164; sin migración)

- **Copias de seguridad fuera de la imagen.** La carpeta `backups/` del equipo entraba en la imagen de la API, con las
  copias de la base. Ya no entra, y tampoco ningún `.env`, clave privada ni volcado de base.
- **Red lenta.** Las descargas de Python esperan más y reintentan (`PIP_ESPERA_S`, 120 s; `PIP_REINTENTOS`, 10), y lo ya
  descargado queda en caché para el siguiente intento.
- **La demo ya no deja la base vacía si falla la construcción.** Primero se construyen las imágenes y después se rehace
  la base. Si la construcción falla, vuelve a arrancar lo que estaba en marcha.
- **Mensaje según la causa.** Un corte de red ya no se explica como un problema de certificados.
- **Contraseña de PostgreSQL.** Si la base se creó con otra, se le pone la del `.env` antes de migrar.
- **Sin `.env` pero con datos.** `setup` ya no crea un `.env` nuevo encima de una base existente, porque lo cifrado
  dejaría de poder leerse. Se para y explica cómo recuperarlo.

**Avisos al actualizar:**

- Reconstruye las imágenes (`setup start`). Después borra las antiguas y la caché de construcción, que pueden contener
  copias de la base: `docker image prune` y `docker builder prune` (afectan a todo el Docker del equipo, no solo a contecflow).
- Si alguna de esas imágenes se subió a un registro o se pasó a alguien, trata esos datos como expuestos.
- Para empezar con un `.env` nuevo sobre una base existente, a propósito: `CONTECFLOW_ENV_NUEVO=1`.

## 24-12-2026 — Errores del worker al instalar la demo (PENDIENTE 165; sin migración)

- **Webhooks y mensajes de canal.** En PostgreSQL, el contador de cuota no se podía guardar porque su clave no cabía en
  la columna, y el webhook no se enviaba. Ahora la clave siempre cabe. Los contadores que ya funcionaban no cambian.
- **Vigilancia de SLA.** `sla_breach_scan` podía fallar en la primera pasada tras arrancar el worker
  (`deque mutated during iteration`). Corregido.
- **Predicción de sobrecostes.** Con muy pocos casos de una de las dos clases no se puede medir la precisión del modelo:
  ahora queda vacía, no `NaN`.
- **Uso de software.** Una conexión con una fuente desconocida queda en error (`UNKNOWN_PROVIDER`) y no impide leer las
  demás. La demo ya no crea fuentes inventadas.

## 23-12-2026 — Actualizaciones de punta a punta y tres flecos (PENDIENTE 158, 159, 160 y 161; sin migración)

- **Actualizaciones desde Configuración (160).** No se podía actualizar ninguna instalación real:
  - **«Al día» sin versiones publicadas.** Si el origen responde con una lista vacía, la pantalla ya no dice «La
    instalación está al día». Ahora dice «No hay versiones publicadas: no se puede comprobar» (es/en/zh).
  - **Avisos de lo que falta.** La pantalla avisa de lo que impediría completar una actualización y dice qué hacer:
    - sin firmantes;
    - un solo superadministrador (quien propone no aprueba);
    - nadie que aplique lo aprobado. El ejecutor `vigilar` deja un latido, `backups/actualizaciones/vigilante.json`.
  - **Salud en Docker.** El ejecutor usaba `BACKEND_URL`, que el `.env` que crea setup no trae, así que **toda
    actualización habría acabado vuelta atrás**. Ahora usa la web publicada: `PUBLIC_URL` o `WEB_PORT`, y por defecto
    `http://127.0.0.1:8080/health`.
  - **Carpeta compartida en Linux.** El arranque dejaba `backups/actualizaciones` solo del uid 10001, y el ejecutor
    del anfitrión no podía escribir (`PermissionError`). Ahora el dueño es quien instala y el grupo, la app; el grupo
    puede escribir y las carpetas llevan setgid. Si aun así no puede, `setup actualizar` lo explica sin traza.
  - **Órdenes nuevas:**
    - `setup actualizar servicio instalar|quitar|estado` instala `vigilar` como servicio: systemd, launchd o, en
      Windows, una tarea al iniciar sesión.
    - `setup superadmin listar|nombrar|retirar` gestiona superadministradores desde la consola del servidor. Queda
      auditado en la cadena de la plataforma y no deja retirar al último.
    - `setup release subir vX` publica en GitHub Releases con `gh`.
    - `release publicar --sin-revision "motivo"` publica sin revisión independiente, como riesgo aceptado. Vale en
      cualquier entorno; el motivo queda en el manifiesto, en la etiqueta y en las notas que ve la pantalla.
  - **Firmante real.** `versiones/firmantes_permitidos` tiene la clave ed25519 de publicación del equipo. La privada
    está en `~/.ssh/contecflow_versiones` y no va a git.
  - **Prueba de punta a punta en Docker aislado:** `python scripts/prueba_actualizaciones_docker.py`.
  - **`setup start` con un `.env` a medias.** Si el `.env` ya existía pero sin los secretos obligatorios
    (`SECRET_KEY`, `CLIENT_PORTAL_SECRET`, `SUPERADMIN_*`, `DEFAULT_USER_PASSWORD`), `migrate` caía con «Field
    required». Ahora setup completa los que falten y nunca cambia los que hay. Lo destapó la prueba aislada.
  - **`setup start demo` en un Docker nuevo** dejaba la demo a medias desde el PENDIENTE 100: la siembra corría con
    los límites de PostgreSQL de la API (5 min de inactividad en una transacción) y la historia (ficheros, 204 s) moría
    con «idle-in-transaction timeout». La siembra usa ahora los tiempos de «tareas».
    Además, la sincronización de los flujos del BPM, que en la siembra corre en línea en otra conexión, esperaba el
    cerrojo de la cadena de auditoría que tenía la propia siembra hasta el límite de la sentencia. En la siembra
    ahora se deja a la reconciliación: la API los sincroniza al arrancar y la historia los completa.
- **Hora de cálculo de los resúmenes (159).** Presupuestos, Rentabilidad y GRC › Marcos y evidencias enseñan
  «Calculado el … (hace …)», tomado de la cabecera `X-Calculado-En` (componente del kit `CalculadoEn`).
- **Tests con el reloj real (158).** 79 de 90 pasan a fecha fija (`reloj_fijo`). Los otros 10, con el
  PENDIENTE 162 (su código mezclaba la hora del sistema): 89 de 90. Queda 1 con
  motivo: `test_bi_metrics_equivalencia.py`.
- **Seguridad de cuentas con un solo reloj (158).** La gracia del MFA se abría con el reloj de la aplicación
  (`timeutil`) y se comprobaba con el del sistema; lo mismo la caducidad de la contraseña, el horario de acceso, el
  diario, las alertas y los controles de cumplimiento. Ahora todo `seguridad_de_cuentas` usa `timeutil`: la gracia
  y la caducidad se miden contra la misma hora con la que se anotaron (lo destapó el reloj fijo: 522 tests con 403
  `mfa_configuracion_obligatoria`).
- **SBOM del frontend.** `type-coverage` 2.29.7 → 2.31.3 (la anterior no admitía TypeScript 6 y `npm ls` daba el árbol
  por no válido, así que `release publicar` no podía generar el SBOM) y `@types/dom-mediacapture-record` como
  dependencia de desarrollo (la pide livekit-client como «peer» y con `legacy-peer-deps` no se instalaba).
- **Dependencias.** `parse5` 8.0.1 → 8.1.1 (alta de npm audit; solo en tests, vía jsdom). `pypdf` 6.21.4 → 7.4.2
  (CVE-2026-150312); la marca de agua de los PDF fusiona la página ya dentro del escritor, como exige pypdf 7.
  `pillow` 13.0.0 no tiene versión corregida publicada: riesgo aceptado de la v23.10.0 → PENDIENTE 163.
- **Un solo reloj en producción (162).** Periodos libres, resumen de imputaciones, cronómetro, alertas, portal de valor,
  la hora de la cadena de auditoría y los «últimos N meses» del margen pasan a `timeutil`; el enlace firmado del portal compara su `exp` con ese reloj. Los tokens de sesión siguen
  con el del sistema (PyJWT valida `exp` con él). Los 10 ficheros de tests que faltaban ya van con fecha fija.
- **Prueba de lo tocado.** `scripts/probar_lo_tocado.py` ya no se cae al repetir cientos de fallos en Windows
  (WinError 206): la lista va en un fichero de argumentos de pytest.
- **Código sin uso (161).** Se retira `vacaciones_insuficientes`; el saldo de ausencias usa `saldo_insuficiente`.
- **Versión 23.10.0.** La de fábrica (`VERSION_DE_FABRICA`, `/health`) pasa de 23.9.3 a 23.10.0: es la primera que se
  publica como versión firmada (etiqueta `v23.10.0`).
- **Avisos al actualizar:**
  - **Linux con Docker:** tras `./setup.sh start`, `backups/actualizaciones` pasa a ser de quien instala y del grupo
    10001. Si el ejecutor corre con otro usuario, arranca con ese usuario o con `sudo`.
  - **Servicios propios:** quien tuviera `ACTUALIZACIONES_URL_SALUD` vacío y `BACKEND_URL` apuntando a la API en Docker
    pasa a comprobar la web publicada.
  - **`presupuestosApi.resumen` y `presupuestosApi.cuadro`** (frontend) devuelven `{datos, calculadoEn}`.
  - **Dependencias:** `pypdf` 7 → reinstalar (`setup start` lo hace al reconstruir la imagen; en local
    `pip install --require-hashes -r requirements.lock`). Código propio que use `merge_page` sobre páginas sueltas de
    pypdf deja de funcionar: añadir la página al `PdfWriter` antes.

## 23-12-2026 — Capacidad medida en Linux (PENDIENTE 127, sin migración)

- **Qué:** la capacidad medida con varios workers en Linux está en [docs/RENDIMIENTO.md §12](docs/RENDIMIENTO.md).
  El límite es la CPU de Python en la API, no la base. Gunicorn con preload reduce la memoria de 2,75 a 1,11 GB con 4
  workers.
- **Arreglos en las herramientas:**
  - `scripts/prueba_de_carga.py` manda el `Origin` permitido en las escrituras. Antes la defensa CSRF las rechazaba
    con 403 y la prueba contaba un ~10 % de errores que no eran de la aplicación.
  - `scripts/datos_de_volumen.py` inserta la auditoría en el orden de cada cadena. Con fechas repetidas, el
    disparador de cabezas de la 386 rechazaba la siembra.
- **Sin cambios** de app, datos, privilegios ni procesos. Avisos al actualizar: ninguno.

## 22-12-2026 — Arreglos de la prueba final (PENDIENTE 112, 128, 139, 148, 156, 157; sin migración nueva)

- **Auditoría al confirmar (128):** una fila de `audit_logs` añadida y todavía sin volcar cuando se confirmaba la
  transacción quedaba **sin encadenar** (`seq` vacío): `before_commit` llega antes del último volcado y la lista de
  pendientes se miraba antes de él. Ahora se vuelca primero. Además, las filas de la misma transacción con la misma hora
  se encadenan en el orden en que se añadieron (antes, por su id aleatorio: los pasos de una actualización salían
  barajados). Test nuevo en `tests/test_auditoria_al_confirmar_128.py`. Coste medido (23-12): las filas aún sin volcar
  se insertan ya encadenadas (sin consulta de más) y las ya volcadas se encadenan con un solo `UPDATE` en lote por
  empresa; el asistente del portal vuelve a 30 consultas y la consulta gobernada de una métrica pasa de 19 a 20.
- **FDE (salud de las cuentas):** de madrugada en Europa una asignación de «hoy» no contaba hasta pasada la medianoche
  UTC; ahora se decide con el día de cada empresa (`fde/salud._cuentas_vigentes`). Test nuevo.
- **Errores (112):** una URL bloqueada por la defensa SSRF devuelve su código (`url_red_no_permitida`) en vez del
  genérico; los catálogos de pasos de aprovisionamiento no válidos, `aprovisionamiento_pasos_no_validos` (es/en/zh).
- **Importes:** los gastos y sus totales salen como `Dinero` (dos decimales exactos) y la rentabilidad del panel y el
  listado de proyectos, con `a_float` (sin decimales sueltos de coma flotante).
- **Búsqueda (157):** en chino, japonés o coreano la pertinencia de fichas usa solo bigramas (las raíces de 5 letras
  no tienen sentido ahí).
- **Imputar horas y planificador (126):** los días de la semana usaban su inicial como clave de React; en inglés se
  repiten («T» martes y jueves) y la consola avisaba. Ahora van por posición. e2e completo y capturas del manual (es/en/zh)
  regenerados en verde.
- **Calidad:** descifrado y el índice de rutas partidos en funciones más pequeñas (complejidad ≤10); recuperadas 255
  explicaciones de `noqa` que una limpieza había borrado y añadido el motivo a 19 `except` silenciosos.
- **Capas e imports (156):** subir imports a la cabecera había hecho que 56 imports de `app/core` y `app/db` cargaran
  servicios y que 290 imports dentro de funciones cerraran un ciclo. Se devolvieron a sus funciones los 167 que lo
  causaban (226 nombres en 120 ficheros, con su `# import tardío`); los vigilantes de capas y ciclos vuelven a 0.
- **Contadores en vivo (139):** el oyente lo registran `app/main.py` y `app/worker.py` (importarlo desde
  `notifications` cerraba un ciclo).
- **Particionado (148):** la 386 lleva su propia copia congelada de la función de purga (antes llamaba al código
  actual) y figura en la lista de migraciones destructivas (`alembic/NAMING_CONVENTION.md`).
- **Portal (108):** la clave ajena `client_user_projects.organization_id` tiene en el modelo el mismo nombre que en la
  migración 383 (la paridad con PostgreSQL daba una diferencia real).
- **Servicios sin HTTP:** el logotipo de la empresa se devuelve como `Descarga` y la ruta monta la respuesta; la
  importación ya no atrapa `HTTPException`.
- **Avisos al actualizar:** ninguno (sin cambios de datos ni de permisos).

## 22-12-2026 — Informe de índices sin uso (PENDIENTE 151, sin migración)

- **Qué:** `python scripts/indices_sin_uso.py --url …` lista, con las estadísticas reales de una base y en solo lectura,
  los índices candidatos a retirar (sin únicos, primarias, restricciones, particiones ni los de claves ajenas) y avisa si
  la ventana de estadísticas es menor de 30 días. No se retira ningún índice: se decide con ≥30 días de producción
  ([docs/RENDIMIENTO.md](docs/RENDIMIENTO.md)).
- **Sin cambios** de app, datos, privilegios ni procesos. Avisos al actualizar: ninguno.

## 22-12-2026 — Antivirus con imagen fijada (sin migración)

- **Qué:** el servicio `clamav` del compose (perfil `antivirus`) ya no usa la etiqueta móvil `stable`: por defecto levanta
  `clamav/clamav:1.5` fijada por digest, así dos despliegues del mismo commit levantan la misma imagen.
  `tests/test_docker_stack.py::test_ninguna_imagen_usa_latest` ahora evalúa también los valores por defecto `${VAR:-…}`
  y rechaza `stable`, `edge` y `nightly` sin digest.
- **Avisos al actualizar:** quien tenga `CLAMAV_IMAGE_TAG=stable` en su `.env` sigue con la etiqueta móvil; quitarla o
  poner la del `.env.example`. Las firmas viven en su volumen y no se pierden.

## 22-12-2026 — Registro de controles GRC (PENDIENTE 145, sin migración)

- **Qué:** nuevo [docs/grc/REGISTRO_DE_CONTROLES.md](docs/grc/REGISTRO_DE_CONTROLES.md): el registro **auditable** de controles, separado del
  diario por cambio (`docs/INVENTARIO_GRC_BPM.md`, que no se reestructura y ahora lo dice al principio). **136 controles** (`CTL-001`…)
  en 9 dominios (acceso y privilegios, auditoría e integridad, RGPD y retención, multiempresa y RLS, cifrado y secretos, operación y
  rendimiento, calidad de software, IA, integraciones), cada uno con riesgo que cubre, tipo (preventivo, detectivo o correctivo),
  ejecución (126 automáticos, 9 mixtos, 1 manual), dueño (un rol, nunca una persona), frecuencia, evidencia verificable y las
  secciones del inventario y el marco (RGPD, ISO 27001, TISAX, WCAG…) que ya constaban. 134 tienen una prueba como evidencia y 15 una tarea
  programada de `app/worker.py`. Una sección «Brechas conocidas» (10) separa lo que es solo intención o riesgo aceptado: no cuenta como control.
- **Comprobación:** `python scripts/registro_de_controles.py` (con `--resumen` imprime las cifras) valida que cada fila tenga todos sus
  campos, ids únicos, dueño, tipo y frecuencia de las listas, y que cada fichero, función de prueba, tarea programada y sección del
  inventario citados existan. `tests/test_registro_de_controles_145.py` lo exige y pide que cada subsección `7.x` del inventario
  la cite algún control (una sola exenta, con motivo: 7.46).
- **Sin cambios** de app, datos, privilegios ni procesos. Avisos al actualizar: ninguno.

## 22-12-2026 — Ficheros más cortos e imports en la cabecera (PENDIENTE 156, sin migración)

- **Qué:** mantenibilidad, sin cambios de comportamiento ni de datos. `app/services/bpmn_engine.py` (2.600 líneas)
  se parte en `app/services/bpmn_motor/` (`definicion`: lectura, validación, condiciones y variables; `apoyo`: personas,
  relojes, grafos en caché; `simulacion`; `vistas`: serializar, detalle, listado y bandeja) y queda en 1.139 líneas.
  **Toda ruta antigua sigue valiendo**: `bpmn_engine` reexporta todos los nombres, también los privados.
- **Imports dentro de funciones:** de 11.481 a 4.143. Se subieron 7.360 a la cabecera solo cuando no hay ciclo en el
  grafo de imports, los tests no sustituyen ese nombre (`monkeypatch`, `patch`, `sys.modules`, `reload`), no choca con
  otro nombre y no añade al arranque una dependencia que hoy no se carga. Los que tienen que quedarse llevan
  `# import tardío: <motivo>` (1.757: 468 por ciclo, 1.078 porque los tests los sustituyen, 209 porque esa dependencia no
  se carga al arrancar). Fuera de `try`, sin motivo: 10.651 → 1.487.
- **Vigilante** `tests/test_ficheros_y_imports_156.py`: ningún fichero por encima del tope (1.500 líneas en `app/`,
  1.200 en `frontend/src`) salvo los justificados (datos y diccionarios), y la cuota de imports tardíos sin motivo
  solo puede bajar.
- **Avisos al actualizar:** ninguno. El registro de `bpmn_engine` mantiene su nombre (`app.services.bpmn_engine`).

## 22-12-2026 — Particionado de `audit_logs`, `notifications` e `imputations` (PENDIENTE 148, migración 386)

- **Qué:** las tres tablas que más crecen pasan a `PARTITION BY RANGE` por fecha en PostgreSQL (`audit_logs` y
  `notifications` por `created_at`, `imputations` por `date`), **una partición por año** (`PARTICIONES_PERIODO`), con
  el mismo mecanismo que `security_events` y `ai_usage_logs` (372): particiones futuras creadas por cada `alembic
  upgrade` y por la pasada diaria `app.worker.aplicar_retencion` (`PARTICIONES_ANTELACION`), partición por defecto y la
  política RLS copiada a cada partición. En SQLite no cambia nada.
- **Por qué anual y no mensual (medido):** demo de 10 años = 33 000 imputaciones/año (×10: 330 000), 7 000 avisos/año;
  con anual, 20 años son ~20 particiones por tabla. Lo que no lleva la fecha (buscar una imputación por `id`, la bandeja
  por persona) mira cada partición: con 14 particiones y 1 millón de filas, buscar por `id` pasa de 0,16-0,34 ms de
  planificación + 0,11 ms a 1,1-1,35 ms + 0,31-0,35 ms; mensual multiplicaría eso por 12. Lo que sí lleva fecha gana:
  un proyecto en un mes, 3,7 ms → 1,4 ms.
- **Retención por particiones:** `notifications` (tipo de retención `notifications`) se borra por años enteros con
  `DETACH` + `DROP` cuando la retención fila a fila borraría todas sus filas (empresa con política activa, sin bloqueo
  legal; `legal_holds` bloqueada durante la comprobación), con una entrada `RETENTION_PARTITION_DROP` en la cadena por
  partición y empresa. Probado: con política de 365 días en las dos empresas, 7 particiones (245 471 avisos) y 14
  entradas en la cadena; la de 2025 (aún no vencida entera) se queda. `audit_logs` e `imputations` **no tienen
  retención**: sus particiones nunca se separan.
- **Lo que PostgreSQL no admite en una particionada, con la misma semántica por disparadores:**
  - `audit_logs`: el índice único `ux_audit_logs_cadena` → tabla `audit_log_chain_heads` (cabeza de cada cadena, la
    mantiene un disparador `SECURITY DEFINER` con el mismo candado por empresa que la aplicación, y **niega un `seq`
    que no sea mayor que la cabeza**). La aplicación lee la cabeza de ahí: 0,07 ms + 0,03 ms frente a 0,8 ms + 0,31 ms
    recorriendo las particiones (y 0,16 + 0,05 ms antes, sin particionar). Disparadores de solo añadir en la madre
    (heredados por cada partición) y el de `TRUNCATE` en cada partición; el rol de la aplicación sin DELETE ni TRUNCATE
    en ninguna partición ni escritura en las cabezas; la purga del dueño (`purgar_auditoria_de_empresa`) también borra
    la cabeza. `auditoria_inmutable.instalados` cuenta solo los disparadores de la madre.
  - `notifications`: `uq_notifications_clave_unica` → índice normal `ix_notifications_clave_unica` + disparador con
    candado por clave que da el mismo error (`unique_violation` con el mismo nombre de restricción → `IntegrityError`).
  - `imputations`: las claves ajenas de `timer_sessions.imputation_id` y `sd_ticket_time_logs.imputation_id` →
    disparadores (`FOR KEY SHARE` al comprobar, `ON DELETE SET NULL` al borrar; cambiar la fecha mueve la fila de
    partición y no cuenta como borrado). Los modelos siguen declarándolas (SQLite) y `scripts/paridad_postgres.py`
    las conoce.
  - Vistas que dependen de las tablas (`ana_v_imputaciones`) se rehacen con su definición, opciones y permisos.
- **Validado** en un PostgreSQL 16 desechable (Docker) migrado de 001 a 386 con 1 000 001 filas de auditoría, 300 000
  avisos y 1 000 000 de imputaciones sintéticas: subida, bajada, subida y bajada con recuento, `sum(hashtext(id))`,
  `sum(seq)`, huella de `entry_hash`, fechas y horas **idénticos**; vista con la misma definición; como rol de la
  aplicación: `seq` repetido negado, DELETE/UPDATE/TRUNCATE de la cadena negados (también en una partición), aviso
  repetido negado (también dos en la misma transacción), referencia a una imputación inexistente negada, cambio de
  fecha conserva la referencia y borrado la pone a NULL, RLS en la madre y en cada partición; escrituras del ORM en
  los dos modos (`AUDITORIA_ENCADENAR`) y `verificar` de la cadena correcto; traslado desde la partición por defecto
  de una fila de auditoría de 2035; base nueva («modelos + stamp head», `scripts/migrar.py`); vaciado de
  `scripts/reset_to_admin_only.py`. `paridad_postgres`: 0 diferencias reales nuevas.
- Ajustes nuevos: `PARTICIONES_ANIOS_AL_MIGRAR` (25) y `PARTICIONES_CONSERVAR_TABLA_ANTERIOR` (0).

**Avisos al actualizar**

- **Ventana de mantenimiento obligatoria. Migración DESTRUCTIVA** (reescribe las tres tablas y borra la anterior tras
  comprobar recuento y suma de comprobación en la misma transacción; `scripts/migrar.py` hace `pg_dump` antes porque la
  detecta como destructiva). Mientras dura, **nadie puede escribir** en las tres tablas (`LOCK ... IN SHARE MODE`), y
  como toda acción deja rastro en `audit_logs`, la aplicación no puede guardar nada: **parar api, worker y beat**
  antes de `alembic upgrade` / `setup update`. Tiempo medido (PostgreSQL 16 en Docker de desarrollo, 2,3 millones de
  filas): **45-59 s la subida** (auditoría 14,7-25,2 s, avisos 8,1-11,8 s, imputaciones 21,9-22,4 s) y **33-42 s la
  bajada**: 15-25 s por millón de filas; contar con hasta 1 minuto por millón en un servidor con disco lento. Calcular
  antes: `SELECT relname, n_live_tup FROM pg_stat_user_tables WHERE relname IN ('audit_logs','notifications','imputations');`.
  Espacio libre: el tamaño de las tres tablas con sus índices (se duplican mientras dura).
- Si hay filas **encadenadas** de `audit_logs` sin `created_at`, la migración se para sin tocar nada (ponerles fecha
  rompería su huella): revisarlas a mano. Los avisos sin `created_at` reciben la fecha de envío, de lectura o la actual.
- Con `PARTICIONES_CONSERVAR_TABLA_ANTERIOR=1` la tabla de antes queda como `<tabla>_antes_386`: ocupa lo mismo y
  queda **fuera de la retención y de la purga de empresas** (datos personales): borrarla a mano en cuanto se compruebe.
- `PARTICIONES_PERIODO` vale para las cinco tablas particionadas: dejarlo en `anual`.
- Los parámetros de autovacuum por tabla (`AUTOVACUUM_TABLAS_GRANDES`, migración 374) no se aplican a una tabla
  particionada: cada partición usa los de la instalación (las particiones anuales son mucho más pequeñas).
- Inserciones a mano en `audit_logs` con un `seq` que no sea mayor que la cabeza de su cadena se rechazan
  (antes, solo los repetidos). Las copias sin encadenar (`seq` vacío) se admiten como siempre.
- Vuelta atrás: `alembic downgrade 385_resumenes_precalculados` (misma ventana; reconstruye las tablas normales,
  restaura `ux_audit_logs_cadena`, `uq_notifications_clave_unica` y las claves ajenas, sin perder filas).

## 22-12-2026 — Resúmenes precalculados de presupuestos, rentabilidad y cumplimiento (PENDIENTE 147)

- **Qué rutas:** `/budgets` (lista), `/budgets/summary`, `/budgets/control-board`, `/profitability/summary` y
  `/projects`, `/governance/compliance/controls/status` y `/grc/compliance-report` sin firmar. Medido antes (sin
  caché): 1,1-9,3 s en presupuestos, 1,3-1,5 s en rentabilidad, 2,8 s y 161 consultas en cumplimiento.
- **Cómo:** la respuesta entera se guarda en la tabla nueva `resumenes_precalculados` (por empresa, tipo y parámetros,
  con RLS) con `calculado_en`. La ruta la lee (una consulta por clave primaria y un `HMGET` en Redis) si es del día,
  de la misma versión del cálculo, de menos de `RESUMENES_PRECALCULADOS_MAX_EDAD_S` y nadie ha escrito desde entonces
  en las tablas que leyó (marcas por tabla y empresa de la caché «hasta que cambie»); si no, calcula en vivo como
  antes y la guarda. Las tablas que se escriben sin parar (imputaciones, tareas, auditoría…;
  `RESUMENES_PRECALCULADOS_TABLAS_CONTINUAS`) no invalidan: entran como mucho a `MAX_EDAD_S`.
- **Tarea nueva** `resumenes_precalculados.recalcular_empresa` (cola pesada, cada `RESUMENES_PRECALCULADOS_CADA_MIN`):
  rehace en cada empresa solo lo que ya no vale o tiene más de `REFRESCO_S`, crea los de por defecto (año en curso,
  cartera sin filtros, informe) y borra los que nadie lee en `SIN_USO_DIAS`.
- **Coherencia:** la hora del cálculo va en la cabecera `X-Calculado-En` y, en el estado de controles, en `calculado_en`
  (el `generated_at` del informe en pantalla es cuándo se midió). El informe **firmado** para el auditor se mide siempre
  en el momento. Las evidencias subidas se cuentan en vivo.
- Sin Redis, apagado (`RESUMENES_PRECALCULADOS_ACTIVO=false`) o en la vista de plataforma del superadministrador: la
  caché del panel de siempre.
- 8 ajustes nuevos `RESUMENES_PRECALCULADOS_*` (`docs/REFERENCIA_DE_AJUSTES.md`). Test:
  `tests/test_resumenes_precalculados_147.py`. Detalle: `docs/RENDIMIENTO.md` §11; GRC: `docs/INVENTARIO_GRC_BPM.md` §7.69.

**Avisos al actualizar**

- **Migración** `385_resumenes_precalculados` (tabla nueva y vacía, sin bloqueos; no rellena: la primera apertura de
  cada pantalla calcula y guarda). Vuelta atrás: borra la tabla (no se pierde nada, es derivada).
- **Tarea nueva** `app.worker.resumenes_precalculados_recalcular` con su entrada de beat `resumenes-precalculados`, en
  `TAREAS_PESADAS` (va a `CELERY_COLA_PESADAS` si está puesta). Sin ella todo funciona, pero cada resumen se rehace en
  la primera apertura tras caducar en vez de en segundo plano.
- Las cifras de presupuestos y rentabilidad que dependen de imputaciones y tareas pueden ir hasta
  `RESUMENES_PRECALCULADOS_MAX_EDAD_S` (30 min) por detrás; la pantalla tiene la hora en `X-Calculado-En`.

## 22-12-2026 — Una sola implementación en los módulos «duplicados» es/en (PENDIENTE 129)

- **Medido primero:** los cinco pares (`absence_service` ↔ `ausencias/`, `analytics_service` y
  `adhoc_analytics_service` ↔ `analitica/`, `documents_service` y `documents_collab_service` ↔ `documentos/`,
  `jira_service` ↔ `service_desk/jira_sync_service`, `exchange_rate_service` ↔ `currency_rates_service`) son capas (la
  API de siempre encima del paquete nuevo, que ya delegaba), no copias: funciones públicas definidas en los dos lados de
  un par, **1 → 0** (`get_rate`). Los duplicados reales eran otros y se han quitado:
- **Tipos de cambio, una sola fuente en `Decimal`:** `currency_rates_service.tipo_exacto` es el resolutor (directo,
  inverso o cruzado por EUR, tipo propio de la empresa antes que el global) y devuelve `Decimal`;
  `tipo_de_cambio` es la misma regla en `float` para los agregados. Definiciones de `get_rate`/`get_rate_inverse`:
  **3 → 0**. Lecturas de filas de tipos para convertir fuera del resolutor: **2 → 0** (facturas a la moneda de la
  empresa y la política de gastos leían directo → inverso por su cuenta; ahora también encuentran el cruce por EUR).
- **Caché de analítica:** `analytics_service` tenía su propio cliente de Redis y un diccionario en memoria **sin
  tope**; ahora `cache_get`/`cache_set` son una capa fina sobre `app.core.cache_compartida` (memoria con tope
  `CACHE_COMPARTIDA_MAX_MEMORIA`; la clave lleva la empresa, así `invalidar` la alcanza). `CACHE_COMPARTIDA_ACTIVA=0`
  apaga también esta caché.
- **Código muerto fuera:** `absence_service._dias_por_defecto`, `exigir_saldo` y `get_holidays` (sin llamadores; la de
  Configuración es `settings_service.get_holidays`); en `endpoints/analytics.py`, 6 alias que se volvían a definir
  dos líneas más abajo.
- **Vigilante** `tests/test_modulos_unicos_129.py`: ninguna función pública en los dos lados de un par, ningún
  `get_rate`, un solo resolutor (y en `Decimal`), nadie lee filas de tipos fuera de él, la analítica en la caché común y
  un solo cliente HTTP de Jira.
- Rutas públicas y respuestas: sin cambios.

**Avisos al actualizar**

- Imports retirados: `app.services.exchange_rate_service.get_rate` y `app.services.currency_rates_service.get_rate` /
  `get_rate_inverse`. Sustituto: `currency_rates_service.tipo_exacto(db, de, a, fecha)` (`Decimal` o `None`) o
  `tipo_de_cambio(...)` (`float` o `None`). El `get_rate` antiguo de `exchange_rate_service` tomaba la fecha por
  defecto (hoy) y hacía `db.flush()`; ahora la fecha es obligatoria y quien acaba de escribir tipos hace su `flush`.
- `absence_service.exigir_saldo`, `get_holidays` y `_dias_por_defecto` retiradas (sin uso).
- La caché de analítica obedece a `CACHE_COMPARTIDA_ACTIVA` (antes siempre activa) y, sin Redis, guarda en memoria
  como mucho `CACHE_COMPARTIDA_MAX_MEMORIA` claves entre todas las cachés comunes.

## 22-12-2026 — Esquemas de respuesta en las rutas más usadas y una sola forma de paginar (PENDIENTE 149)

- **`response_model` (149):** medido recorriendo `app.routes`, 273 de 3.490 rutas (por método) declaraban esquema de
  respuesta; ahora 336 (GET: 158 → 221 de 1.428). Las 63 nuevas son los detalles y listados sin esquema de tickets
  (cola, cola priorizada, portal, detalle, tiempos, vínculos, SLA, seguidores, fusiones, candidatos e IA), clientes
  (ficha, contactos, licencias, contratos, portal, facturas, tickets, proyectos, 360), gastos (pendientes, todos,
  equipo, totales, resumen, ficha, justificantes, reparto, política), aprobaciones (flujos, plantillas, diagrama,
  validación, solicitudes, pendientes de mí y su contador, ficha, auditoría financiera, estadísticas, grupos, enlace
  del correo, ausencia), personas (cadena de aprobación, preferencias, productividad), proyectos (equipo, miembros,
  EVM), cobros de una factura, kanban y avisos; `/expenses/my` pasa de `dict` a `GastoSalida`. Los esquemas
  (`app/schemas/salidas.py`) heredan de `Salida` (`app/schemas/salida.py`): declaran lo que el servicio da siempre,
  dejan pasar el resto (`extra="allow"`) y codifican el JSON exactamente como antes (sin esquema, `Decimal` salía como
  número y las fechas con `+00:00`; dentro del sobre, como Pydantic): el frontend recibe los mismos bytes. Sin consultas
  nuevas: el esquema no lee atributos de objetos ORM.
- **Una forma de paginar (149):** `page`/`page_size` con `Depends(paginacion)`, el sobre `APIListResponse`
  (`items` + `meta.total/page/page_size/has_more`) y `X-Total-Count`. Para pasar una ruta antigua sin romper clientes,
  `Depends(paginacion_compatible)` acepta además `skip`/`offset`/`limit`/`per_page` (`app/core/paginacion.py`). Las
  rutas existentes no cambian de contrato.
- **Vigilante** `tests/test_response_model_149.py`: rutas sin esquema (por AST, 3.071) solo pueden bajar; los
  parámetros de paginación antiguos (`skip` 1 ruta, `offset` 6, `after` 2) no pueden aparecer en más rutas ni
  aparecer otros.

## 22-12-2026 — Menú lateral más corto por rol y puntos de corte en una sola escala (PENDIENTE 143, 144)

- **Menú por rol (144):** el menú lateral tenía 95 entradas y un rol veía hasta 94 (admin) o 91 (pm) en 10 categorías.
  Ahora, con «Todo» y la barra ancha, arriba sale **«Lo esencial»** de cada rol (como mucho 10 pantallas: p. ej. pm
  «Mi día», bandeja, tareas, tiempo, aprobaciones, salud del portfolio, proyectos, Gantt, riesgos y recursos), luego
  sus 1-3 categorías principales y el resto de categorías dentro de **«Más»**. A primer nivel: admin, pm y jefe de
  equipo 14 entradas, RR. HH. y empleado 13, externo 7 (tope 15, vigilante `menuPorRol144.test.ts`). No se quita
  nada: cada pantalla sigue en su categoría, en la búsqueda (⌘K) y en los atajos; no cambian permisos. Se respetan el
  menú propio de cada persona y el menú por defecto que el administrador fijó por rol (orden y pestañas ocultas; lo
  oculto tampoco sale en «Lo esencial»). Con la barra plegada a iconos o un espacio de trabajo concreto, como antes.
  Textos nuevos en es/en/zh (`menu_personal.esencial`, `mas`, `mas_ayuda`) y manual «Entrar y orientarse» al día.
- **Puntos de corte (143):** 19 anchos distintos en `@media`, `matchMedia` e `innerWidth` → una escala de 6 (480, 640,
  768, 900, 1024 y 1280; `components/ui/puntosDeCorte.ts`, GUIA_DE_DISENO §5.6). 96 consultas `@media` pasadas a la
  escala en sintaxis de rango; 12 pantallas con `useMediaQuery('(max-width: …)')` pasan a `hasta(…)`; el chat flotante,
  el ejecutor móvil de auditorías y el armazón usan las constantes. Cada valor fue al punto más cercano que no cambia
  nada a 360, 768, 1024, 1280 y 1440 px. Vigilante `puntosDeCorte143.test.ts`.
- **e2e en teléfono:** `python scripts/e2e.py --movil` pasa los mismos flujos en 360×740 táctil (sin los recorridos
  del manual, que son de escritorio); informe en `e2e/resultados/ultima_pasada_movil.md`. No se ha ejecutado aún.

### Avisos al actualizar

- El menú lateral cambia de aspecto para todos: «Lo esencial» arriba y casi todas las categorías dentro de «Más».
  Nadie pierde acceso; avise a los usuarios de que lo que no vean arriba está en «Más» o en la búsqueda (⌘K).
- En anchos intermedios poco habituales algunas pantallas cambian de disposición en otro punto que antes (p. ej. una
  rejilla que pasaba a una columna a 720 px ahora lo hace a 640 px; lo que cambiaba a 1200 px ahora a 1024 px). En
  360, 768, 1024, 1280 y 1440 px no cambia nada.

## 22-12-2026 — Teselas de cartera al instante (PENDIENTE 125)

- Ingresos, costes y margen bruto de la cartera (panel, BI, «Preguntar a los datos») recalculaban toda la cartera en
  cada tesela: 48 consultas y hasta 0,9 s cada una en la demo de 10 años. Ahora comparten la caché del panel hasta
  que cambie algo que leyeron: 21 consultas y 85-144 ms. `certificaciones/catalogo/marcos` ya iba bien (8 consultas,
  <115 ms); los 5,4 s medidos eran la siembra de la primera vez.

## 22-12-2026 — Arreglo: el primer guardado de un script o worker recién arrancado ya no falla

- Un proceso que solo había importado los modelos (scripts de mantenimiento, workers recién arrancados) fallaba en su
  primer guardado con «deque mutated during iteration»: `app/db/flujos_en_bpm.py` cargaba los adaptadores del BPM
  dentro del propio evento de guardado y esos módulos registraban más escuchadores (de guardado y de consulta) en
  mitad del recorrido. Ahora se cargan al terminar de importar los modelos, `app/main.py` o `app/worker.py`, nunca
  dentro de un evento. La API no lo notaba porque al arrancar ya lo tenía todo importado.
  Test `tests/test_primer_flush_de_un_proceso_nuevo.py`.

## 22-12-2026 — README como guía de implantación y manual funcional aparte; reloj fijo en los tests (PENDIENTE 155)

- El README pasa de 5.384 a 200 líneas (qué es, arranque rápido e índice). La antigua «Parte A» (§1-§16) está en
  [docs/GUIA_DE_IMPLANTACION.md](docs/GUIA_DE_IMPLANTACION.md) y la «Parte B» con lo común (§17-§44) en
  [docs/MANUAL_FUNCIONAL.md](docs/MANUAL_FUNCIONAL.md), con la misma numeración; 53 enlaces del repositorio reencaminados, 0 rotos.
- Tests: fixture `reloj_fijo` para no depender del día en que se pasan.
- **Avisos al actualizar:** los enlaces guardados a secciones del README (`README.md#…`) apuntan ahora a la guía o al manual.

## 22-12-2026 — Tipos estrictos en la prueba final, mypy gradual y un único reloj (PENDIENTE 146)

- La prueba final (`scripts/probar_lo_tocado.py`) pasa `tsc` con `tsconfig.strict.json` (había 3 errores ocultos;
  corregidos) y `mypy` sobre los módulos de `mypy.ini` cuando se toca alguno.
- 82 funciones locales de «ahora en UTC» repartidas por el código usan ahora `app/core/timeutil.py`.
- **Avisos al actualizar:** dependencia de desarrollo nueva `mypy==2.5.0` (`pip install -r requirements.txt`).

## 22-12-2026 — «Preguntar a los datos» manda solo las métricas pertinentes (PENDIENTE 157)

- Con las 287 métricas certificadas de serie, cada pregunta mandaba al modelo 41 074 caracteres de catálogo. Ahora van
  como mucho `ANALITICA_METRICAS_AL_MODELO` (40 por defecto, por empresa en Configuración › analitica; 0 = todas): las
  de la conversación, las del glosario y de los ejemplos validados siempre, y el resto por parecido con la pregunta.
  Medido: 5 400-6 700 caracteres por pregunta (−84 %), menos coste y latencia de IA, sin consultas nuevas.
- **Avisos al actualizar:** ajuste nuevo `ANALITICA_METRICAS_AL_MODELO`; si alguna pregunta habitual deja de encontrar
  su métrica, añada el término al glosario apuntando a esa métrica o suba el tope.

## 22-12-2026 — Excepciones que no se tragan, `noqa` inútiles quitados y funciones muertas borradas (PENDIENTE 124, 137)

- **`except` silenciosos (124):** de los 221 `except` de `app/` que solo registraban en debug o hacían `pass`, 178 no decían
  por qué. 28 pasan a `warning` con contexto (auditoría ABAC y de ajustes, eventos y webhooks, enlace de un solo uso por
  correo sin Redis, pertenencia SSO, desbloqueo de cuentas, alertas de seguridad, ficheros de entorno del sandbox
  ticket→PR, estadísticas RGPD, invalidación de cachés de credenciales y ajustes) y 146 se quedan en debug con
  `# motivo: …`. Vigilante `tests/test_excepciones_no_silenciadas_124.py`: cuota 4 (los de `app/main.py`), cero en módulos
  críticos. Para quien opera: más avisos `warning` en el registro si Redis, el broker o la auditoría fallan.
- **Limpieza (137):** 699 `noqa` inútiles quitados con `ruff --extend-select RUF100` (`ruff check app` sigue limpio);
  28 funciones de nivel de módulo sin ninguna referencia borradas (más 11 imports huérfanos); 13 dudosas se dejan. No hay
  listas de excepciones «por línea» en los vigilantes. Sin migración; no se probó (sin tests por orden).

## 22-12-2026 — Tareas y proyectos por páginas en el servidor, listas virtualizadas y contadores por WebSocket (PENDIENTE 138, 139, 154)

- **Tareas y proyectos por páginas (138):** `tasksApi.list` y `projectsApi.list` hacen UNA petición (la página pedida
  o la primera de su máximo) en vez de recorrer todas (`todasLasPaginas`). La lista de proyectos (tarjetas, lista y
  Gantt de cartera) y la vista «Lista» de tareas piden de 50 en 50 con filtros, búsqueda y orden en el servidor
  (`useListaPaginada`; pie «Se muestran N de M» y «Cargar más» del kit, `CargarMas`). Nuevos `sort` en `GET /tasks`
  (`title`, `code`, `status`, `priority`, `estimated_hours`, `due_date`, `created_at`, `project_id`,
  `assignee.full_name`) y en `GET /projects` (`name`, `code`, `project_type`, `status`, `risk_level`, `pm_name`,
  `start_date`, `end_date_planned`), con «-» descendente y desempate por id (antes `/tasks` no tenía orden y una tarea
  podía repetirse o faltar entre páginas). `GET /projects?cifra=riesgo|presupuesto` filtra por las tarjetas de la
  cabecera. Cifras de cabecera agregadas en SQL sobre todas las filas del filtro: `GET /projects/summary` (total,
  activos, en riesgo, sobre presupuesto, por estado; lo usan Proyectos y el panel de proyectos) y `GET /tasks/summary`
  (total, por estado, vencidas; el número de cada columna del tablero es el real). Los selectores de proyecto
  (`useListaDeProyectos`, `useAllProjects`, `ProjectSelect` y siete pantallas) usan `GET /projects/opciones`: todos los
  visibles, sin coste, avance ni equipo, en dos consultas. «Presupuesto» y «Progreso» de la lista de proyectos y
  «Real» de la de tareas dejan de ordenarse (se calculan por página; ordenar lo cargado daba un orden falso).
- **Listas virtualizadas y saldos por páginas (154):** la tabla de proyectos pasa a `VirtualList` (como la de tareas),
  que ahora avisa al acercarse al final (`onFinal`) para pedir la página siguiente. `GET /absences/balances` acepta
  `page`/`page_size` y `q`: con `page_size` devuelve la página (`items` + `meta.total`) y solo calcula sus saldos;
  la pantalla de personas y saldos de Ausencias pagina en el servidor (antes calculaba los de hasta 500 personas, tope
  fijo en el código). Gantt y `timesheets/team` ya iban por ventana de fechas y por páginas (PENDIENTE 87).
- **Contadores por WebSocket (139):** avisos, alertas, aprobaciones pendientes y menciones dejan de sondearse cada
  minuto: al confirmarse un cambio que los mueve, a las personas afectadas les llega `{"type": "contadores",
  "claves": [...]}` por el WebSocket de avisos (`app/services/contadores_en_vivo.py`) y su navegador pide solo esos
  contadores (`useContadoresEnVivo`). El contador del chat tampoco se sondea con su socket abierto y se recupera al
  reconectar. Solo con el socket caído, sondeo lento de respaldo (`POLL_CONTADORES_RESPALDO_MS`, 2 min).

### Avisos al actualizar

- `GET /tasks` sin `sort` ordena ahora por fecha de creación descendente (antes, sin orden definido). Con
  `con_fechas=true` el orden es el de siempre.
- `GET /projects` y `GET /tasks` responden 422 a un `sort` fuera de la lista cerrada.
- `projectsApi.list()` / `tasksApi.list()` del frontend ya no devuelven todas las filas: sin `page_size`, la primera
  página del máximo (200 proyectos / 500 tareas) con el total en `meta.total`. Para un desplegable de proyectos,
  `projectsApi.opciones()`.
- `GET /absences/balances` con `page_size` responde con el sobre de listas (`items`, `meta`); sin él, igual que antes
  (`data`), con un tope de `MAX_TAMANO_DE_PAGINA` personas en vez de 500.

## 22-12-2026 — Antivirus en todas las subidas, SSRF único, conectores que no prometen y WebSocket con plazo (PENDIENTE 121, 133, 134, 135)

- **Antivirus en todas las subidas (121):** documentos, portal de clientes y de proveedores, gastos y recibos, base
  de conocimiento, cuaderno, auditorías, importaciones y adjuntos de chat y canales pasan por un único punto
  (`app/core/antivirus.py`, llamado desde `validate_upload`); antes solo el chat, ausencias, demanda, proveedores y
  los canales. Infectado → 422 «El antivirus ha bloqueado el archivo» (`antivirus_bloqueado`) y entrada
  `UPLOAD_BLOCKED` en la auditoría. Con clamd caído decide el ajuste nuevo `CLAMAV_SI_NO_RESPONDE` (`rechazar`, por
  defecto: 503 `antivirus_no_disponible`; `aceptar`: se guarda con aviso en el log). Envío a clamd por trozos y, en
  las rutas `async`, fuera del bucle de eventos. Servicio `clamav` (imagen oficial `clamav/clamav`) en el
  `docker-compose.yml` con perfil propio `antivirus`. Vigilante `tests/test_antivirus_en_subidas_121.py` (las 59 rutas
  con `UploadFile` llegan al escáner). La importación de componentes de software (admite zip) no pasaba ni por el
  validador: ahora pasa por el antivirus.
- **SSRF (134):** nuevo vigilante `tests/test_ssrf_validador_unico.py` (el que citaba `outbound_url.py`), por AST y con
  el motivo de cada uno de los 18 ficheros que llaman a `httpx`/`urllib` directamente (hosts fijos de la plataforma).
  Los conectores de reuniones (Teams, Zoom, Meet) seguían URLs de las respuestas (`@odata.nextLink`, `download_url`)
  con redirecciones sin validar: ahora por `cliente_httpx`. Sustituye al vigilante por expresión regular de
  `test_seguridad_entrada_salida_2026_11_23.py`.
- **Conectores que no prometen (133):** HubSpot, Zendesk y ServiceNow salen del mercado de conectores (no tenían
  código: instalarlos no hacía nada); en las bases ya sembradas no se listan ni se pueden instalar. Sus datos para
  analítica siguen en los conectores ETL de BI. Retirada la ruta `POST /m365/teams/webhooks/incoming`, que se
  presentaba como bot de Teams y solo contestaba textos fijos; el bot de Teams es `/integrations/teams/commands`.
- **WebSocket de avisos (135):** cada envío tiene plazo (`WS_ENVIO_PLAZO_S`) y las sesiones de una persona se
  atienden a la vez; un cliente que no lee se desconecta (el navegador reconecta solo). El suscriptor de Redis que cae
  se reinicia solo con espera creciente acotada (`WS_SUSCRIPTOR_ESPERA_INICIAL_S`, `WS_SUSCRIPTOR_ESPERA_MAX_S`);
  antes esperaba 30 s y solo volvía con una conexión nueva.

### Avisos al actualizar

- **Con `CLAMAV_ENABLED=true`**, las subidas que antes no pasaban por el antivirus ahora sí: con clamd caído **se
  rechazan** (503) salvo `CLAMAV_SI_NO_RESPONDE=aceptar`. Una respuesta de clamd que no es veredicto (p. ej. fichero
  mayor que su `StreamMaxLength`, 25 MB en la imagen oficial) ya no se da por buena: sigue ese ajuste. Sube
  `StreamMaxLength` hasta `MAX_FILE_SIZE_MB` (docs/DESPLIEGUE.md). Sin `CLAMAV_ENABLED` solo se detecta la firma de
  prueba EICAR, que ahora se rechaza en todas las subidas.
- Retirada `POST /api/v1/m365/teams/webhooks/incoming` (pedía sesión de usuario, Teams no podía llamarla).
- HubSpot, Zendesk y ServiceNow desaparecen del mercado; las instalaciones que hubiera no se borran (nunca hicieron
  nada) y siguen en la base.
- 4 ajustes nuevos con defecto seguro: `CLAMAV_SI_NO_RESPONDE`, `WS_ENVIO_PLAZO_S`, `WS_SUSCRIPTOR_ESPERA_INICIAL_S`,
  `WS_SUSCRIPTOR_ESPERA_MAX_S` (docs/REFERENCIA_DE_AJUSTES.md, `.env.example`). Volumen nuevo regenerable
  `contecflow_clamav_data` (solo con el perfil `antivirus`). Sin migración.

## 22-12-2026 — Límites, plazos y topes de listas a ajustes (PENDIENTE 122, 123, 141)

- **Límites de peticiones por tipo de operación (141):** las 153 rutas con `@limiter.limit("N/minute")` escrito a mano
  leen ahora uno de 21 ajustes `RATE_LIMIT_*` (login, verificación de códigos, passkey, envío de código, RGPD, lectura,
  consulta, escritura, escritura sensible, subida, exportación, proceso pesado, formulario público, IA, guardado
  automático, webhooks de terceros y de voz…). Cada defecto es el valor que tenía la ruta. Vigilante
  `test_sin_limite_de_peticiones_literal`.
- **Plazos de negocio (122):** 37 `timedelta(...)` que eran reglas (avisos de caducidad, ventanas de detección de
  seguridad, recordatorios, márgenes de refresco de tokens, ventanas de análisis) pasan a 37 ajustes con su mismo
  valor (grupo `plazos_de_negocio_config.py`). Los `timedelta` de pura aritmética de calendario se quedan; el
  vigilante `test_sin_timedelta_de_negocio_literal` fija una cuota medida (192) que solo puede bajar.
- **Topes de listas (123):** los 36 `.limit(N)` con N > 500 usan `MAX_LISTA_COMPLETA` (1000), `MAX_LISTA_SIN_PAGINAR`
  (2000), `MAX_EXPORTACION_POR_PETICION` (5000) y la nueva `MAX_INFORME_COMPLETO` (10000). Los 10 listados simples
  que devuelven una lista sin sobre avisan en el log cuando llegan al tope (`avisar_si_tope`). Vigilante
  `test_sin_limit_grande_literal`.

### Avisos al actualizar

- 58 ajustes nuevos (21 `RATE_LIMIT_*` y 37 de plazos), todos con el valor que ya tenía el código: **el comportamiento
  por defecto no cambia**. Documentados en `docs/REFERENCIA_DE_AJUSTES.md` y comentados en `.env.example`.
- Sin migración. `MAX_INFORME_COMPLETO` es una constante nueva de `app/core/constantes.py`.

## 22-12-2026 — Pantallas: riesgo, números, contraste, idiomas del portal, peticiones al entrar y errores tragados (PENDIENTE 109-111, 131, 132, 152, 153)

- **Riesgo de proyecto (109):** la tarjeta enseñaba a la vez «BAJA» (el riesgo del proyecto) y «Riesgo crítico» (la
  previsión del modelo). Ahora un solo indicador, el riesgo del proyecto («Riesgo alto»…), el mismo de la cifra
  «En riesgo», del filtro, de la columna de la lista y de las reglas de BPM; la previsión del modelo pasa a la ficha
  con su nombre («Previsión de desvío:»), así `/projects` ya no pide una previsión por tarjeta. Nada de riesgo en
  proyectos cerrados, completados, cancelados o archivados, y las cifras «En riesgo» y «>90 % presupuesto» (y sus
  filtros) solo cuentan los que siguen en marcha.
- **Números en el idioma (110):** los 71 `.toFixed()` de las pantallas pintaban «35.8» también en castellano. Pasan a
  `fmtFijo`/`fmtNumber` (idioma activo, formateador reutilizado). Regla nueva de ESLint
  `contec/sin-tofixed-en-pantalla` (error en pages y components; excepción por línea con motivo, solo las coordenadas
  del gráfico SVG del portal).
- **Contraste (111):** el contador del menú era invisible en slate (1:1). Pasa a `--text-2` (≥ 5,06:1 en los 6 temas) y
  los otros 8 textos con `--text-4` a `--text-3`. Vigilante que calcula el contraste de los pares de texto de cada tema
  y prohíbe `color: var(--text-4)`.
- **Idiomas del portal por demanda (131):** el portal descargaba los 8 diccionarios (632 KB) al abrirse, y también
  pantallas del operador que solo querían la lista de idiomas. Ahora cada idioma es un trozo aparte que se descarga
  al usarlo (el activo y el castellano de respaldo).
- **Peticiones al entrar (132):** el superadmin sin empresa elegida ya no pide de fondo `/settings/general`,
  `/ws/ticket` ni `/collaboration/notifications` (3×409 en cada entrada; el 409 `empresa_requerida` sigue siendo la
  respuesta correcta de una ruta de datos y abre el selector cuando la persona abre una pantalla). Quien no tiene
  `demanda.config` no pide el catálogo del configurador de demanda (403 en cada visita a Demanda).
- **Formularios (152):** el de gastos no repite la etiqueta como texto de ejemplo y la ayuda de kilómetros sale entera
  debajo del campo; «Eliminar» una persona pasa al menú «…» de su fila (componente nuevo del kit `MenuDeAcciones`,
  el mismo que ya usaba el cuaderno); «Primeros pasos» del portal sale debajo de la cabecera del inicio.
- **Errores tragados (153):** los 18 `.catch(() => {})`/`() => null` dejan rastro en la consola
  (`utils/registrarFallo`); si falla la subida de auditorías hechas sin conexión, se avisa a la persona (antes parecía
  subida).

### Avisos al actualizar

- Las capturas del manual de proyectos (`proyectos-lista`) y del portal cambian: rehacerlas con
  `python scripts/e2e.py --capturas`.

## 22-12-2026 — HSTS, portal sin datos personales en el navegador y API sin documentación en staging (PENDIENTE 150)

- La web envía HSTS cuando se entra por HTTPS (también detrás de un balanceador que lo indique con
  `X-Forwarded-Proto`).
- El portal de clientes ya no guarda en el navegador el nombre, el correo ni los identificadores de la persona; solo
  sus preferencias de idioma. Lo que guardaban versiones anteriores se borra al abrir el portal.
- Swagger/ReDoc/OpenAPI tampoco se publican en staging (se abren con `EXPOSE_API_DOCS=1`).

### Avisos al actualizar

- Si tu staging usaba `/api/v1/docs`, define `EXPOSE_API_DOCS=1`.
- Si el sitio aún no está listo para HTTPS permanente en todos sus subdominios, no lo sirvas por HTTPS con este nginx
  hasta que lo esté: HSTS se recuerda dos años en el navegador.

## 22-12-2026 — Los secretos guardados ya no dependen de SECRET_KEY (PENDIENTE 140)

- Los secretos cifrados sin KMS (integraciones, MFA, licencias…) tienen su propio llavero, `FIELD_ENCRYPTION_KEYS`,
  en vez de una clave derivada de `SECRET_KEY`. Lo guardado antes se sigue leyendo.

### Avisos al actualizar

- `setup start`/`update` genera `FIELD_ENCRYPTION_KEYS`. Después, una vez: `python scripts/recifrar_campos.py` (cuenta)
  y `python scripts/recifrar_campos.py --aplicar` (recifra). Mientras quede algo sin recifrar, no quites `SECRET_KEY`
  ni `SECRET_KEY_PREVIOUS`.
- Guarda `FIELD_ENCRYPTION_KEYS` con las demás claves del despliegue: sin ella, lo cifrado con ella es irrecuperable.

## 22-12-2026 — El registro de auditoría ya no frena a la empresa entera (PENDIENTE 128)

- Cada fila del registro de auditoría se encadenaba con la anterior de su empresa en el momento de escribirse, con un
  candado que duraba hasta el final de la transacción: una importación larga dejaba esperando a todo lo demás de esa
  empresa. Ahora se encadena justo antes de confirmar, con el candado solo ese instante. La cadena es la misma.

### Avisos al actualizar

- Ajuste nuevo `AUDITORIA_ENCADENAR` (`al_confirmar` por defecto; `al_insertar` vuelve al modo anterior).
- Quien lea `seq`/`entry_hash` de una fila de auditoría antes del commit de su transacción los verá vacíos.

## 22-12-2026 — Menos coste fijo por petición, Redis de caché aparte y exportador acotado (PENDIENTE 120 y 130)

- La API tiene 3 499 rutas y cada petición las recorría hasta tres veces (límite de peticiones, métricas y router):
  hasta ~10 ms de CPU por recorrido para rutas del final de la lista. Ahora un índice por prefijo deja solo las
  candidatas, con el mismo resultado.
- Tres middlewares de cada petición (errores, cabeceras de seguridad y registro) pasan a ASGI puro: una tarea y un
  canal de memoria menos cada uno. La duración registrada de una petición llega ahora hasta el último byte enviado.
- La caché va a su propio Redis (`redis-cache`, expulsa lo menos usado); el principal sigue siendo la cola de tareas y
  ya no se llena con caché.
- El exportador de métricas de PostgreSQL usa un rol de solo estadísticas con topes (15 s por consulta, 256 MB de
  temporales) en vez del superusuario.

### Avisos al actualizar

- `setup start`/`update` genera `MONITOR_DB_USER`/`MONITOR_DB_PASSWORD` y `migrate` crea el rol. Si despliegas sin
  `setup`, defínelas y ejecuta `python -m app.db.rls`, o el exportador no podrá conectar.
- Servicio nuevo `redis-cache` en el compose. Sin él la caché sigue funcionando en la memoria de cada proceso.
- Ajustes nuevos: `REDIS_CACHE_URL`, `MONITOR_DB_USER`, `MONITOR_DB_PASSWORD`, `MONITOR_DB_STATEMENT_TIMEOUT_MS`,
  `MONITOR_DB_TEMP_FILE_LIMIT_MB`.

## 22-12-2026 — PgBouncer y gunicorn con precarga, opcionales (PENDIENTE 118 y 119)

- Servicio `pgbouncer` (perfil `pgbouncer`) en modo transaction delante de la API: el servidor ve como mucho
  `PGBOUNCER_POOL` conexiones de la API, sean cuantos sean los workers y las réplicas (docs/DESPLIEGUE.md §H).
- `API_SERVIDOR=gunicorn` arranca la API con gunicorn y `--preload`: la app se importa una vez y los workers la
  comparten (deploy/gunicorn_conf.py). Por defecto sigue uvicorn.

### Avisos al actualizar

- Nada cambia si no se activan. Para PgBouncer: `COMPOSE_PROFILES=app,pgbouncer`, `API_DB_DIRECCION=pgbouncer:6432`
  y `DB_A_TRAVES_DE_PGBOUNCER=1`. Sin `DB_A_TRAVES_DE_PGBOUNCER=1`, PgBouncer rechaza la conexión de la API.
- Dependencias nuevas en Linux: `gunicorn` y `uvicorn-worker` (la imagen se reconstruye en `setup update`).
- Ajustes nuevos: `DB_A_TRAVES_DE_PGBOUNCER`, `DATABASE_DIRECT_URL`.

## 22-12-2026 — Tareas en segundo plano con topes y cola de pesadas (PENDIENTE 117)

- Toda tarea de Celery tiene tope de tiempo (30 min; 2 h las pesadas y las de documentos), ajustable.
- Si el worker muere a mitad, la tarea vuelve a la cola en vez de perderse (`acks_late`); cada proceso reserva una sola
  tarea, así una larga no deja cortas esperando detrás.
- Las tareas largas (reindexar, purgar empresas, entrenar modelos, cargar almacenes, retención) van a la cola
  `pesadas`; en docker-compose las atiende el nuevo servicio `worker-pesadas`, junto con las de documentos.
- Los resultados de las tareas ya no se guardan en Redis (nadie los leía).

### Avisos al actualizar

- **docker-compose**: aparece el servicio `worker-pesadas` y `worker` deja de consumir `documentos`. `setup start`
  lo levanta; si despliegas con otra herramienta, añade un worker con `-Q documentos,pesadas`, o lo pesado se queda
  en Redis.
- **Workers arrancados a mano**: añade `pesadas` a `-Q`, o deja vacío `CELERY_COLA_PESADAS`.
- Ajustes nuevos (todos con valor por defecto): `CELERY_TAREA_LIMITE_S`, `CELERY_TAREA_AVISO_S`,
  `CELERY_TAREA_PESADA_LIMITE_S`, `CELERY_TAREA_PESADA_AVISO_S`, `CELERY_COLA_PESADAS`, `CELERY_CONFIRMAR_AL_TERMINAR`,
  `CELERY_PREFETCH`, `CELERY_GUARDAR_RESULTADOS`, `CELERY_RESULTADOS_CADUCAN_S`.
- Entrega «al menos una vez»: tras una caída del worker, un correo o webhook que estaba a medias puede repetirse.

## 22-12-2026 — Rutas con sesión de sistema, auditoría inmutable y proyectos del cliente (PENDIENTE 106-108)

- **Rutas sin usuario** (webhooks, enlaces con token, entrada): las 88 revisadas una a una
  ([docs/seguridad/rutas_con_sesion_de_sistema.md](docs/seguridad/rutas_con_sesion_de_sistema.md)). Las que resolvían
  la empresa y no la publicaban ya lo hacen (GitHub/GitLab, Adobe Sign, OAuth de colaboración, `userinfo`, página de
  estado, entrada del portal y Slack). El token de BI embebido de una empresa ya no vale con el `org_id` de otra
  (401 `bi_token_otro_panel`); un aviso de Teams sin elementos da 403; el auditor externo de Auditorías ya no carga
  hasta 500 auditorías por petición.
- **Registro de auditoría**: el rol de la aplicación ya no puede borrar ni vaciar `audit_logs` ni escribir permisos de
  purga. La purga de una empresa tras su cuarentena la hace la función `purgar_auditoria_de_empresa` del dueño del
  esquema (solo con la cuarentena vencida y sin bloqueo legal).
- **Usuarios del portal**: sus proyectos llevan la empresa (con RLS). Dar a un usuario del portal un proyecto de otra
  empresa, o uno que no existe, da **400** al crearlo y **404** al editarlo (`proyecto_no_encontrado`); antes se
  ignoraba en silencio. El alta ya no hace una consulta por proyecto.
- UAT: caso nuevo UAT-POR-094 (docs/uat/20_portales_externos.md). Detalle: docs/seguridad/multitenant.md §10.

**Avisos al actualizar:**

- Migración **383** (`383_proyectos_del_cliente_con_empresa_y_purga_del_dueno`, con bajada): añade
  `client_user_projects.organization_id` NOT NULL, su índice (`CONCURRENTLY`) y su política, y **borra los accesos de
  usuarios del portal a proyectos de otra empresa** (los cuenta en el registro de la migración). Revisar ese aviso
  tras migrar.
- Los **REVOKE** al rol de la aplicación los aplica `python -m app.db.rls` (el servicio `migrate` del compose ya lo
  ejecuta) y la propia migración si `APP_DB_USER` está definido. Con un rol de aplicación propio, ejecutar
  `python -m app.db.rls` tras migrar. Cualquier script que borrara `audit_logs` con el rol de la aplicación dejará de
  poder hacerlo: la única vía es la purga de la baja.

## 22-12-2026 — Dinero exacto y moneda de la empresa (PENDIENTE 105 y 114)

- **Dinero en `Decimal` en las facturas** (antes `float` y `round(…, 2)`, que redondea al par y arrastra el error
  binario: el IVA del 21 % de 12,50 € salía 2,62 en vez de 2,63, y una factura de ¥1234,50 se cobraba en Stripe
  como ¥1234). Una sola utilidad,
  `app/core/dinero.py` (línea, IVA, totales, sumas, proporción, divisa, unidades menores; mitad hacia arriba, un solo
  redondeo por importe). La usan alta y edición de facturas, resumen por estado, cobros y pagos, rectificativas,
  facturas de hitos y recurrentes, vista previa desde imputaciones, Stripe (enlace y aviso), portal del cliente,
  envío a la contabilidad externa, informe multimoneda y las cifras de facturas del asistente.
- Las columnas de importe de `invoices` e `invoice_lines` se leen como `Decimal` (`MoneyExact`; mismo NUMERIC(18, 2)
  en la base, **sin migración**). La API **no cambia de forma**: los importes siguen saliendo como número JSON.
- Una línea de factura con un precio o una cantidad que no es un número da **422** (`dem_valor_no_valido`) en vez de 500.
- **Moneda de la empresa** (PENDIENTE 114): un cobro o pago de una factura sin moneda, y el pago del portal, toman la
  de su empresa en vez de «EUR». **Hora de quien pide**: el año y el mes por defecto de ausencias, OKR, saldos de
  vacaciones y la vista previa de numeración, la hora de los mensajes de prueba de Slack/Teams y la del PDF de
  campañas dejan de salir de la zona del servidor (`app/core/timeutil`; 12 `datetime.now()` sin zona → 0).
- Vigilantes: `tests/test_dinero_decimal_105.py` (casos de céntimos; servicios de facturación y cobro sin `float(`
  sobre importes; en el resto de `app/`, cuota que solo baja: `float(` sobre importes 315 → 272, `round(float(` 83 → 81)
  y en `tests/test_sin_hardcode.py` `or "EUR"` y `datetime.now()` sin zona. Detalle: docs/FACTURACION_COBROS.md
  §Dinero exacto.

**Avisos al actualizar:**

- Integraciones que leen la API: sin cambios (número JSON). Quien use los **servicios de Python** directamente
  (scripts, extensiones) recibe `Decimal` en los importes de facturas y líneas: operar con `float` da `TypeError`;
  convertir con `app.core.dinero` (`a_decimal`, `a_float`).
- Algunos importes pueden variar **un céntimo** respecto de lo calculado antes (casos de mitad exacta: antes al par o
  hacia abajo por el binario, ahora hacia arriba). Las facturas ya emitidas no se recalculan.

## 22-12-2026 — Tiempos límite en la base y control de admisión (PENDIENTE 100 y 101)

- **Tiempos límite de PostgreSQL** (antes ninguno: `SHOW` daba 0 y una consulta desbocada retenía su conexión para
  siempre). Cada conexión de la aplicación se abre con `statement_timeout` e `idle_in_transaction_session_timeout`:
  API 30 s y 5 min; worker de Celery (perfil «tareas») 15 min y 1 h; las tareas que corren dentro de la API usan los
  de tareas en su transacción. La analítica sigue con el suyo y las migraciones no llevan límite. Una consulta
  cortada devuelve **503 `operacion_demasiado_larga`** traducido (es/en/zh), no un 500.
- **Control de admisión** (con 60 peticiones a la vez y un worker, p95 de 19 s y 500 por pool agotado): cada proceso
  de la API deja dentro como mucho tantas peticiones como conexiones tiene su pool; la que no cabe espera hasta 2 s y
  si no, **503 `servidor_ocupado` con `Retry-After`** («vuelve a intentarlo en N s», traducido). El pool agotado da el
  mismo 503 en vez de 500. Fuera del control: WebSocket, `/health`, `/ready`, `/metrics` y estáticos. Métrica
  `contecflow_peticiones_rechazadas_por_carga_total{motivo}`.
- Pantallas: una consulta que recibe 503 `servidor_ocupado` se reintenta tras su `Retry-After` (antes, a 1 s fijo) y una `operacion_demasiado_larga` no se repite (repetirla tardaría lo mismo) (`frontend/src/lib/opcionesDeConsultas.ts`).
- Ajustes nuevos: `DB_STATEMENT_TIMEOUT_MS`, `DB_IDLE_IN_TRANSACTION_TIMEOUT_MS`, `DB_TAREAS_STATEMENT_TIMEOUT_MS`,
  `DB_TAREAS_IDLE_IN_TRANSACTION_TIMEOUT_MS`, `ADMISION_ACTIVA`, `ADMISION_MAX_PETICIONES`, `ADMISION_ESPERA_MAX_MS`,
  `ADMISION_REINTENTAR_TRAS_S`, `ADMISION_RUTAS_EXCLUIDAS`, `ADMISION_AVISO_CADA_S`, `API_HILOS`; en el compose,
  `API_LIMITE_CONCURRENCIA` (`--limit-concurrency` de uvicorn, apagado). Detalle y porqué: docs/RENDIMIENTO.md §8.

**Avisos al actualizar:**

- Una sentencia de la API que tarde más de **30 s** ahora se cancela (503 `operacion_demasiado_larga`); una
  transacción abierta sin actividad más de **5 min** cierra su sesión. Si alguna operación legítima lo necesita, subir
  `DB_STATEMENT_TIMEOUT_MS` o llevarla al worker; `0` devuelve el comportamiento anterior.
- Bajo carga, parte de las peticiones reciben **503 con `Retry-After`** en vez de esperar: es lo buscado. Para
  volver a lo de antes, `ADMISION_ACTIVA=false`.
- **Con PgBouncer** en modo transaction (no admite `options` en el arranque): poner los cuatro `DB_*_TIMEOUT_MS` a `0`
  y fijarlos en la base con `ALTER ROLE <rol_app> SET statement_timeout = '30s'` (y el resto).
- El nuevo plazo y el límite aplican al recrear `api`, `worker` y `migrate` (`docker compose --profile app up -d`).

## 22-12-2026 — Panel del empleado con métricas de serie certificadas (PENDIENTE 102)

- **Qué fallaba (medido en el e2e):** las 287 métricas que trae contecflow se sembraban «en borrador» y solo las veía
  quien gestiona el catálogo. El empleado y RR. HH. recibían 403 en su panel (25 en el e2e: horas imputadas ×6,
  tickets, SLA…), «Mi día» decía «La métrica «Horas imputadas» no está certificada» y el resumen ejecutivo
  (`exec_kpi_summary`) se quedaba sin sus 8 cifras.
- **Ahora:** una métrica de serie con la definición de fábrica tal cual, que compila (o cuyo cálculo existe), la
  **certifica el producto** al sembrarla: sin persona, con un evento `APPROVE` en la cadena de auditoría
  (`analitica.certificar.sistema`, con cada clave y su huella). Las de la empresa (creadas o editadas) siguen naciendo
  en borrador y las certifica un administrador distinto de quien las creó. Una versión nueva que cambia la definición
  de una de serie hace caducar la certificación anterior y certifica la nueva (los dos eventos auditados); las
  retiradas no se tocan. La ficha dice «Certificada: El producto (definición de fábrica)».
- **Panel:** si aun así una tarjeta no recibe la cifra oficial por estar sin certificar o retirada, quien no gestiona
  el catálogo ve solo «Dato del panel» (es/en/zh); quien lo gestiona ve el motivo y «Ver la métrica en el catálogo».
- **«Preguntar a los datos»:** el modelo ya no ve las métricas que exigen una capacidad que quien pregunta no tiene.
- **Informe de cumplimiento:** el control de certificación cuenta aparte `certified_by_product`.
- Rendimiento medido: la comprobación de las 287 definiciones tarda 1,5 s una vez por proceso (caché por huella);
  después, 14 ms; en una empresa ya al día no compila nada.
- Docs: [docs/MOTOR_ANALITICO.md §22](docs/MOTOR_ANALITICO.md), GRC en [INVENTARIO_GRC_BPM.md §7.56](docs/INVENTARIO_GRC_BPM.md);
  UAT-MIT-268 y UAT-BI-191; manual «Mi día» y «Preguntar y métricas».

**Avisos al actualizar:** sin migración. En el **primer arranque** tras actualizar, cada empresa ya sembrada pasa a
«Certificada» todas sus métricas de serie que estén en borrador con la definición de fábrica (queda un `APPROVE` por
empresa en la auditoría). Si una empresa quería alguna fuera de uso, que la **retire** (las retiradas se respetan).
Ya no hace falta certificar a mano `personas_activas` ni las 14 de auditorías (PENDIENTE 5).

## 22-12-2026 — Paginación real en 24 listados (PENDIENTE 116)

- Ausencias (mías y pendientes), automatizaciones, reservas (y sus claves de API y recurrentes), CAB (pendientes,
  ventanas, disparadores), cambios pendientes, calendarios de SLA y festivos de la CMDB, e-firma, tipos de incidencia,
  hitos (y su panel), OKR, tablas de tarifas, competencias (catálogo, de la persona e historial) y formación (cursos,
  inscripciones, certificaciones) recibían `page`/`page_size` y devolvían **todas** las filas con `meta.total` = las
  devueltas: la página 2 repetía la 1. Ahora: sin `page_size`, la lista entera hasta `LIST_MAX_ROWS` (como antes para
  quien no pagina); con `page_size`, la página pedida, el total real y `has_more`. E-firma pagina en SQL.
- `APIListResponse.pagina(items, page, page_size)`; vigilante `tests/test_paginacion_real_116.py` (ningún endpoint
  recibe `page` para no usarlo).

**Avisos al actualizar:** un cliente de la API que pedía `page_size` en estos listados y leía todo lo que llegaba
ahora recibe solo esa página (con `meta.total` real): que siga `has_more`.

## 22-12-2026 — Prueba de carga reproducible (PENDIENTE 104)

- `scripts/prueba_de_carga.py` y `make carga`: varias personas a la vez contra una API aislada (base y Redis propios,
  RLS, datos de volumen) o contra una instalación (`contra`, solo lectura salvo `--escritura`). Mide pet/s,
  p50/p95/p99, errores y rechazos 503 por nivel y por ruta; configuración y umbrales en
  `docs/rendimiento/carga.json`; sale con código 1 si no cumple. docs/RENDIMIENTO.md §9.
- `scripts/datos_de_volumen.py`: `limpiar` y `levantar` borran también los volúmenes (`docker rm -fv`; dejaban unos
  450 MB por pasada).

**Avisos al actualizar:** ninguno.

## 22-12-2026 — Errores sin texto interno, tests que comprueban algo y topes de página con nombre (PENDIENTE 112, 113 y 115)

- **112.** 38 sitios devolvían `{"error": str(exc)}` y 7 más metían la excepción en un texto: el mensaje interno (en
  inglés, con URLs, cuerpos de respuesta de terceros o detalles de la base) llegaba a la API, a la pantalla, a la IA, a
  los historiales de flujos y automatizaciones y al registro de sincronización de conectores. Ahora
  `app/core/resumen_de_error.resumen_de_error(exc)` devuelve `error` (texto del catálogo), `code` y `params`, que la
  interfaz traduce; el detalle queda en el registro. Un tercero que responde con estado HTTP sale como
  `servicio_externo_http` («DocuSign ha respondido con el estado HTTP 401…»), sin su cuerpo (mismo criterio que la
  CMDB desde el 09-12). Los errores de los conectores ETL redactados a mano pasan a códigos traducidos
  (`etl_entidad_no_soportada`, `etl_falta_url`, `etl_ruta_de_datos_sin_campo`, `etl_conector_desconocido`).
  Vigilante: `tests/test_sin_hardcode.py::test_sin_error_con_texto_de_excepcion`.
- **113.** `test_mark_notification_as_unread` era solo `pass` y pasaba siempre: ahora crea el aviso y comprueba que
  marcarlo como no leído borra la fecha de lectura. Vigilante nuevo `tests/test_tests_comprueban_algo_113.py`: ningún
  test vacío y no crecen los tests sin ninguna comprobación (30 medidos, la mayoría «no lanza»).
- **115.** Los 64 topes numéricos de `limit`/`page_size`/`top_n` (40 ficheros) usan constantes con nombre de
  `app/core/constantes.py`: `MAX_TAMANO_DE_PAGINA` (200), `MAX_SUGERENCIAS` (50), `MAX_LISTA_LARGA` (500),
  `MAX_LISTA_COMPLETA` (1000), `MAX_LISTA_SIN_PAGINAR` (2000), `MAX_EXPORTACION_POR_PETICION` (5000). El vigilante
  vigila cualquier número, no solo `le=200`, y ya no exime a Jira.

**Avisos al actualizar:** quien lea por API el campo `error` de estas respuestas (pruebas de conexión, sincronización
de conectores, flujos, e-firma, tipos de cambio) recibe el texto del catálogo y puede usar `code`/`params`. Los topes
que eran 100 o 120 pasan a 200 y los de 20 o 30 a 50 (se admite más, no menos).

## 22-12-2026 — Vulnerabilidades aceptadas con motivo (PENDIENTE 103)

- `pip-audit` encontró **CVE-2026-137940** en Pillow 13.0.0 (`ImageMath`: división o módulo INT32_MIN/-1 en
  imágenes de modo I tumba el proceso). contecflow no usa `ImageMath` (0 usos): no hay exposición. Aún no hay versión
  corregida.
- Registro único `docs/seguridad/vulnerabilidades_aceptadas.json`: una vulnerabilidad solo deja de bloquear si tiene
  motivo, el código vulnerable no se usa, la versión coincide con el lock y no ha caducado (máx. 90 días).
  `scripts/release.py` la deja en el informe como `aceptadas`; `scripts/ci_local.sh` y `make pip-audit` la ignoran
  con `--ignore-vuln` solo mientras está vigente. `python scripts/vulnerabilidades_aceptadas.py --listar`.

**Avisos al actualizar:** ninguno. Cuando salga la versión de Pillow que la corrige, subirla en los locks y quitar
la aceptación (el vigilante avisa si la versión del lock cambia).

## 21-12-2026 — Importar desde Excel (PENDIENTE 98 y 99)

- **Importar** en las listas de Clientes, Proyectos, CMDB y Configuración › Usuarios y roles: carga desde un Excel
  (.xlsx) de **clientes y contactos**, **personas** (rol, departamento y responsable), **proyectos y tareas** y
  **activos de la CMDB**. Plantilla con la cabecera en el idioma de quien la pide (es, en o zh), una fila de ejemplo y
  la hoja «Valores admitidos». La revisión no guarda nada: por fila, nueva, ya existe (no se duplica) o con errores
  (columna y motivo traducidos); las referencias van por código, nombre, NIF o correo, nunca por identificador.
- Al importar: una sola transacción (todas las filas nuevas o ninguna; si una falla, dice cuál), con los servicios de
  alta de cada ficha (validaciones, numeración, cupos del plan, permisos) y un `CREATE` por registro en la cadena de
  auditoría (`origen: importacion`) más un `IMPORT` con el resumen. El fichero no se guarda (el de personas lleva datos
  personales y se avisa).
- **Una sola importación (PENDIENTE 99).** Dos tipos más, los que solo tenía la importación CSV antigua:
  **imputaciones de horas** (fecha, proyecto y tarea por su código, horas, descripción, facturable, tipo de trabajo) y
  **gastos** (fecha, categoría del catálogo de la empresa por su nombre o clave, descripción, importe, moneda, proyecto,
  facturable, país, ciudad, notas). Son **de quien importa**, como su alta a mano: cada fila pasa por
  `crear_imputacion_validada` (cierre de periodo, fecha futura, pertenencia, estado del proyecto y la tarea, tarifa,
  topes diario y semanal, duplicados, horas extra, coste congelado y hoja semanal) o por `create_expense_record`
  (importe > 0, proyecto cerrado o inactivo, externos solo en sus proyectos, numeración EXP); los gastos entran en
  **borrador** y las políticas y la aprobación se aplican al enviarlos desde «Mis gastos». La vista previa ya aplica
  esas reglas sin guardar (fecha, pertenencia y estados, horas, importe, moneda, categoría).
- Botón **Importar** también en **Tiempo** (`/time`, mis imputaciones) y **Gastos** (`/expenses`, mis gastos).
- **Ajustes › Importar datos** pasa a ser el lanzador del mismo asistente para los seis tipos (cada uno solo para quien
  puede darlo de alta a mano), con el **historial**: cada importación confirmada (o que no entra) deja su trabajo en
  `import_jobs` con el tipo, las filas, lo dado de alta, los errores (código traducible), quién y cuándo; sin el
  fichero ni su nombre. Mismo menú, misma ruta y mismos roles que antes.
- **Permisos coherentes:** importar cada tipo pide exactamente lo mismo que darlo de alta. Clientes pasa de
  `clientes.gestionar` (jefes de equipo y RRHH veían el botón y cada fila fallaba: el alta es de admin y PM) a
  `clientes.dirigir`; imputaciones, solo la sesión (como `POST /imputations`); gastos, `gastos.trabajar` (como
  `POST /expenses`).
- Documentación: [docs/IMPORTAR_DESDE_EXCEL.md](docs/IMPORTAR_DESDE_EXCEL.md); UAT-CLI-156/157, UAT-PRY-357/358,
  UAT-SOP-104, UAT-CFG-303/304 y (99) UAT-MIT-266/267 (imputaciones y gastos), UAT-CFG-137 (pantalla lanzadora e
  historial; antes, la CSV) y UAT-CLI-157 (permiso de clientes); manual `/ayuda` «Importar desde Excel» (ahora para
  todos: también horas y gastos propios) e «Integraciones» (es; en y zh traducidas a mano, «sin revisar»);
  `docs/INVENTARIO_GRC_BPM.md` §7.51 y `docs/BPM.md` §33.

### Avisos al actualizar

- **Sin migración.**
- Rutas nuevas (12): `GET …/import/template`, `POST …/import/preview` y `POST …/import/confirm` (multipart, campo
  `file`) bajo `/clients` (`clientes.gestionar`; desde el 99, `clientes.dirigir`), `/users` (`personas.administrar`), `/projects` (`proyectos.dirigir`)
  y `/sd/cmdb` (`cmdb.gestionar`).
- Ajustes nuevos: `IMPORTAR_MAX_FILAS` (2000) e `IMPORTAR_MAX_MB` (5).
- Códigos de error nuevos `importar_*` (13), en es, en y zh.
- La lectura de .xlsx de las tablas de referencia de las políticas pasa al lector común
  (`app/services/importacion/lector.py`): mismo resultado, 422 `fichero_ilegible` si está dañado.
- **Se retira la importación CSV antigua (PENDIENTE 99)**: fuera `GET /billing-reports/import/template/{entity_type}`,
  `POST /billing-reports/import/validate` y `POST /billing-reports/import/execute` (insertaban por debajo, sin los
  servicios de alta), su servicio `app/services/billing_reports_service/importacion.py`, el perfil de subida
  `CSV_IMPORT` y `importApi` del frontend. Quien las llamara por la API pasa a las de Excel de cada tipo
  (`…/import/template|preview|confirm`). Los proyectos, tareas y personas antes importables por CSV tienen ya su
  importación desde Excel; las imputaciones y gastos ya no se importan en nombre de otra persona (el alta a mano
  tampoco lo permite).
- Se queda `GET /billing-reports/import/jobs` (`integraciones.importar`), ahora con `created_by_name`, `creados` y
  `repetidas`; los trabajos antiguos siguen visibles (su tipo en inglés: projects, tasks, users, imputations, expenses).
- Rutas nuevas (99, 6): `GET /imputations/import/template`, `POST /imputations/import/preview` y `/confirm` (solo
  sesión) y `GET /expenses/import/template`, `POST /expenses/import/preview` y `/confirm` (`gastos.trabajar`). Las 3 de
  `/clients/import` pasan de `clientes.gestionar` a `clientes.dirigir`.
- Ajuste nuevo (99): `IMPORTAR_ERRORES_EN_HISTORIAL` (50), errores que guarda como mucho el historial de cada
  importación. **Sin migración** (la tabla `import_jobs` ya existía).

## 21-12-2026 — Restos del 95 (PENDIENTE 99, migración 381)

- **Correo o usuario de otra empresa → 409, no 500.** Dar de alta (pantalla, SCIM, externos) o cambiar el correo de una
  persona al de alguien de otra empresa acababa en `IntegrityError` (500): las comprobaciones solo ven a las personas de
  la empresa propia. Ahora lo frena el índice único dentro de un punto de guardado (`user_service.guardar_usuario`) y
  responde 409 `email_ya_registrado` / `usuario_ya_existe`, sin decir de quién es; en un trabajador subcontratado el
  correo simplemente no cambia.
- **Migración 381:** crea los índices `ix_portal_api_claves_creado_por` e `ix_portal_integraciones_creado_por`, que el
  modelo declaraba desde el 13-12 y la 340 no creaba (la paridad Alembic ↔ modelos en PostgreSQL daba 2 diferencias
  reales). La 379 (reglas SoD) quedó probada en PostgreSQL: sube y las pruebas de RLS pasan.
- **Idioma por defecto del portal en la ficha del cliente:** solo ofrece los idiomas activos de la empresa (PENDIENTE 97);
  uno inactivo → 422 `portal_idioma_por_defecto_inactivo`.
- **Catálogo de errores:** 21 códigos y 1 entidad escritos a mano dentro del bloque generado pasan a su fuente
  (`scripts/codemods/errores_con_codigo/restos_a_mano_2026_12_21.json`): `--sincronizar` ya no se para.
- **Clases CSS sin significado (resto del 95):** 1.819 clases `-box-N`, `-row-N`, `-txt-N`, `-grid-N`… pasan a nombres que
  dicen qué son (`.grc-fila-capa`, `.portui-barra-superior`…) en CSS, JSX, pruebas y e2e; se borran 281 reglas CSS sin ningún uso
  y se fusionan 8 reglas idénticas. Solo cambia el nombre: sin cambios visibles.
- **Piezas hechas a mano → kit (resto del 95):** pies, botones, barras, celdas, insignias, avisos, esqueletos y
  rejillas con CSS propio pasan a `PieDeModal` (nuevo `enLinea`), `Button`/`IconButton`/`Tabs`/`Segmentado`/`Chip`,
  `BarraDeProgreso` (nueva; `LoadBar` la usa), la densidad de la tabla, `StatusBadge`, `Aviso`, `Esqueleto` y
  `ui-rejilla-campos`; se borran 219 clases CSS muertas en 77 hojas y el relleno propio de 122 clases de celda. Vigilante
  nuevo `piezas` (6 reglas a 0) y sexta regla de rejillas (GUIA_DE_DISENO §8.12). Mismo aspecto con los tokens del kit.
- **Vigilante del kit a 0 tras el renombrado (22-12):** los nombres nuevos destaparon 14 piezas a mano y pasan al kit,
  sin tocar reglas ni cupos: botones de la cabecera del chat flotante → `IconButton variante="caja" tamano="xs"`;
  «Crear» y «Comando de voz» de la barra superior y «Crear» del portal → `IconButton variante="caja"` (32 px; solo el
  color propio en la hoja); «Cerrar sesión» y «Desplegar menú» del lateral del portal → `Button secondary` e
  `IconButton caja md`; «Esc» de la búsqueda global → `Button secondary sm` (con nombre accesible); «Descargar» de
  documentos del portal → `EnlaceBoton`; interruptor «Facturable» de Imputar → `Switch`; acciones de la ficha de
  factura → `footer` del `Modal` (Borrar a la izquierda, principal al final); casillas NPS al `--alto-control`; trampa
  del acceso → `u-sr-only`; el círculo del micrófono se llama `vocomo-indicador-microfono` (no es un botón); iconos
  sin `size` dentro de botones y sin `size` en el pie en línea del RGPD del portal. Se borra el CSS muerto.
- **La baja de una empresa borra también sus ficheros (RGPD).** La purga tras la cuarentena borraba todas sus filas y
  dejaba en los almacenes sus documentos y versiones, adjuntos del chat, logotipo, actas, justificantes, informes y
  certificados del portal y audio de reuniones. Ahora (`app/services/ficheros_de_empresa.py`), antes de borrar las
  filas recoge las claves de las 7 columnas que las guardan (lista única `COLUMNAS_CON_FICHERO`, una consulta por
  tabla) y sus destinos (también su S3 propio); tras el `commit` las borra en todos los destinos y barre sus carpetas
  (`documents/<empresa>/`, `portal_valor/<empresa>/`, las del chat y las de reuniones) con `delete_prefix` nuevo en
  disco y S3 (`list_objects_v2` paginado + `delete_objects`). Una clave que también apunta otra empresa no se toca. Un
  fichero que falla no deshace la purga: queda en el registro con su clave, se cuenta y la tarea diaria no queda en
  SUCCESS. El resumen (filas y ficheros: borrados, en carpetas, fallidos, compartidos) va al registro y al resultado
  de la tarea. Con un bloqueo legal activo no se borra nada. Las grabaciones del portal guardadas en el servidor llevan
  ya la empresa en la clave. Vigilante: `tests/test_ficheros_de_empresa_99.py` (columna con nombre de clave sin
  declarar, o fichero nuevo que escribe en un almacén sin decir dónde guarda la clave).

- **Arreglos que destapó la prueba final:**
  - Rectificativas: aprobar una rectificativa de hoy desde la bandeja entre la medianoche local y la UTC daba «fecha
    no válida» (se comparaba con el día UTC del servidor); ahora cuenta el día de la empresa.
  - Importar desde Excel: con SQLite, soltar el punto de guardado de un alta confirmaba lo anterior y rompía el «todo
    o nada»; la importación va dentro de un punto de guardado exterior. Un fallo no previsto en una fila da 422 con su
    fila (antes 500) y la vista previa enseña todos los errores de cada fila a la vez.
  - Ciclos de imports cortados (cobros ↔ rectificativas, presupuestos, importación) y el mes en curso de los
    presupuestos en `presupuestos_mes`; reservas recurrentes con la capacidad literal del catálogo.
  - `scripts/probar_lo_tocado.py`: eslint por tandas (con cientos de ficheros Windows cortaba la línea de comandos).

### Avisos al actualizar

- `alembic upgrade head` (381): solo crea dos índices; sin pérdida de datos.
- Quien dependiera del 500 al repetir un correo de otra empresa recibe ahora 409.
- `baja_de_empresa_service.purgar` devuelve ahora `{"filas": {...}, "ficheros": {...}}` (antes solo las filas por
  tabla); cada entrada del resultado de la tarea diaria lleva además `files`. Las empresas ya purgadas antes de esta
  versión dejaron sus ficheros: sus carpetas `documents/<id>/` se pueden borrar a mano (ya no hay fila que las use).

## 21-12-2026 — Logotipo de cada empresa (PENDIENTE 96, migración 380)

- **Configuración › Empresa › Marca:** cada empresa sube su logotipo (PNG, JPEG o WebP; tamaño máximo en el ajuste
  `MARCA_LOGOTIPO_MAX_MB`, 1 MB de fábrica, también por empresa), lo cambia o lo quita. Sale en la **cabecera** de la
  aplicación, en los **PDF** (facturas, informes tabulares y programados, cuaderno, resumen de demanda, informes y
  certificados del portal) y en el **portal de clientes** (si la empresa cliente no tiene logotipo propio). Sin
  logotipo, todo como antes.
- Seguridad: se valida el tipo real por sus bytes y abriendo la imagen (SVG no: puede llevar script); el fichero va al
  almacén de la empresa con la empresa en la ruta y solo lo sirve la API a la gente de esa empresa (otra empresa: 404)
  y a sus clientes del portal (la empresa sale de su sesión). Subir y quitar quedan en la cadena de auditoría con tipo,
  tamaño y huella SHA-256.
- Rendimiento: la URL del logotipo viaja en la marca que la cabecera ya pedía (ninguna petición ni consulta más); la
  imagen lleva versión en la URL y caché privada del navegador (`MARCA_LOGOTIPO_CACHE_S`), y los bytes van a la caché
  común (Redis o memoria) para los PDF.
- Documentación: UAT-CFG-300 a UAT-CFG-302 nuevos y UAT-CFG-012 y UAT-CFG-022 al día (`docs/uat/19_configuracion.md`);
  manual `/ayuda` «Empresa» (es, en y zh, traducidas a mano y «sin revisar»); `docs/INVENTARIO_GRC_BPM.md` §7.50.

### Avisos al actualizar

- **Migración 380** (`380_logotipo_de_empresa`): columna `org_brandings.logo_clave` (nula). Con `downgrade`.
- Rutas nuevas: `GET`, `POST` (multipart, campo `file`) y `DELETE /orgs/{org_id}/branding/logotipo` (subir y quitar con
  `org.administrar`) y `GET /portal/servicio/marca/logotipo` (sesión del portal). `GET /orgs/{org_id}/branding` trae
  `tiene_logotipo`, `logotipo_url`, `logotipo_max_mb` y `logotipo_tipos`; `GET /portal/servicio/marca` da en
  `logo_url` la ruta del logotipo subido si lo hay (si no, el enlace externo de antes). `DELETE /orgs/{org_id}/branding`
  borra también el fichero del logotipo.
- Errores con código de siempre: `fichero_vacio` (400), `fichero_demasiado_grande` (413), `subida_extension_no_permitida`
  y `subida_tipo_no_permitido` (415), `no_encontrado` (404).
- Ajustes nuevos en `Settings`: `MARCA_LOGOTIPO_MAX_MB` (también en vivo, grupo `ui_branding`) y `MARCA_LOGOTIPO_CACHE_S`.

## 21-12-2026 — Idiomas del portal por empresa (PENDIENTE 97)

- **Configuración › Idiomas › Portal:** cada empresa marca cuáles de los 8 idiomas del portal de clientes ofrece
  (al menos uno) y elige el de por defecto entre los marcados. Los idiomas de la aplicación interna (español, inglés y
  chino) no cambian: siempre activos.
- **Portal de clientes:** el selector de idioma solo enseña los activos. Un cliente que tenía guardado un idioma que
  se desactiva ve el de por defecto; quien no eligió, el de su navegador si está activo y, si no, el de por defecto.
- **Avisos y correos al cliente** (campana del portal, invitación y restablecimiento de contraseña): en su idioma si
  está activo; si no, en el de por defecto.
- Sin migración: dos ajustes por empresa (`PORTAL_LANGUAGES` y `PORTAL_DEFAULT_LANGUAGE`, grupo `portal_idiomas`),
  leídos con la caché de ajustes (ninguna consulta más por petición del portal). Cambio auditado en la cadena.

### Avisos al actualizar

- De fábrica no cambia nada: sin elegir, el portal ofrece los 8 idiomas.
- Nuevas rutas `GET` y `PUT /settings/portal-languages` (capacidad `org.administrar`). El `PUT` guarda los dos ajustes a
  la vez y responde 422 con código (`portal_idiomas_sin_activos`, `portal_idioma_por_defecto_inactivo`,
  `portal_idioma_no_admitido`); por `PUT /settings/runtime/portal_idiomas/{clave}` rige la misma regla.
- `/portal/auth/me` y la entrada al portal traen `idiomas_activos` e `idioma_por_defecto`; `language`,
  `idioma_de_la_empresa` e `idioma_de_la_instalacion` salen ya dentro de los activos. El eslabón de la empresa es el
  idioma del portal de la empresa cliente si está activo y, si no, el de por defecto del portal (antes podía ser
  cualquiera de los 8).

## 21-12-2026 — Reglas SoD con código y nombre (migración 379)

- **GRC › Separación de funciones:** cada regla tiene código (SOD-001…, con su serie en Configuración › Numeración),
  nombre y descripción. La lista y los conflictos detectados muestran «SOD-001 · Nombre»; las reglas de serie salen con
  su nombre en el idioma de quien mira. El nombre es obligatorio; la descripción pasa a ser opcional.
- **Diseño:** 656 nombres de clase CSS sin significado (`layout-m14`…) pasan a nombres que dicen qué son, y se borran
  139 reglas CSS que no usaba nada. Con nombres reales el vigilante del kit vio cuatro pies de modal hechos a mano en
  Evaluaciones, que ahora usan el pie estándar.
- **Pruebas extremo a extremo más rápidas:** el recorrido de pantallas por rol y el de las capturas del manual navegan
  como el menú, sin recargar la aplicación en cada pantalla, y esperan a que la pantalla quede quieta, no un silencio
  fijo de red.

### Avisos al actualizar

- La migración 379 numera y nombra las reglas SoD existentes por empresa, en orden de alta.
- `POST /grc/sod-rules` exige `name` (422 si falta o va vacío); `code` lo asigna el sistema y no se puede cambiar.
  `GET /grc/sod-rules` sale ordenado por código. `/grc/sod-check` y las infracciones traen `rule_code` y `rule_name`.

## 21-12-2026 — Un solo asistente en el portal, detalle de los playbooks y Gantt al bajar

- **Portal de clientes: un solo asistente.** Había tres («Pregunta a tu cuenta» en el menú, la pestaña «Asistente» de
  Soporte y la burbuja de abajo a la derecha). Ahora es uno, con un icono en la barra superior como en el backoffice.
  Responde sobre la cuenta, los proyectos y la documentación, propone tickets o peticiones que el cliente confirma, se
  puede valorar cada respuesta y «Hablar con una persona» pasa al chat en vivo con el resumen de lo preguntado.
  Soporte se queda con Mis tickets, Base de conocimiento, Comunicados y Chat en vivo. Las conversaciones entran ya en
  la copia y la supresión de datos personales (RGPD). Cada pregunta hace una sola llamada a la IA (elige qué
  consultar; los datos los saca el servidor con los permisos del cliente) y 30 consultas a la base, las mismas con
  pocos o muchos datos: la empresa, los proyectos del cliente y las políticas de IA se leen una vez por petición.
- **Diseño igual en todas partes**: el vigilante del kit queda a cero. Iconos sin tamaño propio dentro de botones,
  vacíos con el componente estándar, selectores de contexto y avisos de configuración del kit, y cinco fichas que se
  abrían extragrandes (incidente, alerta, activos, despliegues y valor) pasan al ancho grande normal.
- **Playbooks del agente autónomo** (Service Desk): cada playbook se abre en su detalle con las palabras y categorías
  que lo activan, la prioridad máxima y sus pasos. También los de serie y para quien no puede editarlos; antes los de
  serie no tenían forma de verse y los propios solo los abría un administrador para editarlos.
- **Revisión de trucos y puntos ciegos (PENDIENTE 94).** Los gastos con importe cero o negativo ya no se guardan
  (salvo los de kilometraje, cuyo importe calcula el servidor). Un campo personalizado obligatorio vacío ya no se
  guarda. Las consultas a Salesforce y QuickBooks solo aceptan entidades del catálogo, y cada entidad de Salesforce
  pide sus propios campos (antes pedía los de Oportunidad a todas). Las pruebas que aceptaban cualquier respuesta o se
  saltaban según los datos de partida comprueban ahora lo que toca. El vigilante del aislamiento entre empresas ve
  también el SQL escrito a mano y el motor analítico tiene sus excepciones fichero a fichero. El vigilante del kit ve
  los valores fijos dentro de ternarios, los tamaños de icono en constantes y los selectores de contexto con cualquier
  nombre: en Gastos (equipo), Jira y la predicción de abandono de BI, el proyecto o el cliente pasan a la tarjeta de
  contexto, y los iconos del menú lateral pasan de 13 a 14 px.
  También arreglado: la salud de un cliente solo la ve quien dirige clientes; un proyecto con código repetido ya no se
  crea sin empresa; reservas y políticas dejan rastro en la auditoría; los webhooks solo aceptan eventos que existen;
  las reglas SoD no se duplican; un Excel dañado al importar tablas da un aviso claro y no un error del servidor; en
  tareas, los campos personalizados obligatorios se piden antes de guardar. Ningún estilo cambia ya desde JavaScript
  (pasan a CSS: el foco de los campos, los resaltes al pasar el ratón y el bloqueo del menú en el móvil).
- **Arreglado:** en el Gantt, al bajar, los nombres de las tareas no aparecían hasta volver a subir y bajar. La columna
  de nombres ahora tiene el mismo alto que el diagrama y la rueda del ratón sobre ella desplaza los dos.

### Avisos al actualizar

- Se retiran las rutas de los tres asistentes antiguos del portal (`/portal/valor/asistente…`,
  `/sd/portal-assistant/…`, `/portal/ai-chat…` y `/portal-ai/chat`): las sustituye `/portal/asistente`. Solo las usaba
  el propio portal; detalle en `docs/integraciones/RUTAS_OBSOLETAS.md`.
- Los gastos con importe 0 o negativo (sin kilómetros) dan 422 (`mayor_que` sobre `amount`) por API e importación.
- Se retira `POST /automations/test-trigger` (solo existía para un test).
- Se retira el ajuste `SD_PORTAL_ASSISTANT_MAX_TOKENS` (el tope del asistente es `PORTAL_ASISTENTE_CUENTA_MAX_TOKENS`); si
  sigue en un `.env`, se ignora.
- Se retira la función «Asistente del portal» (`portal_assistant`) del Hub de IA → «Por función»: quien tuviera ahí un
  proveedor o modelo debe ponerlo en «Portal de valor»; la ruta guardada se ignora.
- `/clients/{id}/health-composite` y `/customers/{id}/health-composite` exigen ahora la capacidad `clientes.dirigir`.
- Crear un proyecto con un código propio que ya existe da 409 `proyecto_codigo_repetido` (antes se le ponía otro código
  sin avisar).
- El catálogo de eventos de webhook es el de lo que de verdad se emite (38). Salen seis que nunca se emitían
  (`project.closed`, `task.status_changed`, `sprint.started`, `sprint.closed`, `timesheet.submitted`,
  `timesheet.approved`): las suscripciones guardadas siguen, pero editar un webhook con alguno de ellos da 422
  `webhook_evento_no_valido` hasta quitarlo.
- Las reglas SoD duplicadas (también A–B frente a B–A) dan 409 `sod_regla_repetida`.
- Las estadísticas de la autorresolución diaria traen `failed_tickets`; un fallo general ya no devuelve ceros.

## 18-12-2026 — Todo lo que se puede editar tiene su pantalla

- **Tareas recurrentes:** pestaña «Recurrentes» en Tareas para crear, editar, pausar y borrar las tareas que se repiten
  (cada día, semana, mes o cada N días), con la próxima vez que salen. Solo las ve el personal interno; antes la lista
  la podía pedir cualquier sesión.
- **Facturas recurrentes:** pestaña en Facturación para darlas de alta, cambiarlas, pausarlas y borrarlas. Las
  facturas ya emitidas se quedan. Ahora piden el permiso de facturación (antes, el de reservas).
- **Sprint:** las tareas de la ficha del sprint se ordenan con «Subir» y «Bajar».
- **Chat:** se edita el nombre y la descripción de un equipo; lo que se escribe y no se envía se guarda solo y sigue
  ahí al volver; los ajustes de retención se cambian desde la administración del chat.
- **Service desk:** el aprovisionamiento de un servicio del catálogo se configura paso a paso. El paso «asignar grupo»
  se elige de la lista y ahora asigna el grupo de verdad. Desde la ficha de un ticket que viene de un servicio con
  aprovisionamiento, «Aprovisionar» lo ejecuta a mano y dice cuántos pasos salieron bien. Los campos dinámicos del alta de ticket (etiqueta,
  obligatorio, opciones) se editan desde su asistente.
- **Webhooks:** el flujo que dispara un webhook entrante se edita (estado y reintentos de cada paso). Debajo, la lista
  de todos los flujos de automatización, también los que no dispara ningún webhook: editar, ejecutar ahora, ver su
  historial y borrar. Ejecutar y borrar quedan en la auditoría.
- **BI:** la entrega de un informe programado se configura en Informes → Programados. Nueva sección de Configuración
  «Incrustación de indicadores» (`/settings/bi-incrustacion`) con los sitios que pueden incrustarlos y la entrada con
  SSO externo.
- **Seguridad:** la configuración multicanal ya no devuelve el secreto del correo entrante, ni las entregas de BI las
  URL de webhook. Ordenar un sprint de otro proyecto o empresa responde que no existe. Editar el espacio de trabajo
  del chat pide administrar la colaboración. Todas estas ediciones se validan y quedan en la auditoría.

## 17-12-2026 — Restos del manual: grupos de Entra de una lista, permisos por su nombre y ficheros iguales en todas partes

- **SSO de Microsoft:** los grupos se eligen de una lista con su nombre, para dar un rol según el grupo y para la
  asignación del portal. Antes había que pegar el identificador de cada uno. Necesita que la aplicación tenga en Entra el
  permiso `GroupMember.Read.All`; sin él, la pantalla lo dice y deja pegar el identificador como hasta ahora. El rol
  según el grupo ya no se escribe como texto `grupo=rol`: se añade una fila y se eligen el grupo y el rol.
- **Explicar acceso** se pregunta por un permiso, con su nombre en castellano, inglés o chino, y opcionalmente un
  proyecto. Antes se elegía una operación de la API y su nombre solo salía en castellano. Las elevaciones de permisos
  también enseñan el nombre en el idioma de quien mira.
- **Condiciones de las automatizaciones:** los campos de lista cerrada (estado, prioridad, tipo, fase, flujo…) ofrecen
  sus valores con su nombre en vez de pedir que se escriba el código.
- **Clave automática** en los niveles de clasificación y en las plantillas del cuaderno: sale del nombre.
- **Campos de fichero:** todos usan el mismo botón, con el texto en el idioma de la aplicación y el nombre del fichero al
  lado (demandas, portal de demandas, proveedores y su portal, activos, conciliación de facturas, idiomas y cadena de
  auditoría). Antes algunos usaban el del navegador, que escribe «Choose file» en su propio idioma.
- **Arreglado:** se podía inscribir dos veces a la misma persona en un curso sin terminar.
- **Arreglado:** un CI con entorno «PRO», «prod» o «Production» salía con tres entornos distintos y sin traducir. Ahora se
  guarda con una sola clave y se lee «Producción» (también «DR» para recuperación ante desastres).
- **Arreglado:** en la página de estado, abrir un componente con alguna incidencia publicada daba error.
- **Contratos con IA:** el análisis se enlaza con el contrato de la aplicación desde su ficha (migración 378).
- **Tipos estrictos:** la comprobación estricta de TypeScript (`npm run typecheck:strict`) vuelve a quedar a cero.

## 17-12-2026 — Facturas rectificativas (migración 377) e instalación en Linux

- **Rectificar** en la ficha de una factura emitida, tenga o no cobros: se elige el motivo y sale un borrador con todo en
  negativo, con serie propia (`REC-2026-0001`, configurable en Numeración). Se emite entera o se deja solo lo que se
  corrige. Lo que no se había cobrado se compensa solo; lo cobrado de más queda **pendiente de devolver** y se apunta la
  devolución en la misma ficha. Se puede pedir que las horas e hitos vuelvan a estar por facturar.
- El PDF dice a qué factura rectifica y por qué, en los 8 idiomas. El cliente la ve en su portal. A Xero va como nota de
  crédito y a QuickBooks como `CreditMemo` (hecho según su documentación; sin probar con una cuenta real).
- Presupuestos, rentabilidad, paneles y analítica dan el neto.
- **Arreglado:** con el mes de la factura cerrado no se podía apuntar un cobro ni llegaba el de la pasarela.
- **Arreglado:** lo pendiente de cobro en el panel, el asistente, el portal y los enlaces de pago contaba la factura entera
  aunque tuviera cobros a cuenta. Ahora es lo que falta.
- **Arreglado:** el PDF de factura escribía los importes a la inglesa (`1,234.50 €`) en todos los idiomas y partía palabras en
  el título y en las cabeceras. Ahora usa los separadores del idioma y cada columna mide lo que necesita.
- **Arreglado:** seis métricas de alerta salían con «Timesheets» en castellano; ahora dicen «Hojas de horas».
- **`./setup.sh demo` en un Linux limpio:** si falta Docker lo instala y sigue en la misma orden; antes pedía cerrar la
  sesión y, si no se hacía, esperaba 3 minutos y decía que Docker no arrancaba. El resumen final dice con qué usuario se entra.

## 17-12-2026 — Paneles al instante mientras nada cambie (migración 376)

- **Presupuestos, rentabilidad, margen, valor ganado, inicio de dirección, previsión de recursos y clientes internos** ya no
  se recalculan cada minuto: se recalculan cuando cambia algo de lo que enseñan. Con la demo de 10 años, volver a abrir
  presupuestos pasa de 1,2 s a menos de 0,1 s. Las cifras nunca son más antiguas que antes: un cambio de horas se ve, como
  hasta ahora, en un minuto. Ajuste nuevo: `PANEL_CACHE_SIN_CAMBIOS_S` (una hora; `0` = como antes). Necesita Redis.
- El resumen mensual de imputaciones guarda las horas facturables y las horas sin tarifa. La migración vacía ese resumen y
  `setup` lo rehace solo (unos segundos); mientras tanto las cifras se calculan en vivo.
- **Altas y bajas › Peticiones** va por páginas.
- El aviso de una automatización dice de qué ticket, tarea, gasto, oportunidad o proyecto habla.

## 17-12-2026 — Todo se abre, se edita y se enlaza

Cada fila o tarjeta abre su ficha, lo que se podía guardar se edita ahí, lo relacionado es un enlace con su código y su
nombre, y las cifras filtran la lista o llevan a su pantalla. Sin migraciones.

- **Clientes y ventas**: del cliente se va a sus proyectos, tickets, facturas, contratos y licencias, y se le llama o
  escribe. La oportunidad se abre desde el tablero, lleva sus actividades (notas, llamadas, correos, reuniones) y enlaza
  su proyecto. Las respuestas de NPS se leen enteras. Nuevo apartado **Configuración › Plantillas de propuesta**.
- **Finanzas**: editar y borrar hitos, órdenes de trabajo, contratos de ingresos, presupuestos, campañas y plantillas;
  corregir o borrar un tipo de cambio propio; abrir la factura de un hito; enlace de pago en la ficha de la factura.
- **Proveedores**: facturas recibidas con pagos parciales, rechazo y reapertura; asignaciones, partes, tarifas y consumos
  corregibles; cada paquete abre su ficha. El proveedor corrige o retira su informe hasta que se revisa.
- **Portal de clientes**: los indicadores llevan a su sección; hitos, entregables, incidencias y solicitudes se abren
  enteros antes de firmar. Desde dentro: editar sesiones de prueba y documentos sin firmar, corregir una respuesta y
  crear o revocar **enlaces de seguimiento**.
- **Proyectos**: miembros, fases y riesgos se gestionan en la ficha; editar sprints, dependencias, épicas, ventanas de
  cambio, espacios de la wiki y plantillas; la ficha del cambio se lee antes de votar; la matriz de riesgos filtra.
- **Equipo y mi trabajo**: ficha de cada persona (carga, proyectos, habilidades); editar asignaciones, ciclos, planes,
  resultados clave e inscripciones; el parte se revisa línea a línea y se puede **devolver** con una explicación; avisos,
  menciones y eventos del calendario llevan a su origen.
- **Analítica, auditorías y cumplimiento**: editar informes programados, reglas de alerta, escenarios, propuestas de
  cartera, auditorías, hallazgos, acciones, evidencias manuales e incidentes NIS2; el registro enseña el antes y el después.
- **IA, automatización y configuración**: políticas de IA, instrucciones del asistente, webhooks, plantillas de correo,
  retención del chat, tarifas, costes por persona, criterios de cartera y estados de proyecto y tarea se editan en pantalla.
- **Soporte**: desde el ticket se va a la persona, el proyecto, el cliente y el elemento afectado; se ve todo el historial, se
  corrige el tiempo registrado, se vinculan tickets y la solución se convierte en artículo. El incidente mayor tiene ficha y se
  corrige, se resuelve y se reabre. Se recupera una versión de un artículo y un cambio se cancela sin borrarlo.
- **CMDB y activos**: ficha completa de cada elemento, buscador por nombre en lugar de código exacto y **fusión de
  duplicados**. Contratos, proveedores, licencias y equipos se abren, se editan y se enlazan entre sí.
- **Formación de clientes**: se cambia el plazo de una asignación, también para quien no la ha terminado.
- **Problemas**: los ve toda la empresa. Antes, uno sin responsable, proyecto ni elemento afectado no lo veía nadie. Pasar un
  problema a error conocido exige solución temporal, y lo que se corrige en él se corrige también en su error conocido.
- **PIR**: el indicador de cambios cerrados con la PIR pendiente abre la lista con esos mismos cambios.
- **Planificación de recursos**: el nombre abre la ficha de la persona y cada semana lleva a su previsión.
- **Tareas**: la tabla y la línea temporal bajaban todas las tareas de la empresa antes de enseñar nada; ahora van por
  páginas, y el calendario pide solo el mes que enseña.
- **Paneles**: los que llevan indicadores se recargaban solos sin parar si el servidor iba lento. El financiero, con 10
  años de datos, pasa de más de un minuto a 3 s; el de equipo, de un minuto a 5 s.
- **Corregido**: «Cobrado vs facturado» comparaba todo lo pendiente con los ingresos del periodo y podía salir negativo;
  ahora es lo cobrado sobre lo emitido. Un error conocido podía quedarse sin solución temporal al editarlo. Cambiar el
  correo propio por uno de otra empresa daba un error del servidor.
- **Corregido**: un problema creado como error conocido no llegaba a esa lista; editar un problema o un campo personalizado
  daba siempre error; una retención del chat por equipo o canal no se aplicaba a nada; guardar una integración sin escribir el
  token borraba el que había; los avisos de chat, de conversaciones del portal y de aprobaciones del cliente, y otros
  enlaces, llevaban a la pantalla sin abrir nada. Los avisos ya guardados conservan la dirección antigua.
- **Aviso al actualizar:** el importe de un hito no se cambia una vez pedida su aprobación, aprobado o facturado. El
  cliente, el tipo y el inicio de un contrato solo se cambian en borrador. El portal enseña al cliente la **descripción de
  los entregables**: revísala si tiene notas internas (la de los hitos no se enseña). El enlace a un cliente pasa de
  `/clients?client=` a `/clients?id=`.
- **Aviso al actualizar (API):** `PATCH /milestones/{id}` y `PATCH /contracts/{id}` rechazan lo anterior (400 y 409);
  `POST /collaboration/retention` exige un equipo o canal existente en esos ámbitos; las ventanas de cambio con cambios
  programados no se borran (409); `POST` y `PATCH /sd/problems` rechazan pasar a error conocido sin solución temporal (400).
- **Desarrollo:** una edición nueva del servidor sin pantalla hace fallar una prueba ([README §16.5](docs/GUIA_DE_IMPLANTACION.md#165-pruebas)).
- **Límites:** los tipos de cambio oficiales no se borran, las etapas del embudo son fijas y los estados de proyecto y tarea se
  renombran pero no se crean.

## 16-12-2026 — Las pantallas lentas con 10 años de datos

- **Mucho más rápidas**, con las mismas cifras: presupuestos (lista, resumen y cuadro de control), rentabilidad, evolución
  del margen, clientes internos, software de la CMDB y fin de soporte, certificaciones, cambios, embudo comercial, mis
  equipos y habilidades. Cada pantalla lee una vez lo de todas sus filas; antes, una o varias consultas por fila. Medidas:
  [docs/RENDIMIENTO.md](docs/RENDIMIENTO.md) §7.
- **Presupuestos y rentabilidad de la cartera** se guardan en la caché del panel (`PANEL_CACHE_TTL_S`, 60 s). Un cambio en
  un presupuesto, un proyecto, un gasto, una factura, una tarifa o un tipo de cambio se ve en el acto; las horas y el uso
  de IA recién registrados pueden tardar hasta ese plazo en las listas. La ficha de cada uno se calcula siempre.
- **Habilidades**: los perfiles llegan en una petición (antes, una por persona), con las habilidades por orden alfabético, y
  la tarjeta se actualiza al editarlas.
- **Presupuestos** ya no calcula los 10 años para saber qué ejercicios hay ni para elegir uno del que copiar (nueva
  `GET /budgets/names`); la pestaña de finanzas del planificador pide solo los del proyecto (`project_id`).
- **Aviso al actualizar (API):** `GET /skills/matrix` envía de cada persona solo las habilidades que tiene; antes también
  las que no, con valores vacíos. Nueva `GET /skills/users`.
- Desglose del margen: un importe que acaba en medio céntimo exacto puede redondear al céntimo vecino respecto a antes.

## 16-12-2026 — Manual completo en tres idiomas y lo que destapó escribirlo

- **Manual completo** (`/ayuda`): 73 páginas en castellano, inglés y chino para trabajadores internos y externos, jefes de proyecto, RR. HH., soporte,
  dirección y administración. Cada pantalla, cada apartado de Ajustes y cada sección del portal tiene la suya.
- **Ayuda en el portal de clientes** (`/portal/ayuda`): botón «Ayuda» dentro del portal y en su pantalla de entrada.
- **Llamadas del chat**: los demás participantes reciben un aviso con enlace directo y en la conversación aparece
  «Llamada iniciada» con «Unirse», que pasa a «Llamada terminada» al colgar. Antes no se enteraban ni había cómo entrar.
  `/meet` comprueba ahora los mismos permisos y límites que el botón. A una llamada terminada ya no se entra.
- **Rechazar** una solicitud pide siempre el motivo, también desde la lista.
- **Excel de gastos**: cada persona se baja los suyos (antes el botón salía y daba error); los responsables, los de todos.
- **Informe ejecutivo del portal** retirado: se puede volver a preparar; antes se quedaba bloqueado para siempre.
- **Demandas** cuyo flujo ya crea la propuesta de cartera, el proyecto o el cambio al aprobarse: «Ejecutar» no lo repite.
- Casos de prueba, proyectos y «Nueva tarea» del inicio: los botones de crear, editar o cambiar el estado solo salen a
  quien puede usarlos.
- **Tickets en el portal**: responder a un ticket resuelto lo reabre, igual que por correo (ajuste `SD_REOPEN_ON_REPLY`),
  y el cliente puede valorarlo en cuanto está resuelto; al valorarlo se cierra. Si falla el envío, el texto no se pierde.
- **Evaluaciones**: cada persona de la plantilla abre las suyas. Lo que opinan sus compañeros le llega anónimo y no ve
  borradores. **Privacidad:** antes la API le enviaba el nombre de quien opinaba.
- **Encuesta del portal**: decía que era anónima y no lo es (se guarda con el nombre); ahora lo dice, en los 8 idiomas.
- **Formación**: «Inscribir» a una persona en un curso desde la pantalla.
- **Informes guardados**: «Editar» recupera periodo, filtros, nombre y color, y actualiza el mismo informe.
- **Alertas inteligentes** con umbral desde el formulario. **Automatizaciones** se abre con su propio permiso.
- **Cerrar un mes que no ha terminado** pide confirmación.
- **Nunca un identificador que escribir**: persona, cliente, documento, equipo o canal se eligen por su nombre en gobierno
  del dato, certificaciones, cuaderno, bloqueo legal, «Explicar acceso», administración del chat y «Del ticket al PR».
  Los valores internos de tipos, flujos y campos se generan del nombre y quedan plegados en «Avanzado».
- Cambios, problemas, incidentes mayores y artículos: los botones solo salen a quien el servidor deja usarlos.
- **Resumen ejecutivo** sin IA: cuenta solo lo que tiene cifra; antes decía «0 proyectos» si la métrica estaba sin certificar.
- **Automatizaciones**: las condiciones enseñan el nombre del campo y su valor; proyecto y persona se eligen de una lista.
- **Aprobaciones**: todos los tipos con su nombre (antes «portfolio_gate»). Calendario con el título de los hitos, que salía
  vacío. Tarjetas de cifras: el icono ya no tapa un número largo.
- Calendario con el nombre del tipo de ausencia; gráficos de informes con el de la medida; avisos de métricas y permisos
  con su nombre; el selector de fichero de «Pedir ausencia» es el de la aplicación, en el idioma de cada persona.
- **Entregables**, vista global: mientras carga lo enseña; antes decía «Sin entregables» hasta que llegaban.
- Textos: «petición de cambio» en vez de «CR»; sin siglas, variables del servidor ni códigos internos a la vista.
- README: requisitos, instalación y resolución de problemas según el `setup` actual.

## 16-12-2026 — Manual de usuario dentro de la aplicación; horas y contratos que no se guardaban

- **Ayuda** (`/ayuda`, primera fase): manual paso a paso en castellano, inglés y chino, con buscador, capturas y los
  nombres reales de los botones. El botón «Ayuda» de la barra superior abre la página de la pantalla en la que estás.
  Cada persona ve solo la ayuda de lo que puede usar. De momento tres páginas: entrar y orientarse, registrar tus horas
  y «De la oportunidad al cobro». Cómo se escribe y se traduce: [docs/MANUAL.md](docs/MANUAL.md).
- **Registrar horas sin elegir tarea** fallaba en PostgreSQL con «Ya existe una imputación», que no era cierto.
  Arreglado para cualquier referencia opcional que se deje en blanco, en todos los formularios.
- **Fechas opcionales en blanco**: contratos, entregables, épicas, riesgos y formación daban «Fecha no válida» y no se
  guardaban. Ahora una fecha en blanco es «sin fecha».
- **Horas con decimales**: el formulario admite 2,25 y se guardaban 2 sin avisar. Ahora se guarda lo escrito, a
  centésimas, igual que el cronómetro. El tiempo que llega desde un ticket sigue redondeándose a medias horas.
  **Aviso al actualizar:** las horas ya registradas no se recalculan.
- La ficha del proyecto enseña el tipo con su nombre («Consultoría») y no su código.
- **Horas facturables**: al registrar horas o parar el cronómetro, «Facturable» sale como diga el proyecto (antes,
  siempre apagado en el formulario y siempre encendido en el cronómetro) y se puede cambiar. Vale también para la API,
  el MCP y la importación cuando no lo indican.
- **Proyecto facturable**: casilla nueva en la ficha del proyecto. Un proyecto nuevo con cliente externo nace facturable
  por cualquier vía (formulario, oportunidad, demanda, cartera, plantilla, importación); uno interno, no. Antes los
  creados desde una oportunidad o desde el formulario no lo eran y sus horas no contaban en el margen mensual.
  **Aviso al actualizar:** los proyectos que ya existen no se tocan; revisa su casilla si tienen cliente.

## 16-12-2026 — `setup.sh` y `setup.bat` hacen lo mismo

- **Docker sin instalar**: `setup.sh` lo instala, como ya hacía `setup.bat`: Homebrew en macOS y el gestor de paquetes en
  Linux (apt, dnf, pacman, zypper, apk; pide la contraseña de administrador). Si no puede, dice cómo hacerlo.
- `setup.bat prueba-recuperacion` y `pruebas-intrusion` pasan todos sus argumentos (antes, solo el primero).
- `setup.sh dev` libera los puertos también con el `xargs` de los macOS antiguos.

## 16-12-2026 — «Mi departamento», Gantt y reuniones rápidos; un ticket de vulnerabilidad por versión

- **Ticket automático de vulnerabilidades**: uno por **producto y versión** que hay que actualizar, no uno por
  hallazgo. En la demo, la primera noche abrió 20 853 tickets (90 versiones de 29 productos) y unos 75 000 avisos, que
  frenaron toda la aplicación. El ticket lista las vulnerabilidades y dónde está instalado; si la versión ya tiene un
  ticket automático abierto de igual o mayor prioridad, se le añade un comentario interno en vez de abrir otro. Cada
  hallazgo queda enlazado y auditado como antes.
  **Aviso al actualizar:** los tickets ya abiertos por la versión anterior no se tocan.
- **Avisos en ráfaga**: la campana refresca sus listas como mucho una vez cada 10 s (antes, con cada aviso).
- **Mi departamento** (y el coste de las unidades internas): personas, criterios de reparto, tickets y licencias se leen
  de una vez y no unidad a unidad. Resumen: de 2,8 s y 472 consultas a 0,3-0,6 s y 45; coste: de 4,3 s y 465 a 0,3-0,6 s y 37.
- **Gantt**: una petición (`GET /planning/gantt`, nueva, tope `GANTT_MAX_TASKS`) en vez de 13 páginas de tareas y el
  plan de hasta 30 proyectos; solo se pinta lo que está a la vista. Con «Todos los proyectos» las tareas salen bajo la
  cabecera de su proyecto y **sin camino crítico ni fechas calculadas**: se ven al elegir un proyecto.
- **Plan de un proyecto**: solo guarda las tareas cuyas fechas calculadas cambian (antes hasta 1 865 consultas y 22 s).
- **Asistente de reuniones** (956 consultas → 9) y **Lecciones aprendidas** (2,6 s → 0,1-0,2 s).
- **Riesgo de desvío**: la librería de predicción se carga al arrancar y no al abrir la primera pantalla (≈9 s), solo si
  alguna empresa tiene un modelo activo.

## 15-12-2026 — UAT completo y pruebas extremo a extremo; vista previa de PDF con S3; Gantt de todos los proyectos

- **UAT completo** en [`docs/uat/`](docs/uat/README.md): un fichero por área del menú más roles, seguridad y
  transversales, con casos paso a paso (`UAT-ÁREA-NNN`: rol, precondición, pasos, esperado y resultado), la matriz
  rol × pantalla generada del código (`python scripts/uat_cobertura.py`, que además lista las pantallas sin caso) y
  la plantilla de registro de una pasada. Regla en `CLAUDE.md`: todo cambio visible actualiza sus casos.
- **Pruebas extremo a extremo** de flujos de negocio completos con varios roles en un navegador real:
  `setup.bat e2e` / `./setup.sh e2e` (`scripts/e2e.py`, pruebas en `e2e/`). Crean su propia copia aislada
  (PostgreSQL de usar y tirar, API con el rol sin privilegios para que actúe RLS, web en puertos libres) y la borran
  al terminar; nunca tocan la base ni el almacén de la instalación. Informe en `e2e/resultados/ultima_pasada.md`
  (fuera de git) con los casos del UAT comprobados. Necesitan Docker; la preparación tarda unos 6 minutos.
- **Documentos con S3 (stack Docker)**: la vista previa de los PDF salía en blanco y la descarga directa fallaba: el
  enlace firmado apuntaba al endpoint interno `http://s3:9000`, que el navegador no alcanza. Ahora, como con disco,
  el enlace es el corto de la API (`/api/v1/documents/file/…`, mismos permisos, marca de agua y auditoría). Ajuste
  nuevo `AWS_S3_DESCARGA_DIRECTA` (por defecto `false`) para volver al enlace firmado cuando el S3 sea alcanzable
  desde los navegadores (AWS). La CSP permite además `frame-src 'self' blob:` (vista previa de lo confidencial).
  **Aviso al actualizar:** en Docker hay que volver a arrancar con `setup.bat` (o `./setup.sh`), que reconstruye la web (nginx) y la API.
- **Paneles laterales**: lo que no cabe se desplaza dentro del panel (la ficha de una prueba de aceptación en «Mi
  departamento» cortaba los casos a partir del cuarto). Arreglado en el kit (`Drawer`), vale para todos.
- **Gantt con «Todos los proyectos»**: en vez de las 300 primeras tareas de cualquier fecha (con 10 años de historia
  arrancaba en 2017), las que vencen entre el mes pasado y 3, 6 o 12 meses vista (selector); si hay más de las que
  se pintan, lo avisa. La vista se abre en hoy (también en la ficha del proyecto).
- Textos sin nombres técnicos: Lecciones aprendidas ya no muestra `LESSONS_PENDING_LOOKBACK_DAYS` y las menciones no
  piden un «UUID» (es/en/zh).
- **Aprobaciones con ficha**: al pulsar una solicitud de la bandeja se abre su ficha: qué se aprueba (importe,
  fechas, proyecto… según el tipo, y enlace a su pantalla), el circuito completo (pasos hechos con quién, cuándo y su
  nota; el actual con quién puede decidirlo; los que quedan) y, si te toca, aprobar o rechazar con nota desde ahí.
  Nuevo `GET /approvals/requests/{id}/detail` (solo quien la pidió, quien interviene y la dirección) y ajuste
  `APPROVAL_DETAIL_MAX_NAMES`. La tarjeta dice «Pendiente desde hace 9 años» en vez de «79450h». Pieza nueva del kit:
  `LineaDeTiempo` (circuito de pasos, igual en todas las fichas).
- **Procesos con ficha** (Bandeja de entrada → «Procesos»): al pulsar una fila de «Mi bandeja» se abre la ficha de
  la instancia: qué es (proceso, código, estado, quién lo inició y cuándo), sus datos en lenguaje legible (etiquetas
  del esquema, personas por su nombre, sin identificadores), la línea de tiempo (pasos hechos con quién, cuándo y
  qué dejaron; el actual con su asignación y plazo; los que quedan, marcando los que dependen de una decisión) y el
  botón para completar el paso; el de la fila sigue igual. Una sola petición (`GET /bpmn-instances/{id}`, que añade
  `data`, `steps[].outcome`, `steps[].activity` y `upcoming`) con consultas fijas. **Permisos:** una instancia (y el
  listado) ya solo la ven quien gestiona procesos, quien la inició y quien tiene o hizo uno de sus pasos; antes
  cualquier interno veía todas las de la empresa con sus variables.
- **Demanda en PostgreSQL: se perdían cambios al guardar.** Al crear una solicitud desaparecía lo escrito en sus
  campos (y enviarla de una vez daba «faltan campos obligatorios»), y no quedaba el estado al ponerla en espera,
  pedir información, resolverla o ejecutarla. Causa: el bloqueo de la fila antes de apuntar la transición la releía
  de la base y pisaba lo que aún no se había escrito. Los bloqueos de fila van ahora por un único sitio
  (`app/db/bloqueo_de_fila.py`) que escribe antes. Lo que se perdió no se recupera: las solicitudes creadas sin
  datos hay que completarlas.
- **Auditorías → Escalado → «Reglas de la empresa»** (quien administra auditorías): días hasta verificar la
  eficacia de una acción (30 por defecto), firma obligatoria, independencia por defecto, quien diseña un formulario
  no lo publica y proyecto de las tareas de las acciones. El programa ya las aplicaba, pero no se podían cambiar.
- **Con Redis caído o sin configurar, guardar ya no espera.** Cada escritura en un ticket (y todo lo que avisa al
  worker) esperaba la conexión: 6 s o más (medido); crear uno, 15 s. Ahora es 1 s la primera vez y nada durante
  `CELERY_SEGUNDOS_SIN_COLA` (ajuste nuevo, 30); lo pendiente lo recogen las tareas periódicas, como antes.
  NexusAgent sin cola contesta «no puede empezar ahora» en vez de quedarse «en cola» para siempre.
- **Asignación por IA**: una empresa nueva empieza con el modelo del ajuste (`SEMANTIC_EMBEDDINGS_BACKEND`, por defecto
  `tfidf`), no siempre con el transformer. Con `requirements-ml` instalado, el primer cierre de un ticket lo cargaba
  dentro de la API y la dejaba parada (95 s medidos). Las empresas que ya lo usan no cambian.
- **Documentos**: quien crea una carpeta que no hereda permisos (o se lo corta a una suya) sigue administrándola, con
  su concesión a la vista en «Permisos». Antes la carpeta se creaba y desaparecía para quien la creó.
- **Panel de dirección: costes de menos en proyectos antiguos (demo).** La carga de la demo inventaba la marca de
  «resumido hasta» del resumen mensual de imputaciones, y los años anteriores no se sumaban: 141 de 338 proyectos con
  menos coste en el panel que en Rentabilidad (el mayor, 15,1 M€ en vez de 30,5). La demo ya no toca esas tablas y
  el resumen se compara con las imputaciones cada vez que se actualiza; si no cuadra, se rehace solo. **Al actualizar**
  se corrige en el primer arranque, sin hacer nada.
- **Pantallas que tardaban con muchos proyectos** (medido con la demo de 10 años, mismas cifras): valor ganado de la
  cartera, de 2.523 consultas y 30 s a 21 y 2,2 s; riesgo de proyectos, de 880 a unas 30; rendimiento por agente, de
  196 a 1; «Mi bandeja» de procesos, de 103 a 7; evolución del margen, de 78 a 22 y de 2,4 s a 0,8 s; KPIs del BI, de 4-6 s a
  1-3 s. Las visitas repetidas del margen, los KPIs y el valor ganado salen de la caché del panel (`PANEL_CACHE_TTL_S`, 60 s).
- **Subir un fichero sin S3 ya no espera** a que se mida la carpeta de ficheros (51 s medidos con una grande): se mide
  aparte. La carpeta es la de `UPLOAD_DIR`; antes estaba fija en `uploads/` aunque el ajuste dijera otra. **Aviso al
  actualizar:** quien hubiera cambiado `UPLOAD_DIR` tiene sus ficheros en `uploads/`; hay que moverlos a su carpeta.
- **Tareas programadas: «hoy» es el día de cada empresa.** Las que van empresa a empresa usaban el día UTC, distinto del
  que ve la empresa a ciertas horas (entre las 00:00 y la 01:00 en Madrid, o por la tarde en América). Ahora usan la
  zona horaria de la empresa (`DEFAULT_TIMEZONE`).
- **Informes programados**: un destinatario que no es un correo se rechaza al guardar y se dice cuál; antes se aceptaba y
  el envío fallaba sin avisar.
- **Superadministrador sin empresa elegida**: la ventana «Elegir empresa» saltaba cada minuto por el contador del chat.
  Ya solo se abre cuando se pide algo de una empresa.
- **Arranque de la API**: con varios procesos, los catálogos de cada empresa los pone al día uno solo
  (`app/db/solo_uno.py`); antes lo intentaban todos a la vez y dejaban errores de clave duplicada en el log.
- **Vista previa de Excel y CSV**: usa la tabla común, con la primera fila fija al desplazarse.
- **Calendario**: el filtro y la leyenda ya no ofrecen «Vencimiento» ni «Licencia», que nunca tenían datos.
  **Videollamada**: no enseña el identificador de la sala ni el nombre del servidor.
- **Facturas**: el botón «Marcar como pagada» ya no tapa el de descargar el PDF.
- **Formación:** el listado de inscripciones (`GET /training/enrollments`) devolvía las de toda la empresa a cualquier
  empleado (con notas y resultados). Ahora quien no gestiona formación ve solo las suyas.
- **Exportación del UAT** (Mi departamento): ya no incluye las notas internas de los casos, y la prioridad y el estado
  salen como texto en el idioma pedido («Pendiente», no `pending`).
- **Demanda: cada uno ve las suyas.** Cualquier empleado veía todas las solicitudes de la empresa (lista, métricas y
  ficha). Ahora las ve quien las gestiona (`demanda.gestionar`), quien la pidió o la registró, y quien interviene: responde de alguno
  de sus pasos (por nombre, rol, grupo o cargo) o ya decidió en ella. Un borrador, solo su autor y quien gestiona.
  Para los demás la pestaña se llama «En las que intervengo». **Aviso al actualizar:** quien consultaba
  solicitudes ajenas sin intervenir dejará de verlas.
- **Lo que no puedes hacer ya no se ofrece:** en Sprints, RACI, Registro de cambios, Gantt de épicas, Dependencias,
  Wiki (páginas y etiquetas), Firma electrónica y Organigrama los botones de crear, editar o borrar salían para todos
  y acababan en un error de permisos. Ahora solo los ve quien puede usarlos.
- **Gantt de épicas:** «Épica B (depende de A)» se guardaba al revés. El Gantt ya pintaba bien lo guardado; ahora el
  formulario y la lista dicen lo mismo. **Aviso al actualizar:** las dependencias creadas a mano antes de hoy desde ese
  formulario pueden estar invertidas; no se tocan solas (no hay forma de saber cuáles): revísalas en la lista.
- **Riesgos:** los colores de la matriz usaban otra fórmula que el nivel de cada riesgo y podían contradecirse. Ahora
  salen de la misma escala del servidor (`GET /risks/all/scale`).
- **Wiki:** las casillas de las listas de tareas no se guardaban. Ahora sí, al marcarlas y en el editor
  (`PATCH /epics/wiki/pages/{id}/task`); si otra persona ha cambiado la página a la vez, avisa en vez de marcar otra.
- **Firma electrónica:** las tarjetas de totales contaban las solicitudes de toda la empresa sobre una lista que solo
  enseña las propias. Ahora cuentan lo mismo que la lista.
- **Evaluación 360°:** un umbral de anonimización de 0 se cambiaba en silencio por 3; ahora se rechaza y se avisa.
- **Análisis de causa raíz:** el error de plantilla inexistente ya no muestra el identificador recibido ni pide un UUID.

## 15-12-2026 — Mi cuaderno en el idioma de la pantalla

- Los nombres de serie del cuaderno y las plantillas de fábrica salían en chino con la pantalla en castellano: el
  servidor usaba el idioma guardado en el perfil y no el de la interfaz (`X-Idioma`). Ahora, en lo que se pinta,
  manda el idioma de la pantalla (`cuaderno.servicio.idioma_de_pantalla`).
- Demo: el relleno genérico inventaba el idioma de las preferencias de cada persona (al `admin` le tocó «zh»). Ya
  no pone ninguno: cada persona sigue la cadena navegador → empresa → instalación. En una demo sembrada antes, el
  perfil del `admin` sigue en chino hasta que se elija el idioma en la interfaz.

## 15-12-2026 — El arranque no se cae por un vector mal formado

- Tras `setup demo`, reiniciar o actualizar en Docker fallaba en `migrate` («invalid input syntax for type vector»):
  el relleno genérico de la demo creaba fragmentos del índice de conocimiento con texto en `embedding`, y la
  preparación de pgvector (`vectores_pg.preparar`, en cada arranque) los convertía todos de golpe. Ahora solo
  convierte lo que tiene forma de vector y el relleno ya no inventa fragmentos (los crea el indexador).
  **Aviso al actualizar:** en una demo sembrada antes de hoy esas filas inventadas siguen ahí, sin vector; no
  molestan. Un `setup demo` nuevo ya no las crea.

## 15-12-2026 — Excel en la vista previa, tablero y tabla de documentos sin perder la derecha, menú del cuaderno

- **Documentos**: los Excel (`.xlsx`) y CSV se ven en la ficha como tabla, una pestaña por hoja (primeras 200 filas
  y 50 columnas, ajustables con `DOCUMENTOS_VISTA_TABLA_FILAS` y `DOCUMENTOS_VISTA_TABLA_COLUMNAS`). Mismos permisos
  que la descarga y rastro `VIEW` en la auditoría; lo que lleva marca de agua sigue sin vista en tabla. Detalle:
  [docs/DOCUMENTOS.md](docs/DOCUMENTOS.md) §27.9.
- **Documentos**: la página usa todo el ancho y la tabla tiene cabecera fija y alto de ventana: la última columna
  ya no queda cortada y su barra horizontal está a la vista.
- **Tareas › Kanban**: flechas ◀ ▶ a los lados del tablero para pasar de columnas cuando no caben, sin buscar la
  barra horizontal.
- **Mi cuaderno**: el menú «…» del árbol quedaba cortado por el panel; ahora sale por encima de todo y hacia arriba
  si abajo no cabe.

## 15-12-2026 — Mi departamento: cada elemento se abre en su ficha

- En **Mi departamento** las listas eran solo lectura plana: ningún proyecto, hito, prueba de aceptación, ticket,
  cargo ni petición se podía abrir. Ahora cada uno abre una ficha dentro del portal: proyecto (avance, hitos y sus
  UAT), UAT (casos de prueba con resultado, incidencias y firma), ticket (descripción y conversación pública), cargo
  (líneas) y petición (descripción). Acotado a las unidades de quien mira, como las listas; los importes y cargos
  siguen siendo solo para responsable y finanzas, y no salen ni notas internas de tickets ni credenciales de UAT.
  Detalle: [docs/CLIENTES_INTERNOS.md](docs/CLIENTES_INTERNOS.md) §5.
- Los estados de UAT salían en inglés técnico («conditional», «passed»): ahora «Superado con observaciones»,
  «Superado», «Fallido» (es/en/zh).

## 15-12-2026 — Kanban de tareas a todo el ancho, cuaderno en tu idioma y ficha de documento

- **Tareas › Kanban**: la vista ocupa todo el ancho de la pantalla; si las columnas no caben, el tablero tiene altura
  de ventana con su barra horizontal siempre visible (antes quedaba al final de cientos de tarjetas) y la cabecera
  de cada columna fija al desplazarse.
- **Mi cuaderno**: «Mi cuaderno», «General», «Notas rápidas» y «Rápidas» se guardaban en el idioma de la primera
  apertura y se quedaban así (en chino si entonces la interfaz estaba en chino). Mientras no se renombren, se
  muestran en el idioma actual. La sección nueva de notas rápidas ya no se llama «Notas» fijo.
- **Documentos**: la ficha ya no enseña «— ·» delante de la carpeta cuando el documento no tiene tipo.

## 15-12-2026 — Demo de 10 años: 29 de febrero, documentos con tildes en S3 y siembra sin tareas de fondo

- `setup demo` / `setup clean` en Docker paran el worker y el beat mientras siembran y los vuelven a arrancar
  siempre al terminar. Con ellos en marcha, una tarea de fondo (plazos OLA de los tickets) escribía a la vez que la
  siembra y PostgreSQL cortaba una de las dos por bloqueo mutuo con la cadena de auditoría (`deadlock detected` en
  `historia.p65_ml`).
- `setup demo` podía romper la historia en `p10_organizacion` («day is out of range for month») cuando una
  certificación ficticia se obtenía un 29 de febrero y se le sumaban años de vigencia; en cadena fallaba
  `p30_clientes_proyectos`, que usa lo que registra el primero. Ahora las sumas de años de la siembra pasan al 28 de
  febrero si el año no es bisiesto. Solo datos ficticios de la demo.
- **Documentos en S3 con tildes en el nombre** (no solo la demo): subir «Acta_de_constitución.md» a un almacén S3
  (AWS, MinIO, versitygw) fallaba antes de salir (`ParamValidationError`: los metadatos de S3 solo admiten ASCII). El
  nombre original se guarda ahora codificado en el metadato `original_filename` (`urllib.parse.unquote` lo deshace;
  nada lo leía). En la demo fallaban las subidas de `p80_proyecto_contecflow` y `p985_ficheros`. El almacén local no
  estaba afectado.

## 15-12-2026 — «Del ticket al PR»: solo el proveedor de IA de la propia empresa (aislamiento)

- **Seguridad, multitenant.** El agente podía usar el proveedor de IA global de la plataforma (o el del `.env`) cuando
  la empresa no tenía uno propio. Su clave, común a todas las empresas, entraba en el contenedor del agente, cuya
  imagen y hosts de salida configura cada empresa. Ahora solo vale un proveedor de la propia empresa; si no,
  `ticket_pr_modelo_compartido` (es/en/zh). Nuevo `TICKET_PR_ALLOW_SHARED_AI_PROVIDER` (`false`) para instalaciones
  de un solo cliente. Detalle: [docs/integraciones/TICKET_A_PR.md](docs/integraciones/TICKET_A_PR.md) §3.
- **Aviso al actualizar:** si alguna empresa usaba «Del ticket al PR» con el proveedor global o el del `.env`, tiene
  que crear el suyo en Configuración › Proveedores de IA, o la plataforma poner
  `TICKET_PR_ALLOW_SHARED_AI_PROVIDER=true` si solo hay un cliente.
- El proxy de cada ejecución sale por su propia red (`cf-tpr-out-…`, borrada al terminar) en lugar de la `bridge`
  común; una `TICKET_PR_EGRESS_NETWORK` con nombre se respeta. La prueba de conexión muestra las ejecuciones activas
  de la empresa, no los agentes de todas en el anfitrión común.
- Pruebas en Docker (`tests/docker/preparar_proxy_tls.sh`): rutas relativas para Docker, que en Windows con
  `MSYS_NO_PATHCONV=1` no encontraba las absolutas.

## 14-12-2026 — Prueba de recuperación: borra los entornos de pruebas cortadas

- `setup prueba-recuperacion` deja su PostgreSQL desechable (con la copia restaurada, datos personales) etiquetado, y
  al empezar borra los `contecflow-dr-<hex>` de pruebas anteriores que no terminaron y tienen más de
  `DR_RESTOS_TRAS_HORAS` horas (6 por defecto; nuevo en `.env.example`). Se encontró uno vivo 22 h tras una prueba
  cortada de golpe. Detalle: [docs/seguridad/plan_de_dr.md](docs/seguridad/plan_de_dr.md).

## 14-12-2026 — «Del ticket al PR»: OpenCode no carga la configuración del repositorio ni descarga nada

- Detrás de un proxy que inspecciona TLS, con la imagen real: con `TICKET_PR_EXTRA_CA_FILE` el agente confía en la CA
  y llega al modelo. Sin ella, el mensaje real de OpenCode («unable to verify the first certificate») no se reconocía y
  el paso acababa en «error del motor»; ahora da `ticket_pr_tls_no_confiable`, que dice qué falta.

- **Seguridad.** Comprobado con la imagen real de OpenCode 1.2.10 sin red: cargaba el `opencode.json` del repositorio
  en el que trabaja, y uno con `"plugin"` le hacía instalar y ejecutar un paquete de npm dentro del contenedor, junto a
  la clave del modelo. Ahora el motor arranca siempre con `OPENCODE_DISABLE_PROJECT_CONFIG` y sin descargas al
  arrancar (complementos de serie, `models.dev`, servidores de lenguaje, autoactualización): de 31 s a 8 s sin red.
- `TICKET_PR_ENGINE_EGRESS_HOSTS` pasa a vacío por defecto (antes `models.dev,registry.npmjs.org`): todos los
  proveedores vienen dentro de la imagen. Detalle: [docs/integraciones/TICKET_A_PR.md](docs/integraciones/TICKET_A_PR.md) §11.2.
- **Aviso al actualizar:** si el `.env` fija `TICKET_PR_ENGINE_EGRESS_HOSTS=models.dev,registry.npmjs.org`, se puede
  quitar; dejarlo no rompe nada (la configuración del repositorio sigue apagada).

## 14-12-2026 — Pila de observabilidad verificada en Docker (PENDIENTE 13 y 47)

- **Setup**: cada arranque asegura `pg_stat_statements` como ya hacía con pgvector. La pila se encontró con la
  librería precargada y SIN la extensión (la migración 265 la crea una sola vez y, si falla, solo deja un aviso):
  el exportador no publicaba `pg_stat_statements_*`, los paneles de consultas lentas salían vacíos y
  `make consultas-lentas` no servía, sin que nada lo dijera.
- `make consultas-lentas`: lee con el rol propietario (`DATABASE_MIGRATIONS_URL`) si existe; con el de la aplicación
  las consultas de los demás roles salían como `<insufficient privilege>`. Y **tapa los literales** (`?`): PostgreSQL
  no garantiza normalizarlos y se vio una entrada con los valores a la vista. Test:
  `tests/test_consultas_lentas_tapa_literales.py`.
- Verificado con la pila levantada por `setup.bat start`: 9/9 objetivos de Prometheus `up`, 26/26 reglas sanas (con
  `ConsultasEnBucle`), `contecflow_http_db_queries` con tráfico real (6–12 consultas por petición en `/auth/me`,
  `/projects`, `/users`, `/clients`, `/tasks`, `/notifications`), Grafana con sus 6 paneles y la consulta del p95
  por ruta respondiendo, Alertmanager recibiendo alertas de Prometheus y leído desde Grafana.
- `pytest -m red_publica`: 4/4 contra BCE, NVD, OSV, EPSS y KEV reales.

## 14-12-2026 — Rentabilidad de la cartera sin consultas por proyecto

- `GET /profitability/summary`, `/profitability/projects` y la tesela de ingresos y costes del panel de finanzas: el
  valor ganado de cada proyecto (tareas, línea base vigente y sus filas, tarifa media, calendario) se precarga una
  vez para toda la lista (`evm_service.precargar`). Antes ~6 consultas por proyecto (1.556 y 60-100 s con la demo);
  ahora un número fijo. Mismas cifras: el test `tests/test_rentabilidad_consultas.py` las compara con el cálculo de
  un solo proyecto.

## 14-12-2026 — Export de imputaciones sin consultas por fila; peticiones de campo completas en la demo

- `GET /analytics/exports/imputations-csv`: persona, proyecto y tarea se cargan de una vez (`selectinload`); antes
  eran tres consultas por fila (4.245 para un año de la demo). Mismo fichero. Test:
  `tests/test_export_imputaciones_consultas.py`.
- Demo: las peticiones de campo del FDE traen explicación, justificación y área, como las del portal; antes una frase.

## 14-12-2026 — Portal: ficha de cada petición en «Votación de peticiones»

- Al pulsar una petición se abre su ficha: explicación entera, justificación, área, prioridad, estado, votos y
  respuesta del equipo con la entrega estimada; se puede votar desde ella. Horas y coste estimados solo para quien la
  pidió. Ruta nueva de solo lectura `GET /portal/valor/votaciones/{codigo}` (mismo alcance que la lista).
  Detalle: [docs/portal/PORTAL_DE_VALOR.md](docs/portal/PORTAL_DE_VALOR.md) §9. La misma ficha
  (`FichaDePeticion`) se abre con «Ver ficha» en cada tarjeta de «Solicitudes y cambios».
- Demo: las peticiones del portal se siembran con explicación de varios párrafos, justificación de negocio, área y
  respuesta del equipo según su estado (con estimación desde «estimada»); antes eran una sola frase.
- Asistente de reuniones: los botones Tarea y Ticket de cada acción, en la fila del responsable y la fecha.

## 14-12-2026 — Limpieza de scripts sin uso

- Retirados 6 scripts de abril y mayo que nadie usaba ni citaba (`clean_deploy_artifacts.sh`, `pg_trgm_latency_report.py`,
  `poblar_training_ejemplo.sh`, `run_regression_suite.sh`, `smoke_test_i18n.py`, `validate_nexusassist_role_qa.py`):
  los sustituyen `setup demo`, la suite (`setup test`) y `scripts/consultas_lentas.py`. Sin efecto en instalaciones.

## 14-12-2026 — Punto 62: arreglos del portal de servicio, del portal de valor y del FDE (PENDIENTE 75 y 76)

- **Subida del contenido de un curso** (`POST /formacion-portal/cursos/{codigo}/contenido`): ahora síncrona (la sesión
  ya no corre en el bucle de eventos) y leída con tope y validación del tipo real (`app/core/uploads.py`). Un fichero
  mayor que `MAX_FILE_SIZE_MB` da 413 y uno de tipo no permitido o que no casa con lo declarado, 415.
- **Esquemas**: las URLs de entrada (enlaces y fuente de una alerta, webhook de integración, suscripción push,
  despliegue FDE, demo de entrega) exigen `http(s)://` con servidor (`UrlHttp`); el importe de una petición del portal
  es `Dinero` (decimal a la escala de la columna); las listas de destinos, etiquetas, ruta y opciones de cuestionario
  llevan tope por elemento.
- **CSV del portal** (evidencia de alertas, informe de formación y exportación con clave de API) desde el exportador
  único: separador regional y fórmulas neutralizadas.
- **Clave de API del portal** como dependencia de autenticación (`get_portal_api_key`); `GET /portal/valor/informe-firmado`
  declarada pública (enlace firmado). Exenciones ABAC y clasificación de privilegios con su motivo
  ([INVENTARIO_GRC_BPM §7.26](docs/INVENTARIO_GRC_BPM.md)).
- Lectura de las fuentes de alertas (NVD/CERT) con la espera común `OUTBOUND_HTTP_TIMEOUT_SECONDS` (20 s por defecto);
  ciclos de import entre `comun`/`apariencia` y `formacion`/`formacion_asignar` deshechos; `except` amplios del portal
  acotados a `ErrorDeDominio`; prefijo de alertas de salud FDE sin comodines (`empieza_por`); textos de bloqueo legal
  de alerta y curso en es/en/zh.

### Avisos al actualizar

- Una URL sin `http://` o `https://` en esos campos (p. ej. `www.ejemplo.com`) ahora da **422**.
- El CSV de evidencias, informe de formación y exportación con clave usa el separador regional (`CSV_SEPARADOR`,
  `;` en castellano) en vez de la coma fija.

## 14-12-2026 — Punto 62: arreglos de rendimiento, base y siembra (PENDIENTE 77-79; migración 375)

- **Migración `375_dinero_exacto_en_el_resumen_de_imputaciones`**: `coste` y `coste_convertido` de
  `resumen_imputaciones_mes` y `resumen_imputaciones_total` pasan de `Float` a `NUMERIC(18, 6)` (`Rate`). Con
  `NUMERIC(18, 2)` cada fila redondeaba y, medido con la demo de 10 años, 15 de 366 proyectos quedaban hasta 0,03 €
  lejos de la cifra en vivo; con 6 decimales el panel y la lista de proyectos dan lo mismo que en vivo en los 366.
  Probada ida y vuelta 340 → 375 → 340 → 375 sobre el volcado de la demo en PostgreSQL 16.
- **Particionado**: los nombres de tabla y columna que van al SQL se validan (`app/db/particiones._id`).
- **Divisas**: sincronizar con el BCE y cargar su histórico confirman la transacción en el servicio
  (`exchange_rate_service.pedir_sincronizacion_bce` / `pedir_historico_bce`), no en el endpoint. El buscador de tipos
  ya no toma `%` ni `_` como comodines (`contiene`).
- Caché común, réplica de lectura, riesgo de proyecto y siembra: ningún `except Exception` sin rastro en el log.
- Siembra de la demo: el dominio de correo y los prefijos se buscan sin comodines (`termina_en`, `empieza_por`); las
  hojas Excel de los documentos de ejemplo neutralizan fórmulas; el historial del proyecto de ejemplo ya no nombra
  los productos de origen (también `scripts/extraer_proyecto_contecflow.py`).
- `372_particionado_por_tiempo` y `375` constan como revisiones destructivas en `alembic/NAMING_CONVENTION.md` (copia
  automática antes de aplicarlas).

### Avisos al actualizar

- La **375 vacía el resumen de imputaciones** (tablas derivadas) para cambiar el tipo sin reescribir filas. Hasta que
  se rehace, el panel y la lista de proyectos suman en vivo (mismas cifras, más lentas con mucho histórico). Lo rehacen
  `setup.sh`/`setup.bat` tras migrar, el paso `migrate` de Docker y la tarea de beat `resumen-imputaciones`; a mano:
  `python -m app.services.resumen_de_imputaciones actualizar` (con la demo de 10 años, 9-15 s).

## 14-12-2026 — Cierre del PENDIENTE 79 (contecflow a 20 años)

- Rentabilidad (`/profitability/summary` y `/projects`) daba 500 en PostgreSQL: el presupuesto de respaldo del EVM multiplicaba un `float` por un `Decimal` (`evm_service._bac_de_respaldo`). Corregido.
- Ajustes del portal de servicio: grupo «Portal de servicio» en Configuración dinámica y etiquetas de sus 31 claves en es/en/zh.
- `EXCHANGE_RATES_HISTORY_FROM` y `EXCHANGE_RATES_STALE_DAYS` declarados de plataforma (tabla de tipos global).
- Sin valores fijos: idioma por defecto de una alerta del portal = idioma del operador; prioridades del asistente de la cuenta desde el enum de tickets; tope de página de tipos de cambio desde `MAX_TAMANO_DE_PAGINA`.

## 14-12-2026 — Caliente y frío y reglas de consulta (PENDIENTE 79, piezas 4 y 5)

- **Lo terminado hace años sale de las listas por defecto**: proyectos terminados, tareas hechas o canceladas, tickets
  resueltos, cerrados o cancelados y avisos leídos hace más de `ARCHIVADO_TRAS_ANIOS` años (ajuste nuevo, 3 por
  defecto; `0` = como antes) no salen en `/projects`, `/tasks`, `/sd/tickets` ni `/enterprise/notifications`. Nada se
  borra ni se mueve: se ven con el parámetro `archivo=archivados|todos` y con el filtro **«Archivado»** del kit
  (`FiltroArchivado`: Activos · Archivados · Todos, es/en/zh) en Proyectos, Tareas, Service Desk («Todos») y Avisos.
  Sin `archivo`, si la petición ya está acotada (proyecto, fase, sprint, búsqueda o fechas) se incluye todo: la ficha
  de un proyecto antiguo sigue enseñando sus tareas y tickets, y el buscador encuentra lo antiguo.
- **Índices parciales sobre lo abierto** (migración `373_indices_parciales_de_lo_activo`, `CONCURRENTLY`): avisos sin
  leer por persona (la campana), tickets abiertos por agente (Mi cola) y tareas abiertas por persona. No crecen con
  los años.
- **Toda lista paginada lleva tope**: 12 rutas GET aceptaban cualquier `limit`/`page_size` (BI drilldown, clientes,
  decisiones y auditoría de colaboración, búsqueda full-text, registros de integraciones, historial de predicciones,
  opciones de formularios dinámicos, cola de revisión semántica, auditoría de ajustes, alias `limit` de tareas); ahora
  `le=200` (`MAX_TAMANO_DE_PAGINA`; `/clients`: `LIST_MAX_ROWS`; `/tasks`: 500). Vigilante estático
  `tests/test_listas_con_tope.py`.
- Medidas antes y después a ×1 y ×10: docs/RENDIMIENTO.md, «Caliente y frío».

### Avisos al actualizar

- **Cambia lo que devuelven por defecto** `GET /projects`, `/tasks`, `/sd/tickets` y `/enterprise/notifications`
  (y su `total`): sin `archivo`, lo archivado no viene. Afecta también a los selectores que listan proyectos (un
  proyecto cerrado hace más de N años ya no aparece para elegir). Para volver a lo de antes,
  `ARCHIVADO_TRAS_ANIOS=0`; una integración que necesite todo, `archivo=todos`.
- Las 12 rutas de arriba responden **422** si se pide más del tope (antes devolvían lo pedido o lo recortaban en
  silencio). `limit`/`page_size` menores que 1 también dan 422.
- La migración 373 crea índices con `CONCURRENTLY` (no bloquea escrituras).

## 14-12-2026 — Réplica de lectura opcional para el BI, los informes y las exportaciones (PENDIENTE 79, pieza 8)

- **`DATABASE_READ_URL`** (opcional; vacío = todo a la principal, como siempre): el panel de dirección (KPIs, salud
  de proyectos, carga de recursos, rentabilidad), el OLAP (`analytics/olap/kpis`, `portfolio-health`,
  `margin-evolution` y su desglose), la rentabilidad (`profitability/summary` y `/projects`) y las exportaciones de
  imputaciones, proyectos y recursos leen de una réplica de PostgreSQL. Elegidas midiendo con la demo: las que pasan
  de 300 ms (de 0,7 a 86 s a ×1); las ligeras siguen en la principal. El motor analítico la usa también si no tiene
  `ANALITICA_DATABASE_URL` propia.
- **Misma seguridad**: sesión `TenantSession` con la empresa de la petición y RLS, el mismo rol de aplicación,
  `SET TRANSACTION READ ONLY` y corte en el flush. Lo que esas rutas escriben (auditoría de la exportación, recibos)
  sigue yendo a la principal.
- **Si la réplica no responde, se llena su pool o va más atrasada que `DATABASE_READ_MAX_LAG_S` (30 s)**, la ruta
  lee de la principal y deja un aviso `contecflow.lectura` en el registro; vuelve sola cuando la réplica se pone al día.
- **Perfil `replica` en `docker-compose.yml`**: `docker compose --profile replica up -d postgres-replica`, réplica
  en streaming de PostgreSQL 16 (volumen regenerable `contecflow_postgres_replica_data`) sin tocar la principal.
  Cómo conectarla y cómo montarla en otra máquina: docs/DESPLIEGUE.md §H «Réplica de lectura».
- 7 ajustes nuevos `DATABASE_READ_*` (docs/REFERENCIA_DE_AJUSTES.md). Sin rutas ni migraciones nuevas.

### Avisos al actualizar

- Nada cambia sin `DATABASE_READ_URL`. Con ella, `DATABASE_READ_URL` debe usar el **rol de aplicación** (como
  `DATABASE_URL`), nunca el superusuario; dentro de Docker, `postgres:5433` (no `localhost`).
- `ANALITICA_DATABASE_URL` ahora también se comprueba: si esa réplica no responde o va atrasada, el motor analítico
  lee de la principal con su pool propio (antes fallaba la consulta).
- El pool de lectura (`DATABASE_READ_POOL_SIZE` + `_MAX_OVERFLOW`, 3 + 2 por proceso) abre conexiones en la réplica,
  que necesita `max_connections` igual o mayor que la principal (el perfil usa la misma `POSTGRES_MAX_CONNECTIONS`).

## 14-12-2026 — Escala a 20 años: migraciones seguras con volumen y mantenimiento de la base (PENDIENTE 79, piezas 6 y 7)

- **Migraciones con `lock_timeout` y reintentos** (`scripts/migrar.py`): una migración que no consigue el bloqueo de
  una tabla en `MIGRATION_LOCK_TIMEOUT_MS` (5 s) se deshace y se reintenta (`MIGRATION_LOCK_RETRIES`,
  `MIGRATION_LOCK_RETRY_WAIT_S`), en vez de dejar a toda la aplicación en cola detrás. Al acabar avisa de los índices
  inválidos.
- **Vigilante de migraciones** (`tests/test_migraciones_seguras_con_volumen.py`): desde la 373, índices
  `CONCURRENTLY`, columnas nuevas sin default volátil, `UPDATE`/`DELETE` en lotes sobre tablas grandes y tiempos de
  espera prudentes, o justificación en la migración. Las 92 anteriores que no cumplen, congeladas con su motivo.
- **Autovacuum propio de las tablas grandes** (migración 374, `AUTOVACUUM_*`), **`ANALYZE` tras cargas masivas**
  (histórico del BCE y resumen mensual de imputaciones, `ANALIZAR_TRAS_CARGA_MIN_FILAS`), **reindexado concurrente
  semanal** de los índices inválidos o hinchados (tarea `mantenimiento_reindexar`, `REINDEX_*`) y **tamaño por tabla
  con aviso de crecimiento** en Ajustes → Estado del sistema, solo superadmin (`CRECIMIENTO_*`). Orden nueva:
  `python -m app.db.mantenimiento autovacuum|reindexar|tamanos`. En SQLite no hace nada.
- 17 ajustes nuevos (docs/REFERENCIA_DE_AJUSTES.md). Una ruta nueva: `GET /settings/db-growth`.

Medido con la demo de 10 años ×10 (2,9 GB): `alembic upgrade` de la 340 a la cabeza en 47-97 s (caché caliente / fría), ~3 s con bloqueo de
escrituras (docs/RENDIMIENTO.md «Migraciones seguras con volumen»).

### Avisos al actualizar

- Migración `374_autovacuum_de_tablas_grandes` (PostgreSQL): solo cambia parámetros de 11 tablas en el catálogo
  (`SHARE UPDATE EXCLUSIVE`: no para lecturas ni escrituras); a ×10, 6 s con la RLS. Vuelta atrás con `RESET`.
  Cuelga de la 372, como la 373 de otro trabajo: hasta encadenarlas hay **dos cabezas** y `scripts/migrar.py` se para
  con su aviso.
- `scripts/migrar.py` ya **no espera sin límite** a un bloqueo: con transacciones largas abiertas (informes, copias
  con `pg_dump` en marcha) una actualización puede pararse tras los reintentos. Repetir en una hora tranquila o subir
  `MIGRATION_LOCK_TIMEOUT_MS` (0 = como antes). Quien migre con `alembic upgrade` a mano no tiene el límite.
- El límite también puede cortar un `CREATE INDEX CONCURRENTLY` y dejar el índice **inválido**: `migrar.py` lo avisa
  y lo rehace la tarea semanal o `python -m app.db.mantenimiento reindexar`.
- El beat lee `REINDEX_DIA_SEMANA`, `REINDEX_HORA` y `REINDEX_MINUTO` al arrancar: reiniciarlo tras cambiarlos.

## 14-12-2026 — Auditoría inmutable también en las bases creadas desde cero (PENDIENTE 79)

Las bases nuevas se crean desde los modelos y se marcan en la última migración (`scripts/migrar.py`, desde el 01-12-2026), así que no corría la migración 199, que instala los disparadores que impiden modificar, borrar o vaciar `audit_logs` (`app/db/auditoria_inmutable.py`). Comprobado en solo lectura: la base de una instalación local con la demo no los tenía. Ahora `scripts/migrar.py` (setup local y servicio `migrate` de Docker) los instala si faltan, en bases nuevas y existentes, y en una base nueva aplica también el particionado por tiempo de la migración 372 (`convertir`). Si no puede instalarlos, el setup se para: sin ellos la auditoría no es inmutable.

Probado en PostgreSQL 16 temporal: base nueva → 3 disparadores y `security_events`/`ai_usage_logs` particionadas; copia de la demo en la 340 → `upgrade` hasta la 372, disparadores instalados, 677 filas de auditoría y 20.128 eventos de seguridad intactos.

**Aviso al actualizar:** el primer `setup update` tras este cambio escribe «Disparadores de inmutabilidad de la auditoría instalados (faltaban)» en las instalaciones afectadas. Es lo esperado.

## 14-12-2026 — Escala a 20 años: particionado por tiempo de `security_events` y `ai_usage_logs` (PENDIENTE 79, pieza 3)

Medidas todas las tablas candidatas en la demo de 10 años y a ×10; se particionan solo las dos donde compensa (tabla
«particionar / no particionar y por qué» en [docs/RENDIMIENTO.md](docs/RENDIMIENTO.md)). `audit_logs`,
`notifications`, `email_logs`, `ml_prediction_logs`, `exchange_rates` y las instantáneas **no** se particionan.

- En PostgreSQL, `security_events` (por `occurred_at`) y `ai_usage_logs` (por `created_at`) pasan a tablas
  particionadas por año: la tabla de siempre queda como partición histórica (`<tabla>_historico`, sin copiar filas),
  una partición por año con dos de antelación y una por defecto. En SQLite (pruebas) no cambia nada.
- La retención de esos dos tipos borra **años enteros** de golpe cuando todas sus filas han vencido según las
  políticas de cada empresa y **ningún bloqueo legal** las retiene; si no, sigue fila a fila como hasta ahora. Cada
  partición borrada deja `RETENTION_PARTITION_DROP` en la cadena de auditoría.
- Ajustes nuevos: `PARTICIONES_PERIODO` (`anual`), `PARTICIONES_ANTELACION` (`2`), `PARTICIONES_ESPERA_BLOQUEO_MS`
  (`5000`).

### Avisos al actualizar

- Migración `372_particionado_por_tiempo` (PostgreSQL). Bloquea `security_events` y `ai_usage_logs` (lectura y
  escritura) mientras convierte cada una: recorre la tabla tres veces (índice único `(id, fecha)`, `NOT NULL` y
  comprobación del rango). **Medido a ×10** (201 285 y 93 260 filas): 0,37 s y 0,23 s; vuelta atrás 0,51 s y 0,29 s;
  la orden entera de Alembic, unos 8 s. Escala con las filas de esas dos tablas (del orden de 2 s por millón,
  extrapolado). Ida y vuelta con recuento y suma de comprobación idénticos.
- La clave primaria de esas dos tablas pasa a `(id, fecha)` en PostgreSQL. Nada apunta a ellas; el ORM no cambia.
- Las operaciones de particiones necesitan al dueño de las tablas: la pasada diaria usa `DATABASE_MIGRATIONS_URL`
  (o `DATABASE_URL` si la aplicación conecta como dueña). Sin él, la retención sigue fila a fila y las particiones
  futuras las crea el siguiente `alembic upgrade` (las filas sin partición van a la de por defecto: no se pierde nada).
- Las copias (`pg_dump`/`pg_restore` de `setup backup|restore` y del ejecutor de actualizaciones) incluyen las
  particiones; probado volcar y restaurar la base ×10 migrada.

## 14-12-2026 — Rendimiento: la bandeja de ausencias de quien aprueba, dentro del presupuesto (PENDIENTE 79)

`scripts/datos_de_volumen.py presupuesto` sobre la demo ×10 (API en frío, sin caché común, 1 de calentamiento + 5;
tres pasadas). El JSON de `/absences/inbox`, `/absences/my/balances` y `/absences/my` sale **idéntico byte a byte**.

| Petición | Antes | Después |
|---|---:|---:|
| `GET /absences/inbox` (16 filas) | 2 332 ms / 349 consultas | 195-200 ms (máx. 242) / 29 |
| `GET /absences/my/balances` | 125 ms / 29 | 68-85 ms / 26 |

- La bandeja declara de antemano a quién y qué fechas va a leer (las personas de las peticiones, sus días y los
  periodos de sus saldos) y el cuadrante, los festivos, los externos, las personas, las ausencias que solapan, las
  fichas de vacaciones, la explicación y las plazas se leen **una vez para todas las filas** (antes, ~21 consultas
  por fila). Las solicitudes pendientes del motor de aprobaciones se piden ya filtradas por tipo.
- El horario efectivo es más rápido para todos (planificador, capacidad, saldos): las asignaciones de jornada que
  aplican a cada persona se eligen una vez por persona y no una por día, y la jornada y sus asignaciones se leen en
  una consulta (los grupos, solo si alguna asignación es por grupo).
- Sin cambios de comportamiento, de pantalla ni de base de datos: ni migración ni ajustes nuevos. Detalle en
  [docs/RENDIMIENTO.md](docs/RENDIMIENTO.md).

## 14-12-2026 — Rendimiento: el panel de dirección y la lista de proyectos ya no crecen con los años (PENDIENTE 79, pieza 2)

API real, sin caché común, base propia; ms de las peticiones calientes / consultas de la petición entera. El JSON de las
tres sale igual campo a campo (×10 frente a antes del cambio; ×1 en vivo frente a resumen).

| Petición | ×1 antes → después | ×10 antes → después |
|---|---|---|
| `GET /dashboard/kpis` | 549 ms, 41 → 355-409 ms, 29 | 4 191 ms, 41 → 262-307 ms, 29 |
| `GET /dashboard/projects-health` | 417 ms, 39 → 253-311 ms, 29 | 2 923 ms, 39 → 207-272 ms, 29 |
| `GET /projects?page_size=200` | 188 ms, 16 → 141-190 ms, 17 | 1 494 ms, 16 → 144-165 ms, 17 |

- Resumen mensual de imputaciones por empresa, proyecto, persona, tarea y mes (horas, coste y coste convertido): los
  meses cerrados salen del resumen y solo el mes en curso se suma en vivo. Se mantiene solo al guardar (imputaciones de
  meses cerrados y tipos de cambio antiguos) y con la tarea nocturna `resumen_imputaciones_actualizar`.
- Los tipos de cambio se cargan desde la fecha que hace falta (y el último anterior de cada par), no la serie entera.
- Menos consultas en KPIs y salud de proyectos (varias cifras en una consulta). Detalle en
  [docs/RENDIMIENTO.md](docs/RENDIMIENTO.md).
- Ajuste nuevo `RESUMEN_IMPUTACIONES_ACTIVO` (por defecto `True`; `False` = todo en vivo, como antes).

### Avisos al actualizar

- Migración `371_resumen_mensual_de_imputaciones`: tres tablas nuevas (`resumen_imputaciones_mes`, `_total`,
  `_estado`, con RLS) y el índice `ix_imputaciones_proyecto_fecha` (en PostgreSQL, `CONCURRENTLY`). Con vuelta atrás.
- El resumen **se llena después de migrar**: `setup update` y el servicio `migrate` lanzan
  `python -m app.services.resumen_de_imputaciones actualizar` (incremental; no falla si ya existe). Fuera de compose,
  lánzalo a mano una vez. Hasta que se llene, el panel y la lista calculan en vivo (mismas cifras, más lentas). Para
  rehacerlo entero: `... reconstruir` (unos 40 s con 3,3 M imputaciones).
- Quien escriba imputaciones o tipos de cambio **directamente en la base** (SQL, cargas en bloque sin el ORM) debe
  lanzar después `reconstruir`; la aplicación lo mantiene sola.

## 13-12-2026 — Rendimiento: las peticiones que se pasaban del presupuesto sin más volumen (PENDIENTE 79)

Medido con `scripts/datos_de_volumen.py presupuesto` sobre la demo ×10 (API en frío, sin caché común, mediana de 3).
El JSON de las cinco respuestas sale **idéntico byte a byte** antes y después.

| Petición | Antes | Después |
|---|---|---|
| `GET /timesheets/my` | 246 ms, 55 consultas | 29 ms, 11 |
| `GET /timesheets/pending` | 470 ms, 11 | 52 ms, 11 |
| `GET /absences/my/balances` | 225 ms, 43 | 101 ms, 29 |
| `GET /predictions/portfolio-risk` | 393 ms, 158 | 59 ms, 12 |
| `GET /absences/inbox` | 4 917 ms, 818 | 2 029 ms, 349 (**sigue fuera**) |

- «Mis partes» ya no escribe en cada lectura: lee las 8 semanas de una vez y solo guarda si una hoja es nueva o cambia.
- Riesgo de la cartera, saldos y bandeja de ausencias: lecturas en lote en lugar de una por proyecto, saldo o fila;
  la bandeja calcula solo lo que enseña y relee una vez turnos, festivos y externos (`app/core/memo_de_lectura.py`).
- `datos_de_volumen.py`: `--estado` (credenciales propias, para medir varios a la vez) y `--respuestas` (guarda el
  cuerpo de cada GET para comparar el JSON).
- La bandeja de ausencias sigue en ~2 s y ~350 consultas: el horario de un año por persona para la media diaria de
  cada saldo; queda abierto (detalle en [docs/RENDIMIENTO.md](docs/RENDIMIENTO.md)).

### Avisos al actualizar

- Migración `370_indices_bandejas_y_pendientes`: dos índices nuevos (`approval_requests (entity_type, entity_id)` y el
  parcial `ix_timesheets_pendientes` sobre las hojas enviadas). Sin cambios de datos; con vuelta atrás.

## 13-12-2026 — Prueba de volumen: la demo ×2 y ×10 con presupuesto por petición (PENDIENTE 79, pieza 1)

- `scripts/datos_de_volumen.py` (la herramienta del PENDIENTE 60, una sola) suma las órdenes `demo`, `preparar`,
  `presupuesto` y `limpiar`: levanta su propia base en Docker (nunca la del usuario), restaura el volcado de la demo,
  migra, crea el rol con RLS y la multiplica ×N como **historia en años anteriores** (imputaciones, hojas de horas,
  avisos, auditoría encadenada con su HMAC y tipos de cambio; lo antiguo, cerrado). Después arranca la API real, recorre
  las 46 GET de las pantallas principales y compara cada una con el presupuesto de
  [`docs/rendimiento/presupuesto.json`](docs/rendimiento/presupuesto.json) (**300 ms y 30 consultas**, configurables y
  con excepciones por petición); de las que se pasan da las consultas que más pesan y sus planes. Sale con 1 si alguna
  se pasa.
- Medido (×1 / ×2 / ×10, 0,33 → 3,3 M imputaciones, base de 0,9 a 4,4 GB): cumplen 37 / 39 / 36 de 46. **No escalan
  con los años** (×1 → ×10): `dashboard/kpis` (535 → 2 741 ms), `dashboard/projects-health` (443 → 2 213 ms), la
  lista de proyectos (172 → 833 ms) y `timesheets/pending` (86 → 429 ms): agregan o recorren la historia entera.
  **Lo más grave hoy**, sin depender del volumen: `absences/inbox` (3,8-5,1 s y ~820 consultas, una por ausencia
  pendiente a `approval_requests` sin índice por entidad). Detalle y causas en
  [docs/RENDIMIENTO.md](docs/RENDIMIENTO.md#prueba-de-volumen-20-años-y-cliente-10-pendiente-79). No se arregla aquí.

## 13-12-2026 — Wiki: el índice de páginas se ve al entrar en un espacio

Al elegir un espacio, el índice de sus páginas salía en la columna izquierda, debajo de la lista de espacios y fuera de la vista, y a la derecha se ofrecía «Primera página» aunque el espacio tuviera páginas. Ahora el panel derecho muestra el nombre del espacio, su descripción, «Nueva página» y el índice de páginas; la lista de espacios tiene altura máxima y se desplaza (`--wk-espacios-alto`, 45vh por defecto). «Primera página» solo aparece si el espacio está vacío. Sin cambios de datos ni de permisos.

## 13-12-2026 — Rendimiento: bandeja de aprobaciones, enrutado, ausencias y pantallas principales (PENDIENTE 78)

Medido por la API contra una copia de la demo de 10 años (ana.torres y un administrador de empresa; caliente, varias
pasadas). Mismo JSON antes y después (comparado elemento a elemento), y con y sin caché.

| Petición | Antes | Después |
|---|---|---|
| `GET /approvals/requests/pending-my-action` (admin, 365 pendientes) | 8,5-14 s, 1 171-1 182 consultas | 0,3-0,6 s, 11-17 |
| ídem (ana.torres, 51) | ~4 s, 614 | 0,3 s, 13-26 |
| `GET /approvals/requests/pending-my-action/count` (nuevo; barra y escritorio) | (la bandeja entera) | 44-66 ms, 7-11 |
| `GET /sd/tickets/{id}/routing-candidates` (grupo de 72) | 2,1-2,4 s, ~700 | 116-211 ms, 17-20 |
| `GET /absences/my` (admin) | 635-725 ms, 164 | 78-118 ms, 11-14 |
| `GET /sd/tickets?page_size=50` | 1 118 ms, 63 | 161-252 ms, 16-18 |
| `GET /tasks?page_size=500` | 1 676 ms, 25 | 318-427 ms, 23-25 |
| `GET /epics/wiki/spaces` | 817 ms | 86-169 ms, 10-12 |
| `GET /fde/cuentas` (acierto de caché) | 760-884 ms, 50-55 | 31-47 ms, 4-10 |

- **Bandeja de aprobaciones:** el responsable directo de cada solicitante y los grupos de los pasos abiertos se
  precargan una vez por bandeja (antes, una consulta por solicitud y paso). Nuevo
  `GET /approvals/requests/pending-my-action/count` → `{"pending_count": N}` para la barra superior y el escritorio, que
  antes descargaban la bandeja entera en cada pantalla; mismo cálculo, en la caché común (empresa + persona).
- **Invalidación por tablas** (`app/core/invalidacion_por_tablas.py`): una caché declara de qué tablas depende y
  cualquier escritura en ellas la invalida para esa empresa al confirmar (para todas si es masiva); el TTL
  (`CACHE_COMPARTIDA_TTL_S`) acota el resto. La usan el contador de aprobaciones y el escritorio FDE.
- **Candidatos de enrutado:** puntuación de todo el grupo con consultas agrupadas; mismas puntuaciones en 120 tickets.
- **Ausencias:** el idioma de quien mira se calcula una vez por lista, no por ausencia.
- **Listas:** `UserPublic.email` de salida sin revalidar como `EmailStr` (250 de 350 ms en 500 tareas; entrada sigue
  validada), responsable precargado en tareas, elemento de servicio precargado en tickets, calendario SLA memorizado
  por sesión, espacios de wiki con un `COUNT` agrupado en lugar de cargar todas las páginas.
- **Frontend:** la campana y el escritorio usan el contador; el escritorio cuenta las tareas hechas con una página de
  1 (antes recorría 5 páginas de 200).
- **Índices (migración `361`, tras la `360`):** `approval_requests (organization_id, status)` y
  `sd_tickets (organization_id, created_at)` (la página de tickets, 310 ms → 4 ms). Con `downgrade`.

Sin ajustes nuevos (se reutiliza `CACHE_COMPARTIDA_TTL_S`). Pendiente medido: `/documents/carpetas` (393 carpetas,
227 kB, 250-900 ms con 15 consultas: el árbol son 120-180 ms; el resto, serializar) y `/absences/my/balances`
(~40 consultas acotadas por tipo de saldo, 240-560 ms).

## 13-12-2026 — Rendimiento: riesgo de desvío, panel y horas imputadas con la demo de 10 años (PENDIENTE 78)

Medido por la API contra una copia de la demo (detalle en
[docs/auditoria/78_RENDIMIENTO_PANEL_Y_PREDICCIONES.md](docs/auditoria/78_RENDIMIENTO_PANEL_Y_PREDICCIONES.md)).
Mismo JSON antes y después, y con y sin caché (comparado campo a campo).

- **Riesgo de desvío (`POST /predictions/overrun-risk`):** la lista de proyectos pedía más que el tope del servidor
  (100) y el cliente caía a una petición por proyecto (~250/min, 429). Ahora el servidor devuelve `lote_max` y el
  cliente trocea en lotes en paralelo; sin recargar al volver a la ventana. El cálculo es de verdad en bloque
  (tareas, costes y carga del equipo en consultas agregadas, un solo modelo cargado, un solo `commit` del registro):
  lote de 50 de 21,9-37,9 s → 208-305 ms (19-20 consultas); uno solo 541-583 ms → 82-122 ms.
- **Panel (`/dashboard/kpis`, `/dashboard/projects-health`):** solo se calcula el coste (antes también ingresos por
  tarifas), sumado en SQL por proyecto y persona; tipos de cambio solo de las monedas que hacen falta; ALM sin N+1.
  kpis 16,1 s → 411-861 ms (41 consultas), salud 13,4-14,3 s → 325-752 ms (39).
- **Caché encima** (`app/core/cache_compartida.py`, Redis o memoria, clave con empresa y ámbito):
  `PREDICCIONES_CACHE_TTL_S` (120 s) y `PANEL_CACHE_TTL_S` (60 s); 0 la apaga. Con caché: 49-101 ms y 9-13 consultas.
- **Horas imputadas (`/analitica/metricas/horas_imputadas/consultar`):** 113-289 ms en caliente (30 consultas);
  la primera llamada de cada proceso baja al leer el catálogo con el lector C de YAML (0,8 s → ~0,1 s).
- **Índices (migración `360`):** imputaciones por proyecto y persona, sin importe y por persona y fecha; tareas por
  proyecto y estado; tipos de cambio por par y fecha; registro de predicciones por proyecto y fecha (PostgreSQL con
  `INCLUDE`, `CONCURRENTLY`; ~115 MB con la demo).

**Aviso al actualizar:** la migración 360 crea los índices en caliente (~20 s con la demo).

## 13-12-2026 — Rendimiento de la plataforma con la demo de 10 años (PENDIENTE 78)

Medido sobre una copia de la demo (detalle y cifras en [docs/RENDIMIENTO.md](docs/RENDIMIENTO.md)):

- **PostgreSQL:** `shared_buffers`, `effective_cache_size`, `work_mem`, `maintenance_work_mem`, `random_page_cost` de
  SSD, `effective_io_concurrency`, `max_wal_size`, JIT apagado, consultas de más de 1 s al log y `/dev/shm` de 512 MB,
  todo por ajuste (`POSTGRES_*`). Las agregaciones de imputaciones del panel ya no van a disco (-27/-28 %).
- **`setup demo`** termina con `ANALYZE`: antes 348 de 619 tablas quedaban sin estadísticas tras la carga.
- **API:** gzip de las respuestas de texto sin nginx delante (`/tasks` de 500: 1,7 MB → 97 kB) y
  `Cache-Control: no-store` por defecto en `/api/`. Caché común con TTL por empresa, con o sin Redis
  (`app/core/cache_compartida.py`).
- **nginx:** estáticos precomprimidos (nivel 9) con `gzip_static`, la API con gzip 5 (antes 1), caché de un año solo
  para `/assets/` (los iconos sin hash ya no se quedan viejos un año).
- **Pantallas:** `/tasks` pide una página de hasta 500 en vez de recorrer las 42.705 tareas (211 → 21 peticiones);
  `unread-count` y `/alerts` una vez por carga (antes 2-3); `staleTime` 60 s, caché 15 min y sin reintentar los 4xx.
  En 12 pantallas: 461 → 247 peticiones.

**Aviso al actualizar:** recrear `postgres` para que tome los parámetros (lo hace `setup start|update`; o
`docker compose up -d postgres`) y reconstruir la imagen `web`. En un servidor dedicado, ajustar
`POSTGRES_SHARED_BUFFERS` y `POSTGRES_EFFECTIVE_CACHE_SIZE` a su memoria (`.env.example`).

## 13-12-2026 — Cierre: tablas del kit, vigilantes y demo sin cuentas vacías

- **Tabla del kit:** la última fila dejaba una línea solo bajo la primera columna (la celda que titula la fila no
  perdía su borde); la columna `codigo` ya no se parte en dos líneas («ALR-» / «0023»); `sinSalto` para otras
  columnas. Vigilante `tablaUltimaFilaSinLinea.test.ts`.
- **Portal (equipo):** la lista de elección usa la caja del kit (`ds-card ds-card--inset`), no una propia.
- **Módulos:** `/api/v1/portal-valor` (parte del equipo del portal de valor) se cierra con el módulo `fde`.
- **Textos de error:** `portal_periodo_no_valido` y `portal_informe_ya_publicado` iguales en la API y en la pantalla.
- **Referencia de ajustes y `.env.example`:** los 12 `FDE_SALUD_*` y los 8 `PORTAL_*` del portal de valor con su fila.
- **Demo:** las 7 personas de entrar en la demo lideran cada una una cuenta FDE vigente («Mis cuentas» ya no sale
  vacío); las lecciones del proyecto Contecflow con tipo, categoría y origen válidos.

## 13-12-2026 — Actualizaciones y restauraciones sin perder datos

- **Actualizaciones (PENDIENTE 53):** paso nuevo `parada` antes de la copia previa: se paran api, worker y beat (local:
  `setup dev stop`; o `ACTUALIZACIONES_CMD_PARAR`, ajuste nuevo). Antes la copia se hacía con la aplicación en marcha
  y, si había que volver atrás, se perdía lo guardado entre la copia y el fallo. Si la parada falla, la aplicación se
  vuelve a arrancar y no se toca nada.
- **Restaurar en Docker** (`setup restore` y la vuelta atrás de una actualización): la base se borra y se crea antes de
  `pg_restore --single-transaction --exit-on-error`. Con `--clean` quedaban las tablas que la copia no tenía (las de la
  migración nueva) y una clave ajena desde ellas hacía fallar la restauración. Probado con PostgreSQL + pgvector:
  la extensión y los permisos del rol de la aplicación se conservan y no queda nada de después de la copia.

**Aviso al actualizar:** quien tenga `ACTUALIZACIONES_CMD_REINICIO` propio debe poner también
`ACTUALIZACIONES_CMD_PARAR`; sin él la actualización no empieza (no se copia con la aplicación escribiendo).

## 13-12-2026 — Repaso de diseño y usabilidad (móvil, FDE, rejillas) y arreglos encontrados

- **Barra superior en móvil:** el botón del menú pasa a ser el primero de la barra (antes flotaba fijo y tapaba la
  barra y la banda del aviso de MFA); a 640 px o menos los botones son cuadrados iguales, no se encogen (el «+», el
  micro y el cuaderno quedaban de 18 px montados sobre el vecino), la campana y el perfil tienen la misma altura y
  el perfil sube a la fila de la ruta para que la búsqueda y los botones quepan en una sola fila.
- **Pestañas en móvil (`Tabs` del kit):** una fila con desplazamiento horizontal y la activa a la vista (FDE pasaba
  de 10 pestañas en 4 filas).
- **«Servicio no disponible» en toda la app (ABAC):** con una política con ventana de fechas guardadas con zona, la
  comparación con fechas sin zona fallaba y el ABAC cerraba (403 `servicio_no_disponible_temporal`); ahora compara en
  UTC (`as_utc`). Test `test_ventana_de_la_politica_con_fechas_con_zona`.
- **FDE · Mis cuentas sin N+1:** el escritorio de cuentas, la salud, el valor, despliegues e incorporación se calculan
  en lote para todas las cuentas. Medido con 15 cuentas: **884 → 65 consultas** (7,7 s → 1,7 s) y la misma respuesta.
- **Errores 500 que salían en el recorrido** (toast «Error inesperado del servidor»): la marca de la empresa con
  `custom_css_vars` que no era JSON daba 500 en cada pantalla (ahora sin variables); un nivel de clasificación propio
  con una base que no es D6 tiraba la ficha de **todos los tickets** (ahora se ignora); el listado de **Documentos**
  daba 500 con documentos sin estado de aprobación (ahora el estado puede ir vacío). La demo ya no genera esos datos
  (`zz_relleno`: base D6 y JSON en `*_vars`).
- **Panel de proyectos:** los KPI globales solo se piden con `panel.administrar` (antes cada jefe de proyecto veía
  el toast «Acceso denegado» al abrir su panel) y la tarjeta de tareas vencidas no sale con un 0 falso.
- **`Tabla` del kit:** la columna que titula la fila tiene un ancho mínimo (`--tabla-ancho-min-titulo`); en
  Documentos el título y su ruta salían partidos palabra a palabra.
- **Ficha de ticket:** «Reasignar» y «Corregir asignación» en una fila con su separación (antes pegados).
- **Ruta de la barra superior:** una pantalla fuera del menú se nombra por su clave (`/imputar` → «Registrar horas»;
  antes salía «imputar», el trozo de la URL) y no se repite el nombre cuando sección y pantalla coinciden
  («Configuración › Configuración › Divisas»).
- **Menú lateral en móvil:** la sombra solo con el menú abierto (cerrado asomaba una franja gris a la izquierda).
- **SLA:** el rótulo de prioridad salía como `ticket.prioridad.TicketPriority.p3_medium`; `rotulo()` usa el valor del
  enum.
- **Épicas al 100 % «En progreso»:** la demo dejaba épicas con todas las tareas hechas en curso (71), con un estado no
  válido (`todo`, 47) o «hechas» a medias (409). Nuevo paso `historia/p999_coherencia.py` que pone el estado según
  el avance (848 corregidas).
- **Desplegables con opción vacía propia** («Sin clasificar», «Todas»): el `Select` del kit ya no añade además
  «Selecciona…».
- **Pie de diálogo:** clase `modal-pie__izquierda` para la acción destructiva; Detalle de tarea y Configuración de SLA
  usan `PieDeModal` (fuera `.tsk-footer`, `.tsk-edit-actions` y pies propios), y el botón de IA de la tarea va en
  `ui-rejilla-campos__accion`.
- **Restos de rejilla (PENDIENTE 73):** ~30 rejillas de columnas fijas con campos pasadas a `.ui-rejilla-campos`
  (proyectos y plantillas `prj-grid-*`, gobierno, agenda, portal UAT, RACI, tarifas, informes, recursos, cambios,
  tickets, colas, firma electrónica, habilidades, calendarios SLA, usuarios del portal, cartera, aprobaciones,
  automatizaciones…) y «Externalizar tarea» con los `Select` del kit. El vigilante `rejillaDeCamposDelKit` gana una
  **quinta regla** (clase de columnas fijas con campos dentro) con lista de excepciones con motivo.

## 13-12-2026 — PENDIENTE 76 (bloques 5-7): autoservicio, centro de alertas, formación del portal y almacén local

Detalle: [docs/portal/PORTAL_SERVICIO.md](docs/portal/PORTAL_SERVICIO.md),
[docs/portal/FORMACION_DEL_PORTAL.md](docs/portal/FORMACION_DEL_PORTAL.md) y
[docs/ALMACENAMIENTO.md §5 bis](docs/ALMACENAMIENTO.md) (migración `340_portal_alertas_formacion_y_autoservicio`).

- **Centro de alertas** (`/portal-alertas`): redactar, traducir a los 8 idiomas, enviar a revisión, **aprobar con
  SoD** (motor común, tipo `portal_alerta`; quien redacta no aprueba) y publicar a todos, clientes, afectados por la
  CMDB o por despliegues, papel o persona; banner, campana, push, sección «Alertas» y acuses «leída» y «medida
  aplicada» con seguimiento. Fuentes CVE/NVD y CERT opcionales que **solo crean borradores**.
- **Formación del portal** (`/formacion-portal` y «Mi formación»): curso, documento, presentación, vídeo, enlace,
  cuestionario y ruta; publicación con aprobación; asignación a todos, cliente, papel o persona, recomendada u
  obligatoria con plazo; reglas automáticas; visor con avance, cuestionarios, certificados `CER-` en PDF,
  recordatorios, responsable de formación del cliente e informe por cliente (CSV/PDF).
- **Autoservicio y servicio** en el portal: documentación viva con comentarios y búsqueda, reuniones (agenda, actas con
  tareas que pasan a petición, reservas con el equipo), usuarios y papeles, altas y bajas (con su SSO), catálogo con
  precio y plazo, horas y bolsas con aprobación interna del cliente, integraciones Teams/Slack/webhook, claves de API
  y exportación, cumplimiento (certificado de SLA con huella, evidencias), adopción y comparativa anónima, primer
  acceso guiado, notificaciones push de la PWA, marca blanca y **modo demostración** para ventas
  (`/portal-autoservicio`).
- **Almacén local con cuota**: límite por fichero y tipo y cuota total del respaldo local con aviso en Configuración ›
  Almacenamiento; **`setup migrar-almacen-s3`** pasa lo local a S3/MinIO verificando el SHA-256.
- Demo: `historia/p72_portal_alertas_formacion.py` (10 años de alertas con su circuito y acuses, formación con
  certificados, peticiones, reservas, comentarios).
- BPM: 4 procesos nuevos en el catálogo (`portal_security_alert`, `portal_training_assignment`,
  `portal_self_service`, `local_storage_migration`), enlazados a sus módulos. `.env.example` lleva los 21 ajustes
  `PORTAL_*` nuevos con su valor de partida.

**Avisos al actualizar**

- La migración 340 crea 12 tablas `portal_*` (RLS) y amplía `training_courses`, `training_enrollments` y
  `user_certifications` (`user_id` pasa a admitir nulo para los usuarios del portal). La formación interna no cambia:
  filtra lo del portal.
- Sin S3, el respaldo local tiene **cuota de 2 GB** por defecto (`ALMACEN_LOCAL_CUOTA_MB`; 0 = sin cuota) y límites por
  tipo (`ALMACEN_LOCAL_MAX_MB_POR_TIPO`): una instalación que ya los pase rechazará subidas nuevas con
  `almacen_local_lleno` hasta subir la cuota o migrar a S3 (`setup migrar-almacen-s3`).
- Ajustes nuevos del grupo `portal_servicio` (Config. dinámica). Las fuentes automáticas de alertas y el modo
  demostración van apagados.
- Capacidades nuevas `portal.alertas.gestionar` y `portal.alertas.aprobar`; `formacion.gestionar` abre también la
  formación del portal.

## 13-12-2026 — PENDIENTE 76 (bloques 1-4): portal de valor del cliente

Detalle: [docs/portal/PORTAL_DE_VALOR.md](docs/portal/PORTAL_DE_VALOR.md) (migración `330_portal_de_valor`).

- **«Lo que hemos conseguido juntos»** (portal › Resumen › Lo conseguido): resultados FDE publicados con partida,
  objetivo, real y evolución; objetivos cumplidos, tiempo hasta el primer valor, ahorro y ROI (solo si hay coste y
  ahorro) y lo pendiente. **Informe ejecutivo mensual**: lo prepara la IA del catálogo (ruta `portal_valor`, sin
  proveedor fijo) el día configurado, el FDE lo revisa, edita y publica en **FDE › Portal**, y se envía a la hora
  configurada a los destinatarios que elige el cliente con un **enlace firmado que caduca**; PDF por `s3_service`.
- **Aprobaciones con firma**: el equipo pide la aprobación (motor común `approval_engine`, aprobador externo
  «cliente»); el cliente firma (nombre, cargo, aceptación; esign) o rechaza con motivo en **Entrega › Aprobaciones**.
- **Facturas**: estado de cobro, descarga, previsión de lo que se facturará y **pago online** con pasarela
  configurable (`PORTAL_PASARELA_DE_PAGO`: Stripe o el doble de pruebas, que no funciona en producción); el pago
  confirmado apunta el cobro como la pasarela de P74.
- **Estado del servicio privado** (sus servicios, disponibilidad, incidencias y mantenimientos con texto de negocio) y
  **proyecto en vivo** (hoja de ruta entregado/en curso/próximo con demos, horas y previsión al cierre, riesgos
  explicados por el equipo).
- **Pregunta a tu cuenta**: asistente con herramientas que solo leen datos de su empresa y según sus permisos; puede
  proponer una petición. **Votación de peticiones**: un voto por persona; el peso suma en las necesidades de producto
  del FDE.
- Demo (`historia/p71_portal_valor.py`): 10 años de informes, aprobaciones, pagos, peticiones del portal y votos.

**Avisos al actualizar**

- La migración 330 crea `portal_informes_ejecutivos`, `portal_informe_destinatarios`, `portal_aprobaciones`,
  `portal_pagos` y `portal_votos` (RLS por empresa); la 350 (P74) va después.
- Ajustes nuevos del grupo `portal_valor` (Ajustes avanzados): pasarela, día y hora del informe, caducidad del
  enlace, tokens de la IA, peso de los votos, disponibilidad y retención de votos y destinatarios. Sin pasarela
  configurada no se ofrece el pago online.
- Nuevas rutas `/portal/valor/*` (portal) y `/portal-valor/*` (equipo, `fde.trabajo`/`fde.gestionar`).

## 13-12-2026 — PENDIENTE 74: cobros y pagos; demo sin nada vacío (ficheros, justificantes, flujos)

- **Cobros de facturas y pagos a proveedores** (docs/FACTURACION_COBROS.md, migración `350_cobros_y_pagos`): tablas
  `cobros` y `pagos` (fecha, importe exacto, medio, referencia, conciliación); la factura calcula lo cobrado y su
  estado de cobro (pendiente, parcial, cobrada, vencida). En **Facturas → ficha** sección **Cobros**: total, cobrado,
  saldo, «Registrar cobro», conciliar y quitar. Rutas `GET/POST /invoices/{id}/cobros`, `POST …/conciliar`,
  `DELETE …/cobros/{cobro}` (`facturacion.gestionar`) y las de pagos bajo
  `/enterprise/subcontractors/{sub}/invoices/{inv}/pagos` (`empresa.gestionar`, con segregación de funciones).
  El resumen de facturación cuenta los cobros parciales.
- **Demo**: todo documento sembrado tiene su fichero real en el almacén (`historia/p985_ficheros.py`: 16.007
  versiones, 36,3 MB), los gastos su justificante, las bajas y permisos su parte o justificante, y los tickets
  resueltos su artículo de la KB; 10 años de cobros y pagos (parciales, retrasados, impagados) en vez de notas
  internas; lecciones con categoría y tipo válidos; despliegues FDE con la fecha de su último despliegue; 0 tipos de
  flujo sin instancias en una sola pasada (también los procesos BPMN de los editores); repetir la siembra completa ya
  no duplica sprints, gastos ni reglas de automatización de la siembra base.

**Avisos al actualizar**

- La migración 350 crea un cobro (o pago) por el total de cada factura ya pagada, con su fecha de pago.
- Una factura con cobros ya no se puede anular (código `factura_con_cobros_no_se_anula`): se emite una rectificativa.
- «Marcar como cobrada» y el webhook de Stripe registran un cobro (medio `otro` / `pasarela`) en vez de cambiar solo
  el estado.

## 13-12-2026 — PENDIENTE 77: la IA y las herramientas como coste, tipos del BCE y el proyecto «Contecflow»

- **Partidas `ia` y `herramientas`** en los presupuestos (docs/PRESUPUESTOS_Y_DIVISAS.md): real mes a mes de la IA
  desde `ai_usage_logs.cost_usd` del proyecto (al tipo de cambio de su día; el uso sin proyecto según
  `BUDGET_AI_UNATTRIBUTED_RULE`) y de las herramientas desde licencias y contratos de ALM y gastos de software;
  semáforo de consumo con el umbral `presupuesto`, previsión al cierre (`BUDGET_AI_FORECAST_METHOD`, de serie al
  ritmo real) y pestaña **IA y herramientas** en la ficha (por agente y modelo, por tarea y por recurso de ALM).
  Las plantillas nuevas traen estas partidas (`BUDGET_TEMPLATE_DEFAULT_TYPES`). Precio con **moneda propia** en las
  partidas «unidades × precio».
- **Tipos de cambio del BCE**: carga del histórico `eurofxref-hist.xml` (`TIPOS_BCE_HISTORICO_URL`,
  `EXCHANGE_RATES_HISTORY_FROM`), idempotente y en segundo plano; aviso de tipos antiguos
  (`EXCHANGE_RATES_STALE_DAYS`) en Divisas y en cada presupuesto. Pantalla **Configuración → Divisas**
  (`divisas.administrar`): estado, «Actualizar ahora», «Cargar histórico» y tabla con buscador. Rutas nuevas
  `GET /currency/estado`, `GET /currency/tipos`, `POST /currency/cargar-historico`; actualizar y cargar quedan en la
  cadena (`SYNC`).
- **Demo**: `historia/p12_tipos_bce.py` activa la actualización automática y carga ~160.000 tipos;
  `historia/p80_proyecto_contecflow.py` siembra el proyecto «Contecflow · plataforma PSA a medida» (PRJ-CFLOW) desde
  el historial real del repositorio (`scripts/extraer_proyecto_contecflow.py` → `app/data/demo/proyecto_contecflow.json`):
  épicas por módulo, tareas, sprints, presupuesto con IA y herramientas, UAT, PIR, wiki, de incidencia a código y
  peticiones de cambio.
- Diseño: leyenda y ayuda de los gráficos de presupuesto legibles en claro y oscuro; el nivel de riesgo del proyecto
  se muestra traducido (antes salía `medium`); en móvil (≤ 480 px) los diálogos largos desplazan dentro del panel
  (el contenido se salía del fondo).

### Avisos al actualizar

- Migración **320**: `ai_usage_logs.project_id` y `task_id`, `alm_licenses.partida_presupuesto`, `budget_lines.moneda`
  (todas opcionales) y `ia,herramientas` añadidos a `BUDGET_LINE_TYPES` guardado. Nada se retira.
- `BUDGET_ALM_LINE_TYPE` pasa de `licencias` a `herramientas` y `software` (gastos) va a `herramientas`; las licencias
  de ALM de meses pasados cuentan ahora como **real** (antes solo comprometido). Quien quiera lo de antes, lo cambia en
  Ajustes → Presupuestos.

## 13-12-2026 — PENDIENTE 75: contecflow para FDE

- **Módulo `fde` y pantalla `/fde`** (docs/FDE.md): «Mis cuentas» con una tarjeta por cliente (salud, valor,
  despliegues, UAT pendiente, incidencias y SLA en riesgo, siguiente hito, horas, peticiones e incorporación),
  despliegues con runbook e historial, valor entregado, del campo al producto, activos reutilizables, incorporación de
  datos, agenda de campo, carrera FDE y asignaciones. Capacidades `fde.trabajo` (internos) y `fde.gestionar`
  (dirección y PM). Reutiliza la salud de cliente, `FeatureRequest`, épicas, Git, integraciones, calendario, gastos,
  competencias, formación, evaluaciones, roles personalizados y el menú por rol.
- **Salud de la cuenta** sin tabla: pesos y penalizaciones en Ajustes → Salud (`FDE_SALUD_*`), semáforo en la métrica
  `salud_cuenta` (verde desde 70, rojo por debajo de 45), foto mensual en la cadena y **alerta nueva**
  `fde_account_red` al FDE líder y a su responsable.
- **Rol «FDE» con menú reducido**: `POST /api/v1/fde/perfil/preparar` siembra competencias, cursos y la plantilla de
  evaluación y, con `org.administrar`, el rol personalizado y su menú. El menú por defecto admite ahora claves de rol
  personalizado (`personalizado:<nombre>`).
- **Procesos BPM** `fde_deployment_onboarding`, `fde_value_tracking`, `fde_data_onboarding`, `fde_field_to_product` y
  `fde_client_stay`; tipo de retención y bloqueo legal `estancias_en_cliente`. Demo: `historia/p70_fde.py`.

### Avisos al actualizar

- Migración **313**: 10 tablas nuevas y columnas `feature_requests.origen` (`portal` por defecto),
  `tasks.solo_para_cliente` y `git_pull_requests.solo_para_cliente` (falso por defecto). Nada se retira.
- El módulo `fde` entra en los módulos por defecto (encendido); quien no lo quiera, lo apaga en Ajustes → Módulos.
- Nueva configuración de alerta `fde_account_red` (encendida) y 12 ajustes `FDE_SALUD_*` con valores por defecto.

## 13-12-2026 — PENDIENTE 74: la demo con 10 años de uso

- **`setup demo` siembra la historia** (`app/db/seed_parts/historia/`, al final de `python -m app.db.seed`; lo usan
  `setup.sh`, `setup.bat` y la ruta Docker `scripts/docker_stack.py`): módulos por dominio descubiertos solos
  (`ORDEN` + `sembrar(db, ctx)`), contexto común con semilla fija, fechas de 10 años, nombres ficticios e inserción
  masiva que respeta la empresa (`_contexto.py`); `p90_completar` rellena huecos por proyecto, cliente y persona;
  `zz_relleno` deja cada tabla con al menos 10 filas (miles en las de trabajo diario) por introspección de los
  modelos. Medido: ~4 min, ~789.000 filas en 599 tablas, 0 tablas por debajo del mínimo (11 exentas con motivo),
  0 personas, proyectos o clientes con algo vacío y 0 tipos de flujo sin instancias.
- **Módulos de organización a flujos** (contrato y tabla en `historia/LEEME.md`): `p10_organizacion` (grupo de 3 empresas, sedes, festivos,
  áreas y departamentos, ~230 personas con altas y bajas año a año, costes con IPC, tarifas por grado), `p30_clientes_proyectos`
  (125 clientes externos e internos, oportunidades, ~250 proyectos con fases, tareas, sprints, entregables, UAT,
  riesgos, cambios, contratos y lecciones), `p20_personas` (ausencias, ~350.000 imputaciones, partes, horas extra,
  evaluaciones y formación), `p40_finanzas` (facturas y cobros, proveedores, gastos, presupuestos, cargos internos,
  cierres) y `p50_aprobaciones_bpm` (todos los tipos de aprobación con sus pasos, decisiones y delegaciones, BPMN,
  demanda y automatizaciones). Tres módulos `SIEMPRE` completan lo que falte en cada siembra: `p60_flujos_tardios`,
  `p61_cobertura` (nadie, ni `admin`, entra y ve su bandeja, solicitudes, imputaciones, ausencias, tareas o avisos
  vacíos) y `p62_proyectos_completos` (todo proyecto de la empresa, también los del seed base y los que crea
  `p90_completar`, con épicas, tareas según sus horas, sprints si es ágil, hitos, dependencias, entregables, UAT,
  riesgos, cambios y presupuesto con su aprobación, carpeta y documentos con versiones, imputaciones, comentarios y
  actividad). Medido en una base limpia: personas sin flujo 0, tipos de flujo sin instancias 0, proyectos sin épicas,
  tareas, documentos, imputaciones o flujos 0. Sin migraciones. Solo fuera de producción; datos ficticios. Los
  documentos sembrados no tienen fichero en el almacén (solo ficha, versiones y enlaces).
- **Service desk, conocimiento, CMDB, colaboración y ML/BI con datos propios** (`p63`…`p67`, tabla en
  `historia/LEEME.md`; antes los cubría el relleno con textos plantilla): ~13.600 tickets de 10 años con conversación
  real por escenario, SLA cumplidos e incumplidos, escalados, CSAT, problemas y errores conocidos, cambios con CAB,
  incidentes graves y guardias; wikis por área y proyecto, KB con versiones y traducciones, lecciones, cuaderno y
  gestor documental con 500 ficheros reales ligeros guardados por `s3_service`; ~1.200 CIs con grafo de dependencias,
  software, vulnerabilidades, licencias y activos; chat interno y del portal, avisos, reuniones con actas, NPS,
  formularios, auditorías, certificaciones, GRC y OKR; y para el ML/BI (`p65_ml`, ORDEN 69, tras todo lo anterior)
  modelo de sobrecoste entrenado, riesgo de proyectos, predicciones de tickets que la evaluación da por buenas,
  triaje y asignación, estimaciones y series de 10 años (métricas ITSM diarias, utilización, burnout, salud,
  EVM, previsión de ingresos, seguridad) con rupturas y anomalías etiquetadas (`anomalia:<clave>`).
- **Medidor** `scripts/medir_siembra_demo.py` y **vigilante** `tests/test_siembra_historia_postgres.py` (con
  `SIEMBRA_DEMO_URL`; `scripts/test_postgres.py --con-siembra-demo` crea y siembra la base).
- **Avisos al actualizar:** `setup demo` tarda ahora unos 4 minutos más y la base demo ocupa más (~800.000 filas).
  `python -m app.db.seed --sin-historia` siembra solo lo de antes. Lo sembrado con efectos fuera (SSO, webhooks,
  integraciones, políticas, retención) queda desactivado.

## 13-12-2026 — `setup demo` siempre sobre una base nueva

- `setup.bat demo` / `setup.sh demo` (modo Docker) ya no siembran encima de lo que haya: si la base tiene esquema
  hacen una copia de seguridad (`backups/`, etiqueta `-antes-de-demo`; sin copia no se borra nada), borran y crean
  la base vacía, el servicio `migrate` aplica el esquema y se carga la demo (`scripts/docker_stack.py`,
  `rehacer_base_desde_cero`). La siembra no usa la cola de Redis (`segundo_plano.ejecutar_sin_cola`).
- **Aviso al actualizar:** `setup demo` borra la base actual (con copia previa). Para conservar los datos, `setup start`.

## 12-12-2026 — Formularios alineados en todo el producto y fin del bucle de avisos

- **Rejilla de campos del kit** (`.ui-rejilla-campos`, `components/ui/index.css`): cada campo ocupa 4 filas (etiqueta,
  control, ayuda, error) con subgrid, así que etiquetas, cajas, casillas e interruptores quedan a la misma altura
  aunque una etiqueta ocupe dos líneas. Sustituye a las rejillas propias con `auto-fit` + `align-items: end` de
  documentos, auditorías, formularios, PIR, presupuestos, reuniones, aprobaciones, BI, cuaderno, CMDB, software,
  service desk y plantillas de proyecto; los botones pasan a un pie debajo. IA → «Por función» lleva el nombre de la
  función en su propia celda. En móvil la casilla y el interruptor ya no se estiran (`ui/Opciones.css`).
  Vigilante: `src/__tests__/rejillaDeCamposDelKit.test.ts` (excepción con motivo: `.pir-fila-editable`).
- **Restos de la rejilla de campos** (mismo día): `Segmentado` admite `etiqueta` y se monta como campo del kit
  (`ui-form-field`, etiqueta en la fila 1) en los 6 bloques de la PIR (plazos, plantilla, resultado global, lección);
  `DateInput`/`CampoFecha` admiten `error` como `Input` (fila de errores de la rejilla). Escaneos de software: el campo
  secreto deja su `<label class="sdm-field">` por `Input`/`Textarea` del kit (insignia «puesta» en la etiqueta, «quitar»
  en la ayuda). Rejillas de columnas fijas pasadas a `.ui-rejilla-campos` (sin CSS por pantalla): escenarios
  (`.scn-form-grid`), proveedores (`.prv-rejilla`, `.prv-completo`; las tarjetas de la ficha quedan como `.prv-bloques`),
  externos, clientes, ALM (`.almf-rejilla-2`, centros de coste), aprobaciones, cambios y anuncios de service desk,
  evaluaciones, subcontratas, BPM, lecciones, demanda (idiomas), chat (e-discovery), contratos, gobierno del dato,
  campos de entidad y plantillas de proyecto; los campos envueltos en `<div>` + mensaje pasan a `error=`, las casillas de
  búsqueda sin etiqueta ganan etiqueta y los botones de «añadir» salen de la rejilla. CSS propio muerto borrado.
  El vigilante detecta también rejillas de formulario de columnas fijas (`FIJAS_PERMITIDAS`: 3 diseños de dos zonas
  con motivo). Fila 73 de PENDIENTE.
- **Últimos formularios con campos propios** (13-12-2026): `ChatAdminPage` pierde su `Field`/`.cadm-field`/`.cadm-input`
  (retención, legal hold, integraciones y webhooks usan `Input`/`Select`/`Textarea` del kit en `.ui-rejilla-campos`, con el
  botón en un pie `u-actions-8`); el modal del catálogo de service desk deja `u-grid2-14` + `u-col-full` por
  `.ui-rejilla-campos` + `__ancho` (casillas y SLA como campos de la rejilla, pie fuera); respuestas predefinidas y SLA de
  service desk dejan `.sdcfg-grid2-8`. Kit nuevo: `.ui-rejilla-campos__accion` (botón de fila en la fila de los controles,
  subgrid) y `.ui-rejilla-campos--con-accion` (columnas de 110px) sustituyen a `.prv-tramo` (tramos de contrato y filas
  de servicios de proveedores). CSS muerto borrado. Vigilante: sin `<label className="xxx-field">` propio en .tsx, sin
  `.ui-field` dimensionado con `flex:` y comprobación de que el kit define `__accion` y `--con-accion`.
- **Fin de `u-grid2-14` y de las columnas fijas `u-grid2-*` en formularios** (13-12-2026): los 24 formularios que usaban la utilidad `u-grid2-14` (ALM: activos, licencias, contratos, proveedores; contratos, gastos, riesgos, cambios, entregables, alta de tarea, alta de contacto y edición en ClientPortalUsuarios, FormularioDeProyecto, plantillas de proyecto, reglas de automatización, proveedores de IA, conversaciones gobernadas, usuarios y roles, SLA, división de ticket, sprints, formulario de entrada…) y unos 35 con `u-grid2-12`/`u-grid2-10` (analítica, reservas de recursos, capacidad, dependencias, organizaciones, calendarios SLA, detalle de tarea, ajustes de alertas, portal del cliente…) pasan a `.ui-rejilla-campos` con `Input`/`Select`/`Textarea`/`DateInput`/`Checkbox`/`Segmentado`/`FormField` del kit y `error=`/`hint=` en lugar de `<div>` + mensaje; los botones salen a `PieDeModal` o `u-actions-8` (varios modales los llevaban dentro de la rejilla). `PortalField` se monta como `ui-form-field` (etiqueta en la fila del kit). `u-grid2-14` se borra de `index.css`; `u-grid2-12`/`u-grid2-10` quedan para tarjetas, KPI y datos. CSS propio muerto borrado (`.alm-toggle*`, `.alm-label`, `.aih-default-check`, `.orgs-grid-3`, `.sdcfg-hours-grid`, `.tsk-edit-grid`, `.tsk-dates`…). Vigilante: `rejillaDeCamposDelKit.test.ts` falla si un campo del kit está dentro de `u-grid2-*`/`u-grid3-*` (con test sintético). Fila 73 de PENDIENTE.
- **Avisos con identidad estable** (`context/ToastContext.tsx`): `useToast()` devolvía un objeto nuevo en cada aviso;
  los efectos que lo tenían en sus dependencias se repetían. En el cuaderno, abrir una página borrada pedía la página
  en bucle (404 → aviso → otra vez) hasta el 429 y la pantalla quedaba bloqueada. Ahora el objeto es estable y el
  editor suelta la página si ya no existe. Vigilante: `src/__tests__/toastIdentidadEstable.test.tsx`.

## 12-12-2026 — PENDIENTE 72 (cierre): la mitad de JS antes de pintar

El chunk de entrada del frontend (`assets/index-*.js`, lo que se descarga y ejecuta antes de pintar) baja de
**647 375 a 310 796 B (−52 %; gzip 196 214 → 98 931 B)**. Análisis medido en
[docs/auditoria/72_CHUNK_INDEX.md](docs/auditoria/72_CHUNK_INDEX.md). A/B intercalado en Docker contra el build
anterior (10 pantallas × 3 rondas, mediana de 30 tomas por versión):

| Mediana | Antes | Después |
|---|---|---|
| Hasta ver el contenido · LCP | 927 · 908 ms | 923 · 938 ms |
| Peticiones al abrir: p50 · p95 | 99 · 196 ms | 114 · 214 ms |

Con la caché del navegador caliente y en local **no hay mejora medible** del tiempo hasta ver la pantalla (las
diferencias están dentro del ruido de esta máquina): el JS ya estaba en la caché compilada de V8. Lo que gana el cambio
es la **primera carga y los equipos lentos o con mala red**: la mitad de bytes que bajar, analizar y ejecutar antes de
pintar.

- **Dexie fuera del arranque** (propuesta A, −117 KiB). El ámbito de las copias sin conexión (persona y empresa) vive
  en `services/ambitoSinConexion.ts`, síncrono y sin Dexie: la copia de BI lo lee al formar cada clave y el almacén de
  auditorías lo sigue desde que se carga. `AuthContext` borra las copias al salir con `import()`
  (`borrarAlSalirDe(previo)`: se borra la copia de quien se fue aunque el ámbito ya se haya soltado) y
  `useOfflineSync` carga las auditorías sin conexión tras pintar.
- **Paneles de la barra perezosos** (propuesta B, −114 KiB): búsqueda, creación rápida, asistente, chat, voz, perfil,
  avisos y editor del menú se cargan al abrirse y se precargan en segundo plano cuando la pantalla ya tiene sus datos
  (el primer clic no espera a la red). La voz ya no se monta cerrada.
- **Fecha relativa con `Intl.RelativeTimeFormat`** (propuesta F, −54 KiB): fuera `date-fns` y sus 8 idiomas fijos
  (la dependencia se quita de `package.json`). Ahora sale en cualquier idioma del navegador. Cambia algo el texto:
  «hace alrededor de 2 horas» → «hace 2 horas», «hace 1 día» → «ayer»; una fecha no válida da «—» en vez de fallar.
- **`services/api/_core.ts` partido por dominio** (propuesta G): de 1 971 a 262 líneas (cliente, interceptores,
  renovación de sesión); los 136 `xxxApi` en 8 ficheros (`alertasYWs`, `gestionProyectos`, `finanzasContratos`,
  `personasTiempo`, `biIa`, `serviceDesk`, `activosClientes`, `plataformaIntegraciones`) reexportados nombre a nombre
  por `services/api/index.ts`. Los importadores no cambian.
- **No se hacen** C, H, D y E del informe (3-15 KiB cada una): poco ahorro para la reestructuración que piden (C exige
  partir el catálogo de Ajustes en dos tablas).
- Vigilante `src/lib/__tests__/arranqueLigero.test.ts`: `AuthContext`, `useOfflineSync`, `helpers` y `Layout` no
  pueden volver a importar de forma estática lo que se usa después. Tests nuevos del ámbito y de la fecha relativa.
- GRC: sin cambios de datos, permisos ni auditoría. El borrado de las copias locales al cerrar sesión (RGPD, H3/H4/M2
  del 05 y F4 de auditorías) se mantiene y tiene test propio.

## 12-12-2026 — PENDIENTE 72 (segunda parte): servidor descargado al abrir y memoria de la API

Medido con la pila Docker reconstruida. Comparación **A/B intercalada** (misma API, la web de antes y la nueva
alternándose en el contenedor, 10 pantallas × 3 rondas: la máquina tenía OneDrive sincronizando y una medida suelta no
era fiable), mediana de 30 tomas por versión (`scripts/medir_experiencia.py`; detalle en
[docs/propuestas/RENDIMIENTO.md](docs/propuestas/RENDIMIENTO.md) §72):

| | Antes | Después |
|---|---|---|
| Peticiones al abrir una pantalla: p50 · p95 · máx | 227 · 434 · 467 ms | 116 · 234 · 262 ms |
| Hasta ver el contenido · LCP | 1 080 · 1 098 ms | 1 050 · 1 054 ms |
| Memoria: API (4 workers) · worker de Celery | 3,0 GB · 938 MB | 2,69 GB · 810 MB |

- **Lo accesorio del marco espera a la pantalla** (`frontend/src/lib/marcoDiferido.ts`). Al abrir una pantalla salían
  22 peticiones a la vez y las suyas acababan detrás de contadores, avisos, cronómetro, aviso de actualización,
  ajustes de inactividad y dos tickets de WebSocket (6 conexiones del navegador y 4 workers). Ahora esas esperan a que
  las consultas de la pantalla terminen (o a `VITE_MARCO_DIFERIDO_TOPE_MS`, 2 500 ms) y después todo va como antes.
  La pantalla que comparte consulta con el marco (p. ej. el cronómetro en `/imputar`) la pide igual.
- **`/auth/me` sale al cargar** (`arrancarSesionTemprana()` en `main.tsx`), no desde el efecto de `AuthProvider` tras
  el diccionario y el montaje; el efecto usa esa misma promesa una vez, con el mismo manejo de errores.
- **API: librerías pesadas al usarlas** (`app/core/perezoso.py`). Comprobar si sklearn, prophet o statsmodels estaban
  instalados las importaba (con scipy, pandas y matplotlib) en cada worker al arrancar: 771 → 679 MB por worker.
  Vigilante estático `tests/test_librerias_pesadas_perezosas_2026_12_12.py`.
- **Medidor:** `--cascada` imprime la cascada de recursos con la marca del `<main>` con contenido.
- **Probado y descartado:** el diccionario como `JSON.parse` en el build. En frío ahorra (Node: 55 → 26 ms), pero con
  la caché del navegador, el caso normal, costaba 14-18 ms frente a 8 ms del objeto literal (V8 reutiliza el código
  compilado del literal y el JSON se vuelve a analizar en cada carga).
- **Revisado sin cambio:** el contador de lecturas del superadmin (un UPDATE por GET) es un registro de cumplimiento
  que debe contar aunque el proceso caiga; solo afecta al superadmin y ya está dentro de las cifras de arriba (las
  mediciones se hacen con él). El resto de la memoria por worker (~530 MB) es la propia aplicación (modelos, rutas,
  esquemas); compartirla exigiría `fork` con `--preload` (otra forma de arrancar uvicorn), no se cambia a ciegas.
- GRC: sin cambios de datos personales, retención, auditoría ni privilegios.

## 12-12-2026 — PENDIENTE 62 cerrado: suite completa sobre el código final

Tras los cambios del 72 (que tocan el filtro de empresa) se repitió todo sobre el código final:

| Tanda | Resultado |
|---|---|
| Backend en SQLite (`-n 6`) | 8 473 pasan, 2 fallan, 39 saltados (25 min); los 2, arreglados y confirmados |
| Frontend (vitest) | 1 487 / 1 487 (una primera pasada: 1 fallo por tiempo, arreglado) |
| PostgreSQL, lo afectado (aislamiento, RLS, ausencias, paridad con la 312, alertas, rutas) | 661 / 661 |
| PostgreSQL completo, emuladores, GitLab, ticket→PR, E2E con Entra ID | ver los bloques de los agentes 62-1, 62-2 y 62-3 de abajo |

- **Ausencias: rechazar una ampliación podía rechazar la ausencia entera** (test que fallaba 1 de cada 3 veces, también
  con el código anterior). Los eventos se ordenaban por `created_at` y, a igualdad, por un `uuid4` al azar; en
  PostgreSQL `now()` es la hora de inicio de la transacción (todos los eventos de una transacción la comparten) y en
  SQLite va al segundo. Si la aprobación y la ampliación compartían marca, `_ampliacion_pendiente` podía ver primero la
  aprobación y el rechazo dejaba la ausencia rechazada en vez de volver al fin anterior; la línea de tiempo de la ficha
  podía salir desordenada. **Migración 312** (`orden_de_los_eventos_de_ausencia`): `orden` 1, 2, 3… por ausencia,
  numerando los existentes con el orden de siempre; todo ordena por él. 8 de 8 seguidas en verde.
- `docs/REFERENCIA_DE_AJUSTES.md`: fila de `RUTAS_RESUELTAS_EN_CACHE` (913 campos).
- vitest: `testTimeout` común de 30 s (`vite.config.js`); los vigilantes que leen cientos de ficheros pasaban de 5 s
  con la tanda en paralelo sin fallar de verdad.

### Avisos al actualizar

- La **312** añade `eventos_de_ausencia.orden` y lo rellena (una pasada por la tabla); sin pérdida de datos. Deshacer
  quita la columna.

## 11-12-2026 — PENDIENTE 72 (primera parte): la experiencia lenta, medida y la mitad del coste fijo fuera

Medido en Docker local con la máquina sin pruebas ni agentes (`scripts/medir_experiencia.py`, nuevo: por pantalla,
tiempo hasta ver el contenido, LCP, peticiones con p50/p95, JS y bloqueo; mismo login que los E2E), 16 pantallas, 3
tomas cada una, mediana. Detalle y método en [docs/propuestas/RENDIMIENTO.md](docs/propuestas/RENDIMIENTO.md) §72.

| | Antes | Después |
|---|---|---|
| Hasta ver el contenido (mediana de pantallas) | 1 493 ms | 1 184 ms (−21 %) |
| LCP (mediana) | 1 572 ms | 1 208 ms (−23 %) |
| `/tasks` · `/projects` (las peores) | 2 677 · 2 544 ms | 1 177 · 1 102 ms |
| Peticiones al abrir: p50 · p95 | 364 · 734 ms | 239 · 467 ms |

- **Coste fijo de cada petición (CPU con el GIL tomado: por eso las ~20 peticiones de una pantalla se encolaban).**
  - El límite de peticiones (`slowapi`) y las métricas (`prometheus_fastapi_instrumentator`) recorrían, cada uno,
    todas las rutas de la API (~1 170) en cada petición: ~12 ms. Ahora se recuerda su resultado por método y ruta
    (`app/core/rutas_resueltas.py`, caché LRU acotada por `RUTAS_RESUELTAS_EN_CACHE`, 4 096); un test compara, ruta a
    ruta, que da lo mismo que cada biblioteca.
  - El filtro de empresa recalculaba en cada sentencia lo que se deduce del registro de modelos (`Base.registry.mappers`
    crea un conjunto con los ~1 000 modelos cada vez): 3,7 ms por SELECT. Ahora `tabla → modelo` y el índice tabla →
    modelos se calculan una vez y se olvidan al construirse un modelo nuevo (evento `after_mapper_constructed`); test de
    equivalencia sobre todas las tablas.
  - Medido con cProfile en el contenedor: una petición trivial pasa de 45 a 14 ms; `GET /alerts` de 125 a 61 ms.
- **`GET /alerts`:** cargaba el usuario (con sus empresas) y el proyecto de cada alerta uno a uno (3 consultas por
  alerta); ahora en lote: 29 → 17 consultas fijas.
- **Arranque del navegador:** el código de la pantalla empezaba a bajar después de comprobar la sesión. Las 116
  pantallas son ahora precargables (`utils/pantallaPerezosa.ts`) y `ProtectedRoute` pide la que va a pintar mientras
  espera `auth/me`.
- **Menú:** `puedeAbrir` compilaba una expresión regular por patrón y entrada del menú en cada render (~215 ms de CPU del
  enrutador al abrir `/tasks`); se recuerda la respuesta por ruta (`permisos/navegacion.ts`): ~114 ms.
- Al pasar los vigilantes: 3 avisos de ruff del 10-12 (import sin uso en `auth_payloads.py`, `zip` sin `strict` en
  `formularios/biblioteca.py`, ahora `strict=True`: una versión por plantilla).



## 11-12-2026 — PENDIENTE 62: emuladores de Docker y «del ticket al PR» real

Emuladores de `tests/docker` (24/24), GitLab CE, proxy con inspección TLS y anfitrión de agentes (9/9): ninguno
saltado por falta de emulador. Detalle por fichero en [tests/docker/README.md](tests/docker/README.md).

- **Volúmenes huérfanos del sandbox del agente:** cada ejecución «del ticket al PR» dejaba 2 volúmenes anónimos en el
  anfitrión Docker (la imagen del proxy de salida, `ubuntu/squid`, declara `VOLUME`, y la limpieza hacía `docker rm -f`
  sin `-v`). Ahora `rm -f -v` en la limpieza y en la purga de restos; medido: de 6 volúmenes tras la prueba a 0.
  Avisos al actualizar: los ya acumulados no se borran solos; en el anfitrión de agentes,
  `docker volume prune` (solo anónimos sin usar).
- **README de los emuladores:** desconectar GitLab de `contecflow-pruebas-internet` antes del `down -v` del proxy
  TLS; si no, la red queda colgada.

## 10-12-2026 — PENDIENTE 62: segunda pasada de la suite completa

## 11-12-2026 — PENDIENTE 62 (parte 3): entrada con Entra ID de extremo a extremo y tanda E2E

Keycloak con claims tipo Entra (`scripts/e2e_sso_entra/levantar.sh`): los 5 E2E de SSO en verde con `./setup.sh dev`
(31,4 s) y con la pila Docker del setup (25,1 s, 25,3 s y 25,4 s). **Toda la tanda E2E contra la pila Docker: 63 pasan,
0 fallan, 0 saltados** (674 s; en Windows sin emulador eran 58 y 5 saltados). Fallos encontrados, todos en las
pruebas y el emulador, no en la app, y arreglados:

- **SSO en la tanda completa:** `test_e2e_sso_entra_id.py` abría su propio `sync_playwright()`; con el de
  pytest-playwright ya abierto en la sesión fallaba el montaje de los 4 tests de navegador («Sync API inside the
  asyncio loop»). Solo pasaba lanzado aislado. Usa ahora el `browser` de la sesión; `E2E_CHROMIUM` lo aplica el
  conftest (`browser_type_launch_args`) a todos los tests.
- **Service worker colgado sin límite:** `test_e2e_service_worker.py` esperaba `navigator.serviceWorker.ready` sin
  tope. `main.tsx` solo registra el SW en una compilación de producción, así que contra Vite en modo dev la prueba
  se quedaba parada (medido: más de 20 min, cortada a mano). Ahora espera como mucho 30 s y falla diciendo la causa
  (32 s); se pasa contra la web construida (`./setup.sh demo`).
- **`sub` del emulador inestable:** Keycloak daba a cada usuario un id nuevo al recrearse; ese id es el `sub` del
  token y la app lo guarda al vincular la cuenta, así que tras recrear el emulador la entrada era 403
  `sso_identidad_distinta` (la app rechaza bien; en Entra el `sub` es estable). El realm lleva ahora `id` fijo por
  usuario; medido: 5/5 antes y después de recrearlo.
- **La API en Docker no llegaba al emulador:** en su contenedor `localhost:8443` es ella misma. `levantar.sh docker`
  lanza un reenvío (`scripts/e2e_sso_entra/relevo.py`) en el espacio de red de `contecflow-api` hacia el puerto que
  el emulador publica en el anfitrión y comprueba el discovery desde la API; `parar` lo quita. La confianza en el
  certificado va por las CAs del equipo (`SSL_CERT_FILE=…/.trabajo/ca.pem` al exportarlas; construir sin caché).
  Procedimiento en `docs/integraciones/SSO_ENTRA_ID.md`.

Backend: 8 443 pasan y 16 fallan, todos reales y arreglados (los mismos 16 repetidos solos fallaban igual). Frontend: 1 477 pasan y 5 fallan, arreglados.

- **`scripts/test_postgres.py` en un clon limpio (11-12, agente 62-1):** sin `.env` la configuración cierra por
  defecto en `production` y `alembic upgrade head` no arrancaba (orígenes localhost, `SUPERADMIN_*` y
  `DEFAULT_USER_PASSWORD` obligatorios): salía con 3 antes de correr un test. Solo funcionaba donde `setup` ya había
  dejado un `.env`. El script pone ahora, si faltan, `ENVIRONMENT=development` y esos tres valores (clave aleatoria),
  lo mismo que `tests/conftest.py`. Medido: migra en 47 s y `test_rls_postgres.py` 5/5.
- **Guardia de salidas con un proxy local (11-12, agente 62-1):** `comprobar_conexion` eximía de la comprobación de
  IP conectada a cualquier conexión cuyo host fuera el de un proxy del entorno, en cualquier puerto, y
  `_hosts_de_proxy` metía como «proxies» las listas `NO_PROXY` (`'localhost,127.0.0.1,'`) y variables `*_proxy` que no
  lo son. Con el proxy en `127.0.0.1` (este entorno; también cntlm/px en un puesto), toda conexión a loopback pasaba:
  `test_la_ip_conectada_se_comprueba_aunque_la_url_haya_pasado` fallaba siempre aquí (ReadTimeout en vez de
  `ConexionBloqueada`). Ahora la exención es por destino exacto, host **y** puerto (`_destinos_de_proxy`), en los
  cuatro caminos (`cliente_httpx`, su versión asíncrona, `abrir`/`peticion` y `conexion_fijada`). Test nuevo
  `test_el_proxy_local_solo_exime_su_propio_puerto`; la salida real por el proxy sigue dando 200. Sin avisos al
  actualizar: quien llame a `comprobar_conexion` sin puerto ya no tiene exención de proxy (más estricto).
- **Suite completa en PostgreSQL (11-12, agente 62-1)**, `scripts/test_postgres.py tests/ -n 4 --dist loadfile`:
  1.ª pasada 8 459 pasan, 2 fallan, 4 errores, 36 saltados (950 s); 2.ª 8 466 pasan, 1 falla, 35 saltados (950 s);
  tras los arreglos, afectados y vigilantes en PostgreSQL 1 248 pasan. Del entorno, no del código: ruff sin instalar
  (`requirements-release.lock`, lo instala `setup`) y `alpine` con 429 de Docker Hub (bajado del espejo público).
- **ruff en `app/` (11-12, agente 62-1):** `test_ruff_sin_avisos_en_app` fallaba por un `TextoCodigo` importado sin
  usar (arreglo de SSO) y dos `zip` sin `strict` (siembra en lote de `formularios/biblioteca.py`); las dos listas
  salen 1:1 de `pendientes`, así que `strict=True`, que además lo vigila.
- **SSO (14 tests):** el tope del PENDIENTE 68 dejó `SSOCallbackIn.state` en 100 caracteres (`TextoCodigo`) y el `state` de
  OIDC es un token firmado: toda entrada por SSO daba 422. Ahora `TextoToken`. Ningún otro token tenía un tope corto.
- **Ciclo de imports (PENDIENTE 64):** `textos_de_salida` tomaba `IDIOMA_DE_RESPALDO` de `formato_regional`, que lee
  ajustes, y los ajustes cargan `textos_de_salida`. La constante vive ahora en `traduccion/idiomas.py` (sin dependencias);
  `formato_regional` la reexporta.
- **Catálogo BPM:** `lineales.test.ts` esperaba 86 procesos lineales; el PENDIENTE 63 añadió `sso_federated_access` sin
  recontar. Ahora 87, con su motivo.
- **Vigilantes de diseño lentos:** `guiaLoQueQuedaACero` y `kitTarjetasSinRelleno` recorren todo `src/` y no cabían en
  los 5 s por defecto; llevan 60 s, como los demás vigilantes que leen ficheros.
- **vitest en Windows:** lanzado desde Git Bash, los 157 ficheros fallaban al cargar («reading 'config'») sin ejecutar un
  test; desde PowerShell pasan. No es un fallo del código: anotado en el README.
- **ruff:** el vigilante usa el ruff del proyecto (`sys.executable -m ruff`), no el primero del PATH.
- **PostgreSQL desde cero no migraba** (medido con `./setup.sh test-postgres`; roto desde finales de noviembre): la 080
  decidía a qué tablas añadir `organization_id` con los modelos de hoy, y 37 tablas retiradas después se quedaban sin
  la columna (la 170 fallaba con `uq_alm_renewal_alert_once`); la lista de la 080 es ahora la medida contra los
  modelos del commit que la creó. La 089 y la 189 creaban tablas con el modelo de hoy, que ya tiene claves ajenas a
  tablas posteriores (`supplier_risk_assessments.auditoria_id` → `aud_auditorias`): ahora usan
  `app/db/crear_desde_modelo.py`, que aplaza esas columnas (las añade la migración que trae su destino).
- **Migración 311** (`paridad_del_esquema_en_postgresql`): cierra las 31 diferencias reales que la paridad medía en
  PostgreSQL (10 claves con otro `ondelete`, 8 claves ajenas que faltaban, un defecto y un índice único que el
  modelo declara como restricción). Solo PostgreSQL.
- **`scripts/test_postgres.py`:** lee la salida de alembic en UTF-8; en Windows se leía en cp1252, el error real
  se perdía y solo salía «'NoneType' object is not subscriptable».
- **Docker en Windows:** lanzado desde Git Bash, compose pasaba el contexto como `c:\...` y el Dockerfile como
  `C:\...`; `bake` lo tomaba por un fichero de fuera y pedía permisos. El setup ya trabaja con la ruta real
  (`resolve()`): no se concede ningún permiso.
- **Imagen sin dependencias:** en `deploy/Dockerfile.backend`, `pip install ...; rm -f /tmp/ca.pem` devolvía el código
  del `rm`: con un corte de red, pip fallaba y salía igualmente una imagen de 2,4 GB SIN paquetes (la migración caía
  con «cannot import name 'command' from 'alembic'»). Los tres pasos con secreto llevan ahora `set -e` (también el
  del paquete de CAs, que con `certifi` roto dejaba un `ca.pem` vacío y rompía el TLS en ejecución).
- **Idioma pisado por una elección vieja** (visto con los E2E): la marca «elegido a mano sin llegar al servidor»
  (`contecflow_lang_elegido`) solo se borraba al volver a cargar las preferencias; con la pestaña cerrada antes, la
  siguiente pestaña sobrescribía el idioma del servidor con ese valor viejo (la persona veía otro idioma del que
  tenía guardado, también tras cambiarlo en otro equipo). Se borra en cuanto el servidor confirma el guardado
  (`useUserPreferences`); test `idiomaElegidoSinMarcaColgada.test.tsx`.
- **E2E en Windows:** el conftest leía los diccionarios con `import('C:\\...')`, que Node no acepta (32 de 35
  fallos): URL `file:///` y salida en UTF-8. El test de accesibilidad espera al `<main>` (hasta 10 s) en vez de
  1,2 s fijos; el tiempo de pintado va al PENDIENTE 72 (`/tasks`: 1,34 s hasta el `<main>`).
- **Tope de consultas por ruta (`test_tope_de_consultas_por_ruta.py`):** no era el idioma ni los ajustes: eran
  siembras de primera visita escritas fila a fila. `GET /grc/permissions` 145 → 13 (las casillas globales sin ruta se
  borraban con un DELETE cada una, 133; ahora uno por ids en `grc_service.ensure_matrix_covers_all_modules`);
  `GET /certificaciones/catalogo/controles` 448 → 36 (un `flush` por control: los controles y sus correspondencias van
  en lote); `GET /auditorias/catalogo` 200 → 28 (tipos con un SAVEPOINT por fila y biblioteca de formularios con un
  `flush` por plantilla, versión y sección y dos consultas por versión al publicar: ahora por capas en lote y
  `esquema.publicar_varias`/`contenidos`, la misma huella). `GET /grc/compliance-report` (137, sin bucle: ~60 controles
  de ~20 módulos) y `GET /governance/compliance/controls/status`
  (138, la misma medida) quedan en `TOPES_PROPIOS` con 150 y su medida.
- **Conectores de nube con su SDK real:** en el venv local faltaban `azure-identity`, `azure-mgmt-compute`,
  `google-cloud-compute` y `kubernetes` (están en `requirements.lock`; el venv no se había sincronizado) y sus tests se
  saltaban sin avisar. Con ellos, 4 fallaban: el doble HTTPS de Azure creaba su contexto TLS con `ssl.SSLContext`, que
  en Windows `pip-system-certs` (lo instala `setup.bat`) cambia por el de truststore, que pide certificado al cliente
  también en el lado servidor; el doble usa ahora la clase original. El de GCP suponía un orden entre zonas que la API
  no garantiza (`items` es un mapa): compara ordenado. 11/11.

### Avisos al actualizar

- La **311** pone a NULL, antes de crear sus claves ajenas, las referencias de `clients` (departamento, área, centro
  de coste, empresa del grupo, responsable, tabla de tarifas), `client_nps.respondent_user_id` y
  `uat_sessions.internal_signed_by` que apuntan a filas que ya no existen. Deshacer no las recupera.
- `ai_meeting_user_prefs.bot_for_my_calendar` pasa a valer `true` por defecto en la base (ya lo hacía la aplicación);
  las filas existentes no cambian.

## 10-12-2026 — PENDIENTE 69: dinero en decimal, nunca en coma flotante

Auditoría 55 [A3] §4. Detalle, lista medida y criterio en
[docs/seguridad/entrada_y_salida.md](docs/seguridad/entrada_y_salida.md) §15.

- **Columnas:** las 14 de dinero que seguían en `Float` (de 254 `Float`; las otras 240 son horas, porcentajes,
  puntuaciones, probabilidades, cantidades o segundos) pasan a `Money` (NUMERIC(18, 2), la convención de las 108 que
  ya eran `Numeric`): valor ganado (`evm_snapshots.bac/pv/ev/ac`), techo de presupuesto y salario de vacante,
  mínimo comprometido, tope de gastos, créditos, bonus, ajustes y diferencia de subcontrata, diferencia de la
  conciliación de facturas ALM y ahorro estimado de licencias.
- **Esquemas:** los 88 campos de dinero (de 243 `float`) pasan a `Dinero`/`Tarifa` (`app/schemas/_dinero.py`, con
  la precisión de `Money`/`Rate`): se leen como decimal exacto, se redondean a la escala de su columna, y NaN,
  infinito o un importe que no cabe dan **422** en vez de guardarse o dar un 500.
- Vigilante `tests/test_dinero_sin_float.py` (columna `Float` o campo `float` con nombre de dinero; excepciones con
  motivo).

### Avisos al actualizar

- **Migración `310_dinero_en_decimal`** (`alembic upgrade head`; la hace `setup`): reescribe 7 tablas pequeñas en
  PostgreSQL (`ALTER COLUMN ... TYPE NUMERIC(18, 2)`, bloqueo exclusivo breve) y redondea esos valores a céntimos.
  `downgrade` las devuelve a `DOUBLE PRECISION` (el redondeo no se deshace).
- **La API sigue devolviendo los importes como número JSON**, no como texto: ningún cliente cambia. Sí cambian dos
  cosas que eran errores: un importe con más decimales que su columna se redondea (mitad hacia arriba; antes lo
  redondeaba PostgreSQL en silencio y SQLite no), y `NaN`/`Infinity` o un importe de más de 16 cifras enteras dan 422.
  Las tarifas por hora, precios unitarios, IVA y tipos de cambio admiten 6 decimales, como su columna.

## 10-12-2026 — PENDIENTE 70: importes con su moneda y deuda menor a cero

Deuda que dejó la auditoría 55 (A4 §4.3, A3 §1, A1 §3). Todo medido antes y después; detalle en la fila 70 de
[docs/auditoria/PENDIENTE.md](docs/auditoria/PENDIENTE.md).

- **Cada importe con SU moneda.** `fmtCurrency(n, moneda)` exige ahora la moneda (antes era opcional y sin ella la
  cifra salía sin símbolo: **69 llamadas** de 107 en pipeline, cambios, ALM, rentabilidad, proyectos, partes de horas,
  informes y clientes). La moneda es la del registro y, si el dato no la trae, la de la empresa resuelta de forma
  explícita en la pantalla (`fila.currency || useFormatoMoneda().moneda`). **Después: 0** sin moneda (105 llamadas).
  También se corrigieron las que pasaban la moneda del registro sin respaldo (podía llegar `null`) en activos,
  conciliación, costes, uso de licencias y recursos técnicos.
  - Las **sumas de varias filas** (valor de compra y contable de activos, cuota anual de contratos y licencias) ya no
    mezclan monedas: `fmtSumaPorMoneda` (kit, `utils/helpers.ts`) da una cifra por moneda («1.200 € · 300 US$»).
  - El servidor manda la moneda donde faltaba: **licencias** (`currency`: la de su contrato, como ya la convertía
    `coste_anual_vigente`; sin contrato, `null` = la de la empresa), **renovaciones**, y **licencias y contratos de la
    ficha de cliente**. Ingresos (ASC 606): el valor del contrato, las entradas del diario y las obligaciones van con
    la moneda del contrato, no con la de la empresa.
  - Vigilantes: el tipo (`tsc`) y `frontend/src/__tests__/importesConMoneda.test.ts`, que recorre `src/` y falla con
    una llamada sin moneda, con una fija (`'EUR'`), vacía o con la del registro sin respaldo. El test que fijaba «sin
    moneda no hay símbolo» (`formatearMonedaDecimales.test.ts`) pasa a exigir el símbolo.
- **ruff en `app`: 47 → 0** (la auditoría midió 78/81 el 09-12; quitados al final el F401 de `endpoints/reuniones.py` y el
  F811 de `schemas/proveedores.py`, y 34 B905 `zip()` sin `strict=` → `strict=False`, mismo comportamiento; el vigilante usa
  el ruff del proyecto, `sys.executable -m ruff`, no el primero del PATH): asserts de coherencia de
  catálogo que desaparecían con `python -O` → `RuntimeError`; asserts de tipo del compilador de métricas → el error
  del compilador; lambdas asignadas → funciones; variables de bucle sin uso; cierre que leía la variable del bucle
  (resumen de avisos); `ContextVar` con `{}` mutable por defecto; `git` por ruta completa; **XML de documentos subidos
  con `defusedxml`** (antes `xml.etree` de la biblioteca estándar, vulnerable a entidades) y sin respaldo inseguro en
  el análisis de terceros de CMDB; **descarga de actualizaciones solo por `http(s)`** (esquema comprobado antes de
  abrir la URL); imports sin uso. `S608` (SQL con identificadores) en los 5 módulos que generan DDL/SQL de
  mantenimiento con nombres de constantes o del catálogo validado va en `ruff.toml` con su motivo; 5 `noqa` sueltos con
  el suyo en la línea. Vigilante `tests/test_deuda_menor_p70.py::test_ruff_sin_avisos_en_app`.
- **TODO/FIXME/XXX**: el recuento de la auditoría (`grep "TODO\|FIXME\|XXX"`: 106) eran todos falsos positivos
  (`METODOS…`, `TODOS`, el «TODO» castellano en mayúsculas y el prefijo `"TODO"` de valores de ejemplo de
  `config.py`). Marcas reales en comentarios: **0**; 11 «TODO» castellanos de comentarios pasan a minúscula. Vigilante
  `tests/test_deuda_menor_p70.py` (busca la marca tras `#`, `//` o `/*`).
- **Exports del frontend sin uso**: 5 sin ningún uso y 19 que solo usaban tests → fuera `QueryKeysFactory`,
  `loadAutoLanguage`, `TipoDeColumnaBi`, `textoDelContador` (alias), `peorLimite`, `reglasQueEncajan`, `loadColor`,
  `SOLO_MES`, `ORIGENES_REUNION` y 6 constantes de `timings.ts` (con sus tests, que probaban código muerto);
  `IDIOMA_FUENTE` pasa a ser el último respaldo del traductor del portal (antes `'es'` escrito a mano). Quedan 8, con
  motivo escrito: 2 de paridad con el backend (`COMBINADORES`, `PUNTUABLES`), 2 listas que los tests vigilan en los 8
  idiomas (errores del conocimiento del portal, fuentes del índice) y 4 `_reiniciar…` de estado de módulo para tests.
- **`unread-count` y `/alerts` una sola vez al cargar** (antes dos): la foto que el WebSocket de avisos manda nada más
  conectar ya no invalida lo recién pedido; solo refresca lo caducado y no cancela una petición en vuelo. Un cambio de
  verdad sí vuelve a pedirlos. Test en `CampanaDeAvisos.test.tsx` (y `useAvisosEnVivo.test.tsx` marca el primer
  mensaje de cada conexión).

GRC: sin datos personales, retención, bloqueo legal ni privilegios nuevos; sin escrituras nuevas (lo del servidor es
lectura: la moneda que ya estaba en la fila). Seguridad: XML con `defusedxml` y esquema de URL comprobado. Sin
migración.

## 10-12-2026 — PENDIENTE 68: todos los textos de entrada con tope de longitud

Auditoría 55 [A3] §4. De los 2.702 campos de texto de los cuerpos de petición (817 esquemas), **1.755 no tenían
`max_length`**: un texto más largo que su columna `String(n)` llegaba a PostgreSQL y la API respondía **500** («value
too long») sin decir qué campo. Ahora todos tienen tope y responden **422** con el código `validacion`
(`longitud_maxima`, campo y máximo), como cualquier otro error de entrada. Detalle en
[docs/seguridad/entrada_y_salida.md](docs/seguridad/entrada_y_salida.md) §14.

- **El tope sale de la columna** en los 861 campos que van a una `String(n)`: `largo_de_columna("tabla.columna")`
  (`app/core/topes_de_texto.py`); si la columna cambia, el tope cambia con ella.
- **Textos sin columna con longitud**: prosa (`Text`) con el ajuste nuevo `MAX_TEXT_FIELD_CHARS` (100.000 por
  defecto); contenidos enteros (XML, HTML, CSV, base64) acotados por `MAX_REQUEST_BODY_MB`.
- **Campos que no van a columna** (ids, códigos, nombres, correos, URL, búsquedas, secretos, tokens, elementos de
  listas): tipos con nombre (`TextoId`, `TextoCodigo`, `TextoNombre`…), cada tope en una sola constante.
- **9 topes que ya existían superaban su columna** (presupuestos, accesos de auditores externos, nombre de llave
  WebAuthn, área de una petición de mejora del portal, URL del avatar): ajustados a la columna.
- **Vigilante** `tests/test_esquemas_con_max_length.py`: ningún campo nuevo sin tope ni con un tope mayor que su
  columna; y tres pruebas de 422 en lugar de 500.

### Avisos al actualizar

- **Integraciones y clientes de la API** que mandaban textos más largos que la columna de destino: antes, en
  PostgreSQL, ya fallaban con 500; ahora reciben **422** con el campo y el máximo (`params.errores[].max`). Los que
  mandaban textos libres de más de 100.000 caracteres a campos `Text` (descripciones, notas, comentarios), que antes se
  guardaban, ahora reciben 422: sube `MAX_TEXT_FIELD_CHARS` si hace falta (se lee al arrancar).
- **Topes que bajan** a la longitud real de la columna: `UserUpdate.avatar_url` 1.000 → 500, nombre de llave WebAuthn
  120 → 100, `affected_area` de peticiones de mejora 120 → 100, idioma del acceso de auditor externo 10 → 5, tipos y
  estados de compromisos, traspasos y explicaciones de presupuesto 40/20 → 30/12. Por encima, antes era un 500.
- Ajuste nuevo en `.env.example` y docs/REFERENCIA_DE_AJUSTES.md: `MAX_TEXT_FIELD_CHARS`. Sin migración.

## 10-12-2026 — PENDIENTE 71: informe de cumplimiento con punto de control de la cadena

Decisión del usuario (docs/DECISIONES.md §11). El informe de cumplimiento (`/grc/compliance-report`,
`/governance/compliance/controls/status` y Certificaciones) verificaba la cadena HMAC `audit_logs` ENTERA en cada
apertura (coste lineal, ~35 µs por fila).

- **Verificación completa programada:** tarea nueva del beat `auditoria-verificar-cadena`
  (`auditoria_verificar_cadena`, empresa a empresa), a diario a `AUDIT_CHAIN_CHECKPOINT_HOUR`:`AUDIT_CHAIN_CHECKPOINT_MINUTE`
  (por defecto 03:05, `DEFAULT_TIMEZONE`). Verifica la cadena entera y, sin roturas, guarda el **punto de control**
  (`audit_chain_checkpoints`, migración 309: última `seq`, su huella, fecha, resultado de la última verificación y firma
  HMAC con el llavero). Con roturas, o si la cadena es más corta que el punto guardado (truncamiento), el punto **no
  avanza** y se avisa a los administradores (alerta de seguridad, es/en/zh). Deja `VERIFY audit_chain` en la cadena.
- **El informe** verifica solo el tramo nuevo desde el punto, enlazándolo con la huella guardada y comprobando que la
  fila del punto sigue ahí; la evidencia dice «cadena verificada hasta la fila X (fecha) por la verificación completa
  programada, y tramo nuevo (N filas) verificado ahora» (es/en/zh). En «atención» si la última verificación completa
  encontró roturas. Sin punto de control, con su firma inválida o con la última verificación completa de hace más de
  `AUDIT_CHAIN_CHECKPOINT_MAX_AGE_HOURS` (48 h), verifica entera como antes.
- **Medido:** SQLite, 60.067 filas en la cadena de una empresa y 500 nuevas tras el punto, en esta máquina compartida con otros agentes (dos pasadas, mínimo de 3 y 2 repeticiones): verificación de la cadena del informe **5,0 s → 0,063 s** y **13,8 s → 0,141 s**; informe completo (`generar`) **9,2 s → 1,45 s** y **18,2 s → 3,6 s**. La verificación completa programada (beat) tarda lo que antes el informe (12,4-14,1 s), una vez por noche y fuera de la petición.
- Campos nuevos en `measured` del control `audit_chain`: `rows_verified_now`, `mode` (`incremental`/`full`),
  `checkpoint` y `evidence`; `rows_checked` sigue siendo las filas cubiertas por la verificación.
- **Pantalla del informe (GRC, «Informe de cumplimiento»):** la columna «Medido» ya no pinta el nombre técnico del campo ni JSON en bruto (`rows_checked`, `checkpoint`…). Formateador nuevo `frontend/src/lib/medidasDelInforme.ts`: cada medida con su rótulo traducido (`grc.medido_<clave>`, 253 claves nuevas en es/en/zh), Sí/No, fechas con el formato regional, porcentajes, cantidades e importes con el formateador de números y de moneda, listas unidas, objetos anidados (cabeza de la cadena, punto de control, cuentas con privilegios) como sub-lista, `mode` con su texto y `evidence` tal cual. Claves de las 65 medidas de los controles: 212 distintas (más los códigos y días que se traducen como valor). Vigilantes: `tests/test_medidas_del_informe_con_rotulo.py` (las claves que produce el servidor, por AST de los controles y por `generar`, tienen rótulo en los tres idiomas) y `frontend/src/lib/medidasDelInforme.test.ts`.

### Avisos al actualizar

- Migración **309** (aditiva). Hasta la primera verificación programada el informe sigue verificando la cadena entera.
  Si el beat no corre (`ENABLE_CELERY_BEAT`/planificador integrado), el informe vuelve a verificar entera pasadas 48 h.

## 10-12-2026 — La API ya no se queda parada: bucle de eventos bloqueado

PENDIENTE 67. En el Docker local uvicorn mató dos workers de la API (04:18:01 y 04:20:15 UTC, «Child process [N]
died») y nginx dio 502 a la petición en curso (`/portal/conversations/team/{id}/messages`) y cortó sus WebSocket.

- **Qué lo mata (medido con uvicorn 0.54 en el contenedor):** el padre manda un latido a cada worker y lo mata si no
  contesta en 5 s; lo contesta un **hilo** del worker. Un bucle bloqueado por E/S (consulta síncrona, `time.sleep` de
  8 s) suelta el GIL y **no** lo mata (200 a los 8 s); retener el GIL 5 s **sí** (`Child process died`, igual que el
  incidente). Lo que más retiene el GIL en esta aplicación: la recolección completa del GC sobre los ~4,5 millones de
  objetos que deja el arranque, **1,48-1,96 s en reposo** (huecos de GIL de 1,82 s medidos importando la app). En el
  incidente: sin OOM (`node_vmstat_oom_kill` 0, 9 GB libres), PostgreSQL vio cerrarse la conexión del worker en el
  mismo instante del `kill` (no fue un fallo previo del proceso) y el raspado de Prometheus de las 04:17:56 tardó 5,7 s
  y falló (worker sin responder ~5 s sin ninguna petición HTTP en curso). Además, a las 05:30:18 un worker murió a los
  5 s de lanzarse, mientras importaba la app (60-100 s aquí).
- **Arreglos:** `gc.freeze()` al acabar el arranque de cada worker (recolección completa **1,48 s → 0,000 s**; con
  600.000 objetos nuevos, 0,055 s); `--timeout-worker-healthcheck` de 5 a **30 s** en el compose
  (`API_TIMEOUT_LATIDO_WORKER`); el planificador de mensajes programados de colaboración hacía 6 consultas/`commit` **en
  el bucle** cada 30 s en cada worker (con la base bloqueada por la migración, el bucle entero esperaba): ahora la base
  va al pool de hilos y solo la publicación en el bus queda en el bucle (reproducido: bucle parado 0,57 s con una
  consulta de 0,6 s → < 0,3 s). Las 24 rutas `async def` con base síncrona que la auditoría 55 dejó «aceptadas» están
  revisadas: todas usan ya la sesión en el pool de hilos.
- **Detector permanente** (`app/core/vigia_del_bucle.py`): latido del bucle con aviso `bucle de eventos bloqueado X s
  … lo bloquea:` y la pila del hilo del bucle tomada mientras sigue parado; volcado de `faulthandler` a stderr de todos
  los hilos si sigue parado 3 s (funciona con el GIL retenido, antes de que uvicorn mate al worker); aviso de pausas
  del GC > 0,5 s. Y el `[pid]` en cada línea de log para cruzarla con `Child process [pid] died`.
- **Ajustes nuevos** (`.env.example`, docs/REFERENCIA_DE_AJUSTES.md, docs/DESPLIEGUE.md §K): `VIGIA_BUCLE_ACTIVO`,
  `VIGIA_BUCLE_UMBRAL_S`, `VIGIA_BUCLE_INTERVALO_S`, `VIGIA_BUCLE_VOLCADO_S`, `VIGIA_GC_UMBRAL_S`,
  `GC_CONGELAR_TRAS_ARRANQUE`, y en el compose `API_TIMEOUT_LATIDO_WORKER`.
- **Vigilantes** (`tests/test_bucle_de_eventos_p67.py`): ninguna `async def` de `app/` llama a la sesión síncrona ni le
  pasa la sesión a código síncrono sin `run_db`, y las rutas `async def` con `get_db` solo la usan en el pool de hilos.

### Avisos al actualizar

- El plazo del latido (30 s) aplica al **recrear** el servicio `api` (`docker compose --profile app up -d api`).
- Las líneas de log de la API llevan ahora `[pid]` tras el nivel: `HH:MM:SS [INFO] [123] contecflow: …`. Si algún
  filtro externo parseaba el formato anterior, hay que ajustarlo.

## 10-12-2026 — Asistente del portal: consultas deterministas y menos búsquedas de proveedor de IA

PENDIENTE 62. El vigilante `tests/test_rendimiento_punto_41.py::…[portal_asistente]` daba 39 consultas (techo 38) en
la suite completa y 38 aislado.

- **La consulta 39, medida** (volcado de SQL de las dos pasadas): `SELECT conocimiento_fragmentos.id, .embedding,
  .modelo_vector …`, la búsqueda por vector del índice común (`conocimiento/buscar.py::_por_vector`) que hace la base
  de conocimiento del asistente. Solo aparece si el proceso tiene cargado el modelo local de texto para imágenes
  (`vectores._modelo_de_imagen`, caché por proceso `_MODELOS_DE_IMAGEN`; `CONOCIMIENTO_IMAGEN_VECTORES` viene activo):
  con él la consulta lleva vector y se busca también por similitud. Con el modelo real cargado: 33 consultas; sin él:
  32 (con el código nuevo). Dependía del orden porque el modelo se carga una vez por proceso y queda.
- **Deterministas:** el test quita el modelo de imágenes él mismo (además de `tests/conftest.py`) y la fixture `db`
  vacía también la caché de credenciales de integración (60 s), que pasaba de un test al siguiente del mismo proceso
  (una clave de IA guardada por un test podía convertir «sin proveedor» en «proveedor de credencial» en el siguiente).
  Se sigue midiendo en caliente (la primera petición calienta las cachés de ajustes, como en uso real).
- **Menos consultas reales (`app/services/ai_provider_service`):** sin proveedor, cada llamada a la IA consultaba
  `ai_providers` 6 veces (por defecto y por estado, de la empresa y global, y otra vez las dos para el respaldo) y
  `app_settings` 2 (ruta por función de la empresa y global). Ahora `proveedores_disponibles` trae los de la empresa y
  los globales en **una** consulta, una vez por llamada (`call_ai`), y se reutiliza para el proveedor por defecto y para
  el respaldo; `rutas_por_modulo` lee empresa y global en una. Mismo orden de elección que antes (por defecto; si no,
  activos primero, más antiguo, id; respaldo por `priority`), sin imponer proveedor; el superadministrador sin empresa
  sigue como estaba. Asistente del portal: **38 → 32** consultas (techo del vigilante bajado a 32).
- De paso: `MEDIR41_VOLCADO` escribía el volcado sin `encoding="utf-8"` y en Windows tiraba dos casos
  (`portal_catalogo`, `ia_oracle`) con `UnicodeEncodeError`; solo afectaba al volcado opcional, no a las cifras.

## 10-12-2026 — Configuración: menú que no llevaba a ningún sitio y Mi cuaderno colgado

PENDIENTE 66. Medido en el Docker local (registros de `contecflow-api`, `contecflow-web` y `pg_stat_activity`).

- **Causa medida:** las 77 entradas del menú de Configuración apuntan a pantallas que existen (comprobado una a una).
  Lo que se colgaba era la base: desde las 04:28:39 UTC una `alembic upgrade head` lanzada desde el equipo esperaba el
  bloqueo de `collaboration_workspaces`, que tenían cogido dos conexiones de la propia API «idle in transaction» (el
  WebSocket del chat desde las 04:20 y el de notificaciones). Detrás de la migración se encolaron todas las consultas a
  `app_settings` y demás: `GET /notebook/config`, `/overtime/config`, `/settings/runtime/locale`… acabaron en 504
  y la base llegó a «too many clients». Es la misma fuga que PENDIENTE 62 anotó el 06-12 (migración 268 esperando).
- **Arreglo (backend):** los WebSocket de larga vida (notificaciones, portal, chat, cuaderno, documentos y paneles BI
  en colaboración) sueltan la transacción tras el saludo y tras cada sondeo o mensaje (`soltar_transaccion` y
  `run_db_y_soltar` en `app/core/async_db.py`; commit sin caducar lo cargado). Ya no queda ninguna sesión «idle in
  transaction» entre sondeos, así que una migración en caliente no bloquea la aplicación.
- **Arreglo (frontend):** 12 secciones de Configuración (Mi cuaderno, Puesta en marcha, Agente autónomo,
  Autorresolución, Agente de voz, PIR, CMDB de software, Reuniones, MCP, Del ticket al PR, Seguridad de cuentas y
  Certificaciones) se quedaban «cargando» para siempre si la carga fallaba; ahora enseñan el error con «Reintentar»
  (`EstadoDeError` del kit).
- **Vigilantes:** `frontend/src/__tests__/menuDeConfiguracion.test.ts` recorre TODAS las entradas del menú (ruta en el
  router, fichero y export, enlaces a herramientas, rutas e ids antiguos, enlaces `/settings/<id>` del resto de
  pantallas) y que ninguna se quede cargando sin fin; `tests/test_ws_sin_transaccion_abierta.py` comprueba que los
  WebSocket sueltan la transacción.
- **502 de `/portal/conversations/team/{id}/messages`:** no es del endpoint. A las 04:20:15 uvicorn mató el proceso
  que lo atendía porque no respondió a su latido en 5 s (`Child process [11] died`; antes, a las 04:18:01, el [10]);
  nginx devolvió 502 a la petición que estaba en curso. Ver PENDIENTE 66 para lo que queda por medir.
- **Avisos al actualizar:** ninguno. No hay migración ni cambio de ajustes.

## 10-12-2026 — PENDIENTE 64: un solo orden para elegir el idioma

Decisión del usuario (docs/DECISIONES.md §9): «si por localización está en España pero el navegador está en inglés,
pues en inglés; pero siempre damos la posibilidad de que el operador ponga el idioma que quiera».

- **Una sola cadena, igual en el servidor, la aplicación y el portal:** (1) el idioma que la persona eligió a mano
  (siempre manda; se cambia en Perfil › Idioma o en el selector y se guarda en su perfil) → (2) el de su navegador, si
  es de los que se ofrecen → (3) el de la empresa (Configuración › General, grupo `locale`) → (4) `DEFAULT_LANGUAGE`
  de la instalación. Antes la empresa iba delante del navegador y el servidor caía al castellano.
- **Backend:** `formato_regional.resolver_idioma` / `idioma_en_curso` / `idioma_de_quien_pide`; una sola constante
  `IDIOMA_DE_RESPALDO` que sale de `DEFAULT_LANGUAGE`. 50 parámetros `idioma="es"` (analítica, demanda, PIR,
  certificaciones, cuaderno, auditorías) pasan a seguir la cadena. `Accept-Language` se lee por preferencia (`q`):
  vale el primer idioma admitido, no solo el primero.
- **API:** `GET /users/me/preferences` y la ficha del portal (`/portal/auth/me`, entrada) devuelven `language` = solo lo
  elegido a mano (`null` si nada) y, aparte, `idioma_de_la_empresa` e `idioma_de_la_instalacion`. `PATCH
  /users/me/preferences` normaliza el idioma (`pt-BR` → `pt`), con vacío vuelve al automático y rechaza (422) lo que
  no es un idioma.
- **Frontend:** `frontend/src/i18n/cadenaDeIdioma.ts` (constante y `resolverIdioma`), usado por operadores (es/en/zh)
  y portal (8 idiomas); fuera los respaldos `'es'` sueltos (helpers, cliente HTTP, auditorías, formulario de entrada,
  BI). Vigilantes ampliados: `tests/test_sin_hardcode.py` (backend y frontend).

### Avisos al actualizar
- **El idioma de fábrica pasa a inglés** (`DEFAULT_LANGUAGE=en`). Quien quiera castellano por defecto pone
  `DEFAULT_LANGUAGE=es` en su `.env` o fija el idioma de su empresa en Configuración › General. A las personas que ya
  eligieron idioma no les cambia nada; a las que no, les sale el de su navegador.
- Integraciones que leían `language` de `/users/me/preferences` o de la ficha del portal como «idioma efectivo»: ahora
  es solo lo elegido; el efectivo se calcula con la cadena (o se lee `idioma_de_la_empresa`).

## 10-12-2026 — PENDIENTE 62: vigilantes al día tras las fusiones (arquitectura y calidad)

Medido con cada vigilante tras fusionar PENDIENTE 33, 42, 44, 46, 50, 53, 54, 55, 61 y el autoservicio RGPD.

- **Migraciones (arreglo): `alembic upgrade head` vuelve a funcionar en SQLite.** La 080 añadía `organization_id` a
  las tablas de los modelos actuales; al retirar `task_types` y `vacation_policies` (271, PENDIENTE 33) dejaron de
  recibirla y la 125 creaba `uq_task_types_org_value` sobre una columna inexistente. La 080 incluye ahora esas dos
  tablas retiradas (lista fija `_RETIRADAS_CON_ORGANIZACION`). PostgreSQL ya las tenía: no cambia nada allí.
  Después la 274 fallaba en SQLite («error in view ana_v_auditorias»): `batch_alter_table` rehace la tabla y SQLite
  revisaba la vista del motor analítico al renombrar; `alembic/env.py` activa `PRAGMA legacy_alter_table` solo en
  SQLite. Probado 275 → cabeza → 275 → cabeza. El test de paridad fija también `DATABASE_MIGRATIONS_URL`: con ella
  en el `.env`, la subida «sobre SQLite» iba a la base PostgreSQL local.
- **Destructivas:** `280_procesos_bpm_siempre_de_una_empresa` (borra las plantillas BPM globales tras copiarlas) y
  `306_retirar_rules_json_del_disenador` (quita una columna) marcadas en `alembic/NAMING_CONVENTION.md`: el setup hace
  la copia previa.
- **Capas:** los valores por defecto de las actualizaciones pasan de `app/services/actualizaciones/ajustes.py` a
  `app/core/actualizaciones_ajustes.py` (`app/core/config.py` importaba un servicio al cargarse). `scripts/actualizar.py`
  la importa del sitio nuevo; sigue siendo solo biblioteca estándar. `TRANSCRIPCION_PENDIENTE` vive en
  `conocimiento/extraer.py` (rompe el ciclo `fuentes/documento` → `indice` → `fuentes`).
- **Worker:** la limpieza de restos del agente de «Del ticket al PR» va a `sandbox.limpiar_huerfanos_si_hay_docker`
  (el worker solo envuelve servicios y no traga errores).
- **Errores sin rastro:** 12 `except Exception` que tragaban el error ahora dejan log con traza (sesión, periodos
  cerrados, WS de documentos, ejecutor de actualizaciones, auditoría in situ, Entra, cifrado, conectores, OCR). El
  vigilante reconoce los 4 delegados que siempre registran o lanzan (`metrica_fallida`, `_fallo` de OLAP y los dos
  eventos de fallo de la pregunta analítica), y lo comprueba en un test propio.
- **Textos es/en/zh:** «MS Graph: sin permisos de aplicación» (`int.prueba.graph_sin_permisos`) y la nota de
  presupuesto rechazado en el portal (`aprob.portal.presupuesto_rechazado`) pasan al catálogo. Exceptuados con
  motivo: los prompts de visión y del PIR y el diario del ejecutor del anfitrión (no tiene catálogo).
- **GRC/BPM:** `/mis-datos-rgpd` enlazado al proceso `gdpr_request` (`procesos_de_modulo.py`, docs/BPM.md,
  INVENTARIO_GRC_BPM.md). Seis funciones nacidas al trocear por complejidad (PENDIENTE 61) quedan en
  `bloqueo_legal.RETENCIONES`: las dos purgas de reuniones con `tipo:meetings`; las otras 4 no borran por antigüedad.
- **Vigilantes portables y cupos con motivo:** rutas con `as_posix()` en los vigilantes del estado de ticket y de la
  IA que propone respuestas (fallaban solo en Windows); `registros_de_conector` único por instancia de conector (ya de
  una sola empresa); `sandbox.py` 7 → 13 esperas de la CLI de Docker local; ficha de proyecto 9 → 10 consultas (el
  catálogo de clasificación del PENDIENTE 54, una por petición, no crece con los datos).

## 10-12-2026 — PENDIENTE 62: vigilantes al día tras las fusiones (funcional)

Fallos que se repetían en la suite completa; medido test a test. Lo que era del código se corrige en el código.

- **Actualizaciones en Windows** (PENDIENTE 53): el origen `file:///C:/…` daba la ruta `\C:\…` (WinError 123); ahora
  `url2pathname`. Y las órdenes `ACTUALIZACIONES_CMD_MIGRAR`/`_REINICIO` con comillas (`"C:\…\python.exe" …`) llegaban
  con las comillas a `CreateProcess` (WinError 2) y la actualización quedaba `fallida_sin_revertir`; se quitan.
- **Motor de políticas**: el importe se convierte con los tipos de cambio de la empresa EVALUADA (y los globales), no
  los de la sesión; desde una tarea o una sesión sin empresa quedaba «indeterminado» aunque la empresa tuviera su tipo.
- **IA agnóstica**: un proveedor que no está en el catálogo ya no «soporta herramientas» (se trataba como OpenAI).
- **Ajustes por empresa**: con el id de empresa como número (no texto) se leía el valor global en lugar del de la
  empresa (la foto de ajustes se guarda por texto). Se normaliza a texto.
- **Pruebas sin servicios de la máquina**: la suite ya no usa el Redis del `.env` local (`REDIS_URL` vacío en
  `tests/conftest.py`; la presencia y el chat en vivo iban a un Redis compartido entre procesos) ni carga el modelo
  local de imágenes de verdad (doble en `tests/conftest.py`): el chat en vivo pasa de ~70 s a 3,7 s y desaparece la
  consulta a huggingface.co.
- Tests al día con motivo: fecha fija ya pasada en ausencias (ahora el lunes que viene), cadena de auditoría sin
  llavero (`AUDIT_CHAIN_KEYS` vacío en ese caso), Whisper de pega portable (Python; `.bat` en Windows) y Data Explorer
  sin redirección (retirada en el PENDIENTE 33).
- Entorno: faltaba `pyvmomi` en el `.venv` local aunque está en `requirements.lock`; `setup` lo instala al cambiar el
  lock. Sin avisos al actualizar.

## 10-12-2026 — PENDIENTE 62: vigilantes al día tras las fusiones (rutas y privilegios)

Medido con cada vigilante tras fusionar PENDIENTE 37, 51, 53, 54, 55, 63 y el autoservicio RGPD. Nada se abre: lo nuevo
se clasifica con su motivo y lo que estaba mal en el código se corrige.

- **Arreglo de código: `GET /api/v1/sd/assignment/stats` vuelve.** La retirada de rutas obsoletas (PENDIENTE 33,
  08-12) debía quitar solo el alias `/sd/incidents/assign/stats` (docs/integraciones/RUTAS_OBSOLETAS.md da esta como
  su sustituta), pero se llevó también la buena y el panel de asignación del service desk recibía 404.
- **ABAC:** `/api/v1/pam`, `/cifrado`, `/clasificacion`, `/cierre` (PENDIENTE 54) y `/mis-datos-rgpd` quedan exentos
  con motivo (capacidad propia por ruta, SoD en el servicio o solo lo propio), en `app/core/abac_registry.py`.
- **Rutas sin sesión (PUBLIC_ROUTES y docs/seguridad/rutas_anonimas.md):** cierre SSO de la app y las 4 del SSO del
  portal (PENDIENTE 63), las 2 de la copia sin conexión del auditor externo (PENDIENTE 37) y el aviso firmado del
  egress de LiveKit (PENDIENTE 51). Rutas anónimas: 119 → 124 (las 5 del SSO).
- **Guardas de rol:** el detector reconoce la guarda ya construida en una constante (`Depends(_LECTOR)` con
  `_LECTOR = requiere_capacidad("documentos.ver")`): 14 escrituras de `/documents` que contaba como «sin sujeto» son
  guardadas (con guarda 1609 → 1643). `POST /users/me/confirmar-correo` y `POST /mis-datos-rgpd/solicitudes`, revisadas
  con motivo (lo propio). Reparto medido: acotada al propio usuario 81, portal 56, sin sujeto 83.
- **Revisión de privilegios (`scripts/revision_de_privilegios.py`):** la búsqueda de SoD ya no entra en la guarda de
  capacidad (desde PENDIENTE 54 mira las elevaciones con `E.user_id == user.id` y hacía pasar por «con SoD» a toda
  ruta con `requiere_capacidad`); reconoce `pedida_por_user_id` (reaperturas de periodo, con su 409). Fuera la
  entrada de `rotation-status` (ya exige `integraciones.administrar`, PENDIENTE 55 [A2]); dentro `confirmar-correo`.
- **Salidas sin el guardia:** `actualizaciones/origen.py` (origen fijado en `.env`, paquete firmado) y
  `actualizaciones/ejecutor.py` (salud de la propia instalación), revisadas en docs/seguridad/entrada_y_salida.md.
- **Tests desfasados por cambios legítimos:** CSV regional (PENDIENTE 55 [A3]) en las exportaciones; SoD del rechazo
  RGPD (PENDIENTE 59); solicitante real en `create_dsr` y quien tramita (`actor`) en `resolve_dsr`; regla de facturas evaluada por rol declarado (PENDIENTE 6);
  `alcance_de` con sesión (PENDIENTE 7b); caché de ajustes por empresa invalidada tras escribir la fila a mano.

## 10-12-2026 — Prueba de conexión de la grabación en el servidor y aviso de motor analítico ocupado

- **Probar la conexión de `livekit_egress`.** Configuración › Integraciones tenía el proveedor sin prueba («Esta
  integración no tiene prueba»). Ahora lista los egress del LiveKit de la empresa (`ListEgress`, JWT firmado) y comprueba
  el S3 intermedio (`head_bucket`); sin credenciales completas, `portal_grabacion_servidor_sin_configurar`. No graba ni
  escribe nada. Detalle: [docs/integraciones/pruebas_de_conexion.md](docs/integraciones/pruebas_de_conexion.md).
- **`analitica_ocupada` vuelve al catálogo de errores** (se borró por error el 08-12): el motor analítico al máximo de
  consultas a la vez enseña su texto en es/en/zh en lugar del código.

## 09-12-2026 — PENDIENTE 63 [M4]: entrar con Entra ID (Azure AD) en la aplicación y en el portal

Guía para el administrador de Entra y detalle medido: [docs/integraciones/SSO_ENTRA_ID.md](docs/integraciones/SSO_ENTRA_ID.md).

- **Portal de clientes con Microsoft.** Los usuarios del portal (clientes y unidades internas, p. ej. plantas) entran con
  su cuenta de Entra ID: botón «Entrar con {nombre}» en 8 idiomas; alta automática en el cliente o unidad que diga su
  grupo de Entra o su dominio, o solo cuentas existentes (ajuste). Rutas `/portal/auth/sso/*`.
- **Inquilino y emisor de Entra.** El id_token tiene que ser del inquilino de la empresa (`tid`) y su emisor el del
  discovery con ese inquilino; un proveedor `common`/`organizations` sin «Inquilinos admitidos» ya no deja entrar a nadie
  (antes, a cualquier empresa con Microsoft 365).
- **Certificado en lugar de secreto** (`private_key_jwt`): clave privada cifrada en el almacén común; nunca vuelve.
- **MFA delegada en Entra** por ajuste (`amr` con `mfa`); **cierre de sesión** también en el proveedor al salir (app y
  portal); el estado del login queda ligado al proveedor que lo emitió.
- **RGPD**: la supresión borra también el vínculo con la identidad del proveedor (`sso_subject`).
- Nuevo proceso BPM `sso_federated_access` (alta y baja por SSO).

**Avisos al actualizar**
- Migración `308_sso_entra_id_app_y_portal` (columnas nuevas en `sso_configs` y `client_users`; con `downgrade`).
- Un proveedor **Azure AD** con discovery `common` u `organizations` y sin «Inquilinos admitidos» **deja de admitir
  entradas** hasta que se rellene la lista de `tenant ID`. Los de un solo inquilino (GUID en la URL) siguen igual.
- Los proveedores existentes quedan con ámbito `app` (sin cambios para el personal).


## 09-12-2026 — Microsoft 365: diagnóstico por los permisos que lleva el token

Caso real de un cliente: «Probar conexión» fallaba pidiendo `Organization.Read.All` y el buzón del service desk daba
403 «aunque los permisos están puestos».
- `m365_service.permisos_del_token`: lee el claim `roles` del token de Entra ID (los permisos de **aplicación** con
  consentimiento de administrador; los delegados o sin consentimiento no aparecen). Solo diagnostica: no autoriza nada.
- **Probar conexión** ya no exige `Organization.Read.All` (el buzón y el calendario no lo necesitan): es correcta si el
  token lleva algún permiso de aplicación y los lista; sin ninguno, `graph_sin_permisos_de_aplicacion` explica que
  deben ser de tipo «Aplicación» y con consentimiento. El nombre del inquilino solo se lee si el token trae el permiso.
- **403 del buzón**: con Mail.Read/Mail.ReadWrite en el token, `buzon_graph_directiva_exchange` (directiva de acceso
  de aplicaciones de Exchange Online o RBAC para aplicaciones que no incluye ese buzón, con el comando para
  comprobarlo); sin él, `buzon_graph_sin_permiso` con los permisos que sí lleva. Textos es/en/zh.
- Tests: `tests/test_graph_permisos_del_token.py`. Alta de unidad interna con el formulario completo:
  `tests/test_alta_unidad_interna_formulario_completo.py` (no se reproduce el 500 con el código actual).
## 09-12-2026 — Errores 500 con referencia en pantalla

- Un error inesperado del servidor salía en pantalla solo como «Internal Server Error», sin forma de encontrarlo en el
  registro. Ahora el aviso dice «Error inesperado del servidor (referencia xxxxxxxx)» en el idioma del operador: son los 8
  primeros caracteres del `request_id` con el que `ExceptionHandlerMiddleware` registra la traza
  (`docker logs contecflow-api 2>&1 | grep "req_id=xxxxxxxx"`). `frontend/src/utils/helpers.ts::extractErr`, textos
  es/en/zh `errors.interno_con_referencia`, test en `helpers.test.ts`.

## 09-12-2026 — PENDIENTE 55 [A5]: service worker sin cuelgues ni 503 falsos (sin migración)

Causa, medidas antes/después y pruebas en [docs/auditoria/55_SERVICE_WORKER.md](docs/auditoria/55_SERVICE_WORKER.md).

- **La navegación ya no se cuelga 30 s con el service worker.** El chat registraba `/collab-sw.js` (aviso push) con
  el mismo ámbito `/` que `/sw.js`: el registro cambiaba de script en cada visita al chat y, con eventos en curso, la
  navegación siguiente esperaba a activar la versión nueva (medido con el *net-log* de Chromium y CDP: la petición sí
  llegaba a nginx). Ahora hay un único SW (`sw.js` v29, con el aviso push) registrado desde un solo sitio
  (`src/pwa/serviceWorker.ts`). Par e2e original con SW: de colgado a 3 de 3 en verde.
- **Sin 503 «Sin conexion» inventados.** El SW interceptaba también la API y, ante un fallo pasajero de red (nginx
  reiniciándose), devolvía un 503 que no existía (medido: 4 en `/work-dashboard` con `web` parado; ahora 0). La API y
  lo que no es la aplicación ya no pasan por el SW; una navegación sin red usa la copia del index y, sin copia, el
  error de red del navegador.
- Navigation preload activado; tope de espera de la navegación (`VITE_SW_ESPERA_NAVEGACION_MS`, 8.000 ms) y de
  entradas de la caché de estáticos (`VITE_SW_MAX_ESTATICOS`, 1.500; antes crecía sin límite entre despliegues);
  `/sw.js` sin caché en nginx (estaba como `immutable` un año).
- Pruebas: `tests_e2e/test_e2e_service_worker.py` (SW activo en su propio contexto; el resto de los e2e sigue sin SW)
  y `frontend/src/pwa/__tests__/sw.test.ts` (vitest).

**Avisos al actualizar**

- `public/collab-sw.js` se retira. Los navegadores que lo tuvieran registrado vuelven a `/sw.js` al cargar la
  aplicación; la suscripción push se conserva (es del registro `/`, no del script).
- Al subir a la v29 el navegador reinstala el SW una vez y vacía la caché de estáticos anterior.

## 09-12-2026 — PENDIENTE 55 [A3]: calidad, código muerto, valores fijos y deuda menor

Informe con recuentos antes/después en [docs/auditoria/55_CALIDAD_Y_DEUDA.md](docs/auditoria/55_CALIDAD_Y_DEUDA.md).

- **Correo sin SMTP «simulado», no «enviado».** El registro de envíos (`email_logs`) y la respuesta de `/email/send`
  dicen `simulated` (sin fecha de envío) cuando no hay servidor; antes quedaba como enviado.
- **Informes: un fallo ya no parece «sin datos».** Las 66 métricas del catálogo y los 5 KPI (`/analytics/olap/*`)
  tragaban cualquier error y devolvían una lista vacía. Ahora: 503 `informe_bi_sin_datos` en los KPI, `meta.error` en
  `/analytics/query` y error en el PDF y la entrega programada. Los KPI usan la sesión de la petición (antes, siempre
  una conexión propia). Fuera 36 rótulos de eje fijos en castellano (sale el del catálogo).
- **CSV regional.** Nuevo ajuste `CSV_SEPARADOR` (`auto` por defecto): `;` y coma decimal en los idiomas con coma
  decimal (es, de, fr…), `,` y punto en en/zh; o fijo `,`/`;`/`tab`. El navegador hace lo mismo con un solo CSV común
  (antes cuatro copias con coma fija).
- **Código muerto**: 66 imports sin uso, un `__all__` con un nombre retirado (`from app.models.collaboration import *`
  fallaba), código inalcanzable, 482 claves i18n del operador (× es/en/zh) y 209 del portal (× 8 idiomas) sin uso,
  71 exports del frontend sin uso, 19 `TODO #56`, 27 «TODO type» y 2 `TODO #82` (claves de consulta de alertas y
  menciones en `queryKeys`). Nuevo `frontend/scripts/i18n_sin_uso.mjs` para medirlo.
- Errores sin traducir o con el texto interno de la excepción (`analytics` drilldown/cross-filter, perfil, comando de
  voz): ahora con código y en el idioma de quien pide.
- Propuesta de idioma por defecto, **pendiente de confirmar** ([docs/DECISIONES.md](docs/DECISIONES.md) §9).

**Avisos al actualizar**

- **Migración 306** (`306_retirar_rules_json_del_disenador`): borra la columna `sd_workflow_blueprint_versions.rules_json`
  (una compilación del grafo que nadie leía; el motor ejecuta `graph_json`). La API de versiones del diseñador ya no
  devuelve `rules`. La bajada vuelve a crear la columna vacía.
- **CSV descargados en castellano (y otros idiomas con coma decimal) salen con `;` y coma decimal.** Quien procese
  esos CSV con un programa que espere coma: `CSV_SEPARADOR=,`. Los CSV de interfaz (asientos al ERP, seguimiento de
  presupuestos) no cambian.
- Parámetros de consulta retirados porque se ignoraban: `include_risk_assessment` (`/resources/forecast-advanced`) y
  `exclude_contractors` (`/load-scoring`). Un cliente que los envíe no nota diferencia (FastAPI ignora los
  desconocidos).

## 09-12-2026 — PENDIENTE 55 [A1]: rendimiento a fondo

Medido antes y después; informe completo en [docs/auditoria/55_RENDIMIENTO.md](docs/auditoria/55_RENDIMIENTO.md).

- **Frontend: ningún diccionario en el chunk inicial.** El castellano (1,4 MB de fuente) iba siempre en el chunk de
  entrada, también a quien usa la interfaz en inglés o chino (el idioma por defecto es el inglés). Ahora se pide con
  `import()` como los otros dos; el último respaldo castellano, mientras no se carga, es `virtual:i18n-respaldo-es`
  (solo lo que el inglés no resuelve). Chunk de entrada: **1.927,65 kB (604,45 kB gzip) → 644,98 kB (197,03 kB gzip)**.
- **Backend: listas de personas sin consultas en bucle** (medido en PostgreSQL con 25 personas, consultas por
  petición): saldos de ausencias `/absences/balances` 414 → 29; matriz y previsión de disponibilidad 412 → 28;
  `load-scoring` y `team-health` 112 → 16; riesgo de agotamiento 376 → 14; mapa de carga `/users/load` 293 → 29;
  `/users` 60 → 12 y `/users/with-rates` 59 → 11. Mismas respuestas byte a byte; ahora no crecen con las personas
  (`tests/test_rendimiento_consultas_2026_12_09.py`).
- **Conexiones a PostgreSQL («too many clients» del 06-12).** Medido en local contra el PostgreSQL de Docker con
  4 workers de API, worker de Celery y beat: con 80 clientes la API sola llegó a **89 de 100** conexiones y retenía 40
  ociosas; con un pool menor (5+10) se **bloqueaba** (42 de 80 peticiones a 60 s y 30 conexiones «idle in
  transaction» colgadas). Causa: `bind_request_timezone` (dependencia global `async`) consultaba la base dentro del
  bucle de eventos y, con el pool lleno, bloqueaba el worker entero. Ahora lee en el threadpool (todo 200, sin
  conexiones colgadas). El compose fija el pool **por servicio** (`API_DB_*` 5+15, `WORKER_DB_*` 2+3 por hijo,
  `BEAT_DB_*` 1+2, y los del motor analítico), `max_connections=${POSTGRES_MAX_CONNECTIONS:-200}` y
  `application_name` por servicio (nuevo `DB_APPLICATION_NAME`; `DB_POOL_RECYCLE` deja de estar fijo en el código).
  Presupuesto por defecto: 139 de 200 (vigilante `tests/test_presupuesto_de_conexiones.py`). Con 20 clientes:
  41,8 frente a 30,8 peticiones/s y p95 829 frente a 1.250 ms.
- **Arranque y memoria de la API.** Cada ruta se construía cuatro veces (`include_router` anidado: endpoint →
  dominio → `api_router` → app; 3.241 rutas, 26.676 análisis de dependencias) y las copias intermedias quedaban vivas.
  Los routers de dominio pasan a ser `RouterAgregado` (`app/api/v1/routers/_agregado.py`): la app incluye cada router
  de endpoint una sola vez, mismo orden, **mismas rutas y OpenAPI idéntica byte a byte**. Medido con 4 workers:
  arranque 26,9 → 21,9 s y memoria por worker 1.061 → 827 MB (−936 MB en total).
- **Lista de proyectos: una petición de riesgo en vez de una por tarjeta.** Medido en el navegador (Playwright): al
  abrir `/projects` salían 40 `POST /predictions/overrun-risk` (una por tarjeta); ahora las insignias del mismo
  instante viajan juntas (`project_ids`, tope `PREDICTIONS_BATCH_MAX`, por defecto 100): **62 → 26 peticiones** al
  cargar la pantalla. Saldos de vacaciones de Configuración (`/advanced-config/vacation-balances`): 84 → 12 consultas.
- Salud de cartera (`/analytics/olap/portfolio-health`): 133 → 16 consultas (tres agrupadas en vez de tres por
  proyecto). Mensajes programados del chat: el planificador ya no lee cada 30 s todos los mensajes programados de la
  historia, solo los que vencen.
- **Avisos al actualizar**: `setup` recrea PostgreSQL con `max_connections=200` (unos MB más de memoria compartida).
  Si se había subido `DB_POOL_SIZE`/`DB_MAX_OVERFLOW` en el `.env` para Docker, ahora se usan `API_DB_POOL_SIZE`,
  `WORKER_DB_POOL_SIZE`… (el compose los pasa a cada servicio).
- **Login 500 en PostgreSQL por la alerta de IP nueva (migración 304).** Encontrado midiendo en Docker: la alerta de
  seguridad (`security_alert`) y otros seis tipos de aviso (`alm_onboarding`, `alm_offboarding`, `aviso_seguridad`,
  `cierre_reapertura`, `info`, `pam_elevacion`) no estaban en el enum `notificationtype`; el INSERT fallaba y dejaba la
  sesión inservible (el primer login desde una IP nueva respondía 500). En SQLite no se veía. Vigilante:
  `tests/test_tipos_de_aviso_en_el_enum.py`. **Aviso al actualizar**: la 304 se aplica sola con `setup`; su bajada
  convierte esos avisos en `system`.
- `scripts/datos_de_volumen.py barrido`: todas las rutas GET como administrador de una empresa de volumen, con
  consultas, objetos cargados, p50/p95 y bytes (la tabla antes/después del informe sale de aquí).

## 09-12-2026 — PENDIENTE 55 [A4]: testing y usabilidad

Índice de la auditoría completa (A1–A5): `docs/auditoria/AUDITORIA_55.md`. Propuesta de umbral de cobertura en
`docs/DECISIONES.md` §10, pendiente de confirmar (medido: backend 78 %, frontend 16,1 %).

- Tests: retirados los 2 tests con skip permanente (`test_tickets_ia_por_tenant.py`, relleno de la migración 093 que la
  208 hizo imposible con `organization_id` NOT NULL). `time.sleep` cambiado por reloj falso en el cronómetro de
  imputaciones (ahora comprueba las horas exactas: 1,5 h y 1,25 h restando pausas) y en la invalidación del almacén por
  empresa. Informe y recuentos en `docs/auditoria/55_TESTING_Y_USABILIDAD.md`.
- Tests más rápidos sin perder cobertura (medido: 0 líneas de `app/` dejan de cubrirse): la suite encola en un broker
  Celery en memoria (antes cada test que tocaba tickets dormía 12 s reintentando un broker inexistente); el par
  contraseña/hash de prueba se comprueba con bcrypt una vez y se recuerda (las fixtures `*_token` pagaban 0,3 s por
  login); `test_miembros_de_enum_existen` recorre cada fichero una vez (282 s → ~25 s). Fuera 587 tests por modelo que
  repetían el test agregado del filtro de tenant, 11 tests repetidos en otro fichero y 11 `assert hasattr/callable`
  que solo probaban que algo existe (quedan 15, todos con motivo: coherencia de configuración y modelos).
- `npm run check:i18n` daba 1690 claves «sin traducir» en los tres idiomas por no recorrer las claves anidadas; ahora
  las recorre y además comprueba las que sobran, las vacías y el chino copiado del inglés (cupo 118, solo baja); entra en
  vitest y sustituye a 9 comprobaciones repetidas módulo a módulo. Retirados `check:i18n:no-new-debt`, que reventaba
  desde la carga bajo demanda del castellano, y su línea base `scripts/i18n_baseline.json` del 29-04: `check:i18n:ci`
  apunta a `check:i18n`.
- La nota de un cliente importado de Xero ya no enseña el identificador de Xero («Importado desde Xero»); el
  identificador queda en la cadena de auditoría del alta.
- Diseño: las 16 etiquetas de campo hechas a mano con clase propia (login, confirmaciones, contratos, CMDB,
  automatizaciones, proveedores de IA, recursos, ALM, campos personalizados, integraciones, alta de ticket, contrato de
  soporte del ticket y alertas) usan la etiqueta del kit: todas en mayúsculas, mismo peso y color. El vigilante del kit
  las caza aunque la etiqueta y el campo no sean hermanos. También: el aviso de versión nueva lleva a Configuración con
  `AvisoDeConfiguracion` (sin permiso no enseña el enlace), el icono del marketplace en la escala, su ventana de datos
  en `lg`, un `↔` que el vigilante de emojis rechazaba y un `gap` del kit con respaldo en px.
- Panel financiero: los importes salen con la moneda de la empresa (antes «COSTES 68.252» sin símbolo); fuera
  `fmtCur` de `DashKit`, que formateaba sin moneda.
- Tablas en rejilla: las cabeceras que no ordenan (Acciones, PDF, Estado, OTs en facturas, contratos y
  subcontratistas) usan `CabeceraSinOrden` del kit, con la misma letra que las que ordenan.
- Tests: la contraseña de prueba lleva siempre mayúscula, minúscula, número y especial (el 44 % de las sesiones no
  traía especial y `test_historial_impide_reutilizar` fallaba al azar); esperas por condición en
  `test_background_tasks.py`.

## 09-12-2026 — PENDIENTE 55 [A2]: auditoría de seguridad y arquitectura

Informe: [`docs/auditoria/55_SEGURIDAD_Y_ARQUITECTURA.md`](docs/auditoria/55_SEGURIDAD_Y_ARQUITECTURA.md).

- Búsquedas «contiene» y «empieza por» sin comodines del usuario: 50 `ilike(f"%{…}%")` y 18 `like`/`ilike` con
  f-string sin escapar pasan por `app/db/buscar_texto.py` (`contiene`, `empieza_por`). Buscar «_» o «%» ya no
  devuelve todo; el filtro SCIM `userName sw` y las rutas de carpetas (papelera, ámbitos de auditoría, fuentes de
  conocimiento) ya no casan carpetas hermanas («/a_b» arrastraba «/aXb»). Vigilante `tests/test_buscar_texto_p55.py`.
- Google Calendar del CAB: solo publica los sprints de la empresa de la integración (antes, los de toda la
  instalación), guarda el evento con su empresa (antes fallaba sin empresa en la sesión) y escapa el id de calendario
  en la URL; el título «Sprint: …» sale de `textos_de_salida` (es/en/zh).
- Cookie `access_token`: su `max_age` usa la vida efectiva del token (`ACCESS_TOKEN_EXPIRE_MINUTES` con el tope
  `ACCESS_TOKEN_MAX_MINUTES`); antes, con el primero por encima del tope, la cookie sobrevivía al token.
- Cambio del correo propio verificado por enlace (`app/services/seguridad_de_cuentas/cambio_de_correo.py`): en el
  perfil, el correo nuevo queda pendiente; sale un enlace firmado al correo nuevo (con el SMTP de la empresa) y un aviso
  al antiguo; se confirma con la sesión de la misma persona (`POST /users/me/confirmar-correo`), una sola vez, deja
  rastro en la cadena de auditoría y cierra las demás sesiones. Un administrador sigue cambiando el correo de otra
  persona desde Ajustes › Usuarios, pero ya no el suyo sin enlace.
- GET sin efectos de negocio (un GET no pasa por la comprobación CSRF y basta un enlace): `GET /sd/predictive/scan`
  (cualquier usuario reescribía las predicciones de todos los tickets abiertos) pasa a `POST` con `sd.gestionar`;
  la importación de contactos de Xero sale de `GET /accounting/xero/contacts?import_to_contecflow=true` a
  `POST /accounting/xero/contacts/import` y cada cliente creado deja rastro en la cadena de auditoría.
- SMTP por empresa con la plataforma de respaldo también en informes programados, entregas de BI, resumen por
  correo del chat y correo del CAB (antes, siempre el SMTP global del `.env`). El modo simulado del CAB ya no escribe
  destinatarios ni asunto en el log.
- Revisión de los 62 GET que llegaban a un `commit` (clasificados en el informe): regenerar la narrativa de IA sale
  del GET (`force_refresh`) a `POST /analytics/narrative/refresh`; `GET /currency/convert` pide `divisas.usar` como su
  POST; el estado de rotación de secretos (dato de la plataforma) pide `integraciones.administrar`; abrir un hilo
  antiguo del portal marcaba leídos los mensajes de todos los proyectos del cliente (ahora solo los del hilo); la
  caducidad de solicitudes de seguridad y la sincronización de la matriz GRC global dejan rastro en la cadena.
- URLs de entrada con esquema validado: 34 campos `*_url` de 16 esquemas eran texto libre. Los que se pintan como
  enlace o imagen (marca, logo, favicon, privacidad, ayuda, web y soporte de proveedor, cursos, adjuntos, iconos,
  menciones, portal de desarrolladores) usan `EnlaceSeguro` (http(s) o ruta propia; rechaza `javascript:`, `data:`,
  `file:`); los destinos a los que se llama (webhooks de empresa, Slack, Teams, Jira, DocuSign, Adobe Sign, reuniones,
  entregas BI) usan `UrlHttp` (http(s) con servidor). Vigilante `tests/test_urls_validadas_p55.py`.
- Estado de un ticket solo por la máquina de estados: 10 escrituras directas de `ticket.status` (pausa de SLA,
  fusión de duplicados, encuesta CSAT, asignación automática, primera respuesta, respuesta del cliente por comentario
  y por canal en vivo, cierre automático de la IA y la acción «cambiar estado» de las automatizaciones) pasan por
  `cambiar_estado_por_automatismo`: historial, ciclo de vida, SLA y entrada en la cadena de auditoría con su
  `origen`. Quedan 2 con motivo (alta del ticket y deshacer una espera). Vigilante
  `tests/test_estado_de_ticket_por_la_maquina_p55.py`. La resolución del duplicado sale de `textos_de_salida`.
- Escaneo ZAP **autenticado** en Docker (`INTRUSION_TOKEN`, cabecera por el entorno; `INTRUSION_EXCLUIR_AUTENTICADO`
  quita las rutas que cerrarían su sesión): 0 críticas y 0 altas con 2 815 respuestas detrás de las guardas. Lo que
  sacó: una clave ajena inexistente ya no da 500 (409 `datos_relacionados_no_validos`, sin texto de la base), estado
  de presencia y categoría de competencia validados (422), zona horaria absurda sin 500 y sin traza por cada token mal
  formado en el log.
- Dependencias: `pip-audit` sobre los 4 `requirements*.lock` y `npm audit` del frontend: 0 vulnerabilidades conocidas.
- Estado del canal SMS: «configurado» mira la credencial de Twilio de la empresa (antes solo el `.env`).
- **Avisos al actualizar**: un `*_url` con otro esquema (o, en webhooks e integraciones, sin `http(s)://servidor`)
  ahora responde 422. `GET /analytics/narrative` ignora `force_refresh` (usar el POST nuevo); un empleado
  externo sin `divisas.usar` ya no convierte por GET. `GET /sd/predictive/scan` y `GET /accounting/xero/contacts?import_to_contecflow=true` ya no
  escriben (405 y solo lectura); usar los POST nuevos. En las búsquedas, `%` y `_` ahora son texto literal (antes comodines). El correo propio ya
  no cambia al guardar el perfil (tampoco el de un administrador): hay que abrir el enlace que llega al correo nuevo;
  `PATCH /users/{id}` con el correo propio responde 403 `correo_propio_por_enlace`.

## 09-12-2026 — PENDIENTE 54: CAPA del ZAP (CSP)

- `form-action 'self'` en la CSP de la API y de nginx (no hereda de `default-src`).
- `connect-src` sin `ws: wss:` sueltos (WebSocket a cualquier host): `'self'` y, si la API se publica en otro host,
  el origen de `BACKEND_URL` en http(s) y ws(s) (`app/main.py::_connect_src`). En nginx, solo `'self'`.
- `style-src 'unsafe-inline'` aceptado con motivo (estilos en línea de React); scripts sin `unsafe-inline`.
- Test arreglado: `test_resumen_ia_no_devuelve_el_error_del_proveedor` simulaba `exigir_ia_externa`, que el endpoint
  ya no usa desde el PENDIENTE 50 (ahora `ia_para_documento`); daba 500 en vez de 503.
- **Avisos al actualizar**: si la API se sirve en otro dominio que el frontend, `BACKEND_URL` debe ser su URL pública
  (si no, el navegador bloquea sus WebSocket); detrás del nginx del frontend no hay que hacer nada.
## ⚠ Avisos al actualizar (cortes de servicio intencionados)

- **Enlaces firmados del chat: los emitidos antes de actualizar dejan de valer (09-12-2026, PENDIENTE 48).** Pasan a
  ser autocontenidos; un enlace de descarga abierto antes del reinicio da «Token inválido o caducado» y basta con volver
  a abrir el mensaje. Cambiar `SECRET_KEY` invalida también los enlaces vigentes (duran una hora). El ajuste
  `COLLAB_SIGNED_MAX_ENTRIES` desaparece: si está en el `.env`, se ignora.

- **Reabrir un periodo ya no es inmediato y un mes cerrado no se toca (09-12-2026, PENDIENTE 54; migración 289).**
  «Reabrir» en Reconocimiento de ingresos (`DELETE /revenue-recognition/period-closes/{año}/{mes}`) ya no reabre:
  **pide la reapertura** y devuelve su código; la aprueba otra persona con `cierre.aprobar` en Configuración › Cierre de
  periodos. Con un mes cerrado de imputaciones, gastos o facturas, cualquier alta, cambio o baja de ese mes responde
  **409 `periodo_cerrado`** (integraciones e importaciones incluidas), salvo registrar el cobro de una factura.

- **Las salidas HTTP respetan el proxy del entorno y el agente de código cambia de aislamiento (09-12-2026, PENDIENTE
  44 y 46; sin migración).** (1) Las peticiones con guardia de salidas (IA, integraciones, Git) **ignoraban**
  `HTTPS_PROXY`/`HTTP_PROXY`/`NO_PROXY`; ahora los usan. Si el servidor tiene esas variables puestas sin querer que la
  aplicación salga por ahí, revísalas (y su `NO_PROXY`). (2) El proxy de la lista blanca del agente de «Del ticket al
  PR» arranca como usuario `proxy` sin capacidades (`TICKET_PR_EGRESS_PROXY_USER`; una imagen propia de squid debe
  tener ese usuario) y **ya no conecta con redes privadas** aunque el host esté en la lista blanca: un modelo local
  (Ollama en la red interna) tiene que estar en `OUTBOUND_PRIVATE_HOSTS_ALLOWED`, como ya pedía la guía. (3) La imagen
  del backend lleva el cliente `docker` (`DOCKER_CLI_IMAGE`); en producción, el anfitrión dedicado
  (`deploy/docker-compose.agentes.yml`, DESPLIEGUE §J) y `TICKET_PR_DOCKER_HOST_REQUIRED=true`: sin él no se ejecuta
  ningún agente.

- **La exportación de proyectos deja fuera lo clasificado por encima del máximo (09-12-2026, PENDIENTE 54).** Desde
  ya, `GET /analytics/exports/projects-csv` no incluye los proyectos de un nivel no exportable ni los de base por encima
  de `CLASIFICACION_MAX_EXPORTACION` («confidencial» por defecto) y añade la columna «Clasificación». Quien consuma esa
  exportación verá una columna más y, si clasifica algo como restringido, menos filas.

- **Cifrado con la clave de la empresa: guarda la clave maestra (09-12-2026, PENDIENTE 54; migración 288).** Desde
  que una empresa da de alta su clave en Configuración › Seguridad › Cifrado en reposo, sus secretos nuevos y los
  ficheros que suba al almacén local se cifran con ella. Si se pierde la clave maestra (`KMS_LOCAL_MASTER_KEY` del
  `.env`, o el acceso a la clave del KMS de la nube) o se baja la migración 288, **eso deja de poder leerse**. Copia la
  clave maestra local junto a las copias de seguridad y no la cambies sin pasar la anterior a
  `KMS_LOCAL_MASTER_KEY_PREVIOUS`. Sin clave de empresa todo sigue como antes.

- **Índice nuevo en `audit_logs` y estadísticas de auditoría contadas en SQL (09-12-2026, PENDIENTE 60; migración
  287).** La migración crea `ix_audit_logs_org_resource_created` (empresa, recurso, fecha); en una tabla de auditoría
  grande tarda lo que tarde PostgreSQL en indexarla, con la tabla bloqueada para escrituras durante ese tiempo
  (medido: 105 000 filas, 0,11 s). En `GET /enterprise/audit-log/stats` los empates del top 10 salen ahora
  ordenados por nombre (antes, en el orden en que llegaban las filas, que no era fijo).

- **La IA puede proponer respuestas en la PIR y en auditorías (09-12-2026, PENDIENTE 49; migración 281).** Nada cambia
  hasta que se active: la IA de PIR nace apagada (`pir_configuracion.ia_activada`, Configuración › PIR) y la de
  auditorías sigue con su interruptor. Activada, cada propuesta gasta del tope diario de IA de la empresa y queda en la
  cadena de auditoría (`IA_PROPUESTA`, `IA_DECISION`). Una integración que lea la cadena verá esas dos acciones nuevas.

- **Cambia quién ve y quién aprueba: privilegios y SoD cerrados (09-12-2026, PENDIENTE 59; migración 285).** Lecturas que
  antes veía cualquier sesión responden ahora **403 `capacidad_requerida`**: telemetría del SOC
  (`/security-observability/soc/*`) y políticas ABAC solo dirección (`soc.administrar`, `gobierno.administrar`);
  tarifas (`/rate-cards`) solo responsables (`tarifas.gestionar`); hitos de rentabilidad solo dirección y PM
  (`finanzas.gestionar`); rendimiento por agente solo responsables (`sd.gestionar`; el widget desaparece de «Mi panel» de
  los agentes); sesiones de voz solo dirección (`sd.administrar`). El histórico 360 de una persona lo ven ella, su
  responsable directo, RRHH y admin (antes cualquier PM o jefe de equipo; ahora 403 `sin_permiso`). **Quien prepara no
  aprueba** (403 `sod_no_puedes_aprobar_lo_tuyo`, con rastro en la cadena de auditoría): aceptar la discrepancia de
  una factura de ALM que registraste, aprobar una línea base de software que creaste o cambiaste (o la configuración
  que cargaste), aceptar o rechazar un entregable que entregaste, aprobar el análisis de causa de un problema del que
  eres responsable y rechazar una solicitud RGPD sobre ti o registrada por ti. Integraciones o roles personalizados que
  leían estas rutas necesitan la capacidad; las aprobaciones las hace otra persona. Los entregables ya entregados antes
  de la migración no tienen autor guardado (la regla aplica desde la próxima entrega).

- **El índice de documentos manda imágenes a la IA de visión y trata los datos personales (09-12-2026, PENDIENTE 50;
  migración 282).** Al indexar (o reindexar), las imágenes subidas y los fotogramas de los vídeos con clasificación
  hasta el tope de la IA externa se describen con el proveedor de IA de la empresa **si tiene visión** (coste en el uso
  de IA y dentro del tope de gasto diario); lo confidencial solo con una IA local. Para no hacerlo:
  `CONOCIMIENTO_VISION = false` en Configuración › Documentos. Además, por defecto (`CONOCIMIENTO_DATOS_PERSONALES =
  detectar`) un documento con datos personales (correo, DNI/NIE, IBAN, tarjeta, teléfono…) ya no manda su texto a un
  proveedor de vectores externo: usa el modelo local (o solo texto completo) hasta que se enmascare o se cambie el
  ajuste.

- **Plantillas BPM globales retiradas: todo proceso es de una empresa (09-12-2026, PENDIENTE 38; migración 280).**
  `bpmn_processes.organization_id` pasa a NOT NULL. La migración copia cada proceso sin empresa a cada empresa que no
  tenga ya esa clave (con sus versiones e instancias, y rastro en la cadena de auditoría) y después lo borra; si la
  base tiene procesos sin empresa y **ninguna empresa**, la migración se para sin borrar nada (crear una empresa y
  volver a migrar). `POST /api/v1/bpmn-processes/seed` (y crear o duplicar un proceso) con un usuario sin empresa
  responde ahora **400 `bpm_proceso_sin_empresa`** (antes fallaba a medias al crear la versión).

- **Conectores del marketplace con código y Salesforce de salida (09-12-2026, PENDIENTE 42, segunda parte; migración
  279).** Vuelven al catálogo `sap_s4`, `netsuite`, `workday`, `bamboohr`, `greenhouse`, `azure_devops` y
  `google_workspace`, ahora programados de verdad (solo entrada) y certificados. Salesforce hace `outbound` y
  `bidirectional` de verdad: **escribe en el Salesforce del cliente** (actualiza y, si `crear_en_salesforce` = «sí», crea
  oportunidades). Por eso la migración pone en `inbound` las instalaciones ya hechas de Salesforce y de los 7 (antes
  nacían `bidirectional` por defecto sin que nadie lo eligiera y solo traían datos): la salida tiene que elegirla una
  persona en **Enterprise › Mercado de conectores**. Nueva tarea `conectores_marketplace_programados` (cada hora, minuto
  25): sincroniza según `sync_frequency` (`manual`: nunca), también Salesforce, que antes solo se sincronizaba a mano.
  Workday pasa a `auth_scheme = oauth2`. Desinstalar una instalación borra ahora lo que trajo y sus credenciales (salvo
  bloqueo legal).

- **Superadmin fuera de la web: solo con empresa elegida (09-12-2026, PENDIENTE 57).** El agente de IA en segundo plano
  y el bot de Teams de un superadmin trabajan ahora en la empresa que tenga elegida y vigente (como sus WebSockets);
  sin elección, no ven datos (antes veían y tocaban los de todas las empresas). Para usarlos, elegir empresa en la web.

- **Conectores sin código fuera del marketplace, Salesforce solo de entrada y `GET /labels` retirado (09-12-2026,
  PENDIENTE 42; migración 277).** Salen del catálogo `sap_s4`, `netsuite`, `workday`, `bamboohr`, `greenhouse`,
  `azure_devops` y `google_workspace`: no tenían código (cinco iban marcados como certificados). La migración los
  desactiva en las bases ya sembradas; lo que una empresa hubiera instalado de ellos se queda como estaba (nunca hizo
  nada). Sincronizar o instalar Salesforce con `outbound` o `bidirectional` da ahora **422** (antes se aceptaba y no
  hacía nada; la salida no existe); sin sentido, se instala `inbound`. `GET /api/v1/labels` respondía 501 y nadie lo
  usaba: ahora **404**.

- **Rutas, tarea y redirecciones de compatibilidad retiradas (08-12-2026, PENDIENTE 33).** Las rutas `deprecated`
  avisadas desde el 30-11-2026 ya responden **404**: `/api/v1/automation-workflows/*`, `/api/v1/ai-modules/*`,
  `/api/v1/ai-chat/ai/*`, `/api/v1/advanced-config/task-types*`, `/rate-tables*` (entradas), `/vacation-policies*`,
  `/api/v1/bookings/sla-schedules*`, `GET /api/v1/bi/gdpr/consent?user_id=`, `PATCH /api/v1/bi/gdpr/dsr/{id}`,
  `GET /api/v1/sd/change(s)/rollout-plans`, `GET /api/v1/sd/incidents/assign/stats`, las 14 de
  `/api/v1/certificaciones/{auditorias,hallazgos,acciones}` y `POST /api/v1/analytics/ask`. Medido: 0 llamadas en el
  frontend, el portal, scripts, ops, deploy, e2e, docs de integraciones y el MCP. Una integración externa que aún
  las llame debe pasar a la ruta vigente de [docs/integraciones/RUTAS_OBSOLETAS.md](docs/integraciones/RUTAS_OBSOLETAS.md).
  También se retiran la tarea `app.worker.bi_scheduled_delivery_run` (mensajes viejos en cola con ese nombre se
  descartan: las entregas las hace `run_scheduled_reports`) y las redirecciones `/report-builder` y `/data-explorer`
  (los marcadores viejos dan la página de «no encontrado»: usar `/informes` y `/preguntar`).

- **Microsoft 365 / Graph con los `AZURE_*` del `.env` (desde el 23-11-2026, auditoría 03 A-MP3).** Una empresa
  sin credencial propia de «Microsoft 365 / Graph» ya **no** usa los `AZURE_TENANT_ID` / `AZURE_CLIENT_ID` /
  `AZURE_CLIENT_SECRET` de la plataforma: el token de aplicación de esa app llega a todos los buzones, equipos y
  sitios de su tenant, y en una instalación con varias empresas una lo usaría sobre los datos de otra. **Al
  actualizar, esa empresa se queda sin Graph** (correo entrante por Graph, Teams, SharePoint, calendario, uso de
  M365) hasta que: (a) guarde su propia aplicación de Azure en **Integraciones › Microsoft 365 / Graph**, o (b) en una
  instalación de **una sola empresa** (o si ese tenant es el del propio operador), el operador ponga
  `M365_PLATFORM_CREDENTIALS_ENABLED=true` en el `.env`. `GET /api/v1/m365/status` dice qué credencial se usa
  (`credential_source`: `empresa` o `plataforma`). Detalle: [docs/seguridad/entrada_y_salida.md](docs/seguridad/entrada_y_salida.md).

## Pruebas de extremo a extremo al día y setup en entorno limpio (PENDIENTE 48, 09-12-2026; sin migración)

- **Setup: el error real cuando la base no arranca.** Si `docker compose up postgres` fallaba (por ejemplo, Docker Hub
  respondiendo `429 Too Many Requests` a descargas anónimas), el setup decía «La base de datos no arranca» con un log
  vacío. Ahora enseña el error de compose y la salida (`docker login` o un espejo `registry-mirrors`; DESPLIEGUE §G).
- **Setup: paquetes opcionales de la imagen desde el `.env`.** `CON_MEDIOS`, `CON_OFIMATICA`, `CON_OCR` y
  `CON_EXTRAS_DOCUMENTOS` (vacío = 1, de serie) llegan a la construcción (`docker-compose.yml`, `args`). Antes el setup
  ignoraba el `.env` y no había forma de pedir una imagen ligera. DESPLIEGUE §F.7 corregido (`CON_OCR` es `1` de serie).
- **Instalación nueva: las métricas daban 500 en los cuadros de mando.** Una base nueva se crea desde los modelos y se
  marca en la cabeza (`scripts/migrar.py`), así que no corrían las migraciones que crean las vistas `ana_v_*` del motor
  analítico (215/235/237/239). Resultado: `POST /analitica/metricas/*/consultar` respondía 500 («relation
  "ana_v_imputaciones" does not exist») en Mi día, Salud del portfolio, Soporte, Finanzas y Equipo. Ahora la base nueva
  crea las vistas y, en una instalación ya creada así, la migración las recupera sola («Vistas analíticas recuperadas»;
  medido en Docker: 13 faltaban). Tests en `tests/test_migrar_base_nueva_vistas.py`.
- **`<html lang>` sigue al idioma de la interfaz.** Se quedaba en el `es` del `index.html` aunque se trabajase en inglés
  o chino (lectores de pantalla con la voz equivocada; WCAG 3.1.1). Vitest `htmlLangSigueAlIdioma.test.tsx`.
- **La siembra anunciaba una contraseña de `admin` que no entraba.** `admin` es el superadmin y entra con
  `SUPERADMIN_PASSWORD` (la siembra la re-afirma); el resumen decía `admin / <DEFAULT_USER_PASSWORD>` (401). Ahora remite
  a `SUPERADMIN_PASSWORD`. Igual en `scripts/smoke_check.py` y en `tests_e2e/conftest.py` (respaldo de `ADMIN_PASS`).
- **Adjuntos del chat con varios workers: 404 en ~3 de cada 4 descargas.** Los enlaces firmados de colaboración
  (`/collaboration/files/by-token/…`) guardaban el token en memoria del proceso; Docker arranca la API con
  `--workers 4` y el worker que atendía la descarga no lo conocía. Ahora el token es autocontenido (Fernet: cifrado y
  autenticado con una clave derivada de `SECRET_KEY`, con clave, modo y caducidad): vale en cualquier worker o réplica y
  no revela la ruta interna. Se retiran la caché en memoria, su purga diaria y el ajuste `COLLAB_SIGNED_MAX_ENTRIES`.
- **Crear un flujo de aprobación daba 500.** Configuración › Flujos de aprobación manda `chain_on_approval_workflow_id: ""`
  cuando no se encadena y eso violaba la clave foránea. Vacío = sin encadenar; un flujo inexistente, de otra empresa o
  el propio, 404 `no_encontrado`. Test en `tests/test_approvals.py`.
- **Añadir un paso de aprobación sin recordatorio daba 422.** El formulario manda `reminder_hours: ""`; ahora vacío =
  sin recordatorio (como los demás campos opcionales del paso). Test en `tests/test_approvals.py`.
- **Barra superior a 1280 px: la ruta se pintaba debajo del buscador.** Con poco hueco, la ruta (migas) partía en líneas
  y se solapaba con el buscador. Ahora no se parte y el último tramo se recorta con puntos suspensivos
  (`Breadcrumbs.css`).
- **E2E al día (`tests_e2e/`, documentado en `tests_e2e/README.md`).** Login con los ids actuales (el selector genérico
  rellenaba el campo trampa anti-bots), sesión por cookies + CSRF (el `Bearer` daba 401), contraseña del superadmin,
  rutas de `App.tsx` y menú real (leían `App.jsx`/`Layout.jsx`, que ya no existen: no recorrían nada), vigilante común
  de consola y 4xx/5xx en cada pantalla, textos desde los diccionarios, y E2E nuevos de Auditorías, Certificaciones,
  Gestor documental, Preguntar a los datos, Actualizaciones, Almacenamiento por empresa, IA en PIR y Del ticket al PR
  con recorrido en es/en/zh y tema claro/oscuro. La regla de nombre accesible del test WCAG buscaba un `*` literal.
  Resultado medido: primera pasada 3 pasados, 3 fallados y 32 errores; última, 57 de 57 en 11 min 44 s. Los E2E van sin
  service worker: con `sw.js`, tras ~120 navegaciones la siguiente se quedaba 30 s sin respuesta (3 de 3; resuelto en el
  punto 55 [A5]). Un login de los tests que recibe 429 (límite de intentos) espera `Retry-After` y reintenta una vez.
- **Siembra demo: resumen de chats legible.** Una segunda siembra imprimía cuatro `False` que parecían un fallo; solo
  significaban «ya existía» (la siembra es idempotente). Ahora: «interno: ya existía, portal: …».

## «Del ticket al PR» detrás de un proxy con inspección TLS y en un anfitrión Docker dedicado (PENDIENTE 44 y 46, 09-12-2026; sin migración)

- **Proxy corporativo con inspección TLS (44).** Medido: el cliente HTTP con guardia de salidas ignoraba `HTTPS_PROXY`
  (httpx no aplica los proxies del entorno con un transporte propio); ahora los monta con el mismo transporte vigilado.
  El agente sale por el proxy corporativo (`TICKET_PR_UPSTREAM_PROXY`: squid reenvía, nunca directo) y confía en su CA
  con `TICKET_PR_EXTRA_CA_FILE` (PEM completo en un volumen de solo lectura). Sin la CA, la ejecución falla con
  **`ticket_pr_tls_no_confiable`** y dónde (`paso`: el host de Git o `agente`), en vez de «error interno»; PEM no
  válido: `ticket_pr_ca_no_valida`. Probado de punta a punta con mitmproxy + GitLab CE en Docker: sin CA falla con
  el código; con CA sale el MR (3/3). El paso de IA, con dobles del modelo y de la CLI de OpenCode (sin
  credenciales; DECISIONES §8).
- **Anfitrión Docker dedicado y aislado (46).** `TICKET_PR_DOCKER_HOST` (+ `_TLS_VERIFY`, `_CERT_PATH`,
  `_HOST_REQUIRED`): los agentes van a un demonio propio por TLS mutuo; el worker y la API no reciben el socket.
  `deploy/docker-compose.agentes.yml` (perfil `agentes`): demonio aparte, fuera de la red de la aplicación, con límites
  propios. Salud del anfitrión en la prueba de conexión (Configuración › Del ticket al PR › Probar). Limpieza de restos
  de un worker caído en la sincronización periódica (`TICKET_PR_ORPHAN_MAX_AGE_MIN`). Probado en Docker (4/4): el
  agente no llega a postgres ni a redis, sale solo a lo permitido, sin privilegios, raíz de solo lectura, límites
  aplicados, tiempo máximo y sin restos.
- **Fallo corregido**: el proxy squid de la lista blanca moría al arrancar (con `SETUID/SETGID` bajaba a `proxy` y no
  podía reabrir `/dev/stdout`): el agente se quedaba sin salida. Ahora arranca ya como `proxy`, sin capacidades y con
  la raíz de solo lectura; además deniega las redes privadas (salvo `OUTBOUND_PRIVATE_HOSTS_ALLOWED`).
- Docs: [TICKET_A_PR.md](docs/integraciones/TICKET_A_PR.md) §14 y §15, [DESPLIEGUE.md](docs/DESPLIEGUE.md) §J,
  [BPM.md](docs/BPM.md) §10, [INVENTARIO_GRC_BPM.md](docs/INVENTARIO_GRC_BPM.md) §7.10, 9 ajustes en
  [REFERENCIA_DE_AJUSTES.md](docs/REFERENCIA_DE_AJUSTES.md). Tests: `tests/test_ticket_a_pr_proxy_y_anfitrion.py`,
  `tests/docker/test_ticket_a_pr_proxy_tls_docker.py`, `tests/docker/test_anfitrion_agentes_docker.py`.

## Docker: aviso de actualizaciones sin 500 y construcción con red mala (09-12-2026; sin migración)

- **Aviso de versión daba 500 en cada pantalla en Docker** (`GET /api/v1/plataforma/actualizaciones/aviso`,
  `PermissionError` en `/app/backups/actualizaciones`): la carpeta de trabajo de las actualizaciones no se montaba y la
  imagen la tiene de solo lectura. Ahora `docker-compose.yml` monta `./backups/actualizaciones` en la API (la misma que
  usa el ejecutor del anfitrión) y `scripts/docker_stack.py` la crea y le da el dueño correcto. Además, si la carpeta
  falla, el aviso responde igualmente y lo deja en el log. Tests en `tests/test_actualizaciones_pendiente53.py`.
- `frontend/.npmrc`: más reintentos y margen para `npm ci` (la imagen web no se construía con una red lenta).
- Al actualizar: `setup start` recrea la API con el montaje nuevo; no hay que hacer nada más.

## Pruebas de intrusión automáticas con ZAP y nuclei en Docker (PENDIENTE 54, 09-12-2026; sin migración)

- **`setup pruebas-intrusion <url>`** (`setup.sh` y `setup.bat`; `scripts/pruebas_intrusion.py`,
  [docs/seguridad/pruebas_de_intrusion.md](docs/seguridad/pruebas_de_intrusion.md)): nuclei con 8 plantillas propias
  del producto (`scripts/intrusion/nuclei/`: cabeceras, documentación y métricas abiertas, ficheros sensibles, CORS,
  JWT sin firma, credenciales de ejemplo, errores con traza, cookies) y las oficiales si se dan
  (`INTRUSION_PLANTILLAS_NUCLEI`), ZAP pasivo y **ZAP activo sobre todo el OpenAPI** (generado desde el código porque
  en producción no se publica). Informe con recuento por gravedad y huella en `informes/intrusion/` (fuera de git);
  sale con 1 desde `INTRUSION_FALLA_DESDE` (alta). Los hallazgos de media en adelante se abren como CAPA.
- Ejecutado aquí contra la API en modo producción: nuclei 0 hallazgos; ZAP activo sobre 3 349 URL (15 min) 0 críticas
  y 0 altas, 3 medias de la CSP global (`form-action`, `ws:`/`wss:`, `style-src 'unsafe-inline'`) y 2 bajas, como CAPA. Certificación
  `pruebas-intrusion` implementada (decisión del usuario: automáticas en lugar de un tercero); BPM `pentest_automatico`
  (es/en/zh).

## Prueba de recuperación ante desastres con acta medida (PENDIENTE 54, 09-12-2026; sin migración)

- **`setup prueba-recuperacion [<copia>]`** (`setup.sh` y `setup.bat`; `scripts/prueba_recuperacion.py`,
  [docs/seguridad/plan_de_dr.md](docs/seguridad/plan_de_dr.md)): restaura la última copia de `setup backup` en un
  PostgreSQL y unos volúmenes **desechables** (nunca toca la base ni los volúmenes del usuario y los borra al acabar),
  comprueba la revisión de Alembic, las tablas y filas, los ficheros y bytes y la **cadena HMAC de auditoría** de cada
  empresa, mide **RTO** (restauración completa y comprobada) y **RPO** (antigüedad de la copia) frente a
  `DR_RTO_OBJETIVO_MIN` (60) y `DR_RPO_OBJETIVO_HORAS` (24) y deja el acta JSON + Markdown con su SHA-256 en
  `backups/actas-dr/` como evidencia del control `preparacion-tic-continuidad`. Sale con 1 si no es apta.
- Probado de verdad en Docker (`tests/docker/test_recuperacion_dr_docker.py`, 2/2): origen con el esquema real, una
  empresa, 25 entradas encadenadas y 2 ficheros; copia; **borrado del origen**; restauración en limpio: apta, RTO
  0,163 min, 585 tablas idénticas fila a fila, ficheros iguales y cadena sin roturas; una copia alterada no se restaura.
- Certificación: `recuperacion-desastres` pasa a implementada (el acta anual de producción es del operador). BPM:
  proceso `dr_drill` (es/en/zh).

## Certificar contecflow: elevación temporal, clasificación, cifrado con KMS, cierre de periodos, zonas y conductos (PENDIENTE 54, 09-12-2026; migraciones 288-289)

- **Elevación temporal de privilegios (JIT)** ([docs/seguridad/elevacion_temporal.md](docs/seguridad/elevacion_temporal.md)):
  Configuración › Seguridad › Elevación temporal. Se piden capacidades concretas que el rol no da, con motivo y minutos;
  aprueba otra persona con `pam.aprobar` (quien pide no aprueba; `pam.*` y las de plataforma nunca se elevan); la
  ventana caduca sola (tarea `pam-caducar` cada 5 min, y fuera de la ventana nunca cuenta) y **cada petición atendida
  con una capacidad elevada, lecturas incluidas, deja `ELEVATED_ACCESS`** en la cadena de auditoría con el código de la
  elevación; lo que se audite en esa petición lleva `elevation` en sus metadatos. `/auth/me` devuelve las capacidades
  del rol más las elevadas. API `/api/v1/pam/elevaciones` (códigos `ELV-0001`). Ajustes `PAM_*` (grupo `certificacion`).
- **Cifrado en reposo con KMS por empresa** ([docs/seguridad/cifrado_en_reposo.md](docs/seguridad/cifrado_en_reposo.md)):
  Configuración › Seguridad › Cifrado en reposo. Clave de datos por empresa envuelta por su KMS (`local` con
  `KMS_LOCAL_MASTER_KEY` del `.env` —setup la genera si falta—, AWS KMS, Azure Key Vault o Google Cloud KMS; se
  conectan otros con `proveedores.registrar`). Los secretos de integraciones de la empresa se guardan en sobre
  (`env1:`) y los ficheros del almacén local con cabecera `CFENV1` (AES-256-GCM, empresa y versión como dato
  asociado); en S3 manda el cifrado del servidor de PENDIENTE 52 (`AWS_S3_SSE` o el de la empresa). Rotación (la versión anterior queda retirada y
  sigue descifrando), recifrado de secretos, comprobación con el KMS e **informe firmado Ed25519** verificable sin
  acceso al sistema. Probado con un KMS doble; **la prueba con un KMS real la hace el usuario**.
- **Clasificación de la información y prototipos** ([docs/seguridad/clasificacion_de_la_informacion.md](docs/seguridad/clasificacion_de_la_informacion.md)):
  catálogo de niveles por empresa encima de D6 (Configuración › Seguridad › Clasificación): los cuatro de D6 se
  personalizan y se añaden niveles propios con su base. Proyectos y tickets llevan nivel con **marca visible** (kit
  `MarcaDeClasificacion`) y selector para `clasificacion.asignar`; la exportación de proyectos deja fuera lo no
  exportable o por encima de `CLASIFICACION_MAX_EXPORTACION` y lleva la columna «Clasificación»; la IA del ticket sigue
  la regla D6 (409 `clasificacion_impide_ia` sin IA local); cada lectura de algo de prototipo deja `READ_PROTOTYPE`.
- **Cierre de periodos común** ([docs/CIERRE_DE_PERIODOS.md](docs/CIERRE_DE_PERIODOS.md)): Configuración › Finanzas ›
  Cierre de periodos. Se cierra un mes por ámbito (imputaciones, gastos, facturas, ingresos) y desde entonces nada de
  ese mes se crea, cambia ni borra por el ORM, venga de donde venga (409 `periodo_cerrado`; de una factura solo el
  cobro, `CIERRE_FACTURAS_CAMPOS_LIBRES`). Reabrir se pide con motivo (`RPE-0001`) y lo aprueba otra persona con
  `cierre.aprobar` (SoD); sin decidir caduca (tarea `cierre-caducar`).
- **Zonas y conductos en la CMDB (IEC 62443-3-2)** ([docs/CMDB_ZONAS_Y_CONDUCTOS.md](docs/CMDB_ZONAS_Y_CONDUCTOS.md)):
  pestaña CMDB › Zonas y conductos. Zonas con SL objetivo y alcanzado por requisito fundamental (FR1-FR7) y su brecha,
  conductos entre zonas con protocolos y cifrado, y cada CI en su zona. API `/api/v1/cmdb/zonas` (`cmdb.zonas`).
- **Modelado de amenazas y plan de intrusión**: [docs/seguridad/modelado_de_amenazas.md](docs/seguridad/modelado_de_amenazas.md)
  (contexto del producto, flujos y fronteras de confianza, 24 amenazas STRIDE con su mitigación y estado, revisión de
  diseño en los cambios grandes) y [docs/seguridad/plan_de_pruebas_de_intrusion.md](docs/seguridad/plan_de_pruebas_de_intrusion.md)
  (alcance, reglas y lista de comprobación para el tercero; **la ejecución es del usuario**).
- Migración **289** (cuelga de 300, la del 45): `periodos_cerrados`, `reaperturas_de_periodo`, `cmdb_zonas`, `cmdb_conductos` y
  `sd_configuration_items.zona_id`; ida y vuelta probada en SQLite.
- Migración **288** (cuelga de 287): `pam_elevaciones`, `niveles_de_clasificacion`, `claves_de_cifrado` (empresa NOT
  NULL, RLS) y `clasificacion` en `projects` y `sd_tickets`; ida y vuelta probada en SQLite.
- BPM: procesos `pam_elevacion`, `information_classification`, `encryption_key_rotation`, `period_close` y
  `cmdb_zones_conduits` (es/en/zh).

## Integraciones probadas sin credenciales: emuladores en Docker y dobles fieles (PENDIENTE 47, 09-12-2026; sin migración)

Sin cuentas de proveedores ([DECISIONES §8](docs/DECISIONES.md)), cada integración se prueba con un emulador en Docker
cuando lo hay (`tests/docker/`, marca `docker`; guía en `tests/docker/README.md`) y, si no, con dobles fieles y el
código listo para meter la credencial. Tabla medida en
[docs/integraciones/INTEGRACIONES_SIN_CREDENCIALES.md](docs/integraciones/INTEGRACIONES_SIN_CREDENCIALES.md).

- **Alertmanager.** La entrada de alertas acepta también `Authorization: Bearer <token>`, que es lo que Alertmanager
  manda con `http_config.authorization`, sin cabeceras a medida. `X-Contecflow-Event-Token` sigue valiendo igual. Si
  el webhook trae una `version` distinta de `"4"`, queda en el log. Se ha probado contra un Alertmanager v0.27.0 real:
  alerta disparada, notificación con el token, la misma clave por `fingerprint` y el paso a `resolved`.
- **Buzón IMAP del service desk.** Probado contra GreenMail. Si la carpeta configurada no existe, la lectura y la
  prueba de conexión fallan en el `SELECT` con «IMAP select». Antes se seguía adelante y el error salía después, sin
  decir por qué.
- **Escaneo por SSH.** Probado contra OpenSSH en Docker: inventario, `known_hosts`, clave de equipo rechazada y
  contraseña mala. Si la conexión falla, se cierra el cliente (antes su hilo quedaba vivo).
- **Descubrimiento de Kubernetes de la CMDB.** Probado contra k3s. Cada empresa usa su propio cliente: antes se
  cambiaba la configuración global del paquete `kubernetes`, y dos descubrimientos a la vez podían cruzarse. Ahora
  pagina con `limit`/`continue` (`CONECTOR_TAM_PAGINA`, con tope `CONECTOR_MAX_PAGINAS`). Hay una ruta nueva,
  `POST /sd/cmdb/discovery/providers/{id}/test` (`cmdb.administrar`), que prueba la conexión sin guardar nada:
  Kubernetes y las conexiones de escaneo. Para los demás tipos responde `cmdb_discovery_sin_prueba`. `kubernetes`
  pasa a `requirements.txt`.
- **Reintentos comunes ante los límites de los proveedores** (`app/core/reintentos_http.py`). Se reintenta ante
  429, 502, 503, 504 y fallos de red, respetando `Retry-After` en segundos o como fecha. Se usan los ajustes que ya
  existían, `CONECTOR_REINTENTOS` y `CONECTOR_ESPERA_MAXIMA_SEGUNDOS`. Lo usan NVD, OSV, EPSS, KEV, GitHub
  Advisories, BCE y OpenExchangeRates.
- **NVD.** Hay una pausa entre peticiones que respeta el límite público: `NVD_PAUSA_SIN_CLAVE_SEGUNDOS`, de 6 s, y
  `NVD_PAUSA_CON_CLAVE_SEGUNDOS`, de 0,6 s. `max_queries` corta ya toda la sincronización; antes seguía con el
  siguiente producto.
- **OSV.** Sigue el `next_page_token` de cada paquete; antes solo leía la primera página.
- **Tipos de cambio.** Las URL del BCE (`TIPOS_BCE_URL`) y de OpenExchangeRates (`OPEN_EXCHANGE_RATES_URL`) salen de
  ajustes. Un error de OpenExchangeRates da ahora el código del proveedor (`invalid_app_id`,
  `not_allowed_on_this_plan`…) y no el texto de la excepción. La fecha del tipo es la del `timestamp` de la respuesta
  (antes era la de hoy).
- **Pruebas contra las APIs públicas** (`pytest -m red_publica`): BCE, NVD, OSV, EPSS y KEV. Sin internet se saltan.
- **Xero y QuickBooks.** Los dos rotan el refresh token cada vez que se renueva el acceso. Ahora el token nuevo se
  guarda cifrado al momento y queda en la cadena de auditoría. Antes Xero lo perdía, y QuickBooks ni siquiera
  renovaba: el acceso caducaba a la hora. La URL de renovación de QuickBooks es el ajuste `QB_TOKEN_URL`. Los dos
  respetan el 429 con `Retry-After`. Los contactos de Xero se leen por páginas; antes solo llegaba la primera. El
  filtro de clientes usa ahora la sintaxis de Xero, `IsCustomer==true`.
- **SMS por Twilio con la cuenta de cada empresa.** Los avisos de guardia, los acuses de los SMS entrantes y las
  notificaciones de tickets salen ahora con la credencial de Twilio de la empresa (Ajustes > Credenciales). Antes
  salían siempre con la cuenta y el número del `.env`. Si la empresa no la tiene completa, se usa la de la
  plataforma, como hasta ahora.
- **Microsoft Graph.** Respeta el 429 con `Retry-After`. El calendario y las tareas de Planner se leen ya enteros,
  siguiendo `@odata.nextLink`; antes llegaban solo los 50 primeros eventos y la primera página de tareas.
- **Jira.** El cliente reintenta el 429 de Jira Cloud respetando `Retry-After`; antes fallaba al primero.
- **Qualys y Tenable.** La prueba de conexión es ahora una llamada ligera de solo lectura: `host list` de un equipo
  en Qualys y `GET /session` en Tenable. Antes Qualys fallaba con más de 1000 equipos y Tenable lanzaba una
  exportación real. Las APIs de vulnerabilidades de terceros (Qualys, Tenable, Defender, Trend y Rapid7) reintentan el
  429 y el 503, y en Qualys también el 409 de concurrencia.
- **Whisper local.** Con `whisper-cli` de whisper.cpp se le pasan ahora sus propias opciones; antes recibía las del
  CLI de Python y fallaba. El tiempo máximo es el ajuste `WHISPER_LOCAL_TIMEOUT_SEGUNDOS` (antes, 300 s fijos). Un
  servidor Whisper con la API de OpenAI se usa con el proveedor `openai` y `OPENAI_API_URL`; está en
  `tests/docker`, perfil `stt`.
- **Reuniones.** Los conectores de Teams, Zoom y Meet y los bots de Recall reintentan el 429 con `Retry-After`. Teams
  lee el calendario entero siguiendo `@odata.nextLink`; antes llegaban como mucho 50 eventos.
- **Voz a texto (STT) probada contra whisper.cpp real en Docker** (agente W2; completa lo de «Whisper local»). El servicio `whisper` del compose de
  pruebas pasa a ser `whisper-server` de whisper.cpp con la ruta de OpenAI y el modelo tiny. Arreglos: un audio
  ilegible ya no se toma por «audio sin habla» (whisper.cpp responde 200 con `error`; ahora es «no se pudo
  transcribir», 422); una respuesta que no es JSON (un proxy con HTML) ya no corta la cadena de proveedores de
  reserva; el texto de error del proveedor ya no llega a la pantalla (va al log); 429 y 503 con `Retry-After` se
  reintentan (reintentos comunes) en el STT `ia`, el `openai` y el servidor local de la base de conocimiento. La base de
  conocimiento también usa ahora las opciones y el JSON de `whisper-cli`. whisper.cpp se detecta por el nombre del binario o con el ajuste
  nuevo `WHISPER_LOCAL_TIPO`; el tiempo máximo es `WHISPER_LOCAL_TIMEOUT_SEGUNDOS`.
- **Descubrimiento de vSphere probado contra vcsim** (el simulador de vCenter de VMware, en Docker; agente W2). Antes
  no salía ninguna máquina contra vcsim (leer `runtime` entero falla en el cliente) y, contra un vCenter real, se
  hacían varias llamadas por máquina y la sesión quedaba abierta si algo fallaba. Ahora se piden solo las propiedades
  que se usan con el `PropertyCollector`, **por páginas** (`CONECTOR_TAM_PAGINA`, tope `CONECTOR_MAX_PAGINAS`), las
  plantillas no cuentan como máquinas y la sesión se cierra siempre. El certificado del vCenter se puede verificar con
  la CA de la empresa (`ca_cert` en la conexión, guardada cifrada) en vez de desactivar la verificación. La prueba de
  conexión (`POST /sd/cmdb/discovery/providers/{id}/test`) vale ya para vSphere. `pyvmomi` entra en
  `requirements.txt`. En el CI de un host, `cpu_model` es ahora el modelo de CPU (antes, los hercios).
- **Descubrimiento de GCP probado con el SDK real contra un doble HTTP fiel** (agente W2; no hay emulador de Compute
  Engine). El 429 de Google se reintenta (antes el SDK solo reintentaba el 503 y el descubrimiento fallaba entero), con
  `CONECTOR_REINTENTOS` y `CONECTOR_ESPERA_MAXIMA_SEGUNDOS`; las páginas son de `CONECTOR_TAM_PAGINA`; la credencial
  pide solo el alcance de lectura (`compute.readonly`); hay prueba de conexión (una instancia); `api_endpoint`
  opcional para un endpoint privado. `google-cloud-compute` entra en `requirements.txt`.
- **Descubrimiento de Azure probado con el SDK real contra un doble HTTPS fiel** (agente W2; no hay emulador de
  Azure Resource Manager). El estado de encendido ya no cuesta una llamada por máquina: con la suscripción entera se
  pide una vez `statusOnly=true` (con un grupo de recursos se sigue pidiendo por máquina, porque esa lista no lo
  admite). Reintentos de 429/5xx con `Retry-After` con los ajustes comunes; cliente y credencial se cierran siempre;
  un id raro ya no rompe el inventario. Prueba de conexión nueva. `authority` y `resource_manager_url` opcionales para
  nubes soberanas o Azure Stack (una autoridad propia va sin el descubrimiento de instancia de MSAL).
  `azure-identity` y `azure-mgmt-compute` entran en `requirements.txt`.

## «Del ticket al PR» con GitLab completo y repositorios grandes (PENDIENTE 45, 09-12-2026; migración 300)

Detalle: [docs/integraciones/TICKET_A_PR.md](docs/integraciones/TICKET_A_PR.md) §13. Sin avisos: la migración solo
añade tres columnas opcionales y todo lo nuevo está apagado hasta que se configura.

- **Una sola interfaz de proveedor de repositorio.** GitHub y GitLab comparten la petición, los errores con su código,
  la descarga, la CI y los comentarios; cada uno solo pone sus rutas y cabeceras. GitLab: MR en borrador («Draft:»),
  estado `contecflow/cab` como pipeline externa, token de proyecto cifrado por empresa y URL de instancia configurable
  (gitlab.com o autoalojado, también bajo una subruta). **Comprobado contra GitLab CE 17.11.7 en Docker**: con el
  borrador y el estado pendiente, «Pipelines must succeed» no deja fusionar; con el CAB aprobado, sí (lo hace una
  persona).
- **Estado de la CI** del commit del PR/MR (`ci_state`, sin contar el propio `contecflow/cab`) en el panel del ticket,
  y la **decisión del CAB como comentario** en el PR/MR (también al cancelar).
- **Webhooks entrantes**: los de la integración Git (`/api/v1/git/webhooks/{github|gitlab}/{empresa}`, con el secreto
  de cada empresa) llevan al momento el MR/PR fusionado o cerrado y el estado de la pipeline a sus ejecuciones. Sin
  rutas nuevas.
- **Repositorios grandes: clonado parcial** (`--filter=blob:none`, sin historia, y solo las rutas que diga cada
  repositorio), con tamaño y tiempo máximos configurables (`TICKET_PR_DOWNLOAD_MODE`, `TICKET_PR_CLONE_TIMEOUT_S`;
  por empresa en Configuración › Del ticket al PR y por repositorio). Medido con un repositorio generado (2 000
  ficheros y 24 MB de binarios con historia): archivo completo 24,1 MB; clonado parcial con rutas 0,54 MB (45 veces
  menos). La credencial va en una cabecera por variables de configuración de git, nunca en la URL ni en los argumentos.
- **Pruebas con Docker para la máquina del usuario**: `tests/docker/docker-compose.gitlab.yml` (GitLab CE),
  `tests/docker/preparar_gitlab.sh` y `pytest -m docker` (guía en `tests/docker/README.md`).

## Rendimiento con volumen real: relaciones que cargaban de más y lecturas de auditoría (PENDIENTE 60, 09-12-2026; migración 287)

Medido en PostgreSQL 16 con datos de volumen reproducibles (`scripts/datos_de_volumen.py`: tres empresas, 3 500
tareas, 52 500 imputaciones, 700 documentos, 105 000 filas de auditoría; semilla fija). Respuestas comparadas antes y
después sin campos volátiles: idénticas, y cada empresa solo ve lo suyo. Cifras en
[docs/propuestas/RENDIMIENTO.md](docs/propuestas/RENDIMIENTO.md#resultado-del-punto-60-09-12-2026-casos-6-y-10); tope
de consultas en `tests/test_rendimiento_punto_60.py`.

- **Proyectos (caso 6).** Leer un proyecto ya no carga en cascada todas sus tareas con imputaciones y comentarios
  (las fases las traían y nadie las usaba): el listado pasa de 36 227 a 227 objetos y de 730 a 78 ms.
- **Tareas e imputaciones (caso 6).** Las personas de un listado llegan con sus empresas en lote (antes, dos consultas
  por persona) y las horas reales se suman en una consulta de dos columnas (antes, todas las imputaciones de cada
  tarea): tareas 64 → 19 consultas; imputaciones 68 → 21 y 4 327 → 339 objetos.
- **Documentos (caso 6).** La marca de agua recalculaba el mapa de carpetas por documento: el listado pasa de 443 a
  20 consultas y de 1,8 s a 85 ms.
- **Auditoría (caso 10).** Estadísticas contadas en SQL (un año: 3,3 s → 94 ms); la exportación firmada verifica y
  exporta en una sola pasada por columnas (5,6 → 2,3 s); la verificación ya no ordena en disco. Migración 287: índice
  por empresa, recurso y fecha para las lecturas por recurso (recuento 5,1 → 0,4 ms).

## La IA propone respuestas en la PIR y en auditorías (PENDIENTE 49, 09-12-2026; migración 281)

- **Dónde**: en la ficha de la PIR («Proponer respuestas con IA», quien puede editarla) y en la ejecución de una
  auditoría (el auditor que la ejecuta). **Nunca** en evaluaciones de desempeño, actas ni formularios públicos: el
  servidor lo bloquea (403 `frm_ia_prohibida`) y un vigilante comprueba que ningún otro módulo usa el servicio.
- **Siempre propuesta**: se propone solo lo que falta, validado con la evaluación común; la persona acepta (tal cual o
  editando) o descarta cada respuesta y guarda por la ruta de siempre. La cadena de auditoría guarda qué propuso la IA
  y qué se aceptó o editó.
- **Gobierno**: punto único `call_ai` (funciones `pir` y `auditorias` del Hub, tope de gasto, `AIUsageLog`); lo
  confidencial solo a una IA local (D6); RGPD: sin nombres de personas y fuera quien limitó el tratamiento o no
  consintió la IA.
- Rutas `POST /pir/{id}/ia/respuestas` y `POST /auditorias/{id}/ia/respuestas`; interruptor nuevo en Configuración ›
  PIR (migración 281); proceso BPM `form_ai_answers`; textos es/en/zh. Detalle: [docs/AUDITORIAS.md](docs/AUDITORIAS.md)
  §16.9 y [docs/PIR.md](docs/PIR.md) §11.

## Complejidad: refactorización de las funciones registradas (PENDIENTE 61, 09-12-2026; sin migración)

Sin cambios de comportamiento. Las 283 funciones de `app/` que superaban complejidad 10 y estaban registradas como deuda
en `tests/test_complejidad_no_empeora.py` (`CONOCIDAS`) se han reescrito con funciones auxiliares con nombre, tablas
de despacho y cláusulas de guarda (sin partir en trozos sin sentido ni esconder ramas). **`CONOCIDAS` queda vacía**:
medido con `scripts/audit_complejidad.py`, 0 funciones por encima de 10 (antes: 283, exceso 1634, máximo 56). Desde
ahora toda función nueva nace por debajo de 10. Comprobado con los tests de cada módulo y, donde cubrían poco, con
pruebas diferenciales contra la versión anterior (miles de entradas aleatorias por función, 0 diferencias). De paso:
`cmdb_software/escaneos._ssh` había subido de 12 a 13 con PENDIENTE 47 y ya está por debajo del umbral. Módulos: demanda/definicion, webhooks_entrantes/recepciones, user_service, traduccion, ticket_a_pr, tasks/scheduling+bulk, bpmn_engine, cuaderno, supresion_service, auth_service, baja_de_empresa_service, client_portal_service, horas_extra, seguridad_de_cuentas, service_desk, margen_de_proyectos y costes, alm (asignaciones, ciclo de vida, conciliación, costes, renovaciones), presupuestos (budgets, preparar, seguir), facturación e ingresos, ausencias, horario, analitica, formularios, flujos_comunes, politicas, cmdb_software/escaneos (_ssh, que había subido a 13 con PENDIENTE 47), certificaciones, settings_service, cmdb_software (formatos, avisos, catálogo, importación), alm_uso, cmdb, approval_engine, demanda, bpm/flujos, núcleo (periodo, límite de cuerpo, deps, formularios congelados, main), endpoints (ai_chat, documents, esign, resource_forecast, ws, auth_core, auth_mfa), planificador+plantillas_de_proyecto, proveedores, reuniones, pir+perf_reminder_service, db/session (aislamiento entre empresas), cmdb_software (análisis, riesgo, escaneos, gestión y resto), auditorias, mcp+lecciones, IA (agente, herramientas, voz, proveedores), RGPD (BI, CAB, BPMN), bi_etl, reservas recurrentes y clientes internos, conocimiento, documentos y documents_service, jira_service+integration_credentials_service+externos/asignaciones, enterprise_service (sso, subcontratas), explicar_acceso+entrega_de_webhooks+entrada_service.

## Redirecciones antiguas en una sola tabla (PENDIENTE 34, 09-12-2026; sin migración)

- Las redirecciones de Ajustes (19, conservan `?consulta` y `#ancla`) y las de BI con parámetro (`/bi/<sección>`,
  `/bi/project/:projectId`) pasan a la tabla única `frontend/src/rutasAntiguas.ts` (D-40); `App.tsx` las pinta todas con
  un solo componente. Mismos destinos que antes: marcadores y enlaces de correos siguen funcionando. Vigilante
  `frontend/src/__tests__/rutasAntiguas.test.ts`. Sin cambios de permisos (las que pedían sesión la siguen pidiendo),
  ni de datos, RGPD o auditoría.
## Privilegios y SoD: los 30 huecos de la revisión, cerrados (PENDIENTE 59, 09-12-2026; migración 285)

- Decisión del usuario (docs/DECISIONES.md §7): 23 lecturas sensibles con su capacidad en la firma del endpoint
  (SOC 12, ABAC 3, tarifas 3, hitos de rentabilidad, rendimiento por agente, voz 2) y el histórico 360 con
  `_can_view_subject`; 7 aprobaciones con «quien prepara no aprueba» (`exigir_que_no_sea_suyo`).
- Migración 285: `deliverables.delivered_by` y `sw_baselines.updated_by` (FK `SET NULL`, índice; ida y vuelta probada).
  Entregar, aceptar y rechazar un entregable y aprobar un análisis de causa quedan en la cadena de auditoría (antes no).
- Toda autoaprobación bloqueada deja el evento `sod_violation_detected` en la cadena aunque la empresa no tenga regla SoD
  de ese módulo (antes solo el 403).
- Pantallas: herramienta «Voz» y rendimiento por agente ocultos sin la capacidad; aceptar/rechazar/aprobar
  deshabilitado con su explicación (es/en/zh) para quien preparó; el histórico 360 del panel de campaña solo si se
  puede ver.
- Medido: lecturas sensibles abiertas 55 → 33 (todas con motivo), aprobaciones con SoD 40 → 47, **0 huecos**; vigilantes
  `tests/test_revision_de_privilegios_2026_12_09.py` y `tests/test_privilegios_cerrados_2026_12_09.py`. Detalle:
  [docs/seguridad/guardas_por_capacidad.md](docs/seguridad/guardas_por_capacidad.md) §«Revisión del 09-12-2026».

## Actualizaciones desde Configuración (PENDIENTE 53, 09-12-2026; sin migración)

- **Configuración → Sistema → Actualizaciones** (solo superadministrador de plataforma): versión instalada,
  versiones publicadas con sus notas (GitHub Releases u origen configurable, también una carpeta sin internet), plan
  **N-1** (nunca se salta una versión mayor), propuesta con motivo (y CAB si se exige), aprobación o rechazo por otra
  persona (**SoD**) e historial con cada paso. Aviso en la aplicación de versión nueva y de **obligatoria** si la
  instalación queda fuera de N-1. Textos es/en/zh, kit de diseño, solo códigos `ACT-…` y nombres en pantalla.
- **Ejecutor** (`scripts/actualizar.py`, `setup.sh|setup.bat actualizar [aplicar|vigilar|estado]`): orden firmada,
  descarga, firma SSH y SHA-256 verificados, copia previa de base y ficheros, instalación, `scripts/migrar.py`,
  reinicio (local o Docker: `docker_stack.py reconstruir`), salud y **vuelta atrás automática** si falla.
- `scripts/release.py publicar` firma ahora también `MANIFIESTO.json` (`MANIFIESTO.json.sig`) y lo verifica con
  `versiones/firmantes_permitidos`; en producción, sin firma válida se para.
- Todo en la cadena de auditoría de la plataforma (consulta, propuesta, decisión, pasos y resultado); proceso BPM
  `platform_update`. 20 ajustes `ACTUALIZACIONES_*` nuevos en `.env.example` (todos con valor por defecto).
- Arreglo: el ejecutor del anfitrión sin `VERSION` en el `.env` tomaba la 0.0.0 y la API la 23.9.3 (la orden
  aprobada no habría casado); ahora los dos toman `VERSION_DE_FABRICA`.

## Llamadas del portal: grabación y transcripción en el servidor (PENDIENTE 51, 09-12-2026; migración 286)

- **Grabar en el servidor** las llamadas de los tres chats del portal con el **egress de LiveKit de la empresa**,
  solo cuando han consentido **todos** los clientes de la ronda y ninguno tiene limitado el tratamiento (si no, 409
  `rgpd_grabacion_limitada` y no se graba nada). Apagado por defecto: `PORTAL_CHAT_RECORDING_SERVER_ENABLED`
  (Configuración › Portal › Chat del portal), con `PORTAL_CHAT_RECORDING_AUDIO_ONLY`,
  `PORTAL_CHAT_RECORDING_CLASSIFICATION` (`confidencial`), `PORTAL_CHAT_RECORDING_MAX_MB` y
  `PORTAL_CHAT_TRANSCRIPT_MAX_ATTEMPTS`.
- **Credenciales por empresa** (Integraciones › `livekit_egress`, cifradas, sin respaldo de la fila global): URL y
  pareja de la API de LiveKit (vacías: las del LiveKit de la plataforma) y el S3 intermedio donde el egress deja el
  fichero. Nada en el código.
- **Aviso firmado** de LiveKit: `POST /api/v1/webhooks/livekit-egress/{empresa}` (JWT HS256 con la pareja de la
  empresa y la huella del cuerpo; si no cuadra, 401). En LiveKit hay que apuntar los webhooks a esa URL.
- El fichero se guarda en el **gestor documental** de la empresa (módulo `grabacion_portal`: clasificación, retención y
  bloqueo legal `portal_call_server_recordings`) y se borra del intermedio. **Transcripción** con el STT de la empresa;
  lo clasificado por encima de `CONOCIMIENTO_MAX_CLASIF_EXTERNA` solo con STT local (D6).
- Retirar el consentimiento, parar o colgar para el egress. El operador ve el estado («En el servidor: grabando /
  guardada / falló», transcripción) y descarga audio y texto (`clientes.gestionar`); todos ven «Grabando».
- GRC: cada paso en la cadena de auditoría (`portal_recording.server_*`); copia RGPD con la transcripción y la huella
  del audio; supresión con el bloqueo legal por delante; retención con los días del grupo `portal_chat`. BPM: paso
  nuevo en `portal_conversation`.
- Probado con dobles de LiveKit y del STT (`tests/test_grabacion_en_servidor_p51.py`, 18 tests); la prueba con un
  LiveKit real queda para la prueba general (PENDIENTE 62). Sin avisos al actualizar: apagado por defecto y la
  migración solo crea una tabla. Detalle: [docs/portal/CHAT_DEL_PORTAL.md](docs/portal/CHAT_DEL_PORTAL.md) §12.1.
## Almacenamiento S3 por empresa (PENDIENTE 52, 09-12-2026; migración 284)

- **Configuración › Empresa › Almacenamiento** (administración de la empresa): cada empresa puede guardar sus ficheros
  en su propio S3 compatible (bucket, región, endpoint y claves en su registro de credenciales cifrado, nunca en el
  código ni en el `.env`) o seguir en el de la plataforma. Prueba de conexión de verdad (bucket, escribir cifrado, leer
  el cifrado aplicado y borrar); activarlo exige la prueba buena tras el último cambio.
- **Cifrado en reposo:** SSE-S3 (`AES256`) o SSE-KMS por empresa; la plataforma, con `AWS_S3_SSE` /
  `AWS_S3_SSE_KMS_KEY_ID` (vacío por defecto: el cifrado del bucket).
- **Migración de ficheros** entre destinos (`MIG-0001`…) en el worker, por lotes con progreso y cursor: reanudable,
  sin duplicar; lo retenido por un bloqueo legal no se toca; el origen se borra tras copiar y comprobar. Las claves
  antiguas sin empresa se renombran con ella.
- `s3_service.file_storage` pasa a enrutar por empresa (escribe en el destino activo, lee de los dos, borra en los
  dos: el borrado RGPD y la retención alcanzan al destino de la empresa). Siete subidas que no pasaban la empresa
  (correo y canales del Service Desk, actas de reuniones, cuaderno, ausencias, demanda y portal del proveedor) la pasan.
  e-firma y los canales del Service Desk ya no usan el cliente S3 global directamente.
- **Fuera** (siguen en la plataforma): adjuntos y grabaciones de los chats, audio del asistente de reuniones y copias
  de la base de las actualizaciones ([ALMACENAMIENTO.md](docs/ALMACENAMIENTO.md) §1).
- Ajustes nuevos: `AWS_S3_SSE`, `AWS_S3_SSE_KMS_KEY_ID`, `ALMACEN_CIFRADO_POR_DEFECTO`, `ALMACEN_MIGRACION_LOTE`,
  `ALMACEN_CACHE_SEGUNDOS`. Proceso BPM `storage_destination_change`. Rutas: 5 en `/settings/almacen`.

## Relevo de los puntos 35–43, 58 y 59: vigilantes al día tras cruzarse los agentes (09-12-2026; sin migración)

Medido al relevar (rama `main` en `0c50080`): los 11 puntos están hechos; al juntarse, 6 vigilantes quedaron en rojo
por cambios cruzados entre agentes. Sin cambio de comportamiento para nadie:

- **Rendimiento (41):** el filtro RGPD de la analítica y la IA (PENDIENTE 7b) suma 2 consultas fijas por lectura
  (quién está fuera del tratamiento y el ajuste de consentimiento expreso). No crecen con los datos; los 10 techos de
  `tests/test_rendimiento_punto_41.py` afectados las incluyen y `docs/propuestas/RENDIMIENTO.md` lo anota.
- **Fichas del gestor documental (40):** `registros_de_conector` (conectores del marketplace, 42) queda sin ficha con
  su motivo (copia de lo leído de un sistema externo).
- **Auditorías (37):** la prueba de la migración 274 ya no exige ser la cabeza (cuelga la 280); la de la ficha de
  Certificaciones usa las rutas de Auditorías, no las retiradas en el PENDIENTE 33.
- **Idiomas:** texto que faltaba en es/en/zh para el campo «Solicitud de demanda» del bloqueo legal.

## Documentos: IA local para lo confidencial, visión, búsqueda de imágenes, tablas de PDF y datos personales (PENDIENTE 50, 09-12-2026; migración 282)

- **IA local para lo confidencial (D6)**: una sola regla (`conocimiento/proveedores.para_clasificacion`) para toda
  llamada de IA sobre datos clasificados: hasta el tope, la IA de la empresa; por encima, solo un proveedor local con la
  capacidad pedida y su modelo. La opción local de partida es un dato del catálogo (`_locales_por_defecto` de
  `app/core/ai_models.json`: chat, visión e imagen), cambiable. El **resumen con IA** de un documento confidencial va
  ahora a la IA local (antes, 409 siempre); sin local, 409 como antes. La ficha lo explica.
- **Visión de imágenes y fotogramas** con cualquier proveedor del catálogo con visión, por el punto único de llamadas
  (tope de gasto y `AIUsageLog`); fotogramas de vídeo con ffmpeg, citables por segundo.
- **Búsqueda de imágenes** por lo que se ve: vectores de imagen locales (familia CLIP, `requirements-ml.txt`) en el
  servicio único de vectores, con el mismo filtro de permisos antes de ordenar y umbral propio; la cita dice «Imagen».
- **Tablas de PDF** fila a fila con sus columnas (`pdfplumber` opcional en `requirements-documentos.txt`, lock con
  hashes; sin él, aviso y el texto de siempre).
- **Datos personales antes de indexar**: `no`, `detectar` (defecto: se cuentan y lo que los lleva solo va a IA local) o
  `enmascarar` (el índice guarda la marca, no el dato). La ficha muestra los tipos detectados y lo hecho.
- 15 ajustes nuevos del grupo `conocimiento` en Configuración › Documentos (proveedor de visión por su nombre). Proceso
  BPM nuevo `document_image_analysis`. Migración 282: `conocimiento_indexados.analisis` y `documents.estado_indice` a
  30 caracteres (F5 escribía 23 en 20: PostgreSQL lo rechazaba). Detalle: [docs/DOCUMENTOS.md](docs/DOCUMENTOS.md) §29.

## Kit de diseño sin deuda (PENDIENTE 56, 09-12-2026; sin migración)

- **Deuda del kit a 0.** `frontend/kit-pendientes.json` pasa de 67 incumplimientos con cupo en 46 ficheros (más 1
  `modalXl` nuevo por encima del cupo) a **0** en todas sus secciones (medido con `node scripts/kit_pendientes.mjs`;
  `--comprobar` en verde). Campos con la prop `label` del kit; selectores de proyecto en `SelectorDeContexto`
  (Facturas, Conversaciones gobernadas) o dentro de su formulario (alta rápida de tarea, análisis de contratos, opciones
  del informe); interruptores dibujados a mano a `Switch`; pastillas propias a `Chip`/`Checkbox chip`; cargas a
  `Cargando`; vacíos a `EmptyState` o `Aviso`; valores en px a tokens (`--shadow-sticky`, `--shadow-nav`,
  `--hueco-boton-menu`, `--alto-control-*`); sin `size="lg"` fuera de pantallas sueltas.
- **Kit:** `Chip` con `href`/`target`, `alternable`, `ariaLabel` y `compacta`; `Checkbox`/`Radio` con `chip`;
  `GrupoDeOpciones forma="chips"`. Tests en `kitPiezasNuevas.test.tsx`; ficha en `components/ui/DESIGN_SYSTEM.md`.
- **Modales `xl`:** dejan de ser cupo de deuda; los 14 permitidos (13 de antes y el plan de auditoría de
  certificaciones) están con su motivo en `XL_PERMITIDOS` de `scripts/kit/comprobarModales.mjs`. Uno nuevo cuenta.
- **«Lo que queda» de GUIA_DE_DISENO §15 a cero:** 13 (estilo en línea: solo variables CSS, `estiloEnLineaNoVariable`
  0), 14 (`IS`/`LS` del Service Desk: 0), 15 (alias de color: 28 definiciones y 64 usos a 0) y 17 (una familia de
  texto: **Geist en todos los temas**, fuera DM Sans; fuentes en latín de 12 ficheros y 152 KB a 7 y 83 KB). Vigilante
  `src/__tests__/guiaLoQueQuedaACero.test.ts`. Cambio visible: los temas distintos del de por defecto (`freight`)
  pasan de DM Sans a Geist.

## Conectores del marketplace con código (PENDIENTE 42, 09-12-2026; migración 279)

- **7 conectores programados** (`app/services/conectores_marketplace/`): SAP S/4HANA (OData: clientes, facturas,
  asientos; básica u OAuth 2.0), NetSuite (SuiteQL: clientes, facturas, asientos; TBA u OAuth 2.0), Workday (personas
  y ausencias; OAuth 2.0 con refresh token), BambooHR (personas y ausencias aprobadas), Greenhouse (vacantes y
  candidatos), Azure DevOps (elementos de trabajo y repositorios; PAT) y Google Workspace (usuarios, eventos y
  metadatos de Drive; cuenta de servicio). Credenciales por empresa cifradas en el almacén común, prueba de conexión
  real, renovación de tokens (también los rotados), reintentos con `Retry-After`, errores con código y textos es/en/zh.
- **Lo traído** en `registros_de_conector` (con huella; se borra lo que la fuente ya no tiene, salvo bloqueo legal):
  personas casadas con su usuario por el correo; clientes de los ERP conciliados con `clients` por NIF o nombre (y
  creados si faltan, con auditoría).
- **Salesforce de salida y bidireccional**, con regla de conflictos por instalación (`salesforce`, `contecflow` o
  `mas_reciente`), renovación del token y paginación; la prueba dice si puede escribir.
- **Rutas** (`integraciones.administrar` + ABAC): `GET`/`PUT /integrations/instances/{id}/config`, `POST …/test`,
  `POST …/sync`, `GET …/records`. El listado del marketplace dice campos, entidades y sentidos de cada conector.
- **Pantalla** Enterprise › Mercado de conectores (kit de componentes): instalar, configurar (los secretos no vuelven),
  probar, sincronizar y ver lo traído (código y nombre, nunca ids).
- **RGPD**: copia y supresión por correo en la solicitud RGPD (también de quien no es usuario, p. ej. un candidato),
  retención y bloqueo legal del tipo `registros_de_conector`. Ajustes nuevos `CONECTOR_*` (direcciones públicas de las
  API y límites). Detalle: [docs/integraciones/CONECTORES_MARKETPLACE.md](docs/integraciones/CONECTORES_MARKETPLACE.md).
  Probado con dobles HTTP; la prueba con credenciales reales es el punto 47.

## Aislamiento entre empresas: lectura una a una de la línea base multitenant (PENDIENTE 57, 09-12-2026; sin migración)

- **Antes:** 2 850 consultas de la línea base estaban solo clasificadas por herramienta. Al leerlas una a una salieron:
  el reentreno predictivo que lanza el superadmin para todas las empresas corría entero sin filtro (`modo_plataforma`)
  y medía cada empresa con los tickets de sus personas (también los de otras empresas de quien tiene pertenencia en
  varias); proponer un kit de ALM o dar de baja a una persona con la ficha en otra empresa pasaba la sesión a esa otra
  empresa (leía sus kits y licencias, creaba la propuesta o la baja allí y avisaba a sus responsables); la salud SAML
  de `/auth/saml/health` listaba a un superadmin las configuraciones de todas las empresas; el programador de mensajes
  de colaboración serializaba y avisaba fuera de la empresa del mensaje; y la numeración `SUB-*` de la siembra miraba
  los códigos de todas.
- **Ahora:** los cinco cerrados con test (`tests/test_multitenant_linea_base_2026_12_09.py`, 13 casos): cada empresa del
  reentreno en `con_empresa` y filtro explícito `Ticket.organization_id`; ALM trabaja en la empresa de la sesión
  (`alm_integracion._comun.empresa_de_trabajo`); salud SAML de una sola empresa; el programador entrega cada mensaje
  entero en su empresa; numeración por empresa. Las 2 850 entradas llevan motivo `leída 09-12-2026` (función, llamador
  real y cómo se acota); `python scripts/alcance_sin_filtro.py --sin-leer` = 0 y `modo_plataforma` cuenta como raíz sin
  filtro del grafo.
- GRC: refuerza el aislamiento (ISO 27001 A.8.3, RGPD art. 32); privilegios: un gestor de ALM ya no actúa en otra
  empresa por la ficha de una persona; sin datos personales nuevos ni cambios de retención.

## Aislamiento entre empresas: revisión de la línea base multitenant (PENDIENTE 57, 09-12-2026; sin migración)

- **Antes:** la línea base de `scripts/audit_tenant_isolation.py` tenía 2 955 consultas, 1 637 sin motivo. Seis caminos
  corrían sin filtro de empresa: el informe de cumplimiento entero (`sin_filtro_de_tenant`; sus controles de horas
  extra mezclaban turnos y festivos de otras empresas); la aprobación por correo, el agente en segundo plano, el bot
  de Teams y el botón de Slack cuando quien actuaba era un superadmin (sesión en `libre`: todas las empresas); y el
  login del portal leía los proyectos de la cuenta sin empresa (uno mal enlazado de otra salía con su nombre).
- **Ahora:** los seis cerrados, con un test cada uno (`tests/test_multitenant_linea_base_2026_12_09.py`). Las 2 949
  entradas llevan motivo: 92 leídas a mano (las alcanzables desde un contexto sin filtro), 7 del punto 41 y 2 850
  clasificadas por herramienta (pendiente leerlas por módulos). Herramienta nueva: `scripts/alcance_sin_filtro.py` (grafo de llamadas
  que lista las consultas alcanzables desde un contexto sin filtro). Detalle: [docs/seguridad/multitenant.md](docs/seguridad/multitenant.md) §9.
- GRC: refuerza el aislamiento (ISO 27001 A.8.3, RGPD art. 32); sin datos personales nuevos ni cambios de retención.

## Auditorías en campo (PENDIENTE 37, 09-12-2026; migración 274)

- **Ámbitos y QR.** Nueva pestaña «Ámbitos» en Auditorías: el árbol de lo que se audita (antes solo existía en los
  tests), cada ámbito con su QR para imprimir y pegar en el sitio, y QR nuevo si se pierde la etiqueta. Leer el QR con
  la cámara (bandeja, ficha, móvil y ejecutor de fuera) abre lo que hay por hacer en ese ámbito y comprueba el sitio:
  lo compara el servidor al empezar o enviar y queda en la auditoría. Donde el navegador no lee QR (Safari de iOS,
  Firefox), la cámara del sistema abre la etiqueta y lleva a la auditoría con el sitio comprobado.
- **Fotos anotadas.** Antes de guardar una foto se puede difuminar caras y datos de más y marcar lo importante (en
  todos los ejecutores); la evidencia queda marcada como anotada.
- **Vídeo comprimido en el dispositivo**, con tope por empresa (`video_max_kb`, pestaña Sin conexión) que el servidor
  hace cumplir.
- **Sin conexión para quien audita desde fuera** (auditor por enlace, proveedor y cliente en sus portales): lo hecho
  sin red se guarda cifrado en el dispositivo y sube solo al volver la red; lo que ya no se pueda aplicar queda como
  copia para la empresa. Sin red la página no se abre (misma decisión que dentro).
- **Auditoría in situ desde la autoevaluación** de un proveedor o cliente: a mano desde su ficha (mismo formulario y
  ámbito) o sola cuando llega en rojo si la empresa lo activa (Externos y portales › configuración).
- **Paneles predefinidos** en Informes: Auditorías de dirección, calidad, planta (LPA) y proveedores.
- **Migración 274** (solo columnas, se deshace sin pérdida). Rutas nuevas: ámbitos y QR, in situ y el depósito de
  copias de fuera (enlace y portales). Detalle en docs/AUDITORIAS.md §17.

## Rendimiento de paneles, pantallas pesadas, agregados, capacidad e IA (PENDIENTE 41, 09-12-2026)

Sin cambios de resultado (respuestas comparadas byte a byte antes y después) ni de operación. Cifras medidas en
[docs/propuestas/RENDIMIENTO.md](docs/propuestas/RENDIMIENTO.md#resultado-del-punto-41-09-12-2026-casos-3-4-7-8-y-5);
cada ruta queda con su tope de consultas en `tests/test_rendimiento_punto_41.py`.

- **Capacidad (caso 8).** La utilización avanzada del equipo hacía 2 + semanas consultas por persona (84 con 13
  personas); ahora 8 fijas. La vista de capacidad calcula la capacidad de cada persona una vez, no una por semana.
- **Agregados por semana o mes (caso 7).** Horas por semana: una consulta en vez de una por semana (16 → 5).
  Panel ASC 606: un `GROUP BY` por mes en vez de 12 consultas (18 → 7). Wallboard ITSM: el nombre del asignado en la
  misma consulta (antes, una por agente) y los tickets de hoy contados, no cargados. Panel SLA y antigüedad: solo
  las columnas que usan. Arreglado de paso: esos tres paneles daban error 500 en SQLite con tickets con vencimiento.
- **Pantallas pesadas (caso 4).** Ficha de cliente, sus licencias, contratos y vista 360: licencias y contratos
  enlazados en una consulta (antes, una por enlace; la ficha pasaba de 22 a 34 consultas con 8 enlaces, ahora 20
  fijas). Salud de la cartera: de unas 9 consultas por proyecto (94 con 14 proyectos) a 11 fijas. Asistente del
  portal: las tareas de los proyectos del cliente contadas, no cargadas (51 → 36).
- **Motor analítico (caso 3).** Cada métrica gobernada de un panel pasa de 24 a 17 consultas: el catálogo de la
  empresa se lee una vez por petición y la respuesta se prepara antes de confirmar el rastro (pregunta, recibo y
  auditoría se guardan igual).
- **IA (caso 5).** El análisis del Oracle pasa de 62–163 consultas (crecía con proyectos, tickets y personas) a 14
  fijas; la disponibilidad de recursos de Nexus de una consulta por persona a 3 fijas; el estado de proyecto de
  Nexus, el resumen por voz y el asistente del portal cuentan las tareas en SQL en vez de cargarlas.

## BPM: las 29 plantillas del frontend sin sembrar, resueltas (PENDIENTE 38, 09-12-2026)

- **Antes:** el catálogo del BPM enseñaba a todas las empresas 29 diagramas que el backend no sembraba (sin pasos
  reales ni módulo); varios repetían procesos sembrados con otra clave y otros dibujaban pasos que no existen.
- **Ahora:** 11 se siembran con los pasos reales de su servicio y su módulo (gestión de releases, página de estado,
  eventos de monitorización, resolución autónoma, CMDB, peticiones de funcionalidad del portal, entregables, asignación
  de recursos, plan de desarrollo, integración Git y épicas) y aparecen solos en cada empresa al arrancar; 18 se
  retiran del catálogo (13 duplicadas y 5 sin funcionalidad detrás). Un proceso que una empresa hubiera guardado con
  una clave retirada sigue en su BPM como proceso propio. Diagramas propios 62 → 44; catálogo sembrado 108 → 119.
  Detalle en docs/BPM.md §13.
- **Plantillas globales retiradas (decisión del usuario, migración 280):** todo proceso BPM pertenece a una empresa;
  las filas sin empresa se copian a cada empresa y se borran, y sembrar sin empresa da `bpm_proceso_sin_empresa`
  (ver «Avisos al actualizar» y docs/BPM.md §13).

## Gestor documental: coste de los vectores, favoritos y fichas de enlace genéricas (PENDIENTE 40, 09-12-2026; migración 275)

- **Antes:** las llamadas de vectores a un proveedor se registraban en `AIUsageLog` pero con coste 0 (los modelos de
  vectores no tienen precio en el catálogo) y no contaban para el tope diario de gasto; no había favoritos; los
  enlaces de un documento solo admitían 10 clases de ficha de una lista fija y, salvo proyecto y cliente, se
  enlazaban escribiendo el identificador.
- **Ahora:** el precio de los vectores sale de la sección nueva `_vectores` de `ai_models.json` y cada llamada cuenta
  para `AI_DAILY_BUDGET_USD` (gastado, se usa el modelo local). Favoritos: `PUT`/`DELETE /documents/{id}/favorito`,
  `GET /documents/favoritos`, botón en la ficha y pestaña «Favoritos» (migración 275, tabla `documentos_favoritos`,
  auditado). Fichas enlazables declaradas en cada modelo (`__ficha__`) y descubiertas: 32 clases (antes 10), selector
  por código o nombre con la capacidad de cada ficha (`GET /documents/fichas-enlazables[/{clave}]`), y la lista de
  enlaces con «código · nombre» y la ruta de su pantalla. Textos es/en/zh. Manual: [docs/DOCUMENTOS.md](docs/DOCUMENTOS.md) §9, §9.1 y §22.
- **Precios (09-12-2026, decisión del usuario):** `_vectores` lleva los precios oficiales consultados ese día en la web
  de cada proveedor (cada modelo con `fuente` y `consultado`): OpenAI, Azure (Global), Gemini, Mistral, DeepInfra,
  SiliconFlow y Qwen (internacional). Cohere, Together, NVIDIA y Fireworks no publican un precio por modelo
  comprobable: sus vectores siguen con coste 0 y los tokens registrados. Enlazar ahora exige que la ficha sea de la
  empresa del documento (antes bastaba con que existiera en la sesión).

## Certificaciones: texto oficial desde fichero; agenda y muestras en pantalla (PENDIENTE 39, 09-12-2026; sin migración)

- **Antes:** el texto oficial con licencia solo se importaba pegando CSV o JSON; la agenda y las muestras de una
  auditoría se aceptaban por la API sin validar (cualquier lista) y la pantalla solo enseñaba el plan; la auditoría
  del cambio solo guardaba estado y conclusión.
- **Ahora:** `POST /api/v1/certificaciones/catalogo/texto-oficial/fichero` (`certificaciones.administrar`) con subida
  validada (tope de tamaño de la empresa, perfil nuevo `TEXT_IMPORT`: `.csv`, `.txt` y `.json`, MIME y bytes reales;
  ejecutables fuera) y contenido leído como datos, nunca ejecutado; la licencia queda en la cadena con el nombre, los
  bytes y la huella SHA-256 del fichero. La pantalla de cada auditoría abre «Plan, agenda y muestras»: se ve con
  `certificaciones.ver` y se edita con `certificaciones.auditar`; el servidor valida cada fila, rechaza cambios en una
  auditoría cerrada (409 `cert_auditoria_cerrada`) y la cadena guarda el antes y el después. Textos es/en/zh.
  Manual: [docs/CERTIFICACIONES.md](docs/CERTIFICACIONES.md) §3 y §7.
- **Ojo:** `agenda` y `muestras` enviadas por la API ya no admiten cualquier objeto: campos conocidos (lo demás se
  descarta), `tema`/`descripcion` obligatorios y estado de muestra `pedida|entregada|revisada` (422 si no).

## Conectores que no prometen lo que no hacen y documentación al día (PENDIENTE 42 y 43, 09-12-2026)

- **42, antes:** el marketplace ofrecía 22 conectores (17 `is_certified`); 7 sin una línea de código (medido con grep del slug en `app/`),
  cinco con `is_certified`; Salesforce se anunciaba «bidireccional» y aceptaba `outbound`/`bidirectional` sin hacer
  nada; `GET /labels` respondía 501. **Ahora:** 15 (12 `is_certified`); los 7 fuera del catálogo y de los textos es/en/zh,
  desactivados y sin `is_certified` en las bases ya sembradas (migración 277, con vuelta atrás probada); la
  descripción de Salesforce dice «solo entrada» (es/en/zh) y la salida da 422 (`campo_no_valido_opciones`); `/labels`
  retirado (y de los registros ABAC, GRC y de procesos). Implementar los conectores o la salida de Salesforce es
  decisión del usuario. Test: `tests/test_conectores_que_no_prometen_2026_12_09.py`.
- **43:** frases desfasadas corregidas tras comprobar el código: `sin_aclarar` ya lo lee el servidor
  (MOTOR_ANALITICO.md y dos comentarios del frontend); en DOCUMENTOS.md la imagen sí trae LibreOffice y
  faster-whisper de serie, docling ya medido, marca de agua hecha y lo «abierto» de §24 hecho; SERVICE_DESK.md
  (sesiones de voz en su tabla), NUMERACION.md (Auditorías ya usa la numeración común), BPM.md (paso 2 hecho),
  AUDITORIAS.md §10.12, README (Auditorías ya no «en construcción»; qué es «por significado» y cuándo cae a texto),
  GUIA_DE_DISENO.md (enlace a un documento borrado), REFERENCIA_DE_AJUSTES.md (`.env.example` ya define 30) y
  pruebas_de_conexion.md.

## Rótulos de métricas en su idioma, estados de tarea con nombre y asientos legibles (PENDIENTES 35 y 36, 09-12-2026; sin migración)

- **Antes (35):** las métricas calculadas fuera de una petición (informes programados, entregas de informes, Nexus en
  los bots) rotulaban sus filas en castellano aunque el PDF o el informe fuera en inglés o chino; el PDF programado se
  titulaba con el id técnico («Tasks By Status»); la caché de `/analytics/query` no separaba por idioma (quien pedía
  después en otro idioma recibía los rótulos de quien la llenó). Un estado de tarea propio de la empresa salía con su
  código (columnas del tablero, selector, tarjetas, lista, historial), y también `backlog`/`cancelled` en la métrica
  de tareas por estado y `on_hold`/`completed`/`archived` de proyecto; los errores de imputar en una tarea cerrada y de
  transición no permitida y la respuesta de Slack `/estado` llevaban el código (Slack, además, prioridad en crudo).
- **Ahora (35):** `en_idioma` (`app/core/idioma_de_la_peticion.py`) fija el idioma del destinatario al ejecutar el
  handler (`datos_de_la_metrica`, `calculadas.ejecutar`); el PDF se titula con el nombre de la métrica del catálogo;
  la clave de caché lleva el idioma. `rotulos.nombres_de_estados_de_tarea` (backend) y `useNombreDeEstado` (interfaz)
  dan el nombre del catálogo de la empresa o del flujo del proyecto. Slack responde en el idioma de la empresa.
  Detalle: [docs/MOTOR_ANALITICO.md §20](docs/MOTOR_ANALITICO.md).
- **Antes (36):** la exportación de asientos de cargos internos solo tenía las columnas técnicas del ERP.
- **Ahora (36):** `GET /api/v1/internal-clients/charges/export?formato=intercambio|legible`. `intercambio` (por
  defecto) es el fichero de siempre (mismas columnas, `;`, marca exportados); su concepto sale del catálogo en el
  idioma de la empresa (en castellano, igual que antes). `legible`: cabecera, fecha, concepto y estado en el idioma de
  quien descarga, solo lectura. En la pestaña Cargos, botones «Asientos para el ERP» y «Exportar legible». Detalle:
  [docs/CLIENTES_INTERNOS.md §4](docs/CLIENTES_INTERNOS.md).
- Tests: `tests/test_rotulos_y_asientos_2026_12_09.py` (con dos vigilantes: handler de métrica sin `en_idioma` y estado
  de tarea rotulado sin catálogo).
## Capacidades, privilegios y SoD: revisión medida de toda la API (PENDIENTE 59, 09-12-2026; sin migración)

- **Nuevo:** `scripts/revision_de_privilegios.py` recorre los 3 168 pares (método, ruta) con su grafo de dependencias y
  clasifica guardas, escrituras sin capacidad, lecturas sensibles con audiencia amplia y aprobaciones sin «quien pide
  no aprueba». Vigilante `tests/test_revision_de_privilegios_2026_12_09.py`: nada sin motivo en
  `scripts/privilegios_clasificados.py`.
- **Medido:** 129 escrituras sin capacidad, todas con control de objeto o credencial propia; 55 lecturas sensibles
  abiertas (32 justificadas, 23 huecos); 70 aprobaciones (40 con la regla, 23 sin solicitante interno, 7 huecos).
- **Sin cambios de permisos:** los 30 huecos (SOC, ABAC, tarifas, hitos de rentabilidad, rendimiento por agente,
  sesiones de voz, histórico 360; SoD en facturas de ALM, líneas base de software, entregables, análisis de causa y
  RGPD) cambian quién ve o aprueba algo y quedan como **decisión pendiente** con su recomendación:
  [docs/seguridad/guardas_por_capacidad.md](docs/seguridad/guardas_por_capacidad.md) §«Revisión del 09-12-2026».
- GRC: refuerza la revisión de accesos (ISO 27001 A.5.15, A.5.18, A.8.2; SoD A.5.3). Sin datos personales nuevos.

## Aislamiento entre empresas: todos los caminos de `execute` (PENDIENTE 58, 09-12-2026; sin migración)

- **Antes:** medido en SQLite con un test por camino, 16 caminos de `TenantSession.execute` fallaban (14 alcanzaban otra empresa y 2 no cerraban sin contexto):
  la tabla Core de un modelo en un alias, JOIN, subconsulta, subconsulta escalar, EXISTS o UNION (lectura); INSERT
  masivo con la empresa de otra y UPDATE masivo que movía filas a otra empresa; `refresh` de un objeto fabricado con
  un id ajeno; una `TenantSession` de otra fábrica sin el filtro de UPDATE/DELETE masivos; y, sin contexto, el SELECT
  Core y el INSERT masivo no cerraban.
- **Ahora:** los 16 cerrados en `app/db/session.py` (lecturas Core acotadas en cualquier nivel, escrituras masivas
  vigiladas como en el flush, recarga sin filtro solo de lo cargado o insertado por la sesión, escuchador en la clase).
  Sin coste medible por consulta (2,15–2,20 ms → 2,10–2,16 ms). Detalle: [docs/seguridad/multitenant.md](docs/seguridad/multitenant.md) §8.
- Para quien programa: un `insert(...)` masivo desde una sesión de empresa lleva la empresa de la sesión en cada fila
  (si falta, `TenantIsolationError`) y `INSERT … SELECT` en una tabla de empresa no se admite (0 usos en `app/`).
- GRC: sin cambios de permisos ni de datos personales; refuerza el aislamiento (ISO 27001 A.8.3, RGPD art. 32).

## RGPD: el consentimiento y la limitación se aplican en los tratamientos (PENDIENTE 7b, 09-12-2026; sin migración)

- **Antes:** el consentimiento de BI y la limitación del tratamiento (art. 18) se registraban, pero ni la analítica, ni
  la IA, ni la grabación los consultaban.
- **Ahora:** un solo punto de decisión (`app/services/rgpd_tratamiento.py`).
  - Quien tiene una limitación vigente queda fuera de la analítica, la IA y la grabación. Quien retira el
    consentimiento queda fuera de esa finalidad.
  - Ajustes nuevos por empresa `RGPD_CONSENT_REQUIRED_ANALYTICS` / `RGPD_CONSENT_REQUIRED_AI` (por defecto no) para
    exigir consentimiento expreso.
  - El motor analítico excluye la ficha y anonimiza la referencia. Las pantallas de BI de siempre quitan las filas de
    la persona (`RutaConRgpd`).
  - La IA no recibe sus datos: contexto, herramientas, clasificador, tickets, portal y reuniones.
  - Un participante limitado cuenta como un «no» a grabar.
  - Ruta nueva `GET /api/v1/bi/gdpr/purposes`: la pantalla de consentimientos ya no tiene la lista fija.
  - Códigos nuevos `rgpd_proposito_no_valido`, `rgpd_ia_excluida` y `rgpd_grabacion_limitada` (es/en/zh). Aviso del
    portal `ia_rgpd_excluida` en 8 idiomas.
- GRC: cada exclusión queda en la cadena de auditoría (`RGPD_TRATAMIENTO_EXCLUIDO`), con cuántas y dónde, nunca quiénes.
  Detalle en [docs/seguridad/rgpd_tratamiento.md](docs/seguridad/rgpd_tratamiento.md).

## Retirada de lo que se mantenía por compatibilidad (PENDIENTE 33, 08-12-2026; migración 271)

- **Antes:** 91 parejas método+ruta `deprecated` seguían respondiendo «una versión» (D-08, D-11, Auditorías F6), más el
  alias `POST /analytics/ask`, la tarea `bi_scheduled_delivery_run`, dos redirecciones de pantalla y tablas y claves
  sin lector.
- **Ahora:** todo retirado tras medir que nadie lo llama (aviso arriba). Migración 271: fuera `task_types` y
  `vacation_policies` (sin lector) con la columna `user_vacation_balances.policy_id`, y las claves
  `bi.phase3.versioning.*`; los saldos de vacaciones siguen. Fuera también el código que solo servía a lo retirado
  (servicio SLA de reservas, funciones de tipos de tarea, políticas de vacaciones, entradas de tarifa y calendarios de
  reservas, esquemas de entrada, siembras). La papelera de documentos filtra además por empresa explícita al vaciar.
- GRC: menos superficie expuesta (rutas fuera); las rutas vigentes conservan sus guardas y su auditoría. Sin datos de
  personas en lo retirado. Destructiva: el setup hace copia antes.

## Documentos: las rutas `/documents` en un solo router (PENDIENTE 32, 07-12-2026; sin migración)

- **Antes:** tres routers con el mismo prefijo `/documents` (gestor documental, documento y edición colaborativa) se
  registraban por separado, y solo el orden de esas líneas evitaba que el detalle de un documento se tragase
  `/documents/carpetas`, `/tipos`, `/papelera` y `/clasificaciones`.
- **Ahora:** un solo router (`endpoints/documentos_rutas.py`) con el orden dentro y un test que comprueba que cada
  ruta llega a su manejador. Nada cambia para quien usa la API ni en las pantallas.

## Informes programados: un solo «¿toca enviar?» y un solo envío por canal (PENDIENTE 31, 07-12-2026; sin migración)

- **Antes:** los informes con tipo y los programas de BI compartían tabla y beat, pero cada uno decidía a su manera
  cuándo tocaba (los de BI, «24 h o 7 días después del último envío», con deriva) y tenía sus propias funciones de
  correo y Slack; el botón «Ver informe» de Slack y Teams salía siempre en castellano.
- **Ahora:** `app/services/envios_programados.py` decide para los dos (cron o frecuencia a la hora local de la
  empresa, guardando la próxima ejecución) y envía por correo, Slack y Teams con una sola función por canal. Un
  programa de BI diario sale a su hora (8 locales por defecto) y uno «cada hora», en punto. El botón va en el idioma
  de la empresa. Si el correo de un programa de BI llega solo a algunos, el canal queda como «partial».
- Retirado `scheduled_reports_compat.py`: el resumen de programas de los paneles del BI es una consulta normal con el
  filtro de empresa de siempre.

## Historiales: los últimos, a la cadena de auditoría común (PENDIENTE 30, 07-12-2026; migración 270)

- **Escalados del Service Desk.** Antes cada disparo de una regla se guardaba dos veces: como evento `escalated` en la
  auditoría común y como fila en `sd_escalation_logs`. **Ahora** solo en la auditoría común; el motor, la lista
  «Últimos escalados» de Ajustes del SD (misma forma) y la métrica de BI «escalados» leen de ahí.
- **Feed de actividad retirado.** `activity_events` no lo escribía nada (`emit_activity` sin llamantes) ni lo pintaba
  ninguna pantalla: las rutas `GET /activity/activity/project/{id}` y `GET /activity/activity/{tipo}/{id}` (siempre
  vacías) y el evento `activity` del flujo SSE se retiran con la tabla. La actividad de una ficha está en la
  auditoría común.
- **Notas de versión del proyecto.** Siguen siendo contenido editable, pero cada alta, generación, cambio y baja deja
  su entrada con antes/después en la auditoría común (`project.changelog`); antes solo la genérica, sin valores.
- La **migración 270** pasa a la cadena lo que no estuviera ya (bloque marcado, sin nombres de personas) y borra las
  dos tablas; deshacer las recrea.

## E-firma: el id de cuenta y las URL base, en una sola fuente (PENDIENTE 29, 06-12-2026; migración 269)

- **Antes:** el id de cuenta de DocuSign y las URL base de DocuSign y Adobe Sign se guardaban en los ajustes de e-firma
  y, repetidos y sin uso, en la pantalla de credenciales de Integraciones: dos sitios con valores que podían diferir.
- **Ahora:** la e-firma los lee del registro de credenciales (`docusign.account_id`/`base_url`,
  `adobe_sign.base_url`), y tanto la configuración de e-firma como la pantalla de credenciales escriben ahí (con la
  auditoría común). El modo demo de DocuSign sigue en los ajustes de e-firma (no está en el registro). La
  **migración 269** mueve lo guardado (gana el ajuste; un valor distinto de la credencial se conserva aparte).
- De paso (trinquete de complejidad): `_ejecutar_solicitud` (RGPD), `_resolver_usuario` y `execute_erasure` vuelven
  a su número con funciones pequeñas con nombre; la foto se ajusta a lo medido.

## Proveedores: filtro por rol en la lista (PENDIENTE 28, 06-12-2026; sin migración)

- **Antes:** la API ya filtraba los terceros por rol (`GET /enterprise/subcontractors?role=`), pero la pantalla de
  Proveedores no lo ofrecía.
- **Ahora:** selector «Rol» (subcontrata, fabricante o vendedor, entidad de certificación, otro proveedor) en la
  barra de la lista, con vacío propio si no hay ninguno con ese rol. La lista de roles de la pantalla sale de un
  solo sitio (`ROLES_DE_TERCERO`, el mismo orden que `proveedores.tipos.ROLES`). Textos en es/en/zh.

## Demanda: los documentos del expediente, en el gestor documental (PENDIENTE 27, 06-12-2026; migración 268)

- **Antes:** el repositorio del expediente de demanda tenía su propia tabla (`demand_documents`) con sus metadatos de
  fichero, aparte del gestor (lo que D-27 ya unificó para los demás módulos).
- **Ahora:** cada documento es un documento del gestor del módulo `demanda` (`documents` + versión + enlace
  `demand_request`), con el **mismo id**, su tipo de sistema `sistema_documento_de_demanda` (es/en/zh) y lo propio en
  `metadatos` (etiqueta, fase, anexo, datos personales, interno, quién lo subió). No sale en las listas ni la búsqueda
  del gestor; el permiso sigue siendo el del expediente; la descarga lleva la marca de agua del gestor y queda en la
  auditoría. Retención y bloqueo legal: tipo `demand_documents` (nuevo en Configuración → Retención, nace apagado;
  el expediente entero sigue con `demand_requests`). La API y las pantallas no cambian.
- **Migración `268_documentos_de_demanda_al_gestor`** (destructiva, comprobada fila a fila, sin copiar bytes): pasa
  las filas y borra `demand_documents`; bajar la recrea. Test: `tests/test_documentos_de_demanda_en_el_gestor.py`.

## ALM: los contratos enseñan sus clientes (PENDIENTE 26, 06-12-2026; sin migración)

- **Antes:** la columna de clientes de los contratos de ALM salía siempre vacía: se buscaban en
  `client_contract_links`, que enlaza clientes con contratos del pipeline, no de ALM.
- **Ahora:** los clientes de un contrato de ALM son los enlazados a sus licencias (desde la ficha del cliente) y el
  cliente de su proyecto, sin repetidos y por nombre (`alm_service.clientes_de_contratos`, dos consultas por página).
  Un enlace de licencia desvinculado ya no cuenta, tampoco en las licencias. Test:
  `tests/test_alm_clientes_de_contratos.py`.

## BI: datos personales en los bloques JSON (uso de Microsoft 365 y copias), con RGPD y retención (PENDIENTE 25, 06-12-2026; sin migración)

- **Antes:** el uso de Microsoft 365 por persona (`bi.o365.data.*`: nombre, correo y actividad) y las copias de datos
  de BI guardadas como JSON en `app_settings` (conectores, versiones, envíos de informes) no entraban en la copia de
  datos de una persona, la supresión no las tocaba (busca columnas cuyo valor ES el correo, no dentro de un JSON) y no
  tenían retención.
- **Ahora** (`app/services/bi_datos_personales.py`): la copia del art. 15 lleva `bi_settings_records` (los
  registros de cada bloque `bi.*` de sus empresas que la identifican); la supresión seudonimiza su correo, nombre y
  usuario dentro de esos JSON con los mismos seudónimos que en las tablas; el tipo de retención
  `bi_instantaneas_de_datos` (Gobierno › Retención; ya cubría versiones y conectores) alcanza también el uso de Microsoft 365; al desactivar el
  conector de Microsoft 365 se borran sus copias de uso por persona.
- Etiqueta del tipo de retención actualizada (es/en/zh). Test: `tests/test_bi_datos_personales.py`.

## Integraciones del chat: el token OAuth se refresca y avisa si hay que volver a autorizar (PENDIENTE 24, 06-12-2026; sin migración)

- **Antes:** el `refresh_token` se guardaba y nadie lo usaba; al caducar el `access_token` (1 h en Google y Microsoft
  365) el calendario del chat salía vacío sin avisar. Además, la pantalla no tenía forma de autorizar una integración.
- **Ahora:** se refresca poco antes de caducar y tras un 401 (`_integrations.refrescar_tokens`, mismo `token_url` que
  el callback). Si el proveedor ya no lo acepta, la integración queda marcada (`config.requiere_autorizar`), sale
  «Hay que volver a autorizarla» en Ajustes › Administración del chat › Integraciones y quien la creó recibe UN aviso
  en su idioma. Botón «Autorizar» para las clases OAuth (Jira, GitHub, GitLab, Google Calendar, Microsoft 365).
- Textos es/en/zh. Test: `tests/test_refresco_oauth_colaboracion.py`.

## Documentos: las rutas de siempre piden «documentos.ver» (PENDIENTE 23, 06-12-2026; sin migración)

- `/api/v1/documents/*` de siempre (lista, detalle, versiones, permisos, subir, etiquetas, aprobar, resumen con IA,
  colaboración) pide `documentos.ver`, como el gestor. **Cambio visible:** un usuario Externo (subcontrata) con una
  concesión sobre un documento ya no lo abre por la API (en pantalla no lo tenía). Para dárselo: un rol personalizado
  con `documentos.ver`. Los ficheros de módulo con su token firmado (justificantes, adjuntos) no cambian.
- Las pestañas de Documentos de proyecto, tarea y ticket se ocultan sin esa capacidad.

## Portal: invitación de un solo uso en vez de la contraseña por correo (PENDIENTE 22, 06-12-2026; sin migración)

- **Antes:** el alta de un usuario del portal con contraseña generada, «Reenviar acceso» y «Establecer contraseña» con
  envío mandaban la contraseña en claro por correo (quien leyera el buzón o un reenvío entraba).
- **Ahora:** el correo (`portal.acceso.*`, 8 idiomas) lleva un enlace de un solo uso a `/portal/reset-password` que
  vale `PORTAL_INVITE_TTL_HOURS` (nuevo, 72 h por defecto); el titular elige su contraseña con la política de la
  empresa y se cierran sus sesiones. Mismo mecanismo que «¿Olvidaste tu contraseña?» (un enlace nuevo invalida el
  anterior). Sale por el SMTP de la empresa y con el enlace a su portal (dominio propio o `FRONTEND_URL`).
- La contraseña generada no la conoce nadie; la puesta a mano no viaja nunca por correo. «Reenviar acceso» sustituye
  la contraseña actual por una aleatoria y cierra las sesiones del portal.
- BPM: proceso nuevo `portal_user_access` («Acceso de un usuario del portal (invitación)», es/en/zh). Textos de la
  pantalla del equipo actualizados (es/en/zh). Detalle: `docs/seguridad/politicas_de_cuenta.md`.
- **Al actualizar:** los correos de acceso ya enviados con contraseña siguen valiendo hasta que el titular la cambie
  (obligatorio al entrar); para invalidarlos, «Reenviar acceso».

## Llavero propio de la cadena de auditoría (PENDIENTE 21, 06-12-2026; sin migración)

- Las claves HMAC de la cadena de auditoría (y la firma Ed25519 de sus exportaciones y la huella de las IP de
  accesos externos) salen del llavero `AUDIT_CHAIN_KEYS` y no de `SECRET_KEY`. Antes, rotar `SECRET_KEY` y vaciar
  después `SECRET_KEY_PREVIOUS` dejaba todas las filas anteriores como `unknown_key` en la verificación.
- El setup (`setup.bat`, `setup.sh`, Docker) y `rotate_keys.sh` crean el llavero si falta, con una clave nueva y la
  que se usaba hasta entonces: lo ya firmado sigue verificando. Rotar la de la cadena:
  `python scripts/llavero_de_auditoria.py rotar`.
- **Al actualizar:** la clave pública de las exportaciones firmadas cambia (sale de la clave nueva). Las
  exportaciones anteriores llevan dentro su clave pública y su firma sigue siendo válida.

## Tipos de cambio siempre de la empresa (PENDIENTE 20, 06-12-2026; sin migración)

- El resolutor único de tipos de cambio (`currency_rates_service`) acota ahora cada consulta a la empresa y a los
  tipos globales. Antes, en una sesión sin empresa (tareas de fondo) podía usar el tipo propio de **otra** empresa.
  La empresa es la indicada (`tipos_de_la_empresa`, `organization_id=` en `tipo_de_cambio`, `tipo_o_aviso` y
  `get_fx_rate`) o la de la sesión; sin empresa, solo los globales (si falta, se avisa como siempre). La cuenta de
  resultados de un proyecto usa la empresa del proyecto.

## Aprovisionamiento: las variables de Terraform y Ansible no vuelven en la respuesta (PENDIENTE 19, 06-12-2026; migración 267)

- Los pasos `terraform*` y `ansible*` (flujos y catálogo inteligente del Service Desk) devolvían, y guardaban en el
  historial de la ejecución, la orden con los valores de `-var clave=valor` y `--extra-vars` en claro (credenciales,
  contraseñas). Ahora la orden sale con `clave=***` y las claves de `--extra-vars` con `***`, y esos valores se tapan
  también en la salida de la herramienta. La migración 267 limpia el historial ya guardado.

## Contratos: horas consumidas y órdenes de trabajo (PENDIENTE 18, 06-12-2026; sin migración)

- **Horas consumidas** de un contrato (bolsa de horas, retainer): ya no cuentan las imputaciones borradas, y cada día
  imputado al proyecto cuenta para **un solo** contrato (el que cubre esa fecha y empezó más tarde); antes, con dos
  contratos del mismo proyecto y vigencias solapadas, las horas se sumaban en los dos. Los contratos en borrador o
  dados de baja no consumen. El reparto es el mismo se pida un contrato o la lista.
- **Órdenes de trabajo**: al editar solo se cambian nombre, descripción, importe, horas y fechas (antes el servicio
  aceptaba cualquier campo), sin importes ni horas negativos ni fin antes del inicio; el estado solo admite abierta,
  en curso, completada o facturada (antes cualquier texto). Errores 400 con su código, en es/en/zh.

## Portal de clientes: peticiones de cambio, UAT, presupuesto y NPS (PENDIENTE 17, 06-12-2026; migración 266)

- **Rechazar un presupuesto** ya no deshace una petición de cambio (CR) aprobada o implementada (409
  `cr_ya_decidida`); si la CR estaba pendiente, pasa a rechazada y su solicitud de aprobación de la bandeja se
  cancela con su rastro (antes seguía pendiente).
- **La CR que nace del portal tiene solicitante interno**: el jefe del proyecto o, si no hay, quien presupuestó la
  solicitud. Antes iba sin solicitante y un flujo de aprobación «por responsable» no encontraba aprobador.
- **UAT**: un resultado que no es superada, fallida o condicionada se rechaza (`uat_resultado_no_valido`; antes
  contaba como superada) y cada caso solo admite pendiente, superado, fallido u omitido. Las **credenciales de
  prueba** se guardan cifradas (migración 266 cifra las que había en claro).
- **Panel del cliente**: horas presupuestadas, consumidas, porcentaje y ritmo de consumo solo con permiso de ver el
  presupuesto (`can_view_budget`). **NPS y satisfacción**: media de las encuestas con puntuación (antes se dividía
  entre todas, y un 0 del NPS no sumaba).
- Textos nuevos en los 8 idiomas del portal; proceso BPM «UAT» al día.

## El cronómetro ya no se sondea cada 5 s (PENDIENTE 15, 06-12-2026; sin migración)

- Todas las pantallas preguntaban `GET /imputations/timer/current` cada 5 s (12 peticiones por minuto y persona). Ahora
  el servidor avisa por el WebSocket de avisos (`{"type": "timer"}`) al confirmarse cualquier cambio del cronómetro
  (empezar, pausar, reanudar, parar o descartar; desde la pantalla, otra pestaña, otro dispositivo o el MCP) y el
  navegador solo pregunta entonces; sin socket abierto, cada minuto. Comprobado en Docker con un WebSocket real.
- Sin Redis (instalación de un solo proceso) los avisos por WebSocket se entregan a las conexiones de ese proceso;
  antes no salían.

## Menos consultas fijas en cada petición (PENDIENTE 14, 06-12-2026; sin migración)

- Medido en Docker con `pg_stat_statements` (un jefe de proyecto, 20 peticiones por ruta): `GET /imputations/timer/current`
  (lo pide cada pantalla) pasa de 11 a 6 consultas; `/auth/me` de 15 a 7; `/projects` de 18 a 13; `/users` de 32 a 25.
- El usuario y la empresa de la zona horaria se leen una vez y los reutiliza `get_current_user` (antes, dos lecturas de
  cada uno); la empresa se lee dentro del contexto de identidad y la sesión se comprueba antes que las políticas: el
  `set_config` de RLS pasa de 4 a 2 por petición. Una sesión revocada se rechaza antes de evaluar políticas.
- Caché corta por empresa del rol personalizado, la casilla GRC y «hay políticas ABAC activas»
  (`POLICY_CACHE_TTL_SECONDS`, 30 s; 0 la apaga). Guardar un rol, la matriz o una política la vacía en el acto, también
  en los demás workers por el canal de Redis de los ajustes.

## Importar oportunidades de Salesforce (PENDIENTE 16, 04-12-2026; sin migración)

- El alta de cada oportunidad fallaba siempre (`code` obligatorio sin valor): ahora lleva el código de la numeración
  común (`OPP-…`) de la empresa. Además: la fecha de cierre se guarda (antes se perdía), el cliente es el nombre de la
  cuenta (antes el id de Salesforce, que se veía en pantalla), la búsqueda de la ya importada se limita a la empresa
  y una oportunidad que falle no para las demás (queda en los errores de la sincronización).

## Filas globales antiguas asignadas a su empresa en cada setup (PENDIENTE 11, 04-12-2026; sin migración)

- `scripts/asignar_filas_globales.py --aplicar` (multitenant §6.6) estaba listo desde el 29-11 pero no se ejecutaba en
  ninguna instalación. Ahora lo lanza `scripts/migrar.py` tras migrar (setup.bat, setup.sh y el servicio `migrate` de
  Docker); es idempotente y deja informe en `docs/seguridad/informes/` solo si había filas que tratar.

## Copias previas a migrar con retención (PENDIENTE 10, 04-12-2026; sin migración)

- Las copias automáticas de `scripts/migrar.py` (`backups/antes_de_migrar_*`, con datos personales) se acumulaban sin
  límite. Ahora, tras cada copia nueva, se conservan las `MIGRATION_BACKUP_KEEP` más recientes (3; 0 = no borrar).

## Dependencias bloqueadas con hashes y avisos de seguridad a cero (PENDIENTE 9, 04-12-2026; sin migración)

- **Python**: lockfiles `requirements.lock`, `requirements-ml.lock`, `requirements-documentos.lock` y
  `requirements-release.lock` con todas las dependencias (también las indirectas) y sus hashes, para Linux y Windows.
  La imagen Docker, `setup.sh`, `setup.bat` y el Makefile instalan con `pip install --require-hashes` desde ellos.
  Se regeneran con `python scripts/bloquear_dependencias.py` (necesita `uv`). `pip-audit` y el SBOM de la publicación
  usan el lock (antes solo veían las dependencias directas).
- **paramiko 3.5.0 → 5.0.0** (CVE-2026-44405: aceptaba firmas RSA con SHA-1; lo usa el escaneo SSH de la CMDB) y
  **filelock 4.2.10 → 4.3.3** (cuatro CVE; extras de ML). `pip-audit`: 0 vulnerabilidades en los cuatro lockfiles.
- **npm**: de 10 avisos (1 crítico `cross-spawn`, 2 altos `brace-expansion` y `react-router`, 7 moderados) a 0, con
  `npm audit fix` sin saltos de versión mayor y `overrides` de `minimatch` 11 para `type-coverage-core`.
- **Al actualizar**: la imagen y los lanzadores ya no leen `requirements.txt` para instalar; si añades un paquete,
  ponlo en el `.txt` y regenera el lock (el test `tests/test_lockfiles_al_dia.py` falla si no casan).

## IA agnóstica en toda la plataforma (PENDIENTE 8, 04-12-2026; migración 264)

- **25 proveedores en lugar de 8**, todos en un catálogo de datos (`app/core/ai_models.json`, `_proveedores`) con
  familia de API, dirección, capacidades, si es local o pide clave y descripción en es/en/zh; incluye cualquier
  compatible con OpenAI y los locales (Ollama, LM Studio, vLLM, servidor local de voz a texto). La columna
  `ai_providers.provider` pasa a texto (migración 264) para que quepa cualquier tipo del catálogo.
- **Vectores** con cualquier proveedor que los ofrezca (antes solo OpenAI, Azure, Mistral y Ollama; ahora también
  Gemini, Together, Fireworks, DeepInfra, SiliconFlow, NVIDIA, Qwen, Cohere, Novita, LM Studio, vLLM…), con uso y
  coste en el registro de uso (módulo `vectores`).
- **Voz a texto sin «openai» por defecto**: `STT_PROVIDER` vacío = el primero disponible; nuevo tipo `ia` (cualquier
  proveedor del centro de IA con voz a texto; ajustes nuevos `STT_PROVEEDOR_ID` y `STT_MODELO`). Los subtítulos de
  las llamadas ya no llaman a OpenAI por su cuenta. **Si usabas la voz con OpenAI sin `OPENAI_API_KEY` en el `.env`**
  (la clave se copiaba de un proveedor guardado): ahora pon `STT_PROVIDER=ia` y `STT_MODELO` (p. ej. el modelo de
  transcripción de tu proveedor) o vuelve a poner la clave. Aquella copia cogía el primer proveedor OpenAI de
  **cualquier** empresa (fallo de aislamiento, corregido).
- **Sin modelo fijo**: `CONTECFLOW_AI_MODEL` vacío por defecto (antes `claude-haiku-4-5`); sin modelo en el proveedor
  se usa el `predeterminado` del catálogo.
- **Del ticket al PR** acepta cualquier tipo del catálogo.
- El centro de IA (alta, tarjetas y pestaña Guía) sale del catálogo del servidor; fuera las listas fijas del
  frontend. Vigilante nuevo: `tests/test_ia_agnostica_vigilante.py`.

## Seguridad, SLA, SoD y RGPD de PENDIENTE 2, 3, 6 y 7 (04-12-2026; migraciones 262 y 263)

- **Documento colaborativo**: quien solo puede leer un documento ya no puede mandar cambios por el canal en vivo
  (antes el servidor reenviaba sus ediciones a los demás); solo recibe y comparte presencia.
- **Pausa de SLA desde facturación**: ya no adelanta los vencimientos además de pausar (contaba dos veces); usa la
  misma pausa que el ticket y deja historial.
- **SoD**: las reglas se retiran en vez de borrarse (quedan para auditoría); la comprobación por rol usa la matriz y
  los roles declarados (marcados «declarado»); la violación guarda quién la resolvió; la gravedad sale del riesgo.
  Ya no se muestran identificadores internos en la pantalla.
- **RGPD**: un solo registro (`gdpr_requests`) también para las solicitudes de BI (la migración 263 traslada las
  que estaban en ajustes); nuevo tipo **limitación** (art. 18) con lista de limitaciones vigentes y levantamiento con
  motivo; el autoservicio avisa a los administradores. Error nuevo `limitacion_ya_levantada`. Detalle: README §15.3.

## Mis datos personales (RGPD): autoservicio del interesado (04-12-2026; sin migración)

- **La persona pide sus derechos y ve el estado sin pasar por un administrador.** En el panel de perfil (pestaña
  Seguridad) y en el portal de clientes (Mi perfil → Mis datos personales): acceso, portabilidad, rectificación (con
  texto de qué corregir), supresión y limitación; lista con estado, fecha y plazo; descarga de la copia cuando una
  solicitud de acceso o portabilidad está completada. Rutas nuevas `/api/v1/mis-datos-rgpd/*` y
  `/api/v1/portal/mis-datos-rgpd/*`. El portal identifica al contacto por su correo (`subject_email`).
- Mismo registro (`gdpr_requests`) y plazo que el alta del administrador, que sigue tramitando: no se autoaprueba nada.
  El sujeto sale de la sesión, solo se ve lo propio, por empresa, con límite de frecuencia y auditoría común.
  Textos en es/en/zh (aplicación) y en los 8 idiomas del portal. Errores nuevos: `rgpd_solicitud_abierta`,
  `rgpd_rectificacion_sin_texto`. Detalle: README §15.3.

## OCR de documentos de serie, también en chino (03-12-2026; sin migración)

- La imagen Docker no traía `tesseract` (`CON_OCR=0` por defecto): un PDF escaneado o una imagen daba «No se pudo
  extraer texto del documento» y no se podía buscar ni preguntar sobre él. Ahora `CON_OCR=1` de serie, con español,
  inglés y **chino simplificado** (antes el idioma del OCR era «spa+eng» fijo en el código).
- **El almacén S3 no sabía leer un fichero** (`S3Service.get_file_bytes` no existía; el de disco sí): en Docker y en
  producción ningún documento se indexaba, ni funcionaban la descarga con marca de agua, las evidencias de auditoría y
  los documentos del portal. Añadido, con un test que obliga a que S3 y disco ofrezcan los mismos métodos.
- Ajuste nuevo `CONOCIMIENTO_OCR_IDIOMAS` (`spa+eng+chi_sim`): se usan solo los idiomas que tenga instalados tesseract.

## Traducciones revisadas al completo y vigilante en la suite (02-12-2026; sin migración)

- **Revisión de calidad de ~72 000 traducciones** (aplicación en/zh, portal en 7 idiomas, servidor) con Gemini Flash,
  validación automática, un segundo paso de juez y revisión humana: **247 correcciones** (significados erróneos,
  glosario, inglés de EE. UU., puntuación china). Detalle, glosario y cómo repetirla: [docs/I18N.md](docs/I18N.md).
- Ajustes avanzados: «Motor analítico» e «Índice de documentos» salían en castellano en inglés y chino (faltaban sus
  claves); el botón «Evaluar ahora» de las alertas inteligentes apuntaba a una clave inexistente; 4 claves duplicadas.
- **Vigilante unificado** en la suite (`frontend/src/__tests__/i18nVigilanteDeClaves.test.ts`): los detectores de
  traducciones dejan de depender de que alguien los lance a mano.

## Rendimiento medible: consultas por petición; ajustes y mapa de calor (02-12-2026; sin migración)

- **Consultas por petición**: cada línea de petición del registro lleva «· N consultas»; un aviso (WARNING) si pasa
  de `DB_QUERIES_WARN_PER_REQUEST` (100) y la métrica `contecflow_http_db_queries` (por ruta) para Grafana. Así las
  consultas en bucle se ven antes de que una pantalla vaya lenta (`app/core/consultas_por_peticion.py`).
- **Ajustes de la empresa**: caché por empresa en una consulta (`/settings/org-defaults`: 105 → 2 consultas).
- **Mapa de calor de reservas**: 990 → 27 consultas, 7,6 s → 0,3 s.

## Los ficheros de la app ya no se pierden al recrear los contenedores (02-12-2026; sin migración)

- **Pérdida de datos corregida**: en el stack Docker, lo que la app guarda en `/app/uploads` (adjuntos de las
  conversaciones del portal y del equipo, documentos sin S3...) vivía dentro del contenedor y **se perdía en cada
  `setup start`/`update`**. Ahora va en el volumen persistente y protegido `contecflow_uploads_data` (api y worker),
  que `setup` crea como los de PostgreSQL y S3 y que `docker-clean` no borra.
- Las copias (`setup backup`, `scripts/copia_docker.py`) incluyen ese volumen (`uploads.tar.gz`) y `restore` lo
  repone; las copias anteriores, sin esa pieza, siguen siendo válidas.
- Un adjunto cuyo fichero falta responde «Adjunto no encontrado» (404) en vez de un 500.
- **Previsión de recursos y planificador**: las horas por persona y semana se precargan de una vez (14 s → 0,2 s).

## Rendimiento: el filtro de empresa ya no multiplica ×16 cada consulta (02-12-2026; sin migración)

- El filtro de aislamiento entre empresas (`app/db/session.py`, `do_orm_execute`) creaba un criterio por cada uno de
  los ~580 modelos con empresa en CADA consulta: 124 ms por consulta frente a 7,6 ms sin filtro, la API al 300 % de
  CPU y pantallas que tardaban 40–140 s o no acababan de cargar (Previsión de recursos, Planificador → Asignación,
  mapa de calor de reservas). Ahora solo crea los de las tablas que aparecen en la sentencia (FROM, JOIN,
  subconsultas, alias, columnas sueltas); si no se puede saber, todos como antes. La seguridad no cambia: el criterio
  de una tabla ausente nunca se aplicaba. Medido: 124 → 15 ms. 764 tests de aislamiento en verde.
- Pendiente aparte (ya fallaba antes): `FlujoMotorViejo` está exento del filtro de empresa sin estar en el inventario
  de exenciones justificadas (`tests/test_tenant_filter_fail_closed.py`); se revisa en la suite completa.

## Iconos del kit, plan vacío de «Del ticket al PR» y setup que se recupera solo (02-12-2026; sin migración)

- **Tarjetas con el relleno del kit en todas partes**: 32 tarjetas usaban la variante sin relleno (`ds-card--plano`, para
  tablas, listas o gráficos) con contenido suelto, o la vaciaban y le volvían a poner relleno a mano; pasan a la estándar
  (31) o compacta (1): Control de cambios, Hub de IA, Motor semántico, Escenarios, Búsqueda, Ingresos, ALM y Plantillas
  de proyecto. Vigilante `frontend/src/__tests__/kitTarjetasSinRelleno.test.ts`.
- **Iconos del kit con el mismo tamaño en todas partes**: en Documentos las pestañas y Lista/Rejilla salían a 24 px
  porque la página no pasaba `size`. Ahora lo fija el kit (token `--icono-control`, 14 px) en pestañas, segmentado y
  chips; vigilante `frontend/src/__tests__/kitTamanoDeIconos.test.ts`.
- **«Del ticket al PR»**: si el agente falla al planificar (OpenCode sale con 0 y avisa con un evento de error), la
  ejecución queda fallida con «El agente de código ha fallado: …» (`ticket_pr_motor_error`); un plan vacío de
  cualquier motor, `ticket_pr_plan_vacio`. Antes llegaba a «pendiente de aprobación» con el plan vacío.
- **`setup start`/`update` se recuperan solos**: un corte puntual del constructor de imágenes se reintenta una vez, y
  la web se reinicia siempre tras el `up` (si la API se recreaba, nginx daba 502 hasta reiniciarla a mano).

## Vigilante de longitudes en los tests (02-12-2026; sin migración)

- Los tests (SQLite) fallan ya si se guarda un texto más largo que su columna `String(n)`, como haría PostgreSQL. Evita
  otro caso como el de Certificaciones (500 solo en producción). Pasado sobre la siembra demo completa: sin casos.

## IA desde los contenedores detrás de un proxy y prueba real de «Del ticket al PR» (02-12-2026; sin migración)

- **La app en Docker confía también en ejecución en las CAs del equipo** (antes solo al construir): detrás de un
  proxy que inspecciona TLS, las llamadas a la IA y a otros servicios fallaban con `CERTIFICATE_VERIFY_FAILED`.
  `deploy/Dockerfile.backend` deja `/etc/ssl/contecflow/ca.pem` (certifi + CAs del equipo si las hay) en
  `SSL_CERT_FILE`/`REQUESTS_CA_BUNDLE`.
- «Del ticket al PR» probado de verdad hasta el agente: GitHub App, repositorio, contenedores aislados y OpenCode
  funcionan; falta el PR por el proxy de la red de pruebas (detalle y pendientes en docs/integraciones/TICKET_A_PR.md §11.1).

## Dirección pública del stack Docker y pruebas del cuaderno y del MCP (02-12-2026; sin migración)

- **`PUBLIC_URL`** (nuevo, en `.env`; `setup` la rellena con la web local, `http://localhost:8080`): el compose la
  pasa como `FRONTEND_URL` y `BACKEND_URL`. Antes, en Docker, la app daba los puertos del modo dev (5173/8000) en la
  URL para conectar el MCP, los enlaces de los correos y los retornos de SSO. En producción, poner la dirección real.
- Probados en el stack Docker (PostgreSQL): **Mi cuaderno** (18 operaciones: cuadernos, secciones, páginas y
  subpáginas, contenido con tareas, búsqueda, notas rápidas, compartir, papelera) y **MCP** (credenciales de lectura
  y escritura, `initialize`, 63 herramientas, 6 de lectura con datos reales, la de solo lectura no puede escribir,
  token falso y credencial revocada rechazados). El MCP sigue apagado por defecto en cada empresa (se enciende en
  Configuración → Agentes de código).

## Certificaciones en PostgreSQL, service worker y construcción con poca memoria (02-12-2026; migración 261)

- **Certificaciones ya no da 500 en PostgreSQL.** La versión de dos marcos sembrados (IEC 62443, J-SOX) pasaba de
  40 caracteres; SQLite no lo comprobaba. Migración `261_version_de_marcos_mas_larga`: `cert_marcos.version`,
  `version_anterior` y `cert_correspondencias.version_marco` a 120.
- **Service worker v28:** solo atiende peticiones del propio origen (las de extensiones del navegador hacían fallar la
  caché), no guarda páginas de error como `index.html` y sin red siempre responde (antes la navegación se rompía con
  «Failed to convert value to 'Response'»).
- **`setup start`/`update` con el stack en marcha:** para api/worker/beat/web antes de construir y construye las
  imágenes de una en una; con 7,6 GB en Docker el constructor se quedaba sin memoria («rpc error ... EOF»).
- Corregido del cambio anterior: el motor SQLite (solo tests) recibía los ajustes del pool y la suite no arrancaba.

## Capacidad de la base y setup = producción (02-12-2026; sin migración)

- **La analítica ya no puede dejar sin conexiones al login.** Incidente en local: varias métricas lentas (hasta 189 s)
  ocuparon las 15 conexiones del pool por defecto y ni el login ni `/health` respondían. El motor analítico usa ahora un
  pool propio y limitado (`ANALITICA_POOL_SIZE`/`_MAX_OVERFLOW`/`_POOL_TIMEOUT`) y puede ir a una réplica de lectura
  (`ANALITICA_DATABASE_URL`); si se llena, esa consulta responde «El motor analítico está al máximo de consultas a la
  vez» (503) y el resto sigue. El pool principal es configurable (`DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_TIMEOUT`,
  este a 10 s: error rápido en vez de cola). Dimensionado y PgBouncer: [DESPLIEGUE §H](docs/DESPLIEGUE.md).
- **`setup.bat` y `setup.sh` levantan por defecto el stack Docker completo, igual que producción**: `install`, `demo`,
  `clean`, `start`, `stop`, `status`, `update`, `check`, `backup`, `restore`. Controles previos (Docker —en Windows se
  instala con winget si falta—, WSL2, Compose ≥ 2.20, memoria, disco, puertos libres, modo dev arrancado). `update`:
  `git pull` si no hay cambios locales, copia de seguridad previa obligatoria, imágenes nuevas, migraciones y salud.
  Copias del stack en Python (`scripts/copia_docker.py`), también en Windows. Los nombres `docker`, `docker-stop`,
  `docker-status` siguen valiendo.
- **Modo programador `setup dev ...`**: el flujo anterior (API y web en el equipo con recarga en caliente), siempre con
  PostgreSQL y Redis en Docker. **SQLite ya no es una base de trabajo**: si el `.env` apunta a una, se pasa a PostgreSQL
  con aviso y el fichero se deja intacto (sus datos no se migran); sin Docker el setup para, ya no cae a SQLite.

## Prueba general final, grupo 2: CMDB, costes, capa API y vigilantes (02-12-2026; sin migración)

- **CMDB de software: cambiar la versión de una instalación ya no da 500.** La línea del historial del CI
  (`historial.sw_version`) lleva sus propios «antes/después» y chocaban con los argumentos de la función que la anota.
- **Vista 3D de la CMDB:** el radio de impacto de un CI que no existe (o de otra empresa) responde 404 (desde D-14 usa
  el recorrido de impacto común); antes respondía 200 vacío.
- **Capa API sin acceso a base (otra vez a cero):** las consultas que habían vuelto a los endpoints (chat de analítica,
  flujo SSE de analítica, métricas por la ruta antigua, exportación de BI, vaciar papelera, descarga de ficheros de
  documentos, PRs de Git con código de tarea, exportación de revisiones de acceso, historial de competencias, registro
  de sesión y rastro del cambio de empresa) viven en sus servicios. Sin cambio de comportamiento; el nombre de la
  campaña exportada se busca ya dentro de la empresa.
- **Capacidades:** las rutas de certificaciones y del índice de documentos usan la capacidad literal del catálogo
  (los barridos de permisos leen el literal); mismas capacidades que antes.
- **Commits sin deshacer:** al fallar la nota de sincronización contable o el rastro del cambio de MFA de una empresa,
  la sesión se deshace en vez de quedar con la transacción fallida.
- **Medida de complejidad:** `scripts/audit_complejidad.py` falla si ruff no está instalado; antes devolvía una medida
  vacía y el vigilante pasaba sin medir nada (instalar `requirements-release.txt`).

## Prueba general, grupo 3: aislamiento, sesiones, ajustes y vigilantes de seguridad (01-12-2026; sin migración)

- **Cambiar de empresa en la sesión (`/auth/switch-organization`) ya no da 500.** La sesión nueva nacía con la
  empresa de la ficha mientras la petición seguía en la de origen y la guarda de escrituras entre empresas cortaba
  el guardado. Ahora la sesión (`user_sessions`) es de la empresa en la que se entra, también al elegirla al entrar.
- **`GET /settings/general` ya no da 500 ni copia los valores de fábrica en cada empresa.** La siembra de los
  valores de fábrica (nombre, cierre por inactividad) se sellaba con la empresa de quien abría la pantalla; ahora son
  filas globales de verdad (`fila_de_plataforma`).
- **Auditoría común de escrituras sin falsos positivos:** un PATCH que no cambia nada (p. ej. `require_mfa` al valor
  que ya tenía) ya no deja una entrada `API_WRITE`.
- **Retirada del motor viejo de flujos (M4/M5):** su tabla de estado (`flujos_motor_viejo`, dos filas de toda la
  instalación) se declara exenta del filtro de empresa con su motivo; antes, leída desde una petición, lanzaba el
  error de aislamiento y el motor nunca constaba retirado.
- **Prueba de la integración «Microsoft Teams (notificaciones por canal)»:** comprueba la dirección del webhook (HTTPS
  y host público) sin publicar nada en el canal (es/en/zh).
- **ABAC:** `/api/v1/analitica` (generador único de informes, métricas y SQL validado) hereda el recurso `report` del
  retirado `/reports`; `/plataforma` (solo superadmin) y `/portal-call-recording` (cliente del portal y operador con
  capacidades) quedan fuera con su motivo escrito.
- **Errores con código:** 14 `ValueError` de texto libre pasan a `ErrorConCodigo` (mismo texto en `detail`); códigos
  nuevos `etiqueta_privada_sin_duena` y `etiqueta_de_espacio_sin_espacio`, entidades `grabacion` y `transcripcion`
  (es/en/zh). Etiquetas es/en/zh de 11 ajustes dinámicos de Documentos y del índice de conocimiento.
- Sin cambio de comportamiento: 44 `except Exception` silenciosos dejan rastro en el log (codemod
  `scripts/codemods/except_silenciosos.py`, con su detección de `import logging` corregida); 13 `commit()` de la capa
  API pasan a sus servicios (exportaciones, versiones de BI, siembra de Certificaciones, reindexado, papelera y
  versiones de Documentos, ficha del auditor externo); el webhook de DocuSign consulta la empresa fuera del bucle.
- Tests al día con cambios deliberados de la ronda: claves ajenas activas en `conftest` (las empresas y personas de
  cada prueba se dan de alta), el subcontratado de prueba pasa a ORG_A en `seed_multitenant`, rutas anónimas por
  enlace del auditor externo (ya documentadas en docs/seguridad/rutas_anonimas.md), aviso «IA y conectores» del
  catálogo y enlaces a Configuración por `AvisoDeConfiguracion`.

## Prueba general, grupo 1: flujos en BPMN, tickets y portal (01-12-2026; sin migración)

- **«Ejecutar ahora» de un flujo de automatización vuelve a contar los fallos.** Desde que los flujos arrancan en
  el motor BPMN (P4), un paso que fallaba (p. ej. un comando de Terraform fuera de la lista permitida) dejaba la
  instancia en reintento y la respuesta decía `errors: 0`. Ahora cuenta en `errors` toda instancia con algún paso
  fallido en esa pasada o que acaba `failed`, como la cola vieja ([docs/BPM.md](docs/BPM.md) §15).
- **Dar acceso al portal con un cliente de otra empresa da `404 cliente_no_encontrado`.** Antes, si el cliente no
  era visible (otra empresa, o un superadmin con otra empresa elegida), el acceso se creaba igual en la empresa de
  quien lo daba, colgado de un cliente ajeno.
- **Un superadmin con empresa elegida ya no recibe un 500 tras guardar.** Al recargar su propia ficha (de otra
  empresa) después del `commit`, la sesión la filtraba y daba `ObjectDeletedError` con la operación ya hecha.
  Las recargas de objetos que ya están en la sesión no se vuelven a filtrar (`TenantSession.execute`, como ya
  hacía el escuchador `do_orm_execute`).
- Tests al día con cambios deliberados de la ronda: claves ajenas activas en `conftest` (las empresas y productos
  se dan de alta antes que sus filas), textos por idioma de la validación del diseñador, segregación común en la
  aprobación del diseñador (quien lanza no aprueba), historial del ticket en la auditoría común (256), campos
  dinámicos en `frm_envios` (242) y vectores de la KB en el índice común (F4).

## Prueba general: accesos a informes, máscaras RGPD, tarifas y fecha de la empresa (01-12-2026; sin migración)

- **Ver y exportar un informe vuelve a quedar en Gobierno del dato → Accesos.** Desde que se retiró `/reports/*`
  (30-11-2026) nadie registraba los accesos y la pantalla de accesos BI salía vacía. Ahora ejecutar y exportar un
  informe del generador único (`/api/v1/analitica/informes/{clave}/ejecutar|exportar`) deja `view`/`export` en la
  auditoría común, con el nombre del informe (nunca su id).
- **Las máscaras RGPD de campo se aplican otra vez.** Solo las aplicaba el constructor de entidades retirado; desde
  entonces se guardaban y ninguna salida las respetaba. La exportación de proyectos (Exportación de datos, CSV/XLSX)
  aplica las del conjunto `projects` (ocultar, suprimir o seudonimizar).
- **Excepciones de tarifa:** el cliente y el proyecto tienen que existir y ser de la empresa de la tabla; antes se
  aceptaba cualquier id (con las claves ajenas activas era un error 500; sin ellas, una excepción colgada de un
  cliente o proyecto ajeno). Ahora `404` con `cliente_no_encontrado` / `proyecto_no_encontrado`.
- **Reparto de gastos:** el modelo declara la relación con su gasto; un gasto y su reparto guardados a la vez ya no
  pueden insertarse en orden inverso (fallaba con las claves ajenas activas, también en PostgreSQL).
- **Fecha de la empresa, no la del servidor,** en siete sitios que aún usaban `date.today()`: periodos de los
  informes, serie de las alertas declarativas, vigencia de evidencias de certificación, métricas calculadas, contexto
  del asistente de preguntas, ausencias del panel y fecha por defecto de las políticas de tickets.
- Tests al día con cambios deliberados de la ronda (claves ajenas activas en `conftest`, textos por idioma, cabeceras
  de exportación en el idioma de quien descarga, tablas unificadas en 238/251, SLA en la auditoría común de la 256).

## Arquitectura: sin ciclos escondidos y sin esperas de red escritas a mano (01-12-2026; sin migración)

Sin cambio de comportamiento. `tests/test_auditoria_2026_11_arquitectura_c4.py` estaba en rojo:

- **22 imports dentro de funciones que cerraban un ciclo → 0.** La pieza compartida pasa a un módulo propio que
  los dos importan arriba: `app/api/auditorias_ficheros.py` (leer la subida con el tope de la empresa y responder
  con un fichero; lo usan `auditorias`, `auditorias_sin_conexion`, `auditorias_externos` y `auditorias_portal`),
  `app/core/entornos_admitidos.py` (`ENTORNOS_SEGUROS`, `ALIAS_DE_ENTORNO`; solo datos, para `Settings`,
  `entorno.py` y los scripts de setup), `app/services/auditorias/nucleo.py` (`ahora`, `hoy`, `iso`, `fecha`,
  `fecha_hora`, `tipo_de`, `participa`, `visible`, `cargar`, `TERMINADOS`) y `auditorias/sincronizacion.py`
  (`registrar_sincronizacion`), `certificaciones/contecflow_proveedor_datos.py` (`datos()`),
  `conocimiento/fuentes/_base.py` (`Origen`, `EN_PAPELERA`), `app/services/rotulos.py` (`Rotulos`,
  `etiqueta_de_*`; `textos_de_salida_etiquetas.py` queda solo con datos) y `webhooks_entrantes/registro.py`
  (`@procesador`). Todos los importadores, al día.
- **Esperas de red a mano → ajustes:** Slack (`integrations.py`, 2) y el código por correo de los identificadores
  reclamables (SMTP) con `outbound_http_timeout(default=<la de siempre>)`; el servidor local de transcripción
  (`conocimiento/medios.py`) con `outbound_ai_timeout(db, default=3600)`. Mismo valor mientras no se fije el ajuste.
- **El test distingue los subprocesos locales** (`subprocess.run/check_output/check_call/call/Popen`,
  `.communicate`): LibreOffice, ffmpeg, ffprobe, whisper y `git describe` no son esperas de red. Salen de la lista
  de excepciones las cuatro entradas que estaban solo por eso.

## Buzón del Service Desk por Microsoft Graph: errores claros (01-12-2026; sin migración)

- La prueba de conexión del buzón con protocolo Microsoft 365 (Graph) daba el aviso genérico de IMAP («revisa servidor, puerto, usuario y contraseña») y parecía que intentaba IMAP. Ahora cada respuesta de Graph tiene su mensaje en es/en/zh: 401 → token o secreto (`buzon_graph_token`), 403 → falta el permiso de aplicación `Mail.Read`/`Mail.ReadWrite` con consentimiento o una directiva de acceso de Exchange (`buzon_graph_sin_permiso`), 404 → el buzón no existe o no tiene licencia (`buzon_graph_no_existe`). `app/services/service_desk/buzones.py`.

## Cierre: setup.bat = setup.sh, línea base multitenant y medición de docling (01-12-2026; sin migración)

**setup.bat y setup.sh iguales (cierre 3k).** Comparados comando a comando, hacían cosas distintas; ahora tienen los
mismos comandos y alias, los mismos pasos en el mismo orden y los mismos mensajes, y lo común vive en Python:

- `scripts/preparar_local.py` (nuevo): `env` (crea el `.env` desde `.env.example` si falta o está vacío y rellena
  solo lo que falta o es un marcador), `infra` (PostgreSQL y Redis en Docker para el modo local, en los dos
  lanzadores), `base` (quick_check de SQLite, migraciones, comprobación del esquema, rol de aplicación y pgvector) y
  `aviso-docker` (al parar). `scripts/docker_stack.py limpiar` (nuevo) hace `docker-clean` para los dos;
  `docker-stop` usa `docker_stack.py parar`.
- `setup.sh` gana `install`, `start demo|clean`, `SETUP_INIT_MODE`, `help`, los alias (`seed`, `zero`, `cero`,
  `admin-only`, `admin_only`) y el error ante un comando desconocido; ya no rehace `contecflow.db` cuando la base del
  `.env` es otra; falla si el frontend no responde en 300 s (antes seguía) y el mensaje del backend dice 600 s (decía
  60); limpia la caché de Vite también por `.ts`/`.tsx`; espera sin `curl` (Python) y comprueba los puertos también
  en IPv6; lanza cada proceso en su propio grupo y al parar mata el grupo entero (medido en Linux sin `lsof`: Vite
  seguía vivo en el 3000 tras `./setup.sh stop`); Vite con `--strictPort` en los dos (si el puerto está ocupado,
  falla en vez de irse a otro).
- `setup.bat` gana PostgreSQL y Redis en Docker para una instalación nueva (como `setup.sh`), `CF_POSTGRES_PORT`,
  `CONTECFLOW_INFRA_DOCKER` y el aviso de contenedores en marcha al parar; ya no escribe secretos de desarrollo FIJOS
  (`CLIENT_PORTAL_SECRET`, `SECRET_KEY`) si faltan (ahora aleatorios), no migra dos veces al instalar ni imprime
  `contecflow2024!` en la cabecera.
- **Contraseñas del `.env`** (decisión del usuario): si faltan, se generan; una que existe no se cambia en desarrollo
  o pruebas aunque sea débil (solo se avisa); fuera de desarrollo/pruebas, una débil se sustituye y se dice. El 01-12,
  mientras se editaba, un `setup.bat demo` lanzado a la vez regeneró `SUPERADMIN_PASSWORD` y `DEFAULT_USER_PASSWORD`
  del `.env` local (eran `contecflow2024!`; ya devueltas): por eso esta regla, y `setup.bat` se edita siempre de forma
  atómica (temporal + sustitución).
- **Base con datos, nunca cambiada en silencio**: el modo local solo pasa a PostgreSQL de Docker en una instalación
  nueva (SQLite sin usuarios); una SQLite con datos se conserva. Si el `.env` apunta al PostgreSQL de Docker y Docker
  no responde, se para (antes `setup.sh` volvía a SQLite: una base vacía).
- Los valores admitidos de `ENVIRONMENT` están una sola vez en `app/core/entorno.py` (`ALIAS_DE_ENTORNO`); los usan
  `Settings` y los lanzadores.
- **Probado**: en Windows, `setup.bat stop` y `setup.bat start` sobre la base local existente (SQLite en la 259): migraciones al día, esquema completo, modo integrado sin Redis, `/health` 200 y web 200, y `setup.bat stop` deja libres el 8000 y el 3000 (repetido al final con los últimos cambios del `.bat`: `--strictPort` y avisos `[WARN]`). En Linux, dentro de un contenedor `python:3.12-slim` con Node 24 y el repositorio montado (`.venv` y `node_modules` en volúmenes aparte, base SQLite nueva en `/tmp` con `DATABASE_URL`): `./setup.sh clean` desde cero (entorno virtual, dependencias, `.env` desde el ejemplo, esquema creado y marcado, solo admin, API y web arriba: `/health` 200, web 200), `./setup.sh stop` (ningún proceso vivo), `./setup.sh start` (aplicó además la 260 que otro trabajo acababa de añadir), `backup`, la ayuda (sale con 1), un comando desconocido (`[ERROR] Opción desconocida`) y `docker-status`/`docker-clean` sin Docker (error claro). `./setup.sh docker` no se lanzó desde el contenedor (compartiría el daemon y los volúmenes `contecflow_*` del equipo, con los datos reales de PostgreSQL; el modo Docker es el mismo `docker_stack.py` en los dos y se probó entero en la prueba general). Tests de los lanzadores: 64 en verde.
- Docs: README §2 y §3 (reescrita: una sola tabla de comandos, pasos comunes y lo que cambia por sistema),
  `docs/DESPLIEGUE.md` («Lanzadores setup.bat y setup.sh: iguales»). Test adaptado: `tests/test_docker_stack.py`
  (los volúmenes los crean los scripts comunes).

**Línea base multitenant (punto 9).** `scripts/tenant_audit_baseline.txt` regenerada con `scripts/audit_tenant_isolation.py` (2061 → 2962 entradas). Hallazgos nuevos frente a la base anterior: 1287 (386 de la base ya no aparecían y salen). Se buscaron los que se ejecutan en un contexto SIN filtro de empresa (dentro de `sin_filtro_de_tenant`, `contexto_de_sistema` o `declarar_sistema`): 12, revisados uno a uno. **Una fuga real, arreglada**: el borrado RGPD de los paneles de BI (`bi_collaboration_service/rgpd.py`) tachaba «resuelto por» (un nombre, no un id) también en comentarios de homónimos de OTRAS empresas; ahora solo en las empresas de la persona (ficha y pertenencias), con filtro explícito (test nuevo en `tests/test_motor_analitico_f5b.py`, escrito pero sin poder ejecutarlo hoy: la fixture `seed_multitenant` falla al limpiar —`DELETE FROM organizations`, clave ajena— con el trabajo de `conftest` en curso de otro agente; le pasa igual al test RGPD de paneles que ya existía). Los otros 11 quedan con su motivo (RGPD por `user_id`, retirada del motor viejo de flujos, verificación de la firma de Slack antes de saber la empresa…). Los demás corren en una petición o en una tarea por empresa (`en_cada_organizacion`, `como_organizacion`): los acotan el filtro de empresa de la sesión (`do_orm_execute`) y RLS; quedan clasificados por tipo (por id, por padre, listado) con su motivo, sin lectura línea a línea. La línea base admite ahora `  ## motivo` y comentarios, `--write-baseline` los conserva (`--motivo` para lo nuevo) y escribe en LF; la salida no rompe en la consola de Windows. `--strict`: 0 nuevas.

**docling (decisión con números).** Medido con 21 PDF públicos (artículos a dos columnas con tablas, formularios del IRS, normas, informes con tablas y patentes escaneadas; 5 primeras páginas de cada uno, 96 en total) con el extractor del índice tal cual: `pypdf` 323 433 caracteres en 5,3 s y 42 MB de pico; `pypdf`+tesseract 323 745 en 11,9 s; docling 2.155 331 842 (+2,6 %), 71 tablas como tabla (pypdf 0), 3 075,9 s (32 s por página, ~580 veces más) y 2 522 MB de pico, sin fallos. Además, `docling==2.15.1` (lo fijado) no funcionaba (import roto con el docling-core que resolvía pip: el índice caía siempre a pypdf) y al instalarse bajaba `huggingface_hub` y `transformers` contra `requirements-ml.txt`, también en la imagen Docker; ninguna versión de docling cabe con los pines actuales (`httpx==0.27.2`, `typer==0.24.1`, `huggingface-hub==1.9.0`). **Decisión**: no se activa de serie y sale de `requirements-documentos.txt` (la imagen deja de instalarlo); `CONOCIMIENTO_DOCLING` se queda como opción (sin docling instalado no hace nada). Tabla completa, lectura y lo que haría falta para usarlo en `docs/DOCUMENTOS.md` §27.5.1. De paso, `test_imagen_sin_curl_y_prometheus_sin_lifecycle` se adapta a los paquetes opcionales de la imagen (ffmpeg, LibreOffice, tesseract: sin recomendados, listas limpias, sin curl) y el comentario del Dockerfile deja de decir que LibreOffice va apagado.

## Cierre: BPM contra el código, GRC, IP del auditor externo y documentación (01-12-2026; migración `260_ip_de_accesos_externos`)

- **BPM (lo que se ve en /bpm)**: un proceso sembrado y sin editar se pinta con el diagrama del catálogo del
  frontend, y 32 de los 33 con diagrama propio enseñaban una plantilla que no era lo que hace la herramienta. Rehechos
  desde el código, en es/en/zh, con sus ramas (aprobar/rechazar sin el autor, listas de espera, bloqueo legal, falso
  positivo, reabrir, caducidad); corregidos también los pasos de la semilla de 11 procesos antiguos (`grc_audit` pasa a
  ser «Segregación de funciones y permisos (GRC)»). Ningún paso sembrado enseña nombres técnicos. Detalle:
  [docs/BPM.md](docs/BPM.md) §13. Vigilantes en `tests/test_bpm_catalogo_traducible.py`.
- **RGPD de la IP del auditor externo**: desde la 243 la IP de cada consulta por enlace iba en la cadena de auditoría,
  sin plazo y sin poder suprimirse. Ahora vive en `ip_de_accesos_externos` (plazo `EXTERNAL_ACCESS_IP_RETENTION_DAYS`,
  365 días por defecto; supresión del auditor; bloqueo legal, tipo `ip_de_accesos_externos`) y la cadena guarda una
  referencia y una huella con clave, así que sigue verificándose. Las consultas anteriores a la 260 conservan la IP en la
  cadena (base legal documentada). Decisión, base legal y ficha para el registro de tratamientos:
  [docs/seguridad/ip_de_accesos_externos.md](docs/seguridad/ip_de_accesos_externos.md). Ajuste nuevo es/en/zh.
- **IP real tras el proxy**: 10 rutas (entre ellas la del auditor externo de Certificaciones, firma electrónica, Jira,
  Git, voz, canales, bots y CAB) guardaban `request.client.host`, que detrás de nginx es la IP del proxy; ahora usan el
  extractor común `ip_del_cliente` (proxies de confianza), como pedía la auditoría (01 B9) y su test.
- **Copia previa de las migraciones destructivas**: el detector (`scripts/copia_antes_de_migrar.py`) solo miraba el
  cuerpo de `upgrade()` y `op.`/`batch_op.`: nueve revisiones que borran (147, 170, 174, 182, 200, 206, 208, 221 y
  226) se aplicaban sin copia automática. Ahora sigue las funciones a las que llama `upgrade()` y reconoce cualquier
  `.drop_table`/`.drop_column` y los borrados de SQLAlchemy Core; `alembic/NAMING_CONVENTION.md` y su test, por id de
  revisión.
- **Documentación**: [docs/DESPLIEGUE.md](docs/DESPLIEGUE.md) §B.2 con todas las revisiones 214–260 y la lista de
  destructivas corregida; README con la cabeza y el recuento reales (207 revisiones, `260_ip_de_accesos_externos`);
  [docs/WORKER_TASKS.md](docs/WORKER_TASKS.md) con las 71 entradas del calendario y las 81 tareas (faltaban cuatro);
  [docs/REFERENCIA_DE_AJUSTES.md](docs/REFERENCIA_DE_AJUSTES.md) y `.env.example` con el ajuste nuevo y las familias
  `DOCUMENTOS_*`/`CONOCIMIENTO_*`. Los «sin probar» de los manuales de lo que pasó la prueba general del 01-12-2026
  (`c2eebd3f`) dicen ya que está probado; en este registro las entradas antiguas conservan su texto de entonces: todo
  lo que dicen «sin probar» hasta la entrada «Prueba general» entró en esa prueba (tests de lo tocado, en verde;
  recuentos en docs/auditoria/PENDIENTE.md §8, 3s). Las pruebas contra servicios reales que esos
  textos excluyen (NVD, IMAP, STT…) siguen sin hacerse.

## Cierre: claves ajenas en la suite, guardas por constante y avisos de estilo (01-12-2026; sin migración)

- **Compartir un panel de BI** (`POST /bi/collaboration/dashboards/{clave}/shares`): el destinatario tiene que ser
  una persona de la misma empresa; un id de otra empresa o inexistente responde 404 `no_encontrado` (antes se
  aceptaba cualquier id y, con claves ajenas, daba 500).
- **Orden de los adjuntos** (justificantes de gastos y demás documentos de módulo del gestor): la fecha de alta del
  documento la pone la aplicación con microsegundos. En SQLite era la del servidor, con resolución de segundo: dos
  adjuntos subidos en el mismo segundo salían en orden al azar.
- **Pantallas**: el selector de prioridad del formulario público de solicitudes usa el estilo del kit (sin estilo
  propio); tooltips de Burnup/velocidad y del panel del agente desde las constantes comunes de gráficos; tamaños de
  letra de ejes con los tokens (`--text-2xs|xs|sm`, mismos píxeles); espaciados con tokens (mismos píxeles).
- **Pruebas**: la suite de SQLite corre CON claves ajenas (`PRAGMA foreign_keys=ON` al conectar; antes se pedía dentro
  de una transacción y no surtía efecto). Los detectores de guardas reconocen `requiere_capacidad(CONSTANTE)`: 6 rutas
  más se sondean (1601 pares; «sin sujeto autenticado» baja de 85 a 79).

## Prueba general, cierre: nombres sin definir en el servidor y comprobaciones del frontend (01-12-2026; sin migración)

Arreglos de la prueba general final que cambian comportamiento:

- **Servidor (NameError en ejecución)**: `texto` (catálogo de textos de salida) se usaba sin importar en
  `client_service` (borrar un cliente con dependencias y mensajes de éxito), `ai_copilot_service` (anomalías de
  imputación), `custom_fields_service`, `expense_service` y `automations_service/reglas` (borrar una regla): esas
  operaciones daban 500. Ahora salen en el idioma de la petición.
- **Externos**: el trabajo diario `caducar_accesos` fallaba al avisar al responsable interno de un acceso caducado
  (`uid` sin definir); el aviso sale en el idioma del responsable.
- **Ficha de PIR**: una persona que ya no está en la lista salía con su id; ahora sale «persona no disponible».
- **Rutas antiguas** (`/data-explorer`, `/report-builder`, `/chat/admin`): dejan de estar declaradas como pantallas
  protegidas; son redirecciones (`rutasAntiguas.ts`) y la pantalla de destino aplica su propio permiso.
- **Vacíos de lista al kit**: «sin preguntas» de las evaluaciones y «sin evaluaciones» de la ficha de proveedor usan
  `EmptyState` compacto.
- **Hub de IA**: el módulo `conocimiento` (Documentos: preguntas con cita) tiene nombre en es/en/zh.
- **Diccionarios**: quitadas cuatro claves duplicadas de `err_srv` (`aud_ia_*`, `frm_respuestas_incompletas`).

## Prueba general, grupo C: auditorías, formularios, GRC/BPM, multitenant y migraciones (01-12-2026; migración `259_coste_de_preguntas_en_numeric`)

Arreglos de la prueba general final que cambian comportamiento:

- **Auditorías F5 (externos)**: sin fila de configuración de la empresa, conceder un acceso a un auditor externo
  o leer/guardar la configuración de externos daba 500: los valores por defecto (`externos_codigo`,
  `externos_max_dias` 30, `externos_intentos_max` 5) no estaban en `DEFECTOS`. La fila de configuración se da de
  alta en un solo sitio (`datos.config_para_guardar`), no en cuatro.
- **Formularios publicados**: la guarda del ORM (`app/db/formularios_congelados.py`) no vigilaba las versiones
  publicadas (comparaba `grupo is session.dirty`, que nunca es cierto): ahora cambiar la huella, el número, los
  idiomas o quién/cuándo se publicó una versión publicada se corta con 409 `frm_version_congelada`, como decía la
  documentación (docs/AUDITORIAS.md §10.4).
- **Teams en las configuraciones de canal**: el webhook de Teams (`microsoft.teams_webhook`, donde lo dejó la
  migración 232) no estaba en el registro de credenciales: guardarlo o leerlo daba «campo desconocido». Entra en el
  registro como proveedor propio (distinto del de M365 BI, `ms_graph`).
- **GRC**: la matriz por defecto ya no siembra el módulo `reports` (sus rutas se retiraron con el constructor único
  de informes y sus casillas no gobernaban nada). No se pasó a `analitica` a propósito: el «no» de `employee`
  habría cerrado la analítica.
- **Trabajos de fondo**: la carga del almacén analítico va empresa a empresa con `en_cada_organizacion` (sesión y
  contexto de cada una), el alias `bi_scheduled_delivery_run` también, y el reloj común de flujos queda declarado
  «por fila». Fuera `almacen.cargar_todas`, que recorría las empresas a mano.
- **Motor BPMN**: la hora de cada paso es estrictamente creciente en el proceso; con un reloj de poca resolución
  (Windows) dos pasos empataban y el historial y el nodo en curso de un flujo con error salían desordenados.
- **Capa HTTP fuera de los servicios**: la traducción de las respuestas de Certificaciones (`RutaTraducida`) vive en
  la ruta del API (el servicio solo traduce el JSON); el vigilante de conexiones vivas reconoce la desconexión sin
  importar Starlette.
- **Auditoría**: `audit_log` acepta un sujeto sin `full_name` (servicios que auditan en nombre de un proceso).
- **Semilla de ALM**: los fabricantes de ejemplo toman el código `SUB-` de la numeración común (`next_sub_code`,
  que admite la empresa explícita).
- **Evaluaciones de desempeño**: las preguntas del cuestionario (motor común) llevan la empresa de su fila.
- **Catálogo BPM**: «Predicción de sobrecoste» sin el identificador interno en la descripción; el diagrama lineal
  del chat del portal tiene sus 9 pasos.
- **Migraciones antiguas** (sin cambio de esquema): la 092, la 161 y la 189 ya no se paran en una cadena desde cero
  sobre SQLite cuando la tabla o la columna ya no existen (la cadena vuelve a llegar a la 200 sobre una base vacía); las 2f165b37, 086, 097, 162 y 171 declaran `down_revision` sin
  anotación de tipo (las herramientas que leen la cadena por texto veían cinco cabezas falsas). Las claves ajenas
  compuestas del tipo de auditoría declaran `ondelete="NO ACTION"` (igual que en la base: sin migración).
- `.env.example`: `CELERY_COLA_DOCUMENTOS`, `FLUJOS_PLAZOS_EN_HORARIO_LABORAL` y `FLUJOS_EN_MOTOR_BPMN`.
- **Migración 259**: `analitica_preguntas.coste` (coste de IA de una pregunta al motor analítico) pasa de `Float`
  a `Numeric(18, 6)`, como el resto de costes de IA; los valores se conservan.

## Prueba general, grupo A: chat del portal, conocimiento, gestor documental, Service Desk e integraciones (01-12-2026; sin migración nueva)

Arreglos de la prueba general final que cambian comportamiento:

- **Portal de clientes**: dar de alta un usuario del portal (y con ello el chat del portal, las llamadas, la
  grabación con consentimiento, los adjuntos y la valoración de respuestas) devolvía 500: el mensaje de
  confirmación usaba el catálogo de textos sin importarlo. Lo mismo en el panel del cliente, el borrado de
  etiquetas, columnas, planes, calendarios y festivos de la CMDB/wiki y el aviso «sin empresa destinataria» del
  multicanal del Service Desk.
- **Bots de Slack y Teams**: cualquier comando de alguien sin usuario único, y `verificar`/`vincular`, daban 500
  (el texto del mensaje tapaba la función de textos). Vuelven a contestar en el chat.
- **Avisos del Service Desk**: sin SMTP configurado, cada evento de ticket fallaba (y se deshacía lo que el flujo
  hubiera hecho, p. ej. pasar a «en curso»); ahora el correo no sale, se anota el motivo y el resto sigue.
- **Jira**: guardar la conexión de tareas por primera vez daba 500 (la fila se escribía antes de tener la clave
  del proyecto).
- **Credenciales globales** (`org_id` vacío, superadmin): se guardaban con la empresa de la sesión; ahora quedan
  globales de verdad (respaldo de e-firma y del resto del almacén común).
- **CMDB**: cambiar un CI desde la pantalla daba 500 al anotar el historial de cada campo.
- **Gestor documental**: un documento sin clasificación propia no salía en la lista para quien lo ve por
  dirección o por proyecto, aunque la ficha sí lo abría (comparación con NULL en SQL). Ahora la lista y la ficha
  dicen lo mismo.
- **Wiki**: borrar una página borra sus enlaces de etiquetas también donde la base no aplica la cascada.
- **Suscripciones push**: reasignar un endpoint que era de otra empresa daba 500; la entrada de auditoría de la
  otra empresa se escribe declarándolo (`con_empresa`).
- **Certificaciones**: generar el proyecto desde una plantilla con documentos daba error (dato `{clave}` del texto).
  Los textos del servidor admiten ya datos llamados `clave` o `idioma`.
- **Presupuestos y Nexus**: el aviso de presupuesto sin disponible o por encima del techo, y el modo degradado del
  agente, fallaban al construir su texto.
- **Conocimiento**: la clasificación «IA local» usa la del guardia central de salidas (`es_ip_de_red_local`); la
  llamada al servidor de transcripción local queda declarada en docs/seguridad/entrada_y_salida.md.
- **Migraciones** (sin revisión nueva): la 252 guarda `NULL` y no el JSON `null` en los datos vacíos (su
  comprobación fila a fila fallaba) y la 226 lee las columnas con su propia conexión. docs/DESPLIEGUE.md lista las
  destructivas desde la 225 con su revisión completa.

## Prueba general, grupo B: motor analítico, salidas legibles y textos (01-12-2026; sin migración)

Arreglos de la prueba general final sobre el motor analítico (F1–F5b), las salidas legibles y los textos del servidor.

- **Seguridad del motor analítico**: la política del SQL libre no veía el `FROM` de cada `SELECT` con la versión de
  `sqlglot` instalada (30.x llama `from_` a esa parte), así que una columna sin calificar (`SELECT SUM(coste) FROM
  ana_v_imputaciones`) se aceptaba aunque fuera salarial o personal y quien preguntaba no tuviera la capacidad
  (`costes.ver`, `analitica.datos_personales`). Ahora se rechaza con `analitica_columna_no_permitida` (403), como dice
  docs/MOTOR_ANALITICO.md §5.
- **Motor analítico**: todas las respuestas con recibo fallaban con «El motor analítico ha fallado» (el recibo usaba el
  catálogo de textos sin importarlo): preguntas, Nexus, MCP, informes, proyecciones y presupuestos vuelven a responder.
  Las 133 series de las alertas como métricas (`serie_*`) devolvían siempre cero filas (un `return` fuera de su `if`):
  vuelven a dar la misma cifra que la alerta. Las etiquetas y descripciones de las métricas del catálogo
  (`gobierno.py`) volvían a pasar por el catálogo de textos en lugar de por su traducción (`*_i18n`).
- **Exportar** una métrica o un informe con varios bloques: la cabecera de las columnas fijas (`Concepto`, `Valor`,
  `Métrica`) sale en el idioma de quien exporta (antes «Etiqueta»/«Valor» en castellano en cualquier idioma).
- **Bloqueo legal de los comentarios de paneles de BI**: tipo nuevo `dashboard_comments` (por comentario, autor o
  panel; es/en/zh). El borrado RGPD de una persona fallaba con un error interno; ahora tacha sus comentarios y, bajo
  bloqueo, deja el texto sin autor (el bloqueo se mira antes de quitar el autor).
- **Sin ids a la vista**: el PR, el commit y el cambio ITSM de «Del ticket al PR» ya no llevan el identificador interno
  de la ejecución: dicen la rama y la referencia del ticket o tarea. Los ingresos por contrato de un contrato que ya no
  existe salen como «Contrato desconocido» en lugar de su id.
- **Textos**: la descripción de la fila de ajustes de los conectores de BI ETL y de Office 365 sale del catálogo
  (es/en/zh); las certificaciones tienen en inglés y chino los dos textos que faltaban; los campos de bloqueo legal
  nuevos (auditorías, conocimiento, motor analítico, documentos...) tienen su nombre en es/en/zh en GRC. El idioma de
  respaldo sale de `IDIOMA_DE_RESPALDO` en todo el servidor (antes `"es"` escrito a mano en 19 ficheros).

## Todos los secretos en el almacén común; textos del servidor y salidas sin nada técnico (01-12-2026; migración `258_secretos_restantes_en_almacen_comun`)

Detalle en [docs/propuestas/DUPLICADOS.md](docs/propuestas/DUPLICADOS.md) (D-16),
[docs/seguridad/entrada_y_salida.md](docs/seguridad/entrada_y_salida.md) y [docs/GUIA_DE_DISENO.md](docs/GUIA_DE_DISENO.md)
§10.2. Sin probar todavía (prueba general; tests en `tests/test_d16_secretos_restantes.py`,
`tests/test_salidas_legibles_2026_12_01.py`, el vigilante ampliado `tests/test_textos_de_salida_sin_frases_fijas.py`
y adaptados). La migración es **destructiva** (copia, comprobación valor a valor y solo entonces borra; vuelta atrás
real): [docs/DESPLIEGUE.md](docs/DESPLIEGUE.md) B.2. Necesita la `SECRET_KEY` (y las anteriores) con las que se cifraron.

- **D-16 hecho completo**: ningún secreto de integración vive ya fuera de `integration_credentials`. Pasan al almacén
  común, con su rotación de clave, la auditoría de cada cambio y su borrado al borrar la conexión: la clave de los
  proveedores de IA, el secreto OIDC del SSO, el secreto de firma de los webhooks salientes (la semilla lo dejaba en
  claro), la configuración con credenciales del discovery de la CMDB, los secretos de los ajustes JSON de BI ETL,
  BI de Office 365 y el asistente de reuniones, las credenciales y tokens OAuth de DocuSign y Adobe Sign (ahora son las
  mismas que la pantalla de credenciales de Integraciones: una sola fuente), el secreto del webhook de Jira y los
  secretos que algunas empresas tenían como ajuste de respaldo (`SLACK_BOT_TOKEN`, `TWILIO_AUTH_TOKEN`...).
  **Cambios visibles**: un ajuste general que es un secreto de integración (`SLACK_WEBHOOK_URL`, `STRIPE_SECRET_KEY`...)
  ya no se puede guardar por la API de ajustes, ni siquiera el superadmin (422 `ajuste_secreto_en_credenciales`: va en
  Integraciones → Credenciales); borrar una conexión (o un SSO o un webhook) borra sus secretos; las credenciales de
  DocuSign/Adobe de la pantalla de e-firma y de la de credenciales son las mismas. Si una empresa tenía el mismo secreto
  en dos sitios con valores distintos, se queda el que se usaba y el otro se conserva cifrado e inerte (no se pierde).
- **Textos del servidor (cierre del 12d)**: salen en el idioma de quien los lee las tablas código → etiqueta que
  quedaban en castellano fijo (etapas de oportunidad, estados y tipos de contrato, riesgo, habilidades, activos,
  motores semánticos, estados de UAT del portal en sus 8 idiomas...) y todos los rótulos de las métricas de informes
  (también los meses, antes «Ene 2024» fijo); el contenido de ejemplo que se copia a la empresa (políticas de gastos y
  licencias, regla de ausencias con sus turnos y flujo, biblioteca de demanda) en el idioma de la empresa; el PR, el
  commit, el estado del PR y el cambio ITSM de «Del ticket al PR» en el idioma de la empresa y con su marca (decía
  «contecflow» a mano); las tarjetas de Slack/Teams (antes inglés o castellano fijos, el tipo en crudo y «NexusPM» en
  el pie); las notas de adjuntos de los canales; los avisos de la demanda (también el estado, antes en crudo); la
  simulación de aprobaciones (antes `user:<id>` o `role:pm (sin usuario activo)`). El vigilante ve ahora las tablas
  código → etiqueta, los `return` de texto y las notas de los canales, y ya no tiene excepciones «pendientes».
- **Nada técnico en las salidas**: las exportaciones de imputaciones, proyectos y recursos (cabeceras en inglés,
  «Yes/No», tipo y estado del proyecto en crudo) y la de la recertificación de accesos (cabeceras técnicas, rol y
  decisión en crudo) salen en el idioma de quien descarga; la tabla y los gráficos de una métrica ya no enseñan la clave
  técnica como cabecera ni como serie (ni columnas técnicas); las métricas ya no rotulan con un código en crudo ni con
  un identificador; los errores del conector de BI de Office 365 salen en el idioma de la persona.

## Un tercero, una ficha; historiales en la cadena común; alerta de riesgo de proyecto (01-12-2026; migraciones `255_terceros_maestro_unico` y `256_historiales_de_producto_en_cadena`)

Detalle en [docs/propuestas/DUPLICADOS.md](docs/propuestas/DUPLICADOS.md) (D-19, D-15 y D-32) y
[docs/PROVEEDORES_Y_EXTERNALIZACION.md](docs/PROVEEDORES_Y_EXTERNALIZACION.md) §18. Sin probar todavía (prueba general;
tests en `tests/test_terceros_unicos_y_alerta_de_riesgo.py` y `tests/test_historiales_de_producto_en_cadena.py`). Las
dos migraciones son **destructivas** (copia con los mismos ids o fusión comprobada, copia completa de lo que se retira
en la auditoría común encadenada, comprobación fila a fila y solo entonces borra; vuelta atrás real):
[docs/DESPLIEGUE.md](docs/DESPLIEGUE.md) B.2.

- **Maestro único de terceros (D-19, migración 255)**: un tercero es una sola ficha (`subcontractors`) con roles
  (subcontrata, fabricante, entidad de certificación, otro proveedor). Los proveedores de ALM (`alm_vendors`, retirada)
  son terceros con el rol «fabricante» (mismo id; el que una subcontrata enlazaba se fusiona en ella); las empresas
  colaboradoras y los proveedores críticos de Certificaciones apuntan siempre a su tercero (por enlace, por nombre o
  uno nuevo). `vendor_scores`, `cert_proveedores` y `supplier_risk_assessments` son evaluaciones del mismo tercero y
  se ven juntas en su ficha. **Cambios visibles**: Licencias y equipos → Proveedores lista los terceros con el rol
  «fabricante» con la misma ficha que Proveedores (el CIF/NIF ya se ve al editar; nuevo campo «Web de soporte»); dar
  de alta con un nombre que ya existe añade el rol en vez de repetir la ficha; «eliminar» quita el rol; la
  clasificación de la ficha edita roles y datos de fabricante (fuera «Mismo proveedor en ALM»); Certificaciones elige
  el tercero en una lista. **API**: `/alm/vendors` devuelve la forma de `/enterprise/subcontractors` (+
  `contracts_count`; `tax_id` → `vat_number`); `sw_products.alm_vendor_id` → `vendor_id`; `/enterprise/subcontractors`
  admite `?role=`; la valoración del cuadro de proveedor sale como código (`rating`) y texto traducido
  (`rating_label`); contratos, licencias y activos de ALM rechazan un `vendor_id` que no es de la empresa. GRC: altas,
  roles y puntuaciones de desempeño auditados; RGPD del contacto de soporte de un freelance.
- **Historiales de producto en la cadena común (D-15, migración 256)**: `sd_ticket_history`, `sd_sla_events`,
  `cmdb_changelog`, `alm_asset_history`, `alm_eventos`, `task_movement_logs` y `skill_history` pasan a `audit_logs` y
  se retiran. Sin duplicar: los cambios de estado, prioridad, agente y cola del ticket y los avisos e incumplimientos
  de SLA, OLA y UC son su evento de ticket. Pantallas con la misma forma; resúmenes del CI y notas de competencias por
  clave (es/en/zh); el historial ya no se pierde al borrar la ficha. Se quedan, con motivo medido: versiones de
  formularios dinámicos (ahora auditadas), control del escalado, feed de actividad y notas de versión.
- **Alerta de riesgo de proyecto (D-32, sin migración)**: nueva regla «Riesgo de proyecto» en Configuración ›
  Alertas que lee la fuente única del riesgo (`riesgo_de_proyecto`: semáforo de `project_risk_scores`) con umbral por
  empresa (nivel 1-4, 3 por defecto); una sola alerta abierta por proyecto en la bandeja común (se pone al día y se
  resuelve sola). Las alertas de fábrica que una empresa no tenía aparecen ahora en Configuración › Alertas.

## Adjuntos de los módulos en el gestor documental (01-12-2026; migración `257_adjuntos_en_el_gestor`)

Detalle en [docs/propuestas/DUPLICADOS.md](docs/propuestas/DUPLICADOS.md) (D-27) y [docs/DOCUMENTOS.md](docs/DOCUMENTOS.md)
§28. Sin probar todavía (prueba general; tests en `tests/test_d27_adjuntos_en_el_gestor.py`). La migración es
**destructiva** (copia con los mismos ids sin copiar bytes, comprueba fila a fila y solo entonces borra las nueve
tablas; vuelta atrás real): [docs/DESPLIEGUE.md](docs/DESPLIEGUE.md) B.2.

- **Un solo almacén de adjuntos**: los justificantes de gasto, los adjuntos del cuaderno, del chat interno (con sus
  versiones, miniatura, antivirus, DLP, cuarentena y texto para la búsqueda), del chat del portal y del chat en vivo, los
  documentos publicados en el portal del cliente (con su evidencia de firma) y los documentos de proveedor (con su
  caducidad) son documentos del gestor **propiedad de su módulo**. Los adjuntos de ALM son enlaces del documento con su
  activo, acta o factura. Pantallas y API sin cambios; cada módulo decide quién los ve, como antes.
- **El gestor no los enseña**: no salen en Documentos, la búsqueda, el índice de conocimiento, la papelera ni las
  carpetas. Comparten con él la clasificación, la marca de agua al descargar (los justificantes de gasto se descargan
  por la aplicación, ruta nueva `GET /api/v1/expenses/attachments/{id}/file`, cuando la marca hace falta), la retención y
  el bloqueo legal por tipo y el borrado de los ficheros al confirmar.
- **GRC**: tipos de retención y bloqueo nuevos «Chat interno: adjuntos» y «Documentos publicados en el portal del
  cliente»; los de siempre (justificantes, adjuntos del cuaderno, de los chats, documentos de proveedor) conservan su
  clave y los bloqueos guardados. Tarea diaria nueva `documentos-purgar-adjuntos-huerfanos` (03:35): borra los
  documentos de módulo cuya ficha ya no existe, salvo bloqueo legal. La supresión RGPD del chat interno borra ahora
  también los adjuntos que un cliente subió sin mensaje.

## Duplicados, lote B: estados de tarea, webhooks entrantes, secretos de las conexiones y riesgo de proyecto (01-12-2026; migraciones `250_estados_de_tarea_un_modelo`, `251_webhooks_entrantes_comunes`, `253_secretos_de_conexiones_en_almacen_comun` y `254_riesgo_de_proyecto_unico`)

Detalle en [docs/propuestas/DUPLICADOS.md](docs/propuestas/DUPLICADOS.md) (D-11, D-16, D-17, D-29, D-32). Sin probar
todavía (prueba general). Las tres primeras migraciones son **destructivas** (copian con los mismos ids, comprueban fila
a fila y solo entonces borran el origen; vuelta atrás real): [docs/DESPLIEGUE.md](docs/DESPLIEGUE.md) B.2. La 253
necesita la `SECRET_KEY` (y las anteriores) con las que se cifraron los secretos.

- **Ruta retirada (D-11)**: `GET /api/v1/bookings/gantt-leveling` ya no existe (404); no la llamaba nadie. La nivelación
  es la del planificador ([docs/integraciones/RUTAS_OBSOLETAS.md](docs/integraciones/RUTAS_OBSOLETAS.md)).
- **Estados de tarea (D-29)**: un solo modelo. El catálogo de Ajustes y el flujo de cada proyecto son la misma tabla;
  cada estado del flujo recuerda de qué estado del catálogo sale. Nada cambia en pantalla.
- **Webhooks entrantes (D-17)**: un solo sitio para todo lo que entra (disparadores de flujos, canales del chat y los 17
  proveedores: GitHub, GitLab, Stripe, Jira, firma electrónica, Slack, WhatsApp, Twilio, alertas, correo, reuniones).
  Cada llamada queda registrada y auditada; los reenvíos del emisor no se procesan dos veces; lo que falla se reintenta.
  Nuevo tipo de retención «Llamadas recibidas por webhooks». En el historial de un disparador se ven también «En cola»,
  «Rechazada» y «Sin más reintentos». Ajustes nuevos `WEBHOOK_ENTRANTE_REINTENTOS_MAX` y
  `WEBHOOK_ENTRANTE_REINTENTO_BASE_SEGUNDOS`. Guía: [docs/integraciones/WEBHOOKS_ENTRANTES.md](docs/integraciones/WEBHOOKS_ENTRANTES.md).
- **Secretos de las integraciones (D-16)**: los de Jira, las integraciones de Enterprise, el chat, el marketplace y la
  CMDB de software viven en el almacén cifrado común de credenciales, con varias conexiones por empresa, la misma
  rotación de clave y la misma auditoría. Nada cambia en pantalla.
- **Riesgo de proyecto (D-32)**: una sola puntuación con dos componentes (estado actual y previsión) y un solo semáforo
  (el peor de los dos), que leen la pantalla de riesgo, el panel de BI y Nexus. El semáforo de la lista ya tiene en
  cuenta la previsión; BI deja su modelo propio y muestra la previsión común.
- **No hecho en este lote** (sigue en DUPLICADOS.md): D-19 (maestro único de terceros), historiales de producto en la
  auditoría común, el barrido de salidas con cabeceras técnicas, la alerta de riesgo de proyecto y los secretos de los
  blobs de ajustes, proveedores de IA, descubrimiento de la CMDB, SSO y webhooks salientes.

## Duplicados: etiquetas en un solo modelo y una sola bandeja de avisos y alertas (01-12-2026; migraciones `244_etiquetas_comunes` y `252_bandeja_comun_de_avisos`)

Detalle en [docs/propuestas/DUPLICADOS.md](docs/propuestas/DUPLICADOS.md) (D-26 y D-28). Sin probar todavía (prueba
general).

- **Etiquetas (D-26)**: las propias del cuaderno, el catálogo de cada espacio de la wiki y el texto libre de los
  documentos son un solo modelo (`etiquetas` + `etiquetas_enlaces`, con ámbito y contexto como atributos), un solo
  servicio (`app/services/etiquetas.py`) y una sola pieza del kit (`Etiqueta`). Rutas y respuestas iguales.
  Arreglo: enlazar a una página de la wiki una etiqueta o una página que no existen da 404 (antes, 500). Visible: las
  etiquetas de la wiki y del cuaderno se pintan con la pastilla común.
- **Bandeja común (D-28 resto)**: `notifications` guarda también los avisos del chat y del portal de clientes
  (antes `collaboration_notifications`) y las alertas (antes `alerts`, `resource_alerts`, `imputation_alerts`,
  `sw_risk_alert_log`, `alm_renewal_alerts` y `sd_monitoring_alerts`), con su tipo, destinatario de usuario o de
  cliente del portal y estados de alerta como atributos. Pantallas y API iguales. Arreglos: el asistente de IA recibe
  el tipo de alerta limpio (`overload`, no `AlertType.overload`); los títulos de las alertas pasan por el filtro sin
  emojis de la campana.
- **Migraciones destructivas** (copia previa automática): mismos ids, comprobación fila a fila, no borran nada si no
  cuadra y se deshacen de verdad ([docs/DESPLIEGUE.md](docs/DESPLIEGUE.md) B.2). La 252 deja en su tabla, sin
  borrarla, lo que no tenga empresa.
- **No hecho**: D-27 (adjuntos sobre el gestor documental); motivo y plan en su ficha.

## Textos del servidor en el idioma de cada persona (30-11-2026; sin migración)

Regla nueva (docs/GUIA_DE_DISENO.md §10.2): todo texto que el servidor devuelve a una persona sale del catálogo de
textos de salida o de un código de error, en su idioma; nunca una frase fija en castellano.

- **Idioma de la petición**: `IdiomaDeLaPeticionMiddleware` (`app/core/idioma_de_la_peticion.py`) publica el idioma
  de la interfaz (`X-Idioma` → `Accept-Language`) y `textos_de_salida.texto(clave)` sin idioma responde en él. Nuevo
  `rotulo(prefijo, código)` para las tablas código → etiqueta.
- **Catálogo nuevo** `app/services/textos_de_salida_respuestas.py` (~790 claves en es/en/zh; las del portal, la sesión,
  el SMS y el asistente sin modelo también en fr/de/it/pt/pl).
- **Simulador de aprobaciones**: las recomendaciones de cuellos de botella, el validador de flujos, los mensajes del
  diagrama, el motivo del simulador y las notas del reloj (escalado/aprobado/rechazado por tiempo límite, en el
  idioma de la empresa) salen del catálogo. `_ya_escalado` reconoce la nota en cualquier idioma y la anterior.
- **Barrido de `app/`** (unos 170 ficheros): mensajes de éxito y «no encontrado», validadores de políticas, ausencias,
  horas extra, diseñador de workflows (nodos y plantillas), automatizaciones (historial en el idioma de la empresa),
  «Probar conexión» de integraciones, ALM (tickets de compra/avería/devolución desde la plantilla del sistema; motivos
  de las asignaciones), uso de licencias, analítica (rechazos de SQL, recibos), copiloto de imputaciones, SLA, bots de
  Slack/Teams/M365, correos (restablecer contraseña, verificación de soporte, resumen del chat, evaluaciones 360),
  avisos de ausencias/horas extra/externos/proveedores/KB/CAB/traducciones (cada destinatario en su idioma), acta de
  reuniones, narrativa de BI sin modelo (ahora también en chino), aviso «sin proveedor de IA» (8 idiomas;
  `es_sin_proveedor()` lo reconoce en cualquiera), asistente de primer nivel del portal (8 idiomas), SMS al
  solicitante (su idioma), etiquetas de estado/tipo/prioridad de tickets, widgets y pasos de bienvenida del panel.
- **Acta de ALM (PDF)**: cada elemento del checklist sale con su texto en el idioma del documento (antes el código,
  p. ej. `charger`).
- **Interfaz**: retiradas de es/en/zh las claves sin uso tras F7 (`pir.cfg_anadir`, `pir.cfg_quitar`,
  `pir.comentario_de` y 20 del modal antiguo de preguntas de evaluación en `pagina_perf`).
- **Vigilante** `tests/test_textos_de_salida_sin_frases_fijas.py` (cupo 0, con excepciones motivadas) y pruebas de
  que las claves nuevas tienen es/en/zh, los mismos datos, 8 idiomas las del portal y no pisan otros bloques.
- GRC/RGPD: sin datos personales nuevos ni cambios de retención o privilegios; los textos guardados (notas, motivos)
  siguen en las mismas tablas. BPM: sin procesos nuevos (solo cambia el idioma de textos de pasos existentes).

## Auditorías F7, cierre: lo que quedó fuera (01-12-2026; sin migración)

Sin probar todavía (van en la prueba general). Detalle en [docs/AUDITORIAS.md](docs/AUDITORIAS.md) §16.8.

- **Actas de ALM**: el checklist se rellena con el ejecutor común (cada elemento «OK / no OK» y un comentario) y su
  definición sale del catálogo de formularios (`GET /api/v1/alm/acts/checklist`). Nuevo: registrar la recepción de una
  devolución (Altas y bajas) también pide el checklist; «Mis equipos» enseña el texto del elemento, no su código.
- **Plantillas de PIR** y **cuestionarios de ciclo de evaluación**: se editan con el constructor común, con el texto en
  cada idioma. PIR: un criterio puede ser no obligatorio; las de fábrica en es/en/zh; la PIR nueva usa la versión
  vigente tal cual. Evaluaciones: se guarda el cuestionario entero (`PUT /api/v1/performance/cycles/{id}/formulario`,
  solo en borrador); cambiar un texto por la ruta de una en una ya no borra las traducciones.
- **Traducir** los cuestionarios de PIR, ciclos y formularios públicos con el traductor del motor (propuesta; tres
  rutas nuevas que no guardan).
- **Rendimiento**: las listas de evaluaciones (del ciclo, mías, histórico, de campaña), los agregados 360 y los envíos de
  un formulario público leen respuestas y definiciones en bloque (antes, una a una).
- **Privilegios**: +4 rutas de escritura con capacidad (1584).
- **No hecho, a propósito**: autocompletar respuestas con IA (motivo en §16.8.6).

## Duplicados: las bitácoras que quedaban, a la auditoría común; fachadas de IA y redirecciones (30-11-2026; migración `243_bitacoras_restantes_en_cadena`)

Sin probar todavía (van en la prueba general). Detalle en [docs/propuestas/DUPLICADOS.md](docs/propuestas/DUPLICADOS.md) D-15, D-29, D-30 y D-40.

- **Una sola auditoría encadenada.** Las decisiones ABAC, las evaluaciones de guardarraíles de la IA, la línea de tiempo de las aprobaciones financieras, las vistas y descargas de documentos, el registro del chat interno (que tenía otra cadena de hash) y las consultas de los auditores externos pasan a `audit_logs` (cadena HMAC, triggers de solo añadir, exportación firmada). Las seis tablas se retiran tras copiar y comprobar fila a fila (destructiva; [DESPLIEGUE](docs/DESPLIEGUE.md) B.2). Las pantallas responden igual.
- **Bandeja de avisos del ticket solo operativa.** Lo auditable de cada evento va a la cadena; la bandeja borra lo ya entregado tras `SD_EVENT_KEEP_DAYS` (30; Ajustes).
- **Un registro por acceso.** La descarga del gestor, el parte médico de una ausencia y el adjunto del portal de proveedores dejaban dos registros del mismo hecho; ahora uno.
- **RGPD (a conocer):** esos registros son evidencia y salen de la retención (tipos retirados: accesos a documentos, auditoría de colaboración y consultas de externos); suprimir a un auditor externo ya no vacía la IP de sus consultas (ya estaba en la auditoría común) — **resuelto el 01-12-2026 con la migración 260** (ver la entrada del cierre).
- **Arreglo:** la línea de tiempo financiera ya no se borra al borrar la solicitud.
- **Flujo de proyecto nuevo** con los estados del catálogo de la empresa (antes 5 fijos).
- **Código:** fuera las fachadas `ai_chat_service` y `ai_modules_service`; redirecciones de rutas antiguas en una tabla (`frontend/src/rutasAntiguas.ts`).
- **Pendiente (no hecho):** D-26, D-27, D-28 resto, D-19, D-16 resto, D-17, D-32, D-11, D-29 resto e historiales de producto; lista y plan en DUPLICADOS.md.

## Auditorías F7: los cinco formularios en el motor común, el séptimo lenguaje y la IA (30-11-2026; migraciones `241_formularios_comunes` y `242_formularios_comunes_datos`)

Cierre del módulo Auditorías ([docs/AUDITORIAS.md](docs/AUDITORIAS.md) §16). **Evaluaciones de desempeño, PIR, actas
de ALM, formularios públicos y campos dinámicos del Service Desk** guardan su cuestionario (plantilla del motor con
el mismo id que el ciclo, la plantilla de PIR, el formulario o la fila de reglas; versiones congeladas con huella) y
sus respuestas (`frm_envios`, mismo id que la evaluación, la PIR, el acta, el envío o el ticket) en el motor común;
lo que calculaba cada uno (lo que falta, la visibilidad) sale de `evaluar`. Medido y no forzado: las pistas de
enrutado del SD (reglas, no preguntas) y el historial de reglas. La 242 copia con los mismos ids, comprueba fila a
fila y solo entonces borra `review_questions`, `performance_reviews.answers_json`, `criterios`/`preguntas` de PIR,
`alm_actas.checklist`, `fields_config`/`extra_fields` de formularios públicos, `fields` de `regla_json` y los ajustes
`sd.ticket.dynamic_fields.*` (si no cuadra, para sin borrar nada; deshacer real). Pantallas: ejecutor común
(`RellenarFormulario` + `CampoDePregunta`) en PIR, evaluaciones y formulario público; constructor común
(`EditorDeLista`) para los **campos adicionales de los formularios públicos** (nuevo: se validan en el servidor,
422 `frm_respuestas_incompletas`); visibilidad y enrutado del SD con el dialecto común. `evaluar` (y su gemela TS)
admite `contexto`. `certificaciones/expresiones.py` (séptimo lenguaje) pasa a `flujos_comunes/condiciones.py` con
adaptador y paridad. **IA de auditorías** (D11): opcional por empresa, siempre propuesta (preguntas desde norma o
texto, resumen y hallazgos con causa raíz al revisar), por el Hub de IA (función `auditorias`) y con el tope de
clasificación (lo que lo pase, solo IA local; sin ella, 409). GRC: copia RGPD `form_submissions`, retención
`formularios_envios`, BPM `audit_ai_assist` (74 lineales), +4 rutas (`RUTAS_ESPERADAS` 1580), errores
`frm_respuestas_incompletas` y `aud_ia_*`. Sin probar (tests escritos: `tests/test_formularios_f7.py` y casos de
paridad nuevos). **Al actualizar**: `alembic upgrade head` (la 242 puede parar con `MigracionNoCuadra` y el detalle:
no borra nada en ese caso).

## Firmas de versiones obligatorias en producción (30-11-2026; sin migración)

Decisión del usuario: las firmas SSH de las revisiones y de las etiquetas de versión son **obligatorias en
producción y opcionales en desarrollo**. `scripts/release.py` (`setup.bat release`, `./setup.sh release`) decide
«producción» con `ENVIRONMENT` (entorno o `.env`; sin valor, producción) y `ENTORNOS_SEGUROS` de
`app/core/entorno.py`. En producción se niega a revisar o publicar si falta clave de firma, si
`versiones/firmantes_permitidos` no tiene ningún firmante real o si el commit de revisión o la etiqueta no pasan
`git verify-commit` / `git tag -v` con ese fichero; el error dice qué falta y cómo arreglarlo. En desarrollo avisa y
sigue. El manifiesto guarda `firmas_obligatorias` y `entorno`. Reflejado en el control `sbom-y-versiones-firmadas`
de «contecflow como proveedor» y en el proceso BPM `product_release` (es/en/zh). Sin probar (tests escritos en
`tests/test_release_firmas.py`). Docs: [ciclo de desarrollo seguro](docs/seguridad/ciclo_de_desarrollo_seguro.md) §3,
[DESPLIEGUE §D](docs/DESPLIEGUE.md).

## Nunca ids a la vista: barrido de toda la herramienta (30-11-2026; sin migración)

Regla permanente: nada que lea una persona muestra UUID, ids internos, campos `*_id` ni nombres técnicos; siempre
código y nombre («PRJ-0001 · Rediseño web»), el nombre de la persona o un seudónimo. Detalle:
[docs/GUIA_DE_DISENO.md](docs/GUIA_DE_DISENO.md) §10 «Nunca ids a la vista». Sin probar (tests escritos en
`tests/test_sin_ids_a_la_vista.py` y `frontend/src/__tests__/sinIdsALaVista.test.ts`).

- **Servidor**: etiquetas legibles por empresa (`app/services/etiquetas_legibles.py`) y campos nuevos junto al id,
  sin quitar nada de la API: `entity_label`/`actor_name` (auditoría del chat), `entity_label` (menciones, accesos
  BI), `project_label`/`*_label` (demanda, oportunidades, tarjetas del bot), `created_entity_label` (formularios
  públicos), `ci_label` (correlación de alertas), `task_code` (PR y despliegues de Git, planificación sin fecha),
  `target_entity_label`/`current_node_type` (ejecuciones del diseñador del SD), `process_name`/`business_key`
  (subinstancias BPM), `subject_label`/`user_name` (RGPD de BI), `titulo` (fuentes del índice que fallan).
- **Textos**: el bot ya no escribe el UUID del proyecto al crear una tarea; los errores «oportunidad ya vinculada»,
  «métrica no disponible», «informe no encontrado», «paso ya decidido», «paso no encontrado», «firma sin contenido» y
  «usa POST /uat» citan el nombre o nada; avisos de voz, imputación forzada, anulación de ingresos y el aviso de
  respuesta retenida sin ids; detecciones de seguridad por el nombre de la persona; incidentes de seguridad
  citados por fecha; tickets del cliente con su número (antes salía el id recortado).
- **Exportaciones y descargas**: hallazgos de vulnerabilidades con la remediación por número/código y cabecera
  traducida; ficheros de descarga con nombre legible (presupuestos, 360, revisión de accesos, cuadernos RGPD,
  transcripciones, actas, recibos).
- **Pantallas**: ~70 sitios dejan de pintar ids (tablas, tarjetas, títulos, `aria-label`, respaldos «nombre o
  id»); tipos y acciones de auditoría traducidos; diccionario `legible` en es/en/zh.
- **IA**: toda llamada de cara a la persona (Nexus, NexusAssist, asistente del portal, módulos, agente) lleva la
  prohibición de citar ids y la orden de nombrar por código y nombre.

## Nunca ids a la vista: lo que quedaba (30-11-2026; sin migración)

Cierre de lo anotado en el barrido. Sin probar (tests escritos: `frontend/src/__tests__/sinEnumeracionesEnCrudo.test.ts`
y la sección 6 de `tests/test_sin_ids_a_la_vista.py`). Detalle en [docs/GUIA_DE_DISENO.md](docs/GUIA_DE_DISENO.md) §10.

- **RGPD de BI**: el formulario de solicitudes y el de consentimiento ya no piden «id o correo»: la persona se elige con
  el selector del kit (`UserSelect`, directorio de la propia empresa) y el correo queda solo para quien no tiene
  cuenta. La API acepta lo mismo que antes (`user_id` = id o correo). El historial de consentimiento se titula con el
  nombre y las solicitudes vencidas se citan por la persona (`overdue_labels`, campo nuevo; `overdue_ids` sigue).
- **Inventario de software (CSV)**: cabecera traducida al idioma de quien exporta (`sw_export.*`, es/en/zh), como la de
  hallazgos; antes `product, vendor, install_path, eol_date…`.
- **Motor analítico**: la métrica, el informe y el panel de BI se descargan con su título legible
  (`nombre_de_fichero`), no con la clave interna ni `bi_report`; la pantalla del constructor de informes, igual.
- **Enumeraciones traducidas en pantalla**: `etiquetaDeCodigo` y `humanizar` en `src/lib/legible.ts`; catálogos
  `legible.severidad` y `legible.origen` y ampliados `legible.tipo` (tipos de recurso de GRC y auditoría) y
  `legible.accion` (acciones de auditoría `CREATE`, `UPDATE`, `LOGIN`…), más `voicecommand.intencion_tipo`. Arreglados
  ~20 sitios: tipo de recurso del registro de GRC, acción y recurso del registro de auditoría de empresa, prioridades
  (cola de asignación IA, unidades internas, solicitudes de cambio), estados (búsqueda global, riesgos, campañas 360,
  tareas de certificación), severidades (incidentes mayores, alertas, monitor de guardias), origen (narrativa de BI,
  eventos de explotación, monitor), tipo/estado de licencias del software, tipo de integración del chat, intención
  de voz y el rol en el selector de personas. Vigilante nuevo con cupo 0.

## Flujos de automatización y diseñador del SD en el motor BPMN, y códigos `CR-` únicos (30-11-2026; migración `240_flujos_en_motor_bpmn`)

Detalle: [docs/propuestas/FLUJOS_EN_BPM.md](docs/propuestas/FLUJOS_EN_BPM.md) §6.4, [docs/BPM.md](docs/BPM.md) §15 y
[docs/NUMERACION.md](docs/NUMERACION.md) §1.1. Sin probar (tests escritos en `tests/test_flujos_p4_paridad.py` y
`tests/test_codigos_de_cambio_una_secuencia.py`).

- **Un solo motor de ejecución** (D-01, fase P4): los flujos de automatización y el diseñador del Service Desk se
  traducen al guardar a un proceso BPMN ejecutable y sus ejecuciones nuevas corren en el motor BPMN común, con el
  mismo resultado (cada paso y cada nodo usan la misma función de siempre). Pantallas, rutas y respuestas iguales;
  además se ven en «Ejecución» del BPM y las aprobaciones del diseñador se deciden también desde su bandeja.
- **Convivencia y vuelta atrás**: lo que estaba en curso termina en el motor de antes. Ajuste nuevo
  **`FLUJOS_EN_MOTOR_BPMN`** (por empresa, encendido de serie) para volver al motor de antes mientras no se haya
  retirado.
- **Retirada del motor de antes** (fase P6): automática (cada hora) cuando ya no le queda nada en curso y ninguna
  empresa tiene el ajuste apagado. Copia su historial a las instancias del BPM con los mismos ids, lo comprueba fila
  a fila y deja sus tablas como histórico de solo lectura. Se deshace con `flujos_comunes.retirada.deshacer` o
  bajando la migración 240.
- **Arreglos documentados**: un paso de flujo de automatización que falla se reintenta él solo (antes se repetía el
  elemento entero de la cola, también los pasos ya hechos); una espera con la duración escrita como texto ya no
  revienta; el diagrama del BPM de un flujo de automatización ya no dibuja ramas que el motor nunca seguía.
- **Códigos `CR-` únicos**: el portal de clientes y el resto de altas de cambios comparten una sola secuencia por
  empresa (antes el portal tenía la suya y podía repetir un código).
- **Migración 240 (destructiva solo al deshacer):** columnas nuevas en `bpmn_instances` (`origen_tipo`, `origen_id`,
  `objetivo_tipo`, `objetivo_id`, `importado_de`, con dos índices) y `workflow_queue.bpmn_instance_id`; tabla
  `flujos_motor_viejo` (estado de la retirada, sembrada en «convivencia»); une la secuencia de cambios del portal
  con la común (comprobación fila a fila). Al deshacer borra las copias de la retirada y devuelve la secuencia del
  portal ([docs/DESPLIEGUE.md](docs/DESPLIEGUE.md) B.2).

## Auditorías F6: analítica, alias de Certificaciones retirados y controles de cumplimiento (30-11-2026; migración `239_auditorias_f6`)

Detalle: [docs/AUDITORIAS.md](docs/AUDITORIAS.md) §15 y [docs/MOTOR_ANALITICO.md](docs/MOTOR_ANALITICO.md) §19. Sin
probar (tests escritos en `tests/test_auditorias_f6.py`).

- **Analítica de auditorías en el motor analítico** (sin BI aparte): seis vistas nuevas (tipos, ámbitos, auditorías,
  hallazgos, acciones y escalados) y 14 métricas (cumplimiento del plan, nota media, % en rojo, vencidas, NC repetidas,
  LPA por capa, hallazgos por severidad y estado, acciones abiertas, vencidas y eficacia, escalados). Llegan **en
  borrador**: certifícalas en Analítica › Catálogo para que el panel de Auditorías y Nexus usen la cifra del catálogo.
  Exigen `auditorias.gestionar`. La pestaña Panel de `/auditorias` las enseña como teselas del catálogo.
- **Certificaciones** gestiona sus auditorías, hallazgos y acciones por `/api/v1/auditorias`. Las 14 rutas
  `/api/v1/certificaciones/auditorias|hallazgos|acciones` siguen respondiendo, pero son **obsoletas** (fuera de
  OpenAPI): si una integración las usa, pásala a las vigentes ([docs/integraciones/RUTAS_OBSOLETAS.md](docs/integraciones/RUTAS_OBSOLETAS.md)).
- **Controles de cumplimiento nuevos** en el informe de cumplimiento y como medida automática de Certificaciones:
  programa de auditoría interna ejecutado, acciones correctivas a tiempo y LPA al día (sin auditorías salen «info»).
- **SoD nueva**: quien propone un programa de auditorías no puede aprobarlo (403 y registro SoD). Las empresas con
  reglas ya sembradas la reciben una vez; se apaga desactivándola en GRC › SoD.
- **Calendario de auditorías** por semana y reprogramar arrastrando; **externos** ven la imagen del estándar; el enlace
  del auditor externo se concede también por plan desde la pantalla.
- **Migración 239 (solo vistas, no destructiva):** crea las seis vistas `ana_v_*` de auditorías (y da `SELECT` al rol
  `contecflow_analitica` si existe). Las filas del catálogo semántico y las métricas se siembran al arrancar.

## Flujos: un núcleo común para los 8 motores, D-01 y D-18 (30-11-2026; migración `238_flujos_motor_comun`)

Detalle: [docs/propuestas/FLUJOS_EN_BPM.md](docs/propuestas/FLUJOS_EN_BPM.md) (paso 2). Sin probar (tests escritos en
`tests/test_flujos_comunes.py` y `tests/test_flujos_comunes_paridad.py`). Mismas pantallas y rutas; los editores
siguen guardando lo de siempre.

- **Un lenguaje de condiciones.** BPMN, aprobaciones, reglas y flujos de automatización, diseñador del Service Desk y
  demanda evalúan sus condiciones con el árbol de políticas (traza y «no se pudo evaluar»), leyendo cada forma antigua
  con un adaptador. Mismo resultado que antes salvo casos de borde documentados (p. ej. en el diseñador un número que
  llega como texto se compara como número; en BPMN, `x != 5` con un `x` que no es número ahora se cumple).
- **Un reloj.** La tarea `flujos-reloj` (cada minuto) sustituye a `bpmn-timers`, `process-approval-timeouts`,
  `sd-flujos-esperas`, `automatizaciones-cola-de-flujos` y `demanda-plazos`; cada motor sigue en su cadencia. Ajuste
  nuevo **`FLUJOS_PLAZOS_EN_HORARIO_LABORAL`** (apagado de serie): los plazos de los pasos de aprobación y de las fases
  de demanda cuentan horas laborables del calendario SLA de la empresa.
- **Comités de cambios (D-18).** Los votos del CAB de proyecto y del CAB ITIL, en una tabla (`votos_de_comite`), con el
  mismo quórum y la misma segregación: **quien pidió un cambio de proyecto ya no puede votarlo** (antes sí; ahora 403 y
  queda en el registro SoD). El nodo de aprobación del diseñador del SD tampoco lo puede aprobar quien lanzó la ejecución.
- **Flujos de automatización: el historial mide.** Cada ejecución se abre al empezar, queda «en espera» durante un `wait`
  y se cierra al terminar o fallar, con su duración real (el BPM ya la muestra). Los contadores cuentan ejecuciones, no
  tandas: un flujo con una espera suma una ejecución y un éxito (antes dos), y los fallos definitivos suman error.
- **Acciones comunes.** Webhook (reglas, flujos y diseñador), crear ticket (BPMN y diseñador) y crear tarea (reglas y
  demanda) tienen una sola implementación. Una acción BPMN `ticket` sin descripción ya no falla (usa el título).
- **BPM.** Proceso nuevo *Núcleo común de los flujos* y *Comité CAB* actualizado (es/en/zh).
- **Migración 238 (destructiva, con copia previa):** copia `cab_votes` y `sd_change_approvals` a `votos_de_comite` con
  los mismos ids, comprueba fila a fila y borra las dos tablas; vuelta atrás real. Reinicia beat tras actualizar.

## Auditorías F5: externos que ejecutan y autoevaluaciones por los portales (30-11-2026; migración `236_auditorias_f5`)

Detalle: [docs/AUDITORIAS.md](docs/AUDITORIAS.md) §14. Sin probar (tests escritos en `tests/test_auditorias_f5.py`).

- **Auditor externo que ejecuta.** En Auditorías › *Externos y portales* se concede a un auditor de la ficha de
  auditores (NDA e independencia) un enlace personal para UNA auditoría (o un plan): plazo con tope de la empresa,
  revocable, solo se guarda la huella; si la empresa lo pide, entra con un código de un solo uso que llega a su
  correo (intentos limitados y bloqueo de 15 min). Pantalla `/auditoria-externa/<token>` con la misma ejecución y la
  misma nota que dentro (respuestas, evidencias en Documentos y firma); nadie de dentro la toma y fuera no se ve nada
  más. Cada consulta y acción quedan registradas. El enlace de solo lectura de Certificaciones no cambia.
- **Autoevaluaciones de proveedores y clientes.** Se asigna un formulario publicado; responden en su portal (pestaña
  *Autoevaluaciones* del portal del proveedor y sección del portal de clientes en sus 8 idiomas) y la empresa la revisa
  como cualquier auditoría. Aviso en la campana y correo en el idioma de cada contacto. Plantilla sembrada nueva
  *Autoevaluación de proveedor* (se publica sola al arrancar); el tipo *Auditoría de proveedor* apunta al proceso BPM
  `supplier_audit`.
- **D-19:** la autoevaluación (o auditoría) de un proveedor pasa a su evaluación de riesgo de Proveedores (propuesta
  desde las preguntas, la confirma una persona con `proveedores.gestionar`; una por auditoría). Nada se migra.
- **Configuración** por empresa (`auditorias.administrar`): exigir siempre el código, plazo máximo del enlace (30 días)
  e intentos (5).
- **GRC**: auditoría encadenada de todo lo del externo; RGPD de externos (copia y seudonimización salvo bloqueo legal);
  SoD/D14 (conflicto de interés con tipo independiente; el auditado no concede el acceso); BPM `external_audit` y
  `supplier_audit`. De paso, filtros explícitos por empresa en tres consultas de auditorías (escalado, contenido de
  evidencias y supresión RGPD de planes).
- **Migración 236** (autónoma, PostgreSQL y SQLite, solo aditiva): columnas en `aud_accesos`, `aud_auditorias`,
  `aud_respuestas`, `aud_evidencias`, `aud_configuracion` y `supplier_risk_assessments.auditoria_id`. API: +11 rutas de
  escritura con capacidad, 11 sin sesión del enlace y 18 de los portales.

## Una sola salida legible en todo el motor y personas dadas de baja (30-11-2026; migración `237_analitica_personas_con_bajas`)

Detalle: [docs/MOTOR_ANALITICO.md](docs/MOTOR_ANALITICO.md) §18.7. Regla: nunca sale un identificador en ninguna
parte de la herramienta.

- **Todas las salidas del motor por la misma capa** (`salida/legible.presentar_respuesta`): consulta de una métrica,
  SQL validado, paneles, informes (pantalla, exportación y entregas programadas), exportaciones CSV/XLSX/PDF, Nexus y
  MCP, la ruta antigua `/analytics/query` y «¿por qué ha cambiado?». Cabeceras con la etiqueta de negocio en el
  idioma de la persona y su unidad (h); ids sustituidos por código y nombre o seudónimo; `columnas` siguen siendo las
  claves estables de la API y llega `etiquetas` (más `unidades` y `totales`). Las fichas de métrica traen
  `dimensiones_etiquetas` y los selectores ya no enseñan `usuario_id`.
- **SQL libre**: «¿Cuántas horas se imputaron el mes pasado por proyecto?» sale como «PRJ-0001 · Nombre» y «Horas
  (h)» en tabla, gráfico y tooltip (antes `PROYECTO_ID`, `TOTAL_HORAS` y el UUID).
- **Personas dadas de baja**: `ana_v_personas` las incluye (columna «Activa» y su estado): sus horas salen con su
  nombre. «Personas activas» sigue contando solo las activas (filtro en la métrica).
- **Alcance «propio»**: el nombre de las demás personas sale como «Persona 1», nunca vacío.
- **Certificación**: si la semilla solo AÑADE dimensiones a una métrica certificada (la cifra no cambia), sigue
  certificada y queda auditado (`analitica.certificar.automatica`). Así **«Horas imputadas» y «Horas facturables»
  siguen certificadas** al actualizar (si ya se habían quedado en borrador con la versión anterior, un administrador
  las certifica). **«Personas activas» vuelve a borrador: un administrador debe certificarla tras actualizar**
  (Analítica → Catálogo → Ensayar → Certificar). Mientras tanto, su tesela muestra el dato del panel con el motivo.
- **Migración 237** (autónoma, PostgreSQL y SQLite; detrás de la `236_auditorias_f5`): rehace `ana_v_personas` y
  vuelve a dar SELECT al rol de solo lectura. El almacén DuckDB rehace su tabla solo.
- **GRC**: etiquetas por la política (empresa, alcance, sensibilidad); nombre solo con `analitica.datos_personales`;
  sin capacidades ni códigos de error nuevos; BPM sin cambios.
- **Tests** (escritos, sin ejecutar): `tests/test_motor_analitico_salida_unica.py`; ajustados los de
  `tests/test_motor_analitico_legible.py`.

## Preguntar a los datos: sin ids ni nombres técnicos, y «tipo de personal» (30-11-2026; migración `235_analitica_tipo_de_personal`)

Detalle: [docs/MOTOR_ANALITICO.md](docs/MOTOR_ANALITICO.md) §18. Fallos de origen: una respuesta citaba «el proyecto
9a9ae322-…» y una aclaración enseñaba «la vista `ana_v_personas`… columna `rol`» con opciones «X, Y, Z».

- **Nunca un id al usuario**: las dimensiones que son ids (`proyecto_id`, `usuario_id`…) se agrupan por el id pero se
  devuelven por su código y nombre (columnas `legibles` de la capa semántica, solo las que la persona puede ver). Un
  vigilante nuevo (`app/services/analitica/salida/legible.py`) sustituye o esconde cualquier id que quede en la tabla
  (seudónimo si no puede ver el nombre), corrige el texto (UUID, vistas, tablas y columnas técnicas → etiqueta de
  negocio) y limpia las aclaraciones (opciones reales del catálogo, nunca marcadores). Cabeceras de tabla y ejes con
  etiqueta de negocio y unidad (h).
- **Tipo de personal** (interno / externo, es/en/zh) en las vistas de personas e imputaciones, con el dato real: rol
  base Externo o ficha de persona de un proveedor. Glosario «personal interno / externo». La pregunta «horas de
  internos y externos por proyecto» ya no pide aclaración.
- **Métricas** (`metricas.yaml` v4): `horas_imputadas` y `horas_facturables` añaden `usuario_id` y `tipo_personal`.
  **Vuelven a borrador: hay que certificarlas otra vez** (Analítica → Catálogo).
- **Respuesta**: dice el periodo, la unidad (h) y los totales (calculados por el sistema) y nombra las filas como en la
  tabla.
- **Migración 235** (autónoma, PostgreSQL y SQLite): rehace `ana_v_personas` y `ana_v_imputaciones` y vuelve a dar
  SELECT al rol de solo lectura. El almacén DuckDB rehace esas tablas solo.
- **GRC**: la lectura de etiquetas pasa por la política (empresa, alcance, sensibilidad); sin capacidades ni códigos de
  error nuevos; BPM sin cambios.
- **Tests** (escritos, sin ejecutar): `tests/test_motor_analitico_legible.py`.

## Diseño estándar: filas, piezas con borde y ritmo de página (30-11-2026; sin migración)

Punto 11 de `docs/auditoria/PENDIENTE.md` §8. Reglas: [docs/GUIA_DE_DISENO.md](docs/GUIA_DE_DISENO.md)
§8 («Separación entre bloques»), §8.1.1 y §8.5.

- **Acciones de fila**: pieza nueva del kit `AccionesDeFila` (`.ui-acciones` + botones con texto en `sm`, el alto de
  `IconButton` caja); los 23 `<div className="ui-acciones">` pasan a ella. Medido con una regla de ESLint nueva,
  `contec/boton-de-fila-en-sm` (por la sintaxis: `<li>`, `.map`, componentes de fila, sin contar formularios, campos,
  pies de diálogo, vacíos ni enlaces): 14 botones de fila en `md` → 1 (zona de Auditorías F4). El «≈230» del 24-11
  eran sobre todo botones de formularios con clases `*-fila` (`md` correcto).
- **Piezas pequeñas con borde** (`tarjetaAMano` 6 → 0): Buscar usa `Segmentado`; pasos de flujos (GRC) y de procesos
  (BPM) son `Chip`; el plan de una celda de Capacidad es `.ui-chip`; el día del calendario del planificador es
  `.ds-card--inset` (como Calendario); en la barra superior, sin caja alrededor del perfil y «Salir» como
  `IconButton variante="caja"`.
- **Ritmo de página**: `PageShell`, `<Page>` y la página incrustada (Configuración, pestañas) son la misma pila
  (hueco de 20 px, márgenes de los bloques anulados, también dentro de un envoltorio o panel de pestaña sin clase).
  Antes `<Page>` sumaba el margen de sus bloques al hueco y la incrustada dejaba los bloques pegados. Quitados 5
  márgenes que ganaban al hueco (`!important` en pestañas de Licencias y activos y de Hojas de horas; Tareas). Lista de
  menciones con la pila del kit. Vigilante nuevo `scripts/kit/comprobarRitmo.mjs` (sección `ritmo`,
  `margenSobreElHueco` 0).
- **Cupos** (`frontend/kit-pendientes.json`, solo bajan): `tarjetaAMano` 6 → 0, `contec/boton-de-fila-en-sm` 1,
  `margenSobreElHueco` 0; el resto, en su mínimo medido.
- **Tests** (escritos, sin ejecutar): `frontend/src/__tests__/reglasDelKit.test.ts` (regla nueva) y
  `frontend/src/__tests__/ritmoDePagina.test.ts`.

## Todo en GRC y BPM: inventario y vigilantes (30-11-2026; sin migración)

Inventario medido y detalle: [docs/INVENTARIO_GRC_BPM.md](docs/INVENTARIO_GRC_BPM.md).

- **BPM**: 44 módulos de la API y 21 grupos de capacidades no tenían proceso. Se siembran 16 procesos que solo tenían
  diagrama en el catálogo (riesgos, OKR, contratos, presupuestos, activos y licencias, alta y baja de empresa, alta y
  baja de usuario, subcontratistas y su factura, ventas, reuniones, incidente de seguridad, cambios de alcance,
  formulario público, cartera) y 12 lineales nuevos es/en/zh (recertificación de accesos, cambio de seguridad con
  segundo administrador, retención y bloqueo legal, gobierno de la IA, acción del asistente de IA, conexión de
  integraciones, horas extra, cargos internos, lecciones aprendidas, cumplimiento de licencias, vulnerabilidades del
  software, PIR); lineales 58 → 70. 8 procesos corregidos para reflejar el código (RGPD, cambios, gastos, partes,
  ausencias, facturas, KB, anomalías de acceso). Registro módulo → proceso `app/core/procesos_de_modulo.py`.
- **Auditoría común de las escrituras**: entrada `API_WRITE` en la cadena de la empresa cuando una petición confirma
  cambios que ningún servicio audita (66 ficheros de rutas no auditaban nada).
- **RGPD**: la copia de acceso y portabilidad lleva `other_records` con todas las tablas que tienen datos de la
  persona en la empresa, sin secretos.
- **Retención y bloqueo legal**: tipos `collaboration_messages` y `superadmin_accesses`; la purga de accesos del
  superadmin respeta los bloqueos; registro `RETENCIONES` de todas las purgas.
- **SoD**: la decisión de fase de la cartera en pantalla y la publicación de un artículo de la KB con revisión
  obligatoria ya no las hace quien propuso o escribió.
- **Certificaciones**: `procesos_documentados` mide la cobertura de procesos por módulo.
- **Vigilantes** (escritos sin ejecutar): `tests/test_vigilantes_grc_bpm_2026_11_30.py`.

## Auditorías F4: móvil sin conexión (30-11-2026; migración `234_auditorias_f4`)

Manual técnico: [docs/AUDITORIAS.md](docs/AUDITORIAS.md) §13. Migración solo aditiva (`aud_configuracion.dias_copia_local`
y `dias_descarga`; tabla `aud_copias_sin_conexion` con `organization_id`, RLS y único por empresa).

- **Descargar y trabajar sin red**: pestaña Auditorías › **Sin conexión** (instalar la PWA, para llevar, en este
  dispositivo, por resolver, copias en el servidor y configuración) y ejecutor móvil `/auditorias/:id/movil` con la
  evaluación común, una pregunta por pantalla, botones grandes, cámara (foto sin EXIF y reducida al máximo de la
  empresa), firma y ubicación solo si el tipo la exige y la empresa la permite (D8). La ficha tiene «Trabajar sin
  conexión».
- **Copia local cifrada** (AES-GCM, clave no extraíble) en IndexedDB por persona y empresa; caduca a los días de la
  empresa; al cerrar sesión o cambiar de empresa se borra lo descargado y, según la empresa, lo pendiente (nunca si
  se sale sin red).
- **Sincronización** por las rutas de siempre (empezar, respuestas, evidencias, firmas, enviar) con el bloque
  `sin_conexion`; el servidor reevalúa siempre; evidencias y firmas idempotentes por huella y envío repetido sin error.
- **Conflictos**: si otro auditor la tiene o cambió de estado, lo hecho se guarda como copia en el servidor (ficheros en
  Documentos, confidencial como mínimo) para aplicarla o descartarla con motivo; aviso al responsable.
- **API** +5 rutas de escritura (`RUTAS_ESPERADAS` 1565) y 5 de lectura; códigos `aud_copia_repetida`,
  `aud_copia_resuelta` (es/en/zh).
- **GRC**: registro encadenado `DOWNLOAD_OFFLINE`, `SYNC_OFFLINE` (dispositivo, captura y sincronización),
  `CONFLICT_OFFLINE`, `APPLY_OFFLINE`, `DISCARD_OFFLINE`; retención `auditoria_copias_sin_conexion`; RGPD: copia de
  las copias sin conexión y del dispositivo, supresión del dispositivo y de su ubicación. **BPM** `audit_execution`
  recoge el trabajo sin conexión (es/en/zh). **PWA**: service worker `contecflow-pwa-v27`; el indicador de red cuenta
  también las auditorías por subir.
- Sin probar: `tests/test_auditorias_f4.py`, `frontend/src/lib/auditorias/almacenSinConexion.test.ts` (y ajustados
  `test_auditorias_f0.py`, `test_guardas_deniegan.py`).

## Restos del superadmin, citas de NexusAssist y BPM «Del ticket al PR» (30-11-2026; migración `233_citas_de_nexusassist`)

- **Superadmin con empresa elegida, WebSockets**: las conexiones en tiempo real del superadmin (notificaciones,
  documento, cuaderno, chat de colaboración y los dos de BI) ya no se abren sin filtro: la empresa elegida (elección
  abierta y sin caducar de la empresa del ticket) o ninguna (no devuelven filas); cada 30 s se revalida la elección y,
  al salir, cambiar o caducar, se cierran (4403). El token de WebSocket del superadmin lleva la empresa elegida.
  [docs/seguridad/multitenant.md](docs/seguridad/multitenant.md) §7.5.
- **Catálogos de fábrica**: medidas todas las siembras perezosas desde rutas de datos (tabla en multitenant §7.5). Las
  de datos de cada empresa (Certificaciones, auditorías, BPM, SoD, roles, numeración…) siguen en la empresa. Los
  valores de fábrica de los catálogos comunes (tipos y estados de proyecto, estados de tarea, sectores, categorías de
  gasto, tipos de servicio y unidades de proveedor, conectores del marketplace) se escriben siempre como filas
  globales (`app/services/catalogos_de_fabrica.py`); antes, quien los abría primero con una empresa se quedaba una
  copia propia. Los presets de coste por país se siembran en la empresa que lo pide (antes, la segunda siembra daba
  500 por el único país-empresa).
- **Tests e2e**: si quien entra es superadmin, eligen empresa tras el login (`E2E_ORG`, `E2E_MOTIVO`).
- **NexusAssist**: las citas de documentos de una respuesta se guardan en el mensaje (columna `ai_messages.citas`,
  migración `233_citas_de_nexusassist`, aditiva) y salen al recuperar la conversación del historial; sin el extracto
  (minimización RGPD). [docs/DOCUMENTOS.md](docs/DOCUMENTOS.md) §27.4.1.
- **Service Desk**: la semejanza con la base de conocimiento de la auto-resolución filtra por empresa de forma
  explícita (la del ticket), sin depender solo de la sesión; sin empresa, no compara.
- **BPM**: proceso nuevo con diagrama propio «Del ticket al PR (agente de código)» (`ticket_to_pr`, es/en/zh), con
  salidas de rechazo del plan, bloqueo, cancelación y rechazo del CAB, responsable y enlace a `/settings/ticket-a-pr`
  ([docs/BPM.md](docs/BPM.md) §10).
- **Limpieza**: 259 importaciones sin usar quitadas con ruff (F401/F811) en 195 ficheros de `app/`, dejando fuera los
  que pueden reexportar, registrar modelos o rutas o están en obras de otros encargos; una variable sin usar en el
  motor BPMN y otra en la semilla de chats.
- Sin probar: `tests/test_restos_superadmin_y_nexus_2026_11_30.py` (y ajustados `test_bpm_catalogo_traducible.py`,
  `test_auditoria_2026_11_22_sd_ronda2.py`, `test_auditoria_2026_11_22_servicios_m_z.py`, `test_duplicados_bloque_4.py`,
  `test_grc.py`, `test_pendientes_grc_2026_11c.py`, `lineales.test.ts`).

## Auditorías F3 (30-11-2026; migración `231_auditorias_f3`)

Planificación recurrente, LPA y escalado. Manual técnico: [docs/AUDITORIAS.md](docs/AUDITORIAS.md) §12. Migración
solo aditiva (columnas e índices únicos en `aud_planes`, `aud_auditorias`, `aud_escalados`, `aud_configuracion`).

- **Planificación** (pestaña en `/auditorias`): programas anuales con aprobación, planes con recurrencia RRULE
  (`dateutil.rrule`, ya dependencia), ámbitos del árbol, ventana, aviso previo y antelación por plan, asignación fija,
  por rotación, al azar o por carga que salta ausencias aprobadas y respeta la independencia del tipo (D14);
  calendario (rejilla común con las previstas) y cumplimiento del plan.
- **Generación automática** por el planificador común: tarea `auditorias_planificar` (diaria 06:15, beat o APScheduler
  sin Redis; nunca un hilo de la API); una auditoría por ocurrencia y ámbito con clave única por empresa (dos
  planificadores no duplican); aviso previo al auditor una vez. «Generar ahora» desde el plan.
- **LPA**: niveles editables, banco de preguntas por ejecución (al azar o rotando; copia congelada en la auditoría,
  evaluada con la lógica común), cobertura por capa (% NOK, NOK repetidos, ámbitos cubiertos).
- **Escalado** (D9 medido: el motor de políticas no barre en el tiempo ni sube de nivel → reglas propias): tarea
  `auditorias_escalar` (cada hora :25); auditoría vencida, acción vencida, NC mayor y nota roja tras N horas, una vez
  por regla y objeto, aviso por el sistema común, proceso BPM si la empresa lo tiene publicado, resolución sola;
  5 reglas sembradas por empresa (`app/data/auditorias/reglas_escalado.yaml`).
- **GRC**: auditoría encadenada (actor «sistema» para el planificador y el escalado); retención `auditoria_escalados`
  con bloqueo legal; RGPD (copia de escalados, planes y programas; la supresión quita a la persona de los auditores
  de los planes). BPM nuevos `audit_program`, `layered_process_audit` y `lpa_escalation` (es/en/zh; 58 lineales).
- API: +16 rutas de escritura con guarda (`RUTAS_ESPERADAS` 1560); 6 códigos de error y 5 entidades es/en/zh; 5 avisos.
- Sin probar: `tests/test_auditorias_f3.py` (y ajustados `test_auditorias_f0.py`, `test_guardas_deniegan.py`,
  `test_bpm_catalogo_traducible.py`, `lineales.test.ts`).

## Duplicados dudosos y restos (30-11-2026; migración `232_duplicados_dudosos`)

Los duplicados «dudosos» medidos de nuevo y decididos uno a uno ([docs/propuestas/DUPLICADOS.md](docs/propuestas/DUPLICADOS.md)).
La migración es destructiva (borra columnas y una tabla tras copiarlas y comprobarlas; si algo no cuadra, no borra):
`scripts/copia_antes_de_migrar.py` hace la copia antes ([docs/DESPLIEGUE.md](docs/DESPLIEGUE.md) B.2).

- **Festivos de la empresa en el SLA (D-04, decidido).** Los festivos de *Ajustes › calendario laboral* que valen para
  toda la empresa cuentan como no laborables en el SLA **por defecto**. Cada calendario SLA tiene la opción *Contar los
  festivos de la empresa* para un servicio que sí atiende esos días. **Cambio visible:** un vencimiento que cruce uno
  de esos festivos se alarga ese día. [docs/SERVICE_DESK.md](docs/SERVICE_DESK.md).
- **Slack y Teams (D-16):** el token del bot y la URL del webhook son solo la credencial cifrada de la empresa (la
  misma que usan el canal de Slack del service desk y los avisos de cambios); antes también estaban en la configuración
  de Slack y podían no coincidir. Guardar valida la URL (SSRF) y queda en la auditoría.
- **Avisos de paneles de BI (D-28):** compartir o retirar un panel a alguien le avisa en la campana (bandeja común,
  con sus preferencias). La pestaña «Avisos» del panel lee lo mismo. Los avisos sin destinatario, que nadie veía, ya no
  se guardan.
- **IA (D-30):** destino y cabeceras de cada proveedor en un solo sitio para el chat, el agente con herramientas, el
  listado de modelos y la prueba de conexión.
- **Similitud (D-31):** una sola similitud coseno y un solo respaldo sin modelo, en el servicio de vectores.
- **Roadmap de épicas (D-41):** usa el Gantt común (zoom, hoy, retraso, flechas de dependencia). **Cambio visible:**
  las barras van con el color del estado, no con el de la épica.
- **No se unifican, con el motivo medido en su ficha:** proveedores (D-19, ya enlazados y con la evaluación común
  planificada en Auditorías), etiquetas (D-26), adjuntos (D-27, el pipeline ya es común), alertas y avisos del portal
  (resto de D-28), estados de tarea (D-29, capa intencionada), riesgo por reglas y por IA (D-32, dos preguntas) y
  redirecciones antiguas (D-40, marcadores).

## Duplicados del bloque 4 (30-11-2026; migración `230_bitacoras_en_auditoria_comun`)

Una función por capacidad y una bitácora de auditoría ([docs/propuestas/DUPLICADOS.md](docs/propuestas/DUPLICADOS.md)
D-14, D-15, D-36, D-37). La migración es destructiva (borra 3 tablas tras copiarlas y comprobarlas):
`scripts/copia_antes_de_migrar.py` hace la copia antes ([docs/DESPLIEGUE.md](docs/DESPLIEGUE.md) B.2).

- **Service Desk (D-14)** ([docs/SERVICE_DESK.md](docs/SERVICE_DESK.md) «Una función por capacidad»). Un orquestador de
  asignación para el alta, *Auto-asignar*, *Asignación inteligente*, la recomendación y la explicación; una confianza de
  auto-resolución y una guarda (P1, posible incidente de seguridad) para la IA y los playbooks; un recorrido de radio de
  impacto; una puntuación de riesgo del cambio. **Arreglos:** la IA ya no resuelve sola un P1 ni un posible phishing;
  la recomendación sin grupo ya no propone agentes de otras empresas; *Evaluar riesgo con IA* ya no pisa la puntuación
  ni el informe de impacto del CAB (la lectura de la IA va en `ai_assessment`); la vista 3D del radio de impacto ve toda
  la CMDB (antes 200 CI) y un CI que no existe da 404. **Cambio visible:** el agente de playbooks puntúa con la misma
  confianza que la IA (sin el 30 % por prioridad), así que resolverá solo algo menos; la explicación enseña el umbral de
  la empresa. La RCA ya era una (sin cambios).
- **Auditoría (D-15).** Los cambios de ajustes y credenciales (`settings_audit_log`), los eventos GRC (`grc_audit_log`)
  y las acciones del chat del portal (`portal_conversation_audits`) van a la auditoría común encadenada (`audit_logs`).
  El histórico se importa como bloque marcado detrás de la cadena existente, que no se reescribe; deshacer real.
  `/settings/audit-log` y `/grc/audit-log` responden igual. El rastro del chat del portal ya no se borra con la
  conversación. Siguen aparte, con su motivo en la ficha: decisiones ABAC, evaluaciones de guardarraíl de IA,
  historial de aprobaciones financieras, auditoría del chat interno (ya encadenada), accesos de Auditorías y de
  documentos, e historiales de ticket (`sd_ticket_events` es la bandeja de avisos, no un historial).
- **Diálogos (D-36).** 11 diálogos hechos a mano pasan al `Modal` del kit (o `Drawer`: detalle de un cambio): misma
  cabecera, pie, Esc, foco y aviso de cambios sin guardar. El panel de cartera pasa de 960 a 760 px (la tabla se
  desplaza). Vigilante nuevo `dialogoPropio` (cupo 0; excepciones con motivo).
- **Tipos (D-37).** `Client`, `Risk`, `Resource`, `Task` y `Sprint` con una definición en `services/api`.
- **Resumen ejecutivo de demanda** (PDF y PPTX) en el idioma del usuario (es/en/zh): rótulos, «Sí/No», estados,
  decisiones, fechas y números; antes fijos en castellano. La trazabilidad lleva cabecera y el nombre de la fase.
- Sin códigos de error nuevos. Sin probar: `tests/test_duplicados_bloque_4.py` y los ajustados de GRC
  (`test_grc.py`, `test_grc_revision_2026_11b.py`, `test_pendientes_grc_2026_11c.py`) y del chat del portal.

## Duplicados del bloque 3 y ABAC de documentos (30-11-2026; migración `229_duplicados_con_migracion`)

Una fuente por dato en lo que necesitaba migración ([docs/propuestas/DUPLICADOS.md](docs/propuestas/DUPLICADOS.md)
D-02, D-03, D-04, D-20). La migración copia con los **mismos ids**, comprueba fila a fila (si algo no cuadra, para sin
borrar nada), borra las 8 tablas de origen y se deshace de verdad. Es destructiva: `scripts/copia_antes_de_migrar.py`
hace la copia antes ([docs/DESPLIEGUE.md](docs/DESPLIEGUE.md) B.2).

- **Comentarios (D-02).** Una tarea tiene **un solo hilo**: lo que se escribe en su ficha y lo que se escribe en
  Menciones es lo mismo (`threaded_comments`). Los comentarios de las páginas wiki también van al hilo (mismas rutas;
  ahora comentar o resolver exige ver la página). Un ticket comenta solo en el service desk: los comentarios en hilo
  de tickets pasan a **notas internas** (antes el detalle los mostraba como públicos y con autor «Usuario»); comentar
  un ticket desde Menciones deja una nota interna (sin respuestas). La demanda y los paneles de BI siguen con sus
  comentarios (motivo en la ficha).
- **Campos personalizados (D-03).** Un solo sistema (`custom_fields`): los campos de un proyecto son campos de tarea
  con proyecto. La pantalla del proyecto enseña también, de solo lectura, los campos de tarea de la empresa
  («De la empresa»); una clave no puede repetirse entre los dos; borrar un campo de proyecto ya no borra los valores.
- **Calendarios SLA (D-04).** Un solo calendario SLA (`sla_calendars`). Los «SLA schedules» sin pantalla se copiaron
  como calendarios (con su «por defecto» y el país de cada festivo). `/bookings/sla-schedules*` queda como alias
  (deprecated) y calcula el vencimiento con el motor SLA (zona horaria y minutos incluidos).
- **Vistas guardadas (D-20).** Una sola tabla (`saved_filters`): también las vistas de la lista de vulnerabilidades y
  las búsquedas guardadas del chat. Misma API y mismas pantallas.
- **No forzados (D-16, D-17)**, con el motivo medido en su ficha: el cifrado y la rotación de secretos ya son comunes
  a todos los almacenes; los webhooks salientes del chat ya se retiraron el 22-11.
- **ABAC de documentos (regresión del gestor documental F4).** Una política ABAC por proyecto sobre documentos
  (`recurso.project_id`) volvía a no encajar nunca porque el proyecto vive en los enlaces del documento desde F4. Ahora
  se lee de los enlaces, con el mismo predicado que el permiso implícito de proyecto; además `recurso.project_ids`
  (lista) sirve para documentos enlazados a varios proyectos ([docs/DOCUMENTOS.md](docs/DOCUMENTOS.md) §27.6).
- 1 código de error nuevo es/en/zh (`hilo_ticket_sin_respuestas`). Sin probar: `tests/test_duplicados_bloque_3.py` y
  `tests/test_abac_por_recurso.py` §4.

## Biblioteca de Certificaciones editable (30-11-2026; sin migración)

La pestaña **Certificaciones › Biblioteca** ya no es de solo lectura (con `certificaciones.administrar`). Manual
técnico: [docs/CERTIFICACIONES.md](docs/CERTIFICACIONES.md) §3.1.1.

- **Marcos propios** de la empresa: crear, editar, desactivar y reactivar; borrar solo si nunca se usaron (programa,
  auditoría o certificado). Las claves de la plataforma están reservadas.
- **Marcos de la plataforma**: editar nombre, versión, niveles y descripción, y desactivar; nunca se borran. Lo
  editado queda marcado y la puesta al día de la semilla ya no lo pisa.
- **Controles**: crear controles propios, editar, desactivar y reactivar; **correspondencias** control ↔ marco/nivel:
  añadir, editar y quitar con la misma validación que la carga del contenido. Un control cuyas correspondencias se
  tocan queda como editado: la semilla deja de añadirle, cambiarle o recrearle correspondencias.
- Pantalla con acciones por fila (ver controles del marco, editar, desactivar, borrar), «Nuevo marco», «Nuevo
  control», filtro de origen (plataforma/propios) y «Mostrar los desactivados»; pastillas *Plataforma*, *Propio*,
  *Editado* y *Desactivado*. Los marcos propios salen con su nombre en todas las pestañas.
- Lo desactivado no se ofrece en altas nuevas (programas, auditorías, certificados), no entra en las declaraciones
  de aplicabilidad nuevas ni en **Auditorías › generar desde norma**, que ahora ve también los marcos y controles
  propios. Desactivar no borra nada.
- Todo en la auditoría encadenada con antes/después (`DEACTIVATE`/`REACTIVATE` aparte); 12 códigos de error es/en/zh.
  API: +7 rutas de escritura con guarda (1544).
- De paso: el vacío de «Linaje» en Plataforma de datos usa la pieza de vacío del kit.
- Sin probar: `tests/test_certificaciones_biblioteca_2026_11.py` (y ajustado `test_guardas_deniegan.py`).

## Auditorías F2 (30-11-2026; sin migración)

Menú **Auditorías** (D1) con la ejecución en la web. Manual técnico: [docs/AUDITORIAS.md](docs/AUDITORIAS.md) §11.

- **Mi bandeja** única: auditorías por hacer, firmar o revisar, hallazgos por corregir o cerrar, acciones por hacer y
  eficacias por verificar, de Auditorías **y de Certificaciones** (comparten tablas).
- **Hacer una auditoría** en `/auditorias/<id>`: un auditor a la vez, nota y semáforo al momento con la misma
  evaluación que el servidor, fotos, vídeo y adjuntos en Documentos (clasificados; fotos y firmas como mínimo
  confidenciales), firma en pantalla del auditor y del auditado, envío completo, cambios tras enviar con motivo.
- **Revisión y cierre** por otra persona si el tipo exige independencia; hallazgos propuestos → hallazgos; nunca
  favorable con NC mayor abierta. **Informe PDF** con el exportador único y la marca de la empresa.
- **Acciones** con clase y método de causa (simple, 5 porqués, Ishikawa, 8D) que **son tareas**; verificación de
  eficacia diferida; destino del hallazgo a **riesgo** o **lección aprendida**.
- **Panel** de gestión. **Constructor**: subir la imagen del estándar y editar las etiquetas de riesgo.
- **GRC**: 5 reglas SoD nuevas del módulo en GRC › SoD (las empresas existentes las reciben una vez) con la
  infracción registrada; registro ABAC de `/api/v1/auditorias` y `/api/v1/certificaciones` (faltaba).
- **Códigos** `AUD-`/`HAL-`/`PRA-`/`PLA-` por la numeración común (ya no se repiten tras un borrado).
- API `/api/v1/auditorias` (+21 rutas de escritura con guarda: 1535). 33 códigos de error es/en/zh. BPM «Ciclo de una
  auditoría» y «Hallazgo, no conformidad y acción» al día.
- Sin probar: `tests/test_auditorias_f2.py` (y ajustados `test_guardas_deniegan.py`, `test_duplicados_bloques_1_y_2.py`).

## Duplicados, bloques 1 y 2 (30-11-2026; sin migración)

Unificados los duplicados aprobados de [docs/propuestas/DUPLICADOS.md](docs/propuestas/DUPLICADOS.md) (cada ficha lleva su «✅ hecho»). Lo que puede notarse:

- **Numeración de códigos (D-05), arregla un 500.** «Certificaciones › contecflow como proveedor» fallaba con `UNIQUE projects.organization_id, projects.code` (PRJ-0001 sembrado y secuencia nueva en 0); afectaba a todas las altas de proyecto. Ahora hay una sola numeración (`numbering`): secuencia por empresa y entidad bloqueada hasta el commit, que arranca en el mayor número ya usado y salta cualquier código ocupado (altas a mano, semillas, importaciones), con la configuración de Configuración › Numeración. Pasan por ella tickets, problemas, KB, CI, subcontratas, sprints, peticiones del portal, cargos internos, Certificaciones y los proyectos que crean la conversión de oportunidades, el importador CSV (antes `IMP-n`) y las tareas del chat (antes `CHAT-` al azar, ahora `TSK-`). Manual: [docs/NUMERACION.md](docs/NUMERACION.md). Pendiente: los códigos AUD/HAL/PRA/PLA de Auditorías (zona de otro trabajo en curso).
- **Importación CSV de imputaciones (D-06), arregla un control GRC.** Cada fila pasa por la misma validación que el alta normal (cierre de periodo, fecha futura, proyecto asignado, tarifa, topes diario y semanal, duplicados, horas extra) y guarda coste y tarifa congelada; la hoja semanal se recalcula para aprobación. Las filas que incumplen se rechazan con su código; antes entraban sin control y sin coste (margen inflado). El cronómetro usa el mismo tope diario.
- **Aprobación de asignaciones de ALM (D-21).** El importe que evalúa el flujo de aprobación es el coste anual en la moneda de la empresa, con la misma regla que el coste (antes sin convertir moneda: el umbral podía no saltar).
- **Slack y Teams (D-13):** una sola API de envío (`integrations`); mismos mensajes. Los avisos de Teams de M365 salen ya por el emisor común (URL validada).
- **Rutas obsoletas (D-08, D-11):** `/automation-workflows`, `/ai-modules`, `/ai-chat`, las rutas `deprecated` de `advanced-config` (`rate-tables`, `task-types`, `vacation-policies`), varios alias «compat» y `/bookings/gantt-leveling` salen de OpenAPI pero **siguen respondiendo**; si una integración las usa, pásala a la vigente: [docs/integraciones/RUTAS_OBSOLETAS.md](docs/integraciones/RUTAS_OBSOLETAS.md). Arreglado: la lista de flujos multipaso de Enterprise mostraba reglas de automatización.
- **Planificador (D-24):** los pasos tras una espera de los flujos de automatización avanzan solos (tarea nueva `automatizaciones-cola-de-flujos`, cada minuto; antes solo al pulsar «procesar cola»). Los flujos en espera del diseñador del Service Desk y la purga de suscripciones push pasan del bucle de la API al planificador común (`sd-flujos-esperas`, `colaboracion-purgar-suscripciones-push`): con varias réplicas ya no corren dos veces.
- **Exportación (D-22):** CSV y Excel por el exportador único (protección contra fórmulas incluida); Excel de gastos y de BI con el estilo común; PDF del cuaderno y del resumen ejecutivo de demanda con la marca de la empresa.
- **BI (D-23):** la previsión de series y las alertas inteligentes usan el motor analítico (bandas comunes ±1,96·σ; sin Prophet, Holt).
- Sin cambio visible: tareas (D-07), esquemas (D-09), `settingsApi` (D-10), paginación (D-25: sin la cabecera `X-Total-Pages`, que no leía nadie), descargas (D-35), moneda (D-38; las cifras de traducción con IA muestran 4 decimales fijos), estado sin red (D-39) y `docs/CERTIFICACIONES.md` al día con las tablas `aud_*` (D-44).
- Sin probar: `tests/test_duplicados_bloques_1_y_2.py`, `tests/test_exportacion_unica.py`, `frontend/src/__tests__/hooks/useOnlineStatus.test.tsx`, `frontend/src/__tests__/formatearMonedaDecimales.test.ts` (y ajustados `test_dominio_de_tareas_una_sola_vez.py`, `test_auditoria_2026_11_22_mz_ronda2.py`, `test_m365_error_sanitization.py`, `test_asistente_de_reuniones.py`, `test_autoplanificar_sin_fecha.py`, `test_modulos_de_ia_gobernados_2026_11.py`, `test_report_pdf_layout.py`, `test_auditoria_2026_11_arquitectura_c3.py`); se ejecutan en la prueba general.

## Migración 228 (30-11-2026): Documentos F5, portal, medios y cierre del gestor

- **Portal de clientes: «Preguntar» en Wiki y conocimiento.** El cliente pregunta en su idioma (los 8 del portal) sobre lo que ya tiene publicado: KB pública, páginas de wiki del portal de sus proyectos y documentos del portal de sus proyectos. Respuesta con citas que se abren en el portal; nunca documentos internos; permisos aplicados antes de buscar; lo que pase del tope de la IA externa, solo con IA local o en extractos. Se apaga por empresa (`CONOCIMIENTO_PORTAL_ACTIVO`). Rutas `/api/v1/portal/conocimiento/*`.
- **Vídeo y audio**: se transcriben con el STT propio (local primero: faster-whisper, `whisper` o un servidor local; uno externo solo si la clasificación no pasa del tope; si no hay proveedor permitido, la transcripción queda pendiente con estado visible) y se citan **por segundo**: la cita abre el reproductor en ese momento. Ficha: reproductor, transcripción por segmentos, «Transcribir de nuevo» y «Borrar» (RGPD: la voz es dato personal). Tarea nueva `documentos-transcribir` (cada 5 min).
- **Marca de agua en imágenes y ofimática** (convertida a PDF con LibreOffice). **Se acaba la descarga directa** (URL presignada de S3 o enlace con token) de lo confidencial o superior: solo con sesión, por la descarga marcada. Ajustes `DOCUMENTOS_MARCA_SIN_CONVERSOR` (`entregar`/`bloquear`) y `DOCUMENTOS_CONVERSOR_OFIMATICA`.
- **Nexus**: las citas de documentos de una ejecución van en una sola serie (antes cada llamada empezaba en [1]). **NexusAssist** responde con citas numeradas del índice común (documentos, wiki, lecciones, cuaderno) y las de la KB se abren en su artículo.
- **Ficha de hito** con pestaña Documentos (botón «Documentos» en cada hito).
- **Retirados los atributos de compatibilidad** `Document.project_id`/`client_id`/… y `Document.category`: todos los módulos usan enlaces y tipo documental (la API no cambia de forma; la subida acepta `milestone_id`).
- **Cola Celery propia `documentos`**: el worker debe arrancar con `-Q celery,documentos` (docker-compose y setup ya lo hacen; si arrancas el worker a mano, añádelo, o vacía `CELERY_COLA_DOCUMENTOS`). Sin Redis, el planificador integrado usa un ejecutor propio para estas tareas.
- **Texto completo por idioma** (PostgreSQL: «contratos» encuentra «contrato»), docling opcional para tablas de PDF (`CONOCIMIENTO_DOCLING`, apagado).
- **Despliegue**: la imagen trae `ffmpeg` (`CON_MEDIOS=1`); LibreOffice (`CON_OFIMATICA=1`), tesseract (`CON_OCR=1`) y los extras de Python (`CON_EXTRAS_DOCUMENTOS=1`, `requirements-documentos.txt`) son opcionales ([DESPLIEGUE §F.7](docs/DESPLIEGUE.md)).
- **GRC**: tabla nueva `documentos_transcripciones` (empresa, RLS, retención y bloqueo legal propios), preguntas del portal con `client_user_id` (RGPD del usuario del portal), auditoría `TRANSCRIBE`/`TRANSCRIPT_DELETE`; BPM «Transcripción de vídeo y audio» y «Pregunta del cliente a la documentación».
- Detalle: [docs/DOCUMENTOS.md](docs/DOCUMENTOS.md) §27. Sin probar: `tests/test_gestor_documental_f5.py`, `tests/test_retirada_compatibilidad_documentos_f5.py`, `frontend/src/__tests__/gestorDocumentalF5.test.tsx` (y ajustados `test_fusion_de_conocimiento_f4.py`, `test_guardas_deniegan.py` 1535 → 1537, `test_bpm_catalogo_traducible.py`, `lineales.test.ts`); se ejecutan en la prueba general.

## Auditorías F1 (30-11-2026; sin migración): formularios de auditoría

- **Pantalla nueva `/auditorias/formularios`** (solo por dirección hasta F2, que añade el menú «Auditorías»; `auditorias.ver` para ver, `auditorias.plantillas` para editar): biblioteca de plantillas de la empresa y sembradas, constructor de secciones y preguntas de los 17 tipos (peso, obligatoria, crítica, N/A, evidencia exigida, tolerancias, clasificación, control común, niveles LPA, lógica «se ve si» / «obligatoria si»), vista previa con nota y semáforo al momento, versiones (borrador → publicada congelada con huella → nueva versión) con comparación, duplicar, exportar/importar JSON, bancos de preguntas, «generar desde norma» (catálogo de Certificaciones, sin IA) y traducción es/en/zh (catálogo local y, si la empresa lo activa, su servicio de traducción). Manual: [docs/AUDITORIAS.md](docs/AUDITORIAS.md) §10; usuario: README §15.10.
- **API `/api/v1/formularios`**: 17 rutas de escritura con `auditorias.plantillas` (o `auditorias.ver` en la evaluación de la vista previa) y 9 de lectura; `RUTAS_ESPERADAS` 1497 → 1514. Códigos de error `frm_*` en es/en/zh (contenido no válido, no publicable, clave repetida, borrador ya abierto, segregación al publicar, importación, norma sin controles, banco sembrado…).
- **Una lógica, dos lados**: la evaluación (visibilidad, obligatorias, validez, nota, semáforo, hallazgos propuestos) está en `app/services/formularios/evaluar.py` y su gemela `frontend/src/lib/formularios/evaluar.ts`, con test de paridad sobre los mismos casos (`app/data/formularios/casos_de_paridad.json`).
- **Puede notarse**: una versión de formulario publicada ya no se puede cambiar por ningún camino (también por el ORM: guarda en `before_flush`, `app/db/formularios_congelados.py`); se cambia abriendo una versión nueva. Editar una plantilla sembrada la marca como editada y la siembra deja de ponerla al día.
- **GRC y BPM**: auditoría encadenada de cada cambio (crear, guardar, publicar, versionar, descartar, retirar, borrar, duplicar, exportar, importar, traducir); segregación diseñador/publicador opcional (`aud_configuracion.disenador_no_publica`); la copia RGPD incluye las plantillas y versiones de la persona. Proceso BPM `audit_template_publication` (es/en/zh; 67 sembrados, 53 lineales).
- Sin probar: tests en `tests/test_formularios_f1.py` y `frontend/src/lib/formularios/evaluar.test.ts` (y ajustados `test_bpm_catalogo_traducible.py`, `lineales.test.ts`, `test_guardas_deniegan.py`), se ejecutan en la prueba general.

## Migración 227 (30-11-2026): flujos de otros editores en el BPM

- **Todo flujo definido en un editor aparece solo en el BPM como proceso, siempre sincronizado** (paso 1 de 2): flujos de aprobación, reglas y flujos de automatización, flujos de demanda, estados de proyecto, diseñador del service desk, políticas y ciclos de vida de ticket. No cambia cómo se ejecuta ninguno. Excluido, con su motivo: reglas de escalado, enrutado, SLA y formularios dinámicos del service desk, reglas de escalado de auditorías, preferencias de avisos de colaboración y grupos de aprobadores ([docs/BPM.md](docs/BPM.md) §12.1).
- Tabla nueva `bpm_flujos_origen` (empresa NOT NULL, RLS, únicos por empresa); los procesos son `bpmn_processes` con `source_kind = 'flujo'`. Se sincronizan al confirmar un cambio (evento de SQLAlchemy y cola), **al arrancar** (todas las empresas, idempotente por huella) y cada noche (tarea `bpm_flujos_reconciliar`, 03:40). Cambio de definición → versión nueva; origen borrado o inactivo → proceso archivado.
- **Pantalla BPM**: etiqueta y filtro por origen, detalle de solo lectura con «Abrir en su editor» y cifras de uso medidas (ejecuciones, duración media y p90, paso donde más se atasca; «Sin datos» si su motor no lo registra). Textos `bpm_flujos.*` en es/en/zh.
- **API**: `origen` en `GET /bpmn-processes`; `GET /bpmn-processes/{id}/uso-de-flujo`; `POST /bpmn-processes/flujos/sincronizar` (`bpm.gestionar`). Editar, versionar, publicar, retirar, archivar, borrar o iniciar un proceso de flujo da 409 `bpm_proceso_de_flujo_solo_lectura` (es/en/zh).
- **GRC**: auditoría encadenada (`SYNC_CREATE`, `SYNC_VERSION`, `ARCHIVE`, `RESTORE`, `SYNC`); medida nueva `procesos_documentados` de Certificaciones en el control «Procedimientos de operación documentados» (ISO 27001 A.5.37); sin retención (documentación de procesos); RGPD: el responsable se guarda como id.
- **Puede notarse**: tras actualizar, el catálogo del BPM crece con un proceso por cada flujo de los editores; el primer arranque los crea.
- Propuesta del paso 2 (unificar motores, sin implementar): [docs/propuestas/FLUJOS_EN_BPM.md](docs/propuestas/FLUJOS_EN_BPM.md).
- Sin probar: `tests/test_flujos_en_bpm.py` y `frontend/src/pages/bpm/flujos.test.ts` (y ajustado `tests/test_contenido_certificaciones.py`); se ejecutan en la prueba general.

## Migración 226 (30-11-2026): Documentos F4, fusión y retirada de duplicados

- **Una sola base de conocimiento** (deuda #62): los artículos de la «KB de IA» (`ai_kb_articles`) pasan a la del Service Desk con el **mismo id**, su número `KB-xxxx`, etiquetas, visitas, votos, revisor, ticket de origen y categoría (`categoria_ia`, `is_ai_generated`); nunca públicos; con su versión 1. Se borran `ai_kb_articles` y los vectores propios de la KB (`sd_kb_articles.embedding` y `embedding_vec` con sus HNSW). Las rutas `/ai-modules/kb*` siguen igual sobre la KB única; lo generado por IA nace en **borrador** y lo publica quien revisa.
- **Índice común con cuatro fuentes más** (D8): artículos de la KB, páginas de la wiki, lecciones aprendidas y, **solo si su dueño lo activa** por cuaderno, páginas de «Mi cuaderno». Cada una con el permiso de su pantalla aplicado antes de ordenar y su clasificación. Se indexan al cambiar (tras confirmar) y la tarea `conocimiento-reintentar` hace el **reindexado inicial** de todo lo existente.
- **Nexus y Service Desk** sacan la KB del índice común con el permiso de la persona; el portal, lo publicado y público. Arreglado: la búsqueda de la KB de IA sin modelo de frases devolvía vacío (ahora busca por texto).
- **Huecos de conocimiento** desde las abstenciones del índice y las respuestas valoradas como no útiles (`sd_kb_gaps`, origen `indice_*`).
- **D13**: las 5 columnas de ficha de `documents` y `category` desaparecen (lo que quedaba pasa a `documentos_enlaces` y al tipo); las fichas se leen por enlaces. Rutas nuevas `GET /documents/by-client/{id}` y `/by-milestone/{id}`. Se borran las tablas del conector antiguo (`enlaces_documentales`, `carpetas_documentales`, sin filas). Las concesiones de documento y de carpeta **no se fusionan** (motivo en docs/DOCUMENTOS.md §26.6).
- **Papelera de carpetas** (`GET /documents/papelera/carpetas`) y restaurar un documento cuya carpeta está en la papelera **eligiendo** restaurar la carpeta o dejarlo en la raíz (sin elegir: 409 `documento_carpeta_en_papelera`).
- **Valoración de respuestas** («Útil» / «No útil» con comentario): `POST /conocimiento/preguntas/{id}/valorar`, auditada.
- **Marca de agua** para lo confidencial o superior (`DOCUMENTOS_MARCA_DESDE`): vista previa y descarga de PDF (`GET /documents/{id}/descarga-marcada`); un PDF que no se puede marcar no se entrega.
- **Pantallas**: papelera de carpetas, valorar, salud del índice y «Reindexar todo» en Configuración › Documentos, grupo «Documentos» en `/search`, citas pulsables en Nexus Agent, ajuste «Índice de búsqueda» del cuaderno; los enlaces de cita abren la página de wiki, la lección o el artículo de la KB. Textos es/en/zh.
- **Puede notarse**: tras actualizar, el índice tarda unos ciclos de 15 min en tener la KB, la wiki y las lecciones (o «Reindexar todo»); los cuadernos no entran hasta que su dueño lo active. Nada nuevo es visible para quien antes no lo veía.
- **GRC**: auditoría `INDEX_ON`/`INDEX_OFF`, `CONOCIMIENTO_VALORACION`, `DOWNLOAD`; RGPD borra los fragmentos del cuaderno de la persona y la valoración con la pregunta; BPM «Creación de Artículos KB» con descripción al día (es/en/zh, mismos pasos).
- Sin probar: `tests/test_fusion_de_conocimiento_f4.py`, `tests/test_conocimiento_pgvector.py` (sustituye a `test_kb_vectores_pgvector.py`) y casos nuevos en `frontend/src/__tests__/gestorDocumentalPantallas.test.tsx` (ajustados `test_gestor_documental_f1.py`, `test_kb_calidad_2026_11.py`, `test_guardas_deniegan.py`, `test_multitenant_estructura_2026_11_29.py`); se ejecutan en la prueba general. Manual: [docs/DOCUMENTOS.md](docs/DOCUMENTOS.md) §26.

## Motor analítico F5b: ejemplos validados y restos de BI (30-11-2026; sin migración)

- **Ejemplos validados** en `/metricas/catalogo` (pestaña nueva, `analitica.catalogo`): lista con búsqueda, filtros (estado, tipo, origen) y paginación, ver el plan y **retirar / volver a activar** (auditado con antes y después; no se borra). Rutas nuevas `GET /api/v1/analitica/preguntas/ejemplos` y `PUT /api/v1/analitica/preguntas/ejemplos/{id}`; códigos `analitica_ejemplo_no_encontrado` y `analitica_ejemplo_migrado_no_activable` (es/en/zh).
- **18 métricas nuevas en el catálogo** (semilla v3, en borrador hasta certificarlas): `ingresos_cartera`, `costes_cartera`, `margen_bruto_cartera`, `facturas_pendientes_importe`, `clientes_activos`, `pipeline_abierto`, `oportunidades_abiertas`, `proyectos_riesgo_alto`, `margen_medio_proyectos`, `tickets_en_curso`, `tickets_resueltos`, `mttr_minutos`, `sla_cumplimiento_resueltos`, `sla_brechas_resolucion`, `personas_activas`, `ausencias_hoy`, `ausencias_pendientes`, `objetivos_okr`. Las calculadas usan el mismo código que el panel. **Puede notarse**: las teselas de Finanzas, Métricas del service desk y Equipo leen del catálogo (misma cifra que BI y Nexus); el pipeline del panel de Finanzas ya no cuenta las oportunidades canceladas.
- **Canal de auditoría `panel`** para las lecturas de las teselas (antes `api`).
- **NexusAssist** recupera la conversación del motor al restaurar una conversación guardada de «Preguntar a los datos».
- **Excel y PowerPoint de paneles de BI** (`/bi/export/*`) con los rótulos en el idioma de quien descarga.
- **Narrativa ejecutiva**: vuelve a hablar de margen medio, oportunidades abiertas y proyectos en riesgo alto (informe de sistema `exec_kpi_summary` con 3 bloques más; caché `v5`).
- **GRC**: la copia y la supresión RGPD recorren comentarios y reacciones de paneles; tipo de retención nuevo `bi_instantaneas_de_datos` (instantáneas de datasets y datos ETL sin sincronizar guardados en ajustes, con bloqueo legal). Sin capacidades nuevas; BPM sin cambios.
- Sin probar: `tests/test_motor_analitico_f5b.py` y `frontend/src/__tests__/motorAnaliticoF5b.test.tsx` (y ajustados `test_motor_analitico_f5.py` y `cifraDelCatalogo.test.tsx`); se ejecutan en la prueba general. Manual: [docs/MOTOR_ANALITICO.md](docs/MOTOR_ANALITICO.md) §17.

## Arranque: setup.bat en CRLF y Docker detrás de un proxy corporativo (30-11-2026; sin migración)

- **`setup.bat` volvía a fallar** con «El sistema no encuentra la etiqueta por lotes especificada: wait_backend»: había quedado en LF. Vuelve a CRLF y `tests/test_finales_de_linea_setup.py` vigila que los `.bat`/`.cmd` vayan en CRLF y los `.sh` en LF.
- **`setup docker` detrás de un proxy que inspecciona TLS**: las raíces de confianza del equipo se exportan a `deploy/ca/equipo.pem` (fuera de git) y entran en los builds como secreto `ca_equipo` (npm y pip), sin quedar en la imagen. Se construye antes de levantar y el error de construcción ya no se atribuye a las migraciones. [docs/DESPLIEGUE.md](docs/DESPLIEGUE.md) §G.
- Mensajes de pgvector del lanzador sin acentos (la consola de Windows los mostraba rotos).

## Migración 225 (30-11-2026): Auditorías de todo tipo, F0 (datos, migración desde Certificaciones, semillas)

- **Módulo Auditorías y motor de formularios común** (decisiones D1–D14 del 30-11-2026, [docs/propuestas/AUDITORIAS.md](docs/propuestas/AUDITORIAS.md) §7): 20 tablas nuevas (`frm_*` y `aud_*`) con empresa obligatoria, RLS y únicos por empresa. Manual técnico: [docs/AUDITORIAS.md](docs/AUDITORIAS.md); usuario: README §15.10. Sin rutas ni pantallas propias todavía (F1–F3).
- **Puede notarse: Certificaciones se unifica (D2).** `cert_auditorias`, `cert_hallazgos`, `cert_acciones`, `cert_accesos` y `cert_accesos_registro` pasan a `aud_*` con los **mismos ids y códigos** y desaparecen; `cert_paquetes.acceso_id` apunta a `aud_accesos`. La migración comprueba fila a fila y **para sin borrar** si algo no cuadra. Las rutas y la pantalla de Certificaciones responden igual (alias hasta F6). Los códigos `AUD-`/`HAL-` se cuentan sobre todas las auditorías de la empresa. Deshacer: se niega si el módulo ya tiene datos propios, salvo `AUDITORIAS_DESHACER_DESCARTANDO=1`.
- **Semillas en YAML es/en/zh** (`app/data/auditorias/`): 23 tipos (todas las familias, los 7 de certificación con la clave de siempre; ubicación apagada, D8), 4 niveles LPA y 8 plantillas (5S, LPA con banco, ISO 9001, 14001, 45001, Gemba, proveedor, inspección de seguridad) con su versión publicada y congelada (huella SHA-256). Se siembran al arrancar en cada empresa y respetan lo editado.
- **Capacidades** `auditorias.ver`, `.ejecutar`, `.gestionar`, `.plantillas`, `.administrar`. **GRC**: tipos de retención `auditorias`, `auditoria_evidencias` y `auditoria_accesos_registro` con bloqueo legal; RGPD (copia; la supresión quita la ubicación). **BPM**: `audit_execution` y `audit_nonconformity_capa` (es/en/zh; 66 sembrados, 52 lineales). 4 códigos de error es/en/zh.
- Sin probar: tests en `tests/test_auditorias_f0.py` (y ajustados `test_certificaciones.py`, `test_bpm_catalogo_traducible.py`, `lineales.test.ts`), se ejecutan en la prueba general.

## Motor analítico: «¿Por qué ha cambiado?» y «Guardar como ejemplo» en pantalla (30-11-2026; sin migración)

- **¿Por qué ha cambiado?** (`POST /analitica/metricas/{clave}/explicar`, `analitica.metricas`): botón en la ficha de la métrica certificada y en la respuesta del motor cuando es de una métrica. Compara dos periodos (por defecto 30 días y los 30 anteriores), con desglose opcional por dimensión: totales, diferencia, variación, gráfico de barras (paleta de gráficas) y tabla con el aporte de cada valor. En métricas no aditivas avisa (`analitica_cambio_no_aditivo`, traducido) y no hay aporte.
- **Guardar como ejemplo** (`POST /analitica/preguntas/{id}/ejemplo`, `analitica.catalogo`): botón en la respuesta de una conversación, con confirmación y aviso de éxito.
- Sin ruta de listado de ejemplos validados en el servidor: la lista en `/metricas/catalogo` queda pendiente de esa ruta (hecha después, ver «Motor analítico F5b»). Textos es/en/zh en el grupo `analitica`. Sin probar: tests en `frontend/src/__tests__/motorAnaliticoPantallas.test.ts` (se ejecutan en la prueba general).

## Pantallas de Documentos (30-11-2026, F3 del gestor documental; sin migración)

- **`/documents` rehecha** («Documentos»): explorador con árbol de carpetas (crear, ajustar —tipo por defecto, clasificación, retención, heredar o no—, permisos con excepción y caducidad, mover, a la papelera), lista o rejilla con filtros (tipo, clasificación efectiva, estado de la versión, etiquetas, vinculado con proyecto o cliente), búsqueda por título y **en el contenido** (híbrida, con cita) y acciones masivas (mover, clasificar, a la papelera). Manual: README §18.5; técnico: [docs/DOCUMENTOS.md](docs/DOCUMENTOS.md) §25.
- **Ficha del documento**: vista previa que abre la página citada, versiones con estados (enviar a aprobación, aprobar/rechazar —quien subió la versión no puede: separación de funciones—, retirar), metadatos con el formulario del tipo, clasificación propia frente a la efectiva, «quién puede ver esto y por qué», enlaces, revisión periódica, retención y disposición, reindexar, historial de auditoría (con `empresa.administrar`) y preguntar solo a ese documento. El resumen con IA se desactiva, con su aviso, si la clasificación no deja enviarlo a una IA externa.
- **Papelera** (mía y de la empresa) con restaurar, borrar del todo y vaciar (respeta el bloqueo legal).
- **Preguntar a los documentos** (capacidad `conocimiento.preguntar`): chat con las piezas comunes; cada respuesta con sus citas, que abren el documento en la página y el párrafo citados.
- **Configuración › Empresa y marca › Documentos** (`documentos.gestionar`): papelera, clasificación por defecto y tope para la IA externa; tipos documentales con sus campos (es/en/zh), retención, disposición, aprobación y revisión; tipo por defecto de cada carpeta.
- **Puede notarse**: la pestaña Documentos de proyecto, ticket y tarea es ahora el mismo explorador (sin árbol) y **el cliente tiene la suya** (su carpeta); `/documents` pide `documentos.ver` (antes `colaboracion.ver`; los dos son del personal interno). Se retiran `DocumentsPanel` y la pantalla antigua.
- Textos es/en/zh (bloque `documentos`, 438 claves). `comprobarChatUnico` vigila el panel de preguntas. Sin probar: tests en `frontend/src/__tests__/gestorDocumentalPantallas.test.tsx` (se ejecutan en la prueba general).

## Migración 224 (30-11-2026): índice de documentos y preguntas con cita (F2 del gestor documental)

- **Buscar y preguntar a los documentos** (backend; la pantalla llega en F3): cada versión vigente se indexa sola al subirla (PDF con OCR de páginas escaneadas, Word con `python-docx`, Excel, PowerPoint, OpenDocument, HTML y texto) en fragmentos que saben su página, párrafo u hoja. `GET /api/v1/conocimiento/buscar` (búsqueda híbrida: texto completo y vectores) y `POST /api/v1/conocimiento/preguntar` (respuesta con **cita exacta**: documento, versión, página o párrafo; o «no tengo información suficiente»). Manual: [docs/DOCUMENTOS.md](docs/DOCUMENTOS.md) §15-§24.
- **Mismos permisos que la pantalla, antes de ordenar**: el predicado de lectura de F1 va en la misma consulta SQL que ordena por texto o similitud; un documento que no puedes abrir nunca sale en la búsqueda, en la respuesta ni en lo que ve la IA.
- **D6, puede notarse**: si las fuentes son «confidencial» o «restringido», la respuesta solo la redacta un proveedor de IA **local** (Ollama o dirección local/privada; `CONOCIMIENTO_PROVEEDORES_LOCALES`) sin respaldo a otro; sin proveedor local se dan solo los extractos con su cita. Nexus y MCP no reciben en claro lo que pasa del tope. `call_ai` gana `respaldo` y `temperature`.
- **Un único servicio de vectores** (D5, `app/services/conocimiento/vectores.py`): los 6 sitios que llamaban al modelo de frases por su cuenta (sugerencias y calidad de la KB, lecciones, KB de IA, inteligencia de incidentes y asignación semántica) pasan por él. Local por defecto; por empresa, el endpoint de vectores de un proveedor de IA (`CONOCIMIENTO_VECTORES_*`). **Puede notarse**: la KB de IA (`ai_kb_articles`) ya no guarda vectores TF-IDF (no comparables entre procesos): sin el modelo de frases, su búsqueda por vector queda vacía.
- **pgvector (D3)**: el compose pasa a `pgvector/pgvector:pg16`; `setup.sh`/`setup.bat` dicen el estado (`scripts/estado_pgvector.py`) y `python -m app.db.rls` lo activa en una base que cambie de imagen. **Al pasar de `postgres:16-alpine`: `REINDEX DATABASE`** ([docs/DESPLIEGUE.md](docs/DESPLIEGUE.md) §F). Sin pgvector todo funciona con texto completo.
- **Nexus, MCP y Service Desk**: herramientas `buscar_documentos` y `preguntar_documentos` (Nexus) y `search_documents` y `ask_documents` (MCP), con las capacidades de sus rutas; la sugerencia de respuesta del Service Desk vuelve a traer documentos (`doc_matches`) desde el índice.
- **Capacidad nueva** `conocimiento.preguntar` (personal interno). 7 rutas nuevas en `/api/v1/conocimiento` (3 de escritura con guarda). Tareas nuevas `conocimiento-reintentar` (cada 15 min; indexa también los documentos que ya existían) y `conocimiento-salud` (diaria). Grupo de ajustes nuevo `conocimiento` (22 ajustes). Módulo de IA nuevo `conocimiento` (proveedor por función y Gobierno de IA).
- **GRC**: auditoría encadenada de cada búsqueda y pregunta con sus citas (sin el texto), retención y bloqueo legal de fragmentos retirados y preguntas, RGPD (copia y supresión incluyen las preguntas). Ningún proceso BPM cambia.
- **Migración `224_indice_de_conocimiento`** (tras `223_retira_gestor_externo`): tablas `conocimiento_fragmentos`, `conocimiento_indexados` y `conocimiento_preguntas` (empresa obligatoria, RLS); en PostgreSQL, tsvector generado con índice GIN y, si está la extensión, columna `embedding_vec`. Sin probar: la prueba general sigue pendiente (`tests/test_indice_de_conocimiento_f2.py`).

## Cierre del motor analítico (30-11-2026, F6): procesos BPM, cumplimiento, despliegue y vigilantes

- **Todas las fases del motor están escritas** (F0 a F6; manual en [docs/MOTOR_ANALITICO.md](docs/MOTOR_ANALITICO.md), §16). Sin probar: la prueba general es obligatoria antes de subir.
- **BPM**: procesos nuevos «Certificación de métricas» (`metric_certification`: propuesta, ensayo, revisión de negocio, certificación por un administrador distinto del autor, publicada, revisión periódica, retirada) y «Revisión de preguntas analíticas» (`analytics_question_review`); «Revisión Data Governance» incluye la sensibilidad de columnas. 64 procesos sembrados, 48 lineales, textos es/en/zh.
- **Informe de cumplimiento**: tres controles nuevos `analytics_*` (recibos firmados, certificación con separación de funciones, auditoría de preguntas con columnas sensibles y tope de gasto de IA). En Certificaciones, el control «Enmascaramiento de datos» se mide con ellos (medida `analitica_gobernada`).
- **Despliegue**: [docs/DESPLIEGUE.md](docs/DESPLIEGUE.md) §E (rol de solo lectura `contecflow_analitica`, clave de firma de recibos y su rotación, almacén DuckDB por empresa). `setup.sh`, `setup.bat` y `setup docker` generan `ANALITICA_CLAVE_FIRMA` en `.env` si falta (`scripts/clave_de_recibos.py`; guarda el `.env` en tus copias) y el compose monta el volumen `contecflow_analitica_data` en la API y el worker (antes el almacén caía en una carpeta temporal del contenedor).
- **Vigilantes**: `tests/test_motor_analitico_f6.py` (las piezas de BI retiradas no vuelven; toda métrica con textos es/en/zh) y `comprobarChatUnico` vigila también la respuesta del motor y las piezas retiradas.
- **README**: la cabeza de Alembic es `224_indice_de_conocimiento` (176 revisiones; el README decía la 205).

## Migración 223 (30-11-2026): se retira el conector con el gestor documental externo (F0 del gestor documental)

- **Fuera el conector, entero**: su servicio (`app/services/conectores/`), las 15 rutas `/api/v1/conectores/*`, los 8 ajustes de Config. dinámica y de `Settings` (`CONECTOR_*` y los del producto externo), la credencial de Ajustes → Integraciones y su prueba de conexión, la sonda de capacidades, la entrada ABAC, 7 códigos de error (`conector_*` propios y `ficha_sin_documentos_*`), la tarea diaria `purgar-registro-de-conectores`, el tipo de retención `connector_calls`, el panel «Conectores de la casa» de Ajustes, el panel de documentos de las fichas (ticket, proyecto, contrato, artículo, lección, gasto, presupuesto), el grupo de documentos de la búsqueda y los textos es/en/zh. Las sugerencias de respuesta del Service Desk ya no traen documentos externos (los vuelve a dar el índice común, F2). La pestaña Documentos de un proyecto usa el panel de documentos propio.
- **Migración `223_retira_gestor_externo`** (tras `222_gestor_documental`): borra las credenciales guardadas, los 8 ajustes guardados, la política de retención y los bloqueos legales del tipo `connector_calls` y la tabla `conector_llamadas`; idempotente y sin deshacer. **No toca la auditoría encadenada** (`audit_logs`): sus entradas pasadas que nombran al conector se conservan para no romper la cadena de huellas. `enlaces_documentales` y `carpetas_documentales` se quedan, sin servicio y sin filas reales, hasta que la F1 las sustituya.
- Nunca se dio de alta una aplicación real: no se pierde ningún dato. Documentos de contecflow pasa a ser el gestor (opción B, `docs/propuestas/GESTOR_DOCUMENTAL.md`). Sin probar: la prueba general sigue pendiente.

## Migración 222 (30-11-2026): gestor documental F1 (carpetas con permisos heredados, tipos, papelera, estados de versión, clasificación)

- **Documentos pasa a ser un gestor documental** (backend; la pantalla nueva llega en F3): árbol de carpetas por empresa (raíz, «Proyectos» y «Clientes» con una carpeta por ficha), permisos por carpeta que se heredan con excepciones (denegar, cortar la herencia) y el equipo como sujeto nuevo, tipos documentales por empresa con metadatos propios (nombres y campos en es/en/zh) que sustituyen a la categoría fija, versiones con estado (borrador, en aprobación, vigente, obsoleta) aprobadas con los flujos de siempre y **sin que las apruebe quien las subió o envió**, revisión periódica por tipo, papelera con restauración y purga a los `DOCUMENTOS_PAPELERA_DIAS` (30), retención por tipo y carpeta con disposición (papelera, decisión de la dirección o conservar), enlaces con fichas (D13) y huella SHA-256 por versión. Manual técnico: [docs/DOCUMENTOS.md](docs/DOCUMENTOS.md); uso: README §18.5.
- **Clasificación de la información** (D6): público, interno (por defecto, `DOCUMENTOS_CLASIFICACION_POR_DEFECTO`), confidencial y restringido; vale la más alta del documento, su carpeta y su tipo. **Puede notarse**: el resumen con IA de un documento por encima de `CONOCIMIENTO_MAX_CLASIF_EXTERNA` («interno») responde 409 `documento_clasificacion_impide_ia`; un documento restringido ya no lo ve la dirección ni el proyecto sin concesión expresa.
- **Puede notarse en la lista**: la lista de documentos aplica la misma regla que la ficha (antes un no-administrador solo veía en la lista lo suyo y lo concedido a su persona, aunque pudiera abrir los de su proyecto o los concedidos a su rol o departamento). Lo que está en la papelera no sale en la lista ni en la ficha (404).
- **Bloqueo legal**: cubre la papelera y se puede poner por carpeta (toda su rama) o por tipo documental; la purga y la disposición lo respetan y el borrado venga de donde venga también.
- **Capacidades nuevas**: `documentos.ver` (personal interno), `documentos.gestionar` (dirección y PM), `documentos.administrar` (dirección). 33 rutas nuevas en `/api/v1/documents` (24 de escritura). Tareas nuevas `documentos_disposicion`, `documentos_purgar_papelera`, `documentos_revision_periodica` (diarias, por empresa). Enganches para el índice de conocimiento (F2): eventos tras confirmar y `estado_indice`.
- **GRC**: auditoría encadenada de cada acción, RGPD (la copia incluye documentos creados, versiones, permisos y accesos; la supresión quita los permisos personales), BPM: «Aprobación de documento» revisado y dos procesos nuevos, «Revisión periódica de documento» y «Disposición al fin de la retención» (es/en/zh).
- **Migración `222_gestor_documental`** (tras `221_informes_y_programas_unicos`; detrás va la 223 de F0): tablas `documentos_tipos`, `documentos_carpetas`, `documentos_permisos`, `documentos_enlaces` (empresa obligatoria, RLS, únicos por empresa) y columnas nuevas en `documents`, `document_versions` y `document_permissions`. Pone los documentos existentes en el árbol (proyecto, cliente o raíz), siembra los 8 tipos de la categoría, da estado a las versiones (la última vigente, las anteriores obsoletas), copia las 5 fichas enlazadas a `documentos_enlaces` y **no crea permisos nuevos**: nadie ve más que antes. Idempotente; deshacer quita lo nuevo.

## Migración 221 (24-11-2026, hecha el 30-11-2026): un solo constructor de informes y una sola tabla de programas (cierre de F5 del motor analítico)

- **Un solo constructor de informes** (`/informes`; `/report-builder` lleva ahí una versión): un informe es una lista de métricas del catálogo del motor, con las mismas cifras que BI, Nexus, alertas y paneles, auditado y con recibo por métrica. Sustituye al constructor de entidades, a los presets de BI («v2» y «avanzado», que no devolvían datos) y al catálogo de informes de facturación. 24 informes de sistema con los ids de siempre. **Cambio de función**: desaparece el listado de filas de entidades con columnas sueltas (para eso, Exportación de datos o el SQL del motor). Rutas nuevas `/api/v1/analitica/informes*` (7); retiradas `/reports/*`, `/bi/reports/v2/*`, `/bi/intelligence/reports/*` y `/billing-reports/report-catalog/*` (31).
- **Una sola tabla de programas**: las entregas programadas de BI se guardan en `scheduled_reports` como los informes programados (antes, JSON en ajustes) y salen del mismo envío cada hora. `/api/v1/bi/delivery/schedules*` no cambia de forma; `report_preset_id` admite los ids de siempre.
- **Procesos sin persona sobre el motor**: alertas, envíos programados y narrativa usan una identidad de sistema de la empresa (solo métricas certificadas, nunca datos salariales ni personales, auditada como «Sistema · proceso»). Las **alertas inteligentes** pueden vigilar métricas declarativas certificadas. La **narrativa ejecutiva** sale del catálogo (ya no habla de margen medio ni de riesgos altos).
- **Paneles**: una sola colaboración (`/bi/collaboration/*`, con «me gusta»; retirado `/bi/collab/*`), Excel/PowerPoint de paneles por el exportador único (`/bi/export/*` pide ahora `bi.gestionar` y `exportar.usar`), un solo versionado de datos (`/bi/versioning/*`, con `bi.administrar`; retirado `/bi/platform/versioning/*`). Teselas de Proyectos, Mi trabajo y Service desk con la cifra del catálogo y su origen.
- **NexusAssist**: conmutador «Preguntar a los datos».
- **Migración `221_informes_y_programas_unicos`** (tras `220_acceso_de_superadmin`): columnas nuevas en `report_definitions` y `scheduled_reports`; copia idempotente de entregas, presets, plantillas y diseños, plantillas por persona y definiciones de facturación a informes y programas (las que no tienen equivalente exacto quedan marcadas «Revisar»); borra las claves de ajustes copiadas y las reglas sin uso de la entrega condicional. Deshacer quita las columnas. Manual: [docs/MOTOR_ANALITICO.md §15](docs/MOTOR_ANALITICO.md).

## Migración 220 (24-11-2026, hecha el 30-11-2026): el superadmin elige empresa y sus lecturas quedan registradas

- **El superadmin ya no ve todas las empresas a la vez**: para ver o cambiar datos de una empresa la elige en la cabecera, con **motivo obligatorio y duración** (por defecto 60 min, tope 480; `SUPERADMIN_ACCESS_DEFAULT_MINUTES`, `SUPERADMIN_ACCESS_MAX_MINUTES`). Su sesión queda filtrada a esa empresa como la de cualquier usuario suyo, con su propia identidad, y arriba se ve «Estás viendo la empresa X hasta las HH:MM» con «Cambiar» y «Salir». Cambiar o salir vacía lo de la empresa anterior y vuelve al inicio. **Puede notarse**: sin empresa elegida, las pantallas de datos responden 409 `empresa_requerida` y se abre la elección; sin filtro quedan solo las rutas de plataforma (`/auth`, `/plataforma`, `/organizations`, `/ws/notifications/stats`). Una clave de API de un superadmin trabaja en la empresa en la que se creó. «Entrar como» un usuario no cambia.
- **Elegir, cambiar, salir y caducar quedan en la auditoría de la empresa y en la de la plataforma** (`SUPERADMIN_EMPRESA_ELEGIDA`, `_SALIDA`, `_CADUCADA`), con el motivo. `SUPERADMIN_ACTION` lleva la empresa elegida.
- **Registro agregado de lecturas del superadmin**: una entrada `SUPERADMIN_READ` por superadmin, empresa, grupo de ruta y franja (por defecto 1 h), con el recuento, en la auditoría de la empresa leída (la ve su administración). Fuera las rutas de plataforma y de sondeo. Franja, grupo y exclusiones en Configuración › Sistema › Config. dinámica › `tenants` (`SUPERADMIN_READS_*`, solo el superadmin). Tarea nueva `volcar_lecturas_de_superadmin` (cada 15 min, por empresa).
- **Informe de cumplimiento**: control nuevo «Acceso privilegiado de la plataforma» (`platform_privileged_access`). **BPM**: proceso nuevo «Acceso del superadmin a los datos de una empresa» (`superadmin_company_access`, es/en/zh).
- **Migración `220_acceso_de_superadmin`** (tras `219_catalogo_unico_bi`): tablas `accesos_de_superadmin` y `lecturas_de_superadmin`, con empresa obligatoria y RLS. Sin datos que migrar. Detalle: [docs/seguridad/multitenant.md](docs/seguridad/multitenant.md) §7.

## Migración 219 (24-11-2026, hecha el 29-11-2026): motor analítico F5, una sola pieza por función en BI

- **Catálogo único de métricas por empresa**: las 110 métricas del explorador de Informes y las 133 de las alertas inteligentes entran en el catálogo del motor (`/metricas`) con sus textos en castellano, inglés y chino, junto a las declarativas. Se certifican y se retiran igual; una métrica retirada desaparece también de Informes y de las alertas. Misma cifra en BI, alertas, motor y Nexus. Las 4 métricas registradas dos veces quedan en una (sin cambio de cifra).
- **Datos salariales y personales por permiso**: coste por persona, perfiles de coste y series de coste exigen `costes.ver`; ausencias por persona, evaluaciones y sobrecarga, `analitica.datos_personales` (en el motor, Informes, `GET /analytics/query/{id}` —responde 403 `metrica_no_disponible`— y la lista de métricas de alerta). **Cambio de comportamiento**: quien antes veía esas métricas en Informes sin el permiso deja de verlas.
- **Alertas sobre el catálogo**: las reglas aceptan la clave del catálogo (`serie_<clave>`) o la de siempre; las reglas sobre una métrica retirada no se evalúan.
- **Un solo exportador** (CSV con BOM, XLSX, PDF con marca, fórmulas neutralizadas) para Exportación de datos, Constructor de informes, recursos y entregas de BI; nueva `POST /api/v1/analitica/metricas/{clave}/exportar?formato=csv|xlsx|pdf` (`exportar.usar`, auditada, con recibo).
- **Un solo motor de envíos programados**: `run-scheduled-reports` (cada hora) envía también las entregas de BI; retirado el beat `bi-scheduled-delivery`. **Retirada la «entrega condicional»** (`/bi/delivery/rules*`, 5 rutas; nunca enviaba nada): «enviar solo si cambia» es una opción de las entregas.
- **Sensibilidad de campo de Gobierno del dato** = la de la capa semántica (`/metricas/catalogo`).
- **Retirado el Explorador de datos** (`/data-explorer`, `/bi/explore` y `/bi/analytics` llevan a `/preguntar` durante una versión) y el widget de Ask-the-Data del panel ejecutivo.
- **Migración `219_catalogo_unico_bi`** (tras `218_retira_ask_data`): columna `analitica_metricas.capacidad_requerida` (rellenada en las métricas de semilla) y traslado de la sensibilidad de campo guardada en `bi.governance.field_sensitivity` a la capa semántica cuando el campo es una columna suya. Idempotente; deshacer quita la columna. Manual: [docs/MOTOR_ANALITICO.md §14](docs/MOTOR_ANALITICO.md).

## Migración 218 (24-11-2026, hecha el 29-11-2026): motor analítico F4, Nexus y MCP sobre el motor y retirada de Ask-the-Data

- **Nexus responde las cifras con el motor analítico**: herramientas nuevas `consultar_metrica` (sin clave, el catálogo), `preguntar_datos` (pregunta en lenguaje natural, con aclaración) y `explicar_cambio`, de solo lectura, con la capacidad de su ruta (`analitica.metricas` / `analitica.preguntar`). Cada consulta queda auditada con canal `nexus`, con recibo firmado, y la respuesta cita métrica, versión, motor y recibo. NexusAssist responde con el motor si el chat se manda con `context_type: "analitica"` (la conversación del motor viaja en `context_id`; la respuesta trae `analitica` con filas, gráfico, confianza y recibo).
- **La misma cifra en Nexus y en BI**: `get_dashboard_summary` (proyectos activos, tickets sin cerrar, horas de la semana, pipeline ponderado), `get_budget_status` (horas), `get_profitability` (margen, ahora del periodo de BI: los últimos 12 meses) y `get_pipeline` (ponderado de todas las oportunidades de las etapas pedidas, no solo de las listadas) leen las métricas del catálogo. Si el catálogo no la sirve (métrica retirada, sin certificar para quien no edita el catálogo…), responden con su cálculo de siempre y lo dicen en `origen`.
- **MCP**: `list_metrics`, `query_metric`, `ask_data` y `explain_metric_change` (canal `mcp`, misma capacidad que su ruta). Las tres de Nexus no se ofrecen por MCP.
- **Retirado Ask-the-Data**: el servicio, la memoria, el banco de preguntas, la verificación y los valores reales; las rutas `/analytics/ask/conversations*` y `/analytics/ask/examples*`; los ajustes `ASK_DATA_*` (y sus valores guardados); la función de IA `ask_the_data` (su ruta «Por función» pasa a `analitica`). **`POST /analytics/ask` queda como alias durante una versión** (responde el motor con la forma de antes y las cabeceras `Deprecation` y `Link` hacia `POST /api/v1/analitica/preguntar`); `GET /analytics/query/{clave}` atiende además las métricas del motor (alias de `POST /analitica/metricas/{clave}/consultar`).
- **Retirado el almacén OLAP compartido entre empresas y su carga nocturna** (`olap-nightly-etl`, `/analytics/olap/status` y `/olap/refresh`): los KPI de `/analytics/olap/*`, el PDF ejecutivo y la narrativa van siempre a PostgreSQL, sin el desfase de hasta 24 h. Queda el almacén DuckDB **por empresa** del motor (D1). El fichero `olap.duckdb` antiguo se puede borrar a mano; `DUCKDB_PATH` solo sirve ya de carpeta base del almacén si `ANALITICA_ALMACEN_DIR` está vacío. La supresión RGPD pide la recarga completa del almacén de cada empresa de la persona.
- **Retirados los dos constructores visuales de consultas** (`/bi/query-builder/*` y `/bi/intelligence/query-builder/*`, con sus consultas y plantillas guardadas): los sustituye la consulta gobernada de métricas.
- **Previsión y anomalías en un solo cálculo** (`app/services/analitica/explicar/proyeccion.py` y `anomalias.py`), que usan `/bi/forecasting`, `/bi/anomaly` y la inteligencia de BI; nuevas `POST /analitica/metricas/{clave}/proyectar` y `/anomalias` (auditadas, con recibo).
- **Migración `218_retira_ask_data`** (tras `217_cierres_multitenant`): vuelve a copiar lo que faltase de `ask_data_*` al motor y **para sin borrar nada** si alguna fila con empresa no tiene gemela; pasa bloqueos legales y políticas de retención de `ask_data_conversations` a `analitica_conversaciones`; borra los ajustes y consultas guardadas retirados y las tablas `ask_data_examples`, `ask_data_conversations` y `ask_data_turns`. Deshacer recrea las tablas vacías. Manual: [docs/MOTOR_ANALITICO.md §13](docs/MOTOR_ANALITICO.md).

## Migración 217 (24-11-2026, hecha el 29-11-2026): cierres del aislamiento entre empresas

- **Identificadores que enrutan datos hacia una empresa, únicos y con prueba de propiedad**: la dirección de soporte, el workspace de Slack, el tenant de Teams, los números de Twilio y WhatsApp y el dominio propio del portal ya no se pueden guardar si otra empresa declara el mismo valor (409 `identificador_ya_reclamado`). Cada uno se puede verificar (código por correo, código escrito al bot, consulta a la cuenta propia del proveedor o registro TXT) y, si dos empresas declaran el mismo, se entrega a la única que lo ha verificado (si ninguna, a ninguna, también el portal por dominio, que antes caía en cualquiera). Configuración › Integraciones › Credenciales enseña cada identificador, su verificación y el aviso de conflicto. Puede notarse: guardar un identificador que ya usa otra empresa da error y pide verificarlo.
- **El bot de Teams ya no reconoce a nadie por su nombre**: solo por el vínculo de su identidad de Entra ID, que cada persona crea con un código de su perfil (Perfil › Seguridad › Bot de Teams) y escribiendo al bot «vincular <código>». Puede notarse: **quien ya usaba el bot de Teams tiene que vincularse una vez**; hasta entonces el bot le explica cómo. Proceso BPM nuevo `bot_identity_link`.
- **Las conexiones en tiempo real se cortan al perder el acceso**: notificaciones, chats del portal, edición de documentos y del cuaderno y flujos de BI comprueban cada 30 s que la persona sigue activa y en la empresa; si no, se cierran (antes seguían recibiendo datos hasta colgar).
- **Enlaces públicos de estado de proyecto revocables uno a uno** (`GET /portal/share-links`, `DELETE /portal/share-links/{id}`, auditados). Puede notarse: los enlaces emitidos antes de esta versión dejan de abrir (duraban 72 h).
- **Revocar un token de BI embebido corta siempre** (antes, con más de 200 tokens vigentes, podía no hacer nada); `GET /bi/embed/tokens` los lista y la limpieza diaria `purgar_caducados_de_seguridad` borra lo caducado hace más de 30 días.
- **Filas antiguas de ajustes escritas como globales**: `scripts/asignar_filas_globales.py` las asigna a su empresa cuando se puede deducir y deja informe de todas (sin `--aplicar`, solo informa). Ejecútalo tras actualizar.
- **Migración `217_cierres_multitenant`** (tras `216_retira_conector_ext`): 5 tablas nuevas (`vinculos_de_bot`, `codigos_de_verificacion`, `identificadores_verificados`, `enlaces_de_estado_de_proyecto`, `bi_embed_tokens`) con empresa obligatoria y RLS; copia los tokens de BI embebido aún vigentes. Deshacer: borra las tablas. [docs/seguridad/multitenant.md §5-§6](docs/seguridad/multitenant.md)

## Sin migración (29-11-2026): motor analítico F3, pantallas

- **Preguntar a los datos** (`/preguntar`, `analitica.preguntar`): conversación con el motor analítico con el mismo chat que el resto (tus preguntas a la derecha, el motor a la izquierda, historial de conversaciones a la izquierda), respuesta en directo con sus fases, aclaración antes de dar un número si la pregunta es ambigua, texto, gráfico, tabla, de dónde sale el dato (PostgreSQL en directo o almacén, motivo y frescura), confianza («este número es frágil»), «Cómo se ha calculado» (el SQL solo con `analitica.catalogo` o `analitica.auditar`), recibo verificable (verificar firma y descargar) y valorar. `/ask-company` lleva aquí.
- **Métricas** (`/metricas`, `analitica.metricas`): catálogo con estado y versión, ficha, consulta gobernada con dimensiones, filtros y el selector de periodo común; crear y editar en borrador y ensayar (`analitica.catalogo`), certificar y retirar (`analitica.certificar`; nunca quien la creó). Pestaña Auditoría con todas las preguntas y consultas de la empresa (`analitica.auditar`).
- **Capa semántica** (`/metricas/catalogo`, `analitica.catalogo`): entidades y columnas con su sensibilidad (desclasificar exige `analitica.certificar`), relaciones, glosario y frescura del almacén por entidad con carga incremental o completa.
- Menú Analítica y BI con las tres entradas; textos en castellano, inglés y chino. «Data Explorer» sigue hasta que se retire en la F4 (entonces `/data-explorer` llevará a `/preguntar`). Manual: README §33.10 y `docs/MOTOR_ANALITICO.md` §12.

## Migración 215 (29-11-2026): motor analítico F2, preguntar a los datos en lenguaje natural (backend)

- **Nuevo flujo de la pregunta** en `/api/v1/analitica`: `POST /preguntar` y `/preguntar/stream` (SSE), conversaciones propias con memoria, historial, valorar, ejemplos validados y `POST /metricas/{clave}/explicar` («¿por qué ha cambiado?»). Elige una métrica certificada si la hay o escribe SQL (si la empresa lo permite, D3), siempre por la política de solo lectura; aclara antes si la pregunta es ambigua; verifica, puntúa la confianza, propone gráfico y responde en es/en/zh con recibo firmado. Sin pantallas todavía (F3). Manual: `docs/MOTOR_ANALITICO.md` §11.
- **IA de la empresa**: módulo nuevo `analitica` en Gobierno de IA (proveedor por función, interruptor, tope por persona); gasto y tokens por pregunta.
- **Ajustes nuevos (grupo `analitica`)**: `ANALITICA_GASTO_DIARIO_USD`, `ANALITICA_REINTENTOS`, `ANALITICA_UMBRAL_CLARIDAD`, `ANALITICA_MEMORIA_TURNOS`, `ANALITICA_FILAS_A_LA_IA` (0 = no se envía ningún dato al modelo) y `ANALITICA_TOKENS_MAX`; `ANALITICA_PREGUNTAS_POR_MINUTO` ya se aplica.
- Columna `respuesta` en `analitica_preguntas` (dentro de la migración 215, aún sin aplicar en ninguna instalación).

## Migración 216 (24-11-2026): retirado el conector externo de analítica (F0 del motor analítico)

- **Se retira el conector con el producto externo de analítica**: fuera su cliente y servicio, las 11 rutas `/conectores/<producto>/*`, los 4 ajustes (`*_ANALYST_ROLES`, `*_ASK_TIMEOUT_SECONDS`, `*_HANDOFF_ENABLED`, `*_EMBED_ORIGINS`), su credencial y prueba de conexión, la entrada de la CSP (backend, `vite.config.js`), las métricas incrustadas del panel BI, el botón «Pasar a…» de Pregunta a los datos y la pantalla «Preguntar a la empresa». `/ask-company` desaparece del menú y redirige a `/preguntar` (desde la F3 del motor, 29-11-2026; antes, a `/data-explorer`). El conector con el gestor documental externo siguió igual hasta su retirada (migración 223). Puede notarse: quien tuviera configurado el conector deja de verlo (sus ajustes del `.env` se ignoran).
- **Migración `216_retira_conector_ext`** (tras `215_motor_analitico`): borra las credenciales guardadas, el registro de llamadas (`conector_llamadas`) y los ajustes de ejecución guardados del conector retirado. **No toca el registro de auditoría encadenado**. Sin deshacer (los secretos no se reconstruyen).
- Test estructural `tests/test_sin_producto_de_origen.py`: falla si el nombre del producto vuelve a `app/`, `frontend/src` o `docs/`. Auditorías históricas: la mención pasa a «conector externo de analítica (retirado)». [docs/propuestas/MOTOR_ANALITICO.md §4](docs/propuestas/MOTOR_ANALITICO.md)

## Sin migración: certificar contecflow (24-11-2026, terminado el 29-11-2026)

- **Botones e iconos con una sola regla (24-11-2026)**: el tamaño de los botones lo pone el sitio donde están (32 px en filas de tabla y cabeceras de sección, igual que los botones de solo icono; 38 px en cabeceras de página, formularios, filtros, pies de diálogo y estados vacíos; 44 px solo en acceso y páginas públicas) y el icono va según el botón (14, 16 o 18 px). Desaparece el botón extrapequeño de 26 px (359 usos pasan a 32 px) y los iconos quedan en siete tamaños (antes 16, de 9 a 48 px). Los botones y enlaces propios que imitaban a los del sistema (ficha del proyecto, «Exportar Excel», «Ver todas las alertas», administración del chat, Configuración, proyectos, portal…) pasan a ser los estándar. Puede notarse: botones de filas algo más altos, iconos de botón normal de 14 a 16 px y algo más de relleno lateral en los botones.
- **Una sola tarjeta (24-11-2026)**: todas las tarjetas de la aplicación y del portal tienen el mismo fondo, borde y radio, y el relleno va por tamaño (normal 20 px, compacto 12 × 16 px, plano) en vez de los 77 rellenos distintos de antes; dentro, los bloques se separan siempre igual. Se arreglan también los contenedores que declaraban separación sin ser fila ni rejilla (botones pegados, como pasó con «Previsualizar» y «Enviar»).
- **Diálogos con tres anchos y un pie único (24-11-2026)**: los modales, los diálogos del portal y los paneles laterales dejan de tener 17 anchos distintos: `sm` 480, `md` 620 y `lg` 760 (y `xl` solo en vistas grandes); los botones van siempre abajo a la derecha, con «Cancelar» a la izquierda del principal (la acción de borrar, a la izquierda de todo).
- **Mismos radios, separaciones y colores en todas partes (24-11-2026)**: esquinas, huecos y rellenos salen de una sola escala (antes, decenas de valores sueltos: 8, 10, 14, 7, 5, 3 px…), los textos sobre botones y marcas de color siguen al tema y al acento del perfil en vez de ir en blanco fijo, y los campos usan los altos estándar. Puede notarse algo más de aire en filas y tarjetas (10 px pasan a 12, 14 a 16) y esquinas algo más redondeadas (8 px pasan a 10).
- **Etiquetas, cargas, vacíos y avisos iguales en todas partes (29-11-2026)**: las etiquetas de estado (ausencias, políticas, planificador, facturas, licencias…) son la misma pastilla con los mismos colores, y los filtros y etiquetas con aspa (informes, cambios, escalado, chat, grupos del service desk) son el chip estándar; «Cargando…» es siempre la misma rueda centrada (antes, unas 110 formas, de textos sueltos a cajas de hasta 60 px de relleno); las listas vacías muestran el aviso estándar con icono y texto en vez de una frase suelta (unas 150), y los avisos y errores dentro de una pantalla son la misma caja con icono y el color del tipo (aviso, error, información, correcto). Puede notarse: más aire en las cargas y en los vacíos dentro de tarjetas y textos de etiqueta en mayúsculas en los estados.

- **Aislamiento entre empresas, revisión de punta a punta (29-11-2026)**: una empresa ya no puede crear valores globales de catálogos y ajustes (lo que creaba sin empresa quedaba común a todas), ni cambiarlos o borrarlos (403 `valor_sistema_no_editable`, también en cambios masivos), ni guardar filas con la empresa de otra o moverlas de empresa. Arreglados además: un nombre de fichero manipulado podía escribir fuera de la carpeta de documentos y dos subidas de empresas distintas podían pisarse; el bot de Teams/Slack sin vínculo identificaba por nombre en todas las empresas (con varias, ya no identifica a nadie: vincula `TEAMS_TENANT_ID`/`SLACK_TEAM_ID`); una dirección de correo entrante declarada por dos empresas ya no es de ninguna; el buzón del Service Desk no hereda el global; las estadísticas de conexiones WebSocket son solo del superadmin; el portal ya no enseña notas internas en los hilos antiguos ni deja aprobar sin permiso; salir del portal vacía la caché (antes el siguiente cliente del mismo navegador veía lo del anterior) y el service worker ya no guarda respuestas de BI. Puede notarse: un administrador de empresa que intente editar un valor de fábrica recibe el aviso de crear uno propio. [docs/seguridad/multitenant.md](docs/seguridad/multitenant.md)
- **Proceso de versión** (manual, sin hooks ni CI): `setup.bat release` / `./setup.sh release` / `make release`. Quien revisa (no puede ser autor, coautor ni quien confirmó ningún commit de la versión: se comprueba con `git log`) registra `versiones/revisiones/<v>.json` con `release revisar`; `release <v>` exige esa revisión aprobada y sin cambios posteriores, genera los SBOM CycloneDX JSON de backend y frontend, pasa pip-audit y npm audit (bloquean salvo `--aceptar-riesgo "motivo"`) y ruff S informativo, empaqueta el código, escribe el manifiesto con SHA-256 y crea la etiqueta (`git tag -s` si hay clave; si no, avisa). `release verificar` comprueba firma y huellas. Herramientas en `requirements-release.txt`. [docs/seguridad/ciclo_de_desarrollo_seguro.md](docs/seguridad/ciclo_de_desarrollo_seguro.md) · [docs/DESPLIEGUE.md §D](docs/DESPLIEGUE.md)
- **Programa «contecflow como proveedor»** en Certificaciones › Programas (botón, o `POST /api/v1/certificaciones/programas/contecflow`, idempotente): ISO 27001, TISAX AL2/AL3, NIS2, IEC 62443-4-1 y el marco **SOC 1 tipo II** con objetivos de control propios; declaración de aplicabilidad inicial justificada, evidencia automática de la cobertura del producto (enlace al código o documento con su SHA-256) y una tarea por carencia pendiente. [docs/CERTIFICACIONES.md §14](docs/CERTIFICACIONES.md)
- **Exportación del registro de auditoría a un SIEM**: `GET /api/v1/enterprise/audit-log/siem?formato=ecs|cef`, incremental por `seq` (`X-Ultimo-Seq`), sin valores antiguos/nuevos (RGPD), auditada.
- **Registro de las acciones del superadmin**: cada petición que modifica queda en la auditoría (`SUPERADMIN_ACTION`), aunque falle.
- **Aviso de seguridad a clientes**: `SECURITY.md`, registro `docs/seguridad/avisos_de_seguridad.md` y `POST /api/v1/certificaciones/contecflow/avisos-seguridad` (superadmin) a los administradores de todas las empresas.
- Arreglo: las medidas automáticas de recertificación, proveedores, CMDB, vulnerabilidades, CAB e incidentes no se calculaban (sangrado en `programas._medida`).
- BPM: proceso `product_release` (versión del producto: revisión independiente → SBOM → firma → despliegue).

## Migración 214 (24-11-2026)

- **Grabación de llamadas con clientes, con aviso y consentimiento** (214): activable por empresa (apagada por defecto) en Configuración › Portal › Chat del portal, con transcripción, días de retención y texto del aviso. Solo el operador propone; el cliente consiente en su pantalla (o no), todos ven «Grabando» y puede retirarlo (la grabación se para). Cada consentimiento queda como evidencia (tabla `portal_call_recording_consents`: quién, cuándo, llamada, texto y su huella, idioma, IP). Reutiliza la grabación y la transcripción del chat interno y el asistente de reuniones. Auditoría, retención y bloqueo legal, RGPD. Los 409 `portal_llamada_no_se_graba` pasan a `portal_grabacion_desactivada` y `portal_grabacion_sin_consentimiento`. [docs/portal/CHAT_DEL_PORTAL.md §12](docs/portal/CHAT_DEL_PORTAL.md)
- **Conversaciones de ejemplo en la demo**: chat interno y los tres chats del portal con imagen, reacciones, cita, edición, conversación formal con supervisión y chat en vivo con traspaso y ticket (`app/db/seed_parts/chats_demo.py`, idempotente; lo carga `setup demo`). [docs/portal/CHAT_DEL_PORTAL.md §13](docs/portal/CHAT_DEL_PORTAL.md)

## Migraciones 204–212 (24-11-2026)

- **Empresa obligatoria** (208): `organization_id` NOT NULL en 463 tablas (21 exceptuadas y justificadas). Lo que no trae empresa la hereda de su proyecto, ticket o usuario; si no se puede, error con código. Correo del portal único **por empresa**: si una persona tiene cuenta en varias, elige empresa al entrar. [docs/seguridad/empresa_obligatoria.md](docs/seguridad/empresa_obligatoria.md)
- **Chats del portal al nivel del chat interno** (209–211): conversaciones formales, pestaña «Chat» y chat en vivo de Soporte con adjuntos validados, emojis, reacciones, citas, edición y borrado con rastro, «escribiendo…» y «leído». Llamadas y vídeo **solo iniciadas por el operador**, sin grabación con clientes. Un solo chat: las mismas piezas en el interno y en el portal. [docs/portal/CHAT_DEL_PORTAL.md](docs/portal/CHAT_DEL_PORTAL.md)
- **Certificaciones y cumplimiento continuo** (212 y 213): TISAX, NIS2, ISO 27001, SOX, J-SOX e IEC 62443 con biblioteca única de controles, plantillas de proyecto completas, evidencias, auditorías, auditores y certificados. [docs/DECISIONES.md](docs/DECISIONES.md) · [docs/CERTIFICACIONES_CONTENIDO.md](docs/CERTIFICACIONES_CONTENIDO.md) · [docs/CERTIFICACIONES.md](docs/CERTIFICACIONES.md)
  - 21 tablas `cert_*` (organization_id obligatorio, únicos por empresa); la 213 añade `cert_correspondencias.id_semilla` (corregir ids al importar el texto con licencia sin perder enlaces).
  - Biblioteca sembrada por empresa desde `app/data/certificaciones/` (validada, idempotente, puesta al día al arrancar); ISO 27001 y SOC 2 del GRC entran en ella y sus evidencias se enlazan sin copiarlas.
  - Programa desde plantilla: proyecto con tareas RACI (solo lo que aplica según el alcance; las sucesoras heredan dependencias), declaración de aplicabilidad, enlaces tarea↔control y documentos con aprobación.
  - Matriz control × norma × sede × estado, pruebas SOX, cumplimiento continuo (medidas automáticas con evidencia firmada), evidencias sobre Documentos con caducidad, auditorías, hallazgos y CAPA (tareas), auditores y empresas colaboradoras con acceso temporal de solo lectura (`/auditor/:token`, todo registrado), certificados con su ciclo y avisos, incidentes NIS2 con relojes de 24 h / 72 h / 1 mes, proveedores críticos y paquete del auditor firmado (Ed25519).
  - Capacidades `certificaciones.ver|gestionar|auditar|administrar`; SoD (implanta/evalúa, implanta/prueba, corrige/cierra, hace/verifica); auditoría, retención y bloqueo legal, RGPD de auditores externos; Configuración › Seguridad y GRC › Certificaciones; procesos BPM `cert_program`, `cert_audit_capa`, `nis2_incident`; trabajos `cert-vencimientos` y `cert-nis2-relojes`.
- **Salud del cliente** con un único cálculo y datos reales; NPS real (−100 a 100) en BI. README §27.4.
- **Diseño estándar**: campos con la etiqueta del kit (~1.200 migrados), `SelectorDeContexto` para el contexto de cada pantalla, desplegables de ancho común, un solo color para los campos sin rellenar (`--texto-campo-vacio`) y vigilantes que impiden volver atrás. [docs/GUIA_DE_DISENO.md](docs/GUIA_DE_DISENO.md)
- **Avisos de configuración y contadores iguales en toda la aplicación**: los enlaces a Configuración desde otras pantallas solo salen a quien puede configurar esa sección (al resto, «Pídeselo a tu administrador»), y la campana, la bandeja y el chat de la barra superior y del portal muestran los pendientes igual: el botón toma el color y el número va al lado. [docs/GUIA_DE_DISENO.md §8.10-§8.11](docs/GUIA_DE_DISENO.md)
- **Cabeceras de página iguales en toda la aplicación**: todas las pantallas del operador llevan la cabecera estándar (icono, título, subtítulo, acciones a la derecha y «Exportar Excel» si hay lista), también la ficha del proyecto y la administración del chat, con la misma separación hasta el contenido y hasta las pestañas. Una pantalla dentro de Configuración se presenta como sección (título de la sección, sin repetir la cabecera ni un segundo «Exportar Excel»), y dentro de una pestaña (Tiempo, ficha del proyecto) solo deja sus botones. El portal de clientes usa su cabecera propia, igual en todas las secciones. [docs/GUIA_DE_DISENO.md §7.1](docs/GUIA_DE_DISENO.md)
- **Todo traducido**: la biblioteca de Certificaciones (marcos, controles, plantillas y esqueletos de documentos) se ve en inglés y chino, y un programa generado desde plantilla sale en el idioma de quien lo genera; los niveles ya no salen como claves (`anexo_a`, `itgc`). El cliente manda el idioma de la interfaz en la cabecera `X-Idioma` (añadida a CORS). Vigilante `npm run check:i18n:traducido`. [docs/CERTIFICACIONES_CONTENIDO.md §9](docs/CERTIFICACIONES_CONTENIDO.md) · [docs/GUIA_DE_DISENO.md §10.1](docs/GUIA_DE_DISENO.md)
- Calidad: `setup test-postgres`, `setup cobertura` y `setup lint-css` (manuales, sin CI ni hooks).
- Roles de sistema sembrados al arrancar en todas las empresas; catálogo BPM sembrado puesto al día al arrancar.

## Migraciones 199–203 (23-11-2026)

- **«Del ticket al PR»** (203): un agente de código propone el arreglo de un ticket como pull request, en un contenedor aislado y con aprobación humana. Módulo opcional por empresa, apagado por defecto. [docs/integraciones/TICKET_A_PR.md](docs/integraciones/TICKET_A_PR.md)
- **Servidor MCP para agentes de código** (OpenCode, Claude Code): credenciales delegadas `mcp:read` / `mcp:write`, apagado por defecto. [docs/integraciones/MCP.md](docs/integraciones/MCP.md)
- **Mi cuaderno** (202): notas personales tipo OneNote, privadas por defecto, con compartición, plantillas, IA y voz. [docs/CUADERNO.md](docs/CUADERNO.md)
- **Políticas de cuenta por empresa** (199): contraseñas, bloqueo, MFA obligatorio, inactividad, restricciones por IP, revocación al desactivar y restablecimiento de contraseña del portal. [docs/seguridad/politicas_de_cuenta.md](docs/seguridad/politicas_de_cuenta.md)
- **Cadena de colaboración con HMAC y un solo cronómetro por persona** (201); esquema pendiente de la auditoría del 22-11-2026 (200).
- Seguridad de entrada y salida (SSRF, correo con IP fijada, subidas), rutas anónimas con contexto de empresa cerrado y registro de auditoría de solo añadir.
- Documentación: el README pasa a ser el manual completo en castellano; la lista de ajustes sale a [docs/REFERENCIA_DE_AJUSTES.md](docs/REFERENCIA_DE_AJUSTES.md); se retiran los informes históricos.

## Migraciones 189–198 (19 a 22-11-2026)

- **Clientes internos** (193): showback, chargeback, portal «Mi departamento» y servicios compartidos. [docs/CLIENTES_INTERNOS.md](docs/CLIENTES_INTERNOS.md)
- **Flujo de demanda configurable** (195). [docs/FLUJO_DE_DEMANDA.md](docs/FLUJO_DE_DEMANDA.md)
- **Proveedores y externalización** (189) y **portal del proveedor** con aprobación por importe y fuentes de medición (191). [docs/PROVEEDORES_Y_EXTERNALIZACION.md](docs/PROVEEDORES_Y_EXTERNALIZACION.md)
- **CMDB de software, composición y vulnerabilidades**, con índice de riesgo. [docs/CMDB_SOFTWARE_Y_VULNERABILIDADES.md](docs/CMDB_SOFTWARE_Y_VULNERABILIDADES.md)
- **Asistente de reuniones**: Teams, Zoom, Meet, bot invitado y grabación propia. [docs/ASISTENTE_DE_REUNIONES.md](docs/ASISTENTE_DE_REUNIONES.md)
- **Cambios estándar y portal** (198).
- **Observabilidad en Docker**: `setup docker` levanta la aplicación con Prometheus, Alertmanager y Grafana con paneles. [docs/OBSERVABILIDAD.md](docs/OBSERVABILIDAD.md)
- Matriz única de permisos por capacidades; umbrales de semáforo por métrica y empresa; todos los errores con código traducible; renovación de la sesión antes de caducar; configuración única en la pantalla Configuración.

## Migraciones 179–188 (16 a 18-11-2026)

- **Horas extra y trabajo fuera de horario** aprobados por flujos (184), activados por defecto con control «avisar».
- **Turnos en el planificador y ausencias por horas** con saldos, bolsa y reglas (180).
- **Canales en tiempo real**: hilos de Slack, adjuntos de WhatsApp, chat del portal por WebSocket.
- Ajustes por empresa leídos por empresa, roles reales e idioma de salida; marca de empresa.
- **Licencias y hardware (ALM)**: uso real por conectores, recuperación de licencias, cumplimiento y software no controlado.
- Portal de clientes en 8 idiomas; traducción en tiempo real del chat; periodo libre en informes.
- Kit de componentes común en todo el frontend (reglas de ESLint que lo imponen).

## Anteriores

- **Motor de políticas común** (165) para aprobaciones, gastos (166) y ausencias (167). [docs/APPROVAL_ENGINE.md](docs/APPROVAL_ENGINE.md)
- Multiempresa con aislamiento en la sesión y RLS de PostgreSQL; Service Desk ITSM completo; BPM; BI; IA con gobernanza.
