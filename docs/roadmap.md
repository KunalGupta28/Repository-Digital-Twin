# Repository Digital Twin — Feature Roadmap

This document outlines the evolutionary steps of the **Repository Digital Twin (RDT)**. The project is split into three strict phases to prevent scope creep and ensure maximum focus on engineering precision, evaluation depth, and system stability.

---

## Phase-Level Progression Timeline

```
 [PHASE 1: Core Walking Skeleton]   ➔   [PHASE 2: Architectural Depth]   ➔   [PHASE 3: Enterprise Scale]
 ├── Python-only AST parsing            ├── Code ownership mining            ├── Multi-language (tree-sitter)
 ├── Git history parsing (PyDriller)    ├── PR & issue linking (GitHub API)  ├── Multi-repository linkage
 ├── Neo4j schema + batch insertions    ├── Architecture summarizations      ├── CI/CD gating / checks
 ├── Qdrant hybrid retrieval            ├── Historical bug patterns          ├── IDE extensions (VS Code)
 └── Rigorous impact evaluation         └── Advanced dashboard overlays       └── Tech-debt / circular-dep checks
```

---

## Detailed Roadmap

### Phase 1: Core Walking Skeleton (Current Goal)
The objective of Phase 1 is to construct a fully functional, end-to-end "walking skeleton" of the platform targeting a single reference Python repository (50–300 files). 

* **Goal 1: Static AST Parsing & Code Extraction**
  * Parse `.py` files using Tree-sitter.
  * Extract structural entities (Files, Classes, Functions, Imports, direct Call relationships).
* **Goal 2: Git History Integration**
  * Use PyDriller to parse commits, extract author timestamps, and calculate file co-change weightings.
* **Goal 3: Storage Layer Seeding**
  * Seed Neo4j utilizing optimized batch Cypher `UNWIND` queries.
  * Embed function and class bodies locally via `bge-small-en-v1.5` and insert into Qdrant.
* **Goal 4: Hybrid Query Engine**
  * Implement an API to merge structural queries (Cypher multi-hop traversals) with semantic queries (Vector similarity).
* **Goal 5: LLM Reasoning & Confidence Gating**
  * Prompt the LLM using retrieved context, returning structured JSON response schemas and blocking answers with confidence metrics under the threshold.
* **Goal 6: Local Validation & GUI**
  * Verify predictions against the evaluation harness.
  * Display results via a Cytoscape.js canvas showing relationships and risk ratings.

---

### Phase 2: Architectural Depth (Post-v1)
Once Phase 1 metrics (precision, recall, indexing speeds) are validated on real data, RDT will extend its capabilities to trace non-code context:

* **PR and Issue Association**
  * Connect to the GitHub API to ingest merged Pull Requests and issue threads.
  * Link commit nodes to the issues they resolved and the PR discussions explaining *why* a particular implementation was chosen.
* **Code Ownership & Historical Hotspots**
  * Identify principal code owners based on historical commits (retaining authorship depth).
  * Layer ownership overlays on the graph view to assist tech leads in identifying single-developer dependencies.
* **Natural-Language Architecture Documentation**
  * Use the LLM to generate plain-language architectural design records (ADRs) explaining a file or module's role based on its graph placement and dependencies.

---

### Phase 3: Enterprise Scale (Optional Stretch)
Phase 3 is geared toward productionization and tool ecosystem integration:

* **Multi-Language Parsing**
  * Add Tree-sitter parsers for TypeScript, Go, or Java.
* **Multi-Repository Analysis**
  * Extend the graph database schema to links across service boundaries (e.g., API consumers calling providers in microservices).
* **CI/CD Gating**
  * Create a GitHub Action that queries RDT on incoming PRs to alert reviewers of high-risk changes or breaking modifications.
* **IDE Extension**
  * Build a VS Code extension that displays the blast radius of the current function directly in the editor margin or hover card.
