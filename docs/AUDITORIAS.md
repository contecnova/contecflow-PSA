# Auditorías de todo tipo y motor de formularios común — manual técnico

**Estado (30-11-2026):** fases **F0 a F7 hechas: módulo cerrado** (F7, §16: los otros cinco formularios en el motor común —desempeño, PIR, actas de ALM, formularios públicos y campos dinámicos del Service Desk—, el séptimo lenguaje de condiciones en el común y la IA como propuesta; migraciones `241_formularios_comunes` y `242_formularios_comunes_datos`). F0: datos, migración, unificación con Certificaciones,
semillas, capacidades, GRC y BPM base. F1 (§10): motor de formularios con constructor en pantalla
(`/auditorias/formularios`), validación completa, evaluación con paridad Python/TypeScript, versiones congeladas con
huella, biblioteca con duplicar e intercambio JSON, bancos, «generar desde norma» y traducción es/en/zh; API
`/api/v1/formularios`. F2 (§11): menú «Auditorías» (D1), ejecución web con la evaluación común, evidencias y firmas
en Documentos, puntuación y semáforo, hallazgos → acciones (tarea, método de causa, verificación diferida, destino
riesgo/mejora), informe PDF con el exportador único, bandeja única de los dos orígenes, panel, API
`/api/v1/auditorias`, SoD del módulo en `grc_sod_rules` y códigos por la numeración común. F1 y F2 sin migración.
F3 (§12): planificación (programas, planes RRULE, asignación, generación por el planificador común, calendario y
cumplimiento), LPA (niveles, banco por ejecución, cobertura por capa) y escalado por reglas; migración
`231_auditorias_f3` (solo aditiva).
F4 (§13): móvil sin conexión sobre la PWA (D7): descarga de la auditoría (definición congelada, ámbito mínimo),
ejecutor móvil `/auditorias/:id/movil` con la evaluación común, cola local cifrada (AES-GCM) por persona y empresa,
sincronización por las rutas de F2 con registro de captura y sincronización, conflictos guardados como copia en el
servidor para resolver, caducidad por empresa y borrado al salir; migración `234_auditorias_f4` (solo aditiva).
F5 (§14): externos que ejecutan (auditor externo por enlace con alcance mínimo, código por correo opcional, intentos
limitados y registro de cada acceso) y autoevaluaciones de proveedores y clientes desde sus portales, con la misma
ejecución y evaluación; la del proveedor alimenta su evaluación de riesgo (D-19); migración `236_auditorias_f5` (solo
aditiva).
F6 (§15): analítica sobre el motor analítico propio (6 vistas `ana_v_*`, 14 métricas, teselas del catálogo en el panel,
Nexus), retirada de los alias de rutas de Certificaciones (obsoletas, la pantalla usa `/auditorias`), auditorías como
evidencia automática de controles (informe de cumplimiento y Certificaciones), SoD «quien propone el programa no lo
aprueba», calendario por semana y reprogramar arrastrando, imágenes del estándar fuera y enlace por plan; migración
`239_auditorias_f6` (solo vistas).
Probado en la prueba general del 01-12-2026 (`tests/test_auditorias_f0.py`, `tests/test_formularios_f1.py`,
`tests/test_auditorias_f2.py`, `tests/test_auditorias_f3.py`, `tests/test_auditorias_f4.py`, `tests/test_auditorias_f5.py`,
`tests/test_auditorias_f6.py`, `tests/test_formularios_f7.py`,
`frontend/src/lib/formularios/evaluar.test.ts`, `frontend/src/lib/auditorias/almacenSinConexion.test.ts`) y se
ejecutan en la prueba general.
**Propuesta y decisiones:** [docs/propuestas/AUDITORIAS.md](propuestas/AUDITORIAS.md) (§7: D1–D14 tomadas el
30-11-2026). **Migración:** `225_auditorias` (padre `224_indice_de_conocimiento`).

## 1. Qué es

Un módulo propio «Auditorías» (D1) para auditar cualquier cosa (5S, LPA, Gemba, ISO 9001/14001/45001, SST,
proveedor, cliente, inspección, certificación…) sobre un **motor de formularios común** (D3) del que salen las
auditorías y al que, en F7, pasan los otros cinco formularios del sistema. Certificaciones deja de tener tablas de
auditoría propias: sus auditorías, hallazgos, acciones y accesos de auditor son filas del módulo con
`origen = 'certificacion'` y los mismos ids (D2).

## 2. Modelo de datos (20 tablas)

Todas con `organization_id` NOT NULL (FK a `organizations`, `ON DELETE CASCADE`), RLS (la aplica `env.py` tras
cada `upgrade`, generada desde los modelos) y únicos que empiezan por la empresa. Textos por idioma en JSON
(`{"es", "en", "zh"}`). Nada fijo en código salvo los tipos de pregunta y las familias de auditoría.

### 2.1 Motor de formularios (`app/models/formularios.py`)

F7 (§16): más `frm_envios` (respuestas de los formularios de otros módulos, una fila por registro de origen) y `frm_preguntas.extra` (migración 241).

| Tabla | Para qué | Único por empresa |
|---|---|---|
| `frm_plantillas` | Cabecera: clave, nombres, uso (`auditoria`; en F7 `pir`, `acta`, `riesgo_proveedor`, `encuesta`, `publico`, `desempeno`), familia sugerida, estado `borrador/publicada/retirada`, número de la versión vigente, sembrada/editada y huella de la semilla. | clave |
| `frm_versiones` | Versión; al publicarse es **inmutable**: huella SHA-256 del contenido, quién y cuándo. Las auditorías apuntan a la versión con la que se hicieron. | (plantilla, número) |
| `frm_bancos` | Bancos de preguntas (LPA, selección aleatoria). | clave |
| `frm_secciones` | Secciones de una versión: orden, títulos, peso, `visible_si`. | (versión, clave) |
| `frm_preguntas` | Pregunta de una versión (con su sección) o de un banco: tipo, textos, ayudas, imagen del estándar (documento), opciones con puntos, escala, unidad y tolerancias, obligatoria, **crítica**, peso, N/A, evidencia exigida (`ninguna/foto/adjunto/firma/comentario`, solo si falla), `visible_si`/`obligatoria_si`, clasificación propuesta, control común (`cert_controles.clave_comun`), niveles LPA, etiquetas de riesgo, nº de muestras. | (versión, clave) y (banco, clave) |

Tipos de pregunta: `ok_nok_na, si_no_na, escala, opcion_unica, opcion_multiple, numero, texto_corto, texto_largo,
fecha, foto, adjunto, firma, ubicacion, codigo, usuario, muestreo, instruccion`.

Congelado (`app/services/formularios/esquema.py`): `contenido()` serializa secciones y preguntas ordenadas,
`publicar()` guarda la huella y pasa a `publicada`, `exigir_editable()` impide tocar una versión no borrador
(409 `frm_version_congelada`) e `intacta()` comprueba que las filas siguen siendo las firmadas.

### 2.2 Auditorías (`app/models/auditorias.py`)

| Tabla | Para qué | Único por empresa |
|---|---|---|
| `aud_tipos` | Tipo de auditoría de la empresa (sembrado y editable, D5): familia, nombres, escala y umbrales del semáforo, clasificaciones permitidas, independencia del auditor (D14), firma del auditado, **ubicación (D8, apagada por defecto)**, proceso BPM, tipo de retención, plantilla por defecto. | clave |
| `aud_niveles_lpa` | Niveles LPA: nivel, nombres, rol, equipo, frecuencia (RRULE), a qué nivel escala. | nivel |
| `aud_configuracion` | Una fila por empresa: proyecto de las acciones, días de verificación, ubicación permitida, fotos (máx., tamaño), firma, independencia, SoD diseñador/publicador, IA (D11), borrar lo local al salir (PWA, D7). | empresa |
| `aud_reglas_escalado` | Reglas: evento, condición, tras cuántas horas, destino, proceso BPM (D9: se usará el motor existente si cubre la condición). | clave |
| `aud_ambitos` | Árbol de lo auditado (sede › planta › área › línea › puesto, proceso, departamento) con ruta materializada; puede **apuntar** a proveedor, cliente, proyecto, CMDB, ALM o programa de certificación (`objeto_tipo/objeto_id`, D4); código QR. | código, código QR |
| `aud_programas` | Programa anual (ISO 19011). | código |
| `aud_planes` | Regla de planificación (RRULE, ventana, nivel LPA, auditores, estrategia `fija/rotacion/aleatoria/por_carga`). Tipo por (empresa, clave) con clave ajena compuesta. | código |
| `aud_auditorias` | La auditoría (ambos orígenes): código `AUD-`, tipo (clave ajena compuesta a `aud_tipos`), versión del formulario, plan, programa, `programa_cert_id`/`marco_id` (certificación), ámbito, nivel LPA, auditor interno o externo, equipo, responsable y auditado, fechas, estado, nota, semáforo, conclusión, plan/agenda/muestras, firmas (documentos), ubicación de inicio/fin, dispositivo, «sin conexión», idioma, quién la tiene bloqueada. | código |
| `aud_respuestas` | Una fila por pregunta (y muestra): valor, N/A, puntos, falla, comentario, hora del dispositivo y del servidor, clave de idempotencia, cambio tras envío con motivo. | (auditoría, pregunta, muestra), clave de idempotencia |
| `aud_evidencias` | Foto, vídeo, adjunto, firma o ubicación (en Documentos), huella, anotada, ubicación, quién la subió. | — |
| `aud_hallazgos` | Hallazgo (generaliza `cert_hallazgos`): clasificación, crítica, respuesta de origen, control, estado, plazo, destino `accion/riesgo/mejora` con enlace a `risks` o `lecciones` (D12). | código `HAL-` |
| `aud_acciones` | Acción (generaliza `cert_acciones`): clase `contencion/correctiva/preventiva/mejora`, método `simple/cinco_porques/ishikawa/ocho_d/a3` con su análisis estructurado, tarea, verificación de eficacia diferida. | — |
| `aud_escalados` | Registro de escalados hechos. | — |
| `aud_accesos` | Acceso temporal por enlace (solo la huella del token): alcance (programa de certificación, auditoría o plan), modo `lectura/ejecucion` (D6). | huella del token |
| ~~`aud_accesos_registro`~~ | Retirada en la migración 243 (D-15): cada consulta de un acceso es una entrada de la auditoría común encadenada (`EXTERNAL_READ`, `resource_id` = el acceso; recurso, detalle e IP; marca `registro_de_acceso`). | — |

`aud_auditorias`, `aud_hallazgos`, `aud_acciones` y `aud_accesos` (y `aud_accesos_registro` hasta la 243) llevan la columna
`origen` (`auditorias` | `certificacion`), que es el **discriminador de herencia de tabla única** (§3).

## 3. Unificación con Certificaciones (D2) y migración 225

### 3.1 Cómo sigue funcionando Certificaciones

`CertAuditoria`, `CertHallazgo`, `CertAccion`, `CertAcceso` y `CertAccesoRegistro`
(`app/models/certificaciones.py`) son ahora **subclases** de las `Aud*` con `polymorphic_identity =
'certificacion'`: toda consulta por ellas añade `origen = 'certificacion'`, al crear una fila se pone ese
origen, y los nombres de atributo de siempre siguen valiendo por sinónimos (`programa_id` → `programa_cert_id`,
`auditor_id` de la auditoría → `auditor_externo_id`). Por eso `certificaciones/auditorias.py`, `externos.py`,
`rgpd.py`, `trabajos.py`, el panel y las **14 rutas** de `/certificaciones/auditorias|hallazgos|acciones` (y las de
accesos) responden igual. Cambios en la fachada:

- los códigos `AUD-`/`HAL-` se cuentan sobre **toda** la tabla (`auditorias/datos.siguiente_codigo` con la clase
  base): una auditoría del módulo y una de Certificaciones no chocan en el único (empresa, código);
- antes de crear una auditoría se asegura que la empresa tenga sus tipos (`catalogo.asegurar_tipos`), porque el
  tipo es una clave ajena compuesta (empresa, clave) a `aud_tipos`;
- un token del módulo no abre `/certificaciones/auditor/<token>` y una auditoría del módulo da 404 por las rutas
  de Certificaciones (las subclases solo ven las suyas).

Las rutas de Certificaciones eran **alias durante una fase**; en F6 (D2, §15.2) la pantalla pasa a `/auditorias` y
las 14 quedan **obsoletas** (siguen respondiendo, fuera de OpenAPI; docs/integraciones/RUTAS_OBSOLETAS.md);
`certificaciones.auditar` sigue valiendo en ellas. `cert_auditores` y `cert_entidades` se quedan (son del dominio de certificación) y el
módulo las usa.

### 3.2 Qué hace la migración

1. Crea las 20 tablas e índices (definición congelada en la propia migración; un test la compara con los modelos).
2. Si existen las tablas de origen: siembra en `aud_tipos` los 7 tipos fijos de Certificaciones (familia
   `certificacion`, nombres es/en/zh) más cualquier otro valor encontrado, para cada empresa con auditorías.
3. Copia, en orden de padres, `cert_accesos → aud_accesos` (`programa_id → programa_cert_id`, modo `lectura`),
   `cert_accesos_registro → aud_accesos_registro`, `cert_auditorias → aud_auditorias` (`programa_id →
   programa_cert_id`, `auditor_id → auditor_externo_id`), `cert_hallazgos → aud_hallazgos` (`programa_id →
   programa_cert_id`) y `cert_acciones → aud_acciones` (clase `correctiva`, método `simple`), todo con
   `origen = 'certificacion'` y **los mismos ids**. Lo ya copiado no se repite (idempotente).
4. **Comprueba** fila a fila: cada id de origen está en destino con los mismos valores en cada columna de origen,
   y no sobra ninguna. Si algo no cuadra lanza `MigracionNoCuadra` con el detalle **y no borra nada**.
5. Mueve la clave ajena de `cert_paquetes.acceso_id` a `aud_accesos` (lo único externo que apuntaba a esas
   tablas; SQLite con `batch_alter_table`) y borra las 5 tablas de origen. Avisos, auditoría encadenada, tareas
   e instancias BPM guardan ids, que no cambian.

**Deshacer** (`downgrade`): si el módulo ya tiene datos propios (auditorías, hallazgos, acciones, accesos,
respuestas o evidencias de origen `auditorias`, o plantillas no sembradas) se niega, salvo con
`AUDITORIAS_DESHACER_DESCARTANDO=1`. Si no, recrea las 5 tablas con su definición de la 212, copia de vuelta las
filas de origen `certificacion`, comprueba igual, devuelve la clave ajena de `cert_paquetes` y borra las 20
tablas. Las tablas recreadas no tienen política RLS hasta que se vuelva a la versión anterior del código y se
ejecute `python -m app.db.rls`.

## 4. Semillas (sin hardcodear)

En `app/data/auditorias/` (YAML, es/en/zh obligatorios; validación al cargar):

- `tipos.yaml`: 23 tipos, al menos uno por cada una de las 17 familias, con los 7 de familia `certificacion`.
  La independencia del auditor viene activada salvo en 5S, LPA, Gemba y autoevaluación (D14); la ubicación,
  apagada en todos (D8).
- `niveles_lpa.yaml`: 4 niveles (jefe de equipo diario, supervisión semanal, jefatura mensual, dirección
  trimestral).
- `plantillas/*.yaml`: 9 plantillas (`cinco_s`, `lpa` con el banco `lpa_proceso`, `iso9001_interna`, `iso14001`,
  `iso45001`, `gemba`, `proveedor`, `inspeccion_seguridad` y, desde F5, `autoevaluacion_proveedor`), redacción propia (no reproduce las normas).

Siembra (`app/services/auditorias/catalogo.py` y `app/services/formularios/biblioteca.py`): por empresa,
idempotente; crea lo que falta y pone al día lo sembrado que nadie ha editado (`editado`/`editada` = falso y
huella distinta). Una plantilla sembrada se crea con su **versión 1 publicada y congelada**; si la semilla cambia,
se publica una versión nueva (las anteriores se quedan). Se siembra al arrancar en todas las empresas
(`sincronizar_todas`, `app/main.py`) y, para los tipos, también antes de crear una auditoría.

## 5. Servicios de F0

| Servicio | Hace |
|---|---|
| `auditorias/comun.py` | Empresa del usuario, fila propia (404 si es de otra), auditoría encadenada con recurso `auditorias`. |
| `auditorias/catalogo.py` | Cargar y validar tipos y niveles; sembrar; `asegurar_tipos`; `sincronizar_todas`. |
| `auditorias/datos.py` | Configuración con valores por defecto, `siguiente_codigo` sobre la clase base (F2: por la numeración común, §11.2), árbol de ámbitos (crear con ruta, listar, descendientes), lectura de auditorías, hallazgos y acciones de ambos orígenes. |
| `auditorias/rgpd.py` | Copia y supresión (§6). |
| `formularios/esquema.py` | Contenido, huella, publicar, `exigir_editable`, `intacta`. |
| `formularios/biblioteca.py` | Cargar y validar plantillas; sembrar; versión vigente. |

## 6. GRC

- **Auditoría encadenada**: todo lo que escribe el módulo pasa por `auditorias/comun.auditar` (recurso
  `auditorias`, sobre `audit_log`); Certificaciones sigue con el suyo (`certificaciones`).
- **Retención y bloqueo legal** (`app/db/bloqueo_legal.py`): `auditorias` (las del módulo cerradas o anuladas,
  con respuestas, evidencias, hallazgos y acciones en cascada; desde el cierre; se bloquean por auditoría, tipo,
  ámbito, auditor, auditado o responsable), `auditoria_evidencias` (fotos, firmas y ubicación; por auditoría,
  hallazgo, documento, persona o tipo) y `auditoria_accesos_registro`. Las de Certificaciones siguen en
  `cert_auditorias` y `cert_accesos_registro` (no se cuentan dos veces). Textos es/en/zh `retencion_tipo_*`.
- **RGPD** (`auditorias/rgpd.py`, enganchado en `cab_service/gdpr.py` y `supresion_service.py`): copia de sus
  papeles, respuestas, evidencias (con ubicación), hallazgos y acciones del módulo; supresión de la **ubicación**
  de sus evidencias y de las auditorías que hizo y de su id en los equipos, salvo bloqueo legal. Lo auditado, las
  fotos y las firmas se conservan como registro de la empresa (art. 17.3.b/e). Lo de Certificaciones lo cubre
  `certificaciones/rgpd.py`.
- **Privilegios** (§7) y **SoD**: las reglas de la fachada (quien corrige no cierra, quien hace no verifica) no
  cambian; las del módulo (auditor ≠ responsable del ámbito, quien ejecuta no revisa ni cierra, diseñador ≠
  publicador…) se aplican desde F2 y están en `grc_sod_rules` (§11.7).

## 7. Capacidades

| Capacidad | Roles | Para |
|---|---|---|
| `auditorias.ver` | internos | Ver las suyas y las de sus ámbitos, hallazgos y acciones. |
| `auditorias.ejecutar` | internos | Rellenar las asignadas. |
| `auditorias.gestionar` | admin, PM, jefe de equipo | Programas, planes, asignación, revisión, cierre, hallazgos y acciones (SoD). |
| `auditorias.plantillas` | admin, PM | Constructor, versiones y publicación. |
| `auditorias.administrar` | admin | Tipos, ámbitos, niveles LPA, escalado, configuración, accesos externos y RGPD. |

En `app/core/capacidades.py` y `frontend/src/permisos/capacidades.ts`. Desde F1, `auditorias.plantillas` y
`auditorias.ver` guardan las rutas de `/formularios` y entran en la sonda de permisos (§10.9); desde F2, todas
guardan las de `/auditorias` y `ver` y `gestionar` tienen sonda de capacidad (§11.8).

## 8. BPM

Procesos lineales nuevos (es/en/zh, `PROCESS_CATALOGUE` y `frontend/src/pages/bpm/catalogo/`):
`audit_execution` (ciclo de la auditoría, 8 pasos) y `audit_nonconformity_capa` (hallazgo → no conformidad →
acción, 8 pasos; generaliza `cert_audit_capa`, que se conserva como variante). Catálogo: 66 sembrados, 52
lineales. Los tipos sembrados apuntan a `audit_execution`. F1 añade `audit_template_publication` (publicación de
una plantilla, 7 pasos; §10.5): 67 sembrados, 53 lineales. `supplier_audit`, `audit_program` y `lpa_escalation`
llegan con sus fases (F3, F5). F3 añade `audit_program`, `layered_process_audit` y
`lpa_escalation` (§12.8; 58 lineales); F5 añade `external_audit` y `supplier_audit` (§14.7; 72 lineales).

## 9. Lo que queda (F2–F7)

- **F1** — ✅ hecha el 30-11-2026 (probado en la prueba general del 01-12-2026): ver §10.
- **F2** — ✅ hecha el 30-11-2026 (probado en la prueba general del 01-12-2026): ver §11.
- **F3** — ✅ hecha el 30-11-2026 (probado en la prueba general del 01-12-2026): ver §12.
- **F4** — ✅ hecha el 30-11-2026 (probado en la prueba general del 01-12-2026): ver §13.
- **F5** — ✅ hecha el 30-11-2026 (probado en la prueba general del 01-12-2026): ver §14.
- **F6** — ✅ hecha el 30-11-2026 (probado en la prueba general del 01-12-2026): ver §15.
- **F7** — ✅ hecha el 30-11-2026 (probado en la prueba general del 01-12-2026): ver §16. Módulo cerrado.

