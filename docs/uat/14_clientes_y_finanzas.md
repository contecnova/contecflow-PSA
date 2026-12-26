# UAT · Clientes y finanzas (área CLI)

**Alcance.** Grupo «Clientes y finanzas» del menú lateral: resumen financiero, clientes y su ficha (contactos, proyectos, contratos, documentos, licencias, facturas, tickets, portal), gestión interna del portal de clientes, alertas, formación y autoservicio del portal, pipeline comercial, contratos y órdenes de trabajo, facturas y cobros, facturación por hitos, rentabilidad, reconocimiento de ingresos, presupuestos y divisas, subcontratistas, clientes internos, escenarios what-if y NPS y salud del cliente. Incluye el cierre de periodos (Configuración › Finanzas › Cierre de periodos y «Cerrar período» de ingresos) y la numeración correlativa de facturas, oportunidades y contratos.

**Roles y accesos.** Las pantallas de finanzas (resumen, clientes, pipeline, contratos, facturas, hitos, rentabilidad, ingresos, presupuestos, escenarios, NPS y gestión del portal) las ven solo dirección (admin) y Project Manager (ana.torres, carlos.ruiz). Team Lead, RRHH, empleados y externos no ven la entrada en el menú y, si escriben la dirección, ven «Acceso denegado — No tienes permiso para acceder a esta ruta.». Subcontratistas lo ven los gestores (admin, pm, team_lead, hr); clientes internos, admin y pm; alertas del portal, admin, pm y team_lead; formación del portal, admin y rrhh; autoservicio del portal, los gestores. Usuarios de la demo: admin (superadmin), ana.torres y carlos.ruiz (pm), luis.vega, marta.gil, sara.lope, diego.mora, elena.pardo (employee), rrhh@example.com (hr).

**Convenciones comunes.** «Auditoría» = Ajustes › Auditoría: debe existir la entrada con la acción, el recurso por su nombre o código y el usuario, sin identificadores técnicos. Ningún caso debe mostrar UUID, ids ni nombres técnicos en pantalla; si aparecen, el caso es KO. Los importes salen en la moneda de la empresa con el formato del idioma activo.

## Resumen

| Pantalla | Casos |
|---|---|
| Resumen financiero (/finance-dashboard) | UAT-CLI-001 a UAT-CLI-008 |
| Clientes (/clients) | UAT-CLI-009 a UAT-CLI-031, UAT-CLI-156 a UAT-CLI-157 |
| Portal de clientes, gestión interna (/client-portal) | UAT-CLI-032 a UAT-CLI-036 |
| Alertas del portal (/portal-alertas) | UAT-CLI-037 a UAT-CLI-043 |
| Formación del portal (/formacion-portal) | UAT-CLI-044 a UAT-CLI-049 |
| Autoservicio del portal (/portal-autoservicio) | UAT-CLI-050 a UAT-CLI-054 |
| Pipeline comercial (/pipeline) | UAT-CLI-055 a UAT-CLI-065 |
| Contratos (/contracts) | UAT-CLI-066 a UAT-CLI-072 |
| Facturas (/invoices) | UAT-CLI-073 a UAT-CLI-086 |
| Facturación por hitos (/milestone-billing) | UAT-CLI-087 a UAT-CLI-091 |
| Rentabilidad (/profitability) | UAT-CLI-092 a UAT-CLI-096 |
| Reconocimiento de ingresos (/revenue) | UAT-CLI-097 a UAT-CLI-102 |
| Cierre de periodos (Configuración › Finanzas › Cierre de periodos) | UAT-CLI-103 a UAT-CLI-105 |
| Presupuestos y divisas (/budgets) | UAT-CLI-106 a UAT-CLI-113 |
| Subcontratistas (/subcontractors) | UAT-CLI-114 a UAT-CLI-118 |
| Clientes internos (/internal-clients) | UAT-CLI-119 a UAT-CLI-126 |
| Escenarios what-if (/scenarios) | UAT-CLI-127 a UAT-CLI-129 |
| NPS y salud del cliente (/nps) | UAT-CLI-130 a UAT-CLI-133 |
| Idioma y rendimiento del grupo | UAT-CLI-134 a UAT-CLI-135 |
| Todo se abre, se edita y se enlaza | UAT-CLI-136 a UAT-CLI-147 |
| Paneles al instante y cifras al día | UAT-CLI-148 |
| Facturas rectificativas | UAT-CLI-149 a 152 |
| Facturas recurrentes (/invoices?tab=recurrentes) | UAT-CLI-153 a 155 |
| Cuándo se calcularon las cifras (/budgets, /profitability) | UAT-CLI-158 |

Total de casos: 151.

## Resumen financiero (/finance-dashboard)

### UAT-CLI-001 · Ver el panel financiero con los datos de la demo
- **Ruta:** `/finance-dashboard` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** demo cargada, con facturas, oportunidades y proyectos.
- **Pasos:**
  1. Abrir «Resumen financiero» en el grupo «Clientes y finanzas» del menú.
  2. Mirar el título «Panel financiero» y la fila de cifras.
  3. Mirar las tarjetas «Principales clientes por ingresos», «Pipeline por etapa» y «Rentabilidad por proyecto».
- **Esperado:**
  - Aparecen las cifras «Ingresos», «Costes», «Margen bruto» (con «% de margen»), «Clientes activos», «Pipeline» (con las oportunidades abiertas) y «Facturas pendientes» (con las vencidas si las hay).
  - Aparecen los indicadores «Margen bruto», «Cobrado vs facturado» y «Pipeline / ingresos» con su frase («Rentabilidad excelente», «Rentabilidad aceptable» o «Margen bajo — revisar costes» según el margen). «Cobrado vs facturado» es lo cobrado sobre lo emitido, entre 0 y 100 %, y sale en ámbar si hay facturas vencidas.
  - Con la pantalla quieta un minuto, en la pestaña de red del navegador no se repiten las peticiones en bucle.
  - La tabla de proyectos muestra las columnas «Proyecto», «Ingresos», «Costes», «Margen» y «%». Ninguna cifra muestra «NaN» ni identificadores.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-002 · Cambiar el periodo del panel
- **Ruta:** `/finance-dashboard` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** panel abierto.
- **Pasos:**
  1. En la franja «Periodo» elegir otro periodo (por ejemplo el año anterior).
  2. Esperar a que se recarguen las cifras.
  3. Volver al periodo inicial.
- **Esperado:**
  - Las cifras de ingresos, costes y margen cambian al cambiar el periodo y vuelven a sus valores al restaurarlo.
  - El selector no ofrece granularidad (solo periodo).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-003 · Costes por persona y margen real
- **Ruta:** `/finance-dashboard` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** el resumen de costes devuelve datos.
- **Pasos:**
  1. Localizar las tarjetas «Coste/hora medio», «Sin estructura de coste» y «Margen real estimado».
- **Esperado:**
  - «Coste/hora medio» indica «N de M personas»; «Sin estructura de coste» dice «Margen real incompleto» si hay personas sin coste y «Margen real fiable» si no hay ninguna; «Margen real estimado» dice «Se actualiza con el coste real al imputar».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-004 · Panel financiero sin datos
- **Ruta:** `/finance-dashboard` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** empresa nueva sin clientes, pipeline ni proyectos con ingresos.
- **Pasos:**
  1. Abrir «Resumen financiero».
- **Esperado:**
  - «Sin datos de ingresos por cliente» (con «Asocia proyectos e ingresos a clientes para ver esta métrica»), «Sin oportunidades en pipeline» y «Sin tipos de cambio» (con «Añade tasas de conversión para gestionar proyectos multi-divisa»).
  - No hay errores en pantalla ni cifras rotas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-005 · Alta de un tipo de cambio desde el panel
- **Ruta:** `/finance-dashboard` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** panel abierto.
- **Pasos:**
  1. En la tarjeta «Tipos de cambio» pulsar «Añadir».
  2. Escribir «De» = EUR, «A» = USD y «Tasa» = 1.0850.
  3. Pulsar «Guardar».
- **Esperado:**
  - La tasa aparece en la tabla de tipos de cambio; el botón pasa a «Cerrar» mientras el formulario está abierto.
  - «Guardar» permanece deshabilitado mientras falte alguno de los tres campos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-006 · Error al guardar un tipo de cambio
- **Ruta:** `/finance-dashboard` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** formulario de tipo de cambio abierto.
- **Pasos:**
  1. Escribir una moneda no válida (por ejemplo «XX») o una tasa 0 y pulsar «Guardar».
- **Esperado:**
  - Aparece el aviso «Error al guardar tipo de cambio» (o el motivo del servidor) y la tabla no cambia.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-007 · Auditoría del tipo de cambio
- **Ruta:** `/finance-dashboard` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** caso de alta de tasa hecho.
- **Pasos:**
  1. Abrir Ajustes › Auditoría y buscar la última entrada.
- **Esperado:**
  - Hay una entrada con la acción sobre el tipo de cambio y el usuario que la hizo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-008 · Acceso denegado al panel financiero
- **Ruta:** `/finance-dashboard` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** sesión iniciada como luis.vega.
- **Pasos:**
  1. Comprobar que «Clientes y finanzas» no ofrece «Resumen financiero».
  2. Escribir `/finance-dashboard` en la barra de direcciones.
- **Esperado:**
  - Aparece «Acceso denegado — No tienes permiso para acceder a esta ruta.» con los botones «Ir al inicio» e «Ir a imputaciones». Lo mismo ocurre con un team_lead, con rrhh@example.com y con un externo.
- **Resultado:** ☐ OK ☐ KO — notas:

## Clientes (/clients)

### UAT-CLI-009 · Lista de clientes en tarjetas y en lista
- **Ruta:** `/clients` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** demo cargada.
- **Pasos:**
  1. Abrir «Clients / CRM» (Clientes).
  2. Alternar entre las vistas «Tarjetas» y «Lista».
- **Esperado:**
  - El título es «Clientes» con el subtítulo «Gestión de cuentas de cliente, contactos y actividad comercial».
  - Cada tarjeta muestra nombre, contacto principal, teléfono y los contadores de proyectos, tickets, facturas y usuarios del portal. La lista tiene las columnas «Cliente», «Proy», «SD» y las demás, ordenables.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-010 · Buscar un cliente por nombre o código
- **Ruta:** `/clients` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** lista visible.
- **Pasos:**
  1. Escribir parte de un nombre en «Buscar cliente por nombre o código».
  2. Borrar el texto.
- **Esperado:**
  - La lista se reduce a los clientes que coinciden y vuelve completa al borrar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-011 · Filtrar por tipo y estado, y ordenar
- **Ruta:** `/clients` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** hay clientes externos e internos.
- **Pasos:**
  1. En «Filtrar por tipo de cliente» elegir «Externos» y luego «Internos»; volver a «Externos e internos».
  2. En «Filtrar por estado» elegir un estado concreto y luego «Todos los estados».
  3. En «Ordenar por» elegir «A-Z», «Proyectos», «Tickets» y «Estado».
- **Esperado:**
  - Los internos llevan la etiqueta «Unidad interna». El filtro y el orden se aplican a la lista en cada paso.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-012 · Lista de clientes sin resultados
- **Ruta:** `/clients` · **Rol:** pm · **Tipo:** negativo
- **Precondición:** lista visible.
- **Pasos:**
  1. Buscar un texto que no exista («zzzz»).
- **Esperado:**
  - Aparece el estado vacío «Sin clientes» con «Crea el primer cliente para empezar» y el botón «Nuevo cliente».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-013 · Crear un cliente externo
- **Ruta:** `/clients` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Pulsar «Nuevo cliente».
  2. Rellenar «Nombre *» = «Cliente UAT 1», «Nombre corto», «CIF / NIF / VAT», «Sector», «Teléfono de la empresa», «Email de la empresa», «Website», «Estado», «Dirección», «Ciudad» y «País».
  3. Rellenar el contacto principal («Nombre del contacto», «Cargo», «Email del contacto», «Teléfono del contacto»).
  4. Pulsar «Crear cliente».
- **Esperado:**
  - Aparece el aviso «Cliente creado correctamente» y el cliente sale en la lista con su código correlativo (mayor que el último, sin repetir).
  - En su ficha aparece el contacto como «Contacto principal».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-014 · Validación al crear un cliente
- **Ruta:** `/clients` · **Rol:** pm · **Tipo:** negativo
- **Precondición:** modal «Nuevo cliente» abierto.
- **Pasos:**
  1. Dejar «Nombre *» vacío, escribir en «Email de la empresa» el texto «abc» y pulsar «Crear cliente».
  2. Escribir un nombre de más de 255 caracteres.
- **Esperado:**
  - Salen «El nombre es obligatorio», «Email inválido» y «Máximo 255 caracteres»; no se crea nada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-015 · Crear una unidad interna desde Clientes
- **Ruta:** `/clients` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. En «Nuevo cliente» cambiar «Tipo» a «Interno (unidad de la empresa)».
  2. Comprobar que el título pasa a «Nueva unidad interna» y aparecen «Subtipo», «Estructura interna» (Departamento, Área, Centro de coste, Empresa del grupo, Responsable de negocio) y «Finanzas internas» (Modo financiero, Método de coste, Margen de transferencia (%), Cuenta ERP).
  3. Elegir Modo financiero «Chargeback (cargo interno)» y observar el texto de ayuda de «Cuenta ERP».
  4. Rellenar el nombre y pulsar «Crear unidad».
- **Esperado:**
  - La unidad se crea con la etiqueta «Unidad interna»; «Cuenta ERP» indica «Obligatoria para exportar los cargos de chargeback». Con método «Tarifa interna» aparece «Tabla de tarifas interna».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-016 · Auditoría de la creación de un cliente
- **Ruta:** `/clients` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** cliente de los casos anteriores creado.
- **Pasos:**
  1. Abrir Ajustes › Auditoría y buscar la creación del cliente.
- **Esperado:**
  - Existe la entrada de creación con el nombre del cliente y el usuario que lo creó.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-017 · Ficha del cliente: cabecera y contacto principal
- **Ruta:** `/clients` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** lista visible.
- **Pasos:**
  1. Sin abrir ninguno, leer el mensaje «Selecciona un cliente para ver su perfil completo».
  2. Abrir un cliente de la lista.
  3. Mirar la cabecera, el bloque «Contacto principal» y los chips de resumen.
