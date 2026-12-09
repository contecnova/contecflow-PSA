"""PENDIENTE 53: actualizaciones desde Configuración — API, política N-1, SoD y cadena de auditoría.

El ejecutor (descarga, firma, copia, migraciones, reinicio, salud y vuelta atrás) se prueba de punta a punta en
`test_actualizaciones_ejecutor_pendiente53.py`; aquí, lo que decide la aplicación.
"""
from __future__ import annotations

import json

import pytest

from app.services.actualizaciones import ejecutor as eje
from app.services.actualizaciones import firma as fir
from app.services.actualizaciones import servicio as act
from app.services.actualizaciones import versiones as ver
from tests.conftest import HASH_DE_PRUEBA, _TEST_PASSWORD, auth

URL = "/api/v1/plataforma/actualizaciones"


# ── Política N-1 ──────────────────────────────────────────────────────────────

def test_politica_n1_no_salta_mayores():
    publicadas = ["v3.0.0", "v3.2.0", "v4.0.0", "v4.1.0", "v5.0.0", "v5.1.0-rc.1"]
    p = ver.plan("v3.0.0", publicadas)
    assert p["permitidas"] == ["v3.2.0", "v4.0.0", "v4.1.0"]
    assert p["recomendada"] == "v4.1.0" and p["fuera_de_n1"] and p["mayores_intermedias"] == [4]
    assert not ver.destino_permitido("v3.0.0", "v5.0.0", publicadas)
    p = ver.plan("v4.1.0", publicadas)
    assert p["permitidas"] == ["v5.0.0", "v5.1.0-rc.1"] and not p["fuera_de_n1"]
    p = ver.plan("v5.0.0", ["v5.0.0"])
    assert not p["hay_nueva"] and p["recomendada"] is None and p["permitidas"] == []
    assert ver.ordenar(["1.10.0", "v1.9.0", "v1.10.0-rc.1", "basura"]) == ["v1.9.0", "v1.10.0-rc.1", "v1.10.0"]


def test_firma_con_la_verificacion_sin_dependencias():
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    k = Ed25519PrivateKey.generate()
    pub = k.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    firma = k.sign(b"manifiesto")
    assert fir.ed25519_valida_puro(pub, b"manifiesto", firma)
    assert not fir.ed25519_valida_puro(pub, b"manifiesto alterado", firma)
    privada = k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.OpenSSH,
                              serialization.NoEncryption())
    armada = fir.firmar(b"x", privada)
    assert fir.verificar(b"x", armada, fir.linea_de_firmante("a@b.c", privada)) == "a@b.c"
    with pytest.raises(fir.FirmaNoValida):
        fir.verificar(b"x", armada, "# nadie\n")
    con_espacio = 'a@b.c namespaces="git" ' + fir.linea_de_firmante("a@b.c", privada).split(" ", 1)[1]
    with pytest.raises(fir.FirmaNoValida):  # firmante limitado a otro espacio de nombres
        fir.verificar(b"x", armada, con_espacio)


# ── API ───────────────────────────────────────────────────────────────────────

@pytest.fixture
def plataforma(tmp_path, monkeypatch):
    """Origen local con las versiones v1.0.0, v1.1.0, v2.0.0 y v3.0.0 (solo manifiestos: la API no descarga)."""
    from app.core.config import settings
    origen = tmp_path / "origen"
    for v in ("v1.0.0", "v1.1.0", "v2.0.0", "v3.0.0"):
        (origen / v).mkdir(parents=True)
        (origen / v / "MANIFIESTO.json").write_text(json.dumps({"producto": "contecflow", "version": v,
                                                                 "fecha": "2026-12-01T00:00:00+00:00"}))
        (origen / v / "NOTAS.md").write_text(f"Mejoras de la {v}")
    trabajo = tmp_path / "trabajo"
    for k, v in {"ACTUALIZACIONES_ORIGEN": str(origen), "ACTUALIZACIONES_DIR": str(trabajo), "VERSION": "1.0.0",
                 "ACTUALIZACIONES_EJECUTOR": "anfitrion", "ACTUALIZACIONES_EXIGIR_CAB": False}.items():
        monkeypatch.setattr(settings, k, v)
    act.olvidar_consulta()
    yield {"origen": origen, "trabajo": trabajo}
    act.olvidar_consulta()


