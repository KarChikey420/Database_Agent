from functools import cached_property
from hashlib import sha256
from pathlib import Path

from app.rag.embeddings import Embedder


class VectorStore:
    def __init__(self, path: Path):
        self.path = path

    @cached_property
    def client(self):
        import chromadb
        from chromadb.config import Settings

        return chromadb.PersistentClient(path=str(self.path), settings=Settings(anonymized_telemetry=False))

    @staticmethod
    def name(owner: str, connection: str) -> str:
        return "db-" + sha256(f"{owner}:{connection}".encode()).hexdigest()[:48]

    def rank(self, owner: str, connection: str, revision: str, documents: dict[str, str],
             question: str, count: int, embedder: Embedder) -> list[str]:
        import chromadb

        name = self.name(owner, connection)
        collection = self.client.get_or_create_collection(name, embedding_function=None)
        if (collection.metadata or {}).get("revision") != revision or collection.count() != len(documents):
            self.client.delete_collection(name)
            collection = self.client.create_collection(name, embedding_function=None)
            entries = list(documents.items())
            for start in range(0, len(entries), 64):
                batch = entries[start:start + 64]
                ids, strings = [key for key, _ in batch], [document for _, document in batch]
                collection.add(ids=ids, documents=strings, embeddings=embedder.encode(strings))
            collection.modify(metadata={"revision": revision})
        if not documents:
            return []
        result = collection.query(query_embeddings=embedder.encode([question]),
                                  n_results=min(count, len(documents)), include=[])
        return result["ids"][0]

    def delete(self, owner: str, connection: str) -> None:
        from chromadb.errors import NotFoundError

        try:
            self.client.delete_collection(self.name(owner, connection))
        except NotFoundError:
            pass
