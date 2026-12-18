# UAT 18 · IA y automatización

**Alcance.** Grupo «IA y automatización» del menú lateral: NexusAgent (`/nexus-agent`), NexusOracle (`/oracle`), Asignación por IA (`/semantic-engine`), Automatizaciones (`/automations`) y BPM — Procesos de negocio (`/bpm`). Incluye lo que condiciona a todas ellas: la elección de proveedor y modelo de IA (la IA es **agnóstica**: nunca se impone un proveedor, se elige del catálogo de la aplicación y por descubrimiento con la clave de cada empresa) en Configuración → IA e idiomas → Proveedores de IA, y el gobierno de IA por módulo. Cubre camino feliz, validaciones, empresa **sin proveedor configurado**, errores del proveedor, permisos por rol y rastro en la cadena de auditoría (Configuración → Seguridad y GRC → GRC y segregación de funciones → «Registro de auditoría», o Configuración → Empresa: SSO, webhooks y OAuth → «Auditoría»).

Roles: `ia.ver` (menú del grupo, NexusAgent, NexusOracle, Automatizaciones de lectura) = admin y pm; `ia.usar` = internos; `ia.asignacion` = admin, pm y hr; `ia.asignacion_config` = admin y hr; `automatizacion.gestionar` = admin, pm, team_lead y hr; `automatizacion.administrar` = admin; `bpm.gestionar` = admin y pm; `bpm.usar` = internos; `ia.administrar` = admin. Usuarios de la demo: `admin`, `ana.torres@example.com` (pm), `luis.vega` (employee), `rrhh@example.com` (hr).

| Pantalla / sección | Casos |
|---|---|
| Proveedores y modelos de IA (Configuración → Proveedores de IA) | UAT-IA-001 a UAT-IA-014 |
| Gobierno de IA por módulo y políticas | UAT-IA-015 a UAT-IA-018 |
| NexusAgent (`/nexus-agent`) | UAT-IA-019 a UAT-IA-028 |
| NexusOracle (`/oracle`) | UAT-IA-029 a UAT-IA-034 |
| Asignación por IA (`/semantic-engine`) y su configuración | UAT-IA-035 a UAT-IA-046 |
| Automatizaciones (`/automations`) | UAT-IA-047 a UAT-IA-061 |
| BPM — Procesos de negocio (`/bpm`) | UAT-IA-062 a UAT-IA-079 |
| Contratos IA (`/contracts-ai`) | UAT-IA-080 a UAT-IA-081 |
| Todo se abre, se edita y se enlaza | UAT-IA-082 a UAT-IA-085 |

## Proveedores y modelos de IA

### UAT-IA-001 · Abrir Proveedores de IA y ver las pestañas
- **Ruta:** `/settings/ai-hub` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** sesión iniciada como `admin`.
- **Pasos:**
  1. Abrir Configuración y, en el grupo «IA e idiomas», pulsar «Proveedores de IA».
  2. Mirar las pestañas de la pantalla.
- **Esperado:**
  - Se ve el título «Hub de IA» con el texto «Gestiona tus proveedores de IA, uso y configuración.».
  - Hay una pestaña de proveedores (con su contador), «Por función», «Gobierno» y «Observabilidad».
  - Se ve el gasto de IA de hoy: «Gasto en IA hoy: X USD de Y USD» si hay tope diario, o «(sin tope diario configurado)» si no lo hay.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-002 · Empresa sin ningún proveedor de IA
- **Ruta:** `/settings/ai-hub` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** empresa sin proveedores dados de alta en la aplicación y sin configuración de servidor (instalación limpia o proveedores eliminados).
- **Pasos:**
  1. Abrir la pestaña de proveedores.
- **Esperado:**
  - Aparece el estado vacío «Sin proveedores» con el texto «No se han añadido proveedores de IA. Añade tu primer proveedor para empezar.» y el botón «Añadir primer proveedor».
  - No se ve ningún error técnico ni identificador.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-003 · Añadir un proveedor eligiéndolo del catálogo
- **Ruta:** `/settings/ai-hub` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** una clave de API de pruebas válida de cualquier proveedor del catálogo (o Ollama local, que no necesita clave).
- **Pasos:**
  1. Pulsar «Añadir proveedor».
  2. En «Proveedor» elegir una de las tarjetas del catálogo (Anthropic, OpenAI, Google, Mistral, Ollama local, etc.).
  3. Escribir un «Nombre de la configuración» (por ejemplo «Mi cuenta de pruebas»).
  4. Pegar la «Clave de API» (si el proveedor es local, comprobar que dice «Ollama local no necesita clave de API»).
  5. Abrir «Modelo por defecto» y comprobar que la lista sale del catálogo, con el precio «$X/M entrada» o «Gratuito» junto a cada modelo.
  6. Elegir un modelo y pulsar «Añadir proveedor».
- **Esperado:**
  - El proveedor aparece en la lista con su nombre, el modelo y el estado «Activo».
  - La clave no se vuelve a mostrar en ninguna pantalla («Clave de API configurada»).
  - Queda una entrada de auditoría de la creación del proveedor.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-004 · El catálogo no impone proveedor ni modelo
- **Ruta:** `/settings/ai-hub` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** formulario «Añadir proveedor» abierto.
- **Pasos:**
  1. Recorrer todas las tarjetas de proveedor y comprobar que se puede elegir cualquiera.
  2. En «Modelo por defecto» elegir «Modelo personalizado» y escribir un identificador de modelo propio.
  3. Cerrar sin guardar.
- **Esperado:**
  - Ningún proveedor ni modelo aparece preseleccionado por obligación; el administrador elige libremente.
  - «Modelo personalizado» permite escribir un modelo que no está en el catálogo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-005 · Descubrir modelos con la clave y sincronizar con el proveedor
- **Ruta:** `/settings/ai-hub` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** formulario de un proveedor con una clave válida escrita.
- **Pasos:**
  1. Pulsar «Descubrir modelos con esta clave».
  2. Esperar al aviso.
  3. Pulsar «Sincronizar modelos desde el proveedor» (en un proveedor ya guardado).
- **Esperado:**
  - Aviso «N modelos disponibles» y la lista «Modelos disponibles» se rellena con los del proveedor.
  - Tras sincronizar, aviso «Modelos sincronizados desde el proveedor».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-006 · Descubrir modelos con una clave inválida
- **Ruta:** `/settings/ai-hub` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** formulario de proveedor abierto.
- **Pasos:**
  1. Escribir una clave de API incorrecta.
  2. Pulsar «Descubrir modelos con esta clave».
- **Esperado:**
  - Aviso de error «No se pudieron obtener los modelos» (o el motivo legible del proveedor).
  - La lista de modelos no cambia y la pantalla sigue usable.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-007 · Probar la conexión sin guardar y probar un proveedor guardado