@pytest.fixture
def otro_superadmin(client, db):
    from app.models.user import User, UserRole, UserStatus
    db.add(User(id="superadmin-2-id", username="superadmin_2", email="superadmin2@contecflow.com",
                full_name="Segunda Superadmin", role=UserRole.admin, status=UserStatus.active, is_active=True,
                is_superadmin=True, organization_id="1", hashed_password=HASH_DE_PRUEBA,
                weekly_capacity_hours=40.0, currency="EUR"))
    db.commit()
    r = client.post("/api/v1/auth/login", json={"username": "superadmin_2", "password": _TEST_PASSWORD})
    assert r.status_code == 200, r.text
    return r.cookies.get("access_token")


def _sucesos(db, accion):
    from app.models.enterprise import AuditLog
    return db.query(AuditLog).filter(AuditLog.resource == act.RECURSO, AuditLog.action == accion).all()


def test_solo_el_superadmin_de_plataforma(client, admin_token, plataforma):
    for ruta in (URL, URL + "/aviso"):
        r = client.get(ruta, headers=auth(admin_token))
        assert r.status_code == 403 and r.json()["code"] == "solo_superadmin"
    r = client.post(URL + "/solicitudes", headers=auth(admin_token), json={"version": "v1.1.0", "motivo": "mejoras"})
    assert r.status_code == 403


