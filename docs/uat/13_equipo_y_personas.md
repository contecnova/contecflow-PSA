# UAT · Equipo y personas (EQU)

Casos de aceptación del grupo «Equipo y personas» del menú lateral: panel de equipo, recursos, planificación, capacidad, previsión, planificador visual, habilidades, organigrama, OKRs, evaluaciones y formación.

| Pantalla | Ruta | Casos |
|---|---|---|
| Panel de equipo | `/team-dashboard` | UAT-EQU-001 a 003, 046 a 051 (9) |
| Recursos | `/resources` | UAT-EQU-004 a 011, 052 a 067 (24) |
| Planificación de recursos | `/resources/planning` | UAT-EQU-012 a 015, 068 a 072 (9) |
| Capacidad | `/capacity` | UAT-EQU-016 a 020, 073 a 077 (10) |
| Previsión de recursos | `/resource-forecast` | UAT-EQU-021, 023, 078 a 082 (7) |
| Planificador visual | `/resource-scheduler` | UAT-EQU-022, 083 a 091 (10) |
| Habilidades | `/skills` | UAT-EQU-024 a 027, 092 a 103 (16) |
| Organigrama | `/org-chart` | UAT-EQU-028 a 031, 104 a 111 (12) |
| OKRs | `/okrs` | UAT-EQU-032 a 035, 112 a 119 (12) |
| Evaluaciones de desempeño | `/performance-reviews` | UAT-EQU-036 a 040, 120 a 140, 151 (27) |
| Formación y certificaciones | `/training` | UAT-EQU-041 a 045, 141 a 150, 152 (16) |
| Todo se abre, se edita y se enlaza | varias | UAT-EQU-153 a 157 (5) |

Total: 157 casos.

## Panel de equipo (`/team-dashboard`)

### UAT-EQU-001 · Ver el panel del equipo
- **Ruta:** `/team-dashboard` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sesión como `ana.torres`; personas con departamento y rol, objetivos OKR, formaciones y ausencias cargados.
- **Pasos:**
  1. Abrir «Panel de equipo» desde el menú Equipo y personas.
  2. Leer la cabecera (título y «Métricas de capacidad, rendimiento y desarrollo del equipo») y comprobar que no hay botón «Exportar Excel».
  3. Revisar las seis tarjetas: «Personas en equipo», «OKRs activos», «Evaluaciones que te tocan», «Formaciones», «Ausencias hoy» y «Ausencias pendientes».
  4. Comparar «Personas en equipo» con el total de la pantalla Recursos y «Ausencias pendientes» con la pestaña «Por decidir» de Ausencias.
- **Esperado:**
  - Mientras carga se ve el indicador de carga y después aparecen las tarjetas sin errores en pantalla.
  - Las cifras coinciden con las demás pantallas (Recursos, OKRs, Formación, Ausencias).
  - «OKRs activos» muestra debajo «{n} completados» solo si hay objetivos completados; «Formaciones» muestra «{n} completadas · {n} en curso».
  - «Evaluaciones que te tocan» y las ausencias se marcan en tono de aviso cuando son mayores que cero.
  - No se ve ningún UUID ni identificador interno.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-002 · Panel para jefe de equipo y RR. HH.
- **Ruta:** `/team-dashboard` · **Rol:** hr (rrhh@example.com) y team_lead · **Tipo:** funcional
- **Precondición:** Sesión como `rrhh@example.com`. Para el segundo paso, una persona con rol team_lead creada con UAT-ROL-001 (no existe en la demo).
- **Pasos:**
  1. Como RR. HH., abrir «Panel de equipo» desde el menú.
  2. Cerrar sesión, entrar como la persona con rol team_lead y repetir.
- **Esperado:**
  - Ambos roles ven la entrada «Panel de equipo» en el menú y la pantalla abre con sus tarjetas y distribuciones.
  - Una consulta secundaria sin permiso (por ejemplo las formaciones o las ausencias de otros) no rompe la pantalla: esa tarjeta se muestra a cero o vacía, sin trazas técnicas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-003 · El empleado no entra
- **Ruta:** `/team-dashboard` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Comprobar que «Panel de equipo» no aparece en el menú.
  2. Escribir `/team-dashboard` en la barra de direcciones.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún dato de la pantalla pedida.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-046 · Indicadores circulares: utilización, OKRs y formación
- **Ruta:** `/team-dashboard` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Horas imputadas esta semana, al menos un OKR y una inscripción a formación.
- **Pasos:**
  1. Localizar «Utilización del equipo esta semana», «OKRs completados» y «Formación completada».
  2. Comparar la utilización con la carga media de la pantalla Recursos.
  3. Comparar «{completados} de {total} objetivos» con la pantalla OKRs y «{completadas} de {total} formaciones» con Formación.
- **Esperado:**
  - La utilización lleva debajo «Buen aprovechamiento» (70 % o más), «Capacidad disponible» (50 a 69 %) o «Baja ocupación» (menos de 50 %) con el color que corresponde.
  - Los porcentajes de OKRs y formación coinciden con las cifras de las otras pantallas.
  - Un indicador sin datos (sin OKRs o sin formaciones) no se dibuja; si no hay ninguno de los tres, no aparece la fila de indicadores.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-047 · Distribución por departamento y por rol
- **Ruta:** `/team-dashboard` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Personas de la demo con departamentos y roles distintos, alguna sin departamento.
- **Pasos:**
  1. Revisar «Distribución por departamento» y «Distribución por rol».
  2. Contar las personas de un departamento en Recursos (filtro por departamento) y comparar con la barra.
- **Esperado:**
  - Cada sección muestra como máximo seis filas ordenadas de mayor a menor, con el recuento al lado del título.
  - Las personas sin departamento se agrupan como «Sin departamento» y las que no tienen rol, como «Sin rol».
  - Los roles se leen con su nombre en castellano (por ejemplo «Empleado» o «PM»), nunca con el código interno.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-048 · Estado de OKRs
- **Ruta:** `/team-dashboard` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Objetivos en distintos estados (completado, en progreso, sin iniciar, cancelado).
- **Pasos:**
  1. Revisar «Estado de OKRs».
  2. Cancelar un objetivo en `/okrs` y volver al panel.
- **Esperado:**
  - Aparecen solo las categorías con objetivos: «Completados», «En progreso», «Sin iniciar» y «Cancelados».
  - Tras cancelar, «Cancelados» sube en uno y «En progreso» o «Sin iniciar» baja en uno.
  - Sin ningún OKR la sección «Estado de OKRs» no aparece.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-049 · Distribuciones vacías
- **Ruta:** `/team-dashboard` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Entorno de pruebas aislado sin personas con departamento ni rol (o base recién creada).
- **Pasos:**
  1. Abrir «Panel de equipo».
- **Esperado:**
  - Se leen «Sin departamentos definidos» con «Asigna un departamento a cada persona en su ficha para ver la distribución.» y «Sin roles definidos» con «Cuando las personas tengan un rol asignado verás aquí su distribución.».
  - No hay «NaN», barras rotas ni errores.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-050 · El externo no entra
- **Ruta:** `/team-dashboard` · **Rol:** subcontractor (crear con UAT-ROL-001) · **Tipo:** seguridad
- **Precondición:** Persona externa con acceso creada con UAT-ROL-001 (no existe en la demo).
- **Pasos:**
  1. Entrar como el externo y escribir `/team-dashboard`.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún dato del equipo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-051 · Panel de equipo en inglés y chino
- **Ruta:** `/team-dashboard` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Idioma cambiado desde el perfil.
- **Pasos:**
  1. Abrir el panel en inglés y repetir en chino.
- **Esperado:**
  - Tarjetas, indicadores, secciones y estados vacíos se leen traducidos; no quedan textos en español ni claves sin traducir.
  - El nombre de los roles en las barras también sale en el idioma elegido.
- **Resultado:** ☐ OK ☐ KO — notas:

## Recursos (`/resources`)

### UAT-EQU-004 · Lista de personas del equipo
- **Ruta:** `/resources` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sesión como `ana.torres`; personas de la demo con carga, horas y proyectos.
- **Pasos:**
  1. Abrir «Recursos» (pestaña «Equipo», la de por defecto).
  2. Revisar las cuatro tarjetas de arriba: «Total personas», «Disponibles (<60%)», «Sobrecargados» y «Carga media equipo».
  3. Revisar una tarjeta de persona: nombre, cargo y departamento, «Carga», «Horas/sem», «Proyectos», barra «Utilización».
  4. Escribir en «Buscar por nombre, cargo o departamento» el nombre de una persona, después un cargo y después un departamento.
  5. Borrar el texto y escribir algo que no exista.
- **Esperado:**
  - Mientras carga se lee «Cargando recursos...».
  - La búsqueda filtra por nombre, cargo, departamento o empresa externa; con algo inexistente se lee «Sin recursos» con «No hay personas que coincidan con el filtro actual».
  - Las personas sobrecargadas llevan el icono «Sobrecarga detectada» y la tarjeta se resalta; «Sobrecargados» sube en rojo si hay alguna.
  - Una persona externa lleva su marca de externo.
  - Ana no ve la tarifa por hora en ninguna tarjeta.
  - Aparece el botón «Exportar Excel» en la cabecera.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-052 · Filtrar por departamento, ordenar y cambiar de vista
- **Ruta:** `/resources` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Personas en varios departamentos.
- **Pasos:**
  1. Abrir el desplegable «Departamento» (opción «Todos los departamentos») y elegir uno.
  2. Abrir «Ordenar recursos» y elegir sucesivamente «Nombre A-Z», «Carga %», «Departamento» y «Rol».
  3. Cambiar la vista con el selector de vista (rejilla y tabla).
  4. En la tabla, pulsar las cabeceras «Recurso», «Departamento», «Rol», «Carga %», «Horas/sem» y «Proyectos» para ordenar.
  5. Combinar departamento y texto de búsqueda.
- **Esperado:**
  - El filtro de departamento deja solo a sus personas y se combina con la búsqueda.
  - Cada criterio ordena de verdad (por ejemplo «Carga %» deja arriba a quien tiene mayor carga) y la tabla muestra el rol con su nombre en castellano («Empleado», «PM», «RRHH»…).
  - La tabla conserva el filtro y el orden al volver a la rejilla.
  - Con el filtro sin personas se lee «Sin recursos».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-005 · Mapa de calor: carga por persona y semana
- **Ruta:** `/resources` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Reservas y asignaciones existentes en las próximas semanas.
- **Pasos:**
  1. Abrir la pestaña «Mapa de calor».
  2. Revisar las cuatro tarjetas: «Sobrecargados», «Alta carga (>85%)», «Infrautilizados (<20%)» y «Personas totales».
  3. Cambiar el horizonte con el selector de periodo (semanas) y comprobar que las columnas cambian.
  4. Pasar el ratón por una celda con horas.
  5. Revisar la leyenda («Sobrecargado», «Alta carga», «Normal», «Libre») y la nota «Reserva confirmada» / «Reserva tentativa».
- **Esperado:**
  - Cada fila muestra la persona, su rol y «{pct}% de media»; cada celda, el porcentaje y las horas confirmadas («Nh») y tentativas («Nh~»).
  - El detalle de la celda indica capacidad, confirmadas, tentativas, disponible y utilización de esa semana.
  - Una celda sin horas muestra «—».
  - No hay opción de «próximo año»: el horizonte máximo son 52 semanas.
  - Sin datos se lee «Sin datos» con «Sin datos que mostrar».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-053 · Mapa de calor: filtrar por estado de carga
- **Ruta:** `/resources` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Mapa de calor con personas en distintos estados.
- **Pasos:**
  1. En «Filtrar por carga» elegir «Solo sobrecargados», después «Alta carga» y «Infrautilizados».
  2. Volver a «Todos».
- **Esperado:**
  - Cada opción deja solo a las personas con alguna semana en ese estado (infrautilizados: los que están por debajo del 20 % de media).
  - Si nadie cumple, se lee «Sin datos».
  - Con «Todos» vuelve la lista completa.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-054 · Mapa de calor: nueva reserva desde el botón y desde una celda
- **Ruta:** `/resources` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Persona con capacidad libre y un proyecto activo.
- **Pasos:**
  1. Pulsar «Nueva reserva».
  2. En «Nueva reserva» elegir «Persona *», un proyecto (o «Sin proyecto»), tipo «Confirmada», «H/día» 4, fechas de inicio y fin y un motivo en «Motivo de la reserva...».
  3. Pulsar «Crear reserva».
  4. Pulsar una celda de otra persona del mapa y comprobar los datos precargados.
- **Esperado:**
  - La reserva se crea, el modal se cierra y la celda de esas semanas sube de carga.
  - Al pulsar una celda, el modal se abre con esa persona y el lunes de esa semana ya elegidos.
  - Los tipos se leen «Confirmada» y «Tentativa», no «hard» ni «soft».
  - No se ve ningún identificador técnico en la lista de personas ni de proyectos (solo nombre y código).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-055 · Nueva reserva: validaciones y rechazos del servidor
- **Ruta:** `/resources` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Modal «Nueva reserva» abierto; una persona con una reserva ya existente en un proyecto.
- **Pasos:**
  1. Pulsar «Crear reserva» sin elegir persona ni fecha de fin.
  2. Poner «H/día» a 0 y luego a 25.
  3. Poner fecha de fin anterior a la de inicio.
  4. Repetir una reserva de la misma persona y el mismo proyecto en fechas solapadas.
  5. Crear una reserva «Confirmada» con tantas horas al día que supere la capacidad semanal; repetirla como «Tentativa».
- **Esperado:**
  - Se leen bajo cada campo «La persona es obligatoria», «La fecha de fin es obligatoria», «Las horas por día deben ser al menos 1», «Las horas por día no pueden superar 24» y «La fecha de fin no puede ser anterior a la de inicio»; no se crea nada.
  - El duplicado se rechaza con «Este usuario ya tiene una reserva para este proyecto en las fechas indicadas.».
  - La confirmada que desborda se rechaza con el mensaje «Semana del …: ya tiene … h comprometidas y esta reserva suma … h; su capacidad es … h. Resérvala como tentativa (soft) o ajusta las horas.»; la misma como «Tentativa» sí se crea (no bloquea).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-056 · Ver y eliminar reservas
- **Ruta:** `/resources` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Al menos una reserva activa.
- **Pasos:**
  1. En «Mapa de calor» pulsar «Ver reservas».
  2. Revisar la lista «Reservas activas» (persona, tipo, proyecto, fechas, «h/día» y «h total»).
  3. Pulsar «Eliminar reserva» y cancelar la confirmación; repetir y aceptar «¿Eliminar reserva?».
  4. Pulsar «Volver al mapa».
- **Esperado:**
  - Al cancelar no cambia nada; al aceptar la reserva desaparece de la lista y la carga del mapa baja.
  - Una reserva sin proyecto se lee «Sin proyecto».
  - Sin reservas se lee «Sin reservas» con «Sin reservas activas».
  - «Volver al mapa» regresa a la rejilla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-057 · Riesgo de agotamiento: ver y filtrar
