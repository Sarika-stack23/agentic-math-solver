import base64
import io
from fastmcp import FastMCP
from pypdf import PdfReader

mcp = FastMCP("PDF Reader Server")

MAX_PDF_BYTES = 10 * 1024 * 1024  # 10 MB
MAX_PAGES = 100


@mcp.tool()
def read_pdf(base64_pdf: str) -> str:
    """Extract text from a PDF file provided as a base64 string (max 10 MB, 100 pages)."""
    try:
        if not isinstance(base64_pdf, str) or not base64_pdf.strip():
            return "Error reading PDF: Empty PDF payload."
        # Quick pre-check before allocating full decoded buffer
        if len(base64_pdf) > int(MAX_PDF_BYTES * 1.4):
            return "Error reading PDF: File exceeds 10 MB limit."

        pdf_bytes = base64.b64decode(base64_pdf, validate=True)
        if len(pdf_bytes) > MAX_PDF_BYTES:
            return "Error reading PDF: File exceeds 10 MB limit."
        if not pdf_bytes.startswith(b"%PDF-"):
            return "Error reading PDF: Payload is not a valid PDF."

        reader = PdfReader(io.BytesIO(pdf_bytes))
        pages = reader.pages[:MAX_PAGES]

        text_content = []
        for i, page in enumerate(pages):
            text_content.append(f"--- Page {i + 1} ---")
            text_content.append(page.extract_text() or "")

        if len(reader.pages) > MAX_PAGES:
            text_content.append(f"\n[Truncated after {MAX_PAGES} pages]")

        return "\n".join(text_content)
    except Exception as e:
        return f"Error reading PDF: {str(e)}"


if __name__ == "__main__":
    mcp.run(transport="stdio")
