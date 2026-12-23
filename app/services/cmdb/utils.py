"""
CMDB Common Utilities — Constants and shared functions
=========================================================
Definiciones compartidas de constantes, funciones UTC, y tipos.
"""
from app.core.timeutil import utcnow_aware as _utcnow_aware

# Provider type constants
PROVIDER_AWS = "aws"
PROVIDER_K8S = "kubernetes"
PROVIDER_VSPHERE = "vsphere"
PROVIDER_AZURE = "azure"
PROVIDER_GCP = "gcp"
PROVIDER_SNMP = "snmp"
PROVIDER_AGENT = "agent"

SUPPORTED_PROVIDERS = {
    PROVIDER_AWS,
    PROVIDER_K8S,
    PROVIDER_VSPHERE,
    PROVIDER_AZURE,
    PROVIDER_GCP,
    PROVIDER_SNMP,
    PROVIDER_AGENT,
}

# Agent OS type mapping
AGENT_CI_TYPE_MAP = {
    "windows": "server",
    "linux": "server",
}


# PENDIENTE 146: un único reloj (app/core/timeutil.py); el nombre local se conserva por compatibilidad.
utcnow = _utcnow_aware
