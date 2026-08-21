from app.database import get_connection


def initialize_codity_tables():
    conn = get_connection()
    cursor = conn.cursor()

    # Organizations
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS organizations (
            id SERIAL PRIMARY KEY,
            name VARCHAR(100) NOT NULL UNIQUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Users
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id SERIAL PRIMARY KEY,
            organization_id INTEGER REFERENCES organizations(id)
                ON DELETE CASCADE,
            username VARCHAR(100) NOT NULL,
            email VARCHAR(255) NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            role VARCHAR(30) DEFAULT 'member',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (organization_id, username),
            UNIQUE (organization_id, email)
        )
    """)

    # Projects
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS projects (
            id SERIAL PRIMARY KEY,
            organization_id INTEGER NOT NULL
                REFERENCES organizations(id)
                ON DELETE CASCADE,
            name VARCHAR(100) NOT NULL,
            description TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (organization_id, name)
        )
    """)

    # Queues
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS queues (
            id SERIAL PRIMARY KEY,
            project_id INTEGER NOT NULL
                REFERENCES projects(id)
                ON DELETE CASCADE,
            name VARCHAR(100) NOT NULL,
            max_concurrency INTEGER DEFAULT 1,
            default_priority INTEGER DEFAULT 1,
            max_retries INTEGER DEFAULT 3,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE (project_id, name)
        )
    """)

    conn.commit()

    cursor.close()
    conn.close()

    print("Codity tables created successfully!")


if __name__ == "__main__":
    initialize_codity_tables()