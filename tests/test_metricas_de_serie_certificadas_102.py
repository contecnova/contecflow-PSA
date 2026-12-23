"""PENDIENTE 102 (22-12-2026): el panel del empleado salía roto tal como se instala.

Todas las métricas de serie se sembraban en `borrador` y `servicio.consultar_metrica` responde 403
`analitica_metrica_no_certificada` a quien no tiene `analitica.catalogo` (25×403 en el e2e, «Horas imputadas no está
certificada» en «Mi día»). Ahora (docs/MOTOR_ANALITICO.md §19, INVENTARIO_GRC_BPM §7.56):

1. La siembra certifica por el producto las de serie con la definición de fábrica tal cual y servibles (compilan o su
   cálculo existe): `certificada_por` vacío y UN evento `APPROVE` encadenado (`analitica.certificar.sistema`).
2. Las que crea la empresa siguen naciendo en borrador y necesitan certificación con separación de funciones (D9).
3. El empleado sin `analitica.catalogo` consulta `horas_imputadas` (servicio y API): 200.
4. Editar la definición la devuelve a borrador (D9, `origen='empresa'`) y la siembra siguiente no la toca.
5. Empresas ya sembradas en borrador se arreglan solas al sincronizar; una retirada a propósito se respeta.
6. Una versión nueva de semilla que cambia la definición: caduca la certificación anterior y la nueva la certifica el
   producto (los dos eventos en la cadena).
7. Toda declarativa de serie compila y toda calculada tiene su cálculo (la puerta de la certificación del producto).

Escrito sin ejecutar: se ejecuta en la prueba final.
"""
from __future__ import annotations

import pytest

from app.core.errores import ErrorDeDominio
from tests.conftest import auth
from tests.test_motor_analitico_f1 import ORG_A, _usuario, motor  # noqa: F401  (fixture)

pytest.importorskip("sqlglot")


def _metrica(db, clave, org=ORG_A):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.analitica import AnaliticaMetrica
    with con_empresa(db, org):
        return db.query(AnaliticaMetrica).filter(AnaliticaMetrica.organization_id == org,
                                                 AnaliticaMetrica.clave == clave).one()


def _eventos(db, evento, org=ORG_A):
    from app.db.contexto_de_tenant import con_empresa
    from app.models.enterprise import AuditLog
    from app.services.audit import metadatos
    with con_empresa(db, org):
        filas = db.query(AuditLog).filter(AuditLog.organization_id == org,
                                          AuditLog.resource == "analitica_metricas").all()
    return [f for f in filas if metadatos(f).get("evento") == evento]


def _sincronizar(db, org=ORG_A) -> dict:
    from app.db.contexto_de_tenant import con_empresa
    from app.services.analitica.catalogo import semilla
    with con_empresa(db, org):
        informe = semilla.sincronizar_empresa(db, org)
        db.commit()
    return informe


# ── 1. La siembra certifica por el producto, con rastro ─────────────────────

def test_la_siembra_deja_certificadas_las_de_serie_con_auditoria(motor):  # noqa: F811
    from app.services.analitica.catalogo.fichas import metricas_de_semilla
    from app.services.audit import metadatos
    m = _metrica(motor, "horas_imputadas")
    assert (m.estado, m.origen, m.certificada_por) == ("certificada", "semilla", None)
    assert m.certificada_en is not None
    eventos = _eventos(motor, "analitica.certificar.sistema")
    assert len(eventos) == 1                                       # uno por sincronización, no uno por métrica
    e = eventos[0]
    assert e.action == "APPROVE" and e.user_id is None and len(e.resource_name or "") <= 255
    certificadas = {c["clave"]: c["version"] for c in metadatos(e)["metricas"]}
    assert certificadas["horas_imputadas"] == m.version
    assert len(certificadas) == len(metricas_de_semilla())         # todas las de serie son servibles
    assert metadatos(e)["motivo"]


def test_sincronizar_otra_vez_no_repite_ni_audita(motor):  # noqa: F811
    informe = _sincronizar(motor)
    assert informe["certificadas_producto"] == [] and informe["descertificadas"] == []
    assert len(_eventos(motor, "analitica.certificar.sistema")) == 1


# ── 2. Lo que crea la empresa sigue D9 ───────────────────────────────────────

