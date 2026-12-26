# Cierre de periodos común

PENDIENTE 54 (09-12-2026), migración 289. Carencia «cierre de periodos financieros sin modificación posterior» del
programa «contecflow como proveedor» (controles `cierre-periodos-contables` y `controles-aplicacion`; SOX ITGC, SOC 1
CO-6). Generaliza el cierre que ya tenía el reconocimiento de ingresos.

## 1. Ámbitos y dónde se guardan

| Ámbito | Qué bloquea | Fecha que cuenta | Tabla del cierre |
|---|---|---|---|
| `imputaciones` | `imputations` | `date` | `periodos_cerrados` |
| `gastos` | `expenses` | `expense_date` | `periodos_cerrados` |
| `facturas` | `invoices` y `invoice_lines` | `issue_date` (la línea, la de su factura) | `periodos_cerrados` |
| `ingresos` | asientos de reconocimiento de ingresos | periodo del asiento | `rev_period_closes` (el de siempre) |

Solo se cierran meses ya empezados (422 `cierre_periodo_futuro`); un mes ya cerrado, 409 `periodo_ya_cerrado`.

## 2. Bloqueo (venga de donde venga)

`app/db/periodos_cerrados.py` es un enganche `before_flush` de la sesión: cualquier alta, cambio o baja por el ORM de
esos modelos con fecha (la de antes o la de después del cambio) en un mes cerrado corta con **409 `periodo_cerrado`**
(ámbito y periodo). En una factura de mes cerrado se dejan los campos de `CIERRE_FACTURAS_CAMPOS_LIBRES`
(`status,paid_date,updated_at`: registrar el cobro; el estado, solo entre emitida, vencida y cobrada: ni emitir un borrador
ni anular una emitida, PENDIENTE 170, 25-12-2026; anular un borrador sí se puede, nunca se facturó) y los que mantiene el programa (lo cobrado, lo rectificado, la
pasarela, la decisión del cliente y las notas internas; `MANTENIDOS_POR_EL_PROGRAMA`, 17-12-2026). Los ingresos los sigue bloqueando su servicio
(`asiento_periodo_cerrado`). Límite: un `UPDATE` masivo o SQL a mano no pasa por el enganche (como la guarda de
formularios congelados); los servicios de estos módulos escriben por el ORM. Rectificar o anular en un mes abierto marca como «por facturar» horas de
un mes cerrado: es a propósito, porque cambia la marca de facturada y no la imputación.

## 3. Reapertura con SoD

1. Quien gestiona pide la reapertura con motivo (`POST /cierre/reaperturas`, código `RPE-0001`); una pendiente por mes
   y ámbito (409 `cierre_reapertura_ya_pedida`). Aviso en la aplicación a quien puede aprobar.
2. Otra persona con `cierre.aprobar` **por su rol** (una elevación temporal no vale) aprueba o rechaza; quien la pidió
   no puede (409 `cierre_sod_misma_persona`).
3. Al aprobar se borra el cierre (ingresos: `revenue_service.reopen_period`) y queda `REOPEN` con el código.
4. Sin decidir en `CIERRE_REAPERTURA_CADUCA_HORAS` (72 h) caduca (tarea `cierre-caducar`, `EXPIRE`).

**Cambio:** «Reabrir» en Reconocimiento de ingresos (`DELETE /revenue-recognition/period-closes/{a}/{m}`) ya no reabre:
pide la reapertura (con `motivo` opcional) y devuelve su código.

## 4. API y pantalla

`/api/v1/cierre/periodos` (GET y POST, `cierre.gestionar`: dirección, PM y RRHH), `POST /cierre/reaperturas`
(`cierre.gestionar`), `POST /cierre/reaperturas/{codigo}/aprobar|rechazar` (`cierre.aprobar`: admin). Pantalla:
Configuración › Finanzas › **Cierre de periodos** (`CierreDePeriodosSection.tsx`, kit). Periodos como AAAA-MM,
reaperturas por código, personas por nombre.

## 5. GRC

- **Auditoría** (`periodos_cerrados`): `CLOSE`, `REQUEST`, `APPROVE`, `REJECT`, `REOPEN`, `EXPIRE`; los ingresos
  además `CLOSE`/`REOPEN` en `revenue_periods` como hasta ahora.
- **SoD:** quien pide la reapertura no la aprueba; la aprobación no se puede elevar.
- **RGPD:** sin datos personales nuevos (quién cierra, pide y decide: dato laboral). El bloqueo no impide la supresión
  RGPD de una persona (se borra en cascada por base de datos, no por el ORM de estos modelos).
- **Privilegios:** `cierre.gestionar`, `cierre.aprobar`.
- **BPM:** proceso `period_close` (docs/BPM.md §17).
