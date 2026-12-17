# UAT · Auditorías y cumplimiento (área AUD)

**Alcance.** Grupos «Auditorías» y «Cumplimiento» del menú lateral. Auditorías (`/auditorias`): mi bandeja, lista de auditorías de todo tipo, hallazgos y acciones, planificación (programas, planes, calendario y cumplimiento), LPA (niveles y cobertura), ámbitos con etiqueta QR, trabajo sin conexión, externos y portales, escalado y panel; ficha de la auditoría (`/auditorias/:id`: empezar, QR, firmas, enviar, revisar, cerrar, anular, informe PDF, hallazgos, auditoría in situ), ejecutor móvil (`/auditorias/:id/movil`) y acceso por QR (`/auditorias/qr/:codigo`). Formularios de auditoría (`/auditorias/formularios`): biblioteca, versiones, constructor, bancos de preguntas, importar, generar desde norma y traducir. Certificaciones (`/certificaciones`): panel, programas, aplicabilidad, matriz, evidencias, auditorías de certificación, auditores y colaboradoras, certificados, incidentes NIS2, proveedores críticos y catálogo de marcos y controles.

**Roles y accesos.** Consultar auditorías y formularios: personal interno (admin, pm, team_lead, hr, employee). Hacer la auditoría asignada (empezar, responder, firmar, enviar): quien tiene permiso de ejecutar. Gestionar (crear, planificar, revisar, cerrar, anular, escalado, panel): admin, pm y team_lead. Crear y publicar plantillas de formulario: admin y pm. Administrar (ámbitos, niveles LPA, reglas de escalado, configuración, bancos sembrados): solo admin. Certificaciones: consultar admin, pm, team_lead y hr; gestionar programas, aplicabilidad, evidencias, certificados, incidentes y proveedores: admin y pm; auditar (auditorías, hallazgos y acciones correctivas): admin, pm y team_lead; administrar (catálogo, borrado de evidencias, supresión de datos de auditores, configuración): solo admin. El externo (subcontractor) no ve estas pantallas; las autoevaluaciones y los auditores externos trabajan por enlace propio fuera del menú. Usuarios de la demo: admin (superadmin), ana.torres y carlos.ruiz (pm), luis.vega, marta.gil, sara.lope, diego.mora, elena.pardo (employee), rrhh@example.com (hr).

**Convenciones comunes.** «Auditoría» = Ajustes › Auditoría: debe existir la entrada con la acción, el recurso por su código (por ejemplo AUD-0001) y el usuario, sin identificadores técnicos. Las auditorías, hallazgos y acciones se identifican por su código correlativo. Los separadores de funciones son una regla del módulo: quien hizo una acción no la verifica, quien corrigió un hallazgo no lo cierra, quien creó no aprueba lo suyo. Ninguna pantalla muestra UUID ni ids. Quien no tiene permiso ve «Acceso denegado — No tienes permiso para acceder a esta ruta.» y el menú no ofrece la entrada.

## Resumen

| Pantalla | Casos |
|---|---|
| Auditorías: estructura y acceso (/auditorias) | UAT-AUD-001 a UAT-AUD-002 |
| Mi bandeja | UAT-AUD-003 a UAT-AUD-004 |
| Lista de auditorías | UAT-AUD-005 a UAT-AUD-007 |
| Ficha de la auditoría (/auditorias/:id) | UAT-AUD-008 a UAT-AUD-016 |
| Ejecutor móvil y trabajo sin conexión (/auditorias/:id/movil) | UAT-AUD-017 a UAT-AUD-020 |
| Hallazgos y acciones | UAT-AUD-021 a UAT-AUD-024 |
| Planificación | UAT-AUD-025 a UAT-AUD-028 |
| LPA, ámbitos y escalado | UAT-AUD-029 a UAT-AUD-033, UAT-AUD-066 |
| Externos y portales | UAT-AUD-034 a UAT-AUD-036 |
| Formularios de auditoría (/auditorias/formularios) | UAT-AUD-037 a UAT-AUD-046 |
| Certificaciones (/certificaciones) | UAT-AUD-047 a UAT-AUD-063 |
| Idioma y rendimiento del grupo | UAT-AUD-064 a UAT-AUD-065 |
| Todo se abre, se edita y se enlaza | UAT-AUD-067 a UAT-AUD-069 |

Total de casos: 69.

## Auditorías: estructura y acceso (/auditorias)

### UAT-AUD-001 · Pestañas de Auditorías según el rol
- **Ruta:** `/auditorias` · **Rol:** employee (luis.vega) y pm (ana.torres) · **Tipo:** funcional
- **Precondición:** demo con auditorías.
- **Pasos:**
  1. Abrir «Auditorías» (subtítulo «Bandeja, auditorías de todo tipo, hallazgos, acciones y panel») con luis.vega y anotar las pestañas.
  2. Repetir con ana.torres.
- **Esperado:**
  - Ambas ven «Mi bandeja», «Auditorías», «Hallazgos y acciones», «Planificación», «LPA» y «Ámbitos». Quien ejecuta ve además «Sin conexión»; quien gestiona ve «Escalado» y «Panel» y el botón «Nueva auditoría»; luis.vega no ve «Escalado», «Panel» ni «Nueva auditoría».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-002 · Acceso denegado a Auditorías para un externo
- **Ruta:** `/auditorias` · **Rol:** subcontractor (externo) · **Tipo:** seguridad
- **Precondición:** sesión de un externo.
- **Pasos:**
  1. Comprobar que el menú no ofrece «Auditorías».
  2. Escribir `/auditorias`, `/auditorias/formularios` y `/certificaciones`.
- **Esperado:**
  - «Acceso denegado» en las tres rutas.
- **Resultado:** ☐ OK ☐ KO — notas:

## Mi bandeja

### UAT-AUD-003 · Bandeja de lo que me toca hacer
- **Ruta:** `/auditorias` (pestaña «Mi bandeja») · **Rol:** employee (sara.lope) · **Tipo:** funcional
- **Precondición:** auditorías asignadas a sara.lope, también de certificación.
- **Pasos:**
  1. Abrir «Mi bandeja».
  2. Alternar el filtro «Estado» entre «Abiertos» y «Todos» y «Origen» entre «Todos», «Auditorías» y «Certificaciones».
  3. Ordenar por «Qué hay que hacer», «Código», «Título», «Estado», «Origen» y «Fecha».
  4. Pulsar un elemento.
- **Esperado:**
  - Solo salen los elementos de sara.lope; el elemento abre su ficha. Sin elementos: estado vacío.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-004 · Leer el QR del ámbito desde la bandeja
- **Ruta:** `/auditorias` · **Rol:** employee · **Tipo:** funcional
- **Precondición:** dispositivo con cámara y ámbito con etiqueta QR.
- **Pasos:**
  1. Pulsar «Leer el QR del ámbito» (solo aparece si el dispositivo tiene lector).
  2. Aceptar la cámara; leer la etiqueta («Apunta la cámara al QR»).
  3. Probar «Cancelar».
- **Esperado:**
  - Abre «Auditorías por hacer en este ámbito» del ámbito leído. Sin cámara el botón no aparece.
- **Resultado:** ☐ OK ☐ KO — notas:

## Lista de auditorías

