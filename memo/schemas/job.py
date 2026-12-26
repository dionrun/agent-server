from pydantic import BaseModel, ConfigDict, Field


class JobIn(BaseModel):
    text: str = Field(min_length=1, max_length=4000)


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str
    output: str | None
