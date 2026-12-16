/** Superadmin sin empresa elegida: el contador del chat no abre el selector ni sigue preguntando (16-12-2026). */
import { describe, expect, it, vi } from 'vitest'
import type { AxiosAdapter } from 'axios'
import { AxiosError } from 'axios'
import api from '../services/api'
import { collabApi } from '../services/collaborationApi'

const sinEmpresa: AxiosAdapter = config => Promise.reject(new AxiosError('409', undefined, config, undefined,
  { status: 409, statusText: '', headers: {}, config, data: { code: 'empresa_requerida' } }))

describe('409 empresa_requerida', () => {
  it('un sondeo no abre el selector; lo que pide la persona, sí', async () => {
    const antes = api.defaults.adapter
    const abrir = vi.fn()
    window.addEventListener('contecflow:empresa-requerida', abrir)
    api.defaults.adapter = sinEmpresa
    try {
      await expect(collabApi.listNotifications(true, true)).rejects.toBeTruthy()
      expect(abrir).not.toHaveBeenCalled()
      await expect(collabApi.listNotifications()).rejects.toBeTruthy()
      expect(abrir).toHaveBeenCalledTimes(1)
    } finally {
      api.defaults.adapter = antes
      window.removeEventListener('contecflow:empresa-requerida', abrir)
    }
  })
})