- **Ruta:** `/resources` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Personas con sobrecarga sostenida.
- **Pasos:**
  1. Abrir la pestaña «Riesgo de agotamiento».
  2. Revisar los cuatro contadores («Saludable», «Atención», «Riesgo», «Crítico»).
  3. Pulsar los filtros «Todos», «Atención», «Riesgo» y «Crítico» (grupo «Filtrar por nivel de riesgo»).
  4. Revisar una tarjeta: nombre, cargo, nivel, «Carga actual», «Media 4 sem», «Racha (sem)», mini barras de las últimas semanas y factores.
- **Esperado:**
  - Cada filtro muestra solo personas de ese nivel y el filtro activo queda marcado.
  - «Carga actual» en rojo por encima del umbral de sobrecarga, «Media 4 sem» en aviso por encima del 90 % y «Racha (sem)» en rojo desde 3 semanas.
  - Pasar el ratón por una barra muestra «Sem -{n}: {pct}%».
  - Sin nadie en el filtro se lee «Sin recursos en riesgo» con «No se han encontrado recursos para los filtros actuales.».
  - Mientras carga se lee «Analizando patrones de carga...».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-058 · Riesgo de agotamiento: recalcular
- **Ruta:** `/resources` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Pestaña «Riesgo de agotamiento» abierta.
- **Pasos:**
  1. Pulsar «Recalcular».
  2. Pulsarlo de nuevo más de diez veces en menos de un minuto.
- **Esperado:**
  - El botón muestra «Calculando...» y, al acabar, las tarjetas se refrescan en el momento (no a los cinco minutos).
  - Superado el límite de uso se muestra un aviso de error legible («Algo ha fallado. Inténtalo de nuevo.» o el mensaje del servidor) sin trazas técnicas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-006 · Búsqueda de perfiles
- **Ruta:** `/resources` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Catálogo de habilidades cargado y personas con habilidades.
- **Pasos:**
  1. Abrir la pestaña «Búsqueda de perfiles» (texto «Encuentra los mejores recursos para tu proyecto»).
  2. Antes de buscar, leer el panel derecho.
  3. En «Habilidades requeridas» elegir una del desplegable «Seleccionar habilidad...» y pulsar «Añadir»; añadir otra con un atajo «+React».
  4. Elegir «Rol» (por ejemplo «Project Manager»), «Horas necesarias», «Tarifa máx. por hora» e «Inicio» y «Fin».
  5. Pulsar «Buscar recursos».
  6. Quitar una habilidad con la aspa («Quitar {skill}») y buscar de nuevo.
- **Esperado:**
  - Antes de buscar se lee «Busca el perfil adecuado» con «Configura los criterios y pulsa "Buscar recursos"».
  - El botón pasa a «Buscando...» y después aparece un mensaje de resumen y una lista numerada («Puesto 1», «Puesto 2»…).
  - Cada candidato muestra su porcentaje total y su recomendación, los cuatro desgloses («Habilidades», «Disponibilidad», «Carga», «Coste»), «{n} h disponibles», «{n} tareas activas», las habilidades que cumple y «Faltan: …».
  - Las personas salen ordenadas de mayor a menor encaje.
  - Una habilidad ya añadida deja de aparecer en el desplegable y en los atajos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-059 · Búsqueda de perfiles: tarifa máxima y errores
- **Ruta:** `/resources` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Pestaña «Búsqueda de perfiles» abierta.
- **Pasos:**
  1. Buscar con una tarifa máxima muy baja y una habilidad que casi nadie tenga.
  2. Buscar sin ninguna habilidad ni rol.
  3. Cortar la conexión con el servidor y pulsar «Buscar recursos».
- **Esperado:**
  - Sin candidatos aparece el mensaje del resultado y ninguna tarjeta; no hay errores ni «NaN».
  - Con una tarifa máxima, ningún candidato la supera.
  - Con el servidor cortado se lee «Algo ha fallado. Inténtalo de nuevo.» o el mensaje del servidor, y el botón vuelve a estar activo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-060 · Búsqueda de perfiles: acceso de RR. HH.
- **Ruta:** `/resources` · **Rol:** hr (rrhh@example.com) · **Tipo:** funcional
- **Precondición:** Sesión como `rrhh@example.com`.
- **Pasos:**
  1. Abrir «Recursos» → «Búsqueda de perfiles» y buscar una habilidad.
- **Esperado:**
  - La búsqueda funciona y los candidatos con tarifa muestran su importe «{importe}/h».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-007 · Editar un recurso
- **Ruta:** `/resources` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Sesión como `admin`.
- **Pasos:**
  1. En «Recursos» pulsar «Editar» en la tarjeta de una persona («Editar a {nombre}»).
  2. En «Editar recurso» cambiar «Cargo», «Departamento» (desplegable con «— Sin departamento —»), «Capacidad semanal» y «Tarifa por hora».
  3. Pulsar «Guardar cambios» (muestra «Guardando...»).
  4. Repetir cambiando solo la tarifa y volver a abrir la ficha.
- **Esperado:**
  - Los cambios se ven al momento en la tarjeta, en el Mapa de calor y en Capacidad.
  - El desplegable de «Rol» no ofrece «Externo» (el externo nace de «Nuevo externo»).
  - El cambio de tarifa, rol, correo o responsable queda en la cadena de auditoría (Ajustes → Auditoría) con valores anterior y nuevo, usuario y fecha; el cambio de cargo, departamento o capacidad no genera entrada propia.
  - «Cancelar» cierra sin guardar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-061 · Editar un recurso: datos no válidos
- **Ruta:** `/resources` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** negativo
- **Precondición:** Modal «Editar recurso» abierto.
- **Pasos:**
  1. Poner un correo mal formado o repetido de otra persona y pulsar «Guardar cambios».
  2. Vaciar «Nombre completo» y guardar.
  3. Poner una capacidad semanal absurda (por ejemplo 500).
- **Esperado:**
  - El servidor rechaza cada dato y el mensaje aparece bajo el campo afectado (o como aviso «Algo ha fallado. Inténtalo de nuevo.» si no es de un campo); el modal sigue abierto y nada cambia.
  - Se conserva lo escrito en el resto de campos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-062 · Solo administración edita recursos
- **Ruta:** `/resources` · **Rol:** pm (ana.torres) y hr (rrhh@example.com) · **Tipo:** seguridad
- **Precondición:** Sesión como `ana.torres`, después como `rrhh@example.com`.
- **Pasos:**
  1. Abrir «Recursos» y buscar el botón «Editar» en las tarjetas.
- **Esperado:**
  - Ni PM ni RR. HH. ven el botón «Editar» (el cambio de capacidad, departamento y tarifa está reservado a administración).
  - Ningún cambio de ficha es posible desde esta pantalla con esos roles.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-008 · Tarifas solo con permiso de costes
- **Ruta:** `/resources` · **Rol:** hr (rrhh) · **Tipo:** seguridad
- **Precondición:** Personas con tarifa por hora informada.
- **Pasos:**
  1. Como `rrhh@example.com`, abrir «Recursos» y revisar la tarjeta de una persona con tarifa (línea «Tarifa» con «{importe}/h»).
  2. Cambiar a la vista de tabla y buscar la columna «Tarifa/hora».
  3. Repetir como `admin`.
  4. Repetir como `ana.torres`.
- **Esperado:**
  - RR. HH. y administración ven la tarifa en la tarjeta y la columna «Tarifa/hora» en la tabla (formateada en la moneda de la empresa).
  - Ana (PM) no ve ni la línea ni la columna.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-009 · Nuevo recurso externo
- **Ruta:** `/resources` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sesión como `ana.torres`; al menos un proveedor activo en Subcontratistas.
- **Pasos:**
  1. Pulsar «Nuevo externo» en la cabecera.
  2. En «Nuevo externo» («Persona de un proveedor que trabaja como un interno») elegir «Proveedor» y rellenar nombre, «Rol / cargo», «Correo», coste y venta por hora, «Capacidad semanal (h)», «Disponible desde» y «Disponible hasta», «Responsable interno» y «Notas».
  3. Pulsar «Dar de alta».
- **Esperado:**
  - Mientras falten el proveedor, el nombre o el responsable interno, «Dar de alta» está desactivado.
  - Al crearse se lee «Externo dado de alta» y el externo aparece en la lista de Recursos con su marca de externo.
  - La moneda del externo se propone según la del proveedor elegido.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-063 · Nuevo externo con acceso: credenciales una sola vez
- **Ruta:** `/resources` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Modal «Nuevo externo» abierto con proveedor y responsable elegidos.
- **Pasos:**
  1. Activar «Con acceso (login)» y dar de alta.
  2. Leer la ventana «Externo dado de alta».
  3. Pulsar «Entendido» y volver a abrir el externo.
  4. Repetir sin «Con acceso (login)».
- **Esperado:**
  - Con acceso se muestran «Usuario» y «Contraseña temporal» con el aviso «La contraseña solo se muestra ahora. Deberá cambiarla al entrar por primera vez.».
  - Tras «Entendido» la contraseña no se puede volver a ver.
  - Sin acceso se muestra el aviso «Externo dado de alta», no hay ventana de credenciales y se informa de que sus horas se registran con un parte manual en Subcontratistas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-064 · Nuevo externo: sin proveedores y datos obligatorios
- **Ruta:** `/resources` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Entorno con y sin proveedores activos.
- **Pasos:**
  1. Abrir «Nuevo externo» sin ningún proveedor activo.
  2. Con proveedores, dejar nombre o responsable vacíos.
  3. Poner «Disponible hasta» anterior a «Disponible desde» o un correo ya usado, y dar de alta.
- **Esperado:**
  - Sin proveedores se lee «No hay proveedores activos: créalos en Subcontratistas.» y no se puede dar de alta.
  - Con obligatorios vacíos el botón permanece desactivado.
  - Los datos incorrectos se rechazan con el mensaje bajo el campo afectado o como aviso de error, y no se crea ninguna persona.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-065 · «Nuevo externo» no aparece para RR. HH.
- **Ruta:** `/resources` · **Rol:** hr (rrhh@example.com) · **Tipo:** seguridad
- **Precondición:** Sesión como `rrhh@example.com`.
- **Pasos:**
  1. Abrir «Recursos» y mirar la cabecera.
- **Esperado:**
  - No se ve el botón «Nuevo externo» (el alta de externos es de administración y PM); el resto de la pantalla funciona.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-010 · El jefe de equipo no abre Recursos
- **Ruta:** `/resources` · **Rol:** team_lead (crear con UAT-ROL-001; no existe en la demo) · **Tipo:** seguridad
- **Precondición:** Persona con rol team_lead creada con UAT-ROL-001.
- **Pasos:**
  1. Comprobar que «Recursos» no aparece en el menú.
  2. Escribir `/resources`.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún dato de la pantalla pedida.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-011 · El empleado no abre Recursos
- **Ruta:** `/resources` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Escribir `/resources`.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún dato de la pantalla pedida.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-066 · El externo no abre Recursos
- **Ruta:** `/resources` · **Rol:** subcontractor (crear con UAT-ROL-001) · **Tipo:** seguridad
- **Precondición:** Persona externa con acceso creada con UAT-ROL-001.
- **Pasos:**
  1. Comprobar que «Recursos» no aparece en el menú y escribir `/resources`.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se cargan datos de personas ni tarifas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-067 · Recursos en inglés y chino
- **Ruta:** `/resources` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Idioma cambiado desde el perfil.
- **Pasos:**
  1. Abrir «Recursos» en inglés y en chino y recorrer las cuatro pestañas, el modal «Nueva reserva» y «Nuevo externo».
- **Esperado:**
  - Pestañas, tarjetas, niveles de riesgo, estados del mapa, validaciones y vacíos se leen traducidos; no quedan textos en español ni claves sin traducir.
  - Los tipos de reserva y los roles salen con su nombre traducido.
- **Resultado:** ☐ OK ☐ KO — notas:

## Planificación de recursos (`/resources/planning`)

### UAT-EQU-012 · Disponibilidad: carga por persona y semana
- **Ruta:** `/resources/planning` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Tareas con fechas y estimación asignadas a varias personas; alguna ausencia aprobada.
- **Pasos:**
  1. Abrir «Planificación de recursos» desde el menú (subtítulo «Disponibilidad, habilidades, alertas, histórico y nivelación»); la pestaña «Disponibilidad» es la de por defecto.
  2. Revisar la rejilla «Carga por persona» (personas en filas, semanas en columnas) y pasar el ratón por una celda.
  3. Leer la leyenda («Carga correcta», «Por debajo de su jornada», «Sobrecarga») y la nota explicativa.
  4. Cambiar «Ver la carga por» de «Semanas» a «Horario» y volver.
  5. Comparar la carga de una persona con sus tareas en `/tasks`.
  6. Pulsar el nombre de una persona; cerrar su ficha y pulsar una de sus semanas.
- **Esperado:**
  - Cada celda muestra el porcentaje de carga y su detalle («{h} h de {c} h ({p} h de este proyecto)»).
  - Los festivos y las ausencias aprobadas quedan fuera de la capacidad de esa semana.
  - «Horario» muestra el turno o la jornada de cada persona por día.
  - El nombre abre la ficha de la persona encima de la pantalla; la semana lleva a su previsión en `/resource-forecast` (solo si el rol puede abrirla).
  - Aparece el botón «Exportar Excel» en la cabecera.
  - Sin carga que mostrar se lee «No hay carga que mostrar».
  - Con la empresa de la demo se abre en unos 3 segundos la primera vez y al momento las siguientes (antes bajaba todas las tareas de la empresa).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-013 · Habilidades: equipo de un proyecto y quién está libre
- **Ruta:** `/resources/planning` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con equipo y habilidades registradas en el catálogo.
- **Pasos:**
  1. Abrir la pestaña «Habilidades».
  2. En «Proyecto» elegir uno (la opción inicial es «Elige un proyecto»).
  3. Revisar «Habilidades del equipo del proyecto» (cada persona con sus habilidades y nivel: «Básico», «Intermedio», «Avanzado», «Experto»).
  4. En «Habilidades del catálogo que nadie del equipo tiene», pulsar una habilidad.
  5. En «Quién está libre con la habilidad» elegir otra habilidad del desplegable «Elige una habilidad».
- **Esperado:**
  - Al pulsar una habilidad que falta, el desplegable la selecciona y aparece la tabla «Persona», «Nivel», «Horas libres» y «Carga» con las personas que la tienen.
  - Si nadie la tiene se lee «Nadie tiene esta habilidad».
  - Un proyecto sin habilidades registradas muestra «El equipo no tiene habilidades registradas.».
  - Los nombres son de personas, nunca identificadores; una persona ya no visible se lee con el texto estándar de persona no disponible.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-068 · Alertas de recursos: ver y marcar como vistas
- **Ruta:** `/resources/planning` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Alertas de recursos pendientes (sobrecarga, falta de habilidad o sin asignación).
- **Pasos:**
  1. Abrir la pestaña «Alertas».
  2. Revisar las columnas «Persona», «Alerta», «Gravedad» y «Fecha».
  3. Pulsar «Marcar como vista» en una alerta.
  4. Marcar «Ver también las ya vistas».
