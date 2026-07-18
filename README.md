# Simple NovaCart RAG Support Agent

This version intentionally keeps the code small.

## Flow

```text
Question
  -> DeepSeek route classifier
  -> ChromaDB, SQLite, or both
  -> DeepSeek rewrites the retrieved context
  -> Customer response
```

The only routes are:

- `vector`: general policy or FAQ question
- `database`: specific operational record
- `mixed`: both policy and operational data

## Database tables

The SQLite database contains exactly:

- `customer`
- `products`
- `orders`
- `order_items`
- `shipments`
- `refunds`
- `tickets`

## Document indexing

The code scans every PDF inside `documents/`.
It does not know filenames in advance.

For every PDF it:

1. extracts all text;
2. joins the page text;
3. creates simple character chunks;
4. sends the chunks to ChromaDB for embedding;
5. stores only the PDF filename in metadata.

There is no section-based chunking, BM25, reranking, or advanced metadata.

## Setup

```bash
python -m venv .venv
python -m pip install -r requirements.txt
```

Copy `.env.example` to `.env` and add your DeepSeek API key.

Create the sample SQLite database:

```bash
python -m scripts.seed_database
```

Index all PDFs in the documents folder:

```bash
python -m scripts.index_documents
```

Start FastAPI:

```bash
uvicorn app.main:app --reload
```

Open:

```text
http://127.0.0.1:8000/docs
```

## Examples

Vector route:

```json
{"message": "How long do refunds take?"}
```

Database route:

```json
{"message": "Where is ORD-1002?"}
```

Mixed route:

```json
{"message": "Can I return ORD-1001?"}
```

## Deliberately omitted

- multi-turn memory
- prompt-injection guardrails
- agent tool-calling loop
- refund write operations
- detailed validation
- section-aware chunking
- hybrid search
- reranking
- authentication
