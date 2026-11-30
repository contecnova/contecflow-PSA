"""Motor de formularios común (migración 225, docs/AUDITORIAS.md §5 y §10; decisión D3).

F0: huella y congelado de versiones (`esquema`) y biblioteca sembrada desde YAML (`biblioteca`).
F1 (30-11-2026): validación completa, guardado, copia y diferencias (`esquema`), evaluación de
condiciones y puntuación con su gemela en TypeScript (`evaluar`), plantillas de la empresa con
versiones, publicación, duplicado e intercambio JSON (`plantillas`), bancos de preguntas
(`bancos`), «generar desde norma» (`desde_norma`) y traducción de textos (`traduccion`). La
guarda de inmutabilidad en `before_flush` vive en `app/db/formularios_congelados.py`.
"""
