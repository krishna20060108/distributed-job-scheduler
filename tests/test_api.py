from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_home():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["message"] == "Distributed Job Scheduler is running"


def test_create_job():
    response = client.post(
        "/jobs",
        params={
            "job_name": "api-test-job",
            "priority": 2,
            "max_retries": 3
        }
    )

    assert response.status_code == 200

    data = response.json()

    assert data["job_name"] == "api-test-job"
    assert data["status"] == "pending"
    assert data["priority"] == 2
    assert data["max_retries"] == 3


def test_get_jobs():
    response = client.get("/jobs")

    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_get_job():
    response = client.post(
        "/jobs",
        params={
            "job_name": "api-get-test",
            "priority": 1
        }
    )

    assert response.status_code == 200

    job_id = response.json()["id"]

    response = client.get(f"/jobs/{job_id}")

    assert response.status_code == 200
    assert response.json()["id"] == job_id


def test_update_job():
    response = client.post(
        "/jobs",
        params={
            "job_name": "api-update-test"
        }
    )

    assert response.status_code == 200

    job_id = response.json()["id"]

    response = client.put(
        f"/jobs/{job_id}",
        params={
            "status": "completed"
        }
    )

    assert response.status_code == 200
    assert response.json()["status"] == "completed"


def test_delete_job():
    response = client.post(
        "/jobs",
        params={
            "job_name": "api-delete-test"
        }
    )

    assert response.status_code == 200

    job_id = response.json()["id"]

    response = client.delete(f"/jobs/{job_id}")

    assert response.status_code == 200
    assert response.json()["id"] == job_id