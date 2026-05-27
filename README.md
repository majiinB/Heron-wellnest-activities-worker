# Heron Wellnest Activities Worker

A background worker that consumes Pub/Sub events from the front-facing Activities API and processes user activities (journal entries, gratitude, flip-and-feel, pet interactions, etc.) to evaluate and update daily quest progress.

## Table of Contents
- [Features](#features)
- [Tech Stack](#tech-stack)
- [Architecture](#architecture)
- [Getting Started](#getting-started)
- [Configuration and Environment Variables](#configuration-and-environment-variables)
- [Quest Checking Flow](#quest-checking-flow)
- [Extending Activity Checks](#extending-activity-checks)
- [Troubleshooting](#troubleshooting)
- [Project Structure](#project-structure)
- [License & Authors](#license--authors)

## Features
- Consumes pubsub events for activities (`JOURNAL_ENTRY_CREATED`, `GRATITUDE_ENTRY_CREATED`, `FLIP_FEEL_ENTRY_CREATED`, ...).
- Validates and checks daily quest completion (creates `user_quests` when needed, updates status to `complete`).
- Extensible activity checkers (add handlers for new event types).
- Uses PostgreSQL (Supabase) and async SQLAlchemy / asyncpg for DB access.
- Supports containerized deployment.

## Tech Stack
- Python 3.12+
- Async SQLAlchemy, asyncpg
- Google Cloud Pub/Sub (publish/subscribe)
- PostgreSQL / Supabase
- Docker
- pytest (for tests)

## Architecture
- Frontend / Activities API → publishes events to Pub/Sub topics.
- Activities Worker (this repo) → subscribes to topics, validates events, queries DB, updates `user_quests` and related records, emits follow-up messages as needed.

Event examples published by the Activities API:
- `JOURNAL_ENTRY_CREATED` (contains `userId`, `journalId`, `timestamp`)
- `GRATITUDE_ENTRY_CREATED` (contains `userId`, `checkInId`, `timestamp`)
- `FLIP_FEEL_ENTRY_CREATED` (contains `userId`, `checkInId`, `timestamp`)

## Getting Started

### Prerequisites
- Python 3.12+
- PostgreSQL (or Supabase)
- Google Cloud project with Pub/Sub (or emulator)
- `git`, `docker` (optional)

### Installation
1. Clone the repository
```bash
git clone <repository-url>
cd activities-worker
```

2. Create and activate a virtual environment, install deps
```bash
python -m venv .venv
# Windows
.\.venv\Scripts\activate
pip install -r requirements.txt
```

3. Create a `.env` file in the project root (see the "Configuration and Environment Variables" section below).

4. Start the worker locally
```bash
python -m app.worker
```

### Docker
```bash
docker build -t hw-activities-worker .
docker run --env-file .env hw-activities-worker
```

## Configuration and Environment Variables
Create a `.env` file at project root. Do not commit secrets. Important variables used by this project:
- `ENVIRONMENT` (e.g. `production`, `development`)
- `PORT`
- `DB_HOST`
- `DB_PORT`
- `DB_USER`
- `DB_PASSWORD`
- `DB_NAME`
- `CONTENT_ENCRYPTION_KEY`
- `CONTENT_ENCRYPTION_ALGORITHM`
- `GOOGLE_CLOUD_PROJECT_ID`
- `PUBSUB_JOURNAL_TOPIC`
- `PUBSUB_ACTIVITY_TOPIC`
- `PUBSUB_SUBSCRIPTION_*` (if subscribing)

> Note: Never commit keys or secrets to the repo. Use secret managers for production.

## Quest Checking Flow
The worker implements the following flow for each incoming activity event:
1. Load today's `daily_quest` records (global and personalized where applicable).
2. Inspect the incoming event type (`JOURNAL_ENTRY_CREATED`, `GRATITUDE_ENTRY_CREATED`, etc.).
3. Find or create a `user_quests` record for `(user_id, daily_quest_date)`.
4. If no `user_quests` record exists, create one in `pending` state.
5. If the existing `user_quests` record status is not `pending`, skip further processing.
6. For `pending` records, dispatch to the appropriate activity checker (e.g., `check_journal_entry`).
7. If the checker validates completion, update `user_quests.status` to `complete` and set `completed_at`.
8. Optionally publish follow-up messages or reward handling jobs.

## Extending Activity Checks
- Centralize dispatch logic in `quests_service` (or `activities_service`).
- Implement modular check functions in `activities_service` with a signature like:
```py
async def check_journal_entry(user_id: str, journal_id: str) -> bool: ...
```
- Add mapping of `eventType` → checker function in a registry and call the checker with event payload.
- Keep checkers idempotent and DB-safe (verify records exist and belong to the user).
- Example event-to-check mapping:
  - `JOURNAL_ENTRY_CREATED` → `check_journal_entry`
  - `GRATITUDE_ENTRY_CREATED` → `check_gratitude_entry`
  - `FLIP_FEEL_ENTRY_CREATED` → `check_flip_feel_entry`

## Troubleshooting
- Error: `asyncpg.exceptions.InternalServerError: Tenant or user not found`
  - Verify DB credentials and `DB_USER`/`DB_HOST` are correct.
  - Confirm the connecting role/user exists in the DB and has access to the DB.
  - If using Supabase, ensure you are using the correct connection string (pooler vs direct) and the user was not rotated.
- Pub/Sub not delivering:
  - Ensure `PUBSUB_*` topics/subscriptions exist and the worker's service account has subscribe permissions.
- Quest checks failing:
  - Verify `daily_quests`, `quest_definitions`, and `user_quests` table rows exist for the given date and user.
  - Ensure checkers validate ownership (event `userId` matches DB record owner).

## Project Structure
A typical layout:
```
.
├── app/
│   ├── controllers/        # Pub/Sub handlers, HTTP (if any)
│   ├── service/            # business logic (quests_service, activities_service)
│   ├── repository/         # DB access layers
│   ├── models/             # ORM models/entities (UserQuest, DailyQuest, QuestDefinition)
│   ├── utils/              # db utils, pubsub helpers, encryption utilities
│   ├── worker.py           # worker entrypoint / subscription loop
│   └── ...
├── tests/
├── Dockerfile
├── requirements.txt
├── .env.example
└── README.md
```

## Testing
- Run tests with pytest:
```bash
pytest
```
- Add tests for each checker function to ensure idempotence and correct status transitions.

## Deployment
- Containerize and deploy to your preferred environment (Cloud Run, Cloud Run jobs, Kubernetes).
- Use CI to run tests, build image, and deploy.
- Inject secrets using your cloud provider's secret manager.

## License & Authors
- This project is private / proprietary to the Heron Wellnest platform.
- Author / Maintainer: Arthur M. Artugue

---
**Last Updated**: 2026-05-27

