"""Motor analítico: UNA capa legible para TODAS las salidas (30-11-2026, docs/MOTOR_ANALITICO.md §18.7).

Escritos sin ejecutar (se ejecutan en la prueba general). Cierra los límites de §18.6:

1. La consulta directa de una métrica (`/metricas/{clave}/consultar`, informes, paneles, Nexus/MCP,
   exportaciones) y el SQL validado salían con cabeceras internas (`proyectos_nombre`, `total_horas`)
   y, en SQL libre, con `proyecto_id` y UUID. Ahora todo pasa por `legible.presentar_respuesta`.
2. Una persona dada de baja no estaba en `ana_v_personas`: sus horas contaban sin nombre.
3. Con alcance «propio» los nombres de otras personas salían vacíos: ahora seudónimo («Persona 1»).
4. Cambiar solo las dimensiones de una métrica de semilla certificada ya no la devuelve a borrador.

Regla del usuario: nunca se saca un identificador en ninguna parte de la herramienta.
"""
from __future__ import annotations

import re
from pathlib import Path
from types import SimpleNamespace

import pytest

RAIZ = Path(__file__).resolve().parents[1]
ORG = "org-a-test"
UUID_P1 = "9a9ae322-6755-4db3-834a-bef70d23237e"
UUID_P2 = "0b1c2d3e-1111-4222-8333-944455556666"
UUID_PERSONA = "1b2c3d4e-0000-4000-8000-000000000001"
UUID_OTRA = "1b2c3d4e-0000-4000-8000-000000000002"

sqlglot = pytest.importorskip("sqlglot")


def _leer(ruta: str) -> str:
    return (RAIZ / ruta).read_text(encoding="utf-8")


def _semilla(nombre="entidades"):
    from app.services.analitica.catalogo.vistas import semilla
    return semilla(nombre)


def _esquema():
    from app.services.analitica.catalogo.esquema import desde_semilla
    return desde_semilla(_semilla())


def _politica(caps=frozenset({"analitica.datos_personales"})):
    from app.services.analitica.sql.politica import Alcance, contexto_de
    return contexto_de(_esquema(), ORG, set(caps), Alcance(total=True), 500)


def _catalogo(idioma="es"):
    from app.services.analitica.salida import legible
    return legible.catalogo_desde_semilla(idioma, _semilla("metricas")["metricas"])


def _lector(caps=frozenset({"analitica.datos_personales"})):
    from app.services.analitica.ajustes import Limites
    from app.services.analitica.salida import legible
    return legible.Lector(org=ORG, politica=_politica(caps),
                          limites=Limites(sql_libre=True, filas_max=500, tiempo_max_ms=5000, coste_max=1e9))


def _definicion(clave):
    from app.services.analitica.metricas.modelo import definicion_de_semilla
    return definicion_de_semilla(next(m for m in _semilla("metricas")["metricas"] if m["clave"] == clave))


def _sin_ids(valores) -> bool:
    from app.services.analitica.salida import legible
    return not any(legible.UUID.search(str(v)) for v in valores)


# ── 1. Todos los caminos de salida pasan por la misma capa ───────────────────

