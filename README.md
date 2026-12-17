# AI Matching Prototype

A personal project: trying RAG on a business case instead of the usual question answering over
documents. The knowledge base here is a product catalog with hard constraints (dates, prices,
locations, categories), where a wrong answer is not a vague paragraph but an event on the wrong
date or a hotel 200 km away. The question I wanted to explore: what does it take for an LLM to be
useful on top of that kind of data, and reliable enough to trust?

In use it is a conversational search: describe what you want in plain words, with typos and in
any language ("something relaxing for two near Munich under 100€"), and get matching items from
the catalog with a short reply about them, plus add-on recommendations for a chosen hotel.
Travel experiences are just the demo domain; the same pattern fits any catalog.

The focus is less on the chat UI and more on the engineering around the model: validated
structured outputs, filtered vector retrieval, guardrails, evaluation and testability.

All catalog data is mock data (well-known public attractions as sample content, generated hotels
and add-ons). The project is not affiliated with, or built on data from, any booking platform.

## Engineering highlights

| Area | What's in the code |
| --- | --- |
| **Structured outputs from LLMs** | Free text → typed filters (city, dates, price, category, radius, party type) via JSON mode at `temperature=0`. Output is validated by a strict Pydantic schema (`extra="forbid"`, bounded fields, enum categories, cross-field date check) before anything touches the database — `application/dto/extracted_query_dto.py`. |
| **Guardrails & failure handling** | Malformed or schema-violating output raises a domain `InvalidLLMOutputError` and degrades to an explicit fallback — never a partially trusted object. Mid-stream failures become an SSE `error` event instead of a broken connection (`stream_tokens_safely`). |
| **RAG with self-query retrieval** | Only the semantic "vibe" goes through embeddings + pgvector cosine search; dates, price, category and geo-radius are exact, parametrized SQL filters. The LLM decides *which* filters apply, never filters data itself. |
| **Evaluation** | Two evals against the real model and index, kept apart so a failure points at one stage: **extraction** (34 labelled conversations incl. typos, other languages/scripts, multi-turn edits, prompt injection; scored per field, each case run 3× to expose non-determinism, plus a 12-case holdout) and **retrieval** on gold filters (hit@k, MRR, negative accuracy). Versioned JSON reports (git commit, dataset and prompt hashes) and a `compare` command that flags per-case regressions and exits non-zero for CI — see [`backend/evals/`](backend/evals/README.md). |
| **Eval-driven prompt work** | Error analysis → one change → `compare`, six iterations: extraction pass rate **55.9% → 94.1%** (holdout 91.7%). Includes moving calendar arithmetic out of the model into code after the eval showed the LLM resolving "next June" into the past, and an honest finding that prompt-level injection defenses are best-effort while the schema is the real guard. |
| **Retrieval tuning** | The similarity cut-off is chosen from a threshold sweep over the retrieval eval, not by eye: moving it from 0.55 to 0.5 took negative accuracy from 60% to 100% (off-topic queries stopped returning items) with no loss in hit@3. |
| **Multi-turn context management** | Each turn re-extracts against accumulated conversation state; omitted keys keep prior values, explicit `null` clears them ("never mind the price"). Context sent to generation is compact JSON of the top-N rows only. |
| **Prompt-injection & SQL-injection defenses** | System instructions and user input always travel as separate role messages (asserted in tests); all SQL is bound-parameter only, with injection-shaped inputs covered by integration tests against real Postgres. |
| **Provider-agnostic LLM layer** | Extraction and generation sit behind domain `Protocol`s; OpenAI and Replicate (open-weight Llama 3) implementations are swapped by config through a DI container, sharing a single prompt module so they can't drift. Embeddings run locally (`bge-small`, offloaded from the event loop). |
| **Production-style Python** | Async end to end (FastAPI, SQLAlchemy async/asyncpg, SSE token streaming), layered architecture with dependency inversion, `mypy --strict`, `ruff`, ~175 backend tests (pytest + pytest-asyncio, fake-based unit tests + DB-backed integration tests) and ~40 frontend tests (vitest). |
| **Delivery** | One `docker compose up` brings up Postgres/pgvector, backend and frontend; schema and seed data (with embeddings) are applied automatically. Multi-stage Docker build with `uv`, CPU-only torch. |

## How it works

