/**
 * useCifraDelCatalogo — la cifra de una tesela leída del catálogo único del motor analítico
 * (decisión D4, docs/MOTOR_ANALITICO.md §13.2 y §14). Una sola pieza para todos los paneles.
 *
 * La tesela pide la métrica por el camino gobernado (`POST /analitica/metricas/{clave}/consultar`,
 * capacidad `analitica.metricas`), así que su número es el MISMO que dan BI, «Preguntar a los datos»
 * y Nexus (`cifra_del_catalogo` de `app/services/ai_chat/tool_execution/analitica.py`). Cada lectura
 * queda auditada por el motor (fila en `analitica_preguntas`, canal `panel` desde el 30-11-2026 —antes
 * `api`—, con recibo); la `pregunta` lleva `panel: <origen>` para saber qué tesela la pidió.
 *
 * Si el catálogo no la sirve (sin la capacidad, métrica en borrador sin `analitica.catalogo`, retirada,
 * con un permiso de datos que no se tiene, motor caído…), la tesela usa su dato de siempre y lo dice:
 * `origen: "operativo"` con el `motivo` (código del servidor o propio) y su texto, igual que Nexus.
 *
 * Ventana: `desde`/`hasta` ISO. Con hora, `[desde, hasta)` tal cual (p. ej. `usePeriodo().rango`); con
 * fecha sola (`YYYY-MM-DD`), ambos días incluidos (`TimeWindow` del motor). Sin ventana, toda la historia.
 */
import { useContext } from 'react'
import { useQuery } from '@tanstack/react-query'
import { AuthContext } from '../context/AuthContext'
import { analiticaApi } from '../services/api/analitica'
import type {
  ConsultaMetrica, FiltroDeConsulta, MetricaDeRespuesta, OrigenDelMotor, ReciboCorto, RespuestaAnalitica,
} from '../services/api/analitica'
import { extractErr } from '../utils/helpers'

/** Las lecturas de una tesela se reutilizan 5 minutos (cada lectura es una fila auditada). */
const FRESCA_MS = 5 * 60_000

/** Motivos propios (sin llamada al servidor); los del servidor son sus códigos (`analitica_*`). */
export const MOTIVO_SIN_CAPACIDAD = 'sin_capacidad_metricas'
export const MOTIVO_SIN_VENTANA = 'sin_ventana'
export const MOTIVO_NO_DISPONIBLE = 'catalogo_no_disponible'
/** El panel no tiene datos que medir (p. ej. sin tickets en el periodo): no se pregunta al catálogo. */
export const MOTIVO_SIN_DATOS = 'sin_datos'

export interface PeticionDeCifra {
  /** Clave del catálogo (`metricas.yaml`) o id del registro (`metricas_registro.yaml`). */
  clave: string
  /** Panel y tesela que la piden (`proyectos/activos`): va en la auditoría del motor. */
  origen: string
  desde?: string | null
  hasta?: string | null
  filtros?: FiltroDeConsulta[]
  /** `false`: la tesela aún no puede pedirla (falta el periodo, la persona…): dato del panel. */
  activa?: boolean
  /** Motivo de `activa: false` (por defecto, `sin_ventana`). */
  motivoInactiva?: string
}

export type OrigenDeCifra = 'catalogo' | 'operativo' | 'cargando'

export interface CifraDelCatalogo {
  origen: OrigenDeCifra
  /** El número del catálogo, o el del panel si no lo sirve (`respaldo`). */
  valor: number | null
  metrica: MetricaDeRespuesta | null
  motor: OrigenDelMotor | null
  recibo: ReciboCorto | null
  preguntaId: string | null
  /** Código del motivo cuando `origen` es `operativo`. */
  motivo: string | null
  /** Texto del motivo ya traducido (el del servidor, `err_srv.*`, si lo hay). */
  textoMotivo: string | null
  /** Clave de la métrica pedida (para enlazar su ficha del catálogo; nunca se enseña). */
  clave?: string
}

/** Motivos de GOBIERNO del catálogo (métrica sin certificar o retirada): jerga para quien no gestiona el
 *  catálogo. PENDIENTE 102: sin `analitica.catalogo` la tesela dice solo que es el dato del panel; con ella,
 *  el motivo y el enlace a la ficha de la métrica. */
export const MOTIVOS_DE_GOBIERNO: ReadonlySet<string> = new Set(['analitica_metrica_no_certificada', 'analitica_metrica_retirada'])

