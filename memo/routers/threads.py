import logging
from collections.abc import AsyncIterable
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.sse import EventSourceResponse, ServerSentEvent
from langchain.messages import AIMessage, ToolMessage
from langchain_core.runnables import RunnableConfig
from langgraph.types import Command

from memo.agent.builder import Context
from memo.dependencies import AgentDep, SessionDep, ThreadDep, UserDep
from memo.models import Thread
from memo.models.job import Job
from memo.schemas.job import JobIn, JobOut
from memo.schemas.thread import RunIn, ThreadOut

router = APIRouter(prefix="/threads", tags=["threads"])
logger = logging.getLogger(__name__)


async def agent_input(body: RunIn, thread: ThreadDep, agent: AgentDep):
    config: RunnableConfig = {"configurable": {"thread_id": str(thread.id)}}
    waiting = bool((await agent.aget_state(config)).interrupts)

    if body.approve is None:
        if waiting is True:
            raise HTTPException(409)
        return {"messages": [{"role": "user", "content": body.text}]}

    if waiting is True:
        return Command(resume=body.approve)
    raise HTTPException(409)  # 대기 중이 아닌데 승인이 옴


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
        async for part in agent.astream(
            input=given,
            config={
                "configurable": {"thread_id": str(thread.id)},
                "recursion_limit": 20,
            },
            context=Context(user_id=thread.user_id),
            stream_mode=["messages", "updates"],
            version="v2",
        ):
            if part["type"] == "messages":
                message, _ = part["data"]
                if isinstance(message, AIMessage) and message.text:
                    yield ServerSentEvent(event="token", data=message.text)

            elif part["type"] == "updates" and "__interrupt__" not in part["data"]:
                # 노드 하나가 끝날 때마다 {노드 이름: 바뀐 상태}가 온다. 데모 화면용.
                for node, update in part["data"].items():
                    messages = (update or {}).get("messages", [])
                    yield ServerSentEvent(
                        event="node",
                        data={
                            "node": node,
                            "tool_calls": [
                                {"name": call["name"], "args": call["args"]}
                                for message in messages
                                if isinstance(message, AIMessage)
                                for call in message.tool_calls
                            ],
                            "tool_results": [
                                {"name": message.name, "content": message.text}
                                for message in messages
                                if isinstance(message, ToolMessage)
                            ],
                        },
                    )

            elif part["type"] == "updates":  # __interrupt__
                for pending in part["data"]["__interrupt__"]:
                    yield ServerSentEvent(event="approval", data=pending.value)
    except Exception:
        logger.exception("에이전트 실행 실패")
        yield ServerSentEvent(event="error", data="답을 만드는 중에 문제가 생겼어요.")
    else:
        yield ServerSentEvent(event="done", data={})


@router.post("/{thread_id}/jobs", response_model=JobOut, status_code=202)
async def create_job(body: JobIn, thread: ThreadDep, session: SessionDep) -> Job:
    job = Job(
        thread_id=thread.id,
        text=body.text,
    )
    session.add(job)
    await session.commit()
    await session.refresh(job)
    return job
