# Documentos: el gestor documental (manual técnico)

**Estado:** F1 (backend) hecha el 30-11-2026 y probado en la prueba general del 01-12-2026 (tests escritos en
`tests/test_gestor_documental_f1.py`; ejecutados en la prueba general del 01-12-2026). Pantallas en F3. **F2 (índice de
conocimiento y preguntas con cita, backend) hecha el 30-11-2026 y probado en la prueba general del 01-12-2026: §15-§24.** **F3 (pantallas) hecha el 30-11-2026 y probado en la prueba general del 01-12-2026 (tests escritos en `frontend/src/__tests__/gestorDocumentalPantallas.test.tsx`): §25.** **F4 (fusión y retirada
de duplicados: KB, wiki, lecciones y cuaderno en el índice común; una sola KB; D13; papelera de carpetas; valoración;
marca de agua) hecha el 30-11-2026 y probado en la prueba general del 01-12-2026 (tests en `tests/test_fusion_de_conocimiento_f4.py`): §26.** **F5 (portal, medios
con cita por segundo, marca de imágenes y ofimática sin descarga directa, serie única de citas en Nexus y NexusAssist,
ficha de hito, retirada de la compatibilidad, cola `documentos`, docling y texto por idioma; migración 228) hecha el
30-11-2026; probado en la prueba general del 01-12-2026 (tests en `tests/test_gestor_documental_f5.py`): §27.** El gestor queda completo. Propuesta, decisiones y plan:
[docs/propuestas/GESTOR_DOCUMENTAL.md](propuestas/GESTOR_DOCUMENTAL.md) (opción B, decisiones del usuario del
30-11-2026). Manual de uso: README §18.5.

Nombre visible: **«Documentos»**, ruta `/documents` (D15). Es el módulo Documentos de siempre (`documents`,
`document_versions`, `document_permissions`, reserva, aprobación, resumen con IA) ampliado; no hay un segundo
repositorio.

| Pieza | Dónde |
|---|---|
| Modelos | `app/models/documents.py` (`DocumentoTipo`, `DocumentoCarpeta`, `DocumentoPermisoCarpeta`, `DocumentoEnlace` y columnas nuevas) |
| Migración | `alembic/versions/222_gestor_documental.py` (padre `221_informes_y_programas_unicos`; detrás va la `223_retira_gestor_externo` de F0) |
| Servicios | `app/services/documentos/` (`carpetas`, `permisos`, `concesiones`, `tipos`, `versiones`, `papelera`, `enlaces`, `servicio`, `eventos`, `trabajos`, `rgpd`, `comun`) |
| Lo de siempre | `app/services/documents_service.py` (crear, subir, permisos del documento, aprobación) y `app/services/reserva_de_documentos.py` (reserva), que llaman al paquete |
| API | `app/api/v1/endpoints/documentos_gestor.py` (nueva) y `app/api/v1/endpoints/documents.py` (ampliada) |
| Esquemas | `app/schemas/documentos.py`, `app/schemas/documents.py` |
| Tareas | `app/worker.py` (bloque «Gestor documental F1»), docs/WORKER_TASKS.md |
| Tests | `tests/test_gestor_documental_f1.py` |

## 1. Modelo de datos

Todas las tablas nuevas llevan `organization_id` NOT NULL con clave ajena a `organizations`, RLS (la aplica `env.py`
tras el `upgrade`) y los únicos encabezados por la empresa (`tests/test_unicos_por_organizacion.py`).

| Tabla | Columnas clave | Único |
|---|---|---|
| `documentos_tipos` | `clave`, `nombres` {es,en,zh}, `descripciones`, `campos` (metadatos), `clasificacion_minima`, `retencion_dias`, `disposicion` (papelera, aprobar, conservar), `requiere_aprobacion`, `flujo_aprobacion_id`, `revision_meses`, `activo`, `orden` | (empresa, clave) |
| `documentos_carpetas` | `padre_id`, `nombre`, `ruta` (`/id/…/id/`), `profundidad`, `tipo_por_defecto_id`, `clasificacion`, `retencion_dias`, `hereda_permisos`, `entidad`/`entidad_id`, papelera (`eliminado_en`, `eliminado_por`, `eliminado_lote`) | (empresa, entidad, entidad_id) |
| `documentos_permisos` | `carpeta_id`, sujeto (`user_id`, `role`, `department` o `team`), `access_level`, `denegar`, `expires_at` | — (lo impide el servicio: 409) |
| `documentos_enlaces` | `documento_id`, `entidad`, `entidad_id` | (empresa, documento, entidad, entidad_id) |
| `documents` (+) | `carpeta_id`, `tipo_id`, `metadatos`, `clasificacion`, papelera, `estado_indice` (F2), `proxima_revision`, `revision_avisada_en`, `disposicion_pendiente_desde`, `conservar_hasta` | |
| `document_versions` (+) | `estado`, `vigente_desde`, `obsoleto_desde`, `huella` (SHA-256), `enviada_por`, `aprobada_por`, `aprobada_en` | |
| `document_permissions` (+) | `team`, `denegar` | |

Decisiones de diseño (con motivo):

- **Las concesiones del documento siguen en `document_permissions`** (su API, sus pruebas y la semilla no cambian) y
  las de carpeta van a `documentos_permisos`, con los mismos sujetos y niveles. Una sola regla las resuelve
  (`permisos.py`). **F4 decidió no fusionarlas** (motivo en §26.6).
- **`category` ya no es columna (F4, migración 226)**: es la clave del tipo documental (`tipo_id`); el atributo
  `Document.category` se conserva para la API de siempre (§26.4).
- **`documents_service.py` no se ha movido al paquete**: lo importan endpoints, WebSocket, ausencias, actas de ALM y
  6 ficheros de tests. Llama al paquete para carpeta, tipo, permisos, versiones y enlaces.
- **D13**: las 5 FK de ficha (proyecto, cliente, hito, tarea, ticket) **se retiraron en F4** (migración 226): la
  única unión documento–ficha es `documentos_enlaces` (§9, §26.4).

## 2. Árbol de carpetas

- **Raíz por empresa** (`entidad = organizacion`), contenedores **«Proyectos»** y **«Clientes»** y una **carpeta por
  ficha** (`project`, `client`) dentro de su contenedor. Nombres sembrados en el idioma de la empresa
  (`organizations.locale`); se renombran, no se borran ni se mueven (409 `carpeta_protegida`).
- Un documento que no dice carpeta va a la de su proyecto, si no a la de su cliente, si no a la raíz (sin pedir
  permiso de carpeta: el autor es administrador de su documento). Con carpeta, hay que poder **editarla**.
- Sin tipo: el por defecto de la carpeta (si la categoría es la de por defecto, «otro») o el de su categoría.
- Crear carpeta: `documentos.gestionar` o ser editor de la carpeta padre. Cambiarla (nombre, tipo por defecto,
  clasificación, retención, herencia): administrador de la carpeta o `documentos.administrar`. Quien corta la
  herencia y se quedaría fuera recibe su concesión de administración (auditada). Mover una rama:
  administrar la carpeta y editar el destino; se reescribe la `ruta` de toda la rama. Nombres únicos entre hermanas
  (409 `carpeta_nombre_repetido`).
- Árbol visible (`GET /documents/carpetas`): las carpetas que puedo leer, las que llevan a un documento que puedo
  leer (solo el nombre del camino) y, con `documentos.administrar`, todas. Una carpeta denegada no sale salvo como
  camino.

## 3. Permisos heredados (y excepciones)

Una sola regla (`app/services/documentos/permisos.py`), en este orden:

1. **El autor** de un documento es su administrador.
2. **Denegación sobre el documento** para alguno de mis sujetos → nada (gana a la dirección y al proyecto).
3. **Concesión sobre el documento** → ese nivel (gana a una denegación heredada).
4. **La carpeta más cercana con concesiones para mí** decide, subiendo hasta la raíz o hasta una carpeta con
   `hereda_permisos = False` (la excepción: desde ahí solo cuenta lo suyo). En un mismo objeto la denegación gana; si
   no, el nivel más alto. Denegada → nada (salvo la regla 3).
5. **Accesos implícitos**, que no valen si la clasificación efectiva es **restringido**: dirección (rol `admin` o
   superadmin con empresa elegida) → administrador; miembro del proyecto del documento, o de la carpeta de un
   proyecto sin corte de herencia por medio → lector.
6. Si nada concede, no hay acceso (como antes del gestor).

Sujetos: persona (`user_id`), rol, departamento y equipo (`users.team`), los dos últimos sin distinguir mayúsculas.
Niveles: lector (ver, descargar), editor (subir versión, metadatos, mover, enlazar, subcarpetas), administrador
(permisos, clasificación, papelera, decidir aprobaciones sin flujo). Las concesiones pueden caducar.

**`legibles(db, user)`** es el predicado SQL único de lectura (lista, carpeta, árbol y, en F2, índice y Nexus: filtrar
ANTES de ordenar por similitud). `tests/test_gestor_documental_f1.py::test_la_lista_y_la_ficha_dicen_lo_mismo`
comprueba que coincide documento a documento con `nivel_en_documento`. Cambio de comportamiento: antes la lista de
un no-administrador solo traía lo suyo y lo concedido a su persona (ni rol, ni departamento, ni proyecto), aunque la
ficha sí se abría; ahora las dos dicen lo mismo.

La migración **no crea concesiones**: tras ella nadie ve más que antes. Dar acceso por carpeta es una decisión de
la empresa.

## 4. Tipos documentales y metadatos

Por empresa, sin nada fijo salvo la semilla (los 8 valores de la categoría de siempre, con la misma `clave`, para
que los flujos de aprobación por categoría sigan casando) y los tipos de campo que se saben validar: `texto`,
`texto_largo`, `numero`, `fecha`, `booleano`, `lista` (con `opciones`), `persona` (de la empresa) y `url`.

- Nombre obligatorio en **es, en y zh** (422 `documentos_textos_es_en_zh`), igual que la etiqueta de cada campo.
- Los metadatos de un documento se validan contra su tipo: obligatorios (`documento_metadato_obligatorio`), valor
  (`documento_metadato_no_valido`) y claves que el tipo no declara (`documento_metadato_desconocido`).
- Borrar un tipo con documentos lo **desactiva** (no se pierde de qué tipo eran); sin documentos, se borra.
- Gestión: `documentos.gestionar` (dirección y PM). Todo cambio, en la auditoría con el antes y el después.

## 5. Estados de versión y aprobación

`borrador` → `en_aprobacion` → `vigente` → `obsoleto`. Una sola vigente y una sola en aprobación por documento.

- Sin aprobación (ni el documento ni su tipo la piden): la versión subida es **vigente** al momento; la anterior,
  **obsoleta**.
- Con aprobación: nace en **borrador** y se **envía sola** si hay flujo (el del tipo, `flujo_aprobacion_id`, o el de
  su clave en Configuración › Flujos de aprobación). La solicitud del motor de aprobaciones de siempre
  (`entity_type = document`) lleva como solicitante a **quien subió la versión**: el motor no le deja aprobarla
  (SoD, infracción registrada). Al aprobar, `_apply_entity_final_decision` llama a `versiones.aplicar_decision`:
  vigente (la anterior, obsoleta) o, si se rechaza, de vuelta a borrador.
- Sin flujo: `POST …/versiones/{id}/enviar` y la decide quien administra el documento con
  `POST …/versiones/{id}/decidir`; nunca quien la subió ni quien la envió (403 `sod_no_puedes_aprobar_lo_tuyo`, con
  la infracción en GRC).
- La API de siempre (`/approve`, `/submit-approval`) sigue funcionando y mueve también la versión.
- **Retirar** (`…/retirar`) deja la vigente obsoleta sin sustituta.
- **Revisión periódica**: al pasar a vigente se fija `proxima_revision` con los `revision_meses` del tipo; la tarea
  diaria avisa al autor al vencer y `POST /documents/{id}/revisado` cuenta el siguiente plazo (auditado).
- **Reserva** (check-out, `reserva_de_documentos.py`): sigue igual e integrada: con el documento reservado por otro,
  ni versión, ni metadatos, ni mover, ni papelera (423).
- Cada versión guarda su **huella SHA-256**.

## 6. Papelera, retención y bloqueo legal

- **Tirar** (`POST /documents/{id}/papelera`, administrador del documento; una carpeta, con toda su rama) no borra:
  marca `eliminado_en` y un **lote**. **Restaurar** devuelve lo del mismo lote; un documento suelto vuelve a su
  carpeta si sigue viva, si no a la raíz. Lo que está en la papelera no sale en la lista ni en la ficha (404).
- **Archivar** (`DELETE /documents/{id}`) sigue como antes: no es la papelera.
- **Purga**: la tarea diaria borra lo que lleva más de `DOCUMENTOS_PAPELERA_DIAS` (30) y la dirección puede purgar uno o
  vaciar (`documentos.administrar`). Filas y ficheros (los ficheros, tras confirmar).
- **Bloqueo legal**: el tipo de retención `documents` cubre ahora archivados **y papelera** y se puede bloquear también
  por `carpeta_id` y `tipo_id` (Configuración › GRC › Retención). Un bloqueo por carpeta retiene **toda su rama**
  (`papelera.bloqueo_de` y, para cualquier borrado, `app/db/bloqueo_legal._bloqueo_por_rama` en el `before_flush`).
  Lo bloqueado se queda en la papelera (409 `documento_bajo_bloqueo_legal`; en la tarea, `PURGE_HELD`).
- **Retención por tipo y carpeta**: la efectiva de un documento es la **mayor** de la de su tipo y la de su carpeta
  (propia o heredada): nunca se dispone antes de lo que pide cualquiera de las dos. Cuenta desde su último cambio.
  La disposición del tipo decide: `papelera` (va a la papelera; la purga llega después), `aprobar` (queda pendiente y
  se avisa; la dirección decide eliminar o conservar N días más, `POST /documents/{id}/disposicion`) o `conservar`.

## 7. Clasificación de la información (D6)

Cuatro niveles: **publico, interno, confidencial, restringido**. Efectiva = la más alta de: la propia del documento,
la de su carpeta (propia o heredada), la mínima de su tipo y la de la empresa (`DOCUMENTOS_CLASIFICACION_POR_DEFECTO`,
«interno»). Bajar la propia no baja la efectiva.

- **Restringido** quita los accesos implícitos (dirección y proyecto): solo autor y concesiones expresas.
- **IA externa**: un documento por encima de `CONOCIMIENTO_MAX_CLASIF_EXTERNA` («interno») no sale a un proveedor de
  IA externo: el resumen con IA responde 409 `documento_clasificacion_impide_ia`. En F1 todo proveedor cuenta como
  externo; F2 distingue el local (§18: la pregunta con cita usa solo IA local o da extractos).
- Cambiarla: administrador del documento (o de la carpeta); queda en la auditoría (`CLASSIFY`) con la efectiva.
- Marca de agua en vista previa y descarga para ≥ confidencial: hecha (§26.7; imágenes y ofimática, §27.3).
- **Catálogo de la empresa (PENDIENTE 54):** encima de estos cuatro niveles cada empresa puede renombrarlos, darles color,
  marcarlos de prototipo o no exportables y añadir niveles propios con su base D6 para proyectos y tickets; los efectos
  siguen saliendo de la base D6. Ver [seguridad/clasificacion_de_la_informacion.md](seguridad/clasificacion_de_la_informacion.md).

## 8. Enganches para el índice de conocimiento (contrato con F2)

- **Permisos**: `app.services.documentos.permisos.legibles(db, user) -> expresión SQL sobre Document` y
  `mapa(db, user)` (carpetas con su herencia, clasificación y retención). Ningún otro sitio decide la lectura.
- **Eventos** (`app/services/documentos/eventos.py`): `suscribir(f)`; `f(Evento)` se llama **tras confirmar** la
  transacción (nunca con un cambio deshecho). Tipos: `version_alta`, `version_estado`, `version_baja`,
  `documento_papelera`, `documento_restaurado`, `documento_purgado`, `documento_movido`, `permisos`, `clasificacion`.
  `Evento(tipo, organization_id, documento_id, version_id, carpeta_id, datos)`.
- **Marca**: `documents.estado_indice = 'pendiente'` cuando hay algo que indexar (versión nueva, cambio de vigente,
  retirada), para que la tarea de reintento de F2 no dependa de estar suscrita.
- **Clasificación efectiva**: `servicio.clasificacion_efectiva(db, doc)` y `comun.tope_ia_externa(db, org)`.

## 9. Enlaces con fichas (D13)

Desde F4 es la única unión: las lecturas por ficha (`/by-project`, `/by-task`, `/by-ticket`, `/by-client`,
`/by-milestone`, el permiso implícito del proyecto y los adjuntos del ticket) van por esta tabla
(`enlaces.de_la_ficha`). §26.4.

`GET/POST /documents/{id}/enlaces`, `DELETE /documents/{id}/enlaces/{enlace}`. Editar el documento para enlazar; se
comprueba que la ficha existe **en la empresa del documento**. La lista de enlaces trae `nombre` («código · nombre»,
nunca el id) y `ruta` (la pantalla de la ficha, si la declara).

