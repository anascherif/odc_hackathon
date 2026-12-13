"""FastAPI router for the agent. The backend mounts it: app.include_router(router, prefix="/api")."""
from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from .loop import ask

router = APIRouter()


class Question(BaseModel):
    # bounded at the HTTP edge: every question is a paid model call (the drawer caps at 400)
    question: str = Field(min_length=1, max_length=500)


@router.post("/agent/chat")
def chat(q: Question) -> dict:
    return ask(q.question)
