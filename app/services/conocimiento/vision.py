"""Visión de imágenes y fotogramas para el índice (PENDIENTE 50, 09-12-2026; docs/DOCUMENTOS.md §29).

Qué hace con cada imagen del documento (la propia imagen subida o un fotograma de un vídeo, hasta
`CONOCIMIENTO_IMAGENES_MAX`):

1. **Descripción con IA de visión** (`CONOCIMIENTO_VISION`): por el punto único de llamadas (`call_ai`: tope de gasto
   de la empresa, registro de uso y coste en `AIUsageLog` del módulo `conocimiento`, adjuntos traducidos a cada
   familia de API). Cualquier proveedor del catálogo con la capacidad `vision`: el de
   `CONOCIMIENTO_VISION_PROVEEDOR_ID`, si no el de la empresa si la tiene, si no uno local. **D6**: por encima del
   tope de la IA externa solo un proveedor LOCAL con visión (`proveedores.para_clasificacion`) y su modelo (o la
   opción local de partida del catálogo, `_locales_por_defecto.vision`); sin él, no se manda a nadie (aviso
   `sin_vision_local`). Antes de mandarla se reduce a `CONOCIMIENTO_VISION_LADO_MAX` píxeles (menos coste).
2. **Vector de imagen** (`CONOCIMIENTO_IMAGEN_VECTORES`): con el modelo LOCAL de imágenes (`vectores.codificar_imagenes`,
   siempre local), para buscarla por texto.

La descripción entra en el índice como texto (con su página o su segundo, citable); el vector de imagen, como un
fragmento propio con firma `imagen:local:<modelo>`. Nunca lanza: lo que no se puede hacer queda como aviso en el
estado del índice. Los fotogramas salen con `ffmpeg` (`fotogramas`), uno cada `CONOCIMIENTO_FOTOGRAMAS_CADA_SEGUNDOS`.
"""
from __future__ import annotations

import base64
import io
import logging
import os
import shutil
import subprocess  # nosec B404  ffmpeg con lista de argumentos, sin shell
import tempfile
from dataclasses import dataclass, field
from typing import Optional

from app.services.conocimiento import ajustes, proveedores, vectores
from app.services.conocimiento.extraer import Bloque, Imagen

logger = logging.getLogger(__name__)

#: Marca con la que empieza la descripción en el texto indexado (el modelo de respuesta sabe qué es).
MARCA = "[imagen]"


@dataclass
class ImagenIndexada:
    texto: str
    pagina: Optional[int]
    segundo: Optional[float]
    vector: list


@dataclass
class Analisis:
    bloques: list[Bloque] = field(default_factory=list)          # descripciones que van al texto
    imagenes: list[ImagenIndexada] = field(default_factory=list)  # con vector de imagen
    firma_imagen: Optional[str] = None
    analizadas: int = 0
    descritas: int = 0
    proveedor: Optional[str] = None
    local: bool = False
    avisos: list[str] = field(default_factory=list)

    def resumen(self) -> dict:
        return {"imagenes": self.analizadas, "descritas": self.descritas, "vectores_de_imagen": len(self.imagenes),
                "vision_proveedor": self.proveedor, "vision_local": self.local}


# ── Proveedor ────────────────────────────────────────────────────────────────

def _tipo(p) -> str:
    return str(getattr(p.provider, "value", p.provider) or "")


def _con_vision(p) -> bool:
    from app.services.ai_provider_service.catalogo import tiene_capacidad
    return p is not None and tiene_capacidad(_tipo(p), "vision")


def _configurado(db, org):
    from sqlalchemy import or_

    from app.models.ai_providers import AIProvider
    ident = ajustes.texto(db, "CONOCIMIENTO_VISION_PROVEEDOR_ID", org)
    if ident:
        return db.query(AIProvider).filter(
            AIProvider.id == ident, AIProvider.is_active.is_(True),
            or_(AIProvider.organization_id == org, AIProvider.organization_id.is_(None))).first()
    from app.services.ai_provider_service import get_default_provider
    try:
        return get_default_provider(db, is_superadmin=False, organization_id=org)
    except Exception:  # noqa: BLE001  sin proveedores: se mira el local
        logger.debug("vision: sin proveedor por defecto", exc_info=True)
        return None


