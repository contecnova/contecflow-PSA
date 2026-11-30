# Auditorías de todo tipo y motor de formularios común — manual técnico

**Estado (30-11-2026):** fases **F0 y F1 hechas**. F0: datos, migración, unificación con Certificaciones,
semillas, capacidades, GRC y BPM base. F1 (§10): motor de formularios con constructor en pantalla
(`/auditorias/formularios`, sin menú hasta F2), validación completa, evaluación con paridad Python/TypeScript,
versiones congeladas con huella, biblioteca con duplicar e intercambio JSON, bancos, «generar desde norma» y
traducción es/en/zh; API `/api/v1/formularios` (sin migración). Sin probar: los tests están escritos
(`tests/test_auditorias_f0.py`, `tests/test_formularios_f1.py`, `frontend/src/lib/formularios/evaluar.test.ts`) y
se ejecutan en la prueba general.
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
| `auditorias/datos.py` | Configuración con valores por defecto, `siguiente_codigo` sobre la clase base, árbol de ámbitos (crear con ruta, listar, descendientes), lectura de auditorías, hallazgos y acciones de ambos orígenes. |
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
  cambian; las del módulo (auditor ≠ responsable del ámbito, diseñador ≠ publicador) se aplican en F2/F1.

## 7. Capacidades

| Capacidad | Roles | Para |
|---|---|---|
| `auditorias.ver` | internos | Ver las suyas y las de sus ámbitos, hallazgos y acciones. |
| `auditorias.ejecutar` | internos | Rellenar las asignadas. |
| `auditorias.gestionar` | admin, PM, jefe de equipo | Programas, planes, asignación, revisión, cierre, hallazgos y acciones (SoD). |
| `auditorias.plantillas` | admin, PM | Constructor, versiones y publicación. |
| `auditorias.administrar` | admin | Tipos, ámbitos, niveles LPA, escalado, configuración, accesos externos y RGPD. |

En `app/core/capacidades.py` y `frontend/src/permisos/capacidades.ts`. Desde F1, `auditorias.plantillas` y
`auditorias.ver` guardan las rutas de `/formularios` y entran en la sonda de permisos (§10.9); las demás, con
sus rutas (F2).

## 8. BPM

Procesos lineales nuevos (es/en/zh, `PROCESS_CATALOGUE` y `frontend/src/pages/bpm/catalogo/`):
`audit_execution` (ciclo de la auditoría, 8 pasos) y `audit_nonconformity_capa` (hallazgo → no conformidad →
acción, 8 pasos; generaliza `cert_audit_capa`, que se conserva como variante). Catálogo: 66 sembrados, 52
lineales. Los tipos sembrados apuntan a `audit_execution`. F1 añade `audit_template_publication` (publicación de
una plantilla, 7 pasos; §10.5): 67 sembrados, 53 lineales. `supplier_audit`, `audit_program` y `lpa_escalation`
llegan con sus fases (F3, F5).

## 9. Lo que queda (F2–F7)

- **F1** — ✅ hecha el 30-11-2026 (sin probar): ver §10.
- **F2** — ejecución web, puntuación y semáforo, hallazgos → acciones con métodos, destino riesgo/mejora,
  informe PDF, bandeja única (Certificaciones la usa), API `/api/v1/auditorias` (la de `/api/v1/formularios`
  ya está, F1; `RUTAS_ESPERADAS` sube otra vez), sondas de las capacidades, SoD del módulo en `grc_sod_rules`, menú
  «Auditorías» (D1).
- **F3** — planificación (programa anual, RRULE, asignación, LPA, banco aleatorio, vencidas, escalado con el motor
  de políticas, D9), proceso `lpa_escalation` y `audit_program`.
- **F4** — móvil y sin conexión sobre la PWA (D7): Dexie por empresa y persona, cola idempotente, cámara, firma,
  ubicación solo si el tipo la pide (D8).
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
