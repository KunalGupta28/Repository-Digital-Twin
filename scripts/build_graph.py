#!/usr/bin/env python3
"""
Step 2 of the Ingestion Pipeline: Graph Database Seeder.
Parses all code files, mines git commit logs, resolves dependency relationships,
and batch-inserts nodes and edges into Neo4j using UNWIND Cypher templates.
"""

import os
import sys
import logging
import argparse
from dotenv import load_dotenv

# Ensure workspace root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.parsing.ast_extractor import ASTExtractor
from src.parsing.entity_builder import EntityBuilder
from src.git_history.history_miner import HistoryMiner
from src.graph.graph_builder import GraphBuilder

# Load environments
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("RDT.GraphSeederCLI")


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Seed repository structural and git metadata into Neo4j.")
    parser.add_argument("--repo-path", type=str, default="reference/click", help="Path to local repository.")
    parser.add_argument("--max-commits", type=int, default=200, help="Maximum number of commits to mine.")
    return parser.parse_args()


def main() -> None:
    args = parse_arguments()
    workspace_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    
    repo_path = os.path.abspath(args.repo_path)
    if not os.path.exists(repo_path):
        logger.error("Repository path '%s' does not exist.", repo_path)
        sys.exit(1)

    logger.info("Initializing AST Parsing and Ingestion for: %s", repo_path)
    
    # 1. AST Parsing
    extractor = ASTExtractor()
    all_nodes = []
    all_edges = []

    # Walk directory to parse source and test python files
    parsed_files_count = 0
    for root, _, files in os.walk(repo_path):
        # Skip local virtualenvs or hidden folders
        if ".venv" in root or ".git" in root or "__pycache__" in root:
            continue
        for file in files:
            if file.endswith(".py"):
                file_path = os.path.join(root, file)
                try:
                    raw_data = extractor.parse_file(file_path)
                    entities = EntityBuilder.build_entities(raw_data, workspace_root)
                    all_nodes.extend(entities["nodes"])
                    all_edges.extend(entities["edges"])
                    parsed_files_count += 1
                except Exception as e:
                    logger.warning("Skipping parse error in %s: %s", file_path, e)

    logger.info("Parsed %d Python files. Generated %d code nodes, %d code relationships.", 
                parsed_files_count, len(all_nodes), len(all_edges))

    # 2. Mining Git logs
    logger.info("Mining git history using PyDriller...")
    miner = HistoryMiner(repo_path)
    git_data = miner.mine_history(max_commits=args.max_commits)
    logger.info("Mined %d commits, %d developer profiles, %d modifications, %d co-changes.",
                len(git_data["commits"]), len(git_data["developers"]), len(git_data["modifications"]), len(git_data["co_changes"]))

    # 3. Connection and Loading into Neo4j
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    pw = os.getenv("NEO4J_PASSWORD", "password123")

    logger.info("Connecting to Neo4j instance at: %s", uri)
    try:
        builder = GraphBuilder(uri, auth=(user, pw))
    except Exception as e:
        logger.error("Failed to connect to Neo4j database: %s", e)
        sys.exit(1)

    try:
        # Clear database to build clean-slate index
        builder.clear_database()

        # A. Insert Code Nodes
        file_nodes = [n for n in all_nodes if n["type"] == "File"]
        class_nodes = [n for n in all_nodes if n["type"] == "Class"]
        func_nodes = [n for n in all_nodes if n["type"] == "Function"]

        builder.batch_insert_nodes("File", file_nodes)
        builder.batch_insert_nodes("Class", class_nodes)
        builder.batch_insert_nodes("Function", func_nodes)

        # B. Insert Git Nodes
        commit_nodes = [
            {
                "id": c["commit_id"],
                "properties": {
                    "commit_id": c["commit_id"],
                    "timestamp": c["timestamp"],
                    "message": c["message"],
                    "author_email": c["author_email"]
                }
            }
            for c in git_data["commits"]
        ]
        dev_nodes = [
            {
                "id": d["email"],
                "properties": {
                    "name": d["name"],
                    "email": d["email"]
                }
            }
            for d in git_data["developers"]
        ]
        builder.batch_insert_nodes("Commit", commit_nodes)
        builder.batch_insert_nodes("Developer", dev_nodes)

        # C. Resolve potential external Class/Function nodes references to prevent broken links
        external_class_ids = set()
        for e in all_edges:
            if e["tgt_id"].startswith("external::"):
                external_class_ids.add(e["tgt_id"])
        
        external_nodes = [
            {
                "id": ext_id,
                "properties": {"name": ext_id.split("::")[-1], "is_external": True}
            }
            for ext_id in external_class_ids
        ]
        builder.batch_insert_nodes("Class", external_nodes)

        # D. Insert Code Relationships
        # Group relationships by type for UNWIND batch insertion
        class_ids = {c["id"] for c in class_nodes}
        func_ids = {f["id"] for f in func_nodes}
        
        defined_in_class_edges = [e for e in all_edges if e["type"] == "DEFINED_IN" and e["src_id"] in class_ids]
        defined_in_func_edges = [e for e in all_edges if e["type"] == "DEFINED_IN" and e["src_id"] in func_ids]

        builder.batch_insert_edges("DEFINED_IN", "Class", "File", defined_in_class_edges)
        builder.batch_insert_edges("DEFINED_IN", "Function", "File", defined_in_func_edges)
        
        imports_edges = [e for e in all_edges if e["type"] == "IMPORTS"]
        builder.batch_insert_edges("IMPORTS", "File", "File", imports_edges)

        calls_edges = [e for e in all_edges if e["type"] == "CALLS"]
        builder.batch_insert_edges("CALLS", "Function", "Function", calls_edges)

        inherits_edges = [e for e in all_edges if e["type"] == "INHERITS_FROM"]
        builder.batch_insert_edges("INHERITS_FROM", "Class", "Class", inherits_edges)

        # E. Insert Git Relationships
        # Developer modified file
        mod_edges = [
            {
                "src_id": mod["email"],
                "tgt_id": mod["file_path"],
                "properties": {
                    "timestamp": mod["timestamp"],
                    "commit_id": mod["commit_id"]
                }
            }
            for mod in git_data["modifications"]
        ]
        builder.batch_insert_edges("MODIFIED", "Developer", "File", mod_edges)

        # File co-changed with file
        co_change_edges = [
            {
                "src_id": c["file_a"],
                "tgt_id": c["file_b"],
                "properties": {"weight": c["weight"]}
            }
            for c in git_data["co_changes"]
        ]
        builder.batch_insert_edges("CO_CHANGED_WITH", "File", "File", co_change_edges)

        logger.info("Neo4j database seeding successfully completed.")

    finally:
        builder.close()


if __name__ == "__main__":
    main()
