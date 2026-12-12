/**
 * Panel de propiedades de una pregunta y de una sección del constructor (docs/AUDITORIAS.md §10.1).
 * Los textos se editan en el idioma elegido arriba (es/en/zh); el resto es común a todos.
 * F2 (§11.8): la imagen del estándar se sube desde aquí (documento de la empresa, `auditorias.plantillas`) y
 * las etiquetas de riesgo se editan en pantalla.
 */
import { useEffect, useRef, useState } from 'react'
import { useMutation } from '@tanstack/react-query'
import { ImagePlus, Plus, Trash2 } from 'lucide-react'
import { Button, Checkbox, FormField, GrupoDeOpciones, IconButton, Input, Select, Textarea } from '../ui'
import { useAppT } from '../../i18n/AppLangContext'
import { useAuth } from '../../context/AuthContext'
import { useToast } from '../../context/ToastContext'
import { extractErr } from '../../utils/helpers'
import { audApi, urlDeImagen } from '../../services/api/auditorias'
import type { OpcionDePregunta, PreguntaDef, SeccionDef } from '../../lib/formularios/evaluar'
import type { CatalogoFrm, Textos } from '../../services/api/formularios'
import EditorDeCondicion from './EditorDeCondicion'
import { CLAVE_VALIDA, claveNueva, conTipo, textoEn } from './comun'

const num = (v: string): number | null => (v === '' || Number.isNaN(Number(v)) ? null : Number(v))
const conTexto = (textos: Textos | null | undefined, idioma: string, valor: string): Textos => {
  const sig = { ...(textos ?? {}) }
  if (valor) sig[idioma] = valor
  else delete sig[idioma]
  return sig
}

interface PropsPregunta {
  pregunta: PreguntaDef
  onChange: (p: PreguntaDef) => void
  idioma: string
  catalogo: CatalogoFrm | undefined
  /** Preguntas a las que pueden apuntar sus condiciones (sin lógica en un banco). */
  campos?: PreguntaDef[]
  clavesUsadas: string[]
  disabled?: boolean
  /** F7 (docs/AUDITORIAS.md §16): formularios de otros módulos (PIR, evaluaciones, actas, públicos, Service Desk):
   *  sin lo propio de auditorías (puntos, crítica, evidencias, control, imagen, riesgos, LPA). */
  sencillo?: boolean
  /** Cierre de F7 (§16.8): lo que el módulo fija y no deja editar (lo que su servidor no guardaría). */
  restricciones?: RestriccionesDePregunta
}

/** Lo que un módulo fija en sus preguntas (cierre de F7, docs/AUDITORIAS.md §16.8). */
export interface RestriccionesDePregunta {
  /** Las opciones son las del módulo (p. ej. sí / parcial / no de los criterios de una PIR): no se editan. */
  opcionesFijas?: boolean
  /** Sin tolerancias (el módulo no las interpreta). */
  sinTolerancias?: boolean
  /** Sin paso de escala (el módulo usa siempre 1). */
  sinPaso?: boolean
}

