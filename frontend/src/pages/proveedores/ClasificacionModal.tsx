/**
 * Editar la clasificación de un proveedor (19-11-2026): tipo, modos, responsable
 * interno, datos de ficha y GRC (acceso a datos, sistemas, formación).
 * D-19 (01-12-2026, migración 255): ficha única de tercero. Los roles (subcontrata,
 * fabricante, certificación, proveedor) y los datos de fabricante (antes en otro
 * maestro de ALM enlazado) se editan aquí. `PATCH /suppliers/{id}/classification`.
 */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { Button, Checkbox, GrupoDeOpciones, Input, Modal, PieDeModal, Select, useErroresDeCampo } from '../../components/ui'
import { usePersonasInternas } from '../../components/externos/FormularioDeExterno'
import { etiquetaDePersona } from '../../components/ui/MarcaExterno'
import { proveedoresApi } from '../../services/api/proveedores'
import type {
  CategoriaDeFabricante, ClasificacionIn, ModoDeRelacion, RolDeTercero, TipoDeProveedor,
} from '../../services/api/tipos-proveedores'
import { ROLES_DE_TERCERO } from '../../services/api/tipos-proveedores'
import type { Subcontratista } from '../../services/api/tipos-alm'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { extractErr } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { TIPOS, texto } from './logica'
import { etiquetaDe, useT } from './comunes'
import { ModosDeRelacion } from './AltaDeProveedor'

/** Mismos valores que `proveedores.tipos.ROLES` y `CATEGORIAS_DE_FABRICANTE` (servidor). */
const CATEGORIAS: CategoriaDeFabricante[] = ['software', 'hardware', 'saas', 'cloud', 'telecom', 'consulting', 'other']

