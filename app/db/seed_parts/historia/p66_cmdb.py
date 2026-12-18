"""Historia · CMDB, software, vulnerabilidades, activos y licencias (10 años de infraestructura).

Lo que siembra (todo coherente entre sí y con clientes, proyectos y plantilla ya sembrados):

- **Zonas y conductos** (IEC 62443: FR iac…ra de 0 a 4, objetivo y alcanzado) y **clases propias** de CI
  con sus campos por tipo.
- **CIs** por servicio de negocio (internos y de los clientes con más proyectos): servicio → aplicaciones →
  bases de datos y hosts (servidores físicos e hipervisores en 2016-2019, VMs y luego contenedores en
  Kubernetes), red por zona (cortafuegos, conmutadores, balanceador), almacenamiento, copias, SaaS y
  puestos de trabajo. Los hosts se renuevan cada 4-6 años (las generaciones viejas quedan retiradas) y hay
  servicios enteros retirados (Exchange local → Microsoft 365). Códigos `CI-NNNN` (la numeración común
  hace `cast` a entero) y la secuencia queda por encima.
- **Relaciones** en grafo sin ciclos: servicio ← aplicación → BBDD, host aloja aplicación/BBDD,
  hipervisor/nodo aloja VM/contenedor, host → conmutador → cortafuegos, copias y monitorización.
- **Descubrimiento**: proveedores (apagados), trabajos históricos y agentes registrados.
- **Software**: catálogo (SO, servidores web, motores, librerías, SaaS, desarrollos propios) con versiones y
  fin de vida, instancias por CI y entorno, relaciones entre instancias, componentes con SBOM,
  vulnerabilidades ficticias `CVE-AAAA-9NNNN` con rangos afectados, hallazgos con SLA (cumplidos e
  incumplidos), excepciones, controles compensatorios, intentos de explotación, sincronizaciones, líneas
  base, fotos de configuración y la **serie del índice de riesgo** (semanal 10 años + diaria el último año,
  por empresa y por servicio) calculada sobre los hallazgos vivos de cada día.
- **ALM**: contratos, licencias, portátiles por persona con renovación cada 4 años, asignaciones,
  instalaciones y renovaciones decididas.
- **Página de estado** (componentes e incidentes con su cronología) y **versiones** (releases).
- Al final, los incidentes y problemas sin CI se enlazan al CI del servicio que nombran.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from sqlalchemy import select, text

from app.db.seed_parts.historia._util_b import M, Recuento
from app.db.seed_parts.historia._util_c import ajustar_numeracion, cargar_base, siguiente_numero

ORDEN = 66

FR = ("iac", "uc", "si", "dc", "rdf", "tre", "ra")


def _js(v) -> str:
    return json.dumps(v, ensure_ascii=False, default=str)


def _dt(d: date, h: int = 9, m: int = 0) -> datetime:
    return datetime(d.year, d.month, d.day, h % 24, m % 60, tzinfo=timezone.utc)


# ── Catálogos ─────────────────────────────────────────────────────────────────
ZONAS = (  # code, nombre, descripción, objetivo
    ("Z-DMZ", "DMZ de Internet", "Servicios publicados a Internet tras el cortafuegos perimetral", 3),
    ("Z-PRO", "Producción", "Aplicaciones y servidores de producción del CPD", 3),
    ("Z-DAT", "Datos críticos", "Bases de datos con datos personales y financieros", 4),
    ("Z-PRE", "Preproducción y pruebas", "Entornos de preproducción, pruebas y desarrollo", 2),
    ("Z-COR", "Red corporativa", "Puestos de trabajo y red de oficinas", 2),
    ("Z-GES", "Gestión", "Red de administración de equipos, hipervisores y copias", 4),
    ("Z-NUB", "Nube pública", "Cuentas de nube pública y servicios SaaS", 3),
    ("Z-K8S", "Plataforma de contenedores", "Clústeres de Kubernetes de producción", 3),
)
CONDUCTOS = (  # origen, destino, protocolos, cifrado
    ("Z-DMZ", "Z-PRO", "HTTPS 443", True), ("Z-PRO", "Z-DAT", "PostgreSQL 5432, SQL Server 1433", True),
    ("Z-COR", "Z-PRO", "HTTPS 443, RDP 3389", True), ("Z-GES", "Z-PRO", "SSH 22, WinRM 5986", True),
    ("Z-GES", "Z-DAT", "SSH 22", True), ("Z-PRE", "Z-DAT", "PostgreSQL 5432 (solo lectura)", True),
    ("Z-NUB", "Z-PRO", "VPN IPsec", True), ("Z-K8S", "Z-DAT", "PostgreSQL 5432, Redis 6379", True),
    ("Z-DMZ", "Z-K8S", "HTTPS 443", True), ("Z-COR", "Z-NUB", "HTTPS 443", True),
    ("Z-GES", "Z-K8S", "API de Kubernetes 6443", True), ("Z-COR", "Z-GES", "SSH 22 (bastión)", False),
)
CLASES = (  # key, etiqueta, tipo base, descripción
    ("servicio_negocio", "Servicio de negocio", "service", "Servicio que consume una área o un cliente"),
    ("app_web", "Aplicación web", "application", "Aplicación con interfaz web"),
    ("app_backend", "Servicio de backend", "application", "API o proceso de servidor"),
    ("hipervisor", "Hipervisor", "server", "Servidor físico con VMware ESXi"),
    ("servidor_fisico", "Servidor físico", "server", "Servidor dedicado en el CPD"),
    ("maquina_virtual", "Máquina virtual", "virtual_machine", "VM en el clúster de virtualización"),
    ("nodo_k8s", "Nodo de Kubernetes", "virtual_machine", "Nodo de trabajo del clúster de contenedores"),
    ("microservicio", "Microservicio", "container", "Despliegue en Kubernetes"),
    ("bbdd_relacional", "Base de datos relacional", "database", "Instancia de base de datos relacional"),
    ("bbdd_cache", "Caché en memoria", "database", "Redis u otra caché"),
    ("cortafuegos", "Cortafuegos", "network", "Cortafuegos perimetral o interno"),
    ("conmutador", "Conmutador", "network", "Conmutador de red"),
    ("balanceador", "Balanceador de carga", "network", "Balanceador y terminación TLS"),
    ("cabina", "Cabina de almacenamiento", "storage", "SAN o NAS"),
    ("saas", "Servicio SaaS", "cloud", "Servicio contratado en la nube"),
    ("cuenta_nube", "Cuenta de nube pública", "cloud", "Cuenta o suscripción de nube"),
    ("portatil", "Portátil", "endpoint", "Puesto de trabajo portátil"),
    ("integracion", "Integración", "integration", "Intercambio de datos entre aplicaciones"),
)
CAMPOS_DE_CLASE = {  # ci_type → [(key, etiqueta, tipo)]
    "server": [("cpu", "Núcleos", "number"), ("ram_gb", "Memoria (GB)", "number"), ("so", "Sistema operativo", "text"),
               ("modelo", "Modelo", "text"), ("fin_garantia", "Fin de garantía", "date")],
    "virtual_machine": [("cpu", "vCPU", "number"), ("ram_gb", "Memoria (GB)", "number"), ("so", "Sistema operativo", "text"),
                        ("disco_gb", "Disco (GB)", "number")],
    "database": [("motor", "Motor", "text"), ("tamano_gb", "Tamaño (GB)", "number"), ("rpo_min", "RPO (min)", "number")],
    "network": [("modelo", "Modelo", "text"), ("firmware", "Firmware", "text"), ("puertos", "Puertos", "number")],
    "application": [("lenguaje", "Lenguaje", "text"), ("url", "URL", "text"), ("usuarios", "Usuarios", "number")],
    "container": [("imagen", "Imagen", "text"), ("replicas", "Réplicas", "number")],
    "cloud": [("proveedor", "Proveedor", "text"), ("plan", "Plan", "text"), ("usuarios", "Usuarios", "number")],
    "storage": [("capacidad_tb", "Capacidad (TB)", "number"), ("modelo", "Modelo", "text")],
    "endpoint": [("modelo", "Modelo", "text"), ("so", "Sistema operativo", "text"), ("cifrado", "Cifrado de disco", "text")],
    "service": [("horario", "Horario de servicio", "text"), ("rto_h", "RTO (h)", "number")],
}

#: Pila tecnológica → (SO, servidor web/app, runtime, motor de BBDD, lenguaje)
PILAS = {
    "java": ("rhel", "tomcat", "openjdk", "postgresql", "Java"),
    "php": ("ubuntu", "nginx", "php", "mysql", "PHP"),
    "dotnet": ("windows", "iis", "dotnet", "sqlserver", "C#"),
    "node": ("ubuntu", "nginx", "nodejs", "postgresql", "TypeScript"),
    "python": ("ubuntu", "nginx", "python", "postgresql", "Python"),
    "sap": ("rhel", None, None, "oracle", "ABAP"),
}
#: Servicios internos: sigla, nombre, pila, año de alta, a Internet, criticidad, año de retirada (o None)
SERVICIOS_INTERNOS = (
    ("psa", "Contecflow PSA", "python", 2016, True, "critical", None),
    ("erp", "ERP financiero", "sap", 2016, False, "critical", None),
    ("nom", "Nómina y RR. HH.", "dotnet", 2016, False, "high", None),
    ("int", "Intranet corporativa", "php", 2016, False, "medium", None),
    ("web", "Web corporativa", "php", 2016, True, "medium", None),
    ("fic", "Servidor de ficheros", "dotnet", 2016, False, "medium", None),
    ("idp", "Directorio y SSO", "java", 2016, False, "critical", None),
    ("bak", "Copias de seguridad", "dotnet", 2016, False, "high", None),
    ("exc", "Correo Exchange local", "dotnet", 2016, False, "high", 2019),
    ("gdl", "Gestión documental antigua", "java", 2016, False, "medium", 2020),
    ("pcl", "Portal de clientes", "node", 2018, True, "critical", None),
    ("mon", "Monitorización y alertas", "node", 2018, False, "high", None),
    ("bi", "Cuadro de mando BI", "python", 2019, False, "medium", None),
    ("dev", "Repositorio de código y CI/CD", "python", 2019, False, "high", None),
    ("api", "Pasarela de API", "java", 2020, True, "critical", None),
    ("dat", "Plataforma de datos", "python", 2021, False, "high", None),
    ("ia", "Plataforma de IA", "python", 2024, False, "medium", None),
)
SAAS = (  # nombre, proveedor, plan, año, clase
    ("Microsoft 365", "Microsoft", "E3", 2019, "saas"), ("Salesforce Sales Cloud", "Salesforce", "Enterprise", 2017, "saas"),
    ("Slack", "Slack", "Business+", 2018, "saas"), ("GitHub Enterprise", "GitHub", "Enterprise", 2019, "saas"),
    ("Jira Software Cloud", "Atlassian", "Premium", 2018, "saas"), ("Zoom", "Zoom", "Business", 2020, "saas"),
    ("Defender para Endpoint", "Microsoft", "P2", 2021, "saas"), ("DocuSign", "DocuSign", "Business Pro", 2020, "saas"),
    ("AWS cuenta producción", "Amazon Web Services", "Organización", 2019, "cuenta_nube"),
    ("AWS cuenta preproducción", "Amazon Web Services", "Organización", 2019, "cuenta_nube"),
    ("Azure suscripción corporativa", "Microsoft", "Pago por uso", 2021, "cuenta_nube"),
)

#: Productos de software: clave, nombre, categoría, origen, fabricante, purl (tipo, espacio, nombre), cpe, licencia,
#: versiones [(versión, año de publicación, año de fin de vida)]
PRODUCTOS = (
    ("ubuntu", "Ubuntu Server", "os", "open_source", "Canonical", ("deb", "ubuntu", "ubuntu-server"), ("canonical", "ubuntu_linux"), "GPL-2.0",
     [("16.04", 2016, 2021), ("18.04", 2018, 2023), ("20.04", 2020, 2025), ("22.04", 2022, 2027), ("24.04", 2024, 2029)]),
    ("rhel", "Red Hat Enterprise Linux", "os", "purchased", "Red Hat", ("rpm", "redhat", "rhel"), ("redhat", "enterprise_linux"), "LicenseRef-RedHat",
     [("7", 2014, 2024), ("8", 2019, 2029), ("9", 2022, 2032)]),
    ("windows", "Windows Server", "os", "purchased", "Microsoft", ("generic", "microsoft", "windows-server"), ("microsoft", "windows_server"), "LicenseRef-Microsoft",
     [("2012 R2", 2013, 2023), ("2016", 2016, 2027), ("2019", 2018, 2029), ("2022", 2021, 2031)]),
    ("alpine", "Alpine Linux (imagen base)", "container_image", "open_source", "Alpine", ("docker", "library", "alpine"), ("alpinelinux", "alpine_linux"), "MIT",
     [("3.12", 2020, 2022), ("3.16", 2022, 2024), ("3.18", 2023, 2025), ("3.20", 2024, 2026)]),
    ("nginx", "nginx", "web_server", "open_source", "F5", ("generic", "", "nginx"), ("f5", "nginx"), "BSD-2-Clause",
     [("1.10", 2016, 2017), ("1.14", 2018, 2019), ("1.18", 2020, 2021), ("1.22", 2022, 2023), ("1.24", 2023, 2024), ("1.26", 2024, 2026)]),
    ("tomcat", "Apache Tomcat", "app_server", "open_source", "Apache", ("maven", "org.apache.tomcat", "tomcat"), ("apache", "tomcat"), "Apache-2.0",
     [("8.0", 2014, 2018), ("8.5", 2016, 2024), ("9.0", 2018, 2027), ("10.1", 2022, 2029)]),
    ("iis", "Internet Information Services", "web_server", "purchased", "Microsoft", ("generic", "microsoft", "iis"), ("microsoft", "iis"), "LicenseRef-Microsoft",
     [("8.5", 2013, 2023), ("10.0", 2016, 2031)]),
    ("openjdk", "OpenJDK", "runtime", "open_source", "Oracle", ("generic", "", "openjdk"), ("oracle", "openjdk"), "GPL-2.0-with-classpath-exception",
     [("8", 2014, 2026), ("11", 2018, 2026), ("17", 2021, 2029), ("21", 2023, 2031)]),
    ("nodejs", "Node.js", "runtime", "open_source", "OpenJS Foundation", ("generic", "", "node"), ("nodejs", "node.js"), "MIT",
     [("6", 2016, 2019), ("10", 2018, 2021), ("14", 2020, 2023), ("18", 2022, 2025), ("20", 2023, 2026), ("22", 2024, 2027)]),
    ("python", "Python", "language", "open_source", "PSF", ("generic", "", "python"), ("python", "python"), "PSF-2.0",
     [("2.7", 2010, 2020), ("3.6", 2016, 2021), ("3.8", 2019, 2024), ("3.10", 2021, 2026), ("3.12", 2023, 2028)]),
    ("php", "PHP", "language", "open_source", "PHP Group", ("generic", "", "php"), ("php", "php"), "PHP-3.01",
     [("5.6", 2014, 2018), ("7.2", 2017, 2020), ("7.4", 2019, 2022), ("8.1", 2021, 2024), ("8.3", 2023, 2027)]),
    ("dotnet", ".NET", "framework", "open_source", "Microsoft", ("nuget", "", "microsoft.netcore.app"), ("microsoft", ".net"), "MIT",
     [("4.8", 2019, 2029), ("6.0", 2021, 2024), ("8.0", 2023, 2026)]),
    ("postgresql", "PostgreSQL", "database", "open_source", "PostgreSQL Global Development Group", ("generic", "", "postgresql"), ("postgresql", "postgresql"), "PostgreSQL",
     [("9.6", 2016, 2021), ("10", 2017, 2022), ("12", 2019, 2024), ("14", 2021, 2026), ("15", 2022, 2027), ("16", 2023, 2028)]),
    ("mysql", "MySQL Community Server", "database", "open_source", "Oracle", ("generic", "", "mysql"), ("oracle", "mysql"), "GPL-2.0",
     [("5.6", 2013, 2021), ("5.7", 2015, 2023), ("8.0", 2018, 2026)]),
    ("sqlserver", "SQL Server", "database", "purchased", "Microsoft", ("generic", "microsoft", "sql-server"), ("microsoft", "sql_server"), "LicenseRef-Microsoft",
     [("2014", 2014, 2024), ("2016", 2016, 2026), ("2019", 2019, 2030), ("2022", 2022, 2033)]),
    ("oracle", "Oracle Database", "database", "purchased", "Oracle", ("generic", "oracle", "database"), ("oracle", "database_server"), "LicenseRef-Oracle",
     [("12c", 2014, 2022), ("19c", 2019, 2032)]),
    ("redis", "Redis", "database", "open_source", "Redis", ("generic", "", "redis"), ("redis", "redis"), "BSD-3-Clause",
     [("3.2", 2016, 2019), ("5.0", 2018, 2021), ("6.2", 2021, 2024), ("7.2", 2023, 2026)]),
    ("rabbitmq", "RabbitMQ", "middleware", "open_source", "Broadcom", ("generic", "", "rabbitmq-server"), ("vmware", "rabbitmq"), "MPL-2.0",
     [("3.6", 2016, 2018), ("3.8", 2019, 2021), ("3.12", 2023, 2025)]),
    ("kubernetes", "Kubernetes", "middleware", "open_source", "CNCF", ("golang", "k8s.io", "kubernetes"), ("kubernetes", "kubernetes"), "Apache-2.0",
     [("1.18", 2020, 2021), ("1.22", 2021, 2022), ("1.26", 2022, 2024), ("1.29", 2023, 2025), ("1.31", 2024, 2026)]),
    ("esxi", "VMware ESXi", "os", "purchased", "Broadcom", ("generic", "vmware", "esxi"), ("vmware", "esxi"), "LicenseRef-VMware",
     [("6.0", 2015, 2020), ("6.7", 2018, 2022), ("7.0", 2020, 2025), ("8.0", 2022, 2027)]),
    ("fortios", "FortiOS", "os", "purchased", "Fortinet", ("generic", "fortinet", "fortios"), ("fortinet", "fortios"), "LicenseRef-Fortinet",
     [("5.6", 2017, 2021), ("6.4", 2020, 2024), ("7.2", 2022, 2026), ("7.4", 2023, 2027)]),
    ("sap", "SAP ERP", "application", "purchased", "SAP", ("generic", "sap", "erp"), ("sap", "erp"), "LicenseRef-SAP",
     [("ECC 6.0 EHP7", 2013, 2027), ("ECC 6.0 EHP8", 2016, 2027)]),
    ("veeam", "Veeam Backup & Replication", "tool", "purchased", "Veeam", ("generic", "veeam", "backup-replication"), ("veeam", "backup_and_replication"), "LicenseRef-Veeam",
     [("9.5", 2016, 2021), ("11", 2021, 2024), ("12", 2023, 2027)]),
    # Librerías (componentes de los desarrollos propios)
    ("log4j", "Apache Log4j Core", "library", "open_source", "Apache", ("maven", "org.apache.logging.log4j", "log4j-core"), ("apache", "log4j"), "Apache-2.0",
     [("2.8.2", 2017, 2023), ("2.14.1", 2021, 2023), ("2.17.1", 2021, 2026), ("2.22.1", 2023, 2028)]),
    ("jackson", "jackson-databind", "library", "open_source", "FasterXML", ("maven", "com.fasterxml.jackson.core", "jackson-databind"), ("fasterxml", "jackson-databind"), "Apache-2.0",
     [("2.8.11", 2017, 2020), ("2.12.3", 2021, 2023), ("2.15.2", 2023, 2027)]),
    ("spring", "Spring Framework", "framework", "open_source", "VMware", ("maven", "org.springframework", "spring-core"), ("vmware", "spring_framework"), "Apache-2.0",
     [("4.3.9", 2017, 2020), ("5.3.18", 2022, 2024), ("6.1.4", 2024, 2027)]),
    ("openssl", "OpenSSL", "library", "open_source", "OpenSSL", ("generic", "", "openssl"), ("openssl", "openssl"), "Apache-2.0",
     [("1.0.2", 2015, 2019), ("1.1.1", 2018, 2023), ("3.0", 2021, 2026)]),
    ("jquery", "jQuery", "library", "open_source", "OpenJS Foundation", ("npm", "", "jquery"), ("jquery", "jquery"), "MIT",
     [("1.12.4", 2016, 2019), ("3.5.1", 2020, 2024), ("3.7.1", 2023, 2028)]),
    ("lodash", "lodash", "library", "open_source", "OpenJS Foundation", ("npm", "", "lodash"), ("lodash", "lodash"), "MIT",
     [("4.17.4", 2017, 2020), ("4.17.21", 2021, 2028)]),
    ("express", "Express", "framework", "open_source", "OpenJS Foundation", ("npm", "", "express"), ("expressjs", "express"), "MIT",
     [("4.16.0", 2017, 2022), ("4.18.2", 2022, 2026), ("4.21.0", 2024, 2028)]),
    ("django", "Django", "framework", "open_source", "Django Software Foundation", ("pypi", "", "django"), ("djangoproject", "django"), "BSD-3-Clause",
     [("1.11", 2017, 2020), ("3.2", 2021, 2024), ("4.2", 2023, 2026), ("5.0", 2024, 2025)]),
    ("requests", "requests", "library", "open_source", "PSF", ("pypi", "", "requests"), ("python", "requests"), "Apache-2.0",
     [("2.18.4", 2017, 2020), ("2.25.1", 2020, 2023), ("2.31.0", 2023, 2028)]),
)
LIBRERIAS_POR_PILA = {"java": ("log4j", "jackson", "spring", "openssl"), "node": ("express", "lodash", "jquery", "openssl"),
                      "python": ("django", "requests", "openssl"), "php": ("jquery", "openssl"), "dotnet": ("jquery", "openssl"),
                      "sap": ()}
#: Plantillas de vulnerabilidad por categoría: (título, CWE, vector)
DEFECTOS = {
    "os": [("Escalada de privilegios local en el núcleo", "CWE-269", "AV:L/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H"),
           ("Uso tras liberación en el subsistema de red del núcleo", "CWE-416", "AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:H"),
           ("Denegación de servicio por paquetes IPv6 malformados", "CWE-400", "AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:H"),
           ("Ejecución remota de código en el servicio de impresión", "CWE-787", "AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H")],
    "web_server": [("Desbordamiento de búfer en el analizador de HTTP/2", "CWE-120", "AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:H"),
                   ("Contrabando de peticiones HTTP (request smuggling)", "CWE-444", "AV:N/AC:L/PR:N/UI:N/S:U/C:L/I:L/A:N"),
                   ("Lectura fuera de límites en el resolvedor DNS", "CWE-125", "AV:N/AC:H/PR:N/UI:N/S:U/C:L/I:N/A:H")],
    "app_server": [("Deserialización insegura en el conector AJP", "CWE-502", "AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"),
                   ("Exposición de información en las páginas de error", "CWE-209", "AV:N/AC:L/PR:N/UI:N/S:U/C:L/I:N/A:N")],
    "runtime": [("Validación incorrecta de certificados en el cliente TLS", "CWE-295", "AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:N"),
                ("Denegación de servicio por expresiones regulares", "CWE-1333", "AV:N/AC:L/PR:N/UI:N/S:U/C:N/I:N/A:H")],
    "language": [("Inyección de órdenes en el módulo de procesos", "CWE-78", "AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:H"),
                 ("Desbordamiento de entero en el analizador de cadenas", "CWE-190", "AV:N/AC:H/PR:N/UI:N/S:U/C:L/I:L/A:H")],
    "framework": [("Ejecución remota de código por enlace de datos", "CWE-94", "AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"),
                  ("Redirección abierta en el enrutador", "CWE-601", "AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N"),
                  ("Falsificación de peticiones (CSRF) en formularios", "CWE-352", "AV:N/AC:L/PR:N/UI:R/S:U/C:N/I:H/A:N")],
    "database": [("Inyección SQL en funciones de extensión", "CWE-89", "AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:H"),
                 ("Elevación de privilegios mediante vistas de seguridad", "CWE-284", "AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:N"),
                 ("Denegación de servicio en la replicación", "CWE-400", "AV:N/AC:L/PR:L/UI:N/S:U/C:N/I:N/A:H")],
    "library": [("Ejecución remota de código por búsqueda de nombres en registros", "CWE-917", "AV:N/AC:L/PR:N/UI:N/S:C/C:H/I:H/A:H"),
                ("Contaminación de prototipos", "CWE-1321", "AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:N"),
                ("Secuencia de comandos en sitios cruzados (XSS)", "CWE-79", "AV:N/AC:L/PR:N/UI:R/S:C/C:L/I:L/A:N"),
                ("Lectura fuera de límites al procesar certificados X.509", "CWE-125", "AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:N/A:H")],
    "middleware": [("Omisión de autenticación en la API de gestión", "CWE-287", "AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H"),
                   ("Denegación de servicio por mensajes grandes", "CWE-770", "AV:N/AC:L/PR:L/UI:N/S:U/C:N/I:N/A:H")],
    "application": [("Omisión de autorización en transacciones RFC", "CWE-862", "AV:N/AC:L/PR:L/UI:N/S:U/C:H/I:H/A:N")],
    "tool": [("Credenciales expuestas en el servicio de catálogo", "CWE-522", "AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H")],
    "container_image": [("Vulnerabilidad en musl libc de la imagen base", "CWE-787", "AV:N/AC:H/PR:N/UI:N/S:U/C:H/I:H/A:H")],
}
SLA_DIAS = {"critical": 15, "high": 30, "medium": 90, "low": 180}
LICENCIAS = (  # nombre, producto, tipo, plataforma, métrica, puestos, coste anual unitario, año, fabricante, para
    ("Microsoft 365 E3", "Microsoft 365", "subscription", "any", "named_user", 0, 390, 2019, "Microsoft", "todos"),
    ("Windows 11 Pro (OEM)", "Windows", "oem", "windows", "device", 0, 0, 2016, "Microsoft", "portatiles"),
    ("Defender para Endpoint P2", "Defender", "subscription", "any", "device", 0, 62, 2021, "Microsoft", "portatiles"),
    ("JetBrains All Products Pack", "JetBrains", "subscription", "any", "named_user", 60, 289, 2017, "JetBrains", "desarrollo"),
    ("Adobe Creative Cloud", "Creative Cloud", "subscription", "any", "named_user", 12, 720, 2017, "Adobe", "diseno"),
    ("Salesforce Sales Cloud Enterprise", "Salesforce", "subscription", "web", "named_user", 40, 1980, 2017, "Salesforce", "ventas"),
    ("Slack Business+", "Slack", "subscription", "any", "named_user", 0, 150, 2018, "Slack", "todos"),
    ("Jira Software Premium", "Jira", "subscription", "web", "named_user", 150, 186, 2018, "Atlassian", "desarrollo"),
    ("GitHub Enterprise", "GitHub", "subscription", "web", "named_user", 120, 252, 2019, "GitHub", "desarrollo"),
    ("Zoom Business", "Zoom", "subscription", "any", "named_user", 60, 200, 2020, "Zoom", "ventas"),
    ("Windows Server Datacenter (16 núcleos)", "Windows Server", "perpetual", "windows", "core", 24, 0, 2016, "Microsoft", None),
    ("SQL Server Enterprise (2 núcleos)", "SQL Server", "perpetual", "windows", "core", 16, 0, 2016, "Microsoft", None),
    ("Red Hat Enterprise Linux Server", "RHEL", "subscription", "linux", "device", 40, 349, 2016, "Red Hat", None),
    ("VMware vSphere Enterprise Plus", "vSphere", "perpetual", "any", "cpu", 16, 0, 2016, "VMware", None),
    ("Veeam Universal License", "Veeam", "subscription", "any", "device", 100, 95, 2016, "Veeam", None),
    ("SAP ERP usuarios profesionales", "SAP ERP", "named", "any", "named_user", 45, 1300, 2016, "SAP", "finanzas"),
    ("FortiGate UTP Bundle", "FortiGate", "subscription", "any", "device", 6, 2400, 2017, "Fortinet", None),
    ("AutoCAD LT", "AutoCAD", "subscription", "windows", "named_user", 5, 450, 2018, "Autodesk", "diseno"),
    ("DocuSign Business Pro", "DocuSign", "subscription", "web", "named_user", 15, 480, 2020, "DocuSign", "finanzas"),
    ("Power BI Pro", "Power BI", "subscription", "web", "named_user", 50, 120, 2019, "Microsoft", "datos"),
)
MODELOS_PORTATIL = (("Dell", "Latitude 5480", 2016), ("Lenovo", "ThinkPad T470", 2017), ("Dell", "Latitude 7490", 2018),
                    ("HP", "EliteBook 840 G6", 2019), ("Lenovo", "ThinkPad T14 Gen 1", 2020), ("Dell", "Latitude 7420", 2021),
                    ("Lenovo", "ThinkPad T14 Gen 3", 2022), ("HP", "EliteBook 840 G10", 2023), ("Dell", "Latitude 7450", 2024),
                    ("Lenovo", "ThinkPad T14 Gen 5", 2025))
COMPONENTES_ESTADO = (  # nombre, grupo, sigla del servicio
    ("Portal de clientes", "Aplicaciones", "pcl"), ("API pública", "Aplicaciones", "api"), ("Contecflow PSA", "Aplicaciones", "psa"),
    ("Inicio de sesión (SSO)", "Plataforma", "idp"), ("Web corporativa", "Aplicaciones", "web"),
    ("Correo electrónico", "Comunicaciones", "M365"), ("Mensajería interna", "Comunicaciones", "Slack"),
    ("Videoconferencia", "Comunicaciones", "Zoom"), ("ERP financiero", "Back office", "erp"), ("Nómina", "Back office", "nom"),
    ("Cuadro de mando BI", "Datos", "bi"), ("Plataforma de datos", "Datos", "dat"), ("Repositorio de código", "Desarrollo", "dev"),
    ("Monitorización", "Plataforma", "mon"), ("Plataforma de IA", "Datos", "ia"),
)
UBICACIONES = {"onprem": ("CPD Madrid (Alcobendas)", "CPD Barcelona (respaldo)"), "aws": ("AWS eu-west-1 (Irlanda)",),
               "azure": ("Azure West Europe",), "oficina": ("Oficina Madrid", "Oficina Barcelona", "Oficina Valencia", "Teletrabajo")}


@dataclass
class CI:
    id: str
    code: str
    name: str
    tipo: str
    clase: str
    alta: date
    baja: Optional[date]
    zona: str
    entorno: str
    servicio: Optional[str] = None      # sigla
    hostname: Optional[str] = None
    pila: Optional[str] = None
    rol: str = ""                       # app, db, host, net, …
    expuesto: bool = False
    criticidad: str = "medium"
    extra: dict = field(default_factory=dict)

    def vivo_en(self, d: date) -> bool:
        return self.alta <= d and (self.baja is None or d < self.baja)


class _Recuento(Recuento):
    """`Recuento` que recorta los textos al largo de su columna (nombres y descripciones generados)."""

    def insertar(self, modelo, filas: list[dict]) -> list:
        tabla = getattr(modelo, "__table__", modelo)
        largos = {c.name: c.type.length for c in tabla.c if getattr(c.type, "length", None)}
        for f in filas:
            for k, n in largos.items():
                v = f.get(k)
                if isinstance(v, str) and len(v) > n:
                    f[k] = v[:n]
        return super().insertar(modelo, filas)


def _puntuar_riesgo(filas_scope: list[dict], pesos: dict) -> None:
    """Saturación de cada factor = su mediana en la serie: el índice se mueve en torno a 50-65 y se ven los picos."""
    satur = {}
    for f in pesos:
        valores = sorted(x["_p"][f] for x in filas_scope if x["_p"][f] > 0)
        satur[f] = max(valores[len(valores) // 2] if valores else 1.0, 0.1)
    for x in filas_scope:
        p = x.pop("_p")
        fac = {f: {"score": round(100 * (1 - math.exp(-p[f] / satur[f])), 1), "points": round(p[f], 3)} for f in pesos}
        x["factors"] = _js(fac)
        x["score"] = round(sum(pesos[f] * fac[f]["score"] for f in pesos), 1)
        x["accepted_score"] = round(100 * (1 - math.exp(-x.pop("_acept") / satur["vulnerabilities"])), 1)


class Sembrador:
    def __init__(self, db, ctx):
        self.db, self.ctx, self.rng = db, ctx, ctx.rng
        self.r = _Recuento(db, ctx)
        self.base = cargar_base(db, ctx)
        self.hoy = ctx.hoy
        self.cis: list[CI] = []
        self.rel: list[tuple[str, str, str, date]] = []
        self.n_ci = siguiente_numero(db, ctx, "sd_configuration_items", "code", "CI")
        self.ti = [p for p in self.base.personas
                   if p.departamento and any(k in p.departamento.lower() for k in ("infra", "sistem", "ciber", "soporte", "backend"))] \
            or self.base.personas
        self.proveedores = {n: i for i, n in db.execute(text(
            "SELECT id, name FROM subcontractors WHERE organization_id = :o"), {"o": ctx.org_id}).all()}
        self.centros = [r[0] for r in db.execute(text("SELECT id FROM alm_cost_centers WHERE organization_id = :o"),
                                                 {"o": ctx.org_id}).all()]

    # ── utilidades ────────────────────────────────────────────────────────────
    def persona_ti(self, d: date):
        vivos = [p for p in self.ti if p.activa_en(d)] or self.ti
        return self.rng.choice(vivos).id if vivos else None

    def fecha_en(self, anio: int) -> date:
        return max(self.ctx.inicio, min(self.hoy - timedelta(days=30), date(anio, 1, 1) + timedelta(days=self.rng.randint(0, 330))))

    def proveedor(self, nombre: str) -> Optional[str]:
        for n, i in self.proveedores.items():
            if nombre.lower() in n.lower():
                return i
        return None

    def nuevo_ci(self, nombre, tipo, clase, alta, zona, entorno="prod", baja=None, **kw) -> CI:
        import uuid
        ci = CI(str(uuid.uuid4()), f"CI-{self.n_ci:04d}", nombre[:200], tipo, clase, alta, baja, zona, entorno, **kw)
        self.n_ci += 1
        self.cis.append(ci)
        return ci

    def relacion(self, origen: CI, destino: CI, tipo: str) -> None:
        if origen.id != destino.id:
            self.rel.append((origen.id, destino.id, tipo, max(origen.alta, destino.alta)))

    def generaciones(self, alta: date, baja_servicio: Optional[date]) -> list[tuple[date, Optional[date]]]:
        """Periodos de vida de un host que se renueva cada 4-6 años."""
        fin_total = baja_servicio or self.hoy
        gens, d = [], alta
        while True:
            vida = timedelta(days=365 * self.rng.randint(4, 6) + self.rng.randint(0, 120))
            if d + vida < fin_total:
                gens.append((d, d + vida))
                d = d + vida
            else:
                gens.append((d, baja_servicio))
                return gens

    # ── 1. zonas, clases ──────────────────────────────────────────────────────
    def zonas(self) -> None:
        filas, self.zona_id = [], {}
        import uuid
        for code, nombre, desc, objetivo in ZONAS:
            zid = str(uuid.uuid4())
            self.zona_id[code] = zid
            obj = {fr: objetivo for fr in FR}
            alc = {fr: max(0, objetivo - (1 if self.rng.random() < 0.35 else 0)) for fr in FR}
            filas.append(dict(id=zid, code=code, name=nombre, descripcion=desc, sl_objetivo=obj, sl_alcanzado=alc,
                              responsable_user_id=self.persona_ti(self.hoy), is_active=True,
                              created_at=_dt(self.ctx.inicio + timedelta(days=self.rng.randint(0, 200)))))
        self.r.insertar(M("cmdb_zonas"), filas)
        conductos = []
        for i, (o, d, prot, cif) in enumerate(CONDUCTOS, 1):
            objetivo = max(ZONAS[[z[0] for z in ZONAS].index(o)][3], ZONAS[[z[0] for z in ZONAS].index(d)][3])
            conductos.append(dict(code=f"C-{i:02d}", name=f"{o[2:]} → {d[2:]}", descripcion=f"Tráfico permitido: {prot}",
                                  zona_origen_id=self.zona_id[o], zona_destino_id=self.zona_id[d], protocolos=prot,
                                  cifrado=cif, sl_objetivo={fr: objetivo for fr in FR},
                                  sl_alcanzado={fr: max(0, objetivo - (0 if cif else 1) - (1 if self.rng.random() < 0.2 else 0)) for fr in FR},
                                  is_active=True, created_at=_dt(self.ctx.inicio + timedelta(days=self.rng.randint(30, 400)))))
        self.r.insertar(M("cmdb_conductos"), conductos)

    def clases(self) -> None:
        self.r.insertar(M("sd_ci_classes"), [
            dict(key=k, label=l, base_type=b, description=d, is_active=True, sort_order=i,
                 created_at=_dt(self.ctx.inicio + timedelta(days=i))) for i, (k, l, b, d) in enumerate(CLASES)])
        existentes = {(t, k) for t, k in self.db.execute(text(
            "SELECT ci_type, key FROM sd_ci_class_fields WHERE organization_id = :o"), {"o": self.ctx.org_id}).all()}
        self.r.insertar(M("sd_ci_class_fields"), [
            dict(ci_type=t, key=k, label=l, field_type=ft, sort_order=i)
            for t, campos in CAMPOS_DE_CLASE.items() for i, (k, l, ft) in enumerate(campos) if (t, k) not in existentes])

    # ── 2. CIs y relaciones ───────────────────────────────────────────────────
    def infraestructura(self) -> None:
        ini = self.ctx.inicio
        self.red: dict[str, list[CI]] = defaultdict(list)
        # Red por zona: cortafuegos y conmutadores (renovados)
        for code, _nombre, _, _ in ZONAS:
            z = code[2:].lower()
            for alta, baja in self.generaciones(ini, None):
                fw = self.nuevo_ci(f"fw-{z}-01", "network", "cortafuegos", alta, code, baja=baja, hostname=f"fw-{z}-01",
                                   rol="fw", criticidad="critical",
                                   extra={"modelo": "FortiGate 200F" if alta.year >= 2021 else "FortiGate 100E",
                                          "firmware": "7.2.8" if alta.year >= 2021 else "6.4.9", "puertos": 18})
                for n in (1, 2):
                    sw = self.nuevo_ci(f"sw-{z}-{n:02d}", "network", "conmutador", alta, code, baja=baja,
                                       hostname=f"sw-{z}-{n:02d}", rol="sw", criticidad="high",
                                       extra={"modelo": "Aruba 6300M" if alta.year >= 2020 else "HPE 5130", "firmware": "10.10", "puertos": 48})
                    self.relacion(sw, fw, "connects_to")
                    self.red[code].append(sw)
        for alta, baja in self.generaciones(ini, None):
            lb = self.nuevo_ci("lb-dmz-01", "network", "balanceador", alta, "Z-DMZ", baja=baja, hostname="lb-dmz-01", rol="lb",
                               criticidad="critical", extra={"modelo": "F5 BIG-IP i2600", "firmware": "16.1", "puertos": 8})
            self.red["lb"].append(lb)
        # Almacenamiento y copias
        self.cabinas = []
        for nombre, anio in (("san-mad-01", 2016), ("nas-mad-01", 2016), ("san-mad-02", 2021), ("nas-bcn-01", 2018)):
            baja = date(2022, 3, 15) if nombre == "san-mad-01" else None
            self.cabinas.append(self.nuevo_ci(nombre, "storage", "cabina", self.fecha_en(anio), "Z-GES", baja=baja,
                                              hostname=nombre, rol="sto", criticidad="high",
                                              extra={"capacidad_tb": self.rng.choice((40, 80, 120, 200)),
                                                     "modelo": self.rng.choice(("NetApp AFF A250", "Dell PowerStore 1000T", "Synology RS3621"))}))
        # Hipervisores (físicos) y nodos de Kubernetes
        self.hipervisores, self.nodos = [], []
        for n in range(1, 9):
            for alta, baja in self.generaciones(self.fecha_en(2016 + (n > 6) * 3), None):
                self.hipervisores.append(self.nuevo_ci(f"esx-mad-{n:02d}", "server", "hipervisor", alta, "Z-GES", baja=baja,
                                                       hostname=f"esx-mad-{n:02d}", rol="hyp", criticidad="critical",
                                                       pila="esxi", extra={"cpu": 64, "ram_gb": 768, "so": "VMware ESXi",
                                                                           "modelo": "Dell PowerEdge R750" if alta.year >= 2021 else "Dell PowerEdge R730"}))
        for n in range(1, 13):
            alta = self.fecha_en(2020 + (n > 6))
            self.nodos.append(self.nuevo_ci(f"k8s-node-{n:02d}", "virtual_machine", "nodo_k8s", alta, "Z-K8S",
                                            hostname=f"k8s-node-{n:02d}", rol="node", criticidad="high", pila="kubernetes",
                                            extra={"cpu": 16, "ram_gb": 64, "so": "Ubuntu 22.04", "disco_gb": 200}))
        # SaaS y nube
        self.saas: dict[str, CI] = {}
        for nombre, prov, plan, anio, clase in SAAS:
            ci = self.nuevo_ci(nombre, "cloud", clase, self.fecha_en(anio), "Z-NUB", rol="saas", criticidad="high",
                               extra={"proveedor": prov, "plan": plan, "usuarios": self.rng.randint(40, 260)})
            self.saas[nombre.split()[0] if nombre.split()[0] != "AWS" else nombre] = ci
        self.monitor: Optional[CI] = None

    def _host(self, sigla, rol, n, entorno, pila, alta, baja_srv, zona, expuesto, criticidad) -> list[CI]:
        """Generaciones de un host de una aplicación o BBDD."""
        so = PILAS[pila][0]
        hosts = []
        for g, (a, b) in enumerate(self.generaciones(alta, baja_srv)):
            contenedor = pila in ("node", "python") and a.year >= 2021 and rol == "app"
            sufijo = {"prod": "", "pre": "-pre", "test": "-tst"}[entorno]
            nombre = f"{sigla}-{rol}{sufijo}-{n:02d}" + (f"-g{g + 1}" if g else "")
            if contenedor:
                ci = self.nuevo_ci(f"{sigla}-{rol}{sufijo}", "container", "microservicio", a, "Z-K8S", entorno, baja=b,
                                   servicio=sigla, hostname=nombre, pila=pila, rol=f"h{rol}", expuesto=expuesto, criticidad=criticidad,
                                   extra={"imagen": f"registry.example.com/{sigla}/{rol}:{a.year % 100}.{self.rng.randint(1, 12)}",
                                          "replicas": 3 if entorno == "prod" else 1})
                nodo = self.rng.choice([x for x in self.nodos if x.alta <= max(a, x.alta)] or self.nodos)
                self.relacion(nodo, ci, "hosts")
            else:
                fisico = a.year < 2018 and rol == "db" and entorno == "prod"
                ci = self.nuevo_ci(nombre, "server" if fisico else "virtual_machine",
                                   "servidor_fisico" if fisico else "maquina_virtual", a, zona if entorno == "prod" else "Z-PRE",
                                   entorno, baja=b, servicio=sigla, hostname=nombre, pila=pila, rol=f"h{rol}",
                                   expuesto=expuesto, criticidad=criticidad,
                                   extra={"cpu": self.rng.choice((2, 4, 8, 16)), "ram_gb": self.rng.choice((8, 16, 32, 64)),
                                          "so": so, "disco_gb": self.rng.choice((80, 120, 250, 500))})
                if not fisico:
                    hyp = [h for h in self.hipervisores if h.vivo_en(max(a, h.alta))]
                    if hyp:
                        self.relacion(self.rng.choice(hyp), ci, "hosts")
                    cab = [c for c in self.cabinas if c.tipo == "storage" and c.alta <= a + timedelta(days=400)]
                    if cab:
                        self.relacion(ci, self.rng.choice(cab), "depends_on")
                sws = self.red.get(ci.zona) or self.red["Z-PRO"]
                self.relacion(ci, self.rng.choice(sws), "connects_to")
            hosts.append(ci)
        return hosts

    def servicio(self, sigla, nombre, pila, alta, expuesto, criticidad, baja=None, cliente=None, proyecto=None) -> CI:
        srv = self.nuevo_ci(nombre, "service", "servicio_negocio", alta, "Z-PRO", baja=baja, servicio=sigla, rol="srv",
                            criticidad=criticidad, expuesto=expuesto,
                            extra={"horario": "24x7" if criticidad == "critical" else "L-V 8-20", "rto_h": 4 if criticidad == "critical" else 24,
                                   "cliente_id": cliente, "proyecto_id": proyecto})
        zona = "Z-DMZ" if expuesto else "Z-PRO"
        lang = PILAS[pila][4]
        apps = []
        partes = (("web", "app_web"), ("api", "app_backend")) if pila != "sap" else (("app", "app_backend"),)
        for rol, clase in partes:
            apps.append(self._app_de_servicio(srv, sigla, nombre, pila, alta, baja, zona, expuesto, criticidad, rol,
                                              clase, lang))
        if len(apps) == 2:
            self.relacion(apps[0], apps[1], "depends_on")
        self._datos_de_servicio(apps, sigla, pila, alta, baja, criticidad)
        if self.idp and sigla != "idp":
            self.relacion(apps[0], self.idp, "depends_on")
        self.apps_por_servicio[sigla] = apps
        self.servicios[sigla] = srv
        return srv

    def _app_de_servicio(self, srv, sigla, nombre, pila, alta, baja, zona, expuesto, criticidad, rol, clase, lang) -> CI:
        """Frontal o backend del servicio, con sus hosts por entorno, monitorización y balanceador."""
        app = self.nuevo_ci(f"{nombre} · {'Frontal web' if rol == 'web' else 'Servicio de backend'}", "application", clase,
                            alta, zona, baja=baja, servicio=sigla, pila=pila, rol="app", expuesto=expuesto and rol == "web",
                            criticidad=criticidad,
                            extra={"lenguaje": lang, "url": f"https://{sigla}.example.com" + ("" if rol == "web" else "/api"),
                                   "usuarios": self.rng.randint(20, 3000)})
        self.relacion(app, srv, "part_of")
        entornos = ("prod", "prod", "pre") + (("test",) if criticidad == "critical" else ())
        for n, ent in enumerate(entornos, 1):
            for h in self._host(sigla, rol, n if ent == "prod" else 1, ent, pila, alta, baja, zona, expuesto and rol == "web", criticidad):
                self.relacion(h, app, "hosts")
                if self.monitor and h.alta >= self.monitor.alta:
                    self.relacion(h, self.monitor, "monitored_by")
        if expuesto and rol == "web":
            lbs = [x for x in self.red["lb"] if x.vivo_en(max(alta, x.alta))] or self.red["lb"]
            self.relacion(app, lbs[0], "connects_to")
        return app

    def _datos_de_servicio(self, apps, sigla, pila, alta, baja, criticidad) -> None:
        """Base de datos (con su host y copia) y caché del servicio."""
        motor = PILAS[pila][3]
        db = self.nuevo_ci(f"{sigla}-db", "database", "bbdd_relacional", alta, "Z-DAT", baja=baja, servicio=sigla, pila=pila,
                           rol="db", criticidad=criticidad,
                           extra={"motor": {"postgresql": "PostgreSQL", "mysql": "MySQL", "sqlserver": "SQL Server", "oracle": "Oracle"}[motor],
                                  "tamano_gb": self.rng.choice((20, 80, 250, 900, 2400)), "rpo_min": 15 if criticidad == "critical" else 60})
        for h in self._host(sigla, "db", 1, "prod", pila, alta, baja, "Z-DAT", False, criticidad):
            self.relacion(h, db, "hosts")
        apps[-1].extra["db"] = db.id
        self.relacion(apps[-1], db, "depends_on")
        if self.backup and db.alta >= self.backup.alta - timedelta(days=60):
            self.relacion(db, self.backup, "backed_up_by")
        if pila in ("node", "python") and alta.year >= 2019:
            cache = self.nuevo_ci(f"{sigla}-redis", "database", "bbdd_cache", alta, "Z-DAT", baja=baja, servicio=sigla,
                                  pila=pila, rol="cache", criticidad=criticidad, extra={"motor": "Redis", "tamano_gb": 4, "rpo_min": 0})
            self.relacion(apps[-1], cache, "depends_on")

    def servicios_de_negocio(self) -> None:
        self.servicios: dict[str, CI] = {}
        self.apps_por_servicio: dict[str, list[CI]] = {}
        self.backup = self.idp = None
        orden = sorted(SERVICIOS_INTERNOS, key=lambda s: (s[0] not in ("mon", "bak", "idp"), s[3]))
        transversales = {"mon": "monitor", "bak": "backup", "idp": "idp"}
        for sigla, nombre, pila, anio, expuesto, crit, retiro in orden:
            alta = max(self.ctx.inicio, date(anio, 1, 1) + timedelta(days=self.rng.randint(0, 200)))
            baja = date(retiro, self.rng.randint(3, 10), self.rng.randint(1, 28)) if retiro else None
            self.servicio(sigla, nombre, pila, alta, expuesto, crit, baja)
            if sigla in transversales:   # los que usan los demás: monitorización, copias e identidad
                setattr(self, transversales[sigla], self.apps_por_servicio[sigla][-1])
        self._enlaces_internos()
        self._servicios_de_clientes()

    def _enlaces_internos(self) -> None:
        """Dependencias SaaS e integraciones entre servicios internos."""
        enlaces = (("psa", "M365", "depends_on"), ("pcl", "psa", "depends_on"), ("bi", "dat", "depends_on"),
                   ("erp", "nom", "connects_to"), ("dev", "GitHub", "depends_on"), ("api", "pcl", "connects_to"),
                   ("ia", "dat", "depends_on"), ("dat", "erp", "connects_to"), ("int", "fic", "connects_to"))
        for a, b, tipo in enlaces:
            origen = self.apps_por_servicio[a][-1]
            destino = self.apps_por_servicio[b][-1] if b in self.apps_por_servicio else self.saas.get(b)
            if destino:
                self.relacion(origen, destino, tipo)
        for a, b in (("erp", "Salesforce"), ("psa", "erp"), ("dat", "psa"), ("nom", "erp")):
            destino = self.apps_por_servicio[b][-1] if b in self.apps_por_servicio else self.saas.get(b)
            alta = max(self.servicios[a].alta, destino.alta) + timedelta(days=self.rng.randint(30, 300))
            ig = self.nuevo_ci(f"Integración {self.servicios[a].name} ↔ {destino.name.split(' · ')[0]}", "integration",
                               "integracion", min(alta, self.hoy - timedelta(days=10)), "Z-PRO", rol="int", criticidad="high")
            self.relacion(ig, self.apps_por_servicio[a][-1], "connects_to")
            self.relacion(ig, destino, "connects_to")

    def _servicios_de_clientes(self) -> None:
        """Servicios para los 22 clientes con más proyectos."""
        por_cliente = defaultdict(list)
        for p in self.base.proyectos:
            if p.client_id:
                por_cliente[p.client_id].append(p)
        top = sorted(por_cliente.items(), key=lambda kv: -len(kv[1]))[:22]
        nombres = {c.id: c.name for c in self.base.clientes}
        for i, (cid, proys) in enumerate(top):
            p = min(proys, key=lambda x: x.inicio)
            cliente = nombres.get(cid, p.client_name or "Cliente")
            corto = "".join(ch for ch in cliente.split()[0].lower() if ch.isalnum())[:6] or f"c{i}"
            sigla = f"{corto}{i:02d}"
            tipo = self.rng.choice(("Portal B2B", "Integración EDI", "App de pedidos", "Extranet de proveedores"))
            alta = max(self.ctx.inicio, min(p.inicio + timedelta(days=self.rng.randint(30, 200)), self.hoy - timedelta(days=60)))
            baja = (p.fin + timedelta(days=self.rng.randint(90, 400))) if p.status in ("closed", "cancelled") and i % 4 == 0 else None
            if baja and baja >= self.hoy:
                baja = None
            self.servicio(sigla, f"{tipo} · {cliente}", self.rng.choice(("java", "node", "php", "python")), alta,
                          tipo != "Integración EDI", self.rng.choice(("high", "medium", "critical")), baja, cliente=cid, proyecto=p.id)

    def puestos(self) -> None:
        """Portátiles (CI endpoint) de cada persona, renovados cada 4 años; el activo ALM se crea luego con el mismo ciclo."""
        self.portatiles: list[tuple[CI, object, tuple]] = []
        corp = self.red["Z-COR"]
        edr = self.saas.get("Defender")
        for p in self.base.personas:
            d = max(p.alta, self.ctx.inicio)
            fin = p.baja or self.hoy
            while d <= fin:
                renov = d + timedelta(days=365 * 4 + self.rng.randint(-60, 60))
                baja = renov if renov <= fin else (p.baja + timedelta(days=self.rng.randint(1, 20)) if p.baja else None)
                if baja and baja > self.hoy:
                    baja = None
                modelo = max((m for m in MODELOS_PORTATIL if m[2] <= d.year), key=lambda m: m[2], default=MODELOS_PORTATIL[0])
                usuario = self.ctx.usuario_de(p.nombre)
                ci = self.nuevo_ci(f"Portátil de {p.nombre}", "endpoint", "portatil", d, "Z-COR", baja=baja,
                                   hostname=f"pt-{usuario.replace('.', '')[:10]}-{d.year % 100}", rol="pt", criticidad="low",
                                   extra={"modelo": f"{modelo[0]} {modelo[1]}", "so": "Windows 11 Pro" if d.year >= 2022 else "Windows 10 Pro",
                                          "cifrado": "BitLocker"})
                ci.extra["persona"] = p.id
                if corp:
                    self.relacion(ci, self.rng.choice(corp), "connects_to")
                if edr and (baja is None or baja > edr.alta):
                    self.relacion(ci, edr, "monitored_by")
                self.portatiles.append((ci, p, modelo))
                if not renov <= fin:
                    break
                d = renov

    def volcar_cis(self) -> None:
        from app.models.service_desk.cmdb import entorno_de_ci
        filas = []
        for ci in self.cis:
            vivo = ci.baja is None
            estado = "retired" if not vivo else self.rng.choices(("operational", "degraded", "maintenance"), (94, 4, 2))[0]
            prov = {"virtual_machine": "vsphere", "container": "kubernetes", "network": "snmp", "server": "vsphere"}.get(ci.tipo)
            if ci.tipo == "cloud":
                prov = "azure" if "Azure" in ci.name or "Microsoft" in ci.extra.get("proveedor", "") else "aws"
            descubierto = bool(prov) and ci.alta.year >= 2018 and self.rng.random() < 0.85
            ultima = (_dt(self.hoy - timedelta(days=self.rng.randint(1, 3)), self.rng.randint(0, 23)) if vivo
                      else _dt(ci.baja, 3)) if descubierto else None
            atributos = {k: v for k, v in ci.extra.items() if k not in ("persona", "db", "cliente_id", "proyecto_id") and v is not None}
            loc = (UBICACIONES["oficina"] if ci.tipo == "endpoint" else UBICACIONES["aws"] if ci.zona == "Z-K8S" or ci.tipo == "cloud"
                   else UBICACIONES["onprem"])
            deriva = vivo and descubierto and self.rng.random() < 0.04
            filas.append(dict(
                id=ci.id, code=ci.code, name=ci.name, ci_type=ci.tipo, ci_class=ci.clase, status=estado, is_active=vivo,
                description=self._descripcion(ci), project_id=ci.extra.get("proyecto_id"),
                owner_user_id=self.persona_ti(ci.alta) if ci.tipo != "endpoint" else ci.extra.get("persona"),
                environment=entorno_de_ci(ci.entorno), version=self._version_ci(ci), location=self.rng.choice(loc),
                vendor=ci.extra.get("proveedor") or {"network": "Fortinet" if ci.clase == "cortafuegos" else "HPE Aruba",
                                                     "storage": "NetApp", "server": "Dell", "endpoint": (ci.extra.get("modelo") or "Dell").split()[0]}.get(ci.tipo),
                zona_id=self.zona_id.get(ci.zona), criticality=ci.criticidad,
                notes=("Retirado y sustituido por la nueva generación" if ci.baja and ci.rol.startswith("h") else
                       "Servicio retirado" if ci.baja and ci.rol == "srv" else None),
                ip_address=self._ip(ci) if ci.tipo not in ("service", "application", "cloud", "integration") else None,
                hostname=ci.hostname, attributes=_js(atributos) if atributos else None,
                discovery_provider=prov if descubierto else None, last_discovered_at=ultima, is_discovered=descubierto,
                external_id=(f"{prov}:{ci.hostname or ci.code}" if descubierto else None),
                config_hash=hashlib.sha256(ci.code.encode()).hexdigest()[:40] if descubierto else None,
                drift_detected_at=_dt(self.hoy - timedelta(days=self.rng.randint(1, 20))) if deriva else None,
                baseline_attributes=_js(atributos) if deriva else None,
                created_at=_dt(ci.alta, self.rng.randint(8, 18)), updated_at=_dt(ci.baja or self.hoy - timedelta(days=self.rng.randint(0, 200)))))
        self.r.insertar(M("sd_configuration_items"), filas)
        vistos, rels = set(), []
        for o, d, t, f in self.rel:
            if (o, d, t) in vistos:
                continue
            vistos.add((o, d, t))
            rels.append(dict(source_ci_id=o, target_ci_id=d, relation_type=t, created_at=_dt(f)))
        self.r.insertar(M("sd_ci_relations"), rels)
        ajustar_numeracion(self.db, self.ctx, "sd_configuration_items", "code", "CI")

    def _descripcion(self, ci: CI) -> str:
        base = {"service": "Servicio de negocio", "application": "Aplicación", "database": "Base de datos",
                "server": "Servidor", "virtual_machine": "Máquina virtual", "container": "Despliegue en Kubernetes",
                "network": "Equipo de red", "storage": "Almacenamiento", "cloud": "Servicio en la nube",
                "endpoint": "Puesto de trabajo", "integration": "Integración"}.get(ci.tipo, "Elemento")
        entorno = {"prod": "producción", "pre": "preproducción", "test": "pruebas"}.get(ci.entorno, ci.entorno)
        extra = f" del servicio {self.servicios[ci.servicio].name}" if ci.servicio and ci.servicio in getattr(self, "servicios", {}) else ""
        return f"{base}{extra} en {entorno}. Alta el {ci.alta:%d/%m/%Y}" + (f"; retirado el {ci.baja:%d/%m/%Y}." if ci.baja else ".")

    def _version_ci(self, ci: CI) -> Optional[str]:
        if ci.tipo in ("application", "service"):
            return f"{max(1, ci.alta.year - 2015 + (self.hoy.year - ci.alta.year) // 2)}.{self.rng.randint(0, 9)}"
        return ci.extra.get("firmware")

    def _ip(self, ci: CI) -> str:
        red = {"Z-DMZ": 10, "Z-PRO": 20, "Z-DAT": 30, "Z-PRE": 40, "Z-COR": 50, "Z-GES": 60, "Z-NUB": 70, "Z-K8S": 80}.get(ci.zona, 90)
        n = int(ci.code[3:])
        return f"10.{red}.{(n // 250) % 250}.{n % 250 + 2}"

    # ── 3. descubrimiento ─────────────────────────────────────────────────────
    def descubrimiento(self) -> None:
        import uuid
        proveedores = []
        for tipo, nombre, anio, intervalo in (("vsphere", "vCenter Madrid", 2018, 360), ("kubernetes", "Clúster k8s producción", 2020, 60),
                                              ("aws", "AWS Organización", 2019, 240), ("azure", "Azure corporativo", 2021, 240),
                                              ("snmp", "Red de oficinas y CPD (SNMP)", 2018, 720), ("gcp", "GCP laboratorio de datos", 2023, 1440)):
            alta = self.fecha_en(anio)
            proveedores.append(dict(id=str(uuid.uuid4()), name=nombre, provider_type=tipo, is_active=False,
                                    last_run_at=_dt(self.hoy - timedelta(days=1), 2), last_run_status="ok",
                                    scan_interval_minutes=intervalo, next_run_at=None, created_by=self.persona_ti(alta),
                                    created_at=_dt(alta), updated_at=_dt(self.hoy - timedelta(days=1))))
        self.r.insertar(M("cmdb_discovery_providers"), proveedores)
        trabajos = []
        for pr in proveedores:
            d = pr["created_at"].date()
            paso = 7 if pr["provider_type"] != "kubernetes" else 3
            while d < self.hoy:
                estado = self.rng.choices(("ok", "partial", "error"), (90, 6, 4))[0]
                ini = _dt(d, 2, self.rng.randint(0, 59))
                creados = self.rng.randint(0, 6) if estado != "error" else 0
                trabajos.append(dict(provider_id=pr["id"], status=estado, started_at=ini,
                                     finished_at=ini + timedelta(minutes=self.rng.randint(2, 40)), cis_created=creados,
                                     cis_updated=self.rng.randint(5, 120) if estado != "error" else 0,
                                     cis_deactivated=self.rng.randint(0, 3) if estado == "ok" else 0,
                                     error_message=("Tiempo de espera agotado al conectar con la API del proveedor" if estado == "error" else None),
                                     summary_json=_js({"encontrados": creados + self.rng.randint(20, 300), "creados": creados,
                                                       "sin_cambios": self.rng.randint(10, 250)}),
                                     triggered_by=self.rng.choices(("scheduler", "manual"), (95, 5))[0]))
                d += timedelta(days=paso)
        self.r.insertar(M("cmdb_discovery_jobs"), trabajos)
        agentes = []
        for ci in [c for c in self.cis if c.tipo in ("server", "virtual_machine") and c.alta.year >= 2019][:80]:
            token = hashlib.sha256(f"agente:{ci.id}".encode()).hexdigest()
            vivo = ci.baja is None
            agentes.append(dict(name=f"Agente {ci.hostname}", description=f"Agente de inventario en {ci.hostname}",
                                token_hash=token, token_prefix=f"cfa_{token[:4]}", os_type="windows" if ci.pila == "dotnet" else "linux",
                                is_active=vivo, last_checkin_at=_dt((self.hoy - timedelta(days=1)) if vivo else ci.baja, self.rng.randint(0, 23)),
                                last_checkin_ip=self._ip(ci), last_hostname=ci.hostname, ci_id=ci.id,
                                created_by=self.persona_ti(ci.alta), created_at=_dt(ci.alta + timedelta(days=2))))
        self.r.insertar(M("cmdb_agent_registrations"), agentes)

    # ── 4. software ───────────────────────────────────────────────────────────
    def catalogo_software(self) -> None:
        import uuid
        self.prod: dict[str, dict] = {}
        self.vers: dict[str, list[dict]] = {}
        filas, versiones = [], []
        for clave, nombre, cat, origen, fab, (pt, ns, pn), (cv, cp), lic, vs in PRODUCTOS:
            pid = str(uuid.uuid4())
            self.prod[clave] = dict(id=pid, name=nombre, category=cat)
            filas.append(dict(id=pid, name=nombre, category=cat, origin=origen, vendor_name=fab, vendor_id=self.proveedor(fab),
                              description=f"{nombre} ({fab}).", purl_type=pt, purl_namespace=ns or None, purl_name=pn,
                              cpe_vendor=cv, cpe_product=cp, match_key=f"{pt}/{(ns or '').lower()}/{pn.lower()}",
                              license_spdx=lic, homepage=None, owner_user_id=self.persona_ti(self.hoy),
                              criticality="high" if cat in ("os", "database", "web_server") else "medium",
                              distribution="internal", lifecycle_status="active", tags=_js([cat]), is_active=True,
                              created_by=self.persona_ti(self.ctx.inicio), created_at=_dt(self.ctx.inicio + timedelta(days=30))))
            lista = []
            for i, (v, anio, eol) in enumerate(vs):
                vid = str(uuid.uuid4())
                pub = date(anio, 1 + (i * 3) % 12, 15)
                fila = dict(id=vid, product_id=pid, version=v, cycle=v, release_date=pub,
                            support_end=date(max(anio, eol - 1), 6, 30), eol_date=date(eol, 12, 31),
                            is_latest=(i == len(vs) - 1), lifecycle_source="endoflife", created_at=_dt(max(pub, self.ctx.inicio)))
                versiones.append(fila)
                lista.append(fila)
            self.vers[clave] = lista
        # Desarrollos propios: un producto por servicio con sus versiones (releases)
        for sigla, srv in self.servicios.items():
            if srv.pila is None and not self.apps_por_servicio.get(sigla):
                continue
            pid = str(uuid.uuid4())
            clave = f"propio:{sigla}"
            pila = self.apps_por_servicio[sigla][0].pila
            origen = "purchased" if pila == "sap" else "in_house"
            self.prod[clave] = dict(id=pid, name=srv.name, category="application", pila=pila, sigla=sigla)
            filas.append(dict(id=pid, name=srv.name, category="application", origin=origen,
                              description=f"Aplicación del servicio {srv.name}.", purl_type="generic", purl_namespace="contecflow",
                              purl_name=sigla, match_key=f"generic/contecflow/{sigla}", owner_user_id=self.persona_ti(srv.alta),
                              project_id=srv.extra.get("proyecto_id"), service_ci_id=srv.id, criticality=srv.criticidad,
                              distribution="saas" if srv.expuesto else "internal",
                              lifecycle_status="retired" if srv.baja else "active", tags=_js(["propio", pila]), is_active=srv.baja is None,
                              created_by=self.persona_ti(srv.alta), created_at=_dt(srv.alta)))
            lista, d, mayor, menor = [], srv.alta, 1, 0
            fin = srv.baja or self.hoy
            while d <= fin:
                vid = str(uuid.uuid4())
                fila = dict(id=vid, product_id=pid, version=f"{mayor}.{menor}.0", cycle=f"{mayor}.{menor}", release_date=d,
                            is_latest=False, lifecycle_source="manual", created_at=_dt(d))
                versiones.append(fila)
                lista.append(fila)
                d += timedelta(days=self.rng.randint(60, 150))
                menor += 1
                if menor > 6:
                    mayor, menor = mayor + 1, 0
            if lista:
                lista[-1]["is_latest"] = True
            self.vers[clave] = lista
        self.r.insertar(M("sw_products"), filas)
        self.r.insertar(M("sw_versions"), versiones)

    def version_en(self, clave: str, d: date, retraso: int = 0) -> Optional[dict]:
        """La versión publicada que se instalaría en `d` (algunas con retraso: equipos que no actualizan)."""
        lista = [v for v in self.vers.get(clave, []) if v["release_date"] <= d]
        if not lista:
            return (self.vers.get(clave) or [None])[0]
        return lista[max(0, len(lista) - 1 - retraso)]

    def instancias(self) -> None:
        self.inst: list[dict] = []
        rel: list[dict] = []
        por_ci: dict[str, dict] = {}
        self._clientes_srv = {s: srv.extra.get("cliente_id") for s, srv in self.servicios.items()}
        sueltas = {  # rol → (producto, nombre, extra) de los CI con una sola instancia
            "hyp": lambda ci: ("esxi", f"ESXi en {ci.hostname}", None),
            "fw": lambda ci: ("fortios", f"FortiOS en {ci.hostname}",
                              {"exposure": "internet" if ci.zona == "Z-DMZ" else "internal"}),
            "cache": lambda ci: ("redis", f"Redis {ci.name}", None),
        }
        for ci in self.cis:
            if ci.rol in ("hweb", "hapi", "hdb") and ci.pila:
                self._inst_de_host(ci, rel, por_ci)
            elif ci.rol == "node":
                so_i = self._nueva_inst("ubuntu", ci, f"SO de {ci.hostname}")
                k = self._nueva_inst("kubernetes", ci, f"kubelet en {ci.hostname}")
                if so_i and k:
                    rel.append(dict(source_instance_id=k["id"], target_instance_id=so_i["id"], relation_type="runs_on", created_at=_dt(ci.alta)))
            elif ci.rol in sueltas:
                clave, nombre, extra = sueltas[ci.rol](ci)
                self._nueva_inst(clave, ci, nombre, extra=extra)
        self._apps_usan_bd(rel)
        self.r.insertar(M("sw_instances"), [{k: v for k, v in i.items() if not k.startswith("_")} for i in self.inst])
        self.r.insertar(M("sw_instance_relations"), [dict(r, created_by=None) for r in rel])

    def _nueva_inst(self, clave, ci: CI, nombre, entorno=None, extra=None):
        import uuid
        retraso = self.rng.choices((0, 1, 2), (70, 22, 8))[0]
        v = self.version_en(clave, ci.alta, retraso)
        if not v:
            return None
        vivo = ci.baja is None
        fila = dict(id=str(uuid.uuid4()), product_id=self.prod[clave]["id"], version_id=v["id"], version=v["version"],
                    name=nombre, ci_id=ci.id, own_ci_id=ci.id if ci.tipo in ("application", "database") else None,
                    environment=entorno or ci.entorno, status="running" if vivo else "retired",
                    install_path=None, ports=None, exposure="internet" if ci.expuesto else ("isolated" if ci.zona == "Z-DAT" else "internal"),
                    exposure_source="manual", criticality=ci.criticidad if ci.criticidad != "low" else None,
                    owner_user_id=self.persona_ti(ci.alta), client_id=self._clientes_srv.get(ci.servicio),
                    service_ci_id=self.servicios[ci.servicio].id if ci.servicio in self.servicios else None,
                    source=self.rng.choice(("agent", "scan", "agent", "manual")), external_key=f"{ci.hostname or ci.code}:{clave}",
                    last_seen_at=_dt(self.hoy - timedelta(days=self.rng.randint(1, 4))) if vivo else _dt(ci.baja),
                    is_active=vivo, created_by=self.persona_ti(ci.alta), created_at=_dt(ci.alta, 10),
                    updated_at=_dt(ci.baja or self.hoy - timedelta(days=self.rng.randint(0, 60))))
        fila.update(extra or {})
        fila["_ci"], fila["_clave"], fila["_baja"] = ci, clave, ci.baja
        self.inst.append(fila)
        return fila

    def _inst_de_host(self, ci: CI, rel: list, por_ci: dict) -> None:
        """SO, servidor web, runtime, aplicación propia y motor de BD de un host de servicio."""
        so, web, runtime, motor, _ = PILAS[ci.pila]
        so_i = self._nueva_inst("alpine" if ci.tipo == "container" else so, ci, f"SO de {ci.hostname}")
        por_ci[ci.id] = so_i
        if ci.servicio == "bak" and ci.rol == "hapi":
            self._nueva_inst("veeam", ci, f"Veeam en {ci.hostname}")
        if ci.rol in ("hweb", "hapi") and web:
            self._inst_web(ci, web, so_i, rel)
        if ci.rol in ("hweb", "hapi") and runtime:
            self._inst_runtime(ci, runtime, so_i, rel, por_ci)
        if ci.rol == "hdb" and motor:
            m = self._nueva_inst(motor, ci, f"{self.prod[motor]['name']} en {ci.hostname}", extra={"ports": _js([5432 if motor == "postgresql" else 1433])})
            por_ci[f"db:{ci.servicio}:{ci.alta}"] = m
            if m and so_i:
                rel.append(dict(source_instance_id=m["id"], target_instance_id=so_i["id"], relation_type="runs_on",
                                created_at=_dt(ci.alta, 11)))

    def _inst_web(self, ci: CI, web: str, so_i, rel: list) -> None:
        cfg = {"server_tokens": self.rng.choice(("off", "off", "on")),
               "ssl_protocols": self.rng.choice(("TLSv1.2 TLSv1.3", "TLSv1.2 TLSv1.3", "TLSv1 TLSv1.1 TLSv1.2")),
               "client_max_body_size": self.rng.choice(("10m", "50m")), "keepalive_timeout": 65} if web == "nginx" else None
        w = self._nueva_inst(web, ci, f"{self.prod[web]['name']} en {ci.hostname}",
                             extra={"ports": _js([443, 80]), "config_format": "nginx" if web == "nginx" else None,
                                    "config_json": _js(cfg) if cfg else None,
                                    "config_hash": hashlib.sha256(_js(cfg).encode()).hexdigest() if cfg else None})
        if w and so_i:
            rel.append(dict(source_instance_id=w["id"], target_instance_id=so_i["id"], relation_type="runs_on",
                            details=None, created_at=_dt(ci.alta, 11)))

    def _inst_runtime(self, ci: CI, runtime: str, so_i, rel: list, por_ci: dict) -> None:
        rt = self._nueva_inst(runtime, ci, f"{self.prod[runtime]['name']} en {ci.hostname}")
        if rt and so_i:
            rel.append(dict(source_instance_id=rt["id"], target_instance_id=so_i["id"], relation_type="runs_on",
                            created_at=_dt(ci.alta, 11)))
        propio = f"propio:{ci.servicio}"
        if propio in self.prod:
            app = self._nueva_inst(propio, ci, f"{self.prod[propio]['name']} en {ci.hostname}")
            if app and rt:
                rel.append(dict(source_instance_id=app["id"], target_instance_id=rt["id"], relation_type="uses_runtime",
                                created_at=_dt(ci.alta, 12)))
            por_ci[f"app:{ci.id}"] = app

    def _apps_usan_bd(self, rel: list) -> None:
        """La app usa la BBDD de su servicio."""
        dbs = defaultdict(list)
        for i in self.inst:
            if i["_clave"] in ("postgresql", "mysql", "sqlserver", "oracle") and i["_ci"].servicio:
                dbs[i["_ci"].servicio].append(i)
        for i in self.inst:
            if i["_clave"].startswith("propio:") and dbs.get(i["_ci"].servicio):
                destino = self.rng.choice(dbs[i["_ci"].servicio])
                rel.append(dict(source_instance_id=i["id"], target_instance_id=destino["id"], relation_type="uses_database",
                                details=f"{destino['name'].split(' en ')[0]} · esquema {i['_ci'].servicio}", created_at=i["created_at"]))

    def componentes_y_sbom(self) -> None:
        import uuid
        sboms, comps = [], []
        for clave, info in self.prod.items():
            if not clave.startswith("propio:") or info.get("pila") == "sap":
                continue
            libs = LIBRERIAS_POR_PILA.get(info["pila"], ())
            for v in self.vers[clave]:
                sid = None
                if v["release_date"].year >= 2019:
                    sid = str(uuid.uuid4())
                    total = len(libs) + self.rng.randint(40, 180)
                    sboms.append(dict(id=sid, version_id=v["id"], kind="components",
                                      format=self.rng.choice(("cyclonedx-json", "spdx-json")),
                                      filename=f"sbom-{info['sigla']}-{v['version']}.json",
                                      sha256=hashlib.sha256(f"{sid}".encode()).hexdigest(), total=total, created=len(libs),
                                      updated=self.rng.randint(0, 5), removed=self.rng.randint(0, 3), status="ok",
                                      summary_json=_js({"componentes": total, "directos": len(libs), "licencias": {"MIT": total // 2, "Apache-2.0": total // 3}}),
                                      created_by=self.persona_ti(v["release_date"]), created_at=_dt(v["release_date"], 16)))
                for lib in libs:
                    lv = self.version_en(lib, v["release_date"], self.rng.choices((0, 1), (75, 25))[0])
                    if lv:
                        comps.append(dict(parent_version_id=v["id"], component_product_id=self.prod[lib]["id"],
                                          component_version=lv["version"], relation="library" if lib != "spring" else "framework",
                                          scope="required", direct=True,
                                          purl=f"pkg:{[p for p in PRODUCTOS if p[0] == lib][0][5][0]}/{lib}@{lv['version']}",
                                          license_spdx=[p for p in PRODUCTOS if p[0] == lib][0][7],
                                          source="sbom" if sid else "manual", sbom_import_id=sid, created_at=_dt(v["release_date"], 16)))
        self.r.insertar(M("sw_sbom_imports"), sboms)
        self.componentes = comps
        self.r.insertar(M("sw_components"), comps)

    def vulnerabilidades(self) -> None:
        import uuid
        self.vulns: list[dict] = []
        afect = []
        n = 90000
        peso = {"os": 5, "web_server": 3, "database": 3, "library": 4, "framework": 3, "runtime": 3, "language": 2,
                "app_server": 2, "middleware": 2, "container_image": 2, "application": 1, "tool": 1}
        for clave, nombre, cat, *_resto in PRODUCTOS:
            vs = self.vers[clave]
            for anio in range(self.ctx.inicio.year, self.hoy.year + 1):
                for _ in range(self.rng.randint(max(0, peso.get(cat, 1) - 2), peso.get(cat, 1))):
                    pub = date(anio, self.rng.randint(1, 12), self.rng.randint(1, 28))
                    if pub >= self.hoy or pub < self.ctx.inicio:
                        continue
                    titulo, cwe, vector = self.rng.choice(DEFECTOS.get(cat, DEFECTOS["library"]))
                    sev = self.rng.choices(("critical", "high", "medium", "low"), (12, 33, 40, 15))[0]
                    cvss = {"critical": (9.0, 10.0), "high": (7.0, 8.9), "medium": (4.0, 6.9), "low": (1.0, 3.9)}[sev]
                    n += self.rng.randint(1, 40)
                    vid = f"CVE-{anio}-{n % 100000:05d}"
                    kev = sev in ("critical", "high") and self.rng.random() < 0.12
                    afectadas = [v for v in vs if v["release_date"] <= pub and v["eol_date"] >= pub] or vs[:1]
                    fija = next((v for v in vs if v["release_date"] > pub), None)
                    corregidas = [v["version"] for v in vs if v["release_date"] > pub]
                    fila = dict(id=str(uuid.uuid4()), vuln_id=vid, aliases=_js([f"GHSA-{uuid.uuid4().hex[:4]}-{uuid.uuid4().hex[:4]}-{uuid.uuid4().hex[:4]}"]),
                                source=self.rng.choice(("nvd", "osv", "ghsa")), title=f"{nombre}: {titulo[0].lower()}{titulo[1:]}",
                                description=(f"{titulo} en {nombre} {afectadas[0]['version']}"
                                             f"{' a ' + afectadas[-1]['version'] if len(afectadas) > 1 else ''}. "
                                             f"Un atacante {'remoto sin autenticar' if 'AV:N' in vector and 'PR:N' in vector else 'con acceso'} "
                                             f"podría comprometer la confidencialidad, integridad o disponibilidad. "
                                             + (f"Corregido en {fija['version']}." if fija else "Sin versión corregida: aplicar mitigaciones.")),
                                severity=sev, cvss_score=round(self.rng.uniform(*cvss), 1), cvss_vector=f"CVSS:3.1/{vector}",
                                cvss_version="3.1", epss_score=round(min(0.97, self.rng.betavariate(0.6, 8) * (4 if kev else 1)), 4),
                                epss_percentile=round(self.rng.uniform(0.3, 0.99), 3), kev=kev,
                                kev_added=pub + timedelta(days=self.rng.randint(3, 60)) if kev else None, cwe=_js([cwe]),
                                references=_js([f"https://vulnerabilidades.example.com/{vid}"]), published_at=_dt(pub),
                                modified_at=_dt(min(self.hoy, pub + timedelta(days=self.rng.randint(2, 90)))), created_at=_dt(pub, 12))
                    fila["_clave"], fila["_pub"], fila["_afectadas"] = clave, pub, {v["id"] for v in afectadas}
                    fila["_corregidas"] = corregidas
                    self.vulns.append(fila)
                    pt, ns, pn = [p for p in PRODUCTOS if p[0] == clave][0][5]
                    afect.append(dict(vulnerability_id=fila["id"], package_key=f"{pt}/{(ns or '').lower()}/{pn.lower()}", ecosystem=pt,
                                      cpe_vendor=[p for p in PRODUCTOS if p[0] == clave][0][6][0],
                                      cpe_product=[p for p in PRODUCTOS if p[0] == clave][0][6][1],
                                      introduced=afectadas[0]["version"], introduced_inclusive=True,
                                      fixed=fija["version"] if fija else None, last_affected=None if fija else afectadas[-1]["version"],
                                      versions=_js([v["version"] for v in afectadas]),
                                      range_text=f">={afectadas[0]['version']}" + (f", <{fija['version']}" if fija else ""), created_at=_dt(pub, 12)))
        self.r.insertar(M("sw_vulnerabilities"), [{k: v for k, v in x.items() if not k.startswith("_")} for x in self.vulns])
        self.r.insertar(M("sw_vulnerability_affects"), afect)

    def hallazgos(self) -> None:
        por_producto = defaultdict(list)
        for v in self.vulns:
            por_producto[v["_clave"]].append(v)
        self.hall: list[dict] = []
        acc: dict[str, list] = {"excep": [], "controles": [], "eventos": []}
        vistos: set[str] = set()
        for i in self.inst:
            for v in por_producto.get(i["_clave"], ()):
                self._hallazgo(i, v, vistos, acc)
        # Un hallazgo abierto por instancia y vulnerabilidad: muestra amplia, recortada si hiciera falta
        self.r.insertar(M("sw_findings"), [{k: v for k, v in h.items() if not k.startswith("_")} for h in self.hall])
        self.r.insertar(M("sw_vuln_exceptions"), acc["excep"])
        self.r.insertar(M("sw_compensating_controls"), acc["controles"])
        self.r.insertar(M("sw_exploit_events"), acc["eventos"])

    def _estado_hallazgo(self, visto: date, plazo: int, ci: CI) -> tuple:
        """Estado, resolución y cierre; lo de un CI retirado se cierra como «removed» como tarde ese día."""
        retirada = ci.baja if ci.baja and ci.baja < self.hoy else None
        if (self.hoy - visto).days > 120 or retirada:
            estado = self.rng.choices(("resolved", "accepted", "mitigated", "false_positive", "open"), (82, 6, 6, 3, 3))[0]
        else:
            estado = self.rng.choices(("open", "triaged", "in_progress", "resolved", "mitigated", "accepted"), (30, 18, 17, 25, 6, 4))[0]
        cerrado = resolucion = None
        if estado == "resolved":
            # ~80 % dentro de plazo; el resto se pasa (los incumplimientos de SLA que enseña el panel)
            resolucion = "upgraded"
            cerrado = min(self.hoy - timedelta(days=1), visto + timedelta(days=max(1, int(plazo * self.rng.uniform(0.15, 1.25)))))
        elif estado == "false_positive":
            resolucion, cerrado = "not_affected", min(self.hoy - timedelta(days=1), visto + timedelta(days=self.rng.randint(2, 20)))
        elif estado == "mitigated":
            resolucion = "mitigated"
        if retirada and (cerrado is None or cerrado > retirada):
            estado, resolucion, cerrado = "resolved", "removed", retirada
        return estado, resolucion, cerrado

    def _hallazgo(self, i: dict, v: dict, vistos: set, acc: dict) -> None:
        import uuid
        ci: CI = i["_ci"]
        if i["version_id"] not in v["_afectadas"]:
            return
        visto = max(v["_pub"], ci.alta) + timedelta(days=self.rng.randint(1, 10))
        if visto >= self.hoy or (ci.baja and visto >= ci.baja):
            return
        clave = f"{v['vuln_id']}:{i['id'][:8]}"
        if clave in vistos:
            return
        vistos.add(clave)
        sev = v["severity"]
        plazo = SLA_DIAS[sev] if not v["kev"] else 7
        vence = visto + timedelta(days=plazo)
        estado, resolucion, cerrado = self._estado_hallazgo(visto, plazo, ci)
        expo = i["exposure"]
        riesgo = round(min(100, v["cvss_score"] * 7 + (15 if v["kev"] else 0) + (10 if expo == "internet" else 0)
                           + v["epss_score"] * 20), 1)
        h = dict(id=str(uuid.uuid4()), finding_key=clave, vulnerability_id=v["id"], product_id=i["product_id"],
                 affected_version=i["version"], instance_id=i["id"],
                 fixed_version=(v["_corregidas"][0] if v["_corregidas"] else None), status=estado, severity=sev,
                 priority_score=riesgo,
                 score_detail=_js({"cvss": v["cvss_score"], "epss": v["epss_score"], "kev": v["kev"], "exposicion": expo,
                                   "criticidad": i["criticality"] or "medium"}),
                 environment=i["environment"], exposure=expo, first_seen_at=_dt(visto, 6),
                 last_seen_at=_dt(cerrado or self.hoy - timedelta(days=self.rng.randint(1, 3)), 6),
                 sla_due_at=_dt(vence, 23, 59), assignee_user_id=self.persona_ti(visto),
                 notes=None, resolution=resolucion, closed_at=_dt(cerrado, 15) if cerrado else None,
                 verified_at=_dt(cerrado + timedelta(days=1), 10) if cerrado and estado == "resolved" else None,
                 verified_by=self.persona_ti(cerrado) if cerrado and estado == "resolved" else None,
                 detected_by=_js(self.rng.sample(["correlation", "scanner", "defender", "sbom"], self.rng.randint(1, 2))),
                 exploit_attempts=0, risk_points=riesgo, created_at=_dt(visto, 6),
                 updated_at=_dt(cerrado or self.hoy - timedelta(days=self.rng.randint(0, 30))))
        h["_v"], h["_i"], h["_visto"], h["_cerrado"] = v, i, visto, cerrado
        self.hall.append(h)
        if estado == "accepted":
            excep = acc["excep"]
            exp = visto + timedelta(days=self.rng.randint(90, 365))
            excep.append(dict(finding_id=h["id"], reason=self.rng.choice((
                "El servicio se retira antes de que haya versión compatible; riesgo aceptado por el responsable.",
                "El componente no es accesible desde fuera de la zona aislada y no hay datos personales.",
                "La actualización exige cambiar de versión mayor; planificada en el siguiente ciclo de evolutivo.")),
                compensating_controls="Segmentación de red y vigilancia del EDR", expires_at=exp,
                status="approved" if exp >= self.hoy else "expired", requested_by=h["assignee_user_id"],
                decided_by=self.persona_ti(visto), decided_at=_dt(visto + timedelta(days=self.rng.randint(1, 10))),
                decision_note="Aprobada por el comité de seguridad", created_at=_dt(visto + timedelta(days=1))))
        elif estado == "mitigated":
            controles = acc["controles"]
            exp = visto + timedelta(days=self.rng.randint(60, 300))
            tipo = self.rng.choice(("waf", "ips", "virtual_patch", "segmentation", "edr", "isolation"))
            controles.append(dict(finding_id=h["id"], control_type=tipo,
                                  description={"waf": "Regla del WAF que bloquea el patrón de explotación conocido",
                                               "ips": "Firma del IPS del cortafuegos activada en modo bloqueo",
                                               "virtual_patch": "Parche virtual en el balanceador",
                                               "segmentation": "Acceso restringido a la red de gestión",
                                               "edr": "Regla de detección y respuesta en el EDR",
                                               "isolation": "Servicio aislado hasta la actualización"}[tipo],
                                  evidence="Captura de la política aplicada y prueba de bloqueo", reduction=round(self.rng.uniform(0.3, 0.8), 2),
                                  expires_at=exp, status="active" if exp >= self.hoy else "expired",
                                  created_by=self.persona_ti(visto), created_at=_dt(visto + timedelta(days=2))))
        if expo == "internet" and (v["kev"] or v["epss_score"] > 0.2) and self.rng.random() < 0.7:
            self._intentos_de_explotacion(h, v, ci, visto, cerrado or self.hoy, acc["eventos"])

    def _intentos_de_explotacion(self, h: dict, v: dict, ci: CI, visto: date, fin: date, eventos: list) -> None:
        for k in range(self.rng.randint(1, 6)):
            obs = visto + timedelta(days=self.rng.randint(0, max(0, (fin - visto).days)))
            if obs >= self.hoy:
                continue
            h["exploit_attempts"] += 1
            h["last_exploit_at"] = _dt(obs, self.rng.randint(0, 23))
            eventos.append(dict(source=self.rng.choice(("waf", "ids", "edr")), external_id=f"{h['id'][:8]}-{k}",
                                vuln_id=v["vuln_id"], ci_id=ci.id, host=ci.hostname,
                                ip=f"185.{self.rng.randint(10, 250)}.{self.rng.randint(0, 255)}.{self.rng.randint(1, 254)}",
                                observed_at=_dt(obs, self.rng.randint(0, 23)), action=self.rng.choices(("blocked", "detected", "allowed"), (75, 22, 3))[0],
                                count=self.rng.randint(1, 400), finding_id=h["id"],
                                details=_js({"regla": f"{v['vuln_id']} explotación", "pais": self.rng.choice(("RU", "CN", "US", "NL", "BR"))}),
                                created_at=_dt(obs, 23)))

    def operacion_software(self) -> None:
        corridas = []
        d = date(max(self.ctx.inicio.year, 2018), 1, 8)
        while d < self.hoy:
            for fuente in ("nvd", "osv") + (("epss", "kev") if d.year >= 2022 else ()):
                ini = _dt(d, 3, self.rng.randint(0, 50))
                ok = self.rng.random() > 0.04
                corridas.append(dict(source=fuente, status="ok" if ok else "error", started_at=ini,
                                     finished_at=ini + timedelta(minutes=self.rng.randint(1, 25)), queries=self.rng.randint(50, 600),
                                     vulnerabilities=self.rng.randint(0, 40) if ok else 0, findings_new=self.rng.randint(0, 25) if ok else 0,
                                     findings_resolved=self.rng.randint(0, 30) if ok else 0,
                                     error=None if ok else "El servicio de origen respondió 503 (límite de peticiones)",
                                     triggered_by="scheduler"))
            d += timedelta(days=7)
        self.r.insertar(M("sw_sync_runs"), corridas)
        lineas = []
        for clave, reglas in (("nginx", [{"key": "server_tokens", "op": "eq", "value": "off", "severity": "low", "description": "No publicar la versión"},
                                         {"key": "ssl_protocols", "op": "not_contains", "value": "TLSv1.1", "severity": "high", "description": "Sin TLS 1.0/1.1"}]),
                              ("postgresql", [{"key": "ssl", "op": "eq", "value": "on", "severity": "high", "description": "Conexiones cifradas"},
                                              {"key": "log_connections", "op": "eq", "value": "on", "severity": "medium"}]),
                              ("php", [{"key": "expose_php", "op": "eq", "value": "Off", "severity": "low"},
                                       {"key": "display_errors", "op": "eq", "value": "Off", "severity": "medium"}]),
                              ("tomcat", [{"key": "shutdown_port", "op": "eq", "value": "-1", "severity": "medium"}]),
                              ("windows", [{"key": "smb1", "op": "eq", "value": "disabled", "severity": "high"}]),
                              ("ubuntu", [{"key": "PermitRootLogin", "op": "eq", "value": "no", "severity": "high"}]),
                              ("rhel", [{"key": "selinux", "op": "eq", "value": "enforcing", "severity": "medium"}]),
                              ("redis", [{"key": "protected-mode", "op": "eq", "value": "yes", "severity": "high"}]),
                              ("mysql", [{"key": "require_secure_transport", "op": "eq", "value": "ON", "severity": "high"}]),
                              ("fortios", [{"key": "admin-https-ssl-versions", "op": "not_contains", "value": "tlsv1-0", "severity": "high"}])):
            for entorno in ("prod", "pre"):
                lineas.append(dict(product_id=self.prod[clave]["id"], name=f"Bastionado {self.prod[clave]['name']} ({entorno})",
                                   rules_json=_js(reglas), environment=entorno, is_active=True, approved_by=self.persona_ti(self.hoy),
                                   approved_at=_dt(self.fecha_en(2020)), created_by=self.persona_ti(self.hoy), created_at=_dt(self.fecha_en(2020))))
        self.r.insertar(M("sw_baselines"), lineas)
        fotos = []
        for i in self.inst:
            if not i.get("config_json"):
                continue
            cfg = json.loads(i["config_json"])
            d = i["_ci"].alta
            fin = i["_baja"] or self.hoy
            ver = 1
            while d < fin:
                cambios = []
                if ver > 1:
                    k = self.rng.choice(list(cfg))
                    cfg[k] = {"server_tokens": "off", "ssl_protocols": "TLSv1.2 TLSv1.3", "client_max_body_size": "20m", "keepalive_timeout": 30}[k]
                    cambios = [k]
                fotos.append(dict(instance_id=i["id"], config_json=_js(cfg), config_hash=hashlib.sha256(_js(cfg).encode()).hexdigest(),
                                  version=i["version"], changed_keys=_js(cambios), source=self.rng.choice(("agent", "scan")),
                                  created_at=_dt(d, 4)))
                d += timedelta(days=self.rng.randint(120, 500))
                ver += 1
        self.r.insertar(M("sw_config_snapshots"), fotos)

    def riesgo(self) -> None:
        """Serie del índice de riesgo sobre los hallazgos vivos de cada día (misma fórmula que el cálculo)."""
        pesos = {"vulnerabilities": 0.35, "exploitation": 0.20, "exposure": 0.15, "configuration": 0.10, "eol": 0.10, "signals": 0.10}
        por_srv = defaultdict(list)
        for h in self.hall:
            por_srv[h["_i"]["_ci"].servicio].append(h)
        inst_por_srv = defaultdict(list)
        for i in self.inst:
            inst_por_srv[i["_ci"].servicio].append(i)

        eol_de = {}
        for i in self.inst:
            v = next((x for x in self.vers.get(i["_clave"], ()) if x["id"] == i["version_id"]), None)
            eol_de[i["id"]] = v.get("eol_date") if v else None
        mal_config = {i["id"] for i in self.inst if "TLSv1 " in (i.get("config_json") or "")}

        def foto(hall, insts, d: date, scope, sid) -> dict:
            vivos = [h for h in hall if h["_visto"] <= d and (h["_cerrado"] is None or h["_cerrado"] > d)
                     and h["status"] != "false_positive"]
            acept = [h for h in vivos if h["status"] == "accepted"]
            vivos = [h for h in vivos if h["status"] != "accepted"]
            en_marcha = [i for i in insts if i["_ci"].alta <= d and (i["_baja"] is None or i["_baja"] > d)]
            eol = [i for i in en_marcha if eol_de.get(i["id"]) and eol_de[i["id"]] < d]
            internet = {h["_i"]["id"] for h in vivos if h["exposure"] == "internet"}
            kev = sum(1 for h in vivos if h["_v"]["kev"])
            explot = sum(1 for h in vivos if h["_v"]["kev"] or h["exploit_attempts"])
            p = {"vulnerabilities": sum(h["risk_points"] for h in vivos) / 100.0,
                 "exploitation": explot * 0.5 + kev * 0.3,
                 "exposure": len(internet) * 0.4,
                 "configuration": sum(1 for i in en_marcha if i["id"] in mal_config) * 0.3,
                 "eol": len(eol) * 0.05,
                 "signals": self.rng.uniform(0, 0.6)}
            return dict(scope_type=scope, scope_id=sid, day=d, _p=p, _acept=sum(h["risk_points"] for h in acept) / 100.0,
                        counts=_js({"findings_live": len(vivos), "findings_accepted": len(acept), "kev": kev, "exploited": explot,
                                    "internet_assets": len(internet), "drift": 0, "violations": 0, "eol": len(eol),
                                    "exploit_events": sum(h["exploit_attempts"] for h in vivos), "controls_active": 0}),
                        computed_at=_dt(d, 5))

        filas = []
        hace_un_anio = self.hoy - timedelta(days=365)
        d = self.ctx.inicio + timedelta(days=(7 - self.ctx.inicio.weekday()) % 7)
        dias = []
        while d < hace_un_anio:
            dias.append(d)
            d += timedelta(days=7)
        dias += [hace_un_anio + timedelta(days=k) for k in range((self.hoy - hace_un_anio).days)]
        serie = [foto(self.hall, self.inst, d, "org", "") for d in dias]
        _puntuar_riesgo(serie, pesos)
        filas += serie
        principales = sorted((s for s in self.servicios if self.servicios[s].baja is None),
                             key=lambda s: -len(por_srv.get(s, ())))[:12]
        hace_3 = self.hoy - timedelta(days=3 * 365)
        for s in principales:
            d = hace_3 + timedelta(days=(7 - hace_3.weekday()) % 7)
            serie = []
            while d < self.hoy:
                serie.append(foto(por_srv.get(s, []), inst_por_srv.get(s, []), d, "service", self.servicios[s].id))
                d += timedelta(days=7)
            _puntuar_riesgo(serie, pesos)
            filas += serie
        self.r.insertar(M("sw_risk_snapshots"), filas)

    # ── 5. ALM ────────────────────────────────────────────────────────────────
    def alm(self) -> None:
        maximo_tag = self.db.execute(text("SELECT max(cast(substr(asset_tag, 5) AS integer)) FROM alm_assets "
                                          "WHERE organization_id = :o AND asset_tag ~ '^ACT-[0-9]+$'"),
                                     {"o": self.ctx.org_id}).scalar() or 0
        contratos, licencias = self._contratos_y_licencias()
        self._contratos_cpd(contratos)
        self.r.insertar(M("alm_contracts"), contratos)
        self.r.insertar(M("alm_licenses"), licencias)
        # Activos: portátiles (mismo ciclo que su CI) y servidores físicos / red
        activos: list[dict] = []
        asign: list[dict] = []
        instal: list[dict] = []
        n = self._portatiles_alm(maximo_tag, activos, asign, instal)
        self._equipos_cpd(n, activos)
        self.r.insertar(M("alm_assets"), activos)
        self._licencias_nominales(asign)
        self.r.insertar(M("alm_license_assignments"), asign)
        self.r.insertar(M("alm_software_installs"), instal)
        self._renovaciones()

    def _contratos_y_licencias(self) -> tuple[list, list]:
        import uuid
        fab_prov = {}
        contratos, licencias = [], []
        for fab in sorted({x[8] for x in LICENCIAS}):
            fab_prov[fab] = self.proveedor(fab)
        activas_hoy = [p for p in self.base.personas if p.activa_en(self.hoy)]
        self.lic_ids = {}
        for nombre, prod, tipo, plat, metrica, puestos, coste, anio, fab, para in LICENCIAS:
            alta = self.fecha_en(anio)
            cid = str(uuid.uuid4())
            sub = tipo == "subscription"
            if para == "todos":
                puestos = len(activas_hoy) + 10
            elif para == "portatiles":
                puestos = len(activas_hoy) + 25
            contratos.append(dict(id=cid, vendor_id=fab_prov.get(fab), title=f"{'Suscripción' if sub else 'Compra'} {nombre}",
                                  reference=f"CTR-{anio}-{len(contratos) + 101}", type="subscription" if sub else "purchase",
                                  status="active", is_active=True, start_date=alta,
                                  end_date=(date(self.hoy.year + 1, alta.month, min(alta.day, 28)) if sub else None),
                                  renewal_date=(date(self.hoy.year + 1, alta.month, min(alta.day, 28)) if sub else None),
                                  auto_renew=sub, notice_days=60 if sub else None,
                                  total_value=round(coste * max(puestos, 1) * max(1, self.hoy.year - anio), 2) if sub else round(self.rng.uniform(8000, 90000), 2),
                                  annual_value=round(coste * max(puestos, 1), 2) if sub else None,
                                  billing_cycle="annual" if sub else "one_time", currency="EUR", payment_method="transferencia",
                                  po_number=f"PED-{anio}-{self.rng.randint(1000, 9999)}",
                                  cost_center_id=self.rng.choice(self.centros) if self.centros else None, owner_id=self.persona_ti(alta),
                                  notes=f"Contrato de {nombre} con {fab}.", created_by=self.persona_ti(alta), created_at=_dt(alta)))
            lid = str(uuid.uuid4())
            self.lic_ids[nombre] = (lid, alta, para, tipo)
            licencias.append(dict(id=lid, contract_id=cid, vendor_id=fab_prov.get(fab), name=nombre, product_name=prod,
                                  type=tipo, platform=plat, status="active", is_active=True, total_seats=puestos, metric=metrica,
                                  sku=f"SKU-{abs(hash(nombre)) % 100000:05d}", purchase_date=alta,
                                  expiry_date=(date(self.hoy.year + 1, alta.month, min(alta.day, 28)) if sub else None),
                                  purchase_price=None if sub else round(self.rng.uniform(5000, 80000), 2),
                                  annual_cost=round(coste * puestos, 2) if sub else None,
                                  cost_center_id=self.rng.choice(self.centros) if self.centros else None, environment="prod",
                                  is_compliance_req=fab in ("Microsoft", "Oracle", "SAP"), license_key_hint=f"{self.rng.randint(1000, 9999)}",
                                  amortization_months=None if sub else 60, notes=f"Licencia {metrica} de {fab}.", created_at=_dt(alta)))
        return contratos, licencias

    def _contratos_cpd(self, contratos: list) -> None:
        """Contratos de mantenimiento y soporte del CPD."""
        for titulo, fab, tipo, anio in (("Mantenimiento hardware CPD", "Dell", "maintenance", 2016),
                                        ("Soporte 24x7 de red", "Fortinet", "support", 2017),
                                        ("Renting de portátiles", "Lenovo", "lease", 2020),
                                        ("Soporte de base de datos Oracle", "Oracle", "support", 2016),
                                        ("Soporte SAP Enterprise", "SAP", "support", 2016)):
            alta = self.fecha_en(anio)
            contratos.append(dict(vendor_id=self.proveedor(fab), title=titulo, reference=f"CTR-{anio}-{len(contratos) + 101}", type=tipo,
                                  status="active", is_active=True, start_date=alta, end_date=date(self.hoy.year + 1, 12, 31),
                                  renewal_date=date(self.hoy.year + 1, 12, 31), auto_renew=True, notice_days=90,
                                  annual_value=round(self.rng.uniform(6000, 60000), 2), billing_cycle="annual", currency="EUR",
                                  owner_id=self.persona_ti(alta), response_hours=4.0, resolution_hours=24.0,
                                  created_by=self.persona_ti(alta), created_at=_dt(alta)))

    def _portatiles_alm(self, n: int, activos: list, asign: list, instal: list) -> int:
        """Portátiles con su asignación y el software OEM instalado; devuelve el último número de etiqueta."""
        import uuid
        for ci, p, modelo in self.portatiles:
            n += 1
            aid = str(uuid.uuid4())
            baja = ci.baja
            estado = "in_use" if baja is None else self.rng.choice(("disposed", "retired", "disposed"))
            precio = round(self.rng.uniform(900, 1700), 2)
            activos.append(dict(id=aid, name=f"{modelo[0]} {modelo[1]} · {p.nombre}", type="laptop", brand=modelo[0], model=modelo[1],
                                serial_number=f"{modelo[0][:3].upper()}-{ci.alta.year % 100}{n:06d}", asset_tag=f"ACT-{n:04d}",
                                status=estado, condition="good" if baja is None else "poor", is_active=baja is None,
                                assigned_to_id=p.id if baja is None else None, location=self.rng.choice(UBICACIONES["oficina"]),
                                vendor_id=self.proveedor(modelo[0]), purchase_date=ci.alta, purchase_price=precio, currency="EUR",
                                warranty_expiry=ci.alta + timedelta(days=3 * 365), depreciation_years=4,
                                cost_center_id=self.rng.choice(self.centros) if self.centros else None,
                                hostname=ci.hostname, os=ci.extra.get("so"), cpu="Intel Core i7" if ci.alta.year >= 2019 else "Intel Core i5",
                                ram_gb=16 if ci.alta.year >= 2019 else 8, storage_gb=512 if ci.alta.year >= 2019 else 256, ci_id=ci.id,
                                eol_date=ci.alta + timedelta(days=4 * 365),
                                disposal_date=baja if estado == "disposed" else None,
                                disposal_reason="Fin de vida útil (renovación cada 4 años)" if estado == "disposed" else None,
                                disposal_method="Reciclaje certificado con borrado seguro" if estado == "disposed" else None,
                                disposal_value=round(precio * 0.05, 2) if estado == "disposed" else None,
                                notes=None, created_at=_dt(ci.alta)))
            asign.append(dict(resource_type="asset", asset_id=aid, holder_type="user", holder_user_id=p.id, mode="assignment",
                              quantity=1, status="active" if baja is None else "ended", valid_from=ci.alta, valid_to=None,
                              ended_on=baja, end_kind="returned" if baja else None, reason="Puesto de trabajo",
                              source="manual", assigned_by=self.persona_ti(ci.alta), assigned_at=_dt(ci.alta, 9),
                              approved_by=p.manager_id, approved_at=_dt(ci.alta, 8)))
            for lic in ("Windows 11 Pro (OEM)", "Defender para Endpoint P2"):
                lid, lalta, _, _ = self.lic_ids[lic]
                if baja is None or baja > lalta:
                    instal.append(dict(license_id=lid, asset_id=aid, installed_at=_dt(max(ci.alta, lalta), 10),
                                       installed_by=self.persona_ti(ci.alta), version="22H2" if "Windows" in lic else "10.8",
                                       is_active=baja is None))
        return n

    def _equipos_cpd(self, n: int, activos: list) -> None:
        import uuid
        for ci in [c for c in self.cis if c.tipo in ("server", "network", "storage")]:
            n += 1
            aid = str(uuid.uuid4())
            tipo = {"server": "server", "network": "network", "storage": "other"}[ci.tipo]
            modelo = ci.extra.get("modelo") or "Equipo de CPD"
            activos.append(dict(id=aid, name=f"{modelo} · {ci.hostname or ci.name}", type=tipo, brand=modelo.split()[0], model=modelo,
                                serial_number=f"CPD-{ci.alta.year % 100}{n:06d}", asset_tag=f"ACT-{n:04d}",
                                status="in_use" if ci.baja is None else "disposed", condition="good", is_active=ci.baja is None,
                                location=self.rng.choice(UBICACIONES["onprem"]), purchase_date=ci.alta,
                                purchase_price=round(self.rng.uniform(3000, 45000), 2), currency="EUR",
                                warranty_expiry=ci.alta + timedelta(days=5 * 365), depreciation_years=5,
                                hostname=ci.hostname, ci_id=ci.id, maintenance_contract="Mantenimiento hardware CPD",
                                disposal_date=ci.baja, created_at=_dt(ci.alta)))

    def _licencias_nominales(self, asign: list) -> None:
        """Licencias nominales por persona según su área."""
        reglas = {"todos": lambda p: True, "desarrollo": lambda p: bool(p.departamento) and any(k in p.departamento.lower() for k in ("backend", "frontend", "qa", "calidad", "data", "ia")),
                  "diseno": lambda p: bool(p.departamento) and ("dise" in p.departamento.lower() or "ux" in p.departamento.lower()),
                  "ventas": lambda p: bool(p.departamento) and any(k in p.departamento.lower() for k in ("venta", "marketing", "comercial")),
                  "finanzas": lambda p: bool(p.departamento) and any(k in p.departamento.lower() for k in ("finan", "gesti", "rrhh", "direc")),
                  "datos": lambda p: bool(p.departamento) and any(k in p.departamento.lower() for k in ("data", "ia", "pmo", "direc"))}
        for _nombre, (lid, alta, para, tipo) in self.lic_ids.items():
            if para not in reglas or tipo in ("oem",):
                continue
            for p in self.base.personas:
                if not reglas[para](p):
                    continue
                desde = max(p.alta, alta)
                hasta = p.baja
                if hasta and hasta <= desde:
                    continue
                asign.append(dict(resource_type="license", license_id=lid, holder_type="user", holder_user_id=p.id, mode="assignment",
                                  quantity=1, status="active" if hasta is None else "ended", valid_from=desde, valid_to=None,
                                  ended_on=hasta, end_kind="released" if hasta else None, reason="Alta de la persona" if p.alta >= alta else "Despliegue de la licencia",
                                  source="manual", assigned_by=self.persona_ti(desde), assigned_at=_dt(desde, 9)))

    def _renovaciones(self) -> None:
        renov = []
        for _nombre, (lid, alta, _para, tipo) in self.lic_ids.items():
            if tipo != "subscription":
                continue
            for anio in range(max(alta.year + 1, self.ctx.inicio.year + 1), self.hoy.year + 2):
                term = date(anio, alta.month, min(alta.day, 28))
                decision = self.rng.choices(("renew", "reduce", "cancel"), (80, 17, 3))[0] if anio <= self.hoy.year else "renew"
                pasada = term < self.hoy
                renov.append(dict(entity_type="license", license_id=lid, term_date=term, decision=decision,
                                  new_seats=None if decision == "renew" else self.rng.randint(5, 40),
                                  reason={"renew": "Uso por encima del 85 % de los puestos", "reduce": "Puestos sin uso en los últimos 90 días",
                                          "cancel": "Sustituida por otra herramienta corporativa"}[decision],
                                  usage_snapshot=_js({"puestos_usados_pct": self.rng.randint(55, 100), "sin_uso_90d": self.rng.randint(0, 20)}),
                                  status="applied" if pasada else "pending", decided_by=self.persona_ti(term - timedelta(days=45)),
                                  decided_at=_dt(term - timedelta(days=self.rng.randint(20, 60))), applied_at=_dt(term) if pasada else None))
        self.r.insertar(M("alm_renovaciones"), renov)
        sw_lic = []
        mapa = {"Windows Server Datacenter (16 núcleos)": "windows", "SQL Server Enterprise (2 núcleos)": "sqlserver",
                "Red Hat Enterprise Linux Server": "rhel", "VMware vSphere Enterprise Plus": "esxi", "Veeam Universal License": "veeam",
                "SAP ERP usuarios profesionales": "sap", "FortiGate UTP Bundle": "fortios"}
        for lic, clave in mapa.items():
            sw_lic.append(dict(product_id=self.prod[clave]["id"], license_id=self.lic_ids[lic][0], created_by=self.persona_ti(self.hoy),
                               created_at=_dt(self.lic_ids[lic][1])))
        self.r.insertar(M("sw_product_licenses"), sw_lic)

    # ── 6. página de estado y versiones ───────────────────────────────────────
    def estado_y_versiones(self) -> None:
        import uuid
        comps, incs = [], []
        for i, (nombre, grupo, s) in enumerate(COMPONENTES_ESTADO):
            ci = self.servicios.get(s) or self.saas.get(s)
            if not ci:
                continue
            cid = str(uuid.uuid4())
            caidas = []
            d = max(ci.alta, self.ctx.inicio) + timedelta(days=self.rng.randint(10, 90))
            while d < self.hoy:
                impacto = self.rng.choices(("degraded_performance", "partial_outage", "major_outage", "maintenance"), (45, 30, 8, 17))[0]
                ini = _dt(d, self.rng.randint(6, 21), self.rng.randint(0, 59))
                dur = {"degraded_performance": (20, 180), "partial_outage": (15, 240), "major_outage": (30, 600), "maintenance": (60, 240)}[impacto]
                fin = ini + timedelta(minutes=self.rng.randint(*dur))
                titulo = {"degraded_performance": f"Lentitud en {nombre}", "partial_outage": f"Errores intermitentes en {nombre}",
                          "major_outage": f"{nombre} no disponible", "maintenance": f"Mantenimiento programado de {nombre}"}[impacto]
                pasos = ([("investigating", "Estamos investigando el problema."), ("identified", "Identificada la causa: saturación del grupo de conexiones a la base de datos."),
                          ("monitoring", "Aplicada la corrección; seguimos vigilando."), ("resolved", "Servicio restablecido con normalidad.")]
                         if impacto != "maintenance" else
                         [("monitoring", "Comienza la ventana de mantenimiento."), ("resolved", "Mantenimiento finalizado sin incidencias.")])
                paso = (fin - ini) / len(pasos)
                incs.append(dict(component_id=cid, title=titulo, status="resolved", impact=impacto, started_at=ini, resolved_at=fin,
                                 updates=_js([{"time": (ini + paso * k).isoformat(), "status": st, "message": msg}
                                              for k, (st, msg) in enumerate(pasos)])))
                caidas.append((fin - ini).total_seconds() / 60 if impacto in ("partial_outage", "major_outage") and fin.date() > self.hoy - timedelta(days=30) else 0)
                d += timedelta(days=self.rng.randint(25, 120))
            uptime = round(100 - sum(caidas) / (30 * 24 * 60) * 100, 3)
            comps.append(dict(id=cid, name=nombre, description=f"Estado de {nombre}", group_name=grupo, sort_order=i,
                              status="operational" if ci.baja is None else "maintenance", is_public=True, ci_id=ci.id,
                              uptime_30d_pct=uptime, created_at=_dt(ci.alta), updated_at=_dt(self.hoy - timedelta(days=1))))
        self.r.insertar(M("sd_status_components"), comps)
        self.r.insertar(M("sd_status_incidents"), incs)
        rels = []
        for clave, info in self.prod.items():
            if not clave.startswith("propio:"):
                continue
            for v in self.vers[clave]:
                futuro = v is self.vers[clave][-1] and self.rng.random() < 0.5
                fecha = v["release_date"] + (timedelta(days=self.rng.randint(15, 60)) if futuro else timedelta(0))
                rels.append(dict(name=f"{info['name']} {v['version']}", version=v["version"],
                                 status="planned" if futuro and fecha > self.hoy else ("released" if self.rng.random() > 0.04 else "cancelled"),
                                 planned_date=_dt(fecha, 20), released_at=_dt(fecha, 21) if fecha <= self.hoy else None,
                                 notes=self.rng.choice(("Correcciones de seguridad y mejoras de rendimiento.",
                                                        "Nuevas pantallas de informes y corrección de errores.",
                                                        "Actualización de dependencias y del entorno de ejecución.",
                                                        "Mejoras pedidas por los usuarios clave en la última revisión.")),
                                 owner_id=self.persona_ti(fecha), is_active=True, created_at=_dt(fecha - timedelta(days=20))))
        self.r.insertar(M("sd_releases"), rels)

    # ── 7. tickets ↔ CI ───────────────────────────────────────────────────────
    def enlazar_tickets(self) -> int:
        tickets = self.db.execute(text(
            "SELECT id, title, client_id, created_at FROM sd_tickets WHERE organization_id = :o AND ci_id IS NULL "
            "AND ticket_type IN ('incident', 'problem', 'change')"), {"o": self.ctx.org_id}).all()
        if not tickets:
            return 0
        claves = {"correo": "M365", "outlook": "M365", "teams": "M365", "vpn": "idp", "contraseña": "idp", "sso": "idp",
                  "acceso": "idp", "erp": "erp", "factur": "erp", "nómina": "nom", "portal": "pcl", "api": "api", "web": "web",
                  "informe": "bi", "cuadro": "bi", "copia": "bak", "fichero": "fic", "carpeta": "fic", "slack": "Slack",
                  "zoom": "Zoom", "git": "dev", "despliegue": "dev", "intranet": "int"}
        srv_cliente = {srv.extra.get("cliente_id"): s for s, srv in self.servicios.items() if srv.extra.get("cliente_id")}
        cambios = []
        for t in tickets:
            titulo = (t.title or "").lower()
            s = next((v for k, v in claves.items() if k in titulo), None) or srv_cliente.get(t.client_id) \
                or self.rng.choice(("psa", "pcl", "erp", "idp", "int", "api"))
            cuando = t.created_at.date() if t.created_at else self.hoy
            candidatos = [c for c in self.apps_por_servicio.get(s, []) if c.vivo_en(cuando)] or self.apps_por_servicio.get(s, [])
            if not candidatos and s in self.saas:
                candidatos = [self.saas[s]]
            if candidatos:
                cambios.append({"t": t.id, "c": self.rng.choice(candidatos).id})
        if cambios:
            self.db.execute(text("UPDATE sd_tickets SET ci_id = :c WHERE id = :t"), cambios)
        return len(cambios)


def sembrar(db, ctx) -> dict[str, int]:
    from app.models.service_desk.cmdb import ConfigurationItem
    if db.execute(select(ConfigurationItem.id).where(ConfigurationItem.organization_id == ctx.org_id,
                                                     ConfigurationItem.ci_class == "servicio_negocio").limit(1)).first():
        print("  historia.p66: la CMDB de la historia ya existe; nada que sembrar")
        return {}
    s = Sembrador(db, ctx)
    s.zonas()
    s.clases()
    s.infraestructura()
    s.servicios_de_negocio()
    s.puestos()
    s.volcar_cis()
    s.descubrimiento()
    s.catalogo_software()
    s.instancias()
    s.componentes_y_sbom()
    s.vulnerabilidades()
    s.hallazgos()
    s.operacion_software()
    s.riesgo()
    s.alm()
    s.estado_y_versiones()
    enlazados = s.enlazar_tickets()
    if enlazados:
        s.r.sumar("sd_tickets (ci enlazado)", enlazados)
    abiertos = sum(1 for h in s.hall if h["status"] in ("open", "triaged", "in_progress"))
    vencidos = sum(1 for h in s.hall if h["_cerrado"] and h["_cerrado"] > h["_visto"] + timedelta(days=SLA_DIAS[h["severity"]]))
    print(f"  historia.p66: {len(s.cis)} CIs ({sum(1 for c in s.cis if c.baja)} retirados), {len(s.servicios)} servicios, "
          f"{len(s.hall)} hallazgos ({abiertos} abiertos, {vencidos} cerrados fuera de SLA), {enlazados} tickets enlazados a CI")
    return s.r.filas
