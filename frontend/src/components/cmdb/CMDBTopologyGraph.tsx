/**
 * CMDBTopologyGraph — 2D SVG radial + 3D SVG (proyección en perspectiva) topology viewer.
 *
 * La vista 3D era un scatter3d de plotly (auditoría 2026-11, #31): la única
 * gráfica de plotly de la app, que arrastraba el paquete y su WebGL. Ahora es
 * SVG: mismas posiciones (esfera de Fibonacci por capa BFS), colores, tamaños,
 * rombo para el centro, etiquetas, tooltip y clic; se gira arrastrando.
 *
 * Props (acepta ambas formas de payload):
 *  - nodes: [{id, name, ci_type, is_root|is_center, criticality|status, depth?, hostname?}]
 *  - edges: [{source, target, relation_type|rel_type}]
 *  - onNodeClick: (node) => void
 *  - centerName: string
 */
import { useMemo, useState, useCallback, useRef } from 'react'
import type { CSSProperties, PointerEvent as ReactPointerEvent } from 'react'
import { useAppLang } from '../../i18n/AppLangContext'
import { Network } from 'lucide-react'
import { Button, EmptyState, Pulsable } from '../ui'
import { CI_TYPE_LUCIDE } from './iconosCi'
import './CMDBTopologyGraph.css'

export interface RawNode {
  [key: string]: unknown
  id: string
  name?: string
  ci_type?: string
  is_center?: boolean
  is_root?: boolean
  status?: string
  criticality?: string | null
  hostname?: string
  depth?: number
}
interface GraphNode extends RawNode {
  is_center: boolean
  status: string
}
export interface RawEdge {
  [key: string]: unknown
  source: string
  target: string
  rel_type?: string
  relation_type?: string
}
interface GraphEdge extends RawEdge {
  rel_type: string
}
type Pos2D = { x: number; y: number }
type Pos3D = { x: number; y: number; z: number }
type DistMap = Record<string, number>

/** Tipo y estado de un CI, traducidos con las claves de la CMDB (`cmdb.type_*`, `cmdb.st_*`). */
function useTextoCi() {
  const { t } = useAppLang()
  const etiqueta = (prefijo: string, valor?: string) => {
    if (!valor) return '—'
    const clave = `cmdb.${prefijo}${valor}`
    const texto = t(clave)
    return texto === clave ? valor : texto
  }
  return (n: { ci_type?: string; status?: string }) => `${etiqueta('type_', n.ci_type)} · ${etiqueta('st_', n.status)}`
}

// Estados de `CIStatus` (una sola CMDB desde 2026-11).
const STATUS_COLORS: Record<string, string> = {
  operational: 'var(--success)',
  degraded: 'var(--orange)',
  maintenance: 'var(--warning)',
  retired: 'var(--danger)',
}

// Color por criticidad (cuando el payload viene del endpoint SD CMDB)
const CRITICALITY_COLORS: Record<string, string> = {
  low:      'var(--success)',
  medium:   'var(--warning)',
  high:     'var(--orange)',
  critical: 'var(--danger)',
}

function normalizeNode(n: RawNode): GraphNode {
  return {
    ...n,
    is_center: (n.is_center ?? n.is_root ?? false) as boolean,
    status: (n.status ?? n.criticality ?? 'operational') as string,
  }
}

function normalizeEdge(e: RawEdge): GraphEdge {
  return {
    ...e,
    rel_type: (e.rel_type ?? e.relation_type ?? 'depends_on') as string,
  }
}

function pickNodeColor(n: GraphNode): string {
  // Prioriza criticality si está presente; fallback a status
  if (n.criticality && CRITICALITY_COLORS[n.criticality]) return CRITICALITY_COLORS[n.criticality]
  return STATUS_COLORS[n.status] || STATUS_COLORS.operational
}

const REL_COLORS: Record<string, string> = {
  depends_on: 'var(--accent)',
  runs_on: 'var(--info)',
  connects_to: 'var(--purple)',
  hosts: 'var(--success)',
  monitors: 'var(--warning)',
  backs_up: 'var(--text-3)',
}

// Impact coloring by BFS hop distance from selected source node
const IMPACT_COLORS: Record<number, string> = {
  0: 'var(--purple)',  // source — violet
  1: 'var(--danger)',  // hop 1 — red (direct impact)
  2: 'var(--orange)',  // hop 2 — orange
  3: 'var(--warning)', // hop 3 — yellow
}
/** Nodo fuera del radio de impacto (atenuado). */
const OUT_OF_RADIUS = 'var(--text-4)'
const IMPACT_LABELS: Record<number, string> = {
  0: 'Origen del impacto',
  1: 'Impacto directo (hop 1)',
  2: 'Impacto indirecto (hop 2)',
  3: 'Impacto periférico (hop 3)',
}

