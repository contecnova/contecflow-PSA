# 21 · Plataforma y superadmin (UAT-PLA)

Alcance: lo que solo puede hacer el superadmin (`admin` de la demo): gestión de empresas (capacidad `plataforma.empresas`), selector de empresa de plataforma, actualizaciones de la plataforma con separación de funciones (capacidad `plataforma.actualizaciones`), ajustes propios de la instalación y observabilidad (métricas, Grafana, Prometheus, Alertmanager). Referencias: `docs/DECISIONES.md` §4, `docs/DESPLIEGUE.md` §I, `docs/OBSERVABILIDAD.md`, `docs/seguridad/multitenant.md` §5.1. Para los casos de acceso denegado se usa `ana.torres@example.com` (pm) y, cuando se indica, un administrador de empresa que no es superadmin.

| Pantalla | Casos |
|---|---|
| Empresas (alta, edición, estado) | UAT-PLA-001 a 011 |
| Baja, exportación y entrada como | UAT-PLA-012 a 019 |
| Usuarios de la empresa y SCIM | UAT-PLA-020 a 024 |
| Selector de empresa de plataforma | UAT-PLA-025 a 032 |
| Actualizaciones de la plataforma | UAT-PLA-033 a 050 |
| Ajustes de la instalación | UAT-PLA-051 a 056 |
| Métricas y observabilidad | UAT-PLA-057 a 068 |
| Sin empresa elegida | UAT-PLA-069, UAT-PLA-072 |
| Actualizaciones: puesta en marcha (PENDIENTE 160) | UAT-PLA-073 a 076 |

## Empresas (alta, edición, estado)

### UAT-PLA-001 · Ver el listado de empresas
- **Ruta:** /organizations · **Rol:** superadmin · **Tipo:** funcional
- **Precondición:** varias empresas en la demo.
- **Pasos:**
  1. Abrir la pantalla de empresas.
- **Esperado:**
  - Listado con nombre, estado y número de usuarios de cada empresa.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-002 · Crear una empresa con su primer administrador
- **Ruta:** /organizations · **Rol:** superadmin · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Crear una empresa con nombre y datos del primer administrador.
  2. Guardar.
- **Esperado:**
  - Aparece «Empresa creada» con «Primer administrador:» y la contraseña inicial indicando que solo se enseña ahora.
  - La empresa figura en el listado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-003 · La contraseña inicial no se vuelve a mostrar
- **Ruta:** /organizations · **Rol:** superadmin · **Tipo:** seguridad
- **Precondición:** UAT-PLA-002 hecho.
- **Pasos:**
  1. Cerrar el aviso, recargar y abrir la empresa.
- **Esperado:**
  - La contraseña no puede recuperarse en ninguna pantalla.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-004 · El primer administrador entra en su empresa
- **Ruta:** /login · **Rol:** primer administrador · **Tipo:** funcional
- **Precondición:** UAT-PLA-002 hecho.
- **Pasos:**
  1. Entrar con el usuario y la contraseña inicial.
- **Esperado:**
  - Entra a su empresa vacía, con su propio menú, sin ver datos de otras empresas; se le pide cambiar la contraseña si la política lo exige.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-005 · Crear una empresa sin nombre
- **Ruta:** /organizations · **Rol:** superadmin · **Tipo:** negativo
- **Precondición:** ninguna.
- **Pasos:**
  1. Intentar crear una empresa dejando el nombre vacío.
- **Esperado:**
  - Se bloquea con aviso de campo obligatorio.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-006 · Editar una empresa
- **Ruta:** /organizations · **Rol:** superadmin · **Tipo:** funcional
- **Precondición:** empresa creada.
- **Pasos:**
  1. Pulsar «Editar», cambiar el nombre y guardar.
- **Esperado:**
  - El nuevo nombre aparece en el listado y en el selector.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-007 · Suspender una empresa con motivo
- **Ruta:** /organizations · **Rol:** superadmin · **Tipo:** funcional
- **Precondición:** empresa activa de pruebas.
- **Pasos:**
  1. Pulsar «Suspender», escribir un motivo y confirmar.
- **Esperado:**
  - La empresa figura suspendida; sus usuarios ya no pueden entrar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-008 · Suspender sin motivo
- **Ruta:** /organizations · **Rol:** superadmin · **Tipo:** negativo
- **Precondición:** empresa activa.
- **Pasos:**
  1. Pulsar «Suspender» y confirmar sin motivo.
- **Esperado:**
  - Se rechaza pidiendo el motivo (la API devuelve 422) y la empresa sigue activa.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-009 · Activar de nuevo una empresa suspendida
