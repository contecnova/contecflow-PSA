#!/bin/bash

# ============================================================
#  Contecflow — Script de instalación y arranque (Linux, macOS y Git Bash)
#  Uso (sin argumentos muestra esta lista):
#  02-12-2026: Docker es el modo POR DEFECTO, igual que producción (todo el stack en contenedores,
#  con controles previos, copias y actualización). El modo sin contenedores de app queda como
#  `./setup.sh dev ...`, solo para programar con recarga en caliente, y también con PostgreSQL y
#  Redis en Docker (nunca SQLite). Lógica en scripts/docker_stack.py y scripts/copia_docker.py.
#    ./setup.sh install         → controles, construye y arranca todo; si la base está vacía pregunta demo/clean
#    ./setup.sh demo|clean      → igual, sembrando ese modo de datos
#    ./setup.sh start [demo|clean] → arranca (reconstruye lo que haya cambiado)
#    ./setup.sh stop            → para todos los contenedores (conserva los datos)
#    ./setup.sh status          → estado de los contenedores y URLs
#    ./setup.sh update          → git pull, copia previa, imágenes nuevas, migraciones y salud
#    ./setup.sh check           → solo los controles previos (Docker, WSL2, Compose, memoria, disco, puertos)
#    ./setup.sh backup          → copia de la base y los ficheros del stack en backups/
#    ./setup.sh restore <carpeta> → restaura una copia (verifica integridad antes)
#    ./setup.sh docker-clean    → borra los volúmenes regenerables (conserva PostgreSQL y S3)
#    ./setup.sh dev [install|demo|clean|start|stop|update|backup|restore] → modo programador
#    ./setup.sh test-postgres / e2e / cobertura / lint-css → calidad a mano (ver README)
#    ./setup.sh release ...     → proceso de versión (scripts/release.py)
#    SETUP_INIT_MODE=demo|clean ./setup.sh start → modo no interactivo (CI/CD)
#    BACKEND_PORT / FRONTEND_PORT / CF_POSTGRES_PORT / CF_REDIS_PORT → puertos (8000 / 3000 / 5434 / 6381)
#    BACKEND_HOST → dónde escucha la API (127.0.0.1)
#    CONTECFLOW_TAREAS=auto|celery|integrado → cómo corren las tareas programadas
#    CONTECFLOW_INFRA_DOCKER=0 → modo dev con un PostgreSQL propio (no levanta el de Docker)
#  La lógica común con setup.bat vive en scripts/*.py (preparar_local, migrar, comprobar_esquema,
#  docker_stack, modo_tareas, sincronizar_contrasenas_demo, credenciales_iniciales, copia_local,
#  release...): los dos lanzadores hacen lo mismo, con los mismos pasos y mensajes (01-12-2026, 3k).
# ============================================================

set -e

CYAN='\033[0;36m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
BOLD='\033[1m'
NC='\033[0m'

# Igual que setup.bat: el modo UTF-8 de Python para todo lo que se lanza desde aquí.
export PYTHONUTF8=1

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
# Puertos: los del entorno si vienen (BACKEND_PORT=8010 ./setup.sh start); si no, los de siempre.
BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-3000}"
# Logs y PID: /tmp, o la carpeta temporal del sistema si hay otra (TMPDIR).
TMP_DIR="${TMPDIR:-/tmp}"
TMP_DIR="${TMP_DIR%/}"
VENV_DIR=""
PY_BIN=""
REQUESTED_MODE=""
INIT_MODE=""

log()   { echo -e "${CYAN}[INFO]${NC} $1"; }
ok()    { echo -e "${GREEN}[OK]${NC} $1"; }
warn()  { echo -e "${YELLOW}[WARN]${NC} $1"; }
error() { echo -e "${RED}[ERROR]${NC} $1"; }

echo ""
echo -e "${CYAN}${BOLD} ============================================${NC}"
echo -e "${CYAN}${BOLD}   CONTECFLOW${NC}"
echo -e "${CYAN}${BOLD}   Professional Services Automation${NC}"
echo -e "${CYAN}${BOLD} ============================================${NC}"
echo "  Plataforma PSA Enterprise"
echo ""

check_command() {
  command -v "$1" &>/dev/null
}

hash_file() {
  if check_command sha256sum; then
    sha256sum "$1" 2>/dev/null | awk '{print $1}'
  elif check_command shasum; then
    shasum -a 256 "$1" 2>/dev/null | awk '{print $1}'
  else
    echo "nohash"
  fi
}

# Huella de una lista de ficheros (uno por línea en la entrada): ruta y contenido de cada uno.
hash_file_list() {
  if check_command sha256sum; then
    tr '\n' '\0' | xargs -0 -r sha256sum 2>/dev/null | sha256sum | awk '{print $1}'
  elif check_command shasum; then
    tr '\n' '\0' | xargs -0 shasum -a 256 2>/dev/null | shasum -a 256 | awk '{print $1}'
  else
    echo "nohash"
  fi
}

