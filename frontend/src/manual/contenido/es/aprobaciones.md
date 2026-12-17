---
titulo: Aprobar y rechazar
resumen: Decide sobre gastos, horas, ausencias y lo demás que espera tu visto bueno, y deja a alguien en tu lugar.
---
## Antes de empezar

Aquí solo sale lo que te toca decidir a ti ahora. Si una solicitud pasa por varias personas, te llega cuando han terminado las anteriores. Nadie aprueba lo que ha pedido.

## Decidir una solicitud

Luis ha enviado el gasto de un taxi. Ana lo revisa.

1. Abre [Aprobaciones](app:/approvals). La pestaña {{inbox.tab_approvals}} de la bandeja de entrada enseña la misma lista.
2. Pulsa el título de la solicitud. Se abre su ficha.
3. En {{approvals.ficha.que_se_aprueba}}, comprueba el importe, la fecha y el proyecto. Si necesitas ver más, pulsa {{approvals.ficha.abrir}}.
4. En {{approvals.ficha.circuito}}, mira quién ha decidido ya y quién falta.
5. Escribe una {{approvals.ficha.nota}} si quieres explicar algo. Para rechazar es obligatoria.
6. Pulsa {{approvals.approve_action}} o {{approvals.reject_action}}.

Sale {{approvals.decision_registered}} y la solicitud desaparece de tu lista. A quien la pidió le llega un aviso.

![Las solicitudes que esperan una decisión](captura:aprobaciones-lista)

> [!consejo] También puedes decidir desde la lista, sin abrir la ficha. Si pulsas {{approvals.reject_action}}, te pide el motivo.

## Aprobar varias a la vez

1. Elige un tipo en {{approvals.filter_by_entity}}: por ejemplo, solo gastos.
2. Marca la casilla de las que ya has revisado.
3. Pulsa el botón de aprobar la selección, encima de la lista.

## Dejar a alguien en tu lugar

Antes de unas vacaciones, elige quién decide por ti.

1. Pulsa {{approvals.fuera_de_la_oficina}}.
2. Elige a la persona en {{approvals.delegar_en}}.
3. Pon las fechas en {{approvals.desde}} y {{approvals.hasta}}, y pulsa {{approvals.guardar}}.

Durante esos días, tus solicitudes le llegan a esa persona. Si vuelves antes, pulsa {{approvals.quitar}}.

## Decidir desde el correo

Si tu empresa lo tiene activado, el correo de aviso lleva un enlace para decidir sin entrar en la aplicación. Sirve una sola vez.

## Saber por qué te llega algo

Cada solicitud sigue un circuito que define dirección. Un paso puede venir también de una norma de la empresa: por ejemplo, un importe alto que necesita una segunda firma. La ficha lo indica en el propio paso.

### Ver lo que ya se decidió

En la pestaña {{approvals.tab_historial}} están las solicitudes anteriores, con su estado y sus fechas. Con {{approvals.historial_de_quien}} eliges las tuyas o las de todos. Pulsa una para ver quién decidió y qué escribió.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{approvals.no_pending_title}} | No tienes nada por decidir |
| La ficha se abre sin botones | No te toca a ti ese paso, o lo has pedido tú |
| {{approvals.ficha.nadie}} | El circuito no tiene a nadie disponible. Avisa a un administrador |
| Falta una solicitud que esperabas | Aún está en un paso anterior, ya la ha decidido otra persona o la han retirado |