## 10. F1 — motor de formularios: constructor, versiones, biblioteca, bancos, norma y traducción

**Hecha el 30-11-2026; probado en la prueba general del 01-12-2026** (tests escritos: `tests/test_formularios_f1.py` y
`frontend/src/lib/formularios/evaluar.test.ts`; ejecutados en la prueba general del 01-12-2026). **Sin migración**: las
tablas `frm_*` de la 225 bastan (la segregación diseñador/publicador usa `aud_configuracion.disenador_no_publica`,
el creador de la versión y la auditoría encadenada; ninguna columna nueva). Una sola cabeza de Alembic:
`227_flujos_en_bpm`.

### 10.1 Constructor (pantalla)

`/auditorias/formularios` (`frontend/src/pages/auditorias/FormulariosPage.tsx`), solo por ruta: el menú
«Auditorías» (D1) llega en F2 con la ejecución. Capacidad de la ruta: `auditorias.ver`
(`permisos/navegacion.ts`); los botones de escritura salen con `auditorias.plantillas`. Piezas en
`frontend/src/components/formularios/` (solo kit: `Page`, `Tabs`, `Card`, `Tabla`, `Modal` + `PieDeModal`,
`Aviso`, `Cargando`, `EmptyState`, `Segmentado`, `Select`/`SelectRico`, `GrupoDeOpciones`, `IconButton` caja,
`KpiCard`, `StatusBadge`, `Pulsable`; CSS propio solo de rejilla con tokens, `Formularios.css`):

| Pieza | Qué hace |
|---|---|
| `Biblioteca.tsx` | Lista de plantillas (de la empresa y sembradas) con buscador, origen y estado; nueva, importar JSON, generar desde norma. |
| `FichaDePlantilla.tsx` | Cabecera (nombres es/en/zh, familia), versiones (vigente, borrador, huella, notas), nueva versión, comparar, duplicar, exportar, retirar/reactivar, borrar (solo si nunca se publicó). |
| `Constructor.tsx` | Árbol de secciones y preguntas (añadir, subir, bajar, quitar, insertar desde un banco) y panel de propiedades; idioma de edición; idiomas de la versión; guardar, traducir, publicar (con notas), descartar el borrador; problemas de validación del último guardado. Solo lectura si la versión no es borrador. |
| `EditorDePregunta.tsx` | Los 17 tipos; texto y ayuda por idioma; opciones con puntos y «falla»; escala; unidad y tolerancias; muestras; peso, puntos posibles, clasificación del hallazgo; obligatoria, crítica, N/A; evidencia exigida (y «solo si falla»); control común; niveles LPA; `visible_si` y `obligatoria_si`. También la sección (título, descripción, peso, `visible_si`). |
| `EditorDeCondicion.tsx` | Reglas guiadas (pregunta, operador, valor) con «todas»/«alguna»; lo que no cabe (anidadas, `not`) se edita como JSON. |
| `VistaPrevia.tsx` | Rellenar como el auditor, por idioma y nivel LPA, con nota, semáforo, progreso, errores por pregunta y hallazgos propuestos al momento; «Comprobar en el servidor» manda las mismas respuestas a `/evaluar` y avisa si no coincide. |
| `Bancos.tsx` | Bancos de preguntas: lista, alta, edición de preguntas (mismo panel, sin lógica), activar/desactivar, borrar (los sembrados no). |

### 10.2 Lógica condicional (un solo dialecto)

La misma forma que `visible_when` del Service Desk, ampliada: `{"field": clave, <operador>: valor}` con
`equals`, `not_equals`, `in`, `not_in`, `gt`, `gte`, `lt`, `lte`, `answered` (booleano) y `contains` (listas),
combinadas con `{"all": [...]}`, `{"any": [...]}` y `{"not": {...}}`. Una pregunta oculta (por su condición, la
de su sección o el nivel LPA) no cuenta: ni es obligatoria, ni puntúa, y su valor es «sin responder» para las
demás. `visible_si` sin condición muestra; `obligatoria_si` sin condición no obliga.

### 10.3 Evaluación con UNA lógica y su gemela (paridad Python/TypeScript)

`app/services/formularios/evaluar.py` y `frontend/src/lib/formularios/evaluar.ts`: misma estructura, mismos
nombres, mismo orden de operaciones (también de las sumas) y el mismo redondeo (`floor(x·100 + 0,5)/100`), para
que la coma flotante dé lo mismo. Calcula visibilidad, obligatoriedad, validez del valor por tipo, N/A
(fuera de la nota), puntos (`ok/si` = puntos posibles; escala lineal entre mínimo y máximo; opción única sus
puntos; varias la suma con tope; número dentro de tolerancia; muestreo la proporción de OK), falla (NOK/No,
opción que falla, fuera de tolerancia, muestra NOK), evidencia exigida, nota por sección y total ponderada
(pregunta × peso; sección × peso), crítica fallada → semáforo rojo, umbrales (85/70 por defecto, los del tipo
cuando se pasen) y hallazgos propuestos (clasificación de la pregunta, o NC mayor si es crítica y NC menor si
no). **Paridad**: los dos lados pasan los MISMOS casos, leídos de `app/data/formularios/casos_de_paridad.json`
(26 condiciones y 17 evaluaciones); quien cambie una cosa en un lado la cambia en el otro y añade el caso.
El servidor vuelve a evaluar siempre (`POST /formularios/versiones/{id}/evaluar`); el navegador, para responder
al momento (vista previa ahora; ejecutor y PWA sin conexión en F2/F4).

### 10.4 Versiones: borrador → publicada (congelada) → nueva versión

- **Guardar** (`PUT /versiones/{id}`): `esquema.normalizar` deja el contenido limpio y rechaza (422
  `frm_contenido_no_valido`) solo lo que no se puede guardar (claves mal formadas o repetidas, tipo o evidencia
  desconocidos, tamaños). Las filas se conservan **por clave** (la clave es estable entre versiones y las
  respuestas apuntan a ella). La imagen del estándar, si se indica, tiene que ser un documento de la empresa.
- **Validar** (`esquema.validar`, se devuelve con cada versión): textos en cada idioma de la versión (sección,
  pregunta, opción y nombre de la plantilla), opciones (≥ 2, sin repetir), escala, tolerancias, pesos (0–1000),
  puntos, muestras (1–100), niveles LPA, clasificación, condiciones bien formadas que apuntan a preguntas que
  existen (no a instrucciones ni a sí mismas) y **sin ciclos** (la visibilidad de una pregunta no puede depender
  de sí misma, tampoco a través de su sección). `nivel` `error` impide publicar; `aviso`, no.
- **Publicar** (`POST /versiones/{id}/publicar`): exige cero errores (422 `frm_no_valida`), aplica la
  segregación opcional (403 `frm_sod_publicar`: quien creó o guardó el borrador no publica si la empresa lo pide)
  y congela con la huella SHA-256 de `esquema.contenido` (ya existía); la versión pasa a ser la vigente.
- **Inmutable dos veces**: `exigir_editable` en el servicio (409 `frm_version_congelada`) y
  `app/db/formularios_congelados.py` en `before_flush` (registrado en `app/models/__init__.py`): ninguna fila de
  sección o pregunta de una versión no borrador se crea, cambia ni borra, y de la versión solo cambian el estado
  (publicada → retirada) y las notas. Lo que entre por SQL a mano lo destapa `esquema.intacta()` (la huella deja de
  cuadrar; la ficha lo muestra).
- **Nueva versión** (`POST /plantillas/{id}/versiones`): copia de la vigente (o de la pedida); un solo borrador
  a la vez (409 `frm_hay_borrador`). **Descartar** un borrador: no si es la única versión (409
  `frm_unica_version`). **Comparar** (`GET /diferencias?a=&b=`): secciones y preguntas añadidas, quitadas y
  cambiadas con sus campos (y si una pregunta cambió de sección u orden).

### 10.5 Biblioteca, duplicar e intercambio JSON

- Plantillas de la empresa y sembradas en la misma lista (`GET /plantillas?origen=empresa|sembradas`). Si la
  empresa aún no tiene la biblioteca sembrada (alta después del arranque), se siembra al abrirla (con la misma
  protección ante peticiones simultáneas que Certificaciones). Una sembrada que la empresa toca queda `editada` y
  la siembra deja de ponerla al día.
- **Duplicar** (`POST /plantillas/{id}/duplicar`): plantilla nueva en borrador con el contenido de la vigente (o
  de la versión pedida). **Borrar** solo si nunca se publicó y no es sembrada (409 `frm_plantilla_publicada`);
  si no, **retirar** / **reactivar**. El uso de una plantilla publicada no cambia (409 `frm_uso_fijo`).
- **Exportar** (`GET /plantillas/{id}/exportar`): JSON `{"formato": "contecflow.formulario", "version_formato": 1,
  clave, uso, familia, nombres, descripciones, idiomas, version, estado, huella, secciones}` en el **mismo formato
  que las semillas** (`clasificacion`, `control`), sin ids ni la imagen (son de la empresa). **Importar**
  (`POST /importar`): ese formato o el de las semillas, como borrador; clave nueva opcional (409
  `frm_clave_repetida`); otro formato, 422 `frm_importacion_no_valida`. Ida y vuelta sin pérdidas (test).
- Proceso BPM nuevo **`audit_template_publication`** («Publicación de una plantilla de formulario», 7 pasos,
  es/en/zh; catálogo: 67 sembrados, 53 lineales).

### 10.6 Bancos de preguntas

`frm_bancos` + `frm_preguntas` con `banco_id` (`app/services/formularios/bancos.py`). Sin versión: el
planificador de F3 copiará las preguntas a la auditoría al generarla, así que cambiar un banco no altera
auditorías hechas. Mismas reglas que una pregunta de formulario salvo la lógica (en un banco no hay: se quita al
guardar). Un banco sembrado no se borra (409 `frm_banco_sembrado`): se desactiva. Desde el constructor, «Añadir
desde un banco» copia preguntas elegidas en la sección (renombra la clave si choca).

### 10.7 Generar desde norma

`POST /formularios/desde-norma` (`app/services/formularios/desde_norma.py`): borrador con una pregunta por
control común con correspondencia en la norma (o solo los aplicables de un programa, `programa_id`, según su
declaración de aplicabilidad), en secciones por dominio. Reutiliza el catálogo de Certificaciones de la empresa
(no lo copia): texto = identificador del control + título (redacción propia, nunca el texto de la norma), ayuda =
descripción, `control_clave_comun` enlazado, clasificación NC menor, tipo `ok_nok_na`/`si_no_na`/`escala` y
evidencia a elegir. Inglés y chino del catálogo de traducción de Certificaciones cuando el control sigue como la
semilla; los títulos de sección, de `app/data/formularios/dominios_de_norma.yaml` (los mismos textos que
`cert.dominio_*` de la interfaz; un test comprueba que coinciden y que no falta ningún dominio). **Sin IA y sin
salir de la aplicación.** Norma desconocida: 404; sin controles: 422 `frm_norma_sin_controles`.

**Biblioteca editable (30-11-2026, [CERTIFICACIONES.md](CERTIFICACIONES.md) §3.1.1):** como la biblioteca de
Certificaciones ya se edita en pantalla, aquí entran también los **marcos y controles propios** de la empresa, y
nunca los desactivados: `GET /formularios/normas` lista solo los marcos activos, con `controles` = controles
**activos** que lo cubren y `propio` (marco creado por la empresa); generar desde un marco desactivado es 404 (como
uno desconocido) y los controles desactivados no dan pregunta (si no queda ninguno, 422 `frm_norma_sin_controles`).
Un dominio propio sin título en `dominios_de_norma.yaml` sale con su clave como título de sección.

### 10.8 Traducción de los formularios (es/en/zh)

`POST /versiones/{id}/traducir` (`app/services/formularios/traduccion.py`; reutiliza, no duplica): rellena en
el BORRADOR los textos que faltan en los idiomas de la versión desde el castellano (secciones, preguntas,
ayudas, opciones, nombre y descripción de la plantilla). Primero el **catálogo local** de Certificaciones
(`certificaciones/traduccion.py`, nada sale de la aplicación); después, solo si se pide (`usar_servicio`) y la
empresa lo tiene activo para el canal `editor`, el **servicio de traducción común**
(`app/services/traduccion/servicio.py`: Hub de IA u otro proveedor de la empresa, con glosario, caché, tope de
gasto y registro de uso). Devuelve por idioma cuántos vinieron del catálogo, del servicio y cuántos quedan.
Queda en borrador: lo revisa una persona y la validación de publicar exige los textos de cada idioma.

### 10.9 API (`app/api/v1/endpoints/formularios.py`, prefijo `/api/v1/formularios`)

Lectura (`auditorias.ver`): `GET /catalogo`, `/plantillas`, `/plantillas/{id}`, `/plantillas/{id}/exportar`,
`/normas`, `/versiones/{id}`, `/diferencias`, `/bancos`, `/bancos/{id}` y `POST /versiones/{id}/evaluar` (vista
previa: no guarda nada). Escritura (`auditorias.plantillas`): `POST /plantillas`, `PATCH` y `DELETE
/plantillas/{id}`, `POST /plantillas/{id}/retirar`, `/reactivar`, `/duplicar`, `/versiones`, `POST /importar`,
`POST /desde-norma`, `PUT` y `DELETE /versiones/{id}`, `POST /versiones/{id}/publicar` y `/traducir`,
`POST /bancos`, `PUT` y `DELETE /bancos/{id}`. **17 rutas de escritura con guarda**: `RUTAS_ESPERADAS` de
`tests/test_guardas_deniegan.py` pasa de 1497 a 1514 (contado leyendo el fichero, sin ejecutar). Capacidad en
literal en cada firma (la sonda la ve). Códigos de error `frm_*` en
`scripts/codemods/errores_con_codigo/auditorias.json` (es/en/zh, sincronizados).

### 10.10 GRC

- **Auditoría encadenada** (recurso `auditorias`, entidades `plantilla`, `version`, `banco`) de crear, editar,
  guardar (resumen y huella antes/después), publicar (`PUBLISH`, con huella y versión vigente anterior), nueva
  versión, descartar, retirar/reactivar, borrar, duplicar, exportar (`EXPORT`), importar y traducir
  (`TRANSLATE`).
- **Segregación** diseñador ≠ publicador, opcional por empresa (`disenador_no_publica`); en F2 se registra en
  `grc_sod_rules` con las demás reglas del módulo.
- **RGPD**: las plantillas son configuración de la empresa; la copia de una persona (`auditorias/rgpd.copia`)
  incluye ahora las plantillas que creó y las versiones que creó o publicó (`form_templates`). La autoría se
  conserva en la supresión como registro de cambios (art. 17.3.b); las claves ajenas a `users` son `SET NULL`.
- **Retención**: las plantillas no tienen plazo propio (son configuración y evidencia del sistema de gestión); lo
  que se retiene son las auditorías hechas con ellas (§6).
- **Multitenant**: todo por `organization_id` del usuario; fila de otra empresa = 404 (`comun.propio`); sin SQL a
  mano ni `sin_filtro_de_tenant` nuevos.

### 10.11 Tests (ejecutados en la prueba general del 01-12-2026)

`tests/test_formularios_f1.py`: paridad (todos los casos del fichero común), validación (ciclos, referencias,
formas, tipos, pesos, textos por idioma), normalizar, diferencias, ciclo completo por la API (crear, guardar,
no publicar con errores, publicar, congelada, nueva versión, diferencias, evaluar, auditoría encadenada),
inmutabilidad por el ORM, borrar/retirar/duplicar/exportar/importar, biblioteca sembrada, segregación,
capacidades (403) y aislamiento (404), bancos, generar desde norma y traducir, títulos de dominio iguales que la
interfaz, BPM, rutas y códigos de error. `frontend/src/lib/formularios/evaluar.test.ts`: los mismos casos.
Ajustados: `tests/test_bpm_catalogo_traducible.py` (53 lineales), `pages/bpm/catalogo/lineales.test.ts`,
`tests/test_guardas_deniegan.py` (1514).

### 10.12 Lo que no entra en F1

Lo que en F1 quedaba fuera ya está hecho: la imagen del estándar se sube desde el constructor (F2, §11.3;
`EditorDePregunta.tsx`, `POST /auditorias/imagenes`); las etiquetas de riesgo se editan en pantalla
(`EditorDePregunta.tsx`, `EtiquetasDeRiesgo`), y la IA para redactar o sugerir preguntas llegó en F7 (D11, §16;
`POST /auditorias/ia/preguntas`).

## 11. F2 — ejecución web, puntuación, hallazgos y acciones, informe, bandeja única, API y menú

**Hecha el 30-11-2026; probado en la prueba general del 01-12-2026** (tests escritos: `tests/test_auditorias_f2.py`; se ejecutan en la prueba
general). **Sin migración**: las tablas `aud_*` de la 225 bastan (respuestas, evidencias, hallazgos con destino,
acciones con clase, método, análisis y verificación diferida, firmas como documentos, bloqueo del auditor). Una sola
cabeza de Alembic: `228_documentos_f5` (del gestor documental, a la vez).

### 11.1 Menú «Auditorías» (D1) y pantallas

Grupo propio en el menú principal (`menuLateral.tsx`, `group_audits`): **Auditorías** (`/auditorias`) y
**Formularios de auditoría** (`/auditorias/formularios`, F1). Ruta y menú con `auditorias.ver`
(`permisos/navegacion.ts`); lo que se puede hacer dentro lo decide el servidor (`permisos` de la ficha).

| Pantalla | Pieza | Qué hace |
|---|---|---|
| `/auditorias` · Mi bandeja | `components/auditorias/Bandeja.tsx` | Lo pendiente de la persona (§11.5), con contadores por clase y filtro de origen. |
| `/auditorias` · Auditorías | `ListaDeAuditorias.tsx` | Lista con buscador y filtros (tipo, estado, semáforo, origen); **Nueva auditoría** (`auditorias.gestionar`): tipo, formulario publicado (o el del tipo), ámbito, auditor, auditado, fechas, idioma; avisa si el tipo exige independencia. |
| `/auditorias` · Hallazgos y acciones | `HallazgosYAcciones.tsx` | Los de los dos orígenes; acciones con método de causa, destino, corregir, cerrar, hecha y verificar. |
| `/auditorias` · Panel | `PanelDeAuditorias.tsx` | `auditorias.gestionar`: estados, semáforos, nota media, vencidas, hallazgos abiertos por clasificación, acciones abiertas/vencidas, eficacia. |
| `/auditorias/:id` | `pages/auditorias/AuditoriaPage.tsx` + `Ejecutor.tsx` + `Firma.tsx` | Cabecera, empezar, responder, evidencias, firmas, enviar, revisar (hallazgos propuestos), cerrar con conclusión, anular, informe PDF, hallazgos y acciones. |

Solo kit (`Page`, `Tabs`, `Tabla`, `Card`, `KpiCard`, `StatusBadge`, `Modal` + `PieDeModal`, `Aviso`,
`Segmentado`, `Select`/`SelectRico`, `DateInput`, `EnlaceBoton`, `EmptyState`, `Cargando`); CSS propio solo de
rejilla con tokens (`Auditorias.css`). `kit_pendientes.mjs --comprobar`: ningún incumplimiento nuevo (cuotas sin
tocar). Textos es/en/zh en el módulo `aud` (205 claves), `frm.imagen_*`, `frm.etiquetas_riesgo*`,
`frm.evidencia_video` y `nav.group_audits`, `nav.auditorias`, `nav.auditorias_formularios`.

### 11.2 Ejecución con la evaluación común (sin una tercera lógica)

`app/services/auditorias/ejecucion.py`. Ciclo `planificada → asignada → en_curso → enviada → en_revision → cerrada`
(+ `anulada`):

- **Crear** con una versión **publicada** (la vigente de la plantilla elegida o la del tipo, `aud_tipos.plantilla_clave`;
  un borrador da 409 `aud_version_no_publicada`). El auditado por defecto es el responsable del ámbito.
- **Empezar**: un auditor por auditoría (`bloqueada_por`; si la tiene otro, 409 `aud_bloqueada`). Sin auditor
  asignado, quien gestiona la toma.
- **Responder** (`PUT /{id}/respuestas`): lotes con `clave_idempotencia` (un reintento no duplica). El servidor
  **vuelve a evaluar siempre** con `formularios/evaluar.py` y guarda puntos y falla por respuesta y nota y semáforo
  (umbrales del tipo). El ejecutor web (`Ejecutor.tsx`) evalúa al momento con `lib/formularios/evaluar.ts` (la gemela)
  y con la misma pieza de pregunta que la vista previa (`components/formularios/CampoDePregunta.tsx`, extraída de
  `VistaPrevia.tsx`); si el servidor da otra nota o semáforo con el mismo lote, avisa.
- **Enviar**: completa (obligatorias, valores y evidencias; si no, 422 `aud_incompleta`), firma del auditor si la
  empresa la exige (`firma_exigida`). Huella SHA-256 de las respuestas en la auditoría encadenada.
- **Cambio tras enviar**: solo quien la hizo y con motivo (422 `aud_motivo_obligatorio`); la fila queda
  `cambiada_tras_envio` y el cambio (antes/después) en `UPDATE_AFTER_SUBMIT`.
- **Revisar** (`auditorias.gestionar`): los hallazgos propuestos de cada respuesta que falla pasan a hallazgos
  (quien revisa acepta o cambia la clasificación, que debe estar entre las del tipo). «Corregido en el sitio» nace
  corregido (LPA). Idempotente por respuesta.
