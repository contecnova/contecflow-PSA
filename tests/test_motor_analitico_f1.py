"""Motor analítico, fase F1: núcleo backend (29-11-2026, docs/MOTOR_ANALITICO.md).

Escritos sin ejecutar (se ejecutan en la prueba general). Cubren:

- defensas del SQL (política sqlglot): solo lectura, solo vistas permitidas, filtro de
  empresa reescrito en TODA referencia, columnas sensibles por capacidad, alcance, LIMIT;
- compilador de métricas: determinismo, dimensiones declaradas, uniones seguras,
  valores como literales, ventana temporal;
- enrutador PostgreSQL / DuckDB (D1): reglas de frescura, volumen, ventana y preferencia;
- recibos Ed25519: firma, verificación, manipulación, huella estable entre motores;
- aislamiento entre empresas en los DOS motores (base principal y almacén DuckDB por
  empresa), y misma cifra en los dos;
- certificación D9 (solo administración, nunca quien la creó, con ensayo);
- auditoría de rechazos, SQL libre apagable por empresa, RGPD y retención;
- guardas por capacidad de la API y migración 215 (padre, idempotencia, únicos por empresa).
"""
from __future__ import annotations

import base64
import os
import re
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest

from app.core.errores import ErrorDeDominio
from tests.conftest import auth

RAIZ = Path(__file__).resolve().parents[1]
ORG_A = "org-a-test"
ORG_B = "org-b-test"

sqlglot = pytest.importorskip("sqlglot")


# ── Utilidades ───────────────────────────────────────────────────────────────

def _esquema():
    from app.services.analitica.catalogo.esquema import desde_semilla
    from app.services.analitica.catalogo.vistas import semilla
    return desde_semilla(semilla("entidades"))


def _contexto(caps=frozenset({"costes.ver", "analitica.datos_personales"}), alcance=None, org=ORG_A, filas=100):
    from app.services.analitica.sql.politica import Alcance, contexto_de
    return contexto_de(_esquema(), org, set(caps), alcance or Alcance(total=True), filas)


def _aplicar(sql, **kw):
    from app.services.analitica.sql.politica import aplicar
    contexto = kw.pop("contexto", None) or _contexto()
    return aplicar(sql, contexto, **kw)


def _rechaza(sql, codigo=None, **kw):
    with pytest.raises(ErrorDeDominio) as e:
        _aplicar(sql, **kw)
    if codigo:
        assert e.value.code == codigo, (e.value.code, e.value.detail)
    return e.value


# ── 1. Política del SQL ──────────────────────────────────────────────────────

@pytest.mark.parametrize("sql", [
    "DELETE FROM ana_v_imputaciones",
    "UPDATE ana_v_imputaciones SET horas = 0",
    "INSERT INTO ana_v_imputaciones (horas) VALUES (1)",
    "DROP VIEW ana_v_imputaciones",
    "CREATE TABLE x AS SELECT * FROM ana_v_imputaciones",
    "SELECT * INTO copia FROM ana_v_imputaciones",
    "SELECT 1 FROM ana_v_imputaciones; DELETE FROM ana_v_imputaciones",
    "SELECT horas FROM ana_v_imputaciones -- comentario",
    "SELECT horas /* oculto */ FROM ana_v_imputaciones",
    "SELECT pg_sleep(10) FROM ana_v_imputaciones",
    "SELECT current_setting('app.tenant') FROM ana_v_imputaciones",
    "SELECT set_config('app.tenant', 'otra', true) FROM ana_v_imputaciones",
    "SELECT * FROM ana_v_imputaciones FOR UPDATE",
    "SELECT funcion_inventada(horas) FROM ana_v_imputaciones",
    "SET app.tenant = 'otra'",
    "COPY ana_v_imputaciones TO '/tmp/x'",
])
def test_politica_rechaza_lo_que_no_es_lectura_pura(sql):
    _rechaza(sql)


@pytest.mark.parametrize("sql", [
    "SELECT * FROM users",
    "SELECT * FROM imputations",
    "SELECT * FROM public.ana_v_imputaciones",
    "SELECT * FROM ana_v_no_existe",
])
def test_politica_solo_admite_vistas_activas_sin_esquema(sql):
    _rechaza(sql)


