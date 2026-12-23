from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from memo.models import Note


async def create_note(
    session: AsyncSession,
    user_id: int,
    content: str,
) -> Note:
    note = Note(user_id=user_id, content=content)
    session.add(note)
    await session.commit()
    await session.refresh(note)
    return note


async def search_notes(
    session: AsyncSession, user_id: int, q: str | None = None
) -> list[Note]:
    statement = (
        select(Note)
        .where(
            Note.user_id == user_id,
            q is None or Note.content.contains(q, autoescape=True),
        )
        .order_by(Note.created_at.desc())
    )
    return [await session.scalars(statement)]


async def get_note(session: AsyncSession, user_id: int, note_id: int) -> Note | None:
    statement = select(Note).where(Note.id == note_id, Note.user_id == user_id)
    return await session.scalar(statement)


async def delete_note(session: AsyncSession, user_id: int, note_id: int) -> bool:
    statement = delete(Note).where(Note.id == note_id, Note.user_id == user_id)
    result = await session.execute(statement)
    await session.commit()
    return result.rowcount == 1
