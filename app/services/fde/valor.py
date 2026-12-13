"""Valor entregado: resultados comprometidos, mediciones e indicadores de la cuenta (PENDIENTE 75, docs/FDE.md §4).

- Progreso de un resultado: (última medición − partida) / (objetivo − partida), de 0 a 100 (sirve igual si el
  objetivo es bajar: un tiempo de ciclo de 10 a 4 días). Sin mediciones, 0.
- Tiempo hasta el primer valor: días desde la primera asignación FDE de la cuenta hasta la primera medición que
  alcanza el objetivo de cualquier resultado.
- % de objetivos cumplidos: conseguidos / (resultados en curso, conseguidos o no conseguidos).
- ROI estimado: (ahorro anual de los conseguidos − coste de los proyectos del cliente) / coste. El coste sale del
  cálculo único de rentabilidad (`margen_de_proyectos.margen_en_bloque`, `total_cost`).
- `publicado_en_portal`: el FDE decide qué resultados ve el cliente en su portal (`publicados`).
Todo cambio y cada medición, en la cadena de auditoría.
"""
from __future__ import annotations

from typing import Optional

from app.core.codigos_de_error import error
from app.models.fde import ESTADOS_DE_RESULTADO, FUENTES_DE_MEDICION
from app.services.audit import audit_log
from app.services.fde import comun

VIVOS = ("en_curso", "conseguido", "no_conseguido")


def progreso(partida: float, objetivo: float, ultima: Optional[float]) -> float:
    if ultima is None:
        return 0.0
    rango = float(objetivo) - float(partida)
    if rango == 0:
        return 100.0 if float(ultima) == float(objetivo) else 0.0
    return round(max(0.0, min(1.0, (float(ultima) - float(partida)) / rango)) * 100, 1)


def _mediciones(db, org: str, ids: list[str]) -> dict:
    from app.models.fde import ValorMedicion as M
    salida: dict[str, list] = {i: [] for i in ids}
    if not ids:
        return salida
    for m in db.query(M).filter(M.organization_id == org, M.resultado_id.in_(ids)).order_by(M.fecha, M.created_at):
        salida[m.resultado_id].append(m)
    return salida


def _ver(r, mediciones: list, contactos: dict, proyectos: dict, con_mediciones: bool = False) -> dict:
    ultima = mediciones[-1] if mediciones else None
    datos = {
        "codigo": r.codigo, "client_id": r.client_id, "indicador": r.indicador, "unidad": r.unidad,
        "proyecto": proyectos.get(r.project_id), "valor_partida": r.valor_partida, "objetivo": r.objetivo,
        "fecha_comprometida": comun.iso(r.fecha_comprometida), "estado": r.estado,
        "responsable_contacto_id": r.responsable_contacto_id, "responsable": contactos.get(r.responsable_contacto_id),
        "ahorro_anual": r.ahorro_anual, "publicado_en_portal": bool(r.publicado_en_portal),
        "ultima": None if ultima is None else {"fecha": comun.iso(ultima.fecha), "valor": ultima.valor,
                                               "fuente": ultima.fuente},
        "progreso": progreso(r.valor_partida, r.objetivo, ultima.valor if ultima else None),
        "n_mediciones": len(mediciones),
    }
    if con_mediciones:
        datos["mediciones"] = [{"fecha": comun.iso(m.fecha), "valor": m.valor, "fuente": m.fuente, "nota": m.nota}
                               for m in mediciones]
    return datos


def _proyectos(db, org: str, ids) -> dict:
    from app.models.project import Project
    ids = {i for i in ids if i}
    if not ids:
        return {}
    return {p.id: {"codigo": p.code, "nombre": p.name}
            for p in db.query(Project).filter(Project.organization_id == org, Project.id.in_(ids))}


def listar(db, user, client_id: str) -> list[dict]:
    from app.models.fde import ValorResultado as R
    comun.exigir_cuenta(db, user, client_id)
    org = user.organization_id
    filas = db.query(R).filter(R.organization_id == org, R.client_id == client_id).order_by(R.codigo).all()
    med = _mediciones(db, org, [r.id for r in filas])
    contactos = comun.nombres_de_contactos(db, org, (r.responsable_contacto_id for r in filas))
    proyectos = _proyectos(db, org, (r.project_id for r in filas))
    return [_ver(r, med[r.id], contactos, proyectos, con_mediciones=True) for r in filas]


def _resultado(db, org: str, codigo: str):
    from app.models.fde import ValorResultado as R
    r = db.query(R).filter(R.organization_id == org, R.codigo == codigo).first()
    if r is None:
        raise error(404, "no_encontrado", que="resultado_de_valor")
    return r


_CAMPOS = ("indicador", "unidad", "valor_partida", "objetivo", "fecha_comprometida", "estado",
           "responsable_contacto_id", "ahorro_anual", "publicado_en_portal", "project_id")


