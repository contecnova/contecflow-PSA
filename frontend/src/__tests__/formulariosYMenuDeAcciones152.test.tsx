/**
 * PENDIENTE 152 (22-12-2026): placeholders que no repiten la etiqueta (gastos), «Eliminar» de una persona en el menú
 * de más acciones (kit `MenuDeAcciones`) y «Primeros pasos» del portal debajo de la cabecera del inicio.
 */
import fs from 'node:fs'
import path from 'node:path'
import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it, vi } from 'vitest'
import { MenuDeAcciones } from '../components/ui'

const leer = (rel: string) => fs.readFileSync(path.resolve(__dirname, '..', rel), 'utf8')

describe('MenuDeAcciones del kit (152)', () => {
  it('abre la lista, ejecuta la opción y se cierra; Esc también cierra', () => {
    const borrar = vi.fn()
    render(<MenuDeAcciones etiqueta="Más acciones de «Ana»" icono={<span>…</span>} variante="caja"
      opciones={[{ id: 'eliminar', label: 'Eliminar', peligro: true, onSelect: borrar }]} />)
    const boton = screen.getByRole('button', { name: 'Más acciones de «Ana»' })
    expect(boton).toHaveAttribute('aria-haspopup', 'menu')
    fireEvent.click(boton)
    const opcion = screen.getByRole('menuitem', { name: 'Eliminar' })
    expect(opcion.className).toContain('ui-menu__item--peligro')
    fireEvent.click(opcion)
    expect(borrar).toHaveBeenCalledTimes(1)
    expect(screen.queryByRole('menu')).toBeNull()
    fireEvent.click(boton)
    expect(screen.getByRole('menu')).toBeInTheDocument()
    fireEvent.keyDown(document, { key: 'Escape' })
    expect(screen.queryByRole('menu')).toBeNull()
  })
})

describe('pantallas tocadas (152)', () => {
  it('el formulario de gastos no repite la etiqueta en el placeholder y la ayuda de km va como ayuda del campo', () => {
    const gastos = leer('pages/ExpensesPage.tsx')
    expect(gastos).not.toMatch(/placeholder=\{t\('expenses\.notas_adicionales'\)\}/)
    expect(gastos).not.toMatch(/placeholder=\{form\.km \?/)
    expect(gastos).toMatch(/hint=\{t\('gas\.km_ayuda'\)\}/)
  })

  it('«Eliminar» de una persona va al menú de más acciones, no como botón rojo en la fila', () => {
    const usuarios = leer('pages/settings-sections/SeccionUsuariosYRoles.tsx')
    expect(usuarios).not.toMatch(/<Button variant="danger"[^>]*deletePermanent/)
    expect(usuarios).toMatch(/<MenuDeAcciones[\s\S]{0,600}deletePermanent/)
  })

  it('la guía de primeros pasos del portal va debajo de la cabecera del inicio', () => {
    const portal = leer('pages/PortalClientePage.tsx')
    expect(portal).toMatch(/<PortalDashboard[^>]*bajoLaCabecera=\{<PortalInicioGuiado/)
    expect(portal).not.toMatch(/section === 'dashboard'\s+&& <PortalInicioGuiado/)
  })
})
