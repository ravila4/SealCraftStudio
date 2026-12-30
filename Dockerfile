FROM docker.io/library/node:24.24.0-trixie-slim@sha256:fc3d17e5f2086c620cceb5410af6a7b1e44e6e3079865fbd991101784c896fe6 AS node-runtime

FROM python:3.13-slim-trixie

RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=node-runtime /usr/local/bin/node /usr/local/bin/node
COPY --from=node-runtime /usr/local/LICENSE /usr/local/share/doc/node/LICENSE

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
RUN node --version

WORKDIR /app/app
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT:-8080} --workers 1 --threads 2 --preload 'railway_app:create_application()'"]
