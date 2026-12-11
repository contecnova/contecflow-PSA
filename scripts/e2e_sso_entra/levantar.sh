#!/usr/bin/env bash
# Proveedor OIDC con claims tipo Entra ID (tid, oid, preferred_username, groups) para la prueba de extremo a extremo
# del PENDIENTE 63 [M4]. Keycloak en Docker con HTTPS (certificado propio para `localhost`), sin cuentas ni servidores
# externos (docs/DECISIONES.md §8). Uso:
#   scripts/e2e_sso_entra/levantar.sh            # arranca y deja las variables en $TRABAJO/e2e.env
#   scripts/e2e_sso_entra/levantar.sh parar      # para y borra el contenedor (y el reenvío de `docker`)
#   scripts/e2e_sso_entra/levantar.sh docker     # con la pila Docker en marcha: la API (contenedor) llega al emulador
# Los usuarios del realm llevan `id` fijo: es el `sub` del token y la app lo guarda al vincular la cuenta; sin él,
# cada recreación del emulador daba otro `sub` y la entrada siguiente era 403 `sso_identidad_distinta` (en Entra el
# `sub` es estable). 11-12-2026, PENDIENTE 62.
# Variables: KEYCLOAK_IMAGE (por defecto quay.io/keycloak/keycloak:26.0), KC_PUERTO (8443), FRONTEND (http://localhost:3000)
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
TRABAJO="${TRABAJO:-$DIR/.trabajo}"
NOMBRE=contecflow-e2e-keycloak
IMAGEN="${KEYCLOAK_IMAGE:-quay.io/keycloak/keycloak:26.0}"
PUERTO="${KC_PUERTO:-8443}"
FRONTEND="${FRONTEND:-http://localhost:3000}"

RELEVO=contecflow-e2e-kc-relevo
if [ "${1:-}" = "parar" ]; then docker rm -f "$RELEVO" "$NOMBRE" >/dev/null 2>&1 || true; exit 0; fi
# Pila Docker (11-12-2026, PENDIENTE 62): en el contenedor de la API `localhost:8443` es el propio contenedor. Un
# reenvío en SU espacio de red lleva ese puerto al que el emulador publica en el anfitrión (pasarela de la red del
# compose), así la API usa las mismas URL que el navegador. Se repite si se recrea la API.
if [ "${1:-}" = "docker" ]; then
  PASARELA=$(docker inspect contecflow-api -f '{{range .NetworkSettings.Networks}}{{.Gateway}}{{end}}')
  docker rm -f "$RELEVO" >/dev/null 2>&1 || true
  docker run -d --name "$RELEVO" --network container:contecflow-api --entrypoint python \
    -v "$DIR/relevo.py:/relevo.py:ro" contecflow-api:local /relevo.py 127.0.0.1 "$PUERTO" "$PASARELA" "$PUERTO" >/dev/null
  sleep 1
  docker exec contecflow-api python -c "import httpx; httpx.get('https://localhost:$PUERTO/realms/contoso/.well-known/openid-configuration').raise_for_status()" \
    && echo "La API llega al emulador por https://localhost:$PUERTO (reenvío a $PASARELA:$PUERTO)"
  exit $?
fi

mkdir -p "$TRABAJO"
aleatorio() { python3 -c "import secrets; print(secrets.token_urlsafe(24))"; }
guid() { python3 -c "import uuid; print(uuid.uuid4())"; }

# Certificado propio para localhost (el discovery tiene que ser HTTPS).
if [ ! -f "$TRABAJO/kc.crt" ]; then
  openssl req -x509 -newkey rsa:2048 -nodes -days 7 -subj "/CN=localhost" \
    -addext "subjectAltName=DNS:localhost,IP:127.0.0.1" -keyout "$TRABAJO/kc.key" -out "$TRABAJO/kc.crt" 2>/dev/null
  chmod 644 "$TRABAJO/kc.key"
fi
# Confianza para el backend: las CA del sistema (o la de SSL_CERT_FILE) más este certificado.
cat "${SSL_CERT_FILE:-/etc/ssl/certs/ca-certificates.crt}" "$TRABAJO/kc.crt" > "$TRABAJO/ca.pem"

# Identificadores y secretos de esta ejecución (nunca en git).
if [ ! -f "$TRABAJO/e2e.env" ]; then
  cat > "$TRABAJO/e2e.env" <<VARS
E2E_TID_CONTOSO=$(guid)
E2E_TID_FABRIKAM=$(guid)
E2E_APP_ID=$(guid)
E2E_OTRA_APP_ID=$(guid)
E2E_GRUPO_PLANTA=$(guid)
E2E_SECRETO_APP=$(aleatorio)
E2E_SECRETO_OTRA=$(aleatorio)
E2E_CLAVE_IDP=$(aleatorio)
E2E_KC=https://localhost:$PUERTO
E2E_CA=$TRABAJO/ca.pem
VARS
fi
set -a; . "$TRABAJO/e2e.env"; set +a
python3 - "$DIR/realm.plantilla.json" "$TRABAJO/realm.json" <<PY
import sys
s = open(sys.argv[1]).read()
for k, v in {"APP_ID": "$E2E_APP_ID", "OTRA_APP_ID": "$E2E_OTRA_APP_ID", "SECRETO_APP": "$E2E_SECRETO_APP",
             "SECRETO_OTRA": "$E2E_SECRETO_OTRA", "TID_CONTOSO": "$E2E_TID_CONTOSO", "TID_FABRIKAM": "$E2E_TID_FABRIKAM",
             "GRUPO_PLANTA": "$E2E_GRUPO_PLANTA", "CLAVE": "$E2E_CLAVE_IDP", "FRONTEND": "$FRONTEND"}.items():
    s = s.replace("\${" + k + "}", v)
open(sys.argv[2], "w").write(s)
PY

docker rm -f "$NOMBRE" >/dev/null 2>&1 || true
docker run -d --name "$NOMBRE" -p "$PUERTO:8443" \
  -e KC_BOOTSTRAP_ADMIN_USERNAME=admin -e KC_BOOTSTRAP_ADMIN_PASSWORD="$(aleatorio)" \
  -e KC_HTTPS_CERTIFICATE_FILE=/opt/kc/kc.crt -e KC_HTTPS_CERTIFICATE_KEY_FILE=/opt/kc/kc.key \
  -e KC_HOSTNAME="https://localhost:$PUERTO" \
  -v "$TRABAJO/kc.crt:/opt/kc/kc.crt:ro" -v "$TRABAJO/kc.key:/opt/kc/kc.key:ro" \
  -v "$TRABAJO/realm.json:/opt/keycloak/data/import/realm.json:ro" \
  "$IMAGEN" start-dev --import-realm >/dev/null

for _ in $(seq 1 90); do
  if curl -sf --cacert "$TRABAJO/kc.crt" --noproxy localhost "https://localhost:$PUERTO/realms/contoso/.well-known/openid-configuration" >/dev/null; then
    echo "Keycloak listo: https://localhost:$PUERTO/realms/contoso (variables en $TRABAJO/e2e.env)"; exit 0
  fi
  sleep 2
done
echo "Keycloak no arrancó a tiempo:"; docker logs --tail 40 "$NOMBRE"; exit 1
