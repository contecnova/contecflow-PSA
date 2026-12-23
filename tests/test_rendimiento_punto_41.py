"""Rendimiento, punto 41 de PENDIENTE (casos 3, 4, 7, 8 y 5 de `docs/propuestas/RENDIMIENTO.md`).

Cada ruta o función arreglada queda aquí con su **tope de consultas** medido con un contador
`before_cursor_execute` sobre el motor de la suite, y con datos sembrados a dos volúmenes (2 y 8 de cada cosa):
el número de consultas **no puede crecer con los datos** (sin consultas por fila, semana o mes) y no puede pasar
de su techo. Las cifras antes/después están en `docs/propuestas/RENDIMIENTO.md` («Resultado del punto 41»).

Con `MEDIR41_VOLCADO=<carpeta>` cada caso guarda su respuesta (sin marcas de tiempo ni ids aleatorios) para
compararla byte a byte entre el código de antes y el de después (regla 2 del plan).
"""
from __future__ import annotations

import datetime as dt
import json
import os
import time
from pathlib import Path

import pytest
from sqlalchemy import JSON, Boolean, Date, DateTime, Enum, Float, Integer, Numeric
from sqlalchemy import event as sa_event
from sqlalchemy import inspect as sa_inspect

from tests.conftest import auth, engine

HOY = dt.date(2026, 6, 15)  # el día que fija `reloj_fijo`
pytestmark = pytest.mark.usefixtures("reloj_fijo")


# ── Semillas deterministas (mismos datos en cada pasada, para comparar respuestas) ──────────────

class _Sembrador:
    def __init__(self, db, pref):
        self.db = db
        self.n = 0
        self.pref = pref

    def nuevo(self, modelo, **campos):
        from app.services.settings_service.catalogos_de_clave import (
            _VIGILADOS,
            CATALOGOS,
        )
        claves = {atr: CATALOGOS[cat][1][0][0] for _m, nombre, atr, cat in _VIGILADOS if nombre == modelo.__name__}
        for col in sa_inspect(modelo).columns:
            if col.key in campos:
                continue
            if col.key in claves and not col.nullable:
                campos[col.key] = claves[col.key]
                continue
            if col.nullable or col.default is not None or col.server_default is not None or col.foreign_keys:
                continue
            self.n += 1
            t = col.type
            if col.primary_key:
                if not isinstance(t, Integer):
                    campos[col.key] = f"p41-{self.pref}{modelo.__tablename__}-{self.n}"
                continue
            if isinstance(t, Enum):
                campos[col.key] = list(t.enum_class)[0] if t.enum_class else t.enums[0]
            elif isinstance(t, Boolean):
                campos[col.key] = False
            elif isinstance(t, Integer):
                campos[col.key] = 1
            elif isinstance(t, (Float, Numeric)):
                campos[col.key] = 1.0
            elif isinstance(t, DateTime):
                campos[col.key] = dt.datetime.combine(HOY, dt.time(9, 0), tzinfo=dt.timezone.utc)
            elif isinstance(t, Date):
                campos[col.key] = HOY
            elif isinstance(t, JSON):
                campos[col.key] = {}
            else:
                campos[col.key] = f"v{self.pref}{self.n}"
        atributos = set(sa_inspect(modelo).attrs.keys())
        fila = modelo(**{k: v for k, v in campos.items() if k in atributos})
        self.db.add(fila)
        self.db.flush()
        return fila