- **Cerrar** con conclusión: nunca favorable con NC mayor abierta (409 `aud_nc_mayor_abierta`); firma del auditado
  si el tipo la exige (409 `aud_falta_firma_auditado`). **Anular** con motivo.
- **Ubicación (D8)**: al empezar/enviar y en las fotos, solo si el tipo la exige **y** la empresa la permite; si no,
  ni se guarda.
- **Códigos** `AUD-`, `HAL-`, `PRA-`, `PLA-` por la **numeración común** (`numbering.siguiente_codigo`,
  docs/NUMERACION.md): la secuencia arranca en el mayor usado por la empresa en toda la tabla (los dos orígenes) y
  salta los ocupados (antes `count()+1`). Fuera la excepción de `tests/test_duplicados_bloques_1_y_2.py`.

### 11.3 Evidencias, firmas e imagen del estándar (Documentos)

`auditorias/evidencias.py`: cada fichero es un **documento** del gestor documental (mismo almacenamiento y misma
validación que `/documents/upload`, perfil `CHANNEL`, sin SVG; huella; versiones; retención y bloqueo legal), con
la clasificación de la empresa y, para fotos, vídeos y firmas (dato personal), como mínimo `confidencial` (ajuste
`AUDITORIAS_CLASIFICACION_EVIDENCIAS`), que lleva la marca de agua del gestor. Límites de la empresa: fotos por
respuesta (`fotos_max`) y tamaño (`foto_max_kb`). Se sirven por `/auditorias/evidencias/{id}/contenido` con la
visibilidad de la auditoría (la consulta queda registrada). Quitar una evidencia (en curso) archiva el documento.
**Firma** manuscrita en pantalla (lienzo → PNG) del auditor (antes de enviar) y del auditado (hasta el cierre).
**Imagen del estándar** (pendiente de F1): se sube desde el constructor (`POST /auditorias/imagenes`,
`auditorias.plantillas`) y se ve en el constructor, la vista previa y el ejecutor (`/auditorias/imagenes/{doc}`, solo
si una pregunta de la empresa la usa). Las **etiquetas de riesgo** se editan ya en el panel de la pregunta.

### 11.4 Hallazgos y acciones (BPM `audit_nonconformity_capa`)

`auditorias/hallazgos.py` generaliza lo de Certificaciones sin duplicarlo:

- **Acción** = clase (`contencion/correctiva/preventiva/mejora`) + método (D10: `simple`, `cinco_porques`,
  `ishikawa` —6M—, `ocho_d` —D2 y D4 obligatorias—; `a3` da 422 `aud_metodo_no_disponible`) con su análisis
  validado; la causa en texto se deriva del análisis. **Nace como TAREA** del gestor de tareas de siempre (proyecto de
  `aud_configuracion.proyecto_acciones_id`, el proyecto al que apunta el ámbito o el del programa de certificación);
  responsable, plazo y estado se reflejan en la tarea (hecha → `done`).
- **Verificación de eficacia diferida**: al hacerse, `verificar_el` = hoy + `dias_verificacion_eficacia` (correctivas
  y preventivas); antes, 409 `aud_verificacion_antes_de_plazo`. Los días (0–365) se cambian en «Reglas de la empresa».
- **Destino (D12)**: `riesgo` (enlaza un riesgo de la empresa o lo crea en el registro de riesgos del proyecto con
  `risk_service.create_risk`) o `mejora` (enlaza o crea una lección aprendida con `lecciones.crear`).
- **Filas de Certificaciones**: corregir, cerrar, acciones, hecha y verificar van por la **fachada de Certificaciones**
  (mismas reglas, una sola lógica por origen hasta F6) y exigen además `certificaciones.auditar`.

- **Fichas (17-12-2026, PENDIENTE 88)**: la auditoría se edita mientras está planificada (título, ámbito, auditor,
  auditado, responsable, fechas, idioma); el hallazgo, hasta cerrarse, y la acción, hasta verificarse, con su análisis de
  causa completo. Después se leen: ya son registro. Cada `UPDATE` lleva el antes y el después.

### 11.5 Bandeja única y panel

`auditorias/bandeja.py` (`GET /auditorias/bandeja`): sobre las clases base, así que salen **los dos orígenes** (módulo
y Certificaciones): `ejecutar` (asignadas sin enviar; en Certificaciones, las que se llevan), `firmar` (auditado,
si el tipo lo pide), `revisar` (enviadas que se llevan, si no se ejecutaron y el tipo exige independencia),
`corregir` (hallazgos de auditorías donde se es auditado), `cerrar_hallazgo`, `hacer` (acciones a cargo) y
`verificar` (hechas con el plazo cumplido, de auditorías que se llevan o acciones que se crearon). Cada elemento trae
su enlace (la ficha o la pestaña de Certificaciones) y si está vencido. La lista y el panel (`ejecucion.listar`,
`ejecucion.panel`) también son de los dos orígenes; sin `auditorias.gestionar`, solo las auditorías en las que se
participa (auditor, equipo, responsable, auditado, creador).

### 11.6 Informe PDF

`auditorias/informe.py` (`GET /auditorias/{id}/informe?idioma=`): **exportador único**
(`analitica/salida/exportar.exportar("pdf", …)`, el PDF tabular común) con la **marca de la empresa**
(`marca_de_organizacion`): datos (tipo, estado, auditor, auditado, ámbito, fechas, versión y huella del formulario,
firmas), resumen (nota, semáforo, conclusión, respondidas, hallazgos, acciones abiertas, huella de las respuestas) y
una fila por pregunta visible con su hallazgo. Textos `aud.pdf.*` (es/en/zh, `textos_de_salida_auditorias.py`).
Evento `exportar.auditoria` en el registro encadenado (sin las respuestas).

### 11.7 SoD del módulo (D14) en `grc_sod_rules`

Cinco reglas nuevas (módulo `auditorias`, en `grc_sod.DEFAULT_SOD_RULES`; las empresas con reglas ya sembradas las
reciben **una vez**, marca `grc.sod.reglas_auditorias_2026_11`), con descripción `sod.auditorias_*` en el idioma de
la empresa. `auditorias/comun.exigir_segregacion` / `denegar_por_sod` deshacen lo intentado, registran la infracción
en `grc_sod_violations` (con la persona que acumularía las funciones) y en la auditoría encadenada (`SOD_BLOCKED`) y
responden 403:

| Regla (A ↔ B) | Código | Cuándo |
|---|---|---|
| `ser_auditado` ↔ `auditar` | `aud_sod_auditor_es_auditado` | Tipo con independencia: auditor o alguien del equipo = auditado (crear, asignar, empezar). |
| `ejecutar` ↔ `cerrar` | `aud_sod_ejecutor_no_cierra` | Tipo con independencia: quien la ejecutó la revisa o la cierra. |
| `corregir` ↔ `cerrar_hallazgo` | `aud_sod_corrector_no_cierra` | Quien corrigió el hallazgo o hizo alguna de sus acciones lo cierra. |
| `hacer_accion` ↔ `verificar` | `aud_sod_ejecutor_no_verifica` | Quien hizo la acción verifica su eficacia. |
| `disenar` ↔ `publicar` | `frm_sod_publicar` | Si la empresa lo pide, quien diseñó la versión la publica (F1; ahora también registrada). |

Ninguna lleva `aprobar` en el lado B (no son de autoaprobación y no se cruzan con `regla_de_autoaprobacion`).

### 11.8 API (`app/api/v1/endpoints/auditorias.py`, prefijo `/api/v1/auditorias`)

Lectura (`auditorias.ver`): `GET /bandeja`, `/catalogo`, la lista, `/hallazgos`, `/acciones`,
`/evidencias/{id}/contenido`, `/imagenes/{document_id}`, `/{id}`, `/{id}/informe`; `GET /panel` con
`auditorias.gestionar`. Escritura: con `auditorias.gestionar` `POST` (crear), `PATCH /{id}`, `POST /{id}/revisar`,
`/hallazgos`, `/cerrar`, `/anular`, `PATCH /hallazgos/{id}`, `POST /hallazgos/{id}/cerrar`, `/destino`, `/acciones`,
`POST /acciones/{id}/verificar`; con `auditorias.ejecutar` `POST /{id}/empezar`, `PUT /{id}/respuestas`,
`POST /{id}/evidencias`, `/firmas`, `/enviar`, `DELETE /evidencias/{id}`, `POST /hallazgos/{id}/corregido`,
`PATCH /acciones/{id}`, `POST /acciones/{id}/hecha`; con `auditorias.plantillas` `POST /imagenes`. **21 rutas de
escritura con guarda**: `RUTAS_ESPERADAS` 1514 → **1535** (contado leyendo el fichero, sin ejecutar). Sondas de
capacidad: `auditorias.ver` → `GET /auditorias/bandeja` y `auditorias.gestionar` → `GET /auditorias/panel` (las dos
estrictas; sin empresa, la bandeja y el panel devuelven vacío). Registro ABAC (`app/core/abac_registry.py`):
`/api/v1/auditorias` y, de paso, `/api/v1/certificaciones`, que faltaba. Códigos de error `aud_*` (33 nuevos,
es/en/zh) en `scripts/codemods/errores_con_codigo/auditorias.json` con `--sincronizar`.

### 11.9 GRC, RGPD, retención y BPM

- **Auditoría encadenada** (recurso `auditorias`): `CREATE`, `ASSIGN`/`UPDATE`, `START`, `UPDATE_AFTER_SUBMIT` (con
  motivo y antes/después), `SUBMIT` (huella), `REVIEW`, `CLOSE`, `CANCEL`, `SIGN`, evidencias (`CREATE`, `VIEW`,
  `DELETE`), hallazgos (`CREATE`, `UPDATE`, `CORRECT`, `CLOSE`, `ROUTE`), acciones (`CREATE`, `UPDATE`, `DONE`,
  `VERIFY`), `SOD_BLOCKED` y `EXPORT` del informe.
- **RGPD**: fotos, vídeos, firmas y ubicación son dato personal (aviso en el ejecutor y en la firma; clasificación
  mínima confidencial; ubicación solo si el tipo la exige). La copia (`auditorias/rgpd.copia`) incluye también las
  auditorías que la persona creó, los hallazgos que registró y las acciones que creó; las firmas van con sus
  evidencias. La supresión no cambia (quita la ubicación; lo auditado, las fotos y las firmas se conservan como
  registro, art. 17.3.b/e) y respeta el bloqueo legal.
- **Retención**: sin cambios; evidencias y firmas entran en `auditoria_evidencias` (F0) y sus documentos heredan la
  del gestor documental.
- **BPM**: `audit_execution` y `audit_nonconformity_capa` reescritos para reflejar lo hecho (8 pasos cada uno;
  es/en/zh; el catálogo no cambia de número: 67 sembrados, 53 lineales).

### 11.10 Tests (ejecutados en la prueba general del 01-12-2026)

`tests/test_auditorias_f2.py`: ciclo completo por la API (crear, empezar, incompleta 422, responder idempotente con
la evaluación común, enviar, cambio tras envío con motivo, revisar, NC mayor no favorable, acción con 5 porqués,
A3/análisis mal formados 422, hecha, verificar, corregir, cerrar hallazgo, cerrar); la acción nace como tarea y la
sigue y la verificación diferida (409); SoD con la infracción registrada (independencia por tipo; 5S sin ella; quien
hace no verifica; quien corrige no cierra); reglas SoD sembradas con texto; bandeja con los dos orígenes, lista mixta
y 409 en una de Certificaciones; panel e informe PDF (con `EXPORT`); evidencia y firma en Documentos clasificadas;
capacidades (403) y aislamiento (404); rutas y ABAC; BPM, textos y códigos; pantallas, menú y traducciones;
numeración común (un código usado se salta). Ajustados `tests/test_guardas_deniegan.py` (1535) y
`tests/test_duplicados_bloques_1_y_2.py` (sin la excepción de `auditorias/datos.py`).

### 11.11 Lo que no entra en F2

La planificación recurrente (planes RRULE, calendario, LPA por niveles con banco aleatorio, vencidas, escalado) es
F3; el trabajo sin conexión en el móvil (cola Dexie, anotar la foto), F4; externos que ejecutan y portales, F5;
vistas y métricas certificadas y la retirada de los alias de Certificaciones (y de `AuditoriasCert.tsx` sobre la
bandeja), F6. La pregunta de tipo `firma` del formulario se guarda como evidencia `adjunto` (PNG) de la pregunta; las
firmas del auditor y del auditado de la auditoría son evidencias `firma`.

## 12. F3 — planificación recurrente, LPA y escalado

**Hecha el 30-11-2026; probado en la prueba general del 01-12-2026** (tests escritos: `tests/test_auditorias_f3.py`; ejecutados en la prueba general del 01-12-2026).
**Migración `231_auditorias_f3`** (padre `230_bitacoras_en_auditoria_comun`; después la 232 de otro bloque cuelga de
ella: una sola cabeza). Solo aditiva, autónoma (no importa `app.services` ni los modelos) e idempotente, válida desde
cero en PostgreSQL y SQLite:

| Tabla | Columnas nuevas | Para qué |
|---|---|---|
| `aud_planes` | `banco_clave`, `banco_preguntas`, `banco_seleccion`, `rotacion_indice`, `ultima_generacion` | Banco LPA por ejecución y puntero de la rotación de auditores. |
| `aud_auditorias` | `preguntas_banco` (JSON), `clave_plan` + único `uq_aud_auditorias_org_clave_plan`, `aviso_previo_en` | Copia congelada de las preguntas del banco; una auditoría por ocurrencia (`<plan>:<fecha>:<ámbito>`) aunque planifiquen dos procesos; el aviso previo sale una vez. |
| `aud_escalados` | `detalle` (JSON) + único `uq_aud_escalados_org_regla_objeto` (empresa, regla, entidad, id) | Cada regla escala cada objeto una sola vez. |
| `aud_configuracion` | `planificador_activo`, `escalado_activo` | Interruptores por empresa. |

`tests/test_auditorias_f0.py` compara la 225 con los modelos descontando estas columnas (la 225 sigue congelada).

### 12.1 Servicios (`app/services/auditorias/`)

| Servicio | Hace |
|---|---|
| `recurrencia.py` | RRULE con `dateutil.rrule` (ya dependencia; **no había** intérprete de RRULE en el repo: las tareas recurrentes usan su tabla `daily/weekly/monthly/custom`). Subconjunto `FREQ` (DAILY, WEEKLY, MONTHLY, YEARLY), `INTERVAL`, `BYDAY`, `BYMONTHDAY`, `BYMONTH`, `BYSETPOS`, `COUNT`, `UNTIL` (fecha); lo demás, 422 `aud_rrule_no_valida`. |
| `planificacion.py` | Programas, planes, asignación, generación, aviso previo, calendario, cumplimiento e interruptores. |
| `lpa.py` | Niveles LPA, selección de preguntas del banco por ejecución, sección del banco en la definición y cobertura por capa. |
| `escalado.py` | Semilla, reglas, evaluación periódica, registro, avisos, BPM y resolución. |
| `planificador.py` | Trabajos de fondo por empresa (`planificar`, `escalar`). |

### 12.2 Programas y planes (BPM `audit_program`)

- **Programa** (`aud_programas`, ISO 19011): `borrador → aprobado → en_curso → cerrado` (y `aprobado → borrador`);
  aprobar guarda quién y cuándo (`APPROVE` encadenado). Sus planes **solo generan** con el programa aprobado o en
  curso; al generar la primera auditoría pasa a `en_curso`. Código `PRA-` por la numeración común.
- **Plan** (`aud_planes`): nombre, tipo de la empresa, plantilla (o la del tipo), programa, ámbitos del árbol, RRULE
  (sin regla, la `frecuencia` de su nivel LPA; sin ninguna, 422 `aud_plan_sin_recurrencia`), `ventana_dias`,
  `aviso_dias`, `antelacion_dias` (todo por plan, nada fijo), nivel LPA, auditores, estrategia y banco. Código `PLA-`.
  DTSTART de la regla: 1 de enero del año del programa o el día de alta del plan (usa `BYDAY`/`BYMONTHDAY`/`BYMONTH`
  para fijar el día). Borrar un plan con auditorías lo **desactiva** (las auditorías se conservan).
- **Asignación** (`elegir_auditor`): candidatos = auditores del plan o, en LPA sin auditores, las personas activas
  del rol del nivel. Se excluyen las **ausencias aprobadas** de ese día (`absences`) y quien está fuera
  (`away_from/away_until`) y, si el tipo exige **independencia (D14)**, el responsable del ámbito (auditado).
  `fija` = el primero libre; `rotacion` = el siguiente al puntero del plan (salta a los excluidos y avanza);
  `aleatoria`; `por_carga` = el que menos auditorías abiertas tiene. Sin candidato libre, la auditoría nace
  `planificada` sin auditor (sale en el informe de la generación como `sin_auditor`).
- **Generación** (`generar_plan`): ocurrencias desde `generado_hasta + 1` (u hoy) hasta hoy + antelación; una
  auditoría por ocurrencia y ámbito (o una sin ámbito) con la versión publicada vigente, fecha prevista, ventana,
  auditado = responsable del ámbito, responsable = el del programa (o quien creó el plan), nivel LPA y, si hay banco,
  sus preguntas. Cada inserción va en un punto de guardado: si otro proceso creó la misma ocurrencia, el único
  `clave_plan` lo para y se salta. `CREATE` encadenado (actor «sistema» desde la tarea) y aviso `asignada`.
- **Aviso previo** (`avisos_previos`): `aviso_dias` antes de la fecha prevista, al auditor, una vez
  (`aviso_previo_en`), aviso `aud.aviso.aviso_previo`.

### 12.3 Calendario y cumplimiento

- **Calendario** (`GET /auditorias/calendario?desde&hasta&tipo&ambito_id&auditor_id&nivel_lpa&plan_id&programa_id`,
  rango ≤ 400 días): auditorías con fecha prevista en el rango (sin `gestionar`, solo aquellas en las que se
  participa) y, para quien gestiona, las **ocurrencias aún no generadas** de los planes activos (`virtual`). En
  pantalla, la rejilla común persona × día (`RejillaPersonaDia`, `NavegadorDeMes`) con el día pulsado en una tabla.
- **Cumplimiento** (`GET /auditorias/cumplimiento?desde&hasta&agrupar=plan|programa|tipo|nivel_lpa`): por auditoría
  del módulo no anulada, `a_tiempo` (enviada dentro de la ventana), `tarde`, `vencida` (sin hacer con la ventana
  pasada) o `pendiente`; cumplimiento = a tiempo / (a tiempo + tarde + vencidas).

### 12.4 LPA (BPM `layered_process_audit`)

- **Niveles** (`aud_niveles_lpa`): CRUD con `auditorias.administrar`; nombres es/en/zh obligatorios, `frecuencia`
  RRULE validada, `escala_a_nivel`; borrar uno con planes o auditorías es 409 `aud_nivel_en_uso` (se desactiva).
  Si la empresa no tiene niveles, se siembran al listarlos.
- **Banco por ejecución** (`lpa.seleccionar_preguntas`): `banco_preguntas` preguntas del banco (`frm_bancos`) que
  apliquen al nivel del plan; `aleatoria` (muestra y orden al azar en cada auditoría) o `rotativa` (bloques
  consecutivos según las auditorías ya generadas del plan). Se **copian** en `aud_auditorias.preguntas_banco`
  (`{banco, titulos, seleccion, preguntas}`), sin lógica, renombrando la clave si choca con una del formulario.
  `ejecucion.definicion` las añade como **una sección más** (`banco_lpa`, título = nombre del banco) y las evalúa la
  misma lógica común (`formularios/evaluar.py` y su gemela TS): sin tercera lógica; cambiar el banco no altera
  auditorías hechas.
- **Cobertura por capa** (`GET /auditorias/lpa/cobertura`): por nivel, cumplimiento del plan, ámbitos cubiertos (de
  los de sus planes), respuestas, NOK, % NOK y **NOK repetidos** (misma pregunta fallada en dos o más auditorías del
  mismo ámbito en el rango).

### 12.5 Escalado (BPM `lpa_escalation`; D9 medido)

**D9 medido:** el motor de políticas común decide sobre una entidad cuando su dominio la evalúa; no barre en el
tiempo, no lleva la cuenta de a quién se escaló ni sube de nivel. Las automatizaciones disparan sobre proyectos y
tareas. Ninguno cubre las cuatro condiciones: van **reglas propias** (`aud_reglas_escalado`, ya en la 225) y se
reutiliza lo común: avisos (`notifications.notify_user`, en el idioma de quien recibe), motor BPM
(`bpmn_engine.iniciar`) y registro encadenado.

| Evento | Qué | `tras_horas` cuenta desde |
|---|---|---|
| `auditoria_vencida` | planificada, asignada o en curso con la ventana (o la fecha prevista) pasada | fin del día límite |
| `accion_vencida` | acción abierta o en curso con el plazo pasado | fin del día del plazo |
| `nc_mayor` | hallazgo `nc_mayor` sin cerrar | su alta |
| `nota_roja` | enviada, en revisión o cerrada con semáforo rojo (o nota ≤ `condicion.nota_max`) | su envío |

