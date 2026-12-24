from uuid import UUID

from pydantic import BaseModel, Field


class ThreadOut(BaseModel):
    id: UUID


class RunIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