### UAT-AUD-005 · Buscar, filtrar y ordenar auditorías
- **Ruta:** `/auditorias` (pestaña «Auditorías») · **Rol:** pm (carlos.ruiz) · **Tipo:** funcional
- **Precondición:** auditorías de varios tipos y estados.
- **Pasos:**
  1. Buscar por código o título en «Buscar por código o título».
  2. Filtrar por «Tipo», «Estado», «Semáforo» y «Origen» y volver a «Todos».
  3. Ordenar por «Código», «Tipo», «Ámbito», «Auditor», «Fecha prevista», «Estado», «Nota» y «Origen».
- **Esperado:**
  - La lista se acota y ordena correctamente; las vencidas se marcan; la nota lleva el semáforo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-006 · Crear una auditoría
- **Ruta:** `/auditorias` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** tipos de auditoría y formularios publicados.
- **Pasos:**
  1. Pulsar «Nueva auditoría».
  2. Elegir «Tipo» (el botón «Crear» sigue deshabilitado hasta hacerlo), «Formulario» (o «El del tipo»), escribir «Título» y elegir «Ámbito», «Auditor», «Auditado», «Responsable», «Fecha prevista», «Hacer como tarde el» e «Idioma».
  3. Pulsar «Crear».
- **Esperado:**
  - La auditoría aparece con código correlativo AUD-… y estado Planificada; el auditor recibe aviso y la ve en «Mi bandeja». Si el auditor es la misma persona que el auditado se impide. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-007 · Numeración correlativa de auditorías
- **Ruta:** `/auditorias` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Crear dos auditorías seguidas y comparar los códigos.
- **Esperado:**
  - Los códigos son consecutivos y no se repiten, ni siquiera tras anular una.
- **Resultado:** ☐ OK ☐ KO — notas:

## Ficha de la auditoría (/auditorias/:id)

### UAT-AUD-008 · Ciclo completo: empezar, firmar, enviar, revisar y cerrar
- **Ruta:** `/auditorias/:id` · **Rol:** employee (diego.mora, auditor), pm (carlos.ruiz) · **Tipo:** funcional
- **Precondición:** auditoría asignada a diego.mora con formulario de preguntas.
- **Pasos:**
  1. Como diego.mora abrir la ficha y leer «Aún no se ha empezado…»; pulsar «Empezar».
  2. Responder todas las preguntas obligatorias del ejecutor y mirar «Nota», «Respondidas», «Por corregir» y «Semáforo».
  3. Pulsar «Firma del auditor», dibujar la firma en «Zona para firmar» y pulsar «Firmar».
  4. Pulsar «Enviar».
  5. Como carlos.ruiz pulsar «Revisar», aceptar o descartar los hallazgos propuestos (con su «Clasificación») y pulsar «Revisar» («Auditoría en revisión»).
  6. Pulsar «Cerrar», elegir la «Conclusión», escribir «Resultado» y pulsar «Cerrar» («Auditoría cerrada»).
  7. Pulsar «Informe PDF».
- **Esperado:**
  - Los estados avanzan en orden; el cierre queda con conclusión y resultado; el PDF se descarga con el código y las respuestas. Cada paso queda en auditoría con quién lo hizo. «Cerrar» está deshabilitado sin conclusión.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-009 · Hacer la auditoría con respuestas condicionales y puntuación
- **Ruta:** `/auditorias/:id` · **Rol:** employee (diego.mora) · **Tipo:** funcional
- **Precondición:** formulario con preguntas condicionales, críticas y con evidencia obligatoria.
- **Pasos:**
  1. Responder una pregunta que active otra («Se ve si…») y comprobar que aparece.
  2. Contestar una pregunta crítica con la opción que falla.
  3. Dejar una obligatoria sin responder y pulsar «Enviar».
- **Esperado:**
  - La pregunta condicional aparece y desaparece según la respuesta; una crítica fallida pone semáforo rojo aunque la nota sea alta; sin completar no se envía. Una sección sin preguntas visibles muestra «No hay secciones visibles con estas respuestas».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-010 · Cambiar una respuesta tras enviar
- **Ruta:** `/auditorias/:id` · **Rol:** employee (diego.mora) · **Tipo:** auditoría
- **Precondición:** auditoría ya enviada.
- **Pasos:**
  1. Cambiar una respuesta y pulsar «Guardar los cambios (con motivo)».
  2. Escribir el «Motivo» (obligatorio) y confirmar.
- **Esperado:**
  - El cambio queda marcado y registrado con su motivo y quien lo hizo; sin motivo no se guarda. Aparece en el registro de auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-011 · Nuevo hallazgo manual
- **Ruta:** `/auditorias/:id` · **Rol:** pm (carlos.ruiz) · **Tipo:** funcional
- **Precondición:** auditoría en curso o enviada.
- **Pasos:**
  1. Pulsar «Nuevo hallazgo».
  2. Elegir «Clasificación», escribir «Título», «Descripción» y «Fecha límite».
  3. Pulsar «Crear».
- **Esperado:**
  - El hallazgo aparece con código correlativo en la ficha y en «Hallazgos y acciones». «Crear» está deshabilitado sin clasificación o sin título. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-012 · Leer el QR del ámbito en la ficha
- **Ruta:** `/auditorias/:id` · **Rol:** employee (diego.mora) · **Tipo:** funcional
- **Precondición:** auditoría con ámbito que exige comprobar QR; etiquetas de dos ámbitos distintos.
- **Pasos:**
  1. Pulsar «Leer el QR del ámbito» y leer la etiqueta correcta.
  2. Repetir con la etiqueta de otro ámbito.
- **Esperado:**
  - «QR comprobado: es el ámbito de esta auditoría» con la etiqueta correcta; con otra: «Ese QR no es el del ámbito de esta auditoría» y el botón cambia a repetir la lectura. Queda registrado en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-013 · Auditoría in situ
- **Ruta:** `/auditorias/:id` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** auditoría de proveedor de familia que permite in situ.
- **Pasos:**
  1. Pulsar «Auditoría in situ».
  2. Elegir «Tipo» (o «El de la familia por defecto»), dejar «Fecha prevista» vacía o ponerla y escribir «Título».
  3. Pulsar «Crear».
- **Esperado:**
  - «Auditoría in situ AUD-… creada» y abre la nueva auditoría enlazada con la original; con fecha vacía se usa hoy más los días de la configuración de externos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-014 · Anular una auditoría con motivo
- **Ruta:** `/auditorias/:id` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** auditoría no cerrada.
- **Pasos:**
  1. Pulsar «Anular».
  2. Escribir el «Motivo» («La auditoría queda anulada (no se borra) y el motivo, en el registro.») y confirmar.
- **Esperado:**
  - La auditoría pasa a Anulada, sigue visible y el motivo queda en auditoría. Quien solo audita (employee) no ve «Anular».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-015 · Separación de funciones en la ficha
- **Ruta:** `/auditorias/:id` · **Rol:** pm (carlos.ruiz) · **Tipo:** seguridad
- **Precondición:** auditoría en la que carlos.ruiz es el auditor.
- **Pasos:**
  1. Abrir la ficha de una auditoría que carlos.ruiz ha hecho y enviado.
  2. Intentar «Revisar» y «Cerrar».