#: (fichero, lo que demuestra que pasa por la capa legible). Si se añade un camino de salida, va aquí.
CAMINOS = [
    # El servicio presenta por defecto (consulta de métrica y SQL validado).
    ("app/services/analitica/servicio.py", "presentar: bool = True"),
    ("app/services/analitica/servicio.py", "capa.presentar_respuesta("),
    # Pantalla «Preguntar» (métrica, SQL libre y «¿por qué ha cambiado?»): presenta el flujo.
    ("app/services/analitica/pregunta/flujo.py", "legible.presentar("),
    # «¿Por qué ha cambiado?»: una vez, con seudónimos coherentes entre periodos.
    ("app/services/analitica/explicar/cambio.py", "servicio.legible("),
    # Informes (pantalla, exportación y entregas programadas): cabecera de negocio.
    ("app/services/analitica/informes.py", "cabecera_de(bloques[0], idioma)"),
    ("app/services/bi_report_delivery_service.py", "informes.tabla(r, idioma)"),
    # Exportador único de una métrica (CSV, XLSX, PDF).
    ("app/api/v1/endpoints/analitica.py", "columnas, filas = cabecera(r, _idioma(request))"),
    # Nexus y MCP: el modelo recibe cabeceras de negocio, nunca claves técnicas.
    ("app/services/ai_chat/tool_execution/analitica.py", '"columnas": cabecera(r)'),
    ("app/services/ai_chat/tool_execution/analitica.py", '"dimension": r.get("dimension_etiqueta")'),
    # Ruta antigua `/analytics/query/{clave}`: etiquetas de columna en el idioma de la persona.
    ("app/api/v1/endpoints/analytics.py", '"column_labels": r.get("etiquetas")'),
    # Fichas de métrica: cada dimensión con su etiqueta (ninguna pantalla enseña `usuario_id`).
    ("app/services/analitica/metricas/gobierno.py", "dimensiones_etiquetas"),
    ("app/api/v1/endpoints/analitica.py", "con_etiquetas_de_dimension("),
    # Pantallas: tabla, gráfico (ejes, leyenda y tooltip), informes y «¿por qué ha cambiado?».
    ("frontend/src/components/analitica/RespuestaAnalitica.tsx", "etiquetas?.[c] ?? c"),
    ("frontend/src/services/api/analitica.ts", "label: conEtiqueta(crudo.xAxis.key)"),
    ("frontend/src/services/api/analitica.ts", "etiquetas: b.etiquetas ?? {}"),
    ("frontend/src/components/analitica/ExplicarCambio.tsx", "ex.dimension_etiqueta ??"),
    ("frontend/src/components/analitica/ConsultaDeMetrica.tsx", "etiquetaDeDimension(metrica, d)"),
]


@pytest.mark.parametrize("ruta,marca", CAMINOS)
def test_cada_camino_de_salida_pasa_por_la_capa_legible(ruta, marca):
    assert marca in _leer(ruta), (ruta, marca)


def test_solo_quien_calcula_con_la_clave_pide_la_respuesta_sin_presentar():
    """`presentar=False` solo donde la clave se usa para calcular (y la persona lo ve después presentado)."""
    permitidos = {
        "app/services/analitica/pregunta/flujo.py",            # presenta él mismo (paso 5)
        "app/services/analitica/explicar/cambio.py",           # presenta la tabla del cambio
        "app/services/analitica/servicio.py",                  # series de proyección y anomalías
        "app/services/bi_smart_alerts/catalogo.py",            # alertas (sistema)
        "app/services/ai_chat/tool_execution/analitica.py",    # herramientas agregadas (cifra por clave)
    }
    encontrados = set()
    for p in (RAIZ / "app").rglob("*.py"):
        if "presentar=False" in p.read_text(encoding="utf-8"):
            encontrados.add(p.relative_to(RAIZ).as_posix())
    assert encontrados <= permitidos, encontrados - permitidos


def test_el_exportador_y_los_informes_usan_la_cabecera_de_negocio():
    from app.services.analitica import informes
    r = {"bloques": [{"metrica": "horas_imputadas", "etiqueta": "Horas imputadas", "error": None,
                      "columnas": ["proyectos_codigo", "horas_imputadas"],
                      "etiquetas": {"proyectos_codigo": "Proyecto · Código", "horas_imputadas": "Horas imputadas (h)"},
                      "filas": [["PRJ-0001", 3.0]]}]}
    cabecera, filas = informes.tabla(r, "es")
    assert cabecera == ["Proyecto · Código", "Horas imputadas (h)"] and filas == [["PRJ-0001", 3.0]]


def test_la_respuesta_presentada_conserva_las_claves_y_anade_etiquetas(monkeypatch):
    from app.services.analitica.salida import legible
    monkeypatch.setattr(legible, "_resolver", lambda *a: pytest.fail("la etiqueta ya viene"))
    r = {"columnas": ["proyecto_id", "proyectos_codigo", "proyectos_nombre", "horas_imputadas"],
         "filas": [[UUID_P1, "PRJ-0001", "Portal", 3.0], [UUID_P2, "PRJ-0002", "ERP", 2.0]], "avisos": ["x"]}
    out = legible.presentar_respuesta(None, _lector(), _catalogo(), r, base="imputaciones")
    assert out["columnas"] == ["proyectos_codigo", "proyectos_nombre", "horas_imputadas"]
    assert out["etiquetas"]["horas_imputadas"] == "Horas imputadas (h)"
    assert out["totales"]["horas_imputadas"] == pytest.approx(5.0)
    assert out["avisos"][0] == "x"
    assert legible.cabecera(out)[2] == "Horas imputadas (h)"
    assert all(_sin_ids(f) for f in out["filas"])