- **Esperado:**
  - Se ven teléfono, email, website y dirección de la empresa, el responsable, el contacto principal con su email y teléfono (o «Sin contacto principal») y chips como «N proyectos», «N contratos», «N licencias» y «N usuarios portal».
  - Las pestañas son «Contactos», «Proyectos», «Contratos», «Documentos», «Licencias», «Facturas» (o «Coste y presupuesto» si es interno), «Tickets SD» y «Portal».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-018 · Editar un cliente
- **Ruta:** `/clients` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ficha abierta.
- **Pasos:**
  1. Pulsar «Editar», cambiar «Ciudad» y «Notas».
  2. Pulsar «Guardar cambios».
  3. Repetir y pulsar «Cancelar» sin guardar.
- **Esperado:**
  - «Cliente actualizado correctamente»; la ficha muestra el cambio. Con «Cancelar» no se guarda nada. En auditoría queda la entrada de modificación.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-019 · Editar el contacto principal
- **Ruta:** `/clients` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** el cliente tiene contacto principal.
- **Pasos:**
  1. En «Contacto principal» pulsar «Editar contacto».
  2. Cambiar «Cargo» y «Teléfono del contacto»; observar que «Rol» está bloqueado con «El contacto principal mantiene el rol Principal.».
  3. Pulsar «Guardar».
- **Esperado:**
  - «Contacto actualizado» y los datos nuevos en la ficha. Un email inválido muestra el error de validación y no guarda.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-020 · Pestaña Contactos: añadir, marcar principal y desactivar
- **Ruta:** `/clients` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** pestaña «Contactos» abierta.
- **Pasos:**
  1. Pulsar «+ Añadir contacto», escribir «Nombre completo» y los demás campos, elegir «Rol» y pulsar «Añadir» (con el nombre vacío el botón está deshabilitado).
  2. En otro contacto pulsar «Marcar como principal».
  3. Pulsar «Desactivar contacto» en un contacto y confirmar.
- **Esperado:**
  - El contacto nuevo aparece en la lista; el marcado pasa a ser el contacto principal y se avisa «<nombre> es ahora el contacto principal»; al desactivar sale «Contacto desactivado».
  - Un cliente sin contactos muestra «Sin contactos» con «Añade un contacto principal para este cliente».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-021 · Dar acceso al portal a un contacto
- **Ruta:** `/clients` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** contacto con email y sin acceso al portal.
- **Pasos:**
  1. En el contacto pulsar el botón de acceso al portal; se abre «Acceso al portal: <nombre>».
  2. Dejar «Invitar por correo al titular para que elija su contraseña (recomendado)» y pulsar el botón de crear el acceso.
  3. Repetir con otro contacto eligiendo «Ponerla a mano», escribir una contraseña que cumpla la política y marcar «Obligar a cambiarla en el primer acceso».
- **Esperado:**
  - Con invitación se informa de que se ha enviado un enlace de un solo uso y de que «Nadie del equipo conoce su contraseña»; si el correo no sale, un aviso lo dice y remite a «Reenviar acceso».
  - El contacto pasa a mostrar la marca «Portal». La contraseña manual no aparece en pantalla en claro ni en auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-022 · Pestaña Proyectos del cliente: vincular y desvincular
- **Ruta:** `/clients` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** hay un proyecto sin cliente.
- **Pasos:**
  1. Abrir «Proyectos» y vincular un proyecto disponible.
  2. Pulsar «Desvincular» y confirmar «¿Desvincular «<nombre>» de este cliente?».
- **Esperado:**
  - El proyecto aparece con su código, nombre, estado (Activo, Planificación, En espera, Completado, Cancelado) y fechas («en curso» si no tiene fin); tras desvincular desaparece. Sin proyectos: «Sin proyectos vinculados — Vincula el primer proyecto a este cliente». Si no quedan libres: «No hay proyectos disponibles sin cliente asignado.».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-023 · Pestañas Contratos y Licencias del cliente
- **Ruta:** `/clients` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** existen un contrato y una licencia sin vincular.
- **Pasos:**
  1. En «Contratos» pulsar «Vincular contrato», elegir el contrato y pulsar «Vincular» (deshabilitado sin elegir).
  2. En «Licencias» pulsar «Vincular licencia», elegir licencia, escribir «Notas (opcional)» y pulsar «Vincular».
  3. Desvincular cada uno y confirmar.
- **Esperado:**
  - Se vinculan y desvinculan sin errores. Estados vacíos: «Sin contratos vinculados» y «Sin licencias vinculadas».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-024 · Pestaña Facturas del cliente
- **Ruta:** `/clients` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** un cliente con facturas y otro sin ninguna.
- **Pasos:**
  1. Abrir «Facturas» en el primero y en el segundo.
- **Esperado:**
  - Se ven las columnas «Nº», «Proyecto», «Emisión», «Vencimiento», «Importe» y «Estado» (pagada, vencida, enviada). El segundo muestra «Sin facturas — Aquí aparecerán las facturas del cliente y de sus proyectos.». Si falla la carga aparece «Reintentar».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-025 · Pestaña Tickets SD del cliente
- **Ruta:** `/clients` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** un cliente con tickets y otro sin.
- **Pasos:**
  1. Abrir «Tickets SD» en ambos.
- **Esperado:**
  - Se listan los tickets del cliente; el que no tiene ninguno muestra «Sin tickets — Este cliente todavía no tiene tickets asociados».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-026 · Pestaña Portal del cliente: accesos
- **Ruta:** `/clients` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** cliente con portal.
- **Pasos:**
  1. Abrir «Portal»; comprobar las subpestañas «Accesos», «UAT», «Solicitudes», «Mensajes», «Documentos» y «Configuración».
  2. En «Accesos» leer «Cómo accede el cliente al portal» y pulsar «Copiar URL del portal».
  3. Pulsar «Crear usuario de portal», rellenar «Nombre completo», «Email * (será el usuario de login)», «Cargo», marcar proyectos y los permisos, y pulsar «Crear acceso al portal».
- **Esperado:**
  - Se copia la URL («Copiado al portapapeles»); se abre «Acceso al portal creado» con URL del portal y email, y el botón «Entendido». El usuario sale con etiquetas «Aprueba», «Presupuesto» o «Equipo» según sus permisos y «Nunca ha accedido».
  - Sin usuarios: «Sin usuarios de portal — Crea el primer acceso del cliente al portal».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-027 · Usuarios del portal: editar, suspender, forzar restablecimiento y copiar datos
- **Ruta:** `/clients` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** un usuario de portal activo.
- **Pasos:**
  1. Pulsar «Editar», cambiar «Cargo» y los «Proyectos asociados» y pulsar «Guardar cambios».
  2. Pulsar «Suspender acceso» y después «Reactivar acceso».
  3. Pulsar «Forzar restablecimiento», escribir un motivo y confirmar.
  4. Pulsar «Copiar datos de acceso».
- **Esperado:**
  - «Usuario actualizado correctamente»; el usuario suspendido muestra «Inactivo»; el restablecimiento informa «Restablecimiento forzado: sesiones cerradas y enlace enviado.»; los datos copiados incluyen URL y email, sin contraseña.
  - Cada acción deja entrada en auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-028 · Usuarios del portal: contraseña manual, archivar, restaurar y supresión RGPD
- **Ruta:** `/clients` · **Rol:** admin · **Tipo:** seguridad
- **Precondición:** usuario de portal con historial (tickets o mensajes) y otro sin historial.
- **Pasos:**
  1. Pulsar «Establecer contraseña» en el primero, generar una aleatoria con el botón de generar, verla y copiarla; marcar «Obligar a cambiarla en el primer acceso» y pulsar «Establecer contraseña».
  2. Pulsar «Eliminar o archivar» en el usuario con historial y confirmar; marcar «Ver archivados» y pulsar «Restaurar».
  3. Pulsar «Eliminar o archivar» en el usuario sin historial.
  4. Pulsar «Supresión RGPD» y confirmar.
- **Esperado:**
  - Con historial se archiva (aviso «se ha archivado en vez de borrarse», visible en «Ver archivados» y restaurable); sin historial se elimina. Se cierran las sesiones abiertas al fijar la contraseña y esta no queda en auditoría.
  - La supresión RGPD crea una solicitud que se procesa en Enterprise › RGPD («Solicitud de supresión RGPD creada»).
  - Una contraseña que no cumple la política es rechazada con el motivo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-029 · Configuración del portal del cliente
- **Ruta:** `/clients` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** subpestaña «Configuración» del portal abierta.
- **Pasos:**
  1. Cambiar «Idioma por defecto del portal» y «Nivel de SLA», marcar o desmarcar «Acceso sin proyecto vinculado», «Puede editar su perfil» y «Puede cambiar su contraseña», y poner «Máx. usuarios de portal» = 5.
  2. Guardar y recargar la página.
- **Esperado:**
  - «Configuración guardada»; los valores se conservan al recargar. Un máximo fuera de 1 a 100 se rechaza.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-030 · Portal en la ficha: UAT, solicitudes, mensajes y documentos
- **Ruta:** `/clients` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** cliente con proyectos y solicitudes.
- **Pasos:**
  1. En «UAT» elegir un proyecto; sin proyectos aparece «Sin proyectos para UAT», sin proyecto elegido «Selecciona un proyecto» y sin sesiones «Sin sesiones UAT».
  2. En «Solicitudes» filtrar por el estado de la petición de cambio (todas, sin petición de cambio, enviada, en revisión, aprobada, rechazada e implementada).
  3. Pulsar «Responder» en una solicitud, escribir «Respuesta / Análisis *», «Horas estimadas», «Coste estimado», «Semanas de entrega» y «Estado», y pulsar «Enviar respuesta».
  4. Abrir el detalle de una petición de cambio.
  5. Abrir «Mensajes» y «Documentos» (elegir proyecto).
- **Esperado:**
  - «Enviar respuesta» está deshabilitado sin respuesta; tras enviar, la solicitud cambia de estado (Nueva, En revisión, Presupuestada, Aprobada, Rechazada…). Sin datos: «Sin solicitudes — No hay solicitudes funcionales del cliente» y «Sin documentos — No hay documentos compartidos en el portal para este proyecto».
  - El detalle muestra «Impacto» y «Fechas» con las etiquetas de estado traducidas, sin códigos técnicos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-031 · Acceso denegado a Clientes
- **Ruta:** `/clients` · **Rol:** employee (sara.lope) · **Tipo:** seguridad
- **Precondición:** sesión como sara.lope.
- **Pasos:**
  1. Escribir `/clients`.
- **Esperado:**
  - «Acceso denegado». El menú no muestra «Clients / CRM».
- **Resultado:** ☐ OK ☐ KO — notas:

## Portal de clientes, gestión interna (/client-portal)

### UAT-CLI-032 · Elegir proyecto y ver las secciones
- **Ruta:** `/client-portal` · **Rol:** pm (carlos.ruiz) · **Tipo:** funcional
- **Precondición:** demo cargada.
- **Pasos:**
  1. Abrir «Client portal».
  2. Sin elegir nada, leer el mensaje.
  3. En «Proyecto» elegir un proyecto.
- **Esperado:**
  - Título «Portal de Cliente» con «Acceso de cliente, contactos, sesiones UAT y más»; sin selección: «Selecciona un cliente — Elige un cliente para ver y gestionar su portal.».
  - Con proyecto aparecen las pestañas «Contactos», «UAT», «Solicitudes», «Mensajes», «Documentos» y «Wiki».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-033 · Contactos del portal: crear, editar y ver archivados
- **Ruta:** `/client-portal` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** proyecto elegido.
- **Pasos:**
  1. En «Contactos» pulsar «Añadir contacto»; en «Crear acceso de cliente» rellenar «Nombre completo», «Correo electrónico», «Cargo», «Empresa», «Teléfono», proyectos adicionales y «Permisos», y guardar.
  2. Editar el contacto («Editar — <nombre>») y guardar.
  3. Marcar «Ver archivados».
- **Esperado:**
  - El contacto aparece; se informa del enlace de un solo uso o de que el correo no salió. Con nombre o correo vacío la validación lo impide. Sin contactos: «Sin contactos de cliente — No hay contactos de cliente para este proyecto.».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-034 · UAT del portal: crear una sesión con casos de prueba
- **Ruta:** `/client-portal` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** proyecto con entregables.
- **Pasos:**
  1. En «UAT» pulsar «Nueva sesión UAT».
  2. En «Crear sesión UAT» rellenar «Título», «Entregable vinculado», «Descripción», «URL del entorno de pruebas», «Credenciales de prueba», «Disponible desde» y «Fecha límite».
  3. Añadir varios casos con «Título del caso», «Pasos» y «Resultado esperado»; quitar uno con «Quitar el caso».
  4. Guardar y abrir la sesión.
- **Esperado:**
  - La sesión sale con sus casos aprobados y rechazados y las «incidencias abiertas»; en el detalle cada caso muestra «Aprobado» o «Rechazado» y las incidencias permiten cambiar su estado. Sin título la validación lo impide; sin sesiones: «Sin sesiones UAT — No hay sesiones UAT para este proyecto.».
  - La creación queda en auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-035 · Solicitudes, mensajes, documentos y wiki del portal
- **Ruta:** `/client-portal` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** proyecto con solicitudes y espacios de wiki.
- **Pasos:**
  1. En «Solicitudes» responder una solicitud igual que en la ficha del cliente («Responder a la solicitud» y «Enviar respuesta»).
  2. En «Mensajes» abrir «Conversaciones del portal».
  3. En «Documentos» pulsar «Añadir documento», rellenar «Título», «Categoría», «URL del archivo», «Nombre del archivo», marcar «Requiere firma» y pulsar «Compartir».
  4. En «Wiki» elegir un espacio con «Selecciona un espacio» y cambiar la visibilidad de una página entre «Sólo equipo», «Portal del cliente» y «Pública».
