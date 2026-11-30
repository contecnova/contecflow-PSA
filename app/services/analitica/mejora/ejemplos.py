"""Banco de ejemplos validados (`analitica_ejemplos`, docs/MOTOR_ANALITICO.md §11.7).

Un ejemplo es una pregunta con su plan aprobado (una `MetricQuery` o un SQL) que alguien
con `analitica.catalogo` ha validado, corregido o certificado. Sirve de dos maneras:

1. **Reutilizar**: si la pregunta normalizada coincide con la de un ejemplo activo, se usa
   su plan tal cual, sin pedir plan al modelo (más barato y con la decisión de la casa). Un
   ejemplo con SQL solo se reutiliza si la empresa permite el SQL libre (D3); igualmente
   pasa por la política.
2. **Guiar**: los más parecidos (solapamiento de palabras) van al prompt como ejemplos.

Los ejemplos migrados del banco anterior entran inactivos (su SQL era del OLAP viejo).
"""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.orm import Session

from app.models.analitica import AnaliticaEjemplo
from app.services.analitica.ajustes import cargar, volcar

#: Palabras vacías (es/en) que no cuentan para el parecido. El chino se compara por caracteres.
_VACIAS = frozenset("""
el la los las un una unos unas de del al a en por para con sin y o que cual cuales cuanto cuanta cuantos
cuantas como es son fue ha han me mi mis nos se lo le les su sus este esta estos estas ese esa the a an of
to in on for by with and or what which how many much is are was were do does did my our me us it its this
that these those
""".split())


def normalizar(texto: str) -> str:
    """Minúsculas, sin acentos ni signos, espacios simples (clave de búsqueda, máx. 500)."""
    base = unicodedata.normalize("NFKD", texto or "")
    base = "".join(c for c in base if not unicodedata.combining(c)).lower()
    base = re.sub(r"[^\w\s]", " ", base)
    return re.sub(r"\s+", " ", base).strip()[:500]


def _fichas(texto_norm: str) -> set[str]:
    palabras = {p for p in texto_norm.split() if p not in _VACIAS and len(p) > 1}
    # Chino (y otros sin espacios): bigramas de caracteres.
    cjk = re.sub(r"[^一-鿿]", "", texto_norm)
    palabras |= {cjk[i:i + 2] for i in range(len(cjk) - 1)}
    return palabras


def parecido(a: str, b: str) -> float:
    fa, fb = _fichas(normalizar(a)), _fichas(normalizar(b))
    if not fa or not fb:
        return 0.0
    return len(fa & fb) / len(fa | fb)


def serializar(e: AnaliticaEjemplo) -> dict:
    return {"id": e.id, "pregunta": e.pregunta, "plan": cargar(e.plan, None), "sql": e.sql, "tipo": e.tipo,
            "activa": bool(e.activa), "origen": e.origen, "usos": e.usos or 0}


def exacto(db: Session, org: str, pregunta: str) -> Optional[AnaliticaEjemplo]:
    clave = normalizar(pregunta)
    if not clave:
        return None
    return (db.query(AnaliticaEjemplo)
            .filter(AnaliticaEjemplo.organization_id == org, AnaliticaEjemplo.activa.is_(True),
                    AnaliticaEjemplo.pregunta_norm == clave)
            .order_by(AnaliticaEjemplo.created_at.desc()).first())


def parecidos(db: Session, org: str, pregunta: str, n: int = 3, minimo: float = 0.3) -> list[AnaliticaEjemplo]:
    """Los `n` ejemplos activos más parecidos (como mucho 500 candidatos, los más recientes)."""
    candidatos = (db.query(AnaliticaEjemplo)
                  .filter(AnaliticaEjemplo.organization_id == org, AnaliticaEjemplo.activa.is_(True))
                  .order_by(AnaliticaEjemplo.created_at.desc()).limit(500).all())
    puntuados = sorted(((parecido(pregunta, e.pregunta), e) for e in candidatos), key=lambda x: -x[0])
    return [e for p, e in puntuados if p >= minimo][:max(0, n)]


def apuntar_uso(e: AnaliticaEjemplo) -> None:
    e.usos = (e.usos or 0) + 1
    e.ultimo_uso_en = datetime.now(timezone.utc)


def guardar_desde_pregunta(db: Session, usuario, org: str, pregunta_id: str, *, tipo: str = "validada",
                           plan: Optional[dict] = None, sql: Optional[str] = None) -> dict:
    """Promociona una pregunta respondida a ejemplo (validada) o guarda su corrección.

    Lo hace quien tiene `analitica.catalogo` (lo exige la API). Una corrección trae su plan o
    su SQL; si no, se copia el de la pregunta. Auditado (`analitica.ejemplo`).
    """
    from app.core.codigos_de_error import error
    from app.models.analitica import AnaliticaPregunta
    from app.services.audit import audit_log
    if tipo not in ("validada", "correccion", "certificada"):
        raise error(422, "analitica_campo_no_valido", campo="tipo")
    p = db.query(AnaliticaPregunta).filter(AnaliticaPregunta.organization_id == org,
                                           AnaliticaPregunta.id == pregunta_id).first()
    if p is None:
        raise error(404, "analitica_pregunta_no_encontrada")
    plan_de_pregunta = cargar(p.plan, {}) or {}
    # El plan de la fila final de una pregunta (flujo.py): `consulta` (MetricQuery) o
    # `sql_modelo` (el SQL del modelo ANTES de la reescritura: el ejemplo no lleva la empresa).
    plan_final = plan if plan is not None else (None if sql is not None else plan_de_pregunta.get("consulta"))
    sql_final = sql if sql is not None else (None if plan_final else plan_de_pregunta.get("sql_modelo"))
    if not plan_final and not sql_final:
        raise error(422, "analitica_ejemplo_sin_plan")
    if plan_final:
        from app.services.analitica.metricas.modelo import MetricQuery
        plan_final = MetricQuery.model_validate(plan_final).model_dump()
    texto = plan_de_pregunta.get("pregunta_original") or p.pregunta
    e = AnaliticaEjemplo(organization_id=org, pregunta=texto[:4000], pregunta_norm=normalizar(texto),
                         plan=volcar(plan_final) if plan_final else None, sql=sql_final, tipo=tipo,
                         validada_por=usuario.id, activa=True, origen="motor")
    db.add(e)
    db.flush()
    audit_log(db, usuario, "CREATE", "analitica_ejemplos", e.id, tipo,
              metadata={"evento": "analitica.ejemplo", "pregunta_id": p.id, "tipo": tipo,
                        "con_sql": bool(sql_final), "metrica": (plan_final or {}).get("metric")})
    db.commit()
    return serializar(e)


