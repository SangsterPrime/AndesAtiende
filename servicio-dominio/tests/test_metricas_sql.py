"""Ejecuta el SQL productivo en un esquema aislado y revierte la transacción."""
import ast
import os
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from app import metricas


def test_postgresql_ventanas_y_degradacion():
    url = os.getenv('EFT_TEST_DATABASE_URL')
    if not url:
        pytest.skip('Requiere PostgreSQL temporal')
    root = Path(__file__).resolve().parents[2]
    mod = ast.parse((root / 'carga/cargar.py').read_text())
    ddl = next(n.value.value for n in mod.body if isinstance(n, ast.Assign) and n.targets[0].id == 'DDL')
    with psycopg.connect(url) as db:
        schema = 'prueba_' + uuid4().hex
        db.execute(psycopg.sql.SQL('CREATE SCHEMA {}').format(psycopg.sql.Identifier(schema)))
        db.execute(psycopg.sql.SQL('SET LOCAL search_path TO {}').format(psycopg.sql.Identifier(schema)))
        db.execute(ddl)
        i = uuid4()
        db.execute("INSERT INTO predicciones VALUES (%s,'demo','roaming',.8,'v1',now(),false)", (i,))
        db.execute("INSERT INTO respuestas_llm (prediccion_id,intencion,estado,creada) VALUES (%s,'roaming','pendiente',now()-interval '26 seconds')", (i,))
        db.execute("INSERT INTO trafico_api(ruta,codigo,milisegundos) VALUES ('/predict',200,10),('/predict',401,30)")
        metricas.observar(db, 'inferencia', 'disponible')
        r = metricas.informe(db)
        assert len(r['predicciones_por_hora']) == 24
        assert sum(h['total'] for h in r['predicciones_por_hora']) == 1
        assert r['caso']['tasa_degradada'] == 1
        assert r['tasa_errores'] == .5
        assert r['latencia_predict_ms'] == {'p50': 10, 'p95': 10, 'muestras': 1}
        assert r['tasa_errores_cliente'] == .5
        assert r['tasa_errores_servidor'] == 0
        assert r['latencia_llm_servidor_ms'] == {'p50': None, 'p95': None, 'muestras': 0}
        db.execute("UPDATE predicciones SET solicitada=now()-interval '2 seconds'")
        db.execute("UPDATE respuestas_llm SET estado='lista', completada=now()")
        assert metricas.informe(db)['latencia_llm_servidor_ms'] == {'p50': 2000, 'p95': 2000, 'muestras': 1}
        assert r['disponibilidad']['inferencia'] == 'disponible'
        db.rollback()
