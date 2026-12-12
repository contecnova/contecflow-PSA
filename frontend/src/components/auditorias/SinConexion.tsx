/**
 * Auditorías F4 · Sin conexión (pestaña de `/auditorias`; D7; docs/AUDITORIAS.md §13).
 *
 * - Instalar la aplicación (PWA) y estado de la red (`useOnlineStatus`, la fuente única).
 * - **En este dispositivo**: lo descargado (copia local cifrada), cuándo caduca y lo que le falta por subir; abrir el
 *   ejecutor móvil o quitarlo.
 * - **Para llevar** (con red): las auditorías asignadas de los próximos días que se pueden descargar.
 * - **Por resolver en este dispositivo**: lo que dio error al subir (reintentar, guardarlo como copia en el servidor
 *   o descartarlo).
 * - **Copias en el servidor**: lo hecho sin conexión que no se pudo aplicar (otro auditor la tenía o cambió de
 *   estado): ver, aplicar (quien la hizo, con la auditoría en curso) o descartar con motivo.
 * - **Configuración** (`auditorias.administrar`): caducidad de la copia local, días por delante, borrar al salir,
 *   ubicación (D8) y límites de fotos.
 */
import { useCallback, useEffect, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { CheckCheck, CloudOff, Download, Eye, MonitorSmartphone, RefreshCw, Trash2, Undo2, Upload } from 'lucide-react'
import {
  AccionesDeFila, Aviso, Button, Card, EnlaceBoton, Input, Modal, PieDeModal, StatusBadge, Switch, Tabla,
} from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { useConfirm } from '../../context/ConfirmContext'
import { extractErr, fmtDate } from '../../utils/helpers'
import type { ResumenAud } from '../../services/api/auditorias'
import { CLAVES_AUD_SC, audScApi, clienteDeSincronizacion, urlDeFicheroDeCopia } from '../../services/api/auditoriasSinConexion'
import type { CopiaSinConexion, PoliticaLocal } from '../../services/api/auditoriasSinConexion'
import { useAuditoriasSinConexion } from '../../hooks/useAuditoriasSinConexion'
import { useInstalarPwa } from '../../hooks/useInstalarPwa'
import {
  EVENTO_CAMBIO_SIN_CONEXION, avisarCambio, listarDescargas, operaciones, quitarDescarga, reintentar,
} from '../../lib/auditorias/almacenSinConexion'
import type { DescargaLocal, Operacion } from '../../lib/auditorias/almacenSinConexion'
import { depositarCopia } from '../../lib/auditorias/sincronizar'
import { descargarParaLlevar } from '../../lib/auditorias/descargar'
import { EstadoAud } from './comun'

export default function SinConexion() {
  const t = useAppT()
  const toast = useToast()
  const { puede } = useAuth()
  const { confirmar } = useConfirm()
  const sc = useAuditoriasSinConexion()
  const pwa = useInstalarPwa()
  const [locales, setLocales] = useState<DescargaLocal[]>([])
  const [conError, setConError] = useState<Operacion[]>([])
  const [bajando, setBajando] = useState<string | null>(null)

  const recargar = useCallback(async () => {
    setLocales(await listarDescargas())
    setConError((await operaciones()).filter(o => o.situacion === 'error'))
  }, [])
  useEffect(() => {
    void recargar()
    const alCambiar = () => { void recargar() }
    window.addEventListener(EVENTO_CAMBIO_SIN_CONEXION, alCambiar)
    return () => window.removeEventListener(EVENTO_CAMBIO_SIN_CONEXION, alCambiar)
  }, [recargar, sc.disponible])

  const { data: descargables, isLoading } = useQuery({
    queryKey: CLAVES_AUD_SC.descargables, queryFn: audScApi.descargables, enabled: sc.enLinea,
  })
  const yaAqui = new Set(locales.map(l => l.id))

  const descargar = async (id: string) => {
    setBajando(id)
    try { await descargarParaLlevar(id); toast.success(t('aud.sc_descargada')) } catch (e) { toast.error(extractErr(e)) } finally { setBajando(null) }
  }
  const quitar = async (d: DescargaLocal) => {
    const conTrabajo = d.pendientes + d.conflictos + d.errores > 0
    const ok = await confirmar({
      title: t('aud.sc_quitar'), message: t(conTrabajo ? 'aud.sc_quitar_con_pendientes' : 'aud.sc_quitar_ayuda'),
      danger: conTrabajo, confirmLabel: t('aud.sc_quitar'),
    })
    if (!ok) return
    await quitarDescarga(d.id)
    avisarCambio()
  }
  const comoCopia = async (op: Operacion) => {
    try {
      await depositarCopia(op.auditoria_id, op.error && op.error.startsWith('aud_') ? 'error' : 'a_mano', clienteDeSincronizacion)
      toast.success(t('aud.sc_copia_guardada'))
      avisarCambio()
    } catch (e) { toast.error(extractErr(e)) }
  }
  const descartarLocal = async (op: Operacion) => {
    const ok = await confirmar({ title: t('aud.sc_descartar_local'), message: t('aud.sc_descartar_local_ayuda'), danger: true, confirmLabel: t('aud.sc_descartar') })
    if (!ok) return
    await quitarDescarga(op.auditoria_id)
    avisarCambio()
  }

  return (
    <div className="u-stack-16">
      <Aviso tono="info" titulo={t('aud.sc_que_es')}
        accion={pwa.puedeInstalar ? <Button icon={<MonitorSmartphone />} onClick={() => { void pwa.instalar() }}>{t('aud.sc_instalar')}</Button> : undefined}>
        {t('aud.sc_que_es_ayuda')}{pwa.manual ? ` ${t('aud.sc_instalar_ios')}` : ''}
      </Aviso>
      {!sc.disponible && <Aviso tono="aviso">{t('aud.sc_no_disponible_ayuda')}</Aviso>}
      <div className="frm-fila">
        <StatusBadge kind={sc.enLinea ? 'success' : 'warning'} dot caps={false}>{t(sc.enLinea ? 'aud.sc_con_red' : 'aud.sc_sin_red')}</StatusBadge>
        <StatusBadge kind={sc.resumen.pendientes ? 'info' : 'neutral'} caps={false}>{t('aud.sc_por_subir', { n: sc.resumen.pendientes })}</StatusBadge>
        {sc.resumen.conflictos + sc.resumen.errores > 0 && (
          <StatusBadge kind="danger" caps={false}>{t('aud.sc_por_resolver', { n: sc.resumen.conflictos + sc.resumen.errores })}</StatusBadge>)}
        {sc.enLinea && <Button variant="secondary" icon={<RefreshCw />} loading={sc.sincronizando} onClick={() => { void sc.sincronizar() }}>{t('aud.sc_sincronizar')}</Button>}
      </div>

      <div className="u-stack-12">
        <strong>{t('aud.sc_en_este_dispositivo')}</strong>
        <Tabla<DescargaLocal> etiqueta={t('aud.sc_en_este_dispositivo')} filas={locales} claveDeFila={d => d.id}
          vacio={{ icono: <CloudOff />, titulo: t('aud.sc_nada_descargado') }}
          columnas={[
            { key: 'codigo', label: t('aud.codigo'), cabeceraDeFila: true, render: (_v, d) => `${d.codigo}${d.titulo ? ` · ${d.titulo}` : ''}` },
            { key: 'estado', label: t('aud.estado'), render: (_v, d) => <EstadoAud valor={d.estado} /> },
            { key: 'caduca_en', label: t('aud.sc_caduca'), render: (_v, d) => fmtDate(d.caduca_en) },
            { key: 'pendientes', label: t('aud.sc_pendientes'), alinear: 'derecha', render: (_v, d) => (
              <span className="frm-fila">
                {d.pendientes > 0 && <StatusBadge kind="info" caps={false}>{d.pendientes}</StatusBadge>}
                {d.conflictos + d.errores > 0 && <StatusBadge kind="danger" caps={false}>{d.conflictos + d.errores}</StatusBadge>}
                {d.pendientes + d.conflictos + d.errores === 0 && '—'}
              </span>) },
            { key: 'acciones', label: '', render: (_v, d) => (
              <AccionesDeFila>
                <EnlaceBoton to={`/auditorias/${d.id}/movil`} variant="secondary">{t('aud.sc_abrir')}</EnlaceBoton>
                <Button variant="secondary" icon={<Trash2 />} onClick={() => { void quitar(d) }}>{t('aud.sc_quitar')}</Button>
              </AccionesDeFila>) },
          ]} />
      </div>

      {conError.length > 0 && (
        <div className="u-stack-12">
          <strong>{t('aud.sc_por_resolver_aqui')}</strong>
          <Tabla<Operacion> etiqueta={t('aud.sc_por_resolver_aqui')} filas={conError} claveDeFila={o => String(o.id)}
            columnas={[
              { key: 'creada_en', label: t('aud.fecha'), cabeceraDeFila: true, render: (_v, o) => fmtDate(o.creada_en) },
              { key: 'clase', label: t('aud.sc_operacion'), render: (_v, o) => t(`aud.sc_op_${o.clase}`) },
              { key: 'error', label: t('aud.sc_motivo'), render: (_v, o) => extractErr({ response: { data: { code: o.error } } }, o.error ?? '') },
              { key: 'acciones', label: '', render: (_v, o) => (
                <AccionesDeFila>
                  <Button variant="secondary" icon={<Undo2 />} disabled={!sc.enLinea}
                    onClick={async () => { await reintentar(o.auditoria_id); avisarCambio(); void sc.sincronizar() }}>{t('aud.sc_reintentar')}</Button>
                  <Button variant="secondary" icon={<Upload />} disabled={!sc.enLinea} onClick={() => { void comoCopia(o) }}>{t('aud.sc_guardar_como_copia')}</Button>
                  <Button variant="danger" icon={<Trash2 />} onClick={() => { void descartarLocal(o) }}>{t('aud.sc_descartar')}</Button>
                </AccionesDeFila>) },
            ]} />
        </div>)}

      <div className="u-stack-12">
        <strong>{t('aud.sc_para_llevar')}</strong>
        {!sc.enLinea && <Aviso tono="info">{t('aud.sc_para_llevar_sin_red')}</Aviso>}
        {sc.enLinea && (
          <Tabla<ResumenAud> etiqueta={t('aud.sc_para_llevar')} filas={descargables?.auditorias ?? []} cargando={isLoading} claveDeFila={a => a.id}
            vacio={{ icono: <Download />, titulo: t('aud.sc_nada_para_llevar', { n: descargables?.politica?.dias_descarga ?? 7 }) }}
            columnas={[
              { key: 'codigo', label: t('aud.codigo'), cabeceraDeFila: true, render: (_v, a) => `${a.codigo}${a.titulo ? ` · ${a.titulo}` : ''}` },
              { key: 'ambito', label: t('aud.ambito'), render: (_v, a) => a.ambito || '—' },
              { key: 'fecha_prevista', label: t('aud.fecha_prevista'), render: (_v, a) => fmtDate(a.fecha_prevista) },
              { key: 'estado', label: t('aud.estado'), render: (_v, a) => <EstadoAud valor={a.estado} /> },
              { key: 'acciones', label: '', render: (_v, a) => yaAqui.has(a.id)
                ? <StatusBadge kind="success" caps={false}>{t('aud.sc_ya_descargada')}</StatusBadge>
                : <AccionesDeFila><Button variant="secondary" icon={<Download />} disabled={!sc.disponible} loading={bajando === a.id}
                    onClick={() => { void descargar(a.id) }}>{t('aud.sc_descargar')}</Button></AccionesDeFila> },
            ]} />)}
      </div>

      {sc.enLinea && <CopiasEnElServidor />}
      {sc.enLinea && puede('auditorias.administrar') && <Configuracion />}
    </div>
  )
}

function CopiasEnElServidor() {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { user } = useAuth()
  const { pedirTexto } = useConfirm()
  const [vista, setVista] = useState<CopiaSinConexion | null>(null)
  const f = { estado: 'pendiente' }
  const { data: copias = [], isLoading } = useQuery({ queryKey: CLAVES_AUD_SC.copias(f), queryFn: () => audScApi.copias(f) })
  const hecho = (clave: string) => { void qc.invalidateQueries({ queryKey: ['aud'] }); toast.success(t(clave)); setVista(null) }
  const aplicar = useMutation({ mutationFn: (id: string) => audScApi.aplicar(id), onSuccess: () => hecho('aud.sc_copia_aplicada'), onError: e => toast.error(extractErr(e)) })
  const descartar = useMutation({
    mutationFn: ({ id, motivo }: { id: string; motivo: string }) => audScApi.descartar(id, motivo),
    onSuccess: () => hecho('aud.sc_copia_descartada'), onError: e => toast.error(extractErr(e)),
  })
  const pedirDescarte = async (c: CopiaSinConexion) => {
    const motivo = await pedirTexto({ title: t('aud.sc_descartar_copia'), message: t('aud.sc_descartar_copia_ayuda'), label: t('aud.motivo'),
      multiline: true, required: true, danger: true })
    if (motivo) descartar.mutate({ id: c.id, motivo })
  }
  return (
    <div className="u-stack-12">
      <strong>{t('aud.sc_copias_servidor')}</strong>
      <Tabla<CopiaSinConexion> etiqueta={t('aud.sc_copias_servidor')} filas={copias} cargando={isLoading} claveDeFila={c => c.id}
        onFila={c => setVista(c)} vacio={{ icono: <CheckCheck />, titulo: t('aud.sc_sin_copias') }}
        columnas={[
          { key: 'recibida_en', label: t('aud.fecha'), cabeceraDeFila: true, render: (_v, c) => fmtDate(c.recibida_en) },
          { key: 'codigo', label: t('aud.codigo'), render: (_v, c) => c.codigo || '—' },
          { key: 'autor', label: t('aud.auditor'), render: (_v, c) => c.autor || '—' },
          { key: 'motivo', label: t('aud.sc_motivo'), render: (_v, c) => t(`aud.sc_motivo_${c.motivo}`) },
          { key: 'n', label: t('aud.sc_contenido'), render: (_v, c) => t('aud.sc_contenido_n', { r: c.respuestas.length, e: c.evidencias.length }) },
        ]} />
      {vista && (
        <Modal open size="lg" title={`${vista.codigo ?? ''} · ${t('aud.sc_copia')}`} subtitle={t(`aud.sc_motivo_${vista.motivo}`)} onClose={() => setVista(null)}>
          <div className="u-stack-12">
            <dl className="aud-datos">
              <dt>{t('aud.auditor')}</dt><dd>{vista.autor || '—'}</dd>
              <dt>{t('aud.sc_dispositivo')}</dt><dd>{vista.dispositivo || '—'}</dd>
              <dt>{t('aud.sc_capturado')}</dt><dd>{fmtDate(vista.capturado_desde)} – {fmtDate(vista.capturado_hasta)}</dd>
              <dt>{t('aud.sc_recibida')}</dt><dd>{fmtDate(vista.recibida_en)}</dd>
              <dt>{t('aud.estado')}</dt><dd><EstadoAud valor={vista.estado_auditoria_ahora} /></dd>
              {vista.bloqueada_por && (<><dt>{t('aud.sc_la_tenia')}</dt><dd>{vista.bloqueada_por}</dd></>)}
            </dl>
            <Tabla etiqueta={t('aud.sc_respuestas')} filas={vista.respuestas} claveDeFila={r => r.pregunta}
              columnas={[
                { key: 'pregunta', label: t('aud.sc_pregunta'), cabeceraDeFila: true },
                { key: 'valor', label: t('aud.sc_valor'), render: (_v, r) => r.na ? t('frm.resp_na') : JSON.stringify(r.valor ?? '') },
                { key: 'comentario', label: t('frm.comentario'), render: (_v, r) => r.comentario || '—' },
              ]} />
            {vista.evidencias.length > 0 && (
              <ul className="frm-lista">
                {vista.evidencias.map(e => (
                  <li key={e.local_id} className="frm-fila">
                    {e.document_id
                      ? <EnlaceBoton href={urlDeFicheroDeCopia(vista.id, e.document_id)} externo variant="secondary" size="sm" icon={<Eye />}>
                          {t(`frm.evidencia_${e.tipo}`)}{e.pregunta ? ` · ${e.pregunta}` : ''}</EnlaceBoton>
                      : <StatusBadge kind="warning" caps={false}>{t('aud.sc_fichero_sin_subir')}</StatusBadge>}
                  </li>))}
              </ul>)}
            <Aviso tono="info">{t('aud.sc_resolver_ayuda')}</Aviso>
            <PieDeModal>
              {vista.user_id === user?.id && (
                <Button loading={aplicar.isPending} onClick={() => aplicar.mutate(vista.id)}>{t('aud.sc_aplicar')}</Button>)}
              <Button variant="danger" loading={descartar.isPending} onClick={() => { void pedirDescarte(vista) }}>{t('aud.sc_descartar')}</Button>
              <EnlaceBoton to={`/auditorias/${vista.auditoria_id}`} variant="secondary">{t('aud.sc_ver_auditoria')}</EnlaceBoton>
            </PieDeModal>
          </div>
        </Modal>)}
    </div>
  )
}

function Configuracion() {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { data } = useQuery({ queryKey: CLAVES_AUD_SC.configuracion, queryFn: audScApi.configuracion })
  const [d, setD] = useState<Partial<PoliticaLocal> | null>(null)
  const actual = { ...(data ?? {}), ...(d ?? {}) } as Partial<PoliticaLocal>
  const set = (k: keyof PoliticaLocal, v: number | boolean) => setD(x => ({ ...(x ?? {}), [k]: v }))
  const guardar = useMutation({
    mutationFn: () => audScApi.guardarConfiguracion(d ?? {}),
    onSuccess: () => { void qc.invalidateQueries({ queryKey: CLAVES_AUD_SC.todo }); setD(null); toast.success(t('aud.guardado')) },
    onError: e => toast.error(extractErr(e)),
  })
  if (!data) return null
  const num = (k: 'dias_copia_local' | 'dias_descarga' | 'fotos_max' | 'foto_max_kb' | 'video_max_kb', min: number, max: number) => (
    <Input label={t(`aud.sc_cfg_${k}`)} type="number" min={min} max={max} value={actual[k] ?? ''} hint={t(`aud.sc_cfg_${k}_ayuda`)}
      onChange={e => set(k, Number(e.target.value || 0))} />)
  return (
    <Card>
      <div className="u-stack-12">
        <strong>{t('aud.sc_configuracion')}</strong>
        <div className="ui-rejilla-campos">
          {num('dias_copia_local', 1, 90)}
          {num('dias_descarga', 0, 60)}
          {num('fotos_max', 0, 100)}
          {num('foto_max_kb', 0, 51200)}
          {num('video_max_kb', 0, 512000)}
        </div>
        <Switch label={t('aud.sc_cfg_borrar_local_al_salir')} checked={!!actual.borrar_local_al_salir} onChange={v => set('borrar_local_al_salir', v)} />
        <Switch label={t('aud.sc_cfg_ubicacion_permitida')} checked={!!actual.ubicacion_permitida} onChange={v => set('ubicacion_permitida', v)} />
        <Aviso tono="info">{t('aud.sc_cfg_ayuda')}</Aviso>
        <div className="frm-fila">
          <Button disabled={!d} loading={guardar.isPending} onClick={() => guardar.mutate()}>{t('aud.pl_guardar')}</Button>
        </div>
      </div>
    </Card>
  )
}