def sembrar(db, n: int, pref: str = "a") -> dict:
    """`n` personas, proyectos (con `n` tareas e imputaciones en 8 semanas), tickets, entradas de ingresos,
    reservas, planes de capacidad y un cliente con `n` licencias y contratos enlazados."""
    from app.models.clients import Client
    from app.models.imputation import Imputation
    from app.models.project import Project
    from app.models.task import Task
    from tests.conftest import usuario_de_prueba
    s = _Sembrador(db, pref)
    personas = [usuario_de_prueba(db, f"p41-{pref}u{i}", 1) for i in range(n)]
    for i, u in enumerate(personas):
        u.full_name = f"Persona {pref}{i}"
        u.weekly_capacity_hours = None if i % 2 else 40.0  # sin la suya: la de la empresa (ajuste)
    cliente = db.get(Client, "p41-cliente") or s.nuevo(Client, id="p41-cliente", name="Cliente 41",
                                                       created_by="admin-test-id", is_active=True)
    proyectos = []
    for i in range(n):
        p = s.nuevo(Project, id=f"p41-{s.pref}proy-{i}", name=f"Proyecto {s.pref}{i}", code=f"P41-{s.pref}{i}", owner_id="pm-test-id",
                    client_id=cliente.id, budget_amount=1000.0 * (i + 1), start_date=HOY - dt.timedelta(days=60),
                    end_date_planned=HOY + dt.timedelta(days=7 * i))
        proyectos.append(p)
        for j in range(n):
            t = s.nuevo(Task, id=f"p41-{s.pref}t-{i}-{j}", title=f"T{j}", project_id=p.id,
                        assignee_id=personas[j % n].id, reporter_id="pm-test-id",
                        status="done" if j % 3 == 0 else "todo", due_date=HOY - dt.timedelta(days=j),
                        issue_type="bug" if j % 4 == 1 else "task")
            for k in range(8):
                s.nuevo(Imputation, id=f"p41-{s.pref}i-{i}-{j}-{k}", user_id=personas[(j + k) % n].id, project_id=p.id,
                        task_id=t.id, date=HOY - dt.timedelta(days=7 * k + j % 5), hours=1.0 + (k % 4) * 2.5)
    for k in range(4):  # una persona sobrecargada en las 4 últimas semanas (la rama de agotamiento del Oracle)
        for d in range(5):
            s.nuevo(Imputation, id=f"p41-{s.pref}sob-{k}-{d}", user_id=personas[0].id, project_id=proyectos[0].id,
                    date=HOY - dt.timedelta(days=7 * k + d), hours=11.0)
    _sembrar_salud(s, proyectos, cliente)
    _sembrar_previsiones(s, proyectos)
    _sembrar_tickets(s, n, proyectos, cliente, personas)
    _sembrar_ingresos(s, n, proyectos)
    _sembrar_reservas(s, n, proyectos, personas)
    _sembrar_enlaces(s, n, cliente, proyectos)
    db.commit()
    return {"cliente": cliente.id, "proyecto": proyectos[0].id, "proyectos": [p.id for p in proyectos],
            "personas": [u.id for u in personas]}


def _sembrar_salud(s, proyectos, cliente):
    """Presupuestos con partidas (la mitad de los proyectos) y dos NPS del cliente: las ramas de la salud."""
    from app.models.mfa import Budget, BudgetLine
    from app.models.nps import ClientHealthSnapshot
    for i, p in enumerate(proyectos):
        p.budget_hours = 30.0 * (i + 1)
        if i % 2 == 0:
            b = s.nuevo(Budget, id=f"p41-{s.pref}bud-{i}", name=f"Presupuesto {i}", year=HOY.year, project_id=p.id,
                        ambito="proyecto")
            s.nuevo(BudgetLine, id=f"p41-{s.pref}bl-{i}", budget_id=b.id, tipo="personal", descripcion="Partida",
                    importe=500.0)
    for k, nota in enumerate((60.0, 82.0)):
        s.nuevo(ClientHealthSnapshot, client_id=cliente.id, health_score=nota,
                snapshot_at=dt.datetime(2026, 1, 1 + k, tzinfo=dt.timezone.utc))


def _sembrar_previsiones(s, proyectos):
    from app.models.enterprise import RevenueForecast
    for i, p in enumerate(proyectos):
        for mes in (1, 2, 3):
            s.nuevo(RevenueForecast, id=f"p41-{s.pref}rf-{i}-{mes}", project_id=p.id, year=HOY.year, month=mes,
                    revenue_planned=100.0 * mes, revenue_actual=90.0 * mes, revenue_forecast=95.0 * mes,
                    cost_planned=50.0, cost_actual=40.0, hours_planned=10.0, hours_actual=8.0)