- **Esperado:**
  - No puede revisar o cerrar su propia auditoría: el botón no está o el servidor rechaza la acción con el motivo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-016 · Auditoría que viene de una certificación
- **Ruta:** `/auditorias/:id` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** auditoría de origen certificación.
- **Pasos:**
  1. Abrir la ficha y leer el aviso.
  2. Pulsar «Ir a Certificaciones».
- **Esperado:**
  - Lleva a Certificaciones › Auditorías. Si la hace una persona externa, el aviso indica que se hace fuera y enlaza a «Externos y portales».
- **Resultado:** ☐ OK ☐ KO — notas:

## Ejecutor móvil y trabajo sin conexión (/auditorias/:id/movil)

### UAT-AUD-017 · Descargar y hacer la auditoría sin conexión
- **Ruta:** `/auditorias` (pestaña «Sin conexión») y `/auditorias/:id/movil` · **Rol:** employee (sara.lope) · **Tipo:** funcional
- **Precondición:** auditoría asignada y navegador que permite guardar en el dispositivo.
- **Pasos:**
  1. En «Sin conexión» pulsar «Instalar la aplicación» si se ofrece.
  2. En «Para llevar» pulsar «Descargar» («Descargada: ya puedes hacerla sin conexión»); ver «En este dispositivo» con «Caduca» y «Por subir».
  3. Desconectar la red y abrir «Trabajar sin conexión»; responder con «Una por pantalla» (probar también «Todas»), usando «Anterior» y «Siguiente».
  4. Hacer fotos o vídeo; probar superar el máximo de fotos.
  5. Firmar con «Firma del auditor» y pulsar «Enviar».
  6. Volver a conectar y pulsar «Sincronizar ahora».
- **Esperado:**
  - Con el máximo de fotos: «Como mucho N fotos por pregunta»; con foto muy pesada: «La foto pasa de N KB aun reducida». Si faltan respuestas: «Faltan N respuestas o evidencias obligatorias»; si se exige firma y falta: «La empresa exige la firma del auditor antes de enviar». Al sincronizar, las respuestas llegan al servidor y la lista «Por subir» queda a cero. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-018 · Conflictos y copias de lo hecho sin conexión
- **Ruta:** `/auditorias` (pestaña «Sin conexión») · **Rol:** employee y pm · **Tipo:** funcional
- **Precondición:** operación que falla al sincronizar (la auditoría se cambió o cerró en el servidor).
- **Pasos:**
  1. En «Por resolver en este dispositivo» pulsar «Reintentar».
  2. Pulsar «Guardar como copia en el servidor».
  3. Pulsar «Descartar» sobre otra y confirmar «¿Descartar lo hecho sin conexión?».
  4. Como pm abrir «Copias en el servidor por resolver», abrir una («Copia sin conexión»), revisar «Respuestas» y pulsar «Aplicar a la auditoría» en una y «Descartar» (con «Motivo») en otra.
  5. Pulsar «Quitar del dispositivo» sobre una descarga.
- **Esperado:**
  - «Guardado como copia en el servidor»; la copia aplicada cambia las respuestas, la descartada se conserva como registro con su motivo; quitar con trabajo sin subir pide confirmación. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-019 · Ajustes de trabajo sin conexión
- **Ruta:** `/auditorias` (pestaña «Sin conexión») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** permiso de administración.
- **Pasos:**
  1. Cambiar «Borrar también lo pendiente al cerrar sesión (si hay red)» y «Permitir la ubicación en los tipos que la exigen» y guardar.
- **Esperado:**
  - «Guardado»; la ubicación solo se pide en los tipos que la exigen y con permiso del dispositivo. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-020 · Navegador sin soporte sin conexión
- **Ruta:** `/auditorias/:id/movil` · **Rol:** employee · **Tipo:** negativo
- **Precondición:** navegador que no permite almacenamiento local seguro o auditoría no descargada.
- **Pasos:**
  1. Abrir la dirección móvil de una auditoría que no está descargada.
  2. Abrirla en un navegador sin soporte.
- **Esperado:**
  - «Esta auditoría no está en este dispositivo» con «Descargar» (solo con red); o «Este navegador no puede guardar auditorías sin conexión».
- **Resultado:** ☐ OK ☐ KO — notas:

## Hallazgos y acciones

### UAT-AUD-021 · Lista de hallazgos y acciones
- **Ruta:** `/auditorias` (pestaña «Hallazgos y acciones») · **Rol:** pm · **Tipo:** funcional
- **Precondición:** hallazgos con acciones.
- **Pasos:**
  1. Alternar «Estado» (Abiertos, Todos) y «Origen» (Todos, Auditorías, Certificaciones).
  2. Leer los hallazgos con su código, clasificación, plazo y acciones.
- **Esperado:**
  - Sin hallazgos: «Sin hallazgos». Los de certificación se marcan con su origen.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-022 · Crear una acción correctiva con análisis de causa
- **Ruta:** `/auditorias` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** hallazgo abierto.
- **Pasos:**
  1. Pulsar «Nueva acción» en el hallazgo.
  2. Elegir «Clase de acción» y «Método de análisis de causa» (texto libre, cinco porqués con «¿Por qué? (N)» o espina de pescado con una causa por línea).
  3. Escribir «Causa raíz» y «Plan de la acción» (obligatorio), elegir «Responsable» y «Fecha límite».
  4. Pulsar «Crear».
- **Esperado:**
  - «Acción creada (y su tarea)»; aparece una tarea con código en el proyecto de acciones; «Crear» está deshabilitado sin plan. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-023 · Destino de un hallazgo: riesgo o proyecto
- **Ruta:** `/auditorias` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** hallazgo abierto y proyectos.
- **Pasos:**
  1. Pulsar «Destino» en un hallazgo.
  2. Elegir el destino, el «Proyecto», «Probabilidad», «Impacto» y «Recomendación» y guardar.
- **Esperado:**
  - «Guardado» y el hallazgo se refleja como riesgo o recomendación en el proyecto elegido.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-024 · Corregir, verificar y cerrar con separación de funciones
- **Ruta:** `/auditorias` · **Rol:** employee (marta.gil), pm (ana.torres) y pm (carlos.ruiz) · **Tipo:** seguridad
- **Precondición:** hallazgo con acción asignada a marta.gil.
- **Pasos:**
  1. Como marta.gil pulsar «Marcar hecha» en la acción.
  2. Como marta.gil intentar «Eficaz» o «No eficaz»; después hacerlo como ana.torres escribiendo la «Verificación».
  3. Marcar el hallazgo «Marcar corregido» como quien lo corrigió y luego intentar «Cerrar el hallazgo» con la misma persona.
  4. Cerrarlo con otra persona escribiendo el «Comentario».
- **Esperado:**
  - Quien hizo la acción no puede verificarla; quien corrigió no puede cerrar el hallazgo; una no conformidad exige el comentario de cierre. «Guardado» en cada paso y todo queda en auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

## Planificación

### UAT-AUD-025 · Programas de auditoría
- **Ruta:** `/auditorias` (pestaña «Planificación», vista «Programas») · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Pulsar «Nuevo programa», escribir «Nombre» (obligatorio), «Año», «Responsable», «Objetivos», «Riesgos» y «Alcance»; guardar.
  2. Abrir el programa y leer el aviso «Mientras el programa esté en borrador, sus planes no generan auditorías.».
  3. Ordenar por «Código», «Nombre», «Año», «Estado», «Planes», «Auditorías» («hechas / total») y «Responsable».
