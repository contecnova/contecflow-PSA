// Asistente único del portal (PENDIENTE 91; docs/portal/PORTAL_DE_VALOR.md §8): panel lateral que abre el icono de la
// barra superior. Tarjetas sin ids, propuesta con Confirmar/Descartar, 👍/👎, «Hablar con una persona» con resumen.
import { vi, describe, it, expect, beforeEach, afterEach } from 'vitest'
import { render, screen, fireEvent, waitFor, cleanup } from '@testing-library/react'

const h = vi.hoisted(() => ({
  api: { get: vi.fn(), post: vi.fn() },
  toast: { error: vi.fn(), success: vi.fn(), info: vi.fn(), warning: vi.fn() },
}))

vi.mock('../pages/portal-client/portalClientContext', () => ({
  CLIENT_API: h.api,
  useLang: () => (k: string) => k,
  useIdiomaDelPortal: () => 'es',
  useErrorDelPortal: () => (_e: unknown, respaldo: string) => respaldo,
}))
vi.mock('../context/ToastContext', () => ({ useToast: () => h.toast }))

import PortalAsistente, { CLAVE_SESION, CLAVE_TURNOS, resumenParaPersona, textoDeLaRespuesta, type Turno }
  from '../pages/portal-client/PortalAsistente'
import { CLAVE_RESUMEN_PARA_PERSONA, EVENTO_ABRIR_CHAT_EN_VIVO, type RespuestaDelAsistente }
  from '../pages/portal-client/portalAsistenteApi'

const SESION = '7d0c1c55-0000-4000-8000-000000000001'
const MENSAJE = '7d0c1c55-0000-4000-8000-000000000002'
const ACCION = '7d0c1c55-0000-4000-8000-000000000003'

const respuesta = (extra: Partial<RespuestaDelAsistente> = {}): RespuestaDelAsistente => ({
  sesion: SESION, mensaje: MENSAJE, idioma: 'es', motor: 'reglas', intencion: 'catalog_request', aviso: null,
  respuesta: null, tickets: [{ numero: 'INC-0042', titulo: 'No carga el informe', estado: 'open' }], ticket_pedido: null,
  articulos: [{ numero: 'KB-0007', titulo: 'Reiniciar la caché', resumen: 'Pasos' }], datos: {}, herramientas: [],
  citas: [], fuentes: [], propuesta: { accion: ACCION, tipo: 'catalogo', titulo: 'Portátil nuevo', caduca: null },
  ...extra,
})

function montar(onSection = vi.fn(), onClose = vi.fn()) {
  render(<PortalAsistente open onClose={onClose} onSection={onSection} />)
  return { onSection, onClose }
}

async function preguntar(texto: string) {
  fireEvent.change(screen.getByLabelText('portalaichatwidget.escribe_tu_pregunta'), { target: { value: texto } })
  fireEvent.click(screen.getByRole('button', { name: 'sdm_enviar' }))
  await screen.findByText('INC-0042', { exact: false })
}

beforeEach(() => {
  sessionStorage.clear()
  h.api.get.mockReset().mockResolvedValue({ data: [] })
  h.api.post.mockReset().mockImplementation((url: string) => {
    if (url === '/portal/asistente') return Promise.resolve({ data: respuesta() })
    if (url.endsWith('/confirmar')) return Promise.resolve({ data: { tipo: 'catalogo', codigo: 'REQ-0101', pendiente_de_aprobacion: false } })
    if (url.endsWith('/cancelar')) return Promise.resolve({ data: { estado: 'cancelled' } })
    if (url.endsWith('/valoracion')) return Promise.resolve({ data: { util: true } })
    return Promise.resolve({ data: {} })
  })
  Object.values(h.toast).forEach(f => f.mockReset())
})
afterEach(() => cleanup())

describe('resumen para la persona del chat en vivo', () => {
  it('toma el texto de la IA o, sin IA, los códigos y títulos de las tarjetas', () => {
    expect(textoDeLaRespuesta({ id: 1, pregunta: 'p', fecha: null, texto: 'Guardado' })).toBe('Guardado')
    const sinIa: Turno = { id: 2, pregunta: '¿Y mi portátil?', fecha: null, r: respuesta() }
    expect(textoDeLaRespuesta(sinIa)).toBe('INC-0042 No carga el informe · KB-0007 Reiniciar la caché · Portátil nuevo')
    const resumen = resumenParaPersona([sinIa], 'Vengo del asistente')
    expect(resumen.split('\n')[0]).toBe('Vengo del asistente')
    expect(resumen).toContain('• ¿Y mi portátil? → INC-0042')
    expect(resumen).not.toContain(ACCION)
  })

  it('se queda en los últimos turnos y no pasa del tope', () => {
    const muchos: Turno[] = Array.from({ length: 20 }, (_, i) => ({ id: i, pregunta: `pregunta ${i} ${'x'.repeat(400)}`, fecha: null }))
    const resumen = resumenParaPersona(muchos, 'C')
    expect(resumen).not.toContain('pregunta 0 ')
    expect(resumen.length).toBeLessThanOrEqual(1900)
  })
})

describe('panel del asistente', () => {
  it('es un diálogo con nombre, da la bienvenida y ejemplos', () => {
    montar()
    expect(screen.getByRole('dialog', { name: 'asis.titulo' })).toBeInTheDocument()
    expect(screen.getByText('asis.bienvenida')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'pv.pregunta_ejemplo' })).toBeInTheDocument()
  })

  it('pregunta al punto único y pinta tarjetas con códigos, nunca ids', async () => {
    montar()
    await preguntar('¿Cómo va lo mío?')
    expect(h.api.post).toHaveBeenCalledWith('/portal/asistente', { mensaje: '¿Cómo va lo mío?', sesion: undefined, idioma: 'es' })
    expect(screen.getByText('KB-0007', { exact: false })).toBeInTheDocument()
    for (const id of [SESION, MENSAJE, ACCION]) expect(document.body.textContent).not.toContain(id)
    expect(JSON.parse(sessionStorage.getItem(CLAVE_SESION) ?? 'null')).toBe(SESION)
    expect(JSON.parse(sessionStorage.getItem(CLAVE_TURNOS) ?? '[]')).toHaveLength(1)
  })

  it('no crea nada hasta confirmar la propuesta', async () => {
    montar()
    await preguntar('Quiero un portátil')
    expect(h.api.post).toHaveBeenCalledTimes(1)
    fireEvent.click(screen.getByRole('button', { name: 'sdm_si_pedir' }))
    await waitFor(() => expect(h.api.post).toHaveBeenCalledWith(`/portal/asistente/acciones/${ACCION}/confirmar`))
    await waitFor(() => expect(screen.queryByRole('button', { name: 'sdm_si_pedir' })).toBeNull())
  })

  it('descartar la propuesta la cancela en el servidor', async () => {
    montar()
    await preguntar('Quiero un portátil')
    fireEvent.click(screen.getByRole('button', { name: 'sdm_no' }))
    await waitFor(() => expect(h.api.post).toHaveBeenCalledWith(`/portal/asistente/acciones/${ACCION}/cancelar`))
    expect(await screen.findByText('sdm_cancelado')).toBeInTheDocument()
  })

  it('valora la respuesta con 👍 y lo marca pulsado', async () => {
    montar()
    await preguntar('¿Cómo va lo mío?')
    const arriba = screen.getByRole('button', { name: 'portalaichatwidget.voto_up' })
    expect(arriba).toHaveAttribute('aria-pressed', 'false')
    fireEvent.click(arriba)
    await waitFor(() => expect(h.api.post).toHaveBeenCalledWith(`/portal/asistente/mensajes/${MENSAJE}/valoracion`, { util: true }))
    await waitFor(() => expect(screen.getByRole('button', { name: 'portalaichatwidget.voto_up' })).toHaveAttribute('aria-pressed', 'true'))
  })

  it('«Hablar con una persona» deja el resumen, va a Soporte y abre el chat en vivo', async () => {
    const aviso = vi.fn()
    window.addEventListener(EVENTO_ABRIR_CHAT_EN_VIVO, aviso)
    const { onSection, onClose } = montar()
    await preguntar('¿Cómo va lo mío?')
    fireEvent.click(screen.getByRole('button', { name: 'sdm_hablar_persona' }))
    expect(onSection).toHaveBeenCalledWith('support')
    expect(onClose).toHaveBeenCalled()
    expect(aviso).toHaveBeenCalledTimes(1)
    const resumen = JSON.parse(sessionStorage.getItem(CLAVE_RESUMEN_PARA_PERSONA) ?? '""') as string
    expect(resumen).toContain('asis.resumen_para_persona')
    expect(resumen).toContain('¿Cómo va lo mío?')
    window.removeEventListener(EVENTO_ABRIR_CHAT_EN_VIVO, aviso)
  })

  it('si el servidor falla, devuelve la pregunta al editor y avisa', async () => {
    h.api.post.mockRejectedValueOnce(new Error('caído'))
    montar()
    fireEvent.change(screen.getByLabelText('portalaichatwidget.escribe_tu_pregunta'), { target: { value: 'Hola' } })
    fireEvent.click(screen.getByRole('button', { name: 'sdm_enviar' }))
    await waitFor(() => expect(h.toast.error).toHaveBeenCalledWith('sdm_error'))
    expect(screen.getByLabelText('portalaichatwidget.escribe_tu_pregunta')).toHaveValue('Hola')
  })

  it('al volver sin la conversación en el navegador la recupera del servidor', async () => {
    sessionStorage.setItem(CLAVE_SESION, JSON.stringify(SESION))
    h.api.get.mockResolvedValue({ data: [
      { id: 'u1', role: 'user', content: 'Pregunta de antes', created_at: null },
      { id: MENSAJE, role: 'assistant', content: 'Respuesta de antes', created_at: null },
    ] })
    montar()
    expect(await screen.findByText('Respuesta de antes')).toBeInTheDocument()
    expect(h.api.get).toHaveBeenCalledWith('/portal/asistente/historial', { params: { sesion: SESION } })
  })
})
