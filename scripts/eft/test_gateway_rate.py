"""Verifica el limitador de la configuración real sobre un gateway Docker aislado."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import secrets
import subprocess
from tempfile import TemporaryDirectory
from time import sleep

import httpx

root = Path(__file__).resolve().parents[2]
config = (root / 'gateway/nginx.conf').read_text().replace('${EP3_API_KEY}', secrets.token_hex(20))
# Aliases internos sin dependencias AWS. Las respuestas normales vienen del stub.
config = re.sub(r'(?<=http://)(dominio:8000|front:80)', '127.0.0.1:8090', config)
config = re.sub(r'server ia-[12]:8000[^;]*;', 'server 127.0.0.1:8090;', config)
config = config.replace('    upstream ia_pool', '    server { listen 8090; return 200 ok; }\n    upstream ia_pool')
with TemporaryDirectory() as tmp:
    conf = Path(tmp) / 'nginx.conf'
    conf.write_text(config)
    container = subprocess.check_output(['docker','run','--rm','-d','-p','127.0.0.1::8080',
        '-v',f'{conf}:/etc/nginx/nginx.conf:ro','nginx:stable-alpine'], text=True).strip()
    try:
        port = subprocess.check_output(['docker','port',container,'8080/tcp'], text=True).strip().split(':')[-1]
        with httpx.Client(base_url='http://127.0.0.1:' + port) as c:
            for i in range(20):
                try:
                    if c.get('/health').status_code == 200: break
                except httpx.TransportError:
                    sleep(.2)
            with ThreadPoolExecutor(max_workers=16) as pool:
                codes = list(pool.map(lambda _: c.post('/api/predict').status_code, range(90)))
            assert 429 in codes and 200 in codes, set(codes)
    finally:
        subprocess.run(['docker','stop', container], check=True)