- **Ruta:** `/settings/ai-hub` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** un proveedor con clave válida.
- **Pasos:**
  1. En el formulario pulsar «Probar sin guardar».
  2. Cerrar y, en la lista, pulsar «Probar» sobre el proveedor guardado; en el cuadro pulsar «Probar conexión».
- **Esperado:**
  - Aviso «Responde (N ms, modelo)».
  - El cuadro «Probando proveedor» muestra «Prueba exitosa», la «Respuesta» y «Latencia / Modelo».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-008 · Prueba de conexión fallida
- **Ruta:** `/settings/ai-hub` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** proveedor guardado con una clave revocada o una URL base inexistente (Ollama apagado).
- **Pasos:**
  1. Pulsar «Probar» sobre el proveedor y luego «Probar conexión».
- **Esperado:**
  - Aparece «Prueba fallida» con el motivo en castellano; no se ve ningún texto técnico ni identificador.
  - El proveedor puede pasar a estado «Error».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-009 · Proveedor por defecto y orden de respaldo
- **Ruta:** `/settings/ai-hub` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** al menos dos proveedores activos.
- **Pasos:**
  1. En el segundo proveedor pulsar «Establecer como predeterminado».
  2. Editar el primero y poner «Orden de respaldo» = 1; guardar con «Guardar cambios».
  3. Ir a NexusAgent y lanzar una instrucción de lectura (ver UAT-IA-019).
- **Esperado:**
  - El segundo muestra la marca «Por defecto» / «Activo por defecto»; el primero deja de tenerla.
  - La ayuda del campo dice «Si el proveedor elegido falla, se prueban los demás de menor a mayor».
  - NexusAgent usa el proveedor por defecto («Usando: …»).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-010 · Asignar proveedor y modelo por función
- **Ruta:** `/settings/ai-hub` (pestaña «Por función») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** dos proveedores activos.
- **Pasos:**
  1. Abrir «Por función».
  2. Para una función (por ejemplo «Resumen de documentos») elegir el segundo proveedor y un modelo de la lista «Modelo para …».
  3. Dejar otra función en «Por defecto».
- **Esperado:**
  - Aviso «Guardado» en cada cambio.
  - La ayuda indica que sin elegir la función usa el proveedor por defecto y que, si el elegido falla, se usa el de respaldo.
  - Queda auditado el cambio.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-011 · Diagnóstico y sincronización de todos los proveedores
- **Ruta:** `/settings/ai-hub` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** al menos un proveedor válido y uno con clave mala.
- **Pasos:**
  1. Pulsar «Diagnóstico».
  2. Pulsar «Sincronizar todos los modelos».
- **Esperado:**
  - Aviso «Diagnóstico: N/M operativos» (parcial) y, si todo va bien, «Diagnóstico correcto: M proveedor(es) operativos».
  - La sincronización muestra «Sincronización parcial: X/Y proveedores actualizados» o «Modelos sincronizados en N proveedor(es)».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-012 · Editar y eliminar un proveedor
- **Ruta:** `/settings/ai-hub` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** un proveedor de pruebas.
- **Pasos:**
  1. Pulsar «Editar», cambiar el nombre, dejar la clave en blanco («Deja en blanco para mantener la clave actual») y «Guardar cambios».
  2. Comprobar que el proveedor sigue funcionando con «Probar».
  3. Pulsar «Eliminar» y confirmar.
  4. Abrir la auditoría y buscar los dos cambios.
- **Esperado:**
  - Tras editar sin tocar la clave, la prueba sigue siendo correcta.
  - El proveedor desaparece de la lista al eliminarlo.
  - La cadena de auditoría muestra el cambio y la baja con el usuario `admin` y la hora; no aparece la clave.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-013 · Acceso denegado a Proveedores de IA para quien no administra
- **Ruta:** `/settings/ai-hub` · **Rol:** employee (luis.vega) y pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** sesiones de `luis.vega` y `ana.torres`.
- **Pasos:**
  1. Abrir Configuración y buscar «Proveedores de IA».
  2. Escribir en la barra de direcciones `/settings/ai-hub`.
- **Esperado:**
  - La sección no aparece en el listado y la ruta directa muestra el aviso de acceso denegado o redirige al inicio; nunca muestra proveedores ni costes.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-014 · Tope de gasto diario de IA alcanzado
- **Ruta:** `/settings/ai-hub` y `/nexus-agent` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** tope diario de IA muy bajo en Configuración → Sistema → Config. dinámica (grupo «IA») y gasto ya superado.
- **Pasos:**
  1. Abrir Proveedores de IA y leer el texto de gasto.
  2. En NexusAgent lanzar una instrucción.
- **Esperado:**
  - Se lee «tope alcanzado: la IA está cortada hasta las 00:00 UTC».
  - NexusAgent no ejecuta la IA y informa con un mensaje legible (sin código técnico).
- **Resultado:** ☐ OK ☐ KO — notas:

## Gobierno de IA por módulo y políticas

### UAT-IA-015 · Activar y desactivar un módulo de IA
- **Ruta:** `/settings/ai-governance` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir Configuración → IA e idiomas → «Gobierno de IA por módulo».
  2. Localizar «Agente (NexusAgent)» y desactivarlo.
  3. Entrar en NexusAgent con `admin` y lanzar una instrucción.
  4. Volver y reactivar el módulo.
- **Esperado:**
  - Con el módulo apagado, NexusAgent informa de que el módulo no está activo (mensaje legible) y no ejecuta nada.
  - Al reactivarlo vuelve a funcionar.
  - Ambos cambios quedan en la auditoría y en el registro de llamadas de IA.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-016 · Registro de llamadas de IA
- **Ruta:** `/settings/ai-governance` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** al menos una llamada de IA hecha hoy.
- **Pasos:**
  1. Abrir el registro de llamadas del gobierno de IA.
- **Esperado:**
  - Se listan las llamadas con módulo (nombre en castellano como «Asistente (NexusAssist) y editor en línea», nunca la clave técnica), fecha, resultado y coste.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-017 · Pestaña Gobierno: políticas de seguridad de la IA
- **Ruta:** `/settings/ai-hub` (pestaña «Gobierno») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Abrir la pestaña «Gobierno».
  2. Mirar los KPI «Evaluaciones», «Bloqueadas», «Anonimizadas» y «PII detectado».
  3. Mirar la lista «Políticas configuradas» y el «Registro de auditoría · últimas 50 evaluaciones».
- **Esperado:**
  - Sin políticas aparece «Sin políticas activas» con «Nueva política» para crear la primera (UAT-IA-082).
  - Con políticas, cada una muestra «Ámbito» (Petición, Respuesta, Petición y respuesta), «Acción» (Bloquear, Anonimizar, Avisar, Solo registrar) y «Roles».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-018 · Observabilidad de modelos predictivos: solo administradores
