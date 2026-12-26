
from backend.ingestion.embedder import Embedder
from backend.ingestion.vector_store import VectorStore


# Initialize components
embedder = Embedder()
vector_store = VectorStore()

# Customer question
query = "How can I fix security vulnerabilities in IBM products?"

# Convert question into an embedding
query_embedding = embedder.generate_embeddings([query])[0]

# Search ChromaDB
results = vector_store.search(
    query_embedding,
    top_k=5
)

print("\nCustomer Question:", query)
print("\nRetrieved Results:")

for i, document in enumerate(results["documents"][0]):

    metadata = results["metadatas"][0][i]
    distance = results["distances"][0][i]

    print("\nResult:", i + 1)
    print("Document:", metadata["filename"])
    print("Title:", metadata["title"])
    print("Similarity distance:", round(distance, 4))
    print("Content:", document[:500])
    print("-" * 60)
