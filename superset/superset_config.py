import os
from sqlalchemy.engine import URL

SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]

SQLALCHEMY_DATABASE_URI = URL.create(
    drivername="postgresql+psycopg2",
    username=os.environ["SUPERSET_META_USER"],
    password=os.environ["SUPERSET_META_PASSWORD"],
    host="postgres",
    port=5432,
    database=os.environ["SUPERSET_META_DB"],).render_as_string(hide_password=False)


SUPERSET_WEBSERVER_TIMEOUT = 300