- **Esperado:**
  - Los tipos se leen «Sobrecarga», «Falta una habilidad» y «Sin asignación», y las gravedades «Info», «Aviso» y «Crítica» con su color.
  - Al marcar como vista, la alerta desaparece de la lista y reaparece con «Ver también las ya vistas» sin botón de marcar.
  - Sin alertas se lee «Sin alertas de recursos» con «Aquí aparecen las sobrecargas, faltas de habilidad y personas sin asignación.».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-069 · Histórico de utilización
- **Ruta:** `/resources/planning` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Semanas pasadas con horas planificadas e imputadas.
- **Pasos:**
  1. Abrir la pestaña «Histórico».
  2. Revisar las columnas «Persona», «Semana», «Planificadas», «Reales», «Utilización» y «Facturable».
  3. Cambiar «Semanas hacia atrás» a 4, a 52, a 0 y a 100.
- **Esperado:**
  - Cada fila muestra horas planificadas y reales de la persona y semana, con la utilización y el porcentaje facturable (o «—» si no hay dato).
  - El campo solo admite de 1 a 52: 0 se corrige a 1 y 100 a 52.
  - Sin datos se lee «Sin histórico de utilización» con «Todavía no hay semanas con horas planificadas o imputadas en este periodo.».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-014 · Nivelación de carga
- **Ruta:** `/resources/planning` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyecto con tareas no críticas, con holgura, asignadas a una persona sobrecargada.
- **Pasos:**
  1. Abrir la pestaña «Nivelación».
  2. Antes de elegir proyecto, leer el estado vacío.
  3. Elegir el proyecto en «Proyecto».
  4. Revisar «Sobrecarga actual», «Sobrecarga tras nivelar» y «Tareas a mover», y la tabla (tarea, persona, «Antes», «Después», «Retraso»).
  5. Marcar una tarea y pulsar «Aplicar marcadas (1)».
  6. Pulsar «Aplicar todo» con el resto.
- **Esperado:**
  - Sin proyecto se lee «Elige un proyecto» con «Elige un proyecto en el selector de arriba para ver y aplicar su nivelación de carga.».
  - La propuesta solo retrasa tareas no críticas dentro de su holgura y no alarga el proyecto.
  - Nada cambia hasta confirmar; al aplicar se lee «Nivelación aplicada: {n} tareas movidas» y las fechas de las tareas cambian en la planificación del proyecto.
  - Si queda sobrecarga se lista en «Sobrecarga que queda» («{horas} / {capacidad} h»).
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario, el proyecto y las tareas movidas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-070 · Nivelación: sin sobrecarga o sin margen
- **Ruta:** `/resources/planning` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Un proyecto sin sobrecarga y otro con sobrecarga cuyas tareas son todas críticas o no tienen holgura.
- **Pasos:**
  1. En «Nivelación» elegir el proyecto sin sobrecarga.
  2. Elegir el proyecto con sobrecarga sin margen.
  3. Elegir un proyecto con tareas sin estimación de horas.
- **Esperado:**
  - Sin sobrecarga se lee «Nadie está sobrecargado».
  - Sin margen se lee «Hay sobrecarga, pero ninguna tarea puede moverse dentro de su holgura»; ambos casos con la ayuda «Solo se retrasan tareas no críticas dentro de su holgura, sin mover a sus sucesoras ni alargar el proyecto.».
  - Las tareas sin horas no cuentan y la tarjeta indica «{n} tareas sin horas no cuentan».
  - «Aplicar marcadas» está desactivado mientras no haya ninguna marcada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-071 · Nivelación: RR. HH. y jefe de equipo no la aplican
- **Ruta:** `/resources/planning` · **Rol:** hr (rrhh@example.com) y team_lead (crear con UAT-ROL-001) · **Tipo:** seguridad
- **Precondición:** Sesión como `rrhh@example.com`; después persona con rol team_lead creada con UAT-ROL-001.
- **Pasos:**
  1. Abrir «Planificación de recursos» y comprobar que las pestañas «Disponibilidad», «Habilidades», «Alertas» e «Histórico» cargan.
  2. Abrir «Nivelación» y elegir un proyecto.
- **Esperado:**
  - En «Nivelación» no se muestra ninguna propuesta: aparece un aviso de falta de permisos o de error sin datos del proyecto, y no se puede aplicar ningún movimiento (la nivelación es de administración y PM).
  - El resto de pestañas funciona con normalidad.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-015 · El empleado no entra
- **Ruta:** `/resources/planning` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Comprobar que «Planificación de recursos» no aparece en el menú.
  2. Escribir `/resources/planning`.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún dato de la pantalla pedida.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-072 · Planificación de recursos en inglés y chino
- **Ruta:** `/resources/planning` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Idioma cambiado desde el perfil.
- **Pasos:**
  1. Recorrer las cinco pestañas en inglés y en chino.
- **Esperado:**
  - Pestañas, columnas, tipos y gravedades de alertas, niveles de habilidad, leyenda de la carga y mensajes de nivelación se leen traducidos; no quedan textos en español ni claves sin traducir.
- **Resultado:** ☐ OK ☐ KO — notas:

## Capacidad (`/capacity`)

### UAT-EQU-016 · Ver el planificador de capacidad
- **Ruta:** `/capacity` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Asignaciones de capacidad existentes en las próximas semanas.
- **Pasos:**
  1. Abrir «Capacidad» (título de la pantalla y subtítulo «Planifica asignaciones semana a semana — arrastra para reasignar»).
  2. Revisar las cuatro tarjetas: «Personas planificables», «Departamentos», «Asignaciones activas» y «Semanas con carga».
  3. Revisar la rejilla (personas con departamento y «Cap. {horas}», semanas en columnas) y la leyenda «Disponible (<60%)», «Ocupado (60-85%)», «Alto (85-100%)», «Sobrecargado».
  4. Pasar el ratón sobre una asignación («{proyecto} · {horas}»).
- **Esperado:**
  - Cada celda con carga muestra el porcentaje y chips con proyecto y horas; el color de la celda sigue la leyenda con los umbrales de la empresa.
  - Una asignación sin proyecto se lee «Libre».
  - Solo aparecen personas activas con ficha completa.
  - Aparece el botón «Exportar Excel» en la cabecera.
  - Mientras carga se lee «Cargando planificador...».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-073 · Capacidad: horizonte y filtro por departamento
- **Ruta:** `/capacity` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Personas en varios departamentos.
- **Pasos:**
  1. En «Horizonte de planificación» elegir «4 semanas», «8 semanas», «13 semanas» y «26 semanas».
  2. En «Departamento» elegir uno y después «Todos los departamentos».
- **Esperado:**
  - El número de columnas coincide con el horizonte, empezando por el lunes de la semana actual.
  - El filtro deja solo a las personas del departamento; «Personas planificables» y los demás contadores se mantienen coherentes.
  - Sin personas se lee «Sin personas disponibles» con «No hay recursos que coincidan con el filtro actual».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-017 · Nueva asignación
- **Ruta:** `/capacity` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Persona con horas libres en la semana elegida y un proyecto activo.
- **Pasos:**
  1. Pulsar «Nueva asignación» en la cabecera.
  2. Elegir «Persona *», un «Proyecto» (o «Sin proyecto (disponible)»), la «Semana» y las «Horas planificadas»; escribir unas «Notas».
  3. Pulsar «Asignar».
  4. Pulsar una celda vacía de otra persona (indicación «Pulsa para añadir») y comprobar los datos precargados.
- **Esperado:**
  - Se lee «Asignación creada», el modal se cierra y aparece el chip con proyecto y horas; el porcentaje de la celda y «Asignaciones activas» se actualizan, y también cambia la Previsión de recursos.
  - La fecha elegida se ajusta al lunes de esa semana.
  - Las horas por defecto son las de la jornada de la empresa.
  - Solo se ofrecen proyectos activos en el desplegable.
  - Al pulsar una celda vacía el modal se abre con la persona y la semana de esa celda.
  - Esta pantalla no deja entrada propia en la cadena de auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-018 · Horas fuera de rango
- **Ruta:** `/capacity` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Formulario «Nueva asignación» abierto.
- **Pasos:**
  1. Pulsar «Asignar» sin elegir persona.
  2. Poner 0 horas y asignar.
  3. Poner 100 horas y asignar.
  4. Poner un valor dentro de 1 a 80 pero que, sumado a lo ya planificado, supere la capacidad semanal de la persona.
  5. Elegir una semana en la que la persona tiene una ausencia aprobada.
- **Esperado:**
  - Se leen «La persona es obligatoria», «Las horas planificadas deben ser al menos 1» y «Las horas planificadas no pueden superar 80»; no se crea nada.
  - Si supera la capacidad semanal el servidor rechaza con «Sobreasignación: el usuario ya tiene {n} h planificadas esta semana y añadir {n} h supera la capacidad de {n} h.» y el modal sigue abierto.
  - Con ausencia aprobada se rechaza con «Conflicto de ausencia: el usuario tiene una ausencia aprobada del {desde} al {hasta}.».
  - En ningún caso se crea la asignación ni cambia la carga.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-019 · Arrastrar una asignación
- **Ruta:** `/capacity` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Asignación existente y otra persona o semana con horas libres.
- **Pasos:**
  1. Arrastrar el chip de una asignación a la celda de otra semana de la misma persona.
  2. Arrastrar otra a la celda de otra persona.
  3. Arrastrar una asignación a una persona o semana donde superaría la capacidad.
  4. Arrastrar una asignación a una semana con ausencia aprobada de esa persona.
- **Esperado:**
  - Al soltar sobre una celda válida se lee «Asignación movida» y la carga de origen y destino se actualiza.
  - Mientras se arrastra, la celda de destino se resalta.
  - Si deja a la persona por encima de su capacidad semanal o en una semana con ausencia aprobada, el servidor lo rechaza («Error al mover» o el mensaje de sobreasignación o ausencia) y la asignación queda donde estaba.
  - Esta pantalla no deja entrada propia en la cadena de auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-074 · Eliminar una asignación
- **Ruta:** `/capacity` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Asignación existente en la rejilla.
- **Pasos:**
  1. Pulsar la aspa del chip («Eliminar la planificación de {horas} en {proyecto}»).
  2. Cancelar la confirmación; repetir y aceptar «¿Eliminar la planificación de {horas} en "{proyecto}"? Esta acción no se puede deshacer.».
- **Esperado:**
  - Al cancelar no cambia nada; al aceptar se lee «Asignación eliminada», el chip desaparece y la carga de la celda baja.
  - Pulsar la aspa no abre el modal de «Nueva asignación» ni arrastra el chip.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-075 · Capacidad con teclado
- **Ruta:** `/capacity` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Rejilla con celdas vacías.
- **Pasos:**
  1. Con el tabulador, situar el foco en una celda vacía y pulsar Intro o la barra espaciadora.
  2. Cerrar el modal con «Cancelar».
- **Esperado:**
  - La celda vacía se anuncia como «Semana del {semana}: sin asignaciones. Pulsa para añadir» y abre «Nueva asignación» con su persona y semana.
  - Las celdas con carga se anuncian como «Semana del {semana}: {pct}% de carga».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-076 · RR. HH. entra en Capacidad; el jefe de equipo no
- **Ruta:** `/capacity` · **Rol:** hr (rrhh@example.com) y team_lead (crear con UAT-ROL-001) · **Tipo:** seguridad
- **Precondición:** Sesión como `rrhh@example.com`; después persona con rol team_lead creada con UAT-ROL-001.
- **Pasos:**
  1. Como RR. HH., abrir «Capacidad» y crear una asignación.
  2. Como team_lead, comprobar el menú y escribir `/capacity`.
- **Esperado:**
  - RR. HH. ve la pantalla y puede asignar y mover.
  - El jefe de equipo no tiene la entrada en el menú y la ruta muestra la pantalla de acceso prohibido (403) sin datos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-020 · El empleado no entra
- **Ruta:** `/capacity` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Escribir `/capacity`.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún dato de la pantalla pedida.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-077 · Capacidad en inglés y chino
- **Ruta:** `/capacity` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Idioma cambiado desde el perfil.
- **Pasos:**
  1. Abrir «Capacidad» en inglés y en chino; abrir el modal de nueva asignación y provocar una validación.
- **Esperado:**
  - Tarjetas, leyenda, fechas de las columnas, validaciones, avisos y confirmaciones se leen traducidos; no quedan textos en español ni claves sin traducir.
- **Resultado:** ☐ OK ☐ KO — notas:

## Previsión de recursos (`/resource-forecast`)

### UAT-EQU-021 · Ver la previsión
- **Ruta:** `/resource-forecast` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Personas con capacidad semanal y reservas o asignaciones en las próximas semanas.
- **Pasos:**
  1. Abrir «Previsión de recursos» (subtítulo con el número de semanas).
  2. Revisar las cinco tarjetas: «Carga media equipo», «Horas disponibles», «Horas comprometidas», «Semanas de riesgo» y «Personas saturadas».
  3. En la vista «Mapa de calor», revisar la rejilla persona por semana y la leyenda («Sobrecargado», «Alto», «Medio», «Bajo», «Libre»).
  4. Pasar el ratón por una celda.
  5. Cambiar el periodo con el selector (hacia delante, por semanas) y comprobar que las columnas cambian.
- **Esperado:**
  - Cada fila muestra «Media {pct} %» y, si procede, «{n} sem.» con el icono de semanas saturadas; las celdas muestran el porcentaje o «—».
  - El detalle de la celda indica persona, semana, estado, comprometido y disponible.
  - Se muestran como máximo 16 semanas aunque el horizonte sea mayor; no existe la opción de próximo año.
  - Mientras carga se lee «Calculando proyección...».
  - Los colores respetan los umbrales de carga de la empresa.
  - Aparece el botón «Exportar Excel» en la cabecera.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-078 · Previsión: detalle de una persona
- **Ruta:** `/resource-forecast` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Mapa de calor cargado.
- **Pasos:**
  1. Pulsar el nombre de una persona (nota «Haz clic en un nombre para ver el detalle por proyecto»).
  2. Revisar la tabla «Semana», «Carga», «Comprometido», «Disponible» y «Proyectos».
  3. Pulsar de nuevo el nombre.
- **Esperado:**
  - Se abre el panel «{nombre}: detalle de {n} semanas» con una fila por semana y los proyectos en formato «{proyecto} ({horas}h)» (o «—»).
  - Mientras carga se lee «Cargando detalle…».
  - Al pulsar otra vez el nombre el panel se oculta; la fila activa se resalta mientras está abierto.
  - El detalle solo aparece en la vista «Mapa de calor».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-079 · Previsión: vista Resumen
- **Ruta:** `/resource-forecast` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Datos de carga en varias semanas, alguna en riesgo.
- **Pasos:**
  1. Pulsar la pestaña «Resumen».
  2. Revisar «Tendencia de carga del equipo — {n} semanas».
- **Esperado:**
  - Cada semana muestra una barra con su porcentaje y el color de su nivel; las semanas en riesgo llevan el icono «Semana en riesgo».
  - Las cifras de las tarjetas superiores coinciden con las de la vista «Mapa de calor».
  - Mientras carga se lee «Cargando resumen…».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-080 · Previsión: filtro por departamento y vacíos
