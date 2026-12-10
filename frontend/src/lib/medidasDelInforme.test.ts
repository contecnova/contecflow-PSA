// @vitest-environment node
// Formateador de lo medido por los controles del informe de cumplimiento (PENDIENTE 71, 10-12-2026).
// Regla: nunca una clave técnica ni JSON en bruto en pantalla. Las claves del servidor sin rótulo las vigila
// `tests/test_medidas_del_informe_con_rotulo.py` (backend) frente a las claves `grc.medido_*` de es, en y zh.
import { describe, it, expect } from 'vitest'
import { medidasLegibles, rotuloDeMedida } from './medidasDelInforme'

const TEXTOS: Record<string, string> = {
  'common.yes': 'Sí', 'common.no': 'No', 'grc.medido_nivel': 'Nivel {n}',
  'grc.medido_modo_full': 'Cadena entera verificada ahora', 'grc.medido_modo_incremental': 'Desde el último punto de control',
  'grc.medido_ok': 'Sin roturas', 'grc.medido_rows_checked': 'Filas verificadas en total', 'grc.medido_mode': 'Cómo se verificó',
  'grc.medido_checkpoint': 'Punto de control', 'grc.medido_seq': 'Número de fila', 'grc.medido_verified_at': 'Verificado el',
  'grc.medido_last_full_run_ok': 'La última verificación completa salió bien', 'grc.medido_evidence': 'Evidencia',
  'grc.medido_head': 'Cabeza de la cadena', 'grc.medido_pct': 'Cobertura', 'grc.medido_roles': 'Roles',
  'grc.medido_methods': 'Métodos', 'grc.medido_valor_totp': 'Aplicación de códigos', 'grc.medido_valor_webauthn': 'Llave de acceso',
  'grc.medido_daily_budget_usd': 'Presupuesto diario', 'grc.medido_by_layer_pct_90d': 'Cumplimiento por nivel',
  'grc.medido_connectors': 'Conectores', 'grc.medido_valor_teams': 'Teams', 'grc.medido_days': 'Días',
  'grc.medido_dia_1': 'lunes', 'grc.medido_dia_2': 'martes', 'rol_usuario.admin': 'Dirección',
  'grc.medido_role': 'Rol', 'grc.medido_allowed_domains': 'Dominios permitidos', 'grc.medido_without_factor_sample': 'Cuentas sin segundo factor',
}
const t = (clave: string, vars?: Record<string, unknown>) => {
  const texto = TEXTOS[clave] ?? clave
  return vars ? texto.replace(/\{(\w+)\}/g, (_, k) => String(vars[k])) : texto
}
const planas = (m: ReturnType<typeof medidasLegibles>): string[] =>
  m.flatMap(x => [x.etiqueta, x.valor ?? '', ...(x.hijos ? planas(x.hijos) : [])])

describe('medidasLegibles', () => {
  it('el control de la cadena: rótulos, Sí/No, texto del modo, evidencia tal cual y el punto de control como sub-lista', () => {
    const r = medidasLegibles(t, {
      ok: true, rows_checked: 12345, mode: 'incremental', evidence: 'Cadena verificada desde la fila 100.',
      head: { seq: 12345, entry_hash: null },
      checkpoint: { seq: 100, verified_at: '2026-12-10T03:30:00+00:00', last_full_run_ok: false },
    })
    expect(r[0]).toEqual({ etiqueta: 'Sin roturas', valor: 'Sí' })
    expect(r[1].etiqueta).toBe('Filas verificadas en total')
    expect(r[1].valor).toMatch(/12.?345/)
    expect(r[2]).toEqual({ etiqueta: 'Cómo se verificó', valor: 'Desde el último punto de control' })
    expect(r[3]).toEqual({ etiqueta: 'Evidencia', valor: 'Cadena verificada desde la fila 100.' })
    expect(r[4].etiqueta).toBe('Cabeza de la cadena')
    expect(r[4].hijos?.map(h => h.valor)).toEqual([expect.stringMatching(/12.?345/), '—'])
    expect(r[5].hijos?.[0].etiqueta).toBe('Número de fila')
    expect(r[5].hijos?.[1].etiqueta).toBe('Verificado el')
    expect(r[5].hijos?.[1].valor).not.toContain('T03:30')   // fecha con el formato regional, no ISO
    expect(r[5].hijos?.[2]).toEqual({ etiqueta: 'La última verificación completa salió bien', valor: 'No' })
  })

  it('nunca pinta una clave técnica ni JSON en bruto', () => {
    const r = medidasLegibles(t, { ok: false, mode: 'full', checkpoint: null, head: { seq: 0, entry_hash: null }, clave_nueva_sin_rotulo: 3 })
    const todo = planas(r).join(' | ')
    expect(todo).not.toMatch(/rows_checked|entry_hash|checkpoint|mode|[{}"]/)
    expect(r[2]).toEqual({ etiqueta: 'Punto de control', valor: '—' })
    expect(r[4].etiqueta).toBe('Clave nueva sin rotulo')   // sin rótulo: humanizada, no la clave
  })

  it('porcentajes, importes, listas de códigos y roles', () => {
    const r = medidasLegibles(t, { pct: 87.5, daily_budget_usd: 12, methods: ['totp', 'webauthn'], roles: ['admin'], allowed_domains: [] })
    expect(r[0].valor).toMatch(/87[.,]5\s?%/)
    expect(r[1].valor).toMatch(/12/)
    expect(r[1].valor).not.toBe('12')                       // con moneda
    expect(r[2].valor).toBe('Aplicación de códigos, Llave de acceso')
    expect(r[3].valor).toBe('Dirección')
    expect(r[4].valor).toBe('—')
  })

  it('objetos cuyas claves son datos: nivel numérico y conector traducidos, con sus porcentajes', () => {
    const r = medidasLegibles(t, { by_layer_pct_90d: { 1: 80, 2: 100 }, connectors: { teams: false } })
    expect(r[0].hijos?.map(h => h.etiqueta)).toEqual(['Nivel 1', 'Nivel 2'])
    expect(r[0].hijos?.[0].valor).toMatch(/80\s?%/)
    expect(r[1].hijos).toEqual([{ etiqueta: 'Teams', valor: 'No' }])
  })

  it('días de la semana, listas de personas tal cual y lista de objetos con el correo como rótulo', () => {
    const r = medidasLegibles(t, { days: '1,2', without_factor_sample: ['ana@empresa.com'],
      list: [{ email: 'ana@empresa.com', role: 'admin', capabilities: ['costes_ver'] }] })
    expect(r[0].valor).toBe('lunes, martes')
    expect(r[1].valor).toBe('ana@empresa.com')
    expect(r[2].hijos?.[0].etiqueta).toBe('ana@empresa.com')
    expect(r[2].hijos?.[0].hijos?.find(h => h.etiqueta === 'Rol')?.valor).toBe('Dirección')
  })

  it('rotuloDeMedida: sin traducción, la clave humanizada', () => {
    expect(rotuloDeMedida(t, 'rows_checked')).toBe('Filas verificadas en total')
    expect(rotuloDeMedida(t, 'algo_sin_rotulo')).toBe('Algo sin rotulo')
  })
})