def proveedor_de_vision(db, org, clasificacion: Optional[str]) -> tuple[Optional[object], Optional[str], bool, Optional[str]]:
    """`(proveedor, modelo, local, aviso)`. Sin proveedor permitido: `(None, None, False, aviso)`."""
    eleccion = proveedores.para_clasificacion(db, org, clasificacion, "vision")
    if not eleccion.permitido:
        return None, None, False, "sin_vision_local"
    elegido = _configurado(db, org)
    if _con_vision(elegido) and (not eleccion.por_encima or proveedores.es_local(db, org, elegido)):
        local = proveedores.es_local(db, org, elegido)
        modelo = ajustes.texto(db, "CONOCIMIENTO_VISION_MODELO", org) or (
            proveedores.modelo_local(elegido, "vision") if local else None)
        return elegido, modelo, local, None
    if eleccion.local:
        return eleccion.proveedor, eleccion.modelo, True, None
    local = proveedores.proveedor_local(db, org, "vision")
    if local is not None:
        return local, proveedores.modelo_local(local, "vision"), True, None
    return None, None, False, "sin_proveedor_de_vision"


# ── Imagen ───────────────────────────────────────────────────────────────────

def _pil(imagen: Imagen, lado: int):
    from PIL import Image
    pil = Image.open(io.BytesIO(imagen.datos))
    pil.load()
    if pil.mode not in ("RGB", "L"):
        pil = pil.convert("RGB")
    pil.thumbnail((lado, lado))
    return pil


def _jpeg(pil) -> str:
    salida = io.BytesIO()
    pil.convert("RGB").save(salida, format="JPEG", quality=85)
    return base64.b64encode(salida.getvalue()).decode("ascii")


def _instruccion(idioma: Optional[str]) -> str:
    from app.services.formato_regional import IDIOMA_DE_RESPALDO, instruccion_de_idioma
    return ("Describe esta imagen para un buscador de documentos de empresa: qué es (foto, esquema, plano, "
            "captura, gráfico…), qué se ve y el texto legible importante, en 2 a 5 frases. No identifiques a "
            "personas por su cara ni supongas nombres. " + instruccion_de_idioma(idioma or IDIOMA_DE_RESPALDO))


def describir(db, org, pil, proveedor, modelo: Optional[str], local: bool, idioma: Optional[str]) -> Optional[str]:
    """La descripción de la imagen, o `None` si el proveedor no responde. El tope de gasto se propaga."""
    from app.services.ai_provider_service import call_ai, es_aviso_de_ia
    salida = call_ai(
        db, [{"role": "user", "content": _instruccion(idioma), "adjuntos": [{"media": "image/jpeg", "datos": _jpeg(pil)}]}],
        module=ajustes.MODULO_IA, provider_id=proveedor.id, model=modelo or None,
        max_tokens=ajustes.entero(db, "CONOCIMIENTO_VISION_TOKENS_MAX", org, 50), organization_id=org,
        respaldo=False, temperature=0.0, skip_guardrails=True)
    if es_aviso_de_ia(salida) or not (salida or "").strip():
        return None
    return " ".join(salida.split())


# ── Fotogramas de vídeo ──────────────────────────────────────────────────────

def fotogramas(raw: bytes, nombre: str, cada: int, maximo: int) -> tuple[list[Imagen], Optional[str]]:
    """Un fotograma JPEG cada `cada` segundos (hasta `maximo`) con `ffmpeg`; sin él, aviso `fotogramas_sin_ffmpeg`."""
    binario = shutil.which("ffmpeg")
    if not binario:
        return [], "fotogramas_sin_ffmpeg"
    if maximo <= 0 or cada <= 0:
        return [], None
    extension = os.path.splitext(nombre or "")[1] or ".bin"
    with tempfile.TemporaryDirectory() as carpeta:
        origen = os.path.join(carpeta, f"medio{extension}")
        with open(origen, "wb") as f:
            f.write(raw)
        patron = os.path.join(carpeta, "f%05d.jpg")
        try:
            subprocess.run([binario, "-nostdin", "-loglevel", "error", "-i", origen, "-vf", f"fps=1/{int(cada)}",  # nosec B603
                            "-frames:v", str(int(maximo)), "-q:v", "4", patron],
                           check=True, capture_output=True, timeout=max(60, maximo * 10))
        except Exception:  # noqa: BLE001  vídeo raro, sin pista de vídeo o ffmpeg roto
            logger.info("vision: ffmpeg no pudo sacar fotogramas", exc_info=True)
            return [], "fotogramas_fallidos"
        salida = []
        for i, fichero in enumerate(sorted(x for x in os.listdir(carpeta) if x.startswith("f") and x.endswith(".jpg"))):
            with open(os.path.join(carpeta, fichero), "rb") as f:
                # fps=1/N toma el fotograma del centro de cada tramo de N segundos.
                salida.append(Imagen(f.read(), "image/jpeg", segundo=float(i * cada + cada / 2)))
        return salida, None


