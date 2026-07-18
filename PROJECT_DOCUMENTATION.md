# Project Documentation

## Purpose

This project demonstrates the simplest useful separation between:

- unstructured company information stored in PDFs;
- structured operational information stored in SQL;
- an LLM that decides which source is required;
- an LLM that turns retrieved data into a natural answer.

## Architecture

```text
Customer question
        |
        v
DeepSeek route classifier
        |
        +-- vector --> ChromaDB
        |
        +-- database --> SQLite
        |
        +-- mixed --> ChromaDB + SQLite
                         |
                         v
                DeepSeek final response
```

## Key files

- `app/llm.py`: route classification and answer generation
- `app/vector_db.py`: PDF loading, chunking, embedding, and retrieval
- `app/database.py`: schema, sample records, and SQL queries
- `app/agent.py`: connects the route to the correct data sources
- `app/main.py`: FastAPI endpoint

## Why this version is simple

The project avoids agent loops and complex business rules. The objective is to make the complete RAG and SQL-routing flow easy to read before adding production features.
