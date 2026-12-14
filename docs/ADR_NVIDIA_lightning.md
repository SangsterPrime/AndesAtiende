# ADR: alternativa NVIDIA Nemotron Lightning

Estado: propuesta posterior a la entrega EFT, pendiente de validación real y aceptación docente.

## Contexto

El 14/12/2026 una llamada directa al modelo configurado nvidia/nemotron-3.5-bolt-e4b desde EC2 devolvió HTTP 400, DEGRADED function cannot be invoked (146 ms). Esto demuestra un error de proveedor observado, no una retirada definitiva del modelo original. Una prueba de google/gemma-3n-e4b-it devolvió HTTP 410, fin de vida 27/07/2026.

EP3 establece un modelo común publicado por el docente. El cambio se declara como contingencia, no como cumplimiento automático de esa exigencia.

## Decisión

Evaluar nvidia/nemotron-3.5-lightning-30b-a3b, cuyo endpoint gratuito aparece disponible en el catálogo NVIDIA al 14/12/2026. MoE 30B/3B activos. Para Bolt y Lightning se usa enable_thinking=false, stream=false y máximo 128 tokens. Se mantiene el mismo contrato, API NVIDIA, SageMaker como decisor, RabbitMQ, FAQ pública revisada y parámetro NVIDIA_MODEL del entorno de EC2. Ningún dato personal ni secreto se incorpora al prompt.

## Validación y reversión

Antes de cambiar el entorno comprobar que el candidato responde con contenido válido en español usando la misma clave y payload. Si no funciona no promover la configuración. Conservar copia protegida del entorno fuera del repo. Cambiar solo NVIDIA_MODEL, recrear el worker mediante Compose con el release aprobado y verificar una conversación hasta estado lista. Medir el p95 completo; una respuesta directa aislada no prueba el requisito de 3 s. Mantener modo degradado y revertir al valor previo si procede. No publicar la clave ni incluir el archivo .env en Git.

Referencias:
- https://build.nvidia.com/nvidia/nemotron-3.5-lightning-30b-a3b
- https://docs.api.nvidia.com/nim/reference/nvidia-nemotron-3-5-lightning-30b-a3b-infer
- https://docs.api.nvidia.com/nim/reference/nvidia-nemotron-3_5-bolt-e4b-infer
