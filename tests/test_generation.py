import re

from backend.ingestion.embedder import Embedder
from backend.ingestion.vector_store import VectorStore
from backend.generation.generator import AnswerGenerator


# ==========================================
# 1. INITIALIZE COMPONENTS
# ==========================================

print("\nInitializing SupportPilot...")

embedder = Embedder()
vector_store = VectorStore()
generator = AnswerGenerator()

print("All components initialized successfully.")


# ==========================================
# 2. CUSTOMER QUESTION
# ==========================================

query = (
    "How can I mitigate CVE-2017-1000366 "
    "affecting IBM Storwize V7000 Unified?"
)

print("\nCUSTOMER QUESTION:")
print(query)


# ==========================================
# 3. GENERATE QUESTION EMBEDDING
# ==========================================

print("\nGenerating question embedding...")

query_embedding = embedder.generate_embeddings(
    [query]
)[0]


# ==========================================
# 4. SEARCH FOR THE REQUESTED CVE
# ==========================================

print("\nSearching the vector database...")

cve_match = re.search(
    r"CVE-\d{4}-\d{4,7}",
    query.upper()
)

requested_cve = (
    cve_match.group(0)
    if cve_match
    else None
)

results = vector_store.search(
    query_embedding,
    top_k=10,
    cve=requested_cve
)


# ==========================================
# 5. IDENTIFY MATCHING SOURCE DOCUMENTS
# ==========================================

matching_filenames = set()

if requested_cve:

    # Identify the product mentioned in the question.
    product_name = "IBM Storwize V7000 Unified"

    for i, document in enumerate(results["documents"][0]):

        metadata = results["metadatas"][0][i]

        title = metadata["title"].upper()
        document_text = (
            title + " " + document
        ).upper()

        document_cves = set(
            re.findall(
                r"CVE-\d{4}-\d{4,7}",
                document_text
            )
        )

        # Require both the requested CVE and product
        # to match the source document title.
        if (
            requested_cve in document_cves
            and product_name.upper() in title
        ):
            matching_filenames.add(metadata["filename"])


# ==========================================
# 6. FETCH ALL CHUNKS FROM MATCHING DOCUMENTS
# ==========================================

print("\nFetching all chunks from matching documents...")

retrieved_chunks = []

for filename in sorted(matching_filenames):

    document_results = vector_store.collection.get(
        where={"filename": filename},
        include=["documents", "metadatas"]
    )

    for document, metadata in zip(
        document_results["documents"],
        document_results["metadatas"]
    ):

        retrieved_chunks.append({
            "filename": metadata["filename"],
            "title": metadata["title"],
            "chunk_index": metadata["chunk_index"],
            "text": document
        })


# Sort chunks into their original document order.
retrieved_chunks.sort(
    key=lambda chunk: (
        chunk["filename"],
        chunk["chunk_index"]
    )
)


# ==========================================
# 7. DISPLAY RETRIEVED DOCUMENT EVIDENCE
# ==========================================

print("\n" + "=" * 60)
print("RETRIEVED DOCUMENT EVIDENCE")
print("=" * 60)

print("Requested CVE:", requested_cve)
print("Matching documents:", len(matching_filenames))
print("Total retrieved chunks:", len(retrieved_chunks))

for i, chunk in enumerate(retrieved_chunks, start=1):

    print("\n" + "-" * 60)
    print(f"Result {i}")
    print("Filename:", chunk["filename"])
    print("Title:", chunk["title"])
    print("Chunk index:", chunk["chunk_index"])
    print("Content:")
    print(chunk["text"])


# ==========================================
# 8. GENERATE ANSWER USING OLLAMA
# ==========================================

if not retrieved_chunks:

    answer = (
        "I could not find documentation matching "
        "the requested CVE identifier."
    )

else:

    print("\nGenerating answer using Ollama...")

    answer = generator.generate_answer(
        question=query,
        retrieved_chunks=retrieved_chunks
    )


# ==========================================
# 9. DISPLAY FINAL ANSWER
# ==========================================

print("\n" + "=" * 60)
print("SUPPORTPILOT GENERATED ANSWER")
print("=" * 60)

print(answer)

print("\n" + "=" * 60)
print("TEST COMPLETED")
print("=" * 60)
