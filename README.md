# SchemeSync

A web application that helps students discover scholarships, education loans,
government education schemes and fellowships/grants based on their profile.

## Tech Stack

| Layer | Technology |
| --- | --- |
| Frontend | React, Vite, TypeScript, Tailwind CSS, React Router, Axios |
| Backend | Python 3.11+, FastAPI, SQLAlchemy 2.x, Pydantic 2.x |
| Database | PostgreSQL |
| Testing | pytest |

## Project Structure

```text
eduguide-ai/
├── frontend/            React + Vite + TypeScript app
├── backend/             FastAPI application and tests
├── data/                Opportunity dataset (added in a later phase)
├── .gitignore
└── README.md
```

## Getting Started

### Requirements

- Python 3.11+
- Node.js
- PostgreSQL
- npm

### PostgreSQL Setup

1. Create the PostgreSQL database:

```bash
psql -U postgres -c "CREATE DATABASE eduguide;"
```

2. Configure `.env` in `backend/` (copy from `.env.example`):

```text
DATABASE_URL=postgresql+psycopg2://username:password@localhost:5432/eduguide
```

3. Install backend dependencies and initialise the database:

```bash
cd backend

python -m venv venv

# Windows
venv\Scripts\activate
# macOS / Linux
source venv/bin/activate

pip install -r requirements.txt

python -m app.init_db
```

4. Seed the opportunity dataset (20–28 verified records):

```bash
python -m scripts.seed_opportunities
```

5. Start the API server:

```bash
uvicorn app.main:app --reload
```

### Frontend

```bash
cd frontend

npm install
npm run dev
```

Open http://localhost:5173

The Vite dev server proxies `/api` requests to the backend at
`http://localhost:8000`, so no CORS configuration is needed during local
development.

## Backend API

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | `/api/health` | Health check including database status and LLM availability |
| GET | `/api/opportunities` | List opportunities (filters: `type`, `state`, `education_level`; pagination: `page`, `page_size`) |
| GET | `/api/opportunities/{id}` | Single opportunity |
| POST | `/api/opportunities` | Create an opportunity |
| POST | `/api/profiles` | Create a user profile |
| GET | `/api/profiles/{id}` | Retrieve a user profile |
| PUT | `/api/profiles/{id}` | Update a user profile |
| POST | `/api/recommendations` | Deterministic eligibility + recommendation matching from a profile |
| POST | `/api/chat` | Chat message: intent detection, profile extraction, adaptive questions, recommendations |
| GET | `/api/chat/{session_id}/history` | Chat history for a session |

Swagger UI: http://localhost:8000/docs · ReDoc: http://localhost:8000/redoc

## Current Status (Phase 4)

- PostgreSQL database with `opportunities`, `user_profiles`, `chat_sessions` and `chat_messages` tables
- SQLAlchemy models, Pydantic schemas and a repository data-access layer
- Opportunity listing API with filtering and pagination
- Profile create/read/update API
- CSV import script (`data/opportunities.csv` → PostgreSQL)
- Frontend opportunity listing and detail pages reading from PostgreSQL
- Rule-based eligibility engine (`eligibility.py`) with matched/not-applicable/failed criteria
- Deterministic recommendation engine (`recommendations.py`) scoring and ranking opportunities
- Adaptive chat API (`chat.py`) with intent detection, incremental profile extraction, corrections and requirement changes
- Deterministic fallback pipeline so the chat works without an LLM API key (see `llm.py`)
- Chat UI (`/chat`) with free text, quick replies, structured option chips, profile/request sidebars, recommendation cards, typing indicator and session recovery after refresh
- Chat sessions persist structured profile, requirement and message history across requests
- Test suite (pytest) covering the database, opportunities, profiles, eligibility, recommendations and chat

Phase 5 (RAG, vector search, document retrieval, notifications and similar
features) is the next phase.

## Disclaimer

Recommendations are based on the information provided and the eligibility
criteria available in our database. Please verify the latest criteria,
deadline and application process on the official source before applying.