/** La consulta gobernada de una tesela: sin dimensiones (una cifra), con su ventana y filtros. */
export function consultaDeCifra(p: Pick<PeticionDeCifra, 'clave' | 'desde' | 'hasta' | 'filtros'>): ConsultaMetrica {
  const consulta: ConsultaMetrica = { metric: p.clave, dimensions: [], filters: p.filtros ?? [] }
  if (p.desde || p.hasta) consulta.time = { ...(p.desde ? { start: p.desde } : {}), ...(p.hasta ? { end: p.hasta } : {}) }
  return consulta
}

/** El número de una métrica sin dimensiones: última columna de la primera fila (sin filas, 0), como
 *  `valor_unico` de Nexus. Una métrica calculada con desglose (`etiqueta`/`valor`) se suma. */
export function valorDeRespuesta(r: Pick<RespuestaAnalitica, 'columnas' | 'filas'>): number | null {
  const filas = r.filas ?? []
  if (!filas.length) return 0
  const numero = (v: unknown): number | null => {
    if (v === null || v === undefined || v === '') return 0
    const n = typeof v === 'number' ? v : Number(v)
    return Number.isFinite(n) ? n : null
  }
  if (filas.length === 1) return numero(filas[0][filas[0].length - 1])
  let total = 0
  for (const f of filas) {
    const n = numero(f[f.length - 1])
    if (n === null) return null
    total += n
  }
  return total
}

/** Código del fallo: `code` del servidor; 404/405 sin código = la ruta no existe (catálogo no disponible). */
export function motivoDelFallo(e: unknown): string {
  const r = (e as { response?: { status?: number; data?: { code?: unknown; detail?: unknown } } } | null | undefined)?.response
  const codigo = r?.data?.code ?? (r?.data?.detail && typeof r.data.detail === 'object' ? (r.data.detail as { code?: unknown }).code : null)
  if (typeof codigo === 'string' && codigo) return codigo
  if (r?.status) return `http_${r.status}`
  return MOTIVO_NO_DISPONIBLE
}

/**
 * Cifra de una tesela: la del catálogo si lo sirve; si no, `respaldo` (el dato del panel) con el motivo.
 * Sin `AuthProvider` (pruebas de un widget suelto) se comporta como sin capacidad.
 */
export function useCifraDelCatalogo(p: PeticionDeCifra, respaldo: number | null | undefined): CifraDelCatalogo {
  const auth = useContext(AuthContext)
  const puede = !!auth?.puede?.('analitica.metricas')
  const activa = p.activa !== false
  const filtros = p.filtros ?? []
  const q = useQuery({
    queryKey: ['analitica', 'cifra', p.clave, p.desde ?? '', p.hasta ?? '', JSON.stringify(filtros)],
    queryFn: () => analiticaApi.consultar(p.clave, consultaDeCifra(p), 'auto', `panel: ${p.origen}`, 'panel'),
    enabled: puede && activa && !!p.clave,
    staleTime: FRESCA_MS,
    retry: false,
    // La tesela dice el motivo ella misma: sin aviso global por cada métrica no servida.
    meta: { errorToast: false },
  })
  const panel = respaldo ?? null
  const operativo = (motivo: string, textoMotivo: string | null): CifraDelCatalogo => ({
    origen: 'operativo', valor: panel, metrica: null, motor: null, recibo: null, preguntaId: null, motivo, textoMotivo,
    clave: p.clave,
  })
  if (!puede) return operativo(MOTIVO_SIN_CAPACIDAD, null)
  if (!activa) return operativo(p.motivoInactiva ?? MOTIVO_SIN_VENTANA, null)
  if (q.isError) return operativo(motivoDelFallo(q.error), extractErr(q.error))
  if (!q.data) {
    return { origen: 'cargando', valor: panel, metrica: null, motor: null, recibo: null, preguntaId: null, motivo: null, textoMotivo: null }
  }
  const r = q.data
  // Una respuesta que el motor marca como error o rechazada tampoco es la cifra del catálogo.
  if (r.estado === 'error' || r.estado === 'rechazada') {
    return operativo(r.codigo ?? MOTIVO_NO_DISPONIBLE, r.motivo_rechazo ?? r.texto ?? null)
  }
  const valor = valorDeRespuesta(r)
  if (valor === null) return operativo(MOTIVO_NO_DISPONIBLE, null)
  return {
    origen: 'catalogo', valor, metrica: r.metrica ?? { clave: p.clave, version: null }, motor: r.motor, recibo: r.recibo,
    preguntaId: r.pregunta_id, motivo: null, textoMotivo: null,
  }
}
