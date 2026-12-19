"""
Quiz Structure API — /api/v1/quiz/structure endpoint.

Parses NCERT markdown files directly from `backend/knowledge-base` WITHOUT
instantiating QdrantService or embedding models.
"""

import glob
import logging
import os
import re
from pathlib import Path
from typing import Dict, Tuple

from fastapi import APIRouter

logger = logging.getLogger("math_assistant.api.quiz")
router = APIRouter()

# Global cache for the quiz structure to avoid parsing markdown on every request
_QUIZ_STRUCTURE_CACHE = None

_DEFAULT_KB_DIR = Path(__file__).resolve().parent.parent.parent.parent / "knowledge-base"


def _parse_frontmatter(text: str) -> Tuple[Dict[str, str], str]:
    metadata: Dict[str, str] = {}
    content = text
    if text.startswith("---\n"):
        parts = text.split("---\n", 2)
        if len(parts) == 3:
            frontmatter, content = parts[1], parts[2]
            for line in frontmatter.strip().split("\n"):
                if ":" in line:
                    key, val = line.split(":", 1)
                    metadata[key.strip()] = val.strip()
    return metadata, content.strip()


def build_quiz_structure(kb_dir: str = None):
    global _QUIZ_STRUCTURE_CACHE
    if kb_dir is None and _QUIZ_STRUCTURE_CACHE is not None:
        return _QUIZ_STRUCTURE_CACHE

    target_dir = Path(kb_dir) if kb_dir else _DEFAULT_KB_DIR
    if not target_dir.is_dir():
        logger.warning(f"Knowledge base directory not found at {target_dir}")
        return {}

    filepaths = glob.glob(os.path.join(str(target_dir), "**", "*.md"), recursive=True)
    quiz_tree: Dict[str, Dict[str, Dict[str, list]]] = {}

    for filepath in filepaths:
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                text = f.read()
        except Exception as e:
            logger.error(f"Failed to read quiz file {filepath}: {e}")
            continue

        metadata, content = _parse_frontmatter(text)
        cl = metadata.get("class_level", "")
        ch = metadata.get("chapter", "")
        ex = metadata.get("exercise", "")
        if not (cl and ch and ex):
            continue

        qs = re.findall(r"Q\d+[^\n]*(?:\n(?!Q\d+)[^\n]*)*", content)
        if qs:
            quiz_tree.setdefault(cl, {}).setdefault(ch, {})[ex] = qs

    # Only cache non-empty results so transient path issues don't poison the cache forever
    if kb_dir is None and quiz_tree:
        _QUIZ_STRUCTURE_CACHE = quiz_tree
    return quiz_tree


@router.get("/structure")
def get_quiz_structure():
    """Returns the nested tree of Classes -> Chapters -> Exercises -> Questions."""
    return build_quiz_structure()
