---
titulo: Organising audits
resumen: Create an audit, review what the auditor finds, fix the failures and close it. And plan the recurring ones.
---
## Before you start

| You want to | Who can |
|---|---|
| See and carry out the audits assigned to you | All internal staff |
| Create, plan, review and close | Management, project managers and team leads |
| Design forms | Management and project managers |
| Set up areas, levels and rules | Management |

If you've been assigned one, go straight to [Carrying out an on-site audit](manual:auditar-en-campo).

> [!importante] Nobody reviews their own work. Whoever carries out the audit doesn't close it, whoever fixes a failure doesn't mark it closed and whoever carries out an action doesn't check whether it worked.

## Creating an audit

Ana wants to check how tidy the warehouse is and assigns it to Diego.

1. Open [Audits](app:/auditorias) and press {{aud.nueva}}.
2. Choose the {{aud.tipo}}. The {{aud.plantilla}} fills in by itself; change it if you have a better one.
3. Type the {{aud.titulo_col}}: "Warehouse tidiness, December".
4. Choose the {{aud.ambito}} (the site), the {{aud.auditor}} (Diego) and the {{aud.auditado}} (whoever answers for the site).
5. Enter the {{aud.fecha_prevista}} and press {{aud.crear}}.

The audit appears with its code and Diego sees it under {{aud.bandeja}}.

![The list of audits](captura:auditorias-lista)

If the date, the place or the person changes, open it and press {{common.edit}}. You can do this until it starts.

## Reviewing and closing it

**Ana does this**, once Diego has submitted it.

1. Open the audit and read the answers, the photos and the note.
2. Press {{aud.revisar}}. Each failing answer proposes a finding.
3. Leave the relevant ones ticked, adjust their {{aud.clasificacion}} and press {{aud.revisar}}.
4. If you saw something the form didn't ask about, press {{aud.hallazgo_nuevo}}.
5. Press {{aud.cerrar}}, choose the {{aud.conclusion}} and write the {{aud.resultado}}.

It becomes {{aud.estado_cerrada}}. With {{aud.informe_pdf}} you take the report with you. With an open major non-conformity it can't be closed as {{aud.conclusion_favorable}}.

## Fixing what was found

1. Open the {{aud.hallazgos_y_acciones}} tab.
2. On the finding, press {{aud.accion_nueva}}.
3. Look for the cause: in {{aud.metodo}}, choose, for example, the five whys.
4. Write the {{aud.plan}}, choose the {{aud.responsable}} and the {{aud.fecha_limite}}, and press {{aud.crear}}. That person receives it as a task.
5. When they have done it, press {{aud.marcar_hecha}}.
6. Someone else checks whether it worked and presses {{aud.verificar_eficaz}} or {{aud.verificar_no_eficaz}}.
7. Press {{aud.marcar_corregido}} and, with another person, {{aud.cerrar_hallazgo}}.

With {{aud.destino}} the finding can go to a project's risk register or be saved as an improvement idea.

Press a finding or an action to see its whole history and correct it. A closed finding and a verified action can no longer be edited: they are part of the record.

## Scheduling recurring ones

1. Open {{aud.planificacion}} › {{aud.pl_planes}} and press {{aud.pl_nuevo_plan}}.
2. Type the name and choose the {{aud.tipo}}, the {{aud.pl_ambitos}} and the {{aud.pl_auditores}}.
3. Choose the {{aud.pl_frecuencia}} and press {{aud.pl_ver_fechas}} to check it.
4. Press {{aud.pl_guardar}}. {{aud.pl_generar}} creates the first ones without waiting for tomorrow.

In {{aud.pl_calendario}} you see them by month or by week and move them to another day with {{aud.pl_reprogramar}}. {{aud.pl_cumplimiento}} tells you how many were done on time. To bring a year's plans together, first create a programme under {{aud.pl_programas}}: while it is a draft it generates nothing.

## Designing a form

1. In [Audit forms](app:/auditorias/formularios), press {{frm.nueva}}, give it a key and a name, and create it. The quickest way is to open one that looks similar and press {{frm.duplicar}}.
2. Open the draft. Press {{frm.anadir_seccion}} and {{frm.anadir_pregunta}}.
3. For each question, decide whether it is {{frm.obligatoria}}, whether it is {{frm.critica}} (if it fails, the result is red even if the score is high) and what {{frm.evidencia}} you ask for.
4. See how it looks in {{frm.vista_previa}} and press {{frm.guardar}}.
5. Press {{frm.publicar}}. From then on that version no longer changes: to correct it, open a {{frm.version_nueva}}.

{{frm.desde_norma}} creates one question for each control in a standard. In {{frm.bancos}} you keep questions to reuse them.

## Setting up areas and rules

**Management does this**, once.

- {{aud.amb_titulo}}: press {{aud.amb_nuevo}} for each site, plant or line. Then {{aud.amb_imprimir_qr}} and stick the label at the site: whoever audits will prove they were there.
- {{aud.lpa}}: short audits by levels of management. Each level says who audits, how often and who is told if it isn't done.
- {{aud.escalado}}: with {{aud.esc_nueva_regla}} you decide who to alert and after how many hours. In {{aud.reglas_empresa}} you set the days to wait before checking an action and whether the signature is mandatory.

## Auditing suppliers and clients

In {{aud.ext_pestana}}, {{aud.ext_asignar}} sends a form to several companies at once; they answer it in their portal and you review it like the others. If something doesn't add up, {{aud.in_situ}} creates the visit. Management can give an outside auditor access with {{aud.ext_conceder}}: the link expires and is cut off with {{aud.ext_revocar}}.

## Seeing how we're doing

The {{aud.panel}} tab brings together the average score, the overdue ones, the open findings and the repeated failures. Start with {{aud.nc_repetidas}}: if something comes up again, the cause wasn't fixed.

The counts can be pressed and open the list of what they count.

## If something doesn't work

| What you see | What to do |
|---|---|
| {{aud.cerrar}} doesn't appear | You carried it out yourself, or it still needs to be reviewed first |
| {{aud.falta_firma_auditado}} | Ask that person to sign on the record |
| You can't check an action | Look at the date shown next to it: a few days have to pass |
| {{frm.guarda_antes}} | Press {{frm.guardar}} and publish again |
| The plan doesn't generate audits | Check that it is active and that its programme is no longer a draft |
