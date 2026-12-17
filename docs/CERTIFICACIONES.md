# Certificaciones y cumplimiento continuo — manual técnico

**Migraciones:** 212 (`212_certificaciones`, tablas) y 213 (`213_certificaciones_id_semilla`, columna
`cert_correspondencias.id_semilla` para las bases que ya tenían la 212). **Fecha:** 24-11-2026.
**Decisiones:** [DECISIONES.md](DECISIONES.md) §3.
**Contenido (marcos, controles, plantillas, documentos):** [CERTIFICACIONES_CONTENIDO.md](CERTIFICACIONES_CONTENIDO.md).
**Manual funcional (cómo se usa):** README §15.9.

Normas: ISO/IEC 27001:2022, TISAX (VDA ISA 6, AL2/AL3 y prototipos), NIS2, SOX, J-SOX, ISA/IEC 62443
(2-1, 3-2, 3-3, 4-1, 4-2) y SOC 2 (migrado del GRC). Funciona como Licencias, pero para cumplimiento: un punto de
control con trazabilidad completa.

---

## 1. Piezas

| Pieza | Código |
|---|---|
| Modelo | `app/models/certificaciones.py` (21 tablas `cert_*`) |
| Servicios | `app/services/certificaciones/` (`catalogo`, `expresiones`, `generacion`, `programas`, `evidencias`, `auditorias`, `externos`, `certificados`, `nis2`, `proveedores`, `panel`, `trabajos`, `rgpd`, `comun`, `contecflow_proveedor` (§14)) |
| API | `app/api/v1/endpoints/certificaciones.py`, prefijo `/api/v1/certificaciones` |
| Textos de salida | `app/services/textos_de_salida_certificaciones.py` (avisos y plantillas NIS2 en es/en/zh) |
| Errores con código | `cert_*` en `app/core/codigos_de_error.py` (fuente: `scripts/codemods/errores_con_codigo/certificaciones.json`) |
| Pantallas | `frontend/src/pages/CertificacionesPage.tsx`, `frontend/src/components/certificaciones/*`, `frontend/src/pages/AuditorPublicoPage.tsx` (`/auditor/:token`), Configuración › Seguridad y GRC › Certificaciones (`ConfigCertificaciones.tsx`) |
| i18n | bloque `cert` de `frontend/src/i18n/langs/{es,en,zh}.mjs`, `nav.certificaciones`, `nav.group_compliance`, `ajustes.s_certificaciones(_d)` |
| Trabajos de fondo | `cert-vencimientos` (diario, 07:35) y `cert-nis2-relojes` (cada 15 min) en `app/worker.py` |
| Arranque | `app/main.py` pone al día la biblioteca sembrada sin editar (`catalogo.sincronizar_sembrado`) |
| Tests | `tests/test_certificaciones.py` (módulo) y `tests/test_contenido_certificaciones.py` (forma del contenido) |

## 2. Modelo de datos (migración 212)

Todas con `organization_id` NOT NULL y sus únicos con la empresa delante (`tests/test_unicos_por_organizacion.py`).

| Tabla | Qué guarda | Únicos |
|---|---|---|
| `cert_marcos` | Marco: clave, nombre, versión (y la anterior), público o con derechos, niveles válidos, sembrado/editado/huella | `(org, clave)` |
| `cert_controles` | Biblioteca única: clave común, título y descripción propios, dominio, evidencia sugerida, medida automática | `(org, clave_comun)` |
| `cert_correspondencias` | Control ↔ id en cada marco, nivel, versión, **texto oficial con licencia** de la empresa, `id_semilla`, `afectado_por_version` | `(org, marco, id_control, control)` |
| `cert_configuracion` | Una fila por empresa (ver §8) | `(org)` |
| `cert_programas` | Alcance (entidades, sedes, países, plantas OT, sistemas, procesos, zonas con SL), objetivos `[{marco, nivel, niveles, sl_objetivo}]`, responsable, patrocinador, calendario, proyecto, plantilla y parámetros | `(org, codigo)` CERT-0001 |
| `cert_aplicabilidad` | Fila de la declaración y de la matriz: aplica + justificación, estado de implantación, eficacia, responsable, quién implantó y quién evaluó, revisión, medición automática | `(org, programa, control, sede)` (sede vacía = toda la organización) |
| `cert_control_tareas` | Tareas que implantan el control | `(org, fila, tarea)` |
| `cert_pruebas` | Pruebas SOX/J-SOX: diseño o eficacia operativa, periodo, población, muestra, método, resultado, excepciones, quién probó | — |
| `cert_evidencias` | Evidencia de un control (de un programa, de una fila o de la biblioteca): documento, tarea, `compliance_evidence_id` (GRC), URI, SHA-256, contenido del sistema, validez y caducidad | — |
| `cert_entidades` | Empresas colaboradoras (certificadoras, proveedores ENX, consultoras, auditores SOX, laboratorios 62443, autoridades). Desde la migración 255 (D-19) cada una ES un tercero de Proveedores (`subcontractor_id` obligatorio, rol `certificacion`): nombre, correo y web son los de la ficha; aquí quedan tipo, acreditaciones, notas y activo | `(tercero, tipo)` (lo valida el servicio) |
| `cert_auditores` | Personas externas: cualificación, independencia, conflictos, NDA, periodo de actuación, supresión RGPD | — |
| `aud_accesos` (antes `cert_accesos`; clase `CertAcceso`, `origen = 'certificacion'`) | Acceso temporal de solo lectura: auditor, programa, **huella** del token, desde/hasta, revocación, usos | `(org, token_hash)` |
| ~~`aud_accesos_registro`~~ (antes `cert_accesos_registro`) | Retirada en la 243 (D-15): cada consulta del auditor es una entrada de la auditoría común (`AUDITOR_READ`; recurso, detalle, IP, momento) | — |
| `aud_auditorias` (antes `cert_auditorias`; clase `CertAuditoria`, `origen = 'certificacion'`) | Interna, certificación F1/F2, seguimiento, renovación, cliente, regulatoria; plan, agenda, muestras, conclusión | `(org, codigo)` AUD-0001 (compartido con Auditorías) |
| `aud_hallazgos` (antes `cert_hallazgos`; clase `CertHallazgo`) | NC mayor/menor, observación, oportunidad; quién corrigió y quién cerró | `(org, codigo)` HAL-0001 (compartido con Auditorías) |
| `aud_acciones` (antes `cert_acciones`; clase `CertAccion`) | CAPA: causa, plan, plazo, responsable, tarea, hecha/verificada y por quién | — |
| `cert_certificados` | Número, marco, entidad, alcance, nivel, emisión, validez, estado, ENX (TISAX), próxima auditoría del ciclo, avisos | `(org, numero)` |
| `cert_incidentes` | Incidente NIS2: ticket, conocido el, significativo, transfronterizo, impacto, autoridad, envíos, avisos del reloj | `(org, codigo)` NIS2-0001 |
| `cert_comunicaciones` | Registro de lo enviado a la autoridad | — |
| `cert_proveedores` | Evaluación de proveedores críticos sobre el tercero de la ficha única (`subcontractor_id` obligatorio desde la 255; el nombre es el de la ficha) | — |
| `cert_paquetes` | Paquetes del auditor generados: quién (o qué acceso), cuándo, SHA-256 | — |

