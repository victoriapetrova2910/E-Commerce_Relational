"""Prepare roles for a new local installation; credentials come from .env."""
import os
from contextlib import closing
from pathlib import Path
import psycopg2
from psycopg2 import sql
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / '.env')
required=['POSTGRES_DB','POSTGRES_USER','POSTGRES_PASSWORD',
          'SUPERSET_META_DB','SUPERSET_META_USER',
          'SUPERSET_META_PASSWORD','SUPERSET_READ_PASSWORD']
missing=[k for k in required if not os.environ.get(k)]
if missing:raise SystemExit('Missing .env settings: '+', '.join(missing))
with closing(psycopg2.connect(host='127.0.0.1',port=5433,
             dbname=os.environ['POSTGRES_DB'],user=os.environ['POSTGRES_USER'],
             password=os.environ['POSTGRES_PASSWORD']))as conn:
    conn.autocommit=True
    with conn.cursor()as cur:
        for name,password in [(os.environ['SUPERSET_META_USER'],os.environ['SUPERSET_META_PASSWORD']),
                              ('superset_reader',os.environ['SUPERSET_READ_PASSWORD'])]:
            cur.execute('SELECT 1 FROM pg_roles WHERE rolname=%s',(name,))
            if not cur.fetchone():cur.execute(sql.SQL('CREATE ROLE {} LOGIN').format(sql.Identifier(name)))
            cur.execute(sql.SQL('ALTER ROLE {} LOGIN PASSWORD %s').format(sql.Identifier(name)),(password,))
        cur.execute('SELECT 1 FROM pg_database WHERE datname=%s',(os.environ['SUPERSET_META_DB'],))
        if not cur.fetchone():
            cur.execute(sql.SQL('CREATE DATABASE {} OWNER {}').format(
                sql.Identifier(os.environ['SUPERSET_META_DB']),sql.Identifier(os.environ['SUPERSET_META_USER'])))
print('Local BI roles and metadata database are ready.')
