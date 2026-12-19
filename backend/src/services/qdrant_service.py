"""
Qdrant Vector Service — Shared Singleton with Hybrid Search (Dense + Sparse)
and Per-User Document Isolation.
"""

import logging
import threading
from typing import Any, Dict, List, Optional

from qdrant_client import QdrantClient
from qdrant_client.http import models as rest
from langchain_qdrant import QdrantVectorStore, RetrievalMode

try:
    from langchain_qdrant import FastEmbedSparse
except ImportError:
    FastEmbedSparse = None

from backend.src.config import settings
from backend.src.services.embedding_service import get_dense_embeddings

logger = logging.getLogger("math_assistant.qdrant")

# Module-level shared client & service registries so `:memory:` (and remote)
# Qdrant instances are genuinely shared across indexing, chat retrieval, and
# PDF uploads within the process.
_LOCK = threading.RLock()
_CLIENT_CACHE: Dict[str, QdrantClient] = {}
_SERVICE_CACHE: Dict[tuple, "QdrantService"] = {}

_SPARSE_VECTOR_NAME = "langchain-sparse"


def _build_user_isolation_filter(
    uid: Optional[str] = None,
    filter_topic: Optional[str] = None,
    filter_class: Optional[str] = None,
    filter_chapter: Optional[str] = None,
    metadata_filters: Optional[Dict[str, Any]] = None,
) -> Optional[rest.Filter]:
    """Build a Qdrant filter with optional metadata constraints and user isolation.

    Shared knowledge-base documents have no `metadata.uploaded_by` field.
    Custom uploaded PDFs store `metadata.uploaded_by = <uid>` and
    `metadata.is_custom = True`. When `uid` is provided, results are limited to
    shared KB docs OR docs owned by that exact `uid`.
    When `uid` is None, custom uploaded docs are excluded so private uploads
    can never leak to anonymous/unscoped queries.
    """
    must_conditions: List[Any] = []

    if filter_topic:
        must_conditions.append(
            rest.FieldCondition(key="metadata.topic", match=rest.MatchValue(value=filter_topic))
        )
    if filter_class:
        must_conditions.append(
            rest.FieldCondition(key="metadata.class_level", match=rest.MatchValue(value=filter_class))
        )
    if filter_chapter:
        must_conditions.append(
            rest.FieldCondition(key="metadata.chapter", match=rest.MatchValue(value=filter_chapter))
        )
    if metadata_filters:
        for key, val in metadata_filters.items():
            full_key = key if key.startswith("metadata.") else f"metadata.{key}"
            must_conditions.append(
                rest.FieldCondition(key=full_key, match=rest.MatchValue(value=val))
            )

    if uid:
        # Allow shared KB docs (no uploaded_by) OR docs uploaded by this exact user
        must_conditions.append(
            rest.Filter(
                should=[
                    rest.FieldCondition(key="metadata.uploaded_by", match=rest.MatchValue(value=uid)),
                    rest.IsEmptyCondition(is_empty=rest.PayloadField(key="metadata.uploaded_by")),
                ]
            )
        )
    else:
        # Never leak private uploaded PDFs when no uid is scoped
        must_conditions.append(
            rest.IsEmptyCondition(is_empty=rest.PayloadField(key="metadata.uploaded_by"))
        )

    return rest.Filter(must=must_conditions) if must_conditions else None


def _get_shared_client(url: str, api_key: str) -> QdrantClient:
    """Return a shared QdrantClient for the given URL (critical for `:memory:`)."""
    with _LOCK:
        if url not in _CLIENT_CACHE:
            if url == ":memory:":
                logger.info("Creating shared in-memory QdrantClient singleton.")
                _CLIENT_CACHE[url] = QdrantClient(location=":memory:")
            else:
                logger.info(f"Creating shared QdrantClient for {url}")
                _CLIENT_CACHE[url] = QdrantClient(
                    url=url,
                    api_key=api_key if api_key else None,
                )
        return _CLIENT_CACHE[url]


def get_qdrant_service() -> "QdrantService":
    """Return the process-wide singleton QdrantService for current settings."""
    url = getattr(settings, "qdrant_url", ":memory:")
    collection = settings.collection_name
    key = (url, collection)
    with _LOCK:
        service = _SERVICE_CACHE.get(key)
        if service is None:
            service = QdrantService()
            _SERVICE_CACHE[key] = service
        return service


def reset_qdrant_cache() -> None:
    """Clear singleton caches (intended for isolated unit tests)."""
    with _LOCK:
        _SERVICE_CACHE.clear()
        _CLIENT_CACHE.clear()


