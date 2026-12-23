/**
 * Ficha de una métrica (F3, 29-11-2026; docs/MOTOR_ANALITICO.md §4 y §12): definición, estado, versión
 * (huella), certificación y la consulta gobernada. Gobierno: ensayar (`analitica.catalogo`), certificar y
 * retirar (`analitica.certificar`). D9: certifica solo un administrador y NUNCA quien la creó; además la
 * versión actual tiene que ser la ensayada. La pantalla lo explica; el servidor lo vuelve a exigir.
 */
import { useState, type ReactNode } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Archive, BadgeCheck, FlaskConical, Pencil, Scale } from 'lucide-react'
import { Aviso, Button, Cargando, Chip, Modal, PieDeModal, Tabs } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { confirmar } from '../../context/ConfirmContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import { useListaDeUsuarios } from '../../hooks/useListas'
import { CLAVES_ANALITICA, analiticaApi } from '../../services/api/analitica'
import type { Metrica } from '../../services/api/analitica'
import { EstadoDeMetrica } from './comun'
import ConsultaDeMetrica from './ConsultaDeMetrica'
import EditorDeMetrica from './EditorDeMetrica'
import ExplicarCambio from './ExplicarCambio'

/** ¿Puede esta persona certificar esta métrica ahora? (D9 y ensayo de la versión actual). Pura. */
export function puedeCertificar(m: Pick<Metrica, 'estado' | 'creada_por' | 'version' | 'validada_version'>,
  usuarioId: string | null | undefined, conCapacidad: boolean): { puede: boolean; motivo: 'capacidad' | 'estado' | 'autor' | 'ensayo' | null } {
  if (!conCapacidad) return { puede: false, motivo: 'capacidad' }
  if (m.estado !== 'borrador') return { puede: false, motivo: 'estado' }
  if (m.creada_por && usuarioId && m.creada_por === usuarioId) return { puede: false, motivo: 'autor' }
  if (!m.validada_version || m.validada_version !== m.version) return { puede: false, motivo: 'ensayo' }
  return { puede: true, motivo: null }
}

