---
titulo: My company
resumen: Request access, services or hours, connect your tools and download what your auditor asks for.
---
## Before you start

This is where your company's relationship with us is managed. What you can do depends on your role:

| Role | What it adds |
|---|---|
| {{portal:ps.srv.papel_administrador}} | Grants roles, approves requests and connects tools |
| {{portal:ps.srv.papel_usuario_clave}} | Represents you day to day |
| {{portal:ps.srv.papel_responsable_formacion}} | Follows your people's courses and requests training |

Anyone can make a request. If you do not know who your administrator is, look in {{portal:ps.srv.usuarios}}.

## Requesting access, a service or more hours

Example: Acme Industries has a new person in purchasing.

1. Open [{{portal:ps.srv.nav_autoservicio}}](portal:autoservicio) and the {{portal:ps.srv.peticiones}} tab.
2. In {{portal:ps.srv.tipo}}, choose {{portal:ps.srv.tipo_alta_usuario}}.
3. Enter their name and their {{portal:ps.srv.correo}}, and choose their {{portal:ps.srv.papel}}.
4. Press {{portal:ps.srv.pedir}}. The request appears in the list with its number.

![Your company's requests](captura:portal-mi-empresa-peticiones)

You request a removal, a catalogue service or more hours in the same way. Only the details to be filled in change. Courses are requested by your training manager.

> [!importante] When someone leaves your company, request their removal that same day. Until then they will still see your data.

### What happens next

| Status | What it means |
|---|---|
| {{portal:ps.srv.estado_pendiente_cliente}} | An administrator at your company has to authorise it |
| {{portal:ps.srv.estado_pendiente}} | We have it |
| {{portal:ps.srv.estado_en_curso}} | We are working on it |
| {{portal:ps.srv.estado_hecha}} | Finished |

As long as we have not started, you can press {{portal:ps.srv.cancelar}}.

## Approving what your colleagues request

**Done by an administrator at your company.** If the request is yours, another administrator approves it.

1. In {{portal:ps.srv.peticiones}}, find the ones waiting for your approval.
2. Check the amount and press {{portal:ps.srv.aprobar}} or {{portal:ps.srv.rechazar}}.

## Giving someone a role

1. Open {{portal:ps.srv.usuarios}}.
2. Find the person and tick their role. It is saved straight away; to remove it, press it again.

It is a good idea to have at least two administrators: if one is on holiday, the other can approve.

In {{portal:ps.srv.adopcion}} you see how many people use the portal.

## Receiving alerts in Teams or Slack

**Done by an administrator**, preferably with the help of your IT person.

1. Open [{{portal:ps.srv.nav_integraciones}}](portal:integraciones).
2. In {{portal:ps.srv.conectar}}, choose the type, enter a name and paste the address that Teams or Slack gives you.
3. Tick the {{portal:ps.srv.eventos}} and press {{portal:ps.srv.conectar_boton}}.
4. Press {{portal:ps.srv.probar}}. A message has to arrive in your channel.

If another program of yours needs to read the data, enter the {{portal:ps.srv.nombre_de_la_clave}} and press {{portal:ps.srv.crear_clave}}. Copy it right then: it is not shown again.

To take the data away to a spreadsheet, press {{portal:ps.srv.exportar_csv}}.

## Preparing for an audit

In [{{portal:ps.srv.nav_cumplimiento}}](portal:cumplimiento) you have it without having to ask us:

- The {{portal:ps.srv.certificado}} for each month, showing what was resolved on time.
- The proof of which alerts were read and which measures were applied: {{portal:ps.srv.evidencia_alertas}}.
- The courses your people have taken: {{portal:ps.srv.evidencia_formacion_pdf}}.
- How long we keep each item of data, in {{portal:ps.srv.retencion}}.

![Certificates and evidence for your auditor](captura:portal-mi-empresa-cumplimiento)

## Answering surveys and questionnaires

- In [{{portal:nav_surveys}}](portal:surveys) you tell us how we are doing. Rate each aspect and press {{portal:clientstabs.enviar_respuesta}}. It takes a minute. The response is saved with your name and the team can see it.
- In [{{portal:nav_autoevaluaciones}}](portal:autoevaluaciones) are the questionnaires we ask you to fill in. Press {{portal:autoeval.aud.ext_empezar}}, answer and press {{portal:autoeval.aud.ext_enviar}}. After that they can no longer be changed.

## If something goes wrong

| What you see | What to do |
|---|---|
| {{portal:ps.srv.solo_admin_papeles}} | Ask an administrator at your company |
| {{portal:ps.srv.solo_admin_integraciones}} | Ask an administrator at your company |
| {{portal:ps.srv.catalogo_vacio}} | Open a [ticket](portal:support) and tell us what you need |
| The test message does not arrive | Check that the address is complete and starts with https:// |
| {{portal:autoeval.aud.ext_completa_antes}} | See which questions are marked and answer them |
