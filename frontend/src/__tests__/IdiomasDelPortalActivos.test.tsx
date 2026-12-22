// PENDIENTE 97 (21-12-2026, docs/DECISIONES.md §14): idiomas que ofrece el portal de la empresa.
// Ajustes: casillas de los 8 y el de por defecto solo entre los marcados. Portal: el selector solo enseña los
// activos y un idioma guardado que se desactivó cae al de por defecto.
import { vi, describe, it, expect, beforeEach, afterEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'

const { ajustes } = vi.hoisted(() => ({
  ajustes: { idiomasDelPortal: vi.fn(), guardarIdiomasDelPortal: vi.fn() },
}))

vi.mock('../services/api', () => ({ settingsApi: ajustes }))
vi.mock('../hooks/useTraduccion', () => ({ nombreDeIdioma: (c: string) => `idioma.${c}` }))
vi.mock('../context/ToastContext', () => ({ useToast: () => ({ success: vi.fn(), error: vi.fn() }) }))
vi.mock('../i18n/AppLangContext', () => {
  const t = (k: string) => k
  return { useAppLang: () => ({ t, lang: 'es' }), useAppT: () => t }
})

import IdiomasDelPortalActivos from '../pages/settings-sections/IdiomasDelPortalActivos'
import { idiomaInicialDelPortal, idiomasActivosDelPortal } from '../i18n/portalTranslations'

const OCHO = ['es', 'en', 'fr', 'de', 'it', 'pt', 'pl', 'zh']

const pintar = () => render(
  <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
    <IdiomasDelPortalActivos />
  </QueryClientProvider>,
)

describe('Ajustes › Idiomas del portal', () => {
  beforeEach(() => {
    ajustes.idiomasDelPortal.mockReset().mockResolvedValue({
      data: { idiomas_activos: ['es', 'en', 'fr'], idioma_por_defecto: 'en', idiomas_del_portal: OCHO },
    })
    ajustes.guardarIdiomasDelPortal.mockReset().mockImplementation(async (d: unknown) => ({ data: d }))
  })

  it('pinta los 8 con los activos marcados y el de por defecto', async () => {
    pintar()
    const frances = await screen.findByLabelText('idioma.fr') as HTMLInputElement
    expect(frances.checked).toBe(true)
    expect((screen.getByLabelText('idioma.de') as HTMLInputElement).checked).toBe(false)
    expect(screen.getAllByRole('checkbox')).toHaveLength(8)
    expect((screen.getByLabelText('idiomas_del_portal.por_defecto') as HTMLSelectElement).value).toBe('en')
  })

  it('al quitar el de por defecto pasa al primero activo y guarda los dos juntos', async () => {
    pintar()
    fireEvent.click(await screen.findByLabelText('idioma.en'))
    expect((screen.getByLabelText('idiomas_del_portal.por_defecto') as HTMLSelectElement).value).toBe('es')
    fireEvent.click(screen.getByRole('button', { name: /idiomas_del_portal.guardar/ }))
    await waitFor(() => expect(ajustes.guardarIdiomasDelPortal).toHaveBeenCalledWith(
      { idiomas_activos: ['es', 'fr'], idioma_por_defecto: 'es' }))
  })

  it('sin ningún idioma activo no deja guardar', async () => {
    pintar()
    for (const c of ['es', 'en', 'fr']) fireEvent.click(await screen.findByLabelText(`idioma.${c}`))
    expect(screen.getByText('idiomas_del_portal.al_menos_uno')).toBeTruthy()
    expect((screen.getByRole('button', { name: /idiomas_del_portal.guardar/ }) as HTMLButtonElement).disabled).toBe(true)
  })
})

describe('Portal › solo los idiomas activos', () => {
  afterEach(() => { localStorage.clear() })

  it('el selector solo enseña los activos (sin dato, los 8)', () => {
    expect(idiomasActivosDelPortal({ idiomas_activos: ['fr', 'es'] }).map(l => l.code)).toEqual(['es', 'fr'])
    expect(idiomasActivosDelPortal(null)).toHaveLength(8)
    expect(idiomasActivosDelPortal({ idiomas_activos: [] })).toHaveLength(8)
  })

  it('un idioma guardado que se desactivó cae al de por defecto', () => {
    localStorage.setItem('portal_lang', 'de')
    expect(idiomaInicialDelPortal({ idiomas_activos: ['es', 'fr'], idioma_por_defecto: 'fr' })).toBe('fr')
    expect(idiomaInicialDelPortal({ language: 'pl', idiomas_activos: ['es', 'fr'], idioma_por_defecto: 'es' })).toBe('es')
    expect(idiomaInicialDelPortal({ language: 'fr', idiomas_activos: ['es', 'fr'], idioma_por_defecto: 'es' })).toBe('fr')
  })
})
