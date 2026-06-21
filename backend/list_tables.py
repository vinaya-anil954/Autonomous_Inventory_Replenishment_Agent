import psycopg2

conn_info = dict(host='localhost', port=5432, dbname='aira', user='postgres', password='shivani2005')

try:
    conn = psycopg2.connect(**conn_info)
    cur = conn.cursor()
    cur.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='public';")
    tables = [r[0] for r in cur.fetchall()]
    print('TABLES:', tables)
    cur.execute("SELECT version_num FROM alembic_version;")
    ver = cur.fetchone()
    print('ALEMBIC_VERSION:', ver)
    cur.close()
    conn.close()
except Exception as e:
    print('ERROR:', e)
    raise
