---
titulo: People, roles and work schedules
resumen: Add and remove people, decide what each one sees and set up absences, vacation, overtime and notebooks.
---
## Before you start

- Management can do everything.
- HR edits records, absences, vacation and overtime. It doesn't create or deactivate users, or change roles.
- Create the departments first, in [Setting up the company](manual:admin-empresa).

### Which role should I give

| Role | Who it is for |
|---|---|
| Management | Whoever administers. They see and change everything: the fewer people, the better |
| Project Manager | Whoever runs projects, clients and invoices |
| Team Lead | Whoever coordinates a team and approves its own matters |
| HR | Whoever handles contracts, absences and people's costs |
| Employee | Everyone else: their tasks, hours, expenses and absences |

External workers are added from their [supplier](manual:proveedores), and clients from [the portal](manual:gestionar-el-portal).

## Adding a person

Marta is joining, and will work in Quality.

1. Open [{{ajustes.s_users}}](app:/settings/users) and press {{settings.nuevo_usuario}}.
2. Type {{settings_sections.nombre_completo}}, {{settings_sections.usuario}} and {{settings_sections.email}}.
3. Choose the {{settings_sections.rol}} and the {{settings_sections.departamento}}.
4. Enter their {{settings_sections.horas_semanales}}: they are used to work out how much work fits.
5. Type a temporary password and press {{settings_sections.crear}}.

Marta appears in the list. Give her the password in person or by phone and ask her to change it when she signs in, in [My account](manual:mi-cuenta).

![The list of users](captura:admin-personas-y-permisos-usuarios)

## Removing someone who is leaving

1. Find the person and press {{settings_sections.desactivar}}.
2. Read what is assigned to them and confirm.

They can no longer sign in right away, and everything they did is kept. If they come back, press {{settings_sections.activar}}: their equipment and licences have to be given to them again.

> [!ojo] {{common.delete}} can't be undone, so it isn't in plain sight: it's in the "…" button of the row. Use it only for an account created by mistake; for someone leaving, {{settings_sections.desactivar}}.

## {{ajustes.s_roles}}: closing off what someone doesn't use

A custom role only takes away. It never gives anyone more than their role already allows. Example: someone on an internship shouldn't see Expenses.

1. Open [{{ajustes.s_roles}}](app:/settings/roles) and press {{settings_sections.crear_rol}}.
2. Call it "Prácticas" (Internship) and untick expenses under {{settings.modulos_accesibles}}. Save.
3. In {{ajustes.s_users}}, edit the person and choose it under {{settings_sections.rol_personalizado}}.

Expenses disappears from their menu. If you edit a role marked {{settings_sections.sistema}}, the change affects everyone who has it.

## {{ajustes.s_menu_por_defecto}}

So the menu starts simple. Each person can then arrange their own.

1. Open [{{ajustes.s_menu_por_defecto}}](app:/settings/menu-por-defecto) and choose the {{menu_personal.rol}}.
2. Move up what they use most and hide what they don't.
3. Press {{menu_personal.guardar}}.

Hiding doesn't remove permissions: it only tidies the menu. To block access, use roles.

## {{ajustes.s_ausencias}}: types, shifts and holidays

Example: leave for moving house, one day a year and with a supporting document.

1. Open [{{ajustes.s_ausencias}}](app:/settings/ausencias), {{ausadm.tab_tipos}} tab, and press {{ausadm.nuevo_tipo}}.
2. Type the name and tick {{ausadm.descuenta_saldo}} with {{ausadm.saldo_propio}}: one day.
3. Under {{ausadm.documentos_que_pide}}, add the supporting document and its deadline.
4. Press {{ausadm.guardar}}. From now on it can be requested.

| Tab | What it is for |
|---|---|
| {{ausadm.tab_documentos}} | Which supporting documents exist and which contain health data |
| {{ausadm.tab_turnos}} | Morning, afternoon, night, and how many people are needed in each |
| {{ausadm.tab_jornadas}} | The schedule of those not on shifts, including the summer one |
| {{ausadm.tab_festivos}} | Company-wide ones and each office's. Review them every January |
| {{ausadm.tab_personas}} | Start date, contract and balance. To correct a balance, {{ausadm.nuevo_ajuste}} with its reason |
| {{ausadm.tab_horario}} | Which schedule a person has on a given day, and why |
| {{ausadm.tab_acceso}} | Who, besides HR, can open a medical report. Only management grants it |
| {{ausadm.tab_ejemplos}} | A complete shift setup to get started. It stays inactive until you review it |

## {{ajustes.s_vacations}}: everyone's days

1. Open [{{ajustes.s_vacations}}](app:/settings/vacations) and choose the year.
2. Change the days next to the name. It saves when you leave the field.

The person sees their new balance when they request vacation. The maximum that can be assigned is set by management.

## {{ajustes.s_horas_extra}}

1. Open [{{ajustes.s_horas_extra}}](app:/settings/horas-extra) and turn on {{hext.activo}}.
2. Under {{hext.control_imputacion}}, decide what happens if someone logs hours outside their schedule: {{hext.control_avisar}}, {{hext.control_regularizar}} (the request is created automatically) or {{hext.control_bloquear}}.
3. Tick the {{hext.compensaciones_permitidas}}: paying them, giving the time back, or both.
4. Press {{hext.guardar}}.

With {{hext.nuevo_presupuesto}} you set a cap on hours per department or project. {{hext.regularizar}} goes over a past period with the current rules.

> [!importante] {{hext.cargar_ejemplos}} includes the Spanish legal maximum of 80 paid hours a year. It isn't applied until management publishes it in [Policies](manual:admin-aprobaciones-y-politicas).

## {{ajustes.s_cuaderno}}

Notebooks are private: not even management reads them. In [this section](app:/settings/cuaderno) management decides:

- What happens {{cuaderno.config_baja}}: for example, that they pass to their manager.
- The {{cuaderno.config_papelera}} and who pages can be shared with.
- Whether artificial intelligence and {{cuaderno.config_voz}} are offered.
- The shared labels and templates, such as the meeting minutes one.

Each change is saved for everyone. {{cuaderno.excepcional}} downloads a person's notebooks: only with an open legal case or a data protection request, which you choose from the list when choosing the person. You write the reason and it is recorded in your name.

## If something doesn't work

| What you see | What to do |
|---|---|
| {{settings.nuevo_usuario}} doesn't appear | Only management sees it |
| The username or email already exists | Look for it in the list: it may have been deactivated. Activate it |
| Someone doesn't see a screen they need | Check their role, their custom role and, for a project, the [project permissions](manual:admin-proyectos) |
| An absence type can't be deleted | It has already been used: deactivate it and its history is kept |
| {{ajustes.reglas_solo_admin}} | Ask management for the change |
