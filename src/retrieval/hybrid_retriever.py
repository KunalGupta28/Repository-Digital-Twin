import uuid
import logging
from typing import List, Dict, Any, Optional
from neo4j import GraphDatabase, Driver
from src.embeddings.embedder import Embedder
from src.embeddings.vector_store import create_qdrant_client

logger = logging.getLogger("RDT.HybridRetriever")

class HybridRetriever:
    """
    Merges semantic vector search (Qdrant) and structural dependency traversals (Neo4j)
    to compile rich engineering code context.
    """

    def __init__(self, qdrant_host: Optional[str], qdrant_port: Optional[int], neo4j_uri: str, neo4j_auth: tuple, model_name: str = "all-MiniLM-L6-v2"):
        self.qdrant_client = create_qdrant_client(host=qdrant_host, port=qdrant_port)
        self.neo4j_driver: Driver = GraphDatabase.driver(neo4j_uri, auth=neo4j_auth)
        self.embedder = Embedder(model_name=model_name)

    def close(self):
        self.neo4j_driver.close()

    def retrieve(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """
        Retrieves matching code entities and parses structural neighbors in Neo4j.
        """
        logger.info("Executing hybrid retrieval for: '%s'", query)
        
        # 1. Generate Query Vector (optional in serverless without HF_TOKEN)
        vector = self.embedder.embed_text(query)

        if vector is None:
            return self._keyword_fallback(query, top_k=top_k)

        # 2. Search Qdrant
        response = self.qdrant_client.query_points(
            collection_name="code_nodes",
            query=vector,
            limit=top_k
        )
        hits = response.points

        logger.info("Qdrant retrieved %d matches.", len(hits))

        retrieved_contexts = []
        with self.neo4j_driver.session() as session:
            for hit in hits:
                payload = hit.payload
                node_id = payload.get("node_id")
                score = hit.score

                # 3. Pull Neo4j neighbors context
                logger.info("Querying Neo4j neighbors context for: %s (score: %.3f)", node_id, score)
                
                cypher = """
                MATCH (f:Function {id: $id})
                OPTIONAL MATCH (caller:Function)-[:CALLS]->(f)
                OPTIONAL MATCH (f)-[:CALLS]->(callee:Function)
                OPTIONAL MATCH (f)-[:DEFINED_IN]->(file:File)
                RETURN f.id AS id,
                       f.name AS name,
                       f.start_line AS start_line,
                       f.end_line AS end_line,
                       collect(DISTINCT caller.id) AS callers,
                       collect(DISTINCT callee.id) AS callees,
                       file.id AS file_path
                """
                
                result = session.run(cypher, id=node_id)
                record = result.single()
                
                if record:
                    context = {
                        "id": record["id"],
                        "name": record["name"],
                        "start_line": record["start_line"],
                        "end_line": record["end_line"],
                        "file_path": record["file_path"],
                        "callers": record["callers"],
                        "callees": record["callees"],
                        "score": score,
                        "body_code": payload.get("body_code", "")
                    }
                    retrieved_contexts.append(context)
                else:
                    # Fallback to vector payload if Neo4j does not have record
                    retrieved_contexts.append({
                        "id": node_id,
                        "name": payload.get("name", ""),
                        "file_path": "",
                        "callers": [],
                        "callees": [],
                        "score": score,
                        "body_code": payload.get("body_code", "")
                    })

        return retrieved_contexts

    def _keyword_fallback(self, query: str, top_k: int = 5) -> List[Dict[str, Any]]:
        """Fallback when embedding inference is unavailable: match Neo4j functions by tokens."""
        import re
        tokens = [t.lower() for t in re.findall(r"[A-Za-z_][A-Za-z0-9_]{2,}", query) if t.lower() not in {"what", "breaks", "change", "when", "this", "that", "with", "from", "the", "and", "for"}]
        if not tokens:
            tokens = ["main"]

        cypher = """
        MATCH (f:Function)
        WHERE any(tok IN $tokens WHERE toLower(f.id) CONTAINS tok OR toLower(f.name) CONTAINS tok)
        OPTIONAL MATCH (caller:Function)-[:CALLS]->(f)
        OPTIONAL MATCH (f)-[:CALLS]->(callee:Function)
        OPTIONAL MATCH (f)-[:DEFINED_IN]->(file:File)
        RETURN f.id AS id,
               f.name AS name,
               f.start_line AS start_line,
               f.end_line AS end_line,
               f.body_code AS body_code,
               collect(DISTINCT caller.id) AS callers,
               collect(DISTINCT callee.id) AS callees,
               file.id AS file_path
        LIMIT $limit
        """
        retrieved_contexts = []
        with self.neo4j_driver.session() as session:
            for record in session.run(cypher, tokens=tokens, limit=top_k):
                retrieved_contexts.append({
                    "id": record["id"],
                    "name": record["name"],
                    "start_line": record["start_line"],
                    "end_line": record["end_line"],
                    "file_path": record["file_path"] or "",
                    "callers": record["callers"],
                    "callees": record["callees"],
                    "score": 0.5,
                    "body_code": record["body_code"] or ""
                })
        return retrieved_contexts
