/**
 * TrainingPage — Formación y Certificaciones
 * Catálogo de cursos, inscripciones por usuario, certificaciones con alertas de caducidad
 *
 * 16-11-2026: título del menú (nav.training); acción principal "Nuevo curso" /
 * "Nueva certificación" con icono (antes "+ Curso" con el "+" en el texto);
 * pestañas con Tabs (antes botones propios más grandes); vacíos, alertas,
 * tarjetas y estados con iconos lucide y StatusBadge (antes emojis).
 */
import { useState, useId } from 'react'
import './TrainingPage.css'
import { openConfirmGlobal } from '../context/ConfirmContext'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { trainingApi, usersApi } from '../services/api'
import type { PersonaVisible } from '../services/api'
import type { Certificacion, Curso, EstadoDeInscripcion, Inscripcion } from '../services/api/tipos-personas'
import { Button, Card, IconButton, Modal, PieDeModal, Spinner, EmptyState, StatusBadge, Table, Tabs, Select, useErroresDeCampo, Input, Pulsable, Textarea } from '../components/ui'
import { UserSelect } from '../components/ui/EntitySelect'
import type { StatusBadgeKind } from '../components/ui/StatusBadge'
import PageHeader from '../components/layout/PageHeader'
import PageShell from '../components/layout/PageShell'
import { AlertTriangle, Award, BookOpen, Clock, ExternalLink, GraduationCap, Pencil, Plus, Trash2, UserPlus, Users } from 'lucide-react'
import { useToast } from '../context/ToastContext'
import { extractErr, fmtDate } from '../utils/helpers'
import { GENERIC_ERROR_FALLBACK } from '../constants/errors'
import { useAuth } from '../context/AuthContext'
import { useAppT } from '../i18n/AppLangContext'
import { sanitizeUrl } from '../utils/security'
import DateInput from '../components/ui/DateInput'
import { DatosDeFicha } from '../components/ui/FichaLateral'
import EnlaceAFicha from '../components/fichas/EnlaceAFicha'

import { useFormatoMoneda } from '../hooks/useFormatoMoneda'
type TrainingStatus = EstadoDeInscripcion
type CourseItem = Curso
type CertItem = Certificacion

const STATUS_CFG: Record<TrainingStatus, { kind: StatusBadgeKind; label: string }> = {
  planned: { kind: 'accent', label: 'training.status_planned' },
  in_progress: { kind: 'warning', label: 'training.status_in_progress' },
  completed: { kind: 'success', label: 'training.status_completed' },
  cancelled: { kind: 'danger', label: 'training.status_cancelled' },
}


