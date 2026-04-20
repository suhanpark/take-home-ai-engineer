# PROJECT: AI Claims Processing Agent

> **Purpose of this file.** This is the canonical description of what we're
> building, why, and when we stop. Codex (and any other contributor) should
> read this first to understand project intent before touching code.
> For tech stack and code rules, see AGENTS.md. For execution plans, see
> PLANS.md. For decision log, see CONTINUITY.md. For task board, see Backlog.md.

---

## 1. Context

This is a take-home assignment for **Jaseci Labs** (AI Software Engineer role).

- Source brief: https://github.com/jaseci-labs/take-home-ai-engineer
- Working fork: https://github.com/suhanpark/take-home-ai-engineer
- Evaluator: Yiping Kang (ypkang), byLLM paper co-author.

The submission is evaluated on:
1. How the candidate breaks down a problem into tools vs. agent logic
2. How the system handles messy, inconsistent, incomplete input
3. Code quality, tool boundaries, README quality
4. A follow-up deep-dive conversation about the design

Rubric tiers (from brief): **Baseline / Strong / Exceptional**. Target is
Strong minimum, Exceptional if stretch criteria land.

---

## 2. Problem statement

An insurance claims adjuster receives total-loss vehicle claims as packets
of mixed-quality documents (clean PDFs, scanned images, customer emails).
They need to:

- Extract key fields (VIN, date of loss, insurance payout, loan balance)
- Detect missing documents, duplicates, revisions, and cross-document conflicts
- Decide next action (finalize, request info, escalate)
- Communicate with the customer when info is missing
- Prioritize their caseload

Doing this manually is slow and error-prone. This project builds an AI
agent that assists the adjuster through an interactive interface.

---

## 3. Goals

### Primary goals (define success)

- Pass the Jaseci Labs take-home rubric at **Strong** tier minimum
- Agent correctly classifies status for all 5 seeded claims:

  | Claim ID | Claimant | Expected status |
  |---|---|---|
  | CLM-001 | Mitchell | `complete` |
  | CLM-002 | Kowalski | `incomplete` (missing police report) |
  | CLM-003 | Raghavan | `needs_review` (VIN conflict, settlement revision) |
  | CLM-004 | Thompson | `needs_review` (invalid VIN format, non-numeric payout) |
  | CLM-005 | Vasquez  | `incomplete` initially, `needs_review` after customer reply |

- Agent handles all seeded "messy" cases listed in section 10
- Interactive chat UI allows the adjuster to converse with the agent about
  any claim, with pending customer replies surfaced automatically

### Secondary goals

- Portfolio-grade artifact reusable post-submission
- Demonstrates idiomatic Jaseci / Jac / byLLM usage (rubric bonus)
- Demonstrates OSS model usage end-to-end (rubric bonus, explicitly bolded
  in the brief)

### Non-goals (explicitly not doing)

- Production deployment, auth, multi-user concurrency
- Comprehensive insurance domain modeling (gap coverage math, deductibles)
- Full email-client UI (three-pane inbox)
- Supabase / hosted cloud databases
- Real-time email ingestion from an external inbox provider
- Auto-correction of field values. The agent **flags**, never silently mutates

---

## 4. Scope (PoC / Demo level)

### In scope

- All 9 requirements from the brief's README:
  1. Document intake from a claim folder
  2. Field extraction with confidence + reason when not high
  3. Cross-document consistency validation
  4. Duplicate handling
  5. Complete / incomplete / needs_review decision
  6. Multi-turn processing of customer reply
  7. Conditional, agent-decided tool usage
  8. Prioritization across all 5 claims
  9. Structured per-claim output
- Interactive **Next.js + shadcn** chat UI with claim sidebar and inline
  email card (layout "Z" from design discussion)
- **Jac graph + byLLM typed extractors** as the agent runtime
- **Docling** for PDF perception (native and scanned), **Qwen3-VL** for
  image perception, with a model fallback cascade
- **SQLite + SQLModel** persistence; JSON artifact export per claim
- Per-claim output JSON + prioritization JSON
- Unit tests (validators, dedup) + integration tests (one per claim)
- Curated `ai_usage/` with narrative README and raw logs

