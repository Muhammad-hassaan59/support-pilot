
from pathlib import Path

from backend.ingestion.loader import load_document
from backend.ingestion.chunker import chunk_document
from backend.ingestion.embedder import Embedder
from backend.ingestion.vector_store import VectorStore


def ingest_uploaded_file(
    file_path,
    original_filename=None,
    user_id=None
):
    """
    Process a customer-uploaded document.

    Workflow:
    1. Extract text.
    2. Split text into chunks.
    3. Generate embeddings.
    4. Store chunks and embeddings in ChromaDB.
    """

    file_path = Path(file_path)

    original_filename = original_filename or file_path.name

    print(f"Processing uploaded document: {original_filename}")

    document = load_document(
        file_path,
        original_filename
    )

    if not document["text"].strip():
        raise ValueError(
            "No readable text was found in the uploaded document."
        )

    document["filename"] = file_path.name
    document["original_filename"] = original_filename

    chunks = chunk_document(document)

    if not chunks:
        raise ValueError("No chunks could be created.")

    for chunk in chunks:
        chunk["original_filename"] = original_filename

    print(f"Generated {len(chunks)} chunks.")

    embedder = Embedder()

    texts = [
        chunk["text"]
        for chunk in chunks
    ]

    embeddings = embedder.generate_embeddings(texts)

    print("Embeddings generated successfully.")

    vector_store = VectorStore()

    stored = vector_store.add_chunks(
        chunks,
        embeddings,
        source_type="upload",
        user_id=user_id
    )

    print(f"Stored {stored} chunks in ChromaDB.")

    return {
        "filename": file_path.name,
        "original_filename": original_filename,
        "total_chunks": stored,
        "message": "Document ingested successfully."
    }
