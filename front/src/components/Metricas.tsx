import { useState, type FormEvent } from 'react'

type Informe = {
  caso: { conversaciones: number; tasa_derivacion: number | null; tasa_degradada: number | null; intenciones: Record<string, number> }
  disponibilidad: Record<string, string>
  latencia_predict_ms: { p50: number | null; p95: number | null; muestras: number }
  latencia_llm_servidor_ms: { p50: number | null; p95: number | null; muestras: number }
  predicciones_por_hora: { hora: string; total: number }[]
  solicitudes: number
  tasa_errores: number | null
  tasa_errores_cliente: number | null
  tasa_errores_servidor: number | null
  modelo: { ultima_version_observada: string | null; fecha_entrenamiento: string | null; endpoint: string | null }
}

const number = (value: number) => value.toLocaleString('es-CL')
const porcentaje = (value: number | null) => value === null ? 'Sin muestras' : (value * 100).toLocaleString('es-CL', { maximumFractionDigits: 1 }) + ' %'
const ms = (value: number | null) => value === null ? 'Sin muestras' : value.toFixed(1) + ' ms'
const hora = (value: string) => new Date(value).toLocaleTimeString('es-CL', { hour: '2-digit', minute: '2-digit', hour12: false })
const nombres: Record<string, string> = { bd: 'PostgreSQL', cola: 'RabbitMQ', llm: 'Generación LLM', inferencia: 'Inferencia SageMaker' }

function Trafico({ series }: { series: Informe['predicciones_por_hora'] }) {
  const max = Math.max(1, ...series.map(h => h.total))
  const step = 650 / Math.max(1, series.length)
  const ticks = [...new Set([0, Math.round(max / 2), max])]
  return <section className="obs-panel obs-traffic">
    <div className="obs-panel-heading"><div><h2>Predicciones por hora</h2><p>Todas las predicciones · 24 intervalos horarios</p></div><strong>{number(series.reduce((sum, h) => sum + h.total, 0))} <small>total</small></strong></div>
    <div className="obs-chart-scroll"><svg viewBox="0 0 720 218" role="img" aria-label="Gráfico de barras de predicciones por hora">
      {ticks.map(t => <g key={t}><line x1="44" x2="698" y1={180 - t / max * 155} y2={180 - t / max * 155} stroke="#293b50" strokeDasharray="4 5" /><text x="35" y={184 - t / max * 155} textAnchor="end" fill="#a2b5c8" fontSize="11">{t}</text></g>)}
      {series.map((h, i) => <g key={h.hora}><rect x={46 + i * step + step * .14} y={180 - h.total / max * 155} width={step * .72} height={h.total / max * 155} rx="3" fill="#67d6dd"><title>{hora(h.hora)}: {h.total}</title></rect>{(i % 4 === 0 || i === series.length - 1) && <text x={46 + (i + .5) * step} y="205" textAnchor="middle" fill="#a2b5c8" fontSize="10">{hora(h.hora)}</text>}</g>)}
    </svg></div>
    <details className="obs-details"><summary>Ver datos por hora</summary><div className="obs-table-wrap"><table><thead><tr><th>Hora local</th><th>Predicciones</th></tr></thead><tbody>{series.map(h => <tr key={h.hora}><td>{hora(h.hora)}</td><td>{number(h.total)}</td></tr>)}</tbody></table></div></details>
  </section>
}

function Intenciones({ values }: { values: Record<string, number> }) {
  const rows = Object.entries(values).sort((a, b) => b[1] - a[1])
  const total = rows.reduce((sum, [, count]) => sum + count, 0)
  return <section className="obs-panel"><div className="obs-panel-heading"><div><h2>Intenciones</h2><p>Distribución de conversaciones con registro LLM</p></div></div>
    {total === 0 ? <p className="obs-empty">Sin conversaciones registradas.</p> : <div className="obs-intents">{rows.map(([intent, count]) => <div key={intent}><div className="obs-intent-label"><span title={intent}>{intent.replaceAll('_', ' ')}</span><span>{number(count)} · {porcentaje(count / total)}</span></div><div className="obs-track"><div style={{ width: (count / total * 100) + '%' }} /></div></div>)}</div>}
  </section>
}

export function Metricas() {
  const [clave, setClave] = useState('')
  const [datos, setDatos] = useState<Informe | null>(null)
  const [estado, setEstado] = useState('')
  const [cargando, setCargando] = useState(false)
  const [error, setError] = useState(false)
  async function cargar(event: FormEvent) {
    event.preventDefault()
    setCargando(true)
    setEstado('')
    setError(false)
    try {
      const r = await fetch('/api/metricas', { headers: { 'X-API-Key': clave }, cache: 'no-store' })
      if (!r.ok) throw new Error(r.status === 401 ? 'La clave de prueba no es válida.' : 'El servicio de métricas no está disponible.')
      setDatos(await r.json())
      setEstado('Actualizado a las ' + new Date().toLocaleTimeString('es-CL'))
    } catch (err) {
      setDatos(null)
      setError(true)
      setEstado(err instanceof Error ? err.message : 'Error de conexión.')
    } finally { setCargando(false) }
  }

  return <main className="metrics-page obs-page">
    <header className="metrics-header"><a className="brand" href="/" aria-label="AndesAtiende, inicio"><img className="brand-mark" src="/andesatiende.svg" alt="" width={40} height={40} /><span>andes<span className="brand-accent">atiende</span><span className="brand-period">.</span></span></a><a className="header-link" href="/">← Volver al chat</a></header>
    <div className="obs-hero"><div><p className="metrics-kicker">OBSERVABILIDAD / EQUIPO 05</p><h1>Métricas de atención</h1><p>Supervisa la actividad, el rendimiento y las dependencias del asistente.</p></div><span className="obs-window">VENTANA · 24 H</span></div>
    <section className="obs-panel obs-access"><form onSubmit={cargar}><label>Clave de prueba<input type="password" value={clave} autoComplete="off" required onChange={e => setClave(e.target.value)} /></label><button disabled={cargando}>{cargando ? 'Consultando…' : 'Actualizar'}</button></form><p className={error ? 'obs-error' : 'obs-update'} role="status">{estado || 'Acceso protegido · datos obtenidos del sistema'}</p></section>
    {datos ? <>
      <section aria-label="Indicadores de las últimas 24 horas"><h2 className="obs-section-title">Resumen de operación</h2><dl className="obs-kpis">{Object.entries({
        Conversaciones: number(datos.caso.conversaciones), 'Solicitudes al dominio': number(datos.solicitudes), 'Predict · p95': ms(datos.latencia_predict_ms.p95), 'Predict · p50': ms(datos.latencia_predict_ms.p50),
        Derivaciones: porcentaje(datos.caso.tasa_derivacion), 'Modo degradado': porcentaje(datos.caso.tasa_degradada), 'Errores 4xx': porcentaje(datos.tasa_errores_cliente), 'Errores 5xx': porcentaje(datos.tasa_errores_servidor),
      }).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd><span>Últimas 24 h</span></div>)}</dl></section>
      <section className="obs-panel"><div className="obs-panel-heading"><div><h2>Latencia del chatbot · servidor</h2><p>Desde el inicio del handler hasta la persistencia de la respuesta LLM exitosa. Excluye red externa y polling del cliente. El objetivo p95 &lt; 3 s debe verificarse también desde el cliente.</p></div></div><dl className="obs-model"><div><dt>LLM · p50</dt><dd>{ms(datos.latencia_llm_servidor_ms.p50)}</dd></div><div><dt>LLM · p95</dt><dd>{ms(datos.latencia_llm_servidor_ms.p95)}</dd></div><div><dt>Muestras LLM completas</dt><dd>{number(datos.latencia_llm_servidor_ms.muestras)}</dd></div><div><dt>Muestras Predict 2xx</dt><dd>{number(datos.latencia_predict_ms.muestras)}</dd></div></dl><p className="obs-update">Los percentiles excluyen errores; 4xx incluye pruebas de validación y autenticación. Las tasas usan el total de solicitudes al dominio. Las conversaciones históricas sin inicio registrado no se inventan.</p></section>
      <div className="obs-charts"><Trafico series={datos.predicciones_por_hora} /><Intenciones values={datos.caso.intenciones} /></div>
      <section className="obs-panel"><div className="obs-panel-heading"><div><h2>Disponibilidad observada</h2><p>Último estado registrado; no equivale a un SLA.</p></div></div><dl className="obs-dependencies">{Object.entries(datos.disponibilidad).map(([k, v]) => <div key={k}><dt>{nombres[k] ?? k}</dt><dd><span className={'obs-indicator ' + (v === 'disponible' ? 'is-ok' : v === 'error' ? 'is-error' : 'is-unknown')} />{v}</dd></div>)}</dl></section>
      <section className="obs-panel"><div className="obs-panel-heading"><div><h2>Modelo en ejecución</h2><p>Identidad y procedencia de la inferencia</p></div></div><dl className="obs-model"><div><dt>Endpoint</dt><dd>{datos.modelo.endpoint ?? 'Endpoint sin configurar'}</dd></div><div><dt>Versión observada</dt><dd>{datos.modelo.ultima_version_observada ?? 'Versión aún sin observar'}</dd></div><div><dt>Fin del entrenamiento</dt><dd>{datos.modelo.fecha_entrenamiento ?? 'Sin fecha verificada'}</dd></div></dl></section>
    </> : <section className="obs-panel obs-placeholder"><img src="/andesatiende.svg" alt="" width={64} height={64} /><h2>Observatorio de atención</h2><p>Ingresa la clave de prueba para consultar las métricas reales del sistema. No se muestran datos simulados.</p></section>}
    <footer className="obs-footer">AndesAtiende · Prototipo académico EFT · Métricas del sistema</footer>
  </main>
}
