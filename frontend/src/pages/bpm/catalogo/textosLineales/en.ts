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
    "description": "Committee review and approval of a change: project or ITIL, with the same quorum rules, votes in a single table and the change’s requester without a vote (recorded segregation of duties).",
    "steps": [
      "Pending changes",
      "Convene CAB (without the requester)",
      "Discussion",
      "Vote (common quorum; the requester does not vote)",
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
    "description": "Knowledge base article: draft, review by a reviewer (publish or send back with a reason), published and indexed; a sweep flags stale and contradictory articles and collects unanswered questions; finally, archived.",
    "steps": [
      "Draft",
      "Sent to review",
      "Review: publish or send back with a reason",
      "Published and indexed",
      "Review of stale articles, contradictions and gaps (sweep)",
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
    "description": "Invoice lifecycle: draft, prior approval when the company has an invoice workflow, sent, overdue when not collected, and paid or cancelled (cancelling releases what was billed). Every change is audited.",
    "steps": [
      "Draft",
      "Approval (when the company has an invoice workflow)",
      "Sent",
      "Overdue (if not collected on time)",
      "Paid or cancelled"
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
    "description": "Security events go through detection rules (brute force, credentials, MFA, new country, Tor, VPN, escalation, API abuse); the anomaly is logged with its severity and a detection that an analyst turns into an incident, contains or dismisses, and resolves. It does not lock accounts by itself.",
    "steps": [
      "Security event (login, MFA, ABAC, rate limit)",
      "Detection rules (threshold per window or 30-day history)",
      "Login anomaly with its severity",
      "Open or accumulate the detection (MITRE, kill chain)",
      "Incident opened by an analyst (investigating)",
      "Contain or mark as false positive",
      "Resolve"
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
    "description": "Project risk from a single source: current status and forecast, one risk light and an alert at the level set by the company.",
    "steps": [
      "Project snapshot",
      "Current status and forecast",
      "Single risk light",
      "Alert at the company level",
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
    "description": "Client acceptance of deliverables in the portal: the team prepares the session with its cases and environment (test credentials are stored encrypted), the client with approval rights runs the cases (pending, passed, failed or skipped), reports defects and signs off as passed, failed or conditional; any other result is rejected.",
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
      "Server recording and transcript (company egress; confidential: local STT only)",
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
      "Manifest and signed tag (mandatory in production)",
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
      "Record aggregated reads per time window (audited)",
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
    "description": "An audit of any type (5S, LPA, ISO, supplier, inspection, certification…) from planning to closure: it is assigned to an auditor who is not the owner of the audited scope if the type requires independence; a single auditor carries it out on the frozen version of the form, scored as they go with the same logic in the browser and on the server; photos and attachments go to Documents and signatures are drawn on screen; it can also be done on a phone without a connection (PWA): the audit is downloaded, the work stays encrypted on the device and is synced when the network is back, and if someone else took it in the meantime it is saved as a copy to be resolved; it is submitted complete with a score and traffic light, reviewed by another person (proposed findings become findings), the PDF report is issued with the company branding and it is closed with a conclusion; never as favourable with an open major nonconformity.",
    "steps": [
      "Planned (plan, programme or by hand)",
      "Assigned (the auditor is not the scope owner if the type requires independence)",
      "In progress: one auditor locks it and answers on the frozen form version (also offline on a phone)",
      "Answers scored as they go; photos and attachments in Documents; on-screen signature (location only if the type asks for it); offline, an encrypted queue that syncs when the network is back (conflicts saved as a copy); photos reviewed before saving (faces blurred) and video compressed on the device; area QR scanned with the camera to check the site; also offline for whoever performs it from outside",
      "Submitted (complete, with the type’s score and traffic light)",
      "Review by another person: proposed findings become findings",
      "Auditee signature if the type asks for it and PDF report with the company branding",
      "Closed with a conclusion (never favourable with an open major NC)"
    ]
  },
  "audit_nonconformity_capa": {
    "name": "Finding, nonconformity and action",
    "description": "From finding to closure in any audit (generalises the Certifications one and both appear in the same inbox): classification allowed by the type, immediate containment or on-the-spot correction, root-cause analysis with the chosen method (simple, 5 whys, Ishikawa, 8D), containment, corrective, preventive or improvement action created as a task, effectiveness check by another person from the scheduled date and closure by someone who did not correct it; or routing to an existing risk or lesson learned.",
    "steps": [
      "Finding recorded and classified (as the type allows)",
      "Containment or on-the-spot correction",
      "Root-cause analysis (simple, 5 whys, Ishikawa, 8D)",
      "Containment, corrective, preventive or improvement action (task)",
      "Action done (the task is closed and the check is scheduled)",
      "Effectiveness check (another person, from the scheduled date)",
      "Route: action, risk or lesson learned",
      "Closure (not by whoever corrected it or performed its actions)"
    ]
  },
  "audit_template_publication": {
    "name": "Publishing a form template",
    "description": "A form template (audits and the questionnaires of PIRs, review cycles, ALM handover acts, public forms and the Service Desk, each with its module's rules) goes from draft to published: it is designed in the common builder, translated with the engine's translator, fully validated and published by a person (a different one if the company separates design from publishing). The published version is frozen with its fingerprint and is the one new audits use; to change it a new version is opened and compared with the previous one, which is kept.",
    "steps": [
      "Draft (new, duplicated, imported or generated from a standard)",
      "Builder: sections, questions, logic, weights and evidence",
      "Translation of the texts into the version languages (reviewed by a person)",
      "Full validation (types, logic without cycles, weights, texts)",
      "Publishing (another person if the company separates design and publishing)",
      "Version frozen with a SHA-256 fingerprint and made current",
      "Changes in a new version, with differences; the previous one is kept"
    ]
  },
  "document_media_transcription": {
    "name": "Video and audio transcription",
    "description": "A video or audio version in the document manager is transcribed with the company’s own STT so the index can cite it to the second: local first; an external provider only if the classification does not exceed the external AI ceiling; with no allowed provider it stays pending with a visible status. Voices are personal data: the transcription can be deleted on request, unless under legal hold.",
    "steps": [
      "Video or audio version uploaded",
      "Transcription pending (documents queue or periodic job)",
      "Choose provider: local first; external only up to the ceiling (D6)",
      "No allowed provider: pending with a visible status",
      "Transcription done (segments with seconds)",
      "Index with citation to the second",
      "Delete on request (GDPR) unless under legal hold"
    ]
  },
  "storage_destination_change": {
    "name": "Change of file storage destination",
    "description": "The company starts storing its files in its own S3-compatible storage (or returns to the platform's): keys are stored encrypted, the connection is really tested (write encrypted, read and delete) before activation, and existing files are moved in resumable batches; anything under legal hold is not touched and the source is deleted after copying. Everything goes to the audit chain.",
    "steps": [
      "Own destination: bucket, region, endpoint and the company's encrypted keys",
      "Test the connection: bucket, encrypted write, read the applied encryption and delete",
      "Activate the own destination (requires a good test after the last change)",
      "Migrate existing files in batches, with progress and cursor",
      "Legal hold: retained items are not touched and remain readable where they are",
      "Copy encrypted, check the size and delete from the source (GDPR)",
      "Interrupted or with failures: resume from the cursor",
      "Finished: every step in the audit chain"
    ]
  },
  "document_image_analysis": {
    "name": "Image analysis and personal data at indexing",
    "description": "Before a document is indexed, its personal data is detected (counted and, if the company asks, masked in the index) and its images and video frames are analysed: a vision AI description and a local image vector to search them by what they show. Confidential content, and content with unmasked personal data, only goes to a local AI; without one nothing is sent and a visible notice remains.",
    "steps": [
      "Document with text, images or video to index",
      "Detect personal data (count; mask if the company asks)",
      "Classification for AI: the document's or the personal data one",
      "Choose the vision AI: the company's up to the ceiling; above it, local only (D6)",
      "No AI allowed: no description, with a visible notice",
      "Description of each image or frame (spend cap and usage recorded)",
      "Local image vector to search by what it shows",
      "Index with citation by page or second; analysis shown on the record"
    ]
  },
  "portal_knowledge_question": {
    "name": "Customer question about the documentation",
    "description": "A customer asks in the portal about what is already published to them (public knowledge base, portal wiki and portal documents of their projects). Permissions are applied before searching; the answer comes with citations and, if there is no information or the customer marks it as not helpful, the question goes to the knowledge base gaps so someone answers and publishes it.",
    "steps": [
      "Customer question in their language",
      "Check portal enabled, rate and spending cap",
      "Search only what is published for that customer",
      "Answer with citations (local AI or excerpts above the ceiling)",
      "Customer rating",
      "Knowledge base gap if there is no answer or it is not helpful",
      "Published article that closes the gap"
    ]
  },
  "audit_program": {
    "name": "Annual audit programme and recurring plans",
    "description": "Annual audit programme (ISO 19011) with its recurring plans: it is proposed with objectives, risks and scope, management approves it and its plans (type, scopes from the site › plant › area › line › workstation tree, recurrence, window, auditors and assignment strategy) generate the audits on their own through the common scheduler, without duplicates even if two processes run; assignment rotates, skips absences and respects the type’s independence; plan compliance is followed in the calendar.",
    "steps": [
      "Proposed programme (objectives, risks and scope)",
      "Programme approval (whoever proposes it does not approve it)",
      "Recurring plans: type, scopes, recurrence, window, auditors and strategy",
      "Automatic generation by the common scheduler (no duplicates)",
      "Assignment with rotation, skipping absences and with the type’s independence",
      "Advance notice to the auditor",
      "Compliance follow-up (also on the analytics catalogue dashboard): on time, late, overdue and pending",
      "Programme closure and review"
    ]
  },
  "layered_process_audit": {
    "name": "Layered process audit (LPA)",
    "description": "The same process is audited by several levels of the company (team leader, supervisor, plant manager, management), each with its role and frequency: every audit carries short questions from the bank picked at random or in rotation so they are not answered from memory, whatever can be fixed is corrected on the spot and coverage per layer measures plan compliance, the share of NOK answers and repeated NOKs.",
    "steps": [
      "Company levels: role, frequency and who they escalate to",
      "LPA plan per level and scope (line, workstation…)",
      "Bank questions in each run (random or rotating)",
      "Performed by the person of the level; on-the-spot correction",
      "Findings and actions for the NOKs",
      "Coverage per layer (catalogue metric): compliance, NOK share and repeated NOKs",
      "Escalation to the next level if it is not done or comes out red"
    ]
  },
  "lpa_escalation": {
    "name": "Audit escalation",
    "description": "Company escalation rules on audits: an overdue audit not performed, an overdue action, an open major nonconformity or an audit with a red traffic light, after the hours each rule sets, notify the right person through the common notification system (owner, auditee, next level, a role or a person), are logged once per rule and object and, if the company has the process published, open its follow-up in the BPM; they are resolved when the item is done or closed.",
    "steps": [
      "Company rule: event, hours and target",
      "Periodic job: overdue audit or action, major NC, red score",
      "Notice to the target person through the common system",
      "Escalation log (once per rule and object)",
      "BPM follow-up if the company has the process published",
      "Next level if it is still unresolved",
      "Resolved when done or closed (chained log)"
    ]
  },
  "external_audit": {
    "name": "Audit by an external auditor",
    "description": "An external auditor (from the auditor records, with a signed NDA, declared independence and no conflicts when the audit type requires independence) performs one audit or those of a plan through a personal link: minimum scope, a time limit capped by the company, revocable, only the token fingerprint is stored and, if the company requires it, entry with a one-time code sent to their email (limited attempts). They work with the same screen and the same scoring as inside, upload evidence to Documents and sign; every view and every action is logged. A company user reviews and closes it.",
    "steps": [
      "Grant the link (auditor with NDA and independence; the auditee cannot grant it)",
      "Email to the auditor in their language with the link",
      "One-time code by email if the company requires it (limited attempts)",
      "Execution with the common scoring: answers, evidence and signature",
      "Submission (complete, with score and traffic light) and notice to the owner",
      "Internal review: proposed findings to findings and actions",
      "Closure and link revoked or expired (every access logged)"
    ]
  },
  "supplier_audit": {
    "name": "Supplier or customer self-assessment through the portal",
    "description": "The company assigns a published form to suppliers or customers: one audit is created per recipient and their contacts get a notice and an email in their language. They answer it in their portal with evidence and signature (same scoring as inside; they only see their own); the company reviews it and turns it into findings and actions; a supplier self-assessment can feed its Suppliers risk assessment (proposed from the risk criteria of the questions and confirmed by a person) and, if needed, an on-site audit is scheduled.",
    "steps": [
      "Assign the published form to suppliers or customers",
      "Notice and email to their portal contacts in their language",
      "Answer in the portal with evidence and signature",
      "Submission and notice to the owner",
      "Review: proposed findings to findings and actions",
      "Supplier: risk assessment from the self-assessment (confirmed by a person)",
      "On-site audit from the self-assessment (by hand or automatically when it comes in red; same form and area) and closure"
    ]
  },
  "audit_ai_assist": {
    "name": "AI suggestions in audits",
    "description": "With audit AI switched on by the company, a person asks for a suggestion: questions from a standard in the library or a text, the summary of an audit, or findings with their root cause and action when reviewing. It goes through the AI Hub (provider and model per function, guardrails, personal data redaction, budget, usage and cost recorded); anything above the company classification ceiling only goes to a local AI and, without one, is not sent. Nothing is saved until the person confirms it through the usual routes.",
    "steps": [
      "Request by a person (builder or review)",
      "Check that the company has AI switched on",
      "Classification: internal or the highest of the evidence; ceiling and local provider",
      "Call through the AI Hub (guardrails, budget, usage and cost)",
      "Clean suggestion (only valid questions; findings only for what failed)",
      "The person reviews, changes or discards",
      "What is accepted is saved through the usual routes (chained log with the hash)"
    ]
  },
  "form_ai_answers": {
    "name": "AI that suggests answers (PIR and audits)",
    "description": "In a PIR or while running an audit, with AI switched on by the company, the person asks for suggested answers to the questions still unanswered. Never in performance reviews, minutes or public forms (blocked on the server). It goes through the single AI entry point (Hub function, spend cap, usage recorded); confidential content only to a local AI and, without one, it is not sent; no names of people and none of those who restricted processing or did not consent. Nothing is saved: the person accepts or edits and saves; the audit chain records what AI suggested and what was accepted or edited.",
    "steps": [
      "Request by whoever can fill it in (PIR owner or the auditor running it)",
      "Check allowed use (PIR or audit), AI switched on and GDPR (AI purpose)",
      "Classification and D6 rule: external AI ceiling or local provider",
      "Call through the single AI entry point (spend cap, usage and cost)",
      "Suggestion validated question by question with the common evaluation; trace in the chain",
      "The person accepts, edits or discards (nothing is saved on its own)",
      "Saved through the usual route: the chain says what was accepted and what was edited"
    ]
  },
  "access_review_campaign": {
    "name": "Access recertification",
    "description": "A campaign snapshots each user’s access (role, capabilities, MFA, last login) and assigns it to their manager; each access is kept, revoked or modified with a comment (nobody decides on themselves), and on closing the revocations are applied and the evidence exported.",
    "steps": [
      "Open campaign with due date",
      "Snapshot access and assign reviewer",
      "My pending reviews",
      "Decide each access (never on oneself)",
      "Close the campaign",
      "Apply revocations (deactivates accounts)",
      "Export evidence (audited)"
    ]
  },
  "security_change_request": {
    "name": "Security change with a second administrator",
    "description": "With the two-administrator rule on, an account policy change or an MFA reset becomes a request that another administrator must approve (never the requester nor the affected person); it expires after 7 days and everything is audited.",
    "steps": [
      "Propose the change (policy or MFA reset)",
      "Validate (the IP allowlist does not lock out the actor)",
      "Pending request and notice to administrators",
      "Another administrator reviews (expires after 7 days)",
      "Approve or reject with a comment",
      "Apply the change (audited)"
    ]
  },
  "legal_hold_ediscovery": {
    "name": "Retention, legal hold and eDiscovery",
    "description": "Retention policies per record type (off by default, with preview and a minimum number of days) and legal holds by type, field and value that block deletion by retention, by hand, by GDPR or by company offboarding; the chat also has its own custodies and the eDiscovery export.",
    "steps": [
      "Define the type’s retention policy",
      "Preview: what it would delete and what a hold saves",
      "Open a legal hold with the case reference",
      "Daily run: deletes what expired and is not held",
      "Chat eDiscovery export",
      "Release the hold (audited)"
    ]
  },
  "ai_governance": {
    "name": "AI governance",
    "description": "The company registers AI providers (any in the catalog: cloud, local or OpenAI-compatible; for chat, embeddings, speech to text and vision) with their encrypted key, routes models per function, sets the spending cap, enables modules and defines guardrails (personal data, banned words, tokens); every request goes through them and is logged in the evaluation, usage and action logs.",
    "steps": [
      "Register a catalog provider (cloud or local) and encrypted key",
      "Route models and set the daily cap",
      "Enable the AI modules",
      "Define guardrails",
      "Evaluate each request (allow, redact or block)",
      "Log evaluation, usage and actions",
      "Review logs and statistics"
    ]
  },
  "ai_assistant_action": {
    "name": "Action proposed by the AI assistant",
    "description": "The assistant, an external agent through MCP or the portal assistant just read; to write they propose the action, a person confirms or rejects it (through MCP, in the approvals inbox, where nobody approves their own) and exactly what was proposed runs with the owner’s permissions, audited.",
    "steps": [
      "Request (chat, MCP or portal)",
      "Guards: injection, module, limits, capability, GRC and ABAC",
      "Choose tool and validate arguments",
      "Read: answer",
      "Write: pending proposal",
      "Confirm or reject (a person; MCP through the inbox)",
      "Run what was proposed with the owner’s permissions (audited)"
    ]
  },
  "integration_connection": {
    "name": "Connecting an integration",
    "description": "An administrator connects Slack, Teams/M365, Jira, Salesforce, Git, webhooks, OAuth, AI, SSO, e-signature or a marketplace connector: credentials encrypted in the common store (one place for all of them, one key rotation and an audit of every change; never returned in clear), test, synchronisation and signed events; it is monitored, the secret rotated, or it is disconnected deleting its secrets.",
    "steps": [
      "Choose integration or connector",
      "Credentials encrypted in the common store (and SSRF guard on URLs)",
      "Save the connection",
      "Test the connection",
      "Synchronise (manually or on its schedule; conflicts by the installation rule) and receive signed events",
      "Monitor logs and status",
      "Rotate the secret or disconnect (deletes its secrets)"
    ]
  },
  "overtime_request": {
    "name": "Overtime authorisation",
    "description": "Prior request or later declaration of overtime, checked against policies and schedule, approved by the workflow or the manager (never the worker nor whoever requested it on their behalf), compensated in the hours bank or paid and settled.",
    "steps": [
      "Request or declare hours",
      "Check policies and schedule",
      "Pending approval",
      "Approve (may cut hours) or reject; never one’s own",
      "Bank the hours or pay",
      "Settle with payment reference (segregated)",
      "Regularise excess logged hours"
    ]
  },
  "internal_chargeback": {
    "name": "Internal chargeback between units",
    "description": "Showback, chargeback or intercompany charge of an internal unit per period (hours, catalogue and shared costs): it is issued, goes through approval when it exceeds the annual budget (never whoever created or issued it), intercompany creates an invoice and the journal entry is exported.",
    "steps": [
      "Unit, managers and annual budget",
      "Generate the period’s charge",
      "Issue",
      "Approval when over budget (never its creator or issuer)",
      "Issued (intercompany creates an invoice)",
      "Export the journal entry",
      "Cancel if needed"
    ]
  },
  "lessons_learned": {
    "name": "Lessons learned",
    "description": "A lesson captured from a closure (project, ticket, problem, incident, sprint, PIR) with measured facts and an optional AI draft; it goes to review, another person validates it (four eyes), it is recommended in new work and its usefulness is rated with improvement actions.",
    "steps": [
      "Detect closures without a lesson",
      "Capture with the source’s facts",
      "Edit the draft",
      "Send to review",
      "Validate (never the author)",
      "Recommend in new projects and tickets",
      "Rate usefulness and close improvement actions",
      "Archive"
    ]
  },
  "software_license_compliance": {
    "name": "Software licence compliance",
    "description": "Actual use of each licence measured from external sources, compliance position exportable for the vendor, unmanaged software, reclaim of unused licences (with approval), tier adjustment, reconciliation of invoices with contract and spend, and renewal decisions.",
    "steps": [
      "Sources and product mappings",
      "Synchronise usage",
      "Compliance position (exportable)",
      "Unmanaged software: register or dismiss",
      "Reclaim unused licences (notice and approval)",
      "Reconcile invoice, contract and spend",
      "Decide the renewal (renew, reduce or cancel)"
    ]
  },
  "software_vulnerability_management": {
    "name": "Software vulnerabilities",
    "description": "Vulnerability advisories (OSV, NVD, GHSA, EPSS, KEV, EOL, scanners) are correlated with the CMDB software into prioritised findings with an SLA: triage, remediation by ticket, problem, change or task, compensating control or an exception approved by management (never one’s own) and a risk index.",
    "steps": [
      "Import software, instances and advisories",
      "Correlate: findings with priority and SLA",
      "Triage and owner",
      "Remediation (ticket, problem, change or task)",
      "Compensating control or exception (management; never one’s own)",
      "Exploit attempts and risk index",
      "Close: mitigated, resolved or false positive"
    ]
  },
  "post_implementation_review": {
    "name": "Post-implementation review (PIR)",
    "description": "Common review of ITSM changes and projects: scheduled automatically when mandatory, the success-criteria questionnaire is filled in, submitted, approved by someone not involved (segregation), closed, and its improvement actions become tasks and lessons.",
    "steps": [
      "Scheduled (automatic or by hand)",
      "Fill in the questionnaire (in progress)",
      "Submit (outcome and criteria answered)",
      "Approve or send back (never someone involved)",
      "Close (or discard optional ones)",
      "Improvement actions: tasks and lessons"
    ]
  },
  "workflow_common_core": {
    "name": "Common workflow core",
    "description": "Every workflow engine (BPMN, approvals, automation rules and workflows, the Service Desk designer and demand) shares one clock that wakes whatever is due every minute, one condition language with a trace, segregation of duties and quorum when deciding, one action catalogue and one execution log with its duration. Automation workflows and the Service Desk designer are translated into a BPMN process when saved and run on the common BPMN engine; their old engine is retired once nothing is left running in it.",
    "steps": [
      "Common clock tick (every minute)",
      "Wake what is due in each engine (clock or business-hours deadline)",
      "Evaluate conditions in the common language (with trace)",
      "Decide the step: common segregation of duties and quorum",
      "Run the action from the common catalogue (automation and designer, on the BPMN engine)",
      "Log the execution with its duration"
    ]
  },
  "portal_user_access": {
    "name": "Portal user access (invitation)",
    "description": "The team gives a client person access to the portal (creation, “Resend access” or “Set password” with sending). A password is never emailed: the holder receives an invitation with a single-use, expiring link, chooses their password under the company policy and their previous sessions are closed. Everything is audited without the link or the password.",
    "steps": [
      "Creation, resend or password set by the team",
      "Random password nobody knows (or the one set by hand, under the policy)",
      "Email invitation with a single-use, expiring link",
      "The holder chooses their password under the company policy",
      "Previous portal sessions closed",
      "Audit without link or password"
    ]
  },
  "sso_federated_access": {
    "name": "SSO sign-in and provisioning (Entra ID)",
    "description": "A company person signs in to the application, or a portal user (customer or internal unit) to the portal, with their Entra ID or other OIDC provider account. Tenant, issuer, audience and signature are validated; depending on the setting the account is created automatically (role by group; on the portal, customer or unit by group or domain) or only existing accounts may sign in. Sign-in and creation are audited; offboarding is disabling the account, and signing out also ends the provider session.",
    "steps": [
      "Configure the provider (tenant, certificate or secret, application or portal)",
      "Sign in with the company account (Entra MFA if trusted)",
      "Validate tenant, issuer, audience, signature and domain",
      "Automatic creation by group or domain, or existing accounts only",
      "Session and sign-in audited in the chain",
      "Offboarding: disable the account; signing out also ends the provider session"
    ]
  },
  "platform_update": {
    "name": "Platform update",
    "description": "The version belongs to the installation and only the platform superadministrator decides it. Published versions are checked (audited); a version allowed by the N-1 policy (a major version is never skipped) is proposed with a reason and, if required, a CAB reference; another person approves it (whoever proposes does not approve). The rest is automatic: signed order, download with verified signature and checksum, prior backup of the database and files, installation, migrations, restart and health check; if anything fails, it rolls back by itself. Every step goes to the platform audit chain.",
    "steps": [
      "Check published versions (audited)",
      "Propose a version allowed by N-1 with a reason (and CAB if required)",
      "Approval by another person (SoD) or rejection",
      "Signed order, download and signature and checksum verification",
      "Prior backup of the database and files",
      "Installation and migrations (scripts/migrar.py)",
      "Restart and health check",
      "Completed or automatic rollback; every step in the audit chain"
    ]
  },
  "pentest_automatico": {
    "name": "Automated penetration tests",
    "description": "Before every major version and at least once a year, OWASP ZAP and nuclei are run in Docker against the installation (with permission and in an agreed window): the product's own templates, a passive scan and an active scan of every API operation. The report with its checksum lists findings by severity; medium and above are opened as corrective actions and retested until they are gone.",
    "steps": [
      "Agreed window and authorised target",
      "nuclei with the product templates (and the official ones if available)",
      "Passive ZAP on the URL and active ZAP on the OpenAPI",
      "Report with counts by severity and checksum",
      "Corrective action per finding of medium and above; low ones accepted with a reason",
      "Retest until no findings remain above the threshold"
    ]
  },
  "dr_drill": {
    "name": "Disaster recovery test",
    "description": "At least once a year (and after every infrastructure change) the latest backup is restored into a clean, disposable environment without touching the real database: the backup checksums are verified, the database and files are restored, the revision, tables, files and audit chain are checked, and RTO and RPO are measured against their targets. The report with its checksum is the evidence for the continuity control.",
    "steps": [
      "Choose the latest intact backup (manifest checksums)",
      "Clean, disposable environment (own database and volumes)",
      "Restore the database and files",
      "Checks: revision, rows, files and audit chain",
      "RTO and RPO measured against their targets",
      "Report with checksum attached as evidence; if not passed, corrective action"
    ]
  },
  "pam_elevacion": {
    "name": "Temporary privilege elevation (JIT)",
    "description": "Nobody holds extra privileges permanently. A person requests specific capabilities their role does not grant, with a reason and minutes; another person allowed to approve approves or rejects it (the requester cannot approve). The window expires on its own and every read or change made with the elevation is recorded in the audit chain with its code.",
    "steps": [
      "Request with capabilities, reason and minutes",
      "Notice to those who can approve",
      "Approval by another person (SoD) or rejection",
      "Active window: every use is recorded in the audit chain",
      "End: automatic expiry, ended by the requester or revoked"
    ]
  },
  "information_classification": {
    "name": "Information classification and prototypes",
    "description": "The company defines its levels on top of the four D6 ones (public, internal, confidential, restricted), with name, colour, whether they are exported and whether they are prototype levels. Projects, tickets and documents carry their level with a visible mark; exports leave out whatever is above the maximum and external AI does not receive whatever is above the ceiling; every read of prototype data is recorded.",
    "steps": [
      "Company level catalogue on top of D6",
      "Level on the project, ticket or document",
      "Visible mark on screen and in exports",
      "Export: whatever is above the maximum is left out",
      "External AI: above the ceiling, local AI only",
      "Prototype: every read recorded in the audit log"
    ]
  },
  "encryption_key_rotation": {
    "name": "Encryption keys and rotation (KMS)",
    "description": "The company sets up its data key wrapped by its KMS (local, AWS, Azure or Google Cloud). Rotating creates a new version and retires the previous one (it still decrypts its own data); then the secrets are re-encrypted, each version is checked with its KMS and a signed report is issued that the auditor verifies without access to the system.",
    "steps": [
      "Key set up with its KMS",
      "Rotation: new version and the previous one retired",
      "Secrets re-encrypted with the active one",
      "Each version checked with its KMS",
      "Signed report for the auditor"
    ]
  },
  "period_close": {
    "name": "Period close",
    "description": "A manager closes a month per scope (time entries, expenses, invoices, revenue). From then on nothing in that month is created, changed or deleted, wherever the change comes from (only an invoice payment). To correct, a reopening is requested with a reason; another person approves it (the requester cannot approve) and everything is recorded in the audit chain.",
    "steps": [
      "Month closed per scope",
      "Lock: nothing is created, changed or deleted in the period",
      "Reopening request with a reason",
      "Approval by another person (SoD) or rejection",
      "Reopening with a trail and a new close"
    ]
  },
  "cmdb_zones_conduits": {
    "name": "Zones and conduits (IEC 62443-3-2)",
    "description": "The network is split into zones with their target security level per foundational requirement (SL-T) and the achieved one (SL-A); each CMDB item belongs to a zone and conduits link zones with their protocols and encryption. The gap between target and achieved drives the measures and is the evidence for IEC 62443.",
    "steps": [
      "Zones with target SL per foundational requirement",
      "CMDB items assigned to their zone",
      "Conduits between zones with protocols and encryption",
      "Achieved SL and gap per zone and conduit",
      "Review and evidence for IEC 62443-3-2"
    ]
  },
  "fde_deployment_onboarding": {
    "name": "Client deployment setup",
    "description": "Management assigns the FDE to the account. The FDE registers the deployment (environment, hosting, version and a URL without secrets); credentials only as a reference to PAM, never the secret. The hub integrations and the runbook (markdown or KB article) are linked. Every version change is recorded in the audit chain or comes from Git deployments, and the status (active, degraded, down or retired) is followed from «My accounts».",
    "steps": [
      "FDE assigned to the account (management)",
      "Deployment registered: environment, hosting, version and URL without secrets",
      "Credentials only as a PAM reference",
      "Hub integrations and runbook linked",
      "Every version change in the chain or from Git",
      "Status followed from «My accounts»"
    ]
  },
  "fde_value_tracking": {
    "name": "Delivered value tracking",
    "description": "The FDE commits a measurable outcome with the client (indicator, baseline, target and date) with a client owner and its evidence. Periodic measurements are recorded (manual, BI or integration); the tool computes progress, the % of targets met, days to first value and ROI against project cost. What the FDE publishes reaches the client portal, and the account health is snapshotted every month and alerts the lead and their manager when it turns red.",
    "steps": [
      "Committed outcome: indicator, baseline, target and date",
      "Client owner and linked evidence",
      "Periodic measurements (manual, BI or integration)",
      "Progress, % met and ROI against cost",
      "Published to the client portal if the FDE decides",
      "Monthly health snapshot and alert when it turns red"
    ]
  },
  "fde_data_onboarding": {
    "name": "Client data onboarding",
    "description": "Each client data source is registered with its client owner and moves through ordered phases: access requested, access granted, connected, quality reviewed (with result and notes), mapping done and validated by the client, signed by one of its contacts. Each phase records date and who in the audit chain; progress per source and per client is shown in «My accounts».",
    "steps": [
      "Source registered with its client owner",
      "Access requested and granted",
      "Source connected",
      "Quality reviewed with result and notes",
      "Mapping done",
      "Validated: signed by the client contact"
    ]
  },
  "fde_field_to_product": {
    "name": "From the field to the product",
    "description": "The FDE records what the client needs as a field request (the same request as the portal, with field origin) in a client project. Management groups equivalent requests into a need, whose weight comes from urgency, number of clients and their revenue. The decision is to accept it (linking an existing epic or creating one), discard it or mark it delivered. Work done for a single client is flagged on tasks and PRs to measure fork debt.",
    "steps": [
      "FDE field request in a client project",
      "Grouped into a need (management)",
      "Weight: urgency, clients and revenue",
      "Decision: accepted with epic, discarded or delivered",
      "Single-client patches flagged as fork debt"
    ]
  },
  "fde_client_stay": {
    "name": "Client on-site stays",
    "description": "The FDE (or management) records each stay at a client with dates, mode (on site or remote) and place; it cannot overlap another stay of the same person. The common calendar shows where each FDE is, by client and by person. The record gathers the trip expenses (by the stay code) and the absences on those days. The stay is personal data: it has retention and legal hold.",
    "steps": [
      "Record: person, client, dates, mode and place",
      "No overlap with another stay of the same person",
      "Common calendar: where each FDE is",
      "Trip expenses linked by the stay code",
      "Absences on those days shown",
      "Retention and legal hold of the stay"
    ]
  },
  "portal_client_approval": {
    "name": "Client approval with signature",
    "description": "The team asks the client to approve a quote, a scope change, a milestone, minutes or a go-live. The request enters the common approval engine with a step whose approver is the client (external approver): it reaches their portal inbox and bell. A portal user allowed to approve deliverables approves or rejects by signing with name, position and explicit acceptance; the signature stores the content fingerprint, date and IP. The decision closes the engine request and notifies the requester. Everything goes to the audit chain.",
    "steps": [
      "Team request: type, project, amount and deadline",
      "Client step in the common approval engine",
      "Notice in the portal inbox and bell",
      "Signature: name, position, acceptance and content fingerprint",
      "Approved or rejected (with reason) in the engine",
      "Notice to the requester and audit trail"
    ]
  },
  "portal_online_payment": {
    "name": "Online invoice payment",
    "description": "A client with budget permission sees their invoices with payment status (pending, overdue with its days, or paid), downloads them as PDF and sees the billing forecast. If the company configures a gateway (Stripe or, outside production, the test double), they can pay online: an in-progress portal payment is created and they are taken to the gateway. Confirmation arrives through the gateway webhook (or, with the double, on return), marks the invoice as paid and closes the payment. Card data is never stored.",
    "steps": [
      "Invoices with payment status and PDF",
      "Billing forecast by milestones",
      "Pay: in-progress portal payment and configured gateway",
      "Confirmation through the gateway webhook",
      "Invoice paid and payment completed",
      "No card data in the platform"
    ]
  },
  "portal_executive_report": {
    "name": "Monthly executive report",
    "description": "Every month, on the configured day, a draft of the previous month's report is prepared for each account: value achieved (what the FDE publishes), service (incidents and SLA) and project progress. The text is written by the AI chosen from the catalogue (or a template if there is no AI). The FDE reviews, corrects and publishes it: the client sees it in their portal and, at the configured hour, it is emailed to the recipients the client chose, with an expiring signed link to the PDF. It can be withdrawn.",
    "steps": [
      "Draft of the previous month on the configured day",
      "Figures: published value, service and project",
      "Text by the catalogue AI or a template",
      "FDE review and correction",
      "Publication in the portal",
      "Email to the recipients with an expiring signed link"
    ]
  },
  "portal_request_voting": {
    "name": "Client request voting",
    "description": "Portal users see the requests of their company's projects and vote (once per person and request; they can remove their vote). Votes raise the weight of the FDE product need that groups those requests (configurable weight per vote). When the request is delivered, whoever voted for it is notified. Votes are erased after the retention period once the request is closed, unless there is a legal hold.",
    "steps": [
      "Requests of the company's projects",
      "Vote (or remove it), one per person and request",
      "Weight of the FDE product need",
      "Notice to voters when it is delivered",
      "Retention and legal hold of votes"
    ]
  },
  "portal_security_alert": {
    "name": "Security alert to customers",
    "description": "The team drafts the alert (or it arrives as a draft from the CVE/NVD or CERT source), translates it into the portal languages and sends it for review. An approver other than the author approves or rejects it in the common engine (SoD). Once published it reaches the chosen recipients (all, customers, those affected through the CMDB or deployments, role or person) as a banner, bell, push and through their integrations; each user marks it «read» and «action applied». The team follows the acknowledgements, re-sends to whoever has not read it and the alert expires or is withdrawn; acknowledgements are deleted when their retention ends, unless under legal hold.",
    "steps": [
      "Drafting or automatic draft (CVE/CERT)",
      "Translation into the portal languages",
      "Sent for review",
      "Approval or rejection by someone else (SoD)",
      "Publication: banner, bell, push and integrations",
      "«Read» and «action applied» acknowledgements",
      "Follow-up, re-send and expiry or withdrawal",
      "Retention and legal hold of acknowledgements"
    ]
  },
  "portal_training_assignment": {
    "name": "Portal training: publish and assign",
    "description": "The training team creates the content (course, document, presentation, video, link, quiz or path) with its files in storage and someone else approves it (SoD) before it is published. It is assigned to everyone, a customer, a role or a person, recommended or mandatory with a deadline, by hand or by rules (new user, alert, deployment). The user takes it in «My training» with the viewer; passing the quiz issues the certificate. There are reminders before the deadline, a notice to the customer's training lead about overdue items, a per-customer report in CSV/PDF and retention with legal hold.",
    "steps": [
      "Content and files in storage",
      "Approval by someone else (SoD) and publication",
      "Assignment at 4 levels or by rules",
      "Progress in the viewer and quiz",
      "Certificate and renewal on expiry",
      "Reminders, per-customer report and retention"
    ]
  },
  "portal_self_service": {
    "name": "Customer self-service",
    "description": "A portal user asks for a user to be added or removed (with their SSO), a catalogue service with price and lead time, hours, a bank of hours or training. If their company has administrators and the order requires it, another customer administrator approves it (the requester does not approve). The request reaches the team, which starts and resolves it: adding creates the account with its role and welcome training; removing archives it. The requester receives each change in the bell and through their company's integrations.",
    "steps": [
      "Request in the portal",
      "Customer internal approval (another administrator)",
      "Received by the team",
      "In progress",
      "Done (applies the addition or removal) or rejected with a note",
      "Notice to the requester and integrations"
    ]
  },
  "local_storage_migration": {
    "name": "Local storage migration to S3",
    "description": "Without S3 files go to the local fallback with a per-type limit and a total quota; Settings › Storage warns past the percentage and, when full, uploads are refused with their code. S3/MinIO is configured and `setup migrar-almacen-s3` is run: each file is decrypted, uploaded with the same key, read back and its SHA-256 compared; stored local signed URLs are dropped and only then is the local copy deleted. It is idempotent and resumable, and leaves a JSON report and one entry per company in the audit chain.",
    "steps": [
      "Local storage quota warning",
      "S3/MinIO configuration",
      "Running setup migrar-almacen-s3 (or a dry run)",
      "Copy and SHA-256 check reading back from S3",
      "References updated (signed URLs)",
      "Verified local deletion, report and audit"
    ]
  }
}

export default textos
