"""Tests for Qdrant hybrid vector service singleton, filtering, and user isolation."""

import unittest
from unittest.mock import MagicMock, patch

from langchain_core.documents import Document
from langchain_core.embeddings import Embeddings
from qdrant_client.http import models as rest

from backend.src.config import settings
from backend.src.math.knowledge_indexer import KnowledgeIndexer
from backend.src.services.qdrant_service import (
    QdrantService,
    get_qdrant_service,
    reset_qdrant_cache,
)


class _DeterministicDense(Embeddings):
    def _vec(self, text: str):
        t = text.lower()
        return [
            1.0 if "quadratic" in t else 0.1,
            1.0 if "alpha" in t else 0.1,
            1.0 if "beta" in t else 0.1,
            1.0 if "algebra" in t else 0.1,
        ]

    def embed_documents(self, texts):
        return [self._vec(t) for t in texts]

    def embed_query(self, text):
        return self._vec(text)


class _DeterministicSparse:
    def embed_documents(self, texts):
        return [
            rest.SparseVector(
                indices=[abs(hash(w)) % 1000 for w in t.lower().split()],
                values=[1.0] * len(t.split()),
            )
            for t in texts
        ]

    def embed_query(self, text):
        ws = text.lower().split()
        return rest.SparseVector(
            indices=[abs(hash(w)) % 1000 for w in ws],
            values=[1.0] * len(ws),
        )


class TestQdrantService(unittest.TestCase):

    def setUp(self):
        reset_qdrant_cache()
        self._orig_url = settings.qdrant_url
        settings.qdrant_url = ":memory:"

    def tearDown(self):
        settings.qdrant_url = self._orig_url
        reset_qdrant_cache()

    @patch("backend.src.services.qdrant_service.get_dense_embeddings")
    @patch("backend.src.services.qdrant_service.FastEmbedSparse")
    def test_qdrant_initialization_memory_singleton(self, mock_fastembed, mock_get_dense):
        """Repeated QdrantService initializations must share the same in-memory client."""
        s1 = get_qdrant_service()
        s2 = QdrantService()
        self.assertIs(s1.client, s2.client)
        mock_get_dense.assert_called()
        mock_fastembed.assert_called()

    def test_qdrant_indexing_retrieval_and_user_isolation(self):
        """Documents indexed on one instance are visible on another and isolated per UID."""
        with patch("backend.src.services.qdrant_service.get_dense_embeddings", return_value=_DeterministicDense()), \
             patch("backend.src.services.qdrant_service.FastEmbedSparse", return_value=_DeterministicSparse()):
            s1 = get_qdrant_service()
            s2 = QdrantService()

            s1.add_documents([
                Document(page_content="Shared quadratic formula guide", metadata={"topic": "algebra"}),
                Document(page_content="User ALPHA private quadratic notes", metadata={"uploaded_by": "alice", "is_custom": True}),
                Document(page_content="User BETA private quadratic notes", metadata={"uploaded_by": "bob", "is_custom": True}),
            ])

            self.assertEqual(s2.get_document_count(), 3)

            alice_hits = [d.page_content for d in s2.similarity_search("quadratic", k=5, uid="alice")]
            self.assertTrue(any("ALPHA" in c for c in alice_hits))
            self.assertTrue(any("Shared" in c for c in alice_hits))
            self.assertFalse(any("BETA" in c for c in alice_hits))

            bob_hits = [d.page_content for d in s2.similarity_search("quadratic", k=5, uid="bob")]
            self.assertTrue(any("BETA" in c for c in bob_hits))
            self.assertFalse(any("ALPHA" in c for c in bob_hits))

            anon_hits = [d.page_content for d in s2.similarity_search("quadratic", k=5, uid=None)]
            self.assertTrue(any("Shared" in c for c in anon_hits))
            self.assertFalse(any("ALPHA" in c or "BETA" in c for c in anon_hits))

    @patch("backend.src.services.qdrant_service.QdrantVectorStore")
    @patch("backend.src.services.qdrant_service.get_dense_embeddings")
    @patch("backend.src.services.qdrant_service.FastEmbedSparse")
    def test_qdrant_similarity_search_filter(self, mock_sparse, mock_dense, mock_qdrant_vs):
        mock_vs_instance = MagicMock()
        mock_qdrant_vs.return_value = mock_vs_instance

        service = QdrantService()
        service.vectorstore = mock_vs_instance
        service.similarity_search(
            query="test",
            filter_class="class_10",
            filter_chapter="ch6",
            uid="alice",
        )

        mock_vs_instance.similarity_search.assert_called_once()
        kwargs = mock_vs_instance.similarity_search.call_args.kwargs
        self.assertEqual(kwargs["query"], "test")
        self.assertIsNotNone(kwargs["filter"])


class TestKnowledgeIndexer(unittest.TestCase):

    @patch("backend.src.math.knowledge_indexer.QdrantService")
    def test_parse_frontmatter(self, mock_qdrant_cls):
        indexer = KnowledgeIndexer()
        test_md = "---\ntopic: geometry\nclass_level: class_10\n---\n\nContent goes here."
        metadata, content = indexer.parse_frontmatter(test_md)
        self.assertEqual(metadata["topic"], "geometry")
        self.assertEqual(metadata["class_level"], "class_10")
        self.assertEqual(content, "Content goes here.")


if __name__ == "__main__":
    unittest.main()
