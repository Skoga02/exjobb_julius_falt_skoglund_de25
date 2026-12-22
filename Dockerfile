FROM python:3.13-slim
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv
WORKDIR /app

COPY pyproject.toml uv.lock ./
COPY ingestion/pyproject.toml ingestion/pyproject.toml
COPY dbt/pyproject.toml dbt/pyproject.toml
COPY dashboard/ dashboard/

RUN uv sync --package dashboard --frozen --no-dev

EXPOSE 8501
CMD ["uv", "run", "--no-sync", "--package", "dashboard", "streamlit", "run", \
    "dashboard/src/dashboard/app.py", "--server.address=0.0.0.0", "--server.port=8501"]