- **Esperado:**
  - El programa aparece con código correlativo y estado borrador. Queda auditoría. Quien no gestiona lo ve en solo lectura.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-026 · Planes de auditoría y recurrencia
- **Ruta:** `/auditorias` (vista «Planes») · **Rol:** pm · **Tipo:** funcional
- **Precondición:** programa activo y tipos.
- **Pasos:**
  1. Filtrar por «Programa» y pulsar «Nuevo plan».
  2. Rellenar «Nombre», «Tipo», «Formulario», «Programa», «Nivel LPA», «Ventana para hacerla (días)», «Aviso previo (días)», «Generar con antelación (días)», «Asignación», «Banco de preguntas», «Preguntas por auditoría», «Selección» y «Activo».
  3. Elegir «Frecuencia» y «Cada (intervalo)» (o escribir la «Regla (RRULE)») y pulsar «Ver fechas».
  4. Guardar y pulsar «Generar ahora».
  5. Pulsar «Borrar» confirmando «¿Borrar el plan?».
- **Esperado:**
  - «Ver fechas» enseña las próximas fechas; «Generar ahora» avisa «N auditorías generadas (N ya estaban; N sin auditor)» sin duplicar las existentes; si el plan ya generó auditorías, borrar lo desactiva y las auditorías se conservan. Sin nombre o tipo el guardado está deshabilitado. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-027 · Calendario y reprogramación
- **Ruta:** `/auditorias` (vista «Calendario») · **Rol:** pm · **Tipo:** funcional
- **Precondición:** auditorías pendientes y planes con fechas futuras.
- **Pasos:**
  1. Alternar «Mes» y «Semana» y mirar la leyenda «Pendiente», «Hecha», «Vencida» y «Prevista (aún sin generar)».
  2. Seleccionar un día y pulsar «Reprogramar» en una auditoría.
  3. Cambiar la «Fecha prevista» y guardar («Auditoría reprogramada»).
- **Esperado:**
  - La auditoría cambia de día y las previstas sin generar aparecen atenuadas; con la misma fecha «Guardar» está deshabilitado. Las hechas no se pueden mover. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-028 · Cumplimiento del plan
- **Ruta:** `/auditorias` (vista «Cumplimiento») · **Rol:** pm · **Tipo:** funcional
- **Precondición:** auditorías de varios años.
- **Pasos:**
  1. Elegir «Año» y «Agrupar por» (plan, programa, tipo, nivel LPA).
  2. Leer «Cumplimiento», «Total», «Tarde», «Vencidas» y «Pendientes» y la tabla con «A tiempo».
- **Esperado:**
  - Las cifras cuadran con las auditorías del año; el grupo sin clave sale como «Sin asignar»; cumplimiento sin datos muestra «—».
- **Resultado:** ☐ OK ☐ KO — notas:

## LPA, ámbitos y escalado

### UAT-AUD-029 · Niveles LPA y cobertura por capa
- **Ruta:** `/auditorias` (pestaña «LPA») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Pulsar «Nuevo nivel», escribir «Nivel LPA», los nombres en ES, EN y ZH, «Rol de quien audita», «Equipo», «Escala al nivel», «Recurrencia» y «Activo»; guardar.
  2. Elegir «Año» y leer «Total», «Cumplimiento», «% NOK» y «NOK repetidos» y la tabla «Cobertura por capa».
  3. Abrir el nivel y pulsar «Borrar» confirmando «¿Borrar el nivel?».
- **Esperado:**
  - El nivel aparece y la cobertura incluye «Ámbitos cubiertos». Borrar solo se permite si no tiene planes ni auditorías; si no, desactivarlo. Con falta de algún nombre el guardado está deshabilitado. Queda auditoría. Un pm ve la lista sin «Nuevo nivel».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-030 · Ámbitos y etiqueta QR
- **Ruta:** `/auditorias` (pestaña «Ámbitos») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Alternar «Activos» y «Todos».
  2. Pulsar «Nuevo ámbito», escribir «Nombre», «Código», elegir «Nivel», «Dentro de» y «Responsable» y guardar.
  3. Pulsar «Editar ámbito» y desactivar con «Activo».
  4. Pulsar «Imprimir la etiqueta QR».
  5. Pulsar «QR nuevo» y confirmar.
- **Esperado:**
  - El ámbito aparece en el árbol; «QR nuevo» avisa de que la etiqueta impresa actual dejará de valer («QR nuevo generado: imprime la etiqueta»); la etiqueta antigua ya no abre el ámbito. Queda auditoría. Un pm no ve «Nuevo ámbito» ni «Editar ámbito».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-031 · Abrir un ámbito desde su QR
- **Ruta:** `/auditorias/qr/:codigo` · **Rol:** employee (sara.lope) · **Tipo:** funcional
- **Precondición:** etiqueta QR válida y otra de un ámbito dado de baja.
- **Pasos:**
  1. Escanear la etiqueta válida.
  2. Pulsar «Abrir» en una auditoría de la lista.
  3. Escanear la etiqueta de un ámbito inactivo o una dirección con código inventado.
- **Esperado:**
  - La primera muestra «Auditorías por hacer en este ámbito» con código, tipo, fecha prevista y estado; las otras: «Ese QR no es de ningún ámbito activo».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-032 · Reglas de escalado de auditorías
- **Ruta:** `/auditorias` (pestaña «Escalado») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Activar «Generar auditorías de los planes (tarea diaria)», «Escalar por reglas (tarea cada hora)» y «IA de auditorías (propuestas)».
  2. Pulsar «Nueva regla», escribir «Clave» (minúsculas, números y guion bajo), «Nombre» en ES, EN y ZH, elegir «Cuándo», «Tras (horas)», «A quién» (rol o persona) y «Proceso BPM»; para «nota_roja» aparece «Nota máxima».
  3. Guardar y borrar otra confirmando «¿Borrar la regla?».
  4. En el «Registro de escalados» filtrar por «Abiertos» y «Todos» y pulsar «Dar por resuelto».
- **Esperado:**
  - La regla se guarda; si ya escaló algo, borrarla la desactiva y el registro la conserva. El escalado registra fecha, código, regla, nivel y destinatario, y el aviso llega al destinatario. Queda auditoría. Un pm ve la pestaña pero los interruptores y «Nueva regla» están deshabilitados o ausentes.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-066 · Reglas de auditoría de la empresa
- **Ruta:** `/auditorias` (pestaña «Escalado») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** un hallazgo con una acción correctiva abierta.
- **Pasos:**
  1. En «Reglas de la empresa» poner «Días hasta verificar la eficacia» a 0, elegir «Proyecto de las tareas de las acciones» y pulsar «Guardar». Recargar.
  2. Dar la acción por hecha y, con otra persona, verificar su eficacia.
  3. Activar «Firma obligatoria de quien audita», guardar e intentar enviar una auditoría sin firmar.
  4. Activar «Quien diseña un formulario no lo publica», guardar e intentar publicar un formulario propio.
  5. Entrar como pm y abrir la misma pestaña.
