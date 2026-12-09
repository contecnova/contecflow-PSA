// PENDIENTE 55 [A3]: un solo CSV en el navegador, con el separador y la coma decimal del idioma.
import { describe, expect, it } from 'vitest'
import { aCsv, aCsvDeObjetos, formatoCsv } from '../utils/csv'

describe('CSV común', () => {
  it('castellano y alemán: punto y coma y coma decimal; inglés y chino: coma y punto', () => {
    expect(formatoCsv('es-ES')).toEqual({ separador: ';', coma: ',' })
    expect(formatoCsv('de-DE')).toEqual({ separador: ';', coma: ',' })
    expect(formatoCsv('en-GB')).toEqual({ separador: ',', coma: '.' })
    expect(formatoCsv('zh-CN')).toEqual({ separador: ',', coma: '.' })
  })

  it('comillas solo cuando hacen falta, números con la coma del idioma y fórmulas neutralizadas', () => {
    const es = formatoCsv('es-ES')
    expect(aCsv(['t', 'n'], [['uno; dos', -3.25], ['=HYPERLINK()', 0], ['di "x"', null]], es))
      .toBe('t;n\r\n"uno; dos";-3,25\r\n\'=HYPERLINK();0\r\n"di ""x""";')
    expect(aCsv(['a'], [['1,5']], formatoCsv('en-GB'))).toBe('a\r\n"1,5"')
  })

  it('de objetos: columnas en orden de aparición', () => {
    expect(aCsvDeObjetos([{ a: 1 }, { b: 2.5, a: 3 }], formatoCsv('es-ES'))).toBe('a;b\r\n1;\r\n3;2,5')
  })
})