```mermaid
flowchart LR
    U["User message"] --> EX["LLM — structured extraction\n(city, dates, price, category,\nparty type, free-text intent)"]

    EX --> FILT["Exact SQL filters\n(date · location/radius · price · category)"]
    EX --> EMB["Local embedding\n(bge-small, in-process)"]

    EMB --> VEC["pgvector similarity search\n(cosine distance, threshold-cut)"]
    FILT --> DB[("Postgres\nexperiences / hotels / addons")]
    VEC --> DB

    DB --> MERGE["Merged, ranked candidates\n(top 3-10)"]
    MERGE --> GEN["LLM — response generation\n(streamed, system+user kept separate)"]
    GEN --> OUT["Reply + hotel/add-on cards"]
```

Two LLM calls per turn, never one: **extraction** turns free text into structured filters (cheap,
deterministic-ish, Pydantic-validated), **generation** turns ranked DB rows into a natural-language
reply (never sees raw user text mixed with its own instructions). Everything semantic (the "vibe")
goes through the local embedding model and pgvector; everything exact (dates, price, radius,
category) is a plain SQL `WHERE` clause — the LLM never filters data directly, it only decides
*which* filters apply and *how* to phrase the result.

Three features, composed rather than hard-linked:

- **A — Unified search chat**: free-text, typo-tolerant experience search (e.g. "терме ердинг"),
  combining semantic vector search with exact SQL filters (date, location/radius, price,
  category). Results come with the nearest real hotels as clickable cards — click an
  event to reveal them, click a hotel and the *same* chat switches into feature B's
  add-on-recommendation dialogue for that hotel, carrying over everything already established
  (party type, location, ...) without asking again.
- **B — Hotel add-on recommendations**: given a hotel and a short dialogue ("romantic trip for
  two"), returns the top-3 contextually matching add-ons (semantic search over each hotel's full
  catalog, not just its highest-priced items) with a proactive follow-up when a party type is
  known but hasn't been addressed yet (e.g. traveling with kids). Reachable both from feature A's
  unified chat and directly from the hotel page.
- **C — Proactive upsell greeting**: opening a hotel page triggers an unprompted AI greeting
  with 2-3 relevant add-ons; replying continues in the same flow as feature B.

A, B, and the unified chat's addon phase are all **multi-turn** — each reply re-runs extraction
against the *accumulated* conversation state, so a user can add, change, or explicitly clear a
preference mid-conversation ("actually, within 100km of Düsseldorf" / "never mind the price")
without repeating everything already said.

## Architecture

Layered (domain / application / infrastructure / presentation) with dependency inversion: domain
and application code depend only on `Protocol` interfaces, never on FastAPI, SQLAlchemy or an LLM
SDK. Notable choices:

- **Filters + vectors (self-query retrieval), not pure vector RAG**: the LLM turns the message
  into exact filters plus a semantic query; only the free-text "vibe" goes through vector search
  (pgvector, cosine similarity); date, location, price, and radius are always exact SQL `WHERE`
  clauses.
- **Embedding runs locally** (`BAAI/bge-small-en-v1.5` via `sentence-transformers`, offloaded
  via `asyncio.to_thread`) — no API cost/latency, no external dependency for this half of the
  pipeline.
- **Generation and structured extraction run on a swappable LLM provider** — Replicate (default,
  a small instruct model) or OpenAI (`gpt-4o-mini`), selected at startup by `LLM_PROVIDER` via a
  `dependency-injector` `providers.Selector` (only the chosen branch is ever constructed). Both
  implementations share one `infrastructure/llm/prompts.py` module for every prompt template and
  JSON-formatting helper, so the two providers can never silently drift on what the model is
  actually asked to do — only the client/calling-convention code differs. Context sent to the
  model is always compact JSON (top 3-10 items only, never the full catalog). System instructions
  and user input are always passed as separate message entries, never string-concatenated into
  one prompt — so text a user types can't be mistaken for an instruction (covered by
  `test_system_prompt_and_user_message_are_never_concatenated` and its OpenAI equivalent).
- **Hotel↔experience pairing is computed at query time, not a DB relationship** — no FK/junction
  table between `hotels` and `experiences`. A search result's nearby hotel matches are the
  geographically closest hotels, resolved fresh on every reply. Deliberate: a real bundling
  relationship would be premature schema coupling at this catalog size. The proximity selection
  itself is a bounded SQL query (`HotelRepository.nearest_to` — `ORDER BY <haversine>, id LIMIT n`),
  not a Python sort over the fetched catalog, so it doesn't degrade as `hotels` grows. Experiences
  sharing a city share one such query, and all their add-ons come back in a single batched
  window-function query (`AddonRepository.search_for_hotels`) rather than one query per hotel.
