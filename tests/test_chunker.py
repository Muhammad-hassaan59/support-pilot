
from backend.ingestion.loader import load_documents
from backend.ingestion.chunker import chunk_document


documents = list(load_documents(limit=3))

total_chunks = 0

for document in documents:

    chunks = chunk_document(document)

    total_chunks += len(chunks)

    print("\nDocument:", document["filename"])
    print("Title:", document["title"])
    print("Chunks created:", len(chunks))

    if chunks:
        print("First chunk preview:")
        print(chunks[0]["text"][:300])

print("\nTotal chunks created:", total_chunks)
