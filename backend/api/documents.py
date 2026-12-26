import uuid
from pathlib import Path

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    HTTPException,
    Depends
)

from starlette.concurrency import run_in_threadpool

from backend.api.auth import get_current_user
from backend.database import get_connection
from backend.ingestion.pipeline import ingest_uploaded_file
from backend.ingestion.vector_store import VectorStore


router = APIRouter(
    prefix="/documents",
    tags=["Documents"]
)


BASE_DIR = Path(__file__).resolve().parents[2]
UPLOAD_DIR = BASE_DIR / "data" / "uploads"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}
MAX_FILE_SIZE = 10 * 1024 * 1024


# ==========================================
# UPLOAD DOCUMENT
# ==========================================

@router.post("/upload")
async def upload_document(
    file: UploadFile = File(...),
    current_user: dict = Depends(get_current_user)
):

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="Filename is missing."
        )

    original_filename = Path(file.filename).name
    extension = Path(original_filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Only PDF, DOCX and TXT files are allowed."
        )

    user_id = current_user["id"]

    vector_store = VectorStore()

    already_exists = await run_in_threadpool(
        vector_store.document_exists,
        original_filename,
        "upload",
        user_id
    )

    if already_exists:
        raise HTTPException(
            status_code=409,
            detail="You have already uploaded a document with this filename."
        )

    content = await file.read(MAX_FILE_SIZE + 1)

    if not content:
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is empty."
        )

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail="File size must not exceed 10 MB."
        )

    stored_filename = f"{uuid.uuid4().hex}{extension}"

    file_path = UPLOAD_DIR / stored_filename

    try:

        file_path.write_bytes(content)

        ingestion_result = await run_in_threadpool(
            ingest_uploaded_file,
            file_path,
            original_filename,
            user_id
        )

        connection = get_connection()

        try:

            cursor = connection.execute(
                """
                INSERT INTO documents (
                    user_id,
                    stored_filename,
                    original_filename,
                    file_path,
                    total_chunks
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    user_id,
                    stored_filename,
                    original_filename,
                    str(file_path),
                    ingestion_result["total_chunks"]
                )
            )

            connection.commit()

            document_id = cursor.lastrowid

        finally:
            connection.close()

        return {
            "message": "Document uploaded successfully.",
            "document": {
                "id": document_id,
                "original_filename": original_filename,
                "stored_filename": stored_filename,
                "file_size": len(content),
                "file_type": extension,
                "total_chunks": ingestion_result["total_chunks"]
            }
        }

    except Exception as error:

        try:
            vector_store.delete_document(
                stored_filename,
                user_id
            )
        except Exception as cleanup_error:
            print(f"ChromaDB cleanup error: {cleanup_error}")

        if file_path.exists():
            file_path.unlink()

        if isinstance(error, HTTPException):
            raise error

        print(f"Document upload error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Document upload or processing failed."
        )

    finally:
        await file.close()


# ==========================================
# LIST CUSTOMER DOCUMENTS
# ==========================================

@router.get("/")
def get_documents(
    current_user: dict = Depends(get_current_user)
):

    connection = get_connection()

    try:

        documents = connection.execute(
            """
            SELECT
                id,
                original_filename,
                stored_filename,
                total_chunks,
                created_at
            FROM documents
            WHERE user_id = ?
            ORDER BY created_at DESC
            """,
            (current_user["id"],)
        ).fetchall()

        return {
            "documents": [
                dict(document)
                for document in documents
            ],
            "total": len(documents)
        }

    finally:
        connection.close()


# ==========================================
# DELETE CUSTOMER DOCUMENT
# ==========================================

@router.delete("/{document_id}")
def delete_document(
    document_id: int,
    current_user: dict = Depends(get_current_user)
):

    connection = get_connection()

    try:

        document = connection.execute(
            """
            SELECT *
            FROM documents
            WHERE id = ? AND user_id = ?
            """,
            (
                document_id,
                current_user["id"]
            )
        ).fetchone()

        if document is None:
            raise HTTPException(
                status_code=404,
                detail="Document not found."
            )

        stored_filename = document["stored_filename"]

        file_path = Path(document["file_path"]).resolve()

        # Ensure the stored path belongs to the uploads directory.
        if file_path.parent != UPLOAD_DIR.resolve():
            raise HTTPException(
                status_code=400,
                detail="Invalid document storage path."
            )

        vector_store = VectorStore()

        deleted_chunks = vector_store.delete_document(
            stored_filename,
            current_user["id"]
        )

        # Delete the physical file.
        if file_path.exists():
            file_path.unlink()

        # Delete the SQLite record.
        connection.execute(
            """
            DELETE FROM documents
            WHERE id = ? AND user_id = ?
            """,
            (
                document_id,
                current_user["id"]
            )
        )

        connection.commit()

        return {
            "message": "Document deleted successfully.",
            "document_id": document_id,
            "deleted_chunks": deleted_chunks
        }

    except HTTPException:
        connection.rollback()
        raise

    except Exception as error:
        connection.rollback()

        print(f"Document deletion error: {error}")

        raise HTTPException(
            status_code=500,
            detail="Document deletion failed."
        )

    finally:
        connection.close()
