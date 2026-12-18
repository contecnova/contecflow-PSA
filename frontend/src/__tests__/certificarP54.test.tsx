// PENDIENTE 54: pantallas de «Certificar contecflow» (elevación temporal, cifrado en reposo, clasificación) con el kit.
import { vi, describe, it, expect, beforeEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { ReactNode } from 'react'

const { pam, cifrado, clasif, cierre, zonas, permisos } = vi.hoisted(() => ({
  pam: { estado: vi.fn(), pedir: vi.fn(), aprobar: vi.fn(), rechazar: vi.fn(), terminar: vi.fn() },
  cifrado: { estado: vi.fn(), crear: vi.fn(), comprobar: vi.fn(), recifrar: vi.fn(), informe: vi.fn() },
  clasif: { niveles: vi.fn(), admin: vi.fn(), guardar: vi.fn(), borrar: vi.fn(), asignar: vi.fn() },
  cierre: { estado: vi.fn(), cerrar: vi.fn(), pedirReapertura: vi.fn(), aprobar: vi.fn(), rechazar: vi.fn() },
  zonas: { estado: vi.fn(), guardarZona: vi.fn(), borrarZona: vi.fn(), guardarConducto: vi.fn(), borrarConducto: vi.fn(), asignarCi: vi.fn() },
  permisos: { caps: new Set<string>(['pam.pedir']) },
}))

vi.mock('../services/api/certificar', () => ({ pamApi: pam, cifradoApi: cifrado, clasificacionApi: clasif, cierreApi: cierre, zonasApi: zonas }))
vi.mock('../services/api', () => ({ cmdbApi: { sdList: vi.fn(async () => ({ data: [{ id: 'ci1', code: 'CI-PLC-1', name: 'PLC' }] })) } }))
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
import CierreDePeriodosSection from '../pages/settings-sections/CierreDePeriodosSection'
import { ZonasYConductosTab } from '../components/cmdb/ZonasYConductos'

const envolver = (n: ReactNode) => render(<QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>{n}</QueryClientProvider>)

const ELEVACION = { codigo: 'ELV-0001', solicitante: 'Ana Pérez', es_mia: false, capacidades: ['cifrado.administrar'], capacidades_nombres: ['Administrar el cifrado'], motivo: 'Incidencia',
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
    // PENDIENTE 84: el permiso se lee por su nombre en el idioma de la pantalla (`permiso.*`), no por el texto del servidor.
    fireEvent.click(screen.getByLabelText(/cmdb/i))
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
  it('el catálogo crea un nivel propio con su base y la clave sale del nombre (PENDIENTE 84)', async () => {
    clasif.admin.mockResolvedValue({ niveles: NIVELES, bases: ['publico', 'interno', 'confidencial', 'restringido'], colores: ['info', 'danger'], max_exportacion: 'confidencial' })
    clasif.guardar.mockResolvedValue(NIVELES[1])
    envolver(<ClasificacionSection />)
    expect(await screen.findByText('Prototipo TISAX')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'clasificacion.nuevo' }))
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

describe('Cierre de periodos', () => {
  it('cierra un mes y el aprobador decide la reapertura de otra persona', async () => {
    cierre.estado.mockResolvedValue({ ambitos: ['imputaciones', 'gastos', 'facturas', 'ingresos'], puede_aprobar: true,
      periodos: [{ ambito: 'gastos', periodo: '2026-11', cerrado_por: 'Ana Pérez', cerrado_el: '2026-12-01T08:00:00Z', notas: null }],
      reaperturas: [{ codigo: 'RPE-0001', ambito: 'gastos', periodo: '2026-11', motivo: 'Gasto mal imputado', estado: 'pendiente',
        pedida_por: 'Luis Gil', pedida_el: '2026-12-02T08:00:00Z', es_mia: false, decidida_por: null, decidida_el: null, comentario: null }] })
    cierre.cerrar.mockResolvedValue({})
    cierre.aprobar.mockResolvedValue({})
    envolver(<CierreDePeriodosSection />)
    expect(await screen.findByText('RPE-0001')).toBeTruthy()
    fireEvent.click(screen.getByRole('button', { name: 'cierre.cerrar' }))
    await waitFor(() => expect(cierre.cerrar).toHaveBeenCalled())
    fireEvent.click(screen.getByRole('button', { name: 'cierre.aprobar' }))
    await waitFor(() => expect(cierre.aprobar).toHaveBeenCalledWith('RPE-0001', 'ok'))
  })
})

describe('Zonas y conductos', () => {
  it('pinta la brecha por requisito y asigna un CI por su código', async () => {
    const sl = (n: number) => ({ iac: n, uc: n, si: n, dc: n, rdf: n, tre: n, ra: n })
    zonas.estado.mockResolvedValue({ requisitos: ['iac', 'uc', 'si', 'dc', 'rdf', 'tre', 'ra'], objetivo_por_defecto: 2, cis_sin_zona: 3,
      zonas: [{ code: 'Z-OT', name: 'Planta', descripcion: null, sl_objetivo: sl(3), sl_alcanzado: sl(2), brecha: { ...sl(0), iac: 1 }, cumple: false, cis: 4, responsable: null }],
      conductos: [] })
    zonas.asignarCi.mockResolvedValue({})
    envolver(<ZonasYConductosTab />)
    expect((await screen.findAllByText('Z-OT · Planta')).length).toBeGreaterThan(0)
    expect(screen.getByText(/zonas\.fr_iac −1/)).toBeTruthy()
    // PENDIENTE 88: el elemento se elige de una lista (código · nombre), ya no se teclea.
    fireEvent.change(screen.getByLabelText(/zonas\.ci/), { target: { value: 'PLC' } })
    fireEvent.click(await screen.findByRole('button', { name: /CI-PLC-1/ }))
    fireEvent.click(screen.getByRole('button', { name: 'zonas.asignar' }))
    await waitFor(() => expect(zonas.asignarCi).toHaveBeenCalledWith('CI-PLC-1', null))
  })
})
