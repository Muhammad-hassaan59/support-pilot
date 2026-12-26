
import json
import re
import time
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

from backend.api.auth import get_current_user
from backend.database import get_connection
from backend.ingestion.embedder import Embedder
from backend.ingestion.vector_store import VectorStore
from backend.generation.generator import AnswerGenerator


from backend.services.ticket_service import create_ticket


router = APIRouter(
    prefix="/chat",
    tags=["Customer Chat"]
)

# ==========================================
# INITIALIZE COMPONENTS
# ==========================================

embedder = Embedder()
vector_store = VectorStore()
generator = AnswerGenerator()

TOP_K = 5
MAX_DISTANCE = 0.75


# ==========================================
# REQUEST MODEL
# ==========================================

class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    conversation_id: Optional[int] = None


# ==========================================
# DATABASE HELPERS
# ==========================================

def create_conversation(user_id, title="New conversation"):
    connection = get_connection()
    try:
        cursor = connection.execute(
            """
            INSERT INTO conversations (user_id, title)
            VALUES (?, ?)
            """,
            (user_id, title)
        )
        connection.commit()
        return cursor.lastrowid
    finally:
        connection.close()


def save_message(conversation_id, role, content, sources=None):
    connection = get_connection()
    try:
        connection.execute(
            """
            INSERT INTO messages (
                conversation_id, role, content, sources
            )
            VALUES (?, ?, ?, ?)
            """,
            (
                conversation_id,
                role,
                content,
                json.dumps(sources or [])
            )
        )

        connection.execute(
            """
            UPDATE conversations
            SET updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (conversation_id,)
        )

        connection.commit()
    finally:
        connection.close()


def verify_conversation_owner(conversation_id, user_id):
    connection = get_connection()
    try:
        conversation = connection.execute(
            """
            SELECT id FROM conversations
            WHERE id = ? AND user_id = ?
            """,
            (conversation_id, user_id)
        ).fetchone()

        return conversation is not None
    finally:
        connection.close()


def get_recent_history(conversation_id, limit=10):
    connection = get_connection()
    try:
        messages = connection.execute(
            """
            SELECT role, content
            FROM messages
            WHERE conversation_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (conversation_id, limit)
        ).fetchall()

        return [
            {
                "role": message["role"],
                "content": message["content"]
            }
            for message in reversed(messages)
        ]
    finally:
        connection.close()


# ==========================================
# QUESTION ROUTER
# ==========================================

def is_general_conversation(question):

    text = question.strip().lower()
    text = re.sub(r"[^\w\s]", "", text)
    text = re.sub(r"\s+", " ", text)

    patterns = [
        r"^(hi|hello|hey)$",
        r"^good morning$",
        r"^good afternoon$",
        r"^good evening$",
        r"^how are you( doing)?( today)?$",
        r"^how are things( going)?$",
        r"^how is it going$",
        r"^whats up$",
        r"^thank you$",
        r"^thanks( a lot)?$",
        r"^thank you so much$",
        r"^bye$",
        r"^goodbye$",
        r"^see you( later)?$",
        r"^(who are you|what are you)$"
    ]

    return any(re.fullmatch(pattern, text) for pattern in patterns)


# ==========================================
# AI CONVERSATION MODEL
# ==========================================

def generate_conversation_response(question, history):

    messages = [
        {
            "role": "system",
            "content": (
                "You are SupportPilot, a friendly and professional "
                "AI customer support assistant. Handle greetings, "
                "small talk, introductions, thanks and casual "
                "conversation naturally. Keep responses concise. "
                "Do not invent company policies or technical "
                "support procedures. For company support questions, "
                "use the organization's uploaded knowledge documents."
            )
        }
    ]

    for message in history[-10:]:
        if message["role"] in ["user", "assistant"]:
            messages.append({
                "role": message["role"],
                "content": message["content"]
            })

    messages.append({
        "role": "user",
        "content": question
    })

    try:
        response = generator.client.chat.completions.create(
            model=generator.model,
            messages=messages,
            temperature=0.7,
            max_completion_tokens=300
        )

        return response.choices[0].message.content.strip()

    except Exception as error:
        print("Conversation generation error:", error)
        return (
            "I'm having trouble responding right now. "
            "Please try again in a moment."
        )


# ==========================================
# DOCUMENT RAG PROCESSING
# ==========================================