- **Ruta:** `/settings/ai-hub` (pestaña «Observabilidad») · **Rol:** admin y pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** sesiones de `admin` y de `ana.torres`.
- **Pasos:**
  1. Con `admin`, abrir «Observabilidad» y leer «Puntuación de salud», estado global y motores (Prophet, Isolation Forest, LightGBM o sus respaldos).
  2. Pulsar «Forzar reentrenamiento» y esperar.
  3. Repetir con `ana.torres` (si llega a la pantalla).
- **Esperado:**
  - `admin` ve los datos y, tras reentrenar, aviso «Ciclo de reentrenamiento completado».
  - Quien no es administrador ve «Solo los administradores pueden ver el estado de los modelos predictivos.».
- **Resultado:** ☐ OK ☐ KO — notas:

## NexusAgent

### UAT-IA-019 · Ejecutar una instrucción de lectura
- **Ruta:** `/nexus-agent` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** al menos un proveedor activo (UAT-IA-003) y el módulo NexusAgent activo.
- **Pasos:**
  1. Abrir NexusAgent desde el grupo «IA y automatización».
  2. Pulsar uno de los «Ejemplos» («Muéstrame un resumen del estado de todos los proyectos activos»); debe rellenar el campo «Instrucción».
  3. Comprobar que «Permitir que cree o cambie datos» está sin marcar.
  4. Pulsar «Ejecutar agente» (o Ctrl + Intro).
- **Esperado:**
  - Aparece «Agente ejecutando en tiempo real…» con la respuesta en directo.
  - Termina con «Resultado» y «Pasos ejecutados (N)» mostrando las herramientas usadas con nombres en castellano («Estado completo de un proyecto», etc.).
  - La ejecución aparece en «Historial de ejecuciones» con estado «Completado» y «Usando: <proveedor>» se ve en la cabecera.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-020 · Instrucción vacía
- **Ruta:** `/nexus-agent` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** pantalla abierta.
- **Pasos:**
  1. Dejar «Instrucción» vacía y pulsar «Ejecutar agente».
- **Esperado:**
  - El botón no lanza nada (deshabilitado) o aparece un aviso de validación; no se crea ninguna ejecución nueva en el historial.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-021 · Sin proveedor de IA configurado
- **Ruta:** `/nexus-agent` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** empresa sin proveedor (UAT-IA-002).
- **Pasos:**
  1. Abrir NexusAgent.
  2. Escribir una instrucción y pulsar «Ejecutar agente».
- **Esperado:**
  - La pantalla indica «Configura proveedores en IA y conectores» (o «lo configura el administrador del sistema» si no se tiene permiso).
  - La respuesta es un texto legible: «Sin proveedor IA configurado» con la instrucción recibida; no hay error 500 ni traza técnica.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-022 · Escritura que exige aprobación humana
- **Ruta:** `/nexus-agent` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** proveedor activo; existe al menos un proyecto activo.
- **Pasos:**
  1. Marcar «Permitir que cree o cambie datos».
  2. Escribir «Crea una tarea "Revisión QA final" en el primer proyecto activo con prioridad alta» y pulsar «Ejecutar agente».
  3. Cuando aparezca el cuadro «Pendientes de tu aprobación», leer «Escritura pendiente» y «Datos que se enviarán».
  4. Pulsar «Aprobar y ejecutar» y confirmar «¿Ejecutar esta acción del agente con tus permisos?».
- **Esperado:**
  - Antes de aprobar no existe la tarea en el proyecto.
  - Tras aprobar sale «Paso aprobado y ejecutado» y la tarea aparece en el proyecto con ese título y prioridad alta.
  - Queda una entrada de auditoría con el paso aprobado, el usuario `admin` y los datos exactos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-023 · Rechazar una escritura del agente
- **Ruta:** `/nexus-agent` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** una escritura pendiente de aprobación (UAT-IA-022 hasta el paso 3).
- **Pasos:**
  1. Pulsar «Rechazar».
  2. Revisar el proyecto.
- **Esperado:**
  - Aviso «Paso rechazado: no se ha ejecutado» y estado «Rechazado».
  - No se ha creado ninguna tarea. Queda auditado el rechazo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-024 · Sin permiso de escritura, el agente no escribe
- **Ruta:** `/nexus-agent` · **Rol:** admin · **Tipo:** seguridad
- **Precondición:** proveedor activo.
- **Pasos:**
  1. Dejar «Permitir que cree o cambie datos» desmarcado.
  2. Pedir «Crea una tarea "Prueba sin permiso" en el primer proyecto activo».
- **Esperado:**
  - El agente explica que solo puede leer o propone el plan, y no crea la tarea.
  - No aparece ninguna petición de aprobación de escritura.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-025 · Historial de ejecuciones y detalle
- **Ruta:** `/nexus-agent` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** varias ejecuciones hechas.
- **Pasos:**
  1. Mirar «Historial de ejecuciones»; pulsar «Ver todas» si hay más.
  2. Abrir una ejecución antigua.
- **Esperado:**
  - Cada fila muestra la instrucción, el estado («Completado», «Error», «Pendiente de aprobación», «En cola»…) y el número de pasos («N pasos»).
  - El detalle enseña los pasos ejecutados y el resultado; sin identificadores.
  - Sin ejecuciones: «Sin ejecuciones recientes» y «Ejecuta una instrucción para verla aquí».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-026 · Error del proveedor durante la ejecución
- **Ruta:** `/nexus-agent` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** proveedor por defecto con clave revocada y sin respaldo válido.
- **Pasos:**
  1. Lanzar una instrucción de lectura.
- **Esperado:**
  - Aparece un mensaje legible del tipo «Error en el agente» o «Error al ejecutar el agente», nunca la clave ni una traza.
  - La ejecución queda en el historial con estado «Error».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-027 · Acceso a NexusAgent por rol
- **Ruta:** `/nexus-agent` · **Rol:** employee (luis.vega), pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** sesiones de ambos.
- **Pasos:**
  1. Con `luis.vega`, mirar el menú y abrir `/nexus-agent` por dirección.
  2. Con `ana.torres`, abrir NexusAgent y lanzar una instrucción de lectura.
- **Esperado:**
  - `luis.vega` no ve el grupo «IA y automatización» (o NexusAgent) y la ruta directa deniega el acceso.
  - `ana.torres` (pm) sí entra y puede lanzarla; sus lecturas respetan su visibilidad de proyectos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-028 · Textos de NexusAgent en tres idiomas
- **Ruta:** `/nexus-agent` · **Rol:** admin · **Tipo:** i18n
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Cambiar el idioma del operador a inglés y luego a chino desde el perfil.
  2. Abrir NexusAgent cada vez.
