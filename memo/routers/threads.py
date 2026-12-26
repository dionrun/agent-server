import logging
from collections.abc import AsyncIterable
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.sse import EventSourceResponse, ServerSentEvent
from langgraph.types import Command

from memo.dependencies import AgentDep, SessionDep, ThreadDep, UserDep
from memo.models import Thread
from memo.schemas.thread import RunIn, ThreadOut
from memo.services.runs import is_waiting, stream_run

router = APIRouter(prefix="/threads", tags=["threads"])
logger = logging.getLogger(__name__)


async def agent_input(
    body: RunIn, thread: ThreadDep, agent: AgentDep
) -> dict | Command:
    approving = body.approve is not None
    if approving != await is_waiting(agent, thread):
        raise HTTPException(409)  # 대기 중에는 승인만, 아닐 때는 글만 받는다
    if approving:
        return Command(resume=body.approve)
    return {"messages": [{"role": "user", "content": body.text}]}


InputDep = Annotated[dict | Command, Depends(agent_input)]


@router.post("", response_model=ThreadOut, status_code=201)
async def create_thread(user: UserDep, session: SessionDep) -> ThreadOut:
    thread = Thread(user_id=user.id)
    session.add(thread)
    await session.commit()
    await session.refresh(thread)
    return ThreadOut(id=thread.id)


@router.post("/{thread_id}/runs", response_class=EventSourceResponse)
async def run(
    given: InputDep, thread: ThreadDep, agent: AgentDep
) -> AsyncIterable[ServerSentEvent]:
    try:
        async for name, data in stream_run(agent, thread, given):
            yield ServerSentEvent(event=name, data=data)
    except Exception:
        logger.exception("에이전트 실행 실패")
        yield ServerSentEvent(event="error", data="답을 만드는 중에 문제가 생겼어요.")
    else:
        yield ServerSentEvent(event="done", data={})