def test_la_metrica_propia_nace_en_borrador_y_la_siembra_no_la_certifica(motor):  # noqa: F811
    from app.db.contexto_de_tenant import con_empresa
    from app.services.analitica.metricas import gobierno
    admin = _usuario(motor, "admin-test-id")
    with con_empresa(motor, ORG_A):
        hecha = gobierno.crear(motor, admin, ORG_A, {"clave": "horas_propias_102", "tipo": "declarativa",
                                                    "entidad_base": "imputaciones", "expresion": "SUM(horas)"})
    assert hecha["estado"] == "borrador" and hecha["origen"] == "empresa"
    _sincronizar(motor)
    assert _metrica(motor, "horas_propias_102").estado == "borrador"


# ── 3. El empleado ve su panel ───────────────────────────────────────────────

def test_el_empleado_sin_catalogo_consulta_horas_imputadas(motor):  # noqa: F811
    from app.db.contexto_de_tenant import con_empresa
    from app.services.analitica import servicio
    from app.services.analitica.gobierno.alcance import capacidades
    from app.services.analitica.metricas.modelo import MetricQuery
    empleado = _usuario(motor, "dev-test-id")
    assert "analitica.catalogo" not in capacidades(motor, empleado)
    with con_empresa(motor, ORG_A):
        r = servicio.consultar_metrica(motor, empleado, "horas_imputadas", MetricQuery(metric="horas_imputadas"))
    # En SQLite (pruebas) la consulta trae siempre el aviso «desarrollo: …» (sin tiempo máximo); ninguno más.
    assert r["metrica"]["estado"] == "certificada" and [a for a in r["avisos"] if not a.startswith("desarrollo:")] == []


def test_la_api_responde_200_al_empleado(client, dev_token, motor):  # noqa: F811
    r = client.post("/api/v1/analitica/metricas/horas_imputadas/consultar",
                    json={"consulta": {"metric": "horas_imputadas", "dimensions": [], "filters": []}, "canal": "panel",
                          "pregunta": "panel: mi_trabajo/horas_semana"}, headers=auth(dev_token))
    assert r.status_code == 200, r.text


# ── 4. Cambiar la definición la descertifica (D9) ────────────────────────────

def test_editar_la_definicion_la_devuelve_a_borrador_y_la_siembra_la_respeta(motor):  # noqa: F811
    from app.db.contexto_de_tenant import con_empresa
    from app.services.analitica import servicio
    from app.services.analitica.metricas import gobierno
    from app.services.analitica.metricas.modelo import MetricQuery
    admin = _usuario(motor, "admin-test-id")
    with con_empresa(motor, ORG_A):
        editada = gobierno.editar(motor, admin, ORG_A, "horas_imputadas", {"expresion": "SUM(horas) / 8"})
    assert (editada["estado"], editada["origen"], editada["certificada_por"]) == ("borrador", "empresa", None)
    _sincronizar(motor)
    assert _metrica(motor, "horas_imputadas").estado == "borrador"    # la empresa decide: D9 con SoD
    empleado = _usuario(motor, "dev-test-id")
    with con_empresa(motor, ORG_A), pytest.raises(ErrorDeDominio) as e:
        servicio.consultar_metrica(motor, empleado, "horas_imputadas", MetricQuery(metric="horas_imputadas"))
    assert e.value.code == "analitica_metrica_no_certificada"


# ── 5. Las empresas ya sembradas se arreglan solas; lo retirado se respeta ──

def test_una_empresa_sembrada_en_borrador_se_arregla_al_sincronizar_y_la_retirada_sigue(motor):  # noqa: F811
    from app.db.contexto_de_tenant import con_empresa
    from app.models.analitica import AnaliticaMetrica
    with con_empresa(motor, ORG_A):
        for m in motor.query(AnaliticaMetrica).filter(AnaliticaMetrica.organization_id == ORG_A):
            m.estado, m.certificada_por, m.certificada_en = "borrador", None, None   # como sembraba antes del 102
        motor.query(AnaliticaMetrica).filter(AnaliticaMetrica.organization_id == ORG_A,
                                             AnaliticaMetrica.clave == "tickets_abiertos").one().estado = "retirada"
        motor.commit()
    informe = _sincronizar(motor)
    claves = {c["clave"] for c in informe["certificadas_producto"]}
    assert "horas_imputadas" in claves and "tickets_abiertos" not in claves
    assert _metrica(motor, "horas_imputadas").estado == "certificada"
    assert _metrica(motor, "tickets_abiertos").estado == "retirada"
    assert len(_eventos(motor, "analitica.certificar.sistema")) == 2


