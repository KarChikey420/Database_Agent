from app.agents.graph import AgentWorkflow
from app.config import PROJECT_ROOT, Settings
from app.database.executor import Executor
from app.database.metadata import Metadata
from app.database.connection_manager import ConnectionManager
from app.database.schema_reader import SchemaReader
from app.llm.provider import LangChainModel
from app.rag.embeddings import SentenceEmbedder
from app.rag.indexer import Indexer
from app.rag.retriever import Retriever
from app.rag.vector_store import VectorStore
from app.services.cache import Cache
from app.services.conversations import Conversations
from app.services.sap_business_one import vocabulary
from app.models.catalog import Catalog, SchemaMatches
from app.security.auth import Auth


class Services:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.metadata = Metadata(settings.metadata_path)
        self.metadata.initialize()
        self.auth = Auth(self.metadata, settings.secret_key.get_secret_value())

        self.connections = ConnectionManager(self.metadata, settings)
        self.cache = Cache(settings.redis_url)
        self.schema = SchemaReader(self.metadata, self.connections, self.cache)
        self.indexer = None
        if settings.enable_semantic_search:
            self.indexer = Indexer(VectorStore(PROJECT_ROOT / settings.chroma_path),
                                   SentenceEmbedder(settings.embedding_model), settings.embedding_model)
        self.retriever = Retriever(self.indexer)
        self.executor = Executor(self.metadata, self.connections, self.schema, settings.max_query_rows)
        self.conversations = Conversations(self.metadata)
        self.agent = AgentWorkflow(self, LangChainModel(settings))

    def retrieve(self, owner: str, connection_id: str, catalog: Catalog, question: str,
                 top_k: int | None = None) -> SchemaMatches:
        adapter = self.connections.adapter(owner, connection_id)
        terms = vocabulary(catalog, adapter.spec.business_terms, adapter.dialect == "tsql" and adapter.spec.sap_business_one)
        return self.retriever.search_schema(owner, connection_id, catalog, question,
                                            top_k or self.settings.schema_top_k, terms)

    def delete_connection(self, owner: str, connection_id: str) -> None:
        self.connections.delete(owner, connection_id)
        self.schema.forget(owner, connection_id)
        if self.indexer:
            self.indexer.delete(owner, connection_id)

    def close(self) -> None:
        self.connections.close()
