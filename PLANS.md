# PLANS.md

> Source of truth for HOW complex features get built. Status tracking
> belongs in `Backlog.md`, not here. Decisions made during execution belong
> in `CONTINUITY.md`, not here.
>
> Read this file when you need to know: what are the next concrete
> milestones, what is the acceptance criteria for "done", what has to
> happen before I can start X.

---

## ExecPlan format

Each plan has:

- **Goal**: one paragraph stating the outcome
- **Prerequisites**: other ExecPlans that must complete first
- **Milestones**: ordered checkpoints, each with acceptance criteria
- **Risks & mitigations**: known failure modes
- **Out of scope**: explicit exclusions for this plan

Plans have IDs (EP0, EP1, ...) and milestones (M0.1, M0.2, ...). Codex
can reference these in commit messages: `feat(tools): complete M1.3 VIN validator`.

---

## Execution sequence

```
EP0 (Stack Validation)
  │
  ├──► EP1 (Persistence + Python Tools)
  │       │
  │       └──► EP2 (Jac Graph + Walkers)
  │               │
  │               ├──► EP3 (FastAPI + Streaming)
  │               │       │
  │               │       └──► EP5 (Frontend UI)  ── can start after
  │               │                                    API contracts fixed in M3.1
  │               │
  │               └──► EP4 (Output Artifacts + Prioritization)
  │
  └──► EP6 (Integration Testing)  ── starts after EP2 + EP3
         │
         └──► EP7 (Documentation + Submission Prep)
```

Parallelization opportunities:

- EP5 frontend work can begin as soon as EP3 API contracts are defined
  (M3.1), even before backend logic is complete
- EP6 unit tests colocated with EP1 tools can be written alongside each tool
- EP4 output format can be designed alongside EP2 (the JSON schema informs
  what fields the walkers need to populate)

---

## EP0: Stack Validation

**Goal.** Prove that the chosen model cascade and dependency chain actually
work on this machine before writing agent code. This is the single highest-
leverage step in the project because the architecture is load-bearing on
these providers responding correctly.

**Prerequisites.** None.

**Estimated effort.** 30-60 min. If it stretches past 90 min, the cascade
needs redesign.

### Milestones

**M0.1: Repository scaffolding**
- Create directory tree per `AGENTS.md` section 6
- Initialize `backend/pyproject.toml` with dependencies
- Initialize `frontend/package.json` with scaffolding only
- `.gitignore` with `.env`, `app.db`, `out/`, `node_modules/`, `.next/`
- AC: `tree` shows expected structure; git clean.

**M0.2: Environment setup**
- Copy `.env.example` to `.env`
- Populate `HF_TOKEN`, `GROQ_API_KEY`
- AC: `python -c "import os; print(bool(os.getenv('HF_TOKEN')))"` returns True.

**M0.3: Dependencies installed**
- `uv pip install -e ".[dev]"` inside `backend/`
- `npm install` inside `frontend/`
- AC: `pytest --collect-only` finds zero failures; `next --version` works.

**M0.4: `validate_stack.py` authored**
- Tests 6 scenarios:
  1. LiteLLM → HF Qwen3.5-35B-A3B-FP8 plain text
  2. LiteLLM → Groq Qwen3-32B plain text
  3. LiteLLM → Groq Qwen3-32B with tool_call format
  4. LiteLLM → HF Qwen3-VL-30B-A3B-Instruct with image input
  5. LiteLLM → HF Qwen3-VL-4B-Instruct with image input (fallback)
  6. Docling: convert one `.pdf` from `/claims/CLM-001/`
- AC: script exits 0 on full pass, 1 on any failure. Every failure prints
  the exact model string and exception type.

**M0.5: Validation executed, results recorded**
- Run `python scripts/validate_stack.py`
- Record output in `CONTINUITY.md` under "Stack validation results"
- AC: all 6 pass OR documented decision on how to proceed if any fail

### Risks & mitigations

