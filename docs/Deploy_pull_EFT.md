# Despliegue automático pull · EFT

Corrección posterior a la entrega: IAM denegó CreateOpenIDConnectProvider; SSH desde runners públicos no es accesible. Run Command y Session Manager sí funcionan con la sesión del laboratorio. El agente no usa credenciales AWS ni abre puertos.

## Flujo y límites

- feature → dev → pruebas → main. Solo el job deploy de main, después de build y test, publica un manifiesto en la rama técnica deploy-approved.
- El manifiesto contiene commit completo, identificador del workflow y digests GHCR de las cinco imágenes. No se consume latest.
- El agente root, instalado una sola vez por un administrador autorizado, consulta el repositorio público por HTTPS. Valida inventario, repositorio y commit vigente de main; descarga Compose y deploy.sh desde ese commit exacto.
- Docker Compose conserva el proyecto andesatiende y volúmenes; el gateway mantiene el puerto 8080 en loopback. Se verifica identidad OCI e ID de cada contenedor de aplicación, estado running o carga exited 0.
- Solo después de verificar las imágenes y health, el agente escribe status.json, montado de solo lectura en el gateway. /deploy-status.json expone únicamente commit, aprobación y run/attempt. GitHub espera la confirmación exacta y ejecuta smoke HTTPS; una confirmación vieja no permite aprobar otro run.
- Si el despliegue falla, no se marca exitoso; el agente no repite indefinidamente una aprobación fallida. Un nuevo intento del job publica una aprobación distinta. No hay rollback automático; conservar configuración y respaldo.
- No es un runner self-hosted: el agente solo confía en el repositorio autorizado. Los administradores con escritura sobre main y deploy-approved son parte de la frontera de confianza. Proteger ambas ramas, limitar el environment learner-lab a main y revisar cambios de scripts antes de merge. El GITHUB_TOKEN de deploy requiere contents:write y packages:read; no necesita secretos AWS. El token se mantiene en GitHub.
- El agente debe estar instalado y EC2 encendida, GHCR público accesible, origen HTTPS alcanzable y clave EP3_API_KEY vigente en GitHub y servidor. No cambiar ni divulgar la clave en el manifiesto.
- No afirmar que la EFT tiene CD verificado hasta observar build/test/deploy verdes. CloudFront/API Gateway, estabilidad SageMaker y NVIDIA son verificaciones independientes.

## Instalación inicial en EC2

Desde una sesión SSM autorizada, revisar el código y fijar SHA al commit aprobado que contiene estos archivos. No descargar desde una rama flotante.

```bash
# Sustituir SHA por los 40 caracteres del commit revisado.
SHA=COMMIT_REVISADO
tmp=$(mktemp -d)
for f in pull_deploy.py andesatiende-deploy.service andesatiende-deploy.timer; do
  curl -fsSL "https://raw.githubusercontent.com/SangsterPrime/AndesAtiende/$SHA/scripts/eft/$f" -o "$tmp/$f" || exit 1
done
sudo install -d -m 755 /usr/local/lib/andesatiende-deploy /var/lib/andesatiende-deploy/status
sudo install -d -m 700 /var/lib/andesatiende-deploy/private
sudo install -m 644 "$tmp/pull_deploy.py" /usr/local/lib/andesatiende-deploy/
sudo install -m 644 "$tmp/andesatiende-deploy.service" "$tmp/andesatiende-deploy.timer" /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now andesatiende-deploy.timer
systemctl list-timers andesatiende-deploy.timer
rm -rf "$tmp"
```

Diagnóstico: `sudo journalctl -u andesatiende-deploy.service -n 80 --no-pager`. Para congelar el agente: `sudo systemctl disable --now andesatiende-deploy.timer`; esto no detiene los contenedores. Si una ejecución sigue activa, esperar a que termine antes de rollback. Usar un release previamente validado (compose fijado y respaldo de BD); no borrar volúmenes. El estado público no sustituye al smoke test ni a métricas operativas.
