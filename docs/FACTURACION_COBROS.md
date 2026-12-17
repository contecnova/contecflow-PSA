# Cobros, pagos a proveedores y rectificativas (PENDIENTE 74 y 85)

Qué se cobró y qué se pagó, cuándo, por qué medio y si está conciliado con el banco. Antes la factura solo tenía
`status = paid` y `paid_date`; los cobros parciales y los retrasos se apuntaban en `internal_notes`. Ahora cada
movimiento es una fila y el estado de la factura se calcula de ellos.

## Datos

| Tabla | Qué guarda |
|---|---|
| `cobros` | Un cobro de una factura emitida (`invoice_id`): `fecha`, `importe` (NUMERIC 18,2, en la moneda de la factura), `medio`, `referencia` (extracto, remesa, intento de pago), `conciliado` / `conciliado_en` / `conciliado_por`, `nota`, `registrado_por` (vacío = automático: pasarela o marcado como cobrada). |
| `pagos` | Lo mismo para una factura de subcontrata o proveedor (`subcontractor_invoice_id`). |
| `invoices.importe_cobrado`, `invoices.estado_cobro` | Suma de los cobros y estado derivado: `pendiente`, `parcial`, `cobrada`, `vencida`. |
| `subcontractor_invoices.importe_pagado` | Suma de los pagos. |

Medios (`app/models/cobros.py`, `MEDIOS`): transferencia, domiciliación, tarjeta, pasarela, cheque, efectivo,
compensación, otro. Migración `alembic/versions/350_cobros_y_pagos.py`: crea las tablas y, para lo ya existente, un
cobro (o pago) por el total de cada factura pagada, con su `paid_date`, para que el saldo cuadre.

## Reglas (`app/services/cobros_service.py`)

- Se cobra una factura enviada, vencida o cobrada; nunca un borrador o una anulada (`cobro_factura_no_cobrable`).
- Importe mayor que 0 y no mayor que el saldo (`cobro_supera_saldo` / `pago_supera_saldo`); fecha no futura ni anterior
  a la emisión; medio del catálogo.
- Tras cada cambio se recalcula la factura: cobrada del todo → `paid` con la fecha del último cobro; con saldo y
  vencimiento pasado → `overdue`; si no, `sent`. `estado_cobro` distingue además `parcial`.
- Un cobro conciliado no se quita (primero se deshace la conciliación). Una factura con cobros no se anula
  (`factura_con_cobros_no_se_anula`): se rectifica (abajo).
- Con el mes de la factura cerrado se puede cobrar y rectificar: los campos que mantiene el programa
  (`MANTENIDOS_POR_EL_PROGRAMA` en `app/db/periodos_cerrados.py`) quedan fuera del candado; el contenido fiscal, no.
- Marcar la factura como cobrada sin detalle registra un cobro automático por el saldo (medio `otro`); el webhook de
  Stripe registra un cobro con medio `pasarela` y la referencia del intento de pago.
- Pagos a proveedores: solo facturas aprobadas o pagadas; quien aprobó la factura no registra su pago
  (segregación de funciones, `factura_subcontrata_misma_persona`). Marcar como pagada registra el pago por lo pendiente.
- El resumen de facturación (`total_paid`, `total_pending`, `overdue_amount`) sale de `importe_cobrado`, así que los
  parciales cuentan.

## Rectificativas (PENDIENTE 85, migración 377)

`app/services/rectificativas_service.py`. Una rectificativa es una fila de `invoices` con importes **negativos**, así que
todo lo que suma facturas da el neto sin conocerla.

| Columna | Qué guarda |
|---|---|
| `invoices.rectifica_id` | La factura original |
| `invoices.motivo_rectificacion` | `datos_erroneos`, `importe_erroneo`, `devolucion`, `descuento_posterior`, `operacion_anulada`, `impagada`, `otro` |
| `invoices.rectificacion_libera` | Al emitirla, horas e hitos de la original vuelven a estar por facturar |
| `invoices.importe_rectificado` | En la original: lo ya rectificado, en positivo |
| `cobros.factura_relacionada_id` | La otra factura de una compensación |

