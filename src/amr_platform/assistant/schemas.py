"""Request and response contracts for the viewer-facing AMR assistant."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    viewer_mode: Literal["beginner", "technical", "developer"] = "technical"
    source: Literal["all", "glass", "ncbi", "armd"] = "all"
    country_iso3: str | None = Field(default=None, min_length=3, max_length=3)
    year: int | None = Field(default=None, ge=2000, le=2100)
    dashboard_context: dict[str, Any] = Field(default_factory=dict)


class AskResponse(BaseModel):
    answer: str
    citations: list[str] = Field(default_factory=list)
    provider_mode: str
    data_mode: str
    limitations: list[str] = Field(default_factory=list)
    requires_human_review: bool = False
    tool_used: str | None = None
    evidence_rows: list[dict[str, Any]] = Field(default_factory=list)
