"""PENDIENTE 64 (10-12-2026, docs/DECISIONES.md §9): una sola cadena para elegir el idioma.

(1) el que la persona eligió a mano → (2) el del navegador, si se admite → (3) el de la empresa →
(4) `DEFAULT_LANGUAGE` de la instalación (de fábrica `en`). Igual en backend y frontend.
"""
from __future__ import annotations

from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
FRONT = RAIZ / "frontend" / "src"


@pytest.fixture
def instalacion(monkeypatch):
    """Fija el `DEFAULT_LANGUAGE` de la instalación para el test."""
    from app.core.config import settings

    def fijar(codigo):
        monkeypatch.setattr(settings, "DEFAULT_LANGUAGE", codigo)
    return fijar


def test_valor_de_fabrica_en():
    from app.core.config import Settings
    assert Settings.model_fields["DEFAULT_LANGUAGE"].default == "en"
    assert "\nDEFAULT_LANGUAGE=en\n" in (RAIZ / ".env.example").read_text(encoding="utf-8")


def test_una_sola_constante_en_el_backend():
    from app.services import formato_regional, textos_de_salida
    assert textos_de_salida.IDIOMA_DE_RESPALDO is formato_regional.IDIOMA_DE_RESPALDO


def test_orden_de_la_cadena(instalacion):
    from app.services.formato_regional import resolver_idioma
    instalacion("en")
    assert resolver_idioma("zh", "es-ES", "fr") == "zh"                # (1) lo elegido manda
    assert resolver_idioma(None, "es-ES,es;q=0.9", "fr") == "es"       # (2) navegador antes que la empresa
    assert resolver_idioma(None, None, "fr") == "fr"                   # (3) empresa
    assert resolver_idioma() == "en"                                   # (4) instalación
    instalacion("es")
    assert resolver_idioma() == "es"


def test_navegador_por_preferencia_y_admitidos(instalacion):
    from app.services.formato_regional import idiomas_del_navegador, resolver_idioma
    instalacion("en")
    assert idiomas_del_navegador("fr-CH, fr;q=0.9, zh;q=0.95, *;q=0.1") == ["fr-CH", "zh", "fr"]
    # España con el navegador en inglés: en inglés (palabras del usuario).
    assert resolver_idioma(None, "en-GB,en;q=0.9", "es", admitidos=("es", "en", "zh")) == "en"
    # Un navegador en francés no está entre los de operador: pasa a la empresa.
    assert resolver_idioma(None, "fr-FR", "zh", admitidos=("es", "en", "zh")) == "zh"
    # El portal sí tiene francés.
    assert resolver_idioma(None, "fr-FR", "zh", admitidos=("es", "en", "fr", "de", "it", "pt", "pl", "zh")) == "fr"
    # Lo elegido a mano que no se admite no rompe: sigue la cadena.
    assert resolver_idioma("ja", None, None, admitidos=("es", "en", "zh")) == "en"


def test_peticion_sin_idioma_cae_en_la_instalacion(instalacion):
    from app.core.idioma_de_la_peticion import en_idioma
    from app.services.formato_regional import idioma_en_curso
    instalacion("en")
    assert idioma_en_curso() == "en"
    assert idioma_en_curso("ZH-cn") == "zh"
    with en_idioma("es"):
        assert idioma_en_curso() == "es"


def test_middleware_toma_el_primer_idioma_admitido_de_accept_language():
    from app.core.idioma_de_la_peticion import _de_las_cabeceras
    assert _de_las_cabeceras([(b"accept-language", b"xx-YY, de;q=0.8, es;q=0.9")]) == "es"
    assert _de_las_cabeceras([(b"x-idioma", b"zh"), (b"accept-language", b"es")]) == "zh"
    assert _de_las_cabeceras([]) is None


def test_usuario_eleccion_navegador_empresa(db, instalacion):
    from app.models.settings import AppSetting
    from app.models.user import UserPreference
    from app.services.formato_regional import idioma
    from app.services.settings_service import invalidate_cache
    instalacion("en")
    db.add(AppSetting(key="DEFAULT_LANGUAGE", value="zh", organization_id="1"))
    db.commit()
    invalidate_cache()
    assert idioma(db, user_id="admin-test-id", org_id="1") == "zh"                    # (3) empresa
    assert idioma(db, user_id="admin-test-id", org_id="1", navegador="en-US") == "en"  # (2) navegador
    db.add(UserPreference(user_id="admin-test-id", organization_id="1", language="es"))
    db.commit()
    assert idioma(db, user_id="admin-test-id", org_id="1", navegador="en-US") == "es"  # (1) elegido


def test_preferencias_separan_la_eleccion_de_la_cadena(db, instalacion):
    from app.services.user_service import get_preferences_payload, update_preferences_record
    instalacion("en")
    datos = get_preferences_payload("admin-test-id", db)
    assert datos["language"] is None
    assert datos["idioma_de_la_instalacion"] == "en"
    assert "idioma_de_la_empresa" in datos
    update_preferences_record("admin-test-id", {"language": "pt-BR"}, db)
    assert get_preferences_payload("admin-test-id", db)["language"] == "pt"
    update_preferences_record("admin-test-id", {"language": ""}, db)   # vuelve al automático
    assert get_preferences_payload("admin-test-id", db)["language"] is None
    from app.core.errores import ErrorDeDominio
    with pytest.raises(ErrorDeDominio):
        update_preferences_record("admin-test-id", {"language": "klingon"}, db)


def test_parametros_idioma_none_siguen_la_cadena(instalacion):
    from app.core.idioma_de_la_peticion import en_idioma
    from app.services.auditorias.comun import texto
    from app.services.demanda.definicion import nombre
    instalacion("en")
    nombres = {"es": "Hola", "en": "Hello", "zh": "你好"}
    with en_idioma("zh"):
        assert texto(nombres) == "你好" and nombre(nombres) == "你好"
    assert texto({"es": "Solo castellano"}, "zh") == "Solo castellano"  # sin la variante: la que haya


def test_textos_de_salida_sin_variante_no_devuelven_la_clave():
    from app.services import textos_de_salida
    textos_de_salida.TEXTOS["_p64.solo_es"] = {"es": "Solo castellano"}
    try:
        assert textos_de_salida.texto("_p64.solo_es", "zh") == "Solo castellano"
    finally:
        textos_de_salida.TEXTOS.pop("_p64.solo_es", None)


def test_frontend_una_constante_y_la_cadena():
    cadena = (FRONT / "i18n" / "cadenaDeIdioma.ts").read_text(encoding="utf-8")
    assert "export const IDIOMA_DE_RESPALDO = 'en'" in cadena
    assert "eslabones.elegido, ...navegador, eslabones.empresa, eslabones.instalacion" in cadena
    prefs = (FRONT / "hooks" / "useUserPreferences.ts").read_text(encoding="utf-8")
    assert "idiomaDeOperador({ elegido: prefs.language, empresa: prefs.idioma_de_la_empresa" in prefs
    # PENDIENTE 131 (22-12-2026): la cadena del portal vive en `portalIdiomas.ts` (los textos se cargan por idioma).
    portal = (FRONT / "i18n" / "portalIdiomas.ts").read_text(encoding="utf-8")
    assert "resolverIdioma({ elegido, empresa: datos?.idioma_de_la_empresa" in portal
