import pytest
from app.database import get_connection


def test_database_connection():
    conn = get_connection()
    assert conn is not None
    conn.close()


def test_jobs_table_exists():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT EXISTS (
            SELECT FROM information_schema.tables
            WHERE table_name = 'jobs'
        )
    """)

    exists = cursor.fetchone()[0]

    cursor.close()
    conn.close()

    assert exists is True


def test_jobs_have_required_columns():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT column_name
        FROM information_schema.columns
        WHERE table_name = 'jobs'
    """)

    columns = {row[0] for row in cursor.fetchall()}

    cursor.close()
    conn.close()

    required_columns = {
        "id",
        "job_name",
        "status",
        "priority",
        "run_at",
        "retry_count",
        "max_retries",
        "worker_id",
    }

    assert required_columns.issubset(columns)