@pytest.mark.parametrize("idioma,horas", [("es", "Horas (h)"), ("en", "Hours (h)"), ("zh", "小时 (h)")])
def test_las_cabeceras_salen_en_el_idioma_de_quien_pregunta(idioma, horas):
    from app.services.analitica.salida import legible
    assert legible.etiqueta_de_columna(_catalogo(idioma), "horas", "imputaciones") == horas


# ── 1b. El caso exacto: «¿Cuántas horas se imputaron el mes pasado por proyecto?» (SQL libre) ──

@pytest.mark.parametrize("columnas", [["proyecto_id", "total_horas"], ["PROYECTO_ID", "TOTAL_HORAS"],
                                      ["proyecto", "horas_totales"]])
def test_horas_del_mes_pasado_por_proyecto_por_sql_libre_sin_ningun_uuid(monkeypatch, columnas):
    from app.services.analitica.salida import graficos, legible
    monkeypatch.setattr(legible, "_resolver", lambda db, ctx, destino, ids: (
        {UUID_P1: "PRJ-0001 · Portal web", UUID_P2: "PRJ-0002 · ERP"} if destino.clave == "proyectos" else {}, True))
    pres = legible.presentar(None, _lector(), _catalogo(), columnas, [[UUID_P1, 66.2], [UUID_P2, 10.0]])
    assert [f[0] for f in pres.filas] == ["PRJ-0001 · Portal web", "PRJ-0002 · ERP"]
    assert pres.etiquetas[columnas[0]] == "Proyecto"
    assert pres.etiquetas[columnas[1]] == "Horas (h)"
    assert pres.totales[columnas[1]] == pytest.approx(76.2)
    # Tabla, cabeceras y gráfico (ejes, leyenda y tooltip usan las etiquetas): ningún UUID ni nombre técnico.
    grafico = graficos.proponer(pres.columnas, pres.filas, titulo="Horas por proyecto")
    assert grafico["tipo"] == "bar_chart" and grafico["x"] == columnas[0]
    assert all(_sin_ids(f) for f in pres.filas)
    assert not any("_" in e or e.isupper() for e in pres.etiquetas.values())


def test_el_planificador_de_sql_libre_devuelve_codigo_y_nombre_por_proyecto():
    src = _leer("app/services/analitica/pregunta/prompts.py")
    assert "p.codigo AS proyectos_codigo, p.nombre AS proyectos_nombre" in src
    assert "GROUP BY p.id, p.codigo" in src and "AS horas, no AS" in src


def test_una_media_no_se_etiqueta_como_la_columna_que_promedia():
    from app.services.analitica.salida import legible
    assert legible.columna_agregada(_catalogo(), "media_horas") is None
    assert legible.columna_agregada(_catalogo(), "total_horas") is not None


def test_una_etiqueta_ya_presentada_no_se_seudonimiza_otra_vez(monkeypatch):
    from app.services.analitica.salida import legible
    monkeypatch.setattr(legible, "_resolver", lambda *a: ({}, True))
    pres = legible.presentar(None, _lector(), _catalogo(), ["usuario_id", "horas"],
                             [["Ana Torres", 1.0], [UUID_PERSONA, 2.0]], base="imputaciones")
    assert pres.filas[0][0] == "Ana Torres" and pres.filas[1][0] == "Persona 1"


# ── 2. Personas dadas de baja ────────────────────────────────────────────────

def test_la_vista_de_personas_incluye_las_bajas_con_su_estado():
    personas = next(e for e in _semilla()["entidades"] if e["clave"] == "personas")
    assert not personas.get("filtro")
    columnas = {c["columna"]: c for c in personas["columnas"]}
    assert {"estado", "activa"} <= set(columnas)
    assert columnas["activa"]["tipo"] == "booleano" and set(columnas["activa"]["etiqueta"]) == {"es", "en", "zh"}
    assert _semilla()["version"] >= 3


