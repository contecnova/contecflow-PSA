"""PENDIENTE 160: actualizaciones desde Configuración de punta a punta.

Lo que impedía actualizar en una instalación real: «al día» sin versiones publicadas, carpeta compartida que el
ejecutor del anfitrión no podía escribir, salud en Docker sin `BACKEND_URL` (toda actualización volvía atrás),
nadie que vigilara las órdenes, sin firmantes y sin segundo aprobador. La prueba en Docker real es
`scripts/prueba_actualizaciones_docker.py` (aislada, con dos versiones firmadas).
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.services.actualizaciones import ejecutor as eje
from app.services.actualizaciones import servicio as act
from tests.conftest import auth
from tests.test_actualizaciones_pendiente53 import URL, otro_superadmin, plataforma  # noqa: F401 - fixtures

RAIZ = Path(__file__).resolve().parents[1]


def _script(nombre: str):
    """Los de scripts/ no son paquete: se cargan por ruta (como tests/test_release_firmas.py)."""
    import importlib.util
    import sys
    if nombre in sys.modules:
        return sys.modules[nombre]
    spec = importlib.util.spec_from_file_location(nombre, RAIZ / "scripts" / f"{nombre}.py")
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[nombre] = modulo
    spec.loader.exec_module(modulo)
    return modulo


# ── Salud en Docker ───────────────────────────────────────────────────────────

@pytest.mark.parametrize("ajustes, esperada", [
    ({"ACTUALIZACIONES_MODO": "docker"}, "http://127.0.0.1:8080/health"),
    ({"ACTUALIZACIONES_MODO": "docker", "WEB_PORT": "0.0.0.0:9000"}, "http://127.0.0.1:9000/health"),
    ({"ACTUALIZACIONES_MODO": "docker", "PUBLIC_URL": "https://psa.example.com/"}, "https://psa.example.com/health"),
    ({"ACTUALIZACIONES_MODO": "docker", "BACKEND_URL": "http://localhost:8000"}, "http://127.0.0.1:8080/health"),
    ({"ACTUALIZACIONES_MODO": "local", "BACKEND_URL": "http://localhost:8000/"}, "http://localhost:8000/health"),
    ({"ACTUALIZACIONES_URL_SALUD": "http://otra/health"}, "http://otra/health"),
])
def test_la_salud_tiene_siempre_un_servidor(ajustes, esperada):
    assert eje.url_de_salud(ajustes) == esperada


def test_el_ejecutor_lee_public_url_y_web_port_del_env(tmp_path):
    from app.core import actualizaciones_ajustes as aj
    (tmp_path / ".env").write_text("WEB_PORT=127.0.0.1:8181\n", encoding="utf-8")
    assert eje.url_de_salud(aj.combinar({}, tmp_path)) == "http://127.0.0.1:8181/health"


# ── Latido del vigilante ──────────────────────────────────────────────────────

def test_latido_vivo_y_caducado(tmp_path, reloj_fijo):
    eje.escribir_latido(tmp_path, 60)
    latido = eje.leer_latido(tmp_path)
    assert eje.vigilante_vivo(latido)
    reloj_fijo.avanzar(minutes=10)
    assert not eje.vigilante_vivo(latido)
    assert not eje.vigilante_vivo({}) and eje.leer_latido(tmp_path / "no") == {}


def test_vigilar_deja_el_latido(tmp_path, monkeypatch):
    cli = _script("actualizar")
    monkeypatch.setenv("ACTUALIZACIONES_DIR", str(tmp_path / "trabajo"))
    assert cli.main(["vigilar", "--raiz", str(tmp_path), "--vueltas", "1"]) == 0
    assert eje.vigilante_vivo(eje.leer_latido(tmp_path / "trabajo"))


def test_sin_permiso_explica_en_vez_de_traza(tmp_path, monkeypatch, capsys):
    cli = _script("actualizar")

    def sin_permiso(*_a, **_k):
        raise PermissionError(13, "Permission denied", "ejecutor.lock")
    monkeypatch.setattr(eje, "aplicar_pendientes", sin_permiso)
    assert cli.aplicar(tmp_path) == 2
    assert "setup.sh start" in capsys.readouterr().err


# ── Pantalla: sin versiones y avisos ──────────────────────────────────────────

def test_sin_versiones_no_dice_al_dia_y_avisa_de_lo_que_falta(client, superadmin_token, plataforma, monkeypatch, tmp_path):  # noqa: F811
    from app.core.config import settings
    vacio = tmp_path / "vacio"
    vacio.mkdir()
    sin_firmantes = tmp_path / "firmantes"
    sin_firmantes.write_text("# solo comentarios\n", encoding="utf-8")
    monkeypatch.setattr(settings, "ACTUALIZACIONES_ORIGEN", str(vacio))
    monkeypatch.setattr(settings, "ACTUALIZACIONES_FIRMANTES", str(sin_firmantes), raising=False)
    act.olvidar_consulta()
    d = client.get(URL, headers=auth(superadmin_token)).json()["data"]
    assert d["sin_publicadas"] is True and d["publicadas"] == []
    assert {a["clave"] for a in d["avisos"]} == {"sin_firmantes", "sin_segundo_aprobador", "sin_ejecutor"}


def test_con_firmantes_dos_superadmins_y_vigilante_no_hay_avisos(client, superadmin_token, otro_superadmin,  # noqa: F811
                                                                 plataforma, monkeypatch, tmp_path):  # noqa: F811
    from app.core.config import settings
    from app.services.actualizaciones import firma as fir
    from tests.test_actualizaciones_ejecutor_pendiente53 import _clave
    firmantes = tmp_path / "firmantes"
    firmantes.write_text(fir.linea_de_firmante("publica@contecflow.local", _clave()) + "\n", encoding="utf-8")
    monkeypatch.setattr(settings, "ACTUALIZACIONES_FIRMANTES", str(firmantes), raising=False)
    eje.escribir_latido(plataforma["trabajo"], 60)
    d = client.get(URL, headers=auth(superadmin_token)).json()["data"]
    assert d["sin_publicadas"] is False and d["avisos"] == []


def test_el_aviso_del_ejecutor_no_sale_en_modo_proceso(db, monkeypatch, plataforma):  # noqa: F811
    from app.core.config import settings
    monkeypatch.setattr(settings, "ACTUALIZACIONES_EJECUTOR", "proceso")
    assert "sin_ejecutor" not in {a["clave"] for a in act.avisos(db, act._ajustes())}


def test_textos_de_la_pantalla_en_los_tres_idiomas():
    claves = ["aviso_sin_publicadas", *(f"falta_{c}{s}" for c in ("sin_firmantes", "sin_segundo_aprobador", "sin_ejecutor")
                                       for s in ("", "_d"))]
    for lang in ("es", "en", "zh"):
        texto = (RAIZ / "frontend" / "src" / "i18n" / "langs" / f"{lang}.mjs").read_text(encoding="utf-8")
        for clave in claves:
            assert f"{clave}:" in texto, (lang, clave)
    es = (RAIZ / "frontend" / "src" / "i18n" / "langs" / "es.mjs").read_text(encoding="utf-8")
    assert "No hay versiones publicadas: no se puede comprobar." in es


# ── Carpeta compartida (Linux) ────────────────────────────────────────────────

def test_carpeta_compartida_entre_la_app_y_quien_instala():
    ds = _script("docker_stack")
    orden = ds.orden_de_permisos_compartidos("/datos", 1000)
    assert "chown -R 1000:10001 /datos" in orden and "g+rwX" in orden and "g+s" in orden
    fuente = (RAIZ / "scripts" / "docker_stack.py").read_text(encoding="utf-8")
    cuerpo = fuente.split("def asegurar_carpeta_de_actualizaciones", 1)[1].split("\ndef ", 1)[0]
    assert "chown 10001:10001" not in cuerpo  # lo que dejaba al ejecutor sin poder escribir


# ── Servicio, superadmin y setup ──────────────────────────────────────────────

def test_unidad_systemd_corre_vigilar_con_quien_instala():
    cli = _script("actualizar")
    unidad = cli._unidad_systemd(Path("/srv/contecflow"), "operador")
    assert "actualizar.py\" \"vigilar\"" in unidad and "User=operador" in unidad and "Restart=always" in unidad
    assert "WantedBy=multi-user.target" in unidad
    assert "User=" not in cli._unidad_systemd(Path("/srv/contecflow"), None)


def test_setup_ofrece_servicio_y_superadmin():
    sh = (RAIZ / "setup.sh").read_text(encoding="utf-8")
    bat = (RAIZ / "setup.bat").read_text(encoding="utf-8")
    assert 'docker_actualizar "${@:2}"' in sh and "actualizar.py\" %ARG% %3" in bat
    assert "  superadmin)" in sh and "scripts/superadmin.py" in sh
    assert '"%CMD%"=="superadmin"' in bat and "scripts\\superadmin.py" in bat


def _usuario(db, correo, superadmin=False, activo=True):
    from app.models.user import User, UserRole, UserStatus
    from tests.conftest import HASH_DE_PRUEBA
    u = User(id=f"u-{correo}", username=correo.split("@")[0], email=correo, full_name=correo.split("@")[0].title(),
             role=UserRole.admin, status=UserStatus.active, is_active=activo, is_superadmin=superadmin,
             organization_id="1", hashed_password=HASH_DE_PRUEBA, weekly_capacity_hours=40.0, currency="EUR")
    db.add(u)
    db.commit()
    return u


def test_nombrar_y_retirar_superadmin_queda_en_la_cadena(db):
    sa = _script("superadmin")
    from app.models.enterprise import AuditLog
    _usuario(db, "primera@contecflow.example.com", superadmin=True)
    _usuario(db, "segunda@contecflow.example.com")
    antes = len(sa._activos(db))
    assert "es superadministrador" in sa.nombrar(db, "Segunda@contecflow.example.com")
    assert len(sa._activos(db)) == antes + 1
    assert "ya no es" in sa.retirar(db, "segunda@contecflow.example.com")
    acciones = [a.action for a in db.query(AuditLog).filter(AuditLog.resource == sa.RECURSO).order_by(AuditLog.seq)]
    assert acciones[-2:] == ["SUPERADMIN_NOMBRADO", "SUPERADMIN_RETIRADO"]
    fila = db.query(AuditLog).filter(AuditLog.resource == sa.RECURSO).first()
    assert fila.organization_id is None and fila.user_name.startswith("Consola del servidor")


def test_no_se_retira_al_ultimo_ni_se_nombra_a_quien_no_existe(db):
    sa = _script("superadmin")
    _usuario(db, "primera@contecflow.example.com", superadmin=True)
    for u in sa._activos(db):
        if u.email != sa._activos(db)[0].email:
            sa.retirar(db, u.email)
    with pytest.raises(sa.NoSePuede):
        sa.retirar(db, sa._activos(db)[0].email)
    with pytest.raises(sa.NoSePuede):
        sa.nombrar(db, "nadie@contecflow.example.com")


# ── release.py: sin revisión independiente (riesgo aceptado) ─────────────────

def test_publicar_sin_revision_queda_anotado(tmp_path, monkeypatch):
    rel = _script("release")
    fuente = (RAIZ / "scripts" / "release.py").read_text(encoding="utf-8")
    assert '"--sin-revision"' in fuente and "Revisión independiente: OMITIDA" in fuente
    monkeypatch.setattr(rel, "VERSIONES", tmp_path)
    (tmp_path / "v9.0.0").mkdir()
    (tmp_path / "v9.0.0" / "MANIFIESTO.json").write_text(json.dumps(
        {"revision_independiente": {"omitida": True, "motivo": "primera versión"}}), encoding="utf-8")
    assert "Publicada sin revisión independiente**: primera versión" in rel.notas_de("v9.0.0")


def test_subir_existe_en_la_ayuda():
    rel = _script("release")
    with pytest.raises(SystemExit):
        rel.main(["subir", "--help"])


def test_hay_un_firmante_real_de_las_versiones():
    from app.services.actualizaciones import firma as fir
    texto = (RAIZ / "versiones" / "firmantes_permitidos").read_text(encoding="utf-8")
    assert fir.leer_firmantes(texto), "sin firmantes, toda versión se rechaza (PENDIENTE 160)"


def test_setup_completa_un_env_a_medias_sin_tocar_lo_que_hay(tmp_path, monkeypatch):
    """Con un `.env` que ya existe pero sin los secretos obligatorios, `migrate` caía con «SECRET_KEY Field required»
    (lo destapó la prueba aislada). Ahora se completan solo los que faltan."""
    import sys
    monkeypatch.syspath_prepend(str(RAIZ / "scripts"))
    ds = _script("docker_stack")
    env = tmp_path / ".env"
    env.write_text("ENVIRONMENT=production\nSUPERADMIN_EMAIL=jefa@empresa.example.com\n", encoding="utf-8")
    monkeypatch.setattr(ds, "ENV", env)
    monkeypatch.setattr(ds, "RAIZ", tmp_path)
    ds.asegurar_env()
    texto = env.read_text(encoding="utf-8")
    for clave in ("SECRET_KEY", "CLIENT_PORTAL_SECRET", "SUPERADMIN_PASSWORD", "DEFAULT_USER_PASSWORD"):
        assert f"\n{clave}=" in "\n" + texto, clave
    assert "SUPERADMIN_EMAIL=jefa@empresa.example.com" in texto and "admin@company.com" not in texto
    assert texto.count("ENVIRONMENT=") == 1 and "ENVIRONMENT=production" in texto
    assert sys.modules["docker_stack"] is ds


def test_la_siembra_usa_los_tiempos_de_tareas():
    """`setup start demo` en un Docker nuevo moría por el límite de inactividad de la API (5 min) en la historia."""
    fuente = (RAIZ / "app" / "db" / "seed.py").read_text(encoding="utf-8")
    principal = fuente.split('if __name__ == "__main__":', 1)[1]
    assert principal.index("fijar_perfil(tiempos_limite.TAREAS)") < principal.index("seed()")


def test_la_siembra_difiere_los_flujos_del_bpm(monkeypatch):
    """En la siembra, sincronizar los flujos en línea esperaba el cerrojo de la cadena que la propia siembra tenía."""
    from app.db import flujos_en_bpm as fb
    llamadas = []
    monkeypatch.setattr(fb, "en_pruebas", lambda: False)
    monkeypatch.setattr("app.core.segundo_plano.encolar", lambda *a, **k: llamadas.append(a))
    monkeypatch.setattr(fb, "_DIFERIR", True)

    class _Sesion:
        info = {fb._CLAVE: {("org", "tipo", "clave")}}
    fb._tras_confirmar(_Sesion())
    assert llamadas == []
    for ruta in ("app/db/seed.py", "app/db/seed_parts/historia/__main__.py"):
        assert "diferir_a_la_reconciliacion()" in (RAIZ / ruta).read_text(encoding="utf-8")


def test_durante_una_actualizacion_el_ejecutor_cuenta_como_activo(tmp_path):
    assert not eje.ejecutor_activo(tmp_path)
    with eje.Bloqueo(tmp_path):
        assert eje.ejecutor_activo(tmp_path)
    assert not eje.ejecutor_activo(tmp_path)
