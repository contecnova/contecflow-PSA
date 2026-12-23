# Contecflow a 20 años: arquitectura para que el volumen no lo degrade

Encargo del usuario (13-12-2026): «imagínate que pasan 20 años y el sistema sigue funcionando; no puede volverse una
patata; ha de superar los años y la cantidad de datos sin problemas». PENDIENTE 79. Complementa al 78 (rendimiento de
hoy con la demo de 10 años) y a [docs/RENDIMIENTO.md](../RENDIMIENTO.md).

## 1. Principio

**El coste de una pantalla no puede depender de cuántos años de datos hay.** Una petición de pantalla trabaja sobre
una ventana acotada (periodo, página, elemento) o sobre agregados ya calculados; nunca recorre el histórico entero.
Lo antiguo sigue disponible (auditoría, RGPD, informes), pero por caminos pensados para ello.

## 2. Medido el 13-12-2026 (demo de 10 años, solo lectura)

| Tabla | Filas | Tamaño |
|---|---:|---:|
| `imputations` | 329.322 | 183 MB |
| `exchange_rates` | 161.178 | 32 MB |
| `notifications` | 71.262 | 34 MB |
| `timesheets` | 52.496 | 19 MB |
| `resource_utilization_snapshots` | 50.038 | 15 MB |
| `approval_request_steps` / `approval_decisions` | ~48.000 cada una | ~20 MB |
| `sd_ticket_comments` | 46.631 | 21 MB |
| `tasks` | 42.705 | 37 MB |

Base entera: 860 MB. Tablas particionadas: **0**. `audit_logs` tiene 741 filas en la demo, pero en uso real es la que
más crece (todo cambio deja rastro en la cadena HMAC).

## 3. Piezas

1. **Prueba de volumen permanente.** `scripts/datos_de_volumen.py demo|preparar` multiplica una copia de la demo (×2 = 20 años, ×10 = un
   cliente grande) desplazando fechas y códigos. `scripts/datos_de_volumen.py presupuesto` recorre las peticiones de las pantallas
   principales y compara con un **presupuesto por petición** (`docs/rendimiento/presupuesto.json`: p95 en ms y
   número de consultas). Con ×2 y ×10 el presupuesto debe cumplirse igual. Se ejecuta en el punto 62 y antes de cada
   versión.
2. **Particionado por tiempo** (PostgreSQL, `PARTITION BY RANGE` mensual o anual) de las tablas que solo crecen y no
   reciben claves ajenas: `audit_logs` (la cadena HMAC sigue igual: el orden y la cabeza no dependen de la tabla
   física), `notifications`, `security_events`, `ai_usage_logs`, `email_logs`, `ml_prediction_logs`,
   `resource_utilization_snapshots`, `burnout_risk_snapshots`, `exchange_rates`. El worker crea las particiones
   futuras y la retención borra o archiva particiones enteras (rápido y sin bloquear), respetando el bloqueo legal
   (`app/db/bloqueo_legal.py`). Migración en lotes, reanudable, con copia previa.
   Estado: `security_events` y `ai_usage_logs` (372, 14-12-2026); `audit_logs`, `notifications` e `imputations`
   (386, PENDIENTE 148, 22-12-2026; docs/RENDIMIENTO.md). Las demás, descartadas con medida en RENDIMIENTO.
3. **Agregados precalculados.** Tablas de resumen mensuales (horas y coste por proyecto, persona y cliente; tickets por
   estado y SLA; gasto por partida), actualizadas de forma incremental por el worker y al cerrar periodo. Los paneles,
   el BI, la salud de proyecto y las predicciones leen de ahí, no de `imputations` entero. Un periodo cerrado no se
   recalcula.
4. **Caliente y frío.** Lo cerrado hace más de N años (proyectos, tickets, avisos leídos) sale de las listas por
   defecto (filtro «archivado») e índices parciales sobre lo activo (`WHERE closed_at IS NULL`, `is_read = false`…),
   que no crecen con los años. Los ficheros, siempre en S3 (ya hecho), con clases de almacenamiento por antigüedad.
5. **Reglas de consulta.** Toda lista paginada (por clave, no por `OFFSET` en tablas grandes) con tope; todo agregado
   con periodo; sin `COUNT(*)` sobre tablas grandes en pantallas (recuento estimado o del resumen). Vigilante estático
   de las rutas de lista sin tope.
6. **Migraciones seguras con volumen.** Vigilante de migraciones: índices `CONCURRENTLY`, columnas nuevas sin
   reescribir la tabla, cambios de datos en lotes. Una actualización con 20 años de datos no puede dejar la
   aplicación parada horas.
7. **Mantenimiento de la base.** `pg_stat_statements` activo, autovacuum ajustado por tabla grande, `ANALYZE` tras
   cargas masivas, reindexado concurrente programado y alerta de crecimiento (tamaño por tabla en el panel de
   operación).
8. **Lecturas pesadas aparte (opcional).** `DATABASE_READ_URL` para BI e informes contra una réplica de lectura cuando
   la instalación la tenga; sin ella, todo a la principal.

## 4. Orden

1 (medir) → 3 y 5 (lo que más se nota) → 2 (particionado) → 4, 6 y 7 → 8. Cada pieza con su medida antes y después en
la prueba de volumen ×2 y ×10.
