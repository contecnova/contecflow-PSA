// PENDIENTE 79 (caliente y frío): el filtro «Archivado» es una pieza del kit y es el mismo en todas las listas que
// archivan (proyectos, tareas, tickets, avisos). Vigilante: esas pantallas lo usan y mandan `archivo` a la API, y
// ninguna pantalla se hace el suyo con los valores a mano.
import fs from 'node:fs'
import path from 'node:path'
import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { FiltroArchivado, valorDeArchivo, ARCHIVO_POR_DEFECTO } from '../components/ui'

const SRC = path.resolve(__dirname, '..')

/** Pantallas con lista archivable → la llamada que tiene que llevar `archivo`. */
const PANTALLAS: Record<string, RegExp> = {
  // PENDIENTE 138: los filtros van en un objeto (`filtros`, `filtrosDeLista`) que comparten la lista y su resumen.
  'pages/ProjectsPage.tsx': /const filtros = \{[\s\S]*?\barchivo,[\s\S]*?\}[\s\S]*projectsApi\.list\(\{ \.\.\.filtros/,
  'pages/TasksPage.tsx': /const filtrosDeLista = \{[\s\S]*?\barchivo,[\s\S]*?\}[\s\S]*tareas\.list\(\{ \.\.\.filtrosDeLista/,
  'pages/service-desk/QueueAndRoutingSections.tsx': /ticketsApi\.list\(\{[\s\S]*?\barchivo,[\s\S]*?\}\)/,
  'pages/NotificationsPage.tsx': /avisosApi\.listar<[^>]+>\(\{[^}]*\barchivo\b/,
}

function ficheros(dir: string): string[] {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap(e => {
    const ruta = path.join(dir, e.name)
    if (e.isDirectory()) return ['__tests__', 'node_modules'].includes(e.name) ? [] : ficheros(ruta)
    return /\.(tsx?|mjs)$/.test(e.name) ? [ruta] : []
  })
}

describe('FiltroArchivado (kit)', () => {
  it('tres opciones; la elegida va marcada y el cambio se avisa', () => {
    const onChange = vi.fn()
    render(<FiltroArchivado valor="activos" onChange={onChange} />)
    const botones = screen.getAllByRole('button')
    expect(botones).toHaveLength(3)
    expect(botones.map(b => b.getAttribute('aria-pressed'))).toEqual(['true', 'false', 'false'])
    expect(botones.every(b => (b.textContent || '').trim().length > 0)).toBe(true)
    expect(screen.getByRole('group').getAttribute('aria-label')).toBeTruthy()
    fireEvent.click(botones[1])
    expect(onChange).toHaveBeenCalledWith('archivados')
  })

  it('lo que no es un valor conocido vale el de por defecto', () => {
    expect(ARCHIVO_POR_DEFECTO).toBe('activos')
    expect(valorDeArchivo(null)).toBe('activos')
    expect(valorDeArchivo('raro')).toBe('activos')
    expect(valorDeArchivo('todos')).toBe('todos')
    expect(valorDeArchivo('archivados')).toBe('archivados')
  })

  it('textos en es, en y zh', async () => {
    for (const idioma of ['es', 'en', 'zh']) {
      const { default: textos } = await import(`../i18n/langs/${idioma}.mjs`)
      const uikit = (textos as Record<string, Record<string, string>>).uikit
      for (const clave of ['archivo_filtro', 'archivo_activos', 'archivo_archivados', 'archivo_todos']) {
        expect(uikit[clave], `${idioma}: uikit.${clave}`).toBeTruthy()
      }
    }
  })
})

describe('vigilante del filtro «Archivado»', () => {
  it('las listas que archivan usan FiltroArchivado y mandan `archivo`', () => {
    for (const [fichero, llamada] of Object.entries(PANTALLAS)) {
      const codigo = fs.readFileSync(path.join(SRC, fichero), 'utf8')
      expect(codigo, `${fichero}: <FiltroArchivado`).toMatch(/<FiltroArchivado\b/)
      expect(codigo, `${fichero}: la petición no lleva archivo`).toMatch(llamada)
    }
  })

  it('nadie se hace su propio filtro de archivo fuera del kit', () => {
    const malos = ficheros(SRC)
      .filter(f => !f.includes(`${path.sep}components${path.sep}ui${path.sep}`) && !f.includes(`${path.sep}i18n${path.sep}`))
      .filter(f => /['"]archivados['"]/.test(fs.readFileSync(f, 'utf8')))
      .map(f => path.relative(SRC, f))
    // Los tipos de los parámetros de la API (`'activos' | 'archivados' | 'todos'`) no pintan nada.
    const permitidos = ['services/api/projects.ts', 'services/api/tasks.ts', 'pages/tareas/compartido.tsx']
    expect(malos.map(f => f.split(path.sep).join('/')).filter(f => !permitidos.includes(f))).toEqual([])
  })
})
