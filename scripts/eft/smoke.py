"""Contratos de EFT por la URL del origen o de CloudFront."""
import os
import sys
from urllib.parse import urlparse

import httpx


def comprobar(url):
    if urlparse(url).scheme not in ('http', 'https'):
        raise ValueError('Falta el protocolo de la URL')
    headers = {'X-API-Key': os.environ['EP3_API_KEY']}
    valid = {'mensaje': 'No tengo internet'}
    with httpx.Client(base_url=url.rstrip('/'), timeout=50) as client:
        assert client.get('/api/health').status_code == 200
        assert client.post('/api/predict', json=valid).status_code == 401
        assert client.get('/api/metricas').status_code == 401
        assert client.post('/api/predict', headers=headers, json={}).status_code == 422
        response = client.post('/api/predict', headers=headers, json=valid)
        assert response.status_code == 200, (response.status_code, response.text[:300])
        result = response.json()
        assert result['version_modelo'] and result['intencion']
        stored = client.get('/api/predicciones/' + result['prediccion_id'], headers=headers)
        assert stored.status_code == 200 and stored.json()['version_modelo'] == result['version_modelo']
        metrics = client.get('/api/metricas', headers=headers)
        assert metrics.status_code == 200
        assert len(metrics.json()['predicciones_por_hora']) == 24
        print('Contratos OK: health, 401, 422, predict 200, persistencia y métricas 200/401.')


if __name__ == '__main__':
    comprobar(sys.argv[1])
