from fastapi import APIRouter, HTTPException

from memo.dependencies import SessionDep, UserDep
from memo.models import Note
from memo.schemas.note import NoteIn, NoteOut
from memo.services.notes import create_note, delete_note, get_note, search_notes

router = APIRouter(prefix="/notes", tags=["notes"])


@router.post("", response_model=NoteOut, status_code=201)
async def create(body: NoteIn, user: UserDep, session: SessionDep) -> NoteOut:
    note = await create_note(session, user_id=user.id, content=body.content)
    return NoteOut(id=note.id, content=note.content, created_at=note.created_at)


@router.get("", response_model=list[NoteOut])
async def search(
    user: UserDep, session: SessionDep, q: str | None = None
) -> list[Note]:
    return await search_notes(session, user_id=user.id, q=q)


@router.get("/{id}", response_model=NoteOut)
async def get(id: int, user: UserDep, session: SessionDep) -> NoteOut:
    if note := await get_note(session, user_id=user.id, note_id=id):
        return NoteOut(id=note.id, content=note.content, created_at=note.created_at)
    raise HTTPException(status_code=404, detail="메모가 없습니다")


@router.delete("/{id}", status_code=204)
async def delete(id: int, user: UserDep, session: SessionDep) -> None:
    if not await delete_note(session, user_id=user.id, note_id=id):
        raise HTTPException(status_code=404, detail="메모가 없습니다")
