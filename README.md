# Distributed Job Scheduler

A distributed job scheduling system built using Python, FastAPI, and PostgreSQL.

## Project Overview

The Distributed Job Scheduler allows users to create, manage, schedule, and execute background jobs using multiple worker processes.

PostgreSQL is used as the central job queue and database. Multiple workers can safely process jobs concurrently using PostgreSQL row-level locking with `FOR UPDATE SKIP LOCKED`.

## Technologies Used

- Python
- FastAPI
- PostgreSQL
- psycopg2
- Uvicorn
- Pytest
- REST API
- Multiple worker processes

## Main Features

- Create jobs
- View all jobs
- View individual jobs
- Update job status
- Delete jobs
- Priority-based scheduling
- Scheduled job execution
- Retry failed jobs
- Maximum retry limit
- Multiple workers
- Worker identification using `worker_id`
- PostgreSQL row-level locking
- `FOR UPDATE SKIP LOCKED`
- Automated API and database tests

## Testing

Run:

python -m pytest -v

Current result:

9 passed