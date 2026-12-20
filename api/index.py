"""
Vercel Serverless Function entrypoint for the FastAPI backend.

Vercel imports `app` from this file via root `vercel.json` routing.
"""

import os
import sys

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from backend.src.main import app  # noqa: E402, F401
