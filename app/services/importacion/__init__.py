"""Importar desde Excel (PENDIENTE 98, 21-12-2026; decisión del usuario en docs/DECISIONES.md §14).

Un motor común (`motor.py`) y seis definiciones: clientes y contactos (`clientes.py`), personas
(`personas.py`), proyectos y tareas (`proyectos.py`), activos de la CMDB (`cmdb.py`) y, desde el PENDIENTE 99 (que
retira la importación CSV antigua de /billing-reports/import), imputaciones de horas (`imputaciones.py`) y gastos
(`gastos.py`), ambos de quien importa, como su alta a mano. Cada confirmación deja su trabajo en el historial
(`historial.py`, tabla `import_jobs`).

- **Plantilla**: un .xlsx con las cabeceras en el idioma de quien la descarga, una fila de ejemplo y una
  hoja con los valores admitidos de cada columna con opciones.
- **Vista previa**: lee el fichero y dice, fila a fila, si es nueva, repetida (ya existe: no se duplica) o
  tiene errores (código traducible y columna). No guarda nada.
- **Confirmar**: vuelve a leer el fichero, rehace la vista previa y, si no hay errores, da de alta las filas
  nuevas con los servicios de alta de siempre (mismas validaciones, numeración, cupos del plan, permisos y
  auditoría) en UNA transacción: o entran todas o ninguna.

El fichero no se guarda en ningún sitio (RGPD: el de personas lleva datos personales); solo vive en la
memoria de la petición. Límites: `IMPORTAR_MAX_FILAS` y `IMPORTAR_MAX_MB`. Documentación: docs/IMPORTAR_DESDE_EXCEL.md.
"""
