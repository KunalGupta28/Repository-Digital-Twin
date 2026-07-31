import os
import logging
from typing import Optional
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
    
    // Fetch primary owner of target file or the file itself if n is a File
    WITH n, nFile, caller, callerFile, test, directTest, subClass
    OPTIONAL MATCH (owner:Developer)-[ow:PRIMARY_OWNER_OF]->(targetFile:File)
    WHERE targetFile = nFile OR (targetFile = n AND n:File)
    
    RETURN n.id AS id,
           labels(n)[0] AS type,
           nFile.id AS file_path,
           collect(DISTINCT caller.id) AS callers,
           collect(DISTINCT callerFile.id) AS caller_files,
           collect(DISTINCT test.id) + collect(DISTINCT directTest.id) AS tests,
           collect(DISTINCT subClass.id) AS subclasses,
           owner.name AS primary_owner,
           ow.percentage AS owner_percentage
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
                "confidence": 0.0,
                "primary_owner": "None",
                "owner_percentage": 0.0
            }

        callers = record["callers"]
        caller_files = record["caller_files"]
        tests = record["tests"]
        subclasses = record["subclasses"]
        file_path = record["file_path"]

        # UNCALIBRATED HEURISTIC — not a probability. See docs/confidence-calibration.md
        # Risk score is a relative ordinal indicator of structural exposure.
        # Weights are hand-tuned, not derived from evaluation data.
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
            # UNCALIBRATED HEURISTIC — fixed constant indicating data availability,
            # not answer correctness. See docs/confidence-calibration.md
            "confidence": 0.90 if record["type"] in ["Function", "Class"] else 0.70,
            "primary_owner": record["primary_owner"] if record["primary_owner"] else "None",
            "owner_percentage": record["owner_percentage"] if record["owner_percentage"] else 0.0
        }
    except Exception as e:
        logger.error("Failed to run Cypher impact calculation: %s", e)
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        driver.close()


@router.get("/graph/{node_id:path}")
def get_graph(node_id: str, depth: int = Query(2, ge=1, le=4), commit_hash: Optional[str] = Query(None)):
    """Retrieves subgraph neighborhood formatted as Cytoscape elements."""
    driver = get_neo4j_driver()
    
    # 1. Check time-travel limit if commit_hash is specified
    limit_ts = None
    if commit_hash:
        try:
            with driver.session() as session:
                res = session.run("MATCH (c:Commit {id: $cid}) RETURN c.timestamp AS ts", cid=commit_hash).single()
                if res:
                    limit_ts = res["ts"]
                else:
                    return {"elements": []}
        except Exception as e:
            logger.error("Failed to query commit timestamp for %s: %s", commit_hash, e)
            raise HTTPException(status_code=500, detail=f"Failed to resolve commit: {e}")

    # Query earliest file modification timestamps for time-travel verification
    file_earliest_mods = {}
    commit_timestamps = {}
    if limit_ts:
        try:
            with driver.session() as session:
                res = session.run("MATCH (d:Developer)-[r:MODIFIED]->(f:File) RETURN f.id AS file, min(r.timestamp) AS earliest")
                for rec in res:
                    file_earliest_mods[rec["file"]] = rec["earliest"]
                
                res = session.run("MATCH (c:Commit) RETURN c.id AS cid, c.timestamp AS ts")
                for rec in res:
                    commit_timestamps[rec["cid"]] = rec["ts"]
        except Exception as e:
            logger.warning("Failed to query metadata timestamps for time travel: %s", e)

    # 2. Build Cypher query dynamically based on depth
    base_match = f"MATCH path = (n {{id: $id}})-[r*1..{depth}]-(m)"
    if depth > 2:
        base_match = f"MATCH path = (n {{id: $id}})-[r*1..{depth}]-(m) WITH path LIMIT 150"
    
    cypher = f"""
    {base_match}
    WITH nodes(path) AS ns, relationships(path) AS rs
    UNWIND ns AS node
    OPTIONAL MATCH (owner:Developer)-[ow:PRIMARY_OWNER_OF]->(node)
    RETURN collect(distinct {{
        node: node,
        owner_name: owner.name,
        owner_percentage: ow.percentage
    }}) AS node_details, rs AS rels
    """

    try:
        cyhr_nodes = {}
        cyhr_edges = {}

        with driver.session() as session:
            result = session.run(cypher, id=node_id)
            for record in result:
                # Add nodes
                for detail in record["node_details"]:
                    node = detail["node"]
                    node_id_val = node["id"]
                    labels = list(node.labels)
                    label = labels[0] if labels else "CodeNode"
                    cyhr_nodes[node_id_val] = {
                        "id": node_id_val,
                        "label": node.get("name", node_id_val.split("/")[-1]),
                        "type": label,
                        "primary_owner": detail["owner_name"] if detail["owner_name"] else "None",
                        "owner_percentage": detail["owner_percentage"] if detail["owner_percentage"] else 0.0
                    }
                # Add edges
                for rel in record["rels"]:
                    edge_id = rel.element_id if hasattr(rel, "element_id") else f"{rel.start_node['id']}-{rel.type}-{rel.end_node['id']}"
                    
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
                "type": "CodeNode",
                "primary_owner": "None",
                "owner_percentage": 0.0
            }

        # Convert to Cytoscape formatting with time-travel filtering applied
        elements = []
        filtered_nodes = set()
        
        for n_id, n_data in cyhr_nodes.items():
            keep = True
            if limit_ts:
                ntype = n_data.get("type")
                if ntype in ["File", "Class", "Function"]:
                    file_path = n_id.split("::")[0]
                    earliest = file_earliest_mods.get(file_path)
                    if earliest and earliest > limit_ts:
                        keep = False
                elif ntype == "Commit":
                    ts = commit_timestamps.get(n_id)
                    if ts and ts > limit_ts:
                        keep = False
            
            if keep:
                elements.append({"data": n_data})
                filtered_nodes.add(n_id)
                
        for e_id, e_data in cyhr_edges.items():
            # Keep edge only if both source and target nodes are kept
            if e_data["source"] in filtered_nodes and e_data["target"] in filtered_nodes:
                elements.append({"data": e_data})

        return {"elements": elements}

    except Exception as e:
        logger.error("Failed to fetch Cytoscape subgraph: %s", e)
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        driver.close()


@router.get("/commits")
def get_commits():
    """Retrieves all mined commits from Neo4j in chronological order."""
    driver = get_neo4j_driver()
    cypher = """
    MATCH (c:Commit)
    RETURN c.id AS id, c.message AS message, c.timestamp AS timestamp
    ORDER BY c.timestamp ASC
    """
    try:
        with driver.session() as session:
            result = session.run(cypher)
            commits = []
            for rec in result:
                commits.append({
                    "id": rec["id"],
                    "message": rec["message"],
                    "timestamp": rec["timestamp"]
                })
            return {"commits": commits}
    except Exception as e:
        logger.error("Failed to query commits: %s", e)
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        driver.close()

