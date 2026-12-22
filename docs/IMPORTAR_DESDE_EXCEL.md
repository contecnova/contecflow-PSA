# Importar desde Excel (PENDIENTE 98 y 99, 21-12-2026)

Carga inicial o masiva de datos desde un Excel (.xlsx) para seis tipos: **clientes y contactos**, **personas**
(empleados con rol, departamento y responsable), **proyectos y tareas**, **activos de la CMDB** (PENDIENTE 98),
**imputaciones de horas** y **gastos** (PENDIENTE 99). Un solo motor y una definición por tipo. Sin migración: el
historial usa la tabla `import_jobs` que ya existía.

## Cómo se usa

1. En la lista de la ficha (Clientes, Proyectos, CMDB, Configuración › Usuarios y roles, Tiempo o Gastos) se pulsa
   **Importar**. Dirección y PM tienen además todas juntas en **Configuración › Importar datos** (`/settings/import`):
   una tabla con un botón por cada tipo que la persona puede dar de alta y, debajo, el historial.
2. **Descargar plantilla**: un Excel con la cabecera en el idioma de quien la pide (es, en o zh), una fila de ejemplo y
   una hoja «Valores admitidos» con las opciones de cada columna por su nombre y el formato de fechas, números y sí/no.
3. Se rellena y se sube. **Revisar** muestra la vista previa **sin guardar nada**: por fila, «Nueva» (con lo que se
   dará de alta), «Ya existe» (no se duplica ni se cambia) o «Con errores» (columna y motivo, traducidos).
4. Con algún error no se puede importar: se corrige el Excel y se vuelve a subir.
5. **Importar N filas**: todo en **una transacción**: o entran todas las filas nuevas o ninguna (se dice en pantalla).
   Si una fila falla al darla de alta (por ejemplo, el cupo de proyectos del plan), el mensaje dice qué fila y no queda
   nada guardado.

Las cabeceras se reconocen en los tres idiomas, sin distinguir mayúsculas ni acentos, y también por su clave
(`nombre`, `correo`, `proyecto_codigo`…). Las opciones igual: por su nombre en cualquiera de los tres idiomas o por su
código. Las filas vacías se saltan. Las referencias se resuelven por **código, nombre, NIF o correo**, nunca por
identificador interno, con una consulta por tipo de referencia para todo el fichero.

## Tipos

| Tipo | Ruta base | Permiso | Repetida si… | Alta con… |
|---|---|---|---|---|
| Clientes y contactos | `/clients/import` | `clientes.dirigir` (admin y pm: lo mismo que el alta a mano; antes `clientes.gestionar`, que dejaba ver el botón a hr y team_lead y fallar al confirmar) | el cliente ya existe por nombre o NIF y el contacto (por correo o nombre) ya es suyo | `create_client_record` y `add_contact` |
| Personas | `/users/import` | `personas.administrar` (+ ABAC `user:create`) | el correo o el usuario ya existen en la empresa o se repiten en el fichero | `create_user_record` y `set_manager_record` |
| Proyectos y tareas | `/projects/import` | `proyectos.dirigir` | el proyecto existe por código y la tarea (por título) ya es suya | `save_new_project` y `create_task_record` |
| Activos de la CMDB | `/sd/cmdb/import` | `cmdb.gestionar` | hay un elemento activo con ese nombre | `enforce_ci_org_constraints` y `build_ci` |
| Imputaciones de horas | `/imputations/import` | solo sesión (como `POST /imputations`): siempre de quien importa | ya tiene una imputación ese día, proyecto, tarea y horas; repetida dentro del fichero → error | `regla_de_fecha`, `comprobar_proyecto_y_tarea` (vista previa) y `crear_imputacion_validada` |
| Gastos | `/expenses/import` | `gastos.trabajar` (todos los roles, como el alta): siempre de quien importa | ya tiene un gasto con la misma fecha, importe, categoría y descripción (también dentro del fichero) | `acotar_gasto_del_externo`, `comprobar_proyecto_del_gasto` y `create_expense_record` (en borrador) |

Cada una con `GET …/template`, `POST …/preview` y `POST …/confirm` (multipart, campo `file`).

- **Clientes**: una fila por contacto; las filas con el mismo cliente lo crean una vez (la primera trae sus datos).
- **Personas**: el responsable puede ser alguien ya existente o alguien del mismo fichero (se enlaza al final). Roles
  admitidos: employee, team_lead, pm, hr y admin (los externos se dan de alta desde su proveedor). Un correo que ya usa
  otra empresa no se ve en la vista previa (aislamiento) y sale al importar como «Email ya registrado» con su fila.
- **Proyectos**: una fila por tarea; las filas del mismo código crean el proyecto una vez. Un proyecto nuevo necesita
  nombre. Cliente por nombre o NIF (si el nombre se repite, pide el NIF). Fechas en orden y números positivos.
