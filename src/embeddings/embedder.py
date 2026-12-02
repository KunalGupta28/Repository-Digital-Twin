import os
import logging
from typing import List, Optional
import requests

logger = logging.getLogger("RDT.Embedder")


class Embedder:
    """
    Generates text embeddings using local SentenceTransformers when installed,
    or Hugging Face Inference API when HF_TOKEN is configured in serverless environments.
    """

    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self.model_name = model_name
        self.hf_token = os.getenv("HF_TOKEN")
        self.model = None

        if not os.getenv("USE_HF_EMBEDDING_API"):
            try:
                from sentence_transformers import SentenceTransformer
                logger.info("Initializing SentenceTransformers model: %s...", model_name)
                self.model = SentenceTransformer(model_name)
                logger.info("Model loaded successfully.")
                return
            except ImportError:
                logger.info("sentence_transformers not installed; using API/fallback mode.")

    def _embed_via_hf_api(self, text: str) -> Optional[List[float]]:
        if not self.hf_token:
            return None
        url = f"https://router.huggingface.co/hf-inference/models/sentence-transformers/{self.model_name}/pipeline/feature-extraction"
        headers = {"Authorization": f"Bearer {self.hf_token}"}
        try:
            res = requests.post(url, headers=headers, json={"inputs": text}, timeout=15)
            if res.status_code == 200:
                data = res.json()
                if isinstance(data, list) and data and isinstance(data[0], list):
                    return data[0]
                if isinstance(data, list):
                    return data
            logger.warning("HF embedding API returned %s: %s", res.status_code, res.text[:200])
        except Exception as e:
            logger.warning("HF embedding API request failed: %s", e)
        return None

    def embed_text(self, text: str) -> Optional[List[float]]:
        """Generates embedding vector for a single string, or None if unavailable."""
        if self.model is not None:
            return self.model.encode(text).tolist()
        return self._embed_via_hf_api(text)

    def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """Generates embedding vectors for a list of strings."""
        if not texts:
            return []
        if self.model is not None:
            return self.model.encode(texts).tolist()
        vectors = []
        for t in texts:
            vec = self._embed_via_hf_api(t)
            if vec is None:
                raise RuntimeError("No local SentenceTransformer or working HF_TOKEN available for batch embedding.")
            vectors.append(vec)
        return vectors
