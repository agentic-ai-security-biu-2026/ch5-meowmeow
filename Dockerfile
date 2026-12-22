FROM python:3.14-slim
COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /usr/local/bin/uv

WORKDIR /app
# deps first so code changes don't reinstall them
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN uv sync --frozen --no-dev

ENV PYTHONUNBUFFERED=1
EXPOSE 8000
# 0.0.0.0 inside the container; compose publishes it on 127.0.0.1 only
CMD ["uv", "run", "--no-sync", "uvicorn", "meowmeow.agent.server:app", "--host", "0.0.0.0", "--port", "8000"]