def test_personas_activas_sigue_contando_solo_las_activas():
    from app.services.analitica.metricas.compilador import compilar
    from app.services.analitica.metricas.modelo import MetricQuery
    d = _definicion("personas_activas")
    assert d.filtros_defecto == {"activa": True}
    sql = compilar(d, MetricQuery(metric=d.clave), _esquema(), dialecto="postgres", filas_max=500).sql
    assert re.search(r"activa\s*=\s*TRUE", sql)
    assert _semilla("metricas")["version"] >= 5
    assert "persona activa" in {t["termino"] for t in _semilla("glosario")["terminos"]}


def _migracion(nombre):
    src = _leer(f"alembic/versions/{nombre}.py")
    ns: dict = {}
    exec(compile(src.replace("from alembic import op", "op = None"), nombre, "exec"), ns)   # noqa: S102
    return src, ns


def test_migracion_237_autonoma_una_cabeza_y_ddl_igual_a_la_semilla():
    from app.services.analitica.catalogo import vistas
    src, m = _migracion("237_analitica_personas_con_bajas")
    assert m["revision"] == "237_analitica_personas_con_bajas" and m["down_revision"] == "236_auditorias_f5"
    assert "app.services" not in src and "app.models" not in src
    hijas = [p.name for p in (RAIZ / "alembic/versions").glob("*.py")
             if re.search(r'^down_revision\s*=\s*"236_auditorias_f5"', p.read_text(encoding="utf-8"), re.M)]
    assert hijas == ["237_analitica_personas_con_bajas.py"]
    _src235, m235 = _migracion("235_analitica_tipo_de_personal")
    for dialecto in ("postgresql", "sqlite"):
        generado = next(s for s in vistas.ddl_de_vistas(dialecto) if s.startswith("CREATE VIEW ana_v_personas "))
        assert m["_ddl"](dialecto, True) == generado, dialecto
        # Deshacer deja la de la 235 (solo activas, sin `activa`).
        assert m["_ddl"](dialecto, False) == m235["_ddl"]("ana_v_personas", dialecto, True), dialecto


def test_migracion_237_sube_y_baja_en_sqlite():
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    motor = sa.create_engine("sqlite://")
    with motor.begin() as c:
        c.exec_driver_sql("CREATE TABLE users (id TEXT, organization_id TEXT, full_name TEXT, department TEXT, "
                          "team TEXT, job_title TEXT, role TEXT, status TEXT, weekly_capacity_hours REAL, "
                          "hourly_rate REAL, hire_date DATE, manager_id TEXT, is_active BOOLEAN)")
        c.exec_driver_sql("CREATE TABLE subcontractor_workers (id TEXT, organization_id TEXT, user_id TEXT)")
        c.exec_driver_sql("INSERT INTO users VALUES ('u1','o','Ana',NULL,NULL,NULL,'employee','active',40,NULL,"
                          "NULL,NULL,1), ('u2','o','Baja',NULL,NULL,NULL,'employee','inactive',40,NULL,NULL,NULL,0)")
        src, _ = _migracion("237_analitica_personas_con_bajas")
        ns: dict = {}
        with Operations.context(MigrationContext.configure(c)):
            exec(compile(src, "m237", "exec"), ns)   # noqa: S102
            ns["upgrade"]()
            filas = dict(c.exec_driver_sql("SELECT nombre, activa FROM ana_v_personas").fetchall())
            assert set(filas) == {"Ana", "Baja"} and bool(filas["Ana"]) and not bool(filas["Baja"])
            ns["downgrade"]()
            assert [r[0] for r in c.exec_driver_sql("SELECT nombre FROM ana_v_personas").fetchall()] == ["Ana"]


# ── 3. Alcance «propio»: seudónimo, nunca vacío ──────────────────────────────

