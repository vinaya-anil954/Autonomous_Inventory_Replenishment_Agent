import psycopg2

conn_info = dict(host='localhost', port=5432, dbname='aira', user='postgres', password='shivani2005')
try:
    conn = psycopg2.connect(**conn_info)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("CREATE EXTENSION IF NOT EXISTS vector;")
    print("EXTENSION_CREATED")
    cur.close()
    conn.close()
except Exception as e:
    print('ERROR:', e)
    raise
