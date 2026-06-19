import psycopg2

conn_info = dict(host='localhost', port=5432, dbname='postgres', user='postgres', password='shivani2005')
try:
    conn = psycopg2.connect(**conn_info)
    conn.autocommit = True
    cur = conn.cursor()
    # terminate other connections to the misnamed database
    cur.execute("SELECT pid FROM pg_stat_activity WHERE datname = %s AND pid <> pg_backend_pid();", ('aira ',))
    rows = cur.fetchall()
    for (pid,) in rows:
        cur.execute("SELECT pg_terminate_backend(%s);", (pid,))
    # now rename
    cur.execute('ALTER DATABASE "aira " RENAME TO aira;')
    print('RENAMED')
    cur.close()
    conn.close()
except Exception as e:
    print('ERROR:', e)
    raise
