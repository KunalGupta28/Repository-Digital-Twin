import os
import uuid
import logging
from typing import List, Dict, Any, Optional
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct

logger = logging.getLogger("RDT.VectorStore")


def create_qdrant_client(host: Optional[str] = None, port: Optional[int] = None) -> QdrantClient:
    """
    Creates a QdrantClient supporting both Qdrant Cloud (QDRANT_URL + QDRANT_API_KEY)
    and local/Docker instances (QDRANT_HOST + QDRANT_PORT).
    """
    qdrant_url = os.getenv("QDRANT_URL")
    qdrant_api_key = os.getenv("QDRANT_API_KEY")
    if qdrant_url:
        return QdrantClient(url=qdrant_url, api_key=qdrant_api_key)

    resolved_host = host or os.getenv("QDRANT_HOST", "localhost")
    resolved_port = port if port is not None else int(os.getenv("QDRANT_PORT", "6333"))
    return QdrantClient(host=resolved_host, port=resolved_port)


class VectorStore:
    """
    Client wrapper for Qdrant vector database operations.
    """

    def __init__(self, host: Optional[str] = None, port: Optional[int] = None):
        self.client = create_qdrant_client(host=host, port=port)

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