// ─── BFS ─────────────────────────────────────────────────────────────────────

function bfsDistances(nodes: GraphNode[], edges: GraphEdge[], sourceId: string): DistMap {
  const adj: Record<string, string[]> = {}
  nodes.forEach(n => { adj[n.id] = [] })
  edges.forEach(e => {
    if (adj[e.source] !== undefined) adj[e.source].push(e.target)
    if (adj[e.target] !== undefined) adj[e.target].push(e.source)
  })
  const dist: DistMap = { [sourceId]: 0 }
  const queue: string[] = [sourceId]
  while (queue.length) {
    const curr = queue.shift() as string
    for (const nb of (adj[curr] || [])) {
      if (dist[nb] === undefined) {
        dist[nb] = dist[curr] + 1
        queue.push(nb)
      }
    }
  }
  return dist
}

// ─── 2D LAYOUT (radial layered by BFS hop) ───────────────────────────────────

function layoutNodes2D(nodes: GraphNode[], edges: GraphEdge[], width: number, height: number): Record<string, Pos2D> {
  const center = nodes.find(n => n.is_center) || nodes[0]
  if (!center) return {}
  const cx = width / 2
  const cy = height / 2
  const dist = bfsDistances(nodes, edges, center.id)
  const layers: Record<number, GraphNode[]> = {}
  nodes.forEach(n => {
    const d = dist[n.id] ?? 99
    if (!layers[d]) layers[d] = []
    layers[d].push(n)
  })
  const positions: Record<string, Pos2D> = {}
  Object.entries(layers).forEach(([dStr, layerNodes]) => {
    const d = Number(dStr)
    if (d === 0) { positions[center.id] = { x: cx, y: cy }; return }
    const r = Math.min(width, height) * (0.17 + 0.16 * d)
    layerNodes.forEach((n, i) => {
      const angle = (2 * Math.PI * i) / layerNodes.length - Math.PI / 2
      positions[n.id] = { x: cx + r * Math.cos(angle), y: cy + r * Math.sin(angle) }
    })
  })
  return positions
}

// ─── 3D LAYOUT (fibonacci sphere per BFS layer) ──────────────────────────────

function fibonacciSphere(n: number, R: number): Array<[number, number, number]> {
  if (n === 0) return []
  if (n === 1) return [[R, 0, 0]]
  const phi = Math.PI * (3 - Math.sqrt(5))
  return Array.from({ length: n }, (_, i): [number, number, number] => {
    const y = (1 - (i / (n - 1)) * 2) * R
    const r = Math.sqrt(Math.max(0, R * R - y * y))
    const theta = phi * i
    return [r * Math.cos(theta), y, r * Math.sin(theta)]
  })
}

function layout3D(nodes: GraphNode[], edges: GraphEdge[]): Record<string, Pos3D> {
  if (!nodes.length) return {}
  const center = nodes.find(n => n.is_center) || nodes[0]
  const dist = bfsDistances(nodes, edges, center.id)
  const layers: Record<number, string[]> = {}
  nodes.forEach(n => {
    const d = dist[n.id] ?? 99
    if (!layers[d]) layers[d] = []
    layers[d].push(n.id)
  })
  const positions: Record<string, Pos3D> = { [center.id]: { x: 0, y: 0, z: 0 } }
  Object.entries(layers).forEach(([dStr, ids]) => {
    const d = Number(dStr)
    if (d === 0) return
    const pts = fibonacciSphere(ids.length, d * 2.8)
    ids.forEach((id, i) => {
      positions[id] = { x: pts[i][0], y: pts[i][1], z: pts[i][2] }
    })
  })
  return positions
}

// ─── TOOLBAR BUTTON STYLE ────────────────────────────────────────────────────

// ─── 2D SVG COMPONENT ────────────────────────────────────────────────────────

interface GraphViewProps {
  nodes: GraphNode[]
  edges: GraphEdge[]
  impactDist: DistMap | null
  impactRadius: number
  onNodeClick?: (node: GraphNode) => void
  onImpactSourceChange: (nodeId: string) => void
}
interface Graph2DProps extends GraphViewProps {
  hovered: string | null
  setHovered: (id: string | null) => void
}