- **Ruta:** /organizations · **Rol:** superadmin · **Tipo:** funcional
- **Precondición:** UAT-PLA-007 hecho.
- **Pasos:**
  1. Pulsar «Activar».
  2. Entrar con un usuario de esa empresa.
- **Esperado:**
  - La empresa vuelve a estar activa y sus usuarios entran.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-010 · Un administrador de empresa no gestiona empresas
- **Ruta:** /organizations · **Rol:** admin de empresa no superadmin · **Tipo:** seguridad
- **Precondición:** administrador de una empresa (por ejemplo el de UAT-PLA-004).
- **Pasos:**
  1. Abrir `/organizations`.
  2. Intentar `GET /api/v1/organizations` con su sesión.
- **Esperado:**
  - Sin acceso en pantalla y 403 en la API; solo el superadmin ve la plataforma.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-011 · Auditoría de alta, edición y suspensión
- **Ruta:** /grc > Registro de auditoría · **Rol:** superadmin · **Tipo:** auditoría
- **Precondición:** UAT-PLA-002, 006, 007 y 009 hechos.
- **Pasos:**
  1. Revisar el registro de auditoría de plataforma.
- **Esperado:**
  - Cada acción consta con autor, hora y, en la suspensión, el motivo; sin contraseñas.
- **Resultado:** ☐ OK ☐ KO — notas:

## Baja, exportación y entrada como

### UAT-PLA-012 · Exportar los datos de una empresa
- **Ruta:** /organizations · **Rol:** superadmin · **Tipo:** funcional
- **Precondición:** empresa con datos.
- **Pasos:**
  1. Pulsar «Exportar datos».
- **Esperado:**
  - Se descarga un ZIP con los datos de esa empresa y solo de ella.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-013 · Dar de baja una empresa (cuarentena)
- **Ruta:** /organizations · **Rol:** superadmin · **Tipo:** funcional
- **Precondición:** empresa de pruebas.
- **Pasos:**
  1. Pulsar «Dar de baja» y confirmar.
- **Esperado:**
  - La empresa pasa a cuarentena con fecha de purga; no se borra al instante.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-014 · Deshacer la baja
- **Ruta:** /organizations · **Rol:** superadmin · **Tipo:** funcional
- **Precondición:** UAT-PLA-013 hecho.
- **Pasos:**
  1. Pulsar «Deshacer baja».
- **Esperado:**
  - La empresa sale de cuarentena con sus datos intactos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-015 · Purga al vencer la cuarentena
- **Ruta:** /organizations · **Rol:** superadmin · **Tipo:** auditoría
- **Precondición:** empresa de pruebas en cuarentena y plazo vencido (ajuste de cuarentena en los ajustes de plataforma; tarea diaria, ver UAT-FON).
- **Pasos:**
  1. Ejecutar o esperar la tarea de purga de empresas caducadas.
  2. Revisar el listado y la auditoría.
- **Esperado:**
  - La empresa desaparece y la purga consta en auditoría de plataforma. Una empresa con bloqueo legal no se purga.
  - Sus ficheros tampoco quedan: la carpeta `documents/<empresa>/` del almacén (disco o S3, y su S3 propio si lo
    tenía) ya no existe y el resultado de la tarea dice cuántos ficheros se borraron y cuántos fallaron (PENDIENTE 99).
    Los de otras empresas siguen ahí.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-016 · Entrar como una empresa
- **Ruta:** /organizations · **Rol:** superadmin · **Tipo:** seguridad
- **Precondición:** empresa de pruebas.
- **Pasos:**
  1. Pulsar «Entrar como» sobre la empresa.
- **Esperado:**
  - Se entra a la empresa por tiempo limitado, con aviso visible; no se conocen ni cambian credenciales de sus usuarios.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-017 · Entrar como queda auditado
- **Ruta:** /grc > Registro de auditoría · **Rol:** admin de la empresa · **Tipo:** auditoría
- **Precondición:** UAT-PLA-016 hecho.
- **Pasos:**
  1. Como administrador de esa empresa, abrir su registro de auditoría.
- **Esperado:**
  - Consta que el superadmin entró, con hora y duración.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-018 · Impersonación expirada
- **Ruta:** cualquier pantalla · **Rol:** superadmin · **Tipo:** negativo
- **Precondición:** sesión «Entrar como» iniciada.
- **Pasos:**
  1. Esperar al fin del tiempo concedido y pulsar cualquier opción.
- **Esperado:**
  - Se sale de la empresa y se pide volver a elegir; no quedan permisos residuales.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-019 · Baja y exportación denegadas a no superadmin
