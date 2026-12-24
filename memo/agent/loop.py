from collections.abc import Awaitable, Callable

from langchain.chat_models import BaseChatModel
from langchain.messages import ToolCall
from langchain_core.messages import BaseMessage, ToolMessage


class TooManySteps(Exception):
    pass


async def run_loop(
    model: BaseChatModel,
    tools: dict[str, Callable[..., Awaitable[str]]],
    messages: list[BaseMessage],
    max_steps: int = 10,
) -> list[BaseMessage]:
    history = list(messages)

    for _ in range(max_steps):
        print(history)
        answer = await model.ainvoke(history)
        history.append(answer)

        if not answer.tool_calls:
            return history

        for call in answer.tool_calls:
            toll_message = await run_tool(tools, call)
            history.append(ToolMessage(toll_message, tool_call_id=call["id"]))

    raise TooManySteps(f"{max_steps}번 안에 끝나지 않았습니다")


async def run_tool(tools: dict[str, Callable[..., Awaitable[str]]], call: ToolCall):
    tool = tools.get(call["name"])
    if tool is None:
        return f"오류: {call['name']} 도구가 없습니다"
    else:
        try:
            return await tool(**call["args"])
        except Exception as error:  # noqa: BLE001
            return f"오류: {type(error).__name__}"
