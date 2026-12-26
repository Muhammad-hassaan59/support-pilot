
from backend.ingestion.loader import load_documents
from backend.ingestion.chunker import chunk_document
from backend.ingestion.embedder import Embedder


documents = list(load_documents(limit=3))

all_chunks = []

for document in documents:
    chunks = chunk_document(document)
    all_chunks.extend(chunks)


texts = [chunk["text"] for chunk in all_chunks]

embedder = Embedder()

embeddings = embedder.generate_embeddings(texts)

print("Total chunks:", len(texts))
print("Embedding shape:", embeddings.shape)
print("First embedding preview:", embeddings[0][:10])
print("Embedding dimensions:", len(embeddings[0]))
