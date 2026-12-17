# Cobros de facturas y pagos a proveedores (PENDIENTE 74)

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
  (`factura_con_cobros_no_se_anula`): se emite una rectificativa.
- Marcar la factura como cobrada sin detalle registra un cobro automático por el saldo (medio `otro`); el webhook de
  Stripe registra un cobro con medio `pasarela` y la referencia del intento de pago.
- Pagos a proveedores: solo facturas aprobadas o pagadas; quien aprobó la factura no registra su pago
  (segregación de funciones, `factura_subcontrata_misma_persona`). Marcar como pagada registra el pago por lo pendiente.
- El resumen de facturación (`total_paid`, `total_pending`, `overdue_amount`) sale de `importe_cobrado`, así que los
  parciales cuentan.

## API y pantalla

| Ruta | Guarda |
|---|---|
| `GET/POST /api/v1/invoices/{id}/cobros`, `POST …/cobros/{cobro}/conciliar`, `DELETE …/cobros/{cobro}` | `facturacion.gestionar` |
| `GET/POST /api/v1/enterprise/subcontractors/{sub}/invoices/{inv}/pagos`, `POST …/pagos/{pago}/conciliar`, `DELETE …/pagos/{pago}` | `empresa.gestionar` |

Pantalla: ficha de la factura en **Facturas** → sección **Cobros** (`frontend/src/components/invoices/CobrosDeFactura.tsx`):
total, cobrado, saldo y estado; formulario «Registrar cobro» (importe propuesto = saldo); tabla de cobros con
conciliar / deshacer y quitar. La lista de facturas muestra «Cobrado X» en las facturas con cobros parciales. Los pagos
a proveedores usan la misma pieza en la ficha de la factura recibida (**Subcontratistas**, 17-12-2026): parciales o
enteros, conciliar y quitar.

La ficha de la factura enlaza su proyecto y su cliente y ofrece **Enlace de pago** si hay pasarela; al volver de pagar se
abre esa factura (`/invoices?id=…&paid=1`). En **Facturación por hito**, el importe de un hito no se cambia desde que se
pide su aprobación (400 `hito_importe_no_editable`).

## GRC

- **Auditoría**: alta, conciliación y baja de cada cobro o pago dejan rastro en `audit_logs` (recurso `cobros` /
  `pagos`, nombre = número de factura), además del cambio de estado de la factura.
- **RGPD**: no hay datos personales nuevos salvo la persona que registra o concilia (id de usuario, mismo tratamiento
  que el resto de la facturación). La retención es la de la factura (borrado en cascada con ella; las facturas están
  sujetas a la conservación fiscal y al bloqueo legal ya existentes).
- **Privilegios**: mismas capacidades que facturas y subcontratas; RLS por `organization_id` en las dos tablas.

## Demo

`historia/p40_finanzas.py` siembra 10 años de cobros (al contado, en dos plazos, retrasados, impagados en
reclamación; domiciliación en las cuotas recurrentes; conciliados los de más de 5 días) y pagos a proveedores
(parciales en el 30 % de las aprobadas vencidas). `historia/p986_cobros.py` completa cobros y pagos de las facturas
pagadas que vengan de otros módulos y recalcula importes y estados.
