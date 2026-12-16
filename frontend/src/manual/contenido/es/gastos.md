---
titulo: Tus gastos
resumen: Apunta un gasto, adjunta el justificante, envíalo a aprobar y sigue su estado hasta que te lo paguen.
---
## Antes de empezar

Ten a mano el recibo, en foto o en PDF. Si el gasto es de un proyecto, comprueba que estás en su equipo.

## Apuntar un gasto

Luis ha pagado un taxi de 37,50 € para ir a ver a Acme Industries.

1. Abre [Gastos](app:/expenses) y pulsa {{expenses.nuevo_gasto}}.
2. Escribe qué es en {{expenses.descripcion}}: «Taxi a Acme».
3. Elige la {{expenses.category}} y el {{expenses.proyecto}}.
4. Pon el {{expenses.importe_obligatorio}} y la {{expenses.fecha_del_gasto}}.
5. Si se le va a cobrar al cliente, marca {{expenses.gasto_facturable_al_cliente}}.
6. Pulsa {{expenses.crear_gasto}}.

El gasto sale en {{expenses.tab_mis}} como {{expenses.st_draft}}. Todavía no lo ha visto nadie más.

![El gasto de Luis, antes de guardarlo](captura:gastos-nuevo)

> [!consejo] Con {{expenses.subir_recibo}}, la IA lee la foto del recibo y rellena los campos. Repásalos antes de guardar.

## Adjuntar el justificante

1. En la lista, pulsa la descripción del gasto.
2. En {{gas.justificantes}}, elige el tipo de documento y pulsa {{gas.adjuntar}}.
3. Mira el apartado {{gas.politicas}}: dice si cumple las normas de tu empresa o qué le falta.

Si el gasto es de varios proyectos, repártelo ahí mismo, en {{gas.reparto}}. Los porcentajes tienen que sumar 100.

## Enviarlo a aprobar

1. En la fila del gasto, pulsa {{expenses.enviar}}.
2. Lee quién lo va a aprobar y si falta algo.
3. Pulsa {{gas.enviar_ahora}}.

El gasto pasa a {{expenses.st_submitted}}. Cuando alguien decida, te llegará un aviso.

| Estado | Qué significa |
|---|---|
| {{expenses.st_draft}} | Puedes cambiarlo o borrarlo |
| {{expenses.st_submitted}} | Espera una decisión. Con {{expenses.retirar}} lo recuperas para corregirlo |
| {{expenses.st_approved}} | Aceptado, a falta de que te lo paguen |
| {{expenses.st_rejected}} | No aceptado. El motivo sale en el gasto |
| {{expenses.st_reimbursed}} | Ya te lo han pagado |

## Corregir un gasto rechazado

1. Lee el motivo en la fila.
2. Pulsa {{expenses.editar}}, corrige lo que haga falta y pulsa {{expenses.guardar_cambios}}. El gasto vuelve a {{expenses.st_draft}}.
3. Si faltaba el justificante, adjúntalo ahora.
4. Vuelve a pulsar {{expenses.enviar}}.

## Apuntar kilómetros o un viaje

- **Coche propio:** escribe los {{gas.km}} y deja el importe vacío. Se calcula solo con la tarifa de tu empresa.
- **Comida con varias personas:** pon cuántas erais en {{gas.asistentes}}, contándote a ti.
- **Viaje con varios gastos:** escribe el mismo nombre en {{gas.viaje}} en todos. Así se comprueban juntos.

## Aprobar los gastos del equipo

**Lo hacen dirección, jefes de proyecto y RRHH.**

1. Abre la pestaña {{expenses.tab_pendientes}} y pulsa {{expenses.revisar}}.
2. Comprueba el importe y el justificante.
3. Pulsa {{expenses.approve}}. Para devolverlo, escribe antes el motivo y pulsa {{expenses.rechazar}}.

Cuando ya se ha pagado, en la pestaña {{expenses.tab_equipo}} pulsa {{expenses.reembolsar}}. El recorrido completo está en [De un gasto a su reembolso](manual:flujo-gasto-a-reembolso).

## Llevarte los gastos a Excel

Pulsa {{expenses.exportar_excel}}. Te bajas tus gastos. Dirección, jefes de proyecto, jefes de equipo y RRHH se bajan los de toda la empresa.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{gas.veredicto_faltan}} | Abre el gasto, adjunta el documento que pide o explica el motivo en las notas |
| {{gas.veredicto_bloqueo}} | El gasto no cumple una norma de tu empresa. Lee cuál y habla con tu responsable |
| No puedes escribir el importe | Has puesto kilómetros: se calcula solo. Bórralos si no es un gasto de coche |
| No puedes cambiar un gasto | Ya está enviado. Púlsale {{expenses.retirar}} y corrígelo |
| No puedes aprobar un gasto tuyo | Nadie aprueba lo suyo: tiene que hacerlo otra persona |
