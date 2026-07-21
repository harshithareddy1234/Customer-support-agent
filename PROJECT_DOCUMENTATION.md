# NovaCart Project Documentation

## Goal

This project demonstrates a clean AI application architecture without hiding the
important learning steps behind a large framework. It combines an LLM router,
retrieval-augmented generation, text-to-SQL, conversational memory, sentiment
classification, urgency classification, private performance logging, and a
small web interface.

## Request flow

1. Streamlit sends the message and optional `session_id` to FastAPI.
2. FastAPI starts an HTTP request timer.
3. The session store supplies recent conversation history.
4. DeepSeek rewrites a follow-up into a standalone question.
5. DeepSeek returns a validated routing decision:
   - route: `vector`, `database`, or `mixed`
   - sentiment: `positive`, `neutral`, or `negative`
   - urgency: `low`, `medium`, or `high`
6. High urgency or three consecutive negative turns trigger a human handoff message; no ticket is created.
7. The chosen retrieval source returns policy chunks, operational rows, or both.
8. DeepSeek writes the final answer using only the retrieved context.
9. The original user message and final assistant response are stored in memory.
10. FastAPI returns only the customer-facing response fields.
11. Agent-stage timings and total HTTP duration are written privately to `logs/novacart.log`.

## Public response versus private logs

Performance information should help developers operate the system, but it does
not help the customer answer their question. Therefore:

- `/chat` does not return latency or generation timestamps;
- Streamlit does not display latency or round-trip timing;
- `app/agent.py` records memory, routing, retrieval, SQL, answer-generation, and total time;
- `app/main.py` middleware records method, path, response status, and total endpoint duration;
- customer message text is not written to the performance log.

This separation keeps the API contract smaller and avoids exposing internal
implementation details to frontend users.

## Logging design

`app/logging_config.py` creates named loggers that share a rotating file:

```text
logs/novacart.log
```

Default behavior:

- UTC timestamp on every line;
- human-readable key/value fields;
- maximum file size of about 2 MB;
- three rotated backup files;
- no duplicate handlers during FastAPI reloads;
- path and level configurable through `.env`.

A production system would typically ship these logs to a central platform such
as Azure Application Insights, OpenSearch, Datadog, or Grafana Loki.

## Cleaning decisions

### Consistent return contract

The previous agent returned a string during escalation and a dictionary during
normal processing. It now always returns a validated `ChatResponse` object.
This prevents FastAPI and Streamlit from failing on one specific path.

### Safe SQL execution

The SQL prompt asks for a read-only query, but prompts alone are not security.
`database.py` validates that output begins with `SELECT` or `WITH`, contains one
statement, and does not contain blocked write or schema commands.

### Structured database results

Database rows are returned as dictionaries instead of a string representation.
This makes downstream formatting more reliable and avoids asking the LLM to
interpret Python-like text.

### Smaller SQL prompt

Instead of maintaining hundreds of lines of duplicated schema text,
`get_database_schema_with_samples()` reads the real SQLite schema and includes
up to two current sample rows per table. The prompt stays aligned with the
database when the schema changes.

### Memory correctness

Escalation responses are added to conversation history. Negative sentiment is
counted consecutively and resets after a non-negative message, preventing one
old complaint from permanently affecting all future messages.

### Mixed-route correction

Policy document text is not appended to the SQL-generation question. The SQL
generator receives only the resolved customer question and actual schema, which
reduces prompt noise and avoids accidental SQL instructions from retrieved text.

## Streamlit UI

The UI provides:

- username/password demo login from environment variables;
- chat-style conversation display;
- backend session reuse across turns;
- source filenames for RAG answers;
- an expandable view of route, sentiment, urgency, and escalation;
- health check, new conversation, and sign-out controls.

Latency and timestamp information are intentionally absent from the UI.

## Recommended next learning steps

1. Replace in-memory sessions with Redis.
2. Replace demo login with OAuth/OIDC or JWT validated by FastAPI.
3. Add prompt-injection checks before routing.
4. Add model-based response evaluation as a separate, optional step.
5. Forward logs and token metrics to a centralized observability system.
6. Add correlation IDs and distributed tracing across Streamlit, FastAPI, the LLM, Chroma, and SQLite.
7. Add customer identity checks before exposing order data.
