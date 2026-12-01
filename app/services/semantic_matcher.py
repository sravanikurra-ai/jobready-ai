"""Semantic matching with ChromaDB (optional).

For each requirement, find the resume line with the closest MEANING.
Everything runs locally: the embedding model is downloaded once, then used offline.
If chromadb or the model is unavailable, best_matches returns None and the
scorer falls back to exact keyword matching.
"""

import logging
import uuid
from dataclasses import dataclass
from functools import lru_cache

logger = logging.getLogger("jobready.semantic")

MAX_LINES = 200
MAX_CHARS = 500


@dataclass(frozen=True)
class Match:
    requirement: str
    resume_line: str
    similarity: float  # 0..1, higher = closer meaning


@lru_cache
def _client():
    import chromadb

    return chromadb.EphemeralClient()  # in-memory: nothing is written to disk


@lru_cache
def _embedder():
    from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

    return DefaultEmbeddingFunction()  # downloads the small model on first use


def best_matches(requirements: list[str], resume_lines: list[str]) -> list[Match] | None:
    lines = [ln[:MAX_CHARS] for ln in dict.fromkeys(resume_lines)][:MAX_LINES]
    reqs = [r[:MAX_CHARS] for r in requirements]
    if not lines or not reqs:
        return None

    name = f"resume_{uuid.uuid4().hex}"  # unique, so concurrent requests never collide
    try:
        client = _client()
        collection = client.create_collection(
            name=name, embedding_function=_embedder(), metadata={"hnsw:space": "cosine"}
        )
        try:
            collection.add(ids=[f"line{i}" for i in range(len(lines))], documents=lines)
            result = collection.query(query_texts=reqs, n_results=1)
        finally:
            client.delete_collection(name)  # resume text does not linger in memory
        return [
            Match(
                requirement=req,
                resume_line=result["documents"][i][0],
                similarity=round(max(0.0, min(1.0, 1.0 - result["distances"][i][0])), 3),
            )
            for i, req in enumerate(reqs)
        ]
    except Exception:
        logger.warning("Semantic matching unavailable; using exact matching only", exc_info=True)
        return None