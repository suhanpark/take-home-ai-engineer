# Backlog.md

> Kanban-style task board for this project. Each task maps to a milestone
> in `PLANS.md`. Task details (goal, AC) live in `PLANS.md`, not here.
> This file tracks **status only**.
>
> Moving a task = cut from one section, paste into another. Keep it simple.

---

## How to use

- Read **In Progress** and **Next Up** at session start to know what's active
- When starting a task: cut from **Next Up** → paste into **In Progress**
- When blocked: cut from **In Progress** → paste into **Blocked**, add
  short `— blocked by: <reason>` note on the line
- When a task's dependencies clear in Backlog: cut → paste into **Next Up**
- When done: cut from **In Progress** → paste at TOP of **Done** with date
- Never delete a task. "Abandoned" tasks move to Done with `[ABANDONED]` tag

### CLI queries

- All WIP: `awk '/^## In Progress/,/^## /' Backlog.md | tail -n +2`
- All blocked: `awk '/^## Blocked/,/^## /' Backlog.md | tail -n +2`
- Count done: `awk '/^## Done/,/^## /' Backlog.md | grep -c "^- \*\*T"`
- Next unblocked: `awk '/^## Next Up/,/^## /' Backlog.md | tail -n +2`

---

## In Progress

- **T004** (EP0 M0.4) Author `scripts/validate_stack.py`
- **T006** (EP1 M1.1) SQLModel schema (`backend/db.py`)
- **T007** (EP1 M1.2) Content hashing (`backend/tools/hashing.py`)
- **T008** (EP1 M1.3) Field validators (`backend/tools/validators.py`)
- **T009** (EP1 M1.4) PDF extraction with Docling + pdfplumber fallback (`backend/tools/pdf_extract.py`)
- **T010** (EP1 M1.5) Image extraction via VLM (`backend/tools/vision.py`)
- **T011** (EP1 M1.6) Document classification (`backend/tools/classify.py`)
- **T012** (EP1 M1.7) Revision marker detection (`backend/tools/revision.py`)
- **T023** (EP3 M3.2) Core routes (non-streaming): `/claims`, `/claims/:id`, `/claims/:id/activate`, `/claims/:id/output`, `/priority`
- **T028** (EP4 M4.2) JSON builder (`backend/output.py`)
- **T030** (EP4 M4.4) Priority heuristic (`backend/prioritize.py`)
- **T032** (EP5 M5.1) Next.js scaffold with shadcn/ui setup
- **T033** (EP5 M5.2) API client + SSE consumer (`frontend/lib/{api,sse}.ts`)
- **T034** (EP5 M5.3) Claim list page (`frontend/app/claims/page.tsx`)
- **T035** (EP5 M5.4) Chat page shell with activate trigger (`frontend/app/claims/[id]/page.tsx`)
- **T036** (EP5 M5.5) Core chat components (ClaimSidebar, MessageBubble, ChatPane)

---

## Next Up

- **T002** (EP0 M0.2) Environment setup (`.env` with HF_TOKEN, GROQ_API_KEY) [deps T001]
- **T003** (EP0 M0.3) Install backend + frontend dependencies [deps T001]
- **T005** (EP0 M0.5) Run validate_stack.py, record results in CONTINUITY.md [deps T002, T004]

---

## Blocked

_(none)_

---

## Done

_Most recent at top. Format: `- **T0XX** ... — done YYYY-MM-DD`_

- **T001** (EP0 M0.1) Repository scaffolding — done 2026-04-19

---

## Backlog

All tasks committed but not yet unblocked. Grouped by ExecPlan. When all
dependencies of a task are in Done, promote it to Next Up.

### EP0: Stack Validation

- **T002** (EP0 M0.2) Environment setup (`.env` with HF_TOKEN, GROQ_API_KEY) [deps T001]
- **T003** (EP0 M0.3) Install backend + frontend dependencies [deps T001]
- **T004** (EP0 M0.4) Author `scripts/validate_stack.py` [deps T003]
- **T005** (EP0 M0.5) Run validate_stack.py, record results in CONTINUITY.md [deps T002, T004]

### EP1: Persistence + Python Tools

- **T006** (EP1 M1.1) SQLModel schema (`backend/db.py`) [deps T005]
- **T007** (EP1 M1.2) Content hashing (`backend/tools/hashing.py`) [deps T005]
- **T008** (EP1 M1.3) Field validators (`backend/tools/validators.py`) [deps T005]
- **T009** (EP1 M1.4) PDF extraction with Docling + pdfplumber fallback (`backend/tools/pdf_extract.py`) [deps T005]
- **T010** (EP1 M1.5) Image extraction via VLM (`backend/tools/vision.py`) [deps T005]
- **T011** (EP1 M1.6) Document classification (`backend/tools/classify.py`) [deps T009, T010]
- **T012** (EP1 M1.7) Revision marker detection (`backend/tools/revision.py`) [deps T005]

### EP2: Jac Graph + Walkers