def test_politica_rechaza_una_cte_con_nombre_de_vista():
    _rechaza("WITH ana_v_proyectos AS (SELECT * FROM ana_v_imputaciones) SELECT * FROM ana_v_proyectos")


def test_politica_rechaza_empresa_no_valida():
    _rechaza("SELECT horas FROM ana_v_imputaciones", contexto=_contexto(org="x' OR '1'='1"),
             codigo="analitica_campo_no_valido")


def test_el_filtro_de_empresa_va_en_cada_referencia_a_una_vista():
    sql = ("WITH h AS (SELECT proyecto_id, SUM(horas) AS h FROM ana_v_imputaciones GROUP BY proyecto_id) "
           "SELECT p.nombre, h.h FROM ana_v_proyectos p JOIN h ON h.proyecto_id = p.id "
           "WHERE p.id IN (SELECT proyecto_id FROM ana_v_tareas) "
           "UNION ALL SELECT nombre, 0 FROM ana_v_proyectos")
    seguro = _aplicar(sql)
    referencias = 4   # imputaciones (CTE), proyectos (x2) y tareas (subconsulta)
    assert seguro.sql.count(f"organization_id = '{ORG_A}'") == referencias
    assert ORG_B not in seguro.sql
    assert set(seguro.vistas) == {"ana_v_imputaciones", "ana_v_proyectos", "ana_v_tareas"}


def test_un_filtro_a_otra_empresa_no_salta_el_reescrito():
    seguro = _aplicar(f"SELECT SUM(horas) FROM ana_v_imputaciones WHERE organization_id = '{ORG_B}'")
    # La condición de quien pregunta queda DENTRO de la vista ya filtrada por su empresa: 0 filas.
    assert f"organization_id = '{ORG_A}'" in seguro.sql


def test_columna_salarial_sin_capacidad_se_rechaza_y_no_existe_en_la_vista_envuelta():
    contexto = _contexto(caps=set())
    e = _rechaza("SELECT SUM(coste) FROM ana_v_imputaciones", contexto=contexto,
                 codigo="analitica_columna_no_permitida")
    assert e.status_code == 403
    _rechaza("SELECT i.coste FROM ana_v_imputaciones i", contexto=contexto, codigo="analitica_columna_no_permitida")
    seguro = _aplicar("SELECT * FROM ana_v_imputaciones", contexto=contexto)
    assert "coste" not in seguro.sql.lower()
    # Con la capacidad de costes, sí.
    assert "coste" in _aplicar("SELECT SUM(coste) FROM ana_v_imputaciones").sql


def test_columna_personal_pide_datos_personales():
    _rechaza("SELECT nombre FROM ana_v_personas", contexto=_contexto(caps={"costes.ver"}),
             codigo="analitica_columna_no_permitida")
    assert _aplicar("SELECT nombre FROM ana_v_personas")


def test_limit_forzado_al_maximo_de_la_empresa():
    assert "LIMIT 100" in _aplicar("SELECT horas FROM ana_v_imputaciones").sql
    assert "LIMIT 100" in _aplicar("SELECT horas FROM ana_v_imputaciones LIMIT 999999").sql
    assert "LIMIT 10" in _aplicar("SELECT horas FROM ana_v_imputaciones LIMIT 10").sql
    union = _aplicar("SELECT horas FROM ana_v_imputaciones UNION SELECT horas FROM ana_v_imputaciones").sql
    assert union.rstrip().endswith("LIMIT 100")


def test_alcance_propio_acota_por_proyecto_y_deja_fuera_lo_que_no_se_puede_acotar():
    from app.services.analitica.sql.politica import Alcance
    contexto = _contexto(alcance=Alcance(total=False, proyectos=("p1", "p2"), usuario_id="u1"))
    seguro = _aplicar("SELECT SUM(horas) FROM ana_v_imputaciones", contexto=contexto)
    assert "proyecto_id IN ('p1', 'p2')" in seguro.sql
    _rechaza("SELECT nombre FROM ana_v_clientes", contexto=contexto, codigo="analitica_fuera_de_alcance")
    sin_proyectos = _contexto(alcance=Alcance(total=False, proyectos=(), usuario_id="u1"))
    assert "1 = 0" in _aplicar("SELECT SUM(horas) FROM ana_v_imputaciones", contexto=sin_proyectos).sql
    # Personas solo se acota por usuario: se ve a sí misma.
    assert "id IN ('u1')" in _aplicar("SELECT departamento FROM ana_v_personas", contexto=contexto).sql