- **Ruta:** /organizations · **Rol:** pm (`ana.torres@example.com`) · **Tipo:** seguridad
- **Precondición:** ninguna.
- **Pasos:**
  1. Llamar a la exportación, la baja y «entrar como» desde su sesión (API).
- **Esperado:**
  - Todas devuelven 403.
- **Resultado:** ☐ OK ☐ KO — notas:

## Usuarios de la empresa y SCIM

### UAT-PLA-020 · Asignar un usuario a una empresa
- **Ruta:** /organizations · **Rol:** superadmin · **Tipo:** funcional
- **Precondición:** usuario existente.
- **Pasos:**
  1. Pulsar «Asignar usuario» y elegir un usuario.
- **Esperado:**
  - El usuario figura en la empresa y puede entrar a ella.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-021 · Quitar un usuario de una empresa
- **Ruta:** /organizations · **Rol:** superadmin · **Tipo:** funcional
- **Precondición:** UAT-PLA-020 hecho.
- **Pasos:**
  1. Pulsar «Quitar usuario».
- **Esperado:**
  - El usuario deja de pertenecer a la empresa y pierde el acceso a ella.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-022 · No dejar a un usuario sin empresa ni a la empresa sin administrador
- **Ruta:** /organizations · **Rol:** superadmin · **Tipo:** negativo
- **Precondición:** usuario con una sola empresa.
- **Pasos:**
  1. Intentar quitarle su única empresa o quitar al único administrador.
- **Esperado:**
  - Se rechaza con un mensaje claro.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-023 · Generar el token SCIM de una empresa
- **Ruta:** /organizations · **Rol:** superadmin · **Tipo:** funcional
- **Precondición:** empresa de pruebas.
- **Pasos:**
  1. Generar el token SCIM y copiarlo.
- **Esperado:**
  - Se muestra una vez; sirve para el SCIM solo de esa empresa (ver UAT-API de SCIM).
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-024 · Auditoría de asignaciones y token SCIM
- **Ruta:** /grc > Registro de auditoría · **Rol:** superadmin · **Tipo:** auditoría
- **Precondición:** UAT-PLA-020, 021 y 023 hechos.
- **Pasos:**
  1. Revisar el registro.
- **Esperado:**
  - Constan las tres acciones sin mostrar el token.
- **Resultado:** ☐ OK ☐ KO — notas:

## Selector de empresa de plataforma

### UAT-PLA-025 · Elegir empresa con motivo y duración
- **Ruta:** cualquier pantalla de datos · **Rol:** superadmin · **Tipo:** funcional
- **Precondición:** superadmin sin empresa elegida.
- **Pasos:**
  1. Abrir una pantalla de datos (por ejemplo Proyectos).
  2. En el selector que se abre elegir empresa, motivo y duración.
- **Esperado:**
  - Se abren los datos de esa empresa y un banner «Estás viendo la empresa … hasta las … Motivo: …».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-026 · Sin empresa elegida no hay datos
- **Ruta:** cualquier pantalla de datos · **Rol:** superadmin · **Tipo:** negativo
- **Precondición:** sin empresa elegida.
- **Pasos:**
  1. Llamar a una ruta de datos (`GET /api/v1/projects`) sin elegir empresa.
- **Esperado:**
  - 409 con indicación de que se debe elegir empresa; en pantalla se abre el selector.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-027 · Motivo obligatorio
- **Ruta:** selector · **Rol:** superadmin · **Tipo:** negativo
- **Precondición:** selector abierto.
- **Pasos:**
  1. Intentar confirmar sin motivo.
- **Esperado:**
  - No se confirma hasta indicar el motivo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-028 · Salir de la empresa
- **Ruta:** banner · **Rol:** superadmin · **Tipo:** funcional
- **Precondición:** empresa elegida.
- **Pasos:**
  1. Pulsar «Salir de la empresa».
- **Esperado:**
  - Desaparece el banner y vuelven a pedirse los datos de la plataforma.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-029 · Aviso de caducidad de la elección
- **Ruta:** banner · **Rol:** superadmin · **Tipo:** funcional
- **Precondición:** duración mínima elegida.
- **Pasos:**
  1. Esperar a los minutos finales.
- **Esperado:**
  - Aparece un aviso de que caduca y, al vencer, se vuelve a pedir empresa.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-030 · Con clave de API no se elige empresa
- **Ruta:** API · **Rol:** superadmin con clave de API · **Tipo:** seguridad
- **Precondición:** clave de API del superadmin.
- **Pasos:**
  1. Intentar elegir empresa usando la clave.
- **Esperado:**
  - Se rechaza: con una clave de API no se puede elegir empresa.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-031 · Lecturas del superadmin en la auditoría de la empresa
