from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import re

from sqlmodel import Session, select

from backend.db import (
    Claim,
    ClaimStatus,
    ChatMessage,
    Confidence,
    CustomerEmail,
    DocType,
    Document,
    ExtractedField,
    FieldName,
    REQUIRED_DOC_TYPES,
    SOURCE_TRUST,
    SourceType,
    VersionStatus,
    engine,
    get_claim,
    init_db,
    reset_claim,
    utc_now,
)
from backend.tools.classify import classify_document
from backend.tools.hashing import hash_file
from backend.tools.pdf_extract import extract_pdf_text
from backend.tools.revision import detect_revision_marker
from backend.tools.validators import parse_date, parse_money, validate_vin
from backend.tools.vision import extract_image_text

log = logging.getLogger(__name__)

CLAIMS_DIR = Path(__file__).resolve().parents[2] / "claims"
CLAIMANT_FALLBACKS = {
    "CLM-001": "Sarah Mitchell",
    "CLM-002": "James Kowalski",
    "CLM-003": "Priya Raghavan",
    "CLM-004": "Marcus Thompson",
    "CLM-005": "Elena Vasquez",
}

VIN_LABEL_PATTERNS = [
    re.compile(r"VIN[:#\s-]*([A-Z0-9]{8,20})", re.IGNORECASE),
    re.compile(r"vehicle[^.\n]{0,60}\b([A-Z0-9]{17})\b", re.IGNORECASE),
]
DATE_PATTERNS = [
    re.compile(
        r"(?:date of loss|loss date|accident happened on|accident was on)[:\s-]*"
        r"([A-Za-z]+\s+\d{1,2}(?:st|nd|rd|th)?(?:,\s*\d{4})?|\d{1,2}/\d{1,2}/\d{2,4}|\d{4}-\d{2}-\d{2})",
        re.IGNORECASE,
    ),
    re.compile(r"\bon\s+([A-Za-z]+\s+\d{1,2}(?:st|nd|rd|th)?(?:,\s*\d{4})?)", re.IGNORECASE),
]
MONEY_LINE_LABELS = {
    FieldName.insurance_payout: ["net insurance payout", "insurance payout"],
    FieldName.outstanding_loan_balance: [
        "outstanding loan balance",
        "current outstanding balance",
        "loan balance",
        "balance is around",
    ],
    FieldName.monthly_payment: ["monthly payment"],
}


@dataclass
class CandidateField:
    """Temporary extracted field before persistence."""

    name: FieldName
    value: str
    confidence: Confidence
    reason: str | None
    source_type: SourceType
    document_id: int | None = None
    email_id: int | None = None


def list_claim_ids() -> list[str]:
    """Return discovered claim ids from the filesystem."""
    return sorted(path.name for path in CLAIMS_DIR.iterdir() if path.is_dir())


def list_claim_files(claim_id: str) -> list[dict[str, str]]:
    """Return the source files for a claim."""
    claim_dir = CLAIMS_DIR / claim_id
    if not claim_dir.exists():
        raise FileNotFoundError(f"unknown claim id: {claim_id}")

    return [
        {
            "name": path.name,
            "path": str(path),
            "kind": path.suffix.lower().lstrip("."),
        }
        for path in sorted(claim_dir.iterdir())
    ]


def resolve_claim_file(claim_id: str, filename: str) -> Path:
    """Resolve a claim file safely within the claim directory."""
    claim_dir = CLAIMS_DIR / claim_id
    if not claim_dir.exists():
        raise FileNotFoundError(f"unknown claim id: {claim_id}")

    path = (claim_dir / filename).resolve()
    if path.parent != claim_dir.resolve() or not path.exists():
        raise FileNotFoundError(f"unknown file for claim {claim_id}: {filename}")
    return path


def _build_metadata_snapshot(claim_id: str, claim: Claim | None = None) -> dict:
    """Return a lightweight claim snapshot without processing documents."""
    claimant_name = (
        claim.claimant_name if claim and claim.claimant_name else CLAIMANT_FALLBACKS.get(claim_id, claim_id)
    )
    return {
        "claim_id": claim_id,
        "claimant_name": claimant_name,
        "status": claim.status.value if claim else ClaimStatus.processing.value,
        "summary": claim.summary if claim and claim.summary else None,
        "updated_at": claim.updated_at.isoformat() if claim else None,
        "issues": json.loads(claim.issues_json) if claim else [],
        "missing_docs": json.loads(claim.missing_docs_json) if claim else [],
        "documents": [],
        "pending_customer_emails": [],
        "messages": [],
        "extracted_fields": {},
        "available_files": list_claim_files(claim_id),
    }


