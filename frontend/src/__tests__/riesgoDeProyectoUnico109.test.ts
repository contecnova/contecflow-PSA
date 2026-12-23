/**
 * PENDIENTE 109 (22-12-2026): un solo indicador de riesgo en la tarjeta de proyecto, oculto en los terminados, y las
 * cifras «En riesgo» y «>90 % presupuesto» solo con proyectos en marcha.
 */
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import es from '../i18n/langs/es.mjs'
import en from '../i18n/langs/en.mjs'
import zh from '../i18n/langs/zh.mjs'
import { ETIQUETA_DE_RIESGO, estaTerminado } from '../pages/proyectos/compartido'

const fuente = (rel: string) => readFileSync(join(__dirname, '..', rel), 'utf8')
const valor = (dic: Record<string, unknown>, clave: string) =>
  clave.split('.').reduce<unknown>((o, k) => (o as Record<string, unknown> | undefined)?.[k], dic)

describe('riesgo de proyecto (109)', () => {
  it('los estados terminados no se consideran en marcha', () => {
    for (const e of ['completed', 'closed', 'cancelled', 'archived']) expect(estaTerminado(e)).toBe(true)
    for (const e of ['planning', 'active', 'paused', 'on_hold', '', null, undefined]) expect(estaTerminado(e)).toBe(false)
  })

  it('cada nivel tiene su texto «Riesgo …» en los tres idiomas del operador', () => {
    for (const nivel of ['low', 'medium', 'high', 'critical']) {
      const clave = ETIQUETA_DE_RIESGO[nivel]
      for (const dic of [es, en, zh]) expect(typeof valor(dic as Record<string, unknown>, clave)).toBe('string')
    }
    for (const dic of [es, en, zh]) expect(typeof valor(dic as Record<string, unknown>, 'proyectos_ui.prevision_desvio')).toBe('string')
  })

  it('la tarjeta no pinta la previsión del modelo junto al riesgo del proyecto', () => {
    const tarjeta = fuente('pages/proyectos/TarjetaDeProyecto.tsx')
    expect(tarjeta).not.toMatch(/ProjectRiskBadge/)
    expect(tarjeta).toMatch(/estaTerminado\(project\.status\)/)
  })

  it('las cifras de riesgo y presupuesto descartan los terminados', () => {
    // PENDIENTE 138 (22-12-2026): las cuenta el servidor (`GET /projects/summary`, `app/services/proyectos_listado.py`,
    // que descarta los terminados; lo prueba `tests/test_listas_paginadas_138.py`): la pantalla solo las pinta.
    const pagina = fuente('pages/ProjectsPage.tsx')
    expect(pagina).toMatch(/atRisk: resumen\?\.en_riesgo/)
    expect(pagina).toMatch(/overBudget: resumen\?\.sobre_presupuesto/)
    expect(pagina).not.toMatch(/proyectos\.filter\(enRiesgo\)|projects\.filter\(enRiesgo\)/)
  })
})
