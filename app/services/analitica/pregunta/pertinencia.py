"""Qué métricas certificadas ve el modelo en cada pregunta (PENDIENTE 157).

Con las 287 de serie certificadas, mandar el catálogo entero son ~41 000 caracteres por pregunta:
más coste, más latencia y peor elección (el modelo se pierde). Se mandan como mucho
`ANALITICA_METRICAS_AL_MODELO` (ajuste por empresa; 0 = todas), las más pertinentes:

1. **Obligadas**: las que ya salen en la conversación (preguntas de seguimiento), las que el
   glosario de la empresa asocia a un término de la pregunta y las de los ejemplos validados
   parecidos. Van siempre, aunque superen el tope.
2. **Por parecido**: fichas de la pregunta (sin acentos, raíz de 5 letras; bigramas en chino)
   contra clave, nombre en todos los idiomas, descripción y dimensiones de cada métrica.
3. Si nada se parece, las primeras por clave (orden estable: misma pregunta, mismo prompt).

Solo se acota lo que se MANDA: la validación de la métrica elegida (`Contexto.metrica`) sigue
mirando todas las que la persona puede ver, así que nada que antes funcionara deja de hacerlo.
Todo en memoria, sin consultas.
"""
from __future__ import annotations

import re
from typing import Iterable

from app.services.analitica.ajustes import cargar
from app.services.analitica.mejora.ejemplos import _VACIAS, normalizar

#: Letras de la raíz con que se comparan las palabras (factura/facturas/facturación).
RAIZ = 5
_CJK = re.compile(r"[^一-鿿]")
#: Palabras que no distinguen una métrica de otra (además de las vacías de los ejemplos).
_SIN_PESO = _VACIAS | frozenset("""
per each every all cada todo todos todas total este esta ano anos year years mes meses month months
dia dias day days semana week ultimo ultima last hemos tenemos have has
""".split())


def fichas(texto: str) -> set[str]:
    """Raíces de palabra (≥3 letras) y bigramas CJK de un texto, sin acentos ni mayúsculas."""
    base = normalizar(texto)
    # Las palabras con letras CJK no van como raíz (no hay espacios entre palabras): solo sus bigramas, debajo.
    salida = {p[:RAIZ] for p in base.replace("_", " ").split()
              if len(p) >= 3 and p not in _SIN_PESO and _CJK.sub("", p) == ""}
    cjk = _CJK.sub("", base)
    salida |= {cjk[i:i + 2] for i in range(len(cjk) - 1)}
    return salida


def _textos_i18n(valor) -> list[str]:
    datos = cargar(valor, {}) if not isinstance(valor, dict) else valor
    if isinstance(datos, dict):
        return [str(v) for v in datos.values() if v]
    return [str(datos)] if datos else []


def fichas_de_metrica(m) -> set[str]:
    partes = [m.clave or "", *_textos_i18n(m.etiqueta_i18n), *_textos_i18n(m.descripcion_i18n),
              " ".join(map(str, cargar(m.dimensiones, []) or []))]
    return fichas(" ".join(partes))


def obligadas_del_glosario(glosario: Iterable, pregunta: str) -> set[str]:
    """Claves de métrica de los términos del glosario que aparecen en la pregunta."""
    f_preg = fichas(pregunta)
    claves = set()
    for g in glosario:
        if not g.metrica_clave:
            continue
        for termino in [g.termino, *map(str, cargar(g.alias, []) or [])]:
            f_term = fichas(termino or "")
            if f_term and f_term <= f_preg:
                claves.add(g.metrica_clave)
                break
    return claves


def elegir(metricas: list, pregunta: str, tope: int, obligadas: set[str] | None = None) -> list:
    """Las métricas que se mandan al modelo: obligadas + las más parecidas, hasta `tope` (0 = todas)."""
    if tope <= 0 or len(metricas) <= tope:
        return list(metricas)
    obligadas = obligadas or set()
    f_preg = fichas(pregunta)
    puntuadas = []
    for m in metricas:
        comunes = len(f_preg & fichas_de_metrica(m)) if f_preg else 0
        puntuadas.append((m.clave in obligadas, comunes, m))
    # Obligadas primero; luego más fichas en común; empate por clave (estable).
    puntuadas.sort(key=lambda x: (not x[0], -x[1], x[2].clave or ""))
    n_obligadas = sum(1 for o, _, _ in puntuadas if o)
    return [m for _, _, m in puntuadas[:max(tope, n_obligadas)]]