**Desde la migración 225 (30-11-2026, D2 de Auditorías):** las cinco tablas marcadas «antes `cert_*`» ya no existen con ese nombre: sus filas están en las `aud_*` de [AUDITORIAS.md](AUDITORIAS.md) §3, con los mismos ids y `origen = 'certificacion'`; las clases `Cert*` son subclases que solo ven esas filas, así que la API y la pantalla no cambian. Los códigos AUD-/HAL- se numeran sobre la tabla compartida (D-05, 30-11-2026). (D-44, [DUPLICADOS.md](propuestas/DUPLICADOS.md): antes esta tabla las describía como vigentes con el nombre viejo.)

Migración: idempotente (mira tablas e índices), SQLite y Postgres, `downgrade` real (borra las 21 tablas en orden
inverso; las tareas, proyectos y documentos generados se quedan en sus módulos; `compliance_evidence` no se toca).
La 213 añade `id_semilla` si falta y la rellena con `id_control` en las filas sembradas.

## 3. Biblioteca y carga del contenido (§3.1)

`catalogo.cargar()` lee `app/data/certificaciones/` y lo **valida** (se cachea por la fecha de los ficheros):

- marcos: clave, nombre, niveles (lista de textos), sin repetidos;
- controles: clave kebab, título, correspondencias a marcos que existen y con un `nivel` de sus `niveles`, sin
  repetidas; una `medible_por_plataforma` desconocida es un aviso (no se medirá);
- plantillas: parámetros `entero|booleano|opcion` con `por_defecto` válido, fases y tareas con clave y nombre
  únicos, RACI con `R` y `A` de un solo rol y `C`/`I` listas, `controles` y `depende_de` que existen, `aplica_si`
  válida y solo con parámetros declarados, documentos `politica|procedimiento|registro` con controles que existen.

Lo que falla queda fuera y se ve en `GET /certificaciones/catalogo/validacion` (y en el log); el resto se usa.

**Siembra por empresa** (`sembrar`, idempotente): crea lo que falta y pone al día lo sembrado que nadie editó
(`editado = False` y huella distinta). La primera vez que una empresa abre el módulo se siembra sola
(`asegurar_sembrado`); al arrancar, `sincronizar_sembrado` repite para cada empresa que ya sembró (igual que
`bpmn_process_service.sincronizar_catalogo_sembrado`). Editar un control (`PATCH /catalogo/controles/{id}`) lo
marca `editado` y la semilla ya no lo toca. Desde el 30-11-2026 la biblioteca se edita entera desde la pantalla
(marcos y controles propios, correspondencias, desactivar): ver §3.1.1.

**Versiones:** si un marco cambia de versión en `marcos.yaml`, se guarda la anterior (`version_anterior`) y sus
correspondencias nuevas, o retiradas que tenían texto oficial, se marcan `afectado_por_version`
(`GET /catalogo/controles?afectados=true`). Se quitan con «Revisada» (`POST /catalogo/correspondencias/{id}/revisada`).
Las retiradas sin texto oficial se borran.

**Texto oficial con licencia** (`POST /catalogo/texto-oficial`): filas `{marco, id_control, texto_oficial?,
id_control_nuevo?}` + datos de la licencia. Se cruza por `id_control` o por `id_semilla`; con `id_control_nuevo` se
corrige el identificador (ids de referencia de TISAX ISA 6 y 62443-4-2) **sin perder el enlace**: la semilla lo
reconoce por `id_semilla`. Solo en el espacio de la empresa; queda auditado con los datos de la licencia.

