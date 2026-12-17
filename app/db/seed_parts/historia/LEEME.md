# Siembra «historia» — contrato común

`setup demo` = `python -m app.db.seed` (siembra base) + `sembrar_historia()` (este paquete): la demo con
10 años de uso. Solo fuera de producción (`exigir_entorno_no_productivo`); datos 100 % ficticios.

## Cómo se añade un dominio
Un módulo nuevo en este paquete (nombre sin `_` delante). **Nadie edita `__init__.py`.**

```python
ORDEN = 200                       # se ejecutan por ORDEN y luego por nombre
# SIEMPRE = True                  # opcional: se ejecuta en cada siembra (si es idempotente por sí mismo)

def sembrar(db, ctx) -> dict[str, int]:
    filas = [{"name": ctx.nombre_persona(), "created_at": ctx.instante()} for _ in range(500)]
    ids = ctx.insertar_masivo(db, MiModelo, filas)
    ctx.registrar("mis_cosas", ids)
    return {"mi_tabla": len(ids)}    # filas creadas por tabla
```

Rangos de ORDEN en uso: 10-60 dominios de personas, clientes, proyectos, finanzas y aprobaciones (`p10`…`p50`) ·
100-899 libres para más dominios (service desk, CMDB, documentos, wikis/KB, ML…) · 950-960 flujos tardíos y
cobertura (`p60`, `p61`) · **970 `p90_completar`** (huecos por proyecto, cliente y persona) · **999
`zz_relleno`** (relleno genérico hasta el mínimo de cada tabla; siempre el último).

## `ctx` (`_contexto.Contexto`)
- `rng`: `random.Random` con semilla fija (demo reproducible). Usar siempre `ctx.rng`, nunca `random`.
- `hoy`, `inicio` (= hoy − 10 años) · `fecha(desde, hasta)` · `instante(desde, hasta)` (datetime UTC)
  · `fechas_laborables(desde, hasta)` (L-V; los festivos los descuenta quien los use) · `importe(min, max)`.
- `org_id` (empresa demo, slug `contecflow-demo`) y `orgs` (todas las empresas).
- `elegir(opciones, k=None, pesos=None)` · `nombre_persona()` · `nombre_empresa()` · `usuario_de(nombre)`
  · `email_de(nombre)` (único, `@example.com`) · `codigo("PRJ")` → `PRJ-H00001` (único por prefijo).
- `registrar(clave, ids)` / `obtener(clave)`: ids compartidos. Precargados de la siembra base:
  `usuarios`, `clientes`, `proyectos`, `departamentos`. Claves que se registran: en plural y castellano
  (`empleados`, `facturas`, `tickets`, `sprints`…).
- `insertar_masivo(db, Modelo, filas)`: INSERT core por lotes de 1000; pone `organization_id`/`org_id` de la
  demo si falta (otras empresas vía `con_empresa`, lo exige el vigilante de escritura masiva), genera el uuid
  si la clave es texto y devuelve los ids en el orden de `filas`. Las filas de un lote pueden traer claves
  distintas (se agrupan). No hace commit.

## Transacción, idempotencia y auditoría
- Cada módulo va en su transacción; `sembrar_historia` hace commit al acabar o rollback si falla (se informa
  y sigue). Dentro del módulo, si algo opcional puede fallar, usar `db.begin_nested()`.
- **Auditoría (criterio)**: la siembra base (`app.db.seed`) crea los datos sin `audit_log` por fila. Esta
  siembra deja **una entrada por módulo** en la cadena HMAC (`audit_logs`, acción `SEED_HISTORIA`,
  `resource=historia.<módulo>`, recuento por tabla): queda rastro de qué se sembró y cuándo, sin millones
  de entradas falsas que ensucien la cadena. Los módulos **no** escriben en `audit_logs` directamente
  (el historial de una entidad que haga falta para la demo, mejor con `audit_log(...)` normal y pocas filas).
- Un módulo `SIEMPRE` que en una pasada no crea nada no deja entrada (antes dejaba una por módulo en cada siembra:
  +5 filas de `audit_logs` al repetir).
- Idempotencia: si la entrada `SEED_HISTORIA` del módulo ya existe, no se repite (`sembrar_historia(forzar=True)`
  para rehacer). Ejecutar solo algunos: `python -m app.db.seed_parts.historia personas finanzas` (`--forzar` para rehacer).

