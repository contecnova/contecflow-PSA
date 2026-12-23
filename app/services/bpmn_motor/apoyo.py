"""Motor BPMN: resolucion de personas, relojes, grafos en cache y utilidades de instancia.

Sale de `bpmn_engine.py` (PENDIENTE 156); se importa desde alli.
"""
from __future__ import annotations

import json
import threading
from datetime import datetime, timedelta, timezone
from typing import Iterable, Optional

from sqlalchemy.orm import Session

from app.core.codigos_de_error import error
from app.models.bpmn_process import (BPMNInstance, BPMNInstanceStep, BPMNProcess, BPMNProcessVersion)


from app.services.bpmn_motor.definicion import (
    HUMANOS, ESPERAS_HUMANAS, _EXPRESION, rol_de_calle, Nodo, Grafo, leer,
    _duracion, _fecha,
)
from app.models.billing_reports import ApprovalGroup
from app.models.service_desk.agents import AgentGroup
from app.models.user import User
from sqlalchemy import tuple_

class _Resolutor:
    """Resuelve personas y grupos por id, correo o nombre, con cache por ejecucion."""

    def __init__(self, db: Session, org: Optional[str]):
        self.db, self.org, self._cache = db, org, {}

    def usuario(self, valor) -> Optional[str]:
        v = str(valor or "").strip()
        if not v:
            return None
        if ("u", v) not in self._cache:
            q = self.db.query(User.id).filter(User.is_active.is_(True))
            if self.org:
                q = q.filter(User.organization_id == self.org)
            fila = q.filter(User.email == v.lower()).first() if "@" in v else q.filter(User.id == v).first()
            self._cache[("u", v)] = fila[0] if fila else None
        return self._cache[("u", v)]

    def grupo(self, valor: str) -> Optional[str]:
        v = (valor or "").strip()
        if not v:
            return None
        if ("g", v) not in self._cache:
            rol = rol_de_calle(v)
            token = f"role:{rol}" if rol else None
            clase, _, resto = v.partition(":")
            if token is None and clase in ("approval", "team") and resto:
                modelo = ApprovalGroup if clase == "approval" else AgentGroup
                fila = self.db.query(modelo.id).filter(modelo.id == resto).first()
                token = f"{clase}:{fila[0]}" if fila else None
            if token is None and clase == "user" and resto:
                uid = self.usuario(resto)
                token = f"user:{uid}" if uid else None
            if token is None:
                fila = self.db.query(ApprovalGroup.id).filter(ApprovalGroup.name == v).first()
                token = f"approval:{fila[0]}" if fila else None
            if token is None:
                fila = self.db.query(AgentGroup.id).filter(AgentGroup.name == v).first()
                token = f"team:{fila[0]}" if fila else None
            self._cache[("g", v)] = token
        return self._cache[("g", v)]


def _valor_de(expr: Optional[str], inst: BPMNInstance, variables: dict):
    """`${initiator}`, `${variable}` o el literal."""
    t = (expr or "").strip()
    m = _EXPRESION.match(t)
    if not m:
        return t or None
    nombre = m.group(1)
    if nombre in ("initiator", "starter"):
        return inst.started_by_user_id
    return variables.get(nombre)


def _candidatos_del_paso(r: _Resolutor, inst: BPMNInstance, n: Nodo, variables: dict) -> list[str]:
    """Tokens `user:`/grupo de los candidatos: usuarios, grupos y, sin rol, la calle como grupo."""
    tokens: list[str] = []
    for t in (n.ext.get("candidateUsers") or "").split(","):
        uid = r.usuario(_valor_de(t, inst, variables)) if t.strip() else None
        if uid:
            tokens.append(f"user:{uid}")
    for t in (n.ext.get("candidateGroups") or "").split(","):
        tok = r.grupo(str(_valor_de(t, inst, variables) or "")) if t.strip() else None
        if tok:
            tokens.append(tok)
    if n.calle and not n.rol:
        tok = r.grupo(n.calle)   # calle con el nombre de un grupo de aprobacion o una cola
        if tok:
            tokens.append(tok)
    return tokens


def _plazo_del_paso(inst: BPMNInstance, n: Nodo, variables: dict) -> Optional[datetime]:
    """`dueIn` (duración) manda; si no, `dueDate` (fecha, admite `${var}`)."""
    if n.ext.get("dueIn") and _duracion(n.ext["dueIn"].strip()):
        return _ahora() + _duracion(n.ext["dueIn"].strip())
    if n.ext.get("dueDate"):
        return _fecha(str(_valor_de(n.ext["dueDate"], inst, variables) or ""))
    return None


