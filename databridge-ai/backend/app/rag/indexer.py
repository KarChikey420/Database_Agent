from hashlib import sha256
import json
import logging
from threading import RLock
from time import monotonic

from app.models.catalog import Catalog
from app.rag.embeddings import Embedder
from app.rag.vector_store import VectorStore

logger = logging.getLogger("databridge.rag")


def table_documents(catalog: Catalog, business_terms: dict[str, list[str]]) -> dict[str, str]:
    return {
        table.key: " ".join([
            table.schema_name, table.name, *business_terms.get(table.key, []),
            *(f"{column.name} {column.type}" for column in table.columns),
            *table.primary_keys,
        ]) for table in catalog.tables
    }


class Indexer:
    def __init__(self, store: VectorStore, embedder: Embedder, model_name: str):
        self.store = store
        self.embedder = embedder
        self.model_name = model_name
        self.lock = RLock()
        self.retry_at = 0.0

    def rank(self, owner: str, connection: str, catalog: Catalog, business_terms: dict[str, list[str]],
             documents: dict[str, str], question: str, count: int) -> list[str]:
        if not documents:
            return []
        revision = sha256(json.dumps([catalog.fingerprint, self.model_name, business_terms], sort_keys=True).encode()).hexdigest()
        with self.lock:
            if monotonic() < self.retry_at:
                return []
            try:
                return self.store.rank(owner, connection, revision, documents, question, count, self.embedder)
            except Exception as error:
                self.retry_at = monotonic() + 60
                logger.warning("Semantic indexing unavailable type=%s", type(error).__name__)
                return []

    def delete(self, owner: str, connection: str) -> None:
        with self.lock:
            try:
                self.store.delete(owner, connection)
            except Exception as error:
                logger.warning("Vector cleanup unavailable type=%s", type(error).__name__)