- **Esperado:**
  - Lo guardado sigue tras recargar. Con 0 días se verifica el mismo día (con 30, avisa de la fecha a partir de la cual se puede). Sin firma no se envía; quien diseñó no publica. Las acciones nuevas crean su tarea en el proyecto elegido. «Guardar» está apagado si no hay cambios. El pm no ve «Reglas de la empresa». Cada cambio queda en la auditoría con el antes y el después.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-033 · Panel de auditorías
- **Ruta:** `/auditorias` (pestaña «Panel») · **Rol:** pm · **Tipo:** funcional
- **Precondición:** auditorías cerradas y abiertas.
- **Pasos:**
  1. Alternar «Origen» entre «Todos», «Auditorías» y «Certificaciones».
  2. Leer «Auditorías», «Nota media (cerradas)», «Auditorías en rojo», «Vencidas», «Cumplimiento del plan», «NC repetidas», «Hallazgos abiertos», «Acciones abiertas», «Acciones vencidas», «Eficacia de las acciones» y «Escalados sin resolver».
  3. Revisar «Últimas auditorías».
- **Esperado:**
  - Las cifras cuadran con las listas y cambian con el filtro de origen; las últimas auditorías enseñan «Código», «Tipo», «Fecha prevista», «Estado» y «Nota» con su semáforo.
- **Resultado:** ☐ OK ☐ KO — notas:

## Externos y portales

### UAT-AUD-034 · Asignar una autoevaluación a proveedores y clientes
- **Ruta:** `/auditorias` (pestaña «Externos y portales») · **Rol:** pm · **Tipo:** funcional
- **Precondición:** proveedores y clientes con contacto del portal; formulario publicado.
- **Pasos:**
  1. Pulsar «Asignar autoevaluación».
  2. Elegir el destino «Proveedores» o «Clientes», marcar varias empresas, elegir «Tipo», «Formulario», «Título» y «Fecha límite».
  3. Pulsar «Asignar a N».
  4. Filtrar la lista por «Todos», «Proveedores», «Clientes» y «Auditores externos».
- **Esperado:**
  - «N asignadas» y nace una auditoría por empresa; las que no tienen contacto salen avisadas («Sin contactos del portal (no les llegará aviso): …»); la lista enseña «Código», «Destino», «Fecha límite», «Estado» y «Semáforo». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-035 · Evaluación de riesgo de un proveedor desde su autoevaluación
- **Ruta:** `/auditorias` (pestaña «Externos y portales») · **Rol:** pm · **Tipo:** funcional
- **Precondición:** autoevaluación de proveedor cerrada.
- **Pasos:**
  1. Pulsar «Evaluación de riesgo» en la auditoría.
  2. Revisar los datos y pulsar «Confirmar la evaluación».
- **Esperado:**
  - «Evaluación de riesgo guardada en el proveedor»; el riesgo se ve en la ficha del proveedor y en Certificaciones › Proveedores. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-036 · Enlaces para auditores externos
- **Ruta:** `/auditorias` (pestaña «Externos y portales») · **Rol:** admin · **Tipo:** seguridad
- **Precondición:** auditor externo con NDA firmado e independencia declarada (ficha en Certificaciones).
- **Pasos:**
  1. Pulsar «Conceder enlace»; elegir «Auditor», auditoría o plan, el modo y la caducidad, y confirmar.
  2. Abrir el enlace en una ventana privada y comprobar qué ve.
  3. Pulsar «Registro» para ver los accesos y los «Usos».
  4. Pulsar «Revocar», confirmar «El enlace deja de funcionar al momento.» y abrir otra vez el enlace.
  5. Intentar conceder el enlace a un auditor sin NDA o sin independencia.
  6. Entrar como `ana.torres` (pm): no puede conceder enlaces, solo lo hace administración.
- **Esperado:**
  - El enlace solo muestra lo concedido (sin menú de la aplicación) y cada consulta queda en el registro; tras revocarlo deja de funcionar al momento («Revocado»); sin NDA o independencia no se concede. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

## Formularios de auditoría (/auditorias/formularios)

### UAT-AUD-037 · Biblioteca: buscar, filtrar y ordenar plantillas
- **Ruta:** `/auditorias/formularios` · **Rol:** employee (elena.pardo) · **Tipo:** funcional
- **Precondición:** plantillas sembradas y de la empresa.
- **Pasos:**
  1. Abrir «Formularios de auditoría» (subtítulo «Constructor, versiones, biblioteca y bancos de preguntas…») en «Biblioteca».
  2. Buscar con «Buscar plantilla», filtrar «Origen» (Todas, De la empresa, Sembradas) y «Estado».
  3. Ordenar por «Nombre», «Familia», «Estado», «Vigente», «Borrador» y «Origen».
  4. Abrir una plantilla.
- **Esperado:**
  - La lista responde a los filtros; elena.pardo ve las plantillas en lectura y no ve «Nueva plantilla», «Importar» ni «Generar desde norma».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-038 · Crear una plantilla y su primera versión
- **Ruta:** `/auditorias/formularios` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Pulsar «Nueva plantilla»; escribir «Clave» (minúsculas, números y guion bajo), «Nombre» en cada idioma y «Familia»; pulsar «Crear».
  2. En la ficha leer «Versiones» (con «Vigente», «Borrador», «Huella», «Idiomas», «Notas del cambio») y abrir el borrador.
- **Esperado:**
  - La plantilla nace con una versión borrador; la clave repetida se rechaza; «Crear» está deshabilitado sin clave. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-039 · Constructor: secciones, preguntas y vista previa
- **Ruta:** `/auditorias/formularios` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** versión en borrador abierta.
- **Pasos:**
  1. Pulsar «Añadir sección», escribir «Título» por idioma y «Peso de la sección».
  2. Pulsar «Añadir pregunta» y configurar «Clave», «Tipo», «Texto», «Ayuda para el auditor», opciones con «Puntos» y «Falla», «Añadir opción», escala («Mínimo», «Máximo», «Paso»), «Unidad», «Tolerancia mínima» y «Tolerancia máxima», «Muestras», «Peso», «Puntos posibles», «Clasificación del hallazgo», «Obligatoria», «Crítica», «Permite N/A», «Evidencia exigida», «Solo si falla» y «Control común».
  3. Definir «Se ve si…» y «Además es obligatoria si…».
  4. Mover con «Subir» y «Bajar» y quitar con «Quitar la pregunta» o «Quitar la sección».
  5. Pulsar «Guardar» y alternar «Diseño» y «Vista previa».
- **Esperado:**
  - «Guardado»; la vista previa refleja condiciones y puntuación; las opciones propias de un módulo se muestran como «Son las del módulo y no se editan». Con «Sin secciones todavía» se ve el estado vacío.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-040 · Añadir preguntas desde un banco y proponer con IA
- **Ruta:** `/auditorias/formularios` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** banco con preguntas; IA activada para auditorías (o no).
- **Pasos:**
  1. Pulsar «Añadir desde un banco», elegir el «Banco», marcar preguntas y pulsar «Añadir N».
  2. Pulsar «Proponer preguntas con IA» (si está activada) y revisar las propuestas.
