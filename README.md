# SCEMS - Smart Campus Energy Management System

SCEMS is a decision-support system for campus energy, occupancy, and waste-event monitoring. It combines simulated IoT data, FastAPI, SQLite, a web dashboard, anomaly detection, weekly reports, and a local AI assistant.

SCEMS does not control electrical devices. Detector, AI, and ROI results must be checked against backend data before operational decisions are made.

## Quick start on Windows

Run these commands from the repository root:

```powershell
py -3.10 -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open:

```text
Dashboard: http://127.0.0.1:8000/dashboard/
API docs:  http://127.0.0.1:8000/docs
Health:    http://127.0.0.1:8000/health
```

If port 8000 is already in use, stop the old server or use another port:

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

## Demo roles

SCEMS uses local demo accounts. Configure credentials in the runtime environment and never commit real passwords.

- `viewer`: read-only dashboard, reports, and data access.
- `operator`: read access, reports, AI questions, and permitted operational actions.
- `admin`: highest application role.

Viewer users cannot update alert status, synchronize detected alerts, or call operator/admin actions.

## Optional Ollama assistant

Ollama is optional. If Ollama or the configured model is unavailable, the API returns a deterministic backend-based fallback.

In a separate PowerShell window:

```powershell
ollama serve
ollama pull qwen2.5:3b
```

Check readiness with `GET /api/assistant/status`.

Main AI endpoints:

```text
POST /api/assistant/chat
POST /api/assistant/weekly-summary
```

The assistant is read-only by default. Write actions require an allowlisted tool and explicit confirmation.

## Main capabilities

- Energy summaries at campus, building, and room scope.
- Daily energy charts and building comparisons.
- Schedule-based occupancy analysis.
- Detection of `AC_WASTE`, `LIGHT_WASTE`, `AFTER_HOURS`, and `POWER_SPIKE`.
- Consecutive-sample grouping into anomaly events.
- Alert lifecycle: `OPEN`, `ACKNOWLEDGED`, and `RESOLVED`.
- Idempotent weekly reports with an audit run log.
- Structured local-LLM responses with semantic scope and deterministic fallback.
- Allowlisted read and confirmation-gated agent tools.

## Main API endpoints

```text
GET  /api/buildings
GET  /api/energy/summary
GET  /api/energy/daily
GET  /api/energy/buildings
GET  /api/occupancy/summary
GET  /api/waste/summary
GET  /api/waste/events
GET  /api/alerts
GET  /api/alerts/summary
GET  /api/reports/weekly
```

The Swagger page at `/docs` is the authoritative reference for request bodies, query parameters, and response contracts.

## Quality checks

Always run tests with the project virtual environment:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
git diff --check
git status --short
```

Current repository test result:

```text
114 passed, 1 warning
```

Tests use temporary databases, do not require Ollama, and do not write to the production database. Do not change existing tests only to make CI pass.

## Data and limitations

- The current dataset is simulated IoT data, not live campus data.
- There is no independent MQTT or real-time ingestion runtime yet.
- AI output is advisory and must be checked against backend metrics.
- When Ollama is unavailable, the fallback uses backend facts and templates.
- ROI is an estimate; tariff, operating cost, and alert-handling cost must be verified before real deployment.
- Ground truth is for offline evaluation only and must not be used to create operational KPIs.
- Official locked-test operational-incident metric: precision 81.63%, recall 100%, F1 89.89%, and 0.30 false alarms per room/week.
- Raw event-type counts remain in evaluator output for traceability; they are not a second acceptance KPI.

## Documentation

- [Functional specification](spec.md)
- [1. SRS and specification](docs/01_SRS_va_dac_ta.md)
- [2. Architecture, ERD and API](docs/02_kien_truc_ERD_API.md)
- [3. Dataset and quality](docs/03_dataset_va_chat_luong.md)
- [4. Testing and evaluation](docs/04_kiem_thu_va_danh_gia.md)
- [5. AI, M7, M8 and M9](docs/05_AI_M7_M8_M9.md)
- [6. Governance, ROI and traceability](docs/06_governance_ROI_truy_vet.md)

## Contribution workflow

1. Create an issue with acceptance criteria.
2. Create a `feat/...`, `fix/...`, `test/...`, or `docs/...` branch from `main`.
3. Add or update tests for new behavior.
4. Run pytest and `git diff --check` locally.
5. Open a small pull request to `main`, wait for green CI, and get at least one reviewer approval.

Do not push directly to `main`. Never commit `.env`, API keys, passwords, `.venv`, production databases, or personal data.
