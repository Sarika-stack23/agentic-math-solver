import base64
import os
import sys
from fastmcp import FastMCP

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))
from backend.src.services.gemini_service import GeminiVisionService

mcp = FastMCP("Image Solver Server")

MAX_IMAGE_BYTES = 10 * 1024 * 1024  # 10 MB
_ALLOWED_MIME_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}


@mcp.tool()
def extract_and_solve_image(base64_image: str, mime_type: str = "image/jpeg") -> dict:
    """Extract math problems from an image and solve them using Gemini Vision (max 10 MB)."""
    try:
        mime = (mime_type or "").lower()
        if mime not in _ALLOWED_MIME_TYPES:
            return {"error": f"Unsupported image MIME type: {mime_type!r}"}
        if not isinstance(base64_image, str) or not base64_image.strip():
            return {"error": "Empty image payload."}
        if len(base64_image) > int(MAX_IMAGE_BYTES * 1.4):
            return {"error": "Image exceeds 10 MB limit."}

        image_bytes = base64.b64decode(base64_image, validate=True)
        if len(image_bytes) > MAX_IMAGE_BYTES:
            return {"error": "Image exceeds 10 MB limit."}

        service = GeminiVisionService()
        return service.extract_and_solve(image_bytes, mime)
    except Exception as e:
        return {"error": f"Error solving image: {str(e)}"}


if __name__ == "__main__":
    mcp.run(transport="stdio")