def test_el_id_va_delante_de_su_etiqueta_para_nexus_y_el_seudonimo():
    from app.services.analitica.metricas.compilador import compilar
    from app.services.analitica.metricas.modelo import MetricQuery
    d = _definicion("horas_imputadas")
    sql = compilar(d, MetricQuery(metric=d.clave, dimensions=["proyecto_id"]), _esquema(), dialecto="postgres",
                   filas_max=500, visibles=_politica().visibles()).sql
    # `por_clave` de Nexus (`get_budget_status`) lee el id en la primera columna.
    assert sql.index("AS proyecto_id") < sql.index("AS proyectos_codigo") < sql.index("AS horas_imputadas")


def test_con_alcance_propio_las_demas_personas_salen_con_seudonimo(monkeypatch):
    from app.services.analitica.salida import legible
    monkeypatch.setattr(legible, "_resolver", lambda *a: pytest.fail("la etiqueta ya viene (vacía)"))
    filas = [[UUID_PERSONA, "Yo Misma", 5.0], [UUID_OTRA, None, 3.0], [UUID_OTRA, "", 1.0]]
    pres = legible.presentar(None, _lector(), _catalogo(), ["usuario_id", "personas_nombre", "horas_imputadas"],
                             filas, base="imputaciones")
    assert pres.columnas == ["personas_nombre", "horas_imputadas"]
    assert [f[0] for f in pres.filas] == ["Yo Misma", "Persona 1", "Persona 1"]   # mismo id, mismo seudónimo
    assert pres.avisos and all(_sin_ids(f) for f in pres.filas)


def test_dos_relaciones_a_personas_cada_id_con_su_etiqueta(monkeypatch):
    from app.services.analitica.salida import legible
    monkeypatch.setattr(legible, "_resolver", lambda db, ctx, destino, ids: ({UUID_OTRA: "Jefa"}, True))
    pres = legible.presentar(None, _lector(), _catalogo(),
                             ["usuario_id", "personas_nombre", "proyectos_responsable_id", "horas_imputadas"],
                             [[UUID_PERSONA, "Ana", UUID_OTRA, 2.0]], base="imputaciones")
    assert pres.filas == [["Ana", "Jefa", 2.0]]


# ── 4. Recertificación automática si solo se añaden dimensiones ───────────────

def test_solo_anadir_dimensiones_no_cambia_la_cifra():
    from app.services.analitica.catalogo.semilla import solo_anade_dimensiones
    from app.services.analitica.metricas.version import campos_versionados
    ahora = campos_versionados(_definicion("horas_imputadas"))
    antes = {**ahora, "dimensiones": [d for d in ahora["dimensiones"] if d not in ("usuario_id", "tipo_personal")]}
    assert solo_anade_dimensiones(antes, ahora)
    assert not solo_anade_dimensiones(ahora, antes)                                   # quitar sí cambia
    assert not solo_anade_dimensiones(antes, {**ahora, "expresion": "SUM(horas) * 2"})  # cambia la cifra
    assert not solo_anade_dimensiones(antes, {**ahora, "filtros_defecto": {"facturable": True}})
    assert not solo_anade_dimensiones(ahora, ahora)


def test_la_semilla_mantiene_certificada_y_audita_si_solo_anade_dimensiones():
    src = _leer("app/services/analitica/catalogo/semilla.py")
    assert 'informe["recertificadas"]' in src and "analitica.certificar.automatica" in src
    assert "solo_anade_dimensiones(antes, campos_versionados(definicion)) and _compila(definicion)" in src


def test_cambio_junta_la_dimension_en_una_columna():
    from app.services.analitica.explicar.cambio import _etiqueta_comun
    assert _etiqueta_comun(["Proyecto · Código", "Proyecto · Nombre"]) == "Proyecto"
    assert _etiqueta_comun(["Persona"]) == "Persona"


def test_documentado():
    doc = _leer("docs/MOTOR_ANALITICO.md")
    assert "### 18.7" in doc and "237_analitica_personas_con_bajas" in doc
    assert "18.7" in _leer("CHANGELOG.md")


def test_lector_simple():
    # Cualquier objeto con org, politica y limites sirve (el flujo pasa su Contexto).
    from app.services.analitica.salida import legible
    ctx = SimpleNamespace(org=ORG, politica=None, limites=None)
    pres = legible.presentar(None, ctx, _catalogo(), ["proyecto_id", "horas"], [[UUID_P1, 1.0]], base="imputaciones")
    assert pres.filas == [["Proyecto 1", 1.0]]