# ── 6. Una versión nueva de semilla que cambia la definición ─────────────────

def test_la_semilla_que_cambia_la_definicion_caduca_y_recertifica_por_el_producto(motor):  # noqa: F811
    from app.services.analitica.catalogo import semilla
    from app.services.analitica.metricas.modelo import definicion_de_semilla
    from app.services.analitica.metricas.version import version_de
    m = _metrica(motor, "horas_imputadas")
    antes = m.version
    datos = {"version": (m.version_semilla or 0) + 1, "metricas": [{
        "clave": "horas_imputadas", "tipo": "declarativa", "entidad_base": "imputaciones",
        "expresion": "SUM(horas) / 2", "dimensiones": [], "etiqueta": {"es": "Horas", "en": "Hours", "zh": "小时"}}]}
    informe = {"metricas": 0, "descertificadas": [], "recertificadas": [], "certificadas_producto": []}
    from app.db.contexto_de_tenant import con_empresa
    with con_empresa(motor, ORG_A):
        semilla._sincronizar_metricas(motor, ORG_A, datos, informe)
        motor.commit()
    nueva = version_de(definicion_de_semilla(datos["metricas"][0]))
    assert nueva != antes
    assert informe["descertificadas"] == ["horas_imputadas"]          # la certificación anterior caduca (D9)
    assert informe["certificadas_producto"] == [{"clave": "horas_imputadas", "version": nueva}]
    m = _metrica(motor, "horas_imputadas")
    assert (m.estado, m.version, m.certificada_por) == ("certificada", nueva, None)


def test_una_definicion_de_serie_que_no_se_puede_servir_se_queda_en_borrador(motor):  # noqa: F811
    from app.db.contexto_de_tenant import con_empresa
    from app.services.analitica.catalogo import semilla
    datos = {"version": 1, "metricas": [{"clave": "rota_102", "tipo": "calculada", "handler": "no_existe_102",
                                         "etiqueta": {"es": "Rota", "en": "Broken", "zh": "损坏"}}]}
    informe = {"metricas": 0, "descertificadas": [], "recertificadas": [], "certificadas_producto": []}
    with con_empresa(motor, ORG_A):
        semilla._sincronizar_metricas(motor, ORG_A, datos, informe)
        motor.commit()
    assert informe["certificadas_producto"] == []
    assert _metrica(motor, "rota_102").estado == "borrador"


# ── 7. La puerta: toda la semilla se puede servir ────────────────────────────

def test_toda_la_semilla_compila_o_tiene_su_calculo():
    from app.services.analitica.catalogo.fichas import metricas_de_semilla
    from app.services.analitica.catalogo.semilla import _compila
    from app.services.analitica.metricas.calculadas import existe
    from app.services.analitica.metricas.modelo import definicion_de_semilla
    malas = []
    for m in metricas_de_semilla():
        d = definicion_de_semilla(m)
        if not (existe(d.handler) if d.tipo == "calculada" else _compila(d)):
            malas.append(m["clave"])
    assert malas == []


def test_mas_dimensiones_que_el_tope_por_consulta_se_comprueban_en_tandas():
    from app.services.analitica.catalogo.fichas import metricas_de_semilla
    from app.services.analitica.catalogo.semilla import _compila, _maximo_de_dimensiones
    from app.services.analitica.metricas.modelo import definicion_de_semilla
    m = next(m for m in metricas_de_semilla() if m["clave"] == "auditorias_total")
    assert len(m["dimensiones"]) > _maximo_de_dimensiones()
    assert _compila(definicion_de_semilla(m))


def test_el_modelo_no_ve_las_metricas_que_exigen_una_capacidad_que_no_se_tiene():
    from pathlib import Path
    src = (Path(__file__).resolve().parents[1] / "app/services/analitica/pregunta/contexto.py").read_text(
        encoding="utf-8")
    assert "m.capacidad_requerida in caps" in src