class QdrantService:
    """Manages the Qdrant Cloud or local vector store with Hybrid Search."""

    def __init__(self):
        self.collection_name = settings.collection_name
        self.url = getattr(settings, "qdrant_url", ":memory:")
        self.api_key = getattr(settings, "qdrant_api_key", "")

        logger.info(f"Initializing QdrantService at {self.url} (collection={self.collection_name})")

        # 1. Reuse shared QdrantClient so `:memory:` is not isolated per instance
        self.client = _get_shared_client(self.url, self.api_key)

        # 2. Dense embeddings (required) and sparse BM25 embeddings (optional for 512 MB lite tiers)
        self.dense_embeddings = get_dense_embeddings()
        self.sparse_embeddings = None
        if FastEmbedSparse is not None:
            try:
                self.sparse_embeddings = FastEmbedSparse(model_name="Qdrant/bm25")
            except Exception as e:
                logger.warning(f"FastEmbedSparse unavailable ({e}); using dense-only Qdrant mode.")
        self.retrieval_mode = RetrievalMode.HYBRID if self.sparse_embeddings is not None else RetrievalMode.DENSE

        # 3. Bind to existing collection if already created
        self.vectorstore: Optional[QdrantVectorStore] = None
        self._ensure_vectorstore()

    def _create_collection_if_missing(self) -> None:
        """Create the Qdrant collection directly on the shared `self.client`."""
        with _LOCK:
            if self.client.collection_exists(self.collection_name):
                return
            sample_vec = self.dense_embeddings.embed_query("dimension probe")
            dense_dim = len(sample_vec)
            create_kwargs: Dict[str, Any] = {
                "collection_name": self.collection_name,
                "vectors_config": rest.VectorParams(
                    size=dense_dim,
                    distance=rest.Distance.COSINE,
                ),
            }
            if self.sparse_embeddings is not None:
                create_kwargs["sparse_vectors_config"] = {
                    _SPARSE_VECTOR_NAME: rest.SparseVectorParams(
                        index=rest.SparseIndexParams(on_disk=False)
                    )
                }
            logger.info(
                f"Creating {self.retrieval_mode.value} Qdrant collection "
                f"'{self.collection_name}' (dense_dim={dense_dim})."
            )
            self.client.create_collection(**create_kwargs)

    def _ensure_vectorstore(self) -> Optional[QdrantVectorStore]:
        """Attach `self.vectorstore` to `self.client` if the collection exists."""
        if self.vectorstore is not None:
            return self.vectorstore
        try:
            if self.client.collection_exists(self.collection_name):
                vs_kwargs: Dict[str, Any] = {
                    "client": self.client,
                    "collection_name": self.collection_name,
                    "embedding": self.dense_embeddings,
                    "retrieval_mode": self.retrieval_mode,
                }
                if self.sparse_embeddings is not None:
                    vs_kwargs["sparse_embedding"] = self.sparse_embeddings
                    vs_kwargs["sparse_vector_name"] = _SPARSE_VECTOR_NAME
                self.vectorstore = QdrantVectorStore(**vs_kwargs)
        except Exception as e:
            logger.warning(f"Could not attach QdrantVectorStore for '{self.collection_name}': {e}")
            self.vectorstore = None
        return self.vectorstore

    def add_documents(self, documents: List[Any]) -> None:
        """Index documents into the shared Qdrant client/collection."""
        if not documents:
            return
        logger.info(f"Indexing {len(documents)} documents into Qdrant...")
        with _LOCK:
            self._create_collection_if_missing()
            vs = self._ensure_vectorstore()
            if vs is None:
                raise RuntimeError(f"Failed to initialize QdrantVectorStore for '{self.collection_name}'.")
            vs.add_documents(documents)
        logger.info(f"Indexing complete. Total vectors: {self.get_document_count()}")

    def similarity_search(
        self,
        query: str,
        k: int = 5,
        filter_topic: Optional[str] = None,
        filter_class: Optional[str] = None,
        filter_chapter: Optional[str] = None,
        uid: Optional[str] = None,
    ) -> List[Any]:
        """Hybrid search with metadata filtering and strict per-user isolation."""
        vs = self._ensure_vectorstore()
        if not vs:
            return []

        qdrant_filter = _build_user_isolation_filter(
            uid=uid,
            filter_topic=filter_topic,
            filter_class=filter_class,
            filter_chapter=filter_chapter,
        )

        try:
            return vs.similarity_search(
                query=query,
                k=k,
                filter=qdrant_filter,
            )
        except Exception as e:
            logger.error(f"Qdrant search failed: {e}")
            return []

    def is_ready(self) -> bool:
        """Check if the vector store collection exists and has documents."""
        return self._ensure_vectorstore() is not None and self.get_document_count() > 0

    def as_retriever(
        self,
        k: int = 5,
        metadata_filters: Optional[Dict[str, Any]] = None,
        uid: Optional[str] = None,
    ):
        """Return a LangChain retriever interface with dynamic filters and user isolation."""
        vs = self._ensure_vectorstore()
        if not vs:
            return None

        qdrant_filter = _build_user_isolation_filter(
            uid=uid,
            metadata_filters=metadata_filters,
        )

        search_kwargs: Dict[str, Any] = {"k": k}
        if qdrant_filter:
            search_kwargs["filter"] = qdrant_filter

        return vs.as_retriever(search_kwargs=search_kwargs)

    def get_document_count(self) -> int:
        """Count total documents in collection."""
        try:
            if not self.client.collection_exists(self.collection_name):
                return 0
            return self.client.count(self.collection_name).count
        except Exception:
            return 0
