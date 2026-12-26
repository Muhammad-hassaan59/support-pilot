
from pathlib import Path

import pymupdf
from docx import Document


def load_document(file_path, original_filename=None):
    """
    Load an individual PDF, DOCX or TXT document.

    Returns:
        filename: Original document filename
        title: Document title
        text: Extracted document text
    """

    file_path = Path(file_path)

    original_filename = original_filename or file_path.name
    extension = file_path.suffix.lower()

    try:

        # Read TXT documents
        if extension == ".txt":

            text = file_path.read_text(
                encoding="utf-8",
                errors="replace"
            )

        # Read PDF documents
        elif extension == ".pdf":

            with pymupdf.open(file_path) as pdf:
                text = "\n".join(
                    page.get_text()
                    for page in pdf
                )

        # Read DOCX documents
        elif extension == ".docx":

            document = Document(file_path)

            text = "\n".join(
                paragraph.text
                for paragraph in document.paragraphs
            )

        else:
            raise ValueError(
                f"Unsupported document format: {extension}"
            )

        if not text.strip():
            raise ValueError(
                "The uploaded document contains no readable text."
            )

        return {
            "filename": original_filename,
            "title": Path(original_filename).stem,
            "text": text
        }

    except OSError as error:
        raise RuntimeError(
            f"Could not read {original_filename}: {error}"
        ) from error
