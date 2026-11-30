// Textos de los procesos lineales del catálogo BPM — en. Misma forma en los tres
// idiomas (ver tipos.ts): nombre, descripción y un texto por paso. 
import type { TextosLineales } from '../tipos'

const textos: TextosLineales = {
  "ticket_assignment_ml": {
    "name": "Smart Assignment (ML)",
    "description": "Automatic routing of the ticket to the best-suited agent.",
    "steps": [
      "Ticket created",
      "Extract features",
      "Predict agent",
      "Check workload",
      "Assign"
    ]
  },
  "auto_resolution": {
    "name": "Auto-Resolution",
    "description": "AI-driven suggestion and automatic application of a resolution.",
    "steps": [
      "Incoming ticket",
      "Find similar",
      "Confidence score",
      "Suggest reply",
      "Auto-close"
    ]
  },
  "alert_correlation": {
    "name": "Alert Correlation",
    "description": "Grouping of related alerts into a single incident.",
    "steps": [
      "Incoming alert",
      "Find correlation",
      "Group",
      "Create parent incident",
      "Notify"
    ]
  },
  "voice_agent_ivr": {
    "name": "Voice Agent / IVR",
    "description": "Conversational flow of the voice agent for support.",
    "steps": [
      "Incoming call",
      "Identify user",
      "Intent detection",
      "Resolve / escalate",
      "End call"
    ]
  },
  "multichannel_intake": {
    "name": "Multi-Channel Intake",
    "description": "Receiving tickets from email, chat, portal and mobile. With no recipient company (an address or number of no company, with several companies) the message is ignored and no ticket is opened. An address or number declared by several companies goes to the only one that has verified ownership; if none has, it is ignored.",
    "steps": [
      "Incoming message",
      "Identify the recipient company (ignored without one)",
      "Normalise channel",
      "Extract data",
      "Create ticket",
      "Confirmation"
    ]
  },
  "escalation_routing": {
    "name": "Escalation",
    "description": "Escalation rules by SLA, priority and on-call.",
    "steps": [
      "Threshold check",
      "Identify destination",
      "Notify",
      "Re-assign",
      "Audit"
    ]
  },
  "sla_monitoring": {
    "name": "SLA Monitoring",
    "description": "Continuous monitoring of the ticket's SLA deadlines.",
    "steps": [
      "Ticket open",
      "OK",
      "At risk",
      "Breach",
      "Report"
    ]
  },
  "oncall_scheduling": {
    "name": "On-Call Scheduling",
    "description": "Rotation and assignment of on-call shifts.",
    "steps": [
      "Define rotation",
      "Assign shift",
      "Notify",
      "Activate on-call",
      "End shift"
    ]
  },
  "cab_review": {
    "name": "CAB Committee",
    "description": "CAB review and approval meeting.",
    "steps": [
      "Pending changes",
      "Convene CAB",
      "Discussion",
      "Vote",
      "Decision recorded"
    ]
  },
  "change_impact_analysis": {
    "name": "Impact Analysis",
    "description": "Impact assessment on the CMDB and services.",
    "steps": [
      "Proposed change",
      "Identify affected CIs",
      "Calculate risk",
      "Document",
      "Attach to RFC"
    ]
  },
  "change_rollout": {
    "name": "Staged Rollout",
    "description": "Phased rollout with checkpoints.",
    "steps": [
      "Approved",
      "Pilot",
      "Wave 1",
      "Wave 2",
      "Production",
      "Closure"
    ]
  },
  "rca_wizard": {
    "name": "RCA Assistant",
    "description": "Guided root cause investigation (5 Whys).",
    "steps": [
      "Define problem",
      "Gather data",
      "5 Whys",
      "Root cause",
      "Action plan"
    ]
  },
  "kedb_lookup": {
    "name": "Known Error Database",
    "description": "Lookup and suggestion of existing solutions.",
    "steps": [
      "Symptoms detected",
      "Search KEDB",
      "Match score",
      "Apply workaround",
      "Feedback"
    ]
  },
  "kb_authoring": {
    "name": "KB Article Authoring",
    "description": "Editorial cycle of knowledge base articles (including AI-generated ones, which start as drafts); published articles are indexed in the common knowledge index.",
    "steps": [
      "Draft",
      "Review",
      "Published",
      "Maintenance",
      "Archived"
    ]
  },
  "smart_catalog": {
    "name": "Smart Catalogue",
    "description": "Service catalogue with contextual suggestions.",
    "steps": [
      "Customer searches",
      "AI recommendations",
      "Selection",
      "Request",
      "Tracking"
    ]
  },
  "project_lifecycle": {
    "name": "Project Lifecycle",
    "description": "Project states from planning to closure.",
    "steps": [
      "Planning",
      "Active",
      "On hold",
      "Paused",
      "Completed",
      "Closed"
    ]
  },
  "task_workflow": {
    "name": "Task Workflow",
    "description": "Standard states of an agile task.",
    "steps": [
      "Backlog",
      "To-do",
      "In progress",
      "Blocked",
      "Review",
      "Done"
    ]
  },
  "project_phase": {
    "name": "Project Phases",
    "description": "Milestones per phase and gate approval.",
    "steps": [
      "Initiation",
      "Design",
      "Build",
      "Testing",
      "Acceptance",
      "Closure"
    ]
  },
  "task_auto_assignment": {
    "name": "Task Auto-Assignment",
    "description": "ML assigns the task to the most suitable team member.",
    "steps": [
      "Task created",
      "Extract required skills",
      "Score per user",
      "Capacity",
      "Assign"
    ]
  },
  "multi_level_approval": {
    "name": "Multi-Level Approval",
    "description": "Approval chain with escalation and delegation.",
    "steps": [
      "Request",
      "Level 1",
      "Level 2",
      "Final decision",
      "Notification"
    ]
  },
  "invoice_workflow": {
    "name": "Invoice Workflow",
    "description": "Issuing, sending and reconciling invoices.",
    "steps": [
      "Draft",
      "Issued",
      "Sent",
      "Paid",
      "Closed"
    ]
  },
  "churn_prediction": {
    "name": "Churn Prediction",
    "description": "Early detection of at-risk customers.",
    "steps": [
      "Collect features",
      "ML inference",
      "Score",
      "Alert CSM",
      "Retention plan"
    ]
  },
  "anomaly_detection": {
    "name": "Login Anomaly Detection",
    "description": "Identification of unusual access patterns.",
    "steps": [
      "Login event",
      "Baseline check",
      "Anomaly score",
      "Alert SecOps",
      "Block"
    ]
  },
  "revenue_forecast": {
    "name": "Revenue Forecasting",
    "description": "Revenue projection based on the pipeline.",
    "steps": [
      "Pipeline snapshot",
      "Weight opportunities",
      "Predictive model",
      "Generate forecast",
      "Publish"
    ]
  },
  "incident_predictions": {
    "name": "Incident Predictions",
    "description": "Prediction of MTTR and ticket volume.",
    "steps": [
      "Historical data",
      "Train",
      "Inference",
      "Dashboard",
      "Retrain"
    ]
  },
  "semantic_feedback": {
    "name": "Semantic Feedback Loop",
    "description": "Continuous learning from user feedback.",
    "steps": [
      "AI prediction",
      "Receive feedback",
      "Label",
      "Retrain",
      "Deploy v+1"
    ]
  },
  "project_overrun_ml": {
    "name": "Overrun Prediction",
    "description": "ML to anticipate project deviations.",
    "steps": [
      "Project snapshot",
      "Inference",
      "Risk",
      "Alert PM",
      "Mitigation"
    ]
  },
  "resource_forecast": {
    "name": "Resource Forecast",
    "description": "Projection of capacity vs. demand.",
    "steps": [
      "Current capacity",
      "Expected demand",
      "Gap analysis",
      "Staffing plan",
      "Publish"
    ]
  },
  "training_plan": {
    "name": "Training Plan",
    "description": "Assignment and tracking of courses.",
    "steps": [
      "Detect gap",
      "Assign course",
      "In progress",
      "Completed",
      "Certified"
    ]
  },
  "onboarding": {
    "name": "Employee Onboarding",
    "description": "Joining and initial training.",
    "steps": [
      "Pre-boarding",
      "Day 1",
      "Week 1",
      "Month 1",
      "Confirmation"
    ]
  },
  "governance_compliance": {
    "name": "Governance Compliance",
    "description": "Periodic verification of governance controls.",
    "steps": [
      "Define control",
      "Audit",
      "Findings",
      "Remediation",
      "Closure"
    ]
  },
  "esign_workflow": {
    "name": "Electronic Signature",
    "description": "Request, signing and filing of a document.",
    "steps": [
      "Prepare",
      "Send for signing",
      "Signed",
      "File",
      "Notify"
    ]
  },
  "uat_acceptance": {
    "name": "UAT — User Acceptance Testing",
    "description": "Acceptance of deliverables by the customer.",
    "steps": [
      "UAT plan",
      "Execution",
      "Defects",
      "Re-test",
      "Accepted"
    ]
  },
  "workflow_blueprint": {
    "name": "Workflow Blueprint",
    "description": "Visual design of declarative Service Desk workflows.",
    "steps": [
      "Draft",
      "Compile rules",
      "Publish",
      "In use",
      "Archived"
    ]
  },
  "automation_workflow": {
    "name": "Automation Workflow",
    "description": "Triggers + conditions + programmatic actions.",
    "steps": [
      "Draft",
      "Active",
      "Triggered",
      "Paused",
      "Archived"
    ]
  },
  "data_import": {
    "name": "Data Import",
    "description": "Bulk CSV / Excel upload.",
    "steps": [
      "Upload file",
      "Validation",
      "Processing",
      "Completed",
      "Report"
    ]
  },
  "jira_sync": {
    "name": "Jira Synchronisation",
    "description": "Continuous two-way sync with Jira.",
    "steps": [
      "Pull Jira",
      "Diff",
      "Push local",
      "Reconcile",
      "Next cycle"
    ]
  },
  "etl_pipeline": {
    "name": "ETL Pipeline",
    "description": "Extraction, transformation and loading into the data warehouse.",
    "steps": [
      "Extract",
      "Transform",
      "Validate",
      "Load",
      "Quality check"
    ]
  },
  "data_governance_review": {
    "name": "Data Governance Review",
    "description": "Approval of datasets and access policies. Cataloguing and classifying includes the sensitivity of the semantic layer columns of the analytics engine (public, internal, personal, salary).",
    "steps": [
      "Catalogue",
      "Classify",
      "Approval",
      "Published",
      "Audit"
    ]
  },
  "portal_conversation": {
    "name": "Portal conversation (chat and calls)",
    "description": "Operator-customer chat (formal conversations, collaboration chat and Support live chat): validated attachments (content, AV/DLP, types and size per company); voice or video call started only by the operator, the customer accepts or declines; recorded only if the company allows it, the operator proposes it and the customer consents (consent can be withdrawn).",
    "steps": [
      "Customer message",
      "Validate attachments (content, AV/DLP)",
      "GRC policy and approval",
      "Operator reply",
      "Operator starts voice or video call",
      "Customer accepts or declines",
      "Customer recording consent (optional; can be withdrawn)",
      "Call and wrap-up",
      "Conversation handled"
    ]
  },
  "cert_program": {
    "name": "Certification programme",
    "description": "Scope, statement of applicability, implementation, independent testing, audits and certificate (ISO 27001, TISAX, NIS2, SOX, J-SOX, IEC 62443).",
    "steps": [
      "Scope and objectives",
      "Gap and risk analysis",
      "Statement of applicability",
      "Control implementation",
      "Effectiveness testing (another person)",
      "Internal audit",
      "Management review",
      "Certification audit",
      "Certificate in force"
    ]
  },
  "cert_audit_capa": {
    "name": "Audit, finding and corrective action",
    "description": "From the audit to closing the finding: corrective action as a task, effectiveness check and closure by another person.",
    "steps": [
      "Audit planned",
      "Samples and fieldwork",
      "Finding recorded",
      "Corrective action (task)",
      "Action done",
      "Effectiveness check (another person)",
      "Finding corrected",
      "Closure (not the corrector)"
    ]
  },
  "nis2_incident": {
    "name": "NIS2 reportable incident",
    "description": "Significant incident from the Service Desk with the 24 h, 72 h and 1 month clocks and the log of communications to the authority.",
    "steps": [
      "Incident detected (ticket)",
      "Significance assessment",
      "Early warning (24 h)",
      "Notification (72 h)",
      "Intermediate reports",
      "Final report (1 month)",
      "Closure and lessons"
    ]
  },
  "product_release": {
    "name": "Product release: independent review → SBOM → signing → deployment",
    "description": "contecflow goes to production per release: another person reviews every commit, the SBOM and dependency analysis are generated, the tag is signed with its manifest and the tag is deployed (no hooks or CI).",
    "steps": [
      "Changes on main with full test run",
      "Release status",
      "Independent review (another person)",
      "SBOM and dependency analysis",
      "Manifest and signed tag",
      "Tag deployment",
      "Evidence in Certifications"
    ]
  },
  "bot_identity_link": {
    "name": "Link a person with the Teams bot",
    "description": "The Teams bot recognises who is writing only through the link to their Entra ID identity (tenant + aadObjectId, signed by Microsoft), never by their display name. The person requests a one-time code in their profile and writes it to the bot; without a link the bot identifies nobody and explains how to link.",
    "steps": [
      "Request a code in the profile (30 min; only its hash is stored)",
      "Write «link <code>» to the bot",
      "Check Microsoft signature, code and the company's tenant",
      "Store the tenant + aadObjectId link (audited)",
      "The bot recognises through the link (without it, asks to link)",
      "Remove the link (person, administrator or GDPR)"
    ]
  },
  "superadmin_company_access": {
    "name": "Superadmin access to a company's data",
    "description": "The platform superadmin only sees or changes a company's data after choosing it with a reason and an expiry; the session is then filtered and watched like any user of that company, under the superadmin's own identity. Choosing, switching and leaving are recorded in the company's audit log and in the platform's, and reads go to an aggregated log per time window that the company's administrators can see.",
    "steps": [
      "Choose a company in the selector (superadmin only)",
      "Give a reason and a duration (capped)",
      "Audit the choice in the company and on the platform",
      "Work with the session filtered to that company (own identity)",
      "Record aggregated reads per time window (SUPERADMIN_READ)",
      "Leave, switch or expire (audited)",
      "Review by the company's administrators (audit log and compliance report)"
    ]
  },
  "metric_certification": {
    "name": "Metric certification",
    "description": "A metric in the analytics catalogue goes from proposed to certified: trial against the data, business review and certification by an administrator other than the author (segregation of duties). Only certified metrics answer questions, reports and alerts; they are reviewed periodically and retired when they stop being valid.",
    "steps": [
      "Proposal (author)",
      "Trial and validation against the data",
      "Business review",
      "Certification (administrator other than the author)",
      "Published in the catalogue",
      "Periodic review",
      "Retirement (audited)"
    ]
  },
  "analytics_question_review": {
    "name": "Analytics question review",
    "description": "A question rated negatively, or answered with fragile confidence, is reviewed: the semantic layer or the catalogue is corrected, or it is validated as an example for the question bank; confidence drift is then watched.",
    "steps": [
      "Negative rating or fragile confidence",
      "Triage",
      "Catalogue correction or validated example",
      "Published in the example bank",
      "Drift watched"
    ]
  },
  "document_periodic_review": {
    "name": "Periodic document review",
    "description": "Current documents whose type sets a review every N months are reviewed on time: the daily job notifies the author when it is due; whoever reviews it marks it as reviewed (audited) or uploads a new version, which goes through the type's approval again.",
    "steps": [
      "Current version with the type's review period (months)",
      "Notify the author when due (daily job)",
      "Review the content",
      "Mark as reviewed or upload a new version",
      "Approval of the new version if the type requires it",
      "Next review deadline"
    ]
  },
  "document_retention_disposition": {
    "name": "Disposition at the end of retention",
    "description": "When a document's retention expires (the longer of its type's and its folder's), depending on the type it goes to the recycle bin, awaits a management decision (delete or keep for more days) or is kept. Anything matching a legal hold is left untouched; the recycle bin is purged after the company's number of days, except what is on hold.",
    "steps": [
      "Retention expired (type and folder)",
      "Check legal hold (also by folder)",
      "Type disposition: recycle bin, decision or keep",
      "Management decision (delete or keep)",
      "Recycle bin with restore",
      "Purge after the company's days (except on hold)",
      "Chained audit of every step"
    ]
  },
  "audit_execution": {
    "name": "Audit lifecycle",
    "description": "An audit of any type (5S, LPA, ISO, supplier, inspection, certification…) from planning to closure: it is assigned to an auditor independent of the audited area if the type requires it, carried out on the frozen version of the form (on mobile, also offline), submitted, reviewed by another person and closed with a score and traffic light; never as favourable with an open major nonconformity.",
    "steps": [
      "Planned (plan, programme or by hand)",
      "Assigned (independent auditor if the type requires it)",
      "In progress on the frozen form version",
      "Answers and evidence (photos, signature, location only if the type asks for it)",
      "Submitted (mandatory answers and evidence complete)",
      "Review (another person)",
      "Findings proposed from each failed answer",
      "Closed with score and traffic light (not favourable with an open major NC)"
    ]
  },
  "audit_nonconformity_capa": {
    "name": "Finding, nonconformity and action",
    "description": "From finding to closure in any audit (generalises the Certifications one): classification, immediate containment, root-cause analysis with the chosen method (simple, 5 whys, Ishikawa, 8D), corrective or preventive action created as a task, effectiveness check by another person after the due period and closure by someone who did not correct it; or routing to a risk or an improvement idea.",
    "steps": [
      "Finding recorded and classified",
      "Containment or on-the-spot correction",
      "Root-cause analysis (simple, 5 whys, Ishikawa, 8D)",
      "Corrective or preventive action (task)",
      "Action done",
      "Effectiveness check (another person, after the due period)",
      "Route: action, risk or improvement",
      "Closure (not by whoever corrected it)"
    ]
  },
  "audit_template_publication": {
    "name": "Publishing a form template",
    "description": "A form template (audits and, later on, the other forms) goes from draft to published: it is designed in the builder, translated, fully validated and published by a person (a different one if the company separates design from publishing). The published version is frozen with its fingerprint and is the one new audits use; to change it a new version is opened and compared with the previous one, which is kept.",
    "steps": [
      "Draft (new, duplicated, imported or generated from a standard)",
      "Builder: sections, questions, logic, weights and evidence",
      "Translation of the texts into the version languages (reviewed by a person)",
      "Full validation (types, logic without cycles, weights, texts)",
      "Publishing (another person if the company separates design and publishing)",
      "Version frozen with a SHA-256 fingerprint and made current",
      "Changes in a new version, with differences; the previous one is kept"
    ]
  }
}

export default textos