function CourseModal({ course, onClose }: { course?: CourseItem | null; onClose: () => void }) {
  const fmtMoneda = useFormatoMoneda()
  const idCampo = useId()
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const isEdit = !!course?.id
  const [form, setForm] = useState({
    title: course?.title || '',
    description: course?.description || '',
    provider: course?.provider || '',
    category: course?.category || '',
    duration_h: String(course?.duration_h ?? ''),
    url: course?.url || '',
    cost: String(course?.cost ?? ''),
  })
  const camposB = useErroresDeCampo()
  const msgB = (k: string) => camposB.de(k) ? <div className="u-field-error">{camposB.de(k)}</div> : null
  const { mutate, isPending } = useMutation({
    onMutate: () => camposB.limpiar(),
    mutationFn: (d: { title: string; description: string; provider: string; category: string; duration_h: string; url: string; cost: string }): Promise<unknown> => isEdit ? trainingApi.updateCourse(course.id, d) : trainingApi.createCourse(d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['training-courses'] }); onClose() },
    onError: (e: unknown) => { if (!camposB.recoger(e)) toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) },
  })
  return (
    <Modal open onClose={onClose} title={isEdit ? t('training.editar_curso') : t('training.new_course')}>
      <div className="u-stack-12">
        <div>
          <Input label={t('training.titulo')} id={`${idCampo}-1`} value={form.title} onChange={e => { camposB.limpiar('title'); setForm(f => ({ ...f, title: e.target.value })) }} autoFocus />{msgB('title')}</div>
        <div>
          <Input label={t('training.provider')} id={`${idCampo}-a104`} value={form.provider} onChange={e => { camposB.limpiar('provider'); setForm(f => ({ ...f, provider: e.target.value })) }} placeholder={t('training.nombre_del_proveedor')} />{msgB('provider')}</div>
        <div className="ui-rejilla-campos trn-grid3">
          <div>
            <Input label={t('training.category')} id={`${idCampo}-cat`} value={form.category} onChange={e => { camposB.limpiar('category'); setForm(f => ({ ...f, category: e.target.value })) }} placeholder={t('training.category')} />{msgB('category')}</div>
          <div>
            <Input label={t('training.horas')} id={`${idCampo}-a109`} type="number" value={form.duration_h} onChange={e => { camposB.limpiar('duration_h'); setForm(f => ({ ...f, duration_h: e.target.value })) }} placeholder={t('training.horas_del_curso')} />{msgB('duration_h')}</div>
          <div>
            <Input label={t('training.coste_moneda', { simbolo: fmtMoneda.simbolo })} id={`${idCampo}-cost`} type="number" value={form.cost} onChange={e => { camposB.limpiar('cost'); setForm(f => ({ ...f, cost: e.target.value })) }} placeholder={t('training.coste_del_curso')} aria-label={t('training.coste_del_curso')} />{msgB('cost')}</div>
        </div>
        <div>
          <Input label={t('training.url')} id={`${idCampo}-a114`} value={form.url} onChange={e => { camposB.limpiar('url'); setForm(f => ({ ...f, url: e.target.value })) }} placeholder={t('training.url_del_curso')} />{msgB('url')}</div>
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button onClick={() => mutate(form)} disabled={isPending || !form.title} loading={isPending}>{isEdit ? t('common.save') : t('training.crear_curso')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

/** Alta y corrección de una inscripción: estado, fechas, nota y observaciones. */
function InscripcionModal({ cursos, inscripcion, onClose }: { cursos: CourseItem[]; inscripcion?: Inscripcion | null; onClose: () => void }) {
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const [form, setForm] = useState({
    user_id: inscripcion?.user_id ?? '', course_id: inscripcion?.course_id ?? '', status: inscripcion?.status ?? 'planned',
    start_date: inscripcion?.start_date ?? '', end_date: inscripcion?.end_date ?? '', score: String(inscripcion?.score ?? ''), notes: inscripcion?.notes ?? '',
  })
  const poner = (k: keyof typeof form) => (e: { target: { value: string } }) => { campos.limpiar(k); setForm(f => ({ ...f, [k]: e.target.value })) }
  const campos = useErroresDeCampo()
  const { mutate, isPending } = useMutation({
    onMutate: () => campos.limpiar(),
    mutationFn: async () => {
      const datos = { ...form, start_date: form.start_date || null, end_date: form.end_date || null, score: form.score === '' ? null : Number(form.score), notes: form.notes.trim() || null }
      await (inscripcion ? trainingApi.updateEnrollment(inscripcion.id, datos) : trainingApi.enroll(datos))
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ['training-enrollments'] })
      qc.invalidateQueries({ queryKey: ['training-courses'] })
      toast.success(t(inscripcion ? 'training.inscripcion_guardada' : 'training.inscripcion_hecha'))
      onClose()
    },
    onError: (e: unknown) => { if (!campos.recoger(e)) toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) },
  })
  return (
    <Modal open onClose={onClose} title={t(inscripcion ? 'training.editar_inscripcion' : 'training.inscribir_en_un_curso')} size="sm">
      <div className="u-stack-12">
        <UserSelect label={t('training.persona_req')} value={form.user_id} onChange={id => { campos.limpiar('user_id'); setForm(f => ({ ...f, user_id: id })) }} />
        <Select error={campos.de('course_id')} label={t('training.curso_req')} placeholder={false} value={form.course_id} onChange={e => { campos.limpiar('course_id'); setForm(f => ({ ...f, course_id: e.target.value })) }}>
          <option value="">{t('training.seleccionar')}</option>
          {cursos.map(c => <option key={c.id} value={c.id}>{c.title}</option>)}
        </Select>
        <div className="ui-rejilla-campos">
          <Select error={campos.de('status')} label={t('training.estado')} placeholder={false} value={form.status} onChange={poner('status')}>
            {Object.entries(STATUS_CFG).map(([v, c]) => <option key={v} value={v}>{t(c.label)}</option>)}
          </Select>
          <Input error={campos.de('score')} label={t('training.nota_sobre_10')} type="number" min="0" max="10" step="0.1" value={form.score} onChange={poner('score')} />
          <DateInput error={campos.de('start_date')} label={t('training.inicio')} value={form.start_date} onChange={poner('start_date')} />
          <DateInput error={campos.de('end_date')} label={t('training.fin')} value={form.end_date} onChange={poner('end_date')} />
        </div>
        <Textarea error={campos.de('notes')} label={t('training.notas')} value={form.notes} onChange={poner('notes')} rows={2} />
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button onClick={() => mutate()} disabled={isPending || !form.user_id || !form.course_id} loading={isPending}>{t(inscripcion ? 'common.save' : 'training.inscribir')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

/** La inscripción para quien no gestiona la formación: lo mismo, sin tocarlo. */
function FichaDeInscripcion({ inscripcion: i, onClose }: { inscripcion: Inscripcion; onClose: () => void }) {
  const t = useAppT()
  return (
    <Modal open onClose={onClose} title={i.course_title ?? t('training.curso')} size="sm">
      <DatosDeFicha datos={[
        { clave: 'persona', etiqueta: t('training.empleado'), valor: <EnlaceAFicha tipo="persona" id={i.user_id} nombre={i.user_name} /> },
        { clave: 'estado', etiqueta: t('training.estado'), valor: t((STATUS_CFG[i.status] ?? STATUS_CFG.planned).label) },
        { clave: 'inicio', etiqueta: t('training.inicio'), valor: i.start_date && fmtDate(i.start_date) },
        { clave: 'fin', etiqueta: t('training.fin'), valor: i.end_date && fmtDate(i.end_date) },
        { clave: 'nota', etiqueta: t('training.nota'), valor: i.score != null && `${i.score}/10` },
        { clave: 'notas', etiqueta: t('training.notas'), valor: i.notes && <p className="ds-ficha__texto">{i.notes}</p> },
      ].filter(d => d.valor)} />
    </Modal>
  )
}

function CertModal({ cert, userId, onClose }: { cert?: CertItem | null; userId?: string | number | null; onClose: () => void }) {
  const idCampo = useId()
  const t = useAppT()
  const toast = useToast()
  const qc = useQueryClient()
  const isEdit = !!cert?.id
  const [form, setForm] = useState({
    user_id: String(userId || cert?.user_id || ''),
    name: cert?.name || '',
    issuer: cert?.issuer || '',
    cert_id: cert?.cert_id || '',
    obtained_at: cert?.obtained_at || '',
    expires_at: cert?.expires_at || '',
    url: cert?.url || '',
    notes: cert?.notes || '',
  })
  // Selector de personas: `/users/directory` (ficha mínima) sirve a cualquier rol; `/users` da 403 al subcontratado.
  const { data: users = [] } = useQuery<PersonaVisible[]>({
    queryKey: ['users', 'directory'],
    queryFn: () => usersApi.directory().then(r => r.data),
  })
  const campos = useErroresDeCampo()
  const msg = (k: string) => campos.de(k) ? <div className="u-field-error">{campos.de(k)}</div> : null
  const { mutate, isPending } = useMutation({
    onMutate: () => campos.limpiar(),
    mutationFn: (d: { user_id: string; name: string; issuer: string; cert_id: string; obtained_at: string; expires_at: string; url: string; notes: string }) => isEdit ? trainingApi.updateCert(cert.id, d) : trainingApi.createCert(d),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['training-certs'] }); onClose() },
    onError: (e: unknown) => { if (!campos.recoger(e)) toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)) },
  })
  return (
    <Modal open onClose={onClose} title={isEdit ? t('training.editar_certificacion') : t('training.new_cert')} size="sm">
      <div className="u-stack-12">
        {!userId && <div>
          <Select label={t('training.usuario_req')} placeholder={false} id={`${idCampo}-1`} value={form.user_id} onChange={e => { campos.limpiar('user_id'); setForm(f => ({ ...f, user_id: e.target.value })) }}>
            <option value="">{t('training.seleccionar')}</option>
            {users.map(u => <option key={u.id} value={u.id}>{u.full_name}</option>)}
          </Select>{msg('user_id')}</div>}
        <div>
          <Input label={t('training.nombre_certificacion')} id={`${idCampo}-2`} value={form.name} onChange={e => { campos.limpiar('name'); setForm(f => ({ ...f, name: e.target.value })) }} autoFocus />{msg('name')}</div>
        <div className="ui-rejilla-campos">
          <Input error={campos.de('issuer')} label={t('training.issuer')} id={`${idCampo}-a162`} value={form.issuer} onChange={e => { campos.limpiar('issuer'); setForm(f => ({ ...f, issuer: e.target.value })) }} placeholder={t('training.entidad_emisora')} />
          <Input error={campos.de('cert_id')} label={t('training.cert_id')} id={`${idCampo}-3`} value={form.cert_id} onChange={e => { campos.limpiar('cert_id'); setForm(f => ({ ...f, cert_id: e.target.value })) }} />
          <DateInput error={campos.de('obtained_at')} label={t('training.obtenida')} id={`${idCampo}-4`} value={form.obtained_at} onChange={e => { campos.limpiar('obtained_at'); setForm(f => ({ ...f, obtained_at: e.target.value })) }} />
          <DateInput error={campos.de('expires_at')} label={t('training.expires_at')} id={`${idCampo}-5`} value={form.expires_at} onChange={e => { campos.limpiar('expires_at'); setForm(f => ({ ...f, expires_at: e.target.value })) }} />
        </div>
        <div>
          <Input label={t('training.url_verificacion')} id={`${idCampo}-vurl`} aria-label={t('training.url_verificacion')} value={form.url} onChange={e => { campos.limpiar('url'); setForm(f => ({ ...f, url: e.target.value })) }} placeholder={t('training.url_de_verificacion')} />{msg('url')}</div>
        <PieDeModal>
          <Button variant="secondary" onClick={onClose}>{t('common.cancel')}</Button>
          <Button onClick={() => mutate(form)} disabled={isPending || !form.name || !form.user_id} loading={isPending}>{isEdit ? t('common.save') : t('training.anadir')}</Button>
        </PieDeModal>
      </div>
    </Modal>
  )
}