## «Nada vacío»: medida y relleno
- `_completitud.py` define qué es vacío (una sola definición para medidor, vigilante y relleno): por **persona**
  activa (bandeja de aprobaciones, sus solicitudes, imputaciones, ausencias, tareas o proyectos, avisos), por
  **proyecto** (miembros, épicas, tareas, sprints si es ágil, hitos, riesgos, documentos, imputaciones,
  aprobaciones), por **cliente** (contactos, proyectos, contratos, facturas, tickets, documentos) y por **tipo de
  flujo** registrado en el código (`approval_engine.fuentes.TIPOS`, `bpm.flujos.adaptadores.TIPOS`,
  `TriggerType`, procesos BPMN activos).
- `p90_completar.py` (970) recorre proyectos, clientes y personas y completa lo que falte con datos coherentes
  hasta `OBJETIVO_PROYECTO` / `OBJETIVO_CLIENTE`.
- `zz_relleno.py` (999): cada tabla hasta `MINIMO` (10) o `MINIMO_POR_TABLA` (miles en las de trabajo diario).
  Al acabar, si creó documentos o versiones les da fichero (`p985_ficheros.dar_ficheros`) y siempre completa los flujos
  en el BPM (`_flujos_bpm.completar_flujos_en_bpm`: refleja las definiciones de los editores como procesos
  `flujo_<tipo>_<id>` —en la app lo hace el arranque— y les da instancias), para que el medidor salga a 0 en una pasada.
- `_completitud.definiciones_sin_instancias`: cada definición activa de los editores cuyo proceso reflejado no tiene
  instancias cuenta como «tipo de flujo sin instancias» (antes el medidor solo lo veía tras arrancar la app).
  Por introspección: tipos, nombres de columna, enums, claves ajenas de la empresa demo, unicidad (también
  compuesta; los índices parciales no limitan), JSON copiado de filas existentes, catálogos configurables
  (`AJUSTES`). Por lotes (INSERT core) desde 200 filas; fila a fila con SAVEPOINT si no. `EXENTAS` (con
  motivo): cachés, colas, llaveros y puntos de control que romperían algo si se inventan. `APAGADAS`: SSO,
  integraciones, webhooks, políticas, retención… se siembran **desactivadas** (la demo no se bloquea ni llama a
  nadie). `EN_EL_PASADO`: elevaciones, ventanas, sesiones… todo caducado. Las personas que crea el relleno son
  bajas antiguas (inactivas, sin contraseña). Es el último recurso: un dominio con datos propios lo deja sin
  trabajo.
- `python scripts/medir_siembra_demo.py [--json]`: filas por tabla, top por volumen, tablas por debajo del mínimo,
  exentas con motivo y los cuatro informes de vacíos; sale con 1 si hay algo. Vigilante:
  `tests/test_siembra_historia_postgres.py` (con `SIEMBRA_DEMO_URL`; `scripts/test_postgres.py --con-siembra-demo`).

## Código que reutilizar (no duplicar)
`scripts/seed_full_data.py` (2025-2027, no integrado en setup), `scripts/seed_cmdb_relations.py` y
`scripts/datos_de_volumen.py` (volumen reproducible; calcula la cadena HMAC a mano en INSERT masivos). Lo que
valga se trae aquí como módulo; esos scripts siguen siendo herramientas aparte.

## Módulos de organización, personas, clientes, finanzas y flujos (`p10`…`p62`)
Van **antes** de los dominios (ORDEN 10-60) porque todo lo demás cuelga de la plantilla y los proyectos; los
`SIEMPRE` (950-980) van después de los dominios y solo completan lo que falte. Auxiliares en `_util_b.py`
(`M(tabla)`, `Lote` con ids puestos antes de insertar, `Recuento`, `plantilla()` → `Persona`, IPC, festivos).

