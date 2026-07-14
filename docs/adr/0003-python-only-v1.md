# ADR-0003: Restrict Phase 1 Scope to Python

## Status
Approved

## Context
While the ultimate vision of the Repository Digital Twin is to parse multi-language codebases (e.g., frontend React, backend Python/Go API, SQL database), attempting to support multiple languages from the start introduces massive complexity:
* Setting up and compiling multiple Tree-sitter grammars.
* Resolving cross-language boundary linkages (e.g., API calls from typescript frontend to Python backend endpoints).
* Resolving unique namespace rules, scoping behaviors, and test runner configurations across different runtimes.

To deliver a working, high-quality prototype (the "walking skeleton") that has a verified ground-truth evaluation, we must minimize early integration surface area.

## Decision
We will restrict Phase 1 (v1 core) to **Python-only** repositories. The pipeline will parse exclusively `.py` files, inspect Python import paths, and trace Python test files.

## Consequences

### Positive (Pros)
* **Execution Focus:** Allows us to focus on building the hybrid retrieval algorithm and the Neo4j/Qdrant integration instead of spent cycles debugging grammar configurations.
* **Stable Evaluation:** Simplifies writing the ground-truth evaluation harness (`scripts/evaluate_impact.py`) since we can target standard Python repositories with a single test framework (e.g., `pytest`).
* **Lower Setup Barriers:** Developers only need a Python environment and standard Docker containers to test the complete pipeline.

### Negative (Cons)
* **Limited Scope:** The v1 system will not be able to trace impact across language boundaries or analyze polyglot systems.
* **Mocked Boundaries:** External interfaces (like database calls or HTTP API calls) must be modeled as simple leaf nodes without internal traversal logic.