export function EditorDePregunta({ pregunta: p, onChange, idioma, catalogo, campos, clavesUsadas, disabled, sencillo,
  restricciones = {} }: PropsPregunta) {
  const t = useAppT()
  const set = (cambio: Partial<PreguntaDef>) => onChange({ ...p, ...cambio })
  const claveRepetida = clavesUsadas.filter(c => c === p.clave).length > 1
  const tipo = p.tipo
  const opciones = p.opciones ?? []
  const setOpcion = (i: number, o: Partial<OpcionDePregunta>) => set({ opciones: opciones.map((x, j) => (j === i ? { ...x, ...o } : x)) })
  const puntuable = !sencillo && (catalogo?.puntuables ?? []).includes(tipo)
  return (
    <div className="u-stack-12">
      <div className="ui-rejilla-campos">
        <Input label={t('frm.clave')} value={p.clave} disabled={disabled} maxLength={80}
          error={!CLAVE_VALIDA.test(p.clave) ? t('frm.clave_no_valida') : claveRepetida ? t('frm.clave_repetida') : undefined}
          hint={t('frm.clave_ayuda')} onChange={e => set({ clave: e.target.value })} />
        <Select label={t('frm.tipo')} value={tipo} disabled={disabled} placeholder={false}
          onChange={e => onChange(conTipo(p, e.target.value))}
          options={(catalogo?.tipos ?? [tipo]).map(x => ({ value: x, label: t(`frm.tipo_${x}`) }))} />
      </div>
      <Textarea label={t('frm.texto_en', { idioma: idioma.toUpperCase() })} value={p.textos?.[idioma] ?? ''} rows={2}
        disabled={disabled} hint={idioma !== 'es' && p.textos?.es ? p.textos.es : undefined}
        onChange={e => set({ textos: conTexto(p.textos, idioma, e.target.value) })} />
      <Textarea label={t('frm.ayuda_en', { idioma: idioma.toUpperCase() })} value={p.ayudas?.[idioma] ?? ''} rows={2}
        disabled={disabled} onChange={e => { const a = conTexto(p.ayudas, idioma, e.target.value); set({ ayudas: Object.keys(a).length ? a : null }) }} />
      {(tipo === 'opcion_unica' || tipo === 'opcion_multiple') && restricciones.opcionesFijas && (
        <FormField label={t('frm.opciones_fijas')} hint={t('frm.opciones_fijas_ayuda')}>
          <ul className="frm-lista">
            {opciones.map(o => <li key={o.clave}>{textoEn(o.textos, idioma) || o.clave}</li>)}
          </ul>
        </FormField>
      )}
      {(tipo === 'opcion_unica' || tipo === 'opcion_multiple') && !restricciones.opcionesFijas && (
        <div className="u-stack-8">
          {opciones.map((o, i) => (
            <div key={i} className="frm-regla">
              <Input label={t('frm.opcion_clave')} value={o.clave} disabled={disabled}
                error={!CLAVE_VALIDA.test(o.clave) ? t('frm.clave_no_valida') : undefined}
                onChange={e => setOpcion(i, { clave: e.target.value })} />
              <Input label={t('frm.opcion_texto', { idioma: idioma.toUpperCase() })} value={o.textos?.[idioma] ?? ''} disabled={disabled}
                onChange={e => setOpcion(i, { textos: conTexto(o.textos, idioma, e.target.value) })} />
              <div className="frm-fila">
                <Input label={t('frm.puntos')} type="number" value={o.puntos ?? ''} disabled={disabled}
                  onChange={e => setOpcion(i, { puntos: num(e.target.value) ?? undefined })} />
                <Checkbox label={t('frm.opcion_falla')} checked={o.falla === true} disabled={disabled}
                  onChange={m => setOpcion(i, { falla: m || undefined })} />
              </div>
              <IconButton variante="caja" tono="peligro" ariaLabel={t('frm.opcion_quitar')} disabled={disabled || opciones.length <= 1}
                onClick={() => set({ opciones: opciones.filter((_x, j) => j !== i) })}><Trash2 /></IconButton>
            </div>
          ))}
          {!disabled && (
            <div><Button variant="secondary" icon={<Plus />}
              onClick={() => set({ opciones: [...opciones, { clave: claveNueva('opcion', opciones.map(o => o.clave)), textos: {}, puntos: 0 }] })}>
              {t('frm.opcion_anadir')}</Button></div>)}
        </div>
      )}
      <div className="ui-rejilla-campos">
        {tipo === 'escala' && (<>
          <Input label={t('frm.escala_min')} type="number" value={p.escala?.min ?? ''} disabled={disabled}
            onChange={e => set({ escala: { ...(p.escala ?? {}), min: num(e.target.value) ?? undefined } })} />
          <Input label={t('frm.escala_max')} type="number" value={p.escala?.max ?? ''} disabled={disabled}
            onChange={e => set({ escala: { ...(p.escala ?? {}), max: num(e.target.value) ?? undefined } })} />
          {!restricciones.sinPaso && (
            <Input label={t('frm.escala_paso')} type="number" value={p.escala?.paso ?? ''} disabled={disabled}
              onChange={e => set({ escala: { ...(p.escala ?? {}), paso: num(e.target.value) ?? undefined } })} />)}
        </>)}
        {(tipo === 'numero' || tipo === 'escala') && !restricciones.sinTolerancias && (<>
          {tipo === 'numero' && <Input label={t('frm.unidad')} value={p.unidad ?? ''} maxLength={20} disabled={disabled}
            onChange={e => set({ unidad: e.target.value || null })} />}
          <Input label={t('frm.tolerancia_min')} type="number" value={p.tolerancia_min ?? ''} disabled={disabled}
            hint={t('frm.tolerancia_ayuda')} onChange={e => set({ tolerancia_min: num(e.target.value) })} />
          <Input label={t('frm.tolerancia_max')} type="number" value={p.tolerancia_max ?? ''} disabled={disabled}
            onChange={e => set({ tolerancia_max: num(e.target.value) })} />
        </>)}
        {tipo === 'muestreo' && (
          <Input label={t('frm.muestras')} type="number" min={1} max={100} value={p.muestras ?? ''} disabled={disabled}
            onChange={e => set({ muestras: num(e.target.value) })} />)}
        {puntuable && (<>
          <Input label={t('frm.peso')} type="number" min={0} step="0.5" value={p.peso ?? 1} disabled={disabled}
            onChange={e => set({ peso: num(e.target.value) ?? 1 })} />
          <Input label={t('frm.puntos_max')} type="number" min={0} value={p.puntos_max ?? ''} disabled={disabled}
            hint={t('frm.puntos_max_ayuda')} onChange={e => set({ puntos_max: num(e.target.value) })} />
          <Select label={t('frm.clasificacion')} value={p.clasificacion_hallazgo ?? ''} disabled={disabled}
            placeholder={t('frm.clasificacion_por_defecto')} onChange={e => set({ clasificacion_hallazgo: e.target.value || null })}
            options={(catalogo?.clasificaciones ?? []).map(c => ({ value: c, label: t(`frm.clasif_${c}`) }))} />
        </>)}
      </div>
      {tipo !== 'instruccion' && (
        <div className="frm-fila">
          <Checkbox label={t('frm.obligatoria')} checked={p.obligatoria !== false} disabled={disabled}
            onChange={m => set({ obligatoria: m })} />
          {puntuable && <Checkbox label={t('frm.critica')} ayuda={t('frm.critica_ayuda')} checked={p.critica === true}
            disabled={disabled} onChange={m => set({ critica: m })} />}
          {!sencillo && <Checkbox label={t('frm.permite_na')} checked={p.permite_na !== false} disabled={disabled}
            onChange={m => set({ permite_na: m })} />}
        </div>)}
      {tipo !== 'instruccion' && !sencillo && (<>
        <div className="ui-rejilla-campos">
          <Select label={t('frm.evidencia')} value={p.evidencia || 'ninguna'} disabled={disabled} placeholder={false}
            onChange={e => set({ evidencia: e.target.value })}
            options={(catalogo?.evidencias ?? ['ninguna']).map(x => ({ value: x, label: t(`frm.evidencia_${x}`) }))} />
          <Input label={t('frm.control')} value={p.control_clave_comun ?? ''} maxLength={80} disabled={disabled}
            hint={t('frm.control_ayuda')} onChange={e => set({ control_clave_comun: e.target.value || null })} />
        </div>
        {/* La casilla va debajo: dentro de la rejilla se pegaría arriba, a la altura de las etiquetas. */}
        {(p.evidencia ?? 'ninguna') !== 'ninguna' && (
          <Checkbox label={t('frm.evidencia_solo_si_falla')} checked={p.evidencia_solo_si_falla !== false} disabled={disabled}
            onChange={m => set({ evidencia_solo_si_falla: m })} />)}
      </>)}
      {!sencillo && <ImagenDelEstandar valor={typeof p.imagen_document_id === 'string' ? p.imagen_document_id : null} disabled={disabled}
        onChange={id => set({ imagen_document_id: id })} />}
      {tipo !== 'instruccion' && !sencillo && (
        <EtiquetasDeRiesgo valor={p.etiquetas_riesgo ?? null} disabled={disabled} onChange={v => set({ etiquetas_riesgo: v })} />)}
      {!sencillo && (catalogo?.niveles_lpa.length ?? 0) > 0 && tipo !== 'instruccion' && (
        <GrupoDeOpciones tipo="checkbox" forma="fila" leyenda={t('frm.niveles_lpa')} disabled={disabled}
          valor={(p.niveles_lpa ?? []).map(String)}
          onChange={v => set({ niveles_lpa: v.length ? v.map(Number).sort((a, b) => a - b) : null })}
          opciones={(catalogo?.niveles_lpa ?? []).map(n => ({ valor: String(n.nivel), titulo: `${n.nivel} · ${textoEn(n.nombres, idioma)}` }))} />)}
      {campos && (<>
        <EditorDeCondicion etiqueta={t('frm.visible_si')} valor={p.visible_si} campos={campos} idioma={idioma} disabled={disabled}
          onChange={c => set({ visible_si: c })} />
        {tipo !== 'instruccion' && (
          <EditorDeCondicion etiqueta={t('frm.obligatoria_si')} valor={p.obligatoria_si} campos={campos} idioma={idioma}
            disabled={disabled} onChange={c => set({ obligatoria_si: c })} />)}
      </>)}
    </div>
  )
}

