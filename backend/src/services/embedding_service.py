"""
Embedding Service — Manages dense and sparse embedding models.
"""

import logging
from backend.src.config import settings

logger = logging.getLogger("math_assistant.embeddings")

_DENSE_EMBEDDINGS_CACHE = None

def get_dense_embeddings():
    """Get or create the singleton dense embedding model.

    Uses Google Generative AI embeddings when GEMINI_API_KEY (or GOOGLE_API_KEY)
    is configured; falls back to local HuggingFace sentence-transformers.
    """
    global _DENSE_EMBEDDINGS_CACHE
    if _DENSE_EMBEDDINGS_CACHE is None:
        import os
        api_key = settings.gemini_api_key or os.environ.get("GOOGLE_API_KEY", "")
        if api_key and not api_key.startswith("test"):
            try:
                from langchain_google_genai import GoogleGenerativeAIEmbeddings
                logger.info("Loading dense embedding model: text-embedding-004")
                _DENSE_EMBEDDINGS_CACHE = GoogleGenerativeAIEmbeddings(
                    model="models/text-embedding-004",
                    google_api_key=api_key,
                    task_type="retrieval_document",
                )
            except Exception as e:
                logger.warning(f"Failed to load Google embeddings ({e}), falling back to HuggingFace")
        if _DENSE_EMBEDDINGS_CACHE is None:
            from langchain_huggingface import HuggingFaceEmbeddings
            logger.info(f"Loading fallback dense embedding model: {settings.embedding_model}")
            _DENSE_EMBEDDINGS_CACHE = HuggingFaceEmbeddings(
                model_name=settings.embedding_model,
                model_kwargs={"device": "cpu"},
                encode_kwargs={"normalize_embeddings": True},
            )
    return _DENSE_EMBEDDINGS_CACHE
