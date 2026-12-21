/**
 * PENDIENTE 90: editar los campos dinámicos del alta de ticket (`PUT /sd/dynamic-forms`) desde el asistente donde
 * ya se importan y se restauran. Se cambian la etiqueta, si es obligatorio, las opciones de un desplegable, se
 * quita un campo y las dos fuentes de contexto. El identificador y el tipo no se tocan (son lo que guarda cada
 * ticket); la visibilidad y las pistas de enrutado se conservan tal cual. Cada guardado deja una versión que se
 * puede restaurar abajo y una entrada en la auditoría (servidor).
 */
import { useEffect, useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Trash2 } from 'lucide-react'
import { Button, Checkbox, EmptyState, IconButton, Input } from '../../components/ui'
import { sdDynamicFormsApi } from '../../services/api'
import type { SdCampoDinamico, SdReglasDinamicas } from '../../services/api/tipos-sd'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { etiquetaDeCampoDinamico, type TraductorConRespaldo } from './camposDinamicosSd'

export default function EditorDeCamposDinamicos({ reglas }: { reglas: SdReglasDinamicas }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [campos, setCampos] = useState<SdCampoDinamico[]>(reglas.fields)
  const [cmdb, setCmdb] = useState(reglas.cmdb_context_enabled)
  const [cliente, setCliente] = useState(reglas.customer_context_enabled)
  const [motivo, setMotivo] = useState('')
  useEffect(() => { setCampos(reglas.fields); setCmdb(reglas.cmdb_context_enabled); setCliente(reglas.customer_context_enabled) }, [reglas])

  const guardar = useMutation({
    mutationFn: () => sdDynamicFormsApi.save({
      fields: campos, routing_hints: reglas.routing_hints, cmdb_context_enabled: cmdb, customer_context_enabled: cliente,
      reason: motivo.trim() || null,
    }),
    onSuccess: () => {
      void qc.invalidateQueries({ queryKey: ['sd-dynamic-forms'] })
      void qc.invalidateQueries({ queryKey: ['sd-dynamic-forms-history'] })
      setMotivo('')
      toast.success(t('createticket.campos_guardados'))
    },
    onError: e => toast.error(extractErr(e, t('common.error_update'))),
  })

  const cambiar = (i: number, cambios: Partial<SdCampoDinamico>) => setCampos(cs => cs.map((c, j) => (j === i ? { ...c, ...cambios } : c)))
  const cambiado = JSON.stringify([campos, cmdb, cliente]) !== JSON.stringify([reglas.fields, reglas.cmdb_context_enabled, reglas.customer_context_enabled])
  const nombre = (c: SdCampoDinamico) => etiquetaDeCampoDinamico(t as unknown as TraductorConRespaldo, c)

  return (
    <div className="u-stack-10">
      <div className="u-text2-sm">{t('createticket.editar_campos_ayuda')}</div>
      {campos.length === 0 && <EmptyState compacto title={t('createticket.sin_campos')} />}
      {campos.map((c, i) => (
        <div key={c.id} className="u-row-between">
          <div className="u-flex1-min0 ui-rejilla-campos">
            <Input label={t('createticket.etiqueta_campo_n', { n: i + 1 })} value={c.label ?? ''} placeholder={nombre(c)}
              onChange={e => cambiar(i, { label: e.target.value })} />
            {c.type === 'select' && (
              <Input label={t('createticket.opciones_campo')} hint={t('createticket.opciones_campo_ayuda')} value={(c.options ?? []).join(', ')}
                onChange={e => cambiar(i, { options: e.target.value.split(',').map(x => x.trim()).filter(Boolean) })} />
            )}
            <Checkbox label={t('createticket.campo_obligatorio')} checked={!!c.required} onChange={v => cambiar(i, { required: v })} />
          </div>
          <IconButton variante="caja" tono="peligro" ariaLabel={t('createticket.quitar_campo', { nombre: nombre(c) })} title={t('common.delete')}
            onClick={() => setCampos(cs => cs.filter((_, j) => j !== i))}><Trash2 aria-hidden /></IconButton>
        </div>
      ))}
      <Checkbox label={t('createticket.contexto_cmdb')} checked={cmdb} onChange={setCmdb} />
      <Checkbox label={t('createticket.contexto_cliente')} checked={cliente} onChange={setCliente} />
      <Input label={t('createticket.motivo_cambio')} value={motivo} onChange={e => setMotivo(e.target.value)} />
      <div className="u-actions-8">
        <Button disabled={!cambiado || campos.some(c => !(c.label ?? '').trim())} loading={guardar.isPending} onClick={() => guardar.mutate()}>{t('common.save')}</Button>
      </div>
    </div>
  )
}
