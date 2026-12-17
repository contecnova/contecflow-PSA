---
titulo: Certifications and compliance
resumen: Prepare a certification such as ISO 27001, gather the evidence and arrive at the audit with everything in order.
---
## Before you start

- View: management, project managers, team leads and HR.
- Manage programmes, evidence and certificates: management and project managers.
- Audit and test controls: management, project managers and team leads.

Four words that come up all the time:

| Word | What it is |
|---|---|
| Programme | The complete work to obtain or maintain a certification |
| Control | A measure the standard asks for, for example reviewing who has access to what |
| Evidence | What shows the measure is met: a document, a record, a screenshot |
| Statement of applicability | The list of controls, with those that apply and why the others are ruled out |

## Starting a certification

Ana is preparing the company's ISO 27001.

1. Open [Certifications](app:/certificaciones), {{cert.tab_programas}} tab.
2. Press {{cert.desde_plantilla}}.
3. Choose the {{cert.plantilla}} and type the {{cert.empresa_en_documentos}}.
4. Enter the {{cert.fecha_inicio}} date, the {{cert.responsable}} and the {{cert.patrocinador}}.
5. Press {{cert.generar}}.

The programme, a project with its tasks assigned, the list of controls and the starting documents are all created at once.

![The certification programmes](captura:certificaciones-programas)

> [!consejo] Choose the programme in the selector at the top: the other tabs will show only its content.

Press the name of a programme to change its standards, its scope or its owner. Deleting it also removes its controls and evidence; the project is kept.

## Deciding which controls apply

1. Open the {{cert.tab_aplicabilidad}} tab and press a control.
2. In {{cert.aplica}}, decide yes or no. If no, write the {{cert.justificacion}}: the auditor will ask for it.
3. Choose the {{cert.responsable}} and the {{cert.implantacion}} status. Press {{cert.guardar}}.
4. Once it is implemented, someone else tests it in {{cert.pruebas}} and presses {{cert.registrar_prueba}}.

Whoever implemented a control can't test it. If a site does it differently, use {{cert.crear_fila_de_sede}}.

With {{cert.vincular_tarea}} you connect the control to the work that will put it in place.

## Providing evidence

1. Open the {{cert.tab_evidencias}} tab and press {{cert.evidencia_nueva}}.
2. Choose the {{cert.control}}, type the {{cert.titulo}} and say where the proof is: find the {{cert.documento_id}} by its title or paste the {{cert.enlace}}.
3. Enter when it {{cert.caduca}}. The application warns you beforehand.
4. Press {{cert.guardar}}.

In {{cert.tab_programas}}, {{cert.medir}} automatically checks the controls the application can measure and provides their evidence.

Press a piece of evidence to read it. Only those entered by hand can be corrected; those measured by the application cannot be touched.

## Passing the audit

1. In {{cert.tab_externos}}, add the company with {{cert.entidad_nueva}} and the person with {{cert.auditor_nuevo}}. Tick {{cert.nda}} and {{cert.independencia_declarada}}: without both you won't be able to give them access.
2. In {{cert.tab_auditorias}}, press {{cert.auditoria_nueva}} and enter dates, company and auditor.
3. Open {{cert.plan_agenda_muestras}} and write the schedule and what they have asked to see.
4. Give them access with {{cert.conceder_acceso}}: read-only, for a few days and with a record of what they view. Copy the link at that moment; it is not shown again.
5. In {{cert.tab_programas}}, {{cert.paquete}} downloads everything gathered and signed.

### Responding to what they find

1. Note each point with {{cert.hallazgo_nuevo}}.
2. Press {{cert.accion_nueva}}, explain the cause and the plan, and set an owner and a date.
3. When it is done, {{cert.marcar_hecha}}. Someone else checks and presses {{cert.eficaz}} or {{cert.no_eficaz}}.
4. Press {{cert.marcar_corregido}} and, with another person, {{cert.cerrar_hallazgo}}.

### Keeping the certificate

In {{cert.tab_certificados}}, press {{cert.certificado_nuevo}}. Leave the {{cert.proxima_auditoria}} empty and it will be calculated automatically.

## Reporting a serious incident (NIS2)

If the company is subject to NIS2, the deadlines count from when the incident becomes known: 24 hours, 72 hours and one month.

1. On the {{cert.tab_nis2}} tab, press {{cert.incidente_nuevo}}.
2. Type the Service Desk {{cert.ticket}} number, or the title and date by hand.
3. Tick {{cert.significativo}} if it is and press {{cert.crear}}. The three clocks start running.
4. When you notify the authority, open the incident and note it with {{cert.registrar_envio}}.

> [!ojo] The application sends nothing to the authority: it keeps track of the deadline and stores what you reported. You make the notification yourself through the official channel.

While it is still open, you can edit the incident. Be careful with the time you became aware of it: the three deadlines come from it.

## The other tabs

- {{cert.tab_panel}}: what is missing, what is expiring and what is late. It is the first one to look at every week.
- {{cert.tab_matriz}}: one control serves several standards. Here you see how much you have done for each.
- {{cert.tab_proveedores}}: with {{cert.proveedor_nuevo}} you assess those who could stop your business if they fail.
- {{cert.tab_catalogo}}: the standards and their controls. Management changes it. {{cert.importar_texto}} requires having the standard's licence.

Warnings and deadlines are adjusted in [Settings › Certifications](app:/settings/certificaciones).

## If something doesn't work

| What you see | What to do |
|---|---|
| {{cert.elige_programa}} | Choose it in the selector at the top |
| {{cert.justificacion_obligatoria}} | Write why that control doesn't affect you |
| The evidence doesn't count | If it is a document, it has to be approved. Also check whether it has expired |
| You can't give an auditor access | The confidentiality agreement or the independence declaration is missing, or it is outside their dates |
| You can't accept an action as done | You did it yourself: ask someone else |
