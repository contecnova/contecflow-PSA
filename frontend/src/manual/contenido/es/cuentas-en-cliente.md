---
titulo: Cuentas en cliente
resumen: Si trabajas en casa del cliente, lleva aquí tus cuentas, lo que hay instalado, el valor que aportas y tus viajes.
---
## Antes de empezar

Esta pantalla es para quien trabaja dentro de un cliente y responde de que la solución funcione allí. Solo ves las cuentas que te han asignado. Los jefes de proyecto y dirección pueden verlas todas con {{fde.ver_todas}}.

## Ver cómo está tu cuenta

Luis lleva la cuenta de Acme Industries.

1. Abre [Mis cuentas](app:/fde). Cada cliente es una tarjeta.
2. Mira lo urgente: incidencias abiertas, pruebas pendientes y el siguiente hito.
3. Pulsa {{fde.ver_salud}} para saber de dónde sale la nota y si mejora o empeora.

![La cuenta de Acme](captura:cuentas-en-cliente-cuentas)

## Apuntar lo que hay instalado

1. Abre {{fde.pestana_despliegues}} y pulsa {{fde.nuevo_despliegue}}.
2. Escribe el nombre, dónde está instalado y la {{fde.version}}.
3. En {{fde.runbook}}, explica cómo se arranca, se para y se revisa.
4. Pulsa {{fde.guardar}}.

Cuando lo actualices, cambia la versión. La anterior queda en su historial.

> [!ojo] No escribas nunca contraseñas. Pon solo dónde están guardadas.

## Demostrar el valor que aportas

1. Abre {{fde.pestana_valor}}, elige la cuenta y pulsa {{fde.nuevo_resultado}}.
2. Escribe el {{fde.indicador}}: «Horas a la semana copiando pedidos».
3. Pon el {{fde.valor_partida}} (20), el {{fde.objetivo}} (2) y la fecha.
4. Si el cliente lo puede ver, marca {{fde.publicar_en_portal}}. Guarda.
5. Cada mes, pulsa {{fde.anotar_medicion}} y escribe el dato real.

El avance se calcula solo.

## Contárselo al cliente

Todo esto está en {{fde.pestana_portal}}, con la cuenta elegida:

- **Informe del mes:** elige el mes, pulsa {{pve.preparar_borrador}}, corrige el {{pve.texto_del_informe}} y revisa la {{pve.vista_previa}}. Al publicarlo, el cliente lo ve en su portal y le llega por correo.
- **Una aprobación:** pulsa {{pve.pedir_aprobacion}}, explica qué pides y pon una fecha límite. La respuesta del cliente sale en la misma lista.
- **Un corte programado:** pulsa {{pve.anunciar_mantenimiento}} y pon cuándo empieza y cuándo acaba.

## Llevar al producto lo que pide el cliente

1. Abre {{fde.pestana_campo}} y pulsa {{fde.nueva_peticion}}.
2. Escribe qué necesita el cliente y por qué. Guarda.

Si varios clientes piden lo mismo, un jefe de proyecto junta las peticiones y pulsa {{fde.decidir}}. Verás la decisión en tu petición.

## Organizar tus visitas

1. Abre {{fde.pestana_agenda}} y pulsa {{fde.nueva_estancia}}.
2. Elige la cuenta, las fechas y la {{fde.modalidad}}. Guarda.
3. Copia el código de la estancia.
4. En [Gastos](app:/expenses), ponlo en {{gas.viaje}} en cada gasto de esa visita.

Así, al abrir la estancia, ves cuánto ha costado el viaje.

![Las visitas del mes](captura:cuentas-en-cliente-agenda)

## El resto de pestañas

| Pestaña | Para qué |
|---|---|
| {{fde.pestana_datos}} | Seguir, fase a fase, la carga de los datos del cliente |
| {{fde.pestana_activos}} | Reutilizar lo que ya se hizo para otros |
| {{fde.pestana_carrera}} | Ver qué te falta por aprender |
| {{fde.pestana_asignaciones}} | Decidir quién lleva cada cuenta. Solo dirección y jefes de proyecto |

En {{fde.pestana_datos}}, cada fuente de datos se corrige con {{common.edit}}. En {{fde.pestana_campo}}, lo mismo con lo que necesita el cliente.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| {{fde.sin_cuentas}} | Pide a tu jefe de proyecto que te asigne a un cliente |
| {{fde.elige_cuenta}} | Elige el cliente en la lista de arriba |
| No puedes corregir un informe | Ya está publicado y ese mes no se puede volver a preparar. Si tiene un error, retíralo y escribe al cliente. Por eso, revisa la vista previa antes de publicar |
| El viaje no suma un gasto | El código del viaje no coincide. Cópialo tal cual en el gasto |
| No encuentras un despliegue antiguo | Marca {{fde.ver_retirados}} |
