"""FastAPI router for the agent. The backend mounts it: app.include_router(router, prefix="/api")."""
from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from .loop import ask

router = APIRouter()


class Question(BaseModel):
    question: str


@router.post("/agent/chat")
def chat(q: Question) -> dict:
    return ask(q.question)
