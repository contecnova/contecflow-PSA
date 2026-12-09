# Doble del motor OpenCode para la prueba del proxy con inspección TLS (PENDIENTE 44). Solo pruebas.
ARG BASE=mirror.gcr.io/library/python:3.12-alpine
FROM ${BASE}
COPY opencode_doble.py /opt/doble/opencode_doble.py
USER 1000:1000
ENTRYPOINT ["python", "-I", "/opt/doble/opencode_doble.py"]