def test_la_politica_transpila_a_duckdb_con_el_mismo_filtro():
    seguro = _aplicar("SELECT DATE_TRUNC('month', fecha) AS m, SUM(horas) FROM ana_v_imputaciones GROUP BY 1",
                      escritura="duckdb")
    assert f"organization_id = '{ORG_A}'" in seguro.sql


def test_entidad_inactiva_no_se_consulta():
    from dataclasses import replace
    from app.services.analitica.catalogo.esquema import Esquema
    from app.services.analitica.sql.politica import Alcance, aplicar, contexto_de
    esquema = _esquema()
    entidades = dict(esquema.entidades)
    entidades["clientes"] = replace(entidades["clientes"], activa=False)
    contexto = contexto_de(Esquema(entidades, esquema.relaciones), ORG_A, set(), Alcance(), 100)
    with pytest.raises(ErrorDeDominio) as e:
        aplicar("SELECT nombre FROM ana_v_clientes", contexto)
    assert e.value.code == "analitica_vista_no_permitida"


# ── 2. Compilador de métricas ────────────────────────────────────────────────

def _definicion(clave="horas_imputadas"):
    from app.services.analitica.catalogo.vistas import semilla
    from app.services.analitica.metricas.modelo import definicion_de_semilla
    return definicion_de_semilla(next(m for m in semilla("metricas")["metricas"] if m["clave"] == clave))


def _compilar(consulta: dict, clave="horas_imputadas", dialecto="postgres"):
    from app.services.analitica.metricas.compilador import compilar
    from app.services.analitica.metricas.modelo import MetricQuery
    return compilar(_definicion(clave), MetricQuery(metric=clave, **consulta), _esquema(), dialecto=dialecto,
                    filas_max=500, hoy=date(2026, 11, 29))


def test_misma_intencion_mismo_sql_byte_a_byte():
    consulta = {"dimensions": ["proyectos.nombre"], "time": {"start": "2026-01-01", "end": "2026-03-31",
                                                             "granularity": "month"}}
    assert _compilar(consulta).sql == _compilar(dict(consulta)).sql


def test_dimension_no_declarada_y_union_que_duplicaria_se_rechazan():
    with pytest.raises(ErrorDeDominio) as e:
        _compilar({"dimensions": ["tarea_id"]})
    assert e.value.code == "analitica_metrica_no_valida"
    from app.services.analitica.metricas.modelo import DefinicionMetrica, MetricQuery
    from app.services.analitica.metricas.compilador import compilar
    inversa = DefinicionMetrica(clave="proyectos_con_horas", expresion="COUNT(*)", entidad_base="proyectos",
                                dimensiones=("imputaciones.tipo_trabajo",))
    with pytest.raises(ErrorDeDominio) as e:
        compilar(inversa, MetricQuery(metric="proyectos_con_horas", dimensions=["imputaciones.tipo_trabajo"]),
                 _esquema())
    assert "DUPLICAR" in str(e.value.detail).upper()


def test_union_segura_left_si_admite_nulos_e_inner_si_no():
    sql = _compilar({"dimensions": ["proyectos.nombre", "clientes.nombre"]}).sql
    assert "JOIN ana_v_proyectos" in sql and "LEFT JOIN ana_v_clientes" in sql
    assert "LEFT JOIN ana_v_proyectos" not in sql   # imputaciones.proyecto_id no admite nulos


def test_los_valores_entran_como_literales_y_el_sql_en_un_valor_se_rechaza():
    sql = _compilar({"filters": [{"column": "tipo_trabajo", "op": "eq", "values": ["x' OR '1'='1"]}]}).sql
    assert "'x'' OR ''1''=''1'" in sql
    with pytest.raises(ErrorDeDominio):
        _compilar({"filters": [{"column": "fecha", "op": "gte", "values": ["SELECT 1"]}]})
    with pytest.raises(ErrorDeDominio):
        _compilar({"filters": [{"column": "horas; DROP TABLE x", "op": "eq", "values": [1]}]})


