from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from memo.models import Note


async def create_note(
    session: AsyncSession, user_id: int, content: str, source_key: str | None = None
) -> Note:
    statement = (
        insert(Note)
        .values(user_id=user_id, content=content, source_key=source_key)
        .on_conflict_do_nothing(constraint="notes_user_id_source_key_key")
        .returning(Note)
    )
    note = await session.scalar(statement)
    if note is None:  # 이미 저장한 번호면 기존 메모를 찾는다
        note = await session.scalar(
            select(Note).where(Note.user_id == user_id, Note.source_key == source_key)
        )
    await session.commit()
    assert note is not None
    return note


async def search_notes(
    session: AsyncSession, user_id: int, q: str | None = None
) -> list[Note]:
    statement = select(Note).where(Note.user_id == user_id)
    if q is not None:
        statement = statement.where(Note.content.contains(q, autoescape=True))
    statement = statement.order_by(Note.created_at.desc())
    result = await session.scalars(statement)
    return list(result)


async def get_note(session: AsyncSession, user_id: int, note_id: int) -> Note | None:
    statement = select(Note).where(Note.id == note_id, Note.user_id == user_id)
    return await session.scalar(statement)


async def delete_note(session: AsyncSession, user_id: int, note_id: int) -> bool:
    statement = (
        delete(Note)
        .where(Note.id == note_id, Note.user_id == user_id)
        .returning(Note.id)
    )
    deleted_id = await session.scalar(statement)
    await session.commit()
    return deleted_id is not None
