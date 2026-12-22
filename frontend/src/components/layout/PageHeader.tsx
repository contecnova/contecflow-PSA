import type { CSSProperties, ReactNode } from 'react'
import { useToast } from '../../context/ToastContext'
import { downloadBlob } from '../../utils/helpers'
import { FileSpreadsheet } from 'lucide-react'
import './PageHeader.css'
import { useTextoUi } from '../ui/useTextoUi'
import { Button, Pulsable } from '../ui'
import { usePaginaIncrustada } from './incrustacion'

interface ExtractedTable {
  headers: string[]
  rows: string[][]
}

function isVisible(el: Element | null): boolean {
  if (!el) return false
  const style = window.getComputedStyle(el as Element)
  return style.display !== 'none' && style.visibility !== 'hidden' && style.opacity !== '0'
}

function toCellText(node: Element | null): string {
  if (!node) return ''
  const clone = node.cloneNode(true) as Element
  clone.querySelectorAll('button,input,select,textarea,svg,img,[aria-hidden="true"],[role="button"]').forEach(el => el.remove())
  return (clone?.textContent || '')
    .replace(/\s+/g, ' ')
    // Los caracteres de esta clase son ESPACIOS IRREGULARES a proposito: es el
    // saneador que normaliza NBSP y caracteres de ancho cero a un espacio normal.
    // eslint-disable-next-line no-irregular-whitespace
    .replace(/[   ]/g, ' ')
    .trim()
}

function escapeHtml(value: unknown): string {
  return String(value)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
}

function buildXlsFromMatrix(headers: string[], rows: string[][], sheetName: string): string {
  const headerRow = headers.map(h => `<th>${escapeHtml(h)}</th>`).join('')
  const bodyRows = rows.map(r => `<tr>${r.map(c => `<td>${escapeHtml(c)}</td>`).join('')}</tr>`).join('')
  return `<!doctype html><html><head><meta charset="utf-8"></head><body><table data-sheet="${escapeHtml(sheetName)}"><thead><tr>${headerRow}</tr></thead><tbody>${bodyRows}</tbody></table></body></html>`
}

function downloadXlsFile(filename: string, content: string): void {
  const blob = new Blob([content], { type: 'application/vnd.ms-excel;charset=utf-8;' })
  downloadBlob(blob, filename)
}

function extractFromHtmlTable(root: Element): ExtractedTable | null {
  const tables: HTMLTableElement[] = root.tagName === 'TABLE'
    ? [root as HTMLTableElement]
    : [...root.querySelectorAll('table')] as HTMLTableElement[]
  let best: { table: HTMLTableElement; rows: HTMLTableRowElement[]; score: number } | null = null
  for (const table of tables) {
    if (!isVisible(table)) continue
    const rows = [...table.querySelectorAll('tbody tr')] as HTMLTableRowElement[]
    const headerCount = table.querySelectorAll('thead th').length
    const score = rows.length > 0 ? rows.length : (headerCount > 0 ? 1 : 0)
    if (score === 0) continue
    if (!best || score > best.score) {
      best = { table, rows, score }
    }
  }
  if (!best) return null
  const headers = [...best.table.querySelectorAll('thead th')].map(toCellText).filter(Boolean)
  const dataRows: string[][] = best.rows
    .map(tr => [...tr.querySelectorAll('td,th')].map(toCellText))
    .filter(r => r.some(Boolean))
  if (headers.length === 0 && dataRows.length > 0) {
    const fallbackHeaders = dataRows[0].map((_, i) => `Columna ${i + 1}`)
    return { headers: fallbackHeaders, rows: dataRows }
  }
  if (headers.length > 0) return { headers, rows: dataRows }
  return null
}

function extractFromGridList(root: Element): ExtractedTable | null {
  const containers: Element[] = root.tagName === 'DIV'
    ? [root, ...root.querySelectorAll('div')]
    : [...root.querySelectorAll('div')]
  let best: ExtractedTable | null = null
  for (const container of containers) {
    if (!isVisible(container)) continue
    const children = [...container.children]
    const gridRows = children.filter(ch => ch.tagName === 'DIV' && (ch.getAttribute('style') || '').includes('grid-template-columns'))
    if (gridRows.length < 2) continue
    const header = [...gridRows[0].children].map(toCellText).filter(Boolean)
    const rows = gridRows.slice(1)
      .map(r => [...r.children].map(toCellText))
      .filter(r => r.some(Boolean))
      .map(r => {
        // Trim trailing empty action columns to keep exported files usable.
        let end = r.length
        while (end > 0 && !r[end - 1]) end -= 1
        return r.slice(0, Math.max(end, header.length))
      })
    if (header.length < 2 || rows.length === 0) continue
    if (!best || rows.length > best.rows.length) best = { headers: header, rows }
  }
  return best
}