- **Ruta:** `/resource-forecast` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Personas en varios departamentos.
- **Pasos:**
  1. Escribir un departamento existente en «Departamento…» y ver el resultado.
  2. Escribir un departamento que no exista en la vista «Mapa de calor» y después en «Resumen».
  3. Cortar la conexión y abrir «Resumen».
- **Esperado:**
  - El filtro deja solo a las personas de ese departamento y las tarjetas se recalculan.
  - Sin coincidencias, el mapa muestra «Sin datos de previsión» con «Selecciona un horizonte y aplica filtros para ver la previsión»; el resumen, «Sin datos de previsión» con «Sin datos de carga disponibles. Configura usuarios con capacidad semanal y asigna reservas de recursos.».
  - Si falla el resumen se lee «No se pudo cargar el resumen de capacidad.» sin trazas técnicas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-081 · Jefe de equipo entra en la previsión; RR. HH. no
- **Ruta:** `/resource-forecast` · **Rol:** team_lead (crear con UAT-ROL-001) y hr (rrhh@example.com) · **Tipo:** seguridad
- **Precondición:** Persona con rol team_lead creada con UAT-ROL-001; sesión como `rrhh@example.com`.
- **Pasos:**
  1. Como team_lead, abrir «Previsión de recursos».
  2. Como RR. HH., comprobar el menú y escribir `/resource-forecast`.
- **Esperado:**
  - El jefe de equipo ve la previsión con sus tarjetas y el mapa.
  - RR. HH. no tiene la entrada y la ruta muestra la pantalla de acceso prohibido (403) sin datos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-023 · El empleado no entra
- **Ruta:** `/resource-forecast` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Comprobar que «Previsión de recursos» no aparece en el menú.
  2. Escribir `/resource-forecast`.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún dato de la pantalla pedida.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-082 · Previsión de recursos en inglés y chino
- **Ruta:** `/resource-forecast` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Idioma cambiado desde el perfil.
- **Pasos:**
  1. Abrir la previsión en inglés y en chino en las dos vistas y con el detalle de una persona abierto.
- **Esperado:**
  - Tarjetas, leyenda, estados, columnas del detalle y mensajes se leen traducidos; no quedan textos en español ni claves sin traducir.
- **Resultado:** ☐ OK ☐ KO — notas:

## Planificador visual (`/resource-scheduler`)

### UAT-EQU-022 · Planificador visual: crear una reserva arrastrando
- **Ruta:** `/resource-scheduler` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Persona con capacidad libre y un proyecto activo.
- **Pasos:**
  1. Abrir «Planificador visual» (subtítulo «Vista de planificación de recursos por semana y proyecto»; pestaña «Planificador»).
  2. Revisar la leyenda («Disponible», «<50%», «50-80%», «80-100%», «Sobrecargado») y la ayuda «Esc cancela · Supr elimina la selección».
  3. Pulsar en una celda vacía de una persona y arrastrar hacia la derecha varias semanas; soltar.
  4. En el panel «Nueva reserva» comprobar los valores por defecto, elegir «Proyecto», poner «Horas por día» 4 y elegir tipo «Confirmada».
  5. Pulsar «Crear».
- **Esperado:**
  - Las celdas arrastradas se resaltan y el panel se abre junto al puntero con tipo «Tentativa» y las horas de la jornada de la empresa.
  - Se lee «Reserva creada» y aparece la barra de la reserva sobre esas semanas, con el color de su proyecto y el texto «{proyecto} · {n}h».
  - El color de fondo de cada celda sigue la carga de la semana según la leyenda.
  - Pasar el ratón por la barra indica «{proyecto} · {horas} h/día · {tipo}» con el tipo traducido.
  - Esta pantalla no deja entrada propia en la cadena de auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-083 · Planificador visual: columna de personas y cabecera de semanas
- **Ruta:** `/resource-scheduler` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Personas con reservas y carga variada.
- **Pasos:**
  1. Revisar la columna de personas: nombre y «{horas} h/sem · {pct}% de media».
  2. Revisar la cabecera de semanas (mes abreviado, día/mes) y la columna de la semana actual.
  3. Pasar el ratón por varias celdas.
- **Esperado:**
  - La semana actual está resaltada y las columnas empiezan en su lunes.
  - Cada celda indica «{semana} · {pct}% de carga · {horas}h disponibles».
  - Los colores de las celdas van de gris (disponible) a rojo (sobrecargado) siguiendo la leyenda.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-084 · Planificador visual: editar una reserva
- **Ruta:** `/resource-scheduler` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Reserva existente.
- **Pasos:**
  1. Pulsar la barra de una reserva.
  2. En «Editar reserva» cambiar «Proyecto», «Horas por día» y el tipo («Tentativa» o «Confirmada») y pulsar «Guardar».
  3. Abrir otra reserva y cerrarla con «Cerrar» o con Esc; después pulsar fuera del panel.
- **Esperado:**
  - Se lee «Reserva actualizada» y la barra refleja el nuevo proyecto, color y horas.
  - Cerrar sin guardar (aspa, Esc o clic fuera) no cambia nada; si hay cambios sin guardar se pregunta antes de descartar.
  - La reserva seleccionada se marca con un borde destacado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-085 · Planificador visual: mover una reserva arrastrándola
- **Ruta:** `/resource-scheduler` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Reserva existente y semanas libres a la derecha o a la izquierda.
- **Pasos:**
  1. Pulsar sobre una barra y arrastrarla una o varias semanas a la derecha.
  2. Mientras se arrastra, leer la etiqueta flotante.
  3. Soltar.
  4. Mover una reserva menos de media semana y soltar.
- **Esperado:**
  - La etiqueta muestra las nuevas fechas de inicio y fin y la reserva se desplaza por semanas completas.
  - Al soltar se lee «Reserva actualizada» y las cargas de las semanas de origen y destino cambian.
  - Un arrastre demasiado corto no cambia nada.
  - Si la nueva posición hace que una reserva confirmada supere la capacidad, se lee «No se pudo actualizar la reserva» (o el mensaje del servidor) y la reserva queda donde estaba.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-086 · Planificador visual: eliminar una reserva
- **Ruta:** `/resource-scheduler` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Reserva existente.
- **Pasos:**
  1. Abrir la reserva y pulsar «Eliminar reserva»; cancelar la confirmación y repetir aceptando «¿Eliminar esta reserva? Esta acción no se puede deshacer.».
  2. Seleccionar otra reserva con un clic, cerrar el panel y pulsar Supr; confirmar.
  3. Con el foco en un campo de texto del panel, pulsar Supr o Retroceso.
- **Esperado:**
  - Al cancelar no cambia nada; al aceptar se lee «Reserva eliminada» y la barra desaparece.
  - Con el foco en un campo de texto, Supr y Retroceso borran texto y no la reserva.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-087 · Planificador visual: errores al guardar
- **Ruta:** `/resource-scheduler` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Una persona que ya tiene una reserva en un proyecto.
- **Pasos:**
  1. Crear una segunda reserva de esa persona y proyecto en fechas solapadas.
  2. Crear una reserva «Confirmada» cuyas horas superen la capacidad semanal; repetirla como «Tentativa».
  3. Poner «Horas por día» a 0 y a 30.
  4. Cortar la conexión y crear una reserva.
- **Esperado:**
  - El duplicado muestra el aviso «No se pudo crear la reserva» o el mensaje del servidor («Este usuario ya tiene una reserva para este proyecto en las fechas indicadas.») y no se crea.
  - La confirmada que desborda se rechaza con el mensaje de capacidad de la semana; la tentativa se crea.
  - Las horas fuera de 1 a 24 no se admiten (el campo las limita o el servidor las rechaza con un mensaje legible).
  - Sin conexión se lee un aviso de error sin trazas técnicas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-088 · Planificador visual: modo Asignación (arrastrar una persona a un proyecto)
- **Ruta:** `/resource-scheduler` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Personas activas y proyectos con reservas.
- **Pasos:**
  1. Pulsar la pestaña «Asignación» (subtítulo «Asignación inteligente de recursos con IA»).
  2. Revisar el panel «Personas» (nombre y porcentaje de carga) y las filas de proyectos (nombre y código).
  3. Arrastrar una persona (se ve una etiqueta flotante con su nombre) sobre la fila de un proyecto y soltar.
  4. En «Nueva reserva» comprobar proyecto, tipo «Tentativa» y horas, y pulsar «Crear».
  5. Pulsar la barra creada.
- **Esperado:**
  - Pasar el ratón por una persona indica «{nombre} · {pct}% de carga · Arrastra al planificador para asignar».
  - Las personas por encima del 100 % de media se muestran en rojo.
  - Al soltar sobre un proyecto se abre el panel con ese proyecto, desde el lunes de esta semana durante cuatro semanas; al crear se lee «Reserva creada» y aparece la barra en la fila del proyecto.
  - Soltar fuera de una fila de proyecto no abre nada.
  - Se muestran como máximo los primeros 40 proyectos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-089 · Planificador visual: departamento, horizonte y vacíos
- **Ruta:** `/resource-scheduler` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Personas en varios departamentos.
- **Pasos:**
  1. En el desplegable «Departamento» (opción «Todos los departamentos») elegir uno.
  2. En «Horizonte» elegir «8 semanas», «12 semanas», «16 semanas» y «24 semanas».
  3. Probar en un entorno aislado sin personas activas.
  4. Cortar la conexión y recargar.
- **Esperado:**
  - El desplegable de departamento solo aparece si hay departamentos; filtra las personas.
  - El número de columnas coincide con el horizonte y las barras se recortan a la ventana visible.
  - Sin personas se lee «Sin personas activas» con «Da de alta usuarios con capacidad semanal para poder reservarlos.».
  - Si falla la carga se lee un aviso de error legible, sin trazas técnicas.
  - Aparece el botón «Exportar Excel» en la cabecera.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-090 · Planificador visual: jefe de equipo sí, RR. HH. y empleado no
- **Ruta:** `/resource-scheduler` · **Rol:** team_lead (crear con UAT-ROL-001), hr (rrhh@example.com) y employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Persona con rol team_lead creada con UAT-ROL-001.
- **Pasos:**
  1. Como team_lead, abrir «Planificador visual» y crear una reserva.
  2. Como RR. HH. y como `luis.vega`, comprobar el menú y escribir `/resource-scheduler`.
- **Esperado:**
  - El jefe de equipo ve y gestiona reservas.
  - RR. HH. y el empleado no tienen la entrada y la ruta muestra la pantalla de acceso prohibido (403) sin cargar datos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-091 · Planificador visual en inglés y chino
- **Ruta:** `/resource-scheduler` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Idioma cambiado desde el perfil.
- **Pasos:**
  1. Abrir el planificador en inglés y en chino en ambos modos y con el panel de reserva abierto.
- **Esperado:**
  - Pestañas, leyenda, meses de la cabecera, panel de reserva, tipos, avisos y confirmaciones se leen traducidos; no quedan textos en español ni claves sin traducir.
- **Resultado:** ☐ OK ☐ KO — notas:

## Habilidades (`/skills`)

Quién ve qué: cualquier persona interna (admin, pm, team_lead, hr, employee) abre la pantalla; el subcontratado no. Las pestañas «Matriz», «Buscar personas» y «Catálogo» son solo de admin y hr (capacidad de competencias); el resto de roles ve únicamente «Perfiles» y, al ser la única pestaña, no se pinta la barra de pestañas. Cada persona edita sus propias habilidades; las de otra persona solo admin y hr.

### UAT-EQU-024 · Matriz de habilidades
- **Ruta:** `/skills` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Sesión como `rrhh@example.com`; la demo tiene habilidades asignadas a varias personas.
- **Pasos:**
  1. Abrir «Habilidades» desde el menú (la pestaña inicial es «Matriz»).
  2. Leer la leyenda de niveles sobre la tabla.
  3. Pasar el ratón por una celda con número y con icono de certificado.
- **Esperado:**
  - El título es «Habilidades» con el subtítulo «Conocimientos del equipo y búsqueda de personas por habilidad» y tres tarjetas: «Habilidades en catálogo», «Personas evaluadas» y «Categorías» (6).
  - La matriz tiene una fila por persona (con su departamento bajo el nombre) y una columna por habilidad, agrupadas por categoría con su icono.
  - La leyenda muestra los cuatro niveles «Básico» (1), «Intermedio» (2), «Avanzado» (3) y «Experto» (4); cada celda muestra el número de nivel con su color y un icono de certificado si la persona está certificada; las celdas sin habilidad quedan vacías.
  - Al pasar el ratón sobre una celda se lee el nivel y «Certificado» cuando aplica; no se ve ningún identificador técnico.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-092 · Matriz sin datos
- **Ruta:** `/skills` · **Rol:** hr (rrhh) · **Tipo:** negativo
- **Precondición:** Empresa sin habilidades en el catálogo o sin ninguna asignada a las personas.
- **Pasos:**
  1. Abrir «Habilidades» → «Matriz».
- **Esperado:**
  - Se lee «Sin datos de habilidades» con «Añade habilidades al perfil de las personas para ver la matriz»; no se pinta una tabla vacía ni hay errores.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-093 · Exportar la matriz a Excel
- **Ruta:** `/skills` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Matriz con datos.
- **Pasos:**
  1. En la pestaña «Matriz» pulsar «Exportar Excel».
  2. Abrir el fichero descargado.
- **Esperado:**
  - Se descarga un fichero con una fila por persona y una columna por habilidad, con los números de nivel.
  - El fichero no contiene identificadores internos.
  - En una pestaña sin lista exportable (por ejemplo «Buscar personas» antes de buscar) el botón avisa «No hay una lista exportable en la vista actual.».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-094 · El empleado solo ve «Perfiles»
- **Ruta:** `/skills` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Abrir «Habilidades».
  2. Buscar las pestañas «Matriz», «Buscar personas» y «Catálogo».
- **Esperado:**
  - Se abre directamente la vista de personas, sin barra de pestañas; no existen «Matriz», «Buscar personas» ni «Catálogo».
  - La API de la matriz, de la búsqueda y del catálogo (crear y borrar) responde 403 para esta sesión.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-095 · Perfiles: lista de personas y vista previa
- **Ruta:** `/skills` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Personas activas con y sin habilidades.
- **Pasos:**
  1. Abrir «Habilidades» (o la pestaña «Perfiles» si se entra como hr).
  2. Leer la nota «Haz clic en cualquier persona para ver y editar sus habilidades».
  3. Revisar la tarjeta de una persona con más de seis habilidades y la de una sin ninguna.
- **Esperado:**
  - Cada persona activa aparece en una tarjeta con nombre, puesto (o rol) y departamento (o «—») y el enlace «Gestionar habilidades»; las personas dadas de baja no aparecen.
  - La vista previa enseña hasta seis habilidades y «+N más» si hay más; sin ninguna se lee «Sin habilidades registradas · haz clic para añadir».
  - Sin personas activas se lee «Sin personas activas».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-025 · Buscar personas por habilidad
