# Auditorías de todo tipo y motor de formularios común — manual técnico

**Estado (30-11-2026):** fases **F0, F1, F2, F3 y F4 hechas**. F0: datos, migración, unificación con Certificaciones,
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
Sin probar: los tests están escritos (`tests/test_auditorias_f0.py`, `tests/test_formularios_f1.py`,
`tests/test_auditorias_f2.py`, `tests/test_auditorias_f3.py`, `tests/test_auditorias_f4.py`,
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
| `aud_accesos_registro` | Lo que consulta cada acceso (recurso, IP, momento). | — |

`aud_auditorias`, `aud_hallazgos`, `aud_acciones`, `aud_accesos` y `aud_accesos_registro` llevan la columna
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

Las rutas de Certificaciones son **alias durante una fase** y se retiran en F6 (D2); `certificaciones.auditar`
sigue valiendo en ellas. `cert_auditores` y `cert_entidades` se quedan (son del dominio de certificación) y el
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
- `plantillas/*.yaml`: 8 plantillas (`cinco_s`, `lpa` con el banco `lpa_proceso`, `iso9001_interna`, `iso14001`,
  `iso45001`, `gemba`, `proveedor`, `inspeccion_seguridad`), redacción propia (no reproduce las normas).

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
`lpa_escalation` (§12.8; 58 lineales); `supplier_audit` sigue para F5.

## 9. Lo que queda (F2–F7)

- **F1** — ✅ hecha el 30-11-2026 (sin probar): ver §10.
- **F2** — ✅ hecha el 30-11-2026 (sin probar): ver §11.
- **F3** — ✅ hecha el 30-11-2026 (sin probar): ver §12.
- **F4** — ✅ hecha el 30-11-2026 (sin probar): ver §13.
- **F5** — externos y portales: accesos en modo `ejecucion`, autoevaluación de proveedores (alimenta su riesgo),
  auditorías de cliente, 8 idiomas del portal, proceso `supplier_audit`.
- **F6** — analítica (`ana_v_*`, métricas), controles del informe de cumplimiento, retirar los alias de rutas de
  Certificaciones y `AuditoriasCert.tsx` sobre la bandeja única, vigilantes.
- **F7** — pasar al motor los otros cinco formularios y la IA (D11).

## 10. F1 — motor de formularios: constructor, versiones, biblioteca, bancos, norma y traducción

**Hecha el 30-11-2026, sin probar** (tests escritos: `tests/test_formularios_f1.py` y
`frontend/src/lib/formularios/evaluar.test.ts`; se ejecutan en la prueba general). **Sin migración**: las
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

### 10.11 Tests escritos (sin ejecutar)

`tests/test_formularios_f1.py`: paridad (todos los casos del fichero común), validación (ciclos, referencias,
formas, tipos, pesos, textos por idioma), normalizar, diferencias, ciclo completo por la API (crear, guardar,
no publicar con errores, publicar, congelada, nueva versión, diferencias, evaluar, auditoría encadenada),
inmutabilidad por el ORM, borrar/retirar/duplicar/exportar/importar, biblioteca sembrada, segregación,
capacidades (403) y aislamiento (404), bancos, generar desde norma y traducir, títulos de dominio iguales que la
interfaz, BPM, rutas y códigos de error. `frontend/src/lib/formularios/evaluar.test.ts`: los mismos casos.
Ajustados: `tests/test_bpm_catalogo_traducible.py` (53 lineales), `pages/bpm/catalogo/lineales.test.ts`,
`tests/test_guardas_deniegan.py` (1514).

### 10.12 Lo que no entra en F1

La imagen del estándar se guarda y se valida (documento de la empresa), pero subirla desde el constructor llega
con el ejecutor (F2). Las etiquetas de riesgo se conservan si vienen (semillas, importación) pero no se editan en
pantalla todavía. La IA para redactar o sugerir preguntas es de F7 (D11); en F1 solo la traducción opcional por el
servicio común.

## 11. F2 — ejecución web, puntuación, hallazgos y acciones, informe, bandeja única, API y menú

**Hecha el 30-11-2026, sin probar** (tests escritos: `tests/test_auditorias_f2.py`; se ejecutan en la prueba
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
  y preventivas); antes, 409 `aud_verificacion_antes_de_plazo`.
- **Destino (D12)**: `riesgo` (enlaza un riesgo de la empresa o lo crea en el registro de riesgos del proyecto con
  `risk_service.create_risk`) o `mejora` (enlaza o crea una lección aprendida con `lecciones.crear`).
- **Filas de Certificaciones**: corregir, cerrar, acciones, hecha y verificar van por la **fachada de Certificaciones**
  (mismas reglas, una sola lógica por origen hasta F6) y exigen además `certificaciones.auditar`.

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

### 11.10 Tests escritos (sin ejecutar)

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

**Hecha el 30-11-2026, sin probar** (tests escritos: `tests/test_auditorias_f3.py`; se ejecutan en la prueba general).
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
/configuracion/planificacion`. **16 rutas de escritura con guarda**: `RUTAS_ESPERADAS` 1544 → **1560** (contado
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

### 12.9 Tests escritos (sin ejecutar)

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
cumplimiento del plan y de LPA: F6 (sobre estas mismas definiciones).

## 13. F4 — móvil sin conexión (PWA, D7)

**Hecha el 30-11-2026, sin probar** (tests escritos: `tests/test_auditorias_f4.py` y
`frontend/src/lib/auditorias/almacenSinConexion.test.ts`; se ejecutan en la prueba general). **Migración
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
(cambió de estado), `403 aud_no_eres_el_auditor` (se la reasignaron) o 404, todo lo de esa auditoría queda en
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

### 13.8 Tests escritos (sin ejecutar)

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
paquete) y el modo sin conexión para externos (F5).
