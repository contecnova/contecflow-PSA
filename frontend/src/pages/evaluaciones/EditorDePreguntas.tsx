/**
 * Editor del cuestionario de un ciclo de evaluación.
 * Troceado de PerformanceReviewsPage.tsx sin cambio de comportamiento (23-11-2026).
 *
 * Cierre de Auditorías F7 (01-12-2026, docs/AUDITORIAS.md §16.8 y docs/EVALUACIONES.md): el cuestionario se edita con
 * el constructor común (`EditorDeLista` + `EditorDePregunta`) en lugar del modal propio: texto y ayuda por idioma,
 * tipo (escala, sí/no, texto corto o largo), escala, obligatoriedad y orden; «Traducir» propone las traducciones con
 * el traductor del motor. Se guarda entero (`PUT /performance/cycles/{id}/formulario`), con los mismos ids.
 * Congelado como siempre: solo se edita con el ciclo en borrador; al activarlo queda publicado y congelado.
 */
import { useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Languages, ListChecks, Save } from 'lucide-react'
import { Button, EmptyState, Spinner } from '../../components/ui'
import { useAppLang, useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { performanceApi } from '../../services/api'
import EditorDeLista from '../../components/formularios/EditorDeLista'
import TraducirModulo from '../../components/formularios/TraducirModulo'
import { IDIOMAS_FRM, claveNueva } from '../../components/formularios/comun'
import type { Definicion, PreguntaDef } from '../../lib/formularios/evaluar'
import { preguntasDe } from '../../lib/formularios/modulos'

/** Tipos del motor que admite el cuestionario de un ciclo (los mismos que acepta el servidor). */
const TIPOS_DEL_CICLO = ['escala', 'si_no_na', 'texto_corto', 'texto_largo']

// ── QuestionsEditor: edita el cuestionario de un ciclo en borrador ───────────
export function QuestionsEditor({ cycleId, cycleStatus, puedeEditar = true }: {
  cycleId: string; cycleStatus: string
  /** Quien no gestiona evaluaciones ve el cuestionario sin poder cambiarlo (como antes). */
  puedeEditar?: boolean
}) {
  const { t, lang } = useAppLang()
  const traducir = useAppT()
  const toast = useToast()
  const qc = useQueryClient()

  const { data, isLoading } = useQuery({
    queryKey: ['perf-cycle-form', cycleId],
    queryFn: () => performanceApi.cycleForm(cycleId).then(r => r.data),
  })
  const editable = puedeEditar && !!data?.editable && cycleStatus === 'draft'
  const [preguntas, setPreguntas] = useState<PreguntaDef[]>([])
  const [cambiado, setCambiado] = useState(false)
  const [traduciendo, setTraduciendo] = useState(false)
  const [idioma, setIdioma] = useState(() => ((IDIOMAS_FRM as readonly string[]).includes(lang) ? lang : 'es'))
  useEffect(() => {
    if (data) {
      setPreguntas(preguntasDe(data.definicion as unknown as Definicion).map(p => ({ ...p })))
      setCambiado(false)
    }
  }, [data])

  const sinTexto = preguntas.some(p => !Object.values(p.textos ?? {}).some(x => (x ?? '').trim()))
  const guardar = useMutation({
    mutationFn: () => performanceApi.saveCycleForm(cycleId, { preguntas }).then(r => r.data),
    onSuccess: r => {
      qc.setQueryData(['perf-cycle-form', cycleId], r)
      void qc.invalidateQueries({ queryKey: ['perf-cycle-questions', cycleId] })
      toast.success(t('pagina_perf.cuestionario_guardado'))
    },
    onError: e => toast.error(extractErr(e, t('pagina_perf.error_al_guardar'))),
  })

  if (isLoading) return <Spinner />

  return (
    <div className="ds-card--inset perf-pila-tarjeta-interior">
      <div className="ds-row-between">
        <div className="ds-eyebrow performance-reviews-page-grupo-en-linea">
          <ListChecks size={12} /> {traducir('performancereviews.plantilla_de_preguntas')}{preguntas.length})
        </div>
        {editable && (
          <div className="u-row-center-8">
            <Button size="sm" variant="secondary" icon={<Languages />} disabled={preguntas.length === 0}
              onClick={() => setTraduciendo(true)}>{traducir('frm.traducir')}</Button>
            <Button size="sm" icon={<Save />} disabled={!cambiado || sinTexto} loading={guardar.isPending}
              onClick={() => guardar.mutate()}>{t('pagina_perf.guardar')}</Button>
          </div>
        )}
      </div>
      {preguntas.length === 0 && !editable ? (
        <EmptyState compacto title={traducir('performancereviews.sin_preguntas')} />
      ) : (
        <EditorDeLista etiqueta={traducir('performancereviews.plantilla_de_preguntas')} preguntas={preguntas}
          tipos={TIPOS_DEL_CICLO} idioma={idioma} onIdioma={setIdioma} disabled={!editable}
          restricciones={{ sinTolerancias: true, sinPaso: true }}
          nueva={usadas => ({ clave: claveNueva('pregunta', usadas), tipo: 'escala', textos: {}, obligatoria: false,
            permite_na: false, escala: { min: 1, max: 5, paso: 1 } })}
          onChange={p => { setPreguntas(p); setCambiado(true) }} />
      )}
      {editable && sinTexto && <div className="ds-muted u-xs">{t('pagina_perf.falta_texto')}</div>}
      {!editable && (
        <div className="ds-muted u-xs">
          {traducir('performancereviews.la_plantilla_solo_es_editable_mientras_el')}
        </div>
      )}
      {traduciendo && (
        <TraducirModulo origen={data?.idioma} onClose={() => setTraduciendo(false)}
          onDefinicion={d => { setPreguntas(preguntasDe(d).map(p => ({ ...p }))); setCambiado(true) }}
          alTraducir={o => performanceApi.translateCycleForm(cycleId, { preguntas, idiomas: o.idiomas, usar_servicio: o.usar_servicio })
            .then(r => ({ definicion: r.data.definicion as unknown as Definicion, informe: r.data.informe }))} />
      )}
    </div>
  )
}
