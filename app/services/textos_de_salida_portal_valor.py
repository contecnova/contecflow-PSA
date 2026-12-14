"""Textos de salida del portal de valor (PENDIENTE 76, docs/portal/PORTAL_DE_VALOR.md), en los 8 idiomas del portal.

Bloque propio de `textos_de_salida.TEXTOS` (se fusiona al importarlo): el informe ejecutivo (PDF y correo, plantilla
sin IA), los avisos del portal (aprobación pendiente, informe publicado, petición votada hecha) y el rótulo del pago.
Lo que llega al cliente va en es, en, fr, de, pt, it, pl y zh; lo que solo lee el equipo (`pv.equipo.*`,
`pv.flujo.*`), en los tres de operador (es, en, zh).
"""

_L = ("es", "en", "fr", "de", "pt", "it", "pl", "zh")


def _t(*traducciones: str) -> dict:
    return dict(zip(_L, traducciones, strict=True))


TEXTOS_PORTAL_VALOR: dict[str, dict[str, str]] = {
    "pv.informe.titulo": _t(
        "Informe ejecutivo · {cliente} · {periodo}", "Executive report · {cliente} · {periodo}",
        "Rapport exécutif · {cliente} · {periodo}", "Management-Bericht · {cliente} · {periodo}",
        "Relatório executivo · {cliente} · {periodo}", "Report esecutivo · {cliente} · {periodo}",
        "Raport dla zarządu · {cliente} · {periodo}", "高管报告 · {cliente} · {periodo}"),
    "pv.informe.resumen": _t("Resumen", "Summary", "Synthèse", "Zusammenfassung", "Resumo", "Sintesi",
                             "Podsumowanie", "摘要"),
    "pv.informe.cifras": _t("Cifras del mes", "Figures of the month", "Chiffres du mois", "Zahlen des Monats",
                            "Números do mês", "Dati del mese", "Liczby miesiąca", "本月数据"),
    "pv.informe.valor": _t(
        "Valor: {conseguidos} de {resultados} resultados conseguidos ({pct} %).",
        "Value: {conseguidos} of {resultados} outcomes achieved ({pct} %).",
        "Valeur : {conseguidos} résultats atteints sur {resultados} ({pct} %).",
        "Wert: {conseguidos} von {resultados} Ergebnissen erreicht ({pct} %).",
        "Valor: {conseguidos} de {resultados} resultados alcançados ({pct} %).",
        "Valore: {conseguidos} di {resultados} risultati raggiunti ({pct} %).",
        "Wartość: osiągnięto {conseguidos} z {resultados} wyników ({pct} %).",
        "价值：已达成 {resultados} 项成果中的 {conseguidos} 项（{pct} %）。"),
    "pv.informe.servicio": _t(
        "Servicio: {resueltas} incidencias resueltas este mes, {sla} % dentro de plazo; {abiertas} abiertas.",
        "Service: {resueltas} incidents resolved this month, {sla} % on time; {abiertas} open.",
        "Service : {resueltas} incidents résolus ce mois-ci, {sla} % dans les délais ; {abiertas} ouverts.",
        "Service: {resueltas} Störungen in diesem Monat gelöst, {sla} % fristgerecht; {abiertas} offen.",
        "Serviço: {resueltas} incidentes resolvidos este mês, {sla} % dentro do prazo; {abiertas} abertos.",
        "Servizio: {resueltas} incidenti risolti questo mese, {sla} % nei tempi; {abiertas} aperti.",
        "Usługa: {resueltas} incydentów rozwiązanych w tym miesiącu, {sla} % w terminie; {abiertas} otwartych.",
        "服务：本月解决 {resueltas} 个事件，{sla} % 按时；{abiertas} 个未关闭。"),
    "pv.informe.proyecto": _t(
        "Proyecto: avance del {avance} % y {horas} h dedicadas este mes.",
        "Project: {avance} % progress and {horas} h worked this month.",
        "Projet : avancement de {avance} % et {horas} h consacrées ce mois-ci.",
        "Projekt: {avance} % Fortschritt und {horas} Std. in diesem Monat.",
        "Projeto: avanço de {avance} % e {horas} h dedicadas este mês.",
        "Progetto: avanzamento del {avance} % e {horas} h dedicate questo mese.",
        "Projekt: postęp {avance} % i {horas} h pracy w tym miesiącu.",
        "项目：进度 {avance} %，本月投入 {horas} 小时。"),
    "pv.informe.hitos": _t("Próximos hitos: {hitos}.", "Next milestones: {hitos}.", "Prochains jalons : {hitos}.",
                           "Nächste Meilensteine: {hitos}.", "Próximos marcos: {hitos}.",
                           "Prossime milestone: {hitos}.", "Kolejne kamienie milowe: {hitos}.", "下一个里程碑：{hitos}。"),
    "pv.informe.sin_hitos": _t("Sin hitos pendientes.", "No pending milestones.", "Aucun jalon en attente.",
                               "Keine offenen Meilensteine.", "Sem marcos pendentes.", "Nessuna milestone in sospeso.",
                               "Brak oczekujących kamieni milowych.", "没有待完成的里程碑。"),
    "pv.correo.informe.asunto": _t(
        "Su informe ejecutivo de {periodo}", "Your executive report for {periodo}",
        "Votre rapport exécutif de {periodo}", "Ihr Management-Bericht {periodo}",
        "O seu relatório executivo de {periodo}", "Il suo report esecutivo di {periodo}",
        "Twój raport dla zarządu za {periodo}", "您 {periodo} 的高管报告"),
    "pv.correo.informe.cuerpo": _t(
        "Ya tiene disponible su informe ejecutivo de {periodo}. Puede verlo aquí (enlace válido {dias} días): {enlace}",
        "Your executive report for {periodo} is ready. View it here (link valid for {dias} days): {enlace}",
        "Votre rapport exécutif de {periodo} est disponible. Consultez-le ici (lien valable {dias} jours) : {enlace}",
        "Ihr Management-Bericht {periodo} ist verfügbar. Hier ansehen (Link {dias} Tage gültig): {enlace}",
        "O seu relatório executivo de {periodo} está disponível. Veja-o aqui (ligação válida {dias} dias): {enlace}",
        "Il suo report esecutivo di {periodo} è disponibile. Lo veda qui (link valido {dias} giorni): {enlace}",
        "Twój raport za {periodo} jest gotowy. Zobacz go tutaj (link ważny {dias} dni): {enlace}",
        "您 {periodo} 的高管报告已就绪。点击查看（链接 {dias} 天内有效）：{enlace}"),
    "pv.aviso.informe": _t(
        "Nuevo informe ejecutivo: {periodo}", "New executive report: {periodo}",
        "Nouveau rapport exécutif : {periodo}", "Neuer Management-Bericht: {periodo}",
        "Novo relatório executivo: {periodo}", "Nuovo report esecutivo: {periodo}",
        "Nowy raport dla zarządu: {periodo}", "新的高管报告：{periodo}"),
    "pv.aviso.aprobacion": _t(
        "Pendiente de su aprobación: {titulo}", "Awaiting your approval: {titulo}",
        "En attente de votre approbation : {titulo}", "Wartet auf Ihre Freigabe: {titulo}",
        "A aguardar a sua aprovação: {titulo}", "In attesa della sua approvazione: {titulo}",
        "Oczekuje na Twoją akceptację: {titulo}", "待您审批：{titulo}"),
    "pv.aviso.voto_hecho": _t(
        "Ya está disponible lo que votó: {titulo}", "What you voted for is now available: {titulo}",
        "Ce que vous avez voté est disponible : {titulo}", "Ihr gewünschtes Thema ist verfügbar: {titulo}",
        "Já está disponível o que votou: {titulo}", "Ciò che ha votato è ora disponibile: {titulo}",
        "To, na co głosowałeś, jest już dostępne: {titulo}", "您投票的需求已上线：{titulo}"),
    "pv.pago.concepto": _t("Factura {numero}", "Invoice {numero}", "Facture {numero}", "Rechnung {numero}",
                           "Fatura {numero}", "Fattura {numero}", "Faktura {numero}", "发票 {numero}"),
    # Solo el equipo (operador: es/en/zh).
    "pv.equipo.aprobada.titulo": {"es": "El cliente ha aprobado", "en": "The client approved", "zh": "客户已批准"},
    "pv.equipo.aprobada.cuerpo": {"es": "{resumen}", "en": "{resumen}", "zh": "{resumen}"},
    "pv.equipo.rechazada.titulo": {"es": "El cliente ha rechazado", "en": "The client rejected", "zh": "客户已拒绝"},
    "pv.equipo.rechazada.cuerpo": {"es": "{resumen}", "en": "{resumen}", "zh": "{resumen}"},
    "pv.flujo.nombre": {"es": "Aprobación del cliente", "en": "Client approval", "zh": "客户审批"},
    "pv.flujo.descripcion": {"es": "Lo decide el cliente desde su portal, con firma.",
                             "en": "The client decides from their portal, with a signature.",
                             "zh": "由客户在其门户中签字决定。"},
    "pv.flujo.paso": {"es": "Cliente", "en": "Client", "zh": "客户"},
}
