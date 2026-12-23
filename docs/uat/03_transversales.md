# UAT · Transversales (TRV)

Este fichero cubre lo que afecta a toda la aplicación y no a una pantalla concreta: idiomas de operador (es/en/zh) y del portal de clientes (8 idiomas), temas y contraste, accesibilidad, diseño estándar (`docs/GUIA_DE_DISENO.md`), adaptación a pantalla, uso sin conexión (PWA), rendimiento (`docs/RENDIMIENTO.md`), errores, aviso de actualización, atajos y búsqueda global, y la observabilidad visible para el administrador (`docs/OBSERVABILIDAD.md`). Lo ya cubierto por pantalla está en [10_entrada_y_cuenta.md](10_entrada_y_cuenta.md) (idioma de la entrada UAT-ENT-013, idioma del perfil UAT-ENT-055 a UAT-ENT-057, búsqueda global UAT-ENT-073 a UAT-ENT-079, atajos UAT-ENT-095 a UAT-ENT-099, identificadores y cabecera móvil UAT-ENT-117 y UAT-ENT-118) y se referencia en vez de repetirse. La seguridad está en [02_seguridad.md](02_seguridad.md).

Convenciones: `BASE=http://localhost:8080`; las pruebas con `curl` se hacen con una sesión guardada (`-b jar_luis`) como en 02_seguridad.md. Nunca debe verse un UUID, un id ni un nombre técnico en pantalla; si se ve, el caso es KO.

| Bloque | Ruta | Casos |
|---|---|---|
| Idiomas del operador | todas las pantallas, API | UAT-TRV-001 a UAT-TRV-010 (10) |
| Portal de clientes en 8 idiomas | `/portal` | UAT-TRV-011 a UAT-TRV-013 (3) |
| Temas y contraste | perfil → Apariencia | UAT-TRV-014 a UAT-TRV-018, UAT-TRV-077 a UAT-TRV-078 (7) |
| Accesibilidad | todas las pantallas | UAT-TRV-019 a UAT-TRV-026 (8) |
| Diseño estándar | todas las pantallas | UAT-TRV-027 a UAT-TRV-038 (12) |
| Adaptación a la pantalla | todas las pantallas | UAT-TRV-039 a UAT-TRV-044 (6) |
| PWA y sin conexión | todas las pantallas | UAT-TRV-045 a UAT-TRV-048, UAT-TRV-079 (5) |
| Rendimiento | todas las pantallas, API | UAT-TRV-049 a UAT-TRV-054, UAT-TRV-076 (7) |
| Errores | `/403`, rutas inexistentes, API | UAT-TRV-055 a UAT-TRV-061 (7) |
| Aviso de actualización | cabecera | UAT-TRV-062 a UAT-TRV-064 (3) |
| Atajos y búsqueda global | cabecera | UAT-TRV-065 a UAT-TRV-066 (2) |
| Observabilidad del administrador | Grafana, `/settings/sistema` | UAT-TRV-067 a UAT-TRV-072 (6) |

Total: 72 casos.

## Idiomas del operador

### UAT-TRV-001 · Recorrido completo en chino e inglés
- **Ruta:** todas las pantallas · **Rol:** employee (luis.vega) · **Tipo:** i18n
- **Precondición:** Sesión de Luis. El cambio de idioma en sí está en UAT-ENT-055 a UAT-ENT-057.
- **Pasos:**
  1. Cambiar el idioma a «中文» desde el perfil.
  2. Abrir una a una las pantallas del menú lateral de Luis (Mi día, Tareas, Proyectos, Imputación de horas, Ausencias, Gastos, Documentos, Chat…) y mirar menús, títulos, botones, columnas, estados vacíos y avisos.
  3. Repetir en «English».
- **Esperado:**
  - Todo texto fijo está traducido; no se ve ninguna clave sin traducir (por ejemplo `tasks.title`) ni mezcla de idiomas en una misma pantalla.
  - Los nombres de proyectos, clientes y datos escritos por personas siguen como se escribieron.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-002 · El idioma elegido se recuerda y vale en la entrada
- **Ruta:** `/login`, perfil · **Rol:** employee (luis.vega) · **Tipo:** i18n
- **Precondición:** Luis con idioma «English».
- **Pasos:**
  1. Cerrar sesión y mirar la pantalla de entrada.
  2. Entrar de nuevo y comprobar el idioma sin tocar nada.
  3. Abrir la aplicación en otro navegador distinto con el mismo usuario.
- **Esperado:**
  - La entrada usa el idioma del navegador o el último elegido (UAT-ENT-013); al entrar se aplica el idioma guardado en el perfil de Luis, también en el otro navegador.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-003 · La API responde en el idioma de la cabecera `X-Idioma`
- **Ruta:** API general · **Rol:** employee (luis.vega) · **Tipo:** i18n
- **Precondición:** Sesión de Luis en `jar_luis`.
- **Pasos:**
  1. `curl -s -b jar_luis -H "X-Idioma: en" $BASE/api/v1/clasificacion/niveles/inexistente` y repetir con `X-Idioma: zh` y `X-Idioma: es`.
  2. Hacer la misma petición con `-H "Accept-Language: en"` y sin ninguna de las dos cabeceras.
  3. Provocar un error de validación con cada idioma (`POST /api/v1/tasks` con cuerpo vacío).
- **Esperado:**
  - El mensaje del error sale en el idioma pedido; el `code` es el mismo en los tres idiomas.
  - `X-Idioma` manda sobre `Accept-Language`; sin cabecera sale el idioma por defecto (español).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-004 · Idioma no soportado en la cabecera
- **Ruta:** API general · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Sesión de Luis.
- **Pasos:**
  1. `curl -s -b jar_luis -H "X-Idioma: fr" …` sobre una petición que devuelva un mensaje de error.
  2. Repetir con `X-Idioma: xx` y `X-Idioma: ../../etc`.
- **Esperado:**
  - Los operadores solo tienen es, en y zh: cualquier otro valor cae al idioma por defecto sin error ni 500 y sin reflejar el valor en la respuesta.
  - Los 8 idiomas del portal no se aplican a rutas de operador.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-005 · Cadenas sin traducir: comprobación automática
- **Ruta:** `frontend/` · **Rol:** responsable del UAT (acceso al repositorio) · **Tipo:** i18n
- **Precondición:** Dependencias del frontend instaladas.
- **Pasos:**
  1. En `frontend/` ejecutar `npm run check:i18n`.
  2. Leer la salida y el código de salida.
- **Esperado:**
  - El vigilante confirma que es, en y zh tienen las mismas claves y que no hay claves usadas en pantallas sin definir; sale con código 0.
  - Si hay faltas, el caso es KO y se anotan las claves.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-006 · Fechas y números según el formato regional
- **Ruta:** `/timesheets`, `/projects`, `/finance-dashboard` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Datos con fechas e importes en la demo.
- **Pasos:**
  1. En español mirar fechas (`dd/mm/aaaa`), separador decimal (coma) y de miles (punto) en una tabla de importes y en el panel de finanzas.
  2. Cambiar a «English» y repetir.
  3. Cambiar a «中文» y repetir.
  4. Comparar los totales de las tablas con las exportaciones a Excel.
- **Esperado:**
  - Fechas, horas, números y porcentajes cambian de formato con el idioma sin cambiar de valor.
  - La zona horaria mostrada es la de la persona o de la empresa, y una hora de las 23:30 no cambia de día al cambiar de idioma.
  - Las exportaciones guardan números como números, no como texto con formato.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-007 · Monedas
- **Ruta:** `/finance-dashboard`, `/invoices` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Un proyecto con importes en una moneda distinta de la de la empresa, si la demo la tiene.
- **Pasos:**
  1. Abrir una factura y un presupuesto, y mirar el símbolo, los decimales y la posición de la moneda en los tres idiomas.
  2. Comparar el importe de la pantalla con el PDF de la factura.
- **Esperado:**
  - La moneda aparece con su código o símbolo y los decimales que le corresponden en cada idioma.
  - El importe de la pantalla coincide con el del PDF.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-008 · PDF en el idioma de la persona
