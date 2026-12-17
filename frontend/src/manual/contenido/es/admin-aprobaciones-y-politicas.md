---
titulo: Aprobaciones y políticas
resumen: Decide quién autoriza cada cosa, con qué límites y qué pasa cuando alguien se los salta.
---
## Antes de empezar

Lo hace dirección. Hay tres piezas y conviene no confundirlas:

| Pieza | Responde a |
|---|---|
| [{{ajustes.s_approval_workflows}}](app:/settings/approval-workflows) | ¿Quién aprueba, y en qué orden? |
| [{{ajustes.s_policies}}](app:/settings/policies) | ¿Cuáles son las reglas? Límites, justificantes, avisos |
| [{{ajustes.s_demanda}}](app:/settings/demanda) | ¿Qué recorrido sigue una petición nueva, de la idea a la decisión? |

Aquí se diseña. Para aprobar lo que tienes pendiente, ve a [Aprobaciones](manual:aprobaciones).

## Crear un flujo de aprobación

Los gastos los aprueba el responsable y, después, Ana.

1. Abre [{{ajustes.s_approval_workflows}}](app:/settings/approval-workflows) y pulsa {{approvals.new_workflow}}.
2. Escribe el nombre, «Gastos en dos pasos», y en {{approvals.entity_type}} elige los gastos.
3. Marca {{approvals.default_flow_label}} y pulsa {{approvals.create_workflow}}.
4. El flujo se abre. Pulsa {{approvals.add_step}}. En {{approvals.approver_type}}, elige {{approvals.approver_manager}}: el responsable de quien lo pide.
5. Añade otro paso con {{approvals.approver_user}} y elige a Ana.
6. En cada paso, di cuántas horas espera y qué pasa {{approvals.on_timeout}}. Lo prudente es {{approvals.timeout_escalate}}.
7. Vuelve a la lista. Pulsa {{approvals.validar}} y, si está bien, {{approvals.publicar}}.

Sale {{approvals.flujo_publicado}}. El siguiente gasto pasará por los dos pasos.

![Los flujos de aprobación](captura:admin-aprobaciones-y-politicas-flujos)

> [!ojo] No uses {{approvals.timeout_auto_approve}} para dinero: aprueba sin que nadie lo haya mirado.

### Comprobarlo antes de usarlo

En {{approvals.tab_simulador}}, elige gastos, un departamento y un importe, y pulsa {{approvals.simular_flujo}}. Verás qué flujo se aplica, quién aprueba y cuánto puede tardar.

### Lo demás de esta pantalla

| Pestaña | Para qué |
|---|---|
| {{approvals.tab_plantillas}} | Flujos hechos: pulsa {{approvals.usar_plantilla}} y adáptalo |
| {{approvals.tab_grupos}} | Crear un grupo, como el comité financiero, y que baste con que apruebe uno |
| {{approvals.tab_cuellos}} | Qué paso retrasa a todos |
| {{approvals.tab_carga}} | Quién tiene demasiadas aprobaciones encima |
| {{approvals.tab_matriz}} | Qué tiene flujo y qué no |

Para cambiar un flujo que ya se usa, pulsa {{approvals.clonar_version}}, edita la copia y publícala.

El nombre y la descripción de un flujo se corrigen con {{approvals.editar_flujo}}, sin hacer otra versión. En {{approvals.tab_plantillas}}, {{approvals.ver_pasos}} enseña el recorrido antes de usarla.

## Poner una regla

A partir de 25 €, los gastos llevan justificante.

1. Abre [{{ajustes.s_policies}}](app:/settings/policies). En {{pol.dominio}}, elige {{pol.dominio_gastos}}.
2. Pulsa {{pol.nueva_politica}} y ponle nombre.
3. En {{pol.tab_definicion}}, di a quién afecta. Vacío es a toda la empresa.
4. En {{pol.tab_reglas}}, pulsa {{pol.anadir_regla}}.
5. En {{pol.si_se_cumple}}, añade la condición: el importe es mayor que 25.
6. En {{pol.entonces}}, pulsa {{pol.anadir_resultado}} y elige {{pol.res_require_attachment}}.
7. Pulsa {{pol.guardar_borrador}}.

Todavía no se aplica a nadie.

### Probarla y publicarla

1. En {{pol.tab_simulador}}, pulsa {{pol.simular}}. Repasa los últimos gastos y dice cuáles habrían cambiado.
2. Si el resultado es lo que querías, pulsa {{pol.publicar}} y confirma.

Desde ese momento, quien meta un gasto de 30 € sin foto verá que falta. Para cambiarla, {{pol.nueva_version}}. Para quitarla, {{pol.desactivar}}. En {{pol.tab_historial}} está quién publicó cada una.

### Qué puede hacer una regla

| Resultado | Qué pasa |
|---|---|
| {{pol.res_auto_approve}} | Se aprueba sola |
| {{pol.res_warn}} | Deja seguir, con un aviso |
| {{pol.res_require_justification}} | Pide que se explique |
| {{pol.res_add_approval_levels}} | Añade a alguien al flujo |
| {{pol.res_block}} | No deja enviarlo |

> [!consejo] {{pol.cargar_ejemplos}} trae reglas reales con sus dietas por ciudad. Entran como borrador: revisa las cantidades antes de publicar.

### Cantidades que cambian según el sitio

En {{pol.tab_tablas}}, crea una con las dietas por país y ciudad, a mano o con {{pol.importar}}. En las reglas eliges la tabla en lugar de un número fijo.

## Definir el recorrido de una petición

Cuando alguien pide un proyecto o un cambio, hay que estudiarlo antes de decir que sí.

1. Abre [{{ajustes.s_demanda}}](app:/settings/demanda). Para empezar, instala uno de la {{demanda.cfg_biblioteca}}.
2. Ábrelo y revisa las {{demanda.cfg_fases}}: en cada una, quién decide, en cuántas horas y a dónde va si se aprueba o se rechaza.
3. Deja marcado {{demanda.cfg_no_solicitante}}.
4. En {{demanda.cfg_campos}} pones lo que hay que rellenar. En {{demanda.cfg_cierre}}, qué se crea al aprobarla.
5. Pruébalo en {{demanda.cfg_simulador}} y pulsa {{demanda.cfg_guardar_flujo}}.
6. En {{demanda.cfg_tipos}}, crea el tipo, elige ese flujo y di dónde se puede pedir.

El tipo aparece al crear una [solicitud](manual:solicitudes). Las que ya están en marcha terminan con el recorrido con el que empezaron.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| El flujo no es válido | El mensaje dice qué falta: casi siempre, un paso sin aprobador |
| Un gasto siguió otro flujo | Pruébalo en {{approvals.tab_simulador}}. Puede haber otro marcado por defecto |
| La regla no hace nada | Sigue en borrador, o no está activa, o no afecta a esa persona |
| Una regla bloquea a quien no debe | Añádelo en {{pol.excepciones}} y publica una versión nueva |
| Nadie puede decidir un paso | La persona está de baja o el grupo está vacío: cambia el aprobador |