### Out of scope (documented in README as "what I'd build next")

- Multi-chat per claim, chat titles, share features
- File upload UX in the app (files are read from `/claims` at startup)
- Authentication, user accounts
- Vector search or RAG over claim history
- LLM-generated prioritization (we use a heuristic, explicitly defensible)
- Fuzzy VIN correction or any other silent field auto-fixing
- Real-world document types beyond what the seeded claims present
- Docling handlers for DOCX, PPTX, HTML (unused in the demo data)
- External lender lookup stub (Vasquez's "contact Bank of America directly"
  request would be a real tool in production)
- Semantic dedup via embeddings (we do exact-hash dedup + revision-marker
  detection; semantic near-dup is a production concern)

---

## 5. Exit criteria (definition of done)

Project is **DONE** when **all** of the following are true:

- [ ] `scripts/validate_stack.py` passes locally (all required providers up)
- [ ] All 5 claims process end-to-end via the UI with no crashes
- [ ] Status classification matches the table in section 3
- [ ] `out/CLM-00X.json` generated for all 5 claims, conforming to the
      documented output schema
- [ ] `out/priority.json` generated with a defensible ordering + reasons
- [ ] All unit tests pass (VIN validator, date parser, money parser,
      hash dedup)
- [ ] All integration tests pass (one per claim, asserting expected status
      and key fields)
- [ ] README covers: approach, architecture, tool rationale, key decisions,
      tradeoffs, what-I'd-do-with-more-time
- [ ] `ai_usage/` contains a curated narrative README plus raw session logs
- [ ] Interactive UI correctly demonstrates:
      - Claim load and auto-generated summary
      - Inline customer email card (for CLM-002, CLM-005)
      - "Incorporate reply" button and equivalent chat command
      - Collapsed thinking indicator showing tool calls in real time
      - Loading quotes overlay on cold start
- [ ] Repository is zippable and self-contained (no external dependencies
      beyond documented env vars)

## 6. Stretch criteria (for "Exceptional" tier)

- [ ] Soft-flag for Mitchell's adjuster note (prior damage mentioned, not
      reflected in settlement's $0 prior damage adjustment)
- [ ] Source-trust weighting applied in reconciliation with explicit
      reasoning in output JSON
- [ ] ISO 3779 VIN check-digit validation (beyond format-only check)
- [ ] Revision / supersession graph edges for Raghavan's two settlements
- [ ] Dated-anchor detection in customer reply for Vasquez ("my daughter's
      birthday" elevates customer date to trust weight 0.8, overrides the
      clerical settlement date)
- [ ] Non-numeric value detection for Thompson's "TBD - pending" payout

---

## 7. Target users

### Product user (in-world persona)
The human claims adjuster. They:

- Handle multiple claims concurrently across a caseload
- Open one claim at a time in the UI
- Expect status and issues immediately on claim open
- Expect the agent to surface pending customer replies without being asked
- Make the final decision on every claim
- Trust the agent to never mutate claim state without explicit approval

### Demo user (evaluator persona)
The evaluator running the submission. They:

- Clone the repo
- Read README and PROJECT.md
- Run `scripts/validate_stack.py` to sanity check the provider chain
- Start backend + frontend locally
- Click through the 5 claims to observe behavior
- Read the curated `ai_usage/` narrative
- Review the generated `out/` JSONs
- Optionally inspect the Jac graph and walker code

Both user types matter. The product user shapes UI decisions. The demo
user shapes documentation quality.

---

## 8. Data context

5 claim folders under `/claims/CLM-00X/`:

- PDFs: native-text (settlement breakdowns, finance agreements). Machine
  readable.
- PNG scans: moderate quality, some with slight rotation, smudges, or
  redactions. Document types include police reports, tow receipts,
  handwritten adjuster notes, and image versions of settlements / finance
  agreements.
- TXT files: customer reply emails. Present in 2 of 5 claims (CLM-002,
  CLM-005).
- Extra files: some claims include extra documents (tow receipts, adjuster
  notes) that are NOT required but must be processed.

---

## 9. Constraints

### Technical

