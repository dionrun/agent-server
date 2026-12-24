from typing import Annotated, Any
from uuid import UUID

from fastapi import Depends, HTTPException, Request
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from memo.agent.builder import Context
from memo.core.auth import current_user
from memo.core.db import get_session
from memo.models import Thread, User

SessionDep = Annotated[AsyncSession, Depends(get_session)]
UserDep = Annotated[User, Depends(current_user)]


async def own_thread(thread_id: UUID, user: UserDep, session: SessionDep) -> Thread:
    statement = select(Thread).where(Thread.id == thread_id, Thread.user_id == user.id)
    if thread := await session.scalar(statement):
        return thread
    raise HTTPException(status_code=404, detail="대화가 없습니다")


def get_agent(request: Request) -> CompiledStateGraph:
    return request.app.state.agent


ThreadDep = Annotated[Thread, Depends(own_thread)]
AgentDep = Annotated[CompiledStateGraph[Any, Context], Depends(get_agent)]
