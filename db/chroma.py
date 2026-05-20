from __future__ import annotations

from typing import Optional

import chromadb
from chromadb.api.models.Collection import Collection

from config import settings


class ChromaStore:
    def __init__(self) -> None:
        self.client = chromadb.PersistentClient(path=settings.chroma_persist_dir)
        self.collection: Collection = self.client.get_or_create_collection("faculty_profiles")

    def upsert_profile(
        self,
        doc_id: str,
        text: str,
        embedding: list[float],
        metadata: dict,
    ) -> None:
        self.collection.upsert(
            ids=[doc_id],
            documents=[text],
            embeddings=[embedding],
            metadatas=[metadata],
        )

    def search(
        self,
        query_embedding: list[float],
        n_results: int = 10,
        where: Optional[dict] = None,
    ) -> dict:
        kwargs: dict = {
            "query_embeddings": [query_embedding],
            "n_results": n_results,
            "include": ["documents", "metadatas", "distances"],
        }
        if where:
            kwargs["where"] = where
        raw = self.collection.query(**kwargs)

        # Flatten into list of result dicts for easy API/dashboard consumption
        results = []
        docs = raw.get("documents", [[]])[0]
        metas = raw.get("metadatas", [[]])[0]
        dists = raw.get("distances", [[]])[0]
        for doc, meta, dist in zip(docs, metas, dists):
            results.append({
                "text": doc,
                "distance": round(dist, 4),
                **meta,
            })
        return {"results": results}
