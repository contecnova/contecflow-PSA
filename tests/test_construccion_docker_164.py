"""PENDIENTE 164: construir la imagen con mala red no toca la base, y las copias no entran en la imagen."""
from __future__ import annotations

import sys
import types
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))
import docker_stack as d  # noqa: E402


class _Env:
    def __init__(self, **valores):
        self.valores = {"POSTGRES_USER": "contecflow", "POSTGRES_PASSWORD": "o'clave", **valores}

    def leer(self, clave):
        return self.valores.get(clave, "")


@pytest.fixture
def pasos(monkeypatch):
    """`arrancar` sin Docker: anota en orden lo que haría."""
    hechos: list = []

    def anota(nombre, devuelve=None):
        return lambda *a, **k: (hechos.append(nombre), devuelve)[1]

    for nombre in ("comprobar", "asegurar_volumenes_persistentes", "asegurar_carpeta_de_actualizaciones", "preparar_base",
                   "alinear_contrasena_de_la_base", "rehacer_base_desde_cero"):
        monkeypatch.setattr(d, nombre, anota(nombre))
    monkeypatch.setattr(d, "asegurar_env", lambda: _Env())
    monkeypatch.setattr(d, "exportar_certificados_del_equipo", lambda: 0)
    monkeypatch.setattr(d, "_servicios_en_marcha", lambda: ["api", "worker-pesadas", "web"])
    monkeypatch.setattr(d, "_migraciones_ok", lambda: False)
    monkeypatch.setattr(d, "_estado_contenedor", lambda *_: ("ausente", ""))

    def compose(*args, **_):
        orden = [a for a in args if a not in d.PERFILES]
        hechos.append(" ".join(orden))
        return types.SimpleNamespace(returncode=1 if orden[:1] == ["up"] else 0, stdout="", stderr="")

    monkeypatch.setattr(d, "compose", compose)
    return hechos


def test_si_falla_la_construccion_la_base_no_se_toca_y_la_app_vuelve(pasos, monkeypatch, capsys):
    monkeypatch.setattr(d, "construir_imagenes", lambda **_: "red")
    with pytest.raises(SystemExit):
        d.arrancar("demo")
    assert "rehacer_base_desde_cero" not in pasos
    assert pasos[-1] == "start api worker-pesadas web"
    assert "red lenta o inestable" in capsys.readouterr().out


def test_la_demo_rehace_la_base_despues_de_construir_y_antes_de_levantar(pasos, monkeypatch):
    monkeypatch.setattr(d, "construir_imagenes", lambda **_: (pasos.append("construir"), "")[1])
    with pytest.raises(SystemExit):   # el `up` simulado falla: hasta ahí llega la prueba
        d.arrancar("demo")
    orden = [pasos.index(p) for p in ("alinear_contrasena_de_la_base", "construir", "rehacer_base_desde_cero", "up -d")]
    assert orden == sorted(orden)


def test_sin_demo_la_base_no_se_rehace(pasos, monkeypatch):
    monkeypatch.setattr(d, "construir_imagenes", lambda **_: "")
    with pytest.raises(SystemExit):
        d.arrancar("")
    assert "rehacer_base_desde_cero" not in pasos


@pytest.mark.parametrize("salida, causa", [
    ("ReadTimeoutError: HTTPSConnectionPool(host='files.pythonhosted.org', port=443): Read timed out.", "red"),
    ("('Connection aborted.', ConnectionResetError(104, 'Connection reset by peer'))", "red"),
    ("npm error code SELF_SIGNED_CERT_IN_CHAIN", "certificados"),
    ("[SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed ... Read timed out", "certificados"),
    ("error TS2304: Cannot find name 'x'", "otro"), ("", "otro"),
])
def test_causa_del_fallo_de_construccion(salida, causa):
    assert d.causa_del_fallo(salida) == causa
    assert d.MENSAJES_DE_CONSTRUCCION[causa]