**Fichas enlazables genéricas (PENDIENTE 40, 09-12-2026).** Ya no hay lista fija en el gestor: cada modelo declara
`__ficha__ = Ficha(clave, capacidad, ruta=…)` (`app/models/fichas.py`) y `services/documentos/fichas.registro()` las
descubre. Medido: 31 tablas con empresa, código y nombre; 28 son ficha y 3 no; con las 4 de siempre que no tienen
código (cliente, hito, gasto, presupuesto) son **32 clases** (antes 10): las 10 de siempre —`project`, `client`,
`milestone`, `task`, `ticket`, `contract`, `lesson`, `expense`, `budget`, `kb_article`— y `opportunity`, `risk`,
`work_order`, `change_request`, `deliverable`, `demand_request`, `itsm_change`, `ci`, `problem`, `major_incident`,
`supplier_contract`, `subcontractor`, `sprint`, `auditoria`, `hallazgo`, `programa_de_auditoria`,
`plan_de_auditoria`, `programa_de_certificacion`, `incidente_de_certificacion`, `pir`, `uat_session`,
`feature_request`. Las 3 que no son ficha tienen su motivo (plantillas de correo, ámbitos de auditoría y centros de
coste: configuración).
El vigilante `tests/test_fichas_enlazables_2026_12.py` obliga a decidir para cada modelo nuevo con empresa, código y
nombre. `GET /documents/fichas-enlazables` da las clases que puedo buscar y `GET /documents/fichas-enlazables/{clave}?q=`
busca por código o nombre en mi empresa (máx. 50) con la **capacidad de esa ficha** (de alcance de empresa:
responsables; sin ella, 403 `capacidad_requerida`). La pantalla (pestaña Enlaces de la ficha) elige la clase y la
ficha por código o nombre; ya no se escribe ningún identificador.

### 9.1 Favoritos (PENDIENTE 40, 09-12-2026; migración 275)

`PUT` / `DELETE /documents/{id}/favorito` (`documentos.ver` y poder leer el documento; idempotente) y
`GET /documents/favoritos` (los míos que aún puedo leer y fuera de la papelera). Tabla `documentos_favoritos`
(empresa, documento, persona), única por (empresa, persona, documento), en cascada con el documento, la persona y la
empresa. Auditoría `FAVORITE` / `UNFAVORITE` en la cadena. RGPD: entra en la copia genérica por `user_id`; la
supresión seudonimiza a la persona y sus favoritos quedan unidos al seudónimo. Pantalla: botón «Añadir a favoritos»
en la ficha y pestaña «Favoritos» en /documents.

## 10. API

Capacidades: `documentos.ver` (personal interno), `documentos.gestionar` (dirección y PM), `documentos.administrar`
(dirección). ABAC por el prefijo `/api/v1/documents` y por objeto en lo que toca un documento. Todo bajo
`/api/v1/documents`; el router del gestor va antes que el de siempre.

| Método y ruta | Capacidad | Qué |
|---|---|---|
| `GET /clasificaciones` | ver | Niveles, el de la empresa y el tope para IA externa |
| `GET/POST /carpetas` | ver | Árbol visible / crear carpeta |
| `GET/PATCH /carpetas/{id}` | ver | Detalle (camino, políticas efectivas, mi nivel) / cambiar |
| `POST /carpetas/{id}/mover`, `/papelera`, `/restaurar` | ver | Mover la rama, tirarla, restaurarla |
| `GET/POST /carpetas/{id}/permisos`, `DELETE …/{permiso}` | ver (+ admin de la carpeta o administrar) | Concesiones de carpeta |
| `GET /tipos`; `POST/PATCH/DELETE /tipos[/{id}]` | ver; gestionar | Tipos documentales |
| `GET /papelera`; `GET /papelera/empresa` | ver; administrar | Mi papelera / la de la empresa |
| `POST /papelera/{id}/purgar`, `POST /papelera/vaciar` | administrar | Purga (salvo bloqueo) |
| `GET /{id}/acceso` | ver | Mi nivel y su motivo, clasificación, IA externa, retención, vigente |
| `POST /{id}/papelera`, `/restaurar`, `/mover` | ver | Papelera y mover |
| `PUT /{id}/clasificacion`, `PUT /{id}/metadatos` | ver | Clasificación; tipo y metadatos |
| `GET/POST /{id}/enlaces`, `DELETE /{id}/enlaces/{enlace}` | ver | Enlaces (D13) |
| `POST /{id}/versiones/{v}/enviar`, `/decidir`, `/retirar` | ver | Estados de versión |
| `POST /{id}/revisado` | ver | Revisión periódica hecha |
| `POST /{id}/disposicion` | administrar | Eliminar o conservar al vencer la retención |

Ampliadas: `GET /documents` (filtros `carpeta_id`, `tipo_id`, `clasificacion`), `POST /documents` y
`POST /documents/upload` (`carpeta_id`, `tipo_id`, `metadatos` —JSON en el formulario—, `clasificacion`),
`POST /documents/{id}/permissions` (`team`, `denegar`); las respuestas llevan `carpeta_id`, `tipo_id`,
`clasificacion`, `clasificacion_efectiva`, `metadatos`, `version_vigente`, `estado_indice`, `proxima_revision` y,
por versión, `estado`, `vigente_desde` y `huella`. Códigos de error: `scripts/codemods/errores_con_codigo/documentos.json`.
Las rutas de siempre (`endpoints/documents.py` y `documents_collab.py`) piden también `documentos.ver` desde el
06-12-2026 (PENDIENTE 23, decisión del usuario): antes bastaba la sesión y el permiso del documento, y un externo con
una concesión abría el documento por la API aunque no tiene la pantalla. El permiso de cada documento sigue
decidiendo. `GET/HEAD /documents/file/...` con sesión también lo pide; con el token firmado de su módulo (D-27, p. ej.
un justificante de gasto) no cambia. Las pestañas de Documentos de proyecto, tarea y ticket solo salen con
`documentos.ver`. Para dar documentos a un externo: un rol personalizado con esa capacidad.

## 11. GRC

- **Auditoría encadenada** (`audit_logs`, cadena HMAC): `CREATE`, `UPDATE`, `MOVE`, `CLASSIFY`, `GRANT`, `REVOKE`,
  `TRASH`, `RESTORE`, `PURGE`, `PURGE_HELD`, `VERSION`, `VERSION_STATE`, `APPROVE`, `REJECT`, `LINK`, `UNLINK`,
  `REVIEWED`, `REVIEW_DUE`, `DISPOSITION_PENDING`, `DISPOSITION`, `DEACTIVATE`/`DELETE` de tipos, más lo de siempre
  (reserva, vistas y descargas en la auditoría común encadenada, `documents` VIEW/DOWNLOAD; D-15, migración 243).
- **Retención y bloqueo legal**: §6. **Privilegios**: §10 (mínimo privilegio; gestionar y administrar separados).
- **SoD**: quien sube o envía una versión no la aprueba (§5).
- **RGPD**: la copia de acceso y portabilidad incluye documentos creados, versiones subidas, concesiones y accesos
  (`documentos/rgpd.copia`); la supresión quita sus concesiones personales (los documentos son de la empresa y se
  conservan, art. 17.3.b/e). Un bloqueo legal sobre la persona lo impide antes, como siempre.
- **Multitenant**: `organization_id` NOT NULL, filtro del ORM, sellado, guarda de escrituras y RLS en las 4 tablas;
  únicos por empresa; carpetas y tipos de otra empresa responden 404.
- **Informe de cumplimiento** (`app/services/documentos/cumplimiento.py`): `document_control` (revisiones periódicas
  vencidas y disposiciones pendientes más de 30 días → `attention`), `information_classification` (reparto por
  clasificación propia, documentos sin tipo, carpetas restringidas) y `document_retention_holds` (papelera e índice
  fallido de F2).
- **BPM** (docs/BPM.md §10): «Aprobación de documento» (`document_approval`, sobre los estados), «Revisión periódica de
  documento» (`document_periodic_review`) y «Disposición al fin de la retención» (`document_retention_disposition`).

## 12. Ajustes (Config. dinámica, grupo `storage`)

| Ajuste | Defecto | Qué |
|---|---|---|
| `DOCUMENTOS_PAPELERA_DIAS` | 30 | Días en la papelera antes de la purga diaria |
| `DOCUMENTOS_CLASIFICACION_POR_DEFECTO` | interno | Clasificación de lo que no la dice |
| `CONOCIMIENTO_MAX_CLASIF_EXTERNA` | interno | La más alta que puede salir a un proveedor de IA externo |
| `DOCUMENT_CHECKOUT_HOURS` | 24 | Reserva (de siempre) |

## 13. Migración `222_gestor_documental`

Idempotente, SQLite y Postgres, con vuelta atrás real (quita columnas, índices y tablas nuevas). Por empresa siembra
los 8 tipos y la raíz; cada documento sin carpeta va a la de su proyecto (dentro de «Proyectos»), a la de su cliente
(dentro de «Clientes») o a la raíz; su tipo, el de su categoría; versiones: la última vigente (en aprobación o
borrador si la aprobación estaba pendiente o rechazada; la anterior queda vigente) y las demás obsoletas; las 5 FK a
`documentos_enlaces`. No crea concesiones ni toca `document_permissions` (solo dos columnas nuevas con defecto).
Probada en la prueba general del 01-12-2026: `test_EL_HALLAZGO_la_migracion_pone_los_documentos_en_el_arbol_sin_perder_nada` (dos pasadas).

## 14. Lo que queda (F2–F5)

- **F2** (índice y preguntas): hecha el 30-11-2026 (§15-§24).
- **F3** (pantallas): hecha el 30-11-2026 (§25); la marca de agua, en §26.7 y §27.3, y lo de §25.7, en F4–F5.
- **F4** (fusión): hecha el 30-11-2026 (§26).
- **F5** (portal, medios y cierre): hecha el 30-11-2026 (§27).
- Favoritos: hechos el 09-12-2026 (§9.1). `documentos.ver` en las rutas de siempre: cerrado el 06-12-2026 (§10).

---

# Índice de conocimiento y preguntas con cita (F2)

**Estado:** F2 (backend) hecha el 30-11-2026 y probado en la prueba general del 01-12-2026 (tests escritos en
`tests/test_indice_de_conocimiento_f2.py`; ejecutados en la prueba general del 01-12-2026). Decisiones: D3 (pgvector), D4
(extracción con lo que hay + `python-docx`), D5 (un único servicio de vectores, local por defecto), D6 (nada por
encima de «interno» a una IA externa), D8 (índice común), D9 (no se fusiona con el motor analítico).

| Pieza | Dónde |
|---|---|
| Modelos | `app/models/conocimiento.py` (`ConocimientoFragmento`, `ConocimientoIndexado`, `ConocimientoPregunta`) |
| Migración | `alembic/versions/224_indice_de_conocimiento.py` (padre `223_retira_gestor_externo`) |
| Servicios | `app/services/conocimiento/` (`vectores`, `vectores_pg`, `extraer`, `trocear`, `fuentes/`, `indice`, `eventos`, `buscar`, `preguntar`, `salud`, `rgpd`, `ajustes`, `proveedores`) |
| API | `app/api/v1/endpoints/conocimiento.py` (`/api/v1/conocimiento`) |
| Nexus y MCP | `app/services/ai_chat/tool_execution/documentos.py`; `app/services/mcp_herramientas.py` (`search_documents`, `ask_documents`) |
| Service Desk | `app/services/service_desk/ai_suggest_service.py` (`doc_matches`) |
| Tareas | `app/worker.py` (bloque «Índice de conocimiento F2»), docs/WORKER_TASKS.md |
| Textos | `app/services/textos_de_salida_conocimiento.py`; errores en `scripts/codemods/errores_con_codigo/conocimiento.json` |

## 15. Modelo de datos y fuentes (D8)

| Tabla | Qué |
|---|---|
| `conocimiento_fragmentos` | Trozo de texto de una fuente: `fuente` (`documento`; `kb`, `wiki`, `leccion`, `cuaderno` en F4), `fuente_id`, `version_id`/`version_num`, `orden`, `titulo`, `texto`, `pagina`, `parrafo` (o fila), `hoja`, `segundo_ini/fin` (F5), `clasificacion` (copia informativa), `huella`, `embedding` (JSON), `modelo_vector` (firma), `retirado_en` (sustituido pero bajo bloqueo legal) |
| `conocimiento_indexados` | Estado por fuente (`pendiente`, `indexado`, `sin_texto`, `fallido`), intentos, error, fragmentos, extractor, huella, firma de vectores. Único (empresa, fuente, fuente_id) |
| `conocimiento_preguntas` | Pregunta (ya redactada por la gobernanza de IA) y su huella, respuesta, citas, modo, abstención, búsqueda (`hibrida`/`texto`), proveedor, clasificación máxima, ms, canal |

Todas con `organization_id` NOT NULL y RLS. Solo en PostgreSQL y **fuera del modelo a propósito**:
`conocimiento_fragmentos.tsv` (tsvector generado `to_tsvector('simple', título + texto)`, índice GIN
`ix_conocimiento_fragmentos_tsv`) y `embedding_vec` (pgvector, si la extensión existe; HNSW parcial por dimensión
`ix_conocimiento_embedding_vec_<d>`). `scripts/paridad_postgres.py` los declara como ruido admitido.

**Fuentes**: un adaptador por fuente en `fuentes/` con `cargar`, `filtro` (predicado de lectura, el MISMO que su
pantalla), `clasificaciones`, `al_indexar`, `pendientes`, `todos` y `enlace`. Hoy `documento`: la versión **vigente**
(o la última si no hay vigente), una por documento; papelera y archivados fuera de la búsqueda. La clasificación
efectiva sale de `documentos.servicio.clasificacion_efectiva` (F1).

## 16. Indexado: extracción, troceado, eventos y cola

1. **Extracción** (`extraer.py`, D4): PDF por página con `pypdf` y OCR de las páginas sin texto (`pypdfium2` +
   `pytesseract`, si está el binario `tesseract`; `CONOCIMIENTO_OCR_PAGINAS_MAX`); Word con `python-docx` (párrafos y
   filas de tabla numerados; sin la librería, el lector XML de ofimática); Excel con `openpyxl` (hoja y fila);
   PowerPoint con `python-pptx` (diapositiva = página, más notas); OpenDocument con el lector XML; HTML con
   `html.parser` (sin `script`/`style`); texto; imágenes por OCR. Nunca lanza: aviso `formato_no_soportado`,
   `extraccion_fallida`, `fichero_demasiado_grande`, `paginas_truncadas`. docling (D4) medido el 01-12-2026 con 21
   PDF públicos (§27.5.1): opcional y no de serie.
2. **Troceado** (`trocear.py`): párrafos juntos hasta `CONOCIMIENTO_FRAGMENTO_CARACTERES`, con solape; **un
   fragmento no cruza página ni hoja**; un párrafo largo se parte por frases. Tope `CONOCIMIENTO_FRAGMENTOS_MAX`.
3. **Vectores** (§22) y **reemplazo atómico**: en la misma transacción se borran los fragmentos viejos de la fuente
   (los bloqueados se marcan `retirado_en`) y se escriben los nuevos; pgvector se rellena después del `flush`.
4. **Incremental**: misma versión, misma huella (SHA-256 del fichero, F1) y misma firma de vectores → `sin_cambios`.
5. **Eventos de F1** (`eventos.py`, suscrito en la API y en el worker):

| Evento | Índice |
|---|---|
| `version_alta`, `version_estado`, `version_baja`, `documento_restaurado` | Indexar (si no queda versión, retirar) |
| `documento_purgado` | Retirar (siempre, aunque el indexado al subir esté apagado) |
| `documento_papelera` | Nada (la búsqueda excluye la papelera) |
| `documento_movido`, `clasificacion`, `permisos` | Refrescar la copia de la clasificación; si pasa del tope y el vector era de un proveedor externo, a reindexar |

   El suscriptor solo encola (`segundo_plano.encolar(atender_en_fondo, …)`, con ids y la empresa del evento): con
   Redis va al worker; sin él, en línea en una sesión propia. `CONOCIMIENTO_INDEXAR_AL_SUBIR = false` lo deja a la
   tarea periódica.
6. **Cola y tareas**: `conocimiento-reintentar` (cada 15 min, por empresa y por lotes `CONOCIMIENTO_LOTE_REINDEXADO`):
   documentos con `estado_indice` vacío o `pendiente` (la primera indexación de lo existente sale de aquí) y fuentes
   `pendiente` con intentos por debajo de `CONOCIMIENTO_REINTENTOS_MAX`; tras el tope, `fallido`.
   `conocimiento-salud` (diaria): fuentes «indexadas» sin fragmentos, fragmentos huérfanos y vectores de otra firma.
   Funciones encolables: `conocimiento.eventos:atender_en_fondo`, `conocimiento.indice:indexar_en_fondo` y
   `:reindexar_empresa`. Pendiente: cola propia `documentos` en Celery (hoy la general).

## 17. Búsqueda híbrida y permisos (el filtro va ANTES de ordenar)

`buscar.buscar(db, user, consulta)`:

1. **Lo legible, primero y en SQL**: `organization_id` de la empresa (más RLS), `retirado_en IS NULL` y, por cada
   fuente, `EXISTS (SELECT 1 FROM <fuente> WHERE unión AND predicado)` correlacionado. Para documentos, unión por id
   **y por empresa en los dos lados** (un fragmento no puede apuntar a un documento de otra empresa) y predicado
   `documentos.permisos.legibles(db, user, mapa)` de F1, sin papelera ni archivados.
2. **Después, ordenar**, en la MISMA consulta con esas condiciones:
   - Texto: PostgreSQL `tsv @@ to_tsquery('simple', 't1:* | t2:*')` con `ts_rank_cd` (los términos se limpian a
     letras y cifras); sin texto completo (SQLite), `LIKE` por términos y puntuación tipo BM25 en Python sobre los
     candidatos ya filtrados (tope `CONOCIMIENTO_CANDIDATOS_MAX`).
   - Vectores: pgvector `embedding_vec::vector(n) <=> CAST(:q AS vector(n))` con `vector_dims = n` y la misma firma;
     sin pgvector, coseno en Python sobre los candidatos ya filtrados. La consulta se codifica con el proveedor de la
     empresa **y** con el local (lo clasificado por encima del tope se codificó en local, D6).
3. **Fusión RRF** (`CONOCIMIENTO_RRF_K`). Aciertos solo por vector por debajo de `CONOCIMIENTO_UMBRAL_SIMILITUD`,
   fuera. Sin nada → abstención.
