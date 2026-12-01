/**
 * IA de auditorías (F7, D11; docs/AUDITORIAS.md §16.4). Todo es PROPUESTA: nada se guarda hasta que una persona
 * lo añade al borrador (preguntas) o lo crea por las rutas de siempre (hallazgos, acciones). Solo aparece si la
 * empresa la ha activado; lo confidencial solo va a un proveedor local (lo decide el servidor). Solo kit.
 */
import { useState } from 'react'
import { useMutation, useQuery } from '@tanstack/react-query'
import { Sparkles } from 'lucide-react'
import { Aviso, Button, Card, Checkbox, Modal, PieDeModal, Select, Textarea } from '../ui'
import { useAppLang, useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { CLAVES_AUD_IA, audIaApi } from '../../services/api/auditoriasIa'
import type { HallazgoPropuestoIa } from '../../services/api/auditoriasIa'
import { CLAVES_FRM, frmApi } from '../../services/api/formularios'
import type { PreguntaDef } from '../../lib/formularios/evaluar'
import { textoEn } from '../formularios/comun'

export function useIaDeAuditorias() {
  const { data } = useQuery({ queryKey: CLAVES_AUD_IA.configuracion, queryFn: audIaApi.configuracion, staleTime: 60_000 })
  return data?.ia_activada === true
}

/** Constructor: proponer preguntas desde una norma de la biblioteca o un texto pegado. */
export function PreguntasConIa({ onAnadir, onClose }: { onAnadir: (p: PreguntaDef[]) => void; onClose: () => void }) {
  const t = useAppT()
  const { lang } = useAppLang()
  const toast = useToast()
  const { data: normas = [] } = useQuery({ queryKey: CLAVES_FRM.normas, queryFn: frmApi.normas })
  const [norma, setNorma] = useState('')
  const [texto, setTexto] = useState('')
  const [elegidas, setElegidas] = useState<Record<string, boolean>>({})
  const proponer = useMutation({
    mutationFn: () => audIaApi.preguntas({ norma: norma || undefined, texto: texto || undefined, idioma: lang }),
    onSuccess: r => setElegidas(Object.fromEntries(r.preguntas.map(p => [p.clave, true]))),
    onError: e => toast.error(extractErr(e)),
  })
  const propuestas = proponer.data?.preguntas ?? []
  return (
    <Modal open title={t('aud.ia_preguntas')} onClose={onClose} size="lg">
      <div className="u-stack-12">
        <Aviso tono="info">{t('aud.ia_es_propuesta')}</Aviso>
        <Select label={t('aud.ia_norma')} value={norma} onChange={e => setNorma(e.target.value)}
          placeholder={t('aud.ia_sin_norma')} options={normas.map(n => ({ value: n.clave, label: n.nombre }))} />
        <Textarea label={t('aud.ia_texto')} value={texto} rows={5} maxLength={20000} onChange={e => setTexto(e.target.value)} />
        <div><Button icon={<Sparkles />} disabled={!norma && !texto.trim()} loading={proponer.isPending}
          onClick={() => proponer.mutate()}>{t('aud.ia_proponer')}</Button></div>
        {proponer.data && proponer.data.descartadas > 0 && (
          <Aviso tono="aviso">{t('aud.ia_descartadas', { n: proponer.data.descartadas })}</Aviso>)}
        {propuestas.map(p => (
          <Checkbox key={p.clave} label={textoEn(p.textos ?? null, lang) || p.clave} checked={elegidas[p.clave] !== false}
            onChange={m => setElegidas(x => ({ ...x, [p.clave]: m }))} />))}
        <PieDeModal>
          <Button disabled={!propuestas.some(p => elegidas[p.clave] !== false)}
            onClick={() => { onAnadir(propuestas.filter(p => elegidas[p.clave] !== false)); onClose() }}>
            {t('aud.ia_anadir_al_borrador')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('aud.cancelar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

/** Revisión: resumen y hallazgos propuestos (con causa raíz y acción) para que la persona decida. */
export function RevisionConIa({ auditoriaId }: { auditoriaId: string }) {
  const t = useAppT()
  const { lang } = useAppLang()
  const toast = useToast()
  const activada = useIaDeAuditorias()
  const resumen = useMutation({ mutationFn: () => audIaApi.resumen(auditoriaId, lang), onError: e => toast.error(extractErr(e)) })
  const hallazgos = useMutation({ mutationFn: () => audIaApi.hallazgos(auditoriaId, lang), onError: e => toast.error(extractErr(e)) })
  if (!activada) return null
  return (
    <Card>
      <div className="u-stack-12">
        <Aviso tono="info">{t('aud.ia_es_propuesta')}</Aviso>
        <div className="frm-fila">
          <Button variant="secondary" icon={<Sparkles />} loading={resumen.isPending} onClick={() => resumen.mutate()}>
            {t('aud.ia_resumir')}</Button>
          <Button variant="secondary" icon={<Sparkles />} loading={hallazgos.isPending} onClick={() => hallazgos.mutate()}>
            {t('aud.ia_proponer_hallazgos')}</Button>
        </div>
        {resumen.data && <Textarea label={t('aud.ia_resumen')} value={resumen.data.resumen} rows={6} readOnly />}
        {hallazgos.data && hallazgos.data.hallazgos.length === 0 && <Aviso tono="info">{t('aud.ia_sin_hallazgos')}</Aviso>}
        {hallazgos.data?.hallazgos.map((h: HallazgoPropuestoIa) => (
          <Aviso key={h.pregunta} tono="aviso" titulo={`${t(`frm.clasif_${h.clasificacion}`)} · ${h.titulo}`}>
            <p>{h.descripcion}</p>
            {h.causa_raiz.porques.length > 0 && (
              <ol className="frm-lista">{h.causa_raiz.porques.map((x, i) => <li key={i}>{x}</li>)}</ol>)}
            {h.accion && <p>{t('aud.ia_accion_propuesta', { accion: h.accion })}</p>}
          </Aviso>))}
      </div>
    </Card>
  )
}