- **Ruta:** /grc > Registro de auditoría · **Rol:** admin de la empresa · **Tipo:** auditoría
- **Precondición:** UAT-PLA-025 con navegación por varias pantallas.
- **Pasos:**
  1. Tras la tarea de volcado de lecturas del superadmin (ver UAT-FON), abrir el registro de la empresa.
- **Esperado:**
  - Aparecen las lecturas del superadmin con hora y motivo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-032 · Selector denegado a no superadmin
- **Ruta:** selector · **Rol:** admin de empresa · **Tipo:** seguridad
- **Precondición:** ninguna.
- **Pasos:**
  1. Buscar el selector de plataforma con un administrador de empresa.
- **Esperado:**
  - No aparece y la API de elección devuelve 403.
- **Resultado:** ☐ OK ☐ KO — notas:

## Actualizaciones de la plataforma

### UAT-PLA-033 · Ver versión instalada y publicada
- **Ruta:** /settings/actualizaciones · **Rol:** superadmin · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Abrir la pantalla.
- **Esperado:**
  - Se ven la versión instalada y la última publicada, y el historial de actualizaciones.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-034 · Consultar ahora
- **Ruta:** /settings/actualizaciones · **Rol:** superadmin · **Tipo:** funcional
- **Precondición:** origen de actualizaciones configurado.
- **Pasos:**
  1. Pulsar «Consultar ahora».
- **Esperado:**
  - Se actualiza la información de versiones publicadas; si el origen no responde, se muestra un error legible sin cambiar la versión instalada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-035 · Proponer una actualización
- **Ruta:** /settings/actualizaciones · **Rol:** superadmin (proponente) · **Tipo:** funcional
- **Precondición:** versión publicada superior a la instalada.
- **Pasos:**
  1. Pulsar «Proponer», indicar motivo (y referencia al CAB si se exige) y confirmar.
- **Esperado:**
  - La actualización queda en estado «Propuesta», pendiente de aprobación.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-036 · Proponer sin motivo
- **Ruta:** /settings/actualizaciones · **Rol:** superadmin · **Tipo:** negativo
- **Precondición:** versión nueva disponible.
- **Pasos:**
  1. Proponer sin motivo (y sin referencia al CAB si está exigida).
- **Esperado:**
  - Se rechaza indicando lo que falta.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-037 · Quien propone no puede aprobar
- **Ruta:** /settings/actualizaciones · **Rol:** superadmin proponente · **Tipo:** seguridad
- **Precondición:** UAT-PLA-035 hecho.
- **Pasos:**
  1. Intentar pulsar «Aprobar» con el mismo usuario.
- **Esperado:**
  - Se rechaza con «Quien propone no puede aprobar (separación de funciones)».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-038 · Aprobar por otro superadmin
- **Ruta:** /settings/actualizaciones · **Rol:** segundo superadmin · **Tipo:** funcional
- **Precondición:** segundo superadmin disponible y propuesta pendiente.
- **Pasos:**
  1. Entrar con el segundo superadmin y pulsar «Aprobar».
- **Esperado:**
  - El estado pasa a «Aprobada, esperando al ejecutor» y se emite la orden firmada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-039 · Rechazar una propuesta
- **Ruta:** /settings/actualizaciones · **Rol:** segundo superadmin · **Tipo:** funcional
- **Precondición:** propuesta pendiente.
- **Pasos:**
  1. Pulsar «Rechazar», escribir el motivo y confirmar.
- **Esperado:**
  - La propuesta queda rechazada con su motivo y no se ejecuta.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-040 · Política N-1
- **Ruta:** /settings/actualizaciones · **Rol:** superadmin · **Tipo:** negativo
- **Precondición:** versión publicada que salta más de una versión mayor respecto a la instalada.
- **Pasos:**
  1. Intentar proponer el salto.
- **Esperado:**
  - Se rechaza por la política N-1 indicando la versión intermedia necesaria.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-041 · Ejecución en curso
- **Ruta:** /settings/actualizaciones · **Rol:** superadmin · **Tipo:** funcional
- **Precondición:** UAT-PLA-038 hecho y ejecutor `anfitrion` activo (`setup actualizar`).
- **Pasos:**
  1. Lanzar el ejecutor y seguir la pantalla.
- **Esperado:**
  - Estado «En curso» y se van marcando los pasos: orden, descarga, verificación, parada, copia, instalación, migración, reinicio y salud.
  - Se muestra el banner de actualización a los usuarios mientras dura.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-042 · Actualización completada