4. **Clasificación efectiva** de cada resultado con la regla de F1 (`Mapa.clasificacion_de`), no con la copia.

Respuesta: `items` con la cita (`documento_id`, `titulo`, `version_id`, `version`, `pagina`, `parrafo`, `hoja`,
`fragmento_id`, `clasificacion`, `puntuacion`, `similitud`, `enlace`, `extracto`), `modo` (`hibrida` o `texto`) y
`motivo` (`sin_vectores`: no hay modelo; `sin_pgvector`: similitud en Python). **Degradación medida, no rota.**

## 18. Preguntas con cita, abstención y D6

`preguntar.preguntar(db, user, pregunta, canal=…)`:

1. **Límites**: `CONOCIMIENTO_PREGUNTAS_POR_MINUTO` por persona (429 `conocimiento_limite_por_minuto`),
   `CONOCIMIENTO_GASTO_DIARIO_USD` por empresa sobre `AIUsageLog` del módulo `conocimiento` (429
   `conocimiento_tope_de_gasto`), interruptor y tope del Gobierno de IA (`modulos_ia.comprobar_modulo`) y el tope
   general de `call_ai`.
2. **Recuperar** con §17 (`CONOCIMIENTO_TOP_K`). Sin fuentes → **abstención** («no tengo información suficiente»),
   sin llamar a la IA.
3. **D6**: clasificación máxima de lo recuperado frente a `CONOCIMIENTO_MAX_CLASIF_EXTERNA` («interno»):

| Situación | Modo | Qué pasa |
|---|---|---|
| ≤ tope | `generada` | `call_ai(module="conocimiento")`: proveedor de la función, con respaldo |
| > tope y hay proveedor **local** | `local` | `call_ai(provider_id=<local>, respaldo=False)`: solo ese; si falla, extractos |
| > tope y sin local | `extractos` | No se llama a la IA: extractos con su cita (aviso `conocimiento_sin_ia_local`) |
| La IA no responde | `extractos` | Aviso `conocimiento_ia_no_disponible` |

   Local (`proveedores.es_local`): tipo en `CONOCIMIENTO_PROVEEDORES_LOCALES` (`ollama`) o dirección `localhost`,
   de bucle, privada o de enlace local (literal; no se resuelven nombres: falla cerrado). `call_ai` gana `respaldo`
   y `temperature` (`CONOCIMIENTO_TEMPERATURA`, 0 por defecto).
4. **Citas**: fuentes numeradas `[n]` con título, versión y página/párrafo; el modelo cita `[n]` y solo vale un `n`
   de las fuentes dadas (los inventados se descartan); la marca `SIN_INFORMACION_SUFICIENTE` es abstención. En el
   idioma de la persona (`formato_regional.instruccion_de_idioma`).
5. **Registro**: fila en `conocimiento_preguntas` y `CONOCIMIENTO_PREGUNTA` en la auditoría encadenada.
6. **Canales hacia otra IA** (`nexus`, `mcp`): lo que pasa del tope no se devuelve en claro (extracto `None` y
   `extracto_retenido`; respuesta sustituida y `respuesta_retenida`): el modelo de Nexus o el agente MCP es otro
   proveedor. La persona lo abre en Documentos (canal `pantalla`).

## 19. API (`/api/v1/conocimiento`)

| Ruta | Capacidad | Qué |
|---|---|---|
| `GET /buscar?q=&limite=&carpeta_id=&documento_id=` | `documentos.ver` | Búsqueda con cita (§17), auditada |
| `POST /preguntar` `{pregunta, documento_ids?, carpeta_id?}` | `conocimiento.preguntar` | Respuesta con cita (§18) |
| `GET /preguntas` | `conocimiento.preguntar` | Mis preguntas |
| `GET /documentos/{id}/estado` | `documentos.ver` + lector | Estado del índice del documento |
| `POST /documentos/{id}/reindexar` | `documentos.ver` + editor | Reindexar ese documento (en cola) |
| `GET /estado` | `documentos.administrar` | Salud del índice (§16) |
| `POST /reindexar` `{documento_id?, forzar}` | `documentos.administrar` | Reindexar la empresa (en cola; el primer lote al momento) |

Capacidad nueva `conocimiento.preguntar` (internos). ABAC por el prefijo (`document`, lectura). +3 rutas de
escritura con guarda en `tests/test_guardas_deniegan.py`.

## 20. Nexus, MCP y Service Desk

- **Nexus**: `buscar_documentos` y `preguntar_documentos` (política: las rutas de §19 y sus capacidades; canal
  `nexus`). El prompt del agente dice cuándo usarlas y que se cita `[n]` con documento, versión y página; las
  cifras siguen con el motor analítico (D9: puede usar los dos en el mismo mensaje).
- **MCP**: `search_documents` y `ask_documents` (canal `mcp`, misma política y capacidades). Las de Nexus no se
  exponen por MCP.
- **Service Desk**: la sugerencia de respuesta vuelve a traer documentos (`doc_matches`) desde el índice, con los
  permisos de quien la pide y auditada (canal `service_desk`). Al prompt solo van los extractos hasta el tope (D6).
- F4: el contexto de KB de NexusAssist (`core_service`) y las sugerencias de la KB del Service Desk salen del índice
  común con el permiso de la persona (§26.3).

## 21. GRC

- **Auditoría encadenada**: `CONOCIMIENTO_BUSQUEDA` (huella de la consulta, canal, modo y lo devuelto: fuente,
  versión, página, clasificación) y `CONOCIMIENTO_PREGUNTA` (huella, modo, proveedor, clasificación máxima, tope y
  las citas: fuente, versión, página, párrafo). **Nunca el texto** de la consulta ni de los fragmentos.
  `CONOCIMIENTO_REINDEXAR` al reindexar.
- **Retención y bloqueo legal** (`app/db/bloqueo_legal.py`): tipo `conocimiento_fragmentos` (los **retirados**,
  desde `retirado_en`; bloqueables por fragmento, fuente o versión: el reindexado los retira sin borrarlos) y
  `conocimiento_preguntas` (desde que se hicieron; por pregunta, persona o canal). Etiquetas en es/en/zh.
- **RGPD** (`conocimiento/rgpd.py`): la copia incluye sus preguntas con citas y dónde están indexados los
  documentos que creó (ubicación, no contenido); la supresión borra sus preguntas (las bloqueadas quedan
  anonimizadas: sin persona ni texto). Los fragmentos de documentos se conservan con el documento (registro de la
  empresa, art. 17.3.b/e); los de fuentes personales (cuaderno) se borrarán con su página (F4).
- **Privilegios**: buscar con `documentos.ver`, preguntar con `conocimiento.preguntar`, salud y reindexar la empresa
  con `documentos.administrar`, reindexar un documento con nivel editor en él. Los datos, siempre por el predicado
  de F1.
- **BPM**: ningún proceso cambia en F2 (indexar y preguntar no son procesos con pasos humanos).

## 22. Vectores: el servicio único (D5) y pgvector (D3)

- **Uso y coste (PENDIENTE 40, 09-12-2026):** cada llamada a un proveedor de vectores (`ia`) deja su fila en
  `AIUsageLog` (módulo `vectores`: proveedor, modelo, tokens, coste, latencia, éxito o error; un fallo al registrar no
  corta el indexado) y cuenta para el tope diario de gasto en IA de la empresa (`AI_DAILY_BUDGET_USD`, como `call_ai`):
  con el tope gastado no se llama y se usa el modelo local (o solo texto completo). El precio sale del catálogo: sección
  `_vectores` de `app/core/ai_models.json` (`{proveedor: [{"id", "cost_in"}]}`, $/M tokens; los modelos de vectores no
  van en la lista de chat para no salir en sus selectores); sin precio, coste 0 con los tokens registrados. Rellenada el
  09-12-2026 con los precios oficiales de OpenAI, Azure (Global; Data Zone y Regional +10 %), Gemini, Mistral, DeepInfra,
  SiliconFlow y Qwen (internacional), cada modelo con su `fuente` y fecha `consultado`; Cohere, Together, NVIDIA y
  Fireworks no publican precio por modelo comprobable y salen a 0. Al cambiar un precio, se cambia aquí (o en el
  catálogo propio de la instalación, `AI_MODELS_CATALOG_PATH`) con su fuente y fecha. El modelo
  local no tiene coste y no se registra.
- `conocimiento/vectores.py` es **el único** sitio que llama a `encode` (`codificar_con`) y carga el modelo de
  frases (`modelo_local`, sobre el cargador del motor de asignación). Los 6 sitios que lo hacían por su cuenta pasan
  por él: `kb_sugerencias` (vector del artículo y consulta), `kb_calidad._vector`, `lecciones._vector`,
  `ai_modules/_base` (KB de IA y su búsqueda), `incident_intelligence_service._embed_text` y
  `semantic_classifier._encode_single`. Test: `test_ESTRUCTURAL_un_solo_servicio_de_vectores`.
- **Una similitud coseno (D-31 de DUPLICADOS.md, 30-11-2026):** `vectores.coseno`. Delegan en ella
  `semantic_classifier._cosine` (motor de asignación) e `incident_intelligence_service._cosine_similarity`
  (misma aritmética). El respaldo sin modelo de la inteligencia de incidentes (trigramas de caracteres con hash
  fijo, 256 dimensiones) es `vectores.trigramas` / `codificar_uno_o_trigramas`: determinista entre procesos, solo
  para comparar textos entre sí, nunca guardable junto a los del índice. El TF-IDF del motor de asignación **no**
  es un duplicado: es el modelo local de respaldo del propio servicio (`modelo_local` → `_get_model`). Test:
  `tests/test_duplicados_dudosos.py` (`test_ESTRUCTURAL_un_solo_coseno_en_la_app`).
- Proveedor por empresa: `local` (defecto; `EMBEDDING_MODEL_NAME` con `SEMANTIC_EMBEDDINGS_BACKEND=transformer`) o
  `ia` (OpenAI/Azure/Mistral `/embeddings`, Ollama `/api/embed`; `CONOCIMIENTO_VECTORES_PROVEEDOR_ID` y
  `CONOCIMIENTO_VECTORES_MODELO`). D6: lo que pasa del tope nunca va a un proveedor de vectores externo. La firma se
  guarda con cada vector y solo se comparan vectores de la misma firma.
- **pgvector**: imagen `pgvector/pgvector:pg16` en `docker-compose.yml` (setup.bat y setup.sh la usan e informan
  del estado con `scripts/estado_pgvector.py`). La migración 224 crea la extensión si está disponible;
  `python -m app.db.rls` (cada instalación y despliegue) la activa si la base pasó después a esa imagen, rellena
  desde el JSON y crea los HNSW. Sin pgvector: texto completo y similitud en Python.

## 23. Ajustes (Config. dinámica, grupo `conocimiento`)

| Ajuste | Defecto | Qué |
|---|---|---|
| `CONOCIMIENTO_VECTORES_PROVEEDOR` | local | `local` o `ia` |
| `CONOCIMIENTO_VECTORES_PROVEEDOR_ID` | (vacío) | Proveedor de IA para vectores (vacío: el de la empresa) |
| `CONOCIMIENTO_VECTORES_MODELO` | (vacío) | Modelo de vectores del proveedor |
| `CONOCIMIENTO_PROVEEDORES_LOCALES` | ollama | Tipos que cuentan como locales (CSV) |
| `CONOCIMIENTO_INDEXAR_AL_SUBIR` | true | Indexar al subir (si no, la tarea periódica) |
| `CONOCIMIENTO_FRAGMENTO_CARACTERES` / `_SOLAPE` | 1200 / 150 | Troceado |
| `CONOCIMIENTO_FRAGMENTOS_MAX` | 3000 | Fragmentos por documento |
| `CONOCIMIENTO_PAGINAS_MAX` / `_OCR_PAGINAS_MAX` | 500 / 50 | Páginas leídas y por OCR |
| `CONOCIMIENTO_FICHERO_MB_MAX` | 50 | Tamaño máximo indexado |
| `CONOCIMIENTO_REINTENTOS_MAX` / `_LOTE_REINDEXADO` | 5 / 200 | Reintento y lote |
| `CONOCIMIENTO_TOP_K` / `_CANDIDATOS_MAX` / `_RRF_K` | 8 / 2000 / 60 | Búsqueda |
| `CONOCIMIENTO_UMBRAL_SIMILITUD` | 0.35 | Abstención por vector |
| `CONOCIMIENTO_EXTRACTO_CARACTERES` | 400 | Extracto de cada cita |
| `CONOCIMIENTO_PREGUNTAS_POR_MINUTO` / `_GASTO_DIARIO_USD` | 10 / 0 | Límites |
| `CONOCIMIENTO_TOKENS_MAX` / `_TEMPERATURA` | 1200 / 0 | Respuesta |
| `CONOCIMIENTO_MAX_CLASIF_EXTERNA` | interno | (F1, grupo `storage`) tope de la IA externa |

## 24. Lo que queda para F3–F5

- **F3** (pantallas): hecha el 30-11-2026 (§25): «Preguntar» en `/documents` y en el cajón, con citas que abren la
  página; búsqueda en el contenido en el explorador; textos es/en/zh de modos, avisos y motivos. Pasan a F4 (§25.7):
  grupo «Documentos» de `/search`, citas en Nexus, salud del índice en Configuración y valoración de respuestas.
- **F4** (fusión): hecha el 30-11-2026 (§26).
- **F5**: preguntas en el portal (solo lo publicado, acotado a empresa y cliente; canal `portal`); medios transcritos
  con cita por segundo (`segundo_ini/fin` ya existen).
- ~~Cola Celery propia `documentos`; medir docling (D4); texto completo con configuración por idioma; coste de los
  vectores por proveedor en `AIUsageLog`~~: hechos (§27.5, §27.5.1, §27.4 y `conocimiento/vectores.py`, módulo
  `vectores`).

## 25. Pantallas (F3, 30-11-2026)

Sin migración ni rutas nuevas: las pantallas consumen la API de §10 (F1), `/documents` de siempre ampliada y
`/conocimiento` (§19, F2). Manual de uso: README §18.5. Kit y diseño estándar (`PageShell` + `PageHeader`, `Tabs`,
`Tabla`, `Drawer`, `Modal` + `PieDeModal`, campos con `label`, `StatusBadge`, `EmptyState`, `Cargando`, `Aviso`,
`SelectorDeContexto`, `BarraDeFiltros`, `IconButton variante="caja"`); textos en el bloque `documentos` de
`frontend/src/i18n/langs/{es,en,zh}.mjs` (438 claves) y `ajustes.s_documentos(_d)`.

### 25.1 Piezas

| Pieza | Fichero (`frontend/src/…`) | Qué |
|---|---|---|
| Página | `pages/DocumentsPage.tsx` | `/documents`: pestañas Explorador, Papelera y Preguntar (`?vista=`); abre `?doc=…&pagina=…&parrafo=…` (los enlaces de cita que arma el índice, §18) |
| API | `services/api/documentosGestor.ts` | `documentosApi` (F1 + lo de siempre), `conocimientoApi` (F2), tipos y claves de React Query |
| Explorador | `components/documentos/ExploradorDeDocumentos.tsx` | Árbol, contexto «Vinculado con» (proyecto o cliente), filtros, lista/rejilla, búsqueda en el contenido, acciones de carpeta y masivas. Exporta `DocumentosDeFicha` |
| Árbol | `components/documentos/ArbolDeCarpetas.tsx` | `GET /documents/carpetas` (solo lo visible, §2) |
| Diálogos | `components/documentos/DialogosDeCarpeta.tsx` | Crear/ajustar carpeta, mover (sin la propia rama), permisos de carpeta y `ListaDeConcesiones` (carpeta y documento: persona, rol real de `/auth/roles`, departamento o equipo; nivel, denegar, caducidad) |
| Subida | `components/documentos/SubidaDeDocumento.tsx` | `POST /documents/upload` con `carpeta_id`, `tipo_id`, `metadatos` (JSON), `clasificacion` y la ficha de origen (`project_id`, `client_id`, `ticket_id`, `task_id`) |
| Ficha | `components/documentos/FichaDeDocumento.tsx`, `PestanaVersiones.tsx`, `PestanasDeFicha.tsx` | Cajón con vista previa, versiones, metadatos, acceso, enlaces, ciclo de vida, historial y preguntar |
| Metadatos | `components/documentos/FormularioDeMetadatos.tsx` | Formulario generado desde `tipo.campos` (nada fijo): `texto`, `texto_largo`, `numero`, `fecha`, `booleano`, `lista`, `persona`, `url` |
| Papelera | `components/documentos/PapeleraDeDocumentos.tsx` | Mía / de la empresa, restaurar, purgar, vaciar |
| Preguntar | `components/documentos/PreguntarALosDocumentos.tsx` | Chat con las piezas comunes (`components/chat`); citas pulsables (`CitaPulsable`) |
| Configuración | `components/documentos/ConfigDocumentos.tsx` | `/settings/documentos` (grupo Empresa, `documentos.gestionar`) |
| Comunes | `components/documentos/comun.tsx`, `Documentos.css` | Datos compartidos, árbol, rutas legibles, etiquetas, pastillas de clasificación y estado, selector de fichero |

### 25.2 Decisiones (con motivo)

- **Un solo explorador**: la pestaña Documentos de proyecto, cliente (nueva), ticket y tarea es el mismo componente
  sin árbol (`DocumentosDeFicha`). Proyecto, ticket, tarea y (desde F4) cliente leen `/by-project`, `/by-ticket`,
  `/by-task` y `/by-client`, todas sobre `documentos_enlaces` (§26.4). Se retiraron `components/DocumentsPanel.tsx` y la
  página antigua (`pages/documentos/*`, `DocumentsPage.css`).
