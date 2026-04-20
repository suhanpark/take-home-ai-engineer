from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from pathlib import Path

from sqlalchemy import Column, Text
from sqlmodel import Field, Session, SQLModel, create_engine, delete, select


def utc_now() -> datetime:
    """Return the current UTC timestamp."""
    return datetime.now(timezone.utc)


REPO_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = REPO_ROOT / "app.db"
engine = create_engine(
    f"sqlite:///{DB_PATH}",
    echo=False,
    connect_args={"check_same_thread": False, "timeout": 30},
)


class ClaimStatus(str, Enum):
    """High-level claim state."""

    processing = "processing"
    complete = "complete"
    incomplete = "incomplete"
    needs_review = "needs_review"


class DocType(str, Enum):
    """Known document types."""

    police_report = "police_report"
    finance_agreement = "finance_agreement"
    settlement_breakdown = "settlement_breakdown"
    customer_reply = "customer_reply"
    tow_receipt = "tow_receipt"
    adjuster_note = "adjuster_note"
    unknown = "unknown"


class VersionStatus(str, Enum):
    """Document revision status."""

    original = "original"
    revised = "revised"
    superseded = "superseded"
    duplicate = "duplicate"


class FieldName(str, Enum):
    """Canonical field names extracted across documents."""

    vin = "vin"
    date_of_loss = "date_of_loss"
    insurance_payout = "insurance_payout"
    outstanding_loan_balance = "outstanding_loan_balance"
    lender = "lender"
    account_number = "account_number"
    monthly_payment = "monthly_payment"


class SourceType(str, Enum):
    """Origin types used in reconciliation."""

    official_document = "official_document"
    handwritten_note = "handwritten_note"
    customer_email_anchored = "customer_email_anchored"
    customer_email_approximate = "customer_email_approximate"


class Confidence(str, Enum):
    """Extraction confidence buckets."""

    high = "high"
    medium = "medium"
    low = "low"


SOURCE_TRUST = {
    SourceType.official_document.value: 1.0,
    SourceType.customer_email_anchored.value: 0.8,
    SourceType.handwritten_note.value: 0.6,
    SourceType.customer_email_approximate.value: 0.4,
}

REQUIRED_DOC_TYPES = {
    DocType.police_report.value,
    DocType.finance_agreement.value,
    DocType.settlement_breakdown.value,
}


class Claim(SQLModel, table=True):
    """Persisted claim summary."""

    id: str = Field(primary_key=True)
    claimant_name: str | None = None
    status: ClaimStatus = Field(default=ClaimStatus.processing)
    summary: str | None = Field(default=None, sa_column=Column(Text))
    issues_json: str = Field(default="[]", sa_column=Column(Text))
    missing_docs_json: str = Field(default="[]", sa_column=Column(Text))
    created_at: datetime = Field(default_factory=utc_now)
    updated_at: datetime = Field(default_factory=utc_now)
    processed_at: datetime | None = None


class Document(SQLModel, table=True):
    """Persisted claim document."""

    id: int | None = Field(default=None, primary_key=True)
    claim_id: str = Field(index=True)
    filename: str
    path: str
    doc_type: DocType = Field(default=DocType.unknown)
    content_hash: str = Field(index=True)
    raw_text: str = Field(default="", sa_column=Column(Text))
    source_type: SourceType = Field(default=SourceType.official_document)
    version_status: VersionStatus = Field(default=VersionStatus.original)
    duplicate_of_id: int | None = None
    created_at: datetime = Field(default_factory=utc_now)


class CustomerEmail(SQLModel, table=True):
    """Persisted customer email."""

    id: int | None = Field(default=None, primary_key=True)
    claim_id: str = Field(index=True)
    filename: str
    sender: str | None = None
    subject: str | None = None
    body: str = Field(default="", sa_column=Column(Text))
    processed_at: datetime | None = None
    created_at: datetime = Field(default_factory=utc_now)


class ExtractedField(SQLModel, table=True):
    """Persisted extracted field with provenance and validation."""

    id: int | None = Field(default=None, primary_key=True)
    claim_id: str = Field(index=True)
    name: FieldName = Field(index=True)
    value: str
    normalized_value: str | None = None
    confidence: Confidence = Field(default=Confidence.medium)
    reason: str | None = Field(default=None, sa_column=Column(Text))
    source_type: SourceType
    source_trust: float
    document_id: int | None = Field(default=None, foreign_key="document.id")
    email_id: int | None = Field(default=None, foreign_key="customeremail.id")
    validation_ok: bool | None = None
    validation_reason: str | None = Field(default=None, sa_column=Column(Text))
    is_winner: bool = False
    winner_reasoning: str | None = Field(default=None, sa_column=Column(Text))
    created_at: datetime = Field(default_factory=utc_now)


class ChatMessage(SQLModel, table=True):
    """Persisted chat transcript entry."""

    id: int | None = Field(default=None, primary_key=True)
    claim_id: str = Field(index=True)
    role: str
    content: str = Field(sa_column=Column(Text))
    tool_calls_json: str = Field(default="[]", sa_column=Column(Text))
    created_at: datetime = Field(default_factory=utc_now)


def init_db() -> None:
    """Create database tables."""
    SQLModel.metadata.create_all(engine)


def reset_claim(session: Session, claim_id: str) -> None:
    """Delete persisted rows for a claim before reprocessing."""
    for model in (ExtractedField, CustomerEmail, Document, ChatMessage):
        session.exec(delete(model).where(model.claim_id == claim_id))
    session.exec(delete(Claim).where(Claim.id == claim_id))


def get_claim(session: Session, claim_id: str) -> Claim | None:
    """Return a claim row by id."""
    return session.exec(select(Claim).where(Claim.id == claim_id)).first()