def _sembrar_tickets(s, n, proyectos, cliente, personas):
    from app.models.service_desk.tickets import Ticket
    ahora = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    for i in range(n):
        s.nuevo(Ticket, id=f"p41-{s.pref}tk-{i}", number=f"TK-41-{s.pref}{i}", title=f"Ticket {i}", project_id=proyectos[i].id,
                client_id=cliente.id, requester_user_id="dev-test-id",
                assigned_to_user_id=personas[i].id if i % 2 else None,
                status="in_progress" if i % 3 else "resolved", priority=["p1_critical", "p2_high", "p3_medium", "p4_low"][i % 4],
                created_at=ahora - dt.timedelta(hours=5 * i + 1),
                sla_resolution_due=ahora + dt.timedelta(hours=3 * i - 4),
                resolved_at=ahora - dt.timedelta(hours=1) if i % 3 == 0 else None)


def _sembrar_ingresos(s, n, proyectos):
    from app.models.revenue import EntryType, RevenueContract, RevenueEntry
    tipos = list(EntryType)
    for i, p in enumerate(proyectos):
        contrato = s.nuevo(RevenueContract, id=f"p41-{s.pref}rc-{i}", project_id=p.id,
                           contract_value=10000.0, is_active=True)
        for mes in range(1, 7):
            s.nuevo(RevenueEntry, id=f"p41-{s.pref}re-{i}-{mes}", rev_contract_id=contrato.id,
                    entry_type=tipos[(i + mes) % len(tipos)], amount=100.0 + i * 10 + mes,
                    period_year=HOY.year, period_month=mes + i % 6)


def _sembrar_reservas(s, n, proyectos, personas):
    from app.models.bookings import BookingType, ResourceBooking
    from app.models.financial import CapacityPlan
    lunes = HOY - dt.timedelta(days=HOY.weekday())
    for i, u in enumerate(personas):
        for k in range(3):
            s.nuevo(ResourceBooking, id=f"p41-{s.pref}rb-{i}-{k}", user_id=u.id, project_id=proyectos[(i + k) % n].id,
                    booking_type=BookingType.hard if k % 2 == 0 else list(BookingType)[-1],
                    start_date=lunes + dt.timedelta(days=7 * k), end_date=lunes + dt.timedelta(days=7 * k + 9),
                    hours_per_day=2.0 + k)
            s.nuevo(CapacityPlan, id=f"p41-{s.pref}cp-{i}-{k}", user_id=u.id, project_id=proyectos[(i + k) % n].id,
                    week_start=lunes + dt.timedelta(days=7 * k), planned_hours=10.0 + k)


def _sembrar_enlaces(s, n, cliente, proyectos):
    from app.models.alm import ALMLicense
    from app.models.clients import ClientContractLink, ClientLicenseLink
    from app.models.enterprise import Subcontractor
    from app.models.pipeline import Contract
    proveedor = s.nuevo(Subcontractor, id=f"p41-{s.pref}sub", name="Proveedor 41", code=f"SUB-P41{s.pref}", roles=["fabricante"])
    for i in range(n):
        lic = s.nuevo(ALMLicense, id=f"p41-{s.pref}lic-{i}", name=f"Licencia {i}", vendor_id=proveedor.id,
                      expiry_date=HOY + dt.timedelta(days=20 * (i + 1)))
        s.nuevo(ClientLicenseLink, id=f"p41-{s.pref}cll-{i}", license_id=lic.id, client_id=cliente.id, is_active=True)
        con = s.nuevo(Contract, id=f"p41-{s.pref}con-{i}", client_name="Cliente 41", total_amount=500.0 * (i + 1),
                    project_id=proyectos[i].id)
        s.nuevo(ClientContractLink, id=f"p41-{s.pref}ccl-{i}", contract_id=con.id, client_id=cliente.id, is_active=True)


# ── Medida ────────────────────────────────────────────────────────────────────