def process_document_question(question, user_id, conversation_id):

    start_time = time.time()

    cve_match = re.search(
        r"CVE-\d{4}-\d{4,7}",
        question,
        re.IGNORECASE
    )

    requested_cve = (
        cve_match.group(0).upper()
        if cve_match else None
    )

    embedding_start = time.time()

    query_embedding = embedder.generate_embeddings(
        [question]
    )[0]

    embedding_time = time.time() - embedding_start

    retrieval_start = time.time()

    results = vector_store.search(
        query_embedding=query_embedding,
        top_k=TOP_K,
        cve=requested_cve,
        source_type="upload",
        user_id=user_id
    )

    retrieval_time = time.time() - retrieval_start

    distances = results.get("distances", [[]])

    if not distances or not distances[0]:
        ticket = create_ticket(user_id, conversation_id, question)
        return {
            "answer": (
                "I couldn't find relevant information in your uploaded documents. "
                f"I've created support ticket {ticket['ticket_number']} for you."
            ),
            "sources": [],
            "ticket": ticket
        }

    if min(distances[0]) > MAX_DISTANCE:
        ticket = create_ticket(user_id, conversation_id, question)
        return {
            "answer": (
                "I couldn't find reliable information in your uploaded documents. "
                f"I've created support ticket {ticket['ticket_number']} for you."
            ),
            "sources": [],
            "ticket": ticket
        }

    documents = results.get("documents", [[]])
    metadatas = results.get("metadatas", [[]])

    retrieved_chunks = []

    if documents and documents[0]:
        for index, content in enumerate(documents[0]):

            metadata = (
                metadatas[0][index]
                if metadatas and metadatas[0]
                else {}
            )

            retrieved_chunks.append({
                "content": content,
                "metadata": metadata,
                "distance": (
                    distances[0][index]
                    if index < len(distances[0])
                    else 1.0
                )
            })

    # CVE lookup
    if requested_cve:
        try:
            all_results = vector_store.collection.get(
                where={
                    "$and": [
                        {"source_type": "upload"},
                        {"user_id": int(user_id)}
                    ]
                },
                include=["documents", "metadatas"]
            )

            all_documents = all_results.get("documents", [])
            all_metadatas = all_results.get("metadatas", [])

            for index, content in enumerate(all_documents):

                metadata = (
                    all_metadatas[index]
                    if index < len(all_metadatas)
                    else {}
                )

                if requested_cve in content.upper():
                    retrieved_chunks.append({
                        "content": content,
                        "metadata": metadata,
                        "distance": 0
                    })

        except Exception as error:
            print("CVE lookup warning:", error)

    # Remove duplicates
    unique_chunks = []
    seen_content = set()

    for chunk in retrieved_chunks:
        if chunk["content"] not in seen_content:
            seen_content.add(chunk["content"])
            unique_chunks.append(chunk)

    unique_chunks.sort(key=lambda item: item["distance"])

    if not unique_chunks:
        ticket = create_ticket(user_id, conversation_id, question)
        return {
            "answer": (
                "I couldn't find relevant information in your uploaded documents. "
                f"Your support ticket is {ticket['ticket_number']}."
            ),
            "sources": [],
            "ticket": ticket
        }

    # Prepare context
    context = []

    for chunk in unique_chunks:
        metadata = chunk["metadata"]

        context.append({
            "content": chunk["content"],
            "filename": metadata.get("filename", ""),
            "original_filename": metadata.get(
                "original_filename", ""
            ),
            "title": metadata.get("title", "")
        })

    # Generate document-based answer
    generation_start = time.time()

    try:
        answer = generator.generate_answer(
            question=question,
            retrieved_chunks=context
        )

    except RuntimeError as error:
        print("Document generation error:", error)

        return {
            "answer": (
                "I'm temporarily unable to generate an answer "
                "because the AI service is unavailable. "
                "Please try again shortly."
            ),
            "sources": []
        }

    generation_time = time.time() - generation_start

    # Prepare sources
    sources = []
    seen_sources = set()

    for chunk in unique_chunks:
        metadata = chunk["metadata"]

        source = {
            "filename": metadata.get("filename", ""),
            "original_filename": metadata.get(
                "original_filename", ""
            ),
            "title": metadata.get("title", "")
        }

        source_key = (
            source["filename"],
            source["original_filename"]
        )

        if source_key not in seen_sources:
            seen_sources.add(source_key)
            sources.append(source)

    print(
        f"Embedding: {embedding_time:.2f}s | "
        f"Retrieval: {retrieval_time:.2f}s | "
        f"Generation: {generation_time:.2f}s | "
        f"Total: {time.time() - start_time:.2f}s"
    )

    return {
        "answer": answer,
        "sources": sources
    }


# ==========================================
# CREATE CONVERSATION
# ==========================================