- **Ruta:** /settings/actualizaciones · **Rol:** superadmin · **Tipo:** funcional
- **Precondición:** UAT-PLA-041 terminada sin error.
- **Pasos:**
  1. Recargar la pantalla.
- **Esperado:**
  - Estado «Completada» y la versión instalada es la nueva; los datos de las empresas siguen intactos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-043 · Fallo con reversión automática
- **Ruta:** /settings/actualizaciones · **Rol:** superadmin · **Tipo:** negativo
- **Precondición:** entorno de pruebas donde se provoca un fallo en la migración o la salud.
- **Pasos:**
  1. Ejecutar la actualización con el fallo provocado.
- **Esperado:**
  - Estado «Fallida y revertida» con los pasos de reversión y la versión anterior en uso.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-044 · Fallo sin cambios
- **Ruta:** /settings/actualizaciones · **Rol:** superadmin · **Tipo:** negativo
- **Precondición:** fallo en descarga o verificación (antes de parar el servicio).
- **Pasos:**
  1. Provocar un fallo de descarga y ejecutar.
- **Esperado:**
  - Estado «Fallida (sin cambios)»; la instalación no se ha tocado.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-045 · Fallo sin poder revertir
- **Ruta:** /settings/actualizaciones · **Rol:** superadmin · **Tipo:** negativo
- **Precondición:** entorno de pruebas con reversión también fallida (si no es posible provocarlo, anotarlo como no ejecutable).
- **Pasos:**
  1. Ejecutar y revisar el estado.
- **Esperado:**
  - Se muestra «Fallida sin poder revertir: revisa el servidor» de forma destacada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-046 · Orden manipulada
- **Ruta:** API de actualizaciones · **Rol:** superadmin · **Tipo:** seguridad
- **Precondición:** orden aprobada.
- **Pasos:**
  1. Alterar el contenido de la orden firmada y presentarla al ejecutor.
- **Esperado:**
  - El ejecutor la rechaza por firma no válida y no instala nada.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-047 · Acceso denegado a no superadmin
- **Ruta:** /settings/actualizaciones · **Rol:** pm (`ana.torres@example.com`) y admin de empresa · **Tipo:** seguridad
- **Precondición:** ninguna.
- **Pasos:**
  1. Abrir la pantalla y llamar a `GET /api/v1/plataforma/actualizaciones`.
- **Esperado:**
  - Sin acceso en pantalla y 403 en la API para ambos roles.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-048 · Banner de versión nueva y obligatoria
- **Ruta:** cualquier pantalla · **Rol:** admin de empresa · **Tipo:** funcional
- **Precondición:** hay una versión nueva publicada (y una marcada obligatoria si se puede simular).
- **Pasos:**
  1. Entrar como administrador y ver el aviso superior.
- **Esperado:**
  - Se informa de la nueva versión; si es obligatoria, el aviso lo destaca.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-049 · Auditoría de la actualización
- **Ruta:** /grc > Registro de auditoría · **Rol:** superadmin · **Tipo:** auditoría
- **Precondición:** UAT-PLA-035, 038 y 042 hechos.
- **Pasos:**
  1. Revisar la cadena de auditoría de plataforma.
- **Esperado:**
  - Constan propuesta, aprobación (otra persona), ejecución y resultado con fecha; las consultas de la pantalla también quedan registradas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-050 · Historial de actualizaciones
- **Ruta:** /settings/actualizaciones · **Rol:** superadmin · **Tipo:** funcional
- **Precondición:** varias actualizaciones registradas.
- **Pasos:**
  1. Revisar el historial.
- **Esperado:**
  - Lista con versión, proponente, aprobador, estado final y fecha, en orden cronológico.
- **Resultado:** ☐ OK ☐ KO — notas:

## Ajustes de la instalación

### UAT-PLA-051 · Ajuste de plataforma cambiado por el superadmin
- **Ruta:** /settings > Sistema · **Rol:** superadmin · **Tipo:** funcional
- **Precondición:** empresa elegida o ajustes de plataforma abiertos.
- **Pasos:**
  1. Cambiar un ajuste de plataforma (por ejemplo la cuarentena de baja).
  2. Guardar.
- **Esperado:**
  - El valor se guarda y se aplica a toda la instalación.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-052 · Ajuste de plataforma por un administrador de empresa
- **Ruta:** /settings > Sistema · **Rol:** admin de empresa · **Tipo:** seguridad
- **Precondición:** ninguna.
- **Pasos:**
  1. Intentar cambiar el mismo ajuste por pantalla o por API.
- **Esperado:**
  - Se rechaza con 403: es un ajuste de la plataforma que solo cambia el superadmin.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-053 · Crecimiento de la base de datos
