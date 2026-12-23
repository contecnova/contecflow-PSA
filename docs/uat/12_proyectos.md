# UAT · Proyectos y planificación (PRY)

Casos de aceptación del grupo «Proyectos y planificación» del menú lateral: panel de proyectos, lista y fichas de proyecto, lecciones, sprints, RACI, registro de cambios, UAT, Gantt, épicas, entregables, control de cambios, firma electrónica, demanda, riesgos, dependencias, Git y wiki.

| Pantalla | Ruta | Casos |
|---|---|---|
| Panel de proyectos | `/projects-dashboard` | UAT-PRY-001 a 003, 085 a 090 (9) |
| Proyectos: lista, tarjetas y plantillas | `/projects` | UAT-PRY-004 a 013, 016, 021, 091 a 105, 357 a 362 (33) |
| Ficha de proyecto: cabecera, resumen y edición | `/projects/:id` | UAT-PRY-014 a 015, 017 a 019, 106 a 113 (13) |
| Ficha de proyecto: tareas, Gantt, planificación, sprints, RACI, UAT e IA | `/projects/:id` | UAT-PRY-022 a 023, 027, 114 a 128 (18) |
| Ficha de proyecto: presupuesto, valor ganado e hitos | `/projects/:id` | UAT-PRY-024 a 026, 129 a 132 (7) |
| Ficha de proyecto: equipo, riesgos, documentos, lecciones, PIR y recursos técnicos | `/projects/:id` | UAT-PRY-020, 028, 133 a 138 (8) |
| Lecciones aprendidas | `/lessons` | UAT-PRY-029 a 034, 139 a 147, 343 (16) |
| Sprints | `/sprints` | UAT-PRY-035 a 040, 148 a 165 (24) |
| IA de planificación de sprint | `/sprint-planning` | UAT-PRY-041 a 042, 166 a 178 (15) |
| Matriz RACI | `/raci` | UAT-PRY-043 a 044, 179 a 185 (9) |
| Registro de cambios | `/changelog` | UAT-PRY-045 a 046, 186 a 193, 344 (11) |
| UAT: aceptación de usuario | `/uat` | UAT-PRY-047 a 050, 194 a 198 (9) |
| Gantt | `/gantt` | UAT-PRY-051 a 052, 199 a 224, 342 (29) |
| Gantt de épicas | `/epic-gantt` | UAT-PRY-053, 225 a 231 (8) |
| Épicas | `/epics` | UAT-PRY-054 a 055, 232 a 243 (14) |
| Entregables | `/deliverables` | UAT-PRY-056 a 059, 244 a 253 (14) |
| Control de cambios | `/changes` | UAT-PRY-060 a 063, 254 a 269 (20) |
| Firma electrónica | `/esign` | UAT-PRY-064 a 066, 270 a 276 (10) |
| Demanda | `/demand` | UAT-PRY-067 a 070, 277 a 294 (22) |
| Riesgos | `/risks` | UAT-PRY-071 a 074, 295 a 307 (17) |
| Dependencias | `/dependencies` | UAT-PRY-075 a 076, 308 a 316 (11) |
| Integración Git | `/git` | UAT-PRY-077 a 079, 317 a 325, 345 (13) |
| Wiki | `/wiki` | UAT-PRY-080 a 084, 326 a 341 (21) |
| Todo se abre, se edita y se enlaza | varias | UAT-PRY-346 a 353 (8) |

Total: 353 casos.

## Panel de proyectos (`/projects-dashboard`)

### UAT-PRY-001 · Ver el panel de la cartera
- **Ruta:** `/projects-dashboard` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyectos de la demo en varios estados.
- **Pasos:**
  1. Abrir «Panel de proyectos» en el grupo «Proyectos y planificación».
  2. Leer el título y el subtítulo («Estado, salud y rendimiento de todos los proyectos»).
  3. Revisar las tarjetas «Total proyectos», «Activos», «Críticos», «En riesgo» y «Riesgos abiertos».
  4. Revisar el medidor «Proyectos a tiempo» y los bloques «Por tipo de proyecto» y «Por estado».
- **Esperado:**
  - Los totales corresponden solo a los proyectos que Ana puede ver y «Total proyectos» coincide con el contador «Total» de la lista de «Proyectos».
  - «Activos» coincide con el número de proyectos en estado «Activo» de la lista.
  - El medidor «Proyectos a tiempo» muestra un porcentaje y debajo «Excelente rendimiento» (80 % o más), «Aceptable» (60 % o más) o «Requiere atención».
  - «Por estado» lista cada estado con su número («Planificación», «Activo», «En espera», «Pausado», «Completado», «Cerrado», «Cancelado», «Archivado») ordenados de mayor a menor.
  - En ningún sitio se ve un UUID, un identificador interno ni un nombre técnico.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-002 · Lista de proyectos críticos
- **Ruta:** `/projects-dashboard` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Al menos un proyecto con desviación de plazo mayor que cero o con presupuesto consumido por encima del 100 % (preparar uno desde la ficha si la demo no trae ninguno).
- **Pasos:**
  1. Abrir «Panel de proyectos» y localizar el bloque «Proyectos críticos» (con el número de críticos junto al título).
  2. Leer, en cada fila, el código, el nombre, «Presupuesto: {n}%» y «Desviación: +{n} días» (o «En plazo»).
- **Esperado:**
  - Aparecen las 8 primeras filas y, si hay más, «Ver los N»; cada una con código y nombre (nunca un identificador) y una insignia con el porcentaje de presupuesto.
  - Si el presupuesto supera el 100 % la fila se destaca como grave (icono y color de peligro); si solo hay desviación de plazo, como aviso.
  - La tarjeta «Críticos» muestra «Fuera de plazo o presupuesto» cuando hay alguno.
  - Cada fila abre la ficha del proyecto. Las tarjetas y los estados llevan a su lista; las barras «por tipo» son informativas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-003 · El empleado no entra al panel
- **Ruta:** `/projects-dashboard` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Buscar «Panel de proyectos» en el menú.
  2. Escribir `/projects-dashboard` en la barra de direcciones.
- **Esperado:**
  - La entrada no aparece en el menú y la dirección lleva a la pantalla de acceso prohibido (403), sin cargar datos del panel.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-085 · RRHH no entra al panel y el jefe de equipo sí
- **Ruta:** `/projects-dashboard` · **Rol:** hr (rrhh@example.com) y team_lead (crear con UAT-ROL-001) · **Tipo:** seguridad
- **Precondición:** Sesión como `rrhh@example.com`; usuario `team_lead` creado con UAT-ROL-001.
- **Pasos:**
  1. Como RRHH escribir `/projects-dashboard`.
  2. Cerrar sesión, entrar como `team_lead` y abrir «Panel de proyectos» desde el menú.
- **Esperado:**
  - RRHH recibe la pantalla de acceso prohibido y la entrada no está en su menú (el panel es solo para dirección, jefes de proyecto y jefes de equipo).
  - El jefe de equipo ve el panel sin avisos de «Acceso denegado» en ninguna tarjeta.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-086 · Tarjetas «Críticos» y «En riesgo»: reglas de cálculo
- **Ruta:** `/projects-dashboard` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Un proyecto con desviación de plazo mayor que cero, otro con presupuesto por encima del umbral de peligro de la empresa, otro con presupuesto por encima del umbral de aviso o con alertas y otro sano.
- **Pasos:**
  1. Abrir el panel y leer «Críticos» y «En riesgo».
  2. Comparar con la salud de cada proyecto.
- **Esperado:**
  - Es crítico el proyecto con desviación de plazo mayor que cero o con el presupuesto en nivel de peligro; es «En riesgo» el que no es crítico y tiene presupuesto en nivel de aviso o alertas (subtítulo «Presupuesto > 80% o alertas»).
  - Con «Críticos» en cero el subtítulo es «Sin proyectos críticos».
  - «Riesgos abiertos» cuenta los riesgos de la cartera y, si hay de gravedad alta o crítica, añade «{n} de alta gravedad».
  - «Proyectos a tiempo» es el porcentaje de proyectos que no son críticos ni están en riesgo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-087 · «Tareas vencidas» y «Uso de presupuesto» solo para dirección
- **Ruta:** `/projects-dashboard` · **Rol:** admin y pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Tareas vencidas en la demo.
- **Pasos:**
  1. Entrar como `admin` y abrir el panel: buscar la tarjeta «Tareas vencidas» y el medidor «Uso de presupuesto».
  2. Entrar como `ana.torres` y abrir el mismo panel.
- **Esperado:**
  - Como admin aparecen «Tareas vencidas» (en aviso si hay alguna) y «Uso de presupuesto» con «Presupuesto casi agotado» (más de 90 %), «Consumo elevado» (más de 70 %) o «Bajo control».
  - Como jefa de proyecto esas dos piezas no salen (en lugar de un cero falso) y no aparece ningún aviso de «Acceso denegado».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-088 · Periodo y tipo de cliente
- **Ruta:** `/projects-dashboard` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyectos de clientes externos y de unidades internas.
- **Pasos:**
  1. Abrir el selector «Periodo» y elegir «Últimos 7 días», «Últimos 90 días» y «Personalizado» (rellenar «Desde» y «Hasta» y pulsar «Aplicar»).
  2. Abrir «Tipo de cliente» y elegir «Externos», «Internos» y «Externos e internos».
- **Esperado:**
  - El periodo solo cambia el bloque «Por tipo de proyecto»; las tarjetas y el bloque «Por estado» son la foto actual y no cambian. El selector no ofrece agrupar por hora ni por día.
  - El filtro de tipo de cliente cambia la salud de los proyectos («Críticos», «En riesgo», «Proyectos a tiempo» y la lista de críticos) para mostrar solo proyectos de clientes externos o de unidades internas; con «Externos e internos» vuelven todos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-089 · Periodo no válido y paneles sin datos
- **Ruta:** `/projects-dashboard` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Panel abierto; para el vacío, una empresa sin proyectos.
- **Pasos:**
  1. En «Periodo» elegir «Personalizado» con «Desde» posterior a «Hasta» (o un rango de más días del máximo) y pulsar «Aplicar».
  2. Abrir el panel en una empresa sin proyectos.
- **Esperado:**
  - Se lee un aviso en castellano («La fecha de inicio debe ser anterior a la de fin.» o «El periodo abarca {días} días; el máximo es {máximo}.») sin trazas técnicas y el resto del panel sigue usable.
  - Sin proyectos se leen «Sin datos por tipo» («Aparecerá cuando haya proyectos con tipo creados en el periodo elegido.») y «Sin datos de estado» («Aparecerá cuando haya proyectos creados.»); las tarjetas muestran 0 y el medidor «Proyectos a tiempo» 0 %, sin «NaN».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-090 · Panel en inglés y chino
- **Ruta:** `/projects-dashboard` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Idioma cambiado desde el perfil.
- **Pasos:**
  1. Abrir el panel en inglés y en chino.
- **Esperado:**
  - Títulos, tarjetas, medidores, bloques, estados y avisos del periodo salen traducidos; no quedan textos en español ni claves sin traducir.
- **Resultado:** ☐ OK ☐ KO — notas:

## Proyectos: lista, tarjetas y plantillas (`/projects`)

### UAT-PRY-004 · Ver proyectos en tarjetas y en lista
- **Ruta:** `/projects` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Luis participa en varios proyectos de la demo.
- **Pasos:**
  1. Abrir «Proyectos» (vista «Tarjetas» por defecto).
  2. Revisar una tarjeta: código, nombre, «PM: …», «Depto.: …», «Cliente: …», estado, riesgo, tipo, «{n}% completado», «Equipo:» y «{n}% presupuesto».
  3. Pasar a la vista «Lista» (icono de lista del selector «Vista»).
- **Esperado:**
  - Ambas vistas listan los mismos proyectos (solo aquellos en los que participa Luis).
  - La lista tiene las columnas «Proyecto» (nombre y código debajo), «Tipo», «PM», «Estado», «Presupuesto», «Progreso» y «Riesgo».
  - Si el presupuesto consumido está en nivel de peligro se pinta en rojo; el tipo sale con su nombre del catálogo de la empresa, no con una clave.
  - La vista elegida queda en la dirección y al recargar se mantiene.
  - Luis no ve «Editar» ni puede cambiar el estado, ni en la tarjeta ni en la ficha; la PM sí.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-091 · Cabecera y tarjetas de totales
- **Ruta:** `/projects` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyectos en varios estados, alguno con riesgo alto o crítico y alguno con presupuesto en peligro.
- **Pasos:**
  1. Abrir «Proyectos» y leer el subtítulo («{n} proyectos en cartera · {n} activos · {n} en riesgo»).
  2. Leer las tarjetas «Total», «Activos», «En riesgo» y «>90% presupuesto».
  3. Aplicar un filtro de estado y volver a leerlas.
- **Esperado:**
  - Los números del subtítulo y las tarjetas son los de TODOS los proyectos con los filtros (los cuenta el servidor,
    no solo los cargados; PENDIENTE 138); «En riesgo» cuenta los de riesgo alto o crítico que siguen en marcha.
  - Al filtrar por estado o tipo, las tarjetas se recalculan con los proyectos del filtro.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-005 · Buscar proyectos
- **Ruta:** `/projects` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Varios proyectos.
- **Pasos:**
  1. Escribir parte de un nombre o de un código en «Buscar proyecto por nombre o código».
  2. Escribir un texto inexistente.
  3. Borrar el texto.
- **Esperado:**
  - La lista se filtra al escribir y el texto queda en la dirección; al recargar sigue aplicado.
  - Sin coincidencias se lee «Sin proyectos» con «Crea el primer proyecto para empezar a planificar» (el botón «Crear proyecto» solo lo ve quien puede crear).
  - Al borrar vuelven todos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-006 · Filtrar por estado y tipo
- **Ruta:** `/projects` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyectos en varios estados y de varios tipos.
- **Pasos:**
  1. En «Filtrar por estado» elegir cada estado: «Planificación», «Activo», «En espera», «Pausado», «Completado», «Cerrado», «Cancelado» y «Archivado».
  2. En «Filtrar por tipo» elegir un tipo.
  3. Volver a «Todos los estados» y «Todos los tipos».
- **Esperado:**
  - Solo salen los proyectos del estado y tipo elegidos (el estado filtra en el servidor y el tipo en pantalla); ambos filtros quedan en la dirección.
  - Al volver a «Todos…» salen todos.
  - Con una combinación sin resultados se lee «Sin proyectos».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-092 · Filtro «Archivado»: lo terminado hace años
- **Ruta:** `/projects` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Un proyecto terminado hace más años que el plazo de archivo de la empresa (preparar con un proyecto de la historia de la demo).
- **Pasos:**
  1. Abrir «Proyectos» con el filtro «Archivado» por defecto («Activos»).
  2. Elegir «Archivados» y después «Todos».
  3. Con «Activos» buscar por el nombre del proyecto antiguo.
- **Esperado:**
  - Con «Activos» el proyecto antiguo no sale; con «Archivados» sale solo lo antiguo y con «Todos» sale todo.
  - Al buscar por texto el antiguo sí aparece aunque el filtro sea «Activos» (la búsqueda no lo oculta).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-093 · Ordenar la lista y elegir columnas
- **Ruta:** `/projects` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Vista «Lista» con varios proyectos.
- **Pasos:**
  1. Pulsar la cabecera «Proyecto», «Tipo», «PM», «Estado» y «Riesgo», una a una y dos veces cada una.
     «Presupuesto» y «Progreso» no ordenan (se calculan por página; PENDIENTE 138).
  2. Abrir el selector de columnas (junto a «Riesgo»), ocultar «Tipo» y «PM» y recargar.
- **Esperado:**
  - Cada cabecera ordena ascendente y, al pulsarla otra vez, descendente, en el servidor: el orden vale para todos los
    proyectos, también los que aún no se han cargado; por defecto la lista sale ordenada por nombre.
  - Las columnas ocultas desaparecen y el resto se reparte el ancho; tras recargar se mantiene la elección.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-094 · Exportar la lista de proyectos
- **Ruta:** `/projects` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Vista «Lista» con proyectos y un filtro aplicado.
- **Pasos:**
  1. Pulsar «Exportar Excel» de la cabecera.
  2. Cambiar a «Tarjetas» y pulsar de nuevo «Exportar Excel».
- **Esperado:**
  - En «Lista» se descarga un fichero con los proyectos visibles y sus columnas; los textos son los de pantalla (nombre del tipo, estado), no claves.
  - En las vistas sin tabla exportable se lee «No hay una lista exportable en la vista actual.»
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-007 · Crear un proyecto
- **Ruta:** `/projects` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Rol pm; catálogo de tipos de proyecto y al menos un cliente.
- **Pasos:**
  1. Pulsar «Nuevo proyecto».
  2. Rellenar «Nombre *» y «Tipo *»; elegir «Estado», «Riesgo», «Cliente», «Departamento» y «Tipo de facturación»; indicar «Presupuesto», «Importe del contrato», «Fecha inicio», «Fecha fin planificada» y «Descripción».
  3. Pulsar «Crear proyecto».
- **Esperado:**
  - El modal se cierra y el proyecto aparece en la lista con su código asignado automáticamente, el estado y el riesgo elegidos y el nombre del cliente.
  - El botón «Crear proyecto» está desactivado mientras falten nombre o tipo.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-095 · Crear un proyecto de cuota mensual (retainer)
- **Ruta:** `/projects` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Formulario de nuevo proyecto abierto.
- **Pasos:**
  1. En «Tipo de facturación» elegir la opción de cuota mensual recurrente (retainer).
  2. Rellenar «Importe retainer ({moneda}/mes)» y «Día del mes (1-28)» y guardar.
  3. Cambiar «Tipo de facturación» a «Sin especificar».
- **Esperado:**
  - Al elegir retainer aparecen los dos campos de cuota; al dejarlo en «Sin especificar» desaparecen.
  - El proyecto se crea con la cuota y el día de corte indicados (se ven al editarlo).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-096 · Lecciones que aplican al crear un proyecto
- **Ruta:** `/projects` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Lecciones validadas de un cliente o tipo de proyecto (ver «Lecciones aprendidas»).
- **Pasos:**
  1. Abrir «Nuevo proyecto» y elegir el «Cliente» o el «Tipo *» de esas lecciones.
  2. Esperar al bloque «Lecciones que aplican».
- **Esperado:**
  - Aparecen las lecciones parecidas con su frase, su código y los motivos («mismo cliente», «mismo tipo de proyecto», «etiquetas», «texto parecido») y el contador «{n} de {total} evaluadas».
  - Sin coincidencias se lee «Ninguna lección validada se parece lo bastante a este caso.»
  - Al editar un proyecto ya creado este bloque no sale.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-008 · Validaciones al crear
- **Ruta:** `/projects` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Formulario de nuevo proyecto abierto.
- **Pasos:**
  1. Probar a guardar sin nombre y sin tipo.
  2. Poner «Fecha fin planificada» anterior a «Fecha inicio».
  3. Poner un «Presupuesto» negativo y un «Importe del contrato» negativo.
  4. Con tipo de facturación retainer, poner «Día del mes (1-28)» en 0 y en 31.
- **Esperado:**
  - Sin nombre o sin tipo el botón «Crear proyecto» está desactivado; con ellos rellenados y otros errores se señala cada campo: «La fecha de fin no puede ser anterior a la de inicio», «El presupuesto no puede ser negativo», «El día de retainer debe estar entre 1 y 28».
  - No se crea nada mientras haya errores.
  - Si el servidor rechaza un campo, su mensaje sale junto a ese campo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-009 · Editar y cambiar de estado un proyecto
- **Ruta:** `/projects` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto de Ana (ella es su jefa de proyecto).
- **Pasos:**
  1. En una tarjeta (o en una fila de la lista) pulsar el estado («Cambiar estado»), elegir «Pausado» y después «Activo».
  2. Pulsar «Editar» en la tarjeta, cambiar nombre, riesgo y fecha fin y pulsar «Guardar cambios».
- **Esperado:**
  - El desplegable de estado lista los ocho estados y marca el actual; el estado nuevo se ve en la tarjeta, la lista y la ficha.
  - El modal «Editar: {nombre}» carga los datos actuales; al guardar se cierra y la lista se actualiza.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-097 · Cerrar un proyecto programa su revisión posterior (PIR)
- **Ruta:** `/projects` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto activo y revisión posterior obligatoria al cierre de proyectos activada en la empresa.
- **Pasos:**
  1. Cambiar el estado del proyecto a «Completado» (o «Cerrado»).
  2. Abrir la ficha del proyecto y su pestaña «PIR».
- **Esperado:**
  - Se programa la PIR del proyecto y aparece en la pestaña «PIR» con su código.
  - Volver a cambiar entre «Completado» y «Cerrado» no programa otra.
  - Queda una entrada en la cadena de auditoría con el cambio de estado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-098 · Un PM no edita el proyecto de otro PM
- **Ruta:** `/projects` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Proyecto cuyo jefe de proyecto es `carlos.ruiz` y que Ana puede ver.
- **Pasos:**
  1. Como `ana.torres` cambiar el estado de ese proyecto desde la tarjeta y probar «Editar» → «Guardar cambios».
  2. Repetir como `admin`.
- **Esperado:**
  - Para Ana el servidor responde con «Solo puedes editar tus proyectos», se avisa del error y el estado y los datos no cambian.
  - Para `admin` los cambios se guardan.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-010 · Archivar un proyecto
- **Ruta:** `/projects` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto completado de Ana.
- **Pasos:**
  1. Cambiar el estado a «Archivado» desde la tarjeta.
  2. Filtrar por «Archivado» en el filtro de estado.
  3. Quitar el filtro de estado.
- **Esperado:**
  - Al filtrar por «Archivado» sale el proyecto con ese estado; sin filtro sigue saliendo mientras no supere el plazo de archivo por antigüedad (ver el filtro «Archivado» de la cabecera).
  - Queda auditado el cambio de estado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-099 · Vista Gantt de la cartera y por proyecto
- **Ruta:** `/projects` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyectos con fechas y tareas.
- **Pasos:**
  1. Pulsar el icono «Gantt» del selector «Vista».
  2. Con «Cartera (todos)» revisar las barras de proyectos.
  3. Pulsar «Por proyecto» sin elegir proyecto y después elegir uno en «Proyecto» («Selecciona un proyecto...»).
- **Esperado:**
  - «Cartera (todos)» dibuja una barra por proyecto filtrado con su avance.
  - «Por proyecto» sin elegir muestra «Selecciona un proyecto para ver su Gantt»; al elegirlo se dibujan sus tareas con dependencias.
  - Los filtros de búsqueda, estado y tipo siguen afectando a los proyectos de la lista del selector.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-011 · Plantillas de proyecto: ver y crear un proyecto desde una plantilla
- **Ruta:** `/projects` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Rol pm; al menos una plantilla de la empresa (la demo trae alguna) o creada con «Guardar como plantilla».
- **Pasos:**
  1. Pulsar el icono «Plantillas» del selector «Vista».
  2. Leer una tarjeta: nombre, descripción, «{n} semanas», «{n} h estimadas», «{n} fases» y las tres primeras fases con «{n} sem. · {n} tareas».
  3. Pulsar «▶ Crear proyecto desde esta plantilla».
  4. En «Crear proyecto: {nombre}» comprobar el nombre sugerido («{plantilla} — {año}»), elegir «Cliente», «Fecha de inicio», «Presupuesto» y «Jefe de proyecto» y pulsar «Crear proyecto».
- **Esperado:**
  - El modal avisa de cuántas fases y aproximadamente cuántas tareas creará.
  - Aparece el aviso «Proyecto creado: {código} — {nombre} · {n} fases · {n} tareas» y el proyecto sale en la lista, con las fases y tareas de la plantilla y sin datos económicos reales de otros proyectos.
  - Si la plantilla tiene más de tres fases se lee «+{n} fases más».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-100 · Plantillas: crear una plantilla nueva y estado vacío
- **Ruta:** `/projects` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Vista «Plantillas»; para el vacío, una empresa sin plantillas.
- **Pasos:**
  1. Pulsar «Nueva plantilla».
  2. Dejar el nombre vacío y comprobar el botón «Crear plantilla».
  3. Rellenar «Nombre *», «Descripción», «Tipo», «Semanas estimadas» y «Horas estimadas» y pulsar «Crear plantilla».
  4. Abrir «Crear proyecto desde esta plantilla» con el nombre vacío.
- **Esperado:**
  - Con el nombre vacío «Crear plantilla» (y «Crear proyecto» en el modal de instanciar) están desactivados.
  - La plantilla creada sale en la lista con su primera fase y tarea iniciales («Fase 1», «Tarea inicial»).
  - Sin plantillas se lee «Sin plantillas» con «Crea una plantilla para reutilizar fases y tareas».
  - Queda una entrada en la cadena de auditoría con la acción y el usuario.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-012 · El empleado no crea proyectos
- **Ruta:** `/projects` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Abrir «Proyectos» y buscar el botón «Nuevo proyecto» (y, con la lista vacía, «Crear proyecto»).
  2. En una tarjeta cambiar el estado o pulsar «Editar» y guardar.
  3. En la vista «Plantillas» pulsar «Nueva plantilla» y guardar.
- **Esperado:**
  - El empleado ve la lista de los proyectos en los que participa y no ve «Nuevo proyecto».
  - Los controles de estado y «Editar» de las tarjetas están disponibles, pero al guardar el servidor responde 403 y se muestra un aviso de error; los datos no cambian.
  - «Nueva plantilla» y «Crear proyecto desde esta plantilla» fallan con aviso de error; no se crea nada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-013 · El proyecto de otra persona no se ve
- **Ruta:** `/projects` · **Rol:** employee (marta.gil) · **Tipo:** seguridad
- **Precondición:** Proyecto en el que Marta no participa.
- **Pasos:**
  1. Abrir «Proyectos» y comprobar que no está.
  2. Escribir directamente la dirección de la ficha del proyecto ajeno.
- **Esperado:**
  - El proyecto no sale en tarjetas, lista, Gantt ni búsqueda.
  - La dirección directa se rechaza con 403 o 404 («Proyecto no encontrado») y no se muestran datos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-101 · Subcontratado: solo su proyecto y sin datos de contacto
- **Ruta:** `/projects` · **Rol:** subcontractor (crear con UAT-ROL-001) · **Tipo:** seguridad
- **Precondición:** Usuario `subcontractor` creado y asignado a un proyecto como miembro.
- **Pasos:**
  1. Abrir «Proyectos».
  2. Abrir la ventana del proyecto y su pestaña «Equipo».
  3. Buscar la pestaña «Documentos» en la ventana del proyecto.
- **Esperado:**
  - Solo ve los proyectos a los que está asignado.
  - En «Equipo» ve los nombres y el rol, pero no los correos ni la dedicación (%) de las personas.
  - La pestaña «Documentos» no existe para él.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-102 · Ventana del proyecto: información y fases
- **Ruta:** `/projects` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Proyecto de Luis con fases, tareas y presupuesto.
- **Pasos:**
  1. Pulsar el nombre (o el avance) de una tarjeta, o el nombre en la lista.
  2. Leer la pestaña «Información» (código, PM, cliente, departamento, inicio, fin planif., progreso, tareas, equipo, presupuesto y gastado).
  3. Abrir la pestaña «Fases».
  4. Pulsar «Cerrar» y volver a abrirla con el enlace «Ver» de la tarjeta.
- **Esperado:**
  - La ventana muestra el nombre del proyecto y las insignias de estado, riesgo y tipo.
  - «Tareas» muestra «{hechas} / {total} completadas» (o «—» sin tareas) y «Equipo» «1 persona» o «{n} personas».
  - «Fases» lista cada fase con sus fechas y estado; sin fases se lee «No hay fases definidas en este proyecto».
  - «Ver» abre la ficha completa del proyecto (`/projects/:id`); «Editar proyecto» solo funciona si el rol puede editar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-016 · Equipo: añadir y quitar miembros
- **Ruta:** `/projects` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto editable de Ana y una persona (`diego.mora`) que aún no está en él.
- **Pasos:**
  1. Abrir la ventana del proyecto y su pestaña «Equipo».
  2. Pulsar «Añadir miembro», elegir la persona en «PERSONA *», el «ROL» (p. ej. «Desarrollador») y «% DEDIC.» 50 y pulsar «Confirmar asignación».
  3. Pulsar la «×» («Quitar del equipo») de otro miembro y confirmar «¿Eliminar a {nombre} del equipo?».
  4. Entrar como la persona añadida y como la quitada y abrir «Proyectos».
- **Esperado:**
  - El equipo se actualiza (la pestaña pasa a «Equipo ({n})»), la persona añadida ya no sale en el desplegable de personas y se ve con su rol y 50 %.
  - La persona añadida ve el proyecto en «Proyectos»; la quitada deja de verlo.
  - Los roles disponibles son «Responsable técnico», «Desarrollador», «Diseñador», «Calidad (QA)», «Analista», «DevOps», «Parte interesada» y «Otro».
  - Sin miembros se lee «Todavía no hay miembros asignados».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-103 · Equipo: validaciones y acceso
- **Ruta:** `/projects` · **Rol:** pm (ana.torres) y employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Formulario «Añadir miembro» abierto.
- **Pasos:**
  1. Pulsar «Confirmar asignación» sin elegir persona.
  2. Elegir persona y poner «% DEDIC.» en 0 y en 150.
  3. Como `luis.vega` intentar añadir o quitar un miembro.
- **Esperado:**
  - Se señalan «La persona es obligatoria» y «La dedicación debe estar entre 1% y 100%»; no se añade nada.
  - Para Luis el servidor responde 403 con aviso de error y el equipo no cambia.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-104 · Documentos del proyecto desde su ventana
- **Ruta:** `/projects` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con documentos enlazados y una persona sin permiso sobre alguno.
- **Pasos:**
  1. Abrir la ventana del proyecto y su pestaña «Documentos».
  2. Entrar como `subcontractor` (UAT-ROL-001) y buscar la pestaña.
- **Esperado:**
  - Se ven los documentos enlazados al proyecto y solo los que Ana puede leer; el explorador funciona como en «Documentos».
  - La pestaña no existe para quien no tiene acceso a documentos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-021 · Solicitudes de funcionalidad
- **Ruta:** `/projects` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Un cliente pidió una funcionalidad desde su portal para el proyecto.
- **Pasos:**
  1. Abrir la ventana del proyecto y la pestaña «Solicitudes ({n})».
  2. Pulsar «Responder» en una solicitud nueva, rellenar «Coste estimado», «Horas estimadas», «Semanas entrega» y «Mensaje al cliente», elegir el estado («Estimada», «Rechazar», «En desarrollo» o «Completada») y pulsar «Guardar respuesta».
  3. Entrar en el portal de clientes y abrir la solicitud.
- **Esperado:**
  - Cada solicitud muestra código, estado («Nueva», «Revisando», «Estimada», «Aprobada», «Rechazada», «En desarrollo», «Completada»), prioridad, título, descripción, «Justificación:» y, si el cliente decidió, «Cliente aprobó» o «Cliente rechazó».
  - Tras guardar, la solicitud muestra las estimaciones y la respuesta y cambia de estado; el cliente lo ve en su portal.
  - Solo se puede responder a las solicitudes en estado «Nueva», «Revisando» o «Estimada».
  - Sin solicitudes se lee «No hay solicitudes de funcionalidad para este proyecto».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-105 · Proyectos en inglés y chino
- **Ruta:** `/projects` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Idioma cambiado desde el perfil.
- **Pasos:**
  1. Recorrer «Proyectos» en inglés y en chino: cabecera, vistas, filtros, tarjetas, lista, formulario, plantillas y la ventana del proyecto con sus cuatro pestañas.
- **Esperado:**
  - No quedan textos en español ni claves sin traducir; las fechas y los importes siguen el formato regional.
- **Resultado:** ☐ OK ☐ KO — notas:

## Ficha de proyecto: cabecera, resumen y edición (`/projects/:id`)

La dirección de un proyecto concreto lleva su identificador interno; en pantalla se ve siempre código y nombre.

### UAT-PRY-014 · Abrir la ficha y recorrer las pestañas
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto activo de Ana.
- **Pasos:**
  1. Abrir un proyecto con «Ver» desde «Proyectos» (o desde el nombre de la tarjeta y «Ver» en su ventana).
  2. Leer la cabecera: ruta «Proyectos» › código, nombre, estado, «Riesgo …», cliente y «PM: …».
  3. Recorrer las pestañas Resumen, Tareas, Gantt, Sprints, Presupuesto y finanzas, Valor ganado, Hitos y facturación, Equipo, Riesgos, RACI, UAT, IA, Documentos, Lecciones, PIR y Recursos técnicos.
  4. Pulsar «Proyectos» de la ruta de navegación.
- **Esperado:**
  - Cada pestaña carga sin error con los datos del proyecto; el título muestra el nombre y la ruta el código.
  - «Proyectos» devuelve a la lista.
  - En ningún sitio se ve un UUID, un identificador interno ni un nombre técnico.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-015 · Resumen del proyecto
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con tareas, presupuesto y descripción.
- **Pasos:**
  1. Leer la pestaña «Resumen».
  2. Comparar con «Proyectos» (avance, presupuesto) y con «Presupuesto y finanzas».
- **Esperado:**
  - «Progreso del proyecto» muestra el porcentaje y su barra; la cuadrícula muestra Tipo (con nombre del catálogo), PM, Cliente, Departamento, Inicio, Fin previsto, Presupuesto y Equipo («{n} personas»); los datos vacíos no se muestran.
  - «Ejecución de presupuesto» muestra el porcentaje consumido con el color del nivel de la empresa y «Total: {importe}».
  - «Descripción» muestra el texto del proyecto.
  - Las cifras cuadran con la lista de proyectos y con las demás pestañas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-106 · Accesos rápidos de la cabecera y del resumen
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Ficha abierta.
- **Pasos:**
  1. En la pestaña «Resumen» pulsar «Ver Gantt» y volver.
  2. Pulsar «Ver tareas completas» y volver.
  3. Pulsar en la cabecera «Tareas», «Gantt» y «Analizar contrato IA» (volviendo cada vez).
- **Esperado:**
  - «Ver Gantt» y «Gantt» abren la pantalla Gantt con ese proyecto elegido; «Ver tareas completas» y «Tareas» abren «Tareas» filtradas por ese proyecto.
  - «Analizar contrato IA» abre la pantalla de análisis de contratos con el proyecto preseleccionado (ver el caso de análisis de contrato).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-018 · Editar el proyecto
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto de Ana.
- **Pasos:**
  1. En «Resumen» pulsar «Editar».
  2. Cambiar «Nombre del proyecto», «Estado», «Fecha fin prevista», «Presupuesto (€)» y «Descripción».
  3. Pulsar «Guardar cambios».
