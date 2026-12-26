import sqlite3
from pathlib import Path


# =========================================================
# DATABASE CONFIGURATION
# =========================================================

BASE_DIR = Path(__file__).resolve().parent.parent

DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

DATABASE_PATH = DATA_DIR / "supportpilot.db"


# =========================================================
# DATABASE CONNECTION
# =========================================================

def get_connection():

    connection = sqlite3.connect(DATABASE_PATH)

    connection.row_factory = sqlite3.Row

    connection.execute("PRAGMA foreign_keys = ON")

    return connection


# =========================================================
# DATABASE INITIALIZATION
# =========================================================

def initialize_database():

    connection = get_connection()

    try:

        # -------------------------------------------------
        # USERS TABLE
        # -------------------------------------------------

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS users (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                name TEXT NOT NULL,

                email TEXT NOT NULL UNIQUE,

                password_hash BLOB NOT NULL,

                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP

            )
            """
        )

        # -------------------------------------------------
        # DOCUMENTS TABLE
        # -------------------------------------------------

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS documents (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                user_id INTEGER NOT NULL,

                stored_filename TEXT NOT NULL,

                original_filename TEXT NOT NULL,

                file_path TEXT NOT NULL,

                total_chunks INTEGER DEFAULT 0,

                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (user_id)
                    REFERENCES users(id)
                    ON DELETE CASCADE,

                UNIQUE(user_id, stored_filename)

            )
            """
        )

        # -------------------------------------------------
        # CONVERSATIONS TABLE
        # -------------------------------------------------

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS conversations (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                user_id INTEGER NOT NULL,

                title TEXT NOT NULL DEFAULT 'New conversation',

                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (user_id)
                    REFERENCES users(id)
                    ON DELETE CASCADE

            )
            """
        )

        # -------------------------------------------------
        # MESSAGES TABLE
        # -------------------------------------------------

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS messages (

                id INTEGER PRIMARY KEY AUTOINCREMENT,

                conversation_id INTEGER NOT NULL,

                role TEXT NOT NULL
                    CHECK (role IN ('user', 'assistant')),

                content TEXT NOT NULL,

                sources TEXT NOT NULL DEFAULT '[]',

                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (conversation_id)
                    REFERENCES conversations(id)
                    ON DELETE CASCADE

            )
            """
        )

        # -------------------------------------------------
        # DATABASE MIGRATIONS
        # -------------------------------------------------

        user_columns = [
            column["name"]
            for column in connection.execute(
                "PRAGMA table_info(users)"
            ).fetchall()
        ]

        if "role" not in user_columns:
            connection.execute(
                "ALTER TABLE users ADD COLUMN role TEXT NOT NULL DEFAULT 'customer'"
            )

        # Add sources column to existing databases

        columns = connection.execute(
            "PRAGMA table_info(messages)"
        ).fetchall()

        column_names = [
            column["name"] for column in columns
        ]

        if "sources" not in column_names:

            connection.execute(
                """
                ALTER TABLE messages
                ADD COLUMN sources TEXT NOT NULL DEFAULT '[]'
                """
            )

        # -------------------------------------------------
        # TICKETS
        # -------------------------------------------------

        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                ticket_number TEXT UNIQUE,
                user_id INTEGER NOT NULL,
                conversation_id INTEGER,
                subject TEXT NOT NULL,
                description TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT 'General',
                priority TEXT NOT NULL DEFAULT 'Medium',
                status TEXT NOT NULL DEFAULT 'Open',
                assigned_to INTEGER,
                feedback TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                FOREIGN KEY (conversation_id) REFERENCES conversations(id) ON DELETE SET NULL,
                FOREIGN KEY (assigned_to) REFERENCES users(id) ON DELETE SET NULL
            )
            """
        )

        # -------------------------------------------------
        # INDEXES
        # -------------------------------------------------

        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS
            idx_documents_user_id
            ON documents(user_id)
            """
        )

        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS
            idx_conversations_user_id
            ON conversations(user_id)
            """
        )

        connection.execute(
            """
            CREATE INDEX IF NOT EXISTS
            idx_messages_conversation_id
            ON messages(conversation_id)
            """
        )

        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_tickets_user_id ON tickets(user_id)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_tickets_status ON tickets(status)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_tickets_created_at ON tickets(created_at)"
        )

        connection.commit()

        print("SupportPilot database initialized successfully.")

    except Exception:

        connection.rollback()

        raise

    finally:

        connection.close()


# =========================================================
# RUN DIRECTLY
# =========================================================

if __name__ == "__main__":

    initialize_database()