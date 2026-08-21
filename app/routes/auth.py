from fastapi import APIRouter, HTTPException
from app.database import get_connection
from app.auth import hash_password, verify_password, create_access_token

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register")
def register(
    username: str,
    email: str,
    password: str,
    organization_name: str
):
    conn = get_connection()
    cursor = conn.cursor()

    try:
        # Create organization if it doesn't exist
        cursor.execute(
            """
            INSERT INTO organizations (name)
            VALUES (%s)
            ON CONFLICT (name)
            DO UPDATE SET name = EXCLUDED.name
            RETURNING id
            """,
            (organization_name,)
        )

        organization_id = cursor.fetchone()[0]

        # Check existing user
        cursor.execute(
            """
            SELECT id FROM users
            WHERE organization_id = %s
            AND (username = %s OR email = %s)
            """,
            (organization_id, username, email)
        )

        if cursor.fetchone():
            raise HTTPException(
                status_code=400,
                detail="Username or email already exists"
            )

        password_hash = hash_password(password)

        cursor.execute(
            """
            INSERT INTO users
            (organization_id, username, email, password_hash, role)
            VALUES (%s, %s, %s, %s, 'owner')
            RETURNING id, username, email, role
            """,
            (
                organization_id,
                username,
                email,
                password_hash
            )
        )

        user = cursor.fetchone()
        conn.commit()

        return {
            "message": "User registered successfully",
            "user_id": user[0],
            "username": user[1],
            "email": user[2],
            "role": user[3]
        }

    except HTTPException:
        conn.rollback()
        raise

    finally:
        cursor.close()
        conn.close()


@router.post("/login")
def login(
    username: str,
    password: str
):
    conn = get_connection()
    cursor = conn.cursor()

    try:
        cursor.execute(
            """
            SELECT id, username, password_hash
            FROM users
            WHERE username = %s
            """,
            (username,)
        )

        user = cursor.fetchone()

        if user is None:
            raise HTTPException(
                status_code=401,
                detail="Invalid username or password"
            )

        if not verify_password(password, user[2]):
            raise HTTPException(
                status_code=401,
                detail="Invalid username or password"
            )

        token = create_access_token(
            user_id=user[0],
            username=user[1]
        )

        return {
            "access_token": token,
            "token_type": "bearer"
        }

    finally:
        cursor.close()
        conn.close()