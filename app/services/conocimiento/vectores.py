"""El ÚNICO servicio de vectores de contecflow (D5 del gestor documental, F2, 30-11-2026).

Antes, 6 sitios llamaban por su cuenta al modelo de frases (`semantic_classifier._get_model()` y
`.encode(...)`): la sugerencia y la calidad de la KB (`kb_sugerencias`, `kb_calidad`), las
lecciones (`lecciones`), los módulos de IA (`ai_modules/_base`: vector de la KB de IA y su
búsqueda), la inteligencia de incidentes (`incident_intelligence_service`) y el propio motor de
asignación (`semantic_classifier._encode_single`). Ahora todos pasan por aquí:

- `codificar(textos, db=, org=, clasificacion=)` → `(vectores, firma)` o `(None, None)`.
- `codificar_uno(texto)` → un vector o `None` (sin modelo que dé vectores guardables).
- `codificar_con(modelo, textos)` → la llamada `encode` en un solo sitio (la usa el motor de
  asignación con su TF-IDF por empresa, que no es guardable entre procesos).
- `coseno(a, b)`: la ÚNICA similitud coseno (D-31: la del motor de asignación y la de la
  inteligencia de incidentes delegan aquí).
- `trigramas(texto)` / `codificar_uno_o_trigramas(texto)`: el respaldo sin modelo para comparar
  textos entre sí (D-31: venía de la inteligencia de incidentes).

**Dos proveedores** (`CONOCIMIENTO_VECTORES_PROVEEDOR`, por empresa; D5):

- `local` (por defecto): el modelo de frases que ya usa contecflow
  (`EMBEDDING_MODEL_NAME`, backend `transformer`, requirements-ml.txt). Sin él no hay vectores
  guardables y la búsqueda queda en texto completo (el TF-IDF de respaldo fija su vocabulario por
  proceso: un vector de un worker no se compara con el de otro).
- `ia`: el endpoint de vectores del proveedor de IA elegido (`CONOCIMIENTO_VECTORES_PROVEEDOR_ID`,
  o el de la empresa) con `CONOCIMIENTO_VECTORES_MODELO`: OpenAI y compatibles (`/embeddings`:
  OpenAI, Azure, Mistral) y Ollama (`/api/embed`). Si falla, se cae al local. **D6**: un texto
  con clasificación por encima del tope (`CONOCIMIENTO_MAX_CLASIF_EXTERNA`) nunca va a un
  proveedor de vectores externo: se usa el local o se queda sin vector (solo texto completo).

La **firma** (`local:<modelo>` / `ia:<tipo>:<modelo>`) se guarda con cada vector: solo se
comparan vectores de la misma firma (cambiar de modelo deja los viejos fuera hasta reindexar).
Los vectores del índice viven en pgvector si lo hay (`vectores_pg.py`) y siempre en JSON.

F4 (30-11-2026): la KB ya no guarda vectores propios (sus artículos están en el índice común,
fuente `kb`). Siguen con el modelo local (sin `db`) las correcciones de la KB (`kb_calidad`), la
recomendación de lecciones y la inteligencia de incidentes: comparan vectores entre sí, no buscan.
"""
from __future__ import annotations

import logging
import math
from typing import Iterable, Optional, Sequence

logger = logging.getLogger(__name__)

PROVEEDORES = ("local", "ia")
#: Tipos de proveedor con endpoint de vectores compatible con OpenAI.
_COMPATIBLES_OPENAI = ("openai", "azure", "mistral")


# ── Utilidades ───────────────────────────────────────────────────────────────

def a_lista(v) -> list:
    return v.tolist() if hasattr(v, "tolist") else list(v)


def coseno(a: Sequence[float], b: Sequence[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))  # noqa: B905  misma longitud comprobada arriba
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    return dot / (na * nb) if na and nb else 0.0


#: Dimensión del vector de trigramas de respaldo (`trigramas`).
DIM_TRIGRAMAS = 256


def trigramas(texto: str) -> list[float]:
    """Vector de respaldo SIN modelo: frecuencia de trigramas de caracteres con hash fijo.

    D-31 (DUPLICADOS.md, 30-11-2026): vivía dentro de la inteligencia de incidentes. Es
    determinista entre procesos (hash MD5, no un vocabulario por proceso), pero NO es
    semántico ni guardable junto a los del índice (otra firma): solo sirve para comparar
    entre sí textos vectorizados igual cuando no hay modelo de frases.
    """
    import hashlib
    vec = [0.0] * DIM_TRIGRAMAS
    bajo = (texto or "").lower()
    for i in range(len(bajo) - 2):
        idx = int(hashlib.md5(bajo[i:i + 3].encode(), usedforsecurity=False).hexdigest()[:4], 16) % DIM_TRIGRAMAS
        vec[idx] += 1.0
    total = sum(vec) or 1.0
    return [v / total for v in vec]