- **Filtros en pantalla** (tipo, clasificación **efectiva**, estado de la última versión, etiquetas) sobre la página
  de hasta 200 de la lista; el servidor filtra carpeta y título. El filtro de clasificación es la efectiva (la que se
  ve), no la propia (`?clasificacion=` del servidor).
- **Búsqueda**: el título va por `GET /documents?search=`; con 3 letras o más, además, `GET /conocimiento/buscar`
  (híbrida, permiso aplicado antes de ordenar, §17). Si el índice no responde, la pantalla lo dice y la lista sigue.
- **«Quién puede ver esto y por qué»** se arma con lo que ya da la API, en el orden de la regla única (§3): `GET
  /{id}/acceso` (mi nivel y motivo), el autor, `GET /{id}/permissions` (concesiones del documento), `GET
  /carpetas/{id}/permisos` de cada carpeta del camino hasta la que corta la herencia (solo quien administra la carpeta
  las ve; al resto se le dice) y los implícitos (dirección y proyecto; ninguno si es restringido).
- **SoD en la pantalla**: Aprobar/Rechazar se desactivan para quien subió la versión (`uploader_id`); el servidor lo
  impide igual (403 `sod_no_puedes_aprobar_lo_tuyo`). Con flujo del motor se decide el paso con `/approve` de siempre
  (el motor aplica su SoD).
- **D6 en la pantalla**: con `ia_externa_permitida = false` el resumen con IA se desactiva y se explica; al subir algo
  confidencial o restringido se avisa; en Preguntar se traducen los avisos `conocimiento_sin_ia_local` y
  `conocimiento_ia_no_disponible` y el extracto retenido.
- **Historial**: la auditoría encadenada del documento por `GET /enterprise/audit-log?resource=documents&resource_id=`
  (capacidad `empresa.administrar`); la pestaña solo sale a quien la tiene.
- **Capacidades**: `/documents` pasa de `colaboracion.ver` a `documentos.ver` (la de su API;
  `permisos/navegacion.ts`). Preguntar: `conocimiento.preguntar`. Configuración: `documentos.gestionar`; los ajustes de
  Config. dinámica (grupo `storage`) los escribe `org.administrar`.

### 25.3 Configuración › Documentos

Ajustes `DOCUMENTOS_PAPELERA_DIAS`, `DOCUMENTOS_CLASIFICACION_POR_DEFECTO` y `CONOCIMIENTO_MAX_CLASIF_EXTERNA` (§12);
tipos documentales (nombres y descripciones es/en/zh, campos con etiquetas es/en/zh, clasificación mínima, retención,
disposición, aprobación con flujo de `entity_type = document`, revisión periódica, orden, activo); tipo por defecto de
cada carpeta (lo cambia quien administra la carpeta o tiene `documentos.administrar`).

### 25.4 GRC

Ninguna escritura nueva: cada acción de pantalla es una ruta de F1/F2 con su auditoría, su ABAC y su SoD. La
pantalla no guarda nada en el navegador. RGPD, retención y bloqueo legal: sin cambios (§11, §21). BPM: sin procesos
nuevos (los de §11 se ejercen desde la ficha).

### 25.5 Vigilantes y tests

- `frontend/src/__tests__/gestorDocumentalPantallas.test.tsx` (ejecutado en la prueba general del 01-12-2026): ruta y sección por capacidad,
  árbol, rutas, filtros, metadatos, citas, chat común, un solo explorador en las fichas, kit sin marcado propio, SoD e
  i18n (mismas claves y variables en es/en/zh; cada clave usada existe).
- `comprobarChatUnico` (`scripts/kit_pendientes.mjs`) vigila también `PreguntarALosDocumentos.tsx`.
- `disenoSinEmojis` recorre `components/documentos`; `matrizDePermisos` mira el selector de rol de las concesiones.
- `kit-pendientes.json`: fuera las entradas de los ficheros retirados (`DocumentsPage.css`, `SubidaYCompartir.tsx`);
  `kit-migracion-plan.md` se rehace al ejecutar el script en la prueba general.

### 25.6 Limitaciones conocidas

- ~~Papelera solo de documentos~~: resuelto en F4 (`GET /documents/papelera/carpetas` y restaurar con destino, §26.5).
- ~~Enlaces por identificador~~: resuelto el 09-12-2026 (PENDIENTE 40, §9): todas las fichas se eligen por código o
  nombre; abren su pantalla las que declaran ruta (proyecto, cliente, tarea, ticket, solicitud de demanda, auditoría).
- El filtro «Vinculado con» del explorador cubre proyecto y cliente; los documentos de un ticket o tarea están en su
  ficha.
- ~~Valoración sin ruta~~: resuelto en F4 (`POST /conocimiento/preguntas/{id}/valorar`, §26.5).

### 25.7 Lo que queda para F4–F5

- **F4**: hecho el 30-11-2026 (§26.8).
- **F5**: preguntas en el portal (mismo panel, canal `portal`) y medios con cita por segundo (la vista previa saltará
  al segundo citado).

---

# Fusión y retirada de duplicados (F4)

**Estado:** hecha el 30-11-2026 y probado en la prueba general del 01-12-2026 (tests escritos en `tests/test_fusion_de_conocimiento_f4.py` y
`tests/test_conocimiento_pgvector.py`; ejecutados en la prueba general del 01-12-2026). Decisiones: D8 (fuentes del índice común;
cuaderno solo si su dueño lo activa), D13 (enlaces), deuda #62 (dos KB).

| Pieza | Dónde |
|---|---|
| Migración | `alembic/versions/226_fusion_de_conocimiento.py` (padre `225_auditorias`, de Auditorías F0 en paralelo) |
| Fuentes nuevas | `app/services/conocimiento/fuentes/{kb,wiki,leccion,cuaderno,_texto}.py` |
| Eventos de las fuentes | `conocimiento/eventos.fuente_cambiada` (tras confirmar), llamado desde KB, wiki, lecciones y cuaderno |
| KB única | `app/models/service_desk/knowledge.py` (`is_ai_generated`, `categoria_ia`), `services/ai_modules/kb.py`, `services/service_desk/kb_sugerencias.py` |
| D13 | `services/documentos/enlaces.py` (`de_la_ficha`, `asegurar`, `ficha_de`), `services/documentos/tipos.py` (`tipo_de_clave`, `categoria_de`); los atributos de compatibilidad del modelo se retiraron en F5 (§27.6) |
| Papelera de carpetas y restaurar con destino | `services/documentos/papelera.py`, `endpoints/documentos_gestor.py` |
| Valoración | `services/conocimiento/preguntar.valorar`, `endpoints/conocimiento.py` |
| Marca de agua | `services/documentos/marca_de_agua.py` |
| Pantallas | `components/documentos/*` (papelera de carpetas, valorar, salud del índice, marca de agua), `pages/SearchPage.tsx`, `pages/NexusAgentPage.tsx`, `components/cuaderno/ModalIndice.tsx`, aperturas por URL en wiki, lecciones y KB |
| Errores | `scripts/codemods/errores_con_codigo/fusion_de_conocimiento.json` |

## 26.1 Fuentes del índice común (D8)

| Fuente | Qué se indexa | Permiso (el MISMO predicado SQL que su pantalla) | Clasificación (D6) | Cita abre |
|---|---|---|---|---|
| `documento` | Versión vigente (F2) | `documentos.permisos.legibles` | Efectiva de F1 | `/documents?doc=…&pagina=…` |
| `kb` | Artículo no archivado: `[KB-n] título`, resumen y cuerpo | Interno: lo no archivado de su empresa; externo: lo publicado; sin persona (portal, sistema): lo publicado y, con `solo_publico`, lo público. `alcance.solo_publicado` (sugerencias, contexto de la IA) acota a lo publicado | Publicado y público → `publico`; si no, `interno` | `/service-desk?kb=…` |
| `wiki` | Página activa de un espacio activo (título y `content_text`) | `epics_service.acotar_espacios` (proyecto visible; espacio de empresa al interno, al externo solo si es público) | Visibilidad `portal`/`public` → `publico`; `team` → `interno` | `/wiki?page=…` |
| `leccion` | Código, título; qué pasó, causa, impacto y recomendación | `lecciones.predicado_visibles` (extraído de su `_filtro_visibles`: la pantalla y el índice usan la misma expresión) | De un incidente de seguridad → `confidencial`; resto `interno` | `/lessons?leccion=…` |
| `cuaderno` | Página viva de un cuaderno con `en_indice` | `cuaderno.acceso.filtro_paginas_legibles` (dueño y compartido expreso) **y** cuaderno con `en_indice` | `interno` | `/notebook?page=…` |

- **El cuaderno solo entra si su DUEÑO lo activa** (`notebooks.en_indice`, falso por defecto; `PATCH
  /notebook/notebooks/{id}` `{en_indice}`, solo el dueño, auditado `INDEX_ON`/`INDEX_OFF`). Es el ajuste de cada persona
  sobre cada uno de sus cuadernos; nadie más (ni dirección ni superadministrador) lo cambia. Activarlo **no amplía quién
  lo lee**: solo hace buscable lo que ya podía leer quien lo lee. Desactivarlo retira sus fragmentos.
- **Sin persona** (`user=None`: portal de clientes o trabajo de sistema) solo responde la KB publicada (y pública para el
  portal); el resto de fuentes da `false()`. La wiki publicada al portal entra con F5 (D10).
- La búsqueda acepta `fuentes_solo` (p. ej. solo `kb`) y `alcance` (`solo_publico`, `solo_publicado`), que se pasan al
  predicado de cada fuente: siguen aplicándose ANTES de ordenar (§17).
- **Indexado por eventos**: los servicios llaman a `fuente_cambiada(db, fuente, id)` al crear, cambiar, publicar,
  devolver, restaurar versión, mandar a la papelera, restaurar o borrar (KB: `kb_service`, `known_error_service`,
  `ai_modules/kb`; wiki: `epics_service`; lecciones: `lecciones`; cuaderno: `cuaderno/servicio`). Se apunta en la sesión
  y se encola **tras confirmar** (`after_commit`; un cambio deshecho no llega) con `indice.indexar_en_fondo`.
- **Reindexado inicial y red de seguridad**: `pendientes()` de cada fuente de texto devuelve lo que no está en
  `conocimiento_indexados` o cambió después de indexarse (`updated_at`/`created_at` > `indexado_en`). La tarea
  `conocimiento-reintentar` (cada 15 min, por lotes) indexa así todo lo existente tras la migración y lo que un evento
  perdido dejara atrás. `POST /conocimiento/reindexar` sigue reindexando todas las fuentes de la empresa.
- Fragmentos de texto: un párrafo por bloque (cita por párrafo, sin página); huella = clasificación + título + texto.

## 26.2 Una sola base de conocimiento (deuda #62)

- `ai_kb_articles` **se fusiona en `sd_kb_articles` con los mismos ids** (no hace falta tabla de correspondencia):
  número `KB-xxxx` siguiente de su empresa, `is_ai_generated = True`, categoría libre en `categoria_ia`, etiquetas
  (lista JSON → texto con comas), visitas, votos útiles, revisor, ticket de origen y fechas; publicada → `published`,
  si no → `draft`; **nunca pública** (no estaba en el portal); con su versión 1. Lo único que no se copia es su vector,
  que se rehace en el índice. Si quedara alguna sin fusionar, la tabla no se borra (aviso en el registro).
- Se retiran `ai_kb_articles`, `sd_kb_articles.embedding` (JSON) y `sd_kb_articles.embedding_vec` (pgvector, migración
  116) con sus HNSW, `services/service_desk/kb_vectores.py`, `ai_modules._base.compute_kb_embedding` y
  `kb_vector_search`. La búsqueda por significado de la KB es la del índice común.
- **Rutas `/ai-modules/kb*` iguales** (misma forma de respuesta) sobre la KB única: listar los generados por IA,
  generar desde un ticket (nace **borrador interno**, con número y versión, y lo publica quien revisa: mismo ciclo
  editorial, BPM `kb_authoring`), buscar (el buscador de la KB, con el permiso de quien busca), reindexar (la KB de la
  empresa en el índice) y editar (solo los generados por IA, con versión).
- **Regresión de F2 arreglada**: sin modelo de frases, `kb_vector_search` devolvía vacío. Ahora el índice busca por
  texto completo (o palabras en SQLite) y, si aún no tiene el artículo, `kb_sugerencias` cae a palabras sobre la tabla.
- Contradicciones de la pasada diaria (`kb_calidad._contradicciones`): el vector de cada artículo es el de su primer
  fragmento en el índice, con la firma más frecuente (vectores de modelos distintos no se comparan).

## 26.3 Nexus, Service Desk y huecos de conocimiento

- `kb_sugerencias.sugerir(db, texto, solo_publico, user=)` va al índice (`fuentes_solo=("kb",)`,
  `alcance.solo_publicado`). `score` según `method`: `vector` (coseno del mejor fragmento) o `words` (fracción de
  palabras de la consulta presentes en el artículo), las mismas escalas que los umbrales `SD_KB_RAG_MIN_SCORE_*`.
- **Nexus** (`ai_chat/core_service`): `kb_calidad.contexto(..., user=user)` → artículos del índice con el permiso de la
  persona, corrección del experto delante y citas `[KB-n]`.
- **Service Desk**: la sugerencia de respuesta (`ai_suggest_service`) pasa la persona; el portal y el bot del portal
  (sin persona) ven lo publicado y público.
- **Huecos** (`sd_kb_gaps`): una abstención del índice (`preguntar`) se apunta como pregunta sin respuesta con origen
  `indice_<canal>` (pantalla, nexus, mcp, service_desk) y una valoración negativa con `indice_valoracion`; se agrupan
  con las repetidas y siguen su flujo de siempre (responsable, plazo, tarea, cierre al publicar). Con la pregunta ya
  redactada por la gobernanza de IA. Nunca tumba la respuesta (punto de guardado).

## 26.4 D13: enlaces en lugar de FK

- Migración 226: lo que quede en `documents.project_id/client_id/milestone_id/task_id/ticket_id` pasa a
  `documentos_enlaces` (si falta) y la `category` de un documento sin tipo pasa al tipo de su clave; después se borran
  las 6 columnas, sus índices y, en PostgreSQL, el tipo `documentcategory`.
- **Sin compatibilidad en el modelo (F5, §27.6)**: en F4 `Document.project_id` (y los otros 4) y `Document.category`
  quedaron como atributos híbridos que leían y escribían enlaces y el tipo; en F5 se **retiraron** (con el
  `before_flush` `_resolver_categorias` y `FK_DE_FICHA`). Ahora cada módulo lo dice explícito:
  - **Crear**: `Document(..., tipo_id=tipos.tipo_de_clave(db, org, "<clave>"))` o, si el documento aún no tiene
    empresa, `tipos.asignar(db, doc, "<clave>")` tras guardarlo; y `enlaces.asegurar(db, doc, "project", id)` o
    `enlaces.asegurar_fichas(db, doc, usuario, project_id=…, client_id=…)`. El enlace y el tipo son SIEMPRE de la
    empresa del documento.
  - **Leer**: `enlaces.ficha_de(doc, "project")` (la del enlace más antiguo), `enlaces.fichas_de(doc)` (los 5 nombres
    de siempre) y `tipos.categoria_de(doc)` (la clave del tipo; un tipo propio de la empresa sale como `other`).
  - **Consultar**: `enlaces.de_la_ficha("project", id)` y `tipos.de_la_categoria("legal")` («other» incluye sin tipo).
  - **API de siempre, igual**: `POST /documents` y `POST /documents/upload` aceptan `project_id`, `client_id`,
    `milestone_id` (en la subida, nuevo en F5), `task_id`, `ticket_id` y `category` y los convierten en enlaces y tipo
    (`_ubicar`); `PATCH /documents/{id}` con `category` cambia el tipo; `?project_id=` y `?category=` filtran por enlace
    y por tipo; la ficha devuelve los 5 identificadores y `category` calculados.
- Lecturas por ficha explícitas sobre enlaces (`enlaces.de_la_ficha`): `/by-project`, `/by-task`, `/by-ticket` y las
  nuevas `/by-client/{id}` y `/by-milestone/{id}`; el permiso implícito «miembro del proyecto» (§3) mira los enlaces de
  proyecto (todos, no solo el primero); adjuntos del ticket (`adjuntos_de_canal`) y plantilla desde proyecto.
- Se retiraron `enlaces.reflejar_fk` y el vaciado de la FK al desenlazar (ya no hay dos copias que mantener iguales).
- Se borran `enlaces_documentales` y `carpetas_documentales` (conector antiguo, F0; sin filas: si tuvieran, no se
  borran y se avisa) y su modelo `app/models/conectores.py`.

## 26.5 Rutas nuevas

| Método y ruta | Capacidad | Qué |
|---|---|---|
| `GET /documents/papelera/carpetas[?empresa=true]` | `documentos.ver` (`empresa=true`: `documentos.administrar`) | Carpetas en la papelera (las que tiré; o todas): raíz del lote, padre en la papelera, carpetas y documentos que volverían |
| `POST /documents/{id}/restaurar` `{destino?}` | `documentos.ver` + admin del documento | Si su carpeta está en la papelera: sin `destino` → 409 `documento_carpeta_en_papelera`; `carpeta` restaura la carpeta (desde la más alta del camino en la papelera, con su lote); `raiz` lo deja en la raíz |
| `GET /documents/{id}/descarga-marcada[?version_id=]` | `documentos.ver` + lector | Descarga con marca de agua (§26.7); auditada (una entrada `DOWNLOAD` con versión y marca; D-15) |
| `GET /documents/by-client/{id}`, `/by-milestone/{id}` | sesión + permiso único | Documentos enlazados con la ficha (D13) |
| `POST /conocimiento/preguntas/{id}/valorar` `{valor: 1/-1, comentario?}` | `conocimiento.preguntar` + quien preguntó | Valoración (la última vale); −1 apunta un hueco; auditada `CONOCIMIENTO_VALORACION` sin el texto del comentario (solo si lo hay y su huella) |
| `PATCH /notebook/notebooks/{id}` `{en_indice}` | `cuaderno.usar` + dueño | Incluir el cuaderno en el índice común |

