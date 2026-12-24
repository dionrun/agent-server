from fastapi import APIRouter

from memo.dependencies import SessionDep, UserDep
from memo.models import Thread
from memo.schemas.thread import ThreadOut

router = APIRouter(prefix="/threads", tags=["threads"])


@router.post("", response_model=ThreadOut, status_code=201)
async def create_thread(user: UserDep, session: SessionDep) -> ThreadOut:
    thread = Thread(user_id=user.id)
    session.add(thread)
    await session.commit()
    await session.refresh(thread)
    return ThreadOut(id=thread.id)