| Módulo | ORDEN | Qué siembra |
|---|---|---|
| `p10_organizacion` | 10 | Grupo (3 empresas), sedes, costes de empleador por país, festivos nacionales y locales, áreas y departamentos con responsable, centros de coste, **plantilla de 10 años** (altas con equipos de 8, ~10 % de bajas al año, jerarquía), perfiles de coste con IPC y méritos, tarifas por grado y año, competencias, certificaciones, roles a medida y jornadas |
| `p30_clientes_proyectos` | 20 | Plantillas de proyecto, clientes externos e internos (filiales con intercompañía), contactos, usuarios del portal, oportunidades con actividad, proyectos con fases, hitos, equipo, tareas, dependencias, épicas, sprints con retro, entregables, UAT, riesgos, cambios, contratos y lecciones |
| `p20_personas` | 30 | Ausencias (vacaciones, bajas, permisos) con eventos y saldos, **imputaciones diarias** y partes semanales, horas extra con bolsa y presupuesto, evaluaciones, planes de desarrollo y formación |
| `p40_finanzas` | 40 | Cambio de divisa, facturas (T&M, hitos, cuotas) con cobros en todos los estados, proveedores y subcontratas con tarifas y facturas, viajes y gastos (fuera de política incluidos), presupuestos por campaña, cargos internos y cierres de periodo |
| `p41_rectificativas` | 41 | Facturas rectificativas (PENDIENTE 85): enteras de impagadas antiguas, compensadas; parciales de cobradas, con su devolución; una en borrador |
| `p50_aprobaciones_bpm` | 50 | Los flujos de **todos** los tipos de `fuentes.TIPOS` con sus solicitudes, pasos, decisiones y delegaciones, catálogo BPMN con instancias, demanda con su biblioteca, reglas y flujos de automatización con ejecuciones |
| `p80_proyecto_contecflow` | 80 | **Contecflow como proyecto de ejemplo** (PENDIENTE 77) con el historial real del repositorio (`app/data/demo/proyecto_contecflow.json`, de `scripts/extraer_proyecto_contecflow.py`, sin correos ni nombres reales): cliente ficticio con oportunidad, contrato y portal; proyecto `PRJ-CFLOW` ágil con equipo inventado por perfiles, épicas por área, tareas de commits y de PENDIENTE con su estado, sprints semanales con retro, hitos, imputaciones por commit; presupuesto aprobado con personal, IA (asiento de Claude Team en USD y consumo) y herramientas, y su real (`ai_usage_logs` por agente y tarea, licencias de ALM, gastos de nube); ticket → problema → «del ticket al PR» → cambio con CAB → PR → despliegue; cambios con comité, UAT por módulo, PIR, lecciones, wiki, riesgos, RACI, actas, documentos subidos al almacén, aprobaciones (si hay flujos de `p50`) y FDE |
| `p60_flujos_tardios` | 950 · SIEMPRE | Solicitudes de los tipos cuyas entidades siembran otros módulos (ALM, licencias, vulnerabilidades, cartera, catálogo); mide personas sin flujo y tipos sin instancias |
| `p61_cobertura` | 960 · SIEMPRE | Nadie con la bandeja, sus solicitudes, imputaciones, ausencias, tareas o avisos vacíos (también `admin`); disparadores, procesos BPMN, diseños del service desk con ejecuciones, políticas y fotos de estado que falten |
| `p62_proyectos_completos` | 980 · SIEMPRE | **Todo** proyecto de la empresa (por consulta, también los del seed base): equipo, fases, tareas según horas (25-300), hitos, dependencias, épicas, sprints si es ágil, entregables y UAT, riesgos, cambios y presupuesto con su aprobación, carpeta y documentación con versiones y revisiones, imputaciones, comentarios y actividad; mide proyectos sin épicas, tareas, documentos, imputaciones o flujos |

Idempotencia: `p10`-`p50` comprueban además una huella propia (correos `@plantilla.example.com`, códigos
`PRJ-AAAA-NNN`, ausencias `[h]…`, facturas `FV-…`, solicitudes con `·`); los `SIEMPRE` solo crean lo que falte.
Todos los documentos sembrados tienen su fichero en el almacén (`p985_ficheros`, abajo). `p40` siembra los cobros y
pagos de verdad (`cobros`/`pagos`, docs/FACTURACION_COBROS.md): al contado, en dos plazos, retrasados e impagados;
ya no se apuntan en `internal_notes` (solo la nota de la anulada y de la reclamación).

## Módulos de service desk, conocimiento, CMDB, colaboración y ML/BI (`p63`…`p67`, `p65` con ORDEN 69)
Datos propios (nada de textos del relleno) coherentes con la plantilla, los clientes y los proyectos de `p10`-`p50`.
Auxiliares en `_util_c.py` (`cargar_base` → personas, clientes, proyectos y usuarios del portal; `RecuentoC`;
`ajustar_numeracion`/`siguiente_numero` para seguir la serie `PREFIJO-NNNN` —la numeración común hace `cast` a entero:
nunca `H` en esos códigos—; `markdown`; ficheros ligeros PDF/DOCX/XLSX/PPTX guardados con `s3_service.file_storage`).