`GET /conocimiento/preguntas` trae `valoracion` y `valoracion_comentario`. +1 ruta de escritura con guarda en
`tests/test_guardas_deniegan.py` (1496). CORS expone `X-Marca-De-Agua`.

## 26.6 Concesiones de documento y de carpeta: no se fusionan (justificación)

Se estudió fusionar `document_permissions` (documento) y `documentos_permisos` (carpeta) en una tabla con
`documento_id` o `carpeta_id`. **No se hace**:

1. No duplican lógica: una sola regla (`permisos.py`, §3) las lee a las dos con los mismos sujetos y niveles, y un solo
   predicado SQL (`legibles`) decide la lectura en lista, árbol, índice y Nexus. No hay dos verdades que reconciliar.
2. Romperían la API pública de siempre: `/documents/{id}/permissions` devuelve y borra por id de `document_permissions`
   (pantalla, semilla, ABAC por objeto, 6 ficheros de tests) y la de carpeta tiene su propio contrato (409 por repetida,
   caducidad, `denegar`).
3. Semántica distinta que una tabla única obligaría a vigilar con `CHECK`: la concesión de carpeta **hereda** por la
   rama y puede cortarse (`hereda_permisos`); la de documento no hereda y gana a una denegación heredada (regla 3).
4. RGPD y retención ya las tratan juntas (`documentos/rgpd.py`: copia y supresión de las dos).

Si un día se quiere una tabla, la vía es una vista `documentos_concesiones` (UNION) para informes, sin tocar la API.

## 26.7 Marca de agua (confidencial o superior)

- Umbral `DOCUMENTOS_MARCA_DESDE` (Config. dinámica, grupo `storage`, defecto `confidencial`; Configuración ›
  Documentos). Sobre la clasificación EFECTIVA (§7).
- **Descarga**: los PDF salen con «CLASIFICACIÓN · nombre y correo · fecha UTC» en diagonal en cada página
  (`pypdf` + `reportlab`, ya en requirements). Por `GET …/descarga-marcada` y también en la entrega local
  (`/documents/file/...`). Otros formatos salen tal cual con `X-Marca-De-Agua: no-aplicable` (la pantalla lo avisa).
  Un PDF que no se puede marcar (cifrado, roto) **no se entrega**: 409 `documento_sin_marca`.
- **Vista previa**: capa semitransparente con el mismo texto (no bloquea la interacción).
- ~~Pendiente (F5): marcar imágenes y ofimática (convertir a PDF) y la descarga directa presignada de S3~~: hecho en
  F5 (§27.3).

## 26.8 Pantallas (F4)

- **Papelera**: Documentos / Carpetas y mía / de la empresa; restaurar carpeta (desactivado si su padre está en la
  papelera); restaurar documento con carpeta en la papelera pregunta en un `Modal` («Restaurar también su carpeta» /
  «Dejarlo en la raíz»).
- **Preguntar**: «Útil» / «No útil» bajo cada respuesta; «No útil» pide comentario opcional y avisa de que se apunta
  como hueco.
- **Configuración › Documentos**: salud del índice (fuentes por estado, sin indexar, fragmentos, con vector, retenidos
  por bloqueo, texto completo, pgvector, firma, fallidos) y «Reindexar todo», con `documentos.administrar`; ajuste de
  la marca de agua.
- **Búsqueda** (`/search`): grupo «Documentos» desde `GET /conocimiento/buscar` (3 letras o más; si falla, el resto
  sigue), con la fuente (documento, artículo, página de wiki, lección, página del cuaderno) y la cita.
- **Nexus Agent**: las citas de `buscar_documentos` / `preguntar_documentos` son pulsables y `[n]` lleva a la cita.
- **Marca de agua** en la vista previa y descarga marcada en la ficha.
- **Mi cuaderno**: «Índice de búsqueda» (solo el dueño) con la explicación de activar y desactivar.
- **Ficha de cliente**: lee `GET /documents/by-client/{id}` (enlaces).
- Las citas abren su elemento: `/wiki?page=`, `/lessons?leccion=`, `/service-desk?kb=` (nuevos), `/documents?doc=` y
  `/notebook?page=` (ya estaban).
- Textos es/en/zh: 64 claves nuevas en `documentos` y 9 en `cuaderno`; `ajuste_DOCUMENTOS_MARCA_DESDE`.

## 26.9 GRC

- **Auditoría encadenada**: `INDEX_ON`/`INDEX_OFF` (cuaderno), `CONOCIMIENTO_VALORACION`, `DOWNLOAD` (marca),
  `RESTORE` de carpeta al restaurar con destino; lo de siempre en KB (versiones), wiki (versiones), lecciones.
- **Retención y bloqueo legal**: los fragmentos de las fuentes nuevas son del tipo `conocimiento_fragmentos` (§21: el
  reindexado y la retirada los retiran sin borrar si están bloqueados). Los artículos fusionados son filas de
  `sd_kb_articles` con su retención de siempre. La papelera de carpetas respeta el bloqueo por rama (§6).
- **RGPD**: la copia incluye la valoración y su comentario; la supresión borra pregunta y valoración (anonimiza si
  está bloqueada) y **los fragmentos del cuaderno de la persona** y los que quedaron sin página (el RGPD del cuaderno
  corre antes; lo bloqueado se retira sin borrar). KB, wiki y lecciones son de la empresa: sus fragmentos siguen a su
  artículo, página o lección (art. 17.3.b/e).
- **Privilegios**: mínimo privilegio sin cambios: valorar solo lo propio; papelera de la empresa con
  `documentos.administrar`; el índice del cuaderno solo lo cambia el dueño; cada fuente con su predicado.
- **Multitenant**: sin tablas nuevas; las fuentes unen por id **y empresa** en los dos lados (un fragmento no puede
  apuntar a una fila de otra empresa); `sin_filtro_de_tenant` solo con la empresa explícita al cargar.
- **BPM**: «Creación de Artículos KB» (`kb_authoring`) no cambia de pasos (contadores iguales); su descripción dice que
  los generados por IA nacen en borrador y que lo publicado se indexa (es/en/zh).

## 26.10 Lo que queda para F5

Todo hecho en F5 (30-11-2026, §27):

- ~~Portal: preguntas sobre lo publicado (canal `portal`), incluida la wiki publicada al portal (D10)~~: §27.1.
- ~~Medios transcritos con cita por segundo (D11)~~: §27.2.
- ~~Marca de agua de imágenes y ofimática, y retirar la descarga presignada directa para lo confidencial~~: §27.3.
- ~~Nexus: una sola serie de citas; citas en NexusAssist~~: §27.4.
- ~~Ficha de hito con pestaña de documentos~~: `components/documentos/FichaDeHito.tsx` (cajón con Resumen y Documentos,
  el mismo `DocumentosDeFicha` sobre `/by-milestone/{id}`; la subida manda `milestone_id` y el proyecto del hito), que se
  abre con «Documentos» desde cada tarjeta de hito (`MilestoneBillingPage`). No había ficha de hito.
- ~~Retirar los atributos de compatibilidad `Document.project_id`/`category`~~: §27.6.
- ~~Cola Celery propia `documentos`; docling (D4); texto completo por idioma~~: §27.4 y §27.5.

---

# Portal, medios y cierre (F5)

**Estado:** hecha el 30-11-2026 y probado en la prueba general del 01-12-2026 (tests escritos en `tests/test_gestor_documental_f5.py`,
`tests/test_retirada_compatibilidad_documentos_f5.py` y `frontend/src/__tests__/gestorDocumentalF5.test.tsx`; se
ejecutan en la prueba general). Decisiones: D10 (portal, solo lo publicado), D11 (medios con el STT propio, nada de
URL), D4 (docling opcional), D6 (nada por encima del tope a un servicio externo). Es la última fase del gestor.

| Pieza | Dónde |
|---|---|
| Migración | `alembic/versions/228_documentos_f5.py` (padre `227_flujos_en_bpm`; **única cabeza**) |
| Portal | `app/services/conocimiento/portal.py`, `fuentes/portal_documento.py`, `fuentes/wiki.py` (alcance del portal), rutas en `app/api/v1/endpoints/client_portal.py` (`/portal/conocimiento/*`) |
| Medios | `app/services/conocimiento/medios.py`, `extraer.py` (`es_medio`), `trocear.py` (segundos), `fuentes/documento.py`, modelo `DocumentoTranscripcion` (`app/models/conocimiento.py`), rutas `GET/POST/DELETE /documents/{id}/transcripcion` |
| Marca de agua | `app/services/documentos/marca_de_agua.py` (`preparar_entrega`, `marcar_imagen`, `a_pdf`, `url_de_descarga`), `documents_service.py` y `endpoints/documents.py` (sin URL directa), `documentos_gestor.py` (descarga marcada) |
| Nexus | `app/services/ai_chat/tool_execution/documentos.py` (`abrir_serie`, `renumerar`), `agent_loop.py`, `endpoints/ai_chat.py`; NexusAssist: `ai_chat/core_service.py` (`citas_del_indice`, `citas_usadas_en`), `kb_calidad.contexto` (fuentes con `enlace`) |
| Cola e idioma | `app/core/segundo_plano.py` (`cola_de`, `_sin_cola="planificador"`), `app/worker.py` (`TAREAS_DE_DOCUMENTOS`, `documentos-transcribir`), `app/main.py` (ejecutor «documentos»), `conocimiento/idioma.py`, `vectores_pg.py` (`tsv_idioma`), `buscar.py`, `salud.py` |
| Pantallas | `pages/portal-client/PortalPreguntarALaDocumentacion.tsx`, `components/documentos/FichaDeHito.tsx`, `FichaDeDocumento.tsx` (reproductor y transcripción), `PreguntarALosDocumentos.tsx` (cita por segundo), `NexusAssistPanel.tsx`, `NexusAgentPage.tsx`, `ConfigDocumentos.tsx` |
| Errores | `scripts/codemods/errores_con_codigo/documentos_f5.json` (+ `documento_sin_marca` ampliado en `fusion_de_conocimiento.json`) |
| BPM | `document_media_transcription`, `portal_knowledge_question` (`bpmn_process_service.py` y `frontend/src/pages/bpm/catalogo/`) |

## 27.1 Preguntas en el portal de clientes (D10)

- **Rutas** (sesión del portal, `get_current_client`): `GET /portal/conocimiento/estado` (`{activo}`), `POST
  /portal/conocimiento/preguntar` `{pregunta, lang?}` (también `@limiter` 20/min por IP), `GET
  /portal/conocimiento/preguntas` y `POST /portal/conocimiento/preguntas/{id}/valorar` `{valor, comentario?}`.
- **Qué ve el cliente** (`portal.FUENTES_DEL_PORTAL`): KB **publicada y pública** de su empresa, páginas de wiki con
  visibilidad `portal`, **publicadas**, activas, de un espacio activo de SUS proyectos o de un espacio de empresa de
  SU empresa (el mismo `_portal_visible_wiki_filter` que la pantalla del portal) y la fuente nueva
  **`portal_documento`** (documentos del módulo `portal_cliente` visibles al cliente de SUS proyectos; antes filas de
  `client_documents`, §28). Nunca documentos del
  gestor, lecciones ni cuadernos (sus predicados sin persona dan `false()`).
- **Permisos ANTES de la similitud**: el cliente va en `alcance["cliente_portal"]` y cada adaptador lo convierte en
  su predicado SQL, dentro de la consulta que ordena (§17). Sin el alcance, la wiki y `portal_documento` no dan nada.
- **`portal_documento`**: título y descripción; el contenido del fichero solo si `file_url` es un fichero del
  gestor de la misma empresa **y** su documento es `publico` (si no, el cliente no puede abrir ese fichero y el
  índice no se lo da a trozos). **Nunca se descarga una URL externa** (SSRF). Se indexa al subirlo
  (`fuente_cambiada` en `client_portal_service/documentos.upload_document`) y por `pendientes`.
- **D6**: la misma regla que el resto (`preguntar.responder`, que ahora comparten pantalla, Nexus, MCP y portal):
  por encima del tope, IA local o extractos. Al cliente no se le devuelven rutas ni ids internos
  (`portal.CAMPOS_DE_CITA`: sin `enlace`, `version_id` ni `documento_id`); la pantalla abre cada cita en el portal.
- **Idioma**: el de la pantalla del portal (`lang`) o la ficha del cliente; los textos de respuesta (abstención,
  extractos, citas, niveles, segundo) tienen los 8 idiomas del portal (`textos_de_salida_conocimiento.py`). Abstención
  propia del portal: «No encuentro información suficiente en lo publicado para ti…».
- **Límites**: `CONOCIMIENTO_PORTAL_ACTIVO` (403 `conocimiento_portal_desactivado`), ritmo por usuario del portal
  `CONOCIMIENTO_PORTAL_PREGUNTAS_POR_MINUTO` (429), gasto diario propio y el interruptor del Gobierno de IA.
- **Registro**: `conocimiento_preguntas` con canal `portal`, `client_user_id` (columna nueva) y `user_id` vacío;
  `CONOCIMIENTO_PREGUNTA`/`CONOCIMIENTO_VALORACION` en la auditoría encadenada (huella y citas, nunca el texto).
  Abstención y «no útil» → hueco de la KB con origen `indice_portal`.

## 27.2 Vídeo y audio con transcripción propia y cita por segundo (D11)

- **Qué**: las versiones de vídeo o audio subidas al gestor (`extraer.es_medio`: extensión o MIME `audio/*`,
  `video/*`). Nada de URL ni yt-dlp.
- **Flujo**: al indexar, un medio sin transcribir crea su fila en `documentos_transcripciones` (`pendiente`) y queda
  **en espera** visible: `conocimiento_indexados.estado = en_espera` y `documents.estado_indice =
  transcripcion_pendiente` (no cuenta como intento ni se marca fallido). La transcripción va a la **cola
  `documentos`** tras confirmar; sin Redis **no** se ejecuta en la petición: la recoge la tarea `documentos-transcribir`
  (cada 5 min). Hecha → el documento vuelve a «pendiente» y se indexa con sus segmentos.
- **Proveedores (D6)**: primero lo **local**: `faster-whisper` (extra opcional), el binario `whisper`
  (`WHISPER_LOCAL_BIN`, salida JSON con segmentos) o un servidor de transcripción compatible con OpenAI en la red
  propia (`CONOCIMIENTO_STT_URL_LOCAL`, o la dirección de un proveedor **local** del Hub de IA; solo direcciones
  locales o privadas, sin resolver nombres). Si no hay local y la clasificación efectiva **no pasa** del tope, el STT
  de la empresa (`STT_PROVIDER` y respaldos; con su tope de gasto y su registro de uso en `voice`); ese solo da texto
  y los segundos se reparten por longitud (`aproximada = true`, la pantalla lo dice). Si pasa del tope y no hay local:
  **no se manda a nadie**, estado `sin_proveedor` (`sin_stt_local`), visible; la tarea lo vuelve a mirar.
- **Estados**: `pendiente`, `en_curso`, `hecha`, `sin_proveedor`, `fallida` (tras `CONOCIMIENTO_REINTENTOS_MAX`),
  `borrada`. `ffmpeg` (si está) saca el audio mono 16 kHz y la duración.
- **Cita por segundo**: cada segmento es un bloque con `segundo_ini`/`segundo_fin`; un fragmento va del primero al
  último de sus segmentos; la cita lleva `segundo` y `segundo_fin` y su enlace es `/documents?doc=…&segundo=N`; la
  ficha abre el reproductor (`<video>`/`<audio>` con el fichero pedido a la descarga marcada) en ese segundo. En la
  respuesta escrita: «min. 1:15».
- **Rutas**: `GET /documents/{id}/transcripcion` (lector; estado y segmentos; queda como vista en el registro de
  accesos), `POST` (editor: transcribir de nuevo, `TRANSCRIBE_REQUEST`), `DELETE` (administrador: borra segmentos y
  fragmentos, salvo bloqueo legal 409; `TRANSCRIPT_DELETE`; queda `borrada` y no se vuelve a transcribir sola).
- **Ajustes**: `CONOCIMIENTO_TRANSCRIBIR`, `CONOCIMIENTO_MEDIO_MB_MAX`, `CONOCIMIENTO_LOTE_TRANSCRIPCION`,
  `CONOCIMIENTO_STT_URL_LOCAL`.

## 27.3 Marca de agua en imágenes y ofimática; sin descarga directa

- **Imágenes** (PNG, JPEG, WebP, TIFF, BMP, GIF): el mismo texto en diagonal con Pillow, en su formato (`marcada`). SVG
  no (es código).
- **Ofimática** (Word, Excel, PowerPoint, OpenDocument, RTF): a PDF con LibreOffice (`DOCUMENTOS_CONVERSOR_OFIMATICA`,
  sin red, en temporal) y se marca el PDF (`marcada-pdf`; baja como `.pdf`).
- **Sin marca posible** (sin LibreOffice, conversión fallida, otros formatos): `DOCUMENTOS_MARCA_SIN_CONVERSOR`:
  `entregar` (defecto, como en F4: sale tal cual con `X-Marca-De-Agua: no-aplicable`, auditado) o `bloquear` (409
  `documento_sin_marca`). Un PDF que no se puede marcar sigue sin entregarse (409) en los dos casos. Decisión: el
  defecto mantiene el comportamiento de F4 para no cortar descargas de formatos sin marca (zip, vídeo…); la empresa
  que lo necesite (TISAX) lo endurece.
