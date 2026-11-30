"""Módulo Auditorías (migración 225, docs/AUDITORIAS.md; propuesta docs/propuestas/AUDITORIAS.md).

F0 (hoy): `comun` (empresa, auditoría encadenada), `catalogo` (tipos y niveles LPA
sembrados desde `app/data/auditorias/`, editables por empresa), `datos` (acceso a
datos mínimo: configuración, códigos, ámbitos, auditorías, hallazgos y acciones de
ambos orígenes) y `rgpd` (copia y supresión). La fachada de Certificaciones
(`certificaciones/auditorias.py`, `externos.py`) trabaja sobre las mismas tablas
mediante las subclases de `app/models/certificaciones.py`.
"""
