/**
 * Acción de un hallazgo (PENDIENTE 88): alta, lectura completa y corrección con el mismo formulario. Sirve a Auditorías
 * y a Certificaciones (misma ruta del servidor; las de Certificaciones no tienen clase ni método: `certificacion`).
 * La edita su responsable o quien gestiona; verificada ya no se toca.
 */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Pencil } from 'lucide-react'
import { Button, DateInput, Modal, PieDeModal, Select, SelectRico, Textarea } from '../ui'
import { DatosDeFicha, SeccionDeFicha } from '../ui/FichaLateral'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { extractErr, fmtDate } from '../../utils/helpers'
import { CLAVES_AUD, audApi } from '../../services/api/auditorias'
import type { AccionAud } from '../../services/api/auditorias'
import { CLAVES_CERT } from '../../services/api/certificaciones'
import { CamposDeCausa, VistaDeCausa, analisisDe, camposDeAnalisis } from './AnalisisDeCausa'
import { EstadoAud, useCatalogoAud, useOpcionesDePersonas } from './comun'

export interface HallazgoDeAccion { id: string; codigo: string; titulo: string; tipo: string; fecha_limite: string | null }
/** Lo que la ficha necesita: la de Auditorías entera o la de Certificaciones (sin clase, método ni análisis). */
export type AccionDeFicha = Pick<AccionAud, 'id' | 'analisis_causa' | 'plan' | 'responsable_id' | 'responsable' | 'fecha_limite'
  | 'estado' | 'tarea' | 'hecho' | 'verificado' | 'verificacion'>
  & Partial<Pick<AccionAud, 'clase' | 'metodo' | 'analisis' | 'hecho_en' | 'verificado_en' | 'verificar_el'>>

interface PropsDeFormulario {
  hallazgo: HallazgoDeAccion; accion?: AccionDeFicha; certificacion: boolean; onHecho: () => void; onCancelar: () => void
}

export function FormularioDeAccion({ hallazgo, accion, certificacion, onHecho, onCancelar }: PropsDeFormulario) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { puede } = useAuth()
  // Quien solo es responsable corrige su acción, pero no la reasigna (lo exige el servidor).
  const reasigna = certificacion || puede('auditorias.gestionar')
  const { data: catalogo } = useCatalogoAud()
  const personas = useOpcionesDePersonas(t('aud.sin_asignar'))
  const [clase, setClase] = useState(accion?.clase ?? (hallazgo.tipo === 'nc_mayor' ? 'contencion' : 'correctiva'))
  const [metodo, setMetodo] = useState(accion?.metodo ?? 'simple')
  const [analisis, setAnalisis] = useState(() => (accion
    ? camposDeAnalisis(accion.metodo ?? 'simple', accion.analisis ?? null, accion.analisis_causa) : {}))
  const [plan, setPlan] = useState(accion?.plan ?? '')
  const [responsable, setResponsable] = useState(accion?.responsable_id ?? '')
  const [fecha, setFecha] = useState((accion ? accion.fecha_limite : hallazgo.fecha_limite) ?? '')
  const datos = () => ({
    ...(certificacion ? {} : { clase, metodo, analisis: analisisDe(metodo, analisis) }),
    analisis_causa: analisis.causa || (certificacion && accion ? '' : null), plan, fecha_limite: fecha || null,
    ...(reasigna ? { responsable_id: responsable || null } : {}),
  })
  const guardar = useMutation({
    mutationFn: () => (accion ? audApi.editarAccion(accion.id, datos()) : audApi.crearAccion(hallazgo.id, datos())),
    onSuccess: r => {
      qc.invalidateQueries({ queryKey: CLAVES_AUD.todo })
      qc.invalidateQueries({ queryKey: CLAVES_CERT.todo })
      if (accion) toast.success(t('aud.guardado'))
      else toast.success(r.tarea ? t('cert.accion_con_tarea', { tarea: r.tarea.code }) : t('cert.accion_sin_tarea'))
      onHecho()
    },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <div className="u-stack-12">
      {!certificacion && (
        <div className="ui-rejilla-campos">
          <Select label={t('aud.clase')} value={clase} placeholder={false} onChange={e => setClase(e.target.value)}
            options={(catalogo?.clases_accion ?? ['correctiva']).map(c => ({ value: c, label: t(`aud.clase_${c}`) }))} />
          <Select label={t('aud.metodo')} value={metodo} placeholder={false} onChange={e => setMetodo(e.target.value)}
            options={(catalogo?.metodos ?? ['simple']).map(m => ({ value: m, label: t(`aud.metodo_${m}`) }))} />
        </div>)}
      <CamposDeCausa metodo={certificacion ? 'simple' : metodo} valores={analisis}
        onCambio={(k, v) => setAnalisis(x => ({ ...x, [k]: v }))} />
      <Textarea label={t('aud.plan')} rows={3} required value={plan} onChange={e => setPlan(e.target.value)} />
      <div className="ui-rejilla-campos">
        <SelectRico label={t('aud.responsable')} valor={responsable} onChange={setResponsable} opciones={personas} disabled={!reasigna} />
        <DateInput label={t('aud.fecha_limite')} value={fecha} onChange={e => setFecha(e.target.value)} />
      </div>
      <PieDeModal>
        <Button disabled={!plan.trim()} loading={guardar.isPending} onClick={() => guardar.mutate()}>
          {t(accion ? 'aud.guardar' : 'aud.crear')}</Button>
        <Button variant="secondary" onClick={onCancelar}>{t('aud.cancelar')}</Button>
      </PieDeModal>
    </div>
  )
}

