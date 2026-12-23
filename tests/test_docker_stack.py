"""Invariantes del stack Docker (auditoría 2026-08, P2-12).

El despliegue anterior no podía funcionar y nadie lo había comprobado: sus
propios autores anotaron que nunca se levantó. Estos tests fijan por escrito las
propiedades de las que depende que funcione y que sea seguro, para que un cambio
que las rompa se detecte sin necesidad de un host con Docker.

Lo que NO cubren, y hay que decirlo: esto valida la DEFINICIÓN del stack, no que
levante. Un `docker compose --profile app up` en un host con Docker sigue siendo
imprescindible antes de publicar, y no se ha podido ejecutar en el entorno de la
auditoría.
"""
from __future__ import annotations

import pathlib
import re

import pytest

yaml = pytest.importorskip("yaml", reason="falta el paquete opcional PyYAML")

REPO = pathlib.Path(__file__).resolve().parents[1]
COMPOSE = REPO / "docker-compose.yml"
NGINX = REPO / "frontend" / "nginx.frontend.conf"
DOCKERIGNORE = REPO / ".dockerignore"


@pytest.fixture(scope="module")
def compose() -> dict:
    return yaml.safe_load(COMPOSE.read_text(encoding="utf-8"))


# ── Un solo fichero de compose ────────────────────────────────────────────────

#: Ficheros de compose que NO definen la aplicación (10-12-2026, PENDIENTE 62). Cada uno con su motivo.
COMPOSE_PERMITIDOS = {
    # Sobrecapa del principal (`-f docker-compose.yml -f ...`): añade el anfitrión de agentes (PENDIENTE 46).
    "deploy/docker-compose.agentes.yml": "sobrecapa",
    # Emuladores y dobles para los tests marcados `docker` (PENDIENTE 44, 45, 46 y 47); no levantan la aplicación.
    "tests/docker/docker-compose.yml": "emuladores",
    "tests/docker/docker-compose.agentes.yml": "emuladores",
    "tests/docker/docker-compose.gitlab.yml": "emuladores",
    "tests/docker/docker-compose.proxy-tls.yml": "emuladores",
}
_SERVICIOS_DE_LA_APP = {"api", "worker", "beat", "web", "migrate"}


def test_solo_existe_un_compose():
    """Antes había dos (docker-compose.dev.yml y deploy/docker-compose.yml).

    Dos definiciones de la misma infraestructura es la clase de divergencia que
    dejó al worker apuntando a otra base de datos que la API. Los perfiles
    resuelven dev vs producción sin duplicar. Los demás ficheros solo pueden ser
    sobrecapas (no construyen ni eligen imagen de la app) o emuladores de tests
    (no definen la app).
    """
    encontrados = sorted(
        f.relative_to(REPO).as_posix()
        for f in REPO.rglob("docker-compose*.yml")
        if "node_modules" not in f.parts and ".venv" not in f.parts and "venv" not in f.parts
    )
    otros = [f for f in encontrados if f != "docker-compose.yml"]
    assert "docker-compose.yml" in encontrados
    assert set(otros) <= set(COMPOSE_PERMITIDOS), (
        f"fichero de compose nuevo sin motivo en COMPOSE_PERMITIDOS: {sorted(set(otros) - set(COMPOSE_PERMITIDOS))}"
    )
    for f in otros:
        servicios = (yaml.safe_load((REPO / f).read_text(encoding="utf-8")).get("services") or {})
        de_la_app = _SERVICIOS_DE_LA_APP & set(servicios)
        if COMPOSE_PERMITIDOS[f] == "emuladores":
            assert not de_la_app, f"{f} define la aplicación ({sorted(de_la_app)}); va en docker-compose.yml"
        else:
            for nombre in de_la_app:
                assert not {"image", "build"} & set(servicios[nombre] or {}), (
                    f"{f}: la sobrecapa redefine la imagen de `{nombre}`; eso es un segundo compose")


# ── Seguridad de red ──────────────────────────────────────────────────────────

def test_ningun_puerto_se_publica_en_todas_las_interfaces(compose):
    """Con `"5432:5432"` Docker publica en 0.0.0.0.

    Este fichero se copia para levantar demos y preproducciones, y ahí eso
    significa un Postgres, un Redis sin contraseña y un almacén S3 accesibles desde
    toda la red con credenciales de desarrollo.
    """
    infractores = []
    for nombre, svc in compose["services"].items():
        for mapeo in svc.get("ports", []) or []:
            if not isinstance(mapeo, str):
                infractores.append(f"{nombre}: {mapeo!r} (formato no textual)")
                continue
            # Válido: "127.0.0.1:5434:5432" o "${VAR:-127.0.0.1:5434}:5432"
            if "127.0.0.1" not in mapeo and "localhost" not in mapeo:
                infractores.append(f"{nombre}: {mapeo}")
    assert not infractores, (
        "puertos publicados en todas las interfaces:\n  " + "\n  ".join(infractores)
    )


