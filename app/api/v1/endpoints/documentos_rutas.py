"""Todas las rutas `/documents`, en un solo router y con su orden en un solo sitio (PENDIENTE 32, 07-12-2026, D-33).

Las sirven tres ficheros por responsabilidad, todos con prefijo `/documents`:

| Fichero | Qué | Rutas |
|---|---|---|
| `documentos_gestor` | Gestor documental: carpetas, tipos, papelera, clasificaciones, enlaces, versiones, disposición | literales (`/carpetas`, `/tipos`, `/papelera`, `/clasificaciones`) y `/{doc_id}/…` |
| `documents` | Documento: alta, lista, detalle, edición, baja, subida, descarga, permisos, etiquetas, resumen IA | `""`, `/upload`, `/file/…`, `/by-…/{id}`, `/{doc_id}` y `/{doc_id}/…` |
| `documents_collab` | Instantáneas de edición colaborativa (CRDT) | `/{doc_id}/collab/…` |

Antes se registraban por separado en `routers/delivery.py` y solo el orden de esas líneas evitaba que
`GET /documents/{doc_id}` se tragase `GET /documents/carpetas` (y `/tipos`, `/papelera`, `/clasificaciones`).
Aquí el orden es parte del módulo: **primero el gestor** (sus literales de un segmento), luego el documento y
luego la colaboración. Lo vigilan `tests/test_rutas_tapadas.py` (ninguna ruta de la aplicación tapada por otra
anterior) y `tests/test_documentos_rutas_d33.py` (cada literal del gestor llega a su manejador).
"""
from fastapi import APIRouter

from app.api.v1.endpoints import documentos_gestor, documents, documents_collab

router = APIRouter()
router.include_router(documentos_gestor.router, tags=["Documentos (gestor)"])
router.include_router(documents.router, tags=["Documents"])
router.include_router(documents_collab.router, tags=["Documents Collab"])
