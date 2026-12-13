/**
 * Pestaña «Carrera» de `/fde` (PENDIENTE 75, docs/FDE.md §1.9): mis competencias FDE (en Habilidades), mi ruta
 * formativa (cursos de Formación) y la evaluación FDE (Evaluaciones de desempeño), con enlace a cada pantalla de
 * siempre. Con `fde.gestionar`, «Preparar perfil FDE» crea lo que falte (idempotente): competencias, cursos,
 * evaluación y, si quien lo pulsa administra la empresa, el rol de ejemplo «FDE» con su menú reducido.
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Award, BookOpen, ClipboardCheck, Wand2 } from 'lucide-react'
import { Aviso, Button, EnlaceBoton, EmptyState, Section, Spinner, Tabla } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { fmtHours } from '../../utils/helpers'
import { CLAVES_FDE, fdeApi } from '../../services/api/fde'
import { useAvisoDeError } from './comun'

export default function CarreraFde() {
  const t = useAppT()
  const toast = useToast()
  const aviso = useAvisoDeError()
  const qc = useQueryClient()
  const gestiona = useAuth().puede('fde.gestionar')
  const { data, isLoading } = useQuery({ queryKey: CLAVES_FDE.carrera, queryFn: fdeApi.carrera })
  const preparar = useMutation({
    mutationFn: fdeApi.prepararPerfil,
    onSuccess: r => {
      toast.success(t('fde.perfil_preparado', { competencias: r.competencias, cursos: r.cursos, evaluacion: r.evaluacion }))
      if (r.rol_y_menu == null) toast.info(t('fde.perfil_sin_rol'))
      qc.invalidateQueries({ queryKey: CLAVES_FDE.carrera })
      qc.invalidateQueries({ queryKey: ['menu-default'] })
    },
    onError: aviso,
  })
  if (isLoading || !data) return <Spinner />
  // Nivel y estados: catálogos de Habilidades, Formación y Evaluaciones (`fde.nivel_*`, `fde.curso_*`, `fde.ciclo_*`).
  return (
    <div className="u-stack-20">
      {gestiona && (
        <div className="u-row-center-8">
          <Button icon={<Wand2 />} loading={preparar.isPending} onClick={() => preparar.mutate()}>{t('fde.preparar_perfil')}</Button>
          <span className="u-text3-sm">{t('fde.preparar_perfil_ayuda')}</span>
        </div>
      )}
      {!data.preparado && <Aviso tono="info">{gestiona ? t('fde.sin_preparar_gestion') : t('fde.sin_preparar')}</Aviso>}
      <Section title={t('fde.mis_competencias')} actions={<EnlaceBoton to={data.rutas.competencias} variant="secondary" icon={<Award />}>{t('fde.ir_a_competencias')}</EnlaceBoton>}>
        <Tabla etiqueta={t('fde.mis_competencias')} filas={data.competencias} claveDeFila={c => c.nombre} vacio={{ icono: <Award size={28} />, titulo: t('fde.sin_competencias') }}
          columnas={[
            { key: 'nombre', label: t('fde.competencia'), cabeceraDeFila: true },
            { key: 'descripcion', label: t('fde.descripcion'), render: (_, c) => c.descripcion ?? '—' },
            { key: 'nivel', label: t('fde.nivel'), render: (_, c) => (c.nivel ? t(`fde.nivel_${c.nivel}`) : t('fde.sin_evaluar')) },
          ]} />
      </Section>
      <Section title={t('fde.ruta_formativa')} actions={<EnlaceBoton to={data.rutas.formacion} variant="secondary" icon={<BookOpen />}>{t('fde.ir_a_formacion')}</EnlaceBoton>}>
        <Tabla etiqueta={t('fde.ruta_formativa')} filas={data.cursos} claveDeFila={c => c.titulo} vacio={{ icono: <BookOpen size={28} />, titulo: t('fde.sin_cursos') }}
          columnas={[
            { key: 'titulo', label: t('fde.curso'), cabeceraDeFila: true },
            { key: 'horas', label: t('fde.horas'), alinear: 'derecha', render: (_, c) => (c.horas == null ? '—' : fmtHours(c.horas)) },
            { key: 'estado', label: t('fde.estado'), render: (_, c) => (c.estado ? t(`fde.curso_${c.estado}`) : t('fde.sin_inscripcion')) },
          ]} />
      </Section>
      <Section title={t('fde.evaluacion')} subtitle={t('fde.mis_evaluaciones', { n: data.mis_evaluaciones })}
        actions={<EnlaceBoton to={data.rutas.evaluaciones} variant="secondary" icon={<ClipboardCheck />}>{t('fde.ir_a_evaluaciones')}</EnlaceBoton>}>
        {data.evaluacion.length === 0 ? <EmptyState compacto icon={<ClipboardCheck />} title={t('fde.sin_evaluacion')} /> : (
          <ul className="fde-lista">
            {data.evaluacion.map(c => <li key={c.nombre}>{c.nombre} · {t(`fde.ciclo_${c.estado}`)}</li>)}
          </ul>
        )}
      </Section>
    </div>
  )
}
