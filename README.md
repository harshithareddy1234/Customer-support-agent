# NovaCart Customer Support Agent

A beginner-friendly portfolio project that routes customer questions to:

- **ChromaDB** for general policies and FAQs;
- **SQLite** for orders, shipments, products, customers, and refunds;
- **both sources** when a question needs policy and operational data.

DeepSeek classifies each message using only three decision groups: `route`,
`sentiment`, and `urgency`. The project keeps short in-memory conversation
history so follow-up questions such as “When will it arrive?” can be understood.

## Architecture

```text
Streamlit UI
    |
    v
FastAPI /chat
    |
    +--> Session memory --> standalone question
    |
    +--> DeepSeek router: route + sentiment + urgency
             |
             +--> vector   --> ChromaDB policy chunks
             +--> database --> safe read-only SQLite query
             +--> mixed    --> both
                              |
                              v
                       DeepSeek final answer
    |
    +--> API response to Streamlit
    |
    +--> private performance and HTTP logs
```

Latency is **not** returned by the API or shown in Streamlit. Server timing is
written to `logs/novacart.log` for debugging and later analysis.

## Important files

```text
app/
├── agent.py            # orchestration, memory, routing, escalation, timings
├── config.py           # environment-based settings
├── database.py         # schema, sample data, safe SQL execution
├── llm.py              # DeepSeek calls
├── logging_config.py   # rotating file logger
├── main.py             # FastAPI endpoints and HTTP timing middleware
├── models.py           # validated public request/response models
├── prompts.py          # prompt templates
├── session.py          # in-memory conversation store
└── vector_db.py        # PDF extraction, chunking, Chroma search

streamlit_app.py        # username/password demo UI
logs/                   # generated application logs
scripts/                # database seed and PDF indexing commands
tests/                  # unit tests that do not call DeepSeek
```

## Setup

Create a virtual environment and install dependencies:

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

macOS/Linux:

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Copy `.env.example` to `.env`, then add your DeepSeek API key and change the
demo username/password.

Prepare the data:

```bash
python -m scripts.seed_database
python -m scripts.index_documents
```

## Run the project

Terminal 1 — FastAPI:

```bash
uvicorn app.main:app --reload
```

Terminal 2 — Streamlit:

```bash
streamlit run streamlit_app.py
```

Open the Streamlit URL shown in the terminal, usually
`http://localhost:8501`.

FastAPI documentation is available at `http://127.0.0.1:8000/docs`.

## Demo credentials

Defaults from `.env.example`:

```text
username: admin
password: change-me
```

Change these in `.env`. This login is intentionally simple for a local
portfolio demo. It does **not** protect the FastAPI endpoint and should not be
used as production authentication. A deployed version should use an identity
provider and backend-validated sessions or tokens.

## Example questions

- `How long do refunds take?` → vector
- `Where is order ORD-1002?` → database
- `Can I return order ORD-1001?` → mixed
- `When will it arrive?` → memory resolves the earlier order reference

The Streamlit interface displays the answer, document sources when applicable,
and optional routing diagnostics. Performance details stay only in the log file.

## API example

Create or continue a conversation:

```json
POST /chat
{
  "message": "Where is order ORD-1002?",
  "session_id": null
}
```

Example response:

```json
{
  "answer": "Your order is currently in transit.",
  "sources": [],
  "session_id": "9a2c...",
  "route": "database",
  "sentiment": "neutral",
  "urgency": "low",
  "escalated": false
}
```

No latency or timestamp fields are exposed in this response.

Inspect memory:

```text
GET /session/{session_id}
```

Clear memory:

```text
DELETE /session/{session_id}
```

## Log file

The application creates this file automatically when FastAPI imports the
logging configuration:

```text
logs/novacart.log
```

The default path and log level can be changed in `.env`:

```env
LOG_FILE_PATH=logs/novacart.log
LOG_LEVEL=INFO
```

Example log lines:

```text
2026-07-21T11:20:30Z | INFO | novacart.performance | agent_request_completed session_id=... route=database sentiment=neutral urgency=low escalated=false memory_ms=0.02 routing_ms=642.18 vector_search_ms=not_used sql_generation_ms=511.33 database_query_ms=1.16 answer_generation_ms=701.40 total_ms=1856.45
2026-07-21T11:20:30Z | INFO | novacart.api | http_request_completed method=POST path=/chat status_code=200 duration_ms=1858.07
```

The application deliberately does not log the customer’s message text. It logs
only operational metadata such as session ID, route, status, and timing. The log
rotates at approximately 2 MB and keeps three backup files.

Follow the log while developing:

macOS/Linux:

```bash
tail -f logs/novacart.log
```

Windows PowerShell:

```powershell
Get-Content .\logs\novacart.log -Wait
```

## Tests

```bash
python -m pytest -q
```

The included tests cover the session store, SQL guardrail, database seed, public
agent response shape, private performance logging, and escalation path. LLM
calls are mocked, so no API key is needed for the tests.
