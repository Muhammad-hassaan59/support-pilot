from backend.database import get_connection


def classify_ticket(question):
    text = question.lower()

    if any(word in text for word in (
        "password", "login", "account", "wifi", "network",
        "computer", "laptop", "software", "server", "internet"
    )):
        category = "IT"
    elif any(word in text for word in (
        "salary", "leave", "holiday", "employee", "hr"
    )):
        category = "HR"
    elif any(word in text for word in (
        "payment", "invoice", "billing", "refund", "accounting"
    )):
        category = "Accounts"
    else:
        category = "General"

    if any(word in text for word in (
        "urgent", "emergency", "critical", "immediately"
    )):
        priority = "Urgent"
    elif any(word in text for word in (
        "not working", "unable", "blocked", "cannot access"
    )):
        priority = "High"
    else:
        priority = "Medium"

    return category, priority


def create_ticket(user_id, conversation_id, question):
    category, priority = classify_ticket(question)
    connection = get_connection()

    try:
        existing = connection.execute(
            """
            SELECT * FROM tickets
            WHERE user_id = ?
              AND conversation_id = ?
              AND description = ?
              AND status NOT IN ('Solved', 'Closed')
            ORDER BY id DESC LIMIT 1
            """,
            (user_id, conversation_id, question)
        ).fetchone()

        if existing:
            return dict(existing)

        subject = " ".join(question.strip().split())[:100] or "Support request"
        cursor = connection.execute(
            """
            INSERT INTO tickets (
                user_id, conversation_id, subject, description,
                category, priority, status
            )
            VALUES (?, ?, ?, ?, ?, ?, 'Open')
            """,
            (user_id, conversation_id, subject, question, category, priority)
        )
        ticket_id = cursor.lastrowid
        ticket_number = f"SP-{ticket_id:06d}"

        connection.execute(
            "UPDATE tickets SET ticket_number = ? WHERE id = ?",
            (ticket_number, ticket_id)
        )
        connection.commit()

        ticket = connection.execute(
            "SELECT * FROM tickets WHERE id = ?", (ticket_id,)
        ).fetchone()
        return dict(ticket)

    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
