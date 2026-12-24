from pydantic import BaseModel


class UserOut(BaseModel):
    token: str
