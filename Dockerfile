# Project Sentinel — AI-Powered Security Operations Center

![Project Sentinel](docs/screenshot-placeholder.png)

A full-stack, production-grade SOC platform built with FastAPI, React, PostgreSQL, Redis, and Groq AI.

---

## Features

- **Security Event Ingestion** — JSON + CSV bulk import, Pydantic validation, PostgreSQL persistence
- **Detection Engine** — Modular rule engine: brute force, impossible travel, privilege escalation, port scanning, malware IOCs
- **AI Security Analyst** — Groq-powered explanations, recommendations, summaries
- **Threat Intelligence** — IP/domain/hash reputation (mock + extensible to VirusTotal, AbuseIPDB, OTX)
- **Incident Management** — Full lifecycle: Open → Investigating → Resolved → Closed
- **Alert Management** — Auto-generated alerts with acknowledgement workflow
- **Dashboard** — KPIs, charts (events over time, severity distribution, threat categories)
- **Threat Map** — Interactive world map with attack origins/destinations
- **Investigation Workbench** — Search, filter, correlate, timeline
- **Audit Logging** — All user/system actions tracked
- **Notifications** — In-app + email (SMTP)
- **RBAC** — Admin / Analyst / Viewer roles
- **JWT Auth** — Access + refresh tokens, bcrypt password hashing

---

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.12, FastAPI, SQLAlchemy, Alembic |
| Database | PostgreSQL 16 |
| Cache / Queue | Redis 7, Celery |
| AI | Groq API (OpenAI-compatible) |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS, shadcn/ui, Recharts |
| Infrastructure | Docker, Docker Compose |
| Testing | Pytest, React Testing Library |

---

## Quick Start (Docker)

```bash
git clone https://github.com/yourname/sentinel.git
cd sentinel
cp .env.example .env
# Edit .env — set GROQ_API_KEY and SECRET_KEY at minimum
docker compose up --build
```

Open: http://localhost:5173

Default admin credentials (change immediately):
- Email: `admin@sentinel.local`
- Password: `Sentinel@2024!`

---

## Local Development

### Prerequisites
- Python 3.12+
- Node.js 20+
- PostgreSQL 16
- Redis 7

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

# Run migrations
alembic upgrade head

# Seed initial data
python -m app.utils.seed

# Start API
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

---

## Environment Variables

See `.env.example` for all variables. Required:

| Variable | Description |
|----------|-------------|
| `SECRET_KEY` | JWT signing secret (generate with `openssl rand -hex 32`) |
| `DATABASE_URL` | PostgreSQL connection string |
| `REDIS_URL` | Redis connection string |
| `GROQ_API_KEY` | Groq API key |
| `GROQ_MODEL` | e.g. `llama-3.3-70b-versatile` |

---

## API Documentation

OpenAPI docs available at:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

---

## Project Structure

```
sentinel/
├── backend/
│   ├── app/
│   │   ├── api/routers/      # FastAPI route handlers
│   │   ├── core/             # Config, security, dependencies
│   │   ├── db/               # Database session, base
│   │   ├── models/           # SQLAlchemy ORM models
│   │   ├── schemas/          # Pydantic request/response models
│   │   ├── services/         # Business logic
│   │   ├── tasks/            # Celery async tasks
│   │   └── utils/            # Helpers, seeding
│   ├── tests/
│   ├── alembic/
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/       # Reusable UI components
│   │   ├── pages/            # Route-level pages
│   │   ├── hooks/            # Custom React hooks
│   │   ├── store/            # Zustand state management
│   │   ├── lib/              # API client, utilities
│   │   └── types/            # TypeScript interfaces
│   ├── Dockerfile
│   └── package.json
├── docker/
│   └── nginx.conf
├── docker-compose.yml
└── .env.example
```

---

## Testing

```bash
# Backend
cd backend
pytest tests/ -v --cov=app --cov-report=html

# Frontend
cd frontend
npm test
```

---

## License

MIT
