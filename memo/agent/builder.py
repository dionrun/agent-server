import asyncio
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from langchain.messages import SystemMessage
from langchain.tools import ToolRuntime, tool
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import ToolNode, tools_condition
from langgraph.types import interrupt

from memo.agent.llm import get_model
from memo.core.config import settings
from memo.core.db import SessionLocal
from memo.services import notes


@dataclass
class Context:
    user_id: int


@tool
async def create_note(content: str, runtime: ToolRuntime[Context]) -> str:
    """새 메모를 저장한다."""
    async with SessionLocal() as session:
        note = await notes.create_note(
            session=session,
            user_id=runtime.context.user_id,
            content=content,
            source_key=runtime.tool_call_id,
        )
        return f"{note.id}번 메모를 저장했습니다."


@tool
async def search_notes(query: str, runtime: ToolRuntime[Context]) -> str:
    """메모를 검색한다."""
    async with SessionLocal() as session:
        searched = await notes.search_notes(session, runtime.context.user_id, query)
        if not searched:
            return "찾은 메모가 없습니다."
        return "\n".join(f"[{note.id}] {note.content}" for note in searched)


@tool
async def delete_note(note_id: int, runtime: ToolRuntime[Context]) -> str:
    """번호로 메모를 삭제한다."""
    approved = interrupt({"action": "delete_note", "note_id": note_id})
    if approved is not True:
        return "삭제를 취소했습니다."
    async with SessionLocal() as session:
        deleted = await notes.delete_note(session, runtime.context.user_id, note_id)
        if deleted is True:
            return f"{note_id}번 메모를 지웠습니다."
        return "메모가 없습니다."


TOOLS = [create_note, search_notes, delete_note]
SYSTEM_PROMPT = "당신은 메모 비서입니다. 짧게 답하세요."


def build_agent(checkpointer: AsyncPostgresSaver):
    model = get_model().bind_tools(TOOLS)

    async def call_model(state: MessagesState):
        messages = [SystemMessage(SYSTEM_PROMPT), *state["messages"]]
        async with asyncio.timeout(settings.model_timeout):
            answer = await model.ainvoke(input=messages)
        return {"messages": [answer]}

    graph = StateGraph(state_schema=MessagesState, context_schema=Context)
    graph.add_node(node="model", action=call_model)
    graph.add_node(node="tools", action=ToolNode(TOOLS))

    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", tools_condition)
    graph.add_edge("tools", "model")

    return graph.compile(checkpointer=checkpointer)


@asynccontextmanager
async def open_agent() -> AsyncGenerator[CompiledStateGraph[Any, Context]]:
    """체크포인터에 연결해 에이전트를 만든다. 서버와 워커가 함께 쓴다."""
    url = settings.database_url.replace("+psycopg", "")
    async with AsyncPostgresSaver.from_conn_string(url) as checkpointer:
        await checkpointer.setup()
        yield build_agent(checkpointer)


def get_thread_config(thread_id: UUID) -> RunnableConfig:
    return {"configurable": {"thread_id": str(thread_id)}, "recursion_limit": 20}