- **Esperado:**
  - Cada acción se refleja en la pantalla. «Compartir» está deshabilitado sin título. Sin páginas: «Sin páginas — Publica páginas de wiki para que el cliente pueda consultarlas.». Estadísticas visibles: «Contactos», «Mensajes sin leer», «Solicitudes pendientes», «UAT pendientes», «Satisfacción media» y «NPS medio».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-036 · Acceso denegado al portal (gestión interna)
- **Ruta:** `/client-portal` · **Rol:** hr (rrhh@example.com) · **Tipo:** seguridad
- **Precondición:** sesión como rrhh@example.com.
- **Pasos:**
  1. Escribir `/client-portal`.
- **Esperado:**
  - «Acceso denegado».
- **Resultado:** ☐ OK ☐ KO — notas:

## Alertas del portal (/portal-alertas)

### UAT-CLI-037 · Lista de alertas, filtros y orden
- **Ruta:** `/portal-alertas` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** alertas de la demo.
- **Pasos:**
  1. Abrir «Portal alerts».
  2. Filtrar por «Estado» y por «Tipo» y volver a «Todos los estados» / «Todos los tipos».
  3. Ordenar por las columnas «Código», «Título», «Tipo», «Gravedad», «Estado», «Avisados», «Leídas», «Medida aplicada» y «Publicada».
- **Esperado:**
  - Título «Alertas del portal» con «Avisos a los clientes en su portal: redactar, aprobar, publicar y seguir quién los lee». Si no hay: «No hay alertas». Los porcentajes y fechas están formateados.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-038 · Redactar una alerta nueva
- **Ruta:** `/portal-alertas` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Pulsar «Nueva alerta».
  2. Rellenar «Tipo», «Gravedad», «Idioma», «Título», «Vigente desde», «Vigente hasta», «Texto», «Pasos a seguir» (uno por línea), añadir un enlace («Añadir enlace»: «Texto del enlace» y «Dirección») y marcar «Pide aplicar una medida».
  3. Elegir «Destinatarios» y, si procede, clientes y «También los clientes con un despliegue activo».
  4. Pulsar «Guardar» (con título de menos de 3 caracteres está deshabilitado).
- **Esperado:**
  - La alerta queda en borrador con código correlativo y nada llega a los clientes («Borrador: nada llega a los clientes hasta que otra persona lo apruebe y se publique»). Queda entrada en auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-039 · Flujo completo: revisión, aprobación y publicación con separación de funciones
- **Ruta:** `/portal-alertas` · **Rol:** pm (ana.torres) y admin · **Tipo:** funcional
- **Precondición:** alerta en borrador creada por ana.torres.
- **Pasos:**
  1. Como ana.torres abrir la alerta, pulsar «Traducir» y comprobar las traducciones; corregir una con «Corregir la traducción» y «Guardar».
  2. Pulsar «Enviar a revisión».
  3. Comprobar el aviso «No puedes aprobar una alerta que redactaste o enviaste tú…».
  4. Como admin abrir la pestaña «Pendientes de aprobar (1)», abrir la alerta y pulsar «Rechazar» con motivo; repetir el ciclo y esta vez pulsar «Aprobar».
  5. Pulsar «Publicar».
- **Esperado:**
  - La alerta pasa por borrador, revisión, aprobada y publicada; se muestra «En la bandeja de aprobaciones» mientras está en revisión; al publicar sale «Alerta publicada y avisados sus destinatarios».
  - Quien redactó no puede aprobar. Cada paso queda en auditoría con su autor.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-040 · Seguimiento de acuses y reenvío
- **Ruta:** `/portal-alertas` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** alerta publicada con destinatarios que no la han leído.
- **Pasos:**
  1. Abrir la alerta publicada y mirar «Seguimiento de acuses», tablas «Por cliente» y «Por persona».
  2. Pulsar «Reenviar» en un cliente y luego «Reenviar a quien no la ha leído».
- **Esperado:**
  - Se ve quién fue avisado, quién la leyó y quién aplicó la medida; sale el aviso «Reenviada a N personas».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-041 · Retirar una alerta
- **Ruta:** `/portal-alertas` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** alerta viva (publicada).
- **Pasos:**
  1. Pulsar «Retirar», indicar el motivo y confirmar.
- **Esperado:**
  - La alerta pasa a retirada y deja de verse en el portal del cliente; queda en auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-042 · Editar una alerta solo en borrador y estado vacío de pendientes
- **Ruta:** `/portal-alertas` · **Rol:** pm · **Tipo:** negativo
- **Precondición:** una alerta publicada y ninguna pendiente.
- **Pasos:**
  1. Abrir la alerta publicada y buscar «Editar».
  2. Abrir la pestaña «Pendientes de aprobar».
- **Esperado:**
  - «Editar» solo está en las alertas en borrador. La pestaña muestra «Nada pendiente de aprobar».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-043 · Acceso denegado a las alertas del portal
- **Ruta:** `/portal-alertas` · **Rol:** hr (rrhh@example.com) · **Tipo:** seguridad
- **Precondición:** sesión como rrhh@example.com.
- **Pasos:**
  1. Escribir `/portal-alertas`.
- **Esperado:**
  - «Acceso denegado» (la capacidad es de dirección, PM y Team Lead).
- **Resultado:** ☐ OK ☐ KO — notas:

## Formación del portal (/formacion-portal)

### UAT-CLI-044 · Catálogo: crear contenido y llevarlo a publicado
- **Ruta:** `/formacion-portal` · **Rol:** hr (rrhh@example.com) y admin · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Abrir «Portal training»; título «Formación del portal»; pestañas «Catálogo», «Asignaciones», «Reglas» e «Informe por cliente».
  2. Como rrhh@example.com pulsar «Nuevo contenido», rellenar «Título», «Tipo», «Idioma», «Nivel», «Categoría», «Duración (horas)», «Enlace», «Proveedor», «Etiquetas», «Caduca el», «Con certificado» (con «Validez del certificado (meses)») y «Descripción»; pulsar «Guardar».
  3. Abrir el contenido y comprobar «Lo creaste tú: tiene que aprobarlo otra persona».
  4. Como admin abrirlo y pulsar «Aprobar» y luego «Publicar».
  5. Pulsar «Nueva versión» y «Subir fichero».
- **Esperado:**
  - Se crea en borrador con código correlativo, se aprueba por otra persona («Contenido aprobado»), se publica («Contenido publicado») y la nueva versión queda en borrador («Versión nueva en borrador»). Al guardar un contenido ya publicado vuelve a borrador. Todo queda en auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-045 · Catálogo: filtros, edición y retirada
- **Ruta:** `/formacion-portal` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** varios contenidos.
- **Pasos:**
  1. Filtrar por «Estado» y «Tipo».
  2. Abrir un contenido, pulsar «Editar» y cambiarlo.
  3. Pulsar «Retirar» y confirmar.
  4. En un cuestionario, usar «Añadir pregunta», «Añadir opción», «Quitar la última opción» y «Respuesta correcta».
- **Esperado:**
  - Los filtros acotan la tabla; el retirado deja de poder editarse y de asignarse. «Guardar» está deshabilitado con título de menos de 2 caracteres.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-046 · Asignaciones: crear, filtrar y quitar
- **Ruta:** `/formacion-portal` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** al menos un curso publicado.
- **Pasos:**
  1. En «Asignaciones» pulsar «Nueva asignación».
  2. Elegir «Curso», «A quién» (todos los clientes, un cliente, un papel o una persona), «Cliente», «Papel» o «Persona», marcar «Obligatoria» y poner «Plazo en días» o «O hasta la fecha»; pulsar «Asignar».
  3. Filtrar por «Curso» y pulsar «Quitar» en una asignación.
- **Esperado:**
  - Aviso «Asignada: N inscripciones»; al quitar, «Asignación quitada (el avance se conserva)». Sin cursos publicados: «Todavía no hay cursos publicados: solo se asigna lo publicado».
  - En una obligatoria, «Cambiar plazo» cambia los días o la fecha también de quien no la ha terminado, y dice a cuántas personas. Los días cuentan desde que se asignó. Quien ya la terminó no cambia. Queda auditoría con el plazo anterior.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-047 · Reglas de asignación automática
- **Ruta:** `/formacion-portal` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** curso publicado.
- **Pasos:**
  1. En «Reglas» pulsar «Nueva regla» («Asigna el curso sola cuando ocurre el evento»).
  2. Elegir «Cuando», «Curso», «Tipo de alerta» y «Obligatoria»; guardar.
- **Esperado:**
  - Aviso «Regla creada» y la regla aparece en la tabla. Queda en auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-048 · Informe de formación y descargas
- **Ruta:** `/formacion-portal` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** inscripciones con avance.
- **Pasos:**
  1. Abrir «Informe por cliente» y entrar en un cliente.
  2. Mirar «Adopción del portal», «Certificados vigentes», «Por curso» y «Por persona».
  3. Pulsar «Descargar CSV» y «Descargar PDF» y luego «Volver».
- **Esperado:**
  - Se descargan ambos ficheros con los datos del cliente y con cabeceras en castellano. Sin datos: «Todavía no hay datos».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-049 · Acceso denegado a la formación del portal
- **Ruta:** `/formacion-portal` · **Rol:** pm (ana.torres) · **Tipo:** seguridad
- **Precondición:** sesión como ana.torres.
- **Pasos:**
  1. Escribir `/formacion-portal`.
- **Esperado:**
  - «Acceso denegado» (la capacidad de gestionar formación es de dirección y RRHH).
- **Resultado:** ☐ OK ☐ KO — notas:

## Autoservicio del portal (/portal-autoservicio)

### UAT-CLI-050 · Peticiones de clientes: ver y resolver
- **Ruta:** `/portal-autoservicio` · **Rol:** pm (carlos.ruiz) · **Tipo:** funcional
- **Precondición:** el portal de demostración ha generado peticiones.
- **Pasos:**
  1. Abrir «Portal self-service»; título «Autoservicio del portal»; pestañas «Peticiones», «Reservas», «Comentarios de documentación» y «Modo demostración».
  2. Filtrar «Estado» (por defecto «Todas (menos las que decide el cliente)»).
  3. Abrir una petición, elegir «Pasar a» «hecha», escribir «Nota (opcional)» y pulsar «Resolver».
  4. Repetir con «rechazada».
- **Esperado:**
  - Al marcar «hecha» se avisa «Al marcarla hecha se aplica (alta o baja del usuario, horas, bolsa…)»; la petición queda «Petición actualizada». El botón de rechazo usa el estilo de peligro. Queda en auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-051 · Reservas de citas: confirmar o cancelar
- **Ruta:** `/portal-autoservicio` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** reserva en estado solicitada.
- **Pasos:**
  1. En «Reservas» alternar el segmento entre las mías y todas.
  2. Pulsar «Confirmar» en una reserva solicitada y escribir la nota.
  3. En otra pulsar «Cancelar la cita».
- **Esperado:**
  - La reserva cambia de estado y desaparecen los botones; el cliente verá el resultado en su portal.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-052 · Comentarios de documentación: responder
- **Ruta:** `/portal-autoservicio` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** comentario de un cliente sobre un documento.
- **Pasos:**
  1. En «Comentarios de documentación» pulsar «Responder».
  2. En «Responder en «<documento>»» escribir «Respuesta» (el botón «Responder» se habilita con texto) y enviar.
- **Esperado:**
  - Aviso «Respuesta enviada» y el comentario queda respondido.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-053 · Modo demostración del portal
- **Ruta:** `/portal-autoservicio` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** cliente de demostración.
- **Pasos:**
  1. Abrir «Modo demostración», elegir «Cliente» y pulsar el botón de abrir el portal.
- **Esperado:**
  - Se abre el portal en otra pestaña con el cliente de demostración sin pedir contraseña; aviso «Portal abierto en otra pestaña». Sin elegir cliente no se puede abrir.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-054 · Acceso denegado al autoservicio
- **Ruta:** `/portal-autoservicio` · **Rol:** employee (diego.mora) · **Tipo:** seguridad
- **Precondición:** sesión como diego.mora.
- **Pasos:**
  1. Escribir `/portal-autoservicio`.
- **Esperado:**
  - «Acceso denegado».
- **Resultado:** ☐ OK ☐ KO — notas:

## Pipeline comercial (/pipeline)

### UAT-CLI-055 · Ver el pipeline en tablero y en lista
- **Ruta:** `/pipeline` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** demo con oportunidades.
- **Pasos:**
  1. Abrir «Sales Pipeline».
  2. Alternar la vista entre tablero y lista.
- **Esperado:**
  - Título «Pipeline» (subtítulo «Seguimiento de oportunidades comerciales y conversión»). El tablero tiene columnas Lead, Cualificado, Propuesta, Negociación, Ganado y Perdido con el número y el importe de cada una; la lista tiene «Nombre», «Cliente», «Etapa», «Valor», «Probabilidad», «Ponderado», «Cierre» y «Responsable».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-056 · Cifras del pipeline
- **Ruta:** `/pipeline` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** oportunidades abiertas, ganadas, perdidas y canceladas.
- **Pasos:**
  1. Leer «Valor total pipeline», «Valor ponderado», «Oportunidades abiertas», «Tasa de éxito» y «Sin decisión (canceladas)».
  2. Cambiar el filtro de estado y volver a mirarlas.
- **Esperado:**
  - El valor total solo cuenta las abiertas («Solo abiertas (sin ganadas, perdidas ni canceladas)»); la tasa de éxito es ganadas/(ganadas+perdidas) y las canceladas no cuentan; las cifras no dependen del filtro de estado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-057 · Buscar, filtrar por responsable y estado, y limpiar
- **Ruta:** `/pipeline` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** varias oportunidades de distintos responsables.
- **Pasos:**
  1. Escribir en «Buscar» (texto de ayuda «Nombre, cliente, código o responsable»).
  2. Elegir un «Responsable».
  3. En «Estado» elegir Todas, Abiertas, Ganadas, Perdidas y Canceladas.
  4. Pulsar «Limpiar».
- **Esperado:**
  - Tablero y lista se filtran juntos; «Limpiar» restablece todo. Sin coincidencias: «No hay oportunidades visibles — Ajusta los filtros o crea una nueva oportunidad.»; sin ninguna: «Crea la primera oportunidad para empezar a usar el pipeline comercial.».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-058 · Crear una oportunidad
