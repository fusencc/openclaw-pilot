from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, field_validator


class TaskCreate(BaseModel):
    objective: str = Field(min_length=5, max_length=2_000)
    search_engines: list[Literal["google", "bing"]] = ["google", "bing"]
    max_pages: int = Field(default=5, ge=1, le=5)
    executor: Literal["extension", "playwright"] = "extension"
    seed_urls: list[HttpUrl] = Field(default_factory=list, max_length=5)

    @field_validator("search_engines")
    @classmethod
    def unique_engines(cls, value: list[str]) -> list[str]:
        if not value:
            raise ValueError("At least one search engine is required")
        return list(dict.fromkeys(value))


class ApprovalView(BaseModel):
    id: str
    domain: str
    url: str
    title: str
    engine: str
    status: str

    model_config = {"from_attributes": True}


class StepView(BaseModel):
    id: str
    tool: str
    status: str
    input: dict
    output: dict
    error: str | None

    model_config = {"from_attributes": True}


class TaskView(BaseModel):
    id: str
    objective: str
    status: str
    search_engines: list[str]
    max_pages: int
    executor: str
    error: str | None
    metrics: dict
    created_at: datetime
    updated_at: datetime
    approvals: list[ApprovalView] = Field(default_factory=list)
    steps: list[StepView] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class ApprovalDecision(BaseModel):
    approved: bool


class QuestionCreate(BaseModel):
    question: str = Field(min_length=2, max_length=2_000)


class QuestionAnswer(BaseModel):
    answer: str
    citations: list[dict]


class ReportView(BaseModel):
    structured: dict
    markdown: str


class DemoSessionCreate(BaseModel):
    topic: str = Field(min_length=3, max_length=200)


class DemoSessionView(BaseModel):
    id: str
    mode: str = "mock"
    expires_in_seconds: int = 1_800
