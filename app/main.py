from contextlib import asynccontextmanager
from fastapi import FastAPI
from pydantic import BaseModel
from app.agent import answer_question
from app.database import create_tables, seed_database


class ChatRequest(BaseModel):
    message: str


class ChatResponse(BaseModel):
    # route: str
    answer: str
    sources: list[str]
    session_id: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    seed_database()
    yield


app = FastAPI(title="Simple NovaCart Support Agent", version="1.0.0", lifespan=lifespan)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    return ChatResponse(**answer_question(request.message, request.session_id))