# ── Entrada ──────────────────────────────────────────────────────────────────

def _legibles(imagenes: list[Imagen], lado: int, a: Analisis) -> tuple[list, list[Imagen]]:
    pils, validas = [], []
    for img in imagenes:
        try:
            pils.append(_pil(img, lado))
            validas.append(img)
        except Exception:  # noqa: BLE001  imagen ilegible (formato raro): fuera, con aviso
            logger.info("vision: imagen ilegible", exc_info=True)
            if "imagen_ilegible" not in a.avisos:
                a.avisos.append("imagen_ilegible")
    return pils, validas


def _descripciones(db, org, pils: list, clasificacion: Optional[str], idioma: Optional[str],
                   a: Analisis) -> list[Optional[str]]:
    """Una descripción por imagen (o `None`) con el proveedor que permite D6; el tope de gasto para el resto."""
    from app.services.ai_provider_service.gasto import PresupuestoDeIAAgotado
    salida: list[Optional[str]] = [None] * len(pils)
    if not ajustes.booleano(db, "CONOCIMIENTO_VISION", org):
        return salida
    proveedor, modelo, local, aviso = proveedor_de_vision(db, org, clasificacion)
    if aviso:
        a.avisos.append(aviso)
    if proveedor is None:
        return salida
    a.proveedor, a.local = proveedores.nombre(proveedor), local
    for i, pil in enumerate(pils):
        try:
            salida[i] = describir(db, org, pil, proveedor, modelo, local, idioma)
        except PresupuestoDeIAAgotado:
            a.avisos.append("vision_tope_de_gasto")
            return salida
        except Exception:  # noqa: BLE001  una imagen que falla no tumba el resto
            logger.warning("vision: la descripción falló", exc_info=True)
    if any(d is None for d in salida):
        a.avisos.append("vision_fallida")
    return salida


def _repartir(a: Analisis, validas: list[Imagen], descripciones: list[Optional[str]], vectores_, titulo: str) -> None:
    """Con vector de imagen, la descripción va en el fragmento de la imagen (texto completo + vector de imagen); sin
    él, entra con el texto del documento (vectores de texto de siempre)."""
    for i, img in enumerate(validas):
        texto = f"{MARCA} {descripciones[i]}" if descripciones[i] else ""
        if vectores_ is not None:
            a.imagenes.append(ImagenIndexada(texto or f"{MARCA} {titulo}".strip(), img.pagina, img.segundo,
                                             vectores_[i]))
        elif texto:
            a.bloques.append(Bloque(texto, pagina=img.pagina, segundo_ini=img.segundo, segundo_fin=img.segundo))


def analizar(db, org, imagenes: list[Imagen], clasificacion: Optional[str], idioma: Optional[str],
             titulo: str = "") -> Analisis:
    """Descripción y vector de cada imagen (hasta el máximo de la empresa). Nunca lanza."""
    a = Analisis()
    if not imagenes:
        return a
    maximo = ajustes.entero(db, "CONOCIMIENTO_IMAGENES_MAX", org)
    if len(imagenes) > maximo:
        a.avisos.append("imagenes_truncadas")
    pils, validas = _legibles(imagenes[:maximo], ajustes.entero(db, "CONOCIMIENTO_VISION_LADO_MAX", org, 64), a)
    a.analizadas = len(validas)
    if not validas:
        return a
    descripciones = _descripciones(db, org, pils, clasificacion, idioma, a)
    a.descritas = sum(1 for d in descripciones if d)
    vectores_, firma = vectores.codificar_imagenes(db, org, pils)
    if vectores_ is None and vectores.vectores_de_imagen_activos(db, org):
        a.avisos.append("sin_modelo_de_imagen")
    for pil in pils:
        pil.close()
    _repartir(a, validas, descripciones, vectores_, titulo)
    a.firma_imagen = firma if vectores_ is not None else None
    return a
