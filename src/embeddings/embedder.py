import logging
from typing import List
from sentence_transformers import SentenceTransformer

logger = logging.getLogger("RDT.Embedder")

class Embedder:
    """
    Wraps local SentenceTransformers model to generate text embeddings.
    """

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        logger.info("Initializing SentenceTransformers model: %s...", model_name)
        self.model = SentenceTransformer(model_name)
        logger.info("Model loaded successfully.")

    def embed_text(self, text: str) -> List[float]:
        """Generates embedding vector for a single string."""
        return self.model.encode(text).tolist()

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """Generates embedding vectors for a list of strings."""
        if not texts:
            return []
        return self.model.encode(texts).tolist()
