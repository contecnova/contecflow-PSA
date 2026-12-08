# IP de las consultas de los auditores externos por enlace (01-12-2026, migración 260)

Decisión del cierre de la ronda (docs/auditoria/PENDIENTE.md): qué pasa con la IP de cada consulta que hace
un auditor externo por enlace (módulo de Auditorías, `aud_accesos`, y de Certificaciones, `cert_accesos`) desde
que la migración `243_bitacoras_restantes_en_cadena` (D-15) llevó esas consultas a la auditoría común encadenada.

## 1. El problema medido

- Hasta la 243 cada consulta era una fila de `aud_accesos_registro` o `cert_accesos_registro`: tenían su
  retención por tipo y bloqueo legal, y la supresión RGPD del auditor vaciaba la IP.
- Desde la 243 cada consulta es una entrada de `audit_logs` (`EXTERNAL_READ` en `auditorias`, `AUDITOR_READ` en
  `certificaciones`) con la IP en la columna `ip_address` (o en `metadata.ip` por el camino de los portales).
- `ip_address` entra en la huella HMAC de la cadena (`app/db/cadena_auditoria.py`, `CAMPOS`) y `audit_logs` es de
  solo añadir (triggers; fuera de la retención; solo se borra en la purga de la baja de una empresa). Resultado:
  la IP se guardaba **sin plazo** y la supresión del auditor **ya no podía borrarla**. Era una regresión de
  minimización y limitación del plazo (RGPD art. 5.1.c y 5.1.e) respecto a antes de la 243.

## 2. Opciones y elección

| Opción | Por qué sí / por qué no |
|---|---|
| Reescribir la IP en la cadena (vaciarla o seudonimizarla) | **No**: cambia lo sellado, la verificación marca `hash_mismatch` y la cadena deja de valer como evidencia (ISO 27001 A.8.15, A.5.33). |
| Sacar `ip_address` de la huella | **No**: debilita la cadena para todas las entradas y no arregla las ya selladas. |
| Solo documentar la base legal y conservarla para siempre | **No basta**: hay base legal para el registro de accesos, pero no para un plazo indefinido de un dato que no hace falta en claro para probar qué se consultó. |
| **IP en una tabla aparte, referenciada desde la cadena** | **Sí** (la elegida): la cadena sella una referencia y una huella con clave; la IP en claro tiene su propio plazo, su supresión y su bloqueo legal. |

## 3. Cómo funciona (código)

- Tabla `ip_de_accesos_externos` (modelo `app/models/ip_de_accesos_externos.py`, migración
  `260_ip_de_accesos_externos`, aditiva): empresa (NOT NULL, RLS), `origen` (`auditorias`/`certificaciones`),
  `acceso_id`, `externo` (`auditor:<id>`, `cliente:<cliente>:<persona>`, `proveedor:<id>`), `ip`, fecha.
- Servicio `app/services/ip_de_accesos_externos.py`:
  - `registrar` guarda la IP y devuelve `ip_ref` (id de la fila) e `ip_huella` = HMAC-SHA256(`ip_ref|ip`) con una
    clave del llavero de auditoría `AUDIT_CHAIN_KEYS` (`contecflow/ip-de-accesos-externos/v2`, desde el 06-12-2026;
    antes derivada de `SECRET_KEY` con `…/v1`, que sigue verificando junto a las de `SECRET_KEY_PREVIOUS`). La entrada de la cadena lleva esos dos valores en `metadata` y
    `ip_address` vacío. Sin la clave, la huella no revela la IP ni enlaza dos consultas (lleva la referencia).
  - `ips_de` da la IP de cada entrada a quien puede verla (registro del acceso, copia RGPD) solo si la fila sigue
    y casa con la huella sellada (`integra`): una IP cambiada a mano en la tabla no se da por buena.
  - `suprimir` (supresión RGPD) y `purgar_vencidas` (retención) borran, salvo bloqueo legal.
- Escriben así: `auditorias/externos.auditar_externo` (toda acción del externo; `apuntar` para cada consulta) y
  `certificaciones/externos.apuntar`. Leen así: `auditorias/externos.registro` y
  `certificaciones/externos.consultas_del_acceso`.

## 4. GRC

- **Base legal** de guardar la IP: interés legítimo y obligación de seguridad del responsable (RGPD art. 6.1.f y
  art. 32: detectar e investigar accesos indebidos a datos de la empresa por un tercero con enlace) y rendición
  de cuentas (art. 5.2). Lo que se audita (quién, qué, cuándo) sigue en la cadena con la base de la auditoría
  (obligación legal y defensa de reclamaciones, art. 6.1.c y 17.3.b/e).
- **Plazo**: `EXTERNAL_ACCESS_IP_RETENTION_DAYS`, por defecto **365 días** desde la consulta (ISO 27001 A.8.15:
  registros de acceso conservados el tiempo necesario para investigar incidentes; un año es la práctica
  habitual), entre 30 y 3650, por empresa (Config. dinámica › `audit`). La borra la pasada diaria de retención
  (`app.worker.aplicar_retencion` → `retencion.pasada_diaria`).
- **Supresión** (art. 17): al suprimir al auditor (`certificaciones/rgpd._suprimir`, desde su ficha o desde una
  solicitud RGPD) y al suprimir las claves de externo de una persona (`auditorias/externos.suprimir_rgpd`).
- **Copia** (art. 15/20): la copia RGPD del externo lleva sus IP (`audit_external_access_ips`) y la del auditor de
  Certificaciones, sus consultas con IP.
- **Bloqueo legal**: tipo `ip_de_accesos_externos` (`app/db/bloqueo_legal.py`), por fila (`id`), por acceso
  (`acceso_id`) o por externo (`externo`); lo bloqueado no lo borran ni la retención ni la supresión. Registrado
  en `RETENCIONES` (`purgar_vencidas`).
- **Baja de empresa**: la tabla cae con la empresa (clave ajena en cascada).
- **Privilegios**: ve la IP quien ya veía el registro del acceso (`auditorias.administrar` o `certificaciones.auditar`;
  SoD sin cambios); nadie la ve desde la cadena.

### Entradas anteriores a la 260

Las consultas registradas entre la 243 y la 260 conservan la IP dentro de la cadena: no se pueden reescribir sin
romperla. Se tratan como el resto de `audit_logs` (evidencia de solo añadir; art. 6.1.c/f y 17.3.b/e) y se borran
con la baja de la empresa. `ips_de` las sigue enseñando. Si una persona pide la supresión, la respuesta debe decir
que esas entradas se conservan como registro de auditoría con esa base legal.

## 5. Ficha para el registro de actividades de tratamiento (art. 30)

El repositorio no tiene un registro de actividades de tratamiento propio (lo lleva cada empresa cliente como
responsable); esta es la ficha que contecflow, como encargado, le da para esta actividad:

| Campo | Valor |
|---|---|
| Actividad | Registro de accesos de auditores externos por enlace (Auditorías y Certificaciones) |
| Finalidad | Seguridad de la información y rendición de cuentas: saber quién consultó qué y desde dónde |
| Base legal | Art. 6.1.f y 32 (IP); art. 6.1.c (registro de auditoría) |
| Interesados | Auditores externos, consultores y cuentas de los portales de clientes y proveedores que usan un enlace |
| Datos | Clave del externo (seudónimo tras la supresión), qué consultó, cuándo, IP |
| Plazo | IP: `EXTERNAL_ACCESS_IP_RETENTION_DAYS` (365 días por defecto). Qué y cuándo: mientras exista la empresa (cadena de auditoría) |
| Destinatarios | Administración de la empresa con el permiso de auditorías o certificaciones |
| Transferencias | Ninguna |
| Medidas | RLS por empresa, cadena HMAC encadenada, IP fuera de la cadena con huella, bloqueo legal, supresión |

## 6. Pruebas

`tests/test_ip_de_accesos_externos.py`: la cadena lleva referencia y huella y no la IP; el registro enseña la IP;
la supresión la borra sin romper la cadena y respeta el bloqueo legal; la retención borra las vencidas y respeta
el bloqueo; una IP cambiada no se da por buena; el tipo se puede bloquear y tiene etiqueta es/en/zh; la migración
260 es la única cabeza, autónoma y aditiva.