- **Sin descarga directa** para lo que llega al umbral: las respuestas de documentos llevan `requiere_marca` y
  `download_url`/`s3_url` vacíos (lista, ficha, versiones, subida de versión); no se guarda URL presignada en caché.
  La entrega local con solo el token del enlace (sin sesión) responde 403 `documento_descarga_directa_no_permitida`.
  Solo queda `GET /documents/{id}/descarga-marcada` (sesión, ABAC, nivel lector, marca y auditoría).

## 27.4 Nexus, NexusAssist y texto por idioma

- **Una serie de citas por ejecución** de NexusAgent: los dos bucles (`agent_loop.run_tool_use_loop` y el SSE de
  `ai_chat`) abren la serie en la sesión; `buscar_documentos` y `preguntar_documentos` renumeran: un fragmento ya
  citado repite número, uno nuevo toma el siguiente, y los `[n]` de la respuesta cambian a la vez. MCP y llamadas
  sueltas, como antes. La pantalla junta las citas de todos los pasos en un mapa por `n`.
- **NexusAssist** (sin herramientas): además de la KB (`[KB-n]`, ahora con `fuente` y `enlace`), el prompt lleva
  hasta 6 fragmentos del índice común (documento, wiki, lección, cuaderno) con el permiso de la persona y **solo los
  que no pasan del tope** de la IA externa (el proveedor de NexusAssist puede ser externo). La respuesta trae `citas`:
  las que el texto usa de verdad. `CONOCIMIENTO_NEXUSASSIST_CITAS` lo apaga. Desde el 30-11-2026 también se guardan
  en el mensaje y salen al recuperar la conversación del historial (§27.4.1).
- **Texto completo por idioma**: cada fragmento guarda su idioma (`idioma.detectar`: palabras vacías de es, en, pt,
  fr, de, it; CJK por sus caracteres; si no hay señal, el de la empresa). En PostgreSQL, columna `tsv_idioma` (fuera
  del modelo, como `tsv`) con la configuración de su idioma (`CONOCIMIENTO_TEXTO_POR_IDIOMA`; la configuración va
  como parámetro y `CAST` a `regconfig`, nunca concatenada) e índice GIN. La búsqueda une `simple` **o** el idioma de
  quien busca (`greatest` de los dos rangos): nada de lo que se encontraba deja de encontrarse. Lo anterior a la 228
  lo rellena por lotes la salud diaria (`rellenar_idioma`, 2000 por pasada).

### 27.4.1 Citas de NexusAssist guardadas en el mensaje (30-11-2026, migración 233)

- **Qué**: columna `ai_messages.citas` (texto JSON, nula; migración `233_citas_de_nexusassist`, autónoma, idempotente,
  SQLite y PostgreSQL). `POST /ai/chat` guarda en el mensaje del asistente las citas que la respuesta usa
  (`citas_usadas_en`) con `persist_chat_response(..., citas=)`; `GET /ai/conversations/{id}` las devuelve en cada
  mensaje (`citas`) y el panel (`NexusAssistPanel.mensajesDe`) las pinta igual que en vivo, pulsables con su enlace.
- **Sin extracto** (`core_service.CAMPOS_DE_CITA_GUARDADA`): se guarda la referencia (fuente, id, título, versión,
  página, párrafo, hoja, segundo, fragmento, clasificación) y el enlace, nunca el texto citado. Minimización RGPD: el
  extracto puede llevar datos personales y el permiso sobre lo citado puede cambiar; el enlace abre lo citado con los
  permisos de ese momento. Al recuperarlas, `extracto` es nulo y `guardada` verdadero.
- **GRC**: sin auditoría nueva (es parte del mensaje, que ya se registra en `ai_action_logs`). Retención y bloqueo
  legal: los de la conversación (`ai_conversations` en `app/db/bloqueo_legal.py`; los mensajes se borran con ella en
  cascada). La supresión de la persona (`supresion_service`) trata el mensaje como hasta ahora; las citas solo llevan
  referencias a lo citado (no el texto), y el título de un documento no es dato de quien pregunta. Sin privilegios
  nuevos: solo la dueña de la conversación la recupera.
- Las conversaciones anteriores a la 233 quedan sin citas (no se pueden reconstruir). Test:
  `tests/test_restos_superadmin_y_nexus_2026_11_30.py` §2.

## 27.5 Cola propia de documentos, docling y planificador sin Redis

- **Celery**: `CELERY_COLA_DOCUMENTOS` («documentos»). Van a ella las tareas del gestor y del índice
  (`TAREAS_DE_DOCUMENTOS`: purga, revisión, reintento, salud y transcribir) y lo que `encolar` manda desde
  `app.services.conocimiento.*`/`app.services.documentos.*` (`segundo_plano.cola_de`). El worker la consume con `-Q
  celery,documentos` (docker-compose, setup.sh, setup.bat); vacío el ajuste, la cola general como antes.
- **Sin Redis**: APScheduler replica el calendario y pone esas tareas en su **ejecutor propio «documentos»** (un hilo):
  indexar o transcribir no frenan al resto. `encolar(..., _sin_cola="planificador")` no ejecuta en la petición lo
  pesado (transcribir).
- **docling** (D4): opcional, solo con `CONOCIMIENTO_DOCLING = true` y docling instalado; por página si la versión lo
  permite; si falla, `pypdf`. Medido el 01-12-2026 con 21 PDF públicos (§27.5.1): mismo texto, tablas como tabla, pero
  ~580 veces más lento y ~2 GB por documento, y ninguna versión cabe con los pines: no va de serie y sale de
  `requirements-documentos.txt`.

## 27.5.1 Medición de docling y decisión (01-12-2026)

**Corpus**: 21 PDF públicos descargados de internet (no están en el repositorio): artículos de arXiv a dos columnas con
tablas (Attention, informe de docling, ResNet, BERT, Bahdanau), formularios del IRS (W-9, W-4, 1040, 1099-NEC, SS-4),
normas (RFC 9562, NIST CSF 2.0, NIST SP 800-63B, RGPD en el DOUE a dos columnas, LOPDGDD en el BOE), informes con
tablas (Reserva Federal H.8 y G.19, boletín del BCE) y tres patentes antiguas escaneadas (RSA, Bell, Edison; imágenes
con una capa de OCR antigua de Google). Para que cuadre el tiempo, las **5 primeras páginas** de cada uno (96 páginas
en total), las mismas para los tres extractores.

**Cómo**: `app/services/conocimiento/extraer.py` tal cual (`_pdf` y `_pdf_docling`), un proceso por medida (tiempo y
pico de memoria RSS aislados), en Linux (contenedor `python:3.12-slim`, 12 CPU visibles, 7,6 GB, sin GPU), con
`pypdf` 6.21.4, tesseract 5.5.0 y **docling 2.155.0** (docling-core 2.109.0, torch 2.15.0+cpu) en un entorno aparte:
ninguna versión de docling cabe con los pines del repositorio (ver abajo). Modelos ya descargados antes de medir (la
primera conversión, con la descarga, tardó 6 min 27 s).

| PDF | págs | pypdf: car. / s | pypdf+OCR: car. / s | docling: car. / tablas / s / MB | vocab. docling cubre de pypdf+OCR | vocab. nuevo de docling |
|---|---|---|---|---|---|---|
| 01_attention.pdf | 5 | 14631 / 0.15 | 14631 / 0.14 (OCR 0 pág.) | 14493 / 0 / 130.05 / 1772.4 | 96 % | 9 |
| 02_docling_report.pdf | 5 | 16586 / 0.38 | 16586 / 0.38 (OCR 0 pág.) | 16703 / 0 / 277.15 / 1823.5 | 95 % | 16 |
| 03_resnet.pdf | 5 | 23552 / 0.56 | 23552 / 0.66 (OCR 0 pág.) | 22364 / 0 / 251.97 / 1874.1 | 85 % | 44 |
| 04_bert.pdf | 5 | 20858 / 0.43 | 20858 / 0.25 (OCR 0 pág.) | 20092 / 0 / 75.62 / 1855.2 | 80 % | 59 |
| 05_irs_w9.pdf | 5 | 34630 / 0.24 | 34630 / 0.15 (OCR 0 pág.) | 35848 / 0 / 86.9 / 2446.9 | 100 % | 1 |
| 06_irs_w4.pdf | 5 | 25712 / 0.35 | 25712 / 0.49 (OCR 0 pág.) | 31221 / 0 / 155.97 / 2155.9 | 100 % | 1 |
| 07_irs_1040.pdf | 2 | 10150 / 0.17 | 10150 / 0.22 (OCR 0 pág.) | 5618 / 0 / 27.54 / 1359.4 | 67 % | 1 |
| 08_rfc9562.pdf | 5 | 9371 / 0.07 | 9371 / 0.06 (OCR 0 pág.) | 9941 / 1 / 78.8 / 1969.9 | 100 % | 1 |
| 09_nist_csf2.pdf | 5 | 8300 / 0.26 | 8300 / 0.24 (OCR 0 pág.) | 8432 / 1 / 96.96 / 2200.9 | 99 % | 3 |
| 10_patente_rsa_escaneada.pdf | 5 | 11728 / 0.22 | 11728 / 0.24 (OCR 0 pág.) | 8734 / 0 / 341.62 / 2521.9 | 78 % | 39 |
| 11_boe_lopdgdd.pdf | 5 | 13405 / 0.19 | 13405 / 0.09 (OCR 0 pág.) | 13511 / 0 / 123.26 / 1986.0 | 99 % | 1 |
| 12_fed_h8.pdf | 5 | 14372 / 0.22 | 14372 / 0.82 (OCR 0 pág.) | 18931 / 0 / 356.39 / 2103.8 | 99 % | 1 |
| 13_rgpd_doue.pdf | 5 | 26215 / 0.56 | 26215 / 0.43 (OCR 0 pág.) | 26040 / 0 / 42.1 / 1721.0 | 100 % | 0 |
| 14_bahdanau.pdf | 5 | 17780 / 0.16 | 17780 / 0.16 (OCR 0 pág.) | 17548 / 0 / 32.97 / 1745.2 | 85 % | 43 |
| 15_nist_80063b.pdf | 5 | 8003 / 0.38 | 8003 / 0.48 (OCR 0 pág.) | 8362 / 0 / 86.58 / 1957.6 | 98 % | 3 |
| 16_patente_bell_escaneada.pdf | 5 | 16602 / 0.21 | 16914 / 6.23 (OCR 1 pág.) | 16390 / 0 / 238.31 / 2175.4 | 71 % | 144 |
| 17_irs_1099nec.pdf | 5 | 10898 / 0.14 | 10898 / 0.13 (OCR 0 pág.) | 11056 / 0 / 142.92 / 2018.1 | 100 % | 2 |
| 18_fed_g19.pdf | 3 | 10119 / 0.07 | 10119 / 0.07 (OCR 0 pág.) | 15491 / 0 / 217.67 / 1921.3 | 98 % | 4 |
| 19_patente_edison_escaneada.pdf | 4 | 11292 / 0.17 | 11292 / 0.18 (OCR 0 pág.) | 10792 / 0 / 165.17 / 2168.4 | 35 % | 493 |
| 20_ecb_bulletin.pdf | 5 | 9607 / 0.32 | 9607 / 0.35 (OCR 0 pág.) | 9774 / 0 / 66.17 / 2060.3 | 100 % | 2 |
| 21_irs_ss4.pdf | 2 | 9622 / 0.09 | 9622 / 0.1 (OCR 0 pág.) | 10501 / 0 / 81.81 / 1867.4 | 98 % | 1 |

«car.» = caracteres extraídos (espacios normalizados); «vocab. … cubre» = qué parte de las palabras distintas que saca
`pypdf`+OCR saca también docling; «vocab. nuevo» = palabras distintas que solo saca docling. «Tablas» = tablas que
docling deja como tabla Markdown después de trocear (el resto de su salida y toda la de `pypdf` es texto corrido).

**Totales (96 páginas)**:

| | pypdf (lo de hoy) | pypdf + OCR tesseract | docling |
|---|---|---|---|
| Texto | 323 433 car. | 323 745 car. (OCR en 1 página) | 331 842 car. (+2,6 %) |
| Tablas como tabla | 0 | 0 | 71 bloques (RFC 31, NIST CSF 20, W-9 4, H.8 4, G.19 3…) |
| Tiempo | 5,3 s (0,06 s/pág.) | 11,9 s | 3 075,9 s (32 s/pág.; ~580 veces más) |
| Memoria pico | 42 MB | 98 MB | 2 522 MB (1,4–2,5 GB por documento) |
| Fallos | 0 | 0 | 0 |

Documento entero, como referencia: Attention (15 páginas) con docling, 585 s y 2,2 GB; con `pypdf`, 7 s.

**Lectura**:
- **Texto**: el mismo (±3 %). Lo que sacan los dos coincide en un 80–100 % del vocabulario en los artículos, normas e
  informes. Donde más difiere es en lo escaneado: docling vuelve a leer la imagen y en la patente de Edison mejora una
  capa de OCR antigua muy mala («To all whom it may concern» frente a «I‘! all whom it may M:»; 493 palabras nuevas),
  pero sigue con errores; en el 1040 saca menos texto que `pypdf` (5 618 frente a 10 150 car.).
- **Tablas**: es lo único que docling da y `pypdf` no: filas y columnas como tabla (H.8, G.19, NIST CSF, RFC). Con
  `pypdf` el texto de la tabla está, pero sin estructura.
- **Coste**: ~32 s y ~2 GB por página y documento en CPU. Un PDF de 100 páginas serían ~50 min de un worker. Además,
  `_pdf_docling` convierte el documento ENTERO aunque `paginas_max` sea menor (solo exporta las primeras).
- **Instalación**: `docling==2.15.1` (lo fijado el 30-11) **no funcionaba**: pip resolvía docling-core 2.84 y el
  import fallaba (`legacy_doc.base.BoundingBox`), así que el índice caía siempre a `pypdf` en silencio; y al instalarlo
  bajaba `huggingface_hub` 1.9.0 → 0.36.2 y `transformers` 5.10.4 → 4.57.6 en contra de `requirements-ml.txt` (pasaba
  en la imagen Docker, que lo instalaba de serie con `CON_EXTRAS_DOCUMENTOS=1`). Ninguna versión cabe con los pines
  actuales: hasta la 2.84 exige `huggingface_hub<1` (o `typer<0.22`) y desde la 2.88 `httpx>=0.28` (el repositorio fija
  `httpx==0.27.2`, `typer==0.24.1` y `huggingface-hub==1.9.0`).

**Decisión (01-12-2026)**: docling **no se activa de serie** y **sale de `requirements-documentos.txt`** (la imagen
Docker deja de instalar un docling roto y de bajar la pila de ML). Se queda como opción: `CONOCIMIENTO_DOCLING` sigue
existiendo y, sin docling instalado, no hace nada (`pypdf` de siempre). Solo compensaría para empresas cuyo valor
esté en las tablas de los PDF (estados financieros, normas con tablas), en la cola `documentos`, y antes haría falta:
(1) subir los pines `httpx`/`typer`/`huggingface-hub` en una ronda propia y probar la aplicación entera con ellos;
(2) que `_pdf_docling` convierta solo las páginas que se van a indexar; (3) un tope de páginas propio para docling.
Para los escaneados, lo de hoy es `tesseract` con `CON_OCR=1` (0,06 s por página con capa de texto; OCR solo de las
páginas sin texto).

## 27.6 Retirada de los atributos de compatibilidad (F5)

**Estado:** hecha el 30-11-2026 y probado en la prueba general del 01-12-2026 (test en `tests/test_retirada_compatibilidad_documentos_f5.py`; se ejecuta
en la prueba general). Sin migración: las columnas ya se borraron en la 226; esto solo quita código.

**Qué se retiró** de `app/models/documents.py`: los híbridos `Document.project_id`, `client_id`, `milestone_id`,
`task_id`, `ticket_id` (con `_FichaComparator`: `== x` era un `EXISTS` sobre enlaces) y `Document.category` (con
`_CategoriaComparator`), el `before_flush` `_resolver_categorias` (convertía una categoría escrita en el tipo de su
clave) y `FK_DE_FICHA` (la migración 226 tiene su propia copia; `enlaces.FK_A_ENTIDAD` es la del código). §26.4 dice
cómo se hace ahora.

**Ayudantes nuevos**:

| Dónde | Ayudante | Qué |
|---|---|---|
| `documentos/tipos.py` | `tipo_de_clave(db, org, clave)` | Id del tipo de esa clave **en esa empresa** (filtro explícito por empresa; siembra los de fábrica si faltan; clave desconocida → `other`; sin empresa → `None`, nunca el de otra) |
| | `asignar(db, doc, clave)` | El tipo de la empresa del documento (si aún no la tiene, guarda antes para que la sesión la selle) |
| | `categoria_de(doc)` / `de_la_categoria(c)` / `clave_de(c)` | Leer la categoría de siempre / predicado SQL / normalizar |
| `documentos/enlaces.py` | `asegurar(db, doc, entidad, id)` | Ahora entra en `doc.enlaces` (se lee al momento), valida la entidad y usa la empresa del documento |
| | `asegurar_fichas(db, doc, usuario, project_id=…, …)` | Los enlaces de los 5 nombres antiguos que traigan valor |
| | `ficha_de(doc, entidad)` / `fichas_de(doc)` | Leer la ficha (enlace más antiguo) / los 5 nombres de siempre |

`tipos.sembrar` filtra ahora por empresa de forma explícita (antes dependía del filtro de la sesión) y `por_categoria`
delega en `tipo_de_clave`.

**Medición** (búsqueda en `app/`, `scripts/` y `tests/`; los usos de `ClientDocument.project_id` son una columna real de
otra tabla y no cuentan):

