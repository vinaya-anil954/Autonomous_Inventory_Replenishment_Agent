import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()
conn = psycopg2.connect(os.environ["DATABASE_URL"])
cur = conn.cursor()

cur.execute('SELECT user_id, email, role, is_active FROM "user" WHERE email = %s', ('riya@gmail.com',))
row = cur.fetchone()
if row:
    print("User found:")
    print(f"  user_id : {row[0]}")
    print(f"  email   : {row[1]}")
    print(f"  role    : {row[2]}")
    print(f"  active  : {row[3]}")
else:
    print("User NOT found in database!")
    cur.execute('SELECT email, role FROM "user" LIMIT 10')
    print("All users:", cur.fetchall())

cur.close()
conn.close()
