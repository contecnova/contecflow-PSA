---
titulo: My department
resumen: Follow what is being done for your department, sign what is yours to sign and ask for what you need.
---
## Before you start

It is for people who receive service inside the company: Sales, Finance, Operations. Here you see your department as a client would.

All employees can get in, but there is nothing to sign up for: your unit comes from your personnel record. External staff do not have this screen.

## Seeing how everything is going

1. Open [{{nav.mi_departamento}}](app:/mi-departamento). If you belong to several units, choose one in {{internos.col_unidad}}.
2. In {{internos.tab_resumen}}, look at four figures: {{internos.hitos_pendientes}}, {{internos.uat_pendientes}}, {{internos.tickets_abiertos}} and {{internos.sla_en_plazo}}.
3. For the detail, open {{internos.tab_proyectos}} or {{internos.tab_tickets}}. Press any row to see its record.

![Department summary](captura:mi-departamento-resumen)

## Signing off a delivery

When a project reaches an important point, your department says whether it agrees. The {{internos.firmar}} button only appears for whoever can do it, normally the manager.

1. Open {{internos.tab_hitos}} and press {{internos.firmar}} on the delivery.
2. Write a note if you want to leave something on record.
3. Press {{internos.aprobar}} or {{internos.rechazar}}.

The delivery stops being pending and the team sees it.

## Signing off a test

It is signed by the unit's manager or its key user, who is the person who represents you.

1. Open {{internos.tab_uat}} and press the test.
2. Read the {{internos.ficha_casos}}: which {{internos.ficha_pasos}} have to be followed and what the {{internos.ficha_esperado}} is.
3. Run the test for real and press {{internos.firmar}}.
4. Write the note and choose {{internos.uat_superada}} or {{internos.uat_fallida}}.

> [!importante] If something fails, say in the note what you did and what happened. With a “it doesn't work”, the team will have to ask you again.

## Requesting a project or a service

Example: Sales needs a new report.

1. Open {{internos.tab_peticiones}} and press {{internos.pedir}}.
2. In {{internos.col_tipo}}, choose {{internos.pedir_proyecto}} if something has to be built. If it is something routine, choose {{internos.pedir_servicio}} or press {{internos.abrir_catalogo}}.
3. Enter the {{internos.titulo}} and the {{internos.descripcion}}: what problem you want to solve and who it helps.
4. If you know them, enter the {{internos.presupuesto_estimado}} and the dates.
5. Press {{internos.enviar}}.

The request stays in the list and there you see where it has got to.

## Checking the cost

The {{internos.tab_coste}} tab is seen only by the unit's manager and whoever handles its finances. Choose the {{internos.anio}} and compare the {{internos.coste_total}} with the budget. In {{internos.tab_cargos}} is what has been allocated to your unit each month.

If a charge does not add up for you, talk to whoever handles [internal clients](manual:clientes-internos).

## Saying what you think of the service

1. In {{internos.tab_resumen}}, scroll down to {{internos.tu_opinion}} and press {{internos.valorar}}.
2. Choose the {{internos.tipo_encuesta}}, enter the {{internos.puntuacion}} and write a {{internos.comentario}}.
3. Press {{internos.enviar}}.

You can respond once a month. The results and the comments are visible, but not your name.

## Seeing whether what was delivered is useful

{{internos.tab_adopcion}} brings together the training planned for your people and the {{internos.beneficios}}: what was promised at the start and what has really been achieved.

## If something goes wrong

| What you see | What to do |
|---|---|
| {{internos.portal_sin_unidad}} | Ask HR to check the department on your record |
| You do not have the {{internos.firmar}} button | Deliveries are signed by your unit's manager; tests also by the key user |
| {{internos.sin_proyectos}} | Right now there is nothing under way for you |
| You do not see {{internos.tab_coste}} | It is only for the manager and whoever handles finances |
