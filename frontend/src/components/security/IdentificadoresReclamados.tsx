/**
 * Identificadores reclamables de la empresa (29-11-2026, docs/seguridad/multitenant.md §6.1).
 *
 * Dirección de soporte, workspace de Slack, tenant de Teams, números de Twilio y
 * WhatsApp y dominio propio del portal enrutan datos hacia una empresa. Aquí se ve
 * cada uno con su verificación de propiedad y, si otra empresa declara el mismo
 * valor, el aviso con a quién se entrega hoy (a esta, a la otra o a ninguna).
 * Botón «Verificar» según el método: código por correo, código para escribir al
 * bot, consulta al proveedor o registro TXT.
 */
import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import api from '../../services/api'
import { useAppLang } from '../../i18n/AppLangContext'
import { useToast } from '../../context/ToastContext'
import { useConfirm } from '../../context/ConfirmContext'
import { extractErr } from '../../utils/helpers'
import { Aviso, Badge, Button, EmptyState } from '../ui'

interface Identificador {
  espacio: string
  valor: string
  metodo: 'correo' | 'bot' | 'proveedor' | 'dns'
  verificado: boolean
  en_conflicto: boolean
  entrega: 'esta' | 'otra' | 'ninguna'
}

interface Resultado {
  tipo: string
  datos?: { orden?: string; registro?: string; valor?: string }
}

interface Pendiente {
  espacio: string
  texto: string
}

export default function IdentificadoresReclamados() {
  const { t } = useAppLang()
  const toast = useToast()
  const qc = useQueryClient()
  const { pedirTexto } = useConfirm()
  const [pendiente, setPendiente] = useState<Pendiente | null>(null)
  const { data: lista = [] } = useQuery({
    queryKey: ['identificadores-reclamables'],
    queryFn: () => api.get('/identidad-externa/identificadores').then(r => (r.data?.items ?? []) as Identificador[]),
  })
  const refrescar = () => qc.invalidateQueries({ queryKey: ['identificadores-reclamables'] })

  const { mutate: verificar, isPending } = useMutation({
    mutationFn: async (it: Identificador): Promise<Resultado> => {
      if (it.metodo === 'dns' && pendiente?.espacio === it.espacio) {
        return { tipo: 'dns_ok', datos: (await api.post('/identidad-externa/identificadores/dominio_portal/comprobar', { valor: it.valor })).data }
      }
      const r = await api.post(`/identidad-externa/identificadores/${it.espacio}/verificar`, { valor: it.valor })
      const datos = r.data?.data ?? r.data
      if (it.metodo === 'correo') {
        const codigo = await pedirTexto({ message: t('identificadores.pide_codigo_correo', { valor: it.valor }), required: true })
        if (!codigo) return { tipo: 'cancelado' }
        await api.post(`/identidad-externa/identificadores/${it.espacio}/confirmar`, { codigo })
        return { tipo: 'verificado' }
      }
      return { tipo: it.metodo, datos }
    },
    onSuccess: (res, it) => {
      if (res.tipo === 'bot') {
        setPendiente({ espacio: it.espacio, texto: t('identificadores.escribe_al_bot', { orden: res.datos?.orden ?? '' }) })
      } else if (res.tipo === 'dns') {
        setPendiente({ espacio: it.espacio, texto: t('identificadores.anade_txt', { registro: res.datos?.registro ?? '', valor: res.datos?.valor ?? '' }) })
      } else if (res.tipo !== 'cancelado') {
        setPendiente(null)
        toast.success(t('identificadores.verificado'))
      }
      refrescar()
    },
    onError: (e: unknown) => toast.error(extractErr(e, t('identificadores.error'))),
  })

  const conflictos = lista.filter(i => i.en_conflicto)
  return (
    <div className="u-stack-12">
      <div>
        <div className="u-text1-sm-600">{t('identificadores.titulo')}</div>
        <div className="u-text2-sm">{t('identificadores.desc')}</div>
      </div>
      {conflictos.length > 0 && (
        <Aviso tono="peligro" titulo={t('identificadores.hay_conflictos')}>
          <ul className="u-stack-6">
            {conflictos.map(c => (
              <li key={`${c.espacio}:${c.valor}`}>
                {t(`identificadores.espacio_${c.espacio}`, c.espacio)} «{c.valor}» — {t(`identificadores.entrega_${c.entrega}`)}
              </li>
            ))}
          </ul>
        </Aviso>
      )}
      {pendiente && <Aviso tono="info">{pendiente.texto}</Aviso>}
      {lista.length === 0 && <EmptyState compacto title={t('identificadores.ninguno')} />}
      <ul className="u-stack-8">
        {lista.map(it => (
          <li key={`${it.espacio}:${it.valor}`} className="u-row-8">
            <span className="u-flex1">
              {t(`identificadores.espacio_${it.espacio}`, it.espacio)}: <strong>{it.valor}</strong>
            </span>
            {it.verificado
              ? <Badge tono="success">{t('identificadores.estado_verificado')}</Badge>
              : <Badge tono="warning">{t('identificadores.estado_sin_verificar')}</Badge>}
            {!it.verificado && (
              <Button variant="secondary" size="sm" loading={isPending} onClick={() => verificar(it)}>
                {it.metodo === 'dns' && pendiente?.espacio === it.espacio ? t('identificadores.comprobar') : t('identificadores.verificar')}
              </Button>
            )}
          </li>
        ))}
      </ul>
    </div>
  )
}
