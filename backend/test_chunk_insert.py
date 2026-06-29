"""
Test the complete chunk insertion pipeline.
"""
import uuid
import sys

from dotenv import load_dotenv
load_dotenv()

import google.generativeai as genai
import psycopg2
from app.config import settings

print("Step 1: Generate embedding")
genai.configure(api_key=settings.GOOGLE_API_KEY)
result = genai.embed_content(
    model="models/gemini-embedding-001",
    content="Test chunk.",
    task_type="retrieval_document",
    output_dimensionality=768
)
emb = result["embedding"]
print(f"  OK: dim={len(emb)}")

print("\nStep 2: Connect via pooler")
try:
    conn = psycopg2.connect(settings.DATABASE_URL)
    conn.autocommit = True
    cur = conn.cursor()
    print("  Connected OK")
except Exception as e:
    print(f"  FAILED: {e}")
    sys.exit(1)

print("\nStep 3: Check table exists")
cur.execute("SELECT COUNT(*) FROM information_schema.tables WHERE table_name='policy_document_chunks'")
count = cur.fetchone()[0]
print(f"  Table exists: {bool(count)}")

if not count:
    print("  Table NOT FOUND in this database! Need to create it.")
    sys.exit(1)

print("\nStep 4: Try inserting a chunk")
emb_str = "[" + ",".join(str(v) for v in emb) + "]"
try:
    cur.execute("""
        INSERT INTO policy_document_chunks
            (chunk_id, policy_id, chunk_index, text_content, embedding)
        VALUES (%s, %s, %s, %s, %s::vector)
    """, (
        str(uuid.uuid4()),
        str(uuid.uuid4()),
        0,
        "test chunk text",
        emb_str
    ))
    print("  Insert SUCCESS")
except Exception as e:
    print(f"  Insert FAILED: {e}")

print("\nStep 5: Count chunks")
cur.execute("SELECT COUNT(*) FROM policy_document_chunks")
print(f"  Total chunks in DB: {cur.fetchone()[0]}")

cur.close()
conn.close()
