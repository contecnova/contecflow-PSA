"""Herramientas de Nexus sobre los documentos (F2 del gestor documental, docs/DOCUMENTOS.md §20).

Nexus usa el MISMO índice y los MISMOS permisos que la pantalla Documentos (`conocimiento.buscar` y
`conocimiento.preguntar`, filtro de F1 en SQL antes de ordenar), con `canal="nexus"`: cada búsqueda
y pregunta deja su entrada en la auditoría encadenada (y la pregunta su fila con las citas).

- `buscar_documentos`: fragmentos con su cita (documento, versión, página, párrafo).
- `preguntar_documentos`: respuesta con cita, abstención o extractos.

**D6** (clasificación): el modelo de Nexus es otro proveedor de IA. Lo que esté por encima del tope
de la empresa (`CONOCIMIENTO_MAX_CLASIF_EXTERNA`) no se le devuelve en claro: ni extractos ni la
respuesta redactada con IA local; solo las citas, y la persona la abre en Documentos.

**D9**: no se fusiona con el motor analítico. Para cifras, `consultar_metrica` / `preguntar_datos`;
para lo que dicen los documentos, estas. Nexus puede usar las dos en el mismo mensaje.
"""
from __future__ import annotations

import logging

from app.services.ai_chat.tool_execution.textos import mensaje as _msg

logger = logging.getLogger("contecflow.nexus.documentos")

CANAL = "nexus"
#: Resultados que se le dan al modelo de Nexus como mucho.
MAXIMO_AL_MODELO = 10


def _fallo(exc: Exception) -> dict:
    from app.services.ai_chat.tool_execution.analitica import _fallo as fallo_comun
    return fallo_comun(exc)


def buscar(db, user, entrada: dict, canal: str) -> dict:
    from app.services.conocimiento.buscar import buscar_auditado
    limite = entrada.get("limite") or entrada.get("limit")
    r = buscar_auditado(db, user, str(entrada.get("consulta") or entrada.get("query") or ""), canal=canal,
                        limite=min(int(limite), MAXIMO_AL_MODELO) if limite else MAXIMO_AL_MODELO,
                        documento_ids=entrada.get("documento_ids") or None, carpeta_id=entrada.get("carpeta_id") or None)
    return {"resultados": r["items"], "total": r["total"], "modo": r["modo"], "motivo": r["motivo"],
            "abstencion": r["abstencion"]}


def preguntar(db, user, entrada: dict, canal: str) -> dict:
    from app.services.conocimiento.preguntar import preguntar as _preguntar
    r = _preguntar(db, user, str(entrada.get("pregunta") or entrada.get("question") or ""), canal=canal,
                   documento_ids=entrada.get("documento_ids") or None, carpeta_id=entrada.get("carpeta_id") or None)
    return {k: r.get(k) for k in ("pregunta_id", "respuesta", "respuesta_retenida", "modo", "abstencion", "citas",
                                  "sin_citas", "busqueda", "aviso", "clasificacion_max")}


def _como_herramienta(funcion, tool_input, db, user) -> dict:
    try:
        return funcion(db, user, tool_input, CANAL)
    except Exception as exc:  # noqa: BLE001  el fallo vuelve como resultado, con su código
        db.rollback()
        return _fallo(exc)


def _buscar_documentos(tool_input, db, user, now, is_financial_role):
    if not str(tool_input.get("consulta") or "").strip():
        return {"error": _msg(db, user, "conocimiento_consulta_vacia"), "code": "conocimiento_consulta_vacia"}
    salida = _como_herramienta(buscar, tool_input, db, user)
    if "error" not in salida:
        salida["uso"] = _msg(db, user, "conocimiento_cita")
    return salida


def _preguntar_documentos(tool_input, db, user, now, is_financial_role):
    if not str(tool_input.get("pregunta") or "").strip():
        return {"error": _msg(db, user, "conocimiento_pregunta_vacia"), "code": "conocimiento_pregunta_vacia"}
    salida = _como_herramienta(preguntar, tool_input, db, user)
    if "error" not in salida:
        salida["uso"] = _msg(db, user, "conocimiento_cita")
    return salida


HANDLERS = {
    "buscar_documentos": _buscar_documentos,
    "preguntar_documentos": _preguntar_documentos,
}

#: Las de Nexus sobre documentos (MCP tiene las suyas, con canal `mcp`: `search_documents`, `ask_documents`).
HERRAMIENTAS_DE_DOCUMENTOS = frozenset(HANDLERS)
