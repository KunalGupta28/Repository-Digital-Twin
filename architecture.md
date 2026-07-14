# Repository Digital Twin — Architecture

## 1. High-Level System Diagrams

### A. Data Processing & Decoupled Indexing Flow
Rather than executing a single pipeline monolith, the ingestion and indexing process is partitioned into independent execution stages. This simplifies debugging and inspection of intermediate state.

```
                    [ Target Repository ]
                              │
                              ▼
                   1. Parse AST (Tree-sitter)
                   (scripts/run_parser.py)
                              │
                              ▼
                     [ docs/ast_entities.json ]
                              │
            ┌─────────────────┴─────────────────┐
            ▼                                   ▼
  2. Load Graph Database               3. Build Embeddings
  (scripts/build_graph.py)             (scripts/run_embedder.py)
  - Seeds structural nodes             - Generates code vectors
  - Mines Git history (PyDriller)      - References Neo4j node UUIDs
  - Writes to Neo4j database           - Writes to Qdrant vector database
            │                                   │
            └─────────────────┬─────────────────┘
                              ▼
                    4. Validate Index State
                   (scripts/validate_index.py)
```

### B. System Query Sequence Diagram
```mermaid
sequenceDiagram
    actor User
    participant API as FastAPI Backend
    participant Retriever as Hybrid Retriever
    participant Neo4j as Neo4j Graph DB
    participant Qdrant as Qdrant Vector DB
    participant LLM as LLM Reasoning Layer

    User->>API: POST /query { "question": "..." }
    API->>Retriever: query_hybrid(question)
    par Graph Lookup
        Retriever->>Neo4j: Cypher Query (Direct dependency lookup)
        Neo4j-->>Retriever: Graph Paths / Structural Nodes
    and Vector Search
        Retriever->>Qdrant: Similarity Search (Semantic code lookup)
        Qdrant-->>Retriever: Context Code Snippets
    end
    Retriever-->>API: Merged & Ranked Context
    API->>LLM: evaluate_context(question, code_chunks, graph_paths)
    LLM-->>API: JSON Response (answer, evidence, risk_score)
    API-->>User: Structured Answer Response
```

### C. Graph Data Model (Entity Relationships)
```mermaid
erDiagram
    Developer ||--o{ Commit : creates
    Developer ||--o{ File : modified
    Commit ||--|{ File : modifies
    File ||--o{ Class : defines
    File ||--o{ Function : defines
    File ||--o{ File : imports
    Class ||--o{ Class : inherits_from
    Function ||--o{ Function : calls
    Test ||--o{ Function : tests
```

---

## 2. Data Flow Detail

1. **Ingestion.** The target repo is cloned/pulled locally. Every `.py` file is parsed with Tree-sitter into AST entities. Separately, the git log is walked with PyDriller to extract commit metadata (author, timestamp, files touched per commit).
2. **Extraction.** From each AST: file, class, and function nodes are created; import statements become `imports` edges; direct function/method calls become `calls` edges. From git history: `modified_by` edges (developer ➔ file) and `co_changed_with` edges (file ➔ file, weighted by co-occurrence frequency in the same commit) are created.
3. **Graph Construction.** All nodes and edges are batch-written to Neo4j using `UNWIND` Cypher queries. Node and edge schemas are fixed in advance (see Section 5) and do not change mid-build.
4. **Embedding.** Each function/class body is embedded (`bge-small-en-v1.5` locally) and stored in Qdrant, with the payload including the matching Neo4j node UUID so the two stores can be cross-referenced.
5. **Retrieval.** A structural query ("what breaks if I change X") triggers an N-hop Cypher traversal from the target node. A natural-language query triggers vector similarity search in Qdrant. Results are merged and ranked before feeding context to the LLM.
6. **Reasoning.** The merged context (graph paths + relevant code snippets) is passed to the LLM. The LLM returns structured JSON matching the Pydantic schema: `answer`, `evidence`, `affected_files`, `affected_tests`, `risk_score`, `confidence`.

---

## 3. Folder / File Structure

