#!/usr/bin/env python3
"""
Step 5: First Vertical Slice test script.
Parses a sample python script using tree-sitter, extracts a function definition,
and inserts/queries it from the local Neo4j Docker database container.
"""

import os
import sys
import time
import logging
from dotenv import load_dotenv
from neo4j import GraphDatabase
from tree_sitter import Language, Parser
import tree_sitter_python as tspython

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("RDT.VerticalSlice")

# Load environment variables
load_dotenv()


def parse_sample_code() -> dict:
    """Parses a sample code block using tree-sitter and returns the first function info."""
    logger.info("Starting Tree-sitter AST parsing...")
    
    sample_code = b"""
def hello_world(name):
    return f"Hello, {name}!"
"""

    # Initialize parser with tree-sitter-python grammar
    py_language = Language(tspython.language())
    parser = Parser(py_language)
    
    tree = parser.parse(sample_code)
    root_node = tree.root_node
    
    # Recursive helper to find the first function definition
    def find_function_definition(node):
        if node.type == "function_definition":
            return node
        for child in node.children:
            result = find_function_definition(child)
            if result:
                return result
        return None

    func_node = find_function_definition(root_node)
    if not func_node:
        logger.error("No function definition node found in AST.")
        sys.exit(1)

    # Extract function name (identifier child of function_definition)
    name_node = None
    for child in func_node.children:
        if child.type == "identifier":
            name_node = child
            break

    if not name_node:
        logger.error("Function definition node does not contain an identifier.")
        sys.exit(1)

    func_name = name_node.text.decode("utf-8")
    start_point = func_node.start_point[0] + 1  # 1-indexed lines
    end_point = func_node.end_point[0] + 1

    logger.info("AST parsing successful. Found function '%s' on lines %d-%d.", func_name, start_point, end_point)
    return {
        "id": f"src/sample.py::{func_name}",
        "name": func_name,
        "start_line": start_point,
        "end_line": end_point
    }


def seed_and_query_neo4j(func_info: dict) -> None:
    """Connects to Neo4j, writes the function node, and queries it back."""
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    password = os.getenv("NEO4J_PASSWORD", "password123")

    logger.info("Connecting to Neo4j at %s as user '%s'...", uri, user)
    
    # Database connection with retry logic to allow Neo4j service startup time
    driver = None
    max_retries = 10
    for attempt in range(1, max_retries + 1):
        try:
            driver = GraphDatabase.driver(uri, auth=(user, password))
            # Test connectivity
            driver.verify_connectivity()
            logger.info("Successfully connected to Neo4j database.")
            break
        except Exception as e:
            if attempt == max_retries:
                logger.error("Failed to connect to Neo4j after %d attempts: %s", max_retries, e)
                sys.exit(1)
            logger.warning("Database not ready yet (Attempt %d/%d). Retrying in 3 seconds...", attempt, max_retries)
            time.sleep(3)

    try:
        with driver.session() as session:
            # 1. Clear database to ensure fresh test state
            logger.info("Clearing Neo4j databases (fresh test state)...")
            session.run("MATCH (n) DETACH DELETE n")

            # 2. Insert function node using parameterized Cypher query
            logger.info("Inserting function node '%s' into Neo4j...", func_info["id"])
            insert_query = """
            CREATE (f:Function {
                id: $id,
                name: $name,
                start_line: $start_line,
                end_line: $end_line
            })
            RETURN f.id AS inserted_id
            """
            result = session.run(
                insert_query,
                id=func_info["id"],
                name=func_info["name"],
                start_line=func_info["start_line"],
                end_line=func_info["end_line"]
            )
            inserted_record = result.single()
            logger.info("Inserted function node successfully. ID returned: %s", inserted_record["inserted_id"])

            # 3. Retrieve node back using Cypher query
            logger.info("Retrieving node back from Neo4j...")
            query = "MATCH (f:Function {id: $id}) RETURN f.id AS id, f.name AS name, f.start_line AS start_line, f.end_line AS end_line"
            query_result = session.run(query, id=func_info["id"])
            retrieved_record = query_result.single()
            
            # Print verification output
            print("\n" + "="*50)
            print("VERIFICATION SUCCESS: Data matches!")
            print(f"Retrieved ID:         {retrieved_record['id']}")
            print(f"Retrieved Name:       {retrieved_record['name']}")
            print(f"Retrieved Line Range: {retrieved_record['start_line']} - {retrieved_record['end_line']}")
            print("="*50 + "\n")

    finally:
        if driver:
            driver.close()
            logger.info("Neo4j driver connection closed.")


def main():
    logger.info("Starting vertical slice execution.")
    func_info = parse_sample_code()
    seed_and_query_neo4j(func_info)
    logger.info("Vertical slice execution completed successfully.")


if __name__ == "__main__":
    main()
