"""Vigilante de la IA agnóstica (PENDIENTE 8, 04-12-2026; DECISIONES §5).

Ningún proveedor ni modelo de IA fijado en el código: salen del catálogo (`app/core/ai_models.json`, `_proveedores`
y las listas de modelos). Falla si:

- aparece el id de un modelo del catálogo como texto en `app/` o en el frontend (salvo la lista justificada);
- se compara un TIPO de proveedor de IA con un nombre fijo (`provider == "openai"`, `=== 'ollama'`) en vez de mirar
  su familia o sus capacidades en el catálogo (salvo la lista justificada);
- vuelven las listas fijas de proveedores del frontend (`PROVIDER_META`, `PROVIDER_DOCS`);
- una entrada del catálogo está incompleta (familia, capacidades, descripción en es/en/zh).
"""
from __future__ import annotations

import io
import json
import pathlib
import re

RAIZ = pathlib.Path(__file__).resolve().parents[1]
CATALOGO = json.loads((RAIZ / "app/core/ai_models.json").read_text(encoding="utf-8"))
TIPOS = set(CATALOGO["_proveedores"])
FAMILIAS = {"anthropic", "openai", "gemini", "ollama"}
CAPACIDADES = {"chat", "embeddings", "stt", "vision"}

#: Modelos fijados que se aceptan, con su motivo.
MODELOS_PERMITIDOS = {
    # Valor por defecto del conector propio de OpenAI para voz a texto (un ajuste, no una elección de la plataforma:
    # la voz a texto va por el centro de IA con `STT_MODELO`).
    "app/core/config_groups/ai_config.py",
}

#: Comparaciones con un tipo fijo que se aceptan, con su motivo.
COMPARACIONES_PERMITIDAS = {
    # Azure lista despliegues, no modelos: su API de listado es distinta a la del resto de su familia.
    "app/services/ai_provider_service/clientes.py",
}


def _ids_de_modelos() -> set[str]:
    ids = {m["id"] for k, v in CATALOGO.items() if not k.startswith("_") for m in v}
    ids |= {x for v in (CATALOGO.get("_retirados") or {}).values() for x in v}
    # Solo los que no se confunden con palabras sueltas (`o1`, `mistral`): con guion o cifra y largos.
    return {i for i in ids if len(i) >= 6 and ("-" in i or any(c.isdigit() for c in i))}


def _ficheros():
    for base, exts in (("app", (".py",)), ("frontend/src", (".ts", ".tsx"))):
        for p in (RAIZ / base).rglob("*"):
            if p.suffix not in exts or "__tests__" in p.parts or "i18n" in p.parts or ".test." in p.name:
                continue
            yield p, p.relative_to(RAIZ).as_posix()


def _lineas_de_codigo(p: pathlib.Path):
    for n, linea in enumerate(io.open(p, encoding="utf-8", errors="ignore"), 1):
        s = linea.strip()
        if s.startswith(("#", "//", "*")):
            continue
        yield n, linea


def test_ningun_modelo_fijado_fuera_del_catalogo():
    ids = sorted(_ids_de_modelos(), key=len, reverse=True)
    patron = re.compile(r"[\"'`](" + "|".join(re.escape(i) for i in ids) + r")[\"'`]")
    malos = [f"{rel}:{n}" for p, rel in _ficheros() if rel not in MODELOS_PERMITIDOS
             for n, l in _lineas_de_codigo(p) if patron.search(l)]
    assert not malos, f"modelos de IA fijados en el código (van en app/core/ai_models.json): {malos}"


def test_ningun_tipo_de_proveedor_comparado_por_nombre():
    tipos = "|".join(re.escape(t) for t in sorted(TIPOS, key=len, reverse=True))
    py = re.compile(r"\b(provider|provider_type|tipo|proveedor|p)\s*(==|!=)\s*[\"'](" + tipos + r")[\"']")
    ts = re.compile(r"\b(provider|providerType|provider_type|tipo)\s*(===|!==)\s*'(" + tipos + r")'")
    malos = []
    for p, rel in _ficheros():
        if rel in COMPARACIONES_PERMITIDAS or rel.startswith("app/services/ai_provider_service/catalogo"):
            continue
        patron = py if p.suffix == ".py" else ts
        malos += [f"{rel}:{n}" for n, l in _lineas_de_codigo(p) if patron.search(l)]
    assert not malos, f"tipo de proveedor de IA por nombre fijo (usar familia_de/tiene_capacidad/requiere_clave): {malos}"


def test_sin_listas_fijas_de_proveedores_en_el_frontend():
    for rel in ("frontend/src/constants/business_config.json", "frontend/src/constants/constants.json",
                "frontend/src/constants/api.ts"):
        texto = (RAIZ / rel).read_text(encoding="utf-8")
        assert "PROVIDER_META" not in texto and "PROVIDER_DOCS" not in texto, rel


def test_catalogo_completo():
    for tipo, e in CATALOGO["_proveedores"].items():
        assert e.get("familia") in FAMILIAS, tipo
        assert e.get("capacidades") and set(e["capacidades"]) <= CAPACIDADES, tipo
        assert all((e.get("descripcion") or {}).get(lang) for lang in ("es", "en", "zh")), tipo
        assert tipo in CATALOGO, f"{tipo}: falta su lista de modelos (aunque esté vacía)"


def test_el_enum_heredado_no_limita_el_catalogo():
    """`AIProviderType` se conserva por compatibilidad, pero la columna es texto: todo tipo del catálogo cabe."""
    from app.models.ai_providers import AIProvider, AIProviderType
    assert {t.value for t in AIProviderType} <= TIPOS
    assert AIProvider.__table__.c.provider.type.length >= max(len(t) for t in TIPOS)


def test_modelo_por_defecto_sale_del_catalogo():
    from app.services.ai_provider_service.catalogo import modelo_por_defecto
    for tipo, modelos in CATALOGO.items():
        if tipo.startswith("_"):
            continue
        esperado = next((m["id"] for m in modelos if m.get("predeterminado")), None)
        if esperado:
            assert modelo_por_defecto(tipo) == esperado
        elif not modelos:
            assert modelo_por_defecto(tipo) == ""