#: Claves que cambian en cada ejecución (hora, ids aleatorios, tiempos): fuera de la comparación.
_VOLATILES = {"generated_at", "timestamp", "pregunta_id", "ms", "frescura", "recibo", "id_de_recibo", "session_id",
              "message_id", "id",
              "created_at", "linked_at", "cargado_en"}


def _sin_volatiles(x):
    if isinstance(x, dict):
        return {k: _sin_volatiles(v) for k, v in x.items() if k not in _VOLATILES}
    if isinstance(x, list):
        return [_sin_volatiles(v) for v in x]
    return x


def volcar(nombre: str, datos) -> None:
    carpeta = os.environ.get("MEDIR41_VOLCADO")
    if carpeta:
        Path(carpeta).mkdir(parents=True, exist_ok=True)
        Path(carpeta, f"{nombre}.json").write_text(
            json.dumps(_sin_volatiles(datos), sort_keys=True, ensure_ascii=False, indent=1, default=str),
            encoding="utf-8")   # 10-12-2026: en Windows, sin esto, UnicodeEncodeError con emojis o flechas


def contar(funcion):
    """(consultas, segundos, resultado) de `funcion()`."""
    cuenta = {"n": 0}

    def _sumar(*_a, **_k):
        cuenta["n"] += 1

    sa_event.listen(engine, "before_cursor_execute", _sumar)
    t = time.perf_counter()
    try:
        r = funcion()
    finally:
        sa_event.remove(engine, "before_cursor_execute", _sumar)
    return cuenta["n"], time.perf_counter() - t, r


def medir_ruta(client, metodo, ruta, cabeceras, **kw):
    getattr(client, metodo)(ruta, headers=cabeceras, **kw)  # la primera calienta las cachés de ajustes
    from app.services import dashboard_service
    dashboard_service.vaciar_cache_del_panel()  # el panel se mide sin su caché (en frío; PENDIENTE 78: caché común)
    n, seg, r = contar(lambda: getattr(client, metodo)(ruta, headers=cabeceras, **kw))
    assert r.status_code == 200, f"{ruta}: {r.status_code} {r.text[:300]}"
    return n, seg, r.json()


def informar(caso: str, medidas: list) -> None:
    linea = f"{caso}: " + " | ".join(f"n={v}: {q} consultas {s * 1000:.0f} ms" for v, q, s in medidas)
    carpeta = os.environ.get("MEDIR41_VOLCADO")
    if carpeta:
        with open(Path(carpeta, "medidas.txt"), "a", encoding="utf-8") as f:
            f.write(linea + "\n")


# PENDIENTE 7b (09-12-2026, `app/api/v1/ruta_rgpd.py` y `app/services/rgpd_tratamiento.py`): toda lectura de
# analítica de personas y la IA consultan quién está fuera del tratamiento: 2 consultas fijas más (`rgpd_limitaciones`
# y el ajuste de consentimiento expreso), que no crecen con los datos. Ya incluidas en los techos de capacidad, utilización, horas por semana, panel
# (indicadores y salud), asistente del portal y motor (consultar, carga semanal y productividad); las cifras de
# los comentarios son las del 41, sin ellas.

# ── Casos 4, 7 y 8: rutas ──────────────────────────────────────────────────────

