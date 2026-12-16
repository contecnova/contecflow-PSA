---
titulo: From an idea to a project
resumen: Someone proposes an idea, it is studied, approved and ends up as a project with its team.
---
## The example

Luis Vega sees that the team copies Acme Industries' orders by hand every morning. He thinks it can be automated and save 20 hours a week. We will take that idea from its proposal to a project under way.

| Person | Role | What they do |
|---|---|---|
| Luis Vega | Developer | Proposes the idea and says what it is for |
| Ana Torres | Project manager | Studies it, works out the cost and then sets up the project |
| Management | Portfolio committee | Decides whether it goes ahead |

> [!importante] Before you start, an administrator has to install the template “Iniciativa de cartera con business case” (Portfolio initiative with business case) in [Settings › Demand flows](app:/settings/demanda). It is done only once. If your company uses another flow, the phases will have other names, but the journey is similar.

## 1. Proposing the idea

**Done by Luis.**

1. Open [Demand](app:/demand) and press {{demanda.nueva_solicitud}}.
2. In {{demanda.tipo}}, choose “Iniciativa de cartera” (Portfolio initiative).
3. Enter the {{demanda.campo_titulo}}: “Automate orders”.
4. In “Descripción” (Description), explain what happens today: “We copy the orders by hand every morning”.
5. In “Business case”, explain why it is worth it: “It saves 20 hours a week and avoids errors”.
6. Press {{demanda.enviar}}.

{{demanda.enviada}} appears. Luis sees it in {{demanda.mis_solicitudes}} as {{demanda.estado_in_progress}}. He can leave the budget and the hours empty: whoever studies it works them out.

## 2. Studying it

**Done by Ana.** This is the “Evaluación” (Evaluation) phase.

1. Open [Demand](app:/demand) and tick {{demanda.pendientes_para_mi}}.
2. Open Luis's idea and read the {{demanda.tab_ficha}}.
3. If she does not understand something, press {{demanda.dec_request_info}} and write the question. It goes back to Luis to answer.
4. Fill in “Presupuesto” (Budget) with 15000 and “Horas estimadas” (Estimated hours) with 200.
5. Press {{demanda.guardar_ficha}}.
6. Press {{demanda.dec_complete}}.

The request moves to the next phase, “Comité de cartera” (Portfolio committee). Without budget and hours this phase cannot be completed.

## 3. Deciding it in the committee

**Done by management.**

1. Open the request from [Demand](app:/demand).
2. Read the {{demanda.resumen_ejecutivo}}, which gathers the important points on one page.
3. If the committee meets another day, set a date in the {{demanda.tab_comite}} tab with {{demanda.agendar_comite}}.
4. When there is a decision, press {{demanda.dec_approve}}.

If the answer is no, press {{demanda.dec_reject}} and write the reason: Luis will read it. If it is “not now”, press {{demanda.dec_hold}}.

With a yes, the request becomes {{demanda.estado_approved}} and something else happens without anyone doing anything: an already approved portfolio proposal is created, with Ana's budget and hours.

## 4. Turning it into a project

**Done by Ana.**

1. Open [Portfolio intake](app:/portfolio/intake).
2. Look for “Automatizar pedidos” (Automate orders). It is {{cartera.estado_approved}}.
3. Press {{cartera.convertir}}.

{{cartera.convertida}} appears and the proposal changes to {{cartera.estado_converted}}. From there, {{cartera.ver_proyecto}} shows you the result.

> [!ojo] The request also has a {{demanda.tab_ejecutar}} tab that can create a project. Do not use it on this journey: you would have the project twice.

## 5. Setting up the team and activating it

**Done by Ana.** The project starts in planning and with no team.

1. Open [Projects](app:/projects) and press the project name.
2. In {{proyectos_ui.tab_equipo}}, press {{proyectos_ui.anadir_miembro}}.
3. Choose Luis Vega, enter his role and his allocation, and press {{proyectos_ui.confirmar_asignacion}}.
4. Press {{proyectos_ui.editar_proyecto}} and change the {{proyectos_ui.col_estado}} to {{proyectos_ui.estado_active}}.
5. Check the dates and press {{projects.btn_save}}.

Luis now sees the project in his list and can log hours on it.

## Check the result

- Luis's request is {{demanda.estado_approved}}, with the phases and who decided in each.
- The proposal is {{cartera.estado_converted}} and links to the project.
- The project has a €15,000 budget, has Luis on the team and is {{proyectos_ui.estado_active}}.

Next is sharing out the work. It is in [Planning the work](manual:planificar-el-trabajo).

## Common questions

### I cannot find “Iniciativa de cartera” among the types

The template has not been installed. An administrator does it in [Settings › Demand flows](app:/settings/demanda).

### Ana cannot complete the phase

It is almost always because the budget or the hours are missing, or because she has typed them but has not pressed {{demanda.guardar_ficha}}.

### Can Ana decide on an idea of her own?

No. Whoever asks for something does not decide on it. Another person who leads projects will study it.

### Can a proposal be created without going through a request?

Yes. In [Portfolio intake](app:/portfolio/intake), with {{cartera.nueva_propuesta}}. It is the normal route when the idea is born in the project office itself.

### And if the idea is just an improvement to an existing project?

Then you do not need a new project. Ask for a change: it is in [Changes, risks and deliverables](manual:cambios-riesgos-y-entregables).
