"""Request and response contracts for the viewer-facing AMR assistant."""
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class DashboardContext(BaseModel):
    """Typed, bounded dashboard state passed to the assistant."""

    source: Literal["all", "glass", "ncbi", "armd"] = "all"
    country_iso3: str | None = Field(default=None, min_length=3, max_length=3)
    organism_id: str | None = Field(default=None, max_length=120)
    antibiotic_class: str | None = Field(default=None, max_length=120)
    year: int | None = Field(default=None, ge=1990, le=2100)

    @field_validator("country_iso3")
    @classmethod
    def normalize_country(cls, value: str | None) -> str | None:
        return value.upper() if value else value


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    viewer_mode: Literal["beginner", "technical", "developer"] = "technical"
    source: Literal["all", "glass", "ncbi", "armd"] = "all"
    country_iso3: str | None = Field(default=None, min_length=3, max_length=3)
    year: int | None = Field(default=None, ge=1990, le=2100)
    organism_id: str | None = Field(default=None, max_length=120)
    antibiotic_class: str | None = Field(default=None, max_length=120)
    dashboard_context: DashboardContext = Field(default_factory=DashboardContext)

    @field_validator("country_iso3")
    @classmethod
    def normalize_country(cls, value: str | None) -> str | None:
        return value.upper() if value else value


class AskResponse(BaseModel):
    answer: str
    citations: list[str] = Field(default_factory=list)
    provider_mode: str
    data_mode: str
    limitations: list[str] = Field(default_factory=list)
    requires_human_review: bool = False