- **Esperado:**
  - Título, ejemplos, botones («Ejecutar agente»), estados y lista de herramientas salen traducidos; no queda ninguna clave sin traducir.
- **Resultado:** ☐ OK ☐ KO — notas:

## NexusOracle

### UAT-IA-029 · Ejecutar el análisis y ver las predicciones
- **Ruta:** `/oracle` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** datos de la demo cargados.
- **Pasos:**
  1. Abrir NexusOracle.
  2. Pulsar «Ejecutar análisis».
  3. Esperar a que pase de «Analizando...» a «alertas generadas».
- **Esperado:**
  - Se ven los totales «Total», «Crítico», «Alto», «Medio» y «Reconocidas».
  - Cada predicción muestra su tipo («Retraso en proyecto», «Incumplimiento SLA», «Riesgo de agotamiento», «Exceso de presupuesto», «Anomalía detectada», «Falta de recursos», «Riesgo de calidad»), la entidad (Proyecto, Ticket, Persona con su nombre, no su id), el «% prob.» y la «Acción recomendada».
  - El método se indica como «reglas de negocio».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-030 · Filtrar y reconocer una predicción
- **Ruta:** `/oracle` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** predicciones generadas.
- **Pasos:**
  1. Elegir un filtro de severidad o tipo; comprobar «Todos (N)».
  2. Pulsar «Reconocer» en una predicción.
  3. Revisar el contador «Reconocidas».
- **Esperado:**
  - La lista se acota al filtro; si nada coincide, «No hay predicciones con este filtro».
  - La predicción pasa a reconocida y el contador sube en uno.
  - Queda registrado quién la reconoció.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-031 · NexusOracle sin predicciones todavía
- **Ruta:** `/oracle` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** empresa nueva sin análisis ejecutados.
- **Pasos:**
  1. Abrir `/oracle`.
- **Esperado:**
  - Texto «Ejecuta el análisis para detectar riesgos con IA» y «Sin predicciones disponibles»; ningún error.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-032 · NexusOracle con datos insuficientes o sin proveedor
- **Ruta:** `/oracle` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** empresa sin proveedor de IA y con muy pocos datos.
- **Pasos:**
  1. Pulsar «Ejecutar análisis».
- **Esperado:**
  - El análisis funciona porque usa reglas de negocio (no depende del proveedor); si no hay datos devuelve cero alertas con un resultado «Análisis completado» sin error.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-033 · Acceso a NexusOracle por rol
- **Ruta:** `/oracle` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** sesión de `luis.vega`.
- **Pasos:**
  1. Abrir `/oracle` por dirección.
- **Esperado:**
  - Acceso denegado o redirección; no se ven predicciones.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-034 · NexusOracle en móvil y tema oscuro
- **Ruta:** `/oracle` · **Rol:** admin · **Tipo:** i18n
- **Precondición:** predicciones generadas.
- **Pasos:**
  1. Cambiar a tema oscuro y reducir la ventana a ancho de móvil.
- **Esperado:**
  - Los totales y tarjetas se reordenan sin cortarse ni solaparse y los colores de severidad se distinguen.
- **Resultado:** ☐ OK ☐ KO — notas:

## Asignación por IA

### UAT-IA-035 · Ver las pestañas y el estado del motor
- **Ruta:** `/semantic-engine` · **Rol:** hr (rrhh@example.com) · **Tipo:** funcional
- **Precondición:** sesión de `rrhh@example.com`.
- **Pasos:**
  1. Abrir «Asignación por IA».
  2. Revisar las pestañas «Perfiles», «Probar» y «Estadísticas».
- **Esperado:**
  - Se ve «Motor:» y «Método activo:» con el modo y la vectorización en uso.
  - Si el método real difiere del configurado aparece «Se está usando en realidad:».
  - El modo no se cambia aquí: está en Ajustes › Asignación por IA (UAT-IA-040).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-036 · Generar perfiles automáticamente
- **Ruta:** `/semantic-engine` (pestaña «Perfiles») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** personas con historial de tareas y tickets en la demo.
- **Pasos:**
  1. Pulsar «Generar perfiles automáticamente».
  2. Esperar («Generando perfiles… Ns»).
  3. Pulsar «Reconstruir vectores».
- **Esperado:**
  - Aviso «N creados, M actualizados» y luego «N vectores reconstruidos».
  - La tabla muestra personas por su nombre, con «Vector listo» o «Sin vector» y el recuento de tareas y tickets.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-037 · Crear y editar un perfil a mano
- **Ruta:** `/semantic-engine` (pestaña «Perfiles») · **Rol:** hr (rrhh@example.com) · **Tipo:** auditoría
- **Precondición:** una persona sin perfil.
- **Pasos:**
  1. Pulsar «Editar» en la persona.
  2. Escribir un «Texto del perfil» con sus capacidades y fijar «Carga máxima simultánea (tickets/tareas)».
  3. Pulsar «Guardar perfil».
  4. Comprobar en la auditoría.
- **Esperado:**
  - El perfil queda guardado y aparece en la lista.
  - Hay una entrada de auditoría con el usuario de RRHH.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-038 · Perfil sin texto
- **Ruta:** `/semantic-engine` · **Rol:** hr · **Tipo:** negativo
- **Precondición:** formulario de perfil abierto.
- **Pasos:**
  1. Dejar «Texto del perfil *» vacío y pulsar «Guardar perfil».
- **Esperado:**
  - Se impide guardar y se marca el campo obligatorio; no se crea el perfil.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-039 · Probar una asignación (sugerir)
- **Ruta:** `/semantic-engine` (pestaña «Probar») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** perfiles generados.
- **Pasos:**
  1. En «Probar asignación» elegir «Tarea» o «Ticket».
  2. Rellenar «Título» (ejemplo «Implementar endpoint de autenticación JWT») y, si se quiere, la descripción.
  3. Pulsar «Sugerir asignación».
- **Esperado:**
  - Se muestra «Asignación sugerida» con la persona, la «Confianza» y «Mejores candidatos».
  - Si ninguna persona encaja aparece «Sin candidato» o «Revisar manualmente».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-040 · Cambiar el modo del motor
- **Ruta:** `/settings/ia-asignacion` · **Rol:** hr (rrhh@example.com) · **Tipo:** auditoría
- **Precondición:** sesión de RRHH.
- **Pasos:**
  1. En Ajustes abrir la asignación por IA y en «Modo del motor» elegir «Solo reglas» y guardar.
  2. Repetir UAT-IA-039.
  3. Volver a «Híbrido».
- **Esperado:**
  - Aviso «Configuración del motor actualizada».
  - En «Solo reglas» la sugerencia no llama a ningún proveedor de IA (funciona sin proveedor).
  - Los cambios quedan en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-041 · Modo «Solo LLM» sin proveedor configurado
