"""Salud del índice (adaptado de la salud de vectores del origen, propuesta §3): un índice sin vigilancia
se degrada en silencio.

- `estado(db, org)`: lo que ve Configuración → Documentos (F3) y `GET /conocimiento/estado`:
  fuentes por estado, fragmentos, con vector, retenidos por bloqueo legal, si hay texto completo y
  pgvector, la firma de vectores actual y los fallidos con su error.
- `revisar(db, org)` (tarea diaria `conocimiento-salud`): fuentes «indexadas» sin fragmentos →
  pendientes; fragmentos huérfanos (su fuente ya no existe) → fuera; vectores de otra firma (se
  cambió de modelo o de proveedor) → la fuente a pendiente para reindexar por lotes.
"""
from __future__ import annotations

from sqlalchemy import func

from app.services.conocimiento import fuentes, indice, vectores, vectores_pg


def estado(db, org: str) -> dict:
    from app.models.conocimiento import ConocimientoFragmento as F, ConocimientoIndexado as E
    por_estado = {e: 0 for e in indice.ESTADOS}
    for e, n in db.query(E.estado, func.count(E.id)).filter(E.organization_id == org).group_by(E.estado):
        por_estado[e] = int(n)
    vigentes = db.query(func.count(F.id)).filter(F.organization_id == org, F.retirado_en.is_(None)).scalar() or 0
    con_vector = db.query(func.count(F.id)).filter(F.organization_id == org, F.retirado_en.is_(None),
                                                   F.embedding.isnot(None)).scalar() or 0
    retenidos = db.query(func.count(F.id)).filter(F.organization_id == org, F.retirado_en.isnot(None)).scalar() or 0
    sin_indexar = sum(len(a.pendientes(db, org, 10_000)) for a in fuentes.adaptadores().values())
    fallidos = (db.query(E).filter(E.organization_id == org, E.estado == "fallido")
                .order_by(E.updated_at.desc()).limit(20).all())
    return {
        "fuentes": por_estado, "sin_indexar": sin_indexar, "fragmentos": int(vigentes),
        "con_vector": int(con_vector), "retenidos_por_bloqueo": int(retenidos),
        "texto_completo": vectores_pg.hay_texto_completo(db), "pgvector": vectores_pg.hay_pgvector(db),
        "vectores": {"proveedor": vectores.proveedor_configurado(db, org), "firma": vectores.firma(db, org)},
        "fallidos": [{"fuente": e.fuente, "fuente_id": e.fuente_id, "intentos": e.intentos, "error": e.error}
                     for e in fallidos],
    }


def revisar(db, org: str) -> dict:
    from app.models.conocimiento import ConocimientoFragmento as F, ConocimientoIndexado as E
    informe = {"sin_fragmentos": 0, "huerfanos": 0, "otra_firma": 0}
    for e in db.query(E).filter(E.organization_id == org, E.estado == "indexado", E.fragmentos > 0).all():
        hay = db.query(F.id).filter(F.organization_id == org, F.fuente == e.fuente, F.fuente_id == e.fuente_id,
                                    F.retirado_en.is_(None)).first()
        if hay is None:
            e.estado, e.intentos = "pendiente", 0
            informe["sin_fragmentos"] += 1
    for fuente, adaptador in fuentes.adaptadores().items():
        existentes = set(adaptador.todos(db, org))
        indexadas = {i for (i,) in db.query(F.fuente_id).filter(F.organization_id == org, F.fuente == fuente,
                                                                F.retirado_en.is_(None)).distinct()}
        for fuente_id in indexadas - existentes:
            origen = adaptador.cargar(db, org, fuente_id)
            if origen is None:   # ni en la papelera: ya no existe
                indice.retirar(db, org, fuente, fuente_id)
                informe["huerfanos"] += 1
    # Valen la firma actual y la local de ahora (lo clasificado por encima del tope se codifica en
    # local aunque la empresa use un proveedor, D6). Cualquier otra es de un modelo anterior.
    validas = [f for f in {vectores.firma(db, org), vectores.firma_local()} if f]
    if validas:
        otras = (db.query(F.fuente, F.fuente_id).filter(F.organization_id == org, F.retirado_en.is_(None),
                                                        F.modelo_vector.isnot(None),
                                                        F.modelo_vector.notin_(validas)).distinct().all())
        for fuente, fuente_id in otras:
            indice.marcar_pendiente(db, org, fuente, fuente_id)
            informe["otra_firma"] += 1
    db.commit()
    return informe
