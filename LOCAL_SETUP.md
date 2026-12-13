# Local Setup

## Verified environment

- System Python: 3.15.2; backend virtual environment: 3.13.17
- Flutter: 3.47.5, stable tag 6a19cca564
- Dart: 3.13.4
- Flutter SDK: `C:\src\flutter-3.47.5`
- Old Flutter SDK: `C:\src\flutter` remains untouched
- Node.js: 26.8.1; npm: 11.19.0
- PostgreSQL 17.12 is running; `traffic_db` connects at Alembic revision `0004_username_unique_cleanup`
- Redis client/configuration exists, but no Redis service is listening on port 6379
- YOLO model files `ai-service\models\best.pt` and `best.onnx` are present
- Chrome is available; Android SDK is not installed/configured

## Flutter SDK

The old SDK was inconsistent: Flutter 3.24.3 bundled Dart 3.5.3 while its own
`flutter` and `flutter_test` package metadata required Dart 3.13+. A clean
Flutter 3.47.5 SDK was checked out from the official Flutter Git tag
`3.47.5` at `C:\src\flutter-3.47.5`.

The user `PATH` was updated to place `C:\src\flutter-3.47.5\bin` ahead of
`C:\src\flutter\bin`.

## Citizen Flutter app

From the project root:

```powershell
cd frontend\citizen_app
C:\src\flutter-3.47.5\bin\flutter.bat clean
C:\src\flutter-3.47.5\bin\flutter.bat pub get
C:\src\flutter-3.47.5\bin\flutter.bat analyze
C:\src\flutter-3.47.5\bin\flutter.bat test
C:\src\flutter-3.47.5\bin\flutter.bat build web
```

Run in Chrome:

```powershell
cd frontend\citizen_app
C:\src\flutter-3.47.5\bin\flutter.bat run -d chrome --web-port 5001 --dart-define=API_BASE_URL=http://127.0.0.1:8000
```

Open `http://localhost:5001`.

## Backend

A virtual environment is available at `backend\.venv`. The existing
`backend\.env` is configured for the verified PostgreSQL database. Run
Uvicorn from the backend directory so its `.env` is loaded:

```powershell
Set-Location 'E:\Sem 3 Project\Citizen_Traffic_Violation_-_AI\backend'
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000
```

The VS Code task `Backend API (PostgreSQL)` runs this command from the correct
working directory. Do not copy secrets into task arguments or source control.

Swagger: `http://127.0.0.1:8000/docs`

Health: `http://127.0.0.1:8000/api/health`

The API health response reports database connectivity separately from Redis
availability. The current PostgreSQL database is reachable; Redis is not.

## Database migration

The configured PostgreSQL database was checked read-only and already reports
revision `0004_username_unique_cleanup`. No migration was run. Before applying
future migrations, inspect the target schema and migration history and back up
any data-bearing database.

```powershell
cd backend
.\.venv\Scripts\alembic.exe upgrade head
```

## OCR and rule engine

```powershell
cd repository-root
python -m pytest ocr/tests/test_ocr.py -q
.\backend\.venv\Scripts\python.exe -m pytest rule-engine/tests/test_engine.py -q
```

The OCR core tests pass under the installed system Python. PaddleOCR and
PaddlePaddle are not installed, so OCR worker inference is unavailable; Redis
must also be running for queued OCR jobs.

The rule engine test suite passed 5 tests.

## AI/ML

The YOLO worker and inference wrapper are present, and both configured model
formats (`best.pt`, `best.onnx`) exist. `ultralytics` is not installed in the
backend environment, so live inference cannot start until that dependency and
Redis are available. Worker unit tests use mocks and do not validate model
inference.

## Redis

The backend Redis client is installed and Redis is configured, but no Redis
service, executable, Docker runtime, or listener is available. The API can serve
database-backed requests, but AI/OCR job queues and worker processes cannot run.
Installing Redis or changing machine-level settings requires user approval.

## Verified validation

- `flutter pub get`: passed
- `flutter analyze`: passed, no issues
- `flutter test`: passed, 3 tests
- `flutter build web`: passed
- Backend test suite: passed, 44 tests
- OCR core tests: passed, 8 tests
- Rule engine tests: passed, 5 tests
- AI worker unit tests: passed, 8 tests (mocked dependencies)
- Swagger/OpenAPI: HTTP 200
- Health: database connected; Redis unavailable
- Real API workflow against FastAPI: registration 201, login 200, current user
  200, report creation 201, evidence upload 201, report history 200
- Citizen app: serving on `http://127.0.0.1:5001`
- `flutter build apk --debug`: blocked by missing Android SDK
- Admin dashboard: serving on `http://127.0.0.1:5173`
- YOLO/PaddleOCR inference: blocked by missing runtime dependencies and Redis

VS Code tasks are available for the PostgreSQL-backed API, the Flutter Citizen
App in Chrome, and the local-only RTO Admin Dashboard.
