// Migración 227 (docs/BPM.md §12): diagramas de flujos de otros editores con fichas traducibles.
import { describe, it, expect } from 'vitest'
import { leerParametros, textoDeHoras, textoDelPaso, traducirDiagramaDeFlujo, traducirTexto, TIPOS_DE_FLUJO } from './flujos'
import es from '../../i18n/langs/es.mjs'
import en from '../../i18n/langs/en.mjs'
import zh from '../../i18n/langs/zh.mjs'

const DICC: Record<string, string> = {
  'bpm_flujos.d_inicio': 'Inicio',
  'bpm_flujos.d_si_cumple': '¿{c}?',
  'bpm_flujos.sin_datos': 'Sin datos',
  'bpm_flujos.n_horas': '{n} h',
  'bpm_flujos.n_dias': '{n} d',
}
const t = (k: string, p?: Record<string, unknown>) =>
  (DICC[k] ?? k).replace(/\{(\w+)\}/g, (_m, n: string) => String(p?.[n] ?? ''))

describe('flujos en el BPM', () => {
  it('traduce las fichas del diagrama y vuelve a escapar el XML', () => {
    const xml = '<bpmn:startEvent id="a" name="⟦bpm_flujos.d_inicio⟧" />'
      + '<bpmn:exclusiveGateway id="b" name="⟦bpm_flujos.d_si_cumple|c=importe &gt; 1000 &amp; &quot;x&quot;⟧" />'
    const salida = traducirDiagramaDeFlujo(xml, t, 'es')
    expect(salida).toContain('name="Inicio"')
    expect(salida).toContain('name="¿importe &gt; 1000 &amp; &quot;x&quot;?"')
  })

  it('una clave sin texto usa la alternativa del backend y un nombre en varios idiomas el de quien mira', () => {
    expect(traducirTexto(t, 'es', '⟦automations.trig_nuevo|_=nuevo⟧')).toBe('nuevo')
    expect(traducirTexto(t, 'en', '⟦i18n|es=Estudio|en=Study|_=Estudio⟧')).toBe('Study')
    expect(traducirTexto(t, 'fr', '⟦i18n|es=Estudio|en=Study|_=Estudio⟧')).toBe('Estudio')
    expect(leerParametros('|a=1|b=x=y')).toEqual({ a: '1', b: 'x=y' })
  })

  it('el paso atascado y las horas: sin dato dice «Sin datos», nunca 0', () => {
    expect(textoDelPaso(t, 'en', { es: 'Fase', en: 'Phase' })).toBe('Phase')
    expect(textoDelPaso(t, 'es', 'Dirección')).toBe('Dirección')
    expect(textoDeHoras(t, null, 'es')).toBe('Sin datos')
    expect(textoDeHoras(t, 5, 'es')).toBe('5 h')
    expect(textoDeHoras(t, 72, 'es')).toBe('3 d')
  })

  it('cada tipo de flujo y cada texto tiene traducción en es, en y zh', () => {
    const claves = Object.keys((es as unknown as Record<string, Record<string, string>>).bpm_flujos)
    for (const d of [en, zh] as unknown as Record<string, Record<string, string>>[]) {
      expect(Object.keys(d.bpm_flujos).sort()).toEqual([...claves].sort())
    }
    for (const tipo of TIPOS_DE_FLUJO) expect(claves).toContain(`tipo_${tipo}`)
  })
})