#: (nombre, método, ruta, techo de consultas con el volumen mayor). Antes → después, con 2 → 8 de cada cosa.
RUTAS = [
    # Caso 8, capacidad: utilización avanzada 48 → 84 consultas antes (2 + semanas por persona), 8 → 8 después.
    # La vista y la disponibilidad ya no crecían (la capacidad sale de la caché de ajustes); ahora se calcula una
    # vez por persona y no una por semana: 7 y 6 consultas, igual que antes.
    ("capacidad_vista", "get", "/api/v1/capacity/overview?weeks=8", 9),
    ("capacidad_disponible", "get", "/api/v1/capacity/availability?weeks=4", 8),
    ("utilizacion_avanzada", "get", "/api/v1/analytics/utilization/advanced?weeks_ahead=4", 10),
    # Caso 7, agregados por semana o mes. Horas por semana: 16 consultas (una por semana) → 5 (`CASE` + GROUP BY).
    # ASC 606: 18 (una por mes) → 7. Wallboard ITSM: 8 → 10 antes (el asignado, uno por agente) → 7 fijas.
    # Panel SLA y antigüedad: mismas consultas (6 y 5), pero solo las columnas que usan, no la fila entera.
    ("horas_por_semana", "get", "/api/v1/analytics/hours_by_week?weeks=12", 7),
    ("ingresos_asc606", "get", "/api/v1/revenue-recognition/dashboard", 7),
    ("sla_panel", "get", "/api/v1/billing-reports/itsm-metrics/sla-dashboard", 6),
    ("itsm_antiguedad", "get", "/api/v1/bookings/itsm/aging", 5),
    ("itsm_wallboard", "get", "/api/v1/bookings/itsm/wallboard", 7),
    # Caso 4, pantallas pesadas. Ficha de cliente 22 → 34 antes (licencias y contratos enlazados, uno a uno) → 20;
    # sus licencias 7 → 13 → 6, sus contratos 8 → 14 → 7, su vista 360 15 → 21 → 14. Salud de la cartera
    # 28 → 94 (unas 9 consultas por proyecto) → 11; la de un proyecto 20 → 14. Los indicadores del panel (15, en
    # frío), la salud del panel (5) y los ingresos de la cartera (6) no crecían: quedan vigilados.
    ("ficha_cliente", "get", "/api/v1/clients/{cliente}", 20),
    ("cliente_licencias", "get", "/api/v1/clients/{cliente}/licenses", 6),
    ("cliente_contratos", "get", "/api/v1/clients/{cliente}/contracts", 7),
    ("cliente_360", "get", "/api/v1/clients/{cliente}/360", 14),
    ("salud_cartera", "get", "/api/v1/activity/projects/health/portfolio", 11),
    ("salud_proyecto", "get", "/api/v1/activity/projects/{proyecto}/health", 14),
    ("panel_kpis", "get", "/api/v1/dashboard/kpis", 17),
    ("panel_salud_proyectos", "get", "/api/v1/dashboard/projects-health", 7),
    ("ingresos_cartera", "get", "/api/v1/enterprise/revenue-forecast/portfolio", 6),
]


@pytest.mark.parametrize("nombre,metodo,ruta,techo", RUTAS, ids=[r[0] for r in RUTAS])
def test_la_ruta_no_crece_con_los_datos(nombre, metodo, ruta, techo, client, admin_token, db):
    cabeceras = auth(admin_token)
    medidas = []
    ctx = sembrar(db, 2, "a")
    for n, pref in ((2, None), (8, "b")):
        if pref:
            sembrar(db, 6, pref)
        q, seg, cuerpo = medir_ruta(client, metodo, ruta.format(**ctx), cabeceras)
        medidas.append((n, q, seg))
    volcar(nombre, cuerpo)
    informar(nombre, medidas)
    assert medidas[0][1] == medidas[1][1], f"{nombre}: {medidas[0][1]} consultas con 2 y {medidas[1][1]} con 8"
    assert medidas[1][1] <= techo, f"{nombre}: {medidas[1][1]} consultas, techo {techo}"


# ── Caso 4: catálogo de servicio y portal del cliente ──────────────────────────────────────────

def _sembrar_catalogo(db, n: int, pref: str) -> None:
    from app.models.service_desk.catalog import ServiceCategory, ServiceItem
    s = _Sembrador(db, pref)
    for i in range(n):
        c = s.nuevo(ServiceCategory, id=f"p41-{pref}cat-{i}", name=f"Categoría {pref}{i}", is_active=True,
                    sort_order=i)
        for j in range(3):
            s.nuevo(ServiceItem, id=f"p41-{pref}srv-{i}-{j}", category_id=c.id, name=f"Servicio {pref}{i}.{j}",
                    is_active=True, is_visible_to_clients=True, sort_order=j)
    db.commit()


