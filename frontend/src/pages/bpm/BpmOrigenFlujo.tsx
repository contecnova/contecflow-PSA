/**
 * Proceso que viene de un flujo de otro editor (migración 227, docs/BPM.md §12): de dónde viene,
 * que se edita allí (solo lectura aquí) y sus cifras de uso MEDIDAS. Lo que no se puede medir se
 * dice «sin datos», nunca un cero.
 */
import { useEffect, useState } from 'react'
import { ExternalLink } from 'lucide-react'
import { Aviso, AvisoDeConfiguracion, Cargando, EnlaceBoton, KpiCard, Section } from '../../components/ui'
import { bpmnProcessesApi, apiErrorMsg } from '../../services/api'
import type { OrigenDeFlujoBpmn, UsoDeFlujoBpmn } from '../../services/api/tipos-documentos'
import { useAppLang } from '../../i18n/AppLangContext'
import { textoDeHoras, textoDelPaso } from './flujos'

export default function BpmOrigenFlujo({ procesoId, origen }: { procesoId: string; origen: OrigenDeFlujoBpmn }): JSX.Element {
  const { t, lang } = useAppLang()
  const [uso, setUso] = useState<UsoDeFlujoBpmn | null>(null)
  const [cargando, setCargando] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let vigente = true
    setCargando(true)
    setError(null)
    bpmnProcessesApi.usoDeFlujo(procesoId)
      .then(r => { if (vigente) setUso(r.data) })
      .catch(e => { if (vigente) setError(apiErrorMsg(e, t('bpm_flujos.error_uso'))) })
      .finally(() => { if (vigente) setCargando(false) })
    return () => { vigente = false }
    // `t` cambia con el idioma; solo se vuelve a pedir al cambiar de proceso.
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `t` cambia con el idioma; solo se vuelve a pedir al cambiar de proceso
  }, [procesoId])

  const tipo = t(`bpm_flujos.tipo_${origen.tipo}`)
  const aviso = origen.estado === 'archivado'
    ? t('bpm_flujos.archivado_en_origen', { tipo })
    : t('bpm_flujos.solo_lectura', { tipo })
  const sinDatos = t('bpm_flujos.sin_datos')
  const medidoCon = uso?.con_ejecuciones ?? false
  const numero = (n: number | null | undefined) => (n === null || n === undefined || !medidoCon ? sinDatos : String(n))

  return (
    <div className="ds-stack">
      {origen.editor.seccion ? (
        <AvisoDeConfiguracion seccion={origen.editor.seccion} consulta={origen.editor.consulta} tono="info"
          texto={t('bpm_flujos.abrir_editor')}>
          {aviso}
        </AvisoDeConfiguracion>
      ) : (
        <Aviso tono="info" accion={origen.editor.ruta
          ? <EnlaceBoton to={origen.editor.ruta} variant="secondary" icon={<ExternalLink />}>{t('bpm_flujos.abrir_editor')}</EnlaceBoton>
          : undefined}>
          {aviso}
        </Aviso>
      )}
      <Section
        title={t('bpm_flujos.uso_titulo')}
        subtitle={uso ? t('bpm_flujos.uso_periodo', { dias: uso.dias, max: uso.limite_filas }) : undefined}
        eyebrow
      >
        {cargando && <Cargando compacto />}
        {!cargando && error && <Aviso tono="peligro">{error}</Aviso>}
        {!cargando && !error && uso && (
          <>
            {!uso.con_ejecuciones && <Aviso tono="info">{t('bpm_flujos.sin_ejecuciones_registradas')}</Aviso>}
            <div className="ds-grid-stats">
              <KpiCard label={t('bpm_flujos.ejecuciones')} value={numero(uso.ejecuciones)}
                sub={uso.extra?.fallidas ? t('bpm_flujos.n_fallidas', { n: uso.extra.fallidas }) : undefined} />
              <KpiCard label={t('bpm_flujos.duracion_media')} value={textoDeHoras(t, uso.duracion_media_horas, lang)}
                sub={uso.terminadas ? t('bpm_flujos.de_n_terminadas', { n: uso.terminadas }) : undefined} />
              <KpiCard label={t('bpm_flujos.duracion_p90')} value={textoDeHoras(t, uso.duracion_p90_horas, lang)} />
              <KpiCard label={t('bpm_flujos.atasco')}
                value={uso.atasco ? textoDelPaso(t, lang, uso.atasco.paso) : sinDatos}
                sub={uso.atasco
                  ? t(uso.extra?.atasco_por === 'antiguedad_abiertas' ? 'bpm_flujos.atasco_abiertas' : 'bpm_flujos.atasco_espera',
                    { horas: textoDeHoras(t, uso.atasco.espera_media_horas, lang), n: uso.atasco.casos })
                  : undefined} />
            </div>
          </>
        )}
      </Section>
    </div>
  )
}
