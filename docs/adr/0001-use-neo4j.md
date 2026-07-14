# ADR-0001: Use Neo4j as the Graph Database

## Status
Approved

## Context
The Repository Digital Twin models code repositories as complex dependency graphs containing files, classes, functions, commits, and developers. To support change-impact prediction, the system must navigate multi-hop dependencies (e.g., finding all functions that directly or indirectly call a targeted function, or finding files frequently co-changed in git history).

We considered two primary options:
1. **NetworkX (In-Memory Python Graph Library):**
   * *Pros:* Simple setup, fast execution for small graphs, no external services needed.
   * *Cons:* Non-persistent, hard to share across API/frontend processes, lacks structured query languages, memory-bound.
2. **Neo4j (Graph Database):**
   * *Pros:* Highly optimized for multi-hop graph traversals, persistent storage, standard Cypher query language, enterprise-ready, scale-independent.
   * *Cons:* Requires running an external service, higher initial setup complexity, requires connection pooling management.

## Decision
We will use **Neo4j Community Edition** hosted inside a Docker container for the graph storage layer.

## Consequences

### Positive (Pros)
* **Expressive Queries:** Using Cypher allows us to write concise query templates for complex traversals (e.g., transitive dependencies, ownership metrics) rather than writing custom BFS/DFS search loops in Python.
* **Separation of Concerns:** Separates the indexing state from the API query layer, meaning the backend doesn't have to keep a huge graph object in RAM.
* **Batch Inserts:** Cypher's `UNWIND` clause enables extremely fast batch node/edge creation from parsed dictionaries.

### Negative (Cons)
* **Dev Environment Overhead:** Developers must run Neo4j inside Docker, configure port mappings, and configure environment variables.
* **Transaction Management:** Code must handle database connections, session lifetimes, and transaction retries.