def test_la_api_no_publica_puerto_al_host(compose):
    """Quien entra es nginx, por la red interna.

    Publicar la API saltaría las cabeceras de seguridad y el tope de tamaño de
    cuerpo que aplica nginx.
    """
    api = compose["services"]["api"]
    assert not api.get("ports"), (
        "la API publica puertos al host: el acceso debe pasar por nginx"
    )
    assert api.get("expose"), "la API debe exponer su puerto a la red interna"


# ── Fallo temprano en vez de defectos silenciosos ─────────────────────────────

@pytest.mark.parametrize(
    "variable",
    ["POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB",
     "MINIO_ROOT_USER", "MINIO_ROOT_PASSWORD"],
)
def test_las_variables_criticas_usan_fallo_temprano(variable):
    """`${VAR:?}` aborta el `up` si falta; `${VAR:-algo}` arranca con un defecto.

    Un defecto silencioso en una credencial significa levantar el stack con
    credenciales conocidas sin que nadie se entere.
    """
    texto = COMPOSE.read_text(encoding="utf-8")
    usos = re.findall(r"\$\{" + variable + r"(:[?-][^}]*)?\}", texto)
    assert usos, f"{variable} no se usa en el compose"
    con_defecto = [u for u in usos if u.startswith(":-")]
    assert not con_defecto, (
        f"{variable} tiene valor por defecto en el compose ({con_defecto}): "
        "debe usar ${VAR:?} para fallar al arrancar"
    )


# ── Protección de los datos ───────────────────────────────────────────────────

def test_los_datos_irremplazables_estan_en_volumenes_externos(compose):
    """`external: true` hace que `docker compose down -v` no los borre.

    Es la lección del incidente del gestor documental externo (retirado): un `down -v` recreó los volúmenes
    y se perdieron los metadatos y el índice de golpe.
    """
    volumenes = compose.get("volumes", {})
    for nombre in ("postgres_data", "s3_data"):
        assert nombre in volumenes, f"falta el volumen {nombre}"
        assert volumenes[nombre].get("external") is True, (
            f"{nombre} contiene datos irremplazables y debe ser external: true"
        )


def test_setup_crea_los_volumenes_externos():
    """`external: true` impide que compose los cree, así que `up` fallaría con
    "external volume not found" en una máquina nueva. Los crea la lógica común de los dos
    lanzadores (01-12-2026): `scripts/docker_stack.py` (modo Docker) y `scripts/preparar_local.py`
    (PostgreSQL y Redis del modo local), que llaman setup.sh y setup.bat."""
    stack = (REPO / "scripts" / "docker_stack.py").read_text(encoding="utf-8")
    local = (REPO / "scripts" / "preparar_local.py").read_text(encoding="utf-8")
    for v in ("contecflow_postgres_data", "contecflow_s3_data"):
        assert v in stack, f"docker_stack.py no crea el volumen {v}"
    assert "asegurar_volumenes_persistentes()" in stack and "asegurar_volumenes_persistentes()" in local
    for lanzador in ("setup.sh", "setup.bat"):
        texto = (REPO / lanzador).read_text(encoding="utf-8")
        assert "docker_stack.py" in texto and "preparar_local.py" in texto and "infra" in texto, lanzador


# ── Reproducibilidad ──────────────────────────────────────────────────────────

def test_ninguna_imagen_usa_latest(compose):
    """Con un tag móvil, dos despliegues del mismo commit pueden levantar
    imágenes distintas y un fallo deja de ser reproducible."""
    import re

    def _por_defecto(imagen: str) -> str:
        # `${VAR:-valor}` se evalúa con su valor por defecto: es lo que levanta
        # un `up` sin .env, y una etiqueta móvil escondida ahí no se libra.
        return re.sub(r"\$\{[A-Z0-9_]+:-([^}]*)\}", r"\1", imagen)

    moviles = (":latest", ":stable", ":edge", ":nightly")
    infractores = []
    for n, svc in compose["services"].items():
        if not isinstance(svc.get("image"), str):
            continue
        imagen = _por_defecto(svc["image"])
        if "${" in imagen:
            continue
        sin_digest = imagen.split("@")[0]
        if "@sha256:" in imagen and not sin_digest.endswith(moviles):
            continue
        if sin_digest.endswith(moviles) and "@sha256:" not in imagen:
            infractores.append(f"{n}: {svc['image']}")
        elif ":" not in sin_digest.split("/")[-1]:
            infractores.append(f"{n}: {svc['image']}")
    assert not infractores, "imágenes sin versión fijada:\n  " + "\n  ".join(infractores)


