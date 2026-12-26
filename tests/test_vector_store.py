
from backend.ingestion.loader import load_documents
from backend.ingestion.chunker import chunk_document
from backend.ingestion.embedder import Embedder
from backend.ingestion.vector_store import VectorStore


# Load three documents.
documents = list(load_documents(limit=3))

# Convert documents into chunks.
all_chunks = []

for document in documents:
    all_chunks.extend(chunk_document(document))

# Generate embeddings.
embedder = Embedder()

texts = [chunk["text"] for chunk in all_chunks]
embeddings = embedder.generate_embeddings(texts)

# Store chunks and embeddings.
vector_store = VectorStore()

stored_count = vector_store.add_chunks(
    all_chunks,
    embeddings
)

print("Chunks stored:", stored_count)
print("Database records:", vector_store.collection.count())

# Test semantic search.
query = "What are the security vulnerabilities in IBM products?"

query_embedding = embedder.generate_embeddings([query])[0]

results = vector_store.search(query_embedding, top_k=3)

print("\nSearch results:")

for i, document in enumerate(results["documents"][0]):

    metadata = results["metadatas"][0][i]
    distance = results["distances"][0][i]

    print("\nResult:", i + 1)
    print("Filename:", metadata["filename"])
    print("Title:", metadata["title"])
    print("Distance:", distance)
    print("Text:", document[:300])