usage() {
  echo "Uso (todo en Docker, igual que producción):"
  echo "  ./setup.sh install            → controles, construye y arranca todo; base vacía: pregunta demo/clean"
  echo "  ./setup.sh demo               → igual, con datos demo"
  echo "  ./setup.sh clean              → igual, con BD vacía (solo admin)"
  echo "  ./setup.sh start [demo|clean] → arranca (reconstruye lo que haya cambiado)"
  echo "  ./setup.sh stop               → para todos los contenedores (conserva datos)"
  echo "  ./setup.sh status             → estado de los contenedores y URLs"
  echo "  ./setup.sh update             → git pull, copia previa, imágenes nuevas, migraciones y salud"
  echo "  ./setup.sh actualizar [aplicar|vigilar|estado] → aplica la versión aprobada en Configuración → Actualizaciones"
  echo "  ./setup.sh actualizar servicio instalar|quitar|estado → «vigilar» como servicio (systemd; con sudo, del sistema)"
  echo "  ./setup.sh superadmin listar|nombrar <correo>|retirar <correo> → superadministradores de plataforma"
  echo "  ./setup.sh check              → solo controles: Docker, WSL2, Compose, memoria, disco y puertos"
  echo "  ./setup.sh backup             → copia de la base y los ficheros en backups"
  echo "  ./setup.sh restore <carpeta>  → verifica la copia, para la app y la restaura (pide confirmación)"
  echo "  ./setup.sh prueba-recuperacion [<carpeta>] → restaura la copia en un entorno limpio, mide RTO/RPO y deja el acta"
  echo "  ./setup.sh pruebas-intrusion <url> → ZAP y nuclei en Docker contra la instalación; informe para CAPA"
  echo "  ./setup.sh migrar-almacen-s3 [--simular|--sin-borrar|--limite N] → pasa los ficheros locales (uploads/) a S3/MinIO"
  echo "  ./setup.sh docker-clean       → borra los volúmenes regenerables (conserva PostgreSQL y S3)"
  echo ""
  echo "Modo programador (API y web en el equipo con recarga en caliente; PostgreSQL y Redis en Docker):"
  echo "  ./setup.sh dev [install|demo|clean|start [demo|clean]|stop|update|backup|restore <carpeta>]"
  echo ""
  echo "  ./setup.sh test-postgres [args de pytest] → tests contra un PostgreSQL efímero en Docker"
  echo "  ./setup.sh e2e [--ver] [args de pytest] → flujos de negocio extremo a extremo en una copia aislada (docs/uat)"
  echo "  ./setup.sh cobertura [--solo backend|frontend] [args de pytest] → informes en la carpeta cobertura"
  echo "  ./setup.sh lint-css           → stylelint sobre frontend/src"
  echo "  ./setup.sh release estado|revisar|verificar <v> o release <v> → versión: revisión independiente, SBOM, análisis y etiqueta firmada"
  echo ""
  echo "  ./setup.sh help               → esta ayuda"
  echo ""
  echo "  Alias: seed = demo; zero / cero / admin-only / admin_only = clean; docker / docker-start / docker-up = start"
  echo "  CI/CD: SETUP_INIT_MODE=demo|clean ./setup.sh start"
  echo "  Puertos: BACKEND_PORT=8010, FRONTEND_PORT=3010, CF_POSTGRES_PORT=5434 o CF_REDIS_PORT=6381 antes de ./setup.sh"
  echo "  Red:     BACKEND_HOST=0.0.0.0 abre la API a la red local (por defecto solo 127.0.0.1)"
  echo "  Tareas:  CONTECFLOW_TAREAS=auto|celery|integrado (auto: Celery si hay Redis; si no, integrado)"
  echo "  Infra:   CONTECFLOW_INFRA_DOCKER=0 modo dev con un PostgreSQL propio (no levanta el de Docker)"
  exit 1
}

# ── Python 3.10+ ──────────────────────────────────────────────────────────────
find_python() {
  local cmd version
  for cmd in python3.12 python3.11 python3.10 python3 python; do
    if check_command "$cmd"; then
      version=$("$cmd" -c "import sys; v=sys.version_info; print(v.major*100+v.minor)" 2>/dev/null || echo 0)
      if [ "$version" -ge 310 ] 2>/dev/null; then
        echo "$cmd"
        return 0
      fi
    fi
  done
  return 1
}

# .venv (también venv/ de instalaciones antiguas y el de Windows si se usa Git Bash).
resolve_venv_bins() {
  if [ -x "$SCRIPT_DIR/.venv/bin/python" ]; then
    VENV_DIR="$SCRIPT_DIR/.venv"; PY_BIN="$VENV_DIR/bin/python"
  elif [ -x "$SCRIPT_DIR/venv/bin/python" ]; then
    VENV_DIR="$SCRIPT_DIR/venv"; PY_BIN="$VENV_DIR/bin/python"
  elif [ -f "$SCRIPT_DIR/.venv/Scripts/python.exe" ]; then
    VENV_DIR="$SCRIPT_DIR/.venv"; PY_BIN="$VENV_DIR/Scripts/python.exe"
  else
    VENV_DIR="$SCRIPT_DIR/.venv"; PY_BIN="$VENV_DIR/bin/python"
  fi
}

require_venv() {
  resolve_venv_bins
  if [ ! -x "$PY_BIN" ] && [ ! -f "$PY_BIN" ]; then
    error "Falta el entorno virtual. Ejecuta antes: ./setup.sh dev install"
    exit 1
  fi
}

install_homebrew() {
  if ! check_command brew; then
    warn "Homebrew no encontrado. Instalando..."
    /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)" || {
      error "No se pudo instalar Homebrew. Instálalo manualmente desde https://brew.sh"
      return 1
    }
    [ -f "/opt/homebrew/bin/brew" ] && eval "$(/opt/homebrew/bin/brew shellenv)"
    check_command brew || { error "Homebrew sigue sin estar en PATH: abre un terminal nuevo."; return 1; }
  fi
}

# Instala con el gestor de paquetes del sistema: install_packages <apt> <dnf/yum> <pacman> <zypper> <apk>
install_packages() {
  if check_command apt-get; then sudo apt-get update -qq && sudo apt-get install -y $1
  elif check_command dnf; then sudo dnf install -y $2
  elif check_command yum; then sudo yum install -y $2
  elif check_command pacman; then sudo pacman -Sy --noconfirm $3
  elif check_command zypper; then sudo zypper --non-interactive install $4
  elif check_command apk; then sudo apk add --no-cache $5
  else return 1
  fi
}