function Graph2D({ nodes, edges, impactDist, impactRadius, onNodeClick, onImpactSourceChange, hovered, setHovered }: Graph2DProps) {
  const textoCi = useTextoCi()
  const { t: traducir } = useAppLang()
  const W = 700
  const H = 500

  const positions = useMemo(() => layoutNodes2D(nodes, edges, W, H), [nodes, edges])

  const getColor = useCallback((node: GraphNode) => {
    if (impactDist) {
      const d = impactDist[node.id]
      if (d === undefined || d > impactRadius) return OUT_OF_RADIUS
      return IMPACT_COLORS[Math.min(d, 3)]
    }
    return pickNodeColor(node)
  }, [impactDist, impactRadius])

  const getEdgeOpacity = useCallback((e: GraphEdge) => {
    if (!impactDist) return 0.45
    const sd = impactDist[e.source], td = impactDist[e.target]
    if (sd === undefined || td === undefined) return 0.1
    if (Math.max(sd, td) <= impactRadius) return 0.85
    return 0.1
  }, [impactDist, impactRadius])

  return (
    <svg
      viewBox={`0 0 ${W} ${H}`}
      className="ds-card ds-card--inset ds-card--plano cmdbgrap-envoltorio"
      aria-label={traducir('cmdbtopologygraph.grafo_2d')}
    >
      <defs>
        {Object.entries(REL_COLORS).map(([rel, color]) => (
          <marker key={rel} id={`arrow-${rel}`} markerWidth="8" markerHeight="8" refX="16" refY="3" orient="auto">
            <path d="M0,0 L0,6 L8,3 z" fill={color} opacity={0.7} />
          </marker>
        ))}
      </defs>

      {/* Edges */}
      {edges.map((e, i) => {
        const sp = positions[e.source], tp = positions[e.target]
        if (!sp || !tp) return null
        const color = REL_COLORS[e.rel_type] || REL_COLORS.backs_up
        const isHov = hovered === e.source || hovered === e.target
        const opacity = getEdgeOpacity(e)
        return (
          <g key={i}>
            <line
              x1={sp.x} y1={sp.y} x2={tp.x} y2={tp.y}
              stroke={color} strokeWidth={isHov ? 2.5 : 1.5}
              strokeOpacity={isHov ? 0.9 : opacity}
              markerEnd={`url(#arrow-${e.rel_type || 'depends_on'})`}
            />
            {isHov && (
              <text x={(sp.x + tp.x) / 2} y={(sp.y + tp.y) / 2 - 5}
                textAnchor="middle" fill={color} fontSize="10" fontFamily="inherit" opacity={0.9}>
                {e.rel_type}
              </text>
            )}
          </g>
        )
      })}

      {/* Nodes */}
      {nodes.map((n) => {
        const p = positions[n.id]
        if (!p) return null
        const isCenter = !!n.is_center
        const isHov = hovered === n.id
        const isImpactSrc = impactDist && impactDist[n.id] === 0
        const nodeColor = getColor(n)
        const r = isCenter ? 30 : 22
        const isOutside = impactDist && (impactDist[n.id] === undefined || impactDist[n.id] > impactRadius)

        return (
          <g
            key={n.id}
            transform={`translate(${p.x},${p.y})`}
            className="cmdbgrap-elemento-clicable"
            onMouseEnter={() => setHovered(n.id)}
            onMouseLeave={() => setHovered(null)}
            onClick={() => { onImpactSourceChange(n.id); onNodeClick && onNodeClick(n) }}
            role="button"
            aria-label={`CI ${n.name}`}
          >
            {(isCenter || isImpactSrc) && (
              <circle r={r + 8} fill="none" stroke={nodeColor} strokeWidth={2} opacity={0.3} />
            )}
            {isImpactSrc && (
              <circle r={r + 14} fill="none" stroke={IMPACT_COLORS[0]} strokeWidth={1}
                strokeDasharray="6 4" opacity={0.5} />
            )}
            <circle
              r={r}
              fill={isCenter ? 'var(--accent)' : (isOutside ? 'var(--surface-4)' : 'var(--surface-2)')}
              stroke={nodeColor}
              strokeWidth={isHov ? 3 : (isImpactSrc ? 2.5 : 1.5)}
              opacity={isOutside ? 0.35 : 0.95}
            />
            {!isCenter && !isOutside && (
              <circle r={r + 4} fill="none" stroke={nodeColor} strokeWidth={1.5}
                strokeDasharray="4 3" opacity={0.3} />
            )}
            {(() => {
              const Icono = CI_TYPE_LUCIDE[n.ci_type || ''] ?? CI_TYPE_LUCIDE.other
              const lado = isCenter ? 18 : 14
              return <Icono x={-lado / 2} y={-lado / 2} size={lado} aria-hidden="true" className="cmdbgrap-elemento-no-seleccionable"
                color={isCenter ? 'var(--on-accent)' : 'var(--text-1)'} opacity={isOutside ? 0.25 : 1} />
            })()}
            <text
              textAnchor="middle" y={r + 13} fontSize="10"
              fill={isCenter ? 'var(--accent)' : (isOutside ? 'var(--text-3)' : 'var(--text-1)')}
              fontWeight={isCenter ? 700 : 500} fontFamily="inherit"
              className="cmdbgrap-elemento-no-seleccionable" opacity={isOutside ? 0.35 : 1}
            >
              {n.name && n.name.length > 16 ? n.name.slice(0, 15) + '…' : (n.name || traducir('legible.sin_nombre'))}
            </text>
            {isHov && (
              <foreignObject x={r + 6} y={-r} width="170" height="92">
                <div
                  {...{ xmlns: 'http://www.w3.org/1999/xhtml' }} className="ds-card ds-card--compacto cmdbtopology-graph-etiqueta-nodo"
                >
                  <div className="cmdbgrap-nombre-nodo">{n.name}</div>
                  <div className="u-text2">{textoCi(n)}</div>
                  {n.hostname && <div className="cmdbgrap-host-nodo">{n.hostname}</div>}
                  {impactDist && impactDist[n.id] !== undefined && impactDist[n.id] <= impactRadius && (
                    <div className="cmdbgrap-valor-detalle cmdbtopology-graph-valor-coloreado" style={{ '--cmdbtopology-graph-color': IMPACT_COLORS[Math.min(impactDist[n.id], 3)] } as CSSProperties}>
                      {IMPACT_LABELS[Math.min(impactDist[n.id], 3)]}
                    </div>
                  )}
                  <div className="cmdbgrap-detalle-nodo">
                    {traducir('cmdbtopologygraph.click_drill_down_fijar_impacto')}
                  </div>
                </div>
              </foreignObject>
            )}
          </g>
        )
      })}
    </svg>
  )
}

