"""
Entrypoint script for the RDT Docker container.
Waits for Neo4j and Qdrant to be fully ready, runs the ingestion pipeline,
and then starts the FastAPI server.
"""
import os
import sys
import time
import socket
import subprocess

def wait_for_port(host: str, port: int, timeout: float = 120.0) -> bool:
    """Wait until a TCP port is accepting connections."""
    start_time = time.time()
    while True:
        try:
            with socket.create_connection((host, port), timeout=2.0):
                return True
        except (socket.timeout, ConnectionRefusedError, OSError):
            if time.time() - start_time > timeout:
                print(f"ERROR: Timeout waiting for {host}:{port} after {timeout}s")
                return False
            time.sleep(2.0)


def wait_for_neo4j_bolt(host: str, port: int = 7687, timeout: float = 120.0) -> bool:
    """
    Wait for Neo4j bolt port AND verify it's actually ready to accept queries.
    Neo4j opens the bolt port before it's ready to serve Cypher — we need an
    extra warmup delay after the port becomes reachable.
    """
    if not wait_for_port(host, port, timeout):
        return False
    # Additional warmup: Neo4j needs a few seconds after port opens
    print(f"Neo4j port {port} is open. Waiting 10s for Cypher readiness...")
    time.sleep(10)
    return True


def main():
    neo4j_uri = os.getenv("NEO4J_URI", "")
    neo4j_host = os.getenv("NEO4J_HOST", "localhost")
    neo4j_port = 7687
    qdrant_url = os.getenv("QDRANT_URL", "")
    qdrant_host = os.getenv("QDRANT_HOST", "localhost")
    qdrant_port = int(os.getenv("QDRANT_PORT", "6333"))

    if neo4j_uri.startswith(("neo4j+s://", "neo4j+ssc://", "bolt+s://")):
        print(f"Using cloud Neo4j URI ({neo4j_uri}); skipping local bolt port wait.")
    else:
        print(f"Waiting for Neo4j ({neo4j_host}:{neo4j_port}) to be ready...")
        if not wait_for_neo4j_bolt(neo4j_host, neo4j_port):
            print("FATAL: Neo4j did not become available. Exiting.")
            sys.exit(1)

    if qdrant_url.startswith("https://"):
        print(f"Using cloud Qdrant URL ({qdrant_url}); skipping local port wait.")
    else:
        print(f"Waiting for Qdrant ({qdrant_host}:{qdrant_port}) to be ready...")
        if not wait_for_port(qdrant_host, qdrant_port):
            print("FATAL: Qdrant did not become available. Exiting.")
            sys.exit(1)

    print("Database engines are online. Starting ingestion pipeline...")

    python_exe = sys.executable
    
    # Stage 1: Parse AST
    print("=" * 60)
    print("--- Stage 1: Parse AST from reference/click/src/click ---")
    print("=" * 60)
    subprocess.run([
        python_exe, "scripts/run_parser.py", 
        "--repo-path", "reference/click/src/click", 
        "--output", "docs/ast_entities.json"
    ], check=True)

    # Stage 2: Seed Neo4j graph
    print("=" * 60)
    print("--- Stage 2: Seed Neo4j Graph Database ---")
    print("=" * 60)
    subprocess.run([
        python_exe, "scripts/build_graph.py", 
        "--repo-path", "reference/click"
    ], check=True)

    # Stage 3: Generate and load embeddings
    print("=" * 60)
    print("--- Stage 3: Generate & Load Qdrant Embeddings ---")
    print("=" * 60)
    subprocess.run([
        python_exe, "scripts/run_embedder.py", 
        "--entities-path", "docs/ast_entities.json"
    ], check=True)

    # Stage 4: Validate indices
    print("=" * 60)
    print("--- Stage 4: Validate Index Counts ---")
    print("=" * 60)
    subprocess.run([python_exe, "scripts/validate_index.py"], check=True)

    print("=" * 60)
    print("All indices populated. Starting FastAPI backend server on port 8000...")
    print("=" * 60)
    # Replace the current process with uvicorn
    os.execvp(python_exe, [python_exe, "-m", "uvicorn", "src.api.main:app", "--host", "0.0.0.0", "--port", "8000"])

if __name__ == "__main__":
    main()
