---
titulo: Portal del proveedor
resumen: Envía informes y evidencias, consulta lo que tienes encargado y comprueba cuánto se te va a pagar.
---
## Antes de empezar

Es la pantalla de los proveedores. La usa la persona de contacto de cada empresa y solo enseña lo de la suya.

El acceso lo da tu responsable dentro de la empresa. Si al entrar lees {{proveedores.portal_sin_acceso}}, pídeselo a él.

Abre [{{nav.supplier_portal}}](app:/supplier-portal). Estas son sus pestañas:

| Pestaña | Para qué |
|---|---|
| {{proveedores.informes}} | Enviar informes y ver si ya los han revisado |
| {{proveedores.tab_paquetes}} | Los trabajos que tienes encargados |
| {{proveedores.tab_servicios}} | Los servicios que prestas y si cumples los plazos |
| {{proveedores.consumo}} | Lo que se lleva gastado de tu contrato |
| {{proveedores.estados_de_cuenta}} | El resumen cerrado de cada periodo |
| {{demanda.mis_solicitudes}} | Lo que has pedido tú |
| {{aud.ext_autoevaluaciones}} | Los cuestionarios que te piden rellenar |

## Enviar un informe

Ejemplo: cuentas cómo va el desarrollo que tienes encargado.

1. En {{proveedores.informes}}, pulsa {{proveedores.portal_subir_informe}}.
2. Elige el {{proveedores.tipo_de_informe}}. Debajo se explica para qué sirve.
3. Elige el paquete de trabajo o el servicio del que hablas.
4. Pon las fechas {{proveedores.desde}} y {{proveedores.hasta}} y, si es de avance, el {{proveedores.avance_pct}}.
5. Escribe el {{proveedores.resumen}}. Si ves algún peligro para la entrega, cuéntalo en {{proveedores.riesgos}}.
6. Añade los ficheros en {{proveedores.evidencias}}, o pega una dirección en {{proveedores.evidencia_enlace}}.
7. Pulsa {{proveedores.portal_enviar}}. El informe aparece como {{proveedores.informe_estado_submitted}}.

Cuando lo lean, pasará a {{proveedores.informe_estado_reviewed}}. Si te dejan un comentario, lo verás en {{proveedores.notas_revision}}.

### Qué tipo elijo

| Tipo | Cuándo |
|---|---|
| {{proveedores.informe_tipo_progress}} | Cuentas cómo va un trabajo encargado |
| {{proveedores.informe_tipo_periodic}} | Resumes el mes de un servicio |
| {{proveedores.informe_tipo_service_log}} | Detallas lo que has hecho: intervenciones, cambios, guardias |
| {{proveedores.informe_tipo_sla_evidence}} | Demuestras que has cumplido los plazos |

### Corregir un informe ya enviado

Mientras nadie lo haya revisado, pulsa {{prov88.corregir}} para cambiarlo o {{prov88.retirar}} para quitarlo. Después ya no se puede: envía otro.

## Ver qué tienes encargado

En {{proveedores.tab_paquetes}}, cada trabajo muestra su estado y sus {{proveedores.criterios_aceptacion}}. Léelos antes de entregar: es lo que van a comprobar.

Tú no das el trabajo por aceptado; lo hace el jefe de proyecto. Si lo marca como {{proveedores.paquete_estado_rejected}}, verás el motivo.

## Comprobar si cumples los plazos

1. Abre {{proveedores.tab_servicios}}.
2. En el servicio, pulsa {{proveedores.ver_sla}}.
3. Mira cuántos tickets has resuelto y qué parte has contestado y resuelto a tiempo.

> [!importante] Si tu contrato lo prevé, incumplir los plazos descuenta dinero y superarlos lo suma. Lo verás como {{proveedores.creditos}} y {{proveedores.bonus}} en el consumo.

## Saber cuánto vas a cobrar

1. Abre {{proveedores.consumo}} y elige las fechas. En {{proveedores.esperado}} tienes lo que se calcula para ese periodo.
2. Cuando la empresa cierra el periodo, aparece en {{proveedores.estados_de_cuenta}}.
3. Compara ese importe con tu factura. Si hay {{externos.col_diferencia}}, habla con tu responsable antes de enviar otra.

## Contestar un cuestionario

1. Abre {{aud.ext_autoevaluaciones}} y pulsa el que tengas pendiente.
2. Responde y añade las pruebas que te pida.
3. Envíalo. Desde ese momento ya no se puede cambiar.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| El botón de enviar está apagado | Falta el resumen, o no has elegido el trabajo o el servicio |
| {{proveedores.portal_solo_lectura}} | Pregunta a tu responsable qué falta, por ejemplo un documento caducado |
| {{proveedores.sin_paquetes}} | No tienes trabajos encargados por ahora |
| {{proveedores.portal_sin_consumo}} | Cambia las fechas; si sigue vacío, tu contrato no está activo |
| {{proveedores.sin_estados}} | Todavía no se ha cerrado ningún periodo |
