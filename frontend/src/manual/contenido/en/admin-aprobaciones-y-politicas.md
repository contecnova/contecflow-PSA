---
titulo: Approvals and policies
resumen: Decide who authorises each thing, with what limits and what happens when someone skips them.
---
## Before you start

Management does this. There are three pieces and it is best not to confuse them:

| Piece | Answers |
|---|---|
| [{{ajustes.s_approval_workflows}}](app:/settings/approval-workflows) | Who approves, and in what order? |
| [{{ajustes.s_policies}}](app:/settings/policies) | What are the rules? Limits, supporting documents, warnings |
| [{{ajustes.s_demanda}}](app:/settings/demanda) | What route does a new request follow, from idea to decision? |

This is where you design. To approve what you have pending, go to [Approvals](manual:aprobaciones).

## Creating an approval flow

Expenses are approved by the manager and then by Ana.

1. Open [{{ajustes.s_approval_workflows}}](app:/settings/approval-workflows) and press {{approvals.new_workflow}}.
2. Type the name, "Expenses in two steps", and under {{approvals.entity_type}} choose expenses.
3. Tick {{approvals.default_flow_label}} and press {{approvals.create_workflow}}.
4. The flow opens. Press {{approvals.add_step}}. In {{approvals.approver_type}}, choose {{approvals.approver_manager}}: the manager of whoever requests it.
5. Add another step with {{approvals.approver_user}} and choose Ana.
6. On each step, say how many hours it waits and what happens {{approvals.on_timeout}}. The prudent choice is {{approvals.timeout_escalate}}.
7. Go back to the list. Press {{approvals.validar}} and, if it is fine, {{approvals.publicar}}.

You see {{approvals.flujo_publicado}}. The next expense will go through both steps.

![The approval flows](captura:admin-aprobaciones-y-politicas-flujos)

> [!ojo] Don't use {{approvals.timeout_auto_approve}} for money: it approves without anyone having looked.

### Checking it before using it

Under {{approvals.tab_simulador}}, choose expenses, a department and an amount, and press {{approvals.simular_flujo}}. You will see which flow applies, who approves and how long it may take.

### The rest of this screen

| Tab | What it is for |
|---|---|
| {{approvals.tab_plantillas}} | Ready-made flows: press {{approvals.usar_plantilla}} and adapt it |
| {{approvals.tab_grupos}} | Creating a group, such as the finance committee, where one approval is enough |
| {{approvals.tab_cuellos}} | Which step holds everyone up |
| {{approvals.tab_carga}} | Who has too many approvals on their plate |
| {{approvals.tab_matriz}} | What has a flow and what doesn't |

To change a flow that is already in use, press {{approvals.clonar_version}}, edit the copy and publish it.

The name and description of a workflow are corrected with {{approvals.editar_flujo}}, without making another version. In {{approvals.tab_plantillas}}, {{approvals.ver_pasos}} shows the route before you use it.

## Setting a rule

From €25, expenses need a supporting document.

1. Open [{{ajustes.s_policies}}](app:/settings/policies). Under {{pol.dominio}}, choose {{pol.dominio_gastos}}.
2. Press {{pol.nueva_politica}} and give it a name.
3. In {{pol.tab_definicion}}, say who it affects. Empty means the whole company.
4. In {{pol.tab_reglas}}, press {{pol.anadir_regla}}.
5. Under {{pol.si_se_cumple}}, add the condition: the amount is greater than 25.
6. Under {{pol.entonces}}, press {{pol.anadir_resultado}} and choose {{pol.res_require_attachment}}.
7. Press {{pol.guardar_borrador}}.

It doesn't apply to anyone yet.

### Testing and publishing it

1. In {{pol.tab_simulador}}, press {{pol.simular}}. It goes over the latest expenses and tells you which would have changed.
2. If the result is what you wanted, press {{pol.publicar}} and confirm.

From then on, anyone entering a €30 expense without a photo will see that something is missing. To change it, {{pol.nueva_version}}. To remove it, {{pol.desactivar}}. Under {{pol.tab_historial}} you can see who published each one.

### What a rule can do

| Outcome | What happens |
|---|---|
| {{pol.res_auto_approve}} | It is approved automatically |
| {{pol.res_warn}} | It lets it go on, with a warning |
| {{pol.res_require_justification}} | It asks for an explanation |
| {{pol.res_add_approval_levels}} | It adds someone to the flow |
| {{pol.res_block}} | It doesn't let it be submitted |

> [!consejo] {{pol.cargar_ejemplos}} brings real rules with their per diems by city. They come in as drafts: check the amounts before publishing.

### Amounts that change by place

In {{pol.tab_tablas}}, create one with per diems by country and city, by hand or with {{pol.importar}}. In the rules you choose the table instead of a fixed number.

## Defining a request's route

When someone asks for a project or a change, it has to be studied before saying yes.

1. Open [{{ajustes.s_demanda}}](app:/settings/demanda). To start, install one from the {{demanda.cfg_biblioteca}}.
2. Open it and review the {{demanda.cfg_fases}}: in each one, who decides, within how many hours and where it goes if approved or rejected.
3. Leave {{demanda.cfg_no_solicitante}} ticked.
4. Under {{demanda.cfg_campos}} you set what has to be filled in. Under {{demanda.cfg_cierre}}, what is created when it is approved.
5. Test it in {{demanda.cfg_simulador}} and press {{demanda.cfg_guardar_flujo}}.
6. In {{demanda.cfg_tipos}}, create the type, choose that flow and say where it can be requested.

The type appears when creating a [request](manual:solicitudes). Those already under way finish with the route they started with.

## If something doesn't work

| What you see | What to do |
|---|---|
| The flow isn't valid | The message says what is missing: almost always, a step with no approver |
| An expense followed another flow | Test it in {{approvals.tab_simulador}}. Another one may be set as default |
| The rule does nothing | It is still a draft, or isn't active, or doesn't affect that person |
| A rule blocks someone it shouldn't | Add them under {{pol.excepciones}} and publish a new version |
| Nobody can decide a step | The person is on leave or the group is empty: change the approver |