```
repository-digital-twin/
├── docker-compose.yml
├── .env.example
├── requirements.txt
├── prd.md
├── architecture.md
├── rules.md
├── phases.md
├── design.md
│
├── docs/
│   ├── README.md                  # Central index to documentation
│   ├── roadmap.md                 # Multi-phase development roadmap
│   ├── milestones.md              # Success metrics checklist
│   ├── risk-register.md           # Product and execution risks
│   ├── development-guide.md       # Dev environment setup instructions
│   ├── evaluation-plan.md         # Harness strategy and metrics
│   └── adr/                       # Architectural Decision Records
│       ├── 0001-use-neo4j.md
│       ├── 0002-use-tree-sitter.md
│       └── 0003-python-only-v1.md
│
├── src/
│   ├── parsing/
│   │   ├── ast_extractor.py       # tree-sitter parsing (Python)
│   │   └── entity_builder.py      # AST ➔ node/edge dicts, pre-graph
│   │
│   ├── git_history/
│   │   └── history_miner.py       # PyDriller-based commit/author extraction
│   │
│   ├── graph/
│   │   ├── schema.py              # node labels, edge types, properties
│   │   ├── graph_builder.py       # batch Cypher inserts
│   │   └── queries.py             # reusable Cypher query templates
│   │
│   ├── embeddings/
│   │   ├── embedder.py            # local embedding model wrapper
│   │   └── vector_store.py        # Qdrant client wrapper
│   │
│   ├── retrieval/
│   │   └── hybrid_retriever.py    # merges graph traversal + vector search
│   │
│   ├── reasoning/
│   │   ├── llm_client.py          # swappable LLM abstraction
│   │   └── prompts.py             # structured-output prompt templates
│   │
│   ├── api/
│   │   ├── main.py                # FastAPI app
│   │   └── routes/
│   │       ├── index.py           # POST /index
│   │       ├── query.py           # POST /query
│   │       └── impact.py          # GET /impact/{node_id}
│   │
│   └── config.py                  # env-driven configuration
│
├── scripts/
│   ├── run_parser.py              # CLI Step 1: Parse AST to intermediate JSON
│   ├── build_graph.py             # CLI Step 2: Seed Neo4j & parse Git history
│   ├── run_embedder.py            # CLI Step 3: Embed entities to Qdrant
│   ├── validate_index.py          # CLI Step 4: Validate database and index counts
│   └── evaluate_impact.py         # Ground-truth evaluation harness
│
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── GraphView.tsx      # Cytoscape.js wrapper
│   │   │   ├── ImpactReport.tsx   # structured answer display
│   │   │   └── QueryBar.tsx
│   │   └── App.tsx
│   └── package.json
│
├── tests/
│   ├── test_parsing.py
│   ├── test_graph_builder.py
│   └── test_evaluation_harness.py
│
└── eval/
    ├── ground_truth_commits.json  # historical validation commits
    └── results/                   # precision/recall reports per run
```

---

## 4. Technology Stack Summary

| Layer | Technology | Rationale |
|---|---|---|
| Language | Python 3.11+ | Best ecosystem fit for parsing, ML, and graph tooling |
| Parsing | Tree-sitter (`py-tree-sitter`) | Pluggable language grammars; resilient to malformed code |
| Git Mining | PyDriller | Clean API to walk repo commit history |
| Graph Database | Neo4j Community Edition (Docker) | Dynamic multi-hop Cypher queries for impact analysis |
| Embedding Model | `bge-small-en-v1.5` (local) | Fast local inference; zero cost during execution |
| Vector Store | Qdrant (Docker) | Production-ready metadata filtering and fast vector retrieval |
| Backend | FastAPI | High-performance async support and Pydantic validation |
| LLM | API-backed LLM | Swappable client abstraction |
| Frontend | React + TypeScript | Standard, modular UI development |
| Graph UI | Cytoscape.js | Scales to hundreds of nodes with advanced layout algorithms |
| Containers | Docker Compose | One-command setup for Neo4j, Qdrant, backend, and frontend |

---

## 5. Graph Schema Reference

### Node Labels
`Repository`, `File`, `Class`, `Function`, `Developer`, `Commit`, `Test`

### Edge Types
* `(File)-[:IMPORTS]->(File)`
* `(Function)-[:CALLS]->(Function)`
* `(Class)-[:INHERITS_FROM]->(Class)`
* `(Function)-[:DEFINED_IN]->(File)`
* `(Class)-[:DEFINED_IN]->(File)`
* `(Developer)-[:MODIFIED {timestamp, commit_id}]->(File)`
* `(File)-[:CO_CHANGED_WITH {weight}]->(File)`
* `(Test)-[:TESTS]->(Function)`
