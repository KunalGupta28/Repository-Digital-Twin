# Local Development Guide

This document details instructions for setting up, running, and debugging the **Repository Digital Twin (RDT)** platform locally.

---

## 1. Prerequisites & Environment Setup

### Environment Requirements
* Python 3.11+
* Docker & Docker Compose
* Node.js v18+ (for frontend dashboard development)

### Step 1: Clone and Setup Virtual Environment
Create a virtual environment to manage dependencies:
```bash
python -m venv .venv
# On Windows PowerShell:
.venv\Scripts\Activate.ps1
# On Linux/macOS:
source .venv/bin/activate
```

### Step 2: Install Python Dependencies
```bash
pip install -r requirements.txt
```

### Step 3: Configure Environment Variables
Copy the `.env.example` file and configure it:
```bash
cp .env.example .env
```
Ensure configurations are added:
* `NEO4J_URI=bolt://localhost:7687`
* `NEO4J_USER=neo4j`
* `NEO4J_PASSWORD=your_secure_password`
* `QDRANT_HOST=localhost`
* `QDRANT_PORT=6333`
* `LLM_API_KEY=your_api_key_here`

---

## 2. Running the Infrastructure Services

RDT depends on Neo4j (graph) and Qdrant (vectors). Boot these up using Docker Compose:
```bash
# Start Neo4j and Qdrant in the background
docker compose up -d neo4j qdrant
```
* **Neo4j Browser:** Access at `http://localhost:7474` (Credentials: `neo4j` / configured password).
* **Qdrant Dashboard:** Access at `http://localhost:6333/dashboard`.

---

## 3. The Decoupled Indexing Pipeline

To facilitate debugging, intermediate inspection, and state isolation, the indexing pipeline is separated into independent execution stages. Avoid running a single monolithic script.

```
[Target Codebase] ➔ [scripts/run_parser.py] ➔ Output: docs/ast_entities.json
                          │
                          ▼
                  [scripts/build_graph.py] ➔ Seeds Neo4j DB
                          │
                          ▼
                  [scripts/run_embedder.py] ➔ Seeds Qdrant Vector Index
                          │
                          ▼
                  [scripts/validate_index.py] ➔ Verifies data integrity
```

### Stage 1: Parse Repository Code
Parse the codebase files using Tree-sitter and output intermediate JSON representations of functions, imports, and relationships:
```bash
python scripts/run_parser.py --repo-path /path/to/target/repo --output docs/ast_entities.json
```
* **Verify:** Check the generated `docs/ast_entities.json` to inspect nodes and edges without involving database connections.

### Stage 2: Seed the Graph Database
Insert the parsed AST data and parsed Git history (mined on-the-fly) into Neo4j using batch transactions:
```bash
python scripts/build_graph.py --entities-path docs/ast_entities.json --repo-path /path/to/target/repo
```
* **Verify:** Open the Neo4j Browser at `http://localhost:7474` and execute Cypher checks:
  ```cypher
  MATCH (n) RETURN count(n);
  ```

### Stage 3: Generate Code Embeddings
Generate vector embeddings of function and class bodies and upsert them to Qdrant:
```bash
python scripts/run_embedder.py --entities-path docs/ast_entities.json
```
* **Verify:** Open the Qdrant Dashboard to confirm the collection contains populated vector records.

### Stage 4: Run Index Integrity Validator
Verify database counts, check for broken references (e.g. Neo4j node IDs pointing to missing Qdrant vectors), and confirm general indices:
```bash
python scripts/validate_index.py
```

---

## 4. Running the Web Application

### Backend API
FastAPI serves the retrieval and reasoning queries:
```bash
# Run server with hot-reload
uvicorn src.api.main:app --reload --port 8000
```
* **Interactive OpenAPI Docs:** Visit `http://localhost:8000/docs` to test endpoints manually.

### Frontend Dashboard
To run the dashboard locally:
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.
