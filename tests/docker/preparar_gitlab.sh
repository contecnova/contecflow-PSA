#!/usr/bin/env bash
# Prepara el GitLab CE de pruebas de «Del ticket al PR» (PENDIENTE 45). Guía: tests/docker/README.md.
#
# 1. Espera a que GitLab responda (el primer arranque tarda 3-6 minutos).
# 2. Crea un token personal de root (alcance `api`, caduca en 2 días) con un valor aleatorio.
# 3. Deja la URL y el token en tests/docker/.env.gitlab-pruebas (0600; fuera de git por `.env.*`).
#
# Los tests (`pytest -m docker`) crean con ese token un proyecto nuevo por ejecución y un token de
# PROYECTO (Developer, `api`), que es el que usa contecflow, como en producción.
set -euo pipefail

CONTENEDOR="${GITLAB_PRUEBAS_CONTENEDOR:-contecflow-gitlab-pruebas}"
PUERTO="${GITLAB_PRUEBAS_PUERTO:-8929}"
URL="http://localhost:${PUERTO}"
ESPERA_MAX="${GITLAB_PRUEBAS_ESPERA_S:-900}"
DESTINO="$(cd "$(dirname "$0")" && pwd)/.env.gitlab-pruebas"

echo "Esperando a GitLab en ${URL} (máximo ${ESPERA_MAX} s)..."
inicio=$(date +%s)
until curl -fsS -o /dev/null "${URL}/users/sign_in"; do
  if (( $(date +%s) - inicio > ESPERA_MAX )); then
    echo "GitLab no responde tras ${ESPERA_MAX} s: docker logs ${CONTENEDOR}" >&2
    exit 1
  fi
  sleep 10
done
echo "GitLab responde ($(( $(date +%s) - inicio )) s)."

TOKEN="glpat-$(head -c 24 /dev/urandom | od -An -tx1 | tr -d ' \n' | head -c 32)"
docker exec "${CONTENEDOR}" gitlab-rails runner "
u = User.find_by_username('root')
t = u.personal_access_tokens.create!(scopes: [:api, :write_repository], name: 'contecflow-pruebas', expires_at: 2.days.from_now)
t.set_token('${TOKEN}')
t.save!
" >/dev/null

umask 077
printf 'GITLAB_PRUEBAS_URL=%s\nGITLAB_PRUEBAS_TOKEN=%s\n' "${URL}" "${TOKEN}" > "${DESTINO}"
echo "Listo: ${DESTINO}"
echo "Ahora: pytest -m docker tests/docker/test_ticket_a_pr_gitlab_docker.py"
