from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.database import get_connection
from backend.api.auth import get_current_user

router = APIRouter(prefix="/tickets", tags=["Ticket Management"])

VALID_STATUSES = ["Open", "In-Progress", "Waiting for User", "Solved", "Closed"]
VALID_PRIORITIES = ["Low", "Medium", "High", "Urgent"]


class TicketUpdate(BaseModel):
    status: Optional[str] = None
    priority: Optional[str] = None
    assigned_to: Optional[int] = None


class TicketFeedback(BaseModel):
    feedback: str


def require_admin(user):
    if user.get("role") != "admin":
        raise HTTPException(status_code=403, detail="Admin access required.")


@router.get("/metrics")
def ticket_metrics(current_user: dict = Depends(get_current_user)):
    require_admin(current_user)
    connection = get_connection()
    try:
        total = connection.execute(
            "SELECT COUNT(*) AS count FROM tickets"
        ).fetchone()["count"]

        statuses = {value: 0 for value in VALID_STATUSES}
        for row in connection.execute(
            "SELECT status, COUNT(*) AS count FROM tickets GROUP BY status"
        ).fetchall():
            statuses[row["status"]] = row["count"]

        priorities = {}
        for row in connection.execute(
            "SELECT priority, COUNT(*) AS count FROM tickets GROUP BY priority"
        ).fetchall():
            priorities[row["priority"]] = row["count"]

        return {
            "total": total,
            "statuses": statuses,
            "priorities": priorities,
            "open": statuses["Open"],
            "in_progress": statuses["In-Progress"],
            "waiting": statuses["Waiting for User"],
            "solved": statuses["Solved"],
            "closed": statuses["Closed"],
        }
    finally:
        connection.close()


@router.get("/")
def list_tickets(current_user: dict = Depends(get_current_user)):
    connection = get_connection()
    try:
        if current_user.get("role") == "admin":
            rows = connection.execute(
                """
                SELECT tickets.*, users.name AS customer_name,
                       users.email AS customer_email
                FROM tickets JOIN users ON users.id = tickets.user_id
                ORDER BY tickets.created_at DESC
                """
            ).fetchall()
        else:
            rows = connection.execute(
                """
                SELECT * FROM tickets
                WHERE user_id = ?
                ORDER BY created_at DESC
                """,
                (current_user["id"],)
            ).fetchall()
        return {"tickets": [dict(row) for row in rows]}
    finally:
        connection.close()


@router.get("/{ticket_id}")
def get_ticket(ticket_id: int, current_user: dict = Depends(get_current_user)):
    connection = get_connection()
    try:
        ticket = connection.execute(
            """
            SELECT tickets.*, users.name AS customer_name,
                   users.email AS customer_email
            FROM tickets JOIN users ON users.id = tickets.user_id
            WHERE tickets.id = ?
            """,
            (ticket_id,)
        ).fetchone()

        if not ticket:
            raise HTTPException(status_code=404, detail="Ticket not found.")
        if current_user.get("role") != "admin" and ticket["user_id"] != current_user["id"]:
            raise HTTPException(status_code=404, detail="Ticket not found.")

        data = dict(ticket)
        messages = []
        if ticket["conversation_id"] is not None:
            messages = connection.execute(
                """
                SELECT role, content, created_at FROM messages
                WHERE conversation_id = ? ORDER BY id ASC
                """,
                (ticket["conversation_id"],)
            ).fetchall()
        data["conversation_messages"] = [dict(row) for row in messages]
        return {"ticket": data}
    finally:
        connection.close()


@router.patch("/{ticket_id}")
def update_ticket(
    ticket_id: int,
    request: TicketUpdate,
    current_user: dict = Depends(get_current_user)
):
    require_admin(current_user)
    if request.status is None and request.priority is None and request.assigned_to is None:
        raise HTTPException(status_code=400, detail="No ticket fields supplied.")
    if request.status is not None and request.status not in VALID_STATUSES:
        raise HTTPException(status_code=400, detail="Invalid ticket status.")
    if request.priority is not None and request.priority not in VALID_PRIORITIES:
        raise HTTPException(status_code=400, detail="Invalid ticket priority.")

    connection = get_connection()
    try:
        if not connection.execute(
            "SELECT id FROM tickets WHERE id = ?", (ticket_id,)
        ).fetchone():
            raise HTTPException(status_code=404, detail="Ticket not found.")

        updates, values = [], []
        if request.status is not None:
            updates.append("status = ?")
            values.append(request.status)
        if request.priority is not None:
            updates.append("priority = ?")
            values.append(request.priority)
        if request.assigned_to is not None:
            agent = connection.execute(
                "SELECT id FROM users WHERE id = ?", (request.assigned_to,)
            ).fetchone()
            if not agent:
                raise HTTPException(status_code=404, detail="Assigned user not found.")
            updates.append("assigned_to = ?")
            values.append(request.assigned_to)

        updates.append("updated_at = CURRENT_TIMESTAMP")
        values.append(ticket_id)
        connection.execute(
            f"UPDATE tickets SET {', '.join(updates)} WHERE id = ?", values
        )
        connection.commit()
        updated = connection.execute(
            "SELECT * FROM tickets WHERE id = ?", (ticket_id,)
        ).fetchone()
        return {"message": "Ticket updated successfully.", "ticket": dict(updated)}
    finally:
        connection.close()


@router.post("/{ticket_id}/feedback")
def submit_feedback(
    ticket_id: int,
    request: TicketFeedback,
    current_user: dict = Depends(get_current_user)
):
    feedback = request.feedback.strip().lower()
    if feedback not in ("up", "down"):
        raise HTTPException(status_code=400, detail="Feedback must be 'up' or 'down'.")

    connection = get_connection()
    try:
        ticket = connection.execute(
            "SELECT * FROM tickets WHERE id = ? AND user_id = ?",
            (ticket_id, current_user["id"])
        ).fetchone()
        if not ticket:
            raise HTTPException(status_code=404, detail="Ticket not found.")

        new_status = "Open" if feedback == "down" else ticket["status"]
        connection.execute(
            """
            UPDATE tickets SET feedback = ?, status = ?,
                updated_at = CURRENT_TIMESTAMP WHERE id = ?
            """,
            (feedback, new_status, ticket_id)
        )
        connection.commit()
        return {
            "message": "Ticket reopened for further support." if feedback == "down"
                       else "Thank you for your feedback.",
            "status": new_status
        }
    finally:
        connection.close()