export default function TrainingPage() {
  const fmtMoneda = useFormatoMoneda()
  const t = useAppT()
  const qc = useQueryClient()
  const { user, puede } = useAuth()
  const isAdmin = puede('formacion.gestionar')
  const inscribe = puede('formacion.responsables')
  const [inscribiendo, setInscribiendo] = useState(false)
  const [inscripcion, setInscripcion] = useState<Inscripcion | null>(null)
  const [cursoFiltrado, setCursoFiltrado] = useState('')
  const [tab, setTab] = useState<'courses' | 'enrollments' | 'certs'>('courses')
  const toast = useToast()
  const [showCourseModal, setShowCourseModal] = useState(false)
  const [editingCourse, setEditingCourse] = useState<CourseItem | null>(null)
  const [showCertModal, setShowCertModal] = useState(false)
  const [editingCert, setEditingCert] = useState<CertItem | null>(null)

  const { data: courses = [], isLoading: loadC } = useQuery({
    queryKey: ['training-courses'],
    queryFn: () => trainingApi.courses({}).then(r => r.data),
  })
  const { data: certs = [], isLoading: loadCert } = useQuery({
    queryKey: ['training-certs'],
    queryFn: () => trainingApi.certs({}).then(r => r.data),
    enabled: tab === 'certs',
  })
  const { data: enrollments = [] } = useQuery({
    queryKey: ['training-enrollments'],
    queryFn: () => trainingApi.enrollments({}).then(r => r.data),
    enabled: tab === 'enrollments',
  })

  const { mutate: delCourse } = useMutation({
    mutationFn: (id: string | number) => trainingApi.deleteCourse(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['training-courses'] }),
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const { mutate: delCert } = useMutation({
    mutationFn: (id: string | number) => trainingApi.deleteCert(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ['training-certs'] }),
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const { mutate: delInscripcion } = useMutation({
    mutationFn: (id: string) => trainingApi.deleteEnrollment(id),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ['training-enrollments'] }); qc.invalidateQueries({ queryKey: ['training-courses'] }) },
    onError: e => toast.error(extractErr(e, GENERIC_ERROR_FALLBACK)),
  })
  const editarCert = (c: CertItem) => { setEditingCert(c); setShowCertModal(true) }
  const visibles = cursoFiltrado ? enrollments.filter(e => e.course_id === cursoFiltrado) : enrollments

  const expiringSoon = certs.filter((c) => c.expiring_soon && !c.is_expired)
  const expired = certs.filter((c) => c.is_expired)

  const tabs = [
    { id: 'courses', label: t('training.catalogo'), icon: <BookOpen size={14} /> },
    { id: 'enrollments', label: t('training.enrollments'), icon: <Users size={14} /> },
    { id: 'certs', label: t('training.certifications'), icon: <Award size={14} /> },
  ]
  const nuevoCurso = () => { setEditingCourse(null); setShowCourseModal(true) }
  const nuevaCert = () => { setEditingCert(null); setShowCertModal(true) }

  return (
    <PageShell>
      <PageHeader
        icon={<GraduationCap />}
        title={t('nav.training')}
        subtitle={t('training.subtitle')}
        actions={<>
          {tab === 'courses' && isAdmin && <Button icon={<Plus />} onClick={nuevoCurso}>{t('training.new_course')}</Button>}
          {tab === 'enrollments' && inscribe && <Button icon={<UserPlus />} onClick={() => setInscribiendo(true)}>{t('training.inscribir')}</Button>}
          {tab === 'certs' && <Button icon={<Plus />} onClick={nuevaCert}>{t('training.new_cert')}</Button>}
        </>}
      />

      <div className="ds-page">
        <Tabs items={tabs} active={tab} onChange={id => setTab(id as typeof tab)} ariaLabel={t('nav.training')} />

        {tab === 'certs' && (expired.length > 0 || expiringSoon.length > 0) && (
          <div className="u-stack-8">
            {expired.map((c) => (
              <div key={c.id} className="trn-alert trn-alert--danger" role="alert">
                <AlertTriangle size={16} aria-hidden="true" className="trn-alert__icon" />
                <div className="trn-alert__text"><Pulsable className="u-base-700 ficha-enlace" onClick={() => editarCert(c)}>{c.name}</Pulsable><span className="trn-alert__who">{c.user_name}</span></div>
                <span className="trn-alert__state">{t('training.expired')}</span>
              </div>
            ))}
            {expiringSoon.map((c) => (
              <div key={c.id} className="trn-alert trn-alert--warning" role="status">
                <Clock size={16} aria-hidden="true" className="trn-alert__icon" />
                <div className="trn-alert__text"><Pulsable className="u-base-700 ficha-enlace" onClick={() => editarCert(c)}>{c.name}</Pulsable><span className="trn-alert__who">{c.user_name}</span></div>
                <span className="trn-alert__state">{t('training.caduca_en_dias', { n: c.days_until_expiry ?? 0 })}</span>
              </div>
            ))}
          </div>
        )}

        {tab === 'courses' && (
          loadC ? <Spinner /> : courses.length === 0 ? (
            <EmptyState icon={<BookOpen />} title={t('training.sin_cursos')}
              description={isAdmin ? t('training.sin_cursos_desc') : t('training.sin_cursos_desc_lector')}
              action={isAdmin ? <Button icon={<Plus />} onClick={nuevoCurso}>{t('training.new_course')}</Button> : undefined} />
          ) : (
            <div className="trn-courses">
              {courses.map((c) => (
                <Card key={c.id} className="trn-course">
                  <div className="trn-course__head">
                    <div className="u-flex1-min0">
                      <div className="u-md-700">{c.title}</div>
                      {c.provider && <div className="trn-course__provider">{c.provider}</div>}
                    </div>
                    {isAdmin && (
                      <div className="trn-course__actions">
                        <IconButton variante="caja" ariaLabel={t('training.editar_curso')} onClick={() => { setEditingCourse(c); setShowCourseModal(true) }}><Pencil /></IconButton>
                        <IconButton variante="caja" tono="peligro" ariaLabel={t('training.eliminar_curso')} onClick={() => { openConfirmGlobal({ message: t('training.confirm_eliminar_curso'), onConfirm: () => delCourse(c.id), danger: true }) }}><Trash2 /></IconButton>
                      </div>
                    )}
                  </div>
                  {c.description && <div className="trn-course__desc">{c.description}</div>}
                  <div className="trn-course__meta">
                    {c.category && <StatusBadge kind="accent" caps={false}>{c.category}</StatusBadge>}
                    {c.duration_h ? <span className="trn-meta"><Clock size={12} aria-hidden="true" /> {c.duration_h} h</span> : null}
                    {c.cost && c.cost > 0 ? <span className="trn-meta">{fmtMoneda(c.cost)}</span> : null}
                    {c.url && <a href={sanitizeUrl(c.url)} target="_blank" rel="noopener noreferrer" className="trn-link"><ExternalLink size={12} aria-hidden="true" /> {t('training.ver')}</a>}
                    <Pulsable className="trn-enrolled ficha-enlace" onClick={() => { setCursoFiltrado(c.id); setTab('enrollments') }}>{t('training.n_inscritos', { n: c.enrolled || 0 })}</Pulsable>
                  </div>
                </Card>
              ))}
            </div>
          )
        )}

        {tab === 'enrollments' && (
          enrollments.length === 0 ? (
            <EmptyState icon={<Users />} title={t('training.sin_inscripciones')} description={t('training.sin_inscripciones_desc')}
              action={inscribe ? <Button icon={<UserPlus />} onClick={() => setInscribiendo(true)}>{t('training.inscribir')}</Button> : undefined} />
          ) : (
            <div className="u-stack-10">
            <Select suelto placeholder={false} aria-label={t('training.curso')} value={cursoFiltrado} onChange={e => setCursoFiltrado(e.target.value)}>
              <option value="">{t('training.todos_los_cursos')}</option>
              {courses.map(c => <option key={c.id} value={c.id}>{c.title}</option>)}
            </Select>
            <div className="ds-card ds-card--plano">
              <Table
                data={visibles}
                onRowClick={setInscripcion}
                columns={[
                  { key: 'user_name', label: t('training.empleado'), render: (_v, e) => <span className="u-base-600"><EnlaceAFicha tipo="persona" id={e.user_id} nombre={e.user_name} /></span> },
                  { key: 'course_title', label: t('training.curso'), render: (_v, e) => <span className="trn-base">{e.course_title}</span> },
                  { key: 'status', label: t('training.estado'), render: (_v, e) => {
                    const sc = STATUS_CFG[e.status || 'planned'] || STATUS_CFG.planned
                    return <StatusBadge kind={sc.kind} caps={false}>{t(sc.label)}</StatusBadge>
                  } },
                  { key: 'start_date', label: t('training.inicio'), render: (_v, e) => <span className="u-text2-sm">{fmtDate(e.start_date)}</span> },
                  { key: 'end_date', label: t('training.fin'), render: (_v, e) => <span className="u-text2-sm">{fmtDate(e.end_date)}</span> },
                  { key: 'score', label: t('training.nota'), render: (_v, e) => <span className={`trn-score${e.score && e.score >= 7 ? ' trn-score--good' : e.score ? ' trn-score--low' : ''}`}>{e.score ? `${e.score}/10` : '—'}</span> },
                  ...(inscribe ? [{ key: 'acciones', label: '', render: (_v: unknown, e: Inscripcion) => (
                    <IconButton variante="caja" tono="peligro" ariaLabel={t('training.eliminar_inscripcion')}
                      onClick={ev => { ev.stopPropagation(); openConfirmGlobal({ message: t('training.confirm_eliminar_inscripcion'), onConfirm: () => delInscripcion(e.id), danger: true }) }}><Trash2 /></IconButton>
                  ) }] : []),
                ]}
              />
            </div>
            </div>
          )
        )}

        {tab === 'certs' && (
          loadCert ? <Spinner /> : certs.length === 0 ? (
            <EmptyState icon={<Award />} title={t('training.sin_certificaciones')} description={t('training.sin_certificaciones_desc')}
              action={<Button icon={<Plus />} onClick={nuevaCert}>{t('training.new_cert')}</Button>} />
          ) : (
            <div className="u-stack-8">
              {certs.map((c) => (
                <div key={c.id} className={`ds-card ds-card--compacto trn-cert${c.is_expired ? ' trn-cert--expired' : c.expiring_soon ? ' trn-cert--soon' : ''}`}>
                  <div className="trn-cert__icon" aria-hidden="true"><Award size={18} /></div>
                  <div className="u-flex1-min0">
                    <div className="u-base-700"><Pulsable className="ficha-enlace" onClick={() => editarCert(c)}>{c.name}</Pulsable>{c.issuer && <span className="trn-cert__issuer">{c.issuer}</span>}</div>
                    {c.notes && <div className="u-text2-sm">{c.notes}</div>}
                    <div className="u-text2-sm-mt2"><EnlaceAFicha tipo="persona" id={c.user_id} nombre={c.user_name} />{c.cert_id && <span className="trn-cert__id">#{c.cert_id}</span>}{c.obtained_at && <span className="trn-ml8">· {t('training.obtenida_el', { fecha: fmtDate(c.obtained_at) })}</span>}</div>
                  </div>
                  <div className="trn-cert__expiry">
                    {c.expires_at ? <div className="trn-cert__state">{c.is_expired ? t('training.expired') : t('training.caduca_el', { fecha: fmtDate(c.expires_at) })}</div> : <div className="trn-meta">{t('training.no_expiry')}</div>}
                  </div>
                  {c.url && <a href={sanitizeUrl(c.url)} target="_blank" rel="noopener noreferrer" className="trn-link"><ExternalLink size={12} aria-hidden="true" /> {t('training.verify')}</a>}
                  <IconButton variante="caja" ariaLabel={t('training.editar_certificacion')} onClick={() => { setEditingCert(c); setShowCertModal(true) }}><Pencil /></IconButton>
                  <IconButton variante="caja" tono="peligro" ariaLabel={t('training.eliminar_certificacion')} onClick={() => { openConfirmGlobal({ message: t('training.confirm_eliminar_cert'), onConfirm: () => delCert(c.id), danger: true }) }}><Trash2 /></IconButton>
                </div>
              ))}
            </div>
          )
        )}
      </div>

      {showCourseModal && <CourseModal course={editingCourse} onClose={() => { setShowCourseModal(false); setEditingCourse(null) }} />}
      {inscribiendo && <InscripcionModal cursos={courses} onClose={() => setInscribiendo(false)} />}
      {inscripcion && (inscribe
        ? <InscripcionModal cursos={courses} inscripcion={inscripcion} onClose={() => setInscripcion(null)} />
        : <FichaDeInscripcion inscripcion={inscripcion} onClose={() => setInscripcion(null)} />)}
      {showCertModal && <CertModal cert={editingCert} userId={!isAdmin ? user?.id : null} onClose={() => { setShowCertModal(false); setEditingCert(null) }} />}
    </PageShell>
  )
}