- `condicion` opcional: `tipos`, `familias`, `nota_max`. Destino: `responsable` (de la auditoría; en una acción, su
  responsable), `auditado`, `nivel_superior` (responsable del ámbito padre; si no, las personas del rol del nivel LPA
  al que escala el de la auditoría; si no, el responsable), `rol` o `usuario` (`destino_valor`). Hasta 20 personas.
- **Una vez por regla y objeto** (único de la 231): varias reglas del mismo evento con distintas horas hacen los
  niveles (sembradas: vencida 24 h → responsable y 72 h → nivel superior con BPM; acción vencida → responsable;
  NC mayor → auditado; nota roja → nivel superior con BPM; `app/data/auditorias/reglas_escalado.yaml`, es/en/zh, se
  siembran al arrancar con el catálogo y solo las que faltan por clave).
- Aviso `aud.aviso.escalado_<evento>` a cada destinatario; `ESCALATE` encadenado (actor «sistema»); si la regla lleva
  `proceso_bpm` y la empresa tiene ese proceso **propio y publicado**, se abre una instancia (clave de negocio = el
  código; su fallo no deshace el escalado); si no, la clave queda en el detalle.
- **Resolución**: cuando el objeto deja de cumplir su regla activa (se hizo, se cerró, se verificó) el escalado queda
  `resuelto_en` (`RESOLVE` encadenado); también a mano (`POST /escalados/{id}/resolver`).
- Reglas: CRUD con `auditorias.administrar` (`clave` única, 409 `aud_regla_repetida`; borrar una que ya escaló la
  desactiva). Registro con `auditorias.gestionar`.

### 12.6 Tareas programadas (planificador común; docs/WORKER_TASKS.md)

| Clave beat | Tarea | Cadencia | Qué |
|---|---|---|---|
| `auditorias-planificar` | `auditorias_planificar` | diaria 06:15 | `planificador.planificar` por empresa: genera los planes activos (un plan que falla no para a los demás) y manda los avisos previos. |
| `auditorias-escalar` | `auditorias_escalar` | cada hora :25 | `planificador.escalar` por empresa: `escalado.evaluar`. |

Forma «por organización» (`_por_organizacion` → `en_cada_organizacion`, con `con_empresa`); con Celery beat en
producción o replicadas por APScheduler sin Redis (`_replicar_celery_beat`). Nada de hilos en la API. Interruptores
por empresa (`planificador_activo`, `escalado_activo`). Sin `segundo_plano.encolar` («Generar ahora» es acotado y va
en la petición): la lista blanca no cambia.

### 12.7 API (`app/api/v1/endpoints/auditorias_planificacion.py`, montado dentro de `/api/v1/auditorias`)

Se incluye **al principio** del router de `auditorias.py` para que `/{auditoria_id}` no capture `/programas`,
`/planes`… Lectura (`auditorias.ver`): `GET /programas`, `/programas/{id}`, `/planes`, `/planes/{id}`, `/calendario`,
`/cumplimiento`, `/niveles-lpa`, `/lpa/cobertura`; con `auditorias.gestionar`: `GET /reglas-escalado`, `/escalados`,
`/configuracion/planificacion`. Escritura con `auditorias.gestionar`: `POST /programas`, `PATCH /programas/{id}`,
`POST /programas/{id}/estado`, `POST /planes/previsualizar` (no guarda), `POST /planes`, `PATCH` y `DELETE
/planes/{id}`, `POST /planes/{id}/generar`, `POST /escalados/{id}/resolver`; con `auditorias.administrar`: `POST`,
`PATCH` y `DELETE /niveles-lpa[/{id}]`, `POST`, `PATCH` y `DELETE /reglas-escalado[/{id}]`, `PATCH
/configuracion/planificacion`, que desde el 15-12-2026 guarda también las **reglas de la empresa** (pestaña Escalado,
`ReglasDeLaEmpresa.tsx`): `dias_verificacion_eficacia` (0–365), `firma_exigida`, `independencia_por_defecto`,
`disenador_no_publica` y `proyecto_acciones_id` (de la empresa, o vacío). **16 rutas de escritura con guarda**: `RUTAS_ESPERADAS` 1544 → **1560** (contado
leyendo el fichero, sin ejecutar). Códigos nuevos (es/en/zh, `auditorias.json` + `--sincronizar`):
`aud_rrule_no_valida`, `aud_plan_sin_recurrencia`, `aud_plan_inactivo`, `aud_nivel_repetido`, `aud_nivel_en_uso`,
`aud_regla_repetida`; entidades `aud_programa`, `aud_plan`, `aud_nivel_lpa`, `aud_regla_escalado`, `aud_escalado`.

### 12.8 Pantallas, GRC y BPM

- **Pantallas** (pestañas de `/auditorias`, solo kit): **Planificación** (`components/auditorias/Planificacion.tsx`:
  Programas, Planes con editor de recurrencia y «Ver fechas», Calendario con `RejillaPersonaDia`, Cumplimiento con
  `KpiCard` y `Tabla`), **LPA** (`Lpa.tsx`: niveles y cobertura) y **Escalado** (`Escalado.tsx`, con
  `auditorias.gestionar`: interruptores, reglas y registro). Cliente `services/api/auditoriasPlanificacion.ts`.
  Textos `aud.pl_*`, `aud.lpa_*`, `aud.esc_*` (es/en/zh, 174 claves). `eslint` y `kit_pendientes.mjs --comprobar` sin
  incumplimientos nuevos (cuotas sin tocar).
- **GRC**: auditoría encadenada de programas (`CREATE`, `UPDATE`, `APPROVE`, `CLOSE`), planes (`CREATE`, `UPDATE`,
  `DELETE`, `GENERATE`), niveles, reglas, configuración, auditorías generadas (`CREATE`, actor «sistema» desde la
  tarea), `ESCALATE` y `RESOLVE`. **Retención** `auditoria_escalados` (resueltos, desde la resolución; bloqueo por
  escalado, regla, objeto o destinatario; texto `retencion_tipo_auditoria_escalados`). **RGPD**: la copia incluye los
  escalados recibidos (`audit_escalations`), los planes donde es auditor o que creó (`audit_plans`) y los programas
  (`audit_programmes`); la supresión le quita de los auditores de los planes (no recibe auditorías nuevas) y conserva
  el registro de escalados como registro de la empresa. **Multitenant**: todo filtra por la empresa; fila ajena = 404.
- **BPM** (catálogo, es/en/zh en `pages/bpm/catalogo/textosLineales`): `audit_program` (8 pasos),
  `layered_process_audit` (7) y `lpa_escalation` (7); 58 lineales (`tests/test_bpm_catalogo_traducible.py`,
  `lineales.test.ts`, que además cuenta ahora los 2 de F5 del gestor que faltaban en `sin.length + N`).

**Ámbitos (17-12-2026, PENDIENTE 88).** `PATCH /auditorias/ambitos/{id}` admite `padre_id`: recoloca lo que cuelga y
rechaza ciclos (422). Ámbitos, escalado y LPA se ven en solo lectura sin `auditorias.administrar`. Los recuentos del panel
abren la lista filtrada.

### 12.9 Tests (ejecutados en la prueba general del 01-12-2026)

`tests/test_auditorias_f3.py`: RRULE (normalizar, rechazar, ocurrencias; frecuencias sembradas válidas), programa
borrador que no genera y aprobado que sí, generación idempotente con rotación e independencia (el responsable del
ámbito nunca audita), único de la clave de ocurrencia, ausencia aprobada saltada, 422 sin recurrencia o con RRULE
mala, previsualizar, borrar/desactivar plan, calendario (con previstas; sin ellas sin `gestionar`) y cumplimiento,
LPA con banco al azar (copia, sección en la ficha, evaluación común, cambiar el banco no altera la copia) y rotativo,
niveles (CRUD, 409, 403) y cobertura, reglas sembradas y editables (403, 409, 422), escalado de vencida una vez por
regla, avisos y registro, resolución, interruptor y horas, NC mayor y nota roja, capacidades y aislamiento, RGPD,
retención, migración 231 (encadenada, únicos, sube/baja en SQLite, autónoma), tareas del worker y su doc, BPM,
códigos, avisos, textos y pantallas.

### 12.10 Lo que no entra en F3

La SoD «quien propone el programa no lo aprueba» no se añade (no la pide ninguna decisión; se puede sumar como
regla en `grc_sod_rules`). Arrastrar para reprogramar en el calendario y la vista semana: no (se edita la auditoría).
Ausencias por horas o turnos no se miran (solo ausencias aprobadas de días y `away_*`). Métricas certificadas del
cumplimiento del plan y de LPA: F6 (sobre estas mismas definiciones). **Hecho en F6 (30-11-2026):** la SoD del programa, el arrastre y la vista semana (§15.4) y las métricas (§15.1).

## 13. F4 — móvil sin conexión (PWA, D7)

**Hecha el 30-11-2026; probado en la prueba general del 01-12-2026** (tests escritos: `tests/test_auditorias_f4.py` y
`frontend/src/lib/auditorias/almacenSinConexion.test.ts`; ejecutados en la prueba general del 01-12-2026). **Migración
`234_auditorias_f4`** (padre `233_citas_de_nexusassist`; una sola cabeza), solo aditiva, autónoma (no importa
`app.services` ni los modelos) e idempotente, válida desde cero en PostgreSQL y SQLite:

| Tabla | Qué añade | Para qué |
|---|---|---|
| `aud_configuracion` | `dias_copia_local` (7), `dias_descarga` (7) | Caducidad de la copia del dispositivo y días por delante que se ofrecen para descargar, por empresa. |
| `aud_copias_sin_conexion` (nueva) | `organization_id` NOT NULL (RLS desde los modelos), auditoría, `clave` (único por empresa), persona, dispositivo, motivo, estado de la auditoría y quién la tenía al recibirla, respuestas y evidencias (JSON; ficheros en Documentos), capturado desde/hasta, recibida, estado `pendiente/aplicada/descartada`, quién y cuándo la resolvió y por qué | Lo hecho sin conexión que no se pudo aplicar al sincronizar: se guarda tal cual para resolverlo a mano. |

`tests/test_auditorias_f0.py` descuenta también estas columnas al comparar la 225 con los modelos; la tabla nueva
va en `TABLAS_F4` (la 225 sigue congelada con sus 20).

**Medido antes de hacerlo (lo que ya había y se reutiliza, sin duplicar):** la PWA (`public/manifest.json`,
`public/sw.js` registrado en `main.tsx`), el estado de red con `useOnlineStatus` (fuente única), la pauta de
«Mi cuaderno» sin conexión (`components/cuaderno/colaOffline.ts`: base Dexie por empresa y persona, cola, copia en
conflicto), la limpieza al salir (`AuthContext.limpiarDatosDeSesion`) y al cambiar de empresa
(`utils/limpiezaDeSesion.limpiarAlCambiarDeEmpresa`), el indicador `OfflineIndicator`, la evaluación común
(`lib/formularios/evaluar.ts`), `CampoDePregunta` y `Firma` del ejecutor web y las rutas de F2. No había cifrado en
el dispositivo (ninguna cola lo usaba) ni aviso de instalación (`beforeinstallprompt`).

### 13.1 Flujo

1. **Para llevar** (`GET /auditorias/sin-conexion`, `auditorias.ver`): las auditorías del módulo que la persona
   puede ejecutar (auditor, equipo o quien la tiene en curso; sin auditor, quien gestiona), planificadas, asignadas
   o en curso por ella, con fecha prevista hasta hoy + `dias_descarga`; y la política de la copia local.
2. **Descargar** (`GET /auditorias/{id}/sin-conexion`, `auditorias.ejecutar`): el **paquete** con la definición
   CONGELADA de la versión (`ejecucion.definicion`, con la sección de preguntas LPA copiadas de F3), opciones de la
   evaluación (umbrales del tipo, nivel LPA), **ámbito mínimo** (nombre, código, nivel, ruta por nombres y QR; ni
   responsables ni enlaces), respuestas y evidencias ya hechas, si hay firma del auditor, imágenes del estándar que
   usa, ubicación permitida (D8: tipo **y** empresa) y la política (límites de fotos, firma exigida, caducidad,
   borrar al salir). Lleva `organization_id`, `user_id` y `caduca_en`. Queda en la auditoría encadenada
   (`DOWNLOAD_OFFLINE`, con el dispositivo). Otra persona (aunque gestione) recibe 403; otra empresa, 404.
3. **Trabajar** en `/auditorias/:id/movil` (con o sin red): todo se guarda primero en el dispositivo y se sube por
   la cola.
4. **Sincronizar** al volver la red (al montar, en el evento `online`, al pulsar «Sincronizar ahora» y desde el
   indicador de red): por las **rutas de siempre de F2**, en el orden en que se hizo (`empezar`, `evidencias`,
   `respuestas`, `firmas`, `enviar`), con el bloque `sin_conexion` ({dispositivo, lote, capturado_desde,
   capturado_hasta}). **El servidor vuelve a evaluar siempre** (`formularios/evaluar.py`).
5. **Conflicto** → copia en el servidor para resolver (§13.4).

### 13.2 Cola local cifrada (`frontend/src/lib/auditorias/`)

- `almacenSinConexion.ts`: base Dexie **por persona y empresa** `contecflow_auditorias_<empresa>_<usuario>` (misma
  pauta que el cuaderno), que fija la sesión (`AuthContext` y el hook); fuera de sesión no hay base. Un paquete de
  otra empresa u otra persona se **rechaza** (`PaqueteAjeno`). Tablas: `meta` (clave, id del dispositivo, política),
  `paquetes` (con `caduca_en`), `trabajo` (estado local, respuestas, evidencias, firma, ids locales → del servidor),
  `cola` (operaciones en orden con su situación `pendiente/conflicto/error`) y `ficheros` (fotos, firmas, adjuntos e
  imágenes del estándar).
- `cifrado.ts`: **AES-GCM 256** con Web Crypto; clave generada en el navegador, **no extraíble**, guardada como
  `CryptoKey` en la propia base; IV aleatorio por registro. En claro solo quedan ids, fechas de caducidad y el tipo y
  la situación de cada operación. Protege frente a leer la base desde las herramientas del navegador, una copia del
  perfil u otra aplicación, y borrar la clave deja ilegible lo que quedara (borrado criptográfico); no protege frente
  a quien use la sesión abierta en el dispositivo (para eso: bloqueo del móvil, caducidad y borrado al salir). Sin Web
  Crypto (http sin TLS, modo privado sin IndexedDB) no se guarda nada y la pantalla lo dice. Si un navegador antiguo no
  guarda `CryptoKey` en IndexedDB, cae a una clave extraíble guardada como bytes (documentado en el fichero).
- `sincronizar.ts`: sube la cola (una sola vez a la vez). Idempotente: respuestas por `clave_idempotencia` (fijada
  al capturar), evidencias y firmas **por huella** (F4 lo añade en `evidencias.subir`/`firmar`), `empezar` por estado
  y `enviar` repetido con `sin_conexion` devuelve la ficha. Los ids locales de evidencias (`local:…`) se cambian por
  los del servidor antes de mandar las respuestas que los citan. Sin red (sin respuesta, 502–504 o el 503 del
  service worker) se para y se reintenta luego. Otro error (p. ej. 422 `aud_incompleta`) deja esa operación en
  `error` con su código, visible, y lo que va detrás en esa auditoría espera. Enviada y sin nada pendiente, la copia
  local se borra (minimización).
- `descargar.ts`: paquete + imágenes del estándar cifradas + `navigator.storage.persist()` (que iOS no borre la base
  de una PWA poco usada) + pide el código del ejecutor móvil para que el service worker lo guarde.
- `fotos.ts`: la foto se vuelve a dibujar como JPEG (lado ≤ 1600 px): **sin metadatos EXIF** (tampoco el GPS de la
  cámara) y dentro de `foto_max_kb` (baja la calidad si hace falta). La ubicación va aparte y solo si el paquete
  dice `ubicacion_permitida`.
- `hooks/useAuditoriasSinConexion.ts`: ámbito, purga de lo caducado y sincronización con avisos (`aud.sc_*`).
  `hooks/useOfflineSync.ts` cuenta también lo pendiente de auditorías (`pendingAudits`), lo sube al volver la red y
  `OfflineIndicator` lo muestra.

### 13.3 Caducidad y borrado

- Cada paquete caduca a los `dias_copia_local` días (1–90, por empresa): `purgarCaducadas` lo borra **todo** de esa
  auditoría, también lo pendiente (la seguridad manda; la fecha de caducidad se ve en la pantalla y en la lista).
- **Cerrar sesión** (`AuthContext.limpiarDatosDeSesion`) y **cambiar de empresa**
  (`limpiezaDeSesion.limpiarAlCambiarDeEmpresa`) llaman a `borrarAlSalir`: fuera siempre lo descargado (paquetes e
  imágenes); lo pendiente de subir se borra también (la base entera, clave incluida) si la empresa lo pide
  (`borrar_local_al_salir`, por defecto sí) **salvo que no haya red en ese momento**: entonces se conserva cifrado
  hasta que vuelva a entrar la misma persona en la misma empresa o caduque. Nunca se pierde trabajo por salir sin red.
- Nada de otra empresa: la base es por persona y empresa y el paquete se comprueba al guardarlo.

### 13.4 Conflictos: no se pierde nada (`aud_copias_sin_conexion`)

Si al sincronizar el servidor responde `409 aud_bloqueada` (otro auditor la tiene), `409 aud_estado_no_permite`
(cambió de estado), `403 aud_no_eres_el_auditor` (se la reasignaron y sigue en ella, p. ej. en el equipo) o
`404 no_encontrado` (se la reasignaron y ya no participa: no la ve), todo lo de esa auditoría queda en
`conflicto` y el dispositivo **deposita la copia** (`POST /auditorias/{id}/sin-conexion/copias`, idempotente por
`clave`; quien la descargó puede depositarla aunque ya no participe) y sube aparte los ficheros de sus evidencias
(`POST /auditorias/copias-sin-conexion/{id}/ficheros`, a Documentos con la clasificación de una evidencia:
confidencial como mínimo para fotos, vídeos y firmas). Solo cuando llega entera se borra del dispositivo; si no hay
red para depositarla, sigue en `conflicto` (visible) y se deposita en la siguiente. Aviso `aud.aviso.copia_sin_conexion`
al responsable de la auditoría. Se resuelve en la pestaña **Sin conexión** (y la ficha de la auditoría avisa):

- **Aplicar** (`POST …/aplicar`, solo quien la hizo, con la auditoría en curso y bloqueada por él, p. ej. tras
  reasignársela): las evidencias con fichero pasan a evidencias de la auditoría y las respuestas van por
  `ejecucion.responder` (lote idempotente; el servidor reevalúa). Las firmas del auditor no se aplican (se vuelven
  a hacer).
- **Descartar** (`POST …/descartar`, quien la hizo o quien gestiona, con motivo): no se aplica; la copia y sus
  ficheros se conservan como registro (retención).

Lo que dio `error` (no conflicto) se resuelve en el dispositivo: **reintentar**, **guardar como copia en el servidor**
(motivo `a_mano` o `error`) o **descartar** (con confirmación).

### 13.5 Pantallas (solo kit)

- **Pestaña «Sin conexión»** de `/auditorias` (`auditorias.ejecutar`; `components/auditorias/SinConexion.tsx`):
  qué es y **Instalar la aplicación** (`hooks/useInstalarPwa.ts`: `beforeinstallprompt`; en iOS, el texto de
  «Compartir › Añadir a pantalla de inicio»), estado de la red y de la cola, **En este dispositivo** (caducidad,
  pendientes, abrir, quitar), **Por resolver en este dispositivo**, **Para llevar** (descargar), **Copias en el
  servidor** (ver respuestas y ficheros, aplicar, descartar) y la **configuración** de la empresa
  (`auditorias.administrar`).
- **Ejecutor móvil** `/auditorias/:id/movil` (`pages/auditorias/EjecutorMovilPage.tsx`, ruta con
  `auditorias.ejecutar` en `permisos/navegacion.ts`): ámbito por ruta de nombres, caducidad, avisos (sin red,
  conflicto, error, RGPD de fotos y ubicación), KPI de nota/progreso/errores/semáforo con la evaluación común,
  **una pregunta por pantalla** (por defecto en pantallas estrechas) o todas, botones grandes
  (`ZonaDeBotones tamano="lg"`), la misma `CampoDePregunta` (cámara directa `capture="environment"`, adjuntos, firma
  de las preguntas de firma) y `Firma` del auditor; empezar y enviar sin red (enviar comprueba la completitud y la
  firma exigida con la misma evaluación); quitar solo lo capturado aquí y aún sin subir.
- La ficha (`/auditorias/:id`) tiene **Trabajar sin conexión** y avisa de copias pendientes de esa auditoría.
- **PWA**: el mismo `manifest.json`; `sw.js` pasa a `contecflow-pwa-v27` (vacía los estáticos de la versión anterior;
  sigue sin guardar respuestas de la API). El código del ejecutor móvil se pide al descargar para que abra sin red.
  Limitación medida: si la PWA se **recarga** sin red, la sesión no se recupera (`/auth/me` falla y la app no guarda el
  perfil fuera de memoria, por diseño); lo hecho sigue cifrado y sube al volver a entrar con red.
- Textos `aud.sc_*` (107 claves) y `offline_indicator.auditorias_pendientes`, es/en/zh. `eslint` limpio y
  `kit_pendientes.mjs --comprobar` sin incumplimientos nuevos (cuotas sin tocar).

### 13.6 API (`app/api/v1/endpoints/auditorias_sin_conexion.py`, montado dentro de `/api/v1/auditorias` antes de `/{auditoria_id}`)

