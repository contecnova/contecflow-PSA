"""El servicio de traduccion: un solo camino para todo lo que se traduce.

`traducir(db, org_id, textos, destino, canal=...)` devuelve, por texto, un
`Resultado` con su estado:

- `translated`: traducido (de la cache o del proveedor).
- `same_language`: ya estaba en el idioma destino (o vacio): nada que hacer.
- `unavailable`: no se pudo; `motivo` dice por que (`budget_exhausted`,
  `provider_not_configured`, `provider_error`, `timeout`, `unsupported_language`...).
  Quien llama muestra el original con el aviso.
- `disabled`: la empresa (o ese canal) no traduce. Nada sale de la aplicacion.

Pasos: habilitado por empresa y canal -> idioma de origen (el dado, el del
mensaje o la deteccion local si es segura) -> cache por (texto, origen,
destino, glosario) -> tope de gasto de IA de la empresa -> proveedor por lotes
(`TRANSLATION_MAX_BATCH_CHARS`) -> cache y registro de uso. Un fallo del
proveedor no rompe a quien llama: todo el lote queda `unavailable` (nunca una
mezcla de traducido y a medias dentro del mismo texto).
"""
from __future__ import annotations

import logging
import time
from dataclasses import asdict, dataclass
from typing import Optional

from sqlalchemy.orm import Session

from app.services.traduccion import ajustes
from app.services.traduccion import cache as _cache
from app.services.traduccion import glosario as _glosario
from app.services.traduccion.idiomas import detectar_si_seguro, normalizar
from app.services.traduccion.proveedores import ErrorDeTraduccion, proveedor_de

logger = logging.getLogger(__name__)

TRADUCIDO, MISMO_IDIOMA, NO_DISPONIBLE, DESACTIVADA = "translated", "same_language", "unavailable", "disabled"


@dataclass
class Resultado:
    estado: str
    destino: str
    texto: Optional[str] = None
    origen: Optional[str] = None
    proveedor: Optional[str] = None
    motivo: Optional[str] = None
    desde_cache: bool = False

    def como_dict(self) -> dict:
        d = asdict(self)
        return {"status": d["estado"], "target_language": d["destino"], "text": d["texto"],
                "source_language": d["origen"], "provider": d["proveedor"], "reason": d["motivo"],
                "cached": d["desde_cache"]}


def _todos(n: int, **kw) -> list[Resultado]:
    return [Resultado(**kw) for _ in range(n)]


def _lotes(indices: list[int], textos: list[str], maximo: int) -> list[list[int]]:
    lotes, actual, cuenta = [], [], 0
    for i in indices:
        largo = len(textos[i])
        if actual and cuenta + largo > maximo:
            lotes.append(actual)
            actual, cuenta = [], 0
        actual.append(i)
        cuenta += largo
    if actual:
        lotes.append(actual)
    return lotes


def _registrar_uso_externo(db: Session, org_id: str, proveedor: str, caracteres: int, user_id: Optional[str],
                           latencia_ms: int, error: Optional[str]) -> None:
    """DeepL y Azure no pasan por `call_ai`: su uso (y su coste, si la empresa
    fija el precio) se apunta igual en `AIUsageLog`, que es lo que suma el tope."""
    from app.services.ai_provider_service import _registrar_uso
    from app.services.traduccion.proveedores.ia import MODULO_DE_IA
    coste = caracteres / 1_000_000 * ajustes.coste_por_millon(db, org_id) if error is None else 0.0
    _registrar_uso(db, None, {"model": proveedor, "tokens_in": caracteres, "tokens_out": 0, "cost_usd": coste},
                   user_id=user_id, module=MODULO_DE_IA, latency=latencia_ms, error_msg=error,
                   organization_id=org_id)