- **Esperado:**
  - Aparece «Proyecto actualizado», el formulario se cierra y la cabecera y el resumen muestran los datos nuevos (también en «Proyectos»).
  - El formulario es el mismo que en «Proyectos»: incluye jefe de proyecto, «Horas presupuestadas», tarifa, «Etiquetas» y «Fin real».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-107 · Editar: nombre obligatorio, cancelar y errores
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) y employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Formulario de edición abierto; para el error, una persona sin permiso de edición (`luis.vega` miembro del proyecto).
- **Pasos:**
  1. Borrar el «Nombre del proyecto» y mirar el botón «Guardar cambios».
  2. Cambiar un dato y pulsar «Cancelar».
  3. Como `luis.vega` pulsar «Editar», cambiar un dato y «Guardar cambios».
- **Esperado:**
  - Con el nombre vacío (o solo espacios) «Guardar cambios» está desactivado.
  - «Cancelar» cierra sin guardar y deja los datos originales.
  - Para Luis el servidor rechaza el cambio (403) y se lee «Error al guardar cambios»; los datos no cambian.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-019 · Analizar un contrato con IA
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** IA configurada en la empresa y un contrato disponible.
- **Pasos:**
  1. En la cabecera de la ficha pulsar «Analizar contrato IA».
  2. En la pantalla de análisis de contratos comprobar que el proyecto viene elegido y lanzar el análisis.
- **Esperado:**
  - Se abre el análisis de contratos con el proyecto de la ficha ya seleccionado; se proponen datos del contrato para revisar antes de aplicarlos y nada se guarda sin confirmar.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-108 · Analizar contrato: sin permiso de IA
- **Ruta:** `/projects/:id` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Luis es miembro del proyecto.
- **Pasos:**
  1. En la cabecera de la ficha pulsar «Analizar contrato IA».
- **Esperado:**
  - La pantalla de análisis de contratos no está disponible para el empleado: se muestra el acceso prohibido (403) y no se cargan datos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-109 · Guardar el proyecto como plantilla
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con fases, tareas, dependencias, roles y documentos.
- **Pasos:**
  1. Pulsar «Guardar como plantilla» (pasar el cursor para leer «Crea una plantilla con fases, tareas, dependencias, roles, riesgos, entregables y documentos»).
  2. Abrir «Proyectos» → vista «Plantillas».
- **Esperado:**
  - Aparece «Plantilla «{nombre}» creada con {n} tareas».
  - La plantilla sale en la vista «Plantillas» con su estructura y no arrastra importes ni horas imputadas reales.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-110 · Guardar como plantilla: solo quien gestiona proyectos
- **Ruta:** `/projects/:id` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Luis es miembro del proyecto.
- **Pasos:**
  1. Abrir la ficha como `luis.vega` y buscar «Guardar como plantilla».
- **Esperado:**
  - El botón no aparece (la API de plantillas desde proyecto responde 403 a quien no gestiona proyectos).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-111 · Nivel de clasificación del proyecto
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) y employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Niveles de clasificación de la información activos en la empresa.
- **Pasos:**
  1. Como `ana.torres` abrir la ficha, localizar la marca de clasificación de la cabecera y abrir «Cambiar la clasificación».
  2. Elegir un nivel por su nombre y después «Por defecto de la empresa».
  3. Como `luis.vega` abrir la misma ficha.
- **Esperado:**
  - Aparece «Clasificación guardada» y la marca cambia de nivel (se muestra el nombre del nivel, nunca una clave técnica).
  - Luis ve la marca pero no el selector.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-017 · Pestañas financieras ocultas al empleado
- **Ruta:** `/projects/:id` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Luis es miembro del proyecto.
- **Pasos:**
  1. Abrir la ficha del proyecto como `luis.vega` y leer la barra de pestañas.
  2. Probar a abrir `/profitability` desde la barra de direcciones.
- **Esperado:**
  - Existen Resumen, Tareas, Gantt, Sprints, Equipo, Riesgos, RACI, UAT, IA, Documentos, Lecciones, PIR y Recursos técnicos, pero no «Presupuesto y finanzas», «Valor ganado» ni «Hitos y facturación».
  - La API financiera del proyecto responde 403 al empleado.
  - «Guardar como plantilla» tampoco aparece.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-112 · Proyecto inexistente o sin acceso
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Dirección de un proyecto borrado o inventada.
- **Pasos:**
  1. Escribir la dirección de una ficha que no existe.
- **Esperado:**
  - Se lee «Proyecto no encontrado» sin trazas técnicas ni datos de otros proyectos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-113 · Ficha de proyecto en inglés y chino
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Idioma cambiado desde el perfil.
- **Pasos:**
  1. Recorrer la cabecera y todas las pestañas en inglés y en chino.
- **Esperado:**
  - No quedan textos en español ni claves sin traducir (pestañas, botones, avisos, estados vacíos); las fechas e importes siguen el formato regional.
- **Resultado:** ☐ OK ☐ KO — notas:

## Ficha de proyecto: tareas, Gantt, planificación, sprints, RACI, UAT e IA (`/projects/:id`)

### UAT-PRY-022 · Tareas del proyecto: tabla editable
- **Ruta:** `/projects/:id` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Proyecto de Luis con tareas.
- **Pasos:**
  1. Abrir la pestaña «Tareas» (vista «Tabla» por defecto).
  2. Leer las columnas: Tarea (código y título), Estado, Persona, Prioridad, Horas, Avance %, Inicio, Fin y Holgura.
  3. Pulsar una celda de «Estado» (o enfocarla y pulsar Intro o F2), elegir otro estado y confirmar.
  4. Editar «Horas» con un valor mayor que cero y «Avance %» con 40.
  5. Abrir «Columnas», desmarcar «Prioridad» y «Holgura».
  6. Elegir un «Estado» y una «Persona» en los filtros de la barra.
- **Esperado:**
  - Solo se listan las tareas del proyecto; los estados son «Backlog», «Por hacer», «En curso», «Bloqueada», «En revisión» y «Hecha» y las prioridades «Crítica», «Alta», «Media» y «Baja».
  - Cada celda se edita en el sitio y el cambio se ve al momento y en «Tareas»; la columna Tarea marca «crítica» cuando lo es.
  - Un avance fuera de 0–100 o unas horas a cero o vacías no se aplican (la celda vuelve a su valor).
  - Las columnas ocultas desaparecen de la tabla; los filtros de «Estado» («Todos los estados») y «Persona» («Todas las personas») reducen las filas; sin coincidencias se lee «Ninguna tarea cumple los filtros.»
  - Sin tareas en el proyecto se lee «No hay tareas».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-114 · Tareas del proyecto: sin permiso de edición
- **Ruta:** `/projects/:id` · **Rol:** subcontractor (crear con UAT-ROL-001) y hr (rrhh@example.com) · **Tipo:** seguridad
- **Precondición:** Persona `subcontractor` asignada al proyecto; RRHH con acceso a proyectos.
- **Pasos:**
  1. Abrir la ficha y la pestaña «Tareas» con cada rol.
  2. Pulsar una celda de «Estado».
- **Esperado:**
  - Las celdas son de solo lectura (no se abre el editor) para quien no tiene permiso de editar tareas en las vistas de trabajo.
  - Si se fuerza la edición por la API responde 403.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-115 · Tareas del proyecto: línea temporal y calendario
- **Ruta:** `/projects/:id` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Tareas con fechas de inicio y fin y una línea base vigente.
- **Pasos:**
  1. En «Tareas» elegir «Línea temporal» del selector «Vistas».
  2. Elegir «Calendario» y pulsar «Mes anterior» y «Mes siguiente».
  3. Repetir con un proyecto cuyas tareas no tienen fechas.
- **Esperado:**
  - La línea temporal dibuja una barra por tarea con sus fechas de inicio y fin (y la línea base si existe, con la etiqueta «Línea base»); las tareas sin fechas no salen.
  - El calendario muestra cada tarea en los días entre su inicio y su fin, marca el día de hoy y cambia de mes con los botones.
  - Sin fechas la línea temporal lee «Ninguna tarea tiene fechas de inicio y fin».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-116 · Tareas del proyecto: carga por persona
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Tareas estimadas repartidas entre varias personas, alguna con ausencia aprobada.
- **Pasos:**
  1. En «Tareas» elegir «Carga por persona» (modo «Semanas»).
  2. Leer una celda con el cursor (detalle) y la leyenda.
  3. Elegir «Horario» en «Ver la carga por».
- **Esperado:**
  - Cada persona tiene una fila y cada semana un porcentaje con color: «Carga correcta», «Por debajo de su jornada» o «Sobrecarga»; el detalle dice «{h} h de {c} h ({p} h de este proyecto)».
  - «Horario» muestra el turno o la jornada de cada persona por día, con ausencias aprobadas.
  - Sin carga se lee «No hay carga que mostrar».
  - Los filtros de «Estado» y «Persona» no aparecen en esta vista.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-117 · Tareas del proyecto: vistas guardadas
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Pestaña «Tareas» con un filtro y columnas elegidas.
- **Pasos:**
  1. Pulsar «Guardar vista», escribir un nombre en «Nombre de la vista» y aceptar (probar también a aceptar sin nombre).
  2. Cambiar los filtros y elegir la vista en «Vistas guardadas».
  3. Pulsar «Borrar» y confirmar «¿Borrar esta vista guardada?».
- **Esperado:**
  - Sin nombre no se guarda; con él aparece «Vista guardada» y queda elegida en «Vistas guardadas» (con «compartida» si lo es).
  - Elegirla restaura el tipo de vista, las columnas y los filtros.
  - Al borrar desaparece de la lista.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-023 · Auto-planificar tareas
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con tareas sin fecha de inicio o de vencimiento.
- **Pasos:**
  1. Pulsar «Auto-planificar» en la cabecera (leer «Sugerir fechas para tareas sin planificar usando IA»).
  2. En «Auto-planificar tareas sin fecha» revisar la lista: casilla, «Tarea y motivo», «Inicio» y «Vencimiento».
  3. Cambiar «Máx. tareas a planificar:» y pulsar «Regenerar».
  4. Desmarcar alguna tarea, editar una fecha y pulsar «Aplicar {n} seleccionadas».
- **Esperado:**
  - El modal indica «Proyecto: {nombre}» y cuántas tareas están «sin planificar»; mientras calcula se lee «Calculando el plan con el horario, la carga y las dependencias de cada persona…».
  - Cada sugerencia explica su motivo (p. ej. «{h} h estimadas», «{persona}, en {n} días con hueco en su horario», «espera a que acabe su predecesora») y las que no caben salen con «No hay hueco en el horizonte de planificación para {h} h».
  - Se aplican solo las marcadas y con las fechas editadas; aparece «Aplicadas {n} tareas. Las fechas se han guardado.»
  - Sin tareas sin fecha se lee «No hay tareas sin fecha para planificar. Todo está al día.»
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-118 · Auto-planificar: nada seleccionado y error
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Modal «Auto-planificar tareas sin fecha» con sugerencias; corte momentáneo de la conexión para el error.
- **Pasos:**
  1. Desmarcar todas con «Seleccionar/Deseleccionar todas» y mirar el botón de aplicar.
  2. Con la conexión cortada pulsar «Regenerar» o «Aplicar».
  3. Cerrar el modal con cambios sin aplicar.
- **Esperado:**
  - Con cero seleccionadas el botón de aplicar está desactivado y el contador dice «0 de {total} seleccionadas».
  - El error se lee en el propio modal («Error al generar sugerencias» o «Error al aplicar fechas») con «Reintenta cuando el error se resuelva.» y no se cambia ninguna fecha.
  - Al cerrar con cambios pendientes se pide confirmación.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-027 · Gantt del proyecto
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con tareas con fechas, dependencias y una línea base.
- **Pasos:**
  1. Abrir la pestaña «Gantt» (no hay selector de proyecto: está fijado).
  2. Escribir en «Filtrar tareas...» y cambiar el zoom («Día», «Semana», «Mes», «Trimestre»).
  3. Pulsar «Línea base» para mostrar u ocultar la línea base.
  4. Arrastrar una barra a otras fechas; unir dos tareas arrastrando de una a otra.
- **Esperado:**
  - Se dibujan las tareas con sus dependencias (solo las de tipo «Planifica» son flechas) y las tareas sin fechas con las del plan (planificadas sin fijar).
  - Al arrastrar se lee «Fechas guardadas» y las fechas coinciden en «Tareas»; al unir dos tareas se lee «Dependencia creada» (fin → inicio).
  - Sin tareas se lee «Sin tareas» («Todavía no hay tareas en este proyecto.»).
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-119 · Gantt del proyecto: solo lectura para el empleado
- **Ruta:** `/projects/:id` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Luis es miembro del proyecto.
- **Pasos:**
  1. Abrir «Gantt» en la ficha.
  2. Intentar arrastrar una barra y unir dos tareas.
  3. Mirar los paneles bajo el Gantt.
- **Esperado:**
  - El Gantt se ve, pero las barras no se mueven ni se crean dependencias.
  - Los paneles muestran los datos sin botones de edición (sin «Replanificar», sin formulario de dependencias, sin «Congelar plan») y no existe el panel «Nivelación».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-120 · Gantt: panel «Camino crítico»
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con dependencias y un plazo definido.
- **Pasos:**
  1. Bajo el Gantt abrir el panel «Camino crítico».
  2. Leer «Fin previsto», «Plazo», «Tareas críticas» y la tabla (Tarea, Días, Inicio temprano, Fin temprano, Fin tardío, Holgura total, Holgura libre, Restricción).
  3. En una tarea elegir la restricción «No empezar antes de» con una fecha, y después «Lo antes posible».
  4. Pulsar «Replanificar».
- **Esperado:**
  - Se lee el calendario («Calendario: {días} · {h} h/día · {n} festivos en el plan»), el fin previsto en días laborables y el plazo con «{n} días laborables de margen» o «{n} días laborables tarde» (en rojo).
  - La restricción guardada muestra «Restricción guardada» y el plan se recalcula.
  - «Replanificar» mueve las tareas pendientes a sus fechas tempranas y avisa «Plan aplicado: {n} tareas movidas».
  - Si hay un ciclo de dependencias se lee el aviso «Hay {n} tareas en un ciclo de dependencias…» y esas tareas salen con «en ciclo».
  - Sin tareas se lee «No hay tareas» («Crea tareas con fechas o estimación para calcular el camino crítico.»).
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-121 · Gantt: panel «Dependencias»
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con varias tareas.
- **Pasos:**
  1. Abrir el panel «Dependencias».
  2. Elegir «Predecesora», el vínculo («Planifica», «Relacionada», «Duplica» o «Clonada de»), el «Tipo» («Fin → inicio», «Inicio → inicio», «Fin → fin», «Inicio → fin»), el «Desfase (días)» y la «Sucesora» y pulsar «Añadir dependencia».
  3. Cambiar el tipo y el desfase de una fila y pulsar «Borrar» confirmando «¿Borrar esta dependencia entre tareas?».
- **Esperado:**
  - Sin predecesora o sin sucesora «Añadir dependencia» está desactivado; la sucesora no ofrece la misma tarea que la predecesora.
  - Aparece «Dependencia creada» y la fila nueva con sus datos; el tipo y el desfase solo se editan en los vínculos «Planifica».
  - Al borrar desaparece y el Gantt y el camino crítico se actualizan.
  - Sin dependencias se lee «Sin dependencias».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-122 · Gantt: panel «Líneas base»
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con tareas planificadas; para el acceso, un rol de gestión (admin, pm, team_lead o hr).
- **Pasos:**
  1. Abrir «Líneas base», escribir «Nombre de la línea base», marcar «Hacerla vigente» y pulsar «Congelar plan».
  2. Cambiar fechas de algunas tareas y congelar una segunda línea base sin marcar «Hacerla vigente».
  3. Pulsar «Comparar» en la primera y elegir «Contra» la segunda y «El plan de hoy».
  4. Pulsar «Usar como vigente» en la segunda y «Borrar» en la primera confirmando.
- **Esperado:**
  - Aparece «Línea base congelada»; la tabla muestra nombre, fecha, tareas, horas y «Vigente» en la actual.
  - La comparación muestra «{n} comparadas», «{n} retrasadas», «{n} adelantadas», «Desvío medio {n} días», «{n} nuevas» y «{n} quitadas» y por tarea «Fin en la base», «Fin actual» y «Desvío (días)».
  - Se lee «Ahora es la línea base vigente» y «Línea base borrada»; la línea base vigente es la que usa el valor ganado y el botón «Línea base» del Gantt.
  - Sin líneas base se lee «Sin líneas base» («Congela el plan para medir desvíos y el valor ganado contra él.»).
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-123 · Gantt: panel «Nivelación»
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Una persona con más horas asignadas en una semana que su jornada y tareas no críticas con holgura.
- **Pasos:**
  1. Abrir «Nivelación» y leer «Sobrecarga actual», «Sobrecarga tras nivelar» y «Tareas a mover».
  2. Marcar dos movimientos y pulsar «Aplicar marcadas ({n})»; después «Aplicar todo».
- **Esperado:**
  - La tabla muestra, por tarea, la persona, las fechas «Antes» y «Después» y el «Retraso»; solo se retrasan tareas no críticas dentro de su holgura.
  - Se lee «Nivelación aplicada: {n} tareas movidas» y las cifras de sobrecarga se recalculan.
  - Sin sobrecarga se lee «Nadie está sobrecargado»; con sobrecarga pero sin holgura, «Hay sobrecarga, pero ninguna tarea puede moverse dentro de su holgura».
  - Las tareas sin horas estimadas no cuentan («{n} tareas sin horas no cuentan»).
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-124 · Sprints desde la ficha
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto ágil con tareas sin sprint.
- **Pasos:**
  1. Abrir la pestaña «Sprints» (sin selector de proyecto) y recorrer «Tablero», «Backlog» y «Velocidad».
  2. Pulsar «Nuevo sprint», rellenar «Nombre del sprint *» y «Objetivo del sprint», fechas y capacidad y pulsar «Crear sprint».
  3. Pulsar «Iniciar sprint», «Añadir tareas», elegir algunas y «Añadir al sprint».
- **Esperado:**
  - El sprint se crea en planificación, se inicia y muestra sus tareas en el tablero con puntos planificados y días restantes.
  - Lo hecho aquí se ve igual en la pantalla general «Sprints».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
  - El detalle completo (cierre con retrospectiva, fechas incoherentes) está en los casos de «Sprints».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-125 · RACI desde la ficha
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) y employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Proyecto con equipo.
- **Pasos:**
  1. Como `ana.torres` abrir la pestaña «RACI» y pulsar «Añadir entrada».
  2. Escribir «Nombre del elemento» y elegir Responsable (R), Aprobador (A), Consultado (C) e Informado (I).
  3. Como `luis.vega` abrir la misma pestaña e intentar añadir o borrar.
- **Esperado:**
  - La matriz del proyecto se actualiza con la entrada.
  - Sin entradas se lee «Sin entradas RACI» con «Añadir primera entrada».
  - Para Luis la matriz se ve; guardar o borrar entradas lo rechaza el servidor (403) con aviso de error.
  - Queda una entrada en la cadena de auditoría con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-126 · UAT desde la ficha
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con tareas.
- **Pasos:**
  1. Abrir la pestaña «UAT» (sin selector de proyecto).
  2. Pulsar «Nuevo caso», rellenar «Título *» y «Resultado esperado *» y «Crear caso UAT».
  3. Pulsar «Pasar» en el caso creado.
- **Esperado:**
  - El caso aparece en la lista del proyecto con su estado y las tarjetas de totales se actualizan; es el mismo caso que se ve en la pantalla «UAT — Aceptación de usuario» con ese proyecto.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
  - El detalle (validaciones, filtros, exportación) está en los casos de «UAT».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-127 · Pestaña IA: salud del proyecto y simulación
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) y employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Proyecto con tareas y progreso.
- **Pasos:**
  1. Abrir la pestaña «IA» y leer «Salud del proyecto», «Plazo», «Presupuesto», «Calidad» y «Velocidad».
  2. En «Simulación (¿y si…?)» poner «Retraso de todo (días)» 10, «Compresión del plazo (%)» 0 y «Refuerzo (horas/semana)» 8 y pulsar «Simular».
- **Esperado:**
  - La salud muestra una puntuación y su semáforo («En buen estado», «Con riesgo» o «Riesgo alto de retraso») y «{n} tareas vencidas».
  - La simulación muestra «Fin actual», «Fin simulado» (con «{n} días»; en rojo si se retrasa), «Diferencia de coste» y «Tareas en riesgo».
  - Nada se guarda al simular.
  - Como `luis.vega` la salud se ve, pero «Simular» lo rechaza el servidor (la simulación es para responsables) y se lee un aviso de error sin resultados.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-128 · Pestaña IA: estimación y persona sugerida
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) y employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Tareas abiertas (backlog, por hacer, en curso o bloqueadas); IA configurada.
- **Pasos:**
  1. En «Estimación y persona sugerida» pulsar «Estimar» en una tarea.
  2. Pulsar «Aceptar» en la estimación.
  3. Pulsar «Sugerir persona» en otra tarea y «Asignar».
  4. Repetir los pasos 1 y 3 como `luis.vega`.
- **Esperado:**
  - Cada tarea muestra «Ahora: {n} h» o «Sin horas estimadas»; la estimación indica «{n} h · confianza {c} %» y su razonamiento, la persona sugerida su porcentaje.
  - «Aceptar» y «Asignar» aplican el cambio a la tarea («Aplicado a la tarea») y quedan en «Tareas»; las sugerencias no se aplican solas.
  - Para Luis se pueden pedir sugerencias, pero no hay botones «Aceptar» ni «Asignar».
  - Sin tareas abiertas se lee «No hay tareas abiertas».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

## Ficha de proyecto: presupuesto, valor ganado e hitos (`/projects/:id`)

### UAT-PRY-024 · Presupuesto y finanzas
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con presupuesto, horas imputadas, gastos y algún presupuesto de ámbito proyecto.
- **Pasos:**
  1. Abrir «Presupuesto y finanzas».
  2. Leer «Ingreso», «Coste total» (y su desglose «Personal … · gastos … · subcontrata …»), «Margen» (con su porcentaje), «Presupuesto consumido», «Coste previsto al cierre» y «Margen previsto al cierre».
  3. Leer «Presupuestos del proyecto» y pulsar el icono «Abrir presupuesto» de uno.
- **Esperado:**
  - Las cifras cuadran con las horas, los gastos y las tarifas del proyecto y con la pantalla de rentabilidad.
  - «Margen» sale en rojo si es negativo y «Presupuesto consumido» en aviso por encima del 90 %; sin presupuesto el subtítulo es «Sin presupuesto».
  - Cada presupuesto muestra nombre, año, estado («Borrador», «Enviado», «Aprobado», «Rechazado», «Sustituido») e importe y su enlace abre ese presupuesto en «Presupuestos».
  - Sin presupuestos se lee «Este proyecto no tiene presupuestos.» con «Ir a presupuestos».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-129 · Finanzas del proyecto: sin acceso
- **Ruta:** `/projects/:id` · **Rol:** employee (luis.vega) y team_lead (crear con UAT-ROL-001) · **Tipo:** seguridad
- **Precondición:** Ambos son miembros del proyecto.
- **Pasos:**
  1. Abrir la ficha y buscar las pestañas «Presupuesto y finanzas», «Valor ganado» e «Hitos y facturación».
- **Esperado:**
  - Las tres pestañas no existen para ninguno de los dos (solo dirección y jefes de proyecto las ven); si se fuerza la llamada a la API, responde 403.
  - Si alguien con la pestaña abierta pierde el permiso, se lee «Sin acceso a las finanzas del proyecto» sin trazas técnicas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-025 · Valor ganado
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con plan, línea base vigente y avance.
- **Pasos:**
  1. Abrir «Valor ganado».
  2. Leer «Presupuesto (BAC)», «Valor planificado (PV)» (con «{n} % planificado»), «Valor ganado (EV)» (con «{n} % de avance»), «Coste real (AC)», «CPI», «SPI», «Coste al cierre (EAC)» (con «Desviación al cierre») y «TCPI».
  3. Mirar la «Curva S» y la leyenda.
- **Esperado:**
  - Los índices salen con dos decimales (o «—» si no se pueden calcular); CPI o SPI por debajo de 1 salen en rojo y la desviación al cierre negativa en aviso.
  - La curva S dibuja «PV previsto», «PV», «EV» y «AC» con fechas e importes en el formato regional.
  - Sin línea base vigente se lee el aviso «Sin línea base vigente: el valor planificado sale de las fechas de hoy. Congela una línea base para medir contra ella.»
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-130 · Curva S: guardar el punto de hoy
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Pestaña «Valor ganado» abierta.
- **Pasos:**
  1. Pulsar «Guardar punto de hoy».
  2. Pulsarlo otra vez el mismo día.
- **Esperado:**
  - Aparece «Punto de la curva guardado» y la curva incorpora el punto de hoy sin duplicarlo al repetir.
  - Sin puntos todavía se lee «Aún no hay puntos: el worker guarda uno cada día.»
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-026 · Hitos y facturación: crear un hito
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con importe de contrato indicado.
- **Pasos:**
  1. Abrir «Hitos y facturación» y pulsar «Nuevo hito».
  2. Rellenar «Nombre *», «Fecha límite», «Importe a facturar» (o «O % del contrato»), «Descripción» y, si procede, la marca de puesta en marcha (go-live).
  3. Pulsar «Crear hito».
  4. Pulsar «Documentos» en la tarjeta del hito.
- **Esperado:**
  - Aparece «Hito creado» y la tarjeta muestra estado, fecha, importe (o «{n}% del contrato») y proyecto; el hito go-live lleva su insignia.
  - Sin nombre «Crear hito» está desactivado y los errores del servidor salen junto a su campo.
  - «Documentos» abre la ficha del hito con sus documentos.
  - Sin hitos se lee «Sin hitos» con «Nuevo hito».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-131 · Hitos y facturación: del cumplimiento a la factura
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Hito pendiente con importe.
- **Pasos:**
  1. Pulsar «Marcar completado».
  2. Pulsar «Desmarcar» y volver a «Marcar completado».
  3. Pulsar «Solicitar aprobación».
  4. Pulsar «Aprobar».
  5. Pulsar «Generar factura».
- **Esperado:**
  - Cada paso muestra «Acción completada» y cambia el estado del hito (Pendiente, Completado, Esperando aprobación, Aprobado, Facturado) y sus botones.
  - Con la factura generada la tarjeta muestra «Factura generada» y la factura existe en «Facturas» con el importe del hito.
  - Cada paso queda en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-132 · Hitos y facturación: rechazar un hito
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Hito en «Esperando aprobación».
- **Pasos:**
  1. Pulsar «Rechazar» y mirar «Confirmar rechazo» sin escribir nada.
  2. Escribir un «Motivo del rechazo *» y pulsar «Confirmar rechazo».
  3. Pulsar «Volver a completar».
- **Esperado:**
  - Sin motivo «Confirmar rechazo» está desactivado.
  - Con motivo el hito queda rechazado y la tarjeta muestra «Rechazado: {motivo}».
  - «Volver a completar» lo devuelve a completado y puede pedirse aprobación de nuevo.
  - Queda una entrada en la cadena de auditoría con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

## Ficha de proyecto: equipo, riesgos, documentos, lecciones, PIR y recursos técnicos (`/projects/:id`)

### UAT-PRY-133 · Equipo del proyecto en la ficha
- **Ruta:** `/projects/:id` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Proyecto con equipo; otro sin miembros.
- **Pasos:**
  1. Abrir la pestaña «Equipo».
  2. Abrir la pestaña «Equipo» de un proyecto sin miembros.
- **Esperado:**
  - Cada miembro muestra su inicial, nombre (con la marca de empresa externa si lo es), su rol y su dedicación (%); para Luis la pestaña es de solo lectura (gestionarlo: UAT-PRY-346).
  - Sin miembros se lee «Sin miembros asignados» con el enlace «Gestionar recursos →».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-134 · Riesgos del proyecto en la ficha
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con riesgos registrados; otro sin ninguno.
- **Pasos:**
  1. Abrir la pestaña «Riesgos».
  2. Abrir la de un proyecto sin riesgos y pulsar «Ver gestión de riesgos →».
- **Esperado:**
  - Cada riesgo muestra su título, su descripción, su impacto (con color) y su estado, y abre su ficha (UAT-PRY-347).
  - Sin riesgos se lee «Sin riesgos registrados» y el enlace abre «Riesgos» (solo para quien tiene acceso a esa pantalla; para el empleado lleva a acceso prohibido).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-020 · Documentos del proyecto
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con documentos enlazados, alguno que Ana no puede leer.
- **Pasos:**
  1. Abrir la pestaña «Documentos».
  2. Pulsar «Subir», elegir un fichero y completar la subida.
  3. Entrar como `subcontractor` (UAT-ROL-001) y buscar la pestaña.
- **Esperado:**
  - Se ven los documentos enlazados al proyecto (solo los que Ana puede leer) y el nuevo documento queda enlazado al proyecto y visible en «Documentos» general.
  - La pestaña no existe para quien no tiene acceso a documentos.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-135 · Lecciones del proyecto: registrar desde sus hechos
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto en estado «Completado» o «Cerrado» sin lecciones; otro en curso.
- **Pasos:**
  1. Abrir la pestaña «Lecciones» del proyecto cerrado.
  2. Leer «Lecciones que aplican», «Lecciones de este proyecto» y el aviso.
  3. Pulsar «Registrar lección», revisar «Hechos medidos» y la propuesta, completar «Título», «Qué pasó» y «Recomendación» si faltan y pulsar «Guardar borrador».
  4. Abrir la lección creada desde la lista.
- **Esperado:**
  - El proyecto cerrado sin lecciones muestra «El proyecto está cerrado y aún no tiene ninguna lección: regístrala desde sus hechos.» y el botón «Registrar lección» en primario; el proyecto en curso no muestra el aviso.
  - El formulario trae los hechos medidos del proyecto en un lateral y una propuesta («Propuesta de la IA sobre los hechos medidos: revísala antes de guardar» o «Borrador con los hechos medidos: completa la causa y la recomendación»).
  - Aparece «{código} creada» y la lección sale en «Lecciones de este proyecto» con su estado «Borrador» y también en «Lecciones aprendidas».
  - Sin lecciones se lee «Ninguna todavía.»
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-136 · Lecciones del proyecto: valorar una recomendación
- **Ruta:** `/projects/:id` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Lecciones validadas parecidas al proyecto (mismo cliente o tipo).
- **Pasos:**
  1. Abrir la pestaña «Lecciones».
  2. En «Lecciones que aplican» pulsar «Útil», después «Aplicada» y «No aplica» sobre una recomendación.
  3. Pulsar la frase de la recomendación.
- **Esperado:**
  - Cada recomendación muestra su frase, su código y los motivos del parecido; la valoración elegida queda marcada y aparece «Anotado: cuenta para medir si las lecciones sirven».
  - Pulsar la frase abre la ficha de la lección.
  - La valoración cuenta en «Indicadores» de «Lecciones aprendidas» («Recomendaciones que sirvieron»).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-137 · PIR del proyecto: programar una revisión
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) y employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Proyecto sin PIR; hito marcado go-live o proyecto cerrado (las obligatorias se programan solas).
- **Pasos:**
  1. Abrir la pestaña «PIR» y leer «Revisión posterior a la implantación (PIR)» y su ayuda.
  2. Pulsar «Programar PIR».
  3. Abrir la PIR creada desde la lista.
  4. Como `luis.vega` abrir la misma pestaña.
- **Esperado:**
  - Aparece «PIR {código} programada» y la ficha guiada de la revisión se abre.
  - La ayuda dice «Las PIR obligatorias se programan solas en la puesta en marcha (hito marcado como go-live) o en el cierre del proyecto.»
  - Luis ve las revisiones en las que participa pero no el botón «Programar PIR».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-028 · Recursos técnicos del proyecto
