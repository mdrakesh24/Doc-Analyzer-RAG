from contextlib import contextmanager
import sqlite3
import uuid
from pathlib import Path


DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATABASE_PATH = DATA_DIR / "chat_history.sqlite3"


@contextmanager
def _connect():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database():
    with _connect() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS chats (
                id TEXT PRIMARY KEY,
                email TEXT NOT NULL,
                title TEXT NOT NULL,
                collection_name TEXT,
                document_name TEXT,
                document_hash TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS chats_email_updated
                ON chats(email, updated_at DESC);
            CREATE TABLE IF NOT EXISTS messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chat_id TEXT NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
                role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )


def create_chat(email):
    chat_id = uuid.uuid4().hex
    with _connect() as connection:
        connection.execute(
            "INSERT INTO chats (id, email, title) VALUES (?, ?, ?)",
            (chat_id, email, "New chat"),
        )
    return chat_id


def list_chats(email):
    with _connect() as connection:
        rows = connection.execute(
            """
            SELECT id, title, document_name, updated_at
            FROM chats
            WHERE email = ?
            ORDER BY updated_at DESC
            """,
            (email,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_chat(chat_id, email):
    with _connect() as connection:
        row = connection.execute(
            "SELECT * FROM chats WHERE id = ? AND email = ?",
            (chat_id, email),
        ).fetchone()
    return dict(row) if row else None


def save_document(chat_id, email, collection_name, document_name, document_hash):
    with _connect() as connection:
        cursor = connection.execute(
            """
            UPDATE chats
            SET collection_name = ?, document_name = ?, document_hash = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ? AND email = ?
            """,
            (collection_name, document_name, document_hash, chat_id, email),
        )
        if cursor.rowcount != 1:
            raise ValueError("The selected chat could not be found.")


def add_message(chat_id, role, content):
    with _connect() as connection:
        connection.execute(
            "INSERT INTO messages (chat_id, role, content) VALUES (?, ?, ?)",
            (chat_id, role, content),
        )
        connection.execute(
            "UPDATE chats SET updated_at = CURRENT_TIMESTAMP WHERE id = ?",
            (chat_id,),
        )


def list_messages(chat_id):
    with _connect() as connection:
        rows = connection.execute(
            """
            SELECT role, content
            FROM messages
            WHERE chat_id = ?
            ORDER BY id
            """,
            (chat_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def set_chat_title_if_new(chat_id, title):
    with _connect() as connection:
        connection.execute(
            """
            UPDATE chats
            SET title = ?, updated_at = CURRENT_TIMESTAMP
            WHERE id = ? AND title = 'New chat'
            """,
            (title[:60], chat_id),
        )
