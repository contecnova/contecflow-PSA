---
titulo: Personas, roles y jornadas
resumen: Da de alta y de baja a la gente, decide qué ve cada uno y configura ausencias, vacaciones, horas extra y cuadernos.
---
## Antes de empezar

- Dirección puede hacerlo todo.
- RR. HH. edita fichas, ausencias, vacaciones y horas extra. No crea ni da de baja usuarios, ni cambia roles.
- Crea antes los departamentos, en [Configurar la empresa](manual:admin-empresa).

### Qué rol le pongo

| Rol | Para quién |
|---|---|
| Dirección | Quien administra. Lo ve y lo cambia todo: cuantas menos personas, mejor |
| Project Manager | Quien lleva proyectos, clientes y facturas |
| Team Lead | Quien coordina un equipo y aprueba lo suyo |
| RRHH | Quien lleva contratos, ausencias y costes de las personas |
| Empleado | El resto: sus tareas, horas, gastos y ausencias |

Los trabajadores externos se dan de alta desde su [proveedor](manual:proveedores), y los clientes, desde [el portal](manual:gestionar-el-portal).

## Dar de alta a una persona

Entra Marta, que trabajará en Calidad.

1. Abre [{{ajustes.s_users}}](app:/settings/users) y pulsa {{settings.nuevo_usuario}}.
2. Escribe {{settings_sections.nombre_completo}}, {{settings_sections.usuario}} y {{settings_sections.email}}.
3. Elige el {{settings_sections.rol}} y el {{settings_sections.departamento}}.
4. Pon sus {{settings_sections.horas_semanales}}: con ellas se calcula cuánto trabajo le cabe.
5. Escribe una contraseña provisional y pulsa {{settings_sections.crear}}.

Marta sale en la lista. Dale la contraseña en persona o por teléfono y pídele que la cambie al entrar, en [Mi cuenta](manual:mi-cuenta).

![La lista de usuarios](captura:admin-personas-y-permisos-usuarios)

## Dar de baja a quien se va

1. Busca a la persona y pulsa {{settings_sections.desactivar}}.
2. Lee lo que tiene asignado y confirma.

Deja de poder entrar al momento y se conserva todo lo que hizo. Si vuelve, pulsa {{settings_sections.activar}}: sus equipos y licencias hay que dárselos otra vez.

> [!ojo] {{common.delete}} no se puede deshacer y por eso no está a la vista: está en el botón «…» de la fila. Úsalo solo con un alta hecha por error; para quien se va, {{settings_sections.desactivar}}.

## {{ajustes.s_roles}}: cerrar lo que no usa alguien

Un rol propio solo quita. Nunca da a nadie más de lo que ya le permite su rol. Ejemplo: quien está en prácticas no debe ver Gastos.

1. Abre [{{ajustes.s_roles}}](app:/settings/roles) y pulsa {{settings_sections.crear_rol}}.
2. Llámalo «Prácticas» y desmarca los gastos en {{settings.modulos_accesibles}}. Guarda.
3. En {{ajustes.s_users}}, edita a la persona y elígelo en {{settings_sections.rol_personalizado}}.

Gastos desaparece de su menú. Si editas un rol marcado como {{settings_sections.sistema}}, el cambio afecta a todas las personas que lo tienen.

## {{ajustes.s_menu_por_defecto}}

Para que el menú empiece sencillo. Cada persona podrá después ordenar el suyo.

1. Abre [{{ajustes.s_menu_por_defecto}}](app:/settings/menu-por-defecto) y elige el {{menu_personal.rol}}.
2. Sube lo que más usan y oculta lo que no.
3. Pulsa {{menu_personal.guardar}}.

Ocultar no quita permisos: solo limpia el menú. Para impedir el acceso, usa los roles.

## {{ajustes.s_ausencias}}: tipos, turnos y festivos

Ejemplo: un permiso por mudanza, de un día al año y con justificante.