Lectura: `GET /sin-conexion`, `/copias-sin-conexion`, `/copias-sin-conexion/{id}/ficheros/{document_id}`,
`/configuracion/sin-conexion` (`auditorias.ver`) y `GET /{id}/sin-conexion` (`auditorias.ejecutar`). Escritura con
`auditorias.ejecutar`: `POST /{id}/sin-conexion/copias`, `POST /copias-sin-conexion/{id}/ficheros`, `/aplicar` y
`/descartar`; con `auditorias.administrar`: `PATCH /configuracion/sin-conexion` (`dias_copia_local` 1–90,
`dias_descarga` 0–60, `borrar_local_al_salir`, `ubicacion_permitida` —D8—, `fotos_max`, `foto_max_kb`).
**5 rutas de escritura con guarda**: `RUTAS_ESPERADAS` 1560 → **1565** (contado leyendo el fichero, sin ejecutar).
Las rutas de F2 `empezar`, `respuestas`, `evidencias`, `firmas` y `enviar` aceptan el campo opcional `sin_conexion`.
Códigos nuevos (es/en/zh, `auditorias.json` + `--sincronizar`): `aud_copia_repetida`, `aud_copia_resuelta`; entidad
`aud_copia_sin_conexion`.

### 13.7 GRC, RGPD, retención y BPM

- **Auditoría encadenada** (recurso `auditorias`): `DOWNLOAD_OFFLINE` (quién, dispositivo, caducidad),
  `SYNC_OFFLINE` por cada subida (qué, cuántas, dispositivo, lote, **cuándo se capturó** —`capturado_desde/hasta`— y
  **cuándo se sincronizó**), `CONFLICT_OFFLINE`, `APPLY_OFFLINE`, `DISCARD_OFFLINE` (con motivo), ficheros de la copia
  (`CREATE`, `VIEW`) y `UPDATE` de la configuración (antes/después). Cada respuesta guarda además la hora del
  dispositivo (`respondida_en`) y la del servidor (`recibida_en`), y cada evidencia `tomada_en`; la auditoría queda
  `sin_conexion` con su dispositivo.
- **RGPD**: fotos, firmas y ubicación son dato personal (avisos en el ejecutor; ubicación solo con tipo y empresa;
  fotos sin EXIF; ficheros clasificados confidencial como mínimo). La copia (`auditorias/rgpd.copia`) incluye
  `audit_offline_copies` (respuestas, evidencias con su ubicación, dispositivo, captura y recepción) y el dispositivo de
  las auditorías que ejecutó. La supresión quita el dispositivo de esas auditorías y de sus copias y la ubicación de las
  evidencias de las copias (salvo bloqueo legal); las respuestas se conservan como registro (art. 17.3.b/e).
- **Retención** `auditoria_copias_sin_conexion` (las resueltas, desde la resolución; bloqueo por copia, auditoría o
  persona; texto `retencion_tipo_auditoria_copias_sin_conexion`). Sus ficheros heredan la de Documentos.
- **Multitenant**: todo filtra por la empresa; fila ajena = 404; la base del dispositivo es por persona y empresa. Las
  dos consultas nuevas de la supresión RGPD (por persona, entre empresas, como las demás) entran en
  `scripts/tenant_audit_baseline.txt`.
- **BPM** `audit_execution` (es/en/zh, mismos 8 pasos): el paso de ejecución y el de respuestas recogen el trabajo
  sin conexión (cola cifrada, sincronización y conflictos guardados como copia); el catálogo no cambia de número.

### 13.8 Tests (ejecutados en la prueba general del 01-12-2026)

`tests/test_auditorias_f4.py`: lista para llevar y paquete (definición congelada, caducidad, registro con
dispositivo; 403 a quien no es el auditor aunque gestione; 404 de otra empresa), capacidades, subida por las rutas de
F2 con `SYNC_OFFLINE` (captura frente a sincronización), idempotencia de respuestas, evidencia, firma, empezar y
enviar repetidos; conflicto por reasignación → copia idempotente con fichero clasificado en Documentos, visible al
autor y a quien gestiona, aplicar 409 sin la auditoría en curso, descartar con motivo (422 sin él, 409 dos veces);
aplicar con la auditoría en curso (respuestas y evidencias reevaluadas, solo una vez); política de la empresa
(caducidad 3 días, 422, registro); retención y textos; RGPD (copia y supresión); migración 234 (encadenada, una
cabeza, autónoma, igual que el modelo, sube y baja en SQLite); BPM, códigos, avisos, textos, rutas, pantallas, PWA.
`frontend/src/lib/auditorias/almacenSinConexion.test.ts` (entorno node + fake-indexeddb): sin sesión no hay almacén;
paquete ajeno rechazado; en IndexedDB no queda el texto en claro; aislamiento por persona y empresa; caducidad;
borrado al salir con y sin red; sincronización en orden con cambio de ids locales y limpieza al enviar; sin red no se
pierde nada; **conflicto → depósito con ficheros y borrado solo después**; conflicto sin red para depositar → queda
visible y se deposita en la siguiente; error 422 visible que para lo de detrás; utilidades. Ajustados
`tests/test_auditorias_f0.py` (columnas de la 234) y `tests/test_guardas_deniegan.py` (1565).

### 13.9 Lo que no entra en F4

Anotar la foto (dibujar o difuminar caras sobre la imagen; hoy se avisa de no fotografiar caras), recuperar la sesión
al recargar la PWA sin red (exige guardar el perfil fuera de memoria: decisión de seguridad pendiente), vídeo
comprimido en el dispositivo (se guarda tal cual), escanear el QR del ámbito con la cámara (el código viaja en el
paquete) y el modo sin conexión para externos (F5). **Hecho el 09-12-2026 (§17), salvo recuperar la sesión sin red, que el usuario decidió no
guardar.**

## 14. F5 — externos que ejecutan y autoevaluaciones por los portales

**Hecha el 30-11-2026; probado en la prueba general del 01-12-2026** (tests escritos: `tests/test_auditorias_f5.py`; ejecutados en la prueba general del 01-12-2026).
**Migración `236_auditorias_f5`** (padre `235_analitica_tipo_de_personal`; de ella cuelga después la 237 del motor
analítico: una sola cabeza). Solo aditiva, autónoma (no importa `app.services` ni los modelos) e idempotente, válida
desde cero en PostgreSQL y SQLite. **Ninguna tabla nueva**: se reutilizan `aud_accesos` y `aud_accesos_registro` (los
de Certificaciones son sus filas `origen = 'certificacion'`), `cert_auditores`, el portal del proveedor y el de
clientes.

| Tabla | Columnas nuevas | Para qué |
|---|---|---|
| `aud_accesos` | `exige_codigo`, `codigo_hash`, `codigo_hasta`, `intentos_fallidos`, `bloqueado_hasta`, `sesion_hash` (índice), `sesion_hasta`, `idioma` | Código de un solo uso por correo (solo su huella; 10 min), intentos limitados con bloqueo de 15 min, la sesión que abre el código (huella; 8 h como mucho y nunca más que el acceso) e idioma del destinatario. |
| `aud_auditorias` | `ejecutor_externo` (`auditor`/`proveedor`/`cliente`), `externo_objeto_id`, `bloqueada_por_externo` + índice (empresa, ejecutor, objeto) | Quién la hace desde fuera (auditor de `cert_auditores`, proveedor de `subcontractors` o cliente de `clients`; sin clave ajena porque son tres tablas: el servicio lo valida por empresa) y quién la tiene. |
| `aud_respuestas` / `aud_evidencias` | `respondida_por_externo` / `subida_por_externo` | La persona de fuera (`auditor:<id>`, `proveedor:<proveedor>:<usuario>`, `cliente:<cliente>:<persona>`) para el registro y el RGPD. |
| `aud_configuracion` | `externos_codigo` (no), `externos_max_dias` (30), `externos_intentos_max` (5) | Por empresa: exigir siempre el código, plazo máximo del enlace e intentos. |
| `supplier_risk_assessments` | `auditoria_id` (FK `SET NULL`, índice) | La evaluación de riesgo del proveedor que nace de su autoevaluación o auditoría (D-19). |

`tests/test_auditorias_f0.py` descuenta estas columnas al comparar la 225 con los modelos (la 225 sigue congelada).

### 14.1 Una sola ejecución, tres caminos de fuera

`app/services/auditorias/externos.py`. La ejecución de F2 se partió en núcleos sin «quién» ni confirmación que usan
dentro y fuera (sin tercera lógica): `ejecucion.nueva` (crear), `ejecucion.aplicar_lote` (respuestas idempotentes y
reevaluación con `formularios/evaluar.py`), `ejecucion.completar_envio` (completa, firma exigida, nota, semáforo y
huella) y `evidencias.subir_en`/`firmar_en`/`borrar_en`. Quien actúa desde fuera es un `Actor` (empresa, tipo,
objeto, **bloqueo** —la entidad: el auditor, el proveedor o el cliente; en los portales pueden colaborar varias
personas de la misma entidad— y **clave** de la persona). Reglas:

- Una auditoría de fuera no la toma nadie de dentro (`empezar` interno → 409 `aud_ejecucion_externa`; no sale para
  llevar al móvil ni con permiso de empezar en la ficha). La ficha interna avisa de quién la hace.
- Fuera solo se ve `ficha_externa`: formulario congelado, respuestas, evidencias propias (sin firmas), evaluación,
  umbrales del tipo y permisos. Ni hallazgos, ni personas de la empresa, ni otras auditorías.
- Los documentos (evidencias y firmas) quedan a nombre del contacto del proveedor (es usuario) o, para el auditor y
  el cliente, del responsable de la auditoría (Documentos exige una persona); quién lo subió de verdad queda en
  `subida_por_externo` y en la auditoría encadenada. Sin responsable: 409 `aud_sin_responsable`.
- Al enviar, aviso común (`aud.aviso.enviada_externo`) al responsable y a quien la creó; la revisión y el cierre son
  los de F2 (hallazgos propuestos → hallazgos → acciones), por una persona interna (nunca el ejecutor).

### 14.2 Auditor externo por enlace (D6, BPM `external_audit`)

- **Conceder** (`POST /auditorias/accesos`, `auditorias.administrar`): auditor de `cert_auditores` activo, con NDA y
  independencia declarada (los mismos 409 `cert_*` de Certificaciones); alcance **una auditoría o un plan** (422
  `aud_alcance_unico`); modo `ejecucion` o `lectura`; días hasta `externos_max_dias` (422 `aud_acceso_demasiado_largo`)
  y dentro de su periodo de actuación; código por correo si la empresa lo exige o se marca (sin correo, 409
  `aud_acceso_sin_correo`); idioma del correo. El token (`secrets.token_urlsafe(32)`) se devuelve **una vez** y se
  manda al correo del auditor en su idioma; se guarda solo su huella SHA-256. En modo ejecución la auditoría pasa a
  `ejecutor_externo = 'auditor'` (si estaba planificada, sin auditor interno).
- **Independencia (D14) y SoD**: con independencia exigida por el tipo, un auditor con conflictos de interés
  declarados → 409 `aud_externo_con_conflicto`; el auditado de la auditoría no concede el acceso (regla `ser_auditado`
  ↔ `auditar`, 403 `aud_sod_auditor_es_auditado`, registrada en `grc_sod_violations`).
- **Plan**: entran sus auditorías aún sin persona interna o ya de ese auditor; la primera vez que empieza una, queda
  suya.
- **Revocar** y **registro** (`/accesos/{id}/revocar`, `/accesos/{id}/registro`): revocar borra también la sesión y
  el código.
- **Rutas sin sesión** (`/auditorias/externo/{token}…`, sesión `sesion_de_sistema("auditorias: acceso externo")` que
  publica la empresa del acceso al resolverlo; docs/seguridad/rutas_anonimas.md): `GET` inicio (¿código? y alcance),
  `POST /codigo` (3/min), `POST /codigo/verificar` (10/min), `GET /auditorias/{id}`, `POST …/empezar`, `PUT
  …/respuestas`, `POST …/evidencias`, `GET` y `DELETE …/evidencias/{id}`, `POST …/firmas`, `POST …/enviar`. Límite por
  IP en todas (slowapi) y, en el código, por acceso (`externos_intentos_max` fallos → 429 `aud_acceso_bloqueado` 15
  min). La sesión del código va en la cabecera `X-Sesion-Externa` (solo en memoria de la pestaña). **Sin
  enumeración**: token malo, caducado o revocado → el mismo 401 `aud_acceso_no_valido`; auditoría fuera del alcance →
  404 como si no existiera. Modo lectura → 403 `aud_acceso_solo_lectura` al escribir.
- **Registro**: cada consulta (`inicio`, `vista`, `auditoria`, `evidencia`, `codigo`) en la auditoría encadenada (desde la
  243 una sola entrada marcada como registro de acceso; antes también en `aud_accesos_registro`) (`EXTERNAL_READ`, `CODE_FAIL`, `CODE_OK`, `START`, `ANSWER`, `CREATE`/`DELETE` de evidencias,
  `SIGN`, `SUBMIT`, `VIEW`), con actor «externo» y el acceso. La IP, desde la migración 260, en
  `ip_de_accesos_externos` (la entrada lleva `ip_ref` e `ip_huella`; plazo `EXTERNAL_ACCESS_IP_RETENTION_DAYS`,
  supresión y bloqueo legal: [seguridad/ip_de_accesos_externos.md](seguridad/ip_de_accesos_externos.md)).
- Pantalla `/auditoria-externa/:token` (`pages/auditorias/AuditorExternoPage.tsx`, sin sesión): código si hace falta,
  lista de su alcance y el ejecutor externo. El enlace del auditor de Certificaciones (`/auditor/:token`, solo lectura
  de un programa) **no cambia**.

### 14.3 Autoevaluaciones de proveedores y clientes (D13, BPM `supplier_audit`)

- **Asignar** (`POST /auditorias/autoevaluaciones`, `auditorias.gestionar`): destino `proveedor` o `cliente`, hasta 200
  destinatarios, tipo de familia `proveedor`/`cliente`/`autoevaluacion` (por defecto `autoevaluacion`), formulario
  publicado (o el del tipo), título y fecha límite. Nace una auditoría por destinatario (`ejecutor_externo`,
  `externo_objeto_id`; ámbito automático si alguno apunta a esa entidad, D4) y sus contactos reciben **aviso** (la
  campana de la aplicación para los contactos del proveedor, que son usuarios; la del portal para los clientes,
  `avisos_del_portal`) y **correo en su idioma** (`aud.correo.autoevaluacion_*`, 8 idiomas, por la puerta común de
  correo encolable). Proveedor dado de baja → 409 `aud_destino_inactivo`; sin contactos, se crea igual y la respuesta lo
  dice. `GET /autoevaluaciones/destinos?destino=` lista los posibles con cuántos contactos tienen; `GET
  /autoevaluaciones` lo asignado fuera (también lo de auditores).
- **Portal del proveedor** (`/api/v1/supplier-portal/autoevaluaciones`, `proveedores.portal`; el proveedor sale de la
  ficha de quien llama, ninguna ruta lo recibe) y **portal de clientes** (`/api/v1/portal/autoevaluaciones`, sesión del
  portal; la empresa cliente sale de su cuenta, sin ella 403 `aud_portal_sin_cliente`): las mismas rutas (lista, ficha,
  empezar, respuestas, evidencias, ver/quitar evidencia, firma, enviar). Solo lo asignado a SU entidad (otra: 404).
  Pantallas: pestaña **Autoevaluaciones** del portal del proveedor (`?seccion=autoevaluaciones`, textos es/en/zh del
  operador) y sección **Autoevaluaciones** del portal de clientes (`PortalAutoevaluaciones.tsx`, 8 idiomas con las
  claves `autoeval.*` y los `err_srv.aud_*` del portal). El formulario sale en el idioma del portal si la versión lo
  trae.
- **Revisión**: la de siempre (F2) desde `/auditorias/:id`.

### 14.4 D-19: la autoevaluación del proveedor alimenta su evaluación de riesgo

Medido de nuevo el 30-11-2026 (`docs/propuestas/DUPLICADOS.md` D-19): de las tres evaluaciones, **`supplier_risk_assessments`
es la misma cosa** que la autoevaluación de riesgo del proveedor; `vendor_scores` (desempeño del fabricante de ALM) y
`cert_proveedores` (alcance en un programa de certificación) responden otras preguntas y no se tocan (desde el 01-12-2026,
migración 255, las tres cuelgan del mismo tercero de la ficha única y se ven juntas en su ficha). Por eso no hay
una evaluación nueva: `app/services/auditorias/riesgo_proveedor.py` lleva la auditoría al camino de Proveedores
(`proveedores.grc.evaluar`, misma puntuación, nivel, próxima revisión y aviso):

- `GET /auditorias/{id}/evaluacion-de-riesgo` (`auditorias.ver`): **propuesta** desde las `etiquetas_riesgo` de las
  preguntas (criterios de Proveedores: `data_access`, `criticality`, `dependency`, `financial`, `location`,
  `security`); por criterio, cumplimiento (puntos / posibles de la evaluación común) → riesgo 1–5 (100 % → 1, 0 % → 5).
- `POST` (`auditorias.gestionar` y además `proveedores.gestionar`): con la auditoría en revisión o cerrada, una sola
  vez por auditoría (409 `aud_riesgo_ya_evaluado`); quien revisa puede cambiar los criterios (sin ninguno, 422
  `aud_sin_criterios_de_riesgo`). La evaluación lleva `auditoria_id` y el código en la nota; auditoría encadenada
  `ROUTE`.
- Semilla nueva `app/data/auditorias/plantillas/autoevaluacion_proveedor.yaml` (seguridad, datos, continuidad y
  solvencia, con sus criterios de riesgo). El tipo `proveedor` apunta ahora al proceso `supplier_audit`.
- Sin datos que migrar: ninguna evaluación existente se mueve ni se pierde.

### 14.5 API (+11 rutas de escritura con guarda: `RUTAS_ESPERADAS` 1565 → 1576)

`app/api/v1/endpoints/auditorias_externos.py` (montado en `/auditorias` antes de `/{auditoria_id}`): con
`auditorias.administrar` `GET`/`POST /accesos`, `POST /accesos/{id}/revocar`, `GET /accesos/{id}/registro`, `PATCH
/configuracion/externos`; con `auditorias.gestionar` `GET /autoevaluaciones/destinos`, `POST /autoevaluaciones`, `POST
/{id}/evaluacion-de-riesgo`; con `auditorias.ver` `GET /configuracion/externos`, `GET /autoevaluaciones`, `GET
/{id}/evaluacion-de-riesgo`; y las 11 sin sesión de §14.2. `app/api/v1/endpoints/auditorias_portal.py`: 9 rutas en
`/supplier-portal/autoevaluaciones` (`proveedores.portal`, 6 de escritura) y 9 en `/portal/autoevaluaciones` (sesión
del portal, 6 de escritura). Sin prefijo nuevo (ABAC ya cubre `/auditorias`, `/supplier-portal` y `/portal`).
Recuentos ajustados (contados leyendo los ficheros, sin ejecutar): `tests/test_guardas_deniegan.py` 1576,
`tests/test_guardas_de_rol.py` (portal de cliente 49, sin sujeto 79), `tests/test_rutas_anonimas_contexto_2026_11.py`
(115). Códigos nuevos (es/en/zh, `auditorias.json` + `--sincronizar`): `aud_ejecucion_externa`, `aud_alcance_unico`,
`aud_acceso_demasiado_largo`, `aud_acceso_sin_correo`, `aud_externo_con_conflicto`, `aud_acceso_no_valido`,
`aud_acceso_bloqueado`, `aud_codigo_necesario`, `aud_codigo_no_exigido`, `aud_codigo_no_valido`,
`aud_acceso_solo_lectura`, `aud_sin_responsable`, `aud_portal_sin_cliente`, `aud_destino_inactivo`,
`aud_no_es_de_proveedor`, `aud_riesgo_ya_evaluado`, `aud_sin_criterios_de_riesgo`; entidades `aud_acceso`,
`aud_auditor_externo`, `aud_proveedor`, `aud_cliente`.

### 14.6 Pantallas (solo kit)

- Pestaña **Externos y portales** de `/auditorias` (`components/auditorias/Externos.tsx`; `auditorias.gestionar` o
  `auditorias.administrar`): autoevaluaciones (asignar, seguir, evaluación de riesgo del proveedor), enlaces de
  auditores (conceder con el enlace visible una vez y copiable, revocar, registro) y configuración.
- **Ejecutor externo** (`components/auditorias/EjecutorExterno.tsx`): la misma `CampoDePregunta` y la misma `Firma`
  (ahora aceptan un traductor de fuera, `traducir`, y abrir evidencias por el canal, `onAbrir`) y la misma evaluación
  TS; un canal por camino (`services/api/auditoriasExternos.ts`: enlace, proveedor, cliente).
- Textos del operador `aud.ext_*` (es/en/zh); portal `autoeval.*`, `nav_autoevaluaciones`,
  `portal_avisos.tipo_autoevaluacion` y `err_srv.aud_*` en los 8 idiomas. Sin CSS nuevo.

### 14.7 GRC, RGPD, retención y BPM

- **Auditoría encadenada**: concesión (`GRANT`), revocación, configuración, asignaciones (`CREATE` con el externo),
  evaluación de riesgo (`ROUTE`) y todo lo del externo (§14.2), con actor «externo» cuando no es un usuario.