export default function FichaDeMetrica({ clave, onClose }: { clave: string; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { puede, user } = useAuth()
  const catalogo = puede('analitica.catalogo')
  const certificador = puede('analitica.certificar')
  const [tab, setTab] = useState<'ficha' | 'consultar'>('ficha')
  const [editando, setEditando] = useState(false)
  const [explicando, setExplicando] = useState(false)
  const { data: m, isLoading, error } = useQuery({ queryKey: CLAVES_ANALITICA.metrica(clave), queryFn: () => analiticaApi.metrica(clave) })
  const { data: usuarios = [] } = useListaDeUsuarios(undefined, { enabled: catalogo || certificador })
  const nombre = (id: string | null | undefined) => (id ? usuarios.find(u => u.id === id)?.full_name ?? t('legible.persona_no_disponible') : '—')
  const refrescar = () => qc.invalidateQueries({ queryKey: CLAVES_ANALITICA.todo })
  const accion = useMutation({
    mutationFn: (que: 'ensayar' | 'certificar' | 'retirar') => analiticaApi[que](clave).then(() => que),
    onSuccess: que => { refrescar(); toast.success(t(`analitica.hecho_${que}`)) },
    onError: e => toast.error(extractErr(e)),
  })
  const cert = m ? puedeCertificar(m, user?.id, certificador) : { puede: false, motivo: null }

  const datos: Array<[string, ReactNode]> = m ? [
    [t('analitica.clave'), <span key="clave" className="u-mono">{m.clave}</span>],
    [t('analitica.tipo'), t(`analitica.tipo_${m.tipo}`)],
    [t('analitica.categoria'), m.categoria || '—'],
    [t('analitica.entidad_base'), m.entidad_base || '—'],
    [t('analitica.grano'), m.grano ? t(`analitica.grano_${m.grano}`) : '—'],
    [t('analitica.grafico_defecto'), m.grafico_defecto ? t(`analitica.grafico_${m.grafico_defecto}`) : t('analitica.grafico_auto')],
    [t('analitica.version'), <span key="version" className="u-mono">{m.version || '—'}</span>],
    // PENDIENTE 102: sin persona que certifique = la certifica el producto (definición de fábrica tal cual).
    [t('analitica.certificada'), !m.certificada_en ? '—'
      : !m.certificada_por ? t('analitica.certificada_por_producto', { fecha: fmtDateTime(m.certificada_en) })
        : t('analitica.certificada_por_en', { quien: nombre(m.certificada_por), fecha: fmtDateTime(m.certificada_en) })],
    [t('analitica.propietario'), nombre(m.propietario_id)],
    ...(catalogo ? [
      [t('analitica.creada_por'), m.origen === 'semilla' ? t('analitica.origen_semilla') : nombre(m.creada_por)] as [string, ReactNode],
      [t('analitica.ensayo'), m.validada_en ? t('analitica.ensayada_en', { fecha: fmtDateTime(m.validada_en), version: m.validada_version ?? '—' }) : t('analitica.sin_ensayo')] as [string, ReactNode],
    ] : []),
  ] : []

  return (
    <Modal open size="lg" title={m?.etiqueta || clave} subtitle={m?.descripcion || undefined} onClose={onClose}>
      <div className="u-stack-12">
        {isLoading && <Cargando compacto texto={t('analitica.cargando_metrica')} />}
        {error && <Aviso tono="peligro">{extractErr(error)}</Aviso>}
        {m && (
          <>
            <div className="u-wrap-8"><EstadoDeMetrica estado={m.estado} /></div>
            <Tabs ariaLabel={t('analitica.ficha')} active={tab} onChange={id => setTab(id as 'ficha' | 'consultar')}
              items={[{ id: 'ficha', label: t('analitica.ficha') }, { id: 'consultar', label: t('analitica.consultar'), disabled: m.estado === 'retirada' }]} />
            {tab === 'ficha' && (
              <div className="u-stack-12">
                <div className="u-grid2-12">
                  {datos.map(([k, v]) => (
                    <div key={k} className="u-stack-6">
                      <span className="u-text3-xs">{k}</span>
                      <span className="u-text1-sm-600">{v}</span>
                    </div>
                  ))}
                </div>
                {m.dimensiones.length > 0 && (
                  <div className="u-stack-6">
                    <span className="u-text3-xs">{t('analitica.dimensiones')}</span>
                    <div className="u-wrap-6">{m.dimensiones.map(d => <Chip key={d}>{d}</Chip>)}</div>
                  </div>
                )}
                {catalogo && (m.expresion || m.handler) && (
                  <div className="u-stack-6">
                    <span className="u-text3-xs">{m.tipo === 'calculada' ? t('analitica.handler') : t('analitica.expresion')}</span>
                    <pre className="u-text2-mono-xs u-scroll-x">{m.tipo === 'calculada' ? m.handler : m.expresion}</pre>
                  </div>
                )}
                {certificador && m.estado === 'borrador' && cert.motivo === 'autor' && <Aviso tono="aviso">{t('analitica.d9_autor')}</Aviso>}
                {catalogo && m.estado === 'borrador' && cert.motivo === 'ensayo' && <Aviso tono="info">{t('analitica.d9_ensayo')}</Aviso>}
                {m.estado === 'retirada' && <Aviso tono="aviso">{t('analitica.metrica_retirada_aviso')}</Aviso>}
              </div>
            )}
            {tab === 'consultar' && <ConsultaDeMetrica metrica={m} verSql={catalogo || puede('analitica.auditar')} />}
          </>
        )}
        <PieDeModal>
          {m && m.estado === 'certificada' && puede('analitica.metricas') && (
            <Button variant="secondary" icon={<Scale />} onClick={() => setExplicando(true)}>{t('analitica.explicar_boton')}</Button>
          )}
          {m && catalogo && m.estado !== 'retirada' && (
            <Button variant="secondary" icon={<Pencil />} onClick={() => setEditando(true)}>{t('analitica.editar')}</Button>
          )}
          {m && catalogo && m.estado !== 'retirada' && (
            <Button variant="secondary" icon={<FlaskConical />} loading={accion.isPending && accion.variables === 'ensayar'}
              disabled={accion.isPending} onClick={() => accion.mutate('ensayar')}>{t('analitica.ensayar')}</Button>
          )}
          {m && certificador && m.estado === 'borrador' && (
            <Button icon={<BadgeCheck />} disabled={!cert.puede || accion.isPending} loading={accion.isPending && accion.variables === 'certificar'}
              title={cert.motivo ? t(`analitica.no_certificable_${cert.motivo}`) : undefined}
              onClick={async () => {
                if (await confirmar({ title: t('analitica.certificar'), message: t('analitica.certificar_confirmar', { clave: m.clave }) })) accion.mutate('certificar')
              }}>{t('analitica.certificar')}</Button>
          )}
          {m && certificador && m.estado !== 'retirada' && (
            <Button variant="danger" icon={<Archive />} disabled={accion.isPending} loading={accion.isPending && accion.variables === 'retirar'}
              onClick={async () => {
                if (await confirmar({ title: t('analitica.retirar'), message: t('analitica.retirar_confirmar', { clave: m.clave }), danger: true })) accion.mutate('retirar')
              }}>{t('analitica.retirar')}</Button>
          )}
          <Button variant="secondary" onClick={onClose}>{t('analitica.cerrar')}</Button>
        </PieDeModal>
      </div>
      {explicando && m && <ExplicarCambio clave={m.clave} etiqueta={m.etiqueta} onClose={() => setExplicando(false)} />}
      {editando && m && (
        <EditorDeMetrica metrica={m} onClose={() => setEditando(false)} onGuardada={() => { setEditando(false); refrescar() }} />
      )}
    </Modal>
  )
}