**Desde fichero** (PENDIENTE 39, 09-12-2026; `POST /catalogo/texto-oficial/fichero`, `certificaciones.administrar`):
multipart con `fichero` y `titular`. La subida se valida antes de leer nada: tope de tamaño de la empresa
(`MAX_FILE_SIZE_MB`, el de `/documents/upload`; 413 si se pasa) y perfil `TEXT_IMPORT` de `app/core/uploads.py` (solo
`.csv`, `.txt` y `.json`; MIME declarado, bytes reales y ejecutables comprobados; 415 si no). El contenido **nunca se
ejecuta**: se decodifica como UTF-8 y se lee como datos (JSON `[{marco, id_control, texto_oficial?, id_control_nuevo?}]`
o `{"filas": [...]}`; CSV con `;`, `,` o tabulador, con o sin cabecera), solo se toman esas cuatro columnas como texto
con su tope y como mucho 5000 filas (`texto_oficial.MAX_FILAS`). Errores con código: `cert_texto_oficial_codificacion`,
`cert_texto_oficial_formato`, `cert_texto_oficial_demasiadas_filas`. Lo importado sigue el mismo cruce y la auditoría
`IMPORT texto_oficial` anota en la licencia el nombre del fichero, sus bytes y su huella SHA-256. Servicio:
`app/services/certificaciones/texto_oficial.py`. La pantalla (Biblioteca › Importar texto oficial) admite el fichero
o el contenido pegado.

**GRC «Marcos y evidencias»** (`migrar_grc`, dentro de la siembra): los ids de `app/core/marcos_de_cumplimiento.py`
entran como correspondencias de los marcos `iso27001` y `soc2` (SOC 2 se crea si falta; cada criterio cuelga del
control común que cubre el mismo requisito de ISO: CC6.1→A.8.5, CC6.2→A.5.18, CC6.3→A.5.15, CC7.2→A.8.16; lo que no
casa crea un control `grc-…`). Cada `compliance_evidence` se enlaza una vez como evidencia de su control
(`origen = grc`, `compliance_evidence_id`), aplicando los alias (A.9.2 → A.5.18). La tabla del GRC y su API siguen
igual: nada se copia fuera ni se pierde.

### 3.1.1 Biblioteca editable (30-11-2026)

Antes la pestaña «Biblioteca» era de solo lectura: los marcos solo venían de `marcos.yaml` y los controles de la
semilla. No hace falta tabla nueva ni migración: `cert_marcos`, `cert_controles` y `cert_correspondencias` ya son
por empresa y llevan `sembrado`, `editado` y `activo`. Con `certificaciones.administrar` (lectura como siempre, con
`certificaciones.ver`):

| Qué | Plataforma (sembrado) | Propio (`sembrado = False`) |
|---|---|---|
| Marco: crear | — (lo trae la semilla) | `POST /catalogo/marcos` con clave (minúsculas, números, `-`, `_`; no cambia después: la usan los objetivos de los programas) |
| Marco: editar nombre, versión, niveles, descripción, texto público | Sí: queda `editado` y la siembra ya no lo pone al día | Sí |
| Marco: desactivar / reactivar (`PATCH … {activo}`) | Sí | Sí |
| Marco: borrar (`DELETE /catalogo/marcos/{id}`) | **Nunca** (409 `cert_marco_sembrado_no_se_borra`) | Solo si **nunca se usó**: ni objetivo de un programa, ni auditoría, ni certificado (409 `cert_marco_en_uso`); se borra con sus correspondencias |
| Control: crear | — | `POST /catalogo/controles` (clave común, título, descripción, dominio, evidencia sugerida y, si se quiere, correspondencias) |
| Control: editar, desactivar / reactivar | Sí (`PATCH /catalogo/controles/{id}`) | Sí |
| Correspondencias: añadir, editar (id, nivel), quitar | Sí: el control queda `editado` | Sí |

Reglas:

- **Claves reservadas.** Un marco propio no puede usar una clave de `marcos.yaml`, del GRC (`iso27001`, `soc2`) ni la
  de SOC 1 de «contecflow como proveedor» (409 `cert_marco_clave_reservada`): la siembra lo confundiría con el suyo.
  Un control propio tampoco una clave de `controles.yaml` ni `grc-…` (409 `cert_control_clave_reservada`). Repetida
  dentro de la empresa: 409 `cert_marco_repetido` / `cert_control_repetido`. Otra empresa puede usar la misma clave.
- **Misma validación que la carga** (`catalogo.validar_correspondencia`, como `cargar()`): el marco existe en la
  empresa (422 `cert_correspondencia_marco_desconocido`) y está activo (422 `cert_marco_inactivo`), hay
  identificador (422 `cert_correspondencia_sin_id`), el nivel es de los del marco si el marco tiene niveles (422
  `cert_correspondencia_nivel_no_valido`) y el control no tiene ya ese identificador en ese marco (409
  `cert_correspondencia_repetida`). El marco de una correspondencia no se cambia: se quita y se añade otra. Si se
  cambia el identificador de una sembrada, `id_semilla` guarda el de siempre.
- **Niveles en uso.** No se quita de un marco un nivel que usan sus correspondencias (422 `cert_marco_nivel_en_uso`).
- **La semilla no pisa lo editado.** Un marco `editado` no se pone al día. Un control `editado` (por sus datos o por
  sus correspondencias) tampoco, y la siembra ya **no le añade, cambia ni recrea correspondencias**: quitar una
  correspondencia sembrada es definitivo. La siembra tampoco cuelga correspondencias de un marco propio. Desactivar
  o reactivar solo no marca `editado` (la semilla no toca `activo`).
