"""Cada guarda de rol DENIEGA de verdad. No basta con que esté escrita.

`test_guardas_de_rol.py` comprueba que toda ruta de escritura lleva guarda o
una exención con motivo. Eso es una propiedad **sintáctica**: mira el código
fuente. No dice nada sobre si el 403 llega.

Este test lo dice. Para cada uno de los 979 pares (método, ruta) con guarda,
lanza la petición con un token de un rol que esa guarda tiene que rechazar, y
exige un 403.

## Por qué hace falta, si la guarda es una línea

Porque una guarda puede estar puesta y no correr. Ya ha pasado en este
repositorio, dos veces y de formas distintas: el middleware ABAC que nunca se
ejecutaba (hallazgo 1) y `enforce_abac`, que es fail-open y no comprueba nada
sin políticas activas (§3.octovicies). Escribir el nombre de la dependencia no
demuestra que el 403 salga; sólo demuestra que alguien lo escribió.

Y hay una forma muy concreta de romperlo sin darse cuenta: colgar la guarda de
un parámetro que FastAPI no resuelve —mal anotado, o después de `**kwargs`—
deja la firma con buena pinta y la puerta abierta.

## El rol con el que se sondea cada guarda

Se elige, para cada una, un rol que TIENE que quedar fuera:

| guarda | se sondea con | por qué |
|---|---|---|
| `require_admin`, `_or_pm`, `_or_hr`, `any_manager` | empleado | ninguno de esos conjuntos incluye a `employee` |
| `require_internal_user` | subcontratado | es el único rol que excluye |
| `require_superadmin` | admin de tenant | `admin` NO es superadmin: ver el docstring de `require_superadmin` |
| `requiere_capacidad("x")` | el primer rol base sin `x` (empleado, subcontratado, admin) | lo calcula `rol_de_sondeo` desde `CAPACIDADES` (19-11-2026) |

## Por qué se puede mandar el cuerpo vacío

Porque en FastAPI las dependencias se resuelven **antes** de validar el cuerpo,
y una que lanza `HTTPException` corta ahí. Comprobado sobre `POST /clients`,
que tiene cuerpo obligatorio: con `{}` responde 403, no 422. Si algún día eso
cambiara, este test empezaría a ver 422 y fallaría — que es lo correcto,
porque entonces la guarda ya no sería lo primero.
"""
from __future__ import annotations

import re


from tests.test_abac_coverage import _api_routes, _source
from tests.test_guardas_de_rol import _desenvolver, capacidad_de_constante

ESCRITURA = {"POST", "PUT", "PATCH", "DELETE"}

#: Qué rol se usa para sondear cada guarda, y qué token lo trae.
SONDA = {
    "require_superadmin": "admin",
    "require_admin": "empleado",
    "require_admin_or_pm": "empleado",
    "require_admin_or_hr": "empleado",
    "require_any_manager": "empleado",
    "require_internal_user": "subcontratado",
}

GUARDA = re.compile(r"\b(require_(?:admin_or_pm|admin_or_hr|any_manager|internal_user"
                    r"|superadmin|admin))\b"
                    r"|\brequiere_capacidad\(\s*[\"']([\w.]+)[\"']\s*\)"
                    # Cierre 01-12-2026 (3r): `requiere_capacidad(CONSTANTE)`, que se
                    # resuelve con los globales del módulo del endpoint.
                    r"|\brequiere_capacidad\(\s*([A-Za-z_]\w*)\s*\)"
                    # 10-12-2026 (PENDIENTE 62): `Depends(_LECTOR)` con `_LECTOR = requiere_capacidad("x")` en el
                    # módulo (14 escrituras de /documents que no se sondeaban); cuenta solo si resuelve a una
                    # instancia de `RequiereCapacidad`.
                    r"|\bDepends\(\s*(?!require_|requiere_)([A-Za-z_]\w*)\s*\)")

#: Guardas por capacidad (19-11-2026): `requiere_capacidad("x")` se anota como
#: `capacidad:x` y se sondea con un rol base que NO tiene `x` en
#: `app.core.capacidades.CAPACIDADES` (empleado si no la tiene; si no,
#: subcontratado; si no, admin; y admin para las de nadie, solo superadmin).
CAPACIDAD = "capacidad:"
_TOKEN_DE_ROL = (("employee", "empleado"), ("subcontractor", "subcontratado"), ("admin", "admin"))


def _guarda(m: re.Match, *funciones) -> str | None:
    """La guarda del acierto `m`; None si es una constante que no resuelve."""
    if m.group(1):
        return m.group(1)
    if m.group(2):
        return CAPACIDAD + m.group(2)
    if m.group(4):
        from app.core.deps import RequiereCapacidad
        for fn in funciones:
            valor = getattr(fn, "__globals__", {}).get(m.group(4))
            if isinstance(valor, RequiereCapacidad):
                return CAPACIDAD + valor.capacidad
        return None
    capacidad = capacidad_de_constante(m.group(3), *funciones)
    return CAPACIDAD + capacidad if capacidad else None


def rol_de_sondeo(guarda: str):
    """El token con el que se sondea `guarda` (None si no hay rol que quede fuera)."""
    if not guarda.startswith(CAPACIDAD):
        return SONDA.get(guarda)
    from app.core.capacidades import CAPACIDADES
    roles = CAPACIDADES[guarda[len(CAPACIDAD):]].roles
    if not roles:
        return "admin"
    return next((token for rol, token in _TOKEN_DE_ROL if rol not in roles), None)

#: Valor con el que se rellena cualquier parámetro de ruta.
#:
#: No tiene que existir: la guarda corre antes de que nadie lo busque, así que
#: un 404 aquí significaría que el orden es el contrario al que se cree.
RELLENO = "11111111-1111-1111-1111-111111111111"


def _rutas_guardadas():
    """Las rutas de escritura con guarda, con la guarda más restrictiva de cada una."""
    salida = []
    vistas: set[tuple] = set()
    for _route, path, methods, _dep, endpoint in _api_routes():
        escritoras = methods & ESCRITURA
        if not escritoras:
            continue
        real = _desenvolver(endpoint)
        fuente = _source(endpoint) + _source(real)
        # Una firma puede llevar varias; se sondea la primera, que es la que
        # FastAPI resuelve antes. 23-11-2026 (M9): la primera que deja a algún rol
        # fuera; una capacidad de TODOS los roles (`*.trabajar`, antes
        # `require_worker`) no se sondea, como no se sondeaba `require_worker`:
        # ningún rol de usuario queda fuera de ella.
        guardas = (_guarda(m, real, endpoint) for m in GUARDA.finditer(fuente))
        guarda = next((g for g in guardas if g is not None and rol_de_sondeo(g) is not None), None)
        if guarda is None:
            continue
        for metodo in sorted(escritoras):
            clave = (metodo, path)
            if clave in vistas:
                continue
            vistas.add(clave)
            salida.append((metodo, path, guarda))
    return sorted(salida)


RUTAS = _rutas_guardadas()

#: Pares (método, ruta) con guarda. **Exacto**, no un mínimo.
#:
#: Son 993 y no las 929 de `test_guardas_de_rol.py` porque ahí se cuentan
#: FUNCIONES —`main.py` monta los routers en v1 y en v2, así que la misma
#: función aparece con dos paths— y aquí se sondea cada par, que es lo que un
#: cliente puede llamar de verdad.
#:
#: El número va clavado a propósito. Con un `>=` holgado, comentar una guarda
#: hace que su ruta **desaparezca** de la lista en vez de fallar: el bucle pasa
#: en verde porque ya no la mira. Es el modo de fallo silencioso de este
#: fichero, y se cierra exigiendo el número exacto.
# 985 desde 2026-11-03: salen las 13 de la CMDB y los activos duplicados
# (/cmdb/items|relations|categories y /sd/assets, migraciones 110 y 111) y
# entran 5 con guarda (/sd/cmdb borrar CI y relacion, clases de CI, y
# /alm/assets/{aid}/refresh-ticket). Medido con el diff de RUTAS.
# 984 desde 2026-11-03 (tarde): sale POST /cmdb/agent-dashboard/{id}/snapshot;
# el panel de agente se calcula sobre los tickets y la «foto» ya no se usa.
# 986: entran POST y DELETE /reports/templates (admin o PM, como la pantalla).
# 989 desde 2026-11-04: entran las escrituras del motor BPMN —arrancar
# (/bpmn-processes/{id}/instances) y cancelar (admin o PM), y completar un paso
# (usuario interno)—.
# 983 desde 2026-11-04 (tarde): salen 6 duplicados con guarda de
# /portal/conversations/conversations/team/... (un segundo montaje del router de
# conversaciones con el prefijo repetido); las 6 de /portal/conversations/team
# siguen.
# 989 desde 2026-11-05: entran la baja, la exportacion y «entrar como» de
# empresas (superadmin) y, en el Hub de IA, probar/descubrir sin guardar y las
# rutas por funcion (admin).
# 1164 desde 2026-11-16 (+78 neto). Medido con el diff de los decoradores de
# escritura de app/api contra 214698cd (ultimo verde, 1086) cruzado con RUTAS:
#   entran 94 con guarda:
#   · licencias y hardware (1b80248f), 45: /alm actas (regenerar, anular,
#     adjunto) 3, activos (ciclo de vida, adjunto) 2, asignaciones (terminar,
#     devolver) 2, facturas (crear, editar, borrar, conciliar, gasto, aceptar,
#     adjunto) 7, picos de licencia 1, renovaciones 1; /alm/integracion bajas
#     (programar, anular) 2, catalogo 3, devoluciones (recibir, perdida) 2,
#     kits (crear, cambiar, retirar: admin o RRHH) 3, proponer kit 1,
#     reintentar peticion 1, propuestas (confirmar, descartar) 2; /alm/uso
#     ajuste 4, conexiones 3, mapeos 1, no controlado 4, recuperaciones
#     (decidir, liberar, cancelar) 3. Las 6 de bajas, kits y proponer-kit
#     llevaban `RequireRole(...)` sin nombre, que ningun barrido veia ni
#     sondeaba: ahora `require_admin_or_hr` y `require_any_manager` (+ el
#     mismo filtro admin/RRHH/PM dentro);
#   · proyectos (1b80248f), 22: /planning (replanificar, nivelar, foto EVM,
#     vistas crear/editar/borrar) 6, /portfolio-intake (criterios y fases
#     crear/editar, propuestas crear/editar/enviar/decidir/convertir) 9,
#     /projects/{id}/baselines/{id}/make-current 1, PATCH
#     /tasks/dependencies/{id} 1, /templates (crear, desde proyecto, retirar,
#     aplicar, instanciar) 5;
#   · service desk (1b80248f), 17: /sd/autonomous (config, aplicar, descartar,
#     escanear) 4, /sd/channels/conversations (tomar, contestar, cerrar) 3,
#     /sd/cmdb/ci-classes (crear, cambiar, desactivar) 3, DELETE
#     /sd/dashboard/layout 1, /sd/sla-rules 3, ola-targets 1, /sd/lifecycles
#     (guardar, borrar) 2;
#   · traduccion (e2a94c61), 9: glosario (crear, editar, borrar), prueba del
#     proveedor, vista previa de salida, versiones de la KB (generar, editar,
#     revisar, borrar);
#   · POST /gdpr/requests/{id}/reject (admin), de ea8eddd4, que entro sin
#     subir el numero;
#   salen 16 con guarda: el alias "/raci" del router de RACI (11, rev. 173:
#   lo montaba dos veces), POST/PATCH/DELETE /issue-types/task-dependencies (3,
#   rev. 173, migradas a task_dependencies) y POST/DELETE /sd/sla-holidays (2,
#   migracion 174).
# 1148 desde 2026-11-16, tarde (-16). Externos como internos: estas rutas pasan
# de `require_internal_user` a `require_worker` (internos + subcontratado), que
# no se sondea porque ningun rol de usuario queda fuera; el ambito lo acota cada
# servicio o el endpoint. Medido con el diff de RUTAS (1164 -> 1148):
#   · tareas 2: POST /tasks (solo en proyectos donde trabaja: miembro activo o
#     con tareas, `task_service._exigir_alta_en_su_proyecto`) y POST
#     /tasks/{id}/comments (PM, asignado o informador);
#   · service desk 10: POST /sd/tickets (proyecto suyo, sin cliente ni contrato
#     ajenos ni CI, `ticket_creation_service.acotar_alta_del_externo`) y, sobre un ticket de su
#     alcance (`scope_ticket_query`), comments, time-log, escalate,
#     restore-pending, sla/pause, sla/resume, POST y DELETE watch (pausar,
#     reanudar y seguir no acotaban: ahora exigen el ticket en su alcance);
#   · gastos 4: POST /expenses (a su nombre; proyecto suyo y sin contrato si es
#     externo) y justificantes del gasto propio (POST
#     /expenses/{id}/attachments, PATCH y DELETE /expenses/attachments/{id});
#   · POST /activity/mentions/{id}/read (solo la mencion propia).
# 1149 desde 2026-11-17 (+1). En el mismo bloque (ba9ddad9) entro POST
# /enterprise/subcontractors/assignments/{assignment_id}/end (terminar la
# asignacion de un externo: deja de ser miembro del proyecto; require_any_manager)
# sin subir el numero. Medido: RUTAS da 1149 y es la unica ruta de escritura con
# guarda nueva en ese commit (`git show ba9ddad9 -- app/api`; la otra ruta nueva
# de enterprise, GET .../reconciliation, es de lectura y no cuenta).
# 19-11-2026, guardas por capacidad (`requiere_capacidad("x")`, app/core/deps.py):
# el detector GUARDA reconoce la nueva guarda y `rol_de_sondeo` elige un rol base
# sin la capacidad. Se migraron 168 pares de escritura (y sus lecturas) de
# `require_*` a la capacidad del catálogo con EXACTAMENTE los mismos roles; neto
# 0. Medido importando la app (sin pytest) antes y después sobre el mismo árbol:
# mismos pares (método, ruta), mismo rol de sondeo en cada uno (diff de RUTAS por
# par). Ojo: ese árbol ya daba 1246 por trabajo en curso de otros bloques (CMDB de
# software, proveedores...), que tiene que subir aquí quien lo termine.
# 19-11-2026 (cierre de guardas por capacidad): costes (/user-costs, 8 pares de
# escritura), tarifas (/rate-cards, 9), formularios públicos (/forms, 3), portal de
# desarrolladores (/developer, 4), importación (/billing-reports/import, 2), /alm y
# /alm/uso (alm.gestionar 48, alm.conexiones 4) y calendarios SLA (/cmdb/sla-calendars,
# 6) pasan de `require_*` a la capacidad con los mismos roles: neto 0 y mismo rol de
# sondeo (empleado; subcontratado para `alm.consultar`, que solo guarda lecturas).
# Medido importando el módulo (sin pytest): 1298 pares con el trabajo en curso de
# otros bloques; este cierre no cambia el número.
# 1304 desde 2026-11-20 (medido con RUTAS importando la app): +117 de los bloques
# nuevos, todas con `requiere_capacidad`: proveedores (/suppliers, 45), portal del
# proveedor (/supplier-portal, 2), asistente de reuniones (/meeting-assistant, 27) y
# CMDB de software (/cmdb/software, 43); +2 POST /ai/chat (v1 y /ai-chat), que solo
# tenía `get_current_user` y pasa a `require_internal_user` como /ai/texto y la
# valoración; +4 versiones de avisos y catálogo del portal (/translation/portal-content:
# generate, PATCH, review y DELETE), que ya tenían su guarda `editor_de_contenido`
# y ahora llevan también `require_internal_user` en la firma, visible aquí. Los
# webhooks firmados de reuniones (/webhooks/meetings/*) no cuentan: van sin sesión
# (exención en test_guardas_de_rol). Los +6 que faltaban por identificar (1298 - 117 =
# 1181 frente a 1175) son los dos catálogos editables de proveedores que crea la
# fábrica `_rutas_de_catalogo` de app/api/v1/endpoints/settings.py (rev. 189),
# entrados en ea8b064b, `require_admin_or_pm`, solo en v1:
#   POST /settings/supplier-service-types, PATCH y DELETE
#   /settings/supplier-service-types/{item_id}, POST /settings/supplier-billing-units,
#   PATCH y DELETE /settings/supplier-billing-units/{item_id}.
# No salían en el diff de decoradores porque la función de la fábrica no cambia:
# solo se añaden dos llamadas. Medido 20-11-2026: diff estático de los decoradores
# de escritura con guarda entre 144d6487 y ea8b064b (fuera de los cuatro módulos
# nuevos solo cambian POST /ai/chat y las 4 de portal-content) y RUTAS importando
# la app: 1304 = 1175 + 117 + 2 + 4 + 6.
# 1354 desde 2026-11-22 (medido con RUTAS importando la app, por prefijo): +50 de los
# bloques nuevos, = 1304 + 16 + 4 + 15 + 15:
#   · clientes internos (/internal-clients, 16): `interno.gestionar`/`interno.cargos`
#     y `interno.portal` en aprobar y rechazar el exceso de un cargo (antes solo
#     sesión; el servicio exige además ser responsable de la unidad);
#   · portal interno (/internal-portal, 4): `interno.portal`;
#   · flujo de demanda (/demand, 15): `demanda.ver`/`gestionar`/`config`, ahora en
#     literal en cada firma (antes una variable que el detector no veía);
#   · índice de riesgo de la CMDB de software (/cmdb/software/risk, 15).
#   Las rutas `/demand/mine` y de solicitante y las de /portal/demand no cuentan:
#   sin guarda de rol a propósito (exenciones en test_guardas_de_rol).
# 1360 desde 2026-11-23 (auditoría 22-11-2026, ronda de arreglos; diff de firmas): +6 =
#   +4 aprobar y rechazar un paso de escritura de NexusAgent (POST /ai/agent/{exec_id}/steps/
#   {step_id}/approve|reject, require_any_manager; el router de ai_chat está montado dos veces),
#   +1 POST /clients/{client_id}/send-access (require_any_manager), +1 POST /enterprise/webhooks/
#   {hook_id}/reactivate (admin), +1 POST /users/{user_id}/reactivate (`org.administrar`) y
#   -1 POST /cmdb/wiki-export/{page_id} (retirada).
# 1382 desde 2026-11-23, tarde (M9, guardas por capacidad; medido importando la app y con el
# diff por (método, ruta) de los pares de escritura con guarda antes/después, 1360 → 1382):
#   · el codemod `scripts/codemods/guardas_a_capacidades.py` pasa las 1 425 rutas guardadas solo
#     por rol a `requiere_capacidad("<área>.<acción>")` con los mismos roles: neto 0 y el mismo rol
#     de sondeo en cada par (empleado o subcontratado), salvo las de `require_worker`, que pasan
#     a `*.trabajar` (todos los roles) y siguen sin sondearse (`_rutas_guardadas` salta la
#     capacidad que no deja a nadie fuera, como antes saltaba `require_worker`);
#   · +1 POST /bi/predictive/observability/trigger-retrain: su guarda era `_require_admin`, hecha a
#     mano y que este detector no veía; ahora `observabilidad.administrar`;
#   · +21 rutas nuevas de otros bloques del mismo día, todas por capacidad: seguridad de cuentas
#     (/security: política, sesiones, recertificación, cambios pendientes, acciones sobre usuarios;
#     12), cambios estándar del CAB (/sd/standard-changes; 7), token SCIM por empresa
#     (POST /organizations/{org_id}/scim-token, superadmin; 1) y prueba de Salesforce
#     (POST /salesforce-sync/integrations/salesforce/test; 1).
# 1431 desde 2026-11-23 (prueba global, +49 medido con RUTAS): rutas nuevas del día, todas con
# capacidad literal: revisión posterior (/pir, 16), del ticket al PR (/ticket-pr, 10), «Mi cuaderno»
# (/notebook, 4, el resto se acotan al dueño en el servicio), MCP (/mcp, 1), y el resto repartido
# entre seguridad de cuentas (/security, 14 en total), portal (usuarios y contraseñas), BPM y
# conectores; no se han identificado una a una frente a la foto anterior.
# 1438 desde 2026-11-24 (prueba general, +7 medido e identificadas con el diff de rutas frente a
# HEAD): chat del portal completo, lado del equipo en /portal/conversations/team/{id}/ (docs/portal/
# CHAT_DEL_PORTAL.md), todas con capacidad: adjuntos, editar y borrar el propio mensaje, reacción,
# llamar (`clientes.llamar`), entrar y colgar.
# 08-12-2026 (PENDIENTE 33, medido con el test): 1544. Se retiraron 61 rutas de escritura obsoletas; 57 tenían guarda
# sondeable (las otras 4 no: PATCH /bi/gdpr/dsr/{id} de compatibilidad, sin capacidad, y DELETE /ai-chat/ai/conversations
# [/{id}] y POST /ai-modules/portal-ai/chat, de todos los roles). 1544 + 57 = 1601: el 1602 del 07-12 se subió sin pasar el
# test y sobraba 1 (corregido aquí; la ruta de levantar la limitación RGPD sí cuenta).
# 09-12-2026 (PENDIENTE 39, medido con el test): +1, POST /certificaciones/catalogo/texto-oficial/fichero
# (`certificaciones.administrar`): el texto oficial desde un fichero.
# 09-12-2026 (PENDIENTE 40, medido con el test): +2, PUT y DELETE /documents/{doc_id}/favorito (`documentos.ver`);
# las otras 3 rutas nuevas del 40 son de lectura (favoritos y fichas enlazables) y aquí no cuentan.
# 09-12-2026 (PENDIENTE 37, docs/AUDITORIAS.md §17; medido con el test, listadas): +6 = con auditorias.administrar POST
# /auditorias/ambitos, PATCH /auditorias/ambitos/{ambito_id} y POST /auditorias/ambitos/{ambito_id}/qr; con
# auditorias.gestionar POST /auditorias/{auditoria_id}/in-situ; con proveedores.portal POST
# /supplier-portal/autoevaluaciones/{auditoria_id}/sin-conexion/copias y …/copias/{copia_id}/ficheros. Las del portal de
# clientes van con su sesión y las del enlace sin sujeto (exentas en test_guardas_de_rol); las demás nuevas son GET.
# 1544 + 1 (39) + 2 (40) + 6 (37) = 1553.
# 13-12-2026 (PENDIENTE 75, Contecflow para FDE, docs/FDE.md; MEDIDO con RUTAS): +25 = escrituras de
# app/api/v1/endpoints/fde.py (prefijo /fde): con fde.gestionar POST /asignaciones, POST /asignaciones/{asignacion_id}/terminar,
# POST y PATCH /necesidades[/{codigo}], DELETE /necesidades/{codigo}/peticiones/{peticion},
# POST /necesidades/{codigo}/decision y POST /perfil/preparar; con fde.trabajo POST y PATCH /despliegues[/{codigo}],
# POST y PATCH /valor[/{codigo}], POST /valor/{codigo}/mediciones, POST /peticiones, PUT /parches/tareas/{codigo} y
# /parches/prs/{pr_id}, POST y PATCH /activos[/{codigo}], POST y DELETE /activos/{codigo}/usos[/{uso_id}],
# POST y PATCH /incorporacion[/{codigo}], POST /incorporacion/{codigo}/fases, POST, PATCH y DELETE /estancias[/{codigo}]
# (los 14 GET no cuentan). Antes 1604.
# 13-12-2026 (PENDIENTE 77, docs/PRESUPUESTOS_Y_DIVISAS.md; MEDIDO con RUTAS): +1 = POST /currency/cargar-historico
# (divisas.administrar); los GET /currency/estado y /currency/tipos no cuentan. Antes 1629.
# 13-12-2026 (PENDIENTE 76, portal de valor, docs/portal/PORTAL_DE_VALOR.md; MEDIDO con RUTAS): +10 = escrituras de
# app/api/v1/endpoints/portal_valor_equipo.py (prefijo /portal-valor, fde.trabajo): POST /informes, PUT
# /informes/{codigo}/texto, POST /informes/{codigo}/publicar y /retirar, POST /aprobaciones y
# /aprobaciones/{codigo}/retirar, POST /cuentas/{client_id}/mantenimientos, PUT …/mantenimientos/{ventana_id},
# PUT …/riesgos y PUT …/demos (los 5 GET no cuentan). Las rutas /portal/valor del cliente van con la sesión del portal
# (exentas, test_guardas_de_rol). Además +6 medidas el mismo día que no son del 76 (cobros y pagos, PENDIENTE 74:
# POST y DELETE /invoices/{invoice_id}/cobros[/{cobro_id}], POST …/cobros/{cobro_id}/conciliar y POST, DELETE y
# POST …/conciliar de /enterprise/subcontractors/{sub_id}/invoices/{inv_id}/pagos). Antes 1630.
# 13-12-2026 (PENDIENTE 76, bloques 5-7, docs/portal/PORTAL_SERVICIO.md; MEDIDO con RUTAS): +24 = escrituras de
# app/api/v1/endpoints/portal_servicio_equipo.py: con portal.alertas.gestionar POST /portal-alertas, PATCH
# /portal-alertas/{codigo}, POST …/traducir, PUT …/traducciones, POST …/enviar, /publicar, /retirar y /reenviar; con
# portal.alertas.aprobar POST …/decision; con formacion.gestionar POST /formacion-portal/cursos, PATCH
# /cursos/{codigo}, POST /cursos/{codigo}/contenido, /aprobar, /publicar, /version y /retirar, POST y DELETE
# /asignaciones[/{clave}], POST /reglas y /reglas/{clave}/activa; con clientes.gestionar POST
# /portal-autoservicio/peticiones/{codigo}/resolver, /reservas/{clave}/decision, /comentarios/{doc} y /demo/sesion
# (los GET no cuentan). Las de /portal/servicio van con la sesión del portal (exentas, test_guardas_de_rol). Antes 1646.
# 15-12-2026: +1, PATCH /epics/wiki/pages/{id}/task (proyectos.dirigir). Antes 1670.
# 17-12-2026 (PENDIENTE 88, MEDIDO con RUTAS): +31 ediciones y bajas que faltaban: PATCH de bi/alerts/custom-metrics,
# email/templates, certificaciones/evidencias, portal/uat, portal/documents, collaboration/integrations,
# enterprise/subcontractors/assignments y …/timelogs, git/pull-requests, git/deployments, epic-dependencies,
# performance/cycles, projects/…/phases, suppliers/usage, scenarios, templates y formacion-portal/asignaciones; PATCH y
# DELETE de cab/windows, collaboration/webhooks, collaboration/retention y supplier-portal/reports; DELETE de
# bi/governance/field-sensitivity, email/templates, currency/rates y sd/problems/…/link-ticket; PUT sd/kb/corrections y
# POST sd/cmdb/{ci_id}/merge. Las dos de sd/tickets/…/time-logs (sd.trabajar) no cuentan. Antes 1671.
# 18-12-2026 (PENDIENTE 90; MEDIDO con RUTAS): +3 = POST /invoices/{invoice_id}/rectificar (facturacion.gestionar,
# PENDIENTE 85), PATCH /contracts-ai/{contract_id} (ia.gestionar, enlace del análisis con su contrato) y DELETE
# /bookings/recurring/{rec_id} (facturacion.gestionar, pantalla de facturas recurrentes). Las rutas de facturas
# recurrentes pasan de reservas.* a facturacion.gestionar sin cambiar el recuento. Antes 1702.
# 21-12-2026 (PENDIENTE 94): -1 = POST /automations/test-trigger (automatizacion.gestionar), falso endpoint «test
# only» retirado. Antes 1705.
# 21-12-2026 (PENDIENTE 97): +2 = GET y PUT /settings/portal-languages (org.administrar), idiomas del portal
# por empresa. Antes 1704.
# 21-12-2026 (PENDIENTE 96): +2 = POST y DELETE /orgs/{org_id}/branding/logotipo (org.administrar), logotipo de la
# empresa (el GET de la imagen va con sesión y `assert_org_id_is_own`, sin capacidad: no cuenta). Antes 1706.
# 21-12-2026 (PENDIENTE 98): +8 = POST …/import/preview y …/import/confirm de /clients (clientes.gestionar), /users
# (personas.administrar), /projects (proyectos.dirigir) y /sd/cmdb (cmdb.gestionar): importar desde Excel (los GET
# de la plantilla no cuentan). Antes 1708.
# 21-12-2026 (PENDIENTE 99): -2 = fuera POST /billing-reports/import/validate y /import/execute
# (integraciones.importar, la importación CSV antigua). Las nuevas de imputaciones (/imputations/import/preview y
# /confirm: solo sesión, como POST /imputations) y gastos (/expenses/import/*: gastos.trabajar, de todos los roles)
# no se sondean; las de clientes pasan de clientes.gestionar a clientes.dirigir (siguen sondeándose con empleado).
# Medido en la prueba final: 1713, no 1714 (el +2 del 97 contaba el GET de /settings/portal-languages, y aquí
# solo cuentan las escrituras: era +1). Antes 1716.
# 22-12-2026 (PENDIENTE 133): -1 = fuera POST /m365/teams/webhooks/incoming (integraciones.administrar), el falso
# bot de Teams con sesión de usuario; el bot real es /integrations/teams/commands.
RUTAS_ESPERADAS = 1712
# Anterior: 1713
# Anterior: 1714
# Anterior: 1716
# Anterior: 1708
# Anterior: 1705
# Anterior: 1702
# Anterior: 1671
# Anterior: 1646
# Anterior: 1590  # 10-12-2026 (PENDIENTE 62; MEDIDO con RUTAS): +14 = escrituras de /documents con `Depends(_LECTOR)` (`_LECTOR = requiere_capacidad("documentos.ver")` en el módulo) que el detector no veía y no se sondeaban: approve, checkin, checkout, permissions, submit-approval, tags, versions y las demás de documents.py; ninguna se pierde (diff medido viejo/nuevo).
# 09-12-2026 (PENDIENTE 55 [A2]; MEDIDO con RUTAS): +1 = con analitica.gestionar POST /analytics/narrative/refresh
# (regenerar con IA salió del GET). GET /currency/convert pasa a divisas.usar y el estado de rotación a
# integraciones.administrar sin cambiar el recuento (ya tenían guarda). Antes 1589.
# Anterior: 1589
# 09-12-2026 (PENDIENTE 55 [A2]; MEDIDO con RUTAS): +2 = con sd.gestionar POST /sd/predictive/scan (era un GET sin
# capacidad que reescribía las predicciones de todos los tickets) y con finanzas.responsables
# POST /accounting/xero/contacts/import (antes la importación iba en el GET /accounting/xero/contacts). Antes 1587.
# Anterior: 1587
# 09-12-2026 (PENDIENTE 54, cierre de periodos y zonas; MEDIDO con RUTAS): +9 = con cierre.gestionar POST /cierre/periodos y POST /cierre/reaperturas; con cierre.aprobar POST /cierre/reaperturas/{codigo}/aprobar y /rechazar; con cmdb.zonas PUT y DELETE /cmdb/zonas/{codigo}, PUT y DELETE /cmdb/zonas/conductos/{codigo} y PUT /cmdb/zonas/cis/{codigo} (los GET son sonda). Antes 1578.
# Anterior: 1578
# 09-12-2026 (PENDIENTE 47, integraciones sin credenciales; MEDIDO con RUTAS): +1 = con cmdb.administrar POST /sd/cmdb/discovery/providers/{provider_id}/test (prueba de conexión de un proveedor de descubrimiento: Kubernetes y conexiones de escaneo; no guarda nada). Antes 1577.
# Anterior: 1577
# 09-12-2026 (PENDIENTE 54, clasificación; MEDIDO con RUTAS): +4 = con clasificacion.administrar PUT y DELETE /clasificacion/niveles/{clave}; con clasificacion.asignar PUT /clasificacion/proyectos/{codigo} y PUT /clasificacion/tickets/{numero} (GET /clasificacion/niveles va con sesión y GET /niveles/admin es sonda). Antes 1573.
# Anterior: 1573
# 09-12-2026 (PENDIENTE 54, elevación temporal y cifrado; MEDIDO con RUTAS): +8 = con pam.aprobar POST /pam/elevaciones/{codigo}/aprobar y /rechazar; con pam.pedir POST /pam/elevaciones y /pam/elevaciones/{codigo}/terminar; con cifrado.administrar POST /cifrado/claves, /cifrado/claves/comprobar, /cifrado/claves/recifrar y /cifrado/informe (los GET de sonda no cuentan). Antes 1565.
# Anterior: 1565
# 09-12-2026 (PENDIENTE 52; MEDIDO con RUTAS): +4 = con org.administrar PUT /settings/almacen, POST /settings/almacen/probar,
# POST /settings/almacen/migraciones y POST /settings/almacen/migraciones/{codigo}/reanudar (almacenamiento S3 por
# empresa, docs/ALMACENAMIENTO.md; el GET no cuenta). Antes 1561.
# Anterior: 1561
# Anterior: 1559  # 09-12-2026 (PENDIENTE 49; MEDIDO con RUTAS): +2 = POST /pir/{pir_id}/ia/respuestas (pir.ver; el servicio exige poder editar la PIR y la IA de PIR activada) y POST /auditorias/{auditoria_id}/ia/respuestas (auditorias.ejecutar; solo el auditor que la ejecuta): respuestas propuestas por la IA, no guardan nada; antes 1559
# 09-12-2026 (PENDIENTE 59, segunda parte; MEDIDO con RUTAS): sin cambio, 1559: las 22 guardas nuevas son de GET (SOC, ABAC, tarifas, hitos de rentabilidad, rendimiento por agente, voz; los GET no cuentan) y la SoD de las 7 aprobaciones va en el servicio con la misma guarda de firma que tenían.
# Anterior: 1556  # 09-12-2026 (PENDIENTE 53; MEDIDO con RUTAS): +3 = con require_superadmin POST /plataforma/actualizaciones/solicitudes, POST /plataforma/actualizaciones/solicitudes/{codigo}/aprobar y /rechazar (actualizaciones de la instalación; los dos GET no cuentan); antes 1556; 1553  # 09-12-2026 (PENDIENTE 42, segunda parte; MEDIDO con RUTAS): +3 = con integraciones.administrar PUT /integrations/instances/{instance_id}/config, POST /integrations/instances/{instance_id}/test y POST /integrations/instances/{instance_id}/sync (conectores del marketplace con código; GET config y GET records no cuentan); antes 1553; 1602  # 07-12-2026 (PENDIENTE 7, RGPD; identificada comparando decoradores con HEAD): +1 = POST /cab/gdpr/restrictions/{restriction_id}/lift (levantar una limitación del tratamiento, cab.administrar); POST /mis-datos/solicitudes va con get_current_user (no cuenta); antes 1601; 01-12-2026 (cierre, 3r): MEDIDO, 1601 = 1595 + 6 que ya tenían guarda `requiere_capacidad(CONSTANTE)` y el detector no veía; ahora resuelve la constante con los globales del módulo: POST /conocimiento/preguntar y /conocimiento/preguntas/{pregunta_id}/valorar (conocimiento.preguntar), POST /conocimiento/documentos/{doc_id}/reindexar (documentos.ver), POST /conocimiento/reindexar (documentos.administrar), POST /certificaciones/programas/contecflow (certificaciones.gestionar) y POST /certificaciones/contecflow/avisos-seguridad (certificaciones.administrar); antes 1595, 01-12-2026 (prueba general): MEDIDO, 1595 pares; los +N de debajo desde 1497 se contaron leyendo ficheros, sin ejecutar, y quedaban 11 cortos (sin identificar uno a uno); 01-12-2026 (cierre de Auditorías F7, docs/AUDITORIAS.md §16.8): +4 = con evaluaciones.gestionar PUT /performance/cycles/{cycle_id}/formulario (cuestionario entero con el constructor común, solo en borrador) y POST /performance/cycles/{cycle_id}/formulario/traducir; con pir.administrar POST /pir/plantillas/traducir; con portal.formularios POST /forms/traducir (las tres de traducir solo proponen, no guardan); las otras rutas nuevas son GET (GET /alm/acts/checklist y GET /performance/cycles/{cycle_id}/formulario); contadas leyendo el fichero, sin ejecutar: se confirma en la prueba general; antes 1580; 30-11-2026 (Auditorías F7, docs/AUDITORIAS.md §16.4): +4 = app/api/v1/endpoints/auditorias_ia.py (montado en /auditorias): con auditorias.administrar PATCH /auditorias/configuracion/ia; con auditorias.plantillas POST /auditorias/ia/preguntas; con auditorias.gestionar POST /auditorias/{auditoria_id}/ia/resumen y /ia/hallazgos; la otra ruta nueva es GET; los cinco formularios pasados al motor común no cambian rutas (solo cuerpos); contadas leyendo el fichero, sin ejecutar: se confirma en la prueba general; antes 1576; 30-11-2026 (Auditorías F5, docs/AUDITORIAS.md §14): +11 = app/api/v1/endpoints/auditorias_externos.py (montado en /auditorias): con auditorias.administrar POST /auditorias/accesos, POST /auditorias/accesos/{acceso_id}/revocar y PATCH /auditorias/configuracion/externos; con auditorias.gestionar POST /auditorias/autoevaluaciones y POST /auditorias/{auditoria_id}/evaluacion-de-riesgo; y app/api/v1/endpoints/auditorias_portal.py con proveedores.portal en /supplier-portal/autoevaluaciones/{auditoria_id}: POST /empezar, PUT /respuestas, POST /evidencias, DELETE /evidencias/{evidencia_id}, POST /firmas y POST /enviar; las de /portal/autoevaluaciones van con la sesión del portal y las de /auditorias/externo/{token} sin sujeto (exentas en test_guardas_de_rol); contadas leyendo el fichero, sin ejecutar: se confirma en la prueba general; antes 1565; 30-11-2026 (Auditorías F4, docs/AUDITORIAS.md §13): +5 = app/api/v1/endpoints/auditorias_sin_conexion.py (montado en /auditorias): con auditorias.ejecutar POST /auditorias/{auditoria_id}/sin-conexion/copias, POST /auditorias/copias-sin-conexion/{copia_id}/ficheros, /aplicar y /descartar; con auditorias.administrar PATCH /auditorias/configuracion/sin-conexion; las demás rutas nuevas son GET; contadas leyendo el fichero, sin ejecutar: se confirma en la prueba general; antes 1560; 30-11-2026 (Auditorías F3, docs/AUDITORIAS.md §12): +16 = app/api/v1/endpoints/auditorias_planificacion.py (montado en /auditorias): con auditorias.gestionar POST /auditorias/programas, PATCH /auditorias/programas/{programa_id}, POST /auditorias/programas/{programa_id}/estado, POST /auditorias/planes/previsualizar, POST /auditorias/planes, PATCH y DELETE /auditorias/planes/{plan_id}, POST /auditorias/planes/{plan_id}/generar, POST /auditorias/escalados/{escalado_id}/resolver; con auditorias.administrar POST /auditorias/niveles-lpa, PATCH y DELETE /auditorias/niveles-lpa/{nivel_id}, POST /auditorias/reglas-escalado, PATCH y DELETE /auditorias/reglas-escalado/{regla_id}, PATCH /auditorias/configuracion/planificacion; las demás rutas nuevas son GET; contadas leyendo el fichero, sin ejecutar: se confirma en la prueba general; antes 1544; 30-11-2026 (Biblioteca editable de Certificaciones, docs/CERTIFICACIONES.md §3.1.1): +7 = con certificaciones.administrar POST /certificaciones/catalogo/marcos, PATCH y DELETE /certificaciones/catalogo/marcos/{marco_id}, POST /certificaciones/catalogo/controles, POST /certificaciones/catalogo/controles/{control_id}/correspondencias, PATCH y DELETE /certificaciones/catalogo/correspondencias/{correspondencia_id}; contadas leyendo el fichero, sin ejecutar; antes 1537; 30-11-2026 (F5 gestor documental, migración 228, docs/DOCUMENTOS.md §27): +2 = POST y DELETE /documents/{doc_id}/transcripcion (documentos.ver + nivel editor/administrador en el servicio); las 4 rutas nuevas de /portal/conocimiento/* van con la sesión del portal (get_current_client), como el resto del portal; contadas leyendo el fichero, sin ejecutar; antes 1535; 30-11-2026 (Auditorías F2, docs/AUDITORIAS.md §11): +21 = app/api/v1/endpoints/auditorias.py (prefijo /auditorias): con auditorias.gestionar POST /auditorias, PATCH /auditorias/{auditoria_id}, POST /auditorias/{auditoria_id}/revisar, /hallazgos, /cerrar y /anular, PATCH /auditorias/hallazgos/{hallazgo_id}, POST /auditorias/hallazgos/{hallazgo_id}/cerrar, /destino y /acciones, POST /auditorias/acciones/{accion_id}/verificar; con auditorias.ejecutar POST /auditorias/{auditoria_id}/empezar, PUT /auditorias/{auditoria_id}/respuestas, POST /auditorias/{auditoria_id}/evidencias, /firmas y /enviar, DELETE /auditorias/evidencias/{evidencia_id}, POST /auditorias/hallazgos/{hallazgo_id}/corregido, PATCH /auditorias/acciones/{accion_id}, POST /auditorias/acciones/{accion_id}/hecha (se sondean con subcontratado); con auditorias.plantillas POST /auditorias/imagenes; las demás rutas nuevas son GET; contadas leyendo el fichero, sin ejecutar: se confirma en la prueba general; antes 1514; 30-11-2026 (Auditorías F1, motor de formularios, docs/AUDITORIAS.md §10): +17 = app/api/v1/endpoints/formularios.py (prefijo /formularios): con auditorias.plantillas POST /plantillas, PATCH y DELETE /plantillas/{plantilla_id}, POST /plantillas/{plantilla_id}/retirar, /reactivar, /duplicar y /versiones, POST /importar, POST /desde-norma, PUT y DELETE /versiones/{version_id}, POST /versiones/{version_id}/publicar y /traducir, POST /bancos, PUT y DELETE /bancos/{banco_id}; con auditorias.ver POST /versiones/{version_id}/evaluar (vista previa, no guarda; se sondea con subcontratado); las demás rutas nuevas son GET; contadas leyendo el fichero, sin ejecutar: se confirma en la prueba general; antes 1497; 30-11-2026 (flujos en el BPM, migración 227, docs/BPM.md §12): +1 = POST /bpmn-processes/flujos/sincronizar (bpm.gestionar); la otra ruta nueva es GET; contada leyendo el fichero, sin ejecutar; antes 1496; 30-11-2026 (F4 gestor documental, migración 226, docs/DOCUMENTOS.md §26): +1 = POST /conocimiento/preguntas/{pregunta_id}/valorar (conocimiento.preguntar); las demás rutas nuevas de F4 son GET; contada leyendo el fichero, sin ejecutar; antes 1495; 30-11-2026 (F2 gestor documental, migración 224, docs/DOCUMENTOS.md §16): +3 = POST /conocimiento/preguntar (conocimiento.preguntar), POST /conocimiento/documentos/{doc_id}/reindexar (documentos.ver) y POST /conocimiento/reindexar (documentos.administrar); contadas leyendo el fichero, sin ejecutar: se confirma en la prueba general; antes 1492; 30-11-2026 (F1 gestor documental, migración 222, docs/DOCUMENTOS.md §10): +24 = escrituras de app/api/v1/endpoints/documentos_gestor.py con documentos.ver/gestionar/administrar: carpetas (POST, PATCH, mover, papelera, restaurar, POST y DELETE permisos), tipos (POST, PATCH, DELETE), papelera (purgar, vaciar) y por documento (papelera, restaurar, mover, PUT clasificacion, PUT metadatos, POST y DELETE enlaces, versiones enviar/decidir/retirar, revisado, disposicion); contadas leyendo el fichero, sin ejecutar: se confirma en la prueba general; antes 1468; 30-11-2026 (F0 gestor documental): -15 = fuera las 15 rutas de /api/v1/conectores/* (conector con el gestor documental externo, retirado; contadas del fichero borrado, sin medir: se confirma en la prueba general); antes 1483; 30-11-2026 (superadmin con empresa elegida, rev. 220): +2 = POST y DELETE /plataforma/acceso-empresa (require_superadmin; sin medir: se confirma en la prueba general); antes 1481; 29-11-2026 (F4 motor analítico): -10 = fuera DELETE /analytics/ask/conversations y /ask/conversations/{id}, POST /analytics/ask/examples y DELETE /ask/examples/{id} (analitica.usar/gestionar), POST /analytics/olap/refresh (superadmin), POST /bi/query-builder/queries, /preview y /queries/{id}/execute y DELETE /queries/{id} (bi.usar), POST /bi/intelligence/query-builder/preview y /templates y DELETE /templates/{id} (bi.usar/gestionar); entran POST /analitica/metricas/{clave}/proyectar y /anomalias (analitica.metricas); POST /analytics/ask sigue (alias, ahora analitica.preguntar). Contado leyendo `_rutas_guardadas` sin ejecutar: se confirma en la prueba general; antes 1491; 29-11-2026 (cierres multitenant, rev. 217): +7 = POST /identidad-externa/teams/codigo, DELETE /identidad-externa/teams/mios/{id} y /teams/vinculos/{id}, POST /identidad-externa/identificadores/{espacio}/verificar y /confirmar, POST /identidad-externa/identificadores/dominio_portal/comprobar, DELETE /portal/share-links/{id} (sin medir: se confirma en la prueba general); antes 1484; 29-11-2026 (F2 motor analítico): +7 = POST /analitica/preguntar y /preguntar/stream, POST y DELETE /analitica/conversaciones, POST /analitica/preguntas/{id}/valorar y /ejemplo, POST /analitica/metricas/{clave}/explicar (sin medir: se confirma en la prueba general, igual que las 16 de escritura de F1); antes 1477; 29-11-2026 (F0 motor analítico): -11 = fuera las 11 rutas del conector externo de analítica (retirado); antes 1488; 24-11-2026 (tarde): +50 = Certificaciones (rutas de /api/v1/certificaciones con certificaciones.ver/gestionar/auditar/administrar) y chat en vivo del operador (/sd/channels/conversations/{id}/…: adjuntos, editar, borrar, reacciones, llamadas); antes 1438; antes 1431; antes 1382; antes 1360; antes 1354; antes 1304; antes 1175, medido 19-11-2026 con RUTAS: +6 catálogos editables por empresa (POST, PATCH y DELETE de /settings/client-industries y /settings/expense-categories, require_admin_or_pm); antes 1169  # medido 18-11-2026 con RUTAS: 1169. Entraron +2 contactos de cliente (POST /clients/{cid}/contacts/{id}/primary y .../portal-access, require_any_manager) y +6 horas extra (PUT /overtime/config, POST/PUT/DELETE /overtime/budgets, POST /overtime/regularize y /overtime/{id}/settle, require_admin_or_hr); el neto medido es +4, así que salieron 4 pares con guarda que no se han identificado uno a uno; antes: 1165  # +1 (canales en tiempo real, rev. 179, medido 17-11-2026 con RUTAS: 1165): POST /sd/channels/conversations/{conv_id}/attachments (enviar un documento del ticket por WhatsApp o el hilo de Slack, require_internal_user + conversacion de la empresa); entro en 079589b3 sin subir el numero. POST /sd/channels/slack/events no cuenta: webhook sin sesion, firmado (exencion en test_guardas_de_rol). GET /sd/channels/tickets/{id}/conversations es de lectura; +10 (turnos y ausencias por horas, rev. 180, medido): jornadas (crear, editar, borrar), asignaciones de jornada (crear, editar, borrar), ficha laboral (PUT), ajustes de saldo (crear, borrar) y recalcular la bolsa de horas, todas require_admin_or_hr; +5 (bloque C 17-11-2026, medido con RUTAS): versiones de avisos y catalogo del portal (POST generate, PATCH, POST review y DELETE /translation/portal-content/{tipo}/{id}[/{idioma}]; editor o revisor en el servicio) y PATCH /sd/announcements/{id} (admin); +1 (terminar asignacion de externo, arriba); -16 (externos como internos, arriba); +20 (ausencias #25, rev. 167, medido): tipos de ausencia y de documento (crear, editar, borrar: admin o RRHH), acceso especial a datos de salud (conceder, retirar: admin), turnos (crear, editar, borrar: admin o RRHH), rotaciones (crear, editar, borrar) y cambios del cuadrante (PUT /absences/roster), dar plaza (responsables), cargar ejemplo (admin), pedir y dispensar documento, ampliar (usuario interno + responsable/RRHH/admin en el servicio); +18 (motor de politicas #26, medido con el diff de RUTAS): 16 en /policies (crear, guardar, borrar o retirar, publicar, nueva version, activar, validar, simular; anadir, editar y quitar regla; crear, editar y borrar tabla, guardar filas, importar) y 2 del disenador grafico de aprobaciones (PUT /approvals/workflows/{id}/diagram y POST .../diagram/check), todas require_admin; +1 (contratos 2026-11): PATCH /epics/wiki/pages/{id}/visibility (admin o PM); +3: PUT y DELETE /integrations-hub/jira/config y POST /integrations-hub/jira/sync (require_admin), entraron en 4aad8fde (hub de Jira a jira_config, revision 161) sin subir el numero; identificadas con git archive de cd383a6c (1044), e7cbeecf (1044) y 4aad8fde (1047) y el diff de RUTAS; ABAC por el prefijo /api/v1/integrations-hub, y las tres por current_user.organization_id (el sync filtra ya sus tareas por organizacion, segunda auditoria 2026-11 #10); -3 neto (segunda auditoria 2026-11): fuera rutas de codigo muerto con guarda (sd capacity_planning 1, sd_reports 3 y rutas sueltas) y entra POST /jira/webhook-secret (admin); -3: fuera el motor antiguo de ingresos (crear regla, calcular periodo, auto-cálculo; un solo motor, el ASC 606); +8: seguir presupuestos (cerrar y reabrir mes, explicar desviación, reprevisión, pedido y su estado, pedir y decidir traspaso); +10: presupuestos a fondo (escenario, comparar; crear, editar y borrar plantilla; abrir y editar campaña) y áreas (crear, editar y borrar, admin o hr); -1: fuera POST /bi/governance/audit/access (escribir eventos de auditoría a mano; ahora los registra el sistema al leer datos de BI); +2: POST /ai/texto del editor en línea (usuario interno; el router de ai_chat está montado dos veces); +1: crear plan de capacidad pasa a require_any_manager (planificaba a cualquiera); -1: fuera las notas internas aparte (/sd/tickets/{id}/internal-comments; las de verdad son comentarios con is_public=False); -2: fuera POST /ai/chat/stream (get_current_user y require_internal_user), que llamaba a Anthropic directo y no usaba nadie; -5: conectores de BI en una sola lista (fuera /bi/intelligence/connectors/* y el catálogo y los personalizados de /bi/platform; entran PATCH, test y fuentes de /bi/etl); -2: fuera la incrustación duplicada de BI (PATCH /bi/platform/embed/settings y POST /bi/platform/embed/token); +6: presupuestos (salen PATCH entry y POST approve; entran editar cabecera, añadir, editar y quitar partida, enviar, decidir, versión nueva y vincular proyecto); +6: gastos (crear, editar y borrar política —admin—; adjuntar y quitar justificante; repartir entre proyectos); +8: lecciones aprendidas (crear, editar, estado, borrar —admin—, valorar, acción, editar acción, recomendaciones para un proyecto que se crea); +2: editar y borrar un borrador de factura (PATCH y DELETE /invoices/{id}, responsables; faltó subirlo en 5d9ab97b); +12: conectores con el gestor documental externo y el externo de analítica, ya retirados (11 de usuario interno, probar de admin); +2: valorar una respuesta del asistente (el router de ai_chat está montado dos veces); +2: guardar y quitar una pregunta validada de Ask-the-Data (admin o PM); +4: retención (guardar política, aplicar) y bloqueo legal (crear, levantar), admin; +1: recargar el almacén analítico (admin); -1: fuera el stub PATCH /documents/{id}/edit


