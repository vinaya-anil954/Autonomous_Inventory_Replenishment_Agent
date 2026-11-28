import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()

db_url = os.getenv("DATABASE_URL", "").strip()
print(f"Connecting to: {db_url[:60]}...")

# Parse the URL manually to create a psycopg2 connection
# postgresql://user:pass@host:port/dbname
try:
    conn = psycopg2.connect(db_url)
    conn.autocommit = True
    cur = conn.cursor()

    # Check if pgvector is already installed
    cur.execute("SELECT extname FROM pg_extension WHERE extname = 'vector'")
    row = cur.fetchone()
    if row:
        print("pgvector extension already installed")
    else:
        print("Installing pgvector extension...")
        cur.execute("CREATE EXTENSION IF NOT EXISTS vector")
        print("pgvector extension installed")

    # Check if table already exists
    cur.execute("""
        SELECT COUNT(*) FROM information_schema.tables
        WHERE table_name = 'policy_document_chunks'
    """)
    count = cur.fetchone()[0]

    if count > 0:
        print("policy_document_chunks table already exists")
    else:
        print("Creating policy_document_chunks table...")
        cur.execute("""
            CREATE TABLE policy_document_chunks (
                chunk_id     UUID PRIMARY KEY,
                policy_id    UUID NOT NULL REFERENCES policy_document(policy_id) ON DELETE CASCADE,
                chunk_index  INTEGER NOT NULL,
                text_content TEXT NOT NULL,
                embedding    VECTOR(1536) NOT NULL
            )
        """)
        print("policy_document_chunks table created successfully")

    # Verify columns
    cur.execute("""
        SELECT column_name, data_type
        FROM information_schema.columns
        WHERE table_name = 'policy_document_chunks'
        ORDER BY ordinal_position
    """)
    print("\npolicy_document_chunks columns:")
    for row in cur.fetchall():
        print(f"  {row[0]}: {row[1]}")

    cur.close()
    conn.close()

except Exception as e:
    print(f"Error: {e}")
