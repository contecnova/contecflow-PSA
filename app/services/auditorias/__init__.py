"""Módulo Auditorías (migración 225, docs/AUDITORIAS.md; propuesta docs/propuestas/AUDITORIAS.md).

F0 (hoy): `comun` (empresa, auditoría encadenada), `catalogo` (tipos y niveles LPA
sembrados desde `app/data/auditorias/`, editables por empresa), `datos` (acceso a
datos mínimo: configuración, códigos, ámbitos, auditorías, hallazgos y acciones de
ambos orígenes) y `rgpd` (copia y supresión). La fachada de Certificaciones
(`certificaciones/auditorias.py`, `externos.py`) trabaja sobre las mismas tablas
mediante las subclases de `app/models/certificaciones.py`.

F2 (30-11-2026, docs/AUDITORIAS.md §11): `ejecucion` (crear, asignar, empezar, responder con
la evaluación común, enviar, revisar, cerrar, anular; lista, ficha y panel), `evidencias`
(fotos, adjuntos, firmas e imagen del estándar sobre Documentos), `hallazgos` (hallazgos y
acciones con método de causa, tarea, verificación diferida y destino riesgo/mejora; las de
Certificaciones por su fachada), `bandeja` (bandeja única de los dos orígenes) e `informe`
(PDF con el exportador único y la marca de la empresa).

F3 (30-11-2026, docs/AUDITORIAS.md §12): `recurrencia` (RRULE con `dateutil.rrule`), `planificacion`
(programas, planes, generación con asignación, calendario y cumplimiento), `lpa` (niveles, banco por
ejecución y cobertura por capa), `escalado` (reglas, registro, avisos y BPM) y `planificador` (trabajos
de fondo por empresa: `auditorias_planificar` y `auditorias_escalar`).

F6 (30-11-2026, docs/AUDITORIAS.md §15): `cumplimiento` (controles `audit_*` del informe de cumplimiento y medidas
de Certificaciones) y `de_certificacion` (las auditorías de Certificaciones por las rutas de Auditorías, a su
fachada); el cumplimiento del plan, las NC repetidas y la cobertura LPA tienen su núcleo sin «quién»
(`planificacion.cumplimiento_de`, `lpa.nc_repetidas_de`, `lpa.cobertura_de`) que usan la pantalla, el panel y las
métricas del catálogo (`app/services/metrics/auditorias.py`).
"""
