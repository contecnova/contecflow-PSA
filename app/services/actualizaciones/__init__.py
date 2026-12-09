"""Sistema de actualizaciones de la plataforma (PENDIENTE 53, especificación en docs/DECISIONES.md §4).

Piezas (las marcadas con * solo usan la biblioteca estándar, más `cryptography` si está: las importa también
`scripts/actualizar.py`, que corre en el anfitrión de Docker sin las dependencias de la aplicación):

- `versiones`*: formato, orden y política N-1 (nunca se salta una versión mayor).
- `firma`*: firma SSH (formato SSHSIG de `ssh-keygen -Y sign`) del manifiesto contra los firmantes permitidos.
- `origen`*: versiones publicadas (GitHub Releases o una carpeta con el formato de `scripts/release.py`).
- `ejecutor`*: descarga, verificación, copia previa, instalación, migraciones, reinicio, salud y vuelta atrás,
  con un diario de pasos que la aplicación lleva a la cadena de auditoría.
- `servicio`: solicitudes (proponer, aprobar con SoD, rechazar) guardadas como sucesos de la cadena HMAC de la
  plataforma (`audit_logs` sin empresa), aviso y estado para la pantalla.

Documentado en docs/DESPLIEGUE.md («Actualizaciones desde Configuración») y docs/BPM.md.
"""
