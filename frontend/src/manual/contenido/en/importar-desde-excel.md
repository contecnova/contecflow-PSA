---
titulo: Import from Excel
resumen: Create clients and contacts, people, projects and tasks, inventory items, your hours or your expenses in one go from an Excel file.
---
## Before you start

There are six imports, each in the list of its record, with the {{importar.boton}} button:

| What you import | Where the button is | Who can |
|---|---|---|
| Clients and their contacts | [{{nav.clients}}](app:/clients) | Whoever creates clients (management and project managers) |
| People | [{{ajustes.s_users}}](app:/settings/users) | Whoever creates people |
| Projects and their tasks | [{{nav.projects}}](app:/projects) | Whoever manages projects |
| Inventory items | [{{nav.cmdb}}](app:/cmdb) | Whoever manages the inventory |
| Your hours | [{{nav.time}}](app:/time) | Anyone, only their own |
| Your expenses | [{{nav.expenses}}](app:/expenses) | Anyone who submits expenses, only their own |

The same checks apply as when you create them by hand: the same permissions, the same numbering, your plan's limit of people and projects and the record of who did it.

Management and project managers also have them all together in [{{ajustes.s_import}}](app:/settings/import): {{importar.lanzador_titulo}} with a button for each one they can use and, below, the {{importar.historial}}.

## Prepare the Excel file

Example: Ana has the 40 clients of the Acme Industries SA portfolio in an Excel file.

1. Open [{{nav.clients}}](app:/clients) and press {{importar.boton}}.
2. Press {{importar.descargar_plantilla}}. It comes with the columns in your language, an example row and a second sheet with the values each column accepts.
3. Delete the example row and paste your data under the header. Columns with an asterisk are required.

A project's client is written by its name or tax ID and people by their email. No internal number is ever needed.

> [!consejo] To give several contacts to the same client, or several tasks to the same project, repeat the client's name or the project code on another row.

## Your hours and your expenses

Each row is a time entry or an expense of yours: never someone else's.

- **Hours:** date, project and task by their code, hours, and whether it is billable. The rules for logging time by hand apply: you must belong to the project, you cannot log in a closed period or in the future, and no more than 24 hours in a day. A time entry you already have (same day, project, task and hours) shows as {{importar.estado_repetida}}.
- **Expenses:** date, category, description, amount and, optionally, currency, project and country. They go in as drafts: expense policies and approval apply when you submit them from [{{nav.expenses}}](app:/expenses), like one created by hand.

> [!consejo] The second sheet of the template lists the categories and currencies your company accepts, written as you see them on screen.

## Review and import

1. Press {{importar.elegir_fichero}}, choose your Excel file and press {{importar.revisar}}. Nothing is saved yet.
2. Look at the table. Each row shows as {{importar.estado_nueva}}, {{importar.estado_repetida}} or {{importar.estado_error}}, with what will happen or the reason for the error and its column.
3. If there are errors, fix them in the Excel file, press {{importar.otro_fichero}} and upload it again.
4. With no errors, press the import button, which says how many new rows go in.

When it finishes you see how many clients, contacts, people, projects, tasks or items were created. Press {{importar.cerrar}} and the list already shows them.

> [!importante] Either all new rows go in or none. If one fails when saving, nothing is saved and you are told which row it was.

What already exists is neither duplicated nor changed: a client with the same name or tax ID, a person with the same email or username, a project with the same code, a task with the same title in its project or an inventory item with the same name.

The Excel file is not stored anywhere: it is only read to import it. The people file contains personal data; delete it from your computer when you finish.

## {{importar.historial}}

Every confirmed import is kept in the {{importar.historial}} of [{{ajustes.s_import}}](app:/settings/import): what was imported, when, by whom, how many rows, what was created and how many already existed. Those that did not go in because of errors are also kept, with the row, column and reason.

It is visible to whoever handles the company's imports. The file name is not stored.

## If something goes wrong

| What you see | What to do |
|---|---|
| Required columns are missing | Use the template: the headers must be its own, in any of the languages. |
| «Nothing found with…» on a row | The client, person or project does not exist in your company: check how it is written or create it first. |
| «There are several matching…» | Two clients have the same name: write their tax ID. |
| The file has too many rows or is too large | Split it into several files. The administrator sets the limit. |
| The file cannot be read | Save it again from Excel as «Excel Workbook (.xlsx)». |
| «More than 24 hours in a day» or «closed period» | Check the date and hours on that row: the rules are the same as when logging time by hand. |
| A new person cannot sign in | They are created without a password: they sign in with the company sign-in or with «Forgot my password». |