- **Ruta:** `/pipeline` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Pulsar «Nueva oportunidad».
  2. Rellenar «Nombre», elegir «Cliente existente» (o dejar «Ninguno (cliente nuevo)» y escribir «Cliente»), «Valor estimado», «Probabilidad», «Tipo de contrato» (Tiempo y materiales, Precio cerrado, Cuota periódica, Bolsa de horas), «Tarifa por hora», «Inicio previsto», «Duración (semanas)», «Cierre esperado» y «Descripción».
  3. Guardar.
- **Esperado:**
  - «Oportunidad creada» y aparece en la columna Lead con código correlativo (OPP-…), distinto de los anteriores, sin saltos ni repeticiones.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-059 · Validación al crear una oportunidad
- **Ruta:** `/pipeline` · **Rol:** pm · **Tipo:** negativo
- **Precondición:** modal abierto.
- **Pasos:**
  1. Dejar nombre y cliente vacíos y guardar.
  2. Poner una probabilidad fuera de rango o un valor negativo.
- **Esperado:**
  - «Nombre y cliente son obligatorios» o el error del campo; no se crea la oportunidad.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-060 · Mover una oportunidad de etapa
- **Ruta:** `/pipeline` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** oportunidad en Lead.
- **Pasos:**
  1. En su tarjeta usar «Mover a etapa» y elegir «Cualificado», luego «Propuesta» y «Negociación».
  2. Moverla a «Perdido» y comprobar los KPIs.
- **Esperado:**
  - Aviso «Etapa actualizada a …» en cada cambio; la tarjeta cambia de columna; una perdida deja de contar en el pipeline abierto aunque conserve su probabilidad. Queda auditoría de cada cambio.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-061 · Ficha de la oportunidad: ver y editar
- **Ruta:** `/pipeline` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** oportunidad abierta.
- **Pasos:**
  1. Pulsar «Ver detalles y gestionar propuesta», o la tarjeta en el tablero.
  2. Comprobar «Cliente», «Código», «Responsable», «Valor esperado», «Probabilidad», «Ponderado», «Etapa», «Cierre estimado», «Tipo contrato», «Tarifa/h» e «Inicio previsto».
  3. Pulsar «Editar», cambiar el valor y guardar; repetir vaciando el nombre.
- **Esperado:**
  - «Oportunidad guardada» y el ponderado se recalcula (valor × probabilidad). Con nombre o cliente vacíos: «Nombre y cliente son obligatorios».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-062 · Generar, ver y marcar enviada la propuesta
- **Ruta:** `/pipeline` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** oportunidad con datos suficientes.
- **Pasos:**
  1. En la ficha pulsar «Generar propuesta».
  2. Pulsar «Ver propuesta» (ventana «Propuesta (alcance del trabajo)»).
  3. Pulsar «Marcar como enviada al cliente».
  4. Pulsar «Regenerar propuesta».
- **Esperado:**
  - «Propuesta generada correctamente», luego «Propuesta marcada como enviada al cliente» con la fecha y hora de generación y envío; el botón cambia a «Regenerar propuesta» después de la primera vez. Queda auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-063 · Convertir una oportunidad en proyecto
- **Ruta:** `/pipeline` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** oportunidad abierta sin proyecto.
- **Pasos:**
  1. En «Conversión a proyecto» pulsar «Convertir a proyecto» y confirmar.
  2. Volver a abrir la ficha.
  3. Intentar convertir una perdida o cancelada.
- **Esperado:**
  - «Proyecto <código> creado correctamente» con código de proyecto correlativo; la oportunidad pasa a ganada y muestra «Vinculada al proyecto <código · nombre>»; se crea el contrato ASC 606 de forma automática. La perdida o cancelada no se convierte («Una oportunidad perdida o cancelada no se convierte en proyecto.»). Auditoría de la conversión.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-064 · Eliminar una oportunidad
- **Ruta:** `/pipeline` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** oportunidad sin proyecto.
- **Pasos:**
  1. Pulsar «Eliminar oportunidad» y cancelar.
  2. Repetirlo y confirmar «¿Eliminar la oportunidad "<nombre>"? Esta acción no se puede deshacer.».
- **Esperado:**
  - Cancelar no cambia nada; confirmar da «Oportunidad eliminada» y desaparece. En auditoría queda la baja.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-065 · Acceso denegado al pipeline
- **Ruta:** `/pipeline` · **Rol:** employee (elena.pardo) · **Tipo:** seguridad
- **Precondición:** sesión como elena.pardo.
- **Pasos:**
  1. Escribir `/pipeline`.
- **Esperado:**
  - «Acceso denegado».
- **Resultado:** ☐ OK ☐ KO — notas:

## Contratos (/contracts)

### UAT-CLI-066 · Ver contratos y cifras
- **Ruta:** `/contracts` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** demo con contratos.
- **Pasos:**
  1. Abrir «Contracts».
  2. Leer «Total contratos», «Activos», «Valor total» y «OTs abiertas».
  3. Alternar «Lista» y «Tarjetas».
  4. Ordenar la lista por «Contrato», «Tipo», «Importe», «Inicio» y «Fin».
- **Esperado:**
  - Título «Contratos» («Gestión de contratos y órdenes de trabajo»). Los contratos próximos a su fin muestran «Vence hoy», «Vence en 1 día» o «Vence en N días».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-067 · Filtrar contratos por estado
- **Ruta:** `/contracts` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** contratos en distintos estados.
- **Pasos:**
  1. En «Filtrar por estado» elegir Borrador, Activo, Expirado y Cancelado, y «Todos los estados».
- **Esperado:**
  - La lista se filtra; sin resultados, «Sin contratos — Crea el primer contrato para este entorno».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-068 · Crear un contrato
- **Ruta:** `/contracts` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** hay proyectos y clientes.
- **Pasos:**
  1. Pulsar «Nuevo contrato».
  2. Rellenar «Nombre *», «Proyecto *», «Cliente *», «Tipo de contrato *» (Precio fijo, Tiempo y material, Retainer mensual, Bolsa de horas), «Estado», «Importe total», «Bolsa de horas» o «Retainer mensual» o «Tarifa por hora» según el tipo, «Fecha inicio», «Fecha fin», «Fecha firma», «Condiciones de pago» y «Notas».
  3. Guardar.
- **Esperado:**
  - El contrato aparece con su importe y fechas en la moneda de la empresa; queda en auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-069 · Validación de contratos
- **Ruta:** `/contracts` · **Rol:** pm · **Tipo:** negativo
- **Precondición:** modal «Nuevo contrato» abierto.
- **Pasos:**
  1. Guardar con «Nombre *», «Proyecto *» y «Cliente *» vacíos.
  2. Poner «Fecha fin» anterior a «Fecha inicio» y un importe negativo.
- **Esperado:**
  - Cada campo erróneo muestra su error y no se crea el contrato.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-070 · Ficha del contrato y edición
- **Ruta:** `/contracts` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** contrato con bolsa de horas.
- **Pasos:**
  1. Abrir un contrato.
  2. Revisar «Cliente», «Importe», «Tarifa», «Inicio», «Fin», «Firma», «Bolsa horas» («usadas / total (%)») y «Pago».
  3. Pulsar «Editar», cambiar «Notas» y guardar; abrir de nuevo y pulsar «Cerrar».
- **Esperado:**
  - Los datos coinciden con los del alta; el cambio se refleja. Auditoría con la modificación. Cliente, tipo e inicio solo se editan en borrador (UAT-CLI-139).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-071 · Órdenes de trabajo del contrato
- **Ruta:** `/contracts` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** contrato activo.
- **Pasos:**
  1. En la ficha pulsar «Nueva OT».
  2. Rellenar «Nombre de la orden», «Importe», «Horas», «Fecha inicio», «Fecha fin» y pulsar «Crear OT».
  3. Cambiar el estado de la orden con «Estado de la OT <código>».
  4. Probar con importe vacío o fechas cruzadas.
- **Esperado:**
  - La OT sale con código correlativo y estado; «OTs abiertas» del panel se actualiza. Los errores se muestran en cada campo. Sin órdenes: «Sin órdenes de trabajo».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-072 · Acceso denegado a contratos
- **Ruta:** `/contracts` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** sesión como luis.vega.
- **Pasos:**
  1. Escribir `/contracts`.
- **Esperado:**
  - «Acceso denegado».
- **Resultado:** ☐ OK ☐ KO — notas:

## Facturas (/invoices)

### UAT-CLI-073 · Lista de facturas, cifras, filtros y orden
- **Ruta:** `/invoices` · **Rol:** pm (carlos.ruiz) · **Tipo:** funcional
- **Precondición:** demo con facturas.
- **Pasos:**
  1. Abrir «Invoicing»; título «Facturas».
  2. Leer «Total facturado», «Pagado», «Pendiente», «Vencida» y «Facturas vencidas».
  3. Filtrar por «Proyecto» y por estado (Borrador, Enviada, Pagada, Vencida, Cancelada), y volver a «Todos los proyectos» y «Todos los estados».
  4. Ordenar por «Nº», «Proyecto», «Cliente», «Fecha», «Vencimiento», «Total» y «Estado».
- **Esperado:**
  - Las cifras cuadran con la lista y las vencidas llevan el icono de alerta. Las facturas con cobro parcial muestran «Cobrado X». Sin facturas: «Sin facturas».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-074 · Crear una factura en borrador
- **Ruta:** `/invoices` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** proyecto con cliente.
- **Pasos:**
  1. Pulsar «Nueva factura».
  2. Elegir «Proyecto», «Cliente *», rellenar «Email del cliente», «NIF/CIF», «Referencia del pedido», «IVA %» y «Notas».
  3. Guardar.
- **Esperado:**
  - La factura aparece en estado «Borrador» con número correlativo de la serie de la empresa, mayor que el último emitido; sin cliente la validación lo impide. Auditoría de la creación.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-075 · Editar líneas de un borrador y guardar
- **Ruta:** `/invoices` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** factura en borrador.
- **Pasos:**
  1. Pulsar el número de la factura («Abrir la factura»).
  2. Pulsar «Editar».
  3. Cambiar «Concepto», «Cantidad», «Unidad», «Precio», «Dto. %» e «Impuestos»; quitar una línea con «Quitar línea»; cambiar «Dirección» y «Notas».
  4. Pulsar «Guardar» (y probar «Cancelar»).
- **Esperado:**
  - «Factura guardada» y se recalculan importe, impuestos y total; con «Cancelar» se descartan los cambios.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-076 · Enviar la factura y numeración correlativa
- **Ruta:** `/invoices` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** dos borradores.
- **Pasos:**
  1. Pulsar «Enviar» en el primero y luego en el segundo.
  2. Mirar los números.
- **Esperado:**
  - Pasan a «Enviada»; los números son correlativos y no se repiten; ya no se pueden editar. Queda auditoría de cada cambio de estado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-077 · Registrar un cobro parcial y uno total
- **Ruta:** `/invoices` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** factura enviada con total 1.000.
- **Pasos:**
  1. Abrir la factura; en la sección «Cobros» ver «Total de la factura», «Cobrado» y «Pendiente de cobro».
  2. Pulsar «Registrar cobro» (el importe propuesto es el saldo); poner 400, «Medio» = Transferencia y «Referencia», y pulsar «Guardar cobro».
  3. Registrar el resto.
- **Esperado:**
  - Tras el primero queda «Cobrado» 400 y «Pendiente de cobro» 600 con estado parcial; tras el segundo, la factura pasa a «Pagada». La tabla de cobros muestra «Fecha», «Importe», «Medio», «Referencia», «Registrado por» y «Conciliación». Auditoría de cada cobro.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-078 · Validaciones de cobro
- **Ruta:** `/invoices` · **Rol:** pm · **Tipo:** negativo
- **Precondición:** factura enviada con saldo 600.
- **Pasos:**
  1. Intentar un cobro de 700, uno de 0 y uno con fecha futura.
  2. Abrir una factura en borrador o cancelada.
- **Esperado:**
  - Se rechaza el cobro que supera el saldo, el de importe 0 y el de fecha futura o anterior a la emisión, con su mensaje; «Guardar cobro» está deshabilitado con importe 0. Una factura en borrador o cancelada no ofrece «Registrar cobro».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-079 · Conciliar y quitar cobros
- **Ruta:** `/invoices` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** factura con dos cobros.
- **Pasos:**
  1. Pulsar «Conciliar» en el primero.
  2. Comprobar que ya no se puede quitar y pulsar «Deshacer conciliación».
  3. Pulsar «Quitar cobro» y confirmar «Quitar cobro».
- **Esperado:**
  - El cobro conciliado muestra «Conciliado» (con quién y cuándo) y solo se quita tras deshacer; «Cobro quitado» y la factura recalcula su estado. Auditoría de conciliación y baja.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-080 · Marcar como pagada sin detalle
- **Ruta:** `/invoices` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** factura enviada.
- **Pasos:**
  1. En la lista pulsar «Marcar como pagada».
  2. Abrir la ficha y mirar los cobros.
- **Esperado:**
  - Pasa a «Pagada» y aparece un cobro automático por el saldo con medio «Otro» y «Registrado por» = «Automático».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-081 · Anular una factura y facturas con cobros
- **Ruta:** `/invoices` · **Rol:** pm · **Tipo:** negativo
- **Precondición:** una factura enviada sin cobros y otra con cobros.
- **Pasos:**
  1. Abrir la primera y pulsar «Anular»; leer «La factura pasará a «anulada». Es un cambio contable que no se deshace desde aquí.» y cancelar; repetir y confirmar «Anular».
  2. Abrir la segunda y buscar «Anular».
- **Esperado:**
  - La primera queda «Cancelada». La que tiene cobros no ofrece anular; si se intenta por la API, el mensaje dice que se quite antes el cobro si está mal apuntado o que se use «Rectificar». Auditoría de la anulación.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-082 · Borrar un borrador
- **Ruta:** `/invoices` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** factura en borrador.
- **Pasos:**
  1. Abrir la factura, pulsar «Borrar borrador» y confirmar.
- **Esperado:**
  - «Borrador borrado» y desaparece. Solo los borradores muestran el botón. Auditoría de la baja.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-083 · Descargar el PDF de la factura