- **RGPD** (datos de externos): la copia (`externos.copia_rgpd`) da lo que una persona de fuera respondió y subió
  (cuentas del portal de clientes y ficha de auditor externo por su correo; los contactos del proveedor son usuarios y
  ya entran en la copia de auditorías); la supresión (`externos.suprimir_rgpd`) **seudonimiza** su clave en respuestas,
  evidencias (quita además la ubicación) y bloqueos, salvo bloqueo legal (`auditorias`, `auditoria_evidencias`); lo
  respondido, las fotos y las firmas se conservan como registro (art. 17.3.b/e). Enganchado en
  `cab_service/gdpr._ejecutar_solicitud` antes de la supresión del auditor de Certificaciones. Correos: solo el del
  auditor (de su ficha) y los de los contactos; en pantalla se enmascara.
- **Retención**: sin purgas nuevas: el registro de accesos sigue en `auditoria_accesos_registro`, las auditorías y
  evidencias en las suyas y los documentos heredan la de Documentos.
- **Privilegios**: capacidades de siempre; los portales solo con su sesión y lo de su entidad; el enlace con alcance
  mínimo.
- **Multitenant**: token ligado a empresa y objeto (se publica la empresa del acceso); portales acotados a la entidad
  de quien llama; fila ajena = 404. De paso, los 3 hallazgos de `audit_tenant_isolation.py --strict` en la zona:
  `escalado.py` (empresa en las tres tablas de la consulta de acciones), `evidencias._bytes_de_documento`
  (`DocumentVersion` filtrada por la empresa) y `rgpd.suprimir` (`AudPlan` de la empresa de la persona).
- **BPM** (es/en/zh, `PROCESS_CATALOGUE` y `pages/bpm/catalogo/`): `external_audit` (7 pasos) y `supplier_audit` (7);
  **72 lineales** (`tests/test_bpm_catalogo_traducible.py`, `lineales.test.ts`). Módulos → proceso:
  `auditorias`, `portal` y `supplier-portal` (`app/core/procesos_de_modulo.py`).

### 14.8 Tests (ejecutados en la prueba general del 01-12-2026)

`tests/test_auditorias_f5.py`: el auditor externo ejecuta con la ejecución común (huella del token, nadie de dentro la
toma, nada interno en la ficha, respuestas idempotentes con su clave de externo, firma, envío, registro y auditoría
encadenada); el mismo 401 para token malo, revocado o caducado; 404 fuera del alcance y otra empresa; modo lectura;
código por correo con huella, intentos, bloqueo y sesión; independencia y SoD; alcance único y plazo máximo;
capacidades; autoevaluación de proveedor por su portal y paso a la evaluación de riesgo una sola vez; actor del
portal de clientes; RGPD de externos; migración 236 (encadenada, autónoma, una cabeza, igual que los modelos, sube y
baja en SQLite); BPM, códigos, textos de correo en 8 idiomas y pantallas. Ajustados: `tests/test_auditorias_f0.py`
(9 plantillas y columnas de la 236), `tests/test_bpm_catalogo_traducible.py` y `lineales.test.ts` (72),
`tests/test_guardas_deniegan.py`, `tests/test_guardas_de_rol.py` y `tests/test_rutas_anonimas_contexto_2026_11.py`.

### 14.9 Lo que no entra en F5

Imágenes del estándar en el ejecutor externo (necesitan una ruta propia por canal; hoy no se muestran fuera); trabajo
sin conexión para externos; enlace de auditor externo con alcance de **plan** desde la pantalla (la API lo admite; la
pantalla concede por auditoría); auditoría in situ derivada automáticamente de una autoevaluación (se crea a mano o
por un plan); retirar los alias de Certificaciones (F6). **Hecho en F6 (30-11-2026):** imágenes del estándar fuera, enlace por plan en pantalla y alias retirados (§15.2, §15.5). **Hecho el 09-12-2026 (§17):** sin conexión para externos y auditoría in situ desde la autoevaluación.

## 15. F6 — analítica, alias retirados, controles de cumplimiento y restos de F3/F5

**Hecha el 30-11-2026; probado en la prueba general del 01-12-2026** (tests escritos: `tests/test_auditorias_f6.py`; ajustados
`tests/test_motor_analitico_f5.py` —recuento de calculadas y de registros— y
`tests/test_rutas_anonimas_contexto_2026_11.py` —116—; ejecutados en la prueba general del 01-12-2026). **Migración
`239_auditorias_f6`** (padre `238_flujos_motor_comun`; una sola cabeza): solo crea las seis vistas del motor analítico
(DDL escrito en la migración, igual al de la semilla; autónoma; PostgreSQL con `security_barrier`, filtro de empresa y
`SELECT` al rol `contecflow_analitica`; SQLite, vistas simples; deshacer las borra). Ninguna tabla ni columna nueva.

### 15.1 Analítica sobre el motor analítico propio (sin BI duplicado)

**Medido antes:** el panel del módulo (`ejecucion.panel`) contaba en Python; el cumplimiento del plan
(`planificacion.cumplimiento`) y la cobertura LPA (`lpa.cobertura`) eran funciones con «quién»; el motor analítico no
tenía ninguna entidad de auditorías. Nada se calcula dos veces:

- **Capa semántica** (`app/data/analitica/entidades.yaml` v4): `tipos_auditoria` (nombre del JSON por idioma con
  `expr_sqlite`, familia con `value_map` de las 17), `ambitos_auditoria`, `auditorias` (estado, semáforo, nota, capa
  LPA, conclusión, ejecutor externo, «del plan», fecha prevista y límite = ventana o prevista), `hallazgos_auditoria`
  (clasificación = severidad, estado, crítico, destino), `acciones_auditoria` (clase, método, estado, plazo, hecha,
  verificada; se enseña por el código de su tarea) y `escalados_auditoria`. Legibles: código y nombre (`AUD-…` ·
  título, `HAL-…` · título, código · nombre del ámbito, nombre del tipo); los ids solo unen y agrupan (regla del
  usuario: nada de identificadores en la salida). Todas las columnas exigen **`auditorias.gestionar`** (campo nuevo
  `capacidad_requerida` de la entidad, que heredan sus columnas: `catalogo/semilla.py` y `esquema.desde_semilla`).
- **Generador de vistas** (`catalogo/vistas.py`): `expr_<dialecto>` por columna y `requiere` por entidad;
  `vistas.aplicar` solo crea las entidades cuyas tablas existen (`solo_con_tablas`): la 215 corre antes que la 225 y,
  desde cero, no puede crear vistas sobre `aud_*`; las crea la 239.
- **Métricas** (`metricas.yaml` v6, categoría `auditorias`, `capacidad_requerida: auditorias.gestionar`; en borrador
  hasta que un administrador las certifica, D9):

| Clave | Tipo | Qué mide | Dimensiones |
|---|---|---|---|
| `auditorias_total` | declarativa | Auditorías (dos orígenes), por fecha prevista | estado, semáforo, origen, tipo, familia, ámbito, nivel del ámbito, capa LPA, auditor, del plan, ejecutor externo |
| `auditorias_nota_media` | declarativa | Media de la nota de las cerradas (la del panel) | tipo, familia, ámbito, nivel, capa LPA, origen, auditor; grano mes |
| `auditorias_semaforo_rojo_pct` | declarativa | % en rojo de las que tienen semáforo (sin anuladas) | tipo, familia, ámbito, capa LPA, origen |
| `auditorias_vencidas` | declarativa | Sin hacer con la fecha límite pasada, hoy | tipo, familia, ámbito, capa LPA, origen, auditor |
| `auditorias_cumplimiento_plan` | calculada | Hechas a tiempo / (a tiempo + tarde + vencidas) del módulo en el periodo | — |
| `auditorias_nc_repetidas` | calculada | Pares ámbito-pregunta que fallan en ≥ 2 auditorías del periodo | — |
| `auditorias_lpa_por_capa` | calculada | Cumplimiento del plan por capa LPA (una fila por nivel, con su nombre) | — |
| `hallazgos_auditoria_total` | declarativa | Hallazgos registrados | clasificación, estado, crítico, destino, origen, tipo, ámbito, capa |
| `hallazgos_auditoria_abiertos` | declarativa | Hallazgos sin cerrar | clasificación, estado, crítico, origen, tipo, ámbito |
| `acciones_auditoria_abiertas` / `_vencidas` | declarativa | Abiertas o en curso / y con el plazo pasado, hoy | clase, método, origen, responsable |
| `acciones_auditoria_eficacia` | declarativa | Verificadas eficaces / verificadas | clase, método, origen |
| `escalados_auditoria` / `_abiertos` | declarativa | Escalados hechos / sin resolver | motivo, objeto, nivel |

- **Una sola cifra**: las calculadas (`app/services/metrics/auditorias.py`) llaman a las funciones nuevas sin «quién»
  `planificacion.cumplimiento_de`, `lpa.nc_repetidas_de` (con `lpa.nok_repetidos`, que usa también la cobertura) y
  `lpa.cobertura_de`; la pantalla, el panel y el catálogo usan las mismas. Son cifras de empresa: con alcance por
  proyecto no hay filas y se dice por qué.
- **Panel** (pestaña Panel de `/auditorias`, `PanelDeAuditorias.tsx`): las 11 cifras son teselas `KpiDelCatalogo`
  (DashKit) con el dato del panel de respaldo mientras la métrica no esté certificada (lo dice la tesela); el segmento
  de origen se pasa como filtro y el cumplimiento y las NC repetidas son del año en curso. `GET /auditorias/panel`
  añade `cumplimiento_plan`, `nc_repetidas`, `semaforo_rojo_pct` y `escalados_abiertos` (mismas funciones).
- **Nexus y «Preguntar a los datos»**: el catálogo es el mismo; Nexus las lista y las consulta con su herramienta del
  catálogo y quien no tiene `auditorias.gestionar` no las ve. Glosario v4: «cumplimiento del plan de auditorías», «no
  conformidad repetida», «no conformidad mayor», «auditoría por capas», «eficacia de las acciones».
- Límites: el nombre del tipo en la vista es el castellano del JSON (o el primero que haya); la etiqueta de la capa en
  `auditorias_lpa_por_capa`, también. Las vistas no exponen correo, teléfono, ubicación, fotos ni firmas.

### 15.2 Alias de Certificaciones retirados (D2)

**Medido** (30-11-2026): las 14 rutas `/api/v1/certificaciones/auditorias|hallazgos|acciones` las usaban la pantalla
`AuditoriasCert.tsx` (por `services/api/certificaciones.ts`, 11 llamadas) y `tests/test_auditorias_f0.py` (comprueba
que responden igual); ninguna integración, MCP, BPM ni documento de integraciones las cita. Como una integración
externa podría llamarlas, **no se rompen**: quedan `deprecated` y fuera de OpenAPI (`include_in_schema=False`), con
sus guardas y su auditoría, en docs/integraciones/RUTAS_OBSOLETAS.md. Las de accesos y `/auditor/{token}` no son
alias (enlace de solo lectura de un programa) y siguen.

La pantalla usa `/api/v1/auditorias` (`services/auditorias/de_certificacion.py`, sin lógica propia: todo a la fachada
de siempre): `GET ?ficha=certificacion[&programa_cert_id=]` y `GET /hallazgos?ficha=certificacion[&…]` (ficha de
Certificaciones, con `certificaciones.ver`); `POST` con `programa_cert_id` (crear), `PATCH /{id}` (plan, estado,
conclusión… de una de Certificaciones) y `POST /{id}/hallazgos` (con `control_id`), con `certificaciones.auditar`;
corregir, cerrar, acciones, hecha y verificar ya iban por la fachada desde F2. Mismas reglas (no favorable con NC mayor
abierta, quien corrige no cierra, quien hace no verifica). Ninguna ruta de escritura nueva: `RUTAS_ESPERADAS` sigue en
**1576**. Cambio de guardas: además de la de Certificaciones, la de Auditorías (`auditorias.ver` / `auditorias.gestionar`;
por defecto, los mismos roles).

### 15.3 Auditorías como evidencia automática de controles

`app/services/auditorias/cumplimiento.py`, enganchado en el informe de cumplimiento (`informe_de_cumplimiento.generar`)
y tomado por Certificaciones como medida (`catalogo.MEDIDAS` → `programas._medida`, con el estado del control tal
cual: sin datos es `info`, nunca «cumple»):

| Control del informe | Medida | Control común | `pass` si |
|---|---|---|---|
| `audit_programme_executed` | `programa_auditoria_interna` | `auditoria-interna` (ISO 27001 9.2, TISAX 1.5.1, IEC 62443 SM-12) | hay auditorías hechas en 12 meses y ninguna del módulo vencida (más el cumplimiento del plan de 12 meses) |
| `audit_capa_on_time` | `acciones_correctivas_a_tiempo` | `no-conformidades-acciones-correctivas` (ISO 27001 10.2, NIS2 art. 21.4, SOX ELC-04…) | ninguna acción abierta vencida ni hecha tarde en 12 meses (más la eficacia verificada) |
| `audit_lpa_up_to_date` | `lpa_al_dia` | (para los controles propios de la empresa) | ninguna auditoría LPA vencida en 90 días (más el cumplimiento por capa) |

Títulos `grc.informe_control_audit_*` (es/en/zh). La semilla de controles (`controles.yaml`) enlaza los dos controles
comunes; la empresa puede enlazar `lpa_al_dia` en los suyos desde la biblioteca editable.

### 15.4 SoD del programa, calendario por semana y reprogramar arrastrando (restos de F3, §12.10)

- **Quien propone el programa no lo aprueba** (ISO 19011): regla `auditorias.proponer_programa` ↔
  `auditorias.aprobar_programa` en `grc_sod.DEFAULT_SOD_RULES` (sembrada una vez en las empresas que ya tienen reglas,
  marca `grc.sod.reglas_auditorias_f6_2026_11`; texto `sod.auditorias_proponer_programa__auditorias_aprobar_programa`).
  `cambiar_estado_programa` → `aprobado` por quien lo creó: 403 `aud_sod_proponente_no_aprueba`, infracción en
  `grc_sod_violations` y `SOD_BLOCKED` encadenado. Se apaga desactivando la regla en la matriz SoD
  (`comun.regla_activa`; sin columnas nuevas).
- **Calendario** (Planificación › Calendario): vista **Mes** o **Semana** (`NavegadorDeSemana`, `lunesDe` y
  `rangoDeLaSemana` nuevos en el kit, `RejillaPersonaDia.tsx`; en semana la celda enseña los códigos). Con
  `auditorias.gestionar`, una celda con UNA auditoría planificada o asignada del módulo se **arrastra** a otro día (tipo
  de arrastre propio; `celda().boton`); con varias, o con teclado, **Reprogramar** en la lista del día (`Modal` con
  `DateInput`). Va por `PATCH /auditorias/{id}` (la regla de siempre: solo planificadas o asignadas; registro `UPDATE`
  con antes/después) y mueve la ventana los mismos días. El auditor no cambia (se reasigna en la ficha).

### 15.5 Imágenes del estándar fuera y enlace por plan (restos de F5, §14.9)

- **Imágenes del estándar** para quien hace la auditoría desde fuera: `GET
  /auditorias/externo/{token}/auditorias/{id}/imagenes/{document_id}` (sin sesión, misma sesión de sistema, 120/min;
  docs/seguridad/rutas_anonimas.md), `GET /supplier-portal/autoevaluaciones/{id}/imagenes/{document_id}`
  (`proveedores.portal`) y `GET /portal/autoevaluaciones/{id}/imagenes/{document_id}` (sesión del portal).
  `externos.contenido_de_imagen`: solo si una pregunta de ESA auditoría la usa (versión congelada o banco LPA
  copiado); cualquier otro documento, 404. Registro (la consulta en la auditoría encadenada y `VIEW imagen_estandar`). En pantalla,
  `EjecutorExterno.tsx` las pide por su canal (`verImagen`) y las pinta como fichero local.
- **Enlace por plan** desde la pantalla (Externos y portales › Conceder): alcance «Una auditoría» o «Un plan» (la API
  lo admitía desde F5).

### 15.6 GRC, RGPD, retención, privilegios y BPM

- **Auditoría encadenada**: reprogramar (`UPDATE`), SoD del programa (`SOD_BLOCKED`), imagen vista desde fuera
  (`VIEW`/`EXTERNAL_READ`), operaciones de Certificaciones por la fachada (las de siempre); las consultas de las
  métricas quedan en `analitica_preguntas` con recibo firmado y canal `panel`.
- **RGPD**: las vistas no guardan nada; el nombre de las personas (auditor, responsable) es `personal` en la capa
  semántica (solo con `analitica.datos_personales`; si no, seudónimo). Copia y supresión, las de siempre.
- **Retención**: sin datos nuevos. **Privilegios**: métricas y columnas con `auditorias.gestionar`; imágenes desde
  fuera, solo las de su auditoría. **SoD**: regla nueva (§15.4). **Multitenant**: vistas con filtro de empresa
  (PostgreSQL) y política (SQLite); servicios por `organization_id`.
- **BPM** (es/en/zh, backend y `pages/bpm/catalogo/textosLineales`): `audit_program` («Aprobación del programa (quien
  lo propone no lo aprueba)», seguimiento también en el panel del catálogo) y `layered_process_audit` (cobertura por
  capa como métrica del catálogo). Ningún proceso nuevo: el recuento de lineales no cambia.
- **Errores**: `aud_sod_proponente_no_aprueba` (es/en/zh) en `scripts/codemods/errores_con_codigo/auditorias.json` y,
  como lo haría `--sincronizar`, en `app/core/codigos_de_error.py` y `err_srv` (el script importa la aplicación y
  compila: se pasa en la prueba general).

### 15.7 Tests (ejecutados en la prueba general del 01-12-2026)

`tests/test_auditorias_f6.py`: semilla de entidades y métricas (es/en/zh, capacidad, familias, relaciones), herencia
de la capacidad, compilación de cada declarativa por cada dimensión (sin ids: el tipo sale por su nombre), migración
239 (encadenada, una cabeza, autónoma, DDL igual a la semilla, sube y baja en SQLite), la 215 no crea vistas sobre
tablas que no existen, panel y calculadas con la misma cifra, NC repetidas con la definición de la cobertura, panel con
teselas del catálogo; las 14 rutas obsoletas siguen respondiendo y la pantalla no las llama; auditoría de
Certificaciones por `/auditorias` (crear, lista, hallazgo, 409 con NC mayor, estado); controles de cumplimiento
(`info` sin datos) y medidas; SoD del programa (403 con infracción, otra persona aprueba, regla desactivada no se
aplica); reprogramar con ventana; calendario y arrastre en pantalla y textos; imagen del estándar desde fuera solo si
la usa esa auditoría; enlace por plan; BPM y documentación.

### 15.8 Lo que no entra en F6

Teselas del catálogo en otros paneles (dirección, calidad, planta y proveedores de la propuesta §4.8: se montan con
estas mismas métricas en el diseñador de paneles); arrastrar para reasignar de auditor (se hace en la ficha); imágenes
del estándar sin conexión para externos (no hay modo sin conexión fuera); la IA de F7. **Hecho el 09-12-2026 (§17.5):** los cuatro paneles predefinidos en `informes.yaml`; externos sin conexión (§17.3).

## 16. F7 — los otros cinco formularios en el motor común, el séptimo lenguaje y la IA (cierre del módulo)

**Hecha el 30-11-2026; probado en la prueba general del 01-12-2026** (tests escritos: `tests/test_formularios_f7.py`, los casos nuevos de
`app/data/formularios/casos_de_paridad.json` —que pasan igual `tests/test_formularios_f1.py` y
`frontend/src/lib/formularios/evaluar.test.ts`— y los ajustados de PIR, evaluaciones, BPM y rutas; se ejecutan en la
prueba general). Migraciones **`241_formularios_comunes`** (solo aditiva: `frm_envios` y `frm_preguntas.extra`) y
**`242_formularios_comunes_datos`** (copia con los mismos ids, comprobación fila a fila y retirada del origen SOLO si
todo cuadra; destructiva anotada en `alembic/NAMING_CONVENTION.md` y `docs/DESPLIEGUE.md` B.2). Una sola cabeza:
`242_formularios_comunes_datos`. Con F7 se cierra el módulo: D1–D14 aplicadas.

### 16.1 Qué se ha medido de cada formulario y cómo pasa al motor