def _proyecto_del_cliente(db, org: str, client_id: str, codigo_p) -> Optional[str]:
    from app.models.project import Project
    if not codigo_p:
        return None
    p = db.query(Project).filter(Project.organization_id == org, Project.code == codigo_p,
                                 Project.client_id == client_id).first()
    if p is None:
        raise error(404, "no_encontrado", que="proyecto")
    return p.id


def _contacto(db, org, client_id, valor):
    c = comun.contacto_del_cliente(db, org, client_id, valor)
    return c.id if c else None


#: campo de entrada → (columna, cómo se valida). Los que no llegan no se tocan.
_VALIDAR = {
    "unidad": ("unidad", lambda db, org, cli, v: comun.texto(v, 30)),
    "fecha_comprometida": ("fecha_comprometida", lambda db, org, cli, v: comun.fecha(v, "fecha_comprometida")),
    "estado": ("estado", lambda db, org, cli, v: comun.opcion("estado", v, ESTADOS_DE_RESULTADO, "en_curso")),
    "responsable_contacto_id": ("responsable_contacto_id", _contacto),
    "ahorro_anual": ("ahorro_anual", lambda db, org, cli, v: v),
    "publicado_en_portal": ("publicado_en_portal", lambda db, org, cli, v: bool(v)),
    "proyecto": ("project_id", _proyecto_del_cliente),
}


def _obligatorio(valor, campo: str):
    if valor is None or valor == "":
        raise error(422, "campo_obligatorio", campo=campo)
    return valor


def guardar(db, user, datos: dict, codigo: Optional[str] = None) -> dict:
    """Crea (sin `codigo`) o cambia un resultado de valor."""
    from app.models.fde import ValorResultado as R
    org = user.organization_id
    r = _resultado(db, org, comun.codigo_dado(codigo)) if codigo else None
    client_id = r.client_id if r is not None else datos.get("client_id")
    comun.exigir_cuenta(db, user, client_id)
    antes = None if r is None else {k: getattr(r, k) for k in _CAMPOS}
    if r is None:
        r = R(organization_id=org, client_id=client_id, codigo=comun.codigo_nuevo(db, "fde_valor", org),
              created_by_user_id=user.id, estado="en_curso")
        db.add(r)
    r.indicador = _obligatorio(comun.texto(datos.get("indicador", r.indicador), 255), "indicador")
    for campo in ("valor_partida", "objetivo"):
        setattr(r, campo, float(_obligatorio(datos.get(campo, getattr(r, campo)), campo)))
    for campo, (columna, validar) in _VALIDAR.items():
        if campo in datos:
            setattr(r, columna, validar(db, org, client_id, datos[campo]))
    db.flush()
    audit_log(db, user, "UPDATE" if antes else "CREATE", "valor_resultados", r.id, f"{r.codigo} · {r.indicador}",
              old_values=antes, new_values={k: getattr(r, k) for k in _CAMPOS}, organization_id=org)
    db.commit()
    return guardar_vista(db, org, r)


def medir(db, user, codigo: str, datos: dict) -> dict:
    """Registra una medición del indicador (manual, BI o integración)."""
    from app.models.fde import ValorMedicion as M
    org = user.organization_id
    r = _resultado(db, org, comun.codigo_dado(codigo))
    comun.exigir_cuenta(db, user, r.client_id)
    fecha = comun.fecha(datos.get("fecha"), "fecha") or comun.hoy()
    if datos.get("valor") is None:
        raise error(422, "campo_obligatorio", campo="valor")
    m = M(organization_id=org, resultado_id=r.id, fecha=fecha, valor=float(datos["valor"]),
          fuente=comun.opcion("fuente", datos.get("fuente"), FUENTES_DE_MEDICION, "manual"),
          nota=comun.texto(datos.get("nota"), 500), registrada_por_user_id=user.id)
    db.add(m)
    db.flush()
    audit_log(db, user, "CREATE", "valor_mediciones", m.id, f"{r.codigo} · {fecha.isoformat()}",
              new_values={"resultado": r.codigo, "fecha": fecha.isoformat(), "valor": m.valor, "fuente": m.fuente},
              organization_id=org)
    db.commit()
    return guardar_vista(db, org, r)


def guardar_vista(db, org: str, r) -> dict:
    return _ver(r, _mediciones(db, org, [r.id])[r.id], comun.nombres_de_contactos(db, org, [r.responsable_contacto_id]),
                _proyectos(db, org, [r.project_id]), con_mediciones=True)


# ── Indicadores de la cuenta ─────────────────────────────────────────────────

def progreso_de_cliente(db, org: str, client_id: str) -> dict:
    """Componente `valor` de la salud: progreso medio de los resultados en curso o cerrados."""
    return progreso_en_lote(db, org, [client_id])[client_id]