- **Ruta:** `/semantic-engine` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** empresa sin proveedor de IA.
- **Pasos:**
  1. Elegir el modo «Solo LLM» y guardar.
  2. Pulsar «Sugerir asignación» en la pestaña «Probar».
- **Esperado:**
  - La descripción del modo remite al proveedor «configurado en IA & Conectores».
  - La sugerencia falla con un mensaje legible o cae a «Sin candidato»; no hay error técnico visible.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-042 · Método de vectorización
- **Ruta:** `/semantic-engine` (pestaña «Configuración») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. En «Método de vectorización» elegir «TF-IDF (ligero)» y guardar; luego «Transformer (Hugging Face)» con un «Modelo Hugging Face».
  2. Pulsar «Reconstruir vectores».
- **Esperado:**
  - «TF-IDF» funciona sin descargas. Si «Transformer» no está disponible se indica «No disponible» y se usa el método efectivo con el aviso «Se está usando en realidad:».
  - «Modelo efectivo:» muestra el modelo en uso.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-043 · Umbrales y auto-asignación
- **Ruta:** `/semantic-engine` (pestaña «Configuración») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** sesión `admin`.
- **Pasos:**
  1. Ajustar «Tareas (mín. para auto-asignar)», «Tickets (mín. para auto-asignar)», «Caché de expertos (similitud mínima)» y «Peso balanceo de carga (0-1)».
  2. Activar «Auto-asignar tareas (sin confirmación)» y guardar.
  3. Probar un valor fuera de rango (por ejemplo 2 en el peso).
- **Esperado:**
  - Los valores válidos se guardan con aviso.
  - El fuera de rango se rechaza con un mensaje; no se guarda.
  - El texto explica que la auto-asignación está desactivada por defecto.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-044 · Estadísticas del motor
- **Ruta:** `/semantic-engine` (pestaña «Estadísticas») · **Rol:** admin · **Tipo:** funcional
- **Precondición:** sugerencias previas.
- **Pasos:**
  1. Abrir «Estadísticas».
- **Esperado:**
  - KPI «Sugerencias», «Aceptadas», «Rechazadas», «Perfiles», «Precisión» y «Tasa de aceptación», más «Distribución de sugerencias» y «Resolución por modo».
  - Sin datos: «Sin datos todavía. Procesa algunas tareas o tickets para obtener métricas.».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-045 · Acceso a Asignación por IA y a su configuración por rol
- **Ruta:** `/semantic-engine` · **Rol:** pm (ana.torres), employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** sesiones de ambos.
- **Pasos:**
  1. Con `ana.torres` abrir la pantalla y comprobar la pestaña «Configuración».
  2. Intentar guardar un cambio de modo.
  3. Con `luis.vega` abrir la ruta por dirección.
- **Esperado:**
  - `ana.torres` ve sugerencias y estadísticas, pero no puede cambiar la configuración ni los perfiles (solo admin y RRHH).
  - `luis.vega` no accede.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-046 · Aceptar o corregir una sugerencia en un ticket
- **Ruta:** `/semantic-engine` · **Rol:** hr · **Tipo:** auditoría
- **Precondición:** sugerencias pendientes de revisar.
- **Pasos:**
  1. Revisar una sugerencia pendiente y aceptarla; en otra, corregir a otra persona.
  2. Mirar «Correcciones de expertos» en estadísticas.
- **Esperado:**
  - «Aceptadas» y «Correcciones manuales» suben según lo hecho.
  - La decisión queda registrada con el usuario.
- **Resultado:** ☐ OK ☐ KO — notas:

## Automatizaciones

### UAT-IA-047 · Ver reglas, estadísticas y filtros
- **Ruta:** `/automations` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** reglas de la demo.
- **Pasos:**
  1. Abrir Automatizaciones y mirar «Reglas activas», «Reglas pausadas», «Total de ejecuciones» y «Total de reglas».
  2. Filtrar por «Activas», «Pausadas» y «Todas»; buscar por nombre.
- **Esperado:**
  - Los totales cuadran con la lista y el filtro las acota; sin coincidencias: «Sin reglas».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-048 · Crear una regla SI … ENTONCES
- **Ruta:** `/automations` · **Rol:** pm (ana.torres) · **Tipo:** auditoría
- **Precondición:** sesión `ana.torres`.
- **Pasos:**
  1. Pulsar «Nueva regla».
  2. Rellenar «Nombre de la regla» y elegir un «Disparador» (por ejemplo «Factura enviada»).
  3. En «SI» pulsar «Añadir condición» y completar campo, operador y valor; en «Cómo se combinan» elegir «Se cumplen todas».
  4. En «ENTONCES» pulsar «Añadir acción» y elegir «Notificar usuario» con la persona por correo.
  5. Pulsar «Crear regla».
- **Esperado:**
  - La regla aparece activa en la lista.
  - Queda una entrada de auditoría con la creación y el usuario.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-049 · Regla sin nombre o sin acción
- **Ruta:** `/automations` · **Rol:** pm · **Tipo:** negativo
- **Precondición:** formulario de nueva regla abierto.
- **Pasos:**
  1. Dejar el nombre vacío y pulsar «Crear regla».
  2. Poner nombre pero ninguna acción y pulsar de nuevo.
- **Esperado:**
  - Se muestra un error de validación en castellano y no se crea la regla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-050 · Probar una regla sin ejecutarla
- **Ruta:** `/automations` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** una regla existente.
- **Pasos:**
  1. En la regla pulsar «Probar».
  2. Leer «Resultado de la prueba».
- **Esperado:**
  - Aparece «Simulación de la regla» con las «Acciones que ejecutaría» y sin que se ejecute nada real (no cambia ningún dato ni se envía ningún correo).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-051 · Pausar y activar una regla
- **Ruta:** `/automations` · **Rol:** pm · **Tipo:** auditoría
- **Precondición:** una regla activa.
- **Pasos:**
  1. Pulsar «Pausar» y comprobar el estado «Pausado».
  2. Pulsar «Activar».
  3. Revisar la auditoría.
- **Esperado:**
  - El estado cambia y las estadísticas de activas/pausadas se actualizan.
  - Ambos cambios quedan en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-052 · Historial de ejecuciones de una regla (evento real)
- **Ruta:** `/automations` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** regla activa cuyo disparador pueda provocarse (por ejemplo, cambio de prioridad de un ticket).
- **Pasos:**
  1. Provocar el evento del disparador desde su pantalla.
  2. Esperar un minuto (las reglas de eventos las procesa el trabajo de fondo cada minuto).
  3. En la regla abrir «Ejecuciones».
- **Esperado:**
  - Aparece una ejecución con «Fecha», «Estado» («Éxito» o «Error») y «Resultado», y «Última ejecución» se actualiza.
  - Si la acción falla se ve «Error» con el motivo legible.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-053 · Regla programada con expresión de calendario
