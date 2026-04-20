# Claims Copilot

Adjuster-facing claims workspace for the Jaseci Labs AI Engineer take-home.

The app ingests the five seeded claim folders, extracts and validates key claim data, decides a claim status, generates structured output artifacts, and exposes an interactive UI for reviewing each claim and chatting about it.

## What it does

- Reads each claim folder from `claims/CLM-00X`
- Extracts text from PDFs and images
- Classifies documents and detects duplicates / revisions
- Pulls claim fields such as VIN, date of loss, payout, loan balance, and monthly payment when available
- Validates and reconciles conflicting values
- Assigns `complete`, `incomplete`, or `needs_review`
- Writes `out/CLM-00X.json` and `out/priority.json`
- Provides a Next.js UI with a claim sidebar, source-file viewer, pending email card, and model-backed claim chat

## Current claim outcomes

| Claim | Expected current state | Current pipeline output |
| --- | --- | --- |
| `CLM-001` | `complete` | `complete` |
| `CLM-002` | `incomplete` | `incomplete` |
| `CLM-003` | `needs_review` | `needs_review` |
| `CLM-004` | `needs_review` | `needs_review` |
| `CLM-005` | `incomplete` before reply | `incomplete` before reply |

`CLM-005` is intended to move to `needs_review` after reply incorporation. The current UI supports reply incorporation, but that post-reply state still needs stronger test coverage and artifact verification.

## Thought process

### 1. Start with deterministic claim state, not chat

The first priority was to make claim processing reproducible. That meant:

- ingest every file in a claim folder
- extract text reliably
- classify documents
- validate fields
- persist the result

Why: if the base claim state is unstable, an agent chat layer only hides errors behind fluent text.

### 2. Separate perception from claim reasoning

Perception and reasoning are different problems:

- PDFs use `docling` first, then `pdfplumber`, then `pdftotext`
- images use a VLM path first and OCR fallback second
- claim status is decided from normalized database state, not directly from raw model output

Why: document extraction is noisy; decisions should be made from normalized evidence.

### 3. Persist everything needed for inspection

The project stores claims, documents, extracted fields, customer emails, and chat messages in SQLite.

Why: persistence makes the UI fast to reload, makes debugging possible, and provides a stable state for `out/*.json`.

### 4. Keep tools narrow and conditional

The backend uses focused tools:

- extraction tools for PDFs and images
- classification, hashing, revision, and validation tools
- retrieval tools for chat context

Why: narrow tools are easier to test, easier to log, and easier to reason about than one large opaque agent step.

### 5. Use the model for final wording, not for raw claim truth

The current chat path gathers live claim context and tool outputs, then uses a real model to write the final answer.

Why: the model is better used for explanation and customer-safe wording than for silently inventing canonical claim state.

### 6. Surface the workflow visually

The UI intentionally shows:

- separate claims navigation
- source files
- pending customer replies
- recent tool activity
- claim facts and issues

Why: this is an adjuster workflow, not a pure chatbot demo.

## How it is implemented

## Backend

### Core processing flow

The main claim pipeline lives in [backend/agent/orchestrator.py](/Users/suhanpark/Desktop/Projects/take-home-ai-engineer/backend/agent/orchestrator.py).

High-level flow:

1. Read one claim folder
2. Reset persisted rows for that claim
3. Extract text from each file
4. Classify each document
5. Detect duplicates and revised versions
6. Extract candidate fields
7. Validate and reconcile field winners
8. Compute issues and missing required docs
9. Persist the final snapshot

Why this shape: it keeps document handling, extraction, validation, and final status computation in a single inspectable path.

### Data model

The persistence layer is in [backend/db.py](/Users/suhanpark/Desktop/Projects/take-home-ai-engineer/backend/db.py).

Main tables:

- `Claim`
- `Document`
- `CustomerEmail`
- `ExtractedField`
- `ChatMessage`

Why SQLite + SQLModel:

- zero-setup local demo database
- typed models
- easy to inspect manually during debugging

### API

The API is in [backend/main.py](/Users/suhanpark/Desktop/Projects/take-home-ai-engineer/backend/main.py).

Important endpoints:

- `GET /healthz`
- `GET /claims`
- `GET /claims/{claim_id}`
- `POST /claims/{claim_id}/activate`
- `POST /claims/{claim_id}/messages`
- `POST /claims/{claim_id}/incorporate-email`
- `GET /claims/{claim_id}/output`
- `GET /priority`
- `GET /claims/{claim_id}/files`

### Output generation

Structured artifacts are built in [backend/output.py](/Users/suhanpark/Desktop/Projects/take-home-ai-engineer/backend/output.py) and batch-written by [scripts/seed.py](/Users/suhanpark/Desktop/Projects/take-home-ai-engineer/scripts/seed.py).

Generated files:

- `out/CLM-001.json` through `out/CLM-005.json`
- `out/priority.json`

These satisfy the README section 9 structure at the top level:

- `claim_id`
- `status`
- `extracted_fields`
- `documents`
- `issues`
- `next_action`
- `tools_used`

### Chat

The chat stream is in [backend/streaming.py](/Users/suhanpark/Desktop/Projects/take-home-ai-engineer/backend/streaming.py).

Current chat behavior:

- retrieves live claim context and transcript history
- retrieves optional supporting tool results when the question implies them
- calls LiteLLM for the final assistant response
- strips hidden `<think>` output before persisting or displaying it
- logs request ids, tool activity, model choice, and timing

Model selection is in [backend/chat_llm.py](/Users/suhanpark/Desktop/Projects/take-home-ai-engineer/backend/chat_llm.py).

Current default:

- primary: `huggingface/Qwen/Qwen2.5-72B-Instruct`
- no fallback unless explicitly configured

Why no implicit fallback: silent provider switching made debugging and user expectations worse.

## Frontend

The frontend is a Next.js app in `frontend/`.

Main pieces:

- [frontend/app/claims/page.tsx](/Users/suhanpark/Desktop/Projects/take-home-ai-engineer/frontend/app/claims/page.tsx)
- [frontend/app/claims/[id]/page.tsx](/Users/suhanpark/Desktop/Projects/take-home-ai-engineer/frontend/app/claims/%5Bid%5D/page.tsx)
- [frontend/components/ClaimSidebar.tsx](/Users/suhanpark/Desktop/Projects/take-home-ai-engineer/frontend/components/ClaimSidebar.tsx)
- [frontend/components/ChatPane.tsx](/Users/suhanpark/Desktop/Projects/take-home-ai-engineer/frontend/components/ChatPane.tsx)
- [frontend/components/EmailCard.tsx](/Users/suhanpark/Desktop/Projects/take-home-ai-engineer/frontend/components/EmailCard.tsx)
- [frontend/components/ThinkingIndicator.tsx](/Users/suhanpark/Desktop/Projects/take-home-ai-engineer/frontend/components/ThinkingIndicator.tsx)

UI behavior:

- cold start shows a global loading overlay while backend warmup runs
- claims list and chat transcript scroll independently
- source files can be opened from a top-right `Files` button
- pending customer replies can be incorporated directly from the email card
- SSE token streaming updates the assistant bubble incrementally

## Tool design

Key tools and why they exist:

- `backend/tools/pdf_extract.py`
  Why: PDFs need a layered fallback path because quality varies
- `backend/tools/vision.py`
  Why: scanned PNGs need a different perception stack than PDFs
- `backend/tools/classify.py`
  Why: downstream validation depends on knowing what kind of document was uploaded
- `backend/tools/hashing.py`
  Why: duplicate documents should be detected deterministically
- `backend/tools/revision.py`
  Why: revised settlements should not be treated as independent equal sources
- `backend/tools/validators.py`
  Why: VIN/date/money validation should be explicit and testable
- `backend/agent/chat_tools.py`
  Why: chat should retrieve claim facts from a stable API-facing layer rather than parse raw DB rows ad hoc

What I considered but did not finish:

- full Jac/byLLM runtime instead of the current Python-first orchestrator
- stronger provider validation in `scripts/validate_stack.py`
- integration tests for each claim
- auto-loading `.env` instead of requiring environment export in the shell

## Setup

### Prerequisites

- Python 3.11+
- `uv`
- Node.js 20+
- `npm`

Helpful local binaries for better extraction fallback quality:

- `tesseract`
- `pdftotext`

### 1. Install backend dependencies

```bash
cd /Users/suhanpark/Desktop/Projects/take-home-ai-engineer/backend
uv sync --extra dev --extra perception
```

