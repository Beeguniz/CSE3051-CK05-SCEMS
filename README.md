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
POST /api/auth/login
POST /api/auth/logout
GET  /api/auth/me
GET  /api/buildings
GET  /api/buildings/{building_id}
GET  /api/energy/summary
GET  /api/energy/daily
GET  /api/energy/rooms
GET  /api/energy/buildings
GET  /api/occupancy/summary
GET  /api/waste/summary
GET  /api/waste/events
GET  /api/waste/rooms
GET  /api/waste/buildings
GET  /api/alerts
GET  /api/alerts/summary
GET  /api/alerts/{alert_id}
POST /api/alerts
POST /api/alerts/sync-detected
PATCH /api/alerts/{alert_id}/status
PATCH /api/alerts/{alert_id}
GET  /api/reports/weekly
POST /api/automation/weekly-report
GET  /api/assistant/status
POST /api/assistant/chat
POST /api/assistant/weekly-summary
POST /api/assistant/alert-explanation
POST /api/rag/query
POST /api/agent/tool
```

Read-only endpoints are available to authenticated users according to role. Alert
sync, alert mutations, automation and agent tools require `operator` or `admin`;
agent write tools additionally require explicit confirmation. The Swagger page at
`/docs` is the authoritative reference for request bodies, query parameters,
status codes and response contracts.

## Quality checks

Always run tests with the project virtual environment:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
git diff --check
git status --short
```

Tests use temporary databases, do not require Ollama, and do not write to the production database. Do not change existing tests only to make CI pass.

### Test coverage

The test suite covers the following areas:

| Area | Covered behavior |
|---|---|
| Authentication | Login, invalid password, token validation, logout and role checks |
| Authorization | Viewer blocked from operator/admin actions |
| Buildings | Listing, detail lookup and unknown-building `404` |
| Energy | Summary, daily, room/building scope, date filters and energy units |
| Occupancy | Schedule matching, valid readings and utilization metrics |
| Waste detection | AC/light waste, after-hours, power spike and event grouping |
| Sensor faults | Non-OK sensor data does not become waste; `SENSOR_FAULT` is generated |
| Alerts | CRUD, lifecycle, coalescing and idempotent detector synchronization |
| Automation | Weekly report composition, retry and idempotency |
| AI/RAG | Scope, backend facts, fallback, structured output and retrieval grounding |
| Security | Agent allowlist, write confirmation, token expiry/revocation, MFA helpers and security headers |

Run the complete suite:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The CI workflow is the final source of truth for the pass count. A local run
must use the pinned versions in `requirements-dev.txt`; in particular, keep
Starlette/FastAPI compatible with the pinned `httpx` version used by
`TestClient`.

## Data and limitations

- The current dataset is simulated IoT data, not live campus data.
- There is no independent MQTT or real-time ingestion runtime yet.
- AI output is advisory and must be checked against backend metrics.
- When Ollama is unavailable, the fallback uses backend facts and templates.

## Security layers

SCEMS applies three local-demo security layers: (1) PBKDF2 password checks,
short-lived signed tokens with unique `jti` values and server-side revocation;
(2) role-based authorization on every protected endpoint; and (3) operational
protection through failed-login lockout, security headers, audit-ready request
boundaries, and session-scoped browser storage. Set `SCEMS_AUTH_SECRET` and
override the demo passwords before any non-local deployment. A bearer token
that is already stolen can still be used until expiry or revocation, so real
deployment should add HTTPS, MFA and an external identity provider.

### Local HTTPS and admin MFA

Generate a local certificate and run the API over HTTPS:

```powershell
.\scripts\run_https.ps1
```

The demo endpoint is `https://127.0.0.1:8443`; a self-signed certificate warning
is expected until the certificate is trusted locally.

Generate a TOTP secret for the admin account, add it to an Authenticator app,
then set it before starting the server:

```powershell
python scripts/setup_mfa.py
$env:SCEMS_ADMIN_MFA_SECRET = '<secret printed by the script>'
```

When this variable is present, admin login requires the six-digit code. Viewer
and operator login remain password-only for the local demo.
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
- [Hồ sơ quản trị, AI và truy vết](docs/ho_so_quan_tri.md)
- [Mô hình ROI](docs/roi.md)

## Latest implementation notes

- `AC_WASTE` and `LIGHT_WASTE` are detected whenever equipment is on while
  occupancy is zero. `AFTER_HOURS` uses the operational window from 18:00 to
  06:00, requires no schedule and zero occupancy, and persists for 40 minutes.
- Non-OK sensor states (`MISSING`, `INVALID`, `STALE`, `OCCUPANCY_FAULT`) are
  excluded from energy/occupancy KPIs and produce `SENSOR_FAULT` instead of a
  false waste conclusion.
- The local assistant supports Vietnamese/no-diacritic topic, building, room
  and date recognition, backend-grounded answers, local Ollama fallback and
  conversation scope carried in the dashboard session.
- Current Dataset V1.0 evidence: 24,034.92 kWh consumed and 547.75 kWh of
  estimated avoidable AC/lighting waste across the eight-week simulation.
- The repository includes local HTTPS and admin TOTP-MFA setup scripts. HTTPS
  certificates and MFA secrets are local-only and must never be committed.

## Contribution workflow

1. Create an issue with acceptance criteria.
2. Create a `feat/...`, `fix/...`, `test/...`, or `docs/...` branch from `main`.
3. Add or update tests for new behavior.
4. Run pytest and `git diff --check` locally.
5. Open a small pull request to `main`, wait for green CI, and get at least one reviewer approval.

Do not push directly to `main`. Never commit `.env`, API keys, passwords, `.venv`, production databases, or personal data.
