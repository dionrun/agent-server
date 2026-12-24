from uuid import UUID

from pydantic import BaseModel


class ThreadOut(BaseModel):
    id: UUID
