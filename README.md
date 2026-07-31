# Repository Digital Twin

> A software intelligence engine that builds a queryable knowledge graph of a codebase — combining static analysis, git history, and semantic embeddings — to answer change-impact and architecture questions with evidence, not guesses.

![Dashboard Preview Placeholder](docs/images/dashboard_screenshot_placeholder.png)
*(Replace this path with your live dashboard screenshot in the future)*

---

## Use Cases & Problem Statement

### The Problem
When working on large or legacy codebases, developers often ask:
* *If I modify this utility method or command decorator, what else in the system will break?*
* *Which unit tests should I run to cover my changes?*
* *Who owns this module and has the historical context to review my PR?*
* *Why was this function designed this way, and what pull requests or bugs led to its current state?*

Most tools try to answer this by searching text keywords or using LLMs that guess the code relationships. **Repository Digital Twin (RDT)** resolves this by combining structural static analysis, git metadata mining, and vector search into a queryable **Software Knowledge Graph**, providing evidence-backed blast radius maps and design context.

### Core Use Cases
* **Change Impact & Blast Radius Prediction:** Predict all affected classes, functions, files, and corresponding tests when editing a target block.
* **Onboarding & Architectural Exploration:** Instantly view natural-language architectural design rationales and structural caller graphs.
* **Code Ownership & Risk Mapping:** Hash developer modification ratios to identify the primary owner of any file or class.
* **Time-Travel Debugging:** Filter the active knowledge graph dynamically to see code dependencies at any past commit timestamp.

---

## Architecture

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
     (Cypher graph)                     (Semantic embeddings)
            │                                     │
            └──────────────────┬──────────────────┘
                               ▼
                   [ Hybrid Retrieval Engine ]
                   (Graph traversal + vector search)
                               │
                               ▼
                    [ LLM Reasoning Layer ]
                    (Context evaluation & JSON response)
                               │
                               ▼
                     [ FastAPI + React Dashboard ]
```

### Core Components

| Component | Technology | Purpose |
|---|---|---|
| AST Parsing | `tree-sitter` + `.scm` queries | Extract files, classes, functions, imports, calls, inheritance |
| Git History | `PyDriller` | Commits, authorship, co-change frequency |
| Graph Store | `Neo4j 5.18` | Structural relationships — `DEFINED_IN`, `CALLS`, `IMPORTS`, `INHERITS_FROM`, `CO_CHANGED_WITH` |
| Vector Store | `Qdrant v1.10.1` | Semantic code embeddings via `sentence-transformers (all-MiniLM-L6-v2)` |
| Retrieval | Hybrid engine | Merges Cypher multi-hop traversals with vector similarity search |
| Reasoning | LLM (Gemini/OpenAI/Anthropic) | Structured JSON answers with evidence, affected files, risk scores |
| API | `FastAPI` | REST endpoints: `/api/query`, `/api/impact/{node_id}`, `/api/graph/{node_id}`, `/api/index` |
| Dashboard | `React` + `Cytoscape.js` | Interactive subgraph visualization, query panel, evidence display |

### Graph Schema

**Nodes:** `File`, `Class`, `Function`, `Commit`, `Developer`, `PR`, `Issue`, `BugPattern`

**Edges:**
* **Structural:** `DEFINED_IN`, `CALLS`, `IMPORTS`, `INHERITS_FROM`
* **Ownership:** `PRIMARY_OWNER_OF` (Developer -> File)
* **History & Logs:** `MODIFIED` (Developer -> File), `CO_CHANGED_WITH` (File -> File)
* **GitHub Activity:** `BELONGS_TO` (Commit -> PR), `CLOSES` (PR -> Issue), `AUTHORED_PR` (Developer -> PR)
* **Quality & Issues:** `HAS_BUG_PATTERN` (File -> BugPattern)

---

## Quick Start

### Prerequisites

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) installed and running
- (Optional) An LLM API key in `.env` for richer reasoning — the system falls back to a local heuristic if none is provided

### One-command launch

```bash
docker compose up --build
```

This starts four containers:
- **neo4j** — graph database on `localhost:7474` (browser) / `localhost:7687` (bolt)
- **qdrant** — vector database on `localhost:6333`
- **api** — FastAPI backend on `localhost:8000` (auto-indexes the reference repo on first boot)
- **frontend** — React dashboard on `localhost:5173`

### Local development (without Docker)

```bash
# Create and activate virtualenv
python -m venv .venv
.venv\Scripts\activate       # Windows
source .venv/bin/activate    # Linux/macOS

# Install dependencies
pip install -r requirements.txt

# Start Neo4j and Qdrant containers
docker compose up neo4j qdrant -d

# Run the ingestion pipeline
python scripts/run_parser.py --repo-path reference/click/src/click --output docs/ast_entities.json
python scripts/build_graph.py --repo-path reference/click
python scripts/run_embedder.py --entities-path docs/ast_entities.json
python scripts/validate_index.py

# Start the API server
uvicorn src.api.main:app --host 127.0.0.1 --port 8000

# (In another terminal) Start the frontend
cd frontend && npm install && npm run dev
```

### Example queries

```bash
# Ask a natural-language question
curl -X POST http://localhost:8000/api/query \
  -H "Content-Type: application/json" \
  -d '{"question": "What breaks if I change the command decorator?"}'

# Get change impact for a specific function
curl http://localhost:8000/api/impact/reference/click/src/click/core.py::Command.invoke

