from __future__ import annotations

from ollama import Client

from config import settings


class EmbeddingAgent:
    def __init__(self) -> None:
        self.client = Client(host=settings.ollama_host)

    def embed(self, text: str) -> list[float]:
        res = self.client.embeddings(model=settings.ollama_embed_model, prompt=text)
        return res["embedding"]
