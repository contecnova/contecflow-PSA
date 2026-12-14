"""
AI Providers — Configuración multi-proveedor de IA.
Soporta: Anthropic (Claude), OpenAI (GPT), Google (Gemini),
         DeepSeek, Ollama/Llama, Mistral, Groq.
"""
import uuid
import enum
from sqlalchemy import Column, String, Boolean, DateTime, Text, Integer, Float, ForeignKey, Enum
from sqlalchemy.sql import func
from app.db.base import Base
from app.models.money import Rate
from app.models._secreto_de_conexion import SecretoDeConexion


class AIProviderType(str, enum.Enum):
    anthropic = "anthropic"   # Claude 3.5/4
    openai    = "openai"      # GPT-4o, GPT-4, GPT-3.5
    gemini    = "gemini"      # Gemini 2.x Pro/Flash
    deepseek  = "deepseek"    # DeepSeek-V3, DeepSeek-R1
    ollama    = "ollama"      # Llama 3, Mistral, Phi (local)
    groq      = "groq"        # Llama, Mixtral via Groq (ultra rápido)
    mistral   = "mistral"     # Mistral Large, Codestral
    azure     = "azure"       # Azure OpenAI


class AIProviderStatus(str, enum.Enum):
    active   = "active"
    inactive = "inactive"
    error    = "error"


class AIProvider(Base):
    """Configuración de un proveedor de IA para la organización."""
    __tablename__ = "ai_providers"
    # TenantSession should include shared/global provider rows (org_id IS NULL)
    # so tenant users can use centrally managed AI connectors.
    _tenant_filter_include_global = True

    id           = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True, index=True)
    name         = Column(String(100), nullable=False)           # "Claude Production", "GPT-4 Dev"
    # Migración 264 (PENDIENTE 8): texto validado contra el catálogo (`_proveedores` de ai_models.json), no un
    # enumerado fijo de 8: añadir un proveedor ya no exige cambiar el esquema. `AIProviderType` queda como los
    # nombres de los de siempre.
    provider     = Column(String(40), nullable=False)
    status       = Column(Enum(AIProviderStatus), default=AIProviderStatus.active)

    # Credenciales. D-16 resto completo (01-12-2026, migración 258): la clave ya no es columna; es
    # la credencial cifrada `conexion.ia`/`api_key` del almacén común (`integration_credentials`,
    # `conexion_id` = id). Se lee igual (cifrada); se guarda con `guardar_secreto_de_conexion`.
    api_key      = SecretoDeConexion("conexion.ia", "api_key")
    api_base_url = Column(String(500), nullable=True)           # Para Ollama/Azure custom
    api_version  = Column(String(50),  nullable=True)           # Para Azure

    # Modelo por defecto para este proveedor
    default_model    = Column(String(100), nullable=True)
    # Modelos disponibles (JSON lista separada por comas)
    available_models = Column(Text, nullable=True)

    # Configuración
    # Orden de respaldo: si el elegido falla se prueban los demas de menor a mayor.
    priority = Column(Integer, default=100, nullable=False, server_default="100")
    is_default       = Column(Boolean, default=False)            # Proveedor por defecto
    max_tokens       = Column(Integer, default=2000)
    temperature      = Column(Float, default=0.7)
    timeout_seconds  = Column(Integer, default=30)

    # Estadísticas de uso
    total_requests   = Column(Integer, default=0)
    total_tokens_in  = Column(Integer, default=0)
    total_tokens_out = Column(Integer, default=0)
    total_cost_usd   = Column(Rate, default=0.0)
    last_used_at     = Column(DateTime(timezone=True), nullable=True)
    last_error       = Column(Text, nullable=True)
    last_error_at    = Column(DateTime(timezone=True), nullable=True)

    created_at   = Column(DateTime(timezone=True), server_default=func.now())
    updated_at   = Column(DateTime(timezone=True), onupdate=func.now())
    created_by   = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)

    is_active    = Column(Boolean, default=True, nullable=False, server_default="1", index=True)  # audit #36 soft-delete


class AIUsageLog(Base):
    """Log de uso de IA por petición."""
    __tablename__ = "ai_usage_logs"

    id           = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    organization_id = Column(String(36), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True)  # audit #7
    provider_id  = Column(String(36), ForeignKey("ai_providers.id", ondelete="SET NULL"), nullable=True, index=True)
    user_id      = Column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    module       = Column(String(50),  nullable=False)   # nexusagent, oracle, sprint, meetings...
    model        = Column(String(100), nullable=True)
    tokens_in    = Column(Integer, default=0)
    tokens_out   = Column(Integer, default=0)
    cost_usd     = Column(Rate, default=0.0)
    latency_ms   = Column(Integer, nullable=True)
    success      = Column(Boolean, default=True)
    error_msg    = Column(Text, nullable=True)
    # PENDIENTE 79 (migración 372): columna de partición en PostgreSQL (`app/db/particiones.py`), NOT NULL; la clave
    # primaria allí es `(id, created_at)`, el ORM sigue identificando por `id`.
    created_at   = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    # PENDIENTE 77 (migración 320): a qué proyecto y tarea se carga el consumo (partida `ia` de su presupuesto).
    project_id   = Column(String(36), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True, index=True)
    task_id      = Column(String(36), ForeignKey("tasks.id", ondelete="SET NULL"), nullable=True, index=True)