function extractFromCardList(root: Element): ExtractedTable | null {
  const containers: Element[] = root.tagName === 'DIV'
    ? [root, ...root.querySelectorAll('div')]
    : [...root.querySelectorAll('div')]
  let best: ExtractedTable | null = null
  for (const container of containers) {
    if (!isVisible(container)) continue
    const children = [...container.children].filter(ch => ch.tagName === 'DIV' && isVisible(ch))
    if (children.length < 2) continue

    const rows: string[][] = children
      .map(ch => toCellText(ch))
      .filter(Boolean)
      .map(text => [text])

    if (rows.length < 2) continue
    if (!best || rows.length > best.rows.length) {
      best = { headers: ['Detalle'], rows }
    }
  }
  return best
}

function resolveExportRoot(root: Element, targetSelector?: string): Element {
  if (targetSelector) {
    const explicit = root.querySelector(targetSelector)
    if (explicit && isVisible(explicit)) return explicit
  }
  const marked = [...root.querySelectorAll('[data-export-table]')].find(isVisible)
  if (marked) return marked
  return root
}

interface ExportOptions {
  targetSelector?: string
  filePrefix?: string
}

function exportVisibleListToExcel({ targetSelector, filePrefix }: ExportOptions = {}): boolean {
  const root = (document.querySelector('.page-content') as Element | null) || document.body
  const exportRoot = resolveExportRoot(root, targetSelector)
  const data = extractFromHtmlTable(exportRoot) || extractFromGridList(exportRoot) || extractFromCardList(exportRoot)
  if (!data || !data.headers?.length) return false

  const sheetName = document.title || 'Listado'
  const content = buildXlsFromMatrix(data.headers, data.rows, sheetName)
  const dateSuffix = new Date().toISOString().slice(0, 10)
  const baseTitle = filePrefix || sheetName || 'listado'
  const safeTitle = baseTitle.toLowerCase().replace(/[^a-z0-9_-]+/g, '_').replace(/^_+|_+$/g, '') || 'listado'
  downloadXlsFile(`${safeTitle}_${dateSuffix}.xls`, content)
  return true
}

interface AutoListExportButtonProps {
  exportTargetSelector?: string
  exportFilePrefix?: string
}

function AutoListExportButton({ exportTargetSelector, exportFilePrefix }: AutoListExportButtonProps) {
  const toast = useToast()
  const t = useTextoUi()
  return (
    // Paso 4 (24-11-2026): botón secundario del kit, del tamaño de la cabecera (antes un Pulsable con clase propia).
    <Button
      variant="secondary"
      icon={<FileSpreadsheet aria-hidden />}
      onClick={() => {
        const ok = exportVisibleListToExcel({ targetSelector: exportTargetSelector, filePrefix: exportFilePrefix })
        if (!ok) toast.error(t('layoutshell.nada_que_exportar'))
      }}
      title={t('layoutshell.exportar_lista_excel')}
    >
      {t('layoutshell.exportar_excel')}
    </Button>
  )
}

export interface BreadcrumbCrumb {
  label: string
  onClick?: () => void
}

export interface MetaItem {
  icon?: ReactNode
  value?: ReactNode
  label?: ReactNode
  color?: string
}

interface PageHeaderProps {
  title?: ReactNode
  subtitle?: ReactNode
  actions?: ReactNode
  breadcrumb?: BreadcrumbCrumb[]
  meta?: MetaItem[]
  icon?: ReactNode
  sticky?: boolean
  showListExport?: boolean
  exportTargetSelector?: string
  exportFilePrefix?: string
}

/**
 * PageHeader — Cabecera de página consistente con icono, título, breadcrumb, acciones y métricas.
 * Props: title, subtitle, icon, actions, meta, breadcrumb, sticky (fija al scroll).
 * Toda pantalla del operador la usa dentro de `PageShell` (o `<Page>`); dentro de otra pantalla
 * (Configuración o una pestaña) se adapta sola con `PaginaIncrustada` (incrustacion.ts).
 * Regla: docs/GUIA_DE_DISENO.md §7.1. Vigilante: `paginaSinCabecera` / `h1AMano` (kit_pendientes).
 */