- **Esperado:**
  - Las preguntas se copian en la sección elegida; las de la IA son propuestas que solo entran si se aceptan, nunca se publican solas. Sin IA el botón no aparece.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-041 · Publicar una versión y descartar un borrador
- **Ruta:** `/auditorias/formularios` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** versión borrador completa.
- **Pasos:**
  1. Con cambios sin guardar pulsar «Publicar».
  2. Guardar y pulsar «Publicar», escribir las notas y confirmar.
  3. Pulsar «Nueva versión» y luego «Descartar borrador» confirmando.
  4. Pulsar «Comparar versiones», elegir dos versiones («Antes», «Después») y comprobar con la misma.
- **Esperado:**
  - Con cambios: «Guarda los cambios antes». Publicada: «Versión N publicada», congelada y con huella; la anterior sigue como histórica y las auditorías en curso conservan la suya. «Descartar» no toca versiones publicadas. Comparar con la misma da «Elige dos versiones distintas». Si la huella no cuadra se avisa «La huella no cuadra: alguien ha tocado la versión publicada». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-042 · Traducir una plantilla
- **Ruta:** `/auditorias/formularios` · **Rol:** pm · **Tipo:** i18n
- **Precondición:** borrador solo en castellano.
- **Pasos:**
  1. Pulsar «Traducir», marcar o no «Usar el servicio de traducción de la empresa» y «Sobrescribir lo ya traducido» y confirmar.
  2. Cambiar «Idioma de edición» a inglés y a chino.
- **Esperado:**
  - Se rellenan los textos que faltan (sin sobrescribir los ya traducidos salvo que se marque) y queda en borrador para revisar. Sin guardar antes el botón avisa «Guarda los cambios antes».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-043 · Duplicar, editar, exportar, retirar y borrar plantillas
- **Ruta:** `/auditorias/formularios` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** plantilla de la empresa publicada y otra nunca publicada.
- **Pasos:**
  1. Pulsar «Editar nombre y familia», cambiar y guardar.
  2. Pulsar «Duplicar» con otra «Clave».
  3. Pulsar «Exportar JSON».
  4. Pulsar «Retirar» y luego «Reactivar».
  5. Intentar «Borrar» en la publicada y en la nunca publicada.
- **Esperado:**
  - El JSON se descarga con la plantilla; retirada deja de ofrecerse en auditorías nuevas; «Borrar» solo existe para la nunca publicada («Se borra la plantilla y su borrador. Solo se puede si nunca se publicó.»). Las sembradas no se editan ni borran. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-044 · Importar una plantilla y generar desde una norma
- **Ruta:** `/auditorias/formularios` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** JSON exportado y normas en la biblioteca de Certificaciones.
- **Pasos:**
  1. Pulsar «Importar», elegir un fichero o pegar «Contenido (JSON)» y, opcionalmente, «Clave nueva (opcional)»; pulsar «Importar». Repetir con un texto que no es JSON.
  2. Pulsar «Generar desde norma», elegir «Norma», «Clave», «Tipo de las preguntas», «Evidencia exigida» y «Familia» y pulsar «Generar».
- **Esperado:**
  - La importación crea un borrador; con texto inválido: «No es un JSON válido» y el botón no actúa. «Generar» crea una pregunta por control de la norma agrupadas por dominios, sin IA. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-045 · Bancos de preguntas
- **Ruta:** `/auditorias/formularios` (pestaña «Bancos de preguntas») · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Pulsar «Nuevo banco», escribir «Clave», «Nombre» y pulsar «Crear».
  2. Abrir el banco, pulsar «Añadir pregunta» y configurarla; «Guardar».
  3. Ordenar la lista por «Nombre», «Preguntas», «Estado» y «Origen».
  4. Pulsar «Borrar el banco» confirmando.
  5. Abrir un banco sembrado.
- **Esperado:**
  - «Guardado»; borrar elimina banco y preguntas pero no cambia auditorías ya generadas; un banco vacío muestra «El banco no tiene preguntas»; el sembrado no se puede editar ni borrar. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-046 · Acceso a plantillas sin permiso de edición
- **Ruta:** `/auditorias/formularios` · **Rol:** team_lead · **Tipo:** seguridad
- **Precondición:** sesión de un team_lead.
- **Pasos:**
  1. Abrir «Formularios de auditoría».
  2. Intentar crear, publicar o importar.
- **Esperado:**
  - Ve la biblioteca y las versiones en lectura; no existen los botones de edición y, si se fuerza la petición, el servidor la rechaza.
- **Resultado:** ☐ OK ☐ KO — notas:

## Certificaciones (/certificaciones)

### UAT-AUD-047 · Pestañas y selector de programa
- **Ruta:** `/certificaciones` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** programas creados.
- **Pasos:**
  1. Abrir «Certificaciones» (subtítulo «Punto de control del cumplimiento: programas, declaración de aplicabilidad, evidencias…»).
  2. Recorrer las pestañas «Panel», «Programas», «Aplicabilidad», «Matriz», «Evidencias», «Auditorías», «Auditores y colaboradoras», «Certificados», NIS2, «Proveedores» y «Catálogo».
  3. Cambiar el selector «Programa» entre «Todos los programas» y uno concreto.
- **Esperado:**
  - Cada pestaña carga; el programa elegido acota las listas y queda en la dirección; con un solo programa se elige solo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-048 · Acceso a Certificaciones por rol
- **Ruta:** `/certificaciones` · **Rol:** employee (luis.vega), hr y team_lead · **Tipo:** seguridad
- **Precondición:** sesiones de luis.vega, de hr y de un team_lead.
- **Pasos:**
  1. Con luis.vega escribir `/certificaciones`.
  2. Con hr y team_lead abrir la pantalla y buscar botones de gestión.
- **Esperado:**
  - luis.vega: «Acceso denegado». hr y team_lead la ven pero sin botones de gestión (los team_lead sí pueden auditar); «Catálogo» solo se edita con permiso de administración.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-049 · Panel de cumplimiento
- **Ruta:** `/certificaciones` (pestaña «Panel») · **Rol:** pm · **Tipo:** funcional
- **Precondición:** programa con medición.
- **Pasos:**
  1. Leer «Cobertura de evidencias», «Hallazgos abiertos», «Acciones vencidas», «Certificados por vencer» e «Incidentes NIS2 abiertos».
  2. Revisar las tablas «Avance por norma», «Carencias», «Certificados por vencer» y «Acciones vencidas».
- **Esperado:**
  - Las cifras cuadran con las pestañas respectivas; sin programa, estados vacíos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-050 · Crear un programa de certificación manual
- **Ruta:** `/certificaciones` (pestaña «Programas») · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Pulsar «Programa nuevo», escribir «Nombre» y completar el resto; pulsar «Crear».
  2. Cambiar el «Estado» desde la tabla.
- **Esperado:**
  - «Programa <código> creado» con código correlativo; sin nombre no se crea. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-051 · Generar un programa desde una plantilla
- **Ruta:** `/certificaciones` (pestaña «Programas») · **Rol:** pm · **Tipo:** funcional
- **Precondición:** plantillas de certificación (ISO 27001, TISAX, NIS2, IEC 62443-4-1, SOC 1).
- **Pasos:**
  1. Pulsar «Generar desde plantilla».
  2. Elegir «Plantilla», «Nombre», «Nombre de la empresa en los documentos», «Inicio», «Responsable» y «Patrocinador de la dirección».
  3. Pulsar «Generar».