install_python() {
  warn "Python 3.10+ no encontrado. Instalando Python 3.12..."
  if [[ "$OSTYPE" == "darwin"* ]]; then
    install_homebrew && brew install python@3.12 || return 1
  else
    install_packages "python3.12 python3.12-venv" "python3.12" "python" "python311 python311-pip" "python3 py3-pip" \
      || install_packages "python3 python3-venv" "python3" "python" "python3 python3-pip" "python3 py3-pip" || {
        error "No se pudo instalar Python automáticamente. Instálalo desde https://www.python.org/downloads/"
        return 1
      }
  fi
  find_python >/dev/null || {
    error "Python se instaló, pero no está en PATH en esta sesión. Abre un terminal nuevo y repite."
    return 1
  }
}

install_node() {
  warn "Node.js no encontrado. Instalando Node.js LTS..."
  if [[ "$OSTYPE" == "darwin"* ]]; then
    install_homebrew && brew install node || return 1
  else
    if check_command apt-get; then
      curl -fsSL https://deb.nodesource.com/setup_lts.x | sudo -E bash - || warn "No se pudo configurar NodeSource: se usan los paquetes del sistema"
    fi
    install_packages "nodejs" "nodejs npm" "nodejs npm" "nodejs npm" "nodejs npm" || {
      error "No se pudo instalar Node.js automáticamente. Instálalo desde https://nodejs.org/"
      return 1
    }
  fi
  check_command node || { error "Node.js se instaló, pero no está en PATH en esta sesión. Abre un terminal nuevo."; return 1; }
  check_command npm || { error "npm no está disponible tras instalar Node.js. Reinstálalo desde https://nodejs.org/"; return 1; }
  log "Node.js instalado y validado."
}

# ── Docker (la lógica vive en scripts/docker_stack.py, la misma que setup.bat) ──
# Solo usa la biblioteca estándar: vale el Python del sistema si aún no hay .venv.
docker_stack_python() {
  resolve_venv_bins
  if [ -x "$PY_BIN" ] || [ -f "$PY_BIN" ]; then
    echo "$PY_BIN"
  else
    find_python
  fi
}

docker_stack() {
  cd "$SCRIPT_DIR"
  local py
  py="$(docker_stack_python)" || true
  if [ -z "$py" ]; then
    error "Hace falta Python 3 para el modo Docker (https://www.python.org/downloads/)"
    exit 1
  fi
  "$py" scripts/docker_stack.py "$@"
}

# Actualizaciones aprobadas en Configuración (PENDIENTE 53): scripts/actualizar.py, solo biblioteca estándar.
docker_actualizar() {
  cd "$SCRIPT_DIR"
  local py
  py="$(docker_stack_python)" || true
  if [ -z "$py" ]; then
    error "Hace falta Python 3 para aplicar actualizaciones (https://www.python.org/downloads/)"
    exit 1
  fi
  "$py" scripts/actualizar.py "$@"
}

docker_copia() {
  cd "$SCRIPT_DIR"
  local py
  py="$(docker_stack_python)" || true
  if [ -z "$py" ]; then
    error "Hace falta Python 3 para el modo Docker (https://www.python.org/downloads/)"
    exit 1
  fi
  "$py" scripts/copia_docker.py "$@"
}

# ── Modo de datos ─────────────────────────────────────────────────────────────
resolve_init_mode() {
  local raw="${1:-$SETUP_INIT_MODE}"
  INIT_MODE=""
  case "$(echo "$raw" | tr '[:upper:]' '[:lower:]')" in
    demo|seed) INIT_MODE="demo" ;;
    clean|zero|cero|admin-only|admin_only) INIT_MODE="clean" ;;
    "")
      echo ""
      echo "Inicialización de datos"
      echo "  1) demo  - carga datos de demo"
      echo "  2) clean - base vacía salvo usuario admin"
      local choice=""
      read -r -p "Elige [1/2] (default 1): " choice || true
      if [ "$choice" = "2" ]; then INIT_MODE="clean"; else INIT_MODE="demo"; fi
      ;;
    *)
      error "Modo de inicialización inválido: $raw (usa demo|clean)"
      exit 1
      ;;
  esac
}

apply_selected_data_mode() {
  case "$INIT_MODE" in
    clean) prepare_admin_only_database ;;
    demo)  prepare_demo_database ;;
    *) error "INIT_MODE no soportado: $INIT_MODE"; exit 1 ;;
  esac
}

prepare_demo_database() {
  echo ""
  log "Inicializando base de datos con datos demo..."
  cd "$SCRIPT_DIR"
  "$PY_BIN" -m app.db.seed || { error "Fallo al cargar datos demo"; exit 1; }
  ok "Datos demo cargados"
  # PENDIENTE 79 (13-12-2026): resumen mensual de imputaciones (panel y lista de proyectos). Si falla, no para:
  # la tarea del beat lo rehace y, mientras, el panel suma en vivo.
  "$PY_BIN" -m app.services.resumen_de_imputaciones actualizar || warn "Resumen de imputaciones sin rehacer (lo hará el worker)"
}

prepare_admin_only_database() {
  echo ""
  log "Reseteando base de datos (solo admin) ..."
  cd "$SCRIPT_DIR"
  "$PY_BIN" scripts/reset_to_admin_only.py || { error "Fallo al resetear base de datos a modo clean"; exit 1; }
  ok "Base de datos limpia con solo admin"
}

# ── Base de datos: scripts/preparar_local.py base (el mismo que setup.bat) ────
# SQLite con quick_check (y limpieza de -wal/-shm si falla), scripts/migrar.py (copia previa si hay
# migraciones destructivas), scripts/comprobar_esquema.py (alembic_version puede decir head sin haber
# ejecutado las revisiones), rol de aplicación sin privilegios (RLS, solo PostgreSQL) y estado de
# pgvector. Si algo falla, NO se arranca con un esquema a medias.
# $1 = --rehacer-vacia (solo al instalar): una SQLite sin usuarios se rehace desde cero.
preparar_base() {
  cd "$SCRIPT_DIR"
  "$PY_BIN" scripts/preparar_local.py base "$@" || exit 1
}

