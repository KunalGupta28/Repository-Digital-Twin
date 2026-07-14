import uuid
import logging
from typing import List, Dict, Any
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

logger = logging.getLogger("RDT.VectorStore")

class VectorStore:
    """
    Client wrapper for Qdrant vector database operations.
    """

    def __init__(self, host: str, port: int):
        self.client = QdrantClient(host=host, port=port)

    def recreate_collection(self, collection_name: str, size: int = 384):
        """Creates or clears a collection with the specified vector dimensions."""
        logger.info("Recreating Qdrant collection: %s with size %d", collection_name, size)
        self.client.recreate_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(size=size, distance=Distance.COSINE)
        )

    def upsert_entities(self, collection_name: str, entities: List[Dict[str, Any]], vectors: List[List[float]]):
        """
        Batch uploads text vectors and payloads to Qdrant.
        Converts text string IDs to deterministic UUIDs.
        """
        if not entities:
            return

        points = []
        for ent, vec in zip(entities, vectors):
            node_id = ent["id"]
            # Generate deterministic UUID from node string ID
            point_uuid = str(uuid.uuid5(uuid.NAMESPACE_DNS, node_id))
            
            payload = {
                "node_id": node_id,
                "type": ent["type"],
                "name": ent["properties"].get("name", ""),
                "body_code": ent["properties"].get("body_code", "")
            }

            points.append(PointStruct(
                id=point_uuid,
                vector=vec,
                payload=payload
            ))

        logger.info("Upserting %d points into collection '%s'...", len(points), collection_name)
        self.client.upsert(
            collection_name=collection_name,
            points=points
        )