def codificar_uno_o_trigramas(texto: str) -> list[float]:
    """El vector del modelo local (`codificar_uno`) o, si no hay modelo, `trigramas`."""
    try:
        v = codificar_uno(texto)
    except Exception:  # noqa: BLE001  sin modelo: respaldo determinista
        logger.debug("vectores: sin modelo, trigramas", exc_info=True)
        v = None
    return v if v is not None else trigramas(texto)


def codificar_con(modelo, textos: Iterable[str]) -> list[list[float]]:
    """La llamada `encode` de contecflow, en un solo sitio (transformer o TF-IDF)."""
    lista = list(textos)
    if not lista:
        return []
    try:
        salida = modelo.encode(lista, show_progress_bar=False)
    except TypeError:  # el TF-IDF de respaldo no admite `show_progress_bar`
        salida = modelo.encode(lista)
    return [a_lista(v) for v in salida]


# ── Proveedor local (el modelo de frases de contecflow) ─────────────────────

def modelo_local():
    """`(modelo, es_transformer)` del modelo de frases; `(None, False)` si no se puede cargar."""
    try:
        from app.services.semantic_classifier import _get_model
        return _get_model()
    except Exception:  # noqa: BLE001  sin librería o sin red: no hay vectores, se busca por palabras
        logger.debug("vectores: sin modelo de frases", exc_info=True)
        return None, False


def _nombre_del_modelo_local() -> str:
    from app.core.config import settings
    return str(getattr(settings, "EMBEDDING_MODEL_NAME", "") or "modelo")


def firma_local() -> Optional[str]:
    modelo, es_transformer = modelo_local()
    return f"local:{_nombre_del_modelo_local()}" if modelo is not None and es_transformer else None


def _codificar_local(textos: list[str]) -> tuple[Optional[list[list[float]]], Optional[str]]:
    modelo, es_transformer = modelo_local()
    if modelo is None or not es_transformer:
        return None, None
    try:
        return codificar_con(modelo, textos), f"local:{_nombre_del_modelo_local()}"
    except Exception:  # noqa: BLE001
        logger.warning("vectores: el modelo local falló", exc_info=True)
        return None, None


def codificar_uno(texto: str) -> Optional[list[float]]:
    """Vector local de `texto`, o None (sin modelo guardable o texto vacío)."""
    if not texto:
        return None
    vectores, _ = _codificar_local([texto])
    return vectores[0] if vectores else None


# ── Proveedor de IA ──────────────────────────────────────────────────────────

def proveedor_configurado(db, org) -> str:
    from app.services.conocimiento import ajustes
    valor = ajustes.texto(db, "CONOCIMIENTO_VECTORES_PROVEEDOR", org).lower() or "local"
    return valor if valor in PROVEEDORES else "local"


def _proveedor_de_ia(db, org):
    from app.services.conocimiento import ajustes
    from app.models.ai_providers import AIProvider
    ident = ajustes.texto(db, "CONOCIMIENTO_VECTORES_PROVEEDOR_ID", org)
    if ident:
        from sqlalchemy import or_
        return db.query(AIProvider).filter(
            AIProvider.id == ident, AIProvider.is_active.is_(True),
            or_(AIProvider.organization_id == org, AIProvider.organization_id.is_(None))).first()
    from app.services.ai_provider_service import get_default_provider
    return get_default_provider(db, is_superadmin=False, organization_id=org)


