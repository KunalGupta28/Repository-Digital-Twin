# System Evaluation Plan

This document defines the methodology, metrics, and procedures for measuring the performance and accuracy of the **Repository Digital Twin**. Rather than relying on qualitative "vibes," the platform's utility is backed by quantitative benchmark evaluations.

---

## 1. Evaluation Domains & Metrics

We evaluate three core areas: **Change Impact Prediction**, **Hybrid Retrieval Quality**, and **System Performance**.

### Domain A: Change Impact Prediction
This measures how accurately the system predicts the blast radius (affected files/functions/tests) of a code change compared to historical reality.

* **Ground-Truth Source:** A set of at least 30 real historical commits from the reference repository (typically bug fixes or refactoring commits that modified multiple files).
* **Test Input:** The modified entrypoint node (e.g., a function or class modified in the commit).
* **Target Output:** The set of other files/functions changed in the same commit, or the test files executed in verification.
* **Metrics:**
  * **Precision:** The ratio of correctly predicted affected files to total predicted affected files.
    $$\text{Precision} = \frac{|P \cap A|}{|P|}$$
  * **Recall:** The ratio of correctly predicted affected files to actual modified files in the commit.
    $$\text{Recall} = \frac{|P \cap A|}{|A|}$$
  * **F1-Score:** The harmonic mean of precision and recall.
    $$\text{F1} = 2 \cdot \frac{\text{Precision} \cdot \text{Recall}}{\text{Precision} + \text{Recall}}$$
  *(Where $P$ is the set of predicted affected nodes, and $A$ is the actual modified nodes).*

---

### Domain B: Hybrid Retrieval Quality
This measures how well the semantic vector search + structural graph query engine retrieves the exact relevant files and code blocks for a set of natural language engineering questions.

* **Ground-Truth Source:** A hand-labeled query set (20–50 questions) mapping sample developer questions to the exact source files containing the answer.
* **Metrics:**
  * **Precision@K (typically K=5):** The proportion of retrieved nodes in the top $K$ results that are relevant.
  * **Recall@K:** The proportion of relevant nodes retrieved in the top $K$ results.
  * **Mean Reciprocal Rank (MRR):** Evaluates where the first correct answer appears in the returned rankings.
    $$\text{MRR} = \frac{1}{|Q|} \sum_{i=1}^{|Q|} \frac{1}{\text{rank}_i}$$
  *(Where $\text{rank}_i$ is the rank of the first relevant document for query $i$).*

---

### Domain C: System Performance
Measures system resource footprints and latency.

| Performance Metric | Definition | Target for v1 |
|---|---|---|
| **Indexing Speed** | Total elapsed time to run parser, build graph, and generate embeddings. | Dependent on host system; documented. |
| **Query Latency** | Time from search execution to LLM response output. | < 5s for structural queries, < 15s for reasoned LLM queries. |
| **Container Footprint** | Peak RAM and CPU usage of Neo4j and Qdrant containers. | Neo4j < 1.5GB RAM, Qdrant < 500MB RAM. |

---

## 2. Evaluation Workflow & Automation

All evaluations are automated using a CLI utility script to prevent cherry-picked results.

### Commit Set Schema (`eval/ground_truth_commits.json`)
```json
[
  {
    "commit_id": "a9f24c08",
    "description": "Fix token validation timeout in auth module",
    "changed_entrypoint": "src/auth/validator.py::validate_token",
    "expected_affected_files": [
      "src/auth/validator.py",
      "src/auth/router.py",
      "tests/test_auth.py"
    ]
  }
]
```

### Running the Evaluation Harness
1. Run the system indexer to build the graph and vector databases.
2. Execute the evaluation script:
   ```bash
   python scripts/evaluate_impact.py --dataset eval/ground_truth_commits.json --output eval/results/run_v1.json
   ```
3. The script will query the `/impact` endpoint for each entrypoint, compare outputs with the expected lists, and output a detailed markdown report detailing:
   * Overall Precision, Recall, and F1.
   * Execution duration per query.
   * Specific failure details (False Positives, False Negatives) to trace call-graph gaps.