// ─── 3D SVG COMPONENT ────────────────────────────────────────────────────────

const W3 = 700
const H3 = 500

function Graph3D({ nodes, edges, impactDist, impactRadius, onNodeClick, onImpactSourceChange }: GraphViewProps) {
  const { t: traducir } = useAppLang()
  const textoCi = useTextoCi()
  const positions = useMemo(() => layout3D(nodes, edges), [nodes, edges])
  // Rotación de la cámara (radianes): se gira arrastrando, como la órbita de plotly.
  const [rot, setRot] = useState({ yaw: 0.6, pitch: -0.35 })
  const drag = useRef<{ x: number; y: number; moved: boolean } | null>(null)

  const getNodeColor = useCallback((n: GraphNode) => {
    if (impactDist) {
      const d = impactDist[n.id]
      if (d === undefined || d > impactRadius) return OUT_OF_RADIUS
      return IMPACT_COLORS[Math.min(d, 3)]
    }
    return pickNodeColor(n)
  }, [impactDist, impactRadius])

  // Proyección en perspectiva: giro en Y (yaw) y luego en X (pitch).
  const projected = useMemo(() => {
    const radio = Math.max(1, ...Object.values(positions).map(p => Math.hypot(p.x, p.y, p.z)))
    const escala = (Math.min(W3, H3) * 0.42) / radio
    const dist = radio * 3.5
    const cy = Math.cos(rot.yaw), sy = Math.sin(rot.yaw)
    const cp = Math.cos(rot.pitch), sp = Math.sin(rot.pitch)
    const out: Record<string, { x: number; y: number; z: number; k: number }> = {}
    for (const [id, p] of Object.entries(positions)) {
      const x1 = p.x * cy + p.z * sy
      const z1 = -p.x * sy + p.z * cy
      const y2 = p.y * cp - z1 * sp
      const z2 = p.y * sp + z1 * cp
      const k = dist / (dist - z2)
      out[id] = { x: W3 / 2 + x1 * escala * k, y: H3 / 2 - y2 * escala * k, z: z2, k }
    }
    return out
  }, [positions, rot])

  // Del fondo al frente, para que los nodos cercanos tapen a los lejanos.
  const ordered = useMemo(
    () => nodes.filter(n => projected[n.id]).sort((a, b) => projected[a.id].z - projected[b.id].z),
    [nodes, projected],
  )

  const onPointerDown = (e: ReactPointerEvent<SVGSVGElement>) => {
    drag.current = { x: e.clientX, y: e.clientY, moved: false }
  }
  const onPointerMove = (e: ReactPointerEvent<SVGSVGElement>) => {
    const d = drag.current
    if (!d) return
    const dx = e.clientX - d.x, dy = e.clientY - d.y
    if (Math.abs(dx) + Math.abs(dy) > 2) d.moved = true
    d.x = e.clientX
    d.y = e.clientY
    setRot(r => ({ yaw: r.yaw + dx * 0.01, pitch: Math.max(-1.5, Math.min(1.5, r.pitch + dy * 0.01)) }))
  }
  // El clic llega después del pointerup: se suelta en el siguiente tick para
  // que `pulsar` sepa si fue un giro.
  const onPointerUp = () => { setTimeout(() => { drag.current = null }, 0) }

  const pulsar = (n: GraphNode) => {
    if (drag.current?.moved) return // fue un giro, no un clic
    onImpactSourceChange(n.id)
    onNodeClick && onNodeClick(n)
  }

  return (
    <svg
      viewBox={`0 0 ${W3} ${H3}`}
      className="ds-card ds-card--plano cmdbgrap-lienzo"
      aria-label={traducir('cmdbtopologygraph.grafo_3d')}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={onPointerUp}
      onPointerLeave={onPointerUp}
    >
      {edges.map((e, i) => {
        const s = projected[e.source], t = projected[e.target]
        if (!s || !t) return null
        return <line key={i} x1={s.x} y1={s.y} x2={t.x} y2={t.y} stroke="var(--text-4)" strokeWidth={1.5} strokeOpacity={0.45} />
      })}
      {ordered.map(n => {
        const p = projected[n.id]
        const d = impactDist ? impactDist[n.id] : undefined
        const fuera = impactDist ? (d === undefined || d > impactRadius) : false
        const r = (n.is_center ? 7 : 4.5) * p.k
        const color = getNodeColor(n)
        const etiqueta = n.name && n.name.length > 13 ? n.name.slice(0, 12) + '…' : (n.name || traducir('legible.sin_nombre'))
        const titulo = `${n.name}\n${textoCi(n)}${n.hostname ? '\n' + n.hostname : ''}${d !== undefined && d <= impactRadius ? '\n' + IMPACT_LABELS[Math.min(d, 3)] : ''}`
        return (
          <g
            key={n.id}
            transform={`translate(${p.x},${p.y})`}
            opacity={fuera ? 0.2 : impactDist ? 1 : 0.9}
            className="cmdbgrap-elemento-clicable"
            onClick={() => pulsar(n)}
            role="button"
            aria-label={`CI ${n.name}`}
          >
            <title>{titulo}</title>
            {n.is_center
              ? <rect x={-r} y={-r} width={2 * r} height={2 * r} transform="rotate(45)" fill={color} stroke="var(--surface-2)" strokeWidth={1} />
              : <circle r={r} fill={color} stroke="var(--surface-2)" strokeWidth={1} />}
            <text y={-r - 4} textAnchor="middle" fontSize={9} fill="var(--text-2)" fontFamily="inherit" className="cmdbgrap-elemento-no-seleccionable">
              {etiqueta}
            </text>
          </g>
        )
      })}
    </svg>
  )
}

