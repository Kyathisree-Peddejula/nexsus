from __future__ import annotations
import hashlib, json, re
from pathlib import Path
import chromadb
from sentence_transformers import SentenceTransformer

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "docs/knowledge/manifest.json"
CHROMA_DIR = ROOT / "data/chroma_knowledge"
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

def chunk_markdown(doc_id: str, text: str) -> list[tuple[str, str, str]]:
    section = "Overview"
    sec_idx = 0
    out: list[tuple[str, str, str]] = []
    buf: list[str] = []
    def flush() -> None:
        nonlocal sec_idx
        body = "\n\n".join(p.strip() for p in buf if p.strip())
        if not body:
            return
        for c_idx, start in enumerate(range(0, len(body), 650)):
            part = body[start:start + 750].strip()
            if part:
                cid = f"{doc_id}::s{sec_idx}::c{c_idx}"
                out.append((cid, section, part))
        sec_idx += 1
    for line in text.splitlines():
        m = re.match(r"^(#{1,3})\s+(.+)$", line)
        if m:
            flush()
            buf = []
            section = m.group(2).strip()
        elif line.strip() == "":
            if buf and buf[-1] != "":
                buf.append("")
        else:
            if not buf or buf[-1] == "":
                buf.append(line)
            else:
                buf[-1] += " " + line.strip()
    flush()
    return out

def main() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    model = SentenceTransformer(MODEL_NAME)
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    col = client.get_or_create_collection(name="nexsus_knowledge", metadata={"hnsw:space": "cosine"})
    ids, docs, metas = [], [], []
    for doc in manifest["documents"]:
        p = ROOT / doc["file_path"]
        for cid, section, chunk in chunk_markdown(doc["document_id"], p.read_text(encoding="utf-8")):
            ids.append(cid)
            docs.append(chunk)
            metas.append({
                "document_id": doc["document_id"],
                "title": doc["title"],
                "section": section,
                "url": doc["url"],
                "version": doc["version"],
                "chunk_id": cid,
                "licence": doc["licence"],
                "trust_level": "untrusted_retrieved_text",
                "sha256": hashlib.sha256(chunk.encode("utf-8")).hexdigest()[:16],
            })
    embs = model.encode(docs, normalize_embeddings=True).tolist()
    col.upsert(ids=ids, documents=docs, embeddings=embs, metadatas=metas)
    print(f"Indexed {len(ids)} chunks into {CHROMA_DIR}")

if __name__ == "__main__":
    main()