- **Ruta:** `/skills` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Sesión como `rrhh@example.com`; varias personas con las mismas habilidades en distintos niveles.
- **Pasos:**
  1. Abrir «Buscar personas». El botón dice «Buscar (0 habilidades)» y está desactivado.
  2. Pulsar dos o tres habilidades en «Habilidades requeridas» (se marcan al pulsarlas).
  3. Dejar «Nivel mínimo» en «Básico» y pulsar «Buscar (N habilidades)».
  4. Subir «Nivel mínimo» a «Experto» y buscar otra vez.
- **Esperado:**
  - Mientras busca se lee «Buscando...»; después, «N personas encontradas» con una tarjeta por persona: nombre, departamento · rol, «N habilidades» y las habilidades que cumplen con su nivel y años (por ejemplo «3,5 años»).
  - Solo aparecen personas que tienen todas las habilidades marcadas en el nivel mínimo o superior, y solo personas activas.
  - Con un nivel que nadie alcanza se lee «Nadie cumple estos criterios» con «Ajusta las habilidades o el nivel mínimo requerido».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-026 · Catálogo: crear habilidad
- **Ruta:** `/skills` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Sesión como `rrhh@example.com`.
- **Pasos:**
  1. Abrir «Catálogo». El botón «Añadir» está desactivado con el nombre vacío.
  2. Escribir un nombre en «Nombre de la habilidad», elegir categoría (por ejemplo «Herramienta») y pulsar «Añadir».
- **Esperado:**
  - La habilidad aparece en el catálogo dentro del grupo de su categoría, con «0 usuarios», y el formulario se vacía.
  - La tarjeta «Habilidades en catálogo» sube en uno.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-096 · Catálogo: nombre duplicado
- **Ruta:** `/skills` · **Rol:** hr (rrhh) · **Tipo:** negativo
- **Precondición:** Una habilidad ya existente en el catálogo.
- **Pasos:**
  1. Abrir «Catálogo», escribir el mismo nombre que una existente y pulsar «Añadir».
- **Esperado:**
  - Aparece un aviso de error «Ya existe una habilidad con ese nombre» y el catálogo no cambia.
  - No queda entrada de auditoría de ese intento.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-097 · Catálogo: ver, agrupar y retirar una habilidad
- **Ruta:** `/skills` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Catálogo con habilidades de varias categorías, una de ellas asignada a alguna persona.
- **Pasos:**
  1. Abrir «Catálogo» y revisar los grupos («Técnico», «Idioma», «Metodología», «Herramienta», «Habilidad blanda», «Certificación»).
  2. Pulsar la X de una habilidad («Quitar {nombre}») y confirmar «¿Eliminar esta habilidad del catálogo?».
- **Esperado:**
  - Solo se pintan las categorías que tienen habilidades; cada habilidad muestra «N usuarios».
  - Al confirmar desaparece del catálogo y de la matriz; al cancelar no pasa nada.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
  - Con el catálogo vacío se lee «Catálogo vacío» con «Añade la primera habilidad con el formulario de arriba».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-027 · El empleado no edita el catálogo
- **Ruta:** `/skills` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Abrir «Habilidades» y buscar la pestaña «Catálogo» o cualquier botón para crear o borrar habilidades del catálogo.
- **Esperado:**
  - No está disponible en la pantalla.
  - Si se intenta por la API (crear, cambiar o borrar una habilidad del catálogo) responde 403 y el catálogo no cambia.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-098 · Añadir una habilidad a mi propio perfil
- **Ruta:** `/skills` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Catálogo con habilidades; Luis no tiene aún la que va a añadir.
- **Pasos:**
  1. Abrir «Habilidades» y pulsar la tarjeta de Luis Vega (modal «Habilidades — Luis Vega», pestaña «Habilidades»).
  2. En «Añadir habilidad» elegir una habilidad (agrupadas por categoría), nivel, «Años de experiencia» (por ejemplo 3,5), marcar «Tiene certificación» y escribir «Nombre de la certificación».
  3. Pulsar «Añadir «{nombre}» al perfil».
- **Esperado:**
  - Antes de elegir habilidad el botón dice «Selecciona una habilidad para añadir» y está desactivado.
  - La habilidad aparece bajo su categoría con su nivel, «3,5 años» y la marca «Certificado»; el formulario se vacía y la vista previa de la tarjeta se actualiza.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-099 · Cambiar el nivel de una habilidad y ver el historial
- **Ruta:** `/skills` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Una persona con una habilidad en nivel «Básico».
- **Pasos:**
  1. En «Perfiles» abrir a esa persona y añadir de nuevo la misma habilidad con nivel «Avanzado».
  2. Abrir la pestaña «Historial» del mismo modal.
- **Esperado:**
  - No se duplica la habilidad: queda una sola con nivel «Avanzado».
  - El historial muestra «Básico → Avanzado» con la fecha y «por» el nombre de quien lo cambió; sin cambios previos se lee «Sin historial de evaluaciones registrado».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-100 · Quitar una habilidad de una persona
- **Ruta:** `/skills` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Luis tiene al menos una habilidad en su perfil.
- **Pasos:**
  1. Abrir la tarjeta de Luis y pulsar la X de una habilidad («Quitar {nombre}»).
  2. Cancelar el aviso «¿Eliminar esta habilidad del usuario?»; repetir y confirmar.
- **Esperado:**
  - Al cancelar no cambia nada; al confirmar la habilidad desaparece del perfil, de la vista previa y de la matriz.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-101 · El empleado no cambia las habilidades de otra persona
