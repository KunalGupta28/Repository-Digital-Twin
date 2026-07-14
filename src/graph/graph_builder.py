import logging
from typing import List, Dict, Any
from neo4j import GraphDatabase, Driver

logger = logging.getLogger("RDT.GraphBuilder")

class GraphBuilder:
    """
    Handles bulk seeding of nodes and relationships in Neo4j using Cypher UNWIND.
    """

    def __init__(self, uri: str, auth: tuple):
        self.driver: Driver = GraphDatabase.driver(uri, auth=auth)
        self.driver.verify_connectivity()

    def close(self):
        self.driver.close()

    def clear_database(self):
        """Clears all nodes and relationships from the database."""
        logger.info("Clearing database nodes and edges...")
        with self.driver.session() as session:
            session.run("MATCH (n) DETACH DELETE n")

    def batch_insert_nodes(self, label: str, nodes: List[Dict[str, Any]]):
        """
        Inserts a batch of nodes of a specific label using Cypher UNWIND.
        """
        if not nodes:
            return

        logger.info("Inserting batch of %d nodes for label :%s", len(nodes), label)
        
        # Prepare batch parameters
        batch = []
        for n in nodes:
            batch.append({
                "id": n["id"],
                "properties": n.get("properties", {})
            })

        query = f"""
        UNWIND $batch AS row
        MERGE (n:{label} {{id: row.id}})
        SET n += row.properties
        """

        with self.driver.session() as session:
            session.run(query, batch=batch)

    def batch_insert_edges(self, edge_type: str, src_label: str, tgt_label: str, edges: List[Dict[str, Any]]):
        """
        Inserts a batch of relationships of a specific type using Cypher UNWIND.
        """
        if not edges:
            return

        logger.info("Inserting batch of %d edges for relationship -[:%s]->", len(edges), edge_type)

        batch = []
        for e in edges:
            batch.append({
                "src_id": e["src_id"],
                "tgt_id": e["tgt_id"],
                "properties": e.get("properties", {})
            })

        # Dynamically define labels in Cypher for maximum speed index matching
        query = f"""
        UNWIND $batch AS row
        MATCH (src:{src_label} {{id: row.src_id}})
        MATCH (tgt:{tgt_label} {{id: row.tgt_id}})
        MERGE (src)-[r:{edge_type}]->(tgt)
        SET r += row.properties
        """

        with self.driver.session() as session:
            session.run(query, batch=batch)