def test_ventana_temporal_fin_inclusivo_y_formas_relativas():
    plan = _compilar({"time": {"start": "2026-01-01", "end": "2026-12-31"}})
    assert "'2027-01-01'" in plan.sql and plan.ventana == ("2026-01-01", "2027-01-01")
    relativo = _compilar({"time": {"start": "CURRENT_DATE - INTERVAL '30 days'"}})
    assert (date(2026, 11, 29) - timedelta(days=30)).isoformat() in relativo.sql


def test_compila_en_cada_dialecto_y_el_limite_no_pasa_del_maximo():
    for dialecto in ("postgres", "duckdb", "sqlite"):
        plan = _compilar({"time": {"granularity": "month"}, "limit": 0}, dialecto=dialecto)
        assert plan.limite == 500 and plan.dialecto == dialecto


def test_la_version_cambia_con_la_definicion_y_no_con_la_etiqueta():
    from dataclasses import replace
    from app.services.analitica.metricas.version import version_de
    d = _definicion()
    assert version_de(d) == version_de(replace(d))
    assert version_de(d) != version_de(replace(d, expresion="SUM(horas) * 2"))
    assert version_de(d) != version_de(replace(d, filtros_defecto={"facturable": True}))


# ── 3. Enrutador (D1) ────────────────────────────────────────────────────────

def _estado(clave="imputaciones", minutos=5, horas_completa=2, filas=1000, estado="ok"):
    from app.services.analitica.motor.enrutador import EstadoEntidad
    ahora = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
    return EstadoEntidad(clave, estado, ahora - timedelta(minutes=minutos), ahora - timedelta(hours=horas_completa),
                         filas)


def _decidir(entidades, ventana=None, **kw):
    from app.services.analitica.motor.enrutador import Umbrales, decidir
    umbrales = kw.pop("umbrales", Umbrales(umbral_filas=100000, umbral_dias=365))
    return decidir(entidades=entidades, ventana=ventana, umbrales=umbrales,
                   almacen_abrible=kw.pop("abrible", True), ahora=datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc),
                   **kw)


def test_por_defecto_postgres_en_directo():
    d = _decidir([_estado()])
    assert d.motor == "postgres" and d.motivo == "consulta_ligera" and d.como_dict()["en_directo"]


def test_almacen_desactivado_no_abrible_o_incompleto_va_a_postgres():
    from app.services.analitica.motor.enrutador import Umbrales
    assert _decidir([_estado(filas=10**7)], umbrales=Umbrales(activo=False)).motivo == "almacen_desactivado"
    assert _decidir([_estado(filas=10**7)], abrible=False).motivo == "almacen_no_disponible"
    assert _decidir([_estado(filas=10**7), _estado("proyectos", estado="error")]).motivo == "almacen_incompleto"


def test_volumen_va_al_almacen_si_esta_al_dia():
    d = _decidir([_estado(filas=500000)])
    assert d.motor == "duckdb" and d.motivo == "volumen" and not d.como_dict()["en_directo"]
    assert d.frescura == datetime(2026, 11, 29, 11, 55, tzinfo=timezone.utc)


def test_dato_reciente_con_almacen_desfasado_va_a_postgres():
    d = _decidir([_estado(minutos=180, filas=500000)])
    assert d.motor == "postgres" and d.motivo == "almacen_desfasado"
    # La frescura pedida por quien pregunta manda sobre la de la empresa.
    assert _decidir([_estado(minutos=30, filas=500000)], frescura_max_min=10).motivo == "almacen_desfasado"


def test_historico_usa_la_carga_completa_y_la_ventana_larga():
    ventana = ("2023-01-01", "2025-01-01")
    d = _decidir([_estado(minutos=600, horas_completa=3, filas=5000)], ventana)
    assert d.motor == "duckdb" and d.motivo == "ventana_larga"
    viejo = _decidir([_estado(minutos=600, horas_completa=48, filas=5000)], ventana)
    assert viejo.motor == "postgres" and viejo.motivo == "almacen_desfasado_historico"


def test_preferencias():
    assert _decidir([_estado(filas=10**7)], preferencia="postgres").motor == "postgres"
    assert _decidir([_estado()], preferencia="duckdb").motor == "duckdb"
    # Nunca se sirve un dato desfasado por preferencia.
    assert _decidir([_estado(minutos=500)], preferencia="duckdb").motor == "postgres"


# ── 4. Recibos ───────────────────────────────────────────────────────────────