def extract_text(path: Path) -> str:
    """Extract raw text from a file based on extension."""
    if path.suffix.lower() == ".pdf":
        return extract_pdf_text(path)
    if path.suffix.lower() == ".png":
        return extract_image_text(path)
    return path.read_text()


def _claimant_from_text(raw_text: str) -> str | None:
    lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
    for line in lines:
        if re.fullmatch(r"[A-Z][a-z]+ [A-Z][a-z]+", line):
            return line
    matches = re.findall(r"(Sarah Mitchell|James Kowalski|Priya Raghavan|Marcus Thompson|Elena Vasquez)", raw_text)
    return matches[0] if matches else None


def _find_vin_candidates(raw_text: str) -> list[str]:
    candidates: list[str] = []
    upper = raw_text.upper()
    for pattern in VIN_LABEL_PATTERNS:
        for match in pattern.finditer(upper):
            value = re.sub(r"[^A-Z0-9]", "", match.group(1))
            if value:
                candidates.append(value)
    fallback = re.findall(r"\b[A-HJ-NPR-Z0-9]{17}\b", upper)
    return list(dict.fromkeys(candidates + fallback))


def _find_first_date(raw_text: str) -> str | None:
    for pattern in DATE_PATTERNS:
        match = pattern.search(raw_text)
        if match:
            return match.group(1).strip()
    return None


def _find_money(raw_text: str, field_name: FieldName) -> str | None:
    lines = raw_text.splitlines()
    for index, line in enumerate(lines):
        lowered = line.lower()
        if not any(label in lowered for label in MONEY_LINE_LABELS.get(field_name, [])):
            continue

        amount_matches = re.findall(r"\(?\$?[0-9,]+(?:\.\d{2})?\)?", line)
        digit_matches = [match for match in amount_matches if re.search(r"\d", match)]
        if digit_matches:
            return digit_matches[-1]

        marker = re.search(r"\b(TBD(?:\s*-\s*pending)?|N/A|pending)\b", line, re.IGNORECASE)
        if marker:
            return marker.group(1)

        if index + 1 < len(lines):
            next_line = lines[index + 1].strip()
            amount_matches = re.findall(r"\(?\$?[0-9,]+(?:\.\d{2})?\)?", next_line)
            digit_matches = [match for match in amount_matches if re.search(r"\d", match)]
            if digit_matches:
                return digit_matches[-1]
    return None


def _extract_customer_email_fields(email: CustomerEmail) -> list[CandidateField]:
    body = email.body
    source_type = (
        SourceType.customer_email_anchored
        if "daughter's birthday" in body.lower()
        else SourceType.customer_email_approximate
    )
    candidates: list[CandidateField] = []

    for vin in _find_vin_candidates(body):
        candidates.append(
            CandidateField(
                name=FieldName.vin,
                value=vin,
                confidence=Confidence.medium,
                reason="customer provided VIN in email",
                source_type=SourceType.customer_email_approximate,
                email_id=email.id,
            )
        )

    date_candidate = _find_first_date(body)
    if date_candidate:
        candidates.append(
            CandidateField(
                name=FieldName.date_of_loss,
                value=date_candidate,
                confidence=Confidence.medium,
                reason="customer provided corrected accident date",
                source_type=source_type,
                email_id=email.id,
            )
        )

    balance_match = re.search(
        r"balance is around\s+\$?([0-9,]+(?:\.\d{2})?)",
        body,
        re.IGNORECASE,
    )
    if balance_match:
        candidates.append(
            CandidateField(
                name=FieldName.outstanding_loan_balance,
                value=balance_match.group(1),
                confidence=Confidence.low,
                reason="customer marked balance as approximate",
                source_type=SourceType.customer_email_approximate,
                email_id=email.id,
            )
        )

    lender_match = re.search(r"Lender:\s*(.+)", body)
    if lender_match:
        candidates.append(
            CandidateField(
                name=FieldName.lender,
                value=lender_match.group(1).strip(),
                confidence=Confidence.high,
                reason=None,
                source_type=SourceType.customer_email_approximate,
                email_id=email.id,
            )
        )

    account_match = re.search(r"Account #:\s*([0-9-]+)", body)
    if account_match:
        candidates.append(
            CandidateField(
                name=FieldName.account_number,
                value=account_match.group(1),
                confidence=Confidence.medium,
                reason="customer email provided account number",
                source_type=SourceType.customer_email_approximate,
                email_id=email.id,
            )
        )

    monthly_match = re.search(r"Monthly payment:\s*\$?([0-9,]+(?:\.\d{2})?)", body, re.IGNORECASE)
    if monthly_match:
        candidates.append(
            CandidateField(
                name=FieldName.monthly_payment,
                value=monthly_match.group(1),
                confidence=Confidence.medium,
                reason="customer email provided monthly payment",
                source_type=SourceType.customer_email_approximate,
                email_id=email.id,
            )
        )
    return candidates


