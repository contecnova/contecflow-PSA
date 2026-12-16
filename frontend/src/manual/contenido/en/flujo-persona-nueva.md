---
titulo: A new person joins
resumen: From registration to the first day at work, with their user account, manager, equipment, project and training.
---
## The example

Nuria Campos starts on Monday as a developer. She is going to work on a project for Acme Industries. If we follow the order, on the first day she can sign in, she has a laptop and she knows what she is working on.

| Person | Role | What they do |
|---|---|---|
| Management | Administers the application | Creates the user account and says who her manager is |
| HR | Handles onboarding | Prepares the equipment, licences and training |
| Ana Torres | Project manager | Adds her to the project and approves her hours |
| Nuria Campos | Developer | Signs in, signs for what she receives and gets started |

> [!consejo] Do it a few days ahead. The laptop is what takes longest.

## 1. Create her user account

**Done by management.** HR can edit records, but not create user accounts.

1. Open [{{ajustes.s_users}}](app:/settings/users) and press {{settings.nuevo_usuario}}.
2. Enter {{settings_sections.nombre_completo}}, {{settings_sections.usuario}} and {{settings_sections.email}}.
3. In {{settings_sections.rol}}, choose the employee one. It is the one that suits most people: with it she sees her tasks, hours and expenses.
4. Choose the {{settings_sections.departamento}}, enter her {{settings_sections.cargo}} and enter her {{settings_sections.horas_semanales}}.
5. Enter a temporary password and press {{settings_sections.crear}}.

Nuria appears in the list. Keep the password so you can give it to her in person or by phone.

> [!importante] Do not leave out the department, the job title or the hours. The first two usually determine which team she belongs to, and the hours determine how much work she can be given.

## 2. Say who her manager is

**Done by management.** Without a manager, her absences and expenses are left waiting for someone to remember.

1. Open [{{nav.org_chart}}](app:/org-chart) and the {{pagina_orgc.posiciones}} tab.
2. Find Nuria and press {{pagina_orgc.editar}}.
3. In {{pagina_orgc.reporta_a_aprobador_directo}}, choose Ana.
4. Press {{orgchart.guardar_posicion}}. Nuria appears under Ana.

To check, open {{pagina_orgc.cadenas_de_aprobacion}} and look her up: you can see who approves and who comes next if that person does not reply.

## 3. Prepare her equipment and licences

**Done by HR.** If a kit has been prepared for her position, almost everything comes done.

1. Open [{{nav.alm_onboarding_offboarding}}](app:/alm/altas-y-bajas) and the {{almint.tab_propuestas}} tab.
2. Find Nuria's and remove what she will not need.
3. Press {{almint.confirmar_kit}}.

If none appears, management or Ana assign it by hand from [{{nav.alm}}](app:/alm): they open the laptop, press {{alm.action_assign}} and choose her. It is explained in [Assets and licences](manual:activos-y-licencias).

## 4. Add her to the project

**Done by Ana.**

1. Open [Projects](app:/projects) and press the project's name.
2. In {{proyectos_ui.tab_equipo}}, press {{proyectos_ui.anadir_miembro}}.
3. Choose Nuria, her {{proyectos_ui.rol}} and how much of her time she devotes.
4. Press {{proyectos_ui.confirmar_asignacion}}.
5. Give her her first task. Make it a small one: the point is for her to learn how you work. How to create one is in [Your tasks](manual:tareas).

> [!importante] If the project is not active, or Nuria is not on its team, she will not be able to log hours.

## 5. First day

**Done by Nuria.**

1. Sign in with the temporary password and change it in [Your account](manual:mi-cuenta).
2. Open [{{nav.work_dashboard}}](app:/work-dashboard). Her first task is there.
3. Open [{{nav.my_equipment}}](app:/my-equipment) and check that her laptop appears.
4. If there is anything to sign, open {{almint.tab_actas}}, press {{almint.ver_y_firmar}}, read it and press {{almint.firmar}}.
5. At the end of the day, log her hours. It is done like this: [Logging your hours](manual:registrar-horas).

## 6. Training and skills

1. **HR** opens [{{nav.training}}](app:/training), goes to {{training.enrollments}}, presses {{training.inscribir}} and chooses Nuria and the course she needs. They repeat it for each course.
2. **Nuria** opens [{{nav.skills}}](app:/skills), presses {{skills.gestionar_skills}} and records what she can do. With that, she will be found for other projects.
3. If she has a qualification that backs it up, she saves it in {{training.certifications}} with {{training.new_cert}}.

## Check the result

- Nuria signs in with her own password.
- In the org chart she is under Ana.
- Her laptop appears in her equipment and the handover is signed.
- The project appears in her list when logging hours.
- Her week reaches Ana for approval.

## Common questions

### No kit appears for her

Either there is none that fits her department and her position, or someone has already confirmed it. Kits are created by management and HR in {{almint.tab_kits}}.

### She gets into the application, but sees very little

That is normal with the employee role. If she is going to lead projects or coordinate people, management has to change her role. Each one is explained in [People, roles and work schedules](manual:admin-personas-y-permisos).

### She comes from another company

Then it is not created like this. She is added from her supplier, with an end date and an in-house owner: it is covered in [Suppliers and subcontractors](manual:proveedores).

### And when someone leaves?

Offboarding is scheduled in [{{nav.alm_onboarding_offboarding}}](app:/alm/altas-y-bajas). On that day their account is closed, their licences are released and they are asked for their equipment.
