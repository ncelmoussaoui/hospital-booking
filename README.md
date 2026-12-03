# 🏥 Hospital Booking API

[![Tests](https://github.com/ncelmoussaoui/hospital-booking/actions/workflows/tests.yml/badge.svg)](https://github.com/ncelmoussaoui/hospital-booking/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A REST API for booking hospital appointments: patients find doctors by specialty,
see free time slots and book, cancel or reschedule appointments — **without double bookings**,
even when many people click "book" at the same moment.

### 🌐 Live demo: **[hospital-booking-1sag.onrender.com/docs](https://hospital-booking-1sag.onrender.com/docs)**

> ⏳ Runs on a free plan: the first request after a quiet period can take up to a minute
> while the server wakes up.
>
> ⚠️ **Demo only — all patients, doctors and appointments are fictional.
> Please do not enter real personal or health data.**

**Try it:** open the link → click **Authorize** → log in with a demo account
(the e-mail goes into the `username` field):

| Role | E-mail | Password |
|---|---|---|
| Patient | `max.mustermann@example.com` | `demo1234` |
| Doctor | `anna.becker@example.com` | `demo1234` |

Then try `GET /appointments` (only *your* appointments), `GET /slots?status=available`
and `POST /appointments` with a free `slot_id`.

---

## ✨ Features

- **Doctors & specialties** – public search, e.g. `GET /doctors?specialty_id=2`
- **Time slots** – doctors publish slots; overlapping slots for the same doctor are rejected
- **Booking, cancelling, rescheduling** – a cancelled slot becomes bookable again
- **Login with roles** (JWT, Argon2 password hashing)
  - **Patient:** sees and manages only their own data and appointments
  - **Doctor:** manages their own slots, sees only their own patients
  - **Admin:** manages everything
- **Validation & consistent errors** – `401` not logged in · `403` not allowed ·
  `404` not found · `409` conflict (e.g. slot already taken) · `422` invalid input;
  unexpected errors return a generic `500` without internal details
- **Interactive API docs** (Swagger UI) at `/docs`

## ⭐ Highlight: no double bookings

Two requests for the same slot can arrive within milliseconds. Checking
"is the slot free?" in Python and then saving is not enough — both requests
would see a free slot. The API uses **two independent safeguards in the database**:

1. **Row lock (`SELECT … FOR UPDATE`)** – the first request locks the slot row;
   the second has to wait and then sees that the slot is already booked → `409`.
2. **Partial unique index** – at most one *non-cancelled* appointment per slot.
   Even if a bug bypassed the lock, PostgreSQL would reject the second row → `409`.

```mermaid
sequenceDiagram
    participant A as Patient A
    participant B as Patient B
    participant API as FastAPI
    participant DB as PostgreSQL
    A->>API: POST /appointments (slot 42)
    B->>API: POST /appointments (slot 42)
    API->>DB: SELECT slot 42 FOR UPDATE (A)
    Note over DB: row locked for A
    API->>DB: SELECT slot 42 FOR UPDATE (B)
    Note over DB: B waits …
    API->>DB: insert appointment, slot = booked, COMMIT (A)
    API-->>A: 201 Created
    DB-->>API: lock released, B sees slot is booked
    API-->>B: 409 Conflict
```

**Proven by a test:** 10 threads book the same slot at the same time → exactly
one `201`, nine `409`. The test was checked against broken versions of the code
(safeguards removed) to make sure it really fails when the protection is missing.

## 🏗️ Architecture

```mermaid
flowchart LR
    U["Browser / Swagger UI"] -- HTTPS --> R
    subgraph Render["Render (Frankfurt) · Docker"]
        R["FastAPI + Uvicorn<br/>runs migrations on start"]
    end
    R -- "SQL over TLS" --> N[("Neon PostgreSQL<br/>(Frankfurt)")]
    G["git push"] --> CI["GitHub Actions<br/>tests + Docker build"]
    G -- auto-deploy --> R
```

Inside the app, each request goes through the same layers:

```
routers/        HTTP endpoints, status codes, permission checks
   │
auth.py         who is logged in? (JWT) · which role?
   │
models/         SQLModel classes: database tables + input/output schemas
   │
database.py     SQLAlchemy engine/session → PostgreSQL
```

### Data model

```mermaid
erDiagram
    SPECIALTY ||--o{ DOCTOR : has
    DOCTOR ||--o{ SLOT : offers
    SLOT ||--o{ APPOINTMENT : "booked by (max. 1 active)"
    PATIENT ||--o{ APPOINTMENT : books
    USER_ACCOUNT |o--o| PATIENT : "login for"
    USER_ACCOUNT |o--o| DOCTOR : "login for"
```

## 🛠️ Tech stack

| Area | Tools |
|---|---|
| API | FastAPI, Pydantic, Uvicorn |
| Database | PostgreSQL (16 locally / in CI, 18 on Neon), SQLModel / SQLAlchemy, Alembic migrations |
| Security | JWT (PyJWT), Argon2 (pwdlib), role-based permissions |
| Frontend *(in progress)* | React 19, TypeScript, Vite, TanStack Query |
| Tests | pytest — 154 tests against a real PostgreSQL, incl. concurrency tests · Vitest + Testing Library |
| DevOps | Docker (multi-stage, non-root), docker compose, GitHub Actions, uv |
| Hosting | Render (app) + Neon (database), both in the EU |

## 🚀 Run it locally

**Requirements:** [Docker Desktop](https://www.docker.com/products/docker-desktop/) and Git.

```bash
git clone https://github.com/ncelmoussaoui/hospital-booking.git
cd hospital-booking
cp .env.example .env
```

Open `.env` and set values:

```bash
# database in docker-compose.yml: user, password and database are all "hospital"
DATABASE_URL=postgresql+psycopg://hospital:hospital@localhost:5433/hospital
# any random string with at least 32 characters, e.g. from:
#   python -c "import secrets; print(secrets.token_hex(32))"
JWT_SECRET_KEY=...
```

### Option A – everything in Docker

```bash
docker compose --profile app up -d --build             # database + API
docker compose exec api python -m app.seed             # demo data (password: demo1234)
docker compose exec api python -m app.create_admin you@example.com   # optional admin
```

→ open <http://localhost:8000/docs>. Database migrations run automatically on start.

### Option B – API on your machine (for development)

Requires Python 3.14 and [uv](https://docs.astral.sh/uv/).

```bash
docker compose up -d          # only the database (port 5433)
uv sync                       # install dependencies from uv.lock
uv run alembic upgrade head   # create the tables
uv run python -m app.seed     # demo data
uv run uvicorn app.main:app --reload
```

### Frontend (React)

Requires Node.js 24. With the API running on port 8000:

```bash
cd frontend
npm install
npm run dev     # → http://localhost:5173
```

Details: [frontend/README.md](frontend/README.md).

### Run the tests

```bash
docker compose up -d   # tests use their own database "hospital_test" (created automatically)
uv run pytest -v

cd frontend && npm test
```

## 📁 Project structure

```
app/
├── main.py            FastAPI app, routers, error handlers
├── config.py          settings from environment variables / .env
├── database.py        database connection
├── auth.py            current user + role checks
├── security.py        password hashing, JWT tokens
├── errors.py          global error handlers (409 / 500)
├── models/            tables and schemas (specialty, doctor, patient, slot, appointment, user)
├── routers/           endpoints, one file per resource
├── seed.py            demo data:      python -m app.seed [--reset] [--days N]
└── create_admin.py    first admin:    python -m app.create_admin <email>
migrations/            Alembic database migrations
tests/                 pytest tests (real PostgreSQL)
frontend/              React + TypeScript app (Vite)
.github/workflows/     CI: tests, migration check, Docker build, frontend lint/test/build
Dockerfile             production image
DEPLOYMENT.md          step-by-step deployment guide (German)
ROADMAP.md             project plan and progress (German)
```

## 🔒 Privacy & security

- **Demo data only.** The seed script refuses to run when `APP_ENV=production`.
- Passwords are stored only as **Argon2 hashes**; logins with an unknown e-mail and with
  a wrong password take the same time (no user enumeration).
- Secrets (`JWT_SECRET_KEY`, database password) come from environment variables and are
  never committed; a key shorter than 32 characters stops the app from starting.
- SQL logging is off by default so patient data does not end up in logs.
- Error responses never contain stack traces or database details.
- **CORS:** browsers may call the API only from the configured frontend addresses
  (`CORS_ORIGINS`); logins use a bearer token, not cookies.
- The Docker image runs as a non-root user and contains no `.env` file or tests.
- App and database are hosted in **Frankfurt (EU)**.

## 🗺️ Roadmap

- [x] **Milestone 1 – Backend live:** API, roles, double-booking protection, tests, CI, Docker, deployment
- [ ] **Milestone 2 – React frontend:** doctor search, calendar, booking, "my appointments"
- [ ] **Milestone 3 – AI:** suggest a specialty from symptoms (pgvector, *no diagnosis*),
      AI agent that finds and books appointments after user confirmation

Details: [ROADMAP.md](ROADMAP.md) (German).

## 📄 License

[MIT](LICENSE)
