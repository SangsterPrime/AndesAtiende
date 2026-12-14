"""Mide cuatro consultas FAQ secuenciales hasta texto listo por el camino público."""
import math
import sys
from time import monotonic, sleep

import httpx


def medir(url):
    tiempos = []
    with httpx.Client(base_url=url, timeout=30) as c:
        for mensaje in ('No tengo internet', 'Quiero cambiar mi plan', 'Tengo una consulta de roaming', 'No tengo internet'):
            inicio = monotonic()
            r = c.post('/api/chat', json={'mensaje': mensaje})
            r.raise_for_status()
            body = r.json()
            estado = body.get('estado_llm')
            while estado == 'pendiente' and monotonic() - inicio < 35:
                sleep(.25)
                polled = c.get('/api/chat/respuesta/' + body['prediccion_id'])
                polled.raise_for_status()
                estado = polled.json()['estado_llm']
            segundos = monotonic() - inicio
            print(f'{estado} {segundos:.3f} s')
            if estado == 'lista':
                tiempos.append(segundos)
            sleep(2)
    if tiempos:
        p95 = sorted(tiempos)[math.ceil(.95 * len(tiempos)) - 1]
        print(f'p95 observado en respuestas listas: {p95:.3f} s; completas: {len(tiempos)}/4')
    if len(tiempos) != 4:
        print('Ejecución incompleta para evaluar el requisito.')


if __name__ == '__main__':
    medir(sys.argv[1])