interface PropsSeccion {
  seccion: SeccionDef
  onChange: (s: SeccionDef) => void
  idioma: string
  campos: PreguntaDef[]
  clavesUsadas: string[]
  disabled?: boolean
}

export function EditorDeSeccion({ seccion: s, onChange, idioma, campos, clavesUsadas, disabled }: PropsSeccion) {
  const t = useAppT()
  const set = (cambio: Partial<SeccionDef>) => onChange({ ...s, ...cambio })
  const repetida = clavesUsadas.filter(c => c === s.clave).length > 1
  return (
    <div className="u-stack-12">
      <div className="ui-rejilla-campos">
        <Input label={t('frm.clave')} value={s.clave} maxLength={80} disabled={disabled}
          error={!CLAVE_VALIDA.test(s.clave) ? t('frm.clave_no_valida') : repetida ? t('frm.clave_repetida') : undefined}
          onChange={e => set({ clave: e.target.value })} />
        <Input label={t('frm.peso_seccion')} type="number" min={0} step="0.5" value={s.peso ?? 1} disabled={disabled}
          onChange={e => set({ peso: num(e.target.value) ?? 1 })} />
      </div>
      <Input label={t('frm.titulo_en', { idioma: idioma.toUpperCase() })} value={s.titulos?.[idioma] ?? ''} disabled={disabled}
        hint={idioma !== 'es' && s.titulos?.es ? s.titulos.es : undefined}
        onChange={e => set({ titulos: conTexto(s.titulos, idioma, e.target.value) })} />
      <Textarea label={t('frm.descripcion_en', { idioma: idioma.toUpperCase() })} value={s.descripciones?.[idioma] ?? ''} rows={2}
        disabled={disabled} onChange={e => { const d = conTexto(s.descripciones, idioma, e.target.value); set({ descripciones: Object.keys(d).length ? d : null }) }} />
      <EditorDeCondicion etiqueta={t('frm.visible_si_seccion')} valor={s.visible_si} campos={campos} idioma={idioma}
        disabled={disabled} onChange={c => set({ visible_si: c })} />
    </div>
  )
}


