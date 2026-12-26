
from backend.ingestion.loader import load_documents


documents = list(load_documents(limit=3))

print("Documents loaded:", len(documents))

for document in documents:
    print("\nFilename:", document["filename"])
    print("Title:", document["title"])
    print("Text length:", len(document["text"]))
    print("Preview:", document["text"][:200])
