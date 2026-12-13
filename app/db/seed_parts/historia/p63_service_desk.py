"""Service desk con 10 años de uso (ORDEN 63): catálogo, grupos, SLA, tickets con conversación real,
problemas, errores conocidos, cambios con CAB, incidentes graves, guardias, canales y CSAT.

Criterios:
- **Volumen y forma**: ~12.000 tickets que crecen con la empresa (de ~45 al mes en el primer año a ~150),
  con estacionalidad (enero y septiembre altos, agosto y diciembre bajos; lunes pico, fines de semana casi
  nada) y rupturas con su etiqueta en `tags` (`anomalia:<clave>`): teletrabajo de marzo de 2020, salida del
  ERP nuevo en octubre de 2023 y los días de incidente grave. Sirven al ML y al BI (series, anomalías).
- **Coherencia**: el solicitante es un usuario del portal del cliente (o una persona de la plantilla en los
  internos), el proyecto es uno vivo del cliente en esa fecha, el agente es de un grupo de su nivel y estaba
  en plantilla ese día. Los plazos SLA salen de la política del cliente; cumplidos e incumplidos de verdad.
- **Etiquetas para aprender**: tiempo de resolución según tipo, escenario, prioridad, nivel y año (mejora un
  4 % anual), CSAT peor si se incumplió el SLA, escalados de nivel con su evento y comentario.
- **Numeración**: `INC-0001`, `REQ-…`, `CHG00001`, `MI0001`, `PRB-0001` siguiendo la serie que ya hubiera
  (la numeración común hace `cast` a entero: nada de `H` en el código) y `numbering_sequences` al día.
- `sd_ticket_events` es una bandeja de salida: todo se siembra ya procesado (`processed_at`), si no el
  trabajador mandaría miles de avisos. Reglas de escalado y enrutado, bloqueos de cambios y automatismos
  van apagados (como el relleno: la demo no actúa sola).
"""
from __future__ import annotations

import json
import math
import uuid
from datetime import date, datetime, timedelta, timezone
from types import SimpleNamespace

from sqlalchemy import select, text

from app.db.seed_parts.historia._util_b import M
from app.db.seed_parts.historia._util_c import RecuentoC, ajustar_numeracion, cargar_base, siguiente_numero

ORDEN = 63

TICKETS_OBJETIVO = 12_000
UTC = timezone.utc


def _js(v) -> str:
    return json.dumps(v, ensure_ascii=False, default=str)


def _uid() -> str:
    return str(uuid.uuid4())


# ── Catálogo ──────────────────────────────────────────────────────────────────
CATEGORIAS = [
    ("Aplicaciones de negocio", "ERP, CRM, portal de clientes y aplicaciones a medida", "apps", "#2563eb"),
    ("Puesto de trabajo", "Portátiles, periféricos, ofimática, VPN y correo", "laptop", "#0891b2"),
    ("Comunicaciones y red", "Red de oficinas, wifi, telefonía y enlaces", "network", "#7c3aed"),
    ("Seguridad", "Accesos, phishing, malware y permisos", "shield", "#dc2626"),
    ("Datos e informes", "Cuadros de mando, extracciones y calidad de datos", "chart", "#16a34a"),
    ("Facturación y contratos", "Dudas de facturas, contratos y bolsas de horas", "receipt", "#ca8a04"),
]

# (nombre, categoría, tipo, prioridad, nivel, resp h, resol h, aprobación, tareas de cumplimiento)
SERVICIOS = [
    ("Incidencia en ERP", "Aplicaciones de negocio", "incident", "p2_high", "l2", 2, 16, False, []),
    ("Incidencia en CRM", "Aplicaciones de negocio", "incident", "p3_medium", "l2", 4, 24, False, []),
    ("Error en portal de clientes", "Aplicaciones de negocio", "incident", "p2_high", "l2", 2, 12, False, []),
    ("Cambio menor en aplicación", "Aplicaciones de negocio", "service_request", "p4_low", "l3", 8, 120, True,
     ["Análisis y estimación", "Desarrollo", "Pruebas con el usuario", "Paso a producción"]),
    ("Portátil nuevo", "Puesto de trabajo", "service_request", "p3_medium", "l1", 8, 72, True,
     ["Preparar imagen corporativa", "Inventariar en ALM", "Entrega y firma del acta"]),
    ("Problema con VPN", "Puesto de trabajo", "incident", "p2_high", "l1", 1, 8, False, []),
    ("Correo y calendario", "Puesto de trabajo", "incident", "p3_medium", "l1", 4, 24, False, []),
    ("Instalación de software", "Puesto de trabajo", "service_request", "p4_low", "l1", 8, 48, True,
     ["Comprobar licencia disponible", "Instalar y verificar"]),
    ("Caída de red en oficina", "Comunicaciones y red", "incident", "p1_critical", "l2", 0.5, 4, False, []),
    ("Wifi lenta o inestable", "Comunicaciones y red", "incident", "p3_medium", "l2", 4, 24, False, []),
    ("Sospecha de phishing", "Seguridad", "incident", "p2_high", "l2", 1, 8, False, []),
    ("Permisos de acceso", "Seguridad", "service_request", "p3_medium", "l1", 4, 24, True,
     ["Validar con el responsable del dato", "Conceder y comunicar"]),
    ("Baja de usuario", "Seguridad", "service_request", "p2_high", "l1", 2, 8, False,
     ["Bloquear cuentas", "Recoger equipo", "Revocar licencias"]),
    ("Informe o extracción a medida", "Datos e informes", "service_request", "p4_low", "l3", 8, 96, False,
     ["Definir campos y filtros", "Preparar extracción", "Validar con el solicitante"]),
    ("Cuadro de mando sin datos", "Datos e informes", "incident", "p3_medium", "l2", 4, 24, False, []),
    ("Duda sobre factura", "Facturación y contratos", "question", "p4_low", "l1", 8, 48, False, []),
    ("Consumo de bolsa de horas", "Facturación y contratos", "question", "p4_low", "l1", 8, 48, False, []),
]

GRUPOS_NUEVOS = [
    ("L1 Puesto de trabajo", "Atención de primer nivel a puestos, correo, VPN y altas", "l1", 4, r"soporte|service desk"),
    ("L2 Redes y comunicaciones", "Red de oficinas, wifi, enlaces y telefonía", "l2", 8, r"infraestructura"),
    ("L2 Seguridad (SOC)", "Phishing, malware, accesos y respuesta a incidentes", "l2", 4, r"ciberseguridad"),
    ("L2 Aplicaciones de negocio", "ERP, CRM y portal de clientes", "l2", 8, r"backend|consultor"),
    ("L3 Datos y BI", "Informes, cuadros de mando y calidad de datos", "l3", 16, r"ia / data|data"),
]

POLITICAS_SLA = [
    # nombre, desc, (p1 resp, p1 resol, p2…, p3…, p4…), horario laboral
    ("SLA Premium 24x7", "Clientes con servicio crítico: 24x7, respuesta en 15 minutos en P1",
     (0.25, 4, 1, 8, 4, 24, 8, 72), False),
    ("SLA Estándar laborable", "Horario de 8 a 18 h de lunes a viernes", (1, 8, 2, 16, 8, 40, 16, 80), True),
    ("SLA Interno", "Peticiones de la propia plantilla", (1, 8, 4, 24, 8, 48, 24, 120), True),
]

CANALES_POR_EPOCA = {   # año desde → pesos de canal
    2016: {"email": 45, "phone": 35, "portal": 20},
    2019: {"email": 30, "phone": 20, "portal": 40, "livechat": 10},
    2022: {"email": 20, "phone": 12, "portal": 45, "livechat": 15, "whatsapp": 5, "monitoring": 3},
    2025: {"email": 14, "phone": 8, "portal": 48, "livechat": 17, "whatsapp": 8, "monitoring": 5},
}

APPS = ("el ERP", "el CRM", "el portal de clientes", "la app móvil de pedidos", "la intranet", "la API de pedidos",
        "el módulo de facturación", "el cuadro de mando comercial", "el gestor de expedientes", "el SGA del almacén")
SEDES = ("Madrid", "Barcelona", "Valencia", "Sevilla", "Bilbao", "Zaragoza", "Málaga", "Valladolid")
ERRORES = ("HTTP 502 Bad Gateway", "HTTP 500 en /api/pedidos", "tiempo de espera agotado (30 s)", "ORA-00060 deadlock",
           "pantalla en blanco tras iniciar sesión", "«Sesión caducada» cada pocos minutos", "error 403 al guardar",
           "PDF de factura vacío", "duplicado de líneas al importar", "cálculo de IVA erróneo en abonos")