| Risk | Likelihood | Mitigation |
|---|---|---|
| HF Inference Providers doesn't host Qwen3.5-35B-A3B-FP8 warm endpoint | Medium | Fall back to Groq; log decision in CONTINUITY.md |
| Qwen3-VL endpoints not served at all | High | Use fallback VLM, then primary LLM; if still failing, reopen model choice |
| Docling install fails on first try (torch / onnx conflict) | Medium | Pin Python 3.11, retry. If 1h lost, drop to pdfplumber and document. |
| Groq free tier rate-limited mid-session | Low | Each test uses ~10 tokens. Unlikely to hit. |

### Out of scope for EP0

- Any agent logic
- Any database operations
- Any UI work

---

## EP1: Persistence and Python Tools

**Goal.** Build the deterministic foundation: DB schema, pure-Python tools
for classification, hashing, PDF/image extraction, validators, and revision
detection. These are LLM-free (except where a tool wraps an LLM call via
LiteLLM) and unit-testable. This is the "bedrock" that walkers will sit on.

**Prerequisites.** EP0 complete.

**Estimated effort.** 3-4 hours.

### Milestones

**M1.1: SQLModel schema**
- File: `backend/db.py`
- Tables: `Claim`, `Document`, `CustomerEmail`, `ExtractedField`, `ChatMessage`
- Enums: `ClaimStatus`, `DocType`, `VersionStatus`, `FieldName`, `SourceType`, `Confidence`
- Source trust constants: `SOURCE_TRUST` dict
- `init_db()` function, `engine` export
- AC: `python -c "from backend.db import init_db; init_db()"` creates `app.db` with all 5 tables visible in `sqlite3 app.db ".schema"`.

**M1.2: Content hashing**
- File: `backend/tools/hashing.py`
- `hash_file(path: str | Path) -> str`: SHA256 of file bytes
- AC: hashing the same file twice returns the same value; two different files return different values. Unit test in `tests/unit/test_hashing.py`.