- **Ruta:** `/skills` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`; Marta Gil tiene habilidades.
- **Pasos:**
  1. En «Perfiles» abrir la tarjeta de Marta Gil.
  2. Intentar añadirle una habilidad y quitarle otra.
- **Esperado:**
  - Ambos intentos se rechazan con un aviso de error por falta de permisos y el perfil de Marta no cambia.
  - Las habilidades de Marta sí se pueden consultar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-102 · Habilidades: sin acceso para el subcontratado
- **Ruta:** `/skills` · **Rol:** subcontractor (se crea con UAT-ROL-001) · **Tipo:** seguridad
- **Precondición:** Usuario subcontratado creado con UAT-ROL-001.
- **Pasos:**
  1. Iniciar sesión y escribir `/skills`.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún dato.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-103 · Habilidades en inglés y chino
- **Ruta:** `/skills` · **Rol:** hr (rrhh) · **Tipo:** i18n
- **Precondición:** Idioma cambiado desde el perfil.
- **Pasos:**
  1. Abrir «Habilidades» en inglés y en chino y recorrer «Matriz», «Perfiles», «Buscar personas», «Catálogo» y el modal de una persona.
- **Esperado:**
  - Títulos, pestañas, niveles, categorías, avisos y mensajes vacíos salen traducidos; no queda español ni claves sin traducir.
- **Resultado:** ☐ OK ☐ KO — notas:

## Organigrama (`/org-chart`)

Quién ve qué: admin, pm y hr abren la pantalla (capacidad de recursos); team_lead, employee y subcontractor reciben 403. Solo admin ve los botones «Editar» y puede cambiar posiciones; pm y hr consultan. La cadena de aprobación de otra persona la consultan admin, pm y hr; las demás cadenas se piden por «Mi propia cadena».

### UAT-EQU-028 · Árbol jerárquico
- **Ruta:** `/org-chart` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sesión como `ana.torres@example.com`; la demo tiene jerarquía de responsables.
- **Pasos:**
  1. Abrir «Organigrama» (pestaña «Árbol jerárquico»).
  2. Contraer y expandir un nodo con la flecha («Contraer» / «Expandir»).
  3. Leer los bloques laterales «Departamentos» y «Roles».
- **Esperado:**
  - El título es «Organigrama» con el subtítulo «Estructura de la organización y líneas de dependencia».
  - Cada nodo muestra inicial con el color del rol, nombre, «puesto · departamento», insignia de rol y «N reportes» («1 reporte» en singular); los dos primeros niveles vienen desplegados.
  - «Departamentos» lista cada departamento con su número de personas, de mayor a menor; «Roles» explica los colores (Admin, PM, Jefe de equipo, Empleado, RR. HH., Cliente).
  - Ana no ve ningún botón «Editar».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-104 · Buscar una persona en el árbol
- **Ruta:** `/org-chart` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Árbol con varias personas.
- **Pasos:**
  1. En «Buscar persona» escribir parte de un nombre, de un puesto o de un departamento.
  2. Escribir algo que no exista.
- **Esperado:**
  - Salen hasta 8 coincidencias con nombre y puesto (o rol); sin coincidencias no se muestra ninguna.
  - Cada coincidencia muestra nombre, puesto (o rol) y departamento. Para pm y hr es solo lectura; como `admin`, al pulsarla se abre «Editar posición — {nombre}».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-029 · Posiciones: tabla, filtros y exportación
- **Ruta:** `/org-chart` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Sesión como `rrhh@example.com`.
- **Pasos:**
  1. Abrir «Posiciones».
  2. Escribir en «Buscar persona...» un nombre, un puesto o un correo.
  3. Elegir un departamento en «Todos los departamentos»; limpiar ambos filtros.
  4. Ordenar por cada columna con clic en su cabecera.
  5. Pulsar «Exportar Excel».
- **Esperado:**
  - La tabla tiene las columnas «Persona» (con correo), «Cargo», «Departamento», «Rol» y «Reporta a / Aprobador»; por defecto va ordenada por departamento y nombre.
  - El contador dice «N personas» (o «1 persona») y se ajusta a los filtros; sin resultados se lee «Sin resultados para los filtros seleccionados».
  - Quien no tiene responsable muestra «Sin aprobador asignado»; quien lo tiene, su nombre y puesto.
  - El botón «Exportar Excel» solo está en esta pestaña; el fichero descargado respeta los filtros y no lleva identificadores internos.
  - Rrhh no ve botones «Editar».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-105 · Cadenas de aprobación: consultar la de una persona
- **Ruta:** `/org-chart` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Una persona con dos o más niveles de responsables encadenados.
- **Pasos:**
  1. Abrir «Cadenas de aprobación».
  2. Pulsar «Mi propia cadena» y luego buscar a otra persona en «Buscar persona...» y pulsarla.
- **Esperado:**
  - Se ve la ficha con «Empleado», el bloque «Qué necesita aprobación» con «Gastos», «Ausencias» y «Partes de horas», y la «Cadena de aprobación» como lista de eslabones.
  - El primer eslabón dice «aprobación directa» con la insignia «Aprobador directo»; los siguientes dicen «escalado nivel 2», «escalado nivel 3»…; cada uno muestra nombre, puesto · departamento y los tres tipos que aprueba.
  - Al final se lee que el aprobador directo escala la solicitud al siguiente nivel si no responde en el plazo configurado.
  - Sin buscador activo se listan las primeras 15 personas; con búsqueda, hasta 12.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-106 · Cadena de aprobación de quien no tiene responsable
- **Ruta:** `/org-chart` · **Rol:** hr (rrhh) · **Tipo:** negativo
- **Precondición:** Una persona sin responsable asignado (por ejemplo la dirección).
- **Pasos:**
  1. En «Cadenas de aprobación» elegir a esa persona.
- **Esperado:**
  - Aparece el aviso «Sin aprobador configurado» explicando que sus gastos, ausencias e imputaciones quedarán pendientes y remitiendo a «Posiciones»; no se pinta ningún eslabón.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-030 · Editar una posición
- **Ruta:** `/org-chart` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Sesión como `admin`.
- **Pasos:**
  1. En «Árbol jerárquico» pulsar «Editar» junto a una persona (modal «Editar posición — {nombre}»).
  2. Cambiar «Cargo / Puesto», «Departamento» y «Reporta a / Aprobador directo» (el desplegable no incluye a la propia persona) y leer la nota «Cómo funciona la aprobación».
  3. Pulsar «Guardar posición».
- **Esperado:**
  - Aparece «Posición actualizada», el modal se cierra y el nodo cambia de sitio con su nuevo puesto y departamento; las cadenas de aprobación de esa persona y de sus reportes se actualizan.
  - Puesto, departamento y responsable se guardan juntos: si algo falla («Error al actualizar») no se guarda nada.
  - Con «Sin responsable (nivel raíz — aprobación manual)» la persona pasa a ser raíz del árbol.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-107 · Editar desde «Posiciones»
- **Ruta:** `/org-chart` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Sesión como `admin`.
- **Pasos:**
  1. Abrir «Posiciones» y pulsar «Editar» en una fila.
  2. Cambiar solo el puesto y guardar.
- **Esperado:**
  - La fila se actualiza con el nuevo cargo sin tocar el responsable.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-108 · No se puede crear un ciclo en la jerarquía
- **Ruta:** `/org-chart` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** negativo
- **Precondición:** Persona A que es responsable de B (B reporta a A).
- **Pasos:**
  1. Editar la posición de A y elegir a B como «Reporta a / Aprobador directo».
  2. Pulsar «Guardar posición».
- **Esperado:**
  - Se rechaza con el aviso «Ciclo detectado en la jerarquía»; el modal sigue abierto y el árbol no cambia.
  - No queda entrada de auditoría de ese intento.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-109 · pm y hr no pueden cambiar posiciones
- **Ruta:** `/org-chart` · **Rol:** hr (rrhh) · **Tipo:** seguridad
- **Precondición:** Sesión como `rrhh@example.com`.
- **Pasos:**
  1. Comprobar que no hay botones «Editar» en «Árbol jerárquico» ni en «Posiciones».
  2. En «Árbol jerárquico» buscar una persona en «Buscar persona».
- **Esperado:**
  - No hay forma de abrir «Editar posición»: las coincidencias no se pueden pulsar (la API responde 403 al cambio).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-031 · El empleado no entra
- **Ruta:** `/org-chart` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Escribir `/org-chart`.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún dato de la pantalla pedida.
  - La API del organigrama responde que no está disponible para su rol.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-110 · El jefe de equipo no entra
- **Ruta:** `/org-chart` · **Rol:** team_lead (se crea con UAT-ROL-001) · **Tipo:** seguridad
- **Precondición:** Usuario jefe de equipo creado con UAT-ROL-001.
- **Pasos:**
  1. Escribir `/org-chart`.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún dato.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-111 · Organigrama en inglés y chino
- **Ruta:** `/org-chart` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Idioma cambiado desde el perfil.
- **Pasos:**
  1. Abrir «Organigrama» en inglés y en chino y recorrer las tres pestañas.
- **Esperado:**
  - Títulos, roles, textos de aprobación y avisos salen traducidos; no queda español ni claves sin traducir.
- **Resultado:** ☐ OK ☐ KO — notas:

## OKRs (`/okrs`)

Quién ve qué: admin, pm y hr abren la pantalla; team_lead, employee y subcontractor reciben 403. Crear, editar y borrar objetivos y resultados clave (KR) lo hacen admin, pm y hr; registrar un avance («Actualizar») solo lo hacen el responsable del KR, el responsable del objetivo, admin y pm (hr solo si es el responsable).

### UAT-EQU-032 · Ver objetivos y resultados clave
- **Ruta:** `/okrs` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sesión como `ana.torres@example.com`; objetivos de la demo en el año actual.
- **Pasos:**
  1. Abrir «OKRs».
  2. Revisar las tarjetas «Objetivos activos», «Progreso medio» y «En camino (≥60%)».
  3. Contraer y expandir un objetivo con la flecha.
- **Esperado:**
  - El título es «OKRs» con el subtítulo «Objetivos y resultados clave para alinear equipos y estrategia»; por defecto se muestra el año actual y todos los periodos.
  - Cada objetivo muestra su anillo de avance, título, estado (Borrador, Activo, Completado o Cancelado), periodo y año, responsable y «N KRs»; al expandirlo, cada KR con su anillo, «valor actual / meta unidad» y su responsable.
  - «Objetivos activos» cuenta los objetivos listados, «Progreso medio» es la media de su avance y «En camino» cuenta los que alcanzan el umbral de la empresa; el color del avance sigue esos umbrales.
  - No se ve ningún identificador técnico.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-112 · Filtrar por periodo y año
- **Ruta:** `/okrs` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Objetivos en distintos periodos y años.
- **Pasos:**
  1. Elegir «Q1», «Q2», «H1», «H2» y «Anual» en «Período» y volver a «Todos los periodos».
  2. Cambiar «Año» entre los cuatro disponibles (dos anteriores, el actual y el siguiente).
- **Esperado:**
  - La lista y las tarjetas se recalculan para cada combinación; el periodo anual se lee «Anual».
  - Sin objetivos en la combinación elegida se lee «Sin objetivos» con «Crea tu primer OKR para alinear al equipo. Un OKR define un objetivo cualitativo y 3-5 resultados clave medibles.» y el botón «Nuevo objetivo».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-033 · Crear objetivo y resultado clave
- **Ruta:** `/okrs` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sesión como `ana.torres@example.com`.
- **Pasos:**
  1. Pulsar «Nuevo objetivo», escribir «Título *», elegir «Período» y «Año» y pulsar «Crear objetivo».
  2. En el objetivo nuevo pulsar «Añadir KR» (o «KR»), escribir «Descripción del resultado *», dejar «Tipo» en «Porcentaje», «Meta» 100 y pulsar «Añadir KR».
- **Esperado:**
  - El objetivo aparece con su estado, «0 KRs» y el aviso «Sin resultados clave» («Añade resultados clave medibles para seguir el avance de este objetivo.»); sin título el botón «Crear objetivo» está desactivado.
  - El KR aparece con avance 0 % y «0 / 100 %»; el objetivo pasa a «1 KRs».
  - Cada creación deja una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-113 · Tipos de resultado clave y avance
- **Ruta:** `/okrs` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Objetivo con permiso de edición.
- **Pasos:**
  1. Crear KR de cada «Tipo»: «Porcentaje», «Número», «Sí/No» e «Importe», con «Unidad» y «Fecha límite» en alguno y un «Responsable del KR» distinto del del objetivo.
  2. Para el KR «Sí/No», anotar un valor de 1; para otro KR, anotar un valor superior a la meta y otro negativo.
- **Esperado:**
  - El «Importe» muestra el símbolo de la moneda de la empresa; el responsable del KR se muestra junto al valor (si se deja «— Hereda del objetivo —», el del objetivo).
  - «Sí/No» con valor 1 o más es 100 %, y con menos de 1 es 0 %.
  - Un valor por encima de la meta se queda en 100 % y uno negativo en 0 %; con meta 0 el avance es 0 %.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-034 · Registrar un seguimiento
- **Ruta:** `/okrs` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Resultado clave existente con meta 100 y valor 0.
- **Pasos:**
  1. Pulsar «Actualizar» en el KR; escribir un nuevo valor (por ejemplo 40) y una nota en «Nota del avance...».
  2. Pulsar «Guardar».
  3. Repetir pulsando la X para cancelar.
- **Esperado:**
  - Aparece «Progreso actualizado»; el KR pasa a 40 %, el avance del objetivo se recalcula con todos sus KR y las tarjetas de arriba se actualizan.
  - Al cancelar el panel se cierra sin cambios.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-114 · Solo avanza el KR quien es su responsable o dirige
- **Ruta:** `/okrs` · **Rol:** hr (rrhh) · **Tipo:** seguridad
- **Precondición:** Sesión como `rrhh@example.com`; un KR cuyo responsable y cuyo objetivo no son de RR. HH.
- **Pasos:**
  1. Pulsar «Actualizar» en ese KR, escribir un valor y pulsar «Guardar».
- **Esperado:**
  - Se rechaza con el aviso «Solo el responsable del resultado clave o de su objetivo registra su avance» y el avance no cambia.
  - No queda entrada de auditoría de un cambio.
  - Si se asigna a RR. HH. como responsable del KR o del objetivo, el mismo avance sí se guarda.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-115 · Editar un objetivo y cambiar su estado
- **Ruta:** `/okrs` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Objetivo existente en estado «Activo».
- **Pasos:**
  1. Pulsar el lápiz «Editar objetivo», cambiar título y descripción, poner «Estado» en «Completado» y pulsar «Guardar cambios».
  2. Repetir con «Cancelado» y «Borrador».
- **Esperado:**
  - El objetivo muestra el título nuevo y la insignia del estado elegido; el resto de datos y sus KR no cambian.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-116 · Alinear un objetivo con persona, departamento y proyecto
- **Ruta:** `/okrs` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proyectos y departamentos en la demo.
- **Pasos:**
  1. En «Nuevo objetivo» elegir un «Responsable» (con la ayuda «Persona que rinde cuentas del objetivo»), un «Departamento / equipo» (o «— Compañía —» para un OKR de empresa) y un «Proyecto vinculado».
  2. Guardar y revisar la tarjeta del objetivo.
  3. Editarlo y poner «— Sin asignar —» y «— Ninguno —».
- **Esperado:**
  - El responsable se muestra en la tarjeta del objetivo; el proyecto vinculado se ofrece con su código y nombre, nunca con un identificador.
  - Al dejar los campos vacíos se guardan sin asignar sin error.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-117 · Eliminar un resultado clave y un objetivo
- **Ruta:** `/okrs` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Un objetivo con dos KR.
- **Pasos:**
  1. Pulsar «Eliminar KR» en uno, cancelar «¿Eliminar este KR?»; repetir y confirmar.
  2. Pulsar «Eliminar objetivo», cancelar «¿Eliminar este objetivo y todos sus KRs?»; repetir y confirmar.
- **Esperado:**
  - Al cancelar no cambia nada; al confirmar desaparece el KR (y el avance del objetivo se recalcula) o el objetivo con todos sus KR.
  - Cada borrado deja una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-118 · Exportar los OKR a Excel
- **Ruta:** `/okrs` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Objetivos visibles con el filtro actual.
- **Pasos:**
  1. Pulsar «Exportar Excel».
- **Esperado:**
  - Se descarga un fichero con los objetivos del filtro de periodo y año vigente, sin identificadores internos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-035 · El empleado no entra
- **Ruta:** `/okrs` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Escribir `/okrs`.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún dato de la pantalla pedida.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-119 · OKR en inglés y chino
- **Ruta:** `/okrs` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Idioma cambiado desde el perfil.
- **Pasos:**
  1. Abrir «OKRs» en inglés y en chino, abrir el modal de objetivo y el de KR.
- **Esperado:**
  - Textos, estados, tipos, avisos y vacíos traducidos; el periodo «Anual» también; no queda español ni claves sin traducir.
- **Resultado:** ☐ OK ☐ KO — notas:

## Evaluaciones de desempeño (`/performance-reviews`)

Quién ve qué: admin, pm y hr abren la pantalla; team_lead, employee y subcontractor reciben 403. Solo admin y hr (capacidad de gestionar evaluaciones) crean, activan, cierran y asignan ciclos, editan el cuestionario, lanzan campañas 360, descargan el PDF y ven el «Panel de RR. HH.»; para pm esos botones aparecen desactivados con la ayuda «Solo admin / RR. HH.». Cada persona ve las evaluaciones y campañas en las que participa; admin y hr ven todas; un responsable ve las de sus reportes directos.

### UAT-EQU-036 · Crear un ciclo de evaluación
- **Ruta:** `/performance-reviews` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Sesión como `rrhh@example.com`.
- **Pasos:**
  1. Abrir «Evaluaciones de desempeño» (pestaña «Ciclos») y pulsar «Nuevo ciclo».
  2. Escribir «Nombre *» (por ejemplo «Evaluación Q1 2026»), «Inicio» y «Fin», dejar la plantilla «Por defecto (5 puntuaciones + 3 textos)» y pulsar «Crear ciclo».
- **Esperado:**
  - Aparece «Ciclo creado» y el ciclo se lista en estado «Borrador» con sus fechas y «0 evaluaciones · 0 pendientes · 0 enviadas»; todavía no se reparte ninguna evaluación (eso se hace al activarlo y asignar).
  - Al expandirlo, la plantilla de preguntas lleva las 8 preguntas por defecto.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-120 · Crear un ciclo: plantilla clonada, vacía y validaciones
- **Ruta:** `/performance-reviews` · **Rol:** hr (rrhh) · **Tipo:** negativo
- **Precondición:** Al menos un ciclo existente con preguntas.
- **Pasos:**
  1. En «Nuevo ciclo» dejar «Nombre *» vacío y mirar «Crear ciclo».
  2. Elegir «Clonar de otro ciclo» sin elegir origen.
  3. Elegir «Selecciona ciclo origen…» → un ciclo existente y crear.
  4. Crear otro con «Vacía (la rellenaré yo)».
- **Esperado:**
  - Con el nombre vacío, o con «Clonar de otro ciclo» sin origen, «Crear ciclo» está desactivado.
  - El ciclo clonado nace con las mismas preguntas que el origen; el vacío, con «Sin preguntas.».
  - Si no hay ciclos previos, la opción «Clonar de otro ciclo» no se puede elegir.
  - Cada ciclo creado deja su entrada en la cadena de auditoría (Ajustes → Auditoría).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-121 · Lista de ciclos: estados, resumen y vacío
- **Ruta:** `/performance-reviews` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Ciclos en «Borrador», «Activo» y «Cerrado».
- **Pasos:**
  1. Abrir «Ciclos» y revisar cada tarjeta.
  2. Expandir un ciclo activo con la flecha («Expandir»).
  3. Pulsar «Exportar Excel».
- **Esperado:**
  - El título es «Evaluaciones de desempeño» con el subtítulo «Ciclos de evaluación y retroalimentación continua del equipo»; cada ciclo muestra nombre, insignia de estado, fechas y el resumen «N evaluaciones · N pendientes · N enviadas».
  - Un ciclo en borrador solo tiene «Activar»; uno activo «Asignar» y «Cerrar ciclo»; uno cerrado, ninguno de los dos.
  - Al expandir un ciclo activo o cerrado se ven la plantilla de preguntas, las campañas 360° y una tarjeta por evaluación (persona evaluada, tipo, «Enviado» o «Pendiente», nota media y «por» el evaluador) con la «Media» cuando hay enviadas; un ciclo en borrador solo muestra la plantilla.
  - La exportación descarga la lista de ciclos sin identificadores internos.
  - Sin ciclos se lee «Sin ciclos de evaluación» con «Crea el primer ciclo para iniciar evaluaciones.».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-122 · Quien no gestiona no ve acciones de gestión de ciclos
- **Ruta:** `/performance-reviews` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Sesión como `ana.torres@example.com`; ciclos en borrador y activos.
- **Pasos:**
  1. Abrir «Ciclos» y buscar «Nuevo ciclo», «Activar», «Asignar», «Cerrar ciclo» y «Nueva campaña».
  2. Comprobar las pestañas visibles.
  3. Expandir un ciclo en borrador.
- **Esperado:**
  - Ninguno de esos botones aparece; la pantalla se abre en «Mis evaluaciones».
  - Las pestañas son «Ciclos», «Mis evaluaciones» y «Mi plan»; no existe «Panel de RR. HH.».
  - La plantilla de preguntas se ve sin poder editarse.
  - Sin ciclos se lee «Cuando RR.HH. inicie un ciclo, aparecerá aquí.».
  - En un ciclo activo sin evaluaciones se lee «RR.HH. asignará las evaluaciones cuando estén listas.».
  - Ana solo ve las evaluaciones y campañas en las que participa o de sus reportes directos, no las de toda la empresa.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-123 · Editor de preguntas del ciclo en borrador
- **Ruta:** `/performance-reviews` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Ciclo en «Borrador».
- **Pasos:**
  1. Expandir el ciclo; en «Plantilla de preguntas (N)» pulsar «Añadir pregunta».
  2. Escribir el texto de la pregunta, elegir el tipo («Escala», «Sí / No / N/A», «Texto corto» o «Texto largo»), marcar «Obligatoria» y, en escala, fijar «Mínimo» y «Máximo».
  3. Subir y bajar una pregunta con las flechas («Subir» / «Bajar») y quitar otra con «Quitar la pregunta».
  4. Cambiar el idioma de edición (ES / EN / ZH) y rellenar el texto en otro idioma.
  5. Pulsar «Traducir», elegir idiomas de destino y aplicar.
  6. Pulsar «Guardar».
- **Esperado:**
  - «Guardar» está desactivado hasta que hay cambios y aparece «Cuestionario guardado» al guardar; al recargar el orden, los tipos y los textos se conservan.
  - «Traducir» rellena los textos que faltan como propuesta sin guardar; hay que pulsar «Guardar» para aplicarla.
  - Una pregunta sin texto en ningún idioma muestra «Sin texto en este idioma» y el aviso «Cada pregunta necesita texto al menos en un idioma.» con «Guardar» desactivado.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-124 · El cuestionario queda congelado al activar el ciclo
- **Ruta:** `/performance-reviews` · **Rol:** hr (rrhh) · **Tipo:** negativo
- **Precondición:** Ciclo activo o cerrado.
- **Pasos:**
  1. Expandir el ciclo y mirar la plantilla de preguntas.
- **Esperado:**
  - Las preguntas se ven pero no hay «Añadir pregunta», «Traducir», «Guardar» ni flechas, y se lee «La plantilla solo es editable mientras el ciclo está en borrador.».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-125 · Activar un ciclo
- **Ruta:** `/performance-reviews` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Ciclo en «Borrador» con preguntas.
- **Pasos:**
  1. Pulsar «Activar» en el ciclo.
- **Esperado:**
  - El ciclo pasa a «Activo», ya no ofrece «Activar» y ofrece «Asignar» y «Cerrar ciclo»; el cuestionario queda congelado.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
  - Intentar activar un ciclo que ya no está en borrador por la API responde «Solo se puede activar un ciclo en borrador (estado actual: …)».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-126 · Asignar una evaluación: tipos y evaluadores elegibles
- **Ruta:** `/performance-reviews` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Ciclo activo; una persona con responsable, con compañeros de equipo y con reportes directos; otra sin responsable.
- **Pasos:**
  1. Pulsar «Asignar» en el ciclo (modal «Asignar evaluación», subtítulo «Ciclo: {nombre}»).
  2. Elegir «Persona evaluada *» y probar los tipos «Autoevaluación», «Par», «Responsable» y «Ascendente».
  3. Para «Par» elegir un «Evaluador *» de la lista y pulsar «Asignar».
  4. Repetir con la persona sin responsable y el tipo «Responsable».
- **Esperado:**
  - Antes de elegir persona el evaluador dice «Elige primero la persona evaluada»; tras elegirla, cada tipo muestra su ayuda y los tipos sin evaluadores elegibles quedan desactivados con su motivo (por ejemplo «Esta persona no tiene responsable configurado en el organigrama.» o «Esta persona no tiene reportes directos.»).
  - En «Autoevaluación» el evaluador es la propia persona y no se pide; para los demás se lee «N evaluador(es) elegible(s) según organigrama y equipo» y la lista solo trae personas elegibles, con su equipo o departamento.
  - Al asignar aparece «Evaluación asignada», la evaluación sale en el ciclo como «Pendiente» y suben los contadores del ciclo.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-037 · Rellenar y enviar una evaluación asignada
- **Ruta:** `/performance-reviews` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Ciclo activo con una evaluación asignada a Ana como evaluadora.
- **Pasos:**
  1. Abrir «Mis evaluaciones» (la pestaña muestra el contador de pendientes).
  2. Pulsar «Rellenar evaluación» en una tarjeta («Evaluar a {nombre}», tipo y su ayuda).
  3. Responder algunas preguntas y pulsar «Guardar borrador».
  4. Cerrar y volver a abrir la evaluación.
  5. Completar las obligatorias y pulsar «Enviar evaluación».
- **Esperado:**
  - El modal dice «Evaluar a {nombre}» con «{tipo} · N de M puntuaciones rellenas».
  - Al guardar aparece «Borrador guardado» y al reabrir las respuestas siguen ahí.
  - Al enviar aparece «Evaluación enviada», el modal se cierra, la tarjeta sale de «Mis evaluaciones» y en el ciclo la evaluación pasa a «Enviado».
  - Cada guardado y el envío dejan una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-127 · No se puede enviar con obligatorias sin responder
- **Ruta:** `/performance-reviews` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Evaluación asignada a Ana con preguntas obligatorias sin responder.
- **Pasos:**
  1. Abrir «Rellenar evaluación» y no responder las obligatorias.
  2. Responder todas.
- **Esperado:**
  - Se lee «Faltan N respuesta(s) obligatoria(s)» y «Enviar evaluación» está desactivado; «Guardar borrador» sigue activo.
  - Al completarlas el aviso desaparece y se puede enviar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-128 · Evaluación de un ciclo sin preguntas
- **Ruta:** `/performance-reviews` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Ciclo activado con plantilla vacía y una evaluación asignada a Ana.
- **Pasos:**
  1. Abrir «Rellenar evaluación».
- **Esperado:**
  - Se lee «Este ciclo aún no tiene preguntas configuradas.» y no hay errores en pantalla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-129 · «Mis evaluaciones» sin pendientes
- **Ruta:** `/performance-reviews` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Ana sin evaluaciones pendientes.
- **Pasos:**
  1. Abrir «Mis evaluaciones».
- **Esperado:**
  - Se lee «Sin evaluaciones pendientes» con «Cuando alguien te asigne una evaluación, aparecerá aquí.» y sigue visible «Mi evolución 360°» con el botón «Ver evolución».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-130 · Cerrar un ciclo y comprobar que queda en solo lectura
- **Ruta:** `/performance-reviews` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Ciclo activo con una evaluación sin enviar.
- **Pasos:**
  1. Pulsar «Cerrar ciclo».
  2. Como la persona evaluadora (por ejemplo Ana), intentar guardar o enviar esa evaluación pendiente.
- **Esperado:**
  - El ciclo pasa a «Cerrado» y deja de ofrecer «Asignar», «Cerrar ciclo» y «Nueva campaña».
  - Guardar o enviar una evaluación de un ciclo cerrado se rechaza con «El ciclo de evaluación ya está cerrado».
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
  - Cerrar un ciclo que no está activo por la API responde «Solo se puede cerrar un ciclo activo (estado actual: …)».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-131 · Solo el evaluador modifica su evaluación
- **Ruta:** `/performance-reviews` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Una evaluación asignada a otra persona (no a Ana).
- **Pasos:**
  1. Con la sesión de Ana, guardar o enviar esa evaluación por la API.
- **Esperado:**
  - Se rechaza con 403 («Solo el evaluador puede modificar esta evaluación» al guardar, acceso denegado al enviar) y la evaluación no cambia.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-038 · Panel de RR. HH. y recordatorios
- **Ruta:** `/performance-reviews` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Ciclos activos y cerrados con evaluaciones pendientes y enviadas.
- **Pasos:**
  1. Abrir «Panel de RR. HH.».
  2. Revisar las tarjetas, los «ciclo(s) atascado(s)» y «Ciclos activos en detalle».
  3. Pulsar «Disparar recordatorios ahora».
  4. Repetir inmediatamente.
- **Esperado:**
  - Se ven «Ciclos activos», «Ciclos cerrados», «Evaluaciones pendientes» («de N en ciclos activos»), «Tasa de finalización global» y «Tiempo medio de envío» (en días, o «—» sin datos); con una tasa baja o pendientes la tarjeta se marca como aviso.
  - Un ciclo atascado muestra su porcentaje completado, «vencido» y cuándo cerraba; cada ciclo activo en detalle muestra «N/M enviadas», cuándo cierra, la media de días y quienes tienen más evaluaciones pendientes.
  - Al disparar aparece «Recordatorios: N enviados, M omitidos.»; al repetir, los ya avisados se cuentan como omitidos.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-132 · Lanzar una campaña 360°
- **Ruta:** `/performance-reviews` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Ciclo activo; una persona con responsable, compañeros y reportes directos.
- **Pasos:**
  1. Expandir el ciclo activo, en «Campañas 360° (N)» pulsar «Nueva campaña» (modal «Nueva campaña 360°»).
  2. Antes de elegir persona leer el mensaje; luego elegir «Persona evaluada *».
  3. Dejar marcada «Autoevaluación», elegir «Responsable», marcar varios «Pares» y varios «Colaboradores directos (evaluación ascendente)».
  4. Ajustar el «Umbral de anonimización» (por defecto 3) y leer el total.
  5. Pulsar «Crear campaña 360°».
- **Esperado:**
  - Antes de elegir persona se lee «Selecciona primero la persona a evaluar para ver sus evaluadores elegibles.»; después se cargan los elegibles de cada grupo (si solo hay un responsable elegible viene preseleccionado) con «(N seleccionados de M elegibles)».
  - Abajo se lee «Total: N evaluador(es)» con la suma de autoevaluación, responsable, pares y ascendentes.
  - Aparece «Campaña 360° creada con N evaluador(es)»; la campaña se lista con «recibidas/total respuestas (0%)» y se crean las evaluaciones de cada evaluador, que aparecen como pendientes.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-133 · Campaña 360°: motivos de bloqueo y validaciones
- **Ruta:** `/performance-reviews` · **Rol:** hr (rrhh) · **Tipo:** negativo
- **Precondición:** Persona sin responsable, sin equipo ni reportes directos.
- **Pasos:**
  1. En «Nueva campaña 360°» elegir esa persona.
  2. Desmarcar «Autoevaluación».
  3. Poner un umbral fuera de rango (0 o 25) y probar.
- **Esperado:**
  - Los grupos sin elegibles muestran su motivo («Esta persona no tiene responsable configurado en el organigrama.», «No hay otras personas en su equipo o departamento, o no tiene equipo asignado.», «Esta persona no tiene reportes directos.»).
  - Con total 0 evaluadores «Crear campaña 360°» está desactivado; el umbral solo admite de 1 a 20: tanto 0 como un valor mayor de 20 se rechazan con un aviso de error y no se crea la campaña.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-134 · Panel 360° de una campaña y anonimización
- **Ruta:** `/performance-reviews` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Campaña con respuestas de autoevaluación, responsable y varios pares, y un grupo con menos respuestas que el umbral.
- **Pasos:**
  1. En «Campañas 360°» pulsar la campaña (o pulsar Intro con el foco en ella).
  2. Revisar el resumen por grupo, «Comparación por pregunta» y «Comentarios cualitativos».
  3. Pulsar «Ver evolución histórica» y cerrarlo; pulsar «Cerrar».
- **Esperado:**
  - El panel se titula «Panel 360° — {persona}» con «N/M respuestas · umbral de anonimización: N».
  - Cada grupo («Autoevaluación», «Responsable», «Pares», «Ascendente») muestra su número de respuestas y «Anonimizado» si hay menos que el umbral.
  - La comparación muestra una barra por grupo y pregunta, con «Punto ciego» cuando la autoevaluación supera en un punto o más a la media de los demás y «Fortaleza no percibida» en el caso contrario.
  - Los comentarios de un grupo bajo el umbral salen como «oculto (n=…, umbral=…)» sin texto; los demás se listan, sin nombre de quien los escribió; un grupo sin comentarios dice «Sin respuestas».
  - «Ver evolución histórica» abre «Evolución 360° — {persona}».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-135 · Descargar el PDF del panel 360°
- **Ruta:** `/performance-reviews` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Panel 360° abierto.
- **Pasos:**
  1. Pulsar «Descargar PDF».
- **Esperado:**
  - Se descarga un PDF cuyo nombre empieza por «360» seguido del nombre de la persona y la fecha; contiene la misma información anonimizada del panel.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-136 · Histórico de evolución 360°
- **Ruta:** `/performance-reviews` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Dos o más campañas cerradas con respuestas sobre Ana; otra persona sin campañas.
- **Pasos:**
  1. En «Mis evaluaciones» pulsar «Ver evolución» en «Mi evolución 360°».
  2. Repetir con una persona sin histórico.
- **Esperado:**
  - El modal «Evolución 360° — {nombre}» dice «N campañas con respuestas» y muestra una columna por ciclo y una fila por pregunta de puntuación, con las barras «Otros» y «Autoevaluación».
  - Sin histórico se lee «Sin histórico aún» con «Cuando se cierren campañas con respuestas, aparecerán aquí ordenadas cronológicamente.».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-137 · Mi plan de desarrollo: crear un plan
- **Ruta:** `/performance-reviews` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Ana sin planes.
- **Pasos:**
  1. Abrir «Mi plan»; leer el mensaje vacío.
  2. Pulsar «Nuevo plan» (modal «Nuevo plan de desarrollo»).
  3. Con «Título *» vacío mirar «Crear plan»; rellenar título, «Resumen / contexto», «Fecha objetivo», «Próxima revisión» y dos «Objetivos iniciales» con fecha (añadir con «Añadir objetivo», quitar con la X).
  4. Pulsar «Crear plan».
- **Esperado:**
  - Con el plan vacío se lee «Sin planes aún» con «Tras una campaña 360° crea un plan con objetivos concretos, fechas y revisiones.»; el encabezado dice «Planes de desarrollo de {nombre}».
  - Sin título «Crear plan» está desactivado; las filas de objetivo vacías no se guardan.
  - Aparece «Plan creado»; la tarjeta muestra título, estado «Borrador», «2 objetivos», «Objetivo: {fecha}», «Próxima revisión: {fecha}» y su barra de avance en 0 %.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-138 · Plan de desarrollo: estado y objetivos
- **Ruta:** `/performance-reviews` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Un plan con dos objetivos.
- **Pasos:**
  1. En «Mi plan» abrir el plan (clic o Intro).
  2. Cambiar el estado entre «Borrador», «Activo», «Completado» y «Archivado».
  3. Cambiar un objetivo a «En curso» y otro a «Completado» (otras opciones: «Pendiente», «Bloqueado», «Cancelado»).
  4. Escribir un objetivo nuevo y pulsar Intro o «Añadir».
  5. Eliminar uno con la papelera y confirmar «¿Eliminar objetivo?».
- **Esperado:**
  - Al cambiar el estado del plan aparece «Estado actualizado» y se marca el elegido.
  - Un objetivo completado muestra «Completado {fecha}»; uno con fecha límite muestra «Vence {fecha}»; el subtítulo «{persona} · N% completado» y la barra de la tarjeta se recalculan.
  - Añadir deja el campo vacío; sin texto «Añadir» está desactivado; sin objetivos se lee «Sin objetivos aún.».
  - Cada cambio deja una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-039 · Confidencialidad
- **Ruta:** `/performance-reviews` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`; evaluaciones, planes y campañas de otras personas.
- **Pasos:**
  1. Con la sesión de Luis, pedir a la API el histórico de evaluaciones, el histórico 360°, los planes de desarrollo y el panel de campaña de otra persona; guardar y enviar una evaluación ajena.