def _cliente_del_portal(client, admin_token, proyectos: list, correo: str) -> None:
    """Un usuario del portal con esos proyectos, y su sesión (cookie) en `client`."""
    r = client.post("/api/v1/portal/clients", headers=auth(admin_token), json={
        "project_ids": proyectos, "full_name": "Cliente Portal 41", "email": correo,
        "password": "ClientPass123!", "language": "es"})
    assert r.status_code == 200, r.text
    r = client.post("/api/v1/portal/auth/login", json={"email": correo, "password": "ClientPass123!"})
    assert r.status_code == 200, r.text


#: (nombre, método, ruta, cuerpo, techo con el volumen mayor) — con la sesión del cliente del portal (cookie).
#: Asistente del portal: 42 → 51 antes (tareas enteras de cada proyecto, con imputaciones y comentarios) → 36 fijas.
#: El catálogo de servicio (25) y el panel del portal (7) no crecían: quedan vigilados.
#: 10-12-2026: asistente 38 → 32. Sin proveedor de IA, `call_ai` consultaba `ai_providers` 6 veces (por defecto y por
#: estado, de la empresa y global, y otra vez para el respaldo) y `app_settings` 2 por la ruta por función: ahora 1 y 1
#: (`proveedores_disponibles`, una vez por llamada; `rutas_por_modulo`, empresa y global juntas). Se mide sin el modelo
#: local de imágenes (lo quita `tests/conftest.py`): con él, la búsqueda del índice suma la consulta por vector.
RUTAS_DEL_PORTAL = [
    ("portal_catalogo", "get", "/api/v1/sd/catalog", None, 25),
    ("portal_panel", "get", "/api/v1/portal/dashboard", None, 7),
    # PENDIENTE 91 (21-12-2026, MEDIDO): el asistente único del portal (soporte + cuenta + proyectos + base de
    # conocimiento) sustituye a los tres anteriores. Primera medida 104: la empresa del cliente se leía 6 veces, las
    # políticas de IA 6 y, sin proveedor, cada una de las tres llamadas repetía gobierno, auditoría y gasto. Con las
    # dos cosas guardadas en la petición y sin repetir llamadas sin proveedor, 72, iguales con 2 y con 8 proyectos.
    # Unas 30 son las tarjetas de la cuenta (presupuesto, costes, hitos, aprobaciones), las mismas que antes.
    # PENDIENTE 93 (21-12-2026, MEDIDO): 72 → 34, iguales con 2 y con 8 proyectos (143/135 ms). Una sola llamada a la
    # IA por pregunta (aquí sin proveedor: un intento) en vez de tres, y solo la herramienta que toca («¿cómo va mi
    # proyecto?» = `cuenta_proyectos`; ni incidencias, ni aprobaciones, ni valor con su semáforo y facturas). Sigue por
    # encima de la norma de 30 (34). Desglosado y bajado a 30 (MEDIDO): los proyectos del cliente se cargaban 3 veces
    # con sus fases (las confirmaciones intermedias lo caducan; ahora `comun.ids_de_proyectos`, una vez por petición)
    # y, tras confirmar, leer los ids volvía a cargar la sesión y el mensaje. Quedan: sesión e historial, guardar los
    # dos mensajes, auditoría con su cadena HMAC, el intento de IA y la traducción de las reglas.
    ("portal_asistente", "post", "/api/v1/portal/asistente", {"mensaje": "¿Cómo va mi proyecto?"}, 30),
]