- **Desactivar no borra nada.** Lo desactivado sigue en los programas, auditorías, certificados y declaraciones que ya
  lo tenían; pero un marco desactivado no se ofrece en altas nuevas (programa, auditoría, certificado) ni como
  objetivo nuevo (`programas._objetivos`: 422 `cert_campo_no_valido`, salvo que el programa ya lo tuviera), y un
  control desactivado no entra en las declaraciones nuevas (`programas.poblar_aplicabilidad`). Quitar una
  correspondencia tampoco toca las filas ya creadas de las declaraciones.
- **«Generar desde norma»** (`formularios/desde_norma.py`, [AUDITORIAS.md](AUDITORIAS.md) §10.7) lee la misma
  biblioteca: ve los marcos y controles propios y nunca los desactivados (la lista de normas cuenta solo los
  controles activos y dice `propio`; generar desde un marco desactivado es 404).
- **Auditoría encadenada** (§10) con antes/después: `CREATE`/`UPDATE`/`DELETE` de `marco`, `control` y
  `correspondencia`; `DEACTIVATE`/`REACTIVATE` cuando solo cambia `activo`.
- **Listado de marcos:** además de `controles` (correspondencias) trae `controles_activos` (controles activos
  distintos que lo cubren) y `en_uso` (lo que decide si se puede borrar).

**Pantalla** (`frontend/src/components/certificaciones/CatalogoCert.tsx`, solo piezas del kit): sección «Marcos» con
«Nuevo marco», filtro de origen (todos / de la plataforma / propios) y «Mostrar los desactivados»; cada fila lleva
pastillas *Plataforma* o *Propio*, *Editado* y *Desactivado*, y las acciones ver controles del marco (filtra y baja a
la lista), editar, desactivar/reactivar y borrar (solo propio sin usar). Sección «Controles» con «Nuevo control»,
buscador, marco, solo afectados y las mismas pastillas y acciones; la ficha del control gestiona sus
correspondencias (añadir, editar, quitar) y avisa de que un control de la plataforma pasa a editado. Los nombres de
los marcos en el resto de pestañas salen con `useNombreDeMarco` (`comun.tsx`): traducido si es de la plataforma sin
editar, el de la empresa si es propio o editado. Tests: `tests/test_certificaciones_biblioteca_2026_11.py`.

## 4. Programa, declaración de aplicabilidad y matriz (§3.2, §3.3)

- `poblar_aplicabilidad`: una fila (sede general) por control que exige algún objetivo, filtrando por los
  `niveles` del objetivo (TISAX `AL2`/`AL3`/`prototipos`, partes de 62443…). Idempotente; no borra.
- Una sede que difiere tiene su fila (`POST /aplicabilidad/{id}/sedes`); en la matriz, las demás heredan la general.
- Estado en la matriz: `no_aplica` (excluido con justificación obligatoria), `no_cumple` (medición en rojo o
  eficacia «no eficaz»), `cumple` (implantado + eficaz + evidencia válida), `caducado` (implantado y solo evidencias
  caducadas), `en_curso`, `pendiente`.
- **Cumplimiento continuo** (`POST /programas/{id}/medir` y el trabajo diario): los controles con
  `medible_por_plataforma` se miden solos (MFA, contraseñas, cadena de auditoría, SoD, copias, retención con el
  informe de cumplimiento; recertificación, revisión de proveedores, CMDB, vulnerabilidades, CAB e incidentes con
  sus tablas; desde el 30-11-2026, procesos documentados en el BPM con responsable y versiones,
  `procesos_documentados`, docs/BPM.md §12.6; desde F6 de Auditorías, `programa_auditoria_interna`,
  `acciones_correctivas_a_tiempo` y `lpa_al_dia`, §Auditorías F6), cada medida en su punto de guardado. Aportan una evidencia del sistema por control y día
  (`informe_sistema`, contenido JSON + SHA-256, 31 días en verde). Las tareas enlazadas cerradas aportan la suya.

## 5. Evidencias (§3.4)

Cuentan para una fila: las suyas, las del programa sin fila para ese control y las de la biblioteca (GRC y
sistema). Estado: `valida`, `caducada` (por `caduca_el` o alta + `caducidad_evidencia_dias`),
`pendiente_aprobacion` (documento no aprobado con `exigir_evidencia_aprobada`, flujo de **Documentos**) y
`pendiente` (tarea sin hacer). Una evidencia manual sin documento necesita enlace, contenido o tarea; la huella
SHA-256 se valida. Los documentos de las plantillas nacen en Documentos con `requires_approval = True`.

Cada evidencia abre su ficha (17-12-2026, PENDIENTE 88). Las registradas a mano se corrigen (título, enlace, validez) con
`PATCH /evidencias/{id}`, auditado con antes y después; las que miden la plataforma, una tarea o el GRC no se editan
(409 `cert_evidencia_no_editable`), y una manual no puede quedarse sin soporte (422).

## 6. Generación desde plantilla (§4)

`POST /programas/desde-plantilla` (`generacion.generar`):

1. Parámetros: validados contra la plantilla; los que faltan toman `por_defecto`; uno desconocido es 422.
2. Objetivos: TISAX `AL2` (+`AL3`) (+`prototipos` si `proteccion_prototipos`), fuera con `ninguno`; NIS2 fuera con
   `entidad_nis2 = no`; SOX con `cotiza_en ∈ {eeuu, ambos}`, J-SOX con `{japon, ambos}`; IEC 62443 `2-1` siempre,
   `3-2`/`3-3` con OT y `4-1`/`4-2` si desarrolla producto; el SL objetivo es el valor por defecto de la zona OT.
3. Tareas que cumplen `aplica_si` (intérprete propio, sin `eval`); las sucesoras de una que no aplica **heredan sus
   dependencias** (transitivamente).
