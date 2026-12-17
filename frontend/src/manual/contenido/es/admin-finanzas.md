---
titulo: Configurar las finanzas
resumen: Tarifas, coste de cada persona, divisas, cierre de meses, contratos de proveedor y reparto entre unidades internas.
---
## Antes de empezar

| Apartado | Quién |
|---|---|
| Tarifas y proveedores | Dirección y jefes de proyecto |
| Coste de las personas | Dirección y RR. HH. Nadie más lo ve |
| Cierre de periodos | Dirección, jefes de proyecto y RR. HH.; reabrir lo aprueba dirección |
| Divisas y clientes internos | Dirección |

La rentabilidad sale de dos números: lo que cobras por hora (tarifa) y lo que te cuesta (coste). Si falta uno, el margen no será cierto.

## {{ajustes.s_rates}}: lo que cobras

1. Abre [{{ajustes.s_rates}}](app:/settings/rates) y pulsa {{ratecards.nueva_tabla_de_tarifas}}.
2. Escribe el nombre, «Tarifas 2027», y en {{tarifas_ui.aplicar_a}} elige si va por perfil, departamento o cliente.
3. Marca {{ratecards.tabla_por_defecto_se_usa_cuando_no}} si es la general. Pulsa {{tarifas_ui.crear_tabla}}.
4. Ábrela y pulsa {{ratecards.nueva_tarifa}}: perfil «Consultor», precio de venta 80, coste interno 45, y desde cuándo vale.
5. Pulsa {{tarifas_ui.anadir}}. Se ve el margen de esa tarifa.

Las horas desde esa fecha se valoran con ella. Para subir precios en enero, {{ratecards.duplicar_con_escalado}} crea una copia con el porcentaje que digas; no cambies la antigua, porque explica lo ya facturado.

![Las tablas de tarifas](captura:admin-finanzas-tarifas)

Para cambiar el nombre o a qué se aplica, pulsa {{tarifas_ui.editar_tabla}}. Si un cliente o un proyecto tiene un precio especial, añádelo con {{tarifas_ui.nueva_excepcion}}: manda sobre la tabla.

## {{ajustes.s_user_costs}}: lo que te cuesta

1. Abre [{{ajustes.s_user_costs}}](app:/settings/user-costs). Si no hay países, pulsa {{usercosts.cargar_predefinidos}}.
2. Busca a la persona. Si pone {{usercosts.falta}}, no tiene coste.
3. Pulsa {{usercosts.nueva_version}} y elige el {{usercosts.pais_region}}: se rellenan los impuestos y las horas al año.
4. Escribe el {{usercosts.salario_bruto_anual}} y la fecha desde la que vale.
5. Revisa el {{usercosts.coste_por_hora}} y pulsa {{usercosts.guardar_version}}.

Cuando haya una subida de sueldo, crea otra versión: los meses pasados conservan su coste. {{usercosts.override_pais}} sirve si tus porcentajes no son los de serie.

> [!importante] Son datos de salarios. Cada cambio queda registrado con quién lo hizo.

Si te equivocaste en una versión, edítala o usa {{usercosts.borrar_version}}. Al borrarla, la anterior pasa a cubrir sus fechas.

## {{ajustes.s_divisas}}: facturar en otra moneda

La aplicación usa los tipos oficiales del Banco Central Europeo, cada importe con el de su fecha.

1. Abre [{{ajustes.s_divisas}}](app:/settings/divisas).
2. Pulsa {{divisas.actualizar_ahora}} para traer los de hoy.
3. Si vas a cargar facturas antiguas, pon la fecha en {{divisas.cargar_desde}} y pulsa {{divisas.cargar_historico}}.

En la tabla de abajo buscas el tipo de una moneda en un día. Si los datos se quedan viejos, sale un aviso.

Los que hayas puesto tú a mano se corrigen y se borran en el [{{nav.finance_dashboard}}](app:/finance-dashboard). Los oficiales no se borran.

