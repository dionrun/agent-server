from uuid import UUID

from pydantic import BaseModel, Field, StrictBool, model_validator


class ThreadOut(BaseModel):
    id: UUID


class RunIn(BaseModel):
    text: str | None = Field(default=None, min_length=1, max_length=4000)
    approve: StrictBool | None = None

    @model_validator(mode="after")
    def only_one(self):
        if (self.text is None) == (self.approve is None):  # 둘 다 있거나 둘 다 없음
            raise ValueError("text와 approve 중 하나만 보내세요")
        return self