4. Proyecto: se reutiliza `plantillas_de_proyecto` (plantilla derivada con fases, tareas con rol R, duración, RACI y
   controles en la descripción, dependencias FS, riesgos mapeados a `TemplateRisk`, documentos), se instancia (el
   planificador pone las fechas) y la plantilla derivada se archiva (`is_active = False`) como traza.
5. Programa + declaración; cada tarea creada se enlaza a sus controles (`cert_control_tareas`).
6. Documentos de la plantilla en Documentos (con los marcadores `{{empresa}}`, `{{alcance}}`, `{{autoridad_nis2}}`…
   rellenos) enlazados como evidencia de sus controles.

`crear` e `instanciar` de las plantillas de proyecto confirman por su cuenta: si algo falla después, el proyecto
queda creado (se ve en la auditoría `GENERATE` que no llegó).

## 7. Auditorías, hallazgos, CAPA, auditores, certificados y NIS2

- **Plan, agenda y muestras** (§3.5; PENDIENTE 39, 09-12-2026): cada auditoría abre en la pantalla
  (`PlanDeAuditoriaCert.tsx`) su plan, su agenda (fecha, hora de inicio y de fin, tema, lugar, participantes) y las
  muestras pedidas (control, descripción, referencia y estado `pedida → entregada → revisada`). Se ven con
  `certificaciones.ver` y se editan con `certificaciones.auditar` por `PATCH /api/v1/auditorias/{id}`. El servidor
  valida cada fila (`CAMPOS_AGENDA`, `CAMPOS_MUESTRA` en `services/certificaciones/auditorias.py`: tema y descripción
  obligatorios, fecha ISO, horas `HH:MM` con fin no anterior al inicio, estado de la lista; lo demás se descarta; 422
  `cert_campo_no_valido` con el campo), no deja cambiarlas en una auditoría **cerrada** (409 `cert_auditoria_cerrada`)
  y la entrada `UPDATE auditoria` de la cadena lleva el antes y el después de la agenda y las muestras si cambian.
  RGPD: «participantes» es texto libre (puede llevar nombres): viaja con la auditoría (su misma retención y bloqueo
  legal), pero no está enlazado con la ficha de la persona, así que la copia y la supresión por persona no lo
  encuentran; la ayuda de la pantalla y este manual piden poner puestos o áreas, no nombres.
- **CAPA** (§3.5): cada acción crea una tarea en el proyecto del programa (o en `proyecto_capa_id`); estados
  `abierta → en_curso → hecha → verificada | no_eficaz`. Una NC no se cierra con acciones sin verificar.
- **Acceso del auditor** (§3.6, decisión 2): exige NDA firmado, independencia declarada y que el periodo caiga en el
  de actuación; dura como mucho `acceso_auditor_max_dias`. El token se muestra una vez y solo se guarda su SHA-256.
  `GET /certificaciones/auditor/{token}` (vista) y `.../paquete` (paquete firmado) son rutas anónimas
  (docs/seguridad/rutas_anonimas.md): sesión de sistema con motivo, **publican** la empresa del acceso, solo ven su
  programa y apuntan cada consulta en la auditoría (`AUDITOR_READ`, una entrada marcada como registro de acceso (D-15, migración 243: en la auditoría común encadenada)). Revocado, caducado
  o auditor suprimido/inactivo: 401 `cert_acceso_no_valido`.
- **Certificados** (§3.7): sin `valido_hasta`, 3 años; sin `proxima_auditoria`, seguimiento a 12 y 24 meses y
  renovación al vencer; TISAX no puede pasar de 3 años. Cambiar fechas rearma los avisos.
- **NIS2** (§3.8): relojes desde `detectado_en`: alerta `nis2_alerta_horas` (24), notificación
  `nis2_notificacion_horas` (72), informe final `nis2_informe_final_dias` (30) desde la notificación. Cada reloj
  `cumplido|tarde|pendiente|vencido|no_aplica`. `POST /incidentes/{id}/comunicaciones` registra el envío y para el
  reloj (la notificación cuenta como alerta si no la hubo; el informe final exige notificación). Plantillas por
  idioma: `GET /incidentes/{id}/plantilla/{tipo}`. Avisos 6 h antes y al vencer, una vez cada uno.
- **Panel y paquete** (§3.9): el paquete (declaración, matriz, pruebas, evidencias con huella, auditorías,
  hallazgos, acciones, certificados) se firma con Ed25519 (`informe_de_cumplimiento.firmar`, la clave publicada de la
  cadena de auditoría) y deja traza en `cert_paquetes`.

- **Fichas en pantalla (17-12-2026, PENDIENTE 88)**: programa, auditoría, hallazgo, acción, incidente, certificado y
  proveedor se abren y se editan en su ficha; quien solo tiene `certificaciones.ver` las lee. Los KPI y las tablas del
  panel y las celdas de la matriz llevan a su control o a su lista. Un control se puede vincular a una tarea existente.

## 8. Configuración

Configuración › Seguridad y GRC › **Certificaciones** (`/settings/certificaciones`, `certificaciones.administrar`;
`GET/PUT /certificaciones/config`). Tabla propia por empresa (`cert_configuracion`), no son ajustes de entorno ni
de `RUNTIME_FLAG_GROUPS`:

| Campo | Defecto | Uso |
|---|---|---|
| `aviso_certificado_dias` | 90 | Aviso antes de que venza un certificado |
| `aviso_auditoria_dias` | 30 | Aviso antes de la auditoría del ciclo |
| `caducidad_evidencia_dias` | 365 | Caducidad por defecto de una evidencia |
| `aviso_evidencia_dias` | 30 | Aviso antes de que caduque una evidencia |
| `exigir_evidencia_aprobada` | sí | La evidencia documental solo cuenta con el documento aprobado |
| `acceso_auditor_max_dias` | 30 | Duración máxima del acceso temporal |
| `autoridad_nis2` | — | CSIRT o autoridad competente por defecto |
| `nis2_alerta_horas` / `nis2_notificacion_horas` / `nis2_informe_final_dias` | 24 / 72 / 30 | Relojes NIS2 |
| `proyecto_capa_id` | — | Proyecto de las tareas CAPA de programas sin proyecto |

## 9. Capacidades y segregación de funciones (§3.10)

| Capacidad | Roles | Qué abre |
|---|---|---|
| `certificaciones.ver` | dirección, PM, jefe de equipo, RRHH | Pantalla y lectura (sonda estricta `GET /certificaciones/panel`) |
| `certificaciones.gestionar` | dirección, PM | Programas, declaración, evidencias, CAPA (hacer), certificados, proveedores, NIS2, medir |
| `certificaciones.auditar` | dirección, PM, jefe de equipo | Pruebas, eficacia, auditorías, hallazgos (cerrar), verificar CAPA, accesos de auditores, paquete |
| `certificaciones.administrar` | dirección | Configuración, biblioteca, texto oficial, borrados y RGPD de auditores (sonda estricta `GET /certificaciones/config`) |

SoD en el servicio (403 con código, infracción registrada en GRC si hay regla del módulo y `SOD_BLOCKED` en
auditoría): quien implanta no da el control por eficaz (`cert_sod_implantador_no_evalua`), quien prueba no es quien
implantó (`cert_sod_implantador_no_prueba`), quien corrigió un hallazgo o hizo alguna de sus acciones no lo cierra
(`cert_sod_corrector_no_cierra`) y quien hizo una acción no verifica su eficacia (`cert_sod_ejecutor_no_verifica`).

## 10. GRC del módulo

- **Auditoría:** cada cambio va al registro encadenado (`resource = certificaciones`, `resource_name =
  <entidad>:<id>`, `metadata.entidad`): CREATE/UPDATE/DELETE, DEACTIVATE/REACTIVATE (biblioteca, §3.1.1), SEED, IMPORT, GENERATE, MEASURE, EVALUATE, TEST,
  CORRECT, CLOSE, DONE, VERIFY, GRANT, REVOKE, NOTIFY, EXPORT, AUDITOR_READ, GDPR_EXPORT/GDPR_ERASE, SOD_BLOCKED.
  El correo y los conflictos de interés de un auditor no se escriben en claro en la auditoría.
- **Retención y bloqueo legal** (`app/db/bloqueo_legal.py`): `cert_evidencias`, `aud_auditorias` con `origen =
  'certificacion'` (antes `cert_auditorias`; cerradas, con hallazgos y CAPA en cascada), `cert_programas`
  (cerrados), `cert_incidentes` (cerrados o descartados, con comunicaciones), `cert_auditores` (inactivos) y
  (`cert_accesos_registro` dejó de ser tipo en la 243: las consultas son evidencia en la auditoría común). Textos `retencion_tipo_cert_*`.
- **RGPD** (`certificaciones/rgpd.py`): auditores externos (copia y supresión por ficha o por correo desde las
  solicitudes RGPD de `cab_service/gdpr.py`: seudonimiza, revoca accesos y borra la IP de sus consultas —desde la migración 260 vive aparte, en `ip_de_accesos_externos`, con plazo y bloqueo legal; ver [seguridad/ip_de_accesos_externos.md](seguridad/ip_de_accesos_externos.md)—; bajo bloqueo
  legal, 409 `cert_auditor_bajo_bloqueo_legal`); las personas internas reciben sus papeles en la copia RGPD
  (`certification_*`).
- **Privilegio mínimo:** capacidades propias; el auditor externo solo ve su programa y solo lee.

## 11. BPM

Procesos sembrados (lineales, categoría `admin`, textos en `frontend/src/pages/bpm/catalogo/textosLineales/`):
`cert_program` (programa de certificación), `cert_audit_capa` (auditoría → hallazgo → CAPA) y `nis2_incident`
(incidente notificable con sus relojes). Ver docs/BPM.md.

## 12. API

