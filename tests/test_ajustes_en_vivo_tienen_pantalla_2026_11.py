"""Cada grupo de ajustes en vivo tiene su pestaña en Admin (revisión 2026-11).

Medido el 05-11-2026: la pantalla de «Configuración dinámica» lista sus grupos a
mano y le faltaban dos de los veinte del servidor —`audit` (6 ajustes) y
`conectores` (11)—: existían, se leían en vivo y nadie podía cambiarlos desde
Admin. Esto lo impide.
"""
import re
from pathlib import Path

from app.services.settings_service import RUNTIME_FLAG_GROUPS

PANTALLA = (Path(__file__).resolve().parents[1] / "frontend/src/pages/settings-sections/SettingsAdvancedSections.tsx")
CATALOGO = (Path(__file__).resolve().parents[1] / "frontend/src/pages/settings/catalogoDeAjustes.tsx")
#: 18-11-2026 (configuración única): estos grupos se editan en su propia sección
#: de Configuración, no en «Configuración dinámica» (antes estaban en las dos).
#: 23-11-2026 (políticas de cuenta, docs/seguridad/politicas_de_cuenta.md):
#: `password_policy` y `account_security` solo se escriben por
#: `PUT /security/policy` (separación de funciones y auditoría), desde su sección
#: «Seguridad de cuentas»; en «Configuración dinámica» se saltarían ambas.
CON_SECCION_PROPIA = {"service_desk": "sd", "traduccion": "traduccion",
                      "password_policy": "seguridad-cuentas", "account_security": "seguridad-cuentas",
                      # 24-11-2026: chat del portal (docs/portal/CHAT_DEL_PORTAL.md).
                      "portal_chat": "portal-chat",
                      # 21-12-2026 (PENDIENTE 97): idiomas del portal, en Configuración › Idiomas › Portal.
                      "portal_idiomas": "idiomas"}


def test_cada_grupo_del_servidor_esta_en_la_pantalla():
    texto = PANTALLA.read_text(encoding="utf-8")
    i = texto.index("const RUNTIME_GROUPS = [")
    ids = re.findall(r"id: '([a-z_]+)'", texto[i:texto.index("]\n", i)])
    assert len(ids) >= 18
    catalogo = CATALOGO.read_text(encoding="utf-8")
    for grupo, seccion in CON_SECCION_PROPIA.items():
        assert f"id: '{seccion}'" in catalogo, f"{grupo}: falta su sección «{seccion}» en Configuración"
        assert grupo not in ids, f"{grupo} estaría en dos sitios"
    assert [g for g in RUNTIME_FLAG_GROUPS if g not in ids and g not in CON_SECCION_PROPIA] == []
    assert [g for g in ids if g not in RUNTIME_FLAG_GROUPS] == []
