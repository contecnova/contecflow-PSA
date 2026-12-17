/**
 * Pestaña «Datos del cliente» de `/fde` (PENDIENTE 75, docs/FDE.md §1.7): fuentes de datos del cliente con sus
 * fases EN ORDEN (acceso pedido → concedido → conectada → calidad revisada → mapeo hecho → validada por el
 * cliente) y su avance. Una fase se marca cuando la anterior está hecha (el servidor lo exige:
 * `fde_fase_fuera_de_orden`); la última hecha se puede deshacer. «Validada por» es la firma de un contacto del
 * cliente; «Calidad revisada» lleva su resultado.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Check, Database, Pencil, Plus, Undo2 } from 'lucide-react'
import { AccionesDeFila, BarraDeFiltros, Button, CampoFecha, Card, EmptyState, Input, LoadBar, Modal, PieDeModal, Select, Spinner, Textarea } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { fmtDate, fmtPct } from '../../utils/helpers'
import { CLAVES_FDE, RESULTADOS_DE_CALIDAD, fdeApi } from '../../services/api/fde'
import type { Fase, FaseIn, Fuente } from '../../services/api/fde'
import { EstadoFde, SelectorDeCuenta, useAvisoDeError, useEtiquetaFde, useOpcionesFde } from './comun'
import { useContactosDelCliente } from './ValorFde'

/** Alta de una fuente y, con `fuente`, su edición. */
function FormularioDeFuente({ cuenta, fuente, onClose }: { cuenta: string; fuente?: Fuente; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const aviso = useAvisoDeError()
  const qc = useQueryClient()
  const contactos = useContactosDelCliente(cuenta)
  const despliegues = useQuery({ queryKey: CLAVES_FDE.despliegues(cuenta, false), queryFn: () => fdeApi.despliegues({ client_id: cuenta }) })
  const [f, setF] = useState({ nombre: fuente?.nombre ?? '', responsable_contacto_id: fuente?.responsable_contacto_id ?? '', despliegue: fuente?.despliegue?.codigo ?? '' })
  const guardar = useMutation({
    mutationFn: () => {
      const d = { nombre: f.nombre.trim(), responsable_contacto_id: f.responsable_contacto_id || null, despliegue: f.despliegue || null }
      return fuente ? fdeApi.cambiarFuente(fuente.codigo, d) : fdeApi.crearFuente({ client_id: cuenta, ...d })
    },
    onSuccess: r => { toast.success(fuente ? t('fde.guardado') : t('fde.fuente_creada', { codigo: r.codigo })); qc.invalidateQueries({ queryKey: CLAVES_FDE.incorporacion(cuenta) }); onClose() },
    onError: aviso,
  })
  return (
    <Modal open onClose={onClose} size="md" title={fuente ? `${fuente.codigo} · ${fuente.nombre}` : t('fde.nueva_fuente')} subtitle={fuente ? t('fde.editar_fuente') : t('fde.nueva_fuente_ayuda')}>
      <div className="u-stack-16">
        <div className="ui-rejilla-campos">
          <Input className="ui-rejilla-campos__ancho" label={t('fde.fuente_nombre')} required maxLength={255} value={f.nombre} onChange={ev => setF(x => ({ ...x, nombre: ev.target.value }))} />
          <Select label={t('fde.responsable_cliente')} value={f.responsable_contacto_id} disabled={contactos.isLoading}
            options={(contactos.data ?? []).map(c => ({ value: c.id, label: c.full_name }))} onChange={ev => setF(x => ({ ...x, responsable_contacto_id: ev.target.value }))} />
          <Select label={t('fde.despliegue_opcional')} value={f.despliegue}
            options={(despliegues.data ?? []).map(d => ({ value: d.codigo, label: `${d.codigo} · ${d.nombre}` }))} onChange={ev => setF(x => ({ ...x, despliegue: ev.target.value }))} />
        </div>
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={guardar.isPending} disabled={!f.nombre.trim()} onClick={() => guardar.mutate()}>{t('fde.guardar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function MarcarFase({ fuente, fase, cuenta, onClose }: { fuente: Fuente; fase: Fase; cuenta: string; onClose: () => void }) {
  const t = useAppT()
  const e = useEtiquetaFde()
  const op = useOpcionesFde()
  const toast = useToast()
  const aviso = useAvisoDeError()
  const qc = useQueryClient()
  const contactos = useContactosDelCliente(cuenta)
  const [f, setF] = useState<{ fecha: string; resultado: string; contacto_id: string; notas: string }>({ fecha: '', resultado: 'ok', contacto_id: '', notas: '' })
  const firma = fase === 'validada_por'
  const marcar = useMutation({
    mutationFn: () => {
      const d: FaseIn = { fase, fecha: f.fecha || null, notas: f.notas || null }
      if (fase === 'calidad_revisada') d.resultado = f.resultado as FaseIn['resultado']
      if (firma) d.contacto_id = f.contacto_id
      return fdeApi.marcarFase(fuente.codigo, d)
    },
    onSuccess: () => { toast.success(t('fde.fase_marcada')); qc.invalidateQueries({ queryKey: CLAVES_FDE.incorporacion(cuenta) }); onClose() },
    onError: aviso,
  })
  return (
    <Modal open onClose={onClose} size="md" title={`${fuente.codigo} · ${fuente.nombre}`} subtitle={t('fde.marcar_fase_de', { fase: e('fase', fase) })}>
      <div className="u-stack-16">
        <div className="ui-rejilla-campos">
          <CampoFecha label={t('fde.fecha')} value={f.fecha} onChange={v => setF(x => ({ ...x, fecha: v }))} />
          {fase === 'calidad_revisada' && <Select label={t('fde.resultado_calidad')} placeholder={false} value={f.resultado} options={op('resultado_calidad', RESULTADOS_DE_CALIDAD)} onChange={ev => setF(x => ({ ...x, resultado: ev.target.value }))} />}
          {firma && <Select label={t('fde.firma_contacto')} required value={f.contacto_id} disabled={contactos.isLoading}
            options={(contactos.data ?? []).map(c => ({ value: c.id, label: c.full_name }))} onChange={ev => setF(x => ({ ...x, contacto_id: ev.target.value }))} hint={t('fde.firma_contacto_ayuda')} />}
          <Textarea className="ui-rejilla-campos__ancho" label={t('fde.notas')} rows={3} maxLength={2000} value={f.notas} onChange={ev => setF(x => ({ ...x, notas: ev.target.value }))} />
        </div>
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button loading={marcar.isPending} disabled={firma && !f.contacto_id} onClick={() => marcar.mutate()}>{t('fde.marcar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

function TarjetaDeFuente({ fuente, cuenta, onMarcar, onEditar }: { fuente: Fuente; cuenta: string; onMarcar: (fase: Fase) => void; onEditar: () => void }) {
  const t = useAppT()
  const e = useEtiquetaFde()
  const aviso = useAvisoDeError()
  const qc = useQueryClient()
  const hechas = fuente.fases.filter(f => f.hecha)
  const ultima = hechas.length ? hechas[hechas.length - 1].fase : null
  const deshacer = useMutation({
    mutationFn: (fase: Fase) => fdeApi.marcarFase(fuente.codigo, { fase, deshacer: true }),
    onSuccess: () => qc.invalidateQueries({ queryKey: CLAVES_FDE.incorporacion(cuenta) }),
    onError: aviso,
  })
  return (
    <Card>
      <div className="ds-row-between">
        <span className="u-base-700">{fuente.codigo} · {fuente.nombre}</span>
        <AccionesDeFila><Button variant="ghost" icon={<Pencil />} onClick={onEditar}>{t('common.edit')}</Button></AccionesDeFila>
      </div>
      {(fuente.responsable || fuente.despliegue) && (
        <span className="u-text3-sm">{[fuente.responsable ? t('fde.responsable_es', { nombre: fuente.responsable }) : '', fuente.despliegue ? `${fuente.despliegue.codigo} · ${fuente.despliegue.nombre}` : ''].filter(Boolean).join(' · ')}</span>
      )}
      <LoadBar modo="avance" value={fuente.avance} label={t('fde.avance_de', { pct: fmtPct(fuente.avance) })} />
      <span className="u-text3-sm">{t('fde.avance_de', { pct: fmtPct(fuente.avance) })}</span>
      <ol className="fde-fases">
        {fuente.fases.map(f => (
          <li key={f.fase} className={`fde-fase${f.hecha ? ' fde-fase--hecha' : ''}`}>
            <div className="ds-row-between">
              <span className="u-row-center-6">
                {f.hecha && <Check size={14} aria-hidden />}
                <span>{e('fase', f.fase)}</span>
                <span className="u-sr-only">{f.hecha ? t('fde.hecha') : t('fde.pendiente')}</span>
              </span>
              <AccionesDeFila>
                {f.fase === fuente.siguiente && <Button variant="secondary" onClick={() => onMarcar(f.fase)}>{t('fde.marcar')}</Button>}
                {f.fase === ultima && <Button variant="ghost" icon={<Undo2 />} loading={deshacer.isPending} onClick={() => deshacer.mutate(f.fase)}>{t('fde.deshacer')}</Button>}
              </AccionesDeFila>
            </div>
            {f.hecha && (
              <p className="u-text3-sm">
                {fmtDate(f.fecha)}{f.por ? ` · ${f.por}` : ''}{f.contacto ? ` · ${t('fde.firmada_por', { nombre: f.contacto })}` : ''}
                {f.resultado && <> · <EstadoFde catalogo="resultado_calidad" valor={f.resultado} /></>}
                {f.notas ? ` · ${f.notas}` : ''}
              </p>
            )}
          </li>
        ))}
      </ol>
    </Card>
  )
}

export default function DatosFde({ cuenta, onCuenta }: { cuenta: string; onCuenta: (clientId: string) => void }) {
  const t = useAppT()
  const [nueva, setNueva] = useState(false)
  const [editar, setEditar] = useState<Fuente | null>(null)
  const [marcar, setMarcar] = useState<{ fuente: Fuente; fase: Fase } | null>(null)
  const { data = [], isLoading } = useQuery({ queryKey: CLAVES_FDE.incorporacion(cuenta), queryFn: () => fdeApi.fuentes(cuenta), enabled: !!cuenta })
  return (
    <div className="u-stack-16">
      <BarraDeFiltros acciones={cuenta ? <Button icon={<Plus />} onClick={() => setNueva(true)}>{t('fde.nueva_fuente')}</Button> : undefined}>
        <SelectorDeCuenta suelto valor={cuenta} onChange={onCuenta} />
      </BarraDeFiltros>
      {!cuenta ? <EmptyState icon={<Database />} title={t('fde.elige_cuenta')} description={t('fde.elige_cuenta_datos')} />
        : isLoading ? <Spinner />
        : data.length === 0 ? <EmptyState icon={<Database />} title={t('fde.sin_fuentes')} description={t('fde.sin_fuentes_desc')} />
        : <div className="ds-grid-cards">{data.map(f => <TarjetaDeFuente key={f.codigo} fuente={f} cuenta={cuenta} onMarcar={fase => setMarcar({ fuente: f, fase })} onEditar={() => setEditar(f)} />)}</div>}
      {nueva && <FormularioDeFuente cuenta={cuenta} onClose={() => setNueva(false)} />}
      {editar && <FormularioDeFuente cuenta={cuenta} fuente={editar} onClose={() => setEditar(null)} />}
      {marcar && <MarcarFase fuente={marcar.fuente} fase={marcar.fase} cuenta={cuenta} onClose={() => setMarcar(null)} />}
    </div>
  )
}