- **Ruta:** `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con una bolsa de licencias o un equipo asignado.
- **Pasos:**
  1. Abrir «Recursos técnicos» y cambiar el «Periodo».
  2. Leer «Coste imputado al proyecto», «Del equipo, imputado fuera», «Coste ocioso» y «Refacturable» y los bloques «Bolsa de {nombre}», «Asignado al proyecto», «Del equipo del proyecto» y «Coste por recurso».
  3. Pulsar «Asignar», elegir «Qué» (licencia o equipo) y «A quién» («Al proyecto» o «A una persona del equipo»), rellenar «Asientos» o «Devolver antes de» y «Motivo» y confirmar.
  4. Pulsar «Liberar» en una asignación.
- **Esperado:**
  - Los importes salen en la moneda de la empresa; las bolsas indican «{n} de {total} asientos repartidos».
  - Al asignar se lee «Asignado» o «Asignación pendiente de aprobación» y la asignación aparece; al liberar, «Asignación liberada».
  - Sin recursos se lee «Sin licencias ni equipos» («Asigna una bolsa de asientos o un equipo al proyecto o a su equipo.»).
  - Un periodo no válido se explica con el aviso del periodo, sin trazas técnicas.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-138 · Recursos técnicos: sin botón de asignar para el empleado
- **Ruta:** `/projects/:id` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Luis es miembro del proyecto.
- **Pasos:**
  1. Abrir «Recursos técnicos».
- **Esperado:**
  - Se ven los recursos del proyecto, pero no el botón «Asignar» (solo lo tiene quien gestiona la asignación) y los costes se muestran solo si el rol puede verlos; ninguna llamada devuelve datos de otros proyectos.
- **Resultado:** ☐ OK ☐ KO — notas:

## Lecciones aprendidas (`/lessons`)

### UAT-PRY-029 · Registrar una lección
- **Ruta:** `/lessons` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Abrir «Lecciones aprendidas» (pestaña «Lecciones») y pulsar «Nueva lección».
  2. Rellenar «Título», «Tipo» («Evitar» o «Repetir»), «Categoría» (Alcance, Planificación, Estimación, Técnica, Calidad, Comunicación, Cliente, Proveedor, Equipo, Seguridad, Operación o Coste), «Severidad» («Baja», «Media» o «Alta»), «Qué pasó», «Causa», «Impacto», «Recomendación» y «Etiquetas».
  3. Pulsar «Guardar borrador».
- **Esperado:**
  - Aparece «{código} creada» y se abre la ficha de la lección con su código y el estado «Borrador».
  - La lección sale en la lista con su código, título, categoría y estado.
  - Como es una lección escrita a mano, en lugar de hechos se lee «Sin hechos medidos (lección escrita a mano).»
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-139 · Lección: campos obligatorios y enviar directamente a revisión
- **Ruta:** `/lessons` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Formulario «Nueva lección» abierto.
- **Pasos:**
  1. Mirar «Guardar borrador» y «Enviar a revisión» con el formulario vacío.
  2. Rellenar solo «Título» y comprobar de nuevo; después «Qué pasó» y «Recomendación».
  3. Pulsar «Enviar a revisión».
- **Esperado:**
  - Los dos botones están desactivados mientras falte el título, «Qué pasó», la «Recomendación» o la categoría.
  - Con todo rellenado «Enviar a revisión» crea la lección directamente en estado «En revisión».
  - Un error del servidor sale como aviso, sin trazas técnicas, y el formulario conserva lo escrito.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-140 · Editar una lección
- **Ruta:** `/lessons` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Lección de Luis en «Borrador» o «En revisión»; otra ya «Validada».
- **Pasos:**
  1. Abrir la lección en borrador y pulsar «Editar».
  2. Cambiar la «Recomendación» y pulsar «Guardar borrador».
  3. Abrir la lección validada.
- **Esperado:**
  - El formulario se titula «{código} — Editar» con los datos actuales; al guardar aparece «{código} guardada» y la ficha muestra el cambio.
  - Si la lección está en borrador el formulario ofrece también «Enviar a revisión»; en revisión solo «Guardar borrador».
  - En la lección validada el autor no ve «Editar» (solo quien valida).
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-030 · Ciclo: enviar a revisión, validar, archivar y reactivar
- **Ruta:** `/lessons` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Lección en borrador; Ana es de los roles que validan (administración, jefe de proyecto o jefe de equipo por defecto).
- **Pasos:**
  1. Abrir la lección y pulsar «Enviar a revisión».
  2. Pulsar «Validar».
  3. Pulsar «Archivar».
  4. Elegir en el filtro de estado «Archivada» y abrir la lección; pulsar «Reactivar».
- **Esperado:**
  - Cada paso cambia el estado (Borrador, En revisión, Validada, Archivada) y la ficha muestra «Validada el {fecha}» al validar.
  - La lección archivada ya no sale con el filtro «Activas (sin archivadas)» y al reactivarla vuelve como «Validada».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha de cada paso.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-141 · Solo quien valida puede validar o archivar
- **Ruta:** `/lessons` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Lección de Luis en revisión.
- **Pasos:**
  1. Abrir la lección y mirar los botones de la ficha.
  2. Forzar la llamada de cambio de estado por la API con la sesión de Luis.
- **Esperado:**
  - Luis ve «Editar» pero no «Validar», «Archivar» ni «Reactivar»; la API rechaza el cambio de estado a «Validada» o «Archivada».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-031 · Pendientes de capturar
- **Ruta:** `/lessons` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyectos, problemas, incidentes graves o sprints cerrados recientemente sin lecciones.
- **Pasos:**
  1. Abrir «Pendientes de capturar» (la pestaña muestra el número de pendientes).
  2. Leer el texto de ayuda y una fila: origen («Proyecto», «Ticket», «Problema», «Incidente grave», «Sprint», «Incidente de seguridad» o «Revisión posterior (PIR)»), referencia, título y fecha de cierre.
- **Esperado:**
  - Se listan los proyectos, problemas, incidentes y sprints cerrados en el plazo configurado que aún no tienen lección; sin pendientes se lee «Nada pendiente» («Todo lo cerrado en la ventana configurada ya tiene su lección.»).
  - El texto no debe mostrar nombres técnicos de configuración (revisar que no aparezca LESSONS_PENDING_LOOKBACK_D…).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-142 · Capturar una lección desde un pendiente
- **Ruta:** `/lessons` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Un proyecto cerrado sin lecciones en «Pendientes de capturar».
- **Pasos:**
  1. Pulsar «Capturar lección» en su fila.
  2. Revisar la propuesta y los «Hechos medidos» laterales.
  3. Completar lo que falte y pulsar «Guardar borrador».
  4. Volver a «Pendientes de capturar».
- **Esperado:**
  - El formulario se abre con el origen en el subtítulo, una propuesta («Propuesta de la IA sobre los hechos medidos: revísala antes de guardar» si la IA está activa; si no, «Borrador con los hechos medidos: completa la causa y la recomendación» o el aviso del servidor) y los hechos medidos (etiqueta y valor) a un lado.
  - Si la IA falla la propuesta queda con los hechos y se puede completar a mano.
  - Tras guardar, el origen ya no sale en pendientes y el contador de la pestaña baja.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-032 · Acciones de mejora
- **Ruta:** `/lessons` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Lecciones con acciones de mejora abiertas, algunas asignadas a Ana.
- **Pasos:**
  1. Abrir «Acciones de mejora» (la pestaña muestra el número de abiertas).
  2. Marcar «Sólo las mías».
  3. Pulsar una acción para abrir su lección.
  4. En la ficha cambiar el estado de la acción entre «Abierta», «En curso», «Hecha» y «Descartada».
- **Esperado:**
  - Se ven las acciones abiertas con el código de la lección, la descripción, el estado y la fecha límite (en rojo si está vencida); «Sólo las mías» deja las de Ana.
  - Sin acciones se lee «No hay acciones de mejora abiertas».
  - Una acción «Hecha» o «Descartada» sale de la lista de abiertas.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-143 · Añadir una acción de mejora a una lección
- **Ruta:** `/lessons` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Lección abierta que Ana puede editar.
- **Pasos:**
  1. En «Acciones de mejora» de la ficha escribir una «Nueva acción de mejora» de menos de 3 caracteres y pulsar «Añadir» (o Intro).
  2. Escribirla completa, elegir «Responsable» y «Fecha límite» y pulsar «Añadir».
- **Esperado:**
  - Con menos de 3 caracteres no se añade nada.
  - La acción nueva sale en la lista con estado «Abierta», aparece en la pestaña «Acciones de mejora» y el contador sube.
  - Sin acciones la ficha lee «Sin acciones todavía.»
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-144 · Indicadores de la mejora continua
- **Ruta:** `/lessons` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Lecciones en varios estados, valoraciones y alguna acción vencida.
- **Pasos:**
  1. Abrir «Indicadores».
  2. Leer «Lecciones validadas» («{n} en revisión»), «Recomendaciones que sirvieron» («de {n} valoraciones»), «Pendientes de capturar» y «Acciones abiertas» («{n} vencidas»).
  3. Leer «Por categoría» y «Las que más han servido» y pulsar una lección.
- **Esperado:**
  - Los números coinciden con las demás pestañas; la efectividad sale como porcentaje (o «—» sin valoraciones) y las acciones vencidas en rojo.
  - «Por categoría» dibuja una barra por categoría con su número.
  - «Las que más han servido» abre la lección elegida; sin valoraciones se lee «Todavía nadie ha valorado una recomendación.»
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-033 · Buscar y filtrar lecciones
- **Ruta:** `/lessons` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Varias lecciones en distintos estados, tipos y categorías.
- **Pasos:**
  1. Escribir en «Buscar por código, título o texto» una palabra del título y otra del contenido.
  2. Filtrar por estado («Activas (sin archivadas)», «Borrador», «En revisión», «Validada», «Archivada»), tipo («Evitar», «Repetir») y categoría.
  3. Combinar un filtro sin resultados.
- **Esperado:**
  - El listado se ajusta; cada fila muestra código, título (con el tipo y el origen), categoría, estado y «¿Ha servido?» como «{útiles y aplicadas} / {valoraciones}».
  - Sin lecciones se lee «Aún no hay lecciones» («Empieza por la pestaña «Pendientes de capturar»…»); con filtros sin resultados se lee ese mismo estado vacío.
  - Por defecto no salen las archivadas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-145 · Abrir una lección desde un enlace y ficha de la lección
- **Ruta:** `/lessons` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Una lección validada con acciones y valoraciones.
- **Pasos:**
  1. Abrir la lección desde la lista y leer la ficha.
  2. Abrir una cita de lección desde el buscador global o un enlace con la lección indicada (`/lessons?leccion=…`).
  3. Cerrar la ficha.
- **Esperado:**
  - La ficha muestra el título con su código, el estado, tipo, categoría y severidad, las etiquetas, «Recomendación», «Qué pasó», «Causa» e «Impacto» (los vacíos no salen), «Acciones de mejora», «¿Te ha servido?» con los botones «Útil», «Aplicada» y «No aplica» y sus votos, el proyecto y el cliente con su nombre y enlace, quién la escribió y quién la validó, «Hechos medidos» y «Validada el {fecha}».
  - Los botones de la lección (editar, validar, archivar) están siempre a la vista en el pie.
  - El enlace abre directamente la ficha sobre la lista; solo si la persona puede ver el origen de la lección.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-343 · Votar una lección y corregir una acción desde su ficha
- **Ruta:** `/lessons` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Una lección validada con una acción de mejora; otra persona que también la vea.
- **Pasos:**
  1. Abrir la lección y pulsar «Útil» en «¿Te ha servido?».
  2. Pulsar después «Aplicada».
  3. Abrir la misma lección con la otra persona y votar.
  4. Pulsar el texto de la acción de mejora, cambiar responsable, fecha, estado y resultado y guardar.
  5. Repetir el paso 4 con una persona sin permiso para editarla.
- **Esperado:**
  - El voto queda marcado y el contador sube en uno; al cambiarlo, baja uno y sube el otro: un voto por persona.
  - «Recomendaciones que sirvieron» (Indicadores) cuenta los votos de la ficha.
  - La acción muestra el nombre de su responsable y guarda los cambios; queda en la auditoría.
  - Quien no puede editarla la lee entera, sin botón de guardar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-146 · Las lecciones de un proyecto ajeno no se ven
- **Ruta:** `/lessons` · **Rol:** employee (marta.gil) · **Tipo:** seguridad
- **Precondición:** Lección cuyo origen es un proyecto en el que Marta no participa.
- **Pasos:**
  1. Abrir «Lecciones aprendidas» y buscar esa lección.
  2. Abrir su enlace directo (`/lessons?leccion=…`).
- **Esperado:**
  - La lección no sale en lista, búsqueda ni indicadores y el enlace directo no muestra datos (aviso de error sin trazas técnicas).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-034 · Un externo no entra
- **Ruta:** `/lessons` · **Rol:** subcontractor (usuario externo; si la demo no trae ninguno, crearlo desde Subcontratas o con UAT-ROL-001) · **Tipo:** seguridad
- **Precondición:** Sesión de subcontractor.
- **Pasos:**
  1. Escribir `/lessons`.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún dato de la pantalla pedida.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-147 · Lecciones aprendidas en inglés y chino
- **Ruta:** `/lessons` · **Rol:** employee (luis.vega) · **Tipo:** i18n
- **Precondición:** Idioma cambiado desde el perfil.
- **Pasos:**
  1. Recorrer las cuatro pestañas, el formulario y la ficha de una lección en inglés y en chino.
- **Esperado:**
  - Pestañas, categorías, estados, tipos, severidades, botones y avisos salen traducidos; no quedan textos en español ni claves sin traducir.
- **Resultado:** ☐ OK ☐ KO — notas:

## Sprints (`/sprints`)

### UAT-PRY-035 · Cambiar el estado de una tarea desde el tablero del sprint
- **Ruta:** `/sprints` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Proyecto con un sprint activo que tenga tareas asignadas a `luis.vega`.
- **Pasos:**
  1. Abrir «Sprints», elegir el proyecto en el selector y quedarse en la pestaña «Tablero».
  2. En una tarjeta de tarea suya, pulsar el botón de tres puntos («Acciones de {código}»).
  3. En el menú, bajo «Cambiar estado», elegir «En progreso» y repetir con «En revisión», «Hecho» y «Bloqueado».
  4. Pulsar «Cerrar» en el menú para cerrarlo sin cambiar nada.
- **Esperado:**
  - La tarjeta pasa a la columna elegida y los contadores de columna se actualizan; el estado actual aparece resaltado en el menú.
  - El cambio se mantiene al recargar y se refleja en «Tareas» y en «Mi panel de trabajo».
  - Con «Cerrar» el menú se oculta y la tarea no cambia.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-148 · Contenido del tablero del sprint activo
- **Ruta:** `/sprints` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Proyecto con sprint activo con nombre, objetivo, fechas, tareas de varias prioridades y puntos de historia.
- **Pasos:**
  1. Abrir «Sprints», elegir el proyecto y mirar la tarjeta del sprint activo.
  2. Revisar la cabecera, el objetivo, las fechas y la línea de puntos.
  3. Revisar las columnas del tablero y una tarjeta de tarea.
- **Esperado:**
  - La cabecera dice «Sprint {n} — {nombre}» con la etiqueta «Activo» y los días que quedan («{n} días restantes»).
  - Se ven el objetivo, el rango de fechas y «{p} pts planificados · {c} completados».
  - El tablero muestra una columna por estado de tarea de la empresa (por defecto «Por hacer», «En progreso», «En revisión», «Hecho» y «Bloqueado»; sin «Backlog» ni «Cancelada») con su número de tareas.
  - Cada tarjeta muestra código, título, prioridad («baja», «media», «alta», «crítica»), «{n} pts» y el nombre de pila de quien la tiene asignada; nunca un identificador interno.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-149 · Días restantes y sprint vencido
- **Ruta:** `/sprints` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Un sprint activo con la fecha de fin a 2 días o menos, y otro con la fecha de fin ya pasada.
- **Pasos:**
  1. Abrir el tablero del proyecto con el sprint a punto de acabar.
  2. Abrir el proyecto con el sprint cuya fecha de fin ya pasó.
- **Esperado:**
  - Con 2 días o menos el texto «{n} días restantes» se destaca como aviso.
  - Con la fecha pasada se lee «Vencido».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-150 · Gráfico de avance del sprint (burndown)
- **Ruta:** `/sprints` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Un sprint activo con varios días de datos y otro recién iniciado.
- **Pasos:**
  1. Abrir el tablero del sprint con datos y mirar el gráfico junto a la cabecera.
  2. Pasar el ratón por un punto.
  3. Abrir el tablero del sprint recién iniciado.
- **Esperado:**
  - Se dibujan dos líneas, «Ideal» (discontinua) y «Restante», con fechas en el eje horizontal y el valor al pasar el ratón.
  - Con menos de dos puntos se lee «Sin suficientes datos aún» en lugar del gráfico.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-151 · Sin proyecto elegido y sin sprint activo
- **Ruta:** `/sprints` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Un proyecto sin ningún sprint.
- **Pasos:**
  1. Abrir «Sprints» sin elegir proyecto.
  2. Elegir el proyecto sin sprints.
  3. Volver a «Selecciona un proyecto...».
- **Esperado:**
  - Sin proyecto se lee «Selecciona un proyecto» con «Elige un proyecto para gestionar sus sprints»; no aparecen pestañas ni el botón «Nuevo sprint».
  - Con el proyecto vacío aparecen las pestañas «Tablero», «Backlog» y «Velocidad», y el mensaje «No hay sprint activo» con «Crea un sprint y pulsa "Iniciar" para comenzar» y el botón «Nuevo sprint».
  - Al cambiar de proyecto la pantalla vuelve a la pestaña «Tablero».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-036 · Crear e iniciar un sprint
- **Ruta:** `/sprints` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto sin sprint activo.
- **Pasos:**
  1. Abrir «Sprints», elegir el proyecto y pulsar «Nuevo sprint» (cabecera).
  2. En «Nuevo sprint», rellenar «Nombre del sprint *», «Objetivo del sprint», fecha de inicio y fecha de fin, y pulsar «Crear sprint».
  3. En la sección «En planificación», comprobar el sprint nuevo y pulsar «Iniciar sprint».
- **Esperado:**
  - El sprint aparece en «En planificación» como «Sprint {n} — {nombre}» con «{n} tareas · {p} pts» y se numera correlativamente.
  - Tras «Iniciar sprint» pasa a ser el sprint activo (etiqueta «Activo», con su tablero); sus puntos planificados suman los de las tareas que tiene.
  - Si no tenía fecha de inicio, el servidor pone la de hoy al iniciarlo.
  - Cada paso (crear e iniciar) deja una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-152 · Crear un sprint: nombre obligatorio y cancelar
- **Ruta:** `/sprints` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Proyecto elegido.
- **Pasos:**
  1. Pulsar «Nuevo sprint» y dejar el nombre vacío con el resto de campos rellenos.
  2. Escribir solo espacios en «Nombre del sprint *».
  3. Escribir un nombre válido y pulsar «Cancelar».
  4. Volver a abrir el formulario.
- **Esperado:**
  - Con el nombre vacío el botón «Crear sprint» está desactivado y no se crea nada.
  - Con «Cancelar» el formulario se cierra sin crear el sprint; al reabrirlo, los campos conservan lo escrito hasta crear el sprint (al crearlo con éxito se vacían).
  - Mientras se crea, el botón dice «Creando...».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-153 · Atajo de teclado para crear un sprint
- **Ruta:** `/sprints` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto elegido en «Sprints».
- **Pasos:**
  1. Pulsar Ctrl+S (Cmd+S en Mac) con la pantalla enfocada.
- **Esperado:**
  - Se abre «Nuevo sprint» y el navegador no muestra su diálogo de «Guardar página».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-154 · Solo un sprint activo a la vez
- **Ruta:** `/sprints` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Proyecto con un sprint activo y otro en «En planificación».
- **Pasos:**
  1. Abrir el tablero del proyecto.
  2. Mirar la fila del sprint en «En planificación».
  3. Cerrar el sprint activo y volver a mirar esa fila.
- **Esperado:**
  - Mientras hay un sprint activo, el sprint en planificación solo ofrece «Tareas» (añadir tareas); no tiene el botón «Iniciar sprint».
  - Tras cerrar el activo aparece «Iniciar sprint» en el que estaba en planificación.
  - Si se intentara iniciar otro por otra vía, el servidor responde «Ya hay un sprint activo: {nombre}».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-155 · Añadir tareas a un sprint desde el tablero
- **Ruta:** `/sprints` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con sprint activo y otro en planificación, y tareas en el backlog.
- **Pasos:**
  1. En el sprint activo pulsar «Añadir tareas».
  2. Comprobar el texto «Selecciona las tareas del backlog para añadir a este sprint:» y marcar dos tareas.
  3. Mirar el contador, pulsar «Añadir al sprint».
  4. En el sprint en planificación pulsar «Tareas» y repetir con una tarea.
  5. Abrir «Añadir tareas» sin tareas en el backlog.
- **Esperado:**
  - El contador dice «{n} seleccionadas» y «Añadir al sprint» está desactivado con 0 marcadas.
  - Las tareas añadidas salen del backlog y aparecen en el tablero (en la columna de su estado) y en los puntos planificados del sprint.
  - Con el backlog vacío el modal muestra «Backlog vacío» con «No hay tareas disponibles para añadir al sprint».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-156 · Devolver una tarea del sprint al backlog
- **Ruta:** `/sprints` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sprint activo con tareas.
- **Pasos:**
  1. En una tarjeta, abrir el menú de tres puntos y pulsar «Mover al backlog».
  2. En el aviso «¿Mover esta tarea al backlog?» cancelar.
  3. Repetir y confirmar.
  4. Abrir la pestaña «Backlog».
- **Esperado:**
  - Al cancelar, la tarea sigue en el sprint.
  - Al confirmar, la tarea desaparece del tablero y aparece en «Backlog».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-157 · Cerrar un sprint
- **Ruta:** `/sprints` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sprint activo con tareas en «Hecho» y otras sin terminar (una de ellas en «En progreso»).
- **Pasos:**
  1. Pulsar «Cerrar sprint» y, en el aviso «¿Cerrar este sprint? Las tareas incompletas volverán al backlog.», cancelar.
  2. Volver a pulsar «Cerrar sprint» y confirmar.
  3. Mirar la sección «Completados» y la pestaña «Backlog».
- **Esperado:**
  - Al cancelar el sprint sigue activo.
  - Al confirmar el sprint deja de ser activo y aparece en «Completados» con «Sprint {n} — {nombre}», fechas, «{n} pts» y «Velocidad: {v}».
  - Los puntos completados son los de las tareas en «Hecho»; las tareas sin terminar vuelven al backlog, y las canceladas siguen canceladas.
  - Sin sprint activo, el tablero muestra «No hay sprint activo».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-158 · Retrospectiva del sprint
- **Ruta:** `/sprints` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sprint activo con tareas hechas, alguna bloqueada y alguna arrastrada.
- **Pasos:**
  1. En el sprint activo pulsar «Retro».
  2. Esperar a que desaparezca «Analizando datos del sprint...» y revisar las cuatro tarjetas de métricas.
  3. Revisar «Qué fue bien», «A mejorar», «Acciones propuestas» y «Señales de riesgo».
  4. Escribir en «Notas del equipo» y pulsar «Guardar notas».
  5. Volver a abrir «Retro».
  6. Abrir de nuevo y pulsar «Cerrar» sin guardar.
- **Esperado:**
  - El título es «Retrospectiva — {nombre del sprint}» y las tarjetas son «Completitud», «Ratio de velocidad», «Bloqueadas» y «Arrastradas», con tono de aviso o de peligro según los umbrales de la empresa.
  - Las listas se generan a partir de los datos del sprint; «Acciones propuestas» y «Señales de riesgo» solo se ven si hay contenido.
  - Al guardar aparece «Notas guardadas», el modal se cierra y, al reabrirlo, las notas siguen escritas en «Notas del equipo».
  - Con «Cerrar» el modal se cierra sin guardar.
  - Guardar deja una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-037 · Backlog: tareas sin sprint
- **Ruta:** `/sprints` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con tareas sin sprint y un sprint en planificación.
- **Pasos:**
  1. Abrir la pestaña «Backlog» y leer el título.
  2. Marcar una tarea con su casilla.
  3. En la barra flotante, pulsar el botón «Sprint {n}» del sprint en planificación.
  4. Abrir «Tablero».
- **Esperado:**
  - El título es «Backlog del proyecto ({n} tareas sin sprint)» y cada fila muestra código, título, prioridad, «{n} pts» (o «—» si no está estimada) y la persona asignada o «Sin asignar».
  - Al marcar aparece la barra «{n} tareas seleccionadas» con un botón por cada sprint en planificación.
  - La tarea sale del backlog y aparece en el sprint (con «{n} tareas · {p} pts» actualizado en «En planificación»).
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-159 · Backlog: selección múltiple y cancelar
- **Ruta:** `/sprints` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Backlog con al menos 3 tareas y dos sprints en planificación.
- **Pasos:**
  1. Marcar tres tareas.
  2. Pulsar «Cancelar» en la barra flotante.
  3. Marcar dos tareas, desmarcar una y pulsar el botón del segundo sprint.
- **Esperado:**
  - Con «Cancelar» se desmarcan todas y la barra desaparece sin mover nada.
  - Al desmarcar una, el contador baja a «1 tareas seleccionadas» y solo esa tarea pasa al sprint elegido.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-160 · Backlog vacío y sin sprint en planificación
- **Ruta:** `/sprints` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Un proyecto con todas las tareas ya en sprints, y otro con backlog pero sin ningún sprint en planificación.
- **Pasos:**
  1. Abrir «Backlog» del primer proyecto.
  2. Abrir «Backlog» del segundo proyecto y marcar una tarea.
- **Esperado:**
  - El primero muestra «Backlog vacío» con «Todas las tareas están asignadas a un sprint».
  - En el segundo, al marcar una tarea no aparece barra con botones de sprint (no hay a dónde enviarla); hay que crear antes un sprint con «Nuevo sprint».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-038 · Velocidad del equipo
- **Ruta:** `/sprints` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con al menos dos sprints cerrados y otro sin ninguno.
- **Pasos:**
  1. Abrir la pestaña «Velocidad».
  2. Revisar las tres tarjetas y el gráfico «Velocidad por sprint».
  3. Pasar el ratón por las barras.
  4. Abrir «Velocidad» en el proyecto sin sprints cerrados.
- **Esperado:**
  - Las tarjetas «Velocidad media» («{n} pts/sprint»), «Sprints completados» y «Total puntos entregados» coinciden con los sprints cerrados.
  - El gráfico dibuja por sprint las barras «Planificado» y «Completado» y la línea de referencia «Media».
  - Sin sprints cerrados se lee «Sin datos de velocidad» con «Completa sprints para ver la evolución de la velocidad del equipo».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-161 · Retrospectivas de sprints cerrados en la pestaña Velocidad
- **Ruta:** `/sprints` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sprint cerrado con textos de retrospectiva («qué fue bien», «a mejorar», acciones) y otro cerrado sin ellos.
- **Pasos:**
  1. Abrir «Velocidad» y bajar hasta «Retrospectivas».
- **Esperado:**
  - Solo se listan los sprints cerrados con retrospectiva escrita, cada uno con su nombre y los bloques «Qué fue bien», «A mejorar» y «Acciones» que tengan contenido.
  - Si ningún sprint la tiene, la sección «Retrospectivas» no aparece.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-039 · Fechas del sprint incoherentes
- **Ruta:** `/sprints` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Formulario «Nuevo sprint» abierto.
- **Pasos:**
  1. Poner una fecha de fin anterior a la de inicio y pulsar «Crear sprint».
  2. Dejar ambas fechas vacías y crear otro sprint.
- **Esperado:**
  - Hallazgo a anotar: ni el formulario ni el servidor comprueban hoy que el fin sea posterior al inicio; si el sprint se crea con fechas al revés, anotarlo en las notas como incidencia a corregir (si en el futuro se rechaza, debe verse un mensaje claro junto al campo).
  - Sin fechas el sprint se crea y en «En planificación» se lee «Sin fecha → Sin fecha».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-162 · El empleado no puede gestionar sprints
- **Ruta:** `/sprints` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Proyecto con sprint activo y otro en planificación; `luis.vega` ve el proyecto.
- **Pasos:**
  1. Abrir «Sprints» y comprobar que se ve el tablero.
  2. Buscar «Nuevo sprint», «Iniciar sprint», «Añadir tareas», «Cerrar sprint» y, en el menú de una tarea, «Mover al backlog».
  3. En «Backlog», intentar marcar tareas.
  4. Abrir «Retro».
- **Esperado:**
  - La consulta (tablero, backlog, velocidad y retro) funciona.
  - Ninguno de esos botones aparece, las casillas del backlog están desactivadas y las notas de la retro se leen sin «Guardar notas»: es de dirección, PM, jefes de equipo y RRHH (la API responde 403).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-163 · El jefe de equipo puede gestionar sprints
- **Ruta:** `/sprints` · **Rol:** team_lead (se crea con UAT-ROL-001) · **Tipo:** seguridad
- **Precondición:** Usuario con rol team_lead que ve el proyecto.
- **Pasos:**
  1. Abrir «Sprints», crear un sprint, añadirle una tarea del backlog e iniciarlo.
  2. Cerrarlo.
- **Esperado:**
  - Todas las operaciones se completan (el rol de jefe de equipo está entre los que pueden gestionar sprints).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-164 · Exportar la lista desde Sprints
- **Ruta:** `/sprints` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto elegido con sprint activo y backlog.
- **Pasos:**
  1. Mirar la cabecera en «Tablero», «Backlog» y «Velocidad».
  2. En «Backlog» (o «Tablero») usar el botón de exportación de la cabecera.
- **Esperado:**
  - El botón de exportación está en «Tablero» y «Backlog» y no en «Velocidad»; sin proyecto elegido tampoco aparece.
  - El fichero descargado se llama con el prefijo «sprints» y contiene lo que se ve, sin identificadores internos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-040 · Un externo no entra
- **Ruta:** `/sprints` · **Rol:** subcontractor (se crea con UAT-ROL-001; la demo no trae ninguno) · **Tipo:** seguridad
- **Precondición:** Sesión de subcontractor.
- **Pasos:**
  1. Escribir `/sprints` en la barra de direcciones.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún dato de la pantalla pedida.
  - «Sprints» no aparece en su menú lateral.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-165 · Sprints en inglés y chino
- **Ruta:** `/sprints` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Sprint activo, uno en planificación y uno completado; idioma cambiado desde el perfil.
- **Pasos:**
  1. Abrir «Sprints» en inglés y recorrer «Board», «Backlog» y «Velocity»; abrir «New sprint», «Retro» y «Add tasks».
  2. Repetir en chino.
- **Esperado:**
  - Todo aparece traducido (en inglés «Sprints», «Board», «Backlog», «Velocity», «No active sprint»; en chino «冲刺», «看板», «待办列表», «速率», «当前没有进行中的冲刺»), sin textos en español ni claves sin traducir.
  - Los estados de tarea, las prioridades y los mensajes de confirmación también están traducidos; las fechas siguen el formato del idioma.
- **Resultado:** ☐ OK ☐ KO — notas:

## IA de planificación de sprint (`/sprint-planning`)

### UAT-PRY-041 · Generar un plan de sprint con la IA
- **Ruta:** `/sprint-planning` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con un sprint en planificación y tareas en estado «Por hacer» (algunas con puntos de historia y otras sin ellos).
- **Pasos:**
  1. Abrir «IA de planificación de sprint», elegir el proyecto y pulsar «Generar plan».
  2. En «Generar plan de sprint con IA», escribir «Nombre del plan», dejar o cambiar «Capacidad del equipo (story points)» y elegir el «Sprint (opcional)».
  3. Pulsar «Generar plan».
  4. Revisar el resultado y pulsar «Cerrar».
- **Esperado:**
  - Mientras se genera el botón dice «Generando...»; después se lee «Plan generado: {nombre}» con «{n} tareas · {p}p de {capacidad}p».
  - Se ven la barra «Utilización del sprint» con su porcentaje, el «Razonamiento IA» (por qué entra o se excluye cada tarea) y la lista numerada de tareas con prioridad y «{n}p».
  - La selección respeta la capacidad: la suma de puntos no la supera, y entra antes lo de mayor prioridad y, dentro de ella, lo más pequeño.
  - Al cerrar, el plan aparece en la lista como «Borrador» con «{tareas} tareas · {puntos}p de {capacidad}p ({pct}% utilización)».
  - Generar el plan no mueve ninguna tarea a ningún sprint; eso solo ocurre al aceptarlo.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-166 · Generar plan: campos obligatorios
- **Ruta:** `/sprint-planning` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Proyecto elegido y modal «Generar plan de sprint con IA» abierto.
- **Pasos:**
  1. Dejar «Nombre del plan» vacío (o solo espacios).
  2. Escribir un nombre y vaciar «Capacidad del equipo (story points)».
  3. Pulsar «Cancelar».
- **Esperado:**
  - «Generar plan» está desactivado con el nombre vacío o sin capacidad.
  - «Cancelar» cierra el modal sin crear ningún plan.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-167 · Generar plan sin tareas pendientes
- **Ruta:** `/sprint-planning` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Proyecto sin ninguna tarea en estado «Por hacer».
- **Pasos:**
  1. Abrir el modal, escribir un nombre y pulsar «Generar plan».
  2. Pulsar «Estimar esfuerzo del backlog» en ese mismo proyecto.
- **Esperado:**
  - Al generar aparece un aviso de error («No hay tareas pendientes en este proyecto») y no se crea plan.
  - Al estimar se lee el aviso «No hay tareas en estado "todo" en este proyecto» y no cambia nada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-168 · Estimar el esfuerzo del backlog
- **Ruta:** `/sprint-planning` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** IA activada; proyecto con tareas «Por hacer», varias sin puntos.
- **Pasos:**
  1. Abrir el modal y pulsar «Estimar esfuerzo del backlog».
  2. Leer los avisos y el bloque «Estimación semántica del backlog».
  3. Cambiar la capacidad y volver a estimar.
- **Esperado:**
  - Mientras calcula se lee «Estimando...».
  - Aparece un aviso «{n} tarea(s) sin story points — se usará estimación semántica» y el bloque con «Base» (horas), «Riesgo» (+%), «Recomendado» (horas) y «Cabe en sprint» («Sí» o «No»).
  - Al cambiar la capacidad cambia «Cabe en sprint» de forma coherente (se compara con 2 horas por punto).
  - Si falla se lee «Error al estimar» y el modal sigue usable.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-169 · Aviso de tareas sin estimar en el plan
- **Ruta:** `/sprint-planning` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Backlog con tareas sin story points.
- **Pasos:**
  1. Generar un plan que incluya alguna tarea sin estimar.
  2. Mirar el aviso y la lista de tareas.
  3. Mirar luego la tarea en «Tareas».
- **Esperado:**
  - Aparece el aviso «{n} tarea(s) sin story points estimados — asignado 1p por defecto. Se recomienda estimar el backlog desde la vista de tareas.» y esas tareas se marcan con «1p ~».
  - La estimación por defecto vive solo en el plan: la tarea en «Tareas» sigue sin puntos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-170 · Aceptar un plan con sprint asignado
- **Ruta:** `/sprint-planning` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Plan en «Borrador» generado eligiendo un sprint en planificación.
- **Pasos:**
  1. Localizar el plan en la lista y pulsar «Aceptar».
  2. Abrir «Sprints» y mirar ese sprint.
- **Esperado:**
  - El plan pasa a «Aceptado» y deja de mostrar «Aceptar» y «Rechazar».
  - Las tareas del plan ya están en el sprint elegido (y fuera del backlog).
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-171 · Aceptar un plan sin sprint
- **Ruta:** `/sprint-planning` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Plan en «Borrador» generado con «Sin sprint específico».
- **Pasos:**
  1. Pulsar «Aceptar» en ese plan.
- **Esperado:**
  - Se lee el aviso «El plan no tiene sprint: genéralo eligiendo el sprint para poder aceptarlo»; el plan sigue en «Borrador» y no se mueve ninguna tarea.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-172 · Rechazar un plan
- **Ruta:** `/sprint-planning` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Plan en «Borrador».
- **Pasos:**
  1. Pulsar «Rechazar».
- **Esperado:**
  - El plan pasa a «Rechazado», desaparecen «Aceptar» y «Rechazar» y no se mueve ninguna tarea.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-173 · Ver los detalles de un plan
- **Ruta:** `/sprint-planning` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Plan con utilización por debajo del 70 %, otro entre 70 y 89 % y otro de 90 % o más.
- **Pasos:**
  1. Pulsar «Ver detalles» en un plan y luego «Ocultar».
  2. Repetir con los otros dos.
- **Esperado:**
  - El detalle muestra «Creado: {fecha y hora}» y la barra «Utilización del sprint» con el porcentaje.
  - El color de la barra es de aviso por debajo del 70 %, de éxito entre 70 y 89 % y de peligro desde el 90 %.
  - Solo un plan está desplegado a la vez; «Ocultar» lo pliega.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-174 · Eliminar un plan
- **Ruta:** `/sprint-planning` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Plan en la lista.
- **Pasos:**
  1. Pulsar el icono «Eliminar plan» y, en «¿Eliminar "{nombre}"?», cancelar.
  2. Repetir y confirmar.
- **Esperado:**
  - Al cancelar el plan sigue ahí; al confirmar desaparece de la lista.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-175 · No se elimina un plan aceptado
- **Ruta:** `/sprint-planning` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Plan en estado «Aceptado».
- **Pasos:**
  1. Pulsar «Eliminar plan» en ese plan y confirmar.
- **Esperado:**
  - Se lee el aviso «No se puede eliminar un plan aceptado»; el plan sigue en la lista y las tareas siguen en su sprint.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-176 · Estados vacíos de la planificación con IA
- **Ruta:** `/sprint-planning` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Proyecto sin planes generados.
- **Pasos:**
  1. Abrir la pantalla sin elegir proyecto.
  2. Elegir el proyecto sin planes.
- **Esperado:**
  - Sin proyecto se lee «Selecciona un proyecto» con «La planificación de sprint con IA funciona por proyecto» y no hay botón «Generar plan».
  - Con el proyecto sin planes se lee «Sin planes generados» con «La IA analizará el backlog y generará un plan de sprint optimizado para la capacidad del equipo.» y el botón «Generar primer plan».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-042 · Sin permiso de IA
- **Ruta:** `/sprint-planning` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega` (el rol empleado no tiene la capacidad de ver la IA de planificación).
- **Pasos:**
  1. Comprobar que «IA de planificación de sprint» no aparece en su menú lateral.
  2. Escribir `/sprint-planning` en la barra de direcciones.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún dato de la pantalla pedida.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-177 · Planificación con IA: usuario externo