- **Ruta:** `/automations` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** sesión `ana.torres`.
- **Pasos:**
  1. Crear una regla con disparador «Programada (calendario)».
  2. En «Plantilla» elegir «Cada hora» y mirar «Próxima ejecución».
  3. Probar una expresión de cinco campos inválida.
- **Esperado:**
  - Con la plantilla se muestra la próxima ejecución en la zona horaria de la empresa.
  - La expresión inválida se rechaza con un mensaje; no se guarda.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-054 · Plantillas de automatización
- **Ruta:** `/automations` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** sesión `ana.torres`.
- **Pasos:**
  1. Pulsar «Ver plantillas».
  2. En una plantilla pulsar «Usar plantilla».
- **Esperado:**
  - Se abre «Nueva regla» con los campos precargados; al guardar queda como regla propia.
  - Sin plantillas: «No hay plantillas disponibles.».
  - Las condiciones se leen con palabras («Presupuesto consumido (%)»); ningún campo ni valor sale con su clave o id.
  - Con el campo «Proyecto», «Persona» o «Responsable», el valor se elige de una lista.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-055 · Regla de ámbito global
- **Ruta:** `/automations` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** sesión `ana.torres`.
- **Pasos:**
  1. Crear una regla y, en «Proyecto», elegir un proyecto concreto; crear otra con la opción de ámbito global.
- **Esperado:**
  - La regla de proyecto muestra su proyecto por nombre; la global lleva la etiqueta «Global». Ningún identificador visible.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-056 · Eliminar una regla
- **Ruta:** `/automations` · **Rol:** pm · **Tipo:** auditoría
- **Precondición:** una regla de pruebas.
- **Pasos:**
  1. Eliminar la regla y confirmar.
  2. Revisar la auditoría.
- **Esperado:**
  - La regla desaparece de la lista y deja de dispararse.
  - La baja consta en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-057 · Pestaña «Flujos de trabajo»
- **Ruta:** `/automations` (pestaña «Flujos de trabajo») · **Rol:** pm · **Tipo:** funcional
- **Precondición:** sesión `ana.torres`.
- **Pasos:**
  1. Abrir «Flujos de trabajo».
  2. Pulsar «Nuevo flujo de trabajo», escribir un «Nombre del flujo de trabajo», pulsar «Añadir paso» dos veces (por ejemplo «Enviar email» y «Cambiar estado de tarea») y «Crear flujo de trabajo».
  3. Pulsar «Activar», luego «Pausar».
- **Esperado:**
  - El flujo se crea en «Borrador», pasa a «Activo» y luego «Pausado».
  - Sin flujos: «Sin flujos de trabajo».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-058 · Eliminar un flujo de trabajo
- **Ruta:** `/automations` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** un flujo de pruebas.
- **Pasos:**
  1. Pulsar «Eliminar» en el flujo.
  2. Confirmar «¿Eliminar este flujo de trabajo?».
- **Esperado:**
  - El flujo desaparece. Queda auditado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-059 · Acciones de integración sin credenciales
- **Ruta:** `/automations` · **Rol:** pm · **Tipo:** negativo
- **Precondición:** empresa sin credenciales de Slack, Teams ni Jira.
- **Pasos:**
  1. Crear una regla con la acción «Enviar mensaje a Slack» y probarla; provocar el evento.
- **Esperado:**
  - La prueba funciona (simula); la ejecución real queda en «Error» con un motivo legible del tipo «falta la credencial», sin trazas.
  - La regla no se rompe ni se desactiva sola.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-060 · Acceso a Automatizaciones por rol
- **Ruta:** `/automations` · **Rol:** employee (luis.vega), team_lead, hr · **Tipo:** seguridad
- **Precondición:** sesión de `luis.vega`.
- **Pasos:**
  1. Abrir `/automations` por dirección con `luis.vega`.
  2. Con un `team_lead` y con una persona de RR. HH., buscar «Automatizaciones» en el menú y abrir la pantalla.
- **Esperado:**
  - `luis.vega` no la ve en el menú y, por dirección, llega a la página de acceso denegado.
  - El `team_lead` y RR. HH. la ven en el menú y gestionan reglas (dirección y jefes de proyecto, igual); el ámbito general se llama «Global (todos los proyectos)». No pueden ejecutar el barrido periódico, que es solo de dirección.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-061 · Ejecutar el barrido de fechas y umbrales (solo dirección)
- **Ruta:** `/automations` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** regla programada o por umbral activa.
- **Pasos:**
  1. Con `admin` lanzar el barrido periódico desde la pantalla (o esperar al trabajo de fondo de cada 15 minutos).
  2. Revisar las ejecuciones de la regla.
- **Esperado:**
  - Las reglas cuyo momento ha llegado muestran una ejecución nueva; las demás no cambian.
- **Resultado:** ☐ OK ☐ KO — notas:

## BPM — Procesos de negocio

### UAT-IA-062 · Catálogo de procesos
- **Ruta:** `/bpm` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** procesos del sistema sembrados.
- **Pasos:**
  1. Abrir «BPM Procesos».
  2. Leer el subtítulo («N procesos · M del sistema · K personalizados»).
  3. Filtrar por categoría («Gestión de Proyectos», «Finanzas y Facturación», «RRHH y Recursos», «Service Desk / ITSM», «CRM y Ventas», «Administración») y buscar un proceso.
- **Esperado:**
  - Se ven los procesos con responsable, SLA en días hábiles y número de pasos.
  - Sin resultados: «Sin resultados para "…"» y «Prueba con otro término de búsqueda.».
  - `luis.vega` puede ver y usar, pero no ve «Nuevo proceso».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-063 · Ver el diagrama BPMN de un proceso
- **Ruta:** `/bpm` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** proceso del catálogo.
- **Pasos:**
  1. Abrir un proceso y pulsar «Ver diagrama BPMN».
  2. Pulsar «Volver».
- **Esperado:**
  - El diagrama se muestra en solo lectura con «Diagrama del catálogo» como nota de versión; sin ids visibles.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-064 · Crear un proceso personalizado y diseñarlo
- **Ruta:** `/bpm` · **Rol:** pm (ana.torres) · **Tipo:** auditoría
- **Precondición:** sesión `ana.torres`.
- **Pasos:**
  1. Pulsar «Nuevo proceso».
  2. Escribir «Nombre del proceso *» («Gestión de proveedores de prueba»), elegir categoría, responsable y SLA.
  3. Pulsar «Crear y diseñar».
  4. En el editor añadir una actividad desde la paleta y pulsar «Guardar diseño».
- **Esperado:**
  - Aviso «Proceso creado» y luego «Diseño guardado».
  - El proceso aparece con la etiqueta «Personalizado».
  - Queda una entrada de auditoría con la creación y la versión.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-065 · Crear un proceso sin nombre
