# AGENTS.md

> Read this file at the start of every session. It defines standards,
> tech stack, and behavioral rules for any agent working on this project
> (including Codex).
>
> Project intent: `PROJECT.md`. Execution plan: `PLANS.md`.
> Decision log: `CONTINUITY.md`. Task board: `Backlog.md`.

---

## 0. Session startup checklist

Before the first code change in any session, the agent MUST:

1. Read `PROJECT.md` (goals, scope, locked decisions)
2. Read `CONTINUITY.md` (recent decisions, open questions)
3. Read `PLANS.md` (current ExecPlan)
4. Scan `Backlog.md` (active tasks)
5. Confirm understanding of the current task **in chat** before editing

Skipping this step causes thrash. Do not skip.

---

## 1. Agent behavioral rules

### Be a critical collaborator, not a yes-agent

- Push back on bad ideas with specific reasoning, not deference
- When the user is factually wrong, say so with evidence
- If a request contradicts a locked-in decision in `PROJECT.md` section 11,
  surface the conflict before complying
- Match the user's communication style: direct, no em-dashes, no filler
  intros like "Here is" or "Sure"

### Scope discipline

- Do NOT expand scope without explicit user confirmation
- If a task needs a new file, library, or architectural piece not listed
  in `PROJECT.md` or `PLANS.md`, stop and ask
- Flag any task likely to exceed its estimate by 50% or more
- Track scope changes in `CONTINUITY.md`

### Safety rails (non-negotiable)

- Do NOT silently auto-correct field values. Flag, never fix.
- Do NOT install new dependencies without surfacing the addition in chat
  AND updating `pyproject.toml` / `package.json` in the same commit
- Do NOT commit `.env`, `app.db`, `out/`, `node_modules`, or `ai_usage/raw/`
- Do NOT modify `/claims/**` (read-only source data)
- Do NOT invent test data, fixtures, or example outputs. Generate from
  the real pipeline or ask.

### Communication

- Show diffs for non-trivial changes
- Atomic commits, one logical change each
- When blocked, state the specific blocker and options considered
- Do not narrate internal process ("Now I will..."). Act, then report.

---

## 2. Tech stack (canonical)

### Runtime

- **Python**: 3.11 minimum, 3.12 preferred
- **Node**: 20 LTS minimum
- **Package managers**: `uv` for Python (fallback `pip`). `npm` for Node.

### Backend core

| Component | Library | Version floor | Purpose |
|---|---|---|---|
| Web framework | `fastapi` | 0.115 | REST + SSE |
| SSE | `sse-starlette` | 2.1 | Server-sent events |
| ORM | `sqlmodel` | 0.0.22 | Pydantic + SQLAlchemy |
| DB | SQLite | stdlib | Persistence |
| Agent runtime | `jaclang` | latest | Jac execution |
| AI framework | `byllm` | latest | Typed LLM calls |
| LLM routing | `litellm` | 1.50 | Provider abstraction |
| PDF primary | `docling` | 2.0 | Layout-aware extraction |
| PDF fallback | `pdfplumber` | 0.11 | Only used if docling fails |
| Images | `pillow` | 10.4 | Raw image IO |
| Dates | `python-dateutil` | 2.9 | Flexible date parsing |
| YAML | `pyyaml` | 6.0 | Prompt registry |

### Frontend core

| Component | Library | Version | Purpose |
|---|---|---|---|
| Framework | Next.js | 15.x (App Router) | UI |
| Language | TypeScript | 5.x, `strict: true` | Type safety |
| Styling | Tailwind CSS | 3.x | Utilities |
| Components | shadcn/ui | latest | Primitives |
| Icons | lucide-react | 0.400+ | Icon set |
| Runtime | React | 19.x | UI |

### Models

See `PROJECT.md` section 9 for the cascade. Do NOT change models without
updating `PROJECT.md` and logging in `CONTINUITY.md` in the same commit.

### Forbidden libraries