**M1.3: Field validators**
- File: `backend/tools/validators.py`
- `validate_vin(vin)` with ISO 3779 check digit
- `parse_date(s)` via dateutil
- `parse_money(s)` handling `TBD`, `pending`, `N/A`, `$`, `,`, parentheses
- AC: unit tests in `tests/unit/test_validators.py` pass. Must include:
  - VIN: all 5 seeded VINs (expect CLM-004 Thompson's to fail format)
  - Money: `"$27,650.00"` → Decimal, `"TBD - pending"` → None with reason
  - Date: `"03/22/2026"`, `"March 22nd"`, `"2026-03-22"` all normalize to same ISO

**M1.4: PDF extraction**
- File: `backend/tools/pdf_extract.py`
- Primary: docling with OCR enabled, table structure preserved
- Fallback: pdfplumber if docling raises or returns <100 chars
- Returns markdown string
- AC: extracting `claims/CLM-001/settlement_breakdown.pdf` returns text containing "Marcus Thompson" and "5YJ3E1EA7K" or equivalent. First-run may trigger docling model download; document the pause in CONTINUITY.md.

**M1.5: Image extraction**
- File: `backend/tools/vision.py`
- Uses LiteLLM with `BYLLM_VLM_MODEL` primary, `BYLLM_VLM_FALLBACK` on failure
- Transcription prompt preserves structure, handles strikethroughs explicitly
- AC: extracting `claims/CLM-001/police_report.png` returns text containing "YPSILANTI" and a VIN string. Extracting `claims/CLM-001/adjuster_note.png` preserves both struck and corrected VIN text.

**M1.6: Document classification**
- File: `backend/tools/classify.py`
- Stage 1: filename heuristic (`police_report.png` → `police_report`)
- Stage 2: if filename ambiguous or `unknown`, run a byLLM typed classifier
  on the first 500 chars of raw text
- Returns `DocType` enum
- AC: classifies all 4 file types across the 5 claim folders correctly. Unit test pins expected outputs per filename.

**M1.7: Revision marker detection**
- File: `backend/tools/revision.py`
- `detect_revision_marker(raw_text) -> dict` with keys `is_revised`,
  `supersedes_phrase`, `stamp_text`
- Regex + keyword search for "REVISED", "supersedes", "PROCESSED" stamps
- AC: positive case on CLM-003 revised settlement; negative case on CLM-001 settlement. Unit test pins both.

### Risks & mitigations

| Risk | Likelihood | Mitigation |
|---|---|---|
| Docling downloads large models on first run | Certain | Document expected pause in README; allow 5-10 min one-time setup |
| VLM first call slow due to HF cold start | High | Show loading quotes UI (handled in EP5); for tools this is just patience |
| Qwen3-VL hallucinates VINs on noisy scans | Medium | Vision tool only transcribes, not extracts fields. Field extraction is EP2 where we can apply validators. |

### Out of scope for EP1

- Any graph / walker / agent logic
- Byllm typed extractors (those live in EP2)
- FastAPI routes
- DB sync from walkers (done in EP2 orchestrator)

---

## EP2: Jac Graph and Walkers

**Goal.** Build the claim processing graph and the walkers that populate
and reason over it. End state: running the pipeline on one claim produces
a fully populated graph with extracted fields, conflicts, and a derived
status, all persisted to SQLite.

**Prerequisites.** EP1 complete.

**Estimated effort.** 4-5 hours.

### Milestones

**M2.1: Graph schema**
- File: `backend/agent/graph.jac`
- Nodes: `ClaimNode`, `DocumentNode`, `FieldNode`, `CustomerEmailNode`
- Edges: `HasDocument`, `HasEmail`, `Extracted`, `AssertedBy`, `ConflictsWith`, `Supersedes`
- AC: `jac run` on a minimal test file can instantiate a ClaimNode and attach a DocumentNode.

**M2.2: Typed extractors**
- File: `backend/agent/extractors.jac`
- `obj` definitions for each doc type's extracted schema
- `def extract_xxx(raw_text: str) -> ExtractedXxx by llm()` for each doc type
- Separate extractor for `parse_customer_reply(body) -> ExtractedCustomerReply`
- AC: calling `extract_police_report` on raw text from CLM-001 returns an
  object with `vin`, `date_of_loss`, `officer_name` populated.

**M2.3: IntakeWalker**
- File: `backend/agent/walkers.jac` (add walker)
- Iterates claim folder, classifies each file, hashes, creates DocumentNode
  or CustomerEmailNode, skips exact-hash duplicates
- Calls `detect_revision_marker` on settlements and finance agreements;
  marks `version_status`
- After all files: runs `mark_supersessions` linkage
- AC: on CLM-003, produces 2 DocumentNodes of type `settlement_breakdown`,
  one with `version_status="revised"` and one `"superseded"`, connected by
  a `Supersedes` edge.

**M2.4: ExtractWalker**
- File: `backend/agent/walkers.jac`
- Visits each DocumentNode, routes by `doc_type` to the matching extractor
- For each extracted field, creates a FieldNode attached via `Extracted` edge
- Sets `source_type` based on document origin (always `official_document`
  for documents; customer email handling is in M2.7)
- AC: on CLM-003, ExtractWalker creates `FieldNode` entries for VIN from
  police_report, finance_agreement, and both settlements (note conflict
  will be detected in M2.5).

**M2.5: ValidateWalker**
- File: `backend/agent/walkers.jac`
- Visits each FieldNode, calls appropriate validator based on field name
- Writes `validation_ok` and `reason` on the FieldNode
- AC: on CLM-004, Thompson's VIN FieldNodes marked `validation_ok=False`
  with reason "length 10, expected 17".

**M2.6: ReconcileWalker**
- File: `backend/agent/walkers.jac`
- Groups FieldNodes by `name` within a claim
- For conflicting values, applies source-trust tiebreak:
  - Majority among trust >= 0.8 wins
  - Ties broken by sum of trust weights
- Marks winning FieldNode `is_winner=True`
- Creates `ConflictsWith` edges between disagreeing FieldNodes
- Attaches reasoning text to the winner
- AC: on CLM-003, `2T1BURHE5JC034127` marked winner over
  `2T1BURHE5JC034182` with reasoning "2 of 3 sources agree (police +
  settlement); finance_agreement differs at positions 15-17."

