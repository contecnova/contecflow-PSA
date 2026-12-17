/**
 * CMDB → Zonas y conductos (PENDIENTE 54, docs/CMDB_ZONAS_Y_CONDUCTOS.md; IEC 62443-3-2).
 *
 * Zonas con su nivel de seguridad objetivo (SL-T) y alcanzado (SL-A) por requisito fundamental (FR1…FR7) y la brecha;
 * conductos entre zonas con protocolos y cifrado; asignación de un CI a su zona por código. Capacidad `cmdb.zonas`.
 * Zonas, conductos y CI por código y nombre: nunca ids.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus } from 'lucide-react'
import {
  Aviso, Button, Checkbox, EmptyState, Input, Pulsable, Section, Select, Spinner, StatusBadge, Tabla, Textarea, type ColumnaTabla,
} from '../ui'
import { FichaLateral } from '../ui/FichaLateral'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import SelectorDeCi, { type CiElegible } from './SelectorDeCi'
import { confirmar } from '../../context/ConfirmContext'
import { useToast } from '../../context/ToastContext'
import { useAppLang } from '../../i18n/AppLangContext'
import { extractErr } from '../../utils/helpers'
import {
  zonasApi, type ConductoDeSeguridad, type ConductoIn, type NivelesSL, type ZonaDeSeguridad,
} from '../../services/api/certificar'

const CLAVE = ['cmdb-zonas']
type Edicion = { tipo: 'zona' | 'conducto'; nuevo: boolean; code: string; datos: ConductoIn }

function Niveles({ requisitos, valor, onChange, etiqueta }: {
  requisitos: string[]; valor: NivelesSL; onChange: (v: NivelesSL) => void; etiqueta: string
}) {
  const { t } = useAppLang()
  return (
    <div className="u-stack-6">
      <span className="u-text2-sm">{etiqueta}</span>
      <div className="u-row-6">
        {requisitos.map(fr => (
          <Input key={fr} label={t(`zonas.fr_${fr}`)} type="number" min={0} max={4} value={valor[fr] ?? 0}
            onChange={e => onChange({ ...valor, [fr]: Math.max(0, Math.min(4, Number(e.target.value) || 0)) })} />
        ))}
      </div>
    </div>
  )
}

/** Qué elementos hay en una zona, cada uno con su ficha. */
function CisDeLaZona({ zona, onClose }: { zona: ZonaDeSeguridad; onClose: () => void }) {
  const { t } = useAppLang()
  const consulta = useQuery({ queryKey: [...CLAVE, 'cis', zona.code], queryFn: () => zonasApi.cisDeLaZona(zona.code) })
  return (
    <FichaLateral titulo={`${zona.code} · ${zona.name}`} cerrar={t('common.close')} tituloDeError={t('zonas.err')} onClose={onClose} consulta={consulta}>
      {cis => (
        <ul className="sdm-list">
          {cis.map(c => <li key={c.id} className="sdm-list__item"><EnlaceAFicha tipo="ci" id={c.id} codigo={c.code} nombre={c.name} /></li>)}
        </ul>
      )}
    </FichaLateral>
  )
}

