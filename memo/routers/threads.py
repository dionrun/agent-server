from collections.abc import AsyncIterable

from fastapi import APIRouter
from fastapi.sse import EventSourceResponse, ServerSentEvent
from langchain.messages import AIMessage

from memo.agent.builder import Context
from memo.dependencies import AgentDep, SessionDep, ThreadDep, UserDep
from memo.models import Thread
from memo.schemas.thread import RunIn, ThreadOut

router = APIRouter(prefix="/threads", tags=["threads"])


@router.post("", response_model=ThreadOut, status_code=201)
async def create_thread(user: UserDep, session: SessionDep) -> ThreadOut:
    thread = Thread(user_id=user.id)
    session.add(thread)
    await session.commit()
    await session.refresh(thread)
    return ThreadOut(id=thread.id)


@router.post("/{thread_id}/runs", response_class=EventSourceResponse)
async def run(
    body: RunIn, thread: ThreadDep, agent: AgentDep
) -> AsyncIterable[ServerSentEvent]:
    async for part in agent.astream(
        input={"messages": [{"role": "user", "content": body.text}]},
        config={"configurable": {"thread_id": str(thread.id)}},
        context=Context(user_id=thread.user_id),
        stream_mode=["messages"],
        version="v2",
    ):
        message, _ = part["data"]
        if isinstance(message, AIMessage) and message.text:
            yield ServerSentEvent(event="token", data=message.text)
    yield ServerSentEvent(event="done", data={})
