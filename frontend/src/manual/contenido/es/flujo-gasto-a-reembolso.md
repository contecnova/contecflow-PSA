---
titulo: De un gasto a su reembolso
resumen: Luis paga un taxi de su bolsillo, Ana lo aprueba y Luis recupera el dinero. Todo el recorrido, paso a paso.
---
## El ejemplo

Luis Vega ha ido en taxi a la oficina de Acme Industries y ha pagado 37,50 €. Quiere que la empresa se los devuelva. Ana Torres, su jefa de proyecto, tiene que dar el visto bueno.

| Persona | Papel | Qué hace |
|---|---|---|
| Luis Vega | Desarrollador | Apunta el gasto, adjunta el recibo y lo envía |
| Ana Torres | Jefa de proyecto | Comprueba el gasto, lo aprueba y marca que se ha pagado |

> [!consejo] Puedes seguirlo con los usuarios de la demo. Pon una descripción que reconozcas para encontrar el tuyo.

## 1. Apuntar el gasto

**Lo hace Luis.**

1. Abre [Gastos](app:/expenses) y pulsa {{expenses.nuevo_gasto}}.
2. En {{expenses.descripcion}}, escribe «Taxi a Acme».
3. Elige la {{expenses.category}} y el {{expenses.proyecto}} de Acme.
4. Pon 37,50 en {{expenses.importe_obligatorio}} y comprueba la {{expenses.fecha_del_gasto}}.
5. Si el taxi lo paga al final el cliente, marca {{expenses.gasto_facturable_al_cliente}}.
6. Pulsa {{expenses.crear_gasto}}.

El gasto sale en {{expenses.tab_mis}} como {{expenses.st_draft}}. Hasta que no se envía, solo es una nota.

## 2. Adjuntar el recibo

**Lo hace Luis.** Sin justificante, muchas empresas no pagan.

1. Pulsa la descripción del gasto para abrirlo.
2. En {{gas.justificantes}}, elige el tipo de documento, pulsa {{gas.adjuntar}} y escoge la foto o el PDF del recibo.
3. Lee {{gas.politicas}}. Si pone {{gas.veredicto_faltan}}, dice qué documento o explicación falta.

## 3. Enviarlo

**Lo hace Luis.**

1. En la fila del gasto, pulsa {{expenses.enviar}}.
2. Antes de mandarlo, mira {{gas.quien_aprueba}}. Ahí sabrás a quién esperar.
3. Pulsa {{gas.enviar_ahora}}.

El gasto pasa a {{expenses.st_submitted}}. Si Luis ve ahora un error, puede pulsar {{expenses.retirar}}, corregirlo y volver a enviarlo.

## 4. Aprobarlo

**Lo hace Ana.** Le llega un aviso. Dónde lo decide depende de cómo aprueba los gastos su empresa.

**Si la empresa tiene un circuito de aprobación de gastos:**

1. Abre [Aprobaciones](app:/approvals) y pulsa el título de la solicitud.
2. Comprueba el importe, el proyecto y si lleva justificante.
3. Si quieres, escribe una nota, y pulsa {{approvals.approve_action}}.

Cuando hacen falta varias personas, el gasto pasa a la siguiente. Solo queda aprobado cuando decide la última.

**Si no lo tiene:**

1. Abre [Gastos](app:/expenses) y la pestaña {{expenses.tab_pendientes}}.
2. En el gasto de Luis, pulsa {{expenses.revisar}}.
3. Comprueba el importe y el recibo, y pulsa {{expenses.approve}}.

En los dos casos el gasto queda como {{expenses.st_approved}} y Luis recibe un aviso.

> [!importante] Nadie aprueba ni marca como pagado un gasto suyo, tampoco Ana ni dirección. Los de Ana los decide otra persona.

## 5. Si Ana lo rechaza

Imagina que el recibo no se lee. Ana escribe el motivo, «No se ve el importe», y pulsa {{expenses.rechazar}}.

**Ahora le toca a Luis:**

1. Abre [Gastos](app:/expenses). El gasto está como {{expenses.st_rejected}} y enseña el motivo.
2. Pulsa {{expenses.editar}}, corrige lo que haga falta y pulsa {{expenses.guardar_cambios}}. El gasto vuelve a {{expenses.st_draft}}.
3. Adjunta un recibo que se lea.
4. Pulsa {{expenses.enviar}} otra vez. Ana lo vuelve a recibir.

## 6. Pagarlo y marcarlo como reembolsado

**Lo hace Ana.** También pueden hacerlo dirección y RRHH. El dinero se paga por el cauce de siempre, por ejemplo una transferencia o la nómina. Contecflow no mueve dinero: apunta que ya se ha hecho.

1. Abre [Gastos](app:/expenses) y la pestaña {{expenses.tab_equipo}}.
2. Busca el gasto de Luis. Tiene que estar {{expenses.st_approved}}.
3. Cuando el pago esté hecho, pulsa {{expenses.reembolsar}}.

El gasto pasa a {{expenses.st_reimbursed}}. Ahí acaba su recorrido.

## Comprueba el resultado

- Luis ve el gasto en {{expenses.tab_mis}} como {{expenses.st_reimbursed}}.
- En la ficha del gasto siguen el recibo y los datos de quién lo decidió.
- A Ana ya no le sale entre los pendientes.
- El coste cuenta en el proyecto de Acme. Si era facturable, se le podrá cobrar al cliente.

## Preguntas habituales

### He enviado el gasto y no avanza

Abre el gasto y mira a quién le toca. Si esa persona está de vacaciones, puede haber delegado sus aprobaciones; si no, avísala tú.

### ¿Por qué Ana no puede aprobarlo desde Gastos?

Porque su empresa tiene un circuito de aprobación, o porque el gasto supera un límite y necesita a más personas. En ese caso se decide en [Aprobaciones](app:/approvals).

### ¿Quién decide el circuito?

Dirección, en [Ajustes › Flujos de aprobación](app:/settings/approval-workflows). Ahí se dice cuántas personas aprueban y desde qué importe.

### Aprobar da un error de presupuesto

El proyecto no tiene presupuesto suficiente para ese gasto. Habla con quien lo lleva antes de intentarlo otra vez.

### Tengo varios gastos del mismo viaje

Ponles el mismo nombre en {{gas.viaje}}. Cada uno se envía por separado. Lo demás está en [Tus gastos](manual:gastos).