| Formulario | Medido (antes) | Definición en el motor | Respuestas en el motor | Lo que calculaba y ahora sale de `evaluar` |
|---|---|---|---|---|
| Evaluaciones de desempeño | `review_questions` (6 clases, escala, obligatoria) por ciclo; `performance_reviews.answers_json` | Plantilla `uso = desempeno` con el **mismo id que el ciclo**; preguntas con los **mismos ids**; borrador mientras el ciclo está en borrador, **publicada y congelada al activarlo** (antes solo «solo lectura») | `frm_envios` con el **mismo id que la evaluación** | Lo obligatorio que falta (la pantalla no deja enviar) y el progreso; `evaluacion` (nota, progreso, lo que falta) en cada evaluación. La media 1–5 de `score_overall` y los agregados 360 siguen igual (leen las respuestas del motor) |
| PIR | `criterios`/`preguntas` en JSON en `pir_plantillas` y en cada `pir_revisiones` (copia propia) | Plantilla `uso = pir` con el **mismo id que la plantilla de PIR**; las de fábrica en `pir_fabrica_<ámbito>` de la empresa; si una PIR añade criterios, versión propia sin cambiar la vigente | `frm_envios` con el **mismo id que la PIR** | «Faltan criterios» al enviar (criterios obligatorios sin resultado) y, de regalo, la nota de cumplimiento (sí 1, parcial 0,5, no 0 y falla) |
| Actas de ALM | `alm_actas.checklist` `[{item, ok, note}]` con los códigos de `ALM_HANDOVER_CHECKLIST` y los añadidos a mano | Plantilla `acta_alm` de la empresa, una versión por cada lista distinta de elementos (`ok_nok_na` sin N/A; el elemento en `extra.item`) | `frm_envios` con el **mismo id que el acta** (nota en el comentario) | Lo marcado y lo que falla (el PDF y la ficha siguen con `[{item, ok, note}]`) |
| Formularios públicos | `fields_config` existía pero **ninguna ruta lo escribía** (siempre `[]`); `extra_fields` libre por envío | Plantilla `uso = publico` con el **mismo id que el formulario**, solo para los campos adicionales; asunto, descripción, prioridad y categoría siguen siendo el ticket o la tarea | `frm_envios` con el **mismo id que el envío** | Nuevo: el servidor valida lo enviado (obligatorias, tipos, visibilidad) antes de crear nada (422 `frm_respuestas_incompletas`) |
| Campos dinámicos del Service Desk | `fields` dentro de `sd_dynamic_form_rules.regla_json` (con `visible_when` sobre campos del ticket) y los valores por ticket en `app_settings` (`sd.ticket.dynamic_fields.<ticket>`) | Plantilla `uso = service_desk` con el **mismo id que su fila de reglas**; el tipo exacto (`context_ci`…), la fuente y el atributo en `extra` | `frm_envios` con el **mismo id que el ticket** | La visibilidad, con el dialecto completo (antes la pantalla solo entendía `equals` e `in`) y los campos del ticket como `contexto` |

**No es un formulario (medido) y no se fuerza:** las **pistas de enrutado** del Service Desk (`routing_hints`: `when →
set`) son reglas de asignación, no preguntas: se quedan en `regla_json` (con la versión y las opciones de contexto)
y se evalúan con el mismo dialecto (`cumple`). El **historial** de reglas (`sd_dynamic_form_rule_history`) es la
foto de la configuración entera en cada cambio y se queda como está. Las **reglas globales del portal** (sin empresa,
en `app_settings`) no caben en el motor (exige empresa) y siguen allí. El **riesgo de proveedor** (sexto de la
propuesta) ya se alimenta de la autoevaluación desde F5 (D-19) y no era parte de este encargo.

Piezas comunes nuevas:

- `app/services/formularios/adaptadores.py`: funciones **puras** de ida y vuelta de cada forma guardada (sin pérdida:
  clave original en `extra.clave` si no valía como clave del motor; valor original en `respuesta.origen` si la
  conversión no es exacta; textos del módulo con la clave del idioma en que se escribieron —la migración usa `es`,
  texto de partida— y `texto_unico` de vuelta).
- `app/services/formularios/modulos.py`: plantilla de un módulo (id = el del registro que la posee; `uso` del
  módulo), `definir` (si la definición es igual a la vigente no crea nada; si no, crea la versión siguiente, la
  guarda y la **publica** con huella; `marcar_vigente=False` para el cuestionario propio de un registro;
  `borrador_solo` para el ciclo en borrador), envíos (`guardar_envio`, `envio`, `envios` en bloque, `resultado`
  —calcula y guarda el de los envíos copiados por la migración—, `borrar_envio`, `ser_formulario`).
- `frm_envios` (modelo `FrmEnvio`): una fila por registro de origen (`origen_tipo` `pir_revision`,
  `evaluacion_desempeno`, `acta_alm`, `envio_publico`, `ticket`; único con la empresa), versión, respuestas, resumen
  de `evaluar`, estado y quién respondió. `frm_preguntas.extra`: lo propio del módulo que el motor guarda y no
  interpreta; no entra en la huella de lo ya publicado (solo cuando lo hay).
- La biblioteca de Auditorías (`/auditorias/formularios`) no ofrece las plantillas de los cinco usos
  (`USOS_DE_MODULO`) salvo que se pidan por `uso`: las mantiene su módulo.
- `evaluar` (Python y su gemela TS) admite `opciones.contexto`: valores de fuera del formulario a los que se refieren
  las condiciones; una clave que es pregunta usa siempre la respuesta. Dos casos nuevos de paridad.

### 16.2 Pantallas (mismas rutas, solo kit)

- **Ejecutor común** `components/formularios/RellenarFormulario.tsx`: pinta cada pregunta visible con
  `CampoDePregunta` y calcula visibilidad, obligatoriedad, errores y progreso con la evaluación común; opciones para
  filtrar secciones, contexto, traductor de fuera y comentario por pregunta. Lo usan la ficha de PIR (criterios con
  comentario y preguntas; guarda `respuestas`), el formulario de evaluación (las escalas pasan de estrellas a la
  selección segmentada del kit; «faltan N respuestas» sale de `evaluar`) y el formulario público `/intake/:token`
  (campos adicionales; no deja enviar si falta algo).
- **Constructor común en lista** `components/formularios/EditorDeLista.tsx` con `EditorDePregunta` en modo
  `sencillo` (sin puntos, crítica, evidencias, control, imagen, riesgos ni LPA): campos adicionales de los
  formularios públicos (con condiciones entre ellos).
- **Service Desk** (alta de ticket y portal): la visibilidad de los campos y las pistas de enrutado se evalúan con
  `cumple` del motor (todos los operadores y combinadores).
- Pasos entre formas en el navegador: `lib/formularios/modulos.ts` (mismos criterios que los adaptadores).
- ~~Medido y fuera de alcance~~ **Cerrado el 01-12-2026 (§16.8)**: la captura del checklist en los modales de ALM
  usa ya el ejecutor común con la definición del catálogo de formularios, y los editores de plantillas de PIR y de
  cuestionarios de ciclo son el constructor común (`EditorDeLista`/`EditorDePregunta`).

### 16.3 Séptimo lenguaje de condiciones al común

`aplica_si` de las plantillas de Certificaciones (`<parametro> <op> <literal>` con `and`/`or`) se lee y se evalúa en
`app/services/flujos_comunes/condiciones.py` (`leer_aplica_si`, adaptador `desde_aplica_si` registrado en
`ADAPTADORES` como `certificaciones_aplica_si`; comparación exacta, un parámetro que falta solo cumple `!=`, como
antes). `certificaciones/expresiones.py` conserva su API (`validar`, `evaluar`, `ExpresionNoValida`) y solo adapta.
Paridad con la evaluación de antes (copiada en el test) en `tests/test_formularios_f7.py`. Diferencia de borde a
favor del común: un parámetro de texto `'3'` frente a una lista de números se compara como número. El lenguaje de
los formularios **no se fusiona**: tiene gemela TS que corre sin conexión (FLUJOS_EN_BPM.md §6.2).

### 16.4 IA de auditorías (D11): siempre propuesta

`app/services/auditorias/ia.py` y `app/api/v1/endpoints/auditorias_ia.py` (montado en `/auditorias`):

| Ruta | Capacidad | Qué hace (no guarda nada) |
|---|---|---|
| `GET/PATCH /auditorias/configuracion/ia` | ver / `auditorias.administrar` | Activar o apagar (por empresa, apagada por defecto); muestra el tope de clasificación y si hay IA local |
| `POST /auditorias/ia/preguntas` | `auditorias.plantillas` | Preguntas desde una norma de la biblioteca (sus controles activos) o un texto; solo las que pasan `esquema.normalizar` |
| `POST /auditorias/{id}/ia/resumen` | `auditorias.gestionar` | Resumen de la auditoría para la revisión |
| `POST /auditorias/{id}/ia/hallazgos` | `auditorias.gestionar` | Hallazgos con clasificación, causa raíz (5 porqués) y acción, **solo de las preguntas que fallaron según `evaluar`** |

Gobernanza: todo por `call_ai` con la función `auditorias` del Hub (proveedor y modelo por función, guardarraíles,
redacción de datos personales, presupuesto diario, uso y coste en `ai_usage_logs`). **Clasificación**: el contenido
de una auditoría cuenta como `interno` o la más alta de sus evidencias en Documentos (efectiva, con herencia); por
encima del tope de la empresa (`CONOCIMIENTO_MAX_CLASIF_EXTERNA`, el del gestor documental) solo va a un proveedor
**local** sin respaldo y, si no hay, no se manda (409 `aud_ia_confidencial`). Cada propuesta queda en la auditoría
encadenada con la huella del pedido y de la respuesta, la clasificación y si fue local (nunca el texto). La persona
añade las preguntas al borrador (constructor: «Proponer preguntas con IA») o crea hallazgos y acciones por las rutas
de siempre, con su SoD (revisión: bloque de IA). Interruptor en Auditorías › Escalado (junto al planificador).

### 16.5 GRC, RGPD, retención, privilegios y BPM

- **Auditoría encadenada**: cada módulo sigue escribiendo la suya (PIR, evaluaciones, ALM, formularios públicos,
  Service Desk); la IA, la suya (§16.4); la migración deja su informe en el registro de Alembic.
- **RGPD**: la copia de la persona incluye `form_submissions` (lo que respondió en `frm_envios`); en la supresión se
  conserva como registro de su módulo (la ficha se seudonimiza aparte). Los envíos públicos son de personas de fuera
  y siguen con el envío. **Retención**: tipo `formularios_envios` en `app/db/bloqueo_legal.py` (solo los envíos cuyo
  registro de origen ya no existe; mientras existe, siguen su suerte) con su texto es/en/zh; borrar una PIR borra su
  envío.
- **Privilegios**: las rutas de cada módulo no cambian de capacidad; las de IA, en la tabla de §16.4 (+4 de escritura:
  `RUTAS_ESPERADAS` 1576 → 1580). **SoD**: la IA no confirma nada; las reglas de siempre se aplican al confirmar.
- **Multitenant**: todo por `organization_id` (RLS de `frm_envios` por `env.py`); la plantilla de un módulo es de la
  empresa del registro.
- **BPM**: proceso lineal nuevo `audit_ai_assist` («Propuestas de IA en auditorías», 7 pasos, es/en/zh, backend,
  `pages/bpm/catalogo/` y `procesos_de_modulo.py`): 74 lineales.
- **Errores** (es/en/zh, `scripts/codemods/errores_con_codigo/formularios_f7.json` y a mano en
  `app/core/codigos_de_error.py` y `err_srv`): `frm_respuestas_incompletas`, `aud_ia_desactivada`,
  `aud_ia_confidencial`, `aud_ia_respuesta_no_valida`.

### 16.6 Migración 242: qué hace y cómo se deshace

Copia, en este orden, desempeño (plantilla por ciclo con las preguntas de mismo id; envío por evaluación con
respuestas), PIR (plantillas y revisiones; versión por contenido distinto), actas, formularios públicos y Service
Desk (campos y valores por ticket). **Comprueba** que lo que da de vuelta el adaptador congelado es igual al origen
(con los valores por defecto de cada módulo). Un envío que ya existía (lo escribió la aplicación nueva antes de la
migración) es más reciente: se conserva y no se compara. Si algo no cuadra, `MigracionNoCuadra` con el detalle y **no
se borra nada**. Solo entonces: `regla_json` sin `fields`, fuera las filas `sd.ticket.dynamic_fields.*` copiadas,
`review_questions`, `performance_reviews.answers_json`, `criterios`/`preguntas` de `pir_revisiones` y
`pir_plantillas`, `alm_actas.checklist`, `public_forms.fields_config` y `public_form_submissions.extra_fields`.
**Deshacer**: recrea columnas y tabla, copia de vuelta desde el motor (mismos ids), devuelve los campos a
`regla_json` y los valores a `app_settings`, y borra los envíos y las plantillas de los cinco usos. Las funciones de
conversión van **congeladas** en la migración (copia de los adaptadores; un test comprueba que son las mismas).

### 16.7 Lo que queda

Nada del plan del módulo. Las tres mejoras que se apuntaron aquí se cerraron el 01-12-2026 (§16.8): la captura del
checklist de actas con `CampoDePregunta` en los modales de ALM; traducir con el traductor del motor los textos de los
cuestionarios de módulo; y traducir con IA (el servicio de traducción de la empresa, que va al proveedor del Hub con
su glosario, caché y tope). La IA que *propone respuestas* llegó el 09-12-2026 solo para la PIR y la ejecución de
auditorías, por decisión del usuario (PENDIENTE 49, §16.9); en desempeño, actas y formularios públicos sigue sin
hacerse, a propósito y con bloqueo explícito (ver §16.8.6).

### 16.8 Cierre de F7 (01-12-2026): lo que quedó fuera, completado

**Hecho el 01-12-2026; probado en la prueba general del 01-12-2026** (tests escritos: `tests/test_formularios_f7_cierre.py` y el caso nuevo de
`frontend/src/__tests__/AlmFases13.test.tsx`; ejecutados en la prueba general del 01-12-2026). **Sin migración**: no cambia ningún
modelo (la cabeza sigue donde la dejen las demás tareas). Las funciones nuevas de los adaptadores
(`pir_desde_editor`, `pir_combinada`) van al final del fichero y no tocan la copia congelada de la 242.

#### 16.8.1 Actas de ALM: el checklist con el ejecutor común

- `GET /alm/acts/checklist` (`alm.consultar`, `alm_actas.formulario_de_acta`): la definición de la plantilla
  `acta_alm` del catálogo de formularios. Si la vigente es la de la configuración (`ALM_HANDOVER_CHECKLIST`), esa
  versión; si la configuración cambió y aún no hay acta con ella, la definición normalizada que se publicará con la
  primera (`version_id` nulo). No escribe nada.
- Los modales de **asignar** (`AsignarModal`), **devolver** (`CerrarAsignacionModal`) y **registrar la recepción de una
  devolución** (Altas y bajas) pintan el checklist con `RellenarFormulario` (`ChecklistDeActa` y
  `useFormularioDeActa` en `components/alm/almFases.tsx`): cada elemento «OK / no OK» (selección segmentada del kit) y
  un comentario. Los códigos conocidos se ven con su texto de la interfaz (`alm.chk_<código>`); los añadidos a mano,
  como se escribieron. Al servidor va la forma de siempre (`[{item, ok, note}]`, `checklistDeActa` en
  `lib/formularios/modulos.ts`): sin marcar o «no OK» es `ok: false`, como la casilla sin marcar.
- **Mejora documentada**: la recepción de una devolución desde Altas y bajas no pedía checklist y el acta salía con
  todo sin marcar; ahora lo pide (si las actas están activas). «Mis equipos» enseñaba el código del elemento; ahora su
  texto.
- Fuera `EditorDeChecklist` y la clase `.almf-checklist__fila`.

#### 16.8.2 Plantillas de PIR con el constructor común

- `GET /pir/plantillas` trae `formulario` (versión vigente y definición con los textos en cada idioma);
  `POST`/`PUT /pir/plantillas` aceptan `formulario` (gana a `criterios`/`preguntas`, que siguen valiendo para la API).
  El servidor aplica las reglas del módulo (`adaptadores.pir_desde_editor`): criterios con las opciones sí / parcial /
  no y sus puntos (no se editan), sin N/A; preguntas de respuesta libre; texto obligatorio en algún idioma (422
  `pir_plantilla_no_valida`); textos e idiomas como el motor (422 `frm_contenido_no_valido`).
- Pantalla (Configuración › PIR, `ConfigPir`): dos `EditorDeLista` (criterios y preguntas) con el mismo idioma de
  edición, texto y ayuda por idioma, orden y obligatoriedad. **Mejora documentada**: un criterio puede marcarse como no
  obligatorio (antes todos lo eran; «faltan criterios» lo dice la evaluación común). «Cargar las de fábrica» trae ITIL 4
  / PMBOK **en los tres idiomas** (`de_fabrica(...)["formulario"]`).
- **Congelado** (las reglas de siempre): cada guardado con otro contenido publica una versión nueva y la marca
  vigente; las PIR ya programadas siguen con la suya **sea cual sea su estado**; una PIR solo cambia su propio
  cuestionario mientras está abierta (`programado`/`en_curso`, `puede_editar`). Nuevo: la PIR nueva apunta a la versión
  vigente de su plantilla **tal cual** (`resolver` devuelve `version_id`; antes se rehacía en un idioma y salía otra
  versión), y añadir criterios a una PIR conserva las traducciones de lo que no cambia (`pir_combinada`).

#### 16.8.3 Cuestionarios de ciclo de evaluación con el constructor común

- `GET /performance/cycles/{id}/formulario` (quien ve el ciclo, como `GET …/questions`) y
  `PUT /performance/cycles/{id}/formulario` (`evaluaciones.gestionar`): el cuestionario entero desde `EditorDeLista`
  (`motor.guardar_formulario`): mismos ids para lo que sigue, se quita lo que falta, el orden es el de la lista, la
  clase del módulo se deduce del tipo (escala conserva `rating_5`/`rating_10`/`scale_likert`; nueva, por su máximo) y
  los textos y ayudas van por idioma. Solo tipos del módulo (escala, sí/no, texto corto y largo; si no, 422).
- **Congelado como siempre**: solo con el ciclo en borrador (400 `preguntas_solo_borrador`); al activarlo, publicado y
  congelado. La pantalla lo enseña en solo lectura fuera de borrador o a quien no gestiona.
- Textos por idioma en todo el módulo: `serialize_question` trae `textos`/`ayudas`; el formulario de evaluación pinta
  el idioma de quien responde; las rutas de una en una (`PATCH /performance/questions/{id}`) cambian el texto del
  idioma de la empresa **sin borrar las traducciones**; la siembra por defecto escribe los tres idiomas
  (`evaluacion.pregunta.*`) y el clonado copia las traducciones.
- Fuera el modal propio de pregunta y, de `pages/evaluaciones/compartido.tsx`, `QUESTION_KINDS`, `KIND_LABEL` y
  `QuestionPayload` (sin uso). Sus textos de la interfaz se quedan en los catálogos de idiomas (sin uso, no molestan;
  no se tocan para no pisar a la tarea que está pasando textos a i18n).

#### 16.8.4 Listas sin N+1

- `modulos.definiciones(db, ids, org)`: las definiciones de varias versiones en dos consultas (secciones y preguntas),
  iguales a las de `definicion`.
- Evaluaciones: `motor.respuestas_y_resultados` (una consulta de envíos y dos de definiciones) y
  `serialize_reviews`; las cinco listas (`/cycles/{id}/reviews`, `/my-reviews`, `/users/{id}/history`,
  `/campaigns/{id}/reviews` —ahora con las personas en la misma consulta, `reviews_de_campana`—) ya no leen envío y
  definición evaluación a evaluación; `respuestas_por_evaluacion` (agregados 360) y `preguntas_por_ciclo` (histórico
  360) también en bloque. Lo mismo en los envíos de un formulario público (`extra_fields_de`).

#### 16.8.5 Traducir los cuestionarios de módulo con el traductor del motor

- `traduccion.traducir_definicion`: **propuesta** (no guarda) de los textos que faltan en cada idioma desde el idioma
  en que se escribieron (el de la empresa): catálogo local (si el origen es el castellano) y, si se marca, el servicio
  de traducción de la empresa (canal `editor`: proveedor del Hub, glosario, caché, tope de gasto, registro de uso; si
  está apagado, nada sale). Queda en la auditoría encadenada (`TRANSLATE`, con la huella del contenido, nunca el texto).
- Rutas (solo proponen): `POST /pir/plantillas/traducir` (`pir.administrar`),
  `POST /performance/cycles/{id}/formulario/traducir` (`evaluaciones.gestionar`, ciclo en borrador) y
  `POST /forms/traducir` (`portal.formularios`). Pantalla común `components/formularios/TraducirModulo.tsx` en las
  tres: la persona revisa la propuesta en el constructor y guarda por la ruta de su módulo.

#### 16.8.6 Lo que no se hace (y por qué)

**Autocompletar respuestas con IA** en los cuestionarios de módulo no se ha hecho: rellenar con IA una evaluación de
desempeño es una decisión automatizada sobre personas (RGPD art. 22; empleo es uso de alto riesgo en el Reglamento
europeo de IA); en actas de ALM y formularios públicos responde una persona sobre hechos que la IA no conoce; en PIR
tendría sentido (proponer criterios a partir del cambio, sus incidencias y la marcha atrás) pero exige una función
propia del Hub, su clasificación y su SoD. Queda como decisión del usuario, no como hueco técnico.

**Decisión del usuario (PENDIENTE 49, 09-12-2026):** sí en la PIR y en la ejecución de auditorías, siempre como
propuesta que una persona acepta o edita; **nunca** en desempeño, actas ni formularios públicos. Hecho en §16.9.

#### 16.8.7 GRC, RGPD, privilegios y BPM

- **Privilegios**: +4 rutas de escritura con capacidad literal (`RUTAS_ESPERADAS` 1580 → 1584): `PUT` y `POST …/traducir`
  del ciclo, `POST /pir/plantillas/traducir`, `POST /forms/traducir`; dos lecturas nuevas (`GET /alm/acts/checklist`,
  `GET /performance/cycles/{id}/formulario`). Multitenant: todo por la empresa del usuario (el ciclo se busca con su
  empresa; 404 si no es suyo).
