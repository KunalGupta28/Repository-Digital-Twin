import os
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from src.retrieval.hybrid_retriever import HybridRetriever
from src.reasoning.llm_client import LLMClient

router = APIRouter()

class QueryRequest(BaseModel):
    question: str


@router.post("/query")
def run_query(payload: QueryRequest):
    """Executes a hybrid semantic/structural search query and runs LLM reasoning."""
    if not payload.question.strip():
        raise HTTPException(status_code=400, detail="Question string cannot be empty.")

    qdrant_host = os.getenv("QDRANT_HOST", "localhost")
    qdrant_port = int(os.getenv("QDRANT_PORT", "6333"))
    neo4j_uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
    neo4j_user = os.getenv("NEO4J_USER", "neo4j")
    neo4j_pw = os.getenv("NEO4J_PASSWORD", "password123")

    try:
        retriever = HybridRetriever(
            qdrant_host=qdrant_host,
            qdrant_port=qdrant_port,
            neo4j_uri=neo4j_uri,
            neo4j_auth=(neo4j_user, neo4j_pw)
        )
        llm = LLMClient()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to connect to database engines: {e}")

    try:
        # Retrieve top 5 matching context items
        contexts = retriever.retrieve(payload.question, top_k=5)
        # Reason using LLM client
        response = llm.query(payload.question, contexts)
        return response
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Retrieval/Reasoning failure: {e}")
    finally:
        retriever.close()
