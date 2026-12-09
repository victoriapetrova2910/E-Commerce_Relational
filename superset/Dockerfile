FROM apache/superset:6.1.0

USER root

RUN . /app/.venv/bin/activate && \uv pip install psycopg2-binary

COPY --chown=superset:superset superset_config.py /app/pythonpath/superset_config.py

ENV SUPERSET_CONFIG_PATH=/app/pythonpath/superset_config.py

USER superset