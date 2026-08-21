from fastapi import FastAPI
from app.database import get_connection
from datetime import datetime

app = FastAPI(title="Distributed Job Scheduler")


@app.get("/")
def home():
    return {"message": "Distributed Job Scheduler is running"}


# Create a new job
@app.post("/jobs")
def create_job(
    job_name: str,
    priority: int = 1,
    run_at: datetime = None,
    max_retries: int = 3
):
    conn = get_connection()
    cursor = conn.cursor()

    if run_at is None:
        cursor.execute(
            """
            INSERT INTO jobs
            (job_name, priority, max_retries)
            VALUES (%s, %s, %s)
            RETURNING id, job_name, status, priority,
                      run_at, retry_count, max_retries
            """,
            (job_name, priority, max_retries)
        )
    else:
        cursor.execute(
            """
            INSERT INTO jobs
            (job_name, priority, run_at, max_retries)
            VALUES (%s, %s, %s, %s)
            RETURNING id, job_name, status, priority,
                      run_at, retry_count, max_retries
            """,
            (job_name, priority, run_at, max_retries)
        )

    job = cursor.fetchone()

    conn.commit()
    cursor.close()
    conn.close()

    return {
        "id": job[0],
        "job_name": job[1],
        "status": job[2],
        "priority": job[3],
        "run_at": job[4],
        "retry_count": job[5],
        "max_retries": job[6]
    }


# Get all jobs
@app.get("/jobs")
def get_jobs():
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT id, job_name, status, priority,
               run_at, retry_count, max_retries, created_at
        FROM jobs
        ORDER BY priority DESC, id
        """
    )

    jobs = cursor.fetchall()

    cursor.close()
    conn.close()

    return [
        {
            "id": job[0],
            "job_name": job[1],
            "status": job[2],
            "priority": job[3],
            "run_at": job[4],
            "retry_count": job[5],
            "max_retries": job[6],
            "created_at": job[7]
        }
        for job in jobs
    ]


# Get one job
@app.get("/jobs/{job_id}")
def get_job(job_id: int):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT id, job_name, status, priority,
               run_at, retry_count, max_retries, created_at
        FROM jobs
        WHERE id = %s
        """,
        (job_id,)
    )

    job = cursor.fetchone()

    cursor.close()
    conn.close()

    if job is None:
        return {"message": "Job not found"}

    return {
        "id": job[0],
        "job_name": job[1],
        "status": job[2],
        "priority": job[3],
        "run_at": job[4],
        "retry_count": job[5],
        "max_retries": job[6],
        "created_at": job[7]
    }


# Update job status
@app.put("/jobs/{job_id}")
def update_job_status(job_id: int, status: str):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        UPDATE jobs
        SET status = %s
        WHERE id = %s
        RETURNING id, job_name, status, priority,
                  run_at, retry_count, max_retries
        """,
        (status, job_id)
    )

    job = cursor.fetchone()

    conn.commit()
    cursor.close()
    conn.close()

    if job is None:
        return {"message": "Job not found"}

    return {
        "id": job[0],
        "job_name": job[1],
        "status": job[2],
        "priority": job[3],
        "run_at": job[4],
        "retry_count": job[5],
        "max_retries": job[6]
    }


# Delete a job
@app.delete("/jobs/{job_id}")
def delete_job(job_id: int):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        DELETE FROM jobs
        WHERE id = %s
        RETURNING id, job_name
        """,
        (job_id,)
    )

    job = cursor.fetchone()

    conn.commit()
    cursor.close()
    conn.close()

    if job is None:
        return {"message": "Job not found"}

    return {
        "message": "Job deleted successfully",
        "id": job[0],
        "job_name": job[1]
    }