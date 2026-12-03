from collections import Counter, defaultdict
import re

from app.models.catalog import Catalog, SchemaMatches
from app.rag.indexer import Indexer, table_documents

STOP = frozenset({"a", "an", "and", "by", "for", "from", "i", "in", "is", "of", "on", "or",
                  "show", "me", "the", "to", "what", "which", "with"})


def tokens(text: str) -> set[str]:
    split = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text).casefold()
    return {word for token in re.findall(r"[^\W_]+", split)
            if (word := token.removesuffix("s") if len(token) > 3 else token) not in STOP}


class Retriever:
    def __init__(self, indexer: Indexer | None):
        self.indexer = indexer

    def search_schema(
        self, owner: str, connection: str, catalog: Catalog, question: str, top_k: int,
        business_terms: dict[str, list[str]],
    ) -> SchemaMatches:
        documents = table_documents(catalog, business_terms)
        query = tokens(question)
        indexed = {key: tokens(document) for key, document in documents.items()}
        frequency = Counter(word for words in indexed.values() for word in words & query)
        lexical = {
            table.key: sum(1 / frequency[word] for word in indexed[table.key] & query)
            + 3 * len(tokens(table.name) & query)
            + 2 * sum(len(tokens(alias) & query) for alias in business_terms.get(table.key, []))
            for table in catalog.tables
        }
        keyword = [key for key in sorted(lexical, key=lambda key: (-lexical[key], key)) if lexical[key]][:top_k * 3]
        semantic = self.indexer.rank(
            owner, connection, catalog, business_terms, documents, question, top_k * 3,
        ) if self.indexer else []
        scores: dict[str, float] = defaultdict(float)
        for ranking in (keyword, semantic):
            for index, key in enumerate(ranking, 1):
                if key in documents:
                    scores[key] += 1 / (20 + index)
        rank = sorted(scores, key=lambda key: (-scores[key], -lexical[key], key))
        if not rank:
            rank = list(documents)[:top_k]
        seeds = set(rank[:max(1, (top_k + 1) // 2)])
        neighbors = []
        for relation in sorted(catalog.relationships, key=lambda relation: not relation.verified):
            if relation.source in seeds and relation.target not in seeds:
                neighbors.append(relation.target)
            elif relation.target in seeds and relation.source not in seeds:
                neighbors.append(relation.source)
        selected = list(dict.fromkeys([*rank[:len(seeds)], *neighbors[:max(0, top_k // 3)], *rank]))[:top_k]
        tables = {table.key: table for table in catalog.tables}
        chosen = set(selected)
        return SchemaMatches(version=catalog.version, tables=[tables[key] for key in selected],
                             relationships=[relation for relation in catalog.relationships
                                            if relation.source in chosen and relation.target in chosen])