- **Ruta:** `/invoices` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** factura enviada.
- **Pasos:**
  1. En la lista pulsar «Descargar PDF» (o en la ficha).
- **Esperado:**
  - Avisos «Generando PDF para <número>...» y «PDF generado: <número>»; el PDF incluye número, cliente, líneas, impuestos y total; el botón muestra carga mientras se genera.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-084 · Sincronización contable
- **Ruta:** `/invoices` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** integración contable configurada (o no).
- **Pasos:**
  1. Elegir «Xero» o «QuickBooks» y pulsar «Sincronización contable».
  2. Leer la última sincronización y los «pendientes».
- **Esperado:**
  - Con integración: aviso «N facturas sincronizadas con <proveedor>» y fecha de la última sincronización; sin integración o con error: «Error de sincronización contable». Se muestra «Sin sincronizar» si nunca se hizo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-085 · Facturas en mes cerrado
- **Ruta:** `/invoices` · **Rol:** pm · **Tipo:** seguridad
- **Precondición:** mes de emisión de una factura cerrado en el ámbito «Facturas» (ver Cierre de periodos).
- **Pasos:**
  1. Intentar editar, borrar y anular esa factura, enviar un borrador de ese mes y registrar un cobro.
- **Esperado:**
  - Editar, borrar, anular o enviar el borrador es rechazado con «periodo cerrado»; el cobro sí se permite.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-086 · Acceso denegado a facturas
- **Ruta:** `/invoices` · **Rol:** hr (rrhh@example.com) · **Tipo:** seguridad
- **Precondición:** sesión como rrhh@example.com.
- **Pasos:**
  1. Escribir `/invoices`.
- **Esperado:**
  - «Acceso denegado».
- **Resultado:** ☐ OK ☐ KO — notas:

## Facturación por hitos (/milestone-billing)

### UAT-CLI-087 · Pendientes de acción
- **Ruta:** `/milestone-billing` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** hitos en distintos estados.
- **Pasos:**
  1. Abrir «Milestone Billing»; título «Facturación por hito».
  2. Abrir la pestaña «Pendientes de acción».
- **Esperado:**
  - Se listan los hitos que requieren una acción, con su número en la pestaña; sin ninguno: «Sin pendientes — No hay hitos pendientes de acción en este momento».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-088 · Crear un hito
- **Ruta:** `/milestone-billing` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** proyecto con contrato.
- **Pasos:**
  1. En «Por proyecto» elegir «Proyecto» (antes: «Selecciona un proyecto»).
  2. Pulsar «Nuevo hito», rellenar «Nombre *», «Fecha límite», «Importe a facturar» o «O % del contrato», «Descripción» y, si procede, «Hito de puesta en marcha (go-live)».
  3. Pulsar «Crear hito».
- **Esperado:**
  - «Hito creado» y aparece pendiente. Sin hitos: «Sin hitos — Crea el primer hito…». Con nombre vacío el botón está deshabilitado; un importe y un porcentaje inválidos dan error.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-089 · Ciclo completo: completar, solicitar aprobación, aprobar y facturar
- **Ruta:** `/milestone-billing` · **Rol:** pm (ana.torres) y admin · **Tipo:** funcional
- **Precondición:** hito pendiente.
- **Pasos:**
  1. Pulsar «Marcar completado»; probar «Desmarcar» y volver a completarlo.
  2. Pulsar «Solicitar aprobación».
  3. Como la persona que aprueba, pulsar «Aprobar».
  4. Pulsar «Generar factura».
- **Esperado:**
  - Cada paso muestra «Acción completada» y el hito cambia de estado; al final se crea una factura en borrador con el importe del hito y número correlativo, visible en «Facturas». Cada paso queda en auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-090 · Rechazar un hito y volver a completarlo
- **Ruta:** `/milestone-billing` · **Rol:** admin · **Tipo:** negativo
- **Precondición:** hito pendiente de aprobación.
- **Pasos:**
  1. Pulsar «Rechazar»; comprobar que «Confirmar rechazo» está deshabilitado sin «Motivo del rechazo *».
  2. Escribir el motivo y confirmar.
  3. En el hito rechazado pulsar «Volver a completar».
- **Esperado:**
  - El hito pasa a rechazado con el motivo y puede completarse otra vez; queda en auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-091 · Acceso denegado a la facturación por hitos
- **Ruta:** `/milestone-billing` · **Rol:** employee (marta.gil) · **Tipo:** seguridad
- **Precondición:** sesión como marta.gil.
- **Pasos:**
  1. Escribir `/milestone-billing`.
- **Esperado:**
  - «Acceso denegado».
- **Resultado:** ☐ OK ☐ KO — notas:

## Rentabilidad (/profitability)

### UAT-CLI-092 · Cartera de rentabilidad con filtros
- **Ruta:** `/profitability` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** demo con proyectos activos y cerrados.
- **Pasos:**
  1. Abrir «Profitability»; título «Rentabilidad».
  2. Leer «Ingresos cartera», «Coste total», «Margen total», «Margen medio» y «Proyectos».
  3. Cambiar el filtro entre «Proyectos activos» y «Cerrados» y el filtro por tipo de cliente.
- **Esperado:**
  - Las cifras cambian con el filtro. Sin datos: «Sin datos de rentabilidad».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-093 · Detalle de un proyecto
- **Ruta:** `/profitability` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** proyecto con horas imputadas.
- **Pasos:**
  1. En un proyecto pulsar «Detalle».
  2. Revisar «Ingresos», «Coste», «Margen bruto», «% margen», el indicador («En control», «Atención», «Riesgo alto»), EAC, ETC, VAC, «Margen final est.», CPI, SPI, CV y SV, el bloque de horas y el detalle por persona.
- **Esperado:**
  - El ingreso de un proyecto a precio cerrado es el contrato × el avance y nunca lo supera; el de uno con cuota, la cuota × los meses transcurridos.
  - Los valores son coherentes (margen = ingresos − coste); los negativos se marcan en rojo; sin imputaciones: «Sin detalle por persona».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-094 · Hitos de facturación desde la rentabilidad
- **Ruta:** `/profitability` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** detalle abierto.
- **Pasos:**
  1. Pulsar «Añadir hito», rellenar el nombre y pulsar «Añadir».
  2. Pulsar «Eliminar hito» y confirmar.
- **Esperado:**
  - El hito aparece y desaparece; con nombre vacío «Añadir» está deshabilitado; sin hitos «Sin hitos de facturación». Queda en auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-095 · Evolución y desglose del margen
- **Ruta:** `/profitability` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** periodo con ingresos y costes.
- **Pasos:**
  1. En el desglose elegir «Por proyecto» y «Por cliente».
  2. Pulsar una fila para filtrar y «Quitar filtro».
  3. Ordenar por «Ingresos», «Coste», «Margen» y «% margen».
  4. Probar un periodo sin datos.
- **Esperado:**
  - Los totales cuadran con la suma de las filas; sin datos: «Sin ingresos ni costes en el periodo». Las filas sin cliente se muestran como «Sin cliente».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-096 · Acceso denegado a rentabilidad y a los costes
- **Ruta:** `/profitability` · **Rol:** employee (sara.lope) · **Tipo:** seguridad
- **Precondición:** sesión como sara.lope.
- **Pasos:**
  1. Escribir `/profitability`.
  2. Como pm (ana.torres) abrir el detalle de un proyecto y comprobar qué ve de los costes por persona.
- **Esperado:**
  - «Acceso denegado» para el empleado; los costes y tarifas de las personas solo los ve quien tiene la capacidad de costes (dirección y RRHH), no un PM.
- **Resultado:** ☐ OK ☐ KO — notas:

## Reconocimiento de ingresos (/revenue)

### UAT-CLI-097 · Panel de reconocimiento de ingresos
- **Ruta:** `/revenue` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** demo con contratos ASC 606.
- **Pasos:**
  1. Abrir «Revenue Recognition»; título «Reconocimiento de ingresos».
  2. Leer «Reconocido <año>», «Diferido <año>», «Contratos activos» y «Entradas registradas».
  3. Cambiar «Ejercicio».
  4. Recorrer las pestañas «Contratos ASC 606», «Entradas contables» y «ASC 606 / IFRS 15».
- **Esperado:**
  - Las cifras cambian con el ejercicio; sin importes: «Sin importes reconocidos en <año>».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-098 · Crear un contrato ASC 606 y sus obligaciones
- **Ruta:** `/revenue` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** proyecto sin contrato de reconocimiento.
- **Pasos:**
  1. Pulsar «Nuevo contrato», elegir «Proyecto», «Método de reconocimiento», «Moneda» y «Notas» y guardar.
  2. Abrir «Obligaciones de desempeño» del contrato y pulsar «Añadir obligación»; rellenar «Nombre», «Método» y «Notas» y guardar.
  3. Editar una obligación y borrar otra, confirmando «¿Borrar la obligación «<nombre>»? Esta acción no se puede deshacer.».
- **Esperado:**
  - «Contrato creado»; las obligaciones se crean, editan y borran; sin ellas «Sin obligaciones — Añade las obligaciones de desempeño de este contrato». Auditoría de cada alta, cambio y baja. Sin contratos: «Sin contratos ASC 606».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-099 · Ejecutar el reconocimiento mensual y revertir una entrada
- **Ruta:** `/revenue` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** ejercicio con algún mes terminado.
- **Pasos:**
  1. Pulsar «Ejecutar reconocimiento <periodo>».
  2. Abrir «Entradas contables» y filtrar por «Contrato», «Año» y «Mes».
  3. Revertir una entrada y confirmar «¿Revertir esta entrada? Esta acción no se puede deshacer.».
- **Esperado:**
  - Se generan las entradas del mes; la reversión da «Entrada revertida». Si el ejercicio no tiene ningún mes terminado el botón está deshabilitado con «Ese ejercicio aún no tiene ningún mes terminado». Sin entradas: «Sin entradas contables».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-100 · Cerrar un periodo de ingresos
- **Ruta:** `/revenue` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** mes terminado y no cerrado.
- **Pasos:**
  1. Pulsar «Cerrar período» y en «Cerrar período contable» elegir «Mes» y escribir «Notas (opcional)»; confirmar.
  2. Intentar ejecutar el reconocimiento de ese mes o revertir una entrada suya.
  3. Intentar cerrar el mes en curso.
- **Esperado:**
  - «Período <AAAA-MM> cerrado» y aparece con candado; ya no se puede modificar ni ejecutar ese mes. Cerrar un mes futuro o ya cerrado da error; con el mes en curso se pide confirmación antes. Queda en auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-101 · Pedir la reapertura de un periodo de ingresos
- **Ruta:** `/revenue` · **Rol:** admin · **Tipo:** seguridad
- **Precondición:** periodo cerrado.
- **Pasos:**
  1. Pulsar «Reabrir período», leer «Pedir la reapertura del periodo», escribir el «Motivo» (obligatorio) y confirmar.
- **Esperado:**
  - No se reabre al instante: sale «Reapertura <código> pedida: espera la aprobación…» con código correlativo (RPE-0001…); el periodo sigue cerrado hasta que otra persona la apruebe.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-102 · Acceso denegado a ingresos
- **Ruta:** `/revenue` · **Rol:** team_lead · **Tipo:** seguridad
- **Precondición:** sesión de un team_lead.
- **Pasos:**
  1. Escribir `/revenue`.
- **Esperado:**
  - «Acceso denegado».
- **Resultado:** ☐ OK ☐ KO — notas:

## Cierre de periodos (Configuración › Finanzas › Cierre de periodos)

### UAT-CLI-103 · Cerrar un mes por ámbito
- **Ruta:** Configuración › Finanzas › Cierre de periodos (`/settings`) · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** mes anterior sin cerrar.
- **Pasos:**
  1. Abrir la sección «Cierre de periodos» y leer el aviso del bloqueo.
  2. En «Cerrar un mes» elegir «Ámbito» (Imputaciones, Gastos, Facturas o Ingresos) y «Periodo» (mes pasado) y pulsar «Cerrar».
  3. Repetir con el mismo mes y ámbito, y con un mes futuro.
  4. Elegir el mes en curso y pulsar «Cerrar»; cancelar y repetir con «Cerrar igualmente».
- **Esperado:**
  - «Periodo cerrado» y aparece en «Meses cerrados» con «Cerrado por». El segundo intento da error de periodo ya cerrado; el mes futuro es rechazado. Con el mes en curso se avisa «El mes <AAAA-MM> no ha terminado» y solo se cierra si se confirma. Queda en auditoría (cierre).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-104 · Un mes cerrado bloquea altas, cambios y bajas
- **Ruta:** Configuración › Finanzas › Cierre de periodos (`/settings`), `/timesheets`, `/expenses` e `/invoices` · **Rol:** employee (luis.vega) y pm · **Tipo:** seguridad
- **Precondición:** mes cerrado en «Imputaciones», «Gastos» y «Facturas».
- **Pasos:**
  1. Como luis.vega intentar imputar horas con fecha de ese mes.
  2. Intentar crear o editar un gasto de ese mes.
  3. Intentar crear o editar una factura emitida en ese mes (y registrar su cobro).
- **Esperado:**
  - Imputar, crear o editar en el mes cerrado da error «periodo cerrado» indicando ámbito y mes; el cobro de la factura sí se admite.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-105 · Reapertura con segregación de funciones
- **Ruta:** Configuración › Finanzas › Cierre de periodos (`/settings`) · **Rol:** pm (ana.torres) y admin · **Tipo:** seguridad
- **Precondición:** mes cerrado.
- **Pasos:**
  1. Como ana.torres pulsar «Pedir reapertura» en un mes y escribir el «Motivo».
  2. Mirar «Peticiones de reapertura» (código, periodo, «Pedida por», estado «Pendiente»).
  3. Comprobar que ana.torres no ve «Aprobar» ni «Rechazar» en su petición.
  4. Como admin pulsar «Aprobar» con un comentario; repetir otra petición y pulsar «Rechazar» (comentario obligatorio).
- **Esperado:**
  - Quien pide no aprueba; al aprobar, el mes desaparece de «Meses cerrados» y se puede modificar; al rechazar queda «Rechazada». Una petición sin decidir en 72 h pasa a «Caducada». Todo queda en auditoría con código y personas por nombre. Sin cierres: «Aún no hay meses cerrados»; sin peticiones: «Sin peticiones de reapertura».