def _clave():
    return base64.b64encode(os.urandom(32)).decode()


def test_recibo_firmado_se_verifica_y_detecta_manipulacion():
    from app.services.analitica.salida import recibos
    clave = _clave()
    payload = recibos.construir(org_id=ORG_A, usuario_id="u", pregunta="horas", modo="metric", sql="SELECT 1",
                                decision={"motor": "postgres"}, alcance={"tipo": "empresa"}, columnas=["v"],
                                filas=[[Decimal("12.50")]], metrica={"clave": "horas_imputadas", "version": "abc"})
    firma, kid = recibos.firmar(payload, clave)
    publica = recibos.clave_publica(clave)
    assert firma and kid == publica["kid"]
    assert recibos.verificar(payload, firma, publica["clave"])
    manipulado = {**payload, "resultado": {**payload["resultado"], "valor": 999}}
    assert not recibos.verificar(manipulado, firma, publica["clave"])
    assert payload["resultado"]["valor"] == 12.5


def test_recibo_sin_clave_va_con_firma_nula(monkeypatch):
    from app.core.config import settings
    from app.services.analitica.salida import recibos
    monkeypatch.setattr(settings, "ANALITICA_CLAVE_FIRMA", "")
    assert recibos.firmar({"a": 1}) == (None, None)
    assert recibos.clave_publica() is None


def test_huella_igual_en_los_dos_motores_y_sin_filas_en_el_recibo():
    from app.services.analitica.salida import recibos
    pg = recibos.huella_datos(["dia", "horas"], [[datetime(2026, 1, 1, tzinfo=timezone.utc), Decimal("8.0")]])
    duck = recibos.huella_datos(["DIA", "horas"], [[datetime(2026, 1, 1), 8.0]])
    assert pg["sha256"] == duck["sha256"] and pg["valor"] is None
    assert "filas" in pg and isinstance(pg["filas"], int)


# ── 5. Vistas y migración ────────────────────────────────────────────────────

def test_vistas_postgres_filtran_por_la_empresa_de_la_transaccion():
    from app.services.analitica.catalogo.vistas import ddl_de_vistas, vistas_de_semilla
    ddl = ddl_de_vistas("postgresql")
    creates = [s for s in ddl if s.startswith("CREATE VIEW")]
    assert len(creates) == len(vistas_de_semilla()) >= 7
    for s in creates:
        assert "security_barrier = true" in s
        assert "current_setting('app.tenant', true)" in s
        assert "email" not in s and "hashed_password" not in s


def test_migracion_215_encadenada_idempotente_y_con_unicos_por_empresa():
    texto = (RAIZ / "alembic" / "versions" / "215_motor_analitico.py").read_text(encoding="utf-8")
    assert 'revision = "215_motor_analitico"' in texto
    assert 'down_revision = "214_grabacion_con_consentimiento"' in texto
    assert "if tabla not in _tablas()" in texto and "def downgrade" in texto
    from app.models import analitica as m
    tablas = [m.AnaliticaEntidad, m.AnaliticaColumna, m.AnaliticaRelacion, m.AnaliticaGlosario, m.AnaliticaMetrica,
              m.AnaliticaConversacion, m.AnaliticaPregunta, m.AnaliticaRecibo, m.AnaliticaEjemplo,
              m.AnaliticaValoracion]
    assert len(tablas) == 10
    for t in tablas:
        assert t.__table__.c.organization_id.nullable is False, t.__tablename__
        for u in [c for c in t.__table__.constraints if c.__class__.__name__ == "UniqueConstraint"]:
            assert list(u.columns)[0].name == "organization_id", (t.__tablename__, u.name)


def test_retencion_y_bloqueo_legal_conocen_las_tablas_de_uso():
    from app.db.bloqueo_legal import TIPOS
    for clave in ("analitica_conversaciones", "analitica_preguntas", "analitica_valoraciones"):
        assert clave in TIPOS and "user_id" in TIPOS[clave].campos


def test_capacidades_nuevas_y_d9_solo_administracion():
    from app.core.capacidades import CAPACIDADES
    for c in ("analitica.preguntar", "analitica.metricas", "analitica.catalogo", "analitica.certificar",
              "analitica.datos_personales", "analitica.auditar"):
        assert c in CAPACIDADES
    assert CAPACIDADES["analitica.certificar"].roles == ("admin",)
    assert "subcontractor" not in CAPACIDADES["analitica.preguntar"].roles


def test_el_nombre_del_producto_de_origen_no_aparece_en_el_modulo():
    prohibido = re.compile("contec" + "intelligence", re.IGNORECASE)
    ficheros = list((RAIZ / "app" / "services" / "analitica").rglob("*.py")) + \
        list((RAIZ / "app" / "data" / "analitica").glob("*.yaml")) + \
        [RAIZ / "app" / "models" / "analitica.py", RAIZ / "app" / "api" / "v1" / "endpoints" / "analitica.py",
         RAIZ / "alembic" / "versions" / "215_motor_analitico.py", RAIZ / "docs" / "MOTOR_ANALITICO.md",
         Path(__file__)]
    assert [str(f) for f in ficheros if prohibido.search(f.read_text(encoding="utf-8"))] == []


# ── 6. Con base de datos: aislamiento, misma cifra, D9, auditoría, RGPD ─────

@pytest.fixture
def motor(db, seed_multitenant, tmp_path, monkeypatch):
    """Dos empresas con imputaciones, vistas creadas y capa semántica sembrada en las dos."""
    from app.core.config import settings
    from app.db.contexto_de_tenant import con_empresa
    from app.models.imputation import Imputation
    from app.services.analitica.catalogo import semilla, vistas
    monkeypatch.setattr(settings, "ANALITICA_ALMACEN_DIR", str(tmp_path / "almacen"))
    db.add_all([
        Imputation(organization_id=ORG_A, user_id="admin-test-id", project_id="project-a-test",
                   date=date(2026, 11, 2), hours=3.0, cost_amount=150, is_billable=True),
        Imputation(organization_id=ORG_A, user_id="admin-test-id", project_id="project-a-test",
                   date=date(2026, 11, 3), hours=5.0, cost_amount=250, is_billable=False),
        Imputation(organization_id=ORG_B, user_id="outsider-test-id", project_id="project-b-test",
                   date=date(2026, 11, 2), hours=100.0, cost_amount=9999, is_billable=True),
    ])
    db.commit()
    vistas.aplicar(db.connection())
    db.commit()
    for org in (ORG_A, ORG_B):
        with con_empresa(db, org):
            semilla.sincronizar_empresa(db, org)
            db.commit()
    return db


def _usuario(db, user_id):
    from app.models.user import User
    from app.db.session import sin_filtro_de_tenant
    with sin_filtro_de_tenant(db):
        return db.query(User).filter(User.id == user_id).first()


def test_aislamiento_en_la_base_principal(motor):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.analitica import servicio
    admin = _usuario(motor, "admin-test-id")
    with con_empresa(motor, ORG_A):
        r = servicio.ejecutar_sql(motor, admin, "SELECT SUM(horas) AS h FROM ana_v_imputaciones")
        assert r["filas"] == [[8.0]]
        intento = servicio.ejecutar_sql(
            motor, admin, f"SELECT COUNT(*) FROM ana_v_imputaciones WHERE organization_id = '{ORG_B}'")
        assert intento["filas"] == [[0]]
        assert r["motor"]["motor"] in ("sqlite", "postgres") and r["recibo"]["id"]


def test_aislamiento_por_alcance_dentro_de_la_empresa(motor):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.analitica import servicio
    empleado = _usuario(motor, "dev-test-id")   # sin proyectos propios ni analitica.ver
    with con_empresa(motor, ORG_A):
        r = servicio.ejecutar_sql(motor, empleado, "SELECT SUM(horas) FROM ana_v_imputaciones")
        assert r["filas"] in ([[None]], [])
        assert r["alcance"]["tipo"] == "propio"


def test_aislamiento_en_el_almacen_duckdb_y_misma_cifra_en_los_dos_motores(motor):
    pytest.importorskip("duckdb")
    import duckdb
    from app.db.contexto_de_tenant import con_empresa
    from app.services.analitica import servicio
    from app.services.analitica.metricas.modelo import MetricQuery
    from app.services.analitica.motor import almacen
    for org in (ORG_A, ORG_B):
        with con_empresa(motor, org):
            informe = almacen.cargar_empresa(motor, org, completa=True)
            assert informe["status"] == "ok", informe
    fichero_a, fichero_b = almacen.ruta(ORG_A), almacen.ruta(ORG_B)
    assert fichero_a != fichero_b and fichero_a.exists() and fichero_b.exists()
    c = duckdb.connect(str(fichero_a), read_only=True)
    try:
        assert c.execute("SELECT COUNT(*) FROM ana_v_imputaciones WHERE organization_id <> ?", [ORG_A]).fetchone()[0] == 0
        assert c.execute("SELECT SUM(horas) FROM ana_v_imputaciones").fetchone()[0] == 8.0
    finally:
        c.close()
    admin = _usuario(motor, "admin-test-id")
    with con_empresa(motor, ORG_A):
        directo = servicio.consultar_metrica(motor, admin, "horas_imputadas", MetricQuery(metric="horas_imputadas"),
                                             preferencia="postgres")
        almacen_r = servicio.consultar_metrica(motor, admin, "horas_imputadas", MetricQuery(metric="horas_imputadas"),
                                               preferencia="duckdb")
    assert almacen_r["motor"]["motor"] == "duckdb" and almacen_r["motor"]["frescura"]
    assert directo["motor"]["en_directo"] and not almacen_r["motor"]["en_directo"]
    assert directo["filas"] == almacen_r["filas"] == [[8.0]]
    from app.models.analitica import AnaliticaRecibo
    huellas = {r.huella_datos for r in motor.query(AnaliticaRecibo).filter(
        AnaliticaRecibo.id.in_([directo["recibo"]["id"], almacen_r["recibo"]["id"]]))}
    assert len(huellas) == 1


def test_certificacion_d9_sod_y_ensayo(motor):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.user import User, UserRole, UserStatus
    from app.services.analitica.gobierno.alcance import capacidades
    from app.services.analitica.metricas import gobierno
    admin = _usuario(motor, "admin-test-id")
    pm = _usuario(motor, "pm-test-id")
    otro = User(id="admin2-test-id", username="admin2", email="admin2@contecflow.com", full_name="Admin Dos",
                role=UserRole.admin, status=UserStatus.active, is_active=True, organization_id=ORG_A)
    motor.add(otro)
    motor.commit()
    with con_empresa(motor, ORG_A):
        gobierno.crear(motor, admin, ORG_A, {"clave": "horas_extra_total", "tipo": "declarativa",
                                            "entidad_base": "imputaciones", "expresion": "SUM(horas)",
                                            "dimensiones": ["proyecto_id"]})
        with pytest.raises(ErrorDeDominio) as e:
            gobierno.certificar(motor, otro, ORG_A, "horas_extra_total", capacidades(motor, otro))
        assert e.value.code == "analitica_metrica_sin_ensayo"
        gobierno.ensayar(motor, admin, ORG_A, "horas_extra_total", capacidades(motor, admin))
        with pytest.raises(ErrorDeDominio) as e:
            gobierno.certificar(motor, admin, ORG_A, "horas_extra_total", capacidades(motor, admin))
        assert e.value.code == "analitica_sod_certificacion"
        with pytest.raises(ErrorDeDominio) as e:
            gobierno.certificar(motor, pm, ORG_A, "horas_extra_total", capacidades(motor, pm))
        assert e.value.status_code == 403
        hecha = gobierno.certificar(motor, otro, ORG_A, "horas_extra_total", capacidades(motor, otro))
        assert hecha["estado"] == "certificada" and hecha["certificada_por"] == otro.id
        editada = gobierno.editar(motor, admin, ORG_A, "horas_extra_total", {"expresion": "SUM(horas) / 8"})
        assert editada["estado"] == "borrador" and editada["certificada_por"] is None


def test_metrica_en_borrador_no_la_consulta_quien_no_gestiona_el_catalogo(motor):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.analitica import servicio
    from app.services.analitica.metricas.modelo import MetricQuery
    from tests.test_motor_analitico_f2 import _a_borrador
    empleado = _usuario(motor, "dev-test-id")
    # PENDIENTE 102: las de serie nacen certificadas por el producto; aquí se fuerza el borrador (p. ej. una
    # que no compiló al sembrarse) para comprobar la regla de siempre.
    _a_borrador(motor, ORG_A, "horas_imputadas")
    with con_empresa(motor, ORG_A), pytest.raises(ErrorDeDominio) as e:
        servicio.consultar_metrica(motor, empleado, "horas_imputadas", MetricQuery(metric="horas_imputadas"))
    assert e.value.code == "analitica_metrica_no_certificada"