**M2.7: DecideWalker**
- File: `backend/agent/walkers.jac`
- Checks: required docs present, all winning fields valid, no unresolved
  conflicts
- Writes `ClaimNode.status`
- AC: statuses match PROJECT.md section 3 table for all 5 claims.

**M2.8: CustomerReply walker**
- File: `backend/agent/walkers.jac` + wrapper in `backend/agent/reply.py`
- Visits unprocessed CustomerEmailNode, calls `parse_customer_reply`
  extractor
- Creates new FieldNodes with source_type `customer_email_anchored` or
  `customer_email_approximate` based on the extractor's flags
- Triggers ReconcileWalker and DecideWalker re-runs
- Sets CustomerEmail's `processed_at`
- AC: on CLM-005, after reply ingestion, date_of_loss winner changes from
  settlement's 03/28 to customer's 03/22 (higher trust due to dated anchor).

**M2.9: Orchestrator**
- File: `backend/agent/orchestrator.py`
- Python entry that imports the Jac module, spawns ClaimNode, runs walkers
  in sequence, persists graph to SQLModel at defined sync points
- Handles exception per walker (fail one, continue others, record issue)
- AC: `process_claim("CLM-001")` completes end-to-end and `app.db` contains
  the expected rows.

### Risks & mitigations

| Risk | Likelihood | Mitigation |
|---|---|---|
| Jac syntax in docs is ahead of installed jaclang | Medium | Pin jaclang version; consult installed docs with `jac --help`; fall back to simpler constructs |
| byLLM typed calls return malformed JSON from HF | Medium | byLLM has one retry; if persistent, temporarily switch BYLLM_PRIMARY_MODEL to Groq for that test claim |
| Source-trust logic tie-breaking is ambiguous | Low | Document the rule in code + README; if reviewer asks, be able to articulate |
| Customer reply overrides settlement even when settlement is more likely correct | Medium | Document the design choice: dated anchors only elevate trust; approximate customer statements stay at 0.4 |

### Out of scope for EP2

- HTTP API
- Streaming
- JSON output artifact generation (EP4)
- Frontend

---

## EP3: FastAPI + Streaming

**Goal.** Expose the agent via HTTP so the frontend can drive it. Add SSE
streaming for chat responses with tool_call events interleaved. Build the
chat agent walker that uses LiteLLM with tool-use to answer adjuster
questions grounded in graph state.

**Prerequisites.** EP2 complete.

**Estimated effort.** 3-4 hours.

### Milestones

**M3.1: API contract defined**
- Write the OpenAPI-style spec as a comment block at the top of
  `backend/main.py`, OR in `docs/api.md`
- Routes:
  - `GET /claims` → list
  - `GET /claims/:id` → state snapshot
  - `POST /claims/:id/activate` → idempotent pipeline trigger
  - `POST /claims/:id/messages` → SSE chat stream
  - `POST /claims/:id/incorporate-email` → run reply walker
  - `GET /claims/:id/output` → per-claim JSON
  - `GET /priority` → prioritization JSON
- AC: contract committed before any frontend work so EP5 can start.

**M3.2: Core routes (no streaming yet)**
- File: `backend/main.py`
- Implement all routes except `/messages`
- `activate` runs pipeline as BackgroundTask, returns immediately
- `GET /claims/:id` returns full state including extracted fields,
  issues, unread emails
- AC: curl each endpoint, verify JSON shape matches contract. CLM-001
  activation produces expected DB state.

**M3.3: SSE chat infrastructure**
- File: `backend/streaming.py`
- SSE event emitter that supports: `tool_call` (start), `tool_call` (end),
  `token`, `done`
- `chat_stream(claim_id, user_content)` async generator
- AC: a hardcoded fake stream returns correct event sequence to `curl -N`.

