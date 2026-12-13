# M5 Backend and Database

FastAPI backend for citizen accounts, traffic-violation reports, evidence metadata,
AI/OCR result contracts, and administrative report review. PostgreSQL is the
intended deployment database; tests use an isolated in-memory SQLite database.

## Architecture

- `app/api`: HTTP routes and authorization dependencies
- `app/core`: environment-based settings and JWT/password utilities
- `app/db`: SQLAlchemy base, engine, and request-scoped sessions
- `app/models`: users, citizen profiles, reports, evidence, processing results,
  reviews, audit events, and status history
- `app/schemas`: Pydantic request/response validation
- `app/services`: report transitions, audit records, processing and file storage
- `alembic/versions`: existing M5 schema baseline and additive M5 extension
- `tests`: auth, citizen, report, evidence, admin and model tests

The existing `users`, `reports`, `evidence`, `ai_results`, `ocr_results`,
`reviews`, and `audit_logs` tables are retained. The migration adds the
`citizen_profiles` and `report_status_history` tables and new report/user fields;
it does not create duplicate report or processing-result tables.

## Prerequisites and setup

Use Python 3.10+ and PostgreSQL. Redis is optional unless AI-job queue endpoints
are used.

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edit `.env` with a real PostgreSQL URL and a cryptographically random
`JWT_SECRET` of at least 32 characters. Do not commit `.env`. For example,
generate a key locally with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

No database username, password, or JWT key is embedded in application defaults.

## Database and migration safety

Create the PostgreSQL database and user separately, then inspect the existing
schema and Alembic version before migrating. Existing installations may have
been initialized by SQLAlchemy `create_all` and may not have `alembic_version`.
Back up the database, compare it with revision `0001_initial`, and only then
stamp that revision if the schema matches. Do **not** blindly run the initial
revision against a populated, unversioned database.

```powershell
alembic current
alembic history
alembic upgrade head
```

Revision `0002_citizen_and_workflow` is additive and backfills the new fields
from legacy user/report columns. Downgrade intentionally refuses to drop
data-bearing tables/columns. This audit environment had no configured
`DATABASE_URL`, so no live PostgreSQL schema inspection or migration was run.

## Run and API docs

```powershell
uvicorn app.main:app --reload
```

Swagger: `http://127.0.0.1:8000/docs`  
OpenAPI: `http://127.0.0.1:8000/openapi.json`

## Create the first admin account

The backend has no public admin-registration endpoint. After configuring
`backend/.env`, applying the database schema as appropriate for the existing
database, and installing backend requirements, seed an administrator from the
backend directory:

```powershell
$env:ADMIN_EMAIL = "admin@example.gov"
python -m app.cli.seed_admin
```

For the selected email, the command creates an `ADMIN` if no account exists, or
updates the password hash and activates the account if it is already an
`ADMIN`. It refuses to promote an existing `CITIZEN`/`RTO` account or to create
a duplicate. Password and confirmation are entered using hidden console input;
passwords are not accepted from command-line arguments or environment
variables. `ADMIN_FULL_NAME` may be set for a new account; otherwise the command
prompts for it.

Use `python -m app.cli.seed_admin --check` to list configured-database admins,
or `python -m app.cli.seed_admin --check --email $env:ADMIN_EMAIL` to inspect a
specific email/username without prompting or changing data. Only identifiers,
role, and active state are printed; password hashes are never displayed.

The example CORS configuration includes the exact local admin origins:
`http://localhost:5173` and `http://127.0.0.1:5173`.

## API endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/auth/register` | Citizen registration (`name`, `email`, `password`) |
| POST | `/api/auth/login` | Login using Flutter `identifier` or legacy `username` |
| GET | `/api/auth/me` | Current authenticated user |
| GET / PUT | `/api/citizens/me` | Get/update own profile |
| GET | `/api/citizens/me/reports` | Own reports, paginated |
| POST | `/api/violations` | Submit a report |
| GET | `/api/violations` | Admin/RTO listing with status/type filters and pagination |
| GET | `/api/violations/{report_id}` | Get an owned report or an admin/RTO report |
| GET | `/api/violations/my-reports` | Own report list |
| POST | `/api/evidence/upload/{report_id}` | Upload image/video evidence |
| GET | `/api/evidence/{evidence_id}` | Authorized evidence retrieval |
| PATCH | `/api/admin/reports/{report_id}/status` | Admin status transition and history |
| GET | `/api/admin/dashboard/summary` | Admin counts by report status |
| GET | `/api/admin/analytics` | Admin-only stored category, 30-day report, AI/OCR status, and review aggregates |
| GET | `/api/admin/reports` | Admin report listing/filtering |
| POST / GET | `/api/processing/reports/{report_id}/...` | Existing AI job/status/result contracts |
| POST | `/api/reviews/reports/{report_id}` | Existing role-protected review contract |
| GET | `/api/health` | Database and optional Redis health |

Protected endpoints require `Authorization: Bearer <access_token>`. Registration
always creates a `CITIZEN`; public registration cannot set privileged roles.
Legacy `/api/reports` and `/api/evidence/reports/{report_id}` paths remain as
hidden-schema compatibility aliases for existing M5 clients.

## AI/OCR contract

AI results accept `detected_violation`, `confidence_score` in `[0,1]`,
`processing_status`, optional `vehicle_number`, bounding boxes, and a review
flag. OCR results accept `vehicle_number`, raw text, `confidence_score` in
`[0,1]`, OCR status, and engine version. These endpoints persist integration
results only; they do not run YOLO, PaddleOCR, or traffic-rule calculations.

## Tests

```powershell
python -m pytest -q
```

Tests use SQLite in memory and temporary evidence storage. A passing test suite
does not replace PostgreSQL migration or deployment validation.
