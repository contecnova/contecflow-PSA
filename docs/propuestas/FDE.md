# Contecflow para FDE (forward deployed engineers)

**Fecha:** 13-12-2026. **Encargo del usuario:** «quiero que todos mis desarrolladores se transformen en FDE… que la
herramienta también esté adaptada a su trabajo como FDE; mira qué falta y qué sobra». Decidido: hacerlo ya.
Seguimiento: fila **75** de [`PENDIENTE.md`](../auditoria/PENDIENTE.md).

## 0. Qué es un FDE y qué cambia

Un FDE trabaja dentro del cliente: despliega y adapta el producto en su entorno, conecta sus datos, construye
integraciones y prototipos, demuestra el valor conseguido y devuelve al producto lo que aprende en campo.

Contecflow ya tiene casi todas las piezas (proyectos, sprints, UAT, portal, Git, ticket→PR, integraciones, service
desk, guardias, cuaderno, wiki, lecciones, horas, gastos, rentabilidad, competencias). Lo que falta es el **eje de la
cuenta desplegada**: hoy todo se ve por proyecto o por departamento.

## 1. Piezas nuevas

Reglas del repo para todas: `organization_id` y RLS, rastro en `audit_logs` (los historiales van a la cadena, no a
tablas sueltas), textos es/en/zh, nunca identificadores en pantalla (código y nombre), nada fijo en el código (pesos y
umbrales en ajustes o `app/core/umbrales.py`), kit de componentes y `.ui-rejilla-campos`, migración con `downgrade`
probada ida y vuelta. Migraciones reservadas: **313** en adelante.

### 1.1 Perfil FDE y escritorio «Mis cuentas» (`/fde`)
- **Capacidad `fde.trabajo`**, más un rol de ejemplo «FDE» con un menú reducido (ver §2). El perfil se apoya en el
  sistema de permisos y menú que ya existe: no se crea uno paralelo.
- **Asignación FDE ↔ cliente:** `fde_asignaciones` (usuario, cliente, papel `lider|fde|apoyo`, desde/hasta).
- **Escritorio:** una tarjeta por cuenta, con:
  - salud (§1.3) y valor entregado (§1.4);
  - despliegues y su estado (§1.2);
  - UAT pendiente;
  - incidencias abiertas y SLA en riesgo;
  - siguiente hito;
  - horas del mes;
  - peticiones de campo abiertas (§1.5).

  Cada dato enlaza a su pantalla de siempre.

### 1.2 Ficha de despliegue por cliente
- **`cliente_despliegues`:** cliente, código, nombre y `entorno` (`dev|pre|pro|otro`).
  - `alojamiento`: `nube_propia|nube_cliente|local`.
  - Región, versión desplegada, URL pública (sin secretos), estado (`activo|degradado|caido|retirado`) y FDE
    responsable.
  - `configuracion`: JSON de ajustes no secretos.
  - Credenciales: solo una referencia a PAM (`app/.../pam`), nunca el secreto.
  - Documento de arquitectura (enlace al gestor documental) y `runbook`, en markdown o como artículo de KB.
- **Historial de despliegues:** sale de `GitDeployment` cuando está enlazado (repositorio → despliegue). Si no, se
  registra en la cadena de auditoría (`audit_log`) con la versión anterior y la nueva. No hay tabla de historial.
- **Integraciones del cliente:** la ficha enlaza las conexiones existentes del hub de integraciones; no se duplican.

### 1.3 Salud de la cuenta
- **Servicio de cálculo, sin tabla.** La salud se calcula combinando:
  - uso, que sale de la actividad;
  - incidencias abiertas, ponderadas por prioridad;
  - cumplimiento de SLA;
  - NPS/CSAT;
  - avance de UAT;
  - valor entregado (§1.4);
  - hitos vencidos;
  - riesgos abiertos.
- **Pesos y umbrales:** en ajustes y umbrales (semáforo verde, ámbar o rojo).
- **Tendencia:** foto mensual en la cadena o en la tabla de métricas que ya exista. Antes de crear tabla, medir si
  `health_composite` sirve.
- **Alerta:** cuando una cuenta pasa a rojo, salta una alerta al FDE líder y a su responsable, con el sistema de
  alertas que ya existe.

### 1.4 Valor entregado
- **`valor_resultados`:** cliente, proyecto (opcional), indicador, unidad, valor de partida, objetivo, fecha
  comprometida, estado, responsable del cliente y evidencia (documento).
- **`valor_mediciones`:** resultado, fecha, valor y fuente (`manual|bi|integracion`).
- **Indicadores de la cuenta:** tiempo hasta el primer valor, % de objetivos cumplidos y ROI estimado (ahorro frente a
  coste del proyecto, sacado de rentabilidad). Todos aparecen en el portal del cliente si el FDE lo publica.

### 1.5 Del campo al producto
- **Reutiliza `FeatureRequest`** (portal) y añade:
  - origen `campo` cuando la crea un FDE;
  - agrupación de peticiones equivalentes en una «necesidad»: `necesidades_de_producto`, con N:M a peticiones;
  - peso calculado: nº de clientes, ingresos de esos clientes, urgencia;
  - enlace a la épica o al roadmap cuando se acepta.
- **Parches por cliente:** marca en tarea/PR de «hecho solo para este cliente», para medir la deuda de *fork*.

### 1.6 Catálogo de piezas reutilizables
- **`activos_reutilizables`:** código, nombre, tipo (`conector|script|transformacion|plantilla_despliegue|prompt|
  cuadro_bi|otro`), descripción, repositorio o ruta, versión, autor y estado (`borrador|validado|obsoleto`).
- **Uso por cliente:** N:M `activo_usos` (cliente o despliegue, versión usada).
- **Búsqueda:** por buscador y por Nexus (conocimiento).

### 1.7 Incorporación de los datos del cliente
- **`incorporacion_fuentes`:** cliente, fuente o sistema, responsable del cliente, y en cada fase su fecha y quién:
  `acceso_pedido`, `acceso_concedido`, `conectada`, `calidad_revisada` (con resultado y notas), `mapeo_hecho` y
  `validada_por` (firma del cliente).
- **Avance:** es el % de fases hechas por fuente y por cliente. Se ve en el escritorio y en la ficha.

### 1.8 Agenda de campo
- **`estancias_en_cliente`:** usuario, cliente, desde/hasta, modalidad (`in_situ|remoto`), ubicación y notas.
- **Vínculos:** enlaza los gastos de viaje (`expenses`) y, si aplica, las ausencias.
- **Vista:** calendario de dónde está cada FDE, por cliente y por persona, reutilizando el calendario que ya existe.

### 1.9 Carrera FDE
- **Competencias FDE en `skills`:** producto, datos, integraciones, despliegue, trato con cliente y descubrimiento de
  negocio.
- **Ruta formativa en Training:** con cursos de ejemplo.
- **Evaluación:** plantilla de evaluación de desempeño FDE.

Son datos de configuración más la demo: no hacen falta tablas nuevas.

## 2. Qué se esconde para el perfil FDE (no se borra)

Fuera del menú del rol FDE:
- Contabilidad, cierres de periodo, presupuestos, tipos de cambio e intercompañía.
- GRC de fondo: matriz, SoD y certificaciones.
- ALM de licencias y equipos, proveedores, subcontratas, CMDB de detalle, ABAC/SCIM y Enterprise.
- Administración de BI: gobierno, versiones, *embed* y tokens.

Siguen accesibles por permiso si el cliente lo necesita.

## 3. Duplicidades

`analytics`/`analytics_extended`/`analitica`/`bi_*`, `documents`/`documentos_gestor`, `jira`/`jira_integration` y
`ausencias`/`absences` ya están medidos en [`DUPLICADOS.md`](DUPLICADOS.md). No se rehacen aquí.

## 4. Demo

La siembra de 10 años (fila 74) incluye FDE:
- asignaciones;
- despliegues en varios entornos, con historial;
- valor con mediciones mensuales;
- necesidades agrupadas;
- activos reutilizados en varios clientes;
- incorporaciones de datos en distintos estados;
- estancias en cliente.

## 5. Documentación

Documento del módulo (este, al acabar pasa a `docs/FDE.md`), CHANGELOG, PENDIENTE 75, `docs/INVENTARIO_GRC_BPM.md`
(procesos nuevos: alta de despliegue, seguimiento de valor, incorporación de datos, del campo al producto) y
`docs/BPM.md`. RGPD: el responsable del cliente es dato personal (retención con el cliente, bloqueo legal); las
credenciales, solo por PAM.
