"""Request bodies for the local API (responses follow docs/API.md)."""

from typing import Literal

from pydantic import BaseModel, Field


class PauseBody(BaseModel):
    minutes: float = Field(default=60, gt=0, le=24 * 60)


class SessionReviewBody(BaseModel):
    action: Literal["confirm", "reject", "edit"]
    activity: str | None = None
    project_id: str | None = None
    skills: list[str] | None = None


class ReviewBody(BaseModel):
    action: Literal["confirm", "reject", "edit", "answer"]
    title: str | None = None
    answer: str | None = None


class ReviewAllBody(BaseModel):
    action: Literal["confirm", "reject"]
    ids: list[str] = Field(min_length=1)


class ProjectPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    state: Literal["observed", "inferred", "confirmed", "rejected"] | None = None


class MergeBody(BaseModel):
    into_id: str


class SkillPatch(BaseModel):
    state: Literal["observed", "inferred", "confirmed", "rejected"]


class AchievementPatch(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=300)
    state: Literal["observed", "inferred", "confirmed", "rejected"] | None = None
    impact: str | None = Field(default=None, max_length=300)
    on_cv: bool | None = None


class BulletPatch(BaseModel):
    text: str = Field(min_length=3, max_length=400)


class SectionTitleBody(BaseModel):
    project: str = Field(min_length=1, max_length=255)   # the section's internal name ("key")
    title: str = Field(max_length=80)                    # empty: show the internal name again


class AnalyzeBody(BaseModel):
    date: str | None = None


class JobLinkBody(BaseModel):
    url: str = Field(min_length=8, max_length=2000)


class WorklogBody(BaseModel):
    text: str = Field(min_length=3, max_length=20_000)
    date: str | None = None


class WorklogItemPatch(BaseModel):
    title: str | None = Field(default=None, max_length=300)
    context: str | None = Field(default=None, max_length=1000)
    outcome: str | None = Field(default=None, max_length=600)
    project: str | None = Field(default=None, max_length=120)
    customer: str | None = Field(default=None, max_length=120)
    skills: list[str] | None = None
    value: Literal["high", "medium", "low"] | None = None
    on_cv: bool | None = None
    state: Literal["observed", "inferred", "confirmed", "rejected"] | None = None
