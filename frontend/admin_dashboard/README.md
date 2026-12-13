# RTO Admin Dashboard

React + Vite admin interface for the Citizen Traffic Violation project.

## Run locally

```powershell
cd frontend\admin_dashboard
npm install
npm run dev
```

Open `http://localhost:5173`. Copy `.env.example` to `.env.local` to change
`VITE_API_BASE_URL`; the default is `http://127.0.0.1:8000`.

The access token is kept in memory only and is cleared on sign-out, expiry, or
page reload. Backend role checks remain authoritative; the app verifies the
current user at `/api/auth/me` and permits only the `ADMIN` role.

## Implemented backend integration

- `POST /api/auth/login`, `GET /api/auth/me`
- `GET /api/admin/dashboard/summary`
- `GET /api/admin/analytics` for stored category, 30-day report, AI/OCR status,
  and review aggregates
- `GET /api/admin/reports` with status, violation type, and pagination filters
- `GET /api/violations/{report_id}` for report details
- `PATCH /api/admin/reports/{report_id}/status` for allowed status transitions

The Analytics page uses persisted records only; it does not estimate or
fabricate results. The backend still has no admin citizen directory,
evidence-list, AI/OCR result-read, or rule-engine result-read endpoints, so
those modules are not populated with sample results. The backend CORS
configuration must include `http://localhost:5173` before browser API calls
can succeed.
