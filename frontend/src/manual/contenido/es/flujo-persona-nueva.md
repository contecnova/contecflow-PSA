---
titulo: Entra una persona nueva
resumen: Del alta al primer día de trabajo, con su usuario, su responsable, su equipo, su proyecto y su formación.
---
## El ejemplo

Nuria Campos empieza el lunes como desarrolladora. Va a trabajar en un proyecto de Acme Industries. Si seguimos el orden, el primer día puede entrar, tiene portátil y sabe en qué trabaja.

| Persona | Papel | Qué hace |
|---|---|---|
| Dirección | Administra la aplicación | Crea el usuario y dice quién es su responsable |
| RR. HH. | Lleva las altas | Prepara el equipo, las licencias y la formación |
| Ana Torres | Jefa de proyecto | La mete en el proyecto y aprueba sus horas |
| Nuria Campos | Desarrolladora | Entra, firma lo que recibe y empieza |

> [!consejo] Hazlo unos días antes. El portátil es lo que más tarda.

## 1. Crear su usuario

**Lo hace dirección.** RR. HH. puede editar fichas, pero no crear usuarios.

1. Abre [{{ajustes.s_users}}](app:/settings/users) y pulsa {{settings.nuevo_usuario}}.
2. Escribe {{settings_sections.nombre_completo}}, {{settings_sections.usuario}} y {{settings_sections.email}}.
3. En {{settings_sections.rol}}, elige el de empleado. Es el que le toca a la mayoría: con él ve sus tareas, horas y gastos.
4. Elige el {{settings_sections.departamento}}, escribe su {{settings_sections.cargo}} y pon sus {{settings_sections.horas_semanales}}.
5. Escribe una contraseña provisional y pulsa {{settings_sections.crear}}.

Nuria sale en la lista. Guarda la contraseña para dársela en persona o por teléfono.

> [!importante] No te dejes el departamento, el cargo ni las horas. De los dos primeros suele depender qué equipo le corresponde, y de las horas, cuánto trabajo se le puede dar.

## 2. Decir quién es su responsable

**Lo hace dirección.** Sin responsable, sus ausencias y sus gastos se quedan esperando a que alguien se acuerde.

1. Abre [{{nav.org_chart}}](app:/org-chart) y la pestaña {{pagina_orgc.posiciones}}.
2. Busca a Nuria y pulsa {{pagina_orgc.editar}}.
3. En {{pagina_orgc.reporta_a_aprobador_directo}}, elige a Ana.
4. Pulsa {{orgchart.guardar_posicion}}. Nuria aparece debajo de Ana.

Para comprobarlo, abre {{pagina_orgc.cadenas_de_aprobacion}} y búscala: se ve quién aprueba y quién va después si esa persona no contesta.

## 3. Preparar su equipo y sus licencias

**Lo hace RR. HH.** Si hay un kit preparado para su puesto, casi todo viene hecho.

1. Abre [{{nav.alm_onboarding_offboarding}}](app:/alm/altas-y-bajas) y la pestaña {{almint.tab_propuestas}}.
2. Busca el de Nuria y quita lo que no vaya a necesitar.
3. Pulsa {{almint.confirmar_kit}}.

Si no sale ninguno, dirección o Ana se lo asignan a mano desde [{{nav.alm}}](app:/alm): abren el portátil, pulsan {{alm.action_assign}} y la eligen. Está explicado en [Activos y licencias](manual:activos-y-licencias).

## 4. Meterla en el proyecto

**Lo hace Ana.**

1. Abre [Proyectos](app:/projects) y pulsa el nombre del proyecto.
2. En {{proyectos_ui.tab_equipo}}, pulsa {{proyectos_ui.anadir_miembro}}.
3. Elige a Nuria, su {{proyectos_ui.rol}} y qué parte de su tiempo dedica.
4. Pulsa {{proyectos_ui.confirmar_asignacion}}.
5. Dale su primera tarea. Que sea pequeña: se trata de que conozca cómo trabajáis. Cómo se crea está en [Tareas](manual:tareas).

> [!importante] Si el proyecto no está activo, o Nuria no está en su equipo, no podrá apuntar horas.

## 5. Primer día

**Lo hace Nuria.**

1. Entra con la contraseña provisional y cámbiala en [Mi cuenta](manual:mi-cuenta).
2. Abre [{{nav.work_dashboard}}](app:/work-dashboard). Allí está su primera tarea.
3. Abre [{{nav.my_equipment}}](app:/my-equipment) y comprueba que sale su portátil.
4. Si hay algo que firmar, abre {{almint.tab_actas}}, pulsa {{almint.ver_y_firmar}}, léelo y pulsa {{almint.firmar}}.
5. Al acabar el día, apunta sus horas. Se hace así: [Registrar tus horas](manual:registrar-horas).

## 6. Formación y habilidades

1. **RR. HH.** abre [{{nav.training}}](app:/training), va a {{training.enrollments}}, pulsa {{training.inscribir}} y elige a Nuria y el curso que necesita. Lo repite con cada curso.
2. **Nuria** abre [{{nav.skills}}](app:/skills), pulsa {{skills.gestionar_skills}} y apunta lo que sabe hacer. Con eso la encontrarán para otros proyectos.
3. Si tiene un título que lo acredite, lo guarda en {{training.certifications}} con {{training.new_cert}}.

## Comprueba el resultado

- Nuria entra con su propia contraseña.
- En el organigrama está debajo de Ana.
- Su portátil sale en sus equipos y la entrega está firmada.
- El proyecto aparece en su lista al apuntar horas.
- Su semana le llega a Ana para que la apruebe.

## Preguntas habituales

### No sale ningún kit para ella

O no hay ninguno que encaje con su departamento y su puesto, o alguien ya lo confirmó. Los kits los crean dirección y RR. HH. en {{almint.tab_kits}}.

### Entra en la aplicación, pero ve muy pocas cosas

Es lo normal con el papel de empleado. Si va a llevar proyectos o a coordinar gente, dirección tiene que cambiarle el rol. Cada uno está explicado en [Personas, roles y jornadas](manual:admin-personas-y-permisos).

### Viene de otra empresa

Entonces no se crea así. Se da de alta desde su proveedor, con fecha de fin y un responsable de la casa: está en [Proveedores](manual:proveedores).

### ¿Y cuando alguien se va?

Se programa la baja en [{{nav.alm_onboarding_offboarding}}](app:/alm/altas-y-bajas). Ese día se cierra su cuenta, se liberan sus licencias y se le piden los equipos.
