FROM ghcr.io/astral-sh/uv:python3.13-bookworm-slim AS builder
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev
COPY audit_db.py custom_types.py data_loader.py guardrails.py main.py pii.py vector_db.py ./
COPY migrations ./migrations
COPY data/sample_pdfs ./data/sample_pdfs

FROM python:3.13-slim-bookworm AS runner
WORKDIR /app
ENV PATH="/app/.venv/bin:$PATH"
ENV PORT=8000
COPY --from=builder /app/.venv /app/.venv
COPY --from=builder /app/*.py ./
COPY --from=builder /app/migrations ./migrations
COPY --from=builder /app/data/sample_pdfs ./data/sample_pdfs
RUN useradd --create-home appuser
USER appuser
EXPOSE 8000
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
