from fastapi import APIRouter, HTTPException
from app.database import get_connection

router = APIRouter(
    prefix="/queues",
    tags=["Queues"]
)


# =========================================================
# CREATE QUEUE
# =========================================================

@router.post("/")
def create_queue(
    project_id: int,
    name: str,
    max_concurrency: int = 1,
    default_priority: int = 1,
    max_retries: int = 3
):
    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        # Check project exists
        cursor.execute(
            """
            SELECT id
            FROM projects
            WHERE id = %s
            """,
            (project_id,)
        )

        project = cursor.fetchone()

        if project is None:
            raise HTTPException(
                status_code=404,
                detail="Project not found"
            )

        cursor.execute(
            """
            INSERT INTO queues
            (
                project_id,
                name,
                max_concurrency,
                default_priority,
                max_retries
            )
            VALUES (%s, %s, %s, %s, %s)
            RETURNING
                id,
                project_id,
                name,
                max_concurrency,
                default_priority,
                max_retries,
                created_at
            """,
            (
                project_id,
                name,
                max_concurrency,
                default_priority,
                max_retries
            )
        )

        queue = cursor.fetchone()

        conn.commit()

        return {
            "id": queue[0],
            "project_id": queue[1],
            "name": queue[2],
            "max_concurrency": queue[3],
            "default_priority": queue[4],
            "max_retries": queue[5],
            "created_at": queue[6]
        }

    except HTTPException:
        raise

    except Exception as e:
        if conn:
            conn.rollback()

        raise HTTPException(
            status_code=400,
            detail=str(e)
        )

    finally:
        if cursor:
            cursor.close()

        if conn:
            conn.close()


# =========================================================
# GET ALL QUEUES
# =========================================================

@router.get("/")
def get_queues():

    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT
                id,
                project_id,
                name,
                max_concurrency,
                default_priority,
                max_retries,
                created_at
            FROM queues
            ORDER BY id
            """
        )

        queues = cursor.fetchall()

        return [
            {
                "id": queue[0],
                "project_id": queue[1],
                "name": queue[2],
                "max_concurrency": queue[3],
                "default_priority": queue[4],
                "max_retries": queue[5],
                "created_at": queue[6]
            }
            for queue in queues
        ]

    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )

    finally:
        if cursor:
            cursor.close()

        if conn:
            conn.close()


# =========================================================
# GET ONE QUEUE
# =========================================================

@router.get("/{queue_id}")
def get_queue(queue_id: int):

    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT
                id,
                project_id,
                name,
                max_concurrency,
                default_priority,
                max_retries,
                created_at
            FROM queues
            WHERE id = %s
            """,
            (queue_id,)
        )

        queue = cursor.fetchone()

        if queue is None:
            raise HTTPException(
                status_code=404,
                detail="Queue not found"
            )

        return {
            "id": queue[0],
            "project_id": queue[1],
            "name": queue[2],
            "max_concurrency": queue[3],
            "default_priority": queue[4],
            "max_retries": queue[5],
            "created_at": queue[6]
        }

    except HTTPException:
        raise

    except Exception as e:
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )

    finally:
        if cursor:
            cursor.close()

        if conn:
            conn.close()


# =========================================================
# DELETE QUEUE
# =========================================================

@router.delete("/{queue_id}")
def delete_queue(queue_id: int):

    conn = None
    cursor = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            DELETE FROM queues
            WHERE id = %s
            RETURNING id, project_id, name
            """,
            (queue_id,)
        )

        queue = cursor.fetchone()

        if queue is None:
            raise HTTPException(
                status_code=404,
                detail="Queue not found"
            )

        conn.commit()

        return {
            "message": "Queue deleted successfully",
            "id": queue[0],
            "project_id": queue[1],
            "name": queue[2]
        }

    except HTTPException:
        raise

    except Exception as e:
        if conn:
            conn.rollback()

        raise HTTPException(
            status_code=400,
            detail=str(e)
        )

    finally:
        if cursor:
            cursor.close()

        if conn:
            conn.close()