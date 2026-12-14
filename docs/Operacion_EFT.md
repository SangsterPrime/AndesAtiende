# AndesAtiende · despliegue EFT

El código base del Grupo 5 usaba Caddy en EC2, con SageMaker en us-east-1. Mantener el proyecto y el volumen PostgreSQL de esa instalación.

1. En AWS Academy iniciar el Learner Lab y comprobar EC2, IP elástica, Caddy y estado InService del endpoint. En EC2 ejecutar `docker compose ls` para identificar el proyecto existente y su archivo .env. Si la EC2 cambió de IP, actualizar el origen y comprobar su certificado.
2. En una sesión AWS con permisos para CloudFront, desde la raíz del repositorio, ejecutar `python scripts/eft/cloudfront.py DOMINIO-DE-CADDY.sslip.io` con boto3 instalado. Este comando puede crear una distribución. En CloudFront comprobar estado Deployed, HTTPS al origen, Redirect HTTP to HTTPS, los siete métodos, CachingDisabled y AllViewerExceptHostHeader. Si Academy deniega la operación, conservar la captura y aplicar el plan B de la sección 2.2.
3. En el .env de EC2 conservar los valores que usaba EP3. Registrar MODEL_TRAINED_AT con la fecha de TrainingEndTime del trabajo en SageMaker. El valor se puede consultar con `aws sagemaker describe-training-job --region us-east-1 --training-job-name NOMBRE --query TrainingEndTime --output text`. Las imágenes de GHCR deben ser legibles desde EC2. Para paquetes privados autenticar a la instancia con permiso de lectura.
4. En GitHub, Environment **learner-lab**, configurar las variables EC2_HOST, EC2_USER, EFT_ENV_FILE (ruta absoluta al .env en EC2), COMPOSE_PROJECT_NAME (proyecto existente) y CLOUDFRONT_URL. Agregar los secrets EC2_SSH_KEY, EC2_KNOWN_HOSTS (clave de host verificada en la instancia) y EP3_API_KEY (la misma del servidor). Mantener las llaves privadas en ese almacén. El runner necesita conexión SSH autorizada a la instancia. El servidor debe tener Docker Compose v2 y permisos de uso para EC2_USER.
5. Al integrar en main, GitHub construye las imágenes, ejecuta los tests y despliega la revisión por SSH. Revisa los tres jobs. El smoke del deploy exige health, predict 200/401/422, persistencia y métricas 200/401 por la URL pública. Abre /metricas con la clave de prueba. Las señales de inferencia y LLM requieren una operación reciente.
6. Ejecutar las mediciones desde un equipo con la clave de prueba en la variable de entorno EP3_API_KEY y la URL en CLOUDFRONT_URL. Con Python y los paquetes locust y httpx instalados:

~~~bash
python scripts/eft/smoke.py "$CLOUDFRONT_URL"
locust -f scripts/eft/locustfile.py --host "$CLOUDFRONT_URL" --headless -u 5 -r 1 -t 3m --csv resultado_aws --csv-full-history
python scripts/eft/latencia_llm.py "$CLOUDFRONT_URL"
~~~

Conservar el CSV de estadísticas, incluidos el número de muestras, p50, p95, p99, RPS y fallos. Comparar RNF1 con el recorrido completo del LLM, y anotar respuestas degradadas. Con una ventana controlada, detener el worker, enviar un chat con intención FAQ, esperar 25 s y capturar la clasificación conservada y el estado degradado. Reanudar el worker y confirmar una respuesta lista. Para comprobar también la caída del proveedor, usar el test del worker y una sesión de staging con la clave de NVIDIA inválida. Tomar las capturas de la sección 5.3 sin exponer secretos. Anotar la distribución, el endpoint, la clave de prueba y el enlace al workflow en el PDF privado. El tag eft se aplica al SHA de main desplegado cuando se congela la entrega; el workflow reutiliza sus imágenes sha-... como :eft.
