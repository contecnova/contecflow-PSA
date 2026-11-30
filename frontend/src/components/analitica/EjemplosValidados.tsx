/**
 * Banco de ejemplos validados del motor analítico (30-11-2026; docs/MOTOR_ANALITICO.md §11.7 y §17.1).
 * Pestaña «Ejemplos» de `/metricas/catalogo`, capacidad `analitica.catalogo` (la exige también el servidor).
 *
 * Lista paginada (`GET /analitica/preguntas/ejemplos`) con filtros de estado, tipo, origen y texto; ver el
 * plan (métrica o SQL) y retirar o volver a activar (`PUT /analitica/preguntas/ejemplos/{id}`, auditado).
 * Un ejemplo retirado ni se reutiliza ni guía al modelo; no se borra. Los ejemplos nacen desde una respuesta
 * («Guardar como ejemplo», `RespuestaAnalitica`).
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Ban, Lightbulb, RotateCcw } from 'lucide-react'
import {
  Buscador, Button, IconButton, Modal, PieDeModal, Select, SelectorDeContexto, StatusBadge, Tabla,
} from '../ui'
import Pagination from '../ui/Pagination'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { confirmar } from '../../context/ConfirmContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import { CLAVES_ANALITICA, analiticaApi } from '../../services/api/analitica'
import type { EjemploValidado, FiltroDeEjemplos, TipoDeEjemplo } from '../../services/api/analitica'

const TAMANO_DE_PAGINA = 30
const TIPOS: TipoDeEjemplo[] = ['validada', 'correccion', 'certificada']
const ORIGENES = ['motor', 'ask_data'] as const
const TONO_TIPO: Record<string, 'success' | 'warning' | 'info'> = { certificada: 'success', correccion: 'warning', validada: 'info' }

/** La métrica del plan (`MetricQuery.metric`); null si el ejemplo es SQL. */
const metricaDelPlan = (e: EjemploValidado): string | null => (e.plan && typeof e.plan.metric === 'string' ? e.plan.metric : null)

