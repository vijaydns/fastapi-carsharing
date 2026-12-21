# Multi-stage uv build (Rule 05).
#
# Stages:
#   builder  — resolves dependencies from the lockfile only, so the dependency
#              layer caches when just app code changes.
#   dev      — builder + dev dependencies + debugpy. Used by docker-compose.yml
#              for local debugging. Never shipped.
#   runtime  — the deployed image. No uv, no build tooling, no dev deps.
#
# Builds for both amd64 and arm64, so the image runs on t4g (arm64) per Rule 03.

ARG PYTHON_VERSION=3.12
ARG UV_VERSION=0.5.11

# uv is pulled in as a named stage rather than a --from=<image> copy with an ARG
# inside it: variable expansion in --from requires the docker/dockerfile
# frontend, which means an extra pull and makes the build fail on networks that
# cannot reach it. A plain stage resolves without that.
FROM ghcr.io/astral-sh/uv:${UV_VERSION} AS uv

# ---------------------------------------------------------------------------
# builder — dependency resolution
# ---------------------------------------------------------------------------
FROM python:${PYTHON_VERSION}-slim AS builder

COPY --from=uv /uv /uvx /bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    UV_PROJECT_ENVIRONMENT=/app/.venv

# git is required at build time because org-observability is a git dependency.
# It is a build-stage concern only and does not reach the runtime image.
RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy the manifests alone first. This is the entire point of the split: as long
# as pyproject.toml and uv.lock are unchanged, this layer is reused and only the
# source copy below is rebuilt.
COPY pyproject.toml uv.lock ./

# org-observability is a private git dependency, so resolving the lockfile needs
# a credential at build time — the same thing CI does with the
# ORG_OBSERVABILITY_TOKEN secret.
#
# The token arrives as a BuildKit *secret*, never an ARG or ENV: an ARG value is
# recorded in the image's layer metadata, a secret mount is not. The rewrite and
# its .gitconfig are created and deleted inside this one RUN, so they exist in no
# layer at all.
#
#   docker build --secret id=github_token,env=GITHUB_TOKEN .
#
# A builder who skips the secret gets an explicit error rather than a confusing
# git auth prompt, which is what an unauthenticated clone produces.
RUN --mount=type=secret,id=github_token,required=false \
    if [ -f /run/secrets/github_token ]; then \
        token="$(cat /run/secrets/github_token)"; \
        git config --global \
            url."https://x-access-token:${token}@github.com/".insteadOf \
            "https://github.com/"; \
    else \
        echo "WARNING: no github_token secret supplied." >&2; \
        echo "         org-observability is private; this build will fail." >&2; \
    fi \
    && uv sync --frozen --no-dev --no-install-project \
    && rm -f /root/.gitconfig

# Application source, after the dependency layer.
COPY app ./app
COPY cars.json ./cars.json

# ---------------------------------------------------------------------------
# dev — local debugging target used by docker-compose.yml
# ---------------------------------------------------------------------------
FROM builder AS dev

# Adds the dev group (pytest, ruff) and debugpy so an editor can attach on 5678.
RUN uv sync --frozen --no-install-project \
    && uv pip install --python /app/.venv debugpy

ENV PATH=/app/.venv/bin:$PATH \
    ENVIRONMENT=local \
    LOG_BACKEND=local

# --reload is deliberately absent: a reloading server runs the app in a child
# process, so breakpoints attach to the parent and silently never bind.
CMD ["python", "-m", "debugpy", "--listen", "0.0.0.0:5678", \
     "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

# ---------------------------------------------------------------------------
# runtime — the deployed image
# ---------------------------------------------------------------------------
FROM python:${PYTHON_VERSION}-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH=/app/.venv/bin:$PATH \
    ENVIRONMENT=production \
    LOG_BACKEND=cloudwatch

# Non-root. uid 1000 keeps bind mounts and ECS exec workable.
RUN useradd --uid 1000 --create-home --shell /usr/sbin/nologin app

WORKDIR /app

# Only the resolved environment and the app — no uv, no git, no dev deps.
COPY --from=builder --chown=app:app /app/.venv /app/.venv
COPY --from=builder --chown=app:app /app/app /app/app
COPY --from=builder --chown=app:app /app/cars.json /app/cars.json

# SQLite fallback lives here; mount a volume or set DATABASE_URL to override.
RUN mkdir -p /app/data && chown app:app /app/data

USER app

EXPOSE 8000

# Bind 0.0.0.0, not 127.0.0.1 — a loopback bind inside a container is
# unreachable from the ALB.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
