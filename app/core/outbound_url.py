"""Validación de URLs y hosts salientes: el ÚNICO guardia SSRF de la aplicación.

Motivo (auditoría 2026-08, docs/AUDIT_2026_08_SECOND_PASS.md §1.9): había 45 sitios
haciendo `urllib.request.urlopen(...)` sin restringir el esquema. `urlopen` acepta
`file://`, `ftp://` y `data:`, así que una URL de configuración manipulada puede
convertirse en lectura de ficheros locales, y un host interno en SSRF.

Auditoría 22-11-2026 (01 M7, 02 C4/A20/A27/A28/M59/M80/M94, 03 A-RZ4): había
**tres validadores más** (webhooks de empresa, acciones de automatizaciones y
aprovisionamiento de reservas, más el de discovery OIDC) con listas de redes
distintas, y ~30 ficheros que llamaban a `httpx` sin pasar por aquí. Desde el
23-11-2026 todos delegan en este módulo, que además:

- bloquea todo lo que no sea una IP **global** (antes pasaban CGN 100.64/10,
  NAT64 con IPv4 interna y nombres de metadatos de nube);
- valida hosts sin URL (SMTP, IMAP, SNMP, SSH: `validar_host_saliente`);
- ofrece cliente síncrono y asíncrono que comprueban la IP a la que DE VERDAD se
  conecta (cierra el DNS rebinding / TOCTOU entre validar y conectar) y cada
  redirección;
- fija el origen al paginar (`mismo_origen`): un `next` de la respuesta no
  puede llevarse el token a otro host.

Uso:

    from app.core.outbound_url import validate_outbound_url, cliente_httpx
    url = validate_outbound_url(url, field="webhook_url")      # al guardar
    with cliente_httpx(timeout=10) as c:                       # al llamar
        c.post(url, json=...)

`tests/test_ssrf_validador_unico.py` prohíbe `httpx.get/post/Client/...` fuera
de la lista de ficheros revisados (`REVISADOS`, con su motivo; docs/seguridad/entrada_y_salida.md).
"""
from __future__ import annotations

import http.client
import ipaddress
import socket
import urllib.request
from typing import Optional
from urllib.parse import urlparse

from app.core.codigos_de_error import error
import base64
import httpx
import ssl
from app.core.codigos_de_error import ErrorConCodigo
from app.core.errores import ErrorDeDominio

ALLOWED_SCHEMES = frozenset({"http", "https"})

_LOCAL_HOSTNAMES = frozenset({"localhost", "localhost.localdomain"})

#: Nombres de los servicios de metadatos de nube: nunca son un destino legítimo.
_METADATA_HOSTNAMES = frozenset({
    "metadata", "metadata.google", "metadata.google.internal",
    "metadata.azure.com", "instance-data", "instance-data.ec2.internal",
})

_NAT64 = ipaddress.ip_network("64:ff9b::/96")


def validate_outbound_url(url: str, field: str = "url", *, require_https: bool = False) -> str:
    """Devuelve la URL si es segura para una petición saliente; si no, lanza 400.

    Rechaza:
    - esquemas distintos de http/https (mata `file://`, `ftp://`, `data:`)
    - URLs sin host o con credenciales en la URL (`https://user:pass@host`)
    - localhost, dominios `.local`/`.internal` y nombres de metadatos de nube
    - literales IP y nombres que resuelvan a algo que no sea IP global
      (privadas, loopback, link-local, CGN, reservadas, multicast, NAT64 interna)

    Los hosts internos legítimos (p. ej. un Jira on-premise) se declaran en
    `OUTBOUND_PRIVATE_HOSTS_ALLOWED`.

    Esto valida la URL; para la petición usa `abrir()` (urllib),
    `cliente_httpx()` o `cliente_httpx_async()`, que además validan cada
    redirección y la IP a la que de verdad se conecta.
    """
    parsed = urlparse(url or "")
    scheme = parsed.scheme.lower()

    if require_https:
        if scheme != "https":
            raise error(400, "url_debe_ser_https", detail=f"{field} debe ser una URL HTTPS", campo=field)
    elif scheme not in ALLOWED_SCHEMES:
        raise error(400, "url_esquema_no_valido", campo=field, esquema=scheme or 'ningún esquema')

    if parsed.username or parsed.password:
        raise error(400, "url_con_credenciales", campo=field)

    validar_host_saliente(parsed.hostname or "", field=field)
    return url


def validar_url_o_valueerror(url: str, field: str = "url", *, require_https: bool = False) -> str:
    """Igual que `validate_outbound_url`, pero lanza `ErrorConCodigo` (un `ValueError`).

    Para servicios cuyos llamadores ya hacen `except ValueError` (webhooks,
    flujos de reservas, automatizaciones): el código y los parámetros se
    conservan, así que la API sigue respondiendo traducible.
    """

    try:
        return validate_outbound_url(url, field=field, require_https=require_https)
    except ErrorDeDominio as exc:
        raise ErrorConCodigo(exc.code or "url_no_valida", detail=str(exc.detail), **(exc.params or {})) from exc


def validar_host_saliente(host: str, field: str = "host") -> list:
    """Comprueba un host (sin URL: SMTP, IMAP, SNMP, SSH...) y devuelve sus IPs.

    Lanza 400 si es local, de metadatos o resuelve a una red no global. Devuelve
    las IPs resueltas (vacía si es un host permitido explícitamente o no
    resuelve) para que quien conecte por UDP/sockets propios use una de ellas y
    no vuelva a resolver (DNS rebinding).
    """
    hostname = (host or "").strip().lower().rstrip(".")
    if hostname.startswith("[") and hostname.endswith("]"):
        hostname = hostname[1:-1]
    if not hostname:
        raise error(400, "url_sin_host", detail=f"{field} debe incluir hostname", campo=field)

    if hostname in _hosts_privados_permitidos():
        return []

    if (hostname in _LOCAL_HOSTNAMES or hostname.endswith(".local") or hostname.endswith(".internal")
            or hostname.endswith(".localhost") or hostname in _METADATA_HOSTNAMES):
        raise error(400, "url_host_local", detail=f"{field} no puede apuntar a hosts locales", campo=field)

    try:
        ip_obj = ipaddress.ip_address(hostname.split("%", 1)[0])
    except ValueError:
        ip_obj = None

    if ip_obj is not None:
        if _es_red_prohibida(ip_obj):
            raise error(400, "url_red_no_permitida", campo=field)
        return [ip_obj]

    ips = _resolver(hostname)
    if any(_es_red_prohibida(ip) for ip in ips):
        raise error(400, "url_red_no_permitida", campo=field)
    return ips


def es_red_prohibida(ip_str: str) -> bool:
    """`True` si la IP (texto) no es un destino saliente aceptable."""
    try:
        return _es_red_prohibida(ipaddress.ip_address(str(ip_str).split("%", 1)[0]))
    except ValueError:
        return True


def es_ip_de_red_local(ip_str: str) -> bool:
    """`True` si la IP (texto) es de esta máquina o de una red privada (bucle, privada, enlace local).

    La clasificación de IP vive solo aquí (un solo guardia). La usa el conocimiento para decidir
    qué proveedor de IA es «local» (`app/services/conocimiento/proveedores.py`). Un texto que no es
    IP no es local (no se resuelven nombres: fallar cerrado).
    """
    try:
        ip = ipaddress.ip_address(str(ip_str).split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return ip.is_loopback or ip.is_private or ip.is_link_local


def _es_red_prohibida(ip_obj) -> bool:
    if isinstance(ip_obj, ipaddress.IPv6Address):
        if ip_obj.ipv4_mapped is not None:
            return _es_red_prohibida(ip_obj.ipv4_mapped)
        if ip_obj in _NAT64:
            return _es_red_prohibida(ipaddress.IPv4Address(int(ip_obj) & 0xFFFFFFFF))
    return (
        not ip_obj.is_global
        or ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def _resolver(hostname: str) -> list:
    """Las IPs del nombre. Si no resuelve, ninguna: la petición fallará sola."""
    try:
        infos = socket.getaddrinfo(hostname, None)
    except (socket.gaierror, UnicodeError, OSError):
        return []
    ips = []
    for info in infos:
        try:
            ips.append(ipaddress.ip_address(info[4][0].split("%", 1)[0]))
        except ValueError:
            continue
    return ips


def _hosts_privados_permitidos() -> set[str]:
    from app.core.config import settings

    crudo = getattr(settings, "OUTBOUND_PRIVATE_HOSTS_ALLOWED", "") or ""
    return {h.strip().lower() for h in crudo.split(",") if h.strip()}


def mismo_origen(base: str, siguiente: str) -> bool:
    """`True` si `siguiente` tiene el mismo esquema, host y puerto que `base`.

    Para paginación (`next`, `@odata.nextLink`): sin esto la respuesta remota
    decide a qué host se manda el token en la siguiente página.
    """
    a, b = urlparse(base or ""), urlparse(siguiente or "")
    return (a.scheme.lower(), (a.hostname or "").lower(), a.port) == (
        b.scheme.lower(), (b.hostname or "").lower(), b.port)


# ── Peticiones: redirecciones y DNS rebinding (auditoría 2026-11) ────────────

_PUERTO_POR_ESQUEMA = {"http": 80, "https": 443, "socks4": 1080, "socks5": 1080, "socks5h": 1080}


def _destinos_de_proxy() -> set[tuple[str, int]]:
    """Los proxies de salida configurados (host y puerto): conectar con ellos es legítimo.

    Por destino exacto, no por host: con un proxy local (`HTTPS_PROXY=http://127.0.0.1:3128`) eximir el host dejaba
    pasar cualquier puerto de loopback (medido 11-12-2026, PENDIENTE 62). Las listas de exclusión (`NO_PROXY` y
    `*_NO_PROXY`, que `getproxies()` devuelve como `no`/`…_no`) no son proxies y se ignoran.
    """
    destinos = set()
    for clave, valor in urllib.request.getproxies().items():
        if clave == "no" or clave.endswith("_no") or not valor or "," in valor:
            continue
        try:
            p = urlparse(valor if "://" in valor else f"http://{valor}")
            puerto = p.port or _PUERTO_POR_ESQUEMA.get(p.scheme.lower())
        except ValueError:
            continue
        if p.hostname and puerto:
            destinos.add((p.hostname.lower(), puerto))
    return destinos


#: Lo que dicen OpenSSL/Python, Node/Bun, Go, curl y git cuando el certificado no lo firma una CA de
#: confianza (el caso típico: un proxy que inspecciona TLS con su CA propia). En minúsculas.
SENALES_TLS_NO_CONFIABLE = (
    "certificate_verify_failed", "certificate verify failed", "self signed certificate", "self-signed certificate",
    "unable to get local issuer certificate", "self_signed_cert_in_chain", "unable_to_get_issuer_cert_locally",
    "unable_to_verify_leaf_signature", "depth_zero_self_signed_cert", "certificate signed by unknown authority",
    "ssl certificate problem",
    # 14-12-2026: la imagen real de OpenCode 1.2.10 (Bun) detrás de un proxy que inspecciona TLS, sin su CA, solo da
    # este texto (el de UNABLE_TO_VERIFY_LEAF_SIGNATURE, sin el código): caía en «error del motor» genérico.
    "unable to verify the first certificate",
)


def es_fallo_de_confianza_tls(origen) -> bool:
    """¿El fallo (excepción, con su cadena de causas, o texto de un log) es de certificado no confiable?"""
    vistos = 0
    actual = origen
    while isinstance(actual, BaseException) and vistos < 10:
        if isinstance(actual, ssl.SSLCertVerificationError):
            return True
        if any(senal in str(actual).lower() for senal in SENALES_TLS_NO_CONFIABLE):
            return True
        actual = actual.__cause__ or actual.__context__
        vistos += 1
    if isinstance(origen, (str, bytes)):
        texto = origen.decode("utf-8", "replace") if isinstance(origen, bytes) else origen
        return any(senal in texto.lower() for senal in SENALES_TLS_NO_CONFIABLE)
    return False


class ConexionBloqueada(RuntimeError):
    """La IP a la que se ha conectado es interna (DNS rebinding o redirección).

    No es un `OSError` a propósito: httpcore convierte los `OSError` de la
    conexión en `ConnectError` genérico y el bloqueo se confundiría con un
    destino caído.

    Lleva `codigo` y `params` (`url_red_no_permitida`): `resumen_de_error` lo enseña con el texto del catálogo
    («… apunta a una red no permitida») en vez del genérico; la IP solo va al registro.
    """

    def __init__(self, mensaje: str, host: str = "") -> None:
        super().__init__(mensaje)
        self.codigo = "url_red_no_permitida"
        self.params = {"campo": host}


def comprobar_conexion(host: str, peer_ip: str, puerto: int | None = None) -> None:
    """Tras conectar: la IP real no puede ser interna salvo host permitido o proxy (host y `puerto` exactos)."""
    host = (host or "").lower()
    if host in _hosts_privados_permitidos() or (puerto is not None and (host, puerto) in _destinos_de_proxy()):
        return
    try:
        ip = ipaddress.ip_address(peer_ip.split("%", 1)[0])
    except ValueError:
        return
    if _es_red_prohibida(ip):
        raise ConexionBloqueada(f"Conexion saliente bloqueada: {host} resolvio a una red no permitida ({ip})", host)


class _ConexionHTTP(http.client.HTTPConnection):
    def connect(self):
        super().connect()
        comprobar_conexion(self.host, self.sock.getpeername()[0], self.port)


class _ConexionHTTPS(http.client.HTTPSConnection):
    def connect(self):
        super().connect()
        comprobar_conexion(self.host, self.sock.getpeername()[0], self.port)


class _ManejadorHTTP(urllib.request.HTTPHandler):
    def http_open(self, req):
        return self.do_open(_ConexionHTTP, req)


class _ManejadorHTTPS(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_ConexionHTTPS, req, context=self._context)


class _RedireccionValidada(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_outbound_url(newurl, field="redireccion")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def abrir(req, timeout: float = 15):
    """`urllib.request.urlopen` con la URL, cada redirección y la IP final validadas."""
    url = req.full_url if isinstance(req, urllib.request.Request) else req
    validate_outbound_url(url)
    opener = urllib.request.build_opener(_ManejadorHTTP(), _ManejadorHTTPS(), _RedireccionValidada())
    return opener.open(req, timeout=timeout)


def cabecera_basic(usuario: str, clave: str) -> str:
    """Valor de `Authorization` para HTTP Basic (RFC 7617): «Basic base64(usuario:clave)»."""
    return "Basic " + base64.b64encode(f"{usuario}:{clave}".encode()).decode()


def _validar_peticion(request) -> None:
    """Hook de petición: la URL de cada petición (también la primera) se valida."""
    validate_outbound_url(str(request.url), field="url")


def _validar_redireccion(response) -> None:
    if response.next_request is not None:
        validate_outbound_url(str(response.next_request.url), field="redireccion")


def _montajes_de_proxy(transporte, kwargs) -> None:
    """Proxy explícito del entorno (`HTTPS_PROXY`, `HTTP_PROXY`, `ALL_PROXY` y `NO_PROXY`) con el transporte vigilado.

    httpx no aplica los proxies del entorno cuando se le pasa un transporte propio, y este cliente
    siempre pasa el suyo: detrás de un proxy corporativo las salidas iban directas y fallaban
    (PENDIENTE 44, medido 09-12-2026). Se montan aquí, uno por patrón, con el mismo transporte, así
    que la validación de cada petición, de cada redirección y de la IP final (la del proxy, que es
    legítima: `_destinos_de_proxy`) sigue igual. Si quien llama da su transporte o sus montajes, o
    `trust_env=False`, no se toca nada.
    """
    if "transport" in kwargs or "mounts" in kwargs or not kwargs.get("trust_env", True):
        return
    # import tardío: httpx._utils no se carga al arrancar
    from httpx._utils import get_environment_proxies

    verify = kwargs.get("verify", True)
    montajes = {patron: (transporte(verify=verify, proxy=url) if url else None)
                for patron, url in get_environment_proxies().items()}
    if any(montajes.values()):
        kwargs["mounts"] = montajes


def cliente_httpx(**kwargs):
    """`httpx.Client` con cada petición, cada redirección y la IP final validadas."""
    # import tardío: httpcore no se carga al arrancar
    import httpcore

    class _Red(httpcore.SyncBackend):
        # Se comprueba al abrir el socket, antes de mandar un solo byte.
        def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
            flujo = super().connect_tcp(host, port, timeout=timeout, local_address=local_address,
                                        socket_options=socket_options)
            peer = flujo.get_extra_info("server_addr")
            if peer:
                try:
                    comprobar_conexion(host, peer[0], port)
                except ConexionBloqueada:
                    flujo.close()
                    raise
            return flujo

    class _Transporte(httpx.HTTPTransport):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self._pool._network_backend = _Red()  # httpcore 1.x

    hooks = kwargs.pop("event_hooks", {}) or {}
    hooks = {
        **hooks,
        "request": [_validar_peticion, *hooks.get("request", [])],
        "response": [*hooks.get("response", []), _validar_redireccion],
    }
    _montajes_de_proxy(_Transporte, kwargs)
    kwargs.setdefault("transport", _Transporte(verify=kwargs.pop("verify", True)))
    return httpx.Client(event_hooks=hooks, **kwargs)


def cliente_httpx_async(**kwargs):
    """`httpx.AsyncClient` con las mismas garantías que `cliente_httpx`."""
    # import tardío: httpcore no se carga al arrancar
    import httpcore
    # import tardío: httpcore._backends.auto no se carga al arrancar
    from httpcore._backends.auto import AutoBackend

    class _Red(AutoBackend):
        async def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
            flujo = await super().connect_tcp(host, port, timeout=timeout, local_address=local_address,
                                              socket_options=socket_options)
            peer = flujo.get_extra_info("server_addr")
            if peer:
                try:
                    comprobar_conexion(host, peer[0], port)
                except ConexionBloqueada:
                    await flujo.aclose()
                    raise
            return flujo

    class _Transporte(httpx.AsyncHTTPTransport):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self._pool._network_backend = _Red()  # httpcore 1.x

    async def _peticion(request):
        _validar_peticion(request)

    async def _redireccion(response):
        _validar_redireccion(response)

    hooks = kwargs.pop("event_hooks", {}) or {}
    hooks = {
        **hooks,
        "request": [_peticion, *hooks.get("request", [])],
        "response": [*hooks.get("response", []), _redireccion],
    }
    _montajes_de_proxy(_Transporte, kwargs)
    kwargs.setdefault("transport", _Transporte(verify=kwargs.pop("verify", True)))
    _ = httpcore  # httpcore 1.x es requisito del transporte
    return httpx.AsyncClient(event_hooks=hooks, **kwargs)


def peticion(metodo: str, url: str, *, field: str = "url", require_https: bool = False,
             timeout: Optional[float] = None, **kwargs):
    """Petición única validada (equivale a `httpx.request` pero segura).

    Sustituye a `httpx.get/post/request(...)` sueltos: valida la URL con el
    campo de origen (para que el error diga qué configuración está mal) y la
    hace con `cliente_httpx`. `follow_redirects` se respeta y cada salto se
    valida; httpx quita `Authorization` al cambiar de origen.
    """
    validate_outbound_url(url, field=field, require_https=require_https)
    seguir = kwargs.pop("follow_redirects", False)
    with cliente_httpx(timeout=timeout if timeout is not None else 15.0, follow_redirects=seguir) as c:
        return c.request(metodo, url, **kwargs)
