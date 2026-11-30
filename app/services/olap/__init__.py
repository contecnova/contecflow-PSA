"""KPIs operativos en PostgreSQL (antes, el almacén OLAP compartido; retirado en la F4 del
motor analítico, 29-11-2026). El almacén DuckDB que queda es el del motor, por empresa."""
from app.services.olap.query_engine import get_kpi_summary

__all__ = ["get_kpi_summary"]