def test_ninguna_imagen_sale_de_minio(compose):
    """MinIO cerró Docker Hub el 17-09-2026 y quay.io el 27-09-2026.

    No hay tag ni digest que se descargue: una línea copiada de un tutorial
    devolvería el `up` a un «pull access denied» que parece falta de
    credenciales y no lo es.
    """
    infractores = [
        f"{n}: {svc['image']}"
        for n, svc in compose["services"].items()
        if "minio/" in str(svc.get("image", ""))
    ]
    assert not infractores, "imágenes de MinIO, que ya no se sirven:\n  " + "\n  ".join(infractores)


def test_el_almacen_s3_no_arranca_con_el_up_por_defecto(compose):
    """En desarrollo la app guarda en `uploads/` y no usa S3.

    Cuando el almacén arrancaba sin perfil, que su imagen dejara de descargarse
    tumbó el `up` entero, y `setup.sh` cayó a SQLite en silencio. Tiene que
    arrancar con `--profile s3` y con `--profile app`, que es donde la app en
    Docker sí lo usa.
    """
    perfiles = set(compose["services"]["s3"].get("profiles") or [])
    assert {"s3", "app"} <= perfiles, (
        f"el almacén S3 tiene perfiles {sorted(perfiles)}: sin perfil arranca "
        "siempre, y sin `app` la API en Docker se queda sin él"
    )


# ── Lo que hacía imposible que funcionara ─────────────────────────────────────

def test_nginx_proxea_la_api():
    """El defecto que impedía que el despliegue funcionase.

    nginx servía sólo estáticos: el navegador cargaba la aplicación y ninguna
    llamada a la API llegaba a destino.
    """
    conf = NGINX.read_text(encoding="utf-8")
    assert "proxy_pass" in conf, "nginx no hace proxy a la API"
    assert re.search(r"location\s+/api/", conf), "falta el bloque location /api/"
    assert "upstream" in conf and "api:8000" in conf, (
        "el upstream debe apuntar al servicio api de la red de compose"
    )


def test_nginx_soporta_websocket():
    """Sin las cabeceras de Upgrade, el chat queda en reconexión perpetua."""
    conf = NGINX.read_text(encoding="utf-8")
    assert "$http_upgrade" in conf and '"upgrade"' in conf, (
        "falta la negociación de WebSocket en nginx"
    )


def test_nginx_acota_el_tamano_del_cuerpo():
    """Sin la directiva, nginx aplica 1 MB y rechaza subidas legítimas."""
    conf = NGINX.read_text(encoding="utf-8")
    assert re.search(r"client_max_body_size\s+\d+m", conf), (
        "falta client_max_body_size en nginx"
    )


def test_nginx_propaga_la_ip_real():
    """Sin X-Forwarded-For, el rate limiting por IP cuenta todas las peticiones
    como procedentes de nginx y un solo cliente agota la cuota de todos."""
    conf = NGINX.read_text(encoding="utf-8")
    for cabecera in ("X-Real-IP", "X-Forwarded-For", "X-Forwarded-Proto", "X-Forwarded-Host"):
        assert cabecera in conf, f"nginx no propaga {cabecera}"


def test_nginx_no_pisa_el_esquema_del_proxy_de_delante(compose):
    """Segunda auditoría 2026-11 (#23): nginx escucha en http y el TLS termina
    delante. Con `X-Forwarded-Proto $scheme` la API veía siempre http y la firma
    de Twilio (sobre la URL https) no cuadraba."""
    conf = NGINX.read_text(encoding="utf-8")
    assert not re.search(r"^\s*proxy_set_header\s+X-Forwarded-Proto\s+\$scheme;", conf, re.M)
    proto = conf.count("X-Forwarded-Proto $contecflow_forwarded_proto")
    assert proto == conf.count("proxy_pass http://contecflow_api;"), "algún proxy_pass sin el esquema original"
    assert conf.count("X-Forwarded-Host  $contecflow_forwarded_host") == proto
    # Y la API cree esas cabeceras de nginx (y solo de la red de compose).
    api = compose["services"]["api"]
    assert str(api["environment"]["TRUST_PROXY_HEADERS"]) == "1"
    assert "CONTECFLOW_PROXY_CIDRS" in api["environment"]["TRUSTED_PROXY_CIDRS"]
    assert "--no-proxy-headers" in api["command"][-1]


def test_el_index_no_se_cachea():
    """Es el único fichero sin hash en el nombre. Si se cachea, un despliegue
    nuevo sigue sirviendo un index que referencia bundles que ya no existen."""
    conf = NGINX.read_text(encoding="utf-8")
    bloque = conf[conf.index("location = /index.html"):]
    assert "no-store" in bloque[:400] or "no-cache" in bloque[:400], (
        "index.html debe servirse sin caché"
    )


# ── El contexto de build ──────────────────────────────────────────────────────