- **Ruta:** /settings/db-growth · **Rol:** superadmin · **Tipo:** funcional
- **Precondición:** ninguna.
- **Pasos:**
  1. Abrir la pantalla.
- **Esperado:**
  - Se ven el tamaño y el crecimiento por áreas; un administrador de empresa no la ve.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-054 · Token de métricas en los ajustes
- **Ruta:** /settings (observabilidad) · **Rol:** superadmin · **Tipo:** seguridad
- **Precondición:** ninguna.
- **Pasos:**
  1. Abrir el grupo de observabilidad.
- **Esperado:**
  - El token de métricas no se muestra en claro; se indica si existe.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-055 · Un solo planificador
- **Ruta:** arranque del servicio · **Rol:** superadmin · **Tipo:** negativo
- **Precondición:** entorno de pruebas.
- **Pasos:**
  1. Activar a la vez el planificador de la API y el de Celery beat y arrancar.
- **Esperado:**
  - El arranque se aborta con mensaje claro, salvo que se haya desactivado esa comprobación expresamente.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-056 · Auditoría de ajustes de plataforma
- **Ruta:** /grc > Registro de auditoría · **Rol:** superadmin · **Tipo:** auditoría
- **Precondición:** UAT-PLA-051 hecho.
- **Pasos:**
  1. Buscar el cambio.
- **Esperado:**
  - Consta el ajuste con valor anterior, valor nuevo, autor y hora (sin secretos).
- **Resultado:** ☐ OK ☐ KO — notas:

## Métricas y observabilidad

### UAT-PLA-057 · Métricas con token
- **Ruta:** `http://localhost:8080/metrics` · **Rol:** operador de plataforma · **Tipo:** seguridad
- **Precondición:** entorno no de desarrollo con token de métricas definido.
- **Pasos:**
  1. `curl -i http://localhost:8080/metrics` sin cabecera.
  2. `curl -i -H "Authorization: Bearer <token>" http://localhost:8080/metrics`.
- **Esperado:**
  - Sin token, 401; con token, 200 y el texto de métricas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-058 · Token de métricas incorrecto
- **Ruta:** `/metrics` · **Rol:** operador · **Tipo:** negativo
- **Precondición:** ninguna.
- **Pasos:**
  1. Repetir con un token alterado.
- **Esperado:**
  - 401 y sin datos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-059 · Sin datos personales en las métricas
- **Ruta:** `/metrics` · **Rol:** operador · **Tipo:** seguridad
- **Precondición:** UAT-PLA-057 correcto.
- **Pasos:**
  1. Buscar en la respuesta emails, nombres de personas o contenidos de tickets.
- **Esperado:**
  - No hay datos personales en etiquetas ni valores.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-060 · Paneles de Grafana
- **Ruta:** http://localhost:3001 · **Rol:** operador · **Tipo:** funcional
- **Precondición:** pila de observabilidad levantada.
- **Pasos:**
  1. Abrir Grafana y revisar los paneles: Plataforma, Negocio por empresa, Seguridad, IA, Service desk y SLA, Riesgo y vulnerabilidades.
- **Esperado:**
  - Los seis paneles existen y muestran datos de la instalación.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-061 · Prometheus recoge la aplicación
- **Ruta:** http://localhost:9090 · **Rol:** operador · **Tipo:** funcional
- **Precondición:** Prometheus activo.
- **Pasos:**
  1. Abrir Estado > Targets.
- **Esperado:**
  - El objetivo de la aplicación está activo.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-062 · Alerta de API caída
- **Ruta:** http://localhost:9093 · **Rol:** operador · **Tipo:** funcional
- **Precondición:** Alertmanager activo.
- **Pasos:**
  1. Parar el servicio de la aplicación unos minutos.
  2. Abrir Alertmanager.
- **Esperado:**
  - Aparece la alerta de API caída y se envía al receptor configurado; al reiniciar se resuelve.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-063 · Token de métricas mal rotado
- **Ruta:** Prometheus · **Rol:** operador · **Tipo:** negativo
- **Precondición:** token de métricas cambiado solo en la aplicación.
- **Pasos:**
  1. Revisar el objetivo en Prometheus.
- **Esperado:**
  - El objetivo aparece caído (401) y salta la alerta; al sincronizar el token vuelve a funcionar.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-064 · Alertas de Celery
- **Ruta:** Alertmanager · **Rol:** operador · **Tipo:** funcional
- **Precondición:** pila activa.
- **Pasos:**
  1. Parar el worker de Celery y esperar el tiempo de la regla.
- **Esperado:**
  - Salta la alerta de worker caído; si se para beat, la de beat caído.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-065 · Alerta de inicios de sesión fallidos