- **Ruta:** `/invoices`, `/timesheets` · **Rol:** pm (ana.torres) · **Tipo:** i18n
- **Precondición:** Una factura y un informe descargable en la demo.
- **Pasos:**
  1. Con Ana en español descargar un PDF; abrirlo y leer títulos, columnas y pie.
  2. Cambiar a «English» y descargar el mismo; repetir en «中文».
- **Esperado:**
  - Los textos del PDF salen en el idioma elegido, incluidos los caracteres chinos sin cuadros vacíos.
  - Los datos (nombres, importes, fechas) coinciden entre los tres.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-009 · Correos en el idioma del destinatario
- **Ruta:** correo de pruebas (bandeja capturada) · **Rol:** employee (luis.vega) · **Tipo:** i18n
- **Precondición:** Bandeja de correo de pruebas capturando mensajes. Luis con idioma «English».
- **Pasos:**
  1. Pedir restablecer la contraseña de Luis (UAT-ENT-015) y abrir el correo.
  2. Que `ana.torres` le asigne una tarea y abrir el correo de aviso, si está activado.
  3. Cambiar el idioma de Luis a «中文» y repetir.
- **Esperado:**
  - Asunto y cuerpo salen en el idioma de la persona destinataria, no en el de quien provoca el aviso.
  - Los enlaces apuntan a la dirección configurada de la aplicación.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-010 · Los mensajes de error de la API se traducen en pantalla
- **Ruta:** `/projects` · **Rol:** employee (luis.vega) · **Tipo:** i18n
- **Precondición:** Luis sin permiso para crear proyectos.
- **Pasos:**
  1. En «中文», provocar un 403 (por ejemplo, escribiendo la dirección de una pantalla de administración).
  2. Provocar un error de validación en un formulario (campo obligatorio vacío).
  3. Repetir en «English».
- **Esperado:**
  - Los avisos y las páginas de error salen en el idioma elegido y nunca con el texto en bruto de la API ni con trazas.
- **Resultado:** ☐ OK ☐ KO — notas:

## Portal de clientes en 8 idiomas

### UAT-TRV-011 · Selector de los 8 idiomas del portal
- **Ruta:** `/portal` · **Rol:** Contacto de cliente (pedro.garcia@acme.example.com) · **Tipo:** i18n
- **Precondición:** Acceso al portal como el contacto de la demo.
- **Pasos:**
  1. Abrir el selector de idioma del portal y mirar las opciones.
  2. Elegir cada una en orden: español, inglés, francés, alemán, italiano, portugués, polaco y chino.
  3. En cada uno recorrer inicio, tickets, un ticket y el formulario de nuevo ticket.
- **Esperado:**
  - Hay exactamente 8 idiomas (es, en, fr, de, it, pt, pl, zh), cada uno con su nombre en su propio idioma.
  - Todos los textos del portal cambian; no queda ninguno en español dentro de otro idioma, ni claves sin traducir.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-012 · El idioma del portal se recuerda y no depende del operador
- **Ruta:** `/portal`, `/login` · **Rol:** Contacto de cliente (pedro.garcia@acme.example.com) · **Tipo:** i18n
- **Precondición:** Idioma del portal en «Français».
- **Pasos:**
  1. Recargar la página y cerrar sesión; volver a abrir el portal.
  2. En otro navegador, entrar como `luis.vega` y cambiar su idioma a «中文».
  3. Volver al portal.
- **Esperado:**
  - El idioma del portal se recuerda tras recargar y tras volver a entrar.
  - El idioma de los operadores y el del portal son independientes: el cambio de Luis no cambia el del contacto.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-013 · Correos y fechas del portal en el idioma del contacto
- **Ruta:** `/portal` y bandeja de correo de pruebas · **Rol:** Contacto de cliente (pedro.garcia@acme.example.com) · **Tipo:** i18n
- **Precondición:** Idioma del contacto «Deutsch». Bandeja de pruebas.
- **Pasos:**
  1. Pedir restablecer la contraseña del contacto desde el portal y abrir el correo.
  2. Mirar las fechas de los tickets del portal.
  3. Repetir en «Polski».
- **Esperado:**
  - El correo de restablecer (textos `restablecer.*`) sale en el idioma del contacto, en cualquiera de los 8.
  - Las fechas siguen el formato del idioma elegido.
  - El flujo completo del portal está en 20_portales_externos.md.
- **Resultado:** ☐ OK ☐ KO — notas:

## Temas y contraste

### UAT-TRV-014 · Cambiar de tema
- **Ruta:** perfil → Apariencia · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión de Luis.
- **Pasos:**
  1. Abrir la cabecera → perfil y el selector de tema.
  2. Elegir uno a uno «Dark», «Midnight», «Slate», «Light», «High contrast» y volver al tema por defecto (`freight`).
  3. En cada uno abrir Mi día, una tabla de Proyectos, un modal de «Nueva tarea» y un panel lateral.
  4. Recargar la página y cerrar sesión / entrar.
- **Esperado:**
  - El tema se aplica al instante a todo (cabecera, menú, tablas, modales, paneles, gráficos) sin zonas con el color del tema anterior.
  - El tema elegido persiste al recargar.
  - Ningún texto queda ilegible ni sobre un fondo del mismo color.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-015 · Tema «sistema» y modo oscuro del equipo
- **Ruta:** perfil → Apariencia · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Un equipo en el que se pueda cambiar entre modo claro y oscuro del sistema operativo.
- **Pasos:**
  1. Elegir el tema «System».
  2. Cambiar el modo del sistema operativo a oscuro y luego a claro.
- **Esperado:**
  - La aplicación sigue el modo del equipo sin recargar la página.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-016 · Contraste suficiente en todos los temas
- **Ruta:** todas las pantallas · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Herramienta de contraste del navegador (inspector de color) o una extensión de contraste.
- **Pasos:**
  1. En cada tema medir el contraste de: texto normal sobre fondo, texto de ayuda gris, botón principal, enlace, texto de una celda desactivada y el texto sobre el color de acento.
  2. Con una etiqueta de estado de color (por ejemplo «Bloqueada», «En curso»), comprobar que el significado también lo da el texto y no solo el color.
- **Esperado:**
  - El contraste es de al menos 4,5:1 en texto normal (el peor caso medido en el diseño es 4,65) y 3:1 en textos grandes e iconos.
  - Nada se distingue únicamente por el color.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-017 · Tema de alto contraste
- **Ruta:** perfil → Apariencia · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión de Luis.
- **Pasos:**
  1. Elegir «High contrast».
  2. Recorrer teclado y ratón por tres pantallas.
  3. Mirar bordes de campos, foco, botones desactivados y estados.
- **Esperado:**
  - Los bordes, el foco y los estados se distinguen con claridad; el texto es legible en todo.
  - Los botones desactivados se distinguen de los activos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-018 · Color de acento y texto sobre el acento
- **Ruta:** perfil → Apariencia · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión de Luis.
- **Pasos:**
  1. Elegir un color de acento claro (amarillo) y luego uno oscuro (azul marino).
  2. Mirar el botón principal, el elemento activo del menú y las pestañas activas.
- **Esperado:**
  - El texto sobre el acento se adapta (claro u oscuro) para seguir siendo legible en ambos casos.
  - El acento se aplica de forma igual en todas las pantallas.
- **Resultado:** ☐ OK ☐ KO — notas:

## Accesibilidad

### UAT-TRV-019 · Enlace «saltar al contenido»
- **Ruta:** cualquier pantalla · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión de Luis en una pantalla con menú lateral.
- **Pasos:**
  1. Recargar la pantalla y pulsar la tecla Tab una vez.
  2. Pulsar Intro sobre lo que aparezca.
- **Esperado:**
  - Con la primera pulsación aparece un enlace visible de «saltar al contenido».
  - Al activarlo, el foco pasa a la zona principal sin recorrer todo el menú.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-020 · Todo se puede hacer con teclado
- **Ruta:** `/tasks`, `/projects` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión de Luis. No usar el ratón en este caso.
- **Pasos:**
  1. Con Tab, Mayús+Tab, Intro, Espacio, flechas y Esc: abrir el menú, entrar en Tareas, crear una tarea («Nueva tarea»), abrir su ficha, cambiarle el estado, cerrar el panel y borrar la tarea de prueba.
  2. Abrir los menús desplegables de la cabecera y de una fila.
- **Esperado:**
  - Cada botón, enlace, pestaña, menú y campo se alcanza con el teclado en un orden lógico (de arriba a abajo, de izquierda a derecha) sin trampas de foco, y se activa con Intro o Espacio.
  - Esc cierra los menús y modales.
  - Ningún elemento activable queda fuera del orden de tabulación.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-021 · Foco siempre visible
- **Ruta:** cualquier pantalla · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión de Luis.
- **Pasos:**
  1. Recorrer con Tab una pantalla completa en dos temas distintos.
  2. Hacer clic con el ratón en un botón y mirar si aparece el contorno.
- **Esperado:**
  - Cada elemento con foco por teclado muestra un contorno visible de unos 2 px con buen contraste en cualquier tema.
  - Con el ratón no aparece contorno molesto (el contorno es para el foco por teclado).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-022 · Los modales retienen el foco y se cierran con Esc
- **Ruta:** `/tasks` («Nueva tarea») · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión de Luis.
- **Pasos:**
  1. Abrir «Nueva tarea» con el teclado.
  2. Pulsar Tab repetidamente más veces que campos hay y Mayús+Tab desde el primero.
  3. Pulsar Esc y mirar dónde queda el foco.
- **Esperado:**
  - El foco se mueve solo entre elementos del modal (no sale a la página de detrás).
  - Esc lo cierra y devuelve el foco al botón que lo abrió.
  - El modal se anuncia con su título a un lector de pantalla (rol de diálogo).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-023 · Pestañas navegables con flechas
- **Ruta:** `/settings/grc` o cualquier pantalla con pestañas · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Superadmin con la empresa de la demo elegida.
- **Pasos:**
  1. Llevar el foco a la lista de pestañas con Tab.
  2. Moverse con las flechas izquierda y derecha, Inicio y Fin.
  3. Activar una pestaña con Intro y mirar el panel.
- **Esperado:**
  - Con las flechas cambia la pestaña con foco y el panel asociado; solo la pestaña activa entra en el orden de Tab.
  - Cada pestaña indica si está seleccionada para un lector de pantalla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-024 · Avisos accesibles y con tiempo suficiente
- **Ruta:** cualquier pantalla · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión de Luis. Un lector de pantalla (NVDA, VoiceOver) o las herramientas de accesibilidad del navegador.
- **Pasos:**
  1. Guardar algo con éxito y mirar el aviso; cronometrar cuánto permanece.
  2. Provocar un error (campo obligatorio vacío) y cronometrar el aviso.
  3. Pasar el ratón sobre un aviso.
- **Esperado:**
  - Los avisos se anuncian sin mover el foco (región con anuncio automático); los de error se anuncian como alerta.
  - Duran unos 4 segundos los normales y unos 6 los de error, y no desaparecen mientras se pasa el ratón por encima.
  - Los avisos de error nunca desaparecen antes de poder leerse.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-025 · Se respeta la reducción de animaciones
- **Ruta:** cualquier pantalla · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** En el sistema operativo, activar «reducir movimiento / animaciones».
- **Pasos:**
  1. Abrir y cerrar un modal, un panel lateral y un menú; cambiar de pantalla.
  2. Desactivar la opción y repetir.
- **Esperado:**
  - Con «reducir movimiento» las transiciones y animaciones desaparecen o se reducen al mínimo; la aplicación sigue funcionando igual.
  - Sin la opción, las animaciones son suaves y breves.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-026 · Auditoría automática de accesibilidad
- **Ruta:** `frontend/` · **Rol:** responsable del UAT (acceso al repositorio) · **Tipo:** funcional
- **Precondición:** Dependencias del frontend instaladas.
- **Pasos:**
  1. En `frontend/` ejecutar `npm run lint:a11y`.
  2. Abrir `reports/a11y-summary.json` y `reports/a11y-eslint.json`.
  3. Ejecutar `npm run lint:a11y:strict:core`.
  4. Con un lector de pantalla recorrer a mano Mi día y el formulario de «Nueva tarea» comprobando que cada botón de icono tiene nombre.
- **Esperado:**
  - El informe de resumen lista los avisos por regla y fichero; el modo estricto del núcleo sale sin avisos (límite 0).
  - Los botones que solo tienen icono tienen un nombre accesible (aria-label) que el lector pronuncia.
  - Los lectores reales no pueden sustituirse por el script: anotar los hallazgos que encuentre la persona.
- **Resultado:** ☐ OK ☐ KO — notas:

## Diseño estándar

### UAT-TRV-027 · Botones: mismo tamaño y estilo por zona
- **Ruta:** cabeceras de página, filas de tablas, modales · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sesión de Ana. Guía de referencia: `docs/GUIA_DE_DISENO.md`.
- **Pasos:**
  1. Abrir cinco pantallas distintas (Proyectos, Tareas, Clientes, Facturas, Riesgos) y comparar el botón principal de la cabecera (por ejemplo «Nuevo proyecto»).
  2. Comparar los botones de acción de las filas y de la barra de herramientas de las tablas.
  3. Comparar los botones de icono (editar, borrar) entre pantallas.
- **Esperado:**
  - El botón principal de cabecera tiene el mismo tamaño, color, redondeo y posición en todas las pantallas.
  - Los de fila y toolbar son pequeños e iguales entre pantallas; los de icono tienen una caja de 32 px.
  - No hay botones con estilos propios distintos de los del resto.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-028 · Pie de modal estándar
- **Ruta:** modales de crear/editar · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sesión de Ana.
- **Pasos:**
  1. Abrir cinco modales de creación o edición en pantallas distintas («Nuevo proyecto», «Nuevo cliente», «Nueva tarea»…) y un modal de borrar.
  2. Comparar el pie de cada uno.
- **Esperado:**
  - El pie es siempre igual: la acción destructiva (si la hay) a la izquierda, «Cancelar» y la acción principal a la derecha, con el principal en el color de acento.
  - Todos tienen una cruz o Esc para cerrar y no usan nombres distintos para la misma acción.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-029 · Tamaños de modal
- **Ruta:** modales · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sesión de Ana.
- **Pasos:**
  1. Abrir un modal de confirmación, uno de formulario corto, uno de formulario largo y uno de tabla ancha.
  2. Con la ventana a 1280 px medir el ancho aproximado de cada uno.
- **Esperado:**
  - Los modales usan los tamaños estándar (pequeño 480 px, mediano 620 px, grande 760 px, extra grande 1040 px), nunca un ancho propio.
  - Si el contenido no cabe en altura, el cuerpo del modal se desplaza y la cabecera y el pie se mantienen fijos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-030 · Paneles laterales que se desplazan si el contenido no cabe
- **Ruta:** `/tasks` (ficha de tarea), `/projects` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Una tarea con muchos comentarios y adjuntos, o la ventana del navegador baja (por ejemplo 600 px de alto).
- **Pasos:**
  1. Abrir la ficha de la tarea en el panel lateral.
  2. Desplazarse con la rueda hasta el final del contenido y volver arriba.
  3. Cerrar con la cruz y con Esc; abrir otro panel de otra pantalla.
- **Esperado:**
  - El panel tiene su propio desplazamiento: se llega a todo el contenido, incluido el último botón, sin que se desplace la página de detrás.
  - La cabecera del panel (título y cierre) queda siempre visible.
  - Todos los paneles de la aplicación tienen uno de los dos anchos estándar (pequeño 480 px, grande 640 px).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-031 · Menús contextuales siempre por encima
- **Ruta:** tablas con menú de fila, cabecera · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Una tabla dentro de un panel o un modal y otra dentro de una pantalla con pestañas.
- **Pasos:**
  1. Abrir el menú de acciones de una fila de la última fila de la tabla.
  2. Hacerlo desde dentro de un modal y desde un panel lateral.
  3. Abrir el menú del usuario en la cabecera con un panel abierto.
- **Esperado:**
  - El menú se ve completo por encima de la tabla, del modal o del panel (no queda recortado ni escondido detrás) y, si no cabe abajo, se abre hacia arriba.
  - Un modal siempre tapa a un panel y este a la página; el menú contextual a todos (por encima de los paneles de la misma capa).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-032 · Tablas: mismo comportamiento en todas partes
- **Ruta:** `/projects`, `/tasks`, `/clients`, `/invoices` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sesión de Ana. Listas con más de una página de datos.
- **Pasos:**
  1. En cada tabla: ordenar por una columna, filtrar, buscar, cambiar de página, elegir columnas visibles y seleccionar varias filas.
  2. Comparar la cabecera fija, el recuento («n de m») y la forma de mostrar un valor vacío.
  3. Exportar con «Exportar Excel» donde exista.
- **Esperado:**
  - Ordenar, filtrar, paginar y elegir columnas se hacen igual y con los mismos controles en todas las tablas.
  - Los valores vacíos se ven con el mismo símbolo; las cifras alineadas a la derecha; las fechas con el mismo formato.
  - Los textos largos se cortan con puntos suspensivos y muestran el valor completo al pasar el ratón.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-033 · Estados de carga, vacío y error iguales en todas las pantallas
- **Ruta:** varias · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sesión de Ana. Red del navegador limitada («Slow 3G») para ver la carga y una lista sin datos (por ejemplo un filtro sin resultados).
- **Pasos:**
  1. Abrir cinco pantallas distintas con la red lenta y mirar el estado de carga.
  2. Aplicar un filtro sin resultados en cada una.
  3. Detener el servidor de la API en el entorno aislado (o cortar la red) y recargar una pantalla.
- **Esperado:**
  - La carga se muestra con el mismo indicador («Cargando…») en todas; el vacío con el mismo componente (texto claro y, si procede, un botón de crear); el error con el mismo aviso y una opción de reintentar.
  - Ninguna pantalla queda en blanco ni con un indicador de carga eterno.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-034 · Confirmaciones: siempre el mismo diálogo, nunca el del navegador
- **Ruta:** varias · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sesión de Ana.
- **Pasos:**
  1. Borrar una tarea de prueba, un cliente de prueba y archivar un proyecto de prueba.
  2. Cancelar una vez y confirmar otra.
- **Esperado:**
  - Toda confirmación sale como un diálogo de la propia aplicación (mismo estilo, mismo título, botones «Cancelar» y la acción) y nunca la ventana del navegador.
  - El diálogo dice qué se va a borrar con su nombre (nunca el id).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-035 · Cabeceras de pantalla iguales
- **Ruta:** pantallas de listado · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sesión de Ana.
- **Pasos:**
  1. Abrir diez pantallas distintas del menú y mirar la parte superior.
  2. Comparar: título, subtítulo, posición y orden de los botones, espacio hasta el contenido y migas de pan.
- **Esperado:**
  - Todas usan la misma estructura de cabecera: título a la izquierda, acciones a la derecha, mismo espaciado y la misma jerarquía de tamaños de letra.
  - El título de la pantalla coincide con el del menú.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-036 · Formularios: campos, obligatoriedad y errores iguales
- **Ruta:** formularios de creación · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sesión de Ana.
- **Pasos:**
  1. En «Nuevo proyecto», «Nuevo cliente» y «Nueva tarea» pulsar guardar sin rellenar nada.
  2. Mirar cómo se marca lo obligatorio y cómo se enseña el error.
  3. Escribir un valor inválido (correo sin «@», fecha de fin anterior a la de inicio).
- **Esperado:**
  - Los obligatorios se marcan igual; el error sale bajo el campo con un mensaje en el idioma de la persona y el foco va al primer campo con error.
  - La misma regla da el mismo mensaje en todas las pantallas.
  - Nada se guarda hasta que el formulario es válido.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-037 · Nada de identificadores ni nombres técnicos en pantalla
- **Ruta:** todas las pantallas · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Superadmin con la empresa de la demo elegida. Ver UAT-ENT-117 y UAT-SEG-157.
- **Pasos:**
  1. Recorrer diez pantallas con selectores, tablas, avisos y la auditoría.
  2. Buscar con Ctrl+F patrones de identificador (`[0-9a-f]{8}-`), claves de código (`project_id`) y nombres en inglés técnico.
  3. Mirar los tooltips, los avisos y las columnas de selectores de personas, clientes y proyectos.
- **Esperado:**
  - Personas, clientes, proyectos y tareas salen siempre con su código y nombre; nunca un UUID, un id ni un nombre técnico.
  - Si alguno aparece, el caso es KO y se anota la pantalla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-038 · Vigilantes del diseño en el repositorio
- **Ruta:** `frontend/` · **Rol:** responsable del UAT (acceso al repositorio) · **Tipo:** funcional
- **Precondición:** Dependencias del frontend instaladas.
- **Pasos:**
  1. En `frontend/` ejecutar `npm run lint:css`.
  2. Ejecutar `node scripts/kit_pendientes.mjs`.
  3. Leer la salida y el código de salida.
- **Esperado:**
  - El vigilante de CSS no encuentra colores ni z-index sueltos fuera del kit.
  - El de pendientes del kit confirma que no hay botones, modales ni menús con estilos propios fuera de los componentes estándar.
  - Cualquier hallazgo es KO y se corrige en el kit, no pantalla a pantalla.
- **Resultado:** ☐ OK ☐ KO — notas:

## Adaptación a la pantalla

### UAT-TRV-039 · Escritorio ancho (1440 px y más)
- **Ruta:** `/projects`, `/tasks`, `/` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Ventana a 1440 px de ancho (y 1920 px si se dispone).
- **Pasos:**
  1. Abrir Mi día, Proyectos y una ficha con panel lateral.
  2. Plegar y desplegar el menú lateral.
- **Esperado:**
  - El contenido aprovecha el ancho sin estirarse sin límite ni dejar huecos extraños; el menú lateral es de unos 222 px y se pliega a unos 46 px.
  - Las tablas muestran todas sus columnas sin desplazamiento horizontal.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-040 · Portátil (1280 y 1366 px)
- **Ruta:** `/projects`, `/tasks`, `/invoices` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Ventana a 1280 px.
- **Pasos:**
  1. Abrir las tablas anchas (Proyectos, Facturas) y los paneles.
  2. Abrir un modal grande.
- **Esperado:**
  - Nada queda cortado ni solapado; las tablas anchas se desplazan en horizontal dentro de su zona con la primera columna visible o permiten ocultar columnas.
  - Los botones de la cabecera no saltan de línea de forma desordenada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-041 · Tableta apaisada (1024 px): menú superpuesto
- **Ruta:** cualquier pantalla · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Ventana a 1024 px o menos.
- **Pasos:**
  1. Mirar la cabecera: el primer elemento debe ser el botón de menú (hamburguesa).
  2. Abrirlo y navegar; mirar el fondo oscurecido.
  3. Pulsar fuera del menú y Esc.
- **Esperado:**
  - El menú pasa de columna fija a un panel superpuesto que se abre con la hamburguesa (primera de la cabecera) y se cierra al pulsar fuera, con Esc o al elegir una opción.
  - El contenido ocupa todo el ancho.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-042 · Tableta vertical (768 px)
- **Ruta:** `/tasks`, `/projects` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Ventana a 768 px.
- **Pasos:**
  1. Abrir un listado, una ficha con panel lateral y un modal.
  2. Girar y comparar con el caso de 1024 px.
- **Esperado:**
  - El panel lateral ocupa casi todo el ancho; los modales se adaptan sin salir de la pantalla y su cuerpo se desplaza si no cabe.
  - Las acciones siguen siendo alcanzables sin desplazar horizontalmente toda la página.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-043 · Pantallas estrechas (640 px): botones cuadrados y pestañas desplazables
- **Ruta:** pantallas con pestañas y barras de acciones · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Ventana a 640 px.
- **Pasos:**
  1. Abrir una pantalla con varias pestañas (por ejemplo Ajustes) y una barra de acciones con texto.
  2. Desplazar horizontalmente las pestañas.
- **Esperado:**
  - Los botones de las barras de acciones pasan a ser cuadrados con icono (con su nombre al pasar o mantener pulsado).
  - Las pestañas quedan en una sola fila con desplazamiento horizontal y la activa visible.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-044 · Móvil (390 px)
- **Ruta:** `/`, `/timesheets`, `/tasks`, `/expenses` · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Ventana a 390 px o un móvil. Ver también UAT-ENT-118 (cabecera móvil).
- **Pasos:**
  1. Entrar como Luis y abrir Mi día, Imputación de horas, Tareas y Gastos.
  2. Registrar una imputación y crear un gasto con foto.
  3. Abrir un modal con formulario largo con el teclado del móvil.
- **Esperado:**
  - Todo se puede leer y usar sin desplazar horizontalmente la página; los objetivos táctiles son de al menos 40 px y no hay botones solapados.
  - Los campos de formulario no quedan tapados por el teclado y el botón de guardar es alcanzable.
  - Las tablas pasan a listas o se desplazan dentro de su zona.
- **Resultado:** ☐ OK ☐ KO — notas:

## PWA y sin conexión

### UAT-TRV-045 · Instalar la aplicación y su identidad
- **Ruta:** navegador · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Navegador compatible con instalación de aplicaciones web; acceso por `localhost` (o HTTPS).
- **Pasos:**
  1. En el navegador usar «Instalar aplicación» y abrir la aplicación instalada.
  2. Mirar el icono, el nombre y la ventana.
  3. En herramientas del navegador, pestaña Aplicación, abrir «Manifiesto» y «Service Workers».
- **Esperado:**
  - La aplicación se instala con su nombre e iconos (192 y 512 px) y se abre en ventana propia con la misma sesión que el navegador.
  - El manifiesto es válido y el service worker aparece activo y con versión (`contecflow-pwa-vNN`).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-046 · Aviso de sin conexión
- **Ruta:** cualquier pantalla · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión de Luis con la aplicación cargada.
- **Pasos:**
  1. En herramientas del navegador, pestaña Red, elegir «Sin conexión» (offline).
  2. Mirar la parte superior y navegar a otra pantalla ya visitada y a una nueva.
  3. Volver a la conexión.
- **Esperado:**
  - Aparece el aviso «Sin conexión — trabajando en modo offline» (en el idioma de la persona) y, si hay trabajo pendiente, «({count} operaciones pendientes)».
  - La aplicación no se rompe: las pantallas ya cargadas siguen visibles y las nuevas muestran un estado de error legible, no una página en blanco.
  - Al volver la conexión el aviso desaparece solo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-047 · Cola de operaciones sin conexión y cuaderno
- **Ruta:** `/timesheets`, cuaderno · **Rol:** employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Sesión de Luis. Dispositivo sin conexión.
- **Pasos:**
  1. Sin conexión, registrar una imputación de horas y escribir una nota en el cuaderno.
  2. Mirar el contador de pendientes.
  3. Recuperar la conexión y esperar a que se sincronice.
  4. Comprobar en Imputación de horas y en el cuaderno que los datos están.
  5. Repetir sin conexión con una operación que el servidor rechazará (por ejemplo imputar a un proyecto cerrado).
- **Esperado:**
  - Lo hecho sin conexión queda en cola con el contador de pendientes y se envía al volver la conexión, sin duplicados.
  - La operación rechazada se señala con un aviso claro y no se pierde sin avisar.
  - Cada operación sincronizada queda en la auditoría con la persona y la fecha real.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-048 · El service worker no guarda datos de la API
- **Ruta:** navegador · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** Sesión de Luis; herramientas del navegador abiertas.
- **Pasos:**
  1. En Aplicación → Almacenamiento de caché abrir la caché `contecflow-pwa-vNN` y buscar rutas `/api/`.
  2. Cerrar sesión y volver a mirar las cachés.
  3. Tras un despliegue con nueva versión, recargar y mirar si las cachés antiguas desaparecen.
- **Esperado:**
  - La caché solo contiene la aplicación (ficheros estáticos); no contiene ninguna respuesta de `/api/`, ni datos de empresas ni de personas.
  - Al cerrar sesión no queda ningún dato de la persona en las cachés.
  - La versión nueva sustituye a la anterior y borra sus cachés viejas.
- **Resultado:** ☐ OK ☐ KO — notas:

## Rendimiento

### UAT-TRV-049 · Cada petición de la API cumple 300 ms y 30 consultas
- **Ruta:** API general · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** rendimiento
- **Precondición:** Aplicación levantada con la demo. Ver `docs/RENDIMIENTO.md`. El log de la API a la vista (`docker compose logs -f api` o el fichero de log).
- **Pasos:**
  1. Abrir en la web diez pantallas principales (Mi día, Proyectos, Tareas, Clientes, Facturas, Riesgos, Service Desk, Documentos, Analítica, Ajustes).
  2. En el log buscar las líneas de petición lenta o con muchas consultas: formato `[N ms] · N consultas`.
  3. Anotar cualquier ruta con más de 300 ms o con más de 30 consultas.
- **Esperado:**
  - Ninguna ruta de lectura habitual supera los 300 ms ni las 30 consultas en la demo.
  - Si alguna lo supera, se anota la ruta (plantilla, sin ids) y el caso es KO.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-050 · Presupuesto de rendimiento medido con datos de volumen
- **Ruta:** `scripts/datos_de_volumen.py` · **Rol:** responsable del UAT (acceso al repositorio) · **Tipo:** rendimiento
- **Precondición:** Una **copia aislada** de la demo (nunca la base de la pasada del UAT). Antes de empezar medir la RAM libre.
- **Pasos:**
  1. Ejecutar `python scripts/datos_de_volumen.py preparar` sobre la copia para cargar un volumen alto.
  2. Ejecutar `python scripts/datos_de_volumen.py presupuesto` y leer el informe contra `docs/rendimiento/presupuesto.json`.
  3. Ejecutar `python scripts/datos_de_volumen.py limpiar`.
- **Esperado:**
  - El informe lista cada ruta medida con su tiempo y su número de consultas frente al presupuesto (300 ms y 30 consultas) y marca las que se pasan.
  - Con el volumen alto las pantallas siguen por debajo del presupuesto; las que no, se abren como incidencias.
  - La copia se limpia al terminar y la demo original no se toca.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-051 · Sin consultas en bucle
- **Ruta:** pantallas de listado · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** rendimiento
- **Precondición:** Datos de volumen (UAT-TRV-050) o la demo. Grafana (UAT-TRV-067).
- **Pasos:**
  1. En Grafana, panel de plataforma, mirar la métrica de consultas por petición (`contecflow_http_db_queries`) por ruta.
  2. Abrir una lista con 50 filas y otra con 200 filas y comparar el número de consultas.
  3. Mirar si hay activa la alerta `ConsultasEnBucle`.
- **Esperado:**
  - El número de consultas no crece con el número de filas (es constante o casi): no hay una consulta por fila.
  - La alerta de consultas en bucle no está activa.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-052 · Tiempos percibidos de las pantallas
- **Ruta:** `/`, `/projects`, `/tasks`, `/analytics` · **Rol:** pm (ana.torres) · **Tipo:** rendimiento
- **Precondición:** Datos de la demo. Herramientas del navegador, pestaña Red, con «Desactivar caché» apagado.
- **Pasos:**
  1. Abrir cada pantalla, cronometrar hasta que se ven datos y anotar la petición más lenta.
  2. Cambiar entre pantallas ya visitadas.
  3. Con el acelerador de CPU del navegador a 4x, repetir en una pantalla.
- **Esperado:**
  - Cada pantalla muestra contenido útil en menos de 2 s en la demo y las peticiones individuales tardan menos de 300 ms.
  - Una pantalla ya visitada se abre sin parpadeo de «Cargando…» largo.
  - Con CPU lenta sigue siendo usable.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-076 · Pantallas de dirección con 10 años de datos
- **Ruta:** `/budgets`, `/profitability`, `/internal-clients`, `/certificaciones`, `/cmdb`, `/pipeline`, `/skills` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** rendimiento
- **Precondición:** Demo con historia (`setup.bat demo`).
- **Pasos:**
  1. Abrir cada pantalla y anotar cuánto tarda en enseñar las cifras; volver a abrirla.
  2. En un presupuesto, cambiar el importe de una partida y volver a la lista.
  3. En «Habilidades», pestaña de perfiles, mirar en la pestaña Red cuántas peticiones salen; añadir una habilidad a una persona.
- **Esperado:**
  - La primera vez, pocos segundos en presupuestos y rentabilidad y menos de 1 s en las demás; la segunda, al momento.
  - El importe nuevo sale en la lista en el acto.
  - Una sola petición para las habilidades de todas las personas, y la tarjeta enseña la habilidad añadida sin recargar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-053 · Caché de la web y de la API
- **Ruta:** navegador y `curl` · **Rol:** employee (luis.vega) · **Tipo:** rendimiento
- **Precondición:** Sesión de Luis en `jar_luis`.
- **Pasos:**
  1. `curl -s -I $BASE/assets/<un fichero con hash>` y `curl -s -I $BASE/`.
  2. `curl -s -I -b jar_luis $BASE/api/v1/tasks`.
  3. Recargar con y sin caché en el navegador y mirar los tamaños transferidos.
- **Esperado:**
  - Los ficheros con hash de `/assets/` llevan caché larga e inmutable; `index.html` no se cachea.
  - Las respuestas de `/api/` llevan `Cache-Control: no-store` (nunca se guardan datos de empresa en cachés compartidas).
  - Las respuestas de texto grandes llegan comprimidas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-054 · Tareas: pocas peticiones y aviso de listas recortadas
- **Ruta:** `/tasks` · **Rol:** pm (ana.torres) · **Tipo:** rendimiento
- **Precondición:** Muchas tareas (datos de volumen) o la demo. Pestaña Red abierta.
- **Pasos:**
  1. Abrir `/tasks` y contar las peticiones a `/api/`.
  2. Con más filas que el tope de la pantalla, mirar el aviso sobre el recorte de la lista.
  3. Cambiar filtros y volver a contar.
- **Esperado:**
  - La pantalla hace del orden de 21 peticiones en la carga inicial y no más tras cambiar de filtro; ninguna se repite sin motivo.
  - Si la lista está recortada se avisa con «se muestran N de M» y se puede pedir el resto con paginación o filtros.
- **Resultado:** ☐ OK ☐ KO — notas:

## Errores

### UAT-TRV-055 · Acceso denegado (403)
- **Ruta:** `/403` y una pantalla sin permiso · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Sesión de Luis. La matriz está en 01_roles_y_accesos.md.
- **Pasos:**
  1. Escribir en la barra de direcciones `/finance-dashboard` (sin permiso para Luis).
  2. Leer la pantalla y los botones.
  3. Volver con el botón de la página.
- **Esperado:**
  - Se ve «Acceso denegado» con «No tienes permiso para acceder a esta ruta.», «Ruta solicitada:» (con la dirección, sin ids) y «Si crees que esto es un error, contacta con tu administrador.».
  - El texto sale en el idioma de la persona; hay un botón para volver al inicio.
  - La pantalla no muestra datos de lo que no se puede ver.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-056 · Página no encontrada (404)
- **Ruta:** una dirección inexistente · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Sesión de Luis.
- **Pasos:**
  1. Escribir `/esta-pantalla-no-existe`.
  2. Escribir `/projects/00000000-0000-0000-0000-000000000000`.
  3. Pulsar «Volver al inicio» y, en otro intento, «Ir a tareas».
- **Esperado:**
  - Aparece «Página no encontrada» con «La URL que intentaste abrir no existe o ya no está disponible.» y los botones «Volver al inicio» e «Ir a tareas».
  - Una ficha que no existe o es de otra empresa muestra el mismo tipo de «no encontrado» (nunca un error técnico).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-057 · Error inesperado de la pantalla
- **Ruta:** cualquier pantalla · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Entorno de desarrollo o de pruebas aislado. Una forma de forzar un fallo de pantalla acordada con el equipo (por ejemplo una respuesta de la API deliberadamente malformada con una herramienta de intercepción).
- **Pasos:**
  1. Provocar el fallo en una pantalla.
  2. Leer el mensaje y pulsar «Recargar página».
  3. Navegar a otra pantalla sin recargar.
- **Esperado:**
  - Aparece «Algo fue mal» con «Se produjo un error inesperado. Recarga la página para continuar.» y el botón «Recargar página»; nunca una pantalla en blanco ni la traza.
  - El resto de la aplicación (menú, cabecera) sigue funcionando.
  - El error se envía al servidor para registrarlo sin datos personales.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-058 · Sin conexión con el servidor
- **Ruta:** cualquier pantalla · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Entorno de pruebas aislado donde se pueda parar el servicio de la API.
- **Pasos:**
  1. Con la sesión abierta, parar la API y pulsar una acción de guardado y una navegación.
  2. Volver a arrancar la API y reintentar.
- **Esperado:**
  - Cada acción fallida avisa con un texto claro de que no hay conexión con el servidor y no pierde lo escrito en el formulario.
  - Al volver la API la aplicación se recupera sin recargar (o con un solo clic en reintentar) y sin cerrar la sesión.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-059 · Demasiadas peticiones (429)
- **Ruta:** cualquier pantalla · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Entorno aislado. Ver UAT-SEG-085.
- **Pasos:**
  1. Lanzar muchas peticiones seguidas desde la consola hasta superar el límite (`for(let i=0;i<300;i++) fetch('/api/v1/auth/me')`).
  2. Pulsar un botón de la pantalla durante el bloqueo.
- **Esperado:**
  - La aplicación muestra un aviso legible de «demasiadas peticiones, inténtalo de nuevo en unos segundos» y recupera el funcionamiento sin recargar al pasar el minuto.
  - No se cierra la sesión ni se pierden los datos del formulario.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-060 · Errores del servidor (5xx)
- **Ruta:** cualquier pantalla · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Entorno aislado con una forma de provocar un 500 (con la base de datos de pruebas parada un momento).
- **Pasos:**
  1. Provocar el fallo y mirar el aviso en la pantalla.
  2. Mirar la respuesta en la pestaña Red.
- **Esperado:**
  - El aviso es general («Ha ocurrido un error, inténtalo de nuevo») en el idioma de la persona; no se ve la traza, la consulta ni el nombre de tabla.
  - La respuesta de la red solo dice «Internal Server Error».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-061 · Sesión caducada en mitad del trabajo
- **Ruta:** cualquier pantalla · **Rol:** employee (luis.vega) · **Tipo:** negativo
- **Precondición:** Sesión de Luis con un formulario a medio rellenar. Ver UAT-ENT-008.
- **Pasos:**
  1. En otro navegador cerrar las sesiones de Luis desde el administrador (UAT-SEG-039).
  2. Pulsar guardar en el formulario del primer navegador.
- **Esperado:**
  - La aplicación lleva a la pantalla de entrada con el aviso de sesión caducada y, tras entrar de nuevo, vuelve a la pantalla en la que estaba.
  - No se muestra ningún error técnico.
- **Resultado:** ☐ OK ☐ KO — notas:

## Aviso de actualización

### UAT-TRV-062 · El superadmin ve que hay una versión nueva
- **Ruta:** cabecera · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Una versión nueva disponible (o forzar el estado en pruebas desde Configuración → Actualizaciones, ver 21_plataforma_superadmin.md).
- **Pasos:**
  1. Entrar como `admin` y mirar la parte superior.
  2. Leer el aviso y pulsar el botón que lleva a Configuración → Actualizaciones.
  3. Pulsar «Cerrar» en el aviso y recargar la página.
- **Esperado:**
  - Aparece «Hay una versión nueva de la plataforma ({ultima}); la instalada es la {instalada}.» con un botón que abre Actualizaciones.
  - «Cerrar» lo oculta durante la sesión del navegador y vuelve a salir en una sesión nueva.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-063 · Solo quien puede actualizar ve el aviso
- **Ruta:** cabecera · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** Aviso activo para el superadmin (UAT-TRV-062).
- **Pasos:**
  1. Entrar como `ana.torres` y como `luis.vega` y mirar la cabecera.
  2. Probar la ruta de actualizaciones: `curl -s -i -b jar_ana $BASE/api/v1/actualizaciones/estado` (usar la ruta que muestre la pantalla de Actualizaciones).
- **Esperado:**
  - Ni Ana ni Luis ven el aviso (la capacidad `plataforma.actualizaciones` es solo del superadmin).
  - La API responde 403 `capacidad_requerida`.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-064 · Actualización obligatoria
- **Ruta:** cabecera · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Una versión marcada como obligatoria.
- **Pasos:**
  1. Entrar como `admin` y leer el aviso.
  2. Buscar el botón «Cerrar».
- **Esperado:**
  - El texto empieza por «Actualización obligatoria: …» y no ofrece «Cerrar»; solo el botón para ir a Actualizaciones.
- **Resultado:** ☐ OK ☐ KO — notas:

## Atajos y búsqueda global

### UAT-TRV-065 · Atajos de teclado iguales en todas las pantallas
- **Ruta:** cualquier pantalla · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sesión de Ana. Los atajos concretos están en UAT-ENT-095 a UAT-ENT-099.
- **Pasos:**
  1. Abrir la ayuda de atajos (el atajo de ayuda o el menú del usuario).
  2. Probar tres atajos distintos en cinco pantallas diferentes.
  3. Escribir en un campo de texto una letra que sea atajo.
- **Esperado:**
  - Cada atajo hace lo mismo en todas las pantallas; la lista de ayuda coincide con lo que funciona.
  - Con el foco en un campo de texto, las letras escriben y no disparan atajos.
  - Los atajos no chocan con los del navegador ni con los lectores de pantalla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-066 · Búsqueda global desde cualquier pantalla
- **Ruta:** cabecera y `/search` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sesión de Ana. El detalle está en UAT-ENT-073 a UAT-ENT-079; el aislamiento entre empresas en UAT-SEG-053.
- **Pasos:**
  1. Desde tres pantallas distintas abrir la búsqueda con Ctrl o Cmd + K.
  2. Buscar el nombre de un proyecto y abrir un resultado con teclado.
  3. Repetir en los tres idiomas.
- **Esperado:**
  - La búsqueda se abre igual desde cualquier pantalla, se recorre con flechas y se abre con Intro; los resultados se agrupan por tipo con su nombre (nunca ids).
  - Los textos de la ventana salen en el idioma de la persona.
- **Resultado:** ☐ OK ☐ KO — notas:

## Observabilidad del administrador

### UAT-TRV-067 · Acceso a Grafana y a los seis cuadros de mando
- **Ruta:** `http://localhost:3001` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Pila de observabilidad levantada con el `setup` (Grafana, Prometheus, Alertmanager). Credenciales de Grafana (`GRAFANA_ADMIN_USER` y `GRAFANA_ADMIN_PASSWORD` del `.env`).
- **Pasos:**
  1. Abrir `http://localhost:3001` y entrar.
  2. Abrir la lista de cuadros de mando.
  3. Abrir cada uno: Plataforma, Negocio por empresa, Seguridad, IA, Service desk y SLA, Riesgo y vulnerabilidades.
  4. Intentar entrar con la contraseña por defecto de Grafana (`admin`/`admin`).
- **Esperado:**
  - Existen los seis cuadros de mando y todos muestran datos sin paneles en error («No data» solo en lo que no se ha usado todavía).
  - La contraseña por defecto no funciona (se usa la del `.env`).
  - Los cuadros de mando por empresa usan la etiqueta de empresa por nombre, nunca el identificador.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-068 · Métricas protegidas
- **Ruta:** `/metrics` · **Rol:** sin sesión · **Tipo:** seguridad
- **Precondición:** Instalación con `METRICS_AUTH_TOKEN` configurado.
- **Pasos:**
  1. `curl -s -i $BASE/metrics` desde el exterior.
  2. Desde la red interna del contenedor, `curl -s -i -H "Authorization: Bearer <METRICS_AUTH_TOKEN>" http://api:8000/metrics` y sin cabecera.
  3. Buscar en la salida etiquetas con nombres de personas, correos o IP.
- **Esperado:**
  - Desde fuera 404 (nginx no publica la ruta); dentro, sin token 401 y con token 200.
  - Las métricas no contienen datos personales ni ids de personas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-069 · Alertas de plataforma
- **Ruta:** Prometheus `http://localhost:9090/alerts` y Alertmanager `http://localhost:9093` · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Pila de observabilidad levantada.
- **Pasos:**
  1. Abrir la lista de alertas de Prometheus y leer las reglas cargadas (por ejemplo `ApiCaida`, `ConsultasEnBucle`).
  2. En un entorno aislado, parar la API unos minutos y mirar la alerta `ApiCaida`.
  3. Volver a arrancarla.
- **Esperado:**
  - Las reglas del repositorio aparecen cargadas, sin errores de sintaxis.
  - La alerta pasa a «pendiente» y luego a «disparada» y llega a Alertmanager; al recuperarse se resuelve.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-070 · Cuadro de mando de seguridad refleja la actividad
- **Ruta:** Grafana → cuadro «Seguridad» · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** seguridad
- **Precondición:** Haber provocado fallos de acceso (UAT-SEG-004 y UAT-SEG-048) y respuestas 401/403 (UAT-SEG-092).
- **Pasos:**
  1. Abrir el cuadro de mando «Seguridad» y fijar el rango en la última hora.
  2. Comparar los logins fallidos, bloqueos, 401 y 403 con lo provocado.
  3. Mirar las alertas `LoginsFallidosEnRafaga` y `Respuestas401o403Altas`.
- **Esperado:**
  - Los contadores reflejan lo provocado (no hay cero absoluto con actividad real ni cifras inventadas).
  - Las alertas se disparan al superar sus umbrales.
  - Las etiquetas no tienen nombres de usuario ni IP.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-071 · Estado del sistema dentro de la aplicación
- **Ruta:** Configuración → Sistema → Estado del sistema · **Rol:** admin (usuario `admin`, superadmin) · **Tipo:** funcional
- **Precondición:** Sesión de superadmin.
- **Pasos:**
  1. Abrir Estado del sistema y Configuración → Alertas y métricas.
  2. Leer los servicios (base de datos, caché, colas, almacenamiento, IA) con su estado.
  3. Como `luis.vega` intentar abrir las mismas pantallas.
- **Esperado:**
  - Cada servicio sale con su estado (correcto o con error) y con textos legibles, sin ids ni cadenas de conexión.
  - Luis no ve las pantallas (acceso denegado, UAT-TRV-055).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-072 · Localizar peticiones lentas
- **Ruta:** terminal · **Rol:** responsable del UAT (acceso al repositorio) · **Tipo:** rendimiento
- **Precondición:** Tráfico generado (UAT-TRV-049). Entorno aislado.
- **Pasos:**
  1. Ejecutar `make consultas-lentas` (o el comando equivalente de `docs/OBSERVABILIDAD.md`).
  2. Leer las rutas más lentas y con más consultas.
- **Esperado:**
  - La salida lista rutas por plantilla (sin ids), su tiempo y su número de consultas, y coincide con lo medido en UAT-TRV-049.
  - Ninguna ruta de la lista supera el presupuesto sin una incidencia abierta.
- **Resultado:** ☐ OK ☐ KO — notas:

## Ayuda (manual de usuario)

### UAT-TRV-073 · La ayuda de la pantalla en la que estoy
- **Ruta:** `/ayuda`, `/ayuda/:pagina` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Sesión iniciada.
- **Pasos:**
  1. En «Facturas», pulsar el botón «Ayuda» de la barra superior.
  2. Seguir un enlace a una pantalla y otro a otra página del manual.
  3. Buscar «aprobar horas» y abrir el resultado.
  4. Pulsar «Imprimir».
- **Esperado:**
  - Se abre en otra pestaña «Facturas y cobros», con sus capturas y los nombres de los botones como en la aplicación.
  - Los enlaces llevan a su sitio; el resultado abre su apartado.
  - Se imprime solo la página, sin menús.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-074 · La ayuda según el papel y el idioma
- **Ruta:** `/ayuda`, `/ayuda/:pagina` · **Rol:** employee (luis.vega) · **Tipo:** permisos
- **Precondición:** Sesión iniciada.
- **Pasos:**
  1. Abrir «Ayuda» y mirar el índice.
  2. Escribir en la dirección `/ayuda/flujo-oportunidad-a-cobro`.
  3. Cambiar el idioma a inglés y a chino.
- **Esperado:**
  - El índice no lista páginas de finanzas y la dirección escrita a mano dice que la página no existe o no está disponible.
  - Textos, botones y capturas salen en el idioma elegido.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-076 · El manual cubre todas las pantallas
- **Ruta:** `/ayuda` · **Rol:** superadmin (admin) · **Tipo:** funcional
- **Precondición:** Sesión iniciada con una empresa elegida.
- **Pasos:**
  1. Recorrer el menú y varias secciones de «Configuración» pulsando «Ayuda» en cada una.
  2. Repetir como pm (ana.torres) y como employee (luis.vega).
- **Esperado:**
  - Siempre se abre la página que explica esa pantalla, nunca la portada.
  - Cada uno ve en el índice solo las páginas de lo que puede usar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-075 · Formularios con campos opcionales en blanco
- **Ruta:** `/contracts`, `/deliverables`, `/risks`, `/training` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Un proyecto y un cliente.
- **Pasos:**
  1. Crear un elemento en cada pantalla rellenando solo lo obligatorio, sin fechas opcionales.
  2. Editar uno que tenga fecha de fin y borrarla.
- **Esperado:**
  - Todos se guardan; las fechas en blanco salen como «—».
  - Al borrar una fecha, se queda sin fecha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-077 · Cifras con la coma del idioma
- **Ruta:** `/profitability`, `/resources`, `/work-dashboard`, `/projects`, `/risk-scores` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** idioma castellano; datos de la demo. PENDIENTE 110.
- **Pasos:**
  1. Abrir cada pantalla y mirar márgenes, CPI/SPI, horas y cargas.
  2. Cambiar el idioma a inglés y repetir.
- **Esperado:**
  - En castellano: «35,8 %», «1,00», «12,5h»; nunca «35.8». En inglés, con punto («35.8 %»); en chino, con punto.
  - Sin dato sale «—», no «NaN» ni «undefined».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-078 · El contador del menú se lee en los seis temas
- **Ruta:** menú lateral (contador de un grupo) · perfil → Apariencia · **Rol:** admin · **Tipo:** accesibilidad
- **Precondición:** un grupo del menú con contador. PENDIENTE 111.
- **Pasos:**
  1. Elegir los temas slate, midnight, claro, oscuro, freight y alto contraste y mirar el contador en cada uno.
  2. Mirar también las migas de pan, el pie de la pantalla de entrada y el separador de migas del portal.
- **Esperado:**
  - El número del contador se lee en todos (contraste ≥ 4,5:1; antes 1:1 en slate, invisible).
  - Los separadores y textos de pie se leen igual que el resto del texto secundario.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-079 · Fallo al subir auditorías hechas sin conexión: se avisa
- **Ruta:** `/audits` (PWA sin conexión) · **Rol:** auditor · **Tipo:** negativo
- **Precondición:** una auditoría rellenada sin conexión pendiente de subir; el servidor rechaza la subida (p. ej. la auditoría se cerró mientras tanto o el servicio está caído). PENDIENTE 153.
- **Pasos:**
  1. Volver a tener red.
- **Esperado:**
  - Sale un aviso «N auditorías hechas sin conexión no se han podido subir: siguen guardadas en este navegador…» (inglés y chino también) y el contador de pendientes sigue mostrándolas.
  - Antes no salía nada y parecía que se habían subido.
- **Resultado:** ☐ OK ☐ KO — notas:

## Menú por rol y pantallas estrechas (PENDIENTE 143 y 144, 22-12-2026)

### UAT-TRV-080 · Menú lateral corto: «Lo esencial», categorías del rol y «Más»
- **Ruta:** menú lateral, espacio «Todo», barra ancha (≥ 1280 px) · **Rol:** pm (ana.torres), employee (luis.vega), admin · **Tipo:** funcional
- **Precondición:** la persona no tiene menú propio («Personalizar menú» → «Restablecer») y su rol no tiene menú por defecto en Configuración › «Menú por defecto».
- **Pasos:**
  1. Entrar con cada rol y contar lo que se ve en el menú sin desplegar nada.
  2. Abrir «Más» y desplegar sus categorías.
  3. Abrir una pantalla de «Lo esencial» (p. ej. «Proyectos») y después una que solo está dentro de «Más» (p. ej. Service Desk para la pm).
  4. Buscar con ⌘K una pantalla de «Más» y abrirla.
- **Esperado:**
  - Arriba «Lo esencial» con las pantallas del día a día del rol; debajo sus categorías principales y «Más». Como mucho 15 entradas (pm 14, empleado 13, admin 14).
  - Dentro de «Más» están todas las demás categorías con todas sus pestañas: no falta ninguna pantalla que el rol pudiera abrir antes.
  - Al abrir una pantalla de «Lo esencial» no se despliega además su categoría; al abrir una de «Más», «Más» se abre solo con su categoría desplegada.
  - Textos en es/en/zh («Lo esencial», «Más»); ningún identificador técnico.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-081 · El menú corto respeta el menú propio y el del rol
- **Ruta:** menú lateral → «Personalizar menú»; Configuración › «Menú por defecto» · **Rol:** pm; admin · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Como pm, ocultar «Bandeja de entrada» en «Personalizar menú» y subir «Clientes y finanzas» al principio. Pulsar «Hecho».
  2. Como admin, fijar un menú por defecto para el rol employee con una pestaña oculta; entrar como employee sin menú propio.
  3. Plegar la barra a iconos (⌘B) y elegir un espacio de trabajo concreto (p. ej. «Proyectos»).
- **Esperado:**
  - La pestaña oculta tampoco sale en «Lo esencial»; las categorías principales siguen el orden elegido. Ocultar no quita el acceso (⌘K la abre).
  - El employee ve el menú por defecto de su rol aplicado igual. Los permisos no cambian.
  - Con la barra a iconos o un espacio de trabajo concreto se ven todas las categorías como antes (sin «Lo esencial» ni «Más»).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-TRV-082 · Pantallas en teléfono (360×740) y anchos de la escala
- **Ruta:** `/work-dashboard`, `/tasks`, `/time`, `/absences`, `/expenses`, `/projects`, `/service-desk`, `/budgets`, `/chat` · **Rol:** employee y pm · **Tipo:** funcional
- **Precondición:** navegador con la vista de dispositivo a 360×740 (o un teléfono). Alternativa automática: `python scripts/e2e.py --movil`.
- **Pasos:**
  1. Abrir cada pantalla y el menú (botón del menú, primero de la barra).
  2. Repetir a 768, 1024, 1280 y 1440 px de ancho.
- **Esperado:**
  - A 360 px nada se sale por la derecha ni se monta; los formularios van a una columna; el menú es superpuesto con «Lo esencial» arriba.
  - A 768/1024/1280/1440 px las pantallas se ven igual que antes del cambio (los puntos de corte solo se movieron en anchos intermedios no habituales).
- **Resultado:** ☐ OK ☐ KO — notas:
