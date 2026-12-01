"""Motor analítico: nada técnico llega a la persona y «tipo de personal» (30-11-2026, docs/MOTOR_ANALITICO.md §18).

Escritos sin ejecutar (se ejecutan en la prueba general). Fallos de origen:

1. «Ana Torres ha imputado 66.2 horas al proyecto 9a9ae322-6755-4db3-834a-bef70d23237e»: un UUID
   en el texto y en la tabla.
2. Una aclaración con «La vista `ana_v_personas` contiene una columna `rol`…» y la opción
   «Considerar 'Interno' a los roles X, Y, Z… (por favor, especifica)».
3. «Personal interno / externo» no estaba en la capa semántica (el dato sí existe: rol base
   `subcontractor` o ficha de proveedor en `subcontractor_workers`).

Cubren la capa semántica (legibles, `tipo_personal`), el compilador (agrupa por id y devuelve
código y nombre), el vigilante de la salida (tabla, texto y aclaración), el periodo, los
prompts y la migración 235 (una sola cabeza, DDL igual al de la semilla).
"""
from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import pytest

RAIZ = Path(__file__).resolve().parents[1]
ORG = "org-a-test"
UUID_PROYECTO = "9a9ae322-6755-4db3-834a-bef70d23237e"
UUID_PERSONA = "1b2c3d4e-0000-4000-8000-000000000001"

sqlglot = pytest.importorskip("sqlglot")


# ── Utilidades ───────────────────────────────────────────────────────────────

def _semilla(nombre="entidades"):
    from app.services.analitica.catalogo.vistas import semilla
    return semilla(nombre)


def _esquema():
    from app.services.analitica.catalogo.esquema import desde_semilla
    return desde_semilla(_semilla())


def _politica(caps=frozenset({"analitica.datos_personales"})):
    from app.services.analitica.sql.politica import Alcance, contexto_de
    return contexto_de(_esquema(), ORG, set(caps), Alcance(total=True), 500)


def _definicion(clave="horas_imputadas"):
    from app.services.analitica.metricas.modelo import definicion_de_semilla
    return definicion_de_semilla(next(m for m in _semilla("metricas")["metricas"] if m["clave"] == clave))


def _compilar(consulta: dict, *, visibles=None, definicion=None):
    from app.services.analitica.metricas.compilador import compilar
    from app.services.analitica.metricas.modelo import MetricQuery
    d = definicion or _definicion()
    return compilar(d, MetricQuery(metric=d.clave, **consulta), _esquema(), dialecto="postgres", filas_max=500,
                    visibles=visibles)


def _catalogo(idioma="es"):
    from app.services.analitica.salida import legible
    return legible.catalogo_desde_semilla(idioma, _semilla("metricas")["metricas"])


def _ctx(caps=frozenset({"analitica.datos_personales"})):
    from app.services.analitica.ajustes import Limites
    return SimpleNamespace(org=ORG, politica=_politica(caps),
                           limites=Limites(sql_libre=True, filas_max=500, tiempo_max_ms=5000, coste_max=1e9))


# ── 1. Capa semántica ────────────────────────────────────────────────────────

def test_cada_entidad_que_se_enseña_declara_sus_legibles_y_existen():
    datos = _semilla()
    assert datos["version"] >= 2
    for e in datos["entidades"]:
        columnas = {c["columna"] for c in e["columnas"]}
        for legible in e.get("legibles") or []:
            assert legible in columnas, (e["clave"], legible)
    por_clave = {e["clave"]: e for e in datos["entidades"]}
    assert por_clave["proyectos"]["legibles"] == ["codigo", "nombre"]
    assert por_clave["personas"]["legibles"] == ["nombre"]
    # Toda entidad a la que apunta una relación se puede enseñar sin su id.
    for r in datos["relaciones"]:
        assert por_clave[r["destino"]].get("legibles"), r


@pytest.mark.parametrize("entidad", ["personas", "imputaciones"])
def test_tipo_de_personal_en_la_capa_semantica_con_etiquetas_y_codigos_es_en_zh(entidad):
    e = next(x for x in _semilla()["entidades"] if x["clave"] == entidad)
    col = next(c for c in e["columnas"] if c["columna"] == "tipo_personal")
    assert set(col["etiqueta"]) == {"es", "en", "zh"}
    assert set(col["value_map"]) == {"interno", "externo"}
    for v in col["value_map"].values():
        assert set(v) == {"es", "en", "zh"} and all(v.values())
    # Basado en el dato real: rol base de externo y ficha de persona de un proveedor.
    assert "subcontractor" in col["expr"] and "subcontractor_workers" in col["expr"]
    assert col["sensibilidad"] == "interna"
    assert {"externo", "interno", "subcontratista"} <= set(col["sinonimos"])


def test_el_rol_de_persona_tiene_codigos_con_etiqueta_para_no_inventar_opciones():
    personas = next(x for x in _semilla()["entidades"] if x["clave"] == "personas")
    rol = next(c for c in personas["columnas"] if c["columna"] == "rol")
    from app.models.user import UserRole
    assert set(rol["value_map"]) == {r.value for r in UserRole}


def test_las_metricas_de_horas_ofrecen_persona_y_tipo_de_personal():
    for clave in ("horas_imputadas", "horas_facturables"):
        d = _definicion(clave)
        assert "usuario_id" in d.dimensiones and "tipo_personal" in d.dimensiones
    assert _semilla("metricas")["version"] >= 4


def test_el_glosario_explica_interno_y_externo():
    terminos = {t["termino"] for t in _semilla("glosario")["terminos"]}
    assert {"personal interno", "personal externo"} <= terminos


def test_destino_de_id_sale_del_catalogo_no_del_nombre():
    esquema = _esquema()
    assert esquema.destino_de_id("imputaciones", "proyecto_id").clave == "proyectos"
    assert esquema.destino_de_id("imputaciones", "usuario_id").clave == "personas"
    assert esquema.destino_de_id("proyectos", "id").clave == "proyectos"
    assert esquema.destino_de_id("imputaciones", "horas") is None
    assert esquema.destino_de_id("imputaciones", "tipo_personal") is None


# ── 2. Compilador: agrupa por el id, devuelve código y nombre ────────────────

def test_dimension_proyecto_se_devuelve_por_codigo_y_nombre_y_se_agrupa_por_id():
    sql = _compilar({"dimensions": ["proyecto_id"]}).sql
    assert "AS proyectos_codigo" in sql and "AS proyectos_nombre" in sql
    # §18.7: el id va delante de su etiqueta (Nexus y el seudónimo lo necesitan; la salida lo esconde)…
    assert sql.index("AS proyecto_id") < sql.index("AS proyectos_codigo")
    assert re.search(r"GROUP BY .*ana_v_imputaciones\.proyecto_id", sql)   # …y agrupa por él
    assert "LEFT JOIN ana_v_proyectos" in sql                       # la etiqueta no quita horas


def test_persona_solo_por_nombre_si_quien_pregunta_puede_verlo():
    sin = _compilar({"dimensions": ["usuario_id"]}).sql               # sin `visibles`: nada personal
    assert "AS usuario_id" in sql_limpio(sin) and "personas_nombre" not in sin
    visibles = _politica().visibles()
    con = _compilar({"dimensions": ["usuario_id"]}, visibles=visibles).sql
    assert "AS personas_nombre" in con and con.index("AS usuario_id") < con.index("AS personas_nombre")
    vetado = _compilar({"dimensions": ["usuario_id"]}, visibles=_politica(frozenset()).visibles()).sql
    assert "personas_nombre" not in vetado                          # sin la capacidad: id (la salida lo seudonimiza)


def sql_limpio(sql: str) -> str:
    return " ".join(sql.split())


def test_horas_por_persona_tipo_y_proyecto_sin_ids():
    visibles = _politica().visibles()
    sql = _compilar({"dimensions": ["tipo_personal", "usuario_id", "proyecto_id"],
                     "time": {"start": "2026-11-01", "end": "2026-11-30"}}, visibles=visibles).sql
    for alias in ("tipo_personal", "personas_nombre", "proyectos_codigo", "proyectos_nombre", "horas_imputadas"):
        assert f"AS {alias}" in sql
    # §18.7: los ids salen delante de su etiqueta; a la persona no le llegan (`legible.presentar` los esconde).
    assert "AS usuario_id" in sql and "AS proyecto_id" in sql
    assert "'2026-12-01'" in sql                                     # fin inclusivo


def test_dos_relaciones_a_la_misma_entidad_no_se_confunden():
    from app.services.analitica.metricas.modelo import DefinicionMetrica
    d = DefinicionMetrica(clave="horas_resp", expresion="SUM(horas)", entidad_base="imputaciones",
                          dimensiones=("usuario_id", "proyectos.responsable_id"))
    sql = _compilar({"dimensions": ["usuario_id", "proyectos.responsable_id"]}, definicion=d,
                    visibles=_politica().visibles()).sql
    # La unión con personas es por `usuario_id`: el responsable NO se etiqueta con ese nombre (sale su id y la
    # salida lo resuelve con su propia etiqueta).
    assert "AS personas_nombre" in sql and "AS proyectos_responsable_id" in sql


def test_ordenar_por_la_dimension_id_ordena_por_su_etiqueta():
    sql = _compilar({"dimensions": ["proyecto_id"], "order_by": "proyecto_id", "descending": False}).sql
    assert "ORDER BY proyectos_codigo" in sql


def test_misma_intencion_mismo_sql_tambien_con_etiquetas():
    visibles = _politica().visibles()
    a = _compilar({"dimensions": ["proyecto_id", "usuario_id"]}, visibles=visibles).sql
    b = _compilar({"dimensions": ["proyecto_id", "usuario_id"]}, visibles=visibles).sql
    assert a == b


def test_el_sql_compilado_pasa_la_politica():
    from app.services.analitica.sql.politica import aplicar
    visibles = _politica().visibles()
    sql = _compilar({"dimensions": ["tipo_personal", "usuario_id", "proyecto_id"]}, visibles=visibles).sql
    seguro = aplicar(sql, _politica(), lectura="postgres", escritura="postgres")
    assert f"organization_id = '{ORG}'" in seguro.sql


# ── 3. Vigilante de la tabla ─────────────────────────────────────────────────

def test_la_tabla_sustituye_los_ids_por_su_etiqueta(monkeypatch):
    from app.services.analitica.salida import legible
    monkeypatch.setattr(legible, "_resolver",
                        lambda db, ctx, destino, ids: ({UUID_PROYECTO: "PRJ-007 · Portal web"}, True))
    cat = _catalogo()
    pres = legible.presentar(None, _ctx(), cat, ["personas_nombre", "proyecto_id", "horas"],
                             [["Ana Torres", UUID_PROYECTO, 66.2], ["Luis Gil", UUID_PROYECTO, 10.0]],
                             base="imputaciones")
    assert pres.filas[0] == ["Ana Torres", "PRJ-007 · Portal web", 66.2]
    assert pres.etiquetas["proyecto_id"] == "Proyecto" and pres.etiquetas["personas_nombre"] == "Persona"
    assert pres.etiquetas["horas"] == "Horas (h)" and pres.unidades["horas"] == "h"
    assert pres.totales["horas"] == pytest.approx(76.2)
    assert pres.ids[UUID_PROYECTO] == "PRJ-007 · Portal web"
    assert not any(legible.UUID.search(str(v)) for f in pres.filas for v in f)


def test_sin_acceso_al_nombre_sale_un_seudonimo_nunca_el_id(monkeypatch):
    from app.services.analitica.salida import legible
    monkeypatch.setattr(legible, "_resolver", lambda db, ctx, destino, ids: ({}, False))
    pres = legible.presentar(None, _ctx(frozenset()), _catalogo(), ["usuario_id", "horas"],
                             [[UUID_PERSONA, 5.0], ["otro-id-tecnico-0001", 3.0]], base="imputaciones")
    assert [f[0] for f in pres.filas] == ["Persona 1", "Persona 2"]
    assert pres.avisos


def test_un_id_sin_destino_conocido_se_esconde_y_el_que_ya_tiene_etiqueta_sobra(monkeypatch):
    from app.services.analitica.salida import legible
    monkeypatch.setattr(legible, "_resolver", lambda *a: pytest.fail("no hace falta leer etiquetas"))
    pres = legible.presentar(None, _ctx(), _catalogo(), ["id", "codigo_raro", "proyectos_nombre", "proyecto_id", "h"],
                             [["x1", UUID_PERSONA, "Portal", UUID_PROYECTO, 1.0]])
    assert "id" not in pres.columnas and "codigo_raro" not in pres.columnas and "proyecto_id" not in pres.columnas
    assert pres.columnas == ["proyectos_nombre", "h"]


def test_los_codigos_salen_con_su_etiqueta_en_cada_idioma():
    from app.services.analitica.salida import legible
    for idioma, esperado in (("es", "Externo"), ("en", "External"), ("zh", "外部")):
        pres = legible.presentar(None, _ctx(), _catalogo(idioma), ["tipo_personal", "horas_imputadas"],
                                 [["externo", 3.0], ["interno", 5.0]], base="imputaciones")
        assert pres.filas[0][0] == esperado
        assert pres.etiquetas["horas_imputadas"].endswith("(h)")


def test_la_presentacion_nunca_lanza(monkeypatch):
    from app.services.analitica.salida import legible
    monkeypatch.setattr(legible, "_presentar", lambda *a: (_ for _ in ()).throw(RuntimeError("x")))
    pres = legible.presentar(None, _ctx(), _catalogo(), ["proyecto_id", "horas"], [[UUID_PROYECTO, 1.0]],
                             base="imputaciones")
    assert pres.columnas == ["horas"]


# ── 4. Vigilante del texto ───────────────────────────────────────────────────

def test_el_texto_del_fallo_se_corrige_con_el_nombre_de_la_tabla():
    from app.services.analitica.salida import legible
    pres = legible.Presentacion(columnas=[], filas=[], ids={UUID_PROYECTO: "PRJ-007 · Portal web"})
    texto, corregido, quedan = legible.vigilar_texto(
        f"Ana Torres ha imputado 66.2 horas al proyecto {UUID_PROYECTO}.", _catalogo(), pres)
    assert texto == "Ana Torres ha imputado 66.2 horas al proyecto PRJ-007 · Portal web."
    assert corregido and not quedan


def test_un_id_desconocido_en_el_texto_se_marca():
    from app.services.analitica.salida import legible
    texto, corregido, quedan = legible.vigilar_texto(f"El proyecto {UUID_PERSONA} va bien.", _catalogo())
    assert quedan and corregido and UUID_PERSONA not in texto


def test_vistas_tablas_y_columnas_tecnicas_salen_por_su_etiqueta():
    from app.services.analitica.salida import legible
    cat = _catalogo()
    texto, _c, _q = legible.vigilar_texto(
        "La vista `ana_v_personas` contiene una columna `rol`; en ana_v_imputaciones el tipo_personal y `users`.",
        cat)
    assert "ana_v_" not in texto and "`" not in texto and "tipo_personal" not in texto and "users" not in texto
    assert "«Rol»" in texto and "Personas" in texto and "Tipo de personal" in texto
    assert not legible.hay_algo_tecnico(texto, cat)


# ── 5. Vigilante de la aclaración ────────────────────────────────────────────

def test_la_aclaracion_del_fallo_sale_en_lenguaje_de_negocio_y_con_opciones_reales():
    from app.services.analitica.pregunta.aclarar import evaluar
    from app.services.analitica.salida import legible
    plan = {"accion": "aclarar", "claridad": 3, "aclaracion": {
        "motivo": "La vista `ana_v_personas` contiene una columna `rol` que no distingue interno de externo.",
        "preguntas": [{"texto": "¿Qué valores de `rol` son internos?",
                       "opciones": ["Considerar 'Interno' a los roles X, Y, Z (por favor, especifica)", "…"]}]}}
    veredicto = legible.vigilar_aclaracion(evaluar(plan, 7), _catalogo())
    todo = " ".join([veredicto.motivo, *(d["texto"] for d in veredicto.preguntas),
                     *(o for d in veredicto.preguntas for o in d["opciones"])])
    assert "ana_v_" not in todo and "`" not in todo and "X, Y, Z" not in todo and "especifica" not in todo
    opciones = veredicto.preguntas[0]["opciones"]
    assert opciones and {"Externo", "Empleado"} <= set(opciones)      # valores reales del catálogo
    assert veredicto.hay_que_preguntar


def test_sin_dudas_utiles_no_se_repregunta():
    from app.services.analitica.pregunta.aclarar import Aclaracion
    from app.services.analitica.salida import legible
    v = Aclaracion(hay_que_preguntar=True, claridad=2, motivo="x", preguntas=[{"texto": "", "opciones": ["X, Y, Z"]}])
    assert not legible.vigilar_aclaracion(v, _catalogo()).hay_que_preguntar


def test_las_opciones_buenas_se_conservan():
    from app.services.analitica.pregunta.aclarar import Aclaracion
    from app.services.analitica.salida import legible
    v = Aclaracion(hay_que_preguntar=True, claridad=3, motivo="periodo",
                   preguntas=[{"texto": "¿Qué periodo?", "opciones": ["Este mes", "Este año"]}])
    assert legible.vigilar_aclaracion(v, _catalogo()).preguntas[0]["opciones"] == ["Este mes", "Este año"]


# ── 6. Periodo, prompts y narrativa ─────────────────────────────────────────

def test_el_periodo_se_dice_en_los_tres_idiomas():
    from app.services.analitica.salida import legible
    consulta = {"time": {"start": "2026-11-01", "end": "2026-11-30"}}
    assert legible.periodo("es", consulta=consulta) == "del 2026-11-01 al 2026-11-30"
    assert legible.periodo("en", consulta=consulta) == "from 2026-11-01 to 2026-11-30"
    assert "2026-11-01" in legible.periodo("zh", consulta=consulta)
    assert legible.periodo("es") == "todo el histórico disponible"
    assert legible.periodo("es", sql="SELECT 1 WHERE fecha >= '2026-01-01' AND fecha < '2026-07-01'") \
        == "entre el 2026-01-01 y el 2026-07-01"


def test_los_prompts_prohiben_ids_y_nombres_tecnicos():
    from app.services.analitica.pregunta import prompts
    ctx = SimpleNamespace(texto_esquema="## Vistas", idioma="es")
    plan = prompts.sistema_plan(ctx)
    assert "NUNCA nombres vistas" in plan and "X, Y, Z" in plan and "nunca los devuelvas" in plan
    respuesta = prompts.sistema_respuesta("es")
    assert "UUID" in respuesta and "periodo" in respuesta and "unidad" in respuesta
    mensaje = prompts.mensaje_respuesta("p", "c", ["Proyecto", "Horas imputadas (h)"], [["PRJ-1 · Web", 3]], 1, False,
                                        [], periodo="del 2026-11-01 al 2026-11-30",
                                        totales={"Horas imputadas (h)": 3}, unidades={"Horas imputadas (h)": "h"})
    assert "Periodo: del 2026-11-01" in mensaje and "Horas imputadas (h) = 3" in mensaje


def test_la_plantilla_determinista_dice_periodo_y_total():
    from app.services.analitica.salida import narrativa
    texto = narrativa.determinista("es", accion="sql", metrica=None, columnas=["Proyecto", "Horas (h)"],
                                   filas=[["A", 1.0], ["B", 2.0]], truncado=False, periodo="del 1 al 2",
                                   totales={"Horas (h)": 3.0})
    assert "Periodo: del 1 al 2." in texto and "Total de Horas (h): 3." in texto


def test_el_flujo_pasa_por_el_vigilante():
    src = (RAIZ / "app/services/analitica/pregunta/flujo.py").read_text(encoding="utf-8")
    for llamada in ("legible.vigilar_aclaracion(", "legible.presentar(", "legible.vigilar_texto(",
                    '"etiquetas": pres.etiquetas'):
        assert llamada in src, llamada
    servicio = (RAIZ / "app/services/analitica/servicio.py").read_text(encoding="utf-8")
    assert "visibles=visibles" in servicio


def test_la_tabla_de_la_pantalla_usa_las_etiquetas():
    tsx = (RAIZ / "frontend/src/components/analitica/RespuestaAnalitica.tsx").read_text(encoding="utf-8")
    assert "etiquetas?.[c] ?? c" in tsx and "etiquetas={r.etiquetas}" in tsx
    api = (RAIZ / "frontend/src/services/api/analitica.ts").read_text(encoding="utf-8")
    assert "etiquetas?: Record<string, string>" in api


# ── 7. Migración 235 ─────────────────────────────────────────────────────────

def _migracion():
    src = (RAIZ / "alembic/versions/235_analitica_tipo_de_personal.py").read_text(encoding="utf-8")
    ns: dict = {}
    exec(compile(src.replace("from alembic import op", "op = None"), "m235", "exec"), ns)   # noqa: S102
    return src, ns


def test_migracion_235_autonoma_una_cabeza_y_ddl_igual_a_la_semilla():
    from app.services.analitica.catalogo import vistas
    src, m = _migracion()
    assert m["revision"] == "235_analitica_tipo_de_personal" and m["down_revision"] == "234_auditorias_f4"
    assert "app.services" not in src and "app.models" not in src
    hijas = [p.name for p in (RAIZ / "alembic/versions").glob("*.py")
             if re.search(r'^down_revision\s*=\s*"234_auditorias_f4"', p.read_text(encoding="utf-8"), re.M)]
    assert hijas == ["235_analitica_tipo_de_personal.py"]
    for vista in ("ana_v_imputaciones", "ana_v_personas"):
        for dialecto in ("postgresql", "sqlite"):
            assert "tipo_personal" not in m["_ddl"](vista, dialecto, False)
    # `ana_v_personas` la rehízo después la 237 (con las dadas de baja): aquí solo se compara la de imputaciones.
    for dialecto in ("postgresql", "sqlite"):
        generado = next(s for s in vistas.ddl_de_vistas(dialecto) if s.startswith("CREATE VIEW ana_v_imputaciones "))
        assert m["_ddl"]("ana_v_imputaciones", dialecto, True) == generado, dialecto


def test_migracion_235_sube_y_baja_en_sqlite():
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    motor = sa.create_engine("sqlite://")
    with motor.begin() as c:
        c.exec_driver_sql("CREATE TABLE users (id TEXT, organization_id TEXT, full_name TEXT, department TEXT, "
                          "team TEXT, job_title TEXT, role TEXT, status TEXT, weekly_capacity_hours REAL, "
                          "hourly_rate REAL, hire_date DATE, manager_id TEXT, is_active BOOLEAN)")
        c.exec_driver_sql("CREATE TABLE imputations (id TEXT, organization_id TEXT, date DATE, hours REAL, "
                          "cost_amount REAL, is_billable BOOLEAN, is_approved BOOLEAN, is_invoiced BOOLEAN, "
                          "work_type TEXT, project_id TEXT, task_id TEXT, user_id TEXT, is_active BOOLEAN)")
        c.exec_driver_sql("CREATE TABLE subcontractor_workers (id TEXT, organization_id TEXT, user_id TEXT)")
        c.exec_driver_sql("INSERT INTO users VALUES ('u1','o','Ana',NULL,NULL,NULL,'employee','active',40,NULL,"
                          "NULL,NULL,1), ('u2','o','Ext',NULL,NULL,NULL,'subcontractor','active',40,NULL,NULL,NULL,1),"
                          " ('u3','o','Ficha',NULL,NULL,NULL,'employee','active',40,NULL,NULL,NULL,1)")
        c.exec_driver_sql("INSERT INTO subcontractor_workers VALUES ('w','o','u3')")
        c.exec_driver_sql("INSERT INTO imputations VALUES ('i1','o','2026-11-02',2,0,1,1,0,NULL,'p','t','u2',1)")
        src, _ = _migracion()
        ns: dict = {}
        ctx = MigrationContext.configure(c)
        with Operations.context(ctx):
            exec(compile(src, "m235", "exec"), ns)   # noqa: S102
            ns["upgrade"]()
            tipos = dict(c.exec_driver_sql("SELECT id, tipo_personal FROM ana_v_personas").fetchall())
            assert tipos == {"u1": "interno", "u2": "externo", "u3": "externo"}
            assert c.exec_driver_sql("SELECT tipo_personal FROM ana_v_imputaciones").scalar() == "externo"
            ns["downgrade"]()
            columnas = [r[1] for r in c.exec_driver_sql("PRAGMA table_info(ana_v_personas)").fetchall()]
            assert "tipo_personal" not in columnas and "nombre" in columnas