- **Ruta:** Alertmanager · **Rol:** operador · **Tipo:** seguridad
- **Precondición:** ninguna.
- **Pasos:**
  1. Provocar una ráfaga de accesos fallidos contra `/login`.
- **Esperado:**
  - Salta la alerta de ráfaga de accesos fallidos.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-066 · Alerta de presupuesto de IA agotado
- **Ruta:** Alertmanager · **Rol:** operador · **Tipo:** funcional
- **Precondición:** presupuesto de IA muy bajo en Configuración > IA.
- **Pasos:**
  1. Agotar el presupuesto con consultas de prueba.
- **Esperado:**
  - Salta la alerta de presupuesto de IA agotado y el panel de IA lo refleja.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-067 · Consultas lentas
- **Ruta:** terminal · **Rol:** operador · **Tipo:** rendimiento
- **Precondición:** instalación con datos de la demo.
- **Pasos:**
  1. Ejecutar `make consultas-lentas`.
- **Esperado:**
  - Informe de consultas más lentas; las pantallas principales no superan los 300 ms ni las 30 consultas.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-068 · Receptores de alertas
- **Ruta:** Alertmanager · **Rol:** operador · **Tipo:** funcional
- **Precondición:** URL de webhook o correo de alertas configurados.
- **Pasos:**
  1. Disparar cualquier alerta de prueba.
- **Esperado:**
  - El receptor recibe la notificación sin datos personales.
- **Resultado:** ☐ OK ☐ KO — notas:

## Sin empresa elegida

### UAT-PLA-069 · La ventana de elegir empresa no salta sola
- **Ruta:** /plataforma y después /tickets · **Rol:** superadmin sin empresa elegida · **Tipo:** funcional
- **Precondición:** haber pulsado «Salir de la empresa» o no haber elegido ninguna.
- **Pasos:**
  1. Cerrar la ventana si está abierta y quedarse tres minutos en una pantalla de plataforma.
  2. Abrir `/tickets`.
- **Esperado:**
  - En la pantalla de plataforma no se abre ninguna ventana sola.
  - En `/tickets`, que necesita empresa, se abre «Elegir empresa».
- **Resultado:** ☐ OK ☐ KO — notas:

## Carga: tiempos límite y control de admisión (PENDIENTE 100 y 101, 22-12-2026)

### UAT-PLA-070 · Bajo carga, 503 traducido con «vuelve a intentarlo» en vez de error
- **Ruta:** cualquier pantalla de la API · **Rol:** cualquiera · **Tipo:** no funcional (rendimiento)
- **Precondición:** copia de la demo; la API con `ADMISION_MAX_PETICIONES=2` y `ADMISION_ESPERA_MAX_MS=0` para
  forzarlo (un worker).
- **Pasos:**
  1. Lanzar 20 peticiones a la vez a una ruta autenticada (p. ej. `GET /api/v1/projects`) con `hey` o `ab`.
  2. Abrir la pantalla de Proyectos mientras dura la carga, en castellano, inglés y chino.
  3. Pedir `/health` durante la carga.
- **Esperado:**
  - Las que no caben reciben **503** con cabecera `Retry-After` y `code: servidor_ocupado`; ninguna 500.
  - La pantalla muestra el aviso traducido («vuelve a intentarlo en N s»), sin identificadores ni texto técnico.
  - `/health` responde 200 siempre; `/metrics` cuenta los rechazos en
    `contecflow_peticiones_rechazadas_por_carga_total{motivo="admision"}`; el log de la API tiene un aviso agrupado,
    no uno por petición.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-071 · Consulta demasiado larga: 503 traducido y la conexión vuelve al pool
- **Ruta:** cualquier pantalla de la API · **Rol:** cualquiera · **Tipo:** no funcional (rendimiento)
- **Precondición:** copia de la demo; la API con `DB_STATEMENT_TIMEOUT_MS=1`.
- **Pasos:**
  1. Abrir una pantalla con datos (p. ej. Proyectos).
  2. En `psql`, `SELECT application_name, state FROM pg_stat_activity WHERE application_name LIKE 'contecflow%';`
     y `SHOW statement_timeout;` desde una conexión con el mismo rol (o mirar `pg_settings` de la sesión).
- **Esperado:**
  - La pantalla muestra «La operación ha tardado demasiado y se ha cancelado…» en el idioma de quien la ve; 503 con
    `code: operacion_demasiado_larga`, sin texto de la base; ninguna 500.
  - Ninguna conexión queda `idle in transaction`. Con el valor por defecto (30000) todo funciona como antes.
  - Las migraciones (`setup` o servicio `migrate`) terminan aunque tarden más de 30 s.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-072 · Al entrar sin empresa elegida no salen errores de fondo
