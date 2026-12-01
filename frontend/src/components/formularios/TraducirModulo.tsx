/**
 * Traducir el cuestionario de un módulo con el traductor del motor (cierre de Auditorías F7, docs/AUDITORIAS.md
 * §16.8): plantillas de PIR, cuestionarios de ciclo de evaluación y campos adicionales de los formularios públicos.
 *
 * Rellena los textos que faltan en los idiomas de destino desde el idioma en que se escribieron (el de la empresa):
 * primero el catálogo local y, si se marca, el servicio de traducción de la empresa (canal del editor, con su
 * glosario, caché y tope de gasto). Es una PROPUESTA: el servidor no guarda nada; la pantalla la enseña en el
 * constructor común y la persona la revisa y la guarda por la ruta de su módulo. Solo kit.
 */
import { useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { Languages } from 'lucide-react'
import { Aviso, Button, GrupoDeOpciones, Modal, PieDeModal, Switch } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import type { Definicion } from '../../lib/formularios/evaluar'
import { IDIOMAS_FRM } from './comun'

export interface InformeDeTraduccionModulo {
  origen?: string
  servicio: string | null
  idiomas: Record<string, { catalogo: number; servicio: number; pendientes: number }>
}

export interface TraduccionModulo {
  definicion: Definicion
  informe: InformeDeTraduccionModulo
}

interface Props {
  /** Idioma en que están escritos los textos (el de la empresa); sin él, lo decide el servidor (el de la empresa). */
  origen?: string
  /** Llama a la ruta de traducción del módulo (no guarda). */
  alTraducir: (opciones: { idiomas: string[]; usar_servicio: boolean }) => Promise<TraduccionModulo>
  /** La definición con las traducciones propuestas (la pantalla la pone en el constructor). */
  onDefinicion: (definicion: Definicion) => void
  onClose: () => void
}

export default function TraducirModulo({ origen, alTraducir, onDefinicion, onClose }: Props) {
  const t = useAppT()
  const toast = useToast()
  const destinos = IDIOMAS_FRM.filter(i => i !== origen)
  const [desde, setDesde] = useState<string | undefined>(origen)
  const [idiomas, setIdiomas] = useState<string[]>([...destinos])
  const [servicio, setServicio] = useState(false)
  const [informe, setInforme] = useState<InformeDeTraduccionModulo | null>(null)
  const traducir = useMutation({
    mutationFn: () => alTraducir({ idiomas, usar_servicio: servicio }),
    onSuccess: r => { setInforme(r.informe); if (r.informe.origen) setDesde(r.informe.origen); onDefinicion(r.definicion) },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Modal open title={t('frm.traducir')}
      subtitle={desde ? t('frm.traducir_modulo_ayuda', { idioma: desde.toUpperCase() }) : t('frm.traducir_modulo_ayuda_sin_idioma')}
      onClose={onClose} size="md">
      <div className="u-stack-12">
        <GrupoDeOpciones tipo="checkbox" forma="fila" leyenda={t('frm.idiomas_destino')} valor={idiomas} onChange={setIdiomas}
          opciones={destinos.map(i => ({ valor: i, titulo: i.toUpperCase() }))} />
        <Switch label={t('frm.usar_servicio')} ayuda={t('frm.usar_servicio_ayuda')} checked={servicio} onChange={setServicio} />
        {informe && (
          <Aviso tono={Object.values(informe.idiomas).some(c => c.pendientes > 0) ? 'aviso' : 'exito'}
            titulo={t('frm.traduccion_propuesta')}>
            <ul className="frm-lista">
              {Object.entries(informe.idiomas).map(([i, c]) => (
                <li key={i}>{t('frm.traduccion_linea', { idioma: i.toUpperCase(), catalogo: c.catalogo, servicio: c.servicio, pendientes: c.pendientes })}</li>))}
            </ul>
            {informe.servicio && <span className="frm-apagado">{t('frm.servicio_estado', { motivo: informe.servicio })}</span>}
          </Aviso>)}
        <PieDeModal>
          <Button icon={<Languages />} disabled={idiomas.length === 0} loading={traducir.isPending} onClick={() => traducir.mutate()}>
            {t('frm.traducir')}</Button>
          <Button variant="secondary" onClick={onClose}>{t('frm.cerrar')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