# ── Lista y retirada de ejemplos (30-11-2026, docs/MOTOR_ANALITICO.md §11.7 y §17.1) ──

#: Tipos y orígenes que acepta el filtro de la lista.
TIPOS = ("validada", "correccion", "certificada")
ORIGENES = ("motor", "ask_data")


def serializar_en_lista(e: AnaliticaEjemplo, nombres: dict[str, str]) -> dict:
    """Lo de `serializar` y quién lo validó, cuándo nació y cuándo se usó por última vez."""
    return {**serializar(e), "validada_por": e.validada_por,
            "validada_por_nombre": nombres.get(e.validada_por or "", None),
            "creado_en": e.created_at.isoformat() if e.created_at else None,
            "ultimo_uso_en": e.ultimo_uso_en.isoformat() if e.ultimo_uso_en else None}


def listar(db: Session, org: str, *, activa: Optional[bool] = None, tipo: Optional[str] = None,
           origen: Optional[str] = None, texto: Optional[str] = None, page: int = 1, page_size: int = 30) -> dict:
    """Los ejemplos de la empresa, del más reciente al más antiguo, con filtros y paginación.

    `texto` busca en la pregunta normalizada (sin acentos ni signos), igual que la reutilización.
    """
    from app.core.codigos_de_error import error
    from app.models.user import User
    if tipo is not None and tipo not in TIPOS:
        raise error(422, "analitica_campo_no_valido", campo="tipo")
    if origen is not None and origen not in ORIGENES:
        raise error(422, "analitica_campo_no_valido", campo="origen")
    q = db.query(AnaliticaEjemplo).filter(AnaliticaEjemplo.organization_id == org)
    if activa is not None:
        q = q.filter(AnaliticaEjemplo.activa.is_(activa))
    if tipo:
        q = q.filter(AnaliticaEjemplo.tipo == tipo)
    if origen:
        q = q.filter(AnaliticaEjemplo.origen == origen)
    clave = normalizar(texto or "")
    if clave:
        # `normalizar` ya quita signos: solo queda escapar el `_` (comodín de LIKE).
        patron = "%" + clave.replace("_", "!_") + "%"
        q = q.filter(AnaliticaEjemplo.pregunta_norm.like(patron, escape="!"))
    total = q.count()
    filas = (q.order_by(AnaliticaEjemplo.created_at.desc(), AnaliticaEjemplo.id)
             .offset((page - 1) * page_size).limit(page_size).all())
    ids = {e.validada_por for e in filas if e.validada_por}
    nombres: dict[str, str] = {}
    if ids:
        for u in db.query(User).filter(User.id.in_(ids), User.organization_id == org).all():
            nombres[u.id] = u.full_name or u.email or u.id
    return {"items": [serializar_en_lista(e, nombres) for e in filas], "total": total, "page": page,
            "page_size": page_size}


def activar(db: Session, usuario, org: str, ejemplo_id: str, activa: bool) -> dict:
    """Retira (desactiva) o vuelve a activar un ejemplo. Un ejemplo retirado ni se reutiliza ni guía.

    No se borra: queda para la auditoría y para reactivarlo. Un ejemplo migrado del banco anterior
    (`origen = ask_data`) con SQL del OLAP viejo no se puede activar (su SQL no pasa por el
    catálogo actual): se rehace guardando la pregunta otra vez como ejemplo. Auditado
    (`analitica.ejemplo.activar` / `analitica.ejemplo.retirar`, con antes y después).
    """
    from app.core.codigos_de_error import error
    from app.services.audit import audit_log
    e = db.query(AnaliticaEjemplo).filter(AnaliticaEjemplo.organization_id == org,
                                          AnaliticaEjemplo.id == ejemplo_id).first()
    if e is None:
        raise error(404, "analitica_ejemplo_no_encontrado")
    if activa and e.origen == "ask_data" and not e.plan:
        raise error(409, "analitica_ejemplo_migrado_no_activable")
    antes = bool(e.activa)
    if antes != activa:
        e.activa = activa
        db.flush()
        audit_log(db, usuario, "UPDATE", "analitica_ejemplos", e.id, (e.pregunta or "")[:200],
                  old_values={"activa": antes}, new_values={"activa": activa},
                  metadata={"evento": "analitica.ejemplo.activar" if activa else "analitica.ejemplo.retirar",
                            "tipo": e.tipo, "origen": e.origen})
        db.commit()
    return serializar(e)
