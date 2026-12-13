"""Portal de valor del cliente, bloques 1-4 (PENDIENTE 76, docs/portal/PORTAL_DE_VALOR.md).

Valores por defecto; se leen en vivo por empresa (grupo `portal_valor` del catálogo de ajustes, Configuración
dinámica). Las credenciales de la pasarela de pago NO van aquí: Stripe usa las suyas por empresa (`stripe_service`).
"""
from pydantic import Field


class PortalValorSettingsMixin:
    PORTAL_INFORME_DIA_PREPARACION: int = Field(
        default=3, env="PORTAL_INFORME_DIA_PREPARACION",
        description="Executive report — day of the month on which the drafts of the previous month are prepared (1-28; 0: only by hand)")
    PORTAL_INFORME_HORA_ENVIO: int = Field(
        default=8, env="PORTAL_INFORME_HORA_ENVIO",
        description="Executive report — hour (company time zone) from which a published report is e-mailed to the recipients chosen by the customer")
    PORTAL_INFORME_ENLACE_DIAS: int = Field(
        default=30, env="PORTAL_INFORME_ENLACE_DIAS",
        description="Executive report — days a signed link to the PDF is valid")
    PORTAL_INFORME_MAX_TOKENS: int = Field(
        default=900, env="PORTAL_INFORME_MAX_TOKENS",
        description="Executive report — max tokens of the AI draft (model chosen in AI Hub, route 'portal_valor')")
    PORTAL_PASARELA_DE_PAGO: str = Field(
        default="", env="PORTAL_PASARELA_DE_PAGO",
        description="Online payment of invoices in the portal — gateway: empty (off), stripe (the company's Stripe account) or doble (test double; refused in production)")
    PORTAL_VOTOS_PESO: float = Field(
        default=0.02, env="PORTAL_VOTOS_PESO",
        description="Votes — extra weight of a product need per portal vote on its requests (weight × (1 + votes × this))")
    PORTAL_VOTOS_RETENCION_DIAS: int = Field(
        default=1095, env="PORTAL_VOTOS_RETENCION_DIAS",
        description="Votes — days a vote is kept after its request is closed (personal data; legal hold prevails)")
    PORTAL_DESTINATARIOS_RETENCION_DIAS: int = Field(
        default=365, env="PORTAL_DESTINATARIOS_RETENCION_DIAS",
        description="Executive report — days a removed recipient is kept before it is erased (personal data; legal hold prevails)")
    PORTAL_ASISTENTE_CUENTA_MAX_TOKENS: int = Field(
        default=700, env="PORTAL_ASISTENTE_CUENTA_MAX_TOKENS",
        description="Account assistant — max tokens per AI answer (model chosen in AI Hub, route 'portal_valor')")
    PORTAL_DISPONIBILIDAD_DIAS: int = Field(
        default=30, env="PORTAL_DISPONIBILIDAD_DIAS",
        description="Status page — days over which the availability of the customer's service is measured")
