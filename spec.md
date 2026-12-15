# SCEMS Functional Specification

## 1. Scope

SCEMS (Smart Campus Energy Management System) is a read-only analytics and
decision-support system for campus energy, occupancy and waste-event data. It
provides dashboards, REST APIs, weekly summaries, anomaly detection, a local
LLM assistant with deterministic fallback, and a restricted agent tool layer.

The system is not a direct control system: it does not switch equipment, write
to sensor devices, or claim that an LLM output is ground truth.

## 2. Actors

| Actor | Responsibility |
|---|---|
| Operator | View metrics, inspect events and alerts, request reports |
| Reviewer | Review pull requests and validate evidence before merge |
| Maintainer | Run migrations, tests, scheduled reports and releases |
| Local LLM service | Generate advisory summaries when available |
| Offline evaluator | Compare detector output with labelled test data |

## 3. Functional requirements

### FR-01 Dashboard

The web dashboard shall show energy KPIs, daily energy, building comparison,
occupancy, waste events and alert status. Date and building filters shall be
passed consistently to the API. Loading, empty, unavailable and error states
shall be visible to the user.

### FR-02 Building and room analytics

The API shall provide building details and energy summaries at campus, building
and room scope. Values shall include units and the selected period.

### FR-03 Detection

The detector shall identify `AC_WASTE`, `LIGHT_WASTE`, `AFTER_HOURS` and
`POWER_SPIKE` according to the documented rules. Consecutive samples shall be
grouped into events. Invalid readings shall be excluded and recorded as a
limitation; missing power-baseline data shall disable the power-spike rule
safely rather than fabricate a baseline.

### FR-04 Alerts

Users shall be able to list alerts, inspect an alert and update its lifecycle
status. Alert state transitions shall be auditable. Detection and alert
management remain separate concerns: detection must not silently create an
operational alert without the documented integration step.

### FR-05 Weekly report

The system shall generate a weekly report for a valid ISO date and optional
building. Repeating the same completed request shall be idempotent. Failed
runs may be retried, and each run shall expose a status and timestamp.

### FR-06 Local AI assistant

The assistant shall assemble backend metrics into a four-part prompt (role,
context, output contract and constraints), request structured JSON from the
local model, validate the result, and return a deterministic fallback when the
model is unavailable or returns invalid output. AI results are advisory and
must include limitations.

### FR-07 Safe agent tools

Only allowlisted tools may be called. Read tools may return energy summaries,
weekly reports and alerts. The alert-status write tool must require explicit
confirmation. Unknown tools, unsupported arguments and multiple tool calls in
one request must be rejected and logged.

## 4. Non-functional requirements

- API responses use documented HTTP status codes and JSON contracts.
- No CORS wildcard is used in a production configuration.
- The service must start from a clean checkout using the documented commands.
- Tests must be deterministic and must not require a live LLM or production DB.
- Secrets, `.env`, `.venv`, real databases and generated data must not be
  committed.
- Every PR must pass CI and receive the required review before merging to
  `main`.
- Charts must label units and use a zero-based axis where the metric contract
  requires it.

## 5. Boundary and rejection cases

| Case | Expected behaviour |
|---|---|
| Missing or malformed date | `422`, with a clear validation message |
| Unknown building or room | Empty/not-found response according to endpoint contract; never fabricated metrics |
| Empty period | Valid empty state with zero/empty data and explanation |
| Invalid sensor reading | Excluded from detection and included in limitation evidence |
| Missing power training data | Power-spike detection disabled safely |
| Ollama unavailable/invalid JSON | HTTP success with deterministic fallback and limitation |
| Repeated completed weekly report | Idempotent skip/reuse; no duplicate report |
| Unconfirmed agent write | Pending/rejected; no database mutation |
| Unknown agent tool/argument | Rejection and audit log |
| Concurrent duplicate automation | At most one completed result for the same idempotency key |

## 6. Acceptance evidence

The release candidate is accepted only when `.venv\\Scripts\\python.exe -m pytest -q` is green,
the dashboard can be opened from the documented URL, `/docs` exposes the API,
the local-LLM and fallback paths have been demonstrated, and the PR/release
checklists are complete. Offline detector metrics and ROI assumptions must be
reported separately from operational KPIs.

## 7. Out of scope

Real-time MQTT ingestion, equipment control, production authentication,
production deployment, automatic alert creation from every detector event,
and claims of causal energy savings are outside this coursework release unless
explicitly added with new requirements and tests.
