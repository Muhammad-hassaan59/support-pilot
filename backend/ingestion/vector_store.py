
from pathlib import Path

import chromadb


# ==========================================
# DATABASE CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parents[2]
DB_DIR = BASE_DIR / "data" / "chroma_db"


class VectorStore:

    def __init__(self):

        self.client = chromadb.PersistentClient(
            path=str(DB_DIR)
        )

        self.collection = self.client.get_or_create_collection(
            name="supportpilot_techqa",
            metadata={"hnsw:space": "cosine"}
        )

    # ==========================================
    # ADD DOCUMENT CHUNKS
    # ==========================================

    def add_chunks(
        self,
        chunks,
        embeddings,
        source_type="corpus",
        user_id=None
    ):

        # Uploaded documents must belong to a customer.
        if source_type == "upload" and user_id is None:
            raise ValueError(
                "user_id is required when adding uploaded documents."
            )

        ids = []
        documents = []
        metadatas = []

        for chunk in chunks:

            # Customer-specific IDs for uploaded documents.
            if source_type == "upload":
                chunk_id = (
                    f"user_{user_id}_"
                    f"{chunk['filename']}_"
                    f"{chunk['chunk_index']}"
                )

            else:
                # Preserve existing corpus ID format.
                chunk_id = (
                    f"{chunk['filename']}_"
                    f"{chunk['chunk_index']}"
                )

            metadata = {
                "filename": chunk["filename"],
                "original_filename": chunk.get(
                    "original_filename",
                    chunk["filename"]
                ),
                "title": chunk.get("title", "Unknown"),
                "chunk_index": chunk["chunk_index"],
                "source_type": source_type
            }

            if user_id is not None:
                metadata["user_id"] = int(user_id)

            ids.append(chunk_id)
            documents.append(chunk["text"])
            metadatas.append(metadata)

        if not ids:
            return 0

        self.collection.upsert(
            ids=ids,
            documents=documents,
            embeddings=embeddings.tolist(),
            metadatas=metadatas
        )

        return len(ids)

    # ==========================================
    # CHECK WHETHER DOCUMENT EXISTS
    # ==========================================

    def document_exists(
        self,
        original_filename,
        source_type="upload",
        user_id=None
    ):

        conditions = [
            {
                "original_filename": original_filename
            },
            {
                "source_type": source_type
            }
        ]

        if user_id is not None:
            conditions.append({
                "user_id": int(user_id)
            })

        results = self.collection.get(
            where={"$and": conditions},
            limit=1
        )

        return len(results["ids"]) > 0

    # ==========================================
    # SEARCH RELEVANT DOCUMENT CHUNKS
    # ==========================================

    def search(
        self,
        query_embedding,
        top_k=5,
        cve=None,
        source_type=None,
        user_id=None
    ):

        conditions = []

        if source_type:
            conditions.append({
                "source_type": source_type
            })

        if user_id is not None:
            conditions.append({
                "user_id": int(user_id)
            })

        search_options = {
            "query_embeddings": [
                query_embedding.tolist()
            ],
            "n_results": top_k
        }

        # Apply metadata filters.
        if conditions:

            if len(conditions) == 1:
                search_options["where"] = conditions[0]

            else:
                search_options["where"] = {
                    "$and": conditions
                }

        # Optional CVE text filtering.
        if cve:
            search_options["where_document"] = {
                "$contains": cve
            }

        return self.collection.query(
            **search_options
        )

    # ==========================================
    # DELETE CUSTOMER DOCUMENT
    # ==========================================

    def delete_document(
        self,
        stored_filename,
        user_id
    ):

        results = self.collection.get(
            where={
                "$and": [
                    {
                        "filename": stored_filename
                    },
                    {
                        "source_type": "upload"
                    },
                    {
                        "user_id": int(user_id)
                    }
                ]
            },
            include=["metadatas"]
        )

        ids = results.get("ids", [])

        if ids:
            self.collection.delete(
                ids=ids
            )

        return len(ids)