// ─── IMPACT LEGEND ───────────────────────────────────────────────────────────

function ImpactLegend({ impactRadius, sourceName }: { impactRadius: number; sourceName?: string }) {
  const { t } = useAppLang()
  return (
    <div className="cmdbgrap-barra-herramientas">
      {sourceName && (
        <span className="cmdbgrap-etiqueta-leyenda">
          {t('cmdbtopologygraph.impacto_de')} <strong className="cmdbtopology-graph-valor-coloreado" style={{ '--cmdbtopology-graph-color': IMPACT_COLORS[0] } as CSSProperties}>{sourceName}</strong>:
        </span>
      )}
      {Array.from({ length: impactRadius + 1 }, (_, d) => (
        <span key={d} className="cmdbgrap-elemento-leyenda">
          <span className="cmdbgrap-muestra-color cmdbtopology-graph-pastilla-dinamica" style={{ '--cmdbtopology-graph-background': IMPACT_COLORS[d] } as CSSProperties} />
          <span className="u-text2">{IMPACT_LABELS[d]}</span>
        </span>
      ))}
      <span className="cmdbgrap-elemento-leyenda">
        <span className="cmdbgrap-muestra-color cmdbtopology-graph-pastilla-dinamica" style={{ '--cmdbtopology-graph-background': OUT_OF_RADIUS } as CSSProperties} />
        <span className="u-text3">{t('cmdbtopologygraph.sin_impacto_fuera_del_radio')}</span>
      </span>
    </div>
  )
}

