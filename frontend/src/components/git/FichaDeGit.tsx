/**
 * Ficha de un pull request o de un despliegue (PENDIENTE 88): todo lo que se sabe de él, sus enlaces (repositorio,
 * despliegue, tarea, proyecto) y, a quien gestiona tareas, con qué tarea va. Lo demás lo escribe el repositorio.
 */
import { useState } from 'react'
import { useMutation, useQueryClient } from '@tanstack/react-query'
import { ExternalLink, Link2 } from 'lucide-react'
import { gitApi } from '../../services/api'
import type { Despliegue, PullRequest } from '../../services/api/tipos-proyectos'
import { Button, Input } from '../ui'
import { Drawer } from '../ui/Drawer'
import { DatosDeFicha, SeccionDeFicha, type DatoDeFicha } from '../ui/FichaLateral'
import EnlaceAFicha from '../fichas/EnlaceAFicha'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { useAppT } from '../../i18n/AppLangContext'
import { extractErr, fmtDateTime } from '../../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../../constants/errors'
import { sanitizeUrl } from '../../utils/security'
import { EstadoDeDespliegueGit, EstadoDePr } from './EstadosDeGit'

const NOMBRE_DE_PROVEEDOR: Record<string, string> = { github: 'GitHub', gitlab: 'GitLab', gitea: 'Gitea' }

type Props = { onClose: () => void } & ({ tipo: 'pr'; fila: PullRequest } | { tipo: 'despliegue'; fila: Despliegue })

export default function FichaDeGit({ onClose, ...resto }: Props) {
  const t = useAppT()
  const { fila } = resto
  const titulo = resto.tipo === 'pr' ? `#${resto.fila.pr_number} ${resto.fila.pr_title ?? ''}`.trim() : t('git_integration.ficha_despliegue')
  const enlace = (url: string | null | undefined, texto: string) => url
    ? <a href={sanitizeUrl(url)} target="_blank" rel="noreferrer" className="ficha-enlace">{texto} <ExternalLink size={12} aria-hidden /></a> : null

  const datos: DatoDeFicha[] = resto.tipo === 'pr' ? [
    { clave: 'estado', etiqueta: t('git_integration.col_status'), valor: <EstadoDePr status={resto.fila.status} /> },
    { clave: 'repo', etiqueta: t('git_integration.col_repo'), valor: fila.repo_full_name },
    { clave: 'autor', etiqueta: t('git_integration.col_author'), valor: resto.fila.author_login },
    { clave: 'rama', etiqueta: t('git_integration.ramas'), valor: [resto.fila.source_branch, resto.fila.target_branch].filter(Boolean).join(' → ') },
    { clave: 'alta', etiqueta: t('git_integration.recibido'), valor: fmtDateTime(fila.created_at) },
    { clave: 'fusion', etiqueta: t('git_integration.fusionado'), valor: resto.fila.merged_at && fmtDateTime(resto.fila.merged_at) },
    { clave: 'cierre', etiqueta: t('git_integration.cerrado'), valor: resto.fila.closed_at && fmtDateTime(resto.fila.closed_at) },
    { clave: 'enlace', etiqueta: t('git_integration.en_el_repositorio'), valor: enlace(resto.fila.pr_url, t('git_integration.abrir_pr', { n: resto.fila.pr_number })) },
  ] : [
    { clave: 'estado', etiqueta: t('git_integration.col_status'), valor: <EstadoDeDespliegueGit status={resto.fila.status} /> },
    { clave: 'repo', etiqueta: t('git_integration.col_repo'), valor: fila.repo_full_name },
    { clave: 'entorno', etiqueta: t('git_integration.col_env'), valor: resto.fila.environment || t('git_integration.env_production') },
    { clave: 'version', etiqueta: t('git_integration.version_desplegada'), valor: resto.fila.sha && <span className="ds-codigo">{resto.fila.sha}</span> },
    { clave: 'pr', etiqueta: t('git_integration.pr_de_origen'), valor: resto.fila.pr_number && (enlace(resto.fila.pr_url, `#${resto.fila.pr_number} ${resto.fila.pr_title ?? ''}`) ?? `#${resto.fila.pr_number}`) },
    { clave: 'desplegado', etiqueta: t('git_integration.col_deployed'), valor: resto.fila.deployed_at && fmtDateTime(resto.fila.deployed_at) },
    { clave: 'recibido', etiqueta: t('git_integration.recibido'), valor: fmtDateTime(fila.created_at) },
    { clave: 'enlace', etiqueta: t('git_integration.registro_del_despliegue'), valor: enlace(resto.fila.deploy_url, t('git_integration.abrir_despliegue')) },
  ]
  return (
    <Drawer open onClose={onClose} ariaLabel={titulo} size="lg">
      <div className="ds-ficha">
        <header className="ds-row-between ds-ficha__cabecera">
          <h2 className="ds-ficha__titulo">{titulo}</h2>
          <Button size="sm" variant="ghost" onClick={onClose} data-cierra-dialogo="">{t('common.close')}</Button>
        </header>
        <div className="ds-ficha__cuerpo ds-stack-lg">
          <DatosDeFicha datos={[{ clave: 'proveedor', etiqueta: t('git_integration.proveedor'), valor: NOMBRE_DE_PROVEEDOR[fila.provider] ?? fila.provider }, ...datos].filter(d => d.valor)} />
          <SeccionDeFicha titulo={t('git_integration.trabajo_enlazado')}>
            <DatosDeFicha datos={[
              { clave: 'proyecto', etiqueta: t('uikit.etiqueta_proyecto'), valor: <EnlaceAFicha tipo="proyecto" id={fila.project_id} codigo={fila.project_code} nombre={fila.project_name} /> },
              { clave: 'tarea', etiqueta: t('git_integration.col_task'), valor: <EnlaceAFicha tipo="tarea" id={fila.task_code ? fila.task_id : null} codigo={fila.task_code} nombre={fila.task_title} /> },
            ]} />
            <EnlazarConTarea tipo={resto.tipo} fila={fila} onHecho={onClose} />
          </SeccionDeFicha>
        </div>
      </div>
    </Drawer>
  )
}

function EnlazarConTarea({ tipo, fila, onHecho }: { tipo: 'pr' | 'despliegue'; fila: PullRequest | Despliegue; onHecho: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const { puede } = useAuth()
  const [codigo, setCodigo] = useState(fila.task_code ?? '')
  const guardar = useMutation({
    mutationFn: async (c: string | null) => { await (tipo === 'pr' ? gitApi.enlazarPr(fila.id, c) : gitApi.enlazarDespliegue(fila.id, c)) },
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['git'] }); toast.success(t('git_integration.enlace_guardado')); onHecho() },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  if (!puede('tareas.gestionar')) return null
  const limpio = codigo.trim()
  return (
    <form className="u-stack-10" onSubmit={e => { e.preventDefault(); guardar.mutate(limpio || null) }}>
      <Input label={t('git_integration.codigo_de_la_tarea')} value={codigo} onChange={e => setCodigo(e.target.value)} placeholder="TSK-00042"
        hint={t('git_integration.codigo_de_la_tarea_ayuda')} />
      <div className="u-actions-10">
        <Button type="submit" variant="secondary" icon={<Link2 />} loading={guardar.isPending} disabled={limpio === (fila.task_code ?? '')}>
          {t(limpio || !fila.task_code ? 'git_integration.enlazar' : 'git_integration.quitar_enlace')}
        </Button>
      </div>
    </form>
  )
}
