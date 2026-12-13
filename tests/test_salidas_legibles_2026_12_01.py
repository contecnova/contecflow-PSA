"""Salidas legibles (01-12-2026): cierre del 12d y barrido de cabeceras técnicas y enumeraciones en crudo.

docs/auditoria/PENDIENTE.md §8 (12d) y docs/GUIA_DE_DISENO.md §10. Lo que los vigilantes
`tests/test_textos_de_salida_sin_frases_fijas.py`, `tests/test_sin_ids_a_la_vista.py`,
`frontend/src/__tests__/sinIdsALaVista.test.ts` y `sinEnumeracionesEnCrudo.test.ts` no veían:
- cabeceras de exportaciones (CSV/Excel) escritas a mano en inglés o con claves técnicas;
- rótulos de filas de métricas que eran el código en crudo (`r.status`) o un identificador (`str(r.client_id)`);
- cabeceras y series de la tabla y los gráficos de una métrica en la interfaz (la clave técnica tal cual).
Sin ejecutar al escribirlos (orden de la ronda): van en la prueba general.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
APP = RAIZ / "app"
FRONT = RAIZ / "frontend" / "src"

#: Exportaciones con cabecera técnica a propósito, (fichero) -> motivo.
CABECERAS_TECNICAS_PERMITIDAS = {
    "app/services/clientes_internos/cargos.py": "asientos para importar en el ERP: las columnas son el formato de "
                                                "intercambio, no un informe para personas (su versión legible, "
                                                "`formato=legible`, sale del catálogo: PENDIENTE 36)",
}
#: Campos de una fila de métrica que son un código (su rótulo sale del catálogo, nunca en crudo).
CAMPOS_DE_CODIGO = {"status", "priority", "severity", "type", "alert_type", "breach_type", "environment",
                    "ci_type", "engine_mode", "stage", "category"}
#: Columnas de una fila de métrica que no se pintan (igual que `COLUMNAS_TECNICAS` de `graficos.tsx`).
COLUMNAS_TECNICAS = {"label", "status", "code", "type", "full_label", "metadata", "errors", "severity", "trend", "id"}


def _rel(p: Path) -> str:
    return p.relative_to(RAIZ).as_posix()


# ── Exportaciones ────────────────────────────────────────────────────────────

def test_ninguna_exportacion_escribe_su_cabecera_a_mano():
    """`cabecera = ["Date", "Person"...]`: la cabecera sale del catálogo, en el idioma de quien descarga."""
    malos = []
    for p in APP.rglob("*.py"):
        rel = _rel(p)
        if rel.startswith("app/services/textos_de_salida") or rel in CABECERAS_TECNICAS_PERMITIDAS:
            continue
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(n, (ast.Assign, ast.AugAssign)):
                destinos = n.targets if isinstance(n, ast.Assign) else [n.target]
                if any(isinstance(d, ast.Name) and d.id in ("cabecera", "cabeceras", "header", "headers_row")
                       for d in destinos) and isinstance(n.value, ast.List):
                    if any(isinstance(e, ast.Constant) and isinstance(e.value, str) for e in n.value.elts):
                        malos.append(f"{rel}:{n.lineno}")
    assert not malos, "cabeceras de exportación escritas a mano (usa `texto('export.col.<campo>')`):\n" + "\n".join(malos)


def test_las_exportaciones_permitidas_existen_y_dicen_por_que():
    for rel, motivo in CABECERAS_TECNICAS_PERMITIDAS.items():
        assert (RAIZ / rel).exists() and motivo.strip(), rel


# ── Métricas de informes ─────────────────────────────────────────────────────

def _rotulos_de_metricas():
    for p in sorted((APP / "services" / "metrics").glob("*.py")):
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Dict):
                for k, v in zip(n.keys, n.values):
                    if isinstance(k, ast.Constant) and k.value == "label":
                        yield _rel(p), n.lineno, v


def _es_codigo_en_crudo(v: ast.AST) -> bool:
    if isinstance(v, ast.BoolOp):
        return any(_es_codigo_en_crudo(x) for x in v.values)
    if isinstance(v, ast.Attribute):
        return v.attr in CAMPOS_DE_CODIGO
    if isinstance(v, ast.Call) and getattr(v.func, "id", "") == "getattr" and len(v.args) >= 2:
        return isinstance(v.args[1], ast.Constant) and v.args[1].value in CAMPOS_DE_CODIGO
    return False


def _es_identificador(v: ast.AST) -> bool:
    """`str(r.client_id)` (también como respaldo de un `.get`): un id a la vista."""
    for n in ast.walk(v):
        if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "str" and n.args \
                and isinstance(n.args[0], ast.Attribute) and (n.args[0].attr == "id" or n.args[0].attr.endswith("_id")):
            return True
    return False


def test_ninguna_metrica_rotula_con_un_codigo_en_crudo_ni_con_un_id():
    malos = [f"{rel}:{linea}" for rel, linea, v in _rotulos_de_metricas() if _es_codigo_en_crudo(v) or _es_identificador(v)]
    assert not malos, ("rótulo de fila de métrica con un código en crudo o un identificador (usa "
                       "`etiqueta_de_codigo`/`Rotulos` de `app/services/rotulos.py`):\n" + "\n".join(malos))


def test_ninguna_metrica_rotula_en_castellano_fijo():
    """Un texto fijo en el rótulo (fuera de la clave que se pasa al catálogo) es castellano fijo."""
    malos = []
    for rel, linea, v in _rotulos_de_metricas():
        de_llamada = {id(x) for c in ast.walk(v) if isinstance(c, ast.Call)
                      for a in list(c.args) + [k.value for k in c.keywords] for x in ast.walk(a)}
        for n in ast.walk(v):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in de_llamada \
                    and re.search(r"[A-Za-zÁ-ú]{3,}", n.value):
                malos.append(f"{rel}:{linea} {n.value!r}")
    assert not malos, "rótulos fijos en métricas (van al catálogo `etiqueta.metrica.*`):\n" + "\n".join(malos)


def _claves_de_filas() -> set[str]:
    claves = set()
    for p in (APP / "services" / "metrics").glob("*.py"):
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Dict):
                ks = [k.value for k in n.keys if isinstance(k, ast.Constant) and isinstance(k.value, str)]
                if "label" in ks:
                    claves.update(ks)
    return claves - COLUMNAS_TECNICAS


def test_cada_columna_de_una_metrica_tiene_su_rotulo_en_la_interfaz():
    """La tabla de una métrica pinta `reports.col_<clave>`; una columna sin rótulo no se ve (`graficos.tsx`)."""
    for idioma in ("es", "en", "zh"):
        texto = (FRONT / "i18n" / "langs" / f"{idioma}.mjs").read_text(encoding="utf-8")
        faltan = sorted(k for k in _claves_de_filas() if f"col_{k}:" not in texto)
        assert not faltan, (idioma, faltan)


def test_la_tabla_y_los_graficos_no_pintan_la_clave_tecnica():
    fuente = (FRONT / "pages" / "reportes" / "graficos.tsx").read_text(encoding="utf-8")
    assert "name={k}" not in fuente, "la serie se llama como la clave técnica"
    assert ">{k}</span>" not in fuente, "la cabecera es la clave técnica"
    assert "reports.col_" in fuente and "COLUMNAS_TECNICAS" in fuente


# ── Catálogo de los bloques nuevos ───────────────────────────────────────────

def test_los_bloques_nuevos_tienen_tres_idiomas_y_los_mismos_datos():
    from app.services.textos_de_salida_contenidos import TEXTOS_CONTENIDOS
    from app.services.textos_de_salida_etiquetas import TEXTOS_ETIQUETAS
    for bloque in (TEXTOS_ETIQUETAS, TEXTOS_CONTENIDOS):
        for clave, variantes in bloque.items():
            for idioma in ("es", "en", "zh"):
                assert (variantes.get(idioma) or "").strip(), (clave, idioma)
            datos = {tuple(sorted(set(re.findall(r"\{(\w+)\}", t)))) for t in variantes.values()}
            assert len(datos) == 1, (clave, datos)
    for clave, variantes in TEXTOS_ETIQUETAS.items():
        if clave.startswith("portal_etiqueta."):
            assert {"es", "en", "zh", "fr", "de", "it", "pt", "pl"} <= set(variantes), clave


def test_los_bloques_nuevos_no_pisan_claves_de_otros():
    from app.services import textos_de_salida_contenidos as c, textos_de_salida_etiquetas as e
    assert not set(c.TEXTOS_CONTENIDOS) & set(e.TEXTOS_ETIQUETAS)
    otros = {}
    for ruta in (APP / "services").glob("textos_de_salida_*.py"):
        if ruta.name in ("textos_de_salida_contenidos.py", "textos_de_salida_etiquetas.py"):
            continue
        for n in ast.walk(ast.parse(ruta.read_text(encoding="utf-8"))):
            if isinstance(n, ast.Dict):
                for k in n.keys:
                    if isinstance(k, ast.Constant) and isinstance(k.value, str):
                        otros[k.value] = ruta.name
    pisadas = {k: otros[k] for k in set(c.TEXTOS_CONTENIDOS) | set(e.TEXTOS_ETIQUETAS) if k in otros}
    assert not pisadas, pisadas


def test_rotulos_se_lee_como_un_diccionario_en_el_idioma_de_la_peticion():
    from app.core import idioma_de_la_peticion as idp
    from app.services.risk_service import IMPACT_LABELS
    from app.services.metrics.service_desk import PRIO_LABELS
    marca = idp.fijar("en")
    try:
        assert IMPACT_LABELS.get("critical", "critical") == "Critical"
        assert PRIO_LABELS["p1_critical"] == "P1 Critical"
        assert IMPACT_LABELS.get("otro", "otro") == "otro" and "critical" in IMPACT_LABELS
    finally:
        idp.restaurar(marca)
    assert IMPACT_LABELS.en("zh")["critical"] == "严重"


def test_el_mes_ya_no_va_en_castellano_fijo():
    from datetime import date
    from app.services.rotulos import etiqueta_de_mes
    from app.core import idioma_de_la_peticion as idp
    marca = idp.fijar("en")
    try:
        assert etiqueta_de_mes(date(2026, 1, 5)) == "Jan 2026"
    finally:
        idp.restaurar(marca)
    marca = idp.fijar("zh")
    try:
        assert etiqueta_de_mes(date(2026, 1, 5)) == "2026年1月"
    finally:
        idp.restaurar(marca)


def test_uat_del_portal_en_los_ocho_idiomas():
    from types import SimpleNamespace
    from app.services.client_portal_service.serializacion import uat_out
    s = SimpleNamespace(id="1", code="UAT-1", project_id=None, deliverable_id=None, title="t", description="",
                        test_environment="", test_credentials="", test_guide_url="", status="conditional",
                        available_from=None, deadline=None, completed_at=None, client_result=None, client_notes=None,
                        test_cases=[], issues=[])
    assert uat_out(s, "de")["status_label"] == "Mit Vorbehalt bestanden"
    assert uat_out(s, "es")["status_label"] == "Aprobado con reservas"


def test_slack_titulos_y_campos_del_catalogo():
    from app.services import integrations
    from app.services.textos_de_salida import TEXTOS, texto
    for emoji, clave, campos in list(integrations.EVENT_TEMPLATES.values()) + [integrations._PLANTILLA_GENERICA]:
        assert clave in TEXTOS, clave
        for rotulo, _dato, _pintar in campos:
            assert f"slack.campo.{rotulo}" in TEXTOS, rotulo
    tarjeta = integrations.build_block_kit_message("approval_required", {"entity_type": "expense", "submitter": "Ana"}, "en")
    textos = str(tarjeta)
    assert "Approval required" in textos and "Expense" in textos and "NexusPM" not in textos
    assert texto("slack.tarjeta.aviso", "es", marca="X", mensaje="m") == "*Aviso de X:* m"


def test_ejemplos_en_el_idioma_de_la_empresa():
    from app.services.ausencias.ejemplos import politica_de_ejemplo
    assert politica_de_ejemplo("en")["nombre"].startswith("Vacation")
    assert politica_de_ejemplo("zh")["reglas"][0]["nombre"] == "每班休假名额"


def test_cuerpo_del_pr_sin_marca_ni_idioma_fijos(db):
    from types import SimpleNamespace
    from app.services.ticket_a_pr.servicio import cuerpo_del_pr
    run = SimpleNamespace(diff_summary='{"files": [{"path": "a.py", "action": "update", "added": 1, "removed": 0}]}',
                          tests_ran=True, tests_passed=True, source_type="ticket", ticket_id="t", source_ref="SD-1",
                          id="r1", branch_name="agente/sd-1", engine="opencode", engine_image="img", model="m", plan_decided_at=None,
                          reasoning_summary="", plan_text="", organization_id="1", project_id=None)
    from app.services.formato_regional import idioma_de_salida
    from app.services.textos_de_salida import nombre_de_marca, texto
    cuerpo = cuerpo_del_pr(run, db=db)
    idioma = idioma_de_salida(db, org_id="1")
    # En el idioma de la empresa, con su marca y la acción del fichero con su rótulo (no el código).
    assert texto("ticket_pr.pr.intro", idioma, marca=nombre_de_marca(db, "1")) in cuerpo
    assert f"| `a.py` | {texto('ticket_pr.accion.update', idioma)} |" in cuerpo
    assert "r1" not in cuerpo and "agente/sd-1" in cuerpo   # 01-12-2026: la rama, no el id de la ejecución


def test_rotulo_de_un_enum_usa_su_valor_y_no_su_repr():
    """13-12-2026: `ticket_out` de un ticket recién creado sacaba `ticket.prioridad.TicketPriority.p3_medium`."""
    import re
    from pathlib import Path
    from app.models.service_desk._enums import TicketPriority, TicketStatus
    from app.services.textos_de_salida import rotulo, texto
    assert rotulo("ticket.prioridad", TicketPriority.p3_medium, "es") == texto("ticket.prioridad.p3_medium", "es")
    assert "TicketStatus" not in rotulo("ticket.estado", list(TicketStatus)[0], "es")
    # Y nadie vuelve a montar la clave con el enum en un f-string: para eso está `rotulo`.
    fuente = Path("app/services/sla_service.py").read_text(encoding="utf-8")
    assert not re.search(r'texto\(f"ticket\.prioridad\.\{', fuente)
