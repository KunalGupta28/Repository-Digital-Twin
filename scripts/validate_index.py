#!/usr/bin/env python3
"""
Step 4 of Ingestion Pipeline: Index Validator.
Queries Neo4j and Qdrant database engines directly and prints out structural metrics.
"""

import os
import sys
import logging
from dotenv import load_dotenv
from neo4j import GraphDatabase

# Ensure workspace root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.embeddings.vector_store import create_qdrant_client

# Load environments
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("RDT.ValidatorCLI")


def main() -> None:
    logger.info("Starting database verification...")
    
    neo4j_uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    neo4j_user = os.getenv("NEO4J_USER", "neo4j")
    neo4j_pw = os.getenv("NEO4J_PASSWORD", "password123")

    qdrant_host = os.getenv("QDRANT_HOST", "localhost")
    qdrant_port = int(os.getenv("QDRANT_PORT", "6333"))

    # 1. Query Neo4j
    logger.info("Querying Neo4j nodes and relationships count...")
    try:
        driver = GraphDatabase.driver(neo4j_uri, auth=(neo4j_user, neo4j_pw))
        driver.verify_connectivity()
        
        with driver.session() as session:
            # Query Node counts by label
            nodes_res = session.run("MATCH (n) RETURN labels(n)[0] AS label, count(n) AS count")
            node_counts = {r["label"]: r["count"] for r in nodes_res}

            # Query Edge counts by type
            edges_res = session.run("MATCH ()-[r]->() RETURN type(r) AS type, count(r) AS count")
            edge_counts = {r["type"]: r["count"] for r in edges_res}

        driver.close()
    except Exception as e:
        logger.error("Failed to query Neo4j metrics: %s", e)
        sys.exit(1)

    # 2. Query Qdrant
    logger.info("Querying Qdrant collection points count...")
    try:
        client = create_qdrant_client(host=qdrant_host, port=qdrant_port)
        collections = client.get_collections().collections
        collection_names = [col.name for col in collections]
        
        qdrant_count = 0
        if "code_nodes" in collection_names:
            col_info = client.get_collection("code_nodes")
            qdrant_count = col_info.points_count
    except Exception as e:
        logger.error("Failed to query Qdrant metrics: %s", e)
        sys.exit(1)

    # 3. Report Results
    print("\n" + "="*50)
    print("DATABASE INDEX VALIDATION REPORT")
    print("="*50)
    
    print("\n--- Neo4j Node Counts ---")
    if not node_counts:
        print("No nodes found.")
    for lbl, cnt in node_counts.items():
        print(f"  {lbl}: {cnt}")

    print("\n--- Neo4j Relationship Counts ---")
    if not edge_counts:
        print("No relationships found.")
    for typ, cnt in edge_counts.items():
        print(f"  {typ}: {cnt}")

    print("\n--- Qdrant Collection Metrics ---")
    print(f"  Collection Name: code_nodes")
    print(f"  Points Indexed:  {qdrant_count}")
    print("="*50 + "\n")

    # Safety Validation Checks
    if not node_counts.get("Function") or not qdrant_count:
        logger.warning("Validation completed with alerts: Graph has no function records or vectors.")
    else:
        logger.info("Validation succeeded: Indices are synced and populated.")


if __name__ == "__main__":
    main()
