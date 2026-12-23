"""Lo que ve el modelo para planificar una pregunta (docs/MOTOR_ANALITICO.md §11.2).

Determinista (mismo catálogo ⇒ mismo texto, bueno para la caché de prompts del proveedor) y
recortado a lo que la persona PUEDE consultar:

- **Métricas certificadas** (nombre, para qué sirve, dimensiones y grano; nunca la
  expresión): `metricas.compilador.catalogo_para_prompt`, solo las pertinentes hasta
  `ANALITICA_METRICAS_AL_MODELO` (`pregunta.pertinencia`, PENDIENTE 157).
- **Esquema** (solo si la empresa permite SQL libre, D3): las vistas `ana_v_*` activas dentro
  del alcance y SOLO sus columnas visibles para esta persona (la política decide: sin
  columnas `personal`/`salarial` si no tiene la capacidad, sin ocultas), con tipo,
  etiqueta, unidad, códigos (`value_map`) y sinónimos.
- **Glosario** de la empresa, **ejemplos validados** parecidos y la **memoria** de la
  conversación.

Ningún dato de filas entra aquí.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.services.analitica.ajustes import Limites, cargar, texto, volcar
from app.models.analitica import AnaliticaColumna, AnaliticaEntidad, AnaliticaGlosario, AnaliticaMetrica
from app.services.analitica.ajustes import limites
from app.services.analitica.catalogo.repositorio import esquema_de
from app.services.analitica.gobierno.alcance import alcance_de, capacidades
from app.services.analitica.mejora import ejemplos
from app.services.analitica.metricas.compilador import catalogo_para_prompt
from app.services.analitica.pregunta import conversaciones, pertinencia
from app.services.analitica.sql.politica import contexto_de


@dataclass
class Contexto:
    org: str
    idioma: str
    caps: set
    alcance: Any                 # sql.politica.Alcance
    limites: Limites
    esquema: Any                 # catalogo.esquema.Esquema
    politica: Any                # sql.politica.ContextoPolitica
    metricas: list               # AnaliticaMetrica certificadas
    texto_metricas: str = ""
    texto_esquema: str = ""
    texto_glosario: str = ""
    ejemplos: list = field(default_factory=list)
    memoria: list = field(default_factory=list)

    def metrica(self, clave: str):
        return next((m for m in self.metricas if m.clave == clave), None)


def _metricas_certificadas(db: Session, org: str) -> list:
    return (db.query(AnaliticaMetrica)
            .filter(AnaliticaMetrica.organization_id == org, AnaliticaMetrica.estado == "certificada")
            .order_by(AnaliticaMetrica.clave).all())


def _linea_de_columna(c, idioma: str) -> str:
    """Una columna visible: nombre y tipo, etiqueta, unidad, códigos (`value_map`) y sinónimos."""
    partes = [f"- {c.columna} ({c.tipo})"]
    etiqueta = texto(c.etiqueta_i18n, idioma)
    if etiqueta and etiqueta.lower() != c.columna.lower():
        partes.append(f"«{etiqueta}»")
    if c.unidad:
        partes.append(f"unidad {c.unidad}")
    mapa = cargar(c.value_map, {}) or {}
    if mapa:
        partes.append("códigos " + volcar(dict(list(mapa.items())[:15])))
    sinonimos = cargar(c.sinonimos, []) or []
    if sinonimos:
        partes.append("también «" + "», «".join(map(str, sinonimos[:8])) + "»")
    return " ".join(partes)


def _lineas_de_vista(vista: str, permitida, e, columnas: dict, idioma: str) -> list[str]:
    """Cabecera, descripción y columnas visibles de una vista."""
    cab = f"### {vista} — {texto(e.etiqueta_i18n, idioma) or e.clave}"
    if e.columna_fecha:
        cab += f" (fecha principal: {e.columna_fecha})"
    lineas = [cab]
    descripcion = texto(e.descripcion_i18n, idioma)
    if descripcion:
        lineas.append(descripcion)
    for nombre in permitida.columnas_visibles:
        c = columnas.get(e.id, {}).get(nombre.lower())
        lineas.append(f"- {nombre}" if c is None else _linea_de_columna(c, idioma))
    return lineas


def texto_del_esquema(db: Session, org: str, politica, idioma: str) -> str:
    entidades = {e.clave: e for e in db.query(AnaliticaEntidad).filter(AnaliticaEntidad.organization_id == org)}
    columnas: dict[str, dict] = {}
    for c in db.query(AnaliticaColumna).filter(AnaliticaColumna.organization_id == org):
        columnas.setdefault(c.entidad_id, {})[c.columna.lower()] = c
    lineas = ["## Vistas que puedes consultar con SQL (PostgreSQL, solo lectura; usa SOLO estas vistas y columnas)"]
    for vista in sorted(politica.vistas):
        permitida = politica.vistas[vista]
        e = entidades.get(permitida.entidad)
        if e is not None:
            lineas += _lineas_de_vista(vista, permitida, e, columnas, idioma)
    if len(lineas) == 1:
        return ""
    return "\n".join(lineas)


def _glosario(db: Session, org: str) -> list:
    return (db.query(AnaliticaGlosario).filter(AnaliticaGlosario.organization_id == org)
            .order_by(AnaliticaGlosario.termino).limit(200).all())


def texto_del_glosario(db: Session, org: str, idioma: str, filas: Optional[list] = None) -> str:
    filas = _glosario(db, org) if filas is None else filas
    if not filas:
        return ""
    lineas = ["## Glosario de la empresa"]
    for g in filas:
        alias = cargar(g.alias, []) or []
        extra = f" (también: {', '.join(map(str, alias[:6]))})" if alias else ""
        destino = f" → métrica `{g.metrica_clave}`" if g.metrica_clave else ""
        lineas.append(f"- {g.termino}{extra}: {texto(g.definicion_i18n, idioma)}{destino}")
    return "\n".join(lineas)


def construir(db: Session, usuario, org: str, idioma: str, pregunta: str, conversacion_id: Optional[str],
              memoria_turnos: int) -> Contexto:

    caps = capacidades(db, usuario)
    lim = limites(db, org)
    alcance = alcance_de(db, usuario, caps)
    esquema = esquema_de(db, org)
    politica = contexto_de(esquema, org, caps, alcance, lim.filas_max)
    # PENDIENTE 102: con las de serie certificadas, el modelo no debe ver (ni elegir) las que exigen una
    # capacidad que quien pregunta no tiene (salariales, personales, auditorías): misma regla que `listar`.
    metricas = [m for m in _metricas_certificadas(db, org)
                if not m.capacidad_requerida or m.capacidad_requerida in caps] if "analitica.metricas" in caps else []
    ctx = Contexto(org=org, idioma=idioma, caps=caps, alcance=alcance, limites=lim, esquema=esquema,
                   politica=politica, metricas=metricas)
    if lim.sql_libre and "analitica.preguntar" in caps:
        ctx.texto_esquema = texto_del_esquema(db, org, politica, idioma)
    glosario = _glosario(db, org)
    ctx.texto_glosario = texto_del_glosario(db, org, idioma, glosario)
    ctx.ejemplos = ejemplos.parecidos(db, org, pregunta)
    ctx.memoria = conversaciones.memoria(db, org, conversacion_id, memoria_turnos)
    ctx.texto_metricas = _texto_de_metricas(db, ctx, pregunta, glosario) if metricas else ""
    return ctx


def _texto_de_metricas(db: Session, ctx: Contexto, pregunta: str, glosario: list) -> str:
    """PENDIENTE 157: solo las pertinentes, hasta `ANALITICA_METRICAS_AL_MODELO` (0 = todas)."""
    # import tardío: los tests sustituyen `ajuste`
    from app.services.analitica.ajustes import ajuste
    tope = max(0, int(ajuste(db, "ANALITICA_METRICAS_AL_MODELO", ctx.org) or 0))
    claves = {m.clave for m in ctx.metricas}
    obligadas = {t.get("metrica") for t in ctx.memoria if t.get("metrica")}
    obligadas |= pertinencia.obligadas_del_glosario(glosario, pregunta)
    for e in ctx.ejemplos:  # el plan validado nombra su métrica por la clave
        plan = e.plan if isinstance(e.plan, str) else volcar(e.plan) or ""
        obligadas |= {c for c in claves if c and f'"{c}"' in plan}
    # La memoria entra en el parecido: «¿y por cliente?» sigue hablando de lo de antes.
    contexto_de_pregunta = " ".join([pregunta, *(t.get("pregunta") or "" for t in ctx.memoria)])
    elegidas = pertinencia.elegir(ctx.metricas, contexto_de_pregunta, tope, obligadas & claves)
    texto_cat = catalogo_para_prompt(elegidas, ctx.idioma)
    if len(elegidas) < len(ctx.metricas):
        texto_cat += (f"\n(Se muestran las {len(elegidas)} más pertinentes de {len(ctx.metricas)}; si ninguna "
                      "encaja, usa SQL si está permitido o pide aclaración.)")
    return texto_cat