# ── Escenarios con conversación ───────────────────────────────────────────────
# autor: c = cliente / solicitante, a = agente (público), n = nota interna, s = solución (pública)
ESCENARIOS = [
    dict(clave="erp_lento", servicio="Incidencia en ERP", peso=8, mediana=300, causa="software",
         titulos=["{app} va muy lento desde esta mañana", "Lentitud generalizada en {app} ({sede})",
                  "Los listados de {app} tardan más de un minuto"],
         desc="Desde primera hora {app} tarda muchísimo en cargar cualquier pantalla. Afecta a todo el equipo de "
              "{sede}; estamos parados con los pedidos del día.",
         conv=[("a", "Buenos días. Estamos revisando el rendimiento de {app}; ¿nos indica una operación concreta "
                     "que tarde y la hora aproximada?"),
               ("c", "Por ejemplo, abrir el listado de pedidos pendientes: más de 60 segundos a las 9:15."),
               ("n", "Consultas bloqueadas en la BD de producción por el proceso nocturno de recálculo de stock, "
                     "que se ha alargado. Lo paro y relanzo fuera de horario."),
               ("s", "Hemos detenido un proceso nocturno que seguía en ejecución y bloqueaba la base de datos. "
                     "Los tiempos vuelven a ser normales (< 2 s). Lo vigilaremos esta tarde.")],
         resol="Proceso nocturno alargado bloqueaba la BD; se detuvo y se reprogramó.", codigo="configuracion"),
    dict(clave="error_portal", servicio="Error en portal de clientes", peso=7, mediana=240, causa="software",
         titulos=["Error {error} en {app}", "No podemos entrar en {app}: {error}",
                  "{app} devuelve {error} al confirmar pedidos"],
         desc="Al intentar confirmar pedidos en {app} aparece {error}. Lo hemos probado con dos navegadores y dos "
              "usuarios distintos.",
         conv=[("a", "Gracias por el detalle. ¿Puede adjuntar una captura y la hora exacta del último intento?"),
               ("c", "Adjunto captura; el último intento fue a las 11:42."),
               ("n", "En los registros del balanceador hay 502 en uno de los nodos tras el despliegue de ayer. "
                     "Lo saco del grupo y abro problema si se repite."),
               ("s", "Uno de los servidores quedó mal tras la actualización de ayer. Lo hemos retirado y el portal "
                     "funciona con normalidad. ¿Nos confirma que ya puede confirmar pedidos?"),
               ("c", "Confirmado, ya funciona. Gracias.")],
         resol="Nodo del balanceador con despliegue incompleto; retirado y redeplegado.", codigo="cambio_aplicado"),
    dict(clave="vpn", servicio="Problema con VPN", peso=8, mediana=90, causa="network",
         titulos=["No conecta la VPN desde casa", "La VPN se desconecta cada 10 minutos",
                  "Error de certificado al conectar la VPN"],
         desc="Trabajando desde casa la VPN da error al conectar ({error}). Ayer funcionaba bien.",
         conv=[("a", "¿Qué versión del cliente VPN tiene? Puede verlo en Ayuda > Acerca de."),
               ("c", "La 4.10. Me salió un aviso de actualización y lo pospuse."),
               ("s", "La versión 4.10 tiene el certificado caducado. Le hemos enviado el instalador de la 5.2; tras "
                     "instalarlo y reiniciar, la conexión funciona.")],
         resol="Cliente VPN desactualizado con certificado caducado; actualizado a 5.2.", codigo="formacion_usuario"),
    dict(clave="password", servicio="Permisos de acceso", peso=10, mediana=35, causa="human",
         titulos=["Contraseña bloqueada", "No puedo iniciar sesión: cuenta bloqueada",
                  "Restablecer contraseña de {persona}"],
         desc="Tras volver de vacaciones he intentado entrar varias veces y la cuenta se ha bloqueado.",
         conv=[("a", "Hemos verificado su identidad por teléfono. Le enviamos un enlace de restablecimiento al "
                     "móvil registrado."),
               ("s", "Cuenta desbloqueada y contraseña restablecida. Recuerde activar el doble factor desde su perfil.")],
         resol="Cuenta desbloqueada tras verificar identidad.", codigo="atendido_en_l1"),
    dict(clave="portatil", servicio="Portátil nuevo", peso=5, mediana=2400, causa="process",
         titulos=["Portátil para nueva incorporación ({persona})", "Sustitución de portátil averiado",
                  "Equipo para {persona}, incorporación el lunes"],
         desc="Necesitamos un portátil con la imagen corporativa para {persona}, que se incorpora al equipo de "
              "{sede}. Perfil: desarrollo (16 GB, Docker).",
         conv=[("a", "Petición registrada. Requiere aprobación del responsable; en cuanto la tengamos preparamos "
                     "el equipo."),
               ("n", "Aprobado. Asignado activo de stock; imagen de desarrollo 2024.2."),
               ("a", "El equipo está listo. ¿Prefiere recogerlo en {sede} o se lo enviamos?"),
               ("c", "Lo recogemos el viernes en {sede}."),
               ("s", "Equipo entregado con el acta firmada e inventariado a nombre de {persona}.")],
         resol="Equipo preparado, inventariado y entregado con acta.", codigo="peticion_completada"),
    dict(clave="phishing", servicio="Sospecha de phishing", peso=4, mediana=180, causa="human",
         titulos=["Correo sospechoso que pide credenciales", "He pulsado un enlace de un correo raro",
                  "Posible suplantación del proveedor de pagos"],
         desc="He recibido un correo que parece del banco pidiendo validar la cuenta. He pulsado el enlace pero "
              "no he llegado a escribir nada.",
         conv=[("a", "Gracias por avisar rápido. No borre el correo; reenvíelo como adjunto al buzón de seguridad."),
               ("n", "Dominio registrado hace 3 días; bloqueado en la pasarela. 14 destinatarios más lo recibieron: "
                     "purgado de los buzones."),
               ("s", "El correo era fraudulento. Lo hemos bloqueado y retirado de todos los buzones. Como pulsó el "
                     "enlace, le hemos forzado el cambio de contraseña por precaución.")],
         resol="Campaña de phishing bloqueada y purgada; cambio de contraseña preventivo.", codigo="contenido"),
    dict(clave="red_caida", servicio="Caída de red en oficina", peso=2, mediana=150, causa="network",
         titulos=["Sin red en la oficina de {sede}", "Caída total de comunicaciones en {sede}",
                  "Toda la planta 2 de {sede} sin conexión"],
         desc="Desde hace 15 minutos nadie en la oficina de {sede} tiene red ni teléfono.",
         conv=[("a", "Confirmamos la caída. El operador tiene una avería en la zona; hemos pasado al enlace de "
                     "respaldo 4G."),
               ("n", "Avería del operador (ticket 77812). Respaldo 4G activo con QoS para voz."),
               ("s", "El operador ha reparado la fibra y volvemos al enlace principal. Servicio normal.")],
         resol="Avería del operador; respaldo 4G durante la caída y vuelta al enlace principal.",
         codigo="proveedor"),
    dict(clave="wifi", servicio="Wifi lenta o inestable", peso=4, mediana=600, causa="hardware",
         titulos=["La wifi de la sala de reuniones se cae", "Wifi muy lenta en {sede}"],
         desc="En la sala grande de {sede} la wifi se corta en las videollamadas.",
         conv=[("a", "¿Pasa con todos los dispositivos o solo con algunos portátiles?"),
               ("c", "Con todos, sobre todo cuando hay más de 10 personas."),
               ("n", "Punto de acceso saturado y con firmware antiguo. Programo actualización y un segundo AP."),
               ("s", "Hemos actualizado el punto de acceso e instalado uno adicional. Las pruebas con 20 equipos "
                     "conectados son estables.")],
         resol="AP saturado: firmware actualizado y segundo AP instalado.", codigo="cambio_aplicado"),
    dict(clave="informe", servicio="Informe o extracción a medida", peso=4, mediana=3000, causa="process",
         titulos=["Extracción de ventas por zona del último trimestre", "Informe de horas por proyecto y cliente",
                  "Listado de pedidos con incidencias de entrega"],
         desc="Necesitamos un Excel con {app} filtrado por zona y mes para el comité del día 20.",
         conv=[("a", "¿Qué columnas necesitan exactamente y con qué periodicidad?"),
               ("c", "Zona, comercial, cliente, importe neto y margen. Una vez, pero si sale bien lo querremos mensual."),
               ("n", "Lo dejo como consulta guardada en el motor analítico para que lo puedan lanzar solos."),
               ("s", "Adjuntamos la extracción y les hemos dejado la consulta guardada en Analítica para repetirla "
                     "cada mes.")],
         resol="Extracción entregada y consulta guardada en Analítica.", codigo="peticion_completada"),
    dict(clave="bi_sin_datos", servicio="Cuadro de mando sin datos", peso=3, mediana=420, causa="software",
         titulos=["El cuadro de mando comercial no muestra datos de ayer", "Gráficas vacías en el BI"],
         desc="El cuadro de mando sale vacío desde ayer. Necesitamos las cifras para la reunión semanal.",
         conv=[("a", "Revisamos la carga nocturna del almacén de datos."),
               ("n", "La carga falló por un cambio de columna en el origen (ERP). Ajusto el mapeo y relanzo."),
               ("s", "La carga nocturna falló por un cambio en el ERP. Ya está corregida y los datos de ayer cargados.")],
         resol="Carga nocturna fallida por cambio de esquema en origen; mapeo corregido.", codigo="configuracion"),
    dict(clave="factura", servicio="Duda sobre factura", peso=5, mediana=900, causa="process",
         titulos=["Duda con la factura del mes pasado", "No cuadran las horas facturadas",
                  "Solicitud de duplicado de factura"],
         desc="En la última factura aparecen más horas de las que tenemos registradas en el informe mensual.",
         conv=[("a", "Revisamos el detalle de imputaciones del periodo y le respondemos."),
               ("n", "Hay 6 h de una petición del mes anterior imputadas tarde. Correcto, pero hay que explicarlo."),
               ("s", "La diferencia son 6 horas de una petición cerrada el último día del mes anterior. Le "
                     "adjuntamos el detalle; si lo prefiere, emitimos abono y la refacturamos."),
               ("c", "Entendido, con el detalle nos vale. Gracias.")],
         resol="Diferencia explicada con el detalle de imputaciones.", codigo="informacion"),
    dict(clave="bolsa", servicio="Consumo de bolsa de horas", peso=3, mediana=600, causa="process",
         titulos=["¿Cuántas horas nos quedan en la bolsa?", "Aviso de bolsa de horas al 80 %"],
         desc="Queremos saber el consumo de la bolsa de horas de soporte y la previsión hasta fin de año.",
         conv=[("s", "Llevan consumidas el {n} % de la bolsa. Al ritmo actual se agotaría en unos dos meses; le "
                     "proponemos ampliarla o priorizar evolutivos.")],
         resol="Informado consumo y previsión de la bolsa.", codigo="informacion"),
    dict(clave="correo", servicio="Correo y calendario", peso=6, mediana=120, causa="software",
         titulos=["No me llegan los correos externos", "El calendario compartido no se sincroniza",
                  "Buzón lleno: no puedo enviar"],
         desc="Desde ayer no recibo correos de clientes; los internos sí llegan.",
         conv=[("a", "¿Le aparece algún aviso de buzón lleno o de regla de reenvío?"),
               ("c", "Tengo una regla antigua que mueve correos a una carpeta, pero no debería afectar."),
               ("s", "La regla movía a «Archivo» los correos con dominio externo. La hemos desactivado y los "
                     "correos vuelven a la bandeja de entrada.")],
         resol="Regla de buzón mal configurada; desactivada.", codigo="formacion_usuario"),
    dict(clave="software", servicio="Instalación de software", peso=5, mediana=1200, causa="process",
         titulos=["Instalar {soft} en mi equipo", "Necesito licencia de {soft}"],
         desc="Para el proyecto necesito {soft}. Mi responsable ya está al tanto.",
         conv=[("a", "Comprobamos si hay licencia disponible y pedimos la aprobación."),
               ("s", "Instalado {soft} con licencia corporativa asignada en el inventario.")],
         resol="Software instalado con licencia asignada.", codigo="peticion_completada"),
    dict(clave="permisos", servicio="Permisos de acceso", peso=6, mediana=480, causa="process",
         titulos=["Acceso a la carpeta compartida de {area}", "Permisos de lectura en {app}",
                  "Alta en el grupo de aprobadores de compras"],
         desc="Necesito acceso de lectura a la información de {area} para el cierre trimestral.",
         conv=[("a", "Solicitamos la validación al responsable del dato."),
               ("n", "Validado por el responsable. Concedo con caducidad de 90 días."),
               ("s", "Acceso concedido hasta dentro de 90 días; si lo necesita más tiempo, abra una nueva petición.")],
         resol="Acceso concedido con caducidad tras validación del responsable.", codigo="peticion_completada"),
    dict(clave="baja", servicio="Baja de usuario", peso=3, mediana=300, causa="process",
         titulos=["Baja de {persona} (último día viernes)", "Desactivar cuentas de {persona}"],
         desc="{persona} deja la empresa el viernes. Hay que bloquear accesos y recoger el equipo.",
         conv=[("n", "Cuentas bloqueadas a las 18:00 del último día; licencias liberadas en ALM."),
               ("s", "Baja completada: cuentas bloqueadas, equipo recogido y licencias liberadas.")],
         resol="Baja ejecutada según procedimiento.", codigo="peticion_completada"),
    dict(clave="cambio_menor", servicio="Cambio menor en aplicación", peso=4, mediana=7000, causa="software",
         titulos=["Añadir campo «referencia interna» en pedidos", "Cambiar el texto del correo de confirmación",
                  "Nuevo filtro por comercial en el listado de clientes"],
         desc="Queremos un pequeño cambio en {app}: {mejora}.",
         conv=[("a", "Lo valoramos en unas {n} horas. ¿Damos el visto bueno con cargo a la bolsa?"),
               ("c", "Adelante."),
               ("n", "Desarrollado en rama, pruebas en preproducción OK."),
               ("a", "Disponible en preproducción para que lo prueben."),
               ("c", "Probado, todo correcto."),
               ("s", "Cambio desplegado en producción.")],
         resol="Cambio menor desarrollado, validado y desplegado.", codigo="cambio_aplicado"),
    dict(clave="consulta_uso", servicio="Consulta sobre uso", peso=6, mediana=240, causa="human",
         titulos=["¿Cómo exporto los pedidos a Excel?", "¿Dónde se configuran las alertas de stock?",
                  "Duda sobre aprobaciones en {app}"],
         desc="No encuentro la opción para {mejora}.",
         conv=[("s", "Puede hacerlo desde el menú Informes > Exportar; le dejamos el enlace al artículo de la base "
                     "de conocimiento con los pasos.")],
         resol="Resuelto con artículo de la base de conocimiento.", codigo="informacion"),
    dict(clave="caida_servidor", servicio="Caida del servidor", peso=2, mediana=200, causa="hardware",
         titulos=["Servidor de ficheros caído", "No responde el servidor de aplicaciones de {app}"],
         desc="El servidor que da servicio a {app} no responde desde las {hora}.",
         conv=[("a", "Confirmado; escalamos a sistemas."),
               ("n", "Fallo de fuente de alimentación; el clúster no conmutó por un error de configuración."),
               ("s", "Sustituida la fuente y corregida la conmutación del clúster. Servicio restablecido.")],
         resol="Fallo de hardware sin conmutación; reparado y corregida la conmutación.", codigo="cambio_aplicado"),
    dict(clave="perdida_datos", servicio="Perdida de datos", peso=1, mediana=480, causa="human",
         titulos=["Se han borrado registros de clientes", "Hemos perdido el fichero de tarifas"],
         desc="Por error se ha borrado información importante. Necesitamos recuperarla urgentemente.",
         conv=[("a", "Localizamos la última copia buena."),
               ("n", "Restauración desde la copia de las 02:00 a una tabla temporal y fusión de los cambios del día."),
               ("s", "Datos recuperados desde la copia nocturna; se han vuelto a aplicar los cambios del día.")],
         resol="Restauración desde copia y fusión de cambios.", codigo="restauracion"),
]

SOFTWARE = ("Visual Studio Code", "Power BI Desktop", "DBeaver", "Docker Desktop", "Postman", "Adobe Acrobat Pro",
            "Microsoft Project", "Figma", "Python 3.12", "SAP GUI")
AREAS = ("Finanzas", "Compras", "Recursos Humanos", "Comercial", "Operaciones", "Logística")
MEJORAS = ("filtrar los pedidos por fecha de entrega", "exportar a Excel con los totales",
           "ver el historial de cambios de un cliente", "configurar avisos por correo",
           "duplicar un presupuesto existente", "adjuntar documentos a un pedido")

CSAT_COMENTARIOS = {
    5: ("Muy rápidos y amables, gracias.", "Perfecto, resuelto a la primera.", "Excelente atención."),
    4: ("Bien resuelto, aunque tardó un poco.", "Correcto.", "Buena explicación."),
    3: ("Se resolvió, pero tuve que insistir.", "Normal."),
    2: ("Demasiado tiempo para algo sencillo.", "Tuvimos que reabrirlo."),
    1: ("Nos dejó parados toda la mañana.", "Nadie nos informó del avance."),
}

# Rupturas y anomalías etiquetadas (para BI/ML): (clave, desde, hasta, factor de volumen, escenarios)
RUPTURAS = [
    ("teletrabajo_2020", date(2020, 3, 16), date(2020, 6, 15), 1.7, ("vpn", "correo", "password", "portatil")),
    ("salida_erp_2023", date(2023, 10, 2), date(2023, 11, 30), 1.5, ("erp_lento", "consulta_uso", "informe")),
]

# Incidentes graves (fecha relativa al año, título, escenario)
INCIDENTES_GRAVES = [
    ("Caída del ERP en todas las sedes", "erp_lento"), ("Portal de clientes inaccesible", "error_portal"),
    ("Corte de fibra en el CPD principal", "red_caida"), ("Campaña de phishing dirigida a finanzas", "phishing"),
    ("Fallo del almacenamiento compartido", "caida_servidor"), ("VPN corporativa saturada", "vpn"),
]

MOD_CAMBIOS_ESTANDAR = [
    ("Parcheo mensual de servidores Windows", "Aplicar parches del segundo martes en ventana nocturna",
     "1. Instantánea de la VM. 2. Aplicar parches. 3. Reiniciar. 4. Verificar servicios.", "low"),
    ("Parcheo de servidores Linux", "Actualizaciones de seguridad del sistema operativo",
     "1. Drenar nodo. 2. apt/dnf upgrade. 3. Reiniciar. 4. Reincorporar.", "low"),
    ("Renovación de certificado TLS", "Sustituir certificados próximos a caducar",
     "1. Generar CSR. 2. Instalar. 3. Comprobar cadena y caducidad.", "low"),
    ("Alta de regla de cortafuegos estándar", "Apertura de puerto entre zonas ya autorizadas",
     "1. Validar matriz de flujos. 2. Aplicar regla. 3. Probar conectividad.", "low"),
    ("Ampliación de disco en VM", "Aumentar volumen de datos sin parada",
     "1. Ampliar en hipervisor. 2. Extender sistema de ficheros. 3. Verificar.", "low"),
    ("Despliegue de versión menor de aplicación", "Versiones de corrección con pipeline verde",
     "1. Pipeline completo. 2. Despliegue azul/verde. 3. Pruebas de humo.", "medium"),
    ("Actualización de firmware de punto de acceso", "Firmware recomendado por el fabricante",
     "1. Descargar firmware. 2. Aplicar fuera de horario. 3. Verificar clientes.", "low"),
    ("Rotación de credenciales de servicio", "Rotar secretos de cuentas técnicas",
     "1. Generar secreto. 2. Actualizar en el gestor. 3. Reiniciar consumidores.", "medium"),
]

CAMBIOS_NORMALES = [
    ("Migración de {app} a la nueva versión mayor", "medium"), ("Cambio de proveedor de enlace en {sede}", "high"),
    ("Ampliación del clúster de base de datos", "high"), ("Nuevo sistema de copias de seguridad", "medium"),
    ("Activar doble factor obligatorio para todos los usuarios", "medium"), ("Renovación de cabina de almacenamiento", "high"),
    ("Despliegue de nueva funcionalidad en {app}", "medium"), ("Segmentación de la red de invitados", "low"),
    ("Migración del correo a la nube", "high"), ("Actualización del sistema operativo de los TPV", "medium"),
]


#: Reglas de escalado (apagadas): nombre, disparo, prioridad, horas sin movimiento, acción, prioridad destino.
ESCALADOS = [
    ("Aviso al responsable si un P1 está en riesgo de SLA", "sla_at_risk", "p1_critical", None, "notify_manager", None),
    ("Reasignar a L2 si el SLA se incumple en L1", "sla_breached", None, None, "reassign_group", None),
    ("Subir prioridad si lleva 48 h sin movimiento", "idle_hours", "p3_medium", 48, "elevate_priority", "p2_high"),
    ("Avisar al líder del grupo en tickets reabiertos", "reopened", None, None, "notify_group_lead", None),
    ("P2 sin respuesta en 4 h: avisar al líder", "idle_hours", "p2_high", 4, "notify_group_lead", None),
    ("Incumplimiento en P1: avisar a dirección", "sla_breached", "p1_critical", None, "notify_manager", None),
    ("P4 parado 10 días: reasignar", "idle_hours", "p4_low", 240, "reassign_group", None),
    ("Prioridad crítica: avisar al líder del grupo", "priority", "p1_critical", None, "notify_group_lead", None),
    ("En riesgo de SLA en peticiones: avisar al líder", "sla_at_risk", "p3_medium", None, "notify_group_lead", None),
    ("Reabiertos dos veces: subir prioridad", "reopened", None, None, "elevate_priority", "p2_high"),
]

#: Reglas de enrutado (apagadas): nombre, categoría (o condición literal), grupo destino, acciones extra.
ENRUTADO = [
    ("Seguridad al SOC", "Seguridad", "L2 Seguridad (SOC)", {}),
    ("Red al grupo de comunicaciones", "Comunicaciones y red", "L2 Redes y comunicaciones", {}),
    ("Puesto de trabajo a L1", "Puesto de trabajo", "L1 Puesto de trabajo", {}),
    ("Aplicaciones de negocio a L2", "Aplicaciones de negocio", "L2 Aplicaciones de negocio", {"set_support_level": "l2"}),
    ("Datos e informes a L3", "Datos e informes", "L3 Datos y BI", {"set_support_level": "l3"}),
    ("Facturación: prioridad baja", "Facturación y contratos", None, {"set_priority": "p4_low"}),
    ("Monitorización: incidente P2", {"source": "monitoring"}, None, {"set_priority": "p2_high"}),
]

PLANTILLAS_RCA = [
    ("Cinco porqués", "5_whys", "Preguntar «por qué» hasta llegar a la causa raíz",
     ["Describir el síntoma", "¿Por qué 1?", "¿Por qué 2?", "¿Por qué 3?", "¿Por qué 4?", "¿Por qué 5?", "Acción"]),
    ("Espina de pescado (Ishikawa)", "fishbone", "Causas por personas, procesos, tecnología, proveedores y entorno",
     ["Efecto", "Personas", "Procesos", "Tecnología", "Proveedores", "Entorno", "Causa más probable"]),
    ("Cronología del incidente", "timeline", "Reconstrucción minuto a minuto",
     ["Primer síntoma", "Detección", "Escalado", "Mitigación", "Recuperación", "Lecciones"]),
    ("Árbol de fallos", "fault_tree", "Descomposición lógica del fallo",
     ["Evento principal", "Causas inmediatas", "Causas básicas", "Barreras que fallaron"]),
    ("Kepner-Tregoe", "kepner_tregoe", "Qué es / qué no es, dónde, cuándo, cuánto",
     ["Qué es / no es", "Dónde", "Cuándo", "Magnitud", "Causas posibles", "Verificación"]),
]

PLAYBOOKS = [
    ("Desbloqueo de cuenta", "password_reset", "Verifica identidad y desbloquea la cuenta",
     ["verificar_identidad", "desbloquear", "enviar_enlace"], {"servicio": "Permisos de acceso"}),
    ("Reinicio de servicio web", "service_restart", "Reinicia el pool de la aplicación",
     ["comprobar_salud", "reiniciar", "verificar"], {"escenario": "error_portal"}),
    ("Limpieza de disco", "disk_cleanup", "Libera espacio en servidores con disco lleno",
     ["borrar_temporales", "rotar_logs", "verificar_espacio"], {"alerta": "disco_90"}),
    ("Vaciado de caché", "cache_flush", "Vacía la caché de la aplicación",
     ["vaciar_cache", "verificar"], {"escenario": "erp_lento"}),
    ("Actualización de cliente VPN", "software_update", "Envía el instalador de la última versión",
     ["detectar_version", "enviar_instalador"], {"servicio": "Problema con VPN"}),
]
#: Escenario → playbook que lo resuelve solo (índice en PLAYBOOKS).
PLAYBOOK_DE_ESCENARIO = {"password": 0, "error_portal": 1, "erp_lento": 3, "vpn": 4}

#: Grupos de la siembra base → departamentos de donde salen sus miembros.
PATRONES_BASE = {"L1 Helpdesk": r"soporte|service desk", "L2 Tecnico": r"infraestructura|backend",
                 "L3 Desarrollo": r"backend|frontend"}
ESTACIONALIDAD = {1: 1.2, 2: 1.05, 3: 1.05, 4: 0.95, 5: 1.0, 6: 0.95, 7: 0.85, 8: 0.6, 9: 1.15, 10: 1.1, 11: 1.05,
                  12: 0.8}
DIA_SEMANA = (1.35, 1.1, 1.05, 1.0, 0.9, 0.06, 0.04)
OLA_HORAS = (("p1_critical", 2), ("p2_high", 6), ("p3_medium", 16), ("p4_low", 40))
PREFIJOS = {"incident": "INC", "service_request": "REQ", "change": "CHG", "problem": "PRB", "question": "QST"}
TAREAS_DE_TIEMPO = ("Diagnóstico", "Análisis de registros", "Aplicación de la solución", "Pruebas con el usuario",
                    "Documentación")
COMENTARIO_APROBACION = {"approved": "Aprobado, con cargo al presupuesto del área.",
                         "rejected": "Rechazado: no hay presupuesto este trimestre.", "pending": None}
JUSTIFICACIONES = ("Reducir incidencias recurrentes", "Requisito de seguridad", "Fin de soporte del fabricante",
                   "Mejora pedida por el cliente", "Ahorro de costes de licencias")
RIESGO_BASE = {"low": 20, "medium": 45, "high": 70, "critical": 90}
PRIORIDAD_DE_CAMBIO = {"emergency": "p1_critical", "normal": "p3_medium", "standard": "p4_low"}


def sembrar(db, ctx) -> dict[str, int]:
    s = SimpleNamespace(db=db, ctx=ctx, r=RecuentoC(db, ctx), base=cargar_base(db, ctx), rng=ctx.rng, hoy=ctx.hoy)
    s.ahora = datetime.combine(s.hoy, datetime.min.time(), tzinfo=UTC) + timedelta(hours=10)
    for fase in (_categorias, _grupos, _ola, _politicas_sla, _reglas_sla, _servicios, _plantillas_y_respuestas,
                 _reglas_apagadas, _tickets, _incidentes_graves, _guardar_tickets, _detalle_de_tickets,
                 _enlaces_y_fusiones, _problemas, _cambios, _bloqueos_de_cambios, _guardias, _anuncios, _canales,
                 _asistente_del_portal, _automatismos, _numeracion):
        fase(s)
    print(f"  p63: {len(s.tickets)} tickets, {len(s.comentarios)} comentarios, {len(s.problemas)} problemas, "
          f"{len(s.cambios)} cambios, {len(s.filas_mi)} incidentes graves")
    return s.r.filas


def _de_la_empresa(s, *columnas):
    """Filas de la empresa demo con esas columnas (todas de la misma tabla)."""
    tabla = columnas[0].class_
    return s.db.execute(select(*columnas).where(tabla.organization_id == s.ctx.org_id)).all()


def _al_principio(s, dias: int) -> datetime:
    """Un instante de los primeros `dias` de la historia (configuración inicial)."""
    return s.ctx.instante(s.ctx.inicio, s.ctx.inicio + timedelta(days=dias))


def _medianoche(d: date) -> datetime:
    return datetime.combine(d, datetime.min.time(), tzinfo=UTC)


# ── Catálogo, grupos, OLA y SLA ───────────────────────────────────────────────
def _categorias(s) -> None:
    C = M("sd_service_categories")
    s.cat_id = {nombre: cid for cid, nombre in _de_la_empresa(s, C.id, C.name)}
    filas = []
    for n, (nombre, desc, icono, color) in enumerate(CATEGORIAS):
        if nombre not in s.cat_id:
            s.cat_id[nombre] = _uid()
            filas.append(dict(id=s.cat_id[nombre], name=nombre, description=desc, icon=icono, color=color,
                              is_active=True, sort_order=10 + n, created_at=_al_principio(s, 30)))
    s.r.insertar(C, filas)


def _grupos(s) -> None:
    """Grupos de la base y los nuevos, con miembros por departamento."""
    G = M("sd_agent_groups")
    s.grupos = {nombre: (gid, nivel) for gid, nombre, nivel in _de_la_empresa(s, G.id, G.name, G.support_level)}
    patrones = dict(PATRONES_BASE)
    filas = []
    for nombre, desc, nivel, ola, patron in GRUPOS_NUEVOS:
        if nombre not in s.grupos:
            gid = _uid()
            s.grupos[nombre] = (gid, nivel)
            filas.append(dict(id=gid, name=nombre, description=desc, support_level=nivel, ola_hours=ola,
                              is_active=True, created_at=_al_principio(s, 60)))
        patrones[nombre] = patron
    s.r.insertar(G, filas)
    _miembros(s, patrones)
    s.grupos_por_nivel = {}
    for gid, nivel in s.grupos.values():
        s.grupos_por_nivel.setdefault(str(getattr(nivel, "value", nivel)), []).append(gid)


def _gente_del_grupo(s, patron: str) -> list:
    gente = s.base.de_departamento(patron)
    if len(gente) < 4:
        reserva = s.base.de_departamento(r"backend|infraestructura|soporte")
        gente = gente + s.rng.sample(reserva, min(6, len(reserva)))
    return gente


def _miembros(s, patrones: dict) -> None:
    GM = M("sd_agent_group_members")
    ya_miembro = {tuple(f) for f in _de_la_empresa(s, GM.group_id, GM.user_id)}
    s.miembros_grupo = {}
    filas = []
    for nombre, (gid, _nivel) in s.grupos.items():
        gente = _gente_del_grupo(s, patrones.get(nombre, r"soporte"))
        s.miembros_grupo[gid] = gente
        lider = max(gente, key=lambda p: (p.baja is None, -p.alta.toordinal())) if gente else None
        for p in gente:
            if (gid, p.id) not in ya_miembro:
                ya_miembro.add((gid, p.id))
                filas.append(dict(group_id=gid, user_id=p.id, is_lead=p is lider,
                                  created_at=_medianoche(max(p.alta, s.ctx.inicio))))
    s.r.insertar(GM, filas)


def _ola(s) -> None:
    O = M("sd_ola_targets")
    existente = {tuple(f) for f in _de_la_empresa(s, O.group_id, O.priority)}
    s.r.insertar(O, [dict(group_id=gid, priority=pr, hours=h * (1 if str(nv) == "l1" else 2))
                     for gid, nv in s.grupos.values() for pr, h in OLA_HORAS if (gid, pr) not in existente])


def _politicas_sla(s) -> None:
    P = M("sd_sla_policies")
    politicas = {p.name: p for p in s.db.execute(select(P).where(P.organization_id == s.ctx.org_id)).scalars()}
    s.horas_sla = {p.id: {f"p{i}": (getattr(p, f"p{i}_response_hours") or 4, getattr(p, f"p{i}_resolution_hours") or 24)
                          for i in range(1, 5)} for p in politicas.values()}
    ids = {nombre: p.id for nombre, p in politicas.items()}
    filas = []
    for nombre, desc, h, laborable in POLITICAS_SLA:
        if nombre in ids:
            continue
        ids[nombre] = pid = _uid()
        filas.append(dict(id=pid, name=nombre, description=desc, is_default=False, is_active=True,
                          p1_response_hours=h[0], p1_resolution_hours=h[1], p2_response_hours=h[2],
                          p2_resolution_hours=h[3], p3_response_hours=h[4], p3_resolution_hours=h[5],
                          p4_response_hours=h[6], p4_resolution_hours=h[7], business_hours_only=laborable,
                          business_start=8, business_end=18, business_days="0,1,2,3,4", timezone="Europe/Madrid",
                          created_at=_al_principio(s, 20)))
        s.horas_sla[pid] = {f"p{i}": (h[2 * (i - 1)], h[2 * (i - 1) + 1]) for i in range(1, 5)}
    s.r.insertar(P, filas)
    s.pol_default = next((p.id for p in politicas.values() if p.is_default), None) or ids["SLA Estándar laborable"]
    s.premium, s.interna = ids["SLA Premium 24x7"], ids["SLA Interno"]
    s.externos = [c for c in s.base.clientes if (c.kind or "external") != "internal"]
    s.internos = [c for c in s.base.clientes if (c.kind or "") == "internal"]


def _reglas_sla(s) -> None:
    """Uno de cada cuatro clientes externos con SLA premium; los internos con el interno."""
    s.pol_cliente = {}
    filas = []
    for n, c in enumerate(s.externos):
        premium = n % 4 == 0
        s.pol_cliente[c.id] = s.premium if premium else s.pol_default
        if premium:
            filas.append(dict(name=f"Premium para {c.name}"[:200], is_active=True, sort_order=n, client_id=c.id,
                              sla_policy_id=s.premium, created_at=_medianoche(c.alta)))
    s.pol_cliente.update({c.id: s.interna for c in s.internos})
    filas.append(dict(name="Incidentes P1 de cualquier cliente: 24x7", is_active=True, sort_order=0,
                      priority="p1_critical", sla_policy_id=s.premium, created_at=_medianoche(s.ctx.inicio)))
    s.r.insertar(M("sd_sla_rules"), filas)


def _valor(v, defecto: str) -> str:
    return str(getattr(v, "value", v) or defecto)


def _info_servicio(fila) -> dict:
    return dict(id=fila.id, tipo=_valor(fila.ticket_type, "incident"), prioridad=_valor(fila.default_priority, "p3_medium"),
                nivel=_valor(fila.default_support_level, "l1"), categoria=fila.category_id,
                aprobacion=bool(fila.requires_approval))


def _servicios(s) -> None:
    S = M("sd_service_items")
    s.serv_info = {f.name: _info_servicio(f) for f in _de_la_empresa(
        s, S.id, S.name, S.ticket_type, S.default_priority, S.category_id, S.default_support_level, S.requires_approval)}
    s.aprobadores = [p for p in s.base.personas if p.rol in ("admin", "team_lead", "pm") and p.baja is None] \
        or s.base.personas
    filas, filas_t = [], []
    for n, (nombre, cat, tipo, prio, nivel, resp, resol, aprob, tareas) in enumerate(SERVICIOS):
        if nombre in s.serv_info:
            continue
        sid = _uid()
        s.serv_info[nombre] = dict(id=sid, tipo=tipo, prioridad=prio, nivel=nivel, categoria=s.cat_id[cat],
                                   aprobacion=aprob)
        filas.append(dict(id=sid, category_id=s.cat_id[cat], name=nombre, description=f"{nombre}. Servicio del catálogo de "
                          f"{cat.lower()}.", ticket_type=tipo, default_priority=prio, default_support_level=nivel,
                          sla_response_hours=resp, sla_resolution_hours=resol, requires_approval=aprob,
                          approval_user_id=s.rng.choice(s.aprobadores).id if aprob else None,
                          approval_mode="single",
                          fulfillment_tasks=_js(tareas) if tareas else None, is_active=True,
                          is_visible_to_clients=cat not in ("Seguridad",), sort_order=20 + n,
                          created_at=_al_principio(s, 90)))
        filas_t += _tareas_de_servicio(s, sid, nombre, nivel, resol, tareas)
    s.r.insertar(S, filas)
    s.r.insertar(M("sd_service_item_tasks"), filas_t)
    for e in ESCENARIOS:   # un escenario con servicio inexistente usa el primero del catálogo
        e["servicio"] = e["servicio"] if e["servicio"] in s.serv_info else next(iter(s.serv_info))


def _tareas_de_servicio(s, sid: str, nombre: str, nivel: str, resol: float, tareas: list[str]) -> list[dict]:
    grupos = s.grupos_por_nivel.get(nivel, list(s.grupos_por_nivel.values())[0])
    return [dict(service_item_id=sid, title=t, description=f"Paso {k + 1} de «{nombre}»", group_id=s.rng.choice(grupos),
                 sla_hours=round(resol / max(len(tareas), 1), 1), stage=k + 1, sort_order=k + 1,
                 created_at=_al_principio(s, 90))
            for k, t in enumerate(tareas)]


# ── Plantillas, respuestas y reglas (apagadas) ────────────────────────────────
def _plantillas_y_respuestas(s) -> None:
    ctx, rng, info = s.ctx, s.rng, s.serv_info
    s.r.insertar(M("sd_ticket_templates"), [
        dict(name=f"Plantilla · {e['titulos'][0].format(**_huecos(ctx, s.base, None, None))}"[:200],
             ticket_type=info[e["servicio"]]["tipo"], category_id=info[e["servicio"]]["categoria"],
             default_priority=info[e["servicio"]]["prioridad"],
             default_group_id=rng.choice(s.grupos_por_nivel.get(info[e["servicio"]]["nivel"], [None])),
             default_sla_id=s.pol_default, description_template=e["desc"].replace("{", "[").replace("}", "]"),
             is_active=True, created_at=ctx.instante(ctx.inicio, s.hoy - timedelta(days=400)))
        for e in ESCENARIOS[:14]])
    respuestas = [(e, texto_) for e in ESCENARIOS for autor, texto_ in e["conv"] if autor in ("a", "s")]
    s.r.insertar(M("sd_canned_responses"), [
        dict(title=f"{e['clave'].replace('_', ' ').capitalize()} · {'solución' if n % 2 else 'primera respuesta'}",
             body=t.replace("{", "").replace("}", ""), category=e["servicio"],
             shortcut=f"/{e['clave'][:12]}{n}", is_active=True, created_by=rng.choice(s.base.personas).id,
             created_at=ctx.instante(), updated_at=ctx.instante(s.hoy - timedelta(days=200), s.hoy))
        for n, (e, t) in enumerate(respuestas)])


def _reglas_apagadas(s) -> None:
    g = list(s.grupos.values())
    s.r.insertar(M("sd_escalation_rules"), [
        dict(name=nombre, is_active=False, sort_order=n, trigger=trig, applies_to_priority=prio, idle_hours_threshold=idle,
             group_id=g[n % len(g)][0], action=acc, target_group_id=g[(n + 1) % len(g)][0],
             target_priority=tp, created_at=_al_principio(s, 200))
        for n, (nombre, trig, prio, idle, acc, tp) in enumerate(ESCALADOS)])
    filas = []
    for n, (nombre, categoria, grupo, extra) in enumerate(ENRUTADO):
        cond = categoria if isinstance(categoria, dict) else {"category_id": s.cat_id[categoria]}
        acciones = ({"assign_group": s.grupos[grupo][0]} if grupo else {}) | extra
        filas.append(dict(name=nombre, is_active=False, priority=10 + n, conditions=_js(cond), actions=_js(acciones),
                          created_at=_al_principio(s, 300)))
    s.r.insertar(M("sd_routing_rules"), filas)
    s.r.insertar(M("sd_problem_rca_templates"), [
        dict(name=n, template_type=t, steps_json=_js(pasos), description=d, is_system=False, is_active=True,
             created_by=s.rng.choice(s.base.personas).id, created_at=_al_principio(s, 400))
        for n, t, d, pasos in PLANTILLAS_RCA])


# ── Tickets ───────────────────────────────────────────────────────────────────
def _tickets(s) -> None:
    ctx, rng = s.ctx, s.rng
    s.proyectos_cliente = {}
    for p in s.base.proyectos:
        if p.client_id:
            s.proyectos_cliente.setdefault(p.client_id, []).append(p)
    s.contratos = {}
    for c in s.db.execute(text("SELECT id, project_id FROM contracts WHERE organization_id = :o"), {"o": ctx.org_id}).all():
        s.contratos.setdefault(c.project_id, c.id)
    s.tickets, s.meta = [], []        # meta: datos auxiliares por ticket (no son columnas)
    s.numeros = {p: siguiente_numero(s.db, ctx, "sd_tickets", "number", p) for p in ("INC", "REQ", "CHG", "PRB", "QST")}
    s.dias = (s.hoy - ctx.inicio).days
    s.graves = _fechas_graves(s)
    graves_por_dia = {d: esc for d, _t, esc in s.graves}
    pesos = [e["peso"] for e in ESCENARIOS]
    for i in range(s.dias + 1):
        d = ctx.inicio + timedelta(days=i)
        esperado, etiqueta, forzados = _esperado(s, d, i, graves_por_dia)
        for _ in range(_poisson(rng, esperado)):
            e = _escenario_forzado(rng, forzados) or rng.choices(ESCENARIOS, weights=pesos)[0]
            s.tickets.append(_ticket(ctx, s.base, e, d, etiqueta, s.serv_info, s.grupos_por_nivel, s.miembros_grupo,
                                     s.pol_cliente, s.horas_sla, s.pol_default, s.externos, s.internos,
                                     s.proyectos_cliente, s.contratos, s.numeros, PREFIJOS, s.ahora, s.meta))