## {{ajustes.s_cierre_de_periodos}}: que nadie cambie el pasado

Cuando hayas entregado las cuentas de noviembre, ciérralo.

1. Abre [{{ajustes.s_cierre_de_periodos}}](app:/settings/cierre-de-periodos).
2. En {{cierre.cerrar_titulo}}, elige el mes y qué cierras: horas, gastos, facturas o ingresos.
3. Pulsa {{cierre.cerrar}}.

Sale en {{cierre.cerrados}}. Desde ese momento nadie puede añadir, cambiar ni borrar nada de ese mes; de una factura solo se puede apuntar el cobro.

### Reabrir un mes

1. Pulsa {{cierre.pedir_reapertura}} y explica el {{cierre.motivo}}.
2. Alguien de dirección, distinto de quien lo pidió, pulsa {{cierre.aprobar}}.
3. Corrige lo que haga falta y vuelve a cerrar el mes.

## {{ajustes.s_proveedores}}: contratos más rápidos

En [{{ajustes.s_proveedores}}](app:/settings/proveedores):

- {{proveedores.plantillas}}: pulsa {{proveedores.nueva_plantilla}} y deja puestos los mínimos, los topes y las líneas de precio. Al crear un contrato se copian.
- Los tipos de servicio y las unidades de cobro: lo que sale en los desplegables. Añade «Por dispositivo» si un proveedor te cobra así.
- {{proveedores.umbrales}}: cuánta diferencia aceptas entre lo pactado y lo facturado, y con cuántos días avisa de un documento que caduca. Los cambia dirección.

Los contratos que ya existen no cambian. Cómo se usan: [Proveedores](manual:proveedores).

## {{ajustes.s_clientes_internos}}: repartir gastos comunes

Ejemplo: el correo cuesta 2.000 € al mes y lo usan tres departamentos.

1. Abre [{{ajustes.s_clientes_internos}}](app:/settings/clientes-internos) y crea un servicio compartido.
2. Escribe el nombre y el {{internos.importe_mensual}}.
3. Elige el {{internos.criterio}}: {{internos.criterio_usuarios}} reparte según la gente de cada unidad; {{internos.criterio_fijo}} te deja escribirlo, y tiene que sumar 100.
4. Pulsa {{common.save}} y luego {{internos.vista_previa}} para ver cuánto toca a cada una.

Los cargos del mes lo incluirán. Más en [Clientes internos](manual:clientes-internos). La cuenta contable de esta pantalla solo hace falta si pasas los cargos a vuestro programa de contabilidad.

## {{ajustes.s_propuestas}}: el texto de vuestras ofertas

Lo usan dirección y los jefes de proyecto.

1. Abre [{{ajustes.s_propuestas}}](app:/settings/propuestas) y pulsa {{oportunidad88.nueva_plantilla}}.
2. Ponle nombre, «Oferta de mantenimiento», y escribe el {{oportunidad88.texto}}.
3. Debajo salen los datos que se rellenan solos, como el cliente o el importe. Cópialos donde quieras que aparezcan.
4. Pulsa {{common.save}}.

Se elige en la ficha de cada oportunidad. Cambiarla no afecta a las propuestas ya generadas.

## Si algo no sale

| Qué ves | Qué hacer |
|---|---|
| El margen de un proyecto es altísimo | Hay personas sin coste: busca {{usercosts.falta}} |
| El precio de unas horas no es el esperado | Mira qué tabla se aplica: la del cliente manda sobre la general. Revisa también las fechas |
| Alguien no puede registrar horas de un mes | Está cerrado. Pide reabrirlo si de verdad hace falta |
| No puedes aprobar tu reapertura | Tiene que hacerlo otra persona |
| {{divisas.aviso_sin_tipos}} | Pulsa {{divisas.cargar_historico}}. Hace falta conexión a internet |
