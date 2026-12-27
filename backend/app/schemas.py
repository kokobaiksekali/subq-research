"""Skema request/response FastAPI."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

ReasoningEffort = Literal["low", "high", "max"]


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    system_prompt: str = ""
    model: str | None = None
    reasoning_effort: ReasoningEffort | None = None


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    system_prompt: str | None = None
    model: str | None = None
    reasoning_effort: ReasoningEffort | None = None


class TextDocumentCreate(BaseModel):
    filename: str = Field(min_length=1, max_length=255)
    text: str = Field(min_length=1)


class SessionCreate(BaseModel):
    title: str = ""


class ChatRequest(BaseModel):
    question: str = Field(min_length=1)
    stream: bool = True
    structured: bool = False
    include_history: bool = True
    reasoning_effort: ReasoningEffort | None = None
    max_tokens: int | None = Field(default=None, ge=1)
    model: str | None = None
