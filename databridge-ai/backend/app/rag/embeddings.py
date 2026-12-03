from functools import cached_property
from typing import Protocol


class Embedder(Protocol):
    def encode(self, documents: list[str]) -> list[list[float]]: ...


class SentenceEmbedder:
    def __init__(self, model_name: str):
        self.model_name = model_name

    @cached_property
    def model(self):
        from sentence_transformers import SentenceTransformer

        return SentenceTransformer(self.model_name, device="cpu", trust_remote_code=False)

    def encode(self, documents: list[str]) -> list[list[float]]:
        return self.model.encode(documents, normalize_embeddings=True, show_progress_bar=False).tolist()