def progreso_en_lote(db, org: str, client_ids: list) -> dict:
    """`progreso_de_cliente` de varios clientes con dos consultas (13-12-2026, N+1 de `/fde/cuentas`)."""
    from app.models.fde import ValorResultado as R
    ids = list(dict.fromkeys(client_ids))
    filas: dict[str, list] = {c: [] for c in ids}
    if ids:
        for r in db.query(R).filter(R.organization_id == org, R.client_id.in_(ids), R.estado.in_(VIVOS)).all():
            filas[r.client_id].append(r)
    med = _mediciones(db, org, [r.id for rs in filas.values() for r in rs])
    salida = {}
    for cid, rs in filas.items():
        if not rs:
            salida[cid] = {"value": None, "resultados": 0}
            continue
        valores = [progreso(r.valor_partida, r.objetivo, med[r.id][-1].valor if med[r.id] else None) for r in rs]
        salida[cid] = {"value": round(sum(valores) / len(valores), 1), "resultados": len(rs)}
    return salida


def _alcanza(r, valor: float) -> bool:
    return valor >= r.objetivo if r.objetivo >= r.valor_partida else valor <= r.objetivo


def indicadores_cuenta(db, org: str, client_id: str) -> dict:
    return indicadores_en_lote(db, org, [client_id])[client_id]


def indicadores_en_lote(db, org: str, client_ids: list, proyectos_por_cliente: Optional[dict] = None) -> dict:
    """Indicadores de valor de varias cuentas con un número fijo de consultas (13-12-2026: `/fde/cuentas` los pedía
    cuenta a cuenta). `proyectos_por_cliente`: TODOS sus proyectos (también cerrados), si ya están cargados."""
    from app.models.fde import AsignacionFde as A, ValorResultado as R
    from sqlalchemy import func
    ids = list(dict.fromkeys(client_ids))
    if not ids:
        return {}
    filas: dict[str, list] = {c: [] for c in ids}
    for r in db.query(R).filter(R.organization_id == org, R.client_id.in_(ids)).all():
        filas[r.client_id].append(r)
    med = _mediciones(db, org, [r.id for rs in filas.values() for r in rs])
    inicios = dict(db.query(A.client_id, func.min(A.desde)).filter(A.organization_id == org, A.client_id.in_(ids))
                   .group_by(A.client_id).all())
    costes = _costes_de_clientes(db, org, ids, proyectos_por_cliente)
    progresos = progreso_en_lote(db, org, ids)
    salida = {}
    for cid in ids:
        rs = filas[cid]
        vivos = [r for r in rs if r.estado in VIVOS]
        conseguidos = [r for r in vivos if r.estado == "conseguido"]
        primera = None
        for r in rs:
            for m in med[r.id]:
                if _alcanza(r, m.valor):
                    primera = m.fecha if primera is None or m.fecha < primera else primera
                    break
        inicio = inicios.get(cid)
        dias = (primera - inicio).days if primera and inicio and primera >= inicio else None
        ahorro = round(sum(float(r.ahorro_anual or 0) for r in conseguidos), 2)
        coste = costes[cid]
        salida[cid] = {
            "resultados": len(rs), "vivos": len(vivos), "conseguidos": len(conseguidos),
            "pct_objetivos_cumplidos": round(len(conseguidos) / len(vivos) * 100, 1) if vivos else None,
            "dias_hasta_primer_valor": dias, "ahorro_anual": ahorro, "coste_proyectos": coste,
            "roi_estimado_pct": round((ahorro - coste) / coste * 100, 1) if coste else None,
            "progreso_medio": progresos[cid]["value"],
        }
    return salida


def _coste_de_cliente(db, org: str, client_id: str) -> float:
    return _costes_de_clientes(db, org, [client_id])[client_id]


def _costes_de_clientes(db, org: str, client_ids: list, proyectos_por_cliente: Optional[dict] = None) -> dict:
    proyectos_por_cliente = proyectos_por_cliente if proyectos_por_cliente is not None else \
        comun.proyectos_de_clientes(db, org, client_ids, activos=False)
    todos = [p for cid in client_ids for p in proyectos_por_cliente.get(cid, [])]
    if not todos:
        return {cid: 0.0 for cid in client_ids}
    from app.services.margen_de_proyectos import margen_en_bloque
    cifras = margen_en_bloque(db, todos)
    return {cid: round(sum(float(cifras[p.id]["total_cost"] or 0) for p in proyectos_por_cliente.get(cid, [])), 2)
            for cid in client_ids}


def publicados(db, org: str, client_id: str) -> list[dict]:
    """Lo que el FDE ha publicado para el portal del cliente (fila 76 lo pinta en el portal)."""
    from app.models.fde import ValorResultado as R
    filas = db.query(R).filter(R.organization_id == org, R.client_id == client_id,
                               R.publicado_en_portal.is_(True)).order_by(R.codigo).all()
    med = _mediciones(db, org, [r.id for r in filas])
    return [{"codigo": r.codigo, "indicador": r.indicador, "unidad": r.unidad, "valor_partida": r.valor_partida,
             "objetivo": r.objetivo, "estado": r.estado,
             "progreso": progreso(r.valor_partida, r.objetivo, med[r.id][-1].valor if med[r.id] else None),
             "mediciones": [{"fecha": comun.iso(m.fecha), "valor": m.valor} for m in med[r.id]]} for r in filas]