export default function ClasificacionModal({ sub, onClose }: { sub: Subcontratista; onClose: () => void }) {
  const t = useT()
  const tApp = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const campos = useErroresDeCampo()
  const { personas } = usePersonasInternas()
  const [f, setF] = useState({
    kind: (sub.kind || 'company') as TipoDeProveedor,
    engagement_modes: (sub.engagement_modes || []) as ModoDeRelacion[],
    internal_owner_id: texto(sub.internal_owner_id),
    roles: (sub.roles && sub.roles.length ? sub.roles : ['subcontrata']) as RolDeTercero[],
    category: texto(sub.category),
    support_email: texto(sub.support_email),
    support_phone: texto(sub.support_phone),
    support_url: texto(sub.support_url),
    account_manager: texto(sub.account_manager),
    account_number: texto(sub.account_number),
    legal_name: texto(sub.legal_name),
    website: texto(sub.website),
    address: texto(sub.address),
    training_enabled: !!sub.training_enabled,
    data_access: !!sub.data_access,
    data_categories: texto(sub.data_categories),
    systems_access: texto(sub.systems_access),
  })
  const esFabricante = f.roles.includes('fabricante')
  const esSubcontrata = f.roles.includes('subcontrata')
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => { campos.limpiar(k); setF(x => ({ ...x, [k]: e.target.value })) }

  const guardar = useMutation({
    onMutate: () => campos.limpiar(),
    mutationFn: () => {
      const d: ClasificacionIn = {
        ...f,
        internal_owner_id: f.internal_owner_id || null,
        category: (f.category || null) as CategoriaDeFabricante | null,
        support_email: f.support_email.trim() || null,
        support_phone: f.support_phone.trim() || null,
        support_url: f.support_url.trim() || null,
        account_manager: f.account_manager.trim() || null,
        account_number: f.account_number.trim() || null,
        legal_name: f.legal_name.trim() || null,
        website: f.website.trim() || null,
        address: f.address.trim() || null,
        data_categories: f.data_categories.trim() || null,
        systems_access: f.systems_access.trim() || null,
      }
      return proveedoresApi.clasificar(sub.id, d)
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['subcontractors'] })
      qc.invalidateQueries({ queryKey: ['suppliers'] })
      qc.invalidateQueries({ queryKey: ['alm-vendors'] })
      toast.success(t('proveedores.clasificacion_guardada'))
      onClose()
    },
    onError: (e: unknown) => { if (!campos.recoger(e)) toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) },
  })

  return (
    <Modal open title={t('proveedores.editar_clasificacion')} subtitle={sub.name} onClose={onClose}>
      <div className="u-stack-8">
        <div className="ui-rejilla-campos">
          <Select label={t('proveedores.tipo')} value={f.kind} placeholder={false} onChange={set('kind')} error={campos.de('kind')}
            options={TIPOS.map(k => ({ value: k, label: etiquetaDe(t, 'tipo_', k) }))} />
          <Select label={t('externos.responsable_interno')} value={f.internal_owner_id} onChange={set('internal_owner_id')} error={campos.de('internal_owner_id')}
            placeholder={t('externos.elegir_responsable')}
            options={personas.map(p => ({ value: p.id, label: etiquetaDePersona(tApp, p) }))} />
          <Input label={t('proveedores.razon_social')} value={f.legal_name} onChange={set('legal_name')} error={campos.de('legal_name')} />
          <Input label={t('proveedores.web')} value={f.website} onChange={set('website')} error={campos.de('website')} />
          <Input className="ui-rejilla-campos__ancho" label={t('proveedores.direccion')} value={f.address} onChange={set('address')} error={campos.de('address')} />
        </div>
        <GrupoDeOpciones tipo="checkbox" forma="lista" leyenda={t('proveedores.roles')} valor={f.roles}
          onChange={v => setF(x => ({ ...x, roles: v as RolDeTercero[] }))}
          opciones={ROLES_DE_TERCERO.map(rol => ({ valor: rol, titulo: etiquetaDe(t, 'rol_', rol), ayuda: t(`proveedores.rol_${rol}_d`) }))} />
        {campos.de('roles') && <div className="u-field-error">{campos.de('roles')}</div>}
        {esFabricante && (
          <div className="ui-rejilla-campos">
            <Select label={t('proveedores.categoria_fabricante')} value={f.category} onChange={set('category')} error={campos.de('category')}
              placeholder={t('proveedores.sin_categoria')}
              options={CATEGORIAS.map(c => ({ value: c, label: tApp(`alm.vendor_cat_${c}`) }))} />
            <Input label={t('proveedores.numero_de_cliente')} value={f.account_number} onChange={set('account_number')} error={campos.de('account_number')} />
            <Input label={t('proveedores.gestor_de_cuenta')} value={f.account_manager} onChange={set('account_manager')} error={campos.de('account_manager')} />
            <Input label={t('proveedores.correo_de_soporte')} value={f.support_email} onChange={set('support_email')} error={campos.de('support_email')} />
            <Input label={t('proveedores.telefono_de_soporte')} value={f.support_phone} onChange={set('support_phone')} error={campos.de('support_phone')} />
            <Input label={t('proveedores.web_de_soporte')} value={f.support_url} onChange={set('support_url')} error={campos.de('support_url')} />
          </div>
        )}
        {f.kind === 'company' && esSubcontrata && (
          <ModosDeRelacion valor={f.engagement_modes} onChange={m => setF(x => ({ ...x, engagement_modes: m }))} />
        )}
        <Checkbox checked={f.training_enabled} onChange={v => setF(x => ({ ...x, training_enabled: v }))} label={t('proveedores.formacion')} ayuda={t('proveedores.formacion_d')} />
        <Checkbox checked={f.data_access} onChange={v => setF(x => ({ ...x, data_access: v }))} label={t('proveedores.acceso_a_datos')} ayuda={t('proveedores.acceso_a_datos_d')} />
        {f.data_access && (
          <Input label={t('proveedores.categorias_de_datos')} value={f.data_categories} onChange={set('data_categories')} error={campos.de('data_categories')} />
        )}
        <Input label={t('proveedores.sistemas')} value={f.systems_access} onChange={set('systems_access')} error={campos.de('systems_access')} />
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button onClick={() => guardar.mutate()} loading={guardar.isPending}
            disabled={guardar.isPending || f.roles.length === 0
              || (f.kind === 'company' && esSubcontrata && f.engagement_modes.length === 0)}>{t('common.save')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}