- **CMDB**: tipo obligatorio; proyecto por código y responsable por correo. El código CI sale de la numeración.
- **Imputaciones**: fecha, proyecto por código, tarea por código (opcional; tiene que ser de ese proyecto), horas
  (> 0 y no más del tope diario), descripción, facturable y tipo de trabajo. La vista previa aplica las mismas reglas
  que imputar a mano (pertenencia al proyecto, estado del proyecto y de la tarea, periodo cerrado, fecha futura); al
  confirmar pasa por `crear_imputacion_validada`, que vuelve a comprobarlo todo con los topes diario y semanal.
- **Gastos**: fecha, categoría (del catálogo `expense_categories`, por su nombre en es/en/zh o su clave), descripción,
  importe (> 0), moneda (de `SUPPORTED_CURRENCIES`), proyecto por código, facturable, país (2 letras), ciudad y notas.
  Entran en **borrador**: las políticas de gasto y la aprobación se aplican al enviarlos, como uno hecho a mano.
  Proyecto cerrado o facturable a un proyecto inactivo → error, las mismas reglas que el alta.

## Reglas comunes

- Se reutilizan los servicios de alta de cada ficha: validaciones, numeración, cupos del plan, permisos y auditoría.
  Nada se inserta por debajo.
- Límites en ajustes: `IMPORTAR_MAX_FILAS` (2000) y `IMPORTAR_MAX_MB` (5). Fichero que no es .xlsx → 422
  `formato_no_soportado`; dañado → 422 `fichero_ilegible`; sin columnas obligatorias → 422 `importar_faltan_columnas`.
- Auditoría: un `CREATE` por registro con `origen: importacion` y su fila, y un `IMPORT` sobre `importacion` con el
  resumen (tipo, filas nuevas, repetidas y lo creado).
- RGPD: el fichero no se guarda; se lee en memoria y se descarta. El de personas lleva datos personales (se avisa).
- **Permiso = exactamente dar de alta**: cada tipo pide la misma capacidad que su alta a mano (tabla de arriba) y el
  botón de la pantalla usa la misma (`frontend/src/components/importar/permisos.ts`).

## Historial (PENDIENTE 99)

Cada importación confirmada deja una fila en `import_jobs` dentro de la misma transacción que las altas: tipo, filas
del fichero, altas por tipo (`result_data.creados`), repetidas, quién (`created_by`) y cuándo. Las que no entran por
errores (filas con errores o un fallo al dar de alta) también quedan, como `failed`, en una transacción aparte, con
hasta `IMPORTAR_ERRORES_EN_HISTORIAL` (50) errores: fila, columna, código y motivo traducido. «Nada que importar» no
deja rastro. No se guarda el nombre del fichero (RGPD). Se consulta en `GET /billing-reports/import/jobs`
(`integraciones.importar`: admin, pm, team_lead y hr) y se pinta en `/settings/import`
(`components/importacion/HistorialDeImportaciones.tsx`). Las filas antiguas de la CSV siguen saliendo con su tipo.

## Código

- `app/services/importacion/`: `motor.py` (plantilla, lectura, conversión, vista previa, transacción única y
  auditoría), `lector.py` (lector .xlsx común, también de las tablas de políticas), `referencias.py` (búsquedas en
  bloque), una definición por tipo (`clientes.py`, `personas.py`, `proyectos.py`, `cmdb.py`, `imputaciones.py`,
  `gastos.py`), `tipos.py` e `historial.py`.
- `app/api/v1/endpoints/importar.py`: las 18 rutas. Textos de la plantilla en `app/services/textos_de_salida_importar.py`;
  códigos de error `importar_*` en `app/core/codigos_de_error.py`.
- Frontend: `components/importar/AsistenteDeImportacion.tsx`, `BotonImportar.tsx` y `permisos.ts`;
  `pages/ImportPage.tsx` (lanzador de `/settings/import`); `services/api/importar.ts`.
- Pruebas: `tests/test_importar_desde_excel_98.py`, `tests/test_importar_imputaciones_y_gastos_99.py`,
  `frontend/src/__tests__/AsistenteDeImportacion.test.tsx` y `frontend/src/__tests__/ImportPage.test.tsx`.
- UAT: UAT-CLI-156/157, UAT-PRY-357/358, UAT-SOP-104, UAT-CFG-137, UAT-CFG-303/304 y UAT-MIT-266/267. Manual: `/ayuda`
  «Importar desde Excel» y «Integraciones» (`/settings/import`).

## Retirada la importación CSV antigua (PENDIENTE 99)

La de `billing_reports` (`GET /billing-reports/import/template/{entity_type}`, `POST /billing-reports/import/validate`
y `POST /billing-reports/import/execute`; `app/services/billing_reports_service/importacion.py`, el perfil de subida
`CSV_IMPORT` y `importApi` del frontend) insertaba por debajo de los servicios de alta. Se retira: las rutas responden
404/405. Queda `GET /billing-reports/import/jobs` como historial de esta.
