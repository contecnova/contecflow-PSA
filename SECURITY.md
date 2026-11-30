# Política de seguridad de contecflow

Vale para el SaaS y para la versión instalada en casa del cliente. Proceso interno completo:
[docs/seguridad/ciclo_de_desarrollo_seguro.md](docs/seguridad/ciclo_de_desarrollo_seguro.md) (§6, gestión de
vulnerabilidades y avisos; IEC 62443-4-1 DM y SUM, ISO/IEC 27001 A.8.8, NIS2 art. 21.2.e).

## Cómo notificar una vulnerabilidad

- Escribe al buzón de seguridad de contecnova que figura en tu contrato o en la página de soporte, con el asunto
  «Vulnerabilidad contecflow». No abras una incidencia pública.
- Incluye: versión (etiqueta `vX.Y.Z` o «SaaS» y fecha), pasos para reproducirla, impacto y, si la tienes, una
  prueba de concepto. No accedas a datos de otros clientes ni degrades el servicio para demostrarla.
- Cifrado: si lo necesitas, pide la clave pública del buzón en la misma dirección.

## Qué hacemos y en qué plazos

| Paso | Plazo |
|---|---|
| Acuse de recibo | 3 días laborables |
| Evaluación (gravedad CVSS y versiones afectadas) | 10 días laborables |
| Corrección de una crítica o alta | lo antes posible; objetivo 30 días |
| Corrección de una media o baja | en la siguiente versión planificada |
| Aviso a clientes | al publicar la versión corregida (antes si hay explotación activa) |

Cada notificación se registra como incidencia y, si afecta al producto, como defecto de seguridad con su CAPA.
Se reconoce a quien la notificó si lo desea.

## Cómo avisamos a los clientes

1. **En la plataforma:** el superadministrador manda un aviso de seguridad a los administradores de todas las
   empresas (`POST /api/v1/certificaciones/contecflow/avisos-seguridad`, queda en la auditoría).
2. **Por escrito:** el aviso se añade a [docs/seguridad/avisos_de_seguridad.md](docs/seguridad/avisos_de_seguridad.md)
   con gravedad, versiones afectadas y versión corregida.
3. **Instalado en cliente:** la versión corregida se entrega con su manifiesto, SHA-256, SBOM y etiqueta firmada
   (`setup.bat release verificar vX.Y.Z` / `./setup.sh release verificar vX.Y.Z`).

## Versiones con soporte

La última versión publicada y la anterior reciben correcciones de seguridad. El SaaS siempre corre la última.
