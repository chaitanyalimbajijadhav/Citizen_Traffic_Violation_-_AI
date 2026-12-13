# AI Worker

The worker consumes `ai:jobs` from the backend's configured Redis instance. It
downloads image evidence through the backend's worker-only endpoint, runs the
existing YOLO detector once per process, and posts validated results to the
backend. The worker does not create report or evidence records.

The detector preserves the AI module's `violation`, `confidence`, `bbox`,
`needs_review`, and optional `human_review` output. The production primary
model is `models/best.pt` at confidence `0.25`.

Set `AI_ENABLE_TRIPLE_RIDING_MODEL=true` to opt into
`models/best_triple_riding_candidate.pt` at confidence `0.54`. Candidate
boxes overlapping primary detections at IoU `0.50` or higher are deduplicated.

## Configuration

Copy `.env.example` to `.env`. Set `REDIS_URL` to the same Redis instance used
by the backend, set `BACKEND_API_URL`, and set the same random
`AI_WORKER_TOKEN` in both `ai-service/.env` and `backend/.env`. Generate the
token locally with:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Set `AI_MODEL_PATH` to the existing model file. Both `.pt` and `.onnx` paths
use the existing Ultralytics inference wrapper. Do not substitute `yolo11n.pt`
or retrain/replace the supplied model.

The backend needs its PostgreSQL settings, `REDIS_URL`, and `AI_WORKER_TOKEN`
in `backend/.env`; the worker needs the values above in `ai-service/.env`.
Apply pending backend migrations only after reviewing the existing database.

## Run

In one PowerShell window:

```powershell
Set-Location 'E:\Sem 3 Project\Citizen_Traffic_Violation_-_AI\backend'
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In another PowerShell window:

```powershell
Set-Location 'E:\Sem 3 Project\Citizen_Traffic_Violation_-_AI\ai-service'
..\backend\.venv\Scripts\python.exe -m traffic_ai.worker
```

Image evidence uploads are queued automatically when Redis is configured. If
Redis is unavailable, the evidence remains stored and the upload response
reports `QUEUE_UNAVAILABLE`. Failed jobs are retried; jobs whose final result
cannot reach the backend are retained in `ai:jobs:dead-letter`. The worker
uses a Redis lease and recovers in-flight jobs on restart. The result API
deduplicates persisted results by `job_id`.

Tests for the worker use mocked Redis, HTTP, and detector dependencies. A real
model-inference test requires the trained model file, Ultralytics dependencies,
and compatible Python/runtime support.
