from __future__ import annotations
from pathlib import Path
from typing import Any
import chromadb
from sentence_transformers import SentenceTransformer

ROOT = Path(__file__).resolve().parents[3]
CHROMA_DIR = ROOT / "data/chroma_knowledge"
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
DEFAULT_THRESHOLD = 0.35

_model: SentenceTransformer | None = None

def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
    return _model

def search_knowledge(query: str, k: int = 5, min_score: float = DEFAULT_THRESHOLD) -> dict[str, Any]:
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    col = client.get_or_create_collection(name="nexsus_knowledge", metadata={"hnsw:space": "cosine"})
    if col.count() == 0:
        return {"status": "insufficient_support", "top_score": 0.0, "passages": []}
    q_emb = _get_model().encode([query], normalize_embeddings=True).tolist()
    res = col.query(query_embeddings=q_emb, n_results=min(k, col.count()), include=["documents", "metadatas", "distances"])
    passages = []
    for doc, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0]):
        score = max(0.0, min(1.0, 1.0 - float(dist)))
        passages.append({"text": doc, "relevance_score": round(score, 4), "metadata": meta})
    top_score = passages[0]["relevance_score"] if passages else 0.0
    kept = [p for p in passages if p["relevance_score"] >= min_score]
    if not kept:
        return {"status": "insufficient_support", "top_score": top_score, "passages": []}
    return {"status": "ok", "top_score": top_score, "passages": kept}
