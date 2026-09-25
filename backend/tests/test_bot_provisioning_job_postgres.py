"""Opt-in PostgreSQL constraint proof for RENT-004A (NOT executed by default)."""

import os
from urllib.parse import urlsplit

import pytest

if os.getenv("BOT_PROVISIONING_POSTGRES_TEST") != "1":
    pytest.skip(
        "Bot provisioning PostgreSQL test requires explicit opt-in.",
        allow_module_level=True,
    )
if os.getenv("APP_ENV") != "test":
    raise RuntimeError("APP_ENV harus persis 'test'.")

from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.exc import IntegrityError  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.models import (  # noqa: E402
    BotProvisioningJob,
    BotProvisioningJobState,
)


DATABASE_URL = os.getenv("DATABASE_URL", "")
parts = urlsplit(DATABASE_URL.replace("postgresql+psycopg", "http", 1))
database_name = parts.path.lstrip("/").lower()
if not DATABASE_URL.startswith("postgresql+psycopg"):
    raise RuntimeError("DATABASE_URL harus memakai postgresql+psycopg.")
if parts.hostname not in {"127.0.0.1", "localhost", "::1"}:
    raise RuntimeError("PostgreSQL provisioning test hanya boleh loopback.")
if not database_name.endswith("_test"):
    raise RuntimeError("Database provisioning harus bernama *_test.")
if any(fragment in database_name for fragment in ("prod", "live", "staging")):
    raise RuntimeError("Database provisioning terlihat non-disposable.")


def test_postgres_rejects_duplicate_active_provisioning_job() -> None:
    engine = create_engine(DATABASE_URL)
    try:
        with Session(engine) as db:
            existing = db.query(BotProvisioningJob).filter(
                BotProvisioningJob.state.in_(
                    [BotProvisioningJobState.PENDING, BotProvisioningJobState.RUNNING]
                )
            ).first()
            assert existing is not None, "Butuh satu job aktif disposable untuk proof."
            duplicate = BotProvisioningJob(
                job_reference="PRV-FFFFFFFFFFFFFFFFFFFF",
                rental_entitlement_id=existing.rental_entitlement_id,
                customer_id=existing.customer_id,
                product_id=existing.product_id,
                plan_id=existing.plan_id,
                offer_id=existing.offer_id,
                bot_definition_id=existing.bot_definition_id,
                selected_release_id=existing.selected_release_id,
                selected_release_version=existing.selected_release_version,
                state=BotProvisioningJobState.PENDING,
                requested_by_admin_id=existing.requested_by_admin_id,
            )
            db.add(duplicate)
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()
    finally:
        engine.dispose()


def test_postgres_rejects_mismatched_provisioning_chains() -> None:
    engine = create_engine(DATABASE_URL)
    try:
        with Session(engine) as db:
            existing = db.query(BotProvisioningJob).first()
            assert existing is not None, "Butuh satu job disposable untuk proof."
            mismatched = BotProvisioningJob(
                job_reference="PRV-EEEEEEEEEEEEEEEEEEEE",
                rental_entitlement_id=existing.rental_entitlement_id,
                customer_id=existing.customer_id + 999_999,
                product_id=existing.product_id,
                plan_id=existing.plan_id,
                offer_id=existing.offer_id,
                bot_definition_id=existing.bot_definition_id,
                selected_release_id=existing.selected_release_id,
                selected_release_version=existing.selected_release_version,
                state=BotProvisioningJobState.FAILED,
                requested_by_admin_id=existing.requested_by_admin_id,
            )
            db.add(mismatched)
            with pytest.raises(IntegrityError):
                db.commit()
            db.rollback()
    finally:
        engine.dispose()
