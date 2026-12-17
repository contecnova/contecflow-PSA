---
titulo: Managing the client portal
resumen: Prepare tests, answer what clients ask for, notify them and offer them training.
---
## Before you start

The portal is the website where the client follows its project, asks for things and opens tickets. Here is the part your team handles:

| Screen | What it is for | Who opens it |
|---|---|---|
| [{{nav.client_portal}}](app:/client-portal) | Everything about each project: contacts, tests, requests and documents | Management and project managers |
| [{{nav.portal_autoservicio}}](app:/portal-autoservicio) | Requests, bookings and comments | Management, project managers, team leads and HR |
| [{{nav.portal_alertas}}](app:/portal-alertas) | Alerts to many clients at once | Management, project managers and team leads |
| [{{nav.formacion_portal}}](app:/formacion-portal) | Courses for clients | Management and HR |

Each person's access is given from the client's record: [Clients](manual:clientes).

## Preparing tests for the client

Example: Acme Industries has to sign off the first delivery.

1. Open [{{nav.client_portal}}](app:/client-portal) and choose the project.
2. In {{client_portal.tab_uat}}, press {{client_portal.uat_new_session}}.
3. Enter the title, the address of the test environment and the {{client_portal.uat_label_deadline}}.
4. Press {{client_portal.uat_add_test_case}} for each check: what has to be done and what should happen. Write it for someone who does not know the project.
5. Press {{client_portal.uat_create_session}}. The client can already see it in its portal.

The results appear in the same session. If the client has found something, change the issue's status once it is resolved.

If you made a mistake, press {{common.edit}}. You can do so until the client signs it; after that it is proof of what was agreed, and to repeat it you create another.

## Answering a request

1. In {{client_portal.tab_requests}}, find the request and press {{client_portal.fr_respond}}.
2. Explain your answer and enter the hours, the cost and the weeks.
3. In {{client_portal.fr_label_status}}, choose {{client_portal.fr_status_estimated}} if you are quoting for it or {{client_portal.fr_status_rejected}} if it cannot be done.
4. Press {{client_portal.fr_send_response}}. The client approves or rejects it from its portal.
5. If it approves, press {{client_portal.fr_start_dev}} and, when finished, {{client_portal.fr_completed}}.

### Sharing a document

In {{client_portal.tab_documents}}, press {{client_portal.docs_add}}, fill in the title and the link to the file, and press {{client_portal.docs_share}}. Tick {{client_portal.docs_requires_signature}} if the client has to sign it.

Press a request to read all of it. Until the client has decided, you can use {{portaleq.corregir_respuesta}}. A shared document is changed with {{common.edit}} and stops being visible with {{portaleq.doc_retirar}}; once signed, it cannot be touched.

## Handling requests and bookings

1. Open [{{nav.portal_autoservicio}}](app:/portal-autoservicio). In {{portalServicio.pestana_peticiones}} is what clients have asked for on their own: adding and removing users, more hours, errands.
2. Open one, choose the outcome in {{portalServicio.resolver_como}}, write a note and press {{portalServicio.resolver}}. When you mark it as done, it is applied automatically.
3. In {{portalServicio.pestana_agenda}}, press {{portalServicio.confirmar}} on the bookings you can attend. The meeting is created in your calendar and the client is notified.
4. In {{portalServicio.pestana_comentarios}}, answer questions about the documents.

![Client requests](captura:gestionar-el-portal-peticiones)

## Alerting clients

It is for something that affects several of them: an urgent patch, a planned outage.

1. In [{{nav.portal_alertas}}](app:/portal-alertas), press {{portalServicio.nueva_alerta}}.
2. Choose the type and severity, and write the text and the {{portalServicio.pasos}}, one per line.
3. Choose the {{portalServicio.destino}} and press {{portalServicio.guardar}}.
4. Open the alert, press {{portalServicio.traducir}}, go over the languages and press {{portalServicio.enviar_revision}}.
5. Someone in management who did not write it presses {{portalServicio.aprobar}}.
6. Press {{portalServicio.publicar}}. The clients receive it.

In {{portalServicio.seguimiento}} you see who has read it. With {{portalServicio.reenviar_sin_leer}} you chase only those who are missing.

![Alerts sent to clients](captura:gestionar-el-portal-alertas)

## Offering training

1. In [{{nav.formacion_portal}}](app:/formacion-portal), press {{portalServicio.nuevo_contenido}}, fill in the title, type and link, and save it. If it is a file, open it afterwards and press {{portalServicio.subir_fichero}}.
2. Someone else opens the content and presses {{portalServicio.aprobar}}; then {{portalServicio.publicar}}.
3. In {{portalServicio.pestana_asignaciones}}, press {{portalServicio.nueva_asignacion}}, choose the course and who it is for. If it is {{portalServicio.obligatoria}}, set a deadline.

To give more or less time on a mandatory one, press {{portalServicio.cambiar_plazo}}. It also changes for those who are halfway through, but not for those who have finished. The days count from when it was assigned to them.

## Showing the project to someone without an account

It is for someone who only wants to see how it is going, such as the client's management.

1. In [{{nav.client_portal}}](app:/client-portal), choose the project and open {{portaleq.enlaces}}.
2. Press {{portaleq.enlace_crear}}.
3. Press {{portaleq.enlace_copiar}} and send it. Do it right then: it is not shown again.

It expires on its own. If the wrong person has it, press {{portaleq.enlace_revocar}} and it stops working.

## If something goes wrong

| What you see | What to do |
|---|---|
| {{client_portal.empty_select_title}} | Choose a project in the list above |
| {{portalServicio.sod_curso}} | Ask someone in management or HR to approve it |
| You cannot approve an alert | You wrote it or you are not in management |
| {{portalServicio.sin_publicados}} | Publish the course first |
| The client does not see a section | It may be turned off in the settings of its portal, on its record |
