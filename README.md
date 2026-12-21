# FastAPI Foundations — Car Sharing

A car-sharing HTTP service built with FastAPI, restructured to the
organization's engineering standards (Python 3.12, `uv`, layered layout,
structured observability, offline tests).

## Origin and attribution

This repository is derived from the demo application of the **"FastAPI
Foundations"** course on [Pluralsight](https://www.pluralsight.com),
originally authored by [codesensei](https://codesensei.dev):

> **Upstream:** <https://github.com/codesensei-courses/fastapi_foundations>
>
> Copyright © the original authors. The upstream project is used here as the
> starting point for a legacy-service migration exercise.

The upstream repository is **read-only** for this fork — it is not a GitHub
fork, and no upstream branches are modified. All restructuring in this
repository is additive work that diverges substantially from the course code:
the original flat layout (`carsharing.py`, `db.py`, `schemas.py`, root
`routers/`) has been replaced by the layered `app/` package described below.
The commit history of the migration is preserved so the transformation can be
reviewed step by step.

The upstream course's original module tags were:

- [After module 3: First Steps](https://github.com/codesensei-courses/fastapi_foundations/releases/tag/first-steps)
- [After module 4: Serving Data With FastAPI](https://github.com/codesensei-courses/fastapi_foundations/releases/tag/serving-data)
- [After module 5: Serving Structured Data Using Pydantic Models](https://github.com/codesensei-courses/fastapi_foundations/releases/tag/structured-data-with-pydantic)
- [After module 6: Using a Database](https://github.com/codesensei-courses/fastapi_foundations/releases/tag/using-a-database)
- [After module 7: HTTP and FastAPI](https://github.com/codesensei-courses/fastapi_foundations/releases/tag/http)
- [After module 8: Authentication](https://github.com/codesensei-courses/fastapi_foundations/releases/tag/authentication)
- [After module 9: Testing and Deployment](https://github.com/codesensei-courses/fastapi_foundations/releases/tag/test-and-deploy)

## Requirements

- Python 3.12 (pinned in [`.python-version`](.python-version))
- [`uv`](https://docs.astral.sh/uv/)

## Setup

```bash
uv sync --all-groups
```

## Run

```bash
uv run uvicorn app.main:app --reload
```

Then open <http://127.0.0.1:8000/> for the HTML UI, or
<http://127.0.0.1:8000/docs> for the generated OpenAPI documentation.

Database tables are created automatically on startup when
`ENVIRONMENT=local`. Create a login and seed the demo cars with:

```bash
uv run python -m app.cli.create_user <username> <password>
uv run python -m app.cli.seed
```

## Quality gates

Both are enforced in CI ([`.github/workflows/ci.yml`](.github/workflows/ci.yml)):

```bash
uv run ruff check .        # lint
uv run ruff format --check .   # formatting
uv run pytest              # tests
```

The test suite runs fully offline — SQLite in memory plus `fakeredis`, so no
Redis server or database is required.

### CI secret

CI installs `org-observability` from a private git repository, pinned by commit
in [`uv.lock`](uv.lock). The automatic `GITHUB_TOKEN` cannot read a sibling
private repo, so the workflow requires an Actions secret named
**`ORG_OBSERVABILITY_TOKEN`**: a fine-grained PAT with `contents: read` on
`vijaydns/org-observability`. Without it the pipeline fails fast with an
explicit error message.

## Configuration

All configuration is environment-driven and validated at startup by
[`app/core/config.py`](app/core/config.py).

| Variable | Default | Notes |
| --- | --- | --- |
| `SERVICE_NAME` | `carsharing-api` | Logged with every record |
| `ENVIRONMENT` | `local` | `local` \| `test` \| `staging` \| `production` |
| `DATABASE_URL` | `sqlite:///./data/carsharing.db` | SQLAlchemy URL |
| `DATABASE_ECHO` | `false` | SQL echo logging |
| `REDIS_URL` | `redis://localhost:6379/0` | Cache; degrades gracefully if unreachable |
| `CACHE_TTL_SECONDS` | `30` | TTL for cached car listings |
| `LOG_LEVEL` | `INFO` | |
| `LOG_BACKEND` | `local` | `local` \| `cloudwatch` \| `opensearch` |
| `JWT_SECRET` | insecure sentinel | **Required** outside `local`/`test` |
| `JWT_ALGORITHM` | `HS256` | |
| `JWT_TTL_SECONDS` | `3600` | Access-token lifetime |
| `CORS_ORIGINS` | local dev origins | Comma-separated list |

## Layout

```
app/
  main.py              # FastAPI app factory + lifespan
  dependencies.py      # shared FastAPI dependencies
  errors.py            # domain errors + HTTP mappings
  core/
    config.py          # pydantic-settings Settings
    logging.py         # org-observability adapter
    db.py              # engine + session dependency
    security.py        # Argon2 hashing + JWT encode/decode
    redis.py           # async Redis client + cache wrapper
  models/              # SQLModel table models
  schemas/             # Pydantic v2 request/response DTOs
  services/            # business logic (no FastAPI imports)
  routers/             # HTTP handlers
  cli/                 # create_user, seed
  templates/           # Jinja2 templates
tests/                 # offline pytest suite
```

Boundary rules: routers may depend on services, schemas, and dependencies;
services may depend on models, schemas, core, and errors — never on `fastapi`;
`core` never imports routers or services.

## API

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/api/cars/` | — | List cars (cached) |
| `GET` | `/api/cars/{car_id}` | — | Fetch one car |
| `POST` | `/api/cars/` | Bearer | Create a car |
| `PUT` | `/api/cars/{car_id}` | Bearer | Replace a car |
| `DELETE` | `/api/cars/{car_id}` | Bearer | Delete a car |
| `POST` | `/api/cars/{car_id}/trips` | — | Add a trip |
| `POST` | `/auth/token` | — | Exchange credentials for a JWT |
| `GET` | `/auth/me` | Bearer | Current user |

Authentication is OAuth2 password flow: `POST /auth/token` returns an HS256
JWT which is sent as `Authorization: Bearer <token>`.

## Architecture notes

The blueprint for this restructuring — including the legacy audit against the
organization's rules, the migration phases, and the behavior-parity contract —
lives in `.zoocode/specs/00-service-blueprint.md` (excluded from git via
`.git/info/exclude`).

Deferred to later specs: containerization, Terraform/ECS provisioning, and
deployment pipelines.