- **Ruta:** `/sprint-planning` · **Rol:** subcontractor (se crea con UAT-ROL-001; la demo no trae ninguno) · **Tipo:** seguridad
- **Precondición:** Sesión de subcontractor.
- **Pasos:**
  1. Escribir `/sprint-planning`.
- **Esperado:**
  - Pantalla de acceso prohibido (403), sin datos de la pantalla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-178 · Planificación con IA en inglés y chino
- **Ruta:** `/sprint-planning` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Un plan generado; idioma cambiado desde el perfil.
- **Pasos:**
  1. Abrir la pantalla, el modal de generar y el detalle de un plan en inglés y en chino.
- **Esperado:**
  - Todo aparece traducido (por ejemplo «Sprint Planning AI» / «AI冲刺计划» en el menú), también los estados del plan y el texto del razonamiento generado en el idioma del usuario; sin claves ni textos en español.
- **Resultado:** ☐ OK ☐ KO — notas:

## Matriz RACI (`/raci`)

### UAT-PRY-043 · Ver la matriz RACI
- **Ruta:** `/raci` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Proyecto con varias entradas RACI de distintas personas y tipos.
- **Pasos:**
  1. Abrir «Matriz RACI» y leer la leyenda.
  2. Elegir el proyecto en el selector.
  3. Pasar el ratón por una celda.
- **Esperado:**
  - La leyenda muestra R «Responsable» («Ejecuta el trabajo»), A «Aprobador» («Aprueba y responde»), C «Consultado» («Aporta información») e I «Informado» («Se le comunica»).
  - La tabla tiene una fila por elemento (columna «Elemento» y «Tipo»: «Entregable», «Hito», «Fase» o «Personalizado») y una columna por persona con su nombre de pila y avatar.
  - Cada celda con asignación muestra la letra (R, A, C o I) y su ayuda al pasar el ratón («Responsable: Ejecuta el trabajo»); las celdas sin asignación quedan vacías.
  - No se ve ningún identificador interno.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-179 · Matriz RACI sin proyecto o vacía
- **Ruta:** `/raci` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Un proyecto sin entradas RACI.
- **Pasos:**
  1. Abrir «Matriz RACI» sin elegir proyecto.
  2. Elegir el proyecto sin entradas.
- **Esperado:**
  - Sin proyecto se lee «Selecciona un proyecto» con «Elige un proyecto para ver y gestionar su matriz RACI» y no aparece «Añadir entrada».
  - Con proyecto vacío se lee «Matriz RACI vacía» con «Añade la primera entrada para empezar a asignar responsabilidades» y el botón «Añadir primera entrada».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-180 · Añadir una entrada a la matriz
- **Ruta:** `/raci` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto elegido.
- **Pasos:**
  1. Pulsar «Añadir entrada».
  2. En «Añadir entrada RACI», elegir «Tipo» (probar «Entregable», «Hito», «Fase» y «Personalizado»), escribir «Nombre del elemento», elegir «Persona» y «Rol RACI» (por ejemplo «A — Aprobador») y pulsar «Añadir entrada».
- **Esperado:**
  - El modal se cierra y la matriz muestra el elemento con su tipo y la letra en la columna de esa persona (si la persona es nueva en la matriz, se añade su columna).
  - Las personas se listan con su nombre y entre paréntesis el cargo o rol.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-181 · Añadir entrada: campos obligatorios
- **Ruta:** `/raci` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Modal «Añadir entrada RACI» abierto.
- **Pasos:**
  1. Dejar «Nombre del elemento» vacío y elegir persona.
  2. Escribir el nombre y dejar «Selecciona persona…».
  3. Pulsar «Cancelar».
- **Esperado:**
  - «Añadir entrada» está desactivado en ambos casos.
  - «Cancelar» cierra el modal sin cambiar la matriz.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-044 · Cambiar el rol de una persona en un elemento
- **Ruta:** `/raci` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Elemento con una persona asignada como «R».
- **Pasos:**
  1. Pulsar «Añadir entrada» y escribir exactamente el mismo «Nombre del elemento», elegir la misma persona y otro «Rol RACI» (por ejemplo «C — Consultado»).
  2. Pulsar «Añadir entrada».
  3. En la matriz pulsar la letra de una persona («Cambiar papel») y elegir otra.
  4. Repetir con otra persona en el mismo elemento y rol «A», y luego con una tercera también como «A».
- **Esperado:**
  - La celda de esa persona cambia de letra y no se duplica la fila ni la asignación (la pareja elemento + persona se actualiza).
  - Se pueden asignar varias personas al mismo elemento, también con la letra A: la pantalla no avisa de más de un Aprobador por fila (anotar en las notas si se espera un aviso).
  - Cada cambio deja una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-182 · Quitar una asignación
- **Ruta:** `/raci` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Matriz con al menos una asignación.
- **Pasos:**
  1. En una celda con asignación pulsar la «x» («Quitar asignación»).
  2. En «¿Quitar esta asignación RACI? Esta acción no se puede deshacer.» cancelar.
  3. Repetir y confirmar.
  4. Volver a añadir la misma pareja elemento + persona.
- **Esperado:**
  - Al cancelar la asignación sigue ahí; al confirmar la celda queda vacía.
  - Si era la única asignación del elemento, la fila desaparece; si era la única de esa persona, desaparece su columna.
  - Volver a añadir la misma pareja la reactiva con el nuevo rol.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-183 · El empleado no puede editar la matriz
- **Ruta:** `/raci` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Proyecto con RACI; sesión como `luis.vega`.
- **Pasos:**
  1. Abrir «Matriz RACI» y elegir el proyecto (la consulta funciona).
  2. Buscar «Añadir entrada» y la «x» de las asignaciones.
- **Esperado:**
  - No aparecen: solo dirección, PM, jefes de equipo y RRHH pueden escribir (la API responde 403).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-184 · Matriz RACI: usuario externo
- **Ruta:** `/raci` · **Rol:** subcontractor (se crea con UAT-ROL-001; la demo no trae ninguno) · **Tipo:** seguridad
- **Precondición:** Sesión de subcontractor.
- **Pasos:**
  1. Escribir `/raci`.
- **Esperado:**
  - Pantalla de acceso prohibido (403), sin datos de la pantalla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-185 · Matriz RACI en inglés y chino
- **Ruta:** `/raci` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Matriz con entradas; idioma cambiado desde el perfil.
- **Pasos:**
  1. Abrir la matriz y el modal de añadir en inglés y en chino.
- **Esperado:**
  - Leyenda, tipos, columnas y avisos traducidos (por ejemplo «RACI matrix» y «RACI 矩阵»; «Responsible» y «执行者»), sin claves ni texto en español.
- **Resultado:** ☐ OK ☐ KO — notas:

## Registro de cambios (`/changelog`)

### UAT-PRY-045 · Consultar el registro
- **Ruta:** `/changelog` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Proyecto con entradas de varios tipos, manuales y generadas.
- **Pasos:**
  1. Abrir «Registro de cambios»: leer el estado inicial.
  2. Elegir un proyecto en «Proyecto» («Selecciona un proyecto...»).
  3. Leer una entrada.
- **Esperado:**
  - Al abrir se lee «Elige un proyecto» («Selecciona un proyecto para ver su registro de cambios.») y los botones «Generar» y «Añadir entrada» están desactivados.
  - Al elegir proyecto se listan las entradas con versión o etiqueta, tipo («Funcionalidad», «Corrección», «Mejora», «Hito» o «Cambio incompatible»), la marca «Auto» si la generó el sistema, título, fecha, descripción y «por {autor}».
  - Sin entradas se lee «Sin entradas en el registro de cambios» («No se han encontrado entradas en el registro de cambios para este proyecto.») con el botón «Añadir entrada».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-186 · Filtrar el registro por tipo
- **Ruta:** `/changelog` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Proyecto con entradas de al menos dos tipos.
- **Pasos:**
  1. Elegir el proyecto y leer las pestañas de tipo («Todos» y las de los tipos que existen, cada una con su contador).
  2. Pulsar un tipo y después «Todos».
  3. Cambiar de proyecto.
- **Esperado:**
  - Solo salen las pestañas de los tipos que tienen entradas, con sus contadores; los contadores no se vacían al elegir un tipo.
  - El filtro muestra solo las entradas de ese tipo; al cambiar de proyecto el filtro vuelve a «Todos».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-187 · Añadir una entrada manual
- **Ruta:** `/changelog` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto elegido.
- **Pasos:**
  1. Pulsar «Añadir entrada».
  2. Rellenar «Versión / etiqueta» (p. ej. v1.2.3), «Fecha» (hoy por defecto), «Tipo», «Título *» y «Descripción detallada» y pulsar «Añadir entrada».
- **Esperado:**
  - La entrada sale en la lista con la fecha, el tipo y el título, sin la marca «Auto» y con «por {Ana}».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-188 · Entrada manual: validaciones
- **Ruta:** `/changelog` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Formulario «Añadir entrada» abierto.
- **Pasos:**
  1. Dejar «Título *» vacío (o solo espacios) y pulsar «Añadir entrada».
  2. Borrar la «Fecha» y pulsar de nuevo.
- **Esperado:**
  - Se leen «El título es obligatorio» y «La fecha es obligatoria» junto a sus campos y no se guarda nada.
  - Un error del servidor se lee como «Error al guardar la entrada» o junto al campo afectado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-046 · Generar notas de versión
- **Ruta:** `/changelog` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con tareas completadas en las últimas semanas.
- **Pasos:**
  1. Elegir el proyecto y pulsar «Generar».
  2. Leer la explicación («Genera entradas automáticamente a partir de las tareas completadas…»), dejar «Periodo (semanas)» en 2, escribir «Versión / etiqueta (opcional)» y pulsar «Generar».
  3. Pulsar «Cerrar» y revisar la lista.
- **Esperado:**
  - El modal indica «{n} entrada(s) generada(s) a partir de {n} semana(s) de tareas completadas.» y no hay paso de edición previo: las entradas se guardan directamente.
  - La lista incluye las entradas nuevas con la marca «Auto», el tipo deducido del título y la prioridad de la tarea, y la etiqueta de versión indicada.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-189 · Generar notas: periodo no válido y sin tareas completadas
- **Ruta:** `/changelog` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Modal «Generar» abierto; proyecto sin tareas completadas en el periodo.
- **Pasos:**
  1. Poner «Periodo (semanas)» en 0 y pulsar «Generar».
  2. Poner 53 y pulsar «Generar».
  3. Poner 1,5 y pulsar «Generar».
  4. Poner 1 con un proyecto sin tareas completadas.
- **Esperado:**
  - Se leen «Mínimo 1 semana», «Máximo 52 semanas» y «Debe ser un número entero» y no se genera nada.
  - Sin tareas completadas se lee «No se han encontrado tareas completadas en el periodo seleccionado. Aumenta el número de semanas o completa tareas primero.» y no se crean entradas.
  - Un fallo del servidor se lee como «Error al generar el registro de cambios».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-344 · Leer entera y corregir una entrada
- **Ruta:** `/changelog` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con entradas «Auto» y manuales, alguna con descripción larga.
- **Pasos:**
  1. Pulsar el título de una entrada con descripción larga.
  2. Cerrar, pulsar el lápiz de la entrada y cambiar tipo, título, descripción y versión. Guardar.
  3. Abrir la pantalla con una persona que solo consulta.
- **Esperado:**
  - La tarjeta enseña el principio de la nota y la ficha el texto entero, con su versión, tipo, fecha y origen.
  - El cambio se ve al guardar, en la tarjeta y en la ficha.
  - Quien solo consulta abre la ficha y no ve ni lápiz ni papelera.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-190 · Eliminar una entrada del registro
- **Ruta:** `/changelog` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Entrada manual existente.
- **Pasos:**
  1. Pulsar el icono «Eliminar entrada» de una entrada.
  2. Cancelar la confirmación y repetir confirmando «¿Eliminar la entrada "{título}"? Esta acción no se puede deshacer.»
- **Esperado:**
  - Al cancelar no cambia nada; al confirmar la entrada desaparece de la lista y de los contadores de tipo.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-191 · Crear, generar y eliminar: solo responsables
