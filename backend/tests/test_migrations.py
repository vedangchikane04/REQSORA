import os

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url


def test_alembic_upgrade_head_on_disposable_postgres() -> None:
    """Verify full Alembic migration chain (0001 -> head) against a disposable PostgreSQL DB."""
    test_db_url = os.getenv("TEST_DATABASE_URL")
    if not test_db_url:
        pytest.skip("TEST_DATABASE_URL not set; skipping PostgreSQL Alembic upgrade test.")

    parsed = make_url(test_db_url)
    assert parsed.database != "deliveryguard_db", (
        "SAFETY ABORT: refusing to run Alembic migration test against deliveryguard_db!"
    )

    eng = create_engine(test_db_url, pool_pre_ping=True, future=True)
    with eng.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    eng.dispose()

    cfg = Config("alembic.ini")
    # alembic/env.py reads DATABASE_URL from Settings; temporarily override via env
    prev_db_url = os.environ.get("DATABASE_URL")
    os.environ["DATABASE_URL"] = test_db_url
    from app.core.config import get_settings

    get_settings.cache_clear()
    try:
        command.upgrade(cfg, "head")
    finally:
        if prev_db_url is None:
            os.environ.pop("DATABASE_URL", None)
        else:
            os.environ["DATABASE_URL"] = prev_db_url
        get_settings.cache_clear()

    eng2 = create_engine(test_db_url, pool_pre_ping=True, future=True)
    tables = set(inspect(eng2).get_table_names())
    assert "document_extraction_records" in tables
    assert "project_automation_settings" in tables
    assert "notification_deliveries" in tables
    assert "approval_activities" in tables
    assert "risk_escalations" in tables
    assert "automation_retry_attempts" in tables
    assert "automation_error_logs" in tables
    eng2.dispose()
