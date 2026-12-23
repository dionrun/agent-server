from datetime import datetime
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from memo.auth import create_user, current_user
from memo.db import get_session
from memo.models import Note, User
from memo.notes import create_note, delete_note, get_note, search_notes

app = FastAPI()

SessionDep = Annotated[AsyncSession, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]


class UserOut(BaseModel):
    token: str


class NoteIn(BaseModel):
    content: str = Field(min_length=1, max_length=2000)


class NoteOut(NoteIn):
    model_config = ConfigDict(from_attributes=True)
    id: int
    created_at: datetime


@app.post("/users", response_model=UserOut, status_code=201)
async def signup(session: SessionDep) -> UserOut:
    return UserOut(token=await create_user(session))


@app.post("/notes", response_model=NoteOut, status_code=201)
async def create(body: NoteIn, user: UserDep, session: SessionDep) -> NoteOut:
    note = await create_note(session, user_id=user.id, content=body.content)
    return NoteOut(id=note.id, content=note.content, created_at=note.created_at)


@app.get("/notes", response_model=list[NoteOut])
async def search(
    user: UserDep, session: SessionDep, q: str | None = None
) -> list[Note]:
    return await search_notes(session, user_id=user.id, q=q)


@app.get("/notes/{id}", response_model=NoteOut)
async def get(id: int, user: UserDep, session: SessionDep) -> NoteOut:
    if note := await get_note(session, user_id=user.id, note_id=id):
        return NoteOut(id=note.id, content=note.content, created_at=note.created_at)
    raise HTTPException(status_code=404, detail="메모가 없습니다")


@app.delete("/notes/{id}", status_code=204)
async def delete(id: int, user: UserDep, session: SessionDep) -> None:
    if not await delete_note(session, user_id=user.id, note_id=id):
        raise HTTPException(status_code=404, detail="메모가 없습니다")