def test_el_rechazo_queda_auditado_y_el_sql_libre_se_apaga_por_empresa(motor, monkeypatch):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.analitica import AnaliticaPregunta
    from app.services.analitica import ajustes, servicio
    admin = _usuario(motor, "admin-test-id")
    with con_empresa(motor, ORG_A):
        with pytest.raises(ErrorDeDominio):
            servicio.ejecutar_sql(motor, admin, "DELETE FROM ana_v_imputaciones")
        rechazos = motor.query(AnaliticaPregunta).filter(AnaliticaPregunta.organization_id == ORG_A,
                                                         AnaliticaPregunta.estado == "rechazada").all()
        assert rechazos and rechazos[-1].motivo_rechazo.startswith("analitica_sql_rechazado")
        original = ajustes.ajuste
        monkeypatch.setattr(ajustes, "ajuste", lambda db, clave, org: False if clave == "ANALITICA_SQL_LIBRE"
                            else original(db, clave, org))
        with pytest.raises(ErrorDeDominio) as e:
            servicio.ejecutar_sql(motor, admin, "SELECT SUM(horas) FROM ana_v_imputaciones")
        assert e.value.code == "analitica_sql_libre_desactivado"


def test_recibo_firmado_verificable_y_privado(motor, monkeypatch):
    from app.core.config import settings
    from app.db.contexto_de_tenant import con_empresa
    from app.services.analitica import servicio
    monkeypatch.setattr(settings, "ANALITICA_CLAVE_FIRMA", _clave())
    admin = _usuario(motor, "admin-test-id")
    empleado = _usuario(motor, "dev-test-id")
    with con_empresa(motor, ORG_A):
        r = servicio.ejecutar_sql(motor, admin, "SELECT COUNT(*) FROM ana_v_proyectos")
        assert r["recibo"]["firmado"]
        recibo = servicio.recibo(motor, admin, r["recibo"]["id"], verificar=True)
        assert recibo["verificacion"]["valido"] and "auditoria" in recibo["recibo"]
        # Huella de los datos, no filas: una fila y una columna lleva su valor (el agregado ya entregado).
        assert recibo["recibo"]["resultado"]["filas"] == 1 and recibo["recibo"]["resultado"]["sha256"]
        with pytest.raises(ErrorDeDominio) as e:
            servicio.recibo(motor, empleado, r["recibo"]["id"])
        assert e.value.status_code == 404


def test_rgpd_copia_y_supresion_de_las_preguntas(motor):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.analitica import AnaliticaPregunta
    from app.services.analitica import servicio
    from app.services.analitica.gobierno import rgpd
    admin = _usuario(motor, "admin-test-id")
    with con_empresa(motor, ORG_A):
        servicio.ejecutar_sql(motor, admin, "SELECT COUNT(*) FROM ana_v_tareas")
    copia = rgpd.copia(motor, admin.id)
    assert copia["analytics_questions"]
    informe = rgpd.suprimir(motor, admin)
    motor.commit()
    assert informe["preguntas"] >= 1
    from app.db.session import sin_filtro_de_tenant
    with sin_filtro_de_tenant(motor):
        assert motor.query(AnaliticaPregunta).filter(AnaliticaPregunta.user_id == admin.id).count() == 0


# ── 7. API ───────────────────────────────────────────────────────────────────

def test_guardas_de_la_api(client, sub_token, admin_token, dev_token):
    assert client.get("/api/v1/analitica/metricas", headers=auth(sub_token)).status_code == 403
    assert client.get("/api/v1/analitica/catalogo/entidades", headers=auth(dev_token)).status_code == 403
    assert client.get("/api/v1/analitica/auditoria", headers=auth(dev_token)).status_code == 403
    assert client.post("/api/v1/analitica/metricas/horas_imputadas/certificar",
                       headers=auth(dev_token)).status_code == 403
    r = client.get("/api/v1/analitica/catalogo/entidades", headers=auth(admin_token))
    assert r.status_code == 200, r.text
    claves = {e["clave"] for e in r.json()["data"]}
    assert {"imputaciones", "proyectos", "tickets"} <= claves
