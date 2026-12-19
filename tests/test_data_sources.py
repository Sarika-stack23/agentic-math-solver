"""Tests for KnowledgeIndexer markdown loading (mocked Qdrant for offline runs)."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.src.math.knowledge_indexer import KnowledgeIndexer


class TestDataSources(unittest.TestCase):
    """Verify NCERT knowledge base loading produces valid Document objects."""

    @patch("backend.src.math.knowledge_indexer.QdrantService")
    def test_builtin_knowledge(self, mock_qdrant_cls):
        with tempfile.TemporaryDirectory() as temp_dir:
            md_path = os.path.join(temp_dir, "test.md")
            with open(md_path, "w", encoding="utf-8") as f:
                f.write(
                    "---\ntopic: Algebra\n---\n\n"
                    + "This is a test markdown body longer than fifty characters! " * 2
                )
            indexer = KnowledgeIndexer(kb_dir=temp_dir)
            docs = indexer.load_markdown_files()
            self.assertGreater(len(docs), 0)
            for doc in docs:
                self.assertIn("topic", doc.metadata)
                self.assertGreater(len(doc.page_content), 50)


if __name__ == "__main__":
    unittest.main()
