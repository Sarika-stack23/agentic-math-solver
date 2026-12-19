"""
Document Upload API — /api/v1/documents endpoints.
Handles PDF uploading and chunking for per-user custom RAG.
"""

import logging
import os
import tempfile

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from langchain_community.document_loaders import PyPDFLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter

from backend.src.api.limiter import limiter
from backend.src.api.middleware.auth import verify_firebase_token
from backend.src.services.qdrant_service import get_qdrant_service

logger = logging.getLogger("math_assistant.api.documents")
router = APIRouter(prefix="/api/v1/documents", tags=["documents"])

MAX_PDF_BYTES = 10 * 1024 * 1024  # 10 MB


@router.post("/upload")
@limiter.limit("10/minute")
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    uid: str = Depends(verify_firebase_token),
):
    """Upload a PDF file and add it to the shared Qdrant store scoped to `uid`."""
    filename = file.filename or ""
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files are supported.")

    contents = await file.read()
    if not contents:
        raise HTTPException(status_code=400, detail="Uploaded PDF file is empty.")
    if len(contents) > MAX_PDF_BYTES:
        raise HTTPException(status_code=413, detail="PDF file exceeds the 10 MB limit.")
    if not contents.startswith(b"%PDF-"):
        raise HTTPException(status_code=400, detail="File content is not a valid PDF document.")

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(contents)
            tmp_path = tmp.name

        loader = PyPDFLoader(tmp_path)
        docs = loader.load()
        if not docs:
            raise HTTPException(status_code=400, detail="No readable text found in PDF.")

        for doc in docs:
            doc.metadata["source_file"] = filename
            doc.metadata["uploaded_by"] = uid
            doc.metadata["is_custom"] = True

        splitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=100)
        chunks = splitter.split_documents(docs)

        qdrant = get_qdrant_service()
        qdrant.add_documents(chunks)

        return {
            "status": "success",
            "message": f"Successfully processed {filename}",
            "chunks_added": len(chunks),
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error uploading document: {e}")
        raise HTTPException(status_code=500, detail="Failed to process uploaded PDF.")
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                logger.warning(f"Failed to remove temporary PDF file: {tmp_path}")