Explicit exclusions (don't add without user approval):

- **Supabase client**: we use SQLite, decided
- **Ollama Python SDK**: all models route through HF/Groq via LiteLLM
- **LangChain / LlamaIndex**: we use Jac + byLLM
- **Vector DBs (pgvector, pinecone, qdrant, etc.)**: no RAG in this build
- **Other ORMs (raw SQLAlchemy, Django ORM, Tortoise)**: SQLModel only
- **Python UI (Streamlit, Gradio)**: Next.js only for this submission
- **MUI / Chakra / Ant Design**: shadcn only
- **Heavy state libs (Redux, MobX)**: React hooks + light Zustand if needed

---

## 3. Architectural rules (project-specific)

### Tool vs. agent boundary

- **Tools** are deterministic, unit-testable operations:
  - Pure-Python tools live in `backend/tools/*.py`
  - Typed LLM extractors live as `by llm()` functions in `backend/agent/extractors.jac`
- **Agent logic** (decisions, traversal, orchestration) lives in walkers
  in `backend/agent/walkers.jac`
- Tools do not know about the graph
- Walkers do not touch files, databases, or provider APIs directly. They
  call tools or `orchestrator.py` helpers.

### Data flow

- `/claims/**` is read-only. Never write there.
- `app.db` is the only mutable persistent store at runtime
- `out/**` is write-only from the app; regenerated each pipeline run
- Graph nodes in memory are authoritative during a walker run. Persisted to
  SQLModel at defined sync points in `orchestrator.py`, not ad-hoc.

### Persistence rules

- Every `ExtractedField` row records source (`document_id` XOR `email_id`)
  and `source_trust`. No orphan fields.
- Conflicts are modeled as rows (field name + claim, multiple values with
  `is_winner`), not as JSON blobs of free text
- `Claim.status` is derived by `DecideWalker` and written once per run
- Content hashes are the dedup primary signal. Revision markers are a
  separate signal persisted in `Document.version_status`. Do not conflate.

### Prompt rules

- Every prompt used in **LiteLLM-direct chat or generation calls** MUST live
  in `backend/prompts/*.yaml`
- YAML prompt schema: `id`, `version`, `description`, `variables`, `content`
- Access via `prompt_registry.get(id, **vars)`. No inline prompt strings.
- **Exception**: byLLM typed calls (`def foo() by llm()`) use docstrings +
  type hints as the prompt. This is the MTP paradigm, intentional. Do not
  externalize byLLM prompts to YAML.

### Tool-use rules (chat agent)

- Chat agent uses LiteLLM with OpenAI function-calling format
- The tool surface exposed to chat is a **curated subset** defined in
  `backend/agent/chat_tools.py`. Never expose raw filesystem, raw DB session,
  or provider APIs.
- Every tool call result is persisted in `ChatMessage.tool_calls` JSON
  column for audit and replay

### Error handling rules

- Provider failures: LiteLLM `ModelPool` handles primary → fallback.
  Log which provider served each call.
- Tool failures during a walker run: caught at walker level, surfaced as
  an `issue` in the output JSON. Walker does not crash.
- LLM returns malformed structured output: byLLM retries once, then fails
  loud. No silent empty returns.
- Network timeouts: treat as failure, advance to next fallback.

---

## 4. Code style

### Python

- **Format**: `ruff format`, default config
- **Lint**: `ruff check` with `select = ["E", "F", "I", "N", "B", "UP"]`
- **Types**: required on all public function signatures. Use
  `from __future__ import annotations` at file top.
- **Docstrings**: one-liner required on public functions. Google style for
  multi-line.
- **Line length**: 88 (ruff default)
- **Errors**: raise specific exceptions. Never `except:` or bare `Exception`
  unless re-raising.
- **Logging**: use `logging` module with lazy formatting:
  `log.info("processed %s", claim_id)`, not f-strings.
- **Data models**: prefer SQLModel/Pydantic over plain `@dataclass` when
  serialization matters.

### TypeScript

- **Format**: Prettier default
- **Lint**: `eslint` with `next/core-web-vitals`
- **tsconfig**: `"strict": true`, `"noUncheckedIndexedAccess": true`
- **Imports**: absolute from `@/` root
- **Components**: function components only
- **State**: React hooks by default. Zustand only if hooks become unwieldy.
- **API calls**: typed wrappers in `lib/api.ts`. No inline `fetch` in
  components.
- **Null handling**: never `!`. Use optional chaining or explicit checks.

### Jac

- **Nodes**: PascalCase, `Node` suffix: `ClaimNode`, `DocumentNode`
- **Edges**: PascalCase, verb form: `HasDocument`, `Supersedes`
- **Walkers**: PascalCase, `Walker` suffix: `IntakeWalker`
- **Abilities**: `can verb_noun`: `can ingest_document`
- **LLM calls**: only inside `by llm()` typed functions. Never inline
  prompts in walker bodies.
- **Python interop**: narrow the surface. `import from backend.tools.X { fn }`
  rather than broad imports.

### File naming

- Python: `snake_case.py`
- Jac: `snake_case.jac`
- TS components: `PascalCase.tsx`
- TS utilities: `camelCase.ts`
- YAML prompts: `snake_case.yaml`
- Project-level docs: `SCREAMING_SNAKE.md` at repo root

---

## 5. Testing requirements

### Unit tests (required before marking a task done)

- **VIN validator**: format, check digit, forbidden chars, all 5 seeded VINs
- **Date parser**: ISO, US, natural language, invalid, empty
- **Money parser**: `$27,650.00`, `($500.00)`, `TBD`, `N/A`, empty
- **Hash dedup**: same content = same hash; different = different
- **Revision detector**: `REVISED`, `PROCESSED`, `supersedes`, negative cases

### Integration tests (one per claim, required)

- Location: `backend/tests/integration/test_clm00X.py`
- Asserts: final status, VIN winner value, required-doc presence,
  `issues` list contains expected entries
- LLM calls go to **real** providers (HF or Groq)
- Skip marker: `@pytest.mark.skipif(not os.getenv("HF_TOKEN"), ...)`

### Mocking

- Unit tests: mock LiteLLM calls via monkeypatch
- Integration tests: **never** mock LLMs

### Running

- `pytest` runs everything
- `pytest -m "not integration"` for fast iteration without LLM cost
- `pytest backend/tests/integration/test_clm003.py -s` for single-claim debug

---

## 6. File organization (canonical)

```
take-home-ai-engineer/
├── PROJECT.md
├── AGENTS.md
├── PLANS.md
├── CONTINUITY.md
├── Backlog.md
├── README.md
├── claims/                      # READ-ONLY input data
├── backend/
│   ├── pyproject.toml
│   ├── .env.example
│   ├── main.py                  # FastAPI app
│   ├── db.py                    # SQLModel schema
│   ├── streaming.py             # SSE helpers
│   ├── output.py                # out/*.json builder
│   ├── prioritize.py            # heuristic ordering
│   ├── prompt_registry.py       # YAML loader
│   ├── prompts/                 # YAML prompt files
│   ├── agent/
│   │   ├── graph.jac
│   │   ├── walkers.jac
│   │   ├── extractors.jac
│   │   ├── chat_tools.py        # curated tool subset for chat agent
│   │   ├── orchestrator.py      # Python entry + DB sync
│   │   └── reply.py             # customer reply walker wrapper
│   ├── tools/
│   │   ├── classify.py
│   │   ├── pdf_extract.py       # docling primary, pdfplumber fallback
│   │   ├── vision.py            # VLM via LiteLLM
│   │   ├── validators.py
│   │   ├── hashing.py
│   │   └── revision.py
│   └── tests/
│       ├── unit/
│       ├── integration/
│       └── fixtures/
├── frontend/
│   ├── package.json
│   ├── app/
│   ├── components/
│   └── lib/
├── scripts/
│   ├── validate_stack.py        # RUN FIRST
│   └── seed.py
├── out/                          # generated, gitignored
├── ai_usage/
└── app.db                        # generated, gitignored
```

Do not reorganize without updating AGENTS.md in the same commit.

---

## 7. Git conventions

- **Commits**: Conventional Commits style (`feat:`, `fix:`, `docs:`,
  `refactor:`, `test:`, `chore:`). Optional scope: `feat(walkers): ...`
- **Tense**: present imperative ("add", not "added")
- **Body**: explain WHY. Diff shows WHAT.
- **Branch**: solo build. Work on `main` unless experimenting with risky
  changes (e.g., uncertain Jac syntax) in a short-lived branch.
- **Pre-commit**: verify `pytest -m "not integration"` passes before any
  commit

---

## 8. Security & privacy

- `.env`, `app.db`, `out/*.json`, `node_modules/`, `.next/`: all in
  `.gitignore`. Never commit.
- API keys only via environment variables. Never inline.
- Claim data in `/claims/` is synthetic but treat it as real PII: don't
  log full VINs or customer names at INFO level in production code paths.
  DEBUG level is fine for local debugging.
- No external telemetry, analytics, or crash reporting. Local only.

---

## 9. Codex-specific operating guidance

### When given an ambiguous task

1. Restate the task in your own words
2. List assumptions you'd make
3. Ask the user to confirm before editing files
4. Do NOT best-guess and proceed silently

### When a task requires adding a dependency

1. State the dependency and its purpose
2. Verify it's not in section 2's "Forbidden libraries" list
3. Update `pyproject.toml` or `package.json` in the same commit as the
   code that uses it
4. Append a note to `CONTINUITY.md`

### When proposing architectural changes

1. Cite the specific `PROJECT.md` or `AGENTS.md` section governing the area
2. Explain what changes, what doesn't, and why
3. Wait for user approval before refactoring

### When stuck on an unfamiliar part

1. Re-read `PROJECT.md` section 10 (messy input cases). Often the answer.
2. Check `CONTINUITY.md` for prior decisions on the same area
3. Write a clear question including what you've already tried

### At session end

1. Update `CONTINUITY.md` with decisions + rationale made this session
2. Update `Backlog.md` task statuses
3. Commit unfinished work as `WIP: <summary>` only if leaving the repo in
   a broken state is safer than losing context

---

## 10. Quick reference

| Need to | Look at |
|---|---|
| Understand what and why | `PROJECT.md` |
| Follow code/stack rules | `AGENTS.md` (this file) |
| Know the next step | `PLANS.md` ExecPlans |
| Check prior decisions | `CONTINUITY.md` |
| See open tasks | `Backlog.md` |
| Verify a model or provider | `PROJECT.md` section 9, `scripts/validate_stack.py` |
| Confirm a rubric case | `PROJECT.md` section 10 |
