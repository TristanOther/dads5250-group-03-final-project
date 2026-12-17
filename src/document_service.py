# Imports
from io import BytesIO
from pathlib import Path
from docx import Document
from pypdf import PdfReader

# Hard configurations.
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB
MAX_DOCUMENT_CHARS = 20000
MAX_CONTEXT_CHARS = 40000


def extract_document_text(uploaded_file):
    """
    Extract text from an uploaded document.

    Supported formats: PDF, DOCX, TXT, MD.
    """

    filename = uploaded_file.name
    extension = Path(filename).suffix.lower()

    file_bytes = uploaded_file.getvalue()

    if not file_bytes:
        raise ValueError(f"{filename} is empty.")

    if len(file_bytes) > MAX_FILE_SIZE:
        raise ValueError(f"{filename} exceeds the 10 MB limit.")

    # PDF documents.
    if extension == ".pdf":
        reader = PdfReader(BytesIO(file_bytes))

        if reader.is_encrypted:
            raise ValueError(f"{filename} is password protected.")

        text = "\n".join(
            page.extract_text() or ""
            for page in reader.pages
        )

    # Word documents.
    elif extension == ".docx":
        document = Document(BytesIO(file_bytes))

        paragraphs = [
            paragraph.text
            for paragraph in document.paragraphs
            if paragraph.text.strip()
        ]

        tables = [
            cell.text
            for table in document.tables
            for row in table.rows
            for cell in row.cells
            if cell.text.strip()
        ]

        text = "\n".join(paragraphs + tables)

    # Text and Markdown documents.
    elif extension in {".txt", ".md"}:
        text = file_bytes.decode("utf-8-sig")

    else:
        raise ValueError(
            f"Unsupported file type: {extension}"
        )

    text = text.strip()

    if not text:
        raise ValueError(
            f"No readable text found in {filename}."
        )

    return {
        "name": filename,
        "text": text[:MAX_DOCUMENT_CHARS],
    }


def build_document_context(documents):
    """Combine uploaded documents into AI-readable context."""

    context_parts = []
    remaining_chars = MAX_CONTEXT_CHARS

    for document in documents:
        if remaining_chars <= 0:
            break

        content = document["text"][:remaining_chars]

        context_parts.append(
            f"""
DOCUMENT: {document['name']}

{content}
"""
        )

        remaining_chars -= len(content)

    return "\n\n".join(context_parts)
