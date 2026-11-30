"""30-11-2026: `setup.bat` quedó con saltos LF y cmd.exe dejó de encontrar sus etiquetas
(«El sistema no encuentra la etiqueta por lotes especificada: wait_backend»).

cmd.exe busca las etiquetas de `goto`/`call :x` por bloques; con LF sin CR falla al azar.
bash, al revés, rompe con CRLF. Este test vigila los dos ficheros de entrada.
"""
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]


def _lotes():
    return sorted(
        p for patron in ("*.bat", "*.cmd", "scripts/**/*.bat", "scripts/**/*.cmd")
        for p in RAIZ.glob(patron)
    )


def test_bat_y_cmd_solo_con_crlf():
    malos = []
    for p in _lotes():
        b = p.read_bytes()
        sueltos = b.count(b"\n") - b.count(b"\r\n")
        if sueltos:
            malos.append(f"{p.relative_to(RAIZ)}: {sueltos} saltos LF sin CR")
    assert not malos, "Los .bat/.cmd deben ir en CRLF:\n" + "\n".join(malos)


def test_sh_sin_crlf():
    malos = [
        str(p.relative_to(RAIZ))
        for p in [RAIZ / "setup.sh", *RAIZ.glob("scripts/**/*.sh")]
        if p.exists() and b"\r\n" in p.read_bytes()
    ]
    assert not malos, "Los .sh deben ir en LF: " + ", ".join(malos)