| Layer | Choice |
|---|---|
| Backend language | Python 3.11+ (brief requires Python) |
| Agent runtime | Jac + byLLM (Jaseci bonus) |
| Chat streaming | LiteLLM direct (byLLM is typed-call-strong, chat-weak) |
| Primary LLM (reasoning) | `huggingface/Qwen/Qwen2.5-72B-Instruct` |
| Fallback LLM (reasoning) | none by default; optional env-configured fallback |
| Primary VLM (perception) | `huggingface/Qwen/Qwen3-VL-30B-A3B-Instruct` |
| Fallback VLM | `huggingface/Qwen/Qwen3-VL-4B-Instruct` |
| PDF extraction | Docling (primary), pdfplumber (fallback) |
| Persistence | SQLite via SQLModel (Pydantic-backed) |
| Frontend | Next.js 15 + TypeScript + shadcn/ui + Tailwind |
| Chat transport | Server-Sent Events (SSE) |

### Time

- Hard time cap is set by the candidate. Brief suggests 2-4h; actual build
  plan is ~19-24h given accepted scope. This is a conscious tradeoff
  documented in the README.

### Quality

- Every design decision must be defensible in the evaluator deep-dive
- README quality signals as much as code quality per the rubric
- No silent failures, no silent mutations

---

## 10. Definition of "messy input"

The brief reviewers explicitly seeded the following test cases. The agent
must demonstrate handling of each:

| Case | Claim | Expected agent behavior |
|---|---|---|
| Invalid VIN format | CLM-004 Thompson | Flag as invalid, status `needs_review` |
| Non-numeric payout | CLM-004 Thompson | "TBD - pending" marked non-numeric |
| Smudged / redacted text | CLM-004 Thompson | Narrative preserves [unreadable] markers |
| Cross-document VIN conflict | CLM-003 Raghavan | Flag conflict, propose winner with reasoning |
| Settlement revision / supersession | CLM-003 Raghavan | Detect REVISED stamp, mark original superseded |
| Exact duplicate document | (potential for any claim) | Hash dedup, flag in `duplicates` |
| Missing required document | CLM-002, CLM-005 | Status `incomplete`, identify missing type |
| Customer reply with partial info | CLM-002 Kowalski | Ingest email, detect "doc unavailable but info provided" |
| Customer reply correcting agent | CLM-005 Vasquez | Trust dated anchor ("daughter's birthday"), override clerical date |
| Customer reply approximation | CLM-005 Vasquez | Tag "~$35,000" as approximate, lower confidence |
| Handwritten note with correction | CLM-001 Mitchell | Preserve struck VIN + corrected VIN, prefer corrected |
| Soft inconsistency | CLM-001 Mitchell | Prior damage mention vs. $0 adjustment, flag without blocking |

Evidence of correct handling must appear in `out/CLM-00X.json` under
`issues` or `extracted_fields[].reason`, not just in chat.

---

## 11. High-level decisions already made

These are locked-in architectural decisions. Rationale lives in
CONTINUITY.md. Codex should NOT revisit these without explicit user
direction.

- User persona is the **adjuster**, not the customer (brief is ambiguous)
- UI is **Layout Z**: claim list + chat pane with inline email card
- Email flow is **hybrid auto-surface + inline Incorporate button**
- Prioritization is **heuristic**, not LLM-generated
- Persistence is **SQLite**, not Supabase
- Dedup is **two mechanisms**: content-hash for exact duplicates, revision-
  marker detection for semantic supersession. These are separate outputs.
- Prompts live in **YAML** under `backend/prompts/`, loaded via a simple
  registry. TOON migration deferred.
- Agent does **not** silently auto-correct field values. Only flags.
- Vision and PDF are **separate tool paths** with separate models

---

## 12. References

- Original brief: `README.md` (in this repo, from upstream)
- Jaseci docs: https://docs.jaseci.org/
- byLLM docs: https://byllm.jaseci.org/
- Jac quick guide: https://docs.jaseci.org/quick-guide/
- LiteLLM providers: https://docs.litellm.ai/docs/providers
- Docling: https://github.com/DS4SD/docling