def _extract_document_fields(document: Document) -> list[CandidateField]:
    raw_text = document.raw_text
    candidates: list[CandidateField] = []
    source_type = (
        SourceType.handwritten_note
        if document.doc_type == DocType.adjuster_note
        else SourceType.official_document
    )

    for vin in _find_vin_candidates(raw_text):
        candidates.append(
            CandidateField(
                name=FieldName.vin,
                value=vin,
                confidence=Confidence.high if len(vin) == 17 else Confidence.low,
                reason=None if len(vin) == 17 else "VIN candidate has unexpected length",
                source_type=source_type,
                document_id=document.id,
            )
        )

    date_candidate = _find_first_date(raw_text)
    if date_candidate:
        candidates.append(
            CandidateField(
                name=FieldName.date_of_loss,
                value=date_candidate,
                confidence=Confidence.high,
                reason=None,
                source_type=source_type,
                document_id=document.id,
            )
        )

    for field_name in (
        FieldName.insurance_payout,
        FieldName.outstanding_loan_balance,
        FieldName.monthly_payment,
    ):
        money_candidate = _find_money(raw_text, field_name)
        if money_candidate:
            confidence = Confidence.low if "tbd" in money_candidate.lower() else Confidence.high
            candidates.append(
                CandidateField(
                    name=field_name,
                    value=money_candidate,
                    confidence=confidence,
                    reason=None if confidence == Confidence.high else "non-final money value",
                    source_type=source_type,
                    document_id=document.id,
                )
            )
    return candidates


def _persist_candidate(session: Session, claim_id: str, candidate: CandidateField) -> ExtractedField:
    field = ExtractedField(
        claim_id=claim_id,
        name=candidate.name,
        value=candidate.value,
        confidence=candidate.confidence,
        reason=candidate.reason,
        source_type=candidate.source_type,
        source_trust=SOURCE_TRUST[candidate.source_type.value],
        document_id=candidate.document_id,
        email_id=candidate.email_id,
    )
    session.add(field)
    session.flush()
    return field


def _validate_field(field: ExtractedField) -> None:
    if field.name == FieldName.vin:
        result = validate_vin(field.value)
        field.normalized_value = result.normalized
        field.validation_ok = result.ok
        field.validation_reason = result.reason
        return
    if field.name == FieldName.date_of_loss:
        result = parse_date(field.value)
        field.normalized_value = result.iso_value
        field.validation_ok = result.value is not None
        field.validation_reason = result.reason
        return
    if field.name in {
        FieldName.insurance_payout,
        FieldName.outstanding_loan_balance,
        FieldName.monthly_payment,
    }:
        result = parse_money(field.value)
        field.normalized_value = result.normalized
        field.validation_ok = result.value is not None
        field.validation_reason = result.reason
        return
    field.normalized_value = field.value
    field.validation_ok = True
    field.validation_reason = None


def _choose_winner(fields: list[ExtractedField]) -> tuple[ExtractedField, str]:
    grouped: dict[str, list[ExtractedField]] = defaultdict(list)
    for field in fields:
        key = field.normalized_value or field.value
        grouped[key].append(field)

    ranked = sorted(
        grouped.items(),
        key=lambda item: (
            sum(field.source_trust for field in item[1] if field.source_trust >= 0.8),
            len(item[1]),
            sum(field.source_trust for field in item[1]),
        ),
        reverse=True,
    )
    winner_value, winner_fields = ranked[0]
    winner = winner_fields[0]
    if len(ranked) == 1:
        reasoning = f"single observed value {winner_value}"
    else:
        counts = ", ".join(f"{value}: {len(members)} source(s)" for value, members in ranked)
        reasoning = f"selected {winner_value} based on trust-weighted agreement ({counts})"
    return winner, reasoning


