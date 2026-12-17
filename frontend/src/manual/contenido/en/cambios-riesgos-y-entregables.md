---
titulo: Changes, risks and deliverables
resumen: Record what could go wrong, process the changes the client asks for, hand over the work and share out responsibilities.
---
## Before you start

**Done by management and project managers.** The rest of the team only consults the [RACI matrix](app:/raci). On every screen, the first thing to do is choose the project.

## Recording a risk

A risk is something that has not happened yet. Ana fears that Acme Industries will be late giving the data on its products.

1. Open [Risks](app:/risks), choose the project and press {{risks.new_risk}}.
2. Enter the title: “Acme delivers the data late”.
3. Choose the probability and the impact. The level comes from the two.
4. Set an {{risks.form.owner}}: someone who keeps an eye on it.
5. In {{risks.form.mitigation_plan}}, write what you will do to avoid it.
6. Press {{risks.form.create}}.

![The risk register](captura:cambios-riesgos-y-entregables-riesgos)

The risk appears in {{risks.tabs.register}} with its level. {{risks.tabs.matrix}} places them by severity: start with the ones at the top right. When it can no longer happen, edit it and change it to {{risks.options.status_closed}}.

Press a risk to read all of it and edit it. The figures and the matrix cells filter the list; to see them all again, press {{risks_page.quitar_filtro}}.

## Processing a change

Acme asks for the shop to accept payments in instalments. It was not in the contract, so it has to be decided.

1. Open [Change Control](app:/changes), choose the project and press {{changes.nueva_cr}}.
2. Write what is being asked for and why.
3. Enter what it costs, the days it adds and what changes in the scope.
4. Press {{changes.create_cr}}. It stays in {{changes.status_draft}}.
5. Review it and press {{changes.send}}.

**Now someone else decides**, because nobody approves what they asked for themselves:

1. In {{changes.tab_pending}}, press {{changes.review}}.
2. Read the cost and the days.
3. Press {{changes.approve}}. To say no, write the reason first and press {{changes.reject}}.

When the change is done, press {{changes.implement}}.

If changes are voted on in your company, do it in {{changes.tab_cab}}. Voting does not decide on its own: someone closes the vote.

Before voting, press the change: its details show the cost, the test plan and how to undo it if it goes wrong.

Approved changes can be placed in a maintenance window, which is the time set aside for making them: press {{changes.programar}} and choose the window. Management creates the windows with {{changes.nueva_ventana}}. If one already has changes, it can be edited but not deleted.

## Handing something over to the client

A deliverable is something you have promised, such as a manual or a release.

1. Open [Deliverables](app:/deliverables), choose the project and press {{deliverables.new_deliverable}}.
2. Enter the name, the {{deliverables.fecha_planificada}} and the {{deliverables.responsable}}.
3. In {{deliverables.criterios_de_aceptacion}}, make clear when it will be considered good.
4. Press {{deliverables.crear_entregable}}.
5. When you hand it over, change its status to {{deliverables.estado_delivered}}.

Afterwards, someone else presses {{deliverables.aceptar}}, or {{deliverables.rechazar}} with the reason. The person who hands it over cannot accept it.

![The project's deliverables](captura:cambios-riesgos-y-entregables-entregables)

{{deliverables.tab_vista_global}} shows those of all projects. Look there for anything running late.

Press the name of a deliverable to open it. If you paste its address in {{deliverables.documento_url}}, anyone on the project can read it with {{deliverables.abrir_documento}}.

## Sharing out responsibilities

The RACI matrix says who does what in each part of the project:

| Letter | Who they are |
|---|---|
| R, {{raci_ui.rol_r}} | Does the work |
| A, {{raci_ui.rol_a}} | Gives the go-ahead and answers for it |
| C, {{raci_ui.rol_c}} | Gives their opinion beforehand |
| I, {{raci_ui.rol_i}} | Hears about the result |

1. Open the [RACI matrix](app:/raci), choose the project and press {{raci.anadir_entrada}}.
2. Enter the {{raci.nombre_del_elemento}}: “User manual”.
3. Choose the {{raci_ui.persona}} and their {{raci_ui.rol_raci}}, and save.
4. Repeat for the other people, with the same item name.

> [!consejo] Put only one A on each row. The screen lets you put more, but if two people answer for it, nobody does.

If someone moves to a different letter, press the letter and choose the new one: there is no need to remove them.

## If something goes wrong

| What you see | What to do |
|---|---|
| You cannot create anything | Choose a project first |
| You cannot approve a change | You requested it. Someone else has to decide |
| {{deliverables.sod_lo_entregaste_tu}} | Ask another project manager to accept it |
| You cannot delete a change | It is already approved or done: it stays as a record |
| A closed risk has disappeared | The all-projects view does not show them. Choose its project |
| A person appears on two rows of the matrix | The item name is not identical. Remove one and repeat it |
