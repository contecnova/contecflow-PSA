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
  o el de la empresa) con `CONOCIMIENTO_VECTORES_MODELO`. PENDIENTE 8 (04-12-2026): cualquier proveedor del
  catálogo con la capacidad `embeddings`, por su familia de API: los compatibles con OpenAI (`/embeddings`:
  OpenAI, Azure, Mistral, Together, Fireworks, DeepInfra, SiliconFlow, NVIDIA, Qwen, Cohere, Novita, LM Studio,
  vLLM, cualquier compatible), Gemini (su `/openai/embeddings`) y Ollama (`/api/embed`). Cada llamada deja su
  uso y coste en `AIUsageLog` (módulo `vectores`, coste del catálogo `ai_models.json`) y cuenta para el tope diario
  de gasto en IA de la empresa (`AI_DAILY_BUDGET_USD`, PENDIENTE 40): gastado, no se llama. Si falla, se cae al local. **D6**: un texto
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


def _llamar_endpoint(proveedor, modelo: str, textos: list[str]) -> tuple[list[list[float]], int]:
    """Vectores y tokens usados, por la familia de API del proveedor (catálogo)."""
    from app.core.encryption import decrypt_value
    from app.services.ai_provider_service.catalogo import (
        PROVIDER_CATALOG, _normalize_ollama_base, _normalize_openai_base, familia_de, tiene_capacidad)
    from app.services.ai_provider_service.clientes import _http, espera_de_ia
    tipo = str(getattr(proveedor.provider, "value", proveedor.provider))
    if not tiene_capacidad(tipo, "embeddings"):
        raise RuntimeError(f"proveedor sin vectores: {tipo}")
    familia = familia_de(tipo)
    clave = decrypt_value(proveedor.api_key) if proveedor.api_key else ""
    espera = espera_de_ia("OUTBOUND_AI_TIMEOUT_SECONDS")
    base = proveedor.api_base_url or (PROVIDER_CATALOG.get(tipo) or {}).get("base_url", "")
    if familia == "ollama":
        base = _normalize_ollama_base(base)
        if base.endswith("/api"):
            base = base[: -len("/api")]
        resp = _http("POST", f"{base}/api/embed", json={"model": modelo, "input": textos}, timeout=espera)
        if resp.status_code != 200:
            raise RuntimeError(f"{tipo} {resp.status_code}")
        datos = resp.json()
        return [list(map(float, v)) for v in datos.get("embeddings") or []], int(datos.get("prompt_eval_count") or 0)
    if familia == "anthropic":
        raise RuntimeError(f"proveedor sin vectores: {tipo}")
    base = _normalize_openai_base(base)
    if familia == "gemini":   # Gemini ofrece vectores en su punto compatible con OpenAI
        base = base if base.endswith("/openai") else f"{base}/openai"
    cabeceras = {"Content-Type": "application/json"}
    if clave:
        cabeceras["Authorization"] = f"Bearer {clave}"
    resp = _http("POST", f"{base}/embeddings", json={"model": modelo, "input": textos}, headers=cabeceras, timeout=espera)
    if resp.status_code != 200:
        raise RuntimeError(f"{tipo} {resp.status_code}")
    cuerpo = resp.json()
    datos = sorted(cuerpo.get("data") or [], key=lambda d: d.get("index", 0))
    uso = cuerpo.get("usage") or {}
    return [list(map(float, d["embedding"])) for d in datos], int(uso.get("prompt_tokens") or uso.get("total_tokens") or 0)


def _registrar_uso(db, org, proveedor, modelo: str, tokens: int, ms: int, error: Optional[str]) -> None:
    """Uso y coste de la llamada de vectores en `AIUsageLog` (módulo `vectores`), sin confirmar la transacción de
    quien llama (indexado a medias): un punto de guardado propio. Un fallo al registrar no rompe el indexado."""
    if not org:
        return
    try:
        from app.models.ai_providers import AIUsageLog
        from app.services.ai_provider_service.gasto import coste_de_vectores
        tipo = str(getattr(proveedor.provider, "value", proveedor.provider))
        with db.begin_nested():
            db.add(AIUsageLog(organization_id=org, provider_id=proveedor.id, user_id=None, module="vectores",
                              model=modelo[:100], tokens_in=tokens, tokens_out=0,
                              cost_usd=coste_de_vectores(tipo, modelo, tokens), latency_ms=ms,
                              success=error is None, error_msg=error))
    except Exception:  # noqa: BLE001
        logger.warning("vectores: uso de IA no registrado", exc_info=True)


