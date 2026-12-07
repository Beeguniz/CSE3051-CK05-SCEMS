# SCEMS frontend prototype

Vanilla HTML/CSS/JavaScript prototype. It reads the building, room and schedule metadata committed in `data/raw/`. It does not require third-party libraries or invent API endpoints.

## Run locally

From the repository root, start Python's built-in static server:

```powershell
python -m http.server 8000
```

Open `http://localhost:8000/frontend/`. The relative CSV paths expect the server root to be the repository root. Opening `index.html` directly as a `file://` URL may block CSV requests in the browser.

## Data and integration notes

- No sensor series or generated processed CSVs are present in this checkout. Energy charts therefore remain empty.
- No REST API contract is available. `api.js` is only a generic JSON transport; it is not called by the screens and does not define endpoints or authentication.
- Alerts, AI/RAG chat, weekly reports and ROI remain unavailable/empty until their owners provide the contracts and approved inputs.
- The room equipment ratings/capacity come from the synthetic dataset and must not be presented as surveyed campus facts.
- Prototype is read-only. It has no device controls.
