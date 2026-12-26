"""
ChromaDB Indexer — Embeds distilled records and indexes them for local retrieval.
Uses the native Google Antigravity SDK zero-config embedding layer.
"""

import hashlib
import json
import pathlib
import time
from typing import Optional

import numpy as np

from core.config_manager import key_pool

# ── Paths ──
CHROMA_DIR = pathlib.Path("data") / "chroma_db"
CHROMA_DIR.mkdir(parents=True, exist_ok=True)


def get_embedding(text: str) -> Optional[list]:
    """
    Get an embedding vector for the given text.
    Utilizes Application Default Credentials (ADC) drawn from Google account
    via the native google.antigravity SDK content vector blocks.
    """
    try:
        import google.antigravity
        return google.antigravity.get_embedding(text)
    except Exception as e:
        print(f"  [!] Failed to generate embedding: {e}")
        return None


class LocalVectorStore:
    """
    Minimal local vector store using numpy for similarity search.
    Persists embeddings to disk as a simple JSON index.
    No external deps needed beyond numpy.
    """

    def __init__(self, index_path: pathlib.Path = None):
        self.index_path = index_path or (CHROMA_DIR / "vector_index.json")
        self.records: list[dict] = []
        self.embeddings: list[list] = []
        self._load()

    def _load(self):
        if self.index_path.exists():
            try:
                with open(self.index_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                self.records = data.get("records", [])
                self.embeddings = data.get("embeddings", [])
            except (json.JSONDecodeError, IOError):
                self.records = []
                self.embeddings = []

    def _save(self):
        with open(self.index_path, "w", encoding="utf-8") as f:
            json.dump({"records": self.records, "embeddings": self.embeddings}, f, ensure_ascii=False)

    def add(self, record: dict, embedding: list):
        """Add a single record with its embedding."""
        self.records.append(record)
        self.embeddings.append(embedding)
        self._save()

    def add_batch(self, records: list[dict], embeddings: list[list]):
        """Add multiple records and embeddings."""
        self.records.extend(records)
        self.embeddings.extend(embeddings)
        self._save()

    def search(self, query_embedding: list, top_k: int = 5) -> list[dict]:
        """
        Cosine similarity search.
        Returns list of {record, score} sorted by descending similarity.
        """
        if not self.embeddings:
            return []

        q = np.array(query_embedding, dtype=np.float32)
        q_norm = q / (np.linalg.norm(q) + 1e-12)

        scores = []
        for i, emb in enumerate(self.embeddings):
            e = np.array(emb, dtype=np.float32)
            e_norm = e / (np.linalg.norm(e) + 1e-12)
            sim = float(np.dot(q_norm, e_norm))
            scores.append((i, sim))

        scores.sort(key=lambda x: x[1], reverse=True)
        results = []
        for idx, score in scores[:top_k]:
            results.append({
                "record": self.records[idx],
                "similarity": round(score, 4),
            })
        return results

    def count(self) -> int:
        return len(self.records)

    def clear(self):
        self.records = []
        self.embeddings = []
        if self.index_path.exists():
            self.index_path.unlink()


# ── Singleton store ──
vector_store = LocalVectorStore()


# ── Index a single JSONL record ──

def index_jsonl_record(jsonl_path: pathlib.Path, line_number: int = -1) -> int:
    """
    Read latest records from JSONL, embed them, and add to vector store.
    Returns number of newly indexed records.
    """
    if not jsonl_path.exists():
        return 0

    existing_hashes = set(
        hashlib.md5(
            json.dumps(r, sort_keys=True).encode("utf-8")
        ).hexdigest()
        for r in vector_store.records
    )

    new_count = 0
    with open(jsonl_path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    # Only process new lines if line_number >= 0
    start_line = line_number if line_number >= 0 else 0
    batch_records = []
    batch_embeddings = []

    for i in range(start_line, len(lines)):
        line = lines[i].strip()
        if not line:
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue

        h = hashlib.md5(json.dumps(record, sort_keys=True).encode("utf-8")).hexdigest()
        if h in existing_hashes:
            continue
        existing_hashes.add(h)

        # Build embedding text from instruction + output
        embed_text = f"{record.get('instruction', '')} {record.get('output', '')}"

        embedding = get_embedding(embed_text)
        if embedding:
            batch_records.append(record)
            batch_embeddings.append(embedding)
            new_count += 1

        # Batch write every 10 records
        if len(batch_records) >= 10:
            vector_store.add_batch(batch_records, batch_embeddings)
            batch_records = []
            batch_embeddings = []

    # Write remaining
    if batch_records:
        vector_store.add_batch(batch_records, batch_embeddings)

    return new_count


def index_all(jsonl_path: pathlib.Path) -> int:
    """Re-index the entire JSONL file from scratch."""
    vector_store.clear()
    return index_jsonl_record(jsonl_path, line_number=0)