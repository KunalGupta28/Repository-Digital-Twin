#!/usr/bin/env python3
"""
Evaluation Harness: scripts/evaluate_impact.py.
Iterates over commits in eval/ground_truth_commits.json, queries the change-impact API
(or queries Neo4j directly as fallback), and calculates Precision, Recall, and F1 metrics.
"""

import os
import sys
import json
import logging
import argparse
import requests
from dotenv import load_dotenv
from neo4j import GraphDatabase

# Ensure workspace root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

# Load environments
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("RDT.Evaluator")


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Evaluate predicted change blast radius against git history.")
    parser.add_argument("--dataset", type=str, default="eval/ground_truth_commits.json",
                        help="Path to evaluation dataset JSON.")
    parser.add_argument("--output-report", type=str, default="eval/results/evaluation_report.md",
                        help="Path to save evaluation markdown report.")
    return parser.parse_args()


def query_impact(node_id: str) -> dict:
    """Tries to query FastAPI backend impact endpoint; falls back to direct Neo4j query if offline."""
    url = f"http://localhost:8000/api/impact/{node_id}"
    try:
        res = requests.get(url, timeout=3)
        if res.status_code == 200:
            return res.json()
    except Exception:
        # Fallback to direct Neo4j session query
        pass

    # Direct Neo4j query fallback
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    pw = os.getenv("NEO4J_PASSWORD", "password123")

    try:
        driver = GraphDatabase.driver(uri, auth=(user, pw))
        cypher = """
        MATCH (n {id: $id})
        OPTIONAL MATCH (caller:Function)-[:CALLS*1..3]->(n)
        OPTIONAL MATCH (n)-[:DEFINED_IN]->(nFile:File)
        OPTIONAL MATCH (caller)-[:DEFINED_IN]->(callerFile:File)
        OPTIONAL MATCH (test:Test)-[:TESTS]->(caller)
        OPTIONAL MATCH (directTest:Test)-[:TESTS]->(n)
        RETURN n.id AS id,
               nFile.id AS file_path,
               collect(DISTINCT callerFile.id) AS caller_files,
               collect(DISTINCT test.id) + collect(DISTINCT directTest.id) AS tests
        """
        with driver.session() as session:
            res = session.run(cypher, id=node_id)
            rec = res.single()
            if rec and rec["id"]:
                affected_files = [rec["file_path"]] if rec["file_path"] else []
                for f in rec["caller_files"]:
                    if f and f not in affected_files:
                        affected_files.append(f)
                
                # Format response
                return {
                    "id": node_id,
                    "affected_files": affected_files,
                    "affected_tests": list(set(rec["tests"]))
                }
        driver.close()
    except Exception as e:
        logger.error("Failed direct Neo4j evaluation query: %s", e)

    return {"id": node_id, "affected_files": [], "affected_tests": []}


def main() -> None:
    args = parse_arguments()
    
    dataset_path = os.path.abspath(args.dataset)
    if not os.path.exists(dataset_path):
        logger.error("Dataset not found at: %s", dataset_path)
        sys.exit(1)

    try:
        with open(dataset_path, "r", encoding="utf-8") as f:
            commits = json.load(f)
    except Exception as e:
        logger.error("Failed to load dataset JSON: %s", e)
        sys.exit(1)

    logger.info("Loaded %d ground-truth commits. Initiating evaluation...", len(commits))

    total_precision = 0.0
    total_recall = 0.0
    total_f1 = 0.0
    evaluated_count = 0

    results_rows = []

    for idx, commit in enumerate(commits):
        commit_id = commit["commit_id"]
        # Set actual modification files
        # Normalize: E.g., src/click/core.py -> reference/click/src/click/core.py
        actual_files = set(commit["src_files"] + commit["test_files"])
        actual_files = {f"reference/click/{f.replace('reference/click/', '')}" for f in actual_files}

        # Try to resolve changed function to fully qualified ID
        changed_funcs = commit["changed_functions"]
        if not changed_funcs:
            continue
        
        # Build first target candidate node ID
        primary_func = changed_funcs[0]
        # Check source file containing it
        src_file = commit["src_files"][0] if commit["src_files"] else ""
        src_file_normalized = f"reference/click/{src_file.replace('reference/click/', '')}"
        
        # E.g., reference/click/src/click/core.py::style
        # In click core, it could be a class or function.
        # Fallback to direct function ID format
        node_id = f"{src_file_normalized}::{primary_func}"

        # Query impact API
        pred_data = query_impact(node_id)
        
        # Combine predicted files and tests
        predicted_files = set(pred_data.get("affected_files", []) + pred_data.get("affected_tests", []))
        predicted_files = {f.replace("\\", "/") for f in predicted_files if f}

        # Calculate metrics
        intersection = predicted_files.intersection(actual_files)
        
        precision = len(intersection) / len(predicted_files) if predicted_files else 0.0
        recall = len(intersection) / len(actual_files) if actual_files else 0.0
        f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0

        total_precision += precision
        total_recall += recall
        total_f1 += f1
        evaluated_count += 1

        results_rows.append(
            f"| {commit_id} | {primary_func} | {len(actual_files)} | {len(predicted_files)} | {precision:.2f} | {recall:.2f} | {f1:.2f} |"
        )

    # Calculate overall averages
    avg_precision = total_precision / evaluated_count if evaluated_count else 0.0
    avg_recall = total_recall / evaluated_count if evaluated_count else 0.0
    avg_f1 = total_f1 / evaluated_count if evaluated_count else 0.0

    logger.info("Evaluation complete. Avg Precision: %.2f, Avg Recall: %.2f, Avg F1: %.2f", 
                avg_precision, avg_recall, avg_f1)

    # Save Markdown report
    report_path = os.path.abspath(args.output_report)
    os.makedirs(os.path.dirname(report_path), exist_ok=True)

    report_content = f"""# Repository Digital Twin — Ingestion Evaluation Report

This report compiles the change blast radius precision/recall statistics verified against real Git history commits.

## Summary Metrics
- **Evaluated Commits:** {evaluated_count}
- **Average Precision:** {avg_precision:.4f}
- **Average Recall:** {avg_recall:.4f}
- **Average F1-Score:** {avg_f1:.4f}

---

## Detailed Evaluation Run Table

| Commit ID | Target Entrypoint | Actual Changed | Predicted | Precision | Recall | F1-Score |
|---|---|---|---|---|---|---|
"""
    report_content += "\n".join(results_rows)
    report_content += "\n"

    try:
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(report_content)
        logger.info("Saved evaluation markdown report to: %s", report_path)
    except IOError as e:
        logger.error("Failed to write report to %s: %s", report_path, e)


if __name__ == "__main__":
    main()