| Módulo | ORDEN | Qué siembra |
|---|---|---|
| `p63_service_desk` | 63 | Catálogo (categorías, servicios con tareas de cumplimiento), grupos L1-L3 con miembros, OLA, políticas y reglas SLA por cliente, ~13.600 tickets de 10 años con crecimiento, estacionalidad y rupturas etiquetadas (`tags = anomalia:<clave>`: teletrabajo 2020, ERP 2023, días de incidente grave), conversación real por escenario (cliente, agente, notas internas, solución), SLA cumplidos e incumplidos, escalados, CSAT, imputaciones, vigilantes, aprobaciones, enlaces y fusiones, problemas con errores conocidos, cambios estándar/normales/urgentes con CAB, incidentes graves, guardias semanales, anuncios, chat y WhatsApp, correo entrante, asistente del portal y automatismos (apagados) con su historial. Los eventos de ticket (bandeja de salida) van ya procesados y solo de los dos últimos años |
| `p64_conocimiento` | 64 | Wikis por área y proyecto con páginas markdown por secciones y versiones, KB con versiones y traducciones, correcciones, huecos y hallazgos, lecciones con acciones y usos, cuaderno por persona, gestor documental (árbol de carpetas, ~2.400 documentos con versiones; 500 con fichero real ligero en el almacén), enlaces, favoritos, permisos, etiquetas y preguntas al asistente |
| `p66_cmdb` | 66 | Zonas y conductos, clases, ~1.200 CIs (servicios de negocio, apps, BBDD, servidores, red, SaaS, portátiles) con altas y retiradas, grafo de relaciones, descubrimiento (proveedores apagados) y agentes, software con versiones, instancias, SBOM, vulnerabilidades ficticias, hallazgos con SLA, excepciones y serie de riesgo, ALM (contratos, licencias, activos, asignaciones, instalaciones, renovaciones), página de estado y versiones; enlaza CIs a los tickets de `p63` |
| `p67_colaboracion` | 67 | Chat interno (canales por área y proyecto, directos, grupos, hilos, menciones, reacciones, llamadas), conversaciones del portal, avisos y menciones, reuniones con actas, participantes y acciones, NPS trimestral por cliente, encuestas, formularios públicos con respuestas, auditorías (programas, planes, auditorías, respuestas, hallazgos, acciones, evidencias), certificaciones, GRC (evidencias, violaciones SoD) y OKR con seguimiento |
| `p65_ml` | 69 | Tras todo lo anterior: modelo de sobrecoste entrenado (`ml_trainer`) y riesgo de proyectos (`riesgo_de_proyecto.vigente`), predicciones de tickets coherentes con el real (la evaluación de reentrenamiento sale `healthy`), triaje y asignación semántica, estimaciones de tareas, series de 10 años (métricas ITSM diarias, utilización semanal, burnout, salud de cliente y de proyecto, EVM, previsión de ingresos, informes de cumplimiento), observabilidad de seguridad con anomalías etiquetadas, uso de IA (modelos del catálogo, sin crear proveedores), conversaciones, agentes, contratos y analítica (preguntas, valoraciones, ejemplos validados) |
| `p985_ficheros` | 985 · SIEMPRE | Fichero real y ligero (PDF, DOCX, XLSX, PPTX, markdown; plantillas, ~1-30 KB) para cada versión del almacén `documentos` que no lo tenga, vía `s3_service.file_storage` (clave, tamaño, tipo y huella); justificante PDF del comercio para cada gasto enviado (documento del módulo `gastos` enlazado); parte de baja, de confirmación o justificante para las ausencias que lo exigen (`documentos_de_ausencia`); tickets resueltos enlazados con el artículo de la KB publicado antes que mejor casa o con el procedimiento de su cliente. Medido 13-12-2026: 16.007 versiones, 36,3 MB |
| `p986_cobros` | 986 · SIEMPRE | Cobro (o pago) por el total de las facturas pagadas que no lo tengan (las de otros módulos y el relleno) y recálculo de `importe_cobrado`, `estado_cobro` e `importe_pagado` |
| `p71_portal_valor` | 71 | **Portal de valor** (PENDIENTE 76, bloques 1-4): informes ejecutivos mensuales por cliente de 10 años (los antiguos publicados, el último en borrador) con destinatarios y enlace, aprobaciones del cliente sobre `approval_requests` con firma (pendientes, aprobadas, rechazadas), pagos online con la pasarela de pruebas, peticiones del portal (origen `portal`) y sus votos, que alimentan las necesidades de producto del FDE, mantenimientos visibles en la página de estado privada y resultados FDE publicados; idempotente por cliente |
| `p72_portal_alertas_formacion` | 72 | **Portal de servicio** (PENDIENTE 76, bloques 5-7): alertas de 10 años con amenazas reales de cada época y su circuito de aprobación del motor común (tipo `portal_alerta`: aprobadas, pendientes y una rechazada; SoD), acuses leída/medida aplicada; catálogo de formación del portal de los 7 tipos (ficheros pequeños vía `s3_service`) con asignaciones en los 4 niveles, reglas, avance, notas y certificados `CER-`; papeles del portal, peticiones de autoservicio en todos los estados, reservas, comentarios en documentos compartidos, integraciones apagadas y primer acceso; idempotente por `ALR-0001` |
