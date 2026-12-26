
def chunk_text(text, chunk_size=1000, overlap=150):
    """
    Divide text into smaller chunks with overlapping content.
    """

    if chunk_size <= 0:
        raise ValueError("Chunk size must be positive.")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("Overlap must be between 0 and chunk size.")

    chunks = []
    start = 0

    while start < len(text):

        end = min(start + chunk_size, len(text))

        # Prefer ending at a word or paragraph boundary.
        if end < len(text):
            boundary = max(
                text.rfind("\n", start, end),
                text.rfind(" ", start, end)
            )

            if boundary > start + int(chunk_size * 0.7):
                end = boundary

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end >= len(text):
            break

        start = end - overlap

    return chunks


def chunk_document(document, chunk_size=1000, overlap=150):
    """
    Chunk a document while preserving its source information.
    """

    text_chunks = chunk_text(
        document["text"],
        chunk_size,
        overlap
    )

    results = []

    for index, chunk in enumerate(text_chunks):

        results.append({
            "filename": document["filename"],
            "title": document["title"],
            "chunk_index": index,
            "text": chunk
        })

    return results
