import time
import sys
from datetime import datetime
from app.database import get_connection


# Get worker name from command line
if len(sys.argv) > 1:
    WORKER_ID = sys.argv[1]
else:
    WORKER_ID = "worker-default"


def process_jobs():
    print(f"Starting {WORKER_ID}...")

    while True:
        conn = get_connection()
        cursor = conn.cursor()

        try:
            # Find the highest-priority pending job
            cursor.execute(
                """
                SELECT id, job_name, priority, run_at,
                       retry_count, max_retries
                FROM jobs
                WHERE status = 'pending'
                AND (run_at IS NULL OR run_at <= %s)
                ORDER BY priority DESC, id
                FOR UPDATE SKIP LOCKED
                LIMIT 1
                """,
                (datetime.now(),)
            )

            job = cursor.fetchone()

            if job:

                job_id = job[0]
                job_name = job[1]
                priority = job[2]
                run_at = job[3]
                retry_count = job[4]
                max_retries = job[5]

                # Claim the job
                cursor.execute(
                    """
                    UPDATE jobs
                    SET status = 'running',
                        worker_id = %s
                    WHERE id = %s
                    """,
                    (WORKER_ID, job_id)
                )

                conn.commit()

                print(
                    f"[{WORKER_ID}] Processing job {job_id}: "
                    f"{job_name} | "
                    f"Priority: {priority} | "
                    f"Retry: {retry_count}/{max_retries}"
                )

                # Simulate job execution
                time.sleep(5)

                # ------------------------------------------------
                # TEST FAILURE
                # ------------------------------------------------

                if "fail" in job_name.lower():

                    retry_count += 1

                    # Retry the job
                    if retry_count <= max_retries:

                        cursor.execute(
                            """
                            UPDATE jobs
                            SET status = 'pending',
                                retry_count = %s,
                                worker_id = NULL
                            WHERE id = %s
                            """,
                            (retry_count, job_id)
                        )

                        conn.commit()

                        print(
                            f"[{WORKER_ID}] Job {job_id} failed! "
                            f"Retrying... "
                            f"({retry_count}/{max_retries})"
                        )

                    # Permanently fail the job
                    else:

                        cursor.execute(
                            """
                            UPDATE jobs
                            SET status = 'failed',
                                retry_count = %s
                            WHERE id = %s
                            """,
                            (retry_count, job_id)
                        )

                        conn.commit()

                        print(
                            f"[{WORKER_ID}] Job {job_id} "
                            f"permanently failed after "
                            f"{max_retries} retries."
                        )

                # ------------------------------------------------
                # SUCCESSFUL JOB
                # ------------------------------------------------

                else:

                    cursor.execute(
                        """
                        UPDATE jobs
                        SET status = 'completed'
                        WHERE id = %s
                        """,
                        (job_id,)
                    )

                    conn.commit()

                    print(
                        f"[{WORKER_ID}] Job {job_id} completed!"
                    )

            else:
                # No job available
                conn.rollback()

        except Exception as e:

            conn.rollback()

            print(
                f"[{WORKER_ID}] Error processing job: {e}"
            )

        finally:

            cursor.close()
            conn.close()

        # Wait before checking for another job
        time.sleep(2)


if __name__ == "__main__":
    process_jobs()