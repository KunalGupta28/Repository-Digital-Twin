# Repository Digital Twin — Product Requirements Document

## 1. One-line definition

A software intelligence engine that builds a queryable knowledge graph of a codebase — combining static analysis, git history, and semantic embeddings — to answer change-impact and architecture questions with evidence, not guesses.

**Positioning note:** market this as a *Repository Intelligence Engine* / *Software Intelligence Platform*, not "an AI coding assistant." It does not write code and does not compete with Copilot/Cursor. It answers a different question: *what happens if I change this?*

## 2. Problem statement

- Large repositories are hard to understand holistically; no single engineer knows the whole system.
- Developers routinely make changes without knowing the blast radius — which files, APIs, and tests are affected.
- Architectural knowledge (why a module exists, who owns it, why a design decision was made) is scattered across Slack, PR comments, and people's memory, and decays as people leave.
- Existing AI coding tools understand files and snippets in isolation; they do not reason about the system as a graph of relationships.
- Static text/keyword search (`grep`, GitHub search) finds occurrences of a string. It cannot answer "what depends on this," "who should review this," or "has this broken before."

## 3. Target users

**Primary**
- Software engineers making changes to unfamiliar parts of a codebase.

**Secondary**
- Tech leads / engineering managers assessing risk before a release.
- New team members onboarding onto a large repository.
- Open-source maintainers triaging PRs from external contributors.

## 4. Competitive landscape (read this before writing marketing copy)

This category is active and well-funded in 2026: CodeGraph, GitNexus, Serena, Understand Anything, and Augment Code's context engine all build some form of code knowledge graph with impact/blast-radius analysis. Sourcegraph and CodeQL cover adjacent ground.

**Honest differentiation for this project is not "nobody has built this."** It is:
1. Depth of evaluation — a rigorous, ground-truth-based accuracy report (precision/recall of impact prediction against real historical commits) that most of these projects don't publish.
2. Explicit, documented limitations of static analysis in dynamic languages, rather than an implied claim of completeness.
3. A single, well-executed language/repo scope rather than a broad multi-language claim that's shallow everywhere.

Any README, pitch, or resume bullet for this project must include a short, honest "how this compares to CodeGraph / GitNexus" section. Do not imply category novelty.

## 5. v1 feature scope (in scope)

- Ingest a single, chosen open-source repository (see `phases.md` for repo selection criteria), one language (Python) only.
- Static analysis: extract files, classes, functions, imports, and direct call relationships into a knowledge graph.
- Git history mining: commit frequency, authorship, and co-change relationships (files that tend to change together).
- Semantic embeddings of function/class bodies for natural-language search.
- Hybrid retrieval: graph traversal for structural questions, vector search for semantic questions.
- Natural-language querying against the graph, answered by an LLM reasoning layer with structured, evidence-backed output (answer, evidence, affected files/tests, risk score, confidence).
- Change-impact prediction: given a function/class, predict affected files, tests, and (if resolvable) API endpoints.
- Interactive graph visualization (subgraph view around a selected node).
- A documented, ground-truth evaluation harness (see `phases.md` Phase 1 completion criteria).

## 6. Explicitly out of scope for v1 (do not build these yet)

- Multi-language support (tree-sitter grammars beyond Python).
- Multi-repository support.
- PR and issue ingestion/linking.
- IDE extension / VS Code plugin.
- CI/CD integration or automated gating.
- Code ownership team analytics, technical debt dashboards, security scanning.
- Any feature from "Phase 2" or "Phase 3" in `phases.md`.

These are legitimate future directions, not omissions — they are deferred so v1 can actually ship and be evaluated rigorously.

## 7. Example user questions v1 must answer

- "What breaks if I change `authenticate_user()`?"
- "Which tests should I run after modifying this function?"
- "Which files most frequently change together with this file?"
- "Who has modified this module the most?"
- "Show me the dependency chain between this function and the database layer."

## 8. Success metrics (measurable, not vibes)

| Metric | Definition | Target for v1 |
|---|---|---|
| Impact prediction precision/recall | Predicted affected-files set vs. actual files touched in real historical fix commits | Report honestly; no fixed target, but must be measured on ≥30 real commits |
| Retrieval precision@5 | Relevant chunks in top 5 vector results, on a hand-labeled query set | Report honestly |
| Query latency | Time from question to answer, on the reference repo | < 5s for structural queries, < 15s for LLM-reasoned queries |
| Indexing time | Time to fully index the reference repo | Documented, not necessarily fast |
| Graph construction correctness | Spot-checked sample of extracted edges vs. manual inspection | ≥ 90% spot-check accuracy on direct calls; dynamic dispatch explicitly excluded and documented |

## 9. Known, accepted limitations (state these up front, do not discover them later)

- Static call-graph resolution in Python cannot fully handle dynamic dispatch, monkeypatching, `getattr`/`setattr`, or metaprogramming. v1 resolves direct calls and standard inheritance only; this is documented, not hidden.
- Impact prediction is a heuristic informed by structure + history, not a guarantee — it is presented as a risk score with confidence, not a binary "safe/unsafe."
- v1 targets one repository chosen in advance; generalization to arbitrary repositories is not validated in v1.
