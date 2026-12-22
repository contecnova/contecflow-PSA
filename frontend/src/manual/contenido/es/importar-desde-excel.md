---
titulo: Importar desde Excel
resumen: Da de alta de una vez clientes y contactos, personas, proyectos y tareas, elementos del inventario, tus horas o tus gastos a partir de un Excel.
---
## Antes de empezar

Hay seis importaciones, cada una en la lista de su ficha, con el botón {{importar.boton}}:

| Qué importas | Dónde está el botón | Quién puede |
|---|---|---|
| Clientes y sus contactos | [{{nav.clients}}](app:/clients) | Quien da de alta clientes (dirección y jefes de proyecto) |
| Personas | [{{ajustes.s_users}}](app:/settings/users) | Quien da de alta personas |
| Proyectos y sus tareas | [{{nav.projects}}](app:/projects) | Quien dirige proyectos |
| Elementos del inventario | [{{nav.cmdb}}](app:/cmdb) | Quien gestiona el inventario |
| Tus horas | [{{nav.time}}](app:/time) | Cualquiera, solo las suyas |
| Tus gastos | [{{nav.expenses}}](app:/expenses) | Cualquiera que pase gastos, solo los suyos |

Se pasan las mismas comprobaciones que al darlos de alta a mano: los mismos permisos, la misma numeración, el límite de personas y proyectos de tu plan y el registro de quién lo hizo.

Dirección y jefes de proyecto tienen además todas juntas en [{{ajustes.s_import}}](app:/settings/import): {{importar.lanzador_titulo}} con un botón por cada una que pueden usar y, debajo, el {{importar.historial}}.

## Preparar el Excel

Ejemplo: Ana tiene en un Excel los 40 clientes de la cartera de Acme Industries SA.

1. Abre [{{nav.clients}}](app:/clients) y pulsa {{importar.boton}}.
2. Pulsa {{importar.descargar_plantilla}}. Sale con las columnas en tu idioma, una fila de ejemplo y una segunda hoja con los valores que admite cada columna.
3. Borra la fila de ejemplo y pega tus datos debajo de la cabecera. Las columnas con asterisco son obligatorias.

Los clientes de un proyecto se escriben por su nombre o su NIF y las personas, por su correo. Nunca hace falta ningún número interno.

> [!consejo] Para dar varios contactos al mismo cliente, o varias tareas al mismo proyecto, repite el nombre del cliente o el código del proyecto en otra fila.

## Tus horas y tus gastos

Cada fila es una imputación o un gasto tuyo: nunca de otra persona.

- **Horas:** fecha, proyecto y tarea por su código, horas, y si es facturable. Valen las reglas de imputar a mano: tienes que ser del proyecto, no se imputa en un periodo cerrado ni en el futuro, y no más de 24 horas en un día. Una imputación que ya tienes (mismo día, proyecto, tarea y horas) sale como {{importar.estado_repetida}}.
- **Gastos:** fecha, categoría, descripción, importe y, si quieres, moneda, proyecto y país. Entran en borrador: las políticas de gasto y la aprobación se aplican cuando los envías desde [{{nav.expenses}}](app:/expenses), como uno hecho a mano.

> [!consejo] La segunda hoja de la plantilla trae las categorías y las monedas que admite tu empresa, escritas como las ves en pantalla.

## Revisar e importar

1. Pulsa {{importar.elegir_fichero}}, elige tu Excel y pulsa {{importar.revisar}}. Todavía no se guarda nada.
2. Mira la tabla. Cada fila sale como {{importar.estado_nueva}}, {{importar.estado_repetida}} o {{importar.estado_error}}, con lo que se hará o el motivo del error y su columna.
3. Si hay errores, corrígelos en el Excel, pulsa {{importar.otro_fichero}} y vuelve a subirlo.
4. Sin errores, pulsa el botón de importar, que dice cuántas filas nuevas entran.

Al acabar ves cuántos clientes, contactos, personas, proyectos, tareas o elementos se han dado de alta. Pulsa {{importar.cerrar}} y la lista ya los muestra.

> [!importante] O entran todas las filas nuevas o ninguna. Si una falla al guardar, no se guarda nada y se dice qué fila fue.

Lo que ya existe no se duplica ni se cambia: un cliente con el mismo nombre o NIF, una persona con el mismo correo o usuario, un proyecto con el mismo código, una tarea con el mismo título en su proyecto o un elemento del inventario con el mismo nombre.

El Excel no se guarda en ningún sitio: solo se lee para importarlo. El de personas lleva datos personales; bórralo de tu equipo cuando acabes.

## {{importar.historial}}

Cada importación confirmada queda en el {{importar.historial}} de [{{ajustes.s_import}}](app:/settings/import): qué se importó, cuándo, quién, cuántas filas, qué se dio de alta y cuántas ya existían. Las que no entraron por errores también quedan, con la fila, la columna y el motivo.

Lo ven quienes llevan las importaciones de la empresa. El nombre del fichero no se guarda.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| Faltan columnas obligatorias | Usa la plantilla: las cabeceras tienen que ser las suyas, en cualquiera de los idiomas. |
| «No hay ninguno con…» en una fila | El cliente, la persona o el proyecto no existe en tu empresa: revisa cómo está escrito o dalo de alta antes. |
| «Hay varios con…» | Dos clientes se llaman igual: escribe su NIF. |
| El fichero tiene demasiadas filas o es demasiado grande | Pártelo en varios ficheros. El límite lo fija el administrador. |
| No se puede leer el fichero | Guárdalo otra vez desde Excel como «Libro de Excel (.xlsx)». |
| «No puedes imputar más de 24h en un día» o la fecha está en un periodo cerrado | Revisa la fecha y las horas de esa fila: son las mismas reglas que al imputar a mano. |
| Una persona nueva no puede entrar | Se da de alta sin contraseña: entra con el inicio de sesión de la empresa o con «He olvidado mi contraseña». |
