// @vitest-environment node
// 21-12-2026 (PENDIENTE 99): el vigilante `piezas` (scripts/kit/comprobarPiezas.mjs, sección `piezas` de
// kit-pendientes.json) ve pies, botones, barras, celdas, insignias y esqueletos hechos a mano. Aquí se comprueba
// que detecta cada caso con una muestra (y no sus parecidos legítimos) y que src está a 0.
// Ver docs/GUIA_DE_DISENO.md §8.12.
import fs from 'node:fs'
import os from 'node:os'
import path from 'node:path'
import { describe, it, expect, afterAll } from 'vitest'
import { recuentoPiezas, COMPROBACIONES_PIEZAS, BARRAS_PERMITIDAS, BOTONES_PERMITIDOS } from '../../scripts/kit/comprobarPiezas.mjs'

const RAIZ = path.resolve(__dirname, '../..')
const MUESTRA = fs.mkdtempSync(path.join(os.tmpdir(), 'kit-piezas-'))
afterAll(() => fs.rmSync(MUESTRA, { recursive: true, force: true }))

function escribir(rel: string, texto: string) {
  const p = path.join(MUESTRA, rel)
  fs.mkdirSync(path.dirname(p), { recursive: true })
  fs.writeFileSync(p, texto)
}

escribir('src/pages/Muestra.css', `
  .mu-pie-acciones { display: flex; justify-content: flex-end; gap: var(--space-2); }
  .mu-fila-datos { display: flex; justify-content: space-between; }
  .mu-boton-crear { background: var(--accent); color: var(--on-accent); padding: 8px 12px; }
  .mu-enlace { background: none; border: none; color: var(--accent); }
  .mu-zona { text-align: left; }
  .mu-celda { padding: var(--space-2); font-weight: 600; }
  .mu-celda-ok { white-space: nowrap; }
  .mu-etiqueta-estado { padding: 1px 6px; border-radius: var(--radius-xs); background: var(--surface-3); }
  .mu-etiqueta-texto { color: var(--text-3); }
`)
escribir('src/components/ui/Skeletons.css', `.uiskel-linea-titulo { height: 24px; width: 160px; }`)
escribir('src/pages/Muestra.tsx', `
export function Muestra() {
  return (
    <>
      <div className="mu-pie-acciones">
        <Button variant="secondary">Cancelar</Button>
        <Button>Guardar</Button>
      </div>
      <Modal open>
        <div className="mu-fila-datos"><span>dato</span><strong>1</strong></div>
      </Modal>
      <Pulsable className="mu-boton-crear" onClick={f}>{t('crear')}</Pulsable>
      <Pulsable className="mu-enlace" onClick={f}>Ver</Pulsable>
      <Pulsable className="mu-zona" onClick={f}><div className="ds-card">tarjeta entera</div></Pulsable>
      <Pulsable /* eslint-disable-line contec/sin-boton-de-icono-propio -- excepción: aspa de un chip */ className="mu-enlace" onClick={f}>x</Pulsable>
      <div className="mu-barra" role="progressbar" aria-valuenow={3} />
      <div className="mu-pista"><div className="mu-relleno" style={{ '--mu-width': \`\${pct}%\` } as CSSProperties} /></div>
      <div className="mu-gantt__barra" style={{ '--mu-left': \`\${a}%\`, '--mu-ancho': \`\${b}%\` } as CSSProperties} />
      <TablaSimple>
        <tbody><tr><td className="mu-celda">a</td><td className="mu-celda-ok">b</td></tr></tbody>
      </TablaSimple>
      <table><tbody><tr><td className="mu-celda">fuera de la tabla del kit</td></tr></tbody></table>
      <span className="mu-etiqueta-estado">Activo</span>
      <span className="mu-etiqueta-texto">texto</span>
      <div className="skeleton-line" />
    </>
  )
}
`)

describe('vigilante `piezas`: detecta cada pieza hecha a mano', () => {
  const r = recuentoPiezas(MUESTRA, true) as Record<string, Record<string, string[]>>
  const de = (c: string) => Object.values(r[c]).flat().map(String)

  it('pieAMano: fila propia de botones a la derecha con nombre de pie (no una fila de datos en un diálogo)', () => {
    expect(de('pieAMano')).toEqual([expect.stringContaining('mu-pie-acciones')])
  })
  it('botonAMano: Pulsable pintado como Button o como enlace (no una zona pulsable ni una excepción escrita)', () => {
    expect(de('botonAMano').map(x => x.split(' ')[1]).sort()).toEqual(['mu-boton-crear', 'mu-enlace'])
  })
  it('barraAMano: role="progressbar" a mano y relleno con ancho en % (no un tramo de cronograma)', () => {
    expect(de('barraAMano').map(x => x.split(' ')[1]).sort()).toEqual(['relleno', 'role=progressbar'])
  })
  it('celdaConRelleno: celda de la tabla del kit con padding propio (no fuera de ella)', () => {
    expect(de('celdaConRelleno')).toEqual([expect.stringContaining('mu-celda')])
  })
  it('insigniaAMano: pastilla propia con nombre de etiqueta (no un texto con ese nombre)', () => {
    expect(de('insigniaAMano')).toEqual([expect.stringContaining('mu-etiqueta-estado')])
  })
  it('esqueletoAMano: `skeleton-line` fuera de Esqueleto y `.uiskel-*` con medidas', () => {
    expect(de('esqueletoAMano')).toHaveLength(2)
  })
})

describe('vigilante `piezas`: src a 0', () => {
  it('ninguna regla tiene hallazgos (las excepciones van con su motivo en el propio fichero de reglas)', () => {
    const real = recuentoPiezas(RAIZ) as Record<string, Record<string, number>>
    for (const c of COMPROBACIONES_PIEZAS) expect(real[c], c).toEqual({})
  }, 60_000)

  it('las listas de permitidos llevan motivo y el fichero existe', () => {
    for (const [f, motivo] of Object.entries({ ...BARRAS_PERMITIDAS, ...BOTONES_PERMITIDOS })) {
      expect(String(motivo).length, f).toBeGreaterThan(20)
      expect(fs.existsSync(path.join(RAIZ, f)), f).toBe(true)
    }
  })

  it('la sección `piezas` de kit-pendientes.json está a 0', () => {
    const json = JSON.parse(fs.readFileSync(path.join(RAIZ, 'kit-pendientes.json'), 'utf8'))
    for (const c of COMPROBACIONES_PIEZAS) expect(json.piezas?.[c] ?? {}, c).toEqual({})
  })
})
