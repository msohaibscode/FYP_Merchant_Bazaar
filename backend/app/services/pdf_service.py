import io
import re
from typing import List
from pypdf import PdfReader


def clean_text(raw_text: str) -> str:
    """Normalize extracted document text for LLM embedding and prompt consumption."""
    text = re.sub(r"\s+", " ", raw_text)
    text = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f-\xff]", "", text)
    return text.strip()


def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Extracts and sanitizes text content from a binary PDF payload."""
    try:
        reader = PdfReader(io.BytesIO(file_bytes))
        extracted_pages = []
        for idx, page in enumerate(reader.pages):
            page_text = page.extract_text() or ""
            if page_text.strip():
                extracted_pages.append(page_text.strip())
        full_text = "\n\n".join(extracted_pages)
        return clean_text(full_text)
    except Exception as e:
        raise ValueError(f"Failed to parse PDF document: {str(e)}")


def chunk_text(text: str, chunk_size: int = 400, overlap: int = 60) -> List[str]:
    """
    Splits text into sliding window chunks for multi-tenant contextual retrieval.
    """
    words = text.split()
    if not words:
        return []

    chunks = []
    step = chunk_size - overlap
    for i in range(0, len(words), step):
        chunk = " ".join(words[i : i + chunk_size])
        chunks.append(chunk)
        if i + chunk_size >= len(words):
            break
    return chunks