def _presupuesto_agotado(db, org) -> bool:
    """PENDIENTE 40 (09-12-2026): los vectores cuentan para el tope diario de gasto en IA de la empresa
    (`AI_DAILY_BUDGET_USD`) igual que `call_ai`: si está gastado, no se llama al proveedor (se cae al local)."""
    from app.services.ai_provider_service.gasto import PresupuestoDeIAAgotado, _exigir_presupuesto
    try:
        _exigir_presupuesto(db, org)
    except PresupuestoDeIAAgotado:
        logger.info("vectores: tope diario de IA gastado en la empresa; se usa el modelo local")
        return True
    return False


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
    if _presupuesto_agotado(db, org):
        return None, None   # PENDIENTE 40: con el tope diario gastado no se llama; se usa el local
    import time
    inicio = time.monotonic()
    try:
        vectores, tokens = _llamar_endpoint(proveedor, modelo, textos)
    except Exception as exc:  # noqa: BLE001  se cae al local
        logger.warning("vectores: el proveedor %s no dio vectores; se usa el local", tipo, exc_info=True)
        _registrar_uso(db, org, proveedor, modelo, 0, int((time.monotonic() - inicio) * 1000), str(exc)[:500])
        return None, None
    _registrar_uso(db, org, proveedor, modelo, tokens, int((time.monotonic() - inicio) * 1000), None)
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


# ── Vectores de imagen (PENDIENTE 50, 09-12-2026; docs/DOCUMENTOS.md §29.3) ───────────────────────────────────
#
# Para buscar imágenes y fotogramas por texto: un modelo local de imágenes y frases (familia CLIP, con
# sentence-transformers de requirements-ml.txt) codifica la imagen y un modelo de texto ALINEADO con él codifica la
# consulta (multilingüe: es/en/zh). Los nombres salen del ajuste por empresa o, vacío, de `_locales_por_defecto` del
# catálogo (`imagen`, `imagen_texto`): nada fijo en el código. Siempre local (la imagen no sale: D6 sin excepción).
# La firma `imagen:local:<modelo>` los separa de los de texto: solo se comparan entre sí. Sin la librería o sin el
# modelo (sin red para bajarlo), no hay vectores de imagen: aviso `sin_modelo_de_imagen` y la imagen se encuentra
# por su descripción y su OCR.

PREFIJO_IMAGEN = "imagen:"
_MODELOS_DE_IMAGEN: dict = {}


def _modelo_de_imagen(nombre: str):
    """El modelo `nombre` de sentence-transformers, cargado una vez por proceso; `None` si no se puede."""
    if not nombre:
        return None
    if nombre not in _MODELOS_DE_IMAGEN:
        try:
            from sentence_transformers import SentenceTransformer
            _MODELOS_DE_IMAGEN[nombre] = SentenceTransformer(nombre)
        except Exception:  # noqa: BLE001  extra opcional no instalado o modelo no disponible: sin vectores de imagen
            logger.info("vectores: modelo de imagen %s no disponible", nombre, exc_info=True)
            _MODELOS_DE_IMAGEN[nombre] = None
    return _MODELOS_DE_IMAGEN[nombre]


def modelos_de_imagen(db, org) -> tuple[str, str]:
    """`(modelo de imagen, modelo de texto alineado)` de la empresa (ajuste o catálogo)."""
    from app.services.ai_provider_service.catalogo import modelo_local_por_defecto
    from app.services.conocimiento import ajustes
    imagen = ajustes.texto(db, "CONOCIMIENTO_IMAGEN_MODELO", org) or modelo_local_por_defecto("imagen")
    texto = (ajustes.texto(db, "CONOCIMIENTO_IMAGEN_MODELO_TEXTO", org) or modelo_local_por_defecto("imagen_texto")
             or imagen)
    return imagen, texto


def vectores_de_imagen_activos(db, org) -> bool:
    from app.services.conocimiento import ajustes
    return ajustes.booleano(db, "CONOCIMIENTO_IMAGEN_VECTORES", org)


def firma_de_imagen(db, org) -> Optional[str]:
    imagen, _ = modelos_de_imagen(db, org)
    return f"{PREFIJO_IMAGEN}local:{imagen}"[:200] if imagen else None


def codificar_imagenes(db, org, imagenes: Sequence) -> tuple[Optional[list[list[float]]], Optional[str]]:
    """Vectores de imágenes PIL y su firma, o `(None, None)` (apagado, sin librería o sin modelo)."""
    if not imagenes or not vectores_de_imagen_activos(db, org):
        return None, None
    nombre, _ = modelos_de_imagen(db, org)
    modelo = _modelo_de_imagen(nombre)
    if modelo is None:
        return None, None
    try:
        return codificar_con(modelo, imagenes), firma_de_imagen(db, org)
    except Exception:  # noqa: BLE001
        logger.warning("vectores: el modelo de imagen falló", exc_info=True)
        return None, None


def codificar_texto_para_imagenes(db, org, texto: str) -> tuple[Optional[list[float]], Optional[str]]:
    """Vector de una consulta en el espacio de las imágenes (para buscarlas por texto), o `(None, None)`."""
    if not (texto or "").strip() or not vectores_de_imagen_activos(db, org):
        return None, None
    _, nombre = modelos_de_imagen(db, org)
    modelo = _modelo_de_imagen(nombre)
    if modelo is None:
        return None, None
    try:
        return codificar_con(modelo, [texto])[0], firma_de_imagen(db, org)
    except Exception:  # noqa: BLE001
        logger.warning("vectores: el modelo de texto para imágenes falló", exc_info=True)
        return None, None