@pytest.mark.parametrize(
    "patron", [".env", ".git", "*.db", "uploads/", ".venv/", "node_modules/"]
)
def test_el_dockerignore_excluye_lo_sensible(patron):
    """Sin .dockerignore, el `COPY . .` metía SECRET_KEY, credenciales de base de
    datos, la clave de Anthropic, el historial de git y datos de clientes dentro
    de la imagen."""
    assert DOCKERIGNORE.exists(), "no existe .dockerignore"
    lineas = {
        l.strip() for l in DOCKERIGNORE.read_text(encoding="utf-8").splitlines()
        if l.strip() and not l.startswith("#")
    }
    assert patron in lineas, f".dockerignore no excluye {patron}"


# ── Planificador singleton ────────────────────────────────────────────────────

def test_beat_es_un_servicio_aparte(compose):
    """Antes iba como `worker --beat` en el mismo contenedor.

    Con más de una réplica del worker eso son varios planificadores disparando la
    misma tarea periódica: informes y correos duplicados.
    """
    assert "beat" in compose["services"], "beat debe ser un servicio propio"
    worker_cmd = " ".join(str(x) for x in compose["services"]["worker"]["command"])
    assert "--beat" not in worker_cmd, (
        "el worker no debe llevar --beat: beat tiene que ser singleton"
    )
    beat_cmd = " ".join(str(x) for x in compose["services"]["beat"]["command"])
    assert "beat" in beat_cmd


# ── Migraciones antes de la aplicación ────────────────────────────────────────

def test_la_api_espera_a_que_terminen_las_migraciones(compose):
    """Si la migración falla, la aplicación no debe arrancar con un esquema a
    medias."""
    api = compose["services"]["api"]
    dep = api["depends_on"]
    assert "migrate" in dep, "la API debe depender del servicio de migraciones"
    assert dep["migrate"]["condition"] == "service_completed_successfully"


def test_las_migraciones_usan_alembic(compose):
    """No `create_all` a pelo: es lo que ocultó el hueco de 19 tablas.

    01-12-2026: el servicio usa `scripts/migrar.py`, el mismo de setup.bat y setup.sh: una base con
    datos sigue por `alembic upgrade head`; solo una base VACÍA se crea desde los modelos y se marca
    en la cabeza (`stamp head`), porque la cadena desde la 001 no arranca sobre una base vacía.
    """
    cmd = " ".join(str(x) for x in compose["services"]["migrate"]["command"])
    assert "scripts/migrar.py" in cmd
    assert "create_all" not in cmd
    migrar = (pathlib.Path(__file__).resolve().parents[1] / "scripts" / "migrar.py").read_text(encoding="utf-8")
    assert 'command.upgrade(cfg, "head")' in migrar and 'command.stamp(cfg, "head")' in migrar
    assert '"alembic_version" not in tablas and "users" not in tablas' in migrar   # create_all solo en vacía


# ── Coherencia de las URLs internas ───────────────────────────────────────────

def test_los_servicios_de_app_comparten_configuracion(compose):
    """El ancla YAML evita que api, worker y beat se desincronicen.

    Era el tipo de divergencia que dejó al worker apuntando a otra base de datos.
    """
    urls = {}
    for nombre in ("api", "worker", "beat", "migrate"):
        env = compose["services"][nombre]["environment"]
        # PENDIENTE 118: solo la API puede ir por PgBouncer (`API_DB_DIRECCION`); por defecto es la misma dirección
        # directa que los demás (la migración y los cerrojos de Celery necesitan sesión propia).
        base = env["DATABASE_URL"].replace("${API_DB_DIRECCION:-postgres:5432}", "postgres:5432")
        urls[nombre] = (base, env["REDIS_URL"])
    distintos = {v for v in urls.values()}
    assert len(distintos) == 1, (
        f"los servicios de app no comparten DATABASE_URL/REDIS_URL: {urls}"
    )


def test_las_urls_internas_no_usan_localhost(compose):
    """Dentro de la red de compose los servicios se resuelven por nombre.

    Un `localhost` haría que el contenedor se conectara a sí mismo.
    """
    # 10-12-2026 (PENDIENTE 62): FRONTEND_URL y BACKEND_URL son la dirección PÚBLICA (la del navegador, por nginx;
    # `PUBLIC_URL`, 02-12-2026), no una URL interna entre contenedores: en local es localhost:8080 por diseño.
    publicas = {"FRONTEND_URL", "BACKEND_URL"}
    for nombre in ("api", "worker", "beat", "migrate"):
        env = compose["services"][nombre]["environment"]
        for clave, valor in env.items():
            if clave in publicas:
                continue
            if isinstance(valor, str) and ("URL" in clave or "ENDPOINT" in clave):
                assert "localhost" not in valor and "127.0.0.1" not in valor, (
                    f"{nombre}.{clave} apunta a localhost: {valor}"
                )