export default function PageHeader({
  title,
  subtitle,
  actions,
  breadcrumb,
  meta,
  icon,
  sticky = false,
  showListExport = true,
  exportTargetSelector,
  exportFilePrefix,
}: PageHeaderProps) {
  // 24-11-2026 (paso 1 de estabilidad de diseño): página incrustada en Configuración o en una
  // pestaña (incrustacion.ts). No repite la cabecera de página: título de sección del contenedor
  // (h2) o, si el contenedor ya la nombra, solo la barra de acciones. Sin migas ni cabecera fija.
  const incrustacion = usePaginaIncrustada()
  const incrustada = incrustacion !== null
  const exportar = showListExport && <AutoListExportButton exportTargetSelector={exportTargetSelector} exportFilePrefix={exportFilePrefix} />
  const metas = meta && meta.length > 0 && meta.map((m, i) => (
    <div key={i} className="pagehead-fila-migas">
      {m.icon && <span className="pagehead-icono-miga">{m.icon}</span>}
      <span className="page-header-icono-coloreado" style={{ '--page-header-color': m.color || 'var(--text-2)' } as CSSProperties}>{m.value}</span>
      {m.label && <span className="u-text3">{m.label}</span>}
    </div>
  ))
  if (incrustacion && !incrustacion.titulo) {
    if (!actions && !exportar && !metas) return null
    return (
      <div className="pagehead-barra">
        {metas && <div className="pagehead-fila-metadatos page-header-descripcion-sin-sangria pagehead-barra__meta">{metas}</div>}
        <div className="pagehead-acciones pagehead-barra__acciones">
          {actions}
          {exportar}
        </div>
      </div>
    )
  }
  // En Configuración: el título y la descripción son los de la sección (los mismos que la navegación).
  const titulo = incrustacion ? incrustacion.titulo : title
  const subtitulo = incrustacion ? incrustacion.descripcion : subtitle
  const migas = incrustacion ? undefined : breadcrumb
  const Titulo = incrustada ? 'h2' : 'h1'
  return (
    <div className={`${sticky && !incrustada ? 'sticky-top sticky-top--shadow' : ''} pagehead-cabecera ${sticky && !incrustada ? 'page-header-con-aire-superior' : 'page-header-sin-aire-superior'}${incrustada ? ' pagehead--incrustada' : ''}`}>
      {/* Breadcrumb */}
      {migas && (
        <div className="pagehead-envoltorio">
          {migas.map((crumb, i) => (
            <span key={i} className="u-row-center-6">
              {i > 0 && <span className="pagehead-separador-miga">›</span>}
              {crumb.onClick ? (
                <Pulsable className={`pagehead-miga ${i === migas.length - 1 ? 'page-header-miga-inactiva' : 'page-header-miga-activa'}`} onClick={crumb.onClick}>{crumb.label}</Pulsable>
              ) : (
                <span className={`pagehead-texto-miga ${i === migas.length - 1 ? 'page-header-miga-inactiva' : 'page-header-miga-activa'}`}>{crumb.label}</span>
              )}
            </span>
          ))}
        </div>
      )}

      {/* Título + acciones */}
      {/* Revisión 2026-11: en pantallas estrechas las acciones bajan de línea
          en vez de salirse (medido en /cmdb a 390 px: +346 px de desborde). */}
      <div className="pagehead-fila-principal">
        <div className="pagehead-bloque-titulo">
          <div className="u-row-center-10">
            {icon && (
              <div className="pagehead-icono-cabecera">
                {icon}
              </div>
            )}
            <Titulo className="pagehead-titulo">
              {titulo}
            </Titulo>
          </div>
          {subtitulo && (
            <p className={`pagehead-descripcion ${icon ? 'page-header-descripcion-con-sangria' : 'page-header-descripcion-sin-sangria'}`}>
              {subtitulo}
            </p>
          )}
          {/* Meta tags */}
          {metas && (
            <div className={`pagehead-fila-metadatos ${icon ? 'page-header-descripcion-con-sangria' : 'page-header-descripcion-sin-sangria'}`}>
              {metas}
            </div>
          )}
        </div>
        {/* Actions slot */}
        {(actions || exportar) && (
          <div className="pagehead-acciones">
            {actions}
            {exportar}
          </div>
        )}
      </div>
    </div>
  )
}
