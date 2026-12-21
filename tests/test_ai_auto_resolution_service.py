"""
Test AI Auto-Resolution Service.
"""
import pytest
import uuid
from sqlalchemy.orm import Session

from app.models.service_desk import Ticket, TicketType, TicketStatus, TicketPriority
from app.services.service_desk.ai_auto_resolution_service import (
    analyze_ticket_for_resolution,
    run_daily_auto_resolution_job,
    save_auto_resolution_config,
)


def create_test_ticket(db: Session, title: str, description: str, number: str = None) -> Ticket:
    """Create a test ticket."""
    if not number:
        number = f"TEST-{uuid.uuid4().hex[:8].upper()}"

    ticket = Ticket(
        number=number,
        ticket_type=TicketType.incident,
        title=title,
        description=description,
        status=TicketStatus.new,
        priority=TicketPriority.p3_medium,
    )
    db.add(ticket)
    db.commit()
    return ticket


def test_analyze_ticket_basic(db: Session):
    """Test basic ticket analysis."""
    ticket = create_test_ticket(
        db,
        title="Password reset request",
        description="User cannot login to system. Forgot password.",
    )

    result = analyze_ticket_for_resolution(db, ticket)

    assert result["ticket_id"] == ticket.id
    assert "analysis" in result
    assert "suggestion" in result
    assert "confidence" in result
    assert 0 <= result["confidence"] <= 1
    assert "kb_sources" in result
    assert "recommendation" in result


def test_analyze_ticket_with_high_confidence(db: Session):
    """Test ticket analysis returns high confidence suggestion."""
    ticket = create_test_ticket(
        db,
        title="Printer driver installation",
        description="HP printer not recognized. Need to install drivers on Windows 10.",
    )

    result = analyze_ticket_for_resolution(db, ticket)

    # Basic checks
    assert result["confidence"] >= 0


def test_analyze_ticket_uses_persisted_thresholds(db: Session, monkeypatch):
    ticket = create_test_ticket(
        db,
        title="Password reset request",
        description="User cannot login to system. Forgot password.",
    )

    save_auto_resolution_config(
        db,
        {
            "threshold_auto": 0.60,
            "threshold_suggest": 0.40,
            "default_job_limit": 20,
            # Auditoría 22-11-2026 (C-SD2): resolver y publicar solo con la regla
            # explícita de la empresa (`auto_publish`) y respaldo en la base de
            # conocimiento; sin ella queda como sugerencia interna. El test mira
            # los umbrales guardados, así que activa la regla y da un artículo.
            "auto_publish": True,
        },
    )
    db.commit()
    from types import SimpleNamespace
    articulo = SimpleNamespace(id="kb-1", title="Reset", number="KB-1", status="published",
                               helpful_count=0, body="Restablecer la clave")
    monkeypatch.setattr(
        "app.services.service_desk.ai_auto_resolution_service._search_kb",
        lambda *_a, **_k: [articulo],
    )

    monkeypatch.setattr(
        "app.services.service_desk.ai_auto_resolution_service.call_ai",
        lambda *args, **kwargs: '{"analysis":"ok","suggestion":"reset","confidence":70,"root_cause":"known"}',
    )
    monkeypatch.setattr(
        "app.services.service_desk.ai_auto_resolution_service._composite_confidence",
        lambda *_args, **_kwargs: 0.70,
    )

    result = analyze_ticket_for_resolution(db, ticket)

    assert result["action_taken"] == "auto-resolved"
    assert result["confidence"] == 0.70


def test_run_auto_resolution_job(db: Session):
    """Test daily auto-resolution job."""
    # PENDIENTE 94: los tickets recién creados no entran (solo los de más de 15 min), así que `processed` era
    # siempre 0 y el `>= 0` no probaba nada. Se fechan una hora atrás y se exige que se procesen sin fallos.
    from datetime import datetime, timedelta, timezone
    for i in range(3):
        t = create_test_ticket(
            db,
            title=f"Test incident {i}",
            description=f"Test description {i}",
            number=f"TESTJOB-{i}-{uuid.uuid4().hex[:4].upper()}",
        )
        t.created_at = datetime.now(timezone.utc) - timedelta(hours=1)
    db.commit()

    stats = run_daily_auto_resolution_job(db)

    assert set(stats) == {"processed", "auto_resolved", "suggested", "failed", "failed_tickets"}
    assert stats["processed"] >= 3 and stats["failed"] == 0 and stats["failed_tickets"] == [], stats
    assert stats["auto_resolved"] + stats["suggested"] <= stats["processed"]


def test_job_cuenta_y_registra_el_fallo_de_cada_ticket(db: Session, monkeypatch, caplog):
    """PENDIENTE 94 D: el fallo de un ticket queda con su traza en el registro y su número en `failed_tickets`."""
    import logging
    from datetime import datetime, timedelta, timezone
    from app.services.service_desk import ai_auto_resolution_service as mod
    t = create_test_ticket(db, title="Falla", description="x", number=f"TESTFALLO-{uuid.uuid4().hex[:4].upper()}")
    t.created_at = datetime.now(timezone.utc) - timedelta(hours=1)
    db.commit()
    numero = t.number

    def revienta(*_a, **_k):
        raise RuntimeError("fallo del análisis")

    monkeypatch.setattr(mod, "analyze_ticket_for_resolution", revienta)
    with caplog.at_level(logging.ERROR, logger=mod._logger.name):
        stats = run_daily_auto_resolution_job(db)
    assert stats["failed"] >= 1 and numero in stats["failed_tickets"], stats
    assert any(r.exc_info and numero in r.getMessage() for r in caplog.records), "sin traza en el registro"


def test_job_no_tapa_un_fallo_general(db: Session, monkeypatch):
    """PENDIENTE 94 D: antes un fallo de configuración o de consulta devolvía ceros; ahora sube a quien lanza la pasada."""
    from app.services.service_desk import ai_auto_resolution_service as mod

    def revienta(*_a, **_k):
        raise RuntimeError("sin configuración")

    monkeypatch.setattr(mod, "get_auto_resolution_config", revienta)
    with pytest.raises(RuntimeError):
        run_daily_auto_resolution_job(db)


@pytest.mark.parametrize("confidence", [0.5, 0.75, 0.95])
def test_confidence_levels(db: Session, confidence: float):
    """Test different confidence levels (mocked)."""
    # This is a basic test; in reality you'd mock the call_ai response
    ticket = create_test_ticket(
        db,
        title="Test incident",
        description="Test description",
        number=f"TESTCONF-{uuid.uuid4().hex[:4].upper()}",
    )

    result = analyze_ticket_for_resolution(db, ticket)
    assert 0 <= result["confidence"] <= 1


def test_ticket_without_description(db: Session):
    """Test ticket without description."""
    ticket = Ticket(
        number=f"TESTNODESC-{uuid.uuid4().hex[:4].upper()}",
        ticket_type=TicketType.service_request,
        title="No description ticket",
        description="",  # Empty
        status=TicketStatus.new,
        priority=TicketPriority.p3_medium,
    )
    db.add(ticket)
    db.commit()

    result = analyze_ticket_for_resolution(db, ticket)

    # Should handle gracefully
    assert result["ticket_id"] == ticket.id
    assert "recommendation" in result

