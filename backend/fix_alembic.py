"""
Fix orphaned alembic revision: delete f226cf9e3697 from alembic_version
and stamp the DB with the correct merged head so `alembic upgrade heads` works.
"""
import os
from dotenv import load_dotenv
import psycopg2

load_dotenv()
url = os.environ["DATABASE_URL"]

conn = psycopg2.connect(url)
conn.autocommit = True
cur = conn.cursor()

# 1. Show what's currently in alembic_version
cur.execute("SELECT version_num FROM alembic_version")
rows = cur.fetchall()
print("Current alembic_version rows:", rows)

# 2. Delete the orphaned revision
cur.execute("DELETE FROM alembic_version WHERE version_num = 'f226cf9e3697'")
print("Deleted f226cf9e3697")

# 3. Check if the merged-head revision already exists; insert if not
cur.execute("SELECT version_num FROM alembic_version WHERE version_num = 'b844f7f93ac6'")
if not cur.fetchone():
    cur.execute("INSERT INTO alembic_version (version_num) VALUES ('b844f7f93ac6')")
    print("Stamped b844f7f93ac6 (merge head)")
else:
    print("b844f7f93ac6 already present")

# 4. Final state
cur.execute("SELECT version_num FROM alembic_version")
print("Final alembic_version rows:", cur.fetchall())

cur.close()
conn.close()