- **Esperado:**
  - Se crean el programa, el proyecto con tareas RACI, la declaración de aplicabilidad y los documentos de partida; el responsable y el patrocinador reciben las tareas. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-052 · Medir un programa y paquete del auditor
- **Ruta:** `/certificaciones` (pestaña «Programas») · **Rol:** pm · **Tipo:** funcional
- **Precondición:** programa con controles medibles.
- **Pasos:**
  1. Pulsar «Medir».
  2. Pulsar «Paquete del auditor».
- **Esperado:**
  - Aviso «N controles medidos y N evidencias aportadas»; se descarga el «Paquete firmado» con el código del programa. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-053 · Declaración de aplicabilidad
- **Ruta:** `/certificaciones` (pestaña «Aplicabilidad») · **Rol:** pm · **Tipo:** funcional
- **Precondición:** programa con controles.
- **Pasos:**
  1. Buscar con «Buscar control», filtrar «Estado» y «Marco» y ordenar por «Control», «Aplica», «Implantación», «Eficacia», «Evidencias», «Medición», «Situación» y «Última revisión».
  2. Abrir un control y cambiar «Aplica», «Responsable» y «Justificación»; guardar.
  3. Marcar «No aplica» sin justificación.
  4. Revisar «Pruebas de control», «Tareas que lo implantan» y «Evidencias».
  5. Escribir «Sede» y pulsar «Crear fila de la sede».
- **Esperado:**
  - «Guardado»; excluir un control exige justificación; la fila de sede se crea para ese control. Sin pruebas: «Sin pruebas»; sin tareas: «Sin tareas enlazadas»; sin evidencias: «Sin evidencias». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-054 · Pruebas de control
- **Ruta:** `/certificaciones` (pestaña «Aplicabilidad») · **Rol:** team_lead · **Tipo:** funcional
- **Precondición:** control abierto.
- **Pasos:**
  1. Añadir una prueba de «Diseño» y otra de «Eficacia operativa» con muestra, población y resultado.
- **Esperado:**
  - «Guardado»; la tabla muestra «Tipo», «Muestra / población», «Resultado» y «Probado por» con fecha; la eficacia del control se recalcula.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-055 · Matriz cruzada de controles
- **Ruta:** `/certificaciones` (pestaña «Matriz») · **Rol:** pm · **Tipo:** funcional
- **Precondición:** varios marcos activos.
- **Pasos:**
  1. Leer «Totales por norma» y la «Matriz cruzada» (control × norma).
- **Esperado:**
  - Los totales coinciden con los de «Aplicabilidad»; la cabecera de la matriz queda fija al desplazarse.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-056 · Evidencias: alta, filtro y borrado
- **Ruta:** `/certificaciones` (pestaña «Evidencias») · **Rol:** pm y admin · **Tipo:** funcional
- **Precondición:** control abierto y documento aprobado en Documentos.
- **Pasos:**
  1. Filtrar por «Estado» y ordenar por «Título», «Origen», «Tipo», «Estado», «Huella» y «Caduca».
  2. Pulsar «Evidencia nueva», elegir «Control», «Título», «Tipo», «Documento» (buscarlo por su título y elegirlo) o «Enlace», «Huella SHA-256», «Válida desde» y «Caduca»; guardar.
  3. Como admin pulsar «Borrar la evidencia <título>» confirmando.
- **Esperado:**
  - Con un documento solo cuenta cuando está aprobado (flujo de Documentos). Borrar queda en el registro de auditoría y con bloqueo legal no se puede. Un pm no ve el borrado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-057 · Auditorías de certificación, hallazgos y acciones correctivas
- **Ruta:** `/certificaciones` (pestaña «Auditorías») · **Rol:** team_lead y pm · **Tipo:** funcional
- **Precondición:** programa con marco.
- **Pasos:**
  1. Pulsar «Auditoría nueva», elegir «Tipo», «Marco», fechas, empresa y auditor; guardar.
  2. Cambiar el «Estado» de la auditoría.
  3. Pulsar «Hallazgo», rellenarlo y guardar; pulsar «Acción correctiva», «Hecha», «Eficaz» o «No eficaz» (con «Verificación») y «Corregido» y «Cerrar hallazgo».
  4. Pulsar «Plan, agenda y muestras», escribir el «Plan de auditoría y agenda», añadir puntos con «Añadir punto de agenda» (fecha, hora de inicio y fin, tema, lugar, participantes) y muestras pedidas (control, descripción, referencia, estado); guardar.
- **Esperado:**
  - La auditoría tiene código correlativo; las acciones crean tarea con código; quien hizo la acción no la verifica; «Sin hallazgos» si no hay. La auditoría también aparece en `/auditorias` con origen certificación. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-058 · Auditores, empresas colaboradoras y accesos temporales
- **Ruta:** `/certificaciones` (pestaña «Auditores y colaboradoras») · **Rol:** pm y admin · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Pulsar «Empresa nueva» (con «Ficha en Proveedores» o por nombre), rellenar «Tipo» y «Acreditaciones»; guardar.
  2. Pulsar «Auditor nuevo» con «Empresa», «Independencia», «NDA firmado» y periodo; guardar.
  3. Pulsar «Conceder acceso» eligiendo auditor, programa y caducidad.
  4. Abrir «Registro» del acceso y luego «Revocar».
  5. Como admin pulsar «Copia» (copia de los datos) y «Suprimir» sobre un auditor confirmando.
- **Esperado:**
  - Los accesos muestran «Hasta», «Consultas» y «Estado» (Vigente o No vigente); revocar corta el acceso al instante; suprimir borra los datos personales del auditor, revoca sus accesos y conserva lo que auditó (RGPD). Solo admin ve «Suprimir». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-059 · Certificados y etiquetas
- **Ruta:** `/certificaciones` (pestaña «Certificados») · **Rol:** pm · **Tipo:** funcional
- **Precondición:** marcos y empresas.
- **Pasos:**
  1. Pulsar «Certificado nuevo», escribir «Número» (obligatorio), «Marco», «Nivel», «Empresa», «Emitido», «Válido hasta», «Próxima auditoría» (vacía para que se calcule), «Estado», «Identificador ENX», «Alcance de la evaluación (ENX)» y «Alcance»; guardar.
  2. Ordenar por «Número», «Marco», «Empresa», «Emitido», «Válido hasta», «Próxima auditoría», «Estado» y «ENX».
- **Esperado:**
  - Con «Próxima auditoría» vacía se calcula el seguimiento a los 12 y 24 meses y la renovación; los caducados se marcan; los que vencen pronto aparecen en el «Panel». Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-060 · Incidentes NIS2 y relojes de notificación
- **Ruta:** `/certificaciones` (pestaña de NIS2) · **Rol:** pm · **Tipo:** funcional
- **Precondición:** un incidente del Service Desk (INC-…).
- **Pasos:**
  1. Pulsar «Incidente notificable», escribir el número en «Ticket» o rellenar «Conocido el», «Título», «Descripción» y «Impacto» y marcar «Incidente significativo» e «Impacto transfronterizo»; guardar.
  2. Leer los relojes «Alerta temprana (24 h)», «Notificación (72 h)» e «Informe final (1 mes)» con «Quedan N h».
  3. Abrir el incidente y registrar una comunicación: «Tipo», «Destinatario» (la autoridad configurada), «Referencia», «Asunto» y «Contenido».