@router.post("/conversations")
def new_conversation(
    current_user: dict = Depends(get_current_user)
):
    conversation_id = create_conversation(current_user["id"])

    return {
        "conversation_id": conversation_id,
        "title": "New conversation"
    }


# ==========================================
# LIST CONVERSATIONS
# ==========================================

@router.get("/conversations")
def get_conversations(
    current_user: dict = Depends(get_current_user)
):
    connection = get_connection()

    try:
        conversations = connection.execute(
            """
            SELECT id, title, created_at, updated_at
            FROM conversations
            WHERE user_id = ?
            ORDER BY updated_at DESC
            """,
            (current_user["id"],)
        ).fetchall()

        return {
            "conversations": [
                dict(conversation)
                for conversation in conversations
            ]
        }
    finally:
        connection.close()


# ==========================================
# GET CONVERSATION HISTORY
# ==========================================

@router.get("/conversations/{conversation_id}")
def get_conversation(
    conversation_id: int,
    current_user: dict = Depends(get_current_user)
):
    connection = get_connection()

    try:
        conversation = connection.execute(
            """
            SELECT id, title, created_at, updated_at
            FROM conversations
            WHERE id = ? AND user_id = ?
            """,
            (conversation_id, current_user["id"])
        ).fetchone()

        if not conversation:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found."
            )

        messages = connection.execute(
            """
            SELECT id, role, content, sources, created_at
            FROM messages
            WHERE conversation_id = ?
            ORDER BY id ASC
            """,
            (conversation_id,)
        ).fetchall()

        message_list = []

        for message in messages:
            message_data = dict(message)

            try:
                message_data["sources"] = json.loads(
                    message_data.get("sources") or "[]"
                )
            except (json.JSONDecodeError, TypeError):
                message_data["sources"] = []

            message_list.append(message_data)

        return {
            "conversation": dict(conversation),
            "messages": message_list
        }

    finally:
        connection.close()


# ==========================================
# RENAME CONVERSATION
# ==========================================

@router.patch("/conversations/{conversation_id}")
def rename_conversation(
    conversation_id: int,
    payload: dict,
    current_user: dict = Depends(get_current_user)
):

    title = str(payload.get("title", "")).strip()

    if not title or len(title) > 100:
        raise HTTPException(
            status_code=400,
            detail="Title must contain 1 to 100 characters."
        )

    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            UPDATE conversations
            SET title = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ? AND user_id = ?
            """,
            (title, conversation_id, current_user["id"])
        )

        connection.commit()

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found."
            )

        return {
            "message": "Conversation renamed successfully.",
            "title": title
        }

    finally:
        connection.close()


# ==========================================
# DELETE CONVERSATION
# ==========================================

@router.delete("/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: int,
    current_user: dict = Depends(get_current_user)
):

    connection = get_connection()

    try:
        cursor = connection.execute(
            """
            DELETE FROM conversations
            WHERE id = ? AND user_id = ?
            """,
            (conversation_id, current_user["id"])
        )

        connection.commit()

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="Conversation not found."
            )

        return {
            "message": "Conversation deleted successfully."
        }

    finally:
        connection.close()


# ==========================================
# ASK QUESTION
# ==========================================

@router.post("/ask")
async def ask_question(
    request: ChatRequest,
    current_user: dict = Depends(get_current_user)
):

    question = request.question.strip()

    if not question:
        raise HTTPException(
            status_code=400,
            detail="Question cannot be empty."
        )

    user_id = current_user["id"]
    conversation_id = request.conversation_id

    if conversation_id is None:
        conversation_id = create_conversation(
            user_id,
            title=question[:60]
        )

    elif not verify_conversation_owner(
        conversation_id,
        user_id
    ):
        raise HTTPException(
            status_code=404,
            detail="Conversation not found."
        )

    # Load previous conversation history
    history = get_recent_history(conversation_id)

    # Save user message
    save_message(
        conversation_id,
        "user",
        question
    )

    # Route to conversation model or RAG
    if is_general_conversation(question):

        answer = await run_in_threadpool(
            generate_conversation_response,
            question,
            history
        )

        result = {
            "answer": answer,
            "sources": []
        }

    else:

        result = await run_in_threadpool(
            process_document_question,
            question,
            user_id,
            conversation_id
        )

    # Save assistant answer and sources
    save_message(
        conversation_id,
        "assistant",
        result["answer"],
        result.get("sources", [])
    )

    return {
        "conversation_id": conversation_id,
        "answer": result["answer"],
        "sources": result.get("sources", []),
        "ticket": result.get("ticket")
    }