- **Resultado:** ☐ OK ☐ KO — notas:

## Presupuestos y divisas (/budgets)

### UAT-CLI-106 · Ver presupuestos del ejercicio
- **Ruta:** `/budgets` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** demo con presupuestos.
- **Pasos:**
  1. Abrir «Budgets»; título «Presupuestos».
  2. Cambiar «Ejercicio» y «Ámbito».
  3. Leer «Plan del ejercicio», «Plan hasta hoy», «Real» y «Previsión al cierre» y el gráfico «Plan contra real por mes».
  4. Recorrer las pestañas «Presupuestos», «Cuadro de control», «Campañas» y «Plantillas».
- **Esperado:**
  - Las cifras cambian con el ejercicio; «Real» se marca en rojo si supera el plan hasta hoy. Sin presupuestos: «No hay presupuestos».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-107 · Crear un presupuesto de proyecto
- **Ruta:** `/budgets` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** proyecto existente.
- **Pasos:**
  1. Pulsar «Nuevo presupuesto».
  2. Elegir «Ámbito» = proyecto, «Proyecto», «Moneda», «Campaña», «Responsable», fechas de inicio y fin y, opcionalmente, «Plantilla», «Copiar de», «Base» y «Ajuste %».
  3. Pulsar crear.
- **Esperado:**
  - El presupuesto aparece en estado borrador con código correlativo; el botón está deshabilitado sin nombre o fechas. Con ámbito «área» exige un área (si no hay: «No hay áreas: créalas en Ajustes → Departamentos»). Queda en auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-108 · Partidas: añadir, editar y quitar
- **Ruta:** `/budgets` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** presupuesto abierto en borrador.
- **Pasos:**
  1. En la pestaña «Partidas» añadir una de gasto («Gasto o ingreso», «Tipo», «Descripción», «Importe» o «Unidades» y «Precio unitario», «Moneda», «Recurrencia», «Naturaleza»; con CAPEX «Vida (meses)»; «Justificación»).
  2. Añadir una por persona («Persona», «Dedicación %») y otra vacante («Perfil», «Salario bruto anual», «País (ISO)», «Fecha de alta»).
  3. Editar una partida con «Editar partida» y quitar otra confirmando «¿Quitar esta partida del presupuesto?».
- **Esperado:**
  - Las partidas suman en «Ingresos» y gastos y el total del presupuesto se recalcula; «Añadir» está deshabilitado mientras falten datos obligatorios. En auditoría queda cada cambio.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-109 · Enviar, aprobar o rechazar un presupuesto
- **Ruta:** `/budgets` · **Rol:** pm (ana.torres) y admin · **Tipo:** funcional
- **Precondición:** presupuesto en borrador.
- **Pasos:**
  1. Pulsar enviar a aprobación.
  2. Como persona aprobadora comprobar que «Rechazar» está deshabilitado sin «Motivo del rechazo (obligatorio para rechazar)» y pulsarlo con motivo.
  3. Volver a enviar y pulsar «Aprobar».
  4. En uno aprobado crear una nueva versión y pulsar «Abrir la aprobada».
- **Esperado:**
  - El estado pasa por enviado, rechazado y aprobado; la versión aprobada queda congelada y las ediciones van a una versión nueva. Queda auditoría con quién decidió.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-110 · Seguimiento, IA y herramientas, escenarios y supuestos
- **Ruta:** `/budgets` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** presupuesto aprobado con partidas de IA y herramientas (demo «Contecflow · plataforma PSA a medida»).
- **Pasos:**
  1. Abrir las pestañas «Seguimiento», «IA y herramientas», «Control», «Cierre y detalle», «Pedidos y traspasos» y «Estructura».
  2. En «Escenarios y versiones» crear un escenario con nombre y cambiar la inflación; elegir «Comparar con» y pulsar «Comparar».
  3. En «Supuestos» editar «Otros supuestos (notas)» y guardar.
- **Esperado:**
  - Seguimiento muestra «Mes», «Plan», «Real», «Desviación» y la columna «Consumo» por tipo con semáforo; «IA y herramientas» muestra Plan, Real y Previsión; la comparación muestra una columna por versión.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-111 · Campañas y plantillas de presupuesto
- **Ruta:** `/budgets` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. En «Campañas» crear una (nombre, ejercicio, fecha límite, «Instrucciones»), y pulsar «Cerrar» y volver a abrirla.
  2. En «Plantillas» elegir «Desde el presupuesto», nombrar y pulsar «Guardar como plantilla»; después «Quitar».
- **Esperado:**
  - Una campaña cerrada no admite presupuestos nuevos; las plantillas salen en «Nuevo presupuesto». Sin ellas: «Sin campañas» y «Sin plantillas». Auditoría de cada alta o cambio.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-112 · Divisas: tipos de cambio y actualización
- **Ruta:** Configuración › Divisas (`/settings`) y `/budgets` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** tipos del BCE cargados en la demo.
- **Pasos:**
  1. En Configuración › Divisas leer la última fecha publicada y los días sin actualizar.
  2. Pulsar «Actualizar ahora» y «Cargar histórico» desde una fecha.
  3. Buscar una moneda o fecha en la tabla paginada.
  4. En un presupuesto con precios en otra moneda comprobar que cada mes se convierte al tipo de ese mes y el aviso de tipos antiguos.
- **Esperado:**
  - Se actualizan los tipos y queda una entrada de sincronización en auditoría; la conversión usa el tipo de la fecha de cada importe.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-113 · Acceso denegado a presupuestos y divisas
- **Ruta:** `/budgets` · **Rol:** hr (rrhh@example.com) · **Tipo:** seguridad
- **Precondición:** sesión como rrhh@example.com; otra como pm.
- **Pasos:**
  1. Escribir `/budgets` como rrhh@example.com.
  2. Como pm abrir Configuración › Divisas y probar «Actualizar ahora».
- **Esperado:**
  - RRHH ve «Acceso denegado». El PM puede consultar los tipos pero «Actualizar ahora» y «Cargar histórico» son solo de dirección (error de permisos).
- **Resultado:** ☐ OK ☐ KO — notas:

## Subcontratistas (/subcontractors)

### UAT-CLI-114 · Lista, cifras, filtro y orden
- **Ruta:** `/subcontractors` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** demo con subcontratistas.
- **Pasos:**
  1. Abrir «Subcontractors»; título «Subcontratistas».
  2. Leer «Activos», «Horas registradas», «Facturas pendientes», «Freelance», «Empresas», «Documentos a revisar», «Revisiones de riesgo vencidas», «Estados de cuenta por aprobar» y «Previsión del mes».
  3. Filtrar por «Rol» y volver a «Todos los roles».
  4. Ordenar por «Empresa / Nombre», «Código», «Email», «Personas», «Asignaciones» y «Estado».
- **Esperado:**
  - El filtro acota la lista; sin coincidencias: «Ningún tercero con ese rol»; sin ninguno: «Sin subcontratistas».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-115 · Crear, editar y eliminar un subcontratista
- **Ruta:** `/subcontractors` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Pulsar «Nuevo subcontratista», rellenar nombre, empresa, email, teléfono, NIF / VAT y moneda, y guardar.
  2. Pulsar «Editar <nombre>», cambiar «Teléfono» y pulsar «Guardar cambios».
  3. Pulsar «Eliminar <nombre>» y confirmar «¿Eliminar a "<nombre>"?».
- **Esperado:**
  - «Subcontratista actualizado» y «Subcontratista eliminado»; con el nombre vacío no se guarda; el código es correlativo. Queda auditoría de alta, cambio y baja.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-116 · Ficha del subcontratista y pestañas
- **Ruta:** `/subcontractors` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** subcontratista con asignaciones.
- **Pasos:**
  1. Abrir un subcontratista; ver «Personas», «Asignaciones», «Horas registradas», «Coste acumulado» y «Facturas pendientes».
  2. Recorrer «Resumen», «Personas», «Asignaciones», «Horas», «Contratos y precios», «Servicios», «Paquetes de trabajo», «Consumo y facturación», «Rendimiento» y «Cumplimiento».
  3. Pulsar «Volver».
- **Esperado:**
  - Cada pestaña carga sin errores; «Volver» regresa a la lista.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-117 · Asignaciones, horas y facturas del subcontratista
- **Ruta:** `/subcontractors` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** persona dada de alta en el subcontratista.
- **Pasos:**
  1. En «Asignaciones» crear una asignación (deshabilitado sin personas: «Da de alta antes a una persona…»), registrar horas con «Registrar horas» y pulsar «Terminar asignación».
  2. En «Consumo y facturación» pulsar «Registrar factura», luego «Aprobar» y después «Marcar pagada» (pagos parciales, rechazo y reapertura: UAT-CLI-143).
- **Esperado:**
  - Avisos «Asignación creada», «Horas registradas», «Factura registrada», «Asignación terminada»; la factura pasa de recibida a aprobada y a pagada; quien aprobó la factura no puede registrar su pago (segregación de funciones). La tabla de horas tiene columnas «Fecha», «Persona», «Horas», «Descripción», «Ref. tarea», «Coste» y «Proyecto». Auditoría de cada paso.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-118 · Acceso a subcontratistas por rol
- **Ruta:** `/subcontractors` · **Rol:** employee (luis.vega) y team_lead · **Tipo:** seguridad
- **Precondición:** sesiones de luis.vega y de un team_lead.
- **Pasos:**
  1. Como luis.vega escribir `/subcontractors`.
  2. Como team_lead abrir la pantalla y buscar «Nuevo subcontratista» y los botones de editar y eliminar.
- **Esperado:**
  - El empleado ve «Acceso denegado». El team_lead consulta pero no ve «Nuevo subcontratista», ni «Editar» ni «Eliminar» (solo dirección y PM gestionan).
- **Resultado:** ☐ OK ☐ KO — notas:

## Clientes internos (/internal-clients)

### UAT-CLI-119 · Cuadro de dirección
- **Ruta:** `/internal-clients` · **Rol:** pm (carlos.ruiz) · **Tipo:** funcional
- **Precondición:** unidades internas en la demo.
- **Pasos:**
  1. Abrir «Internal clients»; título «Clientes internos».
  2. Mirar la pestaña «Cuadro de dirección» y abrir una unidad.
- **Esperado:**
  - Una tabla con las unidades internas, sus costes y presupuesto; sin unidades: «No hay unidades internas — Marca un cliente como «Interno» en Clientes…». La unidad abierta pasa a la pestaña «Unidad».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-120 · Ficha de unidad: personas, coste, aplicaciones, SLA y adopción
- **Ruta:** `/internal-clients` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** unidad con personas y tickets.
- **Pasos:**
  1. En «Unidad» elegir la unidad.
  2. Añadir a una persona con «Persona» y «Papel» y quitarle el papel con «Quitar papel» confirmando.
  3. Revisar «Líneas», «Aplicaciones propias y TCO» y «SLA por prioridad».
  4. En adopción pulsar «Nueva acción», rellenar «Tipo», «Estado» y el título, guardar; editar y borrar.
- **Esperado:**
  - «Guardado»; sin ninguna persona: «No se ha deducido ninguna persona»; el botón de guardar está deshabilitado sin título. Auditoría de designaciones y acciones.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-121 · Beneficios de proyecto
- **Ruta:** `/internal-clients` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** proyecto de una unidad interna.
- **Pasos:**
  1. En «Beneficios» elegir «Proyecto» (si no hay: «Elige un proyecto»).
  2. Pulsar «Nuevo beneficio», elegir «Tipo» y «Responsable», rellenar nombre, línea base, objetivo y valor real, y guardar.
  3. Editar y borrar confirmando.
- **Esperado:**
  - El beneficio aparece en «Caso de negocio y beneficios» con su valor real; «Guardar» deshabilitado con nombre vacío. Auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-122 · Cargos internos: generar borrador, emitir y anular
- **Ruta:** `/internal-clients` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** unidad en modo chargeback con «Cuenta ERP».
- **Pasos:**
  1. En «Cargos» pulsar «Generar borrador», elegir «Unidad» y «Periodo» y pulsar «Generar».
  2. Abrir el cargo y pulsar «Emitir».
  3. Pulsar «Anular» con una nota.
  4. Filtrar por «Unidad», «Periodo» y «Estado» (Borrador, Por aprobar, Emitido, Exportado, Anulado).
- **Esperado:**
  - «Borrador generado» con el coste del mes; al emitir recibe número correlativo; los cargos que exceden el presupuesto muestran «Excede el presupuesto» y pasan a «Por aprobar» («Te toca aprobar» a quien debe aprobar). Sin cargos: «No hay cargos — Genera el borrador de una unidad y un mes.». Auditoría de emitir y anular.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-123 · Aprobar o rechazar un cargo con segregación
- **Ruta:** `/internal-clients` · **Rol:** admin y pm · **Tipo:** seguridad
- **Precondición:** cargo en «Por aprobar».
- **Pasos:**
  1. Como la persona que lo generó intentar aprobarlo.
  2. Como otra persona con permiso pulsar «Rechazar» con nota y repetir con «Aprobar».
- **Esperado:**
  - Quien lo generó no puede aprobarlo; el rechazo y la aprobación exigen nota y quedan en auditoría. Un PM puede generar borradores pero no emitir ni anular (solo dirección).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-124 · Exportar los cargos para el ERP
- **Ruta:** `/internal-clients` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** cargos emitidos del periodo.
- **Pasos:**
  1. Pulsar «Exportar legible» y revisar el fichero.
  2. Pulsar «Asientos para el ERP».
  3. Ver el estado de los cargos.
- **Esperado:**
  - «Exportar legible» no marca nada; «Asientos para el ERP» genera el fichero de intercambio y marca los cargos como «Exportado». Un cargo de chargeback sin «Cuenta ERP» no se exporta. Auditoría de la exportación.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-125 · Servicios compartidos y su reparto
