# EFT — Validación externa y estudio de generalización

Fecha: 2026-12-14. Mejora y validación posteriores a la entrega. Producción observada: `02100c32b46d63bb710aff53d42498c92bcf6c1c`. Los resultados provienen de las salidas de terminal suministradas por el equipo; no son una nueva ejecución de CI.

## Validación de 20 consultas por API Gateway

URL: https://q6eva7q6dh.execute-api.us-east-1.amazonaws.com. Veinte consultas secuenciales, cuatro por cada intención con FAQ habilitada. Evaluación cualitativa asistida por IA, pendiente de revisión humana por el equipo. Criterio: intención esperada y orientación consistente con la FAQ, sin afirmaciones de acciones ejecutadas. No se usaron estas consultas para entrenar o seleccionar hiperparámetros.

| Caso | Consulta | Esperada | Detectada | Estado LLM | Tiempo s | Evaluación |
|---:|---|---|---|---|---:|---|
|1|No tengo internet|falla_conexion|falla_conexion|lista|6.685|Correcta|
|2|Mi router no funciona|falla_conexion|falla_conexion|lista|1.511|Correcta|
|3|Se corta mi conexion a internet|falla_conexion|falla_conexion|lista|1.056|Correcta|
|4|Tengo problemas con el wifi|falla_conexion|cambio_plan|lista|1.163|Incorrecta: FAQ de otro tema|
|5|Cuando vence mi boleta?|facturacion|facturacion|lista|0.868|Correcta|
|6|Tengo una consulta de facturacion|facturacion|consulta_general|degradada|0.227|Incorrecta: sin LLM|
|7|Donde veo la fecha de vencimiento?|facturacion|television|degradada|0.165|Incorrecta: sin LLM|
|8|Necesito revisar mi factura|facturacion|consulta_general|degradada|0.348|Incorrecta: sin LLM|
|9|Quiero cambiar de plan|cambio_plan|cambio_plan|lista|6.595|Correcta|
|10|Como modifico mi plan actual?|cambio_plan|cambio_plan|lista|0.823|Correcta|
|11|Quiero contratar otro plan|cambio_plan|cobertura|lista|0.923|Incorrecta: FAQ de otro tema|
|12|Donde puedo cambiar mi plan?|cambio_plan|cambio_plan|lista|0.936|Correcta|
|13|Cuanto cuesta el roaming?|roaming|roaming|lista|0.828|Correcta|
|14|Viajare al extranjero y necesito roaming|roaming|roaming|lista|0.756|Orientación general pertinente|
|15|Tengo una consulta sobre roaming|roaming|consulta_general|degradada|0.352|Incorrecta: sin LLM|
|16|El roaming depende del pais?|roaming|roaming|lista|0.796|Correcta|
|17|Hay cobertura en mi sector?|cobertura|cobertura|lista|0.872|Orientación general pertinente|
|18|Donde reviso el mapa de cobertura?|cobertura|cobertura|lista|1.096|Correcta|
|19|Quiero consultar la cobertura de red|cobertura|cobertura|lista|0.844|Correcta|
|20|Como saber si tengo cobertura?|cobertura|cobertura|lista|0.972|Correcta|

- Clasificación correcta y orientación pertinente: 14/20 (70%).
- Generación completada: 16/20; 16/16 orientaciones coherentes con la FAQ de la intención detectada, incluidas dos con intención equivocada. Cuatro sin generación. No se observaron truncamientos ni alucinaciones factuales evidentes en las respuestas generadas.
- Percentiles nearest rank de las 16 generaciones completas: p50 0.923 s, p95 6.685 s. No cumple RNF1. No se consideran los cuatro estados degradados como respuestas LLM exitosas.
- Prueba anterior de 20 consultas de conexión: 20/20 lista, p50 0.644 s, p95 4.350 s, 18/20 por debajo de 3 s. No es directamente comparable por distribución de consultas.
- CloudWatch: ModelLatency promedio 2938.25 microsegundos en el intervalo 07:57 UTC; ModelSetupTime entre 5.299980 y 5.344116 segundos en cinco intervalos observados. Evidencia de arranque en frío; otra demora de generación/cola sigue sin atribución precisa. Se mantiene Serverless bajo demanda por costo; no se afirma cumplimiento del p95.

## Estudio offline agrupado

Script: `scripts/eft/compare_generalization.py`. Ejecutado en EC2 mediante contenedor temporal sin red, con el CSV procesado de tickets y la imagen de IA desplegada. Comparación de TF-IDF de palabras y regresión logística frente a unión de TF-IDF de palabras y caracteres con regresión logística. Tres particiones StratifiedGroupKFold con random_state 42; los grupos son una heurística que elimina tildes, números, marcas redactadas, firmas y puntuación. No garantizan independencia semántica. Se deduplican textos exactos, se comprueban etiquetas contradictorias y se verifica que ningún grupo cruza train/test en cada fold.

23.803 filas utilizables; 1.211 textos únicos; 99 grupos normalizados; cero grupos con etiquetas mixtas. Grupos por clase: anulacion 6, cambio_plan 7, cobertura 36, consulta_general 6, equipos 4, estado_visita 7, facturacion 10, falla_conexion 8, portabilidad 5, roaming 7, television 3.

| Modelo | Fold 1 accuracy/F1 | Fold 2 accuracy/F1 | Fold 3 accuracy/F1 | Accuracy OOF | Macro F1 OOF |
|---|---|---|---|---|---|
| Palabras | .8177/.6589 | .6122/.5686 | .7772/.5627 | .7349 | .6098 |
| Palabras + caracteres | .8276/.6609 | .6049/.5289 | .8430/.6364 | .7572 | .6133 |

| Clase | Recall palabras | Recall palabras+caracteres |
|---|---:|---:|
|anulacion|.6078|.5294|
|cambio_plan|.6563|.5469|
|cobertura|1.0000|1.0000|
|consulta_general|.6500|.8000|
|equipos|.3611|.3611|
|estado_visita|.8660|.8660|
|facturacion|.9495|.9495|
|falla_conexion|.1250|.3011|
|portabilidad|.8943|.9024|
|roaming|.8103|.8103|
|television|.0000|.0000|

## Decisión

No promover el candidato. La mejora de accuracy (+2,23 puntos porcentuales) y F1 macro (+0,35 puntos) es limitada, y algunas clases empeoran. F1 agrupado no es una corrección retrospectiva del resultado original de split por texto exacto; es una medición más estricta que evidencia un riesgo de generalización. No afirmar que el 70% de las 20 consultas represente el accuracy poblacional. Se mantienen el artefacto, endpoint y pipeline actuales. El experimento no modifica el entrenamiento de producción ni genera artefactos desplegables.

Próximo trabajo: recolectar y etiquetar consultas diversas por intención (especialmente clases con pocos patrones), separar plantillas/fuentes antes del ajuste, reservar una evaluación nueva independiente y evaluar manejo de incertidumbre con métricas de cobertura/riesgo. Las 20 consultas ya observadas sirven como regresión, no como validación inédita tras ajustes. No aumentar artificialmente confianza, ni añadir excepciones para pasar exclusivamente estos casos.

API Gateway: ID q6eva7q6dh; smoke reportado por equipo: health, 401, 422, predict 200, persistencia, métricas 200/401. deploy-status.json confirmó commit de producción 02100c3, workflow 49238679609 intento 1. No se afirma verificación desde red Duoc ni se afirma que la variable del environment haya sido cambiada. No publicar secretos.
