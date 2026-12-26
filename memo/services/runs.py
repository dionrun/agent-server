"""에이전트 실행. HTTP를 모르므로 라우터와 워커가 함께 쓸 수 있다."""

from collections.abc import AsyncIterator
from typing import Any

from langchain.messages import AIMessage, ToolMessage
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command

from memo.agent.builder import Context, get_thread_config
from memo.models import Thread


async def is_waiting(agent: CompiledStateGraph[Any, Context], thread: Thread) -> bool:
    """사람의 승인을 기다리는 중인가."""
    state = await agent.aget_state(get_thread_config(thread.id))
    return bool(state.interrupts)


async def stream_run(
    agent: CompiledStateGraph[Any, Context], thread: Thread, given: dict | Command
) -> AsyncIterator[tuple[str, Any]]:
    """에이전트를 실행하며 (이벤트 이름, 데이터)를 하나씩 내보낸다."""
    async for part in agent.astream(
        input=given,
        config=get_thread_config(thread.id),
        context=Context(user_id=thread.user_id),
        stream_mode=["messages", "updates"],
        version="v2",
    ):
        if part["type"] == "messages":  # 글자 조각
            message, _ = part["data"]
            if isinstance(message, AIMessage) and message.text:
                yield "token", message.text
        elif part["type"] == "updates":
            if "__interrupt__" in part["data"]:  # 승인 요청
                for pending in part["data"]["__interrupt__"]:
                    yield "approval", pending.value
            else:  # 노드 하나가 끝남. {노드 이름: 바뀐 상태}가 온다. 데모 화면용.
                for node, update in part["data"].items():
                    yield "node", _node_data(node, (update or {}).get("messages", []))


def _node_data(node: str, messages: list) -> dict:
    return {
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
    }