def _asignar(r: _Resolutor, inst: BPMNInstance, n: Nodo, variables: dict) -> dict:
    """Columnas de asignacion y plazo de un paso humano."""
    out: dict = {"candidate_role": n.rol}
    if n.ext.get("assignee"):
        out["assignee_user_id"] = r.usuario(_valor_de(n.ext["assignee"], inst, variables))
    tokens = _candidatos_del_paso(r, inst, n, variables)
    if tokens:
        out["candidate_groups"] = ",".join(dict.fromkeys(tokens))[:1000]
    plazo = _plazo_del_paso(inst, n, variables)
    if plazo:
        out["sla_due_at"] = plazo
    return out


# ── Ejecucion ───────────────────────────────────────────────────────────────

def _ahora() -> datetime:
    # import tardío: los tests sustituyen `utcnow_aware`
    from app.core.timeutil import utcnow_aware  # PENDIENTE 146: un único reloj
    return utcnow_aware()


_MARCAS_DE_PASO = {"ultima": None}
_CERROJO_DE_MARCAS = threading.Lock()


def _marca_de_paso() -> datetime:
    """La hora de un paso nuevo, siempre creciente en el proceso (01-12-2026).

    Con un reloj de poca resolución (Windows con Python 3.12: ~15 ms) dos pasos seguidos empataban y,
    ordenados por hora e id (uuid al azar), el historial y el nodo en curso salían desordenados.
    """
    with _CERROJO_DE_MARCAS:
        t = _ahora()
        ultima = _MARCAS_DE_PASO["ultima"]
        if ultima is not None and t <= ultima:
            t = ultima + timedelta(microseconds=1)
        _MARCAS_DE_PASO["ultima"] = t
        return t


def _aware(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def version_ejecutable(db: Session, proc: BPMNProcess) -> BPMNProcessVersion:
    """La version que arrancan las instancias nuevas.

    La publicada. Si el proceso nunca ha publicado ni retirado ninguna, la
    ultima guardada (modo borrador, para probar mientras se diseña). Si todas
    estan retiradas, 409: retirar es «no se arranca mas».
    """
    q = db.query(BPMNProcessVersion).filter(BPMNProcessVersion.process_id == proc.id)
    v = q.filter(BPMNProcessVersion.is_published.is_(True)).order_by(BPMNProcessVersion.version.desc()).first()
    if v is not None:
        return v
    if q.filter(BPMNProcessVersion.retired_at.isnot(None)).first() is not None:
        raise error(409, "bpm_sin_version_publicada")
    v = q.order_by(BPMNProcessVersion.version.desc()).first()
    if v is None:
        raise error(422, "bpm_sin_diagrama")
    return v


class _Grafos:
    """Grafos por (proceso, version), leidos una sola vez por peticion."""

    def __init__(self, db: Session):
        self.db = db
        self._cache: dict[tuple[str, int], Grafo] = {}

    def de(self, inst: BPMNInstance) -> Grafo:
        return self.version(inst.process_id, inst.version)

    def precargar(self, instancias: Iterable[BPMNInstance]) -> None:
        """Los diagramas de varias instancias en una consulta (15-12-2026: la bandeja hacía una por versión)."""
        pares = {(i.process_id, i.version) for i in instancias} - self._cache.keys()
        if not pares:
            return
        for v in self.db.query(BPMNProcessVersion).filter(
                tuple_(BPMNProcessVersion.process_id, BPMNProcessVersion.version).in_(pares)):
            self._cache[(v.process_id, v.version)] = leer(v.bpmn_xml)

    def version(self, process_id: str, version: int) -> Grafo:
        clave = (process_id, version)
        if clave not in self._cache:
            v = self.db.query(BPMNProcessVersion).filter(BPMNProcessVersion.process_id == process_id,
                                                         BPMNProcessVersion.version == version).first()
            if v is None:
                raise error(409, "bpm_version_diagrama_no_existe")
            self._cache[clave] = leer(v.bpmn_xml)
        return self._cache[clave]


def _grafo(db: Session, inst: BPMNInstance) -> Grafo:
    return _Grafos(db).de(inst)


def _variables(inst: BPMNInstance) -> dict:
    try:
        return json.loads(inst.variables or "{}")
    except (TypeError, ValueError):
        return {}


def _json(texto) -> dict:
    try:
        v = json.loads(texto) if texto else {}
        return v if isinstance(v, dict) else {"value": v}
    except (TypeError, ValueError):
        return {}



def es_humano(paso: BPMNInstanceStep) -> bool:
    """¿Lo completa una persona? (tarea humana o decision manual)."""
    if paso.wait_kind is not None:
        return paso.wait_kind in ESPERAS_HUMANAS
    return paso.element_type in HUMANOS   # pasos anteriores a la migracion 169




def _proceso_de(db: Session, inst: BPMNInstance) -> Optional[BPMNProcess]:
    return db.query(BPMNProcess).filter(BPMNProcess.id == inst.process_id).first()

