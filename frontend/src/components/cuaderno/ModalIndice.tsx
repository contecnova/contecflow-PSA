/**
 * «Incluir en el índice de búsqueda» de un cuaderno (F4 del gestor documental, 30-11-2026). Solo el dueño.
 *
 * Privado por defecto. Al activarlo, sus páginas aparecen en la búsqueda común (`/search`, Documentos) y en
 * las preguntas a los documentos, y solo para quien ya puede leerlas (el dueño y con quien lo comparta). Al
 * desactivarlo, salen del índice. `PATCH /notebook/notebooks/{id}` con `{en_indice}` (auditado).
 */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Aviso, Button, Modal, PieDeModal, Switch } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { cuadernoApi, CLAVES_CUADERNO } from '../../services/api/cuaderno'
import type { Cuaderno } from '../../services/api/cuaderno'

export default function ModalIndice({ cuaderno, onClose }: { cuaderno: Cuaderno; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [enIndice, setEnIndice] = useState(!!cuaderno.en_indice)
  const guardar = useMutation({
    mutationFn: () => cuadernoApi.editarCuaderno(cuaderno.id, { en_indice: enIndice }),
    onSuccess: r => {
      void qc.invalidateQueries({ queryKey: CLAVES_CUADERNO.arbol })
      toast.success(t(r?.en_indice ? 'cuaderno.indice_activado' : 'cuaderno.indice_desactivado'))
      onClose()
    },
    onError: e => toast.error(extractErr(e)),
  })
  return (
    <Modal open onClose={onClose} size="sm" cambiosSinGuardar={enIndice !== !!cuaderno.en_indice}
      title={t('cuaderno.indice_titulo', { nombre: cuaderno.title })}>
      <div className="u-stack-12">
        <Switch checked={enIndice} onChange={setEnIndice} label={t('cuaderno.incluir_en_indice')} ayuda={t('cuaderno.incluir_en_indice_ayuda')} />
        <Aviso tono="info">{t(enIndice ? 'cuaderno.indice_al_activar' : 'cuaderno.indice_al_desactivar')}</Aviso>
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button onClick={() => guardar.mutate()} loading={guardar.isPending} disabled={enIndice === !!cuaderno.en_indice}>{t('common.save')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