def test_se_sondean_todas_las_rutas_con_guarda():
    """La lista no encoge sin que nadie se entere.

    Este test NO sustituye a `test_guardas_de_rol.py`: aquel comprueba que la
    guarda **está**, y éste que **deniega**. Quitar una guarda lo caza aquel —y
    se ha comprobado rompiéndolo—; lo que caza éste es que la lista a sondear
    se quede coja por el camino.
    """
    assert len(RUTAS) == RUTAS_ESPERADAS, (
        f"Se esperaban {RUTAS_ESPERADAS} pares (método, ruta) con guarda y hay "
        f"{len(RUTAS)}. Si han entrado rutas nuevas con guarda, sube el número; si "
        "han bajado, alguien ha quitado o comentado una guarda."
    )


def test_todas_las_guardas_deniegan(client, admin_token, dev_token, sub_token):
    """Un rol que la guarda excluye recibe 403, no 2xx. Los 979, en una pasada.

    Es **un** test y no 979 parametrizados a propósito. La fixture `db` es
    `autouse` y de ámbito de función: parametrizar reconstruye el escenario una
    vez por ruta y el fichero solo tardaba más de diez minutos, con lo que
    habría duplicado la suite entera por sí mismo (§3.novovicies explica lo que
    cuesta cada preparación). Recorriéndolas en un bucle se paga una vez.

    Se pierde el detalle de «qué caso ha fallado» del informe de pytest, y se
    recupera con creces en el mensaje: si fallan varias, salen todas juntas, que
    es lo que hace falta para ver el patrón.
    """
    tokens = {"admin": admin_token, "empleado": dev_token, "subcontratado": sub_token}
    fallos: list[str] = []

    for metodo, path, guarda in RUTAS:
        url = re.sub(r"\{[^}]+\}", RELLENO, path)
        rol = rol_de_sondeo(guarda)
        respuesta = client.request(
            metodo, url, json={},
            headers={"Authorization": f"Bearer {tokens[rol]}"})
        if respuesta.status_code != 403:
            fallos.append(
                f"{metodo} {path}  [{guarda}, rol {rol}]  -> "
                f"{respuesta.status_code}")

    assert not fallos, (
        f"{len(fallos)} de {len(RUTAS)} rutas con guarda NO devolvieron 403 al rol "
        "que esa guarda tiene que rechazar.\n\n"
        "  2xx  = la guarda está escrita pero no corre. Mira que el parámetro esté "
        "bien anotado y que FastAPI lo resuelva.\n"
        "  422  = la validación del cuerpo se ha adelantado a las dependencias, así "
        "que la guarda ha dejado de ser lo primero.\n"
        "  401  = la ruta pide otra autenticación antes que el rol.\n\n  "
        + "\n  ".join(fallos)
    )


def test_las_sondas_cubren_todas_las_guardas():
    """Ninguna guarda se queda sin rol con el que probarla.

    Si alguien añade una `require_algo` nueva y no dice con qué rol se sondea,
    este test lo dice en vez de dejar esa guarda sin comprobar en silencio.
    """
    usadas = {g for _m, _p, g in RUTAS}
    sin_sonda = sorted(g for g in usadas if rol_de_sondeo(g) is None)
    assert not sin_sonda, (
        "Estas guardas no tienen rol de sondeo en SONDA, así que nadie comprueba "
        f"que denieguen: {sin_sonda}"
    )


def test_el_403_llega_antes_que_la_validacion_del_cuerpo(client, dev_token):
    """El supuesto sobre el que descansa todo lo demás, comprobado.

    `POST /clients` lleva `require_any_manager` y un cuerpo obligatorio. Si las
    dependencias dejaran de correr antes que la validación, esto daría 422 y
    los 929 sondeos de arriba estarían midiendo otra cosa.
    """
    r = client.post("/api/v1/clients", json={},
                    headers={"Authorization": f"Bearer {dev_token}"})
    assert r.status_code == 403, (
        f"Se esperaba 403 con el cuerpo vacío y salió {r.status_code}. Si es 422, "
        "la validación se adelanta a las dependencias y este fichero necesita "
        "cuerpos válidos por ruta."
    )