1. Abre [{{ajustes.s_ausencias}}](app:/settings/ausencias), pestaña {{ausadm.tab_tipos}}, y pulsa {{ausadm.nuevo_tipo}}.
2. Escribe el nombre y marca {{ausadm.descuenta_saldo}} con {{ausadm.saldo_propio}}: un día.
3. En {{ausadm.documentos_que_pide}}, añade el justificante y su plazo.
4. Pulsa {{ausadm.guardar}}. Desde ya se puede pedir.

| Pestaña | Para qué |
|---|---|
| {{ausadm.tab_documentos}} | Qué justificantes existen y cuáles tienen datos de salud |
| {{ausadm.tab_turnos}} | Mañana, tarde, noche, y cuánta gente hace falta en cada uno |
| {{ausadm.tab_jornadas}} | El horario de quien no va a turnos, también el de verano |
| {{ausadm.tab_festivos}} | Los de toda la empresa y los de cada sede. Revísalos cada enero |
| {{ausadm.tab_personas}} | Fecha de alta, contrato y saldo. Para corregir un saldo, {{ausadm.nuevo_ajuste}} con su motivo |
| {{ausadm.tab_horario}} | Qué horario le toca a una persona un día concreto, y por qué |
| {{ausadm.tab_acceso}} | Quién, además de RR. HH., puede abrir un parte médico. Solo lo da dirección |
| {{ausadm.tab_ejemplos}} | Una configuración completa de turnos para empezar. Queda sin activar hasta que la revises |

## {{ajustes.s_vacations}}: los días de cada uno

1. Abre [{{ajustes.s_vacations}}](app:/settings/vacations) y elige el año.
2. Cambia los días junto al nombre. Se guarda al salir del campo.

La persona ve su nuevo saldo al pedir vacaciones. El máximo que se puede asignar lo fija dirección.

## {{ajustes.s_horas_extra}}

1. Abre [{{ajustes.s_horas_extra}}](app:/settings/horas-extra) y enciende {{hext.activo}}.
2. En {{hext.control_imputacion}}, decide qué pasa si alguien registra horas fuera de su horario: {{hext.control_avisar}}, {{hext.control_regularizar}} (se crea la petición sola) o {{hext.control_bloquear}}.
3. Marca las {{hext.compensaciones_permitidas}}: pagarlas, devolverlas en tiempo o ambas.
4. Pulsa {{hext.guardar}}.

Con {{hext.nuevo_presupuesto}} pones un tope de horas por departamento o proyecto. {{hext.regularizar}} repasa un periodo pasado con las reglas de ahora.

> [!importante] {{hext.cargar_ejemplos}} incluye el máximo legal español de 80 horas pagadas al año. No se aplica hasta que dirección lo publica en [Políticas](manual:admin-aprobaciones-y-politicas).

## {{ajustes.s_cuaderno}}

Los cuadernos son privados: ni dirección los lee. En [este apartado](app:/settings/cuaderno) dirección decide:

- Qué pasa {{cuaderno.config_baja}}: por ejemplo, que pasen a su responsable.
- Los {{cuaderno.config_papelera}} y con quién se pueden compartir páginas.
- Si se ofrecen inteligencia artificial y {{cuaderno.config_voz}}.
- Las etiquetas y plantillas comunes, como la de acta de reunión.

Cada cambio se guarda para todos. {{cuaderno.excepcional}} descarga los cuadernos de una persona: solo con un caso legal abierto o una solicitud de protección de datos, que eliges de la lista al elegir a la persona. Escribes el motivo y queda registrado a tu nombre.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| No aparece {{settings.nuevo_usuario}} | Solo lo ve dirección |
| El usuario o el correo ya existen | Búscalo en la lista: puede estar dado de baja. Actívalo |
| Alguien no ve una pantalla que necesita | Mira su rol, su rol personalizado y, si es un proyecto, los [permisos del proyecto](manual:admin-proyectos) |
| Un tipo de ausencia no se borra | Ya se ha usado: se desactiva y se conserva su historial |
| {{ajustes.reglas_solo_admin}} | Pide el cambio a dirección |
