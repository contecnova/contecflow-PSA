"""Datos de volumen reproducibles y medida de rutas (PENDIENTE 60, casos 6 y 10 de `docs/propuestas/RENDIMIENTO.md`).

Tres órdenes, contra la base de `DATABASE_URL` (PostgreSQL o SQLite; nunca con `ENVIRONMENT=production`):

    python scripts/datos_de_volumen.py sembrar [--empresas 3] [--escala 1.0] [--semilla 60]
    python scripts/datos_de_volumen.py medir [--repeticiones 3] [--explicar] [--salida informe.json]
    python scripts/datos_de_volumen.py barrido [--repeticiones 5] [--salida barrido.json]   (PENDIENTE 55)

`sembrar` crea `--empresas` empresas con volúmenes distintos (la primera a `--escala`, cada siguiente a la mitad,
para comprobar que lo de una no se cuela en otra): personas, proyectos con fases y tareas, imputaciones y
comentarios por tarea, documentos con versiones, permisos, etiquetas y enlaces, y un registro de auditoría
encadenado de verdad (misma huella HMAC que `app/db/cadena_auditoria.py`, verificable). Con la misma semilla y
escala, los mismos datos. Las filas grandes van con `INSERT` en lote (sin eventos del ORM, por eso la cadena se
calcula aquí). La base debe estar vacía de datos de esta orden (rehacerla con `scripts/migrar.py`).

`medir` entra como el administrador de cada empresa y pide las rutas de los casos 6 (relaciones `selectin`) y 10
(lecturas de `audit_logs`), y cuenta por ruta: consultas, filas de objetos cargadas por el ORM, tiempo (mediana) y
tamaño de la respuesta; con `--explicar`, el plan (`EXPLAIN ANALYZE`) de cada consulta a `audit_logs` en
PostgreSQL. Comprueba además que las cifras de cada empresa son solo suyas.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import random
import statistics
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

PREFIJO = "vol60"
CLAVE_ADMIN = "Volumen-60-Prueba!"
#: Por empresa a escala 1: cifras de una consultora mediana (un año de uso).
VOLUMEN = {"personas": 25, "proyectos": 40, "fases": 4, "tareas": 50, "imputaciones": 15, "comentarios": 2,
           "documentos": 400, "versiones": 3, "permisos": 2, "etiquetas": 2, "auditoria": 60000}
RECURSOS = ("projects", "tasks", "imputations", "documents", "users", "settings", "clients", "tickets")
ACCIONES = ("CREATE", "UPDATE", "DELETE", "LOGIN", "EXPORT")
LOTE = 5000


def _fecha(base: dt.datetime, rnd: random.Random, dias: int) -> dt.datetime:
    return base - dt.timedelta(days=rnd.randint(0, dias), minutes=rnd.randint(0, 1439))


class Relleno:
    """Completa las columnas obligatorias que la siembra no da (como el sembrador de `tests/test_rendimiento_punto_41.py`)."""

    def __init__(self, prefijo: str = PREFIJO):
        from app.services.settings_service.catalogos_de_clave import CATALOGOS, _VIGILADOS
        self._prefijo = prefijo
        self._claves = {}
        for _m, nombre, atr, cat in _VIGILADOS:
            self._claves.setdefault(nombre, {})[atr] = CATALOGOS[cat][1][0][0]
        self._n = 0

    def fila(self, modelo, **campos) -> dict:
        from sqlalchemy import Boolean, Date, DateTime, Enum, Float, Integer, JSON, Numeric
        from sqlalchemy import inspect as sa_inspect
        claves = self._claves.get(modelo.__name__, {})
        for col in sa_inspect(modelo).columns:
            if col.key in campos or col.nullable or col.default is not None or col.server_default is not None:
                continue
            if col.key in claves:
                campos[col.key] = claves[col.key]
                continue
            self._n += 1
            t = col.type
            if isinstance(t, Enum):
                campos[col.key] = list(t.enum_class)[0] if t.enum_class else t.enums[0]
            elif isinstance(t, Boolean):
                campos[col.key] = False
            elif isinstance(t, Integer):
                campos[col.key] = 1
            elif isinstance(t, (Float, Numeric)):
                campos[col.key] = 1.0
            elif isinstance(t, DateTime):
                campos[col.key] = dt.datetime.now(dt.timezone.utc)
            elif isinstance(t, Date):
                campos[col.key] = dt.date.today()
            elif isinstance(t, JSON):
                campos[col.key] = {}
            else:
                campos[col.key] = f"{self._prefijo}-{self._n}"
        # Las claves son atributos del modelo; para `insert()` hacen falta los nombres de columna.
        columnas = {a.key: a.columns[0].name for a in sa_inspect(modelo).column_attrs}
        return {columnas.get(k, k): v for k, v in campos.items()}


class Siembra:
    def __init__(self, db, rnd: random.Random, escala: float, org: str, relleno: Relleno):
        self.db, self.rnd, self.org, self.r = db, rnd, org, relleno
        self.v = {k: max(1, round(n * escala)) if k in ("personas", "proyectos", "documentos", "auditoria") else n
                  for k, n in VOLUMEN.items()}
        self.ahora = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
        self.cuenta: dict[str, int] = {}

    def _insertar(self, modelo, filas: list[dict]) -> None:
        from sqlalchemy import insert
        for i in range(0, len(filas), LOTE):
            self.db.execute(insert(modelo.__table__), filas[i:i + LOTE])
        self.cuenta[modelo.__tablename__] = self.cuenta.get(modelo.__tablename__, 0) + len(filas)

    def _id(self, tipo: str, *partes) -> str:
        return f"{PREFIJO}-{self.org[-2:]}-{tipo}-" + "-".join(str(p) for p in partes)

    def todo(self) -> dict:
        personas = self.personas()
        tareas = self.proyectos(personas)
        self.documentos(personas)
        self.filas_de_auditoria = self.auditoria(personas, tareas)
        return self.cuenta

    def personas(self) -> list[str]:
        from app.core.security import get_password_hash
        from app.models.mfa import Organization
        from app.models.user import User, UserRole, UserStatus
        n = int(self.org[-2:])
        self._insertar(Organization, [self.r.fila(Organization, id=self.org, name=f"Empresa volumen {n}",
                                                  slug=f"{PREFIJO}-empresa-{n}", is_active=True)])
        hash_admin = get_password_hash(CLAVE_ADMIN)
        filas = []
        for i in range(self.v["personas"]):
            uid = self._id("u", i)
            filas.append(self.r.fila(
                User, id=uid, organization_id=self.org, username=f"{PREFIJO}-{n}-u{i}", email=f"{uid}@example.com",
                full_name=f"Persona {n}.{i}", role=UserRole.admin if i == 0 else UserRole.employee,
                status=UserStatus.active, is_active=True, hashed_password=hash_admin, weekly_capacity_hours=40.0,
                currency="EUR"))
        self._insertar(User, filas)
        return [f["id"] for f in filas]

    def proyectos(self, personas: list[str]) -> list[str]:
        from app.models.epics import ThreadedComment
        from app.models.imputation import Imputation
        from app.models.project import Project, ProjectPhase
        from app.models.task import Task
        rnd, v, hoy = self.rnd, self.v, self.ahora.date()
        proyectos, fases, tareas, imputaciones, comentarios = [], [], [], [], []
        for p in range(v["proyectos"]):
            pid = self._id("p", p)
            proyectos.append(self.r.fila(
                Project, id=pid, organization_id=self.org, name=f"Proyecto {p}", code=f"V60-{self.org[-2:]}-{p:03d}",
                owner_id=personas[0], pm_id=personas[p % len(personas)], budget_amount=10000.0 + 500 * p,
                start_date=hoy - dt.timedelta(days=rnd.randint(30, 360)),
                end_date_planned=hoy + dt.timedelta(days=rnd.randint(0, 180))))
            ids_fase = [self._id("f", p, f) for f in range(v["fases"])]
            fases += [self.r.fila(ProjectPhase, id=fid, organization_id=self.org, project_id=pid, name=f"Fase {f}",
                                  order=f) for f, fid in enumerate(ids_fase)]
            for t in range(v["tareas"]):
                tid = self._id("t", p, t)
                tareas.append(self.r.fila(
                    Task, id=tid, organization_id=self.org, project_id=pid, phase_id=ids_fase[t % v["fases"]],
                    title=f"Tarea {p}.{t}", assignee_id=rnd.choice(personas), reporter_id=personas[0],
                    status=rnd.choice(("todo", "in_progress", "done")), due_date=hoy + dt.timedelta(days=rnd.randint(-60, 60))))
                for k in range(v["imputaciones"]):
                    imputaciones.append(self.r.fila(
                        Imputation, id=self._id("i", p, t, k), organization_id=self.org, user_id=rnd.choice(personas),
                        project_id=pid, task_id=tid, date=hoy - dt.timedelta(days=rnd.randint(0, 360)),
                        hours=rnd.choice((0.5, 1.0, 2.0, 4.0, 8.0))))
                for k in range(v["comentarios"]):
                    comentarios.append(self.r.fila(
                        ThreadedComment, id=self._id("c", p, t, k), organization_id=self.org, entity_type="task",
                        entity_id=tid, content=f"Comentario {k} de la tarea {p}.{t}", is_active=True,
                        created_by=rnd.choice(personas), created_at=_fecha(self.ahora, rnd, 300)))
        for modelo, filas in ((Project, proyectos), (ProjectPhase, fases), (Task, tareas),
                              (Imputation, imputaciones), (ThreadedComment, comentarios)):
            self._insertar(modelo, filas)
        return [t["id"] for t in tareas]

    def documentos(self, personas: list[str]) -> None:
        from app.models.documents import Document, DocumentPermission, DocumentVersion, DocumentoEnlace
        from app.models.etiquetas import Etiqueta, EtiquetaEnlace
        rnd, v = self.rnd, self.v
        etiquetas = [self.r.fila(Etiqueta, id=self._id("e", k), organization_id=self.org, ambito="libre",
                                 contexto="documentos", nombre=f"etiqueta-{k}", is_active=True) for k in range(12)]
        docs, versiones, permisos, enlaces, enlaces_doc = [], [], [], [], []
        for d in range(v["documentos"]):
            did = self._id("d", d)
            docs.append(self.r.fila(Document, id=did, organization_id=self.org, title=f"Documento {d}",
                                    created_by=rnd.choice(personas), created_at=_fecha(self.ahora, rnd, 360)))
            versiones += [self.r.fila(DocumentVersion, id=self._id("dv", d, k), organization_id=self.org,
                                      document_id=did, version_num=k + 1, created_by=personas[0])
                          for k in range(v["versiones"])]
            permisos += [self.r.fila(DocumentPermission, id=self._id("dp", d, k), organization_id=self.org,
                                     document_id=did, user_id=rnd.choice(personas)) for k in range(v["permisos"])]
            enlaces += [self.r.fila(EtiquetaEnlace, id=self._id("ee", d, k), organization_id=self.org,
                                    etiqueta_id=etiquetas[(d + k) % len(etiquetas)]["id"], objeto_tipo="documento",
                                    documento_id=did) for k in range(v["etiquetas"])]
            enlaces_doc.append(self.r.fila(DocumentoEnlace, id=self._id("de", d), organization_id=self.org,
                                           documento_id=did, entidad="proyecto", entidad_id=self._id("p", d % v["proyectos"])))
        for modelo, filas in ((Etiqueta, etiquetas), (Document, docs), (DocumentVersion, versiones),
                              (DocumentPermission, permisos), (EtiquetaEnlace, enlaces), (DocumentoEnlace, enlaces_doc)):
            self._insertar(modelo, filas)

    def auditoria(self, personas: list[str], tareas: list[str]) -> list[dict]:
        """Cadena HMAC válida (la de `cadena_auditoria.huella`). Se devuelve sin insertar: `sembrar` mezcla las
        de todas las empresas por fecha, como quedan en la tabla en uso real (no una empresa en bloque)."""
        from app.db import cadena_auditoria as cadena
        rnd = self.rnd
        clave_id, clave = next(iter(cadena.claves().items()))
        fechas = sorted(_fecha(self.ahora, rnd, 365) for _ in range(self.v["auditoria"]))
        filas, anterior = [], cadena.CERO
        for seq, cuando in enumerate(fechas, start=1):
            recurso = rnd.choice(RECURSOS)
            datos = {"organization_id": self.org, "user_name": f"Persona {rnd.randrange(len(personas))}",
                     "ip_address": f"10.0.{rnd.randint(0, 255)}.{rnd.randint(1, 254)}", "user_agent": "navegador",
                     "action": rnd.choice(ACCIONES), "resource": recurso,
                     "resource_id": rnd.choice(tareas) if recurso == "tasks" else None,
                     "resource_name": f"{recurso} {seq}", "old_values": json.dumps({"estado": "antes", "n": seq}),
                     "new_values": json.dumps({"estado": "despues", "n": seq}), "metadata": None, "created_at": cuando}
            huella = cadena.huella(clave, datos, seq, anterior)
            fila = {k: v for k, v in datos.items() if k != "metadata"}
            fila.update(id=hashlib.sha1(f"{self.org}-{seq}".encode()).hexdigest()[:32], user_id=rnd.choice(personas),
                        seq=seq, prev_hash=anterior, entry_hash=huella, chain_key_id=clave_id)
            filas.append(fila)
            anterior = huella
        self.cuenta["audit_logs"] = len(filas)
        return filas


def _comprobar_entorno() -> None:
    if os.environ.get("ENVIRONMENT", "").lower() == "production":
        sys.exit("[ERROR] No se siembran datos de volumen con ENVIRONMENT=production.")


def sembrar(args) -> int:
    _comprobar_entorno()
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import Session
    import app.models  # noqa: F401  registra todos los modelos
    from app.core.config import settings
    motor = create_engine(settings.DATABASE_URL)
    relleno, total, inicio = Relleno(), {}, time.perf_counter()
    with Session(motor) as db:
        if db.execute(text("SELECT 1 FROM organizations WHERE slug LIKE :p"), {"p": f"{PREFIJO}-%"}).first():
            print(f"[ERROR] La base ya tiene datos de volumen ({PREFIJO}); rehazla antes de sembrar.")
            return 1
        auditoria: list[dict] = []
        for e in range(args.empresas):
            org = f"{PREFIJO}-org-{e + 1:02d}"
            siembra = Siembra(db, random.Random(f"{args.semilla}-{e}"), args.escala / (2 ** e), org, relleno)
            cuenta = siembra.todo()
            auditoria += siembra.filas_de_auditoria
            db.commit()
            print(f"[OK] {org}: " + ", ".join(f"{t} {n}" for t, n in cuenta.items()))
            for t, n in cuenta.items():
                total[t] = total.get(t, 0) + n
        from app.models.enterprise import AuditLog
        auditoria.sort(key=lambda f: (f["created_at"], f["id"]))
        for i in range(0, len(auditoria), LOTE):
            db.execute(AuditLog.__table__.insert(), auditoria[i:i + LOTE])
        db.commit()
    motor.dispose()
    print(f"[OK] Sembrado en {time.perf_counter() - inicio:.1f} s: " + ", ".join(f"{t} {n}" for t, n in total.items()))
    return 0


# ── Medir ───────────────────────────────────────────────────────────────────────────────────────

#: (nombre, método, ruta con {proyecto}, {tarea}) — casos 6 y 10.
RUTAS = (
    ("6 · listado de proyectos", "GET", "/api/v1/projects?page_size=50"),
    ("6 · ficha de proyecto", "GET", "/api/v1/projects/{proyecto}"),
    ("6 · tareas de un proyecto", "GET", "/api/v1/tasks?project_id={proyecto}&page_size=50"),
    ("6 · ficha de tarea", "GET", "/api/v1/tasks/{tarea}"),
    ("6 · imputaciones", "GET", "/api/v1/imputations?page_size=50"),
    ("6 · documentos", "GET", "/api/v1/documents?page_size=50"),
    ("10 · registro de auditoría", "GET", "/api/v1/enterprise/audit-log?page_size=50"),
    ("10 · registro filtrado por recurso", "GET", "/api/v1/enterprise/audit-log?resource=tasks&page_size=50"),
    ("10 · estadísticas 30 días", "GET", "/api/v1/enterprise/audit-log/stats?days=30"),
    ("10 · estadísticas 365 días", "GET", "/api/v1/enterprise/audit-log/stats?days=365"),
    ("10 · verificar la cadena", "GET", "/api/v1/enterprise/audit-log/chain/verify"),
    ("10 · exportación firmada", "GET", "/api/v1/enterprise/audit-log/chain/export"),
)


class Contador:
    def __init__(self, motor):
        from sqlalchemy import event
        from sqlalchemy.orm import Session
        self.consultas, self.objetos, self.sentencias = 0, 0, []
        self._activo = False
        event.listen(motor, "before_cursor_execute", self._consulta)
        event.listen(Session, "loaded_as_persistent", self._cargado)

    def _consulta(self, _c, _cur, sentencia, parametros, _ctx, _many):
        if self._activo:
            self.consultas += 1
            self.sentencias.append((sentencia, parametros))

    def _cargado(self, _sesion, _obj):
        if self._activo:
            self.objetos += 1

    def empezar(self):
        self.consultas, self.objetos, self.sentencias, self._activo = 0, 0, [], True

    def parar(self):
        self._activo = False


def _explicar(motor, sentencias) -> list[dict]:
    planes = []
    with motor.connect() as c:
        for sentencia, parametros in sentencias:
            if "audit_logs" not in sentencia or not sentencia.lstrip().upper().startswith("SELECT"):
                continue
            filas = c.exec_driver_sql("EXPLAIN (ANALYZE, BUFFERS) " + sentencia, parametros).all()
            planes.append({"sql": " ".join(sentencia.split())[:300], "plan": [f[0] for f in filas]})
    return planes


#: Campos que cambian entre pasadas sin que cambie nada (la entrada de la medida, la hora de la respuesta).
VOLATILES = {"last_login", "request_id", "checked_at", "generated_at", "signature", "timestamp", "periodo"}


def _sin_volatiles(cuerpo: bytes) -> bytes:
    """La respuesta sin los campos de `VOLATILES`, para compararla byte a byte entre pasadas (regla 2 del plan)."""
    def limpiar(x):
        if isinstance(x, dict):
            return {k: limpiar(v) for k, v in x.items() if k not in VOLATILES}
        return [limpiar(v) for v in x] if isinstance(x, list) else x
    try:
        return json.dumps(limpiar(json.loads(cuerpo)), ensure_ascii=False, sort_keys=True).encode()
    except ValueError:
        return cuerpo


def _medir_ruta(cliente, contador, motor, cabeceras, metodo, ruta, repeticiones, explicar, volcado="") -> dict:
    cliente.request(metodo, ruta, headers=cabeceras)  # calentar cachés (ajustes, permisos)
    tiempos, r = [], None
    for _ in range(repeticiones):
        contador.empezar()
        t0 = time.perf_counter()
        r = cliente.request(metodo, ruta, headers=cabeceras)
        tiempos.append((time.perf_counter() - t0) * 1000)
        contador.parar()
    estable = _sin_volatiles(r.content)
    medida = {"estado": r.status_code, "consultas": contador.consultas, "objetos": contador.objetos,
              "ms": round(statistics.median(tiempos), 1), "bytes": len(r.content),
              "huella": hashlib.sha256(estable).hexdigest()[:16]}
    if volcado:
        nombre = "".join(c if c.isalnum() else "_" for c in ruta)[:120]
        (Path(volcado) / f"{nombre}.json").write_bytes(estable)
    if explicar and motor.dialect.name == "postgresql":
        medida["planes"] = _explicar(motor, contador.sentencias)
    return medida


def _carpeta(volcado: str, org: str) -> str:
    if not volcado:
        return ""
    carpeta = Path(volcado) / org
    carpeta.mkdir(parents=True, exist_ok=True)
    return str(carpeta)


def medir(args) -> int:
    _comprobar_entorno()
    os.environ.setdefault("TESTING", "1")
    from fastapi.testclient import TestClient
    from sqlalchemy import text
    from app.db.session import engine
    from app.main import app
    contador = Contador(engine)
    informe: dict = {"motor": engine.dialect.name, "empresas": {}}
    with engine.connect() as c:
        orgs = [o for (o,) in c.execute(text("SELECT id FROM organizations WHERE slug LIKE :p ORDER BY id"),
                                        {"p": f"{PREFIJO}-%"})]
    for org in orgs:
        n = int(org[-2:])
        cliente = TestClient(app)
        r = cliente.post("/api/v1/auth/login", json={"username": f"{PREFIJO}-{n}-u0", "password": CLAVE_ADMIN})
        if r.status_code != 200:
            print(f"[ERROR] {org}: no se pudo entrar ({r.status_code}): {r.text[:200]}")
            return 1
        cabeceras = {"Authorization": f"Bearer {r.cookies.get('access_token')}"}
        sustituir = {"proyecto": f"{PREFIJO}-{org[-2:]}-p-0", "tarea": f"{PREFIJO}-{org[-2:]}-t-0-0"}
        resultado = {}
        for nombre, metodo, ruta in RUTAS:
            if args.solo and args.solo not in nombre:
                continue
            m = _medir_ruta(cliente, contador, engine, cabeceras, metodo, ruta.format(**sustituir),
                            args.repeticiones, args.explicar, _carpeta(args.volcado, org))
            resultado[nombre] = m
            print(f"{org} | {nombre:38} | {m['estado']} | {m['consultas']:4} consultas | {m['objetos']:6} objetos | "
                  f"{m['ms']:8.1f} ms | {m['bytes']:8} B")
        informe["empresas"][org] = resultado
    if args.salida:
        Path(args.salida).write_text(json.dumps(informe, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


#: Rutas que el barrido no llama: flujos largos, de red o que descargan ficheros (no son pantallas).
SIN_BARRER = ("/api/v1/ws", "/api/v1/auth/sso", "/api/v1/auth/saml", "/api/v1/auth/oauth", "/api/v1/events",
              "/api/v1/stream", "/api/v1/sse")


def _rutas_get(app) -> list[str]:
    salida = set()
    for r in app.routes:
        ruta = getattr(r, "path", "")
        if "GET" not in (getattr(r, "methods", None) or set()) or "{" in ruta or not ruta.startswith("/api/"):
            continue
        if any(ruta.startswith(p) for p in SIN_BARRER) or "stream" in ruta or "export" in ruta:
            continue
        salida.add(ruta)
    return sorted(salida)


def _percentil(valores: list[float], p: float) -> float:
    orden = sorted(valores)
    return orden[min(len(orden) - 1, int(round(p / 100 * (len(orden) - 1))))]


def barrido(args) -> int:
    """PENDIENTE 55 (rendimiento): TODAS las rutas GET sin parámetros, como administrador de la primera empresa de
    volumen: consultas, objetos cargados, p50/p95 (ms) y bytes. Ordenado por consultas; `--salida` guarda el JSON."""
    _comprobar_entorno()
    os.environ.setdefault("TESTING", "1")
    from fastapi.testclient import TestClient
    from app.db.session import engine
    from app.main import app
    contador = Contador(engine)
    cliente = TestClient(app)
    r = cliente.post("/api/v1/auth/login", json={"username": f"{PREFIJO}-1-u0", "password": CLAVE_ADMIN})
    if r.status_code != 200:
        print(f"[ERROR] no se pudo entrar ({r.status_code}): {r.text[:200]}")
        return 1
    cabeceras = {"Authorization": f"Bearer {r.cookies.get('access_token')}"}
    filas = []
    for ruta in _rutas_get(app):
        if args.solo and args.solo not in ruta:
            continue
        cliente.get(ruta, headers=cabeceras)  # calentar cachés (ajustes, permisos)
        tiempos, consultas, objetos, resp = [], 0, 0, None
        for _ in range(args.repeticiones):
            contador.empezar()
            t0 = time.perf_counter()
            resp = cliente.get(ruta, headers=cabeceras)
            tiempos.append((time.perf_counter() - t0) * 1000)
            contador.parar()
            consultas, objetos = max(consultas, contador.consultas), max(objetos, contador.objetos)
        filas.append({"ruta": ruta, "estado": resp.status_code, "consultas": consultas, "objetos": objetos,
                      "p50": round(statistics.median(tiempos), 1), "p95": round(_percentil(tiempos, 95), 1),
                      "bytes": len(resp.content)})
    filas.sort(key=lambda f: (-f["consultas"], -f["p95"]))
    for f in filas[: args.mostrar]:
        print(f"{f['consultas']:5} c | {f['objetos']:6} o | p50 {f['p50']:8.1f} | p95 {f['p95']:8.1f} ms | "
              f"{f['bytes']:8} B | {f['estado']} | {f['ruta']}")
    tot = [f["p50"] for f in filas]
    print(f"[OK] {len(filas)} rutas · consultas totales {sum(f['consultas'] for f in filas)} · "
          f"p50 de rutas {statistics.median(tot):.1f} ms · p95 de rutas {_percentil(tot, 95):.1f} ms · "
          f">100 consultas: {sum(1 for f in filas if f['consultas'] > 100)} · 5xx: "
          f"{sum(1 for f in filas if f['estado'] >= 500)}")
    if args.salida:
        Path(args.salida).write_text(json.dumps(filas, ensure_ascii=False, indent=1), encoding="utf-8")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="orden", required=True)
    s = sub.add_parser("sembrar")
    s.add_argument("--empresas", type=int, default=3)
    s.add_argument("--escala", type=float, default=1.0)
    s.add_argument("--semilla", type=int, default=60)
    m = sub.add_parser("medir")
    m.add_argument("--repeticiones", type=int, default=3)
    m.add_argument("--explicar", action="store_true")
    m.add_argument("--solo", default="")
    m.add_argument("--salida", default="")
    m.add_argument("--volcado", default="", help="carpeta donde guardar cada respuesta sin campos volátiles")
    b = sub.add_parser("barrido")
    b.add_argument("--repeticiones", type=int, default=5)
    b.add_argument("--solo", default="")
    b.add_argument("--mostrar", type=int, default=40)
    b.add_argument("--salida", default="")
    args = p.parse_args(argv)
    return {"sembrar": sembrar, "medir": medir, "barrido": barrido}[args.orden](args)


if __name__ == "__main__":
    sys.exit(main())
