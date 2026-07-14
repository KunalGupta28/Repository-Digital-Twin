import os
import logging
from fastapi import APIRouter, HTTPException, Query
from neo4j import GraphDatabase, Driver

router = APIRouter()
logger = logging.getLogger("RDT.ImpactAPI")


def get_neo4j_driver() -> Driver:
    uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    user = os.getenv("NEO4J_USER", "neo4j")
    pw = os.getenv("NEO4J_PASSWORD", "password123")
    return GraphDatabase.driver(uri, auth=(user, pw))


@router.get("/impact/{node_id:path}")
def get_impact(node_id: str):
    """Calculates predicted change blast radius and risk metrics for a code node."""
    driver = get_neo4j_driver()
    
    cypher = """
    MATCH (n {id: $id})
    OPTIONAL MATCH path = (caller:Function)-[:CALLS*1..3]->(n)
    OPTIONAL MATCH (n)-[:DEFINED_IN]->(nFile:File)
    OPTIONAL MATCH (caller)-[:DEFINED_IN]->(callerFile:File)
    OPTIONAL MATCH (test:Test)-[:TESTS]->(caller)
    OPTIONAL MATCH (directTest:Test)-[:TESTS]->(n)
    OPTIONAL MATCH (subClass:Class)-[:INHERITS_FROM]->(n)
    RETURN n.id AS id,
           labels(n)[0] AS type,
           nFile.id AS file_path,
           collect(DISTINCT caller.id) AS callers,
           collect(DISTINCT callerFile.id) AS caller_files,
           collect(DISTINCT test.id) + collect(DISTINCT directTest.id) AS tests,
           collect(DISTINCT subClass.id) AS subclasses
    """

    try:
        with driver.session() as session:
            result = session.run(cypher, id=node_id)
            record = result.single()

        if not record or not record["id"]:
            # If not indexed yet, return empty fallback
            return {
                "id": node_id,
                "affected_functions": [],
                "affected_files": [],
                "affected_tests": [],
                "risk_score": 0.0,
                "confidence": 0.0
            }

        callers = record["callers"]
        caller_files = record["caller_files"]
        tests = record["tests"]
        subclasses = record["subclasses"]
        file_path = record["file_path"]

        # Calculate risk score dynamically
        risk = 0.1
        if len(callers) > 0:
            risk += min(0.15 * len(callers), 0.5)
        if len(subclasses) > 0:
            risk += min(0.1 * len(subclasses), 0.3)
        if file_path:
            risk += 0.1

        # Collect affected files
        affected_files = [file_path] if file_path else []
        for f in caller_files:
            if f and f not in affected_files:
                affected_files.append(f)

        # Mock test runner check: link pytest files
        affected_tests = list(set(tests))
        if not affected_tests and file_path:
            # Fallback heuristic test linkage if no static TESTS edge exists
            base_name = os.path.basename(file_path).replace(".py", "")
            test_candidate = f"tests/test_{base_name}.py"
            affected_tests.append(test_candidate)

        return {
            "id": node_id,
            "type": record["type"],
            "affected_functions": callers,
            "affected_files": affected_files,
            "affected_tests": affected_tests,
            "risk_score": round(min(risk, 1.0), 2),
            "confidence": 0.90 if record["type"] in ["Function", "Class"] else 0.70
        }
    except Exception as e:
        logger.error("Failed to run Cypher impact calculation: %s", e)
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        driver.close()


@router.get("/graph/{node_id:path}")
def get_graph(node_id: str, depth: int = Query(2, ge=1, le=4)):
    """Retrieves subgraph neighborhood formatted as Cytoscape elements."""
    driver = get_neo4j_driver()
    
    # Query N-hop paths in any direction
    cypher = """
    MATCH path = (n {id: $id})-[r*1..2]-(m)
    RETURN nodes(path) AS nodes, relationships(path) AS rels
    """
    # E.g. limit depth dynamically. For v1, we run 1..2 hops to keep layout compact.
    if depth > 2:
        cypher = f"MATCH path = (n {{id: $id}})-[r*1..{depth}]-(m) RETURN nodes(path) AS nodes, relationships(path) AS rels LIMIT 150"

    try:
        cyhr_nodes = {}
        cyhr_edges = {}

        with driver.session() as session:
            result = session.run(cypher, id=node_id)
            for record in result:
                # Add nodes
                for node in record["nodes"]:
                    node_id_val = node["id"]
                    labels = list(node.labels)
                    label = labels[0] if labels else "CodeNode"
                    cyhr_nodes[node_id_val] = {
                        "id": node_id_val,
                        "label": node.get("name", node_id_val.split("/")[-1]),
                        "type": label
                    }
                # Add edges
                for rel in record["rels"]:
                    edge_id = rel.element_id if hasattr(rel, "element_id") else f"{rel.start_node['id']}-{rel.type}-{rel.end_node['id']}"
                    
                    # Neo4j python driver 5+ uses start_node / end_node objects or element IDs
                    # We fetch start/end IDs directly from properties or labels
                    start_id = rel.nodes[0]["id"]
                    end_id = rel.nodes[1]["id"]
                    cyhr_edges[edge_id] = {
                        "id": edge_id,
                        "source": start_id,
                        "target": end_id,
                        "label": rel.type
                    }

        # If query returned nothing, return just the target node
        if not cyhr_nodes:
            cyhr_nodes[node_id] = {
                "id": node_id,
                "label": node_id.split("/")[-1],
                "type": "CodeNode"
            }

        # Convert to Cytoscape formatting
        elements = []
        for n_id, n_data in cyhr_nodes.items():
            elements.append({"data": n_data})
        for e_id, e_data in cyhr_edges.items():
            elements.append({"data": e_data})

        return {"elements": elements}

    except Exception as e:
        logger.error("Failed to fetch Cytoscape subgraph: %s", e)
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        driver.close()
