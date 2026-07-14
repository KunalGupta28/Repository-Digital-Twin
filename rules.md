# Repository Digital Twin — Engineering Rules

These rules exist to prevent the two failure modes most likely to sink this project: scope creep into the full Phase-3 feature list, and quietly becoming "a thin LLM wrapper" instead of a real system.

## 1. What to use

**Parsing & static analysis**
- tree-sitter for AST extraction. Use tree-sitter *queries* (`.scm` query files) to extract node patterns, rather than manually walking the tree in Python — queries are more maintainable and closer to how tree-sitter is meant to be used.
- One language (Python) for v1. Design the parser module behind an interface (`LanguageParser` base class or protocol) so adding a second language later is a matter of implementing the interface, not rewriting the pipeline.

**Graph & data**
- Cypher `UNWIND` for all batch inserts into Neo4j. Never insert nodes/edges one at a time in a loop — this is the single most common performance mistake in graph-building code.
- Keep the graph schema (`src/graph/schema.py`) as the single source of truth. Every node/edge type used anywhere in the codebase must be defined there first.
- Use parameterized Cypher queries (never string-interpolate values into a query) — this is a real injection risk if the graph is ever exposed to less-trusted input, and it's good practice regardless.

**Embeddings & retrieval**
- Local embedding model for all development and evaluation. Only consider an API-based embedding model once the pipeline is stable and you specifically want to compare quality.
- Store the Neo4j node ID as metadata on every Qdrant point — this is what makes hybrid retrieval possible. Do not let the two stores drift out of sync silently; re-indexing should rebuild both together.

**LLM usage**
- Structured output only: the LLM must return JSON matching a fixed schema (`answer`, `evidence`, `affected_files`, `affected_tests`, `risk_score`, `confidence`). Validate the response against a schema (e.g., Pydantic model) before returning it from the API — don't trust raw LLM output to be well-formed.
- Confidence gating: if retrieval confidence is below a calibrated threshold, say so explicitly in the response rather than letting the LLM guess. Calibrate this threshold empirically against real query/retrieval pairs — do not pick a round number like 0.7 without checking it.
- Keep the LLM as the last step in the pipeline, not the first. It should reason over retrieved graph facts and evidence — it should never be asked to "figure out the codebase" from raw text alone.

**Engineering discipline**
- Type hints on all function signatures.
- One responsibility per module (the folder structure in `architecture.md` should map close to 1:1 with responsibilities — resist merging the parser and the graph builder into one file "for convenience").
- Write the evaluation harness (`scripts/evaluate_impact.py`) before adding any feature beyond the walking skeleton. If you can't measure it, you don't get to claim it.
- Every non-trivial design decision (schema choice, threshold value, what "calls" edge does and doesn't capture) gets a one- or two-line comment or doc note explaining why, not just what.

## 2. What to avoid

- **Multi-language parsing before v1's Python-only scope is proven.** Adding a second tree-sitter grammar early is the classic way to spend three weeks on infrastructure instead of shipping the walking skeleton.
- **Claiming call-graph resolution you didn't build.** Do not silently drop dynamic dispatch, monkeypatching, or `getattr`-based calls and imply completeness — document exactly what is and isn't resolved (see `prd.md` §9).
- **Building the frontend before the backend pipeline is proven end-to-end on real data.** The graph and retrieval layers are the hard, differentiated part; the dashboard is not. Get one real question answered correctly via API before touching React.
- **Skipping the evaluation harness "until later."** This is the single most common way these projects turn into an unverified demo. If it's not in the plan for week one, it will not happen at all.
- **Background job infrastructure (Celery, task queues) for v1.** Run indexing as a synchronous script or a simple FastAPI background task. Add a real job queue only if you actually build live re-indexing later.
- **Hardcoded API keys or vendor lock-in in LLM calls.** Route every LLM call through one abstraction class; keep keys in `.env`, never committed.
- **Guessing at thresholds.** The retrieval confidence gate, the risk-score cutoffs — calibrate these against real data the way the reference calibration doc for this project's predecessor did (empirical score distributions, not intuition).
- **Cherry-picked evaluation examples.** Fix the evaluation commit set before you see how the system performs on it. Choosing "flattering" examples after the fact defeats the entire point of having an evaluation section.
- **Marketing this as "an AI coding assistant" or implying category novelty.** State plainly, in the README, how this compares to CodeGraph/GitNexus/Sourcegraph and what this project's specific angle is (see `prd.md` §4).
- **Building Phase 2/3 features (see `phases.md`) before Phase 1's written completion criteria are met.** No exceptions — if you're tempted, re-read `phases.md` first.
