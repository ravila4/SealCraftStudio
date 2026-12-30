FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.13.5 /uv /usr/local/bin/uv
WORKDIR /app
ENV UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH"

COPY pyproject.toml uv.lock requirements-deploy.txt ./
RUN uv sync --locked --no-default-groups --no-install-project \
    && uv pip install --python /app/.venv/bin/python --require-hashes --no-deps --only-binary :all: -r requirements-deploy.txt

COPY LICENSE ./
COPY app/ app/
RUN useradd --uid 10001 --user-group --create-home studio
USER 10001:10001

WORKDIR /app/app
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT:-8080} --workers 2 --threads 2 --preload 'railway_app:create_application()'"]
