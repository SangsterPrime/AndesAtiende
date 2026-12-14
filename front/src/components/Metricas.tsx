import { useState, type FormEvent } from 'react'

type Informe = {
  caso: { conversaciones: number; tasa_derivacion: number | null; tasa_degradada: number | null; intenciones: Record<string, number> }
  disponibilidad: Record<string, string>
  latencia_predict_ms: { p50: number | null; p95: number | null }
  predicciones_por_hora: { hora: string; total: number }[]
  solicitudes: number
  tasa_errores: number | null
  modelo: { ultima_version_observada: string | null; fecha_entrenamiento: string | null; endpoint: string | null }
}

function porcentaje(valor: number | null) {
  return valor === null ? 'Sin muestras' : (valor * 100).toLocaleString('es-CL', { maximumFractionDigits: 1 }) + ' %'
}

export function Metricas() {
  const [clave, setClave] = useState('')
  const [datos, setDatos] = useState<Informe | null>(null)
  const [estado, setEstado] = useState('')
  const [cargando, setCargando] = useState(false)
  async function cargar(event: FormEvent) {
    event.preventDefault()
    setCargando(true)
    setEstado('')
    try {
      const r = await fetch('/api/metricas', { headers: { 'X-API-Key': clave }, cache: 'no-store' })
      if (!r.ok) throw new Error(r.status === 401 ? 'La clave de prueba no es válida.' : 'El servicio de métricas no está disponible.')
      setDatos(await r.json())
      setEstado('Actualizado a las ' + new Date().toLocaleTimeString('es-CL'))
    } catch (error) {
      setDatos(null)
      setEstado(error instanceof Error ? error.message : 'Error de conexión.')
    } finally { setCargando(false) }
  }
  const ms = (n: number | null) => n === null ? 'Sin muestras' : n.toFixed(1) + ' ms'
  return <main className="metrics-page">
    <header className="metrics-header">
      <a className="brand" href="/" aria-label="AndesAtiende, inicio"><img className="brand-mark" src="/andesatiende.svg" alt="" width={40} height={40} /><span>andes<span className="brand-accent">atiende</span><span className="brand-period">.</span></span></a>
      <a className="header-link" href="/">← Volver al chat</a>
    </header>
    <p className="metrics-kicker">OBSERVABILIDAD · EQUIPO 05</p>
    <h1>Métricas de atención</h1>
    <form onSubmit={cargar}><label>Clave de prueba <input type="password" value={clave} autoComplete="off" required
      onChange={e => setClave(e.target.value)} /></label><button disabled={cargando}>{cargando ? 'Consultando…' : 'Actualizar'}</button></form>
    <p role="status">{estado}</p>
    {datos && <>
      <h2>Atención en las últimas 24 horas</h2>
      <dl>{Object.entries({
        Conversaciones: datos.caso.conversaciones, Derivaciones: porcentaje(datos.caso.tasa_derivacion),
        'Modo degradado': porcentaje(datos.caso.tasa_degradada), 'Solicitudes al dominio': datos.solicitudes,
        'Respuestas de error': porcentaje(datos.tasa_errores), 'Predict · p50': ms(datos.latencia_predict_ms.p50),
        'Predict · p95': ms(datos.latencia_predict_ms.p95),
      }).map(([k,v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
      <h2>Predicciones por hora</h2><div className="hour-grid">{datos.predicciones_por_hora.map(h =>
        <div key={h.hora}><b>{h.total}</b><small>{new Date(h.hora).toLocaleTimeString('es-CL',{hour:'2-digit',minute:'2-digit'})}</small></div>)}</div>
      <h2>Intenciones</h2><dl>{Object.entries(datos.caso.intenciones).map(([k,v])=><div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
      <h2>Disponibilidad observada</h2><dl>{Object.entries(datos.disponibilidad).map(([k,v])=><div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
      <h2>Modelo</h2><p>{datos.modelo.endpoint ?? 'Endpoint sin configurar'} · {datos.modelo.ultima_version_observada ?? 'Versión aún sin observar'}</p>
      <p>Fin del entrenamiento: {datos.modelo.fecha_entrenamiento ?? 'Sin fecha verificada'}</p>
    </>}
  </main>
}
