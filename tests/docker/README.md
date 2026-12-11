# Emuladores para probar integraciones sin credenciales (PENDIENTE 47)

Decisión del usuario: [DECISIONES §8](../../docs/DECISIONES.md). La tabla de qué se prueba y cómo está en
[INTEGRACIONES_SIN_CREDENCIALES.md](../../docs/integraciones/INTEGRACIONES_SIN_CREDENCIALES.md).

## Levantar y probar

```bash
docker compose -f tests/docker/docker-compose.yml up -d            # alertmanager, greenmail, openssh, k3s
docker compose -f tests/docker/docker-compose.yml --profile stt up -d whisper   # opcional: STT whisper.cpp (baja el modelo tiny, 75 MB)
.venv/bin/python -m pytest -m docker tests/docker -p no:cacheprovider
.venv/bin/python -m pytest -m red_publica -p no:cacheprovider     # BCE, NVD, OSV, EPSS, KEV (internet, sin clave)
docker compose -f tests/docker/docker-compose.yml down -v
```

- Cada test se **salta** (no falla) si su emulador no escucha, así que la suite normal no necesita Docker.
- Los puertos escuchan solo en `127.0.0.1`. Son 19093 (Alertmanager), 13993/13025 (GreenMail IMAPS/SMTP), 12222 (SSH),
  16443 (k3s), 18989 (vcsim) y 18000 (Whisper).
- Las imágenes van fijadas por versión y se bajan de `mirror.gcr.io`, el espejo de Docker Hub. Si tu Docker Hub no tiene
  límite, puedes quitar el prefijo.
- Las credenciales del compose son solo de prueba (`clave-de-prueba`). No hay ningún secreto real.
- El test de Alertmanager levanta un receptor en el puerto 18099 del equipo. El contenedor llega a él por
  `host.docker.internal` (`host-gateway`).
- `tests/docker/salida/` (el kubeconfig de k3s, el modelo de Whisper) no va a git (`.gitignore`).
- vSphere (`test_vsphere_vcsim_docker.py`): vcsim, el simulador de vCenter de govmomi, con usuario `contecflow`.
  El test del certificado levanta un segundo vcsim con una CA y un certificado generados en el momento y lo borra.
- STT (`test_stt_whisper_docker.py`): whisper.cpp `whisper-server` con `--inference-path /v1/audio/transcriptions`.
  El test de `whisper-cli` lo ejecuta con `docker run` sobre la misma imagen, con la carpeta temporal compartida.
  Si tu red no llega a `ghcr.io`, cualquier imagen de whisper.cpp con `build/bin/whisper-server` sirve:
  `WHISPER_CPP_IMAGE=mirror.gcr.io/mukesh20120/whisper-tiny:1.0.1` (la usada el 09-12; trae el modelo tiny con el
  SHA1 oficial `bd577a113a864445d4c299885e0cb97d4ba92b5f`, compruébalo con `sha1sum tests/docker/salida/whisper/ggml-tiny.bin`).

## GitLab CE: «Del ticket al PR» con GitLab (PENDIENTE 45)

Va en un compose aparte (`docker-compose.gitlab.yml`) porque pesa: ~1,5 GB de imagen, ~4 GB de RAM y 3-6 minutos
el primer arranque. Puerto 8929, solo en `127.0.0.1`. Detalle: [TICKET_A_PR.md §13](../../docs/integraciones/TICKET_A_PR.md).

```bash
docker compose -f tests/docker/docker-compose.gitlab.yml up -d
tests/docker/preparar_gitlab.sh        # espera a GitLab y crea un token de root de 2 días en tests/docker/.env.gitlab-pruebas
.venv/bin/python -m pytest -m docker tests/docker/test_ticket_a_pr_gitlab_docker.py -s -p no:cacheprovider
docker compose -f tests/docker/docker-compose.gitlab.yml down -v && rm -f tests/docker/.env.gitlab-pruebas
```

- Cada ejecución crea un proyecto nuevo con «Pipelines must succeed» y un **token de proyecto** (Developer, `api`),
  el mismo tipo que usa contecflow, y lo borra al terminar. El token de root (`.env.gitlab-pruebas`, 0600) no va a git
  (`.env.*`).
- Qué comprueba: el cliente GitLab contra la API real (rama, archivo, commit con `start_sha` y `execute_filemode`, MR en
  borrador, estado `contecflow/cab`, CI, nota, quitar el borrador, estado del MR, prueba con token de proyecto); que el
  borrador y el estado pendiente **bloquean el merge** y que con `success` sin borrador se fusiona; y un repositorio
  grande generado y empujado (2 000 ficheros + 24 MB de binarios con historia): archivo frente a clonado parcial.
