import os
import hashlib
from pathlib import Path

import httpx
import numpy as np

MODEL = os.getenv("EMBED_MODEL", "nomic-embed-text")
BASE_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")

CACHE = Path(__file__).resolve().parent / "outputs" / "embedding_cache"
CACHE.mkdir(parents=True, exist_ok=True)

def embed(texts, is_query=False):
    prefix = "search_query: " if is_query else "search_document: "
    vectors = [None] * len(texts)
    pending = []

    for i, text in enumerate(texts):
        content = prefix + text
        key = hashlib.sha256(
            (BASE_URL + MODEL + content).encode("utf-8")
        ).hexdigest()
        path = CACHE / f"{key}.npy"

        if path.exists():
            vectors[i] = np.load(path, allow_pickle=False)
        else:
            pending.append((i, content, path))

    if not is_query:
        print(
            f"Embeddings: {len(texts)} total, "
            f"{len(texts)-len(pending)} cached, "
            f"{len(pending)} new",
            flush=True
        )

    for start in range(0, len(pending), 16):
        batch = pending[start:start + 16]

        response = httpx.post(
            f"{BASE_URL.rstrip('/')}/api/embed",
            json={
                "model": MODEL,
                "input": [x[1] for x in batch]
            },
            timeout=180
        )

        response.raise_for_status()
        embeddings = np.asarray(
            response.json()["embeddings"],
            dtype=np.float32
        )

        if embeddings.ndim != 2 or not np.isfinite(embeddings).all():
            raise ValueError("Invalid embeddings")

        if len(embeddings) != len(batch):
            raise ValueError("Unexpected embedding count")

        for item, vector in zip(batch, embeddings):
            i, _, path = item
            norm = np.linalg.norm(vector)

            if norm <= 1e-12:
                raise ValueError("Zero embedding")

            vector = vector / norm
            np.save(path, vector)
            vectors[i] = vector

        if not is_query:
            print(
                f"Encoded {min(start+16, len(pending))}/{len(pending)}",
                flush=True
            )

    return np.stack(vectors)
