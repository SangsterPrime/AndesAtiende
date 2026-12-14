"""Carga de predicción; los mensajes de esta ruta no llaman a NVIDIA."""
import os
from locust import HttpUser, between, task


class Cliente(HttpUser):
    wait_time = between(.5, 1.5)

    @task
    def predecir(self):
        with self.client.post('/api/predict', headers={'X-API-Key': os.environ['EP3_API_KEY']},
                              json={'mensaje': 'No tengo internet'}, catch_response=True, timeout=30) as r:
            if r.status_code != 200:
                r.failure(f'HTTP {r.status_code}')
            elif not r.json().get('version_modelo'):
                r.failure('Falta la versión del modelo')
