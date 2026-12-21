# Numeración de códigos

**Fecha:** 30-11-2026 (D-05 de [DUPLICADOS.md](propuestas/DUPLICADOS.md)). **Estado:** hecho y probado en la prueba general del 01-12-2026.

## 1. Una sola función

Todo código numerado de la herramienta sale de `app/services/numbering.py`, función interna `_numerar`. Las dos
entradas públicas son envoltorios finos de ella:

| Entrada | Para qué | Quién la usa |
|---|---|---|
| `next_numbered_code(db, entidad, prefix=, padding=, …, org_id=)` | Series configurables por la empresa en Configuración › Numeración (`/settings/numbering`) | proyectos, tareas, facturas (con año y reinicio anual), CR de cambio (todas las altas, §1.1), entregables, contratos, órdenes de trabajo, oportunidades, riesgos, gastos, demandas, cambios ITIL (CHG), incidentes mayores (MI), lecciones (LEC), PIR |
| `siguiente_codigo(db, entidad, prefijo=, relleno=, maximo_existente=, existe=, org_id=)` | Series con prefijo fijo o con clave compuesta (`entidad:subclave`) | tickets (INC/REQ/…), problemas (PRB), KB, CI (`sla_service._siguiente_numero`), subcontratas (SUB), peticiones del portal (FR, UAT), cargos internos, sprints (número por proyecto), Certificaciones (CERT, NIS2; AUD/HAL vía `auditorias.datos`), reglas SoD (`sod_rule`, `SOD-001`, `grc_service.codigo_de_regla_sod`; PENDIENTE 95a) |

### 1.1 Códigos `CR-` de cambio: una sola secuencia por empresa (30-11-2026)

Los cambios de proyecto (`change_requests.code`) se daban de alta por cuatro vías con **dos secuencias**: el portal
de clientes con la suya (`portal_change_request`, prefijo `CR-`) y Cambios, BPMN (acción `change`) y la demanda con
`change_request` (`CR` + `-`). Dos contadores sobre la misma columna: podían sacar el mismo código. Ahora todas
llaman a `change_service._next_code(db, org_id=…)` (secuencia `change_request` de la empresa del cambio; el portal
pasa la empresa del proyecto; `next_numbered_code` admite `org_id`). La migración `240_flujos_en_motor_bpmn` deja la
secuencia común de cada empresa en el mayor de los dos valores (la crea con el formato de siempre, `CR-001`, si no
existía), lo comprueba fila a fila y borra la del portal; al deshacer, devuelve la del portal con el valor de la
común (no repite: la regla 4 salta lo usado). `portal_change_request` sale de `CODIGO_DE_ENTIDAD`. Test:
`tests/test_codigos_de_cambio_una_secuencia.py`.

## 2. Reglas (las aplica `_numerar` a todas)

1. **Secuencia por (empresa, entidad)** en `numbering_sequences`, bloqueada hasta el commit (`FOR UPDATE` en
   PostgreSQL). Dos altas a la vez no sacan el mismo número.
2. **Configuración de la empresa**: si la secuencia existe manda la suya (prefijo, separador, relleno, sufijo, año,
   reinicio anual). Si no existe, se crea heredando la antigua sin empresa (si la hay) o con los valores de quien
   llama.
3. **Arranque en el mayor usado**: al crearse, `current_value` es el mayor número final de los códigos de esa
   entidad **en esa empresa** con ese prefijo (`maximo_numerico`, que no se equivoca con «X-999» frente a
   «X-1000»). Con el año en el código no se busca el máximo (lo resuelve la regla 4).
4. **Salto de ocupados**: si el código siguiente ya existe en la tabla de la entidad (fila dada de alta a mano,
   semilla, importación o código de antes de existir la secuencia), se salta al siguiente libre. Nunca choca con el
   único `(empresa, código)`.
5. **Empresas independientes**: cada empresa tiene su secuencia y su máximo.

La tabla donde vive el código de cada entidad está en `CODIGO_DE_ENTIDAD` (módulo, clase, columna). Una entidad
nueva que se numere por aquí debe añadirse a ese registro (o pasar `existe`/`maximo_existente`); si no, la
numeración funciona pero sin las reglas 3 y 4.

## 3. Semillas e importadores

- Las semillas (`app/db/seed_parts/*`) insertan códigos fijos (PRJ-0001, TSK-0001, OPP-0001…). No hace falta
  sincronizar las secuencias a mano ni con migración: la regla 3 las arranca en el mayor sembrado y la regla 4
  salta cualquier código sembrado después de crear la secuencia.
- El importador CSV de proyectos sin código pide el siguiente a la numeración común (antes `IMP-{posición}`, que
  chocaba al importar dos ficheros).
- La conversión de oportunidad en proyecto (`bookings_service/pipeline_e_informes.py`) y las tareas creadas desde
  el chat (`collaboration/bots.py`, antes `CHAT-` + 6 caracteres al azar) también.

## 4. Fallo que arregla

«Certificaciones › contecflow como proveedor» daba 500 (`UNIQUE projects.organization_id, projects.code` con
PRJ-0001): la secuencia se creaba en 0 aunque la empresa ya tuviera PRJ-0001 sembrado. Afectaba a todas las altas de
proyecto (cartera, demanda, pipeline, plantillas, proyectos y contecflow como proveedor) y, en general, a cualquier
entidad con códigos de antes de su secuencia.

## 5. Lo que no es numeración de empresa

Ordinales dentro de su padre (orden de páginas del cuaderno, versión de un documento o de una plantilla de
formulario, paso de una aprobación, segmento de una reunión) siguen con `max()+1` local. El número de asiento del
fichero que se exporta al ERP (`clientes_internos/cargos.py`) es una referencia dentro del propio fichero.

Auditorías (AUD, HAL, PRA, PLA) y Certificaciones ya usan la numeración común:
`app/services/auditorias/datos.py::siguiente_codigo` delega en `numbering.siguiente_codigo` (secuencia por empresa y
entidad `auditorias_<prefijo>`, que arranca en el mayor código usado y salta los ocupados; D-05 en DUPLICADOS.md).

## 6. Vigilante

`tests/test_duplicados_bloques_1_y_2.py::test_d05_vigilante_no_hay_numeraciones_fuera_de_la_comun` falla si en
`app/` aparece `max(...)+1`, `count()+1` o un f-string `PREFIJO-{n:04d}` fuera de `numbering.py` (con la lista de
ordinales y excepciones explicada). Tests de comportamiento en el mismo fichero: PRJ-0001 sin secuencia → PRJ-0002,
código ocupado → se salta, dos empresas independientes.