- **Ruta:** `/bpm` · **Rol:** pm · **Tipo:** negativo
- **Precondición:** formulario «Nuevo proceso personalizado».
- **Pasos:**
  1. Dejar el nombre vacío y pulsar «Crear y diseñar».
- **Esperado:**
  - Error «El nombre es obligatorio» (o equivalente) y no se crea nada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-066 · Diagrama no ejecutable
- **Ruta:** `/bpm` · **Rol:** pm · **Tipo:** negativo
- **Precondición:** proceso personalizado en edición.
- **Pasos:**
  1. Quitar el evento de inicio o dejar una actividad sin salida y pulsar «Guardar diseño».
  2. Pulsar «Iniciar».
- **Esperado:**
  - El diseño se guarda con el aviso «Diseño guardado, pero así no se puede iniciar: pulsa Iniciar para ver por qué.».
  - Al iniciar aparece «El diagrama no se puede ejecutar» y la lista «Corrige esto en el editor y vuelve a guardar:» con problemas como «El diagrama no tiene evento de inicio» o «… no tiene salida».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-067 · Versiones: guardar, publicar y volver a la vigente
- **Ruta:** `/bpm` · **Rol:** pm · **Tipo:** auditoría
- **Precondición:** proceso personalizado con dos versiones guardadas.
- **Pasos:**
  1. Abrir «Versiones».
  2. Pulsar «Publicar» en la primera.
  3. Abrir la segunda (aparece «Viendo la versión 2 (solo lectura)») y pulsar «Volver a la vigente».
- **Esperado:**
  - Aviso «Versión 1 publicada» y el texto «Las instancias nuevas ejecutan la versión publicada (v1).».
  - Sin versión publicada se lee «Ninguna versión publicada: las instancias nuevas ejecutan la última guardada.».
  - La publicación queda auditada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-068 · Iniciar una instancia con variables
- **Ruta:** `/bpm` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** proceso ejecutable publicado con una compuerta que lee la variable `importe`.
- **Pasos:**
  1. Abrir el proceso, ir a «Ejecución» e «Iniciar».
  2. En «Variables» escribir «importe=500».
  3. Confirmar.
- **Esperado:**
  - Aviso «Instancia iniciada» y la instancia aparece en «Instancias» en estado «En curso», con «Proceso», «Paso» y «Cuándo».
  - La compuerta toma el camino acorde con el importe. Quien solo usa procesos (`luis.vega`) no puede iniciarla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-069 · Completar un paso desde «Mi bandeja»
- **Ruta:** `/bpm` · **Rol:** employee (luis.vega) · **Tipo:** auditoría
- **Precondición:** instancia con un paso de usuario asignado al rol Empleado.
- **Pasos:**
  1. Abrir «Mi bandeja».
  2. Pulsar «Completar» en el paso; si hay compuerta, elegir salida en «Elige cómo sigue el proceso».
  3. Confirmar.
- **Esperado:**
  - Aviso «Paso completado» y la instancia avanza o termina en «Completada».
  - Sin pasos: «Nada pendiente» con «Aquí llegan las tareas de los procesos en marcha que te tocan.».
  - El paso queda en el historial de la instancia con el usuario y la hora.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-070 · Paso de otro rol: no aparece ni se puede completar
- **Ruta:** `/bpm` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** instancia con un paso asignado al rol «Dirección».
- **Pasos:**
  1. Con `luis.vega` abrir «Mi bandeja».
  2. Con `admin` comprobar que el paso sí está.
- **Esperado:**
  - El paso de Dirección no aparece en la bandeja de `luis.vega`; sí en la de `admin`.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-071 · Cancelar una instancia
- **Ruta:** `/bpm` · **Rol:** pm (ana.torres) · **Tipo:** auditoría
- **Precondición:** instancia en curso.
- **Pasos:**
  1. Abrir la instancia y pulsar «Cancelar instancia».
  2. Confirmar «¿Cancelar esta instancia? Sus pasos pendientes se cancelan y no se puede deshacer.».
- **Esperado:**
  - Estado «Cancelada» y sus pasos pendientes desaparecen de las bandejas.
  - La cancelación queda auditada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-072 · Temporizador y paso automático en incidente
- **Ruta:** `/bpm` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** proceso con un temporizador de unos minutos y una tarea de servicio que pueda fallar.
- **Pasos:**
  1. Iniciar la instancia y esperar un minuto tras vencer el temporizador (lo despierta el reloj de flujos).
  2. Provocar el fallo de la acción automática (por ejemplo «Crear ticket» sin proyecto) y reintentar el paso.
- **Esperado:**
  - Tras el vencimiento la instancia avanza sola.
  - El fallo deja el paso en incidente con un mensaje legible y el reintento lo reanuda si se ha arreglado la causa.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-073 · Archivar y reactivar un proceso
- **Ruta:** `/bpm` · **Rol:** pm · **Tipo:** auditoría
- **Precondición:** proceso personalizado.
- **Pasos:**
  1. Pulsar «Archivar» y probar «Iniciar».
  2. Pulsar «Reactivar».
- **Esperado:**
  - Estado «Archivado» con el aviso «Proceso archivado: no admite instancias nuevas»; después «Proceso reactivado».
  - Ambos cambios quedan auditados.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-074 · Eliminar un proceso personalizado
- **Ruta:** `/bpm` · **Rol:** pm · **Tipo:** auditoría
- **Precondición:** proceso personalizado con alguna instancia.
- **Pasos:**
  1. Pulsar «Eliminar» y confirmar «¿Eliminar el proceso «…»? Las instancias ya iniciadas se conservan.».
- **Esperado:**
  - Aviso «Proceso eliminado»; las instancias previas siguen visibles. Los procesos del sistema no se pueden eliminar.
  - Queda auditado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-075 · Exportar el diagrama BPMN
- **Ruta:** `/bpm` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** proceso con diseño.
- **Pasos:**
  1. Pulsar «Exportar BPMN».
- **Esperado:**
  - Se descarga un fichero BPMN con el nombre del proceso. Si el editor no puede leerlo aparece «No se pudo leer el diagrama del editor».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-076 · Crear, editar y eliminar procesos: denegado a empleados
- **Ruta:** `/bpm` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** sesión de `luis.vega`.
- **Pasos:**
  1. Buscar los botones «Nuevo proceso», «Editar», «Archivar» y «Eliminar».
  2. Intentar la creación con una llamada: `curl -X POST http://localhost:8080/api/v1/bpmn-processes -H "Authorization: Bearer <sesión de luis.vega>" -H "Content-Type: application/json" -d '{"name":"x"}'`.
- **Esperado:**
  - Los botones no aparecen.
  - La llamada devuelve 403 con un mensaje de falta de permiso.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-077 · Procesos de los editores (flujos) reconciliados