def traducir(db: Session, org_id: Optional[str], textos: list[str], destino: str, *, canal: str,
             origen: Optional[str] = None, origenes: Optional[list[Optional[str]]] = None,
             user_id: Optional[str] = None, proveedor: Optional[str] = None) -> list[Resultado]:
    """Traduce `textos` a `destino`. Nunca lanza por el proveedor: degrada a `unavailable`."""
    n = len(textos)
    destino_n = normalizar(destino)
    if not n:
        return []
    if not destino_n:
        return _todos(n, estado=NO_DISPONIBLE, destino=destino or "", motivo="unsupported_language")
    if not ajustes.habilitada_en(db, org_id, canal):
        return _todos(n, estado=DESACTIVADA, destino=destino_n,
                      motivo="disabled" if not ajustes.habilitada(db, org_id) else "channel_disabled")

    minima = ajustes.confianza_minima(db, org_id)
    resultados: list[Optional[Resultado]] = [None] * n
    fuentes: list[Optional[str]] = []
    for i, texto in enumerate(textos):
        dado = normalizar((origenes or [None] * n)[i]) or normalizar(origen)
        fuente = dado or detectar_si_seguro(texto, minima)
        fuentes.append(fuente)
        if not (texto or "").strip() or fuente == destino_n:
            resultados[i] = Resultado(MISMO_IDIOMA, destino_n, texto, fuente or destino_n)

    terminos = _glosario.activos(db, org_id)
    glosarios = {i: _glosario.relevantes(terminos, textos[i], destino_n) for i in range(n) if resultados[i] is None}
    claves = {i: _cache.clave(textos[i], fuentes[i], destino_n, _glosario.huella(glosarios[i])) for i in glosarios}
    en_cache = _cache.buscar(db, org_id, list(claves.values()))
    for i, k in claves.items():
        fila = en_cache.get(k)
        if fila is not None:
            fuente = fila.source_language or fuentes[i]
            estado = MISMO_IDIOMA if fuente == destino_n else TRADUCIDO
            texto = textos[i] if estado == MISMO_IDIOMA else fila.translated_text
            resultados[i] = Resultado(estado, destino_n, texto, fuente, fila.provider, desde_cache=True)

    pendientes = [i for i in range(n) if resultados[i] is None]
    if pendientes:
        _traducir_pendientes(db, org_id, textos, destino_n, pendientes, fuentes, glosarios, claves, resultados,
                             user_id=user_id, proveedor=proveedor or ajustes.proveedor(db, org_id))
    # La cache se confirma con la transaccion de quien llama (no se confirma
    # aqui nada que no sea nuestro). Ojo: `call_ai` si confirma su registro de uso.
    db.flush()
    return [r for r in resultados if r is not None]


def _proveedor_o_motivo(db, org_id, proveedor, user_id, destino):
    """El proveedor listo para `destino`, o el motivo por el que no lo hay: `(prov, None)` / `(None, motivo)`."""
    from app.services.ai_provider_service import PresupuestoDeIAAgotado, _exigir_presupuesto
    try:
        _exigir_presupuesto(db, org_id)
        prov = proveedor_de(db, org_id, proveedor, user_id)
    except PresupuestoDeIAAgotado:
        return None, "budget_exhausted"
    except ErrorDeTraduccion as e:
        return None, e.codigo
    if not prov.admite(destino):
        return None, "unsupported_language"
    return prov, None


def _traducir_lote(db, org_id, prov, lote, textos, destino, fuente, glosarios, user_id):
    """Llama al proveedor con un lote: `(salida, None)` o `(None, motivo)`. Anota el uso de los externos."""
    from app.services.ai_provider_service import PresupuestoDeIAAgotado, _exigir_presupuesto
    externo = prov.nombre != "ai"
    inicio = time.time()
    caracteres = sum(len(textos[i]) for i in lote)
    try:
        if externo:
            _exigir_presupuesto(db, org_id)
        salida = prov.traducir([textos[i] for i in lote], destino, fuente, [glosarios[i] for i in lote])
    except PresupuestoDeIAAgotado:
        return None, "budget_exhausted"
    except ErrorDeTraduccion as e:
        logger.warning("traduccion: %s fallo (%s)", prov.nombre, e)
        if externo:
            _registrar_uso_externo(db, org_id, prov.nombre, caracteres, user_id,
                                   int((time.time() - inicio) * 1000), e.codigo)
        return None, e.codigo
    except Exception:
        logger.exception("traduccion: error inesperado del proveedor %s", prov.nombre)
        return None, "provider_error"
    if externo:
        _registrar_uso_externo(db, org_id, prov.nombre, caracteres, user_id,
                               int((time.time() - inicio) * 1000), None)
    return salida, None


def _anotar_lote(db, org_id, prov, lote, salida, textos, destino, fuente, claves, resultados):
    """Resultado y caché de cada texto traducido (si ya estaba en el destino, se guarda el original)."""
    for i, t in zip(lote, salida, strict=False):
        origen_real = t.origen or fuente
        mismo = origen_real == destino
        texto = textos[i] if mismo else t.texto
        resultados[i] = Resultado(MISMO_IDIOMA if mismo else TRADUCIDO, destino, texto, origen_real, prov.nombre)
        _cache.guardar(db, org_id, claves[i], origen_real, destino, texto, prov.nombre, len(textos[i]))


