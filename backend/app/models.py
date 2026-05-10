from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


IndexStatus = Literal["pending", "processing", "ready", "failed"]


class Guide(BaseModel):
    id: str
    title: str
    category: str | None = None
    file_url: str
    published: bool = True
    index_status: IndexStatus = "ready"
    pageindex_doc_id: str | None = None
    created: str | None = None


class GuideNode(BaseModel):
    guide_id: str
    node_id: str
    page: int | None = None
    content: str


class ChatRequest(BaseModel):
    session_id: str = Field(min_length=1)
    message: str = Field(min_length=1)
    user_id: str = Field(default="demo-user", min_length=1)
    selected_role: Literal["owl", "capybara"] = "capybara"
    tool_result: dict[str, Any] | None = None


class StreamEvent(BaseModel):
    type: str
    data: dict[str, Any]


class MoodCheckinRequest(BaseModel):
    mood: str = Field(min_length=1)
    color: str = Field(min_length=1)
    note: str = ""
    ai_response: str | None = None


class CounselingBookingRequest(BaseModel):
    user_id: str = Field(default="demo-user", min_length=1)
    counselor_name: str = Field(min_length=1)
    slot: str = Field(min_length=1)
    note: str = ""