- **Ruta:** `/changelog` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`; proyecto con entradas.
- **Pasos:**
  1. Abrir «Registro de cambios», elegir el proyecto y buscar «Añadir entrada», «Generar» y «Eliminar entrada».
- **Esperado:**
  - Luis puede consultar el registro; las tres acciones no aparecen (la API responde 403).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-192 · Exportar el registro y acceso de un externo
- **Ruta:** `/changelog` · **Rol:** pm (ana.torres) y subcontractor (crear con UAT-ROL-001) · **Tipo:** funcional
- **Precondición:** Proyecto con entradas.
- **Pasos:**
  1. Elegir el proyecto y pulsar «Exportar Excel».
  2. Entrar como `subcontractor` y escribir `/changelog`.
- **Esperado:**
  - Se descarga la lista con las entradas visibles; el botón no se ofrece si no hay proyecto elegido o entradas.
  - El externo recibe la pantalla de acceso prohibido (403) y no se carga ningún dato.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-193 · Registro de cambios en inglés y chino
- **Ruta:** `/changelog` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Idioma cambiado desde el perfil.
- **Pasos:**
  1. Recorrer la pantalla, los dos modales y los avisos en inglés y en chino.
- **Esperado:**
  - No quedan textos en español ni claves sin traducir; los tipos y la marca «Auto» salen traducidos.
- **Resultado:** ☐ OK ☐ KO — notas:

## UAT: aceptación de usuario (`/uat`)

### UAT-PRY-047 · Ver casos de aceptación
- **Ruta:** `/uat` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Proyecto con casos en varios estados.
- **Pasos:**
  1. Abrir «UAT — Aceptación de usuario»: leer el estado inicial.
  2. Elegir un proyecto en «Selecciona un proyecto».
  3. Leer las tarjetas de totales y un caso.
- **Esperado:**
  - Al abrir se lee «Selecciona un proyecto» («Selecciona un proyecto para ver y gestionar casos UAT.») y no hay botones de exportar ni de nuevo caso.
  - Al elegir proyecto aparecen «Total», «Pendientes», «Pasados», «Fallidos» y «Bloqueados» y los casos con icono de estado, título, prioridad («Crítica», «Alta», «Media», «Baja»), la tarea vinculada, «Esperado:» y «Resultado:».
  - Sin casos se lee «Sin casos UAT» («Crea el primer caso UAT para este proyecto.»).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-194 · Filtrar los casos por estado
- **Ruta:** `/uat` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con casos en estados distintos.
- **Pasos:**
  1. En «Estado» elegir «Pendiente», «Pasado», «Fallido», «Bloqueado» y «Omitido», uno a uno.
  2. Volver a «Todos los estados».
- **Esperado:**
  - Solo salen los casos del estado elegido; las tarjetas de totales siguen siendo las del proyecto.
  - Con un estado sin casos se lee «Ningún caso con este estado» («Cambia el filtro de estado para ver el resto de casos del proyecto.»).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-048 · Marcar un caso como pasado o fallado
- **Ruta:** `/uat` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Caso pendiente.
- **Pasos:**
  1. Pulsar «Pasar» en el caso.
  2. Pulsar «Fallar».
  3. Pulsar el icono «Editar caso UAT», escribir el «Resultado obtenido (rellenar al ejecutar)» y guardar.
- **Esperado:**
  - Cada botón cambia el estado del caso y muestra «Caso actualizado»; el botón del estado actual deja de ofrecerse y las tarjetas de totales se actualizan.
  - «Fallar» no pide comentario: el motivo del fallo se anota en «Resultado obtenido» desde la edición y sale como «Resultado:» en la tarjeta.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-195 · Solo responsables crean, editan o borran casos UAT
- **Ruta:** `/uat` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Luis es miembro del proyecto; el proyecto tiene casos.
- **Pasos:**
  1. Abrir el proyecto en «UAT — Aceptación de usuario» y consultar los casos.
  2. Buscar «Pasar», «Fallar», «Nuevo caso», editar y eliminar.
  3. Repetir la creación directamente contra la API.
- **Esperado:**
  - Luis ve los casos y puede exportar; los botones de crear, marcar, editar y eliminar no salen y la API responde 403.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-049 · Crear un caso
- **Ruta:** `/uat` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Rol de gestión; proyecto elegido con tareas.
- **Pasos:**
  1. Pulsar «Nuevo caso».
  2. Rellenar «Título *», «Estado», «Prioridad», «Tarea vinculada» (o «Sin tarea»), «Pasos para ejecutar el test», «Resultado esperado *» y «Notas internas».
  3. Pulsar «Crear caso UAT».
- **Esperado:**
  - Aparece «Caso UAT creado» y el caso sale en la lista con su prioridad y la tarea vinculada; las tarjetas de totales cuentan uno más.
  - Sin título o sin «Resultado esperado *» el botón «Crear caso UAT» está desactivado.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-196 · Editar y eliminar un caso
- **Ruta:** `/uat` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Caso existente.
- **Pasos:**
  1. Pulsar «Editar caso UAT», cambiar «Estado» a «Bloqueado» y «Prioridad» a «Crítica» y pulsar «Guardar cambios».
  2. Pulsar «Eliminar caso UAT»: cancelar y repetir confirmando «¿Eliminar el caso "{título}"? Esta acción no se puede deshacer.»
- **Esperado:**
  - El caso muestra el estado y la prioridad nuevos y «Caso actualizado»; las tarjetas «Bloqueados» se actualizan.
  - Al cancelar no cambia nada; al confirmar aparece «Caso eliminado», el caso desaparece de la lista y de los totales y ya no sale en la exportación.
  - Cada cambio queda en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-050 · Exportar para el cliente
- **Ruta:** `/uat` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Casos existentes, alguno con «Notas internas».
- **Pasos:**
  1. Pulsar «Exportar para cliente».
  2. Leer el texto del modal «Exportar plan UAT» y pulsar «Copiar texto».
  3. Cerrar el modal.
- **Esperado:**
  - Se muestra un texto con el título del plan, la fecha de generación, los totales y, por caso, título, prioridad, estado, tarea, pasos, esperado y obtenido, ordenados por prioridad; el pie indica «{n} casos UAT · Copia este texto para enviar al cliente o pégalo en un documento.»
  - «Copiar texto» cambia a «Copiado» un momento y el portapapeles contiene el texto; si el navegador lo impide se lee «No se pudo copiar el texto al portapapeles.»
  - Las «Notas internas» no deben salir en un documento para el cliente: si aparecen, marcar KO.
  - Los casos eliminados no salen.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-197 · Exportar la lista de casos y el texto en otros idiomas
- **Ruta:** `/uat` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Casos existentes; idioma del perfil cambiable.
- **Pasos:**
  1. Pulsar «Exportar Excel» de la cabecera con un proyecto elegido.
  2. Cambiar el idioma del perfil a inglés y a chino y volver a pulsar «Exportar para cliente».
  3. Recorrer la pantalla y los modales en ambos idiomas.
- **Esperado:**
  - El Excel contiene los casos visibles con los textos de pantalla.
  - El texto del plan sale en el idioma de quien exporta, con la hora de la zona de la empresa y su etiqueta; no quedan textos en español ni claves sin traducir en la pantalla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-198 · Un externo no entra a UAT
- **Ruta:** `/uat` · **Rol:** subcontractor (crear con UAT-ROL-001) · **Tipo:** seguridad
- **Precondición:** Sesión de subcontractor.
- **Pasos:**
  1. Escribir `/uat`.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún caso ni proyecto.
- **Resultado:** ☐ OK ☐ KO — notas:

## Gantt (`/gantt`)

### UAT-PRY-051 · Ver el Gantt de un proyecto
- **Ruta:** `/gantt` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Proyecto con tareas con fechas, alguna terminada, alguna bloqueada y una dependencia entre dos de ellas.
- **Pasos:**
  1. Abrir «Gantt» desde el menú de proyectos (título «Diagrama de Gantt»).
  2. En el selector de proyectos (por defecto «Todos los proyectos») elegir el proyecto.
  3. Revisar la columna «Tarea / fase», las barras, la línea de «hoy» y la leyenda.
- **Esperado:**
  - Cada tarea es una fila con su barra entre su fecha de inicio y de vencimiento; el color indica el estado (leyenda «En progreso», «Completado», «Bloqueado», «Ruta crítica», «Hito»).
  - Se ve una línea vertical marcada «hoy», los fines de semana sombreados en las escalas de día y semana y las flechas de las dependencias entre barras.
  - Las tareas sin fechas aparecen con la etiqueta «Sin fechas definidas» o, si el motor de planificación las ha calculado, con barra discontinua «Planificada (sin fijar)».
  - Debajo del gráfico aparecen las pestañas del plan («Camino crítico», «Dependencias», «Líneas base»); el empleado no ve «Nivelación».
  - Como empleado no hay botón «Auto-planificar» en la cabecera y las barras no se pueden arrastrar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-199 · Escala de tiempo del Gantt
- **Ruta:** `/gantt` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Proyecto elegido con tareas de varios meses.
- **Pasos:**
  1. Pulsar sucesivamente los botones «Día», «Semana», «Mes» y «Trimestre» junto a «Zoom».
  2. Con el foco fuera de cualquier campo de texto, pulsar «+» y «−» en el teclado.
  3. Pulsar «+» estando en «Día» y «−» estando en «Trimestre».
  4. Escribir «+» dentro del buscador «Filtrar tareas...».
- **Esperado:**
  - El botón activo se resalta y la escala cambia: «Día» (cabecera por mes y días laborables), «Semana» (semanas «W{n} · día/mes»), «Mes» (trimestres y meses) y «Trimestre» (años y trimestres); por defecto está en «Mes».
  - «+» acerca (hacia «Día») y «−» aleja (hacia «Trimestre») un nivel; en los extremos no pasa nada.
  - Escribir «+» dentro de un campo de texto no cambia la escala.
  - El texto de ayuda dice «+/− zoom · Esc cancelar».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-200 · Filtrar el Gantt por texto y por proyecto
- **Ruta:** `/gantt` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Al menos dos proyectos con tareas.
- **Pasos:**
  1. Abrir «Gantt» sin elegir proyecto.
  2. Escribir parte del título de una tarea en «Filtrar tareas...» (en mayúsculas y en minúsculas).
  3. Borrar el texto y elegir un proyecto en el selector; luego volver a «Todos los proyectos».
  4. Escribir un texto que no coincide con ninguna tarea.
- **Esperado:**
  - Con «Todos los proyectos» se ven las tareas de todos los proyectos visibles para la persona y no aparecen las pestañas del plan.
  - El filtro de texto no distingue mayúsculas y conserva solo las tareas cuyo título lo contiene.
  - Con un proyecto elegido solo se ven sus tareas y aparecen las pestañas del plan.
  - Si no queda ninguna tarea se lee «Sin tareas» con «Todavía no hay tareas en este proyecto.».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-201 · Abrir el Gantt desde la ficha del proyecto
- **Ruta:** `/gantt?project=…` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con tareas.
- **Pasos:**
  1. Abrir la ficha de un proyecto y la pestaña «Gantt» (con proyecto fijo).
  2. Abrir `/gantt` con el proyecto indicado en la dirección.
- **Esperado:**
  - Dentro de la ficha no hay selector de proyecto ni cabecera de página; el Gantt y las pestañas del plan son los del proyecto.
  - Con la dirección de la pantalla suelta el selector ya llega con ese proyecto elegido.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-202 · Gantt de un proyecto sin tareas
- **Ruta:** `/gantt` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Proyecto sin tareas.
- **Pasos:**
  1. Elegir el proyecto en el Gantt.
- **Esperado:**
  - Se lee «Sin tareas» con «Todavía no hay tareas en este proyecto.»; no hay barras.
  - Las pestañas del plan siguen disponibles; «Camino crítico» muestra «No hay tareas» con «Crea tareas con fechas o estimación para calcular el camino crítico.» y «Auto-planificar» está desactivado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-203 · Línea base sobre el Gantt
- **Ruta:** `/gantt` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Proyecto con línea base vigente y tareas cuyas fechas se han movido después.
- **Pasos:**
  1. Elegir el proyecto y pulsar el botón «Línea base» de la barra de filtros.
  2. Volver a pulsarlo.
- **Esperado:**
  - Con el botón activo (resaltado) se dibuja bajo cada barra la barra de la línea base y la leyenda añade «Línea base»; al desactivarlo desaparecen.
  - Las tareas que no estaban en la línea base no tienen barra de línea base.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-204 · Ruta crítica y avisos de la IA sobre las barras
- **Ruta:** `/gantt` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Proyecto con dependencias (camino crítico definido) y tareas vencidas o estancadas.
- **Pasos:**
  1. Elegir el proyecto y localizar las barras de las tareas críticas.
  2. Pasar el ratón por una barra de una tarea vencida o estancada.
  3. Pasar el ratón por una tarea con progreso y por una barra «Planificada (sin fijar)».
- **Esperado:**
  - Las tareas de la ruta crítica se pintan con el color de «Ruta crítica».
  - La ayuda de una tarea vencida o estancada muestra su aviso («Retraso» o «Estancada») con las sugerencias; el Gantt funciona igual si las sugerencias no están disponibles.
  - La barra planificada sin fijar muestra la ayuda «Fechas calculadas por el motor de planificación, aún sin guardar. Arrastra la barra para fijarlas.»
  - El avance (%) se escribe junto a la barra y los hitos se dibujan como rombos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-052 · Mover una barra
- **Ruta:** `/gantt` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con una tarea con fechas y una dependencia con otra tarea.
- **Pasos:**
  1. Elegir el proyecto y arrastrar con el ratón el cuerpo de una barra unos días a la derecha.
  2. Soltar y esperar el aviso.
  3. Abrir esa tarea en «Tareas» y comparar sus fechas.
  4. Abrir «Camino crítico» y mirar el fin previsto.
- **Esperado:**
  - Mientras se arrastra la barra se mueve entera (inicio y fin el mismo número de días) y, al soltar, aparece «Fechas guardadas».
  - La tarea guarda las nuevas fechas (se ven igual en «Tareas» y al recargar).
  - Mover una barra no desplaza por sí solo a las tareas sucesoras: el plan (camino crítico, holguras y fin previsto) se recalcula con las fechas nuevas y, si hace falta recolocar las demás, se usa «Replanificar» o «Auto-planificar».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-205 · Redimensionar una barra
- **Ruta:** `/gantt` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con tareas con fechas.
- **Pasos:**
  1. Pasar el ratón por el borde derecho de una barra (ayuda «Redimensionar · Mayús + arrastrar crea una dependencia»).
  2. Arrastrarlo hacia la derecha y soltar.
  3. Arrastrarlo hacia la izquierda hasta pasar de la fecha de inicio y soltar.
- **Esperado:**
  - La fecha de vencimiento cambia, la de inicio se mantiene y aparece «Fechas guardadas».
  - Nunca queda un fin anterior al inicio: como mínimo la barra termina un día después del inicio.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-206 · Cancelar un arrastre con Esc
- **Ruta:** `/gantt` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con tareas con fechas.
- **Pasos:**
  1. Empezar a arrastrar una barra y, sin soltar, pulsar Esc.
  2. Soltar el ratón.
- **Esperado:**
  - Se anula la previsualización del arrastre y no aparece «Fechas guardadas»; las fechas de la tarea no han cambiado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-207 · Crear una dependencia con Mayús + arrastrar
- **Ruta:** `/gantt` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con dos tareas sin dependencia entre sí.
- **Pasos:**
  1. Mantener Mayús, agarrar el borde derecho de la barra de la tarea A y arrastrar hasta la fila de la tarea B.
  2. Soltar.
  3. Repetir soltando sobre la misma fila de A.
- **Esperado:**
  - Mientras se arrastra se dibuja una línea desde la barra de A.
  - Al soltar sobre B aparece «Dependencia creada» y se dibuja la flecha de A (predecesora) a B (sucesora), de tipo fin → inicio sin desfase; también se ve en la pestaña «Dependencias».
  - Al soltar sobre la propia fila de A no se crea nada.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-208 · Dependencia imposible desde el Gantt
- **Ruta:** `/gantt` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Tarea A ya predecesora de B; tarea C de otro proyecto (vista «Todos los proyectos»).
- **Pasos:**
  1. Con Mayús, arrastrar de B a A (cerraría un ciclo).
  2. Repetir de A a B (ya existe).
  3. En «Todos los proyectos», arrastrar de una tarea de un proyecto a una de otro.
- **Esperado:**
  - Ciclo: aviso «Esa dependencia cerraría un ciclo: la tarea siguiente ya va antes que la anterior».
  - Repetida: aviso «Esta dependencia ya existe».
  - Entre proyectos: aviso «Una dependencia que planifica une tareas del mismo proyecto».
  - En ninguno de los tres casos se crea la flecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-209 · Error al guardar fechas con el servidor caído
- **Ruta:** `/gantt` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Proyecto con tareas; cortar un momento la conexión con el servidor.
- **Pasos:**
  1. Arrastrar una barra y soltar.
- **Esperado:**
  - Se lee «Error al guardar las fechas», la barra vuelve a su posición original y la tarea conserva sus fechas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-210 · El empleado solo consulta el Gantt
- **Ruta:** `/gantt` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Proyecto con tareas.
- **Pasos:**
  1. Abrir el Gantt y elegir el proyecto.
  2. Intentar arrastrar una barra, redimensionarla y arrastrar con Mayús.
  3. Mirar la cabecera y las pestañas del plan.
- **Esperado:**
  - No hay botón «Auto-planificar», no hay pestaña «Nivelación» y la ayuda de teclas no menciona la creación de dependencias.
  - Las barras no se mueven ni se redimensionan y no se crea ninguna dependencia: mover fechas y crear dependencias es de dirección y PM.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-211 · Auto-planificar con vista previa
- **Ruta:** `/gantt` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con tareas con duración y dependencias, algunas con fechas distintas de las que calcularía el plan.
- **Pasos:**
  1. Pulsar «Auto-planificar» (cabecera).
  2. En «Auto-planificar: vista previa» revisar el resumen y la tabla.
  3. Pulsar «Cancelar» y comprobar el Gantt.
  4. Volver a abrir y pulsar «Aplicar ({n})».
- **Esperado:**
  - El subtítulo dice «Fechas tempranas que calcula el motor de planificación. No se guarda nada hasta pulsar «Aplicar».»
  - Se lee «{n} de {total} tareas cambiarían de fechas», «Fin previsto» y «Plazo» (con días de margen o «días laborables tarde»), y la tabla «Tarea», «Fechas actuales», «Fechas planificadas» (con «Ruta crítica» en las críticas y «Sin fechas» donde falten).
  - Con «Cancelar» no cambia nada; con «Aplicar» aparece «Plan aplicado: {n} tareas movidas» y las barras toman las fechas nuevas.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-212 · Auto-planificar sin cambios, con ciclos o sin plan
- **Ruta:** `/gantt` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Proyecto A con todas las tareas ya en sus fechas planificadas; proyecto B con un ciclo de dependencias; proyecto C sin tareas planificables.
- **Pasos:**
  1. Abrir «Auto-planificar» en A, luego en B y en C.
- **Esperado:**
  - A: «Todas las tareas ya están en sus fechas planificadas.»
  - B: aviso «Hay {n} tareas en un ciclo de dependencias: se calculan sin el vínculo que lo cierra. Revisa las dependencias.»
  - C: «El motor no ha podido calcular un plan para este proyecto (no hay tareas planificables).»
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-213 · Sugerencias de IA para tareas sin fechas
- **Ruta:** `/gantt` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** IA activada; proyecto con tareas sin fechas.
- **Pasos:**
  1. En la vista previa de «Auto-planificar» pulsar «Sugerencias de IA».
  2. En el modal revisar tarea, motivo, inicio y vencimiento; ajustar «Máx. tareas a planificar:»; marcar y desmarcar filas.
  3. Pulsar «Aplicar {n} seleccionadas» con tareas marcadas.
  4. Repetir sin ninguna marcada y con un proyecto sin tareas sin fecha.
- **Esperado:**
  - Se proponen fechas con el motivo de cada una (por ejemplo falta de hueco, persona con carga o espera de una predecesora) y un contador «{n} de {total} seleccionadas».
  - Al aplicar se lee «Aplicadas {n} tareas. Las fechas se han guardado.» y las barras se actualizan.
  - Sin ninguna marcada no se aplica nada y se lee «No hay tareas seleccionadas».
  - Si no hay nada que planificar se avisa con «No hay tareas sin fecha para planificar.» y el modal muestra «No hay tareas sin fecha para planificar. Todo está al día.»
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha al aplicar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-214 · Camino crítico del proyecto
- **Ruta:** `/gantt` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Proyecto con dependencias, plazo y festivos en el calendario de la empresa.
- **Pasos:**
  1. Elegir el proyecto y abrir la pestaña «Camino crítico».
  2. Leer el resumen del calendario, las tres tarjetas, el camino y la tabla.
  3. Probar con un proyecto sin plazo y con uno con un ciclo de dependencias.
- **Esperado:**
  - Se lee «Calendario: {días} · {h} h/día · {n} festivos en el plan» con los días laborables abreviados («lun», «mar»…).
  - Las tarjetas son «Fin previsto» (con «{n} días laborables»), «Plazo» (fecha o «Sin plazo», con «{n} días laborables de margen» o «{n} días laborables tarde», esta última en tono de peligro) y «Tareas críticas» («de {n}»).
  - «Camino crítico» lista los códigos de las tareas críticas y la tabla trae «Tarea», «Días», «Inicio temprano», «Fin temprano», «Fin tardío», «Holgura total», «Holgura libre» y «Restricción», resaltando críticas y casi críticas.
  - Con ciclo aparece el aviso de ciclo y las tareas afectadas llevan la etiqueta «en ciclo».
  - Para el empleado la restricción se muestra como texto («No empezar antes de {fecha}» o «—») y no hay botón «Replanificar».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-215 · Restricción de fecha de una tarea
- **Ruta:** `/gantt` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con tareas planificadas.
- **Pasos:**
  1. En «Camino crítico», en la columna «Restricción» de una tarea elegir «No empezar antes de», y cambiar la «Fecha de la restricción».
  2. Probar «Debe empezar el», «No terminar después de» y «Debe terminar el».
  3. Volver a «Lo antes posible».
- **Esperado:**
  - Con cada cambio aparece «Restricción guardada», el plan se recalcula (fechas tempranas, holguras y fin previsto) y el selector de fecha aparece solo cuando hay restricción.
  - Con «Lo antes posible» desaparece la fecha y se quita la restricción.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-216 · Replanificar
- **Ruta:** `/gantt` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con tareas pendientes fuera de sus fechas tempranas.
- **Pasos:**
  1. En «Camino crítico» pulsar «Replanificar» (ayuda: «Mueve las tareas pendientes a sus fechas tempranas según dependencias, calendario y restricciones»).
- **Esperado:**
  - Aparece «Plan aplicado: {n} tareas movidas»; las barras y la tabla se actualizan y las tareas terminadas no se mueven.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-217 · Editor de dependencias: crear
- **Ruta:** `/gantt` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con varias tareas.
- **Pasos:**
  1. Abrir la pestaña «Dependencias».
  2. Elegir «Predecesora», el vínculo «Planifica», el tipo «Fin → inicio», un desfase de 2 días y «Sucesora», y pulsar «Añadir dependencia».
  3. Repetir con los tipos «Inicio → inicio», «Fin → fin» e «Inicio → fin».
  4. Repetir eligiendo el vínculo «Relacionada».
- **Esperado:**
  - Aparece «Dependencia creada» y la fila nueva en la tabla («Predecesora», «Vínculo», «Tipo», «Desfase (días)», «Sucesora»); las tareas se muestran con código y título.
  - La lista de sucesoras no incluye la predecesora elegida y el botón está desactivado hasta elegir ambas.
  - Con «Planifica» las flechas se dibujan en el Gantt y cambian el plan; con «Relacionada» el tipo y el desfase se ocultan, la fila muestra «—» y no hay flecha en el Gantt.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-218 · Editor de dependencias: editar tipo y desfase, y borrar
- **Ruta:** `/gantt` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Dependencia «Planifica» existente.
- **Pasos:**
  1. Cambiar el «Tipo» de la fila desde su desplegable.
  2. Cambiar el «Desfase (días)», escribir otro número y salir del campo.
  3. Pulsar «Borrar» y, en «¿Borrar esta dependencia entre tareas?», cancelar; repetir y confirmar.
- **Esperado:**
  - El tipo y el desfase se guardan al instante y el plan y las barras se recalculan.
  - Al cancelar la dependencia sigue; al confirmar desaparece de la lista y del Gantt.
  - Si la lista queda vacía se lee «Sin dependencias» con «Une tareas con fin-inicio, inicio-inicio, fin-fin o inicio-fin, con desfase.»
  - Cada cambio deja una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-219 · Líneas base: congelar el plan
- **Ruta:** `/gantt` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con tareas planificadas y sin líneas base.
- **Pasos:**
  1. Abrir «Líneas base» y ver el estado vacío.
  2. Escribir «Nombre de la línea base», marcar «Hacerla vigente» y pulsar «Congelar plan».
  3. Mover fechas de algunas tareas y congelar una segunda línea sin marcar «Hacerla vigente».
  4. En la segunda pulsar «Usar como vigente».
- **Esperado:**
  - Al principio se lee «Sin líneas base» con «Congela el plan para medir desvíos y el valor ganado contra él.»; «Congelar plan» está desactivado con el nombre vacío y el nombre admite hasta 100 caracteres.
  - Aparece «Línea base congelada» y la fila con nombre, fecha, número de tareas, horas y la etiqueta «Vigente».
  - Con «Usar como vigente» se lee «Ahora es la línea base vigente» y la etiqueta pasa a la segunda; el Gantt con «Línea base» activa pinta la vigente.
  - Cada paso deja una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-220 · Líneas base: comparar y borrar
- **Ruta:** `/gantt` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Dos líneas base y tareas movidas, añadidas y quitadas después de la primera.
- **Pasos:**
  1. Pulsar «Comparar» en la primera línea base.
  2. Leer las etiquetas de resumen y la tabla.
  3. En «Contra» elegir la segunda línea y luego volver a «El plan de hoy».
  4. Pulsar «Borrar» en una línea, cancelar el aviso «¿Borrar la línea base «{nombre}»?» y repetir confirmando.
- **Esperado:**
  - Por defecto se compara con «El plan de hoy»; las etiquetas son «{n} comparadas», «{n} retrasadas», «{n} adelantadas», «Desvío medio {n} días», «{n} nuevas», «{n} quitadas» y «Horas: {base} → {hoy}».
  - La tabla muestra «Tarea», «Fin en la base», «Fin actual» y «Desvío (días)» (positivo en rojo, negativo en verde) y marca las tareas «nueva» o «quitada».
  - Al cambiar «Contra» se recalcula la comparación.
  - Al borrar aparece «Línea base borrada», desaparece de la lista y la comparación se cierra; si era la vigente, el Gantt deja de pintar línea base.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-221 · Líneas base: permisos por rol
- **Ruta:** `/gantt` · **Rol:** employee (luis.vega) y team_lead (se crea con UAT-ROL-001) · **Tipo:** seguridad
- **Precondición:** Proyecto con líneas base; ambas sesiones disponibles.
- **Pasos:**
  1. Como `luis.vega`, abrir «Líneas base».
  2. Como team_lead, abrir «Líneas base» y congelar el plan; luego abrir el Gantt y la pestaña «Camino crítico».
- **Esperado:**
  - El empleado ve la lista y puede «Comparar», pero no tiene el formulario de «Congelar plan» ni los botones «Usar como vigente» y «Borrar».
  - El jefe de equipo puede congelar, hacer vigente y borrar líneas base, pero no ve «Auto-planificar», «Replanificar» ni «Nivelación» y no puede arrastrar barras (esto es de dirección y PM).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-222 · Nivelación de recursos
- **Ruta:** `/gantt` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con una persona sobrecargada y tareas no críticas con holgura; otro proyecto sin sobrecarga.
- **Pasos:**
  1. Abrir la pestaña «Nivelación» del primer proyecto.
  2. Leer «Sobrecarga actual», «Sobrecarga tras nivelar» y «Tareas a mover», y la tabla.
  3. Marcar una tarea y pulsar «Aplicar marcadas (1)».
  4. Pulsar «Aplicar todo».
  5. Abrir «Nivelación» del segundo proyecto.
- **Esperado:**
  - Las tarjetas muestran horas y «{n} días-persona»; la tabla lista «Tarea», «Persona», «Antes», «Después» y «Retraso» («{n} días»); «Aplicar marcadas» está desactivado sin marcas.
  - Al aplicar aparece «Nivelación aplicada: {n} tareas movidas», las barras se actualizan y la propuesta se recalcula.
  - Si queda sobrecarga se lista en «Sobrecarga que queda» con «{h} / {capacidad} h» por persona y día.
  - Sin movimientos posibles se lee «Hay sobrecarga, pero ninguna tarea puede moverse dentro de su holgura» y sin sobrecarga «Nadie está sobrecargado», con la ayuda «Solo se retrasan tareas no críticas dentro de su holgura, sin mover a sus sucesoras ni alargar el proyecto.»
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-223 · Gantt: usuario externo
- **Ruta:** `/gantt` · **Rol:** subcontractor (se crea con UAT-ROL-001; la demo no trae ninguno) · **Tipo:** seguridad
- **Precondición:** Sesión de subcontractor.
- **Pasos:**
  1. Escribir `/gantt`.
- **Esperado:**
  - Pantalla de acceso prohibido (403), sin datos de la pantalla ni del menú.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-224 · Gantt en inglés y chino
- **Ruta:** `/gantt` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Proyecto con tareas; idioma cambiado desde el perfil.
- **Pasos:**
  1. Abrir el Gantt en inglés y en chino; recorrer las escalas, las pestañas del plan y el modal «Auto-planificar».
- **Esperado:**
  - Todo aparece traducido (menú «Gantt» / «甘特图»; meses y fechas en el idioma activo), sin claves ni texto en español.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-342 · Gantt de todos los proyectos con muchas tareas
- **Ruta:** `/gantt` · **Rol:** pm (ana.torres) · **Tipo:** rendimiento
- **Precondición:** Demo de 10 años (cientos de tareas en el rango).
- **Pasos:**
  1. Abrir «Gantt» con «Todos los proyectos» y contar el tiempo hasta ver las barras.
  2. Desplazarse hasta el final de la lista y volver arriba.
  3. Elegir un proyecto.
- **Esperado:**
  - Se ve en unos 2 segundos como mucho; las tareas salen bajo la cabecera de su proyecto (código y nombre) y arranca en hoy.
  - Al desplazarse, nombres y barras siguen alineados, sin huecos en blanco.
  - La ruta crítica, las fechas calculadas y las pestañas del plan aparecen al elegir un proyecto, no con «Todos los proyectos».
- **Resultado:** ☐ OK ☐ KO — notas:

## Gantt de épicas (`/epic-gantt`)

### UAT-PRY-053 · Ver el Gantt de épicas
- **Ruta:** `/epic-gantt` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con varias épicas con fechas y avance, y alguna dependencia entre ellas.
- **Pasos:**
  1. Abrir «Gantt de épicas» desde el menú y elegir el proyecto.
  2. Leer el título «Hoja de ruta con dependencias — {proyecto}» y el gráfico.
  3. Probar la escala de tiempo y arrastrar una barra.
- **Esperado:**
  - Cada épica es una fila con su barra entre sus fechas, el avance en % junto a la barra y flechas de las dependencias; hay escala «Día», «Semana», «Mes» y «Trimestre» y marca de hoy.
  - Las barras no se arrastran: las fechas se editan en «Épicas» y las dependencias con «Nueva dependencia».
  - Debajo aparece la lista «Dependencias ({n})» y la leyenda de tipos (FS, SS, FF, RE).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-225 · Gantt de épicas sin proyecto, sin épicas o sin fechas
- **Ruta:** `/epic-gantt` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Un proyecto sin épicas y otro con épicas sin fechas.
- **Pasos:**
  1. Abrir la pantalla sin elegir proyecto.
  2. Elegir el proyecto sin épicas.
  3. Elegir el proyecto con épicas sin fechas.
- **Esperado:**
  - Sin proyecto: «Selecciona un proyecto» con «Elige un proyecto para ver el Gantt de épicas y sus dependencias» y sin botón de dependencia.
  - Sin épicas: «Sin épicas» con «Crea épicas con fechas en la sección Épicas para verlas en el Gantt con dependencias.»
  - Sin fechas: «Asigna fechas de inicio y fin a las épicas para ver el roadmap visual con dependencias.»; la lista de dependencias sigue disponible.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-226 · Crear una dependencia entre épicas
- **Ruta:** `/epic-gantt` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con al menos tres épicas con fechas.
- **Pasos:**
  1. Pulsar «Nueva dependencia» (cabecera) para abrir «Nueva dependencia entre épicas».
  2. Elegir «Épica A» y «Épica B (depende de A)» y revisar que la segunda lista no ofrece la épica ya elegida como «Épica A».
  3. Elegir cada tipo («Fin → Inicio», «Inicio → Inicio», «Fin → Fin», «Relacionada») leyendo su descripción, poner un desfase y pulsar «Crear dependencia».
- **Esperado:**
  - Las descripciones son «B no empieza hasta que A termine», «B no empieza hasta que A empiece», «B no termina hasta que A termine» y «Sin bloqueo, solo vinculadas»; el botón está desactivado hasta elegir las dos épicas y dice «Creando...» mientras guarda.
  - La dependencia aparece en «Dependencias ({n})» con las dos épicas, el tipo y «+{n}d» y se dibuja como flecha en el Gantt.
  - La flecha va de A a B, en el Gantt y en la lista: con «Fin → Inicio», B no empieza hasta que A termina.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-227 · Dependencia entre épicas duplicada
- **Ruta:** `/epic-gantt` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Dependencia existente de la épica B sobre la A.
- **Pasos:**
  1. Abrir «Nueva dependencia» y elegir exactamente la misma pareja de épicas (y el mismo orden) que la dependencia existente.
  2. Pulsar «Crear dependencia».
  3. Pulsar «Cancelar» en un formulario a medio rellenar.
- **Esperado:**
  - Se lee «Esta dependencia ya existe» y no se duplica la fila.
  - «Cancelar» cierra el formulario sin crear nada.
  - Una épica no puede depender de sí misma (el formulario no la ofrece y el servidor responde «Una épica no puede depender de sí misma»).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-228 · Eliminar una dependencia entre épicas
- **Ruta:** `/epic-gantt` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Al menos una dependencia entre épicas.
- **Pasos:**
  1. En «Dependencias» pulsar el icono de papelera de una fila y, en «¿Eliminar dependencia?», cancelar.
  2. Repetir y confirmar.
- **Esperado:**
  - Al cancelar sigue; al confirmar desaparece la fila y la flecha del Gantt.
  - Sin dependencias se lee «Sin dependencias entre épicas. Las dependencias aparecen como flechas en el Gantt.» con el botón «Nueva dependencia».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-229 · El empleado ve el Gantt de épicas pero no cambia dependencias
- **Ruta:** `/epic-gantt` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Proyecto con épicas y dependencias.
- **Pasos:**
  1. Abrir la pantalla y elegir el proyecto.
  2. Buscar «Nueva dependencia» y la papelera de la lista.
- **Esperado:**
  - La consulta funciona.
  - No hay botón «Nueva dependencia» ni papeleras: solo dirección y PM gestionan épicas y sus dependencias (la API responde 403).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-230 · Gantt de épicas: usuario externo
- **Ruta:** `/epic-gantt` · **Rol:** subcontractor (se crea con UAT-ROL-001; la demo no trae ninguno) · **Tipo:** seguridad
- **Precondición:** Sesión de subcontractor.
- **Pasos:**
  1. Escribir `/epic-gantt`.
- **Esperado:**
  - Pantalla de acceso prohibido (403), sin datos de la pantalla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-231 · Gantt de épicas en inglés y chino
- **Ruta:** `/epic-gantt` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Épicas con dependencias; idioma cambiado desde el perfil.
- **Pasos:**
  1. Abrir la pantalla y el formulario de dependencia en inglés y en chino.
- **Esperado:**
  - Todo traducido (menú «Epic Gantt» / «史诗甘特图»), incluidos los tipos de dependencia y los estados vacíos, sin claves ni texto en español.
- **Resultado:** ☐ OK ☐ KO — notas:

## Épicas (`/epics`)

### UAT-PRY-054 · Lista y hoja de ruta
- **Ruta:** `/epics` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Proyecto con varias épicas de distintos estados y prioridades, con fechas, tareas enlazadas y color propio.
- **Pasos:**
  1. Abrir «Épicas» y elegir el proyecto en el selector.
  2. En la pestaña «Lista», leer las tarjetas de resumen y las filas.
  3. Pulsar la pestaña «Hoja de ruta».
- **Esperado:**
  - Aparecen las pestañas «Lista» y «Hoja de ruta» (solo si el proyecto tiene épicas) y cuatro tarjetas con el número de épicas «Abierta», «En progreso», «Hecha» y «Cancelada».
  - Cada fila muestra el color de la épica, título, estado, prioridad («Baja», «Media», «Alta», «Crítica»), descripción, fechas («{inicio} – {fin}» o «Sin fecha de fin»), «{n} tareas», «{n}% completadas» y una barra de avance; el avance sale de las tareas hechas.
  - «Hoja de ruta del proyecto — {proyecto}» dibuja una barra por épica sobre una cabecera de meses, con su color, el avance dentro de la barra y el % a la derecha; las mismas épicas que en la lista.
  - Un empleado no ve «Nueva épica» ni los iconos de editar y eliminar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-232 · Épicas sin proyecto o sin épicas
- **Ruta:** `/epics` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Un proyecto sin épicas.
- **Pasos:**
  1. Abrir «Épicas» sin elegir proyecto.
  2. Elegir el proyecto sin épicas.
- **Esperado:**
  - Sin proyecto: «Ningún proyecto seleccionado» con «Selecciona un proyecto para ver sus épicas.»; no hay «Nueva épica» ni exportar.
  - Sin épicas: «Sin épicas» con «No se han encontrado épicas para este proyecto.» y el botón «Nueva épica» (solo para quien puede crear); no aparecen las pestañas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-233 · Error al cargar las épicas
- **Ruta:** `/epics` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Cortar un momento la conexión con el servidor.
- **Pasos:**
  1. Elegir un proyecto en «Épicas».
  2. Restablecer la conexión y pulsar el botón de reintentar.
- **Esperado:**
  - Se muestra un estado de error con botón de reintentar (no una lista vacía que parezca correcta) y sin trazas técnicas.
  - Al reintentar se cargan las épicas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-055 · Crear y editar una épica
- **Ruta:** `/epics` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto elegido en «Épicas».
- **Pasos:**
  1. Pulsar «Nueva épica».
  2. En «Nueva épica» rellenar «Título de la épica», «Descripción», «Estado», «Prioridad», «Fecha de inicio», «Fecha de fin» y «Color», y pulsar «Nueva épica» (botón del formulario).
  3. En la fila de la épica pulsar el lápiz («Editar»), cambiar el título, el estado a «En progreso» y la prioridad, y pulsar «Guardar».
- **Esperado:**
  - El formulario se abre con estado «Abierta» y prioridad «Media» por defecto; mientras guarda el botón dice «Guardando...».
  - La épica aparece en la lista (y en la hoja de ruta si tiene fechas) con sus datos; la edición se refleja en la fila y en las tarjetas de resumen.
  - «Editar épica» abre el formulario con los datos actuales.
  - Crear y editar dejan cada uno una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-234 · Crear épica: título obligatorio y cancelar
- **Ruta:** `/epics` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Formulario «Nueva épica» abierto.
- **Pasos:**
  1. Dejar el título vacío y probar a guardar.
  2. Escribir un título y pulsar «Cancelar».
- **Esperado:**
  - Con el título vacío el botón está desactivado y no se crea nada (si el servidor rechazara algún campo, el error aparece junto a él).
  - «Cancelar» cierra el formulario sin crear la épica.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-235 · Color de la épica
- **Ruta:** `/epics` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Formulario de épica abierto.
- **Pasos:**
  1. Pulsar uno de los colores predefinidos y luego elegir uno propio con el selector de color.
  2. Guardar y mirar la lista y la hoja de ruta.
- **Esperado:**
  - El color elegido queda marcado; sin elegir ninguno se usa el morado por defecto.
  - La épica muestra su color en la lista (barra lateral, borde y barra de avance) y en su barra de la hoja de ruta.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-236 · Ficha de una épica: abrir y ver sus tareas
- **Ruta:** `/epics` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Épica con tareas enlazadas (algunas hechas) y otra sin tareas.
- **Pasos:**
  1. Pulsar sobre una fila de épica (también con Intro o la barra espaciadora con el foco en ella).
  2. Leer el avance y la lista de tareas.
  3. Cerrar y abrir la épica sin tareas.
  4. Pulsar el icono de editar de una épica (como pm) y comprobar que no se abre además la ficha.
- **Esperado:**
  - El título del modal es el de la épica; se lee «{hechas} de {total} tareas hechas» y cada tarea con su estado en texto.
  - La épica sin tareas muestra «Sin tareas enlazadas.»
  - El empleado no ve el selector para enlazar ni los botones «Quitar».
  - Los iconos de editar y eliminar no abren la ficha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-237 · Enlazar y quitar tareas de una épica
- **Ruta:** `/epics` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Épica abierta con ficha y tareas del proyecto sin enlazar.
- **Pasos:**
  1. En la ficha elegir una tarea en «Añadir una tarea del proyecto…» y pulsar «Enlazar».
  2. Pulsar «Quitar» en una tarea enlazada; en «Quitar la tarea de la épica» («La tarea «{tarea}» dejará de contar en el avance de la épica.») cancelar y repetir confirmando.
  3. Cerrar la ficha y mirar el % de la fila y de la hoja de ruta.
- **Esperado:**
  - «Enlazar» está desactivado sin tarea elegida; la tarea enlazada sale de la lista de elegibles y entra en la lista de la épica.
  - Al cancelar no se quita nada; al confirmar la tarea sale y el avance se recalcula.
  - El número de tareas y el % de la lista y de la hoja de ruta se actualizan.
  - Cada enlazado y desenlazado deja una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-238 · Eliminar una épica
- **Ruta:** `/epics` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Una épica sin tareas ni dependencias y otra con tareas enlazadas.
- **Pasos:**
  1. Pulsar el icono de eliminar de la primera, cancelar el aviso «¿Estás seguro? "{título}"?» y repetir confirmando.
  2. Pulsar eliminar en la segunda y confirmar.
- **Esperado:**
  - Al cancelar la épica sigue; al confirmar desaparece de la lista y de la hoja de ruta.
  - La segunda no se elimina: se lee «No se puede eliminar: {n} tareas, {n} dependencias».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha de la eliminación correcta.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-239 · Hoja de ruta con épicas sin fechas
- **Ruta:** `/epics` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Proyecto con épicas, ninguna con fechas.
- **Pasos:**
  1. Abrir la pestaña «Hoja de ruta».
- **Esperado:**
  - Se lee «No se han encontrado épicas para este proyecto.» sin barras; en «Lista» las épicas siguen visibles (sin línea de fechas).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-240 · Exportar la lista de épicas
- **Ruta:** `/epics` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con épicas.
- **Pasos:**
  1. Mirar la cabecera en «Lista» y en «Hoja de ruta».
  2. Usar el botón de exportación en «Lista».
- **Esperado:**
  - El botón de exportación está solo en «Lista» (y solo si hay épicas); el fichero lleva el prefijo «epics» y contiene lo que se ve, sin identificadores internos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-241 · Épicas: el empleado y el jefe de equipo solo consultan
- **Ruta:** `/epics` · **Rol:** employee (luis.vega) y team_lead (se crea con UAT-ROL-001) · **Tipo:** seguridad
- **Precondición:** Proyecto con épicas.
- **Pasos:**
  1. Como `luis.vega`, abrir «Épicas», elegir el proyecto y abrir una ficha.
  2. Repetir como team_lead.
- **Esperado:**
  - Ambos ven lista, hoja de ruta y fichas, pero sin «Nueva épica», sin iconos de editar y eliminar y sin enlazar o quitar tareas: escribir épicas es de dirección y PM.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-242 · Épicas: usuario externo
- **Ruta:** `/epics` · **Rol:** subcontractor (se crea con UAT-ROL-001; la demo no trae ninguno) · **Tipo:** seguridad
- **Precondición:** Sesión de subcontractor.
- **Pasos:**
  1. Escribir `/epics`.
- **Esperado:**
  - Pantalla de acceso prohibido (403), sin datos de la pantalla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-243 · Épicas en inglés y chino
- **Ruta:** `/epics` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Épicas de varios estados; idioma cambiado desde el perfil.
- **Pasos:**
  1. Abrir lista, hoja de ruta, formulario y ficha en inglés y en chino.
- **Esperado:**
  - Todo traducido (en chino «史诗», «列表», «路线图»), incluidos estados, prioridades y avisos, sin claves ni texto en español; los meses de la hoja de ruta siguen el idioma.
- **Resultado:** ☐ OK ☐ KO — notas:

## Entregables (`/deliverables`)

### UAT-PRY-056 · Ver entregables por proyecto y vista global
- **Ruta:** `/deliverables` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto de la demo con entregables en varios estados (planificado, en curso, entregado, aceptado) y otro proyecto con al menos un entregable.
- **Pasos:**
  1. Abrir «Entregables» desde el menú Proyectos (grupo de gobierno). Comprobar que la pestaña activa es «Por proyecto» y que se lee «Selecciona un proyecto» con «Elige un proyecto para consultar sus entregables».
  2. En «Proyecto» elegir un proyecto de la lista (se muestra «código — nombre»).
  3. Revisar las tarjetas de entregable: código, nombre, formato, descripción, «Planif.: …», «Entregado: …», «Aceptado: …», responsable, contacto del cliente y criterios de aceptación.
  4. Pulsar la pestaña «Vista global».
- **Esperado:**
  - En «Por proyecto» cada entregable muestra su estado («Planificado», «En curso», «En revisión», «Entregado», «Aceptado» o «Rechazado») y su fecha comprometida; solo se pintan las fechas que existen.
  - En «Vista global» una tabla con las columnas «Entregable», «Proyecto», «Responsable», «Planificado», «Entregado» y «Estado» lista los entregables de todos los proyectos, con el código del proyecto en la columna «Proyecto» y «—» donde falta el dato.
  - Mientras se carga la vista global se ve el indicador de carga, nunca «Sin entregables en la vista global».
  - En ningún sitio se ve un UUID ni un identificador interno.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-244 · Indicadores del proyecto (Total, Aceptados, Entregados, En retraso, Completado)
- **Ruta:** `/deliverables` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con 4 entregables: 1 «Aceptado», 1 «Entregado», 1 «En curso» con fecha planificada ya pasada y 1 «Planificado» futuro.
- **Pasos:**
  1. Abrir «Entregables» y elegir ese proyecto.
  2. Leer las cinco tarjetas de indicadores.
  3. Localizar el entregable con fecha pasada.
  4. Cambiar el estado del «Planificado» a «Entregado» (menú de estado de la tarjeta) y volver a leer las tarjetas.
- **Esperado:**
  - Al principio: «Total» 4, «Aceptados» 1, «Entregados» 1, «En retraso» 1 (en rojo) y «Completado» 50%.
  - El entregable con fecha pasada muestra la etiqueta «En retraso» y su fecha de «Planif.» en rojo.
  - Tras el cambio: «Entregados» 2 y «Completado» 75% (cuentan como completados los entregados y los aceptados).
  - Un proyecto sin entregables no muestra las tarjetas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-245 · Estados vacíos de entregables
- **Ruta:** `/deliverables` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Un proyecto sin ningún entregable.
- **Pasos:**
  1. Abrir «Entregables» sin elegir proyecto.
  2. Elegir el proyecto sin entregables.
  3. Si no hay entregables en ningún proyecto de la empresa (empresa nueva), pulsar «Vista global».
- **Esperado:**
  - Sin proyecto: «Selecciona un proyecto» / «Elige un proyecto para consultar sus entregables» y el botón «Nuevo entregable» de la cabecera no aparece.
  - Con el proyecto vacío: «Sin entregables» / «Este proyecto todavía no tiene entregables definidos» con el botón «Nuevo entregable».
  - En la vista global vacía: «Sin entregables en la vista global» / «No hay entregables registrados en ningún proyecto».
  - No hay errores ni indicadores con «NaN».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-246 · Crear un entregable
- **Ruta:** `/deliverables` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto seleccionado en «Por proyecto».
- **Pasos:**
  1. Pulsar «Nuevo entregable» (cabecera).
  2. Comprobar que «Crear entregable» está desactivado con el nombre vacío.
  3. Rellenar «Nombre *» («Informe de cierre UAT»), «Formato» («PDF»), «Fecha planificada», «Responsable» (una persona de la lista; por defecto «Sin asignar»), «Contacto cliente», «Descripción» y «Criterios de aceptación».
  4. Pulsar «Crear entregable».
- **Esperado:**
  - El modal «Nuevo entregable» se cierra y aparece la tarjeta con su código, nombre, formato, fecha «Planif.: …», responsable y criterios, en estado «Planificado».
  - Las tarjetas de indicadores suben en uno el «Total».
  - La vista global lo incluye.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción de escritura, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-247 · Editar un entregable
- **Ruta:** `/deliverables` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Entregable existente.
- **Pasos:**
  1. En su tarjeta pulsar el lápiz «Editar {nombre}».
  2. Comprobar que el modal «Editar entregable» trae los datos actuales.
  3. Cambiar el nombre y la fecha planificada y pulsar «Guardar».
  4. Repetir, vaciar «Nombre *» y observar el botón «Guardar».
- **Esperado:**
  - La tarjeta refleja el nuevo nombre y la nueva fecha sin recargar.
  - Con el nombre vacío «Guardar» está desactivado.
  - «Cancelar» cierra sin guardar.
  - Queda una entrada en la cadena de auditoría con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-248 · Cambiar el estado desde el menú de la tarjeta
- **Ruta:** `/deliverables` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Entregable «Planificado».
- **Pasos:**
  1. Pulsar el botón de estado de la tarjeta («Estado: Planificado. Cambiar estado»).
  2. Comprobar que el menú ofrece «Planificado», «En curso», «En revisión», «Entregado», «Aceptado» y «Rechazado».
  3. Elegir «En curso» y después «Entregado».
  4. Pulsar Escape con el menú abierto.
- **Esperado:**
  - Cada cambio actualiza la etiqueta de la tarjeta.
  - Al pasar a «Entregado» aparece «Entregado: {fecha de hoy}» y los botones «Aceptar» y «Rechazar».
  - Escape cierra el menú sin cambiar nada.
  - Cada cambio de estado deja una entrada en la cadena de auditoría con el estado anterior y el nuevo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-249 · No se acepta ni rechaza un entregable que no está entregado
- **Ruta:** `/deliverables` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Entregable en estado «En curso».
- **Pasos:**
  1. En el menú de estado de su tarjeta elegir «Aceptado».
  2. Repetir con «Rechazado».
  3. Comprobar que en esa tarjeta no existen los botones «Aceptar» ni «Rechazar».
- **Esperado:**
  - Un aviso «Solo se pueden aceptar o rechazar entregables ya entregados» y el estado no cambia.
  - Los botones «Aceptar» y «Rechazar» solo aparecen cuando el estado es «Entregado».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-057 · Aceptar o rechazar un entregable
- **Ruta:** `/deliverables` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Dos entregables en estado «Entregado» cuyo estado cambió `carlos.ruiz` (los entregó él, con su sesión), de forma que Ana no es quien los entregó.
- **Pasos:**
  1. Como `ana.torres`, abrir «Entregables» y elegir el proyecto.
  2. En el primero pulsar «Aceptar».
  3. En el segundo pulsar «Rechazar». En el cuadro «Rechazar entregable» («Indica el motivo del rechazo.») probar a confirmar con «Motivo del rechazo» vacío.
  4. Escribir un motivo y pulsar «Rechazar».
- **Esperado:**
  - El primero pasa a «Aceptado» y muestra «Aceptado: {fecha}»; sus botones «Aceptar» y «Rechazar» desaparecen.
  - Con el motivo vacío no se puede confirmar (campo obligatorio).
  - El segundo pasa a «Rechazado» y la tarjeta muestra el motivo escrito.
  - Las tarjetas de indicadores se actualizan («Aceptados» sube en uno).
  - Quedan dos entradas en la cadena de auditoría (Ajustes → Auditoría), una de aprobación y otra de rechazo (esta con el motivo), con el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-058 · Separación de funciones
- **Ruta:** `/deliverables` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Entregable que `ana.torres` ha pasado a «Entregado» con su propia sesión (es quien lo entregó).
- **Pasos:**
  1. Como `ana.torres`, localizar ese entregable en «Entregables».
  2. Pasar el ratón por «Aceptar» y «Rechazar».
  3. Cambiar su estado a «Aceptado» desde el menú de estado de la tarjeta.
- **Esperado:**
  - Los botones «Aceptar» y «Rechazar» están desactivados con la ayuda «Lo entregaste tú: lo acepta o rechaza otra persona (segregación de funciones)».
  - El intento por el menú de estado se rechaza (403) y el entregable sigue «Entregado».
  - La infracción queda registrada: evento en la cadena de auditoría y, con regla SoD de la empresa, en la pestaña «Violaciones» de GRC (`/settings/grc`).
  - Con `carlos.ruiz` el mismo entregable sí se puede aceptar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-250 · Eliminar un entregable
- **Ruta:** `/deliverables` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Entregable creado para la prueba.
- **Pasos:**
  1. Pulsar la papelera «Eliminar {nombre}».
  2. En «¿Eliminar este entregable?» cancelar; repetir y confirmar.
- **Esperado:**
  - Al cancelar no pasa nada; al confirmar desaparece de la lista, del indicador «Total» y de la vista global.
  - Queda una entrada en la cadena de auditoría con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-251 · Vista global: orden y exportación
- **Ruta:** `/deliverables` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Entregables de al menos dos proyectos con fechas y estados distintos.
- **Pasos:**
  1. Abrir la pestaña «Vista global».
  2. Pulsar la cabecera «Planificado» y luego «Estado»; pulsar otra vez para invertir el orden.
  3. Pulsar «Exportar Excel» de la cabecera de la pantalla.
- **Esperado:**
  - La tabla se ordena por la columna pulsada (ascendente y descendente) manteniendo cada fila íntegra.
  - Las filas en retraso muestran «En retraso» bajo el nombre y la fecha planificada en rojo.
  - Se descarga un Excel con las filas visibles; si la vista está vacía se lee «No hay una lista exportable en la vista actual.».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-059 · El empleado no entra
- **Ruta:** `/deliverables` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Escribir `/deliverables`.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún dato de la pantalla pedida.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-252 · RRHH no entra en Entregables
- **Ruta:** `/deliverables` · **Rol:** hr (rrhh@example.com) · **Tipo:** seguridad
- **Precondición:** Sesión como `rrhh@example.com`.
- **Pasos:**
  1. Comprobar que «Entregables» no está en el menú.
  2. Escribir `/deliverables`.
- **Esperado:**
  - La entrada no aparece en el menú y la dirección lleva a acceso prohibido (403): la pantalla es de dirección y PM.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-253 · Entregables en inglés y chino
- **Ruta:** `/deliverables` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Idioma cambiado desde el perfil.
- **Pasos:**
  1. Abrir «Entregables» en inglés y en chino, en «Por proyecto» (con un entregable «Entregado») y en la vista global.
  2. Abrir el modal «Nuevo entregable» y el cuadro de rechazo.
- **Esperado:**
  - Pestañas, estados, indicadores, columnas, botones, el aviso de segregación de funciones y los modales están traducidos (por ejemplo «Global view»).
  - No quedan textos en español ni claves sin traducir; las fechas y números usan el formato del idioma.
- **Resultado:** ☐ OK ☐ KO — notas:

## Control de cambios (`/changes`)

### UAT-PRY-254 · Recorrer las pestañas según el rol
- **Ruta:** `/changes` · **Rol:** pm (ana.torres) y admin · **Tipo:** funcional
- **Precondición:** Cambios de proyecto en varios estados.
- **Pasos:**
  1. Como `ana.torres`, abrir «Control de cambios» desde el menú Proyectos.
  2. Revisar las pestañas «Por proyecto», «Pendientes» (con contador) y «CAB y ventanas».
  3. Repetir como `admin`.
- **Esperado:**
  - Se ven tres pestañas; la pestaña «Pendientes» solo aparece a quien puede aprobar cambios (dirección y PM) y su contador coincide con las solicitudes enviadas o en revisión de todos los proyectos.
  - La cabecera muestra el botón «Nueva CR» (desactivado mientras no haya proyecto elegido) en «Por proyecto».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-060 · Solicitar un cambio
- **Ruta:** `/changes` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Rol pm; proyecto con tareas.
- **Pasos:**
  1. Abrir «Control de cambios» («Por proyecto») y elegir un proyecto en «Seleccionar proyecto...».
  2. Pulsar «Nueva CR».
  3. En «Nueva Solicitud de Cambio» rellenar «Título *», «Descripción *», «Justificación», elegir «Impacto» («Bajo», «Medio», «Alto» o «Crítico»), «Impacto en coste (€)», «Impacto en plazo (días)» e «Impacto en alcance».
  4. Pulsar «Crear CR».
- **Esperado:**
  - La solicitud aparece en la lista con su código (formato «CR-001»), título, descripción, el impacto elegido, «+coste», «+Nd» y el solicitante, en estado «Borrador».
  - Las tarjetas «Total CRs» suben en uno (las de «Aprobadas», «Coste adicional» y «Días adicionales» solo cuentan las aprobadas).
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-255 · Validación del formulario de solicitud de cambio
- **Ruta:** `/changes` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Proyecto elegido y modal «Nueva Solicitud de Cambio» abierto.
- **Pasos:**
  1. Pulsar «Crear CR» con todo vacío.
  2. Escribir un título pero dejar la descripción vacía y pulsar de nuevo.
  3. Poner «Impacto en coste» −5 y, en «Impacto en plazo (días)», 2,5.
  4. Corregir los valores y crear.
- **Esperado:**
  - Mensajes en rojo junto a cada campo: «El título es obligatorio», «La descripción es obligatoria», «El impacto en coste no puede ser negativo» y «Debe ser un número entero».
  - Un plazo negativo da «No puede ser negativo».
  - Nada se guarda hasta corregirlo; los mensajes desaparecen al escribir en el campo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-256 · Editar y enviar una solicitud en borrador
- **Ruta:** `/changes` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Solicitud en «Borrador».
- **Pasos:**
  1. En su tarjeta pulsar el lápiz «Editar la solicitud de cambio {código}».
  2. En «Editar CR — {código}» cambiar el título y el impacto y pulsar «Guardar».
  3. Pulsar «Enviar».
- **Esperado:**
  - La tarjeta muestra los cambios; tras «Enviar» el estado pasa a «Enviado», desaparecen el lápiz y «Enviar», y la solicitud aparece en «Pendientes» y en «CAB y ventanas».
  - El indicador «Pendientes» sube en uno.
  - Queda una entrada en la cadena de auditoría por la edición y otra por el envío, con el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-257 · Revisar: aprobar y rechazar con notas
- **Ruta:** `/changes` · **Rol:** pm (carlos.ruiz) · **Tipo:** funcional
- **Precondición:** Dos solicitudes «Enviado» pedidas por `ana.torres`.
- **Pasos:**
  1. Como `carlos.ruiz` abrir «Pendientes» y pulsar «Revisar» en la primera (salta a su proyecto y abre «Revisar CR — {código}»).
  2. Comprobar el resumen: título, descripción, «Impacto», «Coste adicional», «Días adicionales» y alcance.
  3. Pulsar «Aprobar».
  4. En la segunda pulsar «Revisar», dejar «Notas de resolución» vacío y pulsar «Rechazar».
  5. Escribir una nota y volver a pulsar «Rechazar».
- **Esperado:**
  - La primera pasa a «Aprobado» (se admite sin notas) y muestra el botón «Implementar».
  - El primer intento de rechazo da «Las notas de resolución son obligatorias al rechazar».
  - La segunda pasa a «Rechazado» y la tarjeta muestra la nota.
  - «Pendientes» baja en dos y los indicadores «Aprobadas», «Coste adicional» y «Días adicionales» suman solo la aprobada.
  - Quedan entradas en la cadena de auditoría con el usuario, la fecha y la decisión.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-258 · Implementar un cambio aprobado
- **Ruta:** `/changes` · **Rol:** pm (carlos.ruiz) · **Tipo:** funcional
- **Precondición:** Solicitud en «Aprobado».
- **Pasos:**
  1. En su tarjeta pulsar «Implementar».
- **Esperado:**
  - El estado pasa a «Implementado» y el botón desaparece; no se puede volver a implementar ni cambiar.
  - Queda una entrada en la cadena de auditoría con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-259 · Eliminar una solicitud de cambio
- **Ruta:** `/changes` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Una solicitud en «Borrador» y otra «Aprobado» o «Implementado».
- **Pasos:**
  1. Pulsar la papelera de la solicitud en borrador; en «¿Eliminar esta solicitud de cambio?» cancelar y repetir confirmando.
  2. Pulsar la papelera de la aprobada y confirmar.
- **Esperado:**
  - La de borrador desaparece de la lista y de los indicadores.
  - Con la aprobada se lee «No se puede eliminar una CR aprobada o implementada» y sigue en la lista.
  - El borrado deja una entrada en la cadena de auditoría con el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-260 · Estados vacíos de cambios
- **Ruta:** `/changes` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Un proyecto sin solicitudes y ninguna solicitud pendiente en la empresa.
- **Pasos:**
  1. Abrir «Por proyecto» sin elegir proyecto.
  2. Elegir el proyecto vacío.
  3. Abrir «Pendientes» y «CAB y ventanas».
- **Esperado:**
  - Sin proyecto: «Selecciona un proyecto» / «Elige un proyecto para ver y gestionar sus solicitudes de cambio».
  - Proyecto vacío: «Sin solicitudes de cambio» / «Este proyecto no tiene CRs registradas» con botón «Nueva CR»; no se muestran indicadores ni «Exportar Excel».
  - «Pendientes»: «Sin pendientes» / «No hay solicitudes de cambio pendientes de revisión».
  - CAB: «Sin CRs pendientes de votación» y «Sin ventanas programadas».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-261 · Pendientes: revisar desde la lista global
- **Ruta:** `/changes` · **Rol:** pm (carlos.ruiz) · **Tipo:** funcional
- **Precondición:** Solicitudes enviadas en al menos dos proyectos.
- **Pasos:**
  1. Abrir la pestaña «Pendientes».
  2. Leer la línea superior de cada tarjeta.
  3. Pulsar «Revisar» en una.
  4. Pulsar «Exportar Excel».
- **Esperado:**
  - Cada tarjeta muestra «código de proyecto · nombre del proyecto · código de la solicitud», título, impacto, coste y días.
  - «Revisar» cambia a «Por proyecto» con ese proyecto seleccionado y abre el cuadro de revisión.
  - El Excel contiene las solicitudes pendientes visibles.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-262 · CAB: votar y ver mi voto
- **Ruta:** `/changes` · **Rol:** pm (carlos.ruiz) · **Tipo:** funcional
- **Precondición:** Solicitud «Enviado» pedida por `ana.torres` y sin votos.
- **Pasos:**
  1. Abrir «CAB y ventanas».
  2. Localizar la solicitud en «CRs pendientes de votación CAB ({n})»; revisar proyecto, código, título, impacto, coste, plazo y solicitante.
  3. Pulsar «Aprobar».
  4. Como `admin` abrir la misma pestaña y pulsar «Rechazar».
- **Esperado:**
  - Tras votar, en lugar de los botones aparece «Has votado: a favor» y el contador de votos a favor sube a 1 (el texto accesible dice «1 votos a favor, 0 en contra»).
  - La solicitud pasa de «Enviado» a «En revisión» con el primer voto.
  - El segundo voto muestra «Has votado: en contra» y el contador de «en contra» sube a 1.
  - Votar no aprueba ni rechaza el cambio por sí solo: sigue pendiente hasta que se cierre.
  - Cada voto deja una entrada en la cadena de auditoría con el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-061 · Pendientes y votos del CAB
- **Ruta:** `/changes` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** Solicitud «En revisión» con 2 votos a favor y 1 en contra.
- **Pasos:**
  1. Como `admin` abrir «CAB y ventanas».
  2. En la solicitud pulsar «Cerrar: Aprobada» (a favor de la mayoría).
  3. Con otra solicitud con 1 voto a favor y 1 en contra (empate), pulsar «Cerrar: Aprobada».
  4. En «Motivo de la decisión» («La decisión no sigue la votación (1 a favor, 1 en contra).») probar a confirmar vacío y después con motivo.
  5. Abrir «Pendientes» y «Por proyecto» para ver el resultado.
- **Esperado:**
  - El cierre a favor de la mayoría no pide motivo y la solicitud pasa a «Aprobado».
  - Una decisión que va contra el recuento o con empate exige «Motivo» (no se puede confirmar vacío); con motivo se cierra.
  - Las solicitudes cerradas salen de la lista del CAB y de «Pendientes».
  - Queda una entrada en la cadena de auditoría con la decisión, el motivo y el recuento de votos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-263 · Solo dirección cierra la votación del CAB
- **Ruta:** `/changes` · **Rol:** pm (carlos.ruiz) · **Tipo:** seguridad
- **Precondición:** Solicitud «En revisión» en la pestaña CAB.
- **Pasos:**
  1. Como `carlos.ruiz` abrir «CAB y ventanas».
  2. Buscar los botones «Cerrar: Aprobada» y «Cerrar: Rechazada».
- **Esperado:**
  - Solo se ven «Aprobar», «Rechazar» y «Abstener»; los botones de cierre no aparecen (los ve dirección).
  - Si se fuerza el cierre por la API, el servidor responde 403.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-264 · Abstenerse y no poder repetir el voto
- **Ruta:** `/changes` · **Rol:** pm (carlos.ruiz) · **Tipo:** funcional
- **Precondición:** Solicitud en el CAB que `carlos.ruiz` aún no ha votado.
- **Pasos:**
  1. Pulsar «Abstener».
  2. Recargar la pantalla.
- **Esperado:**
  - Se lee «Has votado: abstención» y los botones de voto no vuelven a aparecer, tampoco tras recargar.
  - El contador de a favor y en contra no cambia.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-265 · Ventanas de mantenimiento
- **Ruta:** `/changes` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Ventanas de mantenimiento creadas (de la demo o desde la API/ITSM) en entornos distintos.
- **Pasos:**
  1. Abrir «CAB y ventanas».
  2. Revisar la columna «Ventanas de mantenimiento».
- **Esperado:**
  - Se listan las próximas ventanas, ordenadas por fecha, con su nombre, el intervalo «inicio → fin» con fecha y hora y el entorno con su texto («Producción», «Preproducción» o «Todos los entornos»).
  - «Ver también las pasadas» añade las terminadas y «Solo las próximas» las quita. Ana no ve crear, editar ni borrar: es de administración (UAT-PRY-348).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-062 · No aprobar el propio cambio
- **Ruta:** `/changes` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Solicitud «Enviado» pedida por `ana.torres`.
- **Pasos:**
  1. Como `ana.torres` abrir «Pendientes» y pulsar «Revisar» en esa solicitud; pulsar «Aprobar».
  2. En «CAB y ventanas» intentar votar «Aprobar» en la misma solicitud.
- **Esperado:**
  - Ambos intentos se rechazan (403) con el aviso «Segregación de funciones: no puedes aprobar lo que has pedido tú» y la solicitud sigue «Enviado».
  - La infracción queda registrada (evento en la cadena de auditoría y, con regla SoD, en «Violaciones» de GRC).
  - Con `carlos.ruiz` la misma solicitud sí se puede revisar y votar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-266 · Cambios: el estado no admite saltos
- **Ruta:** `/changes` · **Rol:** pm (carlos.ruiz) · **Tipo:** negativo
- **Precondición:** Solicitud ya «Aprobado» o «Rechazado», con otra sesión de navegador mostrando todavía la lista con el estado anterior («Enviado»).
- **Pasos:**
  1. En la sesión desactualizada pulsar «Revisar» y «Aprobar» sobre la solicitud que ya está resuelta.
- **Esperado:**
  - El servidor responde con un aviso comprensible («Solo se pueden revisar solicitudes de cambio enviadas» o «La solicitud de cambio no puede pasar de «…» a «…»») y el estado no cambia.
  - No se ven trazas ni códigos técnicos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-267 · Exportar la lista de cambios
- **Ruta:** `/changes` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con varias solicitudes.
- **Pasos:**
  1. En «Por proyecto» con proyecto elegido pulsar «Exportar Excel».
  2. Abrir «CAB y ventanas» y comprobar la cabecera.
- **Esperado:**
  - Se descarga un Excel con las solicitudes de la lista (código, título, impacto, estado…).
  - El botón solo aparece cuando hay lista exportable (no en el estado vacío ni en la pestaña CAB).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-063 · El empleado no entra
- **Ruta:** `/changes` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Escribir `/changes`.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún dato de la pantalla pedida.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-268 · El jefe de equipo y RRHH no ven Pendientes ni entran
- **Ruta:** `/changes` · **Rol:** team_lead (creado con UAT-ROL-001) y hr (rrhh@example.com) · **Tipo:** seguridad
- **Precondición:** Persona con rol team_lead creada con UAT-ROL-001; sesión como `rrhh@example.com`.
- **Pasos:**
  1. Con cada una, comprobar si «Control de cambios» está en el menú.
  2. Escribir `/changes`.
- **Esperado:**
  - La entrada no aparece en el menú y la dirección lleva a acceso prohibido (403): la pantalla es de dirección y PM.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-269 · Control de cambios en inglés y chino
- **Ruta:** `/changes` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Idioma cambiado desde el perfil.
- **Pasos:**
  1. Abrir las tres pestañas en inglés y en chino, con una solicitud en cada estado.
  2. Abrir «Nueva CR» y «Revisar».
- **Esperado:**
  - Pestañas, estados, impactos, indicadores, botones, votos, entornos de las ventanas y mensajes de validación están traducidos (por ejemplo «CAB and windows»).
  - No quedan textos en español ni claves sin traducir.
- **Resultado:** ☐ OK ☐ KO — notas:

## Firma electrónica (`/esign`)

### UAT-PRY-270 · Ver el panel de firma electrónica
- **Ruta:** `/esign` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** Varias solicitudes de firma en estados distintos (borrador, enviada, completada, rechazada, anulada). Ningún proveedor de firma configurado.
- **Pasos:**
  1. Abrir «Firma electrónica» desde el menú Proyectos.
  2. Revisar las etiquetas de proveedor, el aviso y las cuatro tarjetas.
  3. Revisar la tabla.
- **Esperado:**
  - Se leen «DocuSign no configurado» y «Adobe Sign no configurado» y el aviso «Ningún proveedor de firma configurado (DocuSign o Adobe Sign).» con enlace a Ajustes → Firma electrónica.
  - Las tarjetas «Total», «Completadas», «Pendientes» (enviadas o entregadas, en ámbar si hay) y «Rechazadas» (en rojo si hay) son coherentes con la lista.
  - La tabla tiene las columnas «Asunto», «Proveedor», «Firmantes» (por ejemplo «1/2 firmados»), «Estado», «Enviado» y «Vence»; una fecha de vencimiento pasada se ve resaltada.
  - La más reciente aparece primero y no se ve ningún UUID.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-064 · Crear una solicitud de firma
- **Ruta:** `/esign` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** Documento existente en Documentos; ningún proveedor de firma configurado (modo manual).
- **Pasos:**
  1. Pulsar «Nueva solicitud».
  2. En «Nueva solicitud de firma» elegir «Documento *» («Selecciona un documento...»), escribir «Asunto *» y «Mensaje (opcional)».
  3. Dejar «Proveedor» en «Manual (sin integración)» y «Válido (días)» en 7.
  4. En «Firmantes *» rellenar nombre, email y orden del primero; pulsar «Añadir» y rellenar un segundo firmante con orden 2.
  5. Pulsar «Solicitar firma».
- **Esperado:**
  - El modal se cierra y la solicitud aparece arriba con su asunto, proveedor «Manual», «0/2 firmados», estado «Borrador» (en modo manual no se envía nada fuera: el documento se firma fuera de la aplicación y se anota aquí) y «Vence» a 7 días.
  - Las tarjetas «Total» sube en uno.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-271 · Validación del formulario de firma
- **Ruta:** `/esign` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** Modal «Nueva solicitud de firma» abierto.
- **Pasos:**
  1. Pulsar «Solicitar firma» sin rellenar nada.
  2. Elegir documento y asunto, dejar un firmante con nombre pero sin email y pulsar de nuevo.
  3. Con un único firmante comprobar que no hay botón para quitarlo; añadir otro y quitarlo con la X.
  4. Poner «Válido (días)» 0 o 45.
- **Esperado:**
  - Se lee «Por favor completa todos los campos obligatorios» (con el icono de aviso) y no se crea nada.
  - La X solo existe cuando hay más de un firmante.
  - El campo «Válido (días)» admite entre 1 y 30; fuera de ese rango no se guarda un valor erróneo.
  - Si el servidor falla se lee «Error al crear la solicitud de firma» o su mensaje, sin trazas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-272 · Firmar en modo manual y completar la solicitud
- **Ruta:** `/esign` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** Solicitud manual «Borrador» con dos firmantes sin firmar.
- **Pasos:**
  1. Pulsar el asunto de la solicitud para abrir «Detalles de firma».
  2. Revisar proveedor, mensaje y la lista «Firmantes» (nombre, email y «· Orden n»).
  3. Pulsar «Marcar firmado» en el primer firmante.
  4. Reabrir el detalle, pulsar «Marcar firmado» en el segundo.
- **Esperado:**
  - Tras el primero el firmante muestra «Firmado {fecha}», la tabla pasa a «1/2 firmados» y el estado sigue sin completar.
  - Tras el segundo la solicitud pasa a «Completado» y las tarjetas «Completadas» suben en uno y «Pendientes» no la cuenta.
  - Cada firma manual deja una entrada en la cadena de auditoría con la acción de firma manual, el correo del firmante, quién la registró, la IP, el agente y la huella SHA-256 del documento.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-065 · Seguimiento y anulación
- **Ruta:** `/esign` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** Solicitud en «Borrador» o «Enviado» y otra «Completado».
- **Pasos:**
  1. Revisar el estado y el contador de firmantes de cada solicitud.
  2. En la solicitud abierta pulsar «Anular» y, en «¿Anular esta solicitud?», cancelar; repetir confirmando.
  3. Comprobar la solicitud completada.
  4. Abrir el detalle de la anulada y pulsar «Marcar firmado».
- **Esperado:**
  - El botón «Anular» solo aparece en solicitudes «Borrador», «Enviado» y «Entregado», no en las completadas, rechazadas ni anuladas.
  - Tras confirmar, el estado pasa a «Anulado» y la solicitud deja de contar como pendiente.
  - Una solicitud anulada no admite más firmas: el intento se rechaza y el estado no cambia.
  - Queda una entrada en la cadena de auditoría con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-273 · Solo quien la creó o un responsable anula la solicitud
- **Ruta:** `/esign` · **Rol:** admin (anula) y pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Solicitud creada por `admin`.
- **Pasos:**
  1. Como `ana.torres` abrir «Firma electrónica».
  2. Comprobar si la solicitud de `admin` aparece en su lista.
  3. Como `ana.torres` mirar las tarjetas de totales y buscar «Nueva solicitud» y «Anular».
- **Esperado:**
  - La lista de `ana.torres` solo muestra las solicitudes creadas por esa misma persona (la de `admin` no aparece) y las tarjetas cuentan exactamente las de la lista.
  - Crear, anular y marcar firmas es de dirección: a `ana.torres` no se le ofrecen esos botones (la API responde 403).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-274 · Proveedor sin conectar: cae a modo manual
- **Ruta:** `/esign` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** DocuSign y Adobe Sign sin credenciales.
- **Pasos:**
  1. Crear una solicitud con «Proveedor» DocuSign y otra con Adobe Sign.
  2. Abrir cada detalle.
- **Esperado:**
  - Ambas se crean en estado «Borrador» (no se envían fuera: modo manual) y el detalle ofrece «Marcar firmado» en los firmantes.
  - En la tabla el proveedor se lee «DocuSign» y «Adobe» respectivamente.
  - Con un proveedor configurado pero sin autorización completada se lee que el proveedor no está conectado y que hay que completar la autorización.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-275 · Estado vacío y error de carga de la firma
- **Ruta:** `/esign` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** Empresa sin solicitudes de firma; después, cortar un momento la conexión con el servidor.
- **Pasos:**
  1. Abrir «Firma electrónica».
  2. Con la conexión cortada recargar.
  3. Restaurar la conexión y pulsar el botón de reintentar.
- **Esperado:**
  - Estado vacío «Sin solicitudes de firma» / «Todavía no hay solicitudes de firma electrónica. Crea una con «Nueva solicitud».» con botón «Nueva solicitud».
  - Con el servidor caído aparece un estado de error con opción de reintentar, sin trazas técnicas; al reintentar se carga la lista.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-066 · El empleado no entra
- **Ruta:** `/esign` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Escribir `/esign`.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún dato de la pantalla pedida.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-276 · Firma electrónica en inglés y chino
- **Ruta:** `/esign` · **Rol:** admin · **Tipo:** i18n
- **Precondición:** Idioma cambiado desde el perfil.
- **Pasos:**
  1. Abrir el panel, el modal «Nueva solicitud de firma» y un detalle en inglés y en chino.
- **Esperado:**
  - Tarjetas, columnas, estados (Borrador, Enviado, Completado, Anulado…), mensajes de validación y botones están traducidos.
  - No quedan textos en español ni claves sin traducir; las fechas usan el formato del idioma.
- **Resultado:** ☐ OK ☐ KO — notas:

## Demanda (`/demand`)

### UAT-PRY-277 · Pestañas de la pantalla y aviso sin tipos
- **Ruta:** `/demand` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** Empresa sin tipos de solicitud configurados (antes de cargar la plantilla piloto) y, en otra pasada, con ella cargada.
- **Pasos:**
  1. Abrir «Demanda» desde el menú. Leer el título y el subtítulo.
  2. Mirar el aviso superior y las pestañas.
  3. Cargar la plantilla piloto en Ajustes → Aprobaciones y políticas → Flujos de demanda y volver.
- **Esperado:**
  - El título es «Solicitudes de demanda» con el subtítulo «Expedientes del flujo de demanda: decide, documenta y sigue cada fase».
  - Sin tipos se lee «Aún no hay tipos de solicitud: hasta que se definan sus tipos y flujos no se pueden abrir solicitudes.» con enlace a Configuración (solo para quien puede abrirla).
  - Hay dos pestañas, «Mis solicitudes» (la que se abre primero) y «Todas las solicitudes»; el botón «Nueva solicitud» está siempre en la cabecera.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-067 · Crear una solicitud de demanda
- **Ruta:** `/demand` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Plantilla piloto de demanda cargada; al menos un tipo de solicitud ofrecido al operador.
- **Pasos:**
  1. Abrir «Demanda» (pestaña «Mis solicitudes») y pulsar «Nueva solicitud».
  2. En el modal («Registra una solicitud en nombre de un cliente o interna») elegir «Tipo» y escribir «Título».
  3. Observar si aparecen «Sobre qué se pide», «Proyecto» y los campos propios del tipo, y comprobar que no existe «En nombre de».
  4. Pulsar «Guardar borrador».
- **Esperado:**
  - Se lee «Solicitud creada» y se abre su expediente con su código, el estado «Borrador» y los botones «Enviar» y «Retirar».
  - Al volver («Volver») aparece en «Mis solicitudes» con su código, tipo, estado y solicitante.
  - Luis no ve «En nombre de» (solo dirección y PM).
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-278 · Nueva solicitud: validaciones y envío directo
- **Ruta:** `/demand` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Tipo de solicitud con campos obligatorios para enviar y que exige proyecto.
- **Pasos:**
  1. Abrir «Nueva solicitud» y comprobar «Guardar borrador» y «Enviar» sin elegir tipo.
  2. Elegir el tipo y escribir título; mirar el texto bajo los campos.
  3. Dejar el proyecto sin elegir y comprobar los botones.
  4. Elegir proyecto y rellenar los campos obligatorios; pulsar «Enviar».
- **Esperado:**
  - Sin tipo o título ambos botones están desactivados.
  - Con título pero faltando campos obligatorios para enviar se lee «Para enviar, completa los campos obligatorios.» y «Enviar» sigue desactivado (el borrador sí se puede guardar).
  - Si el tipo exige proyecto, sin proyecto no se puede guardar ni enviar.
  - Al completar todo, «Enviar» crea la solicitud, se lee «Solicitud enviada» y el expediente aparece «En curso» con su fase.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-279 · Nueva solicitud sobre un servicio o un activo
- **Ruta:** `/demand` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Tipo de solicitud con ámbitos «Un servicio» y «Un activo» (si ningún tipo los tiene, marcar el caso como no aplicable). Servicios en el catálogo y activos en el CMDB.
- **Pasos:**
  1. En «Nueva solicitud» elegir ese tipo.
  2. En «Sobre qué se pide» elegir «Un servicio»; abrir «Referencia (servicio o activo)».
  3. Cambiar a «Un activo» y repetir; probar con «Nada concreto».
- **Esperado:**
  - La referencia lista servicios del catálogo o activos del CMDB según el ámbito, por nombre (no por identificador), y es obligatoria para esos dos ámbitos.
  - Con «Un proyecto» se pide «Proyecto»; con «Nada concreto» no se pide ninguna referencia.
  - El expediente creado enseña el proyecto o «Iniciativa independiente» según corresponda.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-280 · Crear una solicitud en nombre de otra persona
- **Ruta:** `/demand` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Plantilla piloto cargada.
- **Pasos:**
  1. En «Nueva solicitud» elegir tipo y título.
  2. Abrir «En nombre de» («Opcional: queda registrado quién la registró.») y elegir a `luis.vega`.
  3. Guardar el borrador y, desde el expediente, leer el solicitante.
  4. Entrar como `luis.vega` y abrir «Mis solicitudes».
- **Esperado:**
  - El expediente indica como «Solicitante» a Luis Vega y queda registrado que la creó Ana.
  - La solicitud aparece en «Mis solicitudes» de Luis; Luis puede enviarla y retirarla.
  - Queda una entrada en la cadena de auditoría con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-068 · Ver todas y las pendientes para mí
- **Ruta:** `/demand` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Varias solicitudes de personas distintas, alguna con un paso que Ana debe decidir.
- **Pasos:**
  1. Abrir «Demanda» y pulsar la pestaña «Todas las solicitudes».
  2. Revisar la tabla: «Código», «Título», «Tipo», «Estado», «Fase», «Proyecto», «Solicitante» y «Plazo».
  3. Marcar la casilla «Pendientes para mí».
  4. Volver a «Mis solicitudes».
- **Esperado:**
  - «Todas las solicitudes» lista los expedientes de la empresa, del más reciente al más antiguo, con el estado como etiqueta de color, la fase actual o «—», el proyecto o «Iniciativa independiente» y, en «Plazo», la fecha con la etiqueta «En plazo», «Cerca del plazo», «Vencido» o «Pausado».
  - Con «Pendientes para mí» marcada solo quedan los expedientes abiertos en los que Ana puede decidir ahora un paso; sin ninguno se lee «Sin solicitudes» / «Aquí aparecen las solicitudes de clientes, clientes internos y operadores.».
  - «Mis solicitudes» muestra solo las que Ana ha pedido y no tiene filtros.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-281 · Métricas de la demanda
- **Ruta:** `/demand` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Expedientes en estados y fases distintos, alguno con el plazo vencido.
- **Pasos:**
  1. Abrir «Todas las solicitudes».
  2. Leer las tarjetas sobre la tabla.
  3. Contrastarlas con la tabla filtrando por estado.
- **Esperado:**
  - Aparecen «Total», «Abiertas», «Pendientes de información», «Estancadas (plazo vencido)», «En riesgo de plazo», «Vías rápidas con bypass», «Tiempo efectivo medio (h)», «Pendientes para mí», «Por estado» y «Por fase».
  - «Por estado» y «Por fase» listan cada estado o fase con su recuento y los estados con su nombre («En curso», «Aprobada»…), no con claves técnicas.
  - Los números coinciden con lo que muestra la tabla; sin expedientes cerrados el tiempo efectivo medio se lee «—».
  - «Mis solicitudes» no muestra las tarjetas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-282 · Filtrar y buscar en todas las solicitudes
- **Ruta:** `/demand` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Expedientes de varios tipos, fases y estados.
- **Pasos:**
  1. En «Todas las solicitudes» elegir «Filtrar por estado» → «En curso».
  2. Añadir «Filtrar por fase» con una de las fases listadas y «Filtrar por tipo».
  3. Volver a «Todos los estados», «Todas las fases» y «Todos los tipos».
  4. Escribir parte de un título o de un código en «Buscar» y pulsar «Buscar» (o Intro).
  5. Buscar un texto inexistente.
- **Esperado:**
  - El filtro de estado ofrece «Todos los estados», «Borrador», «En curso», «Pendiente de información», «En espera», «Aprobada», «Rechazada», «Retirada» y «Ejecutada».
  - Los filtros se combinan (Y) y la tabla se actualiza.
  - La búsqueda encuentra por título o código, sin distinguir mayúsculas.
  - Sin coincidencias: «Sin solicitudes».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-283 · Abrir un expediente y su dirección
- **Ruta:** `/demand?id=…` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Expediente en curso.
- **Pasos:**
  1. En la tabla pulsar el título de un expediente.
  2. Revisar la cabecera.
  3. Copiar la dirección del navegador, abrirla en otra pestaña y recargar.
  4. Pulsar «Volver».
- **Esperado:**
  - Se abre el expediente: «código · tipo», título, «Proyecto: …» o «Iniciativa independiente», «Solicitante: …», el origen (por ejemplo «Operador» o «Portal de clientes»), el estado, el plazo, «Fase actual: …» y «Vence: …».
  - Si ha habido pausas por información se leen «Horas efectivas» y «Horas en pausa».
  - La dirección con `?id=` reabre el mismo expediente.
  - «Volver» regresa a la lista; no se ve ningún identificador interno en pantalla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-069 · Detalle, fases y votos
- **Ruta:** `/demand` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Expediente «En curso» con un paso abierto del que Ana es responsable (por ejemplo la fase «Estudio» de la plantilla piloto) y otro paso con varios votantes.
- **Pasos:**
  1. Abrir el expediente y leer la línea «Fases».
  2. En el paso abierto leer su nombre, estado, responsable y los botones de decisión disponibles.
  3. Pulsar «Aprobar».
  4. En el cuadro («Aprobar · {paso}», con el nombre de la fase debajo) escribir una justificación y pulsar «Aprobar».
- **Esperado:**
  - Cada fase muestra su nombre, «estado · tipo» («Hecha», «Actual», «Pendiente» o «Saltada» · «Solicitud», «Trabajo», «Revisión», «Aprobación», «Puerta» o «Comité») y sus pasos con «Pendiente», «Abierto», «Aprobado», «Completado», «Rechazado», «Saltado» o «En espera».
  - Se lee «Decisión registrada» y el paso muestra quién decidió y cuándo, con la justificación; el expediente avanza a la fase siguiente.
  - En un paso con varios votantes se lee «Votos: …» con el recuento; quien ya ha votado no ve de nuevo los botones.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) y una línea en la pestaña «Historial» con la decisión, la persona y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-284 · Decisiones que exigen justificación y devolver a una fase
- **Ruta:** `/demand` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Expediente en una fase posterior a la primera, con un paso abierto del que Ana es responsable y que ofrece «Rechazar», «Devolver» y «Pedir información».
- **Pasos:**
  1. Pulsar «Rechazar»: el cuadro lleva «Justificación» («Obligatoria: queda en el historial inmutable con tu nombre.»). Comprobar el botón con el texto vacío.
  2. Cerrar y pulsar «Devolver»: comprobar «Devolver a la fase» y la justificación.
  3. Confirmar la devolución a una fase anterior con justificación.
  4. En otro expediente pulsar «Pedir información» con justificación.
- **Esperado:**
  - «Rechazar», «Devolver», «Pedir información», «Saltar» y «En espera» no se pueden confirmar sin justificación; «Aprobar» o «Completar» la tienen opcional («Opcional. Queda en el historial inmutable.»).
  - «Devolver a la fase» solo ofrece fases anteriores (si no hay, «No hay fases anteriores a las que devolver.»).
  - Tras devolver, el expediente vuelve a la fase elegida; tras pedir información pasa a «Pendiente de información», con el aviso «Pendiente de información: el expediente espera la respuesta del solicitante y el reloj del plazo está parado.» y el plazo marcado «Pausado».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-285 · Vía rápida y comité
- **Ruta:** `/demand` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Expediente cuyo flujo ofrece «Vía rápida» y «A comité» y que supera los umbrales de comité (por ejemplo, importe alto).
- **Pasos:**
  1. Pulsar «Vía rápida».
  2. Leer el aviso del cuadro y confirmar con justificación.
  3. En otro expediente pulsar «A comité».
- **Esperado:**
  - El cuadro muestra «Vía rápida con umbrales superados: se registra como bypass del comité» (con los motivos) y exige justificación.
  - En «Historial» la línea lleva la etiqueta «bypass» y la tarjeta «Vías rápidas con bypass» de «Todas las solicitudes» sube.
  - «A comité» lleva el expediente a la fase de comité.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-286 · Enviar un borrador y retirar una solicitud
- **Ruta:** `/demand` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Un borrador de Luis y una solicitud suya «En curso».
- **Pasos:**
  1. Abrir el borrador y pulsar «Enviar».
  2. Abrir la solicitud en curso y pulsar «Retirar».
  3. En «Motivo de la retirada (opcional)» escribir un motivo y confirmar.
- **Esperado:**
  - Tras «Enviar» se lee «Solicitud enviada» y pasa a «En curso» con su fase.
  - Tras «Retirar» se lee «Solicitud retirada», el estado es «Retirada» y desaparecen «Retirar» y «Enviar».
  - Solo el solicitante ve «Retirar»; una solicitud ya aprobada, rechazada, retirada o ejecutada no la ofrece.
  - Ambos cambios dejan su entrada en la cadena de auditoría con el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-287 · Ficha: editar campos y versiones
- **Ruta:** `/demand` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Expediente abierto con campos editables en la fase actual, y al menos un campo marcado «crítico».
- **Pasos:**
  1. En la pestaña «Ficha» cambiar un campo crítico y el «Título», escribir una «Nota del cambio» y pulsar «Guardar ficha».
  2. Abrir la pestaña «Versiones de campos».
  3. Volver a «Ficha» sin cambiar nada y mirar el botón.
- **Esperado:**
  - Se lee «Ficha guardada»; los campos muestran las marcas «crítico», «obligatorio ahora» o «del cliente» según corresponda.
  - «Guardar ficha» solo está activo si hay cambios.
  - «Versiones de campos» muestra, por campo crítico, una tabla con «Origen» («Original del cliente», «Cliente», «Solicitante» o «Refinado interno»), «Valor», «Fase», «Autor» y «Fecha»; el valor original se conserva.
  - Los campos no editables se ven como texto; si el cliente tiene la ficha bloqueada se lee «La ficha está bloqueada para el cliente: solo puede comentar y añadir anexos registrados.»
  - Queda una entrada en la cadena de auditoría con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-288 · Historial inmutable y comprobación de integridad
- **Ruta:** `/demand` · **Rol:** pm (ana.torres) · **Tipo:** auditoría
- **Precondición:** Expediente con varias decisiones.
- **Pasos:**
  1. Abrir la pestaña «Historial» (con su contador).
  2. Leer el aviso superior, la etiqueta de integridad y cada línea.
- **Esperado:**
  - Se lee «Registro inmutable: cada decisión queda con su autor, rol, fecha y justificación.» y la etiqueta «Log íntegro» en verde.
  - Cada línea muestra la decisión (por ejemplo «Creada», «Enviada», «Aprobar»), el recorrido «fase → fase», el paso, quién («operador», «cliente» o «sistema»), su rol, la fecha y la justificación.
  - Un expediente sin movimientos dice «Sin movimientos todavía».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-289 · Documentos del expediente
- **Ruta:** `/demand` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Expediente abierto; un fichero pequeño de prueba.
- **Pasos:**
  1. Abrir la pestaña «Documentos» («Sin documentos» si está vacía).
  2. En «Subir documento» elegir un «Archivo» y una «Etiqueta» (por ejemplo «Normativa»), marcar «Contiene datos personales» y pulsar «Subir».
  3. Pulsar «Descargar» en el documento subido.
  4. Intentar subir con otro fichero sin etiqueta distinta.
- **Esperado:**
  - Se lee «Documento subido» y la tabla muestra el archivo con su tamaño, la etiqueta (y las marcas «anexo», «interno» o «datos personales» si procede), la fase, el autor y la fecha.
  - «Subir» está desactivado hasta elegir un archivo.
  - «Descargar» baja el fichero original.
  - La subida y cada descarga de un documento con datos personales quedan en la cadena de auditoría (con el usuario y la fecha).
  - Un expediente cerrado (rechazado, retirado o ejecutado) no ofrece subir.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-290 · Comentarios internos y visibles al cliente
- **Ruta:** `/demand` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Expediente abierto.
- **Pasos:**
  1. Abrir la pestaña «Comentarios» (con su contador).
  2. Escribir un «Nuevo comentario» con «Comentario interno» marcado y pulsar «Enviar comentario».
  3. Escribir otro con «Comentario interno» desmarcado.
- **Esperado:**
  - «Enviar comentario» está desactivado con el texto vacío.
  - Cada comentario aparece con su autor, la fecha y la etiqueta «interno» o «visible al cliente».
  - Los marcados como visibles al cliente se ven en su portal; los internos, no.
  - Sin comentarios se lee «Sin comentarios».
  - Queda una entrada en la cadena de auditoría con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-291 · Comité: agendar y resumen ejecutivo
- **Ruta:** `/demand` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Expediente en la fase de comité (plantilla piloto, fase «Comité»).
- **Pasos:**
  1. Abrir la pestaña «Comité» y leer si se lee «Requiere comité» o «No requiere comité» y sus motivos.
  2. Elegir la «Fecha del comité» y pulsar «Agendar comité».
  3. Pulsar «Regenerar resumen».
  4. Descargar los ficheros del «Executive Summary».
- **Esperado:**
  - Se lee «Comité agendado»; se genera el Executive Summary en PDF y PPTX con los datos refinados y los dictámenes.
  - «Regenerar resumen» da «Resumen generado» y los ficheros se descargan (icono de presentación para el PPTX).
  - Sin resumen se lee «Todavía no se ha generado el resumen ejecutivo.»
  - «Agendar comité» solo se ve a dirección y PM y solo con el expediente en una fase de comité.
  - Queda una entrada en la cadena de auditoría con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-292 · Ejecutar una demanda aprobada
- **Ruta:** `/demand` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Expediente «Aprobada» sin ejecutar.
- **Pasos:**
  1. Abrir la pestaña «Ejecutar» («Ejecutar la demanda aprobada»).
  2. Elegir «Modo» → «Nuevo proyecto»; escribir «Nombre del proyecto» y elegir «Responsable (PM)».
  3. Pulsar «Ejecutar».
  4. Revisar el recuadro «Resultado».
  5. Repetir la lectura de la pestaña.
- **Esperado:**
  - Los modos son «A backlog de un proyecto», «Nuevo proyecto» y «A cartera»; solo «Nuevo proyecto» pide nombre y responsable.
  - Se lee «Demanda ejecutada», el expediente pasa a «Ejecutada» y el resultado enseña el modo y el proyecto por su código y nombre (no por identificador), con las acciones de cierre «hecha» o «con error».
  - Después la pestaña dice «La demanda todavía no se puede ejecutar o ya se ejecutó.»; lo mismo si el propio flujo ya la llevó a cartera, a proyecto o a cambio al aprobarse (plantilla «Iniciativa de cartera»): no se duplica.
  - Queda una entrada en la cadena de auditoría con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-293 · Segregación de funciones en la demanda
- **Ruta:** `/demand` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Expediente solicitado por `ana.torres` cuyo paso de aprobación tiene a Ana como responsable (por ejemplo por ser jefe de proyecto o de su departamento), con la segregación de la fase activa.
- **Pasos:**
  1. Como `ana.torres` abrir el expediente y pulsar «Aprobar» en el paso.
  2. Confirmar la decisión.
- **Esperado:**
  - La decisión se rechaza (403) con «Segregación de funciones: no puedes aprobar lo que has pedido tú» y el expediente no avanza.
  - Si la fase exige además que no decida quien ya decidió en una fase previa, se lee «Segregación de funciones: ya decidiste en la fase «{fase}»».
  - La infracción queda registrada en la cadena de auditoría y en «Violaciones» de GRC.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-070 · Ver solo lo propio
- **Ruta:** `/demand` · **Rol:** employee (marta.gil) · **Tipo:** seguridad
- **Precondición:** Solicitud de otra persona (por ejemplo de `luis.vega`) y una propia de `marta.gil`.
- **Pasos:**
  1. Abrir `/demand` como `marta.gil` y leer «Mis solicitudes».
  2. Abrir «En las que intervengo» y leer la tabla y las tarjetas.
  3. Abrir por su dirección (`?id=`) una solicitud ajena en la que Marta no interviene.
  4. Abrir la dirección de un expediente inexistente (`?id=` con texto inventado).
- **Esperado:**
  - «Mis solicitudes» solo muestra las que Marta ha pedido.
  - «En las que intervengo» lista solo las suyas y aquellas en las que responde o ha respondido de un paso; las tarjetas cuentan lo mismo que la tabla. Un borrador ajeno no sale nunca.
  - Con un expediente ajeno en el que no interviene, igual que con uno que no existe, se lee «No se ha podido completar la operación» con el botón «Volver», sin datos ajenos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-294 · Demanda en inglés y chino
- **Ruta:** `/demand` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Idioma cambiado desde el perfil; expediente con fases, historial y documentos.
- **Pasos:**
  1. Abrir la lista, las tarjetas de métricas, el modal «Nueva solicitud» y un expediente con todas sus pestañas en inglés y en chino.
- **Esperado:**
  - Pestañas, filtros, estados, fases, decisiones, etiquetas de documento, columnas y mensajes están traducidos (por ejemplo «All requests»).
  - Los nombres de tipos, fases y pasos salen en el idioma de la persona cuando el flujo los tiene traducidos.
  - No quedan textos en español ni claves sin traducir.
- **Resultado:** ☐ OK ☐ KO — notas:

## Riesgos (`/risks`)

### UAT-PRY-071 · Registrar un riesgo
- **Ruta:** `/risks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sesión como `ana.torres` y un proyecto activo.
- **Pasos:**
  1. Abrir «Riesgos» sin elegir proyecto y mirar «Nuevo riesgo» (cabecera).
  2. Elegir el proyecto en el selector y pulsar «Nuevo riesgo».
  3. En «Nuevo riesgo» escribir «Título *», «Descripción», elegir «Categoría», «Probabilidad *» e «Impacto *», «Responsable», «Tipo de respuesta» y «Plan de mitigación», y pulsar «Crear riesgo».