| Método y ruta | Capacidad |
|---|---|
| `GET /panel` | ver |
| `GET, PUT /config` | administrar |
| `GET /catalogo/marcos`, `GET /catalogo/controles`, `GET /plantillas` | ver |
| `PATCH /catalogo/controles/{id}`, `POST /catalogo/correspondencias/{id}/revisada`, `POST /catalogo/sembrar`, `GET /catalogo/validacion`, `POST /catalogo/texto-oficial`, `POST /catalogo/texto-oficial/fichero` (09-12-2026) | administrar |
| `POST /catalogo/marcos`, `PATCH` y `DELETE /catalogo/marcos/{id}`, `POST /catalogo/controles`, `POST /catalogo/controles/{id}/correspondencias`, `PATCH` y `DELETE /catalogo/correspondencias/{id}` (30-11-2026, §3.1.1) | administrar |
| `GET /programas`, `GET /programas/{id}`, `GET /programas/{id}/aplicabilidad`, `GET /programas/{id}/matriz` | ver |
| `GET /programas/contecflow` · `POST /programas/contecflow` (§14) | ver · gestionar |
| `POST /contecflow/avisos-seguridad` (§14) | solo superadmin |
| `POST /programas`, `POST /programas/desde-plantilla`, `PATCH /programas/{id}`, `POST /programas/{id}/medir` | gestionar |
| `DELETE /programas/{id}` | administrar |
| `PATCH /aplicabilidad/{id}`, `POST /aplicabilidad/{id}/sedes`, `POST /aplicabilidad/{id}/tareas` | gestionar |
| `GET /aplicabilidad/{id}/tareas`, `GET /aplicabilidad/{id}/pruebas`, `GET /aplicabilidad/{id}/evidencias` | ver |
| `POST /aplicabilidad/{id}/eficacia`, `POST /aplicabilidad/{id}/pruebas` | auditar |
| `GET /evidencias` · `POST /evidencias`, `PATCH /evidencias/{id}` · `DELETE /evidencias/{id}` | ver · gestionar · administrar |
| `GET /auditorias`, `GET /auditorias/{id}`, `GET /hallazgos`, `GET /acciones` | ver |
| `POST /auditorias`, `PATCH /auditorias/{id}`, `POST /auditorias/{id}/hallazgos`, `PATCH /hallazgos/{id}`, `POST /hallazgos/{id}/cerrar`, `POST /acciones/{id}/verificar` | auditar |
| `POST /hallazgos/{id}/corregido`, `POST /hallazgos/{id}/acciones`, `PATCH /acciones/{id}`, `POST /acciones/{id}/hecha` | gestionar |
| `GET /entidades`, `GET /auditores` · `POST/PATCH /entidades`, `POST/PATCH /auditores` | ver · gestionar |
| `GET /auditores/{id}/rgpd`, `POST /auditores/{id}/suprimir` | administrar |
| `GET /accesos`, `POST /accesos`, `POST /accesos/{id}/revocar`, `GET /accesos/{id}/registro` | auditar |
| `GET /certificados`, `GET /incidentes`, `GET /incidentes/{id}`, `GET /incidentes/{id}/plantilla/{tipo}`, `GET /proveedores` | ver |
| `POST/PATCH /certificados`, `POST/PATCH /incidentes`, `POST /incidentes/{id}/comunicaciones`, `POST/PATCH /proveedores` | gestionar |
| `POST /programas/{id}/paquete`, `GET /programas/{id}/paquetes` | auditar |
| `GET /auditor/{token}`, `GET /auditor/{token}/paquete` | anónima con token |

## 13. Lo que queda fuera (y por qué)

- **Notificación a la autoridad por canal electrónico**: se registra lo enviado y se ofrece el texto; cada país
  tiene su portal (CSIRT nacional) y no hay API común. Se envía fuera y se apunta la referencia.
- **Elevación temporal de privilegios, clasificación de la información, cifrado en reposo con KMS, cierre de
  periodos común y zonas y conductos en la CMDB**: carencias grandes del producto, medidas el 29-11-2026 y creadas
  como tareas del programa «contecflow como proveedor» (§14). El registro de lo que hace el superadmin, la
  exportación a SIEM, el aviso a clientes, el SBOM y las versiones firmadas ya están hechos.
- La importación del texto oficial desde fichero y la edición de la agenda y las muestras de una auditoría en la
  pantalla ya están hechas (PENDIENTE 39, 09-12-2026: §3.1 «Desde fichero» y §3.5 «Plan, agenda y muestras»).

## 14. Programa «contecflow como proveedor» (propuesta §5, fase 4; 29-11-2026)

Usamos el módulo con nosotros mismos. Servicio `app/services/certificaciones/contecflow_proveedor.py`, datos en
`app/data/certificaciones/contecflow_proveedor.yaml` (no los valida `catalogo.cargar`: los lee solo este servicio).
Proceso de versión y medición completa: [seguridad/ciclo_de_desarrollo_seguro.md](seguridad/ciclo_de_desarrollo_seguro.md).

`crear` (botón «contecflow como proveedor» en Programas, `POST /programas/contecflow`, capacidad `gestionar`) es
idempotente:

1. **SOC 1** (`soc1`): no es un catálogo sino un informe de auditor (SSAE 18 / ISAE 3402) sobre objetivos de control
   que define la organización de servicios. Se crea como marco de la empresa (`sembrado = False`, no lo toca la
   semilla) con 8 objetivos propios (CO-1 accesos … CO-8 controles complementarios del usuario) que cuelgan de
   controles comunes (correspondencias `sembrado = False`). Niveles `tipo_i`, `tipo_ii`.
2. **Programa** (`plantilla_clave = contecflow_proveedor`): ISO 27001 entera, TISAX AL2/AL3 (sin los controles
   físicos de prototipos: no recibimos prototipos; la información de prototipos de clientes va por clasificación y
   cifrado), NIS2 (gobernanza, medidas, notificación y registro), IEC 62443-4-1 y SOC 1 tipo II.
3. **Declaración inicial**: justificación por dominio más la cobertura medida; exclusiones motivadas
   (`no_aplica`: cableado y suministros del CPD, heredados del proveedor de nube). Solo rellena lo vacío.
4. **Cobertura** (`cobertura`): por cada control que el producto ya cubre (`cubierto`, `parcial` o `implementado` en
   esta fase), una evidencia `origen = sistema`, `tipo = enlace`, título «Cobertura del producto: …», con la ruta
   del código o documento y el SHA-256 de cada fichero en ese momento y la versión (`git describe`). La fila pasa a
   «en curso» (no «implantado»: implantar y evaluar lo hacen personas distintas).
5. **Carencias** (`carencias`): cubierta | implementada | pendiente. Cada pendiente es una tarea «Carencia
   contecflow: …» en el proyecto del programa (se crea si no tiene), enlazada a sus controles.

