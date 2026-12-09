// @vitest-environment node
// Vigilante unificado de traducciones (02-12-2026). Los detectores de frontend/scripts existían, pero solo saltaban
// si alguien los lanzaba a mano; ningún test los ejecutaba. Aquí, en la suite:
//   · check_i18n_traducido: nada nuevo copiado del castellano (operador es/en/zh y los 8 idiomas del portal), ningún
//     literal nuevo fuera de t(), ninguna clave pedida a t() sin definir, ni claves que falten o sobren en el portal;
//   · check_i18n: es, en y zh con las mismas claves, ninguna vacía y el chino sin copiar del inglés (PENDIENTE 55);
//   · check_i18n_variables: las mismas variables en los tres idiomas;
//   · check_i18n_duplicates: ninguna clave declarada dos veces (JavaScript descarta en silencio la primera);
//   · check_i18n_claves_sin_definir: ninguna t('x.y') sin su clave.
// Revisión de calidad completa del 02-12-2026 con IA (scripts/i18n_revisar_con_ia.py): docs/I18N.md.
import { execFileSync } from 'node:child_process'
import path from 'node:path'
import { describe, it, expect } from 'vitest'

const FRONT = path.resolve(__dirname, '../..')
const correr = (script: string) => {
  try {
    return { ok: true, salida: execFileSync(process.execPath, [`scripts/${script}.mjs`], { cwd: FRONT, encoding: 'utf8', timeout: 280_000 }) }
  } catch (e) {
    const err = e as { stdout?: string; stderr?: string }
    return { ok: false, salida: `${err.stdout ?? ''}${err.stderr ?? ''}` }
  }
}

describe('vigilante unificado de traducciones', () => {
  it('nada nuevo sin traducir, sin literales nuevos ni claves sin definir (operador y portal)', () => {
    const r = correr('check_i18n_traducido')
    expect(r.salida).toContain('Nada nuevo sin traducir')
    expect(r.ok).toBe(true)
  }, 300_000)

  // PENDIENTE 55 [A4]: una sola comprobación para todas las claves; sustituye a las copias por módulo («mismas claves
  // en X y ninguna vacía», «el chino no es una copia del inglés») que había en cmdbRiesgo, cmdbSoftware, sdMercado,
  // clientesInternos, planificador, motorAnaliticoPantallas y gestorDocumentalPantallas.
  it('es, en y zh con las mismas claves, ninguna vacía y el chino sin copiar del inglés', () => {
    const r = correr('check_i18n')
    expect(r.salida).toContain('"ok": true')
    expect(r.ok).toBe(true)
  }, 300_000)

  it('las variables cuadran en los tres idiomas', () => {
    const r = correr('check_i18n_variables')
    expect(r.salida).toContain('Las variables cuadran')
  }, 300_000)

  it('ninguna clave declarada dos veces', () => {
    const r = correr('check_i18n_duplicates')
    expect(r.salida).toMatch(/es: \d+ claves declaradas, 0 duplicadas/)
    expect(r.salida).toMatch(/en: \d+ claves declaradas, 0 duplicadas/)
    expect(r.salida).toMatch(/zh: \d+ claves declaradas, 0 duplicadas/)
  }, 300_000)

  it('ninguna clave pedida a t() sin definir', () => {
    const r = correr('check_i18n_claves_sin_definir')
    expect(r.salida).toContain('Ninguna clave pedida a t() se queda sin definir')
  }, 300_000)
})
