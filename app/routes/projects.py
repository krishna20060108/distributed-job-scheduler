from fastapi import APIRouter, HTTPException
from app.database import get_connection

router = APIRouter(
    prefix="/projects",
    tags=["Projects"]
)


# Create Project
@router.post("/")
def create_project(
    organization_id: int,
    name: str,
    description: str = None
):
    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            INSERT INTO projects
            (organization_id, name, description)
            VALUES (%s, %s, %s)
            RETURNING id, organization_id, name,
                      description, created_at
            """,
            (organization_id, name, description)
        )

        project = cursor.fetchone()
        conn.commit()

        return {
            "id": project[0],
            "organization_id": project[1],
            "name": project[2],
            "description": project[3],
            "created_at": project[4]
        }

    except Exception as e:
        conn.rollback()
        raise HTTPException(
            status_code=400,
            detail=str(e)
        )

    finally:
        cursor.close()
        conn.close()


# Get all projects for an organization
@router.get("/")
def get_projects(organization_id: int):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT id, organization_id, name,
               description, created_at
        FROM projects
        WHERE organization_id = %s
        ORDER BY id
        """,
        (organization_id,)
    )

    projects = cursor.fetchall()

    cursor.close()
    conn.close()

    return [
        {
            "id": project[0],
            "organization_id": project[1],
            "name": project[2],
            "description": project[3],
            "created_at": project[4]
        }
        for project in projects
    ]


# Get one project
@router.get("/{project_id}")
def get_project(project_id: int):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT id, organization_id, name,
               description, created_at
        FROM projects
        WHERE id = %s
        """,
        (project_id,)
    )

    project = cursor.fetchone()

    cursor.close()
    conn.close()

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found"
        )

    return {
        "id": project[0],
        "organization_id": project[1],
        "name": project[2],
        "description": project[3],
        "created_at": project[4]
    }


# Delete project
@router.delete("/{project_id}")
def delete_project(project_id: int):
    conn = get_connection()
    cursor = conn.cursor()

    cursor.execute(
        """
        DELETE FROM projects
        WHERE id = %s
        RETURNING id, name
        """,
        (project_id,)
    )

    project = cursor.fetchone()

    conn.commit()

    cursor.close()
    conn.close()

    if project is None:
        raise HTTPException(
            status_code=404,
            detail="Project not found"
        )

    return {
        "message": "Project deleted successfully",
        "id": project[0],
        "name": project[1]
    }