1. **Crear** (`POST /invoices/{id}/rectificar`): factura enviada, vencida o cobrada, con importe por rectificar y sin otra
   rectificativa en borrador. Nace en borrador con las líneas que quedan por rectificar, en negativo. Serie `credit_note`
   (`REC-AAAA-0001`). Moneda e impuesto, los de la original. Fecha: ni futura ni anterior a la original.
2. **Editar**: como cualquier borrador. Cantidades en negativo; entre todas no superan el total de la original.
3. **Emitir** (a mano o al aprobarla en la bandeja; el flujo mira el importe sin signo): se compensa con lo que la
   original tenga por cobrar, con un cobro de medio `compensacion` en cada una y signo contrario. No se quita ni se concilia.
4. **Devolver**: si la original ya estaba cobrada, la rectificativa queda con saldo negativo. La devolución se apunta en
   sus cobros: se escribe en positivo y se guarda en negativo, de modo que la suma de `cobros` es la caja real.
5. Emitida **no se anula ni se rectifica**. Si está mal, se hace una factura nueva por la diferencia.

Si después se quita un cobro mal apuntado de la original, lo que vuelve a deberse se cruza con la rectificativa.

**Límites:** no se envía a la Agencia Tributaria ni a sistemas de factura electrónica (tampoco las facturas normales); el
motivo es el del programa, no el código fiscal R1–R5. Que el documento cumpla la norma de cada país lo confirma la asesoría.

## API y pantalla

| Ruta | Guarda |
|---|---|
| `GET/POST /api/v1/invoices/{id}/cobros`, `POST …/cobros/{cobro}/conciliar`, `DELETE …/cobros/{cobro}` | `facturacion.gestionar` |
| `POST /api/v1/invoices/{id}/rectificar` | `facturacion.gestionar` |
| `GET/POST /api/v1/enterprise/subcontractors/{sub}/invoices/{inv}/pagos`, `POST …/pagos/{pago}/conciliar`, `DELETE …/pagos/{pago}` | `empresa.gestionar` |

Pantalla: ficha de la factura en **Facturas** → sección **Cobros** (`frontend/src/components/invoices/CobrosDeFactura.tsx`):
total, cobrado, saldo y estado; formulario «Registrar cobro» (importe propuesto = saldo); tabla de cobros con
conciliar / deshacer y quitar. La lista de facturas muestra «Cobrado X» en las facturas con cobros parciales. Los pagos
a proveedores usan la misma pieza en la ficha de la factura recibida (**Subcontratistas**, 17-12-2026): parciales o
enteros, conciliar y quitar.

La ficha de la factura enlaza su proyecto y su cliente y ofrece **Enlace de pago** si hay pasarela; al volver de pagar se
abre esa factura (`/invoices?id=…&paid=1`). En **Facturación por hito**, el importe de un hito no se cambia desde que se
pide su aprobación (400 `hito_importe_no_editable`).

Rectificar: botón **Rectificar** en la ficha (`RectificarFactura.tsx`); original y rectificativa se enlazan entre sí. En el
portal la original sale «Rectificada» y la rectificativa «Saldada» o «Pendiente de devolver»; no se paga ni se aprueba.

## GRC

- **Auditoría**: alta, conciliación y baja de cada cobro o pago dejan rastro en `audit_logs` (recurso `cobros` /
  `pagos`, nombre = número de factura), además del cambio de estado de la factura.
- **RGPD**: no hay datos personales nuevos salvo la persona que registra o concilia (id de usuario, mismo tratamiento
  que el resto de la facturación). La retención es la de la factura (borrado en cascada con ella; las facturas están
  sujetas a la conservación fiscal y al bloqueo legal ya existentes).
- **Privilegios**: mismas capacidades que facturas y subcontratas; RLS por `organization_id` en las dos tablas.

- **Rectificativas**: alta, edición, emisión y compensación en `audit_logs`, con la factura original, el motivo y el importe.

## Demo

`historia/p41_rectificativas.py` siembra enteras de impagadas antiguas, parciales con su devolución y una en borrador.
`historia/p40_finanzas.py` siembra 10 años de cobros (al contado, en dos plazos, retrasados, impagados en
reclamación; domiciliación en las cuotas recurrentes; conciliados los de más de 5 días) y pagos a proveedores
(parciales en el 30 % de las aprobadas vencidas). `historia/p986_cobros.py` completa cobros y pagos de las facturas
pagadas que vengan de otros módulos y recalcula importes y estados.