def _fechas_graves(s) -> list[tuple[date, str, str]]:
    """3-5 incidentes graves al año: (día, título, escenario)."""
    ctx, rng = s.ctx, s.rng
    graves = []
    for anio in range(ctx.inicio.year, s.hoy.year + 1):
        for _k in range(rng.randint(3, 5)):
            d = ctx.fecha(max(date(anio, 1, 1), ctx.inicio), min(date(anio, 12, 31), s.hoy - timedelta(days=3)))
            t, esc = rng.choice(INCIDENTES_GRAVES)
            graves.append((d, t, esc))
    return graves


def _esperado(s, d: date, i: int, graves_por_dia: dict) -> tuple[float, str | None, tuple]:
    """Tickets esperados ese día (crecimiento × estacionalidad × día de la semana × rupturas) y su etiqueta."""
    base_mes = 45 + 105 * (i / max(s.dias, 1))                 # crecimiento de la empresa
    esperado = base_mes / 21.7 * ESTACIONALIDAD[d.month] * DIA_SEMANA[d.weekday()] * (TICKETS_OBJETIVO / 11_500)
    etiqueta, forzados = None, ()
    for clave, desde, hasta, factor, escs in RUPTURAS:
        if desde <= d <= hasta:
            esperado *= factor
            etiqueta, forzados = clave, escs
    if d in graves_por_dia:
        esperado *= 2.5
        etiqueta, forzados = "incidente_grave", (graves_por_dia[d],)
    return esperado, etiqueta, forzados


def _escenario_forzado(rng, forzados: tuple):
    """En días de ruptura, el 60 % de los tickets son de sus escenarios."""
    if not forzados or rng.random() >= 0.6:
        return None
    clave = rng.choice(forzados)
    return next(x for x in ESCENARIOS if x["clave"] == clave)


def _incidentes_graves(s) -> None:
    """Cabecera de cada incidente grave y enlace de los tickets de su escenario ese día."""
    num = (s.db.execute(text("SELECT max(cast(substr(number, 3) AS integer)) FROM sd_major_incidents "
                             "WHERE organization_id = :o AND number ~ '^MI[0-9]+$'"), {"o": s.ctx.org_id}).scalar() or 0) + 1
    del_dia: dict[date, list[int]] = {}
    for n, m in enumerate(s.meta):
        del_dia.setdefault(m["dia"], []).append(n)
    s.lideres = [p for p in s.base.personas if p.rol in ("team_lead", "admin")] or s.base.personas
    s.filas_mi = []
    for d, titulo, esc in sorted(s.graves):
        s.filas_mi.append(_incidente_grave(s, d, titulo, num))
        num += 1
        for n in del_dia.get(d, []):
            if s.meta[n]["escenario"] == esc:
                s.tickets[n]["major_incident_id"] = s.filas_mi[-1]["id"]
    s.r.insertar(M("sd_major_incidents"), s.filas_mi)


def _incidente_grave(s, d: date, titulo: str, num: int) -> dict:
    rng = s.rng
    mid = _uid()
    declarado = _medianoche(d) + timedelta(hours=rng.randint(8, 11))
    resuelto = declarado + timedelta(minutes=rng.randint(90, 600))
    return dict(
        id=mid, number=f"MI{num:04d}", title=f"{titulo} ({d.strftime('%d/%m/%Y')})",
        status="closed" if d < s.hoy - timedelta(days=7) else "resolved",
        severity=rng.choice(("P1", "P1", "P2")), declared_at=declarado, resolved_at=resuelto,
        incident_commander_id=rng.choice(s.lideres).id, communication_lead_id=rng.choice(s.lideres).id,
        impact_statement=f"{titulo}. Afectados usuarios de varias sedes y clientes; "
                         f"{rng.randint(20, 400)} usuarios sin servicio.",
        resolution_summary="Servicio restablecido; causa raíz analizada en el problema asociado.",
        timeline="\n".join([
            f"{declarado:%H:%M} Primeros avisos en el service desk y alertas de monitorización",
            f"{declarado + timedelta(minutes=12):%H:%M} Declarado incidente grave; sala de crisis",
            f"{declarado + timedelta(minutes=30):%H:%M} Primera comunicación a clientes y página de estado",
            f"{declarado + timedelta(minutes=rng.randint(45, 80)):%H:%M} Causa identificada; mitigación en curso",
            f"{resuelto:%H:%M} Servicio restablecido y verificado"]),
        notifications_sent=rng.randint(3, 12), created_at=declarado, updated_at=resuelto)


def _guardar_tickets(s) -> None:
    s.r.insertar(M("sd_tickets"), s.tickets)
    s.ctx.registrar("tickets", [t["id"] for t in s.tickets])


# ── Conversación, imputaciones, vigilantes, aprobaciones y aprendizaje ────────
def _detalle_de_tickets(s) -> None:
    s.comentarios, eventos, tiempos, vigilantes, aprobaciones, feedback = [], [], [], [], [], []
    desde_eventos = s.hoy - timedelta(days=730)
    for t, m in zip(s.tickets, s.meta, strict=True):
        _conversacion(s.ctx, t, m, s.comentarios, eventos if t["created_at"].date() >= desde_eventos else [])
        tiempos += _tiempos(s, t, m)
        vigilantes += _vigilantes(s, t, m)
        aprobaciones += _aprobacion(s, t, m)
        feedback += _feedback(s, t, m)
    # El estado de aprobación sale de la aprobación sembrada (después de insertar los tickets).
    pendientes_ap = [{"tid": t["id"], "st": t["approval_status"]} for t in s.tickets if t.get("approval_status")]
    if pendientes_ap:
        s.db.execute(text("UPDATE sd_tickets SET approval_status = :st WHERE id = :tid"), pendientes_ap)
    for tabla, filas in (("sd_ticket_comments", s.comentarios), ("sd_ticket_events", eventos),
                         ("sd_ticket_time_logs", tiempos), ("sd_ticket_watchers", vigilantes),
                         ("sd_ticket_approvals", aprobaciones), ("sd_routing_feedback", feedback)):
        s.r.insertar(M(tabla), filas)


def _tiempos(s, t: dict, m: dict) -> list[dict]:
    """El tiempo dedicado, en 1-3 imputaciones del agente."""
    if not (t["time_spent_minutes"] and t["assigned_to_user_id"]):
        return []
    rng = s.rng
    filas, restante = [], t["time_spent_minutes"]
    partes = rng.randint(1, 3)
    for k in range(partes):
        minutos = restante if k == partes - 1 else max(5, int(restante * rng.uniform(0.2, 0.6)))
        restante -= minutos
        if minutos <= 0:
            break
        filas.append(dict(ticket_id=t["id"], user_id=t["assigned_to_user_id"], minutes=minutos,
                          description=rng.choice(TAREAS_DE_TIEMPO), billable=bool(t["client_id"]) and m["externo"],
                          logged_at=m["fin"] - timedelta(minutes=rng.randint(0, 600))
                          if m["fin"] else t["created_at"] + timedelta(hours=2)))
    return filas


def _vigilantes(s, t: dict, m: dict) -> list[dict]:
    if s.rng.random() >= 0.35:
        return []
    elegidos = s.rng.sample(m["companeros"], min(len(m["companeros"]), s.rng.randint(1, 2)))
    return [dict(ticket_id=t["id"], user_id=p.id, created_at=t["created_at"] + timedelta(minutes=30))
            for p in elegidos if p.id != t["assigned_to_user_id"]]


def _aprobacion(s, t: dict, m: dict) -> list[dict]:
    """Servicios con aprobación: aprobada (88 %), rechazada o pendiente si el ticket es nuevo."""
    if not m["aprobacion"]:
        return []
    rng = s.rng
    estado = "approved" if rng.random() < 0.88 else "rejected"
    if t["status"] == "new":
        estado = "pending"
    decidida = estado != "pending"
    dec = t["created_at"] + timedelta(hours=rng.uniform(0.5, 30))
    aprobador = rng.choice(s.aprobadores).id
    t["approval_status"] = estado
    return [dict(ticket_id=t["id"], approver_user_id=aprobador, status=estado, comment=COMENTARIO_APROBACION[estado],
                 decided_by_user_id=aprobador if decidida else None, decided_at=dec if decidida else None,
                 created_at=t["created_at"])]


def _feedback(s, t: dict, m: dict) -> list[dict]:
    """Resultado del enrutado (aprendizaje del ML de asignación): resueltos de los tres últimos años."""
    if t["status"] not in ("resolved", "closed") or not t["assigned_to_user_id"] or t["created_at"].year < s.hoy.year - 3:
        return []
    return [dict(ticket_id=t["id"], assigned_agent_id=t["assigned_to_user_id"], ticket_type=t["ticket_type"],
                 category_id=m["categoria"], priority=t["priority"], support_level=t["support_level"],
                 resolution_minutes=t["resolution_minutes"], csat_score=t["csat_score"], reopened=m["reabierto"],
                 routed_at=t["created_at"], outcome_recorded_at=t["resolved_at"])]


def _enlaces_y_fusiones(s) -> None:
    """Tickets del mismo escenario y cliente con dos días o menos: enlazados o fusionados."""
    rng = s.rng
    enlaces, fusiones = [], []
    por_clave: dict[tuple, list[dict]] = {}
    for t, m in zip(s.tickets, s.meta, strict=True):
        por_clave.setdefault((m["escenario"], t["client_id"]), []).append(t)
    for lista in por_clave.values():
        for ta, tb in zip(lista, lista[1:], strict=False):
            if (tb["created_at"] - ta["created_at"]).days > 2 or rng.random() >= 0.5:
                continue
            despues = tb["created_at"] + timedelta(hours=1)
            if rng.random() < 0.25 and tb["status"] in ("closed", "cancelled"):
                fusiones.append(dict(primary_id=ta["id"], merged_id=tb["id"],
                                     reason="Mismo problema notificado dos veces por el cliente",
                                     merged_by_user=ta["assigned_to_user_id"], merged_at=despues))
            else:
                enlaces.append(dict(source_id=tb["id"], target_id=ta["id"],
                                    link_type=rng.choice(("relates_to", "duplicates", "caused_by")),
                                    created_at=despues, created_by=tb["assigned_to_user_id"]))
    s.r.insertar(M("sd_ticket_links"), enlaces)
    s.r.insertar(M("sd_ticket_merges"), fusiones)


# ── Problemas y errores conocidos ─────────────────────────────────────────────
def _problemas(s) -> None:
    """Un problema por escenario recurrente (≥ 4 incidentes en dos meses, al 55 %), con su error conocido."""
    s.num_prb = siguiente_numero(s.db, s.ctx, "sd_problems", "number", "PRB")
    s.problemas, s.enlaces_p, s.errores, s.errores_t, upd = [], [], [], [], []
    grupos_inc: dict[tuple, list[int]] = {}
    for n, (t, m) in enumerate(zip(s.tickets, s.meta, strict=True)):
        if t["ticket_type"] == "incident":
            grupos_inc.setdefault((m["escenario"], m["dia"].year, (m["dia"].month - 1) // 2), []).append(n)
    s.responsables = [p for p in s.base.personas if p.rol in ("team_lead", "admin", "pm")] or s.base.personas
    for (esc, _anio, _bimestre), lista in sorted(grupos_inc.items(), key=lambda kv: (kv[0][1], kv[0][2], kv[0][0])):
        if len(lista) < 4 or s.rng.random() > 0.55:
            continue
        upd += _problema(s, next(x for x in ESCENARIOS if x["clave"] == esc), lista)
    for tabla, filas in (("sd_problems", s.problemas), ("sd_incident_to_problem", s.enlaces_p),
                         ("sd_known_errors", s.errores), ("sd_known_error_tickets", s.errores_t)):
        s.r.insertar(M(tabla), filas)
    if upd:
        s.db.execute(text("UPDATE sd_tickets SET problem_id = :pid WHERE id = :tid"), upd)


def _problema(s, e: dict, lista: list[int]) -> list[dict]:
    """El problema, sus enlaces con incidentes y su error conocido. Devuelve los tickets a marcar."""
    rng = s.rng
    primero = s.tickets[lista[0]]
    creado = primero["created_at"] + timedelta(days=rng.randint(1, 5))
    if creado.date() > s.hoy:
        return []
    edad = (s.hoy - creado.date()).days
    estado = "closed" if edad > 120 else "resolved" if edad > 60 else rng.choice(("known_error", "investigating", "open"))
    analizado = estado != "open"
    pid = _uid()
    resuelto = creado + timedelta(days=rng.randint(10, 60)) if estado in ("closed", "resolved") else None
    prob = dict(id=pid, number=f"PRB-{s.num_prb:04d}", title=f"Recurrente: {primero['title']}"[:500],
                description=f"{len(lista)} incidencias parecidas en dos meses ({e['servicio']}). "
                            f"Se abre problema para buscar la causa raíz.",
                status=estado, priority=rng.choice(("p2_high", "p3_medium", "p3_medium")),
                root_cause=e["resol"] if analizado else None,
                workaround=e["conv"][-1][1].replace("{", "").replace("}", "")[:900] if analizado else None,
                fix_description="Corrección definitiva desplegada mediante cambio." if resuelto else None,
                rca_type=e["causa"], rca_template=rng.choice(("5_whys", "fishbone", "timeline")),
                auto_detected=rng.random() < 0.3, affected_services_json=_js([e["servicio"]]),
                investigation_started_at=creado + timedelta(hours=4), rca_due_date=creado + timedelta(days=15),
                rca_approved_by=rng.choice(s.responsables).id if resuelto else None,
                rca_approved_at=resuelto - timedelta(days=2) if resuelto else None,
                kedb_published_at=creado + timedelta(days=7) if analizado else None,
                kedb_effectiveness_score=round(rng.uniform(0.4, 0.95), 2) if analizado else None,
                project_id=primero["project_id"], owner_user_id=rng.choice(s.responsables).id,
                resolved_at=resuelto, created_at=creado, updated_at=resuelto or creado + timedelta(days=3))
    s.problemas.append(prob)
    s.num_prb += 1
    enlaces = []
    for n in lista[:15]:
        t = s.tickets[n]
        enlaces.append((_uid(), t["id"]))
        s.enlaces_p.append(dict(id=enlaces[-1][0], problem_id=pid, ticket_id=t["id"], is_causal=n == lista[0],
                                notes="Mismo síntoma y servicio", linked_by=prob["owner_user_id"],
                                linked_at=max(creado, t["created_at"])))
    if estado in ("known_error", "resolved", "closed"):
        _error_conocido(s, e, prob, enlaces, creado, edad)
    return [{"tid": tid, "pid": pid} for _lid, tid in enlaces]


def _error_conocido(s, e: dict, prob: dict, enlaces: list[tuple], creado: datetime, edad: int) -> None:
    kid = _uid()
    publicado = creado + timedelta(days=7)
    s.errores.append(dict(id=kid, problem_id=prob["id"], title=f"Error conocido: {e['servicio']} — {e['resol'][:120]}",
                          description=e["desc"].format(**_huecos(s.ctx, s.base, None, None))[:2000],
                          workaround=e["conv"][-1][1].format(**_huecos(s.ctx, s.base, None, None)),
                          root_cause=e["resol"], rca_type=e["causa"], affects_json=_js([e["servicio"]]),
                          category_id=s.serv_info[e["servicio"]]["categoria"],
                          published_by=prob["owner_user_id"], published_at=publicado,
                          reviewed_at=creado + timedelta(days=90) if edad > 90 else None,
                          effectiveness_score=prob["kedb_effectiveness_score"],
                          is_active=prob["status"] != "closed", created_at=publicado,
                          updated_at=creado + timedelta(days=8)))
    s.errores_t += [dict(known_error_id=kid, ticket_id=tid, incident_link_id=lid, created_at=publicado)
                    for lid, tid in enlaces]


# ── Cambios con CAB ───────────────────────────────────────────────────────────
def _cambios(s) -> None:
    rng = s.rng
    s.modelos = [_modelo_estandar(s, nombre, desc, proc, riesgo) for nombre, desc, proc, riesgo in MOD_CAMBIOS_ESTANDAR]
    s.r.insertar(M("sd_standard_change_models"), s.modelos)
    s.num_chg = (s.db.execute(text("SELECT max(cast(substr(number, 4) AS integer)) FROM sd_change_requests "
                                   "WHERE organization_id = :o AND number ~ '^CHG[0-9]+$'"),
                              {"o": s.ctx.org_id}).scalar() or 0) + 1
    s.problemas_resueltos = [p for p in s.problemas if p["resolved_at"]]
    s.tecnicos = s.base.de_departamento(r"infraestructura|backend|ciberseguridad|soporte") or s.base.personas
    s.cambios = []
    for _i in range(s.dias // 2):
        d = s.ctx.inicio + timedelta(days=rng.randint(0, s.dias))
        if d.weekday() < 5:
            s.cambios.append(_cambio(s, d))
    s.r.insertar(M("sd_change_requests"), s.cambios)
    for mod in s.modelos:
        s.db.execute(text("UPDATE sd_standard_change_models SET use_count = :u, success_count = :s, failure_count = :f "
                          "WHERE id = :i"), {"u": mod["use_count"], "s": mod["success_count"], "f": mod["failure_count"],
                                             "i": mod["id"]})


def _modelo_estandar(s, nombre: str, desc: str, proc: str, riesgo: str) -> dict:
    rng = s.rng
    aprobado = _al_principio(s, 400)
    return dict(id=_uid(), name=nombre, description=desc, procedure=proc,
                rollback_plan="Volver a la instantánea o versión anterior.",
                test_plan="Pruebas de humo y revisión de monitorización 30 minutos.", max_risk=riesgo,
                status="approved", is_active=True, proposed_by=rng.choice(s.base.personas).id,
                approved_by=rng.choice(s.responsables).id, approved_at=aprobado, review_interval_days=365,
                next_review_at=_medianoche(s.hoy + timedelta(days=rng.randint(20, 300))),
                use_count=0, success_count=0, failure_count=0, created_at=aprobado, updated_at=aprobado)


def _titulo_de_cambio(s, tipo: str) -> tuple[dict | None, str, str]:
    """(modelo estándar o None, título, riesgo) según el tipo de cambio."""
    rng = s.rng
    if tipo == "standard":
        mod = rng.choice(s.modelos)
        mod["use_count"] += 1
        return mod, mod["name"], mod["max_risk"]
    plantilla_, riesgo = rng.choice(CAMBIOS_NORMALES)
    titulo = plantilla_.format(app=rng.choice(APPS), sede=rng.choice(SEDES))
    if tipo == "emergency":
        return None, f"Urgente: {titulo}", "high"
    return None, titulo, riesgo


def _estado_de_cambio(s, edad: int, mod: dict | None) -> str:
    """Los de hace más de 25 días, cerrados (90 % con éxito); los recientes, en cualquier punto del ciclo."""
    rng = s.rng
    if edad <= 25:
        return rng.choice(("submitted", "cab_review", "approved", "scheduled", "in_progress", "implemented",
                           "post_review", "draft"))
    estado = rng.choices(("closed_success", "closed_failed", "cancelled"), weights=(90, 5, 5))[0]
    contador = {"closed_success": "success_count", "closed_failed": "failure_count"}.get(estado)
    if mod and contador:
        mod[contador] += 1
    return estado


def _cambio(s, d: date) -> dict:
    rng = s.rng
    tipo = rng.choices(("standard", "normal", "emergency"), weights=(60, 35, 5))[0]
    creado = _medianoche(d) + timedelta(hours=rng.randint(8, 17))
    mod, titulo, riesgo = _titulo_de_cambio(s, tipo)
    inicio_p = creado + timedelta(days=(1 if tipo == "emergency" else rng.randint(3, 15)), hours=rng.randint(10, 14))
    fin_p = inicio_p + timedelta(hours=rng.choice((1, 2, 4, 6)))
    estado = _estado_de_cambio(s, (s.hoy - d).days, mod)
    hecho = estado in ("closed_success", "closed_failed", "implemented", "post_review")
    aprobado = estado not in ("draft", "submitted", "cab_review", "cancelled")
    cab = tipo == "normal"
    responsable = rng.choice(s.tecnicos)
    fila = dict(
        number=f"CHG{s.num_chg:05d}", title=titulo[:500],
        description=f"{titulo}. Solicitado por el área de {rng.choice(AREAS).lower()}; afecta a "
                    f"{rng.choice(APPS)} en {rng.choice(SEDES)}.",
        change_type=tipo, status=estado, risk=riesgo, priority=PRIORIDAD_DE_CAMBIO[tipo],
        planned_start=inicio_p, planned_end=fin_p,
        actual_start=inicio_p + timedelta(minutes=rng.randint(-5, 30)) if hecho else None,
        actual_end=fin_p + timedelta(minutes=rng.randint(-30, 90)) if hecho else None,
        implementation_plan=(mod or {}).get("procedure") or "1. Copia previa. 2. Aplicar cambio en ventana. "
                                                          "3. Verificación funcional. 4. Comunicación.",
        rollback_plan="Restaurar copia previa y revertir la configuración (30 min).",
        test_plan="Pruebas de humo y validación del usuario clave.",
        business_justification=rng.choice(JUSTIFICACIONES),
        impact_description=f"Parada estimada de {rng.choice((0, 0, 15, 30, 60))} minutos fuera de horario.",
        downtime_minutes=rng.choice((0, 0, 15, 30, 60)), requester_id=rng.choice(s.base.personas).id,
        owner_id=responsable.id, implementer_id=responsable.id,
        approver_id=rng.choice(s.responsables).id if tipo != "standard" else None,
        approved_at=creado + timedelta(days=1) if aprobado else None,
        approved_by=rng.choice(s.responsables).id if aprobado and tipo != "standard" else None,
        rejected_reason=None, auto_risk_score=round(RIESGO_BASE[riesgo] + rng.uniform(-10, 10), 1),
        cab_quorum=3 if cab else None,
        cab_meeting_at=creado + timedelta(days=rng.randint(1, 6), hours=2) if cab else None,
        cab_agenda=f"Revisión de riesgo, plan de vuelta atrás y ventana de «{titulo[:80]}»" if cab else None,
        standard_model_id=mod["id"] if mod else None,
        related_problem_id=rng.choice(s.problemas_resueltos)["id"] if s.problemas_resueltos and cab
        and rng.random() < 0.2 else None,
        created_at=creado, updated_at=fin_p if hecho else creado)
    s.num_chg += 1
    return fila


def _bloqueos_de_cambios(s) -> None:
    """Congelaciones pasadas (cierre de año y auditorías), apagadas."""
    inicio, hoy = s.ctx.inicio, s.hoy
    s.r.insertar(M("sd_change_blackouts"), [
        dict(name=f"Congelación de cambios · cierre de año {a}", reason="Cierre contable y campaña de Navidad",
             start_at=datetime(a, 12, 15, tzinfo=UTC), end_at=datetime(a + 1, 1, 8, tzinfo=UTC), is_active=False,
             created_at=datetime(a, 11, 1, tzinfo=UTC))
        for a in range(inicio.year, hoy.year) if date(a + 1, 1, 8) < hoy] + [
        dict(name=f"Congelación por auditoría {a}", reason="Auditoría externa de certificación",
             start_at=datetime(a, 5, 10, tzinfo=UTC), end_at=datetime(a, 5, 20, tzinfo=UTC), is_active=False,
             created_at=datetime(a, 4, 1, tzinfo=UTC))
        for a in range(inicio.year + 1, hoy.year)])


# ── Guardias, anuncios, canales, asistente y automatismos ─────────────────────
def _guardias(s) -> None:
    guardias, entradas = [], []
    for nombre, (gid, _nivel) in s.grupos.items():
        sid = _uid()
        guardias.append(dict(id=sid, name=f"Guardia {nombre}", group_id=gid, rotation="weekly", timezone="Europe/Madrid",
                             is_active=True, description=f"Rotación semanal de lunes a lunes del grupo {nombre}",
                             created_at=_medianoche(s.ctx.inicio)))
        entradas += _turnos(s, sid, s.miembros_grupo.get(gid, []))
    s.r.insertar(M("sd_oncall_schedules"), guardias)
    s.r.insertar(M("sd_oncall_entries"), entradas)


def _turnos(s, sid: str, miembros: list) -> list[dict]:
    """Rotación semanal entre los miembros en plantilla cada lunes, de la primera semana a dentro de 4."""
    filas = []
    lunes = s.ctx.inicio - timedelta(days=s.ctx.inicio.weekday())
    k = 0
    while lunes <= s.hoy + timedelta(days=28):
        gente = [p for p in miembros if p.activa_en(lunes)] or miembros
        if gente:
            ini = _medianoche(lunes) + timedelta(hours=8)
            filas.append(dict(schedule_id=sid, user_id=gente[k % len(gente)].id, start_dt=ini,
                              end_dt=ini + timedelta(days=7),
                              notes=None if s.rng.random() < 0.9 else "Cambio de turno acordado con el equipo",
                              created_at=ini - timedelta(days=30)))
        lunes += timedelta(days=7)
        k += 1
    return filas


def _anuncios(s) -> None:
    rng = s.rng
    anuncios = []
    for d, titulo, _ in sorted(s.graves):
        ini = _medianoche(d) + timedelta(hours=9)
        anuncios.append(dict(title=f"Incidencia: {titulo}", body="Estamos trabajando para restablecer el servicio. "
                             "Les mantendremos informados por esta vía.", type="incident", is_active=False,
                             show_to_clients=True, starts_at=ini, ends_at=ini + timedelta(hours=8),
                             created_by=rng.choice(s.lideres).id, created_at=ini))
    anuncios += [dict(title=f"Mantenimiento programado: {c['title'][:150]}",
                      body=f"El {c['planned_start']:%d/%m/%Y} de {c['planned_start']:%H:%M} a "
                           f"{c['planned_end']:%H:%M} puede haber cortes breves.", type="maintenance",
                      is_active=False, show_to_clients=True, starts_at=c["planned_start"] - timedelta(days=3),
                      ends_at=c["planned_end"], created_by=c["owner_id"], created_at=c["planned_start"] - timedelta(days=4))
                 for c in s.cambios[::25] if c["planned_start"].date() < s.hoy]
    anuncios.append(dict(title="Nuevo horario del service desk en Navidad", body="Del 24 de diciembre al 6 de enero "
                         "atendemos de 9 a 15 h; los P1 siguen 24x7.", type="info", is_active=True, show_to_clients=True,
                         starts_at=s.ahora - timedelta(days=2), ends_at=s.ahora + timedelta(days=30),
                         created_by=rng.choice(s.lideres).id, created_at=s.ahora - timedelta(days=2)))
    s.r.insertar(M("sd_announcements"), anuncios)


def _canales(s) -> None:
    """Chat en vivo y WhatsApp de los tickets que entraron por ahí; correo entrante de los de correo."""
    s.convs, s.mensajes, s.entrantes = [], [], []
    for n, (t, m) in enumerate(zip(s.tickets, s.meta, strict=True)):
        if t["source"] in ("livechat", "whatsapp") and t["requester_client_id"]:
            _chat(s, n, t)
        elif t["source"] == "email":
            _correo(s, t, m)
    s.r.insertar(M("sd_channel_conversations"), s.convs)
    s.r.insertar(M("sd_channel_messages"), s.mensajes)
    s.r.insertar(M("sd_inbound_messages"), s.entrantes)


def _chat(s, n: int, t: dict) -> None:
    rng = s.rng
    canal = t["source"]
    whatsapp = canal == "whatsapp"
    cid = _uid()
    ini = t["created_at"] - timedelta(minutes=rng.randint(2, 15))
    cerrada = t["status"] in ("resolved", "closed", "cancelled")
    s.convs.append(dict(id=cid, channel=canal, external_id=f"+34 6{rng.randint(10_000_000, 99_999_999)}"
                        if whatsapp else f"sesion-{n}", ticket_id=t["id"],
                        client_user_id=t["requester_client_id"], language=t["language"],
                        status="closed" if cerrada else "agent", assigned_user_id=t["assigned_to_user_id"],
                        last_message_at=t["created_at"] + timedelta(minutes=20), last_inbound_at=ini,
                        agent_read_at=t["created_at"] + timedelta(minutes=20), created_at=ini))
    for k, (dirc, autor, cuerpo) in enumerate([
        ("in", "customer", f"Hola, {t['title'][0].lower()}{t['title'][1:]}"),
        ("out", "bot", "Hola, soy el asistente. ¿Ha probado a cerrar sesión y volver a entrar? Si no se "
                       "resuelve, le paso con una persona."),
        ("in", "customer", "Sí, ya lo he probado. Prefiero hablar con alguien."),
        ("out", "system", f"Se ha creado el ticket {t['number']}. Le atiende un agente."),
        ("out", "agent", "Buenas, ya estoy con ello. Le escribo en cuanto tenga novedades."),
    ]):
        s.mensajes.append(dict(conversation_id=cid, direction=dirc, author_type=autor,
                               author_user_id=t["assigned_to_user_id"] if autor == "agent" else None, body=cuerpo,
                               external_message_id=f"wamid.{uuid.uuid4().hex[:20]}" if whatsapp else None,
                               language=t["language"], delivery_status="read" if dirc == "out" else None,
                               created_at=ini + timedelta(minutes=k * 2)))


def _correo(s, t: dict, m: dict) -> None:
    rng = s.rng
    s.entrantes.append(dict(message_id=f"<{uuid.uuid4().hex}@correo.example.com>", channel="email",
                            sender=m["correo"], ticket_id=t["id"], outcome="created",
                            received_at=t["created_at"] - timedelta(minutes=1)))
    if rng.random() < 0.4:
        s.entrantes.append(dict(message_id=f"<{uuid.uuid4().hex}@correo.example.com>", channel="email",
                                sender=m["correo"], ticket_id=t["id"], outcome="commented",
                                received_at=t["created_at"] + timedelta(hours=rng.randint(2, 40))))
    if rng.random() < 0.05:
        s.entrantes.append(dict(message_id=f"<{uuid.uuid4().hex}@boletines.example.com>", channel="email",
                                sender="boletin@boletines.example.com", ticket_id=None, outcome="ignored",
                                reason="Respuesta automática / fuera de la oficina",
                                received_at=t["created_at"] + timedelta(hours=1)))


def _asistente_del_portal(s) -> None:
    """Acciones que los clientes pidieron al asistente del portal (uno de cada 20 tickets)."""
    rng = s.rng
    acciones = []
    for t in s.tickets[::20]:
        if t["requester_client_id"]:
            acc = rng.choice(("consultar_estado", "crear_ticket", "anadir_comentario", "reabrir_ticket"))
            acciones.append(dict(client_user_id=t["requester_client_id"], action=acc,
                                 params_json=_js({"numero": t["number"]}), status=rng.choice(("done", "done", "done", "rejected")),
                                 result_json=_js({"numero": t["number"], "estado": t["status"]}),
                                 engine=rng.choice(("reglas", "ia")), created_at=t["created_at"] + timedelta(hours=3),
                                 decided_at=t["created_at"] + timedelta(hours=3, seconds=4)))
    s.r.insertar(M("sd_portal_assistant_actions"), acciones)


def _automatismos(s) -> None:
    """Automatismos (apagados) y su historial de ejecuciones desde 2021."""
    rng = s.rng
    playbooks = [dict(id=_uid(), name=n, playbook_type=t, description=d, steps_json=_js(pasos),
                      conditions_json=_js(cond), is_active=False, success_count=0, failure_count=0,
                      created_at=_al_principio(s, 900))
                 for n, t, d, pasos, cond in PLAYBOOKS]
    ejec = []
    for t, m in zip(s.tickets, s.meta, strict=True):
        k = PLAYBOOK_DE_ESCENARIO.get(m["escenario"])
        if k is None or t["created_at"].year < 2021 or rng.random() > 0.3:
            continue
        pb = playbooks[k]
        ok = rng.random() < 0.82
        pb["success_count" if ok else "failure_count"] += 1
        ejec.append(dict(ticket_id=t["id"], playbook_type=pb["playbook_type"], status="success" if ok else "failed",
                         confidence_score=round(rng.uniform(0.6, 0.98), 2),
                         resolution_note=f"{pb['name']}: completado" if ok else None,
                         error_message=None if ok else "La verificación posterior no fue satisfactoria",
                         executed_at=t["created_at"] + timedelta(minutes=3), triggered_by="regla",
                         mode=rng.choice(("auto", "suggest")), playbook_id=pb["id"], action=pb["playbook_type"],
                         actions_json=_js(json.loads(pb["steps_json"]))))
    s.r.insertar(M("sd_autonomous_playbooks"), playbooks)
    s.r.insertar(M("sd_autonomous_playbook_executions"), ejec)


def _numeracion(s) -> None:
    """La numeración común al día con lo sembrado."""
    for pre in ("INC", "REQ", "CHG", "PRB", "QST"):
        ajustar_numeracion(s.db, s.ctx, "sd_tickets", "number", pre)
    ajustar_numeracion(s.db, s.ctx, "sd_problems", "number", "PRB")
    for entidad, tabla, pre in (("itsm_change", "sd_change_requests", "CHG"), ("major_incident", "sd_major_incidents", "MI")):
        s.db.execute(text(f"UPDATE numbering_sequences SET current_value = greatest(coalesce(current_value, 0), "  # noqa: S608 (tabla fija)
                          f"(SELECT coalesce(max(cast(substr(number, :n) AS integer)), 0) FROM {tabla} "
                          f"WHERE organization_id = :o AND number ~ :p)) WHERE organization_id = :o AND entity = :e"),
                     {"n": len(pre) + 1, "o": s.ctx.org_id, "p": f"^{pre}[0-9]+$", "e": entidad})


# ── Auxiliares ────────────────────────────────────────────────────────────────
def _poisson(rng, lam: float) -> int:
    if lam <= 0:
        return 0
    if lam > 30:
        return max(0, int(rng.gauss(lam, math.sqrt(lam)) + 0.5))
    limite, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limite:
            return k
        k += 1


def _sigue_abierto(rng, minutos_desde_alta: float) -> bool:
    """Cola viva realista: parte de lo del último mes sigue abierto y queda una cola larga antigua
    (pendiente de terceros o del cliente)."""
    dias = minutos_desde_alta / 1440
    if dias < 7:
        return rng.random() < 0.55
    if dias < 30:
        return rng.random() < 0.18
    if dias < 120:
        return rng.random() < 0.02
    return rng.random() < 0.002


def _huecos(ctx, base, cliente, persona) -> dict:
    rng = ctx.rng
    return dict(app=rng.choice(APPS), sede=rng.choice(SEDES), error=rng.choice(ERRORES),
                persona=persona or ctx.nombre_persona(), soft=rng.choice(SOFTWARE), area=rng.choice(AREAS),
                mejora=rng.choice(MEJORAS), n=rng.randint(15, 90), hora=f"{rng.randint(7, 18)}:{rng.choice(('00', '15', '30', '45'))}",
                cliente=cliente or "")


def _canal(ctx, anio: int) -> str:
    epoca = max(a for a in CANALES_POR_EPOCA if a <= max(anio, 2016))
    pesos = CANALES_POR_EPOCA[epoca]
    return ctx.rng.choices(list(pesos), weights=list(pesos.values()))[0]


def _ticket(ctx, base, e, d, etiqueta, serv_info, grupos_por_nivel, miembros_grupo, pol_cliente, horas_sla,
            pol_default, externos, internos, proyectos_cliente, contratos, numeros, prefijos, ahora, meta) -> dict:
    rng = ctx.rng
    si = serv_info[e["servicio"]]
    tipo = si["tipo"]
    # Solicitante: cliente externo (70 %) o interno
    externo = rng.random() < 0.7 and externos
    cliente = None
    clientes_vivos = [c for c in (externos if externo else internos) if c.alta <= d] or (externos if externo else internos)
    if clientes_vivos:
        cliente = rng.choice(clientes_vivos)
    contacto = rng.choice(base.contactos_portal.get(cliente.id, [(None, None)])) if cliente else (None, None)
    plantilla_viva = base.activas(d) or base.personas
    solicitante_int = rng.choice(plantilla_viva) if not externo or not contacto[0] else None
    proyecto = None
    if cliente:
        vivos = [p for p in proyectos_cliente.get(cliente.id, []) if p.inicio <= d <= p.fin + timedelta(days=180)]
        proyecto = rng.choice(vivos) if vivos else None
    # Prioridad: la del servicio con dispersión
    prios = ["p1_critical", "p2_high", "p3_medium", "p4_low"]
    k = prios.index(si["prioridad"])
    k = min(3, max(0, k + rng.choices((-1, 0, 0, 0, 1), k=1)[0]))
    if etiqueta == "incidente_grave":
        k = min(k, 1)
    prioridad = prios[k]
    nivel = si["nivel"]
    escalado = rng.random() < (0.18 if nivel == "l1" else 0.08)
    nivel_final = {"l1": "l2", "l2": "l3", "l3": "l3"}[nivel] if escalado else nivel
    gid = rng.choice(grupos_por_nivel.get(nivel_final) or [g for gs in grupos_por_nivel.values() for g in gs])
    agentes = [p for p in miembros_grupo.get(gid, []) if p.activa_en(d)] or miembros_grupo.get(gid, []) or plantilla_viva
    agente = rng.choice(agentes)
    pol = pol_cliente.get(cliente.id, pol_default) if cliente else pol_default
    resp_h, resol_h = horas_sla.get(pol, horas_sla[pol_default])[prioridad[:2]]
    creado = datetime.combine(d, datetime.min.time(), tzinfo=UTC) + timedelta(
        hours=rng.choices(range(24), weights=[1, 1, 1, 1, 1, 2, 4, 9, 14, 14, 13, 12, 8, 9, 11, 10, 8, 6, 3, 2, 2, 1, 1, 1])[0],
        minutes=rng.randint(0, 59))
    if creado > ahora - timedelta(minutes=30):
        creado = ahora - timedelta(minutes=rng.randint(30, 600))
    # Tiempos: escenario × prioridad × nivel × mejora anual × presión (rupturas)
    anios = (d - ctx.inicio).days / 365.25
    factor = (0.96 ** anios) * {"p1_critical": 0.35, "p2_high": 0.6, "p3_medium": 1.0, "p4_low": 1.6}[prioridad]
    factor *= 1.6 if escalado else 1.0
    factor *= 1.5 if etiqueta in ("teletrabajo_2020", "salida_erp_2023") else 1.0
    resol_min = max(5, int(rng.lognormvariate(math.log(e["mediana"] * factor), 0.7)))
    resp_min = max(1, int(rng.lognormvariate(math.log(max(resp_h * 60 * 0.35, 3)), 0.8)
                          * (1.6 if etiqueta else 1.0)))
    resp_min = min(resp_min, resol_min)
    abierto_hasta = (ahora - creado).total_seconds() / 60
    estado = "closed"
    resuelto = cerrado = primera = None
    if rng.random() < 0.03 and abierto_hasta > 60:
        estado = "cancelled"
        cerrado = creado + timedelta(minutes=min(resol_min, abierto_hasta - 1))
    elif resol_min < abierto_hasta and not _sigue_abierto(rng, abierto_hasta):
        resuelto = creado + timedelta(minutes=resol_min)
        estado = "closed" if (ahora - resuelto).days >= 5 else "resolved"
        cerrado = resuelto + timedelta(days=5) if estado == "closed" else None
    else:
        estado = rng.choice(("assigned", "in_progress", "in_progress", "pending_client", "pending_third", "new"))
    if resp_min < abierto_hasta and estado != "new":
        primera = creado + timedelta(minutes=resp_min)
    resp_due = creado + timedelta(hours=resp_h)
    resol_due = creado + timedelta(hours=resol_h)
    resp_inc = bool(primera and primera > resp_due) or (primera is None and ahora > resp_due and estado != "cancelled")
    resol_inc = bool(resuelto and resuelto > resol_due) or (resuelto is None and estado not in ("cancelled",)
                                                            and ahora > resol_due)
    abierto = estado not in ("resolved", "closed", "cancelled")
    huecos = _huecos(ctx, base, cliente.name if cliente else None, solicitante_int.nombre if solicitante_int else None)
    titulo = rng.choice(e["titulos"]).format(**huecos)
    titulo = titulo[0].upper() + titulo[1:]
    csat = None
    if estado in ("resolved", "closed") and rng.random() < 0.55:
        media = 4.5 - (1.6 if resol_inc else 0) - (0.5 if escalado else 0) - (0.4 if etiqueta else 0)
        csat = max(1, min(5, int(round(rng.gauss(media, 0.8)))))
    numero = f"{prefijos[tipo]}-{numeros[prefijos[tipo]]:04d}"
    numeros[prefijos[tipo]] += 1
    lang = "en" if cliente and rng.random() < 0.06 else "es"
    tid = _uid()
    t = dict(
        id=tid, number=numero, ticket_type=tipo, title=titulo[:500],
        description=e["desc"].format(**huecos), status=estado, priority=prioridad,
        urgency={"p1_critical": "critical", "p2_high": "high", "p3_medium": "medium", "p4_low": "low"}[prioridad],
        impact=rng.choice({"p1_critical": ("enterprise", "department"), "p2_high": ("department", "user"),
                           "p3_medium": ("user",), "p4_low": ("user", "minimal")}[prioridad]),
        support_level=nivel_final,
        requester_user_id=solicitante_int.id if solicitante_int else None,
        requester_client_id=contacto[0] if not solicitante_int else None,
        requester_name=solicitante_int.nombre if solicitante_int else contacto[1],
        requester_email=None,
        assigned_to_user_id=None if estado == "new" else agente.id, assigned_group_id=gid,
        project_id=proyecto.id if proyecto else None, client_id=cliente.id if cliente else None,
        contract_id=contratos.get(proyecto.id) if proyecto else None,
        service_item_id=si["id"], sla_policy_id=pol, sla_response_due=resp_due, sla_resolution_due=resol_due,
        sla_response_status=("breached" if resp_inc else "ok"),
        sla_resolution_status=("breached" if resol_inc else ("paused" if estado.startswith("pending") else
                                                               ("at_risk" if abierto and (resol_due - ahora).total_seconds() < 4 * 3600 else "ok"))),
        sla_pause_minutes=rng.randint(30, 600) if estado.startswith("pending") or rng.random() < 0.1 else 0,
        resolution=e["resol"] if resuelto else None, resolution_code=e["codigo"] if resuelto else (
            "cancelado_por_cliente" if estado == "cancelled" else None),
        resolution_text=e["conv"][-1][1].format(**huecos) if resuelto else None,
        root_cause=e["causa"] if resuelto else None,
        csat_score=csat, csat_comment=rng.choice(CSAT_COMENTARIOS[csat]) if csat and rng.random() < 0.5 else None,
        csat_requested_at=resuelto + timedelta(hours=1) if resuelto else None,
        time_spent_minutes=int(min(resol_min, rng.uniform(10, 120) * (2 if escalado else 1))) if not abierto else
        rng.randint(0, 60),
        first_response_at=primera, resolved_at=resuelto, closed_at=cerrado,
        first_response_minutes=resp_min if primera else None, resolution_minutes=resol_min if resuelto else None,
        sla_response_breached=resp_inc, sla_resolution_breached=resol_inc,
        group_assigned_at=creado + timedelta(minutes=2), ola_breached=resol_inc and rng.random() < 0.6,
        source=_canal(ctx, d.year), tags=f"anomalia:{etiqueta}" if etiqueta else None,
        language=lang, created_at=creado, updated_at=cerrado or resuelto or creado + timedelta(minutes=resp_min),
        created_by_user_id=(solicitante_int.id if solicitante_int else agente.id),
        auto_resolved=False,
    )
    companeros = miembros_grupo.get(gid, [])
    meta.append(dict(dia=d, escenario=e["clave"], e=e, huecos=huecos, agente=agente, escalado=escalado,
                     nivel_ini=nivel, fin=resuelto or cerrado, externo=bool(externo),
                     correo=ctx.email_de(t["requester_name"] or "usuario"), categoria=si["categoria"],
                     aprobacion=si["aprobacion"], reabierto=bool(resuelto) and rng.random() < 0.04,
                     companeros=companeros, grupos=grupos_por_nivel, solicitante_int=solicitante_int))
    return t


def _conversacion(ctx, t, m, comentarios, eventos) -> None:
    """Comentarios con sentido (los del escenario) y eventos ya procesados, repartidos en la vida del ticket."""
    e = m["e"]
    creado = t["created_at"]
    fin = m["fin"] or (creado + timedelta(hours=ctx.rng.randint(1, 48)))
    if fin <= creado:
        fin = creado + timedelta(minutes=30)
    pasos = _pasos(t, m, e)
    total = (fin - creado).total_seconds()
    actor_cli = t["requester_client_id"]
    actor_int = t["requester_user_id"]
    agente = t["assigned_to_user_id"]
    eventos.append(dict(ticket_id=t["id"], kind="created", data=_js({"source": t["source"], "number": t["number"]}),
                        actor_user_id=actor_int, actor_client_id=actor_cli, created_at=creado, processed_at=creado,
                        attempts=1))
    if agente:
        eventos.append(dict(ticket_id=t["id"], kind="assigned", data=_js({"to": "agente"}), actor_user_id=None,
                            created_at=creado + timedelta(minutes=3), processed_at=creado + timedelta(minutes=3),
                            attempts=1))
    if m["escalado"]:
        eventos.append(dict(ticket_id=t["id"], kind="group_assigned",
                            data=_js({"de": m["nivel_ini"], "a": t["support_level"]}), actor_user_id=agente,
                            created_at=creado + timedelta(seconds=total * 0.2), processed_at=creado + timedelta(seconds=total * 0.2),
                            attempts=1))
    for k, (autor, texto_) in enumerate(pasos):
        when = creado + timedelta(seconds=total * (k + 1) / (len(pasos) + 1))
        cuerpo = texto_.format(**m["huecos"])
        es_cliente = autor == "c"
        comentarios.append(dict(
            ticket_id=t["id"], body=cuerpo, is_public=autor != "n", is_solution=autor == "s",
            author_user_id=None if es_cliente and actor_cli else (actor_int if es_cliente else agente or m["agente"].id),
            author_client_id=actor_cli if es_cliente else None,
            author_name=t["requester_name"] if es_cliente else m["agente"].nombre, language=t["language"],
            created_at=when, updated_at=when))
        if autor in ("a", "s", "c"):
            eventos.append(dict(ticket_id=t["id"], kind="replied" if autor != "c" else "client_replied",
                                data=_js({"public": True}), actor_user_id=None if es_cliente else agente,
                                actor_client_id=actor_cli if es_cliente else None, created_at=when, processed_at=when,
                                attempts=1))
    _final(ctx, t, m, fin, comentarios, eventos)


def _pasos(t: dict, m: dict, e: dict) -> list[tuple[str, str]]:
    """Los pasos del escenario: a medias si sigue abierto, con la nota de escalado y la espera del cliente."""
    pasos = list(e["conv"])
    if not m["fin"]:   # abierto: la conversación va por la mitad
        pasos = [p for p in pasos if p[0] != "s"][: max(1, len(pasos) // 2)]
    if m["escalado"]:
        pasos.insert(1, ("n", f"Escalo a {t['support_level'].upper()}: requiere acceso y conocimiento que no tiene "
                              f"{m['nivel_ini'].upper()}."))
    if t["status"] == "pending_client":
        pasos.append(("a", "Quedamos a la espera de su confirmación para continuar."))
    return pasos


def _final(ctx, t: dict, m: dict, fin: datetime, comentarios: list, eventos: list) -> None:
    """Reapertura, resolución y cierre."""
    actor_cli = t["requester_client_id"]
    actor_int = t["requester_user_id"]
    agente = t["assigned_to_user_id"]
    if m["reabierto"]:
        when = fin + timedelta(hours=ctx.rng.randint(2, 30))
        comentarios.append(dict(ticket_id=t["id"], body="Vuelve a pasar lo mismo esta mañana; reabro el ticket.",
                                is_public=True, is_solution=False, author_client_id=actor_cli,
                                author_user_id=None if actor_cli else actor_int, author_name=t["requester_name"],
                                language=t["language"], created_at=when, updated_at=when))
        eventos.append(dict(ticket_id=t["id"], kind="status_changed", data=_js({"de": "resolved", "a": "in_progress"}),
                            actor_client_id=actor_cli, created_at=when, processed_at=when, attempts=1))
    if t["status"] in ("resolved", "closed"):
        eventos.append(dict(ticket_id=t["id"], kind="status_changed", data=_js({"de": "in_progress", "a": "resolved"}),
                            actor_user_id=agente, created_at=t["resolved_at"], processed_at=t["resolved_at"], attempts=1))
    if t["status"] == "closed" and t["closed_at"]:
        eventos.append(dict(ticket_id=t["id"], kind="status_changed", data=_js({"de": "resolved", "a": "closed"}),
                            created_at=t["closed_at"], processed_at=t["closed_at"], attempts=1))
