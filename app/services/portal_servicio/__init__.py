"""Portal de servicio, bloques 5-7 (PENDIENTE 76; docs/portal/PORTAL_SERVICIO.md y docs/portal/FORMACION_DEL_PORTAL.md).

- `comun`: ajustes, papeles del portal (administrador, usuario clave, responsable de formación), avisos, ficheros por
  `s3_service` con URL firmada y PDF sencillo con la marca.
- Bloque 6, centro de alertas: `alertas`, `alertas_destinos`, `alertas_fuentes` (CVE/NVD y CERT, solo borradores).
- Bloque 7, formación del portal: `formacion`, `formacion_asignar`, `formacion_avance`, `formacion_informe`.
- Bloque 5: `peticiones` (autoservicio), `agenda` (reuniones y reservas), `documentacion` (documentación viva),
  `integraciones` (Teams/Slack/webhook, API y exportación), `cumplimiento`, `apariencia` (primer acceso, PWA,
  comparativa, marca y modo demostración).
- `rgpd` (copia y supresión) y `tareas` (trabajo de cada hora).
"""
