"""PENDIENTE 165: errores del worker vistos al instalar la demo (24-12-2026)."""
from __future__ import annotations

import os
import subprocess
import sys
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest

ORG = "1"
RAIZ = Path(__file__).resolve().parents[1]


def test_el_primer_guardado_del_worker_no_falla_por_un_escuchador_tardio():
    """En un proceso nuevo, como el worker: el primer aviso guardado no puede cargar módulos que registren otro
    `after_flush` («deque mutated during iteration»)."""
    codigo = (
        "import app.worker\n"
        "from sqlalchemy import create_engine\n"
        "from sqlalchemy.orm import Session\n"
        "from app.db.base import Base\n"
        "from app.models.enterprise import Notification, NotificationType\n"
        "motor = create_engine('sqlite://')\n"
        "Base.metadata.create_all(motor)\n"
        "with Session(motor) as s:\n"
        "    s.add(Notification(id='n', organization_id='1', user_id='u', title='t',\n"
        "                       type=NotificationType.approval_requested))\n"
        "    s.flush()\n"
        "    s.rollback()\n"
        "print('correcto')\n"
    )
    r = subprocess.run([sys.executable, "-c", codigo], cwd=RAIZ, env=dict(os.environ), capture_output=True,
                       text=True, timeout=180)
    assert r.returncode == 0 and "correcto" in r.stdout, r.stderr[-2000:]


@pytest.mark.parametrize("ambito", ["integrations.webhook.outbound", "collab.webhook.incoming",
                                    "collab.message.channel", "x" * 200])
def test_la_clave_de_la_cuota_cabe_en_su_columna(ambito):
    from app.models.settings import AppSetting
    from app.services.traffic_control_service import _key
    org, a, b = (str(uuid.uuid4()) for _ in range(3))
    clave = _key(ambito, org, a)
    assert len(clave) <= AppSetting.key.type.length
    assert clave == _key(ambito, org, a)
    assert len({clave, _key(ambito, org, b), _key(ambito, b, a)}) == 3


def test_la_clave_corta_sigue_igual():
    from app.services.traffic_control_service import _key
    assert _key("t", ORG, "s") == "traffic.ctrl.t.1.s"


def test_la_cuota_cuenta_y_corta_con_identificadores_reales(db):
    from app.services.traffic_control_service import consume_quota
    datos = dict(scope="integrations.webhook.outbound", tenant_id=ORG, subject=str(uuid.uuid4()) * 2, limit=2,
                 window_seconds=86_400)
    assert [consume_quota(db, **datos)["allowed"] for _ in range(3)] == [True, True, False]


@pytest.mark.parametrize("minoria, con_precision", [(1, False), (6, True)])
def test_la_precision_del_modelo_nunca_es_nan(db, monkeypatch, minoria, con_precision):
    pytest.importorskip("sklearn")
    from app.models.ml_model import MLModel
    from app.services import ml_trainer
    n, columnas = 26, len(ml_trainer.FEATURE_COLUMNS)
    x = [[float(i + c) for c in range(columnas)] for i in range(n)]
    y = [1] * minoria + [0] * (n - minoria)
    monkeypatch.setattr(ml_trainer, "extract_training_dataset", lambda db, org: (x, y, ["p"] * n))
    r = ml_trainer.train_model(db, ORG)
    assert r["status"] == "trained"
    guardada = db.query(MLModel).filter(MLModel.id == r["model_id"]).one().accuracy
    assert (guardada is not None) is con_precision and (r["accuracy_roc_auc"] is not None) is con_precision


def test_una_precision_nan_ya_guardada_se_lee_vacia():
    from app.services.ml_trainer import _precision_valida
    assert _precision_valida(float("nan")) is None and _precision_valida(None) is None
    assert _precision_valida(0.0) == 0.0


def test_una_fuente_desconocida_no_corta_la_sincronizacion(db):
    from app.models.alm_uso import ALMUsoConexion, ALMUsoSincronizacion
    from app.services.alm_uso.sincronizacion import sincronizar_pendientes
    for fuente in ("Fuente retirada 1", "Fuente retirada 2"):
        db.add(ALMUsoConexion(id=str(uuid.uuid4()), organization_id=ORG, proveedor=fuente, activa=True))
    db.commit()
    r = sincronizar_pendientes(db, ORG)
    assert r["errores"] == r["sincronizadas"] == 2
    hechas = db.query(ALMUsoSincronizacion).filter(ALMUsoSincronizacion.proveedor.like("Fuente retirada%")).all()
    assert {s.estado for s in hechas} == {"error"} and all("UNKNOWN_PROVIDER" in s.errores for s in hechas)


@pytest.mark.parametrize("tabla, campo", [("alm_uso_conexiones", "proveedor"), ("alm_uso_evidencias", "fuente"),
                                          ("alm_uso_mapeos", "fuente"), ("alm_uso_derechos", "fuente")])
def test_la_demo_usa_fuentes_que_existen(tabla, campo):
    from app.db.seed_parts.historia.zz_relleno import AJUSTES, APAGADAS
    from app.services.alm_uso.proveedores import proveedores
    fila = {campo: "Summit Construcciones S.A. 2"}
    AJUSTES[tabla](SimpleNamespace(ctx=SimpleNamespace(elegir=lambda v: v[0])), fila)
    assert fila[campo] in {p.clave for p in proveedores()}
    assert "alm_uso_conexiones" in APAGADAS


def test_la_demo_no_inventa_imagenes_de_marca():
    """PENDIENTE 166: el logotipo apuntaba a un fichero que no existe y la cabecera enseñaba una imagen rota."""
    from app.db.seed_parts.historia.zz_relleno import AJUSTES
    fila = {"logo_clave": "OB-H0001", "logo_url": "https://intranet.example.com/1", "favicon_url": "x", "app_name": "C"}
    AJUSTES["org_brandings"](None, fila)
    assert fila == {"logo_clave": None, "logo_url": None, "favicon_url": None, "app_name": "C"}
