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

**Demo ×N con presupuesto por petición** (PENDIENTE 79, pieza 1 de `docs/propuestas/ESCALA_20_ANIOS.md`): responde a
«¿la pantalla sigue igual de rápida con 20 años de datos o con un cliente diez veces mayor?». Todo sale de
`docs/rendimiento/presupuesto.json` (presupuesto, persona, peticiones y entorno); en el código no hay cifras fijas.

    python scripts/datos_de_volumen.py demo --volcado demo.dump --factor 2 [--salida informe.json] [--planes planes.txt]
    python scripts/datos_de_volumen.py preparar --volcado demo.dump --factor 10
    python scripts/datos_de_volumen.py presupuesto [--repeticiones 3] [--presupuesto-ms 300] [--presupuesto-consultas 30]
    python scripts/datos_de_volumen.py limpiar

`preparar` levanta su propia base (contenedor PostgreSQL y Redis propios, nunca los del usuario; no usa
`DATABASE_URL`), restaura el volcado de la demo (`pg_dump -Fc`), migra a la cabeza, crea el rol de aplicación con RLS
(como en producción: sin superusuario) y multiplica los datos. Multiplicar = **historia en años anteriores**: por cada
copia `j` (1..N-1), las tablas que crecen con el tiempo (`PLANES`: imputaciones, hojas de horas, avisos, auditoría y
tipos de cambio) se copian con las fechas desplazadas `j` × el periodo que cubre la demo (redondeado a semanas: las
hojas siguen empezando en lunes) y con id nuevo determinista (`md5(id:volumen:j)`). Las claves ajenas apuntan a las
mismas personas, proyectos y tareas (no se rompe ninguna); lo copiado está cerrado (hojas e imputaciones aprobadas,
avisos leídos, alertas resueltas); la clave única de los avisos lleva sufijo, y la auditoría se encadena después con
la misma huella HMAC que la aplicación (`cadena_auditoria.encadenar_existentes`: la cadena se sigue verificando).
Termina con `VACUUM ANALYZE`, como tras una carga. Repetirlo sobre la misma base no duplica (`ON CONFLICT DO NOTHING`).

