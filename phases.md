# Repository Digital Twin — Phases

Each phase has explicit, written completion criteria. Do not start the next phase until the current one's criteria are met — this is the mechanism that prevents scope creep, not a suggestion.

## Phase 0 — Pre-coding (must be complete before any code is written)

- [x] Target repository selected and cloned locally (medium-sized, real commit history, has a test suite — see selection criteria below).
- [x] Graph schema document finalized (`architecture.md` §5) — node labels, edge types, and exact definitions of ambiguous relationships (e.g., what counts as a "call").
- [x] Evaluation ground-truth methodology written down: which historical commits will be used, and the exact precision/recall definition.
- [x] Throwaway spike completed: parse one real file, extract one relationship type, confirm it against manual inspection.
- [x] v1 completion criteria written down (see Phase 1 below) — do not proceed until this exists in writing, not just "in your head."

**Target repo selection criteria:** 50–300 files, hundreds of commits minimum, has an existing test suite, reasonably well-known (helps resume credibility), single dominant language (Python).

## Phase 1 — v1 core (the resume centerpiece; build as a walking skeleton, not layer-by-layer)

Build order matters — get one thin slice fully working end-to-end before widening:

1. Parse one file → extract function nodes only → write to Neo4j → query back via Cypher → confirm correctness manually.
2. Widen extraction: add classes, imports, direct calls, inheritance — across the whole target repo.
3. Add git history mining: authorship, commit frequency, co-change edges.
4. Add the embedding layer: chunk and embed function/class bodies, store in Qdrant with linked Neo4j node IDs.
5. Build the hybrid retrieval layer: graph traversal for structural questions, vector search for semantic ones, merged.
6. Add the LLM reasoning layer last: structured JSON output (answer, evidence, affected files/tests, risk score, confidence), with a calibrated confidence gate.
7. Expose via FastAPI (`/index`, `/query`, `/impact/{node_id}`, `/graph/{node_id}`).
8. Build the evaluation harness (`scripts/evaluate_impact.py`) against the Phase 0 ground-truth commit set — this should exist and produce real numbers before the frontend is built.
9. Build the minimal React + Cytoscape dashboard: a query box, an answer/evidence panel, and a subgraph view.
10. Write the README: architecture summary, honest limitations section, and the "how this compares to CodeGraph/GitNexus" section from `prd.md` §4.

**Phase 1 is done when, in writing:**
- The system indexes the chosen repo end-to-end without manual intervention.
- It correctly answers at least the five example questions in `prd.md` §7 on the reference repo.
- The evaluation harness reports real precision/recall numbers on ≥30 real historical commits (numbers can be modest — they must be honest, not impressive).
- The README states known limitations plainly (dynamic dispatch, single-repo/single-language scope).
- It runs via a single `docker compose up`.

Do not proceed to Phase 2 until every box above is checked.

## Phase 2 — Depth (only after Phase 1's criteria are fully met)

- Deeper git-history reasoning: identify primary code owners per module, surface historical bug-fix patterns per file.
- PR and issue ingestion: link commits to the PRs/issues that motivated them, where available via the GitHub API.
- Architecture explanations: use the graph to generate a plain-language summary of why a module/service exists, based on its connections and history.
- Richer dashboard: historical evolution view (how the graph looked at a past point in time), ownership overlay on the graph visualization.

**Phase 2 is done when:** each new feature has its own evaluation note (even informal) showing it was checked against something real, not just demoed once and assumed correct.

## Phase 3 — Stretch / not required for the resume goal

Only pursue these if Phase 1 and 2 are genuinely solid and you want to keep extending the project further:

- Multi-language support (add a second tree-sitter grammar behind the existing `LanguageParser` interface).
- Multi-repository support.
- CI/CD integration (flag risky PRs automatically).
- IDE extension.
- Security-flow analysis (e.g., tracing untrusted input to dangerous sinks) or technical-debt detection (circular dependencies, god objects).

These are legitimate directions, but they are explicitly optional. A resume reviewer will be more impressed by a rigorously evaluated Phase 1 than a shallow, unevaluated Phase 3.