| Fichero | Usos antes | Qué eran | Después |
|---|---|---|---|
| `app/services/documents_service.py` | 20 | alta JSON (4 argumentos) y subida (5), `_ubicar` (lee `doc.project_id`, `client_id` y `category` ×2), filtro `Document.category ==`, serializadores (lista 1, ficha 5), pop de `_categoria_pendiente` | 0 (`_ubicar` recibe `categoria` y `fichas` y crea los enlaces; `update_document` traduce `category` a tipo) |
| `app/services/alm_actas.py` | 1 | `Document(category=…)` | 0 (`tipos.asignar`) |
| `app/services/ausencias/documentos.py` | 1 | `category=other` | 0 (`tipo_id=tipo_de_clave`) |
| `app/services/certificaciones/generacion.py` | 2 | `category=`, `project_id=` | 0 (`tipo_id` + `enlaces.asegurar(project)`) |
| `app/services/proveedores/portal.py` | 1 | `category=other` | 0 |
| `app/services/reuniones/servicio.py` | 3 | `category=meeting_notes`, `project_id=`, `client_id=` | 0 (`asignar` + `asegurar_fichas`) |
| `app/services/service_desk/adjuntos_de_canal.py` | 2 | `category=other`, `ticket_id=` | 0 (`tipo_id` + enlace al ticket) |
| `app/services/service_desk/inbound_mail.py` | 2 | `category=other`, `ticket_id=` | 0 |
| `app/services/documentos/versiones.py` | 1 | `doc.category` sin tipo (flujo de aprobación) | 0 (sin tipo → `other`) |
| `app/api/v1/endpoints/analytics_extended.py` | 1 | `doc.category.value` (estadística por categoría) | 0 (`categoria_de`) |
| `app/db/bloqueo_legal.py` | 1 (dinámico) | `getattr(Document, "project_id"/"client_id") == valor` al buscar retenidos por bloqueo legal | 0 (`_campo_igual` → `de_la_ficha`) |
| `scripts/seed_full_data.py` | 7 | consulta `Document.project_id ==` y alta con 6 argumentos | 0 |
| `tests/` (4 ficheros) | 7 | `Document.ticket_id ==` ×3, `Document.project_id ==` ×2, `doc.project_id` y `doc.category` | 0 |
| **Total** | **49** (más el propio bloque del modelo) | | **0** |

No queda ningún uso: el test estructural recorre el árbol de sintaxis de `app/` y de la semilla buscando
`Document.<retirado>` y `Document(<retirado>=…)`. `abac_recursos` leía solo columnas de la tabla, así que desde F4 ya no
ofrecía `recurso.project_id` de un documento y una política ABAC «por proyecto» sobre documentos **no encajaba nunca**.
**Cerrado el 30-11-2026**: `abac_recursos._de_documento` lee los enlaces con el mismo predicado que el permiso implícito
de proyecto (`entidad = "project"` en `documentos_enlaces`) y expone `recurso.project_id`, `client_id`, `milestone_id`,
`task_id`, `ticket_id` (la ficha del enlace más antiguo, como la API) y, en plural (`recurso.project_ids`, …), todas las
fichas de esa clase como lista, para `in`/`not_in`/`contains` con un documento enlazado a varios proyectos. Tests:
`tests/test_abac_por_recurso.py` §4.

**API**: misma forma. Novedades compatibles: `POST /documents/upload` acepta `milestone_id` (enlace al hito, para la
ficha de hito); `POST /documents` ya lo aceptaba y ahora valida que el hito existe en la empresa (404
`no_encontrado`, `que=hito`); la ficha (`DocumentOut`) devuelve también `task_id` y `ticket_id`. El 404 de una ficha
que no existe dice ahora `que=proyecto/cliente/tarea/ticket/hito` (antes `project`, `client`…, que la interfaz no
traducía).

**GRC**: el alta auditada (`CREATE documents`) lleva ahora las fichas enlazadas en `despues`. Multitenant: el tipo y el
enlace son siempre de la empresa del documento (antes `por_categoria` buscaba el tipo sin filtro explícito de
empresa). Retención y bloqueo legal: el bloqueo por proyecto o cliente de un documento consulta sus enlaces también
en SQL (antes funcionaba solo gracias al híbrido). RGPD y privilegios: sin cambios. BPM: sin cambios.

## 27.7 GRC

- **Auditoría encadenada**: `CONOCIMIENTO_PREGUNTA`/`CONOCIMIENTO_VALORACION` del portal (con `client_user_id`),
  `TRANSCRIBE`, `TRANSCRIBE_REQUEST`, `TRANSCRIPT_DELETE`, `DOWNLOAD` con el estado de la marca (`marcada-pdf`).
  Nunca el texto de preguntas, fragmentos ni transcripciones.
- **RGPD**: la voz es **dato personal**. Copia de la persona: dónde hay transcripciones de lo que subió o pidió
  (`media_transcriptions`, ubicación, no texto); supresión: anonimiza quién la pidió (la transcripción es de la empresa
  y sigue a su documento, art. 17.3.b/e); borrar la voz de alguien a petición es `DELETE …/transcripcion` (salvo
  bloqueo). Usuario del portal (`cab_service/gdpr.py`): copia (`portal_knowledge_questions`) y supresión de sus
  preguntas (las bloqueadas, anonimizadas).
- **Retención y bloqueo legal**: tipo nuevo `documentos_transcripciones` (desde que se hicieron; por transcripción,
  documento, versión o quien la pidió; etiquetas es/en/zh) y `conocimiento_preguntas` bloqueable también por
  `client_user_id`. Al purgar un documento sus transcripciones se borran con él, salvo bloqueo.
- **Privilegios**: transcripción leer = lector, pedir = editor, borrar = administrador del documento; portal: solo su
  sesión y lo suyo; la descarga directa desaparece para lo marcado (mínimo privilegio).
- **Multitenant**: `documentos_transcripciones` con `organization_id` NOT NULL, RLS y único (empresa, versión); las
  fuentes nuevas unen por id **y** empresa; el portal busca con la empresa del cliente.
- **BPM**: «Transcripción de vídeo y audio» (`document_media_transcription`) y «Pregunta del cliente a la
  documentación» (`portal_knowledge_question`), es/en/zh.

## 27.8 Limitaciones conocidas

- Probado en la prueba general del 01-12-2026 con dobles (sin un servidor de STT real). La transcripción local necesita `faster-whisper`, el binario `whisper` o un servidor
  local; la imagen Docker (`deploy/Dockerfile.backend`) trae de serie `ffmpeg` (`CON_MEDIOS=1`), LibreOffice
  (`CON_OFIMATICA=1`) y `faster-whisper` (`CON_EXTRAS_DOCUMENTOS=1`); con `=0` en el build se quitan por su peso.
- La duración de los medios sin `ffprobe` queda vacía y los tiempos del STT externo son aproximados.
- El vídeo no lleva marca de agua (formato sin marca posible: lo decide `DOCUMENTOS_MARCA_SIN_CONVERSOR`).

## Sin ids a la vista (30-11-2026)

Regla permanente de la herramienta (docs/GUIA_DE_DISENO.md §10 «Nunca ids a la vista»). En este módulo:

- Salud del índice: cada fuente que falla trae `titulo`; la tabla ya no enseña el identificador de la fuente.
- Enlaces de un documento: la columna enseña el nombre de la ficha enlazada; sin nombre, «Elemento no disponible».
- La carpeta sembrada de un proyecto o cliente sin nombre toma el código, nunca el id.

## Etiquetas de los documentos: etiquetas comunes (01-12-2026, D-26)

Las etiquetas de un documento ya no son filas de `document_tags`: son **etiquetas comunes libres**
(`app/models/etiquetas.py`: `etiquetas` con `ambito = libre`, `contexto = documentos`; una por empresa y nombre) y
cada documento etiquetado es un enlace (`etiquetas_enlaces.documento_id`, clave ajena en cascada). Servicio único
`app/services/etiquetas.py` (`poner_libre`, `quitar_libre`, `con_alguna_libre` para el filtro `?tags=`), el mismo de
las etiquetas de la wiki y del cuaderno. En pantalla, la pieza `Etiqueta` del kit.

- Rutas y respuestas sin cambios: `POST /documents/{id}/tags` (409 si ya la lleva), `DELETE /documents/{id}/tags/{tag}`
  (404 si no la lleva), `tags` en la lista y en la ficha, filtro `?tags=a,b` (cualquiera de ellas).
- Al quitar la última aplicación de una etiqueta libre, la etiqueta se borra; la purga de la papelera
  (`documentos/papelera.purgar`) borra también las libres que ya no lleve nadie.
- Migración `244_etiquetas_comunes`: cada fila de `document_tags` pasa a un enlace con el **mismo id**; comprobación
  fila a fila y deshacer real (docs/DESPLIEGUE.md B.2).

## 28. Documentos propiedad de un módulo: los adjuntos de los módulos en el gestor (01-12-2026, D-27)

Antes había siete tablas de adjuntos (y dos de documentos) con sus metadatos de fichero, cada una con su
antivirus, su retención y su supresión ([propuestas/DUPLICADOS.md](propuestas/DUPLICADOS.md) D-27). Desde la
migración `257_adjuntos_en_el_gestor` todos son documentos del gestor (`documents` + `document_versions` +
`documentos_enlaces`), con el **mismo id** que tenían.

### 28.1 Lo que añade el gestor

| Columna | Para qué |
|---|---|
| `documents.modulo` | Módulo dueño (`gastos`, `cuaderno`, `chat`, `chat_portal`, `chat_en_vivo`, `portal_cliente`, `proveedores`; `demanda` desde la 268). Vacío: documento del gestor. |
| `documents.caduca_en` | Fin de vigencia (certificados y pólizas de proveedor; su retención cuenta desde aquí). |
| `document_versions.almacen` | Dónde están los bytes de la versión: `documentos` (`s3_service.file_storage`, el de siempre) o `chat` (`collaboration._storage`). La migración no copió ni un byte. |
| `documentos_tipos.modulo` | Tipo documental **de sistema** de un módulo (clave `sistema_…`, reservada: el gestor no deja crear tipos con ese prefijo, no los lista ni los edita). |
| `documentos_enlaces.rol` | Papel del documento en la ficha (en ALM, la clase del adjunto). |

`documents.title` pasa a 500 caracteres; `documents.created_by` y `document_versions.created_by` admiten vacío (lo
subió un cliente del portal, o la persona se borró: la clave ya era `SET NULL`); `document_versions.file_key` pasa a
800, `file_name` a 500, `file_mime_type` a 160 y `change_note` a texto (los anchos de los adjuntos del chat).

### 28.2 Un documento de módulo no existe para el gestor

- `permisos.legibles` exige `modulo` vacío y `permisos.nivel_en_documento` da `NINGUNO` (motivo `de_modulo`): no
  sale en las listas, las carpetas, la búsqueda ni el índice de conocimiento del gestor.
- `enlaces.de_la_ficha` solo devuelve documentos del gestor (los del portal del cliente están enlazados al proyecto
  y no aparecen en «Documentos del proyecto» ni en las plantillas de proyecto).
- Fuera también de la papelera y su purga, de la disposición al fin de la retención, de la revisión periódica, de
  los controles de cumplimiento del gestor (que cuentan aparte `module_documents` por módulo), de la analítica, de
  la firma electrónica, de las imágenes de formularios y de `GET /documents/{id}` (404). La copia RGPD del gestor
  los lleva aparte, con su módulo (`module_documents_created`).
- El fichero local de un documento de módulo (`/documents/file/{clave}`) solo sale con el token que firmó su
  módulo tras comprobar SU permiso, y la descarga queda en la auditoría común.

### 28.3 Cada módulo, con sus nombres de siempre

El servicio común es `app/services/documentos/adjuntos.py` (`crear`, `consulta`, `uno`, `enlazado`, `cabeza`,
`anadir_version`, `poner_enlace`, `poner_meta`, `borrar`, `leer`, `entregar`, `purgar_huerfanos`). Cada módulo
trabaja con una **vista** (`Vista` + `Campo`) que expone los nombres de siempre sobre el documento: columna
(`doc`), versión vigente (`version`), ficha enlazada (`enlace`) o metadato (`meta`). Las respuestas de la API no
cambian de forma y las pantallas son las de siempre (las piezas del kit de cada módulo).

| Módulo (`modulo`) | Antes | Vista | Enlaces | Metadatos del tipo de sistema |
|---|---|---|---|---|
| `gastos` | `expense_attachments` | `gastos_avanzados.Justificante` | `expense` | `tipo_de_documento` (política de gastos) |
| `cuaderno` | `notebook_attachments` | `cuaderno.adjuntos.AdjuntoDelCuaderno` | `notebook_page`, `user` (rol `dueno`) | `clase` (fichero, imagen, dibujo, audio), `meta` (trazos o transcripción) |
| `chat` | `collaboration_attachments` + `_versions` | `collaboration.adjuntos.AdjuntoDelChat` | `collab_conversation`, `collab_message` | `av`, `av_en`, `dlp`, `dlp_hallazgos`, `cuarentena`, `vista_previa`, `vista_previa_estado`, `texto`, `proveedor`, `subido_por_cliente` |
| `chat_portal` | `portal_conversation_attachments` | `portal_conversation_service.vista_de_adjuntos.AdjuntoDelPortal` | `portal_conversation`, `portal_message` | `av`, `dlp`, `cuarentena`, `proveedor`, `subido_por_cliente` (retirada: `eliminado_en`) |
| `chat_en_vivo` | `sd_channel_attachments` | `service_desk.chat_en_vivo.AdjuntoDelChatEnVivo` | `livechat_conversation`, `livechat_message` | ídem |
| `portal_cliente` | `client_documents` | `client_portal_service.documentos.DocumentoDelPortal` | `project` | `categoria`, `url`, `nombre_de_fichero`, `tamano_kb`, `visible_para_el_cliente`, `requiere_firma`, `firmado`, `firmado_en`, `firmante`, `cargo_del_firmante`, `ip_de_firma`, `pdf_firmado`, `huella_del_pdf_firmado` |
| `demanda` (PENDIENTE 27, migración 268) | `demand_documents` | `demanda.documentos.DocumentoDeDemanda` | `demand_request` | `etiqueta`, `fase`, `anexo`, `datos_personales`, `interno`, `subido_por_cliente`, `subido_por` (retención propia: tipo `demand_documents`) |
| `proveedores` | `supplier_documents` | `proveedores.grc.DocumentoDeProveedor` | `subcontractor` | `tipo`, `referencia`, `emisor`, `emitido_en`, `cobertura`, `url`, `notas`, `verificado_por`, `verificado_en`, `caducidad_avisada_en`, `activo` (la caducidad en `caduca_en`) |

ALM (`alm_adjuntos`, que ya apuntaba a un documento del gestor): cada adjunto es un enlace del documento con su
activo, su acta o su factura (`alm_asset`, `alm_acta`, `alm_factura`) y la clase (`photo`, `disposal_certificate`,
`invoice`, `other`) en `rol`; el id del adjunto es el de su primer enlace (activo, acta, factura). Sus documentos
siguen siendo del gestor (sin módulo), como antes.

Los documentos del portal del cliente y los de proveedor no tienen fichero propio (su `url` es un enlace): no tienen
versión. Los nombres y metadatos de cada tipo de sistema están en es/en/zh (`MODULOS[...].nombres` y `campos`); el
servicio crea el tipo en cada empresa al primer uso y lo pone al día; la migración lo crea para las empresas que ya
tenían adjuntos.

### 28.4 Permisos y privacidad

Cada módulo decide con sus reglas de siempre: el gasto propio o el gestor de gastos; la página del cuaderno
(privada); los participantes de la conversación (chat interno, chat del portal, chat en vivo; el cliente solo lo
que es visible para él); el cliente de SUS proyectos en el portal; `proveedores.gestionar`. El gestor no concede
nada sobre ellos.

### 28.5 Marca de agua y clasificación

Un documento de módulo tiene la clasificación efectiva del gestor (la suya, la mínima de su tipo de sistema o la de
la empresa). Al entregarlo por la API, cada módulo pasa por `adjuntos.entregar` (= `marca_de_agua.preparar_entrega`):
si la clasificación llega al umbral de la empresa, sale marcado (PDF e imágenes; ofimática convertida a PDF) o, sin
conversor y con la empresa en «bloquear», no sale. Lo hacen la descarga del justificante de gasto
(`GET /expenses/attachments/{id}/file`; la URL firmada del almacén solo se da si no hace falta marca), del adjunto
del cuaderno, del chat interno (por token: la marca lleva la clasificación y la hora), del chat del portal y del chat
en vivo. La miniatura de un adjunto del chat no lleva marca: si la clasificación la pide, no se ofrece.

### 28.6 GRC

- **Borrado y ficheros** (`app/db/adjuntos_de_modulo.py`): al borrar por el ORM una ficha dueña (gasto, página o
  dueña del cuaderno, conversación o mensaje de un chat, proyecto, proveedor) se borran sus documentos de módulo en
  el mismo vaciado (lo que hacían las claves ajenas en cascada), con el bloqueo legal por delante; los ficheros
  (versiones y miniatura) salen de su almacén al confirmar, y nada si se deshace. Lo que se borra fuera del ORM lo
  recoge la tarea diaria `documentos-purgar-adjuntos-huerfanos` (`adjuntos.purgar_huerfanos`), salvo bloqueo.
- **Retención y bloqueo legal** (`app/db/bloqueo_legal.py`): los tipos de siempre conservan su clave y sus campos de
  bloqueo, ahora sobre los documentos de su módulo (`Tipo.modulo` y `Tipo.traduccion`: columna, enlace o
  metadato): `expense_attachments`, `notebook_attachments`, `portal_conversation_attachments`,
  `sd_channel_attachments`, `supplier_documents` (desde `caduca_en`). Nuevos: `collaboration_attachments` (adjuntos
  del chat interno; antes solo seguían a sus mensajes) y `client_documents` (documentos del portal con su evidencia
  de firma). Las políticas y bloqueos guardados siguen valiendo. `documents` queda para los del gestor.