- **Esperado:**
  - Todas las peticiones se rechazan con 403 (acceso denegado) y no devuelven datos; cada persona ve solo lo suyo, su responsable directo lo de sus reportes y admin y RR. HH. todo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-139 · Un responsable solo ve lo de sus reportes
- **Ruta:** `/performance-reviews` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Campaña 360° sobre una persona que no es reporte directo de Ana y en la que Ana no participa ni la creó.
- **Pasos:**
  1. Abrir el ciclo y mirar «Campañas 360°» y las evaluaciones del ciclo.
  2. Con la sesión de Ana pedir por la API el panel de esa campaña y los planes de esa persona.
  3. Abrir una campaña sobre un reporte directo de Ana y pulsar «Descargar PDF».
- **Esperado:**
  - La campaña ajena y sus evaluaciones no aparecen en la lista; pedirlas por la API da 403.
  - Las de sus reportes sí se ven, pero «Descargar PDF» muestra «Error al descargar PDF» porque solo admin y RR. HH. pueden descargarlo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-040 · El empleado no abre la pantalla general
- **Ruta:** `/performance-reviews` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Escribir `/performance-reviews`.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún dato de la pantalla pedida.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-140 · Evaluaciones de desempeño en inglés y chino
- **Ruta:** `/performance-reviews` · **Rol:** hr (rrhh) · **Tipo:** i18n
- **Precondición:** Idioma cambiado desde el perfil.
- **Pasos:**
  1. Abrir la pantalla en inglés y en chino y recorrer «Ciclos», «Mis evaluaciones», «Mi plan», «Panel de RR. HH.», el formulario de evaluación, una campaña 360° y el editor de preguntas.
- **Esperado:**
  - Estados, tipos de evaluación, motivos de bloqueo, avisos y vacíos salen traducidos; los textos de las preguntas se ven en el idioma elegido cuando existe traducción; no quedan claves sin traducir.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-151 · Cada persona abre solo sus evaluaciones
- **Ruta:** `/performance-reviews` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** un ciclo activo con evaluaciones enviadas sobre Luis (de su responsable y de un compañero) y otras sobre Sara.
- **Pasos:**
  1. Como Luis abrir «Evaluaciones de desempeño» desde el menú.
  2. En «Ciclos», desplegar el ciclo.
  3. Repetir como subcontratado.