# ── Backend ───────────────────────────────────────────────────────────────────
setup_backend() {
  echo ""
  log "[PASO 1/3] Configurando backend..."
  cd "$SCRIPT_DIR"

  local PYTHON
  PYTHON=$(find_python) || { install_python || exit 1; PYTHON=$(find_python); }
  log "Python encontrado: $PYTHON ($("$PYTHON" --version 2>&1))"

  resolve_venv_bins
  if [ ! -x "$PY_BIN" ] && [ ! -f "$PY_BIN" ]; then
    log "Creando entorno virtual..."
    "$PYTHON" -m venv "$SCRIPT_DIR/.venv" || { error "No se pudo crear el entorno virtual"; exit 1; }
    resolve_venv_bins
  fi

  local REQ_HASH_FILE="$VENV_DIR/.req_hash" REQ_HASH
  REQ_HASH=$(hash_file requirements.lock)
  if [ ! -f "$REQ_HASH_FILE" ] || [ "$(cat "$REQ_HASH_FILE")" != "$REQ_HASH" ]; then
    log "Instalando dependencias Python..."
    "$PY_BIN" -m ensurepip --upgrade >/dev/null 2>&1 || true
    "$PY_BIN" -m pip install --quiet --upgrade pip || warn "No se pudo actualizar pip (se sigue con el que hay)"
    # PENDIENTE 9: lockfile con hashes (scripts/bloquear_dependencias.py), igual que la imagen Docker.
    "$PY_BIN" -m pip install --quiet --require-hashes -r requirements.lock || { error "Fallo al instalar dependencias"; exit 1; }
    echo "$REQ_HASH" > "$REQ_HASH_FILE"
  else
    log "Dependencias Python sin cambios, omitiendo pip install"
  fi

  if [ -f "requirements-ml.txt" ]; then
    local REQ_ML_HASH_FILE="$VENV_DIR/.req_ml_hash" REQ_ML_HASH
    REQ_ML_HASH=$(hash_file requirements-ml.lock)
    if [ ! -f "$REQ_ML_HASH_FILE" ] || [ "$(cat "$REQ_ML_HASH_FILE")" != "$REQ_ML_HASH" ]; then
      log "Instalando dependencias ML (requirements-ml.lock)..."
      "$PY_BIN" -m pip install --quiet --require-hashes -r requirements-ml.lock || { error "Fallo al instalar dependencias ML"; exit 1; }
      echo "$REQ_ML_HASH" > "$REQ_ML_HASH_FILE"
    else
      log "Dependencias ML sin cambios, omitiendo pip install"
    fi
    # Solo macOS: LightGBM (churn) necesita OpenMP del sistema; sin él el churn cae a las reglas.
    if [ "$(uname)" = "Darwin" ] && check_command brew && ! brew list libomp >/dev/null 2>&1; then
      log "Instalando libomp (OpenMP para LightGBM)..."
      brew install libomp || warn "No se pudo instalar libomp: el churn usará las reglas de respaldo."
    fi
  fi

  # Dependencias opcionales: CMDB auto-discovery (boto3=AWS, kubernetes=K8s).
  if [ -f "requirements-discovery.txt" ]; then
    log "Instalando dependencias opcionales de CMDB discovery..."
    "$PY_BIN" -m pip install --quiet -r requirements-discovery.txt || \
      warn "Algunas dependencias opcionales de discovery no se pudieron instalar (no es bloqueante)"
  else
    if grep -qE '^AWS_ACCESS_KEY_ID=.+' .env 2>/dev/null; then
      log "AWS configurado - instalando boto3..."
      "$PY_BIN" -m pip install --quiet boto3 || warn "No se pudo instalar boto3"
    fi
    if grep -qE '^KUBECONFIG=.+|^K8S_IN_CLUSTER=true' .env 2>/dev/null; then
      log "Kubernetes configurado - instalando kubernetes client..."
      "$PY_BIN" -m pip install --quiet kubernetes || warn "No se pudo instalar kubernetes client"
    fi
  fi

  # .env, infraestructura y base: la misma lógica que setup.bat, en scripts/preparar_local.py
  # (01-12-2026, cierre 3k). `env` crea el .env desde .env.example si falta y rellena solo lo que
  # falta o es un marcador (secretos y contraseñas aleatorios, ENVIRONMENT, clave de recibos,
  # origen de la web); si ENVIRONMENT no es válido, para. `infra` levanta PostgreSQL y Redis en
  # Docker si hay Docker y la base es nueva o ya es la de Docker (una SQLite con datos se conserva;
  # CONTECFLOW_INFRA_DOCKER=0 lo omite). `base` migra y comprueba el esquema.
  "$PY_BIN" scripts/preparar_local.py env || exit 1
  "$PY_BIN" scripts/preparar_local.py infra || exit 1
  preparar_base --rehacer-vacia

  sync_demo_passwords
}

# ── Frontend ──────────────────────────────────────────────────────────────────
setup_frontend() {
  echo ""
  log "[PASO 2/3] Configurando frontend..."
  cd "$SCRIPT_DIR"
  check_command node || install_node || exit 1
  log "Node.js $(node --version)"
  log "npm $(npm --version)"
  local NODE_MAJOR
  NODE_MAJOR=$(node --version | cut -d. -f1 | tr -d 'v')
  if [ "$NODE_MAJOR" -lt 18 ] 2>/dev/null; then
    warn "Node.js $NODE_MAJOR detectado. Se recomienda v18+."
  fi

  cd "$SCRIPT_DIR/frontend"
  local PKG_HASH_FILE="node_modules/.pkg_hash" PKG_HASH NEED_NPM_INSTALL=0
  PKG_HASH=$(hash_file package.json)
  if [ ! -d "node_modules" ] || [ ! -f "$PKG_HASH_FILE" ] || [ "$(cat "$PKG_HASH_FILE")" != "$PKG_HASH" ]; then
    NEED_NPM_INSTALL=1
  fi
  if [ ! -f "node_modules/vite/dist/node/cli.js" ]; then
    warn "Vite no encontrado en node_modules. Ejecutando npm install..."
    NEED_NPM_INSTALL=1
  fi
  if [ "$NEED_NPM_INSTALL" -eq 1 ]; then
    log "Instalando dependencias npm (puede tardar unos minutos)..."
    npm install --no-fund --no-audit --prefer-offline --legacy-peer-deps || { error "Fallo npm install"; exit 1; }
    echo "$PKG_HASH" > "$PKG_HASH_FILE"
  else
    log "Dependencias npm sin cambios, omitiendo npm install"
  fi
  cd "$SCRIPT_DIR"
}

