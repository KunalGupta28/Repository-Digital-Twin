# Repository Digital Twin — Documentation Center

Welcome to the documentation suite for the **Repository Digital Twin (Software Intelligence Engine)**. This project builds a living knowledge graph of a codebase, combining static analysis, git history, and semantic embeddings to answer repository-level questions with explainable evidence.

---

## Documentation Directory Map

This workspace uses a highly structured documentation system designed to guide design decisions, track implementation milestones, and manage architecture records before a single line of application code is written.

### Core Product & Process Documents
* **[PRD](../prd.md)** — Core product requirements, target audience, competitive landscape, success metrics, and known limits.
* **[Phases](../phases.md)** — Phase-by-phase implementation order and explicit written criteria for Phase completion.
* **[Rules](../rules.md)** — Architectural guardrails, tech stack restrictions, and engineering practices to enforce during development.
* **[Design System](../design.md)** — Visual standards, theme, color palettes (semantic mapping), and responsive dashboard layout rules.
* **[Roadmap](roadmap.md)** — Multi-phase feature timeline spanning v1 (core walking skeleton) to v3 (enterprise features).
* **[Milestones](milestones.md)** — Explicit check-list for v1 delivery to track exact completion.
* **[Risk Register](risk-register.md)** — Risk identification, classification, and mitigation strategy list.

### Architecture & Engineering Decisions
* **[System Architecture](../architecture.md)** — Details of the static analysis pipeline, indexing engine, graph DB (Neo4j), vector store (Qdrant), and LLM reasoning layers.
* **Architecture Decision Records (ADRs)**:
  * **[ADR-0001: Use Neo4j](adr/0001-use-neo4j.md)** — Explaining why Neo4j was chosen over NetworkX or purely in-memory graph models.
  * **[ADR-0002: Use Tree-sitter](adr/0002-use-tree-sitter.md)** — Using Tree-sitter queries (`.scm`) instead of hand-coded AST traversals.
  * **[ADR-0003: Python-only v1 Scope](adr/0003-python-only-v1.md)** — Restricting the initial parsing implementation to Python to focus on evaluation depth.

### Development & Evaluation
* **[Development Guide](development-guide.md)** — Setup instructions, environment variables, local stack deployment via Docker Compose, and CLI instructions for running decoupled indexing stages.
* **[Evaluation Plan](evaluation-plan.md)** — Precision, recall, and ground-truth validation mechanics for impact prediction and semantic queries.

---

## Core Pipeline Architecture

```
                       [ Git Repository ]
                               │
            ┌──────────────────┴──────────────────┐
            ▼                                     ▼
   [ Static Code Analyzer ]              [ Git History Miner ]
   (tree-sitter, AST parsing)            (PyDriller, commits & authorship)
            │                                     │
            └──────────────────┬──────────────────┘
                               ▼
                   [ Knowledge Graph Builder ]
                   (Entity mapping & merge layer)
                               │
            ┌──────────────────┴──────────────────┐
            ▼                                     ▼
      [ Neo4j DB ]                        [ Qdrant Index ]
     (Cypher graph)                     (BGE-small embeddings)
            │                                     │
            └──────────────────┬──────────────────┘
                               ▼
                   [ Hybrid Retrieval Engine ]
                   (Graph traversal + vector search)
                               │
                               ▼
                    [ LLM Reasoning Layer ]
                    (Context evaluation & JSON response)
```

---

## Visual Design Layout (Three-Pane Dashboard)

```
+-------------------------------------------------------------------------+
|  [RDT]  Repository Digital Twin                     [Index Status: Ready]|
+-------------------------------------------------------------------------+
| [Search Question...]                                       [Search] [?] |
+------------------------------------+------------------------------------+
|                                    |                                    |
|                                    |  Answer Detail (LLM Output)        |
|                                    |  ==========================        |
|                                    |  Answer: [...]                     |
|                                    |                                    |
|       Neo4j Subgraph View          |  Evidence Graph Paths:             |
|                                    |  - FunctionA -[CALLS]-> FunctionB  |
|                                    |                                    |
|         (Cytoscape.js)             |  Affected Files & Tests:           |
|                                    |  - [x] main.py (Risk: High)        |
|                                    |  - [x] test_main.py (Risk: High)   |
|                                    |                                    |
|                                    |  Confidence: High (92%)            |
|                                    |                                    |
+------------------------------------+------------------------------------+
| Legend: [File: Gray] [Func: Teal] [Class: Purple] [Dev: Amber] [Test: Green] |
+-------------------------------------------------------------------------+
```
