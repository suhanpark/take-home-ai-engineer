# CONTINUITY.md

> Running log of decisions, progress, and context. Keeps context across long
> development sessions. Read this at session start to understand **why**
> things are the way they are. Then act.
>
> What lives here: decisions with rationale, session summaries, open
> questions, stack validation results, known gotchas.
>
> What does NOT live here: task status (`Backlog.md`), what to build next
> (`PLANS.md`), code style rules (`AGENTS.md`), project goals (`PROJECT.md`).

---

## How to use this file

- Read at session start after `AGENTS.md`
- Append new entries at the bottom of each section. This file is
  **append-only**. Never edit or delete an old entry.
- If a decision is superseded, write a new entry referencing the old one
  (`Supersedes D007`) rather than editing D007
- Keep entries concise. If an entry needs more than 15 lines, it's probably
  two entries.

---

## Entry format

```
### D0XX: <short title>
Date:        YYYY-MM-DD
Decider:     <user | user + claude-planning | codex + user>
Context:     What led to this decision in 1-2 sentences
Decision:    What was decided, concrete
Rationale:   Why, concrete
Alternatives rejected:
  - <option>: <why not>
Implications:
  - <what this affects elsewhere>
```

---

## Decision log

### D001: Scope is lean take-home submission, not portfolio product
- **Date:** 2026-04-19
- **Decider:** user + claude-planning
- **Context:** Initial scoping drifted toward a full product (Supabase, Vercel, multi-chat, email client UI). User reset scope after being challenged on submission risk.
- **Decision:** Build for take-home submission only. Full product features deferred to a separate post-submission effort if desired.
- **Rationale:** The brief's evaluation criteria prioritize agent design and README quality, not frontend polish. Shipping a half-built SaaS reads as poor scoping judgment to Jaseci Labs.
- **Alternatives rejected:**
  - Build both at once: guaranteed to ship late with uneven quality
  - Portfolio-only (skip take-home): defeats the purpose of applying
- **Implications:**
  - No auth, no multi-user, no deploy for this submission
  - UI kept minimal (Layout Z, see D004)
  - "What I'd do with more time" section in README documents the fuller vision

---

