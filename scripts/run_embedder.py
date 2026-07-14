#!/usr/bin/env python3
"""
Step 3 of the Ingestion Pipeline: Embedding Generator.
Loads parsed AST entities, chunks/embeds function code blocks locally,
and uploads vectors to Qdrant.
"""

import os
import sys
import json
import logging
import argparse
from dotenv import load_dotenv

# Ensure workspace root is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from src.embeddings.embedder import Embedder
from src.embeddings.vector_store import VectorStore

# Load environments
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("RDT.EmbedderCLI")


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Embed code bodies and upload to Qdrant.")
    parser.add_argument("--entities-path", type=str, default="docs/ast_entities.json",
                        help="Path to parsed AST entities JSON.")
    parser.add_argument("--model-name", type=str, default="all-MiniLM-L6-v2",
                        help="Name of local SentenceTransformers model.")
    return parser.parse_args()


def main() -> None:
    args = parse_arguments()
    
    entities_path = os.path.abspath(args.entities_path)
    if not os.path.exists(entities_path):
        logger.error("Parsed entities file '%s' not found. Please run parser first.", entities_path)
        sys.exit(1)

    try:
        with open(entities_path, "r", encoding="utf-8") as f:
            all_entities = json.load(f)
    except Exception as e:
        logger.error("Failed to load entities JSON: %s", e)
        sys.exit(1)

    # Filter Function nodes with non-empty body code
    embed_candidates = []
    for ent in all_entities:
        if ent["type"] in ["Function", "Class"]:
            # Retrieve body code or construct fallback context
            body_code = ent["properties"].get("body_code", "")
            name = ent["properties"].get("name", "")
            if body_code or name:
                embed_candidates.append(ent)

    if not embed_candidates:
        logger.info("No candidates found to embed.")
        sys.exit(0)

    logger.info("Found %d candidate entities to embed.", len(embed_candidates))

    # Initialize Embedder and VectorStore
    host = os.getenv("QDRANT_HOST", "localhost")
    port = int(os.getenv("QDRANT_PORT", "6333"))

    try:
        embedder = Embedder(model_name=args.model_name)
        store = VectorStore(host=host, port=port)
    except Exception as e:
        logger.error("Initialization failed: %s", e)
        sys.exit(1)

    # Generate collection
    store.recreate_collection("code_nodes", size=384)

    # Embed and upsert in chunks
    chunk_size = 64
    for i in range(0, len(embed_candidates), chunk_size):
        chunk = embed_candidates[i:i + chunk_size]
        
        texts = []
        for ent in chunk:
            name = ent["properties"].get("name", "")
            parent = ent["properties"].get("parent_class", "")
            body = ent["properties"].get("body_code", "")
            
            # Format text with structural metadata context for rich semantic retrieval
            context = f"name: {name}\n"
            if parent:
                context += f"class: {parent}\n"
            context += f"code:\n{body}"
            texts.append(context)

        logger.info("Encoding chunk %d/%d (size %d)...", (i // chunk_size) + 1, (len(embed_candidates) - 1) // chunk_size + 1, len(chunk))
        vectors = embedder.embed_batch(texts)
        store.upsert_entities("code_nodes", chunk, vectors)

    logger.info("Successfully generated and uploaded all embeddings to Qdrant.")


if __name__ == "__main__":
    main()
