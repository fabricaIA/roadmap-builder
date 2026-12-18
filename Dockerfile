# Imagem do backend (FastAPI) para desenvolvimento local via docker compose.
# Python fixado em .python-version (3.12).
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY requirements.txt requirements-dev.txt ./
RUN pip install -r requirements-dev.txt

COPY alembic.ini ./
COPY alembic ./alembic
COPY backend ./backend
COPY scripts ./scripts
COPY backlog_github_project.json ./

EXPOSE 8000

CMD ["sh", "-c", "alembic upgrade head && uvicorn backend.app.main:app --host 0.0.0.0 --port 8000"]
