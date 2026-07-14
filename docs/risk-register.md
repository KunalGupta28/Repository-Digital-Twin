# Project Risk Register

This document tracks engineering risks, execution barriers, and system limitations. Each risk is categorized by probability and impact, with an explicit mitigation strategy and contingency path.

---

## Risk Assessment Matrix

| Risk ID | Description | Probability | Impact | Mitigation Strategy | Contingency Plan |
|---|---|---|---|---|---|
| **RSK-01** | Python dynamic dispatch / metaprogramming call-graph gaps. | High | Medium | Explicitly document dynamic code limitations in the README. Only support static calls and imports for v1. | Fall back to file-level co-change history mining to predict impact where static calls fail. |
| **RSK-02** | High latency on large repositories (>500 files). | Medium | High | Use batch Neo4j transactions via Cypher `UNWIND` queries and utilize local indexing stages to prevent API lockouts. | Add indexing pagination and process files in parallel worker threads. |
| **RSK-03** | Missing dependencies or invalid syntax causing parse failures. | Medium | Medium | Implement robust try-catch blocks in `ast_extractor.py`. Log errors to an isolated parse-failure manifest, and proceed indexing the rest. | Provide a fallback to simple regex-based import parsers if Tree-sitter fails. |
| **RSK-04** | Out-of-Memory (OOM) crashes on Neo4j/Qdrant containers. | Low | High | Configure strict Docker resource CPU/Memory constraints in `docker-compose.yml` to match host boundaries. | Implement persistent database volume storage to recover from restarts without rebuilding indices. |
| **RSK-05** | LLM hallucination of code paths or dependency chains. | High | High | Implement a strict ground-truth confidence gate that rejects responses where hybrid search score is low. | Return raw, un-hallucinated Neo4j graph traversal paths as "direct evidence" when reasoning is blocked. |
| **RSK-06** | Third-party LLM API rate limits or excessive cost. | Medium | Medium | Wrap the reasoning layer behind a local LLM option (e.g., Llama-3/Qwen via local runner) and implement strict local caching. | Use smaller model variants or summarize context chunks before prompting the LLM. |
| **RSK-07** | Neo4j and Qdrant store state sync drift. | Medium | Low | Ensure the Neo4j Node UUID is saved as a metadata field on the Qdrant vector point. Perform clean-slate rebuilds. | Create a script to run checksum counts on node IDs vs vector indices. |

---

## Severity Scale Definitions

* **Probability:**
  * *High:* Expected to occur on almost every repository ingestion run.
  * *Medium:* Expected to occur occasionally, specifically on complex repos.
  * *Low:* Rare infrastructure or engine failure.
* **Impact:**
  * *High:* Blocks the system from running or produces misleading/incorrect analysis.
  * *Medium:* Degrades indexing accuracy or retrieval completeness, but core functions work.
  * *Low:* Slows performance or causes cosmetic dashboard bugs.
