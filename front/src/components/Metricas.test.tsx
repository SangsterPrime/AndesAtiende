import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Metricas } from './Metricas'

afterEach(() => { vi.unstubAllGlobals() })

describe('observatorio de métricas', () => {
  it('uses authenticated real values and preserves unknown latency', async () => {
    const data = {
      caso: { conversaciones: 17, tasa_derivacion: .25, tasa_degradada: 0, intenciones: { falla_conexion: 17 } },
      disponibilidad: { bd: 'disponible', cola: 'disponible', llm: 'error', inferencia: 'sin muestra reciente' },
      latencia_predict_ms: { p50: null, p95: null, muestras: 0 },
      latencia_llm_servidor_ms: { p50: 500, p95: 900, muestras: 2 },
      predicciones_por_hora: Array.from({ length: 24 }, (_, i) => ({ hora: new Date(Date.UTC(2026, 11, 14, i)).toISOString(), total: i === 0 ? 17 : 0 })),
      solicitudes: 23, tasa_errores: .1, tasa_errores_cliente: .1, tasa_errores_servidor: 0,
      modelo: { ultima_version_observada: 'ep3-test', fecha_entrenamiento: null, endpoint: 'test-endpoint' },
    }
    const fetchMock = vi.fn().mockResolvedValue(Response.json(data))
    vi.stubGlobal('fetch', fetchMock)
    render(<Metricas />)
    expect(screen.queryByRole('img', { name: 'Gráfico de barras de predicciones por hora' })).toBeNull()
    fireEvent.change(screen.getByLabelText('Clave de prueba'), { target: { value: 'test-key' } })
    fireEvent.click(screen.getByRole('button', { name: 'Actualizar' }))
    await screen.findByRole('img', { name: 'Gráfico de barras de predicciones por hora' })
    expect(fetchMock).toHaveBeenCalledWith('/api/metricas', { headers: { 'X-API-Key': 'test-key' }, cache: 'no-store' })
    expect(screen.getAllByText('Sin muestras')).toHaveLength(2)
    expect(screen.getByText('error', { exact: true })).toBeTruthy()
    expect(screen.getByText('ep3-test')).toBeTruthy()
    expect(screen.getByText('900.0 ms')).toBeTruthy()
    expect(screen.getByText('Sin fecha verificada')).toBeTruthy()
  })

  it('does not present metrics after an authentication failure', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('', { status: 401 })))
    render(<Metricas />)
    fireEvent.change(screen.getByLabelText('Clave de prueba'), { target: { value: 'invalid' } })
    fireEvent.click(screen.getByRole('button', { name: 'Actualizar' }))
    await waitFor(() => expect(screen.getByRole('status').textContent).toContain('no es válida'))
    expect(screen.queryByRole('img', { name: 'Gráfico de barras de predicciones por hora' })).toBeNull()
  })
})
