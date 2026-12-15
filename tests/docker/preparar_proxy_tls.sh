#!/usr/bin/env bash
# Prepara la prueba de «Del ticket al PR» detrás de un proxy que inspecciona TLS (PENDIENTE 44).
# Guía: tests/docker/README.md y docs/integraciones/TICKET_A_PR.md §14.
#
# 1. PKI de pruebas en tests/docker/salida/proxy_tls/ (fuera de git): una CA «pública» que firma el borde
#    (git.prueba.test, api.modelo.prueba.test) y la CA «corporativa» de mitmproxy.
# 2. confianza-con-proxy.pem: el almacén COMPLETO que necesita quien sale por el proxy (raíces del sistema + la
#    CA corporativa). Es lo que se pone en TICKET_PR_EXTRA_CA_FILE (agente) y SSL_CERT_FILE (servidor).
# 3. Imagen del doble de OpenCode (el modelo y la imagen reales necesitan credenciales: DECISIONES §8).
# 4. Levanta mitmproxy, el borde y el modelo, y une el GitLab de pruebas a la red «internet».
set -euo pipefail

AQUI="$(cd "$(dirname "$0")" && pwd)"
SALIDA="${AQUI}/salida/proxy_tls"
GITLAB="${GITLAB_PRUEBAS_CONTENEDOR:-contecflow-gitlab-pruebas}"
IMAGEN_MOTOR="${MOTOR_DOBLE_IMAGE:-contecflow-pruebas/opencode-doble:44}"
SISTEMA="${CA_DEL_SISTEMA:-/etc/ssl/certs/ca-certificates.crt}"

mkdir -p "${SALIDA}/pki" "${SALIDA}/mitm"
cd "${SALIDA}/pki"
if [[ ! -f internet-ca.crt ]]; then
  openssl req -x509 -newkey rsa:2048 -nodes -days 3 -subj "/CN=CA publica de pruebas contecflow" \
    -keyout internet-ca.key -out internet-ca.crt 2>/dev/null
  openssl req -newkey rsa:2048 -nodes -subj "/CN=git.prueba.test" -keyout borde.key -out borde.csr 2>/dev/null
  printf 'subjectAltName=DNS:git.prueba.test,DNS:api.modelo.prueba.test\nextendedKeyUsage=serverAuth\n' > borde.ext
  openssl x509 -req -in borde.csr -CA internet-ca.crt -CAkey internet-ca.key -CAcreateserial -days 3 \
    -extfile borde.ext -out borde.crt 2>/dev/null
  openssl req -x509 -newkey rsa:2048 -nodes -days 3 -subj "/CN=Proxy corporativo de pruebas (inspeccion TLS)" \
    -addext "basicConstraints=critical,CA:TRUE" -addext "keyUsage=critical,keyCertSign,cRLSign" \
    -keyout corporativa.key -out corporativa.crt 2>/dev/null
  cat corporativa.key corporativa.crt > "${SALIDA}/mitm/mitmproxy-ca.pem"
  chmod 0644 borde.key "${SALIDA}/mitm/mitmproxy-ca.pem"   # se leen desde los contenedores; solo pruebas
fi
chmod 0777 "${SALIDA}/mitm"                                   # mitmproxy (usuario sin privilegios) escribe aquí
cat "${SISTEMA}" corporativa.crt > "${SALIDA}/confianza-con-proxy.pem"
echo "PKI lista: ${SALIDA}"

# Rutas relativas a tests/docker: en Windows (Git Bash) hace falta MSYS_NO_PATHCONV=1 para el `-subj` de openssl,
# y con él Docker recibe «/c/Users/...» tal cual y no lo encuentra (15-12-2026).
cd "${AQUI}"
docker build -q -t "${IMAGEN_MOTOR}" proxy_tls/motor >/dev/null
echo "Imagen del doble del motor: ${IMAGEN_MOTOR}"

docker compose -f docker-compose.proxy-tls.yml up -d
docker network connect contecflow-pruebas-internet "${GITLAB}" 2>/dev/null || true
echo "Listo. Ahora: pytest -m docker tests/docker/test_ticket_a_pr_proxy_tls_docker.py -s"
