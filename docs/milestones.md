# Phase 1 Success Checklist & Milestones

This document serves as the ground-truth progress tracker for the development of Phase 1 (v1 core). Ensure all items under each milestone are checked off and validated against their completion criteria before moving to the next.

---

## Milestone Tracker Dashboard

| Milestone | Status | Description | Target |
|---|---|---|---|
| M1: Ingestion & AST Extraction | ⚪ Planned | Parse repository files and extract imports, classes, and calls. | Week 1 |
| M2: Git History Mining | ⚪ Planned | Extract commits, authors, and file co-changes. | Week 1 |
| M3: Storage Seeding (Neo4j & Qdrant) | ⚪ Planned | Seed structural facts in Neo4j and code embeddings in Qdrant. | Week 2 |
| M4: Hybrid Retrieval & LLM reasoning | ⚪ Planned | Multi-hop cypher queries merged with vector search + LLM. | Week 2 |
| M5: Evaluation Harness | ⚪ Planned | Precision/recall script run against real commits. | Week 3 |
| M6: Dashboard & Containerization | ⚪ Planned | React + Cytoscape.js interface with Docker Compose setup. | Week 3 |

---

## Detailed Checklists

### [ ] Milestone 1: Ingestion & AST Extraction
* [ ] Setup project configuration and configure Python 3.11 environment.
* [ ] Implement `LanguageParser` interface for clean language-agnostic extensibility.
* [ ] Develop `ast_extractor.py` utilizing `py-tree-sitter`.
* [ ] Write Tree-sitter queries (`.scm`) to extract:
  * [ ] Import statements
  * [ ] Class definitions and inheritance
  * [ ] Function/method signatures and body blocks
* [ ] Implement `entity_builder.py` to compile syntax nodes into normalized dictionary structures.
* [ ] Verify parser correctness on sample Python files with standard and nested functions.

### [ ] Milestone 2: Git History Mining
* [ ] Implement `history_miner.py` using `PyDriller`.
* [ ] Walk the git repository history and extract:
  * [ ] Commit hashes, timestamps, and commit messages.
  * [ ] Author identities (name, email).
  * [ ] List of modified files per commit.
* [ ] Calculate co-change frequencies between files to build weighted `CO_CHANGED_WITH` relationships.
* [ ] Export extracted git history to structured intermediate JSON formats.

### [ ] Milestone 3: Storage Seeding (Neo4j & Qdrant)
* [ ] Configure Neo4j and Qdrant database services inside `docker-compose.yml`.
* [ ] Define the graph schema properties and indices in `src/graph/schema.py`.
* [ ] Implement `graph_builder.py` to write nodes and edges using optimized Cypher `UNWIND` queries.
* [ ] Implement local embedding helper using `bge-small-en-v1.5` under `src/embeddings/embedder.py`.
* [ ] Chunk and embed class/function bodies and load them to Qdrant, referencing the corresponding Neo4j node UUIDs.
* [ ] Verify that storage indices match node counts in the source AST extract.

### [ ] Milestone 4: Hybrid Retrieval & LLM Reasoning
* [ ] Develop reusable Cypher queries under `src/graph/queries.py` for change-impact and dependency paths.
* [ ] Implement `hybrid_retriever.py` to execute:
  * [ ] Structural queries (Neo4j Cypher lookup)
  * [ ] Semantic queries (Qdrant vector similarity)
  * [ ] Merge and deduplicate results based on node context.
* [ ] Implement a generic `LLMClient` wrapper supporting Open-Weights or API models.
* [ ] Build response validation utilizing Pydantic schemas:
  * `{ "answer": str, "evidence": list[str], "affected_files": list[str], "affected_tests": list[str], "risk_score": float, "confidence": float }`
* [ ] Calibrate the confidence gate threshold to intercept low-confidence answers and output a standard disclaimer.

### [ ] Milestone 5: Evaluation Harness
* [ ] Create `eval/ground_truth_commits.json` containing at least 30 historical bug-fix commits.
* [ ] Write `scripts/evaluate_impact.py` to run predictions against the change-impact engine.
* [ ] Calculate precision, recall, F1, and mean reciprocal rank (MRR) metrics comparing predicted impact sets vs actual modified files in the commits.
* [ ] Generate a versioned markdown report under `eval/results/` for validation.

### [ ] Milestone 6: Dashboard & Docker Setup
* [ ] Write `FastAPI` routes in `src/api/routes/` to serve `/index`, `/query`, `/impact`, and `/graph`.
* [ ] Develop the React + TypeScript frontend dashboard inside `/frontend`.
* [ ] Integrate `Cytoscape.js` to visualizes subgraphs within N-hops.
* [ ] Build the query input bar and structured LLM response panel.
* [ ] Configure the final `docker-compose.yml` to orchestrate `api`, `neo4j`, `qdrant`, and `frontend` with one command.