- La instancia es local, así que el test la declara host interno permitido (`OUTBOUND_PRIVATE_HOSTS_ALLOWED`), como
  haría el operador con un GitLab autoalojado en su red.
- Variables opcionales: `GITLAB_CE_IMAGE`, `GITLAB_PRUEBAS_PUERTO`, `GITLAB_PRUEBAS_CONTENEDOR`,
  `GITLAB_PRUEBAS_ESPERA_S`; `GITLAB_PRUEBAS_URL` y `GITLAB_PRUEBAS_TOKEN` en el entorno mandan sobre el fichero.
- Migración 300 en PostgreSQL: con un `postgres:16` cualquiera,
  `PRUEBAS_POSTGRES_URL=postgresql://… pytest -m docker tests/test_ticket_a_pr_gitlab.py -k migracion_300`.

Resultado del 09-12-2026 (entorno del agente, GitLab CE 17.11.7): 2/2; merge rechazado con borrador y estado
pendiente, permitido con `success` sin borrador; archivo 24,1 MB en ~1 s; clonado parcial con rutas `src` 0,54 MB
en 0,55 s (45 veces menos).

## Prueba de recuperación ante desastres (PENDIENTE 54)

No usa el compose: `tests/docker/test_recuperacion_dr_docker.py` crea su propio PostgreSQL (`pgvector/pgvector:pg16`)
y volúmenes `contecflow-dr-<hex>` y los borra al acabar. Necesita las dependencias de la app (`.venv`) y la imagen
`alpine`. Con el límite de Docker Hub: `docker pull mirror.gcr.io/pgvector/pgvector:pg16` y `docker tag` al nombre de
arriba (igual con `alpine`).

```bash
python -m pytest tests/docker/test_recuperacion_dr_docker.py -q -s   # ~1 min; imprime el acta
```

Medido el 09-12-2026: 2/2, apto, RTO 0,163 min (585 tablas, 2 ficheros, cadena de 25 filas sin roturas).
Detalle: [docs/seguridad/plan_de_dr.md](../../docs/seguridad/plan_de_dr.md).

## Pruebas de intrusión (PENDIENTE 54)

`tests/docker/test_intrusion_docker.py`: `nuclei -validate` de `scripts/intrusion/nuclei/` y control positivo contra
un servidor vulnerable de pega. Necesita la imagen `projectdiscovery/nuclei:v3.4.10` (con el límite de Docker Hub:
`docker pull mirror.gcr.io/projectdiscovery/nuclei:v3.4.10` y `docker tag`). Contra una instalación:
`./setup.sh pruebas-intrusion <url>` ([docs/seguridad/pruebas_de_intrusion.md](../../docs/seguridad/pruebas_de_intrusion.md)).

## Proxy con inspección TLS: «Del ticket al PR» de punta a punta (PENDIENTE 44)

Necesita el GitLab CE de arriba preparado. Detalle: [TICKET_A_PR.md §14](../../docs/integraciones/TICKET_A_PR.md).

```bash
tests/docker/preparar_proxy_tls.sh     # PKI de pruebas, doble del motor, mitmproxy + «internet» + modelo, GitLab unido
.venv/bin/python -m pytest -m docker tests/docker/test_ticket_a_pr_proxy_tls_docker.py -s -p no:cacheprovider
docker network disconnect contecflow-pruebas-internet contecflow-gitlab-pruebas   # si GitLab sigue arriba
docker compose -f tests/docker/docker-compose.proxy-tls.yml down -v && rm -rf tests/docker/salida/proxy_tls
```

- `preparar_proxy_tls.sh` une el GitLab a la red `contecflow-pruebas-internet`; sin el `disconnect`, el `down -v`
  del proxy no puede borrarla y queda colgada (medido el 11-12-2026).

- `mitmproxy` (127.0.0.1:18080, `PROXY_TLS_PUERTO`) es el proxy corporativo: abre el TLS y lo firma con su CA
  («corporativa»). El «internet» (`borde`, nginx) sirve `git.prueba.test` (GitLab) y `api.modelo.prueba.test` (modelo
  de pruebas) con una CA «pública» de pruebas, en una red a la que solo llega mitmproxy.