**M3.4: Chat agent with tool use**
- File: `backend/agent/chat_tools.py`
- Curated tool subset exposed to the chat agent:
  - `list_claim_documents(claim_id)`
  - `get_field_values(claim_id, field_name)`
  - `reconcile_field(claim_id, field_name)`
  - `check_required_docs(claim_id)`
  - `get_pending_customer_email(claim_id)`
  - `compose_customer_followup(claim_id)`
  - `incorporate_customer_reply(claim_id)`
- Chat loop in `streaming.py` uses LiteLLM function-calling with these tools
- Each tool call emits start + end SSE events; tokens stream between calls
- Chat messages persisted to `ChatMessage` with tool_calls JSON populated
- AC: asking "what's the VIN conflict on CLM-003?" triggers `get_field_values`
  and `reconcile_field`, produces a grounded answer.

**M3.5: Incorporate-email endpoint**
- File: `backend/main.py` + `backend/agent/reply.py`
- Invokes CustomerReply walker, persists state, returns updated claim
- AC: POST to `/claims/CLM-005/incorporate-email` changes the claim's
  date_of_loss winner; `processed_at` set on the email.

### Risks & mitigations

| Risk | Likelihood | Mitigation |
|---|---|---|
| LiteLLM SSE adapter buffers tokens (defeats streaming) | Medium | Use `stream=True` and manually pass through chunks. Test with `curl -N`. |
| Tool schema generation from Python signatures imperfect | Low | Hand-write tool schemas in `chat_tools.py` if auto-gen unreliable |
| Tools accidentally expose sensitive operations (file delete, DB truncate) | Low | The curation list is explicit; never expose raw session objects |

### Out of scope for EP3

- Frontend rendering of streams (EP5)
- JSON artifact generation (EP4)

---

## EP4: Output Artifacts and Prioritization

**Goal.** Produce the submission deliverables: per-claim structured JSON
and cross-claim priority ordering. These are what the reviewer reads
offline before even running the demo.

**Prerequisites.** EP2 complete.

**Estimated effort.** 2 hours.

### Milestones

**M4.1: Per-claim JSON schema**
- Document the output schema in `backend/output.py` as a docstring or
  Pydantic model
- Fields: `claim_id`, `status`, `extracted_fields` (with sources and
  winner_reasoning), `documents` (identified, missing, duplicates,
  superseded), `issues`, `next_action`, `tools_used`
- AC: schema matches the enhanced format from the scoping conversation
  (supersession, source-trust reasoning, severity levels).

**M4.2: JSON builder**
- File: `backend/output.py`
- `build_claim_output(claim_id) -> dict` reads from SQLite, returns dict
- AC: `json.dump` of output for CLM-003 includes the superseded settlement,
  the VIN conflict with reasoning, and status `needs_review`.

**M4.3: Writer**
- `write_all_outputs() -> None` writes `out/CLM-00X.json` for all claims
- AC: `ls out/` shows 5 files after pipeline runs on all claims.

**M4.4: Priority heuristic**
- File: `backend/prioritize.py`
- Score function as designed in the scoping conversation
- AC: ordering matches the expected order for the 5 seeded claims; output
  includes reason per claim.

**M4.5: Priority JSON writer**
- `compute_priority() -> dict` writes `out/priority.json`
- AC: `out/priority.json` is valid JSON matching the README example format.

### Risks & mitigations

- Low risk plan. Primary failure mode is schema drift between outputs and
  what the reviewer expects. Mitigation: use the README example as the
  starting template.

### Out of scope for EP4

- UI rendering of outputs
- Output regeneration on every mutation (regen on-demand only)

---

## EP5: Frontend UI

**Goal.** Deliver Layout Z: claim sidebar + chat pane with inline email card,
collapsed thinking indicator, loading quotes on cold start. Not polish,
not feature-complete product. Demo-grade.

**Prerequisites.** EP3 milestone M3.1 (API contract) complete. Can start
before EP3 is fully done if the contract is frozen.

