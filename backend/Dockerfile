FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY backend /app/backend
RUN python -m pip install --no-cache-dir /app/backend

COPY configs /app/configs
COPY data/raw /app/data/raw
COPY data/eval /app/data/eval
COPY artifacts/eval /app/artifacts/eval
COPY scripts /app/scripts

RUN groupadd --system dataos \
    && useradd --system --gid dataos --home-dir /app dataos \
    && mkdir -p /app/runtime /app/artifacts/eval \
    && chown -R dataos:dataos /app

USER dataos
EXPOSE 8000

CMD ["sh", "-c", "python scripts/seed.py --database /app/runtime/dataos.db --upload-dir /app/runtime/uploads && python -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000"]