- **Ruta:** `/bpm` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** existe al menos un flujo de aprobación o del service desk definido en su editor.
- **Pasos:**
  1. Abrir BPM y buscar el flujo por su nombre.
  2. Cambiar el flujo en su editor y esperar a la reconciliación diaria o pulsar la sincronización si está disponible.
- **Esperado:**
  - El flujo aparece como proceso y refleja una nueva versión cuando cambia su huella.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-078 · Métricas de instancias
- **Ruta:** `/bpm` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** varias instancias terminadas.
- **Pasos:**
  1. Abrir la vista de métricas o «Instancias» con filtros por estado («En curso», «Completada», «Cancelada», «Fallida»).
- **Esperado:**
  - Los recuentos cuadran con la lista; las instancias atascadas se distinguen.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-079 · Textos del BPM en tres idiomas
- **Ruta:** `/bpm` · **Rol:** pm · **Tipo:** i18n
- **Precondición:** sesión `ana.torres`.
- **Pasos:**
  1. Cambiar a inglés y chino y abrir BPM cada vez.
- **Esperado:**
  - Categorías, estados, tipos de paso y acciones salen traducidos; los problemas de validación del diagrama también.
- **Resultado:** ☐ OK ☐ KO — notas:

## Contratos IA

### UAT-IA-080 · Analizar un contrato con IA
- **Ruta:** `/contracts-ai` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Proveedor de IA configurado y un contrato en PDF con texto.
- **Pasos:**
  1. Con «Pegar texto», elegir «Proyecto (opcional)», pegar el contrato y pulsar «Analizar con IA».
  2. Con «Subir PDF», elegir el PDF y analizarlo.
  3. Abrir cada análisis de la lista de recientes.
- **Esperado:**
  - «Contrato analizado correctamente» o «PDF analizado correctamente» y el análisis aparece en la lista.
  - La ficha muestra resumen del alcance, riesgo, valor total, alertas de desviación y las cláusulas con su impacto, vencimiento y «Ver cita textual»; la cita está en el contrato.
  - Ningún identificador en pantalla. El proveedor es el configurado por la empresa.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-081 · Contratos IA: entradas que no valen y sin proveedor
- **Ruta:** `/contracts-ai` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Un PDF escaneado sin texto, otro de más de 10 MB y la IA sin configurar.
- **Pasos:**
  1. Intentar analizar un texto demasiado corto.
  2. Subir el PDF sin texto y el de más de 10 MB.
  3. Repetir un análisis válido sin proveedor de IA.
- **Esperado:**
  - El botón está apagado con texto insuficiente; los PDF se rechazan diciendo por qué; sin proveedor se explica que falta configurarlo. No queda ningún análisis a medias.
- **Resultado:** ☐ OK ☐ KO — notas:

## Todo se abre, se edita y se enlaza

### UAT-IA-082 · Políticas de IA: crear, editar y desactivar
- **Ruta:** `/settings/ai-hub` (pestaña «Gobierno») · **Rol:** admin · **Tipo:** seguridad
- **Precondición:** Ninguna política propia; un proveedor de IA configurado.
- **Pasos:**
  1. Pulsar «Nueva política»; elegir los datos personales que detecta, «Cómo se oculta» y las «Palabras prohibidas»; guardar.
  2. Preguntar algo al asistente con un correo electrónico dentro.
  3. Editar la política para que bloquee y repetir.
  4. Pulsar las cifras de bloqueadas y anonimizadas y abrir una evaluación.
  5. Desactivar la política.
- **Esperado:**
  - El dato no sale hacia el proveedor y la evaluación queda registrada con la persona, la función y la política.
  - Bloqueada, la respuesta explica el motivo.
  - Las cifras filtran el registro; la de datos personales detectados es informativa.
  - No se borra, se desactiva. Alta, cambio y baja quedan en la auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-083 · Instrucciones del asistente y paquetes de control
- **Ruta:** `/settings/ai-governance` y `/governance` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** Nada personalizado.
- **Pasos:**
  1. Abrir «Instrucciones del asistente» y leer las de serie.
  2. Escribir otras y pulsar «Guardar como versión nueva»; probar con otras llaves que no sean las indicadas.
  3. Volver a una versión anterior con «Usar esta versión» y borrar una.
  4. Abrir «Paquetes de control» y marcar uno.
- **Esperado:**
  - Cada cambio del texto es una versión nueva. Con llaves de más se rechaza y dice qué corregir.
  - Al borrar la que está en uso vuelven las de serie.
  - El paquete deja constancia en la auditoría y la pantalla avisa de que no cambia ningún ajuste.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-084 · Agente, revisión y automatizaciones: leer entero
- **Ruta:** `/nexus-agent`, `/semantic-engine`, `/oracle`, `/automations` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** Una ejecución con varios pasos, una asignación por revisar, una predicción de un proyecto y una regla que falló.
- **Pasos:**
  1. Abrir un paso de la ejecución.
  2. En la cola de revisión abrir la tarea o el ticket antes de decidir.
  3. En el oráculo ir al proyecto de la predicción.
  4. En la regla leer el error y, al editarla, pulsar «Añadir grupo» dentro de las condiciones.
- **Esperado:**
  - La salida del paso y el error se leen enteros, sin cortar.
  - Los enlaces abren el elemento y se vuelve a la cola.
  - Los grupos de condiciones se guardan y se vuelven a ver igual.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-085 · Procesos: editar datos, duplicar y abrir lo atascado
- **Ruta:** `/bpm` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Un proceso personalizado, una instancia atascada y otra con un subproceso.
- **Pasos:**
  1. Pulsar «Editar datos», cambiar nombre y responsable y guardar.
  2. Pulsar «Duplicar» y escribir «Nombre de la copia».
  3. Abrir la instancia atascada desde las métricas.
  4. Abrir la del subproceso y pulsar «Volver a la instancia principal».
- **Esperado:**
  - Aparecen «Datos del proceso guardados» y «Proceso duplicado»; la copia es independiente.
  - La instancia enseña sus datos y dónde está parada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-IA-086 · Enlazar un análisis de contrato con su contrato (PENDIENTE 90)
- **Ruta:** `/contracts-ai` · **Rol:** quien tenga `ia.gestionar` · **Tipo:** funcional
- **Precondición:** Un análisis de contrato hecho y un contrato de la empresa.
- **Pasos:**
  1. Abrir el análisis y elegir el contrato en «Contrato».
  2. Pulsar el enlace al contrato; volver y quitar el enlace.
- **Esperado:**
  - El contrato sale con su código y nombre y el enlace abre su ficha.
  - Quitarlo deja «Sin contrato».
  - Los dos cambios quedan en la auditoría. Si se borra el contrato, el análisis se queda sin enlace en vez de fallar.
- **Resultado:** ☐ OK ☐ KO — notas:
