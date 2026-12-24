from dataclasses import dataclass

from langchain.agents import create_agent
from langchain.tools import ToolRuntime, tool

from memo.agent.llm import get_model
from memo.core.db import SessionLocal
from memo.services import notes


@dataclass
class Context:
    user_id: int


@tool
async def create_note(content: str, runtime: ToolRuntime[Context]) -> str:
    """새 메모를 저장한다."""
    async with SessionLocal() as session:
        note = await notes.create_note(session, runtime.context.user_id, content)
        return f"{note.id}번 메모를 저장했습니다."


@tool
async def search_notes(query: str, runtime: ToolRuntime[Context]) -> str:
    """메모를 검색한다."""
    async with SessionLocal() as session:
        searched = await notes.search_notes(session, runtime.context.user_id, query)
        if not searched:
            return "찾은 메모가 없습니다."
        return "\n".join(f"[{note.id}] {note.content}" for note in searched)


def build_agent():
    return create_agent(
        model=get_model(),
        tools=[create_note, search_notes],
        system_prompt="당신은 메모 비서입니다. 짧게 답하세요.",
        context_schema=Context,
    )
