"""Vigilante «Nunca ids a la vista» del servidor (30-11-2026; docs/GUIA_DE_DISENO.md).

Regla permanente: nada que lea una persona lleva UUID, ids internos, campos
`*_id` ni nombres técnicos. En el servidor eso es:

1. Los códigos de error (`scripts/codemods/errores_con_codigo/*.json` y el
   catálogo generado `app/core/codigos_de_error.py`) sin huecos de id.
2. Los textos de salida (avisos, correos, mensajes del bot, PDF) sin huecos de id.
3. Ningún texto armado con un UUID recortado (`x.id[:8]`) fuera de los usos
   técnicos que no se leen (ramas de git, claves de idempotencia, truncados de
   columna). Cupo medido: solo baja.
4. La IA: toda llamada de cara a la persona lleva la prohibición de citar ids
   (`app/services/ai_provider_service/sin_identificadores.py`).
5. Las etiquetas legibles (`app/services/etiquetas_legibles.py`) nunca devuelven
   el id como etiqueta.

Sin base de datos para 1-4: se leen los ficheros como texto.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
APP = RAIZ / "app"

#: `{id}`, `{uuid}`, `{project_id}`, `{ids}`… en un texto que se pinta.
HUECO_DE_ID = re.compile(r"\{(?:id|ids|uuid|[a-z]+(?:_[a-z]+)*_ids?)\}")


# ── 1. Códigos de error ─────────────────────────────────────────────────────

def _fuentes_de_errores() -> list[Path]:
    return sorted((RAIZ / "scripts" / "codemods" / "errores_con_codigo").glob("*.json"))


@pytest.mark.parametrize("fuente", _fuentes_de_errores(), ids=lambda p: p.name)
def test_codigos_de_error_sin_huecos_de_id(fuente: Path):
    datos = json.loads(fuente.read_text(encoding="utf-8"))
    malos = [f"{codigo} ({idioma}): {texto}"
             for codigo, textos in (datos.get("codigos") or {}).items()
             for idioma, texto in textos.items() if HUECO_DE_ID.search(texto or "")]
    assert not malos, "Códigos de error con un id a la vista (usa el nombre o el código):\n" + "\n".join(malos)


def test_catalogo_generado_sin_huecos_de_id():
    texto = (APP / "core" / "codigos_de_error.py").read_text(encoding="utf-8")
    malos = [linea.strip() for linea in texto.splitlines()
             if linea.strip().startswith('"') and HUECO_DE_ID.search(linea)]
    assert not malos, "Regenera con `python scripts/codemods/errores_con_codigo.py --sincronizar`:\n" + "\n".join(malos)


# ── 2. Textos de salida (avisos, correos, bot, PDF) ─────────────────────────

CATALOGOS_DE_SALIDA = sorted(APP.glob("services/textos_de_salida*.py")) + [
    APP / "services" / "texto_para_usuario.py",
    APP / "services" / "textos_guardados.py",
    APP / "services" / "ai_chat" / "tool_execution" / "textos.py",
    APP / "services" / "service_desk" / "change_impact_service" / "textos.py",
]


@pytest.mark.parametrize("catalogo", [c for c in CATALOGOS_DE_SALIDA if c.exists()],
                         ids=lambda p: str(p.relative_to(APP)))
def test_textos_de_salida_sin_huecos_de_id(catalogo: Path):
    malos = [f"{catalogo.name}:{n}: {linea.strip()[:140]}"
             for n, linea in enumerate(catalogo.read_text(encoding="utf-8").splitlines(), 1)
             if not linea.lstrip().startswith("#") and HUECO_DE_ID.search(linea)]
    assert not malos, "Textos de salida con un id a la vista:\n" + "\n".join(malos)


# ── 3. UUID recortados en textos ────────────────────────────────────────────

#: `{x.id[:8]}`, `{algo_id[:8]}`, `str(x.id)[:8]` dentro de un f-string o como valor de un texto.
UUID_RECORTADO = re.compile(r"(?:\.id|\b[a-z_]*_id|\bid)\)?\[:\d+\]")

#: Usos técnicos que nadie lee (o truncados de columna). Línea → motivo.
PERMITIDOS = (
    "contecflow/{ref}-{run.id[:8]}",          # rama de git del ticket→PR
    "clave_idempotencia",                      # clave técnica de la sincronización sin conexión
    "resource_id=str(entity_id)[:36]",         # truncado de columna del registro de auditoría
    "dashboard_id=str(dashboard_id)[:120]",    # truncado de columna
    "message_id[:255]",                        # cabecera Message-ID del correo entrante
    "__deleted__",                             # slug interno de un borrado lógico
    '"bid": f"m{i}{a.id[:8]}',                 # id de bloque del editor (atributo interno)
    "{slug}-{project.id[:6]}",                 # desempate de slug de canal (URL)
    "titulo=(ev.title or ev.control_id)",      # código de control de una norma (no es un id interno)
)

#: Cupo medido el 30-11-2026 (fichero relativo a app/ → casos). Solo puede bajar.
CUPO_UUID_RECORTADO: dict[str, int] = {}


def _uuid_recortados() -> dict[str, list[str]]:
    salida: dict[str, list[str]] = {}
    for py in APP.rglob("*.py"):
        if "__pycache__" in py.parts:
            continue
        for n, linea in enumerate(py.read_text(encoding="utf-8").splitlines(), 1):
            if linea.lstrip().startswith("#") or not UUID_RECORTADO.search(linea):
                continue
            if any(p in linea for p in PERMITIDOS):
                continue
            salida.setdefault(py.relative_to(APP).as_posix(), []).append(f"{n}: {linea.strip()[:140]}")
    return salida


def test_sin_uuid_recortados_en_textos():
    encontrados = _uuid_recortados()
    fuera = [f"{f}:{x}" for f, lista in encontrados.items() if len(lista) > CUPO_UUID_RECORTADO.get(f, 0)
             for x in lista]
    assert not fuera, ("UUID recortado en un texto: usa «código · nombre» "
                       "(app/services/etiquetas_legibles.py):\n" + "\n".join(fuera))


def test_cupo_de_uuid_recortados_solo_baja():
    encontrados = _uuid_recortados()
    sobran = [f for f, n in CUPO_UUID_RECORTADO.items() if len(encontrados.get(f, [])) < n]
    assert not sobran, f"Baja el cupo de: {sobran}"


# ── 4. IA: la prohibición va en toda llamada de cara a la persona ───────────

def test_regla_de_ia_prohibe_ids_y_pide_etiquetas():
    from app.services.ai_provider_service.sin_identificadores import REGLA_SIN_IDENTIFICADORES, con_regla
    texto = REGLA_SIN_IDENTIFICADORES.lower()
    for palabra in ("uuid", "_id", "code", "name", "pseudonym"):
        assert palabra in texto, palabra
    assert con_regla(None) == REGLA_SIN_IDENTIFICADORES
    doble = con_regla(con_regla("Eres Nexus."))
    assert doble.count(REGLA_SIN_IDENTIFICADORES) == 1 and doble.startswith("Eres Nexus.")


def test_despacho_y_agente_aplican_la_regla():
    despacho = (APP / "services" / "ai_provider_service" / "despacho.py").read_text(encoding="utf-8")
    gasto = (APP / "services" / "ai_provider_service" / "gasto.py").read_text(encoding="utf-8")
    assert "con_regla(system)" in despacho, "call_ai debe añadir la regla sin ids al prompt de sistema"
    assert 'con_regla(pedido.get("system"))' in gasto, "los turnos del agente deben llevar la regla sin ids"


def test_call_ai_envia_la_regla_al_proveedor(monkeypatch):
    """Con un proveedor simulado: el `system` que llega lleva la regla (y el del llamador)."""
    from app.services.ai_provider_service import despacho
    from app.services.ai_provider_service.sin_identificadores import MARCA

    visto = {}

    def _falso(db, p, messages, system, *a, **k):
        visto["system"] = system
        return p, {"text": "ok"}, None

    monkeypatch.setattr(despacho, "_llamar_con_respaldo", _falso)
    monkeypatch.setattr(despacho, "_seleccionar_proveedor", lambda *a, **k: None)
    monkeypatch.setattr(despacho, "_registrar_uso", lambda *a, **k: None)
    monkeypatch.setattr(despacho, "_exigir_presupuesto", lambda *a, **k: None)
    monkeypatch.setattr(despacho, "_org_de_la_llamada", lambda *a, **k: None)
    monkeypatch.setattr(despacho, "_resolver_usuario_de_gobernanza", lambda *a, **k: None)
    monkeypatch.setattr(despacho, "_aplicar_guardrail_de_entrada", lambda *a, **k: None)
    monkeypatch.setattr(despacho, "_aplicar_guardrail_de_salida", lambda db, texto, *a, **k: texto)
    monkeypatch.setattr(despacho, "rutas_por_modulo", lambda *a, **k: {})
    monkeypatch.setattr(despacho, "_avisar_si_el_coste_diario_se_pasa", lambda *a, **k: None)
    despacho.call_ai(None, [{"role": "user", "content": "hola"}], system="Eres Nexus.")
    assert MARCA in visto["system"] and visto["system"].startswith("Eres Nexus.")


# ── 5. Etiquetas legibles ───────────────────────────────────────────────────

def test_etiquetas_nunca_devuelven_el_id(db):
    """Un proyecto de la empresa sale como «código · nombre»; uno que no existe, sin etiqueta (nunca el id)."""
    from app.models.project import Project
    from app.models.user import User
    from app.services.etiquetas_legibles import etiqueta, etiquetas, nombre_de_fichero
    test_user = db.query(User).filter(User.username == "admin").first()
    assert test_user is not None
    org = test_user.organization_id
    p = db.query(Project).filter(Project.organization_id == org).first()
    if p is not None:
        assert etiqueta(db, org, "project", p.id) == " · ".join(x for x in (p.code, p.name) if x)
    assert etiquetas(db, org, "project", ["00000000-0000-0000-0000-000000000000"]) == {}
    assert etiqueta(db, org, "tipo_que_no_existe", "x") is None
    assert etiqueta(db, org, "user", test_user.id) == test_user.full_name
    assert nombre_de_fichero("Revisión de accesos", "Q4 2026", extension="csv") == "revision-de-accesos-q4-2026.csv"
    assert nombre_de_fichero(None, "", extension="pdf") == "documento.pdf"


# ── 6. Pendientes del barrido (30-11-2026): exportaciones y RGPD ───────────

def test_inventario_de_software_con_cabecera_traducida():
    """La cabecera del CSV de inventario sale del catálogo de textos de salida (es/en/zh), no en inglés técnico."""
    from app.services.textos_de_salida_servicios_a_l import TEXTOS_SERVICIOS_A_L as T
    fuente = (APP / "services" / "cmdb_software" / "analisis.py").read_text(encoding="utf-8")
    bloque = fuente[fuente.index("def exportar_inventario_csv"):]
    bloque = bloque[:bloque.index("return csv_texto")]
    assert '"install_path", "config_path"' not in bloque and "texto(f\"sw_export." in bloque
    for clave in re.findall(r'"([a-z_]+)"', bloque[bloque.index("cabecera"):bloque.index("filas = []")]):
        textos = T.get(f"sw_export.{clave}")
        assert textos and all(textos.get(l) for l in ("es", "en", "zh")), clave
    endpoint = (APP / "api" / "v1" / "endpoints" / "cmdb_software.py").read_text(encoding="utf-8")
    assert "exportar_inventario_csv(db, _org(current_user), idioma_de_salida(" in endpoint


def test_exportador_del_motor_usa_el_titulo_legible():
    """Métrica, informe y panel de BI se descargan con su título (`nombre_de_fichero`), no con la clave interna."""
    metrica = (APP / "api" / "v1" / "endpoints" / "analitica.py").read_text(encoding="utf-8")
    assert 'nombre=f"{clave}"' not in metrica and "nombre=nombre_de_fichero(titulo)" in metrica
    informes = (APP / "services" / "analitica" / "informes.py").read_text(encoding="utf-8")
    assert 'nombre=r["informe"]["clave"]' not in informes and "nombre_de_fichero(r[\"informe\"][\"nombre\"]" in informes
    panel = (APP / "api" / "v1" / "endpoints" / "bi_export.py").read_text(encoding="utf-8")
    assert 'nombre="bi_report"' not in panel and "nombre_de_fichero(title" in panel


def test_rgpd_de_bi_vencidas_por_persona():
    """Las solicitudes RGPD vencidas se nombran por la persona (`overdue_labels`), no por su id."""
    fuente = (APP / "services" / "bi_gdpr_service.py").read_text(encoding="utf-8")
    assert '"overdue_labels": [d.get("subject_label") for d in overdue]' in fuente
