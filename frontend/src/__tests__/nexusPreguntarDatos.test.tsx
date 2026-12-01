/**
 * NexusAssist «Preguntar a los datos» (D4, docs/MOTOR_ANALITICO.md §13.1 y §14.6).
 *
 * Con el conmutador, `POST /ai/chat` va con `context_type: "analitica"` y la conversación del motor en
 * `context_id` (la de `data.analitica.conversacion_id` del turno anterior); la respuesta se pinta con
 * `RespuestaAnalitica` dentro de la burbuja (`FilaDeMensaje`). Sin `analitica.preguntar` no hay conmutador.
 */
import { describe, it, expect, vi, beforeAll, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import fs from 'node:fs'
import path from 'node:path'
import { AppLangProvider } from '../i18n/AppLangContext'
import { AuthContext } from '../context/AuthContext'
import { respuestaDelChat } from '../services/api/analitica'
import es from '../i18n/langs/es.mjs'
import en from '../i18n/langs/en.mjs'
import zh from '../i18n/langs/zh.mjs'

const { chat } = vi.hoisted(() => ({ chat: vi.fn() }))
vi.mock('../services/api', () => ({
  default: { get: () => Promise.resolve({ data: {} }) },
  nexusAgentApi: {
    chat: (...a: unknown[]) => chat(...a),
    listConversations: () => Promise.resolve({ data: [] }),
    getConversation: () => Promise.resolve({ data: { messages: [] } }),
    deleteConversations: () => Promise.resolve({ data: {} }),
    feedback: () => Promise.resolve({ data: {} }),
  },
  sdKbApi: { createCorrection: () => Promise.resolve({ data: {} }) },
}))
vi.mock('../context/ConfirmContext', () => ({ useConfirm: () => ({ openConfirm: vi.fn() }) }))
vi.mock('../context/ToastContext', () => ({ useToast: () => ({ success: vi.fn(), error: vi.fn(), info: vi.fn() }) }))

import NexusAssistPanel from '../components/layout/NexusAssistPanel'

const raiz = path.resolve(__dirname, '..')

beforeAll(async () => {
  // La respuesta del motor se carga perezosa (`lazy`): se precarga para que el primer render no dependa de
  // lo que tarde la importación en una máquina cargada (01-12-2026).
  await import('../components/analitica/RespuestaAnalitica')
  Element.prototype.scrollIntoView = Element.prototype.scrollIntoView || (() => {})
  if (!('ResizeObserver' in globalThis)) {
    (globalThis as Record<string, unknown>).ResizeObserver = class { observe() {} unobserve() {} disconnect() {} }
  }
}, 60_000)
beforeEach(() => { chat.mockReset(); localStorage.clear() })

function montar(capacidades: string[]) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <AuthContext.Provider value={{ puede: (c: string) => capacidades.includes(c) } as never}>
          <AppLangProvider>
            <NexusAssistPanel open onClose={() => {}} context={{ page: '/projects' }} />
          </AppLangProvider>
        </AuthContext.Provider>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

const respuesta = (conversacion: string, n: number) => ({
  data: {
    conversation_id: 'nexus-1', message: `Hay ${n} proyectos activos.\n\nFuente: proyectos_activos`, tokens_used: 0,
    latency_ms: 5, message_id: 'm1', sources: [], correction_applied: false,
    analitica: {
      tipo: 'respuesta', conversacion_id: conversacion, pregunta_id: 'p1', titulo: null, columnas: ['valor'], filas: [[n]],
      truncado: false, grafico: null, metrica: { clave: 'proyectos_activos', version: 'v1', estado: 'certificada' },
      motor: { motor: 'postgres', motivo: 'directo', frescura: null, en_directo: true }, confianza: null,
      recibo: { id: 'r1', firmado: true }, avisos: [],
    },
  },
})

const enviar = (texto: string) => {
  const campo = screen.getAllByRole('textbox').find(el => el.tagName === 'TEXTAREA') as HTMLTextAreaElement
  fireEvent.change(campo, { target: { value: texto } })
  fireEvent.keyDown(campo, { key: 'Enter' })
}

describe('NexusAssist: conmutador «Preguntar a los datos»', () => {
  it('sin `analitica.preguntar` no aparece', () => {
    montar(['ia.usar'])
    expect(screen.queryByRole('switch')).toBeNull()
  })

  it('activado: manda `context_type: "analitica"`, guarda la conversación del motor y la reenvía en `context_id`', async () => {
    chat.mockResolvedValueOnce(respuesta('motor-1', 4)).mockResolvedValueOnce(respuesta('motor-1', 5))
    const { container } = montar(['ia.usar', 'analitica.preguntar'])
    fireEvent.click(screen.getByRole('switch'))
    enviar('¿Cuántos proyectos activos hay?')
    await waitFor(() => expect(chat).toHaveBeenCalledTimes(1))
    expect(chat.mock.calls[0][0]).toMatchObject({ message: '¿Cuántos proyectos activos hay?', context_type: 'analitica', context_id: null })
    // La respuesta del motor, con su pieza, dentro de la burbuja del bot.
    expect(await screen.findByText(/Hay 4 proyectos activos/)).toBeInTheDocument()
    expect(container.querySelector('.chat-msg__body')).not.toBeNull()

    enviar('¿Y por tipo?')
    await waitFor(() => expect(chat).toHaveBeenCalledTimes(2))
    expect(chat.mock.calls[1][0]).toMatchObject({ context_type: 'analitica', context_id: 'motor-1', conversation_id: 'nexus-1' })
  })

  it('desactivado: el chat de siempre, con el contexto de la pantalla', async () => {
    chat.mockResolvedValueOnce({ data: { conversation_id: 'n2', message: 'Hola', tokens_used: 1, latency_ms: 1, message_id: null, sources: [], correction_applied: false } })
    montar(['ia.usar', 'analitica.preguntar'])
    enviar('Hola')
    await waitFor(() => expect(chat).toHaveBeenCalledTimes(1))
    expect(chat.mock.calls[0][0].context_type).not.toBe('analitica')
  })
})

describe('respuesta del motor en el chat (contrato de `data.analitica`)', () => {
  it('normaliza la respuesta: texto del turno, métrica, motor y recibo; quita métrica y motor vacíos', () => {
    const r = respuestaDelChat(respuesta('c', 3).data.analitica, 'Texto', '¿Cuántos?')
    expect(r.texto).toBe('Texto')
    expect(r.pregunta).toBe('¿Cuántos?')
    expect(r.metrica?.clave).toBe('proyectos_activos')
    expect(r.motor?.motor).toBe('postgres')
    expect(r.recibo).toEqual({ id: 'r1', firmado: true })
    expect(r.conversacion_id).toBe('c')
    const sinMetrica = respuestaDelChat({ tipo: 'respuesta', conversacion_id: 'c', metrica: {}, motor: {}, columnas: [], filas: [] }, 'x')
    expect(sinMetrica.metrica).toBeNull()
    expect(sinMetrica.motor).toBeNull()
  })

  it('una aclaración se pinta como aclaración', () => {
    const r = respuestaDelChat({ tipo: 'aclaracion', conversacion_id: 'c', pregunta_id: 'p',
      aclaracion: { motivo: null, preguntas: [{ texto: '¿Qué periodo?', opciones: ['Este mes', 'Este año'] }] } }, '¿Qué periodo?')
    expect(r.estado).toBe('aclarar')
    expect(r.aclaracion?.preguntas[0].opciones).toEqual(['Este mes', 'Este año'])
  })
})

describe('panel y textos', () => {
  const panel = fs.readFileSync(path.join(raiz, 'components/layout/NexusAssistPanel.tsx'), 'utf8')
  it('usa las piezas del chat y del motor, y el interruptor del kit', () => {
    expect(panel).toMatch(/FilaDeMensaje/)
    expect(panel).toMatch(/import\('\.\.\/analitica\/RespuestaAnalitica'\)/)
    expect(panel).toMatch(/<Switch /)
    expect(panel).toMatch(/context_type: 'analitica', context_id: convMotor/)
  })
  it('textos del conmutador en es, en y zh', () => {
    const grupo = (d: unknown) => (d as Record<string, Record<string, string>>).nexusassist
    for (const d of [es, en, zh]) {
      for (const k of ['preguntar_datos', 'preguntar_datos_ayuda', 'preguntar_datos_placeholder']) expect(grupo(d)[k], k).toBeTruthy()
    }
    expect(grupo(en).preguntar_datos).not.toBe(grupo(es).preguntar_datos)
  })
})
