"""Flujos de otros editores en el BPM (migración 227, docs/BPM.md §12; paso 2 en docs/propuestas/FLUJOS_EN_BPM.md).

Todo flujo definido en un editor del sistema aparece en el BPM como proceso de solo lectura,
siempre sincronizado, sin cambiar cómo se ejecuta:

- `adaptadores`: un adaptador por tipo de flujo (definición → grafo, responsable, editor, uso).
- `grafo`: grafo → BPMN 2.0 con su dibujo (fichas traducibles para los textos de estructura).
- `registro`: crear, versionar (huella) y archivar el proceso; auditoría encadenada.
- `uso`: cifras de uso medidas (ejecuciones, duración media y p90, paso donde más se atasca).
- El enganche que dispara la sincronización tras confirmar vive en `app/db/flujos_en_bpm.py`.
"""
from app.services.bpm.flujos.adaptadores import ADAPTADORES, TIPOS  # noqa: F401
from app.services.bpm.flujos.registro import (  # noqa: F401
    SOURCE_KIND, origenes_de, resumen_de_procesos, sincronizar_empresa, sincronizar_en_fondo,
    sincronizar_origen, sincronizar_todas, uso_del_proceso, vinculo_del_proceso,
)