- **Ruta:** Configuración (sección de clientes internos, `/settings`) · **Rol:** admin · **Tipo:** funcional
- **Precondición:** unidades internas.
- **Pasos:**
  1. En «Servicios compartidos» pulsar «Nuevo servicio compartido», rellenar nombre, «Descripción», importe mensual, «Criterio de reparto» y «Activo».
  2. Pulsar «Vista previa del reparto» y revisar la tabla «Unidad», «Inductor», «%» e «Importe».
  3. Editar y borrar.
  4. En «Cuenta de TI de los asientos» escribir una cuenta y guardar.
- **Esperado:**
  - El reparto suma el 100 % (si no suma, «Guardar» está deshabilitado); «Guardado» y «Borrado». Sin servicios: «No hay servicios compartidos». Auditoría.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-126 · Acceso denegado a clientes internos
- **Ruta:** `/internal-clients` · **Rol:** hr (rrhh@example.com) y employee · **Tipo:** seguridad
- **Precondición:** sesiones de rrhh@example.com y luis.vega.
- **Pasos:**
  1. Escribir `/internal-clients` con ambos.
  2. Como luis.vega abrir «Mi departamento».
- **Esperado:**
  - «Acceso denegado» para ambos. «Mi departamento» muestra solo las unidades de la persona (o «No perteneces a ninguna unidad interna») y el coste solo si tiene permiso.
- **Resultado:** ☐ OK ☐ KO — notas:

## Escenarios what-if (/scenarios)

### UAT-CLI-127 · Crear un escenario con proyectos hipotéticos y calcularlo
- **Ruta:** `/scenarios` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Abrir «What-If Scenarios»; título «Escenarios what-if».
  2. Pulsar «Nuevo escenario»; rellenar nombre, descripción y «Horizonte de simulación (semanas)» (4 a 52).
  3. En «Añadir proyectos hipotéticos» escribir «Nombre del proyecto», «Total horas», «Inicio» y «Fin» y pulsar «Añadir proyecto».
  4. Pulsar «Crear escenario».
  5. Seleccionarlo y pulsar «Calcular».
- **Esperado:**
  - El escenario aparece en la lista; tras calcular salen «Resultado» (viable o no), «Semanas sobrecargadas», «Utilización media» y «Demanda total». Sin escenarios: «Sin escenarios — Crea un escenario para simular el impacto en capacidad»; sin selección: «Selecciona un escenario».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-128 · Validación y eliminación de escenarios
- **Ruta:** `/scenarios` · **Rol:** pm · **Tipo:** negativo
- **Precondición:** escenario creado.
- **Pasos:**
  1. Abrir «Nuevo escenario» sin nombre y comprobar «Crear escenario» deshabilitado; poner un horizonte de 100.
  2. Pulsar «Eliminar», cancelar y luego confirmar «¿Eliminar este escenario?».
- **Esperado:**
  - No se crea con nombre vacío o un horizonte fuera de rango; el escenario desaparece al confirmar. Auditoría de alta y baja.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-129 · Acceso denegado a escenarios
- **Ruta:** `/scenarios` · **Rol:** employee (diego.mora) · **Tipo:** seguridad
- **Precondición:** sesión como diego.mora.
- **Pasos:**
  1. Escribir `/scenarios`.
- **Esperado:**
  - «Acceso denegado».
- **Resultado:** ☐ OK ☐ KO — notas:

## NPS y salud del cliente (/nps)

### UAT-CLI-130 · Ranking de salud y salud de un cliente
- **Ruta:** `/nps` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** demo con instantáneas de salud.
- **Pasos:**
  1. Abrir «NPS & Health»; título «NPS y salud del cliente».
  2. Mirar «Ranking de salud» y, sin seleccionar nada, el mensaje «Selecciona un cliente para ver el NPS y la salud».
  3. Abrir un cliente y leer «Salud actual», «Componentes de la salud» (NPS, Entrega, Presupuesto, Tickets y portal), «NPS» (Promotores, Pasivos, Detractores) y «Tendencia de salud».
  4. Pulsar «Calcular salud».
- **Esperado:**
  - Salen las cifras y los gráficos y «Calculando…» mientras se recalcula. Un componente sin datos se muestra con la ayuda «Sin datos: su peso se reparte entre los demás». Sin clientes: «Sin clientes»; sin tendencia: «Sin datos de tendencia» o «Sin instantáneas de salud».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-131 · Registrar una encuesta NPS
- **Ruta:** `/nps` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** cliente seleccionado.
- **Pasos:**
  1. En «Registrar nueva encuesta NPS» comprobar que la «Puntuación (0–10)» viene con 9 marcada y pulsar otra (por ejemplo 3).
  2. Escribir «Encuestado» y un «Comentario (opcional)».
  3. Pulsar «Registrar respuesta NPS».
- **Esperado:**
  - Se muestra «Enviando…»; la respuesta se registra, el NPS del cliente se recalcula (una puntuación de 3 cuenta como detractor) y el formulario se limpia (la puntuación vuelve a 9). Auditoría del alta.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-132 · Formulario de NPS sin cliente elegido
- **Ruta:** `/nps` · **Rol:** pm · **Tipo:** negativo
- **Precondición:** ningún cliente seleccionado.
- **Pasos:**
  1. Mirar el panel derecho sin elegir cliente.
- **Esperado:**
  - No se ofrece «Registrar nueva encuesta NPS»; solo «Selecciona un cliente para ver el NPS y la salud». No se puede registrar una respuesta sin cliente.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-133 · Acceso denegado a NPS
- **Ruta:** `/nps` · **Rol:** employee (elena.pardo) · **Tipo:** seguridad
- **Precondición:** sesión como elena.pardo.
- **Pasos:**
  1. Escribir `/nps`.
- **Esperado:**
  - «Acceso denegado».
- **Resultado:** ☐ OK ☐ KO — notas:

## Idioma y rendimiento del grupo

### UAT-CLI-134 · Idioma de las pantallas de finanzas
- **Ruta:** `/invoices`, `/pipeline`, `/clients` · **Rol:** pm · **Tipo:** i18n
- **Precondición:** idioma de la persona cambiable.
- **Pasos:**
  1. Cambiar el idioma a inglés y luego a chino y abrir las tres pantallas.
- **Esperado:**
  - Títulos, botones, estados y mensajes cambian de idioma sin textos en blanco ni claves a la vista; los importes y fechas usan el formato del idioma.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-135 · Rendimiento de las pantallas de finanzas
- **Ruta:** `/invoices`, `/clients`, `/pipeline`, `/profitability` · **Rol:** admin · **Tipo:** rendimiento
- **Precondición:** demo completa (años de historia).
- **Pasos:**
  1. Abrir cada pantalla con la herramienta de red del navegador abierta.
- **Esperado:**
  - Cada pantalla carga en menos de 300 ms de servidor por consulta principal y con menos de 30 consultas a la base, sin recarga innecesaria de datos; la lista de facturas pagina sin bloquear la pantalla.
- **Resultado:** ☐ OK ☐ KO — notas:

## Todo se abre, se edita y se enlaza

### UAT-CLI-136 · Del cliente a todo lo suyo
- **Ruta:** `/clients` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Cliente con proyectos, tickets, facturas, contratos, licencias y teléfono.
- **Pasos:**
  1. Abrir el cliente y pulsar las pastillas de arriba.
  2. Abrir un proyecto, un ticket, una factura, un contrato y una licencia, volviendo cada vez.
  3. Pulsar el teléfono, el correo y la web.
  4. Copiar la dirección del navegador con la ficha abierta y abrirla en otra pestaña.
- **Esperado:**
  - Cada pastilla cambia de pestaña y cada enlace abre la ficha exacta, con su código y su nombre.
  - El correo y el teléfono abren la aplicación del equipo; la web, su página.
  - La dirección copiada abre la misma ficha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-137 · Oportunidad: actividades, proyecto y motivo de no editar
- **Ruta:** `/pipeline` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Una oportunidad abierta y otra ya convertida en proyecto.
- **Pasos:**
  1. Abrir la tarjeta desde el tablero.
  2. En «Actividades» elegir «Llamada», escribir qué ha pasado y pulsar «Apuntar».
  3. Generar la propuesta eligiendo «Plantilla de la propuesta».
  4. Abrir la convertida y pulsar su proyecto.
- **Esperado:**
  - La actividad queda en la lista; sin ninguna: «Sin actividades apuntadas».
  - La propuesta usa la plantilla elegida.
  - La convertida no se edita y dice por qué: «Ya es un proyecto: sus datos se cambian en el proyecto, no aquí».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-138 · Plantillas de propuesta
- **Ruta:** `/settings/propuestas` · **Rol:** pm (ana.torres) y employee (luis.vega) · **Tipo:** funcional
- **Precondición:** Ninguna plantilla propia.
- **Pasos:**
  1. Abrir Configuración › Finanzas › «Plantillas de propuesta».
  2. Pulsar «Nueva plantilla», escribir nombre y texto con alguna de las variables indicadas y guardar.
  3. Editarla y borrarla.
  4. Con Luis, abrir la dirección.
- **Esperado:**
  - Sin ninguna: «Sin plantillas propias». La nueva se puede elegir al generar una propuesta, con las variables rellenas.
  - Borrarla no cambia las propuestas ya generadas.
  - Luis recibe acceso denegado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-139 · Contrato: qué se edita en borrador y qué no
- **Ruta:** `/contracts` · **Rol:** pm (ana.torres) y admin · **Tipo:** negativo
- **Precondición:** Un contrato en borrador sin órdenes y otro activo con órdenes.
- **Pasos:**
  1. En el borrador pulsar «Editar» y cambiar cliente, tipo e inicio.
  2. En el activo pulsar «Editar».
  3. Editar una orden de trabajo entera: nombre, importe, horas y fechas.
  4. Pulsar el proyecto y el cliente.
  5. Con `admin`, eliminar el borrador; intentarlo en el activo.
- **Esperado:**
  - El borrador guarda los tres datos.
  - En el activo no se cambian: «El contrato ya no es un borrador: su cliente, su tipo y su inicio no se cambian. Para cambiarlos, cancélalo y crea otro».
  - La orden muestra «Orden de trabajo guardada» y la ficha se pone al día sin cerrarla.
  - El activo no se elimina: «No se elimina: tiene órdenes de trabajo. Puedes cancelarlo desde «Editar»».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-140 · Hito: editar, borrar e importe fijo
- **Ruta:** `/milestone-billing` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Dos hitos pendientes, otro con la aprobación pedida y otro facturado.
- **Pasos:**
  1. Editar un pendiente: nombre, fecha e importe.
  2. Editar el que tiene la aprobación pedida.
  3. Borrar el otro pendiente y confirmar.
  4. Pulsar una insignia de estado.
  5. En el facturado pulsar la factura generada.
- **Esperado:**
  - Aparece «Hito guardado» y queda en la auditoría con el antes y el después.
  - En el que espera aprobación se cambian nombre y fecha, pero no el importe: «El importe no se puede cambiar: ya se ha pedido su aprobación, está aprobado o está facturado».
  - La insignia filtra la lista. La factura se abre en su ficha.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-141 · Factura: proyecto, cliente y enlace de pago
- **Ruta:** `/invoices` · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** Una factura enviada y la pasarela de pago configurada.
- **Pasos:**
  1. Abrir la factura y pulsar su proyecto y su cliente.
  2. Pulsar «Enlace de pago», copiarlo y abrirlo.
  3. Terminar el pago de prueba.
- **Esperado:**
  - Cada enlace abre su ficha.
  - «Enlace de pago copiado». Al volver de pagar se abre esa misma factura.
  - Sin pasarela configurada, el botón da un aviso que dice qué falta.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-142 · Ingresos: contrato, obligaciones y cierres
- **Ruta:** `/revenue` · **Rol:** admin · **Tipo:** auditoría
- **Precondición:** Un contrato de ingresos con una obligación pendiente y un mes cerrado con notas.
- **Pasos:**
  1. Abrir el contrato, editarlo y pulsar su proyecto.
  2. Marcar la obligación como cumplida sin fecha y después desmarcarla.
  3. Abrir un cierre.
  4. Borrar un contrato de prueba.
- **Esperado:**
  - Cumplida sin fecha, toma la de hoy; al desmarcarla se quita.
  - El cierre enseña quién lo hizo, cuándo y sus notas.
  - Cada edición queda en la auditoría con el antes y el después.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-143 · Factura recibida: pagos parciales, rechazo y reapertura
- **Ruta:** `/subcontractors` · **Rol:** pm (ana.torres) y admin · **Tipo:** funcional
- **Precondición:** Una factura recibida de un proveedor, aprobada por Ana, y otra sin aprobar.
- **Pasos:**
  1. Abrir la factura y cambiar su descripción.
  2. Con `admin`, pulsar «Registrar pago» por la mitad y después por el resto.
  3. En la otra pulsar «Rechazar» y después «Volver a recibida».
  4. Con Ana, intentar pagar una que ella aprobó.
- **Esperado:**
  - El importe no se edita: «El importe es el del documento del proveedor: si está mal, rechaza la factura y registra la correcta».
  - Con medio pago, la ficha enseña lo pagado y lo pendiente; completa, pasa a pagada.
  - La rechazada vuelve a recibida al reabrirla.
  - Quien aprobó no puede pagarla, ni con «Registrar pago» ni con «Marcar pagada».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-144 · Proveedor: asignación, parte, tarifa, paquete y consumo
- **Ruta:** `/subcontractors` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** Proveedor con una asignación viva, un parte manual, otro facturado, un paquete con tareas y un consumo escrito a mano.
- **Pasos:**
  1. Pulsar «Editar asignación», cambiar la fecha de fin y guardar.
  2. Corregir el parte manual; buscar el botón en el facturado.
  3. En «Tarifas por hora» dar de alta una tarifa y borrarla.
  4. Abrir el paquete y una de sus tareas.
  5. Pulsar «Corregir consumo» y cambiar la cantidad.
- **Esperado:**
  - El coste del parte se recalcula con la tarifa vigente. El facturado dice «Facturado: no se cambia».
  - Una tarifa en uso no se borra.
  - El paquete enseña alcance, fechas, precio, criterios y tareas.
  - Un consumo ya liquidado dice «En un estado de cuenta: no se cambia».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-145 · Presupuestos: datos, campaña y plantilla