- **Auditoría**: guardar el cuestionario de un ciclo (`UPDATE review_cycle_questions`, antes y después); la plantilla de
  PIR como siempre (sin la definición entera: su versión); las traducciones propuestas (`TRANSLATE`).
- **RGPD y retención**: sin cambios (no hay datos personales nuevos; los envíos siguen como en §16.5).
- **BPM**: el proceso `audit_template_publication` describe ya que las plantillas de los módulos usan el constructor
  común y el traductor del motor (es/en/zh y backend).
- **Errores**: ninguno nuevo (`frm_contenido_no_valido`, `pir_plantilla_no_valida`, `preguntas_solo_borrador`,
  `no_encontrado`).


### 16.9 La IA propone respuestas en la PIR y en auditorías (PENDIENTE 49, 09-12-2026; migración 281)

**Dónde sí y dónde nunca.** Un solo servicio, `app/services/formularios/ia_respuestas.py`, para los dos usos
permitidos (`USOS_CON_IA = ("auditoria", "pir")`). `exigir_uso` da **403 `frm_ia_prohibida`** para `desempeno`,
`acta` y `publico` (lista explícita `USOS_SIN_IA`) y para cualquier otro uso del motor. Vigilante
`tests/test_ia_propone_respuestas_2026_12_09.py`: solo cinco ficheros del backend usan el servicio (el propio, la PIR
y Auditorías), solo existen las dos rutas `…/ia/respuestas`, ninguna ruta de desempeño, actas o públicos tiene `/ia`,
y el panel de la interfaz solo lo pintan la ficha de PIR y el ejecutor de auditorías.

| Ruta | Capacidad | Quién y cuándo |
|---|---|---|
| `POST /auditorias/{id}/ia/respuestas` | `auditorias.ejecutar` | Solo el auditor que la ejecuta, en curso, con la IA de auditorías activada (`aud_configuracion.ia_activada`). Si la persona auditada está fuera de la finalidad IA (limitación del art. 18 o sin consentimiento, `rgpd_tratamiento`), **409 `frm_ia_rgpd`** y no se manda nada. |
| `POST /pir/{id}/ia/respuestas` | `pir.ver` | Quien puede editar la PIR (abierta), con la IA de PIR activada (`pir_configuracion.ia_activada`, migración 281; si no, **409 `pir_ia_desactivada`**). |

Cuerpo opcional `{idioma, todas}`. Respuesta: `{propuestas: [{pregunta, valor, comentario, motivo}], descartadas,
token}`.

**Qué se propone.** Solo preguntas **visibles**, **sin responder** (salvo `todas`) y de los tipos que se pueden
proponer (`ok_nok_na`, `si_no_na`, `escala`, `opcion_unica`, `opcion_multiple`, `numero`, `texto_corto`,
`texto_largo`, `fecha`): fotos, adjuntos, firmas, ubicación, códigos leídos, personas y muestreos son hechos del
sitio, no los inventa la IA. Cada valor se valida con la **misma calificación del motor** (`evaluar._calificar`): el
que no vale se descarta (se cuenta en `descartadas`), no se arregla. En la PIR solo los criterios llevan comentario.

**Nada se guarda sin la persona.** Pedir la propuesta no toca el formulario. El panel común
`components/formularios/RespuestasConIa.tsx` (solo kit: `Card`, `Aviso`, `Button`, `StatusBadge`) enseña cada
propuesta con el texto de la pregunta y el valor legible (nunca claves), su comentario y el porqué; «Aceptar» la pone
en el formulario como si la hubiera escrito la persona (que puede editarla), «Descartar» la quita. En la PIR se guarda
con «Guardar»; en la auditoría, con el guardado automático de siempre (la aceptación es la acción de la persona).

**Rastro en la cadena de auditoría** (recurso `pir` o `auditorias`):

- `IA_PROPUESTA`: `propuesta_id`, uso, clasificación, si fue local y qué proveedor, huella del pedido, descartadas y,
  por pregunta, la **huella** SHA-256 de (valor, comentario) y el **valor** si es de respuesta cerrada (opciones,
  sí/no, número, escala, fecha). El texto libre, solo su huella (puede llevar datos personales).
- `IA_DECISION` al guardar por la ruta de siempre (`PATCH /pir/{id}` o `PUT /auditorias/{id}/respuestas` con
  `ia = {token, preguntas}`): qué preguntas tomadas de la propuesta se **aceptaron** tal cual y cuáles se
  **editaron** (con la huella de lo guardado). Lo que nunca se tomó queda solo como propuesto. El `token` va firmado
  (HMAC con la `SECRET_KEY`) con la empresa, la ficha y la persona: otro, alterado o de otra ficha da **422
  `frm_ia_propuesta_no_valida`**.

**Gobernanza.** Todo por `call_ai` (funciones `pir` y `auditorias` del Hub: proveedor y modelo por función, nunca uno
fijo; guardarraíles; **tope de gasto diario** de la empresa: si se agota no hay propuesta ni rastro de ella; uso y
coste en `ai_usage_logs`). **D6** con la regla única `conocimiento.proveedores.para_clasificacion`: la auditoría
cuenta como `interno` o la más alta de sus evidencias; la PIR, `interno`; por encima del tope de la empresa, solo un
proveedor local sin respaldo y, si no hay, **409 `frm_ia_confidencial`** sin llamar. **RGPD** (finalidad IA): sin
nombres de personas (ni responsable, participantes o interesados; de la satisfacción, solo la media); las incidencias
de la PIR cuyo solicitante tiene limitación o no consintió no se mandan y la cadena cuenta cuántas se quitaron
(`RGPD_TRATAMIENTO_EXCLUIDO`, sin decir quiénes). Las propuestas no crean datos personales nuevos: lo aceptado es una
respuesta más del módulo (su retención, bloqueo legal y copia RGPD de siempre).

**Privilegios.** +2 rutas de escritura (`RUTAS_ESPERADAS` 1559 → 1561). SoD: la IA no aprueba ni envía nada; las
reglas de cada módulo se aplican al enviar, aprobar o revisar. **BPM**: proceso lineal `form_ai_answers` (7 pasos,
es/en/zh), en los módulos `auditorias` y `pir`. **Errores** (es/en/zh, `scripts/codemods/errores_con_codigo/
ia_que_propone.json`): `frm_ia_prohibida`, `frm_ia_confidencial`, `frm_ia_respuesta_no_valida`,
`frm_ia_propuesta_no_valida`, `frm_ia_rgpd`, `pir_ia_desactivada`. Pruebas: 14 en
`tests/test_ia_propone_respuestas_2026_12_09.py` (dobles de la IA: la prueba con un proveedor real va con el 47/62) y
`frontend/src/__tests__/RespuestasConIa.test.tsx`.

## 17. En campo: QR del ámbito, fotos anotadas, vídeo comprimido, externos sin conexión, in situ y paneles (PENDIENTE 37)

**Hecho el 09-12-2026.** Cierra lo que F4–F6 dejaron fuera (§13.9, §14.9, §15.8). La sesión de la PWA sin red sigue
como decidió el usuario (`docs/DECISIONES.md` §2: no se guarda; sin red no se abre). **Migración
`274_auditorias_en_campo`** (padre `275_favoritos_de_documentos`, la cabeza al subir; una sola cabeza), solo aditiva, autónoma e
idempotente; probada ida y vuelta en SQLite (los tests y, como `scripts/migrar.py`, sobre el esquema entero: esquema de
los modelos + `stamp head` → `downgrade` a la anterior quita las 7 columnas y el índice → `upgrade head` las vuelve a poner):

| Tabla | Columnas | Para qué |
|---|---|---|
| `aud_configuracion` | `video_max_kb` (51 200), `in_situ_si_rojo` (no), `in_situ_dias` (30) | Tope del vídeo y auditoría in situ automática |
| `aud_auditorias` | `origen_auditoria_id` (FK a sí misma, `SET NULL`, índice), `ambito_qr_en`, `ambito_qr_coincide` | In situ ↔ autoevaluación; QR leído en el sitio |
| `aud_copias_sin_conexion` | `externo` | Copia sin conexión de una persona de fuera (clave seudónima, como `respondida_por_externo`) |

### 17.1 Ámbitos y su QR (leer el QR con la cámara)

**Medido antes:** `aud_ambitos.codigo_qr` existía desde la 225, pero el árbol solo se creaba en los tests
(`datos.crear_ambito` sin ruta ni pantalla) y ningún ámbito tenía QR: el paquete del móvil llevaba siempre `null`.

- **Pestaña «Ámbitos»** de `/auditorias` (`components/auditorias/Ambitos.tsx`, solo kit): árbol con código, nombre,
  nivel (`aud.nivel_*`), responsable y estado. Con `auditorias.administrar`: alta (cada ámbito nace con su QR), cambios
  (nombre, código —único por empresa, 409 `aud_ambito_codigo_repetido`—, nivel, responsable, activo; el padre no se
  mueve: cambiaría la ruta materializada del subárbol) y **QR nuevo** (el anterior deja de valer). Todos los que ven el
  módulo imprimen la **etiqueta** (SVG con `qrcode`, la librería que ya usa el MFA; sin dependencias nuevas).
- **El QR** lleva la dirección `<FRONTEND_URL>/auditorias/qr/<código>` (código aleatorio de 18 bytes,
  `secrets.token_urlsafe`). Leído con la cámara del sistema abre **`/auditorias/qr/:codigo`**
  (`pages/auditorias/QrDelAmbitoPage.tsx`, `auditorias.ver`): el ámbito y las auditorías suyas que esta persona tiene
  por hacer, con «Abrir» (ficha) o «Móvil» (ejecutor sin conexión), que llevan lo leído en `?qr=`.
- **Leer QR dentro de la aplicación** (`components/auditorias/LectorQr.tsx`): cámara trasera (`getUserMedia`) y el
  lector del propio navegador (`BarcodeDetector`); la imagen ni se guarda ni sale del dispositivo. En la bandeja («Leer
  QR» → la pantalla del QR), en la ficha y en el ejecutor móvil (antes de empezar o mientras está en curso) y en el
  ejecutor de fuera si el ámbito tiene QR. Donde el navegador no trae lector (Safari de iOS, Firefox) se dice y la vía
  es la cámara del sistema (abre la pantalla del QR y de ahí la auditoría con `?qr=`). No se añadió una librería de
  lectura de QR: el permiso para nuevas dependencias se denegó en esta ronda.
- **Comprobar el sitio**: el dispositivo **nunca conoce el código**: la ficha (`ambito_qr_huella`), el paquete del
  móvil (`ambito.qr_huella`, antes `codigo_qr`) y la ficha de fuera llevan su SHA-256 y comparan lo leído al momento
  (aviso «QR comprobado» o «no es el de esta auditoría»). Lo leído va con **empezar o enviar** (`ambito_qr: {codigo,
  leido_en}`; sin conexión, en la operación de la cola) y lo **vuelve a comparar el servidor**
  (`ambitos.comprobar`, `secrets.compare_digest`): `ambito_qr_en`, `ambito_qr_coincide` y, en la cadena, `ambito_qr:
  coincide|no_coincide` en el START o el SUBMIT. La ficha lo enseña («Leído en el sitio el …»).
- **Rutas** (`app/api/v1/endpoints/auditorias_en_campo.py`, montado antes de `/{auditoria_id}`): `GET /ambitos`,
  `GET /ambitos/qr/{codigo}`, `GET /ambitos/{id}/qr` (`auditorias.ver`); `POST /ambitos`, `PATCH /ambitos/{id}`,
  `POST /ambitos/{id}/qr` (`auditorias.administrar`). Errores: `aud_ambito_codigo_repetido`, `aud_ambito_sin_qr`.

### 17.2 Anotar la foto (difuminar caras) y vídeo comprimido en el dispositivo

- **Toda foto se revisa antes de guardarla** (`components/formularios/AnotarFoto.tsx`, desde `CampoDePregunta`, así
  que vale en el ejecutor web, el móvil sin conexión y el de fuera): **Difuminar** (arrastrar o tocar: pixelado por
  bloques de ~1/12 de la zona, `fotos.pixelar`, irreversible en la foto que se guarda) y **Marcar** (a mano), con
  deshacer. «Usar la foto» sin tocar nada la sube tal cual; con cambios, la evidencia queda `anotada` (columna de F2 que
  nadie rellenaba) y la cadena lo dice. La imagen se vuelve a dibujar: sin EXIF.
- **Vídeo** (`fotos.comprimirVideo`): se vuelve a grabar en el dispositivo (lienzo + `MediaRecorder`, lado ≤ 1280 px)
  con la tasa que lo deja bajo `video_max_kb` (`tasaDeVideo`); si el navegador no puede o no gana nada, se queda el
  original. El servidor hace cumplir el tope (413 `aud_video_demasiado_grande`, como `aud_foto_demasiado_grande`), en
  las tres vías y en las copias. `prepararEvidencia` es lo que hacen los tres ejecutores antes de subir; la ficha trae
  `politica_evidencias` (fotos y vídeo) para el ejecutor web. Configuración: «Tamaño máximo de vídeo (KB)» en la
  pestaña Sin conexión (0 = sin tope propio; 0–512 000).

### 17.3 Sin conexión para quien ejecuta desde fuera

- El auditor externo por enlace y las personas del proveedor o del cliente en sus portales trabajan con la **misma
  copia local cifrada y la misma sincronización** que dentro. `almacenSinConexion.ts` pasa a una clase
  (`AlmacenDeAuditorias`): la de la **sesión** (las funciones de siempre, misma API) y una por **persona de fuera y
  empresa** (`almacenDeFuera`), nombrada con la huella que da el servidor (`ficha.almacen` = `ext-` + SHA-256 de
  empresa y clave del externo: ni ids ni datos personales en el nombre de la base). Así la sincronización de dentro
  nunca sube lo de fuera ni al revés. `sincronizar.ts` recibe la copia (por defecto la de la sesión).
- **En el ejecutor de fuera** (`EjecutorExterno.tsx`): con red y sin nada esperando, cada paso va por la red como
  antes; si no hay red, o se corta, o ya hay algo esperando (para no desordenar), empezar, respuestas, evidencias,
  firma y enviar se guardan **cifrados** en esa copia (la ficha es el paquete: `paqueteDeFuera`, caduca a los
  `dias_copia_local`) y suben solos al volver la red por las rutas de su canal (`clienteDeCanal`). Se ve «N por subir»
  y «Subir ahora». Sin red la página no se abre (misma decisión que dentro): lo guardado sube al volver a abrirla con
  red. Sin IndexedDB o sin cifrado (modo privado, sin TLS) se dice y hace falta red.
- **Servidor**: las rutas de fuera (enlace, portal del proveedor, portal de clientes) aceptan el bloque `sin_conexion`
  y lo dejan en la cadena (`SYNC_OFFLINE`, `externos.registrar_sincronizacion_externa`: dispositivo, lote, captura y
  sincronización); enviar repetido tras sincronizar devuelve la ficha. **Conflicto** (otra persona de la entidad la
  envió, cambió de estado o la empresa la anuló) → la copia se **deposita** por el canal (`POST
  …/{id}/sin-conexion/copias`, idempotente por clave, también con la auditoría anulada para que no se pierda nada) con
  sus ficheros (`…/copias/{copia}/ficheros`, a Documentos con la clasificación de una evidencia;
  `externos_sin_conexion.py`). Dentro sale en «Copias en el servidor» con el nombre de la entidad (`de_fuera`); no se
  aplica desde dentro (la haría la persona de fuera, que ya no puede escribir en ella: 403) y se descarta con motivo
  (queda como registro). Aviso `aud.aviso.copia_sin_conexion` al responsable y a quien la creó.

### 17.4 Auditoría in situ desde la autoevaluación (BPM `supplier_audit`)

- **A mano** (`POST /auditorias/{id}/in-situ`, `auditorias.gestionar`; botón «Auditoría in situ» en la ficha): desde
  una autoevaluación de **proveedor o cliente** enviada, en revisión o cerrada (si no, 409 `aud_in_situ_no_aplica` o
  `aud_estado_no_permite`). Nace **por dentro** con el mismo formulario (la versión congelada de la autoevaluación:
  se comprueba en el sitio lo declarado; o la plantilla elegida), el mismo ámbito (el que apunta al proveedor o
  cliente) y el mismo responsable; tipo de la familia del destino (por defecto el de esa clave o el primero activo);
  fecha prevista la pedida o hoy + `in_situ_dias`; auditor opcional con la independencia y la SoD de siempre. Una viva
  por autoevaluación (409 `aud_in_situ_ya_existe`; anulada, se puede volver a crear). Las dos fichas se enlazan por
  código («Nace de la autoevaluación», «Auditoría in situ»).
- **Sola** (`in_situ.si_hace_falta`, al enviar una autoevaluación desde fuera): si la empresa lo pide
  (`in_situ_si_rojo`, en Externos y portales › configuración) y llega con semáforo **rojo**, se crea igual sin auditor,
  con el actor «sistema» en la cadena, y se avisa al responsable y a quien la asignó (`aud.aviso.in_situ`, es/en/zh).
  Sin tipo de la familia no se crea y queda constancia (`SKIP`); nunca rompe el envío.

### 17.5 Paneles predefinidos (motor analítico)

`app/data/analitica/informes.yaml` (versión 3) trae los cuatro paneles de la propuesta §4.8, solo con métricas del
catálogo (`auditorias.gestionar`; mientras no estén certificadas el informe lo dice): `aud_panel_direccion`
(cumplimiento del plan, nota media, % en rojo, hallazgos abiertos, acciones vencidas, eficacia, escalados abiertos),
`aud_panel_calidad` (hallazgos por clasificación, NC repetidas, acciones por clase, eficacia por método, nota por mes),
`aud_panel_planta_lpa` (cumplimiento y auditorías por capa, vencidas y hallazgos por ámbito, NC repetidas) y
`aud_panel_proveedores` (lo hecho fuera, nota y % en rojo por familia, hallazgos y vencidas por tipo). Salen en
Informes con los demás de sistema.

### 17.6 GRC, RGPD, retención, privilegios, multitenant y BPM

- **Cadena**: alta y cambios de ámbito (`CREATE`, `UPDATE ambito` con antes y después), QR nuevo (`UPDATE ambito_qr`
  con la **huella**, nunca el código), lectura de un QR (`VIEW ambito_qr`), `ambito_qr` en START/SUBMIT, `anotada` en
  las evidencias de fuera, `SYNC_OFFLINE`/`CONFLICT_OFFLINE` de fuera, la in situ (`CREATE` con `in_situ_de`; sola,
  actor «sistema») y la configuración (antes/después).
- **RGPD**: fotos, vídeos y ubicación siguen siendo dato personal; difuminar es minimización (art. 5.1.c) y queda
  registrado. Las copias sin conexión de fuera entran en la copia del externo (`audit_external_offline_copies`) y su
  supresión seudonimiza `externo`, quita el dispositivo y la ubicación de sus evidencias (salvo bloqueo legal
  `auditoria_copias_sin_conexion`); las respuestas se conservan como registro (art. 17.3.b/e). La cámara del lector de
  QR no guarda ni envía imagen. `origen_auditoria_id`, `ambito_qr_*` y `video_max_kb` no son datos personales.
- **Retención**: sin tipos nuevos (las copias de fuera siguen en `auditoria_copias_sin_conexion`, sus ficheros en
  Documentos; la copia local de fuera caduca a los `dias_copia_local`).
- **Privilegios**: +6 rutas de escritura con guarda (`RUTAS_ESPERADAS` +6, medido y listado: 1553 con las del 39 y el 40), +2 del portal
  de clientes con su sesión y +2 sin sujeto del enlace (`RUTAS_ANONIMAS` 116 → 118; docs/seguridad/rutas_anonimas.md).
  La copia por enlace solo dentro de su alcance (con anuladas solo para depositar).
- **Multitenant**: todo por la empresa del usuario o del acceso; ámbito, código QR o copia de otra empresa = 404.
  `audit_tenant_isolation.py --strict`: 0 entradas nuevas.
- **BPM**: `supplier_audit` (último paso: in situ desde la autoevaluación, a mano o sola en rojo, mismo formulario y
  ámbito) y `audit_execution` (paso 4: foto revisada, vídeo comprimido, QR del ámbito y sin conexión también fuera),
  backend y es/en/zh; mismos pasos en número.

### 17.7 Tests

`tests/test_auditorias_en_campo.py` (15): ámbitos y QR (alta, código repetido, etiqueta SVG, QR nuevo que invalida el
anterior, leer por código o dirección, nada del código en la cadena; otra empresa, 404), QR comparado por el servidor y
huella en el paquete, tope del vídeo y foto anotada, in situ a mano (403 sin permiso, no aplica, una viva) y sola en
rojo (actor sistema, una vez), externos sin conexión (registro, depósito idempotente con la auditoría anulada, fichero,
nombre de la entidad, no se aplica dentro, se descarta, RGPD), paneles (métricas y dimensiones del catálogo), migración
274 (autónoma, una cabeza, ida y vuelta) y códigos. `frontend/src/lib/auditorias/enCampo.test.ts` (8): pixelado,
tasa del vídeo, nombre del fichero, QR por huella, copia de fuera separada de la de la sesión y sincronización por el
canal con depósito. Ajustados: `test_auditorias_f0.py` y `test_auditorias_f4.py` (columnas de la 274),
`test_auditorias_f5.py` (informe de supresión), `test_guardas_deniegan.py` (1550) y
`test_rutas_anonimas_contexto_2026_11.py` (118).