def test_la_construccion_se_reintenta_una_vez(monkeypatch):
    llamadas: list = []
    monkeypatch.setattr(d, "_construir", lambda *a: (llamadas.append(a), (1, "Read timed out"))[1])
    assert d.construir_imagenes(actualizar_bases=True) == "red"
    assert llamadas == [("--pull", "migrate"), ("migrate",)]


def test_rehacer_y_sembrar_paran_todos_los_workers():
    import yaml
    servicios = yaml.safe_load((RAIZ / "docker-compose.yml").read_text(encoding="utf-8"))["services"]
    workers = {n for n in servicios if n.startswith("worker")}
    assert workers | {"api", "beat"} == set(d.SERVICIOS_QUE_ESCRIBEN)


def test_la_contrasena_de_la_base_se_alinea_sin_ensenarla(monkeypatch, capsys):
    entra = iter([False, True])
    ordenes: list = []
    monkeypatch.setattr(d, "_entra_en_la_base", lambda: next(entra))
    monkeypatch.setattr(d.subprocess, "run", lambda args, **k: ordenes.append((args, k["input"])))
    d.alinear_contrasena_de_la_base(_Env())
    args, sql = ordenes[0]
    assert sql == "ALTER ROLE \"contecflow\" PASSWORD 'o''clave';"
    assert "clave" not in " ".join(args) and "o'clave" not in capsys.readouterr().out


def test_si_la_contrasena_no_se_puede_alinear_se_para(monkeypatch):
    monkeypatch.setattr(d, "_entra_en_la_base", lambda: False)
    monkeypatch.setattr(d.subprocess, "run", lambda *a, **k: None)
    with pytest.raises(SystemExit):
        d.alinear_contrasena_de_la_base(_Env())


def test_sin_env_y_con_datos_no_se_inventa_otro(monkeypatch, tmp_path):
    monkeypatch.setattr(d, "ENV", tmp_path / ".env")
    monkeypatch.setattr(d, "_volumen_con_datos", lambda _: True)
    monkeypatch.delenv("CONTECFLOW_ENV_NUEVO", raising=False)
    with pytest.raises(SystemExit):
        d.asegurar_env()
    assert not (tmp_path / ".env").exists()


@pytest.mark.parametrize("con_datos, forzado", [(False, ""), (True, "1")])
def test_sin_datos_o_a_proposito_si_se_crea(monkeypatch, tmp_path, con_datos, forzado):
    monkeypatch.setattr(d, "ENV", tmp_path / ".env")
    monkeypatch.setattr(d, "_volumen_con_datos", lambda _: con_datos)
    monkeypatch.setattr(d, "_volumen_existe", lambda _: con_datos)
    monkeypatch.setenv("CONTECFLOW_ENV_NUEVO", forzado)
    d.asegurar_env()
    assert "SECRET_KEY=" in (tmp_path / ".env").read_text(encoding="utf-8")


@pytest.mark.parametrize("patron", ["backups/", "**/*.dump", "**/*.sql", "**/.env", "**/.env.*", "**/*.pem", "**/*.key"])
def test_las_copias_y_los_secretos_no_entran_en_la_imagen(patron):
    lineas = [li.strip() for li in (RAIZ / ".dockerignore").read_text(encoding="utf-8").splitlines()]
    assert patron in lineas
    assert not [li for li in lineas if li.startswith("!") and "backups" in li]


def test_pip_tiene_margen_y_cache_ajustables():
    texto = (RAIZ / "deploy" / "Dockerfile.backend").read_text(encoding="utf-8")
    compose = (RAIZ / "docker-compose.yml").read_text(encoding="utf-8")
    activo = "\n".join(li for li in texto.splitlines() if not li.startswith("#"))
    assert activo.index("PIP_DEFAULT_TIMEOUT=${PIP_ESPERA_S}") < activo.index("pip install")
    assert "PIP_RETRIES=${PIP_REINTENTOS}" in activo
    assert activo.count("--mount=type=cache,id=contecflow-pip") == activo.count("pip install") == 2
    assert "--no-cache-dir" not in activo and "PIP_NO_CACHE_DIR" not in activo
    assert "${PIP_ESPERA_S:-120}" in compose and "${PIP_REINTENTOS:-10}" in compose