- **Cities are a real table** (`cities`: name, lat/lon), not a static dict — `hotels` and
  `experiences` reference it by FK. The LLM only ever extracts a city *name*; resolving that name
  to coordinates goes through `CityRepository` (DB-backed), never trusting the model with raw
  lat/lon. Radius filtering itself is a plain SQL Haversine formula (no PostGIS) — proportionate
  to this catalog's size; see "what I'd improve".
- **DI**: `dependency-injector` wires every domain `Protocol` to its concrete implementation and
  assembles full use-cases; routers just request one (`Depends(Provide[Container.some_use_case])`)
  — no manual construction at the call site. Repositories take a `session_factory` and open their
  own session per call, so use-cases are trivially DI-composable without a request-scoped session
  hack.

## Stack

- **Backend**: Python 3.14, FastAPI, SQLAlchemy (async) + asyncpg, Postgres + pgvector,
  `sentence-transformers`, Replicate or OpenAI (swappable, see `LLM_PROVIDER`),
  `dependency-injector`, `uv`, `ruff`.
- **Frontend**: React + TypeScript + Vite, no extra state/routing libraries — the UI surface is
  small enough that they'd add indirection without buying anything.
- **Orchestration**: one `docker-compose.yml`.

## Setup

```bash
make up
# then set REPLICATE_API_TOKEN (or, for OpenAI: LLM_PROVIDER=openai + OPENAI_API_KEY) in .env
# and `make restart`
```

`make up` copies `.env.example` to `.env` (if it doesn't exist yet) and runs
`docker compose up -d --build`. Equivalent without `make`:

```bash
cp .env.example .env
docker compose up -d --build
```

- Backend: http://localhost:8000 (interactive docs at `/docs`)
- Frontend: http://localhost:5173

That's it — Postgres schema (`backend/db/init.sql`) and the mock catalog (hotels, experiences,
hotel add-ons, with embeddings computed on first boot) are both applied automatically. Re-running
is a no-op for seeding (idempotent — skips if data already exists).

Run `make help` for every available command (`logs`, `test`, `lint`, `format`, `clean`, shells
into either container, ...).

## Running tests

