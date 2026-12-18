/**
 * Instrucciones del asistente, por versiones (PENDIENTE 88: había API y no pantalla). Cada cambio del texto es una
 * versión nueva; se vuelve a una anterior activándola. Sin ninguna activa, el asistente usa las de serie.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Plus, Trash2 } from 'lucide-react'
import { Button, Checkbox, EmptyState, IconButton, Input, Spinner, StatusBadge, Table, Textarea } from '../ui'
import MarcoDeFicha from '../fichas/MarcoDeFicha'
import { useConfirm } from '../../context/ConfirmContext'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { governanceApi } from '../../services/api'
import { humanizar } from '../../lib/legible'
import { extractErr, fmtDateTime } from '../../utils/helpers'

/** El único módulo que hoy lee sus instrucciones de aquí. */
const MODULO = 'contecflowassist'
const CLAVE = ['gov-prompts']

interface Abierto { id: string | null; name: string; content: string; version?: number; is_active: boolean }
interface Borrador { id: string | null; name: string; content: string; version?: number; is_active: boolean; original: string; nombreOriginal: string }

export default function InstruccionesDeIa() {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { confirmar } = useConfirm()
  const [b, setB] = useState<Borrador | null>(null)
  const { data: lista, isLoading } = useQuery({ queryKey: CLAVE, queryFn: () => governanceApi.prompts().then(r => r.data) })
  const alFallar = (e: unknown) => toast.error(extractErr(e, t('common.error_update')))
  const refrescar = () => { void qc.invalidateQueries({ queryKey: CLAVE }) }

  const abrir = useMutation({
    mutationFn: (id: string | null) => id
      ? governanceApi.prompt(id).then((r): Abierto => ({ ...r.data, id }))
      : governanceApi.promptDeSerie().then((r): Abierto => ({ id: null, name: '', content: r.data.content, version: undefined, is_active: true })),
    onSuccess: d => setB({ id: d.id, name: d.name, content: d.content, version: d.version, is_active: !!d.is_active, original: d.content, nombreOriginal: d.name }),
    onError: alFallar,
  })
  // El texto nuevo es siempre otra versión; si solo cambia el nombre o si está en uso, se cambia esta.
  const guardar = useMutation({
    mutationFn: async (d: Borrador) => {
      if (d.id && d.content === d.original) await governanceApi.updatePrompt(d.id, { name: d.name.trim(), is_active: d.is_active })
      else await governanceApi.createPrompt({ module: MODULO, name: d.name.trim(), content: d.content, is_active: d.is_active })
    },
    onSuccess: () => { refrescar(); setB(null); toast.success(t('governance.instrucciones_guardadas')) },
    onError: alFallar,
  })
  const borrar = useMutation({
    mutationFn: (id: string) => governanceApi.deletePrompt(id),
    onSuccess: () => { refrescar(); setB(null) },
    onError: alFallar,
  })
  const pedirBorrar = async (d: Borrador) => {
    if (d.id && await confirmar({ title: t('common.delete'), message: t('governance.instrucciones_borrar', { nombre: d.nombreOriginal }), danger: true, confirmLabel: t('common.delete') })) borrar.mutate(d.id)
  }
  const modulo = (m: string) => m === MODULO ? t('governance.nexusassist_label') : humanizar(m)

  if (isLoading) return <Spinner />
  const nueva = <Button icon={<Plus />} loading={abrir.isPending && abrir.variables === null} onClick={() => abrir.mutate(null)}>{t('governance.instrucciones_nueva')}</Button>
  return (
    <div className="u-stack-12">
      <div className="ds-row-between">
        <p className="u-text2-sm">{t('governance.instrucciones_ayuda')}</p>
        {!!lista?.length && nueva}
      </div>
      {!lista?.length ? <EmptyState title={t('governance.instrucciones_de_serie')} action={nueva} /> : (
        <Table
          data={lista}
          onRowClick={p => abrir.mutate(p.id)}
          columns={[
            { key: 'name', label: t('common.name') },
            { key: 'module', label: t('governance.col_module'), render: (_v, p) => modulo(p.module) },
            { key: 'version', label: t('governance.col_version') },
            { key: 'is_active', label: t('common.status'), render: (_v, p) => p.is_active ? <StatusBadge kind="success" caps={false}>{t('governance.en_uso')}</StatusBadge> : '—' },
            { key: 'created_at', label: t('governance.col_date'), render: (_v, p) => fmtDateTime(p.created_at) },
          ]}
        />
      )}
      {b && (
        <MarcoDeFicha titulo={b.id ? t('governance.instrucciones_version', { nombre: b.nombreOriginal, v: b.version }) : t('governance.instrucciones_nueva')}
          onClose={() => setB(null)} avisarSinGuardar={b.content !== b.original || b.name !== b.nombreOriginal}
          acciones={<>
            <Button loading={guardar.isPending} disabled={!b.name.trim() || !b.content.trim()} onClick={() => guardar.mutate(b)}>
              {b.id && b.content !== b.original ? t('governance.guardar_como_version') : t('common.save')}
            </Button>
            {b.id && <IconButton variante="caja" tono="peligro" ariaLabel={t('common.delete')} disabled={borrar.isPending} onClick={() => { void pedirBorrar(b) }}><Trash2 aria-hidden /></IconButton>}
          </>}>
          <Input label={t('common.name')} value={b.name} maxLength={255} onChange={e => setB({ ...b, name: e.target.value })} />
          <Textarea label={t('governance.instrucciones_texto')} hint={t('governance.instrucciones_marcador', { marcador: '{context}' })} rows={18} value={b.content} onChange={e => setB({ ...b, content: e.target.value })} />
          <Checkbox checked={b.is_active} onChange={v => setB({ ...b, is_active: v })} label={t('governance.instrucciones_usar')} />
        </MarcoDeFicha>
      )}
    </div>
  )
}