- **Esperado:**
  - Sin proyecto el botón está desactivado y su ayuda dice «Elige un proyecto en el filtro para añadir un riesgo».
  - El formulario arranca con «Técnico», «Identificado», probabilidad «Media (30-60%)», impacto «Moderado» y respuesta «Mitigar»; «Responsable» empieza en «Sin asignar»; mientras guarda dice «Guardando...».
  - El riesgo aparece en el registro con un código «RSK-nnn» correlativo, su nivel, estado, probabilidad, impacto, categoría, responsable y plan de mitigación, y en la matriz en su casilla; las tarjetas «Total de riesgos» y «Abiertos» suben en uno.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-295 · Registrar un riesgo con todos los datos
- **Ruta:** `/risks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto elegido.
- **Pasos:**
  1. Abrir «Nuevo riesgo» y rellenar también «Coste mínimo», «Coste máximo», «Impacto en días», «Fecha de revisión» y «Plan de contingencia».
  2. Probar las opciones de «Categoría» («Técnico», «Financiero», «Planificación», «Recursos», «Externo», «Calidad») y de «Tipo de respuesta» («Evitar», «Mitigar», «Transferir», «Aceptar»).
  3. Guardar y mirar el registro.
- **Esperado:**
  - El registro muestra «Impacto: hasta {importe}» con el formato de moneda de la empresa y «Plazo: +{n} d».
  - Al reabrir el riesgo con el lápiz, todos los datos guardados están en su sitio.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-296 · Registrar un riesgo: título obligatorio y cancelar
- **Ruta:** `/risks` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Formulario «Nuevo riesgo» abierto.
- **Pasos:**
  1. Dejar «Título *» vacío.
  2. Escribir un título y pulsar «Cancelar».
  3. Escribir en «Descripción» un texto más largo que el máximo admitido y guardar.
- **Esperado:**
  - «Crear riesgo» está desactivado sin título.
  - «Cancelar» cierra sin crear nada.
  - Si el servidor rechaza algún campo, el error aparece junto a ese campo; un fallo general muestra «Algo ha fallado. Inténtalo de nuevo.» sin trazas técnicas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-297 · Tarjetas de resumen de riesgos
- **Ruta:** `/risks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con riesgos de niveles distintos, uno cerrado y uno materializado.
- **Pasos:**
  1. Elegir el proyecto y leer «Total de riesgos», «Abiertos», «Críticos» y «Altos».
  2. Contar los riesgos del registro por nivel y estado.