`GET /programas/contecflow` (`ver`) dice si existe y devuelve la tabla de carencias.
`POST /contecflow/avisos-seguridad` (solo superadmin, aunque la ruta pida `administrar`): aviso de seguridad
(título, gravedad, descripción, versión corregida, referencia) a los administradores de todas las empresas activas;
auditado (`NOTIFY`, entidad `aviso_seguridad`). Registro público: `docs/seguridad/avisos_de_seguridad.md`.

GRC: auditoría `GENERATE` del programa con el resumen; las evidencias y tareas siguen la retención del módulo y de
Tareas; sin datos personales nuevos.

## Auditorías F2 (30-11-2026): lo que cambia para Certificaciones

- Sus auditorías, hallazgos y acciones salen en la **bandeja única** de `/auditorias` (y en la lista, la pestaña de
  hallazgos y el panel), con su origen; se siguen gestionando en Certificaciones (los enlaces llevan a su pestaña).
  Desde la bandeja del módulo, corregir, cerrar, crear acciones, marcarlas hechas y verificarlas pasa por esta misma
  fachada (`certificaciones/auditorias.py`, mismas reglas) y exige además `certificaciones.auditar`.
- Los códigos `AUD-`/`HAL-` salen de la numeración común (mayor usado en toda la tabla y saltando ocupados).
- `/api/v1/certificaciones` entra en el registro ABAC (`app/core/abac_registry.py`), donde faltaba.
- Ver [docs/AUDITORIAS.md](AUDITORIAS.md) §11.

## Auditor externo que ejecuta (Auditorías F5, 30-11-2026)

El acceso del auditor de Certificaciones **no cambia**: `/auditor/<token>` sigue siendo de solo lectura de UN
programa (filas `origen = 'certificacion'` de `aud_accesos`). Para que un auditor de `cert_auditores` **ejecute** una
auditoría del módulo, se le concede un enlace desde Auditorías › Externos y portales (`/auditoria-externa/<token>`,
filas `origen = 'auditorias'` de la misma tabla): las mismas condiciones (activo, NDA firmado, independencia
declarada y periodo de actuación) más alcance de una auditoría o un plan, código por correo opcional con intentos
limitados, sin conflictos de interés si el tipo exige independencia y el registro de cada acceso en la auditoría
común encadenada (D-15). Un token del módulo no abre `/auditor/<token>` y al revés. La supresión RGPD del auditor
seudonimiza también lo que respondió como externo. Detalle: [AUDITORIAS.md](AUDITORIAS.md) §14.

## Auditorías F6 (30-11-2026): alias retirados y auditorías como evidencia de controles

- **Alias retirados (D2).** La pestaña de auditorías (`AuditoriasCert.tsx`) usa ya `/api/v1/auditorias` (con
  `ficha=certificacion` y `programa_cert_id` para listar; crear, editar y registrar hallazgos de una de Certificaciones
  van a esta misma fachada, `certificaciones/auditorias.py`, con las mismas reglas y `certificaciones.auditar`). Las 14
  rutas `/certificaciones/auditorias|hallazgos|acciones` siguen respondiendo igual pero son **obsoletas**
  (`deprecated`, fuera de OpenAPI): [integraciones/RUTAS_OBSOLETAS.md](integraciones/RUTAS_OBSOLETAS.md). Los accesos
  de solo lectura (`/accesos`, `/auditor/<token>`) no son alias y no cambian.
- **Medidas nuevas** (`catalogo.MEDIDAS`): `programa_auditoria_interna` (control común `auditoria-interna`),
  `acciones_correctivas_a_tiempo` (`no-conformidades-acciones-correctivas`) y `lpa_al_dia` (para controles propios).
  Salen de los controles `audit_*` del informe de cumplimiento (`auditorias/cumplimiento.py`) con su estado tal cual:
  sin auditorías o sin acciones es `info` (no se mide), no «cumple». Aportan su evidencia del sistema como las demás.
- Detalle: [AUDITORIAS.md](AUDITORIAS.md) §15.2 y §15.3.

## `aplica_si` en el lenguaje común de condiciones (Auditorías F7, 30-11-2026)

La expresión `aplica_si` de las plantillas (`<parametro> <op> <literal>` con `and`/`or`) era un séptimo lenguaje de
condiciones. Ahora se lee y se evalúa en `app/services/flujos_comunes/condiciones.py` (`leer_aplica_si` y el
adaptador `desde_aplica_si`, registrado como `certificaciones_aplica_si`), con comparación exacta y la misma regla de
siempre para un parámetro que falta (solo cumple `!=`). `app/services/certificaciones/expresiones.py` conserva su API
(`validar`, `evaluar`, `ExpresionNoValida`) y solo adapta: las plantillas guardadas no cambian. Paridad con la
evaluación de antes en `tests/test_formularios_f7.py`; detalle en [AUDITORIAS.md](AUDITORIAS.md) §16.3. La IA de
auditorías (§16.4 de ese manual) también sirve para auditorías de certificación: propone, no guarda.

## 15. Aviso legal sobre los textos de las normas

ISO/IEC 27001, IEC 62443, el catálogo VDA ISA y el marco COSO **tienen derechos de autor**: no se puede incluir su
texto.

- Incluimos el **identificador** de cada control con una **descripción redactada por nosotros**.
- Cada empresa puede **importar su catálogo con licencia** (texto oficial) en su espacio.
- NIS2 (directiva UE) y la ley SOX son públicas: se pueden incluir enteras.
