/**
 * Pestaña «Agenda» de `/fde` (PENDIENTE 75, docs/FDE.md §1.8): dónde está cada FDE, por persona o por cliente,
 * con la rejilla común persona × día (`RejillaPersonaDia` + `NavegadorDeMes`) y la lista del mes. Alta y edición
 * de estancias; la ficha enseña los gastos de viaje (los que llevan el código de la estancia en su campo «viaje»)
 * y las ausencias aprobadas que pisan la estancia. Registrar una estancia de otra persona es de gestión.
 */
import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { MapPin, Plus, Trash2 } from 'lucide-react'
import {
  BarraDeFiltros, Button, CampoFecha, EmptyState, Input, Modal, NavegadorDeMes, PieDeModal, RejillaPersonaDia, Segmentado, Select, Spinner,
  Tabla, TablaSimple, Textarea, UserSelect, columnasDeDias, rangoDelMes,
} from '../ui'
import type { CeldaDeRejilla, EntradaDeLeyenda, FilaDeRejilla } from '../ui/RejillaPersonaDia'
import { useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { useConfirm } from '../../context/ConfirmContext'
import { fmtDate, fmtSumaPorMoneda } from '../../utils/helpers'
import { CLAVES_FDE, MODALIDADES, fdeApi } from '../../services/api/fde'
import type { Estancia, EstanciaIn, Modalidad } from '../../services/api/fde'
import { EstadoFde, SelectorDeCuenta, useAvisoDeError, useEtiquetaFde, useOpcionesFde } from './comun'

type Vista = 'persona' | 'cliente'

function FichaDeEstancia({ estancia, inicial, onClose }: { estancia: Estancia | null; inicial: Partial<EstanciaIn>; onClose: () => void }) {
  const t = useAppT()
  const op = useOpcionesFde()
  const toast = useToast()
  const aviso = useAvisoDeError()
  const { confirmar } = useConfirm()
  const qc = useQueryClient()
  const gestiona = useAuth().puede('fde.gestionar')
  const ficha = useQuery({ queryKey: CLAVES_FDE.estancia(estancia?.codigo ?? ''), queryFn: () => fdeApi.estancia(estancia?.codigo ?? ''), enabled: !!estancia })
  const [f, setF] = useState({
    user_id: estancia?.user_id ?? inicial.user_id ?? '', client_id: estancia?.client_id ?? inicial.client_id ?? '',
    desde: estancia?.desde ?? inicial.desde ?? '', hasta: estancia?.hasta ?? inicial.hasta ?? inicial.desde ?? '',
    modalidad: (estancia?.modalidad ?? 'in_situ') as Modalidad, ubicacion: estancia?.ubicacion ?? '', notas: estancia?.notas ?? '',
  })
  const refrescar = () => { qc.invalidateQueries({ queryKey: ['fde', 'estancias'] }); qc.invalidateQueries({ queryKey: ['cal-estancias'] }) }
  const guardar = useMutation({
    mutationFn: () => {
      const d: EstanciaIn = { client_id: f.client_id, desde: f.desde, hasta: f.hasta, modalidad: f.modalidad, ubicacion: f.ubicacion || null, notas: f.notas || null }
      if (gestiona && f.user_id) d.user_id = f.user_id
      return estancia ? fdeApi.cambiarEstancia(estancia.codigo, d) : fdeApi.crearEstancia(d)
    },
    onSuccess: () => { toast.success(t('fde.guardado')); refrescar(); onClose() },
    onError: aviso,
  })
  const borrar = useMutation({
    mutationFn: () => fdeApi.borrarEstancia(estancia?.codigo ?? ''),
    onSuccess: () => { toast.success(t('fde.estancia_borrada')); refrescar(); onClose() },
    onError: aviso,
  })
  const pedirBorrar = async () => {
    if (await confirmar({ title: t('fde.borrar_estancia'), message: t('fde.borrar_estancia_seguro', { codigo: estancia?.codigo ?? '' }), danger: true })) borrar.mutate()
  }
  const datos = ficha.data
  return (
    <Modal open onClose={onClose} size="lg" title={estancia ? `${estancia.codigo} · ${estancia.cliente ?? ''}` : t('fde.nueva_estancia')} subtitle={estancia?.usuario ?? undefined}>
      <div className="u-stack-16">
        <div className="ui-rejilla-campos">
          {gestiona && <UserSelect label={t('fde.persona')} value={f.user_id} placeholder={t('fde.yo_mismo')} onChange={id => setF(x => ({ ...x, user_id: id }))} />}
          <SelectorDeCuenta required valor={f.client_id} onChange={v => setF(x => ({ ...x, client_id: v }))} />
          <CampoFecha label={t('fde.desde')} required value={f.desde} rango={{ desde: f.desde, hasta: f.hasta }} onChange={v => setF(x => ({ ...x, desde: v, hasta: x.hasta && x.hasta >= v ? x.hasta : v }))} />
          <CampoFecha label={t('fde.hasta')} required value={f.hasta} min={f.desde || undefined} rango={{ desde: f.desde, hasta: f.hasta }} onChange={v => setF(x => ({ ...x, hasta: v }))} />
          <Select label={t('fde.modalidad')} placeholder={false} value={f.modalidad} options={op('modalidad', MODALIDADES)} onChange={ev => setF(x => ({ ...x, modalidad: ev.target.value as Modalidad }))} />
          <Input label={t('fde.ubicacion')} maxLength={255} value={f.ubicacion} onChange={ev => setF(x => ({ ...x, ubicacion: ev.target.value }))} />
          <Textarea className="ui-rejilla-campos__ancho" label={t('fde.notas')} rows={2} maxLength={4000} value={f.notas} onChange={ev => setF(x => ({ ...x, notas: ev.target.value }))} />
        </div>
        <p className="u-hint">{estancia ? t('fde.gastos_viaje_ayuda', { codigo: estancia.codigo }) : t('fde.gastos_viaje_ayuda_nueva')}</p>
        {estancia && (ficha.isLoading ? <Spinner /> : datos && (
          <>
            <section className="u-stack-8" aria-label={t('fde.gastos')}>
              <h3 className="ds-eyebrow">{t('fde.gastos')}</h3>
              {datos.gastos.length === 0 ? <EmptyState compacto title={t('fde.sin_gastos')} /> : (
                <TablaSimple>
                  <caption className="u-sr-only">{t('fde.gastos')}</caption>
                  <thead><tr><th scope="col">{t('fde.gasto')}</th><th scope="col">{t('fde.fecha')}</th><th scope="col">{t('fde.importe')}</th><th scope="col">{t('fde.estado')}</th><th scope="col">{t('fde.por_viaje')}</th></tr></thead>
                  <tbody>
                    {datos.gastos.map(g => (
                      <tr key={g.codigo}>
                        <td>{g.codigo}{g.descripcion ? ` · ${g.descripcion}` : ''}</td><td>{fmtDate(g.fecha)}</td>
                        <td>{fmtSumaPorMoneda([g], x => x.importe, x => x.moneda) || '—'}</td>
                        <td>{t(`estado.${g.estado}`, g.estado)}</td><td>{g.por_viaje ? t('common.yes') : t('common.no')}</td>
                      </tr>
                    ))}
                  </tbody>
                </TablaSimple>
              )}
              {datos.gastos.length > 0 && <p className="u-text2-sm">{t('fde.total_gastos', { total: fmtSumaPorMoneda(datos.gastos, g => g.importe, g => g.moneda) })}</p>}
            </section>
            <section className="u-stack-8" aria-label={t('fde.ausencias')}>
              <h3 className="ds-eyebrow">{t('fde.ausencias')}</h3>
              {datos.ausencias.length === 0 ? <EmptyState compacto title={t('fde.sin_ausencias')} /> : (
                <ul className="fde-lista">
                  {datos.ausencias.map((a, i) => <li key={`${a.desde}-${i}`}>{fmtDate(a.desde)} – {fmtDate(a.hasta)} · {t(`estado.${a.estado}`, a.estado)}</li>)}
                </ul>
              )}
            </section>
          </>
        ))}
        <PieDeModal>
          {estancia && <Button variant="danger" icon={<Trash2 />} loading={borrar.isPending} onClick={() => { void pedirBorrar() }}>{t('fde.borrar')}</Button>}
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={guardar.isPending} disabled={!f.client_id || !f.desde || !f.hasta} onClick={() => guardar.mutate()}>{t('fde.guardar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

export default function AgendaFde() {
  const t = useAppT()
  const e = useEtiquetaFde()
  const gestiona = useAuth().puede('fde.gestionar')
  const [mes, setMes] = useState(() => { const h = new Date(); return new Date(h.getFullYear(), h.getMonth(), 1) })
  const [vista, setVista] = useState<Vista>('persona')
  const [cliente, setCliente] = useState('')
  const [persona, setPersona] = useState('')
  const [abierta, setAbierta] = useState<Estancia | null>(null)
  const [nueva, setNueva] = useState<Partial<EstanciaIn> | null>(null)
  const rango = rangoDelMes(mes)
  const filtro = { ...rango, client_id: cliente || undefined, user_id: persona || undefined }
  const { data: filas = [], isLoading } = useQuery({ queryKey: CLAVES_FDE.estancias(filtro), queryFn: () => fdeApi.estancias(filtro) })
  const columnas = useMemo(() => columnasDeDias(rango.desde, rango.hasta), [rango.desde, rango.hasta])
  const lineas = useMemo<FilaDeRejilla[]>(() => {
    const mapa = new Map<string, string>()
    for (const x of filas) {
      if (vista === 'persona') mapa.set(x.user_id, x.usuario ?? t('fde.persona'))
      else mapa.set(x.client_id, x.cliente ?? t('fde.cuenta'))
    }
    return [...mapa.entries()].map(([id, nombre]) => ({ id, nombre, sinAvatar: vista === 'cliente' })).sort((a, b) => a.nombre.localeCompare(b.nombre))
  }, [filas, vista, t])
  const enDia = (fila: FilaDeRejilla, dia: string) => filas.find(x => (vista === 'persona' ? x.user_id : x.client_id) === fila.id && x.desde <= dia && x.hasta >= dia)
  const celda = (fila: FilaDeRejilla, col: { clave: string }): CeldaDeRejilla | null => {
    const x = enDia(fila, col.clave)
    if (!x) return null
    const otro = vista === 'persona' ? x.cliente : x.usuario
    return { estado: x.modalidad, detalle: `${otro ?? ''} · ${e('modalidad', x.modalidad)}${x.ubicacion ? ` · ${x.ubicacion}` : ''}` }
  }
  const leyenda: EntradaDeLeyenda[] = [
    { clave: 'in_situ', etiqueta: e('modalidad', 'in_situ'), tono: 'accent' },
    { clave: 'remoto', etiqueta: e('modalidad', 'remoto'), tono: 'purple' },
  ]
  return (
    <div className="u-stack-16">
      <BarraDeFiltros acciones={<Button icon={<Plus />} onClick={() => setNueva({})}>{t('fde.nueva_estancia')}</Button>}>
        <NavegadorDeMes mes={mes} onCambiar={setMes} />
        <Segmentado aria-label={t('fde.vista')} valor={vista} onChange={v => setVista(v as Vista)}
          opciones={[{ valor: 'persona', etiqueta: t('fde.por_persona') }, { valor: 'cliente', etiqueta: t('fde.por_cliente') }]} />
        <SelectorDeCuenta suelto todas valor={cliente} onChange={setCliente} />
        {gestiona && <UserSelect ariaLabel={t('fde.persona')} value={persona} placeholder={t('fde.todas_las_personas')} onChange={id => setPersona(id)} />}
      </BarraDeFiltros>
      {isLoading ? <Spinner /> : (
        <>
          {lineas.length > 0 && (
            <RejillaPersonaDia titulo={t('fde.agenda_del_mes')} cabeceraFilas={vista === 'persona' ? t('fde.persona') : t('fde.cuenta')}
              filas={lineas} columnas={columnas} celda={celda} leyenda={leyenda}
              onCelda={(fila, col) => {
                const x = enDia(fila, col.clave)
                if (x) setAbierta(x)
                else setNueva(vista === 'persona' ? { user_id: gestiona ? fila.id : undefined, desde: col.clave } : { client_id: fila.id, desde: col.clave })
              }} />
          )}
          <Tabla<Estancia> etiqueta={t('fde.estancias')} filas={filas} claveDeFila={x => x.codigo} ordenable onFila={setAbierta}
            vacio={{ icono: <MapPin />, titulo: t('fde.sin_estancias') }}
            columnas={[
              { key: 'codigo', label: t('fde.estancia'), cabeceraDeFila: true },
              { key: 'usuario', label: t('fde.persona'), render: (_, x) => x.usuario ?? '—' },
              { key: 'cliente', label: t('fde.cuenta'), render: (_, x) => x.cliente ?? '—' },
              { key: 'desde', label: t('fde.fechas'), render: (_, x) => `${fmtDate(x.desde)} – ${fmtDate(x.hasta)}`, valorOrden: x => x.desde },
              { key: 'modalidad', label: t('fde.modalidad'), render: (_, x) => <EstadoFde catalogo="modalidad" valor={x.modalidad} /> },
              { key: 'ubicacion', label: t('fde.ubicacion'), render: (_, x) => x.ubicacion ?? '—' },
            ]} />
        </>
      )}
      {abierta && <FichaDeEstancia key={abierta.codigo} estancia={abierta} inicial={{}} onClose={() => setAbierta(null)} />}
      {nueva && <FichaDeEstancia estancia={null} inicial={nueva} onClose={() => setNueva(null)} />}
    </div>
  )
}