### 2. Install frontend dependencies

```bash
cd /Users/suhanpark/Desktop/Projects/take-home-ai-engineer/frontend
npm install
```

### 3. Configure environment variables

Use [backend/.env.example](/Users/suhanpark/Desktop/Projects/take-home-ai-engineer/backend/.env.example) as the reference file.

Minimum required for model-backed chat:

- `HF_TOKEN`

Optional:

- `GROQ_API_KEY`
- `BYLLM_TEXT_FALLBACK` or `BYLLM_FALLBACK_MODEL` if you intentionally want a fallback provider

Current backend runtime does not auto-load `.env`, so export the variables in your shell before launching:

```bash
cd /Users/suhanpark/Desktop/Projects/take-home-ai-engineer
set -a
source backend/.env
set +a
```

## Run

### Start the backend

From the repo root:

```bash
cd /Users/suhanpark/Desktop/Projects/take-home-ai-engineer
uv run --project backend uvicorn backend.main:app --reload
```

Notes:

- startup triggers backend warmup
- warmup rebuilds the seeded claims and rewrites `out/*.json`
- the first startup can take a while because perception is the expensive part

### Start the frontend

In a second terminal:

```bash
cd /Users/suhanpark/Desktop/Projects/take-home-ai-engineer/frontend
npm run dev
```

Then open:

- [http://localhost:3000](http://localhost:3000)

## Useful commands

Regenerate all outputs:

```bash
cd /Users/suhanpark/Desktop/Projects/take-home-ai-engineer
uv run --project backend python scripts/seed.py
```

Run backend unit tests:

```bash
cd /Users/suhanpark/Desktop/Projects/take-home-ai-engineer
uv run --project backend pytest backend/tests/unit
```

Run frontend typecheck:

```bash
cd /Users/suhanpark/Desktop/Projects/take-home-ai-engineer/frontend
npm run typecheck
```

Watch backend logs:

```bash
tail -f /Users/suhanpark/Desktop/Projects/take-home-ai-engineer/logs/backend.log
```

## What still needs to be fixed or upgraded

- `scripts/validate_stack.py` is still a lightweight sanity check, not the full provider matrix planned in the project docs
- There are no integration tests yet; only unit tests exist
- `ai_usage/` still needs curated logs and a narrative summary
- README section 9 output structure is satisfied, but post-reply artifact verification for `CLM-005` needs to be made explicit
- The backend currently requires manually exporting env vars from `backend/.env`
- The current chat prompt/context can be larger than necessary, which increases latency and rate-limit risk
- The warmup path still does too much work at startup for a production-style experience

## What would be needed to scale this and why

### 1. Move claim processing off startup and into jobs

Right now startup warmup processes all claims. At scale, ingestion should be queued and processed by workers.

Why: startup latency and synchronous rebuilds do not scale with claim volume.

### 2. Use object storage and a real database

Documents should live in object storage and claim state should move from SQLite to Postgres or equivalent.

Why: concurrency, durability, and auditability requirements outgrow SQLite quickly.

### 3. Add explicit provider control, retries, and budgets

Chat and perception should have:

- provider routing rules
- rate-limit aware retries
- token budgets
- request tracing

Why: model costs and rate limits become operational concerns, not just development issues.

### 4. Reduce chat context size

The chat layer should retrieve smaller targeted context slices rather than sending broad claim JSON and transcript history each time.

Why: smaller prompts reduce latency, cost, and rate-limit pressure.

### 5. Add claim-level integration tests and evals

Each seeded claim should have an end-to-end test asserting:

- status
- key winning fields
- issues
- post-reply behavior where applicable

Why: claim processing is a workflow problem, and workflow regressions are not caught well by unit tests alone.

### 6. Add multi-user and audit controls

For a real adjuster product, the system would need:

- authentication
- role-aware actions
- immutable audit logs
- explicit approval steps for state-changing actions

Why: claims handling is operational and compliance-sensitive.

## Summary

This project is strongest where it is deterministic:

- document intake
- extraction fallbacks
- validation
- persistence
- structured outputs

The interactive layer is useful and now model-backed, but the next wave of work is around operational hardening:

- provider validation
- integration coverage
- environment handling
- startup performance
- scale-ready architecture
