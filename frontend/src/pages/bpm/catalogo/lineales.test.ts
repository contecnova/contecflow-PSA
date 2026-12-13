import { describe, expect, it } from 'vitest'
import { ESTRUCTURA_CATALOGO } from './estructura'
import { ESTRUCTURA_LINEAL } from './estructuraLineal'
import { cargarTextosCatalogo, construirCatalogo, construirLineales } from './index'
import zhPropio from './textos/zh'
import en from './textosLineales/en'
import es from './textosLineales/es'
import zh from './textosLineales/zh'

const CATEGORIAS_DE_LA_PAGINA = ['proyectos', 'finanzas', 'rrhh', 'servicedesk', 'crm', 'admin']
const t = (k: string) => k

describe('procesos lineales del catálogo (los 44 sembrados por el backend; 24-11-2026: + portal_conversation y 3 de Certificaciones; 29-11-2026: + product_release)', () => {
  it('son 44, sin colisión con los procesos de diagrama propio', () => {
    expect(ESTRUCTURA_LINEAL).toHaveLength(100)  // 13-12-2026: + 4 de los bloques 5-7 del portal (PENDIENTE 76: portal_security_alert, portal_training_assignment, portal_self_service, local_storage_migration); + 5 de FDE (PENDIENTE 75) y + 4 del portal de valor (PENDIENTE 76: portal_client_approval, portal_online_payment, portal_executive_report, portal_request_voting); 09-12-2026: + sso_federated_access (PENDIENTE 63); + pentest_automatico; + dr_drill (PENDIENTE 54, DR); + 5 de PENDIENTE 54; + storage_destination_change (PENDIENTE 52); + form_ai_answers (PENDIENTE 49); 09-12-2026: recontado (76 medidos) + platform_update (PENDIENTE 53); 30-11-2026: + audit_ai_assist (auditorías F7); 30-11-2026: + workflow_common_core (D-01); 30-11-2026: + external_audit y supplier_audit (auditorías F5); 30-11-2026: + 12 del inventario GRC/BPM; 30-11-2026: ticket_to_pr (del ticket al PR) no cuenta: tiene diagrama propio en estructura.ts; 30-11-2026: + audit_program, layered_process_audit y lpa_escalation (auditorías F3); 30-11-2026: + document_media_transcription y portal_knowledge_question (gestor documental F5); 29-11-2026: + bot_identity_link; 30-11-2026: + superadmin_company_access; + metric_certification y analytics_question_review (motor analítico F6); + document_periodic_review y document_retention_disposition (gestor documental F1); + audit_execution y audit_nonconformity_capa (auditorías F0); + audit_template_publication (auditorías F1)
    const propios = new Set(ESTRUCTURA_CATALOGO.map((e) => e.id))
    const ids = ESTRUCTURA_LINEAL.map((e) => e.id)
    expect(new Set(ids).size).toBe(ids.length)
    for (const id of ids) expect(propios.has(id), id).toBe(false)
  })

  it('cada idioma tiene exactamente los mismos procesos y el mismo número de pasos', () => {
    const ids = ESTRUCTURA_LINEAL.map((e) => e.id).sort()
    for (const [idioma, d] of [['es', es], ['en', en], ['zh', zh]] as const) {
      expect(Object.keys(d).sort(), idioma).toEqual(ids)
      for (const e of ESTRUCTURA_LINEAL) {
        const x = d[e.id]
        expect(x.steps.length, `${idioma} ${e.id}`).toBe(e.pasos)
        for (const v of [x.name, x.description, ...x.steps]) expect(v.trim().length, `${idioma} ${e.id}`).toBeGreaterThan(0)
      }
    }
  })

  it('la categoría de cada uno es una de las que filtra la página', () => {
    for (const e of ESTRUCTURA_LINEAL) expect(CATEGORIAS_DE_LA_PAGINA, e.id).toContain(e.category)
  })

  it('el inglés y el chino no son copia del castellano', () => {
    for (const e of ESTRUCTURA_LINEAL) {
      expect(en[e.id].name === es[e.id].name && en[e.id].description === es[e.id].description, `en ${e.id}`).toBe(false)
      expect(zh[e.id].name, `zh ${e.id}`).not.toBe(es[e.id].name)
    }
  })

  it('el diagrama lleva los pasos del idioma: inicio, tareas y fin', () => {
    const xmlEn = construirLineales(en).find((p) => p.id === 'invoice_workflow')!.bpmn
    const xmlZh = construirLineales(zh).find((p) => p.id === 'invoice_workflow')!.bpmn
    expect(xmlEn).toContain('<bpmn:startEvent id="StartEvent_1" name="Draft">')
    expect(xmlEn).toContain('<bpmn:endEvent id="EndEvent_5" name="Paid or cancelled">')  // 30-11-2026: pasos reales (inventario GRC/BPM)
    expect(xmlEn).toContain('name="Sent"')
    expect(xmlZh).toContain('name="已发送"')
    expect(xmlZh).not.toContain('Emitida')
  })

  it('construirCatalogo los añade a los de diagrama propio y sin ellos sigue igual que antes', () => {
    const sin = construirCatalogo(zhPropio, t)
    expect(sin.some((p) => p.id === 'invoice_workflow')).toBe(false)
    const con = construirCatalogo(zhPropio, t, zh)
    expect(con.length).toBe(sin.length + 100)  // 13-12-2026: + 4 del portal de servicio (PENDIENTE 76, bloques 5-7: portal_security_alert, portal_training_assignment, portal_self_service, local_storage_migration); 13-12-2026: + 5 de FDE (PENDIENTE 75) y + 4 del portal de valor (PENDIENTE 76); 09-12-2026: + sso_federated_access (PENDIENTE 63); + pentest_automatico; + dr_drill (PENDIENTE 54, DR); + 5 de PENDIENTE 54; + storage_destination_change (PENDIENTE 52); + form_ai_answers (PENDIENTE 49); 09-12-2026: recontado (76 medidos) + platform_update (PENDIENTE 53); 30-11-2026: + audit_ai_assist (auditorías F7); 30-11-2026: + workflow_common_core (D-01); 30-11-2026: + 2 de auditorías F5 (external_audit, supplier_audit); 30-11-2026: + 12 del inventario GRC/BPM; 30-11-2026: + 3 de auditorías F3 y + 2 del gestor documental F5 que faltaban aquí (son todos los lineales); 24-11-2026: + portal_conversation; + 3 de Certificaciones (migración 212); 29-11-2026: + product_release; + bot_identity_link; 30-11-2026: + superadmin_company_access; + 2 del motor analítico F6; + 2 del gestor documental F1 + audit_execution y audit_nonconformity_capa (auditorías F0, faltaba aquí); + audit_template_publication (auditorías F1)
  })

  it('no inventa responsable ni SLA que el origen no tiene', () => {
    for (const p of construirLineales(en)) {
      expect(p.owner).toBe('')
      expect(p.sla).toBe('')
    }
  })

  it('carga los textos lineales por idioma y cae al castellano con uno desconocido', async () => {
    expect((await cargarTextosCatalogo('zh')).lineales.invoice_workflow.name).toBe(zh.invoice_workflow.name)
    expect((await cargarTextosCatalogo('xx')).lineales.invoice_workflow.name).toBe(es.invoice_workflow.name)
  })
})