# ── Contraseñas de los usuarios demo alineadas con el .env ────────────────────
# Toda la lógica en scripts/sincronizar_contrasenas_demo.py (el mismo que setup.bat): solo
# development/test y alias; admin con SUPERADMIN_PASSWORD y el resto con DEFAULT_USER_PASSWORD;
# centinela con el SHA-256 de las dos (nunca en claro).
sync_demo_passwords() {
  cd "$SCRIPT_DIR"
  local salida
  salida=$("$PY_BIN" scripts/sincronizar_contrasenas_demo.py --centinela "$VENV_DIR/.pwd_hash" 2>/dev/null | tail -1 || true)
  case "$salida" in
    ok:*)        log "Contraseñas demo alineadas con .env (${salida#ok:} usuarios)" ;;
    sin-cambios) log "Contraseñas demo sin cambios, omitiendo rehash" ;;
    omitido:*)   warn "Sincronización de contraseñas demo omitida: ${salida#omitido:}" ;;
    *)           warn "No se pudieron sincronizar las contraseñas demo: $salida" ;;
  esac
}

# ── Modo de las tareas en segundo plano ───────────────────────────────────────
# scripts/modo_tareas.py (el mismo que setup.bat) busca un Redis que responda (REDIS_URL del .env,
# 6379 local o el de Docker en CF_REDIS_PORT) y escribe REDIS_URL si faltaba:
#   celery    = API con ENABLE_APSCHEDULER=0, más worker y beat de Celery
#   integrado = API con el planificador integrado (APScheduler, que replica todo el calendario de
#               beat); no se lanzan procesos que fallarían.
decidir_modo_tareas() {
  local salida
  salida=$("$PY_BIN" scripts/modo_tareas.py 2>/dev/null | tail -1 || true)
  TAREAS_MODO="${salida%% *}"
  TAREAS_DETALLE="${salida#* }"
  if [ "$TAREAS_MODO" = "celery" ]; then
    RUN_APSCHEDULER=0
    RUN_CELERY_BEAT=1
    ok "Tareas en segundo plano: Celery con Redis $TAREAS_DETALLE"
  else
    TAREAS_MODO="integrado"
    RUN_APSCHEDULER=1
    RUN_CELERY_BEAT=0
    echo ""
    warn "=========================================================="
    warn "Sin Redis: $TAREAS_DETALLE. Se arranca SIN Celery."
    warn "Las tareas programadas (SLA, buzón, avisos...) las ejecuta el"
    warn "planificador integrado de la API (APScheduler). No se lanzan"
    warn "worker ni beat. Lo que se encola al momento (.delay) no corre."
    warn "Para usar Celery: arranca Redis (6379, o el de Docker en ${CF_REDIS_PORT:-6381})"
    warn "y vuelve a ejecutar ./setup.sh dev start."
    warn "=========================================================="
    echo ""
  fi
}