def _llamar_endpoint(proveedor, modelo: str, textos: list[str]) -> list[list[float]]:
    from app.core.config import settings
    from app.core.encryption import decrypt_value
    from app.services.ai_provider_service.catalogo import PROVIDER_CATALOG
    from app.services.ai_provider_service.clientes import _http, espera_de_ia
    tipo = str(getattr(proveedor.provider, "value", proveedor.provider))
    clave = decrypt_value(proveedor.api_key) if proveedor.api_key else ""
    espera = espera_de_ia("OUTBOUND_AI_TIMEOUT_SECONDS")
    if tipo == "ollama":
        base = (proveedor.api_base_url or settings.OLLAMA_BASE_URL).rstrip("/")
        for sufijo in ("/api/chat", "/api"):
            if base.endswith(sufijo):
                base = base[: -len(sufijo)]
        resp = _http("POST", f"{base}/api/embed", json={"model": modelo, "input": textos}, timeout=espera)
        if resp.status_code != 200:
            raise RuntimeError(f"Ollama {resp.status_code}")
        return [list(map(float, v)) for v in resp.json().get("embeddings") or []]
    if tipo in _COMPATIBLES_OPENAI:
        base = (proveedor.api_base_url or PROVIDER_CATALOG.get(tipo, {}).get("base_url", "")).rstrip("/")
        if base.endswith("/chat/completions"):
            base = base[: -len("/chat/completions")]
        resp = _http("POST", f"{base}/embeddings", json={"model": modelo, "input": textos},
                     headers={"Authorization": f"Bearer {clave}", "Content-Type": "application/json"}, timeout=espera)
        if resp.status_code != 200:
            raise RuntimeError(f"API {resp.status_code}")
        datos = sorted(resp.json().get("data") or [], key=lambda d: d.get("index", 0))
        return [list(map(float, d["embedding"])) for d in datos]
    raise RuntimeError(f"proveedor sin vectores: {tipo}")


def _codificar_con_ia(db, org, textos: list[str], clasificacion: Optional[str]
                      ) -> tuple[Optional[list[list[float]]], Optional[str]]:
    from app.services.conocimiento import ajustes, proveedores
    proveedor = _proveedor_de_ia(db, org)
    modelo = ajustes.texto(db, "CONOCIMIENTO_VECTORES_MODELO", org)
    if proveedor is None or not modelo:
        return None, None
    if clasificacion and not proveedores.es_local(db, org, proveedor):
        from app.services.documentos.comun import CLASIFICACIONES, por_encima, tope_ia_externa
        if clasificacion in CLASIFICACIONES and por_encima(clasificacion, tope_ia_externa(db, org)):
            return None, None   # D6: no sale a un proveedor externo
    tipo = str(getattr(proveedor.provider, "value", proveedor.provider))
    try:
        vectores = _llamar_endpoint(proveedor, modelo, textos)
    except Exception:  # noqa: BLE001  se cae al local
        logger.warning("vectores: el proveedor %s no dio vectores; se usa el local", tipo, exc_info=True)
        return None, None
    if len(vectores) != len(textos):
        return None, None
    return vectores, f"ia:{tipo}:{modelo}"[:200]


# ── La entrada común ─────────────────────────────────────────────────────────

def firma(db=None, org=None) -> Optional[str]:
    """La firma con la que se codificaría ahora (para saber si un vector guardado sigue valiendo)."""
    if db is not None and proveedor_configurado(db, org) == "ia":
        from app.services.conocimiento import ajustes
        proveedor = _proveedor_de_ia(db, org)
        modelo = ajustes.texto(db, "CONOCIMIENTO_VECTORES_MODELO", org)
        if proveedor is not None and modelo:
            return f"ia:{getattr(proveedor.provider, 'value', proveedor.provider)}:{modelo}"[:200]
    return firma_local()


def codificar(textos: Sequence[str], *, db=None, org=None, clasificacion: Optional[str] = None,
              lote: int = 64) -> tuple[Optional[list[list[float]]], Optional[str]]:
    """Vectores de `textos` y su firma, o `(None, None)` si no hay proveedor que los dé.

    Con `db` se respeta el proveedor de la empresa (D5) y la clasificación (D6); sin `db`, local.
    """
    lista = [t or "" for t in textos]
    if not lista:
        return [], firma(db, org)
    salida: list[list[float]] = []
    firma_usada: Optional[str] = None
    usar_ia = db is not None and proveedor_configurado(db, org) == "ia"
    for i in range(0, len(lista), max(1, lote)):
        trozo = lista[i:i + lote]
        vectores, f = (_codificar_con_ia(db, org, trozo, clasificacion) if usar_ia else (None, None))
        if vectores is None:
            vectores, f = _codificar_local(trozo)
        if vectores is None or (firma_usada and f != firma_usada):
            return None, None   # sin vectores, o mezclados de dos modelos: nada (texto completo)
        firma_usada = f
        salida.extend(vectores)
    return salida, firma_usada