Requires [`uv`](https://docs.astral.sh/uv/) locally — the runtime container image is built
`--no-dev` (no pytest/ruff/mypy in production), so tests run on the host against the stack's
containerized Postgres (exposed on `localhost:5432`), not inside the container:

```bash
make up    # stack must be running — the DB-backed test targets it
make test
```

`make test` runs `uv run pytest` (backend) then `npm test` in the frontend container (vitest).
The DB-backed integration tests skip themselves gracefully if Postgres isn't reachable —
everything else is fake-`Protocol`-based and DB-free either way, including one
presentation-layer test that exercises a real FastAPI router end-to-end over ASGI (via `httpx`)
to catch wire-format bugs that a `StreamChunk`-only unit test can't see.

Integration tests never touch the development database. `backend/tests/integration/conftest.py`
creates a separate `matching_test` database on first run (schema from `backend/db/init.sql`) and
truncates it before each test, so they can assert exact rows rather than filtering their own data
out of whatever happens to be seeded. Override `TEST_DATABASE_URL` to point them elsewhere.

Model *quality* (as opposed to code correctness) is measured separately by the evals in
[`backend/evals/`](backend/evals/README.md): `make eval-extraction`, `make eval-retrieval`,
`make eval-sweep`, `make eval-compare`.

Domain and application-layer tests use fake `Protocol` implementations — no DB, no FastAPI, no
network — and run in well under a second. See each test file's module docstring/comments for the
test cases covered.

## Data model

`cities`, `hotels`, `experiences`, `hotel_addons` — schema in `backend/db/init.sql`. `hotels` and
`experiences` reference `cities.id`; `hotel_addons.hotel_id` references `hotels.id`. A
`GET /hotels` endpoint lists the full catalog for the frontend's hotel picker.

Hand-curated data lives in plain JSON, easy to read/edit without touching code:

- `backend/db/seed/cities.json` — ~70 German cities, named in English where a city has a distinct
  English exonym (Munich, Cologne, Nuremberg, Vienna, Prague — the catalog is presented in
  English, so this avoids an English-typing user hitting a German-only city name mismatch) —
  plus Amsterdam/Vienna/Prague/Paris for the Städtereise experiences, with real coordinates.
- `backend/db/seed/experiences.json` — 17 experiences, each referencing a city by name.

100 hotels × 9 add-ons each is too much to hand-write and stay readable as flat JSON, so those
are template-generated instead — see the module docstring in
`backend/scripts/seed_data_factory.py` for exactly how (deterministic, not random: the same
`(city, name template)` / `(hotel, add-on template)` pairing always produces the same catalog).
Templates themselves are still explicit JSON:

- `backend/db/seed/hotel_name_templates.json` — 12 naming styles combined with a city name.
- `backend/db/seed/addon_templates.json` — 24 add-on templates (8 romantic, 8 family, 8
  business); every hotel gets 3 of each, so all three `PartyType` dialogue contexts always have
  real variety regardless of which hotel you pick — enough that add-on relevance is a genuine
  semantic search (`AddonRepository.search_for_hotel`) over each hotel's own catalog, not just
  "the only 3 options it has."

`backend/scripts/seed_db.py` orchestrates: load JSON → generate → embed locally → insert. Edit
the JSON/templates and restart with a clean volume (`make clean && make up`) to reseed.

## Try it — example prompts

**Search tab (Feature A, unified chat)** — the three examples shown on the page itself are the
quickest way to see the full loop: type one, click the event card that comes back, then click one
of the hotel cards below it — the same chat switches into add-on mode for that hotel
without losing what it already knows (location, party type, ...).

- `aquapark family weekend within 100km of Berlin` → Tropical Islands (58km out — a real radius
  match, not just an exact-city one), with nearby hotels' family add-ons
- `romantic musical getaway near Hamburg` → König der Löwen, with romantic add-ons
- `zoo safari with the kids near Berlin` → Zoo Berlin, with family add-ons
- `кёниг дер лёвен` (typo, Ukrainian) → still finds Koenig der Loewen (cross-script, misspelled query)
- Follow-up in the same session (don't repeat yourself): `actually only in June`, or explicitly
  clear a filter: `never mind the price`
- Once in add-on mode: `we have 2 kids` → the reply proactively surfaces a family add-on even
  without being asked outright; `← New search` resets back to a blank search

**Hotel page tab (Feature C → B)** — pick any of the 100 hotels (across ~70 German cities plus
Amsterdam/Vienna/Prague/Paris) from the dropdown; the greeting fires automatically, no input needed.
Reply to it to continue into Feature B's dialogue:

- `it's a romantic trip for two` → spa/champagne-style add-ons
- `we're traveling with two kids` → family add-ons
- `quick business trip, need to be efficient` → business add-ons
- Follow-up: `actually make it a birthday surprise` → re-extracts on top of prior context

## What I'd improve with more time

- **More evals** — LLM-as-judge for the generated replies (grounded, no invented hotels/add-ons),
  validated against hand-graded examples first; a larger retrieval set before trusting the tuned
  threshold further; running `compare` in CI; OpenAI structured outputs (JSON schema) to cut the
  remaining ~9% run-to-run flakiness in extraction.
- **Injection hardening in code** — the holdout shows a schema-valid injected value (an
  invented city) gets through the prompt rules; an unknown city should become a clarifying
  question instead of a silent empty search.
- **Reranking** — a cross-encoder pass over the top-k vector hits before generation.
- **Observability** — tracing of each turn (extraction → retrieval → generation) with latency,
  token cost and validation-failure rates (e.g. Langfuse / OpenTelemetry).
- **Tool calling instead of a fixed pipeline** — let the model call search / add-on tools
  directly, keeping the same validation layer on every tool argument.
- **Self-hosted model option** — a third provider backed by a local server (Ollama / vLLM) to
  compare quality, latency and cost against the hosted ones.
- **Persistence & geo** — conversation state in Redis/Postgres instead of in-memory; PostGIS
  instead of a plain Haversine formula once the catalog grows.

## How it was built

Agent-driven development: AI coding agents wrote the code, while I owned the architecture and
review. My part was designing the system and the rules the agents work within (layering,
contracts, typing, security and testing requirements), with `mypy --strict`, `ruff`, the test
suite and the evals as the gates every change must pass. I reviewed every change against those
rules and steered the design decisions described above.
