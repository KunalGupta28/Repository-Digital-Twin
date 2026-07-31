#!/usr/bin/env python3
"""
Step 2 of the Ingestion Pipeline: Graph Database Seeder.
Parses all code files, mines git commit logs, resolves dependency relationships,
and batch-inserts nodes and edges into Neo4j using UNWIND Cypher templates.
"""

import os
import sys
import re
import json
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

    # 2.5 Ingest GitHub PRs and Issues
    logger.info("Ingesting GitHub PR and Issue metadata...")
    github_metadata_path = os.path.join(workspace_root, "docs", "github_metadata.json")
    from src.git_history.github_miner import GitHubMiner
    gh_miner = GitHubMiner(args.repo_path)
    gh_miner.mine_github_metadata(git_data["commits"], github_metadata_path)

    # Load the ingested metadata
    try:
        with open(github_metadata_path, "r", encoding="utf-8") as f:
            gh_data = json.load(f)
    except Exception as e:
        logger.warning("Could not read github metadata file: %s. Using default empty.", e)
        gh_data = {"prs": [], "issues": []}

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

        # B. Insert Git & GitHub Nodes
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

        # Ingest PR and Issue nodes
        pr_nodes = [
            {
                "id": pr["pr_id"],
                "properties": {
                    "pr_id": pr["pr_id"],
                    "title": pr["title"],
                    "body": pr["body"],
                    "merged_at": pr["merged_at"],
                    "url": pr["url"]
                }
            }
            for pr in gh_data.get("prs", [])
        ]
        issue_nodes = [
            {
                "id": issue["issue_id"],
                "properties": {
                    "issue_id": issue["issue_id"],
                    "title": issue["title"],
                    "body": issue["body"],
                    "state": issue["state"],
                    "url": issue["url"]
                }
            }
            for issue in gh_data.get("issues", [])
        ]
        builder.batch_insert_nodes("PR", pr_nodes)
        builder.batch_insert_nodes("Issue", issue_nodes)

        # C. Scan for Bug Patterns in Commits
        bug_pattern_nodes = []
        bug_matches_by_commit = {}  # commit_id -> bug_id
        bug_keywords_regex = re.compile(r"\b(fix|bug|issue|crash|close|prevent)\b", re.IGNORECASE)

        for c in git_data["commits"]:
            commit_id = c["commit_id"]
            msg = c["message"]
            if bug_keywords_regex.search(msg):
                bug_id = f"bug-{commit_id}"
                bug_pattern_nodes.append({
                    "id": bug_id,
                    "properties": {
                        "bug_id": bug_id,
                        "message": msg,
                        "commit_id": commit_id
                    }
                })
                bug_matches_by_commit[commit_id] = bug_id
        
        builder.batch_insert_nodes("BugPattern", bug_pattern_nodes)

        # D. Resolve potential external Class/Function nodes references to prevent broken links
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

        # E. Insert Code Relationships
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

        # F. Insert Git & GitHub Relationships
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

        # Compute and insert Code Ownership
        from collections import defaultdict
        file_ownership = defaultdict(lambda: defaultdict(int))
        for mod in git_data["modifications"]:
            email = mod["email"]
            file_path = mod["file_path"]
            file_ownership[file_path][email] += 1

        primary_owner_edges = []
        for file_path, devs in file_ownership.items():
            total_edits = sum(devs.values())
            primary_email = max(devs, key=devs.get)
            primary_edits = devs[primary_email]
            percentage = round(primary_edits / total_edits, 2)
            primary_owner_edges.append({
                "src_id": primary_email,
                "tgt_id": file_path,
                "properties": {
                    "commits_count": primary_edits,
                    "percentage": percentage
                }
            })
        builder.batch_insert_edges("PRIMARY_OWNER_OF", "Developer", "File", primary_owner_edges)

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

        # Commit belongs to PR
        belongs_to_edges = [
            {
                "src_id": pr["commit_hash"],
                "tgt_id": pr["pr_id"]
            }
            for pr in gh_data.get("prs", [])
            if pr.get("commit_hash")
        ]
        builder.batch_insert_edges("BELONGS_TO", "Commit", "PR", belongs_to_edges)

        # PR closes Issue
        closes_edges = []
        for pr in gh_data.get("prs", []):
            for issue_id in pr.get("closed_issues", []):
                closes_edges.append({
                    "src_id": pr["pr_id"],
                    "tgt_id": issue_id
                })
        builder.batch_insert_edges("CLOSES", "PR", "Issue", closes_edges)

        # Developer authored PR
        authored_pr_batch = [
            {
                "author_username": pr["author"],
                "pr_id": pr["pr_id"]
            }
            for pr in gh_data.get("prs", [])
        ]
        if authored_pr_batch:
            query = """
            UNWIND $batch AS row
            MATCH (pr:PR {id: row.pr_id})
            OPTIONAL MATCH (d:Developer)
            WHERE toLower(d.name) = toLower(row.author_username) 
               OR split(d.email, '@')[0] = toLower(row.author_username)
            WITH pr, d
            WHERE d IS NOT NULL
            MERGE (d)-[:AUTHORED_PR]->(pr)
            """
            with builder.driver.session() as session:
                session.run(query, batch=authored_pr_batch)

        # File has bug pattern
        has_bug_pattern_edges = []
        for mod in git_data["modifications"]:
            cid = mod["commit_id"]
            if cid in bug_matches_by_commit:
                has_bug_pattern_edges.append({
                    "src_id": mod["file_path"],
                    "tgt_id": bug_matches_by_commit[cid]
                })
        builder.batch_insert_edges("HAS_BUG_PATTERN", "File", "BugPattern", has_bug_pattern_edges)

        logger.info("Neo4j database seeding successfully completed.")

    finally:
        builder.close()


if __name__ == "__main__":
    main()