export function ZonasYConductosTab() {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const q = useQuery({ queryKey: CLAVE, queryFn: () => zonasApi.estado() })
  const [edicion, setEdicion] = useState<Edicion | null>(null)
  const [zonaAbierta, setZonaAbierta] = useState<ZonaDeSeguridad | null>(null)
  const [ci, setCi] = useState<CiElegible | null>(null)
  const [zonaDelCi, setZonaDelCi] = useState('')
  const recargar = () => qc.invalidateQueries({ queryKey: CLAVE })
  const err = (e: unknown) => toast.error(extractErr(e, t('zonas.err')))
  const guardar = useMutation({
    mutationFn: (e: Edicion) => e.tipo === 'zona' ? zonasApi.guardarZona(e.code, e.datos) : zonasApi.guardarConducto(e.code, e.datos),
    onSuccess: () => { toast.success(t('zonas.guardado')); setEdicion(null); recargar() }, onError: err,
  })
  const asignar = useMutation({
    mutationFn: () => zonasApi.asignarCi(ci?.code ?? '', zonaDelCi || null),
    onSuccess: () => { toast.success(t('zonas.guardado')); setCi(null); recargar() }, onError: err,
  })

  if (q.isLoading) return <Spinner label={t('zonas.cargando')} />
  const d = q.data
  if (!d) return <Aviso tono="peligro">{extractErr(q.error, t('zonas.err'))}</Aviso>
  const vacio = (v: number) => Object.fromEntries(d.requisitos.map(fr => [fr, v]))
  const brecha = (b: NivelesSL) => d.requisitos.filter(fr => b[fr] > 0).map(fr => `${t(`zonas.fr_${fr}`)} −${b[fr]}`).join(', ')
  const nuevaZona = () => setEdicion({ tipo: 'zona', nuevo: true, code: '', datos: { name: '', origen: '', destino: '',
    sl_objetivo: vacio(d.objetivo_por_defecto), sl_alcanzado: vacio(0) } })
  const nuevoConducto = () => setEdicion({ tipo: 'conducto', nuevo: true, code: '', datos: { name: '', origen: d.zonas[0]?.code ?? '',
    destino: d.zonas[1]?.code ?? '', protocolos: '', cifrado: false, sl_objetivo: vacio(d.objetivo_por_defecto), sl_alcanzado: vacio(0) } })
  const borrar = async (tipo: 'zona' | 'conducto', code: string) => {
    if (!await confirmar({ title: t(`zonas.borrar_${tipo}`, { codigo: code }), message: t(`zonas.borrar_${tipo}_d`),
      confirmLabel: t('zonas.borrar'), danger: true })) return
    try { await (tipo === 'zona' ? zonasApi.borrarZona(code) : zonasApi.borrarConducto(code)); recargar() } catch (e) { err(e) }
  }
  const estado = (cumple: boolean, b: NivelesSL) => cumple
    ? <StatusBadge kind="success">{t('zonas.cumple')}</StatusBadge>
    : <span><StatusBadge kind="warning">{t('zonas.brecha')}</StatusBadge><br /><span className="u-text2-sm">{brecha(b)}</span></span>

  const colZonas: ColumnaTabla<ZonaDeSeguridad>[] = [
    { key: 'code', label: t('zonas.col_zona'), render: (_: never, z) => `${z.code} · ${z.name}` },
    { key: 'cis', label: t('zonas.col_cis'), render: (_: never, z) => z.cis === 0 ? '0' : (
      <Pulsable className="ficha-enlace" aria-label={t('cmdb88.cis_de_zona', { n: z.cis, zona: z.name })} onClick={() => setZonaAbierta(z)}>{z.cis}</Pulsable>) },
    { key: 'sl', label: t('zonas.col_sl'), render: (_: never, z) => estado(z.cumple, z.brecha) },
    { key: 'acciones', label: t('zonas.col_acciones'), render: (_: never, z) => (
      <div className="u-row-6">
        <Button size="sm" variant="secondary" onClick={() => setEdicion({ tipo: 'zona', nuevo: false, code: z.code,
          datos: { name: z.name, descripcion: z.descripcion, origen: '', destino: '', sl_objetivo: z.sl_objetivo, sl_alcanzado: z.sl_alcanzado } })}>{t('zonas.editar')}</Button>
        <Button size="sm" variant="ghost" onClick={() => { void borrar('zona', z.code) }}>{t('zonas.borrar')}</Button>
      </div>) },
  ]
  const colConductos: ColumnaTabla<ConductoDeSeguridad>[] = [
    { key: 'code', label: t('zonas.col_conducto'), render: (_: never, c) => `${c.code} · ${c.name}` },
    { key: 'zonas', label: t('zonas.col_entre'), render: (_: never, c) => `${c.origen} · ${c.origen_nombre} ⇄ ${c.destino} · ${c.destino_nombre}` },
    { key: 'protocolos', label: t('zonas.col_protocolos'), render: (_: never, c) => (
      <span>{c.protocolos ?? '—'} {c.cifrado && <StatusBadge kind="info">{t('zonas.cifrado')}</StatusBadge>}</span>) },
    { key: 'sl', label: t('zonas.col_sl'), render: (_: never, c) => estado(c.cumple, c.brecha) },
    { key: 'acciones', label: t('zonas.col_acciones'), render: (_: never, c) => (
      <div className="u-row-6">
        <Button size="sm" variant="secondary" onClick={() => setEdicion({ tipo: 'conducto', nuevo: false, code: c.code,
          datos: { name: c.name, descripcion: c.descripcion, origen: c.origen, destino: c.destino, protocolos: c.protocolos,
            cifrado: c.cifrado, sl_objetivo: c.sl_objetivo, sl_alcanzado: c.sl_alcanzado } })}>{t('zonas.editar')}</Button>
        <Button size="sm" variant="ghost" onClick={() => { void borrar('conducto', c.code) }}>{t('zonas.borrar')}</Button>
      </div>) },
  ]
  const opcionesDeZona = d.zonas.map(z => ({ value: z.code, label: `${z.code} · ${z.name}` }))

  return (
    <div className="u-stack-16">
      <Aviso tono="info">{t('zonas.explicacion', { n: d.cis_sin_zona })}</Aviso>
      <Section title={t('zonas.zonas')} actions={<Button size="sm" icon={<Plus />} onClick={nuevaZona}>{t('zonas.nueva_zona')}</Button>}>
        {d.zonas.length === 0 ? <EmptyState compacto title={t('zonas.sin_zonas')} />
          : <Tabla etiqueta={t('zonas.zonas')} columnas={colZonas} filas={d.zonas} />}
      </Section>
      <Section title={t('zonas.conductos')}
        actions={<Button size="sm" icon={<Plus />} disabled={d.zonas.length < 2} onClick={nuevoConducto}>{t('zonas.nuevo_conducto')}</Button>}>
        {d.conductos.length === 0 ? <EmptyState compacto title={t('zonas.sin_conductos')} />
          : <Tabla etiqueta={t('zonas.conductos')} columnas={colConductos} filas={d.conductos} />}
      </Section>
      {edicion && (
        <Section title={t(edicion.tipo === 'zona' ? 'zonas.zona_form' : 'zonas.conducto_form', { codigo: edicion.code || '—' })}>
          <div className="u-stack-10">
            {edicion.nuevo && <Input label={t('zonas.codigo')} required value={edicion.code}
              onChange={e => setEdicion({ ...edicion, code: e.target.value })} />}
            <Input label={t('zonas.nombre')} required value={edicion.datos.name}
              onChange={e => setEdicion({ ...edicion, datos: { ...edicion.datos, name: e.target.value } })} />
            <Textarea label={t('zonas.descripcion')} value={edicion.datos.descripcion ?? ''}
              onChange={e => setEdicion({ ...edicion, datos: { ...edicion.datos, descripcion: e.target.value } })} />
            {edicion.tipo === 'conducto' && <>
              <div className="u-row-10">
                <Select label={t('zonas.origen')} value={edicion.datos.origen} options={opcionesDeZona}
                  onChange={e => setEdicion({ ...edicion, datos: { ...edicion.datos, origen: e.target.value } })} />
                <Select label={t('zonas.destino')} value={edicion.datos.destino} options={opcionesDeZona}
                  onChange={e => setEdicion({ ...edicion, datos: { ...edicion.datos, destino: e.target.value } })} />
              </div>
              <Input label={t('zonas.col_protocolos')} value={edicion.datos.protocolos ?? ''} hint={t('zonas.protocolos_d')}
                onChange={e => setEdicion({ ...edicion, datos: { ...edicion.datos, protocolos: e.target.value } })} />
              <Checkbox label={t('zonas.cifrado')} checked={!!edicion.datos.cifrado}
                onChange={m => setEdicion({ ...edicion, datos: { ...edicion.datos, cifrado: m } })} />
            </>}
            <Niveles requisitos={d.requisitos} etiqueta={t('zonas.sl_objetivo')} valor={edicion.datos.sl_objetivo ?? {}}
              onChange={v => setEdicion({ ...edicion, datos: { ...edicion.datos, sl_objetivo: v } })} />
            <Niveles requisitos={d.requisitos} etiqueta={t('zonas.sl_alcanzado')} valor={edicion.datos.sl_alcanzado ?? {}}
              onChange={v => setEdicion({ ...edicion, datos: { ...edicion.datos, sl_alcanzado: v } })} />
            <div className="u-row-6">
              <Button loading={guardar.isPending} disabled={!edicion.code || !edicion.datos.name} onClick={() => guardar.mutate(edicion)}>{t('zonas.guardar')}</Button>
              <Button variant="ghost" onClick={() => setEdicion(null)}>{t('zonas.cancelar')}</Button>
            </div>
          </div>
        </Section>
      )}
      {zonaAbierta && <CisDeLaZona zona={zonaAbierta} onClose={() => setZonaAbierta(null)} />}
      <Section title={t('zonas.asignar_ci')} subtitle={t('zonas.asignar_ci_d')}>
        <div className="u-row-10">
          <div className="u-flex1-min0"><SelectorDeCi etiqueta={t('zonas.ci')} elegido={ci?.id} onElegir={setCi} /></div>
          <Select label={t('zonas.zona')} value={zonaDelCi} onChange={e => setZonaDelCi(e.target.value)}
            options={[{ value: '', label: t('zonas.sin_zona') }, ...opcionesDeZona]} />
        </div>
        <div><Button loading={asignar.isPending} disabled={!ci?.code} onClick={() => asignar.mutate()}>{t('zonas.asignar')}</Button></div>
      </Section>
    </div>
  )
}
