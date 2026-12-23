/**
 * PENDIENTE 132 (22-12-2026): al entrar no se piden de fondo rutas que van a fallar. El superadmin sin empresa elegida
 * recibía 409 `empresa_requerida` en `/settings/general`, `/ws/ticket` y `/collaboration/notifications`
 * (`e2e/resultados/api.log:35-39`); quien no tiene `demanda.config` recibía 403 en `/demand/catalog`.
 */
import fs from 'node:fs'
import path from 'node:path'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const h = vi.hoisted(() => ({ estado: vi.fn() }))
vi.mock('../services/api/plataforma', () => ({ accesoEmpresaApi: { estado: h.estado } }))

import {
  fijarUsuarioDeSesion, necesitaEmpresaElegida, olvidarEmpresaElegida, puedePedirDatosDeEmpresa, puedePedirDatosDeEmpresaAhora,
} from '../services/empresaActiva'

const SUPER = { id: 's1', capacidades: ['plataforma.empresas', 'proyectos.ver'] }
const PERSONA = { id: 'u1', capacidades: ['proyectos.ver'] }

beforeEach(() => { olvidarEmpresaElegida(); h.estado.mockReset() })

describe('peticiones de fondo con empresa (132)', () => {
  it('solo la sesión de plataforma necesita empresa elegida', () => {
    expect(necesitaEmpresaElegida(SUPER)).toBe(true)
    expect(necesitaEmpresaElegida(PERSONA)).toBe(false)
    expect(necesitaEmpresaElegida(null)).toBe(false)
  })

  it('un usuario de empresa pide sin preguntar a la plataforma', async () => {
    expect(await puedePedirDatosDeEmpresa(PERSONA)).toBe(true)
    expect(h.estado).not.toHaveBeenCalled()
  })

  it('el superadmin sin empresa elegida no pide; con ella sí; se pregunta una sola vez', async () => {
    h.estado.mockResolvedValue({ data: { acceso: null } })
    expect(await puedePedirDatosDeEmpresa(SUPER)).toBe(false)
    expect(await puedePedirDatosDeEmpresa(SUPER)).toBe(false)
    expect(h.estado).toHaveBeenCalledTimes(1)
    olvidarEmpresaElegida()
    h.estado.mockResolvedValue({ data: { acceso: { id: 'a1', organization_id: 'o1' } } })
    expect(await puedePedirDatosDeEmpresa(SUPER)).toBe(true)
  })

  it('con la sesión registrada por AuthProvider; sin registrar no frena (piezas sueltas)', async () => {
    expect(await puedePedirDatosDeEmpresaAhora()).toBe(true)
    h.estado.mockResolvedValue({ data: { acceso: null } })
    fijarUsuarioDeSesion(SUPER)
    expect(await puedePedirDatosDeEmpresaAhora()).toBe(false)
    fijarUsuarioDeSesion(PERSONA)
    expect(await puedePedirDatosDeEmpresaAhora()).toBe(true)
  })

  it('si la plataforma no responde, no pide y vuelve a preguntar la próxima vez', async () => {
    const aviso = vi.spyOn(console, 'warn').mockImplementation(() => {})
    h.estado.mockRejectedValueOnce(new Error('red')).mockResolvedValueOnce({ data: { acceso: { id: 'a1' } } })
    expect(await puedePedirDatosDeEmpresa(SUPER)).toBe(false)
    expect(await puedePedirDatosDeEmpresa(SUPER)).toBe(true)
    expect(aviso).toHaveBeenCalled()
    aviso.mockRestore()
  })

  it('las tres peticiones de fondo y el catálogo de demanda preguntan antes', () => {
    const leer = (rel: string) => fs.readFileSync(path.resolve(__dirname, '..', rel), 'utf8')
    expect(leer('context/AuthContext.tsx')).toMatch(/puedePedirDatosDeEmpresa\(user\)[\s\S]{0,200}\/settings\/general/)
    expect(leer('hooks/useAvisosEnVivo.ts')).toMatch(/puedePedirDatosDeEmpresaAhora\(\)[\s\S]{0,400}\/ws\/ticket/)
    expect(leer('context/ChatRealtimeContext.tsx')).toMatch(/puedePedirDatosDeEmpresaAhora\(\)[\s\S]{0,300}listNotifications\(true, true\)/)
    expect(leer('components/demanda/comunes.tsx')).toMatch(/enabled: puede\('demanda\.config'\)/)
  })
})
