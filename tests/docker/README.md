# Emuladores para probar integraciones sin credenciales (PENDIENTE 47)

Decisión del usuario: [DECISIONES §8](../../docs/DECISIONES.md). La tabla de qué se prueba y cómo está en
[INTEGRACIONES_SIN_CREDENCIALES.md](../../docs/integraciones/INTEGRACIONES_SIN_CREDENCIALES.md).

## Levantar y probar

```bash
docker compose -f tests/docker/docker-compose.yml up -d            # alertmanager, greenmail, openssh, k3s
docker compose -f tests/docker/docker-compose.yml --profile stt up -d whisper   # opcional: STT (descarga el modelo)
.venv/bin/python -m pytest -m docker tests/docker -p no:cacheprovider
.venv/bin/python -m pytest -m red_publica -p no:cacheprovider     # BCE, NVD, OSV, EPSS, KEV (internet, sin clave)
docker compose -f tests/docker/docker-compose.yml down -v
```

- Cada test se **salta** (no falla) si su emulador no escucha, así que la suite normal no necesita Docker.
- Los puertos escuchan solo en `127.0.0.1`. Son 19093 (Alertmanager), 13993/13025 (GreenMail IMAPS/SMTP), 12222 (SSH),
  16443 (k3s) y 18000 (Whisper).
- Las imágenes van fijadas por versión y se bajan de `mirror.gcr.io`, el espejo de Docker Hub. Si tu Docker Hub no tiene
  límite, puedes quitar el prefijo.
- Las credenciales del compose son solo de prueba (`clave-de-prueba`). No hay ningún secreto real.
- El test de Alertmanager levanta un receptor en el puerto 18099 del equipo. El contenedor llega a él por
  `host.docker.internal` (`host-gateway`).
- `tests/docker/salida/` (por ejemplo, el kubeconfig de k3s) no va a git.