**Estimated effort.** 4-5 hours.

### Milestones

**M5.1: Next.js scaffold**
- `npx create-next-app@latest frontend --typescript --tailwind --app --no-src-dir`
- Install shadcn/ui: `npx shadcn@latest init`
- Install components: button, card, badge, collapsible, dialog, input,
  scroll-area, skeleton
- AC: `npm run dev` starts, default page loads at localhost:3000.

**M5.2: API client**
- File: `frontend/lib/api.ts`
- Typed wrappers for all EP3 routes
- File: `frontend/lib/sse.ts`
- SSE consumer for chat stream, dispatches events to a callback per type
- AC: unit test via mock server or manual curl-in-parallel test.

**M5.3: Claim list page**
- File: `frontend/app/claims/page.tsx`
- Server component, fetches `/claims`, renders list with status badges
  and unread-email indicators
- AC: page shows 5 claims with correct status after backend is running.

**M5.4: Chat page shell**
- File: `frontend/app/claims/[id]/page.tsx`
- Client component, auto-triggers `activate` on mount
- Shows loading quotes overlay during initial processing
- AC: opening CLM-001 shows loading, then transitions to chat view.

**M5.5: Core chat components**
- `ClaimSidebar`, `MessageBubble`, `ChatPane` with input box
- Composed into the claim detail page
- AC: messages render with correct styling; user message send roundtrips
  to a stubbed backend response.

**M5.6: Email card component**
- File: `frontend/components/EmailCard.tsx`
- Renders inline in chat flow when claim has an unread email
- Collapsible body, prominent "Incorporate reply" button
- Clicking calls `/incorporate-email` and triggers refresh
- AC: CLM-005 shows the card; clicking button updates the claim state
  visually.

**M5.7: Thinking indicator**
- File: `frontend/components/ThinkingIndicator.tsx`
- Collapsed: "3 tools used" pill
- Expanded: list of tool calls with duration
- Consumes SSE events during streaming; on `done`, becomes static
- AC: during a real chat turn, indicator animates, lists tools called,
  collapses correctly after response.

**M5.8: Loading quotes**
- File: `frontend/components/LoadingQuotes.tsx`
- Rotates 8-12 quotes on a 3s interval
- Used during `activate` pipeline run and any HF cold start
- AC: visible during CLM-001 first activation.

### Risks & mitigations

| Risk | Likelihood | Mitigation |
|---|---|---|
| SSE doesn't work across dev server + CORS | Medium | Use Next.js rewrites to proxy `/api` to FastAPI; avoid CORS entirely |
| shadcn component versions drift from project needs | Low | Pin versions at install time |
| First-paint awkward during long activate | Medium | Loading quotes component handles this specifically |

### Out of scope for EP5

- File upload UX
- Drag-and-drop
- Multi-chat per claim
- File thumbnails, share modal
- Authentication

---

## EP6: Integration Testing

**Goal.** Prove the pipeline produces expected outcomes on all 5 claims.
These tests double as the "example output" deliverable and as regression
protection during refactors.

**Prerequisites.** EP2 + EP3 substantially complete (can start incrementally).

**Estimated effort.** 2 hours.

### Milestones

**M6.1: Fixture setup**
- Copy `/claims/` into `backend/tests/fixtures/claims/`
- Create `backend/tests/fixtures/expected/CLM-00X.json` with minimal
  assertions (status, VIN winner, missing docs)
- AC: fixtures committed; tests can import fixture paths.

**M6.2: One integration test per claim**
- Files: `backend/tests/integration/test_clm00X.py` (5 files)
- Each test:
  - Fresh SQLite DB
  - Copies fixture `/claims/` subdir
  - Runs pipeline
  - Asserts expected status
  - Asserts expected VIN winner
  - Asserts required docs presence/absence
  - Asserts expected issues list
- Skip marker: `@pytest.mark.skipif(not os.getenv("HF_TOKEN"))`
- AC: all 5 pass locally.