- **T013** (EP2 M2.1) Graph schema (`backend/agent/graph.jac`) [deps T006]
- **T014** (EP2 M2.2) Typed extractors (`backend/agent/extractors.jac`) [deps T013]
- **T015** (EP2 M2.3) IntakeWalker [deps T011, T012, T013]
- **T016** (EP2 M2.4) ExtractWalker [deps T014, T015]
- **T017** (EP2 M2.5) ValidateWalker [deps T008, T016]
- **T018** (EP2 M2.6) ReconcileWalker with source-trust tiebreak [deps T017]
- **T019** (EP2 M2.7) DecideWalker (derives claim status) [deps T018]
- **T020** (EP2 M2.8) CustomerReply walker (`backend/agent/reply.py`) [deps T014, T018, T019]
- **T021** (EP2 M2.9) Orchestrator (Python entry + DB sync, `backend/agent/orchestrator.py`) [deps T015, T016, T017, T018, T019]

### EP3: FastAPI + Streaming

- **T022** (EP3 M3.1) API contract documented [deps T021]
- **T023** (EP3 M3.2) Core routes (non-streaming): `/claims`, `/claims/:id`, `/claims/:id/activate`, `/claims/:id/output`, `/priority` [deps T022]
- **T024** (EP3 M3.3) SSE infrastructure (`backend/streaming.py`) [deps T022]
- **T025** (EP3 M3.4) Chat agent with tool use (`backend/agent/chat_tools.py` + chat loop in streaming.py) [deps T023, T024]
- **T026** (EP3 M3.5) Incorporate-email endpoint [deps T020, T023]

### EP4: Output Artifacts + Prioritization

- **T027** (EP4 M4.1) Per-claim JSON schema documented [deps T021]
- **T028** (EP4 M4.2) JSON builder (`backend/output.py`) [deps T027]
- **T029** (EP4 M4.3) Writer for all 5 claim outputs [deps T028]
- **T030** (EP4 M4.4) Priority heuristic (`backend/prioritize.py`) [deps T021]
- **T031** (EP4 M4.5) Priority JSON writer [deps T030]

### EP5: Frontend UI

- **T032** (EP5 M5.1) Next.js scaffold with shadcn/ui setup [deps T022]
- **T033** (EP5 M5.2) API client + SSE consumer (`frontend/lib/{api,sse}.ts`) [deps T022, T032]
- **T034** (EP5 M5.3) Claim list page (`frontend/app/claims/page.tsx`) [deps T033]
- **T035** (EP5 M5.4) Chat page shell with activate trigger (`frontend/app/claims/[id]/page.tsx`) [deps T034]
- **T036** (EP5 M5.5) Core chat components (ClaimSidebar, MessageBubble, ChatPane) [deps T035]
- **T037** (EP5 M5.6) EmailCard component with Incorporate button [deps T026, T036]
- **T038** (EP5 M5.7) ThinkingIndicator (collapsed pill + expand) [deps T025, T036]
- **T039** (EP5 M5.8) LoadingQuotes component [deps T036]

### EP6: Integration Testing

- **T040** (EP6 M6.1) Fixture setup: copy claims, create expected JSON stubs [deps T021]
- **T041** (EP6 M6.2) Integration tests per claim (5 files in `backend/tests/integration/`) [deps T040]
- **T042** (EP6 M6.3) CLM-005 two-phase test (before + after reply) [deps T026, T041]
- **T043** (EP6 M6.4) Unit test gap fill [deps T041]

### EP7: Documentation + Submission Prep

- **T044** (EP7 M7.1) README (approach, architecture diagram, tool rationale, tradeoffs, what-next, limitations) [deps all EP0-EP6]
- **T045** (EP7 M7.2) Commit out/ JSONs for all 5 claims + out/priority.json [deps T029, T031]
- **T046** (EP7 M7.3) ai_usage/ curation (narrative README + session logs) [deps all EP0-EP6]
- **T047** (EP7 M7.4) Final submission checklist (validate_stack, tests, outputs, ai_usage) [deps T044, T045, T046]

---

## Status tag reference

For inline annotations when helpful (optional, sections are primary signal):

- `[ABANDONED]` — task cut from scope; leave in Done with brief reason
- `[STRETCH]` — task is stretch goal (see PROJECT.md section 6)
- `[DEFER]` — task deferred to post-submission; note the reason

---

## Stretch tasks (not in main sequence)

Pull these into Next Up only if EP0-EP7 complete with time remaining.
Source: PROJECT.md section 6.

- **S001** [STRETCH] Soft-flag Mitchell adjuster note (prior damage vs $0 adjustment)
- **S002** [STRETCH] Explicit source-trust reasoning text in output JSON
- **S003** [STRETCH] ISO 3779 VIN check-digit validation (beyond format check)
- **S004** [STRETCH] Supersedes edges visualized in output JSON
- **S005** [STRETCH] Dated-anchor detection in customer reply (trust elevation)
- **S006** [STRETCH] Non-numeric payout detection for Thompson's "TBD - pending"

_Note: several of these (S003, S005, S006) are specifically required for
Exceptional tier per PROJECT.md section 6. If targeting Exceptional, promote
them into the main sequence before EP7._

---

## Task count snapshot

_Update this line when committing Backlog changes:_

**Total: 47 main + 6 stretch | In Progress: 15 | Next Up: 3 | Blocked: 0 | Done: 1**