# ── Puertos ───────────────────────────────────────────────────────────────────
# Ocupado si responde en IPv4 o en IPv6: Vite (Node 17+) escucha en «localhost», que suele ser solo ::1.
port_busy() {
  (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null || (exec 3<>"/dev/tcp/::1/$1") 2>/dev/null
}

# Lanza en segundo plano en SU PROPIO grupo de procesos (control de trabajos): al parar se mata el
# grupo entero (npm → vite → esbuild, uvicorn, celery), también sin lsof ni fuser. Medido el
# 01-12-2026 en Linux sin lsof: matar solo el PID de npm dejaba a Vite vivo en el 3000.
lanzar() {
  set -m
  "$@" &
  LANZADO_PID=$!
  set +m
}

matar_grupo() {
  kill -TERM -- "-$1" 2>/dev/null || kill "$1" 2>/dev/null || true
}

kill_port() {
  if check_command lsof; then
    local pids
    pids=$(lsof -ti:"$1" -sTCP:LISTEN 2>/dev/null || true)
    # Sin `xargs -r`: el xargs de macOS antiguo no lo admite.
    [ -z "$pids" ] || kill -9 $pids 2>/dev/null || true
  elif check_command fuser; then
    fuser -k -n tcp "$1" >/dev/null 2>&1 || true
  fi
}

wait_port_free() {
  local i
  for i in $(seq 1 "${2:-15}"); do
    port_busy "$1" || return 0
    sleep 1
  done
  return 1
}

# Responde una URL (curl si está; si no, Python del entorno virtual).
url_ok() {
  if check_command curl; then
    curl --silent --fail --connect-timeout 1 --max-time 1 "$1" >/dev/null 2>&1
  else
    "$PY_BIN" -c "import sys,urllib.request; urllib.request.urlopen(sys.argv[1], timeout=1)" "$1" >/dev/null 2>&1
  fi
}

# ── Celery (worker y beat), solo en modo celery ───────────────────────────────
start_background_jobs() {
  log "Arrancando tareas en segundo plano (Celery worker y beat)..."
  lanzar "$PY_BIN" -m celery -A app.worker.celery_app worker --loglevel=info --concurrency=2 -Q celery,documentos,pesadas \
    > "$TMP_DIR/contecflow-worker.log" 2>&1
  echo "$LANZADO_PID" > "$TMP_DIR/contecflow-worker.pid"
  lanzar "$PY_BIN" -m celery -A app.worker.celery_app beat --loglevel=info \
    --schedule "$TMP_DIR/contecflow-celerybeat-schedule" \
    > "$TMP_DIR/contecflow-beat.log" 2>&1
  echo "$LANZADO_PID" > "$TMP_DIR/contecflow-beat.pid"
  sleep 3
  local nombre
  for nombre in worker beat; do
    if ! kill -0 "$(cat "$TMP_DIR/contecflow-$nombre.pid")" 2>/dev/null; then
      warn "Celery $nombre no ha arrancado (¿Redis parado?). Revisa $TMP_DIR/contecflow-$nombre.log"
      tail -5 "$TMP_DIR/contecflow-$nombre.log" || true
    fi
  done
}

parar_procesos() {
  local nombre
  for nombre in worker beat backend frontend; do
    if [ -f "$TMP_DIR/contecflow-$nombre.pid" ]; then
      matar_grupo "$(cat "$TMP_DIR/contecflow-$nombre.pid")"
      rm -f "$TMP_DIR/contecflow-$nombre.pid"
    fi
  done
  kill_port "$BACKEND_PORT"
  kill_port "$FRONTEND_PORT"
  wait_port_free "$BACKEND_PORT" 15 || true
  wait_port_free "$FRONTEND_PORT" 15 || true
}

# ── Arranque ──────────────────────────────────────────────────────────────────
start_services() {
  echo ""
  log "[PASO 3/3] Arrancando servicios..."
  cd "$SCRIPT_DIR"

  resolve_venv_bins
  if [ ! -x "$PY_BIN" ] && [ ! -f "$PY_BIN" ]; then
    warn "Entorno virtual no encontrado. Inicializando backend automáticamente..."
    setup_backend
  fi
  if [ ! -f "$SCRIPT_DIR/frontend/node_modules/vite/dist/node/cli.js" ]; then
    warn "Frontend no preparado. Inicializando frontend automáticamente..."
    setup_frontend
  fi
  check_command curl || warn "curl no encontrado: se comprueba el arranque con Python"
  check_command lsof || check_command fuser || warn "Ni lsof ni fuser: no se podrán liberar puertos ocupados por otros programas"

  # Siempre, antes de arrancar: las contraseñas demo con el .env, también en `start`.
  sync_demo_passwords
  decidir_modo_tareas

  # Liberar puertos y procesos de un arranque anterior.
  parar_procesos
  wait_port_free "$BACKEND_PORT" 15 || { error "El puerto $BACKEND_PORT sigue ocupado antes de arrancar el backend."; exit 1; }
  wait_port_free "$FRONTEND_PORT" 15 || { error "El puerto $FRONTEND_PORT sigue ocupado antes de arrancar el frontend."; exit 1; }

  log "Arrancando backend en puerto $BACKEND_PORT..."
  # Un solo planificador (con los dos activos la API se niega a arrancar): Celery beat si hay Redis;
  # si no, el integrado. Auditoría 22-11-2026 (01 B2): solo en este equipo (127.0.0.1); para abrirlo
  # a la red local, BACKEND_HOST=0.0.0.0 ./setup.sh dev start. Docker no pasa por aquí.
  lanzar env ENABLE_APSCHEDULER=$RUN_APSCHEDULER ENABLE_CELERY_BEAT=$RUN_CELERY_BEAT "$PY_BIN" -m uvicorn app.main:app \
    --host "${BACKEND_HOST:-127.0.0.1}" \
    --port "$BACKEND_PORT" \
    --log-level info \
    > "$TMP_DIR/contecflow-backend.log" 2>&1
  BACKEND_PID=$LANZADO_PID
  echo "$BACKEND_PID" > "$TMP_DIR/contecflow-backend.pid"

  # Máx. 600 s backend / 300 s frontend: con la máquina cargada tarda varios minutos.
  echo -n "[INFO] Esperando backend"
  local i listo=0
  for i in $(seq 1 600); do
    if url_ok "http://127.0.0.1:$BACKEND_PORT/health"; then listo=1; break; fi
    if ! kill -0 "$BACKEND_PID" 2>/dev/null; then
      echo ""
      error "El backend se ha parado al arrancar. Últimas líneas de $TMP_DIR/contecflow-backend.log:"
      tail -20 "$TMP_DIR/contecflow-backend.log" || true
      exit 1
    fi
    echo -n "."
    sleep 1
  done
  echo ""
  if [ "$listo" -ne 1 ]; then
    error "El backend no respondió en 600 segundos."
    error "Revisa los logs: $TMP_DIR/contecflow-backend.log"
    exit 1
  fi
  log "Backend listo"

  if [ "$TAREAS_MODO" = "celery" ]; then
    start_background_jobs
  fi

  # Caché de Vite: se limpia si cambió el código del frontend (.ts, .tsx, .js, .jsx).
  mkdir -p frontend/node_modules
  local VITE_HASH_FILE="frontend/node_modules/.vite_src_hash" VITE_HASH
  VITE_HASH=$(find frontend/src -type f \( -name "*.ts" -o -name "*.tsx" -o -name "*.js" -o -name "*.jsx" \) 2>/dev/null | sort | hash_file_list)
  if [ ! -f "$VITE_HASH_FILE" ] || [ "$(cat "$VITE_HASH_FILE")" != "$VITE_HASH" ]; then
    rm -rf frontend/node_modules/.vite 2>/dev/null || true
    echo "$VITE_HASH" > "$VITE_HASH_FILE"
  fi
  # Validar JSX solo si el código cambió.
  if [ -f "frontend/node_modules/@babel/parser/lib/index.js" ]; then
    local JSX_HASH_FILE="frontend/node_modules/.jsx_hash" JSX_HASH
    JSX_HASH=$(find frontend/src -type f -name "*.jsx" 2>/dev/null | sort | hash_file_list)
    if [ ! -f "$JSX_HASH_FILE" ] || [ "$(cat "$JSX_HASH_FILE")" != "$JSX_HASH" ]; then
      if [ -f "frontend/validate.cjs" ]; then
        log "Validando JSX con Babel..."
        node frontend/validate.cjs || { error "Errores en JSX detectados. Corrige los archivos marcados."; exit 1; }
        echo "$JSX_HASH" > "$JSX_HASH_FILE"
        log "JSX validado correctamente"
      else
        warn "frontend/validate.cjs no encontrado - omitiendo validación JSX"
      fi
    else
      log "JSX sin cambios, omitiendo validación Babel"
    fi
  fi

  log "Arrancando frontend en puerto $FRONTEND_PORT..."
  cd "$SCRIPT_DIR/frontend"
  lanzar env API_URL="http://localhost:$BACKEND_PORT" npm run dev -- --port "$FRONTEND_PORT" --strictPort \
    > "$TMP_DIR/contecflow-frontend.log" 2>&1
  FRONTEND_PID=$LANZADO_PID
  cd "$SCRIPT_DIR"
  echo "$FRONTEND_PID" > "$TMP_DIR/contecflow-frontend.pid"

  echo -n "[INFO] Esperando frontend"
  listo=0
  for i in $(seq 1 300); do
    if url_ok "http://localhost:$FRONTEND_PORT"; then listo=1; break; fi
    echo -n "."
    sleep 1
  done
  echo ""
  if [ "$listo" -ne 1 ]; then
    error "El frontend no respondió en 300 segundos."
    error "Revisa los logs: $TMP_DIR/contecflow-frontend.log"
    exit 1
  fi
  log "Frontend listo"

  echo ""
  echo "============================================"
  echo -e "  ${GREEN}${BOLD}Contecflow listo [OK]${NC}"
  echo "============================================"
  echo ""
  echo "  App:      http://localhost:$FRONTEND_PORT"
  echo "  API:      http://localhost:$BACKEND_PORT/api/v1/docs"
  echo "  Logs:     $TMP_DIR/contecflow-backend.log"
  if [ "$TAREAS_MODO" = "celery" ]; then
    echo "  Tareas:   Celery ($TMP_DIR/contecflow-worker.log y contecflow-beat.log)"
  else
    echo "  Tareas:   planificador integrado de la API (sin Redis ni Celery)"
  fi
  echo ""
  # Cada usuario con la suya, solo los que existen y sin contraseñas fuera de development/test.
  "$PY_BIN" scripts/credenciales_iniciales.py || true
  echo ""
  echo "  Para parar:  ./setup.sh dev stop   (o Ctrl+C aquí)"
  echo ""

  if [[ "$OSTYPE" == "darwin"* ]]; then
    (sleep 2 && open "http://localhost:$FRONTEND_PORT") &
  elif check_command xdg-open && [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
    (sleep 2 && xdg-open "http://localhost:$FRONTEND_PORT" >/dev/null 2>&1) &
  fi

  # Los servicios siguen mientras este terminal esté abierto; Ctrl+C los para todos.
  trap 'echo ""; log "Parando Contecflow..."; parar_procesos; exit 0' INT TERM
  wait "$BACKEND_PID" "$FRONTEND_PID" || true
}

stop_services() {
  log "Parando Contecflow..."
  parar_procesos
  ok "Servicios parados."
  resolve_venv_bins
  if [ -x "$PY_BIN" ] || [ -f "$PY_BIN" ]; then
    "$PY_BIN" "$SCRIPT_DIR/scripts/preparar_local.py" aviso-docker || true
  fi
}

# ── Main ──────────────────────────────────────────────────────────────────────
# Modo por defecto: todo en Docker (scripts/docker_stack.py, el mismo que setup.bat).
# docker / docker-start / docker-up / docker-stop / docker-status: nombres de antes del 02-12-2026.
# Modo programador (dev): API y web en el equipo con recarga en caliente; PostgreSQL y Redis en Docker.
main_dev() {
  local SUB="${1:-start}" ARG="${2:-}"
  case "$SUB" in
    start)
      log "Modo: solo arrancar"
      REQUESTED_MODE="$ARG"
      resolve_venv_bins
      if [ ! -x "$PY_BIN" ] && [ ! -f "$PY_BIN" ]; then
        setup_backend
      fi
      if [ ! -f "$SCRIPT_DIR/frontend/node_modules/vite/dist/node/cli.js" ]; then
        setup_frontend
      fi
      preparar_base
      # Sin modo explícito (argumento o SETUP_INIT_MODE) se conserva la base.
      if [ -z "$REQUESTED_MODE$SETUP_INIT_MODE" ]; then
        log "Se conserva la base de datos existente"
      else
        resolve_init_mode "$REQUESTED_MODE"
        apply_selected_data_mode
      fi
      start_services
      ;;
    stop)
      stop_services
      ;;
    update)
      log "Modo: actualizar dependencias y esquema"
      setup_backend
      setup_frontend
      echo ""
      ok "Actualización completada. Ejecuta: ./setup.sh dev start"
      ;;
    backup)
      # Copia local (SQLite o PostgreSQL + uploads/) del modo dev.
      require_venv
      cd "$SCRIPT_DIR"
      "$PY_BIN" scripts/copia_local.py backup || { error "La copia de seguridad ha fallado. Revisa el mensaje de arriba."; exit 1; }
      ;;
    restore)
      [ -n "$ARG" ] || { error "Uso: ./setup.sh dev restore <carpeta de la copia en backups, o su MANIFIESTO>"; exit 1; }
      require_venv
      cd "$SCRIPT_DIR"
      # Primero se comprueba la copia sin tocar nada; solo si es íntegra se para la app.
      "$PY_BIN" scripts/copia_local.py verificar "$ARG" || { error "La copia no supera la verificación de integridad: no se restaura nada."; exit 1; }
      log "Parando la app antes de restaurar..."
      parar_procesos
      "$PY_BIN" scripts/copia_local.py restore "$ARG" || { error "La restauración no se ha completado. Revisa el mensaje de arriba."; exit 1; }
      ok "Restaurado. Arranca con: ./setup.sh dev start"
      ;;
    install|demo|seed|clean|zero|cero|admin-only|admin_only)
      case "$SUB" in
        install) REQUESTED_MODE="" ;;
        demo|seed) REQUESTED_MODE="demo" ;;
        *) REQUESTED_MODE="clean" ;;
      esac
      setup_backend
      setup_frontend
      resolve_init_mode "$REQUESTED_MODE"
      apply_selected_data_mode
      start_services
      ;;
    *)
      error "Opción de dev desconocida: $SUB"
      echo ""
      usage
      ;;
  esac
}