- **Esperado:**
  - «Total» es el número de riesgos del proyecto (incluido el cerrado); «Abiertos» excluye los «Cerrado» y «Materializado»; «Críticos» y «Altos» coinciden con los niveles «Crítico» y «Alto» del registro.
  - «Abiertos» se destaca como aviso y «Críticos» como peligro cuando son mayores que 0.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-072 · Matriz de probabilidad por impacto
- **Ruta:** `/risks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Varios riesgos con distintas combinaciones, dos de ellos en la misma casilla.
- **Pasos:**
  1. Pulsar la pestaña «Matriz».
  2. Leer los ejes y localizar el riesgo recién creado.
  3. Volver a «Registro».
- **Esperado:**
  - «Matriz Probabilidad × Impacto» tiene en columnas la probabilidad («MBaja», «Baja», «Med.», «Alta», «MAlta») y en filas el impacto, de «Crít.» (arriba) a «Insig.» (abajo).
  - Cada casilla con riesgos muestra su número y el código del primero (con «+{n}» si hay más); las casillas son rojas, naranjas, amarillas o verdes según probabilidad × impacto.
  - La matriz usa todos los riesgos cargados (no se filtra por el nivel elegido en el registro) y coincide con el registro; el color de la casilla es siempre el del nivel («Crítico», «Alto», «Medio», «Bajo») que muestra el riesgo en el registro.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-298 · Filtrar el registro por proyecto
- **Ruta:** `/risks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Al menos dos proyectos con riesgos; uno en planificación o en pausa; uno completado o cancelado.
- **Pasos:**
  1. Abrir «Riesgos» (por defecto «Todos los proyectos») y mirar el registro.
  2. Elegir un proyecto.
  3. Abrir el desplegable de proyectos y revisar su contenido.
- **Esperado:**
  - Con «Todos los proyectos» se ven los riesgos de la cartera (hasta los 50 de mayor puntuación, sin los cerrados) con el nombre del proyecto; el botón «Nuevo riesgo» está desactivado.
  - Con un proyecto se ven todos sus riesgos (los cerrados incluidos) y «Nuevo riesgo» se activa.
  - El desplegable lista «{código} — {nombre}» de los proyectos vivos (también en planificación o en pausa), sin los completados, cerrados, cancelados o archivados.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-299 · Filtrar el registro por nivel
- **Ruta:** `/risks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con riesgos de los cuatro niveles.
- **Pasos:**
  1. En «Registro» abrir «Filtrar por nivel de riesgo» y elegir «Crítico», luego «Alto», «Medio» y «Bajo».
  2. Volver a «Todos los niveles».
  3. Elegir un nivel que no tenga riesgos.
- **Esperado:**
  - El registro muestra solo los riesgos del nivel elegido y recupera todos con «Todos los niveles».
  - Las tarjetas de resumen y la matriz no cambian con este filtro.
  - Un nivel sin riesgos deja la lista vacía sin errores.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-300 · Ordenar el registro y cambiar de vista
- **Ruta:** `/risks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Varios riesgos de distintos proyectos, estados y niveles.
- **Pasos:**
  1. En «Ordenar riesgos» elegir «Ordenar por nivel», «Ordenar por título», «Ordenar por estado» y «Ordenar por proyecto» (en «Todos los proyectos»).
  2. Alternar el selector de vista entre lista y tarjetas.
- **Esperado:**
  - La lista se reordena según el criterio (por defecto por nivel).
  - La vista de tarjetas muestra los mismos riesgos con nivel, título, proyecto, «P:» probabilidad, «I:» impacto, responsable y el plan de mitigación recortado a 80 caracteres, con editar y eliminar.
  - El filtro de nivel y el orden se mantienen al cambiar de vista.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-301 · Riesgos sin datos
- **Ruta:** `/risks` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Un proyecto sin riesgos.
- **Pasos:**
  1. Elegir el proyecto sin riesgos en «Registro» y en «Matriz».
  2. Si la cartera no tiene riesgos, abrir «Todos los proyectos».
- **Esperado:**
  - Se lee «Sin riesgos» con «Este proyecto no tiene riesgos identificados» y el botón «Nuevo riesgo»; la matriz muestra el mismo mensaje.
  - En la cartera sin riesgos: «Selecciona un proyecto o no hay riesgos en el portafolio», sin botón de crear.
  - Las tarjetas de resumen están a cero.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-302 · Editar un riesgo
- **Ruta:** `/risks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Riesgo existente en estado «Identificado».
- **Pasos:**
  1. Pulsar el lápiz del riesgo («Editar el riesgo {título}»).
  2. En «Editar riesgo» cambiar probabilidad, impacto, responsable y plan de mitigación, y pulsar «Guardar».
  3. Hacerlo desde «Todos los proyectos» con un riesgo de otro proyecto.
- **Esperado:**
  - Se abre el formulario con los datos actuales; al guardar se actualiza el registro, el nivel, la matriz (el riesgo cambia de casilla) y las tarjetas.
  - Desde la cartera se edita el riesgo en su propio proyecto.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-073 · Cerrar un riesgo
- **Ruta:** `/risks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Riesgo abierto en un proyecto.
- **Pasos:**
  1. Editar el riesgo, poner «Estado» en «Cerrado» y guardar.
  2. Mirar la tarjeta «Abiertos», el registro del proyecto y la vista «Todos los proyectos».
  3. Intentar editar de nuevo el riesgo cerrado y cambiar su estado.
- **Esperado:**
  - La tarjeta «Abiertos» baja en uno; el riesgo sigue en el registro del proyecto con su estado «Cerrado» y deja de aparecer en «Todos los proyectos».
  - Un riesgo cerrado ya no admite pasar a otro estado: se lee «No se puede pasar de «{desde}» a «{hasta}»»; comprobar que los estados se nombran en castellano («Cerrado») y no como códigos técnicos, y anotarlo si no es así.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-303 · Cambios de estado de un riesgo permitidos y no permitidos
- **Ruta:** `/risks` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Tres riesgos: uno «Identificado», uno «Mitigando» y uno «Materializado».
- **Pasos:**
  1. Pasar el «Identificado» a «Analizando» y luego a «Mitigando», «Monitorizando» y «Materializado».
  2. Intentar volver el «Mitigando» a «Identificado» o «Analizando».
  3. Intentar cambiar el «Materializado» a cualquier otro estado.
- **Esperado:**
  - Solo se avanza en el orden «Identificado» → «Analizando» → «Mitigando» → «Monitorizando»; desde cualquiera de ellos se puede ir a «Cerrado» o «Materializado».
  - Los retrocesos y los cambios desde «Cerrado» o «Materializado» se rechazan con el aviso «No se puede pasar de «{desde}» a «{hasta}»» y el riesgo queda como estaba.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-304 · Eliminar un riesgo
- **Ruta:** `/risks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Riesgo en un proyecto.
- **Pasos:**
  1. Pulsar la papelera («Eliminar el riesgo {título}») y, en «¿Eliminar este riesgo?», cancelar.
  2. Repetir y confirmar.
- **Esperado:**
  - Al cancelar el riesgo sigue; al confirmar desaparece del registro, de la matriz y de las tarjetas.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-074 · El empleado no entra
- **Ruta:** `/risks` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Comprobar que «Riesgos» no está en su menú lateral.
  2. Escribir `/risks` en la barra de direcciones.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún dato de la pantalla pedida.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-305 · Riesgos: jefe de equipo, RRHH y usuario externo no entran
- **Ruta:** `/risks` · **Rol:** team_lead y subcontractor (se crean con UAT-ROL-001; la demo no trae ninguno) y hr (rrhh@example.com) · **Tipo:** seguridad
- **Precondición:** Sesiones de team_lead, de subcontractor y de `rrhh@example.com`.
- **Pasos:**
  1. Con cada una, escribir `/risks`.
- **Esperado:**
  - Pantalla de acceso prohibido (403) en los tres casos y sin datos: la pantalla es solo de dirección y PM (el gobierno del proyecto).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-306 · Error al guardar o eliminar un riesgo
- **Ruta:** `/risks` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Riesgo existente; cortar un momento la conexión con el servidor.
- **Pasos:**
  1. Eliminar el riesgo y confirmar.
  2. Editar el riesgo y guardar.
- **Esperado:**
  - Se lee un aviso de error («Algo ha fallado. Inténtalo de nuevo.») sin trazas técnicas; el riesgo sigue como estaba y el formulario no pierde lo escrito.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-307 · Riesgos en inglés y chino
- **Ruta:** `/risks` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Riesgos de varios niveles y estados; idioma cambiado desde el perfil.
- **Pasos:**
  1. Abrir registro, matriz y formularios en inglés y en chino.
- **Esperado:**
  - Todo traducido (en inglés «Risks», «Register», «Matrix», «New risk»; en chino «风险», «登记册», «矩阵», «新建风险»), incluidos los niveles, estados, probabilidades, impactos y los rótulos de la matriz; sin claves ni texto en español.
  - Las etiquetas de probabilidad, impacto, estado y categoría que llegan del servidor también salen en el idioma activo.
- **Resultado:** ☐ OK ☐ KO — notas:

## Dependencias (`/dependencies`)

### UAT-PRY-075 · Lista y mapa de dependencias
- **Ruta:** `/dependencies` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Proyecto con tareas y varias dependencias de distintos tipos y desfases.
- **Pasos:**
  1. Abrir «Dependencias» y elegir el proyecto.
  2. En la pestaña «Lista» leer la tabla.
  3. Pulsar «Mapa visual».
- **Esperado:**
  - La lista tiene «Tarea A», «Tipo», «Tarea B» y «Desfase» (como «+{n}d» o «—»), con el estado de cada tarea en texto; los tipos se leen «Bloquea (fin → inicio)», «Inicio → inicio», «Fin → fin» o «Inicio → fin».
  - El mapa tiene una fila por tarea del proyecto con «Tarea», «Estado», «Dependencias» (flechas hacia las que bloquea y desde las que depende, con «+{n}d») y «Tipo» («Bloquea» y «Bloqueada»); las tareas sin vínculos dicen «Sin dependencias».
  - Ambas vistas muestran las mismas relaciones.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-308 · Tarjetas de resumen de dependencias
- **Ruta:** `/dependencies` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Proyecto con dependencias y otro sin ninguna.
- **Pasos:**
  1. Elegir el proyecto con dependencias y leer las tarjetas.
  2. Elegir el proyecto sin dependencias.
- **Esperado:**
  - Con dependencias aparecen «Dependencias» (total), «Bloqueos», «Tareas bloqueadas» y «Tareas bloqueantes», con números coherentes con la lista (los bloqueos son las dependencias que planifican: fin → inicio, inicio → inicio, fin → fin e inicio → fin).
  - Sin dependencias las tarjetas no aparecen.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-309 · Dependencias sin proyecto, sin tareas o sin dependencias
- **Ruta:** `/dependencies` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Un proyecto sin tareas y otro con tareas pero sin dependencias.
- **Pasos:**
  1. Abrir la pantalla sin proyecto.
  2. Elegir el proyecto con tareas sin dependencias, en «Lista» y en «Mapa visual».
  3. Elegir el proyecto sin tareas en «Mapa visual».
- **Esperado:**
  - Sin proyecto: «Selecciona un proyecto» con «Elige un proyecto para ver o crear dependencias entre tareas»; no hay «Nueva dependencia» ni pestañas.
  - Lista vacía: «Sin dependencias» con «Define qué tareas bloquean a otras para visualizar el camino crítico.» y el botón «Nueva dependencia».
  - Mapa sin dependencias: «Sin dependencias definidas. Crea dependencias entre tareas para verlas aquí.»
  - Mapa sin tareas: «Sin tareas» con «Este proyecto no tiene tareas para representar dependencias».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-310 · Error al cargar las dependencias
- **Ruta:** `/dependencies` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Cortar un momento la conexión con el servidor.
- **Pasos:**
  1. Elegir un proyecto.
  2. Restablecer la conexión y pulsar reintentar.
- **Esperado:**
  - Se ve un estado de error con botón de reintentar (no un mapa vacío) y, al reintentar, se cargan tareas y dependencias.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-076 · Crear una dependencia
- **Ruta:** `/dependencies` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con al menos tres tareas.
- **Pasos:**
  1. Pulsar «Nueva dependencia».
  2. Elegir «Tarea origen (A)», «Tarea destino (B)», el tipo y «Días de desfase», y pulsar «Crear dependencia».
  3. Crear otra dependencia que cierre un ciclo con las anteriores (por ejemplo B → A).
- **Esperado:**
  - El formulario se cierra y la dependencia aparece en la lista y en el mapa; mientras guarda el botón dice «Creando...».
  - La circular se rechaza con «Esa dependencia cerraría un ciclo: la tarea siguiente ya va antes que la anterior» y no se guarda.
  - Cada creación deja una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-311 · Tipos de dependencia y vista previa
- **Ruta:** `/dependencies` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Formulario «Nueva dependencia» abierto.
- **Pasos:**
  1. Elegir una tarea de origen y otra de destino.
  2. Pulsar cada uno de los cuatro tipos de dependencia.
  3. Poner un desfase de 3 y mirar la vista previa.
- **Esperado:**
  - Los tipos son «Bloquea (fin → inicio)» («La siguiente no empieza hasta que acaba la anterior»), «Inicio → inicio» («La siguiente empieza cuando empieza la anterior»), «Fin → fin» («La siguiente acaba cuando acaba la anterior») e «Inicio → fin» («La siguiente acaba cuando empieza la anterior»); el elegido se marca con un tic y por defecto es «Bloquea (fin → inicio)».
  - La lista de destino no incluye la tarea de origen.
  - La vista previa lee «"{A}" {tipo} "{B}" + 3d» con los títulos recortados.
  - El campo de desfase tiene mínimo 0 y la ayuda «Días extra tras cumplir la condición».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-312 · Dependencia: campos obligatorios, duplicada y cancelar
- **Ruta:** `/dependencies` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Dependencia A → B existente.
- **Pasos:**
  1. Abrir el formulario y comprobar el botón con origen o destino sin elegir.
  2. Crear otra vez A → B.
  3. Rellenar a medias y pulsar «Cancelar».
- **Esperado:**
  - «Crear dependencia» está desactivado hasta elegir las dos tareas.
  - La repetida se rechaza con «Esta dependencia ya existe».
  - Una tarea no puede depender de sí misma (el formulario no la ofrece como destino; el servidor responde «Una tarea no puede depender de sí misma»).
  - «Cancelar» cierra el formulario sin crear nada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-313 · Eliminar una dependencia
- **Ruta:** `/dependencies` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con dependencias.
- **Pasos:**
  1. En la lista pulsar la papelera de una fila y, en «¿Eliminar esta dependencia?», cancelar.
  2. Repetir y confirmar.
- **Esperado:**
  - Al cancelar sigue; al confirmar desaparece de la lista, del mapa y de las tarjetas de resumen, que se recalculan.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-314 · El empleado no puede crear ni borrar dependencias
- **Ruta:** `/dependencies` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Proyecto con dependencias.
- **Pasos:**
  1. Abrir «Dependencias» y elegir el proyecto.
  2. Buscar «Nueva dependencia» y la papelera de las filas.
- **Esperado:**
  - No aparecen: crear y borrar dependencias de tareas es de dirección y PM (la API responde 403); la consulta (lista y mapa) sí funciona.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-315 · Dependencias: usuario externo
- **Ruta:** `/dependencies` · **Rol:** subcontractor (se crea con UAT-ROL-001; la demo no trae ninguno) · **Tipo:** seguridad
- **Precondición:** Sesión de subcontractor.
- **Pasos:**
  1. Escribir `/dependencies`.
- **Esperado:**
  - Pantalla de acceso prohibido (403), sin datos de la pantalla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-316 · Dependencias en inglés y chino
- **Ruta:** `/dependencies` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Proyecto con dependencias; idioma cambiado desde el perfil.
- **Pasos:**
  1. Abrir lista, mapa y formulario en inglés y en chino.
- **Esperado:**
  - Todo traducido (menú «Dependencies» / «依赖»; «New dependency» / «新建依赖»), incluidos los estados de tarea, sin claves ni texto en español.
- **Resultado:** ☐ OK ☐ KO — notas:

## Integración Git (`/git`)

### UAT-PRY-077 · Ver pull requests y despliegues
- **Ruta:** `/git` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Pull requests y despliegues ya recibidos por el webhook de la empresa (de la demo o de un evento de prueba firmado), alguno enlazado con una tarea.
- **Pasos:**
  1. Abrir «Integración Git» desde el menú Proyectos. Leer el subtítulo.
  2. Revisar las cuatro tarjetas.
  3. En la pestaña «Pull Requests ({n})» revisar la tabla.
  4. Pulsar la pestaña «Despliegues ({n})» y revisar su tabla.
  5. Pulsar la tarjeta «Despliegues fallidos» y después elegir «Todos los estados».
  6. Pulsar una fila de cada tabla. Pasar de página si hay más de una.
- **Esperado:**
  - Subtítulo «PRs y despliegues en todos los repositorios»; tarjetas «PRs abiertas», «PRs fusionadas», «Despliegues correctos» y «Despliegues fallidos» (esta en rojo si hay).
  - Los números de las tarjetas y las pestañas son de todo lo recibido, no solo de la página que se ve.
  - Cada tarjeta lleva a su pestaña filtrada por ese estado.
  - Cada fila abre su ficha: plataforma, repositorio, estado, rama o versión completa, fechas, enlace al repositorio, PR de origen del despliegue, proyecto y tarea con su nombre.
  - Pull requests: columnas «Repo / PR» (repositorio y número), «Título», «Rama», «Autor», «Estado», «Tarea» y «Fecha»; los estados son «Abierta», «Borrador», «Fusionada» o «Cerrada».
  - Despliegues: «Repo», «Versión» (8 primeros caracteres), «Entorno» («producción» si no consta), «Estado» («Pendiente», «En ejecución», «Éxito», «Fallo» o «Cancelado»), «Tarea» y «Desplegado».
  - Lo que no consta se ve como «—». Los PR y los despliegues los escribe el repositorio: no se crean ni se borran aquí.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-317 · Enlace de un PR y un despliegue con su tarea
- **Ruta:** `/git` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Tarea con código `TSK-…` conocido; un PR cuyo nombre de rama o título contiene ese código y otro sin código.
- **Pasos:**
  1. En «Pull Requests» localizar ambos PR.
  2. Pulsar el código de la tarea en la columna «Tarea» del enlazado.
  3. En «Despliegues» localizar uno enlazado y pulsar su tarea.
- **Esperado:**
  - El PR con código en la rama o el título muestra el código de la tarea como enlace; el otro muestra «—».
  - El enlace abre la tarea en «Tareas».
  - Si la tarea ya no es visible se lee «Tarea no disponible» en lugar de un identificador.
  - Un PR enlazado a una tarea de otra empresa nunca se enlaza (cada empresa solo ve sus tareas).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-345 · Enlazar a mano un PR con su tarea
- **Ruta:** `/git` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Un PR sin tarea y el código de una tarea visible para Ana.
- **Pasos:**
  1. Abrir la ficha del PR, escribir el código en «Código de la tarea» y pulsar «Enlazar con la tarea».
  2. Volver a abrirla, vaciar el código y pulsar «Quitar el enlace».
  3. Escribir un código que no existe.
  4. Repetir con un despliegue.
- **Esperado:**
  - La fila y la ficha muestran la tarea y su proyecto; al quitarlo vuelve a «—».
  - Un código desconocido da error y no cambia nada.
  - Cada cambio queda en la auditoría con el antes y el después.
  - Quien no gestiona tareas no ve el campo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-318 · Un PR fusionado cierra la tarea enlazada
- **Ruta:** `/git` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Tarea «En curso» con código conocido; evento de webhook de prueba de un PR con ese código en la rama, primero «abierto» y después «cerrado y fusionado», enviado con la firma de la empresa.
- **Pasos:**
  1. Enviar el evento «abierto» y abrir `/git`.
  2. Enviar el evento «fusionado» y recargar.
  3. Abrir la tarea en «Tareas».
- **Esperado:**
  - El PR aparece «Abierta» y después «Fusionada» (la misma fila, no una nueva) y la tarjeta «PRs fusionadas» sube en uno.
  - La tarea pasa a «Hecha» solo si su estado actual permite esa transición; si no (por ejemplo, en «Backlog» o «Bloqueada»), sigue como estaba.
  - Reenviar el mismo evento no duplica nada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-319 · Despliegues: un solo registro por entorno y SHA
- **Ruta:** `/git` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Eventos de despliegue de prueba para un mismo repositorio, SHA y entorno con estados sucesivos «pendiente», «en ejecución» y «éxito», y otro con «fallo».
- **Pasos:**
  1. Enviar los eventos en orden y abrir «Despliegues».
  2. Mirar las tarjetas «Despliegues correctos» y «Despliegues fallidos».
- **Esperado:**
  - Los estados sucesivos actualizan la misma fila (no se crean filas repetidas) y termina en «Éxito».
  - Las tarjetas cuentan correctos y fallidos; la de fallidos va en rojo si es mayor que cero.
  - Un despliegue con tarea con código en su referencia muestra el código en la columna «Tarea».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-320 · Pestañas y recuentos de Git
- **Ruta:** `/git` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Datos de PR y despliegues.
- **Pasos:**
  1. Alternar «Pull Requests» y «Despliegues» varias veces.
  2. Abrir la dirección `/git?tab=config`.
- **Esperado:**
  - Cada pestaña conserva sus datos y recuentos al alternar.
  - La dirección con `?tab=config` redirige a Ajustes → Integraciones → Git (`/settings/git`).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-321 · Estado vacío: sin repositorios conectados
- **Ruta:** `/git` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** Empresa sin PR ni despliegues recibidos.
- **Pasos:**
  1. Abrir «Integración Git».
  2. Leer los estados vacíos de ambas pestañas.
  3. Pulsar «Conectar repositorios».
- **Esperado:**
  - Con ambas pestañas vacías se lee «Sin pull requests» / «Sin despliegues» y la explicación «Aún no ha llegado nada de GitHub ni de GitLab. Da de alta el webhook en tus repositorios y aquí verás sus pull requests y despliegues.».
  - Las tarjetas muestran 0.
  - El botón «Conectar repositorios» abre Ajustes → Integraciones → Git.
  - Si solo hay PR o solo despliegues, la pestaña vacía muestra «No hay pull requests.» o «No hay despliegues.»
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-078 · Conectar repositorios: direcciones de webhook y secreto
- **Ruta:** `/settings/git` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Rol pm; empresa con o sin secreto de GitHub guardado en Credenciales → Inbound webhooks.
- **Pasos:**
  1. En `/git` vacío pulsar «Conectar repositorios» (o abrir Ajustes → Integraciones → Git).
  2. En «Webhook de GitHub» leer «URL DEL WEBHOOK» y pulsar «Copiar».
  3. Leer «Secreto de la firma», «EVENTOS RECOMENDADOS» y «PASOS».
  4. Repetir con «Webhook de GitLab».
  5. Leer «Vinculación automática de tareas».
- **Esperado:**
  - La dirección es propia de la empresa (incluye su identificador de empresa legible) y «Copiar» cambia a «Copiado».
  - El secreto nunca se muestra: solo «Guardado para tu empresa (Credenciales → Inbound webhooks → github_secret). Pon el mismo en el webhook.» o «Falta: guárdalo en Credenciales → Inbound webhooks → github_secret. Sin él, los eventos se rechazan.».
  - Los eventos de GitHub son `pull_request`, `deployment_status` y `push`, y los de GitLab `merge_requests` y `deployment`; los pasos coinciden con los de cada proveedor.
  - La explicación indica que se enlaza por código de tarea («PROJ-123»); un ejemplo de rama es `feature/PROJ-42-add-login`.
  - La sección es de solo lectura: no guarda nada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-322 · El webhook rechaza firmas no válidas y empresas sin secreto
- **Ruta:** `/git` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Dirección del webhook de la empresa; en una pasada, secreto guardado y, en otra, sin secreto.
- **Pasos:**
  1. Enviar a la dirección de GitHub un evento de PR con una firma incorrecta.
  2. Enviar otro con la firma correcta.
  3. Enviar un evento de GitLab con un token distinto del guardado.
  4. Con la empresa sin secreto, enviar cualquier evento.
- **Esperado:**
  - Con firma o token incorrectos el servidor responde 403 y no aparece ninguna fila nueva en «Pull Requests» ni en «Despliegues».
  - Con la firma correcta el PR aparece.
  - Sin secreto de empresa todos los eventos se rechazan (403): no se acepta el secreto global de la instalación en la ruta de una empresa.
  - Un evento enviado a la ruta de otra empresa no aparece en esta.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-323 · Git muestra solo lo visible para la persona
- **Ruta:** `/git` · **Rol:** pm (ana.torres) y admin · **Tipo:** seguridad
- **Precondición:** PR y despliegues enlazados con tareas de proyectos distintos.
- **Pasos:**
  1. Abrir `/git` como `admin`.
  2. Abrir `/git` como `ana.torres`.
- **Esperado:**
  - Ambos ven los PR y despliegues de toda la empresa (dirección y PM ven todos los proyectos) y ninguno ve los de otra empresa.
  - Las filas cuya tarea o proyecto la persona no pueda ver no muestran código de tarea ajeno.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-079 · El empleado no entra
- **Ruta:** `/git` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Escribir `/git`.
  2. Abrir Ajustes y buscar la sección «Git» (Integraciones).
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún dato de la pantalla pedida.
  - La sección Git no aparece en los ajustes de Luis.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-324 · RRHH y jefe de equipo no entran en Git
- **Ruta:** `/git` · **Rol:** hr (rrhh@example.com) y team_lead (creado con UAT-ROL-001) · **Tipo:** seguridad
- **Precondición:** Sesión como `rrhh@example.com` y como un team_lead creado con UAT-ROL-001.
- **Pasos:**
  1. Comprobar que «Integración Git» no está en el menú.
  2. Escribir `/git`.
- **Esperado:**
  - La entrada no aparece en el menú y la dirección lleva a acceso prohibido (403): la pantalla es de dirección y PM.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-325 · Integración Git en inglés y chino
- **Ruta:** `/git` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Idioma cambiado desde el perfil; datos de PR y despliegues.
- **Pasos:**
  1. Abrir las dos pestañas en inglés y en chino, y la sección de Ajustes → Git.
- **Esperado:**
  - Tarjetas, columnas, estados de PR y de despliegue, estados vacíos y textos del webhook están traducidos (por ejemplo, «拉取请求（n）» en la pestaña).
  - No quedan textos en español ni claves sin traducir; las fechas usan el formato del idioma.
- **Resultado:** ☐ OK ☐ KO — notas:

## Wiki (`/wiki`)

### UAT-PRY-326 · Recorrer la wiki: espacios, árbol y página
- **Ruta:** `/wiki` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Espacios de la demo con páginas, alguna con subpáginas.
- **Pasos:**
  1. Abrir «Wiki» desde el menú. Leer título y subtítulo.
  2. Sin elegir espacio, leer el panel central.
  3. En «Espacios» pulsar uno (se muestra su nombre y «n páginas»).
  4. Leer el panel central y la lista «Páginas» de la izquierda; abrir una página del árbol.
  5. Abrir una subpágina.
- **Esperado:**
  - Título «Wiki», subtítulo «Documentación, especificaciones y base de conocimiento»; pestañas «Páginas» y «Etiquetas».
  - Sin espacio elegido: «Selecciona un espacio» / «Elige un espacio wiki para ver o crear páginas».
  - Con espacio: el centro muestra su nombre, su descripción (o nada) y el índice de páginas en árbol, con las subpáginas sangradas; la columna izquierda repite el árbol.
  - Al abrir una página se ve su título, el contenido renderizado (títulos, listas, código, citas, llamadas, separadores, casillas) y «Última actualización: {fecha y hora}».
  - La página abierta queda marcada en el árbol; no se ve ningún UUID.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-080 · Crear un espacio y una página
- **Ruta:** `/wiki` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sesión como `ana.torres`.
- **Pasos:**
  1. Abrir «Wiki» y pulsar «Nuevo espacio».
  2. En «Nuevo espacio wiki» escribir «Nombre» («Guía UAT»); comprobar que «Slug» se rellena solo (`guia-uat`); rellenar «Descripción» y dejar «Proyecto (opcional)» en «Sin proyecto». Pulsar «Crear espacio».
  3. Elegir el espacio nuevo y pulsar «Primera página».
  4. Elegir una plantilla (por ejemplo «Acta de reunión»), cambiar el título y pulsar «Crear página».
- **Esperado:**
  - El espacio aparece en «Espacios» con «0 páginas»; tras crear la página pasa a «1 páginas».
  - La página queda en el árbol con el contenido de la plantilla y se abre al pulsarla.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) por el espacio y otra por la página, con el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-327 · Validación al crear espacio o página
- **Ruta:** `/wiki` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Espacio «Guía UAT» creado.
- **Pasos:**
  1. En «Nuevo espacio wiki» comprobar «Crear espacio» con nombre o slug vacío.
  2. Crear otro espacio con el mismo slug (`guia-uat`).
  3. En «Nueva página» («Continuar sin plantilla →») comprobar «Crear página» con título o slug vacío.
  4. Escribir un título con acentos y símbolos (por ejemplo «Diseño & pruebas») y mirar el slug generado.
- **Esperado:**
  - Con nombre o slug vacío «Crear espacio» está desactivado; igual «Crear página» sin título o sin slug.
  - El slug repetido da «Ya existe un espacio con el identificador «guia-uat»» y no se crea.
  - El slug de la página se genera en minúsculas, sin acentos ni símbolos (`diseno-pruebas`) y se puede editar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-328 · El empleado no puede escribir en la wiki
- **Ruta:** `/wiki` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`; espacio con páginas visible para Luis.
- **Pasos:**
  1. Buscar «Nuevo espacio», «Nueva página» y el «+» de subpágina en el árbol.
  2. Abrir una página y buscar «Editar» y la papelera; intentar marcar una casilla de una lista de tareas.
  3. Abrir el historial de una página con varias versiones y buscar «Restaurar».
