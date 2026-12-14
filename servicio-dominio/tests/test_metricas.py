from datetime import datetime, timezone
from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from app import main, metricas


def test_metricas_401_sin_clave(monkeypatch):
    monkeypatch.setenv('EP3_API_KEY', 'm' * 32)
    assert TestClient(main.app).get('/metricas').status_code == 401


def test_metricas_200_con_clave_y_sin_datos(monkeypatch):
    monkeypatch.setenv('EP3_API_KEY', 'm' * 32)
    db = MagicMock()
    db.__enter__.return_value = db
    monkeypatch.setattr(main.psycopg, 'connect', lambda *a, **k: db)
    db.execute.return_value.fetchone.side_effect = [(0, 0, 0, 0, 0, None, None), (0, None, None), None, (None, None, None)]
    db.execute.return_value.fetchall.side_effect = [[], []]
    r = TestClient(main.app).get('/metricas', headers={'X-API-Key': 'm' * 32})
    assert r.status_code == 200
    assert r.json()['caso']['tasa_degradada'] is None
    assert r.json()['latencia_predict_ms']['p95'] is None


def test_metricas_con_muestras():
    db = MagicMock()
    db.execute.return_value.fetchone.side_effect = [(10, 2, 1, 1, 6, 15., 80.), (2, 900., 1100.), ('v3',), ('disponible', 'error', 'disponible')]
    db.execute.return_value.fetchall.side_effect = [[(datetime.now(timezone.utc), 3)], [('roaming', 4, 1, 2)]]
    result = metricas.informe(db)
    assert result['caso']['tasa_derivacion'] == .25
    assert result['caso']['tasa_degradada'] == .5
    assert result['tasa_errores'] == .2
    assert result['tasa_errores_cliente'] == .1
    assert result['tasa_errores_servidor'] == .1
    assert result['latencia_llm_servidor_ms'] == {'p50': 900., 'p95': 1100., 'muestras': 2}
    assert result['disponibilidad']['llm'] == 'error'