@pytest.mark.parametrize("nombre,metodo,ruta,cuerpo,techo", RUTAS_DEL_PORTAL, ids=[r[0] for r in RUTAS_DEL_PORTAL])
def test_el_portal_no_crece_con_los_datos(nombre, metodo, ruta, cuerpo, techo, client, admin_token, db, monkeypatch):
    # 10-12-2026: la cifra no depende de lo que corrió antes en el proceso: sin modelo local de imágenes (si un test
    # anterior lo dejó cargado, la búsqueda del asistente suma su consulta por vector).
    monkeypatch.setattr("app.services.conocimiento.vectores._modelo_de_imagen", lambda nombre: None)
    kw = {"json": cuerpo} if cuerpo is not None else {}
    medidas = []
    proyectos: list = []
    for n, pref in ((2, "a"), (8, "b")):
        proyectos += sembrar(db, 2 if pref == "a" else 6, pref)["proyectos"]
        _sembrar_catalogo(db, 2 if pref == "a" else 6, pref)
        # Volumen 2: un cliente con 2 proyectos; volumen 8: otro con los 8 (el asistente lee hasta 5).
        _cliente_del_portal(client, admin_token, list(proyectos), f"portal41{pref}@test.com")
        q, seg, datos = medir_ruta(client, metodo, ruta, {}, **kw)
        medidas.append((n, q, seg))
    volcar(nombre, datos)
    informar(nombre, medidas)
    assert medidas[0][1] == medidas[1][1], f"{nombre}: {medidas[0][1]} consultas con 2 y {medidas[1][1]} con 8"
    assert medidas[1][1] <= techo, f"{nombre}: {medidas[1][1]} consultas, techo {techo}"


# ── Caso 3: motor analítico (coste por métrica de un panel) ────────────────────────────────────

from tests.test_motor_analitico_f1 import motor  # noqa: E402,F401  (fixture: imputaciones, vistas y capa semántica)
from tests.test_motor_analitico_f2 import _certificar, ajustes_f2  # noqa: E402,F401

#: (nombre, método, ruta, cuerpo, techo). Consulta gobernada de una métrica del catálogo: 24 consultas antes (el
#: catálogo de la empresa leído dos veces, la comprobación de siembra y la pregunta, el recibo y la métrica releídos
#: tras confirmar) → 17. Las métricas del panel de BI (`/analytics/query`, sin su caché de respuesta) no crecían
#: (9 y 19, lecturas en lote del horario): quedan vigiladas.
#: 23-12-2026 (PENDIENTE 128, MEDIDO): 19 → 20. La fila de auditoría se encadena al confirmar; aquí la ruta la vuelca
#: antes (necesita el id de la pregunta para el recibo), así que el commit añade un `UPDATE` de la cadena (uno por
#: empresa y transacción, en lote). Las filas aún sin volcar se insertan ya encadenadas, sin consulta de más.
RUTAS_DEL_MOTOR = [
    ("motor_consultar", "post", "/api/v1/analitica/metricas/horas_imputadas/consultar",
     {"consulta": {"metric": "horas_imputadas"}}, 20),
    ("bi_carga_semanal", "get", "/api/v1/analytics/query/load_by_week?no_cache=true", None, 11),
    ("bi_productividad", "get", "/api/v1/analytics/query/productivity_by_person?no_cache=true", None, 21),
]


@pytest.mark.parametrize("nombre,metodo,ruta,cuerpo,techo", RUTAS_DEL_MOTOR, ids=[r[0] for r in RUTAS_DEL_MOTOR])
def test_el_coste_por_metrica_no_crece(nombre, metodo, ruta, cuerpo, techo, client, admin_token, motor,  # noqa: F811
                                       ajustes_f2):  # noqa: F811
    _certificar(motor)
    cabeceras = auth(admin_token)
    kw = {"json": cuerpo} if cuerpo is not None else {}
    medidas = []
    for n, pref in ((2, "a"), (8, "b")):
        sembrar(motor, 2 if pref == "a" else 6, pref)
        q, seg, datos = medir_ruta(client, metodo, ruta, cabeceras, **kw)
        medidas.append((n, q, seg))
    volcar(nombre, datos)
    informar(nombre, medidas)
    assert medidas[0][1] == medidas[1][1], f"{nombre}: {medidas[0][1]} consultas con 2 y {medidas[1][1]} con 8"
    assert medidas[1][1] <= techo, f"{nombre}: {medidas[1][1]} consultas, techo {techo}"


# ── Caso 5: módulos de IA con 1 + N ───────────────────────────────────────────────────────────

def _usuario(db, uid="admin-test-id"):
    from app.models.user import User
    return db.get(User, uid)