export default function FichaDeAccion({ hallazgo, accion, certificacion = false, editable, onClose }: {
  hallazgo: HallazgoDeAccion; accion: AccionDeFicha; certificacion?: boolean; editable: boolean; onClose: () => void
}) {
  const t = useAppT()
  const [editando, setEditando] = useState(false)
  const metodo = accion.metodo ?? 'simple'
  const puedeEditar = editable && accion.estado !== 'verificada'
  return (
    <Modal open title={t('aud.accion_de', { codigo: hallazgo.codigo })} subtitle={hallazgo.titulo} onClose={onClose} size="lg">
      {editando
        ? <FormularioDeAccion hallazgo={hallazgo} accion={accion} certificacion={certificacion} onHecho={onClose}
            onCancelar={() => setEditando(false)} />
        : (
          <div className="u-stack-16">
            <p className="aud-texto">{accion.plan}</p>
            <DatosDeFicha datos={[
              { clave: 'estado', etiqueta: t('aud.estado'), valor: <EstadoAud valor={accion.estado} /> },
              ...(accion.clase ? [{ clave: 'clase', etiqueta: t('aud.clase'), valor: t(`aud.clase_${accion.clase}`) }] : []),
              { clave: 'responsable', etiqueta: t('aud.responsable'),
                valor: <EnlaceAFicha tipo="persona" id={accion.responsable_id} nombre={accion.responsable} /> },
              { clave: 'fecha', etiqueta: t('aud.fecha_limite'), valor: fmtDate(accion.fecha_limite) },
              { clave: 'tarea', etiqueta: t('cert.tarea'),
                valor: <EnlaceAFicha tipo="tarea" id={accion.tarea?.id} nombre={accion.tarea?.code} /> },
              ...(accion.hecho ? [{ clave: 'hecho', etiqueta: t('aud.hecha_por'),
                valor: `${accion.hecho}${accion.hecho_en ? ` · ${fmtDate(accion.hecho_en)}` : ''}` }] : []),
              ...(accion.verificado ? [{ clave: 'verificado', etiqueta: t('aud.verificada_por'),
                valor: `${accion.verificado}${accion.verificado_en ? ` · ${fmtDate(accion.verificado_en)}` : ''}` }] : []),
            ]} />
            <SeccionDeFicha titulo={metodo === 'simple' ? t('aud.analisis_causa') : `${t('aud.analisis_causa')} · ${t(`aud.metodo_${metodo}`)}`}>
              <VistaDeCausa metodo={metodo} valores={camposDeAnalisis(metodo, accion.analisis ?? null, accion.analisis_causa)} />
            </SeccionDeFicha>
            {accion.verificacion && (
              <SeccionDeFicha titulo={t('aud.verificacion')}><p className="aud-texto">{accion.verificacion}</p></SeccionDeFicha>)}
            {accion.estado === 'verificada' && <p className="frm-apagado">{t('aud.accion_verificada_no_se_edita')}</p>}
            <PieDeModal>
              {puedeEditar && <Button icon={<Pencil />} onClick={() => setEditando(true)}>{t('common.edit')}</Button>}
              <Button variant="secondary" onClick={onClose}>{t('common.close')}</Button>
            </PieDeModal>
          </div>)}
    </Modal>
  )
}