def test_ciclo_completo_con_sod_y_cadena(client, db, superadmin_token, otro_superadmin, plataforma):
    # Estado y aviso: instalada 1.0.0; la 3 está publicada → fuera de N-1 (obligatoria).
    r = client.get(URL, headers=auth(superadmin_token))
    assert r.status_code == 200, r.text
    d = r.json()["data"]
    assert d["instalada"] == "v1.0.0" and d["plan"]["recomendada"] == "v2.0.0" and d["plan"]["fuera_de_n1"]
    assert [p["version"] for p in d["publicadas"]] == ["v3.0.0", "v2.0.0", "v1.1.0", "v1.0.0"]
    assert [p["permitida"] for p in d["publicadas"]] == [False, True, True, False]
    assert d["publicadas"][0]["notas"] == "Mejoras de la v3.0.0"
    aviso = client.get(URL + "/aviso", headers=auth(superadmin_token)).json()["data"]
    assert aviso["hay_nueva"] and aviso["obligatoria"] and aviso["ultima"] == "v3.0.0"
    assert len(_sucesos(db, act.A_CONSULTA)) == 1, "la consulta al origen queda en la cadena (y se reutiliza)"

    # N-1: no se puede proponer la 3 desde la 1.
    r = client.post(URL + "/solicitudes", headers=auth(superadmin_token), json={"version": "v3.0.0", "motivo": "saltar"})
    assert r.status_code == 422 and r.json()["code"] == "act_no_permitida"
    assert r.json()["params"]["recomendada"] == "v2.0.0"

    r = client.post(URL + "/solicitudes", headers=auth(superadmin_token),
                    json={"version": "v2.0.0", "motivo": "versión mayor del semestre"})
    assert r.status_code == 200, r.text
    sol = r.json()["data"]
    assert sol["codigo"] == "ACT-0001" and sol["estado"] == "propuesta" and sol["desde"] == "v1.0.0"
    assert "id" not in sol and "propuesta_por" not in sol and sol["propuesta_por_nombre"] == "Superadmin Test"

    # Solo una abierta a la vez.
    r = client.post(URL + "/solicitudes", headers=auth(otro_superadmin), json={"version": "v1.1.0", "motivo": "otra propuesta"})
    assert r.status_code == 409 and r.json()["code"] == "act_en_curso"

    # SoD: quien propone no aprueba.
    r = client.post(URL + "/solicitudes/ACT-0001/aprobar", headers=auth(superadmin_token), json={})
    assert r.status_code == 403 and r.json()["code"] == "act_sod"
    r = client.post(URL + "/solicitudes/ACT-0001/aprobar", headers=auth(otro_superadmin), json={"comentario": "visto"})
    assert r.status_code == 200, r.text
    assert r.json()["data"]["estado"] == "aprobada" and r.json()["data"]["aprobada_por_nombre"] == "Segunda Superadmin"

    # Orden firmada para el ejecutor del anfitrión, con las dos personas.
    ordenes = eje.ordenes_pendientes(plataforma["trabajo"])
    assert len(ordenes) == 1 and ordenes[0]["codigo"] == "ACT-0001" and ordenes[0]["hasta"] == "v2.0.0"
    from app.core.config import settings
    assert eje.orden_firmada(ordenes[0], settings.SECRET_KEY)
    assert ordenes[0]["propuesta_por"] == "superadmin-test-id" and ordenes[0]["aprobada_por"] == "superadmin-2-id"

    # El ejecutor apunta su diario (aquí, a mano) y la aplicación lo lleva a la cadena al leer el estado.
    diario = eje.Diario(plataforma["trabajo"], ordenes[0]["id"])
    for paso in eje.PASOS:
        diario.apuntar(paso, "ok")
    diario.terminar("completada", desde="v1.0.0", hasta="v2.0.0", codigo="ACT-0001")
    d = client.get(URL, headers=auth(otro_superadmin)).json()["data"]
    s = d["solicitudes"][0]
    assert s["estado"] == "completada" and [p["paso"] for p in s["pasos"]] == list(eje.PASOS)
    assert len(_sucesos(db, act.A_PASO)) == len(eje.PASOS) and len(_sucesos(db, act.A_RESULTADO)) == 1
    client.get(URL, headers=auth(otro_superadmin))  # repetir no duplica
    assert len(_sucesos(db, act.A_PASO)) == len(eje.PASOS)
    assert all(e.organization_id is None for e in _sucesos(db, act.A_PROPUESTA) + _sucesos(db, act.A_APROBADA))

    # La cadena de la plataforma sigue íntegra.
    from app.db import cadena_auditoria
    assert cadena_auditoria.verificar(db, None)["ok"]


def test_rechazar_y_cab_obligatorio(client, db, superadmin_token, otro_superadmin, plataforma, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "ACTUALIZACIONES_EXIGIR_CAB", True)
    r = client.post(URL + "/solicitudes", headers=auth(superadmin_token), json={"version": "v1.1.0", "motivo": "parche"})
    assert r.status_code == 422 and r.json()["code"] == "act_falta_cab"
    r = client.post(URL + "/solicitudes", headers=auth(superadmin_token),
                    json={"version": "v1.1.0", "motivo": "parche", "referencia_cab": "CHG-0042"})
    assert r.status_code == 200 and r.json()["data"]["referencia_cab"] == "CHG-0042"
    r = client.post(URL + "/solicitudes/ACT-0001/rechazar", headers=auth(otro_superadmin), json={"motivo": "esperar al viernes"})
    assert r.status_code == 200 and r.json()["data"]["estado"] == "rechazada"
    r = client.post(URL + "/solicitudes/ACT-0001/aprobar", headers=auth(otro_superadmin), json={})
    assert r.status_code == 409 and r.json()["code"] == "act_estado"
    r = client.post(URL + "/solicitudes/ACT-0009/aprobar", headers=auth(otro_superadmin), json={})
    assert r.status_code == 404 and r.json()["params"]["que"] == "solicitud_de_actualizacion"
    assert eje.ordenes_pendientes(plataforma["trabajo"]) == []
    assert len(_sucesos(db, act.A_RECHAZADA)) == 1


