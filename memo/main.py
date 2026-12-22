from datetime import UTC, datetime
from itertools import count

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI()


class NoteIn(BaseModel):
    content: str = Field(min_length=1, max_length=2000)


class NoteOut(NoteIn):
    id: int
    created_at: datetime


notes: dict[int, NoteOut] = {}
next_id = count(1)


@app.post("/notes", response_model=NoteOut, status_code=201)
def create(body: NoteIn) -> NoteOut:
    note: NoteOut = NoteOut(
        id=next(next_id), content=body.content, created_at=datetime.now(UTC)
    )
    notes[note.id] = note
    return note


@app.get("/notes", response_model=list[NoteOut])
def search(q: str | None = None) -> list[NoteOut]:
    if q is None:
        return list(notes.values())
    return [note for note in notes.values() if q in note.content]


@app.get("/notes/{id}", response_model=NoteOut)
def get(id: int) -> NoteOut:
    if id not in notes:
        raise HTTPException(status_code=404, detail="메모가 없습니다")
    return notes[id]


@app.delete("/notes/{id}", status_code=204)
def delete(id: int) -> None:
    if notes.pop(id, None) is None:
        raise HTTPException(status_code=404, detail="메모가 없습니다")
