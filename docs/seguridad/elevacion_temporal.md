# Elevación temporal de privilegios (JIT)

PENDIENTE 54 (09-12-2026), migración 288. Carencia «PAM: elevación temporal» del programa «contecflow como proveedor»
(`app/data/certificaciones/contecflow_proveedor.yaml`, control `accesos-privilegiados`; ISO 27001 A.8.2, TISAX 4.2.1,
IEC 62443-3-3 SR 1.3/2.1, SOX ITGC de accesos privilegiados).

## 1. Qué resuelve

Nadie necesita tener de forma permanente una capacidad que solo usa a veces. Con la elevación temporal una persona
pide **capacidades concretas del catálogo** (`app/core/capacidades.py`) que su rol no le da, con **motivo** y
**minutos**; **otra persona** con `pam.aprobar` la aprueba; la ventana **caduca sola**; y **todo lo que se lee y se hace**
con esas capacidades queda en la cadena de auditoría HMAC de la empresa con el código de la elevación.

## 2. Reglas

| Regla | Dónde |
|---|---|
| Solo capacidades de empresa que la persona no tiene; nunca las de plataforma (`NADIE`, solo superadmin) ni las de la propia elevación (`pam.*`) | `pam.elevables` |
| Lista cerrada opcional por empresa (`PAM_CAPACIDADES_ELEVABLES`, CSV) | ajuste en vivo, grupo `certificacion` |
| Motivo obligatorio (`PAM_MOTIVO_MIN_CARACTERES`), minutos 1..`PAM_MINUTOS_MAX` (defecto `PAM_MINUTOS_POR_DEFECTO`) | `pam.pedir` |
| Una petición pendiente por persona a la vez (409 `pam_ya_pendiente`) | `pam.pedir` |
| Aprueba otra persona con `pam.aprobar` **por su rol** (una elevación nunca da `pam.aprobar`); quien pide no aprueba (409 `pam_sod_misma_persona`) | `pam.decidir` |
| La ventana empieza al aprobar y dura los minutos pedidos; fuera de ella la elevación **no cuenta nunca** (se comprueba en cada uso, no depende de la tarea) | `pam._activas_de` |
| Petición sin decidir: caduca a las `PAM_SOLICITUD_CADUCA_HORAS` | `pam.caducar` |
| La persona puede cancelar su petición o dar por terminada su elevación; un aprobador la revoca | `pam.terminar` |
| `PAM_ELEVACION_ACTIVA=false` apaga las peticiones nuevas (409 `pam_desactivada`) | `pam.pedir` |

## 3. Cómo entra en las guardas

- `RequiereCapacidad` (`app/core/deps.py`): si el rol no da la capacidad, mira las elevaciones activas de la persona
  (`pam.elevacion_para`). Si alguna la da, deja pasar y registra el uso; si no, 403 `capacidad_requerida`.
- `capacidades.tiene()` cuenta también las elevadas (para los servicios que comprueban dentro).
- `capacidades.capacidades_de()` sigue siendo **solo el rol** (lo usan la recertificación y la SoD: una elevación
  no es un privilegio permanente). La pantalla recibe `capacidades_efectivas()` (rol + elevadas ahora) en `/auth/me`
  y `/auth/capacidades`, así que menús y botones se abren mientras dura la elevación.
- Caché corta en la sesión de la petición (30 s o hasta la caducidad más próxima): una consulta por petición como
  mucho, y solo cuando el rol no basta.

## 4. Rastro (auditoría)

| Acción | Cuándo | Datos |
|---|---|---|
| `REQUEST` | pedir | capacidades, minutos, motivo |
| `APPROVE` / `REJECT` | decidir | estado, caducidad, comentario, solicitante, capacidades |
| `CANCEL` / `REVOKE` | terminar | estado anterior y nuevo, motivo |
| `EXPIRE` | caducar (tarea `pam-caducar` cada 5 min, o al listar/decidir) | estado anterior, usos |
| `ELEVATED_ACCESS` | **cada petición atendida** con una capacidad elevada (lecturas incluidas) | `elevation` (código), capacidad, método, ruta sin consulta, IP, navegador |

`ELEVATED_ACCESS` se escribe en una **sesión aparte que se confirma en el acto** (queda aunque la petición falle o se
deshaga), una vez por capacidad y petición, y suma `usos`. Además, `audit_log` añade `elevation` a los metadatos de
**todo** lo que se audite en esa petición, así que el cambio hecho con la elevación lleva su código.

## 5. API y pantalla

`/api/v1/pam/elevaciones` (GET con `pam.pedir`: las mías, o todas si apruebo, y lo que puedo pedir con código y
descripción), `POST` (pedir), `POST /{codigo}/aprobar|rechazar` (`pam.aprobar`), `POST /{codigo}/terminar`
(`pam.pedir`; el servicio decide si es cancelar, terminar o revocar). Siempre por código (ELV-0001), nunca por id.

Pantalla: Configuración › Seguridad › **Elevación temporal** (`ElevacionesSection.tsx`, kit: `GrupoDeOpciones`,
`Tabla`, `StatusBadge`, `Aviso`). Avisos en la aplicación a quien puede aprobar (`pam.aviso.pedida`, es/en/zh). Las
capacidades se muestran por su código y la descripción del catálogo (la misma que la pantalla de roles; hoy solo en
castellano en el catálogo del backend).

## 6. GRC

- **Auditoría:** las seis acciones de §4 en la cadena HMAC de la empresa; se exportan al SIEM como el resto.
- **SoD:** quien pide no aprueba; `pam.aprobar` no se puede elevar; la recertificación revisa solo privilegios del rol.
- **RGPD:** la fila guarda la persona (id), el motivo y quién decide: dato laboral necesario para la rendición de
  cuentas (art. 6.1.f). Retención: la de la tabla como registro de control de accesos; la evidencia que cuenta es la
  cadena de auditoría (retención y bloqueo legal del registro de auditoría). Copia y supresión: las filas se borran
  en cascada con la persona; el rastro queda en la cadena (seudonimizado por la supresión RGPD de la auditoría).
- **Privilegios:** `pam.pedir` (internos), `pam.aprobar` (admin).
- **BPM:** proceso `pam_elevacion` (pedir → aprobar con SoD → ventana → caducar), ver docs/BPM.md.

## 7. Límites

- La ventana se cuenta con el reloj del servidor; un usuario con sesión abierta pierde la capacidad en la siguiente
  petición tras caducar (no se cierra su sesión).
- Las capacidades que no pasan por `requiere_capacidad` sino por roles fijos (`require_admin`…) no se elevan: la
  elevación es sobre el catálogo de capacidades.