**M6.3: CLM-005 two-phase test**
- Separate assertions: before reply incorporated vs. after
- Tests the multi-turn requirement explicitly
- AC: status changes from `incomplete` to `needs_review` after reply;
  `date_of_loss` winner flips from 03/28 to 03/22.

**M6.4: Unit test gap fill**
- Review all tools in `backend/tools/` for unit test coverage
- Add tests for any branch not exercised by integration tests
- AC: `pytest -m "not integration"` passes with no skips.

### Risks & mitigations

| Risk | Likelihood | Mitigation |
|---|---|---|
| LLM non-determinism causes flakiness | Medium | Use `temperature=0.0` for extractors; pin model strings |
| Tests burn tokens on every CI run | N/A | No CI in this project; integration tests run locally on demand |

### Out of scope for EP6

- E2E tests through the HTTP layer (manual curl or Postman is fine)
- Frontend testing (no Vitest/Playwright setup)
- Performance benchmarks

---

## EP7: Documentation and Submission Prep

**Goal.** Write the README that signals engineering maturity, curate
`ai_usage/` as a narrative rather than a dump, and verify everything
needed for submission is present.

**Prerequisites.** EP6 complete. All 5 claims process correctly. Outputs
generated. UI works.

**Estimated effort.** 2 hours.

### Milestones

**M7.1: README**
- Sections:
  1. What this is + how to run
  2. Approach and architecture (with diagram)
  3. Tool design rationale
  4. Key decisions and tradeoffs (source trust, heuristic priority, etc.)
  5. Handling messy cases (table mapping the seeded cases to implementation)
  6. What I'd do with more time
  7. Known limitations
- AC: a reviewer who's never seen this repo can `git clone`, read README,
  and be running in 10 minutes.

**M7.2: Demo output snapshots**
- Commit `out/CLM-00X.json` for at least 2 claims (ideally all 5)
- Commit `out/priority.json`
- Include in README under "Example output"
- AC: JSONs are valid, match schema, and show the interesting cases
  (CLM-003 supersession, CLM-005 post-reply state).

**M7.3: ai_usage curation**
- `ai_usage/README.md` as narrative index
- `ai_usage/01_scoping_and_design/` with exported Claude chat
- `ai_usage/02_build_sessions/` with edited Codex session logs
- `ai_usage/03_key_decisions.md` with bullet pointers to specific decision
  moments
- AC: curated folder is <300 KB total; README narrative reads coherently.

**M7.4: Submission checklist**
- Run `scripts/validate_stack.py` one last time
- Verify `out/` is populated
- Verify all tests pass
- Zip the repo (or push to final GitHub)
- Record a screen capture walking through CLM-005 end-to-end (optional but
  valuable)
- AC: checklist in this plan's M7.4 fully checked off.

### Risks & mitigations

| Risk | Likelihood | Mitigation |
|---|---|---|
| ai_usage/ grows too large or contains noise | High | Curate aggressively. Prune debugging loops, syntax questions. Keep architectural back-and-forth. |
| README becomes a brain dump | Medium | Enforce the outline in M7.1. Cut sections that don't help the reviewer run or evaluate. |
| Last-minute scope cut breaks integration tests | Low | Never cut scope in EP7. Cuts happen earlier. |

### Out of scope for EP7

- Post-submission portfolio v2 planning (separate document if desired)
- Live deployment (not submission)

---

## Cross-cutting notes

### When a milestone fails

1. Document the failure in `CONTINUITY.md` with the exact error
2. Check the ExecPlan's Risks table for a pre-planned mitigation
3. If no mitigation fits, stop and discuss with the user
4. Do NOT silently work around the issue

### When a milestone needs re-scoping

1. Propose the rescope in chat with justification
2. Update this file in the same commit as the code change
3. Log the rescope in `CONTINUITY.md`

### When multiple plans could progress in parallel

Prefer completing EP0 → EP1 → EP2 serially. After EP2, EP3 + EP4 can
interleave. EP5 can start after M3.1. EP6 is incremental throughout from
M1.3 onward.