### D002: Product user is the claims adjuster, not the customer
- **Date:** 2026-04-19
- **Decider:** user
- **Context:** The original brief is ambiguous. It says "where a user can play the role of the customer and talk to the agent in real time," which implies user=customer. Suhan chose to reframe.
- **Decision:** User is the human claims adjuster. Customer exists only as the sender of `customer_reply.txt`. Adjuster triggers processing, sees claim state, chats with the AI about claims.
- **Rationale:** Adjuster-as-user is the realistic product context and makes the multi-claim + email-reply flow sensible. Reframe must be explicit in README.
- **Alternatives rejected:**
  - User=customer (brief's literal framing): limits to one-claim sessions, no inbox concept
  - Role toggle between both: more work, unclear evaluation benefit
- **Implications:**
  - README explicitly calls out the reframe
  - Claim list sidebar is adjuster's caseload view
  - "Incorporate reply" is an adjuster-facing action, not a customer-facing one

---

### D003: Agent framework is Jac + byLLM (bonus signal), chat streaming via LiteLLM direct
- **Date:** 2026-04-19
- **Decider:** user
- **Context:** The brief offers a bonus for Jaseci/Jac/byLLM. ypkang (evaluator) is a byLLM paper co-author. byLLM is typed-call-strong but streaming-weak.
- **Decision:** Split: structured AI calls (classification, extraction, parsing, composition) go through byLLM typed functions in `.jac`. Chat token streaming uses LiteLLM directly, not byLLM.
- **Rationale:** This captures the bonus (idiomatic byLLM usage for what it's built for) without fighting byLLM's limitations on streaming.
- **Alternatives rejected:**
  - Full Jac/byLLM including chat: byLLM's streaming story is immature; high risk of awkward UX
  - Pure Python (no Jac): skips the bonus, weakens submission
- **Implications:**
  - Prompt rules in AGENTS.md section 3 distinguish the two surfaces
  - Two API keys drive the same config via LiteLLM's model strings

---

### D004: UI layout is "Z" (claim sidebar + chat pane with inline email card)
- **Date:** 2026-04-19
- **Decider:** user + claude-planning
- **Context:** User initially pitched a full email-client three-pane UI. Challenged on scope and data fit (only 2 of 5 claims are "emails").
- **Decision:** Two-pane layout: claim list sidebar, chat pane on the right. When a claim has an unread customer email, it renders as a rich inline card in the chat flow with an "Incorporate reply" button.
- **Rationale:** Honest to the data (3 of 5 claims aren't emails), minimizes frontend time, still communicates "email-first" semantic via the card as a distinctive UI element.
- **Alternatives rejected:**
  - Three-pane email client (Layout X): 2x frontend work, forces email metaphor on non-email claims
  - Claim list + split workspace (Layout Y): middle ground but still more work than needed
  - CLI: less impressive demo given adjuster-user framing
- **Implications:**
  - `EmailCard` is a distinct component with its own ExecPlan milestone
  - Email flow decision (D005) is implicit in this layout

---

### D005: Email flow is hybrid auto-surface + inline Incorporate button
- **Date:** 2026-04-19
- **Decider:** user
- **Context:** Four candidate flows were weighed: auto-surface, ask-on-demand, sidebar badge, manual button.
- **Decision:** Agent proactively surfaces unread customer emails in the initial summary AND provides an inline Incorporate button. User can also type "yes" or "incorporate" in chat to trigger.
- **Rationale:** Surfacing = proactive. Asking permission = human-in-loop. Inline button = discoverable. Maps to README's "process original docs first, then read reply, then re-evaluate" sequence.
- **Alternatives rejected:**
  - Ask-only-when-asked: reviewer may miss the capability entirely
  - Sidebar badge: separates email from chat, breaks "agent handles everything" narrative
  - Button-only: less natural, less proactive
- **Implications:**
  - `IntakeWalker` populates CustomerEmailNode but doesn't auto-process it
  - Initial summary includes email preview when unread
  - CustomerReply walker is explicitly triggered

---

### D006: Persistence is SQLite + SQLModel, not Supabase, not JSON files
- **Date:** 2026-04-19
- **Decider:** claude-mentor + user concurred
- **Context:** User proposed Supabase for quick setup.
- **Decision:** SQLite file, accessed via SQLModel (Pydantic-backed ORM from the FastAPI author).
- **Rationale:** Supabase adds cost (account, keys, network dependency for demo) without benefit at single-user local-only scope. SQLModel is Pydantic with SQL, not a different validation library. Reconciliation queries need SQL; JSON files make this awkward.
- **Alternatives rejected:**
  - Supabase: infra overhead for take-home, worse for reviewer reproduction
  - Pydantic + JSON files: awkward for cross-doc reconciliation queries
  - In-memory only: burns tokens on every restart
  - Raw SQLAlchemy: no Pydantic validation out of the box
- **Implications:**
  - `app.db` is a gitignored file, regenerated via `init_db()`
  - Schema is 5 tables, defined in `backend/db.py`
  - Reset = `rm app.db`

---

### D007: Model cascade: HF Qwen3.5-35B-A3B-FP8 primary, Groq Qwen3-32B fallback
- **Date:** 2026-04-19
- **Decider:** user
- **Context:** Claude-mentor argued for Groq primary (confirmed working + free tier) vs. HF (fresh model, availability uncertain). User chose HF primary for multimodal capability.
- **Decision:** LLM cascade: HF `Qwen/Qwen3.5-35B-A3B-FP8` primary → Groq `qwen/qwen3-32b` fallback. VLM cascade: HF `Qwen/Qwen3-VL-30B-A3B-Instruct` primary → HF `Qwen/Qwen3-VL-4B-Instruct` fallback.
- **Rationale:** User prefers newer Qwen3.5 for its multimodal and reasoning capability. Groq retained as provider-diversity fallback. Dedicated VLM separates perception from reasoning concerns.
- **Alternatives rejected:**
  - Groq primary: loses multimodal unified story, but would be more reliable
  - Qwen3.6 as LLM fallback: same availability risk as primary, loses provider diversity
  - Ollama local fallback: adds dependency overhead
  - Single model (Qwen3.5) doing both text and vision: conflates concerns, less tool-clarity
- **Implications:**
  - `validate_stack.py` must test all 4 model endpoints explicitly
  - If HF Qwen3.5 primary cold-starts slowly, loading-quotes UI covers latency
  - LiteLLM `ModelPool` configuration in a single place

### D020: Chat defaults switched to HF-only primary after unsupported HF text model and noisy Groq fallback
- **Date:** 2026-04-20
- **Decider:** codex
- **Context:** Chat logs showed the backend correctly trying HF first, but `huggingface/Qwen/Qwen3.5-35B-A3B-FP8` was rejected by Hugging Face Inference Providers for the enabled provider set. The automatic Groq fallback then took over and later hit TPM rate limits.
- **Decision:** Change the default chat primary to `huggingface/Qwen/Qwen2.5-72B-Instruct` and disable text fallback by default. A chat fallback now happens only when `BYLLM_TEXT_FALLBACK` or `BYLLM_FALLBACK_MODEL` is explicitly configured.
- **Rationale:** This preserves HF-first behavior, avoids silent provider switching, and makes chat failures explicit instead of unexpectedly moving to Groq.
- **Alternatives rejected:**
  - Keep Qwen3.5 primary with automatic Groq fallback: preserves the current failure mode
  - Keep Groq as implicit fallback and just trim prompt size: still violates the desired provider behavior
- **Implications:**
  - Chat now stays on HF unless fallback is intentionally configured
  - If the new HF primary is unsupported for a given account/provider setup, the model name should be adjusted in `.env` rather than silently switching providers

---

### D008: No silent auto-correction of field values. Flag, never fix.
- **Date:** 2026-04-19
- **Decider:** user + claude-planning
- **Context:** Source-trust + reconciliation could be extended to auto-correct VINs based on majority vote. The temptation to do so is real.
- **Decision:** The agent surfaces conflicts with proposed winner + reasoning. The agent does NOT mutate field values silently. It does NOT commit corrected values to any canonical record without explicit human approval.
- **Rationale:** Insurance claims are legal documents. A silent mutation is a liability vector. In demo terms, an evaluator running CLM-003 should see the VIN conflict called out in the output, not a magically-fixed VIN.
- **Alternatives rejected:**
  - Auto-correct when majority trust > 0.9: slippery slope, harder to explain in deep-dive
  - Confidence-gated auto-correction: same problem plus tuning burden
- **Implications:**
  - ReconcileWalker marks `is_winner` + reasoning, does not replace values
  - Output JSON's `next_action` for conflict cases is `escalate` or `message_customer`, never `finalize`
  - Documented explicitly in README

---

### D009: Prioritization is heuristic, not LLM-generated
- **Date:** 2026-04-19
- **Decider:** user
- **Context:** Brief asks for claim prioritization. LLM-generated reasoning is one option; hand-coded heuristic is another.
- **Decision:** Hand-coded priority score function in `backend/prioritize.py`. Score + reason generated deterministically from claim state.
- **Rationale:** Heuristic is defensible in the deep-dive ("this is my policy, and here's the tradeoff"), deterministic for tests, and faster to compute.
- **Alternatives rejected:**
  - LLM-generated: non-deterministic, harder to test, less defensible ("the AI said so")
  - Mixed (heuristic score + LLM reason text): pretend-deterministic, adds tokens
- **Implications:**
  - `prioritize.py` is pure Python
  - Unit-testable
  - If the reviewer disagrees with the ordering, the tradeoff is explicit in code

---

### D010: Dedup uses two distinct mechanisms, separately reported
- **Date:** 2026-04-19
- **Decider:** user + claude-planning
- **Context:** CLM-003 has two `settlement_breakdown.pdf` files: one PROCESSED, one REVISED. These are NOT duplicates (different content), but they are semantically related (revision supersedes original).
- **Decision:** Two separate mechanisms:
  1. **Content hash dedup** (SHA256) for exact-duplicate files. Reported in output JSON's `duplicates` field.
  2. **Revision marker detection** for semantic supersession. Reported in `superseded` field with explicit basis.
- **Rationale:** Conflating these would bury information. The reviewer should see that the agent detected BOTH kinds of situation.
- **Alternatives rejected:**
  - Semantic dedup via embeddings: overkill at 5-claim scope, unreliable near-threshold
  - Single "duplicates" bucket: hides the revision case
- **Implications:**
  - `Document.content_hash` + `Document.version_status` + `Supersedes` edge
  - Two separate fields in output JSON
  - Two separate tools: `hash_file`, `detect_revision_marker`

---

### D011: Source-trust hierarchy as explicit numeric weights
- **Date:** 2026-04-19
- **Decider:** user + claude-planning
- **Context:** CLM-005 Vasquez challenges the agent: customer corrects the date of loss from 03/28 (settlement) to 03/22 (her memory, anchored to daughter's birthday). Which wins?
- **Decision:** Trust hierarchy with explicit weights:
  - `official_document` = 1.0
  - `customer_email_anchored` = 0.8 (customer memory with a dated anchor)
  - `handwritten_note` = 0.6
  - `customer_email_approximate` = 0.4 ("around $35k")
- **Rationale:** Numeric weights are testable, debuggable, and explainable. The dated-anchor case is specifically elevated because "daughter's birthday" is a strong signal a customer wouldn't misremember.
- **Alternatives rejected:**
  - Boolean trust (trusted / not): can't express "approximate customer value"
  - LLM-judged trust per case: non-deterministic
- **Implications:**
  - `SOURCE_TRUST` dict in `backend/db.py`
  - `parse_customer_reply` extractor must detect `date_has_anchor` and `balance_is_approximate`
  - ReconcileWalker's tie-break uses these weights

---

### D012: Prompts in YAML for LiteLLM, docstrings for byLLM (TOON deferred)
- **Date:** 2026-04-19
- **Decider:** user
- **Context:** User suggested TOON format. TOON is not yet broadly standardized; YAML is universal.
- **Decision:** Prompts for LiteLLM-direct chat/generation calls live in `backend/prompts/*.yaml`, loaded by `prompt_registry.py`. byLLM typed calls use docstrings + type hints (MTP paradigm). TOON migration can be done later by swapping the loader.
- **Rationale:** Separates content from code, versionable, editable by non-devs later. byLLM's docstring-as-prompt is intentional and should not be externalized.
- **Alternatives rejected:**
  - Inline strings: brittle, no versioning
  - TOON: immature ecosystem for take-home
  - Externalize byLLM prompts too: fights the MTP paradigm
- **Implications:**
  - `pyyaml` dependency added
  - Prompt schema enforced: `id`, `version`, `description`, `variables`, `content`
  - AGENTS.md section 3 codifies the rule

---

### D013: Document processing = Docling for PDFs, dedicated VLM for images
- **Date:** 2026-04-19
- **Decider:** user + claude-mentor concurred after pushback
- **Context:** Claude-mentor argued docling was overkill for 5 clean PDFs. User argued robustness beyond current data is a production-readiness signal.
- **Decision:** PDFs → Docling (primary), pdfplumber (fallback). Images → dedicated VLM via LiteLLM. Both output markdown, cached as `Document.raw_text`. Stage 2 structured extraction is text-only (via byLLM typed calls).
- **Rationale:** Two-stage (perception + reasoning) separates concerns, caches expensive perception calls, surfaces tools clearly in output. Docling handles scanned PDFs and complex layouts for robustness.
- **Alternatives rejected:**
  - pdfplumber only: fails on scanned PDFs
  - VLM handles everything including PDFs: no layout preservation for tables
  - Docling for images too: docling's image OCR is weaker than a VLM
- **Implications:**
  - Docling dependency (heavy: ~1GB on first run for models)
  - Two tools: `pdf_extract.py`, `vision.py`
  - `raw_text` column caches stage 1 output

---

### D014: Loading UI uses rotating quotes overlay for cold starts
- **Date:** 2026-04-19
- **Decider:** user
- **Context:** HF Inference Providers cold-starts can be 1-5 minutes on large models. Blank loading screen for that long = bad UX + may look broken.
- **Decision:** `LoadingQuotes` component rotates 8-12 themed quotes on a 3s interval during initial claim processing and any perceptible cold-start. Inline `ThinkingIndicator` covers per-turn latency during chat.
- **Rationale:** Covers latency with engaging copy that also doubles as lightweight marketing for the tools the agent uses ("weighing source trust scores...").
- **Alternatives rejected:**
  - Plain spinner: dull, reads as hung
  - Progress bar: impossible to estimate meaningfully
- **Implications:**
  - Two distinct loading UIs in frontend
  - Quote bank is in the component (not externalized)

---

### D015: Integration tests use real LLM providers; unit tests mock them
- **Date:** 2026-04-19
- **Decider:** user + claude-planning
- **Context:** Need a testing strategy. Mocking everything means tests don't catch LLM-related bugs. Real calls everywhere is expensive and slow.
- **Decision:** Integration tests (one per claim, `test_clm00X.py`) hit real providers. Skipped when `HF_TOKEN` absent. Unit tests mock LiteLLM via monkeypatch.
- **Rationale:** Integration tests also serve as regression protection AND example outputs for the submission. Unit tests stay fast and free.
- **Alternatives rejected:**
  - All-mocked: brittle; won't catch LLM non-determinism, prompt regressions
  - All-real: slow, expensive; makes `pytest -w` unworkable
  - No integration tests: removes the best proof of correctness
- **Implications:**
  - `pytest -m "not integration"` for fast TDD loop
  - `pytest` for pre-submission validation
  - `temperature=0.0` on extractors to reduce flakiness

---

### D016: No CI, solo build, commit to main
- **Date:** 2026-04-19
- **Decider:** user
- **Context:** Take-home scope, no collaborators.
- **Decision:** No GitHub Actions. No PRs. Work on `main`. Short-lived feature branches only for genuinely risky experiments.
- **Rationale:** CI setup is overhead that provides zero value on a solo build. Branches add ceremony without review benefit.
- **Alternatives rejected:**
  - PR-per-feature: creates self-review theater
  - CI running tests on push: would burn Groq/HF tokens needlessly
- **Implications:**
  - Pre-commit habit: `pytest -m "not integration"` before every commit
  - README mentions solo-build simplification if asked

---

### D017: Jaseci/Jac bonus strategy is substantive, not decorative
- **Date:** 2026-04-19
- **Decider:** claude-mentor + user concurred
- **Context:** ypkang (evaluator) wrote byLLM papers. Thin Jac usage will be spotted immediately.
- **Decision:** Model the claim as a graph natively in Jac. Walkers traverse and mutate the graph. byLLM typed extractors are real function boundaries. Use the paradigm for what it's meant for.
- **Rationale:** Half-hearted Jac usage is worse than none at all because it signals "didn't understand the paradigm."
- **Alternatives rejected:**
  - Python-with-byLLM wrapper (no Jac): skips bonus entirely
  - Jac as pure decorative layer around Python: worst of both worlds
- **Implications:**
  - Graph schema is first-class (nodes, edges, typed relations)
  - Walkers have real state and real traversal
  - Python interop is narrow: tools imported in, graph state traversed out

### D018: Bootstrap the pipeline in Python while keeping Jac/byLLM file boundaries in place
- **Date:** 2026-04-19
- **Decider:** codex
- **Context:** The repo started greenfield, with no executable backend or frontend. The planned Jac/byLLM runtime is still gated on jaclang compatibility validation (Q001), but the take-home still needs a working intake/validation/output path immediately.
- **Decision:** Stand up the first runnable pipeline in Python under `backend/agent/orchestrator.py`, while creating the canonical Jac files (`graph.jac`, `extractors.jac`, `walkers.jac`) as placeholders to preserve the intended architecture boundary.
- **Rationale:** This gets the deterministic bedrock, API surface, outputs, and UI scaffold working now without pretending the Jac runtime is already validated. It is a staging move, not a rejection of the Jac plan.
- **Alternatives rejected:**
  - Block on Jac first: too much schedule risk for an empty repo
  - Ignore Jac entirely: conflicts with the chosen bonus strategy in D003/D017
- **Implications:**
  - Current execution path is Python-first
  - Jac files still need real implementation after jaclang validation
  - Backend interfaces should remain compatible with the future walker split

### D019: Local perception falls back to OCR when remote VLM credentials are absent
- **Date:** 2026-04-19
- **Decider:** codex
- **Context:** The seeded claims include multiple PNG-only documents, but local validation happened before `HF_TOKEN` and `GROQ_API_KEY` were configured. The first image runs were wasting time on predictable remote auth failures.
- **Decision:** Keep LiteLLM VLM wiring in `backend/tools/vision.py`, but skip remote image calls when `HF_TOKEN` is missing and fall back immediately to local `tesseract` OCR.
- **Rationale:** This preserves the planned model pathway for configured environments while making local development and regression testing possible without credentials.
- **Alternatives rejected:**
  - Hard-fail without credentials: blocks all local pipeline verification
  - Remove LiteLLM path entirely: diverges from the chosen architecture
- **Implications:**
  - Image extraction remains usable in unconfigured environments
  - OCR quality is lower than the intended VLM path, so some edge cases may still need refinement once credentials are present

---

## Open questions

Append here as questions surface during build. Resolve by closing with a
decision (D-entry) and removing from this list.

### Q001: Jac syntax compatibility with installed jaclang
- **Raised:** 2026-04-19, during scaffold draft
- **Context:** The scaffold's Jac code (walker abilities, filter expressions like `[-->](`?DocumentNode)`) may not match the installed jaclang version exactly. Resolution depends on which version `pip install` pulls in.
- **Blocks:** EP2 M2.1 onward
- **Next step:** During EP0/EP1, confirm jaclang version and adjust scaffold syntax; document final syntax in a new D-entry

### Q002: Whether Qwen3-VL endpoints are warm on HF Inference Providers
- **Raised:** 2026-04-19, during model selection
- **Context:** HF pages for fresh large MoE VLMs sometimes show "not deployed by any provider." Test explicitly in `validate_stack.py`.
- **Blocks:** EP0 M0.5 passing; affects EP1 M1.5
- **Next step:** Run `validate_stack.py` test 4. If fails, document in D-entry and activate fallback.

### Q003: Which coding tool(s) will be used for the build, for ai_usage/ curation
- **Raised:** 2026-04-19
- **Context:** User mentioned Codex. Possible additional tools: Cursor, Claude Code, Copilot. Log capture depends on this.
- **Blocks:** EP7 M7.3 (ai_usage curation)
- **Next step:** Confirm with user before EP7 starts

---

## Session log

Append a short entry per working session. Each entry is 2-5 lines.

### Session S001: 2026-04-19 — Scoping and design
- **Duration:** ~multiple hours of planning chat
- **Participants:** user + Claude (claude.ai)
- **Outcome:** Decisions D001-D017 captured. PROJECT.md, AGENTS.md, PLANS.md, CONTINUITY.md, Backlog.md drafted.
- **Next:** User to run `validate_stack.py` once scaffold is instantiated. EP0 begins.

### Session S002: 2026-04-19 — Initial scaffold and runnable bootstrap
- **Duration:** ~1 working session
- **Participants:** user + Codex + 2 subagents
- **Outcome:** Canonical docs copied into repo root; backend scaffolded with DB schema, deterministic tools, prompt registry, FastAPI routes, output builder, prioritizer, unit tests, and a Python orchestrator; frontend scaffolded under `frontend/`; backend deps plus perception extras installed with `uv`.
- **Next:** Tighten extraction quality on seeded edge cases, wire the Jac runtime for real, and replace the placeholder `validate_stack.py` with the full provider matrix.

---

## Stack validation results

Populated by running `scripts/validate_stack.py`. Record results with date.

### (awaiting first run)

```
[Placeholder. After running validate_stack.py, paste the output here with
the date. Example format:

Date: 2026-04-XX
Results:
  text_primary (HF Qwen3.5-35B-A3B-FP8):     PASS | FAIL (reason)
  text_fallback (Groq Qwen3-32B):             PASS | FAIL
  tools (Groq):                                PASS | FAIL
  vlm_primary (HF Qwen3-VL-30B-A3B-Instruct): PASS | FAIL
  vlm_fallback (HF Qwen3-VL-4B-Instruct):     PASS | FAIL
  docling:                                     PASS | FAIL
  byllm_typed (HF):                            PASS | FAIL
]
```

Date: 2026-04-19
Results:
  env.HF_TOKEN:                                FAIL (not configured)
  env.GROQ_API_KEY:                            FAIL (not configured)
  fastapi import:                              PASS
  sqlmodel import:                             PASS
  yaml import:                                 PASS
  pillow import:                               PASS
Notes:
  - This is only the bootstrap version of `scripts/validate_stack.py`
  - Full provider/model validation from EP0 M0.4 is still outstanding

---

## Known gotchas

Surprises and non-obvious behaviors discovered during build. Append as
they're found; do not delete. Future-Codex will thank you.

### G001: Docling first run downloads ~1GB of models
- **When:** First invocation of `DocumentConverter.convert()`
- **Workaround:** Expected. Document the one-time pause in README. Consider pre-downloading in a setup script if demo recording is planned.

### G002: byLLM with HF Inference Providers can cold-start for 1-5 minutes
- **When:** First LLM call after a period of inactivity
- **Workaround:** `LoadingQuotes` UI covers this. Consider a warmup call on backend startup to reduce first-user-action latency.

### G003: LiteLLM streaming + ModelPool fallback interaction untested
- **When:** Speculative; will encounter during EP3 M3.3/M3.4
- **Workaround:** If fallback fires mid-generation, output may stall or garble. Mitigation: do fallback selection only on the first chunk; once streaming starts, stay on the same provider even if later chunks lag.

### G004: Jac filter syntax `[-->](`?NodeType)` requires current jaclang
- **When:** If installed jaclang is older, this syntax doesn't parse
- **Workaround:** Use `visit [-->];` with type check inside walker ability body instead. Document which syntax the installed version accepts in a D-entry.

### G005: Use `uv run --project backend ...` from repo root
- **When:** Running scripts/tests from the repository root
- **Workaround:** The active Python project file lives under `backend/`, so `uv run --project backend ...` is the most reliable invocation pattern until repo-level packaging is revisited.
