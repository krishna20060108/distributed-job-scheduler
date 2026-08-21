import psycopg2


def get_connection():
    return psycopg2.connect(
        host="localhost",
        database="job_scheduler",
        user="postgres",
        password="2006",
        port="5432"
    )


# Test connection and create table
conn = get_connection()
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS jobs (
    id SERIAL PRIMARY KEY,
    job_name VARCHAR(100) NOT NULL,
    status VARCHAR(50) DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
)
""")

conn.commit()

print("PostgreSQL connected successfully!")
print("Jobs table created successfully!")

cursor.close()
conn.close()