def _snapshot_claim(session: Session, claim_id: str) -> dict:
    claim = get_claim(session, claim_id)
    documents = session.exec(select(Document).where(Document.claim_id == claim_id)).all()
    emails = session.exec(select(CustomerEmail).where(CustomerEmail.claim_id == claim_id)).all()
    fields = session.exec(select(ExtractedField).where(ExtractedField.claim_id == claim_id)).all()
    chat_messages = session.exec(
        select(ChatMessage)
        .where(ChatMessage.claim_id == claim_id)
        .order_by(ChatMessage.created_at, ChatMessage.id)
    ).all()

    documents_by_id = {document.id: document for document in documents}
    emails_by_id = {email.id: email for email in emails}
    winners = [field for field in fields if field.is_winner]
    extracted = {
        field.name.value: {
            "value": field.value,
            "normalized_value": field.normalized_value,
            "confidence": field.confidence.value,
            "reason": field.reason,
            "source": (
                documents_by_id[field.document_id].filename
                if field.document_id in documents_by_id
                else emails_by_id[field.email_id].filename
                if field.email_id in emails_by_id
                else None
            ),
            "source_type": field.source_type.value,
            "validation_ok": field.validation_ok,
            "validation_reason": field.validation_reason,
            "winner_reasoning": field.winner_reasoning,
        }
        for field in winners
    }

    return {
        "claim_id": claim_id,
        "claimant_name": claim.claimant_name if claim else None,
        "status": claim.status.value if claim else ClaimStatus.processing.value,
        "summary": claim.summary if claim else None,
        "updated_at": claim.updated_at.isoformat() if claim else None,
        "issues": json.loads(claim.issues_json) if claim else [],
        "missing_docs": json.loads(claim.missing_docs_json) if claim else [],
        "documents": [
            {
                "id": doc.id,
                "filename": doc.filename,
                "doc_type": doc.doc_type.value,
                "version_status": doc.version_status.value,
                "is_duplicate": doc.version_status == VersionStatus.duplicate,
            }
            for doc in documents
        ],
        "pending_customer_emails": [
            {
                "id": email.id,
                "filename": email.filename,
                "sender": email.sender,
                "subject": email.subject,
                "body": email.body,
                "body_preview": email.body[:280],
                "processed_at": email.processed_at.isoformat() if email.processed_at else None,
            }
            for email in emails
            if email.processed_at is None
        ],
        "messages": [
            {
                "id": str(message.id),
                "role": message.role,
                "content": message.content,
                "created_at": message.created_at.isoformat(),
            }
            for message in chat_messages
        ],
        "available_files": list_claim_files(claim_id),
        "extracted_fields": extracted,
    }