`presupuesto` arranca la API real (uvicorn, un proceso, `VIGIA_BUCLE_ACTIVO=0`, sin planificador y sin la caché común
salvo `--con-cache`: se mide lo que ve la primera persona que abre la pantalla), entra con la persona del
presupuesto (en la copia se le pone una contraseña aleatoria) y pide cada GET una vez para calentar y
`--repeticiones` veces más. Los ms y las consultas salen de la línea que ya escribe el middleware
(`[N ms] · N consultas`, `app/main.py`). Tabla por petición (mediana, máximo y p95 de ms; máximo de consultas) y, de
las que se pasan, las consultas que más pesan (`pg_stat_statements`) y sus planes (`auto_explain` con ANALYZE y
BUFFERS) en `--planes`. Sale con 1 si alguna se pasa del presupuesto o falla. `demo` = preparar + presupuesto +
limpiar (`--conservar` deja la base); `limpiar` borra los contenedores.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import random
import re
import secrets
import statistics
import subprocess
import sys
import time
from pathlib import Path
from typing import Optional
from urllib.parse import urlsplit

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
            fila.update(id=hashlib.sha1(f"{self.org}-{seq}".encode(), usedforsecurity=False).hexdigest()[:32], user_id=rnd.choice(personas),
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
        # A igual fecha, por `seq` dentro de cada empresa (antes por id aleatorio): el disparador de cabezas de la 386
        # niega un `seq` que no sea mayor que la cabeza de su cadena (23-12-2026).
        auditoria.sort(key=lambda f: (f["created_at"], f["organization_id"], f["seq"]))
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


CONFIG = RAIZ / "docs" / "rendimiento" / "presupuesto.json"
ESTADO = RAIZ / "logs" / "volumen_demo_estado.json"  # credenciales de la base de la prueba (logs/ no va a git)

#: Tablas que crecen con los años y cómo se copian hacia atrás. `fechas`: columnas desplazadas; `nulos`: columnas que
#: no tienen sentido en la copia (sesión de cronómetro, id de Jira, cadena de auditoría, que se rehace); `fijos`:
#: expresiones SQL (`{d}` = días desplazados); `sufijo`: columnas únicas a las que se añade `:volumen:j`.
#: Lo de hace años está cerrado: hojas aprobadas, imputaciones aprobadas, avisos leídos y alertas resueltas (si no,
#: las bandejas de pendientes crecerían con la historia, que no es lo que pasa en una empresa real).
_HACE = "coalesce({c}, created_at) - {d} * interval '1 day'"
PLANES: dict[str, dict] = {
    "imputations": {"fechas": ["date", "created_at", "updated_at"],
                    "nulos": ["timer_session_id", "jira_worklog_id"],
                    "fijos": {"is_approved": "true", "approved_at": _HACE.replace("{c}", "approved_at")}},
    "timesheets": {"fechas": ["week_start", "week_end", "submitted_at", "created_at", "updated_at"],
                   "fijos": {"status": "CASE WHEN status::text IN ('draft', 'submitted') THEN 'approved' "
                                       "ELSE status::text END::timesheetstatus",
                             "reviewed_at": _HACE.replace("{c}", "reviewed_at")}},
    "notifications": {"fechas": ["created_at", "reconocida_en", "enviado_en", "ultima_vez", "fecha",
                                 "fecha_referencia"],
                      "fijos": {"is_read": "true", "read_at": _HACE.replace("{c}", "read_at"),
                                "resuelta": "true", "resuelta_en": _HACE.replace("{c}", "resuelta_en")},
                      "sufijo": ["clave_unica"]},
    "exchange_rates": {"fechas": ["effective_date", "created_at"]},
    "audit_logs": {"fechas": ["created_at"], "nulos": ["seq", "prev_hash", "entry_hash", "chain_key_id"]},
}
#: De qué tabla y columna sale el periodo que cubre la demo (la historia copiada va justo antes).
REFERENCIA = ("imputations", "date")
_LINEA = re.compile(r"\b(GET|POST|PUT|PATCH|DELETE)\s+(\S+)\s+(\d{3}) \[(\d+)ms\](?: · (\d+) consultas)?")


# ── Parte pura (tests/test_volumen_demo_presupuesto.py) ───────────────────────

def cargar_config(ruta: Path = CONFIG) -> dict:
    return json.loads(Path(ruta).read_text(encoding="utf-8"))


def dias_de_desplazamiento(desde: dt.date, hasta: dt.date) -> int:
    """Días que cubre la demo, redondeados hacia arriba a semanas enteras (un lunes sigue siendo lunes)."""
    dias = max((hasta - desde).days + 1, 7)
    return -(-dias // 7) * 7


def expresion(columna: str, tipo: str, plan: dict, copias: str = "j", dias: int = 0) -> str:
    """Expresión SQL de una columna en la copia `j` (columna de la serie `copias`)."""
    if columna == "id":
        return f"md5(id || ':volumen:' || {copias})::uuid::text"
    if columna in plan.get("fijos", {}):
        return "(" + plan["fijos"][columna].replace("{d}", f"({copias} * {dias})") + ")"
    if columna in plan.get("nulos", ()):
        return "NULL"
    if columna in plan.get("sufijo", ()):
        return f"{columna} || ':volumen:' || {copias}"
    if columna in plan.get("fechas", ()):
        if tipo == "date":
            return f"({columna} - {copias} * {dias})"
        return f"({columna} - ({copias} * {dias}) * interval '1 day')"
    return columna


def sql_de_copia(tabla: str, columnas: list[tuple[str, str]], plan: dict, factor: int, dias: int) -> Optional[str]:
    """Un `INSERT ... SELECT` con las N-1 copias de una vez (el SELECT solo ve las filas originales)."""
    if factor <= 1:
        return None
    nombres = ", ".join(c for c, _ in columnas)
    valores = ", ".join(expresion(c, t, plan, "s.j", dias) for c, t in columnas)
    return (f"INSERT INTO {tabla} ({nombres}) SELECT {valores} FROM {tabla} "
            f"CROSS JOIN generate_series(1, {factor - 1}) AS s(j) ON CONFLICT DO NOTHING")


def preparar_url(plantilla: str, variables: dict) -> str:
    return plantilla.format(**variables)


def leer_linea(texto: str, metodo: str, ruta: str) -> Optional[tuple[int, int, int]]:
    """(estado, ms, consultas) de la última línea del registro de esa petición, o None."""
    hallado = None
    for m in _LINEA.finditer(texto):
        if m.group(1) == metodo and m.group(2) == ruta:
            hallado = (int(m.group(3)), int(m.group(4)), int(m.group(5) or 0))
    return hallado


def presupuesto_de(peticion, por_defecto: dict) -> tuple[str, dict]:
    """(url, presupuesto): una petición es una cadena o `{"ruta", "ms", "consultas", "motivo"}` para excepciones."""
    if isinstance(peticion, str):
        return peticion, dict(por_defecto)
    return peticion["ruta"], {k: peticion.get(k, v) for k, v in por_defecto.items()}


def evaluar(medida: dict, presupuesto: dict) -> list[str]:
    """Motivos por los que no cumple (vacío = cumple)."""
    motivos = []
    if medida.get("estado") is None or medida["estado"] >= 400:
        motivos.append(f"estado {medida.get('estado')}")
    if medida.get("ms") is not None and medida["ms"] > presupuesto["ms"]:
        motivos.append(f"{medida['ms']} ms > {presupuesto['ms']}")
    if medida.get("consultas") is not None and medida["consultas"] > presupuesto["consultas"]:
        motivos.append(f"{medida['consultas']} consultas > {presupuesto['consultas']}")
    return motivos


def tabla(medidas: list[dict]) -> str:
    filas = ["| Petición | Estado | ms (mediana) | ms (máx.) | Consultas | Cumple |", "|---|---:|---:|---:|---:|---|"]
    for m in medidas:
        cumple = "sí" if not m["motivos"] else "**no** (" + "; ".join(m["motivos"]) + ")"
        filas.append(f"| `{m['url']}` | {m.get('estado')} | {m.get('ms')} | {m.get('ms_max')} | "
                     f"{m.get('consultas')} | {cumple} |")
    return "\n".join(filas)


# ── Demo ×N: base propia ───────────────────────────────────────────────────────────────

def _docker(*args, comprobar=True, **kw) -> subprocess.CompletedProcess:
    r = subprocess.run(["docker", *args], capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    if comprobar and r.returncode != 0:
        raise SystemExit(f"docker {' '.join(args[:2])}: {(r.stderr or r.stdout).strip()[-400:]}")
    return r


def _paso(texto: str) -> float:
    print(f"· {texto}", flush=True)
    return time.perf_counter()


def _hecho(t0: float, extra: str = "") -> None:
    print(f"  {time.perf_counter() - t0:.1f} s {extra}".rstrip(), flush=True)


def _urls(estado: dict) -> dict:
    base = f"127.0.0.1:{estado['puerto']}/{estado['base']}"
    return {"dueno": f"postgresql+psycopg2://{estado['usuario']}:{estado['clave']}@{base}",
            "app": f"postgresql+psycopg2://{estado['app_usuario']}:{estado['app_clave']}@{base}",
            "redis": f"redis://127.0.0.1:{estado['puerto_redis']}/0"}


def _entorno(estado: dict, **extra) -> dict:
    """Las variables del proceso ganan al `.env`: la prueba nunca toca la base ni el Redis del usuario."""
    u = _urls(estado)
    return dict(os.environ, DATABASE_URL=u["dueno"], DATABASE_MIGRATIONS_URL=u["dueno"], REDIS_URL=u["redis"],
                PYTHONUTF8="1", **extra)


def levantar(cfg: dict) -> dict:
    e = cfg["entorno"]
    estado = {"contenedor": e["contenedor_postgres"], "puerto": e["puerto_postgres"], "base": "volumen",
              "usuario": "volumen", "clave": secrets.token_urlsafe(16), "app_usuario": "volumen_app",
              "app_clave": secrets.token_urlsafe(16), "redis": e["contenedor_redis"], "puerto_redis": e["puerto_redis"]}
    for c in (estado["contenedor"], estado["redis"]):
        _docker("rm", "-fv", c, comprobar=False)
    t0 = _paso(f"levantar {estado['contenedor']} ({e['imagen_postgres']}, puerto {estado['puerto']})")
    parametros = ["shared_preload_libraries=pg_stat_statements,auto_explain", *e["parametros_postgres"]]
    _docker("run", "-d", "--name", estado["contenedor"], "-p", f"127.0.0.1:{estado['puerto']}:5432",
            "--shm-size=512m", "-e", f"POSTGRES_USER={estado['usuario']}", "-e", f"POSTGRES_PASSWORD={estado['clave']}",
            "-e", f"POSTGRES_DB={estado['base']}", e["imagen_postgres"],
            *[x for p in parametros for x in ("-c", p)])
    _docker("run", "-d", "--name", estado["redis"], "-p", f"127.0.0.1:{estado['puerto_redis']}:6379", e["imagen_redis"])
    for _ in range(120):  # por TCP: el servidor temporal del arranque solo escucha por socket
        if _docker("exec", estado["contenedor"], "pg_isready", "-h", "127.0.0.1", "-U", estado["usuario"],
                   comprobar=False).returncode == 0:
            break
        time.sleep(1)
    else:
        raise SystemExit("PostgreSQL no arrancó")
    ESTADO.parent.mkdir(parents=True, exist_ok=True)
    ESTADO.write_text(json.dumps(estado), encoding="utf-8")
    _hecho(t0)
    return estado


def restaurar(estado: dict, volcado: Path) -> None:
    t0 = _paso(f"restaurar {volcado.name} ({volcado.stat().st_size / 2**20:.0f} MB)")
    _docker("cp", str(volcado), f"{estado['contenedor']}:/tmp/volcado.dump")
    r = _docker("exec", estado["contenedor"], "pg_restore", "-U", estado["usuario"], "-d", estado["base"],
                "--no-owner", "--no-privileges", "-j", "4", "/tmp/volcado.dump", comprobar=False)
    errores = [x for x in (r.stderr or "").splitlines() if "error" in x.lower()]
    if errores:
        print("  avisos de pg_restore:", *errores[:5], sep="\n    ")
    _docker("exec", estado["contenedor"], "rm", "/tmp/volcado.dump")
    _hecho(t0)


def migrar(estado: dict) -> None:
    t0 = _paso("migrar a la cabeza (scripts/migrar.py)")
    r = subprocess.run([sys.executable, str(RAIZ / "scripts" / "migrar.py")], env=_entorno(estado), cwd=str(RAIZ),
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise SystemExit("migrar: " + (r.stdout + r.stderr)[-800:])
    _hecho(t0, (r.stdout.strip().splitlines() or [""])[-1])


def multiplicar(estado: dict, factor: int, factor_auditoria: Optional[int] = None) -> dict:
    from sqlalchemy import create_engine, text
    motor = create_engine(_urls(estado)["dueno"])
    resumen = {}
    with motor.begin() as cx:
        desde, hasta = cx.execute(text(f"SELECT min({REFERENCIA[1]}), max({REFERENCIA[1]}) FROM {REFERENCIA[0]}")).one()
        dias = dias_de_desplazamiento(desde, hasta)
        print(f"· multiplicar ×{factor}: la demo cubre {desde} → {hasta}; cada copia va {dias} días antes", flush=True)
        for tabla_, plan in PLANES.items():
            n = factor_auditoria if (tabla_ == "audit_logs" and factor_auditoria) else factor
            columnas = [(c, t) for c, t in cx.execute(text(
                "SELECT column_name, data_type FROM information_schema.columns WHERE table_schema = 'public' "
                "AND table_name = :t ORDER BY ordinal_position"), {"t": tabla_})]
            antes = cx.execute(text(f"SELECT count(*) FROM {tabla_}")).scalar()
            sql = sql_de_copia(tabla_, columnas, plan, n, dias)
            t0 = time.perf_counter()
            if sql:
                cx.execute(text(sql))
            despues = cx.execute(text(f"SELECT count(*) FROM {tabla_}")).scalar()
            resumen[tabla_] = {"antes": antes, "despues": despues}
            print(f"  {tabla_}: {antes:,} → {despues:,} ({time.perf_counter() - t0:.1f} s)", flush=True)
        from app.db import cadena_auditoria
        t0 = time.perf_counter()
        encadenadas = cadena_auditoria.encadenar_existentes(cx)
        print(f"  auditoría: {encadenadas:,} filas encadenadas ({time.perf_counter() - t0:.1f} s)", flush=True)
    t0 = _paso("VACUUM ANALYZE (como tras una carga; además el autovacuum no tiene nada pendiente al medir)")
    with motor.connect().execution_options(isolation_level="AUTOCOMMIT") as cx:
        cx.execute(text("VACUUM ANALYZE"))
        cx.execute(text("CREATE EXTENSION IF NOT EXISTS pg_stat_statements"))
        tam = cx.execute(text("SELECT pg_size_pretty(pg_database_size(current_database()))")).scalar()
    _hecho(t0, f"(base: {tam})")
    motor.dispose()
    resumen["_base"] = tam
    resumen["_dias_por_copia"] = dias
    return resumen


def rol_de_aplicacion(estado: dict) -> None:
    t0 = _paso("rol de aplicación con RLS (python -m app.db.rls)")
    for intento in range(3):  # `ALTER TABLE ... ENABLE ROW LEVEL SECURITY` puede chocar con el autovacuum
        r = subprocess.run([sys.executable, "-m", "app.db.rls"], cwd=str(RAIZ), capture_output=True, text=True,
                           encoding="utf-8", errors="replace",
                           env=_entorno(estado, APP_DB_USER=estado["app_usuario"], APP_DB_PASSWORD=estado["app_clave"]))
        if r.returncode == 0 or "DeadlockDetected" not in (r.stdout + r.stderr):
            break
        print(f"  interbloqueo con el autovacuum; reintento {intento + 1}", flush=True)
        time.sleep(5)
    if r.returncode != 0:
        raise SystemExit("rls: " + (r.stdout + r.stderr)[-800:])
    _hecho(t0)


def limpiar_contenedores(cfg: dict) -> None:
    e = cfg["entorno"]
    for c in (e["contenedor_postgres"], e["contenedor_redis"]):
        _docker("rm", "-fv", c, comprobar=False)  # PENDIENTE 151: -v, sin dejar volúmenes anónimos (~450 MB por pasada)
    ESTADO.unlink(missing_ok=True)
    print("· contenedores borrados", flush=True)


# ── Demo ×N: medir con presupuesto ─────────────────────────────────────────────────────────────────────

def _psql(estado: dict, sql: str) -> str:
    return _docker("exec", estado["contenedor"], "psql", "-U", estado["usuario"], "-d", estado["base"], "-AtX",
                   "-F", "\t", "-c", sql).stdout


def _poner_contrasena(estado: dict, usuario: str) -> str:
    from sqlalchemy import create_engine, text
    from app.core.security import get_password_hash
    clave = "Vol-" + secrets.token_urlsafe(18) + "9!a"
    motor = create_engine(_urls(estado)["dueno"])
    with motor.begin() as cx:
        n = cx.execute(text("UPDATE users SET hashed_password = :h, locked_until = NULL, password_changed_at = now() "
                            "WHERE username = :u OR email = :u"), {"h": get_password_hash(clave), "u": usuario}).rowcount
    motor.dispose()
    if not n:
        raise SystemExit(f"la persona {usuario!r} no existe en la copia")
    return clave


def _arrancar_api(estado: dict, puerto: int, registro: Path, con_cache: bool, espera_s: int) -> subprocess.Popen:
    u = _urls(estado)
    entorno = _entorno(estado, VIGIA_BUCLE_ACTIVO="0", ENABLE_APSCHEDULER="0", ENABLE_CELERY_BEAT="0",
                       CACHE_COMPARTIDA_ACTIVA="1" if con_cache else "0", RATE_LIMIT_DEFAULT="1000000/minute",
                       LOG_LEVEL="INFO", DB_QUERIES_WARN_PER_REQUEST="0")
    entorno["DATABASE_URL"] = u["app"]  # la API con el rol sin privilegios: RLS como en producción
    salida = open(registro, "w", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port",
                             str(puerto), "--workers", "1", "--no-access-log"],
                            cwd=str(RAIZ), env=entorno, stdout=salida, stderr=subprocess.STDOUT)
    import httpx
    for _ in range(espera_s):
        if proc.poll() is not None:
            raise SystemExit(f"la API terminó al arrancar (código {proc.returncode}); ver {registro}")
        try:
            if httpx.get(f"http://127.0.0.1:{puerto}/health", timeout=2).status_code < 500:
                return proc
        except httpx.HTTPError:
            pass
        time.sleep(1)
    proc.kill()
    raise SystemExit(f"la API no respondió en {espera_s} s; ver {registro}")


def _entrar(cliente, persona: dict, clave: str) -> dict:
    r = cliente.post("/api/v1/auth/login", json={"username": persona["usuario"], "password": clave})
    if r.status_code != 200:
        raise SystemExit(f"login {r.status_code}: {r.text[:300]}")
    datos = r.json()
    if datos.get("organization_selection_required"):
        orgs = datos.get("organizations") or []
        elegida = next((o for o in orgs if persona.get("empresa") in (o.get("slug"), o.get("code"), o.get("name"))),
                       orgs[0] if orgs else {})
        r = cliente.post("/api/v1/auth/select-organization",
                         json={"selection_token": datos["selection_token"], "organization_id": elegida.get("id")})
        if r.status_code != 200:
            raise SystemExit(f"elegir empresa {r.status_code}: {r.text[:300]}")
    if r.json().get("mfa_required"):
        raise SystemExit("la persona tiene MFA obligatorio: elegir otra en presupuesto.json")
    me = cliente.get("/api/v1/auth/me").json()
    me = me.get("data", me)
    return {"yo": me.get("id"), "org": me.get("organization_id")}


class _Registro:
    """Lee lo que la API añade a su registro desde la última vez."""

    def __init__(self, ruta: Path):
        self.ruta, self.pos = ruta, 0

    def nuevo(self) -> str:
        with open(self.ruta, encoding="utf-8", errors="replace") as f:
            f.seek(self.pos)
            texto = f.read()
            self.pos = f.tell()
        return texto


def _pedir(cliente, registro: _Registro, url: str) -> dict:
    ruta = urlsplit(url).path
    registro.nuevo()
    t0 = time.perf_counter()
    try:
        r = cliente.get(url)
        estado_http = r.status_code
    except Exception as exc:  # noqa: BLE001 — se apunta y se sigue con la siguiente
        return {"estado": None, "error": str(exc)[:200]}
    cliente_ms = round((time.perf_counter() - t0) * 1000)
    linea = None
    for _ in range(50):
        linea = leer_linea(registro.nuevo(), "GET", ruta) or linea
        if linea:
            break
        time.sleep(0.02)
    if not linea:
        return {"estado": estado_http, "ms": None, "consultas": None, "cliente_ms": cliente_ms}
    return {"estado": linea[0], "ms": linea[1], "consultas": linea[2], "cliente_ms": cliente_ms,
            "bytes": len(r.content), "_cuerpo": r.content}


def _diagnosticar(estado: dict, cliente, registro: _Registro, url: str, desde_ms: int, planes) -> dict:
    """Una petición más con pg_stat_statements a cero y auto_explain encendido: qué consultas pesan y su plan."""
    for ajuste, valor in (("auto_explain.log_min_duration", f"'{desde_ms}ms'"), ("auto_explain.log_analyze", "on"),
                          ("auto_explain.log_buffers", "on"), ("auto_explain.log_nested_statements", "on")):
        _psql(estado, f"ALTER SYSTEM SET {ajuste} = {valor}")
    _psql(estado, "SELECT pg_reload_conf()")
    time.sleep(0.5)
    _psql(estado, "SELECT pg_stat_statements_reset()")
    desde = int(time.time()) - 1
    _pedir(cliente, registro, url)
    filas = _psql(estado, "SELECT calls, round(total_exec_time::numeric, 1), rows, "
                          "regexp_replace(left(query, 400), '\\s+', ' ', 'g') FROM pg_stat_statements "
                          "WHERE query NOT ILIKE '%pg_stat_statements%' AND query NOT ILIKE 'SELECT pg_reload_conf%' "
                          "ORDER BY total_exec_time DESC LIMIT 6")
    _psql(estado, "ALTER SYSTEM RESET ALL")
    _psql(estado, "SELECT pg_reload_conf()")
    consultas = []
    for f in filas.strip().splitlines():
        partes = f.split("\t")
        if len(partes) == 4:
            consultas.append({"veces": int(partes[0]), "ms_total": float(partes[1]), "filas": int(partes[2]),
                              "sql": partes[3]})
    logs = _docker("logs", "--since", str(desde), estado["contenedor"], comprobar=False)
    texto = (logs.stdout or "") + (logs.stderr or "")
    trozos = re.split(r"(?m)^(?=\d{4}-\d\d-\d\d \S+ \S+ \[\d+\] )", texto)
    bloques = [b for b in trozos if "LOG:  duration:" in b and "plan:" in b]
    if planes is not None:
        planes.write(f"\n\n######## {url}\n")
        for b in bloques:
            planes.write(b)
    nodos = []
    for b in bloques[:3]:
        dur = re.search(r"duration: ([\d.]+) ms", b)
        nodo = re.search(r"\n\s*(?:->\s*)?([A-Z][\w ]*?(?: using \w+)?(?: on \w+(?: \w+)?)?)\s+\(cost", b)
        nodos.append(f"{dur.group(1) if dur else '?'} ms · {nodo.group(1).strip() if nodo else '?'}")
    return {"consultas_top": consultas, "planes": nodos}


def medir_presupuesto(cfg: dict, estado: dict, args) -> dict:
    import httpx
    e = cfg["entorno"]
    por_defecto = dict(cfg["presupuesto"])
    if args.presupuesto_ms is not None:
        por_defecto["ms"] = args.presupuesto_ms
    if args.presupuesto_consultas is not None:
        por_defecto["consultas"] = args.presupuesto_consultas
    registro_ruta = Path(args.registro_api)
    t0 = _paso(f"arrancar la API en {e['puerto_api']} (registro en {registro_ruta})")
    clave = _poner_contrasena(estado, cfg["persona"]["usuario"])
    proc = _arrancar_api(estado, e["puerto_api"], registro_ruta, args.con_cache, e["espera_api_s"])
    _hecho(t0)
    medidas = []
    planes = open(args.planes, "w", encoding="utf-8") if args.planes else None
    try:
        from app.core.config import settings
        origen = (settings.ALLOWED_ORIGINS or ["http://localhost"])[0]
        cliente = httpx.Client(base_url=f"http://127.0.0.1:{e['puerto_api']}", timeout=300,
                               headers={"Origin": origen, "Accept-Encoding": "gzip"})
        ids = _entrar(cliente, cfg["persona"], clave)
        hoy = dt.date.today()
        fin_mes = (hoy.replace(day=28) + dt.timedelta(days=4)).replace(day=1) - dt.timedelta(days=1)
        variables = {"hoy": hoy.isoformat(), "mes_desde": hoy.replace(day=1).isoformat(),
                     "mes_hasta": fin_mes.isoformat(), **ids}
        registro = _Registro(registro_ruta)
        t0 = _paso(f"medir {len(cfg['peticiones'])} peticiones ({args.repeticiones} veces tras 1 de calentamiento)")
        for peticion in cfg["peticiones"]:
            plantilla, presupuesto = presupuesto_de(peticion, por_defecto)
            url = preparar_url(plantilla, variables)
            _pedir(cliente, registro, url)
            veces = [_pedir(cliente, registro, url) for _ in range(args.repeticiones)]
            ms = [v["ms"] for v in veces if v.get("ms") is not None]
            medida = {"url": plantilla, "estado": veces[-1].get("estado"),
                      "ms": round(statistics.median(ms)) if ms else None, "ms_max": max(ms) if ms else None,
                      "ms_p95": round(_percentil(ms, 95)) if ms else None,
                      "consultas": max((v.get("consultas") or 0) for v in veces) if ms else None,
                      "bytes": veces[-1].get("bytes"), "presupuesto": presupuesto}
            medida["motivos"] = evaluar(medida, presupuesto)
            if args.respuestas and veces[-1].get("_cuerpo") is not None:  # para comparar el JSON antes y después
                Path(args.respuestas).mkdir(parents=True, exist_ok=True)
                nombre = re.sub(r"[^A-Za-z0-9]+", "_", plantilla.split("/api/v1/", 1)[-1]).strip("_")[:120]
                (Path(args.respuestas) / f"{nombre}.json").write_bytes(veces[-1]["_cuerpo"])
            if medida["motivos"] and medida["estado"] and medida["estado"] < 400 and not args.sin_explicar:
                medida["diagnostico"] = _diagnosticar(estado, cliente, registro, url, e["explicar_desde_ms"], planes)
            medidas.append(medida)
            print(f"  {'OK ' if not medida['motivos'] else 'NO '} {medida['ms']!s:>6} ms {medida['consultas']!s:>5} "
                  f"consultas  {plantilla}", flush=True)
        _hecho(t0)
    finally:
        if planes:
            planes.close()
        proc.terminate()
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
    return {"presupuesto": por_defecto, "medidas": medidas}


# ── Demo ×N: órdenes ──────────────────────────────────────────────────────────

def _estado_guardado() -> dict:
    if not ESTADO.exists():
        raise SystemExit("no hay base de la demo ×N: ejecutar antes `preparar`")
    return json.loads(ESTADO.read_text(encoding="utf-8"))


def _informe(resultado: dict, salida: str) -> int:
    medidas = resultado["medidas"]
    print("\n" + tabla(medidas))
    fallan = [m for m in medidas if m["motivos"]]
    print(f"\n{len(medidas) - len(fallan)} de {len(medidas)} cumplen el presupuesto "
          f"({resultado['presupuesto']['ms']} ms, {resultado['presupuesto']['consultas']} consultas).")
    for m in fallan:
        d = m.get("diagnostico") or {}
        print(f"\n- {m['url']}: {'; '.join(m['motivos'])}")
        for c in d.get("consultas_top", [])[:3]:
            print(f"    {c['veces']}× {c['ms_total']} ms {c['filas']} filas · {c['sql'][:160]}")
        for p in d.get("planes", []):
            print(f"    plan: {p}")
    if salida:
        Path(salida).write_text(json.dumps(resultado, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return 1 if fallan else 0


def _preparar(args, cfg: dict) -> dict:
    _comprobar_entorno()
    if not args.volcado:
        raise SystemExit("--volcado es obligatorio para preparar")
    estado = levantar(cfg)
    restaurar(estado, Path(args.volcado))
    migrar(estado)
    rol_de_aplicacion(estado)
    estado["volumen"] = multiplicar(estado, args.factor, args.factor_auditoria)
    estado["factor"] = args.factor
    ESTADO.write_text(json.dumps(estado), encoding="utf-8")
    return estado


def _presupuesto(args, cfg: dict) -> int:
    estado = _estado_guardado()
    resultado = medir_presupuesto(cfg, estado, args)
    resultado["factor"], resultado["volumen"] = estado.get("factor"), estado.get("volumen")
    return _informe(resultado, args.salida)


def demo(args) -> int:
    """`preparar`, `presupuesto`, `limpiar` y `demo` (las tres seguidas; `--conservar` deja la base)."""
    for flujo in (sys.stdout, sys.stderr):  # la consola de Windows no es UTF-8
        if hasattr(flujo, "reconfigure"):
            flujo.reconfigure(encoding="utf-8", errors="replace")
    cfg = cargar_config(Path(args.config))
    if args.estado:  # varios agentes a la vez: cada uno con su fichero de credenciales (y su --config de puertos)
        global ESTADO
        ESTADO = Path(args.estado)
    Path(args.registro_api).parent.mkdir(parents=True, exist_ok=True)
    if args.orden == "limpiar":
        limpiar_contenedores(cfg)
        return 0
    try:
        if args.orden in ("demo", "preparar"):
            _preparar(args, cfg)
            if args.orden == "preparar":
                return 0
        return _presupuesto(args, cfg)
    finally:
        if args.orden == "demo" and not args.conservar:
            limpiar_contenedores(cfg)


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
    for nombre in ("demo", "preparar", "presupuesto", "limpiar"):
        d = sub.add_parser(nombre)
        d.add_argument("--config", default=str(CONFIG), help="presupuesto, persona, peticiones y entorno")
        d.add_argument("--volcado", help="volcado de la demo (pg_dump -Fc)")
        d.add_argument("--factor", type=int, default=2, help="×N de la historia (1 = la demo tal cual)")
        d.add_argument("--factor-auditoria", type=int, help="×N solo para audit_logs (por defecto el --factor)")
        d.add_argument("--repeticiones", type=int, default=3)
        d.add_argument("--presupuesto-ms", type=int)
        d.add_argument("--presupuesto-consultas", type=int)
        d.add_argument("--con-cache", action="store_true", help="con la caché común (por defecto se mide en frío)")
        d.add_argument("--sin-explicar", action="store_true", help="sin pg_stat_statements ni planes de las que fallan")
        d.add_argument("--salida", default="", help="informe JSON")
        d.add_argument("--planes", help="fichero con los planes (auto_explain) de las que fallan")
        d.add_argument("--registro-api", default=str(RAIZ / "logs" / "volumen_demo_api.log"))
        d.add_argument("--respuestas", default="", help="carpeta donde guardar el cuerpo de la última respuesta")
        d.add_argument("--estado", default="", help="fichero con las credenciales de la base (por defecto en logs/)")
        d.add_argument("--conservar", action="store_true", help="con `demo`, no borrar los contenedores al acabar")
    args = p.parse_args(argv)
    if args.orden in ("demo", "preparar", "presupuesto", "limpiar"):
        return demo(args)
    return {"sembrar": sembrar, "medir": medir, "barrido": barrido}[args.orden](args)


if __name__ == "__main__":
    sys.exit(main())