# Get subgraph visualization data
curl http://localhost:8000/api/graph/reference/click/src/click/core.py::Context
```

---

## Reference Repository

v1 targets [Click](https://github.com/pallets/click) (by Pallets), a well-known Python CLI framework.

- **76 Python files** across source, tests, and examples
- **17 source files** in `src/click/` parsed for the structural graph
- **200 recent commits** mined for authorship and co-change analysis

---

## Evaluation Results

The evaluation harness (`scripts/evaluate_impact.py`) runs change-impact predictions against **40 real historical commits** from Click's git history. Results are reported honestly:

| Metric | Value |
|---|---|
| Evaluated Commits | 40 |
| Average Precision | 0.1700 |
| Average Recall | 0.1900 |
| Average F1 Score | 0.1700 |

These numbers are modest. They reflect the inherent difficulty of predicting change impact from static analysis alone in dynamic languages—dynamic dispatch, test-level coupling, and cross-module side effects are not captured by the current graph. The evaluation harness and full per-commit breakdown are in [`eval/results/evaluation_report.md`](eval/results/evaluation_report.md).

---

## How This Compares to CodeGraph / GitNexus / Sourcegraph

This category is active and well-funded in 2026. CodeGraph, GitNexus, Serena, Understand Anything, and Augment Code's context engine all build some form of code knowledge graph with impact/blast-radius analysis. Sourcegraph and CodeQL cover adjacent ground.

**This project does not claim category novelty.** Its specific angle is:

1. **Depth of evaluation** — a rigorous, ground-truth-based accuracy report (precision/recall against real historical commits) that most of these products don't publish.
2. **Explicit, documented limitations** of static analysis in dynamic languages, rather than an implied claim of completeness.
3. **A single, well-executed language/repo scope** rather than a broad multi-language claim that's shallow everywhere.

---

## Known Limitations

> **This section is required reading.** These are real, structural limitations of the current system, not items on a future roadmap.

### Static analysis cannot see dynamic dispatch
Python's dynamic nature means that calls resolved via `getattr()`, `setattr()`, monkeypatching, metaclass `__init_subclass__`, decorator-generated wrappers, or runtime method resolution order (MRO) are **invisible** to tree-sitter's static AST analysis. The system resolves direct calls and standard `class Foo(Bar)` inheritance only. This is a fundamental limit of the approach, not a bug.

**Practical impact:** If function `A` calls function `B` via `getattr(obj, method_name)()`, the `CALLS` edge from `A` to `B` will not exist in the graph. Impact predictions for `B` will undercount callers.

### Decorator-generated functions are opaque
Click itself makes heavy use of decorators (`@click.command()`, `@click.group()`) that dynamically create `Command` and `Group` objects. The parser sees the decorator application but cannot resolve what callable the decorator produces. This means some structural relationships inside Click are systematically missed.

### Single-repository, single-language scope
v1 processes one Python repository chosen in advance. It does not generalize to arbitrary repositories without re-indexing, and does not support any language other than Python. The parser interface (`ASTExtractor`) is designed for future extensibility, but no second grammar is implemented.

### Confidence and risk scores are uncalibrated heuristics
The `risk_score` and `confidence` fields in API responses are computed from simple, hand-tuned formulas (e.g., caller count → risk contribution). They have **not** been calibrated against the evaluation dataset. They should be interpreted as relative ordinal indicators ("higher means more risk"), not as probabilities. See [`docs/confidence-calibration.md`](docs/confidence-calibration.md) for the exact formulas.

### Impact prediction is a heuristic, not a guarantee
The system predicts which files *might* be affected by a change based on structural graph reachability and historical co-change patterns. It is presented as a risk score with confidence, not a binary "safe/unsafe" verdict. The evaluation results (F1 ≈ 0.22) confirm this is an informative but imperfect signal.

### Test linkage is heuristic
Without explicit `TESTS` edges in the graph (which would require runtime coverage data or naming-convention mapping), test file suggestions are based on filename heuristics (e.g., `core.py` → `tests/test_core.py`). This is a known approximation.

---

## Project Structure

```
Repository Digital Twin/
├── src/
│   ├── parsing/           # Tree-sitter AST extraction & entity building
│   ├── git_history/       # PyDriller commit mining
│   ├── graph/             # Neo4j schema & graph builder
│   ├── embeddings/        # Sentence-transformer embedding & Qdrant loading
│   ├── retrieval/         # Hybrid retrieval engine (graph + vector)
│   ├── reasoning/         # LLM client & structured prompts
│   └── api/               # FastAPI routes
├── scripts/               # CLI tools: parser, graph builder, embedder, evaluator
├── frontend/              # React + Cytoscape.js dashboard
├── tests/                 # Automated test suite
├── eval/                  # Ground-truth commits & evaluation results
├── reference/click/       # Cloned target repository
├── docs/                  # ADRs, roadmap, milestones, risk register
├── docker-compose.yml     # Full stack orchestration
├── Dockerfile             # API container build
└── requirements.txt       # Python dependencies
```

---

## Documentation

- [Product Requirements Document](prd.md) — scope, users, success metrics
- [Phases](phases.md) — phase gates and completion criteria
- [Architecture](architecture.md) — system design and graph schema
- [Engineering Rules](rules.md) — constraints and guardrails
- [Evaluation Plan](docs/evaluation-plan.md) — precision/recall methodology
- [Development Guide](docs/development-guide.md) — setup and CLI reference
- [ADRs](docs/adr/) — Architecture Decision Records (Neo4j, tree-sitter, Python-only scope)

---

## License

This project is for educational and portfolio purposes.