CMD="${1:-}"
ARG="${2:-}"
[ -n "$ARG" ] || ARG="${SETUP_INIT_MODE:-}"
case "$CMD" in
  ""|help|-h|--help)
    usage
    ;;
  dev)
    main_dev "${2:-}" "${3:-}"
    ;;
  install)
    docker_stack arrancar preguntar
    ;;
  demo|seed)
    docker_stack arrancar demo
    ;;
  clean|zero|cero|admin-only|admin_only)
    docker_stack arrancar clean
    ;;
  start|docker|docker-start|docker-up)
    docker_stack arrancar ${ARG:+"$ARG"}
    ;;
  stop|docker-stop)
    # Todos los perfiles (infra, app, observabilidad, s3, host-metrics), sin -v: los datos se conservan.
    docker_stack parar
    ;;
  status|docker-status)
    docker_stack estado
    ;;
  update)
    docker_stack actualizar
    ;;
  check)
    docker_stack comprobar
    ;;
  actualizar)
    # PENDIENTE 53: aplica la orden firmada que deja la aprobación (descarga, firma, copia previa, migraciones,
    # reinicio, salud y vuelta atrás automática). Sin argumento: una pasada (aplicar).
    # PENDIENTE 160: «actualizar servicio instalar|quitar|estado» deja «vigilar» como servicio del sistema.
    if [ $# -ge 2 ]; then docker_actualizar "${@:2}"; else docker_actualizar aplicar; fi
    ;;
  superadmin)
    # PENDIENTE 160: superadministradores desde la consola del servidor (scripts/superadmin.py, auditado).
    # Con el stack Docker en marcha se ejecuta dentro de la API (misma base y ajustes); si no, con el venv local.
    cd "$SCRIPT_DIR"
    if docker ps --format '{{.Names}}' 2>/dev/null | grep -qx contecflow-api; then
      docker exec -i contecflow-api python scripts/superadmin.py "${@:2}"
    else
      require_venv
      "$PY_BIN" scripts/superadmin.py "${@:2}"
    fi
    ;;
  docker-clean)
    # Solo en desarrollo o pruebas (ENVIRONMENT del .env; sin él, producción: se niega).
    # Borra los volúmenes regenerables y CONSERVA PostgreSQL y S3 (externos).
    docker_stack limpiar
    ;;
  backup)
    # Copia de la base y los ficheros del stack Docker (scripts/copia_docker.py, el mismo que setup.bat).
    docker_copia backup
    ;;
  restore)
    [ -n "${2:-}" ] || { error "Uso: ./setup.sh restore <carpeta de la copia en backups, o su MANIFIESTO>"; exit 1; }
    docker_copia restore "$2"
    ;;
  prueba-recuperacion)
    # Prueba de recuperación ante desastres (PENDIENTE 54): entorno desechable, nunca toca la base del usuario.
    cd "$SCRIPT_DIR"
    "$(docker_stack_python)" scripts/prueba_recuperacion.py "${@:2}"
    ;;
  pruebas-intrusion)
    # Pruebas de intrusión automáticas (PENDIENTE 54): ZAP y nuclei en Docker; informe en informes/intrusion.
    cd "$SCRIPT_DIR"
    "$(docker_stack_python)" scripts/pruebas_intrusion.py "${@:2}"
    ;;
  migrar-almacen-s3)
    # PENDIENTE 76 (docs/ALMACENAMIENTO.md): uploads/ → S3/MinIO, idempotente y reanudable, con SHA-256; borra lo
    # local solo tras verificar. Con el stack arrancado corre dentro de contecflow-api (su volumen de ficheros).
    cd "$SCRIPT_DIR"
    "$(docker_stack_python)" scripts/migrar_almacen_a_s3.py "${@:2}"
    ;;
  test-postgres|e2e|cobertura)
    # Calidad a mano (24-11-2026): nunca en hooks ni CI y sin umbrales. La lógica vive en
    # scripts/test_postgres.py y scripts/cobertura.py; lo demás se pasa tal cual.
    require_venv
    cd "$SCRIPT_DIR"
    if [ "$CMD" = "test-postgres" ]; then
      "$PY_BIN" scripts/test_postgres.py "${@:2}"
    elif [ "$CMD" = "e2e" ]; then
      "$PY_BIN" scripts/e2e.py "${@:2}"
    else
      "$PY_BIN" scripts/cobertura.py "${@:2}"
    fi
    ;;
  lint-css)
    cd "$SCRIPT_DIR/frontend"
    npm run lint:css
    ;;
  release)
    # Proceso de versión (29-11-2026, docs/seguridad/ciclo_de_desarrollo_seguro.md): a mano, nunca en
    # hooks ni CI. Toda la lógica está en scripts/release.py. Instala las herramientas si faltan.
    require_venv
    cd "$SCRIPT_DIR"
    "$PY_BIN" -c "import cyclonedx_py, pip_audit" >/dev/null 2>&1 || "$PY_BIN" -m pip install -q --require-hashes -r requirements-release.lock
    "$PY_BIN" scripts/release.py "${@:2}"
    ;;
  *)
    error "Opción desconocida: $CMD"
    echo ""
    usage
    ;;
esac