- **Esperado:**
  - «Comunicación registrada» en «Comunicaciones a la autoridad» con «Cuándo», «Tipo», «Destinatario», «Referencia» y «Enviado por»; cada reloj cambia de estado al comunicar o al vencer. Sin comunicaciones: «Sin comunicaciones». Sin título ni ticket «Crear» está deshabilitado. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-061 · Proveedores críticos de la cadena de suministro
- **Ruta:** `/certificaciones` (pestaña «Proveedores») · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ficha de proveedor.
- **Pasos:**
  1. Pulsar «Evaluar proveedor», elegir «Ficha en Proveedores» o escribir «Nombre» y completar «Criticidad», «Resultado», «Próxima evaluación», «Servicios», «Riesgo» y «Notas»; guardar.
  2. Ordenar por «Nombre», «Criticidad», «Resultado», «Evaluado» y «Próxima evaluación».
- **Esperado:**
  - El proveedor aparece con su evaluación y quién la hizo; sin ficha ni nombre el guardado está deshabilitado. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-062 · Catálogo de marcos y controles
- **Ruta:** `/certificaciones` (pestaña «Catálogo») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** biblioteca de la plataforma cargada.
- **Pasos:**
  1. En «Marcos» filtrar «Origen» (Todos, De la plataforma, Propios), marcar «Mostrar los desactivados» y ordenar por «Marco», «Versión», «Texto», «Niveles» y «Controles activos».
  2. Pulsar «Nuevo marco», crearlo; editarlo y desactivarlo (confirmación «¿Desactivar este marco? No se borra nada…»); borrar un marco propio nunca usado.
  3. Pulsar «Poner al día» (aviso «Biblioteca al día: N controles y N correspondencias») y «Importar texto oficial».
  4. En «Controles» buscar con «Buscar control», filtrar «Marco», marcar «Solo los afectados por un cambio de versión», y pulsar «Nuevo control»; abrir y editar uno; desactivar otro.
- **Esperado:**
  - Lo de la plataforma se pone al día mientras nadie lo edite; desactivar no borra nada; un marco ya usado no se puede borrar; los marcos con derechos solo se importan con licencia. Queda auditoría. Un pm ve el catálogo sin botones de edición.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-063 · Configuración de Certificaciones
- **Ruta:** Ajustes › Certificaciones (`/settings`) · **Rol:** admin · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Activar «Solo cuenta la evidencia documental aprobada».
  2. Elegir el «Proyecto de las acciones correctivas sin proyecto» y escribir «Autoridad competente o CSIRT».
  3. Pulsar «Guardar».
- **Esperado:**
  - «Guardado»; las acciones correctivas sin proyecto usan el elegido; el destinatario de NIS2 se rellena con la autoridad. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

## Idioma y rendimiento del grupo

### UAT-AUD-064 · Idioma de Auditorías y Certificaciones
- **Ruta:** `/auditorias`, `/auditorias/formularios`, `/certificaciones` · **Rol:** pm · **Tipo:** i18n
- **Precondición:** idioma cambiable; formulario con textos en español, inglés y chino.
- **Pasos:**
  1. Cambiar el idioma a inglés y a chino y recorrer las tres pantallas.
  2. Hacer una auditoría con el idioma del formulario distinto al de la interfaz.
- **Esperado:**
  - Pestañas, botones, estados y avisos cambian de idioma; los nombres de tipos, niveles LPA y reglas salen en el idioma elegido; la biblioteca de Certificaciones se vuelve a pedir en el idioma nuevo; el PDF sale en el idioma de la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-065 · Rendimiento de Auditorías y Certificaciones
- **Ruta:** `/auditorias`, `/certificaciones` · **Rol:** admin · **Tipo:** rendimiento
- **Precondición:** demo con diez años de datos y la herramienta de red abierta.
- **Pasos:**
  1. Abrir la lista de auditorías, el panel, el calendario, el catálogo de Certificaciones y la matriz.
- **Esperado:**
  - Cada pantalla carga con menos de 30 consultas y la API principal en menos de 300 ms; las listas largas paginan.
- **Resultado:** ☐ OK ☐ KO — notas:

## Todo se abre, se edita y se enlaza

### UAT-AUD-067 · Editar la auditoría, el hallazgo y la acción
- **Ruta:** `/auditorias` y `/auditorias/:id` · **Rol:** pm (carlos.ruiz) · **Tipo:** negativo
- **Precondición:** Una auditoría planificada, otra cerrada, un hallazgo abierto, uno cerrado y una acción verificada.
- **Pasos:**
  1. En la planificada pulsar «Editar la auditoría», cambiar auditor, fechas y ámbito y guardar.
  2. Buscar el botón en la cerrada.
  3. Abrir el hallazgo abierto, editarlo y abrir su acción con el análisis de causa.
  4. Abrir el hallazgo cerrado y la acción verificada.
  5. En el panel pulsar un recuento.
- **Esperado:**
  - El cambio queda en la auditoría con el antes y el después.
  - La cerrada no se edita.
  - El hallazgo cerrado dice «Está cerrado: ya es parte del registro y no se edita» y la acción, «Está verificada: ya es parte del registro y no se edita».
  - El recuento abre la lista filtrada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-068 · Ámbitos y escalado en solo lectura
- **Ruta:** `/auditorias` (pestaña «Planificación») · **Rol:** pm (ana.torres) y admin · **Tipo:** seguridad
- **Precondición:** Ámbitos con sedes y plantas.
- **Pasos:**
  1. Con Ana, abrir los ámbitos y el escalado.
  2. Con `admin`, cambiar el ámbito padre de una planta.
  3. Intentar poner como padre uno de sus propios hijos.
- **Esperado:**
  - Ana lo lee y ve «Estos ajustes y las reglas solo los cambia quien administra las auditorías».
  - Lo que cuelga de la planta se mueve con ella.
  - El tercer paso se rechaza.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-AUD-069 · Certificaciones: programa, evidencia, incidente y certificado
- **Ruta:** `/certificaciones` · **Rol:** pm (ana.torres) y team_lead · **Tipo:** negativo
- **Precondición:** Un programa con controles, una evidencia manual, otra medida por la plataforma, un incidente NIS2 y un certificado.
- **Pasos:**
  1. Abrir el programa, editarlo y pulsar su proyecto y «Ver sus controles».
  2. En el panel pulsar una cifra y en la matriz una celda.
  3. Editar la evidencia manual; abrir la medida.
  4. En un control pulsar «Vincular tarea».
  5. Editar el incidente y abrir su ticket.
  6. Como jefe de equipo, abrir un certificado y un proveedor crítico.
- **Esperado:**
  - Cada cifra y cada celda llevan a su lista o a su control.
  - La medida se lee y dice «Es una medida del sistema, de una tarea o del GRC: no se edita».
  - Cambiar la detección del incidente recalcula sus plazos.
  - El jefe de equipo lo lee todo sin botones de guardar.
- **Resultado:** ☐ OK ☐ KO — notas:
