from typing import Literal

from pydantic import BaseModel, Field


class QueryRequest(BaseModel):
    client_id: str = Field(min_length=1, max_length=64)
    query: str = Field(min_length=1, max_length=2000)
    model: Literal["local", "claude", "gpt-4o"] = "local"


class CloseReview(BaseModel):
    note: str = Field(min_length=3, max_length=500)


class Preference(BaseModel):
    format: Literal["lunch", "office", "visit", "video", "phone"]


class Arrange(Preference):
    start: str = Field(min_length=16, max_length=16)


class Confirm(BaseModel):
    reference: str = Field(min_length=2, max_length=40, pattern=r"^[\w .:/-]+$")


class Prepare(BaseModel):
    client_id: str = Field(min_length=1, max_length=64)