def _predicciones(db) -> list:
    from app.models.ai_chat import AIPrediction
    return sorted(([p.prediction_type, p.entity_id, p.probability, p.severity, p.title, p.explanation,
                    p.recommended_action, p.features_used] for p in db.query(AIPrediction).all()),
                  key=lambda f: (f[0], f[1]))


def _oracle(db):
    from app.services.ai_modules.oracle import run_oracle_analysis
    r = run_oracle_analysis(db, _usuario(db))
    return {"alerts": r["alerts"], "predicciones": _predicciones(db)}


def _voz(db):
    from app.services.ai_modules.voice import _voice_handle_get_summary
    salida: dict = {}
    _voice_handle_get_summary(db, _usuario(db), {"project_name": "Proyecto a0"}, salida)
    return salida


def _herramienta(nombre, entrada):
    def llamar(db):
        from app.services.ai_chat.tool_execution import projects, resources
        modulo = projects if nombre == "_get_project_status" else resources
        return getattr(modulo, nombre)(entrada, db, _usuario(db), dt.datetime.now(dt.timezone.utc), True)
    return llamar


def _datos_del_portal(db):
    from app.models.client_portal import ClientUser
    from app.services.ai_modules.client_portal import get_client_project_data
    return get_client_project_data(db.query(ClientUser).first(), db)


#: (nombre, función(db) -> resultado comparable, techo de consultas con el volumen mayor). Antes → después (2 → 8):
#: Oracle 62 → 163 (tareas, horas y coste interno por proyecto, cuatro semanas por persona, la predicción vigente
#: y el idioma de cada alerta) → 14 fijas; disponibilidad de Nexus 9 → 15 (horas por persona) → 3; estado de
#: proyecto de Nexus 9 → 7 y resumen por voz 8 → 6 (tareas contadas en SQL, no cargadas con sus imputaciones).
FUNCIONES_DE_IA = [
    ("ia_oracle", _oracle, 14),
    ("ia_voz_resumen", _voz, 6),
    ("ia_estado_de_proyecto", _herramienta("_get_project_status", {"project_id": "p41-aproy-0"}), 7),
    ("ia_disponibilidad", _herramienta("_get_resource_availability", {}), 3),
]


@pytest.mark.parametrize("nombre,funcion,techo", FUNCIONES_DE_IA, ids=[f[0] for f in FUNCIONES_DE_IA])
def test_la_ia_no_hace_una_consulta_por_elemento(nombre, funcion, techo, db):
    from app.db.contexto_de_tenant import con_empresa
    medidas = []
    with con_empresa(db, "1"):
        for n, pref in ((2, "a"), (8, "b")):
            sembrar(db, 2 if pref == "a" else 6, pref)
            funcion(db)  # calienta las cachés de ajustes
            db.rollback()
            q, seg, datos = contar(lambda: funcion(db))
            medidas.append((n, q, seg))
            db.rollback()
    volcar(nombre, datos)
    informar(nombre, medidas)
    assert medidas[0][1] == medidas[1][1], f"{nombre}: {medidas[0][1]} consultas con 2 y {medidas[1][1]} con 8"
    assert medidas[1][1] <= techo, f"{nombre}: {medidas[1][1]} consultas, techo {techo}"


def test_contar_tareas_da_lo_mismo_que_contarlas_en_memoria(db):
    """El recuento en SQL que sustituye a cargar las tareas (portal, voz, Nexus) da lo mismo que el de antes."""
    from app.models.task import Task
    from app.services.project_service import contar_tareas
    ctx = sembrar(db, 3, "a")
    hoy = HOY
    cuentas = contar_tareas(db, ctx["proyectos"], hoy)
    for pid in ctx["proyectos"]:
        tareas = db.query(Task).filter(Task.project_id == pid).all()
        antes = {"total": len(tareas), "hechas": sum(1 for t in tareas if t.status == "done"),
                 "vencidas": sum(1 for t in tareas if t.status != "done" and t.due_date and t.due_date < hoy)}
        assert cuentas[pid] == antes
    assert contar_tareas(db, []) == {}