- `salida/proxy_tls/confianza-con-proxy.pem` = raíces del sistema + CA corporativa: es el PEM completo que se pone en
  `TICKET_PR_EXTRA_CA_FILE` (agente) y `SSL_CERT_FILE` (servidor). Todo caduca en 3 días; nada va a git.
- **El paso de IA usa dobles** (no hay credenciales): el modelo (`proxy_tls/modelo`, compatible con OpenAI, clave
  `MODELO_CLAVE`) y la CLI de OpenCode (`proxy_tls/motor`, imagen `MOTOR_DOBLE_IMAGE`). Lo demás es el camino real.
- Resultado del 09-12-2026: 3/3 en 31,5 s (sin CA en el servidor → `ticket_pr_tls_no_confiable` con el host; sin CA
  en el agente → el mismo código con `agente`; con la CA → MR en GitLab y mitmproxy vio las llamadas descifradas).

## Anfitrión dedicado y aislado para los agentes (PENDIENTE 46)

Detalle: [TICKET_A_PR.md §15](../../docs/integraciones/TICKET_A_PR.md) y [DESPLIEGUE.md §J](../../docs/DESPLIEGUE.md).

```bash
docker compose -f tests/docker/docker-compose.agentes.yml up -d
.venv/bin/python -m pytest -m docker tests/docker/test_anfitrion_agentes_docker.py -s -p no:cacheprovider
docker compose -f tests/docker/docker-compose.agentes.yml down -v
```

- Misma topología que `deploy/docker-compose.agentes.yml` sin construir la aplicación: postgres y redis en la red
  «app», el demonio dedicado (`docker:27.5.1-dind`, TLS mutuo, 127.0.0.1:12376 `AGENTES_PRUEBAS_PUERTO`) en sus redes,
  un proxy «corporativo» (IP fija 172.31.246.10) y un servidor con `permitido.prueba.test` y `prohibido.prueba.test`.
- El test hace de worker: copia el certificado de cliente del demonio y le carga las imágenes fijadas (no comparte
  imágenes con tu Docker).
- Resultado del 09-12-2026: 4/4 en 12,5 s (lo medido dentro del agente, en TICKET_A_PR.md §15).

## Resultado del 11-12-2026 (PENDIENTE 62, Linux, Docker 29.9.3, 4 CPU, 16 GB)

Venv con `pip install --require-hashes -r requirements.lock` (+ `requirements-release.txt` para ruff). Ningún test
saltado por falta de emulador:

| Fichero | Resultado |
|---|---|
| `test_alertmanager_docker.py` | 1/1 |
| `test_imap_greenmail_docker.py` | 2/2 |
| `test_ssh_openssh_docker.py` | 3/3 |
| `test_k8s_k3s_docker.py` | 3/3 |
| `test_vsphere_vcsim_docker.py` | 4/4 |
| `test_stt_whisper_docker.py` | 7/7 (imagen del espejo: `ghcr.io` bloqueado por el proxy del entorno) |
| `test_recuperacion_dr_docker.py` | 2/2, APTO, RTO 0,144 min (590 tablas, cadena de 25 filas sin roturas) |
| `test_intrusion_docker.py` | 2/2 |
| compose principal + DR + intrusión | **24/24 en 54 s** |
| `test_ticket_a_pr_gitlab_docker.py` | 2/2 (GitLab responde en 130 s) |
| `test_ticket_a_pr_proxy_tls_docker.py` | 3/3, sale el MR !1 por mitmproxy |
| `test_anfitrion_agentes_docker.py` | 4/4 |
| los tres de «del ticket al PR» juntos | **9/9 en 39,6 s** |

- Arreglado: la limpieza del sandbox dejaba 2 volúmenes anónimos de squid por ejecución (`rm -f -v`;
  [TICKET_A_PR.md §16](../../docs/integraciones/TICKET_A_PR.md)).
- `pytest -m red_publica tests` con los compose arriba: 0 saltados por emulador (los 3 ficheros de Docker solo
  aparecían ahí como salto de módulo; arriba se recogen y sus tests son `docker`). Los 4 de APIs públicas (BCE, NVD,
  OSV, EPSS) se saltan en este entorno porque su proxy de red rechaza esos hosts (403); en Windows el 11-12 pasan.
- Al acabar: 0 contenedores, 0 volúmenes, sin redes de pruebas; `.env.gitlab-pruebas` y `salida/proxy_tls` borrados.
- `test_alertmanager_docker.py` reescribe `muestras/alertmanager_webhook.json` en cada pasada (nombre y fecha de la
  alerta): no subir ese cambio si no cambia la forma.