- **Ruta:** `/budgets` · **Rol:** pm (ana.torres) y admin · **Tipo:** funcional
- **Precondición:** Un presupuesto en borrador, otro aprobado, una campaña abierta y una plantilla.
- **Pasos:**
  1. En el borrador pulsar «Editar datos» y cambiar nombre y responsable.
  2. Buscar el botón en el aprobado.
  3. Con `admin`, editar la campaña y ampliar su plazo.
  4. Abrir la plantilla, pulsar «Añadir partida» y guardar.
  5. En el seguimiento, pulsar un gasto y un pedido del real.
- **Esperado:**
  - El aprobado no se edita: hace falta una versión nueva.
  - El plazo nuevo se ve en la campaña.
  - Los presupuestos ya creados con la plantilla no cambian.
  - El apunte abre su gasto o su pedido; las horas salen en texto.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-146 · Portal por dentro: sesión de prueba, documento, respuesta y enlace
- **Ruta:** `/client-portal` · **Rol:** pm (ana.torres) · **Tipo:** negativo
- **Precondición:** Una sesión de prueba sin firmar y otra firmada, un documento sin firmar y otro firmado, y una petición respondida sin decisión del cliente.
- **Pasos:**
  1. Editar la sesión sin firmar y reabrir una incidencia cerrada; abrir la firmada.
  2. Pulsar «Editar el documento» y después «Retirar del portal» en el documento sin firmar; abrir el firmado.
  3. Leer la petición entera y pulsar «Corregir la respuesta».
  4. En «Enlaces de seguimiento» pulsar «Crear enlace», copiarlo y abrirlo en una ventana privada.
  5. Pulsar «Revocar», confirmar y recargar la ventana privada.
- **Esperado:**
  - Lo firmado no se cambia: «El cliente ya firmó esta sesión: es evidencia y no se edita. Crea otra para volver a probar»; «El cliente ya lo firmó: es evidencia y no se cambia ni se retira».
  - El documento retirado desaparece del portal del cliente y «Volver a publicar» lo devuelve.
  - La respuesta no se puede corregir cuando el cliente ya decidió.
  - El enlace enseña el proyecto sin datos internos y, revocado, deja de abrirse.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-147 · Resumen, rentabilidad, NPS y escenarios: abrir y corregir
- **Ruta:** `/finance-dashboard`, `/profitability`, `/nps`, `/scenarios` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** Más de 8 proyectos con datos, un tipo de cambio, respuestas de NPS y un escenario calculado.
- **Pasos:**
  1. En el resumen pulsar «Ver todos» en los proyectos y abrir uno.
  2. Editar un tipo de cambio en su fila, con su fecha; borrar uno puesto a mano y buscar la misma acción en uno oficial (no la tiene).
  3. En rentabilidad abrir el proyecto y ver a todas las personas.
  4. En NPS filtrar las «Respuestas» por categoría y leer un comentario.
  5. En el escenario pulsar «Editar escenario», quitar un proyecto y guardar.
- **Esperado:**
  - Salen todos los proyectos. El tipo de cambio se corrige. El puesto a mano se borra, con auditoría; el oficial no tiene esa acción.
  - Las respuestas se leen enteras; las anónimas dicen «Sin nombre».
  - El escenario pierde su resultado y pide calcularlo otra vez.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-148 · Paneles al instante y cifras al día tras un cambio
- **Ruta:** `/budgets`, `/profitability`, `/resource-forecast` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** Un presupuesto de proyecto del año en curso y un proyecto con horas. Redis en marcha.
- **Pasos:**
  1. Abrir Presupuestos, esperar dos minutos y volver a abrirlo.
  2. Imputar 2 horas en el proyecto del presupuesto, esperar un minuto y abrir Presupuestos.
  3. Aprobar un gasto del proyecto y abrir Presupuestos enseguida.
- **Esperado:**
  - La segunda apertura es inmediata y con las mismas cifras.
  - Las horas suman en el real pasado un minuto como mucho.
  - El gasto aparece en el acto.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-149 · Rectificar entera una factura sin cobrar
- **Ruta:** `/invoices` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** Una factura enviada, sin cobros, con horas facturadas.
- **Pasos:**
  1. Abrirla, pulsar «Rectificar», elegir «Importe erróneo», marcar «Volver a facturar las horas y los hitos de esta factura» y pulsar «Crear borrador».
  2. En el borrador que se abre, comprobar las líneas y el total en negativo y pulsar «Enviar».
  3. Abrir la original desde «Rectifica a». Descargar el PDF de la rectificativa.
  4. Crear una factura del mismo proyecto y periodo y pulsar «Generar líneas».
- **Esperado:**
  - La rectificativa tiene número `REC-` y queda «Saldada»; la original, «Rectificada», sin nada por cobrar y con un cobro «Compensación» que no se puede quitar ni conciliar.
  - El indicador «Pendiente» baja en el importe de la original.
  - El PDF dice «Factura rectificativa», a cuál rectifica, su fecha y el motivo.
  - Las horas vuelven a salir para facturar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-150 · Rectificar una parte de una factura cobrada y devolver el dinero
- **Ruta:** `/invoices` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** Una factura cobrada del todo con dos líneas.
- **Pasos:**
  1. Pulsar «Rectificar» con motivo «Devolución»; en el borrador pulsar «Editar», quitar una línea, dejar la otra en una cantidad menor y guardar.
  2. Emitirla y mirar «Devoluciones al cliente».
  3. Pulsar «Registrar devolución», intentar un importe mayor que lo pendiente, corregirlo, guardar y conciliar.
  4. Volver a la original y pulsar «Rectificar» otra vez.
- **Esperado:**
  - Queda «Pendiente de devolver» el importe de la rectificativa. Pasarse da un mensaje claro. Con la devolución queda «Saldada».
  - La segunda rectificativa propone solo lo que falta por rectificar.
  - Con «Volver a facturar» marcado en una factura de horas, solo vuelven a salir como facturables las horas de las líneas rectificadas enteras.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-151 · Lo que no se puede hacer con una rectificativa
- **Ruta:** `/invoices` · **Rol:** pm · **Tipo:** negativo
- **Precondición:** Una factura con una rectificativa en borrador y otra rectificativa ya emitida.
- **Pasos:**
  1. Pulsar «Rectificar» en la que ya tiene borrador.
  2. En el borrador, poner una cantidad mayor que la original y guardar; poner una cantidad positiva y guardar.
  3. Abrir la emitida y buscar «Anular», «Rectificar», «Editar» y «Enlace de pago».
- **Esperado:**
  - Dice el número del borrador que hay que terminar o borrar.
  - No deja pasar del total de la original ni usar cantidades positivas; lo rechazado no se guarda.
  - La emitida no tiene ninguna de esas acciones.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-152 · Cobrar y rectificar con el mes cerrado, y verlo en el portal
- **Ruta:** `/settings/cierre-de-periodos`, `/invoices`, `/portal` · **Rol:** admin y cliente · **Tipo:** funcional
- **Precondición:** Una factura enviada del mes anterior de un cliente con acceso al portal.
- **Pasos:**
  1. Cerrar las facturas de ese mes. Apuntar un cobro parcial en la factura.
  2. Rectificarla y emitir la rectificativa con fecha de hoy. Intentar otra con fecha del mes cerrado.
  3. Entrar en el portal como el cliente y abrir «Facturas».
- **Esperado:**
  - El cobro y la rectificación se guardan sin reabrir el mes. Con fecha del mes cerrado no deja.
  - El cliente ve la original «Rectificada» y la rectificativa «Pendiente de devolver», con la factura que corrige, sin botón de pagar, y descarga su PDF.
- **Resultado:** ☐ OK ☐ KO — notas:

## Facturas recurrentes (/invoices?tab=recurrentes)

### UAT-CLI-153 · Alta, edición y lista de facturas recurrentes
- **Ruta:** `/invoices?tab=recurrentes` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** un proyecto con cliente.
- **Pasos:**
  1. Abrir la pestaña «Facturas recurrentes» y pulsar «Nueva factura recurrente».
  2. Elegir el proyecto (se propone su cliente), importe, moneda, «Cada cuánto» y próxima emisión; guardar.
  3. Editarla (lápiz) y cambiar el importe y la frecuencia.
- **Esperado:**
  - Sin ninguna, se ve el estado vacío con el botón de alta. «Cada cuánto» y «Moneda» solo ofrecen los valores del servidor (semanal, mensual, trimestral, anual; las monedas de la empresa).
  - La fila muestra nombre, cliente por su nombre, proyecto con código y nombre, importe con su moneda, frecuencia, próxima emisión y «Activa». Ningún identificador.
  - Un importe vacío o negativo, o una fecha de fin anterior a la próxima emisión, no se guarda y se explica. Auditoría del alta y de la edición.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-154 · Pausar, activar y borrar una factura recurrente
- **Ruta:** `/invoices?tab=recurrentes` · **Rol:** pm · **Tipo:** funcional
- **Precondición:** una factura recurrente activa.
- **Pasos:**
  1. Pulsar «Pausar», luego «Activar».
  2. Pulsar «Borrar» y confirmar.
- **Esperado:**
  - El estado pasa a «Pausada» y vuelve a «Activa». Borrar pide confirmación; al confirmar desaparece y las facturas ya emitidas se quedan. Auditoría de la edición y de la baja.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-155 · Sin permiso de facturación no hay facturas recurrentes
- **Ruta:** `/invoices` · **Rol:** employee (luis.vega) · **Tipo:** seguridad
- **Precondición:** sesión sin `facturacion.gestionar`.
- **Pasos:**
  1. Escribir `/invoices?tab=recurrentes`. Llamar a `GET /api/v1/bookings/recurring`.
- **Esperado:**
  - No se ve la pestaña ni ningún botón de alta, edición o borrado; la API responde 403.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-156 · Importar clientes y contactos desde Excel
- **Ruta:** `/clients` (botón «Importar») · **Rol:** pm (ana.torres) · **Tipo:** funcional
- **Precondición:** existe el cliente «Acme Industries SA» en la empresa. PENDIENTE 98.
- **Pasos:**
  1. Pulsar «Importar» y «Descargar plantilla»; abrir el Excel.
  2. Rellenar: fila 2 «Nórdica Logística» con contacto «Eva Ruiz» (principal: Sí); fila 3 «Nórdica Logística» con contacto «Pablo Sanz»; fila 4 «Acme Industries SA» con un contacto nuevo; fila 5 «Acme Industries SA» sin contacto.
  3. Subirlo y pulsar «Revisar».
  4. Pulsar «Importar 3 filas» y cerrar.
- **Esperado:**
  - La plantilla trae las cabeceras en el idioma de la persona (repetir en inglés y chino), una fila de ejemplo y la hoja «Valores admitidos» con los estados del cliente por su nombre, nunca códigos técnicos.
  - La revisión dice: filas 2 a 4 «Nueva» (alta del cliente y del contacto; alta del contacto; alta del contacto) y la 5 «Ya existe». Los avisos dicen que es todo o nada y que el fichero no se guarda.
  - El resultado dice «Clientes: 1 · Contactos: 3». La lista muestra «Nórdica Logística» con Eva como contacto principal y Acme no se duplica.
  - Auditoría: «CREATE» del cliente con origen importación y su fila, los «CREATE» de los contactos y un «IMPORT» con el resumen. Sin identificadores en pantalla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-157 · Importar clientes: errores, fichero dañado y permisos
- **Ruta:** `/clients` (botón «Importar») · **Rol:** pm; luis.vega (employee) · **Tipo:** negativo
- **Precondición:** la plantilla de clientes descargada. PENDIENTE 98.
- **Pasos:**
  1. Subir un Excel con una fila sin nombre, otra con correo «ana@» y otra con estado «Durmiendo».
  2. Subir un fichero .xlsx dañado (por ejemplo, un .txt renombrado).
  3. Subir un Excel sin la columna «Nombre».
  4. Con luis.vega, abrir `/clients`.
  5. Con un usuario hr o team_lead que vea la lista de clientes, buscar el botón «Importar».
- **Esperado:**
  - Paso 1: cada fila sale «Con errores» con la columna y el motivo en el idioma de la persona («Falta este dato, que es obligatorio», «Correo no válido: ana@», «Valor no permitido: Durmiendo. Válidos: …»); el botón de importar está desactivado y no se crea nada.
  - Paso 2: «No se puede leer el fichero: no es un Excel válido o está dañado» (422), nunca un error interno.
  - Paso 3: «Faltan columnas obligatorias: Nombre…».
  - Paso 4: no ve la lista ni el botón (y la API responde 403 a la plantilla, la vista previa y la confirmación).
  - Paso 5: no ve el botón y la API responde 403: importar clientes exige lo mismo que darlos de alta a mano (dirección o PM, capacidad «Dirigir clientes»; PENDIENTE 99).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-CLI-158 · Cuándo se calcularon las cifras de presupuestos y rentabilidad
- **Ruta:** `/budgets` (pestañas «Presupuestos» y «Cuadro de control»), `/profitability` · **Rol:** admin · **Tipo:** funcional
- **Precondición:** resúmenes precalculados en marcha (`RESUMENES_PRECALCULADOS_ACTIVO=true`, Redis arriba) y la tarea ya pasó una vez. PENDIENTE 159.
- **Pasos:**
  1. Abrir Presupuestos y mirar la barra de filtros (ejercicio y ámbito); pasar el ratón por la hora.
  2. Abrir «Cuadro de control» y mirar la fila del semáforo.
  3. Abrir Rentabilidad y mirar la barra de filtros.
  4. Repetir en inglés y chino.
  5. Con `RESUMENES_PRECALCULADOS_ACTIVO=false`, volver a abrir las tres.
- **Esperado:**
  - A la derecha, discreto: «Calculado el 23/12/2026 10:42 (hace 5 minutos)» con la fecha y la hora en el formato del idioma y el tiempo relativo («hace 5 minutos», «5 minutes ago», «5分钟前»). Al pasar el ratón: «Estas cifras salen de un resumen que se recalcula cada cierto tiempo…».
  - Paso 5: no sale nada (las cifras se calculan al momento). Nunca un texto técnico ni una fecha vacía.
- **Resultado:** ☐ OK ☐ KO — notas:
