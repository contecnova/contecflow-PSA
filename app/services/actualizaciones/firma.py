"""Firma SSH del manifiesto de una versión (formato SSHSIG de OpenSSH). Biblioteca estándar + `cryptography` opcional.

`scripts/release.py publicar` firma `MANIFIESTO.json` con la misma clave SSH que firma la etiqueta
(`ssh-keygen -Y sign -n contecflow-version`), y deja `MANIFIESTO.json.sig`. El manifiesto lleva el SHA-256 de cada
artefacto (también el paquete `contecflow-<v>.tar.gz`), así que una firma válida del manifiesto cubre el paquete.

La verificación se hace contra los firmantes permitidos **de la instalación** (`versiones/firmantes_permitidos`,
formato `allowed_signers`), nunca contra los del paquete descargado: el ancla de confianza es local.

Claves admitidas: `ssh-ed25519` (la de OpenSSH por defecto). Con `cryptography` se verifica con ella; sin ella
(el anfitrión de Docker que lanza `scripts/actualizar.py` puede no tenerla) con la verificación de referencia de
RFC 8032 escrita aquí. Cualquier otro tipo de clave se rechaza (no se da por buena una firma que no se sabe comprobar).
"""
from __future__ import annotations

import base64
import hashlib
import struct
from typing import Optional

ESPACIO_DE_NOMBRES = "contecflow-version"
_MAGIA = b"SSHSIG"
_CABECERA = "-----BEGIN SSH SIGNATURE-----"
_PIE = "-----END SSH SIGNATURE-----"
TIPO_ED25519 = "ssh-ed25519"


class FirmaNoValida(Exception):
    """La firma no existe, no se entiende, no es de un firmante permitido o no cuadra con el contenido."""


# ── Formato de cable de SSH ───────────────────────────────────────────────────

def _cadena(datos: bytes) -> bytes:
    return struct.pack(">I", len(datos)) + datos


def _leer(buf: bytes, pos: int) -> tuple[bytes, int]:
    if pos + 4 > len(buf):
        raise FirmaNoValida("firma truncada")
    n = struct.unpack(">I", buf[pos:pos + 4])[0]
    if pos + 4 + n > len(buf):
        raise FirmaNoValida("firma truncada")
    return buf[pos + 4:pos + 4 + n], pos + 4 + n


def _clave_publica_ed25519(blob: bytes) -> bytes:
    tipo, pos = _leer(blob, 0)
    if tipo.decode("ascii", "replace") != TIPO_ED25519:
        raise FirmaNoValida(f"tipo de clave no admitido: {tipo.decode('ascii', 'replace')} (solo {TIPO_ED25519})")
    clave, _ = _leer(blob, pos)
    if len(clave) != 32:
        raise FirmaNoValida("clave ed25519 de longitud incorrecta")
    return clave


def _blob_de_clave(clave32: bytes) -> bytes:
    return _cadena(TIPO_ED25519.encode()) + _cadena(clave32)


def _datos_firmados(espacio: str, algoritmo: str, contenido: bytes) -> bytes:
    resumen = hashlib.new(algoritmo, contenido).digest()
    return _MAGIA + _cadena(espacio.encode()) + _cadena(b"") + _cadena(algoritmo.encode()) + _cadena(resumen)


# ── Firmantes permitidos (allowed_signers) ────────────────────────────────────

def leer_firmantes(texto: str) -> list[dict]:
    """Líneas `principales [opciones] tipo clave [comentario]`; se ignoran comentarios y tipos no admitidos.
    Respeta la opción `namespaces="..."` (si la línea la trae y no incluye el nuestro, no vale)."""
    firmantes = []
    for linea in (texto or "").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#"):
            continue
        partes = linea.split()
        if len(partes) < 3:
            continue
        principales, resto = partes[0], partes[1:]
        opciones = ""
        if not (resto[0].startswith("ssh-") or resto[0].startswith("ecdsa-") or resto[0].startswith("sk-")):
            opciones, resto = resto[0], resto[1:]
        if len(resto) < 2 or resto[0] != TIPO_ED25519:
            continue
        if "namespaces=" in opciones:
            valor = opciones.split("namespaces=", 1)[1].split(",cert-authority")[0].strip('"')
            if ESPACIO_DE_NOMBRES not in [v.strip() for v in valor.split(",")]:
                continue
        try:
            clave = _clave_publica_ed25519(base64.b64decode(resto[1]))
        except (ValueError, FirmaNoValida):
            continue
        firmantes.append({"principales": principales.split(","), "clave": clave})
    return firmantes


