"""Motor analítico de contecflow (29-11-2026, docs/MOTOR_ANALITICO.md).

Capa semántica por empresa, métricas certificadas compiladas (el modelo de lenguaje
nunca escribe el SQL de una métrica), política de SQL de solo lectura con sqlglot,
enrutado PostgreSQL en directo / almacén DuckDB por empresa (D1), recibos firmados
Ed25519 y GRC (auditoría, retención, bloqueo legal y RGPD).

Paquetes: `catalogo/` (semilla, vistas, repositorio, esquema), `metricas/` (modelo,
compilador, uniones, versión, gobierno, ejecutar, calculadas), `sql/` (política, sesión
de solo lectura, coste), `motor/` (enrutador, almacén DuckDB, ejecución), `salida/`
(recibos) y `gobierno/` (auditoría, retención y RGPD). La fachada es `servicio.py`: la
usan la API y, desde F2/F4, Nexus, MCP, informes y alertas.

Este `__init__` no importa nada: la migración 215 importa `catalogo.vistas` sin cargar
el resto.
"""