def test_origen_caido_se_audita_y_no_deja_proponer(client, db, superadmin_token, plataforma, monkeypatch):
    from app.core.config import settings
    monkeypatch.setattr(settings, "ACTUALIZACIONES_ORIGEN", str(plataforma["origen"] / "no-existe"))
    d = client.get(URL + "?refrescar=true", headers=auth(superadmin_token)).json()["data"]
    assert d["error_origen"] and d["plan"] is None and d["publicadas"] == []
    consulta = _sucesos(db, act.A_CONSULTA)
    assert consulta and json.loads(consulta[-1].metadata_)["error"]
    r = client.post(URL + "/solicitudes", headers=auth(superadmin_token), json={"version": "v1.1.0", "motivo": "parche"})
    assert r.status_code == 503 and r.json()["code"] == "act_origen_no_disponible"


# ── Anfitrión y lanzadores ────────────────────────────────────────────────────

def test_el_anfitrion_ve_la_misma_version_que_la_api(tmp_path):
    """Sin `VERSION` en el `.env`, el ejecutor del anfitrión tomaba 0.0.0 y la API 23.9.3: la orden aprobada (desde
    = la de la API) no habría casado nunca. Ahora los dos toman `VERSION_DE_FABRICA`."""
    from app.core.config import Settings
    from app.services.actualizaciones import ajustes as aj

    (tmp_path / ".env").write_text("SECRET_KEY=x\n", encoding="utf-8")
    combinados = aj.combinar({}, tmp_path)
    assert combinados["VERSION"] == aj.VERSION_DE_FABRICA == Settings.model_fields["VERSION"].default
    assert eje.leer_instalada(tmp_path, combinados)["version"] == ver.normalizar(aj.VERSION_DE_FABRICA)


def test_setup_sh_y_bat_tienen_actualizar():
    """`setup actualizar` (lo que anuncian la pantalla y la documentación) existe en los dos lanzadores."""
    from pathlib import Path

    raiz = Path(__file__).resolve().parents[1]
    sh = (raiz / "setup.sh").read_text(encoding="utf-8")
    bat = (raiz / "setup.bat").read_text(encoding="utf-8")
    assert "  actualizar)" in sh and "scripts/actualizar.py" in sh
    assert '"%CMD%"=="actualizar"' in bat and "scripts\\actualizar.py" in bat


def test_aviso_no_da_500_si_la_carpeta_no_se_puede_escribir(client, superadmin_token, plataforma, monkeypatch):
    """09-12-2026: en Docker la carpeta de trabajo era de solo lectura y el aviso (pedido en cada pantalla) daba 500."""
    def sin_permiso(_db):
        raise PermissionError(13, "Permission denied", str(plataforma["origen"]))
    monkeypatch.setattr(act, "incorporar_diario", sin_permiso)
    r = client.get(URL + "/aviso", headers=auth(superadmin_token))
    assert r.status_code == 200, r.text
    assert set(r.json()["data"]) >= {"instalada", "hay_nueva", "obligatoria"}


def test_docker_comparte_la_carpeta_de_actualizaciones_con_el_anfitrion():
    """La API escribe las órdenes donde las lee `setup actualizar`: mismo montaje y la carpeta la crea el arranque."""
    from pathlib import Path
    raiz = Path(__file__).resolve().parents[1]
    compose = (raiz / "docker-compose.yml").read_text(encoding="utf-8")
    api = compose.split("container_name: contecflow-api", 1)[1].split("container_name:", 1)[0]
    assert "./backups/actualizaciones:/app/backups/actualizaciones" in api
    pila = (raiz / "scripts" / "docker_stack.py").read_text(encoding="utf-8")
    assert "asegurar_carpeta_de_actualizaciones()" in pila.split("def arrancar(", 1)[1]