# ── Ed25519 (RFC 8032, verificación de referencia) ────────────────────────────

_P = 2 ** 255 - 19
_Q = 2 ** 252 + 27742317777372353535851937790883648493
_D = -121665 * pow(121666, _P - 2, _P) % _P
_RAIZ_M1 = pow(2, (_P - 1) // 4, _P)


def _recuperar_x(y: int, signo: int) -> Optional[int]:
    if y >= _P:
        return None
    x2 = (y * y - 1) * pow(_D * y * y + 1, _P - 2, _P) % _P
    if x2 == 0:
        return None if signo else 0
    x = pow(x2, (_P + 3) // 8, _P)
    if (x * x - x2) % _P:
        x = x * _RAIZ_M1 % _P
    if (x * x - x2) % _P:
        return None
    if (x & 1) != signo:
        x = _P - x
    return x


def _sumar(a, b):
    x1, y1, z1, t1 = a
    x2, y2, z2, t2 = b
    aa = (y1 - x1) * (y2 - x2) % _P
    bb = (y1 + x1) * (y2 + x2) % _P
    cc = t1 * 2 * _D * t2 % _P
    dd = z1 * 2 * z2 % _P
    e, f, g, h = bb - aa, dd - cc, dd + cc, bb + aa
    return (e * f % _P, g * h % _P, f * g % _P, e * h % _P)


def _multiplicar(s: int, punto):
    r = (0, 1, 1, 0)
    while s:
        if s & 1:
            r = _sumar(r, punto)
        punto = _sumar(punto, punto)
        s >>= 1
    return r


def _descomprimir(s: bytes):
    if len(s) != 32:
        return None
    y = int.from_bytes(s, "little")
    signo = y >> 255
    y &= (1 << 255) - 1
    x = _recuperar_x(y, signo)
    return None if x is None else (x, y, 1, x * y % _P)


_GY = 4 * pow(5, _P - 2, _P) % _P
_G = (_recuperar_x(_GY, 0), _GY, 1, _recuperar_x(_GY, 0) * _GY % _P)


def ed25519_valida_puro(publica: bytes, mensaje: bytes, firma: bytes) -> bool:
    """Verificación Ed25519 sin dependencias (RFC 8032 §5.1.7)."""
    if len(publica) != 32 or len(firma) != 64:
        return False
    a = _descomprimir(publica)
    r = _descomprimir(firma[:32])
    if a is None or r is None:
        return False
    s = int.from_bytes(firma[32:], "little")
    if s >= _Q:
        return False
    h = int.from_bytes(hashlib.sha512(firma[:32] + publica + mensaje).digest(), "little") % _Q
    izq = _multiplicar(s, _G)
    der = _sumar(r, _multiplicar(h, a))
    return (izq[0] * der[2] - der[0] * izq[2]) % _P == 0 and (izq[1] * der[2] - der[1] * izq[2]) % _P == 0


def ed25519_valida(publica: bytes, mensaje: bytes, firma: bytes) -> bool:
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    except ImportError:  # pragma: no cover - depende del intérprete del anfitrión
        return ed25519_valida_puro(publica, mensaje, firma)
    try:
        Ed25519PublicKey.from_public_bytes(publica).verify(firma, mensaje)
        return True
    except (InvalidSignature, ValueError):
        return False


# ── Verificar y firmar ────────────────────────────────────────────────────────

def _desarmar(armada: str) -> bytes:
    texto = (armada or "").strip()
    if not texto.startswith(_CABECERA) or _PIE not in texto:
        raise FirmaNoValida("no es una firma SSH (falta la cabecera SSH SIGNATURE)")
    cuerpo = texto[len(_CABECERA):texto.index(_PIE)]
    try:
        return base64.b64decode("".join(cuerpo.split()), validate=True)
    except ValueError as e:
        raise FirmaNoValida("firma SSH mal codificada") from e


def verificar(contenido: bytes, firma_armada: str, firmantes_texto: str) -> str:
    """Comprueba la firma SSHSIG de `contenido`. Devuelve el principal (correo) del firmante permitido.
    Lanza `FirmaNoValida` si algo no cuadra."""
    blob = _desarmar(firma_armada)
    if not blob.startswith(_MAGIA):
        raise FirmaNoValida("no es una firma SSHSIG")
    pos = len(_MAGIA)
    if pos + 4 > len(blob) or struct.unpack(">I", blob[pos:pos + 4])[0] != 1:
        raise FirmaNoValida("versión de SSHSIG no admitida")
    pos += 4
    clave_blob, pos = _leer(blob, pos)
    espacio, pos = _leer(blob, pos)
    _reservado, pos = _leer(blob, pos)
    algoritmo, pos = _leer(blob, pos)
    firma_blob, pos = _leer(blob, pos)
    if espacio.decode("utf-8", "replace") != ESPACIO_DE_NOMBRES:
        raise FirmaNoValida(f"espacio de nombres de la firma inesperado: {espacio.decode('utf-8', 'replace')}")
    algoritmo_txt = algoritmo.decode("ascii", "replace")
    if algoritmo_txt not in ("sha512", "sha256"):
        raise FirmaNoValida(f"resumen no admitido: {algoritmo_txt}")
    clave = _clave_publica_ed25519(clave_blob)
    tipo_firma, p2 = _leer(firma_blob, 0)
    if tipo_firma.decode("ascii", "replace") != TIPO_ED25519:
        raise FirmaNoValida("tipo de firma no admitido")
    bruta, _ = _leer(firma_blob, p2)
    permitidos = [f for f in leer_firmantes(firmantes_texto) if f["clave"] == clave]
    if not permitidos:
        raise FirmaNoValida("la clave que firma no está en los firmantes permitidos de esta instalación")
    if not ed25519_valida(clave, _datos_firmados(ESPACIO_DE_NOMBRES, algoritmo_txt, contenido), bruta):
        raise FirmaNoValida("la firma no corresponde al contenido (manifiesto alterado o firma de otro fichero)")
    return permitidos[0]["principales"][0]


def firmar(contenido: bytes, clave_privada_openssh: bytes) -> str:
    """Firma SSHSIG armada (lo mismo que `ssh-keygen -Y sign -n contecflow-version`). Requiere `cryptography`.
    La usan `scripts/release.py` cuando no hay `ssh-keygen` y las pruebas (con una clave de prueba)."""
    # import tardío: cryptography.hazmat.primitives no se carga al arrancar
    from cryptography.hazmat.primitives import serialization
    # import tardío: cryptography.hazmat.primitives.asymmetric.ed25519 no se carga al arrancar
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    privada = serialization.load_ssh_private_key(clave_privada_openssh, password=None)
    if not isinstance(privada, Ed25519PrivateKey):
        raise FirmaNoValida(f"solo se firma con claves {TIPO_ED25519}")
    publica = privada.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    bruta = privada.sign(_datos_firmados(ESPACIO_DE_NOMBRES, "sha512", contenido))
    blob = (_MAGIA + struct.pack(">I", 1) + _cadena(_blob_de_clave(publica)) + _cadena(ESPACIO_DE_NOMBRES.encode())
            + _cadena(b"") + _cadena(b"sha512") + _cadena(_cadena(TIPO_ED25519.encode()) + _cadena(bruta)))
    b64 = base64.b64encode(blob).decode()
    return _CABECERA + "\n" + "\n".join(b64[i:i + 70] for i in range(0, len(b64), 70)) + "\n" + _PIE + "\n"


def linea_de_firmante(correo: str, clave_privada_openssh: bytes) -> str:
    """Línea `allowed_signers` de la clave pública de una privada (para las pruebas y la documentación)."""
    # import tardío: cryptography.hazmat.primitives no se carga al arrancar
    from cryptography.hazmat.primitives import serialization

    privada = serialization.load_ssh_private_key(clave_privada_openssh, password=None)
    publica = privada.public_key().public_bytes(serialization.Encoding.OpenSSH, serialization.PublicFormat.OpenSSH)
    return f"{correo} {publica.decode()}"
