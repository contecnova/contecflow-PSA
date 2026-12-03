"""El almacén S3 y el de disco ofrecen lo mismo (03-12-2026).

`S3Service` no tenía `get_file_bytes`, que sí tenía `LocalFileStorage`: en el modo programador (disco) todo iba, y en
el stack Docker y producción (S3) el índice de conocimiento, la descarga con marca de agua, las evidencias de
auditoría y los documentos del portal fallaban con AttributeError.
"""
import io

import pytest

from app.services.s3_service import LocalFileStorage, S3Service


def _publicos(cls) -> set:
    return {n for n, v in vars(cls).items() if callable(v) and not n.startswith("_")}


def test_s3_tiene_todo_lo_que_tiene_el_almacen_de_disco():
    faltan = _publicos(LocalFileStorage) - _publicos(S3Service)
    assert not faltan, f"S3Service no implementa: {sorted(faltan)}"


class _ClienteFalso:
    def __init__(self, objetos):
        self.objetos = objetos

    def get_object(self, Bucket, Key):  # noqa: N803 — firma de boto3
        from botocore.exceptions import ClientError
        if Key not in self.objetos:
            raise ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")
        return {"Body": io.BytesIO(self.objetos[Key])}


def _s3_con(objetos):
    s3 = S3Service.__new__(S3Service)
    s3.client = _ClienteFalso(objetos)
    s3.bucket = "prueba"
    s3.is_available = lambda: True
    return s3


def test_get_file_bytes_de_s3_devuelve_los_bytes():
    assert _s3_con({"a/b.pdf": b"%PDF-1.7"}).get_file_bytes("a/b.pdf") == b"%PDF-1.7"


def test_get_file_bytes_de_s3_sin_objeto_es_file_not_found_como_el_de_disco():
    with pytest.raises(FileNotFoundError):
        _s3_con({}).get_file_bytes("no/existe.pdf")
