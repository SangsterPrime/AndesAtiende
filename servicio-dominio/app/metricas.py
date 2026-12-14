"""Métricas operativas sin registrar mensajes ni claves."""
import logging
import os

import psycopg

LOG = logging.getLogger(__name__)


def registrar(url, ruta, codigo, duracion):
    try:
        with psycopg.connect(url, connect_timeout=2) as db:
            db.execute("INSERT INTO trafico_api (ruta, codigo, milisegundos) VALUES (%s,%s,%s)",
                       (ruta, codigo, duracion))
    except psycopg.Error:
        LOG.warning("No se pudo guardar la muestra de tráfico: ruta=%s estado=%s", ruta, codigo)


def dependencias(db):
    row = db.execute("""
        SELECT
          (SELECT estado FROM estado_servicio WHERE servicio='cola' AND fecha>now()-interval '90 seconds'),
          (SELECT estado FROM estado_servicio WHERE servicio='llm' AND fecha>now()-interval '15 minutes'),
          (SELECT estado FROM estado_servicio WHERE servicio='inferencia' AND fecha>now()-interval '15 minutes')
    """).fetchone()
    return dict(zip(('bd', 'cola', 'llm', 'inferencia'), ('disponible', *(s or 'sin muestra reciente' for s in row))))


def observar(db, servicio, estado):
    db.execute("""INSERT INTO estado_servicio (servicio,estado,fecha) VALUES (%s,%s,now())
        ON CONFLICT (servicio) DO UPDATE SET estado=excluded.estado, fecha=excluded.fecha""",
               (servicio, estado))


def informe(db):
    horas = db.execute("""
        WITH h AS (SELECT generate_series(date_trunc('hour',now()) - interval '23 hours',
                                          date_trunc('hour',now()), interval '1 hour') hora)
        SELECT h.hora,count(p.prediccion_id) FROM h LEFT JOIN predicciones p
          ON p.fecha>=h.hora AND p.fecha<h.hora+interval '1 hour' GROUP BY h.hora ORDER BY h.hora
    """).fetchall()
    total, errores, cliente, servidor, muestras, p50, p95 = db.execute("""
        SELECT count(*),count(*) FILTER (WHERE codigo>=400),
               count(*) FILTER (WHERE codigo>=400 AND codigo<500),
               count(*) FILTER (WHERE codigo>=500),
               count(*) FILTER (WHERE ruta='/predict' AND codigo>=200 AND codigo<300),
               percentile_cont(.50) WITHIN GROUP (ORDER BY milisegundos) FILTER (WHERE ruta='/predict' AND codigo>=200 AND codigo<300),
               percentile_cont(.95) WITHIN GROUP (ORDER BY milisegundos) FILTER (WHERE ruta='/predict' AND codigo>=200 AND codigo<300)
        FROM trafico_api WHERE fecha>=now()-interval '24 hours'
    """).fetchone()
    llm_n, llm_p50, llm_p95 = db.execute("""
        SELECT count(*), percentile_cont(.50) WITHIN GROUP (ORDER BY ms),
               percentile_cont(.95) WITHIN GROUP (ORDER BY ms)
        FROM (
          SELECT extract(epoch FROM (r.completada-p.solicitada))*1000 AS ms
          FROM respuestas_llm r JOIN predicciones p USING (prediccion_id)
          WHERE r.estado='lista' AND p.solicitada>=now()-interval '24 hours'
            AND r.completada>=p.solicitada
        ) AS mediciones
    """).fetchone()
    segmentos = db.execute("""
        SELECT p.resultado, count(*),count(*) FILTER (WHERE p.derivada),
               count(*) FILTER (WHERE r.estado='degradada' OR
                    (r.estado='pendiente' AND r.creada < now()-interval '25 seconds'))
        FROM respuestas_llm r JOIN predicciones p USING (prediccion_id)
        WHERE p.fecha>=now()-interval '24 hours' GROUP BY p.resultado ORDER BY p.resultado
    """).fetchall()
    n = sum(row[1] for row in segmentos)
    modelo = db.execute("SELECT version_modelo FROM predicciones ORDER BY fecha DESC LIMIT 1").fetchone()
    return {
        'predicciones_por_hora': [{'hora': h, 'total': cant} for h, cant in horas],
        'disponibilidad': dependencias(db), 'latencia_predict_ms': {'p50': p50, 'p95': p95, 'muestras': muestras},
        'latencia_llm_servidor_ms': {'p50': llm_p50, 'p95': llm_p95, 'muestras': llm_n},
        'solicitudes': total, 'tasa_errores': errores / total if total else None,
        'tasa_errores_cliente': cliente / total if total else None,
        'tasa_errores_servidor': servidor / total if total else None,
        'modelo': {'ultima_version_observada': modelo[0] if modelo else None,
                   'fecha_entrenamiento': os.getenv('MODEL_TRAINED_AT') or None,
                   'endpoint': os.getenv('SAGEMAKER_ENDPOINT_NAME') or None},
        'caso': {'conversaciones': n, 'intenciones': {k: v for k, v, _, _ in segmentos},
                 'tasa_derivacion': sum(row[2] for row in segmentos) / n if n else None,
                 'tasa_degradada': sum(row[3] for row in segmentos) / n if n else None},
    }
