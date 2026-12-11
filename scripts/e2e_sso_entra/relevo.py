"""Reenvío TCP para la prueba E2E de Entra ID contra la pila Docker (PENDIENTE 62, 11-12-2026).

Corre DENTRO del espacio de red de `contecflow-api` (`--network container:contecflow-api`): su `localhost:8443` pasa
al puerto que el emulador publica en el anfitrión. Así la API usa las mismas URL del proveedor que el navegador.
Uso: python relevo.py <ip_escucha> <puerto_escucha> <host_destino> <puerto_destino>
"""
import socket
import sys
import threading


def _tubo(origen: socket.socket, destino: socket.socket) -> None:
    try:
        while datos := origen.recv(65536):
            destino.sendall(datos)
    except OSError:
        pass
    finally:
        for s in (origen, destino):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass


def main() -> None:
    escucha = (sys.argv[1], int(sys.argv[2]))
    destino = (sys.argv[3], int(sys.argv[4]))
    servidor = socket.socket()
    servidor.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    servidor.bind(escucha)
    servidor.listen(128)
    while True:
        cliente, _ = servidor.accept()
        try:
            remoto = socket.create_connection(destino, timeout=10)
            remoto.settimeout(None)
        except OSError:
            cliente.close()
            continue
        threading.Thread(target=_tubo, args=(cliente, remoto), daemon=True).start()
        threading.Thread(target=_tubo, args=(remoto, cliente), daemon=True).start()


if __name__ == "__main__":
    main()
