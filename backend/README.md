# SchemeSync — Backend

FastAPI REST API for SchemeSync.

## Setup

```bash
cd backend

python -m venv venv

# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt

cp .env.example .env
```

## Run

```bash
uvicorn app.main:app --reload
```

- API: http://localhost:8000
- Health: http://localhost:8000/api/health
- Swagger: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Database Setup

```bash
# 1. Create the database (once)
psql -U postgres -c "CREATE DATABASE eduguide;"

# 2. Configure .env (copy from .env.example)
#    DATABASE_URL=postgresql+psycopg2://username:password@localhost:5432/eduguide

# 3. Create tables
python -m app.init_db

# 4. Seed opportunities from data/opportunities.csv
python -m scripts.seed_opportunities
```

## Tests

```bash
pytest
```

Tests run against a dedicated `eduguide_test` database (created
automatically) so development data is never touched.

## Configuration

All configuration is read from environment variables (see `.env.example`):

| Variable | Description |
| --- | --- |
| `DATABASE_URL` | SQLAlchemy PostgreSQL connection string |
| `ADMIN_API_KEY` | Key required in the `X-Admin-Key` header on every `/api/admin/*` endpoint |
| `LLM_PROVIDER` / `LLM_API_KEY` / `LLM_MODEL` | Optional LLM provider (falls back to deterministic mode) |
| `EMBEDDING_*` | Embedding provider for RAG (falls back to deterministic hashing) |
| `RAG_ENABLED` | Toggle the knowledge-base question pipeline |
| `DATA_DIR` | Where fetched discovery payloads are stored (historical versions kept) |
| `DISCOVERY_ENABLED` | Master switch for source monitoring |
| `DISCOVERY_*` | Crawler/parser limits (documents per run, timeout, byte limit, redirects, retries, relevant extensions) |

## Admin & Discovery (Phase 6)

The discovery pipeline monitors registered sources (websites, RSS feeds or
sitemaps), fetches candidate documents within a safe crawl scope (SSRF-safe
URL validation, allowed-path restrictions, size/time limits), extracts
structured opportunity data deterministically, validates it and queues
discoveries for review.

- `GET/POST /api/admin/sources`, `PUT /api/admin/sources/{id}` — register and manage monitored sources
- `POST /api/admin/sources/{id}/check` — run a source through the pipeline now
- `POST /api/admin/sources/{id}/monitor` — toggle scheduled monitoring
- `GET /api/admin/discoveries` — review queued discoveries
- `POST /api/admin/discoveries/{id}/approve` — publish (create/update opportunity + ingest document)
- `POST /api/admin/discoveries/{id}/reject` — discard a discovery
- `POST /api/admin/discoveries/{id}/reprocess` — re-run extraction/validation
- `GET /api/admin/changes`, `POST /api/admin/changes/{id}/approve|reject` — field-level change review
- `GET /api/admin/audit-log`, `GET /api/admin/summary` — audit trail and console summary

Only opportunities in the `published` or `verified` lifecycle state are shown
to students (listings, recommendations and RAG retrieval). Discovered changes
to a published opportunity become reviewable change records; approving them
updates the record and ingests the new document as the active retrieval
version (superseded chunks are deactivated but historical copies are kept).

A minimal admin console is available in the web frontend under `/admin`.