- **RGPD**: cada módulo copia y suprime lo suyo como antes (cuaderno, chat del portal, chat interno con clientes,
  chat en vivo); la supresión del chat interno borra ahora también los adjuntos que un cliente subió sin mensaje
  (antes se quedaban). La baja de una persona pasa sus adjuntos del cuaderno a quien recibe el cuaderno (enlace
  `user`, rol `dueno`).
- **Auditoría**: las acciones siguen escribiendo en la auditoría común con sus recursos de siempre; la descarga de
  un justificante por la API queda como `DOWNLOAD` de `expense_attachments`.

### 28.7 Migración 257

Mismos ids (documento = fila de origen; versiones del chat con sus ids; versión 1 y enlaces con uuid5 de la fila),
**sin copiar bytes**, comprobación fila a fila (documento, metadatos, versiones y enlaces), `MigracionNoCuadra` sin
borrar nada si algo no cuadra, borrado de las nueve tablas y deshacer real (docs/DESPLIEGUE.md B.2). Si la cabeza
de un adjunto del chat no era su última versión (o no tenía versiones), se guarda como versión sintética
(uuid5 `cabeza:<id>`) para no perder su fichero; al deshacer no vuelve como fila. Tests:
`tests/test_d27_adjuntos_en_el_gestor.py` (ejecutados en la prueba general del 01-12-2026).

---

# IA local para lo confidencial, visión, búsqueda de imágenes, tablas de PDF y datos personales (PENDIENTE 50)

**Estado:** hecho el 09-12-2026 (migración `282_analisis_del_indice`). Probado con dobles de la IA y de los modelos de
imagen (ningún proveedor real en la prueba): `tests/test_ia_local_vision_imagenes_p50.py` (21 tests, en verde junto a
F1, F2, F4, F5, pgvector y los vigilantes de IA agnóstica, complejidad, ajustes, BPM, locks y multitenant: 196 pasan,
1 saltado). ffmpeg, pdfplumber y reportlab reales en la prueba. La prueba con un proveedor de visión real (uno en la
nube y uno local) va con el PENDIENTE 47 / 62, como la del punto 8.

| Pieza | Dónde |
|---|---|
| Regla única D6 para cualquier llamada de IA sobre datos clasificados | `app/services/conocimiento/proveedores.py` (`para_clasificacion`, `proveedor_local(capacidad)`, `modelo_local`) |
| Opción local de partida (cambiable) | `app/core/ai_models.json` › `_locales_por_defecto` (`chat`, `vision`, `imagen`, `imagen_texto`); `catalogo.modelo_local_por_defecto` |
| Visión de imágenes y fotogramas | `app/services/conocimiento/vision.py` |
| Vectores de imagen (único servicio de vectores) | `app/services/conocimiento/vectores.py` (`codificar_imagenes`, `codificar_texto_para_imagenes`, firma `imagen:local:<modelo>`) |
| Búsqueda de imágenes | `app/services/conocimiento/buscar.py` (`vectores_de_consulta`, `_umbrales`, cita `origen`) |
| Tablas de PDF | `app/services/conocimiento/extraer.py` (`_tablas_pdf`, `pdfplumber` opcional en `requirements-documentos.txt`) |
| Datos personales antes de indexar | `app/services/conocimiento/datos_personales.py` (detector único `ai_governance.detect_pii` / `redact_pii`) |
| Orquestación | `app/services/conocimiento/indice.py` (`indexar`), `fuentes/documento.py` (`_con_fotogramas`, `tablas`) |
| Resumen con IA de lo confidencial | `documentos/servicio.ia_para_documento`, `POST /documents/{id}/ai-summary` |
| Pantalla | `ConfigDocumentos.tsx` (ajustes), `PestanasDeFicha.tsx` (`AnalisisDelIndiceDeDocumento`), `FichaDeDocumento.tsx` (IA local), `PreguntarALosDocumentos.tsx` (cita «Imagen») |

## 29.1 IA local para lo confidencial (D6)

`proveedores.para_clasificacion(db, org, clasificacion, capacidad)` es la regla única: hasta el tope
(`CONOCIMIENTO_MAX_CLASIF_EXTERNA`), la IA de la empresa (o la de la función) con su respaldo; por encima, **solo** un
proveedor local con la capacidad pedida (`chat`, `vision`) y sin respaldo; sin él, no se manda a nadie. El modelo local:
para chat, el del proveedor y, si no dice ninguno, `_locales_por_defecto.chat` del catálogo; para visión, primero
`_locales_por_defecto.vision` (el modelo por defecto de un proveedor suele ser de chat) y luego el del proveedor. La
opción de partida solo se usa si ese tipo de proveedor la tiene en su lista del catálogo (un servidor compatible sin
lista no recibe un nombre que quizá no tenga). Es un dato cambiable del catálogo (o de `AI_MODELS_CATALOG_PATH`), no una
elección del código (IA agnóstica, DECISIONES §5).

- **Resumen con IA** (`POST /documents/{id}/ai-summary`): por encima del tope ya no responde siempre 409: va a la IA
  local (`provider_id`, `model`, `respaldo=False`); sin local, 409 `documento_clasificacion_impide_ia` como antes. Si la
  local no responde, 503 `ia_resumen_no_disponible` (no se guarda el aviso como resumen ni se prueba otra).
- **Preguntas con cita** (§18): el modo `local` pasa además el modelo local de partida.
- `GET /documents/{id}/acceso` añade `ia_local_disponible`; la ficha habilita el resumen y lo explica («Con la IA local
  de la empresa»).

## 29.2 Tablas de PDF

Con `CONOCIMIENTO_TABLAS_PDF` (sí por defecto) y `pdfplumber` instalado (extra opcional de
`requirements-documentos.txt`, con lock y hashes; la imagen Docker lo trae con `CON_EXTRAS_DOCUMENTOS=1`), cada fila de
una tabla de cada página es un bloque **detrás del texto de su página** con su número de párrafo y, si la cabecera
tiene nombres únicos, «Columna: valor | …» (la fila se entiende sola en un fragmento y en la cita). Sin `pdfplumber`,
aviso `tablas_pdf_sin_pdfplumber` y el texto de siempre. `pdfplumber==0.11.9`: la 0.11.10 exige `pypdfium2>=5.9` y la
base fija 4.30.0 (medido al bloquear). docling (§27.5.1) sigue siendo opcional y aparte.

## 29.3 Visión de imágenes y fotogramas; búsqueda de imágenes

- **Qué se analiza**: la imagen subida (además de su OCR de siempre) y, en un vídeo ya transcrito, un fotograma cada
  `CONOCIMIENTO_FOTOGRAMAS_CADA_SEGUNDOS` (ffmpeg, el del centro de cada tramo); hasta `CONOCIMIENTO_IMAGENES_MAX` por
  documento (aviso `imagenes_truncadas`). Solo si la visión o los vectores de imagen están activos.
- **Descripción** (`CONOCIMIENTO_VISION`): `call_ai` con el adjunto de la imagen (reducida a
  `CONOCIMIENTO_VISION_LADO_MAX` px, JPEG), módulo `conocimiento`, `respaldo=False`, `temperature=0`,
  `CONOCIMIENTO_VISION_TOKENS_MAX`: tope de gasto diario de la empresa y registro de uso y coste en `AIUsageLog` (el
  punto único de llamadas). Proveedor: `CONOCIMIENTO_VISION_PROVEEDOR_ID` (en pantalla se elige por su nombre), si no
  el de la empresa si tiene la capacidad `vision` en el catálogo, si no uno local. Por encima del tope, o con datos
  personales sin enmascarar (§29.4), solo local (`sin_vision_local` si no hay). La instrucción pide no identificar
  personas por su cara ni suponer nombres. Tope gastado: se para (`vision_tope_de_gasto`).
- **Vector de imagen** (`CONOCIMIENTO_IMAGEN_VECTORES`): siempre **local** (la imagen nunca sale): un modelo de
  imágenes y frases (familia CLIP, `sentence-transformers` de `requirements-ml.txt`) codifica la imagen y un modelo de
  texto alineado (multilingüe) codifica la consulta. Nombres: `CONOCIMIENTO_IMAGEN_MODELO` /
  `CONOCIMIENTO_IMAGEN_MODELO_TEXTO` o, vacíos, `_locales_por_defecto.imagen` / `imagen_texto` del catálogo. Sin la
  librería o sin el modelo (sin red para bajarlo): aviso `sin_modelo_de_imagen` y la imagen se encuentra por su
  descripción y su OCR. Al cambiar de modelo, reindexar (la firma cambia).
- **Índice**: con vector de imagen, un fragmento por imagen (texto = «[imagen] descripción», o el título; `pagina` o
  `segundo_ini/fin`; `modelo_vector = imagen:local:<modelo>`), en pgvector si lo hay. Sin él, la descripción entra con
  el texto del documento (vectores de texto de siempre), en su página o, en vídeo, ordenada por segundo.
- **Búsqueda** (§17): la consulta se codifica también en el espacio de las imágenes y se compara con los fragmentos de
  esa firma **con las mismas condiciones de permisos, en la misma consulta, antes de ordenar**. Su umbral es
  `CONOCIMIENTO_UMBRAL_IMAGEN` (0,2; la escala texto → imagen es otra que texto → texto): lo que lo pasa entra en la
  fusión con el margen sobre él más el umbral común. La cita lleva `origen: "imagen"` (pastilla «Imagen» en pantalla).
- **Degradación**: sin proveedor con visión (`sin_proveedor_de_vision`), sin ffmpeg (`fotogramas_sin_ffmpeg`), vídeo sin
  pista de imagen (`fotogramas_fallidos`), imagen ilegible (`imagen_ilegible`), IA que no responde (`vision_fallida`):
  el documento se indexa igual con lo que haya y el aviso queda en `conocimiento_indexados.error`, traducido en la
  ficha (nunca el nombre técnico).

## 29.4 Datos personales antes de indexar

`CONOCIMIENTO_DATOS_PERSONALES` por empresa, sobre el texto extraído (y el OCR) y sobre las descripciones de la visión,
con el detector único de la plataforma (el de los guardarraíles de IA):

| Modo | Qué hace |
|---|---|
| `no` | No se mira. |
| `detectar` (defecto) | Cuenta por tipo (`analisis.datos_personales`, nunca los valores). Si hay alguno, las llamadas de IA del indexado (vectores con proveedor externo, visión) se tratan con `CONOCIMIENTO_DATOS_PERSONALES_CLASIFICACION` («confidencial»): solo a un proveedor local. El texto del índice no cambia. |
| `enmascarar` | Además, el texto indexado lleva la marca del tipo («[EMAIL]», «[ID_DOC]»…) en lugar del valor: ni la búsqueda, ni las citas, ni los vectores llevan el dato. Las llamadas de IA siguen la clasificación del documento. |

El documento original nunca cambia (se abre con sus permisos). Tipos que cuentan: `CONOCIMIENTO_DATOS_PERSONALES_TIPOS`
(por defecto sin `full_name_hint` ni `ip_address`: son heurísticos y en documentos de empresa daban falsos positivos
—títulos con tres palabras en mayúscula, versiones con puntos— que subirían casi todo a confidencial). La ficha enseña
los tipos detectados con su número y qué se hizo.

## 29.5 Modelo de datos y migración 282

`conocimiento_indexados.analisis` (JSON): `imagenes`, `descritas`, `vectores_de_imagen`, `vision_proveedor`,
`vision_local`, `tablas`, `datos_personales` ({tipo: n}) y `datos_personales_modo`. Lo devuelve
`GET /conocimiento/documentos/{id}/estado` (`detalle.analisis`). La migración también amplía `documents.estado_indice`
a `String(30)`: F5 escribe `transcripcion_pendiente` (23 caracteres), que PostgreSQL rechazaba (4 tests de F5 fallaban
en `main` por el vigilante de longitudes; medido el 09-12-2026). Ida y vuelta probada en SQLite (deshacer vuelve a 20
solo si ningún valor pasa de 20). Cuelga de la 279 (la cabeza al subirla; una sola cabeza).

## 29.6 Ajustes (Config. dinámica, grupo `conocimiento`; Configuración › Documentos)

| Ajuste | Defecto | Qué |
|---|---|---|
| `CONOCIMIENTO_VISION` | true | Describir imágenes y fotogramas con IA de visión |
| `CONOCIMIENTO_VISION_PROVEEDOR_ID` / `_MODELO` | (vacío) | Proveedor (por su nombre en pantalla) y modelo de visión |
| `CONOCIMIENTO_VISION_TOKENS_MAX` / `_LADO_MAX` | 300 / 1024 | Longitud de la descripción y tamaño de la imagen enviada |
| `CONOCIMIENTO_IMAGENES_MAX` / `CONOCIMIENTO_FOTOGRAMAS_CADA_SEGUNDOS` | 20 / 30 | Imágenes o fotogramas por documento; un fotograma cada N s |
| `CONOCIMIENTO_IMAGEN_VECTORES` | true | Buscar imágenes por lo que se ve (modelo local) |
| `CONOCIMIENTO_IMAGEN_MODELO` / `_MODELO_TEXTO` | (vacío: catálogo) | Modelos locales de imagen y de texto alineado |
| `CONOCIMIENTO_UMBRAL_IMAGEN` | 0.2 | Similitud mínima texto → imagen |
| `CONOCIMIENTO_TABLAS_PDF` | true | Filas de tablas de PDF con sus columnas |
| `CONOCIMIENTO_DATOS_PERSONALES` | detectar | `no`, `detectar` o `enmascarar` |
| `CONOCIMIENTO_DATOS_PERSONALES_CLASIFICACION` | confidencial | Clasificación de las llamadas de IA con datos personales |
| `CONOCIMIENTO_DATOS_PERSONALES_TIPOS` | email,phone_es,… | Tipos del detector que cuentan |

## 29.7 GRC

- **Auditoría**: el indexado es trabajo de sistema y no audita (como F2); cada llamada de visión deja su fila en
  `AIUsageLog` (módulo `conocimiento`: proveedor, modelo, tokens, coste, éxito o error). El resumen con IA local sigue
  como antes (`save_ai_summary`). Ningún cambio de datos de negocio nuevo.
- **RGPD**: el análisis guarda solo conteos por tipo; las descripciones son fragmentos del índice (misma retención,
  bloqueo legal y supresión que los demás, §21); la instrucción de visión no identifica personas; los datos personales
  sin enmascarar no salen a una IA externa (privacidad desde el diseño, art. 25). `app/services/rgpd_tratamiento.py`
  (consentimiento y limitación aplicados al tratamiento, PENDIENTE 7b) **no existe en `main`** a 09-12-2026 (medido):
  cuando llegue, el indexado de documentos de empresa no es un tratamiento por persona (art. 17.3.b/e), como §21.
- **Privilegios**: sin rutas nuevas; los ajustes los escribe `org.administrar`; la búsqueda de imágenes usa el mismo
  predicado de lectura que la de texto (§17).
- **BPM**: proceso nuevo «Análisis de imágenes y datos personales al indexar» (`document_image_analysis`, módulo
  `conocimiento`; docs/BPM.md).
- **Multitenant**: `analisis` va en una tabla con `organization_id` y RLS; los proveedores se eligen en la empresa (o de
  plataforma) como siempre.

## 29.8 Limitaciones conocidas

- Las imágenes incrustadas dentro de PDF, Word o PowerPoint no se analizan (solo las imágenes subidas y los fotogramas
  de vídeo).
- Los vectores de imagen son solo locales: ningún proveedor del catálogo da hoy vectores de imagen con una API común;
  con un proveedor de IA las imágenes se encuentran por su descripción (vectores de texto de la empresa).
- Sin proveedor de visión real ni modelo CLIP en el equipo de la prueba: probado con dobles; prueba real en el 47/62.

## 27.9 Vista previa en tabla de Excel y CSV (15-12-2026)

La ficha del documento enseña las primeras filas de cada hoja de un `.xlsx`/`.xlsm` (valores calculados, una
pestaña por hoja) o de un `.csv` (separador e idioma detectados). `GET /documents/{id}/vista-tabla?version_id=`
(`app/services/documentos/vista_tabla.py`) aplica los mismos permisos que la descarga y deja un `VIEW` en la
auditoría común. Límites: `DOCUMENTOS_VISTA_TABLA_FILAS` (200) y `DOCUMENTOS_VISTA_TABLA_COLUMNAS` (50); si se
recorta, la ficha lo dice. Lo que lleva marca de agua por su clasificación (§26.7) **no** se enseña en tabla
(`disponible: false`): se descarga marcado. El `.xls` antiguo no se lee: «sin vista previa» con su descarga.

## 27.10 Vista previa y descarga con S3 (15-12-2026)

Con el almacén S3 del stack Docker la vista previa de los PDF salía en blanco y «Descargar» fallaba: el enlace
(`download_url`) era el firmado de S3 con el endpoint interno `http://s3:9000`. Ahora `generate_presigned_url` de S3
da, salvo `AWS_S3_DESCARGA_DIRECTA`, el enlace corto de la API, y `GET/HEAD /documents/file/{clave}` sirve ficheros de
cualquier destino (antes solo de disco: `documentos_solo_local`, retirado). La entrega pasa por las mismas
comprobaciones de siempre: token o sesión con acceso al documento, marca de agua por clasificación (§26) y
`log_document_download` en la auditoría. Las CSP (nginx, API y Vite) permiten `frame-src 'self' blob:` para la vista
previa de lo que se pide con la sesión (lo marcado). Detalle del almacén: [ALMACENAMIENTO.md](ALMACENAMIENTO.md) §2.
