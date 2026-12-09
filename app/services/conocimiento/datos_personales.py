"""Datos personales ANTES de indexar (PENDIENTE 50, 09-12-2026; docs/DOCUMENTOS.md §29.4).

Reutiliza el detector único de la plataforma (`ai_governance.detect_pii` / `redact_pii`, el mismo de los
guardarraíles de IA); aquí solo se decide qué hacer con lo que encuentra en el texto que va al índice (y en las
descripciones de la visión), según `CONOCIMIENTO_DATOS_PERSONALES` por empresa:

- `no`: no se mira.
- `detectar` (defecto): se cuentan por tipo (`conocimiento_indexados.analisis.datos_personales`, nunca los valores)
  y, si hay alguno, las llamadas de IA del indexado (vectores externos, visión) se tratan con la clasificación
  `CONOCIMIENTO_DATOS_PERSONALES_CLASIFICACION` (defecto «confidencial»): por encima del tope solo van a un
  proveedor LOCAL (D6, `proveedores.para_clasificacion`). El documento original no cambia.
- `enmascarar`: además, el texto indexado lleva la marca del tipo en lugar del valor («[EMAIL]»): ni la búsqueda,
  ni las citas, ni los vectores llevan el dato. El documento original no cambia (se abre con sus permisos).

Tipos que cuentan: `CONOCIMIENTO_DATOS_PERSONALES_TIPOS` (CSV de las etiquetas del detector). Por defecto sin
`full_name_hint` ni `ip_address`: son heurísticos y en documentos de empresa dan falsos positivos (títulos con tres
palabras en mayúscula, versiones con puntos), lo que subiría casi todo a confidencial.
"""
from __future__ import annotations

from typing import Iterable, Optional

from app.services.conocimiento import ajustes

MODOS = ("no", "detectar", "enmascarar")


def modo(db, org) -> str:
    valor = ajustes.texto(db, "CONOCIMIENTO_DATOS_PERSONALES", org).lower()
    return valor if valor in MODOS else "detectar"


def tipos(db, org) -> set[str]:
    return {t.strip() for t in ajustes.texto(db, "CONOCIMIENTO_DATOS_PERSONALES_TIPOS", org).split(",") if t.strip()}


def revisar(db, org, bloques: Iterable, conteo: Optional[dict] = None, *, _modo: Optional[str] = None,
            _tipos: Optional[set] = None) -> dict[str, int]:
    """Cuenta los datos personales de los bloques (y los enmascara en ellos con `enmascarar`). Devuelve el conteo
    acumulado por tipo (`conteo` se amplía si se pasa)."""
    from app.services.ai_governance import detect_pii, redact_pii
    conteo = conteo if conteo is not None else {}
    m = _modo or modo(db, org)
    if m == "no":
        return conteo
    elegidos = _tipos if _tipos is not None else tipos(db, org)
    for b in bloques:
        texto = getattr(b, "texto", None) or ""
        if not texto:
            continue
        hallados = [h for h in detect_pii(texto) if not elegidos or h.entity_type in elegidos]
        if not hallados:
            continue
        for h in hallados:
            conteo[h.entity_type] = conteo.get(h.entity_type, 0) + 1
        if m == "enmascarar":
            b.texto, _ = redact_pii(texto, entity_types=sorted({h.entity_type for h in hallados}))
    return conteo


def clasificacion_de_envio(db, org, clasificacion: Optional[str], conteo: dict) -> Optional[str]:
    """La clasificación con la que se tratan las llamadas de IA del indexado: la de la fuente o, con datos
    personales detectados y sin enmascarar, la más alta de esa y la del ajuste."""
    if not conteo or modo(db, org) != "detectar":
        return clasificacion
    from app.services.documentos.comun import CLASIFICACIONES, maxima
    minima = ajustes.texto(db, "CONOCIMIENTO_DATOS_PERSONALES_CLASIFICACION", org).lower()
    if minima not in CLASIFICACIONES:
        return clasificacion
    return maxima([c for c in (clasificacion, minima) if c])
