# 99 · Registro de una pasada

Copiar esta plantilla a un fichero fuera del repositorio (o a un ticket) por cada pasada. El documento del UAT no
guarda resultados: los casos son la referencia; los resultados son de cada pasada.

## Datos de la pasada

| Campo | Valor |
|---|---|
| Fecha | |
| Versión (`CHANGELOG.md` / commit) | |
| Entorno | demo Docker / preproducción / … |
| Responsable | |
| Navegadores y dispositivos | |
| Pasada automática (`python scripts/e2e.py`) | flujos OK/total · casos UAT comprobados · enlace al informe |

## Resumen por área

| Área | Casos | OK | KO | No aplica | Tickets abiertos |
|---|---|---|---|---|---|
| PRE · Preparación | | | | | |
| ROL · Roles y accesos | | | | | |
| SEG · Seguridad | | | | | |
| TRV · Transversales | | | | | |
| ENT · Entrada y cuenta | | | | | |
| MIT · Mi trabajo | | | | | |
| PRY · Proyectos | | | | | |
| EQU · Equipo y personas | | | | | |
| CLI · Clientes y finanzas | | | | | |
| SOP · Soporte e ITSM | | | | | |
| BI · Analítica | | | | | |
| AUD · Auditorías y cumplimiento | | | | | |
| IA · IA y automatización | | | | | |
| CFG · Configuración | | | | | |
| POR · Portales externos | | | | | |
| PLA · Plataforma | | | | | |
| API · Integraciones y API | | | | | |
| FON · Trabajos de fondo | | | | | |

## KO de la pasada

| Caso | Qué pasó | Captura / hora | Ticket |
|---|---|---|---|
| | | | |

## Criterio de aceptación

La versión se acepta si: ningún KO en ROL ni SEG, ningún KO bloqueante en el resto, la pasada automática en verde y
cada KO restante con su ticket y fecha de solución.

Firma de aceptación: ______________________ Fecha: __________