def _traducir_pendientes(db, org_id, textos, destino, pendientes, fuentes, glosarios, claves, resultados, *,
                         user_id, proveedor):
    def _falla(indices, motivo):
        for i in indices:
            resultados[i] = Resultado(NO_DISPONIBLE, destino, None, fuentes[i], proveedor, motivo)

    prov, motivo = _proveedor_o_motivo(db, org_id, proveedor, user_id, destino)
    if prov is None:
        return _falla(pendientes, motivo)

    # Por origen: un lote no mezcla un origen dado con «detectalo».
    por_origen: dict[Optional[str], list[int]] = {}
    for i in pendientes:
        por_origen.setdefault(fuentes[i], []).append(i)
    maximo = ajustes.max_caracteres_por_lote(db, org_id)
    for fuente, indices in por_origen.items():
        for lote in _lotes(indices, textos, maximo):
            salida, motivo = _traducir_lote(db, org_id, prov, lote, textos, destino, fuente, glosarios, user_id)
            if motivo is not None:
                _falla(lote, motivo)
                continue
            _anotar_lote(db, org_id, prov, lote, salida, textos, destino, fuente, claves, resultados)


def traducir_uno(db: Session, org_id: Optional[str], texto: str, destino: str, *, canal: str,
                 origen: Optional[str] = None, user_id: Optional[str] = None) -> Resultado:
    return traducir(db, org_id, [texto], destino, canal=canal, origen=origen, user_id=user_id)[0]


def traducir_texto(db: Session, org_id: Optional[str], texto: str, destino: str, *, canal: str,
                   origen: Optional[str] = None, user_id: Optional[str] = None) -> Resultado:
    """Un texto suelto (editor, chat interno) y se confirma la cache."""
    r = traducir_uno(db, org_id, texto, destino, canal=canal, origen=origen, user_id=user_id)
    db.commit()
    return r


def probar(db: Session, org_id: str, proveedor: str, destino: str, texto: str) -> dict:
    """Prueba de la pantalla de administracion: llama al proveedor sin cache ni canal.

    Se confirma siempre (lo que el proveedor haya anotado, p. ej. el gasto), pero
    FUERA del `try`: un `commit()` en el `finally` de un `try` con `except` que no
    deshace deja la sesion abortada si falla (ver tests/test_commit_rollback.py).
    """
    resultado = _probar_proveedor(db, org_id, proveedor, destino, texto)
    db.commit()
    return resultado


def _probar_proveedor(db: Session, org_id: str, proveedor: str, destino: str, texto: str) -> dict:
    destino_n = normalizar(destino)
    if not destino_n:
        return {"ok": False, "reason": "unsupported_language"}
    try:
        prov = proveedor_de(db, org_id, proveedor)
        if not prov.admite(destino_n):
            return {"ok": False, "reason": "unsupported_language"}
        salida = prov.traducir([texto], destino_n, None, [[]])
    except ErrorDeTraduccion as e:
        return {"ok": False, "reason": e.codigo}
    except Exception:
        logger.exception("traduccion: prueba del proveedor %s", proveedor)
        return {"ok": False, "reason": "provider_error"}
    return {"ok": True, "text": salida[0].texto, "source_language": salida[0].origen, "provider": proveedor}


def uso_de_la_empresa(db: Session, org_id: str) -> dict:
    """Pantalla de administracion: cache, mensajes traducidos y gasto de hoy de la empresa."""
    from sqlalchemy import func

    from app.models.ai_providers import AIUsageLog
    from app.models.traduccion import KBArticleTranslation, MessageTranslation, TranslationGlossaryTerm
    from app.services.ai_provider_service import _inicio_de_hoy, gasto_de_hoy, presupuesto_diario
    from app.services.traduccion.proveedores.ia import MODULO_DE_IA
    hoy = db.query(func.coalesce(func.sum(AIUsageLog.cost_usd), 0), func.count(AIUsageLog.id)).filter(
        AIUsageLog.organization_id == org_id, AIUsageLog.module == MODULO_DE_IA,
        AIUsageLog.created_at >= _inicio_de_hoy()).one()
    fallos = db.query(func.count(AIUsageLog.id)).filter(
        AIUsageLog.organization_id == org_id, AIUsageLog.module == MODULO_DE_IA,
        AIUsageLog.created_at >= _inicio_de_hoy(), AIUsageLog.success.is_(False)).scalar()
    return {
        "cache": _cache.estadisticas(db, org_id),
        "messages_translated": db.query(func.count(MessageTranslation.id)).filter(
            MessageTranslation.organization_id == org_id).scalar() or 0,
        "glossary_terms": db.query(func.count(TranslationGlossaryTerm.id)).filter(
            TranslationGlossaryTerm.organization_id == org_id,
            TranslationGlossaryTerm.is_active.is_(True)).scalar() or 0,
        "kb_versions_in_review": db.query(func.count(KBArticleTranslation.id)).filter(
            KBArticleTranslation.organization_id == org_id, KBArticleTranslation.status == "in_review").scalar() or 0,
        "today_cost_usd": float(hoy[0] or 0), "today_calls": int(hoy[1] or 0), "today_failures": int(fallos or 0),
        "ai_spend_today_usd": gasto_de_hoy(db, org_id), "ai_daily_budget_usd": presupuesto_diario(db, org_id),
    }
