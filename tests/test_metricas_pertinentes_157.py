"""PENDIENTE 157: el modelo solo ve las métricas pertinentes, hasta `ANALITICA_METRICAS_AL_MODELO`."""
from types import SimpleNamespace as N

from app.core.config import settings
from app.services.analitica.catalogo.fichas import FICHEROS_DE_METRICAS, fichero
from app.services.analitica.catalogo.semilla import _campos_de_metrica
from app.services.analitica.metricas.compilador import catalogo_para_prompt
from app.services.analitica.pregunta import pertinencia
from app.services.settings_service._catalogo import RUNTIME_FLAG_GROUPS


def _de_serie() -> list:
    return [N(clave=m["clave"], **_campos_de_metrica(m))
            for nombre in FICHEROS_DE_METRICAS for m in fichero(nombre).get("metricas") or []]


def test_el_ajuste_existe_y_es_por_empresa():
    assert settings.ANALITICA_METRICAS_AL_MODELO > 0
    claves = {c[0] for grupo in RUNTIME_FLAG_GROUPS.values() for c in grupo}
    assert "ANALITICA_METRICAS_AL_MODELO" in claves


def test_acota_el_catalogo_y_deja_las_pertinentes():
    metricas = _de_serie()
    tope = settings.ANALITICA_METRICAS_AL_MODELO
    assert len(metricas) > tope
    elegidas = pertinencia.elegir(metricas, "margen por proyecto", tope)
    assert len(elegidas) == tope
    assert "margen_por_proyecto" in {m.clave for m in elegidas[:5]}
    # Al menos un 70 % menos de texto que con el catálogo entero.
    assert len(catalogo_para_prompt(elegidas, "es")) < 0.3 * len(catalogo_para_prompt(metricas, "es"))


def test_las_obligadas_van_siempre_aunque_superen_el_tope():
    metricas = _de_serie()
    obligadas = {m.clave for m in metricas[:5]}
    elegidas = pertinencia.elegir(metricas, "nada que ver", 2, obligadas)
    assert obligadas <= {m.clave for m in elegidas}


def test_cero_es_todas_y_el_orden_es_estable():
    metricas = _de_serie()
    assert len(pertinencia.elegir(metricas, "lo que sea", 0)) == len(metricas)
    a = [m.clave for m in pertinencia.elegir(metricas, "horas por persona", 40)]
    b = [m.clave for m in pertinencia.elegir(list(reversed(metricas)), "horas por persona", 40)]
    assert a == b


def test_glosario_y_chino():
    glosario = [N(termino="cartera", alias='["portfolio"]', metrica_clave="costes_cartera")]
    assert pertinencia.obligadas_del_glosario(glosario, "¿Cómo va la cartera?") == {"costes_cartera"}
    assert pertinencia.fichas("项目预算") == {"项目", "目预", "预算"}
