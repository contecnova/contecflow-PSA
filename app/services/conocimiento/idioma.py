"""Idioma de un fragmento y su configuración de texto completo (F5, docs/DOCUMENTOS.md §27.4).

Hasta F4 el texto completo era `to_tsvector('simple', …)`: sin raíces («contratos» no encontraba
«contrato»). Desde F5 cada fragmento guarda su idioma y, en PostgreSQL, una segunda columna
`tsv_idioma` con la configuración de ese idioma (`spanish`, `english`, …). La búsqueda une las dos
(`simple` OR idioma): nada de lo que antes se encontraba deja de encontrarse.

- **Detección** (`detectar`): palabras vacías por idioma, sin dependencias. Si no hay señal clara, el
  idioma de la empresa (`organizations.locale`). Chino/japonés/coreano por sus caracteres (sin
  raíces en PostgreSQL: `simple`).
- **Configuración por idioma** (`configuracion`): `CONOCIMIENTO_TEXTO_POR_IDIOMA` (por empresa,
  `es:spanish,en:english,…`). Solo se aceptan nombres de configuración con letras (se pasan como
  parámetro y se convierten a `regconfig` en la base: nada se concatena en el SQL).
"""
from __future__ import annotations
import logging

import re
from typing import Optional

_PALABRA = re.compile(r"[^\W\d_]+", re.UNICODE)
_CJK = re.compile(r"[぀-ヿ㐀-鿿가-힯]")

#: Palabras vacías frecuentes por idioma (las que más distinguen; basta para decidir).
VACIAS: dict[str, frozenset] = {
    "es": frozenset("el la los las de del que y en un una por con para es se no al lo como más pero sus su este esta "
                    "están son entre cuando muy sin sobre también hasta hay donde quien desde todo nos durante".split()),
    "en": frozenset("the of and to in is that for it with as was on be by this are or from at an which have not "
                    "but they his her has had were their will would there what when been can".split()),
    "pt": frozenset("o a os as de do da dos das que e em um uma para com não por mais como mas foi ao ele das "
                    "tem à seu sua ou ser quando muito nos já está também só pelo pela até isso".split()),
    "fr": frozenset("le la les de des du et en un une que qui est pour dans pas par sur au avec ce il elle ne se "
                    "plus sont ou mais nous vous leur aux été être cette ces".split()),
    "de": frozenset("der die das und in zu den von mit sich des auf für ist im dem nicht ein eine als auch es an "
                    "werden aus er hat dass sie nach wird bei einer um am sind noch wie".split()),
    "it": frozenset("il lo la i gli le di del della che e in un una per con non è sono da al nel si come ma più "
                    "anche dei delle alla questo questa ha essere".split()),
}

POR_DEFECTO_TEXTO = "es:spanish,en:english,pt:portuguese,fr:french,de:german,it:italian"
_NOMBRE_VALIDO = re.compile(r"^[a-z_]{2,40}$")


def corto(idioma: Optional[str]) -> Optional[str]:
    """`es-ES` → `es`."""
    if not idioma:
        return None
    return str(idioma).strip().lower().replace("_", "-").split("-")[0][:10] or None


def detectar(texto: str, por_defecto: Optional[str] = None, *, minimo: int = 3) -> Optional[str]:
    """Idioma más probable de `texto` (código corto) o `por_defecto` si no hay señal."""
    muestra = (texto or "")[:6000]
    if not muestra.strip():
        return corto(por_defecto)
    cjk = len(_CJK.findall(muestra))
    palabras = [p.lower() for p in _PALABRA.findall(muestra)]
    if cjk and cjk >= max(10, len(palabras)):
        if re.search(r"[぀-ヿ]", muestra):
            return "ja"
        if re.search(r"[가-힯]", muestra):
            return "ko"
        return "zh"
    cuentas = {idioma: sum(1 for p in palabras if p in vacias) for idioma, vacias in VACIAS.items()}
    mejor, n = max(cuentas.items(), key=lambda kv: kv[1]) if cuentas else (None, 0)
    if not mejor or n < minimo:
        return corto(por_defecto)
    segundo = sorted(cuentas.values(), reverse=True)[1] if len(cuentas) > 1 else 0
    if segundo and n < segundo * 1.2:            # empate: no se arriesga
        return corto(por_defecto)
    return mejor


def mapa_de_configuraciones(valor: Optional[str]) -> dict[str, str]:
    """`es:spanish,en:english` → `{"es": "spanish", "en": "english"}` (solo nombres válidos)."""
    salida: dict[str, str] = {}
    for par in (valor or POR_DEFECTO_TEXTO).split(","):
        idioma, _, cfg = par.partition(":")
        idioma, cfg = corto(idioma), cfg.strip().lower()
        if idioma and _NOMBRE_VALIDO.match(cfg):
            salida[idioma] = cfg
    return salida


def configuracion(db, org: Optional[str], idioma: Optional[str]) -> Optional[str]:
    """La configuración de texto completo del idioma en la empresa, o `None` (se usa solo `simple`)."""
    from app.services.conocimiento import ajustes
    return mapa_de_configuraciones(ajustes.texto(db, "CONOCIMIENTO_TEXTO_POR_IDIOMA", org)).get(corto(idioma) or "")


def de_la_empresa(db, org: Optional[str]) -> Optional[str]:
    """Idioma por defecto de la empresa (`organizations.locale`)."""
    if not org:
        return None
    try:
        from app.db.session import sin_filtro_de_tenant
        from app.models.mfa import Organization
        with sin_filtro_de_tenant(db):
            fila = db.query(Organization.locale).filter(Organization.id == org).first()
        return corto(fila[0]) if fila and fila[0] else None
    except Exception:  # noqa: BLE001  sin tabla o sin columna: sin idioma por defecto
        logging.getLogger(__name__).warning("de_la_empresa: excepcion ignorada", exc_info=True)
        return None