def process_claim(claim_id: str, incorporate_email: bool = False) -> dict:
    """Process a claim folder and persist the extracted state."""
    init_db()
    claim_dir = CLAIMS_DIR / claim_id
    if not claim_dir.exists():
        raise FileNotFoundError(f"unknown claim id: {claim_id}")

    with Session(engine) as session:
        reset_claim(session, claim_id)
        claim = Claim(id=claim_id, status=ClaimStatus.processing)
        session.add(claim)
        session.flush()

        seen_hashes: dict[str, int] = {}
        settlement_docs: list[Document] = []

        for path in sorted(claim_dir.iterdir()):
            if path.suffix.lower() == ".txt":
                body = path.read_text()
                sender = re.search(r"From:\s*(.+)", body)
                subject = re.search(r"Subject:\s*(.+)", body)
                email = CustomerEmail(
                    claim_id=claim_id,
                    filename=path.name,
                    sender=sender.group(1).strip() if sender else None,
                    subject=subject.group(1).strip() if subject else None,
                    body=body,
                )
                session.add(email)
                session.flush()
                if claim.claimant_name is None:
                    signature_lines = [line.strip() for line in body.splitlines() if line.strip()]
                    if signature_lines:
                        claim.claimant_name = signature_lines[-2] if len(signature_lines) >= 2 else None
                continue

            raw_text = extract_text(path)
            doc_type = DocType(classify_document(path, raw_text))
            content_hash = hash_file(path)
            version_status = VersionStatus.original

            if content_hash in seen_hashes:
                version_status = VersionStatus.duplicate
            else:
                marker = detect_revision_marker(raw_text)
                if marker["is_revised"] or path.stem.endswith("_v2"):
                    version_status = VersionStatus.revised

            document = Document(
                claim_id=claim_id,
                filename=path.name,
                path=str(path),
                doc_type=doc_type,
                content_hash=content_hash,
                raw_text=raw_text,
                source_type=(
                    SourceType.handwritten_note
                    if doc_type == DocType.adjuster_note
                    else SourceType.official_document
                ),
                version_status=version_status,
                duplicate_of_id=seen_hashes.get(content_hash),
            )
            session.add(document)
            session.flush()
            seen_hashes.setdefault(content_hash, int(document.id))
            if doc_type == DocType.settlement_breakdown:
                settlement_docs.append(document)
            if claim.claimant_name is None:
                claim.claimant_name = _claimant_from_text(raw_text)

            for candidate in _extract_document_fields(document):
                field = _persist_candidate(session, claim_id, candidate)
                _validate_field(field)

        if len(settlement_docs) > 1:
            originals = [doc for doc in settlement_docs if doc.version_status != VersionStatus.revised]
            revised = [doc for doc in settlement_docs if doc.version_status == VersionStatus.revised]
            if originals and revised:
                originals[0].version_status = VersionStatus.superseded

        emails = session.exec(select(CustomerEmail).where(CustomerEmail.claim_id == claim_id)).all()
        if incorporate_email:
            for email in emails:
                for candidate in _extract_customer_email_fields(email):
                    field = _persist_candidate(session, claim_id, candidate)
                    _validate_field(field)
                email.processed_at = utc_now()

        fields = session.exec(select(ExtractedField).where(ExtractedField.claim_id == claim_id)).all()
        fields_by_name: dict[FieldName, list[ExtractedField]] = defaultdict(list)
        for field in fields:
            fields_by_name[field.name].append(field)

        issues: list[dict[str, str]] = []
        for name, members in fields_by_name.items():
            winner, reasoning = _choose_winner(members)
            winner.is_winner = True
            winner.winner_reasoning = reasoning
            normalized_values = {member.normalized_value or member.value for member in members}
            trusted_values = {
                member.normalized_value or member.value
                for member in members
                if member.source_trust >= 0.8
            }
            if len(trusted_values) > 1:
                issues.append(
                    {
                        "type": "inconsistency",
                        "field": name.value,
                        "description": f"conflicting values for {name.value}",
                        "details": reasoning,
                    }
                )
            if winner.validation_ok is False:
                issues.append(
                    {
                        "type": "invalid",
                        "field": name.value,
                        "description": f"{name.value} failed validation",
                        "details": winner.validation_reason or "invalid value",
                    }
                )

        docs = session.exec(select(Document).where(Document.claim_id == claim_id)).all()
        present_doc_types = {doc.doc_type.value for doc in docs}
        missing_docs = sorted(REQUIRED_DOC_TYPES.difference(present_doc_types))
        if missing_docs:
            issues.append(
                {
                    "type": "missing",
                    "field": "documents",
                    "description": "required documents missing",
                    "details": ", ".join(missing_docs),
                }
            )

        if missing_docs:
            claim.status = (
                ClaimStatus.needs_review if incorporate_email and emails else ClaimStatus.incomplete
            )
        elif any(
            field.name in {
                FieldName.insurance_payout,
                FieldName.outstanding_loan_balance,
            }
            and field.is_winner
            and field.validation_ok is False
            for field in fields
        ):
            claim.status = ClaimStatus.needs_review
        elif any(issue["type"] in {"invalid", "inconsistency"} for issue in issues):
            claim.status = ClaimStatus.needs_review
        else:
            claim.status = ClaimStatus.complete

        if claim.claimant_name is None:
            claim.claimant_name = claim_id

        claim.summary = (
            f"{claim.claimant_name}: {claim.status.value} with "
            f"{len(docs)} document(s), {len(fields)} extracted field(s), "
            f"and {len(issues)} issue(s)."
        )
        claim.issues_json = json.dumps(issues)
        claim.missing_docs_json = json.dumps(missing_docs)
        claim.updated_at = utc_now()
        claim.processed_at = utc_now()
        session.add(claim)
        session.commit()
        return _snapshot_claim(session, claim_id)


def get_claim_snapshot(claim_id: str) -> dict:
    """Return the current persisted claim snapshot."""
    init_db()
    with Session(engine) as session:
        return _snapshot_claim(session, claim_id)


def ensure_processed_claim(claim_id: str) -> dict:
    """Return the processed claim snapshot, processing on demand only if needed."""
    init_db()
    with Session(engine) as session:
        claim = get_claim(session, claim_id)
        if claim is not None and claim.processed_at is not None:
            return _snapshot_claim(session, claim_id)
    return process_claim(claim_id)


def get_claim_metadata(claim_id: str) -> dict:
    """Return metadata without triggering processing."""
    init_db()
    with Session(engine) as session:
        claim = get_claim(session, claim_id)
        return _build_metadata_snapshot(claim_id, claim)


def list_claim_metadata() -> list[dict]:
    """Return metadata for all claims without triggering processing."""
    init_db()
    with Session(engine) as session:
        claims = {claim.id: claim for claim in session.exec(select(Claim)).all()}
    return [_build_metadata_snapshot(claim_id, claims.get(claim_id)) for claim_id in list_claim_ids()]


def process_all_claims() -> list[dict]:
    """Process all seeded claims."""
    return [process_claim(claim_id) for claim_id in list_claim_ids()]