- **Esperado:**
  - No aparece ninguno de esos botones y las casillas están desactivadas: crear, editar, eliminar, marcar, cambiar la visibilidad y restaurar son de dirección y PM (la API responde 403).
  - Luis sí puede leer espacios y páginas, ver el historial, buscar y presentar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-329 · Editor de bloques
- **Ruta:** `/wiki` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Modal «Nueva página» abierto sin plantilla.
- **Pasos:**
  1. En el primer bloque («Escribe aquí...») escribir un texto y pulsar Intro: se añade un bloque nuevo debajo.
  2. Cambiar el tipo de bloque con el selector «Tipo del bloque n» por «Título 1», «Título 2», «Título 3», «Lista», «Numerada», «Código», «Cita», «Separador», «Llamada» y «Checklist» (uno por bloque).
  3. Usar «Subir bloque n» y «Bajar bloque n» y «Eliminar bloque n».
  4. En un bloque vacío pulsar Retroceso; en el último bloque restante intentar eliminar.
  5. Pulsar «Añadir bloque».
  6. Seleccionar texto y usar los botones B, I, ` y enlace.
  7. En un bloque de código pulsar Intro.
- **Esperado:**
  - Cada tipo se pinta con su estilo (viñeta, número, casilla, separador, caja de código, cita, llamada con icono).
  - Los botones mueven y borran el bloque; el último bloque no se puede borrar y Retroceso en un bloque vacío lo elimina.
  - Los botones de formato envuelven la selección con `**…**`, `*…*`, `` `…` `` y `[…](url)`; en «Código» Intro escribe un salto de línea en vez de crear bloque.
  - Los bloques «Separador» no tienen texto ni botones de formato.
  - Los textos aparecen igual al guardar y abrir la página.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-341 · Marcar una casilla de una lista de tareas
- **Ruta:** `/wiki` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Página con dos o más bloques «Checklist».
- **Pasos:**
  1. Abrir la página y marcar la segunda casilla sin entrar en «Editar».
  2. Recargar el navegador y volver a abrir la página.
  3. Pulsar «Editar», desmarcarla y guardar.
  4. Con la página abierta, cambiar desde otra sesión el texto de una casilla y marcarla en la primera sin recargar.
- **Esperado:**
  - La casilla sigue marcada tras recargar y desmarcada tras editar; el historial no gana una versión por marcar.
  - En el paso 4 se avisa de que otra persona lo ha cambiado a la vez y la casilla vuelve a su estado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-330 · Mejorar la redacción con IA
- **Ruta:** `/wiki` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Editor abierto con un bloque de texto con una frase mal redactada; en una segunda pasada, sin IA configurada.
- **Pasos:**
  1. Pulsar «Mejorar redacción con IA» en la barra del bloque.
  2. Repetir con el bloque vacío.
  3. Repetir sin IA configurada.
- **Esperado:**
  - Con IA, el texto del bloque se sustituye por una versión mejorada en el mismo idioma; con el bloque vacío no ocurre nada.
  - Sin IA o con un fallo se lee «La IA no pudo mejorar el texto» y el texto original no se toca.
  - La petición no abre ninguna conversación visible.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-331 · Plantillas de página
- **Ruta:** `/wiki` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Espacio abierto.
- **Pasos:**
  1. Pulsar «Nueva página» y leer «Empezar desde plantilla».
  2. Probar cada plantilla en una página nueva: «Acta de reunión», «Especificación técnica», «Retrospectiva», «Post-mortem» y «Página en blanco».
  3. Escribir un título antes de elegir la plantilla en otra prueba.
- **Esperado:**
  - Cada plantilla rellena títulos y secciones propios (por ejemplo «Asistentes», «Puntos tratados», «Decisiones», «Próximas acciones» en el acta) y su título por defecto salvo que ya hubiera uno escrito.
  - «Continuar sin plantilla →» abre el editor con un párrafo vacío.
  - El texto de la plantilla sale en el idioma activo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-332 · Subpáginas y árbol
- **Ruta:** `/wiki` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Espacio con una página padre.
- **Pasos:**
  1. En el árbol pasar el ratón sobre una página y pulsar «Nueva subpágina».
  2. Crear la subpágina con título y slug.
  3. Crear una sub-subpágina desde la anterior.
  4. Editar la subpágina y guardar sin cambiar nada más.
- **Esperado:**
  - La subpágina aparece sangrada bajo su padre y la sub-subpágina un nivel más; cada una se abre con un clic o con Intro o espacio si tiene el foco.
  - Editar una subpágina conserva su padre y su posición.
  - El contador del espacio sube con cada página.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-333 · Editar una página y colaboración en vivo
- **Ruta:** `/wiki` · **Rol:** pm (ana.torres y carlos.ruiz) · **Tipo:** funcional
- **Precondición:** Dos navegadores, uno con `ana.torres` y otro con `carlos.ruiz`, con la misma página.
- **Pasos:**
  1. En ambos abrir la página: mirar la etiqueta «n en vivo» junto a los botones.
  2. Ana pulsa «Editar»: leer el aviso del modal.
  3. Carlos también pulsa «Editar».
  4. Ana escribe un párrafo; mirar el modal de Carlos.
  5. Ana pulsa «Guardar».
- **Esperado:**
  - Se ve «2 en vivo» (con ayuda «2 editores activos») y, dentro del modal, «Colaboración activa (2 en vivo)» (o «Reconectando colaboración...» si el canal cae).
  - El texto que escribe Ana aparece en el editor de Carlos sin recargar.
  - Al guardar, la página abierta muestra el contenido nuevo y la «Última actualización» cambia.
  - Cada guardado crea una versión nueva y deja una entrada en la cadena de auditoría con el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-334 · Visibilidad de una página (equipo, portal cliente, público)
- **Ruta:** `/wiki` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Página existente en un espacio.
- **Pasos:**
  1. Pulsar «Editar» y, en «Visibilidad», elegir «Portal cliente»; guardar.
  2. Fijarse en el árbol.
  3. Repetir con «Público» y con «Solo equipo».
- **Esperado:**
  - Las tres opciones son «Solo equipo», «Portal cliente» y «Público»; la nueva página nace «Solo equipo».
  - En el árbol, una página de portal lleva un icono de edificio («Visible en portal cliente») y una pública un globo («Visible públicamente»); «Solo equipo» no lleva icono.
  - Al editar se guarda también la visibilidad aunque el resto no cambie.
  - Queda una entrada en la cadena de auditoría con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-335 · Eliminar una página
- **Ruta:** `/wiki` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Una página con una subpágina y otra sin hijos.
- **Pasos:**
  1. Abrir la página con subpágina y pulsar la papelera («Eliminar página»); en «¿Eliminar "{título}"?» confirmar.
  2. Abrir la página sin hijos y repetir cancelando; después confirmando.
- **Esperado:**
  - Con subpáginas se lee «Esta página tiene 1 subpáginas — elimínalas primero» y la página sigue.
  - La página sin hijos desaparece del árbol y del contador, y el panel central vuelve al índice del espacio.
  - Desaparece también de la búsqueda.
  - Queda una entrada en la cadena de auditoría con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-081 · Historial y restaurar una versión
- **Ruta:** `/wiki` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Página con al menos tres versiones (creada y editada dos veces con textos distintos).
- **Pasos:**
  1. Abrir la página y pulsar «Historial».
  2. Leer la lista del cuadro «Historial — {título}».
  3. En una versión anterior pulsar «Restaurar»; en «¿Restaurar a versión n? Esto creará una nueva versión con el contenido anterior.» cancelar y repetir confirmando.
  4. Volver a abrir «Historial».
- **Esperado:**
  - El cuadro explica que cada guardado crea una versión; lista las versiones de la más nueva a la más antigua con «v3», «v2», «v1», su título, la nota («Actualización», «Página creada» o «Restaurado desde versión n») y la fecha y hora; la última lleva la etiqueta «Actual» y no tiene «Restaurar».
  - Al confirmar se lee «Restaurado a versión 2. Nueva versión: 4», el cuadro se cierra y la página muestra el contenido de la versión 2.
  - El historial pasa a tener una versión más («v4 · Actual») y las anteriores se conservan.
  - Una página recién creada muestra solo «v1 Actual»; sin versiones se lee «Sin versiones registradas».
  - Queda una entrada en la cadena de auditoría con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-082 · Modo presentación
- **Ruta:** `/wiki` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Página con contenido variado (títulos, lista, código, casillas).
- **Pasos:**
  1. Abrir la página y pulsar «Presentar».
  2. Revisar el contenido y probar el teclado (Tab).
  3. Pulsar Escape.
  4. Repetir y salir con «Salir de la presentación».
- **Esperado:**
  - El título y el contenido se muestran a pantalla completa (sin el resto de la aplicación) con el botón «Salir de la presentación».
  - El foco queda dentro de la presentación mientras está abierta.
  - Escape y el botón vuelven a la página sin perder la posición.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-336 · Etiquetas del espacio: crear, editar y borrar
- **Ruta:** `/wiki` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Espacio con o sin etiquetas.
- **Pasos:**
  1. Pulsar la pestaña «Etiquetas». Leer «Selecciona un espacio wiki para ver sus etiquetas».
  2. En «Seleccionar espacio wiki...» elegir el espacio.
  3. Pulsar «Nueva etiqueta», comprobar «Crear» con el nombre vacío, escribir «Nombre» y elegir un «Color»; pulsar «Crear».
  4. Pulsar el lápiz «Editar etiqueta {nombre}», cambiar nombre y color y pulsar «Actualizar».
  5. Pulsar la papelera «Eliminar etiqueta {nombre}» y confirmar «¿Eliminar etiqueta?».
- **Esperado:**
  - Con espacio sin etiquetas se lee «Sin etiquetas en este espacio» / «Crea etiquetas para clasificar las páginas de este espacio.» con el botón «Nueva etiqueta».
  - Los avisos son «Etiqueta creada», «Etiqueta actualizada» y «Etiqueta eliminada».
  - Cada etiqueta se ve con su color y «n páginas».
  - Hay seis colores distintos para elegir y el elegido queda marcado.
  - Queda una entrada en la cadena de auditoría por cada alta, cambio y baja, con el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-337 · Etiquetas: el empleado solo consulta
- **Ruta:** `/wiki` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Espacio con etiquetas.
- **Pasos:**
  1. En «Etiquetas» elegir el espacio y ver la lista.
  2. Buscar «Nueva etiqueta» y los botones de editar y borrar.
- **Esperado:**
  - Luis ve las etiquetas existentes, sin esos botones: gestionar etiquetas es de dirección y PM (la API responde 403).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-083 · Espacios visibles según el proyecto
- **Ruta:** `/wiki` · **Rol:** pm (ana.torres) y employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Proyecto del que `luis.vega` no es miembro; página con un texto único en un espacio ligado a ese proyecto, y otro espacio sin proyecto.
- **Pasos:**
  1. Como `ana.torres` crear el espacio ligado a ese proyecto (campo «Proyecto (opcional)») y una página con un texto único.
  2. Entrar como `luis.vega`, abrir «Wiki» y mirar «Espacios».
  3. Buscar el texto único en «Buscar páginas o contenido».
  4. Abrir la página por su dirección directa (`?page=`).
- **Esperado:**
  - Luis ve los espacios de sus proyectos y los que no están ligados a ningún proyecto, pero no el espacio del proyecto ajeno.
  - La búsqueda de Luis no devuelve esa página; con la dirección directa no se muestra el contenido (aviso de error).
  - Ana (y dirección) sí ven todos los espacios de la empresa.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-084 · Buscar en la wiki
- **Ruta:** `/wiki` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Varias páginas en espacios distintos, con una palabra común en título o contenido.
- **Pasos:**
  1. En «Buscar páginas o contenido» escribir la palabra y pulsar Intro (o «Buscar»).
  2. Pulsar un resultado.
  3. Elegir un espacio y repetir la búsqueda.
  4. Pulsar «Limpiar búsqueda».
  5. Buscar un texto inexistente y otro con los símbolos `%` y `_`.
- **Esperado:**
  - Se lee «n resultados para "texto"» y cada resultado muestra el título de la página y su fecha de actualización (máximo 20 resultados); la búsqueda mira títulos y contenido.
  - Un clic abre la página y selecciona su espacio.
  - Con un espacio elegido la búsqueda se limita a él.
  - Solo se listan páginas de espacios visibles para Luis.
  - «Limpiar búsqueda» (o vaciar el cuadro) oculta los resultados.
  - Sin coincidencias: «Sin resultados» / «No se encontraron páginas para la búsqueda actual»; `%` y `_` se buscan como texto literal, no como comodines.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-338 · Abrir una página por su dirección
- **Ruta:** `/wiki?page=…` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Página visible para Luis; dirección con `?page=` copiada (la usan las citas del buscador de conocimiento).
- **Pasos:**
  1. Pegar la dirección en el navegador.
  2. Pegar una con un valor inexistente.
- **Esperado:**
  - Se abre la pestaña «Páginas», el espacio de la página queda seleccionado y la página abierta.
  - Con un valor inexistente se muestra un aviso de error sin datos y la pantalla sigue usable.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-339 · Estados vacíos de la wiki
- **Ruta:** `/wiki` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Empresa sin espacios; después, un espacio sin páginas y una página sin contenido.
- **Pasos:**
  1. Abrir «Wiki» con la empresa vacía.
  2. Crear un espacio y elegirlo.
  3. Crear una página sin bloques de texto y abrirla.
- **Esperado:**
  - «Sin espacios aún» / «Crea un espacio para empezar a documentar.»
  - El espacio vacío muestra su nombre, su descripción (o «Sin descripción»), «Sin páginas» en la columna y el botón «Primera página».
  - La página sin contenido muestra «Página vacía. Pulsa Editar para añadir contenido.» (o «Párrafo vacío» si tiene un bloque vacío).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-340 · Wiki en inglés y chino
- **Ruta:** `/wiki` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Idioma cambiado desde el perfil.
- **Pasos:**
  1. Abrir la wiki en inglés y en chino: espacios, árbol, página, editor con plantillas, historial, etiquetas, búsqueda y presentación.
- **Esperado:**
  - Botones, pestañas, tipos de bloque, plantillas, visibilidad, historial, etiquetas y mensajes están traducidos (por ejemplo «New space»).
  - El contenido escrito por las personas no se traduce; no quedan textos de la interfaz en español ni claves sin traducir.
- **Resultado:** ☐ OK ☐ KO — notas:

## Todo se abre, se edita y se enlaza

### UAT-PRY-346 · Equipo y fases desde la ficha del proyecto
- **Ruta:** `/projects/:id` y `/projects` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto de Ana con un miembro y una fase.
- **Pasos:**
  1. En «Equipo» añadir una persona con su papel y su dedicación.
  2. Editar un miembro: papel, dedicación, «Desde», «Hasta» y «Notas».
  3. Quitar al miembro añadido y confirmar.
  4. Desde «Proyectos», abrir el detalle, pulsar «Añadir fase», guardar y editar la fase.
  5. Pulsar el cliente, el jefe de proyecto y «Abrir la ficha completa».
  6. Repetir los pasos 1 y 2 con `luis.vega`.
- **Esperado:**
  - Los cambios se ven al momento y quedan en la auditoría.
  - El cliente abre su ficha y el jefe de proyecto, la de la persona.
  - Luis lee el equipo y las fases sin botones de gestión.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-347 · Ficha del riesgo, desde el proyecto y desde el registro
- **Ruta:** `/risks` y `/projects/:id` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con varios riesgos.
- **Pasos:**
  1. En la pestaña «Riesgos» del proyecto crear un riesgo, abrirlo, editarlo y guardar.
  2. En `/risks` pulsar una casilla de la matriz con riesgos y después una tarjeta.
  3. Pulsar «Quitar filtro».
  4. Abrir el riesgo desde el proyecto con `luis.vega`.
- **Esperado:**
  - El riesgo es el mismo en las dos pantallas.
  - La casilla y la tarjeta filtran el registro; sin ninguno: «Ningún riesgo con ese filtro».
  - La ficha enseña todos los datos, con «Impacto económico» y «Notas». Quien no lo gestiona la lee sin editar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-348 · Leer el cambio antes de votar y gestionar ventanas
- **Ruta:** `/changes` · **Rol:** pm (ana.torres) y admin · **Tipo:** funcional
- **Precondición:** Un cambio en revisión y otro aprobado.
- **Pasos:**
  1. Con Ana, en «CAB y ventanas» abrir la ficha del cambio en revisión y leer «Plan de marcha atrás» y «Plan de pruebas».
  2. Con `admin`, pulsar «Nueva ventana», probar con el fin anterior al inicio y crearla bien.
  3. En la ficha del cambio aprobado pulsar «Programar» y elegir la ventana.
  4. Editar la ventana e intentar borrarla.
  5. Crear otra ventana vacía y borrarla.
- **Esperado:**
  - La ficha enseña el cambio entero con su proyecto enlazado, antes de votar.
  - Con las fechas al revés: «El fin tiene que ser posterior al inicio».
  - La ventana con un cambio programado no se borra: «Esta ventana tiene cambios programados y no se puede borrar». La vacía, sí.
  - Programar el mismo cambio dos veces en la misma ventana no lo duplica. Todo queda en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-349 · Entregable, caso de prueba y solicitud de firma: abrir y filtrar
- **Ruta:** `/deliverables`, `/uat`, `/esign` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Un entregable con documento, un caso de prueba con tarea y solicitudes de firma en varios estados.
- **Pasos:**
  1. Abrir el entregable, pulsar «Abrir documento» y cambiar «Enlace al documento».
  2. Pulsar una tarjeta y después «Ver todos los entregables».
  3. En UAT abrir un caso sin editarlo y pulsar su tarea.
  4. En firma, pulsar la tarjeta de pendientes y abrir el documento de una solicitud.
- **Esperado:**
  - El enlace nuevo del documento se guarda.
  - Las tarjetas filtran; sin resultados se dice.
  - El caso se lee entero: pasos, resultado esperado, «Asignado a» y «Ejecutado el».
  - La solicitud enseña su caducidad y, si está firmada, «Completada el».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-350 · Sprints terminados, épicas y dependencias
- **Ruta:** `/sprints`, `/epics`, `/dependencies`, `/epic-gantt`, `/sprint-planning` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Un sprint terminado con retrospectiva, uno en curso, una épica con tareas y una dependencia.
- **Pasos:**
  1. Abrir el sprint terminado y leer su retrospectiva.
  2. Pulsar «Editar sprint» en el que está en curso, cambiar el objetivo y guardar.
  3. Abrir una épica y una de sus tareas.
  4. Pulsar «Editar dependencia», cambiar el tipo y el desfase y guardar; repetir en el Gantt de épicas.
  5. En la planificación con IA abrir un plan guardado.
- **Esperado:**
  - El sprint enseña fechas, puntos y sus tareas, que se abren.
  - La dependencia cambia sin borrarla y crearla de nuevo.
  - El plan guardado enseña su razonamiento y sus tareas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-351 · Wiki: espacios, versiones y comentarios
- **Ruta:** `/wiki` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Un espacio con páginas, otro vacío y una página con varias versiones.
- **Pasos:**
  1. Editar el nombre de un espacio y probar con uno que ya existe.
  2. Buscar «Eliminar espacio» en el espacio con páginas y en el vacío.
  3. En el historial de la página pulsar «Leer esta versión» y volver.
  4. Pulsar «Comentar», escribir, responder y marcar como resuelto.
- **Esperado:**
  - El nombre repetido da un aviso y no se guarda.
  - Con páginas: «Tiene páginas: muévelas o bórralas antes de eliminar el espacio». El vacío se borra tras confirmar.
  - La versión antigua se lee entera antes de decidir si se restaura.
  - El comentario queda con su autor y sale como «Resuelto».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-352 · Plantillas de proyecto: ver, editar y borrar
- **Ruta:** `/projects` y `/settings/project-templates` · **Rol:** pm (ana.torres) y employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Una plantilla con fases, riesgos y entregables, ya usada en un proyecto.
- **Pasos:**
  1. Abrir la plantilla y leerla entera.
  2. Editarla: añadir una tarea, quitar un riesgo y guardar.
  3. Borrarla y confirmar.
  4. Con Luis, en «Proyectos», abrir otra plantilla.
- **Esperado:**
  - Se guarda con todas sus piezas; a medias avisa: «Completa o quita lo que está a medias».
  - Los proyectos ya creados con ella no cambian.
  - Luis la lee y no puede crear un proyecto con ella.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-353 · Gantt, demanda y vistas guardadas
- **Ruta:** `/gantt`, `/demand`, `/tasks` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Tareas con fechas, solicitudes de demanda en varios estados y una vista guardada por Ana.
- **Pasos:**
  1. Pulsar el nombre y la barra de una tarea en el Gantt.
  2. En «Demanda» pulsar un indicador y después «Quitar filtros».
  3. Abrir una demanda ya ejecutada e ir a lo que creó.
  4. En «Tareas» renombrar la vista propia y marcar «Compartida con la empresa».
  5. Buscar los mismos botones en una vista de otra persona.
- **Esperado:**
  - El Gantt abre la ficha de la tarea.
  - El indicador filtra la lista.
  - El proyecto o el cambio creado se abre; la propuesta de cartera sale como texto.
  - La vista compartida la ven los demás; los botones solo salen en las propias.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-354 · Orden de las tareas de un sprint (PENDIENTE 90)
- **Ruta:** `/sprints` (ficha del sprint) · **Rol:** pm · **Tipo:** funcional
- **Precondición:** Un sprint con tres tareas o más.
- **Pasos:**
  1. Abrir la ficha del sprint y bajar la primera tarea con «Bajar».
  2. Subir la última con «Subir».
  3. Recargar la página.
- **Esperado:**
  - Cada pulsación mueve la tarea un puesto y lo confirma con un aviso.
  - La primera no tiene «Subir» activo ni la última «Bajar».
  - El orden se mantiene al recargar. Con el sprint de otra empresa o de otro proyecto la ruta responde que no existe.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-355 · Gantt con muchas tareas: bajar y subir
- **Ruta:** `/gantt` (también el Gantt del proyecto y de épicas) · **Rol:** pm · **Tipo:** regresión
- **Precondición:** Un proyecto con más de 100 tareas (la demo).
- **Pasos:**
  1. Bajar hasta el final con la rueda sobre el diagrama y después sobre la columna de nombres.
  2. Subir de nuevo.
- **Esperado:**
  - Los nombres y las barras salen siempre alineados en cada tramo, sin huecos vacíos ni tener que volver a subir.
  - La rueda sobre los nombres desplaza el diagrama.
  - La tarjeta no se estira más que el diagrama.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-356 · Código de proyecto repetido
- **Ruta:** `/projects` (nuevo proyecto) · **Rol:** pm · **Tipo:** negativo
- **Precondición:** existe un proyecto con código «ALPHA» en la empresa.
- **Pasos:**
  1. Crear un proyecto escribiendo el código «ALPHA».
  2. Crear otro dejando el código vacío.
- **Esperado:**
  - El primero no se crea y sale «Ya hay un proyecto con el código ALPHA» (409) en el idioma de la persona; antes se creaba con otro código sin avisar.
  - El segundo recibe el siguiente código de la numeración y queda en la empresa de quien lo crea.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-357 · Importar proyectos y tareas desde Excel
- **Ruta:** `/projects` (botón «Importar») · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** cliente «Acme Industries SA» y persona luis.vega en la empresa; existe el proyecto «ALPHA». PENDIENTE 98.
- **Pasos:**
  1. Pulsar «Importar», «Descargar plantilla» y rellenar: fila 2 código «IMP-01», nombre «Implantación del ERP», cliente «Acme Industries SA», jefe de proyecto ana.torres, tarea «Toma de requisitos» para luis.vega; fila 3 «IMP-01» con la tarea «Diseño»; fila 4 «ALPHA» con una tarea nueva; fila 5 «ALPHA» con el título de una tarea que ya tiene.
  2. Subirlo, revisar e importar.
- **Esperado:**
  - Revisión: filas 2 a 4 «Nueva» (alta del proyecto y de la tarea; alta de la tarea; alta de la tarea), fila 5 «Ya existe».
  - Resultado «Proyectos: 1 · Tareas: 3». «IMP-01» sale con su cliente, su jefe de proyecto y sus dos tareas con código TSK; «ALPHA» no se duplica.
  - Un cliente o un correo que no existen en la empresa salen como error de su fila y columna («No hay ninguno con…»); un cliente con nombre repetido pide el NIF.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-358 · Importar proyectos: todo o nada
- **Ruta:** `/projects` (botón «Importar») · **Rol:** admin · **Tipo:** negativo
- **Precondición:** la empresa tiene un límite de proyectos en su plan al que le queda uno libre. PENDIENTE 98.
- **Pasos:**
  1. Importar un Excel con tres proyectos nuevos y sin errores en la revisión.
- **Esperado:**
  - Sale «Fila 3: …límite… de su plan» y no se crea ninguno de los tres (tampoco el primero): todo o nada.
  - Auditoría: no queda ningún «CREATE» ni «IMPORT» de ese intento.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-359 · Un solo indicador de riesgo en la tarjeta, nada en los terminados
- **Ruta:** `/projects` (vista de tarjetas y de lista) · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** proyectos de la demo en marcha con riesgo alto o crítico y otros cerrados, completados o cancelados. PENDIENTE 109.
- **Pasos:**
  1. Abrir `/projects` en tarjetas y mirar un proyecto activo con riesgo alto y uno cerrado.
  2. Pasar a la vista de lista y mirar la columna «Riesgo» de los mismos.
- **Esperado:**
  - Cada tarjeta en marcha enseña **una sola** pastilla de riesgo con su nombre («Riesgo alto», «Riesgo bajo»…; en inglés «High risk», en chino «高风险»), la misma que su columna «Riesgo» de la lista y la que se edita en el formulario. Nunca «BAJA» y «Riesgo crítico» a la vez.
  - Los proyectos cerrados, completados, cancelados o archivados no enseñan riesgo (tarjeta sin pastilla; lista con «—»).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-360 · «En riesgo» y «>90 % presupuesto» solo cuentan proyectos en marcha
- **Ruta:** `/projects` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** al menos un proyecto cerrado con más del 90 % del presupuesto gastado y riesgo alto. PENDIENTE 109.
- **Pasos:**
  1. Anotar las cifras «En riesgo» y «>90 % presupuesto».
  2. Pulsar cada cifra (filtra la lista).
- **Esperado:**
  - El proyecto cerrado no suma en ninguna de las dos ni sale al filtrar por ellas; un proyecto en planificación, activo, en pausa o en espera sí.
  - La cifra coincide con el número de proyectos que deja el filtro.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-361 · Previsión de desvío del modelo en la ficha, con su nombre
- **Ruta:** `/projects` → pulsar un proyecto (ficha en ventana) · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** un proyecto activo con tareas e imputaciones. PENDIENTE 109.
- **Pasos:**
  1. Abrir la ficha del proyecto y pasar el ratón por la pastilla que sigue a «Previsión de desvío:».
- **Esperado:**
  - Junto al riesgo del proyecto sale «Previsión de desvío:» con el nivel que calcula el modelo (CPI, SPI, presupuesto y avance en el globo, con coma decimal en castellano: «0,95»).
  - En la lista de tarjetas ya no se pide una previsión por tarjeta (en la pestaña Red del navegador no hay `POST /predictions/overrun-risk` al abrir `/projects`).
  - En un proyecto cerrado no sale la previsión.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PRY-362 · Lista de proyectos por páginas y cifras exactas (PENDIENTE 138 y 154)
- **Ruta:** `/projects` · **Rol:** admin (administrador de la demo) · **Tipo:** rendimiento
- **Precondición:** la demo (más de 300 proyectos). Pestaña «Red» de las herramientas del navegador abierta.
- **Pasos:**
  1. Abrir «Proyectos» en vista de tarjetas y bajar hasta el final.
  2. Pasar a la vista «Lista» y bajar con la rueda hasta el final de la tabla.
  3. Pulsar la tarjeta «En riesgo» y luego «>90% presupuesto».
- **Esperado:**
  - Al abrir sale una sola petición `GET /projects?…page=1&page_size=50` y una `GET /projects/summary`; al llegar al
    final de las tarjetas aparece «Se muestran 50 de N» y se pide la página 2 sola (o con «Cargar más»).
  - En la lista solo están en la página las filas visibles; al acercarse al final se pide la página siguiente.
  - Las tarjetas «En riesgo» y «>90% presupuesto» filtran en el servidor (`cifra=riesgo|presupuesto`) y el número de
    proyectos que quedan es el mismo de la tarjeta.
- **Resultado:** ☐ OK ☐ KO — notas:
