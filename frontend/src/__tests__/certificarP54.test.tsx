// PENDIENTE 54: pantallas de «Certificar contecflow» (elevación temporal, cifrado en reposo, clasificación) con el kit.
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { ReactNode } from 'react'

const { pam, cifrado, clasif, permisos } = vi.hoisted(() => ({
  pam: { estado: vi.fn(), pedir: vi.fn(), aprobar: vi.fn(), rechazar: vi.fn(), terminar: vi.fn() },
  cifrado: { estado: vi.fn(), crear: vi.fn(), comprobar: vi.fn(), recifrar: vi.fn(), informe: vi.fn() },
  clasif: { niveles: vi.fn(), admin: vi.fn(), guardar: vi.fn(), borrar: vi.fn(), asignar: vi.fn() },
  permisos: { caps: new Set<string>(['pam.pedir']) },
}))

vi.mock('../services/api/certificar', () => ({ pamApi: pam, cifradoApi: cifrado, clasificacionApi: clasif }))
vi.mock('../context/ToastContext', () => ({ useToast: () => ({ success: vi.fn(), error: vi.fn() }) }))
vi.mock('../context/ConfirmContext', () => ({ pedirTexto: vi.fn(async () => 'ok'), confirmar: vi.fn(async () => true) }))
vi.mock('../context/AuthContext', () => ({ useAuth: () => ({ user: { role: 'admin' }, puede: (c: string) => permisos.caps.has(c) }) }))
vi.mock('../i18n/AppLangContext', () => {
  const t = (k: string, p?: Record<string, unknown>) => (p ? `${k} ${JSON.stringify(p)}` : k)
  return { useAppLang: () => ({ t, lang: 'es' }), useAppT: () => t }
})

import ElevacionesSection from '../pages/settings-sections/ElevacionesSection'
import CifradoSection from '../pages/settings-sections/CifradoSection'
import ClasificacionSection from '../pages/settings-sections/ClasificacionSection'
import SelectorDeClasificacion from '../components/clasificacion/SelectorDeClasificacion'
import { MarcaDeClasificacion } from '../components/ui'

const envolver = (n: ReactNode) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>{n}</QueryClientProvider>)

const ELEVACION = { codigo: 'ELV-0001', solicitante: 'Ana Pérez', es_mia: false, capacidades: ['cifrado.administrar'], motivo: 'Incidencia',
  minutos: 30, estado: 'pendiente', pedida_el: '2026-12-09T08:00:00Z', solicitud_caduca_el: null, decidida_por: null, decidida_el: null,
  comentario: null, empieza_el: null, caduca_el: null, terminada_por: null, terminada_el: null, motivo_fin: null, usos: 0 }

beforeEach(() => { vi.clearAllMocks(); permisos.caps = new Set(['pam.pedir']) })

describe('Elevación temporal', () => {
  it('pide con capacidades y motivo, y el aprobador aprueba la de otra persona (nunca ids)', async () => {
    pam.estado.mockResolvedValue({ elevaciones: [ELEVACION], puede_aprobar: true, activa: true, minutos_por_defecto: 60,
      minutos_max: 240, motivo_min: 10, solicitud_caduca_horas: 24,
      elevables: [{ capacidad: 'cmdb.ver', descripcion: 'CMDB y panel de agentes' }] })
    pam.pedir.mockResolvedValue({ ...ELEVACION, codigo: 'ELV-0002' })
    pam.aprobar.mockResolvedValue({ ...ELEVACION, estado: 'activa' })
    envolver(<ElevacionesSection />)
    expect(await screen.findByText('ELV-0001')).toBeTruthy()
    expect(screen.getByText('Ana Pérez')).toBeTruthy()
    fireEvent.click(screen.getByLabelText(/cmdb\.ver/))
    fireEvent.change(screen.getByLabelText(/pam\.motivo/), { target: { value: 'Revisar la incidencia mayor' } })
    fireEvent.click(screen.getByRole('button', { name: 'pam.pedir' }))
    await waitFor(() => expect(pam.pedir).toHaveBeenCalledWith(['cmdb.ver'], 'Revisar la incidencia mayor', 60))
    fireEvent.click(screen.getByRole('button', { name: 'pam.aprobar' }))
    await waitFor(() => expect(pam.aprobar).toHaveBeenCalledWith('ELV-0001', 'ok'))
  })
})

describe('Cifrado en reposo', () => {
  it('lista las versiones sin la clave y genera el informe firmado', async () => {
    cifrado.estado.mockResolvedValue({ proveedores: ['local', 'aws'], local_configurada: true, ficheros_locales: true, s3_cifrado_servidor: null,
      claves: [{ version: 2, proveedor: 'aws', referencia: '…abc123', estado: 'activa', huella: '0011223344556677', creada_el: '2026-12-09T08:00:00Z', retirada_el: null, comprobada_el: null }] })
    cifrado.informe.mockResolvedValue({ format: 'x', generated_at: '2026-12-09T09:00:00Z', version_activa: 2, comprobacion: [], secretos: { sobre: 3 },
      ficheros: { almacen: 'local', comprobados: 4, cifrados: 4 }, base_de_datos: { evidencia_declarada: null }, avisos: ['bd_sin_evidencia'], signature: 's' })
    envolver(<CifradoSection />)
    expect(await screen.findByText('v2')).toBeTruthy()
    expect(screen.getByText('…abc123')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'cifrado.generar' }))
    expect(await screen.findByText(/cifrado\.aviso_bd_sin_evidencia/)).toBeTruthy()
  })
})

describe('Clasificación', () => {
  const NIVELES = [
    { clave: 'interno', nombre: null, descripcion: null, base: 'interno', orden: 10, color: 'info', exportable: true, prototipo: false, activo: true, propio: false, sale_en_exportaciones: true, en_uso: 0 },
    { clave: 'prototipo', nombre: 'Prototipo TISAX', descripcion: null, base: 'restringido', orden: 40, color: 'danger', exportable: false, prototipo: true, activo: true, propio: true, sale_en_exportaciones: false, en_uso: 2 },
  ]
  it('la marca pinta el nombre de la empresa y «Prototipo»', () => {
    envolver(<MarcaDeClasificacion marca={{ clave: 'prototipo', nombre: 'Prototipo TISAX', base: 'restringido', color: 'danger', prototipo: true, efectiva: 'restringido' }} />)
    expect(screen.getByText('Prototipo TISAX')).toBeTruthy()
    expect(screen.getByText('clasificacion.prototipo')).toBeTruthy()
  })
  it('el catálogo crea un nivel propio con su base', async () => {
    clasif.admin.mockResolvedValue({ niveles: NIVELES, bases: ['publico', 'interno', 'confidencial', 'restringido'], colores: ['info', 'danger'], max_exportacion: 'confidencial' })
    clasif.guardar.mockResolvedValue(NIVELES[1])
    envolver(<ClasificacionSection />)
    expect(await screen.findByText('Prototipo TISAX')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'clasificacion.nuevo' }))
    fireEvent.change(screen.getByLabelText(/clasificacion\.clave/), { target: { value: 'secreto' } })
    fireEvent.change(screen.getByLabelText(/clasificacion\.nombre/), { target: { value: 'Secreto' } })
    fireEvent.click(screen.getByRole('button', { name: 'clasificacion.guardar' }))
    await waitFor(() => expect(clasif.guardar).toHaveBeenCalledWith('secreto', expect.objectContaining({ nombre: 'Secreto', base: 'confidencial' })))
  })
  it('sin `clasificacion.asignar` solo se ve la marca; con ella se cambia por código', async () => {
    const marca = { clave: 'interno', nombre: null, base: 'interno', color: 'info', prototipo: false, efectiva: 'interno', propia: false }
    const { unmount } = envolver(<SelectorDeClasificacion tipo="proyecto" codigo="PRJ-001" marca={marca} />)
    expect(screen.queryByRole('combobox')).toBeNull()
    unmount()
    permisos.caps = new Set(['clasificacion.asignar'])
    clasif.niveles.mockResolvedValue(NIVELES)
    clasif.asignar.mockResolvedValue({ ...marca, clave: 'prototipo' })
    envolver(<SelectorDeClasificacion tipo="proyecto" codigo="PRJ-001" marca={marca} />)
    await screen.findByRole('option', { name: 'Prototipo TISAX' })
    fireEvent.change(screen.getByRole('combobox'), { target: { value: 'prototipo' } })
    await waitFor(() => expect(clasif.asignar).toHaveBeenCalledWith('proyecto', 'PRJ-001', 'prototipo'))
  })
})
