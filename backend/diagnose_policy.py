"""
Diagnose why policy chunks aren't being stored.
Tests: 1) Google embedding API  2) policy_document_chunks table access
"""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))

from dotenv import load_dotenv
load_dotenv()

import google.generativeai as genai
from app.config import settings

print("=" * 60)
print("1. Testing Google Embedding API")
print(f"   API key (first 20 chars): {settings.GOOGLE_API_KEY[:20]}...")
print("=" * 60)

try:
    genai.configure(api_key=settings.GOOGLE_API_KEY)
    result = genai.embed_content(
        model="models/text-embedding-004",
        content="Test policy text for embedding.",
        task_type="retrieval_document",
    )
    emb = result["embedding"]
    print(f"   ✅ Embedding SUCCESS — dim={len(emb)}, first 3 values: {emb[:3]}")
except Exception as e:
    print(f"   ❌ Embedding FAILED: {type(e).__name__}: {e}")

print()
print("=" * 60)
print("2. Checking policy_document_chunks table via pooler")
print("=" * 60)

import psycopg2
try:
    conn = psycopg2.connect(settings.DATABASE_URL)
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM policy_document_chunks")
    count = cur.fetchone()[0]
    print(f"   ✅ Table accessible — {count} chunk(s) in DB")
    cur.execute("SELECT chunk_id, policy_id, chunk_index, LEFT(text_content, 60) FROM policy_document_chunks LIMIT 3")
    for row in cur.fetchall():
        print(f"   Row: {row}")
    cur.close()
    conn.close()
except Exception as e:
    print(f"   ❌ Table access FAILED: {type(e).__name__}: {e}")