- **Ruta:** `/` (entrada del superadmin) · **Rol:** superadmin · **Tipo:** negativo
- **Precondición:** sin empresa elegida. Pestaña Red del navegador abierta. PENDIENTE 132.
- **Pasos:**
  1. Entrar como superadmin.
  2. Abrir una pantalla de datos de empresa (p. ej. `/projects`).
  3. Elegir una empresa con motivo.
- **Esperado:**
  - Paso 1: no hay 409 de `/settings/general`, `/ws/ticket` ni `/collaboration/notifications` (antes 3 en cada entrada); sí una sola consulta a `/plataforma/acceso-empresa`.
  - Paso 2: la pantalla pide los datos y su 409 `empresa_requerida` abre el selector de empresa, como siempre.
  - Paso 3: tras recargar, los avisos en vivo y el chat se conectan y se leen los ajustes de inactividad de esa empresa.
- **Resultado:** ☐ OK ☐ KO — notas:

## Actualizaciones: puesta en marcha (PENDIENTE 160)

### UAT-PLA-073 · Sin versiones publicadas no dice «al día»
- **Ruta:** `/settings/actualizaciones` · **Rol:** superadmin · **Tipo:** negativo
- **Precondición:** el origen responde sin ninguna versión (repositorio sin publicaciones o carpeta vacía).
- **Pasos:**
  1. Abrir «Actualizaciones» y pulsar «Consultar ahora».
- **Esperado:**
  - Aviso amarillo «No hay versiones publicadas: no se puede comprobar.»; no sale el verde «La instalación está al día».
  - La tabla de versiones publicadas está vacía con su mensaje.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-074 · Avisos de lo que falta para actualizar
- **Ruta:** `/settings/actualizaciones` · **Rol:** superadmin · **Tipo:** negativo
- **Precondición:** un solo superadministrador, `versiones/firmantes_permitidos` solo con comentarios y sin ejecutor en marcha.
- **Pasos:**
  1. Abrir «Actualizaciones».
  2. Añadir un firmante, nombrar otro superadministrador (UAT-PLA-075) e instalar el ejecutor (UAT-PLA-076); recargar.
- **Esperado:**
  - Paso 1: tres avisos con qué hacer: «Falta quien firme las versiones», «Falta un segundo superadministrador» y «Nadie aplicaría lo aprobado» (con la hora del último aviso del ejecutor o «—»). Lo mismo en inglés y chino al cambiar el idioma.
  - Paso 2: ningún aviso.
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-075 · Nombrar y retirar un superadministrador desde el servidor
- **Ruta:** consola del servidor (`./setup.sh superadmin …` o `setup.bat superadmin …`) · **Rol:** quien administra el servidor · **Tipo:** seguridad
- **Precondición:** una persona con usuario activo (p. ej. `ana.torres` de la demo).
- **Pasos:**
  1. `superadmin listar`.
  2. `superadmin nombrar <su correo>`.
  3. `superadmin retirar <su correo>`; después intentar retirar al único que queda.
  4. `superadmin nombrar nadie@ejemplo.com`.
- **Esperado:**
  - Paso 1: lista con nombre y correo; con uno solo, el aviso de que nadie podría aprobar una actualización.
  - Paso 2: «… es superadministrador (2 activos)»; en Auditoría de la plataforma, `SUPERADMIN_NOMBRADO` con «Consola del servidor (usuario@equipo)».
  - Paso 3: el primero se retira (`SUPERADMIN_RETIRADO`); el último no: «es el último superadministrador activo».
  - Paso 4: «no hay ningún usuario con el correo …: dalo de alta primero».
- **Resultado:** ☐ OK ☐ KO — notas:

### UAT-PLA-076 · Ejecutor de actualizaciones como servicio
- **Ruta:** consola del servidor (`setup actualizar servicio instalar|estado|quitar`) · **Rol:** quien administra el servidor · **Tipo:** funcional
- **Precondición:** instalación Docker en marcha.
- **Pasos:**
  1. `actualizar servicio instalar`, esperar un minuto y abrir «Actualizaciones».
  2. `actualizar estado`.
  3. `actualizar servicio quitar` y esperar 4 minutos.
- **Esperado:**
  - Paso 1: «Servicio instalado y en marcha»; en la pantalla desaparece «Nadie aplicaría lo aprobado».
  - Paso 2: «Vigilante: en marcha (último latido …)».
  - Paso 3: tras unos minutos vuelve el aviso «Nadie aplicaría lo aprobado».
- **Resultado:** ☐ OK ☐ KO — notas:
