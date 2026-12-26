# contecflow — Manual funcional (uso de la aplicación)

Antes era la «Parte B» del [README](../README.md) (PENDIENTE 155, 22-12-2026: el README queda como guía de implantación y operación). Para cada módulo: qué es, para quién, cómo se usa paso a paso y consejos. Roles y capacidades, glosario y preguntas frecuentes siguen en el [README](#42-roles-y-capacidades). El manual dentro de la aplicación (`/ayuda`) es la versión por tipo de persona, en es/en/zh.


---

## 17. Primeros pasos: entrar, navegar, menú e idiomas

Esta sección es para cualquier persona que use la aplicación de gestión (la de los operadores). El portal de clientes tiene su propia entrada y sus propios idiomas: ver [29. Portal de clientes](#29-portal-de-clientes).

En este manual se usan los nombres de los roles base: administración (`admin`), PM (`pm`), jefe de equipo (`team_lead`), RR. HH. (`hr`), empleado (`employee`) y externo (`subcontractor`). Lo que abre cada uno está en [42. Roles y capacidades](#42-roles-y-capacidades).

### 17.1 Iniciar sesión

**Qué es.** La pantalla de entrada (`/login`). Admite usuario y contraseña, verificación en dos pasos (MFA), passkey y, si la empresa lo tiene configurado, inicio de sesión único (SSO).

**Para quién.** Todas las personas con cuenta de operador.

**Cómo se usa.**

1. Escribe tu **Usuario o correo electrónico** y la contraseña, y pulsa el botón **Acceder a …** (lleva el nombre de la aplicación).
2. Si la empresa tiene SSO, verás botones **Continuar con …** (uno por proveedor) encima de «o con credenciales». Con SSO la contraseña la gestiona tu proveedor, no la aplicación.
3. Si tienes passkey, puedes usar **Entrar con passkey** en lugar de la contraseña.
4. Si tu cuenta pide un segundo paso, introduce el código de 6 dígitos del autenticador (o uno de tus códigos de respaldo, de 8 caracteres) y pulsa **Verificar código**. Puedes marcar **Recordar este dispositivo**. Desde ese paso también se puede **Usar mi passkey**.
5. Tras entrar, la aplicación te lleva a tu página de inicio:
   - **Panel de proyectos** (`/projects-dashboard`) si puedes ver la salud del portfolio (administración, PM, jefe de equipo);
   - si no, **Panel de equipo** (`/team-dashboard`) si gestionas personas (RR. HH.);
   - si no, **Mi panel de trabajo** («Mi día», `/work-dashboard`).

**Olvidé la contraseña.** Pulsa **¿Olvidaste tu contraseña?**, escribe tu correo o usuario y pulsa **Enviar enlace**. Si la cuenta existe, llega un correo con un enlace que abre `/reset-password`. La respuesta es la misma exista o no la cuenta, para no revelar quién tiene acceso.

**Consejos.**

- Activa MFA desde tu perfil: **Perfil › Seguridad › Activar MFA** (lleva a Configuración › «Mi verificación en dos pasos», `/settings/mfa`). Las passkeys se gestionan en la misma pestaña.
- Las reglas de contraseña, bloqueo y caducidad de sesión las fija la empresa: [docs/seguridad/politicas_de_cuenta.md](seguridad/politicas_de_cuenta.md).

### 17.2 Elegir la empresa activa

La forma de elegir empresa depende de cómo esté instalada la aplicación (ajuste de instalación `TENANT_ENTRY_MODE`, ver [7. Multiempresa y aislamiento de datos](GUIA_DE_IMPLANTACION.md#7-multiempresa-y-aislamiento-de-datos)):

| Modo | Qué ve la persona |
|---|---|
| `email_selector` (por defecto) | Correo y contraseña. Si perteneces a varias empresas, la entrada pregunta «¿En cuál quieres entrar?». Después puedes cambiar desde el **selector de empresa** de la barra superior. |
| `subdomain` | La dirección web decide la empresa. No hay selector. |
| `org_field` | La pantalla de entrada pide el código de la **Empresa**. No hay selector. |

El selector de la barra superior solo aparece en el modo `email_selector` y si perteneces a dos o más empresas activas. Cambiar de empresa abre una sesión nueva y recarga la página: no queda nada de la empresa anterior en pantalla.

### 17.3 La pantalla: barra superior y menú lateral

**Barra superior** (de izquierda a derecha):

| Elemento | Para qué |
|---|---|
| Miga de pan | Dónde estás: categoría › pantalla › detalle (en una ficha de proyecto, su nombre). |
| **Buscar...** (`Ctrl+K`, `⌘K` en Mac) | Búsqueda global (ver 17.5). |
| **+** («Crear nuevo») | Alta rápida: tarea, horas, ticket, factura, cliente, contrato, riesgo, gasto, proyecto. Solo salen las opciones que tu rol puede abrir. |
| **Nexus** | Asistente de IA en un panel lateral (`Ctrl+I`). Ver [38. Inteligencia artificial](#38-inteligencia-artificial). |
| Micrófono | Comando de voz: imputar, crear ticket o tarea, consultar. |
| Chat | Panel flotante del chat, con contador de no leídos. Ver [37](#37-colaboración-chat-llamadas-y-reuniones). |
| Campana | Avisos sin leer (ver 17.6). |
| Calendario | Abre `/calendar` (si tu rol lo abre). |
| Cuaderno | Notas rápidas de «Mi cuaderno» desde cualquier pantalla (ver [19](#19-mi-cuaderno)). |
| Cronómetro | Solo si tienes uno en marcha: tiempo transcurrido, proyecto y tarea; lleva a `/timer`. |
| Bandeja | Solo si hay pendientes: suma de alertas y aprobaciones; lleva a `/inbox`. |
| Selector de empresa | Ver 17.2. |
| Tu nombre | Abre tu perfil (ver 17.7). El icono de al lado cierra la sesión. |

Solo hay un panel de la barra abierto a la vez: abrir uno (búsqueda, IA, chat, perfil…) cierra el anterior.

**Menú lateral.** Agrupa las pantallas en categorías:

| Categoría | Panel al que lleva su nombre |
|---|---|
| Mi trabajo | Mi panel de trabajo (`/work-dashboard`) |
| Proyectos y planificación | Panel de proyectos (`/projects-dashboard`) |
| Equipo y personas | Panel de equipo (`/team-dashboard`) |
| Clientes y finanzas | Resumen financiero (`/finance-dashboard`) |
| Soporte e ITSM | Estado del soporte (`/support-dashboard`) |
| Analítica y BI | Executive Dashboard (`/executive`) |
| IA y Automatización | (sin panel: el nombre despliega la lista) |
| Configuración | Configuración (`/settings`) |

- Pulsar el nombre o el icono de una categoría abre su panel; la flecha despliega o pliega sus pestañas. Si tu rol no abre el panel, el nombre solo despliega.
- Solo se abre una categoría a la vez (acordeón).
- Arriba del menú, **Espacio de trabajo** filtra las categorías: Todo, Trabajo, Proyectos, Equipo, Finanzas, Soporte, Analítica, IA, Config. Se recuerda en ese navegador.
- Cada persona solo ve las pantallas que su rol permite. La misma regla protege la ruta: pedir por URL una pantalla no permitida lleva a `/403`.
- `Ctrl+B` (`⌘B` en Mac) pliega o despliega el menú. Por debajo de 1280 px se pliega solo; por debajo de 1024 px se abre con el botón de menú o deslizando el dedo a la derecha.
- Toda la configuración está en una sola entrada, **Configuración** (`/settings/<sección>`), con buscador propio. Mapa completo en [41. Configuración: mapa de secciones](#41-configuración-mapa-de-secciones).

### 17.4 Menú personalizable

**Qué es.** Cada persona puede ordenar las categorías del menú, ordenar las pestañas de cada categoría y ocultar las que no usa. El administrador fija el menú de partida de cada rol.

**Para quién.** Personalizar el propio menú: cualquiera con sesión. Menú por defecto de los roles: administración (capacidad `org.administrar`).

**Cómo se usa (tu menú).**

1. Pulsa **Personalizar menú** al pie del menú lateral, o **Perfil › Apariencia › Menú lateral › Personalizar menú**.
2. Reordena las categorías arrastrándolas o con los botones subir y bajar.
3. Abre una categoría para ver sus pestañas: la casilla oculta o muestra cada una, y subir/bajar cambia su orden (las pestañas no se arrastran, a propósito: así funciona igual con teclado y en pantallas táctiles).
4. Los cambios se guardan al momento en el servidor y te siguen en cualquier equipo. Pulsa **Hecho** para salir.
5. **Restablecer** borra tu menú y vuelves al de tu rol. El pie indica si usas «tu propio menú» o «el menú de tu rol».

**Cómo se usa (menú por defecto de un rol).**

1. Ve a **Configuración › Personas y jornada › Menú por defecto** (`/settings/menu-por-defecto`).
2. Elige el rol, ordena y oculta como arriba, y pulsa **Guardar**.
3. **Volver al de fábrica** quita el menú propio del rol.

Cada cambio queda en la auditoría (antes y después, IP y navegador).

**Consejos.**

- Ocultar no quita permisos: lo oculto se sigue abriendo por URL, desde la miga de pan y con la búsqueda `Ctrl+K`. Y ocultar nunca da acceso a nada que tu rol no tenga.
- Las pantallas nuevas que lleguen con una actualización salen al final y visibles.
- Si ocultas todas las pestañas de una categoría, la categoría desaparece; se recupera desde **Personalizar menú**.

**Más detalle.** [docs/CONFIGURACION.md](CONFIGURACION.md) (apartado «Menú lateral personalizable»).

### 17.5 Búsqueda global y atajos de teclado

**Búsqueda global.** `Ctrl+K` (`⌘K` en Mac) o el cuadro **Buscar...** de la barra superior.

- Busca proyectos, tareas, tickets, personas, facturas, oportunidades y páginas de tu cuaderno (solo las tuyas o las compartidas contigo).
- Sin texto, muestra accesos rápidos (nueva tarea, imputar horas, nuevo ticket, proyectos, cronómetro, calendario, gastos, configuración), filtrados por lo que tu rol puede abrir.
- Flechas arriba/abajo para moverte, `Intro` para abrir, `Esc` para cerrar. Con dos o más letras, `Intro` sin elegir resultado abre la página completa de búsqueda (`/search`, «Buscar»).

**Atajos de teclado** (pulsa `?` fuera de un campo de texto para verlos en pantalla):

| Atajo | Qué hace |
|---|---|
| `Ctrl+K` / `⌘K` | Búsqueda global |
| `Ctrl+I` / `⌘I` | Asistente de IA (Nexus) |
| `Ctrl+B` / `⌘B` | Mostrar u ocultar el menú lateral |
| `?` | Ver los atajos |
| `Esc` | Cerrar la ventana o el panel abierto |
| `G` y luego `T` | Ir a Tareas (`/tasks`) |
| `G` y luego `P` | Ir a Proyectos (`/projects`) |
| `G` y luego `I` | Ir a Imputar horas (`/imputar`) |
| `G` y luego `S` | Ir a Service Desk (`/service-desk`) |

Los atajos `G` + letra funcionan fuera de los campos de texto, sin `Ctrl`/`Alt`, con la segunda tecla en menos de 1,5 s, y solo llevan a páginas que tu rol puede abrir; la ventana de atajos solo muestra esas (`components/layout/atajosDeTeclado.ts`; hasta el 23-11-2026 se anunciaban y no hacían nada). Algunas pantallas tienen atajos propios: en el tablero de **Tareas**, `/` lleva al buscador; en el **Planificador visual**, `Esc` cancela y `Supr` borra la reserva elegida.

**Teclado y accesibilidad.** `Tab` recorre la pantalla y un contorno del color de acento marca dónde estás. En una fila de pestañas, las flechas cambian de pestaña e `Inicio`/`Fin` van a la primera y la última. Al principio de cada página hay un enlace oculto **Ir al contenido**. Con el menú plegado, las flechas entran en el desplegable de cada categoría y `Esc` vuelve al icono.

### 17.6 Campana de avisos y bandeja

- La **campana** cuenta los avisos sin leer (y, para administración, PM y RR. HH., las alertas sin leer). Al abrirla muestra los últimos 8, con **Marcar todas** y **Ver todas** (lleva a **Bandeja de entrada › Notificaciones**).
- Se actualiza en tiempo real; si la conexión en vivo no está disponible, consulta cada poco.
- Qué avisos recibes y por qué canal (aplicación o correo) se elige en **Perfil › Avisos**, con la opción de recibir cada día un resumen por correo de los avisos sin leer.
- La bandeja completa se describe en [18.2](#182-bandeja-de-entrada).

### 17.7 Perfil de usuario

Se abre pulsando tu nombre en la barra superior. Tiene cinco pestañas:

| Pestaña | Qué contiene |
|---|---|
| **Perfil** | Correo, nombre, apellidos, cargo, teléfono y URL del avatar. **Guardar perfil**. |
| **Apariencia** | Tema, color de acento, densidad y menú lateral (ver 17.8). **Guardar apariencia**. |
| **Idioma** | Idioma de la interfaz (ver 17.9). **Guardar idioma**. |
| **Seguridad** | Último acceso, estado de MFA, cambio de contraseña (no con SSO), MFA y passkeys. |
| **Avisos** | Cada tipo de aviso por aplicación y por correo, y resumen diario. |

La nueva contraseña debe tener al menos 8 caracteres y coincidir en los dos campos; la empresa puede exigir más (ver [8. Seguridad](GUIA_DE_IMPLANTACION.md#8-seguridad)).

### 17.8 Apariencia y accesibilidad

En **Perfil › Apariencia**:

- **Tema de color:** Freight Pro (el principal), Oscuro clásico, Midnight, Slate, Claro, **Alto contraste** o **Sistema** (sigue al sistema operativo). Se aplica al pulsarlo.
- **Color de acento:** el del tema («Acento del tema»), uno de los predefinidos o uno a medida.
- **Densidad:** Compacta, Normal o Confortable.
- Pulsa **Guardar apariencia** para que se conserve en el servidor; si no, se pierde al recargar.

La guía de diseño, con el contraste medido de cada tema, está en [docs/GUIA_DE_DISENO.md](GUIA_DE_DISENO.md).

### 17.9 Idiomas

**Idiomas de la aplicación de gestión:** español, inglés y chino (`es`, `en`, `zh`). Son los únicos que se ofrecen a los operadores, completos y mantenidos.

**Idiomas del portal de clientes:** ocho (español, inglés, francés, alemán, portugués, italiano, polaco y chino). Ver [29. Portal de clientes](#29-portal-de-clientes).

**Cómo se cambia el idioma.**

1. **Perfil › Idioma**, elige el idioma y pulsa **Guardar idioma**.
2. Se guarda en el servidor (te sigue en otros equipos) y en el navegador. La navegación cambia al instante; el contenido de las páginas se traduce según se carga.

**Qué idioma se usa (una sola cadena, igual en la aplicación, el portal y el servidor; 10-12-2026).**
1. El que **elegiste a mano** en Perfil › Idioma: siempre manda y siempre lo puedes cambiar.
2. Si no elegiste, el de tu **navegador**, si es uno de los que se ofrecen (por ejemplo: la empresa está en España
   pero tu navegador en inglés → inglés).
3. Si tampoco, el **de la empresa** (**Configuración › Empresa y marca › General**, idioma por defecto).
4. Y si no, el **de la instalación** (`DEFAULT_LANGUAGE`, de fábrica inglés).

**Idioma de correos, PDF y textos generados.** Lo que el servidor genera para ti mientras usas la aplicación sale en
el idioma de tu interfaz. Lo que escribe a otra persona (avisos, correos) sale en el idioma explícito del
destinatario (por ejemplo, el del cliente o del ticket) o en el de su cadena: lo que eligió, el de su empresa y el de
la instalación (el navegador de quien escribe no cuenta).

**Fechas.** Siguen el idioma de la interfaz: `02/11/2026` en español, `11/02/2026` en inglés, `2026/11/02` en chino.

**Para administración.**

- **Configuración › IA e idiomas › Idiomas**: idiomas activos del operador y del portal, y textos de la interfaz personalizados por la empresa (se aplican a todos sus usuarios).
- **Configuración › IA e idiomas › Traducción**: traducción automática de mensajes entre personas que escriben en idiomas distintos (tickets, chat, base de conocimiento). Ver [docs/SERVICE_DESK.md](SERVICE_DESK.md).

### 17.10 Exportar a Excel

En las pantallas con una lista (tareas, proyectos, facturas, aprobaciones, tickets…) la cabecera tiene el botón **Exportar Excel** («Exportar la lista a Excel»). Descarga en formato `.xls` lo que se ve en ese momento, con los filtros aplicados. Si la lista está vacía, el fichero trae solo las cabeceras. Los paneles, el Gantt, los tableros y los formularios no tienen este botón.

Para exportaciones de datos completas (no solo lo visible) está **Exportación de datos** (`/exports`), ver [33. BI y analítica](#33-bi-y-analítica).

---

## 18. Mi trabajo y Mi día

La categoría **Mi trabajo** del menú reúne lo del día a día de cada persona: Mi panel de trabajo, Bandeja de entrada, Tareas, Tiempo, Asistente de reuniones, Mi cuaderno, Ausencias, Horas extra, Documentos, Gastos, Aprobaciones y Mis equipos y licencias (más los portales de proveedor y de departamento para quien los tiene). Esta sección cubre el panel, la bandeja, las tareas, el calendario y los documentos. El resto:

| Pantalla | Dónde se explica |
|---|---|
| Tiempo (`/time`) | [21. Imputaciones y partes de horas](#21-imputaciones-y-partes-de-horas) |
| Ausencias (`/absences`), Horas extra (`/overtime`) | [22. Ausencias](#22-ausencias), [21.5](#215-horas-extra-y-trabajo-fuera-de-horario) |
| Mi cuaderno (`/notebook`) | [19. Mi cuaderno](#19-mi-cuaderno) |
| Asistente de reuniones (`/meetings-ai`) | [37.3](#373-asistente-de-reuniones) |
| Gastos (`/expenses`) | [32. Finanzas](#32-finanzas-facturación-gastos-rentabilidad-y-presupuestos) |
| Aprobaciones (`/approvals`) | [36. Aprobaciones](#36-aprobaciones) |
| Mis equipos y licencias (`/my-equipment`) | [26. Licencias y activos (ALM)](#26-licencias-y-activos-alm) |

### 18.1 Mi día (Mi panel de trabajo)

**Qué es.** El resumen personal del día (`/work-dashboard`): tareas abiertas y vencidas, horas de la semana y del mes, aprobaciones que esperan tu decisión, gastos y ausencias pendientes. Solo lectura.

**Para quién.** Cualquiera con sesión. Es la página de inicio de empleados y externos.

**Cómo se usa.**

1. Revisa las tarjetas: **tareas abiertas**, **tareas vencidas**, **horas esta semana**, **horas este mes**, **aprobaciones** que te esperan y **gastos pendientes**. Cada tarjeta lleva a la lista filtrada (por ejemplo, tus tareas abiertas en `/tasks`).
2. Los dos indicadores muestran tus horas de la semana frente a tu objetivo (tu capacidad semanal; 40 h si no tienes) y el porcentaje de tareas terminadas.
3. Debajo: resumen de actividad, tendencia mensual de horas y el bloque **Pendiente en mis notas** (casillas abiertas de tu cuaderno).
4. Accesos rápidos: **Imputar horas** (`/imputar`), **Nueva tarea** (`/tasks`), **Nuevo ticket** (`/service-desk`) y **Cronómetro** (`/time`).

**Consejos.** El acceso **Cronómetro** abre `/time` en la pestaña **Registrar**; para ir directo al cronómetro usa `/timer` o el cronómetro de la barra superior.

### 18.2 Bandeja de entrada

**Qué es.** Un único sitio para lo que te llega (`/inbox`). La pestaña activa queda en la URL (`/inbox?tab=…`).

**Para quién.** Cualquiera con sesión.

| Pestaña | Contenido |
|---|---|
| **Notificaciones** | Avisos de la aplicación y alertas del sistema. Cada uno abre su origen; las cifras filtran. Marcar uno o todos como leídos. |
| **Menciones** | Donde te han mencionado con `@`, con el texto entero y el enlace a la conversación. Marcar como leídas. |
| **Aprobaciones** | Lo que espera tu decisión (lo mismo que `/approvals`, ver [36](#36-aprobaciones)). |
| **Procesos** | Tus tareas de procesos BPM (si tienes la bandeja de procesos, ver [34](#34-bpm-procesos)). |
| **Mi cuaderno** | Casillas pendientes y etiquetas de tus notas (ver [19](#19-mi-cuaderno)). |

Los contadores de las pestañas usan la misma fuente que la campana, así que no discrepan. Las rutas antiguas `/notifications` y `/mentions` llevan a su pestaña.

**Una sola bandeja por dentro** (01-12-2026, migración 252, [docs/propuestas/DUPLICADOS.md](propuestas/DUPLICADOS.md) D-28):
los avisos de la campana, los del chat y del portal de clientes y las alertas (de proyecto, de recursos, de
imputación, de riesgo de software, de renovaciones del ALM y de monitorización) son filas de la misma tabla
(`notifications`) con su tipo (`canal`), su destinatario (persona interna o usuario del portal) y, en las alertas, su
estado (reconocida, resuelta) como atributos. Cada pantalla y cada ruta siguen enseñando solo lo suyo y con la misma
forma; la retención y el bloqueo legal de la campana no cambian de alcance.

### 18.3 Tareas

**Qué es.** La lista y el tablero de tareas de todos tus proyectos (`/tasks`), con filtros, edición en bloque, detalle, comentarios, documentos, campos personalizados y ayudas de IA. Desde el 30-11-2026 cada tarea tiene **un solo hilo de comentarios** (el de su ficha es el mismo que el de Menciones) y sus campos personalizados son los del proyecto más los de tarea de la empresa, en un solo sistema ([docs/propuestas/DUPLICADOS.md](propuestas/DUPLICADOS.md) D-02 y D-03).

**Para quién.** Cualquiera con sesión ve sus tareas. Editar: administración, PM, jefe de equipo y empleado. Crear: administración, PM y jefe de equipo. Borrar y configurar el tablero (carriles, límites WIP): administración y PM.

**Vistas** (selector de la cabecera; la elegida queda en la URL, `?view=`):

| Vista | Para qué |
|---|---|
| **Kanban** (por defecto) | Columnas por estado; arrastrar una tarjeta cambia su estado. Carriles por persona o prioridad, límite WIP por columna, alta rápida por columna y filtro por sprint (con proyecto elegido). Las tareas canceladas no salen en el tablero. |
| **Lista** | Tabla con selección múltiple y edición en bloque (estado, persona, prioridad). |
| **Tabla** | Tabla editable en línea (título, estado, persona, prioridad, horas, avance, fechas); columnas a elegir. |
| **Línea temporal** | Barras por fechas, con la ruta crítica y la línea base. |
| **Calendario** | Las tareas en un mes. |
| **Carga por persona** | Horas asignadas frente al horario de cada persona (con proyecto elegido). |

Las vistas de tabla, línea temporal, calendario y carga se pueden **guardar** con sus filtros; las guardadas pueden ser personales o compartidas (compartir es de administración y PM). Cada persona renombra, comparte y borra las suyas.

**Cómo se usa.**

1. Filtra por proyecto, estado, prioridad, persona, texto, «mías» o «vencidas». Los filtros van a la URL: puedes guardar el enlace.
2. **Nueva tarea**: título, proyecto, persona, prioridad (crítica, alta, media, baja), fechas, horas estimadas, etiquetas y descripción (con editor de IA).
3. Abre una tarea para editarla. Pestañas del detalle: detalle, comentarios (cada uno edita los suyos), documentos e **Historial** (movimientos entre columnas). El detalle enlaza proyecto, épica y sprint, y deja cambiar fase, avance y restricción de fechas. Los estados disponibles son los del flujo del proyecto. **Sugerir persona** y **Estimar esfuerzo** usan la IA.
4. **Auto-planificar** (administración y PM) propone fechas a las tareas sin planificar y las aplica si aceptas.

**Estados y transiciones permitidas.**

| Desde | Puede pasar a |
|---|---|
| Backlog | Por hacer, Cancelada |
| Por hacer | En curso, Hecha, Backlog, Cancelada |
| En curso | En revisión, Por hacer, Hecha, Bloqueada, Cancelada |
| En revisión | Hecha, En curso, Cancelada |
| Bloqueada | En curso, Por hacer, Cancelada |
| Hecha | En curso (reabrir) |
| Cancelada | (estado final) |

**Consejos.**

- Lista y tablero muestran las mismas tareas, hasta 500; si hay más, un aviso dice cuántas se ven («Se muestran N de M»). Filtra por proyecto para trabajar con listas grandes.
- En la edición en bloque, las tareas cuyo salto de estado no está permitido se saltan y el aviso las cuenta.
- `/` lleva al buscador del tablero.
- Los flujos de estados, tipos y campos de cada proyecto se configuran en **Configuración › Proyectos y trabajo** (`/settings/project-workflows`, `/settings/custom-fields`).

### 18.4 Calendario

**Qué es.** Vista mensual (`/calendar`) con vencimientos de tareas, hitos de proyecto, inicio y fin de sprints y ausencias. Se abre desde el icono de calendario de la barra superior.

**Para quién.** Personal interno (capacidad `colaboracion.ver`).

**Cómo se usa.** Cambia de mes con las flechas y filtra por tipo (todo, tarea, hito, sprint, ausencia). Cada evento abre su tarea, hito, sprint o ausencia, y «+N» enseña el día entero. No se crean ni editan eventos desde aquí.

**Consejos.** Carga como mucho 100 tareas por mes y los 20 sprints más recientes de la empresa. El calendario del chat (Google Calendar o Microsoft 365) es otro: ver [37](#37-colaboración-chat-llamadas-y-reuniones).

### 18.5 Documentos

**Qué es.** El gestor documental (`/documents`, nombre visible «Documentos»): árbol de carpetas con permisos que se heredan (y excepciones), tipos documentales con metadatos propios de la empresa, versiones con estado (borrador, en aprobación, vigente, obsoleta), clasificación de la información, papelera, retención y bloqueo legal, enlaces con fichas, aprobación, reserva para editar y resumen con IA. Desde el 30-11-2026 el backend está hecho (F1, migración `222_gestor_documental`) con su **índice y las preguntas con cita** (F2, migración `224_indice_de_conocimiento`) y sus **pantallas** (F3, sin migración). Manual técnico: [docs/DOCUMENTOS.md](DOCUMENTOS.md) (pantallas: §25).

**Para quién.** Personal interno (`documentos.ver`). Dirección y PM gestionan los tipos documentales y crean carpetas en cualquier sitio (`documentos.gestionar`); la dirección pone permisos en cualquier carpeta, ve y purga la papelera de la empresa y decide qué se hace con lo que vence (`documentos.administrar`). Dentro de cada carpeta y documento manda tu nivel: lector, editor o administrador.

**Cómo funciona.**

1. **Carpetas.** Cada empresa tiene su carpeta raíz y, dentro, «Proyectos» y «Clientes» con una carpeta por ficha. Un documento que subes sin carpeta va a la de su proyecto, a la de su cliente o a la raíz. Para subir a una carpeta concreta tienes que poder editarla.
2. **Permisos que se heredan.** Lo que se concede en una carpeta vale para todo lo que cuelga de ella (subcarpetas y documentos), a una persona, un rol, un departamento o un equipo. La carpeta más cercana manda. **Excepciones**: denegar a alguien en una subcarpeta, o cortar la herencia («no heredar»: desde ahí solo cuenta lo suyo). Lo que se concede o deniega en un documento gana a lo heredado. El autor de un documento siempre lo administra. La dirección y los miembros del proyecto lo ven sin concesión, salvo que sea **restringido**.
3. **Tipos documentales** (Contrato, Entregable, Propuesta, Procedimiento, Requisitos, Acta de reunión, Legal, Otro, y los que cree la empresa): nombre en castellano, inglés y chino, campos propios (texto, número, fecha, sí/no, lista, persona, enlace) con obligatorios, clasificación mínima, retención, qué hacer al vencer, si requieren aprobación (y con qué flujo) y cada cuántos meses se revisan.
4. **Versiones.** Si el documento o su tipo no piden aprobación, la versión que subes es la vigente y la anterior queda obsoleta. Si la piden, nace en borrador y va a aprobación (al flujo del tipo, o a quien administra el documento si no hay flujo); **quien la subió o la envió no la aprueba**. Aprobada, pasa a vigente; rechazada, vuelve a borrador. Cada versión guarda su huella SHA-256.
5. **Clasificación**: público, interno (por defecto), confidencial o restringido. Vale la más alta de la del documento, la de su carpeta y la mínima de su tipo. Lo que está por encima de «interno» no se manda a un proveedor de IA externo (el resumen con IA lo rechaza). Restringido: solo el autor y quien tenga concesión expresa.
6. **Papelera.** Borrar a la papelera (también una carpeta entera) no pierde nada: se restaura con lo que se tiró junto. Pasados 30 días (`DOCUMENTOS_PAPELERA_DIAS`) se purga sola, **salvo lo que tenga un bloqueo legal** (también por carpeta, que cubre toda su rama). **Archivar** sigue siendo otra cosa: el documento se conserva fuera de la lista.
7. **Retención y revisión.** Al vencer la retención (la mayor de la de su tipo y su carpeta), según el tipo el documento va a la papelera, queda pendiente de que la dirección decida (eliminar o conservar más días) o se conserva. Si el tipo pide revisión periódica, el autor recibe un aviso al vencer y marca «Revisado».
8. **Enlaces**: un documento se enlaza con proyectos, clientes, hitos, tareas, tickets, contratos, lecciones, gastos, presupuestos o artículos.
9. **Reservar** bloquea el documento para ti: nadie más puede subir versión, cambiar sus datos, moverlo, mandarlo a la papelera ni archivarlo hasta que lo **Liberes** o caduque la reserva (24 h por defecto, `DOCUMENT_CHECKOUT_HOURS`). Quien administra el documento puede **Forzar liberación**.
10. **Resumen con IA**: solo con texto extraíble y un proveedor configurado, y si la clasificación lo permite.
11. **Buscar y preguntar a los documentos (F2, 30-11-2026).** Cada versión vigente (o la última) se indexa sola al subirla: texto de PDF (y OCR de páginas escaneadas), Word, Excel, PowerPoint, OpenDocument, HTML y texto, en fragmentos que saben su página, párrafo u hoja. `GET /api/v1/conocimiento/buscar` busca por palabras y por significado **solo en lo que puedes leer** (el permiso se aplica antes de ordenar); `POST /api/v1/conocimiento/preguntar` responde **con cita exacta** (documento, versión, página o párrafo) o dice que no tiene información suficiente. Lo **confidencial o restringido nunca va a un proveedor de IA externo**: se responde con una IA local (Ollama) o se dan solo los extractos con su cita. Capacidad `conocimiento.preguntar` (personal interno). «Por significado» son vectores: los del modelo local (`requirements-ml.txt`, que instala `setup`; la imagen Docker no lo trae) o los del proveedor de IA que elija la empresa (`CONOCIMIENTO_VECTORES_PROVEEDOR`); sin pgvector se comparan en Python, y sin ningún modelo de vectores la búsqueda queda en texto completo y la respuesta lo dice (`modo: "texto"`). Detalle: [docs/DOCUMENTOS.md](DOCUMENTOS.md) §15-§24.

**F4 (30-11-2026): una sola búsqueda para todo el conocimiento.**

- **Qué entra en «Buscar y preguntar»**: además de los documentos, los artículos de la base de conocimiento del Service Desk, las páginas de la wiki, las lecciones aprendidas y, **solo si tú lo activas en cada cuaderno**, tus páginas de «Mi cuaderno». Cada resultado respeta el permiso de su pantalla: si no puedes abrir un artículo, una página o una lección, tampoco aparece ni se cita.
- **Papelera de carpetas**: la papelera tiene ahora *Documentos* y *Carpetas*. Si restauras un documento cuya carpeta sigue en la papelera, eliges **restaurar también la carpeta** o **dejarlo en la raíz**.
- **Valorar respuestas**: bajo cada respuesta, *Útil* / *No útil* (con un comentario si quieres). Una respuesta no útil, o una pregunta sin respuesta, queda como pregunta pendiente en la calidad de la base de conocimiento ([24.10](#2410-base-de-conocimiento-y-su-bucle-de-calidad)).
- **Marca de agua**: lo confidencial o superior (ajuste *Marca de agua desde* en Configuración › Documentos) se ve con tu nombre, correo, fecha y clasificación encima de la vista previa y se descarga en PDF con esa marca en cada página.
- **Configuración › Documentos** (dirección): *Salud del índice* (qué hay indexado, pendiente o fallido) y *Reindexar todo*.
- **Búsqueda general** (`/search`): grupo *Documentos* con lo del índice común; **Nexus Agent**: las citas se pulsan y abren el documento, el artículo, la página o la lección.
- Las fichas (proyecto, cliente, ticket, tarea) leen sus documentos por los **enlaces** del documento: un documento puede estar enlazado con varias fichas.

**F5 (30-11-2026): portal, vídeo y audio, y más protección.**

- **Vídeo y audio**: al subir una grabación se transcribe sola (con el reconocimiento de voz propio; lo confidencial, solo en un servidor de la empresa). Mientras tanto, la ficha dice *Transcripción pendiente*. Las respuestas citan el **minuto exacto** y, al pulsar la cita, el reproductor salta ahí. En la ficha ves la transcripción por fragmentos (pulsa uno para ir a ese momento), puedes pedir *Transcribir de nuevo* (si editas el documento) o *Borrar* la transcripción (si lo administras; la voz es un dato personal).
- **Marca de agua también en imágenes y documentos de Office** (estos bajan como PDF marcado). Lo confidencial o superior ya no tiene enlace directo de descarga: se baja desde la ficha, con tu sesión.
- **Portal de clientes**: en *Wiki y conocimiento*, pestaña **Preguntar**: el cliente pregunta en su idioma sobre lo que tiene publicado (base de conocimiento pública, wiki del portal y documentos del portal de sus proyectos) y la respuesta trae citas que se abren en el portal. Se activa o desactiva en Configuración › Documentos.
- **Nexus** numera todas las citas de una respuesta en una sola serie; **NexusAssist** (el panel lateral) cita también documentos, wiki, lecciones y cuaderno con [1], [2]… y abre el artículo de la KB que cita.
- **Hitos**: botón **Documentos** en cada hito, con su pestaña de documentos y subida directa.
- Detalle técnico: [docs/DOCUMENTOS.md](DOCUMENTOS.md) §27.

**Pantallas (F3, 30-11-2026).**

- **Explorador** (pestaña por defecto de `/documents`): árbol de carpetas a la izquierda («Todos los documentos» arriba; el candado marca una carpeta que corta la herencia). Sobre la lista: la ruta de la carpeta, su clasificación y sus acciones (**Nueva carpeta**; con nivel de administrador, **Ajustes** —nombre, tipo por defecto, clasificación, retención, heredar o no—, **Permisos**, **Mover** y **A la papelera**; las carpetas del sistema no se mueven ni se tiran). «Vinculado con» enseña los documentos de un proyecto o de un cliente. Filtros: buscador (título y etiquetas; con 3 letras o más, también **en el contenido** con la búsqueda híbrida, y cada resultado abre el documento en la página citada), tipo, clasificación, estado de la versión, etiquetas y vista lista o rejilla. Con documentos marcados: **Mover**, **Clasificar** y **A la papelera** (dice cuántos fueron bien y cuántos no).
- **Subir** (botón de la cabecera): fichero, título, carpeta, tipo (los campos de metadatos salen del tipo, con sus obligatorios), clasificación, etiquetas y aprobación. Si eliges confidencial o estrictamente confidencial, avisa de que no irá a una IA externa.
- **Ficha del documento** (panel lateral al pulsar uno): tipo, carpeta, clasificación efectiva, estado y reserva; **Descargar**, **Reservar/Liberar** (forzar, quien lo administra), **Resumen con IA** (desactivado si la clasificación no lo permite, con el aviso), **Mover** y **A la papelera**. Pestañas: **Vista previa** (un PDF abre la página citada), **Versiones** (estados; **Enviar a aprobación**, **Aprobar/Rechazar** —desactivado para quien subió la versión: separación de funciones— o el paso del flujo, **Retirar** la vigente, subir versión con nota), **Metadatos** (título, descripción, tipo y su formulario, clasificación propia frente a la efectiva, etiquetas, resumen con IA), **Acceso** («quién puede ver esto y por qué»: tu nivel y su motivo, el autor, las concesiones del documento —se dan y quitan aquí, con «denegar» y caducidad—, las de cada carpeta del camino hasta la que corta la herencia y los accesos implícitos), **Enlaces** (proyecto, cliente, ticket, tarea…), **Ciclo de vida** (revisión periódica y «Marcar como revisado», retención y, para la dirección, la disposición: eliminar o conservar N días; estado en el índice y **Reindexar**), **Historial** (la auditoría del documento; con `empresa.administrar`) y **Preguntar** (solo sobre ese documento).
- **Papelera**: la mía y, con `documentos.administrar`, la de la empresa (con **Vaciar**), de documentos y (F4) de carpetas. **Restaurar** devuelve el documento a su carpeta; si la carpeta sigue en la papelera, preguntas si se restaura con ella o va a la raíz. **Borrar del todo** respeta el bloqueo legal.
- **Preguntar** (capacidad `conocimiento.preguntar`): un chat como los demás (tus preguntas a la derecha); cada respuesta lleva sus citas (documento, versión, página, párrafo, clasificación y extracto) y al pulsarlas se abre el documento en ese sitio. Si no hay información suficiente lo dice; si lo encontrado pasa del tope de IA externa y no hay IA local, da solo los extractos con su aviso. A la izquierda, tus preguntas anteriores.
- **Pestaña Documentos de proyecto, cliente, ticket y tarea**: el mismo explorador, sin árbol, con los documentos de la ficha (la carpeta del cliente; los del proyecto, ticket o tarea), y **Subir** los deja en su carpeta.
- **Configuración › Empresa y marca › Documentos** (`documentos.gestionar`): días en la papelera, clasificación por defecto y tope para la IA externa (los cambia quien administra la empresa); **tipos documentales** (nombres y descripciones en castellano, inglés y chino, campos de metadatos con sus etiquetas en los tres idiomas, clasificación mínima, retención, disposición, aprobación con su flujo y revisión periódica; borrar uno con documentos lo desactiva) y el **tipo por defecto de cada carpeta**.

**GRC.** Todo queda en la auditoría encadenada (altas, cambios, permisos, clasificación, estados de versión, papelera, purga, disposición, revisión y, desde F2, cada búsqueda y cada pregunta con sus citas, sin el texto). La copia RGPD de una persona incluye los documentos que creó, las versiones que subió, sus permisos, sus accesos y sus preguntas a los documentos; la supresión quita sus permisos personales y sus preguntas. Retención y bloqueo legal también para fragmentos del índice y preguntas. Procesos BPM: «Aprobación de documento», «Revisión periódica de documento» y «Disposición al fin de la retención» ([docs/BPM.md](BPM.md) §10).

**Consejos.** Los justificantes de ausencias no aparecen aquí: viven en la propia ausencia, con su acceso restringido (ver [22](#22-ausencias)). Tras actualizar, nadie ve más que antes: los permisos por carpeta los decide la empresa.

**Adjuntos de los módulos (01-12-2026, D-27, migración 257).** Los justificantes de gasto, los adjuntos del cuaderno, del chat interno, del chat del portal y del chat en vivo, los documentos publicados en el portal del cliente y los documentos de proveedor son documentos del gestor **propiedad de su módulo** (mismos ids; los ficheros siguen donde estaban, sin copiarse). No aparecen aquí (ni en la búsqueda, el índice o la papelera): los ve cada módulo con su permiso de siempre y sus pantallas no cambian. Sí comparten con el gestor la clasificación y la marca de agua al descargarlos, la retención y el bloqueo legal por tipo, y el borrado de sus ficheros al confirmar ([docs/DOCUMENTOS.md](DOCUMENTOS.md) §28).

---

## 19. Mi cuaderno

**Qué es.** Un cuaderno de notas tipo OneNote dentro de la aplicación (`/notebook`): cuadernos, secciones de colores, páginas y subpáginas, con texto rico, casillas de tarea, etiquetas, enlaces vivos a tareas y tickets, dibujo, voz, IA opcional y edición compartida. **Privado por defecto.**

**Para quién.** Toda persona con sesión de operador, internos y externos (capacidad `cuaderno.usar`). No es para los usuarios del portal de clientes. Configurarlo: administración (`cuaderno.config`).

### 19.1 Dónde está

- Página completa: **Mi trabajo › Mi cuaderno** (`/notebook`), con el árbol a la izquierda y el editor a la derecha.
- **Panel rápido**: icono de cuaderno de la barra superior. Notas rápidas y páginas recientes desde cualquier pantalla.
- Casillas y etiquetas pendientes: pestaña **Tareas y etiquetas** del cuaderno, pestaña **Mi cuaderno** de la bandeja y bloque **Pendiente en mis notas** de Mi día.

### 19.2 Cómo se usa

1. Crea un **cuaderno**, dentro **secciones** (pestañas de color) y en ellas **páginas**. Una página puede tener subpáginas.
2. Ordena arrastrando, o con el menú de cada elemento: Subir, Bajar, Convertir en subpágina, Sacar de la subpágina, Mover a otro cuaderno.
3. Escribe: títulos, listas, tablas, resaltado, enlaces, **casillas de tarea** (con fecha y aviso opcionales) y **etiquetas** (Pendiente, Importante, Pregunta, Idea, Llamar a…, Crítico, y las tuyas propias).
4. Se **guarda solo** a los 1,2 s de dejar de escribir. El indicador dice «Guardado · hora», «Guardando…», «Sin conexión: guardado en este equipo» o «No se pudo guardar».
5. **Enlaces vivos**: `#` busca tareas, tickets, proyectos y clientes; `@` busca personas. El enlace muestra el estado actual. Quien no tenga permiso para ver el objeto ve «Sin acceso».
6. **De nota a acción**: selecciona texto (o pon el cursor en una casilla) y pulsa el rayo. Puedes crear una tarea, un ticket, una solicitud de demanda, una idea de cartera o un recordatorio de calendario. El objeto creado enlaza a la nota y la nota al objeto. Solo salen las opciones que tu rol permite.
7. **Plantillas**: cuatro de fábrica (acta de reunión, seguimiento de cliente, 1:1, lluvia de ideas) y las que añada la empresa.
8. **Adjuntos, imágenes y dibujo** a mano alzada o con lápiz.
9. **Voz**: graba y transcribe (si la empresa lo permite). El audio no se guarda salvo que lo pidas.
10. **IA** (si la empresa la activa): resumir, extraer tareas y ordenar ideas. Solo se envía el texto de esa página y tú decides si insertas la respuesta.
11. **Desde una reunión**: en el detalle de una reunión, **Enviar a mi cuaderno** crea una página con asistentes, resumen, decisiones, preguntas y acciones como casillas.
12. **Exportar** una página, sección o cuaderno a Markdown o PDF.
13. **Papelera**: borrar manda a la papelera; desde ahí se restaura o se borra del todo. Se vacía sola pasados los días que fije la empresa (salvo bloqueo legal).

### 19.3 Compartir

- Solo el dueño comparte. Se comparte un **cuaderno entero o una sección** con una persona, un equipo o un departamento, en **lectura** o **edición**. Las notas rápidas no se comparten.
- La persona recibe un aviso. Varios pueden editar la misma página a la vez.
- Configuración decide con qué tipos de destinatario se puede compartir. No se puede compartir con otra empresa.
- El dueño puede compartir un cuaderno, en lectura, con **sus propios agentes de código** (MCP), si la empresa lo permite: ver [39. MCP](#39-mcp-agentes-de-código-externos).

| | Dueño | Compartido en edición | Compartido en lectura | Cualquier otro |
|---|---|---|---|---|
| Ver y buscar | sí | sí | sí | no |
| Escribir, adjuntar, dibujar, voz, nota→acción | sí | sí | no | no |
| Compartir, renombrar o borrar el cuaderno | sí | no | no | no |
| Exportar | sí | sí | sí | no |
| Papelera | sí | no | no | no |

### 19.4 Privacidad, baja y acceso excepcional

- **Nadie más** ve un cuaderno: ni la dirección, ni el superadministrador. Lo que no puedes ver responde como si no existiera.
- **Índice de búsqueda** (F4 del gestor documental, 30-11-2026): en el menú de cada cuaderno tuyo, *Índice de búsqueda* → *Incluir en el índice de búsqueda*. Está **apagado** por defecto. Encendido, sus páginas salen en la búsqueda común de Documentos y en sus preguntas, **solo para quien ya puede leerlas** (tú y con quien lo compartas). Al apagarlo salen del índice. Solo lo cambia el dueño y queda en la auditoría.
- **Sin conexión**: el navegador guarda las últimas páginas abiertas y los cambios pendientes, en una base propia de cada persona y empresa. Si al volver la red la página cambió, lo escrito sin red se guarda como página nueva «(copia sin conexión)»: no se pierde nada.
- **Baja de una persona** (política en **Configuración › Personas y jornada › Mi cuaderno**, `/settings/cuaderno`): `transfer` (por defecto, pasan a su responsable con la marca «transferido de»), `trash` (a la papelera) o `keep` (se conservan). Lo compartido con ella se quita siempre.
- **Acceso excepcional** (administración, `cuaderno.acceso_excepcional`): descargar los cuadernos de una persona solo con un bloqueo legal activo que la identifique o una solicitud RGPD suya en curso, más una justificación. Queda auditado con el motivo.
- La auditoría registra altas, compartidos, exportaciones, papelera y accesos, **nunca** el texto de las notas. Copia y supresión RGPD incluyen los cuadernos. Ver [15. GRC](GUIA_DE_IMPLANTACION.md#15-grc-auditoría-retención-rgpd-y-cumplimiento).

**Configuración** (administración): etiquetas por defecto, plantillas, política de baja, días de papelera, IA, voz y con quién se puede compartir, en `/settings/cuaderno`.

**Más detalle.** [docs/CUADERNO.md](CUADERNO.md).

---

## 20. Proyectos y planificación

La categoría **Proyectos y planificación** del menú reúne la cartera, los proyectos y todo lo que se planifica y controla en ellos. Algunas pantallas de análisis (valor ganado, cartera, burnup) están en **Analítica y BI**. Esta sección las agrupa por lo que se hace con ellas.

**Para quién**, en general:

| Capacidad | Roles | Qué abre |
|---|---|---|
| `proyectos.ver` | todos | Proyectos (`/projects`, cada uno los suyos) |
| `proyectos.trabajo` | personal interno | Sprints, RACI, Registro de cambios, UAT, Gantt, Gantt de épicas, Épicas, Dependencias, Lecciones aprendidas |
| `proyectos.panel` | administración, PM, jefe de equipo | Panel de proyectos (salud del portfolio) |
| `proyectos.gobierno` | administración, PM | Riesgos, Control de cambios, Entregables, Integración Git, Firma electrónica |
| `analitica.ver` | administración, PM | EVM — Valor ganado, Cartera de proyectos, Burnup y velocidad, Flujo acumulado, Riesgo del proyecto |
| `cartera.usar` / `cartera.gestionar` | interno / administración, PM | Proponer / decidir en Propuestas de cartera |
| `ia.ver` | administración, PM | IA de planificación de sprint |

Abrir una pantalla no siempre permite escribir en ella: crear y editar proyectos, épicas, dependencias o mover barras del Gantt es de administración y PM; sprints, RACI, UAT y registro de cambios, de los responsables (administración, PM, jefe de equipo, RR. HH.).

### 20.1 Cartera: de la idea al proyecto

**Panel de proyectos** («Salud del portfolio», `/projects-dashboard`). KPIs de la cartera: total y activos, críticos y en riesgo, riesgos abiertos, tareas vencidas, % a tiempo, consumo de presupuesto, proyectos por tipo y estado, y la lista de críticos. Cada proyecto abre su ficha y las cifras y los estados llevan a su lista; las barras por tipo son informativas.

**Propuestas de cartera** (`/portfolio/intake`): entrada de ideas a la cartera con puntuación y fases (stage-gate).

1. Cualquier interno **propone** una iniciativa (también desde una nota del cuaderno). Cada propuesta abre su ficha, donde se edita mientras no esté en revisión, aprobada o convertida.
2. Se **puntúa** con los criterios ponderados de la empresa.
3. Pasa por **fases**; cada fase la decide el motor de aprobaciones con su flujo (o administración/PM en pantalla si no hay flujo). Hace falta la puntuación mínima de la fase (o `PORTFOLIO_MIN_SCORE_TO_ADVANCE`).
4. Aprobada, se **convierte en proyecto** (con su plantilla si la tiene), eligiendo el nombre y el jefe de proyecto. La pantalla compara las horas pedidas por rol con las libres del equipo.

Criterios y fases: **Configuración › Proyectos y trabajo › Entrada a la cartera** (`/settings/cartera`).

**Cartera de proyectos** (`/portfolio`, en Analítica y BI): la vista de análisis de la cartera.

**Demanda** (`/demand`): el flujo de demanda configurable tiene su propia sección, [31. Flujo de demanda](#31-flujo-de-demanda).

### 20.2 Proyectos y ficha de proyecto

**Lista de proyectos** (`/projects`). Vistas: Tarjetas (por defecto), Lista (columnas ordenables), Gantt (de la cartera o de un proyecto) y Plantillas. Filtros por texto y estado.

**Crear un proyecto** (administración y PM): nombre, código, tipo, cliente, PM, fechas, presupuesto, tipo de facturación (la cuota recurrente pide día de facturación de 1 a 28) y departamento. Al elegir cliente o tipo aparecen las **lecciones aprendidas** que aplican.

**Ficha de proyecto** (`/projects/:id`): es el centro del proyecto. Pestañas:

| Pestaña | Qué contiene |
|---|---|
| Resumen | Datos del proyecto. **Editar** abre el formulario completo: jefe de proyecto, horas, tarifa, etiquetas y fin real incluidos |
| Tareas | Las vistas de trabajo de [18.3](#183-tareas), fijas en el proyecto |
| Gantt | El Gantt del proyecto con sus paneles (ver 20.3) |
| Sprints | Los sprints del proyecto |
| Presupuesto y finanzas | Solo quien gestiona el proyecto |
| Valor ganado | KPIs y curva S (solo gestión) |
| Hitos y facturación | Hitos facturables (solo gestión) |
| Equipo | Miembros: añadir, editar (papel, dedicación, fechas y notas) y quitar (administración y PM) |
| Riesgos | Riesgos del proyecto: abrir, crear y editar |
| RACI, UAT | Las pantallas globales, fijas en el proyecto |
| IA | Salud y riesgo de retraso, simulación, estimación de horas, persona sugerida |
| Documentos | Documentos del proyecto |
| Lecciones | Lecciones que aplican y las propias |
| Recursos técnicos | Licencias y equipos del proyecto |

**Plantillas.** **Guardar como plantilla** en la ficha crea una plantilla desde el proyecto (fases, tareas con rol y duración, dependencias, riesgos, entregables). Al aplicarla, el proyecto nuevo sale ya planificado. Se gestionan en **Configuración › Proyectos y trabajo › Plantillas de proyecto** (`/settings/project-templates`) y en la vista Plantillas de `/projects`. Cada plantilla se abre entera y se edita o borra; los proyectos ya creados con ella no cambian. El detalle de un proyecto en `/projects` permite crear y editar sus **fases**.

**Estados de proyecto:** planificación, activo, en espera, pausado, completado, cerrado, cancelado, archivado. Un proyecto completado, cerrado, cancelado o archivado no admite horas nuevas.

### 20.3 Planificar: Gantt, dependencias, épicas, sprints

**Gantt** (`/gantt`). Elige un proyecto (o todos; se cargan hasta 300 tareas).

1. Arrastra una barra para cambiar fechas; `Mayús`+arrastrar de una barra a otra crea una dependencia fin-inicio (administración y PM).
2. Con un proyecto elegido, debajo del gráfico:
   - **Camino crítico**: fechas tempranas y tardías, holgura total y libre, restricciones y **Replanificar**.
   - **Dependencias**: fin-inicio, inicio-inicio, fin-fin e inicio-fin, con desfase, más vínculos informativos.
   - **Líneas base**: congelar el plan, elegir la vigente y comparar con hoy o entre dos.
   - **Nivelación** (administración y PM): propone retrasar tareas no críticas dentro de su holgura para no sobrecargar a nadie; nunca alarga el proyecto.
3. **Auto-planificar** propone fechas con IA.

El calendario de cada persona sale de su horario efectivo (turnos, jornadas, festivos y ausencias, ver [22.3](#223-turnos-jornadas-y-horario-efectivo)). Días laborables de la empresa, holguras y recálculo automático: **Configuración**, grupo de proyectos (`PLANNING_WORKDAYS`, `PLANNING_CRITICAL_FLOAT_DAYS`, `PLANNING_AUTO_RECALCULATE`).

**Dependencias** (`/dependencies`): crear, editar (tipo y desfase) y borrar dependencias entre tareas de un proyecto con tipo y desfase; marca las tareas bloqueadas. Una dependencia que cerraría un ciclo se rechaza.

**Épicas** (`/epics`, «Épicas»): épicas por proyecto (título, color, prioridad, fechas, estado), vista de roadmap y ficha con el avance y sus tareas, que se abren desde ella.
**Gantt de épicas** (`/epic-gantt`): el roadmap como línea temporal, con dependencias entre épicas (FS, SS, FF o «relacionada», con desfase), que se editan sin borrarlas.

**Sprints** (`/sprints`):

1. Elige proyecto y crea un sprint (nombre, objetivo, fechas).
2. Añade tareas del backlog.
3. **Iniciar** (solo uno activo por proyecto; guarda los puntos planificados).
4. **Cerrar**: cuenta los puntos hechos, calcula la velocidad y devuelve al backlog lo no terminado.
5. Anota la **retrospectiva**. Los sprints terminados se abren con ella y con sus tareas; los demás se editan.

**IA de planificación de sprint** (`/sprint-planning`): propone el contenido de un sprint con las tareas «por hacer» del proyecto y una capacidad en puntos (prioridad primero, tareas pequeñas antes). Aceptar el plan añade sus tareas al sprint elegido. Los planes guardados conservan su razonamiento y sus tareas.

**Burnup y velocidad** (`/sprint-charts`) y **Flujo acumulado** (`/cumulative-flow`), en Analítica y BI, muestran la evolución de los sprints y del flujo.

### 20.4 Ejecutar: hitos, entregables, RACI, UAT, registro de cambios, wiki, Git

- **Entregables** (`/deliverables`): entregables formales por proyecto (o vista de todos), con fecha, responsable, contacto del cliente y criterios de aceptación. Estados: planificado, en curso, en revisión, entregado, aceptado, rechazado. **Aceptar** y **Rechazar** solo sobre uno entregado. Su ficha lleva el enlace al documento. La descripción la ve el cliente en el portal.
- **Hitos y facturación**: pestaña de la ficha de proyecto y `/milestone-billing` (ver [32](#32-finanzas-facturación-gastos-rentabilidad-y-presupuestos)).
- **Matriz RACI** (`/raci`): por proyecto, elemento (entregable, hito, fase o libre) × persona × papel (R, A, C, I). El papel se cambia en la celda, sin quitar a la persona. Es documental: no da permisos ni dispara avisos.
- **UAT — Aceptación de usuario** (`/uat`): casos de prueba por proyecto (pasos, resultado esperado, prioridad, tarea, persona) y su ejecución (pendiente, superado, fallido, bloqueado, omitido). **Exportar para el cliente** genera el informe.
- **Registro de cambios** (`/changelog`): notas de versión por proyecto, a mano o **Generar** desde las tareas terminadas en un periodo.
- **Wiki** (`/wiki`): espacios y páginas por bloques, versiones (se leen antes de restaurarlas), comentarios, etiquetas, búsqueda y edición simultánea. Leer y buscar: personal interno; crear y editar espacios y páginas: administración y PM. Un espacio con páginas no se elimina.
  Las etiquetas de la wiki, las propias del cuaderno y las de los documentos son un solo modelo con su ámbito
  (catálogo del espacio, privadas de una persona, texto libre) y se pintan con la misma pieza (01-12-2026, migración
  244, [docs/propuestas/DUPLICADOS.md](propuestas/DUPLICADOS.md) D-26).
  Desde el 30-11-2026 sus páginas están en la búsqueda común de Documentos (con el permiso del espacio) y `/wiki?page=<id>` abre una página.
- **Integración Git** (`/git`): pull/merge requests y despliegues que llegan de GitHub y GitLab por webhook. Un PR se enlaza a la tarea cuyo código (`PROY-123`) lleva en la rama o el título; al fusionarse, la tarea pasa a hecha si su estado lo permite. Webhooks y secreto: **Configuración › Integraciones › Git** (`/settings/git`). El flujo completo de ticket a PR está en [40. Del ticket al PR](#40-del-ticket-al-pr).
- **Firma electrónica** (`/esign`): ver [9. Integraciones](GUIA_DE_IMPLANTACION.md#9-integraciones-y-pruebas-de-conexión).

### 20.5 Controlar: riesgos, cambios, valor ganado, lecciones

- **Riesgos** (`/risks`): registro por proyecto y vista de cartera. Cada riesgo abre su ficha; la matriz y las cifras filtran. Probabilidad (muy baja a muy alta) × impacto (despreciable a crítico) dan la puntuación y el nivel. Respuesta, plan de mitigación y contingencia, responsable, fecha de revisión, coste e impacto en plazo. Estados: identificado, en análisis, mitigando, en seguimiento, cerrado, materializado. **Riesgo del proyecto** (`/risk-scores`, Analítica y BI) da la puntuación por proyecto: una sola, con dos componentes (estado actual por reglas y previsión de desvío) y un solo semáforo, el peor de los dos; la leen también el panel de BI, Nexus y la alerta **Riesgo de proyecto** (umbral por empresa en Configuración › Alertas) (01-12-2026, migración 254, [DUPLICADOS.md](propuestas/DUPLICADOS.md) D-32).
- **Control de cambios** (`/changes`): peticiones de cambio de alcance, coste o plazo. Borrador → **Enviar** → revisión (aprobada o rechazada) → **Implementar**. Pestaña de pendientes (administración y PM) y pestaña **CAB y ventanas**: los miembros leen la ficha del cambio y votan, y administración cierra (una decisión contra la mayoría o con empate pide motivo, que queda en la auditoría). Administración crea, edita y borra las **ventanas** y programa en ellas los cambios aprobados; con cambios programados, una ventana no se borra. Los impactos son informativos: aprobar no cambia presupuesto ni fechas.
- **EVM — Valor ganado** (`/evm` y pestaña de la ficha): presupuesto a la conclusión de la línea base vigente (o del presupuesto), valor planificado, valor ganado por el avance real de cada tarea, índices y curva S diaria (`EVM_SNAPSHOTS_ENABLED`).
- **Lecciones aprendidas** (`/lessons`):
  1. **Pendientes de capturar**: proyectos, problemas, incidentes graves y sprints cerrados sin lección. **Capturar lección** abre el formulario con los hechos medidos y, si está activa, una propuesta de la IA.
  2. Un validador la **valida** o la **archiva**.
  3. Las lecciones validadas se recomiendan donde se actúa (al crear un proyecto, en su pestaña Lecciones y en el ticket) con el motivo.
  4. Cada recomendación se valora: **Útil**, **Aplicada**, **No aplica**; la pestaña de indicadores lo mide.
  5. **Acciones de mejora** con responsable y fecha.
- **PIR del proyecto** (pestaña *PIR* de la ficha): la revisión posterior a la implantación (PMBOK). Se programa
  sola al completar el hito marcado como **puesta en marcha** (go-live) y/o al cerrar el proyecto, si es obligatoria
  para su tipo (por defecto, opcional). Compara los beneficios conseguidos con los previstos (los del caso de
  negocio), recoge la satisfacción de los interesados y crea acciones (tareas) y lecciones. Ver
  [24.8](#248-cambios-rfc-cab-y-cambios-estándar) y [docs/PIR.md](PIR.md).

### 20.6 Recursos del proyecto

La planificación de personas (capacidad, previsión, planificador visual, nivelación entre proyectos) se explica en [23. Personas y recursos](#23-personas-y-recursos). Lo que mira un proyecto: la pestaña Equipo de la ficha, la vista **Carga por persona** de Tareas y la
**Nivelación** del Gantt.

**Consejos.**

- Trabaja desde la ficha del proyecto: Gantt, sprints, RACI y UAT ya vienen filtrados.
- Congela una línea base antes de replanificar; así el valor ganado y la línea temporal comparan contra lo acordado.
- Ajustes del grupo de proyectos (holguras, nivelación, valor ganado, cartera): lista completa en [docs/REFERENCIA_DE_AJUSTES.md](REFERENCIA_DE_AJUSTES.md).

---

## 21. Imputaciones y partes de horas

**Qué es.** El registro de horas trabajadas por proyecto y tarea, el cronómetro y el parte semanal que se envía a aprobar. Pantalla **Tiempo** (`/time`) con tres pestañas.

**Para quién.** Imputar y enviar el parte: cualquiera con sesión. Ver y aprobar los partes del equipo: responsables (administración, PM, RR. HH.; la revisión la puede hacer también un jefe de equipo).

| Pestaña | También en | Para qué |
|---|---|---|
| **Registrar** | `/imputar` | Imputar, editar y borrar horas |
| **Cronómetro** | `/timer` | Medir el tiempo y crear la imputación al parar |
| **Semana** | `/timesheets` | Parte semanal: enviar, y aprobar, rechazar o devolver (responsables) |

La pestaña elegida no queda en la URL: para enlazar directamente usa `/timer` o `/timesheets`.

### 21.1 Imputar horas

1. Abre **Tiempo › Registrar** (o **Imputar horas** en Mi día, o **+ › horas** en la barra).
2. Elige proyecto, tarea, fecha y horas, y guarda.
3. La rejilla de la semana muestra lo imputado; cada entrada se puede editar o borrar. Al pulsar un día se ven y se corrigen las suyas.

**Reglas que aplica el servidor.**

- Solo se imputa en proyectos donde eres PM, miembro o persona asignada a la tarea.
- Como mucho 24 h por día.
- No en proyectos completados, cerrados, cancelados o archivados.
- No en fechas anteriores al **bloqueo de periodo**: los días que fija `DEFAULT_IMPUTATION_LOCKOUT_DAYS` (14 por defecto, por empresa).
- Hace falta una tarifa o perfil de coste vigente (salvo externos): sin ella el aviso es «sin tarifa horaria». La pone RR. HH. en **Configuración › Finanzas › Estructura de coste** (ver [23](#23-personas-y-recursos)).
- Una entrada aprobada, o de un parte enviado o aprobado, solo la cambia administración.

Cada hora guarda su coste del día (tarifa × horas, en la moneda de la empresa): cambios de salario posteriores no recalculan lo ya imputado.

### 21.2 Cronómetro

**Iniciar**, **Pausar**, **Reanudar**, **Parar** (crea la imputación) o **Cancelar** (no la crea). Mientras corre, la barra superior muestra el tiempo, el proyecto y la tarea en cualquier pantalla.

### 21.3 Parte semanal y aprobación

1. En **Semana**, revisa la semana y pulsa enviar. Una semana vacía no se envía.
2. El responsable la ve en sus pendientes, la revisa línea a línea y la **aprueba**, la **rechaza** o la **devuelve** con
   lo que hay que cambiar. Los partes ya resueltos se abren en solo lectura.
3. Un parte rechazado o devuelto se corrige y se reenvía (los dos quedan como «rechazado»; las notas dicen cuál).

Estados: borrador → enviado → aprobado o rechazado; rechazado → enviado. Aprobar marca como aprobadas las horas de esa semana.

**Recordatorio.** Cada día, a la hora local de la empresa (`NOTIFICATIONS_MISSING_IMPUTATIONS_TIME`, 18:00 por defecto), se avisa a quien no ha imputado y tenía trabajo ese día según su horario.

### 21.4 Horas desde tickets

Las horas que un agente registra en un ticket del Service Desk que pertenece a un proyecto pasan a su parte si está activo el ajuste `SD_TIME_TO_TIMESHEET`. Ver [24. Service Desk](#24-service-desk).

### 21.5 Horas extra y trabajo fuera de horario

**Qué es.** Peticiones de horas extra con reglas y aprobación (`/overtime`, «Horas extra», en Mi trabajo). El módulo está **activo por defecto** con control «avisar» al imputar.

**Para quién.** Pedir: cualquiera con sesión. Pedir para el equipo, gestión y resumen: responsables (`horas_extra.gestionar`). Configurar y liquidar: administración y RR. HH. (`horas_extra.config`).

**Cómo se usa.**

1. **Pedir horas extra**: antes de hacerlas (petición previa) o después (declaración). Fecha, franja u horas, motivo, proyecto y ticket opcionales, sustituto y tipo de día (laborable, fuera de franja, festivo, no laborable, guardia). La vista previa dice qué reglas aplican.
2. Elige la compensación entre las que permita la empresa: pago, bolsa de horas o ninguna.
3. Se aprueba con el flujo configurado; sin flujo, decide su responsable, RR. HH. o administración. Quien aprueba puede autorizar menos horas de las pedidas. Nadie decide lo suyo.
4. Pestañas: **Mis horas extra**, **Por aprobar** y, para responsables, **Gestión** y **Resumen** (frente a umbrales y presupuestos).

**Control al imputar** (si imputas más que tu horario sin autorización): `ninguno`, `avisar` (aviso a ti y a tu responsable), `regularizar` (crea una declaración pendiente) o `bloquear` (no deja guardar).

Configuración: **Configuración › Personas y jornada › Horas extra** (`/settings/horas-extra`). Los límites (por ejemplo, máximo anual, diario, descanso entre jornadas) son reglas del motor de políticas; **Cargar ejemplos** crea borradores con el máximo legal español de 80 h/año pagadas.

**Consejos.** Las horas extra con compensación en bolsa alimentan la bolsa de horas de [22.2](#222-saldos-y-bolsa-de-horas).

---

## 22. Ausencias

**Qué es.** Vacaciones, permisos y bajas gobernados por reglas (`/absences`, «Ausencias»): tipos configurables, por días, medios días u horas, saldos y bolsa de horas, turnos y cupos con lista de espera, aprobación por niveles y documentos (por ejemplo, el parte de baja).

**Para quién.**

| Qué | Quién |
|---|---|
| Pedir y ver las propias | Cualquiera con sesión |
| Decidir (**Por decidir**) | Responsables: administración, PM, jefe de equipo, RR. HH. (y quien tenga un paso en el flujo, desde [Aprobaciones](#36-aprobaciones)) |
| Cuadrante y cobertura | Administración y RR. HH. (`ausencias.config`) |
| Configurar tipos, turnos, jornadas, festivos | Administración y RR. HH., en Configuración |

Pestañas de `/absences`: **Mis ausencias**, **Calendario y cobertura**, **Por decidir** y, para quien planifica, **Cuadrante** y **Cobertura**.

### 22.1 Pedir una ausencia

1. Pulsa **Pedir ausencia**.
2. Elige el tipo, las fechas y el modo que el tipo permita: **días**, **medios días** u **horas** (por horas, una franja de inicio y fin válida para cada día del rango). Añade turno, sustituto, motivo y los documentos que tengas.
3. La columna de la derecha es una **vista previa en vivo**: días u horas que cuentan con su turno, saldo antes y después, plazas libres por día y turno (y tu puesto en la lista de espera), aprobaciones necesarias, documentos que se pedirán con su plazo, cobertura y avisos o bloqueos.
4. Pulsa **Pedir** (o **Pedir y entrar en lista de espera** si no hay plaza).

**Qué puede pasar.**

- Un bloqueo de una regla, falta de sustituto obligatorio, ningún día laborable, saldo negativo o solape con otra ausencia: error y no se guarda.
- Sin plaza en el cupo: queda **en lista de espera** (o rechazada, si la regla bloquea). Al liberarse una plaza, la primera petición que cabe entera sube sola.
- Con plaza: **pendiente** y se abre la aprobación. Si el tipo no requiere aprobación, queda aprobada al momento.

**Seguimiento.** En **Mis ausencias**: estado (pendiente, aprobada, rechazada, cancelada, en espera con puesto), línea de tiempo, documentos con versiones, lo que falta entregar y su plazo.
**Editar** mientras está pendiente o en espera; **Cancelar** hasta que se rechace (una aprobada que ya empezó no se cancela).

### 22.2 Saldos y bolsa de horas

- Cada tipo descuenta de las **vacaciones**, de un **cupo propio** o de la **bolsa de horas**, en días u horas, por periodo (año, semestre, trimestre, mes o ninguno), con **arrastre** limitado, **caducidad** y **prorrateo** por fecha de alta. Se consume primero lo que caduca antes.
- Un día de vacaciones vale las horas del turno de **esa persona** ese día, no 8 fijas.
- La **bolsa de horas** se alimenta del exceso imputado sobre el horario (con factores por tipo de día, umbral y topes). Se recalcula cada día (`HOUR_BANK_RECALC_DAYS`) o con **Recalcular**.
- RR. HH. ajusta cualquier saldo con un motivo (queda auditado).

### 22.3 Turnos, jornadas y horario efectivo

El **horario efectivo** de cada persona y día es la única fuente para ausencias, capacidad, planificador y recordatorios. Se decide así, de mayor a menor prioridad:

1. un cambio puntual de ese día en el cuadrante (turno o libre);
2. su rotación de turnos;
3. la **jornada** que tenga asignada (por día de la semana, con tramos y pausa; asignable a la empresa, una sede, un departamento, un equipo, un grupo o la persona; permanente, entre fechas o cada año, como la jornada de verano);
4. la jornada de la empresa (`PLANNING_WORKDAYS`, `DEFAULT_WORKDAY_START` y sus horas semanales).

De ahí se quitan los festivos de la empresa y de **su sede** (salvo turnos que trabajan festivos), los días fuera de contrato de un externo y sus ausencias. Un turno puede ser partido y cruzar la medianoche. **La semana laboral es configurable**: no se supone de lunes a viernes.

### 22.4 Decidir

1. **Por decidir** lista las peticiones en las que te toca: con el **porqué** (las reglas que se cumplieron), el impacto en la cobertura por día y turno, quién más falta, el saldo tras la ausencia y las plazas.
2. Aprobar o rechazar es un voto en la solicitud de aprobación (varios niveles, paralelo, delegación y escalado del motor de aprobaciones).
3. Un responsable, RR. HH. o administración puede, desde el detalle: pedir otro documento con plazo, eximir de uno, **ampliar** una ausencia aprobada o **dar plaza** a una en espera.

### 22.5 Configuración y reglas (administración y RR. HH.)

En **Configuración › Personas y jornada › Ausencias** (`/settings/ausencias`):

| Pestaña | Qué se configura |
|---|---|
| Tipos | Nombre en es/en/zh, color, icono, modos (días, medios días, horas), saldo, periodo, arrastre, caducidad, visibilidad (todos, equipo o privada), flujo de aprobación, sustituto, datos de salud y documentos requeridos |
| Documentos | Tipos de documento |
| Turnos | Horario, tramos, días, equipo, sede, personas mínimas, si trabaja festivos |
| Jornadas | Jornadas laborales y a quién se aplican |
| Festivos | Festivos de la empresa y por sede |
| Personas | Ficha laboral, saldos en días y horas, ajustes, recalcular bolsa (RR. HH.) |
| Horario | Rejilla persona × día con el horario efectivo |
| Acceso especial | Quién más puede abrir documentos de categoría especial (salud) |
| Ejemplos | **Cargar ejemplo**: tres turnos, una política en borrador y un flujo inactivo |

Los días de vacaciones de cada persona están en **Configuración › Personas y jornada › Vacaciones**.

**Reglas** (motor de políticas, **Configuración › Aprobaciones y políticas › Políticas y reglas**, `/settings/policies?dominio=ausencias`): periodos bloqueados, antelación mínima, máximo de días seguidos, cobertura mínima, sustituto obligatorio, saldo, documento obligatorio, avisar, lista de espera, **cupo** (máximo N por empresa, equipo, departamento, sede, rol, turno o grupo; la plaza se asigna al pedir o al aprobar), saldo negativo permitido y redondeo de horas. Todo se elige en pantalla y se prueba con el simulador; nada se escribe a mano. Ver [36](#36-aprobaciones).

**Consejos.**

- Un tipo **privado** se ve como «Ausencia» en el calendario del equipo; el motivo y los documentos solo los ven la persona, RR. HH. y el acceso especial.
- Los documentos no frenan la ausencia: si faltan, se recuerdan, se marcan vencidos y se escalan.
- Nada de **Cargar ejemplo** se aplica hasta publicar la política, activar el flujo y elegirlo en el tipo.
- Los justificantes de salud son datos de categoría especial (RGPD art. 9): retención y bloqueo legal en [15. GRC](GUIA_DE_IMPLANTACION.md#15-grc-auditoría-retención-rgpd-y-cumplimiento).

---

## 23. Personas y recursos

La categoría **Equipo y personas** del menú. Las pantallas de capacidad y planificación leen el horario efectivo ([22.3](#223-turnos-jornadas-y-horario-efectivo)): capacidad = horas de su horario − ausencias − festivos.

| Pantalla | Ruta | Quién la abre |
|---|---|---|
| Panel de equipo («Capacidad del equipo») | `/team-dashboard` | responsables (`equipo.ver`) |
| Recursos | `/resources` | administración, PM, RR. HH. (`recursos.ver`) |
| Planificación de recursos | `/resources/planning` | responsables (`equipo.ver`) |
| Capacidad | `/capacity` | `recursos.ver` |
| Previsión de recursos | `/resource-forecast` | administración, PM, jefe de equipo (`recursos.prevision`) |
| Planificador visual | `/resource-scheduler` | `recursos.prevision` |
| Habilidades | `/skills` | personal interno |
| Organigrama | `/org-chart` | `recursos.ver` |
| OKRs | `/okrs` | `recursos.ver` |
| Evaluaciones de desempeño | `/performance-reviews` | `recursos.ver` |
| Formación y certificaciones | `/training` | personal interno |
| Estructura de coste | `/settings/user-costs` | administración y RR. HH. (`costes.config`) |

### 23.1 Ver al equipo

- **Panel de equipo** (`/team-dashboard`): plantilla, OKR, evaluaciones que te tocan, formación, ausentes hoy y ausencias pendientes; utilización de la semana; plantilla por departamento y rol. Las cifras llevan a su pantalla y el departamento filtra Recursos; los roles son informativos. Es la página de inicio de RR. HH.
- **Recursos** (`/resources`), cuatro pestañas:
  1. **Equipo**: tarjetas con la carga de la semana; cada persona abre su ficha (contacto, proyectos, habilidades y, con permiso, carga). Administración edita datos, departamento, capacidad semanal y tarifa.
  2. **Heatmap**: personas × semanas (4 a 12). **+ Reserva** crea una reserva de persona en un proyecto: firme (cuenta contra la capacidad) o tentativa (solo se muestra).
  3. **SmartMatch**: busca quién encaja por habilidades, rol, horas, fechas y tarifa máxima.
  4. **Burnout Monitor**: riesgo de agotamiento por las horas de las últimas 8 semanas.
- **Organigrama** (`/org-chart`): árbol jerárquico, posiciones y **cadenas de aprobación** (de cada persona hacia arriba por su responsable). Editar responsable, cargo y departamento: administración.

### 23.2 Planificar capacidad

- **Capacidad** (`/capacity`): horas planificadas por persona, proyecto y semana (4 a 26 semanas). Clic en una celda o **Nueva asignación**; una celda admite varias y cada una se abre y se edita. Se arrastra para mover. El servidor rechaza lo que supera la capacidad de la semana o choca con una ausencia aprobada.
- **Planificación de recursos** (`/resources/planning`): disponibilidad por semana, habilidades del equipo y quién está libre por habilidad, alertas, histórico de utilización y nivelación.
- **Previsión de recursos** (`/resource-forecast`): carga futura por persona y semana (hasta 52) y resumen ejecutivo. Las reservas tentativas se muestran aparte y no ocupan capacidad.
- **Planificador visual** (`/resource-scheduler`): crear y mover reservas con el ratón (8 a 24 semanas). Arrastra en una fila para crear; arrastra una barra para moverla; modo **Asignar**: suelta una persona en un proyecto. Una reserva firme no puede superar la capacidad. Solo con ratón (no táctil).

### 23.3 Habilidades, objetivos y desarrollo

- **Habilidades** (`/skills`): catálogo (administración y RR. HH.), perfil de cada persona (nivel básico a experto, años, certificado, historial), matriz del equipo, quién tiene cada habilidad y búsqueda para staffing. Cada persona puede añadir o mejorar sus propias habilidades.
- **OKRs** (`/okrs`): objetivos por año y periodo (T1–T4, S1, S2, anual), resultados clave medibles y **check-ins**. Cada resultado clave se edita. El avance del objetivo es la media de sus resultados clave.
- **Evaluaciones de desempeño** (`/performance-reviews`): ciclos con cuestionario, evaluaciones individuales y 360° (autoevaluación, pares, responsable, ascendente) con umbral de anonimato, panel por campaña con PDF y **planes de desarrollo**. Ciclos (hasta cerrarlos), planes y objetivos se editan, y la 360° se cierra en pantalla. Los ciclos los gestionan administración y RR. HH.; los recordatorios salen cada día a `NOTIFICATIONS_PERF_REMINDERS_TIME`. El cuestionario de cada ciclo se edita con el constructor común de formularios (texto por idioma, Traducir; solo con el ciclo en borrador; al activarlo queda congelado; docs/AUDITORIAS.md §16.8.3).
- **Formación y certificaciones** (`/training`): catálogo de cursos, inscripciones y certificaciones con aviso de las caducadas o que caducan en 60 días. Cada persona registra las suyas; administración y RR. HH., las de cualquiera. Las inscripciones se editan (estado, nota, fechas) y se quitan.

### 23.4 Estructura de coste

**Configuración › Finanzas › Estructura de coste** (`/settings/user-costs`; antes `/user-costs`). El coste real por hora de cada persona, con versiones en el tiempo: salario bruto anual, % de coste de empresa, otros costes y horas productivas al año (con valores por país cargables). Es la tarifa con la que se costea cada hora imputada. Sin perfil ni tarifa, la persona no puede imputar (salvo externos).

**Consejos.**

- Las reservas viven en Recursos y en el Planificador visual; las asignaciones de Capacidad son otra cosa y no salen en el heatmap ni en el planificador.
- Alta de externos (proveedor, responsable interno, fin de acceso): **Recursos › Nuevo externo**. Ver [30. Proveedores](#30-proveedores-y-portal-de-proveedores).

---

## 24. Service Desk

**Qué es.** La mesa de servicio de contecflow: incidencias, peticiones de servicio, cambios, problemas, errores
conocidos, incidentes mayores y base de conocimiento, con SLA, OLA y UC, canales de entrada (correo, SMS, Slack,
Teams, WhatsApp, chat del portal, monitorización) y avisos automáticos. El manual detallado, con todas las reglas,
ajustes y límites, es [docs/SERVICE_DESK.md](SERVICE_DESK.md); esta sección es el recorrido de uso.

### 24.1 Roles y navegación

Todo está en el grupo **Soporte e ITSM** del menú lateral.

| Pantalla | Ruta | Capacidad que la abre | Quién la tiene por defecto |
|---|---|---|---|
| Panel de soporte | `/support-dashboard` | `soporte.panel` | Personal interno |
| Service Desk | `/service-desk` | `sd.ver` | Todos; el externo (subcontratista) solo ve sus tickets |
| CMDB | `/cmdb` | `cmdb.ver` | Dirección y PM |
| Licencias y activos | `/alm` | `alm.ver` | Dirección y PM |
| Altas y bajas de equipos | `/alm/altas-y-bajas` | `equipo.ver` | Dirección, PM, jefes de equipo y RRHH |
| Panel del agente | `/agent-dashboard` | `cmdb.gestionar` | Dirección y PM |
| Diseñador de flujos de soporte | `/sd/workflow-designer` | `sd.disenar_flujos` | Dirección y PM |

Otras capacidades del módulo: `sd.completo` (todas las pestañas y aprobaciones; personal interno), `sd.gestionar`
(análisis de cambios, colas, escalados y guardias; responsables), `sd.config` (leer la configuración y escribir
respuestas rápidas; responsables) y `sd.administrar` (canales, SLA, plantillas, agente; dirección). La lista
completa está en [42. Roles y capacidades](#42-roles-y-capacidades).

**Pestañas de Service Desk** (`/service-desk`), en este orden: **Mi cola**, **Todos** (lista o tablero Kanban),
**Mi panel**, **Conversaciones**, **Por aprobar** (solo aparece si tienes algo que aprobar), **Cambios**,
**Incidentes mayores**, **Problemas**, **Errores conocidos**, **Base de conocimiento** y **Herramientas**. El
externo ve solo *Mi cola*, *Todos* y *Por aprobar*.

**La configuración no está en el módulo**: vive en **Configuración → Service desk** (`/settings/sd`), con estas
subpestañas: Catálogo, Políticas SLA, SLA condicionales y OLA, Ciclos de vida, Canales, Grupos, Enrutamiento,
Escalado, Avisos, Correo entrante, Monitorización, Guardias, Página de estado, Plantillas, Respuestas rápidas y
Anuncios. Un responsable sin `sd.administrar` solo ve *Respuestas rápidas*. En el mismo grupo de Configuración
están además *Calendarios de SLA* (`/settings/sla-calendars`), *Agente autónomo*, *Autorresolución*, *Agente de
voz*, *Cambios estándar* y *Software y vulnerabilidades*. Los enlaces antiguos `/service-desk?tab=config`
redirigen allí.

### 24.2 El ticket: tipos, estados, prioridad y asignación

- **Tipos**: incidencia, petición de servicio, cambio, problema y consulta.
- **Estados base**: nuevo, asignado, en curso, pendiente del cliente, pendiente de un tercero, resuelto, cerrado y
  cancelado. Los dos «pendiente» paran el reloj del SLA.
- **Estados propios** (*Configuración → Service desk → Ciclos de vida*): cada tipo de ticket puede tener sus estados
  («Esperando pieza»…) apoyados en un estado base, con estado inicial y, si se quiere, solo los pasos permitidos. El
  SLA, los avisos, el portal y los informes siguen trabajando con el estado base.
- **Prioridad** (P1 crítica a P4 baja): sale de la matriz urgencia × impacto. Cambiar la urgencia o el impacto la
  recalcula, y cualquier cambio de prioridad recalcula los vencimientos del SLA desde la apertura.
- **Asignación**: a una cola (*grupo*) y, dentro de ella, a un agente. Las reglas de *Enrutamiento* asignan cola,
  prioridad o agente al entrar el ticket (solo con reglas y agentes de la empresa del ticket; las franjas horarias
  usan la zona horaria de la empresa).

#### Cómo se usa

1. **Abrir un ticket.** Botón *Nuevo ticket* en la cabecera. El formulario sugiere servicios del catálogo según lo
   que escribes (*Sugerir servicio*, *Rellenar*) y muestra los más pedidos.
2. **Trabajar tu cola.** *Mi cola* muestra lo que tienes asignado y abierto, por prioridad, de 50 en 50. *Todos*
   busca en el servidor (título, número, solicitante…) y se puede ver como lista o como tablero Kanban (el tablero
   carga como mucho 200 tickets vivos y avisa si hay más).
3. **Abrir el detalle.** Al pulsar un ticket se abre el panel lateral con:
   - acciones rápidas: *Empezar*, *Resolver* (pide el texto de resolución, que es lo que recibe el cliente),
     *Escalar*, *Pausar/Reanudar SLA*, *Dividir*, *Volver al estado anterior* (desde un «pendiente») y *Cerrar*
     (desde resuelto);
   - bloque **SLA / OLA / UC** con vencimientos y su estado (*En plazo*, *En riesgo*, *Incumplido*, *En pausa*);
   - comentarios, con la casilla **Nota interna** para escribir algo que solo ven los agentes;
   - *Sugerir respuesta* (borrador con IA y artículos relacionados), *Respuestas rápidas*, registro de tiempo,
     *Seguir* (te apunta como observador), vínculos entre tickets, documentos y tareas de cumplimiento;
   - el bloque **IA del ticket**: riesgo de incumplir el SLA, triaje propuesto (*Aplicar* / *Descartar*), posibles
     duplicados con *Fusionar en…*, propuesta de resolución y asignación inteligente (*Asignar al mejor*).
     Desde el 30-11-2026 la asignación sigue un solo criterio en todas partes (reglas, motor semántico si la empresa
     lo activa, y enrutado por disponibilidad, historial y CSAT), la IA nunca resuelve sola un P1 ni un posible
     incidente de seguridad y el riesgo de un cambio es una sola cifra ([docs/SERVICE_DESK.md](SERVICE_DESK.md)
     «Una función por capacidad»).
4. **Resolver y cerrar.** *Resolver* avisa al solicitante con la resolución. Al **cerrar**, el portal le pide la
   valoración (CSAT).

#### Colisión de agentes, notas internas, plantillas y fusión

- **Aviso de colisión**: en el ticket ves en tiempo real quién más lo está mirando o escribiendo.
- **Contexto del cliente**: solicitante, cliente, contrato, tickets abiertos y recientes, satisfacción y, con ALM,
  sus equipos y licencias.
- **Notas internas**: un comentario con *Nota interna* marcado nunca llega al solicitante ni al portal; avisa al
  agente y a los observadores.
- **Plantillas y respuestas rápidas**: las plantillas de ticket se definen en *Configuración → Service desk →
  Plantillas*; las respuestas rápidas, en *Respuestas rápidas* (las puede mantener cualquier responsable).
- **Fusionar**: desde *Posibles duplicados* o la acción de fusión. Solo une tickets de la misma empresa y cliente.
- **Traducción**: los mensajes del cliente se ven en tu idioma con la marca «Traducido automáticamente» y *Ver
  original*; la *Vista previa en el idioma del cliente* enseña lo que recibirá. Se activa en *Configuración →
  Traducción*.

### 24.3 Avisos

Cada cambio de un ticket avisa a quien corresponde, venga de la pantalla, el portal, el correo, un canal, un flujo,
el escalado o la monitorización:

| Momento | Quién recibe aviso |
|---|---|
| Se abre | El solicitante (acuse con el número) y el agente; sin agente, la cola |
| Se asigna / entra en una cola sin agente | El agente nuevo / los miembros de la cola |
| Respuesta pública de un agente | El solicitante, por correo |
| Respuesta del solicitante o nota interna | El agente y los observadores |
| Se resuelve | El solicitante, con el texto de la resolución |
| SLA en riesgo o incumplido, OLA o UC incumplido | El agente (o la cola) y los responsables de la cola |
| P1/P2 nuevo, SLA incumplido o escalado | Además, quien esté de guardia en la cola (también por SMS) |

Nadie recibe aviso de su propio cambio. El asunto lleva siempre el número entre corchetes (`[INC-0042]`): es lo que
hace que la respuesta del cliente vuelva al mismo ticket. Los textos se editan por idioma (español e inglés) en
*Configuración → Service desk → Avisos*, con vista previa; cada aviso se puede apagar o devolver a su texto por
defecto. Cada persona elige además qué avisos quiere en su perfil.

### 24.4 SLA, OLA, UC, calendarios y escalado

- **SLA** (*Políticas SLA*): horas de respuesta y de resolución por prioridad, y cuándo corre el reloj: 24x7, un
  calendario de servicio o un horario propio de la política. Se aplica la política del contrato; si no hay, la del
  cliente; si no, la de por defecto.
- **SLA condicionales** (*SLA condicionales y OLA*): reglas en orden por servicio, tipo, cliente, contrato y
  prioridad; la primera que encaja fija las horas y, si se quiere, el calendario.
- **Calendarios de SLA** (`/settings/sla-calendars`): jornada, zona horaria, días laborables y festivos. Varios
  clientes pueden compartir uno. Los festivos generales de la empresa cuentan en todos sus SLA. Es el único
  calendario SLA desde el 30-11-2026 (D-04): los antiguos «SLA schedules» se copiaron aquí y
  `/bookings/sla-schedules*` queda como alias.
- **En riesgo** quiere decir que se ha consumido el porcentaje de aviso (70 % por defecto) **en horas del
  calendario**. El estado se revisa cada 5 minutos y cada paso avisa una sola vez.
- **OLA**: lo que tarda cada cola con el ticket. Se fija en *Grupos* (campo *OLA (horas)*) o por prioridad. El reloj
  arranca al entrar en la cola y vuelve a empezar al cambiar de cola.
- **UC** (contrato de soporte del proveedor): corre mientras el ticket está *pendiente de un tercero*. El plazo se
  pone en el contrato de **Licencias y activos → Contratos** (*Plazo del proveedor (UC, horas)* y, opcional,
  *Respuesta del proveedor*). En el ticket se elige el contrato y se pulsa *El proveedor ha respondido*.
- **Escalado** (*Escalado*): cada regla dice cuándo (SLA en riesgo o incumplido, horas sin moverse, sin agente,
  reabierto) y qué hacer (avisar al jefe del agente, a los responsables de la cola o a unas personas, mover de cola,
  subir la prioridad). Salta una vez por ticket.

### 24.5 Buzón de entrada y canales

- **Correo entrante** (*Correo entrante*): buzón IMAP o Microsoft 365 (Graph, con permiso de aplicación
  *Mail.ReadWrite*), o una pasarela de correo por webhook. Cada correo abre un ticket; una respuesta con
  `[INC-0042]` se añade como comentario (y reabre un ticket resuelto). Las respuestas automáticas se descartan y los
  adjuntos se guardan en el ticket. La pantalla tiene *Probar conexión*, *Leer ahora* y los últimos correos
  procesados. Un remitente solo actúa como él mismo si su correo pasa SPF/DKIM/DMARC.
- **SMS** (Twilio): un SMS abre o sigue un ticket; la firma de Twilio es obligatoria. También se usa para avisar a la
  guardia.
- **Slack**: comandos (`ticket <asunto>`, `ver`, `comentar`, `asignarme`, `encurso`, `resolver`) y tarjeta con
  botones; un hilo de Slack queda atado al ticket y lo que se escribe en él entra como comentario público.
- **Microsoft Teams**: los mismos comandos que Slack.
- **WhatsApp Business**: cada conversación abre o sigue su ticket; las respuestas del agente salen por WhatsApp
  (fuera de la ventana de 24 h, solo con plantilla aprobada).
- **Chat del portal**: el asistente contesta con la base de conocimiento; *Hablar con una persona* crea el ticket y
  la conversación espera en la pestaña **Conversaciones**, donde el agente la atiende, contesta y cierra.

Las credenciales de cada canal se dan de alta en *Configuración → Integraciones*; el detalle técnico de cada uno
está en [docs/SERVICE_DESK.md](SERVICE_DESK.md) (apartados 4, 16 y «Canales en tiempo real»). Slack, Teams y
WhatsApp solo se han probado con dobles, no contra los servicios reales.

### 24.6 Monitorización, correlación y guardias

- **Alertas → incidencias** (*Monitorización*): cada alerta del sistema de monitorización (Alertmanager o formato
  genérico, con token por empresa) abre una incidencia con la prioridad de su gravedad, enlazada a su CI. Si se
  repite, suma avisos en vez de abrir otra; al recuperarse se anota y, si nadie la tocó, se resuelve sola.
- **Correlación de alertas** (*Herramientas*): agrupa tickets abiertos y busca el CI raíz usando las relaciones de
  la CMDB.
- **Guardias** (*Guardias*): calendarios por cola con turnos (se introducen a mano). Arriba se ve quién está de
  guardia ahora. La guardia recibe los P1/P2 nuevos, los incumplimientos y los escalados.

### 24.7 Catálogo de servicios, aprobaciones y tareas de cumplimiento

1. En *Configuración → Service desk → Catálogo* se crean categorías y servicios. Cada servicio puede pedir
   aprobación: *Un aprobador* o *Flujo de aprobaciones* (bandeja común de Aprobaciones, con niveles y condiciones;
   ver [36. Aprobaciones](#36-aprobaciones)).
2. La petición nace *pendiente de aprobación* y no se puede empezar ni resolver hasta que se decide. El aprobador la
   ve en **Por aprobar**. Quien pidió el servicio nunca decide sobre su propia petición. Rechazar pide motivo y
   cancela el ticket.
3. Al aprobarse nacen las **tareas de cumplimiento**: cada una con su cola, persona, SLA propio y etapa. Las de la
   misma etapa nacen a la vez; las de la siguiente, al terminar la anterior. Al acabar la última, la petición se
   resuelve sola (salvo que alguna tarea se haya cancelado: entonces decide el agente).

### 24.8 Cambios (RFC), CAB y cambios estándar

Pestaña **Cambios** de Service Desk, con las vistas **Lista**, **Calendario**, **Versiones**, **Congelaciones** y
**Panel del CAB**. No confundir con **Control de cambios** (`/changes`), que son los cambios de alcance de un
proyecto (ver [20. Proyectos y planificación](#20-proyectos-y-planificación)).

1. **Crear el cambio** (*Nuevo*): tipo normal, estándar o de emergencia, CIs afectados, fechas, planes.
2. **Analizar** (panel del cambio → *Análisis del cambio*): impacto y radio de impacto en la CMDB (incluido el
   software de los CIs), matriz de riesgo, planes de vuelta atrás, pruebas y comunicaciones (*Generar*), y la
   simulación *¿Y si…?*.
3. **Enviar al CAB.** El CAB son los miembros de la cola configurada como tal (`SD_CAB_GROUP_ID`); en emergencia,
   solo sus responsables. Cada miembro vota en el panel; votar en contra pide motivo. Se aprueba al llegar al quórum
   (mayoría por defecto). El solicitante no vota su propio cambio.
4. **Vías directas** (pestaña *Aprobación*): la aprobación directa de un administrador fuera del CAB y la vía rápida
   de emergencia (responsables, con aprobadores y justificación). Ninguna la puede usar quien pidió el cambio.
5. **Programar**: solo un cambio aprobado, con inicio y fin y fuera de las congelaciones (salvo emergencia). El
   calendario marca los choques (dos cambios a la vez sobre el mismo CI): avisa, no bloquea.
6. **Implantar y cerrar**: el cambio sigue borrador → enviado → aprobado → programado → en curso → implantado →
   revisión → cerrado (con éxito o fallido). Las **versiones** agrupan cambios que salen juntos.

**Cambios estándar.** Un cambio solo es estándar si usa un **modelo preaprobado** del catálogo (*Configuración →
Service desk → Cambios estándar*, `/settings/sd-cambios-estandar`, capacidad `sd.gestionar`):

- El modelo lleva procedimiento, vuelta atrás, prueba, riesgo máximo y alcance (CIs, tipos de CI, servicios).
- Lo aprueba un miembro del CAB o un administrador que no lo haya propuesto. Editar un modelo aprobado lo devuelve
  a «propuesto».
- La aprobación caduca en la revisión periódica (365 días por defecto). Si la tasa de fallo supera el umbral (20 %
  tras 5 cierres), el modelo se suspende solo y sus cambios vuelven al CAB.
- En el alta del cambio, al elegir «Estándar» aparece el selector de modelos vigentes; sin modelo no se puede crear.
  Un estándar de bajo riesgo que encaja en su modelo se aprueba solo.

**Revisión posterior a la implantación (PIR).** Detalle en [docs/PIR.md](PIR.md).

- Al implantar (o cerrar, según la configuración) un cambio normal o de emergencia se programa sola su PIR, con
  fecha de hoy + 7 días. En los estándar es opcional: se programa a mano desde la sección *PIR* del panel del cambio.
- La PIR es un cuestionario guiado por la plantilla: criterios de éxito (sí / no / parcial), resultado global,
  incidencias provocadas, marcha atrás, KPIs antes y después, acciones de mejora (nacen como tareas) y lecciones
  (van a `/lessons`). Se envía, la aprueba otra persona (quien implantó o gestionó no puede si la empresa lo exige)
  y se cierra.
- El **Panel del CAB** muestra las PIR pendientes y vencidas. Un cambio cerrado con la PIR obligatoria sin aprobar
  no cuenta como «cerrado del todo».
- En un cambio estándar, una PIR «fallo» aprobada suma un fallo a su modelo y puede suspenderlo.
- Las PIR asignadas salen en la **Bandeja** (pestaña *PIR*) y en **Mi trabajo → Revisiones PIR** (`/pir`), que
  también tiene los informes de tasa de éxito y de cumplimiento. Configuración: `/settings/pir`.

### 24.9 Problemas y errores conocidos (KEDB)

1. En **Problemas**, *Gestionar* abre el ciclo del problema: incidentes vinculados (y buscar más), causa raíz con el
   asistente y sus plantillas, *Aprobar el análisis* (administrador, con causa escrita) y crear el cambio que la
   elimina.
2. Desde el problema se publica el **error conocido** con su solución temporal, los días hasta su revisión y un
   artículo de la base. El artículo que nace así queda **en revisión** e interno.
3. **Errores conocidos** lista la KEDB, con *Marcar como revisado* y la efectividad de cada solución temporal. Los
   errores caducados se revisan solos cada día.

El sistema propone problemas a partir de incidentes repetidos (cada hora). Las plantillas de causa raíz propias se
gestionan desde la misma pestaña (administrador).

### 24.10 Base de conocimiento y su bucle de calidad

- **Una sola base** (30-11-2026, migración 226): los artículos que generaba la IA desde tickets resueltos están aquí (marcados como generados por IA; nacen en borrador y se publican con la revisión de siempre). La búsqueda por significado de la base (sugerencias al agente y al portal, contexto de Nexus) sale del índice común de Documentos con el permiso de quien pregunta; sin modelo de frases busca por palabras. Las preguntas a Documentos sin respuesta y las respuestas valoradas como no útiles se suman a las **preguntas sin respuesta**.

- **Artículos** (pestaña **Base de conocimiento**): borrador, en revisión, publicado y archivado. Con la revisión
  activada (`SD_KB_REQUIRE_REVIEW`), el autor *envía a revisión* y un revisor publica o devuelve con comentarios.
  Cada artículo guarda versiones y se puede volver a una anterior. Un ticket se puede convertir en artículo.
- **Portal**: mientras el cliente escribe su petición ve artículos que podrían resolverla; *Me lo ha resuelto* no
  abre el ticket y cuenta un ticket evitado.
- **Idiomas**: el panel «Versiones en otros idiomas» genera las versiones del portal; cada una queda en revisión.
- **Vista Calidad** (selector *Artículos / Calidad* de la pestaña):
  - respuestas del asistente con **citas** a artículos (`[KB-0001]`);
  - **correcciones de experto** (*Corregir* / *Responder*), que se aplican enseguida a preguntas parecidas;
  - **preguntas sin respuesta** de clientes, agrupadas, con *Responder*, *Crear artículo* o *Descartar*. Desde el
    23-11-2026 son trabajo con dueño: **Seguimiento** (responsable, plazo y estado pendiente / en curso / hecho, con
    aviso al responsable), **Convertir en tarea** (una tarea en el proyecto que elijas, asignada al responsable) y
    **Artículo que la responde**: al **publicar** ese artículo la pregunta pasa a respondida y su tarea a hecha, con
    aviso. *Crear artículo* desde la pregunta la enlaza al artículo nuevo (si se crea en borrador, se cierra al
    publicarlo). Endpoints `PATCH /sd/kb/gaps/{id}/seguimiento`, `POST …/tarea`, `PUT …/articulo` (`sd.completo`;
    la tarea, además, con las reglas de `POST /tasks`); todo auditado. Retención: tipo `sd_kb_gaps`, ahora
    bloqueable también por responsable y tarea;
  - **alertas** de artículos viejos y de artículos contradictorios (pasada diaria a las 03:10 o *Revisar ahora*).
- Cada respuesta del asistente y del chat del portal se puede valorar con pulgar arriba o abajo; un pulgar abajo
  registra la pregunta como sin respuesta.

### 24.11 Página de estado, CSAT y tiempo

- **Página de estado** (*Configuración → Service desk → Página de estado*): componentes con su estado e incidentes
  declarados con actualizaciones. La página pública es `/status?org=<slug>` (anónima, en el idioma de la empresa) y
  hay un fragmento para insertarla en una web. Cada empresa ve solo la suya.
- **CSAT**: al cerrar un ticket, el portal pide al solicitante una valoración de 1 a 5. No se envía encuesta por
  correo: un ticket que se queda en *resuelto* sin cerrar no la pide.
- **Tiempo a partes de horas**: al registrar tiempo en un ticket se puede marcar *facturable*. Si el ticket tiene
  proyecto, pasa a tus partes con las reglas de siempre (pertenecer al proyecto, tener tarifa, fecha no bloqueada,
  topes, medias horas). Si una regla lo impide, el tiempo se queda en el ticket y la pantalla dice por qué. Ver
  [21. Imputaciones y partes de horas](#21-imputaciones-y-partes-de-horas).

### 24.12 Diseñador de flujos, herramientas y paneles

- **Diseñador de flujos de soporte** (`/sd/workflow-designer`, también desde *Configuración → Service desk*): grafos
  con nodos de inicio, fin, estado, decisión, aprobación, espera, aviso, llamada HTTP y crear ticket. Se valida, se
  guardan versiones y se publica una. El nodo de inicio puede declarar *Arranca solo cuando* (se crea, cambia de
  estado, se incumple el SLA…) y una condición (`priority == p1_critical`). Un flujo no arranca dos veces sobre el
  mismo ticket.
- **Herramientas**: asignación recomendada (reglas ponderadas, sin modelo entrenado), resolución automática,
  correlación de alertas, despliegue de cambios, asistente de llamadas (clasifica turnos ya transcritos; no hay
  telefonía), cola por riesgo y agente autónomo.
- **Agente autónomo**: apagado por defecto; se enciende por empresa en *Configuración → Service desk → Agente
  autónomo*, en modo **sugerir** (deja la propuesta para *Aplicar* o *Descartar*) o **ejecutar**. Prueba primero los
  playbooks de la empresa. Un ticket que habla de seguridad siempre va a una persona.
- **Mi panel**: widgets por vista (operación, responsable, dirección). Cada persona guarda el suyo; un administrador
  puede guardar el de la empresa.
- **Panel de soporte** (`/support-dashboard`): métricas ITIL (MTTR, FCR…) y rendimiento de agentes de los últimos N
  días.
- **Panel del agente** (`/agent-dashboard`): eliges persona y periodo (7–90 días) y ves abiertos, resueltos, tiempo
  medio, cumplimiento del SLA y CSAT. El mérito es del agente asignado **ahora**.
- **Asistente del portal**: en el portal, *Autoservicio → Asistente y chat*. El cliente pregunta por sus tickets,
  busca en la base de conocimiento o pide algo del catálogo; las peticiones (y el restablecimiento de contraseña, si
  la empresa tiene ese servicio) solo se **proponen** y se crean cuando el cliente confirma. Sin IA disponible,
  funciona por palabras clave y lo dice.

#### Consejos

- El solicitante, el agente, el proyecto, el cliente y el CI del ticket son enlaces, y la dirección guarda la pestaña, los
  filtros y lo que tengas abierto: cópiala para enseñárselo a otra persona.
- Cada apunte de **tiempo** lo corrige su autor o la administración, mientras no haya pasado a los partes de horas.
- *Convertir en artículo*, en la resolución, crea un borrador con el problema y la solución. Los tickets relacionados se
  unen con *Vincular*.
- El **incidente mayor** se abre desde su lista. Lo corrige, resuelve, cierra o reabre la administración; para resolverlo
  hay que explicar cómo.
- Un artículo guarda sus versiones: se leen y se recuperan sin perder la actual. Un cambio se **cancela**, no se borra.
- Abre un ticket concreto con `/service-desk?ticket=<id>`: es el enlace de cada aviso.
- Antes de responder, mira el bloque *Posibles duplicados*: fusionar a tiempo ahorra dos conversaciones.
- Usa *Pendiente del cliente* en vez de dejar el ticket en curso: para el SLA y la respuesta del cliente lo
  reanuda sola.
- Si un cambio «estándar» te da error al crearlo, el modelo está suspendido, caducado o no cubre tus CIs: el
  mensaje dice el motivo.
- Los ajustes `SD_*` y `SLA_*` se cambian en caliente por empresa; la lista está en
  [docs/REFERENCIA_DE_AJUSTES.md](REFERENCIA_DE_AJUSTES.md).

#### Más detalle

[docs/SERVICE_DESK.md](SERVICE_DESK.md): ciclo de vida y avisos, SLA/OLA/UC, escalado, correo, catálogo,
cambios estándar, monitorización, KB, tareas de fondo, credenciales, ajustes y límites conocidos.

---

## 25. CMDB, software y vulnerabilidades

**Qué es.** La base de datos de configuración (CMDB): los elementos de configuración (CI), sus relaciones y su
impacto; y, encima, qué software corre en cada CI, con qué está hecho (SBOM), qué vulnerabilidades le afectan, cómo
se remedian y cuál es el índice de riesgo. Hay **una sola CMDB**: la misma que se elige en un ticket, un problema o
un cambio.

**Para quién.** `/cmdb` con `cmdb.ver` (dirección y PM). Las pestañas de software y riesgo, con `software.ver`
(dirección y PM); escribir en ellas, `software.gestionar`; aprobar excepciones y líneas base, `software.aprobar`
(dirección). Agentes, clases y descubrimiento, solo administración.

**Pestañas de la CMDB**: **Inventario**, **Topología**, **3D e impacto**, **Impacto**, **Software**, **Dónde se
usa**, **Por máquina**, **Vulnerabilidades**, **Riesgo** y, para administración, **Agentes**, **Clases**, **Clases
propias** y **Descubrimiento**.

### 25.1 CIs y relaciones

1. *Nuevo CI*: código automático (`CI-0001`), clase (servidor, base de datos, aplicación, contenedor…), estado
   (operativo, degradado, mantenimiento, retirado), entorno, criticidad, host, IP, versión y los **datos propios de
   su clase** (sistema operativo y RAM de un servidor, motor y puerto de una base de datos…).
2. **Relaciones** (icono de enlace): *depende de*, *aloja a*, *conecta con*, *tiene copia en*, *lo monitoriza*,
   *forma parte de*. Se leen desde el CI que las tiene («web-01 aloja a Portal»).
3. **Historial** (icono de lista): cada campo que cambia, quién y cuándo; lo que cambia el descubrimiento sale como
   «por el descubrimiento».
4. **Impacto**: radio de impacto de un CI y qué se rompe si se retira. Alimenta el análisis de impacto de los
   cambios, la topología, el grafo 3D y la correlación de alertas.
5. **Borrar** un CI lo oculta del inventario; los tickets, problemas y cambios que lo citan lo conservan.

En *Clases* se decide qué datos pide cada clase base; en *Clases propias*, cada empresa crea sus clases sobre una
clase base.

### 25.2 Descubrimiento y agentes

- **Descubrimiento**: proveedores AWS, Azure, GCP, Kubernetes, vSphere y SNMP, con su configuración guardada
  cifrada, lanzar uno o todos, ver sus ejecuciones y *Aprobar línea base*. Un escaneo completo retira lo que el
  proveedor ya no encuentra. Si cambia la configuración de un CI, se marca **deriva** hasta que se aprueba la línea
  base. Hay reconciliación de duplicados con *Fusionar duplicados*.
- **Agentes**: se registra un agente por servidor y se copia su token (solo se enseña una vez). Cada envío actualiza
  su CI y, si trae inventario, su software y su activo en ALM. Revocar un agente rechaza sus envíos.
- **Escaneos de software** (SSH en Linux, WinRM en Windows, API de un EDR/RMM): se configuran en *Configuración →
  Service desk → Software y vulnerabilidades* (`/settings/cmdb-software`) y se lanzan con *Escanear ahora* desde la
  pestaña Software.

Ninguno de estos conectores se ha probado contra un proveedor real: solo con respuestas simuladas.

### 25.3 Inventario de software y composición (SBOM)

1. **Software**: cuadro de mando y catálogo de productos con filtros. La ficha de un producto enseña versiones con
   fin de soporte, composición en árbol, instancias desplegadas, vulnerabilidades, licencias de ALM y grafo.
2. **Importar** sobre una versión: SBOM CycloneDX o SPDX, ficheros de dependencias (`package-lock.json`,
   `composer.lock`, `requirements.txt`, `poetry.lock`, `pom.xml`, `go.mod`, `Cargo.lock`…, también varios a la vez o
   en un zip), CSV, informes de Trivy o Grype, o *desde Activos* (las instalaciones de ALM).
3. **Dónde se usa**: buscador del tipo «nginx», «php < 8.2» o `pkg:npm/lodash`.
4. **Por máquina**: el software de un CI, sus versiones, configuración, deriva, hallazgos, activo y licencias.

Una versión que no se puede fijar queda como **versión desconocida** y sus avisos salen como «posible afectado».
Los secretos de las configuraciones leídas nunca se guardan: se enmascaran.

### 25.4 Vulnerabilidades e índice de riesgo

- **Fuentes de avisos** (todas opcionales): OSV.dev, NVD, GitHub Advisories, EPSS, KEV y endoflife.date, o un
  fichero importado si no hay red.
- **Hallazgos**: cada aviso que casa con un paquete o CPE en una versión afectada. La **prioridad** (0-100) combina
  CVSS, KEV, EPSS, criticidad, exposición y entorno, y guarda su desglose. Cada severidad tiene su **plazo de
  remediación** (15/30/90/180 días; 7 si está en KEV).
- **Gestión** (*Vulnerabilidades*): triaje, en curso, resuelto (verificado al reevaluar), mitigado, falso positivo o
  aceptado. Desde el hallazgo se abre un **ticket**, un **cambio** o una **tarea**. Una **excepción** lleva motivo,
  controles y caducidad, y la aprueba la bandeja o un administrador, nunca quien la pide.
- **Riesgo**: índice 0-100 de la empresa, un cliente (o unidad interna), un servicio, una máquina o una aplicación,
  con sus factores, tendencia y comparación; **plan de reducción** de X a Y; métricas (MTTP, densidad, SO sin
  soporte); superficies (Internet, contenedores, nube); controles compensatorios; intentos de explotación; informes
  programados.

#### Consejos

- Empieza por *Dónde se usa* cuando llega un CVE: te dice software, máquinas, servicios y clientes en una búsqueda.
- La CMDB avisa con un enlace cuando falta configuración (sin fuentes de avisos, sin conexiones de escaneo); el
  enlace solo lo ve quien tiene `software.config`.
- El análisis de impacto de un cambio ya incluye el software y los hallazgos de los CIs afectados.

#### Fichas y duplicados

- Pulsa un CI en cualquier pantalla (`/cmdb?id=`) para ver sus datos, atributos, zona, relaciones y tickets. Se edita ahí
  mismo con `cmdb.gestionar`.
- Donde antes se escribía el código del CI, ahora se busca por código, nombre, host o IP.
- **Fusionar duplicados** (solo administración, en el informe de duplicados): tickets, relaciones y activos pasan al que se
  conserva y el otro queda retirado, con constancia en el historial de los dos.

#### Más detalle

[docs/CMDB_SOFTWARE_Y_VULNERABILIDADES.md](CMDB_SOFTWARE_Y_VULNERABILIDADES.md) (modelo, fuentes, fórmulas
de prioridad y de riesgo, importación, escaneos, GRC y límites) y el apartado 13 de
[docs/SERVICE_DESK.md](SERVICE_DESK.md) (CMDB y descubrimiento).

---

## 26. Licencias y activos (ALM)

**Qué es.** El inventario único de lo que la empresa **posee**: licencias, equipos, proveedores y contratos; quién
tiene qué y desde cuándo; lo que cuesta y a quién se imputa; si se usa de verdad; y si se cumple lo contratado. La
CMDB responde a «qué se ejecuta»; ALM, a «qué se ha comprado y quién lo tiene».

**Para quién.**

| Pantalla | Ruta | Capacidad |
|---|---|---|
| Licencias y activos | `/alm` | `alm.ver` (dirección y PM); escribir y ver lo económico, `alm.gestionar` (responsables) |
| Altas y bajas de equipos | `/alm/altas-y-bajas` | `equipo.ver`; bajas y kits, `alm.personas` (dirección, PM, RRHH) |
| Mis equipos y licencias | `/my-equipment` (menú *Mi trabajo*) | Cualquiera con sesión, cada uno lo suyo |
| Fuentes de uso de licencias | `/settings/alm-fuentes` | Administración |

### 26.1 Pestañas de `/alm`

| Grupo | Pestañas |
|---|---|
| Inventario | Resumen, Licencias, Activos, Proveedores, Contratos |
| Quién tiene qué | Asignaciones, Préstamos, Actas, Historial |
| Costes y contratos | Costes, Renovaciones, Conciliación, Centros de coste, Cumplimiento |
| Uso real | Uso, Recuperación, Ajuste de nivel, Cumplimiento, Software no controlado |

`/alm?tab=<pestaña>` abre una directamente.

Cada activo, licencia, contrato y proveedor tiene su **ficha**, con dirección propia (`/alm?id=`, `?licencia=`, `?contrato=`,
`?proveedor=`). Desde ella se va al titular, al CI, al cliente y al resto de lo contratado, y se edita con `alm.gestionar`.

### 26.2 Activos y hardware

1. **Alta del activo** (*Activos*): tipo (portátil, sobremesa, servidor, móvil, monitor, VM…), número de serie,
   precio, vida útil y, en *Ciclo de vida y CMDB*, el CI que sostiene, garantía, fin de vida, fin de leasing y
   próximo mantenimiento.
2. **Ciclo de vida**: pedido → en almacén → asignado o prestado (con fecha de devolución) → reparación → baja →
   reciclaje; también perdido o robado. El estado y el titular **no se editan**: cambian con las acciones (asignar,
   prestar, devolver, reparar, dar de baja).
3. **Actas**: al entregar o devolver un equipo a una persona se genera el acta con checklist, estado físico, fotos y
   PDF, y se firma (en la propia aplicación o con el proveedor de firma configurado). El checklist (elementos de
   `ALM_HANDOVER_CHECKLIST`) es un formulario del motor común: cada elemento «OK / no OK» con comentario
   (docs/AUDITORIAS.md §16.8.1).
4. **Vencen pronto**: arriba de *Activos*, lo que vence en 30, 60, 90 o 180 días. El botón de renovación abre una
   petición de servicio con el CI del activo (y cada día se abre sola para lo que vence en `SD_ASSET_REFRESH_DAYS`).

### 26.3 Licencias y asignaciones

- **Métricas de licencia**: por usuario nominal, por dispositivo, concurrente (por pico medido), por volumen y de
  sitio. Niveles (`tier`) y SKU para comparar ediciones.
- **Asignación universal**: una licencia o un equipo se asigna a una persona, un proyecto, un departamento, un
  cliente o un equipo; en modo asignación, préstamo o **bolsa** (un proyecto recibe asientos y los reparte). Nada se
  borra: se cierra, y el *Historial* dice quién tuvo qué, cuándo y por qué.
- Si la empresa tiene un flujo de aprobación para asignaciones, la asignación nace pendiente y se decide en la
  bandeja de Aprobaciones.
- La clave de licencia se guarda cifrada; verla queda en auditoría.

### 26.4 Costes, renovaciones y conciliación

- **Costes**: coste por titular y día (suscripciones repartidas por día, perpetuas y equipos amortizados, asientos
  ociosos aparte), imputado a proyecto, centro de coste y cliente. Suma en la rentabilidad del proyecto y en el EVM,
  y hay informe de refacturación con margen (es un informe: no emite facturas).
- **Renovaciones**: avisos antes del fin del preaviso; decisión de renovar, reducir o cancelar con el uso real a la
  vista. Sin decisión, una renovación automática prorroga un periodo.
- **Conciliación**: factura del proveedor frente a lo que dice el contrato y frente al gasto que la paga, con
  tolerancia; las discrepancias revisadas se aceptan con nota.

### 26.5 Uso real, conectores y recuperación

1. **Conectar fuentes** (`/settings/alm-fuentes`): Microsoft 365 / Entra ID, Intune, Google Workspace, Okta, Jamf
   Pro, los accesos y el SSO de contecflow, y el agente de inventario de la CMDB. Cada una con credenciales de la
   propia empresa, *probar*, sincronización manual o cada hora, y mapeo de productos a licencias.
2. **Uso**: cada asignación sale *en uso*, *infrautilizada*, *sin uso* o *sin datos*. Los días de ausencia aprobada
   se descuentan, e «instalado» no cuenta como «usado».
3. **Recuperación** (*harvesting*): con una política del dominio «licencias» se avisa a la persona, luego a su
   responsable, y se libera la licencia (o se pide aprobación). Se protege a quien está ausente, a la asignación
   reciente y a lo que no tiene datos. La persona puede pulsar *La sigo necesitando* en *Mis equipos y licencias*.
4. **Ajuste de nivel**: propone bajar de edición a quien no usa los servicios que justifican la superior, con el
   ahorro calculado.
5. **Cumplimiento**: posición de cada licencia según su métrica (déficit, excedente, conforme), exposición y coste
   ocioso; exportable a CSV o Excel para una auditoría.
6. **Software no controlado**: gastos de software, productos de las fuentes y aplicaciones SSO/OAuth sin licencia en
   ALM. *Alta* crea la licencia; *Descartar* lo marca como no controlado.

Ningún conector se ha probado contra un tenant real: solo con dobles.

### 26.6 Altas y bajas de equipos

`/alm/altas-y-bajas`, pestañas **Bajas**, **Devoluciones**, **Kits propuestos**, **Kits de alta**, **Peticiones** y
**Catálogo**:

- **Bajas**: al desactivar a una persona (a mano, por SCIM o por fin de contrato) se abre su expediente: se liberan
  sus licencias (al momento o N días después) y se abre una devolución con ticket por cada equipo.
- **Kits de alta**: qué licencias y equipos recibe cada perfil; al dar de alta a alguien se propone el kit y su
  responsable lo confirma con un clic. Lo que no hay en almacén se pide por compra.
- **Catálogo**: los servicios «Pedir licencia» y «Pedir equipo» del catálogo del Service Desk, con aprobación de
  varios niveles; al aprobarse, la petición da el alta en ALM o abre la compra.

#### Consejos

- Enlaza cada activo físico con su CI: así el análisis de impacto de la CMDB enseña los equipos afectados.
- Para un contrato de soporte, rellena el *Plazo del proveedor (UC, horas)*: es lo que activa el reloj UC en los
  tickets (ver [24.4](#244-sla-ola-uc-calendarios-y-escalado)).
- Antes de renovar, mira la pestaña *Uso*: la decisión de renovación guarda una foto del uso que había.

#### Más detalle

No hay documento propio en `docs/`. El enlace con el Service Desk está en el apartado 14 de
[docs/SERVICE_DESK.md](SERVICE_DESK.md); los ajustes del grupo `alm`, `licencias_uso` y
`licencias_integracion`, en [docs/REFERENCIA_DE_AJUSTES.md](REFERENCIA_DE_AJUSTES.md).

---

## 27. Clientes, CRM y pipeline

**Qué es.** La ficha maestra de cada cliente (de la que cuelgan proyectos, contratos, licencias, tickets y accesos
al portal), el embudo comercial de oportunidades, los contratos comerciales y el NPS con la salud del cliente.

**Para quién.** Las pantallas `/clients`, `/pipeline`, `/contracts` y `/nps` se abren con `finanzas.ver` (dirección
y PM), en el grupo **Clientes y finanzas** del menú. Gestionar el cliente y su portal pide `clientes.gestionar`;
calcular la salud, `clientes.dirigir`. Contratos con IA (`/contracts-ai`) pide `ia.ver`.

### 27.1 Clientes (`/clients`)

1. *Nuevo cliente*: nombre, nombre corto, NIF, sector, estado (en captación, activo, inactivo, perdido), datos de
   contacto y el contacto principal (elegido o nuevo). El tipo distingue **externos** de **unidades internas** (ver
   [28. Clientes internos](#28-clientes-internos)).
2. Busca y filtra por estado; cambia entre vista de lista y de tarjetas.
3. Abre un cliente. Pestañas: **Contactos** (principal, facturación, técnico, dirección, soporte…), **Proyectos**
   (vincular y desvincular), **Contratos**, **Licencias**, **Facturas** (en una unidad interna, *Coste y
   presupuesto*), **Tickets SD** y **Portal**. Cada fila abre su ficha en su pantalla.
4. **Portal** tiene sus subpestañas: **Accesos** (usuarios del portal), **UAT**, **Solicitudes**, **Mensajes**,
   **Documentos** y **Configuración** (idioma por defecto del portal, máximo de usuarios, si el cliente puede editar
   su perfil y cambiar la contraseña, nivel de SLA…). Ver [29. Portal de clientes](#29-portal-de-clientes).
5. *Editar* abre la ficha. No hay botón de borrar cliente.

Las actividades comerciales (notas, llamadas, correos, reuniones) se apuntan en la ficha de cada oportunidad del pipeline.

### 27.2 Pipeline comercial (`/pipeline`)

1. *Nueva oportunidad*: nombre, cliente existente (o nombre de uno nuevo), valor, probabilidad, tipo de contrato,
   tarifa, inicio previsto, duración y cierre previsto.
2. **Etapas**: Lead → Cualificado → Propuesta → Negociación → Ganado; además Perdido y Cancelada. Se cambia la etapa
   desde la tarjeta; solo se ofrecen los pasos permitidos (Ganado y Cancelada son finales; una perdida puede volver
   a Lead).
3. En el detalle (también desde la tarjeta del tablero): **Actividades**, *Generar propuesta* (rellena la plantilla
   elegida de *Configuración → Finanzas → Plantillas de propuesta* o la de serie; no usa IA), *Ver propuesta* y *Marcar enviada* (anota
   la fecha; no envía nada).
4. *Convertir a proyecto*: crea el proyecto en planificación con el presupuesto y la tarifa de la oportunidad, su
   contrato de ingresos y marca la oportunidad como ganada. Desde entonces se edita el proyecto, no la oportunidad.

**Regla de totales** (la misma en la pantalla, la API, BI, informes y el asistente):

| Concepto | Qué cuenta |
|---|---|
| Valor del pipeline abierto | Lead, Cualificado, Propuesta y Negociación |
| Previsión ponderada (importe × probabilidad) | Solo las abiertas |
| Tasa de éxito | Ganadas / (ganadas + perdidas) |
| Sin decisión (canceladas) | Fuera del pipeline y de la tasa; se dan aparte |

Una perdida o cancelada no suma aunque conserve una probabilidad. Las ganadas no son pipeline: son contratación. El
filtro de estado (Todas, Abiertas, Ganadas, Perdidas, Canceladas) filtra el tablero y la lista, no los KPI. Detalle
en [docs/PIPELINE_COMERCIAL.md](PIPELINE_COMERCIAL.md).

### 27.3 Contratos y contratos con IA

- **Contratos** (`/contracts`): contrato comercial por proyecto. El tipo decide el dato obligatorio: precio cerrado
  (importe total), tiempo y materiales (tarifa), bolsa de horas (horas) o cuota mensual (importe mensual). Estados:
  borrador, activo, vencido, cancelado. Dentro, **órdenes de trabajo** (abierta, en curso, completada, facturada).
  Cliente, tipo e inicio solo se cambian en borrador; un contrato con órdenes no se elimina.
  Las horas consumidas de una bolsa son las imputadas en el proyecto entre las fechas del contrato. Ningún contrato
  vence solo, y «facturada» en una orden es una etiqueta: no crea factura.
- **Contratos con IA** (`/contracts-ai`): se abre desde el enlace de la cabecera de la ficha del proyecto. Analiza el
  texto o el PDF de un contrato con el proveedor de IA y guarda los análisis por proyecto. Necesita un proveedor de
  IA configurado (ver [38. Inteligencia artificial](#38-inteligencia-artificial)).

### 27.4 NPS y salud del cliente (`/nps`)

1. Elige un cliente y registra una respuesta de 0 a 10; se clasifica como promotor, pasivo o detractor.
2. Consulta el resumen de NPS de N días, lee cada respuesta (filtra por categoría) y el histórico de salud.
3. *Calcular salud* guarda una foto con sus componentes; la clasificación ordena a los clientes **activos** por su
   última foto (una por cliente; no entran los desactivados, inactivos ni perdidos).

**Cómo se calcula la salud** (24-11-2026; un único cálculo, `customer_health_service.compute_composite_health`,
el mismo para *Calcular salud* y para `GET /clients/{id}/health-composite`). Cinco componentes 0-100 con los pesos
`HEALTH_WEIGHT_*` (ajustes en vivo por empresa; se normalizan si no suman 1):

| Componente | Medida |
|---|---|
| NPS | NPS clásico (% 9-10 − % 0-6) de las respuestas NPS de `HEALTH_NPS_LOOKBACK_DAYS`, llevado a 0-100. Las valoraciones CSAT 1-5 del portal interno no cuentan. |
| Entrega | Hitos a tiempo / hitos evaluables de los proyectos vivos del cliente: vencidos o completados en la misma ventana; a tiempo = completado en o antes de `due_date`; vencido sin completar = tarde. |
| Presupuesto | % de proyectos en curso con presupuesto cuyo coste real (el cálculo único de margen, el del panel) no supera `budget_amount`. |
| Tickets | Resueltos en `HEALTH_TICKET_LOOKBACK_DAYS` sin incumplir el SLA de resolución, frente a esos más los abiertos que ya lo incumplieron. |
| Portal | `HEALTH_PORTAL_BASE_SCORE` + `HEALTH_PORTAL_SCORE_PER_SESSION` × sesiones de sus usuarios del portal (tope 100). Sin usuarios del portal: sin datos. |

**Sin datos** (estándar Gainsight / ChurnZero): el componente no puntúa y su peso se reparte proporcionalmente entre
los que tienen datos; la pantalla lo muestra con «—». Si no hay ningún dato, la salud es `HEALTH_DEFAULT_NO_DATA` y la
categoría `no_data` (`data_coverage` = parte del peso medida). La foto guarda NPS, entrega y presupuesto en su
columna y tickets + portal combinados por sus pesos en `activity_component` (el desglose, en `note`). Cada foto
(automática o manual) queda en el registro de auditoría con quién la hizo. Retención configurable en GRC:
`client_health_snapshots` (fotos) y `client_nps_responses` (respuestas NPS de clientes externos: nombre y comentario
son datos personales). Las encuestas del portal de clientes no alimentan el NPS.

**Métricas BI** `nps_by_client` y `nps_trend` (24-11-2026): dan el NPS real (−100 a 100, % promotores − %
detractores), no la media de la nota 0-10 que daban antes con la etiqueta «NPS medio»; la media sigue en `avg_score`.
Los informes guardados con estas métricas cambian de escala.

#### Consejos

- Crea primero el cliente y luego la oportunidad eligiéndolo de la lista: la conversión a proyecto lleva cliente,
  tarifa y fechas.
- Una oportunidad perdida o cancelada no se convierte en proyecto.

#### Más detalle

[docs/PIPELINE_COMERCIAL.md](PIPELINE_COMERCIAL.md). Facturación y rentabilidad, en
[32. Finanzas](#32-finanzas-facturación-gastos-rentabilidad-y-presupuestos).

---

## 28. Clientes internos

**Qué es.** Las unidades de la propia compañía (departamentos, unidades de negocio, filiales, centros de coste)
gestionadas con el mismo modelo de cliente: se les informa lo que cuestan (**showback**), se les carga sin factura
legal (**chargeback**) o se les factura con precio de transferencia (**intercompañía**), y entran con su login a un
portal interno, **Mi departamento**.

**Para quién.**

| Capacidad | Quién | Qué abre |
|---|---|---|
| `interno.portal` | Personal interno | Mi departamento (`/mi-departamento`), solo sus unidades |
| `interno.gestionar` | Dirección y PM | Clientes internos (`/internal-clients`): cuadro, costes, borradores de cargo, beneficios, adopción, papeles |
| `interno.cargos` | Dirección | Emitir, exportar y anular cargos; servicios compartidos y su reparto |

### 28.1 Dar de alta una unidad

1. En **Clientes** (`/clients`), *Nuevo cliente* con tipo **interno**: subtipo, departamento, área, centro de coste,
   empresa del grupo (para intercompañía), responsable de negocio y finanzas (modo, método de coste, tabla de
   tarifas, margen, cuenta contable).
2. **Quién es de la unidad** se deduce solo: las personas cuyo departamento coincide con el de la unidad, su centro
   de coste o su área, más el responsable y las personas designadas. No hay altas manuales.
3. Designa papeles en la ficha de la unidad: **delegado** (actúa como responsable), **finanzas** (ve costes) y
   **usuario clave** (firma UAT).

### 28.2 Coste, cargos y presupuesto

- **Coste** de la unidad por fuente: horas (a coste o a tarifa interna), proyectos a precio cerrado, peticiones del
  catálogo con precio interno, licencias y equipos (de ALM), aplicaciones propias y el **reparto de servicios
  compartidos** (por usuarios, tickets, licencias, software o porcentaje fijo).
- **Cargos** (pestaña *Cargos*): *Generar* crea el borrador del mes; luego se emite, se exporta o se anula.
  Showback: es un informe. Chargeback: nota de cargo interna sin IVA, exportable a CSV de asientos. Intercompañía:
  al emitir crea una factura real.
- **Presupuesto**: el presupuesto aprobado del año con la unidad como cliente. Un cargo que deja el consumo por
  encima del 100 % pasa a *por aprobar*; lo aprueba el responsable de la unidad (o la bandeja), nunca quien lo generó
  ni quien lo emitió.
- **Servicios compartidos** y la cuenta contable de TI: *Configuración → Finanzas → Clientes internos*
  (`/settings/clientes-internos`). Sin cuenta de TI, la exportación se niega y el cuadro avisa.

### 28.3 Pantallas

- **Clientes internos** (`/internal-clients`): pestañas **Cuadro de dirección** (coste por unidad y por fuente,
  presupuesto frente a real con semáforo, cartera), **Cargos**, **Unidad** y **Beneficios**.
- **Mi departamento** (`/mi-departamento`, menú *Mi trabajo*): **Resumen**, **Proyectos**, **Hitos** (el responsable
  firma o rechaza), **Pruebas de aceptación** (firma el usuario clave o el responsable), **Tickets y SLA**, **Coste y
  presupuesto** (solo responsable y finanzas), **Peticiones** (pedir proyecto o servicio por el
  [31. Flujo de demanda](#31-flujo-de-demanda); sin flujo configurado, va a la cartera) y **Adopción y beneficios**.
  La satisfacción (NPS o CSAT) admite una respuesta por persona y mes.
- Cartera, Rentabilidad y los paneles de proyectos tienen un filtro **externos / internos**.

#### Consejos

- Pon siempre un responsable de negocio: sin él, nadie puede aprobar un exceso de presupuesto y el informe de
  cumplimiento lo marca.
- Con método «tarifa interna», asigna la tabla de tarifas; sin ella la ficha avisa.

#### Más detalle

[docs/CLIENTES_INTERNOS.md](CLIENTES_INTERNOS.md): modelo, papeles, fórmulas de coste, cargos, portal interno,
GRC, API y pruebas.

---

## 29. Portal de clientes

**Qué es.** Una aplicación aparte, sin el menú de contecflow, en la que los contactos de un cliente entran con su
correo y contraseña para seguir sus proyectos, probar, pedir, abrir tickets, hablar con el equipo y aprobar facturas.
Los usuarios del portal no son usuarios de la aplicación.

**Para quién.** Los contactos del cliente con acceso al portal (`/portal`). Lo administran quienes tienen
`clientes.gestionar` (ficha del cliente) y `finanzas.ver` (`/client-portal`).

### 29.1 Qué ve el cliente (`/portal`)

| Grupo | Sección | Qué hace |
|---|---|---|
| Resumen | Inicio | Panel de sus proyectos |
| Entrega | Hoja de ruta | Avance, hitos y entregables, con sus fechas y la descripción de cada entregable |
| Entrega | Pruebas UAT | Sesiones de aceptación: enviar resultados y reportar fallos |
| Entrega | Solicitudes | Pestaña *Demandas* (el [31. Flujo de demanda](#31-flujo-de-demanda)) y las peticiones de cambio clásicas (crear, decidir el presupuesto, retirar) |
| Soporte | Autoservicio | Sus tickets, nuevo ticket desde el catálogo público o formularios, comentarios, valoración CSAT, base de conocimiento y *Asistente y chat* |
| Soporte | Mensajes | Chat con el equipo y conversaciones formales. Las formales (24-11-2026) tienen imágenes y adjuntos, emojis y reacciones, responder citando, editar y borrar el propio mensaje (con rastro), enlaces, «escribiendo…», leído, tiempo real y llamadas/videollamadas que **solo inicia el equipo** (el cliente acepta, rechaza o cuelga). La pestaña «Chat» (conversaciones del chat interno con el cliente, migración 210) tiene lo mismo. Ver [docs/portal/CHAT_DEL_PORTAL.md](portal/CHAT_DEL_PORTAL.md) |

> **Grabación de llamadas con clientes** (24-11-2026, migración 214): si la empresa lo activa (Configuración › Portal › Chat del portal, apagado por defecto), el operador puede proponer grabar una llamada; el cliente ve un aviso y decide; solo se graba si todos los clientes consienten, todos ven «Grabando» y el cliente puede retirar el consentimiento en cualquier momento (la grabación se para). Cada consentimiento queda como evidencia (quién, cuándo, texto, IP). Los tres chats del portal tienen además conversaciones de ejemplo en los datos demo. [docs/portal/CHAT_DEL_PORTAL.md §12–13](portal/CHAT_DEL_PORTAL.md)

| Documentación | Documentos | Ver y firmar con un clic (registro de firma, no firma electrónica cualificada) |
| Documentación | Wiki | Páginas publicadas para el portal |
| Documentación | Facturas | Facturas emitidas (solo con permiso de ver presupuesto); aprobar o rechazar |
| Cuenta | Notificaciones, Encuestas, Mi perfil | Avisos, encuestas, perfil, apariencia, idioma y contraseña |

Además hay un chat con IA en cada página, que solo ve los proyectos asignados al cliente. Aprobar una factura anota
la decisión del cliente y avisa al equipo; no cambia el estado de la factura.

### 29.2 Dar acceso a un cliente

1. **Clientes** → ficha del cliente → **Portal** → **Accesos**.
2. Crea el usuario: nombre, correo, contraseña (o generada por el sistema), proyectos que verá y permisos. Se aplica
   el máximo de usuarios del portal del cliente. Las credenciales se muestran una sola vez.
3. *Reenviar acceso* genera una contraseña nueva y la envía. Una contraseña generada por el sistema obliga al
   cliente a cambiarla al entrar: hasta entonces solo ve la pantalla de cambio.
4. *Forzar restablecimiento* (con motivo) cierra sus sesiones, le obliga a cambiar la contraseña y, si se pide, le
   manda el enlace.

El usuario del portal hereda la empresa de su cliente: ve solo los proyectos que se le asignan.

**Un correo en varias empresas** (migración 208). El correo del usuario del portal es único **dentro de cada
empresa** (sin distinguir mayúsculas), no en toda la instalación: la misma persona puede tener acceso al portal de
dos empresas, con contraseñas propias. Al entrar:

- Si la empresa se sabe por el **código de acceso del portal** (`/portal?empresa=<código>`, el código de la empresa)
  o por el **dominio propio** con el portal activado, se entra en esa sin preguntar.
- Si no, y la contraseña vale en varias empresas, el portal pide **elegir la empresa**. La lista solo muestra
  aquellas en las que esa contraseña vale; las demás no se revelan.
- La elección queda en la auditoría (`PORTAL_LOGIN_EMPRESA_ELEGIDA`, con la vía: elección, código o host).

**Contraseña, eliminar y archivar** (`clientes.gestionar`):

- **Al dar acceso**, la contraseña se genera y se envía por correo (por defecto) o se pone a mano: mostrar u
  ocultar, generar una aleatoria, *Obligar a cambiarla en el primer acceso* (marcada por defecto) y envío opcional
  por correo al titular. Después se cambia con **Establecer contraseña**.
- Cumple la política de contraseñas de la empresa, solo se guarda con hash, nunca vuelve en la API ni queda en la
  auditoría, y al ponerla se cierran las sesiones del usuario.
- **Eliminar** lo decide el servidor: sin historial, se borra; con historial, se **archiva** (no entra, sale de las
  listas salvo con *Ver archivados*, conserva su historial y se puede **Restaurar**).
- Todo queda en `audit_log`. La supresión RGPD es una acción aparte, para administradores ([15.3](GUIA_DE_IMPLANTACION.md#153-rgpd)).
  Detalle en [docs/seguridad/politicas_de_cuenta.md](seguridad/politicas_de_cuenta.md) §3 ter.

### 29.3 Contraseña olvidada

En la entrada del portal, *¿Olvidaste tu contraseña?* pide el correo y envía un enlace (la respuesta es la misma
exista o no la cuenta). Con el mismo correo en varias empresas llega un enlace por cada una, con la marca de su
empresa, y cada enlace cambia solo la contraseña de esa empresa; con código de acceso o dominio propio, solo el de
esa empresa. La pantalla del enlace dice de qué empresa es la cuenta. El enlace lleva a `/portal/reset-password`, vale 30 minutos y una sola vez, aplica la
política de contraseñas de la empresa y, al guardar, cierra todas las sesiones del portal de ese cliente. Detalle
en [docs/seguridad/politicas_de_cuenta.md](seguridad/politicas_de_cuenta.md).

### 29.4 Idiomas del portal

El portal está en ocho idiomas: español, inglés, francés, alemán, italiano, portugués, polaco y chino. El idioma se
elige con la misma cadena que la aplicación ([§17.9](#179-idiomas)) con sus ocho idiomas: el que eligió a mano el
usuario del portal (Mi perfil, el selector o el enlace de un correo), si no el de su navegador, si no el idioma por
defecto del portal de su cliente (ficha → Portal → Configuración) o el de la empresa proveedora, y si no el de la
instalación (`DEFAULT_LANGUAGE`). Las traducciones
del contenido (artículos de la base de conocimiento, por ejemplo) se revisan en *Configuración → Portal de clientes
→ Traducciones del portal*.

### 29.5 Estado público de un proyecto (`/portal/view/:token`)

Página de solo lectura, sin login, con el estado, los hitos y los entregables de un proyecto, a la que se llega por
un enlace firmado que caduca (`PORTAL_SHARE_LINK_EXPIRE_HOURS`, 72 h por defecto). Se crea, se copia y
se revoca en **Portal de clientes › Enlaces de seguimiento** (o por API: `POST /api/v1/portal/share-link/{project_id}`);
la dirección solo se enseña al crearlo.

### 29.6 Administración del portal (`/client-portal`)

En **Clientes y finanzas → Portal de clientes**, la gestión del portal **por proyecto** (la ficha del cliente la hace
por cliente): pestañas **Contactos**, **UAT** (crear y editar sesiones y casos, gestionar y reabrir fallos),
**Solicitudes** (responder, y corregir la respuesta mientras el cliente no decida), **Mensajes**, **Documentos**
(publicar, corregir, retirar), **Wiki** (páginas visibles en el portal) y **Enlaces de seguimiento**. Lo que el cliente
ya firmó no se edita.

### 29.7 Formularios públicos

*Configuración → Portal de clientes → Formularios públicos* (`/settings/public-forms`, capacidad
`portal.formularios`, dirección y PM):

1. Crea el formulario: tipo (ticket o tarea), proyecto de destino (obligatorio para tareas), cola, prioridad y
   categoría por defecto, mensaje de éxito y correos a avisar.
2. *Copiar enlace*: página propia sin login en `/intake/:token`.
3. *Copiar código para tu web*: un `<script>` que dibuja el formulario en cualquier web, en el idioma de la empresa.
4. Revisa los envíos de cada formulario: cada uno enseña sus respuestas y enlaza con lo que creó. Cada envío crea el ticket o la tarea en la empresa del formulario.

#### Consejos

- Asigna al usuario del portal solo los proyectos que debe ver: el portal no muestra nada fuera de ellos.
- Las secciones del portal no se ocultan con los módulos marcados en la configuración del portal del cliente (no
  comprobado que tengan efecto).
- Las encuestas del portal solo se crean por API: sin ellas la sección *Encuestas* queda vacía.
- **Autoevaluaciones** (30-11-2026): la empresa asigna desde Auditorías un formulario a la empresa cliente; cualquier
  usuario activo de esa empresa cliente lo responde en la sección *Autoevaluaciones* (en su idioma, con evidencias y
  firma) y lo envía; recibe aviso en la campana y por correo. Detalle: [docs/AUDITORIAS.md](AUDITORIAS.md) §14.

#### Más detalle

El autoservicio, el CSAT y el asistente del portal se describen en [24. Service Desk](#24-service-desk) y en
[docs/SERVICE_DESK.md](SERVICE_DESK.md). Seguridad del acceso: [8. Seguridad](GUIA_DE_IMPLANTACION.md#8-seguridad) y
[docs/seguridad/rutas_anonimas.md](seguridad/rutas_anonimas.md).

---

## 30. Proveedores y portal de proveedores

**Qué es.** La gestión de terceros: freelances, empresas que aportan personas, empresas a las que se externaliza
trabajo y empresas que prestan un servicio gestionado (SOC, service desk externo, nóminas…). Cada caso se asigna, se
mide y se paga de forma distinta, y todos pasan por su control de riesgo (GRC). Las personas de un proveedor tienen
además su propio **Portal del proveedor**.

**Para quién.**

| Pantalla | Ruta | Capacidad |
|---|---|---|
| Subcontratistas | `/subcontractors` (*Clientes y finanzas*) | `proveedores.ver` (responsables); escribir y finanzas, `proveedores.gestionar` (dirección y PM) |
| Portal del proveedor | `/supplier-portal` (*Mi trabajo*) | `proveedores.portal`: solo personas externas marcadas como contacto del portal |
| Configuración de proveedores | `/settings/proveedores` | `proveedores.config` (dirección y PM) |

### 30.1 Tipos de proveedor y cómo se asignan

- **Freelance**: persona física. Su alta crea a la vez el proveedor, su persona y su usuario externo. Es un recurso
  más: capacidad, calendario, tarifas, tareas.
- **Empresa**, con uno o varios **modos**:
  - *aporta personas* (staff augmentation): la empresa no es asignable; sus personas sí;
  - *externalización* (outsourcing): la empresa se asigna como unidad mediante **paquetes de trabajo** (proyecto,
    fase, hito, entregable o tareas) con precio cerrado, criterios de aceptación y UAT;
  - *servicio gestionado*: servicios contratados con alcance, SLA, KPI, su cola del Service Desk e informes.
- En **Tareas**, *Externalizar a* asigna la tarea a un proveedor de outsourcing; es excluyente con el responsable.
- Ciclo de vida: alta → activo ⇄ suspendido → baja. Suspender bloquea trabajo nuevo y quita el acceso a sus personas.

### 30.2 Contratos, precios y SLA

1. En la ficha del proveedor, **Contratos y precios**: tipo de contrato, modos que cubre, fechas, renovación,
   mínimo comprometido, tope, pedido de compra, presupuesto o centro de coste.
2. Líneas de precio combinables: por recurso (hora, día, mes), precio cerrado, por unidad (ticket, dispositivo/mes,
   usuario/mes…), suscripción con exceso, gastos repercutidos y bonus; con escalados por volumen, mínimos y topes.
3. **Servicios**: SLA de respuesta y resolución y objetivo de cumplimiento. Los tickets de su cola son su consumo y
   su SLA; por debajo del objetivo se aplican **créditos** y por encima, **bonus**.
4. **Consumo y facturación**: medición (automática y manual) → previsión del periodo → **estado de cuenta** →
   conciliación con la factura del proveedor (dentro de la tolerancia, conciliado; fuera, en disputa) →
   **aprobación**. Las líneas aprobadas con proyecto suman en su coste.

### 30.3 Aprobación por importe

Con un flujo de la bandeja para el tipo «Estado de cuenta de proveedor» (*Configuración → Aprobaciones y políticas →
Flujos*, condiciones por importe en la moneda de la empresa), *Aprobar* envía el estado de cuenta a la bandeja de
Aprobaciones. Sin flujo, se aprueba directamente. En los dos casos no aprueba quien cerró el periodo ni quien
registró la factura.

### 30.4 Fuentes de medición

Para servicios cobrados por dispositivo/mes o usuario/mes, el recuento puede venir de:

- **manual**: consumo registrado o importado;
- **CMDB**: cuenta CIs con filtros (tipos, clases, entorno, fabricante, software instalado…), cada día o con
  *Medir ahora*; *Vista previa* dice cuántos contaría hoy;
- **externo**: un sistema (SIEM, consola del proveedor, MDM) manda el recuento por API o se importa.

Solo se guarda el número; un mes ya cerrado en un estado de cuenta no se toca.

### 30.5 Riesgo y cumplimiento del proveedor

Pestaña **Cumplimiento**: evaluación de riesgo (con próxima revisión), documentos con caducidad (encargado de
tratamiento RGPD, NDA, ISO 27001, SOC 2, ENS, seguros…), registro de accesos concedidos, suspender y dar de baja.
Activar un contrato sin los documentos exigidos se niega y dice qué falta. La pestaña **Rendimiento** da una
puntuación 0-100 (SLA, entregas a tiempo, rechazos, desviación de factura, documentos, riesgo).

### 30.6 Portal del proveedor (`/supplier-portal`)

1. **Dar acceso**: ficha del proveedor → **Cumplimiento** → «Portal del proveedor», marca a la persona como contacto
   del portal (necesita usuario con acceso vigente y proveedor activo).
2. **Qué ve la persona externa**: sus paquetes de trabajo, sus servicios con el SLA medido, sus informes, el consumo
   del periodo y sus estados de cuenta.
3. **Qué puede hacer**: subir informes de avance, periódicos, partes de servicio o evidencias de SLA, con ficheros
   adjuntos (pasan antivirus). Llegan a la ficha marcados «Desde el portal» y avisan al responsable interno. Hasta que
   se revisan, puede corregirlos o retirarlos.

Solo ve lo de su proveedor; nunca datos internos ni personas de la empresa. Con el proveedor suspendido, el portal
queda en solo lectura; con el acceso caducado, no entra.

#### Consejos

- Configura antes los catálogos (tipos de servicio, unidades de cobro, plantillas de contrato) en
  `/settings/proveedores`: si falta alguno, la acción avisa y enlaza allí.
- Enlaza cada servicio gestionado a su cola del Service Desk: sin cola no hay medición de SLA.

#### Un tercero, una ficha (01-12-2026)

Cada tercero es **una sola ficha** con sus **roles**: subcontrata, fabricante (lo que vende licencias, equipos o SaaS:
aparece en Licencias y equipos → Proveedores y en el catálogo de software), entidad de certificación (Certificaciones →
Externos) u otro proveedor (por ejemplo, uno crítico de NIS2). Los roles y los datos de fabricante (categoría, nº de
cliente, gestor de la cuenta, correo, teléfono y web de soporte) se editan en **Editar clasificación**. Dar de alta en
ALM o en Certificaciones con el nombre de un tercero que ya existe le añade el rol: no se repite la ficha ni el NIF. El
**Resumen** muestra juntas sus evaluaciones: riesgo y diligencia debida, certificación / NIS2 y desempeño como
fabricante (migración 255, [DUPLICADOS.md](propuestas/DUPLICADOS.md) D-19).

#### Más detalle

[docs/PROVEEDORES_Y_EXTERNALIZACION.md](PROVEEDORES_Y_EXTERNALIZACION.md): modelo, reglas de asignación,
modelos de cobro, GRC de terceros, API, portal, aprobación por importe, fuentes de medición y ficha única de tercero
(§18).

---

## 31. Flujo de demanda

**Qué es.** Un motor de flujos configurable por empresa para que un cliente (portal de clientes), una unidad interna
(Mi departamento) o un empleado pidan un cambio en un proyecto, una funcionalidad nueva fuera de todo proyecto o un
servicio, y la solicitud recorra las fases que la empresa defina, con responsables, decisiones, plazos, avisos y un
historial que no se puede alterar.

**Para quién.**

| Capacidad | Quién | Qué permite |
|---|---|---|
| (ninguna) | Cualquiera con sesión | `/demand`, vista *Mis solicitudes* |
| `demanda.ver` | Personal interno | Las solicitudes y decisiones de las que es responsable (*Todas las solicitudes*) |
| `demanda.gestionar` | Dirección y PM | Agendar comités, ejecutar y crear en nombre de otro |
| `demanda.config` | Dirección | *Configuración → Aprobaciones y políticas → Flujos de demanda* (`/settings/demanda`) |

### 31.1 Configurar (administración)

1. En `/settings/demanda`, pestaña **Tipos**: crea los tipos de solicitud (nombre, quién puede crearla —portal de
   clientes, portal interno, empleado, portal del proveedor—, sobre qué —proyecto, servicio, activo o nada— y qué
   flujo sigue).
2. Pestaña **Flujos**: crea un flujo o instala una **plantilla** (nueva funcionalidad con CAB y comité, cambio ITIL,
   alta de proveedor, compra por importe, acceso o permisos, iniciativa de cartera, petición a RR. HH.). El editor
   tiene: *General*, *Campos*, *Fases*, *Cierre*, *Simulador*, *Diagrama* y *JSON*.
3. **Fases y pasos**: en serie o en paralelo, condicionales, de tipo entrada, trabajo, revisión, aprobación, puerta o
   comité. El responsable de cada paso puede ser un rol, un grupo, una persona, un departamento, un comité con
   quórum, un flujo de la bandeja de Aprobaciones, el propio solicitante o un responsable dinámico (PM del proyecto,
   gestor de la cuenta, responsable de quien pide…).
4. **Al terminar**: acciones automáticas (crear proyecto, petición de cambio, propuesta de cartera, tarea, ticket,
   cambio ITSM, compra, Executive Summary en PDF y PPTX).
5. Prueba el recorrido con el **Simulador** antes de activarlo. Cada cambio sube la versión del flujo; una solicitud
   en curso sigue con la versión con la que empezó.

### 31.2 Pedir y decidir

1. **Pedir**: en `/demand` (*Nueva*), en el portal de clientes (*Solicitudes → Demandas*) o en Mi departamento
   (*Peticiones*). Se rellena el formulario del tipo y se *Envía*.
2. **Expediente**: cabecera con código, tipo, proyecto o «iniciativa independiente», estado, plazo y fase actual, y
   la línea de fases. Pestañas: ficha, historial, versiones, documentos, comentarios, comité y ejecutar.
3. **Decidir** el paso que te toca: aprobar o completar, rechazar, devolver a una fase, pedir información (vuelve al
   cliente y **para el reloj**), saltar, poner en espera; en una puerta, vía rápida o a comité. Todo menos aprobar
   exige justificación.
4. **Reglas fijas**: quien pide no decide ningún paso; se puede impedir que quien estudió vote en el comité; desde la
   fase que bloquea la ficha, el cliente solo añade comentarios y anexos; los campos críticos guardan cada versión
   (el original del cliente nunca se pierde).
5. **Plazos**: cada fase tiene sus horas; se avisa al porcentaje de aviso y al vencer, y el escalado añade otro
   decisor.

### 31.3 Métricas

La cabecera de `/demand` muestra: total, abiertas, pendientes de información, estancadas, en riesgo, vías rápidas
con umbral superado (*bypass*), horas efectivas medias, pendientes para mí, y reparto por estado y por fase. Las
horas en «pendiente de información» no cuentan.

#### Consejos

- Empieza instalando una plantilla y adáptala: los grupos que crea nacen sin miembros y hay que rellenarlos.
- Si un tipo no aparece en el portal, revisa sus canales: decide quién puede crearlo.
- El portal interno, sin ningún tipo activo en su canal, manda las peticiones a la cartera.

#### Más detalle

[docs/FLUJO_DE_DEMANDA.md](FLUJO_DE_DEMANDA.md): definición del flujo en JSON, decisiones, plantillas, modelo de
datos, API, GRC y pendientes.

---

## 32. Finanzas: facturación, gastos, rentabilidad y presupuestos

Todo lo económico vive en la categoría del menú **Clientes y finanzas**, salvo **Gastos**, que está en **Mi trabajo** porque cada persona registra los suyos. Las pantallas de esta sección (salvo Gastos y Subcontratistas) las abre la capacidad `finanzas.ver`, que por defecto tienen **Dirección** (`admin`) y **Project Manager** (`pm`). Ver [§42](#42-roles-y-capacidades).

Valores comunes a todo el módulo:

- **Moneda e impuestos.** La moneda de la empresa es `DEFAULT_CURRENCY` (por defecto `EUR`) y el IVA por defecto `DEFAULT_TAX_RATE` (21). Las monedas admitidas, `SUPPORTED_CURRENCIES`. Se cambian en Configuración › General y Config. dinámica (ver [§41](#41-configuración-mapa-de-secciones)).
- **Tipos de cambio.** Las cifras en otra moneda se convierten con el tipo de su fecha. Si falta un tipo, la pantalla lo dice y esa cifra no se suma (no se convierte 1:1 en silencio).
- **Numeración.** Todo código numerado (proyectos, tareas, facturas, contratos, oportunidades, órdenes de trabajo, tickets, problemas, KB, CI, subcontratas, sprints, peticiones del portal, Certificaciones…) sale de una sola secuencia por empresa y entidad: Configuración › **Numeración** (`/settings/numbering`). Al crearse arranca en el mayor código que ya tenga la empresa y salta los ocupados (altas a mano, semillas, importaciones), así que nunca repite. Detalle: [`docs/NUMERACION.md`](NUMERACION.md).
- **Datos del emisor.** Razón social, NIF, domicilio fiscal e IBAN que salen en la factura: ajustes `INVOICE_ISSUER_NAME`, `INVOICE_ISSUER_TAX_ID`, `INVOICE_ISSUER_ADDRESS`, `INVOICE_ISSUER_IBAN`.

### 32.1 Panel financiero

**Qué es.** Resumen en una página: ingresos, costes, margen, clientes activos, pipeline, facturas pendientes, coste por hora y tipos de cambio. Es el panel de la categoría: al pulsar «Clientes y finanzas» en el menú se abre aquí (`/finance-dashboard`).

**Para quién.** `finanzas.ver` (Dirección y PM). Las tarjetas de coste por hora solo las ven Dirección y RRHH (`costes.ver`); añadir un tipo de cambio, solo Dirección.

**Cómo se usa.**

1. Elige el periodo (por defecto, 90 días).
2. Lee las tarjetas. Clientes, pipeline y facturas pendientes son cifras **de hoy**, no del periodo; la tarjeta lo indica.
3. En **Tipos de cambio** puedes añadir uno (moneda origen, moneda destino y tipo) o corregirlo en su fila, con su fecha. Los que has puesto tú se pueden borrar; los oficiales, no.

**Consejos.** Si quieres que los tipos se descarguen solos del BCE cada día, activa `EXCHANGE_RATES_AUTO_UPDATE` (Config. dinámica). El color del margen sigue los umbrales de semáforo de la empresa (ver [§33.9](#339-umbrales-de-semáforo)).

### 32.2 Facturación (`/invoices`)

**Qué es.** Crear facturas a partir de las horas aprobadas y facturables, seguir su estado, descargar el PDF y enviarlas a la contabilidad (Xero o QuickBooks).

**Para quién.** La pantalla, `finanzas.ver`. La API de facturas la usan los responsables (`facturacion.gestionar`: Dirección, PM, jefe de equipo y RRHH); editar o borrar un borrador, Dirección o PM.

**Cómo se usa.**

1. **Nueva factura.** Elige proyecto y cliente, fechas de emisión y vencimiento, IVA (propone el de la empresa), referencia del pedido del cliente (PO) y periodo.
2. Pulsa **Generar líneas**. Se crean líneas con las imputaciones del periodo que son facturables, están aprobadas y no se han facturado todavía. La tarifa sale de las tablas de tarifas (ver [§32.8](#328-tarifas-estructura-de-coste-y-subcontratistas)), si no de la tarifa del proyecto y, si no, de la de la persona.
3. Guarda. La factura nace en **borrador** y sus horas quedan marcadas como facturadas.
4. Abre la factura (su número). Un borrador se puede **Editar** (cabecera y líneas: cantidad, unidad, precio, descuento) y **Borrar borrador** (sus horas vuelven a quedar libres). Los totales los calcula el servidor al guardar.
5. Cambia el estado: **Enviar** (borrador → enviada) y **Marcar como pagada** (enviada → pagada). Desde la ficha también se puede **Anular**.
6. **Descargar PDF** desde la fila o la ficha.
7. **Sincronización contable**: elige Xero o QuickBooks y envía en lote las facturas enviadas (hasta 100 por vez).

| Estado | Puede pasar a |
|---|---|
| Borrador | Enviada, Anulada |
| Enviada | Pagada, Vencida, Anulada |
| Vencida | Pagada, Anulada |

**Facturas que se crean solas.** Los proyectos con iguala mensual (`recurring_retainer`) generan su factura mensual en borrador el día configurado (tarea diaria del worker).

**Cobro con Stripe.** Si la empresa configura Stripe (`STRIPE_*`), la ficha de una factura ofrece **Enlace de pago** y el webhook `POST /api/v1/invoices/stripe/webhook` la marca como pagada al completarse el cobro (exige `STRIPE_WEBHOOK_SECRET` y la firma de Stripe). Al volver de pagar se abre esa factura.

**Consejos.**

- Una factura emitida **no se modifica**: se anula y se hace otra. Al anular o borrar, sus horas y sus hitos vuelven a estar disponibles para facturar.
- Nada marca una factura como «vencida» por sí solo: el panel calcula las vencidas al vuelo y las pinta en rojo. La automatización `invoice_overdue` sirve para avisar (ver [§35](#35-automatizaciones)).
- Los totales de arriba suman cada factura convertida a la moneda de la empresa; si falta un tipo de cambio, la pantalla avisa y la deja fuera.
- Xero y QuickBooks necesitan su integración activa (Configuración › Credenciales de integraciones). La sincronización depende del servicio externo: no se ha probado contra cuentas reales.

### 32.3 Facturación por hito (`/milestone-billing`)

**Qué es.** Flujo de hitos de un proyecto: hito → completado → aprobado → factura en borrador.

**Para quién.** `finanzas.ver`.

**Cómo se usa.**

1. Elige el proyecto y crea un hito: nombre, fecha y **importe** o **porcentaje** (del total de los contratos del proyecto o, sin contratos, de su presupuesto).
2. **Completar** (y **Deshacer** si te equivocas) → **Solicitar aprobación** → **Aprobar** o **Rechazar** (con motivo).
3. **Generar factura**: crea una factura en borrador con una línea, que se gestiona en Facturación.
4. Edita o borra un hito desde su fila. El importe y el porcentaje no cambian desde que se pide la aprobación: para
   corregirlos, se rechaza antes. Cada cambio queda en la auditoría.

**Consejos.** Quien pide la aprobación de un hito no puede aprobarla ni rechazarla (segregación de funciones). Completar un hito reconoce ingresos si el contrato de ingresos usa el método «por hito». Desde Rentabilidad también se editan hitos, pero se facturan siempre aquí.

### 32.4 Gastos (`/expenses`)

**Qué es.** Registrar gastos contra proyectos con sus justificantes, repartirlos entre proyectos, aplicar las políticas de gastos de la empresa y llevarlos a aprobación y reembolso.

**Para quién.** Cada persona interna, sus propios gastos (`gastos.ver`). Las pestañas de pendientes y equipo, Dirección, PM y RRHH (`gastos.gestionar`); la API de revisión y reembolso admite también al jefe de equipo. Ver justificantes, reparto y vista previa de políticas de los gastos de otros: `EXPENSE_MANAGER_ROLES` (por defecto `admin,pm`).

**Cómo se usa.**

1. **Mis gastos → Nuevo.** Categoría (catálogo de la empresa, editable en Configuración › Catálogos), descripción, importe, moneda, fecha, facturable, país y ciudad, asistentes (comidas), viaje y notas.
   - **Kilometraje.** En lugar del importe, indica los **kilómetros**: el servidor calcula km × tarifa del país (y ciudad) de la tabla de referencia de uso «tarifa de kilometraje» (Políticas › Tablas de referencia) o, sin tabla, `EXPENSE_MILEAGE_RATE` (0,26 por defecto). El importe no se teclea.
   - **Subir justificante** lee la imagen o el PDF con IA (OCR) y rellena importe, moneda, comercio, fecha y categoría. Necesita un proveedor de IA (ver [§38](#38-inteligencia-artificial)); sin él, rellénalo a mano.
2. **Detalle del gasto** (pulsa su descripción): justificantes (varios, con su **tipo de documento**), **reparto entre proyectos** por porcentaje (debe sumar 100 %) y **Políticas**: qué pasará al enviarlo o, ya enviado, por qué pasó. Cada justificante es un documento del gestor del módulo de gastos (01-12-2026, D-27): si la clasificación de la empresa pide marca de agua, **Ver** lo descarga por la aplicación ya marcado.
3. **Enviar.** Antes de guardar, una confirmación enseña qué políticas aplican: quién aprobará (los pasos del flujo más los niveles que añade cada exceso), cuánto se excede cada límite, avisos y documentos exigidos. Si una política bloquea o falta un requisito, no se puede confirmar.
4. El responsable **aprueba o rechaza** (con motivo) y después **marca como reembolsado**.

| Estado | Acción | Pasa a | Quién |
|---|---|---|---|
| Borrador | Enviar | Enviado | dueño |
| Enviado | Retirar | Borrador | dueño |
| Enviado | Aprobar / Rechazar | Aprobado / Rechazado | responsable |
| Rechazado | Editar | Borrador | dueño |
| Aprobado | Marcar reembolsado | Reembolsado | responsable |

**Políticas de gastos.** Son políticas del motor común, dominio «Gastos», en Configuración › **Políticas y reglas** (ver [§36.3](#363-motor-de-políticas-y-reglas-settingspolicies)). Pueden mirar país, ciudad, categoría, importe (convertido), importe por asistente, total del día o del viaje, kilómetros, fin de semana, festivo, proyecto, cliente, rol, departamento, equipo y grado de quien gasta. Un exceso **no bloquea por sí solo**: pide más niveles de aprobación, avisa, exige un documento o una justificación, informa a alguien o bloquea solo si la política lo dice. **Cargar ejemplos** crea políticas y tablas de muestra en borrador; nada aplica hasta publicarlas.

**Consejos.**

- **Nadie aprueba ni reembolsa su propio gasto** (segregación de funciones); el servidor responde 403.
- Si una política añadió niveles, el gasto se decide en la **bandeja de Aprobaciones**, no en la pantalla de Gastos (aquí respondería 409).
- Al aprobar se comprueba el presupuesto: con `BUDGET_CONTROL_POLICY = bloquear` un gasto que supera lo disponible no se aprueba (ver [§32.7](#327-presupuestos-budgets)).
- Un gasto facturable solo se admite en proyectos activos o en planificación.
- **Exportar** lista los gastos en Excel.

### 32.5 Rentabilidad (`/profitability`)

**Qué es.** Margen y valor ganado por proyecto: ingresos, coste, CPI/SPI, coste al terminar y una bandera de riesgo.

**Para quién.** `finanzas.ver`.

**Cómo se usa.**

1. Filtra la cartera por estado y abre un proyecto.
2. Lee las cifras y las personas del proyecto; **Abrir el proyecto** lleva a su ficha:
   - **Ingresos**, según el tipo de facturación (PENDIENTE 173, 25-12-2026; `app/services/ingreso_por_contrato.py`):
     - Por horas (tiempo y materiales, bolsa de horas): tarifa × horas facturables (con tablas de tarifas, la tarifa de cada imputación).
     - Precio cerrado: importe del contrato × avance de las tareas (completado o cerrado, el contrato entero), repartido por las horas imputadas. Sin importe o sin tareas, la suma de los hitos facturados.
     - Cuota mensual: la cuota de cada mes desde el inicio hasta hoy o hasta el fin, facturada o no.
     - Convertidos de la moneda del proyecto a la de la empresa. La evolución del margen, los ingresos por cliente y la previsión del BI usan el mismo cálculo.
   - **Coste** = personal (coste de las imputaciones) + gastos del proyecto (aprobados o reembolsados, su parte del reparto) + horas de subcontratistas, todo en la moneda de la empresa. La ficha enseña las tres partes.
   - CPI, SPI, EAC, margen al terminar y bandera de riesgo (crítico, aviso, bien).
3. Gestiona hitos desde el detalle; para facturarlos, **Facturar en Hitos** abre [Facturación por hito](#323-facturación-por-hito-milestone-billing).

**Consejos.** El CPI/SPI de esta pantalla se calcula sobre el periodo elegido y puede diferir del de EVM ([§33.6](#336-evm-cartera-burnup-flujo-acumulado-y-riesgo)). Los umbrales del semáforo son los de la empresa.

### 32.6 Reconocimiento de ingresos (`/revenue`)

**Qué es.** Ingresos reconocidos y diferidos según ASC 606 / IFRS 15, por contrato de ingresos y obligaciones de desempeño.

**Para quién.** `finanzas.ver`.

**Cómo se usa.** Tres pestañas: **Contratos ASC 606**, **Entradas contables** y una ayuda.

1. Crea un contrato de ingresos para un proyecto (valor y método) y añádele obligaciones, que se marcan como cumplidas. Contratos y obligaciones se editan con rastro
   en la auditoría. Métodos:

   | Método | Cómo reconoce |
   |---|---|
   | `over_time` (tiempo y materiales) y `consumption` (bolsa de horas) | horas aprobadas × tarifa |
   | `straight_line` | 1/N cada mes de la duración |
   | `milestone` | al completar los hitos enlazados |
   | `percentage_complete` | valor × tareas hechas / tareas |
   | `completed_contract` | todo el resto el mes en que cierra el proyecto |

2. **Ejecutar mes** reconoce el último mes terminado del año elegido. Además, una tarea del worker lo hace sola el día 1 de cada mes (sin repetir lo ya reconocido).
3. **Cerrar** o **reabrir** periodos: un periodo cerrado no se toca. Cada cierre enseña quién lo hizo, cuándo y sus notas.
4. **Revertir** una entrada (no se deshace).

**Consejos.** Sin tarifa, los métodos por horas no reconocen nada (queda un aviso en el registro). Convertir una oportunidad del pipeline en proyecto crea su contrato de ingresos. Las entradas contables se listan pero **no se exportan** todavía. Este contrato no es el de la pantalla Contratos: son tablas distintas.

### 32.7 Presupuestos (`/budgets`)

**Qué es.** El presupuesto es la base económica de proyectos, departamentos y áreas: se prepara por partidas, se aprueba, y luego se sigue mes a mes contra el real, con comprometido, cierres, previsión y traspasos.

**Para quién.** La pantalla, `finanzas.ver`. Crear y editar: `BUDGET_MANAGER_ROLES` (por defecto `admin,pm,hr`). Aprobar sin flujo, abrir y cerrar campañas, reabrir un mes cerrado: `BUDGET_APPROVER_ROLES` (por defecto `admin`).

**Cómo se usa (preparar).**

1. **Nuevo presupuesto** (pestañas **Presupuestos · Campañas · Plantillas**): nombre, ámbito (proyecto, proyecto previsto, departamento o área), periodo, moneda, inflación anual, responsable y campaña. Puede partir de vacío, de una **plantilla** o de **otro presupuesto** (su plan o su real, con un ajuste %).
2. **Partidas**: cada una es un coste o un ingreso, calculado por importe, unidades × precio (con recurrencia), persona por coste cargado, horas × coste/hora o vacante. Un coste puede ser CAPEX con vida útil. Las partidas por encima de `BUDGET_JUSTIFICATION_MIN_AMOUNT` piden justificación.
3. **Estructura**: área > departamento > proyecto. Un área o departamento puede fijar un **techo** para sus hijos; con `BUDGET_CEILING_POLICY = bloquear`, un hijo que lo supera no se envía.
4. **Enviar a aprobación**. Con un flujo de aprobación de tipo `budget`, la decisión se toma en la bandeja de Aprobaciones; sin flujo, la toman `BUDGET_APPROVER_ROLES` en el propio presupuesto.
5. **Escenarios y versiones**: **Nueva versión** (reprevisión) y escenarios (optimista, pesimista…) con sus supuestos; **Comparar** dos versiones o escenarios.
6. **Supuestos**: inflación y notas; al cambiarlos se recalculan las partidas calculadas.
7. **Editar datos** cambia la cabecera en borrador o rechazado. Las campañas se corrigen y se amplía su plazo, y las
   plantillas se abren y se editan con sus partidas.

**Cómo se usa (seguir un presupuesto aprobado).** Aparecen tres pestañas más:

- **Control**: por tipo de partida, plan, real, comprometido, **disponible** (plan − real − comprometido), previsión al terminar y una barra de consumo. La previsión puede ser «según plan», «al ritmo real» o manual.
- **Cierre y detalle**: cierre mensual (congela el real del mes). Las desviaciones de al menos `BUDGET_VARIANCE_EXPLAIN_PCT` % y `BUDGET_VARIANCE_EXPLAIN_MIN_AMOUNT` exigen explicación antes de cerrar. Detalle de cada imputación, gasto y pedido que compone el real, y **CSV**.
- **Pedidos y traspasos**: pedidos (comprometido hasta que se facturan), **traspasos** entre partidas y **ampliaciones**. Con un flujo de tipo `budget_transfer` se aprueban en la bandeja; quien los pide no los aprueba.

El real se calcula solo, nunca se teclea: coste de las imputaciones, horas de subcontratistas, gastos aprobados o reembolsados y, como ingreso, las facturas emitidas del proyecto. El comprometido suma los pedidos y los contratos y licencias de ALM del ámbito.

**Cuadro de control** (pestaña de la página): una fila por presupuesto del año, con semáforo: rojo si consume el 100 % o la previsión supera el plan; ámbar desde el 85 %, con meses sin cerrar o desviaciones sin explicar; verde el resto.

**Consejos.**

- **El presupuesto aprobado manda**: al aprobar uno de proyecto, el presupuesto y las horas del proyecto pasan a ser los suyos, y eso es lo que usan EVM, rentabilidad y salud.
- **Control al gastar** (`BUDGET_CONTROL_POLICY`): `avisar` (por defecto) aprueba y avisa; `bloquear` responde 409; `no` no comprueba.
- Las campañas avisan cada día a los responsables con presupuestos en borrador cuando faltan `BUDGET_CAMPAIGN_REMINDER_DAYS` días o menos.
- Las alertas `budget_exceeded`, `budget_critical` y `budget_forecast_overrun` usan los umbrales de Configuración › **Alertas**.
- Todos los ajustes `BUDGET_*` están en Config. dinámica, grupo «presupuestos» (lista completa en `docs/REFERENCIA_DE_AJUSTES.md`).

### 32.8 Tarifas, estructura de coste y subcontratistas

**Tarifas** (Configuración › Finanzas › **Tarifas**, `/settings/rates`; capacidad `tarifas.config`, Dirección y PM). Tablas de tarifa de venta y de coste por perfil, con subida anual y fechas de validez. Se crean tablas, se añaden entradas (perfil, tarifa de venta, tarifa de coste, subida %, desde, hasta), se duplican y se borran. Se aplican en las líneas de factura generadas desde horas, en los ingresos de Rentabilidad y en el reconocimiento de ingresos por horas. El perfil de cada imputación es el puesto de la persona; orden de búsqueda: excepción de proyecto, excepción de cliente, tabla del cliente, tabla por defecto, tarifa del proyecto y tarifa de la persona. Las excepciones por cliente o proyecto no tienen pantalla (solo API).

**Estructura de coste** (Configuración › Finanzas › **Estructura de coste**, `/settings/user-costs`; `costes.config`, Dirección y RRHH). Perfiles de coste de cada persona con fecha de validez y costes de empresa por país. Los usan los presupuestos (partidas de persona y vacantes) y el coste por hora.

**Subcontratistas** (`/subcontractors`; `proveedores.ver`, gestores). Ficha de cada proveedor externo con sus personas, asignaciones a proyectos, horas y facturas recibidas (recibida → aprobada → pagada). El coste de sus horas cuenta en Rentabilidad, en el AC de EVM y en el real de los presupuestos. El detalle completo de proveedores, contratos y portal del proveedor está en [§30](#30-proveedores-y-portal-de-proveedores).

### 32.9 Escenarios what-if (`/scenarios`)

**Qué es.** Comprueba si la capacidad del equipo absorbe un conjunto de proyectos hipotéticos. Pese a estar en finanzas, es un modelo de **capacidad**, no económico.

**Para quién.** `finanzas.ver`.

**Cómo se usa.**

1. Crea o edita un escenario: nombre, horizonte en semanas (12 por defecto) y proyectos (nombre, inicio, fin, horas
   totales). Al editarlo se borra su resultado.
2. **Calcular**: demanda total, capacidad semanal, pico y media de utilización y semanas sobrecargadas.

**Consejos.** La capacidad suma las horas semanales de las personas activas de los roles de `SCENARIO_CAPACITY_ROLES` (`DEFAULT_WEEKLY_CAPACITY_HOURS`, 40, si la persona no tiene las suyas). **No descuenta ausencias.** La demanda suma las reservas firmes del equipo en el horizonte.

**Más detalle.** Clientes, pipeline y contratos: [§27](#27-clientes-crm-y-pipeline) y `docs/PIPELINE_COMERCIAL.md`. Clientes internos (showback y chargeback): [§28](#28-clientes-internos) y `docs/CLIENTES_INTERNOS.md`. Flujos de aprobación de gastos, facturas y presupuestos: [§36](#36-aprobaciones).

---

## 33. BI y analítica

La categoría **Analítica y BI** reúne los cuadros e informes. Al pulsar la categoría se abre el **Panel ejecutivo** (`/executive`). Casi todas las pantallas piden `analitica.ver` (Dirección y PM); las excepciones se indican en cada una.

**Qué es IA y qué no aquí.** La narrativa del panel y «Preguntar a los datos» usan un modelo de lenguaje; las predicciones, anomalías y riesgo ML son estadística o aprendizaje automático local; alertas, Oracle y semáforos son reglas. Detalle en [§38.1](#381-qué-es-ia-real-y-qué-funciona-sin-ia).

**Almacén analítico.** Los KPI de los paneles van en directo a la base de datos. El motor analítico decide en cada pregunta si lee en directo o del almacén DuckDB **de la empresa** (cada empresa el suyo, cargado cada hora) y lo dice en la respuesta; la frescura se ve en `/metricas/catalogo`. El almacén compartido entre empresas y su carga nocturna se retiraron el 29-11-2026.

**Periodos libres.** Los informes que lo admiten tienen un selector de periodo común: accesos rápidos (hoy, 24 h, 7, 30 y 90 días, mes, trimestre, año) o un rango libre, con granularidad automática (hora, día, semana, mes) y comparación con el periodo anterior. Las fechas se pintan en la zona horaria del navegador.

### 33.1 Panel ejecutivo (`/executive`)

**Qué es.** Una página para la dirección: tarjetas de KPI, una narrativa escrita por IA, preguntas en lenguaje natural y la tabla de estado de los proyectos.

**Cómo se usa.**

1. Lee las tarjetas: **coste del mes**, **horas del mes** (con % facturable), **margen medio** de los proyectos activos, **pipeline ponderado** y **proyectos activos** (con los de riesgo alto).
2. Despliega la narrativa; el icono de refresco la regenera.
3. Escribe una pregunta en «Preguntar a los datos» (responde el motor analítico, con métrica, motor, frescura y recibo) o abre las preguntas de ejemplo.
4. Baja a la tabla de proyectos (estado, riesgo, presupuesto consumido, progreso).

**Consejos.** No hay KPI de ingresos aquí: están en el [Panel financiero](#321-panel-financiero). Sin proveedor de IA, la narrativa se escribe con una plantilla a partir de los KPI.

### 33.2 Explorador de datos (retirado)

**Retirado el 29-11-2026 (F4 del motor analítico).** «Preguntar a los datos» del explorador (Ask-the-Data), su banco de preguntas, sus conversaciones y los dos constructores visuales de consultas se sustituyen por el motor analítico ([§33.10](#3310-motor-analítico-preguntar-a-los-datos-métricas-y-capa-semántica)): preguntar en `/preguntar` (las conversaciones de antes siguen ahí), consultar métricas con dimensiones y filtros en `/metricas` y la frescura del almacén en `/metricas/catalogo`. `/data-explorer` lleva a `/preguntar`. Para integraciones, `POST /api/v1/analytics/ask` sigue una versión más como alias (responde el motor, con la cabecera `Deprecation`). Las consultas y plantillas guardadas en los constructores retirados se borran con la migración 218.

### 33.3 Informes y constructor de informes

**Informes** (`/reports`; cualquier persona interna, `colaboracion.ver`). Catálogo de métricas y explorador de gráficos.

1. **Métricas**: navega por categoría y abre una en el **Explorador**.
2. **Explorador**: métrica, periodo, tipo de gráfico (diez), filtros por proyecto, persona, departamento o top N. **Guardar**, **CSV** o **PNG**. Compara con el periodo anterior.
3. **Plantillas**: informes predefinidos. **Guardados**: los tuyos (se guardan en el servidor y te siguen a otro equipo).
4. **Programados** (solo responsables, `informes.programar`): nombre, métrica, frecuencia (diaria, semanal, mensual), destinatarios y «adjuntar PDF». Cada fila: **Pausar/Activar**, **Enviar ahora**, **PDF**, editar (también el día y la hora) y borrar; si el último envío falló, dice por qué. Se envían por correo; sin SMTP configurado el envío falla y lo dice.

**Constructor de informes** (`/informes`; `informes.usar` y `analitica.metricas`; `/report-builder` lleva aquí durante una versión). Desde el 24-11-2026 es el **único generador de informes**: sustituye al constructor de entidades, a los presets de BI («Report Builder v2» y «avanzado») y al catálogo de informes de facturación. Un informe es una lista de **métricas del catálogo** del motor analítico ([§33.10](#3310-motor-analítico-preguntar-a-los-datos-métricas-y-capa-semántica)), así que sus cifras son las mismas que en BI, Nexus, alertas y paneles.

1. Elige un informe de la lista (de sistema, personalizados por la empresa, propios o compartidos). Los que vienen de un constructor retirado llevan la marca **Revisar**: su forma original (entidad y columnas) no tiene equivalente exacto en métricas.
2. **Ejecutar**: cada métrica sale con su tabla o gráfico, la versión de la métrica, el motor y el recibo. Una métrica que no puedes ver (sin certificar, datos salariales o personales) dice por qué y el resto del informe sale igual.
3. **Exportar** CSV, XLSX o PDF (`exportar.usar`).
4. Con `informes.gestionar` (dirección y PM): **Nuevo**, **Editar** (métrica, dimensiones, filtros, periodo, grano y límite; hasta 12 métricas), **Personalizar** un informe de sistema para toda la empresa y **Borrar** (o volver al de serie).

**Programarlo**: las entregas de BI (`/api/v1/bi/delivery/schedules`) envían un informe de esta lista por correo, Slack o Teams, en XLSX, CSV, JSON o PDF, con «enviar solo si cambia». Todos los programas (estos y los de **Programados**) se guardan en la misma tabla y los envía el mismo proceso cada hora.

**Consejos.** Cada ejecución queda en la auditoría del motor (canal `informe`) con su recibo. Un envío programado lo ejecuta la **identidad de sistema** de la empresa: solo métricas certificadas y nunca datos salariales ni personales.

### 33.4 Predicciones (`/predictions`)

**Qué es.** Previsión estadística de métricas, detección de anomalías y una calculadora de abandono (churn). **No usa modelos de lenguaje.** El «envío condicional de informes» se retiró el 29-11-2026 (F5 del motor analítico): guardaba reglas que ningún proceso enviaba; «enviar solo si cambia» es una opción de las entregas programadas de BI.

**Cómo se usa.**

- **Previsión**: métrica, método (tendencia lineal, Holt, ARIMA, Prophet), periodos (1-24) y **Calcular**. Se dibujan bandas de confianza.
- **Anomalías**: elige la métrica y **Detectar** (IsolationForest o, sin la librería, z-score).
- **Predicción de churn**: escribe las siete cifras del cliente y **Predecir**. No lee datos de la base: usa lo que tecleas.

**Consejos.** Prophet y ARIMA necesitan las dependencias de `requirements-ml.txt`; sin ellas el cálculo cae a Holt. La imagen Docker no incluye las librerías de ML opcionales.

### 33.5 Alertas (`/alerts`)

**Qué es.** Alertas operativas de un motor de reglas, más alertas «inteligentes» sobre métricas de BI. Sin IA. Desde el 24-11-2026 una regla inteligente puede vigilar también una **métrica declarativa certificada** del catálogo (p. ej. horas imputadas): la evalúa el motor analítico con la identidad de sistema de la empresa, y cada evaluación queda en su auditoría (canal `alertas`).

**Para quién.** `alertas.ver` (Dirección, PM y RRHH). Ejecutar el motor a mano, Dirección.

**Cómo se usa.**

- **Operativas**: cada alerta tiene **Ver origen**, marcar como leída y **Resolver**; las resueltas se consultan aparte y las cifras filtran. El motor corre cada día a las 08:00 (`NOTIFICATIONS_ALERTS_TIME`).

  | Regla | Salta cuando |
  |---|---|
  | Sobrecarga | la carga semanal supera el umbral de capacidad |
  | Presupuesto (aviso / crítico / previsión) | el coste o la previsión llega al % del presupuesto |
  | Tarea bloqueada | lleva bloqueada más de N días |
  | Sin imputar | una persona lleva N días sin imputar |
  | Riesgo de plazo | un proyecto activo vence en N días |
  | Riesgo de proyecto | el semáforo único del proyecto (estado actual y previsión) llega al nivel N o peor (1 bajo … 4 crítico; 3 por defecto). Una sola alerta abierta por proyecto: se pone al día si cambia y se resuelve sola si baja (01-12-2026, D-32) |

- **Inteligentes**: crea reglas sobre una métrica (umbral, tendencia, anomalía), edita su nombre, umbral, gravedad y espera entre avisos (la métrica y la condición no) y pulsa **Evaluar ahora**. Revisa el historial y reconoce entradas. Desde el 29-11-2026 las 133 métricas de alerta son métricas de serie del **catálogo único** del motor analítico (`serie_<clave>` en `/metricas`, misma cifra que la alerta): si tu empresa **retira** una en el catálogo, deja de poder elegirse y sus reglas dejan de evaluarse; las de costes por persona solo las ve quien tiene `costes.ver`.

**Consejos.** Cada alerta se activa, se le pone umbral y gravedad en Configuración › **Alertas** (`/settings/alert-config`). Las alertas inteligentes **solo se evalúan al pulsar** «Evaluar ahora». El motor crea las alertas en la aplicación; no manda correo.

### 33.6 EVM, cartera, burnup, flujo acumulado y riesgo

**EVM — Valor ganado** (`/evm`). Cuatro tarjetas (proyectos activos y en riesgo, CPI y SPI medios, presupuesto y gastado) y una tabla por proyecto (% hecho, BAC, EV, AC, CPI, SPI, EAC). Al pulsar una fila, el detalle: PV, CV, SV, ETC, VAC, TCPI. El PV usa la **línea base vigente** del plan. Semáforo con `EVM_INDEX_GREEN_MIN` y `EVM_INDEX_RED_BELOW` (0,90 / 0,85).

**Cartera de proyectos** (`/portfolio`). Agrupa proyectos en carteras con presupuesto y fechas. **Ver dashboard**: presupuesto y gastado, en riesgo, en control, y una tabla con RAG, CPI, SPI y próximo hito. Se refresca cada minuto. No prioriza ni puntúa (eso es la entrada a la cartera, [§20](#20-proyectos-y-planificación)).

**Burnup y velocidad** (`/sprint-charts`). Elige el proyecto (velocidad: puntos planificados y completados por sprint) y un sprint (burnup: alcance, completado y objetivo). La velocidad es en puntos por semana. El alcance se muestra constante: no hay historial de cambios de alcance.

**Flujo acumulado** (`/cumulative-flow`). Diagrama de tareas por estado en el tiempo. Elige proyecto y periodo (7 a 90 días) y pulsa **Foto de hoy** para registrar el día. **Ningún proceso hace la foto solo**: el gráfico tiene solo los días en que alguien la tomó.

**Riesgo del proyecto** (`/risk-scores`). Dos vistas:

- **Riesgo basado en señales**: puntuación de 0 a 100 por proyecto (cronograma 40 %, presupuesto 30 %, alcance 15 %, recursos 15 %), niveles crítico ≥ 75, alto ≥ 50, medio ≥ 25. **Recalcular todo** la refresca. Es una heurística, no IA.
- **Predicciones ML**: modelo entrenado por empresa con sus proyectos terminados (al menos 5). **Entrenar ahora**, versiones del modelo e historial. Se reentrena el día 1 de cada mes.

Los pesos y niveles se ajustan en Config. dinámica, grupo «Riesgo del proyecto». Un proyecto sin datos no cuenta como «riesgo bajo»: se informa aparte.

**Análisis de un proyecto** (`/projects/:id/analytics`), desde la ficha del proyecto.

### 33.7 Exportación de datos y Exportar Excel

**Exportación de datos** (`/exports`; `exportar.ver`: Dirección, PM y RRHH).

1. **Imputaciones**: desde, hasta, XLSX o CSV, **Descargar**. Dirección y RRHH exportan las de todos (`exportar.todo`); el resto, las suyas.
2. **Proyectos**: XLSX o CSV; «incluir costes» solo Dirección y RRHH, importes de proyecto solo Dirección.
3. **Jira**: elige proyecto y **Sincronizar** (importa incidencias como tareas).

**Un solo exportador** (29-11-2026): todas las descargas de tablas (Exportación de datos, Constructor de informes, recursos, entregas programadas de BI y la nueva exportación de una métrica del motor) salen del mismo generador: CSV con BOM para que Excel abra bien los acentos, XLSX con números como números y cabecera fija, PDF con la marca de la empresa, y fórmulas neutralizadas siempre.

**Botón Exportar Excel.** En la cabecera de casi todas las listas. Descarga lo que se ve en pantalla (la tabla visible) como fichero `.xls`. Ojo: es una tabla HTML con extensión `.xls`, Excel avisa del formato y solo incluye las filas visibles (no las de otras páginas). Para datos completos usa Exportación de datos, el CSV del Constructor de informes o la exportación de cada módulo.

### 33.8 Plataforma y gobierno de datos

**Plataforma de datos** (`/data-platform`; `datos.plataforma`, Dirección).

- **Conectores ETL**: conectores predefinidos (Salesforce, HubSpot, Jira, Stripe, Xero, Google Analytics…) y **Nueva fuente REST** para cualquier API JSON. **Configurar** (secretos cifrados, nunca se vuelven a mostrar), **Probar** (extrae sin guardar), **Activar** y **Sincronizar**; **Ver registro** con cada ejecución. Un trabajo horario sincroniza los activos. Algunos conectores necesitan instalar su SDK y la pantalla dice cuál.
- **Microsoft 365**: informes de uso y adopción (la configuración está en Configuración › Informes de Microsoft 365).
- **Informes predefinidos**, **Tiempo real** (KPI en directo) y **Linaje y versiones**.

**Gobierno del dato** (`/data-governance`; Dirección). Solicitudes RGPD de BI (acceso, supresión, portabilidad), consentimientos, **máscaras** de campos (hash, ocultar, suprimir, seudonimizar), políticas, auditoría de accesos a BI (quién leyó qué y desde qué IP), linaje, clasificación de campos y **Ejecutar checks** de gobierno (almacén sin cargar o con más de 26 h, informes programados con error, sin programaciones activas). Incluye el panel de **colaboración en paneles**: comentarios, vistas compartidas, accesos, versiones y notificaciones.

**BI en Teams y SharePoint.** Una página de indicadores (ingresos, coste y horas del mes pasado, anomalías, previsión, proyectos en riesgo) se puede incrustar como pestaña de Teams o web part de SharePoint, con un token de incrustación revocable por cuadro y empresa. La configuran Dirección (API `/api/v1/m365/bi/*` y `/api/v1/bi/embed/*`); los dominios que pueden incrustarla, `BI_EMBED_FRAME_ANCESTORS` más los de la empresa. Ver [§9](GUIA_DE_IMPLANTACION.md#9-integraciones-y-pruebas-de-conexión).

**Consejos.** El RGPD de la plataforma (bloqueos legales, retención, supresión completa) está en [§15](GUIA_DE_IMPLANTACION.md#15-grc-auditoría-retención-rgpd-y-cumplimiento). La supresión sustituye las copias exactas del nombre o el correo; no reescribe menciones dentro de textos libres.

### 33.9 Umbrales de semáforo

Cada métrica con semáforo (verde, ámbar, rojo) tiene **una sola definición por empresa**, que usan igual el servidor, las pantallas y el portal. Se editan en Configuración › Config. dinámica › **Semáforos** (Dirección); riesgo, salud y EVM en sus grupos. Al guardar se valida el rango y el orden del par.

| Métrica | Aviso / crítico por defecto | Sentido |
|---|---|---|
| Presupuesto consumido | 70 % / 90 % | más es peor |
| Carga de una persona | 85 % / 100 % (infrautilizada < 50 %) | más es peor |
| Semana sobrecargada | 42 h | más es peor |
| Cumplimiento de SLA | 90 % / 75 % | menos es peor |
| Progreso de OKR | 60 % / 30 % | menos es peor |
| NPS | 50 / 0 | menos es peor |
| Margen | 50 % / 30 % | menos es peor |
| Sprint: completitud / velocidad | 80 / 50 %; 85 / 50 % | menos es peor |
| Días que faltan (contratos, licencias) | 30 / 14 días (horizonte 90) | menos es peor |
| Riesgo (0-100) | alto 50 / crítico 75 | más es peor |
| Salud de proyecto | 70 / 45 | menos es peor |
| Índices EVM (CPI/SPI) | 0,90 / 0,85 | menos es peor |

Los cambios de umbral quedan en el registro de cambios de ajustes (quién, cuándo, antes y después).

### 33.10 Motor analítico: preguntar a los datos, métricas y capa semántica

**Qué es.** El motor analítico propio de contecflow (29-11-2026). Contesta con **cifras gobernadas**: salen de la capa semántica de tu empresa (qué tablas y columnas existen, qué significan y quién puede verlas), de métricas certificadas que compila el sistema (el modelo de lenguaje nunca escribe el SQL de una métrica) y de una consulta de solo lectura. Cada respuesta dice **de dónde sale el dato** (PostgreSQL en directo o el almacén analítico de tu empresa, por qué ese motor y hasta cuándo está al día) y trae un **recibo verificable** firmado. Manual técnico: [docs/MOTOR_ANALITICO.md](MOTOR_ANALITICO.md) (§12, pantallas).

Tres pantallas en la categoría **Analítica y BI**:

| Pantalla | Ruta | Capacidad | Para qué |
|---|---|---|---|
| Preguntar a los datos | `/preguntar` | `analitica.preguntar` (internos) | Conversación en lenguaje natural con el motor |
| Métricas | `/metricas` | `analitica.metricas` (internos) | Catálogo de métricas, ficha y consulta gobernada; crear, certificar y retirar con más permisos |
| Capa semántica | `/metricas/catalogo` | `analitica.catalogo` (Dirección y PM) | Entidades, columnas y su sensibilidad, relaciones, glosario, frescura del almacén y ejemplos validados |

`/ask-company` y `/data-explorer` llevan a `/preguntar` (el explorador antiguo se retiró en la fase F4). Nexus (asistente y agente) y MCP responden las cifras con este mismo motor: ver [§38.2](#382-nexusassist-el-asistente), [§38.3](#383-nexusagent-el-agente-con-aprobación-humana) y [§39](#39-mcp-agentes-de-código-externos).

**Preguntar a los datos (`/preguntar`).** Es un chat como el resto: tus preguntas a la derecha, las respuestas del motor a la izquierda; a la izquierda de la pantalla, tus conversaciones (buscar, abrir, **Nueva conversación**, borrar desde la cabecera).

1. Escribe la pregunta (Intro envía; Mayús+Intro, nueva línea) o pulsa un ejemplo. Mientras responde verás la fase (entendiendo, consultando, verificando, dibujando, redactando); **Detener** la corta.
2. Si la pregunta se puede entender de varias formas (año natural o fiscal, con o sin IVA…), el motor **pregunta antes de dar un número**: pulsa las opciones que apliquen (puedes contestar solo una) y **Preguntar con esto**, o **Contesta igual** para que use la interpretación más probable y la diga.
3. La respuesta trae: el texto, el **gráfico** (barras, líneas, áreas, tarta, dispersión, embudo, combinado o cifra; si los datos no encajan en ninguno, solo tabla), la **tabla** (ordenable; en la burbuja, las primeras 200 filas), **de dónde sale el dato** y la **confianza** (alta, media o baja, con «este número es frágil» cuando tiene poco respaldo). La confianza mide cuánto respaldo tiene la cifra (métrica certificada, comprobaciones superadas, correcciones), no si es correcta.
4. **Cómo se ha calculado** despliega el modo (métrica compilada o SQL validado), la métrica y su versión, las uniones, el alcance de datos aplicado, el tiempo y la **verificación** (ventana temporal, serie, desglose, ranking, frescura, resultado vacío o recortado…). El **SQL ejecutado** solo se ve con `analitica.catalogo` o `analitica.auditar`.
5. **Recibo** abre el recibo: firmado o no, clave (`kid`), contenido; **Verificar firma** lo comprueba contra la clave del despliegue y **Descargar JSON** lo guarda para verificarlo fuera. El recibo acredita **cómo** se obtuvo la cifra, no que sea correcta.
6. Pulgar arriba o abajo para **valorar** (abajo pide un comentario opcional): alimenta la corrección del motor.
   - **¿Por qué ha cambiado?** (`analitica.metricas`, también en la ficha de una métrica certificada): elige el periodo anterior y el reciente (por defecto, 30 días y los 30 anteriores) y, si quieres, una dimensión; sale el total de cada periodo, la diferencia y la variación, un gráfico de barras con la diferencia por valor y la tabla con el **aporte** de cada valor al cambio. En medias y ratios el cambio no se puede repartir: se avisa y no hay aporte. Cada periodo queda auditado y con recibo.
   - **Guardar como ejemplo** (`analitica.catalogo`): confirma y el motor reutilizará esa pregunta y su plan como ejemplo validado en preguntas parecidas (auditado).
7. **Motor de consulta** (arriba): Automático (recomendado), PostgreSQL en directo o Almacén analítico.

**Lo que nunca verás en una respuesta** (30-11-2026). Ni ids técnicos ni nombres de vistas, tablas o columnas: un proyecto, cliente, tarea, ticket o persona sale por su **código y nombre** (si no puedes ver el nombre de una persona, como «Persona 1»), las columnas de la tabla y los ejes del gráfico llevan su nombre de negocio y su unidad (h), y la respuesta dice el **periodo**, la unidad y los **totales**. Las aclaraciones hablan en el mismo lenguaje y sus opciones son valores reales (p. ej. los roles de la empresa), nunca «X, Y, Z». Para preguntar por **personal interno o externo** existe el dato «Tipo de personal» (externo = rol Externo o persona dada de alta en un proveedor; interno, el resto): «horas de internos y externos por proyecto» se contesta sin preguntar. Lo mismo vale para **todo** lo que sale del motor (consulta de una métrica, paneles, informes, exportaciones Excel/CSV/PDF, Nexus): cabeceras con su nombre de negocio en tu idioma y su unidad, nunca un id. Las personas dadas de baja salen con su nombre en sus horas (y no cuentan como «personas activas»); con alcance propio, las demás personas salen como «Persona 1». Tras actualizar, «Horas imputadas» y «Horas facturables» siguen certificadas (solo ganan dimensiones; si ya habían pasado a borrador, un administrador las **certifica**) y **«Personas activas» vuelve a borrador: un administrador tiene que certificarla**; mientras, su tesela enseña el dato del panel con el motivo. Detalle técnico: [docs/MOTOR_ANALITICO.md](MOTOR_ANALITICO.md) §18 y §18.7.

**Métricas (`/metricas`).** Lista con métrica, categoría, tipo (declarativa o calculada), entidad base, estado (borrador, certificada, retirada) y versión (huella de lo que se calcula). Quien solo tiene `analitica.metricas` ve las **certificadas**; con `analitica.catalogo`, todas y el filtro de estado.

1. Pulsa una fila para abrir su **ficha** (definición, versión, certificación, propietario; con `analitica.catalogo`, también la expresión, quién la creó y el último ensayo).
2. **Consultar**: marca dimensiones, añade filtros (columna, condición, valor; varios valores separados por comas), acota el periodo con el selector de periodo común (y, si quieres, **Serie temporal** por día, semana o mes) y elige motor. El resultado es una respuesta completa (gráfico, tabla, origen del dato, recibo). Nunca se escribe SQL: la pantalla arma la intención y el servidor compila.
3. **Nueva métrica** / **Editar** (`analitica.catalogo`): clave, categoría, tipo, etiqueta y descripción en castellano, inglés y chino, entidad base y expresión (`SUM(horas)`) o implementación del registro (calculada), dimensiones, grano y gráfico por defecto. Se guarda en **borrador**; editar la definición de una certificada la devuelve a borrador.
4. **Ensayar** compila y ejecuta la métrica sin leer datos (obligatorio antes de certificar).
5. **Certificar** (`analitica.certificar`, administración) la convierte en la cifra oficial. **Nunca la certifica quien la creó** (lo hace otro administrador) y la versión actual tiene que estar ensayada; la ficha explica por qué el botón está desactivado.
6. **Retirar** (`analitica.certificar`): deja de poder consultarse y de usarse en respuestas.
7. Pestaña **Auditoría** (`analitica.auditar`): todas las preguntas y consultas de la empresa con fecha, canal, métrica, motor, estado (respondida, sin filas, pidió aclaración, con error, rechazada), filas y tiempo; pulsar una fila abre su recibo.

**Capa semántica (`/metricas/catalogo`).**

- **Entidades**: etiqueta, vista, columna de fecha, columnas y origen (producto o empresa); el interruptor oculta o muestra la entidad al motor. Pulsa una para ver sus **columnas** con su **sensibilidad** (pública, interna, personal, salarial), capacidad requerida, unidad, sinónimos y visibilidad. Editar una columna: etiquetas en tres idiomas, sensibilidad, capacidad, unidad, sinónimos y visible. **Bajar la sensibilidad o quitar la capacidad es desclasificar**: solo lo hace quien certifica (`analitica.certificar`).
- **Relaciones**: n:1 entre entidades (de claves ajenas, medidas o manuales); activar o desactivar y **Nueva relación**.
- **Glosario**: término, definición en tres idiomas, alias y la entidad o métrica a la que apunta; el motor lo usa para entender las preguntas.
- **Frescura del almacén**: si el almacén está activado, su tamaño, si falta el motor del almacén o el rol de solo lectura, y por entidad el estado, filas, última carga, última carga completa, antigüedad y error. **Cargar cambios** (incremental) y **Carga completa** se hacen en segundo plano.
- **Ejemplos validados** (30-11-2026): el banco de ejemplos que el motor reutiliza sin preguntar al modelo y que le enseña en preguntas parecidas. Busca por texto y filtra por estado (activos por defecto), tipo (validada, corrección, certificada) y origen (motor o banco anterior migrado). Cada fila dice el plan (la métrica o «SQL»), los usos, quién lo validó y cuándo. Pulsa una fila para ver el plan completo. **Retirar ejemplo** (con confirmación) hace que el motor deje de usarlo, sin borrarlo; **Volver a activar** lo recupera. Los del banco anterior sin plan no se reactivan: guarda la pregunta otra vez como ejemplo. Todo queda en la auditoría.

**Catálogo único de métricas (29-11-2026, F5).** Las cifras de BI, de las alertas, del motor y de Nexus salen de **un solo catálogo por empresa** (`/metricas`): las declarativas del motor, las **110 métricas** del explorador de Informes (tipo calculada, con su ficha en castellano, inglés y chino) y las **133 series** de las alertas inteligentes (`serie_<clave>`). Todas llegan en borrador y se certifican igual; si la empresa retira una, desaparece también del explorador de Informes y de las alertas. Las de datos salariales (coste por persona, perfiles de coste) exigen `costes.ver` y las de datos personales (ausencias por persona, sobrecarga, evaluaciones) `analitica.datos_personales`. **Exportar** en una consulta (`POST /api/v1/analitica/metricas/{clave}/exportar?formato=csv|xlsx|pdf`, con `exportar.usar`) descarga el mismo resultado con su recibo (cabecera `X-Recibo`) y deja la exportación en la auditoría. La **sensibilidad de campo** de Gobierno del dato es la de la capa semántica (`/metricas/catalogo`). Manual: [docs/MOTOR_ANALITICO.md §14](MOTOR_ANALITICO.md).

**Paneles que leen del catálogo (30-11-2026).** Las teselas de los paneles de Finanzas (ingresos, costes, margen bruto, clientes activos, pipeline sin ponderar, facturas pendientes), Métricas del service desk (abiertos, resueltos, MTTR, brechas e indicador de cumplimiento del SLA) y Equipo (tamaño, OKR, ausencias de hoy y pendientes) muestran la cifra del catálogo —la misma que BI, «Preguntar a los datos» y Nexus— con su origen debajo («Catálogo: clave vX · motor · frescura»); si la métrica aún no está certificada o no tienes permiso, la tesela enseña el dato del panel y el motivo. Cada lectura queda en la auditoría del motor con el canal **Panel**. El pipeline y las oportunidades abiertas del panel de Finanzas ya no cuentan las canceladas. En NexusAssist, al volver a una conversación de «Preguntar a los datos» se recuperan también las respuestas del motor (tablas, gráficos y recibos) y se sigue en la misma conversación. El Excel y el PowerPoint del panel de BI salen en tu idioma, y la narrativa ejecutiva vuelve a hablar de margen medio, oportunidades abiertas y proyectos en riesgo alto. Manual: [docs/MOTOR_ANALITICO.md §17](MOTOR_ANALITICO.md).

**Consejos.** Pregunta por una cosa cada vez y di el periodo («el mes pasado», «en 2026»). Si la cifra se usará fuera, abre el recibo y descárgalo. Sin proveedor de IA configurado, «Preguntar a los datos» lo dice y las métricas se siguen consultando. Las columnas personales y salariales solo salen a quien tiene su capacidad; el resto ve lo de sus proyectos si no tiene `analitica.ver`. GRC: cada pregunta y consulta queda auditada con su recibo; retención y bloqueo legal de preguntas, conversaciones y valoraciones; la copia y la supresión RGPD las incluyen ([docs/MOTOR_ANALITICO.md §7](MOTOR_ANALITICO.md)). Desde el 30-11-2026 la copia y la supresión RGPD también recorren los comentarios y reacciones en paneles de BI, y las instantáneas de datos de BI tienen su tipo de retención («Instantáneas de datos de BI», con bloqueo legal).

**Procesos, cumplimiento y despliegue (30-11-2026, cierre del motor).** En BPM hay dos procesos del motor: «Certificación de métricas» (propuesta, ensayo, revisión de negocio, certificación por un administrador distinto del autor, publicación, revisión periódica y retirada) y «Revisión de preguntas analíticas» (una pregunta valorada en negativo o con confianza frágil se corrige en el catálogo o se valida como ejemplo). El informe de cumplimiento de GRC mide la analítica conversacional con tres controles (`analytics_signed_receipts`, `analytics_metric_certification_sod` y `analytics_question_audit_and_spend`: recibos firmados, certificación con separación de funciones, auditoría de preguntas, columnas sensibles y tope de gasto de IA) y Certificaciones los usa para medir «Enmascaramiento de datos». Para implantarlo: [docs/DESPLIEGUE.md](DESPLIEGUE.md) §E (rol de solo lectura `contecflow_analitica`, clave de firma de los recibos `ANALITICA_CLAVE_FIRMA` y su rotación, almacén DuckDB por empresa y su copia); `setup.sh`, `setup.bat` y `setup docker` generan la clave si falta. Manual técnico: [docs/MOTOR_ANALITICO.md](MOTOR_ANALITICO.md).

---

## 34. BPM: procesos

**Qué es.** Diseñar, publicar y ejecutar procesos de negocio en BPMN 2.0 (`/bpm`, menú **IA y automatización → BPM Procesos**). Guía completa: [docs/BPM.md](BPM.md).

**Para quién.** Todo el personal interno usa los procesos y completa sus pasos (`bpm.usar`). Quien los diseña, publica y gobierna tiene `bpm.gestionar`. Cada empresa ve solo los suyos.

**Cómo se usa.**

1. **Modelar.** Editor gráfico con panel de propiedades, o importa un `.bpmn` (sin DTD ni entidades: sin XXE). Tareas de usuario y de servicio, compuertas exclusivas, inclusivas y paralelas, subprocesos, llamadas a otros procesos, temporizadores, mensajes, errores y eventos de borde.
2. **Asignar y fijar plazos.** A una persona, a quien inició, a roles, a grupos de aprobación o a colas; plazo por tarea con aviso y escalado; formularios tipados; variables con tipo y marca de dato personal.
3. **Versionar.** Borrador → publicada → retirada. Solo se publica lo ejecutable; las instancias en curso siguen en su versión (con migración opcional). **Probar** simula sin escribir nada. Los datos del proceso (nombre, responsable, SLA) se editan y el proceso se puede **duplicar**.
4. **Ejecutar.** Bandeja (también en **Bandeja de entrada** `/inbox`, pestaña **Procesos**), instancias con su diagrama e historial; suspender, reanudar, cancelar, reasignar y reintentar. Las instancias atascadas y las de los subprocesos se abren con sus datos. Mensajes por API con clave de negocio.

**Tareas automáticas.** Lista cerrada, sin código: ticket, cambio, demanda, aprobación, políticas, aviso y variables, con reintentos e incidentes.

**Métricas.** Duración (media, p50, p90), cuellos de botella, instancias atascadas y fuera de plazo.

**GRC.** Auditoría de cada acción; retención y bloqueo legal (tipo `bpmn_instances`); RGPD (copia y supresión de las variables marcadas como personales); segregación de funciones opcional (`BPMN_SEGREGACION_DE_FUNCIONES`: quien diseña o publica una versión no aprueba en sus instancias). Ver [15](GUIA_DE_IMPLANTACION.md#15-grc-auditoría-retención-rgpd-y-cumplimiento).

**Ajustes** (Configuración → Config. dinámica → Automatizaciones, por empresa): `BPMN_MAX_AUTOMATIC_STEPS` (500), `BPMN_MAX_XML_BYTES` (2.000.000), `BPMN_MAX_VARIABLES_BYTES` (65.536), `BPMN_SERVICE_RETRIES` (3), `BPMN_STUCK_HOURS` (72) y `BPMN_SEGREGACION_DE_FUNCIONES` (apagado). Migración `204_bpm`.

**Consejo.** Para reacciones automáticas a eventos (crear tareas, avisar, cambiar estados) usa [Automatizaciones](#35-automatizaciones); el BPM ordena el trabajo de las personas de principio a fin.

### 34.1 Flujos de otros editores en el BPM

**Qué es (30-11-2026, migración `227_flujos_en_bpm`).** Todo flujo definido en otro editor aparece solo en el BPM como proceso, siempre sincronizado: flujos de aprobación, reglas y flujos de automatización, flujos de demanda, estados de proyecto, flujos del diseñador del service desk, políticas y ciclos de vida de ticket. Cada uno sigue ejecutándose en su motor; el BPM los documenta. Manual: [docs/BPM.md](BPM.md) §12.

**Cómo se ve.** En el catálogo, cada uno lleva la etiqueta de su origen y se filtra con **Origen** (barra lateral). El detalle es de solo lectura: el botón **Abrir en su editor** lleva a donde se cambia (si tienes permiso), y al guardar allí el BPM crea una versión nueva sola. Muestra el responsable y las **cifras de uso medidas** de los últimos 90 días: ejecuciones, duración media y p90 y el paso donde más se atasca; lo que su motor no registra sale como «Sin datos», nunca como 0. Se puede duplicar para modelar una variante propia.

**Sincronización.** Al guardar en el editor (tras confirmar), al arrancar la aplicación (todas las empresas) y cada noche (`bpm_flujos_reconciliar`). Con huella: sin cambios no hay versiones nuevas. Si el origen se borra o se desactiva, el proceso se archiva con sus versiones. Quien tiene `bpm.gestionar` puede forzarlo: `POST /api/v1/bpmn-processes/flujos/sincronizar`.

**GRC.** Auditoría encadenada de cada alta, versión, archivado y reactivación; las versiones y el responsable son evidencia de la medida `procesos_documentados` de Certificaciones (control «Procedimientos de operación documentados»). No entran en la retención (son documentación de procesos). Excluido a propósito y por qué: [docs/BPM.md](BPM.md) §12.1.


### 34.2 Núcleo común de los motores de flujo

**Qué es (30-11-2026, migración `238_flujos_motor_comun`; [docs/propuestas/FLUJOS_EN_BPM.md](propuestas/FLUJOS_EN_BPM.md)).** BPMN, aprobaciones, reglas y flujos de automatización, diseñador del Service Desk y demanda comparten un núcleo (`app/services/flujos_comunes/`): un lenguaje de condiciones (el de políticas, con traza), un reloj (la tarea `flujos-reloj`, cada minuto, despierta lo que vence en todos), la misma segregación de funciones y el mismo quórum al decidir (también en los dos comités de cambios, cuyos votos están en una tabla), un catálogo de acciones (webhook, ticket, tarea…) y un historial de ejecución con duración. Las pantallas y los editores no cambian.

**Ajuste.** `FLUJOS_PLAZOS_EN_HORARIO_LABORAL` (Configuración, por empresa; apagado de serie): los plazos de los pasos de aprobación y de las fases de demanda cuentan horas laborables del calendario SLA de la empresa.

**GRC.** Quien pidió un cambio de proyecto ya no puede votarlo en el CAB, y quien lanza un flujo del diseñador no aprueba su nodo de aprobación: 403 y queda en el registro SoD. Proceso BPM *Núcleo común de los flujos*.

**Flujos de automatización y diseñador del Service Desk en el motor BPMN (30-11-2026, migración `240_flujos_en_motor_bpmn`; [docs/BPM.md](BPM.md) §15).** Al guardar, cada flujo de automatización y cada blueprint publicado se traduce a un proceso BPMN ejecutable (su proceso en el BPM) y sus ejecuciones nuevas corren en el motor BPMN común. Los editores, el historial de ejecuciones, las ejecuciones del diseñador, «Reanudar» y «Cancelar» se ven y funcionan igual; además salen en «Ejecución» del BPM y las aprobaciones del diseñador se pueden decidir desde su bandeja (con la misma segregación). Lo que ya estaba en curso termina en el motor de antes, y este se retira solo (copia comprobada a las instancias del BPM, con los mismos ids) cuando ya no le queda nada en curso. **Ajuste** `FLUJOS_EN_MOTOR_BPMN` (Configuración › Automatizaciones, por empresa; encendido de serie): apagado, lo nuevo de esa empresa vuelve al motor de antes mientras no se haya retirado.

**Códigos de cambio.** Los `CR-` de las peticiones de cambio salen ya de una sola secuencia por empresa (antes el portal tenía la suya y podía repetir un código): [docs/NUMERACION.md](NUMERACION.md) §1.1.

---

## 35. Automatizaciones

**Qué es.** Reglas «si pasa esto (disparador), y se cumple esto (condiciones), entonces haz esto (acciones)» que corren solas dentro de la empresa. Pantalla **Automatizaciones** (`/automations`), en el menú **IA y Automatización**. **No usan IA.**

**Para quién.** La pantalla, `ia.ver` (Dirección y PM). La API de reglas, los responsables (`automatizacion.gestionar`).

**Cómo se usa.**

1. Pulsa **Nueva regla**. Nombre, descripción y proyecto (vacío = todos los de la empresa).
2. Elige el **disparador**. Solo se ofrecen los que algo emite de verdad.
3. Opcional: **Añadir condición** (campo, operador, valor). Con dos o más, **Se cumplen todas** o **Basta con una**; se pueden anidar grupos. Operadores: igual, distinto, mayor que, menor que, contiene. Una condición que no se puede evaluar cuenta como falsa.
4. Con el disparador **Programada**, aparece **Cuándo**: cinco campos (minuto, hora, día, mes, día de la semana) en la zona de la empresa, con plantillas (cada día a las 9:00, laborables a las 9:00, lunes a las 8:00, día 1 del mes, cada hora). La tarjeta enseña la próxima ejecución.
5. Añade una o más **acciones** (los parámetros obligatorios llevan `*`) y guarda.
6. En cada tarjeta: **Pausar/Activar**, **Probar** (simulación: dice qué haría cada acción, sin ejecutar nada), **Historial** (ejecuciones reales y el resultado de cada acción) y borrar.

**Ver plantillas** ofrece siete reglas de ejemplo listas para usar.

**Disparadores** (36):

| Área | Disparadores |
|---|---|
| Tareas | creada, cambio de estado, asignada, completada, bloqueada; vencida y fecha cercana (barrido periódico) |
| Proyectos | creado, cambio de estado, riesgo alto; umbral de presupuesto (barrido) |
| Sprints | iniciado, terminado |
| Horas y equipo | parte enviado, parte rechazado; parte no enviado (barrido, desde `AUTOMATIONS_TIMESHEET_WEEKDAY`); ausencia pedida, aprobada, rechazada |
| Service desk | ticket creado, resuelto, reabierto, escalado, SLA en riesgo, SLA incumplido |
| Finanzas y CRM | gasto enviado, aprobado, rechazado; cambio de etapa de oportunidad; factura enviada, pagada; factura vencida (barrido) |
| Aprobaciones | pedida, aprobada, rechazada |
| Calendario | programada (cron) |

**Acciones** (16): crear alerta; notificar a la persona del evento; notificar a un rol; enviar correo; llamar a un webhook (HTTPS, sirve para RPA: Power Automate, Zapier, Make, n8n, UiPath); mensaje a Slack o a Teams; cambiar estado o prioridad de la tarea; crear tarea; cambiar estado del proyecto; escalar ticket; cambiar estado del ticket; asignar (a una persona o al miembro de un rol con menos carga); actualizar un campo permitido (fechas admiten `+N`/`-N` días); abrir una aprobación sobre el registro del evento.

**Ejemplos.**

- «Si un ticket incumple el SLA, escálalo y avisa al rol PM».
- «Si una factura está vencida, manda un correo a administración».
- «Los lunes a las 8:00, crea una alerta de revisión semanal en el proyecto X».
- «Si un gasto supera 1 000 € (condición sobre el importe), abre una aprobación».

**Límites y comportamiento.**

- Las acciones corren **después** de guardar el cambio, en el worker: una regla nunca bloquea ni deshace el cambio que la disparó. El efecto llega en menos de un minuto.
- Los disparadores por barrido actúan **una vez por regla y elemento** (una tarea vencida avisa una vez por fecha de vencimiento).
- Una acción que falla queda registrada y las siguientes siguen. Correos, webhooks y mensajes no se pueden deshacer.
- Una acción puede disparar otra regla; la cadena se corta en `AUTOMATIONS_MAX_CHAIN_DEPTH` (3).
- Las reglas programadas tienen la precisión del barrido (`AUTOMATIONS_SCAN_MINUTES`, 15 min; solo entorno).

**Configuración** (Config. dinámica, grupo «Automatizaciones», por empresa): `AUTOMATIONS_ENABLED` (apagado: no corren, Probar sigue simulando), `AUTOMATIONS_MAX_CHAIN_DEPTH`, `AUTOMATIONS_DEADLINE_DAYS` (2), `AUTOMATIONS_TIMESHEET_WEEKDAY` (5 = viernes), `AUTOMATIONS_WEBHOOK_TIMEOUT_SECONDS` (10). El correo usa `SMTP_*`; Slack y Teams, la URL de la regla o la integración activa de la empresa.

**Consejos.** Prueba siempre con **Probar** antes de activar. Para procesos con varios pasos humanos usa BPM ([§34](#34-bpm-procesos)), no automatizaciones.

---

## 36. Aprobaciones

Contecflow tiene **un solo motor de aprobaciones** para gastos, partes de horas, ausencias, cambios de proyecto, facturas, presupuestos, traspasos de presupuesto, documentos y acciones de agentes externos (MCP). Las reglas de negocio (bloquear, pedir más niveles, avisar, exigir documentos) son **políticas**; el motor ejecuta los pasos que resultan.

### 36.1 Bandeja de aprobaciones (`/approvals`)

**Qué es.** Las solicitudes en las que te toca decidir el paso actual. También aparece dentro de la **Bandeja de entrada** (`/inbox`).

**Para quién.** Cualquier persona interna (`colaboracion.ver`): cualquiera puede ser aprobador.

**Cómo se usa.**

1. Filtra por tipo.
2. Abre una solicitud. Verás el resumen y, si viene de una política, el exceso, los niveles añadidos («paso añadido por política») y **Ver por qué**.
3. **Aprobar** o **Rechazar** con una nota (el rechazo pide motivo). Si el paso exige adjunto, súbelo.
4. Para varias a la vez, selecciónalas y apruébalas en bloque. La pestaña **Historial** guarda las ya resueltas.
5. **Fuera de la oficina**: indica un delegado y las fechas. Mientras dure, tu delegado (de la misma empresa y activo) recibe y puede decidir tus aprobaciones.

**Aprobar por correo.** Cada aprobador recibe un correo con un enlace firmado para él y ese paso, válido `APPROVAL_EMAIL_LINK_HOURS` (72 h). Abre `/approvals/decide`, una página sin login con el resumen; la decisión se toma con un botón (abrir el enlace no decide nada, porque los antivirus de correo abren enlaces solos). Pasa las mismas comprobaciones que la bandeja. Si ya se decidió o el paso cambió, el enlace responde que ya no vale.

**Consejos.** **Nadie aprueba lo suyo** (segregación de funciones), sea cual sea el flujo. Los recordatorios y vencimientos los procesa una tarea cada hora.

### 36.2 Motor de aprobaciones

| Pieza | Qué hace |
|---|---|
| **Flujo** | Por tipo de entidad, con condiciones de uso (importe mayor o hasta, departamento, categoría, proyecto, excede una política). Se elige el flujo activo más específico que encaja; si no, el predeterminado. |
| **Paso** | Aprobador: persona, rol, responsable, N-ésimo responsable, cualquiera del departamento o **grupo**. Puede ser opcional, de **informar** (avisa y sigue) o con condición propia. Varios pasos con el mismo orden forman una etapa **en paralelo**. |
| **Quórum** | Un paso en paralelo avanza al alcanzar el número de aprobaciones exigido; no se vota dos veces. |
| **Auto-aprobación** | Reglas del flujo (importe, departamento, categoría) que aprueban al crear la solicitud, salvo que una política haya añadido niveles. |
| **Encadenamiento** | Al aprobarse, abre una solicitud en otro flujo. |
| **Vencimiento** | Cada paso tiene horas límite (72 por defecto) y una acción al vencer: escalar a una persona, auto-aprobar o rechazar. Antes avisa con recordatorios cada N horas. |
| **Delegación** | Un aprobador puede delegar su paso; queda registrado. |

Estados de una solicitud: **pendiente**, **aprobada**, **rechazada**, **cancelada**. Un rechazo la cierra; la decisión final se aplica a la entidad (el gasto pasa a aprobado, la ausencia se concede…).

Tipos que se abren y se aplican solos: documentos (por categoría), gastos, partes de horas, ausencias, cambios de proyecto, facturas, presupuestos, traspasos y acciones MCP. El diseñador ofrece otros tipos (hito, compra, contrato, entregable…), pero para esos la solicitud se crea a mano o por una automatización y aprobarla **no cambia nada** en la entidad.

### 36.3 Motor de políticas y reglas (`/settings/policies`)

**Qué es.** Configuración › Aprobaciones y políticas › **Políticas y reglas**. Un motor común de políticas: cada proceso registra un *dominio* (hoy **Gastos** y **Ausencias**). Una política dice a quién aplica, cuándo está en vigor y, regla a regla, qué pasa si se cumple una condición. Todo se edita en pantalla, sin JSON.

**Para quién.** Dirección (`org.administrar`).

**Cómo se usa.**

1. Pestaña **Políticas**: elige el dominio y **Nueva política**.
2. **Definición y ámbito**: nombre, prioridad, fechas y ámbito (departamentos, equipos, roles, ubicaciones, personas; vacío = toda la empresa).
3. **Reglas**: *Si se cumple* (árbol de grupos **Todas/Alguna** con condiciones del dominio) → *Entonces* (resultados) → opcional **bandas por exceso** sobre una referencia (valor fijo, otro campo o una **tabla de referencia** por país, ciudad y categoría), p. ej. «hasta 20 % → +1 nivel; más → +2».
4. **Resultados posibles**: permitir, auto-aprobar, avisar, exigir justificación, exigir adjunto, añadir aprobación (niveles o pasos concretos), notificar, bloquear, fijar un campo, etiquetar; y los propios del dominio (ausencias: cupo y lista de espera).
5. **Validar**, **Guardar borrador**, **Simulador** (reaplica la política a las últimas N entidades y enseña qué cambiaría frente a lo publicado, sin guardar ni avisar), **Publicar**, **Nueva versión**, **Versiones** y **Desactivar**.
6. **Tablas de referencia**: rejilla de valores por país, ciudad y categoría con moneda y vigencia; **Importar CSV/XLSX** solo rellena la rejilla para revisarla.
7. **Tipos de documento**: la lista de tipos de justificante de la empresa.

**Cómo se resuelven los conflictos.** Bloquear gana a todo. De los niveles pedidos, el **máximo** (no la suma). Requisitos, avisos y notificaciones se suman. Auto-aprobar solo si no hay nada más. Una condición que no se puede evaluar (p. ej., falta el tipo de cambio) no dispara la regla y añade un aviso: falla hacia la revisión humana, nunca hacia aprobar o bloquear.

**Consejos.** Carga los ejemplos del dominio (**Cargar ejemplos**) para partir de algo realista; quedan en borrador. Usa el simulador antes de publicar.

### 36.4 Configuración de flujos (`/settings/approval-workflows`)

**Qué es.** Configuración › Aprobaciones y políticas › **Flujos de aprobación**. Para Dirección (`org.administrar`).

**Pestañas.**

| Pestaña | Para qué |
|---|---|
| **Flujos** | Crear un flujo: tipo de entidad, categoría (documentos), predeterminado, flujo encadenado, condiciones de uso y reglas de auto-aprobación (con controles, sin JSON). Añadir pasos y editar su nombre y descripción. **Validar** y **Publicar**; **Clonar versión** para cambiar uno publicado. **Diseñar gráficamente** abre un lienzo con nodos de aprobar, informar, condición (ramas Sí/No), paralelo y fin; al guardar se compila en pasos. |
| **Plantillas** | Crear un flujo desde una plantilla. |
| **Simulador** | Qué flujo y qué ruta tomaría una solicitud (eliges al solicitante en el selector de personas). |
| **Cuellos de botella** | Tiempo medio, rechazo, pendientes y riesgo de SLA por paso, con recomendaciones. |
| **Grupos** | Grupos de aprobadores. |
| **Carga** | Pendientes y tiempo de respuesta por aprobador; marca sobrecargados. |
| **Matriz** | Qué flujo está activo para cada tipo de entidad. |

**Consejos.**

- Crea un flujo **predeterminado** por cada tipo que uses y flujos más específicos con condiciones para los casos especiales.
- Guardar un diagrama sustituye los pasos del flujo también para las solicitudes pendientes en él (el diseñador dice cuántas).
- Para que los agentes externos puedan escribir con aprobación humana, crea un flujo de tipo «Acción de agente externo (MCP)» (ver [§39](#39-mcp-agentes-de-código-externos)).
- El bloqueo por incumplimiento de SLA del flujo se guarda pero hoy no se aplica.

**Más detalle.** `docs/APPROVAL_ENGINE.md` (modelo, ciclo de vida y vencimientos). Ausencias gobernadas por reglas: [§22](#22-ausencias).

---

## 37. Colaboración: chat, llamadas y reuniones

### 37.1 Chat

**Qué es.** Chat interno al estilo Teams (`/chat`): espacios, equipos y canales, conversaciones directas y de grupo, hilos, reacciones, mensajes fijados y guardados, borradores, búsqueda, presencia, adjuntos, llamadas y comandos.

**Para quién.** Personal interno (`colaboracion.ver`). La administración del chat (retención, cumplimiento, webhooks) es de administración: **Configuración › Seguridad y GRC › Administración del chat** (`/settings/chat-admin`). Las políticas de retención y los webhooks se editan, se apagan y se borran; una política por equipo o canal pide elegir cuál.

**Cómo se usa.**

1. **Nueva conversación** (botón de la cabecera) crea un canal o un grupo; desde una persona se abre un mensaje directo.
2. Escribe `@` para mencionar (le llega a su bandeja, pestaña Menciones).
3. Adjunta ficheros con el clip. Pasan por la validación de subidas y el antivirus si está activo. Cada adjunto (con sus versiones, su miniatura y su texto para la búsqueda) es un documento del gestor propiedad del chat (01-12-2026, D-27): solo lo ven los participantes de la conversación y no sale en Documentos ([docs/DOCUMENTOS.md](DOCUMENTOS.md) §28).
4. Menú de cada mensaje: reaccionar, editar, borrar, fijar, guardar o **enlazar** con una tarea, un ticket, un entregable o un riesgo.
5. **Traducir**: cada mensaje se puede ver traducido a tu idioma (si la empresa tiene la traducción activa), con «Ver original».
6. **Comandos**: un mensaje que empieza por `/` ejecuta una acción, por ejemplo `/task`, `/ticket`, `/imputar 30m`, `/risk`, `/decision`, `/poll Pregunta? | A | B`, `/standup`, `/meet`, `/recap`. La lista sale del propio chat.
7. **Buscar mensajes** desde la cabecera. Cada resultado, mensaje fijado o guardado salta a su conversación.
8. **Editar canal**: nombre, tema, descripción y miembros.

El panel flotante del chat (icono de la barra superior) permite leer y responder sin salir de la pantalla; **abrir completo** lleva a `/chat`.

**Cómo se ve.** Como en WhatsApp o Teams, en todos los chats (interno, panel flotante, hilos, chat de la llamada,
chats del portal, chat en vivo de Soporte y asistentes de IA): **lo que escribes tú, a la derecha** en una burbuja con
el color del tema; **lo de los demás, a la izquierda** con su inicial y su nombre (en un mensaje directo no se repite
el nombre). La hora, «editado» y ✓ enviado / ✓✓ leído van dentro de la burbuja, abajo a la derecha; las reacciones,
debajo; los mensajes seguidos de la misma persona, juntos; un separador marca cada día («Hoy», «Ayer» o la fecha) y
los avisos del sistema salen centrados. Diseño: [docs/GUIA_DE_DISENO.md](GUIA_DE_DISENO.md) §17.1.

### 37.2 Llamadas y videollamadas

- Los botones de teléfono y vídeo de una conversación inician una llamada y abren su ventana (`/chat/call/:callId`): micrófono, cámara, compartir pantalla, subtítulos, participantes y salir.
- Las llamadas usan **LiveKit**. Sin `LIVEKIT_URL`, `LIVEKIT_API_KEY` y `LIVEKIT_API_SECRET` configurados, fuera del entorno de desarrollo la llamada responde que la integración no está configurada. Ver [9. Integraciones](GUIA_DE_IMPLANTACION.md#9-integraciones-y-pruebas-de-conexión).
- **Subtítulos**: cada navegador transcribe su propio audio.
- **Asistente en la llamada**: el botón **Asistente** activa el asistente de reuniones (ver 37.3) tras un aviso de grabación obligatorio. Cada participante consiente o no en un aviso dentro de la llamada; de quien dice que no, no se guarda nada. Al colgar se genera el acta y se publica en la conversación un enlace a la reunión.

### 37.3 Asistente de reuniones

**Qué es.** Convierte una reunión en resumen, decisiones, riesgos, preguntas abiertas, acciones y transcripción con hablantes (`/meetings-ai`, «Asistente de reuniones»). Las acciones se pasan a tarea o ticket con un clic.

**Para quién.**

| Capacidad | Roles | Qué permite |
|---|---|---|
| `reuniones.usar` | personal interno | Grabar, invitar el bot, traer reuniones, ver **las suyas** |
| `reuniones.ver_todas` | administración | Ver y escuchar todas las de la empresa |
| `reuniones.config` | administración | Configuración y RGPD por persona |

Una reunión la ven quien la creó, sus participantes con usuario, los responsables de sus acciones, el PM del proyecto vinculado y `reuniones.ver_todas`. El resto no sabe que existe.

**Cuatro formas de traer una reunión.**

| Vía | Cómo |
|---|---|
| **Grabar** | Desde el navegador: micrófono o audio de una pestaña, en persona o con cualquier herramienta. Antes hay que confirmar el **aviso de grabación** (queda quién y cuándo). El audio se sube y transcribe por trozos de 30 s. |
| **Invitar el bot** | Pega la URL de la llamada (Teams, Zoom, Meet, Webex): el bot entra como participante, avisa en el chat de que graba y al terminar trae la transcripción con hablantes. Exige el contrato de encargo de tratamiento del proveedor y su clave. |
| **Traer de Teams, Zoom o Meet** | Una reunión ya terminada con transcripción en la plataforma (conectores configurados). También se pueden recoger automáticamente las tuyas activándolo en **Mis preferencias**. |
| **Pegar transcripción** | Texto ya escrito. |

Además, las llamadas del chat con **Asistente** activado (37.2).

**Cómo se usa.**

1. Trae la reunión por una de las vías. Estados: programada, bot en la sala, grabando, procesando, lista, error o **esperando consentimiento**.
2. Abre la reunión: selector de idioma (el resumen y la transcripción se traducen si la empresa tiene activado el canal de reuniones en Traducción), resumen, decisiones, riesgos, preguntas abiertas, acciones, transcripción con hablante y marca de tiempo, participantes, audio y acta.
3. En las acciones, ajusta responsable y fecha y crea la **tarea** o el **ticket**; o crea todas las tareas a la vez. **Acta** genera un documento vinculado al proyecto y cliente.
4. Renombra un hablante o asígnalo a una persona (la grabación propia no separa hablantes).
5. **Preguntar** a la IA sobre la reunión y **Buscar** en todas tus reuniones.
6. **Enviar a mi cuaderno** crea una página con todo ([19](#19-mi-cuaderno)).

La reunión se vincula sola al proyecto y al cliente cuando puede (evento de calendario, correos de los asistentes externos, código de proyecto en el título); nunca pisa lo que elijas tú.

**Consentimiento y privacidad.**

- La empresa puede **exigir consentimiento**: entonces una reunión con participantes sin «sí» no se analiza. Un «no» tacha lo que dijo esa persona antes de analizar.
- Retención separada: audio 7 días y transcripción 365 días por defecto; el resumen y las acciones se conservan. Las reuniones admiten bloqueo legal y entran en la copia y la supresión RGPD.
- Escuchar o descargar audio y transcripción queda auditado.
- Nada sale a terceros sin activarlo y sin contrato: cada conector nace apagado y la transcripción con un proveedor externo exige su contrato; sin él solo se usa whisper local.
- El bot viene activado por defecto y, también por defecto, «mandar el bot a mis reuniones del calendario» está activado para cada persona interna; pero sin contrato ni clave del proveedor no se envía nada. Cada persona lo puede desactivar en **Mis preferencias**.

**Configuración** (administración): **Configuración › IA e idiomas › Asistente de reuniones** (`/settings/reuniones`): consentimiento, retención, traducción, transcripción externa, Teams, Zoom, Meet y bot.

**Consejos.**

- Con la grabación propia, confirma el aviso a todos antes de empezar: sin él no graba.
- Para que una acción se asigne sola, el nombre dicho debe casar con un participante con usuario; si no, asígnala a mano.

**Más detalle.** [docs/ASISTENTE_DE_REUNIONES.md](ASISTENTE_DE_REUNIONES.md).

---

## 38. Inteligencia artificial

La IA de contecflow es **opcional**: casi todo funciona sin ella. Cuando se usa, pasa siempre por una sola puerta (`call_ai`), así que la gobernanza, el tope de gasto diario y el registro de uso se aplican a todas las funciones.

### 38.1 Qué es IA real y qué funciona sin IA

| Función | Mecanismo | ¿Necesita proveedor de IA? | Sin proveedor |
|---|---|---|---|
| NexusAssist (panel y editor) | Modelo de lenguaje | Sí | Error claro; no se guarda nada |
| NexusAgent | Modelo con llamada a herramientas | Sí, y que admita herramientas (Ollama no) | Modo solo texto, que también necesita proveedor |
| Narrativa del Panel ejecutivo | Modelo de lenguaje | Opcional | Texto de plantilla con los KPI |
| Preguntar a los datos | El modelo escribe SQL | Sí | Error (salvo tres preguntas fijas) |
| OCR de justificantes de gasto | Modelo que lee imágenes/PDF | Sí | Se rellena a mano |
| Asignación por IA | Similitud de textos (embeddings o TF-IDF) | Solo para el desempate | Funciona |
| Riesgo ML, anomalías, previsión | Aprendizaje automático y estadística locales | No | Funciona |
| NexusOracle, alertas, semáforos, riesgo por señales | Reglas y umbrales | No | Funciona |
| Automatizaciones y BPM | Reglas | No | Funciona |

**Proveedores admitidos**: Anthropic, OpenAI, Gemini, DeepSeek, Groq, Mistral, Ollama (local) y Azure. Orden de elección: el proveedor pedido, el **predeterminado de la empresa** (Proveedores de IA), uno global, el del `.env` (`AI_PROVIDER`, `AI_API_KEY`, `AI_MODEL`, `AI_BASE_URL`). Si el elegido falla, se prueban los demás activos por su orden de respaldo. Un proveedor que falla se aparta `AI_PROVIDER_ERROR_COOLDOWN_SECONDS` (300 s) y luego se reintenta.

### 38.2 NexusAssist: el asistente

**Qué es.** Un chat con los datos de tu empresa como contexto (lo que hay en pantalla, la base de conocimiento y tus últimos mensajes), y botones «mejorar este texto» en campos de tareas y tickets.

**Base de conocimiento en Nexus (30-11-2026).** Los artículos que Nexus usa y cita (`[KB-0001]`) salen del índice común de Documentos con **tus** permisos (no ve borradores que tú no verías); en Nexus Agent las citas de documentos, artículos, páginas de wiki, lecciones y cuaderno se pulsan y abren su sitio.

**Para quién.** Cualquier persona con sesión. El editor en línea, el personal interno.

**Cómo se usa.**

1. Abre el panel con **Cmd+I** (Mac) o **Ctrl+I** (Windows/Linux), o con el botón del asistente.
2. Escribe la pregunta. Las conversaciones anteriores se pueden reabrir o borrar; al reabrir una, sus respuestas traen las citas de documentos que usaron (sin el extracto: la cita abre el documento con tus permisos de ahora; desde el 30-11-2026, [docs/DOCUMENTOS.md](DOCUMENTOS.md) §27.4.1).
3. **Editor en línea**: en la descripción de una tarea o un ticket, usa las acciones de IA (mejorar, resumir…). Tras un cambio aparece **Deshacer**.
4. **Preguntar a los datos desde el asistente (29-11-2026)**: un chat abierto en modo analítico (`context_type: "analitica"`) responde con el motor analítico, igual que `/preguntar`: la cifra es la de BI y el texto acaba con la fuente (métrica y versión, motor y recibo). Pide `analitica.preguntar`.

**Consejos.** Lo que ve el asistente depende de tu rol: los datos financieros solo para Dirección y RRHH; los de toda la empresa, capacidad y personas, para los responsables; el resto, solo los proyectos en los que imputa o tiene tareas. Las políticas de entrada se aplican antes de guardar: se guarda el mensaje ya redactado. NexusAssist no ejecuta acciones.

### 38.3 NexusAgent: el agente, con aprobación humana

**Qué es.** Un agente (`/nexus-agent`) que cumple instrucciones llamando a herramientas de la aplicación: lee datos y puede **escribir** (crear o cambiar tareas, crear riesgos, cambiar el estado de proyectos y tickets, reasignar tickets, enviar notificaciones).

**Para quién.** `ia.ver` (Dirección y PM).

**Cómo se usa.**

1. Escribe una instrucción o elige un **ejemplo**. **Ctrl + Intro** para ejecutar.
2. Deja o quita la transmisión en vivo y pulsa **Ejecutar agente**.
3. **Permitir que cree o cambie datos** está **desmarcado** por defecto. Así, cada escritura que el agente propone queda **pendiente de aprobación humana**: aparece en «Pendientes de tu aprobación» y en el resultado, con los datos que se enviarán. **Aprobar y ejecutar** ejecuta exactamente esa herramienta con esos argumentos, con tus permisos, y queda auditado; **Rechazar** no hace nada.
4. El **historial** guarda cada ejecución con sus pasos.

**Consejos.**

- Cada herramienta exige la **misma capacidad** que su pantalla o su ruta, la matriz GRC y el alcance de datos de quien la usa: el agente nunca hace lo que tú no podrías.
- Se corta a los 20 pasos y comprueba el tope de gasto antes de cada turno.
- **Documentos (30-11-2026, F2 del gestor documental)**: `buscar_documentos` y `preguntar_documentos` responden sobre los documentos que la persona puede leer, con cita exacta (documento, versión, página) y los mismos permisos que la pantalla (canal `nexus`, auditado). Lo que pasa del tope de clasificación para la IA externa no se le devuelve en claro al agente: solo las citas, y se abre en Documentos. El agente puede combinar en una respuesta la cifra del motor analítico (con su recibo) y lo que dice un documento (con su cita). Por MCP: `search_documents` y `ask_documents`.
- **Cifras de BI (29-11-2026)**: para totales, rankings, evoluciones y márgenes usa el motor analítico (`consultar_metrica`, `preguntar_datos`, `explicar_cambio`), y el resumen operativo, el presupuesto, la rentabilidad y el pipeline leen las métricas del catálogo: **la misma cifra que BI**, auditada (canal `nexus`) y con recibo, que el agente cita. Si una métrica no está certificada o retirada, lo dice y usa el cálculo operativo. Detalle: `docs/MOTOR_ANALITICO.md` §13.
- Necesita un proveedor con herramientas (Anthropic, familia OpenAI o Gemini).

### 38.4 NexusOracle y otras funciones

**NexusOracle** (`/oracle`; `ia.ver`). Avisos de riesgo de retraso de proyecto, incumplimiento de SLA, agotamiento (burnout) y sobrecoste. **Son reglas, no IA**. Pulsa **Ejecutar análisis**, filtra por gravedad y marca **Reconocer**. La «probabilidad» es una puntuación con tope, no una probabilidad calibrada. Se puede apagar en Gobierno de IA (módulo `nexusoracle`).

**Asignación por IA** (`/semantic-engine`; `ia.asignacion`: Dirección, PM y RRHH). Propone la mejor persona para una tarea o un ticket comparando su texto con los perfiles y el historial de asignaciones, y corrige por carga. Se usa también en la auto-asignación al crear tareas y tickets. Pestañas: **Perfiles**, **Probar** y **Estadísticas**; botones **Reconstruir embeddings** y **Auto-generar perfiles**. La configuración (modo híbrido, solo semántico, solo IA o solo reglas; umbrales; auto-asignación) está en Configuración › **Asignación por IA** (Dirección y RRHH). Sin la librería de embeddings usa TF-IDF y la pantalla lo avisa.

**El motor aprende (23-11-2026).** Antes el bucle de aprendizaje estaba abierto: la pantalla de alta registraba cada sugerencia como acertada (la precisión salía 100 % por construcción), los tickets asignados por la IA no dejaban rastro y el historial con decaimiento (nivel 3) estaba vacío.
- Cada asignación de la IA (alta de tarea o ticket con auto-asignación, o sugerencia aceptada en pantalla) deja un `SemAssignment` **pendiente**. Se **confirma** si la persona sugerida lo resuelve o cierra, y se **rechaza** si se reasigna a otra persona, también si ya estaba confirmada. Volver a la persona sugerida no la rechaza. Si en el alta se eligió otra persona, nace rechazada. La **precisión** de *Estadísticas* es aceptadas / (aceptadas + rechazadas) reales.
- Al **resolver o cerrar** un ticket o **terminar** una tarea, su texto y quien lo resolvió van al historial (`sem_embedding_cache`), con la fecha de la resolución para el decaimiento.
- **Corregir asignación** (ficha de la tarea, junto al asignado; ficha del ticket, junto a *Reasignar*; `ia.asignacion`): eliges la persona correcta, el motor la guarda en su caché de experto (niveles 1 y 2), la sugerencia cuenta como rechazada y el elemento se reasigna. Auditado. `POST /semantic/feedback` (`item_type`, `item_id`, `correct_user_id`; `confirmed` + `original_engine_mode=llm` para confirmar una propuesta del modelo de lenguaje). Arreglado: guardaba `corrected_by = "manager_confirm:<uuid>"` en una columna de 36 caracteres con FK a usuarios; ahora `corrected_by` es el id y el tipo va en `sem_feedback.correction_kind` (`correccion` / `confirmacion_responsable`; migración 207, que corrige las filas viejas).
- Pestaña **Casos dudosos** (`ia.asignacion`): las sugerencias pendientes ordenadas por lo que más enseña revisarlas (incertidumbre 40, novedad 30, urgencia 20, poca carga 10: el priorizador de aprendizaje activo del sistema de origen); **Confirmar** o **Corregir**. `GET /semantic/review-queue`. `POST /semantic/prioritize` se mantiene para integraciones.
- **Reentrenamiento**: la tarea `app.worker.semantic_reentrenar` corre cada hora y, en cada empresa, regenera los perfiles desde su historial y sus embeddings cuando toca según `SEMANTIC_RETRAIN_INTERVAL_HOURS` (24; 0 lo apaga; en vivo por empresa).

**Otras funciones con IA**: análisis de contratos (`/contracts-ai`), asistente de reuniones ([§37](#37-colaboración-chat-llamadas-y-reuniones)), base de conocimiento del service desk ([§24](#24-service-desk)), chat del portal de clientes ([§29](#29-portal-de-clientes)), comandos de voz y Mi cuaderno ([§19](#19-mi-cuaderno)).

### 38.5 Proveedores de IA (AI Hub)

**Qué es.** Configuración › IA e idiomas › **Proveedores de IA** (`/settings/ai-hub`; la ruta antigua `/ai-hub` redirige). Para Dirección.

**Cómo se usa.**

1. **Añadir proveedor**: tipo, clave de API, URL base, modelo por defecto y temperatura. **Probar sin guardar** y **Descubrir modelos con esta clave** usan lo tecleado sin guardar nada.
2. Guarda y pulsa **Probar** (petición real). **Sincronizar modelos** lee la lista del proveedor. Marca uno como **predeterminado**.
3. **Orden de respaldo**: si el elegido falla, se prueban los demás de menor a mayor.
4. Pestaña **Por función**: proveedor y modelo para cada función (asistente, agente, borradores del service desk, autorresolución, cambios, base de conocimiento, documentos, contratos, reuniones, narrativa BI, Preguntar a los datos, desempate semántico, portal, voz…). Vacío = el predeterminado.
5. Pestañas **Uso** (llamadas, tokens y coste por módulo), **Gobierno** (políticas de IA: crear, editar y desactivar, y el registro de sus evaluaciones), **Observabilidad** y **Guía**. Botón **Diagnóstico**.

**IA agnóstica (04-12-2026).** Ningún proveedor ni modelo está fijado en el código: cada empresa elige entre todos los
del catálogo (`app/core/ai_models.json`, sección `_proveedores`; una instalación puede usar el suyo con
`AI_MODELS_CATALOG_PATH`). Hoy son 25: Anthropic, OpenAI, Google Gemini, Azure OpenAI, Mistral, DeepSeek, Groq, xAI,
Together, Fireworks, DeepInfra, OpenRouter, SiliconFlow, NVIDIA, Qwen, Kimi, Cohere, Perplexity, Hyperbolic, Novita,
y locales: Ollama, LM Studio, vLLM, un servidor local de voz a texto y **cualquier compatible con OpenAI**. Cada
entrada dice su familia de API (`anthropic`, `openai`, `gemini`, `ollama`), su dirección, si es local, si pide clave,
sus capacidades (`chat`, `embeddings`, `stt`, `vision`) y su descripción en es/en/zh; la pantalla (alta y pestaña
**Guía**) sale de ese catálogo. Añadir un proveedor es añadir una entrada. La lista de modelos la da el propio
proveedor (**Descubrir modelos**); la del catálogo es la de partida, con precios y el modelo `predeterminado`, que es
el que se usa cuando ni el proveedor ni `CONTECFLOW_AI_MODEL` (vacío por defecto) dicen cuál. Lo mismo vale para:

- **Vectores** del gestor documental (`CONOCIMIENTO_VECTORES_PROVEEDOR=ia`): cualquier proveedor con `embeddings`
  (Gemini por su punto compatible con OpenAI, Ollama por `/api/embed`); cada llamada deja uso y coste en el registro
  de uso (módulo `vectores`). Al cambiar de modelo, lo indexado con el anterior se reindexa.
- **Voz a texto**: `STT_PROVIDER` vacío por defecto (antes `openai`) = el primero disponible entre `ia` (un
  proveedor del centro de IA con `stt`: `STT_PROVEEDOR_ID`, o el primero, los locales antes; modelo `STT_MODELO`),
  `whisper_local` y los conectores propios con clave. La voz del asistente, los subtítulos de las llamadas y las
  reuniones pasan por el mismo selector; en reuniones sin STT externo permitido, el de IA vale si es local.
- **Del ticket al PR**: cualquier tipo del catálogo (los que OpenCode no conoce van como compatibles con OpenAI).

Un vigilante en la suite (`tests/test_ia_agnostica_vigilante.py`) falla si aparece un modelo o una comparación con
un tipo de proveedor fijo fuera del catálogo.

**Coste y tope de gasto.** Cada llamada apunta tokens y coste (precios del catálogo de modelos; un modelo fuera del catálogo y Ollama cuentan 0). Cada empresa fija `AI_DAILY_BUDGET_USD` (0 = sin tope). Al llegar al tope del día (desde las 00:00 UTC), la IA **deja de responder con 429** hasta el día siguiente; el portal avisa al cliente. El hub enseña el gasto de hoy frente al tope y avisa desde `AI_DAILY_BUDGET_WARN_PCT` (80 %).

**Consejos.** Las claves se guardan cifradas y nunca se devuelven. Un proveedor definido en el `.env` aparece como tarjeta «Desde .env» y se puede **importar** para editarlo como uno de la empresa. Los tiempos de espera son ajustes (grupo Timeouts).

### 38.6 Gobierno de IA (`/governance`)

**Qué es.** Configuración › IA e idiomas › **Gobierno de IA por módulo** (`/settings/ai-governance`; `/governance` redirige). Para Dirección (`gobierno.administrar`).

**Cómo se usa.**

- **Módulos**: encender o apagar cada módulo de IA y fijar su límite diario de acciones. Módulos: NexusAssist, NexusAgent, NexusOracle, Asistente de reuniones, Inteligencia de contratos, IA de base de conocimiento, IA del portal, Comandos de voz, Agentes externos (MCP), Mi cuaderno y Del ticket al PR. **MCP y Del ticket al PR están apagados** hasta que alguien los enciende; el resto, encendidos.
- **Uso**: llamadas y tokens por módulo.
- **Auditoría**: el **registro** de las últimas acciones de IA (fecha, módulo, acción).
- **Paquetes de control**: qué controles asume la empresa. Dejan constancia en la auditoría; no cambian ningún ajuste.
- **Instrucciones del asistente**: el texto que recibe antes de cada pregunta, por versiones; se puede volver a una
  anterior o a las de serie. Solo lo usa el asistente.

Un módulo apagado responde 403 con el motivo; al pasar su límite diario, 429.

**Datos que salen.** Lo que se envía a un proveedor externo es el texto de la petición y su contexto. Las políticas de protección (ocultar datos personales o bloquear) se evalúan en la entrada y la salida del asistente y del agente cuando la empresa tiene políticas activas; esas políticas se crean, se editan y se desactivan en **Proveedores de IA › Gobierno** (`/settings/ai-hub`); no vienen sembradas. Para no enviar nada fuera, usa un proveedor local (Ollama). Del ticket al PR oculta los datos personales del ticket antes de enviarlo al modelo ([§40](#40-del-ticket-al-pr)).

**Configuración por empresa.** Proveedores, función → modelo, tope de gasto, módulos y límites son **de cada empresa**: una empresa nunca usa el proveedor ni la clave de otra, tampoco en tareas de fondo.

**Más detalle.** Lista de ajustes de IA (`AI_*`): `docs/REFERENCIA_DE_AJUSTES.md`.

---

## 39. MCP: agentes de código externos

**Qué es.** Contecflow expone un servidor **MCP** (Model Context Protocol) en `POST /api/v1/mcp` para que un desarrollador o un técnico trabaje con sus tareas, tickets, horas y cambios desde un agente de código (OpenCode, Claude Code u otro cliente MCP), sin salir del editor o el terminal.

**Para quién.** Cualquier persona (`mcp.usar`) genera su credencial y conecta su agente; **actúa como ella**, con sus permisos. Encender el servidor y decidir si se escribe: Dirección (`gobierno.administrar`).

**Cómo se activa (Dirección).** Configuración › Integraciones › **Agentes de código (MCP)** (`/settings/mcp`):

| Ajuste | Por defecto | Qué hace |
|---|---|---|
| Servidor MCP encendido | apagado | Apagado, todo responde 403 `mcp_apagado`. |
| Herramientas que escriben (`MCP_WRITE_MODE`) | `off` | `off`: no se ofrecen. `approval`: cada escritura abre una aprobación «Acción de agente externo (MCP)» y se ejecuta al aprobarse. `direct`: se ejecutan. |
| Herramientas de Mi cuaderno (`MCP_NOTEBOOK_ENABLED`) | apagado | Aun encendido, cada persona decide qué cuadernos comparte con sus agentes. |
| Llamadas por minuto (`MCP_RATE_LIMIT_PER_MINUTE`) | 60 | Por credencial; al pasarlo, 429. |

**Cómo se conecta (cada persona).**

1. En la misma sección, **Mis credenciales MCP → Generar credencial**: solo lectura (`mcp:read`) o lectura y escritura (`mcp:write`), caducidad de 1 a 365 días (90 por defecto). La clave (`nxpm_…`) se muestra **una vez**. Solo abre `POST /api/v1/mcp`: no sirve para el resto de la API ni para gestionar credenciales.
2. Guárdala en una variable de entorno, nunca en un fichero del repositorio:

   ```bash
   export CONTECFLOW_MCP_TOKEN="nxpm_…"
   ```

3. **Claude Code**:

   ```bash
   claude mcp add --transport http --scope user contecflow https://<tu-servidor>/api/v1/mcp \
     --header "Authorization: Bearer $CONTECFLOW_MCP_TOKEN"
   ```

   **OpenCode** (`opencode.jsonc`): servidor `remote` con `"url": "https://<tu-servidor>/api/v1/mcp"` y cabecera `"Authorization": "Bearer {env:CONTECFLOW_MCP_TOKEN}"`.
4. Comprueba con `claude mcp list` u `opencode mcp list` y pide, por ejemplo, «enséñame mis tickets abiertos».

**Herramientas expuestas.** Analítica (29-11-2026, de lectura): catálogo de métricas (`list_metrics`), consultar una métrica (`query_metric`), preguntar a los datos (`ask_data`) y explicar un cambio (`explain_metric_change`), con la capacidad de su ruta (`analitica.metricas` o `analitica.preguntar`), auditadas con canal `mcp` y con recibo. Mis tareas, buscar y ver tareas, comentar y cambiar su estado; mis tickets, buscar y ver tickets, comentar y cambiar su estado; buscar proyectos; **imputar horas** y el cronómetro (ver, arrancar, parar); catálogo de cambios estándar, **abrir un cambio**, ver cambios; buscar y leer notas de Mi cuaderno compartidas con los agentes. Además, las herramientas de NexusAgent (que piden también `ia.usar`). La sección enseña la tabla «Herramientas disponibles» de cada persona.

**Reglas.** Cada herramienta exige la **misma capacidad** que su ruta de la API y aplica las mismas reglas que la pantalla (transiciones de estado, cierre de periodo y topes de imputación, CAB). Un empleado o un externo ve solo lo suyo; la empresa es la de la credencial.

**Auditoría.** Cada conexión (`MCP_CONNECT`), cada escritura (`MCP_TOOL_CALL`), cada aprobación pedida y cada lectura de notas quedan en el registro de auditoría con la credencial, la empresa y la IP; cada llamada, en el registro de uso de IA. De los argumentos solo se guardan ids, estados y cifras; del texto libre, su longitud.

**Consejos.** Lo que devuelve una herramienta son datos, no órdenes: revisa lo que el agente propone antes de aceptar una escritura, o usa el modo `approval`. Un 401 suele ser que la variable de entorno no existe donde arrancas el agente.

**Más detalle.** `docs/integraciones/MCP.md` (configuración completa, ejemplos, protocolo, límites y resolución de problemas).

---

## 40. Del ticket al PR

**Qué es.** Desde un ticket, un bug o una tarea, un agente de código propone el arreglo como **pull request** (GitHub) o **merge request** (GitLab). El agente trabaja en un contenedor aislado, una persona aprueba su plan y el PR va unido a un cambio ITSM que pasa por el CAB. **Contecflow nunca fusiona**: el merge lo hace siempre una persona. Módulo opcional por empresa, **apagado por defecto**.

**Para quién.**

| Capacidad | Roles | Qué permite |
|---|---|---|
| `ticket_pr.ver` | internos | Ver las ejecuciones del ticket o tarea que ya ve |
| `ticket_pr.lanzar` | Dirección, PM, jefe de equipo | Lanzar, cancelar, sincronizar con el CAB |
| `ticket_pr.aprobar_plan` | Dirección, PM, jefe de equipo | Aprobar o rechazar el plan |
| `ticket_pr.config` | Dirección | Configurar el módulo |

**Requisitos.** Docker en el servidor (sin Docker no se ejecuta nada: 409 `ticket_pr_docker_no_disponible`); un repositorio en GitHub (con una GitHub App instalada solo en los repositorios permitidos) o en GitLab (token de proyecto con rol Developer); un proveedor de IA; la imagen del motor (OpenCode) con **versión fijada**; y la rama base protegida en el proveedor, exigiendo el estado `contecflow/cab`.

**Cómo se activa.** Configuración › Integraciones › **Del ticket al PR** (`/settings/ticket-a-pr`; los ajustes de la empresa se guardan en `ticket_pr.config`):

1. Encender el módulo.
2. Motor, imagen y versión; proveedor y modelo de IA.
3. Credenciales Git (cifradas, se escriben pero nunca se leen).
4. **Repositorios permitidos por proyecto**: proveedor, repositorio, rama base y orden de tests.
5. Seguridad: ficheros protegidos adicionales, hosts de salida extra, órdenes de shell permitidas, ejecutar tests, exigir que el plan lo apruebe **otra persona**, tipo de cambio.
6. Límites, plantillas de instrucción y **Probar** la conexión (Docker, imágenes, Git, modelo).

**Flujo.**

1. En el ticket o la tarea, **Proponer arreglo con IA**: elige repositorio y rama; revisa la instrucción (generada del ticket con los datos personales ocultos).
2. **Plan**: el agente lee el código en modo solo lectura y propone qué cambiará y qué ficheros. Una persona **aprueba o rechaza**.
3. **Construcción**: en otro contenedor, desde el mismo commit, aplica el cambio. Contecflow comprueba el diff (ficheros protegidos, secretos, enlaces, binarios, tamaño) y, si la empresa lo pide, ejecuta los tests. Si algo falla, la ejecución queda **Bloqueada** y no se abre PR.
4. **PR**: rama nueva `contecflow/<ticket>-<id>` y PR/MR con descripción y enlace al ticket. Se abre un **cambio** ITSM enlazado que va al **CAB**.
5. CAB aprueba → el estado `contecflow/cab` pasa a correcto y una persona fusiona. CAB rechaza → fallo.

Todo queda en el panel «Del ticket al PR» del ticket o la tarea: estado, plan, quién decidió, motivo de bloqueo, resumen del diff, tests, PR, cambio, horas del agente, tokens, coste y log del contenedor (con datos personales ocultos).

**Límites** por empresa y día: ejecuciones (`TICKET_PR_MAX_RUNS_PER_DAY`), coste (`TICKET_PR_MAX_COST_PER_DAY_USD`), a la vez (`TICKET_PR_MAX_CONCURRENT`), y el tope diario de IA de la empresa. Por ejecución: CPU, memoria, procesos, tiempo de plan y de construcción, tamaño del repositorio, ficheros cambiados y tamaño del diff (`TICKET_PR_*`).

**Seguridad.** Un contenedor efímero por fase, sin privilegios, raíz de solo lectura, sin red salvo un proxy con lista blanca (la API del modelo); **nunca ve credenciales de Git** (el código se baja y el PR se abre desde el servidor). Ficheros protegidos de fábrica: CI, `CODEOWNERS`, `.env*`, claves y certificados, `**/secrets/**`, entre otros. Quien lanza no vota su cambio en el CAB. El coste se imputa al proyecto. Las credenciales delegadas (claves de API, OAuth) no abren este módulo.

**Más detalle.** `docs/integraciones/TICKET_A_PR.md` (diseño, preparación de GitHub y GitLab, riesgos y controles, y lo que queda por verificar con Docker y Git reales).

---

## 41. Configuración: mapa de secciones

**Toda** la configuración está en **Configuración** (`/settings/<sección>`), con una sola entrada en el menú. Los módulos no tienen botón «Configurar»: si falta algo, avisan y enlazan aquí (solo a quien puede configurarlo). Solo ves las secciones de las que tienes la capacidad; pedir otra por URL lleva a `/403`. Hay un **buscador** (título, descripción y grupo, sin acentos) y, en pantalla estrecha, un desplegable agrupado. `?sub=<id>` abre una subpestaña (Ausencias, Service desk, Campos personalizados).

| Grupo | Sección (`/settings/…`) | Qué se configura | Capacidad (roles) |
|---|---|---|---|
| Empresa y marca | `setup` Puesta en marcha | Lista de pasos para dejar la empresa lista | `org.administrar` (Dirección) |
| | `general` General | Moneda, zona horaria, idioma, jornada | `org.administrar` |
| | `branding` Marca | Nombre, colores (también en los PDF); marca blanca | `org.administrar` |
| | `offices` Sedes | Oficinas | `org.administrar` |
| | `depts` Departamentos y áreas | Departamentos y áreas (también para presupuestos) | `personas.config` (Dirección, RRHH) |
| | `numbering` Numeración | Secuencias de códigos | `org.administrar` |
| | `organizations` Empresas de la plataforma | Alta y gestión de empresas | `plataforma.empresas` (solo superadmin) |
| Personas y jornada | `users` Usuarios | Altas, edición, rol personalizado (alta/baja/borrado solo Dirección) | `personas.config` |
| | `roles` Roles y permisos | Roles personalizados y sus módulos | `org.administrar` |
| | `menu-por-defecto` Menú por defecto | Orden y pestañas ocultas del menú por rol | `org.administrar` |
| | `ausencias` Ausencias | Tipos, documentos, turnos, jornadas, festivos, saldos | `ausencias.config` (Dirección, RRHH) |
| | `vacations` Vacaciones | Derecho anual | `personas.config` |
| | `horas-extra` Horas extra | Reglas y liquidación | `horas_extra.config` (Dirección, RRHH) |
| | `cuaderno` Mi cuaderno | Etiquetas, plantillas, papelera, IA, voz, acceso excepcional | `cuaderno.config` (Dirección) |
| Proyectos y trabajo | `catalogos` Catálogos | Tipos de proyecto, sectores de cliente, categorías de gasto; nombre, color y orden de los estados de proyecto y tarea | `proyectos.config` (Dirección, PM) |
| | `project-templates` Plantillas de proyecto | Plantillas | `proyectos.config` |
| | `issue-types` Tipos de tarea | Tipos de incidencia por proyecto | `proyectos.config` |
| | `project-workflows` Flujos de estado | Estados y transiciones de tareas | `proyectos.config` |
| | `custom-fields` Campos personalizados | Por proyecto y globales (globales, Dirección) | `proyectos.config` |
| | `project-permissions` Permisos de proyecto | Permisos dentro de cada proyecto | `proyectos.config` |
| | `cartera` Entrada a la cartera | Criterios de puntuación y fases | `cartera.gestionar` (Dirección, PM) |
| Service desk | `sd` Service desk | Canales, correo entrante, políticas SLA, SLA condicionales y OLA, plantillas… | `sd.config` (gestores; casi todo, solo Dirección) |
| | `sla-calendars` Calendarios de SLA | Horarios y festivos del SLA | `sd.disenar_flujos` (Dirección, PM) |
| | `sd-workflows` Diseñador de flujos | Abre `/sd/workflow-designer` | `sd.disenar_flujos` |
| | `sd-agente` Agente autónomo | Encendido, modo, umbrales, playbooks | `sd.administrar` (Dirección) |
| | `sd-autorresolucion` Autorresolución | Umbrales y cierre automático | `sd.administrar` |
| | `sd-voz` Agente de voz | Saludo, idioma, teclas | `sd.administrar` |
| | `sd-cambios-estandar` Cambios estándar | Catálogo de modelos preaprobados por el CAB | `sd.gestionar` (gestores) |
| | `cmdb-software` Software y vulnerabilidades | Fuentes de avisos, SLA de remediación, licencias | `software.config` (Dirección) |
| Finanzas | `rates` Tarifas | Tablas de tarifas y excepciones por cliente o proyecto | `tarifas.config` (Dirección, PM) |
| | `propuestas` Plantillas de propuesta | Textos con los que se genera la propuesta de una oportunidad | `comercial.gestionar` (gestores) |
| | `user-costs` Estructura de coste | Perfiles de coste y costes por país | `costes.config` (Dirección, RRHH) |
| | `proveedores` Proveedores | Plantillas de contrato, servicios, umbrales | `proveedores.config` (Dirección, PM) |
| | `clientes-internos` Clientes internos | Servicios compartidos y reparto de cargos | `interno.cargos` (Dirección) |
| Aprobaciones y políticas | `approval-workflows` Flujos de aprobación | [§36.4](#364-configuración-de-flujos-settingsapproval-workflows) | `org.administrar` |
| | `policies` Políticas y reglas | [§36.3](#363-motor-de-políticas-y-reglas-settingspolicies) | `org.administrar` |
| | `demanda` Flujos de demanda | Tipos de solicitud, flujos, plantillas | `demanda.config` (Dirección) |
| IA e idiomas | `ai-hub` Proveedores de IA | [§38.5](#385-proveedores-de-ia-ai-hub) | `org.administrar` |
| | `ai-governance` Gobierno de IA por módulo | [§38.6](#386-gobierno-de-ia-governance) | `org.administrar` |
| | `idiomas` Idiomas | Idiomas activos | `org.administrar` |
| | `traduccion` Traducción | Traducción automática | `org.administrar` |
| | `ia-asignacion` Asignación por IA | Modo, embeddings, umbrales | `ia.asignacion_config` (Dirección, RRHH) |
| | `reuniones` Asistente de reuniones | Consentimiento, retención, Teams/Zoom/Meet, RGPD | `reuniones.config` (Dirección) |
| Integraciones | `integrations` Credenciales de integraciones | Claves y secretos (incl. Slack) | `org.administrar` |
| | `esign` Firma electrónica | DocuSign / Adobe Sign | `org.administrar` |
| | `alm-fuentes` Fuentes de uso de licencias | Conexiones de uso real | `org.administrar` |
| | `m365` Microsoft 365 | Guía y estado de variables | `org.administrar` |
| | `m365-informes` Informes de Microsoft 365 | Credenciales de Graph | `org.administrar` |
| | `git` Git | Webhooks de GitHub/GitLab (solo lectura) | `proyectos.gobierno` (Dirección, PM) |
| | `jira` Jira | Integración con Jira | `org.administrar` |
| | `enterprise` Empresa: SSO, webhooks y OAuth | SSO, webhooks salientes, OAuth, integraciones Slack/Teams | `org.administrar` |
| | `webhook-log` Registro de webhooks | Webhooks de la empresa (crear, editar, probar, borrar) y sus llamadas | `org.administrar` |
| | `developer` Portal de desarrolladores | Claves y apps OAuth | `integraciones.desarrollo` (Dirección, PM) |
| | `mcp` Agentes de código (MCP) | [§39](#39-mcp-agentes-de-código-externos) | `mcp.usar` (todos; ajustes, Dirección) |
| | `ticket-a-pr` Del ticket al PR | [§40](#40-del-ticket-al-pr) | `ticket_pr.config` (Dirección) |
| | `import` Importar datos | Lanzador de la importación desde Excel (6 tipos) e historial | `integraciones.desarrollo` |
| Seguridad y GRC | `seguridad-cuentas` Seguridad de cuentas | Contraseñas, bloqueo, MFA, sesiones, campañas de recertificación | `seguridad.administrar` (Dirección) |
| | `recertificacion` Recertificación de accesos | Lo que revisa cada responsable | `seguridad.recertificar` (gestores) |
| | `mfa` Mi verificación en dos pasos | Tu MFA | cualquiera |
| | `grc` GRC y segregación de funciones | Matriz GRC y reglas SoD | `org.administrar` |
| | `chat-admin` Administración del chat | Moderación, retención y webhooks | `org.administrar` |
| Portal de clientes | `public-forms` Formularios públicos | Formularios sin login | `portal.formularios` (Dirección, PM) |
| | `portal-translations` Traducciones del portal | Revisión de textos del portal | `org.administrar` |
| Alertas y métricas | `alert-config` Alertas · `metrics` Métricas | Umbral, gravedad y activación de cada alerta | `org.administrar` |
| Sistema | `runtime-flags` Config. dinámica · `log-level` Nivel de log · `system-state` Estado del sistema | Ajustes en vivo por grupo (incluidos Semáforos), registro y estado | `org.administrar` |

**Rutas antiguas.** `/organizations`, `/project-templates`, `/issue-types`, `/custom-fields`, `/project-permissions`, `/sla-calendars`, `/rate-cards`, `/user-costs`, `/ai-hub`, `/governance`, `/m365`, `/jira-integration`, `/enterprise`, `/webhook-log`, `/developer`, `/import`, `/mfa`, `/grc` y `/public-forms` redirigen a su sección. `/settings?tab=<id>` también.

**Configuración que no está aquí, a propósito.** El portal de cada cliente (ficha del cliente → Portal → Configuración), los conectores ETL de la Plataforma de datos y la bandeja de aprobaciones. Las notificaciones personales se ven en la Bandeja de entrada (`/notifications` redirige a ella); no hay pantalla de preferencias de notificación por persona.

**Más detalle.** `docs/CONFIGURACION.md` (criterio, redirecciones y menú lateral personalizable) y `docs/REFERENCIA_DE_AJUSTES.md` (todos los ajustes).

---

---

# Común

---

## 42. Roles y capacidades

### 42.1 Roles base

Cada persona tiene **un rol base** (`users.role`). Las etiquetas son las que se ven en la pantalla.

| Rol (`users.role`) | Etiqueta | Para quién |
|---|---|---|
| `admin` | Dirección | Administra la empresa; ve costes |
| `pm` | Project Manager | Gestiona proyectos, clientes y finanzas |
| `team_lead` | Team Lead | Responsable de un equipo |
| `hr` | RRHH | Personas, ausencias, costes de personal |
| `employee` | Empleado | Sus tareas, horas, gastos y ausencias |
| `subcontractor` | Externo | Persona de un proveedor: trabaja como un interno, solo sobre lo suyo |

Además:

- **Superadmin de plataforma** (`users.is_superadmin`): dueño de la instalación; tiene todas las capacidades, incluida gestionar empresas (`plataforma.empresas`), que nadie más tiene.
- **Usuario del portal de clientes**: no es un usuario interno. Tiene su propio acceso en `/portal` y lo da de alta el equipo desde la ficha del cliente (ver [§29](MANUAL_FUNCIONAL.md#29-portal-de-clientes)).
- **Contacto del portal del proveedor**: un externo marcado como contacto de su proveedor (`proveedores.portal`), ver [§30](MANUAL_FUNCIONAL.md#30-proveedores-y-portal-de-proveedores).

Grupos que se repiten abajo: **internos** = Dirección, PM, Team Lead, RRHH y Empleado; **gestores** = Dirección, PM, Team Lead y RRHH; **todos** = internos y Externo.

### 42.2 Qué es una capacidad

Una **capacidad** es un permiso con nombre (`proyectos.ver`, `gastos.gestionar`, `sd.config`…) con los roles base que la tienen por defecto. Hay 192, en `app/core/capacidades.py`. La misma capacidad decide a la vez la ruta de la pantalla, la entrada del menú, los botones y la guarda de la API: **lo que se ve no da 403**.

**Cómo se asignan.** No se reparten una a una: salen del **rol base** de la persona. Para restringir a alguien, Dirección crea un **rol personalizado** en Configuración › **Roles y permisos** (marca qué módulos abre) y se lo asigna en Configuración › **Usuarios** → Editar → *Rol personalizado*. Un rol personalizado **solo quita**: un módulo cerrado hace desaparecer sus pantallas y sus capacidades y la API responde 403; nunca da algo que el rol base no tenga. A Dirección y al superadmin no se les cierra ningún módulo. Los módulos que se pueden cerrar: panel, proyectos, tareas, imputaciones, partes, recursos, capacidad, rentabilidad, pipeline, contratos, riesgos, cambios, entregables, competencias, ausencias, informes, alertas, exportaciones y configuración.

Ocultar una pestaña con «Personalizar menú» no quita permisos: la ruta se sigue abriendo por URL.

### 42.3 Qué puede hacer cada rol por defecto

Capacidades principales por área (D = Dirección, PM, TL = Team Lead, RRHH, E = Empleado, X = Externo).

| Área | Capacidad | D | PM | TL | RRHH | E | X |
|---|---|---|---|---|---|---|---|
| Plataforma | `org.administrar` administrar la empresa | ✔ | | | | | |
| | `seguridad.administrar` políticas de cuenta | ✔ | | | | | |
| | `seguridad.recertificar` revisar accesos de mi equipo | ✔ | ✔ | ✔ | ✔ | | |
| Trabajo diario | `colaboracion.ver` chat, calendario, documentos, wiki, aprobaciones, informes | ✔ | ✔ | ✔ | ✔ | ✔ | |
| | `tareas.editar` editar tareas | ✔ | ✔ | ✔ | | ✔ | |
| | `tareas.crear` crear tareas | ✔ | ✔ | ✔ | | | |
| | `gastos.ver` mis gastos | ✔ | ✔ | ✔ | ✔ | ✔ | |
| | `gastos.gestionar` gastos del equipo | ✔ | ✔ | | ✔ | | |
| | `partes.equipo` partes del equipo | ✔ | ✔ | | ✔ | | |
| | `cuaderno.usar` Mi cuaderno | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| Proyectos | `proyectos.ver` proyectos (cada uno los suyos) | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| | `proyectos.trabajo` sprints, RACI, Gantt, épicas, UAT | ✔ | ✔ | ✔ | ✔ | ✔ | |
| | `proyectos.panel` salud del portfolio | ✔ | ✔ | ✔ | | | |
| | `proyectos.gestionar` gestionar proyectos y EVM | ✔ | ✔ | | | | |
| | `proyectos.gobierno` riesgos, cambios, entregables, Git, firma | ✔ | ✔ | | | | |
| Personas | `equipo.ver` capacidad del equipo | ✔ | ✔ | ✔ | ✔ | | |
| | `recursos.ver` recursos, organigrama, OKR, evaluaciones | ✔ | ✔ | | ✔ | | |
| | `costes.ver` costes y tarifas de personas | ✔ | | | ✔ | | |
| | `ausencias.gestionar` ausencias del equipo | ✔ | ✔ | ✔ | ✔ | | |
| Clientes y finanzas | `finanzas.ver` clientes, pipeline, facturas, rentabilidad, presupuestos | ✔ | ✔ | | | | |
| | `proveedores.ver` proveedores | ✔ | ✔ | ✔ | ✔ | | |
| | `proveedores.portal` portal del proveedor | | | | | | ✔ |
| | `interno.portal` portal interno (Mi departamento) | ✔ | ✔ | ✔ | ✔ | ✔ | |
| Soporte | `sd.ver` service desk (el externo, sus tickets) | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| | `sd.completo` service desk completo | ✔ | ✔ | ✔ | ✔ | ✔ | |
| | `sd.gestionar` colas, escalados, guardias | ✔ | ✔ | ✔ | ✔ | | |
| | `sd.administrar` canales, SLA, agente | ✔ | | | | | |
| | `cmdb.ver` CMDB · `alm.ver` licencias y activos | ✔ | ✔ | | | | |
| Análisis | `analitica.ver` panel ejecutivo, explorador, predicciones, EVM | ✔ | ✔ | | | | |
| | `alertas.ver` alertas · `exportar.ver` exportación | ✔ | ✔ | | ✔ | | |
| | `datos.plataforma` plataforma y gobierno de datos | ✔ | | | | | |
| IA | `ia.ver` NexusAgent, Oracle, automatizaciones | ✔ | ✔ | | | | |
| | `ia.asignacion` asignación por IA | ✔ | ✔ | | ✔ | | |
| | `mcp.usar` agentes de código | ✔ | ✔ | ✔ | ✔ | ✔ | ✔ |
| | `ticket_pr.lanzar` del ticket al PR | ✔ | ✔ | ✔ | | | |
| Gobierno | `gobierno.administrar` GRC, políticas, gobierno de IA, retención | ✔ | | | | | |

Las secciones de Configuración y su capacidad están en [§41](MANUAL_FUNCIONAL.md#41-configuración-mapa-de-secciones).

**Catálogo completo.** Las 192 capacidades, con sus roles, en `app/core/capacidades.py`; la persona recibe las suyas al entrar (`/auth/me`) y `GET /auth/capacidades` devuelve el catálogo. Qué capacidad guarda cada ruta de la API: `docs/seguridad/guardas_por_capacidad.md`.

**Matriz de permisos.** La declaración ruta → capacidad del frontend está en un único sitio (`frontend/src/permisos/navegacion.ts`), que leen las rutas, el menú y la página de inicio. Dos pruebas la vigilan: `tests/test_capacidades.py` (quien tiene la capacidad no recibe 403 en su pantalla y, en las estrictas, quien no la tiene sí) y `frontend/src/__tests__/matrizDePermisos.test.tsx` (el catálogo del frontend es igual al del backend y menú y rutas salen de la misma declaración).

**Página de inicio tras entrar.** Salud del portfolio para quien la ve (Dirección, PM, Team Lead); capacidad del equipo para RRHH; Mi día para el resto.

---

## 43. Glosario

| Término | Qué significa en contecflow |
|---|---|
| **ABAC** | Control de acceso por atributos: políticas que deciden por atributos de la persona y del recurso, además del rol. |
| **ALM** | Gestión del ciclo de vida de activos: licencias, equipos, contratos de proveedor y altas y bajas ([§26](MANUAL_FUNCIONAL.md#26-licencias-y-activos-alm)). |
| **Bloqueo legal** | Marca que impide borrar o suprimir datos afectados por un litigio o requerimiento, por encima de la retención. |
| **CAB** | Comité de cambios: aprueba los cambios ITSM normales antes de ejecutarlos. |
| **Capacidad** | (1) Permiso con nombre de la matriz de permisos ([§42](#42-roles-y-capacidades)). (2) Horas disponibles de una persona o equipo en planificación. |
| **Chargeback / showback** | Repercutir (chargeback) o solo mostrar (showback) el coste de los servicios a las unidades internas ([§28](MANUAL_FUNCIONAL.md#28-clientes-internos)). |
| **CI / CMDB** | Elemento de configuración (servidor, aplicación, servicio…) y la base de datos que los guarda con sus relaciones ([§25](MANUAL_FUNCIONAL.md#25-cmdb-software-y-vulnerabilidades)). |
| **Empresa / organización** | El inquilino: cada empresa ve solo sus datos. En la interfaz se dice «empresa»; en el código, `organization`. |
| **EVM** | Gestión del valor ganado: BAC, PV, EV, AC, CPI, SPI, EAC ([§33.6](MANUAL_FUNCIONAL.md#336-evm-cartera-burnup-flujo-acumulado-y-riesgo)). |
| **Externo** | Persona de un proveedor con rol `subcontractor`: trabaja como un interno sobre lo suyo. |
| **ITSM** | Gestión de servicios de TI: incidencias, peticiones, problemas y cambios ([§24](MANUAL_FUNCIONAL.md#24-service-desk)). |
| **KEDB** | Base de errores conocidos: problemas con su causa y solución temporal. |
| **MCP** | Model Context Protocol: protocolo con el que un agente de IA externo usa herramientas de contecflow ([§39](MANUAL_FUNCIONAL.md#39-mcp-agentes-de-código-externos)). |
| **OKR** | Objetivos y resultados clave. |
| **OLA** | Acuerdo de nivel operativo entre equipos internos que soporta un SLA. |
| **Portal** | Acceso externo: el portal de clientes (`/portal`), el del proveedor (`/supplier-portal`) y el interno (Mi departamento). |
| **PSA** | Professional Services Automation: proyectos, horas, recursos, facturación y rentabilidad en una herramienta. |
| **RACI** | Matriz de quién es Responsable, Aprobador, Consultado e Informado. |
| **RFC** | Solicitud de cambio. |
| **RLS** | Row Level Security: filtro por empresa en la propia base de datos PostgreSQL, además del de la aplicación. |
| **Rol personalizado** | Rol que restringe módulos sobre el rol base; nunca añade permisos. |
| **SBOM** | Lista de componentes de un software, para cruzarla con vulnerabilidades. |
| **SLA** | Acuerdo de nivel de servicio: tiempos de respuesta y resolución comprometidos con el cliente. |
| **SoD** | Segregación de funciones: nadie aprueba lo suyo, y la matriz GRC impide combinaciones de permisos incompatibles. |
| **Superadmin** | Dueño de la plataforma; gestiona empresas. |
| **UC** | Contrato de soporte con un proveedor que sostiene un SLA (underpinning contract). |
| **Umbral de semáforo** | Corte de aviso y crítico de una métrica, por empresa ([§33.9](MANUAL_FUNCIONAL.md#339-umbrales-de-semáforo)). |

---

## 44. Preguntas frecuentes

**No veo un módulo en el menú.** Puede ser: (1) tu rol no tiene su capacidad ([§42](#42-roles-y-capacidades)); (2) tu rol personalizado cierra ese módulo; (3) lo ocultaste: pulsa **Personalizar menú** al pie del menú y **Restablecer**; (4) es un módulo de IA apagado en Gobierno de IA. Pregunta a Dirección.

**¿Cómo cambio el idioma?** Pulsa tu nombre al pie del menú → pestaña **Idioma**: español, inglés o chino. El portal de clientes admite más idiomas. Ver [§17](MANUAL_FUNCIONAL.md#17-primeros-pasos-entrar-navegar-menú-e-idiomas).

**He olvidado mi contraseña.** En la pantalla de entrada, **¿Olvidaste tu contraseña?**: recibirás un enlace por correo que abre `/reset-password`. Las reglas de la contraseña las fija Dirección en Seguridad de cuentas.

**¿Cómo cambio mi contraseña o activo la verificación en dos pasos?** Perfil → **Seguridad**, y Configuración › **Mi verificación en dos pasos** (`/settings/mfa`).

**¿Cómo cambio de empresa?** Si perteneces a varias y la instalación entra con correo y selector, aparece **Cambiar de empresa** en la cabecera. Al cambiar, la página se recarga con una sesión nueva. En instalaciones por subdominio o código de empresa, la empresa la fija el acceso.

**¿Cómo doy acceso al portal a un cliente?** **Clientes** → ficha del cliente → **Portal** → **Accesos**: nombre, correo, contraseña y proyectos. La contraseña se ve una sola vez. Ver [§29](MANUAL_FUNCIONAL.md#29-portal-de-clientes).

**¿Por qué no puedo aprobar mi propio gasto?** Por segregación de funciones: nadie aprueba ni reembolsa lo suyo, sea cual sea el flujo. Lo decide otro responsable o tu delegado.

**Al aprobar un gasto me sale un error 409.** O una política le añadió niveles (se decide en la **bandeja de Aprobaciones**), o el presupuesto no tiene disponible y la empresa bloquea ([§32.7](MANUAL_FUNCIONAL.md#327-presupuestos-budgets)).

**Me voy de vacaciones, ¿quién aprueba lo mío?** En la bandeja de Aprobaciones, **Fuera de la oficina**: elige un delegado y las fechas ([§36.1](MANUAL_FUNCIONAL.md#361-bandeja-de-aprobaciones-approvals)).

**¿Puedo aprobar desde el correo?** Sí: el correo trae un enlace válido 72 horas que abre una página con el resumen y los botones de aprobar y rechazar.

**¿Dónde configuro el SLA?** Configuración › **Service desk** → **Políticas SLA** y **SLA condicionales y OLA**; los horarios y festivos, en **Calendarios de SLA**. Ver [§24](MANUAL_FUNCIONAL.md#24-service-desk).

**La IA no responde o da 429.** Causas: no hay proveedor configurado; la empresa llegó a su **tope de gasto diario** de IA (`AI_DAILY_BUDGET_USD`; se reinicia a las 00:00 UTC); el módulo está apagado o pasó su límite diario en Gobierno de IA. Dirección lo ve en Proveedores de IA (gasto de hoy) y en Gobierno de IA ([§38](MANUAL_FUNCIONAL.md#38-inteligencia-artificial)).

**¿Cómo exporto a Excel?** El botón **Exportar Excel** de la cabecera descarga lo que se ve en la lista. Para datos completos: **Exportación de datos** (`/exports`), el CSV del **Constructor de informes** o la exportación del propio módulo ([§33.7](MANUAL_FUNCIONAL.md#337-exportación-de-datos-y-exportar-excel)).

**¿Cómo creo una factura desde las horas?** Facturación → **Nueva factura** → **Generar líneas** ([§32.2](MANUAL_FUNCIONAL.md#322-facturación-invoices)). Solo entran horas facturables, aprobadas y sin facturar.

**Me equivoqué en una factura emitida.** No se edita: **Anúlala** y crea otra. Sus horas vuelven a estar libres.

**¿Por qué el agente no hizo el cambio que le pedí?** Sin «Permitir que cree o cambie datos», las escrituras quedan pendientes de aprobación en NexusAgent ([§38.3](MANUAL_FUNCIONAL.md#383-nexusagent-el-agente-con-aprobación-humana)).

**¿Cómo automatizo un aviso?** Automatizaciones → **Nueva regla**, elige disparador y acción, y pulsa **Probar** antes de activarla ([§35](MANUAL_FUNCIONAL.md#35-automatizaciones)).

**(Administración) ¿Cómo restrinjo lo que ve un grupo de personas?** Crea un rol personalizado en Roles y permisos, cierra los módulos y asígnalo en Usuarios ([§42.2](#422-qué-es-una-capacidad)).

**(Administración) ¿Cómo cambio el menú que ve cada rol?** Configuración › **Menú por defecto**: orden de categorías y pestañas ocultas por rol. Cada persona puede personalizar el suyo después.

**(Administración) ¿Dónde cambio un umbral de semáforo?** Config. dinámica › **Semáforos** ([§33.9](MANUAL_FUNCIONAL.md#339-umbrales-de-semáforo)).

**(Administración) ¿Cómo conecto Claude Code u OpenCode?** Enciende el servidor en Configuración › **Agentes de código (MCP)**; cada persona genera su credencial allí ([§39](MANUAL_FUNCIONAL.md#39-mcp-agentes-de-código-externos)).

**(Administración) Una sección de Configuración da /403.** No tienes su capacidad o tu ruta está bloqueada por un rol personalizado. Las secciones que darían 403 no aparecen en la lista.

**(Administración) ¿Dónde está la lista completa de ajustes?** En `docs/REFERENCIA_DE_AJUSTES.md`; en pantalla, Configuración › **Config. dinámica**.

---