export function EjemplosValidados() {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [estado, setEstado] = useState<'' | 'activos' | 'retirados'>('activos')
  const [tipo, setTipo] = useState<'' | TipoDeEjemplo>('')
  const [origen, setOrigen] = useState('')
  const [texto, setTexto] = useState('')
  const [page, setPage] = useState(1)
  const [abierto, setAbierto] = useState<EjemploValidado | null>(null)
  const filtro: FiltroDeEjemplos = {
    activa: estado === '' ? undefined : estado === 'activos',
    tipo: tipo || undefined, origen: origen || undefined, texto: texto.trim() || undefined,
    page, page_size: TAMANO_DE_PAGINA,
  }
  const { data, isLoading } = useQuery({ queryKey: CLAVES_ANALITICA.ejemplos(filtro), queryFn: () => analiticaApi.ejemplos(filtro) })
  const total = data?.total ?? 0
  const activar = useMutation({
    mutationFn: ({ id, activa }: { id: string; activa: boolean }) => analiticaApi.activarEjemplo(id, activa),
    onSuccess: (_d, v) => {
      qc.invalidateQueries({ queryKey: CLAVES_ANALITICA.todo })
      setAbierto(null)
      toast.success(t(v.activa ? 'analitica.ejemplo_activado' : 'analitica.ejemplo_retirado'))
    },
    onError: e => toast.error(extractErr(e)),
  })
  const cambiarActiva = async (e: EjemploValidado) => {
    const activa = !e.activa
    const ok = await confirmar({
      title: t(activa ? 'analitica.ejemplo_activar' : 'analitica.ejemplo_retirar'),
      message: t(activa ? 'analitica.ejemplo_activar_confirmar' : 'analitica.ejemplo_retirar_confirmar'),
      danger: !activa,
    })
    if (ok) activar.mutate({ id: e.id, activa })
  }
  const filtrar = <T,>(set: (v: T) => void) => (v: T) => { set(v); setPage(1) }
  return (
    <div className="u-stack-12">
      <SelectorDeContexto>
        <Buscador label={t('analitica.ejemplo_buscar')} value={texto} retardo={300} onChange={filtrar(setTexto)} />
        <Select label={t('analitica.estado')} value={estado} onChange={e => filtrar(setEstado)(e.target.value as typeof estado)}
          options={[{ value: '', label: t('analitica.todos_los_estados') },
            { value: 'activos', label: t('analitica.ejemplo_activos') }, { value: 'retirados', label: t('analitica.ejemplo_retirados') }]} />
        <Select label={t('analitica.ejemplo_tipo')} value={tipo} onChange={e => filtrar(setTipo)(e.target.value as typeof tipo)}
          options={[{ value: '', label: t('analitica.ejemplo_todos') }, ...TIPOS.map(x => ({ value: x, label: t(`analitica.ejemplo_tipo_${x}`) }))]} />
        <Select label={t('analitica.ejemplo_origen')} value={origen} onChange={e => filtrar(setOrigen)(e.target.value)}
          options={[{ value: '', label: t('analitica.ejemplo_todos') }, ...ORIGENES.map(x => ({ value: x, label: t(`analitica.ejemplo_origen_${x}`) }))]} />
      </SelectorDeContexto>
      <Tabla<EjemploValidado> etiqueta={t('analitica.tab_ejemplos')} filas={data?.items ?? []} cargando={isLoading}
        vacio={{ icono: <Lightbulb />, titulo: t('analitica.sin_ejemplos'), descripcion: t('analitica.sin_ejemplos_ayuda') }}
        onFila={setAbierto}
        columnas={[
          { key: 'pregunta', label: t('analitica.pregunta'), cabeceraDeFila: true },
          { key: 'tipo', label: t('analitica.ejemplo_tipo'), render: (_v, e) => (
            <StatusBadge kind={TONO_TIPO[e.tipo] ?? 'neutral'} caps={false}>{t(`analitica.ejemplo_tipo_${e.tipo}`, e.tipo)}</StatusBadge>) },
          { key: 'plan', label: t('analitica.ejemplo_plan'), sortable: false, render: (_v, e) => {
            const m = metricaDelPlan(e)
            return m ? <span className="u-mono">{m}</span> : e.sql ? t('analitica.ejemplo_plan_sql') : '—'
          } },
          { key: 'origen', label: t('analitica.ejemplo_origen'), render: (_v, e) => t(`analitica.ejemplo_origen_${e.origen}`, e.origen) },
          { key: 'activa', label: t('analitica.estado'), render: (_v, e) => (
            <StatusBadge kind={e.activa ? 'success' : 'neutral'} caps={false}>
              {t(e.activa ? 'analitica.ejemplo_activo' : 'analitica.ejemplo_retirado_estado')}
            </StatusBadge>) },
          { key: 'usos', label: t('analitica.ejemplo_usos'), alinear: 'derecha' },
          { key: 'validada_por_nombre', label: t('analitica.ejemplo_validado_por'), render: (_v, e) => e.validada_por_nombre || '—' },
          { key: 'creado_en', label: t('analitica.fecha'), render: (_v, e) => fmtDateTime(e.creado_en) },
          { key: 'acciones', label: t('analitica.acciones'), sortable: false, render: (_v, e) => (
            <IconButton variante="caja" tono={e.activa ? 'peligro' : undefined} disabled={activar.isPending}
              ariaLabel={t(e.activa ? 'analitica.ejemplo_retirar' : 'analitica.ejemplo_activar')}
              onClick={ev => { ev.stopPropagation(); void cambiarActiva(e) }}>
              {e.activa ? <Ban /> : <RotateCcw />}
            </IconButton>) },
        ]} />
      <Pagination page={page} totalPages={Math.max(1, Math.ceil(total / TAMANO_DE_PAGINA))} onChange={setPage} total={total} pageSize={TAMANO_DE_PAGINA} />
      {abierto && (
        <Modal open size="lg" title={t('analitica.ejemplo_detalle')} onClose={() => setAbierto(null)}>
          <div className="u-stack-12">
            <p>{abierto.pregunta}</p>
            <p className="u-text2-sm">
              {t(`analitica.ejemplo_tipo_${abierto.tipo}`, abierto.tipo)} · {t(`analitica.ejemplo_origen_${abierto.origen}`, abierto.origen)}
              {' · '}{t('analitica.ejemplo_usos_n', { n: abierto.usos })}
              {abierto.ultimo_uso_en ? ` · ${t('analitica.ejemplo_ultimo_uso', { fecha: fmtDateTime(abierto.ultimo_uso_en) })}` : ''}
            </p>
            {abierto.plan && <pre className="u-text2-mono-xs u-scroll-x">{JSON.stringify(abierto.plan, null, 2)}</pre>}
            {abierto.sql && <pre className="u-text2-mono-xs u-scroll-x">{abierto.sql}</pre>}
            <PieDeModal>
              <Button variant={abierto.activa ? 'danger' : 'primary'} icon={abierto.activa ? <Ban /> : <RotateCcw />}
                loading={activar.isPending} onClick={() => void cambiarActiva(abierto)}>
                {t(abierto.activa ? 'analitica.ejemplo_retirar' : 'analitica.ejemplo_activar')}
              </Button>
              <Button variant="secondary" onClick={() => setAbierto(null)}>{t('analitica.cerrar')}</Button>
            </PieDeModal>
          </div>
        </Modal>
      )}
    </div>
  )
}

export default EjemplosValidados
