# Clasificación de la información y protección de prototipos

PENDIENTE 54 (09-12-2026), migración 288. Carencia «clasificación de la información y protección de información de
prototipos» del programa «contecflow como proveedor» (controles `clasificacion-informacion` y `etiquetado-informacion`;
ISO 27001 A.5.12/A.5.13, TISAX 1.3.1 y 8.x de protección de prototipos).

## 1. Sobre D6, sin duplicarlo

La clasificación D6 del gestor documental (`app/services/documentos/comun.CLASIFICACIONES`: **publico < interno <
confidencial < restringido**, decisión del usuario 30-11-2026) sigue siendo la jerarquía que decide los efectos. Cada
empresa tiene encima un **catálogo de niveles** (`niveles_de_clasificacion`):

- Los **cuatro de D6 están siempre**. La empresa puede darles nombre propio, descripción, color, marcarlos como no
  exportables o de prototipo; no cambian de base ni se apagan. «Restablecer» borra su personalización.
- La empresa puede **añadir niveles propios** (clave en minúsculas, 2-20) con su **base D6** (p. ej. `prototipo` sobre
  `restringido`). Un nivel propio se borra solo si ningún proyecto ni ticket lo usa (409 `clasificacion_nivel_en_uso`).
- Sin filas, el catálogo es D6 tal cual. Un objeto sin nivel cuenta como `DOCUMENTOS_CLASIFICACION_POR_DEFECTO`.

## 2. Dónde se aplica

| Objeto | Nivel | Base efectiva | Marca |
|---|---|---|---|
| Documento | el de D6 de siempre (propio, carpeta, tipo, empresa) | D6 | la del gestor documental; nombre, color y prototipo del catálogo para su nivel D6 |
| Proyecto | `projects.clasificacion` | la de su nivel | cabecera del proyecto (`SelectorDeClasificacion`) |
| Ticket | `sd_tickets.clasificacion` | la más alta de la suya y la de su proyecto | cabecera del ticket (solo operadores; el portal no la ve) |

Asignar: `PUT /api/v1/clasificacion/proyectos/{codigo}` y `/tickets/{numero}` con `clasificacion.asignar` (dirección,
PM y jefes de equipo), solo sobre lo que la persona ve (mismo acotado que sus listados). Auditoría `CLASSIFY` con el
nivel anterior, el nuevo y la base efectiva.

## 3. Efectos

- **Exportación** (`GET /analytics/exports/projects-csv`): no salen los proyectos de un nivel `exportable=False` ni los
  de base por encima de `CLASIFICACION_MAX_EXPORTACION` («confidencial» por defecto); cada fila lleva la columna
  «Clasificación» (nombre del nivel en el idioma de quien descarga) y la exportación queda en la auditoría (`EXPORT`
  con filas y `excluidas_por_clasificacion`). Los tickets no tienen exportación propia.
- **IA externa:** la regla única de D6 (`conocimiento.proveedores.para_clasificacion`): por encima del tope
  (`CONOCIMIENTO_MAX_CLASIF_EXTERNA`), solo un proveedor de IA local; si no lo hay, 409 `clasificacion_impide_ia`.
  Aplicada a la respuesta sugerida por IA del ticket (`/sd/tickets/{id}/ai-suggest`) con la base efectiva del ticket.
- **Prototipo (TISAX):** cada lectura del detalle de un proyecto o ticket de nivel prototipo (propio o del proyecto
  del ticket) deja `READ_PROTOTYPE` en la cadena de auditoría con el nivel. En documentos, la protección es la de
  `restringido` (sin accesos implícitos, marca de agua) y sus descargas ya se auditan.

## 4. API y pantallas

| Ruta | Capacidad |
|---|---|
| `GET /clasificacion/niveles` | cualquier persona de la empresa (para pintar marca y selector) |
| `GET /clasificacion/niveles/admin` (con uso), `PUT/DELETE /clasificacion/niveles/{clave}` | `clasificacion.administrar` (admin) |
| `PUT /clasificacion/proyectos/{codigo}`, `PUT /clasificacion/tickets/{numero}` | `clasificacion.asignar` |

Pantallas (kit): Configuración › Seguridad › **Clasificación de la información** (`ClasificacionSection.tsx`), marca
`MarcaDeClasificacion` en el kit (`components/ui`) y `SelectorDeClasificacion` en las cabeceras de proyecto y ticket.
Textos es/en/zh; nunca la clave sola en pantalla (nombre del nivel o el de D6 traducido).

## 5. GRC

- **Auditoría:** `CREATE`, `UPDATE`, `DELETE` en `niveles_de_clasificacion`; `CLASSIFY` en `projects`/`sd_tickets`;
  `READ_PROTOTYPE`; `EXPORT` de proyectos con las filas excluidas.
- **RGPD:** sin datos personales nuevos (el nivel es un atributo del proyecto o ticket).
- **Privilegios:** `clasificacion.administrar` (admin), `clasificacion.asignar` (admin, PM, jefe de equipo).
- **BPM:** proceso `information_classification` (docs/BPM.md §17).

## 6. Límites

- La marca de los listados (proyectos, tickets) no se pinta aún: está en el detalle de cada ficha.
- Otras exportaciones (BI, informes) siguen con sus propias máscaras RGPD; la regla de clasificación se aplica a la
  exportación de proyectos, que es la que lleva el nivel. Añadir otra es llamar a `clasificacion.exportable`.
