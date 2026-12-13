"""Portal de valor del cliente, bloques 1-4 (PENDIENTE 76, docs/portal/PORTAL_DE_VALOR.md).

- `comun`: el cliente (empresa) del usuario del portal, permisos del portal, ajustes, códigos y auditoría.
- `portada`: «Lo que hemos conseguido juntos» (valor publicado por el FDE, ROI y tiempo hasta el primer valor).
- `informes`: informe ejecutivo mensual (datos, redacción con la IA del catálogo, PDF con la marca, enlace firmado
  con caducidad, revisión y publicación del FDE, destinatarios y envío programado).
- `aprobaciones`: bandeja de aprobaciones del cliente con el motor común (`approval_engine`, aprobador `cliente`) y
  firma (`esign`, evidencia de firma simple).
- `facturas` y `pasarelas`: facturas del cliente, estado de cobro, previsión por hitos y pago online por pasarela.
- `estado`: página de estado privada (despliegues con semáforo, disponibilidad, incidencias, mantenimientos).
- `proyecto`: proyecto en vivo (roadmap, presupuesto consumido frente a previsto, riesgos en lenguaje de negocio).
- `asistente`: asistente sobre los datos de SU cuenta (solo lectura acotada por cliente; abre peticiones con
  confirmación).
- `votos`: votación de peticiones de su empresa, con aviso al salir; alimenta las necesidades de producto del FDE.
- `equipo`: lo que hace el equipo interno (FDE) para el portal: informes, aprobaciones, mantenimientos y lo visible.
"""