/** Imagen del estándar (cómo debe estar el puesto): se sube como documento de la empresa y se enlaza a la pregunta. */
function ImagenDelEstandar({ valor, disabled, onChange }: { valor: string | null; disabled?: boolean; onChange: (id: string | null) => void }) {
  const t = useAppT()
  const toast = useToast()
  const { puede } = useAuth()
  const fichero = useRef<HTMLInputElement>(null)
  const subir = useMutation({
    mutationFn: (f: File) => audApi.subirImagen(f),
    onSuccess: r => onChange(r.document_id),
    onError: e => toast.error(extractErr(e)),
  })
  const editable = !disabled && puede('auditorias.plantillas')
  return (
    <FormField label={t('frm.imagen_estandar')} hint={t('frm.imagen_estandar_ayuda')}>
      <div className="u-stack-8">
        {valor && <img className="frm-imagen-estandar" src={urlDeImagen(valor)} alt={t('frm.imagen_estandar')} loading="lazy" />}
        {editable && (
          <div className="frm-fila">
            <input ref={fichero} type="file" hidden accept="image/*" aria-hidden="true" tabIndex={-1}
              onChange={e => { const f = e.target.files?.[0]; e.target.value = ''; if (f) subir.mutate(f) }} />
            <Button variant="secondary" icon={<ImagePlus />} loading={subir.isPending} onClick={() => fichero.current?.click()}>
              {valor ? t('frm.imagen_cambiar') : t('frm.imagen_subir')}</Button>
            {valor && <Button variant="secondary" icon={<Trash2 />} onClick={() => onChange(null)}>{t('frm.imagen_quitar')}</Button>}
          </div>)}
      </div>
    </FormField>
  )
}

/** Etiquetas de riesgo de la pregunta (separadas por comas; hasta 60 caracteres cada una). */
function EtiquetasDeRiesgo({ valor, disabled, onChange }: { valor: string[] | null; disabled?: boolean; onChange: (v: string[] | null) => void }) {
  const t = useAppT()
  const [texto, setTexto] = useState((valor ?? []).join(', '))
  useEffect(() => { setTexto((valor ?? []).join(', ')) }, [valor])
  const aplicar = () => {
    const lista = Array.from(new Set(texto.split(',').map(x => x.trim().slice(0, 60)).filter(Boolean)))
    onChange(lista.length ? lista : null)
  }
  return (
    <Input label={t('frm.etiquetas_riesgo')} hint={t('frm.etiquetas_riesgo_ayuda')} value={texto} disabled={disabled}
      onChange={e => setTexto(e.target.value)} onBlur={aplicar} />
  )
}
