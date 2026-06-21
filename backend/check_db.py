import psycopg2
import sys
from psycopg2 import sql

conn_info = {
    'host': 'localhost',
    'port': 5432,
    'dbname': 'aira',
    'user': 'postgres',
    'password': 'shivani2005',
}

try:
    conn = psycopg2.connect(**conn_info)
    print('CONNECTED_TO_AIRA')
    conn.close()
except Exception as e:
    print('ERROR:', e)
    # Try connecting to default 'postgres' database and list available DBs
    try:
        conn2 = psycopg2.connect(host=conn_info['host'], port=conn_info['port'], dbname='postgres', user=conn_info['user'], password=conn_info['password'])
        cur = conn2.cursor()
        cur.execute("SELECT datname FROM pg_database WHERE datistemplate = false;")
        rows = cur.fetchall()
        print('DATABASES:', rows)
        cur.close()
        conn2.close()
    except Exception as e2:
        print('ERROR_LISTING:', e2)
        sys.exit(2)
    sys.exit(1)