// ─── MAIN EXPORT ─────────────────────────────────────────────────────────────

export default function CMDBTopologyGraph({ nodes: rawNodes = [], edges: rawEdges = [], onNodeClick, centerName }: {
  nodes?: RawNode[]
  edges?: RawEdge[]
  onNodeClick?: (node: GraphNode) => void
  centerName?: string
}) {
  const { t } = useAppLang()
  const [hovered, setHovered] = useState<string | null>(null)
  const [viewMode, setViewMode] = useState('2d')
  const [impactSource, setImpactSource] = useState<string | null>(null)
  const [impactRadius, setImpactRadius] = useState(2)

  const nodes = useMemo(() => rawNodes.map(normalizeNode), [rawNodes])
  const edges = useMemo(() => rawEdges.map(normalizeEdge), [rawEdges])

  const impactDist = useMemo(
    () => impactSource ? bfsDistances(nodes, edges, impactSource) : null,
    [impactSource, nodes, edges],
  )

  const impactSourceNode = nodes.find(n => n.id === impactSource)

  const handleImpactSource = useCallback((nodeId: string) => {
    setImpactSource(prev => prev === nodeId ? null : nodeId)
  }, [])

  if (!nodes.length) {
    return (
      <EmptyState icon={<Network />} title={t('cmdbtopologygraph.selecciona_un_ci_para_ver_su_topologia')} />
    )
  }

  return (
    <div>
      {/* Toolbar */}
      <div className="cmdbgrap-fila-leyenda">
        {/* 2D / 3D toggle */}
        <div className="ds-segmented" role="group" aria-label={t('cmdbtopologygraph.vista')}>
          {[['2d', '2D'], ['3d', '3D']].map(([mode, label]) => (
            <Pulsable key={mode} aria-pressed={viewMode === mode} onClick={() => setViewMode(mode)}>{label}</Pulsable>
          ))}
        </div>

        {/* Impact radius buttons */}
        <div className="cmdbgrap-fila-nodo">
          <span className="cmdbgrap-etiqueta-destacada">
            {t('cmdbtopologygraph.radio_impacto')}
          </span>
          <div className="ds-segmented" role="group" aria-label={t('cmdbtopologygraph.radio_impacto')}>
            {[1, 2, 3].map(r => (
              <Pulsable key={r} aria-pressed={impactRadius === r} onClick={() => setImpactRadius(r)}>{r}</Pulsable>
            ))}
          </div>
        </div>

        {/* Clear impact */}
        {impactSource && (
          <Button size="sm" variant="secondary" onClick={() => setImpactSource(null)}>
            {t('cmdbtopologygraph.limpiar_impacto')}
          </Button>
        )}

        {centerName && (
          <span className="cmdbgrap-nota-derecha">
            {t('cmdbtopologygraph.centro')} <strong className="u-accent">{centerName}</strong>
            {' · '}{t('cmdbtopologygraph.resumen_grafo', { nodos: nodes.length, aristas: edges.length })}
          </span>
        )}
      </div>

      {/* Hint */}
      {!impactSource && (
        <div className="cmdbgrap-rotulo-detalle">
          {t('cmdbtopologygraph.haz_clic_en_cualquier_nodo_para_analizar')}
        </div>
      )}

      {/* Graph */}
      {viewMode === '2d' ? (
        <Graph2D
          nodes={nodes} edges={edges}
          impactDist={impactDist} impactRadius={impactRadius}
          onNodeClick={onNodeClick} onImpactSourceChange={handleImpactSource}
          hovered={hovered} setHovered={setHovered}
        />
      ) : (
        <Graph3D
          nodes={nodes} edges={edges}
          impactDist={impactDist} impactRadius={impactRadius}
          onNodeClick={onNodeClick} onImpactSourceChange={handleImpactSource}
        />
      )}

      {/* Impact legend */}
      {impactDist && (
        <ImpactLegend impactRadius={impactRadius} sourceName={impactSourceNode?.name} />
      )}
    </div>
  )
}
