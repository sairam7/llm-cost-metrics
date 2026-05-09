# LLM Cost Metrics

A dashboard for tracking cost and usage metrics across LLM providers (Anthropic, OpenAI, Google, and others). Log every API call with token counts, cost, and latency, then explore spending trends through an interactive Streamlit UI.

---

## Screenshots

### Light mode — main dashboard
![Dashboard light mode](docs/images/dashboard-light.png)

### Dark mode — main dashboard
![Dashboard dark mode](docs/images/dashboard-dark.png)

### Dark mode — test mode with log form
![Test mode sidebar](docs/images/test-mode-dark.png)

### Full-page dark mode (charts + usage table)
![Full page dark](docs/images/full-page-dark.png)

---

## Features

| Area | Details |
|---|---|
| **KPI cards** | Total cost, request count, token count, avg latency |
| **Daily cost chart** | Bar chart of spend per day across the selected date range |
| **Cost by model** | Donut chart breaking down spend by provider / model |
| **Token usage** | Bar chart of token volume per model |
| **Usage breakdown table** | Per-user × per-model rows; filter by user, model, and date; defaults to top 10 users by cost |
| **Excel export** | Download the current dashboard range as a multi-sheet `.xlsx` with summary, daily, model, and table data |
| **Global date filter** | Single From / To picker drives every chart and the table simultaneously |
| **Dark / light mode** | Runtime toggle — full CSS theming including sidebar, inputs, charts, and table |
| **Test / Prod mode** | Sidebar toggle; in Prod mode the event-logging form is hidden |
| **REST API** | FastAPI backend with auto-generated Swagger docs at `/docs` |

---

## Tech stack

- **Backend** — [FastAPI](https://fastapi.tiangolo.com/) + [SQLAlchemy 2](https://docs.sqlalchemy.org/)
- **Frontend** — [Streamlit](https://streamlit.io/) + [Plotly](https://plotly.com/python/)
- **Database** — SQLite for local dev (zero config); swap to PostgreSQL via env var
- **Container** — `docker-compose.yml` included for full Postgres stack

---

## Project structure

```
llm-cost-metrics/
├── backend/
│   ├── main.py              # FastAPI app, CORS, startup migration
│   ├── database.py          # SQLAlchemy engine (SQLite / Postgres)
│   ├── models.py            # LLMUsage ORM model
│   ├── schemas.py           # Pydantic request / response schemas
│   ├── seed.py              # Populate DB with synthetic data
│   ├── routers/
│   │   └── metrics.py       # All /metrics/* endpoints
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── app.py               # Streamlit dashboard
│   ├── requirements.txt
│   └── Dockerfile
├── docs/
│   └── images/              # README screenshots
├── docker-compose.yml        # Postgres + backend + frontend
└── .gitignore
```

---

## Getting started

### Prerequisites

- Python 3.11+
- (Optional) Docker + Docker Compose for the full Postgres stack

### 1 — Clone and create a virtual environment

```bash
git clone https://github.com/sairam7/llm-cost-metrics.git
cd llm-cost-metrics

python3 -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt -r frontend/requirements.txt
```

### 2 — Start the backend

```bash
cd backend
uvicorn main:app --reload
# API running at http://localhost:8000
# Swagger docs at http://localhost:8000/docs
```

### 3 — Seed the database (optional but recommended)

In a second terminal:

```bash
source .venv/bin/activate
cd backend
python seed.py
# Seeded 400 records across 12 users and 6 models
```

### 4 — Start the frontend

```bash
source .venv/bin/activate
cd frontend
streamlit run app.py
# Dashboard at http://localhost:8501
```

---

## Switching to PostgreSQL

Set the `DATABASE_URL` environment variable before starting the backend:

```bash
export DATABASE_URL="postgresql://postgres:postgres@localhost:5432/llm_metrics"
cd backend && uvicorn main:app --reload
```

Or spin up the full stack with Docker Compose (starts Postgres, backend, and frontend):

```bash
docker compose up
```

| Service | URL |
|---|---|
| Dashboard | http://localhost:8501 |
| API | http://localhost:8000 |
| Swagger docs | http://localhost:8000/docs |

---

## API reference

All endpoints are prefixed with `/metrics`.

| Method | Path | Description |
|---|---|---|
| `POST` | `/metrics/` | Log a single LLM usage event |
| `GET` | `/metrics/` | List raw usage records (filterable) |
| `GET` | `/metrics/summary` | Aggregate totals for a date range |
| `GET` | `/metrics/by-model` | Cost + token breakdown grouped by provider / model |
| `GET` | `/metrics/daily` | Day-by-day cost, request count, and token total |
| `GET` | `/metrics/users` | List all distinct user identifiers |
| `GET` | `/metrics/table` | User × model breakdown; defaults to top 10 users by cost |

### Log an event — example

```bash
curl -X POST http://localhost:8000/metrics/ \
  -H "Content-Type: application/json" \
  -d '{
    "provider": "anthropic",
    "model": "claude-sonnet-4-6",
    "input_tokens": 1500,
    "output_tokens": 400,
    "cost_usd": 0.0105,
    "latency_ms": 920,
    "user": "alice@example.com"
  }'
```

### Common query parameters

| Parameter | Type | Description |
|---|---|---|
| `start` | ISO datetime | Filter from this timestamp |
| `end` | ISO datetime | Filter to this timestamp |
| `provider` | string | Filter by provider name |
| `model` | string | Filter by model name |
| `user` | string | Filter by user identifier |
| `limit` | int (≤ 1000) | Max records returned (raw list endpoint) |

---

## Data model

```
LLMUsage
├── id             integer   primary key
├── timestamp      datetime  auto-set on insert
├── provider       string    e.g. "anthropic", "openai"
├── model          string    e.g. "claude-sonnet-4-6", "gpt-4o"
├── input_tokens   integer
├── output_tokens  integer
├── total_tokens   integer   input + output
├── cost_usd       float
├── latency_ms     integer   nullable
├── request_id     string    nullable — your upstream request ID
├── user           string    nullable — user / team identifier
└── tags           json      nullable — arbitrary key-value labels
```

---

## Environment variables

| Variable | Default | Description |
|---|---|---|
| `DATABASE_URL` | `sqlite:///./llm_metrics.db` | SQLAlchemy connection string |
| `API_BASE` | `http://localhost:8000` | Backend URL used by the Streamlit frontend |
