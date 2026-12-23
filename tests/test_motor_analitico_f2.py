"""Motor analítico, fase F2: flujo de la pregunta en lenguaje natural (29-11-2026, docs/MOTOR_ANALITICO.md §11).

Escritos sin ejecutar (se ejecutan en la prueba general). La IA se sustituye por un guion
(`ia.llamar` parcheado): ningún test llama a un proveedor. Cubren:

- aclarar antes de contestar (umbral, dudas con opciones, nunca sin dudas);
- métrica certificada frente a SQL libre, y SQL libre apagado por empresa (D3);
- corrección acotada cuando el plan se rechaza (y el rechazo queda auditado);
- límites: preguntas por minuto y tope de gasto por empresa;
- idioma de la respuesta (es/en/zh) y de las plantillas deterministas;
- aislamiento entre empresas y entre personas en las conversaciones;
- recibo firmado de la respuesta; ejemplos validados (reutilización sin modelo);
- valoraciones, borrado con bloqueo legal, «¿por qué ha subido X?», verificación, gráficos y
  confianza (puros), guardas de la API y ausencia del nombre del producto de origen.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from app.core.errores import ErrorDeDominio
from tests.conftest import auth
from tests import test_motor_analitico_f1 as _f1
from tests.test_motor_analitico_f1 import ORG_A, ORG_B, _clave, _usuario  # noqa: F401

motor = _f1.motor   # fixture: asignada (no importada) para que pytest la vea sin que ruff marque cada parámetro

RAIZ = Path(__file__).resolve().parents[1]
pytest.importorskip("sqlglot")


# ── Utilidades: guion de la IA ───────────────────────────────────────────────

class Guion:
    """Sustituye a `ia.llamar`: devuelve los planes en orden y anota lo que se le pidió."""

    def __init__(self, *planes, texto="Respuesta redactada."):
        self.planes = list(planes)
        self.texto = texto
        self.llamadas: list[dict] = []

    def __call__(self, db, usuario, org, sistema, mensaje, ajustes, historial=None):
        from app.services.analitica.pregunta.ia import Uso
        self.llamadas.append({"sistema": sistema, "mensaje": mensaje, "org": org})
        if "planificador" in sistema:
            if not self.planes:
                raise AssertionError("se pidió un plan que el guion no tiene")
            plan = self.planes.pop(0)
            return (plan if isinstance(plan, str) else json.dumps(plan)), Uso(1, 100, 0.001, ["modelo-prueba"])
        return self.texto, Uso(1, 50, 0.0005, ["modelo-prueba"])

    @property
    def planes_pedidos(self) -> int:
        return sum(1 for c in self.llamadas if "planificador" in c["sistema"])


@pytest.fixture
def guion(monkeypatch):
    from app.services.analitica.pregunta import ia

    def poner(*planes, texto="Respuesta redactada."):
        g = Guion(*planes, texto=texto)
        monkeypatch.setattr(ia, "llamar", g)
        return g
    return poner


@pytest.fixture
def ajustes_f2(monkeypatch):
    """Ajustes por defecto deterministas para los tests (por entorno: no hay filas por empresa)."""
    from app.core.config import settings
    monkeypatch.setattr(settings, "ANALITICA_FILAS_A_LA_IA", 0)
    monkeypatch.setattr(settings, "ANALITICA_REINTENTOS", 2)
    monkeypatch.setattr(settings, "ANALITICA_UMBRAL_CLARIDAD", 6)
    monkeypatch.setattr(settings, "ANALITICA_PREGUNTAS_POR_MINUTO", 100)
    monkeypatch.setattr(settings, "ANALITICA_GASTO_DIARIO_USD", 0.0)
    monkeypatch.setattr(settings, "ANALITICA_SQL_LIBRE", True)
    return settings


def _certificar(db, org=ORG_A, clave="horas_imputadas"):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.analitica import AnaliticaMetrica
    with con_empresa(db, org):
        m = db.query(AnaliticaMetrica).filter(AnaliticaMetrica.organization_id == org,
                                              AnaliticaMetrica.clave == clave).first()
        m.estado = "certificada"
        db.commit()


def _a_borrador(db, org=ORG_A, *claves):
    """PENDIENTE 102: las de serie nacen certificadas por el producto; deja en borrador las indicadas
    (todas si no se indica ninguna) para probar el camino sin métricas certificadas."""
    from app.db.contexto_de_tenant import con_empresa
    from app.models.analitica import AnaliticaMetrica
    with con_empresa(db, org):
        q = db.query(AnaliticaMetrica).filter(AnaliticaMetrica.organization_id == org)
        if claves:
            q = q.filter(AnaliticaMetrica.clave.in_(claves))
        for m in q:
            m.estado, m.certificada_por, m.certificada_en = "borrador", None, None
        db.commit()


PLAN_METRICA = {"accion": "metrica", "claridad": 10, "metrica": {"metric": "horas_imputadas"},
                "grafico": {"tipo": "pie_chart", "x": "no_existe", "y": ["horas"]}, "titulo": "Horas"}
PLAN_SQL = {"accion": "sql", "claridad": 10, "sql": "SELECT SUM(horas) AS horas FROM ana_v_imputaciones"}


def _preguntar(db, usuario, pregunta="¿Cuántas horas se han imputado?", org=ORG_A, **kw):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.analitica import servicio
    with con_empresa(db, org):
        return servicio.preguntar(db, usuario, pregunta, **kw)


# ── 1. Puros: aclarar ────────────────────────────────────────────────────────

def test_aclarar_solo_con_dudas_concretas_y_por_debajo_del_umbral():
    from app.services.analitica.pregunta import aclarar
    plan = {"accion": "metrica", "claridad": 3,
            "aclaracion": {"motivo": "año", "preguntas": [{"texto": "¿Qué año?"},
                                                         {"texto": "¿Natural o fiscal?",
                                                          "opciones": ["¿Año natural?", "Año fiscal"]}]}}
    v = aclarar.evaluar(plan, umbral=6)
    assert v.hay_que_preguntar and v.claridad == 3
    assert v.preguntas[0]["opciones"] == ["Año natural", "Año fiscal"]   # con opciones primero y sin «¿?»
    assert not aclarar.evaluar(plan, umbral=0).hay_que_preguntar          # 0 = nunca
    assert not aclarar.evaluar({"accion": "aclarar", "claridad": 2}, umbral=6).hay_que_preguntar   # sin dudas
    assert not aclarar.evaluar({**plan, "claridad": 9}, umbral=6).hay_que_preguntar
    assert aclarar.pregunta_con_aclaraciones("¿Ventas?", ["Año fiscal", " "]) == "¿Ventas? (Año fiscal)"


# ── 2. Puros: verificación, gráficos, confianza, ejemplos, plantillas ───────

@pytest.mark.parametrize("pregunta,intencion", [
    ("¿Cuántas horas en marzo?", "ventana_temporal"),
    ("How many hours last month?", "ventana_temporal"),
    ("上个月的工时是多少", "ventana_temporal"),
    ("Evolución mensual de horas", "serie_temporal"),
    ("Hours by project", "desglose"),
    ("按项目统计工时", "desglose"),
    ("Top 5 proyectos por horas", "ranking"),
    ("¿Por qué han subido las horas?", "cambio"),
])
def test_patrones_de_intencion_en_los_tres_idiomas(pregunta, intencion):
    from app.services.analitica.pregunta.verificacion import intenciones
    assert intencion in intenciones(pregunta)


def test_por_que_no_es_un_desglose():
    from app.services.analitica.pregunta.verificacion import intenciones
    assert "desglose" not in intenciones("¿Por qué han subido las horas?")


def test_verificacion_ventana_temporal_en_metrica_y_en_sql():
    from app.services.analitica.catalogo.esquema import desde_semilla
    from app.services.analitica.catalogo.vistas import semilla
    from app.services.analitica.pregunta.verificacion import verificar
    esquema = desde_semilla(semilla("entidades"))
    comun = dict(columnas=["horas"], filas=[[8.0]], truncado=False, decision={"en_directo": True, "motor": "postgres"},
                 metrica={"clave": "horas_imputadas", "estado": "certificada"}, esquema=esquema)
    sin = verificar("¿Horas en marzo de 2026?", accion="metrica", consulta={"metric": "horas_imputadas"},
                    sql_modelo=None, **comun)
    con = verificar("¿Horas en marzo de 2026?", accion="metrica",
                    consulta={"metric": "horas_imputadas", "time": {"start": "2026-03-01", "end": "2026-03-31"}},
                    sql_modelo=None, **comun)
    estado = {c["nombre"]: c["estado"] for c in sin}
    assert estado["ventana_temporal"] == "fallo" and estado["gobernada"] == "ok"
    assert {c["nombre"]: c["estado"] for c in con}["ventana_temporal"] == "ok"
    fecha = esquema.entidad("imputaciones").columna_fecha
    sql = verificar("¿Horas en marzo de 2026?", accion="sql", consulta=None,
                    sql_modelo=f"SELECT SUM(horas) FROM ana_v_imputaciones WHERE {fecha} >= '2026-03-01'", **comun)
    estado_sql = {c["nombre"]: c for c in sql}
    assert estado_sql["ventana_temporal"]["estado"] == "ok"
    assert estado_sql["gobernada"]["estado"] == "atencion" and estado_sql["gobernada"]["codigo"] == "gobernada.atencion"


def test_graficos_con_lista_blanca_comprobada_contra_los_datos():
    from app.services.analitica.salida import graficos
    assert graficos.proponer(["horas"], [[8.0]])["tipo"] == "kpi_card"
    serie = graficos.proponer(["mes", "horas"], [["2026-01-01", 3], ["2026-02-01", 5]])
    assert serie["tipo"] == "timeseries_line" and serie["x"] == "mes" and serie["y"] == ["horas"]
    muchas = [[f"p{i}", i] for i in range(20)]
    tarta = graficos.proponer(["p", "h"], muchas, sugerencia={"tipo": "pie_chart", "x": "p", "y": ["h"]})
    assert tarta["tipo"] == "bar_chart" and tarta["origen"] == "forma"      # 20 porciones no son una tarta
    negativa = graficos.proponer(["p", "h"], [["a", -1], ["b", 2]], sugerencia={"tipo": "pie_chart", "x": "p", "y": ["h"]})
    assert negativa["tipo"] != "pie_chart"
    assert graficos.proponer(["a", "b"], [], sugerencia={"tipo": "inventado"})["tipo"] == "table"
    assert not graficos.encaja("scatter_chart", "p", ["h"], ["p", "h"], [["x", 1], ["y", 2]])
    assert not graficos.encaja("map_points", None, [], ["lat", "lon"], [[95, 10]])


def test_confianza_explicable():
    from app.services.analitica.salida.confianza import calcular
    alta = calcular(accion="metrica", estado_metrica="certificada", checks=[], ejemplo=True, intentos=0)
    assert alta["valor"] == 0.95 and not alta["fragil"]
    fallo = {"nombre": "ventana_temporal", "estado": "fallo", "codigo": "ventana_temporal.fallo"}
    baja = calcular(accion="sql", estado_metrica=None, checks=[fallo], ejemplo=False, intentos=1)
    assert baja["valor"] == 0.35 and baja["fragil"]
    assert {f["codigo"] for f in baja["factores"]} >= {"base.sql", "ventana_temporal.fallo", "intentos_de_correccion"}


def test_ejemplos_normalizados_y_parecido_tambien_en_chino():
    from app.services.analitica.mejora.ejemplos import normalizar, parecido
    assert normalizar("¿Cuántas HORAS, en total?") == "cuantas horas en total"
    assert parecido("horas imputadas por proyecto", "¿horas imputadas por cada proyecto?") > 0.5
    assert parecido("按项目统计工时", "按项目的工时") > 0.2
    assert parecido("horas", "facturas pendientes") == 0.0


def test_plantillas_deterministas_en_tres_idiomas():
    from app.services.analitica.salida import narrativa
    textos = {i: narrativa.determinista(i, accion="metrica", metrica={"clave": "horas", "estado": "certificada"},
                                        columnas=["a", "b"], filas=[[1, 2], [3, 4]], truncado=False)
              for i in ("es", "en", "zh")}
    assert "filas" in textos["es"] and "rows" in textos["en"] and "行" in textos["zh"]
    assert len(set(textos.values())) == 3
    assert "datos" in narrativa.determinista("es", accion="sql", metrica=None, columnas=["a"], filas=[], truncado=False)


# ── 3. Con base de datos: el flujo ───────────────────────────────────────────

def test_metrica_certificada_responde_con_recibo_conversacion_y_auditoria(motor, guion, ajustes_f2, monkeypatch):
    from app.core.config import settings
    from app.db.contexto_de_tenant import con_empresa
    from app.models.analitica import AnaliticaPregunta
    from app.services.analitica import servicio
    monkeypatch.setattr(settings, "ANALITICA_CLAVE_FIRMA", _clave())
    _certificar(motor)
    g = guion(PLAN_METRICA)
    admin = _usuario(motor, "admin-test-id")
    r = _preguntar(motor, admin)
    assert r["tipo"] == "respuesta" and r["accion"] == "metrica" and r["estado"] == "ok"
    assert r["filas"] == [[8.0]] and r["metrica"]["clave"] == "horas_imputadas"
    assert r["grafico"]["tipo"] == "kpi_card"            # la tarta del modelo no encaja: se cae a la forma
    assert r["recibo"]["firmado"] and r["confianza"]["valor"] >= 0.85
    assert r["motor"]["motor"] in ("sqlite", "postgres", "duckdb") and r["conversacion_id"]
    assert g.planes_pedidos == 1
    # El SQL de la métrica lo compone el sistema: el modelo no vio ninguna expresión.
    assert "SUM(" not in g.llamadas[0]["mensaje"]
    with con_empresa(motor, ORG_A):
        fila = motor.query(AnaliticaPregunta).filter(AnaliticaPregunta.id == r["pregunta_id"]).one()
        assert fila.conversacion_id == r["conversacion_id"] and json.loads(fila.respuesta)["texto"]
        assert fila.tokens == 100 and fila.confianza == r["confianza"]["valor"]
        recibo = servicio.recibo(motor, admin, r["recibo"]["id"], verificar=True)
    assert recibo["verificacion"]["valido"] and recibo["recibo"]["pregunta"].startswith("¿Cuántas horas")
    from app.db.session import sin_filtro_de_tenant
    from app.models.enterprise import AuditLog
    with sin_filtro_de_tenant(motor):
        eventos = [e for e in motor.query(AuditLog).filter(AuditLog.resource_id == r["pregunta_id"]).all()
                   if '"analitica.pregunta"' in (e.metadata_ or "")]
    assert eventos, "falta el evento encadenado analitica.pregunta"
    meta = json.loads(eventos[-1].metadata_)
    assert meta["huella_pregunta"] and "Cuántas horas" not in eventos[-1].metadata_   # la huella, no el texto


def test_pregunta_ambigua_pide_aclaracion_sin_ejecutar(motor, guion, ajustes_f2):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.analitica import AnaliticaPregunta
    _certificar(motor)
    guion({"accion": "aclarar", "claridad": 3,
           "aclaracion": {"motivo": "periodo", "preguntas": [{"texto": "¿Qué periodo?",
                                                             "opciones": ["Este mes", "Este año"]}]}})
    admin = _usuario(motor, "admin-test-id")
    r = _preguntar(motor, admin, "¿Cuántas horas?")
    assert r["tipo"] == "aclaracion" and r["aclaracion"]["preguntas"][0]["opciones"] == ["Este mes", "Este año"]
    with con_empresa(motor, ORG_A):
        fila = motor.query(AnaliticaPregunta).filter(AnaliticaPregunta.id == r["pregunta_id"]).one()
        assert fila.estado == "aclarar" and fila.recibo_id is None and fila.sql is None
    # La respuesta a la aclaración sigue la conversación y el modelo ve el turno anterior. El plan acota al
    # periodo elegido («Este año»): sin fecha, la verificación `ventana_temporal` lo manda corregir (verificacion.py).
    g = guion({**PLAN_METRICA, "metrica": {"metric": "horas_imputadas",
                                           "time": {"start": "2026-01-01", "end": "2026-12-31"}}})
    r2 = _preguntar(motor, admin, "¿Cuántas horas?", conversacion_id=r["conversacion_id"], aclaraciones=["Este año"])
    assert r2["tipo"] == "respuesta" and r2["conversacion_id"] == r["conversacion_id"]
    assert "ACLARACIÓN PEDIDA" in g.llamadas[0]["mensaje"] and "(Este año)" in g.llamadas[0]["mensaje"]


def test_sql_libre_cuando_no_hay_metrica(motor, guion, ajustes_f2):
    guion(PLAN_SQL)
    admin = _usuario(motor, "admin-test-id")
    r = _preguntar(motor, admin, "Suma de horas de todas las imputaciones")
    assert r["accion"] == "sql" and r["filas"] == [[8.0]]
    assert f"organization_id = '{ORG_A}'" in r["sql"]          # la política reescribió el filtro de empresa
    assert {c["nombre"]: c["estado"] for c in r["verificacion"]}["gobernada"] == "atencion"


def test_sql_libre_apagado_no_se_ofrece_y_se_audita_si_el_modelo_insiste(motor, guion, ajustes_f2, monkeypatch):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.analitica import AnaliticaPregunta
    monkeypatch.setattr(ajustes_f2, "ANALITICA_SQL_LIBRE", False)
    monkeypatch.setattr(ajustes_f2, "ANALITICA_REINTENTOS", 0)
    g = guion(PLAN_SQL)
    admin = _usuario(motor, "admin-test-id")
    with pytest.raises(ErrorDeDominio) as e:
        _preguntar(motor, admin, "Suma de horas")
    assert e.value.code == "analitica_sin_metrica_sql_apagado"
    assert "NO permite SQL libre" in g.llamadas[0]["sistema"] and "### ana_v_" not in g.llamadas[0]["mensaje"]
    with con_empresa(motor, ORG_A):
        rechazos = motor.query(AnaliticaPregunta).filter(
            AnaliticaPregunta.organization_id == ORG_A, AnaliticaPregunta.estado == "rechazada",
            AnaliticaPregunta.conversacion_id == e.value.params["conversacion_id"]).all()
        assert rechazos and rechazos[-1].motivo_rechazo.startswith("analitica_sql_libre_desactivado")
        final = motor.query(AnaliticaPregunta).filter(AnaliticaPregunta.id == e.value.params["pregunta_id"]).one()
        assert final.estado == "error" and final.respuesta


def test_metrica_sin_certificar_no_se_elige(motor, guion, ajustes_f2, monkeypatch):
    monkeypatch.setattr(ajustes_f2, "ANALITICA_REINTENTOS", 0)
    _a_borrador(motor)                          # PENDIENTE 102: sin ninguna certificada
    g = guion(PLAN_METRICA)
    admin = _usuario(motor, "admin-test-id")
    with pytest.raises(ErrorDeDominio) as e:
        _preguntar(motor, admin)
    assert e.value.code == "analitica_plan_no_valido"
    assert "ninguna certificada" in g.llamadas[0]["mensaje"]


def test_plan_rechazado_se_corrige_y_el_rechazo_queda_auditado(motor, guion, ajustes_f2):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.analitica import AnaliticaPregunta
    g = guion({"accion": "sql", "claridad": 10, "sql": "DELETE FROM ana_v_imputaciones"}, PLAN_SQL)
    admin = _usuario(motor, "admin-test-id")
    r = _preguntar(motor, admin, "Suma de horas")
    assert r["intentos"] == 1 and r["filas"] == [[8.0]] and g.planes_pedidos == 2
    assert "analitica_sql_rechazado" in g.llamadas[1]["mensaje"]          # el motivo vuelve al modelo
    assert r["confianza"]["valor"] < 0.6
    with con_empresa(motor, ORG_A):
        assert motor.query(AnaliticaPregunta).filter(AnaliticaPregunta.conversacion_id == r["conversacion_id"],
                                                     AnaliticaPregunta.estado == "rechazada").count() == 1


def test_limite_de_preguntas_por_minuto(motor, guion, ajustes_f2, monkeypatch):
    monkeypatch.setattr(ajustes_f2, "ANALITICA_PREGUNTAS_POR_MINUTO", 1)
    guion(PLAN_SQL, PLAN_SQL)
    admin = _usuario(motor, "admin-test-id")
    _preguntar(motor, admin, "Suma de horas")
    with pytest.raises(ErrorDeDominio) as e:
        _preguntar(motor, admin, "Suma de horas otra vez")
    assert e.value.code == "analitica_limite_por_minuto" and e.value.status_code == 429


def test_tope_de_gasto_por_empresa(motor, guion, ajustes_f2, monkeypatch):
    from app.services.analitica.pregunta import limites
    monkeypatch.setattr(ajustes_f2, "ANALITICA_GASTO_DIARIO_USD", 5.0)
    monkeypatch.setattr(limites, "gasto_de_hoy", lambda db, org: 5.01 if org == ORG_A else 0.0)
    g = guion(PLAN_SQL)
    admin = _usuario(motor, "admin-test-id")
    with pytest.raises(ErrorDeDominio) as e:
        _preguntar(motor, admin, "Suma de horas")
    assert e.value.code == "analitica_tope_de_gasto" and g.planes_pedidos == 0


def test_la_respuesta_sale_en_el_idioma_de_quien_pregunta(motor, guion, ajustes_f2):
    from app.services.analitica.pregunta.flujo import resolver_idioma
    _certificar(motor)
    admin = _usuario(motor, "admin-test-id")
    assert resolver_idioma(motor, admin, "zh-CN,zh;q=0.9") == "zh"
    assert resolver_idioma(motor, admin, "en") == "en"
    g = guion({**PLAN_METRICA, "grafico": None})
    r = _preguntar(motor, admin, "总共有多少工时？", idioma="zh")
    assert r["idioma"] == "zh" and "«zh»" in g.llamadas[0]["sistema"]
    assert "指标" in r["texto"]                                   # plantilla determinista en chino (filas a la IA = 0)
    g = guion({**PLAN_METRICA, "grafico": None})
    r = _preguntar(motor, admin, "How many hours in total?", idioma="en")
    assert r["idioma"] == "en" and "metric" in r["texto"]


def test_la_narrativa_del_modelo_ve_como_mucho_las_filas_permitidas(motor, guion, ajustes_f2, monkeypatch):
    monkeypatch.setattr(ajustes_f2, "ANALITICA_FILAS_A_LA_IA", 1)
    _certificar(motor)
    g = guion(PLAN_METRICA, texto="Se han imputado 8 horas.")
    r = _preguntar(motor, _usuario(motor, "admin-test-id"))
    assert r["texto"] == "Se han imputado 8 horas." and len(g.llamadas) == 2
    assert r["uso"]["tokens"] == 150


def test_aislamiento_de_conversaciones_entre_empresas_y_personas(motor, guion, ajustes_f2):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.analitica import servicio
    guion(PLAN_SQL)
    admin = _usuario(motor, "admin-test-id")
    r = _preguntar(motor, admin, "Suma de horas")
    otra_empresa = _usuario(motor, "outsider-test-id")
    companero = _usuario(motor, "dev-test-id")
    with con_empresa(motor, ORG_B), pytest.raises(ErrorDeDominio) as e:
        servicio.conversacion(motor, otra_empresa, r["conversacion_id"])
    assert e.value.status_code == 404
    with con_empresa(motor, ORG_A), pytest.raises(ErrorDeDominio) as e:
        servicio.conversacion(motor, companero, r["conversacion_id"])
    assert e.value.code == "analitica_conversacion_no_encontrada"
    # Tampoco se puede seguir la conversación ajena.
    guion(PLAN_SQL)
    with pytest.raises(ErrorDeDominio) as e:
        _preguntar(motor, otra_empresa, "Suma de horas", org=ORG_B, conversacion_id=r["conversacion_id"])
    assert e.value.status_code == 404
    with con_empresa(motor, ORG_A):
        assert servicio.conversaciones(motor, companero)["total"] == 0
        propia = servicio.conversacion(motor, admin, r["conversacion_id"])
        assert [t["pregunta_id"] for t in propia["turnos"]] == [r["pregunta_id"]]
        assert servicio.historial(motor, admin)["total"] == 1


def test_el_contexto_del_modelo_es_de_la_empresa_y_sin_columnas_vetadas(motor, guion, ajustes_f2):
    g = guion(PLAN_SQL)
    empleado = _usuario(motor, "dev-test-id")   # sin costes.ver: la columna salarial no existe para el modelo
    try:
        _preguntar(motor, empleado, "Suma de horas")
    except ErrorDeDominio:
        pass
    mensaje = g.llamadas[0]["mensaje"]
    assert "### ana_v_imputaciones" in mensaje and not re.search(r"^- coste \(", mensaje, re.MULTILINE)
    assert ORG_B not in mensaje and g.llamadas[0]["org"] == ORG_A


def test_ejemplo_validado_se_reutiliza_sin_llamar_al_modelo(motor, guion, ajustes_f2):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.analitica import servicio
    _certificar(motor)
    guion(PLAN_METRICA)
    admin = _usuario(motor, "admin-test-id")
    r = _preguntar(motor, admin, "Horas imputadas totales")
    with con_empresa(motor, ORG_A):
        ej = servicio.guardar_ejemplo(motor, admin, r["pregunta_id"])
    assert ej["plan"]["metric"] == "horas_imputadas" and ej["tipo"] == "validada"
    g = guion()                                     # sin planes: si se pide uno, falla
    r2 = _preguntar(motor, admin, "¿Horas imputadas totales?")
    assert r2["ejemplo_id"] == ej["id"] and g.planes_pedidos == 0 and r2["filas"] == [[8.0]]


def test_valorar_solo_lo_propio(motor, guion, ajustes_f2):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.analitica import servicio
    guion(PLAN_SQL)
    admin = _usuario(motor, "admin-test-id")
    r = _preguntar(motor, admin, "Suma de horas")
    with con_empresa(motor, ORG_A):
        assert servicio.valorar(motor, admin, r["pregunta_id"], -1, "no cuadra")["valor"] == -1
        assert servicio.valorar(motor, admin, r["pregunta_id"], 1)["valor"] == 1     # se sobrescribe
        with pytest.raises(ErrorDeDominio) as e:
            servicio.valorar(motor, _usuario(motor, "dev-test-id"), r["pregunta_id"], 1)
    assert e.value.status_code == 404


def test_borrar_conversacion_respeta_el_bloqueo_legal(motor, guion, ajustes_f2):
    from app.db.bloqueo_legal import BloqueoLegalActivo
    from app.db.contexto_de_tenant import con_empresa
    from app.models.analitica import AnaliticaConversacion, AnaliticaRecibo
    from app.models.governance import LegalHold
    from app.services.analitica import servicio
    guion(PLAN_SQL, PLAN_SQL)
    admin = _usuario(motor, "admin-test-id")
    bloqueada = _preguntar(motor, admin, "Suma de horas")
    libre = _preguntar(motor, admin, "Suma de horas de nuevo")
    with con_empresa(motor, ORG_A):
        motor.add(LegalHold(organization_id=ORG_A, case_reference="CASO-1", entity="analitica_preguntas",
                            field="id", value=bloqueada["pregunta_id"], is_active=True))
        motor.commit()
        with pytest.raises(BloqueoLegalActivo):
            servicio.borrar_conversacion(motor, admin, bloqueada["conversacion_id"])
        servicio.borrar_conversacion(motor, admin, libre["conversacion_id"])
        assert motor.query(AnaliticaConversacion).filter(AnaliticaConversacion.id == libre["conversacion_id"]).count() == 0
        assert motor.query(AnaliticaRecibo).filter(AnaliticaRecibo.id == libre["recibo"]["id"]).count() == 0
        assert motor.query(AnaliticaConversacion).filter(
            AnaliticaConversacion.id == bloqueada["conversacion_id"]).count() == 1


def test_explicar_el_cambio_entre_dos_periodos(motor, ajustes_f2):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.analitica import servicio
    _certificar(motor)
    admin = _usuario(motor, "admin-test-id")
    with con_empresa(motor, ORG_A):
        r = servicio.explicar_cambio(motor, admin, "horas_imputadas", {"start": "2026-11-02", "end": "2026-11-02"},
                                     {"start": "2026-11-03", "end": "2026-11-03"})
    assert r["resumen"]["total_a"] == 3.0 and r["resumen"]["total_b"] == 5.0
    assert r["resumen"]["diferencia"] == 2.0 and r["resumen"]["variacion_pct"] == pytest.approx(66.67, 0.01)
    assert len(r["recibos"]) == 2 and len(r["pregunta_ids"]) == 2


def test_el_streaming_emite_las_fases_en_orden(motor, guion, ajustes_f2):
    from app.db.contexto_de_tenant import con_empresa
    from app.services.analitica import servicio
    _certificar(motor)
    guion(PLAN_METRICA)
    admin = _usuario(motor, "admin-test-id")
    with con_empresa(motor, ORG_A):
        eventos = list(servicio.preguntar_eventos(motor, admin, "¿Cuántas horas?"))
    fases = [e["fase"] for e in eventos if e["tipo"] == "fase"]
    assert fases == ["entendiendo", "consultando", "verificando", "dibujando", "redactando"]
    assert eventos[-1]["tipo"] == "respuesta"


def test_la_ia_caida_da_un_error_con_codigo_y_fila_final(motor, ajustes_f2, monkeypatch):
    from app.services.analitica.pregunta import ia

    def caida(*a, **k):
        raise ia.IANoDisponible("analitica_ia_no_disponible")
    monkeypatch.setattr(ia, "llamar", caida)
    with pytest.raises(ErrorDeDominio) as e:
        _preguntar(motor, _usuario(motor, "admin-test-id"), "Suma de horas")
    assert e.value.code == "analitica_ia_no_disponible" and e.value.status_code == 503
    assert e.value.params["pregunta_id"]


def test_rgpd_copia_incluye_la_respuesta(motor, guion, ajustes_f2):
    from app.services.analitica.gobierno import rgpd
    guion(PLAN_SQL)
    admin = _usuario(motor, "admin-test-id")
    _preguntar(motor, admin, "Suma de horas")
    copia = rgpd.copia(motor, admin.id, ORG_A)
    turnos = [p for p in copia["analytics_questions"] if p["answer"]]
    assert turnos and turnos[-1]["language"] == "es"


# ── 4. API y estructura ──────────────────────────────────────────────────────

def test_guardas_de_la_api_f2(client, sub_token, dev_token):
    assert client.post("/api/v1/analitica/preguntar", json={"pregunta": "x"}, headers=auth(sub_token)).status_code == 403
    assert client.post("/api/v1/analitica/preguntar/stream", json={"pregunta": "x"},
                       headers=auth(sub_token)).status_code == 403
    assert client.get("/api/v1/analitica/conversaciones", headers=auth(sub_token)).status_code == 403
    assert client.post("/api/v1/analitica/preguntas/x/ejemplo", json={}, headers=auth(dev_token)).status_code == 403
    assert client.post("/api/v1/analitica/conversaciones", json={}, headers=auth(sub_token)).status_code == 403
    assert client.delete("/api/v1/analitica/conversaciones/x", headers=auth(sub_token)).status_code == 403
    assert client.post("/api/v1/analitica/preguntas/x/valorar", json={"valor": 1},
                       headers=auth(sub_token)).status_code == 403
    assert client.post("/api/v1/analitica/metricas/horas_imputadas/explicar", json={},
                       headers=auth(sub_token)).status_code == 403


def test_api_preguntar_con_idioma_de_la_interfaz(client, admin_token, motor, guion, ajustes_f2):
    _certificar(motor)
    guion(PLAN_METRICA)
    r = client.post("/api/v1/analitica/preguntar", json={"pregunta": "How many hours?"},
                    headers={**auth(admin_token), "X-Idioma": "en"})
    assert r.status_code == 200, r.text
    datos = r.json()["data"]
    assert datos["tipo"] == "respuesta" and datos["idioma"] == "en"


def test_ajustes_nuevos_en_catalogo_entorno_y_referencia():
    from app.core.config import settings
    from app.services.settings_service._catalogo import RUNTIME_FLAG_GROUPS
    claves = {c for c, *_ in RUNTIME_FLAG_GROUPS["analitica"]}
    nuevos = ("ANALITICA_GASTO_DIARIO_USD", "ANALITICA_REINTENTOS", "ANALITICA_UMBRAL_CLARIDAD",
              "ANALITICA_MEMORIA_TURNOS", "ANALITICA_FILAS_A_LA_IA", "ANALITICA_TOKENS_MAX")
    referencia = (RAIZ / "docs" / "REFERENCIA_DE_AJUSTES.md").read_text(encoding="utf-8")
    entorno = (RAIZ / ".env.example").read_text(encoding="utf-8")
    for clave in nuevos:
        assert hasattr(settings, clave), clave
        assert clave in claves, clave
        assert f"`{clave}`" in referencia and clave in entorno, clave


def test_codigos_de_error_f2_en_los_tres_idiomas():
    from app.core.codigos_de_error import TODOS
    codigos = ("analitica_pregunta_vacia", "analitica_limite_por_minuto", "analitica_tope_de_gasto",
               "analitica_ia_no_disponible", "analitica_ia_bloqueada", "analitica_plan_no_valido",
               "analitica_sin_respuesta", "analitica_sin_metrica_sql_apagado", "analitica_conversacion_no_encontrada",
               "analitica_pregunta_no_encontrada", "analitica_dimension_no_valida", "analitica_ejemplo_sin_plan",
               "analitica_error_interno")
    for idioma in ("es", "en", "zh"):
        texto = (RAIZ / "frontend" / "src" / "i18n" / "langs" / f"{idioma}.mjs").read_text(encoding="utf-8")
        for c in codigos:
            assert c in TODOS and re.search(rf"^\s+{c}: \"", texto, re.MULTILINE), (idioma, c)


def test_columna_respuesta_en_modelo_y_migracion():
    from app.models.analitica import AnaliticaPregunta
    assert "respuesta" in AnaliticaPregunta.__table__.columns
    migracion = (RAIZ / "alembic" / "versions" / "215_motor_analitico.py").read_text(encoding="utf-8")
    assert 'sa.Column("respuesta", sa.Text(), nullable=True)' in migracion


def test_el_modulo_de_ia_analitica_existe():
    from app.services.ai_provider_service import MODULOS_DE_IA
    assert "analitica" in MODULOS_DE_IA


def test_el_nombre_del_producto_de_origen_no_aparece_en_f2():
    prohibido = re.compile("contec" + "intelligence", re.IGNORECASE)
    ficheros = [f for d in ("pregunta", "explicar", "mejora", "salida")
                for f in (RAIZ / "app" / "services" / "analitica" / d).rglob("*.py")]
    ficheros += list((RAIZ / "app" / "data" / "analitica" / "verificacion").glob("*.yaml")) + [Path(__file__)]
    assert [str(f) for f in ficheros if prohibido.search(f.read_text(encoding="utf-8"))] == []


def test_sin_aclarar_llega_hasta_el_flujo_29_11():
    """29-11-2026: «contesta igual» (sin_aclarar) no pide aclaración; antes el servidor lo ignoraba."""
    import inspect
    from app.api.v1.endpoints import analitica as api
    from app.services.analitica import servicio
    from app.services.analitica.pregunta import flujo

    assert "sin_aclarar" in api.PreguntaIn.model_fields
    assert "sin_aclarar" in inspect.signature(servicio.preguntar).parameters
    assert "sin_aclarar" in inspect.signature(flujo.eventos).parameters
    assert "and not sin_aclarar" in inspect.getsource(flujo.eventos)


def test_codigos_de_error_del_motor_en_el_catalogo_29_11():
    from app.core.codigos_de_error import TODOS as CODIGOS
    for codigo in ("analitica_sql_rechazado", "analitica_limite_por_minuto", "analitica_sod_certificacion",
                   "analitica_tope_de_gasto", "analitica_sin_respuesta"):
        assert codigo in CODIGOS, codigo