- **Esperado:**
  - Se abre en «Mis evaluaciones»; Luis no ve ningún botón para gestionar ciclos ni la pestaña «Panel de RR. HH.».
  - Solo salen las suyas y las que él hace; ninguna de Sara.
  - La de su responsable muestra la nota y quién la hizo. La de su compañero sale como anónima, sin nombre ni nota; y una sin enviar no enseña nada del borrador.
  - El subcontratado no tiene la entrada en el menú y la ruta da «Acceso denegado».
- **Resultado:** ☐ OK ☐ KO — notas:

## Formación y certificaciones (`/training`)

Quién ve qué: cualquier persona interna (admin, pm, team_lead, hr, employee) abre la pantalla; el subcontratado no. Crear, editar y borrar cursos es solo de admin y hr. Las inscripciones se listan para todos en solo lectura (la pantalla no ofrece apuntarse ni aprobar inscripciones). En «Certificaciones» admin, hr, pm y team_lead ven las de todas las personas; el resto, solo las suyas; cada persona crea, edita y borra las suyas y admin y hr las de cualquiera.

### UAT-EQU-041 · Catálogo de cursos
- **Ruta:** `/training` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión como `luis.vega`; cursos cargados con categoría, duración, coste, enlace e inscritos.
- **Pasos:**
  1. Abrir «Formación y certificaciones» (pestaña «Catálogo»).
  2. Revisar la tarjeta de un curso con todos sus datos y la de uno con pocos.
  3. Pulsar el enlace «Ver» de un curso.
- **Esperado:**
  - El título es «Formación y certificaciones» con el subtítulo «Gestión de cursos, certificaciones y desarrollo profesional»; hay tres pestañas: «Catálogo», «Inscripciones» y «Certificaciones».
  - Cada tarjeta muestra título, proveedor, descripción (cortada con «…» a partir de 100 caracteres), categoría, duración en horas («12 h»), coste con la moneda de la empresa y «N inscritos»; lo que no tiene valor no se pinta.
  - «Ver» abre el enlace en una pestaña nueva.
  - Luis no ve «Nuevo curso», ni el lápiz ni la papelera.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-141 · Catálogo vacío
- **Ruta:** `/training` · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Empresa sin cursos.
- **Pasos:**
  1. Abrir «Catálogo» como Luis y repetir como `rrhh@example.com`.
- **Esperado:**
  - Luis lee «Sin cursos» con «Recursos humanos todavía no ha publicado cursos en el catálogo» y sin botón.
  - RR. HH. lee «Sin cursos» con «Crea el primer curso para arrancar el catálogo de formación» y el botón «Nuevo curso».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-042 · Inscripciones: consultar quién hace qué curso
- **Ruta:** `/training` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión como `luis.vega`; inscripciones en distintos estados y con nota.
- **Pasos:**
  1. Abrir la pestaña «Inscripciones».
  2. Ordenar por cada columna con clic en su cabecera.
- **Esperado:**
  - Se ve una tabla con «Empleado», «Curso», «Estado» (Planificado, En curso, Completado o Cancelado), «Inicio», «Fin» y «Nota» (como «8/10», o «—» sin nota); las notas de 7 o más se marcan como buenas y las inferiores como bajas.
  - La pantalla es de solo lectura: Luis no ve «Inscribir» ni puede cambiar el estado ni aprobar.
  - Sin inscripciones se lee «Sin inscripciones» con «Todavía no hay empleados inscritos en cursos».
  - Luis solo ve sus propias inscripciones.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-142 · El empleado no gestiona inscripciones
- **Ruta:** `/training` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Con la sesión de Luis intentar por la API crear, cambiar o borrar una inscripción.
- **Esperado:**
  - Las tres peticiones se rechazan con 403 y las inscripciones no cambian.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-043 · Certificaciones y caducidades
- **Ruta:** `/training` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Luis con una certificación caducada, una que caduca en menos de 60 días, una sin caducidad y una vigente; otras personas con certificaciones.
- **Pasos:**
  1. Abrir «Certificaciones».
  2. Revisar las alertas de arriba y cada fila.
- **Esperado:**
  - Solo se ven las certificaciones de Luis, no las de otras personas.
  - Arriba hay una alerta roja con «Caducada» por cada certificación caducada y otra ámbar con «Caduca en N días» por cada una que caduca en 60 días o menos, con su nombre y la persona.
  - Cada fila muestra nombre, emisor, «#código», «Obtenida: {fecha}», «Caduca {fecha}» («Caducada» si ya pasó o «Sin caducidad») y el enlace «Verificar» si tiene URL; las caducadas y las próximas a caducar se destacan con color.
  - Sin certificaciones se lee «Sin certificaciones» con «Añade la primera certificación para hacer seguimiento de vigencias».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-143 · Registrar mi propia certificación
- **Ruta:** `/training` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. En «Certificaciones» pulsar «Nueva certificación».
  2. Escribir «Nombre certificación *», «Entidad emisora», el código, «Obtenida», «Caduca» y «URL verificación»; pulsar «Añadir».
  3. Con «Nombre certificación *» vacío mirar el botón.
- **Esperado:**
  - El formulario no pide usuario (la certificación es de Luis) y sin nombre «Añadir» está desactivado.
  - La certificación aparece en la lista; si caduca en menos de 60 días sale también la alerta ámbar.
  - Una URL no válida (por ejemplo `javascript:alert(1)`) se rechaza con un error bajo el campo y no se guarda.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-144 · RR. HH. registra la certificación de otra persona
- **Ruta:** `/training` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Sesión como `rrhh@example.com`.
- **Pasos:**
  1. En «Certificaciones» pulsar «Nueva certificación».
  2. Elegir en «Usuario *» a Luis Vega, rellenar el nombre y pulsar «Añadir».
  3. Con «Usuario *» en «Seleccionar…» mirar el botón.
- **Esperado:**
  - Sin usuario o sin nombre «Añadir» está desactivado.
  - La certificación aparece a nombre de Luis y Luis la ve al entrar en «Certificaciones».
  - RR. HH. ve las certificaciones de todas las personas.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-145 · Editar y eliminar una certificación
- **Ruta:** `/training` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Luis con una certificación propia.
- **Pasos:**
  1. Pulsar el lápiz «Editar certificación», cambiar la fecha de caducidad y pulsar «Guardar».
  2. Pulsar «Eliminar certificación», cancelar «¿Eliminar la certificación?»; repetir y confirmar.
- **Esperado:**
  - La fecha nueva se refleja y las alertas se recalculan; al cancelar no cambia nada y al confirmar desaparece de la lista.
  - Cada cambio deja una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-146 · No se tocan las certificaciones de otra persona
- **Ruta:** `/training` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Sesión como `ana.torres@example.com`; certificaciones de Luis visibles para Ana (los pm ven todas).
- **Pasos:**
  1. En «Certificaciones» pulsar el lápiz de una certificación de Luis, cambiar el nombre y guardar.
  2. Pulsar la papelera de otra certificación de Luis y confirmar.
- **Esperado:**
  - Ambos intentos se rechazan con un aviso de error de permisos y la certificación de Luis no cambia.
  - Ana sí puede editar y borrar las suyas, y no ve el botón «Nuevo curso».
  - No queda entrada de auditoría de un cambio.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-044 · Crear un curso
- **Ruta:** `/training` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Sesión como `rrhh@example.com`.
- **Pasos:**
  1. En «Catálogo» pulsar «Nuevo curso».
  2. Escribir «Título *», «Proveedor», «Categoría», «Horas», «Coste» y «URL» y pulsar «Crear curso».
- **Esperado:**
  - El curso aparece en el catálogo con sus datos y «0 inscritos»; el modal se cierra.
  - Queda una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-147 · Crear un curso: validaciones
- **Ruta:** `/training` · **Rol:** hr (rrhh) · **Tipo:** negativo
- **Precondición:** Sesión como `rrhh@example.com`.
- **Pasos:**
  1. En «Nuevo curso» mirar «Crear curso» con el título vacío.
  2. Escribir una «URL» no válida (por ejemplo `javascript:alert(1)`) y pulsar «Crear curso».
  3. Escribir letras en «Horas» y «Coste».
- **Esperado:**
  - Sin título el botón está desactivado.
  - La URL no válida se rechaza con un error bajo el campo, el modal sigue abierto y no se crea el curso ni queda entrada de auditoría.
  - Los campos de horas y coste solo admiten números.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-148 · Editar y eliminar un curso
- **Ruta:** `/training` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Un curso en el catálogo.
- **Pasos:**
  1. Pulsar el lápiz «Editar curso», cambiar el título y las horas y pulsar «Guardar».
  2. Pulsar «Eliminar curso», cancelar «¿Eliminar curso?»; repetir y confirmar.
- **Esperado:**
  - Los cambios se ven en la tarjeta; al cancelar no pasa nada y al confirmar el curso desaparece del catálogo.
  - Cada cambio deja una entrada en la cadena de auditoría (Ajustes → Auditoría) con la acción, el usuario y la fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-045 · El empleado no crea cursos
- **Ruta:** `/training` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión como `luis.vega`.
- **Pasos:**
  1. Buscar la acción «Nuevo curso» y los iconos de editar y borrar en las tarjetas.
  2. Con la sesión de Luis intentar crear, cambiar o borrar un curso por la API.
- **Esperado:**
  - No están disponibles en pantalla y la API responde 403 sin cambiar el catálogo.
  - Lo mismo ocurre con pm (ana.torres) y con team_lead: solo admin y hr gestionan el catálogo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-149 · Formación: sin acceso para el subcontratado
- **Ruta:** `/training` · **Rol:** subcontractor (se crea con UAT-ROL-001) · **Tipo:** seguridad
- **Precondición:** Usuario subcontratado creado con UAT-ROL-001.
- **Pasos:**
  1. Iniciar sesión y escribir `/training`.
- **Esperado:**
  - Se muestra la pantalla de acceso prohibido (403) y no se carga ningún dato.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-150 · Formación en inglés y chino
- **Ruta:** `/training` · **Rol:** hr (rrhh) · **Tipo:** i18n
- **Precondición:** Idioma cambiado desde el perfil.
- **Pasos:**
  1. Abrir «Formación y certificaciones» en inglés y en chino y recorrer las tres pestañas y los modales de curso y certificación.
- **Esperado:**
  - Pestañas, estados, alertas de caducidad, avisos y vacíos salen traducidos; no queda español ni claves sin traducir.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-152 · Inscribir a una persona en un curso
- **Ruta:** `/training` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** al menos un curso en el catálogo.
- **Pasos:**
  1. En «Inscripciones» pulsar «Inscribir»; mirar el botón del formulario sin persona o sin curso.
  2. Elegir a Luis Vega en «Persona *», un curso en «Curso *» y la fecha de «Inicio»; pulsar «Inscribir».
  3. Entrar como luis.vega y abrir «Inscripciones».
- **Esperado:**
  - Sin persona o sin curso «Inscribir» está desactivado.
  - «Inscripción creada»: la fila sale como «Planificado» y el curso suma un inscrito. Luis la ve en su lista.
  - Dirección, jefes de proyecto, jefes de equipo y RR. HH. ven el botón; un empleado, no.
- **Resultado:** ☐ OK ☐ KO — notas:

## Todo se abre, se edita y se enlaza

### UAT-EQU-153 · Ficha de la persona
- **Ruta:** `/resources`, `/team-dashboard`, `/org-chart` · **Rol:** pm (ana.torres) y employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Personas con proyectos, carga y habilidades.
- **Pasos:**
  1. En «Recursos» abrir una persona.
  2. Pulsar un proyecto y «Ver sus tareas».
  3. Pulsar la tarjeta «Sobrecargados».
  4. En el panel de equipo pulsar un departamento.
  5. Con Luis, abrir una persona desde el organigrama.
- **Esperado:**
  - La ficha enseña puesto, departamento, contacto, responsable, proyectos, habilidades y «Carga».
  - Los enlaces abren su pantalla; las tarjetas filtran y el departamento llega ya filtrado.
  - Luis no ve la carga de otra persona ni enlaces a pantallas que no puede abrir. La ficha no enseña tarifas ni costes.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-154 · Capacidad, previsión y alertas: editar y filtrar
- **Ruta:** `/capacity`, `/resource-forecast`, `/resources/planning` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Asignaciones en varias semanas y una persona saturada.
- **Pasos:**
  1. En «Capacidad» abrir una asignación, cambiar las horas y guardar.
  2. En una celda ocupada añadir otra asignación.
  3. En «Previsión» pulsar una semana y después las personas saturadas; quitar los filtros.
  4. En las alertas de planificación pulsar la persona y «Ver carga por persona».
- **Esperado:**
  - Aparece «Asignación guardada» y la carga se recalcula.
  - Las dos asignaciones se suman en la celda.
  - La lista se queda con esa semana o esas personas, y vuelve entera al quitarlos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-155 · Habilidades: catálogo, quién la tiene y nivel
- **Ruta:** `/skills` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Catálogo con una habilidad que tienen dos personas y otra que no tiene nadie.
- **Pasos:**
  1. Editar el nombre y la «Descripción» de una habilidad; probar con un nombre que ya existe.
  2. Abrir quién la tiene.
  3. Cambiar el nivel de una habilidad de una persona.
- **Esperado:**
  - El nombre repetido se rechaza con su motivo.
  - Sale la lista de personas; si no hay nadie: «Nadie la tiene todavía».
  - El nivel nuevo se ve sin recargar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-156 · Evaluaciones y OKR: editar sin perder el anonimato
- **Ruta:** `/performance-reviews` y `/okrs` · **Rol:** hr (rrhh) y employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Un ciclo abierto y otro cerrado, una evaluación 360 con respuestas, un plan de desarrollo y un objetivo con un resultado clave.
- **Pasos:**
  1. Con RR. HH. pulsar «Editar ciclo» en el abierto y buscarlo en el cerrado.
  2. Pulsar «Editar plan de desarrollo» y cambiar el texto de un objetivo.
  3. Pulsar «Cerrar evaluación 360» y confirmar.
  4. Con Luis abrir una evaluación de un compañero sobre él.
  5. Con RR. HH., en OKR leer la descripción de un objetivo y pulsar «Editar resultado clave».
- **Esperado:**
  - El ciclo cerrado no se edita.
  - Tras cerrar la 360 no se admiten más respuestas.
  - Luis no ve quién escribió la evaluación, tampoco en la respuesta del servidor.
  - El resultado clave guarda los cambios y el avance se recalcula.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-EQU-157 · Formación: curso entero e inscripciones
- **Ruta:** `/training` · **Rol:** hr (rrhh) · **Tipo:** funcional
- **Precondición:** Un curso con inscritos y un certificado que caduca pronto.
- **Pasos:**
  1. Abrir el curso y leer su descripción y sus inscritos.
  2. En una inscripción pulsar «Editar inscripción», cambiar estado, «Nota (sobre 10)» y fechas, y guardar.
  3. Pulsar «Quitar inscripción» y confirmar.
  4. Abrir el certificado que caduca.
- **Esperado:**
  - Aparece «Inscripción guardada» y la inscripción quitada desaparece.
  - El aviso de caducidad abre el certificado de la persona.
- **Resultado:** ☐ OK ☐ KO — notas:
